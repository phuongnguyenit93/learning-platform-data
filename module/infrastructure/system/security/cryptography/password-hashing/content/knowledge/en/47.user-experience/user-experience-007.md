# Usable Yet Secure Password Reset

## Why Does the Password Reset Experience Require Careful Design?

Forgetting a password is a normal occurrence. If the recovery process is confusing, users may submit repeated requests, choose weak passwords, ask support to bypass verification, or look for ways around the workflow. Conversely, an overly lax reset flow can allow an attacker to take over an account merely by knowing an email address or username.

In a password hashing system, password reset is a high-privilege credential-change flow. When a user sets a new password, the server must compute a new password hash using the current algorithm and parameters, with a freshly generated random salt. The system cannot—and does not need to—decrypt the old hash to recover the old password. The reset process must also prove the requester controls a registered recovery channel, protect the reset token as a temporary credential, and clearly notify the account owner of the outcome.

A good experience lets users complete the task in a few clear steps, provides guidance when links expire, and avoids leaking account information. Security controls must run consistently on the server, even when the UI is bypassed or API calls are sent directly.

## Secure Password Reset Flow

A common email-based flow can be structured as follows:

1. On the sign-in screen, the user selects **Forgot password?** and enters their email address or username.
2. The server returns the exact same message for any syntactically valid input, whether or not an account exists. For example: "If this matches an account, we will send password reset instructions."
3. If an account exists and the request passes anti-abuse checks, the system generates a single-use random token, stores the necessary record, and sends a link to the verified recovery address.
4. The user opens the link, views the password reset page, and enters a new password. The page clearly explains password requirements, allows revealing the password if needed, and supports password managers.
5. When the user submits the form, the server verifies the token is still valid and unused, enforces password policy, computes a new hash, and consumes the token in an atomic operation.
6. The system revokes remaining active reset tokens and sign-in sessions according to policy, then sends a notification that the password was changed.

```mermaid
sequenceDiagram
    actor U as User
    participant W as UI
    participant A as Auth Service
    participant D as Database
    participant M as Email Service
    U->>W: Request password reset
    W->>A: Submit account identifier
    A->>D: Look up account and apply rate limits
    A->>D: Create token record if eligible
    A->>M: Send reset link
    A-->>W: Generic response
    U->>W: Open link and enter new password
    W->>A: Submit token and new password
    A->>D: Verify token, update hash, and consume token
    A->>D: Revoke sessions and other reset tokens
    A-->>W: Confirm change
    A->>M: Send security notification
```

In this flow, the email carries only a short-lived verification link or code. Never send the current password, a new password, or a temporary password that allows direct sign-in via email.

## Protecting Password Reset Tokens

A reset token is a bearer credential: anyone holding a valid token can attempt to set a new password within the scope the token permits. Therefore, protect the token like a password during the short window it remains valid.

### Generate High-Entropy Tokens

Generate tokens using the platform's cryptographic random number generator (CSPRNG), never timestamps, auto-incrementing numbers, unsuitable UUIDs, or predictable values. A common choice is 32 random bytes, URL-safe Base64-encoded for inclusion in links. With 256 bits of randomness, guessing a token by random trial is infeasible in practice.

Tokens must be bound to the specific account and specific purpose, such as `password_reset`. Never reuse the same token for email verification, sign-in, or changing security settings. If the token is sent as an OTP code instead of a link, select an appropriate length and lifetime and strictly limit attempts because short OTPs have a smaller guessing space than long tokens.

### Store Only the Token Hash

When creating a token, the server sends the raw value via the recovery channel and stores a digest of the token in the database. Because the token has high entropy and was randomly generated, a fast cryptographic hash function like SHA-256 can be used to store the digest. This differs from human-chosen passwords: passwords have low entropy and require slow, salted, computationally expensive password hashing like Argon2id, scrypt, bcrypt, or PBKDF2.

Illustrative pseudocode example:

```text
raw_token = CSPRNG(32 bytes)
token_for_url = BASE64URL_ENCODE(raw_token)
token_digest = SHA256(raw_token)

database.insert({
    account_id: account.id,
    purpose: "password_reset",
    token_digest: token_digest,
    created_at: now,
    expires_at: now + short_lifetime,
    consumed_at: null
})

send_email(account.verified_recovery_address, reset_link(token_for_url))
```

This pseudocode only illustrates the principle. In production, use maintained cryptographic libraries and encode and compare values using the platform's safe APIs. Never log `raw_token`, full links, or digests to application logs.

### Short Lifetime and Single Use

Set a lifetime long enough for users to open their email and complete the task, yet short enough to limit the window of abuse. Depending on risk level, a system might start testing around 15–30 minutes and tune based on completion metrics and threats. This is an example configuration, not a mandatory number for every product.

Tokens must be rejected if expired, already used, revoked, mismatched to the account, or wrong purpose. Upon issuing a new token, the organization can revoke older reset tokens for the same account so multiple links do not concurrently grant password-change authority. The UI should clearly explain how to request a new link when a token expires.

Token verification and consumption must be safe under concurrent requests. Only one request may succeed. Use a transaction and conditional update—for example, updating the token record only when `consumed_at IS NULL` and `expires_at > now`, and rejecting the operation if not exactly one row was updated. Updating the password hash and marking the token consumed should occur within the same transaction to prevent half-completed states.

### Limit Token Leakage Through Browsers and Downstream Systems

Reset links often contain tokens in URLs, so limit where the token can be recorded or forwarded:

- Use HTTPS and the official domain exclusively. Never construct reset URLs from an arbitrary `Host` header supplied by the incoming request.
- Never redirect to an arbitrary user-supplied URL after a reset; if redirection is needed, accept only allowlisted destinations.
- Scrub tokens from access logs, analytics logs, error tracking systems, and support tools. Avoid logging full query strings or paths containing tokens.
- Set `Referrer-Policy: no-referrer`, avoid loading third-party scripts, images, fonts, or content on the reset page, and exclude tokens from analytics.
- After reading the token, you may clean the URL in the address bar to remove the sensitive value from subsequent browsing history; this does not replace server-side controls.
- Never allow a `GET` request to consume the token or change the password. Some email security scanners prefetch links automatically; `GET` should only render the page and perform preliminary validation. Process the change only after an explicit `POST` form submission by the user.

## Preventing Account Enumeration and Reset Abuse

Attackers can use the forgot-password screen to test whether an email is registered, flood inboxes with unwanted emails, or exhaust processing resources. Both UI and API must curb these risks.

### Do Not Reveal Account Existence

For syntactically valid addresses, use the same message, status code, and response structure regardless of whether an account exists. Avoid messages like "Email not found" or "Account is locked". Small differences in response timing can also aid enumeration; avoid predictable branching and benchmark response timing in realistic environments.

A generic message does not mean hiding every error. If an address has invalid syntax, the UI can guide the user to fix it before submitting. If the system fails to send email due to infrastructure issues, return an appropriate service error without confirming account existence. Emails are sent only to verified recovery channels and never appear in the browser response.

### Multi-Dimensional Rate Limiting

Apply rate limits by normalized account or identifier, IP address, device or risk signals, and global system volume. Progressive delays, CAPTCHAs, or additional verification steps can be applied when automation is detected. Thresholds must be tuned to normal traffic, shared networks, and real-world threats.

Do not lock an account solely because many reset requests arrive. Attackers can intentionally flood requests to block the legitimate owner from signing in, creating a denial-of-service attack. Throttle email sending and token creation, while preserving a clear recovery path for legitimate users. The response confirming the request was received should return quickly and consistently, even if the system suppresses sending additional emails due to rate limits.

Rate-limit token verification attempts and monitor anomalous patterns. Long random tokens make guessing practically impossible, yet rate limiting still reduces load and surfaces abuse. Avoid limiting solely by IP because many users can share one IP and attackers can distribute requests across many IPs.

## Creating a New Password Users Can Safely Adopt

The new-password screen should help users pick a strong secret without causing frustration or encouraging unsafe workarounds.

- Allow long passwords and passphrases; set a large enough maximum bound to support password managers and avoid silent truncation.
- Do not enforce rigid composition rules like requiring one uppercase letter, one digit, and one symbol if those rules drive users toward hard-to-remember yet predictable patterns.
- Allow pasting passwords and using password managers. A show/hide button helps users catch typos, especially on mobile.
- Check the new password against common or breached password lists in a privacy-preserving way. Explain why a password was rejected and suggest picking another passphrase.
- Display requirements before form submission. When errors occur, preserve non-sensitive fields and only ask to re-enter passwords when necessary; avoid over-sharing account status details.
- Support screen readers, keyboards, clear field labels, and text error messages rather than color alone.

After policy checks pass, the server must hash the new password using the active password hashing configuration. For example, if Argon2id is approved, generate a fresh salt for the new password and store the full library-formatted hash. Never store passwords with raw SHA-256, never reuse old salts, and never use the reset token as a salt or pepper.

Do not force periodic password rotation on a rigid schedule without risk justification or applicable mandates. Resets should be triggered by valid user requests, signs of compromise, detection of the password in breach lists, or justified policy. After a reset, prompt users to update the password in their password manager if they saved the old one.

## Protecting the Account After Reset

Setting a new password is only part of recovery. The system must decide how to handle previously issued credentials and sessions.

- Revoke remaining active reset tokens for the account so an old link cannot be used later.
- Revoke active sign-in sessions and refresh tokens per policy; for high-risk systems, require signing in again across devices by default. If retaining the current session is allowed, specify clearly which session is kept and why.
- Keep enrolled MFA intact. Password reset must not automatically disable MFA or remove authenticators. MFA recovery is a separate process with appropriate verification and evidence.
- Send a notification to the verified contact address stating the password was changed, with instructions to contact support if the user did not perform the action. Never include tokens, passwords, or credential data in the notification.
- Log essential security events such as reset requests, successful resets, expired-token failures, and session revocations. Never log plaintext passwords, raw tokens, password hashes, or URLs containing tokens.

If a user loses access to their recovery email, do not bypass verification just because they know a name, birthdate, or easily found personal details. Maintain a separate recovery process with risk-based identity proofing, controls against social engineering of support staff, and approval audit trails. Security questions based on personal facts are often easy to guess or look up and should not be the sole factor for restoring access.

## Implementation Example: Request and Complete Reset APIs

The following example illustrates key checks. This is pseudocode, not production-ready code:

```text
POST /password-reset-requests
    validate_identifier_format()
    apply_rate_limits(identifier, ip, device, global)

    account = find_account_by_normalized_identifier()
    if account exists and recovery_channel_is_verified(account):
        revoke_previous_reset_tokens(account)
        token = generate_cryptographically_random_token()
        save_digest_with_expiry_and_purpose(account, SHA256(token))
        enqueue_reset_email(account.verified_email, token)

    return 202, generic_message

POST /password-resets
    validate_csrf_and_request_shape()
    apply_rate_limits(token_attempt, ip, device)
    token_record = find_by_digest(SHA256(submitted_token))
    reject_if_missing_expired_consumed_or_wrong_purpose(token_record)
    validate_new_password_policy(submitted_password)

    transaction:
        consume_token_if_still_valid(token_record)
        replace_password_hash(
            token_record.account_id,
            password_hash(submitted_password, current_approved_parameters)
        )
        revoke_other_reset_tokens(token_record.account_id)
        revoke_sessions_and_refresh_tokens(token_record.account_id)

    send_password_changed_notification()
    return success_message
```

Operations inside the transaction must be designed so that if the token was already consumed by another request, subsequent submissions fail without overwriting the password again. If updating the hash or revoking tokens fails, the transaction must roll back to avoid inconsistent state. Queuing the notification email can happen after the transaction commits; the queue needs retry handling and must avoid carrying unnecessary secrets.

## Usability and Security Testing

Before release, test happy paths, error conditions, and abuse scenarios. Use the following list as acceptance criteria:

| Scenario | Expected Outcome |
|---|---|
| Reset requested for registered vs. unregistered email | Identical message and response structure; account existence is not leaked |
| User opens an unexpired, unused token | Can set a new password according to policy |
| Wrong, expired, used, or wrong-purpose token | Safely rejected with guidance to request a new link |
| Two concurrent requests submit the same token | Only one request consumes the token and updates the password successfully |
| Email scanner prefetches link via GET | Does not consume the token and does not change the password |
| Excessive reset requests sent | Sending is throttled and abuse logged; account is not locked to DoS the owner |
| User submits common or breached password | Rejected with clear guidance to choose another password |
| Successful reset | New hash uses approved config; old tokens and policy-targeted sessions revoked; user notified |
| Reset page loads third-party assets or logs URLs | No token leakage; headers and logging configuration verified |
| User had MFA enabled before reset | MFA remains intact after setting the new password |

Track aggregate metrics such as completion rate, token expiration rate, time from request to completion, throttled request volume, and support escalations. Use these metrics to refine instructions, token lifetimes, and anti-abuse thresholds. Never collect passwords or tokens for UX analytics.

## Key Design Decisions to Remember

A secure reset process must satisfy three conditions simultaneously: legitimate users understand how to complete it; outsiders cannot enumerate accounts or hijack access by guessing information; and the server accepts only a valid, unexpired, unused, purpose-matched token to replace the password hash. High-entropy reset tokens can be stored as fast digests, while the new password must go through dedicated password hashing with a fresh salt and benchmarked parameters.

When designing or reviewing a reset flow, trace the entire journey from the sign-in screen, email, browser, API, and database to post-change notifications. A clear message, a clean recovery path for expired links, and a controlled support workflow are all integral parts of account security.
