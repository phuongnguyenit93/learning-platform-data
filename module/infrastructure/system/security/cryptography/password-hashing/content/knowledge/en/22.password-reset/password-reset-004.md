# Reset Expiration: Designing Safe Lifetimes for Password Reset Tokens

**Reset expiration** is the window during which a **password reset token or verification code** remains eligible to complete account recovery. Once that lifetime has elapsed, the server must reject any attempt to use that token to change the password, even if the user still has the email containing the link and the browser page still shows a submit button.

For example, suppose a system issues a password reset link at 10:00 UTC with a 20-minute *time to live* (TTL). If policy sets expiration at 10:20 UTC, a completion request at 10:19:59 may succeed, while **10:20:00 and onward must be rejected**. These numbers only illustrate the calculation; **no single TTL fits every product**.

A short reset expiration narrows the window during which an attacker can exploit a stolen link. Yet **TTL does not replace** sufficiently random tokens, one-time use, attempt limits, channel ownership verification, or post-recovery session management.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the goal is storing and verifying passwords safely against offline guessing, distinguishing password hashing from general encryption, applying salts and work factors with Argon2id, bcrypt, scrypt, and PBKDF2, protecting login flows, and upgrading hashes. This lesson belongs to the **Password Reset** chapter and focuses on **defining, verifying, and enforcing reset expiration** across the entire recovery lifecycle.

## 1. Distinguishing Reset Expiration from Other Object Lifetimes

An account may simultaneously have multiple expiring data types. Do not apply a single generic TTL without considering purpose.

| Object | What is it used for? | Relationship to reset expiration |
|---|---|---|
| **Reset token/link** | Proves the user holds a valid recovery challenge to set a new password | Short lifetime and must become invalid immediately after consumption |
| **Recovery OTP code** | User enters a code delivered over an allowed channel | Short lifetime, maximum attempt limits, and strict online guessing protection |
| **Login session** | Performs authenticated actions | Separate lifetime; never automatically extended by a reset token |
| **Temporary recovery session** | Allows continuing the verified step in a reset workflow | Must have narrow scope and its own TTL; never becomes a full login session |
| **Password hash** | Verifies candidate passwords | Not a one-time code; has no reset-link-style TTL |
| **Notification email** | Reports security events or user instructions | May remain in the inbox long after the token has expired |

**A reset token is neither the old password nor a login access token.** It should only grant authority to set a new password in a defined flow. The system must not use a reset token to bypass MFA, read account data, change email, or mint a full-privilege session without an explicit security decision.

## 2. How Can an Adversary Exploit the Time Window?

Suppose the system emails a reset link. An adversary might capture that link from a compromised mailbox, browser history, URL logs, proxies, analytics tools, screenshots, or email forwarding. If links **never expire**, an adversary can exploit them long after the reset request was created.

TTL narrows that opportunity:

~~~text
10:00  Generate reset token and store expires_at = 10:20
10:03  Email delivered to user
10:07  Link accidentally leaked
10:15  Adversary could attempt to use it if not revoked
10:20  Server rejects any new use: token expired
10:30  Link still sits in inbox, but holds no reset authority
~~~

However, there are limits:

- If an adversary uses a leaked token **before** it expires, TTL alone does not stop the incident.
- If the destination email is compromised, an adversary can request a **new token**, so recovery channels and intrusion signals must be evaluated.
- If the system allows unlimited guesses on a **short code**, even a short TTL may be insufficient.
- If a token can be reused multiple times before expiration, an adversary can still reset the account after the owner's first use.
- If the client can choose or extend `expires_at`, expiration policy can be bypassed.

Therefore, reset expiration is only **one control layer** in an account recovery architecture.

## 3. What Is a Reasonable TTL?

There is no "universal standard" value applicable to every system. TTL must be chosen from the **threat model**, delivery channel reliability, user experience, and recovery workflow on expiry.

Factors to weigh:

1. **Account sensitivity:** financial systems, administrators, or high-privilege accounts may require shorter windows and additional verification steps.
2. **Email/SMS latency:** mail pipelines can queue, defer, or hit slow networks; an overly short TTL forces many legitimate users to request new links.
3. **Challenge entropy:** long random tokens differ completely from enumerable 6-digit codes; short codes require tighter attempt controls and quotas.
4. **Reusability:** is the token invalidated immediately upon successful completion, on password change via another path, or on revocation?
5. **Token leakage risk:** URLs, forwarded emails, or shared computers increase the need to constrain active lifetimes.
6. **Re-request friction:** can users quickly obtain a fresh link, or will anti-spam limits lock them out?
7. **Product/regulatory policy:** identity assurance, customer support, and audit constraints must be considered alongside security.

### Example Table for Design Discussions

| Illustrative TTL | Potential benefit | Risk / trade-off |
|---|---|---|
| 5 minutes | Relatively short exposure window for leaked tokens | Frustrating when email lags, users switch devices, or assistive tools are used |
| 15–30 minutes | Common testable balance for emailed links | Still requires single-use enforcement, link protection, and resend handling |
| 1 hour | More time to complete on slow networks/channels | Exposed tokens stay valid longer |
| Several days or never | Fewer resend requests | **Usually unsuitable** for password reset links due to an excessively wide abuse window |

These values are **not standardized recommendations or safety guarantees**. Your team must select a specific TTL, document the rationale, measure delayed-mail and completion rates, and re-evaluate against real risks. Different flows may use different TTL policies, provided they are versioned and strictly tested to avoid token cross-use.

**Do not indefinitely extend an old token when a user says the email arrived late.** A safer solution is letting them request a **new** token under appropriate limits and revoking the old one under a single-active-challenge policy.

## 4. Start Time, Expiration, and Verification Rules

A basic reset record should include:

~~~text
issued_at    = server timestamp when challenge was issued
expires_at   = issued_at + configured_TTL
consumed_at  = timestamp of successful use (initially NULL)
revoked_at   = timestamp of explicit cancellation (initially NULL)
purpose      = "password-reset"
account_id   = account authorized for password reset
~~~

**All authoritative timestamps must be computed by a trusted server**, never accepting client-supplied `issued_at`, TTL, or `expires_at`. Store timestamps with explicit time references, typically UTC or timezone-independent instants, to avoid timezone and daylight-saving bugs.

### Expiration Rule at the Boundary

A clear, verifiable rule is:

\[
\text{usable}=(now < expires\_at)\land(consumed\_at=\mathrm{NULL})\land(revoked\_at=\mathrm{NULL}).
\]

In addition, verify the exact account, purpose, account status, and security preconditions. **At `now == expires_at`, the token is expired**; never use `now <= expires_at` if policy defines expiry at that boundary.

Example with a 20-minute lifetime:

~~~text
issued_at  = 2026-11-29T10:00:00.000Z
expires_at = 2026-11-29T10:20:00.000Z

10:19:59.999Z -> may still be within lifetime
10:20:00.000Z -> expired
10:20:00.001Z -> expired
~~~

These are sample UTC instants to clarify comparison semantics, independent of the user's display timezone.

### Which Clock Has Authority?

- **Never trust the browser clock.** Client clocks can be wrong or deliberately altered. UI countdown timers only help users; they never decide reset authority.
- **Use one authoritative server time source** for token creation and consumption. Distributed apps need synchronized clocks and defined skew handling.
- **Do not replace expiration checks by waiting for cache TTL eviction.** Redis TTL or cleanup jobs tidy storage, but `now < expires_at` must still be enforced when completing the reset.
- **Never add an undocumented "grace period".** Any tolerance window alters actual authorization and must be explicitly specified and tested, not silently added on every check.
- **Be careful with timestamps inside transactions.** Some databases freeze transaction-start time; if a transaction lingers past expiry, checking an old snapshot timestamp may wrongly accept an expired token. Use a clock reflecting the actual check instant at the final state transition and keep transactions short.

**Important:** a user opening the reset page at 10:19 **is not automatically allowed to save a new password at 10:21**. The system must re-check expiration at the **completion request that changes the credential**.

## 5. Expired, Consumed, and Revoked Are Distinct States

A token can become unusable because it **timed out**, was **successfully consumed**, or was **explicitly revoked**. Avoid collapsing all three into a vague boolean when you need auditing, retry handling, and failure diagnostics.

~~~mermaid
stateDiagram-v2
    [*] --> ISSUED: Create token and TTL
    ISSUED --> CONSUMED: Reset succeeds before expiry
    ISSUED --> EXPIRED: now >= expires_at
    ISSUED --> REVOKED: New token requested / cancelled / policy
    CONSUMED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
~~~

`EXPIRED` can be a **derived state** from the timestamp rather than requiring a job to write a `status` column immediately. What enforces security is that every token-use request **checks expiration at processing time**, without waiting for a cron job to mark it.

| State | Can token change the password? | Handling |
|---|---|---|
| ISSUED, unexpired, unused | Yes, when remaining preconditions pass | Allow the new-password step |
| EXPIRED | **No** | Instruct requesting a new link per policy |
| CONSUMED | **No** | Reject replay; respond without leaking sensitive details |
| REVOKED/SUPERSEDED | **No** | Old token holds no authority even if timestamp is still in the future |
| Wrong purpose/account or nonexistent token | **No** | Reject, limit attempts, and audit safely |

A successfully used token **must not stay alive until TTL expiry to allow a second password change**. Single-use is an independent rule from expiration.

## 6. Sufficient Token Strength Matters as Much as TTL

For random reset links, use a CSPRNG to generate a high-entropy byte sequence. For example, **32 random bytes (256 bits)** encoded in a URL-safe format; this is a viable example, not a claim that every scenario strictly requires 32 bytes.

~~~text
rawToken    = secureRandomBytes(32)
tokenInLink = base64urlEncode(rawToken)
~~~

Adversaries can attempt guesses against the reset endpoint. With a sufficiently high-entropy random token, random guessing succeeds with negligible probability. With a **6-digit code** having \(10^6\) values, however, TTL alone cannot stop guessing: you must cap entry attempts, rate-limit requests, and lock/rotate challenges appropriately so an attacker cannot try codes indefinitely.

The contrast can be summarized as:

| Challenge type | Candidate space | Additional requirements |
|---|---|---|
| 128-bit CSPRNG token | \(2^{128}\) values if uniform | TTL, single-use, channel protection, request/DoS limits |
| 256-bit CSPRNG token | \(2^{256}\) values if uniform | All lifecycle controls remain mandatory |
| 6-digit OTP | \(10^6\) values | Strict rate limits, max attempt cap, expiry, code rotation, and monitoring |

Do not treat Base64-encoded string length as the bit count of entropy: entropy comes from the **random bytes** before encoding. Never use timestamps, account IDs, emails, incrementing numbers, or `Math.random()` as reset tokens.

## 7. How to Store Tokens to Limit Database Breach Impact

Designs typically store a **digest** or **HMAC** of the token rather than the raw token in the database:

~~~text
client receives:   rawToken
database stores:   tokenDigest = SHA256(rawToken)
verification:      SHA256(submittedRawToken) -> lookup matching digest
~~~

**SHA-256 can be appropriate for high-entropy random tokens** under this design, unlike `SHA256(password)` for human-chosen passwords: random tokens have no common dictionary enabling cheap guessing. Where an additional server-side secret is desired, `HMAC(serverKey, rawToken)` can be used with proper key management and rotation/versioning. Never reuse an HMAC key across unrelated purposes or hardcode it in source code.

Important caveats:

- Database digests/HMACs **do not protect emails containing tokens** if the link leaks on the user side.
- Never write raw tokens into logs, analytics, crash reports, or event buses; send tokens only over the intended channel.
- Validate token length and format before computing digests/lookups; avoid processing huge inputs.
- When comparing two digests/tags at a low level, prefer **timing-safe** primitives; when looking up via a database index, still keep responses neutral and prevent enumeration across the API.
- Tokens must be **bound to purpose and account/reset flow**. Never accept an email verification token in place of a password reset token.
- Protect token tables and backups with access controls; token digests do not replace data access governance.

### Password Hash Salts and Token Digests Are Separate Concerns

| Data | Appropriate storage | Why |
|---|---|---|
| User-chosen password | Argon2id/bcrypt/scrypt/PBKDF2-HMAC with a **unique CSPRNG salt** and tuned work factor | Passwords can be weak; must resist offline cracking |
| High-entropy CSPRNG reset token | Token digest/HMAC, TTL, and single-use | Random secret is practically unguessable; controls usage rights and lifetime |

Never use a user's password hash as a reset token, and never use a reset token to derive a long-lived "temporary password" without an explicit authentication flow.

## 8. Avoiding Token Leaks in URLs, Logs, and Page Loads

Email links commonly carry tokens in the URL. Security tools, browsers, or email services may **automatically fetch links to scan them**. Therefore:

1. **GET opening the link must only display the confirmation page**, never set a password, consume the token, or issue a full-privilege session.
2. The actual credential update must be an **intentional POST** after the user submits the new password and the server verifies the token is still valid. Protect CSRF/cookies/cross-origin requests per your application model.
3. Enforce HTTPS. Prevent storing tokens in access logs, reverse proxies, browser analytics, and telemetry; configure **redaction** for URLs carrying tokens.
4. Set **`Referrer-Policy: no-referrer`** on the reset page and avoid embedding third-party scripts/trackers/assets that could access the URL or token.
5. Set **`Cache-Control: no-store`** and ensure the UI does not retain sensitive tokens longer than needed. Avoid writing tokens into `localStorage` or unnecessary message queues.
6. Consider stripping the token from the visible URL once the app safely captures it, without letting client-side navigation bypass final server-side verification.

An expired link may still be opened via GET to show a prompt to request a new link; that **does not mean** the token can still be accepted in a password-change POST.

## 9. Designing the Issuance and Completion Flow

~~~mermaid
sequenceDiagram
    actor U as User
    participant API as Reset API
    participant DB as Token and credential store
    participant Email as Email service
    participant KDF as Password KDF

    U->>API: Request reset for email
    API->>API: Rate limit, neutral response
    API->>DB: Create token digest, issued_at, expires_at
    API->>Email: Queue link within quota
    API-->>U: If eligible, instructions will arrive
    Email-->>U: Deliver link
    U->>API: GET reset page (token not consumed)
    API-->>U: New-password entry page
    U->>API: POST token + new password over TLS
    API->>DB: Look up token, verify purpose/account
    API->>API: Verify unexpired, unused, unrevoked
    API->>KDF: Compute new password hash with fresh salt
    KDF-->>API: Hash and metadata
    API->>DB: Transaction: re-check expiry, consume token, replace credential
    DB-->>API: Commit succeeded or rejected
    alt Commit succeeded
        API->>API: Revoke sessions/tokens per policy
        API-->>U: Password reset succeeded
    else Token expired/used/conflict
        API-->>U: Unable to complete; request new link
    end
~~~

**Key emphasis:** expiration must be checked **again inside the commit step that updates the credential**. Checking on GET or before running the KDF is insufficient: the token can expire while the user types a password or while the server computes the password hash.

### Safe Handling When a Token Expires Mid-Flight

~~~text
10:19:55  Server begins validating unexpired reset token
10:19:58  Server receives new password and begins hashing
10:20:01  Hashing completes; expires_at has passed
10:20:01  Commit step checks expiration -> rejects

Result:
  Password is not changed.
  Token is not consumed as a successful reset.
  User is instructed to request a new link per policy.
~~~

The KDF spent resources on a failed request, which is a trade-off controlled via **rate limits and bounded KDF concurrency**, never a reason to accept an expired token.

## 10. Example Data Model and Atomic Transaction

Conceptual data schema:

~~~text
password_reset_challenge
  id
  account_id
  token_digest
  purpose = "password-reset"
  issued_at
  expires_at
  consumed_at      # NULL while unused
  revoked_at       # NULL while not revoked
  challenge_version

account_credential
  account_id
  password_hash
  credential_version
  password_changed_at

security_outbox
  id
  account_id
  event_type
  created_at
  delivery_state
~~~

The system must strictly enforce that **a token can succeed at most once** and define how tokens are cancelled when the account's password changes via another path. The pseudocode below uses an atomic transaction at the final step:

~~~text
function completeReset(rawToken, newPassword, context):
    requireSecureTransportAndValidRequest(context)
    enforceResetSubmissionRateLimits(context)
    validateTokenSyntaxAndSize(rawToken)
    validatePasswordPolicy(newPassword)

    tokenDigest = sha256(rawToken)
    challenge = lookupChallengeByDigest(tokenDigest)

    if challenge is absent or challenge.purpose != "password-reset":
        return genericInvalidOrExpiredLink()

    # Early check to avoid wasted KDF work; insufficient for final decision.
    if challenge.revoked or challenge.consumed or serverNow() >= challenge.expiresAt:
        return genericInvalidOrExpiredLink()

    # Run KDF outside long DB lock transaction, with a fresh CSPRNG salt.
    withBoundedKdfPermit():
        newEncodedHash = passwordHasher.hash(
            encodeByCurrentPasswordPolicy(newPassword),
            approvedCurrentKdfPolicy
        )

    begin short transaction
        # Re-check expiry using trusted server clock at update time,
        # never using a timestamp captured at GET.
        claimed = claimChallengeOnlyIf(
            id = challenge.id,
            purpose = "password-reset",
            consumedAtIsNull = true,
            revokedAtIsNull = true,
            expiresAtAfter = trustedDbTimeAtFinalCheck(),
            expectedVersion = challenge.version
        )
        if not claimed:
            rollback
            return genericInvalidOrExpiredLink()

        updateAccountCredentialWithNewHashAndIncrementVersion(
            challenge.accountId, newEncodedHash
        )
        revokeOtherResetChallengesForAccount(challenge.accountId)
        advanceSessionRevocationEpochIfPolicyRequires(challenge.accountId)
        insertPasswordResetSecurityEventIntoOutbox(challenge.accountId)
    commit

    return resetSuccessfulResponse()
~~~

This is **pseudocode**, not a transaction to copy and run verbatim. In real implementations, claiming the token and updating the credential must be bound **in the same transaction**; if updating the credential fails, never commit a consumed token while leaving the password unchanged. Check account status, data constraints, and database errors carefully.

### Special Note on Time Sources Inside Transactions

Some DBMSs provide a "current time" function whose value **remains fixed to transaction start**. If a transaction starts before expiration and commits much later, the predicate might evaluate against a stale timestamp. Therefore:

- Keep credential-update transactions **short**; never run KDFs or network email calls inside long locks.
- Choose a time function reflecting the **actual check instant** on the database or an evaluated consistent server clock.
- Check `expires_at > now` inside the atomic claim/update statement, not only in application code seconds earlier.
- Test race conditions **right at the expiration boundary** using a controllable test clock and competing transactions.

If another request already consumed the token, the claim statement must affect **0 rows** and the later request must not change the password again. Never check via `SELECT` followed by an unguarded `UPDATE`.

## 11. Resending Links: Should You Extend the Old Token?

In many designs, when a user requests another link:

1. Check rate limits by recipient, source, and global service; never send thousands of emails automatically.
2. Create a **fresh random token** with new `issued_at` and `expires_at`.
3. Invalidate the old token if policy allows **only one active token** per account/purpose.
4. Send the new email via a quota-controlled queue with deduplication.
5. Return a response that does not disclose whether the email/account exists.

**Do not simply edit `expires_at` on the old token to extend authority indefinitely.** On re-issuance, normally issue a fresh challenge with fresh entropy. This also enables rotating protocol versions, invalidating previously sent links, and bounding abuse.

### Two Strategies for Managing Old Links

| Strategy | Behavior | Trade-off |
|---|---|---|
| **Single active token** | Issuing a new link immediately revokes the old token | Simpler security model; out-of-order emails may cause the user to click an invalidated link |
| **Allow a few unused tokens concurrently** | Each token has its own TTL and is one-time use; successful reset revokes all others | Less friction when emails arrive late; multiple valid links expand the abuse surface |

Organizations should pick one clear strategy and test **multiple resends, out-of-order emails, multiple open tabs, and completing reset in the first tab**. In all cases, a successful reset must invalidate remaining challenges, and limits must prevent unbounded token issuance.

### Timing Example on Resend

~~~text
Token A: issued 10:00, expires 10:20
Resend:  issued 10:18 -> Token B, expires 10:38

If using "single active token":
  A is revoked at 10:18, even before 10:20.
  B can only be used before 10:38 and at most once.
~~~

This is **not** extending A to 10:38. If the app accidentally leaves both A and B active while the UI displays only B, fix the server policy rather than relying on browser state.

## 12. Interaction Between TTL and Email Delivery Latency

Expiration normally starts when the server **issues** the token, not when the user **opens the email**. If the mail queue backs up, part of the TTL burns before the user ever has a chance to click.

~~~text
10:00  Issued; expires 10:20
10:17  Email finally delivered
10:19  User opens email and enters reset page
10:21  User submits new password -> expired, must request a new link
~~~

This is one reason to monitor email delivery latency and choose a realistic TTL. However, **never shift `expires_at` to when the email is opened**, because servers rarely have a reliable open signal and email scanners trigger opens automatically.

Operational measures:

- Measure p50/p95/p99 from challenge issuance to email sent/delivered using observable metrics.
- Alert on email backlogs or links arriving near/past expiration.
- Provide a resend flow in the UI with quotas and clear guidance.
- Never reuse old links or skip TTL checks when email lags.
- Avoid returning **"email sent"** as a certainty when the event was only written to an outbox; prefer neutral wording.

## 13. Token Expiration and Password Hash Replacement Are Independent Decisions

When a reset token is valid and properly used, the **new password must be hashed under current policy** with a fresh random salt. Never reuse the old password's salt or digest.

~~~text
Before reset:
  password_hash = KDF(oldPassword, oldSalt, oldParams)

After valid reset:
  newSalt = CSPRNG(...)
  password_hash = KDF(newPassword, newSalt, approvedCurrentParams)
~~~

The KDF is **one-way**; never use reversible encryption for passwords. A reset token does not reveal the original password and does not require knowing the old password to compute the new hash, since reset authority was established through recovery.

| Algorithm | Requirement when hashing after reset | Notes |
|---|---|---|
| **Argon2id** | Fresh salt, approved and benchmarked m/t/p | Consumes both CPU and RAM; bound concurrent KDFs |
| **bcrypt** | Fresh 128-bit library salt, current cost | Many implementations truncate at 72 input bytes; handle Unicode explicitly |
| **scrypt** | Fresh CSPRNG salt, appropriate N/r/p and output length | Monitor peak RAM, CPU, and resource contention |
| **PBKDF2-HMAC** | Fresh salt, policy PRF/iterations/dkLen | Use standard APIs; never replace with fast direct SHA-256 |

**Never lower the work factor** when many reset requests arrive simultaneously. Bound concurrent KDF tasks and queue depth, rate-limit by token/account/source, and prevent recovery-code brute-forcing. Never store new plaintext passwords in a queue to "hash later" under overload.

After the password changes successfully, the organization must decide on **revoking sessions, refresh tokens, remember-me tokens, credential epochs, and security alerts**. A reset must not automatically grant an authenticated session bypassing MFA; if a product allows login immediately after reset, that must be a separately evaluated authentication design.

## 14. Preventing Account Enumeration and Reset Harassment

A reset request endpoint generally has two paths:

~~~text
Email has an account:    create challenge and potentially send email
Email does not exist:    do not create a challenge for that account
~~~

If the API returns `"Email does not exist"` in the second case but `"Email sent"` in the first, attackers can **enumerate accounts**. Instead, return:

> If this address belongs to an eligible account, we will send password reset instructions.

Neutral messaging must be paired with **controls for timing, HTTP status, rate limits, and email abuse**. Do not send emails to nonexistent addresses merely to make both paths match; doing so turns your system into a spam relay and wastes budget.

Rate-limiting layers should include:

- Limits by IP/source, recipient identifier, account, and global service; do not rely solely on IP due to NAT/botnets.
- Send cooldowns and resend quotas to prevent harassing inbox owners.
- Limits on wrong token/OTP attempts to block guessing and DoS.
- Monitoring request rates, bounces, excessive token issuance, and resets failing near the TTL boundary.
- Token error responses **should not reveal details** like "valid token already used by account X"; classify errors internally for auditing.

An expired token must never be accepted merely because the user solved a CAPTCHA or possesses the email. Conversely, user-friendly retries must not allow requesting unlimited new tokens in a short span.

## 15. When Must a Token Be Invalidated Before Expiration?

A token that is still valid by timestamp must still be rejected when security state changes. Examples:

| Event | Appropriate handling |
|---|---|
| Successful reset using this token | Consume token and reject all reuse |
| Successful reset using another token | Revoke remaining challenges for the account per policy |
| User changes password in an authenticated session | Normally revoke open reset links, as the credential changed |
| New token issued under single-active-token policy | Revoke previous token when issuing/committing the new token |
| Account disabled, deleted, or recovery-locked | Do not allow reset to bypass status restrictions |
| Suspected reset token exposure | Revoke affected challenge and require a fresh recovery flow |
| Recovery email/channel changed | Evaluate revoking challenges sent to the old channel |
| System error while computing new hash or committing | Do not mark reset successful; roll back consistently |

**Cancelling all active tokens after sensitive events** prevents an older link from being used right after the legitimate owner recovers access. Revocation itself also needs auditing and safeguards against abuse that could lock out legitimate users.

## 16. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Token has no `expires_at` | Link remains usable indefinitely | Record TTL and enforce server-side at completion |
| Using client clock to decide expiration | Users/adversaries can alter clock | Server/DB is the authoritative clock |
| Checking only on GET page open | Token may expire before POST submits password | Check **again** right at credential update |
| Wrong boundary condition `now <= expires_at` | Accepts token right at expiry deadline | Enforce `now < expires_at` |
| Relying only on cron to purge expired rows | Expired tokens remain usable before cron runs | Check time at redemption; cleanup is only for storage |
| Using a fixed transaction-start timestamp in long transactions | Could accept expired tokens | Short transactions, current time at final check |
| 6-digit token with no attempt limits | Can be brute-forced online | Strict rate limits and attempt caps; consider high-entropy tokens |
| Token has TTL yet can be reused | Replay after successful reset | Atomic claim/consume and revoke related tokens |
| Storing plaintext reset tokens in DB/logs | DB/log leak grants reset access | Store digest/HMAC, redact URLs, restrict access |
| GET page open automatically consumes token | Email scanners invalidate links or trigger unwanted state | GET has no side effects; intentional POST completes |
| Resend merely extends old token indefinitely | Reset authority persists forever | Issue fresh challenge with revoke/count policy |
| Hashing new password directly with SHA-256 | Easy offline cracking if DB leaks | Salted password KDF with appropriate work factor |
| Not revoking old sessions/tokens after high-risk reset | Adversary keeps access via session/refresh token | Session revocation/epoch per policy |
| UI countdown hits 0 while backend still accepts | Violates expectations and potentially security policy | Server enforces TTL; UI timer is informational only |

## 17. Practice Scenarios

### Scenario A — Reset Page Opened Before Expiration

A token is issued at 09:00 with a 20-minute TTL. The user opens the page at 09:19 and submits the new password at 09:22.

**Assessment:** unless a separate, explicitly designed bounded authority handoff exists, the completion request at 09:22 must be rejected. Opening the page before expiry does not extend the TTL; re-check at commit time. The UI should guide requesting a new token within quotas.

### Scenario B — Email Delayed 18 Minutes

A link has a 20-minute TTL, yet email arrives after 18 minutes. Failure rates climb because users open mail too late.

**Assessment:** do not remove expiration checks or measure TTL from email open time. Monitor email latency, fix queue backlogs, evaluate a more realistic TTL against risk, and provide a quota-protected resend path. Clarify old-token policy when issuing new links.

### Scenario C — Two Tabs Submit Reset with the Same Token

A user opens two reset tabs, entering different passwords in each. Both requests read token state as `unused`.

**Assessment:** only one request may claim the token and update the credential. An atomic transaction checking `consumed_at IS NULL`, `revoked_at IS NULL`, and `expires_at > now` must ensure the other fails. Never let both commit and report success.

### Scenario D — 6-Digit OTP with 2-Minute TTL

The team thinks a 2-minute lifetime means entry attempt limits are unnecessary.

**Assessment:** wrong. A 6-digit OTP has a small candidate space; if the endpoint allows high request rates per second, an adversary can try a huge fraction within two minutes. Enforce strict rate limits and max attempts per challenge/identifier/source, plus escalated protections on repeated failures.

### Scenario E — Resending Email Keeps the Old Link Alive

Every time the user clicks "resend," the system updates the same token's `expires_at` to `now + 30 minutes` with no resend cap.

**Assessment:** the token stays alive forever via repeated extensions. Issue a fresh CSPRNG token with a new TTL, send quotas, and a revocation policy. Even in multi-active-token designs, each older token must retain its **original hard deadline**, never automatically extended.

### Scenario F — Expired Token Still Computes Password Hash

The endpoint accepts an expired token and runs Argon2id before checking the database.

**Assessment:** this wastes CPU/RAM and creates a DoS vector. Perform a preliminary token/TTL check before the KDF, enforce rate limits, and use a bounded pool. Even with a pre-check, still re-verify expiration **in the final transaction** after hashing.

### Scenario G — Reset Succeeds While Other Tokens Remain Usable

An account has three unexpired reset links. The user finishes resetting with link A, while links B and C still work.

**Assessment:** anyone holding old link B could reset the password again. Secure policy normally invalidates remaining reset challenges for the account once one reset succeeds, alongside handling sessions/refresh tokens and security alerts.

### Scenario H — Reset Token and Password Hash Confused

The team assumes a reset token is an "encrypted new password" and writes it into `password_hash` to save one KDF call.

**Assessment:** misdesigned purpose. A reset token only proves authorization to **perform a short-lived action**. The user's newly entered password must be derived with Argon2id/bcrypt/scrypt/PBKDF2 using a **fresh salt** and current policy—never store the token as a long-term credential.

## 18. Acceptance Test Suite for Reset Expiration

| Test case | Expected result |
|---|---|
| Newly issued token, matching purpose, valid account | Allows setting new password within lifetime if other checks pass |
| `now = expires_at - 1 ms` | Not expired if unused/unrevoked |
| `now = expires_at` | **Rejected** |
| `now = expires_at + 1 ms` | **Rejected** |
| Client alters local clock | Cannot extend token validity |
| Page opened before expiry, POST after expiry | Rejected at completion step; credential unchanged |
| Transaction starts before expiry and drags past expiry | Final time check rejects expired token |
| Cleanup job has not yet purged expired tokens | Token is still rejected |
| Consumed token whose TTL has not elapsed | Subsequent use rejected |
| Two concurrent requests using the same token | At most one commit updates the credential |
| Resend under single-active-token policy | New token gets new TTL; old token revoked immediately |
| Emails arrive out of order | Policy-compliant behavior, helpful message, revoked link rejected |
| High-entropy token with URL-safe encoding | Works while valid; never leaked in logs or plaintext DB |
| Repeated wrong entries for short OTP | Rate limit / attempt cap enforced despite short TTL |
| Password changed via another path | Old reset tokens revoked per policy |
| Tampered token, wrong purpose, or wrong account | Rejected without leaking account details |
| Email scanner issues GET on link | Does not consume token, change credential, or grant session |
| POST with valid token, DB update fails | Transaction rolls back; token not consumed as successful |
| Token expires while password KDF is running | Does not commit reset or overwrite hash |
| New hash after reset | Fresh CSPRNG salt, current work factor, verifies new password |
| Reset after account compromise | Session/token revocation policy triggers, with audit and notice |
| Nonexistent email vs. account email | Client cannot easily enumerate accounts via response, HTTP status, or timing |
| Spike in reset request traffic | Rate limits, email quotas, queue/KDF pools stay within budget |
| Inspect logs/analytics/backups | No plaintext passwords, raw reset tokens, or peppers |

When testing expiration, **do not write tests that actually sleep 20 minutes** for a single assertion. Use a **controllable test clock** or reliable mocked time source to test before, exactly at, and after expiry, along with database race tests. In integration tests, ensure app and DB time logic follow the same policy.

## 19. Production Readiness Design Checklist

- [ ] Reset tokens have `issued_at`, `expires_at`, purpose/account binding, and controlled consumed/revoked states.
- [ ] TTL is chosen for risk and channel latency rather than copying an illustrative number blindly.
- [ ] Expiration is verified by the **server** on completion POST and inside the atomic credential update, not just on GET/UI.
- [ ] Boundary `now >= expires_at` is treated as expired, with tests before, at, and after the cutoff.
- [ ] Decisions never depend on client clocks, cron cleanup, or stale transaction-start timestamps.
- [ ] Tokens use high CSPRNG entropy; short OTPs enforce strict guessing limits.
- [ ] Tokens are usable **at most once**, blocking replay and concurrent races via transactions.
- [ ] Tokens are stored in the database as an appropriate digest/HMAC; raw tokens never enter logs, analytics, or backups.
- [ ] GET link opens never consume tokens or change passwords; reset page enforces HTTPS and protects referrer/cache/third-party scripts.
- [ ] Resends have quotas, issue new tokens, and follow an explicit old-token revocation or multi-active-token policy.
- [ ] Expired, used, and revoked tokens are rejected; external responses leak neither accounts nor sensitive state.
- [ ] Email delivery latency, expired-reset rates, queues, and delivery failures are monitored to support user experience.
- [ ] New passwords are hashed with approved Argon2id/bcrypt/scrypt/PBKDF2 and a **fresh salt**, with no plaintext persisted.
- [ ] CPU/RAM concurrency limits exist for password KDFs alongside rate limits, without lowering work factors under load.
- [ ] Successful reset revokes other tokens/sessions/login tokens per policy without automatically bypassing MFA.
- [ ] Auditing/outbox and consistent error handling exist, never reporting success before commit.
- [ ] Clock skew, slow mail, resends, races, GET scanners, token replay, KMS/DB failures, and account enumeration have all been tested.

**Conclusion:** **Reset expiration** bounds the authorization lifetime of a recovery challenge, not merely a countdown timer on a web page. A secure reset link must derive its TTL from a trusted server clock, **expire strictly at the cutoff**, re-verify at commit time, and **never succeed a second time**. Resends should issue fresh challenges under quotas, and setting a new password still requires a password KDF with a **unique random salt and approved work factor**. Combining high-entropy tokens, attempt limits, URL/email protection, atomic transactions, and post-recovery session management keeps the password reset flow secure while remaining usable for legitimate users.
