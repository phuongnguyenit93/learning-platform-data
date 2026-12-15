# Verifier storage in the client

In the **OAuth 2.0 Authorization Code + PKCE** (*Proof Key for Code Exchange*) flow, the client generates a random secret value called **`code_verifier`**, computes `code_challenge`, and sends the **challenge** in the authorization request. After the user finishes signing in/consenting at the Authorization Server (AS), the client receives an **authorization code** via redirect and must send the **exact original verifier** to the token endpoint to exchange the code for tokens.

Challenge: between those two steps, the application may **navigate away, reload, open multiple tabs, lose its session, or have its process killed by the OS**. If the verifier disappears, the code cannot be exchanged. If the verifier is stored in URLs/logs or the wrong store, an attacker can grab it alongside the authorization code. Therefore, **“Verifier storage in the client”** is a problem of **secrecy, lifetime, and transaction correlation**, not merely picking a storage API.

This lesson belongs to the **PKCE** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, connecting OAuth 2.0/OIDC with trust models, JWT/opaque tokens, access/refresh tokens, claims, scope, audience, storage, revocation, and preventing theft/replay.

**Principle:** retain `code_verifier` **only as long as necessary, strictly for one authorization transaction, bound to the right `state`/issuer/client/redirect**, never put it in authorization URLs, and never log it. Once the callback completes, fails, or expires, **delete the transaction**.

## 1. Why must the client retain the verifier until callback?

PKCE per [RFC 7636](https://www.rfc-editor.org/rfc/rfc7636) protects code exchange when an attacker obtains only an intercepted authorization code. The client sends a **public challenge** at the start and the **secret verifier** when exchanging the code.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Client transaction store
    participant B as Browser
    participant AS as Authorization Server

    C->>C: Create verifier V, state S, challenge C=S256(V)
    C->>S: Store V bound to state S and issuer/context
    C->>B: Open authorization URL with C and S
    B->>AS: GET /authorize
    AS->>AS: User authentication / consent
    AS->>AS: Bind challenge C to code K
    AS-->>B: Redirect code=K and state=S
    B-->>C: Callback
    C->>S: Lookup exact S, consume transaction
    S-->>C: V and stored metadata
    C->>C: Verify state and issuer/context
    C->>AS: POST /token with K and V
    AS->>AS: Verify code, client, redirect, S256(V), grant
    AS-->>C: Token response or invalid_grant
    C->>C: Clean up verifier and transaction
~~~

With PKCE S256:

~~~text
code_challenge = BASE64URL-ENCODE(
    SHA256(ASCII(code_verifier))
)
code_challenge_method = S256
~~~

Per RFC 7636, `code_verifier` has **43–128 characters** from the unreserved set `A-Z a-z 0-9 - . _ ~`, generated with sufficient entropy. Common approach: generate **32 CSPRNG bytes**, Base64url-encode without padding into **43 characters**.

**The original verifier must be kept**; you cannot store only `code_challenge` and send the challenge as the verifier. The AS computes S256 over the value presented by the client and compares it against the challenge bound to the code.

## 2. What kind of secret is the verifier?

| Value | Purpose | Where is it sent? | Risk if exposed |
|---|---|---|---|
| **`code_verifier`** | Proof of a single transaction | Token request `/token` only | Abusable if attacker also holds code and clears other bindings |
| **`code_challenge`** | One-way commitment from verifier | `/authorize` via browser | Alone insufficient to recover a high-entropy verifier |
| **`state`** | Correlates callback with authorization transaction, prevents CSRF | `/authorize` and callback | Not a bearer token; still prevent leakage/forging per threat model |
| **Authorization code** | Temporary, single-use grant | Callback then token endpoint | Exchangeable if PKCE/client binding is weak |
| **Access token** | Calls APIs with right audience/scope | Resource Server | Copied bearer token can be replayed |
| **Refresh token** | Obtains new tokens per grant | AS token endpoint | Can prolong access |
| **ID token (OIDC)** | Authentication event for client | OIDC client | Claims exposure or misuse |

**The verifier is not a client secret or long-term password**. Exposing the verifier alone does not grant API access; an attacker still needs the matching code and, for confidential clients, must pass client authentication. Still, that never justifies putting the verifier into logs or the front channel.

**PKCE does not encrypt codes, nor replace user authentication, client authentication, or access token checks at APIs.** It is a proof-of-possession binding for the **authorization code exchange** step.

## 3. Two competing requirements: secrecy and transaction continuity

Verifier storage must achieve both:

1. **Confidentiality:** never exposed to parties that do not need it; never sent in URLs, redirects, analytics, third-party scripts, logs, or business APIs.
2. **Continuity:** the client can still retrieve the exact verifier when the browser returns, even if the JavaScript document reloads, the app switches via the system browser, or the process restarts.

The same solution does not fit every environment:

- **Backend/BFF:** can keep the verifier **server-side**; the browser carries only a session cookie and `state`.
- **SPA:** full-page redirects destroy JS memory; an OAuth SDK may need `sessionStorage` or a short-lived transaction mechanism.
- **Mobile:** the OS may kill the app while the system browser handles login; memory alone is sometimes insufficient, requiring protected temporary storage.
- **Desktop:** external browsers/loopback callbacks and app restarts face issues similar to mobile.

**Memory-only** minimizes persistence at rest yet disappears across process/tab boundaries. **Long-term persistence** widens the leak surface and invites stale transactions. Good design keeps **little and briefly**, without forcing the client to drop PKCE just "so login succeeds".

## 4. Verifier storage threat model

| Context | Potential flaw | Countermeasure |
|---|---|---|
| XSS in SPA | Same-origin JS reads `sessionStorage`/`localStorage` | Mitigate XSS, CSP, minimize third-party JS, consider BFF |
| Verifier in localStorage | Persists across restarts and tabs | Prefer short-lived transaction storage, cleanup |
| Concurrent logins | Global `currentVerifier` overwritten by another flow | Store records keyed by state/transaction |
| Forged callback or wrong issuer | Using verifier for code/AS outside transaction | Bind state, browser session, issuer, redirect, and client |
| Mobile process death | Callback arrives after RAM is cleared | Protected temporary persistence if needed, TTL, state-based recovery |
| Device backup/restore | Old record restored onto different device/context | Backup exclusion, device-only protection, reject stale flows |
| Crash/error reporting | Serialized transaction written to logs | Redaction/field allowlisting, never print verifier |
| Both code and verifier stolen | PKCE alone cannot stop exchange via proof | Code TTL/one-time, client auth if applicable, investigation |
| Tab/account mix-up | User A's token attached to B's session | Transaction ownership, account/session binding |
| Spoofed token endpoint | Verifier sent to attacker | Use only trusted configured issuer endpoints |

**Explicit limitation:** if an attacker already controls the client process or origin JavaScript, they can read the verifier when the client needs to use it, regardless of at-rest storage encryption. Secure storage closes many leak paths, **yet cannot guarantee absolute safety under runtime compromise**.

## 5. Every authorization request needs its own record

A typical transaction holds the following details (internal **illustrative JSON**, **never log the full record**):

~~~json
{
  "transaction_id": "tx-pseudo-72",
  "state": "<RANDOM_STATE>",
  "code_verifier": "<EPHEMERAL_SECRET_DO_NOT_LOG>",
  "client_id": "orders-web",
  "expected_issuer": "https://auth.example.test",
  "redirect_uri": "https://app.example.test/auth/callback",
  "created_at": "2026-11-23T10:00:00Z",
  "expires_at": "2026-11-23T10:05:00Z",
  "used": false
}
~~~

The record should preserve:

- Strong random `state`, serving as lookup key and bound to the initiating client/browser session.
- `code_verifier` generated **fresh per flow**, never shared with state.
- Issuer/redirect URI/client ID and token endpoint referencing **trusted configuration**, never taken from callback query params.
- `created_at`/`expires_at` for **client-side transaction TTL**.
- Consumed/used flag, sufficient to block duplicate callback processing.
- OIDC `nonce` if used by the client and ID token checks are required by profile.

**Transaction TTL is not authorization code TTL.** The client creates the verifier before user login, whereas the AS issues the code only after authorization completes. Code TTL starts **when the AS issues the code**, not when the client created the verifier.

## 6. State key, session binding, and issuer binding

With two parallel flows:

~~~text
Flow A:
    state = S_A
    verifier = V_A
    expectedIssuer = AS_1

Flow B:
    state = S_B
    verifier = V_B
    expectedIssuer = AS_1

Callback code=K_A&state=S_A
    -> retrieve V_A only
    -> send only to AS_1 token endpoint

Callback code=K_B&state=S_B
    -> retrieve V_B only
    -> send only to AS_1 token endpoint
~~~

A single app-global `pkceVerifier` variable gets overwritten; callback A ends up using V_B and receiving `invalid_grant`. Beyond availability bugs, loose correlation creates confusion surfaces when multiple issuers/clients exist.

**State alone is insufficient authorization to retrieve a verifier from a global server store.** For a BFF, the callback needs the right **browser session** and a state record belonging to that session. For an SPA, the transaction store/SDK must scope strictly to origin, context/tab, or popup.

### With multiple Authorization Servers

The client must store the **expected issuer** and use the token endpoint from trusted registration/metadata. On callback, match state and issuer (`iss` RFC 9207 when supported); if the configured profile requires `iss`, reject if missing too.

Never accept a `token_endpoint` injected into the callback URL by an attacker and send the verifier there. **AS mix-up defense is a complementary protection layer, not a feature of storage encryption.**

## 7. Lifecycle: storing, retrieving, and deleting the verifier

~~~mermaid
stateDiagram-v2
    [*] --> CREATED: Generate state + verifier + challenge
    CREATED --> STORED: Save record by state
    STORED --> AUTHORIZING: Open authorization URL
    AUTHORIZING --> RETURNED: Callback code + state
    AUTHORIZING --> EXPIRED: User abandons/transaction TTL
    RETURNED --> CONSUMED: Verify context, atomic takeOnce
    RETURNED --> REJECTED: State/issuer invalid
    CONSUMED --> EXCHANGED: POST token endpoint succeeds
    CONSUMED --> FAILED: POST token endpoint fails
    EXCHANGED --> CLEANED: Wipe verifier
    FAILED --> CLEANED: Wipe or apply safe policy
    REJECTED --> CLEANED: Do not leak verifier
    EXPIRED --> CLEANED: Delete stale record
    CLEANED --> [*]
~~~

**Store before navigating.** If the app calls `location.assign()` before saving the verifier, the page may leave the origin before the write finishes.

**Delete upon completion, failure, or expiration.** When a `/token` response is lost, the AS may have already consumed the code, so never treat a remaining verifier in storage as permission to retry the same code endlessly. Recovery typically means starting a **new authorization flow**.

**Single-retrieval** (atomic get-and-delete) is ideal when callbacks may duplicate or arrive concurrently. Multi-node BFFs need consistent storage; an in-JVM mutex is not enough.

## 8. Storage selection table by client architecture

| Architecture | Suitable storage | Survives redirect/process death? | Remaining risks |
|---|---|---|---|
| **BFF/confidential web backend** | Server-side session/transaction store | Yes if backend store is stable | Session fixation, stale sessions, server logs/backups |
| **SPA full-page redirect** | Short-lived SDK transaction store; `sessionStorage` possible | Same tab/origin, normally across navigation/reload | XSS/third-party JS can read it |
| **SPA popup** | Parent-window memory + protected message protocol | Parent must remain alive | Wrong `postMessage` targetOrigin/source, popup lifecycle |
| **iOS native** | Memory; temporary Keychain item when needed across process restart | Keychain can outlive process | Entitlements, access classes, reinstall/restore |
| **Android native** | Memory; Keystore-backed encrypted app-private record | Ciphertext survives process restart | Key invalidation, backup mismatch |
| **Desktop** | Memory; OS credential storage when needed | Depends on app lifecycle | Plaintext config files, crash dumps |
| **BFF browser cookie** | **Opaque session ID only**; verifier stays on server | Cookie correlates browser session | CSRF, session fixation, session theft |

There is **no "always use Keychain" or "always use sessionStorage"** rule for all apps. Balance navigation survival needs, resistance to XSS/malware, deadlines, backups, and user experience.

## 9. BFF: keeping the verifier server-side, browser holds only session

A BFF cleanly separates secrets from browser JavaScript. The backend generates verifier and state; only challenge/state pass through the browser. Token exchange goes directly from backend to AS, with client authentication for confidential clients.

~~~mermaid
flowchart LR
    B["Browser: session cookie"]
    C["BFF login/callback controller"]
    S[("Server-side transaction store")]
    AS["Authorization Server"]
    API["Orders Resource Server"]

    B -->|"GET /login"| C
    C -->|"Store state → verifier + expiry + issuer"| S
    C -->|"Authorization URL challenge + state"| B
    B -->|"GET /authorize"| AS
    AS -->|"Redirect code + state"| B
    B -->|"GET /callback + session cookie"| C
    C -->|"Atomic take session + state"| S
    C -->|"POST /token + verifier + client auth"| AS
    AS -->|"Tokens if grant valid"| C
    C -->|"Call API with access token"| API
    C -->|"Secure session cookie"| B
~~~

### Session store guarantees

1. Records are logically keyed by **browser session reference + state**, avoiding user/tab/tenant mix-ups.
2. `code_verifier`, issuer, redirect URI, and TTL stay server-side, never written to client-side cookies or HTML.
3. `takeOnce` enforces atomicity/transactions across backend instances.
4. Session cookies use unpredictable values with `Secure`/`HttpOnly`/`SameSite` and suitable lifetimes.
5. For top-level **GET** authorization callbacks, `SameSite=Lax` generally works; if using cross-site `form_post`, review cookie policy and CSRF rather than disabling security arbitrarily.
6. The BFF still needs session fixation defense, logout/cancel handling, and no raw transaction logging.

**An HttpOnly cookie is not a place for an SPA to read a verifier.** With a BFF, the cookie merely lets the backend look up the **server-side** record.

## 10. Java 17: state- and session-bound transaction store model

The Java 17 snippet below illustrates generating verifier/challenge and binding the verifier to session, state, issuer, and deadline. `Store` is merely an **interface**, not a production database/Redis implementation.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.Objects;

public final class PkceTransactionService {
    private static final SecureRandom RNG = new SecureRandom();
    private static final Base64.Encoder BASE64URL =
            Base64.getUrlEncoder().withoutPadding();

    // This is the client-side TTL, not the authorization code TTL.
    private static final Duration TRANSACTION_TTL =
            Duration.ofMinutes(5);

    public record PendingTransaction(
            String codeVerifier,
            String expectedIssuer,
            String clientId,
            String redirectUri,
            Instant expiresAt
    ) {}

    public record Start(String state, String codeChallenge) {}

    public interface Store {
        void save(String sessionRef, String state,
                  PendingTransaction pending);

        // Must retrieve and delete atomically in the server-side store.
        PendingTransaction takeOnce(String sessionRef, String state);
    }

    private static String randomValue() {
        byte[] bytes = new byte[32];
        RNG.nextBytes(bytes);
        return BASE64URL.encodeToString(bytes);
    }

    private static String challenge(String verifier) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(verifier.getBytes(
                            StandardCharsets.US_ASCII));
            return BASE64URL.encodeToString(digest);
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    public static Start begin(
            String sessionRef, Store store, Clock clock
    ) {
        Objects.requireNonNull(sessionRef);
        String state = randomValue();
        String verifier = randomValue();
        PendingTransaction tx = new PendingTransaction(
                verifier,
                "https://auth.example.test",
                "orders-bff",
                "https://app.example.test/auth/callback",
                clock.instant().plus(TRANSACTION_TTL)
        );
        store.save(sessionRef, state, tx); // before redirect
        return new Start(state, challenge(verifier));
    }

    public static PendingTransaction finish(
            String sessionRef, String returnedState,
            Store store, Clock clock
    ) {
        PendingTransaction tx =
                store.takeOnce(sessionRef, returnedState);
        if (tx == null
                || !clock.instant().isBefore(tx.expiresAt())) {
            throw new SecurityException(
                    "Unknown or expired OAuth transaction"
            );
        }

        return tx;
        // Caller must verify issuer/redirect/client context,
        // exchange code at the right AS token endpoint,
        // and authenticate confidential client per registration.
    }

    private PkceTransactionService() {}
}
~~~

**Security limitations of the example:**

- `Store.save/takeOnce` needs a trustworthy implementation, TTL, bounded transaction count, and **atomic consumption across all nodes**.
- `sessionRef` comes from a protected server-side browser session, **never from a client-supplied query parameter**.
- `finish` only retrieves the record; **it does not yet validate the code, response issuer, token endpoint, server-side PKCE, or API permissions**. Those are handled by the OAuth client SDK and AS.
- `String` holds the verifier on the heap; zeroization is not guaranteed. Avoid debug serialization/logs/snapshots and keep lifetimes short.
- On missing/expired state, never invent a new verifier for the old code; start a fresh authorization transaction.

## 11. SPA: memory, sessionStorage, and localStorage

For a public SPA client, browser redirects typically unload the document, wiping JS variables. An OAuth SDK may store the verifier briefly in `sessionStorage` so the callback in the same tab can retrieve it.

| Location | Survives full redirect? | Who can read it? | Assessment |
|---|---|---|---|
| **JS memory** | Typically no if document is replaced | JS in that context | Good if parent window/popup stays alive |
| **`sessionStorage`** | Typically yes within same tab + origin | Same-origin/tab JS | Pragmatic for short transactions, **does not stop XSS** |
| **`localStorage`** | Yes across restarts/tabs | Same-origin JS | Discouraged: persists too long and cleanup is easily missed |
| **IndexedDB** | Persistent | Same-origin JS | No built-in XSS protection; usually unneeded for PKCE |
| **JS-readable cookie** | Depends on cookie policy | JS and matching-scope requests | Unsuitable for holding raw verifier |
| **HttpOnly cookie** | Can survive redirects | JS cannot read | Fits BFF sessions; unusable by pure SPA to read verifier |
| **URL query/fragment/state** | Can traverse browser | JS, history, telemetry, and some logs | **Never use to store verifier** |

**`sessionStorage` is a persistence mechanism across navigation, not an impenetrable secret vault.** Any same-origin script (including embedded third-party scripts) can read it. Browsers may restore sessionStorage after session restore, and an opener may influence initial storage of a new tab. Enforce TTL/callback context and test real browser behavior.

### Mitigating XSS

- Minimize third-party scripts on login/callback pages, apply suitable CSP, and sanitize/encode outputs against XSS.
- Do not run analytics before callback cleanup; never send raw URLs/verifiers to crash reporters.
- If the threat model cannot tolerate JS seeing refresh/access tokens, consider a BFF. PKCE does not make a client confidential.
- Never move the verifier to `localStorage` just because `sessionStorage` might be cleared; handle missing transactions as flow errors and restart safely.

## 12. JavaScript: storing verifier by state in sessionStorage

The JavaScript snippet below demonstrates a public SPA with Authorization Code + PKCE S256. It **focuses solely on transaction storage and callback**, not a complete OAuth SDK. The AS must support public clients and matching CORS on the token endpoint.

~~~javascript
const AUTH = Object.freeze({
    issuer: "https://auth.example.test",
    authorize: "https://auth.example.test/authorize",
    token: "https://auth.example.test/token",
    clientId: "orders-spa",
    redirectUri: "https://app.example.test/auth/callback",
    scope: "openid orders:read"
});

const TX_TTL_MS = 5 * 60 * 1000;
const txKey = (state) => "oauth.pkce.tx." + state;

function randomBase64url32() {
    const bytes = crypto.getRandomValues(new Uint8Array(32));
    const binary = Array.from(bytes, b => String.fromCharCode(b))
        .join("");
    return btoa(binary).replaceAll("+", "-")
        .replaceAll("/", "_").replace(/=+$/, "");
}

async function s256(verifier) {
    const digest = await crypto.subtle.digest(
        "SHA-256", new TextEncoder().encode(verifier)
    );
    const binary = Array.from(new Uint8Array(digest),
        b => String.fromCharCode(b)).join("");
    return btoa(binary).replaceAll("+", "-")
        .replaceAll("/", "_").replace(/=+$/, "");
}

async function beginAuthorization() {
    const state = randomBase64url32();
    const verifier = randomBase64url32();
    const challenge = await s256(verifier);

    sessionStorage.setItem(txKey(state), JSON.stringify({
        state,
        codeVerifier: verifier,
        issuer: AUTH.issuer,
        redirectUri: AUTH.redirectUri,
        expiresAt: Date.now() + TX_TTL_MS
    }));  // Store before leaving page; fail if storage is blocked.

    const url = new URL(AUTH.authorize);
    url.searchParams.set("response_type", "code");
    url.searchParams.set("client_id", AUTH.clientId);
    url.searchParams.set("redirect_uri", AUTH.redirectUri);
    url.searchParams.set("scope", AUTH.scope);
    url.searchParams.set("state", state);
    url.searchParams.set("code_challenge", challenge);
    url.searchParams.set("code_challenge_method", "S256");

    window.location.assign(url.toString());
}

async function finishAuthorization() {
    const callback = new URL(window.location.href);
    const state = callback.searchParams.get("state");
    const code = callback.searchParams.get("code");
    const error = callback.searchParams.get("error");
    const responseIssuer = callback.searchParams.get("iss");

    // Strip sensitive query params from current URL as early as possible.
    window.history.replaceState(null, "", "/auth/processing");

    if (!state || !/^[A-Za-z0-9_-]{43}$/.test(state)) {
        throw new Error("Invalid OAuth state");
    }

    const key = txKey(state);
    const raw = sessionStorage.getItem(key);
    sessionStorage.removeItem(key); // Consume once.
    if (!raw) {
        throw new Error("Missing OAuth transaction");
    }

    let tx;
    try {
        tx = JSON.parse(raw);
    } catch {
        throw new Error("Invalid OAuth transaction");
    }

    if (tx.state !== state
            || tx.issuer !== AUTH.issuer
            || tx.redirectUri !== AUTH.redirectUri
            || Date.now() >= tx.expiresAt) {
        throw new Error("Mismatched or expired OAuth transaction");
    }

    // If AS/profile requires RFC 9207 iss, also reject
    // when the iss field is missing, not just when values differ.
    if (responseIssuer !== null
            && responseIssuer !== tx.issuer) {
        throw new Error("Issuer mismatch");
    }

    if (error) {
        throw new Error("Authorization denied or failed");
    }
    if (!code) {
        throw new Error("Authorization code missing");
    }

    const body = new URLSearchParams({
        grant_type: "authorization_code",
        client_id: AUTH.clientId,
        redirect_uri: tx.redirectUri,
        code,
        code_verifier: tx.codeVerifier
    });

    const response = await fetch(AUTH.token, {
        method: "POST",
        headers: {
            "Content-Type": "application/x-www-form-urlencoded"
        },
        credentials: "omit",
        cache: "no-store",
        body
    });

    if (!response.ok) {
        // Never log token endpoint response or raw request body.
        throw new Error("Token exchange failed");
    }

    const tokens = await response.json();
    // SDK/auth state is responsible for verifying and storing tokens.
    // DO NOT put tokens in URL/sessionStorage/localStorage.
    return tokens;
}
~~~

### Limitations and necessary additions

1. `txKey` prevents concurrent transactions in the same tab from overwriting each other. Yet a callback landing in **another tab** cannot see sessionStorage; the SDK needs an appropriate mechanism or restart.
2. If sessionStorage is blocked, `setItem` may throw. **Never fall back to putting the verifier in the URL**.
3. `sessionStorage` is **JS-readable**, offering no defense against XSS/third-party scripts. That is an intentional trade-off for a public SPA.
4. `expiresAt` is the **client transaction** deadline, not the code expiry enforced by the AS.
5. If the AS mandates `iss` in the authorization response, verify its **presence** too; this snippet only compares when present.
6. After `removeItem`, if the AS consumed the code yet the response was lost, retrying the same code is unreliable. Do not keep the verifier forever for retries.
7. When using OIDC, the client must verify `id_token` for right issuer, audience, and nonce/profile; do not treat `return tokens` as sufficient for an authenticated session.
8. Use a maintained OAuth/OIDC SDK for CSRF, issuer mix-up, multi-tab, token lifecycle, SDK callback parsing, and network errors; this snippet only illustrates verifier storage.

## 13. Multi-tab, popups, and postMessage

### Parallel flows in the same tab

If a user clicks login twice, each flow must have its **own state/verifier**. The SDK may support multiple pending transactions or cancel older flows per policy; never use a global `pkce_verifier` key.

### Callback returning to a different tab

`sessionStorage` is partitioned by origin/top-level browsing context, so **never assume Tab B sees Tab A's data**. Some browsers copy initial storage from an opener; that is not a reliable protocol for sharing verifiers.

### Popup flow

While the parent window stays alive, the parent can hold the verifier in memory; the popup passes code+state back to the parent via `postMessage` with validation:

- Verify `event.origin` matches the callback's origin and `event.source` is the popup.
- Send with an explicit `targetOrigin`, never `"*"`.
- Parent matches `state`, then exchanges using the stored verifier.
- Never send the verifier to the popup or third-party origins unnecessarily.
- If the parent closes or the popup becomes unreachable, abort the flow safely.

Cross-Origin-Opener-Policy, popup blockers, and browser quirks can affect this design. **Use an SDK that handles these edge cases** unless the product intentionally implements cross-window interaction protocols.

## 14. Native mobile: OS can kill the app during browser login

Native apps should use an external/system browser per [RFC 8252](https://www.rfc-editor.org/rfc/rfc8252). The OS may kill the app while the user enters MFA in the browser; the callback via App Link/Universal Link/custom scheme then launches a fresh process.

### iOS/iPadOS

- When the process stays alive: keep the verifier in memory/authorization session object and delete after exchange.
- When needing to survive termination: store a **temporary Keychain item** with an appropriate access class, such as `kSecAttrAccessibleWhenUnlockedThisDeviceOnly` for foreground flows; bind state + issuer + expiry.
- Never store in `UserDefaults` or plaintext files.
- Keychain entries can persist across uninstall/reinstall in some cases; enforce cleanup via TTL, account/session binding, and first-run logic to avoid stale verifiers.
- If restoring onto another device leaves the item missing, **start a fresh login**, never reading the verifier from URLs.

### Android

- When process-death survival is unneeded: keep verifier in memory.
- When persistence is needed: encrypt the record using authenticated encryption with a key in **Android Keystore**, storing ciphertext in app-private storage; enforce TTL and backup exclusions.
- Never write raw verifiers to `SharedPreferences`/DataStore, deep link URIs, `Intent` extras, or `SavedStateHandle` as a default secret-storage strategy.
- If restoring ciphertext fails because the key is missing or invalidated, **never fall back to plaintext**; clear the transaction and restart login.
- Across multiple Activities/processes, the repository needs synchronized state lookup/consumption.

**Refresh tokens and PKCE verifiers have different lifecycles.** Refresh tokens may be stored long-term per grant policy; verifiers exist only across **one authorization code flow** and must never be backed up or migrated for days.

## 15. Kotlin: contract for protected ephemeral transaction storage

Kotlin example for mobile callbacks. The `ProtectedTransactionStore` interface must be backed by the platform's secure mechanism; **this snippet does not encrypt by itself**.

~~~kotlin
import java.time.Clock
import java.time.Instant

data class PendingPkce(
    val state: String,
    val verifier: String,
    val expectedIssuer: String,
    val clientId: String,
    val redirectUri: String,
    val expiresAt: Instant
)

interface ProtectedTransactionStore {
    suspend fun save(pending: PendingPkce)
    suspend fun takeOnce(state: String): PendingPkce?
    suspend fun deleteExpired(now: Instant)
}

sealed interface CallbackDecision {
    data class Continue(val transaction: PendingPkce) :
        CallbackDecision

    data object RestartAuthorization : CallbackDecision
}

suspend fun resolveCallback(
    stateFromRedirect: String?,
    issuerFromRedirect: String?,
    store: ProtectedTransactionStore,
    clock: Clock
): CallbackDecision {
    if (stateFromRedirect.isNullOrBlank()) {
        return CallbackDecision.RestartAuthorization
    }

    val pending = store.takeOnce(stateFromRedirect)
        ?: return CallbackDecision.RestartAuthorization

    if (clock.instant() >= pending.expiresAt) {
        return CallbackDecision.RestartAuthorization
    }

    // If AS mandates RFC 9207 iss, check missing case as well.
    if (issuerFromRedirect != null &&
        issuerFromRedirect != pending.expectedIssuer
    ) {
        return CallbackDecision.RestartAuthorization
    }

    return CallbackDecision.Continue(pending)
}
~~~

The party handling `Continue` must also:

1. Verify redirect URI/client/context and issuer per profile.
2. Exchange the code **at the issuer's registered token endpoint** with `pending.verifier` over HTTPS.
3. For OIDC, verify ID token/nonce after response; for APIs, use the access token with right audience/scope.
4. Never log codes, verifiers, or tokens; never let a second callback reuse the record.
5. If missing/expired, start a new flow with a new state/verifier.

**`takeOnce` must be atomic** if multiple callbacks/processes can race. This contract does not by itself handle network errors, storage rollbacks, refresh tokens, or AS single-use codes; those belong to separate layers.

## 16. Desktop native and loopback callbacks

Desktop apps may open an external browser and receive callbacks via loopback redirects or URI schemes per profile. If the app closes mid-flow, a memory-only verifier vanishes.

- If the product accepts restarting login: keep the verifier in memory and start a new transaction after a crash.
- If recovery is required: use short-lived OS credential stores/encrypted app-private state, never plaintext configs, command-line args, or URIs.
- The callback listener must verify **state + expected issuer + redirect** before using the verifier.
- Multiple app windows/instances need transaction owner identification.
- Never reuse the verifier after receiving access/refresh tokens to "quick-login" later.

**Never turn `code_verifier` into a long-lived login key**. PKCE is designed for **one code exchange round**, not as a session credential.

## 17. When to delete the verifier and how to handle errors?

| Scenario | Transaction action | Reason |
|---|---|---|
| Wrong callback state/issuer | Do not use verifier, deny/cleanup per policy | Block CSRF/mix-up |
| Callback returns `error` | Clean up related flow | No code to exchange |
| Code exchange succeeds | Delete verifier and record | No need to reuse |
| AS returns `invalid_grant` | Clean up; start new authorization flow if needed | Code already used/expired/PKCE wrong |
| Token request times out | Do not retry same code by default | AS may have already consumed code |
| User cancels login | Clean up if app detects; TTL cleans abandoned flows | Avoid stale records |
| Logout/account switch | Clean up pending flows tied to session/account | Prevent stale callback logging into wrong account |
| App restart | Restore only if TTL/context valid | Avoid stale verifiers |
| Backup/restore | If key/context invalid, restart login | Never downgrade storage |
| Duplicate callback | Only one handler retrieves record | Avoid submitting code twice |

**Do not delete too early:** deleting the record before loading the verifier into memory for token exchange causes valid flows to fail. **Do not delete too late:** completed callbacks should not keep verifiers sitting around for days.

### Client transaction TTL

RFC 7636 does not mandate a specific TTL for **client-side verifier storage**. The 5-minute example is an **illustrative policy**. Because user MFA/consent occurs **before the AS issues the code**, never confuse transaction TTL with code TTL.

Bound the number of pending records, purge expired entries at app startup, log safe reason codes, and start a fresh transaction if expired.

## 18. Anti-patterns to avoid

**Putting the verifier inside `state`, query, or fragment.** `state` travels over the front channel and can be logged; Base64 or obfuscation does not make the verifier secret. Avoid "temporarily encrypting" it in the URL unless backed by a rigorously audited architecture; generally avoid altogether.

**Sending the verifier to `/authorize`.** The authorization request should carry only the challenge; the raw verifier belongs at `/token`.

**Using the same verifier for all logins.** Violates transaction-scoped design, amplifies leak impact, and causes multi-tab confusion.

**Sharing verifiers across tabs via long-lived localStorage.** Data lives too long and can be read by same-origin scripts. Use SDK/popup structures or restart the flow.

**Storing the verifier alongside long-lived refresh tokens.** These two artifacts have different threat models and lifetimes. There is no reason to retain the verifier once a refresh token is issued.

**Using `code_challenge` as the verifier.** The AS will compute S256 incorrectly; the verifier cannot be recovered from the challenge.

**Skipping PKCE when the verifier is missing.** This is a dangerous downgrade. Flows must fail closed or start a fresh authorization.

**Confusing secure storage with API authorization.** After token issuance, the Resource Server still validates JWT signature/claims or opaque introspection, issuer, audience, scope, and object/tenant policies. A solid verifier never grants the user permission to read all data.

## 19. Logging, telemetry, and backups

Verifiers can leak outside storage via debug tooling or SDK telemetry. Never log:

- Raw `code_verifier`, authorization codes, access/refresh/ID tokens, client secrets, or raw token endpoint bodies.
- Full `state`/`nonce` or serialized pending transactions unnecessarily.
- Full callback URLs, JavaScript state dumps, network interceptor outputs, or production HARs with credentials.
- App crash data/analytics configured to auto-capture `sessionStorage` or sensitive request payloads.
- Mobile cloud backups containing pending transactions or key material.

Instead use an **audit allowlist**: pseudonymous transaction reference, verified issuer/client, PKCE method, outcome, latency, error category, and timestamp. Example JSON **without verifier**:

~~~json
{
  "event_type": "oauth.pkce.transaction.completed",
  "occurred_at": "2026-11-23T10:02:15Z",
  "client_id": "orders-web",
  "issuer": "https://auth.example.test",
  "transaction_ref": "tx-pseudo-72",
  "pkce_method": "S256",
  "storage_kind": "server_session",
  "outcome": "SUCCESS",
  "raw_verifier_logged": false
}
~~~

`raw_verifier_logged=false` is an **illustrative field**, not proof that all system logs are clean. Verify using synthetic canary verifiers across CDNs, proxies, APM, SDK analytics, mobile logs, and crash reporting.

**Backup/restore:** PKCE verifiers do not need cross-device synchronization. If lost after a restore, starting a fresh authorization flow makes far more sense than downgrading secrecy.

## 20. Case study: two-tab SPA and mobile process death

Suppose `orders-spa` and `orders-mobile` both use AS `https://auth.example.test` to request an access token with `orders:read` for Orders API.

### SPA case

| Time | Event | Single global key (wrong) | State-keyed transaction (right) |
|---|---|---|---|
| 10:00 | Tab A creates state SA/verifier VA | Writes `pkce.verifier=VA` | Stores record SA → VA |
| 10:01 | Tab B creates state SB/verifier VB | Overwrites key to VB | Stores separate record SB → VB |
| 10:02 | Callback A returns | Uses VB, `invalid_grant` | Uses VA from SA in right context |
| 10:03 | Callback B returns | Verifier mixed/deleted | Uses VB from SB |
| 10:04 | Callback A reloads | Retries consumed code | Record A consumed, no replay |

If two tabs have separate `sessionStorage`, they **do not automatically share** verifiers. The core principle remains **context ownership and state binding**, not merely key naming.

### Mobile case

| Time | Event | Memory only | Protected temporary storage |
|---|---|---|---|
| 10:00 | App creates SM/VM, opens browser | VM present | Saves record before browser |
| 10:01 | OS kills app | VM lost | Ciphertext record may survive |
| 10:02 | Callback starts new process | Cannot exchange | Retrieves right SM if TTL/context valid |
| 10:03 | AS issues tokens | Must restart flow | Deletes VM; stores tokens per separate policy |
| 10:04 | Device restore without encryption key | No record | Cannot decrypt, restarts login |

**Lesson:** secure temporary storage only helps **complete a single authorization transaction**. Never treat a verifier as a long-term login mechanism or attempt to renew expired codes.

## 21. Verifier storage test matrix

| Test | Input/action | Expected outcome |
|---|---|---|
| **T1 — Randomness** | Generate verifiers for 100 test flows | Distinct verifiers, 43–128 chars, CSPRNG |
| **T2 — S256 vector** | RFC 7636 test vector | Challenge matches Base64url(SHA256(ASCII(verifier))) |
| **T3 — Store before redirect** | Redirect immediately after verifier creation | Record exists before navigation |
| **T4 — No verifier in URL** | Inspect `/authorize`, callbacks | Only challenge present, no raw verifier |
| **T5 — BFF cookie** | Inspect browser cookies/session | No raw verifier client-side |
| **T6 — BFF cross-session** | State A on browser session B | Cannot retrieve verifier A |
| **T7 — SPA redirect** | Callback in same tab after full reload | Retrieves right transaction if unexpired |
| **T8 — SPA XSS test** | Check whether JS can read sessionStorage in staging | Document risk, never claim storage resists XSS |
| **T9 — Multi-tab** | Two concurrent flows | No overwriting or cross-using verifiers |
| **T10 — Popup origin** | Spoofed postMessage from unknown origin/source | Parent rejects |
| **T11 — Missing record** | Callback has state without record | Fail closed; never generate new verifier for old code |
| **T12 — Expired transaction** | Callback after client TTL | Rejected/cleaned up |
| **T13 — Duplicate callback** | Two callbacks with same state | At most one consume; code not exchanged twice |
| **T14 — Wrong issuer** | Response from different AS | Verifier not sent to unknown endpoint |
| **T15 — Wrong client/redirect** | Tampered callback metadata | Client/AS rejects |
| **T16 — PKCE mismatch** | Token request sends wrong verifier | AS rejects `invalid_grant` |
| **T17 — Android process death** | Kill app during system browser login | Safe recovery or restart |
| **T18 — iOS termination** | Callback opens new app process | Lookup right record or restart |
| **T19 — Backup without key** | Restore ciphertext onto new device | No plaintext fallback |
| **T20 — Token request timeout** | AS may have already consumed code | No infinite retries with old code |
| **T21 — Logout/account switch** | Switch user during pending flow | Never use previous user's verifier |
| **T22 — Log canary** | Synthetic verifier in staging | Never exposed in logs/APM/analytics |
| **T23 — Stale cleanup** | User abandons many flows | TTL and record count limits enforced |
| **T24 — Refresh grant** | Request access token via refresh token post-login | Never reuses old PKCE verifier |
| **T25 — API validation** | Access token has wrong audience/scope | API rejects despite successful PKCE |

**Never put real production verifiers/codes/tokens** into HARs, CI logs, screenshots, or security-test reports; use staging/synthetic canaries.

## 22. Implementation checklist

1. **Generate a fresh random verifier per flow** from CSPRNG, 43–128 unreserved chars, preferring S256.
2. **Send challenge in authorization request**, keeping original verifier solely to POST to the token endpoint.
3. **Never place verifier in URLs, state, nonce, logs, analytics, exceptions, global JS debug objects, or persistent configs**.
4. **Store transaction by state + browser/app context**, binding client, issuer, redirect, timestamp, and OIDC nonce if used.
5. **Distinguish client transaction TTL from AS code lifetime**; the code exists only post-issuance.
6. **BFF:** keep verifier server-side; cookies hold only opaque session IDs with appropriate Secure/HttpOnly/SameSite.
7. **SPA:** use short-lived SDK transaction stores, `sessionStorage` when needed across redirects; recognize XSS, origin/tab, and popup boundaries.
8. **Mobile/desktop:** prefer memory; when process-restart survival is needed, use OS-protected temporary storage with backup exclusions.
9. **Persist record before navigating** and consume once per state/session; multi-node/process setups require atomicity.
10. **Verify issuer/token endpoint/redirect context**; never trust callback-provided URLs to choose the AS.
11. **Never fall back on missing verifier**: never exchange an old code with a new verifier or downgrade to `plain`/no-PKCE.
12. **Clean up transactions promptly:** success, failure, cancel, logout, account switch, expired.
13. **Minimize secret lifetime in memory**, never copying to requests/logs outside the token endpoint.
14. **Handle code replay/lost responses** per policy, usually restarting the authorization flow; never retry endlessly.
15. **Protect issued tokens** via dedicated storage/TTL/rotation/revocation; APIs must still validate issuer, audience, scope, and object policies.
16. **Test negative paths**: XSS, cross-session/issuer/tab, duplicate callbacks, process death, restore, and logging leaks.

**Conclusion:** `code_verifier` needs to live **from the moment the client initiates PKCE until the authorization code is exchanged**, and no longer. Store it in the right place per architecture: **BFFs keep it server-side**, **SPAs use short-lived transaction storage while mitigating/accepting XSS exposure**, and **mobile/desktop apps use memory or protected temporary storage when process-restart survival is required**. Above all, **one verifier must bind strictly to one state/issuer/client/redirect**, be consumed for that exact transaction, and be deleted promptly.

### References

- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): verifier, S256, flow, and preventing code interception.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): PKCE, downgrade prevention, token security.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Authorization Code flow, state, and token endpoint.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): external browser and native redirects.
- [RFC 9207 — Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): issuer binding and preventing AS mix-up.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): OIDC ID token and nonce.
- [MDN — Window.sessionStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/sessionStorage): tab/origin and session storage lifecycle.
- [MDN — Web Crypto API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Crypto_API): CSPRNG and SHA-256.
- [Apple — Keychain Services](https://developer.apple.com/documentation/security/keychain-services): storing ephemeral secrets on iOS.
- [Android Developers — Keystore](https://developer.android.com/privacy-and-security/keystore): protecting data encryption keys.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth client controls.
- [OWASP HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): Web Storage limitations.
