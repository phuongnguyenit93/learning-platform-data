# Verification tokens for email or password reset

When a user registers an account, the system typically sends a link to verify the email address. When a user forgets their password, the system may send a different link to reset the password. Both links normally carry a **verification token**: a short-lived secret, usable for only one purpose, which must be invalidated after completion.

A common point of confusion is that a verification token **is not an access token**. Someone holding an email verification link does not automatically get to call APIs to read personal data; someone holding a password reset link does not automatically get logged in, view orders, or gain admin privileges. This token permits only **one specific operation** at an endpoint designed to validate it.

In the **Token types** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson situates verification tokens within the security trust model and token lifecycle: issuance, subject/purpose binding, storage, verification, single-use consumption, expiration, revocation, and preventing theft or replay. These principles complement knowledge of JWT, opaque tokens, access/refresh tokens, OAuth 2.0, and OIDC, though email verification / password reset mechanisms **do not need to be implemented with OAuth**.

After this lesson, you will be able to:

- Distinguish **email verification** and **password reset** from login authentication and access token issuance.
- Design unpredictable, single-use tokens with explicit **purpose**, subject, and lifetime.
- Describe the flow of sending email, opening the link, verifying the token, and safely updating state.
- Handle exposed tokens, pre-fetching by email scanners, reuse, expiration, or replacement by new tokens.
- Prevent **account enumeration**, **replay**, **race conditions**, **cross-account token reuse**, and post-reset session management flaws.

## 1. What does a verification token prove?

For **email verification**, the ability to receive and use a token sent to email address X is proof that the person had access to mailbox X **at the time of the operation**, within the limits of email delivery and risks of forwarding/mailbox compromise. It **does not prove legal identity**, does not prove permanent ownership of the email, and does not by itself prove the person is logged into the application.

For **password reset**, the token proves the actor holds a secret deliverable via a registered recovery channel. When the token is valid, the system may permit resetting the password of **the exact account bound to the token**. This is a sensitive operation because it can alter account control, yet it **should not automatically create a login session or access token** unless policy intentionally permits it and risks have been assessed.

Examples:

- The system sends an **email verification** token to `new.user@example.com` after account creation. The token is solely for confirming this address; it must not allow resetting a password.
- The system sends a **password reset** token to the recovery email of account `user-42`. The token is solely for changing `user-42`'s password; it cannot verify a different email or modify account `user-99`.

The permitting condition can be expressed as:

> Allow the operation if **the token exists, matches a trusted record, has the right purpose, matches the right subject/target, is unexpired, unused, unrevoked, and current policy still permits it**.

## 2. Distinguishing verification tokens from other token types

| Token type | Recipient or verifier | Purpose | Must not be used to |
| --- | --- | --- | --- |
| **Email verification token** | Application's email verification endpoint | Confirm access to an email pending verification | Log in, call business APIs, reset password |
| **Password reset token** | Password reset endpoint | Allow changing the password of the bound account | Read profile, grant roles, call APIs as Bearer |
| **Access token** | Resource server/API matching `aud` | Authorize API calls per scopes, claims, and policies | Replace single-use tokens of email verification flows |
| **Refresh token** | Authorization server | Request new access tokens per granted session/grant | Reset password or verify email |
| **ID token (OIDC)** | OIDC client | Convey identity authentication result from OpenID Provider | Send to password reset endpoint as a recovery secret |
| **Session cookie** | Application backend/IdP | Bind browser to a session | Replace verifying a token sent to a new email |

**Token purpose** differs from **token format**: verification tokens are usually **opaque** strings carrying no readable claims. JWTs can be used in an appropriate design, yet a validly signed JWT **does not automatically ensure** the token is single-use, restricted to the right endpoint, or immediately revocable. Whether using JWT or opaque tokens, the backend must enforce purpose and lifecycle bindings.

Here "verification token" refers to **email/password recovery**. Some libraries also call them "email tokens", "confirmation tokens", "reset codes", or "recovery links" under different names; evaluate capabilities and policies rather than inferring privilege levels from names.

## 3. Trust model and participating components

A typical flow includes:

1. **Requester**: a new account, an account owner changing email, or someone initiating a forgot-password request.
2. **Application server**: checks issuance conditions, generates tokens, and manages single-use state.
3. **Database or token store**: stores the token record as a **digest**, along with purpose, target user/email, expiration, and status.
4. **Email delivery provider**: delivers the message containing the link or code to the registered address.
5. **Recipient and client**: uses the link/code via a browser or mobile app.
6. **Verification endpoint**: validates and consumes the token, updating data within an atomic transaction.

```mermaid
flowchart LR
    U[Requester] -->|Request verification / recovery| APP[Application server]
    APP -->|Generate token + store digest| STORE[(Token store)]
    APP -->|Send link/code| MAIL[Email provider]
    MAIL --> BOX[Registered mailbox]
    BOX --> CLIENT[Browser / Mobile]
    CLIENT -->|Present token + specific action| VERIFY[Verification endpoint]
    VERIFY -->|Check purpose, owner, expiry, consumed| STORE
    VERIFY -->|Atomic update| USER[(User / credential store)]
```

Crucial trust boundary: **email is a transport channel for a secret, not an authorization server issuing access tokens**. URLs or codes in emails can be copied, forwarded, opened by scanning tools, or leaked from logs/history. The API must derive permissions from server records, never trusting `userId`/`email`/`purpose` parameters sent alongside by the client.

## 4. Properties of a secure verification token

| Property | Design requirement | Why? |
| --- | --- | --- |
| **Unpredictable** | Generated via CSPRNG with high entropy | Prevents brute-forcing and guessing others' tokens |
| **Unique** | Every issuance is a distinct secret | Avoids sharing keys across accounts or requests |
| **Fixed purpose** | Bind `EMAIL_VERIFY` or `PASSWORD_RESET` server-side | Prevents turning a reset token into an email verification token and vice versa |
| **Subject/target binding** | Bind to `user_id` and email/pending email or appropriate credential version | Prevents using a token to alter another account or email |
| **Time-limited** | `expires_at` checked server-side | Limits the window during which a secret can be abused |
| **Single-use** | On success, status transitions to `consumed` in an atomic transaction | Prevents replay/race conditions |
| **Revocable** | Can be invalidated per user, token type, version, or new request | Handles email changes, successful resets, or suspected exposure |
| **Leak-minimized** | Store digests; limit logs/URLs/Referrer | Database or browser leaks do not easily lead to takeover |

### 4.1. Generating tokens from cryptographic randomness

An easy-to-follow pattern is generating **32 random bytes from a CSPRNG**, equivalent to **256 bits of entropy** assuming the random source meets cryptographic assumptions, then encoding with unpadded Base64URL (typically 43 characters long). This is a suitable example for email link tokens; systems must select entropy per their threat model and platform requirements.

Java example:

```java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class OneTimeToken {
    private static final SecureRandom RANDOM = new SecureRandom();

    public static String generate() {
        byte[] random = new byte[32];
        RANDOM.nextBytes(random);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(random);
    }

    public static byte[] digest(String rawToken)
            throws NoSuchAlgorithmException {
        return MessageDigest.getInstance("SHA-256")
                .digest(rawToken.getBytes(StandardCharsets.US_ASCII));
    }
}
```

**Never use** `Math.random()`, non-cryptographic `Random`, timestamps, emails/user IDs, incremental counters, weak UUIDs without entropy guarantees, or predictable strings as recovery tokens. Tokens must also not be derived by transforming a static password or API key per user.

For sufficiently high-entropy random strings, a **SHA-256 of the token** can be stored for matching without slow password hashes like Argon2id/bcrypt; attackers cannot practically brute-force 256 bits. **HMAC-SHA-256 with a server secret** can be used if the threat model requires extra protection upon database compromise. The HMAC key must be protected and rotated on schedule. **User passwords are a different case:** they must be hashed using a proper password-hashing algorithm such as Argon2id with salt and appropriate cost parameters, never plain SHA-256.

### 4.2. A reference schema

```sql
CREATE TABLE one_time_tokens (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    token_digest BYTEA NOT NULL UNIQUE,
    user_id BIGINT NOT NULL,
    purpose VARCHAR(32) NOT NULL,    -- EMAIL_VERIFY / PASSWORD_RESET
    target_email VARCHAR(320),      -- email to verify, when applicable
    subject_version BIGINT NOT NULL, -- related state version
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    consumed_at TIMESTAMP WITH TIME ZONE,
    revoked_at TIMESTAMP WITH TIME ZONE
);
```

This is an illustrative schema omitting foreign keys, retention policies, and optimal indexes for production systems. `target_email` stores only the email to be verified when needed, not client-supplied identity proof. `subject_version` can represent the **pending-verification email version** or the account's **credential version**; when the underlying info changes, old-version tokens become invalid. Tokens can also be linked to a request/campaign via `request_id`, `purpose`, and an appropriate audit trail.

**Never store raw tokens** in the database, application logs, email-rendering logs, exception traces, analytics, or audit columns. If the system needs to resend emails, assess the risk and prefer **issuing a fresh token** instead of storing plaintext long-term.

## 5. Token lifecycle: from issuance to consumption

A complete lifecycle:

1. **Request:** client sends request over HTTPS; server checks policy, rate limits, target destination, and related conditions.
2. **Creation:** server generates a new token using CSPRNG; computes token digest.
3. **Binding:** creates a record tied to `user_id`, `purpose`, `target_email`/version, and `expires_at`.
4. **Delivery:** sends the raw token **only through the recipient's channel** (email or an approved recovery channel), never returning recovery tokens in public API responses.
5. **Presentation:** user opens the link or types the code; client submits the token to the appropriate endpoint over HTTPS.
6. **Verification:** server computes digest and checks purpose, subject, target, expiration, state, and current policy.
7. **Consumption:** performs the business operation and marks the token consumed within **the same atomic transaction**.
8. **Completion:** updates audit logs, sends necessary notifications; reuses of the token must be rejected, and related tokens may be revoked.
9. **Cleanup:** deletes/expires obsolete records per retention policy, avoiding unnecessary storage of secrets and personal data.

```mermaid
stateDiagram-v2
    [*] --> Issued: CSPRNG + store digest
    Issued --> Presented: Client sends token
    Presented --> Consumed: Valid, atomic update
    Presented --> Rejected: Wrong purpose/owner, expired, used
    Issued --> Expired: Past expires_at
    Issued --> Revoked: Email/credential changed or incident
    Expired --> [*]
    Revoked --> [*]
    Consumed --> [*]
    Rejected --> [*]
```

Lifetimes depend on risk, email latency, and user experience. For instance, a reset token might expire in **10–30 minutes**, while a signup email verification token might last **several hours to a day**; these are **design examples, not standard durations for every system**. Overly long token lifetimes increase risk if a mailbox is compromised; overly short ones frustrate users and increase resends.

## 6. Email verification flow after registration

Suppose a user just registered with `lan@example.com`. The system creates the account in an unverified-email state and generates a token bound to that user, the pending address, and purpose `EMAIL_VERIFY`.

```mermaid
sequenceDiagram
    participant U as User
    participant APP as Application server
    participant DB as Token/User DB
    participant MAIL as Email provider
    U->>APP: Register with email
    APP->>DB: Create user email_unverified + store token digest
    APP->>MAIL: Send verification link (raw token)
    MAIL-->>U: Email containing link
    U->>APP: GET /verify-email?token=... (render page)
    APP-->>U: Confirmation page, token not yet consumed
    U->>APP: POST /verify-email/confirm + token
    APP->>DB: Verify user, target email, purpose, expiry; lock row
    DB-->>APP: Token valid and unused
    APP->>DB: Mark email verified + token consumed in one transaction
    APP-->>U: Verification succeeded
```

**Mandatory checks:**

- `purpose` must be `EMAIL_VERIFY`, rejecting `PASSWORD_RESET`.
- Token must bind to the **exact user and exact pending verification address**; never accept an email typed by the client and grant verification to that email.
- Mark the email verified only if the token is unexpired, unused, unrevoked, and the email/pending-email version still matches.
- If the pending email changed, old tokens cannot verify the new email.
- Having a verified email may gate certain features, yet **does not automatically equate** to a successful login or granting all scopes.

### 6.1. Email verification when changing addresses

When a signed-in account wants to switch from `old@example.com` to `new@example.com`, store a **pending email** until the new address is verified. Do not overwrite the primary email immediately before completing process controls, as that can break recovery paths or create account takeover paths.

For sensitive operations, require **re-authentication** of the user, notify the old email, verify the new address, and enforce appropriate approval/delay policies. If confirmations are sent to both old and new addresses, each token must have its **own purpose and subject/target**, never sharing one token across two channels. Verifying a new email must not silently undermine the safety of existing sessions or old recovery channels.

## 7. Secure password reset flow

Password reset is an **account recovery flow**: the user does not recall their current password but can prove control of a registered recovery channel. Typical flow:

1. Client calls `POST /password-resets` with an account identifier/email. Server enforces rate limits and returns a **generic message**, without revealing whether the account exists.
2. If the account is eligible, server generates a `PASSWORD_RESET` token, saves its digest, binds `user_id` and credential version, and sends the link to the **registered and policy-verified email**.
3. User opens the link; the UI provides a form to enter a new password. **The GET opening the page does not change the password and does not consume the token.**
4. Client sends the token and new password over HTTPS to `POST /password-resets/confirm`. Server validates the token, password policy, account status, and replay protection.
5. Within a transaction, server updates the **password hash using a password-specific algorithm**, consumes the token, and increments credential version / revokes remaining reset tokens per policy.
6. After commit, server handles existing sessions/refresh tokens per policy, sends a password-change notice via registered channels, and requires the user to **log in again**.

```mermaid
sequenceDiagram
    participant U as User
    participant APP as Application server
    participant DB as DB/token store
    participant MAIL as Email provider
    U->>APP: POST /password-resets (email)
    APP-->>U: Generic reply without revealing account existence
    APP->>DB: Generate reset token, store digest + user_id + expiry
    APP->>MAIL: Send link to registered recovery email
    MAIL-->>U: Reset email
    U->>APP: GET /reset-password?token=... (render form only)
    APP-->>U: New password form
    U->>APP: POST /password-resets/confirm (token + newPassword)
    APP->>DB: Lock token/user, verify purpose/expiry/state
    APP->>DB: Write password hash, consume/revoke token atomically
    DB-->>APP: Commit succeeded
    APP->>APP: Revoke/evaluate existing sessions and refresh tokens
    APP-->>U: Success; require re-login
```

**Never** accept a `userId` from the request body to pick which account to reset without matching the token. The subject whose password is updated must be derived from the **trusted token record**. A holder of user A's token must never be able to send `userId=B` to change user B's password.

**Never send new or old passwords via email.** After a successful reset, send a security-change notification to the trusted address; if account compromise is suspected, provide a controlled support/recovery path.

## 8. Guaranteeing single-use via atomic updates

A common mistake:

```text
if token.valid && token.used == false:
    changePassword()
    token.used = true
```

Two concurrent requests can both see `used=false` and perform the update twice. That is a **race condition / time-of-check to time-of-use (TOCTOU)**.

With SQL databases, a safe approach is using a **transaction and row locking**, or a conditional update / compare-and-swap statement with `RETURNING`. The transaction must couple token validation with the business mutation, so the token is never consumed if updating the password fails.

Illustrative pseudocode for password reset:

```text
function confirmReset(rawToken, newPassword):
    validatePasswordPolicy(newPassword)
    candidateHash = passwordHasher.argon2id(newPassword)
    digest = sha256(rawToken)      // rawToken from request, never log

    BEGIN DATABASE TRANSACTION
      token = SELECT token row WHERE token_digest = digest FOR UPDATE

      if token absent or token.purpose != PASSWORD_RESET:
          ROLLBACK; return genericInvalidToken
      if token.consumed_at != null or token.revoked_at != null:
          ROLLBACK; return genericInvalidToken
      if databaseNow() >= token.expires_at:
          ROLLBACK; return genericInvalidToken

      user = SELECT user row WHERE id = token.user_id FOR UPDATE
      if user absent or user.recovery_version != token.subject_version:
          ROLLBACK; return genericInvalidToken
      if user.disabled or !policy.canResetPassword(user):
          ROLLBACK; return genericInvalidToken

      UPDATE users
         SET password_hash = candidateHash,
             recovery_version = recovery_version + 1
       WHERE id = user.id

      UPDATE one_time_tokens
         SET consumed_at = databaseNow()
       WHERE id = token.id

      REVOKE remaining reset tokens / invalidate recovery grants per policy
    COMMIT

    scheduleSessionRevocationAndSecurityNotice(user.id)
    return successNoAutoLogin
```

This is only pseudocode illustrating the transaction; SQL, locking strategy, and post-transaction event handling depend on the database and system. In production, to ensure **session revocation and notification are not lost if the process crashes after commit**, write an **outbox** event or equivalent inside the transaction for a worker to process later. If synchronous session revocation is a security requirement, ensure the session becomes invalid immediately at the session-checking layer or per designed revocation SLA, rather than relying solely on asynchronous email jobs.

**Anti-replay guarantee:** once the first request commits successfully, a second request with the same token must be rejected. If password updating fails and the transaction rolls back, system state must remain consistent; never leave the token in `consumed` state while the password was not changed.

## 9. Using tokens in URLs without leaking secrets

Email links commonly contain tokens in the URL, for example:

```text
https://accounts.example.com/reset-password?token=<random-secret>
```

This is a **capability URL**: anyone holding the link can present the secret to the backend. URLs can land in browser history, reverse-proxy logs, analytics services, screenshots, monitoring records, email security tools, or the `Referer` header when the page loads external resources. Therefore:

- Use **HTTPS** with a fixed, server-configured trusted hostname and domain; never assemble hosts from untrusted headers to prevent **host-header poisoning/reset link poisoning**.
- Keep tokens out of frontend analytics, crash reports, event tracking, URL logs, tracing, or external redirects.
- The token-receiving page should send `Referrer-Policy: no-referrer` and `Cache-Control: no-store`, avoiding third-party scripts/images/resources before the token is safely handled.
- If a token appears in the query string, once the client extracts it to prepare the `POST`, it can remove it from the address bar via `history.replaceState`; **this does not erase copies already logged by networks/proxies or stored in email**.
- Prefer a GET page that only renders a confirmation form/button, then submits the token via a **POST request body** to the verification endpoint. Only the fully verified POST transaction mutates state.
- Another option is sending a **manually entered code** instead of a bearer URL. If the code is short (e.g., six digits), entropy is much lower, mandating strict rate limits, attempt caps, and tight expiration.

### Why shouldn't "clicking the link consumes immediately"?

Many email providers and security systems automatically **pre-visit links in emails** to scan for malware/phishing or generate previews. If a GET endpoint marks an email verified or consumes a reset token immediately when the URL is opened, an email scanner can inadvertently burn the token before the real user.

The standard solution is **GET produces no security side effects**, merely rendering a waiting page and requiring an **explicit confirmation action** (POST) or entering a new password. For email verification, design clean UX so users know which step completed. For password reset, never alter the password on a GET request.

Because emails can be forwarded or mailboxes compromised, **never treat scanners or email-open pixels as proof of user verification**. Email verification only proves use of the exact token sent to that address, subject to email-channel risks.

## 10. Preventing account enumeration and recovery spam

Forgot-password endpoints easily leak whether an email exists in the system. Examples:

- Wrong: `404: No account exists with this email`.
- Wrong: `200: Email sent to user@example.com` while returning a distinct error when absent.
- Better: **"If the address is registered and eligible, we will send instructions."** Keep behavior/status codes and responses consistent enough to avoid leaking via message content, error codes, or exploitable timing differences.

Enforce controls:

1. **Multi-dimensional rate limiting**: by IP, appropriately normalized user/email, device/session, and globally; prefer adaptive controls so an attacker cannot lock out legitimate users.
2. **Limit resends and active token counts**, preventing email flooding. Rules that invalidate previous tokens upon issuing a new one must be designed carefully: if anyone can trigger repeated requests to invalidate a real user's token, that becomes a denial of service.
3. **Send only to policy-verified recovery addresses**; never accept an arbitrary `sendToEmail` supplied by the client to route another account's reset token.
4. **Limit code attempts**, especially six/eight-digit user-entered codes. Use backoff, monitoring, abuse controls, and session/attempt lockouts as appropriate.
5. **Do not make the email provider the authorization authority**: successful email dispatch does not mean the recipient used the token or the account is verified.
6. **Minimal logging**: log request ID, operation type, outcome, timestamp, and security events; avoid raw tokens, passwords, OTPs, and unnecessary sensitive data.

A success banner upon submitting a request should not lie that an email was **definitely** sent. The generic reply above protects privacy while accurately describing the condition.

## 11. Token revocation and replacement

| Event | Recommended token handling |
| --- | --- |
| Token consumed successfully | Mark `consumed` within the transaction; reject subsequent uses |
| Token expired | Reject; purge records per retention policy |
| User requests resend | Issue new token; apply resend throttling and clear rules for old tokens |
| Pending verification email changes | Revoke old email verification tokens or increment `email_version` so old tokens fail |
| Password reset succeeds | Revoke remaining valid reset tokens and increment `credential/recovery_version` |
| Account locked or token exposure confirmed | Invalidate tokens by user/purpose/session, investigate, and notify appropriately |
| User changes password via logged-in session | Consider invalidating old reset tokens and related sessions |

Replaying a verification token **must not** produce a "succeeded again" state if doing so grants unchecked authority. Even for data-idempotent outcomes (such as an already-verified email), the server must distinguish consumed tokens from valid ones to avoid reuse in other flows. UX can display "Link has already been used or is no longer valid" and allow requesting a new one.

### Password reset and active sessions

When a password is changed, previously issued **session cookies, refresh tokens, and access tokens** may still exist. Policy should specify whether to:

- Revoke all sessions and refresh tokens, or at least suspicious ones, upon successful reset.
- Increment `session_version`/`credential_version` so old sessions are rejected by APIs/BFFs checking versions.
- Require re-login with the new password and MFA if needed.
- Notify the registered address of the password change and provide a path to report unauthorized activity.

**Self-contained JWT access tokens** verified offline by APIs may remain valid until `exp` unless session state checks, denylists, or additional revocation mechanisms exist. Revoking refresh tokens **does not automatically** invalidate all old access tokens immediately. With opaque access tokens, introspection can reflect revocation status, though API-side caching still introduces lag.

## 12. JWT or opaque tokens for email verification/password reset?

### Opaque token — usually the simpler choice

A long random token stored in the database as a digest is intuitive: the server manages `purpose`, target user/email, `expires_at`, `consumed_at`, and `revoked_at` directly. The endpoint looks up the digest and verifies status. To revoke, simply update the record or related version. This is the easiest way to achieve **single-use with centralized state verification**.

### JWT — feasible, yet does not solve single-use on its own

A signed JWT might contain:

```json
{
  "iss": "https://accounts.example.com",
  "aud": "email-verification-endpoint",
  "sub": "user-42",
  "purpose": "EMAIL_VERIFY",
  "email": "new.user@example.com",
  "iat": 1795000000,
  "nbf": 1795000000,
  "exp": 1795000900,
  "jti": "random-one-time-id"
}
```

This is an example payload only, **not a real token**. If using JWT, the endpoint must still verify **signature with trusted issuer/key and algorithm allowlist**, `iss`, `aud`, `exp`, `nbf`, `purpose`, `sub`, target, and consumption/revocation state by `jti` or server version. Even with `jti`, without reuse-tracking state, a JWT can be replayed throughout its validity period. Thus JWTs do not eliminate the database when **single-use and revocation** are required.

Standard signed JWTs have readable payloads (Base64URL), **not confidentiality encryption**. Avoid placing sensitive personal info, passwords, session secrets, or unnecessary data in claims. Never substitute OAuth access tokens or OIDC ID tokens for verification tokens: their purposes and audiences differ.

## 13. Email verification and password reset: similarities and differences

| Aspect | Email verification | Password reset |
| --- | --- | --- |
| Starting state | Email unverified/changing | User lacks or cannot use current password |
| Objective | Confirm access to the target email address | Replace the authentication credential of the **exact account** |
| Token purpose | `EMAIL_VERIFY` | `PASSWORD_RESET` |
| Bindings | User ID + pending email + email version | User ID + credential/recovery version and account policy |
| Outcome | Mark email verified | Write new password hash, revoke tokens/sessions per policy |
| Auto-create login session? | **Should not** by default | **Should not** by default |
| Risk if token leaks | Someone else could verify the email or disrupt email change | Someone else could change the password and take over the account |
| Lifetime policy | Depends on email delivery needs and risk | Usually shorter due to sensitive recovery authority |

Both require: CSPRNG, binding, HTTPS, rate limiting, server-side checks, atomic consumption, and leak prevention. **Password reset is especially sensitive**, because it alters the account's authentication secret and can affect issued sessions.

## 14. API examples and errors to handle

Minimal API design:

```http
POST /v1/password-resets HTTP/1.1
Host: accounts.example.com
Content-Type: application/json

{"email":"user@example.com"}
```

Sample response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{"message":"If the address is eligible, instructions will be sent."}
```

When the user confirms a new password:

```http
POST /v1/password-resets/confirm HTTP/1.1
Host: accounts.example.com
Content-Type: application/json

{"token":"<random-secret>","newPassword":"<new-password-from-user>"}
```

In the example, angle-bracketed strings are placeholders, not real passwords or tokens. The request must travel over HTTPS and **must not log bodies containing secrets**. The backend resolves the user from the **token record**, checks password policy, hashes securely, and consumes the token before returning. If the token is wrong, expired, used, or revoked, the server rejects with a clear user-facing message without leaking other accounts.

The email verification API can be organized similarly:

```http
POST /v1/email-verifications/confirm HTTP/1.1
Host: accounts.example.com
Content-Type: application/json

{"token":"<random-secret>"}
```

Never accept `{"email":"someone-else@example.com"}` from the client and mark an email verified based on the request body. The email allowed to be verified must come from the record bound when the token was issued.

## 15. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using weak RNG/timestamps/user IDs as tokens | Attackers can guess others' links | CSPRNG, high entropy |
| Email verification token accepted at reset endpoint | Exceeds original purpose | Enforce `purpose` and endpoint separation |
| Checking JWT signature only without recording use | Replay token until `exp` | Single-use state, `jti`/version, transaction |
| Checking `used=false` then updating in two separate steps | Two concurrent requests both succeed | Row lock / atomic conditional update + transaction |
| Updating by `userId` from body without binding to token | Changing another account's password | Derive user from token record |
| GET link immediately consumes token | Email scanner/prefetch burns the token | GET renders, POST performs intentional confirmation |
| Reset URL containing token on a page loading third-party analytics | Token leaks via Referer, logs, or scripts | `Referrer-Policy: no-referrer`, restrict external assets, no token logging |
| Building link hostname from client-sent Host header | Reset link poisoning/phishing | Use server-configured canonical origin |
| Returning different errors for existing vs. nonexistent emails | Account enumeration | Consistent responses, minimize timing leaks |
| Unlimited resends or sending tokens to arbitrary emails | Spam, DoS, recovery hijacking | Rate limits and registered recovery channels |
| Keeping all old sessions alive indefinitely after reset | Attacker retains access after password change | Revoke/check sessions, refresh tokens, and access tokens per policy |
| Storing raw tokens in DB/logs | Data exposure can lead to account takeover | Store digests only; protect delivery channels and logs |

## 16. Scenarios for self-assessment

### Scenario A: Email scanner burns the token

An application sends a verification link. An email gateway automatically opens the URL before the message reaches the user's inbox. The backend endpoint marks the token used immediately on `GET`, causing an error when the user opens the link later. **Root cause:** security side effect on a GET request. **Fix:** GET only renders the page, while verification and token consumption happen when the user confirms via a validated POST.

### Scenario B: Attacker sends A's reset code while requesting password change for B

The API receives a valid `token` for user A and `userId=B` in the body. If the API only verifies that the token "exists" and uses `userId` to pick which account to update, the attacker can alter someone else's password. **Fix:** the updated account must **always be derived from the token record**; request bodies must never escalate privileges or switch subjects.

### Scenario C: Two concurrent reset requests

Two clients simultaneously submit the token with different new passwords. Both read `consumed_at=NULL` before either writes. **Fix:** lock the token record inside a transaction, update password and `consumed_at` atomically; only one request can validly commit.

### Scenario D: Reset succeeded yet old access tokens still call APIs

After reset, the application revokes refresh tokens, yet old JWT access tokens remain unexpired and APIs verify offline. **Root cause:** JWTs do not inherently know about password change events. **Fix:** suitable TTLs, session/credential version checks, or API revocation mechanisms depending on prevention goals. Never promise that password reset invalidates all old access tokens immediately if the infrastructure does not support it.

### Scenario E: User changes pending verification email

An `EMAIL_VERIFY` token originally bound `old-pending@example.com`; later the user edits it to `new-pending@example.com`, yet the old token stays valid. If the server only checks user ID and sets `email_verified=true`, the old token could mistakenly verify the new email. **Fix:** tokens must bind the target email or `email_version`; when the pending email changes, old tokens become invalid.

## 17. Implementation checklist

Before shipping the feature, answer:

1. **Purpose:** which endpoints accept `EMAIL_VERIFY` or `PASSWORD_RESET`? Are the two token types strictly separated?
2. **Secret:** is the token generated by CSPRNG, high-entropy, unique, and unpredictable?
3. **Storage:** does the server store only the digest/HMAC along with user, purpose, target, version, expiry, and consumed/revoked state?
4. **Binding:** is there any way a client can use account/email A's token to alter account/email B?
5. **Single-use:** are validation and business updates inside a transaction/atomic operation preventing race conditions?
6. **URL/email:** are HTTPS, canonical origin, `no-referrer`, `no-store`, third-party restrictions, and no-token-logging enforced?
7. **Prefetch:** is opening the GET link safe when email scanners automatically visit it?
8. **Abuse:** do send/reset requests and code submissions have rate limiting, anti-enumeration, and anti-spam controls?
9. **Revocation:** are expired, used, email/credential-changed, or exposed tokens properly invalidated?
10. **Post-reset sessions:** are session cookies, refresh tokens, and unexpired access tokens handled per a verifiable policy?
11. **Audit:** are sufficient security events logged without logging raw tokens/passwords?
12. **Testing:** have wrong purpose, wrong subject, expiration, reuse, concurrent requests, changing pending email, stale tokens, and GET scanners been tested?

Closing principle: **a verification token is temporary authority for one single operation**. It must be issued from trusted randomness, bound to the exact account and purpose, stored/verified safely, consumed atomically, time-bounded, and revocable. Never promote a password reset or email verification token into an access token, login session, or API-calling privilege outside its original purpose.

## References

- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reset tokens, anti-enumeration, session handling.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — authentication and account recovery.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — sessions, cookies, and session termination.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — storing password hashes.
- [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html) — authenticator and authentication lifecycle guidance; apply rules matching your system version/policy.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519) — JWT claims format, does not inherently guarantee single-use.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009) — comparing OAuth token revocation concepts with application-managed verification token revocation.
