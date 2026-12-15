# Password reset — Designing a secure password reset workflow

Users forgetting their passwords is a normal operational event, yet the password reset workflow can become a shortcut for account takeover. An attacker does not need the old password if they can control the recovery email, guess a token, trick the helpdesk, replay a link, or exploit sessions created after the reset. Therefore, **password reset is a high-risk authentication and account recovery flow** that must be designed with proof of possession, time limits, replay protection, and revocation capability.

This lesson belongs to the **Password authentication** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. It connects passwords with credentials, MFA, passkeys, tokens, sessions, identity linking, and account recovery, while defining trust boundaries and defenses against phishing, replay, guessing, and login abuse.

## 1. Learning outcomes

After this lesson, learners can:

- Distinguish **password reset**, **password change**, **account recovery**, and **unlock account**.
- Model the participants, assets, recovery evidence, and trust boundaries of a reset flow.
- Design a random, sufficiently strong, time-limited, purpose-bound, single-use reset token.
- Protect email reset links, endpoints, browsers, and callbacks from token leakage, CSRF, replay, open redirects, and account enumeration.
- Store new passwords with dedicated password hashing and apply a sensible password policy.
- Specify session/token revocation, security notifications, MFA preservation, and support handling after a password is reset.
- Write acceptance and test criteria for success, failure, concurrency, and abuse scenarios.

## 2. Distinguishing reset, change, and recovery

These functions are related, yet they do not carry the same assurance conditions:

| Concept | Scenario | Evidence typically required |
| --- | --- | --- |
| **Password change** | User is logged in and wants to change their password | Valid session, typically requiring current password entry or risk-based reauthentication/step-up |
| **Password reset** | User does not know or cannot use their current password | Verified recovery token/link or alternative recovery proof |
| **Account recovery** | User loses access to login methods, potentially including MFA/passkeys | Risk-based process proving account control, potentially requiring multiple sources of proof or controlled support |
| **Account unlock** | Account locked due to policy or suspected abuse | Inspect lock cause, verify requester, and clear lock condition |

A successful reset only proves that the user satisfied the conditions of the **reset process**. It does not by itself prove legal identity, re-verify MFA, prove administrative authority, or justify automatically linking external accounts. If a user loses both their password and their MFA method, a recovery flow with appropriate assurance is needed rather than merely sending an email and disabling MFA.

## 3. Security objectives and threat model

A reset flow must balance three goals:

1. **Recoverable:** the legitimate account owner can regain access when they forget their password.
2. **Resistant to takeover:** someone lacking appropriate proof cannot change another person's password.
3. **Resistant to disruption abuse:** attackers cannot easily lock out accounts, invalidate legitimate links, or overwhelm the helpdesk with reset requests.

### Assets to protect

- New passwords and password hash records.
- Reset tokens, reset URLs, verification codes, and pending reset transactions.
- Recovery email addresses/phone numbers and their verification status.
- Active sessions, refresh tokens, access tokens, and registered devices.
- Other credentials such as passkeys, TOTP seeds, recovery codes, certificates, or keys.
- Security logs and investigative data.

### Threat actors and attack paths

| Actor | Potential attack paths |
| --- | --- |
| Automated bots | Account enumeration, reset spamming, token guessing, or endpoint overload |
| Phishers | Tricking users into clicking fake links and entering tokens/new passwords on spoofed pages |
| Email compromiser | Receiving the reset link and changing the account password |
| Session hijacker | Using an existing cookie to change the recovery email or request a reset |
| Insider / compromised helpdesk | Bypassing verification, resetting MFA, or changing recovery channels |
| Attacker with log/database access | Extracting reset tokens, password hashes, or verification data |

### What to prevent

- Non-owners of the recovery channel resetting a password.
- Guessing, stealing, replaying, or cross-account use of reset tokens.
- Using a reset token to log in, call APIs, or alter MFA outside the reset purpose.
- Reset requests disclosing whether an account exists.
- Reset links redirecting to malicious domains or leaking tokens via logs/referrers/analytics.
- Old sessions or stolen refresh tokens remaining active after a successful reset.
- Password resets inadvertently deleting MFA, passkeys, or altering recovery email/phone numbers.

## 4. Password reset overview flow

A typical email reset flow:

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant A as Application
    participant DB as Account/Token Store
    participant M as Email Service
    U->>B: Select Forgot Password
    B->>A: Submit account identifier
    A->>A: Generic response, apply rate limit
    A->>DB: Create reset token if account is eligible
    A->>M: Send email with reset link
    M-->>U: Recovery email
    U->>B: Open link
    B->>A: GET reset page
    A->>A: Preliminary check, create bounded reset transaction
    A-->>B: Display new password form
    U->>B: Enter new password
    B->>A: POST complete reset
    A->>DB: Verify token, hash password, consume token atomically
    A->>DB: Revoke sessions/tokens per policy, record audit
    A-->>B: Completion notice, require login
    A->>M: Send password change notification
```

The diagram shows a conceptual flow. How the token is held in the URL, exchanged for a reset transaction, cookie handling, and CSRF protection must be adapted to your web/BFF/mobile architecture. The key invariant is that **only an authorized completion step may change the password**, and the token must be verified for its exact purpose and consumed once.

### Key steps

1. The user submits an email/username or supported identifier.
2. The service responds in a way that does not disclose whether the account exists.
3. If the account has a valid recovery channel, the system generates a random token and sends the link via the verified channel.
4. The user opens the link and sees a secure reset page; loading the page must not change the password on its own.
5. The user enters the new password; the server checks the token, password policy, account status, and transaction validity.
6. The server stores the new password hash, marks the token used in the same atomic transaction, and revokes related sessions/tokens per policy.
7. The system sends a change notification via an appropriate channel and requires fresh login.

If the user does not complete the flow, the token expires, or the transaction fails, the current password remains unchanged and the system does not create an authenticated session.

## 5. Reset token design

A reset token is a **bearer capability**: anyone holding a valid token can execute the reset action within the granted scope. Therefore, the token must be designed as a high-value authentication secret.

### 5.1. Generating sufficiently strong random tokens

- Use a cryptographic random number generator (CSPRNG); never use timestamps, sequential numbers, unsuitable UUIDs, or values derived from email/user IDs.
- Tokens should have high entropy; a common implementation choice is 32 random bytes (256 bits), Base64url-encoded for inclusion in a link.
- Each request creates an independent token; never reuse tokens across users or between resets and other purposes.
- Never embed emails, passwords, user IDs, or personal data directly inside the token.

Illustrative example:

```ts
const rawToken = secureRandomBytes(32);
const tokenForLink = base64urlEncode(rawToken);
const tokenDigest = sha256(rawToken);
```

This is pseudocode: `secureRandomBytes`, `base64urlEncode`, and `sha256` represent responsibilities to be implemented with trustworthy libraries. With a properly generated high-entropy token, storing a digest using an appropriate cryptographic hash is usually sufficient to avoid storing the raw token; HMAC with a separately managed key may be used if the threat model requires extra protection when the database is exposed.

### 5.2. Server-side token storage

A reset token record may include:

| Field | Purpose |
| --- | --- |
| `token_digest` | Hash/HMAC value used to look up and verify the token |
| `user_id` | Target account determined server-side |
| `purpose` | Fixed value such as `PASSWORD_RESET` |
| `created_at`, `expires_at` | Creation and expiration timestamps |
| `consumed_at` | Time used; null if not yet consumed |
| `revoked_at` | Early revocation timestamp if applicable |
| `request_context` | Minimal metadata for investigation/rate limiting, without secrets |

There is no need to store raw tokens in the database or logs. Do not trust a `user_id` submitted by the browser on completion; the target account must be derived from the verified token record. A reset token must have an **explicit purpose** and must not be usable as an access token, session token, or other recovery token.

### 5.3. Expiration and single-use

- Choose a short TTL matching risk, email delivery latency, and UX. A range such as 15–60 minutes may be a starting point for evaluation, not a universal standard for every product.
- Expired, consumed, or revoked tokens must be rejected.
- Token verification and marking as consumed must be atomic so two concurrent requests cannot both succeed.
- After a successful reset, invalidate other active reset tokens for the same account per policy.
- Limit pending tokens and request counts; prevent outsiders from continuously issuing requests that invalidate the legitimate owner's link.

Do not lock an account or invalidate every pending link simply because an unverified new reset request arrived. If a policy keeps only the latest link, evaluate the risk of attackers spamming requests to prevent the real user from using the link they already received.

### 5.4. Opaque token vs. JWT?

For password resets, random opaque tokens are usually easier to manage: the server looks up the record and knows which account the token belongs to, its purpose, whether it is unexpired, and whether it has been used. Self-contained JWTs can verify signatures, yet **struggle to guarantee single-use and immediate revocation without server-side state**. If JWTs are used, a state store or equivalent mechanism is still needed to prevent replay and control lifecycle.

## 6. Protecting email reset links and browsers

Email is a common recovery channel, yet not absolute proof of identity. A reset link proves the user exercising the link controls the mailbox/receiving channel at that moment according to the system model. If email is compromised, the reset flow can be abused.

### 6.1. Building URLs from a trusted origin

- Use a canonical domain configured in the application, e.g., `https://accounts.example.test/reset`.
- Never construct links by concatenating `Host` or `X-Forwarded-Host` headers directly from incoming requests; configure proxies/trusted hosts explicitly.
- Do not allow `returnUrl` parameters or post-reset redirects to point arbitrarily to external domains.
- Ensure HTTPS and valid certificates; never send reset links over HTTP.

Host header poisoning can cause emails to contain links pointing to an attacker-controlled domain. Users click the link and leak their reset capability to the spoofed domain. The reset domain must be fixed in configuration and tested behind reverse proxies/load balancers.

### 6.2. Limiting token leakage

Tokens in URLs can appear in browser history, proxy/access logs, analytics systems, screenshots, referrers, or error reports. Measures include:

- Never write tokens to logs, telemetry, tracing, analytics, or error messages.
- Set `Referrer-Policy: no-referrer` on the reset page; do not load unnecessary third-party scripts, images, or resources.
- Use `Cache-Control: no-store`, strict CSP, and HTTPS.
- Do not carry the token into subsequent navigation URLs; after creating a bounded reset transaction, redirect to a clean URL without the token.
- Restrict log access and configure infrastructure so sensitive query strings are not recorded.
- Avoid copying tokens to the clipboard or displaying the full token in the UI.

A token in a query string is not automatically insecure if proper controls are in place, yet it is a leakage vector that must be addressed. Using fragments or client-side token exchange also carries trade-offs; the choice must fit the architecture and avoid passing secrets to untrusted JavaScript.

### 6.3. Link scanners and HTTP GET

Email gateways, antivirus tools, or preview features may automatically open links to inspect them. Therefore:

- **GET must never perform the final action** such as changing the password, logging in, irreversibly consuming the token, or invalidating sessions.
- GET may run preliminary validation and display the confirmation page; if needed, create a short-lived reset transaction bound to the browser.
- Only a POST submitted after explicit user action may execute the reset; re-verify the token/transaction and enforce CSRF protection.
- If a scanner opens the link first, the token must still remain usable by the account owner afterward, unless the scanner actually completed an authorized action (which should never happen via GET alone).

### 6.4. Confirming the account and avoiding accidental resets

Before the user enters a new password, the UI should show which account the link applies to using partially masked info, such as `a***@example.test`. This helps reduce confusion when users have multiple emails or tabs open. Do not expose excessive personal data, and do not auto-login users after a reset.

## 7. Preventing account enumeration and reset request abuse

When a user enters an email, the response must not reveal whether an account exists. For example:

> If an account exists for this address and is eligible to receive instructions, we will send an email with next steps.

Apply the same message, response code, and nearly equivalent timing behavior for existing and nonexistent accounts. Email delivery can be queued asynchronously to avoid noticeable timing differences.

### Rate limiting

Limit across multiple dimensions:

- Target address/account requested for reset.
- IP, network range, or device signals.
- Number of requests per time window and number of emails sent.
- Anomalous patterns such as probing many addresses, repeated payloads, or automation.

Do not limit solely by IP because bots can distribute sources; nor permanently lock accounts simply because outsiders trigger many reset requests. Consider CAPTCHA or additional risk-based challenges while avoiding unnecessary friction for all users.

### Do not turn reset into a DoS tool

- A reset request must not automatically lock the account or terminate active sessions.
- Do not invalidate all valid links upon receiving a new unverified request.
- Do not alter the recovery email/phone simply because a requester knows a username.
- Do not leave email-sending endpoints unbounded.
- Monitor spikes and apply load shedding while preserving legitimate owners' ability to recover.

## 8. Validating new passwords and secure storage

Once a reset token is valid, the server must enforce the current password policy just like regular password creation/change flows.

### Password policy

- Encourage long, unique passwords that work smoothly with password managers.
- Allow pasting and autofill; do not impose low character limits that reduce entropy.
- Check new passwords against lists of common, guessable, or breached passwords when feasible.
- Avoid rigid composition rules like mandating one uppercase letter, one digit, and one special character without risk justification; such rules often drive predictable patterns.
- Do not force periodic rotation without signs of exposure or specific requirements; frequent forced changes can lead users to pick weaker passwords.
- Disallow reusing the current password or recent passwords if required by policy/risk, and never reveal old passwords to users or support staff.

### Storing the new password

Never store plaintext passwords or reversible encryption. Use dedicated password hashing:

- **Argon2id** is often the suitable choice for new systems when supported by libraries and environments.
- scrypt, bcrypt, or PBKDF2 can be used when compatibility/deployment requirements apply; choose sufficiently strong parameters per current guidance and measure performance.
- Each password needs a unique random salt. Good password hashing libraries normally manage salts and parameters inside the encoded hash.
- Pepper is an optional extra layer if managed separately in a KMS/secret manager; pepper does not replace salt and is not mandatory in every system.
- When users log in or reset again, hash parameters can be upgraded per policy (rehash on next authentication).

Pseudocode example:

```ts
async function storeNewPassword(userId, newPassword) {
  validatePasswordPolicy(newPassword);
  await rejectIfCommonOrBreached(newPassword);

  const passwordHash = await argon2idHash(newPassword, {
    salt: secureRandomBytes(16),
    parameters: configuredPasswordHashParameters()
  });

  await database.transaction(async (tx) => {
    await tx.updatePasswordHash(userId, passwordHash);
    await tx.incrementCredentialVersion(userId);
    await tx.revokePendingPasswordResetTokens(userId);
    await tx.recordSecurityEvent("PASSWORD_RESET_COMPLETED", userId);
  });
}
```

This is pseudocode, not fixed API calls. Argon2id libraries normally generate and embed the salt inside the hash string; passing an explicit salt here only illustrates the unique random salt requirement. Updating the password, incrementing credential version, and consuming the reset token must be designed within **one consistent transaction**; separating them risks leaving the token reusable after the password has changed.

## 9. Completing reset: tokens, sessions, and other credentials

Password reset does not end when the new hash is written. The system must decide which credentials and sessions are affected.

### After a successful reset

- Mark the reset token used and invalidate other reset tokens per policy.
- Revoke active refresh tokens and login sessions, or increment credential/session versions so old sessions are rejected.
- Evaluate active access tokens: self-contained JWTs may remain valid until `exp` unless APIs check revocation status.
- Revoke "remember me" sessions, trusted devices, and app passwords if required by policy.
- Send a notification via verified channels stating that the password changed; the notification must not include the new password or token.
- Require the user to log in again with the new password; **do not automatically log them in** solely because the reset token was valid.
- Record an audit event with user ID, timestamp, recovery method, and correlation ID; never log raw tokens.

### Do not alter MFA/passkeys automatically

Resetting a password does not mean the user lost MFA. Do not automatically delete TOTP, passkeys, security keys, certificates, or recovery codes. If a user lost their second factor, that is a separate account recovery request requiring appropriate proof.

If a reset is detected via a higher-risk channel, require additional verification before allowing new credentials to be added, recovery email/phone changes, or sensitive transactions.

### Credential version and session revocation

One implementation pattern stores `credential_version` or `session_version` on the account. On reset, increment the version; sessions/tokens referencing an old version are rejected if services validate the version. This enables centralized revocation, yet requires APIs to check state/version frequently enough. If APIs only verify JWT signatures locally, incrementing a database version has no automatic effect.

Organizations must define the maximum time window from reset completion until old sessions lose access, and test it across real services/APIs.

## 10. Trust boundaries and data flow

```mermaid
flowchart TD
    U[User] --> B[Browser / Device]
    B -->|Request reset| A[Reset service]
    A -->|Create token digest + TTL| T[(Reset token store)]
    A -->|Link via verified channel| E[Email/SMS provider]
    E --> U
    B -->|GET reset page| A
    A -->|Create bounded transaction| P[(Pending reset session)]
    B -->|POST new password + proof| A
    A -->|Hash password, consume token| T
    A -->|Update credential version| D[(Account database)]
    A -->|Revoke sessions/tokens| S[(Session/token store)]
    A -->|Security notice| E
```

Trust boundaries:

- **User ↔ device:** devices can be shared, infected with malware, or left unlocked.
- **Device ↔ application:** requests can be tampered with; never trust client-asserted user IDs, token purposes, or reset-completed state.
- **Application ↔ email/SMS provider:** protect API credentials, recipient addresses, and message contents; providers may log or process data under their own policies.
- **Application ↔ reset token store:** only necessary services may access digests/state; raw tokens need not be stored.
- **Application ↔ account/session store:** password hash updates, token consumption, and session revocation must be consistent.
- **Helpdesk ↔ admin systems:** support permissions require restriction, auditing, and independent verification; staff must not see passwords or tokens.

## 11. Pseudocode: requesting and completing a reset

The following example illustrates opaque tokens, server-side digest storage, and POST completion. Library functions are named by responsibility for readability.

```ts
async function requestPasswordReset(emailInput, requestContext) {
  const normalized = normalizeAccountIdentifier(emailInput);
  const user = await findEligibleAccount(normalized);

  if (user && await maySendReset(user.id, requestContext)) {
    const raw = secureRandomBytes(32);
    const token = base64urlEncode(raw);
    const digest = sha256(raw);

    await resetStore.create({
      tokenDigest: digest,
      userId: user.id,
      purpose: "PASSWORD_RESET",
      expiresAt: nowPlusConfiguredTTL(),
      consumedAt: null
    });

    const link = buildUrlFromConfiguredOrigin(
      "/reset-password",
      { token }
    );
    await emailQueue.enqueuePasswordReset(user.verifiedEmail, link);
  }

  // Identical message for existing and nonexistent accounts.
  return acceptedGenericResponse();
}

async function completePasswordReset(token, newPassword, resetContext) {
  const digest = sha256(base64urlDecode(token));
  validatePasswordPolicy(newPassword);
  await rejectIfCommonOrBreached(newPassword);

  await database.transaction(async (tx) => {
    const reset = await tx.lockResetByDigest(digest);
    if (!reset ||
        reset.purpose !== "PASSWORD_RESET" ||
        reset.consumedAt ||
        reset.revokedAt ||
        reset.expiresAt <= now()) {
      throw new Error("INVALID_OR_EXPIRED_RESET");
    }

    await tx.updatePasswordHash(
      reset.userId,
      await passwordHash(newPassword)
    );
    await tx.markResetConsumed(reset.id, now());
    await tx.revokeOtherResetTokens(reset.userId);
    await tx.incrementCredentialVersion(reset.userId);
    await tx.revokeSessionsAndRefreshTokens(reset.userId);
    await tx.recordSecurityEvent(
      "PASSWORD_RESET_COMPLETED",
      reset.userId,
      resetContext.correlationId
    );
  });

  await notifyPasswordChangedWithoutSecrets();
  return requireFreshLogin();
}
```

This is a conceptual example; real implementations must handle malformed token decoding, expirations, request limits, browser-bound reset transactions, CSRF, email retries, post-commit notification failures, and per-service revocation mechanisms. `lockResetByDigest` must guarantee that two concurrent requests cannot consume the same token. Avoid long-running network calls inside database transactions when they can be decoupled via post-commit outbox/events.

**Note:** the pseudocode illustrates logical boundaries; email delivery should use an outbox/queue so post-commit events are processed reliably. Notifications must not leak tokens or passwords. In production, store only the token digest; `notifyPasswordChangedWithoutSecrets` neither needs nor should receive the token.

## 12. Helpdesk and manual recovery

Not every user retains access to their email or phone. Some cases require support staff or special verification procedures. This is a high-value attack vector because it can bypass technical controls.

### Rules for helpdesk

- Never ask users to read passwords, OTPs, recovery codes, or tokens to staff.
- Never reset MFA based solely on email, name, phone number, or easily discoverable public data.
- Use an approved verification workflow relying on proof independent of the lost channel.
- Enforce least privilege; sensitive actions may require secondary approval or a waiting period.
- Audit who requested, who verified, who executed, reason, timestamp, and affected account.
- Send notifications to previously verified channels whenever email, phone, MFA, or credentials change.
- Maintain a dispute process if an account owner reports an unauthorized reset.

### Unsafe practices

- Sending temporary passwords via email/chat and leaving them active long-term.
- Letting support agents view or set passwords on the user's behalf.
- Allowing MFA bypass simply because the user no longer has their phone.
- Using security questions with answers easily searched online as the sole proof.
- Allowing recovery email changes and password resets during the same call without independent verification.

## 13. Practical scenario: SaaS account with forgotten password

A SaaS platform allows users to log in with email + password and optionally enroll passkeys. A user forgets their password while retaining access to their corporate email.

**Appropriate flow:**

1. The user enters their email on the "Forgot password" page.
2. The application always returns a generic notice; if the account exists and is eligible, a queue sends a reset link to the verified email.
3. A random token is stored as a digest bound to the user ID, reset purpose, and expiration.
4. When opened, GET only renders the reset page; it neither alters the password nor permanently consumes the token.
5. The user sets a new password; POST verifies the token, CSRF/transaction, password policy, and account status.
6. The server updates the password hash, marks the token used, revokes sessions/refresh tokens per policy, and logs the event.
7. The user receives a password change notification and must log in again. Registered passkeys remain intact.

**If email is compromised:** the reset link could fall into an attacker's hands. For high-risk accounts, organizations may require additional evidence or different recovery policies. Email cannot be treated as a strong phishing-resistant factor; assurance depends on how the mailbox itself is protected.

**If an attacker spams resets:** the service throttles sending, keeps responses generic, and does not lock the account. The real user can still log in with their current password/passkey while fake reset requests are handled.

**If a link scanner opens the reset link:** GET makes no final state change, so the user can still open the email and complete the reset via POST.

## 14. Acceptance and testing criteria

| Scenario | Expected outcome |
| --- | --- |
| Reset requested for existing vs. nonexistent email | Equivalent public responses, without disclosing existence |
| Token generated | Sufficiently strong random token with purpose, user binding, TTL, and server-side digest |
| Wrong, expired, used, or revoked token | Rejected; password and sessions remain unchanged |
| Two concurrent completion POSTs using the same token | At most one request succeeds |
| GET reset link accessed by email scanner | Does not change password or consume token in a way that breaks the user's link |
| Host header tampered | Email still uses configured origin, never generating links to arbitrary domains |
| Reset URL sent with external redirect | Rejected or restricted to safe internal paths |
| Token in logs/analytics/referrer | Not logged or leaked; verify log configuration and headers |
| CSRF or POST from disallowed origin | Rejected; password hash unchanged |
| Weak or blocklisted new password | Rejected with helpful guidance, without leaking sensitive data |
| Successful password reset | Stores new password hash, consumes token, and logs audit consistently |
| Reset completed | Old sessions/refresh tokens revoked within published policy window |
| User has passkey/MFA | Password reset does not automatically remove passkeys/MFA or recovery methods |
| Helpdesk reset lacking proof | Not executed; request logged and recovery process applied |
| Outsider spamming reset requests | Rate limiting engages; account is not locked nor valid links lost over unverified requests |
| Email send fails after creating reset record | Clear retry/outbox or handling state; no token leaked in error logs |

### Security and operational testing

Beyond unit/integration tests, verify:

- Is the token genuinely unpredictable and absent in plaintext from databases/logs?
- Can a token be used for another account or another purpose?
- Can a reset be completed after the token is used or expired?
- Does a successful reset revoke sessions across all related APIs/applications?
- Can email links be redirected or leaked via third-party resources?
- Do scanners/prefetchers invalidate the token before the user opens the link?
- Can reset requests enumerate accounts or cause denial of service?
- Can helpdesk bypass verification without audit/approval?

## 15. Effectiveness monitoring metrics

| Category | Suggested metrics | Meaning |
| --- | --- | --- |
| Experience | Reset completion rate, time from request to completion, token expiration rate | Detects slow email delivery, poor UX, or unsuitable TTL |
| Security | Invalid/reused token counts, suspicious resets, unauthorized reset reports | Detects replay, token guessing, and recovery channel takeover |
| Anti-abuse | Requests per IP/account, rate-limit hit rate, email bounces | Tracks bot/spam traffic and deliverability |
| Post-reset | Sessions/tokens still active after reset, revocation latency | Verifies guarantees blocking old access |
| Support | Reset tickets, helpdesk intervention rate, rejected bypass attempts | Spots usability friction or internal weaknesses |
| Account | Email/MFA/passkey changes following reset, takeover incidents | Detects resets used as stepping stones to takeover |

Do not optimize solely for reset completion rate. Raising completion by removing MFA, auto-logging users in, or loosening verification weakens security. Interpret metrics alongside takeover reports, false positives, and support cost.

## 16. Self-check exercise

An invoicing application allows users to log in with passwords, MFA, and passkeys. Email is the primary recovery channel. Support staff may resend reset links, but may not view passwords.

Design the reset flow and answer:

1. Which assets besides the password hash require protection? List at least five.
2. What entropy, TTL, purpose, user binding, and consumption state should the reset token have?
3. How do you prevent account enumeration and prevent attackers spamming requests from locking users out?
4. When an email scanner opens a link via GET, how must the system respond?
5. After a successful reset, which sessions/tokens should be revoked? Should MFA/passkeys be deleted?
6. If email is compromised, what other evidence might be needed for recovering an administrative account?
7. Write at least five test cases proving tokens cannot be replayed, CSRF cannot change passwords, and old sessions are invalidated.

**Evaluation hint:** a solid solution distinguishes reset from recovery, states how trustworthy the recovery channel is, describes server-side token checks, atomic hash updates and token consumption, old session handling, notifications, and support paths. No single TTL or recovery channel fits every risk level.

---

**Key takeaway:** password reset is a transaction that re-grants control of an account. Tokens must be **random, purpose-bound, time-limited, single-use, and protected from leakage**; new passwords must use dedicated hashing; old sessions must be handled per policy; and MFA and recovery methods must never be accidentally downgraded. A secure reset flow lets legitimate owners return without creating an easily hijacked bypass.
