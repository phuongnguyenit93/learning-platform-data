# Password Reset Behavior in the Password Lifecycle

**Password reset** is the process that lets an account owner set a new password when they cannot or do not want to use their current password. In the password lifecycle, this is a high-risk **credential replacement** operation: the requester is not logged in, so the system must verify control over a trusted recovery channel before changing the password.

Within **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, a secure reset flow must connect three parts: (1) verifying authorization to reset via a bounded recovery mechanism; (2) creating a new password hash using a dedicated algorithm, salt, and appropriate cost to resist offline guessing; (3) updating account state, login sessions, and security trails consistently. The old password **must never be decrypted, resent, or displayed**: password hashing is a one-way derivation, unlike standard encryption.

## 1. Distinguishing password reset, password change, and account recovery

| Operation | Starting point | Proof verified | Outcome |
|---|---|---|---|
| **Password change** | User is in an authenticated login session | Current password or risk-appropriate reauthentication | Replace password hash and consider revoking sessions |
| **Password reset** | User is logged out or forgot password | Reset token or proof of recovery-channel control per policy | Grant permission **solely to set a new password**, then write new hash |
| **Account recovery** | Lost both password and/or authentication factors/channels | Additional identity verification/recovery flow designed separately | Restore access at the required assurance level |

These operations are not synonymous. Someone able to read email can typically complete an email reset flow, yet **email access does not automatically prove possession of other MFA factors**. If an account requires MFA, resetting the password must not silently remove MFA or upgrade an incompletely authenticated session to a full session. For accounts authenticated solely through an identity provider (SSO) with no local password, the application should not introduce a local password reset path.

Well-defined behavior must specify explicitly: who may submit a request, which channel receives it, when proof expires, when the old password actually becomes invalid, and how active login sessions are handled.

## 2. Threat model: what are we protecting?

Consider a service with a "Forgot password" feature that sends a link to the user's verified email address. An attacker might know the victim's email address, send large volumes of requests, attempt to guess codes, read exposed application logs, or abuse a compromised inbox.

| Threat | Example | Design requirement |
|---|---|---|
| **Account enumeration** | Form displays "This email is not registered" | Same public response for existing and non-existing accounts; check timing, HTTP codes, and recovery flows too |
| **Email/SMS sending abuse** | Spamming hundreds of reset requests to one person | Rate limit by account, source address, device, and sending quotas; monitor anomalous behavior |
| **Token guessing or reuse** | Token too short, predictable, non-expiring, reusable | CSPRNG-generated random token, sufficient entropy, time-bounded, attempt-limited, single-use |
| **Token leakage via infrastructure** | Link appears in access logs, browser history, analytics, or Referer | HTTPS, no third-party assets on page, Referrer policy, URL scrubbing config, and log protection |
| **Recovery inbox takeover** | Attacker accesses victim's email | Treat email as potentially compromisable; change alerts, MFA protections, and additional recovery procedures |
| **Concurrent update overwrites** | Two tokens redeemed or password changed right as token is used | Transactions and conditional updates; invalidate tokens once credentials change |
| **Retained sessions after reset** | New password stored, yet attacker's session keeps access | Define revocation policy for sessions, refresh tokens, and related credentials |
| **Offline password guessing** | Table holding new post-reset hashes leaks | Hash passwords with Argon2id/scrypt/bcrypt/PBKDF2 per policy, per-record salt, tested cost parameters |

Password reset is **not** a way to obfuscate or recover the old password. Email delivery is not an offline guessing defense; it is merely a channel for transmitting temporary proof. Conversely, rate limiting cannot protect a hash table that an attacker has already copied to test on their own machines.

## 3. Behavioral contract of the reset flow

A reference flow comprises four clearly controlled stages.

### Stage A — Receiving the "Forgot password" request

1. The user enters an account identifier (e.g., email); the application enforces request frequency limits and input format validation.
2. The UI always shows a neutral message, such as: **"If the account is eligible and this address is registered, we will send password reset instructions."**
3. If the account is valid, has a verified recovery channel, and permits local passwords, the server creates a new random token bound to purpose `password_reset`, the account, an expiration time, and usage state.
4. Send the link only through a verified channel per policy. The destination address must come from trusted registered records, never from an arbitrary address supplied by the requester.
5. If no account is found or the account is ineligible, the application does not issue a token yet keeps UI behavior indistinguishable. Timing differences from asynchronous email dispatch must also be examined to avoid inadvertently revealing account existence.

**Do not change the password, lock out the old password, or log the user out simply because someone submitted a reset request.** Otherwise, attackers can cause access disruption via anonymous requests.

### Stage B — Proving token authority

1. The user opens the link over HTTPS to the official hostname.
2. The server checks that the token exists, matches the purpose, is unexpired, is unused, and still matches the current credential version.
3. **HTTP GET only renders the form or temporary reset state**: visiting the link—even by automated email security scanners—must not consume the token or change the password.
4. The user enters a new password and submits via POST. The server re-checks the token at the moment the change is written; validating only when opening the form is insufficient.

The reset link is a **bearer credential**: anyone holding a valid token can perform the action it authorizes. Do not embed this token in external URLs, tracking scripts, analytics tools, or error messages.

### Stage C — Atomically writing the new password

1. Enforce the new password policy: reasonable length, common/breached password checks where available, input limits to prevent resource abuse, and consistent Unicode handling.
2. Call a trusted password hashing library to generate a **fresh random salt** and a new hash under current policy. Argon2id with benchmarked memory/time cost can be used; systems with other constraints should pick an organizationally approved algorithm.
3. Inside a transaction or equivalent synchronization mechanism, re-check the token, update the hash, and mark the token used; also invalidate remaining outstanding reset tokens per policy. Races between two requests must never allow a token to succeed twice.
4. Increment the credential version or password-change timestamp so older tokens and sessions targeted for revocation are detected as invalid.
5. Return success **only once the change is durably persisted**. Mid-flight failures must be handled consistently without leaving a "token consumed but password unchanged" state from an uncontrolled split transaction.

Some applications need to keep low-risk sessions signed in per specific policy. However, when resetting after lost access or suspected account compromise, the secure approach is generally to revoke old sessions (including refresh tokens) and require signing in again. Exact implementation must account for where sessions live and actual revocation reach; merely clearing cookies on the current browser does not revoke sessions on other devices.

### Stage D — Completion and notification

The UI confirms the password has been updated and directs the user to the official login page. By default, do not auto-login merely upon finishing a password reset; if a product requires auto-login, that is a separate authentication decision that must be evaluated alongside MFA and recovery-channel takeover risk.

The system sends a **security notification** to the verified address stating that the password changed, when it happened, and how to report if the user did not initiate it; exclude the new password, hash, and token. Notifications and audit events must be handled reliably even if the email service is failing—for example, writing an outbox event inside the same transaction and dispatching later.

## 4. State flow diagram

~~~mermaid
sequenceDiagram
    actor U as User
    participant UI as Forgot password form
    participant API as Recovery API
    participant DB as Auth store
    participant Mail as Verified email
    participant KDF as Hashing library

    U->>UI: Enter email
    UI->>API: POST reset request
    API->>API: Check rate limits
    API->>DB: Look up recovery eligibility
    opt Account eligible
        API->>API: Generate random token
        API->>DB: Store digest, TTL, purpose, version
        API->>Mail: Send HTTPS link
    end
    API-->>UI: Neutral notice
    Mail-->>U: Reset link
    U->>API: GET link
    API->>DB: Validate token
    API-->>U: New password form
    U->>API: POST token and new password
    API->>DB: Re-verify token still valid
    API->>KDF: Compute new hash, fresh salt
    KDF-->>API: Self-describing hash
    API->>DB: Transaction: update hash, consume token, bump version
    DB-->>API: Commit succeeded
    API-->>U: Done; sign in again
    API->>Mail: Send password change notification
~~~

If a token is expired or already used, the UI simply reports that the link is no longer valid and lets the user restart via the standard flow. Never reveal the target account, internal token, database query result, or sensitive details in error messages.

## 5. Reset token design: distinct from password hashing

### 5.1. Tokens must be randomly generated and single-purpose

A reset token should be an opaque value generated from a **cryptographically secure random number generator (CSPRNG)**, such as 32 random bytes (256 bits) Base64url-encoded for carrying in a link. 256 bits is an example with large safety margin; the core criterion is sufficient entropy so tokens cannot be guessed by incrementing account numbers, creation timestamps, or previous values.

The token is bound to:

- **Purpose:** password reset only; cannot be used as a session token, email verification, MFA change, or administrative action.
- **Account:** applies only to the issued account; verified via the server-side record, never trusting a self-asserted account ID in the request.
- **Short lifetime:** e.g., 15–30 minutes depending on policy and email latency; exact limits must be configured and tested.
- **Single-use state:** only one successful password change; every retry must be rejected.
- **Credential version:** tokens issued prior to the most recent password change must become invalid.

Prefer **storing a hash of the token** in the database rather than storing the usable raw token directly. For a random token with high entropy, SHA-256 (or HMAC-SHA-256 if policy uses a server key) is suitable for producing a lookup digest. This **does not contradict** forbidding raw SHA-256 for passwords: machine-generated tokens have high entropy, whereas human-chosen passwords can be guessed from dictionaries and therefore require computationally expensive Argon2id/bcrypt/scrypt/PBKDF2.

Illustrative server-side storage model (not tied to any specific DBMS):

~~~text
password_reset_grant
  id                  = UUID
  account_id          = UUID
  token_digest        = SHA256(random_token)
  purpose             = "password_reset"
  expires_at          = timestamp
  consumed_at         = nullable timestamp
  credential_version  = integer at issuance
  created_at          = timestamp
~~~

The application computes the digest of the submitted token, compares against the stored record, and validates all conditions on time, purpose, status, and version. If comparing sensitive bytes in application code, use a timing-safe comparison function rather than writing one manually. Submission attempt limits and token issuance caps are still necessary to protect the service.

### 5.2. Protecting links as tokens travel through browsers and email

Illustrative URL format:

~~~text
https://accounts.example.com/reset-password?token=<opaque-random-token>
~~~

This address is illustrative; the system must construct the HTTPS hostname from **trusted configuration**, not directly from client-controlled `Host` headers. Otherwise, attackers can abuse URL construction to redirect reset links to a spoofed domain.

The reset page should enforce TLS, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, and avoid embedding third-party assets, analytics, or ads. Tokens appearing in query strings may be recorded in browser history, proxies, and access logs: scrub or redact tokens from logs across the entire infrastructure. After receiving the link, the page may move the token into server-side reset state and strip it from the displayed URL before loading other application content, while still protecting the token during transitions. Never forward tokens to external endpoints via redirects, log tokens in telemetry, or include tokens in confirmation emails.

The email should state that the recipient can ignore it if unrequested, note the expiration time, and provide a way to navigate directly to the official application to request again. Never send a new password, old password, or static-answer security questions. **Never automatically consume the token on GET**, because email security scanners may open links ahead of the user.

## 6. Pseudocode for expected behavior

The following snippet illustrates the processing contract rather than a specific framework's API. `hashPassword` and `verifyDigest` must be implemented using vetted libraries; DB updates must use transactions or equivalent atomic conditions.

~~~text
function requestPasswordReset(inputEmail, requestContext):
    enforceRequestRateLimit(inputEmail, requestContext)
    account = findAccountForRecovery(normalizeEmailForLookup(inputEmail))

    if account exists and account.hasVerifiedRecoveryChannel
       and account.supportsLocalPassword and account.resetAllowed:
        rawToken = secureRandomBytes(32)
        digest = sha256(rawToken)
        expiresAt = now() + configuredTokenLifetime

        saveNewGrantAndApplyIssuancePolicy(
            accountId = account.id,
            tokenDigest = digest,
            purpose = "password_reset",
            credentialVersion = account.credentialVersion,
            expiresAt = expiresAt
        )
        enqueueRecoveryEmail(
            destination = account.verifiedEmail,
            url = canonicalHttpsResetUrl(base64url(rawToken))
        )

    return genericRequestAcceptedMessage()

function submitNewPassword(rawToken, newPassword, requestContext):
    enforceRedeemRateLimit(requestContext)
    rejectOversizedInputs(rawToken, newPassword)
    rawTokenBytes = decodeStrictBase64url(rawToken)
    digest = sha256(rawTokenBytes)

    # Format/token checks may run early for fast feedback,
    # but must be re-verified at commit time.
    grant = lookupGrantByDigest(digest)
    if grant is missing or grant.purpose != "password_reset":
        return genericInvalidOrExpiredLink()

    checkNewPasswordPolicy(newPassword)
    encodedPassword = encodePasswordConsistently(newPassword)
    newHash = passwordHasher.hash(encodedPassword, currentPolicy)
      # Use Argon2id or approved choice, with a fresh salt.

    begin transaction
        lockedGrant = lockGrantForUpdate(grant.id)
        account = lockAccountForUpdate(lockedGrant.accountId)
        require lockedGrant.unconsumed
        require lockedGrant.expiresAt > databaseNow()
        require lockedGrant.purpose == "password_reset"
        require lockedGrant.credentialVersion == account.credentialVersion
        require account.resetAllowed

        account.passwordHash = newHash
        account.credentialVersion += 1
        account.passwordChangedAt = databaseNow()
        markGrantConsumed(lockedGrant.id)
        revokeOtherOutstandingResetGrants(account.id)
        recordSecurityEventWithoutSecrets(account.id, "PASSWORD_RESET")
        enqueueSecurityNotice(account.id)
    commit transaction

    invalidateSessionsAccordingToPolicy(account.id)
    return resetCompletedPleaseSignIn()
~~~

`normalizeEmailForLookup` applies only to the **account identifier** per system rules; it must never be arbitrarily applied to the **password**. If `checkNewPasswordPolicy` queries a breached-password check service, establish error handling, data protection, and avoid sending plaintext passwords to untrusted services. If any verification step or transaction fails, the change must not report success.

Session revocation sits outside the same transaction if sessions live in another system (such as a separate session store). In that case, ensure guarantees such as **checking `credentialVersion` upon session validation**, or persisting revocation state and dispatching events with retry capability—never just "fire a logout command" and assume every session lost access. Implementations must decide whether issuing a new token immediately invalidates prior tokens or invalidates them only upon successful use, and test that policy against delayed emails.

## 7. Updating hashes, salts, costs, and legacy algorithms

Every successful reset is an opportunity to write the password using the **current hashing policy**, even if the account previously stored a hash from an older algorithm. For example, if a user with a legacy bcrypt hash resets their password today, the application computes **Argon2id from the newly entered password** with a fresh salt and new parameters, replacing the stored value. There is no need—and no way—to decrypt the old password from bcrypt.

Technical principles:

1. **Use a dedicated password hashing function.** Argon2id is typically preferred for new designs; scrypt, bcrypt, or PBKDF2-HMAC can fit specific constraints. Never use MD5, SHA-1, or SHA-256 directly to store user passwords.
2. **Fresh salt per hash.** Let the library generate a CSPRNG salt and store it alongside the hash in a versioned, parameterized format such as a PHC string for Argon2id.
3. **Benchmarked parameters.** Memory usage, iteration count, and parallelism must fit real latency/resource budgets. For example, Argon2id `m=65536 KiB, t=3, p=1` is merely a sample configuration to measure and tune, not a universal rule.
4. **Size and Unicode controls.** Maintain consistent encoding/normalization rules; never silently truncate passwords at the 72-byte limit of many bcrypt implementations. Define a clear policy for unusually long inputs.
5. **Never store or log secrets.** The new password passes only through necessary components. Never store plaintext or include passwords in emails, events, logs, exceptions, or analytics records. If using a pepper, manage it separately in a secret store.
6. **Never grant access via an unverified link.** Even a hash computed before the transaction is stored only if the token remains valid at commit time. A token is not full login authorization.

Distinguishing the two types of strings is crucial: **random tokens** can store `SHA-256(token)` for matching, while **human-chosen passwords** must go through high-cost password hashing. The fact that both produce digests does not give them the same guessing-resistance requirements.

## 8. Edge cases to handle proactively

### 8.1. Repeated requests, delayed emails, and old tokens

Depending on policy, issuing a new token may immediately invalidate older tokens or keep multiple short-lived tokens valid until one is consumed. **Choose one rule and make it explicit in code, messaging, and tests.** Under a "latest token only" rule, delayed emails contain unusable links; the UI should allow requesting again without revealing account existence. Never return an issued token directly in an HTTP response just to cut down on emails sent.

### 8.2. Links opened by email security scanners

Email security systems may inspect links with GET before the recipient opens them. Therefore, GET only displays/prepares the form; only a valid POST carrying the new password and re-verifying the token inside the transaction may consume the token. If a reset channel uses short numeric codes instead of long links, design strict per-account/per-request attempt limits, short expiration, and tight binding because short codes are far easier to guess than long random tokens.

### 8.3. Locked, disabled, or email-unverified accounts

Never let password reset accidentally bypass an account suspension, risk hold, or email verification workflow. A valid new password does not guarantee the account is eligible to sign in. Handling rules must be documented in account policy and enforced together with post-reset authentication flows.

### 8.4. Lost recovery channel or suspected email compromise

If a user no longer controls their email/SMS channel, that is an **account recovery** case and cannot be solved by "skipping" the token. Appropriate risk-calibrated verification is required, especially for privileged accounts. If recovery-channel compromise is suspected, security teams may require additional checks, preserve/restore MFA, and address suspicious sessions. Never rely on questions like date of birth or school name as sole proof to change a password.

### 8.5. Distributed systems and notification failures

Synchronize clocks across components, check expiration against trusted server/database time, and enforce single-use consumption in an atomic data store. Email providers may delay or duplicate deliveries; security notice emails should be processed idempotently so password changes are not re-executed. If email sending fails after commit, never silently revert the new password; use a retry queue and observability alerts.

## 9. Acceptance testing and signs of flawed design

| Test case | Expected observation |
|---|---|
| Requests for registered and unregistered emails | Identical public response; account existence cannot be easily inferred from content, status code, or latency |
| Rapid repeated requests | Throttling and anti-spam controls active; anonymous requests never invalidate the current password |
| Valid, unexpired token | GET renders the form; only POST with a valid new password updates the hash |
| Wrong token, single-character edit, expired, wrong purpose | Hash is not modified and no session is issued; safe error message |
| Resubmitting a token after successful use | Rejected; token cannot be reused |
| Two concurrent POSTs using the same token | At most one transaction succeeds; password hash and token state stay consistent |
| Submitting a token issued before a recent password change | Rejected via credential version, expiration, or revocation check |
| New password identical to old password (if policy permits) | Still generates a fresh salt and hash; old hash is not reused |
| Short/weak/breached, oversized, or special Unicode password | Policy enforced consistently, no surprise truncation bugs, no secret logged |
| Resetting an account holding bcrypt or valid legacy hash | Post-reset hash uses current algorithm and parameters; login with new password succeeds |
| Successful password change while multiple old sessions exist | Sessions are revoked or restricted per declared policy; MFA remains active |
| Inspecting email, proxy logs, telemetry, responses, and reset page | No passwords, hashes, peppers, or tokens in disallowed places; link does not leak via Referer |
| Flaky notification email service | Committed password change stays intact; notification can be retried without re-running reset |

### Example of analyzing an inadequate design

Suppose an API accepts an email and mails the **current password** back to the user. That is a severe design flaw because a proper password hashing system cannot recover the original password. If the system can read plaintext to send it, the application is storing plaintext, decryptable encryption, or keeping secrets elsewhere. Migrate to a flow that **issues a temporary token, verifies it, and sets a new password**.

Another flawed design constructs tokens as `userId + timestamp`, lacks attempt limits, and lets GET automatically reset the password to a new value. Attackers can guess tokens or exploit bots opening links. The fix is CSPRNG-generated opaque tokens with high entropy, expiration and purpose validation, GET leaving auth state untouched, and single-use POST with an atomic transaction.

## 10. Implementation checklist

- [ ] Clearly distinguish password change, password reset, and account recovery; never bypass MFA or account-state policies.
- [ ] Reset requests return neutral responses, enforce rate limits, and send only to verified channels.
- [ ] Tokens are CSPRNG-generated with sufficient entropy, scoped strictly to password reset, short-lived, and single-use.
- [ ] Tokens are stored as digests or equivalently protected; links use a trusted HTTPS hostname and never leak via logs/Referer/analytics.
- [ ] GET only displays the form; POST re-validates the token at commit time and handles concurrent races atomically.
- [ ] New passwords pass policy checks and are hashed with a dedicated algorithm, fresh salt, and current parameters; no plaintext is stored or sent.
- [ ] Old tokens, old sessions, refresh tokens, and credential-change timestamps are updated under enforceable policies.
- [ ] Password-change notices, secret-free audit logs, email-failure retries, and incident handling procedures are in place.
- [ ] Tests cover expired tokens, reused tokens, concurrent requests, post-reset login, MFA, and sensitive data leaks.

**Expected outcome:** After a valid reset, the account holds a **new password hash** configured against offline guessing, the recovery token has no remaining effect, and authentication state is handled consistently. The user can sign in with the new password through the normal authentication flow; invalid reset requests never alter credentials.
