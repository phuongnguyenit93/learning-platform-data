# Missing or mismatched verifier

## Learning objectives

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, we study trust models and token lifecycles: OAuth 2.0/OIDC, JWT and opaque tokens, access tokens and refresh tokens, issuance, validating issuer, audience, claims, scope, storage, revocation, and defense against token theft or replay. In the **PKCE** chapter, the **“Missing or mismatched verifier”** lesson focuses on a specific enforcement point of the **Authorization Code flow**: **the Authorization Server (AS) must reject exchanging an authorization code whenever `code_verifier` is missing or fails to match the `code_challenge` bound to that code**.

After this lesson, you will be able to:

- State the distinct roles of `code_verifier`, `code_challenge`, and `code_challenge_method` in PKCE (RFC 7636).
- Distinguish **missing verifier**, **malformed verifier**, **syntactically valid yet mismatched verifier**, and **invalid authorization code**.
- Map errors accurately: per RFC 7636 section 4.6, **missing `code_verifier` → `invalid_request`**, while **failed verifier verification → `invalid_grant`** at the token endpoint.
- Explain why the AS must compare against the challenge stored from the **initial authorization request**, never trusting a new challenge presented by the client at the token request.
- Diagnose implementation bugs across SPAs, mobile apps, and server-side clients/BFFs: lost session/tab state, mixed transactions, wrong base64url, wrong SHA-256, multiple encoding passes, and reprocessed callbacks.
- Design fail-closed handling, single-use codes, anti-downgrade rules, and ensure raw codes/verifiers/tokens never enter logs.
- Write Java examples generating compliant verifiers/challenges and simulating AS-side verification, alongside a success/failure test matrix.

> **Remember first:** **An authorization code alone is insufficient to obtain an access token when a transaction uses PKCE.** The client must supply the **exact secret verifier of the transaction that initiated authorization** to the **token endpoint**; the AS must verify it against the challenge bound to the code. **Missing or wrong verifiers must never trigger a fallback skipping PKCE.**

## 1. Context: PKCE protects stolen authorization codes

In the Authorization Code flow:

1. The client initiates a request to the AS/OP **authorization endpoint**. The user authenticates at the AS/IdP or via an SSO session, and the AS evaluates consent and permissions.
2. The AS redirects the browser back to the client with a short-lived **authorization code**.
3. The client sends the authorization code to the **token endpoint** to exchange for an access token (plus ID Token/refresh token if permitted by grant/profile).
4. The client presents the **access token** at a Resource Server matching its audience; the API validates the token and enforces authorization.

**Risk:** the authorization code traverses the **front channel** (browser redirect). If an attacker intercepts or steals the code before the legitimate client exchanges it, they can attempt to send the code to the token endpoint. **PKCE** adds proof that the party redeeming the code knows a random value bound **when initiating** the request.

| Value | Where generated/held? | Where sent? | Role |
| --- | --- | --- | --- |
| `code_verifier` | Randomly created by client, kept private per **single authorization transaction**. | Sent only to the **token endpoint** when exchanging code. | Proof the exchanger holds the initiation secret. |
| `code_challenge` | Derived from verifier by client. | Sent with the **authorization request** to the AS. | One-way commitment stored by AS bound to the code. |
| `code_challenge_method` | Chosen by client per support/registration; should be `S256`. | Authorization request. | Tells AS how to verify the challenge. |
| Authorization code | Issued by AS after successful authorization. | Returned to redirect URI; then sent by client to token endpoint. | Short-lived, one-time grant bound to client/redirect/challenge. |
| `state` | Created and stored by client per transaction. | Authorization request and response. | Binds callback to session/request, reducing CSRF and transaction mix-ups. |
| OIDC `nonce` | Created by client if required by OIDC profile/flow. | Authorization request; checked inside ID Token when applicable. | Binds authentication result; **does not replace PKCE**. |

**PKCE does not authenticate users or grant scopes.** It primarily protects **code exchange**. The AS must still validate grants, clients, redirect URIs, and consent/scope/resources; the Resource Server must still validate access token `iss`, `aud`, expiration, and data permissions.

## 2. Proper PKCE flow with `S256`

The client generates a high-entropy verifier, computes the challenge, and **never exposes the verifier in the authorization URL**.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant B as Browser
    participant AS as Authorization Server
    participant RS as Orders API
    C->>C: Random verifier V<br/>challenge = BASE64URL(SHA256(ASCII(V)))
    C->>C: Store V with state + issuer + redirect in transaction
    C-->>B: Redirect to AS authorization endpoint
    B->>AS: /authorize?response_type=code<br/>&code_challenge=H(V)&code_challenge_method=S256
    AS->>AS: Authenticate user/SSO, consent, and grant
    AS->>AS: Bind challenge, method, client, redirect to code K
    AS-->>B: Redirect callback?code=K&state=...
    B->>C: Callback code K + state
    C->>C: Match state, issuer, and transaction
    C->>AS: POST /token: code=K&code_verifier=V
    AS->>AS: Load challenge stored with K<br/>compute H(V), compare, check grant
    AS-->>C: AT (+ ID Token/RT if issued)
    C->>RS: Authorization: Bearer AT
    RS->>RS: Verify token + scope + object policy
```

**If `code_verifier` is absent or differs from V**, the flow must **halt at the token endpoint**, issuing no access token, ID Token, or refresh token for that exchange attempt.

### Authorization request example

Strings `<...>` are placeholders only:

```http
GET /authorize?response_type=code&client_id=sales-portal&redirect_uri=https%3A%2F%2Fportal.example.com%2Fcallback&scope=openid%20orders%3Aread&state=<state>&code_challenge=<S256-challenge>&code_challenge_method=S256 HTTP/1.1
Host: identity.example.com
```

Notice: `code_challenge` and `code_challenge_method=S256` are present, while **`code_verifier` is absent**. Later, the authorization code must be bound to this challenge via **AS-side** state, rather than relying solely on client assertions.

### Valid token request

For a confidential client, for example:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic <encoded-registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<one-time-code>&redirect_uri=https%3A%2F%2Fportal.example.com%2Fcallback&code_verifier=<original-verifier>
```

For a **public client** (SPA/native), do not put a shared `client_secret` in the bundle; the token request must still include `code_verifier` and client/redirect/issuer bindings per registration. For a confidential client, client authentication **complements**, rather than replaces, PKCE when the transaction is PKCE-protected.

## 3. Verifier and challenge: byte-accurate formatting matters

Per **RFC 7636**, `code_verifier` is an unpredictable string using `unreserved` characters:

```abnf
code-verifier = 43*128unreserved
unreserved    = ALPHA / DIGIT / "-" / "." / "_" / "~"
```

That means **43 to 128 characters** consisting of uppercase/lowercase ASCII letters, digits, and `-._~`. No spaces, `+`, `/`, or `=`. The AS must enforce length and syntax bounds prior to verification to reject abnormal inputs.

With the `S256` method:

```text
code_challenge = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
```

Base64url is used **without `=` padding** as specified in the RFC. For a 32-byte SHA-256 digest, the unpadded base64url string is **43 characters** long. Here the hash is SHA-256 over the **entire verifier string byte-for-byte in ASCII**, not a hash of the authorization code, `state`, or `client_id`.

### Standard example from RFC 7636, Appendix B

```text
code_verifier =
dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk

code_challenge_method = S256

code_challenge =
E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
```

This is a **public test vector**; **never use this example verifier to protect real login sessions**. In production, generate a fresh verifier using a **cryptographic random number generator** for every transaction.

### Java: generating verifier and challenge

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;

public final class PkceS256 {
    private static final SecureRandom RANDOM = new SecureRandom();

    public static String newVerifier() {
        byte[] random = new byte[32]; // 256-bit entropy
        RANDOM.nextBytes(random);
        // 32 bytes -> 43 base64url chars, within unreserved [43,128].
        return Base64.getUrlEncoder().withoutPadding().encodeToString(random);
    }

    public static String challengeOf(String verifier) {
        if (verifier == null ||
            !verifier.matches("[A-Za-z0-9._~-]{43,128}")) {
            throw new IllegalArgumentException("Invalid PKCE verifier syntax");
        }
        try {
            byte[] hash = MessageDigest.getInstance("SHA-256")
                .digest(verifier.getBytes(StandardCharsets.US_ASCII));
            return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(hash);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }
}
```

This Java snippet demonstrates computing `S256` and can serve as a unit-test baseline, yet **it is not a complete OAuth client**: applications must also protect the verifier per transaction, `state`, issuer, redirect URI, callback, and token response. A trusted OAuth/OIDC library should drive the production flow.

### Why does rolling custom SHA-256 easily cause mismatches?

| Wrong calculation | Consequence |
| --- | --- |
| Taking **hex** SHA-256 and base64url-encoding the hex string. | Challenge differs from base64url directly over the 32-byte digest. |
| Using standard Base64 with `+`, `/`, `=` instead of unpadded Base64url. | Mismatch or invalid format. |
| Hashing `state`, `authorization_code`, or `client_id` instead of verifier. | Cannot prove the code was bound to the right verifier. |
| Changing case, calling `trim()`, adding newlines, or re-encoding verifier. | Digest changes; AS rejects. |
| Appending non-standard `=` padding to verifier/challenge. | Breaks format/matching. |
| Using weak RNG, current time, predictable UUIDs, or static verifiers. | Weakens code-interception protection. |
| Sharing one verifier across logins or users. | Breaks transaction isolation and widens blast radius if leaked. |

Because the verifier contains only unreserved ASCII, `US_ASCII` for hashing is explicit and avoids unintended Unicode conversions. HTTP `application/x-www-form-urlencoded` body transmission must still form-encode parameters properly; **never double-encode the verifier**.

## 4. When the verifier is missing or wrong, what must the AS return?

A core focus of this lesson is **not collapsing all PKCE errors into a single bucket**:

| Case at token endpoint | Interpretation | Response per RFC 7636 section 4.6 |
| --- | --- | --- |
| Authorization code has PKCE binding yet request **lacks `code_verifier`**. | Missing parameter required to verify transaction. | `invalid_request`. |
| Request includes `code_verifier` yet **value fails to produce the stored challenge**. | Invalid PKCE proof for authorization code. | `invalid_grant`. |
| Verifier has empty value or **invalid syntax/length**. | Input fails PKCE format. | Reject, typically `invalid_request` at request validation layer; exact code per parser/profile contract. |
| Expired, reused, or wrong-client/redirect code. | Authorization grant/code invalid independently of PKCE. | `invalid_grant` per OAuth 2.0. |
| Invalid confidential client authentication. | Failed to authenticate client. | `invalid_client` per OAuth. |
| AS lacks required challenge state or verification store errors out. | Insufficient evidence to complete exchange. | **Fail closed**; error per actual state, never skip PKCE verification. |

### 4.1. Missing `code_verifier`: `invalid_request`

**Invalid** request:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<code>&client_id=sales-spa&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
```

If the code was issued by the AS with a PKCE challenge, **RFC 7636 section 4.6 requires returning `invalid_request` when `code_verifier` is absent**. Illustrative response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_request"}
```

Never assume a confidential client sending the right secret can omit the verifier. **Client authentication and PKCE protect two distinct conditions**.

### 4.2. Mismatched verifier: `invalid_grant`

Request contains `code_verifier`, yet it is **another transaction's verifier** or a string not matching the challenge stored with the code by the AS:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<code>&client_id=sales-spa&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&code_verifier=<wrong-verifier>
```

Per RFC 7636 section 4.6, the AS **MUST return `invalid_grant`** when verifier verification fails:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_grant"}
```

**Never return the right challenge, expected verifier, or details of which bytes differed** in the response. The client only needs to know the code exchange failed; operators can investigate using request/correlation IDs.

### 4.3. Syntax error vs. proof mismatch

For example:

```text
code_verifier=abc             # too short, violates 43-128 chars
code_verifier=hello+world...  # '+' is not in unreserved set
code_verifier=<valid-but-wrong-43-char-value>
```

The first cases are **malformed inputs**; the last may be syntactically valid yet for the wrong transaction. The AS must reject both and **issue no tokens**. Separating `invalid_request` (invalid syntax) from `invalid_grant` (mismatch) should align with parser/profile conventions; **never return details helping an attacker guess the verifier**.

### 4.4. Wrong `state` is not a `code_verifier` error

If a callback reaches the client with a wrong `state` or no pending authorization transaction, **the client must reject before sending any token request**. Never "try exchanging the code first and check state afterward". PKCE does not replace all login CSRF, session binding, or multi-issuer protections.

### 4.5. Never automatically retry another verifier

`invalid_grant` signals **no valid grant proof** in the current request. The client must never cycle through a list of old verifiers, drop PKCE, switch to `plain`, or spam token requests with the same code hoping to hit a match. If the client truly lost the verifier, the safe recovery is **discarding the broken transaction and starting a fresh authorization flow** with a new verifier/state, rather than collecting user passwords on the frontend as a fallback.

## 5. Common client-side root causes

`missing/mismatched verifier` errors often stem from legitimate bugs rather than attacks:

| Symptom | Likely root cause | Safe verification method |
| --- | --- | --- |
| Authorization request had challenge, token request lacked verifier. | Client didn't persist verifier, lost state on redirect/reload, token SDK dropped field, BFF changed session. | Check **presence/absence** of verifier in token request with safe transaction ID; never log values. |
| Callback from Tab A used Tab B's verifier. | Single global `currentVerifier` variable or overwritten storage key. | Audit state→transaction mapping and multi-tab/parallel handling. |
| Mismatch even though client "used the same string". | Wrong hash (hex vs bytes), standard vs URL-safe base64, padding, newline, or double-encoding. | Unit-test RFC 7636 Appendix B, comparing **non-sensitive outputs** in test env. |
| Mismatch only after reload or browser back. | Verifier held only in lost memory, transaction deleted early, or callback reprocessed. | Audit transaction lifecycle and reload/callback replay behavior. |
| Mismatch across multiple backend instances. | State/verifier kept locally on one node while callback hit another; unshared session store. | Verify session affinity/store, transaction ID, TTL, and consistency. |
| Mismatch after login via another SSO IdP. | Client started transaction A yet callback hit transaction B; missing state/issuer binding. | Verify exact state, expected issuer, and per-transaction redirect URI. |
| Token request occasionally sent twice. | Auto-retry, double-firing callback effect, network dropped response. | Check code consumption, retry/idempotency policy, and correlation ID. |
| AS previously allowed non-PKCE exchanges yet newer version rejects. | Legacy config or downgrade bug patched while client wasn't updated. | Enable PKCE on client; do not weaken server checks to avoid UX disruption. |
| Client sent new `code_challenge` in token request instead of verifier. | Confused parameters across the two steps. | Audit authorization request and token request **separately**. |
| `code_challenge_method` differs from stored method. | Client/AS disagreed on method, falling back to `plain`. | Check method allowlist; production should enforce `S256` with no fallback. |

**Debugging workflow:** use a test user, request ID, protected `state`/transaction reference, error category code, and boolean flags `verifier_present`, `syntax_valid`, `method=S256`. **Never** ask users to send raw verifiers or authorization codes over chat/email for debugging.

## 6. AS must persist and bind the PKCE proof

PKCE works only when the AS **remembers the challenge presented in the authorization request** and links it to the specific authorization code.

An illustrative server-side record:

```json
{
  "authorization_code_ref": "code-hmac-ref-73ac",
  "client_id": "sales-portal",
  "redirect_uri": "https://portal.example.com/callback",
  "issuer": "https://identity.example.com",
  "challenge_method": "S256",
  "code_challenge": "stored-challenge-from-authorize",
  "grant_ref": "grant-2b9d",
  "authorized_scopes": ["orders:read"],
  "authorized_resources": ["api://orders"],
  "status": "ACTIVE",
  "expires_at": "2027-01-15T10:05:00Z"
}
```

This is an **illustrative schema**, not an RFC-mandated format. Actual storage may use sessions, databases, structured codes, and anti-replay state. `authorization_code_ref` can be a protected HMAC/opaque reference; avoid storing raw codes or raw verifiers in audit logs. **The challenge is not a secret replacing the verifier**, yet it remains transaction metadata requiring integrity and proper access control.

### Invariants at the token endpoint

- **The code record is the source of truth** for client, redirect URI, challenge method, and challenge. Never read a new challenge from the token request to verify against.
- The token request must contain `code_verifier` whenever the transaction required PKCE; if policy mandates PKCE, **never issue a code without a challenge in the first place**.
- The AS verifies code validity, unused status, matching client, redirect URI, and PKCE before minting tokens.
- The code is **consumed exactly once**; parallel requests must never exchange the same code successfully.
- If the code state database/introspection is unavailable, never accept a code merely because the client sent a syntactically valid string.
- Every post-exchange access token remains bounded by issuer, audience, scope/grant, subject/client, expiration, and AS policy; passing PKCE **never widens permissions**.

```mermaid
flowchart TD
    A["Token endpoint<br/>code + code_verifier"] --> B{"Code exists,<br/>unexpired, unused?"}
    B -- No --> E1["invalid_grant"]
    B -- Yes --> C{"Client/redirect<br/>match code record?"}
    C -- No --> E1
    C -- Yes --> D{"PKCE required,<br/>verifier present?"}
    D -- No --> E2["invalid_request"]
    D -- Yes --> F{"Verifier syntax<br/>valid?"}
    F -- No --> E2
    F -- Yes --> G{"S256(verifier)<br/>matches stored challenge?"}
    G -- No --> E1
    G -- Yes --> H{"Client auth if needed,<br/>grant/policy valid?"}
    H -- No --> E3["Appropriate OAuth error"]
    H -- Yes --> I["Consume code atomically<br/>issue tokens for right resource"]
```

**Diagram note:** For simplicity, the `verifier_present` branch depicts a **PKCE-protected** code. Any legacy non-PKCE grants on an AS must be governed by isolated policy; **never treat a missing challenge as a default reason to skip verification**. Exact check ordering and syntax error codes depend on profile, yet **every failure branch must mint zero tokens**.

## 7. Java pseudocode: rejecting missing/wrong verifiers

This example models **AS token exchange handling**. Do not copy it verbatim to write a production OAuth server; use a vetted AS/framework.

```java
TokenResponse exchangeCode(TokenRequest req, AuthenticatedClient client) {
    // AuthenticatedClient is built per AS rules for public/confidential clients.
    return transaction.execute(() -> {
        CodeRecord code = codes.findForUpdate(req.authorizationCode())
            .orElseThrow(InvalidGrantException::new);

        requireActiveAndNotExpired(code);
        requireClientAndRedirectMatch(code, client, req.redirectUri());

        if (code.pkceRequired()) {
            String verifier = req.codeVerifier();
            if (verifier == null || verifier.isEmpty()) {
                throw new InvalidRequestException(); // RFC 7636: missing
            }
            if (!verifier.matches("[A-Za-z0-9._~-]{43,128}")) {
                throw new InvalidRequestException(); // malformed input
            }
            if (!"S256".equals(code.challengeMethod())) {
                throw new InvalidGrantException(); // invalid policy/method
            }

            String actual = PkceS256.challengeOf(verifier);
            if (!constantTimeEqualAscii(actual, code.storedChallenge())) {
                throw new InvalidGrantException(); // RFC 7636: mismatch
            }
        } else if (policy.requiresPkce(client, code.grantType())) {
            // Do not downgrade when code lacks challenge due to bug/misconfig.
            throw new InvalidGrantException();
        }

        requireGrantAndClientPolicyStillValid(code, client);
        codes.markConsumed(code.id()); // transaction + unique/lock/CAS
        TokenResponse response = issuer.issueOnlyAuthorizedTokens(
            code.subject(), client, code.scopes(), code.resources());
        audit.outboxCodeExchanged(code.safeReference(), client.id());
        return response;
    });
}

boolean constantTimeEqualAscii(String a, String b) {
    byte[] x = a.getBytes(java.nio.charset.StandardCharsets.US_ASCII);
    byte[] y = b.getBytes(java.nio.charset.StandardCharsets.US_ASCII);
    return java.security.MessageDigest.isEqual(x, y);
}
```

**Critical production requirements:**

1. Enforce **durable transactions/locking/CAS across multiple AS nodes**, not just single-instance `synchronized`.
2. Never send a token response before the consumed-state update/code issuance commits cleanly.
3. Throwing inside a transaction may roll back changes; when auditing failures or locking codes after repeated wrong guesses, persist events/decisions via a commit-safe mechanism rather than relying on pre-exception side effects.
4. When the AS hits database, clock, or signing-key failures, **fail closed** and return safe operational errors; never drop PKCE to keep the system "running".
5. Compare challenges using a safe library and bound inputs; **never include the expected challenge or verifier in exceptions/public responses**.
6. This sample illustrates `S256`; if legacy `plain` compatibility is needed under old RFC rules, enforce an **explicit policy and never silently downgrade from S256 to plain**.

## 8. Do not confuse verifier errors with other failure layers

Before blaming every `invalid_grant` on PKCE, separate the evidence:

| Layer | Typical failure | Primary fix location |
| --- | --- | --- |
| **Authorization request** | Missing mandatory challenge, unsupported `code_challenge_method`, wrong redirect URI. | Client request builder and AS validation at authorization endpoint. |
| **Authorization response/callback** | Mismatched `state`, no pending transaction, unexpected issuer. | Client callback/session, OAuth transaction state. |
| **Code exchange** | Missing verifier → `invalid_request`; mismatch → `invalid_grant`. | Client verifier storage, AS stored challenge check. |
| **Code lifecycle** | Expired/consumed code or wrong client. | AS code store, redirect/client binding, client avoiding bad retries. |
| **Client authentication** | Invalid secret, `private_key_jwt`, or mTLS. | Confidential client/AS registration, `invalid_client` error. |
| **Token profile/RS validation** | JWT wrong issuer, audience, expiry, token type, missing scope. | AS issuance policy and Resource Server validator. |
| **Object authorization** | User holds valid token yet lacks rights on another tenant's order. | Resource Server business policy, not PKCE. |
| **Refresh token exchange** | Revoked/reused/expired refresh token. | AS refresh grant, rotation/family; `code_verifier` is not a general refresh grant requirement. |

A login can **PASS PKCE** yet still see the API return `401` for wrong audience or `403` for missing scope/permissions. Conversely, a validly signed JWT from an earlier session **does not prove** a new authorization code passed PKCE.

## 9. Managing verifiers per transaction: multi-tab, reload, and callbacks

A common client bug is creating a valid verifier yet **failing to retain that exact value** by the time the authorization code returns. Treat every login attempt as an **isolated transaction**, not a global verifier variable.

### Example: two tabs opening login concurrently

```mermaid
sequenceDiagram
    autonumber
    participant A as Tab A
    participant B as Tab B
    participant Store as Client Transaction Store
    participant AS as Authorization Server
    A->>Store: Save stateA -> verifierA
    A->>AS: /authorize with challengeA
    B->>Store: Save stateB -> verifierB
    B->>AS: /authorize with challengeB
    AS-->>A: codeA + stateA
    A->>Store: Load verifier by stateA
    Note over Store: If only one currentVerifier existed,<br/>stateB would have overwritten verifierA
    Store-->>A: verifierA (matching transaction)
    A->>AS: /token codeA + verifierA
    AS-->>A: Tokens if all conditions valid
    AS-->>B: codeB + stateB
    B->>Store: Load verifier by stateB
    Store-->>B: verifierB
    B->>AS: /token codeB + verifierB
```

If the client merely stores:

```javascript
// UNSAFE for correctness across concurrent transactions.
let currentVerifier = generatedForMostRecentLogin;
```

another authorization request can overwrite the verifier before the older transaction's callback returns. The usual result is `invalid_grant` due to a mismatched verifier, even though both verifiers are syntactically valid.

### Proper transaction model

```text
Transaction A
  state_ref        -> stateA
  issuer           -> https://identity.example.com
  client_id        -> sales-spa
  redirect_uri     -> https://app.example.com/callback
  verifier         -> VA
  challenge_method -> S256
  started_at       -> tA

Transaction B
  state_ref        -> stateB
  issuer           -> https://identity.example.com
  client_id        -> sales-spa
  redirect_uri     -> https://app.example.com/callback
  verifier         -> VB
  challenge_method -> S256
  started_at       -> tB

Callback stateA -> retrieve VA only, never use VB.
```

**Never store both verifiers under the same `pkce_verifier` key hoping callbacks return in order**. Transactions must bind to trusted browser/session and issuer context.

### 9.1. Why might an SPA lose the verifier?

- Redirecting to the AS and reloading the app wipes **in-memory variables**.
- Another tab starts login and overwrites a shared storage key.
- The app invokes the callback handler twice: the first deletes the transaction, the second tries exchanging with a null verifier.
- Browser back/forward, reloads, extensions, or session cleanup policies clear data between steps.
- `state` sits in one key and verifier in another, yet the code reads the wrong transaction or relies on unstable ordering.
- A service worker/frontend route handles the callback on a different origin/path without access to the designed transaction store.

An SPA may use an SDK-appropriate transaction storage solution, yet **`sessionStorage`/`localStorage` are both JS-readable and exposed to XSS**. If the system handles sensitive privileges or needs long-lived refresh tokens, consider a **BFF**: state/verifier/tokens live server-side while the browser holds only a protected session reference.

### 9.2. BFF and multi-instance backends

With a BFF, the verifier should bind to a transaction inside a **server-side session store**; whichever node receives the callback must load the right transaction:

- Never store a single verifier in a static variable or thread-local that does not survive redirects.
- Never keep it solely in instance A's local memory if the callback can land on instance B.
- Enforce TTLs, bound pending transaction counts, bind to the browser session, and use random references.
- After a successful exchange, consume the transaction and establish a new session in a way that prevents replay/session fixation.
- When a callback arrives with missing/wrong/expired `state`, **never guess another verifier or spin up a fresh transaction to redeem an old code**.

## 10. Illustrative client JavaScript: generating and keeping verifiers properly

In web environments, **Web Crypto** can generate verifiers and challenges. The snippet below illustrates **data generation and transaction correlation**, not a complete production OAuth application.

```javascript
function base64url(bytes) {
  // For 32 bytes, spreading bytes into a binary string poses no size issue.
  const binary = String.fromCharCode(...bytes);
  return btoa(binary).replaceAll("+", "-")
                     .replaceAll("/", "_")
                     .replaceAll("=", "");
}

function newRandomValue() {
  const bytes = crypto.getRandomValues(new Uint8Array(32));
  return base64url(bytes);  // 43 chars with 256-bit entropy
}

async function createPkceTransaction() {
  const state = newRandomValue();
  const codeVerifier = newRandomValue();
  const digest = await crypto.subtle.digest(
    "SHA-256", new TextEncoder().encode(codeVerifier)
  );
  const codeChallenge = base64url(new Uint8Array(digest));

  // SDK/store must bind transaction to browser session and trusted issuer.
  return {
    state,
    codeVerifier,
    codeChallenge,
    codeChallengeMethod: "S256"
  };
}
```

At the callback, the client must look up the matching pending transaction using the verified `state`, then send the corresponding `code_verifier` inside a **form body** to the trusted token endpoint:

```javascript
// Pseudocode: tx comes from a session-bound pending transaction,
// not an object accepted from URLs or untrusted origins.
async function exchangeCode(code, tx) {
  const body = new URLSearchParams({
    grant_type: "authorization_code",
    client_id: tx.clientId,
    code,
    redirect_uri: tx.redirectUri,
    code_verifier: tx.codeVerifier
  });

  const response = await fetch(tx.trustedTokenEndpoint, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body,
    cache: "no-store"
  });
  if (!response.ok) {
    // Never print full request, code, verifier, or token response to logs.
    throw new Error("Authorization code exchange failed");
  }
  return response.json();
}
```

This example applies only to **public browser clients** when the AS supports token endpoint CORS per registration. Confidential clients must perform client authentication **on the backend** via their registered method, never hardcoding secrets or private keys in JavaScript. For browser-only clients, design post-exchange token storage and XSS defenses properly; sound PKCE transaction handling **does not by itself protect access/refresh tokens in `localStorage`**.

## 11. PKCE attacks and preventing downgrade

PKCE reduces the risk of an attacker holding an **authorization code** without the verifier. The following mistakes can nullify that defense:

| Anti-pattern | Why is it dangerous? | Remediation |
| --- | --- | --- |
| Token request lacks verifier yet AS still issues tokens because client authenticated. | Neutralizes PKCE for confidential clients. | **Never skip PKCE** merely because client secret/private key is present. |
| AS accepts a new `code_challenge` in the token request to compare against a new verifier. | An attacker with a code can invent a matching challenge. | Use only the challenge **bound to the code in the authorization request**. |
| AS switches `S256` to `plain` when matching fails. | Opens downgrades and weakens commitment. | Lock transaction method; reject on mismatch. |
| Client uses a static verifier across users/logins. | One leaked verifier affects many authorization transactions. | CSPRNG + fresh verifier per request. |
| Client reads verifier from attacker-controlled URL query/callback. | Attacker dictates both code and verifier. | Retrieve verifier strictly from trusted transaction store created pre-redirect. |
| Client picks token endpoint from unverified `iss`/URL in callback. | Code/verifier may be sent to a rogue AS. | Bind issuer/token endpoint to config and transaction; prevent mix-up. |
| AS skips client/redirect/one-time code checks. | Valid PKCE alone does not stop codes used out of context. | Enforce **all** authorization code bindings. |
| AS accepts code with unknown `code_challenge_method` and assumes `plain`. | Downgrade or interoperability bugs. | Explicit allowlist policy, preferring `S256`; reject unsupported methods. |
| Client retries infinitely after `invalid_grant`. | Causes replay errors and AS load without fixing a lost verifier. | Abort transaction, initiate a fresh authorization request if needed. |
| Verifier written in analytics/URLs/logs. | Anyone obtaining both code and verifier can try exchanging while code lives. | Redact end-to-end, keep verifier off front-channel. |

### 11.1. What if the authorization request lacks `code_challenge`?

For clients/flows where the AS **requires PKCE**, this is a **non-compliant authorization request**. The AS must reject right at the **authorization endpoint**, rather than issuing a code and accepting a verifier-less token request later.

Exact error details depend on AS implementation/profile, yet **never automatically fall back to non-PKCE Authorization Code** when PKCE is required. `code_challenge_method` must be recorded and locked per transaction; never let an attacker coerce the AS into inferring a weaker method.

### 11.2. Does PKCE replace `state` and client authentication?

**Not completely.** PKCE proves the party exchanging the code knows the verifier. In modern OAuth/OIDC, you also need:

- Correlating the authorization response to the initial request via `state`/session-binding or an equivalent profile CSRF mechanism.
- Preventing **AS mix-up** when the client supports multiple issuers; locking expected AS/token endpoint.
- For **confidential clients**, client authentication when required by AS.
- For **OIDC**, verifying ID Token `iss`, `aud`, `exp`, `nonce` where applicable.
- API authorization based on scope, audience, and object policies at the RS.

**PKCE also cannot protect when an attacker fully controls client runtime**: XSS in an SPA can read or invoke the verifier, access token, and app capabilities depending on context; device malware can undermine many other guarantees.

## 12. Safe response and auditing on PKCE failure

A public response should convey the protocol error category **without helping an attacker learn the expected challenge**:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_grant"}
```

`error_description`, if used, must stay neutral—never returning `expectedVerifier`, `storedChallenge`, authorization code, or `client_secret`. Never echo `code_verifier` in HTTP errors.

### Audit sample logging only controlled metadata

```json
{
  "event_type": "PKCE_VERIFICATION_FAILED",
  "correlation_id": "req-64f29a",
  "client_reference": "sales-spa",
  "grant_type": "authorization_code",
  "pkce_method": "S256",
  "failure_class": "VERIFIER_MISMATCH",
  "verifier_present": true,
  "http_status": 400,
  "oauth_error": "invalid_grant",
  "occurred_at": "2027-01-15T10:05:00Z"
}
```

The event above is an **illustrative schema**, not an RFC requirement. For unauthenticated clients, `client_reference` is merely a **claimed client ID**, not a verified identity; telemetry should distinguish this when needed.

| Data | Should it be logged directly? | Suitable approach |
| --- | --- | --- |
| Raw `code_verifier` | **No.** | Log only `verifier_present`, syntax category, or safe reference. |
| Raw authorization code | **No.** | Correlation ID or HMAC/opaque audit reference per policy. |
| Transaction `code_challenge` | No need to log raw in routine audits. | Log method and protect storage at AS if needed. |
| Access token, refresh token, ID Token | **No.** | Log issuance event ID and safe token reference when needed. |
| `client_secret`, private key, full `Authorization` header | **No.** | Audit client auth method and outcome, never credentials. |
| `state`, `nonce`, browser session cookie | Avoid raw values in logs. | Transaction/correlation reference with access control/retention. |
| Failure class, route template, AS/issuer alias | Permitted once PII and data sources are controlled. | Structured logging, retention, and access controls. |

Redaction must apply **across gateways, reverse proxies, APM, tracing, token endpoint middleware, and error reporting**. An application handler omitting the verifier is not enough if an upstream proxy logged the entire form body.

### 12.1. DoS mitigation and guessing detection

The AS must bound request/body sizes, verifier syntax, and attempt counts, enforcing short code TTLs, single-use codes, and proper rate limiting. Never rely solely on unverified `state`, username, or `client_id` as conclusive proof that requests come from the same attacker.

Track counts of `invalid_request` (missing verifier), `invalid_grant` (mismatch, expired/reused code), and backend failures separately. If all metrics report only `invalid_grant` without internal failure classes, operations may mistake a multi-tab bug for an attack.

## 13. PKCE test matrix

Assume:

```text
Issuer:        https://identity.example.com
Public client: sales-spa
Redirect URI:  https://app.example.com/callback
PKCE method:   S256
Code lifetime: short, single-use per policy
Resource:      api://orders
Granted scope: orders:read
```

Use **synthetic test users, codes, and verifiers in authorized environments**; never dump production credentials into test reports.

| Input / scenario | Expected outcome |
| --- | --- |
| Valid code, matching verifier bound to code, matching client/redirect. | Single exchange succeeds; AS issues tokens per grant, code consumed. |
| Code has PKCE challenge yet `code_verifier` param omitted. | **`invalid_request`** per RFC 7636; **no tokens issued**. |
| `code_verifier` present yet empty. | Rejected as missing/malformed request, no tokens issued. |
| Verifier under 43 or over 128 chars. | Rejected as invalid input, no tokens issued. |
| Verifier contains `+`, `/`, `=`, spaces, or Unicode. | Rejected for invalid syntax; never silently repaired. |
| Syntactically valid 43-char verifier not producing stored challenge. | **`invalid_grant`** per RFC 7636; no tokens issued. |
| Client computes hex SHA-256 digest then base64url-encodes hex string. | Fails RFC test vector; fix client math, never alter AS standard. |
| Client uses standard Base64 or keeps padding erroneously. | Mismatch or bad format; fix client encoder. |
| Client uses Tab/Transaction B's verifier to exchange A's code. | **`invalid_grant`**, AS issues no tokens; fix client transaction mapping. |
| Client sends new `code_challenge` with wrong verifier at token request. | AS **ignores new challenge**; rejects mismatch against code's challenge. |
| Code has `S256` yet client tries `plain` at exchange. | No downgrade; rejected. |
| Authorization request lacks challenge in PKCE-mandatory flow. | AS rejects/refuses issuing unprotected code. |
| Authorization request uses unsupported method. | AS rejects per protocol/policy; never infers another method. |
| Callback has wrong `state` or expired transaction. | Client rejects prior to code exchange. |
| Code already exchanged, second request resends same code/verifier. | AS rejects `invalid_grant`; succeeds only once. |
| Expired code even with valid verifier. | AS rejects `invalid_grant`. |
| Confidential client auth fails even with valid verifier. | AS rejects client authentication (`invalid_client` per context). |
| AS database holding challenge is unavailable during exchange. | **Fail closed**; never issue tokens just because code/verifier look valid. |
| Verifier written into token endpoint access logs/tracing. | Security test **FAILS**; must redact before production. |
| Token valid post-PKCE yet audience is Billing, sent to Orders. | Orders rejects for wrong `aud`; PKCE does not replace RS validation. |
| Token has right issuer/audience yet lacks `orders:write` for PATCH. | RS rejects per `scope`/policy, typically `403 insufficient_scope`. |
| Token has read scope yet order belongs to another tenant. | RS rejects per object-level authorization. |

### Java unit tests with RFC 7636 vector

```java
// JUnit pseudocode; references PkceS256.challengeOf above.
@Test
void rfc7636AppendixBVectorMatches() {
    String verifier = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk";
    String expected = "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM";
    assertEquals(expected, PkceS256.challengeOf(verifier));
}

@Test
void missingVerifierIsRejected() {
    // AS test fixture: code K already bound to S256 challenge of V.
    assertOAuthError("invalid_request", () ->
        tokenEndpoint.exchange(codeK, null)
    );
}

@Test
void mismatchedVerifierIsRejected() {
    String wrong = PkceS256.newVerifier();
    assertOAuthError("invalid_grant", () ->
        tokenEndpoint.exchange(codeK, wrong)
    );
}

@Test
void sameCodeCannotBeExchangedTwice() {
    tokenEndpoint.exchange(codeK, originalVerifier); // succeeds
    assertOAuthError("invalid_grant", () ->
        tokenEndpoint.exchange(codeK, originalVerifier)
    );
}
```

`tokenEndpoint`, `codeK`, and `assertOAuthError` above are **illustrative test doubles/fixtures**, not standalone compilable code. Real integration tests need actual AS/client fixtures, authorization transactions, and token stores in a test environment.

## 14. Three real-world diagnostic scenarios

### 14.1. SPA bug: valid callback yet verifier lost

**Symptom:** browser login through AS succeeds; callback has valid code and state; token endpoint returns:

```json
{"error":"invalid_request"}
```

**Analysis:** the client stored the verifier in an old component's memory. The full redirect reloaded the app and wiped memory; the token request lacked `code_verifier`.

**Fix:** manage the verifier in a pending transaction using an SDK suited to the browser lifecycle or move the flow to a BFF with server-side state/verifier. Callbacks must look up the exact transaction by `state`. Never fix by disabling PKCE at the AS.

### 14.2. Multi-tab bug: verifier A overwritten by B

**Symptom:** normal login works, yet opening two tabs simultaneously causes one tab to get `invalid_grant`.

**Analysis:** both tabs wrote verifiers to the same `pkce_verifier` key. Tab A's callback pulled verifier B even though callback `stateA` was valid.

**Fix:** store transactions independently keyed by `state` and session; ensure Tab A's callback uses only verifier A and Tab B's uses only verifier B. If the SDK/browser has session-sync features, test back/reload and out-of-order callbacks.

### 14.3. Wrong base64url: Java and JavaScript mismatch

**Symptom:** verifier has valid length yet AS returns `invalid_grant` on every login.

**Analysis:** one client computed `Base64.encode(SHA256(verifier))` with `+`/`/`/`=`, whereas the standard requires unpadded `BASE64URL`, or the client encoded a hex string instead of digest bytes.

**Fix:** verify both sides (or standard libraries) against the RFC 7636 Appendix B test vector, confirm identical ASCII input bytes, and run end-to-end tests with random verifiers in staging. **Never** relax AS comparisons or switch to `plain` to accommodate a buggy client.

## 15. Self-check questions

1. Is the verifier sent at the authorization endpoint or token endpoint? Where is the challenge sent?
2. Why is holding an authorization code insufficient to obtain tokens in a PKCE transaction?
3. How long must `code_verifier` be and which characters are allowed?
4. On **which bytes** does `S256` run SHA-256? Base64 or base64url? Is there padding?
5. Under RFC 7636 section 4.6, how do missing verifier and mismatched verifier differ in `error` code?
6. If a client sends a valid client secret yet omits the verifier, may the AS issue tokens?
7. If the AS only compares the verifier against a new challenge sent by the client in the token request, what is the risk?
8. When two tabs create two verifiers, which transaction must determine the verifier?
9. What does PKCE protect against when callback `state` is wrong or active XSS hits the client?
10. Does `invalid_grant` always prove a mismatched verifier?
11. After PKCE PASSES, must the Resource Server still check audience, scope, and tenant?
12. When a verifier is lost on reload, is the safe solution guessing another verifier, dropping PKCE, or starting a new authorization transaction?

**Suggested answers:**

1. Challenge in authorization request; verifier in token request after callback.
2. The AS requires proof the client knows the verifier bound to the code at initiation, reducing the chance an attacker with only the code exchanges it.
3. 43–128 ASCII characters `ALPHA / DIGIT / - . _ ~`.
4. SHA-256 over ASCII bytes of the verifier; unpadded Base64**url**.
5. **Missing → `invalid_request`; mismatch → `invalid_grant`**.
6. No. Client authentication does not replace PKCE bound to the code.
7. An attacker with a code can create a fresh verifier/challenge pair to pass validation.
8. Pick the exact verifier of the transaction bound to `state`/session/expected issuer.
9. `state` must be validated separately by the client; active XSS can abuse runtime and credentials, and PKCE does not replace XSS defense.
10. No. Expired codes, reused codes, or wrong client/redirect bindings can also return `invalid_grant`.
11. Yes. PKCE protects code exchange, not token validation and object permissions.
12. Discard the old transaction, start a fresh flow, and store the verifier safely per transaction.

## 16. Implementation checklist

- [ ] Client generates a **fresh verifier via CSPRNG** per authorization transaction; syntax 43–128 unreserved chars.
- [ ] Uses `S256`: unpadded `BASE64URL(SHA256(ASCII(verifier)))`; verified with RFC 7636 Appendix B vector.
- [ ] Sends only `code_challenge`/method at the authorization endpoint; **never places verifier in browser authorization URLs**.
- [ ] Stores verifier per transaction bound to `state`, client ID, issuer, redirect URI, and TTL; avoids shared keys overwritten across tabs.
- [ ] Client validates `state` and expected issuer on callback **before** code exchange; rejects out-of-transaction callbacks.
- [ ] Token endpoint requires verifier when code has PKCE bound; **missing → `invalid_request`**, **mismatch → `invalid_grant`**.
- [ ] AS validates verifier syntax/size before hashing; never trims, normalizes, or accepts wrong base64/hex.
- [ ] AS compares only against challenge/method **stored with the authorization code**, never trusting new challenges in the token request.
- [ ] Disallows fallback to `plain` or skipping PKCE on `S256` failure; rejects authorization requests omitting challenge when required by policy.
- [ ] Single-use, short-TTL code bound to client, redirect, scope/grant, and issuer; race-safe across multiple nodes.
- [ ] Confidential clients still authenticate to AS when required; public SPAs/native apps never embed shared client secrets.
- [ ] Handles reloads, browser back, multi-tab, duplicate callbacks, dropped responses, and controlled token endpoint retries.
- [ ] When verifier is missing/wrong, halts old flow and starts a new authorization transaction; **never guesses, never falls back to ROPC**.
- [ ] Never logs raw verifiers, codes, state, ID Tokens, access/refresh tokens, session cookies, or client secrets in logs/traces/analytics.
- [ ] Internally classifies missing/mismatch/expired/reused/client-auth/backend failures while keeping public responses neutral with correlation IDs.
- [ ] Resource Server still verifies JWT/opaque tokens: issuer, audience, exp/nbf, token type, scope, object-level permissions, and revocation per policy.
- [ ] Tests cover both positive/negative cases, especially missing verifier, mismatch, bad syntax, wrong S256, two tabs, code reuse, and PKCE downgrade.

## Foundational references

- **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients:** `4.1` verifier syntax, `4.2` `S256` challenge, `4.4` authorization request, **`4.6` verification and missing/mismatch errors**, Appendix B test vector.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** authorization codes, token endpoint, client authentication, `invalid_request`/`invalid_grant`, and single-use codes.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** PKCE/downgrade, CSRF/mix-up defense, deprecating ROPC, and refresh token protection.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** mitigating AS mix-up across multiple issuers.
- **RFC 8252 — OAuth 2.0 for Native Apps:** external user-agent, redirect URIs, and protecting codes in native public clients.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** restricting access token resource/audience when AS supports it.
- **RFC 9068 / RFC 7519:** JWT access token profile, JWT claims, and issuer/audience/expiry validation.
- **RFC 7662 / RFC 7009:** token introspection and revocation.
- **OpenID Connect Core 1.0:** ID Token, `nonce`, user authentication, and authorization codes in OIDC.
- **OWASP OAuth 2.0 Cheat Sheet:** protecting code/PKCE, redirects, state, token storage, and avoiding secret logging.

**Remember:** an authorization code issued after user sign-in is insufficient to mint tokens when the transaction uses PKCE. At the **token endpoint**, **missing `code_verifier` must be rejected with `invalid_request`**, and **a verifier mismatching the stored challenge must be rejected with `invalid_grant`** per RFC 7636. Clients must retain the right verifier **per transaction**, and the AS must enforce `S256` and single-use codes with no downgrade. PKCE protects **code exchange**, yet access/refresh tokens and API permissions still require protection via **issuer, audience, scope, expiration, storage, revocation, and object-level authorization** throughout their lifecycle.
