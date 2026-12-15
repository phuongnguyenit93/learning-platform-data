# Nonce and State in Replay Protection

## 1. The Problem to Solve

In authentication systems using OAuth 2.0 and OpenID Connect (OIDC), a user typically starts signing in at the application (client / relying party – RP), is redirected to the Authorization Server (AS) / OpenID Provider (OP), and then returns to the application via a callback URL. During that redirect cycle, the application must know **which response belongs to which login request**.

Two values that frequently appear in this workflow are **`state`** and **`nonce`**. Both must be unpredictable and freshly generated per transaction, yet they are used in different places:

- **`state`**: binds the *redirect response* from the AS to the OAuth transaction that the client initiated; helps prevent login CSRF and detect responses that do not belong to the current session.
- **`nonce`** in OIDC: binds the *ID Token* issued by the OP to the authentication request that was sent; helps detect an ID Token injected or replayed from another request.

For example: an attacker signs into **their own** account, captures the callback URL containing the authorization code, and tricks the victim into opening that URL. If the application does not verify `state`, the victim's browser may be logged into the attacker's account by mistake (login CSRF). Another example: an application accepts an ID Token that has a valid signature but was issued for a **different login attempt**; comparing `nonce` enables rejecting that token.

**Important limitation:** `state` and OIDC `nonce` protect the *login transaction*. If a bearer access token is stolen, whoever holds the token can still call APIs while it remains valid; other token protection mechanisms are needed, as discussed in Section 7.

## 2. Distinguishing `state`, `nonce`, and Similar Values

| Value | Who creates and sends it? | Where is it checked? | Primary purpose |
| --- | --- | --- | --- |
| `state` | Client creates it and sends it in the authorization request; AS returns it in the authorization response | Client compares it immediately on receiving the callback, before exchanging the code | Binds the OAuth response to the corresponding request and browser session; mitigates login CSRF |
| OIDC `nonce` | RP creates it and sends it to the OP in the authorization request; OP places it in the ID Token's `nonce` claim | RP checks it on the **validated ID Token** | Binds the ID Token to the current authentication attempt; limits injection/replay of an ID Token from another attempt |
| PKCE `code_verifier` / `code_challenge` | Client keeps `code_verifier` secret and sends `code_challenge` to the AS | AS checks it when the client exchanges the authorization code for tokens | Limits an attacker who intercepts/injects an authorization code from exchanging it for tokens |
| `jti` (JWT ID) | JWT issuer sets it in the claim (if used) | Receiver can combine it with a cache to prevent reuse within a time window | Identifies the token; **`jti` alone does not prevent replay** |
| DPoP nonce | Authorization Server or Resource Server issues it when needed | Server checks it inside the DPoP proof per DPoP rules | Limits reuse of DPoP proofs; distinct from OIDC `nonce` |

Do not treat `state`, `nonce`, and PKCE as three names for the same mechanism: they protect different steps of the protocol.

### Relationship to JWT, Opaque Token, Access Token, and Refresh Token

- **ID Token** is a JWT describing an authentication event to an OIDC client; its `nonce` claim serves to verify the login transaction when `nonce` was passed in the request.
- **Access token** is used to access resources/APIs. It can be a JWT or an opaque token; the Resource Server must check the signature or introspection, `iss`, `aud`, lifetime, and permissions (`scope`/permission) according to the token type. Do not use the `nonce` from an ID Token as a replay-protection mechanism for access tokens.
- **Refresh token** is used to request new access tokens. Protect it with secure storage, rotation, and reuse detection where appropriate; `state` does not apply to every refresh call.

## 3. Authorization Code + PKCE + OIDC Flow

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant C as Application / OIDC Client
    participant A as Authorization Server / OP
    B->>C: GET /login
    C->>C: Generate state, nonce, code_verifier
    C->>C: Store transaction per session; short TTL
    C-->>B: Redirect to /authorize (state, nonce, code_challenge)
    B->>A: Authentication request /authorize
    A->>B: Authenticate and grant consent
    A-->>B: Redirect back to callback?code=...&state=...
    B->>C: Send callback
    C->>C: Verify state and consume transaction exactly once
    C->>A: POST /token (code, code_verifier, redirect_uri)
    A-->>C: ID Token, access token, ...
    C->>C: Verify ID Token and compare nonce
    C-->>B: Create application login session
```

Example authorization request (values shortened for illustration):

```http
GET /authorize?response_type=code
  &client_id=web-client
  &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
  &scope=openid%20profile
  &state=state-random-cho-giao-dich-01
  &nonce=nonce-random-cho-giao-dich-01
  &code_challenge=base64url-sha256-code-verifier
  &code_challenge_method=S256
```

When the callback succeeds, the AS returns `code` and echoes the `state` sent by the client. The client must check `state` **before** sending `code` to be exchanged for tokens. Next, the client sends `code_verifier` to the token endpoint; the OP returns an ID Token containing the `nonce` claim (if a nonce was requested). The client validates the ID Token, then compares the `nonce` claim with the value stored for that transaction.

In the OIDC Authorization Code Flow, `nonce` is an optional parameter per OIDC Core, but sending and verifying it is a useful defensive measure. Some older OIDC flows have stricter nonce requirements; for new applications, prefer the Authorization Code Flow with PKCE over the Implicit Flow.

## 4. Rules for Handling `state`

1. **Generate fresh for every login initiation:** use a cryptographically secure random number generator (CSPRNG), e.g., 32 random bytes encoded in Base64URL. Do not use sequential IDs, timestamps, usernames, unsalted hashes, or fixed values.
2. **Bind to the browser session:** store `state` server-side alongside a temporary login session, the AS/issuer identifier, `nonce`, `code_verifier`, expiration time, and intended navigation target. For pure frontend SPAs, store transactions in a manner appropriate to the OIDC library and threat model; a backend-for-frontend (BFF) architecture keeps secrets and tokens on the backend.
3. **Verify on every callback:** `state` must exist, match the exact pending transaction for the right browser session, and not be expired. Apply this even when the AS returns an `error` parameter, because error responses also belong to a specific transaction.
4. **Single use:** when processing the callback, mark/consume the transaction via an atomic operation (such as atomic get-and-delete in the store). Do not allow the same `state` to complete twice. If token exchange fails after consuming `state`, the user restarts the login transaction.
5. **Bind to the right AS:** if the client works with multiple issuers, store the expected issuer per transaction, use the configured endpoint, and check `iss` in the authorization response when the protocol/AS supports it (RFC 9207). Checking `state` alone does not address all authorization-server mix-up scenarios.

Do not pack access tokens, refresh tokens, passwords, personal data, or arbitrary redirect URLs into `state`. If you need to return to a specific screen after login, store `returnUrl` on the server and accept only valid internal paths to avoid open redirects.

If a callback receives an unknown, missing, wrong-session, expired, or already-used `state`, the application **rejects the login**, does not exchange the code, does not match against the most recent transaction, and does not create an authenticated session.

## 5. Rules for Handling OIDC `nonce`

1. **Generate independently from `state`** for each authentication request using a CSPRNG, e.g., 32 random bytes. Do not reuse a nonce across logins.
2. **Send `nonce` in the authorization request** to the OP and store the expected value with the `state` transaction in a time-bounded store.
3. **Validate the ID Token before trusting any claims:** verify the signature using valid OP keys, an allowed algorithm, `iss` matching the expected issuer, `aud` containing the client ID, `azp` when required by OIDC rules, `exp`, and related time conditions. Never make trust decisions from claims in an unverified JWT.
4. **Compare values:** if a nonce was sent, the `nonce` claim in the ID Token must be present and equal to the nonce stored for the `state`-verified transaction. A mismatch, missing claim, or missing/expired transaction must fail the login.
5. **Invalidate the transaction after use:** once the callback is processed, the nonce must not be reused as the expected nonce for another authentication.

**Example:** The client sends `nonce=N1` when the user starts logging in. An attacker tries to inject an old ID Token with `nonce=N0` and a still-valid OP signature. Signature, issuer, audience, and expiration checks alone might not distinguish which authentication attempt the token belonged to; comparing `N0 != N1` catches the wrong-transaction token.

A nonce **does not encrypt** tokens, does not replace signature/claims verification, does not protect every API using access tokens, and does not stop an attacker who controls an entire hijacked browser session. It works when stored, compared, and consumed together with a trusted authentication transaction.

## 6. Java Implementation Example

The code below illustrates secure value generation and PKCE S256 calculation. Actual values must be stored in the application's transaction store and never logged directly.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;

public final class OAuthRequestValues {
    private static final SecureRandom RANDOM = new SecureRandom();

    private OAuthRequestValues() {}

    public static String newRandomValue() {
        byte[] bytes = new byte[32]; // 256 random bits
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }

    public static String pkceS256Challenge(String codeVerifier) {
        try {
            byte[] sha256 = MessageDigest.getInstance("SHA-256").digest(
                codeVerifier.getBytes(StandardCharsets.US_ASCII)
            );
            return Base64.getUrlEncoder().withoutPadding().encodeToString(sha256);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 is unavailable", e);
        }
    }
}
```

When starting a transaction:

```java
String state = OAuthRequestValues.newRandomValue();
String nonce = OAuthRequestValues.newRandomValue();
String codeVerifier = OAuthRequestValues.newRandomValue();
String codeChallenge = OAuthRequestValues.pkceS256Challenge(codeVerifier);

// Store (sessionId, state, nonce, codeVerifier, issuer, redirectUri, expiresAt)
// in a short-TTL store; each transaction must be independent.
// Build /authorize URL with state, nonce, codeChallenge, and S256.
// Keep codeVerifier on the client; DO NOT send it in /authorize.
```

The callback-handling sample below is **Java pseudocode** to show the order of checks. Names such as `attemptStore`, `tokenClient`, and `idTokenValidator` are application-provided interfaces, not built-in JDK APIs:

```java
// 1. Verify and consume the transaction for the exact session + callback state.
LoginAttempt attempt = attemptStore.consumeAtomically(sessionId, callbackState)
    .orElseThrow(() -> new SecurityException("Invalid or replayed state"));

if (attempt.expiresAt().isBefore(clock.instant())) {
    throw new SecurityException("Expired login attempt");
}
verifyExpectedAuthorizationServer(attempt.issuer(), callbackIssuer);

// 2. If the callback carries an error: fail without exchanging the code.
rejectIfAuthorizationError(callbackError);

// 3. Exchange the code using the transaction's exact code_verifier + redirect_uri.
TokenResponse tokens = tokenClient.exchangeCode(
    authorizationCode, attempt.codeVerifier(), attempt.redirectUri()
);

// 4. Verify signature, issuer, audience, lifetime, and OIDC claims.
VerifiedIdToken idToken = idTokenValidator.verify(
    tokens.idToken(), attempt.issuer(), expectedClientId
);

// 5. Trust nonce only after the ID Token has been verified.
if (idToken.nonce() == null || !idToken.nonce().equals(attempt.nonce())) {
    throw new SecurityException("OIDC nonce mismatch");
}

// 6. Create the application session and redirect to a validated returnUrl.
createAuthenticatedSession(idToken.subject());
```

Implementation notes:

- `consumeAtomically` must be **atomic** across multi-instance deployments; reading and deleting in two separate operations creates a race-condition window. You can key by `sessionId + state` with an appropriate get-and-delete operation.
- For callbacks containing `error`, still validate `state` first before handling the error; in real code, statement ordering should clearly reflect that. Callback inputs must be validated for format and correctness before accessing the transaction store.
- Use a maintained OIDC/OAuth library to verify ID Tokens and standard parameters; the example above intentionally omits writing a custom JWT verifier or handling JWK rotation.
- If using session cookies, configure `HttpOnly`, `Secure`, and `SameSite` appropriately for the callback type (e.g., `Lax` for top-level GET navigation callbacks). Use HTTPS throughout the entire flow, and never log raw codes, tokens, verifiers, `state`, or `nonce` values.

## 7. When Are `state` and `nonce` Still Not Enough?

| Attack Scenario | Required Control |
| --- | --- |
| Attacker plants an OAuth callback from another transaction into the victim's browser | Random, session-bound `state`, exact comparison, TTL, and one-time consumption |
| ID Token from another login attempt is injected/replayed | Validate the ID Token and compare the current transaction's OIDC `nonce` |
| Authorization code is stolen in transit or injected | Authorization Code Flow with **PKCE S256**, exact redirect URI, TLS, `state` verification |
| Confusion across multiple Authorization Servers/issuers | Bind expected issuer per transaction, check response `iss` when available, and always validate ID Token `iss` |
| Stolen bearer access token used repeatedly to call APIs | Short token lifetime, `aud`/`scope` checks, transport and storage protection; consider sender-constrained tokens such as DPoP or mTLS |
| Stolen refresh token reused | Refresh token rotation with reuse detection, or sender-constrained refresh tokens per system model |
| DPoP proof or signed request is replayed | Check `jti`, `iat`/time window, and DPoP nonce as required by the server; verifier needs state/anti-reuse storage |

For APIs with sensitive operations like money transfers, **business-level** replay protection also requires idempotency keys, unique transaction IDs, and server-side transaction controls. OIDC `nonce` does not replace those measures.

## 8. Common Mistakes and Testing

| Implementation Mistake | Consequence | Expected Test |
| --- | --- | --- |
| One static `state` for all logins | Predictable or mismatched callbacks | Two consecutive logins produce different `state` values |
| Only checking that `state` exists without matching the exact session | Login CSRF or transaction confusion | Valid `state` from browser A is rejected in browser B |
| Retaining `state` after the first callback | Duplicate processing or race conditions | Second callback with the same `state` is rejected |
| Accepting an expired `state` | Stale transactions can still complete | `state` past TTL is rejected |
| Decoding the ID Token without verifying signature and claims | Forged/misissued tokens may be accepted | Token with bad signature, `iss`, `aud`, or `exp` is rejected |
| Sending `nonce` but not comparing it with the ID Token claim | Valid token from another transaction is accepted | Token with an old, different, or missing `nonce` is rejected |
| Sending `code_verifier` in the authorization URL or logs | Leaks PKCE proof | `code_verifier` appears only in client storage and the token request |
| Assuming `state`/`nonce` prevents access token replay | Resource Server protections omitted | API still enforces expiration, audience, scope, and appropriate controls |

A minimal test suite should cover: valid flow succeeds; missing/wrong `state`; wrong session; expired transaction; duplicate callback; ID Token missing/wrong `nonce`; ID Token invalid signature/issuer/audience; code with wrong PKCE; AS with unexpected issuer; and two parallel login transactions not overwriting each other.

## 9. Key Takeaways

- `state` answers: **"Does this OAuth response belong to the exact transaction and browser session I initiated?"**
- OIDC `nonce` answers: **"Was this verified ID Token issued for the exact current authentication request?"**
- **PKCE** binds the authorization code exchange to the client that initiated the flow; all three should work together in the Authorization Code Flow.
- Every anti-replay value must be **cryptographically random, time-bounded, bound to the right context, and verified before trusting the outcome**. For single-use transactions, atomic consumption is required.
- Token verification at the Resource Server, refresh token protection, and business-operation replay protection are separate defense layers.

**Reference standards:** OAuth 2.0 (RFC 6749); OpenID Connect Core 1.0; PKCE (RFC 7636); OAuth 2.0 Authorization Server Issuer Identification (RFC 9207); DPoP (RFC 9449); OAuth 2.0 Security Best Current Practice (RFC 9700).
