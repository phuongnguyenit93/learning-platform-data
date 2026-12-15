# Response type code

An OAuth 2.0 client opens the browser to the authorization endpoint with the parameter **`response_type=code`**. After the user authenticates and grants consent (when required), the authorization server (AS) redirects the browser back to the callback address along with an **authorization code**. The client uses that code, together with mandatory bindings such as **PKCE** and client authentication depending on client type, to obtain an **access token at the token endpoint**.

The key point: **`response_type=code` does not ask the AS to return an access token in the redirect**. The code is only a **short-lived, single-use credential bound to a specific authorization transaction**. It must be exchanged at the right AS and must never be sent to business APIs as a Bearer token. This design separates the **front channel** (browser/redirect) from the controlled token exchange step, yet it is not automatically secure without PKCE, `state`, exact redirect URIs, and issuer verification.

This lesson belongs to the **Authorization Code** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It explains `response_type=code` in OAuth 2.0 and OpenID Connect (OIDC) in detail, the differences between codes, JWT/opaque access tokens, refresh tokens, and ID tokens, defenses against code interception/replay, Spring Security implementation, and a test matrix from authorization request to API resource server.

## 1. Exact meaning of `response_type=code`

`response_type` is a parameter in the **authorization request** sent to the authorization endpoint. The value `code` selects the **Authorization Code response type**, under which a successful result at the redirect callback contains an **authorization code**, rather than issuing an access token directly in the browser URL.

Conceptual example:

```text
Client:
  response_type = code

Authorization Server:
  1. Identify client, redirect URI, and authorization request.
  2. Perform authentication/consent per policy.
  3. Issue a short-lived, single-use authorization code.
  4. Redirect to the valid callback with code and state.
  5. Wait for the client to exchange the code at the token endpoint.

Client:
  1. Verify callback, state, issuer, and transaction.
  2. Exchange code with code_verifier and client auth if needed.
  3. Receive access token; ID token/refresh token if present and applicable.
  4. Use access token with matching audience/scope to call API.
```

**Do not confuse three similarly named parameters:**

| Attribute | Sent where? | Function |
|---|---|---|
| `response_type=code` | Authorization endpoint | Selects the **front-channel result** to be an authorization code. |
| `grant_type=authorization_code` | Token endpoint | Indicates the client is exchanging an **authorization code for tokens**. |
| `code_challenge_method=S256` | Authorization endpoint | Selects the PKCE method used to bind the code to `code_verifier`. |

A very common mistake is sending `grant_type=authorization_code` to the authorization endpoint, or sending `response_type=code` to the token endpoint and expecting the AS to understand. Each parameter belongs to a separate step.

## 2. Roles in the Authorization Code flow

In OAuth 2.0, distinguish:

- **Resource owner:** the user/entity holding authority over the data, participating in authorization per grant/policy.
- **Client:** the application requesting access and receiving codes/tokens, such as `orders-web`, an SPA, or a mobile app.
- **Authorization server (AS):** authenticates per policy, handles consent/grants, and issues codes and tokens.
- **Resource server (RS):** the API that receives the access token and verifies issuer, audience, expiration, scope, and business permissions.

In OIDC, an AS supporting OIDC is called an **OpenID Provider (OP)**; a client consuming login information is called a **Relying Party (RP)**. OIDC adds an **ID token** to confirm authentication to the client. Even when using OIDC, business APIs still require an appropriate **access token**.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser / user-agent
    participant C as OAuth Client
    participant AS as Authorization Server / OP
    participant RS as Orders Resource Server
    U->>C: Start sign-in / permission request
    C->>C: Generate state, PKCE verifier/challenge
    C-->>B: Redirect to authorization endpoint
    B->>AS: GET authorize?response_type=code&...
    AS->>U: Authentication / consent when needed
    AS-->>B: 302 to redirect_uri?code=...&state=...
    B->>C: Callback with authorization code
    C->>C: Verify state, issuer, and transaction
    C->>AS: POST token, grant_type=authorization_code
    Note over C,AS: code + code_verifier + client authentication if applicable
    AS-->>C: Access token; ID/refresh token when applicable
    C->>RS: Bearer access token with right audience
    RS->>RS: Token validation + resource authorization
    RS-->>C: Permitted data or rejection
```

In a **BFF/confidential web application**, client logic and code exchange usually reside on the **backend**. In an **SPA** or **mobile public client**, the application may perform token exchange itself with PKCE depending on AS policy and platform capabilities. The diagram illustrates logical responsibilities rather than forcing every component onto one machine.

## 3. Complete authorization request with `response_type=code`

Suppose a web client has:

| Configuration | Illustrative value |
|---|---|
| Trusted issuer | `https://id.example.test` |
| Authorization endpoint | `https://id.example.test/oauth2/authorize` |
| Token endpoint | `https://id.example.test/oauth2/token` |
| Client ID | `orders-web` |
| Registered Redirect URI | `https://app.example.test/login/oauth2/callback` |
| Required scope | `openid orders.read` |
| Resource/API | `orders-api`, if AS uses resource indicators or matching audience |

Request wrapped across lines for readability, **not a literal URL to copy and run**:

```http
GET /oauth2/authorize?
  response_type=code&
  client_id=orders-web&
  redirect_uri=https%3A%2F%2Fapp.example.test%2Flogin%2Foauth2%2Fcallback&
  scope=openid%20orders.read&
  state=RANDOM_STATE_FOR_THIS_TRANSACTION&
  code_challenge=BASE64URL_SHA256_CODE_VERIFIER&
  code_challenge_method=S256
HTTP/1.1
Host: id.example.test
```

In real HTTP, the query must be on **one valid request-target line** and properly URL-encoded. Strings like `RANDOM_STATE_FOR_THIS_TRANSACTION` and `BASE64URL_SHA256_CODE_VERIFIER` are **placeholders**, not sufficient-entropy or ready-to-use test values.

### Parameter breakdown

| Parameter | Purpose | Security rule |
|---|---|---|
| `response_type=code` | Selects the code flow. | Successful authorization response returns a code, not an access token in the URL. |
| `client_id` | Identifies the registered client. | **Not a secret**; AS verifies client/redirect/grant against registration. |
| `redirect_uri` | Callback to deliver the authorization result. | Must match a valid registered URI; AS and client prevent open redirects. |
| `scope` | Requests access scope. | AS decides **actually granted scope**; never treat requested scope as granted rights. |
| `state` | Binds response to one client authorization transaction. | Unpredictable, sufficient entropy, prevents CSRF/login injection; verify once. |
| `code_challenge` | PKCE commitment to an ephemeral secret verifier. | Derived from a fresh verifier for **each transaction**. |
| `code_challenge_method=S256` | Uses SHA-256 + Base64URL without padding. | Do not downgrade to `plain` without compatibility necessity and explicit policy. |

In **OIDC**, `scope` must include `openid` to request OIDC authentication. `nonce` can be added when designing the request, particularly to strengthen binding of the authentication result; if `nonce` is sent, the client must verify `nonce` inside the ID token per OIDC rules.

If the AS supports **Resource Indicators** (RFC 8707), the client may send the `resource` parameter to specify the API intended to receive the access token. However, do not assume the `resource` string automatically becomes `aud` without an AS–RS contract.

## 4. Why doesn't `response_type=code` return an access token via redirect?

The **front channel** includes the browser, authorization redirect, and callback URI: URLs can appear in browsing history, debugging, reverse proxy logs, or be exposed by open redirects/referrers. **Back channel/token exchange** communicates directly with the token endpoint over TLS using appropriate client mechanisms, avoiding placing access tokens in redirect URLs.

With the code flow:

```text
Front channel:
  Authorization Server -> browser -> Client callback
  Contains: code (short-lived, single-use) + state (+ iss if supported).

Token exchange:
  OAuth Client -> Authorization Server token endpoint
  Contains: code + PKCE verifier + client authentication if applicable.
  Returns: access token, and other tokens if policy grants them.
```

The code is still a **sensitive credential**: if leaked before exchange, it can be attacked, especially when PKCE/redirect binding is misconfigured. However, single-use codes, short lifetimes, PKCE, and client binding diminish the value of a copied code in the front channel.

**Do not send an authorization code to a resource server**:

```http
# Wrong: an authorization code is not a Bearer access token.
GET /api/orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer AUTHORIZATION_CODE_PLACEHOLDER
```

A resource server only accepts an **access token matching its profile, audience, and scope**. It does not "exchange the code" on behalf of the client unless a separate protocol and delegated role exist.

## 5. Successful authorization response: code, state, and issuer

After the AS completes the flow and issues an authorization code, a typical successful response is:

```http
HTTP/1.1 302 Found
Location: https://app.example.test/login/oauth2/callback?code=CODE_ONCE_EXAMPLE&state=STATE_ORIGINAL_EXAMPLE
Cache-Control: no-store
```

The client must verify that the callback arrived at the **right redirect URI**, that `state` matches a pending transaction, and that it is unexpired and unprocessed. If the AS supports **OAuth 2.0 Authorization Server Issuer Identification** (RFC 9207), the response may include `iss` for source binding:

```http
HTTP/1.1 302 Found
Location: https://app.example.test/login/oauth2/callback?code=CODE_ONCE_EXAMPLE&state=STATE_ORIGINAL_EXAMPLE&iss=https%3A%2F%2Fid.example.test
```

The client must match the issuer in the response against the AS selected for the transaction per the applicable profile. For **multi-AS clients**, defending against authorization server mix-up is especially important: never use a code from issuer A to call token endpoint B.

### A successful code is not proof of completed login

When receiving a callback with a code, the client only has an **initial authorization result**. The client should not establish an authenticated user session based on an unexchanged code string. It must:

1. Verify `state` and the associated transaction.
2. Verify issuer and callback/redirect constraints.
3. Exchange the code with the right `code_verifier`.
4. Validate the token response; for OIDC, verify the ID token per profile.
5. Establish the session/principal after required verification.
6. Only use the access token for the intended resource server.

An application that simply sees `code=...` and reads a user ID from the callback query to "sign in" has a **token/identity substitution vulnerability**.

## 6. Authorization error responses and proper handling

The AS may deny authorization, for instance if the user declines consent:

```http
HTTP/1.1 302 Found
Location: https://app.example.test/login/oauth2/callback?error=access_denied&state=STATE_ORIGINAL_EXAMPLE
```

Common authorization error codes include `invalid_request`, `unauthorized_client`, `access_denied`, `unsupported_response_type`, `invalid_scope`, `server_error`, and `temporarily_unavailable`.

The client must:

- Verify `state` and issuer/binding for **both success and error callbacks** per applicable policy.
- Never treat `error=...` as a code or automatically initiate token exchange.
- Avoid logging codes, secret states, access tokens, or unnecessary user data in callback URLs.
- Show generic messages without leaking client secrets, signing keys, or internal configuration.
- Cancel/consume the authorization transaction upon completion so delayed callbacks cannot be applied twice.

**The AS must not redirect to an invalid or unregistered `redirect_uri`** just to display an error. On an invalid redirect URI, the AS must handle the error per policy without inadvertently sending sensitive information to an attacker-controlled redirect.

## 7. PKCE: protecting the code against interception

**Proof Key for Code Exchange (PKCE, RFC 7636)** binds the authorization code to a random secret generated by the client before starting the flow. It is especially critical for **public clients** such as SPAs/mobile apps, and per modern OAuth security practices should also be applied to other suitable clients.

The **S256** mechanism:

```text
code_verifier  = random string with sufficient entropy, per RFC 7636 syntax
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
code_challenge_method = S256

Authorization request:
  send code_challenge + method, DO NOT send code_verifier.

Token request:
  send authorization code + code_verifier.

AS:
  retrieve challenge associated with code
  recompute challenge from verifier
  exchange code only if it matches and all other bindings are valid.
```

**`code_verifier` requirements:** RFC 7636 specifies a string of **43 to 128 characters** from the unreserved set `A-Z a-z 0-9 - . _ ~`. A common approach is 32 cryptographically random bytes encoded as Base64URL without padding, yielding a 43-character string. Do not use timestamps, email addresses, `Math.random()`, or a shared static string across sessions as a verifier.

### Java example generating PKCE verifier/challenge

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

public final class PkceGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder URL =
            Base64.getUrlEncoder().withoutPadding();

    public static String newVerifier() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        return URL.encodeToString(bytes);
    }

    public static String challengeS256(String verifier) throws Exception {
        byte[] sha256 = MessageDigest.getInstance("SHA-256")
                .digest(verifier.getBytes(StandardCharsets.US_ASCII));
        return URL.encodeToString(sha256);
    }

    public static void main(String[] args) throws Exception {
        String verifier = newVerifier();
        String challenge = challengeS256(verifier);
        // Store verifier safely inside the authorization transaction.
        // Only send challenge to the authorization endpoint.
        System.out.println("challenge=" + challenge);
    }
}
```

The example **does not print the verifier**, because it is a temporary transaction secret. In a real application, store the verifier bound to the session/transaction or a secure client store until token exchange; do not keep it indefinitely or embed it in URLs.

### PKCE does not replace `state` or token validation

PKCE prevents an attacker who lacks the verifier from **exchanging an intercepted code**. However, PKCE does not solve everything: XSS running inside the client itself may access the transaction/verifier depending on architecture; an access token obtained after code exchange can still be leaked; the token endpoint and RS still need to protect issuer, audience, scope, lifetime, and revocation.

Use an unpredictable `state` bound to the transaction to defeat login CSRF/response injection, especially for clients supporting multiple concurrent authorization transactions. When OIDC includes `nonce`, the client must verify the ID token `nonce` as required. With multiple ASs, issuer mix-up handling remains separate.

## 8. Authorization codes must be bound and single-use

An authorization code **is not simply an arbitrary string exchangeable at any token endpoint**. The AS must store and check sufficient bindings.

| Binding | Why is it needed? | Failure if omitted |
|---|---|---|
| **Client ID** | Code was issued to the exact client that initiated authorization. | Another client might try to exchange the code. |
| **Redirect URI** | Code is bound to the transaction's valid redirect URI. | Code from one callback could be exchanged via another callback. |
| **PKCE challenge** | Only the holder of the matching verifier can exchange the code. | An intercepted code could be used. |
| **Issuer/AS** | Code belongs to the issuing AS. | Code sent to wrong token endpoint, mix-up/leakage. |
| **Resource owner/grant** | AS knows the request was authenticated/authorized per policy. | Code detached from user permissions. |
| **Approved scopes/resources** | New tokens must not exceed the grant. | Scope/audience escalation during code exchange. |
| **Lifetime** | Shrinks the window during which a leaked code can be used. | Code remains usable for too long. |
| **Single-use state** | An already exchanged code must not issue tokens again. | Replay/double issuance. |

Per RFC 6749, authorization codes **should expire quickly**, with a recommended maximum lifetime of **10 minutes**. Real applications often choose shorter lifetimes matching latency and UX. A code **must be used only once**; if a code is reused, the AS must reject it and may revoke tokens previously issued from that code when appropriate.

### Why is atomicity required on the AS side?

Suppose two requests try to exchange the same code almost simultaneously:

```text
Request A: read code=unused
Request B: read code=unused
Request A: issue token -> mark used
Request B: issue token -> mark used
```

Without a transaction lock/CAS/unique state transition at the AS, **one code could produce multiple sets of tokens**. **Atomically consume one-time codes** before or alongside token issuance in a consistent design that handles retries, crashes, replay, and auditing. The client should also avoid sending concurrent token requests with the same code.

## 9. Token exchange: `grant_type=authorization_code`

After the client receives the code and verifies the callback, it sends an **HTTP POST request to the token endpoint** of the selected issuer.

Illustrative confidential web client example, where Basic auth credentials are a **placeholder**:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_AUTH_PLACEHOLDER

grant_type=authorization_code&
code=CODE_ONCE_EXAMPLE&
redirect_uri=https%3A%2F%2Fapp.example.test%2Flogin%2Foauth2%2Fcallback&
code_verifier=VERIFIER_MATCHING_ORIGINAL_CHALLENGE
```

The payload is displayed across multiple lines for readability; when actually sent, it must be properly encoded as `application/x-www-form-urlencoded`. If the authorization request contained `redirect_uri`, the token request must provide the **exact same value** per specification. A confidential client must authenticate with the AS using its registered mechanism; PKCE **does not replace** client authentication when required by the AS.

Public clients such as SPA/native apps may send `client_id` in the body when appropriate and **do not carry a static client secret in code/browser/app packages**. Even without a client secret, the AS must still match `client_id`, code, redirect, and PKCE.

### What does the token endpoint return?

An illustrative response for an OIDC code flow:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ACCESS_TOKEN_EXAMPLE",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read",
  "id_token": "SIGNED_ID_TOKEN_EXAMPLE"
}
```

**`id_token` is only present in OIDC when OIDC conditions are satisfied**, not as a mandatory part of a pure OAuth 2.0 authorization code flow. `refresh_token` **may or may not be present** depending on client type, grant, consent, and AS policy; never assume it is always issued.

For the access token, the AS may issue a JWT or an opaque token. `response_type=code` **does not dictate the access token format**. The client must not self-expand scope from `orders.read` to `orders.approve`; the RS verifies the actual access token/metadata.

**Token responses contain credentials:** the AS/client should apply `Cache-Control: no-store`, TLS, log restrictions, and avoid exposing tokens in URLs/analytics. Especially with a BFF, access/refresh tokens should stay on the backend while the browser holds only a protected session cookie.

## 10. Token endpoint errors and `invalid_grant`

Situations that cause code exchange to fail:

- Wrong, forged, expired, or **already-used (single-use)** code.
- `code_verifier` does not match the `code_challenge` of the authorization transaction.
- Code was issued for a **different `client_id`** or different redirect URI.
- Wrong client authentication for a confidential client.
- Wrong issuer/token endpoint selected.
- Authorization grant is no longer valid per AS.

Example:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
```

The client **should not retry the same code indefinitely** upon receiving `invalid_grant`; the code may already have been consumed or the AS is defending against replay. The usual handling is to discard the old authorization transaction and run a new authorization flow when needed.

If the token endpoint times out right during code exchange, the client may not know whether the AS **already consumed the code and issued tokens**. Do not blindly keep retrying the same code until it succeeds; retry handling must account for one-time codes, client-side state, and reauthorization UX.

The `invalid_client` error belongs to client authentication, distinct from `invalid_grant`. Messages/logs should include error codes and correlation IDs, **never raw codes, verifiers, or tokens**.

## 11. Browser/BFF, SPA, and mobile handle `response_type=code` differently

The same `response_type=code` value can serve client types with very different trust boundaries.

| Client type | Where `code_verifier` is kept | Where code is exchanged | Key protections |
|---|---|---|---|
| **Confidential web app/BFF** | Protected backend session or authorization request repository. | Backend calls token endpoint. | Client authentication, PKCE, state/session binding, cookie/CSRF. |
| **SPA public client** | In appropriate browser runtime/transaction storage. | Browser calls token endpoint when AS supports CORS/flow. | PKCE S256, state, XSS prevention, careful token storage. |
| **Mobile native public client** | App's token manager/transaction state. | App calls token endpoint over TLS. | PKCE, external user-agent, redirect URI/claimed HTTPS, Keychain/Keystore. |
| **Desktop native** | Temporary app storage for the transaction. | App calls token endpoint. | PKCE, system browser, loopback/redirect per RFC 8252. |

### BFF: the browser does not need to hold OAuth tokens

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant APP as Backend-for-Frontend
    participant AS as Authorization Server
    participant API as Orders API
    B->>APP: GET /login
    APP->>APP: Generate state + verifier in server session
    APP-->>B: Redirect authorize?response_type=code&challenge=...
    B->>AS: Authorization request via browser
    AS-->>B: Redirect callback with code + state
    B->>APP: GET /login/callback?code=...&state=...
    APP->>APP: Verify state/issuer/transaction
    APP->>AS: POST token with code + verifier + client authentication
    AS-->>APP: Access token + ID/refresh token if issued
    APP-->>B: HttpOnly/Secure session cookie and clean redirect
    B->>APP: Data request with session cookie
    APP->>API: Bearer access token to API
    API-->>APP: Data within permitted scope
```

Browser cookies must be properly configured with `HttpOnly`, `Secure`, `SameSite`, `Domain`/`Path`, session fixation, and CSRF defenses. A BFF **reduces exposure of refresh tokens to JavaScript** but does not automatically eliminate XSS/CSRF or session cookie hijacking risks.

### SPA: PKCE does not turn the browser into a confidential client

An SPA running in JavaScript cannot protect a static secret from someone controlling the browser/app. Never embed `client_secret` in the bundle and treat it as client protection. If the AS issues a refresh token to a public client, **rotation or sender constraint** is required per OAuth security best practices, along with proper storage/revocation policies. Consider a BFF when the application handles sensitive data.

An authorization code protected by PKCE can still be exploited if a malicious script controls the runtime, or if the application leaks the access token after exchanging the code. PKCE **prevents code interception**, not storage compromises in general.

### Mobile: external user-agent instead of embedded webview

Per RFC 8252, mobile native apps should open login using an **external user-agent** such as the system browser or a secure browser tab, using PKCE and a registered redirect URI. Embedded webviews can allow an app to observe/control the AS login page and credentials.

Private-use URI schemes risk being claimed by another app; claimed HTTPS app links/universal links can provide stronger app association when properly configured. Regardless of redirect type, PKCE, `state`, and callback/issuer checks remain necessary. Never hardcode confidential client secrets in an APK/IPA.

## 12. OIDC Authorization Code flow: when does the ID token appear?

In the **OIDC code flow**, the client typically sends:

```text
response_type=code
scope=openid profile
client_id=orders-web
state=<random-state>
code_challenge=<S256-challenge>
code_challenge_method=S256
nonce=<optional-nonce-according-to-profile>
```

**The authorization response on the callback contains only code and state (plus the issuer param if applicable)**. The ID token **is not issued in the callback URL of the code flow**; it is normally returned at the **token endpoint** after exchanging the code.

| Credential | Sent where? | Critical checks |
|---|---|---|
| Authorization code | Token endpoint of the right AS. | Single-use, expiry, client, redirect URI, PKCE. |
| Access token | Resource server with matching `aud`. | Issuer, signature/introspection, type, `exp`, audience, scope, and data permissions. |
| ID token | OIDC client/RP. | OP signature, `iss`, `aud` containing client ID, timestamps, `nonce`/`azp` when applicable. |
| Refresh token | AS token endpoint. | Client/grant binding, expiry, rotation/reuse detection, or sender constraint. |

**Do not use the ID token as an access token.** Both may be issued by the same AS/OP and share `sub` and `exp`, but their audiences and purposes differ. The code flow does not mean "once the ID token logs the user in, the API grants access"; the API must receive and verify a separate access token.

If the client sent `nonce` in the authorization request, it must compare it against the `nonce` claim in the ID token per OIDC rules. `nonce` is not a replacement for `state` and is not an authorization scope.

## 13. Scope, audience, and resource after code exchange

Suppose the client sends an authorization request containing:

```text
scope=openid orders.read orders.approve
resource=https://api.example.test/orders
```

The AS only permits `orders.read` per policy. The token response may state:

```json
{
  "access_token": "TOKEN_PLACEHOLDER",
  "token_type": "Bearer",
  "scope": "orders.read",
  "expires_in": 600
}
```

This means the client must rely on the **actually granted scope**, not the originally requested scope, to determine permissions. When calling `POST /orders/42/approve`, the resource server must reject the request if the access token lacks `orders.approve`.

**Audience** restricts the recipient. For example, a signed JWT access token contains:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1795410900
}
```

This is an **illustrative payload**, not a signed JWT. `payments-api` must reject this token even if its signature is valid because `aud` is not intended for Payments. `orders-api` must check scope and owner/tenant permissions once the token is valid.

RFC 8707 defines the `resource` parameter when the AS supports resource indicators. Depending on the system, the AS may use the resource identifier to select the token audience; **do not assume `resource` always equals `aud` as an identical string** without a documented contract. Tokens targeting multiple APIs may only be accepted under each resource server's multi-audience policy.

### Authorization codes do not carry direct permissions at the RS

The client cannot send a code to the API and ask the API to infer scopes or roles from the code. API permissions come from an **access token issued by the AS after token exchange and verified by the RS**, combined with the RS's business policies.

## 14. Threats to `response_type=code`

| Threat | How the flaw occurs | Primary mitigations |
|---|---|---|
| **Code interception** | Browser URL, deep link, or proxy leaks code before token exchange. | PKCE S256, single-use code, short TTL, TLS, secure callback. |
| **Authorization code injection** | Attacker injects a code from another transaction into callback. | `state`/session binding, issuer/redirect validation, PKCE, and code binding. |
| **Login CSRF** | Browser forced to receive a callback for another session/identity. | Unpredictable single-use `state`, browser transaction binding, OIDC checks. |
| **Authorization server mix-up** | Client sends AS A's code to AS B's token endpoint. | Issuer/transaction binding, RFC 9207, or appropriate mix-up defenses. |
| **Open redirect** | Callback or intermediate redirect forwards code to attacker domain. | Exact registered redirect URIs, no open-redirect endpoints. |
| **Code replay/race** | Two token requests use the same authorization code. | AS atomically consumes code once; client sends only once. |
| **PKCE downgrade** | Client uses `plain` or omits challenge when policy requires S256. | Enforce S256, never fall back to weaker settings. |
| **Client impersonation** | Public app embeds a secret pretending to be confidential. | Accurate client classification, PKCE, real client authentication where possible. |
| **Referrer/log leakage** | Callback URL with code is recorded in logs/analytics/Referer. | Redaction, `Referrer-Policy`, no third-party assets on callback, clean redirect. |
| **Token substitution** | ID token or code used as API access token. | Token type/profile and audience validation. |
| **Overprivileged scope** | AS grants more rights than needed or RS only checks token validity. | Minimal scopes, resource indicators, proper RS authorization. |
| **Refresh-token misuse** | Client stores refresh token unsafely after code flow. | BFF when suitable, rotation/sender constraint, revocation, protected storage. |

An authorization code does not by itself prove that the legitimate user controls the client. If an attacker controls the client runtime or browser session, additional defensive layers beyond code/PKCE are required.

## 15. Callback URLs, query, `response_mode`, and avoiding code leakage

With `response_type=code`, the authorization response typically uses **query** parameters on the redirect URI. Some ASs support **OAuth 2.0 Form Post Response Mode** to return parameters via a browser HTTP POST instead of a query string.

| Option | How code is received | Advantages | Limitations |
|---|---|---|---|
| **Query (common)** | `GET /callback?code=...&state=...` | Easy integration with web backends and browsers. | Code may end up in URL logs/history/referrer if poorly configured. |
| **`response_mode=form_post` when supported by AS** | Browser POSTs form containing `code`/`state` to callback. | Reduces placing code in URL query strings. | Code still traverses front channel; requires TLS, state verification, CSRF policy, and body redaction. |
| **Fragment** | Browser `#...` fragment. | Suits other flows/response modes per spec. | **Not the default choice for code flow**; avoid drifting into implicit flow/token-in-fragment. |

When using a query callback, the backend should process the code promptly, verify the transaction, and then **redirect to a clean URL** free of `code`, `state`, or sensitive `error_description`. For example:

```http
HTTP/1.1 303 See Other
Location: /app/orders
Cache-Control: no-store
Referrer-Policy: no-referrer
```

These headers/redirects are **supplementary measures**, not replacements for single-use codes/PKCE. On the callback page, avoid loading third-party resources before removing the code from the URL; restrict reverse proxy and server logging so full URL queries with codes are not recorded.

If an application uses `response_mode=form_post`, the CSRF framework must recognize it as a **valid OAuth callback with proper state/binding**, rather than simply disabling CSRF across the entire app. Callback controls must be tailored to the flow.

## 16. Spring Security OAuth2 Client with `response_type=code`

A Spring Boot backend web application can use Spring Security OAuth2 Client/OIDC login to implement the authorization code flow; prefer using the **framework rather than writing custom token exchange/ID token validators**.

Illustrative provider and client configuration (placeholders, no real secrets):

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          orders-login:
            provider: orders-idp
            client-id: "ORDERS_WEB_CLIENT_ID_PLACEHOLDER"
            client-secret: "ORDERS_WEB_CLIENT_SECRET_FROM_SECRET_MANAGER"
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope: openid,profile,orders.read
        provider:
          orders-idp:
            issuer-uri: "https://id.example.test"
```

In real systems, load client ID/secret from protected configuration; never commit secrets to the repository. `issuer-uri` must be a **trusted issuer**, not a value supplied by the client. The framework uses AS/OP metadata to discover endpoints/JWKS where supported, but you still need mix-up policies, callback redirect matching, and proper secure storage.

Illustrative security filter chain configuration:

```java
@Configuration
public class WebClientSecurity {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/", "/health").permitAll()
                .anyRequest().authenticated()
        );

        http.oauth2Login(Customizer.withDefaults());
        http.oauth2Client(Customizer.withDefaults());
        return http.build();
    }
}
```

The snippet omits `import` statements and specific configurations for redirects/sessions/cookies/CSRF. Spring Security can manage `state`, authorization transactions, code exchange, and ID token validation per flow, yet the application must still verify that **PKCE is enabled as required by policy**, issuer/redirect boundaries, session fixation, protection of the authorized-client token store, and scope enforcement when calling APIs.

### Enabling PKCE via resolver configuration

In Spring Security versions providing the corresponding API, `OAuth2AuthorizationRequestResolver` can be customized to add PKCE to the code flow:

```java
@Bean
OAuth2AuthorizationRequestResolver pkceRequestResolver(
        ClientRegistrationRepository registrations) {

    DefaultOAuth2AuthorizationRequestResolver resolver =
            new DefaultOAuth2AuthorizationRequestResolver(
                    registrations, "/oauth2/authorization");

    resolver.setAuthorizationRequestCustomizer(
            OAuth2AuthorizationRequestCustomizers.withPkce());

    return resolver;
}
```

You must **wire this resolver into `oauth2Login().authorizationEndpoint()`** in your application's SecurityFilterChain; merely declaring a bean as above **does not guarantee it will be used**. This is a component example for Spring Security 6.x, not complete production code. Verify the library version, default PKCE behavior for the client type, registered endpoints, and run actual tests confirming that the authorization request carries `code_challenge_method=S256` and the token exchange sends the matching verifier.

For BFF applications, refresh/access tokens should stay on the backend. Never render tokens into HTML/templates just for the browser to read; the browser holds a protected session cookie and the backend calls resource APIs with an access token of the proper audience/scope.

## 17. Authorization Code flow with public clients and token storage

### SPA

An SPA can open the authorization endpoint with `response_type=code`, keep `state` and `code_verifier` per transaction, and then call the token endpoint via `fetch` if the AS supports public clients and proper CORS. **CORS alone does not make the flow secure**: PKCE, exact redirects, issuer binding, and XSS prevention are still required.

If the AS issues a refresh token to an SPA, per OAuth 2.0 Security BCP, public clients need **refresh token rotation or sender constraints** under appropriate policy. Do not store long-lived refresh tokens in browser storage easily readable by JavaScript without evaluating XSS risks; consider a BFF when feasible.

### Native/mobile

Mobile apps use an external user-agent and PKCE; after token exchange, store refresh tokens in **iOS Keychain** or encrypted storage backed by **Android Keystore** per architecture. Do not embed client secrets in the package. On logout, clear local tokens, revoke refresh tokens/grants at the AS if supported, and handle unexpired access tokens per RS mechanisms.

### Token storage does not directly relate to `response_type` but affects security

`response_type=code` determines how the AS returns the **authorization response**. It **does not** dictate where the client stores access tokens, whether a refresh token is granted, or whether the RS uses JWT or opaque tokens. Decisions about storage, rotation, revocation, TTL, audience, and scope belong to subsequent layers of the token lifecycle.

## 18. Resource server verifies tokens after code exchange

After the token endpoint issues an access token, the client calls the Orders API:

```http
GET /api/orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_EXAMPLE
```

The resource server must verify:

1. **Issuer/trust anchor:** the token was issued by an authorized AS; never fetch JWKS from arbitrary issuers/headers.
2. **Validity:** JWT signature/algorithm/key/type/claims or opaque introspection `active` from a trusted AS.
3. **Timestamps:** `exp`, `nbf`, and clock skew policy; revocation state if required by the system.
4. **Audience:** token is intended for `orders-api`, not solely `payments-api` or the OIDC client.
5. **Scope:** the read endpoint requires `orders.read` per contract; never use the scope requested in the authorize request in place of the token's scope.
6. **Data permissions:** the subject is authorized for order `42`, matching tenant, and business conditions.

```mermaid
flowchart TD
    C[Authorization Code exchanged] --> AT[Access token]
    AT --> V{JWT/opaque validation valid?}
    V -- No --> E[401 Unauthorized]
    V -- Yes --> A{Audience matches Resource Server?}
    A -- No --> E
    A -- Yes --> S{Scope sufficient for endpoint?}
    S -- No --> F[403 Forbidden]
    S -- Yes --> O{Owner / tenant / policy allows?}
    O -- No --> F
    O -- Yes --> OK[Execute operation]
```

**With self-contained JWTs**, the RS may not know a token was revoked before `exp` without a denylist/introspection. **With opaque tokens**, introspection can detect `active=false`, though caching can delay updates. Even after a proper code flow, a stolen still-valid bearer access token can still be replayed within its granted audience/scope.

## 19. Errors and HTTP responses to distinguish

| Stage | Scenario | Typical handling |
|---|---|---|
| Authorization request | `response_type` unsupported by AS. | Authorization error `unsupported_response_type` if redirect is valid; AS does not redirect to invalid URI. |
| Authorization request | Unregistered `redirect_uri`. | Reject without arbitrarily sending code/error to that URI. |
| Authorization request | User denies consent. | Callback error `access_denied` if redirect is valid, with `state` when present. |
| Callback | `state` wrong or missing relative to transaction. | Abort transaction, do not exchange code. |
| Callback | `iss` does not match selected AS when applicable. | Block mix-up, do not send code to wrong token endpoint. |
| Token request | Wrong `code_verifier`, expired/used code. | `invalid_grant` (typically HTTP 400). |
| Token request | Wrong confidential client authentication. | `invalid_client` per token endpoint rules. |
| Token request | Code belongs to another client/redirect. | Reject exchange, typically `invalid_grant`. |
| Resource API | Access token has wrong issuer/audience/time/type or signature. | Typically HTTP `401 invalid_token`. |
| Resource API | Valid token but missing scope. | Typically HTTP `403 insufficient_scope`. |
| Resource API | Sufficient scope but unauthorized for record. | HTTP `403` or `404` per data policy. |

Do not equate `invalid_grant` at the token endpoint with `invalid_token` at the resource server. They belong to **different steps and credential objects**.

## 20. `response_type=code` test matrix

Assume AS `https://id.example.test`, client `orders-web`, registered redirect URI, PKCE S256, and Orders API with audience `orders-api`.

| ID | Scenario | Expected result |
|---|---|---|
| C01 | Authorization request has `response_type=code`, valid client/redirect/scope. | AS completes authentication/consent when needed and returns code. |
| C02 | `response_type=token` on a system supporting only code. | AS rejects per profile, does not issue access token directly. |
| C03 | Missing `response_type` or malformed syntax. | Request rejected. |
| C04 | `client_id` has no valid registration. | No code/token issued. |
| C05 | `redirect_uri` points to attacker domain or open redirect. | Do not redirect code to that URI. |
| C06 | Authorization response omits `state` when client sent state. | Client rejects callback. |
| C07 | `state` differs from pending transaction. | Client rejects, does not exchange code. |
| C08 | Callback `state` replayed after already being processed. | No new session/token exchange created. |
| C09 | Multi-AS client receives `iss` different from selected AS. | Block mix-up, do not send code to another token endpoint. |
| C10 | Valid `code_challenge_method=S256` and token request has matching verifier. | Exchange succeeds if all other conditions pass. |
| C11 | Token request uses wrong `code_verifier`. | AS returns `invalid_grant`. |
| C12 | PKCE omitted when required by client/profile. | AS rejects per policy. |
| C13 | Client tries to downgrade to `plain` when policy requires S256. | AS rejects. |
| C14 | Code reused a second time. | AS rejects replay, issues no additional tokens. |
| C15 | Two concurrent token requests use the same code. | At most one consumption succeeds; atomicity guaranteed. |
| C16 | Code expired before exchange. | Rejected `invalid_grant`. |
| C17 | Client A's code exchanged by Client B. | Rejected due to client binding. |
| C18 | `redirect_uri` in token request differs from authorization transaction. | AS rejects. |
| C19 | Confidential client sends wrong secret. | Client authentication rejected. |
| C20 | Public SPA/mobile embeds a client secret in bundle. | Architecture/security test catches client misclassification. |
| C21 | OIDC code flow: callback has code but no token response yet. | Client does not establish authenticated session prematurely. |
| C22 | ID token `aud` has wrong client ID or invalid signature. | OIDC client rejects after token exchange. |
| C23 | `nonce` sent in authorize request but ID token nonce mismatches. | OIDC client rejects. |
| C24 | AS grants narrower scope than requested by client. | Client/RS rely on granted scope, not initial request. |
| C25 | Access JWT for `payments-api` sent to `orders-api`. | RS rejects due to wrong audience. |
| C26 | Valid audience access token missing `orders.approve`. | Approve API rejects `403`. |
| C27 | Token has read scope but order belongs to another tenant. | RS rejects per object-level authorization. |
| C28 | Client sends authorization code instead of bearer access token. | RS rejects wrong credential type. |
| C29 | BFF receives callback, code URL remains in analytics/referrer. | Redaction/clean-redirect security test fails. |
| C30 | Form-post response mode supported by AS. | Client accepts POST callback, checks state/issuer and CSRF binding properly. |
| C31 | Token endpoint times out after AS already consumed code. | Do not retry indefinitely; handle uncertain outcome and new authorization. |
| C32 | Token response includes refresh token for public client. | Rotation/sender constraint and secure storage tested. |
| C33 | Mobile uses embedded webview instead of external user-agent. | Flagged as non-compliant with RFC 8252. |
| C34 | Logout/revocation after code exchange while access JWT is unexpired. | Test demonstrates revocation gap when RS validates only self-contained tokens. |
| C35 | Opaque access token introspection returns `active=false`. | RS rejects even though prior code flow succeeded. |
| C36 | Missing authorization on a new route. | Default deny; do not infer permissions simply because user is signed in. |

### Test layering

- **Unit tests:** PKCE verifier/challenge, state transactions, exact redirect URI, issuer binding, callback parsing.
- **Integration tests with test AS:** actually issue authorization codes, exchange at token endpoint, one-time codes, PKCE S256, client/redirect binding, and token response.
- **Browser end-to-end tests:** query or form-post redirects, session cookies, history/referrer/logs, login CSRF, multiple tabs, and back button.
- **Resource server integration tests:** JWT signature/audience/scope/expiry, opaque introspection, tenant/owner rights, revocation/caching.
- **Mobile tests:** external user-agent, deep/app links, state/issuer, Keychain/Keystore, background resume.

A test using a fake `Authentication` or Spring Security Test `jwt()` can check route authorization, but **does not prove the AS checked PKCE or the resource server verified a real JWT signature**. Keep test layers clearly separated.

## 21. Auditing without leaking codes or tokens

Events that can be logged:

| Event | Appropriate minimal data |
|---|---|
| `AUTHORIZATION_STARTED` | Transaction reference, client ID, expected issuer, redirect URI reference, timestamp. |
| `AUTHORIZATION_CALLBACK_RECEIVED` | Outcome, verified issuer, state-match flag, request/trace ID. |
| `TOKEN_EXCHANGE_SUCCEEDED` | Client reference, grant reference, granted scope, event time; **never log tokens**. |
| `TOKEN_EXCHANGE_REJECTED` | `invalid_grant`/`invalid_client` code and policy version. |
| `CODE_REPLAY_DETECTED` | Safe code digest/reference, client/grant context, outcome. |
| `RESOURCE_ACCESS_DENIED` | Verified principal, audience, required scope, reason code, resource reference. |

**Do not log** raw authorization codes, `code_verifier`, access tokens, refresh tokens, ID tokens, client secrets, session cookies, `Authorization` headers, or full callback queries. For correlation, use transaction IDs or key-managed HMAC/digests, never credentials as log identifiers.

A `TOKEN_EXCHANGE_SUCCEEDED` event **does not prove** subsequent RS requests are authorized; resource-level authorization must still be checked independently.

## 22. Case studies

### A. Callback has a code but wrong state

The application started login transaction T1. The callback contains an apparently valid code, but `state` does not equal the stored state.

**Conclusion:** Reject the callback and do not send the code to the token endpoint. Exchanging the code anyway risks accepting a mismatched response or falling victim to login CSRF/code injection.

### B. Code is copied while PKCE verifier stays secret

An attacker reads the code from the callback URL, but does not possess the matching `code_verifier`.

**Conclusion:** With an AS properly enforcing PKCE S256, the attacker cannot exchange the code using only the code string. The client must still prevent code leakage, protect the verifier, enforce short TTLs, and keep codes single-use.

### C. Client sends a code to another issuer's token endpoint

A client supports two identity providers; a callback from issuer A is attached to a transaction for issuer B.

**Conclusion:** Must be blocked via issuer/transaction binding and mix-up defenses. Never probe multiple token endpoints with a code to see which one "accepts it".

### D. OIDC callback has no ID token

After `response_type=code`, the callback contains only `code` and `state`. A developer files a bug because `id_token` is absent from the URL.

**Conclusion:** That is normal behavior for the OIDC Authorization Code flow. The client exchanges the code at the token endpoint, then receives and verifies the ID token if OIDC was validly requested/issued.

### E. AS issued an access token, but the API denies access

The token has `aud=orders-api` and `scope=orders.read`, yet the client calls the order-approval API.

**Conclusion:** A successful code flow does not mean all permissions are granted. The resource server requires `orders.approve` and business checks, typically returning `403 insufficient_scope`.

### F. Code was exchanged, then browser retries callback

The browser reloads an old callback carrying a previously used code. The client attempts token exchange again and gets `invalid_grant`.

**Conclusion:** Do not retry old codes or treat this as a reason to relax single-use codes. The BFF should redirect the user to a clean URL after callback, mark the transaction completed, and start a new authorization flow if needed.

### Self-check questions

1. At which two endpoints do `response_type=code` and `grant_type=authorization_code` appear?
2. Why does the callback response carry a code instead of an access token?
3. At which steps are PKCE `code_challenge` and `code_verifier` sent?
4. Why doesn't PKCE S256 automatically replace `state` and issuer binding?
5. What information must an AS bind an authorization code to?
6. Why must a code be single-use, even under two concurrent requests?
7. When does the OIDC ID token appear in a pure code flow, and who verifies it?
8. Why can `scope` in the authorize request differ from the access token's scope?
9. How do SPA and web BFF clients differ in where they store the verifier, tokens, and client secret?
10. What does `response_mode=form_post` solve, and what does it not solve?
11. What audience/scope must the resource server check after the code has been exchanged?
12. Why can a stolen access token still be accepted by the RS even if the authorization code used proper PKCE?

## 23. Key takeaways

- **`response_type=code` selects the Authorization Code response**, where the browser redirect carries a short-lived code rather than carrying the access token directly.
- **Token exchange is a separate step**: `grant_type=authorization_code` at the token endpoint, including the code, `code_verifier`, and client authentication when applicable.
- **PKCE S256, state, redirect URI, and issuer binding** are critical defense layers against code interception, login CSRF, code injection, and AS mix-up.
- **Authorization codes are bound to client/redirect/PKCE, expire quickly, and are single-use**; never send a code to a resource API as a Bearer token.
- **OIDC ID tokens are issued at the token endpoint in the code flow**, intended for the OIDC client; business APIs use appropriate access tokens.
- **Requested scope is not granted scope; resource/audience must match the API**. Resource servers continue verifying JWT/opaque tokens, `iss`, `aud`, `exp`, scope, tenant, and owner.
- **BFF, SPA, and mobile share the flow but have different trust boundaries**: confidential client authentication on the backend; public clients use PKCE without static secrets; mobile uses an external user-agent.
- **Never log codes, verifiers, or tokens in logs/URLs unnecessarily**; process the callback and redirect to a clean URL when appropriate.
- **The code flow does not by itself prevent tokens from being stolen or replayed after issuance**; access-token lifetime, refresh rotation, revocation, sender constraints, and storage protection remain vital.

### Reference standards

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Authorization Code grant, `response_type=code`, token exchange, and error codes.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): verifier, challenge, S256, and anti-code-interception.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): PKCE, mix-up defenses, redirects, and token protection.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): issuer in authorization responses and mix-up defense.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): external user-agent, native redirects, and PKCE.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource indicators and audience.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): access tokens for RS, `invalid_token`, `insufficient_scope`.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): claims, token type, audience, and JWT access token validation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662) and [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): status and revocation of access/refresh tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): OIDC code flow, ID token, nonce, audience, and validation.
- [OAuth 2.0 Form Post Response Mode](https://openid.net/specs/oauth-v2-form-post-response-mode-1_0.html): returning authorization responses via form POST.
- [Spring Security — OAuth 2.0 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html) and [OAuth 2.0 Client Core](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/core.html): integrating authorization code/OIDC clients with Spring.
