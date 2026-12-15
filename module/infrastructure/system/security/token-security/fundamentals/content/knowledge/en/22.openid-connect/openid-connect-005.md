# Nonce replay protection in OIDC

Suppose the web application `orders-web` lets users sign in via an OpenID Provider (OP). After login, the application receives an **ID token** with a valid signature, matching issuer, and unexpired lifetime. Is that alone enough to be sure the ID token belongs to **the login attempt the user just initiated**? Not necessarily. A valid ID token from another login attempt could be mistakenly fed into the current transaction, especially if the client handles callbacks, multiple tabs, or multiple identity providers loosely.

**`nonce` in OpenID Connect (OIDC)** binds an **ID token** to a specific **Authentication Request**. The client generates an unpredictable value per transaction, sends it in the request to the OP, and then compares it against the `nonce` claim the OP embeds in the ID token. If the values do not match, the client must **reject the login result** rather than establishing a user session.

This lesson belongs to the **OpenID Connect** chapter of module `SECURITY_TOKEN_SECURITY_FUNDAMENTALS`. Its focus is generating, sending, storing, verifying, and consuming nonce to mitigate **ID token replay/substitution**; distinguishing nonce from `state`, PKCE, token lifetime, and `jti`; understanding OIDC flows; implementing and testing in Java/Spring Security; and preserving boundaries between ID tokens, JWT/opaque access tokens, scope, audience, and protecting stolen tokens.

## 1. What problem does OIDC nonce solve?

OIDC extends OAuth 2.0 so clients (Relying Parties, abbreviated **RP**) can authenticate users with an **ID token** from an OpenID Provider (**OP**). An ID token is a JWT containing claims like `iss`, `sub`, `aud`, `exp`, `iat`, and optionally `nonce`.

A cryptographically valid ID token **is not necessarily** an ID token created for the **current authentication transaction**. For example:

1. Client starts a new login for browser B, setting nonce to `N-new`.
2. An older ID token carrying nonce `N-old` is injected into the result handler.
3. If the client checks only signature, `iss`, and `exp`, it may fail to notice the token does not belong to the pending request.
4. If the client also checks the transaction's nonce, `N-old != N-new` and the result is rejected.

**Nonce is a transaction-binding value**, not a password, session cookie, refresh token, or access token. It reduces the risk of reusing/misbinding an already-issued ID token. **No nonce can protect an application whose entire runtime has been compromised** or a bearer access token stolen after issuance.

### Two separate questions

| Question | Primary mechanism |
|---|---|
| "Was this ID token truly issued by a trusted OP, meant for this client, and still valid?" | Verify signature, issuer, audience, timestamps, algorithm, and OIDC claims. |
| "Is this ID token bound to the Authentication Request **currently being processed**?" | Compare the nonce stored in the transaction with the ID token's `nonce` claim, alongside `state`/session binding. |

**Both layers are required.** A matching nonce inside a forged JWT does not make the token trustworthy; a valid signature with a mismatched nonce must not complete the transaction.

## 2. OAuth 2.0/OIDC roles in nonce verification

| Component | Nonce-related responsibility |
|---|---|
| **Relying Party (RP)/OAuth client** | Generates random nonce, binds it to login transaction, sends to OP, checks claim in ID token, and consumes transaction state. |
| **OpenID Provider (OP)/Authorization Server (AS)** | Receives nonce in Authentication Request; when required, includes the corresponding value in the ID token per OIDC rules. |
| **Browser/user-agent** | Transports authorization request/response over front channel; not the final authority deciding ID token validity. |
| **Resource server (RS)** | Receives **access token**, checks issuer/audience/scope and resource permissions; generally **does not** verify the RP's login nonce. |
| **Resource owner/end user** | Authenticates at OP; never picks or types a nonce into UI. |

An OP can also be an OAuth AS. An RP can be a confidential web application or a public SPA/mobile app. **Trusted issuers and client registrations are pre-configured**; nonce does not let an RP trust any arbitrary OP specified by a caller.

```mermaid
flowchart TD
    RP[OIDC Relying Party] -->|Generate state + nonce, PKCE| REQ[Authentication Request]
    REQ -->|Browser redirect| OP[OpenID Provider]
    OP -->|Authentication / consent| USER[User]
    OP -->|Authorization response| RP
    RP -->|Exchange code if Code Flow| TOK[Token Endpoint]
    TOK -->|ID token and other tokens| RP
    RP --> AUTH{OIDC validation: iss, aud, signature, time}
    AUTH -- Fail --> DENY[Reject login]
    AUTH -- Pass --> NONCE{ID token nonce matches transaction?}
    NONCE -- Fail --> DENY
    NONCE -- Pass --> SESSION[Establish session/principal]
    SESSION --> API[API uses separate access token, not ID token]
```

The diagram models the **Authorization Code flow** where the token endpoint returns the ID token. In flows where ID tokens travel over the front channel, the client must perform corresponding validation before trusting the result.

## 3. Definition of `nonce` in OpenID Connect Core

OIDC Core defines `nonce` as a **string value used to associate a client session with an ID token and mitigate replay attacks**. The value is passed from the **Authentication Request** into the **`nonce`** claim of the **ID token**, without arbitrarily changing semantics between the two steps.

Example authorization request containing:

```text
nonce = Qovm9MGzcKduP7jnL3lSP7L34ShCbb6U
```

The ID token issued by the OP for that request can carry:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-web",
  "exp": 1795410600,
  "iat": 1795410000,
  "nonce": "Qovm9MGzcKduP7jnL3lSP7L34ShCbb6U"
}
```

This is **only an illustrative payload**, not a signed ID token JWT. Timestamps are example data with no live session meaning.

### Validation principles

- If the client sends nonce in an OIDC Authentication Request, the OP must include the corresponding nonce claim in the ID token per flow/profile.
- The RP must compare the claim against the **nonce value of the exact transaction that sent it**, not a single "latest" app-wide value.
- **Missing claim, wrong data type, or differing value ⇒ reject** when nonce was requested.
- Compare **exactly**: no lowercasing, no trimming/truncation, and never treat "close" strings as equal.
- Nonce must have enough entropy that an attacker cannot predict it and must be managed along the transaction lifecycle.
- Check nonce **after or as part of trusted ID token verification**; never extract claims from an unverified JWT payload to establish identity.

**There is no single mandatory nonce length across all OIDC flows** like the 43–128 character limit for PKCE `code_verifier`. Applications should define a practical policy with ample entropy, such as **16–32 CSPRNG bytes** Base64URL-encoded.

## 4. How does nonce differ from `state`?

This is the most commonly confused pair.

| Criterion | `state` | `nonce` |
|---|---|---|
| Nature | Value binding authorization response to authorization transaction/client session. | Value binding **ID token** to OIDC Authentication Request/client transaction. |
| Where client sends it | Authorization request. | OIDC Authentication Request. |
| Primary verification point | `state` in **authorization response/callback**. | `nonce` claim in **ID token**. |
| Primary goal | Prevent CSRF, response injection, login session confusion. | Mitigate ID token replay/substitution across transactions. |
| Is it a scope/role? | No. | No. |
| Is it an access token? | No. | No. |
| Required identically across all flows? | Depends on OAuth/OIDC profile; proper transaction binding required. | Optional in OIDC Code Flow; required in Implicit/Hybrid Flow per OIDC Core. |
| Should values be identical? | Should be two distinct/independent values by design to simplify boundary control. | Should be independently generated for the corresponding transaction. |

Example using both in the same request:

```text
state = Ax2R7X8VCFhRhD0TUE8ahA
nonce = Qovm9MGzcKduP7jnL3lSP7L34ShCbb6U
```

The AS redirects back to:

```text
https://app.example.test/login/callback?
  code=AUTHORIZATION_CODE_EXAMPLE&
  state=Ax2R7X8VCFhRhD0TUE8ahA
```

**The callback URL does not have to carry nonce.** The client looks up the stored nonce from the transaction bound to `state`, exchanges the authorization code, receives and verifies the ID token, and then compares the **ID token's `nonce` claim**.

### Why not use nonce instead of state?

If nonce only exists inside the ID token and the **callback is matched to the wrong login transaction**, the application could still process the wrong code/issuer/session before completing validation or suffer login CSRF. `state` verifies which request a callback belongs to **before token exchange**. Nonce is verified on the **ID token** after the token arrives.

### Why not use state instead of nonce?

`state` in a callback does not prove an **old ID token** fed into the token-processing stage belongs to the current request. Nonce binds the token to the authentication transaction and is verified directly inside the verified ID token.

**Good practice:** use state + nonce + PKCE (when supported by Authorization Code flow), plus issuer/redirect/ID token validation. One layer does not render the others obsolete.

## 5. Nonce vs PKCE, `jti`, and `auth_time`

| Mechanism | Used for | Does not replace |
|---|---|---|
| **OIDC Nonce** | Binds ID token to Authentication Request. | State, PKCE, ID token signature/audience, revocation. |
| **PKCE `code_verifier`/`code_challenge`** | Binds authorization code to the client holding the verifier at token endpoint. | ID token nonce, state, RS token validation. |
| **`jti`** | Identifies a JWT per issuer/profile, useful for replay detection/denylist. | Nonce binding an OIDC login transaction. |
| **`auth_time`** | Time user was authenticated by OP, used when authentication freshness is required. | Nonce or `exp`. |
| **`max_age`** | Client requests maximum authentication age at OP. | Nonce; a fresh nonce does not mean the user just re-entered a password. |
| **`exp` / `iat`** | Token validity expiry / issuance timestamp. | Transaction binding or logout. |
| **DPoP/mTLS** | Sender-constrained access tokens, limiting replay by parties lacking the key. | OIDC nonce; operates on a different surface. |

For example: the client sends a fresh nonce and receives an ID token with the matching nonce, yet `auth_time` is 4 hours ago. If the business operation requires **the user to have authenticated within 5 minutes**, nonce alone does not suffice; `max_age`/`auth_time` and an appropriate reauthentication policy are required.

**Nonce is not proof that "authentication just occurred"**; the OP may reuse an existing SSO session. It links the ID token to the request without forcing credential re-entry.

## 6. Nonce requirements by OIDC flow

OIDC Core distinguishes several response types:

| OIDC flow | Authorization `response_type` | Where is ID token primarily received? | Nonce rule per OIDC Core |
|---|---|---|---|
| **Authorization Code Flow** | `code` | Token endpoint after code exchange. | Nonce **optional** in request; **if sent, must be verified**. |
| **Implicit Flow** | `id_token` or `id_token token` | Authorization response/front channel. | Nonce **required** in this flow. |
| **Hybrid Flow** | `code id_token`, `code token`, or `code id_token token` | ID token may arrive via authorization response and/or token endpoint depending on variant. | Nonce **required** per OIDC Core flow/profile. |

**Modern security note:** Authorization Code + PKCE is the preferred choice for new applications. Flows returning tokens via the browser/front channel widen token exposure surfaces and must be weighed against OAuth/OIDC security best practices. Understanding nonce in implicit/hybrid helps read legacy systems and assess security, **not to encourage building new apps with implicit flow**.

### Should Code Flow still use nonce even though optional?

**Yes**, if the framework/OP supports it properly. Code Flow already uses state, redirect URI, PKCE, and the token endpoint; nonce adds binding **inside the ID token** to that exact Authentication Request. Security profiles or organizational policies may require nonce even when the base Code Flow treats it as optional.

Never claim that any Code Flow request **without nonce** violates the OIDC spec; distinguish **minimum standard requirements** from **strict implementation policies**.

## 7. Authorization Code + PKCE + OIDC nonce flow

Assume:

| Parameter | Illustrative value |
|---|---|
| Trusted issuer | `https://id.example.test` |
| Client ID | `orders-web` |
| Redirect URI | `https://app.example.test/login/oidc/callback` |
| OIDC scope | `openid profile` |
| PKCE method | `S256` |
| Target API receiving access token | `orders-api` |

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant RP as OIDC Relying Party
    participant OP as OpenID Provider
    participant RS as Orders API
    B->>RP: GET /login
    RP->>RP: Generate state, nonce, PKCE verifier/challenge
    RP->>RP: Save pending transaction bound to browser session
    RP-->>B: Redirect authorize?response_type=code&scope=openid&nonce=...
    B->>OP: OIDC Authentication Request + state + S256 challenge
    OP->>OP: Authentication / consent per policy
    OP-->>B: Redirect callback?code=...&state=...
    B->>RP: Callback code + state
    RP->>RP: Check state, issuer, and transaction
    RP->>OP: POST /token + code + code_verifier
    OP-->>RP: ID token with nonce + access token
    RP->>RP: Validate ID token iss/signature/aud/time
    RP->>RP: Compare nonce claim against stored nonce
    RP->>RP: Consume transaction; create authenticated session
    RP->>RS: Access token intended for Orders API
    RS->>RS: Check aud/scope/resource permissions
    RS-->>RP: Data or DENY
```

**Do not confuse ID token and access token**:

- **ID token** carries the nonce for the RP to confirm the authentication transaction.
- **Access token** is used at the resource server. Depending on profile, it may be JWT or opaque; the RS **never uses the RP's nonce instead of issuer, audience, scope, and signature/status checks**.
- **Refresh token**, if issued, is sent only to the AS token endpoint for refresh grants and requires dedicated storage/rotation/revocation.

## 8. How does the OIDC Authentication Request send nonce?

Example GET authorization request, wrapped for readability; an actual HTTP request must URL-encode into a single valid request target:

```http
GET /oauth2/authorize?
  response_type=code&
  client_id=orders-web&
  redirect_uri=https%3A%2F%2Fapp.example.test%2Flogin%2Foidc%2Fcallback&
  scope=openid%20profile&
  state=STATE_FOR_LOGIN_TRANSACTION&
  nonce=NONCE_FOR_LOGIN_TRANSACTION&
  code_challenge=BASE64URL_SHA256_VERIFIER&
  code_challenge_method=S256
HTTP/1.1
Host: id.example.test
```

In a real request:

- `response_type=code` selects Authorization Code flow.
- `scope` includes `openid` making this an OIDC Authentication Request.
- `state` binds the callback to the pending transaction.
- `nonce` binds the expected ID token to the Authentication Request.
- `code_challenge` and `method=S256` bind code exchange to the verifier.
- `client_id` and `redirect_uri` must match client registration/AS policy.

**Never put `code_verifier` in the authorization URL.** Nonce **may appear in the front-channel URL**, yet it is not a proof secret like the PKCE verifier; security rests on unpredictability, transaction binding, and the RP validating the ID token. Even so, minimize logging full callback/request URLs in logs and analytics.

## 9. How does the returned ID token carry nonce?

After code exchange, the token endpoint may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ACCESS_TOKEN_PLACEHOLDER",
  "token_type": "Bearer",
  "expires_in": 600,
  "id_token": "SIGNED_ID_TOKEN_PLACEHOLDER"
}
```

The RP verifies the ID token JWT, then reads the claim:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-web",
  "exp": 1795410600,
  "iat": 1795410000,
  "nonce": "NONCE_FOR_LOGIN_TRANSACTION"
}
```

**If nonce was sent in the request**, the RP must reject the token when:

- The ID token **lacks** the `nonce` claim;
- The `nonce` claim is `null`, array, number, or a non-contract type;
- The claim differs from the expected value by even one character;
- The claim matches a **different** transaction (another tab, another session, another issuer);
- The transaction already completed, was canceled, or expired, even if an old nonce matches;
- The ID token fails signature, issuer, audience, or time checks even if nonce matches.

### Why not trust an ID token simply by Base64 decoding?

A JWT payload can be read **without verifying its signature**. An attacker can craft JSON containing the right `nonce` and Base64URL-encode it. That proves no origin. The RP must verify the ID token using trusted keys/algorithms and issuer, **and only then** use the nonce claim as transaction-binding proof.

## 10. Generating nonce with a CSPRNG

Nonce must be unpredictable: never use timestamps, sequential numbers, user IDs, client IDs, emails, or a global constant.

**Implementation recommendation:** generate 16–32 random bytes using a CSPRNG and encode as Base64URL **without padding**. For example, 32 bytes provide roughly 256 bits of entropy when the generator functions properly.

```text
random = CSPRNG(32 bytes)
nonce = BASE64URL(random, no padding)
```

A nonce like `login-2026-11-23-user-123` might be unique yet **predictable** and leak private info. A 32-character string of `'A'`s also lacks entropy despite its length.

### Java 17: generating nonce

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class OidcNonceGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder BASE64_URL =
            Base64.getUrlEncoder().withoutPadding();

    private OidcNonceGenerator() { }

    public static String generate() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        return BASE64_URL.encodeToString(bytes);
    }

    public static void main(String[] args) {
        String nonce = generate();

        // Never print nonce in production logs.
        System.out.println("nonceLength=" + nonce.length());
    }
}
```

Example output prints only the length (43 characters for 32 bytes Base64URL), **never outputting the real nonce value**. In a real app, the nonce must be placed in the Authentication Request and stored securely in the pending transaction.

### Browser/SPA: using Web Crypto

```javascript
function base64Url(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary)
    .replaceAll("+", "-")
    .replaceAll("/", "_")
    .replace(/=+$/, "");
}

function newOidcNonce() {
  const bytes = new Uint8Array(32);
  crypto.getRandomValues(bytes);
  return base64Url(bytes);
}

const nonce = newOidcNonce();
// Store per pending OIDC transaction.
// Never use Math.random(), timestamps, or a global nonce.
```

Browser JS can be affected by XSS. For sensitive applications, consider a **Backend-for-Frontend (BFF)** keeping transactions and OAuth tokens server-side. Generating nonce properly **does not solve XSS or session hijacking by itself**.

## 11. Storing nonce per transaction: never use a single global variable

In a BFF/server-side client, you can store a pending login record:

| Field | Meaning |
|---|---|
| `transaction_id` | Internal identifier, not a credential. |
| `state_digest`/state reference | Binds callback to transaction. |
| `nonce` or protected corresponding value | Compared against ID token claim during verification. |
| `pkce_verifier` | Used at token endpoint, **never sent on front channel**. |
| `expected_issuer` | OP selected/trusted by the client. |
| `expected_client_id` | ID token audience must include this client. |
| `redirect_uri` | Callback URI registered for the transaction. |
| `browser_session_ref` | Binds transaction to browser session/cookie or state storage. |
| `created_at`, `expires_at` | Short TTL for the pending transaction. |
| `status` | PENDING, PROCESSING, COMPLETED, EXPIRED, or CANCELLED. |

**Not every framework stores every field under the exact same names**; this is a logical model. In multi-node apps, the store must enforce TTLs, synchronization, and atomic one-time consumption. Prevent an attacker knowing only state/nonce from retrieving a transaction belonging to another browser session.

### Multiple tabs

Tab A and Tab B initiate login closely together:

```text
Tab A: state=A1, nonce=N1, verifier=V1
Tab B: state=B1, nonce=N2, verifier=V2

Callback A:
    retrieve transaction A1
    token response ID token must have nonce N1

Callback B:
    retrieve transaction B1
    token response ID token must have nonce N2
```

Mistake:

```javascript
// WRONG: new tab overwrites nonce of every prior transaction.
window.currentNonce = newOidcNonce();
```

If callback A arrives after B overwrites the global variable, the app may reject a valid login or, with loose handling, accept the wrong result. **Key by state/transaction and browser session**, never by "the latest nonce".

## 12. ID token validation workflow at the Relying Party

Nonce is only **one** step in OIDC validation. Concrete execution order may vary, yet all conditions must hold before creating an authenticated session.

```mermaid
flowchart TD
    CALLBACK[Callback/ID token response] --> S{Callback state / transaction still valid?}
    S -- No --> DENY[Reject login; do not create session]
    S -- Yes --> I{Transaction and ID token issuer match?}
    I -- No --> DENY
    I -- Yes --> SIG{Signature / alg / key trusted?}
    SIG -- No --> DENY
    SIG -- Yes --> AUD{aud contains client_id and valid azp?}
    AUD -- No --> DENY
    AUD -- Yes --> TIME{exp, iat, auth_time, and policy valid?}
    TIME -- No --> DENY
    TIME -- Yes --> N{nonce claim matches stored nonce?}
    N -- No --> DENY
    N -- Yes --> ONCE{Transaction not yet consumed/canceled?}
    ONCE -- No --> DENY
    ONCE -- Yes --> SESSION[Complete authentication; consume transaction]
```

### Critical checks

1. **Issuer source:** OP must be in the trusted config/allowlist; never select OP/JWKS from an unverified JWT header or callback query.
2. **Signature and algorithm:** use profile-allowed public keys/algs, enforcing OIDC signing/encryption rules where applicable.
3. **Audience:** ID token `aud` must contain the **RP's client ID**, not `orders-api`; with multiple audiences, enforce `azp` per OIDC.
4. **Timestamps:** verify `exp`, `iat`, and bounded clock skew; if `max_age` was requested, enforce `auth_time`/reauth per policy.
5. **Nonce:** when the request included nonce, the ID token must contain the matching claim for that exact pending transaction.
6. **Flow-specific hash claims:** `at_hash`, `c_hash` when required by OIDC flow/profile; nonce does not replace these checks.
7. **Transaction lifecycle:** state, issuer, PKCE, redirect URI, single-use code, and browser session must all match.
8. **Session:** establish principal only after checks succeed; never read `sub` from an unverified JWT.

**Never rely on nonce alone to declare login successful.** An expired ID token with a matching nonce must still be rejected. Conversely, a JWT with valid issuer, signature, and audience yet wrong nonce must be rejected when nonce was used in the request.

## 13. Nonce and audience: ID token differs from access token

An OIDC token response may carry **two tokens**, yet they serve different purposes:

| Attribute | ID token | Access token |
|---|---|---|
| Recipient | **OIDC client/Relying Party**. | **Resource server/API** with matching audience. |
| Purpose | Confirms authentication event/identity per OIDC. | Authorizes resource access per OAuth authorization. |
| `nonce` claim | Binds ID token to Authentication Request when nonce is used. | Not a general mandatory claim of OAuth access tokens. |
| Audience | RP's Client ID. | Resource identifier/API (per profile). |
| Scope | May correlate with `openid` request; not full API permission source. | Actual granted scopes evaluated by RS. |
| Validation | OIDC ID Token Validation at RP. | JWT validation or opaque introspection at RS, plus authorization. |

Example ID token:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-web",
  "nonce": "N1",
  "exp": 1795410600
}
```

Example JWT access token for an API:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1795410600
}
```

Both are **illustrative payloads only**. **Orders API must not accept an ID token** and treat `nonce` as sufficient access proof. The API needs an access token with the right issuer, audience, type, lifetime, scope, and record permissions.

If the access token is **opaque**, the RS uses introspection/trusted state, rather than inspecting an ID token to infer API permissions. OIDC nonce is verified on the RP side and **does not replace access token validation at the RS**.

## 14. A real replay scenario: ID token from an old transaction

Suppose the RP previously received an ID token `T-old`:

```text
T-old:
    iss   = https://id.example.test
    aud   = orders-web
    nonce = N-old
    exp   = near future
```

When the user initiates a new transaction:

```text
Transaction A:
    state = S-new
    nonce = N-new
```

A buggy component or attacker feeds `T-old` into Transaction A's handler. Result:

| Check | Outcome | Why |
|---|---|---|
| Signature valid? | Possibly yes | Old token was still signed by OP. |
| Issuer matches? | Possibly yes | Same OP. |
| Audience matches? | Possibly yes | Same RP/client ID. |
| Unexpired? | Possibly yes | Token has not reached `exp`. |
| Nonce matches transaction A? | **No** | `N-old != N-new`. |
| May create session from T-old? | **No** | Replay/substitution blocked at nonce binding. |

If the RP **did not store nonce per transaction** or compared against a global nonce tampered with by an attacker, this defense fails.

### Replay after the transaction has completed

Even if a token carries the exact nonce of an old transaction, if that transaction is already **COMPLETED**, the RP must never let the same login result **reopen the transaction** or mint extra sessions outside policy. Random nonces must be paired with **one-time/expiry semantics of pending logins**.

**Limitation:** OIDC nonce is not a standardized mechanism forcing the OP to remember every issued nonce and globally block all old ID tokens. The **RP** must manage pending transactions and decide whether to accept an ID token for its specific transaction.

## 15. Nonce in Implicit and Hybrid Flows

Legacy OIDC flows can return the ID token via the authorization response/front channel, making ID token exposure or mix-ups more likely than in Code Flow.

### OIDC Implicit Flow

Example:

```text
response_type=id_token
scope=openid
nonce=UNPREDICTABLE_NONCE
state=RANDOM_STATE
```

The ID token returns via the flow's front-channel response mode. The client must verify signature, issuer, audience, expiration, and nonce **before accepting the login**.

### OIDC Hybrid Flow

Example:

```text
response_type=code id_token
scope=openid
nonce=UNPREDICTABLE_NONCE
state=RANDOM_STATE
```

Hybrid can return **both an authorization code and an ID token** in the authorization response. Depending on variant, the client may receive additional tokens at the token endpoint; per-stage validation must run, including `c_hash`/`at_hash` when required by profile.

**Nonce alone is not enough to make implicit/hybrid a safe default for new applications.** Use Authorization Code + PKCE whenever possible and adhere to OP/client security profiles.

### Do not confuse nonce with fragment tokens

In implicit/hybrid, the ID token may arrive via URL fragment or form post depending on response mode. Fragments carrying ID tokens are far more sensitive than nonce: prevent leaks through JavaScript, browser storage, extensions, and logs. Nonce is only part of validation, not protection against every token exposure surface.

## 16. Java: validating the nonce claim after ID token verification

In production apps, let a vetted **OIDC library/framework** validate the ID token per standard—including issuer, signature, audience, and timestamps. Then a dedicated layer verifies the **pending transaction's** nonce.

Illustrative Java 17 code:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

public final class OidcNonceVerifier {
    private OidcNonceVerifier() { }

    public static void requireMatch(
            String expectedNonce,
            Object verifiedNonceClaim) {

        if (expectedNonce == null || expectedNonce.isBlank()) {
            throw new IllegalArgumentException("Missing expected nonce");
        }
        if (!(verifiedNonceClaim instanceof String actual)
                || actual.isBlank()) {
            throw new SecurityException("Missing ID token nonce");
        }

        byte[] expected =
                expectedNonce.getBytes(StandardCharsets.US_ASCII);
        byte[] received =
                actual.getBytes(StandardCharsets.US_ASCII);

        if (!MessageDigest.isEqual(expected, received)) {
            throw new SecurityException("OIDC nonce mismatch");
        }
    }
}
```

**Precondition:** `verifiedNonceClaim` must come from an **ID token whose signature, issuer, audience, and timestamps are already verified**, not client-supplied JSON. `expectedNonce` must come from the transaction looked up by `state` and bound to the right browser session/issuer.

The earlier nonce-generation example uses Base64URL ASCII. If an app supports nonces with a broader charset, define compatible encoding/matching policies; never convert Unicode strings into lossy ASCII substitutes that introduce collisions. Constant-time byte comparison is an **extra defensive layer**, not a substitute for entropy.

## 17. Java: pending transaction model and one-time consumption

A Spring system might use conceptual logic like:

```java
// Classes/interfaces here are application-implemented.
record PendingOidcLogin(
    String expectedIssuer,
    String expectedClientId,
    String expectedNonce,
    String stateReference,
    java.time.Instant expiresAt
) {}

void handleOidcCallback(
        String browserSessionId,
        String state,
        String authorizationCode) {

    // Fetch transaction belonging to the right browser session + state.
    PendingOidcLogin tx = pendingStore.find(
            browserSessionId, state)
        .orElseThrow(() -> new SecurityException("Unknown state"));

    if (java.time.Instant.now().isAfter(tx.expiresAt())) {
        pendingStore.invalidate(browserSessionId, state);
        throw new SecurityException("Expired login transaction");
    }

    // Exchange code with tx's verifier at the right issuer; OIDC library
    // verifies ID token signature, iss, aud, exp, and other requirements.
    VerifiedOidcIdToken idToken =
            oidcClient.exchangeAndValidate(authorizationCode, tx);

    OidcNonceVerifier.requireMatch(
            tx.expectedNonce(), idToken.claim("nonce"));

    // Atomic consume: only one callback can complete this transaction.
    if (!pendingStore.consumeOnce(browserSessionId, state)) {
        throw new SecurityException("Login transaction reused");
    }

    establishAuthenticatedSession(
            browserSessionId, idToken.verifiedSubject());
}
```

**This is Java pseudocode with custom abstractions**, not complete Spring APIs. Across multi-node deployments, `consumeOnce` must be atomic and manage state transitions from pending to completed; never allow two concurrent callbacks to both succeed. You must also include PKCE, issuer response binding (RFC 9207 when applicable), redirect URI, client authentication, state/session/cookie protections, timeouts, and error handling.

Note that a pending transaction may need to be **locked or marked processing** before token exchange so two concurrent callbacks cannot both submit the same authorization code. When exchange fails, design safely whether to consume/cancel the transaction; never create infinite retries on a single-use code.

## 18. Spring Boot/Spring Security: configuring OIDC Login properly

Spring Security supports OIDC via OAuth2 Login when the client registration includes the `openid` scope.

Example web backend configuration:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          orders-login:
            provider: orders-op
            client-id: "OIDC_CLIENT_ID_PLACEHOLDER"
            client-secret: "OIDC_CLIENT_SECRET_FROM_SECRET_MANAGER"
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope: openid,profile
        provider:
          orders-op:
            issuer-uri: "https://id.example.test"
```

This illustrates a **confidential web client**; `client-secret` is a placeholder that must be loaded from a secret manager/protected environment rather than committed to the repository. SPAs/mobile apps are **public clients** and cannot protect a static secret like a backend.

Illustrative security chain:

```java
@Configuration
public class OidcLoginConfig {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/", "/health").permitAll()
            .anyRequest().authenticated()
        );

        http.oauth2Login(Customizer.withDefaults());

        return http.build();
    }
}
```

Code omits `import`s and session, CSRF, reverse proxy, and redirect URI configuration. **Standard frameworks can generate/verify nonce for OIDC flows**, yet never rely on guesswork: verify with integration tests on **your exact version and config** that:

1. Authentication Requests carry `nonce` when required by app policy.
2. The OP returns an ID token with the matching `nonce`.
3. ID tokens missing/mismatching nonce are rejected.
4. Two concurrent login transactions do not overwrite each other's nonce.
5. The RP checks issuer, signature, audience, timestamps, and other OIDC requirements.

**Never rewrite the entire ID token validator just to add nonce.** Prefer configuring/extending a trusted OIDC client library without disabling default checks.

## 19. A tricky case: framework sends a hash of the nonce

Some libraries store the raw nonce in the transaction yet **send a derived value** (e.g., a hash) to the OP per the library's contract. What matters is that the client compares the **value actually sent in the Authentication Request** against the claim echoed by the OP, never mixing up two different representations.

Illustrative separation of values:

```text
rawNonce = CSPRNG()
requestNonce = DERIVE(rawNonce)  // Only when explicitly defined by library.
Authentication Request nonce = requestNonce

ID token nonce = requestNonce
RP validation = match per corresponding protocol/library
```

OIDC does not require apps to hash nonce themselves, and **you should not invent custom transforms** if your library does not support them. Under OIDC Core, the OP echoes the nonce value from the Authentication Request; if the RP sent `requestNonce`, it must verify against that sent value.

**The goal is not "nonce must always travel in the JWT as a hash"**, but **binding the exact sent request value to the ID token** and protecting the source of expected nonce.

## 20. Protecting transactions/sessions from nonce replay

A complete solution needs these control layers:

| Layer | Rule |
|---|---|
| Generation | CSPRNG, sufficient entropy, fresh for every login transaction. |
| Storage | Bound to browser session/state and issuer/client registration. |
| TTL | Pending transactions live briefly; delete on timeout, cancel, or completion. |
| Verification | Compare stored nonce with claim in **already-verified** ID token. |
| Consumption | A transaction succeeds at most once; atomic operation in multi-node setups. |
| Multi-tab | Never use a single global nonce. |
| Error handling | Nonce mismatch ⇒ fail closed; never create a session with just a "warning". |
| Logging | Never log raw ID tokens, state/verifier, or full callback URLs; minimize logging nonce. |
| Session | Secure, HttpOnly, SameSite cookies as appropriate; prevent session fixation/CSRF. |
| Issuer | Pin/allowlist OP, check issuer at callback/token; prevent mix-up. |

### Is nonce an absolute secret?

Nonce usually travels in the **front-channel authorization request**, so do not treat it like a private key. Its vital properties are **unpredictability, transaction binding, and verification**. Still, it can correlate logins; keep it out of analytics and broadly readable logs.

**Never send nonce to a resource API as a Bearer token** or use nonce as a session ID. Even if an old nonce leaks into logs, an attacker must **never** be able to use it to reopen an already-consumed pending transaction.

## 21. Common implementation mistakes

| Mistake | Impact | Prevention |
|---|---|---|
| RP only decodes JWT and reads `nonce` without signature verification. | Forged token can carry matching nonce. | Verify signature/iss/aud/time before trusting claims. |
| Nonce generated from timestamp or `Math.random()`. | Predictable or repeated. | CSPRNG and entropy policy. |
| Using one static nonce for all users. | Loses per-transaction binding. | Fresh nonce per Authentication Request. |
| Using a global nonce overwritten by multiple tabs. | Login confusion/false rejections. | Pending store keyed by state + browser session. |
| Comparing nonce with an ID token claim from another issuer. | Identity provider mix-up. | Bind issuer/client registration and verify `iss`. |
| Accepting ID token missing nonce despite request having nonce. | Binding check bypassed. | Fail closed. |
| Trimming/lowercasing nonce before comparison. | Loosens matching; ignores wrong nonce. | Exact comparison. |
| Accepting valid nonce while ignoring `exp` or `aud`. | Expired/wrong-client ID token still accepted. | Full OIDC ID Token Validation. |
| Attaching one old nonce across multiple logins. | Allows replaying ID token across transactions. | Fresh nonce and one-time consumption. |
| Creating session before token exchange/nonce check finishes. | Session authenticated prematurely. | Finish validation before creating session. |
| Fetching issuer/JWKS URI from untrusted JWT claims/headers. | Key substitution/SSRF. | Issuer trust anchor and JWKS allowlist. |
| Treating matching `state` as meaning nonce need not be checked. | ID token replay/substitution could slip through. | Enforce both mechanisms independently per flow. |
| Treating PKCE pass as meaning ID token nonce passed. | Loses binding at ID token layer. | Bind code exchange and ID token separately. |
| Checking nonce in access token instead of ID token. | Wrong token type and trust boundary. | RP checks ID token nonce; RS checks access token aud/scope. |
| Sending ID token to API signed by same issuer. | Token confusion, wrong-audience access. | API accepts access tokens only. |
| Disabling nonce validation to "fix" SSO errors. | Opens replay risk. | Fix transaction/state/cookie/multi-tab or library config. |
| Logging raw ID token/client secret/nonce with callback. | Leaks credentials and login context. | Redaction, error codes, and trace references. |
| Not consuming transaction after success. | Old callback can be reprocessed. | Atomic consume and TTL. |

## 22. OIDC nonce test matrix

Assume trusted OP `https://id.example.test`, client `orders-web`, registered redirect URI; application uses Authorization Code + PKCE, and **policy requires nonce** on every login.

| ID | Scenario | Expected |
|---|---|---|
| N01 | RP generates nonce with 32 CSPRNG bytes. | Fresh unpredictable nonce, no systematic collisions. |
| N02 | RP generates nonce using incrementing timestamp. | Design review/security test flags flaw. |
| N03 | Authentication Request carries `nonce=N1`. | OP puts N1 into ID token per OIDC. |
| N04 | Verified ID token contains `nonce=N1`, transaction expects N1. | Nonce check passes. |
| N05 | ID token has `nonce=N2`, transaction expects N1. | Reject login. |
| N06 | Request sent nonce yet ID token lacks claim. | Reject login. |
| N07 | Claim `nonce` is `null`, array, or number. | Reject, never auto-coerce types. |
| N08 | Nonce differs only in letter case. | Reject, exact comparison. |
| N09 | Nonce has extra characters/whitespace. | Reject, never trim to "match". |
| N10 | ID token has right nonce yet bad JWT signature. | Reject, nonce never replaces signature validation. |
| N11 | ID token right nonce yet unknown `iss`. | Reject issuer. |
| N12 | ID token right nonce yet `aud=other-client`. | Reject wrong audience. |
| N13 | ID token right nonce yet past `exp`. | Reject expired token. |
| N14 | ID token has multiple aud yet wrong `azp` per profile. | Reject. |
| N15 | RP receives unexpired old ID token with nonce N-old for transaction N-new. | Reject replay/substitution. |
| N16 | ID token of COMPLETED transaction re-submitted. | Never reopen transaction or create new session. |
| N17 | Callback uses state differing from stored transaction. | Reject before token exchange. |
| N18 | RP receives valid code yet PKCE verifier mismatches. | AS rejects token exchange; nonce cannot save it. |
| N19 | Two-tab login A/B with distinct N1/N2. | Each callback uses exact nonce per state/browser transaction. |
| N20 | Tab B overwrites Tab A's global variable. | Test catches mapping bug, never misaccepts token. |
| N21 | Another browser session guesses/knows A's state and tries callback A. | Cannot retrieve pending transaction outside its session. |
| N22 | Transaction CANCELLED, token response arrives late. | Never create authenticated session. |
| N23 | Transaction EXPIRED even though ID token nonce matches. | Reject stale transaction. |
| N24 | Two concurrent callbacks attempt to consume the same transaction. | Only one callback may complete. |
| N25 | OP A/B configured; callback issuer mismatches selected OP. | Reject mix-up. |
| N26 | OIDC Code Flow omits nonce per base spec. | Correctly recognized as optional per Core, yet **fails app's nonce-required policy**. |
| N27 | Implicit Flow missing nonce. | Reject per flow/profile nonce requirement. |
| N28 | Hybrid Flow front-channel ID token with wrong nonce. | Reject before trusting authentication result. |
| N29 | OIDC request has `max_age`, `auth_time` too old despite right nonce. | Reject per freshness policy. |
| N30 | JWT has right nonce yet missing/invalid `at_hash`/`c_hash` when mandatory. | Reject per flow/profile. |
| N31 | RP sends library-derived hash nonce and OP echoes sent value. | Validated per contract, never comparing raw vs hash. |
| N32 | Framework upgrade drops nonce from request despite app requirement. | Integration test catches config/behavior regression. |
| N33 | Token response has ID token yet RP creates session before checking nonce. | Security test fails. |
| N34 | Client uses ID token `aud=orders-web` to call Orders API. | RS rejects wrong token type/audience. |
| N35 | Validly sourced JWT access token yet `aud=payments-api` at Orders API. | RS rejects despite OIDC nonce passing. |
| N36 | Opaque access token introspection `active=false`. | RS rejects, never uses nonce as API permission. |
| N37 | Access token has read scope yet action needs approve scope. | `403` per API policy. |
| N38 | Access token has sufficient scope yet order belongs to another tenant. | RS rejects per object authorization. |
| N39 | Bearer access token copied after OIDC login. | Nonce alone does not stop replaying that token; apply additional defenses. |
| N40 | Raw ID token, access token, or pending login nonce appears in logs. | Security/log-redaction tests detect violation. |

### Separating test layers

- **Unit tests:** CSPRNG nonce generator, exact comparison, missing claim, pending transaction TTL/consume logic, multi-tab mapping.
- **OIDC integration tests:** stand up a test OP/JWKS with **real signed ID tokens** varying nonce, issuer, audience, and `exp`; do not just mock the principal.
- **Browser end-to-end tests:** callbacks, cookies, SameSite, state/CSRF, multiple tabs, cancellation, and back-button.
- **Authorization Code/PKCE tests:** one-time code, S256 verifier/challenge, issuer binding, and token endpoint errors.
- **Resource server tests:** access-token JWT signature/aud/scope, opaque introspection, owner/tenant rights, and revocation/cache.
- **Security tests:** token substitution/replay, login CSRF/mix-up, URL/log redaction, and XSS/token storage.

A test creating a fake `OidcUser` or using Spring Security test `jwt()` verifies application authorization, **yet does not prove OP ID token signing or nonce validation actually ran**. Tests must pass through the real OIDC client validator.

## 23. Auditing and observing nonce errors safely

Gain enough observability to distinguish user mistakes, OP misconfigurations, and replay attacks, **without turning logs into a credential vault**.

| Event | Fields worth logging |
|---|---|
| `OIDC_LOGIN_STARTED` | Transaction reference, selected issuer, client ID, UTC timestamp. |
| `OIDC_CALLBACK_RECEIVED` | Callback outcome, state match flag, transaction age, trace ID. |
| `OIDC_ID_TOKEN_VALIDATED` | Issuer/client references, validation outcome, never log raw JWT. |
| `OIDC_NONCE_MISMATCH` | Transaction reference, reason code, policy version; never log raw actual/expected nonce. |
| `OIDC_TRANSACTION_CONSUMED` | One-time consume outcome, session reference. |
| `OIDC_REPLAY_DETECTED` | Safe token/transaction digest or HMAC reference, issuer, timestamp. |
| `OIDC_LOGIN_DENIED` | Reason code and correlation ID. |

**Never log** raw ID tokens, access tokens, refresh tokens, PKCE verifiers, client secrets, session cookies, or full authorization callback URLs. If nonce/token correlation is needed, use references or keyed digests/HMACs under controlled key retention/access policies, never raw sensitive values.

### What do repeated nonce mismatches signal?

Possible causes include:

- RP losing state or transaction storage due to expired cookies/sessions.
- Multiple tabs overwriting nonces.
- OP/library sending a nonce representation different from what was stored.
- Callback hitting the wrong issuer/redirect URI.
- Stale tokens being replayed or injected.
- XSS, session confusion, or buggy token-handling components.

**Do not automatically conclude every nonce mismatch is an attack**, yet never disable checks to lower error rates. Record reason codes and investigate causes without exposing credentials.

## 24. Practice scenarios

### Scenario A — Unexpired old ID token

The RP already verified ID token T1 with `nonce=N1`. Later the user begins a new transaction with `nonce=N2`. T1 is still unexpired with a valid signature.

**Question:** May T1 be used to complete login N2?

> **No.** T1 belongs to transaction N1. The RP must compare the ID token's nonce against the pending transaction and reject mismatches. Valid signature or unexpired status does not replace nonce binding.

### Scenario B — Matching `state`, mismatched `nonce`

The browser callback returns `state=S1` matching the pending transaction; after token exchange, the ID token carries a nonce different from the N1 sent.

**Question:** Can it be allowed because `state` matched?

> **No.** State governs the callback/authorization transaction; nonce governs the **ID token**. Two independent layers; a wrong nonce must fail login when the request sent a nonce.

### Scenario C — PKCE already passed

The client successfully exchanges the authorization code using the exact `code_verifier`. However, the ID token carries `nonce=N-old` while the transaction expects `N-new`.

**Question:** Does successful PKCE make the nonce check redundant?

> **No.** PKCE proves code exchange is bound to the verifier; nonce binds the ID token to the authentication request. The RP must reject the result on nonce mismatch.

### Scenario D — User did not re-enter password

The RP sends a fresh nonce. The OP holds an active SSO session and issues a valid ID token with the matching nonce, without showing a password prompt again.

**Question:** Does a valid nonce prove recent reauthentication?

> **No.** Nonce proves the ID token corresponds to the Authentication Request. If recent authentication is required, use `max_age`/`auth_time` and reauthentication policies.

### Scenario E — Two concurrent login tabs

Tab 1 creates S1/N1; Tab 2 creates S2/N2. The server keeps only a single variable `currentNonce=N2`. Tab 1 receives its callback and an ID token with N1.

**Question:** Should we "disable nonce validation" to avoid the error?

> **No.** Fix storage: each login transaction holds its own nonce, bound via `state` to the browser session. Nonce N1 remains valid for transaction S1 while that transaction is active.

### Scenario F — Sending ID token to a resource API

The RP has a valid ID token with `aud=orders-web` and matching nonce. A developer sends the ID token as `Authorization: Bearer ...` to Orders API.

**Question:** Should the API accept it since it was signed by the OP?

> **No.** The ID token is for the RP, not Orders API. The RS must require an access token with matching audience/scope and verify resource permissions.

### Self-assessment

1. Where is OIDC nonce generated, at which endpoint is it sent, and in which token is it verified?
2. Why can a JWT with a valid signature and unexpired lifetime still be unsuitable for the current transaction?
3. How does `nonce` differ from `state` in response location and security goal?
4. How does PKCE protecting authorization codes differ from nonce protecting ID tokens?
5. In OIDC Code Flow, nonce is optional per Core; if a client sends it, what must it do?
6. In implicit/hybrid, how does nonce help and why shouldn't these flows be preferred for new designs?
7. Why must the RP read expected nonce from the pending transaction rather than a global variable?
8. By what mechanism should a high-entropy nonce be generated? Is there a hard length rule like PKCE verifier?
9. If nonce matches yet the ID token has wrong issuer/audience/exp, what is the result?
10. Does nonce guarantee the user just re-entered their password?
11. How should two concurrent callbacks for the same state/nonce be handled?
12. If a framework uses a derived nonce, which representation must the RP compare?
13. How do ID tokens and access tokens differ in audience and intended recipient?
14. Why doesn't nonce prevent a leaked bearer access token from being replayed?
15. Which tests prove real nonce validation rather than merely mocking an already-authenticated principal?

## 25. Takeaways

- **OIDC nonce is a random value binding an ID token to an Authentication Request**, mitigating replay and substitution across transactions.
- **The RP generates a fresh high-entropy nonce**, sends it in the Authentication Request, stores it per transaction/browser session, and matches it against the **verified ID token's `nonce` claim**.
- **If the request used nonce, ID tokens missing/mismatching nonce must be rejected**; never trim/lowercase or drop validation to "fix" login errors.
- **Code Flow treats nonce as optional per OIDC Core, yet it should be used; Implicit/Hybrid require nonce**, and front-channel flows demand strict security review.
- **Nonce differs from state, PKCE, jti, auth_time, max_age, and DPoP.** Each mechanism addresses a distinct risk surface; none replaces the others.
- **Full ID token validation remains mandatory**: signature/algorithm, issuer, audience, azp when needed, exp/iat, and flow-specific hash claims.
- **Store nonce per pending transaction with short TTL and one-time consumption**; isolate tabs, issuers, client registrations, and browser sessions.
- **ID tokens belong to the RP; access tokens belong to the RS.** The RS checks JWT/opaque format, issuer, audience, scope, expiration, and owner/tenant, never using OIDC nonce as an API permission.
- **Nonce does not prevent leakage/replay of access/refresh tokens.** Protect storage, lifetimes, revocation, rotation, and sender constraints where appropriate.
- **Test nonce using real signed ID tokens and browser transactions**, not just routes injected with a mock principal.

### Standard references

- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): §2 ID Token, §3 Authentication Flows, `nonce`, and ID Token Validation.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): issuer, OP metadata, and JWKS discovery.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization endpoint, state, code exchange, and OAuth roles.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): how PKCE differs from OIDC nonce and protects authorization codes.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): preventing mix-up across multiple issuers.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): token security, redirect/flow hardening, and replay mitigation.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519) and [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): verifying signatures, audiences, and preventing token confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): distinguishing JWT access tokens from OIDC ID tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662) and [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): status and revocation of access/refresh tokens.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449) and [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705): limiting replay of sender-constrained access tokens, distinct from nonce.
- [Spring Security — OAuth 2.0 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html) and [OAuth 2.0 Client Core](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/core.html): configuring OIDC clients, login, and token lifecycles in Spring Security.
