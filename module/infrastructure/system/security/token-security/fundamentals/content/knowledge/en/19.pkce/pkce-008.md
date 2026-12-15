# PKCE and confidential client

## Learning objectives

In the **Token Security Fundamentals** course, **Proof Key for Code Exchange (PKCE)** is often introduced as a defense for **public clients** such as mobile apps or SPAs. A common point of confusion is: **if a confidential client already has a client secret, private-key JWT, or mTLS to authenticate with the Authorization Server, does it still need PKCE?**

**Yes — confidential clients should use PKCE when running the Authorization Code flow, even when they also authenticate at the token endpoint.** The two mechanisms protect different trust assumptions: client authentication proves the application's identity at the token endpoint, whereas PKCE binds **a transaction's authorization code** to the party that created the **code verifier** for that transaction. PKCE is an additional layer of protection; it does not make client secrets redundant, nor does it replace callback, session, or token access validation.

After this lesson, you will be able to:

1. Distinguish **confidential client**, **public client**, **client authentication**, **PKCE**, `state`, and **sender-constrained tokens**.
2. Explain why a confidential client still faces **authorization code interception**, **code injection**, or **transaction substitution** risks even while keeping its client secret safe.
3. Generate **`code_verifier`** accurately, compute **`code_challenge`** via `S256` per RFC 7636, and interpret verification at the token endpoint.
4. Trace the full **Authorization Code + PKCE + client authentication** flow for a web backend/Backend for Frontend (BFF).
5. Manage transaction binding with `state`, session, issuer, redirect URI, and expiration; prevent `code_verifier` leakage via URLs/logs.
6. Configure a **Spring Security** example so a confidential OAuth Client actively uses PKCE; understand the distinct duties of Client and Authorization Server.
7. Analyze implementation bugs, token issuance/validation, token theft or replay risks, and construct a test matrix.

## 1. What is a confidential client?

OAuth 2.0 classifies **Clients** based on their **ability to protect authentication credentials** within their deployment environment.

| Client type | Example | Ability to keep credentials secret | Key considerations |
|---|---|---|---|
| **Public client** | SPA acting directly as OAuth Client, mobile/native app, user-distributed applications. | Cannot protect a shared client secret as a true secret from environment users. | Use Authorization Code + PKCE and protect callbacks, token storage, XSS/callback interception. |
| **Confidential client** | Web backend, BFF, service running on controlled infrastructure. | Capable of protecting client secrets, private keys, or TLS client certificates if properly configured/operated. | Still needs PKCE when using Authorization Code, alongside client authentication and session controls. |

A **web app with both browser JavaScript and a backend** must identify *which component acts as the OAuth Client*. If the BFF holds credentials, initiates authorization requests, handles callbacks, and exchanges codes **server-side**, the BFF can be a confidential OAuth Client. That **does not magically make browser JavaScript a confidential client**.

### Common points of confusion

- `client_id` is an **identifier**, not a secret; anyone can know it.
- **Client secret** proves authority to use a confidential client's credentials to the AS within the registered mechanism.
- **`code_verifier`** is a **short-lived, per-authorization secret** to complete PKCE.
- **Authorization code** is a temporary value returned via the front channel (browser/redirect), **not an access token**.
- **Access token** is issued at the token endpoint and used only at Resource Servers matching its audience/scope.
- **OIDC ID token** is intended for the Client/Relying Party, not as a substitute for an access token at APIs.

## 2. What does PKCE protect?

**PKCE (RFC 7636)** creates a cryptographic link between:

1. **Initiating the authorization request:** the Client generates a secret `code_verifier` and sends its **public derivation** `code_challenge` to the authorization endpoint.
2. **Exchanging the authorization code:** the Client sends **`code_verifier`** to the token endpoint; the AS proves the verifier matches the challenge bound to **that exact authorization code**.

~~~text
Created inside Client:
    code_verifier  = high-entropy random value, unique per transaction
    code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
    method         = S256

Authorization request:
    client_id, redirect_uri, state, scope,
    code_challenge, code_challenge_method=S256

Token request:
    authorization_code, redirect_uri, code_verifier,
    client authentication if Client is confidential

Authorization Server:
    verify code belongs to client and transaction
    AND compute S256(code_verifier) == stored code_challenge
    AND enforce single-use, TTL, grant and client authentication
~~~

`code_challenge` does not need to be kept secret; it travels over the front channel. **`code_verifier` must never be sent in the authorization request**: it is used only at the token endpoint over HTTPS during code exchange.

### What problem does PKCE solve?

Suppose an attacker acquires an authorization code from a callback/log/redirect. If the token endpoint demands the right unexposed verifier, **holding only the code is insufficient** to exchange it for an access token. PKCE also reduces the risk of certain **code injection / authorization response substitution** attacks, where a code from another transaction is planted into a callback for a legitimate Client to exchange on the attacker's behalf: the code from the attacker's transaction mismatches the verifier the Client stored for the current flow.

**Limitation:** PKCE does not automatically stop every form of token theft. If an attacker controls the server holding the verifier, hijacks the session, steals both code and verifier, or obtains an issued access token, additional corresponding defenses are needed.

## 3. A confidential client already has client authentication — why still use PKCE?

### Two different validation checks

| Mechanism | Who supplies the proof? | What is it bound to? | Question answered |
|---|---|---|---|
| **Client authentication** | Client secret, signed assertion, or mTLS client certificate. | **Registered Client identity/credential**, usually spanning many transactions. | "Can the caller at the token endpoint prove possession of the confidential client's credentials?" |
| **PKCE** | `code_verifier` randomly generated and kept for **one transaction**. | **Authorization code** issued from the authorization request carrying the challenge. | "Is this code being exchanged in the exact context that holds the original verifier?" |
| **`state` / transaction binding** | Random value bound to session and authorization request. | **Authorization response ↔ initiating transaction** on Client. | "Does this callback belong to a pending login/connection attempt?" |
| **OIDC `nonce`** (when used) | Value bound to request and ID token per OIDC. | **ID token / user authentication**. | "Does this ID token match the OIDC transaction and nonce requirement?" |
| **DPoP/mTLS-bound access token** | Private key/proof or certificate at **RS call time**. | **Issued access token** with sender key/cert. | "Can the current caller use the key/certificate bound to the token?" |

**None of these mechanisms is another name for any other.**

### Scenario 1 — Attacker steals only the authorization code

When a confidential client protects its client secret well, an external attacker normally **cannot** exchange the code alone at the token endpoint because they cannot authenticate as the Client. Still, PKCE remains an **independent defense layer**:

- If configuration errors, credential leaks, or multiple components sharing client authentication occur, anyone holding only the code still needs the **exact transaction's verifier**.
- If an authorization code leaks via an unexpected channel, the verifier reduces the chance of unauthorized code exchange when client authentication alone proves insufficient in actual deployment configs.

Do not conclude that client authentication is **useless** or that PKCE **guarantees complete safety** if secrets leak; both secrets could leak together if stored inside a compromised environment.

### Scenario 2 — Authorization code injected into the Client's callback

This scenario is especially relevant to confidential clients.

An attacker tries sending an **authorization code issued in a different transaction** to the legitimate Client's callback. If the Client lacks transaction binding and unwittingly exchanges that code using **its own client credentials**, it could create a session or token context for the wrong user — even though the secret **was never compromised**.

PKCE mitigates this because the Client stores a verifier **dedicated to its pending request**. A code taken from another transaction was bound by the AS to a different challenge, mismatching the verifier the Client sends for the current attempt. **`state`, issuer/authorization response verification, and session binding** remain crucial because code injection has multiple variants.

### Scenario 3 — Browser and backend live across different boundaries

A confidential BFF client:

- Keeps `client_secret` in a secret manager.
- Creates `code_verifier` and stores it in a **server-side** session/transaction store.
- Routes the browser through the AS via a redirect carrying `code_challenge`.
- Receives the callback with the code, then exchanges it on the backend using both **verifier** and **client authentication**.

The word "confidential" describes the ability to hold **client credentials**, not an assertion that the browser **front channel** cannot be attacked. That is why PKCE remains valuable.

## 4. Generating `code_verifier` properly

RFC 7636 requires `code_verifier` to:

- Be **43–128 characters** long.
- Contain only standard *unreserved* characters: letters `A–Z`, `a–z`, digits `0–9`, and `-`, `.`, `_`, `~`.
- Be **unpredictable**, generated fresh per authorization transaction; the recommended approach generates **32 cryptographic random bytes** and Base64URL-encodes them **without padding** for a **43-character** string.

Do not use:

~~~text
code_verifier = "123456"
code_verifier = client_id + current_timestamp
code_verifier = sha256(client_secret)  # reused across transactions
code_verifier = httpSessionId
code_verifier = email or user ID
~~~

Those approaches fail length/entropy requirements or make the verifier predictable and reusable. **Never reuse a shared verifier across multiple users or multiple login attempts**.

### Java illustration generating a verifier/challenge pair

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;

record PkceValues(String verifier, String challenge) {}

final class PkceGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder BASE64URL =
            Base64.getUrlEncoder().withoutPadding();

    static PkceValues generate() throws NoSuchAlgorithmException {
        byte[] randomBytes = new byte[32]; // 256-bit entropy
        RANDOM.nextBytes(randomBytes);

        String verifier = BASE64URL.encodeToString(randomBytes);
        byte[] sha256 = MessageDigest.getInstance("SHA-256").digest(
                verifier.getBytes(StandardCharsets.US_ASCII));
        String challenge = BASE64URL.encodeToString(sha256);
        return new PkceValues(verifier, challenge);
    }
}
~~~

From 32 random bytes, unpadded Base64URL yields **43 characters** in the permitted PKCE charset. `challenge` is computed over the **ASCII verifier string**, not directly over the initial 32 random bytes. Never replace `SecureRandom` with `Random` or append timestamps.

**The example only generates PKCE values**, not a functioning OAuth Client. When using Spring Security or an OAuth library with PKCE support, prefer library facilities rather than re-implementing the full protocol logic yourself.

### S256 formula

\[
\operatorname{code\_challenge}
=\operatorname{BASE64URL\_NO\_PADDING}
\left(\operatorname{SHA256}\left(\operatorname{ASCII}(\operatorname{code\_verifier})\right)\right)
\]

This is **SHA-256**, not asymmetric encryption, does not use the client secret as a key, and is not an HMAC.

### RFC 7636 test vector

~~~text
code_verifier:
  dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk

code_challenge_method:
  S256

code_challenge:
  E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
~~~

If an `S256` implementation does not produce this challenge from the corresponding verifier, check **ASCII**, SHA-256, **Base64URL** (not standard Base64), and removal of `=` padding.

## 5. Authorization Code + PKCE flow for a confidential client

Assume:

~~~text
OAuth Client:          shop-bff
Client type:           confidential
Authorization Server:  https://auth.example.test
Redirect URI:          https://shop.example.test/login/oauth2/code/shop
Resource Server:       orders-api
Requested scope:       openid orders:read
PKCE method:           S256
Client authentication: client_secret_basic (illustrative)
~~~

### Sequence diagram

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant C as Shop BFF (confidential client)
    participant AS as Authorization Server
    participant RS as Orders API
    U->>B: Sign in to view orders
    B->>C: GET /login
    C->>C: Create state S, verifier V, challenge S256(V)
    C->>C: Store S, V, issuer, and context in transaction store
    C-->>B: Redirect to AS with challenge and state
    B->>AS: GET /authorize, client_id, state, S256 challenge
    AS->>AS: Verify client registration, redirect, login/consent
    AS-->>B: Redirect with code K and state S
    B->>C: GET callback?code=K&state=S
    C->>C: Verify state, issuer, session, matching transaction
    C->>AS: POST /token: K + V + client_secret_basic over HTTPS
    AS->>AS: Verify client auth, code, PKCE, redirect, TTL, one-time
    AS-->>C: Access token for orders-api; ID token if OIDC
    C->>C: Store tokens server-side, create or rotate session
    C-->>B: Set-Cookie session HttpOnly; Secure
    B->>C: GET /orders with session cookie
    C->>RS: Authorization: Bearer access token for Orders
    RS->>RS: Verify iss/aud/scope/exp and owner/tenant
    RS-->>C: Only permitted orders
~~~

Arrows omit browser redirect hops for brevity. This flow **does not promise the AS always shows a consent screen**: if permissions were already validly granted or policy permits, the AS may skip showing a new screen.

### Step 1 — Confidential client initiates transaction

Backend creates:

~~~text
transaction_id  = <RANDOM_ID>
browser_session = <SERVER_SIDE_SESSION_REFERENCE>
state           = <RANDOM_STATE>
code_verifier   = <FRESH_43_TO_128_CHAR_VERIFIER>
code_challenge  = S256(code_verifier)
code_method     = S256
issuer          = https://auth.example.test
redirect_uri    = https://shop.example.test/login/oauth2/code/shop
resource        = https://api.example.test/orders
requested_scope = {openid, orders:read}
created_at      = <TIMESTAMP>
~~~

`state`, verifier, and issuer must **belong to the same transaction**. The backend persists the verifier **server-side** linked to the browser session, enforces a TTL, and marks the transaction finished after callback. Never let the browser self-assert the verifier during code exchange.

### Step 2 — Redirect browser to authorization endpoint

~~~http
GET /authorize?response_type=code&client_id=shop-bff&redirect_uri=https%3A%2F%2Fshop.example.test%2Flogin%2Foauth2%2Fcode%2Fshop&scope=openid%20orders%3Aread&state=<RANDOM_STATE>&code_challenge=<BASE64URL_S256_CHALLENGE>&code_challenge_method=S256&resource=https%3A%2F%2Fapi.example.test%2Forders HTTP/1.1
Host: auth.example.test
~~~

This is an illustrative request with placeholders. `resource` is an **RFC 8707** parameter if supported by the AS; it is not mandatory for PKCE. With OIDC, the Client may also need `nonce` and response bindings per profile.

**Never place `code_verifier` or `client_secret` in the authorization URL.** Only the derived challenge appears here.

### Step 3 — AS issues authorization code

The AS validates client registration, redirect URI, user authentication/consent/policy, then binds **challenge + method** to authorization code K:

~~~text
authorization_code K:
  client_id       = shop-bff
  redirect_uri    = https://shop.example.test/login/oauth2/code/shop
  code_challenge  = <BASE64URL_S256_CHALLENGE>
  challenge_method= S256
  subject         = user-123
  scope           = {openid, orders:read}
  resource        = orders-api
  expires_at      = <SHORT_EXPIRY>
  consumed        = false
~~~

This is a **conceptual storage structure**, not a mandatory OAuth schema. The code must be **short-lived**, **single-use**, and bound to client/redirect/grant.

### Step 4 — Browser returns to callback

~~~http
GET /login/oauth2/code/shop?code=<AUTH_CODE_K>&state=<RANDOM_STATE> HTTP/1.1
Host: shop.example.test
~~~

The Client **does not** simply extract `code` and exchange it immediately. It must match `state` against the transaction/session, verify the AS/issuer per profile, and confirm the callback has not already been processed. If the callback has a missing/wrong state, mismatched session, or expired transaction, **reject**.

### Step 5 — Confidential client exchanges code using both PKCE and client authentication

~~~http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <BASE64_STANDARD_ENCODED_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code&code=<AUTH_CODE_K>&redirect_uri=https%3A%2F%2Fshop.example.test%2Flogin%2Foauth2%2Fcode%2Fshop&code_verifier=<ORIGINAL_CODE_VERIFIER>
~~~

Only one **client authentication method** applies per client registration. For `client_secret_basic`, the Basic header uses **standard Base64** per RFC 6749 section `2.3.1`, not Base64URL; an OAuth library should build the header to avoid encoding bugs.

If the AS uses **private_key_jwt** or **mTLS** to authenticate the confidential client, client authentication switches to that registered method; **`code_verifier` is still required** whenever the transaction demands PKCE.

### Step 6 — AS verifies all bindings concurrently

The AS does not check only "valid client secret" or "valid verifier hash". All required conditions must hold:

~~~text
token_request_allowed iff:
    client authenticated according to its registration
    AND grant_type == authorization_code
    AND code exists, not expired, not consumed
    AND code.client_id == authenticated_client_id
    AND redirect_uri matches code/authorization request
    AND transaction had code_challenge_method == S256
    AND BASE64URL(SHA256(ASCII(code_verifier))) == stored_code_challenge
    AND grant/subject/resource/scopes still pass required policy
~~~

The AS then **consumes the code atomically** to block two requests from exchanging the same code. Cryptographic comparisons should use a library with appropriate matching rather than custom `substring` shortcuts or imprecise equality.

### Step 7 — Token issued for intended purpose

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<ACCESS_TOKEN_FOR_ORDERS>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "id_token": "<ID_TOKEN_IF_OIDC>"
}
~~~

This is an abbreviated **illustrative OIDC + OAuth response**; the ID token is present only if the corresponding OIDC flow issued one. The access token can be **JWT or opaque**; PKCE does not dictate token format. If the AS issues a refresh token, the Client must store/revoke it separately per grant and policy.

### Step 8 — Resource Server still enforces authorization

Orders API validates **issuer, signature/introspection, audience, expiration, scope, principal, and per-order permissions**. PKCE fulfilled its objective at **token exchange** and does not prove that the current caller to the RS holds a sender-constrained key.

## 6. `S256` and `plain`: no downgrades

RFC 7636 describes two challenge methods:

| Method | How challenge is derived | Assessment |
|---|---|---|
| **`S256`** | `BASE64URL(SHA256(ASCII(code_verifier)))`, no padding. | **Standard choice to use** whenever client and AS support SHA-256. |
| **`plain`** | `code_challenge = code_verifier`. | Relevant only for constrained legacy compatibility; exposes verifier on front channel and must not be chosen when S256 is available. |

### Why is `plain` problematic?

With `plain`, `code_verifier` **equals** `code_challenge` in the authorization request. Any observer of the authorization request immediately obtains the verifier, weakening the goal of keeping the verifier off the front channel. Thus **confidential clients old and new should use S256**.

### Do not accept downgrades

Wrong scenario:

~~~text
Client created an S256 challenge for the transaction.
Attacker modifies or strips the code_challenge_method parameter.
AS silently switches to plain or skips PKCE checking.
=> PKCE protection is lost.
~~~

What must be enforced:

1. **Client sends `code_challenge_method=S256` explicitly.**
2. **AS stores accepted method/challenge** with the code, never relying on choices in the token request.
3. **If client registration/policy requires PKCE**, requests omitting a challenge must never default to issuing a non-PKCE code.
4. If the AS mandates S256, `plain` or unsupported methods must be rejected rather than fallen back on.
5. **Client must never resend a non-PKCE request** when the AS reports a challenge error.

## 7. PKCE does not replace `state`, issuer, or session controls

Secure design for a confidential client requires **transaction binding** across multiple layers.

### Role of `state`

`state` is typically generated with sufficient randomness by the Client, stored bound to the browser session, and compared upon receiving the authorization response. It protects **request/response correlation** and mitigates forms of **OAuth login CSRF/response injection**. PKCE can also contribute to CSRF protection under certain implementation conditions, yet **never drop `state` merely because PKCE exists** if callback/session design needs that binding.

### Role of `iss` with multiple ASs

If a Client supports multiple issuers, the callback needs more than matching state; the Client must identify **which AS issued the response**. Use `iss` in the authorization response per **RFC 9207** or profile-supported issuer-binding/mix-up defenses. Never take a code from AS A and call AS B's token endpoint.

### Session binding and session fixation

When a user initiates login:

~~~text
browser session A:
    pending_state     = S1
    pending_verifier  = V1
    issuer            = AS-A
    redirect_uri      = callback-A
    expiration        = short TTL
~~~

The callback must be resolved **within that exact session A**. If a code from transaction B arrives on A's callback, never pull B's verifier V2 arbitrarily. After successful sign-in, **rotate the session ID** for session fixation protection.

### OIDC `nonce` and ID tokens

With OpenID Connect, the Client/Relying Party must also validate the ID token per OIDC: **signature, issuer, audience (typically client ID), expiration, and nonce if used or required by profile**. PKCE does not turn an ID token into an access token, nor replace OIDC validation.

### OAuth consent and policy

A user consenting to `orders:read` does not permit the Client to grab `orders:write` in the token request. PKCE only binds the code to the verifier; **scope/resource/tenant remain governed by the AS**, and the RS still enforces object permissions.

## 8. Where should a confidential client keep `code_verifier`?

### BFF/server-side model

A typical fit:

~~~text
Browser:
    random session cookie only, Secure; HttpOnly; SameSite

BFF/server:
    transaction store:
        state -> {verifier, issuer, redirect_uri, resource,
                  scope, browser_session, expiry, used}
    token store:
        access token/refresh token protected server-side

Authorization Server:
    authorization code -> {challenge, method, client_id, grant, expiry, used}
~~~

**Never store `code_verifier` in URLs, browser history, frontend JavaScript, localStorage, HTML responses, access logs, reverse-proxy logs, or analytics.** If it must cross into another component of the same backend, protect its confidentiality and integrity across the trust boundary.

### Multi-instance / load balancing

When a BFF runs multiple instances:

1. Store authorization request state in a **protected shared session store** or an equivalent protected transaction state design.
2. Callbacks hitting another instance still resolve the right **verifier by state/session**.
3. Never use a single global static variable like `currentVerifier` across the system.
4. Enforce short TTLs, delete or mark **consumed** on completion, and handle concurrent callbacks atomically.
5. Partition secrets by tenant/client/issuer to prevent **picking the wrong verifier** when users open multiple tabs or connect to multiple ASs.

### Opening multiple tabs simultaneously

If a user initiates two transactions:

~~~text
Tab 1: state S1, verifier V1, challenge C1
Tab 2: state S2, verifier V2, challenge C2
~~~

The Client must **keep both transactions separate**. Storing only one `code_verifier` in the session and overwriting it on a new initiation causes `invalid_grant` or context confusion when Tab 1's callback arrives later.

### Cookies are not a default secret vault

An `HttpOnly; Secure` cookie limits script access and mandates secure transport, yet placing the verifier directly in a browser-side cookie still sends the verifier on requests and risks leaks via cookie logging or the device. For a **confidential BFF**, it is usually better to **keep the verifier on the server** while the browser holds only a session reference. If using a protected stateless transaction mechanism, evaluate encryption/integrity, keys, replay, length, and sharing scope; never Base64-encode a verifier and treat it as secret.

## 9. Client authentication during code exchange

A confidential client can use various authentication methods at the AS. PKCE adds onto the **same token request** without making the client authentication method optional.

| Method | Client proof | Interaction with PKCE |
|---|---|---|
| **`client_secret_basic`** | HTTP Basic header with client ID/secret per registered method. | Code exchange request **still sends `code_verifier`**. |
| **`client_secret_post`** (if supported by profile/AS) | Client ID/secret in form body over HTTPS. | PKCE does not replace secret; weigh security and recommended methods. |
| **`private_key_jwt`** | Client assertion JWT signed with registered private key. | AS checks assertion and PKCE **independently**. |
| **mTLS client authentication** | Client certificate/key in TLS handshake. | AS verifies TLS identity and `code_verifier`. |

### Key rules

- **Client ID is not client authentication**; apply the registered method when required by the AS.
- Never put both Basic and client secret in the body on the same request "just in case"; apply **one appropriate client authentication method**.
- Secrets/private keys typically outlive **one authorization transaction**; the verifier is a **one-time** secret that must expire once the transaction ends.
- If `private_key_jwt` or mTLS fails, **never skip client authentication** just because PKCE passed.
- If PKCE fails, **never skip PKCE** just because the secret/private key verified.

### Client authentication is not user authentication

The AS authenticating a confidential client at the token endpoint does not prove the principal is allowed to view **order 42**. The AS must still manage the user/tenant authorization grant and issue proper scopes/resources; Orders API decides which data is returned.

## 10. Authorization Server duties for confidential client + PKCE

### At the authorization endpoint

The AS must:

1. Validate `client_id` and confirm the authorization code grant is permitted.
2. Validate redirect URI against client registration; never redirect codes to arbitrary hosts.
3. If client/policy requires PKCE, **mandate valid `code_challenge` and `code_challenge_method=S256`**.
4. Reject `code_verifier` if passed as part of the authorization request to prevent bypassing secrecy rules.
5. Authenticate user/consent per policy, constraining resource/scope and tenant.
6. Persist **challenge, method, client, redirect, subject, scope/resource, expiry** with the authorization code.

### At the token endpoint

The AS must:

1. Authenticate the confidential client via its registered method.
2. Verify the authorization code: exists, unused, valid, and matches the corresponding client/redirect.
3. Read `code_verifier` from the **token request form**, validating syntax/length.
4. Recompute S256 and compare against the stored challenge.
5. **Never use the token request to reselect challenge/method** per client preference or let clients switch from S256 to plain.
6. Enforce final grant policy, issue access token with right audience/scope, and handle refresh tokens per policy.
7. **Mark the code single-use** and resolve two requests racing to exchange the code.

### Token endpoint pseudocode

~~~text
exchangeCode(request):
    client = authenticateRegisteredConfidentialClient(request)
    if client authentication failed:
        return invalid_client

    code = loadAuthorizationCode(request.code)
    if code missing or expired or alreadyConsumed:
        return invalid_grant
    if code.clientId != client.id:
        return invalid_grant
    if not redirectUriMatchesBoundValue(request.redirect_uri, code):
        return invalid_grant

    if code.pkceRequired:
        if code.codeChallengeMethod != "S256":
            return invalid_grant
        verifier = request.code_verifier
        if verifier missing or invalidSyntaxOrLength(verifier):
            return invalid_grant
        actual = BASE64URL_NO_PADDING(SHA256(ASCII(verifier)))
        if not constantTimeEqual(actual, code.storedChallenge):
            return invalid_grant

    if not atomicallyMarkCodeConsumed(code):
        return invalid_grant

    grant = verifyGrantAndCurrentPolicy(code.subject, code.clientId,
                                       code.scope, code.resource)
    if grant denied:
        return appropriateOAuthError

    return issueTokensWithinGrant(grant)
~~~

This is model pseudocode; execution order for code consumption/policy must guarantee **atomicity and prevent issuing two token sets from one code** under concurrency or system failures. **Never build a standalone token endpoint from pseudocode alone**; use a vetted Authorization Server/framework.

### Error codes

| Error | Common OAuth code | Layer |
|---|---|---|
| Client authentication failed | `invalid_client`. | Token endpoint. |
| Expired/used code, wrong redirect/client, or verifier mismatch | `invalid_grant`. | Token endpoint. |
| Authorization request missing required param or bad PKCE syntax | `invalid_request` or profile-equivalent error. | Authorization endpoint. |
| Client not permitted grant/response type | `unauthorized_client` or equivalent error. | AS. |
| Invalid requested scope | `invalid_scope`. | AS. |
| User denies consent | `access_denied` if redirecting to valid callback. | Authorization endpoint. |

Never expose verifier, full challenge, client secret, code, or access token in error descriptions/logs. Never "fix" `invalid_grant` by dropping PKCE and retrying.

## 11. Spring Security configuration example for a confidential OAuth Client

For a **Spring Boot web backend/BFF** using OAuth2 Login, client registration configuration might look like:

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          shop:
            provider: company-auth
            client-id: shop-bff
            client-secret: <INJECT_FROM_SECRET_MANAGER>
            client-authentication-method: client_secret_basic
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - orders:read
        provider:
          company-auth:
            issuer-uri: https://auth.example.test
~~~

**Note:** `<INJECT_FROM_SECRET_MANAGER>` is only a placeholder; never commit real secrets. Exact Spring properties/flows depend on version and provider. If the AS does not expose profile-supported discovery/metadata, provider configuration may need explicit authorization URI, token URI, and other endpoints.

### Explicitly enabling PKCE for a confidential client

Some Spring Security defaults enable PKCE automatically for **public clients**, yet never assume every confidential client config adds PKCE automatically. When an app must **enforce PKCE**, customize the authorization request resolver with the Spring Security 6 API:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.web.DefaultOAuth2AuthorizationRequestResolver;
import org.springframework.security.oauth2.client.web.OAuth2AuthorizationRequestCustomizers;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OAuthLoginSecurityConfig {

    @Bean
    SecurityFilterChain webSecurity(
            HttpSecurity http,
            ClientRegistrationRepository registrations) throws Exception {
        DefaultOAuth2AuthorizationRequestResolver resolver =
                new DefaultOAuth2AuthorizationRequestResolver(
                        registrations, "/oauth2/authorization");

        // Adds code_challenge + S256 and stores code_verifier
        // inside attributes of the authorization request transaction.
        resolver.setAuthorizationRequestCustomizer(
                OAuth2AuthorizationRequestCustomizers.withPkce());

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/", "/health").permitAll()
                .anyRequest().authenticated())
            .oauth2Login(login -> login
                .authorizationEndpoint(endpoint -> endpoint
                    .authorizationRequestResolver(resolver)));

        return http.build();
    }
}
~~~

**Meaning of the customizer:** Spring generates the PKCE verifier/challenge per transaction and uses the stored verifier during token exchange via the framework's OAuth Client integration. It never injects the verifier into redirect URLs or logs it.

**Verify against your Spring version:** classes/APIs or default behaviors can change across versions, and if the app defines a **custom AuthorizationRequestRepository**, ensure that repository **persists and restores all attributes containing the verifier**. If replacing the resolver/repository drops those attributes, the token endpoint will receive requests missing the verifier.

### Key considerations in a BFF architecture

- Endpoint `/oauth2/authorization/shop` typically starts the login flow.
- The authorization request alongside `state`/`code_verifier` is managed in an appropriate session/transaction store.
- Callbacks at `/login/oauth2/code/shop` must correlate to the initiating session.
- The BFF keeps client secrets and OAuth tokens **server-side**; the browser holds only a session cookie with `Secure; HttpOnly; SameSite` per design.
- Do not disable CSRF for the entire web app just because PKCE is present; cookie sessions still have paths needing dedicated CSRF defenses.
- With multiple ASs/client registrations, enforce issuer/mix-up checks and never share verifiers across registrations.

### Minimal verification test for configuration

From authorization requests emitted in a test environment, confirm:

~~~text
response_type=code
client_id=shop-bff
state=<UNPREDICTABLE_VALUE>
code_challenge=<BASE64URL_HASH>
code_challenge_method=S256

Absent:
code_verifier=<RAW_VERIFIER>
client_secret=<CLIENT_SECRET>
~~~

When exchanging the code, the request to the token endpoint must carry:

~~~text
grant_type=authorization_code
code=<ISSUED_CODE>
code_verifier=<ORIGINAL_VERIFIER>
client authentication per registration
~~~

Verify the **AS actually rejects** missing/wrong verifiers and refuses non-PKCE code grant requests when policy mandates PKCE. Merely seeing `code_challenge` on the client side does not prove server-side enforcement.

## 12. PKCE, DPoP, and mTLS protect different stages

In a token's lifecycle, three mechanisms can appear at **three points**:

~~~mermaid
flowchart LR
    A["Client starts Authorization Code + PKCE"] --> B["AS issues code bound to S256 challenge"]
    B --> C["Confidential Client exchanges code + verifier + client auth"]
    C --> D["AS issues access token with right audience/scope"]
    D --> E["Client sends access token to RS"]
    E --> F["RS verifies token + sender proof if bound + authorization"]
~~~

| Mechanism | Primary stage | Risk it reduces | What it does not solve |
|---|---|---|---|
| **PKCE** | Authorization request → **authorization code exchange** at token endpoint. | Interception/injection of authorization codes lacking verifier. | Reuse of an already-issued access token copied at RS. |
| **Client authentication** | Confidential client → AS token endpoint. | Callers lacking Client credentials cannot request/exchange tokens as Client. | Does not restrict per-resource permissions or bearer holders at RS. |
| **DPoP** | Token issuance/requests and each call carrying DPoP proof per profile. | Copying an access token without the sender key cannot easily call RS. | Client hit by XSS/key-usage compromise or API lacking object authorization. |
| **mTLS certificate-bound access token** | Token issuance/binding and TLS with RS. | Copied token without access to certificate-bound private key. | Compromised client private key or proxy stripping TLS client identity. |
| **Scope/audience/RS policy** | Token issuance and every API call. | Token used on wrong API, wrong action, or wrong object/tenant. | Cryptographically proving caller identity if bearer token leaks. |

**PKCE is not sender-constraining for access tokens.** Once the Client exchanges the code for a **bearer access token**, someone stealing a valid bearer token can still try using it without proper sender binding/revocation. PKCE never appears inside `Authorization: Bearer ...` on API requests.

## 13. PKCE and the access/refresh token lifecycle

### After token exchange

If the AS issues an access token:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "client_id": "shop-bff",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1893456000,
  "exp": 1893456600
}
~~~

This is an **illustrative payload**, not a signed JWT usable in practice. The RS must still verify signature/JWKS or opaque introspection, issuer, audience, type, timestamps, scope, and owner/tenant permissions.

### Refresh tokens do not reuse the PKCE verifier

**`code_verifier` is for the authorization code transaction.** It is not a long-term secret for perpetually requesting new tokens. When a refresh token is issued, the Client uses the **refresh token grant** at the token endpoint per policy; confidential clients must still authenticate if required, and refresh tokens may also carry sender proof or rotation bindings.

~~~http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <BASE64_STANDARD_ENCODED_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<REFRESH_TOKEN_PLACEHOLDER>
~~~

The old Authorization Code flow's `code_verifier` is not needed to exchange a refresh token **unless a separate profile explicitly defines an additional mechanism**; never "recycle" a PKCE verifier as a refresh token.

### Logout and revocation

User logout or consent revocation does not automatically invalidate every offline JWT immediately; AS/RS require **TTL, revocation (RFC 7009), introspection (RFC 7662), denylists, or session state** matching the risk level. PKCE finished at token exchange and is not a revocation mechanism.

### Token stolen after PKCE

If an access token ends up in logs, browser history, request traces, or a compromised client environment, PKCE **does not stop replay of issued tokens**. Defenses include secure token storage, no credential logging, TLS, narrow scopes/audiences, appropriate TTLs, sender-constrained tokens where needed, and authorization checks at the RS.

## 14. Thinking clearly about attacks

### 14.1. Authorization code interception

An attacker sees the code on a callback URI yet **lacks the verifier**. If Client/AS enforce PKCE S256, exchanging the code cannot succeed with the code alone. Confidential client authentication also blocks external attackers independently; the two controls reinforce each other.

### 14.2. Authorization code injection

An attacker takes a code from another transaction and tries planting it into a user's callback on the BFF, tricking the BFF into authenticating itself at the token endpoint to exchange it. Because the Client uses a verifier unique to the current transaction and the AS bound the code to the original challenge, the injected code **mismatches**. `state`/issuer/session binding blocks cross-transaction variants.

### 14.3. PKCE downgrade

An attacker tries stripping `code_challenge` or forcing `plain`. The AS must enforce PKCE per confidential client policy and persist method/challenge bound to the code; the Client must never fall back to a non-PKCE grant after an error.

### 14.4. Exposed verifier

If the BFF writes the verifier to logs or sends it to the browser, an attacker may obtain **both code and verifier**. Keep the verifier server-side, never log it, enforce short TTLs, and delete after use. If Client credentials are also compromised, the attacker has broader ability to exchange codes illegally.

### 14.5. Login CSRF, session fixation

If the Client fails to bind the callback to a pending session, an attacker can try attaching an unwanted account session to a victim. Use `state`, session binding, issuer checks, cookie policies, and session ID rotation post-authentication; PKCE is no excuse to omit these controls.

### 14.6. Redirect URI/open redirect

If the AS accepts unregistered redirect URIs or the Client exposes an open redirect, codes can leak to rogue hosts. PKCE limits abuse of leaked codes yet **never legitimizes a weak redirect URI**.

### 14.7. Exposed client secret

A leaked secret lets an attacker try authenticating as the confidential client. PKCE makes a specific code harder to redeem without the transaction's verifier, yet **cannot stop an attacker from starting new flows using the stolen client credentials** if other conditions allow. Rotate/revoke secrets, investigate issued tokens, and restrict grants.

### 14.8. Authorization Server mix-up

When a Client supports multiple ASs, an attacker may trick the Client into receiving a code from issuer A while processing it as issuer B. Keep issuer in the transaction, verify the authorization response issuer (RFC 9207 when supported), and call the right AS's token endpoint; PKCE is not a complete substitute for mix-up defense.

### 14.9. RS ignores audience/object permissions

Flawless PKCE on Authorization Code does not fix a Billing API accepting `aud=orders-api` tokens, or Orders letting a user read another tenant's orders. The RS must continue validating issuer/audience/scope/tenant/owner and token revocation per policy.

## 15. Typical misconceptions

| Misconception | Why is it wrong? | Correct design |
|---|---|---|
| "PKCE is only for mobile/SPA." | PKCE helps confidential clients using Authorization Code too. | Enforce **S256** and client auth together. |
| "With a client secret, PKCE has no value." | Secret authenticates Client; PKCE binds **a code** to the transaction's verifier. | Defense in depth, especially against code injection. |
| "Use PKCE and drop client authentication." | PKCE does not prove registered confidential client identity. | Keep configured client auth. |
| "Client ID is the PKCE secret." | `client_id` is public. | Verifier must be randomly generated and short-lived. |
| "Code challenge must be kept secret." | Challenge can travel over the front channel. | **Verifier** must stay protected. |
| "S256 hashes random bytes directly." | RFC 7636 hashes ASCII of the **verifier string**. | Follow exact formula then unpadded Base64URL. |
| "`plain` is as safe as `S256`." | Plain exposes verifier in authorization request. | Use `S256`; block downgrades. |
| "One verifier for the whole day is convenient." | Fails per-transaction binding; one leak affects many codes. | Fresh verifier each time a flow starts. |
| "Having code_challenge in the URL is enough." | AS might not enforce at the token endpoint. | Test wrong/missing verifiers, non-PKCE codes, and reuse. |
| "With PKCE, state is unnecessary." | Session/callback/issuer binding remains independent. | Use state or secure transaction binding alongside PKCE. |
| "PKCE protects tokens if copied after login." | It protects **code exchange**, not AT sender binding at RS. | TTL, proper token storage, and DPoP/mTLS when needed. |
| "Refresh tokens are exchanged with the old verifier." | Verifier is only for the initial code grant. | Separate refresh token flow, client auth, and rotation as needed. |
| "Confidential client = browser JS is confidential." | Frontend remains observable and exposed to XSS. | Backend holds secrets/verifiers/tokens; browser holds session. |
| "Using PKCE grants access to every order." | PKCE is not an authorization policy. | RS checks scope and owner/tenant. |

## 16. PKCE test matrix for confidential clients

Assume `shop-bff` is a confidential client, the AS requires `S256`, the Client uses `state` and stores verifiers on the backend. Orders API requires `aud=orders-api` access tokens with `orders:read`.

| Case | Expected outcome | Security objective |
|---|---|---|
| Client sends valid S256 challenge, exchanges code with matching verifier + valid client auth | **Issue tokens if grant/policy valid**. | Standard flow. |
| Confidential client sends valid secret yet **no verifier** | **Reject token exchange** if code requires PKCE. | Client auth does not bypass PKCE. |
| Verifier off by one character | **Reject**, typically `invalid_grant`. | Exact S256 comparison. |
| Code exchanged with another transaction's verifier | **Reject**. | Bind code to right transaction. |
| Valid verifier yet wrong client secret | **Reject**, typically `invalid_client`. | PKCE does not bypass client auth. |
| Client uses valid private_key_jwt and valid verifier | **May issue** per grant/policy. | Client auth method independent of PKCE. |
| Client omits `code_challenge` when policy requires PKCE | **Reject authorization request**. | No downgrade. |
| Client sends `plain` while AS requires `S256` | **Reject**. | Reject weak methods. |
| Authorization request uses S256, token request tries switching to plain | **Reject**. | Method locked to code. |
| `code_verifier` too short, too long, or invalid chars | **Reject**. | Enforce RFC 7636 syntax. |
| Client uses standard Base64 with `+`/`/`/padding instead of Base64URL challenge | **Reject if non-compliant**. | Prevent encoding bugs. |
| S256 of RFC 7636 test vector verifier mismatches | **Unit test fails**. | Verify algorithm. |
| Client reuses already-exchanged code | **Reject second attempt**. | Single-use code. |
| Expired code | **Reject**. | Limit replay window. |
| `redirect_uri` in token request mismatches bound value | **Reject**. | Redirect binding. |
| Code issued for client A, client B tries to exchange | **Reject** even with code's verifier. | Client binding. |
| Callback `state` mismatches pending session | **Client rejects**. | Login CSRF/response injection defense. |
| Two login tabs create two verifiers; Tab 1 callback arrives after Tab 2 | **Each tab uses its own verifier**, no overwrite. | Multi-transaction isolation. |
| Callback hits another BFF instance and cannot find verifier | **Reject safely**, never skip PKCE. | Multi-node transaction store. |
| `code_verifier` appears in redirect URL/logs | **Audit/test must detect and remove**. | Protect transaction secret. |
| User denies consent yet Client retries old code | **Issue no new grant/tokens**. | Consent and code lifecycle. |
| Client supports two ASs, callback issuer mismatches transaction | **Reject**. | Mix-up defense. |
| Post-PKCE token with `aud=billing-api` sent to Orders | **RS rejects**. | Audience validation independent of PKCE. |
| Token matches audience/scope yet order belongs to another owner/tenant | **RS rejects**. | Object authorization. |
| Bearer access token copied after PKCE completes | **Abuse risk remains**. | PKCE does not automatically sender-constrain AT. |
| Refresh token revoked, Client attempts refresh | **AS rejects refresh**. | Grant/revocation lifecycle. |
| Attacker knows code + challenge without verifier/credentials | **Cannot obtain tokens from those alone**. | Challenge is not verifier. |

In integration testing, inspect **requests to the AS authorization endpoint**, **token requests**, **session/client transaction stores**, and **RS decisions**. Checking only that an HTTP redirect contains `code_challenge` **is not enough** to prove the system protects code exchange.

## 17. Self-practice scenarios

**Scenario A — Is a client secret enough?** A web backend keeps its client secret in a vault and uses HTTPS. Should PKCE be disabled to reduce complexity?

**Explanation:** No. Client authentication protects application identity at the token endpoint; PKCE binds the code to the transaction, adding defense against code interception/injection. Use both in the Authorization Code flow.

**Scenario B — Attacker holds another user's code.** An attacker sends a code from transaction X to the BFF's callback for transaction Y. The BFF has a valid client secret. What catches this?

**Explanation:** The Client must verify `state`/session/issuer, and the AS checks that verifier V-Y mismatches code X's challenge; code injection is not legitimized by a client secret.

**Scenario C — Code challenge visible in URL.** An attacker reads `code_challenge` from the authorization request. Has PKCE failed?

**Explanation:** No. The challenge is permitted on the front channel. The value that must stay secret is the **verifier**, generated with high random entropy and practically impossible to recover from an S256 challenge.

**Scenario D — Wrong S256 formula.** A developer computes SHA-256 directly on 32 random bytes instead of the ASCII of the Base64URL-encoded verifier. Why does the AS reject?

**Explanation:** The two input byte sequences differ, producing different challenges. RFC 7636 requires `S256 = BASE64URL(SHA256(ASCII(code_verifier)))`.

**Scenario E — Public frontend or confidential BFF?** An SPA calls `/oauth2/authorization/shop` on the BFF; the BFF holds the verifier and client secret, exchanges the code, and returns only a session cookie. Who is the OAuth Client in this transaction?

**Explanation:** The **BFF** is the confidential OAuth Client in that architecture; JavaScript/browser acts as the user-agent communicating with the BFF and traversing redirects. If the SPA exchanges codes/holds tokens itself, that is a different model, typically a public client.

**Scenario F — Verifier lost behind load balancer.** Authorization request starts on instance A; callback lands on instance B lacking a shared session store. Can PKCE be dropped to exchange the code with just the client secret?

**Explanation:** No. Use a reliable shared transaction store/session routing to fetch the right verifier, or **reject safely and restart**. Falling back by dropping PKCE is a security bug.

**Scenario G — Two tabs.** Tab 1 uses V1, tab 2 uses V2. The app stores only one `verifier` field and V2 overwrites V1. What happens?

**Explanation:** Tab 1's callback may fail due to sending the wrong verifier. Store transactions **by state/session** instead of a single shared verifier variable.

**Scenario H — Does Client Credentials need PKCE?** A batch worker uses `grant_type=client_credentials` to get a service token. Must it add `code_challenge`?

**Explanation:** PKCE is designed for the **Authorization Code flow**; Client Credentials **has no authorization code** to bind. The worker still needs client authentication, scope/audience, secret/token protection, and sender binding if required by policy.

**Scenario I — How does DPoP differ from PKCE?** A client used S256 successfully and then leaked a still-valid bearer access token. Why can an attacker still call Orders?

**Explanation:** PKCE only protects **exchanging the code for tokens**. A copied bearer token can still be used at the RS. DPoP/mTLS-bound access tokens require key/certificate proof on API requests to mitigate this risk.

**Scenario J — Code sent to wrong AS.** A BFF supports two issuers; the callback carries a code from AS-A yet the BFF hits AS-B's token endpoint. Can PKCE fix this automatically?

**Explanation:** No. The Client must bind issuer/token endpoint to the transaction and verify the response issuer appropriately to avoid authorization server mix-up.

## Checklist for implementing PKCE for confidential clients

1. **Identify the right Client:** does the BFF/backend truly hold credentials and exchange codes server-side; never embed shared secrets in SPAs.
2. **Use PKCE on Authorization Code:** even for confidential clients; choose `S256` and never fall back to `plain` or no-PKCE.
3. **Generate verifier properly:** 43–128 unreserved chars, high entropy (32-byte CSPRNG → unpadded Base64URL), **fresh per transaction**.
4. **Compute challenge properly:** `BASE64URL(SHA256(ASCII(code_verifier)))`, method `S256` stated explicitly in the authorization request.
5. **Keep verifier secret:** server-side transaction store, short TTL, no logging, never placed in URLs/HTML/browser storage.
6. **Bind transaction:** `state`, browser session, client ID, redirect URI, issuer, scope/resource, expiration, and multi-tab isolation.
7. **Never drop client authentication:** Basic/private-key JWT/mTLS per registration at the token endpoint **alongside the verifier**.
8. **AS enforces both:** code bound to client/redirect/challenge, verifier syntax + S256, single-use code, and no downgrade.
9. **Protect OAuth callback:** verify state, issuer/mix-up across multiple ASs, PKCE transaction, and session fixation defense.
10. **Choose suitable framework:** Spring Security `withPkce()` when explicitness is needed; verify authorization request repository and actual token exchange.
11. **Protect tokens post-PKCE:** access/ID/refresh tokens used for intended purposes, no logging, TTL, revocation/rotation, and proof-of-possession if needed.
12. **RS still enforces authorization:** trusted issuer, signature/introspection, audience, exp/nbf, scope, and owner/tenant/resource rights.
13. **Test failure paths:** missing verifier, wrong verifier, wrong code/client/redirect/state/issuer, plain downgrade, replay, tab concurrency, and cache/session failures.

## Key takeaways

**PKCE is not only for public clients.** For a **confidential client** running the **Authorization Code flow**, **client authentication** proves application identity at the token endpoint, while **PKCE S256** binds the **authorization code** to the **secret code verifier of that exact authorization transaction**. Keep both: fresh random verifier, short-lived backend storage, public derived challenge, AS verifying code/verifier/client/redirect and issuing tokens strictly per real grant. **`state`, issuer/session binding, consent, policy, and object-level authorization** remain essential. PKCE stops many authorization code abuses yet **does not automatically prevent stolen bearer access tokens from being replayed after issuance**; token lifecycle, scope/audience, revocation, and DPoP/mTLS where needed form the next layers of defense.

### References

- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [OpenID Connect Core 1.0 — Authorization Code Flow and ID Token](https://openid.net/specs/openid-connect-core-1_0.html)
- [Spring Security Reference — OAuth 2.0 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html)
- [Spring Security Reference — OAuth 2.0 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html)
