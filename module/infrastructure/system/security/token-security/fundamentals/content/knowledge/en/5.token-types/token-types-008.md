# One-time tokens: tokens usable only once

In application security, there are operations that must not be repeated simply by resending a previously valid secret. Examples include password reset links, email verification codes, email login links, or authorization codes in OAuth 2.0. Proofs used for these operations are commonly called **one-time tokens**.

The meaning of a one-time token lies not in how the token string looks, but in its **usage rules**: the token is accepted to perform **one permitted state transition**, for the right purpose, for the right target, within its validity period; subsequent uses must be rejected. To enforce that rule, systems typically require server-side usage state and an **atomic** mark-as-used operation.

This lesson belongs to the **Token types** group of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It connects one-time tokens to the trust model among client, authorization server, and resource server; distinguishes JWT and opaque tokens, access tokens and refresh tokens; and explains issuance, verification, storage, revocation, as well as defending against token theft or replay in OAuth 2.0/OIDC authentication and authorization flows.

## 1. What is a one-time token?

A **one-time token** is a security credential issued for a **specific purpose** that can be accepted at most **once** under the rules of the issuer/consumer. After one successful consumption, the token can no longer initiate another action.

Examples:

- A password reset link can only be completed once.
- An email verification code is only accepted for the address requested to be verified.
- An organization invitation code can only be used the specified number of times, if it is a *single-use* invite.
- An **authorization code** in OAuth 2.0 can only be exchanged for tokens once and must be bound to the client and flow conditions.
- A short-lived OTP code is only accepted for one authentication event, with anti-replay controls.

The word **one-time** does not mean the token *deletes itself upon reading* or *is automatically single-use because it is a JWT*. Token format and consumption policy are two distinct dimensions.

### 1.1. Distinguishing from commonly confused properties

| Concept | Meaning | Does it guarantee single-use? |
| --- | --- | --- |
| **Short-lived** | Token expires after a short time | **Not yet**. Within 5 valid minutes, the same token can be sent multiple times |
| **One-time** | One successful consumption, then subsequent attempts rejected | **Yes**, if implemented with reliable state/atomic checks |
| **Single-purpose** | Token is usable only for one type of action | **Not yet**. Can still be replayed for that same purpose |
| **Bound token** | Token attached to a client, device, session, or key | **Not yet**. Can be used multiple times by the legitimate holder |
| **JWT** | Token format holding claims, optionally signed | **Not yet**. Signatures do not record consumption state |
| **Opaque token** | String carrying no directly interpretable claim structure for the recipient | **Not yet**, though easy to use as a server-side state lookup key |
| **Idempotency key** | Identifies a request so duplicates are handled consistently | **Not synonymous**. May return the prior result for the same request rather than granting fresh authority |

For example, a bearer access token with `exp` in 10 minutes is normally **used multiple times** to call APIs during those 10 minutes. To limit stolen tokens, reducing `exp` alone does not create single-use semantics. Conversely, a transaction confirmation code can be issued with a 3-minute lifetime **and** forced to be consumed only once.

## 2. Common use cases

| Scenario | What does the token represent? | Recommended binding conditions | Outcome of valid consumption |
| --- | --- | --- | --- |
| **Password reset** | Right to execute password reset for a specific account | Account, purpose `PASSWORD_RESET`, short lifetime, request version | Change password and invalidate reset code |
| **Email verification** | Right to prove the recipient controls the target mailbox during verification | User, target email address, purpose `EMAIL_VERIFY` | Mark exact email address as verified |
| **Magic link** | Right to complete a passwordless login step | Principal/target address, client, flow, and specific login request | Create login session per policy |
| **Invitation** | Right for a subject to accept an invitation | Invite ID, organization, maximum role, recipient, expiry | Accept invitation once |
| **Transaction approval** | Right to confirm a specific transaction | Transaction ID, amount/recipient, approver, timestamp | Transition transaction state once |
| **OAuth authorization code** | Right to exchange grant code for tokens at authorization server | Client, redirect URI, PKCE, granted permissions, timestamp | Exchange code once at token endpoint |

These flows differ in **who issues**, **who consumes**, **what the user is proving**, and **which actions are permitted**. Never create a generic token type and accept it across every endpoint just because it has not expired.

## 3. Lifecycle of a one-time token

Reference lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Issued: Issued
    Issued --> Consumed: Valid request + atomic consumption
    Issued --> Expired: Lifetime elapsed
    Issued --> Revoked: Revoked/superseded
    Consumed --> [*]
    Expired --> [*]
    Revoked --> [*]
```

Meaningful states:

1. **Issued:** generate a sufficiently unpredictable secret; save a record containing purpose, subject, expiration, and required bindings.
2. **Presented:** client sends the token to the corresponding endpoint over HTTPS; server treats the token as untrusted input until validated.
3. **Validated:** verify the token exists, matches purpose, target, client/session if required, is unexpired, unrevoked, and unused.
4. **Consumed:** upon meeting conditions, the server executes an **atomic state transition** so concurrent requests cannot simultaneously succeed.
5. **Expired/Revoked:** token is no longer valid due to timeout, invalidation, or replacement by a new request per policy.

Distinguish **checked** from **consumed**. Two concurrent requests may both read the token as still valid; without an atomic consumption step, both could execute the action.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant S as Token Service
    participant D as Store with transactions/atomic update

    U->>C: Request password reset
    C->>S: Initiate request
    S->>D: Save digest, purpose, subject, expiry
    S-->>U: Send link via allowed channel
    U->>C: Open link and confirm new password
    C->>S: POST token + new password
    S->>D: Consume token via conditional UPDATE
    alt Exactly one request wins consumption
        D-->>S: 1 valid row
        S->>D: Update password in same transaction
        D-->>S: Success, commit
        S-->>C: Completed
    else Token already used/expired/wrong purpose
        D-->>S: 0 rows
        S-->>C: Reject safely
    end
```

In the diagram, consumption and password change **must be coordinated within the same transaction** when using the same database. If the business update step fails, the transaction must roll back the consumption marker as well; otherwise, the user loses the code while the action never completed.

## 4. Designing a secure single-use token

### 4.1. Generating high-entropy secrets

For long-token links, generate random tokens using a **cryptographically secure pseudorandom number generator (CSPRNG)**, such as 32 bytes (256 bits) encoded in Base64URL. Never use sequential values, current timestamps, predictable UUIDs, `Math.random()`, or strings constructed from email/user ID as secrets.

Java illustration:

```java
import java.security.SecureRandom;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class OneTimeSecrets {
    private static final SecureRandom RANDOM = new SecureRandom();

    public static String generate() {
        byte[] bytes = new byte[32]; // 256 random bits
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }

    public static byte[] digest(String token) throws Exception {
        // Only appropriate for high-entropy random secrets.
        return MessageDigest.getInstance("SHA-256")
                .digest(token.getBytes(StandardCharsets.US_ASCII));
    }
}
```

A 32-byte random token does not need to embed email, tenant, role, or password. The server holds the corresponding **metadata** in trusted storage. Base64URL encoding only makes transmitting the token convenient; **it is not security encryption**.

**Six-digit OTPs are a different case:** the value space is small and easy to brute-force. Even when using a CSPRNG to generate OTPs, the server must enforce short lifetimes, attempt limits, rate limiting per account/session/IP as appropriate, and anti-replay controls. Do not take a plain SHA-256 of a six-digit OTP assuming a leaked hash table cannot be reversed by exhausting all values; consider storing verification values via HMAC with a protected server key or a standardized mechanism. Both the HMAC key and online attempt rate need protection.

### 4.2. Storing tokens to reduce impact upon data exposure

For high-entropy random tokens, a common approach is storing only the **SHA-256 digest** of the token in the database:

```text
Client receives:  random secret token (displayed/sent once)
Database stores:  SHA-256(token) + metadata + consumed_at
Incoming request: digest(presented token) -> lookup record -> evaluate policy
```

If the token table is read without authorization, an attacker cannot immediately recover the original token value from the digest. This relies on the token being genuinely unpredictable. Never write **raw tokens** to logs, traces, crash reports, or audit records.

A reference table:

```sql
CREATE TABLE one_time_tokens (
    id                 UUID PRIMARY KEY,
    token_digest       BYTEA NOT NULL UNIQUE,
    purpose            VARCHAR(40) NOT NULL,
    subject_id         UUID NOT NULL,
    target_identifier  VARCHAR(320),
    client_id          VARCHAR(128),
    resource_id        VARCHAR(128),
    issued_at          TIMESTAMPTZ NOT NULL,
    expires_at         TIMESTAMPTZ NOT NULL,
    consumed_at        TIMESTAMPTZ NULL,
    revoked_at         TIMESTAMPTZ NULL
);
```

This is a PostgreSQL-style illustrative schema. Depending on business requirements, add request version, confirmed transaction, attempt limits, audit fields, and proper indexes. **Do not treat table/field names as a formal standard**; they simply illustrate necessary constraints.

### 4.3. Binding strictly to purpose and target

Even an unused random token must be rejected if sent to the wrong endpoint:

- An `EMAIL_VERIFY` token must not be usable to reset a password.
- A new-email verification token is only valid for **the email address bound at that issuance**; if the user changes the email, the old record must be invalidated or fail validation.
- A transaction A approval token must not work for transaction B, especially if amount or recipient changed.
- A token issued for client A is not automatically proof for client B to log in.
- A token for `tenant-a` must not work for `tenant-b`.

When designing endpoints, pass the purpose **from server-side endpoint configuration** rather than accepting a client-supplied `purpose` parameter that relaxes constraints. For mutable transactions, bind the token to a **transaction version or digest of the data to be approved**.

## 5. Guaranteeing single-use via atomic operations

This is the heart of one-time tokens. Easy-to-break code pattern:

```java
// WRONG: two parallel requests can both observe consumedAt == null.
OneTimeToken record = repository.findByDigest(digest);
if (record.getConsumedAt() == null && notExpired(record)) {
    performSensitiveAction();
    record.setConsumedAt(now);
    repository.save(record);
}
```

The bug is a **check-then-act race**: checking and writing state sit in two separate steps. In a multi-instance cluster, `synchronized` inside one JVM cannot stop another instance from processing the same token either.

### 5.1. Conditional update in the database

PostgreSQL example using a conditional update statement:

```sql
UPDATE one_time_tokens
SET consumed_at = CURRENT_TIMESTAMP
WHERE token_digest = :digest
  AND purpose = 'PASSWORD_RESET'
  AND subject_id = :expected_subject_id
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
RETURNING id, subject_id;
```

**Only one request** can transition a row from `consumed_at IS NULL` to used; competing requests receive **0 rows**. Always check the returned row count before executing business side effects.

Example flow when **tokens and accounts live in the same database**:

```text
BEGIN TRANSACTION
  1. Validate input format and compute token digest.
  2. UPDATE token ... WHERE unused/unexpired/right purpose
     RETURNING record.
  3. If 0 rows: ROLLBACK and reject.
  4. Verify metadata, permissions, and account status remain valid.
  5. Update account with conditional operation.
  6. If business update fails: ROLLBACK.
COMMIT
```

Conditions **must be evaluated before commit** and consumption must be tied to the exact action. For operations spanning separate services or databases, a single SQL transaction cannot cover the whole system: design idempotency, intermediate processing states, outbox/saga patterns, or equivalent business mechanisms to avoid consuming a token while the action remains incomplete.

### 5.2. Using Redis or distributed caches

Redis can store token state with a TTL, yet a separate "`GET` to check, then `DEL`" pattern is **not atomic**. An atomic primitive is required, such as a Lua script or equivalent mechanism checking conditions and updating state in a single step. If deleting a token via `GETDEL`, purpose, target, expiration, and downstream business mutations still require handling; successfully deleting from cache **does not automatically create a transaction** with the business database.

If TTL expiration causes a record to disappear, the outcome must be rejection. If the system allows replaying codes across multiple datacenters, verify the state store's actual consistency/race semantics; an asynchronously replicated cache may fail the "only one request wins" guarantee across regions.

## 6. Opaque tokens, JWTs, and single-use state

**One-time** is a usage policy, not a token structure.

| Design | Strengths | Caveats |
| --- | --- | --- |
| **Opaque random token + server-side record** | Easy to look up purpose, state, revocation, and consume atomically | Requires an available and consistent state store |
| **JWT with `jti` and short lifetime** | JWT can prove claims integrity, carry issuer/audience/purpose | **Must still store/check used `jti`** to block replay; signature and `exp` are not enough |
| **Short OTP** | Convenient for manual entry | Low entropy: needs rate limits, verification lock/attempt caps, anti-replay |
| **Token bound to a key/device** | Restricts parties lacking the key from using the token | Does not guarantee one-time; still needs consumption policy and proof checks |

An illustrative one-time JWT might contain:

```json
{
  "iss": "https://auth.example.test",
  "aud": "account-service",
  "sub": "user-123",
  "purpose": "EMAIL_VERIFY",
  "jti": "unpredictable-unique-token-id",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456600
}
```

This is **only an illustrative payload**, not a signed JWT. `purpose` is an application-defined claim; `jti` is the token identifier. The service must verify **signature, algorithm, key from trusted issuer, `iss`, `aud`, `exp`/`nbf`, and business bindings**, then check that `jti` is unused and **consume it atomically**. Adding `jti` alone does not stop replay.

For tasks needing only a lookup secret, random opaque tokens are usually simpler than JWTs: no metadata needs to be exposed in a payload and consumption state is direct. For standard protocol flows like OAuth 2.0, follow protocol structures/conditions rather than substituting homegrown tokens arbitrarily.

## 7. OAuth 2.0 authorization code as a key example

An **authorization code** is a temporary code issued by an authorization server for a client to exchange for tokens at the **token endpoint**. Per OAuth 2.0, authorization codes must be short-lived, **single-use**, and bound to the client and matching redirect URI.

In the authorization code flow with **PKCE**, the client generates a secret `code_verifier` per flow, sends `code_challenge` at the start, and presents `code_verifier` when exchanging the code. The authorization server verifies their relationship, preventing an attacker who intercepts only the authorization code from easily exchanging it for tokens.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: /authorize (client_id, redirect_uri, code_challenge, state)
    AS-->>C: Authorization code (via redirect)
    C->>AS: POST /token (code, code_verifier, client authentication if applicable)
    AS->>AS: Verify client, redirect, PKCE, expiry, and unused code
    AS->>AS: Consume code atomically
    AS-->>C: Access token (and other tokens if issued)
    C->>RS: Call API using access token
    RS-->>C: Response per audience/scope/permissions
    C->>AS: Attempt to re-exchange same authorization code
    AS-->>C: Reject already-used code
```

Points to distinguish:

- **Authorization code:** one-time credential to exchange for tokens at the AS; must not be used to call resource servers.
- **Access token:** typically permits multiple requests to RSs during its validity window, per scope and audience; not inherently single-use.
- **Refresh token:** used to request new access tokens. When **refresh token rotation** is enabled, each successful refresh issues a new refresh token and invalidates the old one; the issuer can detect **reuse** of an old refresh token and act on the token chain per policy.
- **ID token (OIDC):** authentication proof for the client/Relying Party; it does not become a one-time code and must not substitute for an access token at an API.

Single-use enforcement for authorization codes is controlled by the AS. When repeated code usage is detected, the AS must follow protocol security rules; do not assume a reused code alone identifies which party is the attacker.

### 7.1. Is refresh token rotation like a one-time token?

There is similarity: the old refresh token **cannot be used again** after a successful exchange under rotation. Yet management also covers **token families**, reuse detection, client binding, network error handling, and revocation policies. Therefore do not assume every refresh token is single-use; this depends on the AS design. Flows for public clients need refresh token protections aligned with standards and system capabilities.

## 8. OTP and one-time tokens: similarities and differences

An **OTP** (*one-time password*) is a type of single-use authentication proof, typically with a small value space so users can type it manually. By contrast, a password reset link token can be dozens of characters long with high entropy.

| Property | Long random link token | Short numeric OTP |
| --- | --- | --- |
| Usage | User clicks link or client auto-fills token | User reads and types code |
| Length/entropy | Can use 128–256 random bits | Usually only a few digits, substantially lower unpredictability |
| Verification | Digest lookup + purpose/expiry/state | Verify code against challenge with brute-force/replay protection |
| Prominent risks | URL/log leaks, link scanners, phishing, misaddressed emails | Brute force, phishing, SIM swap if SMS, replay |
| Required protections | HTTPS, TTL, single-use, no token leaks, purpose binding | All applicable conditions + attempt limits/rate limiting and secure key handling |

With **TOTP** (time-based codes, RFC 6238), the same code can be computed within a time step and servers normally have an acceptance window to tolerate clock skew. Therefore, **checking the TOTP formula is not enough to block replay**: the verifier must track accepted time steps/codes for the authenticator and reject reuse within the acceptance window. With **HOTP** (RFC 4226), the verifier manages the counter and must prevent re-accepting an already-consumed code.

OTPs do not inherently prevent phishing; an attacker can trick a user into typing an OTP into a fake page and forward it. When phishing-resistant authentication or high assurance is required, consider mechanisms like WebAuthn/passkeys per policy instead of assuming "single-use" means "safe against all forms of theft."

## 9. Password reset: an end-to-end example

Suppose a user forgets their account password. A risk-reducing flow should include:

1. **Request:** user enters email. Server returns a neutral message without revealing whether the account exists; apply reasonable rate limits to this endpoint.
2. **Issuance:** if the account is eligible, generate a CSPRNG token with sufficient entropy, short TTL (e.g., 10–15 minutes per policy), purpose `PASSWORD_RESET`, bound to the user and optionally the current request version. Save digest, send token to the verified channel.
3. **Opening the link:** user opens the reset page over HTTPS. **GET to render the form does not consume the token**, preventing email scanners or preview features from invalidating the token before the user acts.
4. **Confirmation:** user submits token and new password via **POST**. Server verifies unexpired token, right purpose, unused/unrevoked status, password policy, and account bindings.
5. **Consumption and update:** server marks the token consumed atomically and updates the **password hash** in the same transaction; never store plaintext passwords.
6. **Post-processing:** consider invalidating other reset tokens, sending a security event notice to the proper channel, and evaluating revocation of existing sessions/refresh tokens per risk and policy. Password reset **does not automatically grant a logged-in session** to the client unless explicitly specified by design.

Example link:

```text
https://account.example.test/reset-password?token=<high-entropy-secret>
```

In practice, tokens in URLs can leak via access logs, browser history, analytics tools, referrers, or browser extensions. Mitigations include loading only necessary resources on the page, setting `Referrer-Policy: no-referrer`, avoiding analytics/third-party scripts on the token-receiving page, not logging queries containing secrets, and not putting tokens in external redirect URLs. Alternative token-passing patterns (such as moving from URL into page state and removing from the address bar) can fit frontend/backend designs; **never treat hiding from the address bar as the sole security measure**.

The reset route must not accept an arbitrary `redirect_uri`/`next` parameter to forward tokens or users to attacker-controlled domains. If redirecting is needed, allow only controlled destinations.

### 9.1. Email link scanners

Anti-spam services and email previewers sometimes **pre-fetch URLs** to check safety. If a reset/verify endpoint consumes the token immediately upon receiving a GET request, a bot can burn the token before the user does. Better practice:

- GET only renders a safe confirmation page without performing sensitive actions.
- POST expresses the actual confirmation action; enforce appropriate CSRF/session checks if session cookies are used.
- The token is consumed when the backend accepts the business-bound action; do not rely on user-agent strings to distinguish bots from humans.

For email verification, one-click confirmation may be desired; if link scanners exist in the environment, use an intermediate page requiring an explicit user action before completing. This balances UX and single-use guarantees.

## 10. Risks and mitigations

| Risk | Scenario | Mitigation |
| --- | --- | --- |
| **Replay** | Attacker resends token after one request succeeded | Atomic consume, mark as used, enforce across all nodes |
| **Race condition** | Two requests simultaneously read `unused` and both succeed | Conditional UPDATE or atomic primitive, transaction/conditional update |
| **Token guessing** | Guessing tokens from timestamps or brute-forcing OTPs | High-entropy CSPRNG; OTPs need rate limits, attempt caps, monitoring |
| **Token theft** | Token leaks via logs, URLs, emails, or XSS | HTTPS, token redaction, short TTL, proper storage, restrict third-party content |
| **Cross-purpose use** | Email verification token accepted at reset endpoint | Bind purpose per token; endpoint enforces fixed expected purpose |
| **Cross-user / cross-tenant** | Person A's token affects Account B | Bind user, tenant, target resource; derive data server-side |
| **Stale challenge** | Email, phone, or transaction was changed after issuance | Bind request/resource version; invalidate old tokens upon changes |
| **Link prefetch** | Scanner opens URL before the user | Do not consume on GET; use confirmation page and POST |
| **Session confusion** | Magic login result attaches to wrong session or client | Bind challenge, client/redirect, and login state; verify session |
| **Database leak** | Table storing raw reset tokens accessed without authorization | Store only digests for high-entropy random tokens; protect data and backups |
| **Clock issues** | Nodes have skewed clocks, allowing late acceptance | Use trusted clocks, consistent time source, server-side expiry checks |
| **Failure after consume** | Token marked used yet business operation failed | Single database transaction or state machine/outbox and defined recovery |
| **Account enumeration** | Endpoint reveals whether an email has an account | Neutral responses, rate limiting, and abuse monitoring |
| **OTP phishing** | User enters OTP on a fake page | Bind action/context; use appropriate phishing-resistant methods |

### 10.1. Does single-use block stolen tokens?

Not completely. **If an attacker steals the token first and consumes it before the user does, single-use cannot stop the attacker's first use.** This property only stops reuse after consumption. Therefore, you still need delivery-channel protection, scope restriction, binding to session/subject/transaction where appropriate, anomaly monitoring, and step-up verification for high-risk actions.

With bearer tokens, any party holding the token value can attempt to present it. **Sender-constrained token** mechanisms like mTLS/DPoP can reduce certain leaked-token scenarios, yet **do not automatically turn a token into single-use**. In DPoP, the proof's `jti` handles proof anti-replay within a verification window; that does not mean the access token is restricted to a single request.

## 11. Designing responses and user experience

A solid service handles security states cleanly while helping users finish workflows:

- **Success:** complete once and clearly confirm the action was recorded.
- **Expired token:** instruct the user to initiate a new token via an allowed flow; never auto-extend an old token just because it was presented.
- **Already-used token:** disallow a second operation. Optionally offer a path to create a new request or show completion status after appropriate verification, avoiding account info leakage.
- **Invalid or revoked token:** reject safely. For public endpoints, avoid overly detailed errors that let attackers distinguish accounts or guess challenge states.
- **Two concurrent requests:** only one succeeds; the other must not duplicate effects. For network failures after commit, the app should decide how to recognize completed outcomes without re-accepting the token.

Do not equate **single-use** with **forcing every retry to become an unrecoverable error**. Business state and separate idempotency mechanisms can return appropriate status for repeated requests after completion, but never grant fresh authority from a consumed token.

## 12. Testing single-use semantics and safety

Test both normal flows and concurrency scenarios:

| Test case | Input data | Expected outcome |
| --- | --- | --- |
| Valid use | Right-purpose token, unused, unexpired | Operation succeeds exactly once |
| Reuse after success | Resend same token | Rejected; no second action triggered |
| Two simultaneous requests | Two requests carrying same token to two instances | At most one request wins consumption |
| Exact expiration boundary | `now >= expires_at` | Token invalid |
| Wrong purpose | `EMAIL_VERIFY` token sent to reset endpoint | Action not performed |
| Wrong account/tenant | A's token used for B | Rejected |
| Resource changed | Transaction/challenge changed version | Rejected or re-issuance required per policy |
| Revoked token | `revoked_at` populated | Rejected |
| Link viewed via GET | Scanner opens URL | Token unconsumed, no business state changed |
| Re-issuance | Create new challenge per policy | Old token invalidated if policy allows one active challenge |
| Business step failure | Password update fails inside transaction | Token consumption not committed if in same transaction |
| Continuous invalid OTP guesses | Multiple invalid values | Rate limit/attempt caps enforced |
| Token logging | Request to endpoint with query token | Traces/logs contain no raw token |
| Retry after lost response | Commit succeeded yet client timed out | No second action; safe status UX |
| Reused OAuth code | Client re-exchanges same authorization code | AS rejects per protocol; no additional tokens issued |

For time, inject a `Clock` in tests and test strictly on both sides of the `expires_at` boundary. For concurrency, tests must genuinely run **concurrently across multiple connections/instances** and inspect final database state; sequential unit tests cannot verify atomicity.

## 13. Pre-production checklist

1. **Purpose:** is each token accepted only at its designated endpoint; bound accurately to subject, client, tenant, resource, and challenge?
2. **Entropy:** are secret tokens generated via CSPRNG? For short OTPs, are rate limiting, attempt caps, and anti-replay in place?
3. **Storage:** does storage avoid raw tokens for strong random secrets, and keep tokens out of logs/queries/traces?
4. **Lifetime:** are TTLs defined, server-side expiry enforced, and old tokens revoked upon request changes?
5. **One-time:** is consumption genuinely atomic across concurrent requests/instances? Are business steps and consumption consistent?
6. **Trust boundary:** can tokens be misused across users, tenants, clients, or purposes? Is the API trusting client-asserted claims?
7. **Protocol:** if an OAuth authorization code, are PKCE, client, redirect URI, lifetime, and single-use checked? Are authorization code, access token, refresh token, and ID token clearly separated?
8. **Leak and replay defense:** are HTTPS, URL referrer/third-party content restrictions, log controls, and leak incident plans in place?
9. **Recovery:** when a token is expired, used, or fails after commit, is there a safe and clear way to re-issue or check status?
10. **Testing:** have replay, expiry boundaries, wrong purpose, concurrency, GET scanners, and transaction failures been tested?

## Summary

A **one-time token** is a token granting authority to complete **one explicitly bound action, one single time**, rather than a distinct JWT or opaque token format. Secure design requires **unpredictable secrets, specific purpose and target, short lifetimes, appropriate storage, revocation, and above all atomic consumption**. In OAuth 2.0, authorization codes clearly demonstrate single-use semantics; access tokens are normally reused while refresh tokens are single-use only under mechanisms like rotation. In every case, tokens must be protected before consumption, because a single-use token can still be intercepted and used first by an attacker.

**References:** RFC 6749 (OAuth 2.0 Authorization Framework); RFC 7636 (Proof Key for Code Exchange); RFC 9700 (OAuth 2.0 Security Best Current Practice); RFC 6750 (Bearer Token Usage); RFC 7662 (Token Introspection); RFC 7009 (Token Revocation); RFC 7519 (JWT); RFC 8725 (JWT Best Current Practices); RFC 4226 (HOTP); RFC 6238 (TOTP); OWASP Forgot Password Cheat Sheet and OWASP Authentication Cheat Sheet.
