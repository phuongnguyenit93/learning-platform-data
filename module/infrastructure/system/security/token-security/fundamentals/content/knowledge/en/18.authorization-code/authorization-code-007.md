# Authorization code lifetime

In the **OAuth 2.0 Authorization Code** flow, the Authorization Server (AS) does not return an access token directly through the browser. After the user is authenticated and the authorization request is approved, the AS issues an **authorization code**—an unpredictable, **very short-lived** value that the client exchanges for tokens at the **token endpoint**. A short validity window reduces the opportunity for exploitation if the code is recorded in callback URLs, browsers, proxies, or logs.

This lesson **"Authorization code lifetime"** belongs to the **Authorization Code** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The topic connects to trust models, the issuance–validation–expiration–revocation lifecycle, distinguishing JWTs and opaque tokens, access/refresh/ID tokens, checking clients, redirect URIs, PKCE, issuers, audiences, scopes, and preventing theft or replay of authorization codes.

> **Key message:** authorization codes must **expire quickly, be exchanged only once, and remain bound to the right client/redirect and PKCE transaction**. A short lifetime **does not replace** atomic consumption, protecting codes in URLs, or checking the grant before issuing tokens.

## 1. What is an authorization code — and what is it not?

An authorization code is a **temporary authorization grant artifact** that the AS issues to a client via redirect after processing an authorization request. The client presents it at the token endpoint to request tokens, accompanied by appropriate proofs and bindings.

| Artifact | Proper place of use | Purpose | Relationship to lifetime |
|---|---|---|---|
| **Authorization code** | Token endpoint of the issuing AS | Exchanged **once** for tokens under the grant | **Very short**, starting when the AS issues the code |
| **Access token** | Resource Server with matching audience | Call APIs within granted permission scope | Has `exp` or other status/lifetime per profile |
| **Refresh token** | AS token endpoint | Request new access tokens while grant remains active | Separate policy, rotation, and revocation; **never reuse the code** |
| **ID token (OIDC)** | OIDC Client/Relying Party | Information about the authentication event | Verify `iat`, `exp`, `aud`, `iss`, and OIDC bindings |
| **PKCE code_verifier** | Token endpoint during code exchange | Prove the client owns the secret bound to `code_challenge` | Kept only for the transaction lifecycle; not an authorization code |
| **OAuth `state`** | Client authorization request/callback | Correlate response to original request | Client manages separate transaction TTL |

**An authorization code is not an access token.** Business APIs must never accept codes in `Authorization: Bearer`. A code is also not a refresh token and cannot be used to request multiple sets of tokens when an access token expires.

An authorization code can be implemented by the AS as an opaque random string with server-side state lookup. Its detailed format **is not mandated by RFC 6749 to be a JWT**. If a system uses a self-contained code, it must still enforce **expiration, single-use, and bindings**; a valid signature alone does not prove the code has not already been used.

## 2. How does RFC 6749 specify lifetime and single-use?

**RFC 6749, Section 4.1.2**, sets three key requirements for authorization codes:

1. The code **MUST** expire shortly after issuance to mitigate the risk of leaks.
2. **A maximum authorization code lifetime of 10 minutes is RECOMMENDED**, **not** a mandatory value forcing every AS to use exactly 10 minutes.
3. The client **MUST NOT** use the authorization code more than once. If an authorization code is used more than once, the AS **MUST** deny the request and **SHOULD** revoke (when possible) all tokens previously issued based on that authorization code.

The RFC also requires the code to be **bound to the client identifier and redirection URI**. Modern bindings like PKCE add `code_verifier` verification at the token endpoint.

### Understanding MUST, SHOULD, and RECOMMENDED accurately

| Keyword | Meaning in this lesson | Practical application |
|---|---|---|
| **MUST** | Specification requirement | Do not let codes live indefinitely; never issue tokens a second time on code reuse |
| **MUST NOT** | Prohibited behavior | Client must not attempt to reuse codes |
| **SHOULD** | Strong recommendation; exceptions need justification | Upon detecting reuse, consider revoking tokens previously issued from that code |
| **RECOMMENDED** | Should be applied unless valid reason exists | Choose **no more than 10 minutes** as an upper bound per RFC 6749 recommendation |

**Do not write "codes must expire in exactly 10 minutes."** 10 minutes is the **recommended maximum**. Many systems choose **30, 60, 90, 120, or 300 seconds** depending on threat model, redirect latency, and practical UX. These are **configuration examples**, not standard mandated values.

### Two independent conditions

- **Not expired** does not mean **unused**.
- **Unused** does not mean **within validity window**.

At the token endpoint, the AS must verify **both**, along with client, redirect, PKCE, and grant. A code with 2 minutes left on its lifetime that has already been exchanged successfully **must be rejected immediately on the second attempt**.

## 3. When does the lifetime clock start?

The easiest mistake is counting code lifetime from when **the user starts logging in** or when the client calls `/authorize`. In reality, the code is only issued **after** the AS completes the necessary steps.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Client
    participant B as Browser
    participant AS as Authorization Server

    C->>C: Generate state and PKCE verifier/challenge
    C->>B: Start authorization transaction
    B->>AS: GET /authorize
    AS->>U: Login / MFA / consent if needed
    Note over AS: No authorization code yet; code lifetime has not started
    U-->>AS: Complete authentication and grant
    AS->>AS: Issue code at T_issued; store T_expires
    AS-->>B: 302 redirect_uri?code=...&state=...
    B-->>C: Callback to client
    C->>C: Verify state, issuer, and transaction
    C->>AS: POST /token + code + PKCE verifier
    AS->>AS: Verify unexpired, unused, bindings, and PKCE
    AS-->>C: Token response or invalid_grant
~~~

**Distinguish three clocks:**

1. **Authorization transaction timeout:** time allowed by client/AS for the user to complete login, MFA, consent, and callback. This is a separate policy, not automatically equal to code lifetime.
2. **Authorization code lifetime:** from `issued_at` to `expires_at` of the issued code.
3. **Access/refresh token lifetime:** starts when the respective token is issued, per that token's policy and format.

Example: a user takes **4 minutes** to enter MFA, and the AS issues the code at **10:04:00 UTC** with a **90-second** code TTL. The code expires at **10:05:30 UTC**, **not 10:01:30** counted from the 10:00 login start.

The AS can still set a timeout on the **overall authorization request** to prevent hanging sessions/logins. However, if that timeout expires before consent completes, the AS should **reject the request rather than issuing an already-expired code**.

## 4. Computing `issued_at`, `expires_at`, and the cutoff boundary

Let:

~~~text
T_issued       = timestamp when AS creates / commits the authorization code
TTL_code       = validity duration configured by AS
T_expires      = T_issued + TTL_code

Valid in time only if:
    T_issued <= T_now < T_expires

At exactly T_expires:
    code is expired
~~~

Example with a **120-second** TTL:

| UTC timestamp | Check | Conclusion |
|---|---|---|
| `2026-11-23T10:00:00Z` | Code issued | Window begins |
| `10:00:45Z` | Unused, matching bindings | Eligible for exchange if all other checks pass |
| `10:01:59.999Z` | Unused | Still before `expires_at` |
| `10:02:00Z` | `now >= expires_at` | **Expired**, reject |
| `10:03:00Z` | Code never exchanged | **Still expired**; do not extend because client arrived late |

### Do not "slide" expiration on retry

An authorization code is not a sliding session. Never do:

~~~text
onEveryTokenRequest(code):
    code.expires_at = now + 120 seconds  // Wrong: extends window for attackers
~~~

Instead, set `expires_at` **once** at issuance. Failed attempts, callback refreshes, or network retries **must not** extend `expires_at`.

**Take time from a trusted AS source.** Never use the client's clock, cookies, or a browser-supplied `issued_at` parameter to decide if a code is still valid. In distributed systems, AS nodes must synchronize clocks and enforce policies if drift becomes significant.

### Should clock skew leeway be added for codes?

Clock skew leeway makes sense when independent parties sign and verify timestamps. However, an authorization code is **issued by the AS and validated by the AS**, so it is best to rely on **controlled AS system time** rather than arbitrarily adding generous leeway to expired codes.

If multiple token endpoint nodes have drifting clocks, fix time synchronization and define clear time boundaries. Never treat adding a 5–10 minute grace period past `expires_at` as a fix for clock drift; doing so negates most benefits of a short TTL.

## 5. Authorization code lifecycle as a state machine

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Authorization request initiated
    PENDING --> ISSUED: User/AS approves, code issued
    PENDING --> DENIED: User/AS denies or transaction expires
    ISSUED --> REDEEMED: Valid exchange; consumed once
    ISSUED --> EXPIRED: Reached expires_at before exchange
    ISSUED --> INVALIDATED: Grant/client/security policy invalidated
    REDEEMED --> REUSE_DETECTED: A party tries to resubmit the code
    REDEEMED --> [*]: Do not use code to issue more tokens
    REUSE_DETECTED --> [*]: Deny, evaluate revoking issued tokens
    EXPIRED --> [*]: No longer usable
    INVALIDATED --> [*]: No longer usable
    DENIED --> [*]: No code issued
~~~

These state names are an **illustrative architectural model**, not a mandatory OAuth enum.

**Only the `ISSUED` state is eligible for code exchange**—and it must still satisfy expiry, client binding, PKCE, redirect, and policy. A `REDEEMED` code never returns to `ISSUED` when an access token expires.

### Terminal outcomes

| State | What happened | What does the token endpoint do upon receiving the code? |
|---|---|---|
| **ISSUED + before expiry** | Unexchanged, not invalidated | May allow exchange after checks pass |
| **EXPIRED** | Past deadline | Reject, issue no tokens |
| **REDEEMED** | Already exchanged successfully | Reject reuse; evaluate replay |
| **INVALIDATED** | Grant, client, code, or transaction cancelled | Reject |
| **UNKNOWN** | Code not found | Reject without leaking existence state |
| **PENDING/DENIED** | AS never issued a code | No valid code to exchange |

**Do not rely solely on a cleanup job**: expired records can remain in the database past `expires_at` if a scheduler lags. The token endpoint **must explicitly verify expiry at exchange time**, rather than checking only whether the record was deleted.

## 6. Generating high-entropy codes and storing state properly

A short lifetime **does not compensate** for predictable authorization codes. The AS should generate codes from a **cryptographically secure random number generator (CSPRNG)**, ensuring unpredictability and no patterns based on user, client, or time.

Conceptual example:

~~~text
raw_code = BASE64URL(CSPRNG_32_bytes())  // 256-bit entropy
code_ref = HMAC_SHA256(server_lookup_key, raw_code)

AS stores:
    code_ref
    client_id
    redirect_uri
    issuer / authorization transaction reference
    PKCE code_challenge + method
    subject / grant reference
    granted scopes / resource indicator
    issued_at
    expires_at
    lifecycle status
~~~

**256-bit entropy is just an illustrative design choice**, not a mandatory size dictated by RFC 6749. The RFC does not require authorization codes to have a fixed length, and clients must never assume codes are always 43 characters long.

**Do not store or log raw authorization codes widely.** If the code has high entropy, a suitable digest/lookup key can be used; HMAC with a dedicated key reduces guessing/correlation if partial data leaks. `code_ref` here is an internal reference and must never be sent in place of the code when exchanging tokens.

### Binding fields to protect

- `client_id` and `redirect_uri`: prevent codes issued for another client/redirect from being used.
- `code_challenge` and `code_challenge_method`: stop an attacker holding only the code from exchanging it without the verifier.
- `issuer`/authorization transaction: prevent codes from being sent to the wrong AS in multi-issuer setups.
- `grant_ref`, subject, scope, and resource: ensure issued tokens never exceed the approved grant.
- `issued_at`/`expires_at` and status: basis for expiry, single-use, and revocation.

If a code exists as a self-contained JWT, the AS still needs **a mechanism to record consumption** (or equivalent) to enforce single-use. "JWT has `exp` so no store is needed" is false for authorization codes.

## 7. Code lifetime still depends on client/redirect/PKCE bindings

An unexpired token request is only a **necessary condition**.

~~~mermaid
flowchart TD
    R["POST /token with authorization code"] --> I{"AS recognizes code and issuer?"}
    I -->|"No"| D["Reject invalid_grant"]
    I -->|"Yes"| E{"T_now < expires_at?"}
    E -->|"No"| D
    E -->|"Yes"| S{"Code still ISSUED/unused?"}
    S -->|"No"| D
    S -->|"Yes"| C{"Client properly identified/authenticated?"}
    C -->|"No"| D
    C -->|"Yes"| U{"Redirect URI matches binding?"}
    U -->|"No"| D
    U -->|"Yes"| P{"PKCE verifier matches challenge?"}
    P -->|"No"| D
    P -->|"Yes"| G{"Grant, scope, policy still permit?"}
    G -->|"No"| D
    G -->|"Yes"| T["Atomically consume, issue tokens per policy"]
~~~

For a **public client** (SPA/native), `client_id` is only an identifier; the AS needs PKCE and other bindings. One cannot embed a shared secret in mobile/JavaScript code and treat it as confidential client authentication.

For a **confidential client** (backend/BFF), the AS also authenticates the client using its registered method such as `client_secret_basic`, `private_key_jwt`, or mTLS. **Client authentication and PKCE are two separate layers of defense.**

### PKCE S256

Per RFC 7636:

~~~text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
~~~

The client creates a unique random verifier for **each authorization transaction**; the AS stores the challenge alongside that exact code. When exchanging the code, the client sends the original verifier. If wrong, missing, or from another transaction, the AS must reject per policy and RFC 7636/9700.

**An unexpired code does not mean wrong verifiers can be "retried endlessly."** The AS needs rate limiting and alerts on repeated attempts. Depending on policy, submitting a wrong verifier may invalidate the code or simply return an error; never let errors open an unlimited guessing window, and never disclose hints helping an attacker guess the verifier.

### Do not accept downgrades

The AS must never handle a situation where an authorization request had a PKCE challenge, the token request omitted the verifier, yet tokens are still issued because "the client authenticated" or "the code is still unexpired." RFC 9700 requires the AS to prevent PKCE downgrades and strictly tie PKCE presence/state to the code.

## 8. Authorization response: the code travels via browser, not tokens

After the user approves, the AS returns a redirect with code and `state`:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.test/auth/callback?code=<ONE_TIME_CODE>&state=<RANDOM_STATE>
Cache-Control: no-store
Referrer-Policy: no-referrer
~~~

**The exact moment the AS issues the code and creates/persists its corresponding state**, the lifetime begins. `Location` is front-channel, and the browser may be slow to navigate or the user may close the tab.

Risks of callback URLs:

- Codes in query strings can land in **browser history**, access logs, reverse proxies/CDNs, APM, crash reporters, or analytics parameters.
- The HTTP **`Referer`** header on subsequent requests may carry path/query depending on `Referrer-Policy`, especially for same-origin requests.
- URL fragments do not travel in standard HTTP `Referer` headers, yet scripts can read fragments. Do not move codes/tokens into fragments to "hide" them.
- `state` is also security transaction correlation data and should not be logged casually.
- If a user copy-pastes a callback URL to someone else, the code can spread while still valid.

### Clean up the callback early

For a backend/BFF, after handling the callback, typically issue a **`303 See Other`** to a clean fixed path without code/state:

~~~http
HTTP/1.1 303 See Other
Location: /app
Cache-Control: no-store
Referrer-Policy: no-referrer
~~~

For an SPA, the OAuth SDK may use `history.replaceState` immediately after reading and capturing needed transaction data, **before running analytics or third-party JS**. Cleaning the URL alone does not revoke a copied code/token; the AS still needs single-use, expiry, and bindings.

**Do not delete the verifier or transaction before the SDK/client finishes checking `state` and exchanging the code**; out-of-order cleanup can cause valid codes to fail with `invalid_grant`.

## 9. Token endpoint: processing the code within remaining lifetime

Example public client exchanging a code with PKCE:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<ONE_TIME_CODE>&client_id=orders-mobile&redirect_uri=https%3A%2F%2Fapp.example.test%2Fauth%2Fcallback&code_verifier=<ORIGINAL_VERIFIER>
~~~

The token endpoint must be over HTTPS. In requests for a **confidential client**, client authentication per registration is also included.

Illustrative success response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

**The token set above is only an illustrative OAuth 2.0 response.** It does not imply a refresh token is always issued or that an access token is always a JWT. When performing an **OIDC Authorization Code Flow**, a successful response includes `id_token` per OIDC profile alongside the access token; this example is not meant to illustrate full OIDC.

### Expired or already used

Typically returns `invalid_grant` with HTTP 400 per OAuth 2.0:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_grant"
}
~~~

For security reasons, never return details to untrusted callers such as "code for client X exists with 3 seconds left" or "verifier matched but redirect mismatched." Internal logs may distinguish appropriate reason codes, **without recording raw codes/verifiers/tokens**.

**Distinguishing errors:**

| Error / case | Cause | Guidance |
|---|---|---|
| `invalid_grant` | Code expired, already used, revoked, client/redirect mismatch, or PKCE mismatch per profile | Do not exchange with that code again; consider starting a new authorization flow |
| `invalid_client` | Confidential client authentication failed | Check backend credentials/certs/assertions; never log secrets |
| `unauthorized_client` | Client not permitted to use grant type | Fix registration/policy, do not bypass via another flow |
| `invalid_request` | Missing/duplicate/malformed parameters | Fix request; never log raw credentials |
| `invalid_scope` | Requested scope invalid/disallowed in context | Request valid scope, never over-grant |

The client **should not automatically re-request tokens with the same code** upon seeing `invalid_grant`. Once a code has been consumed, only a new authorization transaction (with fresh verifier/state) can issue a new code.

## 10. A code is single-use — even while unexpired

Suppose code `K1` is issued at 10:00 and expires at 10:02:

~~~text
10:00:00  AS issues K1, status=ISSUED
10:00:10  Client exchanges K1 with right code_verifier -> succeeds; status=REDEEMED
10:00:11  Another request sends K1 -> MUST reject, even before 10:02
10:02:00  Expires if unused; meaningless for already-REDEEMED K1
~~~

**Why isn't TTL enough to stop replay?** If the AS checks only `expires_at` without recording that the code was used, an attacker and client could both exchange the same code multiple times before expiry. Even a 5-second TTL creates a duplicate issuance window.

### Detecting code reuse and revoking issued tokens

RFC 6749 requires the AS to **deny requests reusing a code**, and recommends **revoking tokens previously issued based on that code when possible**. This is because in some scenarios the AS does not know whether the first exchange was the legitimate client or an attacker who acquired the verifier/credentials.

When reuse is recorded, the AS should hold references to the **authorization transaction and token issuance** to consider revoking access tokens, refresh tokens, or grants per policy. However:

- Not every `invalid_grant` proves a code attack; it may stem from **a client sending duplicate requests, a browser reload, or network errors**.
- Revoking a group of tokens can impact legitimate users, requiring clear policy and auditing.
- If JWT access tokens are validated offline by APIs, marking them "revoked" at the AS **does not automatically make APIs reject them immediately**. You need revocation state/denylists/introspection or wait until `exp` per threat model.

**Note:** if the AS hard-deletes the code record immediately after first use, the second use may simply look like an "unknown code," making it harder to detect reuse and trace issued tokens. You can keep a short-lived **tombstone/code reference** with restricted read access to detect reuse without storing raw codes.

## 11. Concurrency: two code exchanges in the same millisecond

A dangerous bug is non-atomic check-then-act:

~~~text
Request A: SELECT code -> sees unused
Request B: SELECT code -> sees unused
Request A: issues token AT_A
Request B: issues token AT_B
Request A: UPDATE code.used=true
Request B: UPDATE code.used=true
~~~

Checking `used=false` before issuing tokens and updating afterward allows both requests to succeed, violating **single-use**.

### Atomic redemption is required

At the AS, a request may **claim/consume a code** only after completing required bindings, using a transaction or reliable compare-and-swap. Concurrent flows cannot redeem the same code.

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Token request A
    participant B as Token request B
    participant DB as AS transaction store
    participant AS as Issuance service

    A->>DB: Lock / claim code K1
    DB-->>A: ISSUED, unexpired
    A->>AS: Verify client, redirect, PKCE, and grant
    AS-->>A: Valid
    A->>DB: Atomic consume K1 + persist issuance
    B->>DB: Attempt to claim K1
    DB-->>B: K1 already consumed / lock wait
    B-->>B: Deny invalid_grant
    A-->>A: Successful token response
~~~

**Correctness must span multiple processes/nodes.** `synchronized` in one Java instance does not prevent another instance from exchanging the same code. You need shared state/transactions across all token endpoint nodes, or an equivalent mechanism with suitable consistency.

### Database transactions and crash scenarios

- If a code is marked used **before** persisting token state and the process crashes, the client loses the code without receiving tokens.
- If tokens are issued **before** committing code consumption, crashes/races can produce two sets of tokens.
- Design **transactional issuance** or a workflow guaranteeing one consistent outcome: consume code, persist token/grant metadata, and commit before returning the response.
- For external side effects (token signing, event bus, cache), use internal idempotency, a durable outbox, or reconciliation **without letting the client exchange the code a second time**.

**There is no "unlimited retry on codes for convenience"**: if the token response is lost after the AS commits, the client may not know tokens were issued; restarting the authorization flow is usually safer than breaking single-use. Any retry/idempotency extension, if used, must be defined and controlled by the AS, never inferred from RFC 6749.

## 12. SQL storage model at the Authorization Server

Example table for a system using opaque random codes and digest/HMAC references. This is a **PostgreSQL illustration**, not a mandatory OAuth schema:

~~~sql
CREATE TABLE authorization_codes (
    code_ref           TEXT PRIMARY KEY,
    issuer             TEXT NOT NULL,
    client_id          TEXT NOT NULL,
    redirect_uri       TEXT NOT NULL,
    code_challenge     TEXT NOT NULL,
    challenge_method   TEXT NOT NULL,
    grant_ref          TEXT NOT NULL,
    issued_at          TIMESTAMPTZ NOT NULL,
    expires_at         TIMESTAMPTZ NOT NULL,
    redeemed_at        TIMESTAMPTZ NULL,
    status             TEXT NOT NULL,
    CHECK (expires_at > issued_at),
    CHECK (status IN ('ISSUED', 'REDEEMED', 'INVALIDATED'))
);

CREATE INDEX idx_authorization_codes_expiry
    ON authorization_codes (expires_at);
~~~

`code_ref` is computed from the **AS-issued raw code**, e.g., HMAC with a lookup-only key, never a browser-chosen value. Production systems must also protect the HMAC key, PKCE method policy, issuer/tenant isolation, and safe grant/scope/subject mappings.

### Example row-locking, checking, and consuming

~~~sql
BEGIN;

SELECT
    code_ref, issuer, client_id, redirect_uri,
    code_challenge, challenge_method, grant_ref,
    issued_at, expires_at, redeemed_at, status
FROM authorization_codes
WHERE code_ref = :code_ref
FOR UPDATE;

-- Application verifies under lock/transaction:
-- 1) issuer/client/redirect/PKCE/grant match
-- 2) status = 'ISSUED'
-- 3) expires_at > server_now
-- Never log raw code or verifier.
-- If any check fails: ROLLBACK and return invalid_grant.

UPDATE authorization_codes
SET status = 'REDEEMED',
    redeemed_at = CURRENT_TIMESTAMP
WHERE code_ref = :code_ref
  AND status = 'ISSUED'
  AND expires_at > CURRENT_TIMESTAMP;

-- Require affected rows = 1.
-- Persist token/issuance metadata in the same transaction
-- (or durable workflow ensuring consistency).
-- Once all valid:
COMMIT;
~~~

**This is illustrative SQL, not a turnkey runnable script**, because app-level conditions and token state are omitted. Many systems use `SELECT ... FOR UPDATE` or an **atomic conditional UPDATE**; what matters is that **only one request can win**, and all binding checks apply to the exact locked record.

**Never rely on `DELETE FROM authorization_codes WHERE expires_at < NOW()` as the sole expiry policy.** Cleanup jobs can lag, fail, or stop running; the token endpoint must still check expiration and status during token issuance.

## 13. Java 17: deadline checking with `Clock` and TTL policy

The Java 17 example below illustrates computing **deadlines from AS issuance time** and checking whether a code falls within its window. It is a pure Java policy helper, **not performing client authentication, PKCE, token issuance, or transaction locking itself**.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class AuthorizationCodeLifetime {
    // Illustrative operational choice, NOT a mandatory TTL.
    private static final Duration CODE_TTL = Duration.ofSeconds(120);

    public record CodeWindow(
            Instant issuedAt,
            Instant expiresAt,
            boolean alreadyRedeemed
    ) {
        public CodeWindow {
            Objects.requireNonNull(issuedAt);
            Objects.requireNonNull(expiresAt);
            if (!expiresAt.isAfter(issuedAt)) {
                throw new IllegalArgumentException(
                        "expiresAt must be after issuedAt"
                );
            }
        }
    }

    public static CodeWindow issue(Clock clock) {
        Instant issued = clock.instant();
        return new CodeWindow(
                issued,
                issued.plus(CODE_TTL),
                false
        );
    }

    public static boolean mayRedeemByTime(
            CodeWindow code,
            Clock clock
    ) {
        Instant now = clock.instant();
        return !code.alreadyRedeemed()
                && !now.isBefore(code.issuedAt())
                && now.isBefore(code.expiresAt());
    }

    public static void main(String[] args) {
        Instant issuedAt =
                Instant.parse("2026-11-23T10:00:00Z");
        CodeWindow code = new CodeWindow(
                issuedAt,
                issuedAt.plus(CODE_TTL),
                false
        );

        Clock beforeExpiry = Clock.fixed(
                Instant.parse("2026-11-23T10:01:59Z"),
                java.time.ZoneOffset.UTC
        );
        Clock atExpiry = Clock.fixed(
                Instant.parse("2026-11-23T10:02:00Z"),
                java.time.ZoneOffset.UTC
        );

        System.out.println(mayRedeemByTime(code, beforeExpiry));
        System.out.println(mayRedeemByTime(code, atExpiry));
        // true
        // false
    }
}
~~~

### Why pass `Clock` instead of scattering `Instant.now()`?

- Allows testing the **exact `expires_at` boundary** without sleeping or waiting in real time.
- Makes it easy to verify behavior right before/after the deadline with simulated clocks.
- Centralizes time acquisition into an AS-controlled abstraction.
- Reduces components computing mismatched TTLs independently.

**However, there is a limitation:** `alreadyRedeemed` is only a snapshot inside the record and does not guarantee atomicity. In real implementations, liveness and consumption must live in trusted storage/transactions. Multiple Java instances could read `false` concurrently; **never use this helper in place of database locking/CAS**.

### Do not trust `expires_at` from the client

Never let client-supplied `expires_at` or `issued_at` in `/token` decide validity. Even if a code is signed, the AS must verify signature, issuer, audience, purpose, and single-use state, not merely parse timestamps.

## 14. TTLs in distributed environments, caches, and operations

Authorization Servers often run across multiple instances, multiple regions, or behind Redis/database caches. A TTL policy is sound only if **all token endpoints** agree on the boundary.

### Issues requiring design attention

| Scenario | Risk | Mitigation |
|---|---|---|
| AS A issues, AS B processes code | B cannot see the code or has skewed clock | Shared transaction state or provably consistent routing; time sync |
| Redis key has TTL, yet used state lives in process memory | Another node still accepts the code | Single-use must be global/atomic, not per-instance |
| Cache expires late | Expired record still readable | Always check `expires_at` at token endpoint |
| Early cache eviction | Valid unexpired code disappears | Client may have to restart flow; measure error rates and capacity |
| Asynchronous multi-region replication | Two regions both see code as unredeemed | Strong consistency/claim mechanism or home-region issuer routing |
| Network retry after lost token response | Client unsure whether code was consumed | Never issue tokens twice for the code; guide user to restart flow |
| 30–60 second clock skew | Code rejected early or lives longer | Sync clocks, measure drift; avoid excessive leeway |
| GC deletes redeemed codes immediately | Hard to detect replay and trace issuance | Keep tombstones/references with suitable retention |
| Weak token endpoint rate limits | Brute force or flooding | CSPRNG codes, rate limits, auditing, generic errors |

**Cache TTL is not necessarily the entire lifetime policy.** For example, Redis `EXPIRE` removes a key after 120 seconds, yet if consumption is recorded in another database or replication lags, the application must clarify **which source of truth** governs code validity.

### How long should redeemed/expired codes remain in the database?

There are three potentially competing goals:

1. **Runtime security:** never accept after `expires_at` or after redemption.
2. **Replay detection:** know which code was resubmitted and which tokens were previously issued.
3. **Privacy/retention:** avoid holding sensitive identifiers/metadata indefinitely.

The common solution is to **retain bounded references/tombstones and audit metadata**, while never allowing re-exchange. Retention periods depend on investigation needs, laws/policies, and data volume; **there is no universal standard "keep codes for 30 days."**

## 15. Choosing a TTL that is both secure and usable

If the code lifetime is too long, an attacker holding a leaked code has more time to exploit it, especially if PKCE/redirect binding is flawed or the verifier leaked. If too short, legitimate clients may expire during browser redirects, mobile cold starts, reverse proxies, heavy load, or flaky networks.

Reference benchmarks **for architectural evaluation only**:

| Code TTL | Context to consider | Trade-off |
|---|---|---|
| **30 seconds** | Systems with very fast callbacks/exchanges and stable infrastructure | Higher UX risk on slow mobile networks / cold starts |
| **60–120 seconds** | Many responsive web/BFF flows | Need to measure tail latency and high-load behavior |
| **3–5 minutes** | Redirects across apps/devices or noticeable latency | Wider exposure window, still under recommended ceiling |
| **10 minutes** | **Recommended maximum** per RFC 6749 | Not an optimal default; reduce when feasible |
| **Over 10 minutes** | Needs explicit justification for exceeding recommended cap | Wide exploitation window; revisit flow/architecture |

**Do not use user MFA/consent duration to justify inflating code TTL.** A user can spend 5 minutes on MFA **before a code even exists**; the code can still be issued with a 90-second TTL **after** login completes.

### Data to guide TTL selection

- Real **code issued → callback received → token request** latency, segmented by browser/mobile, geography, and app cold start.
- `p95`/`p99` exchange latency (via metrics, never logging raw codes).
- Rate of `invalid_grant` from **expired** codes separated from reuse, redirect mismatch, and PKCE mismatch.
- Client callback processing time, network retries, and AS congestion.
- Sensitivity of scopes/audiences the grant can bestow.
- Compensating defenses: PKCE S256, client authentication, strict redirects, logging hygiene, code entropy, rate limits.

Proper optimization means **reducing architectural latency and keeping code TTL tight**, rather than lengthening expiry to mask an implementation bug.

## 16. Comparing with access token and refresh token lifetimes

| Lifetime type | Starts when | Expiration/rejection mechanism | Why it differs from code TTL |
|---|---|---|---|
| **Authorization code lifetime** | When AS issues the code | Fast expiry + single-use + bindings + policy | Temporary grant traversing front-channel |
| **Access token lifetime** | When AS issues the access token | `exp`, introspection/denylist, or profile state | Token calling APIs; limits breach impact |
| **Refresh token lifetime** | When AS issues the refresh token | AS grant state, absolute/inactivity expiry, rotation/revocation | Ongoing session credential with separate policy |
| **ID token validity** | When OP issues the ID token | OIDC client checks timestamps/signature/issuer/audience | For user authentication at client, not API authorization |
| **User login/SSO session** | When session is created | Cookie/session timeout, logout, reauthentication | Session can outlive codes |
| **Consent/authorization grant** | When AS approves the grant | Policy, user revocation, scope changes | Grant does not make codes multi-use credentials |
| **PKCE transaction context** | When client initiates request | Client timeout, callback, state consumption | Can exist **before the code is issued** |

For example, a user finishes authenticating and code **K** is issued with a 120-second TTL. The client exchanges K for access token **AT1** with `expires_in=600` and refresh token **RT1** per policy. After 120 seconds K expires (or earlier upon consumption), yet **AT1 is not invalidated simply because K expired**. Nor is RT1 **replaced by "refreshing K."**

**A previously issued code detected under reuse** is a special case: RFC 6749 recommends the AS revoke tokens issued from that code when possible, whereas normal code expiration does not revoke previously issued tokens.

## 17. Client experience when a code expires or a response is lost

### Browser reload / back button

A user hits reload on a callback URL containing `code=K` after the app already exchanged it successfully. If the controller/SDK retries the token request with K, a compliant AS rejects it. The app should:

- Process the callback once using explicit transaction state.
- After successful exchange, **redirect to a clean URL** and establish the application session.
- If the user reloads an old callback, display an appropriate state or redirect safely, **never replaying the code**.
- When a fresh login is truly needed, start a **new authorization flow with fresh `state` and PKCE verifier**.

### Token response lost on the network

The AS may have consumed the code and committed tokens, yet the connection drops before the client reads the response. The client cannot redeem K a second time. That is an intentional trade-off of single-use codes.

**Do not use unsafe workarounds:** "if a request fails, the AS lets the code be used twice for 30 seconds." If special resilience is required, retry/idempotency must be cleanly designed by the AS within policy without issuing two sets of tokens improperly. For most clients, **prompting the user to restart the flow** is the cleanest correct path.

### Mobile app cold start or universal link

On mobile devices, when the browser switches back to the app, the OS may need to launch the process from cold start. The app must preserve transaction context/verifier securely enough to receive the callback; if the callback arrives past expiry, the client **must not try to extend the code from the app side**. Improve latency and pick a TTL backed by measured telemetry.

### Multiple tabs or parallel flows

Each flow has its own **state, verifier, issuer, redirect, and deadline**. Never store a single global `currentCodeVerifier` that gets overwritten between two tabs, causing codes to fail exchange or risking transaction confusion.

## 18. Protecting URLs, logs, and lifetime auditing

Even a short-lived code can be copied from URLs/telemetry, so **every place it appears** must be restricted.

### Transmission and logging principles

- HTTPS callbacks and `Referrer-Policy: no-referrer`, `Cache-Control: no-store` on sensitive pages.
- Never log raw `code`, `state`, `code_verifier`, `Authorization` headers, access/refresh tokens, or client secrets.
- At CDNs/gateways/reverse proxies, prefer route templates like `/auth/callback` over raw request URIs containing queries.
- Never load analytics/tag managers before cleaning the callback URL.
- Never put codes into new queries, exception messages, support tickets, screenshots, clipboards, or crash reports.
- Send access tokens only to intended APIs via supported mechanisms; send refresh tokens only to the AS token endpoint.

### Event taxonomy for monitoring

| Event | Emitted at | Safe fields to include |
|---|---|---|
| `authorization.code.issued` | AS | `code_ref`, client ID, issuer, grant ref, `issued_at`, `expires_at`, policy version |
| `authorization.code.redeemed` | AS | `code_ref`, `redeemed_at`, latency, outcome, client, method |
| `authorization.code.rejected` | AS | `code_ref` if safely identified, reason enum, time, client ref |
| `authorization.code.reused` | AS | Code ref, token issuance ref, incident/correlation ID |
| `authorization.code.expired` | AS/metrics | Count by client/issuer, time; distinguish GC from expiry hit |
| `token.issued` | AS | Client, audience, granted scopes, token reference, TTL, grant ref |

**Never use raw `code` as `event_id`.** An AS-generated reference or controlled HMAC links issuance → redemption → replay investigation without storing plaintext secrets.

### Operational metrics

- **Code redemption success rate** by client/flow/region, separating authorization-denied, expired, and invalid credentials.
- **Code redemption latency**: `redeemed_at - issued_at` for successful codes, across p50/p95/p99.
- **Expired-code rejection rate** and time-to-redeem distribution near the deadline.
- **Reuse detection rate**: distinguishing browser reloads, duplicate client requests, and suspected abuse.
- **No-PKCE/downgrade rejections**, wrong-client/redirect/issuer rejections.
- **Audit coverage and event ingestion delay** to ensure no blind spots exist.

A post-deploy spike in `invalid_grant` may stem from clients sending the wrong redirect or verifier, **not necessarily too short a TTL**. Internal protected reason codes prevent blindly raising TTLs by mistake.

## 19. Case study: unexpired yet used — and unused yet expired

Application `orders-web` uses Authorization Code + PKCE S256 with AS `https://auth.example.test`, scope `orders:read`, Resource Server `https://orders-api.example.test`. The AS sets **code TTL = 120 seconds**.

| UTC | Action | State of K1 | Outcome |
|---|---|---|---|
| 10:00:00 | User finishes login and AS issues K1 | ISSUED, expires 10:02:00 | Code eligible for exchange |
| 10:00:10 | Browser receives callback K1, client verifies state | ISSUED | No token issued yet |
| 10:00:11 | Client POSTs K1 + verifier V1 | REDEEMED if all checks pass | AS issues AT1 per grant |
| 10:00:12 | Attacker reads callback log and submits K1 | REDEEMED, **still before expiry** | **Reject**, log reuse signal |
| 10:02:00 | K1's deadline | K1 already REDEEMED | Does not auto-expire AT1 |
| 10:03:00 | Client tries reusing K1 because AT1 refresh failed | REDEEMED/expired | **Reject**; refreshing needs RT or new flow |

Suppose another authorization transaction issues **K2 at 10:05:00**, the client stalls on the network, and **fails to exchange before 10:07:00**:

| UTC | Action | State of K2 | Outcome |
|---|---|---|---|
| 10:05:00 | AS issues K2, expires 10:07:00 | ISSUED | Unused |
| 10:06:59 | Client submits K2 with right verifier | ISSUED before expiry | Can succeed if all conditions pass |
| 10:07:00 | Token endpoint receives K2 for the first time | EXPIRED | **Reject** |
| 10:07:30 | Client retries K2, asking for "30s extension" | EXPIRED | **Reject**; new flow |

**Three lessons from this scenario:**

1. **Single-use and expiry are two independent conditions**.
2. Code expiration **does not** expire access tokens already issued from a valid exchange. Abnormal reuse, however, can trigger investigation/revocation per RFC.
3. The client must **handle expired codes with a new authorization transaction**, never extending `expires_at` on retry.

### What if an attacker has only K1?

If K1 has not been exchanged yet, and the attacker steals only the code **without the PKCE verifier**, a compliant AS must reject the attacker's exchange. If the attacker holds **both code and verifier**, short lifetimes and single-use narrow the window, yet do not replace protecting the browser/device or confidential-client credentials.

## 20. Lifetime and single-use test matrix

| Test | Condition | Expected outcome |
|---|---|---|
| **T1 — Issuance time** | Login takes 5 minutes before AS issues code | Code TTL measured **from issuance**, not login start |
| **T2 — Before expiry** | `now=expires_at-1ms`, code unused/bindings valid | Exchange succeeds |
| **T3 — At expiry** | `now=expires_at` | **Reject** |
| **T4 — After expiry** | `now=expires_at+1ms` | **Reject** |
| **T5 — Single-use** | Exchange K successfully, then reuse before expiry | AS rejects second attempt |
| **T6 — Parallel redemption** | Two concurrent requests exchange same code on two nodes | At most one token issuance succeeds |
| **T7 — Missing PKCE verifier** | Code has S256 challenge, request omits verifier | Reject |
| **T8 — Wrong verifier** | Verifier from another transaction | Reject; never fall back to `plain` |
| **T9 — PKCE downgrade** | Code lacks challenge, client sends verifier in PKCE-capable deployment | Reject per RFC 9700 |
| **T10 — Wrong client** | Client B exchanges Client A's code | Reject |
| **T11 — Wrong redirect** | `redirect_uri` mismatches binding | Reject |
| **T12 — Unknown issuer** | Exchange code at another AS | Reject; client never sends verifier to foreign issuer |
| **T13 — Grant revoked** | Code unexpired, yet grant cancelled | Reject per policy |
| **T14 — Cleanup job delay** | Expired code record still present in DB | Endpoint still rejects |
| **T15 — Cache eviction** | Unexpired code state lost | Never issue wrong token; client handles error flow |
| **T16 — Clock skew** | Nodes have drift in test environment | Report error/alert properly; no unchecked leeway |
| **T17 — Lost token response** | AS committed, response dropped | Do not issue tokens a second time for same code |
| **T18 — Browser callback reload** | Reload URL carrying already-exchanged code | Client does not replay infinitely; transitions safely |
| **T19 — Multi-tab** | Two parallel flows with two states/verifiers | Each code gets its matching verifier, no overwrite |
| **T20 — Reuse audit** | Redeemed code resubmitted | Emits trace and evaluates revoking issued tokens |
| **T21 — Log privacy** | Synthetic canary code passes CDN/gateway/app | Zero raw codes/verifiers/tokens in logs/analytics |
| **T22 — Access token lifetime** | Code K expires after AT issuance | AT still follows its own TTL/state, independent of code |
| **T23 — Invalid response** | Token endpoint returns `invalid_grant` | Does not leak other clients' codes or grant details |
| **T24 — TTL policy** | Configured code TTL exceeds recommended ceiling | Policy/config review warns or blocks per org decision |

**Test using simulated clocks and staging credentials** to actively probe boundaries without waiting for wall-clock time; never put real production codes/tokens into reports. For concurrency tests, run across multiple AS instances if production is multi-node.

## 21. Misconceptions to avoid

**"Authorization codes default to a 10-minute lifetime and must be 10 minutes."** False. RFC 6749 requires **short expiration** and **recommends a maximum of 10 minutes**. Choosing the exact duration is an AS decision based on risk and operations.

**"User spent 7 minutes on MFA, so the code is nearly expired."** Not by default. Codes are normally issued **only after** authorization completes. Transaction/login timeout is a separate policy.

**"As long as a code hasn't expired, it can be exchanged multiple times."** False. Codes must be **single-use**, and the AS must reject subsequent exchanges.

**"A JWT authorization code with `exp` is enough; no state is needed."** False. `exp` does not stop the same code from being reused multiple times before expiry. Consistent single-use enforcement is required.

**"The client should retry the code whenever a token request times out."** Dangerous. The AS may have already consumed the code; retrying may look like reuse. Handle transaction state properly and initiate a new flow when needed.

**"Once the code expires, already-issued access tokens must also expire."** False. Issued tokens have their own lifecycle; the exception is when the AS actively revokes them due to reuse, grant changes, or security policy.

**"Short code lifetimes replace PKCE."** False. An attacker can redeem a leaked code in seconds if the AS lacks proper bindings. You still need PKCE S256, client/redirect binding, issuer, state, and single-use.

**"Deleting expired codes from the DB is enough."** False. Async cleanup can lag; the token endpoint must enforce deadlines and status at exchange time.

**"The app can extend the code itself to avoid inconveniencing users."** False. The AS governs code validity. Clients must never modify lifetimes; when expired, start a new authorization transaction.

## 22. Authorization code lifetime implementation checklist

1. **Issue unpredictable codes using CSPRNG** with adequate entropy and length; no readable sensitive data inside.
2. **Set `issued_at` and `expires_at` when the code is issued**, not when the user starts logging in.
3. **Use a short TTL suited to your threat model**; recognize RFC 6749's 10-minute ceiling as **RECOMMENDED**, not a mandatory default.
4. **Never extend expiry on requests/retries**, avoiding sliding lifetimes.
5. **Token endpoint explicitly checks `now < expires_at`**, never relying solely on cleanup jobs or Redis TTLs.
6. **Codes must be single-use**; `REDEEMED` never reverts to `ISSUED`.
7. **Consume codes atomically** across all AS nodes, protecting against races and dropped responses.
8. **Bind codes to exact client ID, redirect URI, issuer, and transaction**, rejecting codes from other clients/issuers.
9. **Enforce PKCE S256 verification** when required by flow; block missing verifiers, downgrades, and challenge mismatches.
10. **Authenticate confidential clients at the token endpoint** per registration; PKCE does not replace client auth.
11. **Before issuance, verify grant, scope/audience, and policy**; an unexpired code never authorizes exceeding permissions.
12. **Reject expired/used/misbound codes with standard OAuth errors**, avoiding leaking code state to attackers.
13. **When reuse is detected**, log a safe audit event and evaluate revoking issued tokens per RFC 6749 recommendation.
14. **Never log raw codes, verifiers, tokens, or sensitive headers**; clean callbacks, set `no-referrer`/`no-store`, and inspect edge/proxy/APM pipelines.
15. **Retain controlled code references/tombstones** for replay detection without keeping raw codes indefinitely.
16. **Synchronize clocks and distributed consistency**, accounting for caches, multi-region, failover, and durable state.
17. **Measure issued→redeemed latency p95/p99**, separating expiry from wrong redirect/PKCE/reuse rather than blindly increasing TTLs.
18. **Test boundaries**, concurrency, callback reloads, multi-tab, dropped responses, and codes after grant revocation.
19. **Distinguish code lifetimes from access/refresh/ID tokens**, user sessions, consent, and PKCE transaction contexts.
20. **When a code expires**, the client starts a new authorization transaction with a new `state` and verifier; never use old codes to refresh tokens.

**Conclusion:** an authorization code exists for a **brief window immediately after AS issuance**, yet may be redeemed **only once** and must stay bound to the right **client, redirect URI, PKCE, and authorization grant**. **Short TTLs, strict expiration, atomic redemption, and URL/log protection** reinforce each other. This minimizes how long an attacker can abuse an exposed code without conflating codes with access/refresh tokens or login sessions.

### Reference standards

- [RFC 6749 — OAuth 2.0 Authorization Framework, Section 4.1.2](https://www.rfc-editor.org/rfc/rfc6749#section-4.1.2): short lifetime, 10-minute recommended ceiling, single-use, and reuse handling.
- [RFC 6749 — Section 4.1.3, Access Token Request](https://www.rfc-editor.org/rfc/rfc6749#section-4.1.3): token endpoint validation of code, client, and redirect URI.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): `code_challenge`/`code_verifier` and `S256`.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): authorization response security, PKCE downgrades, and token lifecycle.
- [RFC 9207 — Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): issuer binding and preventing AS mix-up.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): external user agents and redirects for mobile/desktop.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): access tokens differ from codes and require separate protection.
- [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009) and [RFC 7662 — Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): controlling issued tokens.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens and timestamp claims.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): OIDC code flow, ID tokens, and token responses.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): preventing code leaks, weak redirects, replay, and common OAuth flaws.
