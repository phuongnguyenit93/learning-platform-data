# State parameter

## Learning objectives

After this lesson, you will be able to:

- Explain what the **`state` parameter** is and where it travels in the **authorization request** and **authorization response** in OAuth 2.0/OIDC.
- Describe how `state` binds the callback to the **initiated client transaction and session**, mitigating **login CSRF, authorization response injection, and flow mix-ups**.
- Generate `state` using a **CSPRNG**, store time-bounded pending transactions, match against the exact session, and **consume once**.
- Distinguish **`state`**, **PKCE `code_verifier`/`code_challenge`**, **OIDC `nonce`**, **issuer (`iss`)**, and session cookies.
- Handle `state` properly across **web backends/BFFs, SPAs, multiple tabs, multiple Authorization Servers**, success callbacks, and error callbacks.
- Identify flaws such as predictable `state`, missing `state` validation, global `state`, reuse, cross-session callbacks, open redirects, and logging sensitive data.
- Design pseudocode, Java/JavaScript implementations, and **negative tests** to verify a secure OAuth flow.

## 1. What is the `state` parameter?

OAuth 2.0 defines the **`state`** parameter so the client can carry a value across the browser-mediated authorization flow. The client sends `state` to the Authorization Server's (AS) **authorization endpoint**. If the request includes `state`, the AS returns **that exact value** in the authorization response per protocol rules.

Example Authorization Code + PKCE request with illustrative values:

~~~http
GET /oauth2/authorize?response_type=code&client_id=dashboard-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread&state=EXAMPLE_RANDOM_STATE&code_challenge=EXAMPLE_S256_CHALLENGE&code_challenge_method=S256 HTTP/1.1
Host: identity.example.test
~~~

After completing authorization, the AS may redirect the browser back to the callback:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.test/callback?code=EXAMPLE_AUTH_CODE&state=EXAMPLE_RANDOM_STATE
~~~

The client must not accept the callback merely because **`code`** is present. It must verify whether the **returned `state`** matches a transaction **previously created by this client for that exact session**.

**`state` is not an access token, refresh token, ID token, scope, role, or client secret.** It is a correlation value within the OAuth flow. While `state` can represent application context, in a secure design it should be a random **opaque** reference pointing to stored transaction context.

### What do the standards say about `state`?

RFC 6749 recommends (**RECOMMENDED**) `state` in authorization requests, requires the AS to echo it if sent by the client, and explains how to use it for CSRF protection at the redirect URI.

RFC 9700 (OAuth 2.0 Security Best Current Practice) requires that **clients implement CSRF protection** for the redirect URI. When the client ensures the AS supports PKCE, the standard permits relying on PKCE's CSRF protection under appropriate conditions; in OIDC, `nonce` also plays a protective role per profile.

That **does not render `state` obsolete**: `state` provides explicit client-side correlation **prior to token exchange**, binds the exact verifier/issuer/session, manages concurrent transactions, and covers error callbacks. This lesson follows an easily verifiable best practice: **Authorization Code + PKCE + per-session single-use random `state`**.

## 2. Which trust boundary does `state` protect?

In the Authorization Code flow, the client initiates a request, redirects the browser to the AS, and receives the authorization response via redirect. The browser is an environment navigable by users and external origins; therefore, **the client's callback is a trust boundary**.

~~~text
Client creates transaction and random state
    -> Browser navigates to Authorization Server
    -> AS handles authentication / authorization
    -> Browser returns to client: code + state
    -> Client verifies callback belongs to the initiated transaction
    -> Client only then exchanges code and verifies tokens
~~~

A callback URL can be opened directly, pasted from elsewhere, or deliberately fed to the browser by an attacker. Not every request hitting `/callback` belongs to a legitimate in-flight authorization flow.

`state` helps distinguish:

- **Expected callback:** `state` exists in **this session's** pending transactions, is unexpired, and is unused.
- **Callback without a transaction:** `state` is missing or absent from pending transactions.
- **Callback from another session:** `state` belongs to someone else's transaction, not the current browser session.
- **Replayed callback:** `state` was already consumed earlier.
- **Cross-flow callback:** `state` belongs to a different AS, client, verifier, or login intent than the context being used.

**Important limitation:** `state` is client-side correlation proof—it does not replace signature/token verification at the Resource Server, does not directly stop a party holding a code from calling the token endpoint, and does not by itself solve every mix-up vector across multiple ASes.

## 3. A login CSRF scenario

Suppose Dashboard lets users sign in via an OpenID Provider.

1. The attacker starts an authorization flow for **`attacker-account`**, which they own.
2. The AS issues an authorization code for the attacker's transaction.
3. The attacker tricks the victim's browser into visiting the callback URL carrying that code.
4. Dashboard **skips `state` verification**, exchanges the code, and creates an app session.
5. The victim sees the UI looking signed in, except the session is bound to **the attacker's account**.

This is **login CSRF / session swapping**. For instance, the victim might unknowingly save sensitive data into an account owned by the attacker.

Diagram:

~~~mermaid
sequenceDiagram
    participant A as Attacker
    participant V as Victim's browser
    participant C as OAuth Client
    participant AS as Authorization Server

    A->>AS: Start login with attacker-account
    AS-->>A: Authorization code for transaction A
    A->>V: Navigate to callback containing code A
    V->>C: Callback code A and state A
    C->>C: Look up state A in victim session's pending store
    C-->>V: Reject because no matching transaction exists
    Note over C: Never exchange code A; never create attacker-account session
~~~

When the client maintains `state` properly bound to the **originating session**, a callback carrying another session's code/state cannot be accepted as the victim's transaction.

### Why is checking `state != null` insufficient?

A check like this provides no real CSRF defense:

~~~text
if callback.state != null:
    acceptCallback()
~~~

`state` is not a token "certified as belonging to the right session" by the AS; the AS simply **echoes** it. The client must hold a pending record created **before the redirect**, inside the **exact browser/session context**, and verify the full value.

## 4. Lifecycle of `state`

A secure implementation follows these states:

~~~mermaid
stateDiagram-v2
    [*] --> Created: Client generates CSPRNG state
    Created --> Pending: Store transaction and session binding
    Pending --> Matched: Callback with valid unexpired state
    Pending --> Rejected: Missing, wrong, or expired state
    Matched --> Consumed: Consume once atomically
    Consumed --> Continued: Verify issuer and process code/error
    Continued --> [*]
    Rejected --> [*]
~~~

Six key operations:

**1. Generate.** Create a fresh cryptographic random value **for each authorization request**.

**2. Store.** Save `state` in a transaction record with **browser/session binding**, TTL, chosen issuer, and flow metadata.

**3. Send.** Send `state` in the authorization request. The AS does not need to understand the client's internal record semantics.

**4. Validate.** When the callback arrives, locate the current session's matching transaction; check `state`, expiry, issuer, and context.

**5. Consume.** Atomically mark as used / delete the transaction so repeated callbacks are rejected.

**6. Cleanup.** Purge abandoned or expired transactions; cap pending states per session to prevent memory exhaustion.

Illustrative record:

~~~text
PendingAuthorization:
    state                 random opaque value
    browserSessionId      initiator's session
    issuer                selected trusted AS
    clientId              registered client
    redirectUri           registered callback URI
    codeVerifier          transaction-specific PKCE verifier
    oidcNonce             OIDC nonce if flow uses it
    returnPath            validated internal path
    createdAt             creation timestamp
    expiresAt             short expiration
    consumed              false
~~~

This is strictly an internal model; OAuth 2.0 does not mandate these exact fields. The core invariant is that **`state` points to a single existing transaction and cannot be reused**.

## 5. Generating unpredictable `state`

`state` protecting against CSRF must carry adequate entropy. A common practical choice is **128–256 bits of cryptographic randomness**, Base64URL-encoded. This is engineering guidance, **not a fixed number mandated by RFC 6749**.

Never use predictable or repetitive values:

~~~text
state = "login"
state = "12345"
state = userId
state = currentUnixTimestamp
state = hash(email)
state = Math.random().toString()
state = hardcodedConstant
~~~

Hashes of predictable inputs remain predictable. Timestamps and user IDs can also leak data or help attackers collide/guess values.

### Java: `SecureRandom`

~~~java
import java.security.SecureRandom;
import java.util.Base64;

public final class StateGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    public static String createState() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }

    private StateGenerator() {}
}
~~~

32 bytes equals 256 bits; unpadded Base64URL representation is **43 characters**. Never use this `state` as a client secret or API token; it must still be stored and checked with its transaction.

### JavaScript: Web Crypto

~~~javascript
function generateState() {
  const bytes = new Uint8Array(32);
  crypto.getRandomValues(bytes);

  return btoa(String.fromCharCode(...bytes))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/g, "");
}

const state = generateState();
~~~

This example uses browser APIs and requires a Web Crypto environment. **Never use `Math.random`** for `state`. In a real SPA, generate a separate **`code_verifier`** meeting PKCE entropy and format rules rather than reusing `state` as the verifier.

## 6. In which context must `state` be stored?

Because `state` travels in authorization/callback URLs, it is observable along redirects and is not designed as a permanently confidential secret. CSRF defense relies on **`state` being unpredictable, the transaction existing before the callback, and strict session binding**.

### 6.1 BFF or web backend

A web backend can identify the browser via a session cookie and store pending transaction maps server-side:

~~~text
Browser:
    Cookie __Host-session=opaque-id; Secure; HttpOnly; SameSite=Lax

Backend session store:
    session-id:
        pendingStateA -> issuer A, verifier A, TTL A
        pendingStateB -> issuer B, verifier B, TTL B
~~~

This cookie is an **application session cookie**, not an OAuth refresh token. The backend isolates pending entries per browser session. Callbacks carrying a `state` from **another session** must be rejected.

**`Secure`, `HttpOnly`, `SameSite`** serve complementary roles without replacing `state`. Also prevent **session fixation**, scope cookies to exact host/path, protect the store, and enforce policy before creating an authenticated session.

In multi-instance backends, the state store requires shared session storage or sticky routing, and **one-time consumption** must be atomic so two nodes cannot both succeed concurrently.

### 6.2 Pure browser SPA

A backendless SPA can store pending transactions in the tab's **`sessionStorage`** or an equivalent temporary store. The callback must look up the exact transaction created before redirect.

~~~javascript
const state = generateState();

const pending = {
  issuer: "https://identity.example.test",
  codeVerifier: "EXAMPLE_PKCE_VERIFIER",
  createdAtMs: Date.now()
};

sessionStorage.setItem(
  "oauth_tx:" + state,
  JSON.stringify(pending)
);

// When the browser returns to the callback:
const params = new URLSearchParams(window.location.search);
const returnedState = params.get("state");
const key = returnedState && "oauth_tx:" + returnedState;
const saved = key ? sessionStorage.getItem(key) : null;

if (!saved) {
  throw new Error("No matching authorization transaction");
}
sessionStorage.removeItem(key);
// Must still check TTL/issuer and handle code or error.
~~~

**This is a minimal correlation snippet, not a complete OAuth client.** Production code must generate a compliant PKCE verifier, handle duplicate parameters, verify issuer, TTL, token responses, and all error paths.

**`sessionStorage` is not an XSS-proof secret vault.** Malicious same-origin scripts can read storage and abuse SPA logic. Tab-scoped storage helps correlation, though callbacks opening in a new tab will miss `sessionStorage`; design UI/redirects accordingly.

### 6.3 Is a single global map keyed solely by `state` enough?

A shared global **`state → pending`** map across all users that lets any browser presenting a known `state` complete the callback may **fail to enforce session binding**. The receiver must prove that `state` **belongs to the initiating context**, not merely that it "exists somewhere in the system."

## 7. What must the callback verify?

| Condition | Why it matters | Behavior when invalid |
| --- | --- | --- |
| **`state` present** if authorization request sent it | Reject responses missing correlation. | Reject. |
| **Exact full `state` matches pending transaction** | Prevents forged/misrouted responses. | Reject. |
| **Transaction belongs to current browser session** | Prevents login CSRF/session swapping. | Reject. |
| **Within TTL** | Avoids infinitely valid pending states. | Reject and clean up. |
| **Not yet consumed** | Prevents callback replay/double use. | Reject. |
| **Matches transaction's issuer/client/redirect URI** | Prevents exchanging code at wrong AS or client. | Reject. |
| **PKCE verifier belongs to the same transaction** | Code is bound by AS to that flow's challenge. | Never exchange code with arbitrary verifiers. |
| **Strict parameter parsing** | Prevents duplicate parameters causing parser discrepancies. | Reject malformed responses. |

Examples of bad matching:

~~~text
Wrong:
    returnedState != null
    returnedState.startsWith("oauth-")
    returnedState.substring(0, 5) == expected.substring(0, 5)

Right:
    returnedState == pendingTransaction.state
    AND pendingTransaction.belongsTo(currentBrowserSession)
    AND pendingTransaction.isNotExpired()
    AND pendingTransaction.isUnused()
~~~

The client must verify the **full intact value**, never prefixes or substrings. When comparing secrets directly, constant-time comparison helps prevent timing side channels, though **session binding and single-use** matter even more than string comparison alone.

### Verify `state` before token exchange

Never follow this sequence:

~~~text
Receive code
    -> POST /token to exchange code
    -> create login session
    -> check state afterward
~~~

Otherwise tokens are already exchanged or sessions altered before knowing whether the callback belongs to a valid flow.

Proper order:

~~~text
1. Parse callback and identify browser session.
2. Look up pending transaction matching state.
3. Verify state, TTL, one-time use, issuer, and required context.
4. If response is an error, handle error per transaction and stop.
5. If code is present, use the transaction's verifier at the trusted token endpoint.
6. Verify token/OIDC response and only then finalize the session.
~~~

## 8. Pseudocode: one pending transaction per `state`

~~~text
function beginAuthorization(session, chosenIssuer, returnPath):
    require chosenIssuer in configuredTrustedIssuers
    require returnPath is validatedInternalPath

    state = randomBase64UrlCSPRNG(32 bytes)
    verifier = generatePkceVerifier()
    nonce = generateOidcNonceIfNeeded()

    session.pendingOAuth[state] = {
        issuer: chosenIssuer,
        verifier: verifier,
        nonce: nonce,
        redirectUri: registeredRedirectUri(chosenIssuer),
        returnPath: returnPath,
        expiresAt: serverNow() + SHORT_TTL
    }

    return buildAuthorizationUrl(
        trustedAuthorizationEndpoint(chosenIssuer),
        state,
        pkceS256Challenge(verifier),
        nonce
    )

function handleCallback(session, response):
    state = strictParseExactlyOneState(response)
    if state is missing:
        reject("missing_state")

    transaction = session.pendingOAuth.removeAtomically(state)
    if transaction is missing:
        reject("unknown_or_reused_state")
    if serverNow() >= transaction.expiresAt:
        reject("expired_state")

    verifyAuthorizationResponseIssuerIfRequired(
        response,
        transaction.issuer
    )

    if response.error is present:
        showSafeAuthorizationError(response.error)
        stop

    code = strictParseExactlyOneAuthorizationCode(response)
    if code is missing:
        reject("missing_code")

    tokenResult = exchangeCodeUsingTrustedConfiguration(
        issuer = transaction.issuer,
        redirectUri = transaction.redirectUri,
        code = code,
        codeVerifier = transaction.verifier
    )

    validateTokenAndOidcResponse(tokenResult, transaction)
    finishSessionWithValidatedIdentity(transaction.returnPath)
~~~

Boundaries preserved:

- **`chosenIssuer`** comes from trusted configuration, never taking a token endpoint self-declared in the callback.
- **`returnPath`** is a validated internal path, never letting `state` act as an open redirect URL.
- **`pendingOAuth`** is isolated per browser session with a short TTL.
- **`removeAtomically`** ensures a transaction cannot succeed twice under concurrency.
- **`codeVerifier`** is saved before redirect and bound to `state`, never accepted from callback inputs.
- **ID token/access token** still undergo full profile validation after exchange.
- Never treat `code` or `state` alone as permission to access the Orders API.

## 9. Java 17 example: per-session `state` storage and single-use consumption

The snippet below illustrates only the **transaction store layer**—it does not perform OAuth HTTP calls, manage cookies, or verify ID tokens. `perSession` must be a map belonging to one specific browser session; to support concurrent callbacks on a single node, use `ConcurrentHashMap` or an equivalent atomic store.

~~~java
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class OAuthStateStore {
    private static final SecureRandom RNG = new SecureRandom();
    private static final Duration TTL = Duration.ofMinutes(5);

    public record Pending(
            String issuer,
            String redirectUri,
            String codeVerifier,
            String oidcNonce,
            String allowedReturnPath,
            Instant createdAt
    ) {}

    public static String create(
            Map<String, Pending> perSession,
            Clock clock,
            String trustedIssuer,
            String registeredRedirectUri,
            String pkceVerifier,
            String nonce,
            String allowedReturnPath
    ) {
        Objects.requireNonNull(perSession);
        Objects.requireNonNull(clock);

        byte[] random = new byte[32];
        RNG.nextBytes(random);
        String state = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(random);

        perSession.put(state, new Pending(
                trustedIssuer,
                registeredRedirectUri,
                pkceVerifier,
                nonce,
                allowedReturnPath,
                clock.instant()));
        return state;
    }

    public static Optional<Pending> consume(
            Map<String, Pending> perSession,
            Clock clock,
            String receivedState
    ) {
        Objects.requireNonNull(perSession);
        Objects.requireNonNull(clock);

        if (receivedState == null || receivedState.length() != 43) {
            return Optional.empty();
        }

        // With ConcurrentHashMap, remove(key) is atomic.
        Pending pending = perSession.remove(receivedState);
        if (pending == null) {
            return Optional.empty();
        }

        Instant expiresAt = pending.createdAt().plus(TTL);
        if (!clock.instant().isBefore(expiresAt)) {
            return Optional.empty();
        }
        return Optional.of(pending);
    }

    private OAuthStateStore() {}
}
~~~

### Limitations of this example

- The map must be **per-browser-session**. A shared global map lacking session binding **is insufficient against login CSRF**.
- The code does not cap pending transactions or evict abandoned records. Production systems must add TTL cleanup, storage caps, and rate limiting.
- It does not handle the ultra-rare random key collision in the same map; when strict, regenerate if present or use `putIfAbsent`.
- Across multiple backend instances, a per-JVM `ConcurrentHashMap` is insufficient; use a shared store with **cross-instance atomic consumption**.
- The **43-character** check assumes 32 random bytes. Changing state format requires updating the parser rule together.
- **5-minute TTL is illustrative only**, not an OAuth standard mandate.
- Callers must enforce **`trustedIssuer`**, **`redirectUri`**, and **`returnPath`** from config/allowlists; this helper does not validate them.
- Full callback handling must also verify `iss`, PKCE, OIDC `nonce`, duplicate `state` params, and tokens.

## 10. `state`, PKCE, OIDC `nonce`, and `iss` are distinct mechanisms

| Mechanism | When is it sent? | Where is it verified? | Primary protection |
| --- | --- | --- | --- |
| **`state`** | Authorization request; echoed by AS in response. | **Client at callback**. | Transaction correlation, CSRF defense, selecting exact pending context. |
| **`code_challenge`** | Authorization request. | Recorded by AS and bound to code. | Binds code to verifier per PKCE. |
| **`code_verifier`** | Held by client in transaction; sent in token request. | **AS at token endpoint**. | Stops parties lacking the verifier from exchanging an intercepted code. |
| **OIDC `nonce`** | Authorization request. | **Client checks `nonce` in ID token** when applicable. | Binds ID token to session, mitigating replay/substitution. |
| **`iss`/issuer identification** | Verified AS per profile/metadata. | Client/RS at trust boundaries. | Identifies exact issuer, mitigating AS mix-up. |
| **Session cookie** | Browser ↔ client/backend. | Backend/browser session layer. | Identifies initiating session to complete login. |

### PKCE is not `state`

PKCE proves at the **token endpoint** that the party exchanging the code possesses the verifier matching the authorization request's challenge. `state` lets the client tell which transaction an authorization response belongs to **before token exchange**. Both mechanisms are typically deployed together.

An intercepted code cannot reveal the verifier, and a random `state` alone does not prove the exchanger holds the verifier. They have different purposes and verification locations.

### `nonce` is not `state`

In OIDC:

~~~text
Authorization request:
    state = random-state-A
    nonce = random-nonce-B

Authorization response:
    state = random-state-A

ID token:
    "nonce": "random-nonce-B"
~~~

The client checks **`state` at the callback**, then checks **`nonce` inside the ID token** when required by profile. Never compare `nonce` against `state` or treat an ID token as an Orders API access token.

### Issuer is not `state`

A client might send a valid `state` to AS-A yet receive a response from AS-B in a mix-up attack. Transaction correlation identifies which AS the client expected; the client still needs to **verify which AS actually returned the response** per profile.

When implementing **RFC 9207**, the client matches the **`iss` parameter in the authorization response** against the expected issuer. Other designs such as distinct redirect URIs per AS may also fit. **`state` alone must never be considered complete protection against all mix-up attacks.**

## 11. Error callbacks still require `state` validation

The AS may return an error if the user denies consent or the request is disallowed:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.test/callback?error=access_denied&state=EXAMPLE_RANDOM_STATE
~~~

The client must still:

1. Identify the browser session and locate the pending transaction.
2. Verify the returned `state` matches the transaction, is unexpired, and unused.
3. Consume the transaction.
4. Process the error and display a safe message.
5. **Never** establish an authenticated session or exchange a code from an error callback.

If `state` mismatches, do not mutate another transaction's state merely because the error name looks valid. An uncorrelated error callback is still an untrusted response outside the initiated session.

The AS also has the duty never to redirect errors to an **invalid `redirect_uri`**; the client must never skip `state` checks to compensate for AS misconfigurations.

## 12. Multiple tabs and concurrent authorization transactions

A common bug occurs when a web app stores only **a single `state` per session**:

~~~text
Tab A generates state-A and verifier-A.
Session expectedState = state-A.

Tab B generates state-B and verifier-B.
Session expectedState = state-B.

Tab A receives callback state-A.
App remembers only state-B -> Tab A login fails.
~~~

The wrong fix is disabling `state` validation across tabs; that destroys protection.

### A better design

~~~text
Session.pendingOauth = {
    state-A: { verifier-A, issuer-A, createdAt-A, returnPath-A },
    state-B: { verifier-B, issuer-B, createdAt-B, returnPath-B }
}
~~~

When callback A arrives, it uses verifier-A and issuer-A; B stays pending until completed or expired.

**Multi-tab requirements:**

- Each flow gets its **own** `state` and `code_verifier`.
- Store transactions keyed by `state`; never use global `currentVerifier`/`currentIssuer` variables.
- Enforce single-use consumption and TTL per record.
- Cap maximum pending transactions per session to prevent abuse.
- SPA `sessionStorage` is isolated per tab; callbacks landing in a different tab may not see `state`.
- Multi-instance BFFs need shared session stores and atomic operations.
- If two tabs complete login under two different accounts, the app needs an **explicit session-replacement policy** rather than letting a late callback silently overwrite a newer session.

## 13. `state` and return URLs: preventing open redirects

An application often needs to return users to the page they visited before logging in:

~~~text
Before login: /orders/123
After login:  /orders/123
~~~

Never embed a user-supplied URL directly into `state` and redirect blindly:

~~~text
UNSAFE:
    state = "https://untrusted.example/collect"
    onCallback: redirect(response.state)
~~~

That creates an **open redirect**, enabling phishing or leaking sensitive data in misconfigured flows.

Safe pattern:

~~~text
state = randomOpaqueState

pending[state] = {
    returnPath: "/orders/123",
    issuer: "https://identity.example.test",
    verifier: "...",
    expiresAt: "..."
}
~~~

Accept only a **validated internal `returnPath`**. Reject arbitrary scheme/host strings, protocol-relative URLs like `//external.example`, backslashes, multi-layered URL encodings, or paths interpreted unexpectedly by parsers.

If redirecting to external URLs is strictly required, enforce an **explicit allowlist and dedicated policy**—never trusting raw `state` or query strings.

### Signed or encrypted `state`

Some clients pack metadata into a **signed `state`** rather than server-side storage:

- **Signing** verifies integrity against tampering, but **does not encrypt contents**.
- **Encryption** hides contents when keys are properly managed, yet does not automatically enforce session binding.
- Signed `state` is not inherently **one-time**; it still requires nonce/replay tracking or equivalent.
- If a browser can submit another session's `state` undetected, CSRF protection remains incomplete.
- Never place access tokens, refresh tokens, secrets, or sensitive PII inside URLs even with signing/encryption unless the profile has been thoroughly vetted.

For web backends with session stores, **opaque random `state`** backed by server-side context is generally simpler to reason about, revoke, and audit.

## 14. Is `state` an absolute secret?

`state` appears in authorization and callback URLs, so it can surface in:

- Browser history or copied URLs.
- Proxy access logs, tracing, analytics, and network debuggers.
- Callback requests, crash reports, or error telemetry.
- `Referer` headers and third-party scripts on callbacks, depending on browser and policy.

Therefore, `state` should be an **opaque PII-free string**, short-lived, and single-use. Never put passwords, access/refresh tokens, client secrets, or sensitive personal identifiers inside `state`.

**Never log raw codes, `state`, or verifiers** without a vetted security justification; logging safe error codes like **`STATE_MISSING`**, **`STATE_MISMATCH`**, or **`STATE_REUSED`** is much safer. Use non-credential internal transaction IDs for log correlation.

Enforce **HTTPS/TLS**, exact redirect URIs, and minimal third-party scripts on callbacks. In SPAs, you can strip `code`/`state` from the URL via `history.replaceState` after safe parsing and processing—never clearing them before extracting validation fields.

If `state` leaks directly from a victim's session, its protection weakens; combine it with PKCE, XSS defenses, and issuer validation.

## 15. `state` does not solve every token security problem

| Threat | How far `state` helps | Complementary controls |
| --- | --- | --- |
| **Login CSRF / response injection** | Directly binds callback to the session. | PKCE, session binding, TTL/single-use. |
| **Authorization code interception** | Does not stop code redemption at the AS on its own. | PKCE, client authentication/binding, TLS. |
| **AS mix-up** | Helps look up the chosen issuer, insufficient alone. | RFC 9207 `iss` or appropriate mix-up defenses. |
| **OIDC ID token replay/confusion** | Does not replace ID token validation. | `nonce`, `iss`/`aud`/`exp` per OIDC. |
| **Open redirect** | Does not block on its own. | Strict redirect URIs, return URL allowlists. |
| **XSS in SPA** | Does not stop malicious same-origin scripts. | CSP, XSS defenses, minimize browser credentials. |
| **Copied AT** | None. | TLS, TTL, scope/audience, sender-constraining, revocation. |
| **Stolen RT** | None. | Rotation or sender-constraining, safe storage, revocation. |
| **Wrong role/scope at API** | None. | RS verifies tokens and enforces resource permissions. |
| **CSRF on cookie-authenticated APIs** | Insufficient; different trust boundary. | `SameSite`, `Origin` checks, CSRF tokens/app policy. |
| **Client credentials misuse** | Flow lacks browser callbacks with `state`. | Client authentication, grant and scope policy. |

**`state` solves a specific OAuth transaction correlation problem.** A valid `state` never implies the user can edit Order #123 or that a JWT is inherently trustworthy.

## 16. OAuth callback CSRF differs from post-login application CSRF

Two distinct cases:

~~~text
OAuth callback:
    GET /oauth/callback?code=...&state=...

Post-login app action:
    POST /orders/123/approve
    Cookie: __Host-session=...
~~~

For the OAuth callback, the question is **whether the response belongs to this session's authorization request**. `state`/PKCE/issuer context answers that.

For the `POST` order approval, the question is **whether another site can abuse the browser into automatically sending an authenticated request with the session cookie**. The app needs cookie-appropriate anti-CSRF controls such as `SameSite`, `Origin`/`Referer` checks, CSRF tokens, or equivalent mechanisms.

**OAuth `state` does not replace anti-CSRF defense on the Orders API**, and an order-approval CSRF token does not replace OAuth `state`.

### `SameSite` cookies and AS redirects

An authorization response is a **cross-site navigation** whenever the AS and client reside on different sites.

- **`SameSite=Lax`** typically allows top-level GET navigations in standard authorization code flows under browser rules.
- With **`response_mode=form_post`**, iframes, or alternative setups, cookies behave differently; test against target browsers and profiles.
- Never "fix" a missing session on callback by **removing `state` checks** or accepting mismatched sessions.
- Adjust cookie/session/redirect architecture properly rather than introducing security bypasses.

## 17. Multiple Authorization Servers and mix-up risk

A client integrating two ASes:

~~~text
Issuer A: https://identity-a.example.test
Issuer B: https://identity-b.example.test
~~~

`state-A` maps to AS-A, `state-B` maps to AS-B. The client must know **which issuer was chosen** and ensure an authorization response cannot trick it into sending a code, client secret, or `code_verifier` to the **wrong token endpoint**.

Unsafe pattern:

~~~text
Callback contains:
    code = some-code
    state = some-state
    token_endpoint = https://attacker.example/token

Client:
    sends code/client secret to the callback-declared token_endpoint
~~~

Safe pattern:

1. Look up the pending transaction using **`state` and browser session**.
2. Retrieve the **`expected issuer`** from saved transaction data.
3. Verify the authorization response's issuer per applicable profile, e.g., **RFC 9207 `iss`**.
4. Call the configured/discovered **trusted token endpoint** for that issuer—never taking a URL from the callback.
5. If the issuer mismatches, reject rather than "trying another AS."

**`state` is an essential correlation key, not proof authenticating the Authorization Server itself.**

## 18. Negative test suite and expected behavior

| Scenario | Setup | Expected result |
| --- | --- | --- |
| **Valid `state`** | Pending belongs to session, unexpired, unused. | Proceed to check issuer, code, PKCE, tokens. |
| **Missing `state`** | Initial request sent `state`, callback omits it. | Reject before token exchange. |
| **Wrong `state`** | Callback sends a different value. | Reject; create no session. |
| **Cross-session `state`** | Browser A's `state-A` sent to Browser B. | Reject. |
| **Consumed `state`** | Second callback reuses the same `state`. | Reject replay. |
| **Expired `state`** | Callback arrives after pending record TTL. | Reject and clean up. |
| **Matching prefix** | Only first few characters of `state` match. | Reject. |
| **Duplicate `state` params** | Callback contains two different `state` values. | Reject via strict parser. |
| **Oversized/malformed `state`** | Multi-MB string or invalid format. | Reject early; bound resources. |
| **Login CSRF** | Attacker's code and attacker-session `state` fed to victim browser. | Reject. |
| **Authorization error with valid `state`** | `error=access_denied`, valid `state`. | Consume, display error, create no session. |
| **Authorization error with wrong `state`** | Valid error name, mismatched `state`. | Never apply error to unrelated transaction. |
| **Multi-tab** | Two parallel `state` and verifier pairs. | Each callback uses its matching transaction. |
| **Wrong issuer** | `state` matches, but `iss` mismatches expected issuer. | Reject per mix-up protection. |
| **Wrong verifier** | Code-A exchanged with verifier-B. | AS rejects per PKCE; client never swaps verifiers. |
| **Malicious return URL** | `returnPath` tries redirecting to external host. | Never redirect to untrusted destinations. |
| **Missing session cookie** | Callback lacks initiating session context. | Never accept solely from a global `state` map. |
| **Race condition** | Two concurrent callbacks with identical `state`. | At most one atomic consume succeeds. |
| **`state` in logs** | Request query hits proxies/telemetry. | Redact and limit storing credentials/transaction tokens. |

### Expiration boundary testing

Assume a **5-minute** pending `state` TTL:

~~~text
10:00:00 -> create state-A.
10:04:59 -> consume state-A succeeds.
10:05:00 -> another state-A callback: rejected because already used.

10:10:00 -> create state-B.
10:15:00 -> consume state-B: expired, rejected.
~~~

In Java tests, use **`Clock.fixed`** or a controllable fake clock rather than wall-clock sleeps. **A 5-minute TTL is only a policy example**, not a mandatory OAuth rule.

## 19. Synthesis scenario: Dashboard, two tabs, and two IdPs

Dashboard offers two login options:

~~~text
Company SSO:
    issuer = https://company-id.example.test

Partner SSO:
    issuer = https://partner-id.example.test
~~~

The user opens two tabs:

- **Tab A:** Company SSO login, `state-A`, `verifier-A`, `returnPath=/orders`.
- **Tab B:** Partner SSO login, `state-B`, `verifier-B`, `returnPath=/reports`.

Tab B completes first:

1. Client receives `state-B`, looks up the browser session's transaction, and confirms it is unexpired.
2. Verifies the response issuer is Partner SSO per implemented mechanism.
3. Consumes `state-B`.
4. Exchanges the code at Partner SSO's token endpoint with `verifier-B`.
5. Validates tokens/ID token per profile.
6. Updates session per policy and redirects strictly to validated **`/reports`**.

Later, Tab A returns:

- May be processed per policy if transaction A remains valid and the session context did not change incompatibly.
- If the session's user/account already changed, the app may require restarting the flow rather than silently overwriting the session.
- Either way, **never skip `state` validation** or use `verifier-B` for callback A.

An app storing only global `currentState` or `currentIssuer` easily confuses flows; keying transactions by `state` solves correlation, not merely checking that a parameter exists in the URL.

## 20. `state` parameter implementation checklist

1. **Generation:** Fresh `state` per authorization request via CSPRNG, high entropy, unpredictable?
2. **Format:** Opaque/URL-safe `state`, containing no AT, RT, client secret, password, or PII?
3. **Pre-redirect storage:** Pending transaction holds `state`, issuer, verifier, TTL, redirect URI, and OIDC `nonce` if needed?
4. **Session binding:** Callback accepts only a `state` belonging to the **exact initiating browser session/client context**?
5. **Exact `state` match:** Rejects missing, wrong, expired, already-used, or duplicate `state` parameters?
6. **One-time use:** Transaction consumed atomically, preventing replayed callbacks or concurrent races both succeeding?
7. **Multi-tab:** Supports mapping multiple pending transactions, each with its own verifier/issuer, bounded and cleaned up?
8. **PKCE:** S256 code verifier/challenge per profile; AS checks verifier at token endpoint?
9. **OIDC `nonce`:** If used, client verifies `nonce` inside ID token per OIDC?
10. **Multi-AS:** Verifies issuer or mix-up defense (e.g., RFC 9207) without picking token endpoints from callbacks?
11. **Redirect URI:** AS/client enforces registered URIs with no open redirects?
12. **Return URL:** Uses only validated/allowlisted internal paths, never redirecting directly to raw `state` strings?
13. **Error callbacks:** `state` still validated on error responses; never creates authenticated sessions on user denial?
14. **Cookies:** Backend session cookies carry protective attributes compatible with `SameSite`/`form_post` per flow?
15. **SPA:** Never treats `sessionStorage`/`localStorage` as a secret vault; enforces XSS protection and tab-aware callbacks?
16. **TLS:** Authorization/token endpoints over HTTPS with trusted certificates/hostnames/issuers?
17. **Logs/telemetry:** Never logs raw codes, `state`, verifiers, or tokens; records safe error codes/correlation metadata?
18. **Token validation:** After `state`, still verifies ID/access tokens per profile, issuer/audience/expiry, and policy?
19. **Negative tests:** Covers login CSRF, replay, wrong session, TTL, wrong issuer, multi-tab, error callbacks, and malicious redirects?
20. **Separation of concerns:** Never confuses `state` with roles, scopes, audience, or Resource Server permissions?

## Conclusion

**The `state` parameter binds an authorization response back to the authorization request that the client actually initiated.** It must be **unpredictable, stored bound to the right session/transaction, time-limited, and single-use**. Clients must verify the callback before exchanging the authorization code or creating a session; holding a valid code with a mismatched `state` **is never enough to accept a login**.

In modern OAuth 2.0/OIDC, `state` works alongside **PKCE, OIDC `nonce` when applicable, issuer verification, redirect URI matching, TLS, and session security**. It neither replaces those checks nor replaces Resource Server authorization. A sound architecture preserves clear trust boundaries: **the client verifies its transaction; the AS verifies grants and issues tokens; the Resource Server verifies access tokens and resource permissions**.

### References

- [RFC 6749 — OAuth 2.0 Authorization Framework, Section 4.1.1: Authorization Request](https://www.rfc-editor.org/rfc/rfc6749#section-4.1.1)
- [RFC 6749 — Section 4.1.2: Authorization Response](https://www.rfc-editor.org/rfc/rfc6749#section-4.1.2)
- [RFC 6749 — Section 10.12: Cross-Site Request Forgery](https://www.rfc-editor.org/rfc/rfc6749#section-10.12)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0 — Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest)
- [OpenID Connect Core 1.0 — Authentication Response Validation](https://openid.net/specs/openid-connect-core-1_0.html#AuthResponseValidation)
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
