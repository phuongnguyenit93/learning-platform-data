# Clear Error Messages

In a password authentication flow, error messages help users know what to do next. However, every piece of information displayed can also leak data to someone probing for accounts. A message like "Account does not exist" helps users understand quickly, but it also tells an attacker which email addresses are registered. A message that is too vague like "An error occurred" leaves users unsure whether to fix their password, wait for the system, or contact support.

Good design balances helpful guidance with protecting authentication information. The interface should provide actionable steps, while internal details such as account status, KDF algorithm, hash parameters, library errors, and system root causes should be kept in controlled logs.

## Learning Objectives

After this lesson, you will be able to:

- Design appropriate messages for sign-in, registration, password change, and account recovery.
- Limit leakage of account existence and password hash details.
- Distinguish between user errors, protective limits, and internal operational errors.
- Write consistent API responses so the UI can guide users safely.
- Provide clear, accessible password creation guidance that is compatible with password managers.
- Test messages, response timing, and error behavior across authentication flows.

## Principles of Message Design

A good message should meet four requirements:

1. **Accurate to what the user can do:** guide them to fix input, try again later, or use an appropriate support channel.
2. **Do not disclose secrets:** do not confirm account existence, and do not expose password hashes, salts, peppers, or internal KDF details.
3. **Consistent:** the same security condition should produce equivalent responses across the UI, API, and sign-in flow variants.
4. **Actionable:** if the user needs to retry, change a password, or contact support, the message must indicate the next step and appropriate timing.

Content displayed to users should be separated from diagnostic information meant for operations teams. These two layers serve different purposes and must be designed separately.

| Information Layer | Audience | Example |
|---|---|---|
| UI message | End user | "The sign-in credentials are incorrect. Please check and try again." |
| Stable API error code | Client application | AUTHENTICATION_FAILED |
| Operational log | Authorized teams | Verification result, profile ID, request ID, internal error code |
| Audit/security event | Security team | Attempt frequency, rate-limit decision, reset or revoke event |

UI messages should not copy exceptions or internal logs verbatim. API error codes should also not contain usernames, emails, passwords, hash strings, or detailed causes that could be used to classify accounts.

## Error Messages on Sign-In Failure

### Do Not Reveal Whether an Account Exists

Suppose a sign-in endpoint accepts an email and a password. There are at least two distinct cases in the system:

- No matching account is found.
- An account exists, but the password does not match.

If the UI returns "Email is not registered" for the first case and "Incorrect password" for the second, a prober can use the endpoint to harvest a list of valid accounts. This is account enumeration.

An appropriate response uses the same wording for both cases:

> The sign-in credentials are incorrect. Please check your email and password and try again.

A "Forgot password?" link can be provided below. This link should lead to a recovery flow whose response does not reveal account existence.

Avoid phrases such as:

- "Email not found."
- "Account has not been created yet."
- "Wrong password for a valid account."
- "Account exists but is currently locked."

These phrases reveal account status. If a user needs help with a locked or unverified account, handle it through an identity-verified support flow, or provide a generic message with instructions to contact support without disclosing account status to an unauthenticated caller.

### Align Both Content and Response Behavior

Using identical wording alone may not be enough. If the application runs Argon2id when an account exists, but returns immediately when an account does not exist, a prober can still distinguish the two cases by response timing.

Some systems use a dummy hash: when no account is found, the application runs a dummy verification with an equivalent profile before returning the generic error. This helps reduce timing differences between the two cases. The dummy hash must be pre-generated using an approved profile rather than generated per request, and its cost must be accounted for in the resource budget.

Illustrative pseudocode:

~~~text
login(identifier, password):
    account = lookup_account(identifier)

    if account exists:
        verifier = account.password_hash
    else:
        verifier = configured_dummy_verifier

    verified = verify_password(password, verifier)

    if account does not exist or not verified:
        return generic_authentication_failure

    if account.requires_rehash:
        upgrade_hash_after_successful_verification(account, password)

    return authenticated_session
~~~

This is a conceptual model. In a real implementation, you must also handle database errors, verifier parameter bounds, timeouts, rate limits, identity verification status, and session policies. Never treat a KDF execution error as a successful verification.

Dummy verification increases load on the sign-in endpoint. Therefore, you must rate-limit requests before running the KDF, bound concurrent verifications, and monitor dummy verifications separately. Do not create a weak dummy hash or skip verification when the system is overloaded.

### Avoid Leaking Account Status via HTTP Status Codes or JSON Structure

If a non-existent account returns 404 while a wrong password returns 401, clients and observers can distinguish the two cases. For public sign-in endpoints, it is generally best to use the same status code and response structure for failed authentication errors.

Example:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
~~~

~~~json
{
  "code": "AUTHENTICATION_FAILED",
  "message": "The sign-in credentials are incorrect.",
  "request_id": "req-7f3a2c1"
}
~~~

Do not include fields such as `account_exists`, `user_status`, or `hash_algorithm` in the response. The request ID is only for looking up logs and must not contain personal information.

Separate errors can be returned for situations that do not reveal account status, such as missing fields in the request, invalid email format, or rate limiting. However, error codes should not depend on whether an account exists.

## Messages Across Different Authentication Flows

Not every error in a password hashing system occurs during sign-in. Each flow has a different context and next step.

### Account Registration

When a user registers, the email or username may already be in use. If policy requires preventing account enumeration, the public response should not confirm that the account already exists.

One possible phrasing is:

> If this email address is eligible for registration, you will receive further instructions. Please check your inbox.

The system can send a verification email or sign-in/recovery instructions to an already registered address. The email content must be designed so that recipients cannot abuse links to take over an account. The registration flow needs rate limiting and protection against bulk email sending.

If the product intentionally exposes username uniqueness publicly, evaluate enumeration risk and apply appropriate mitigations. This decision must align with the product's threat model and privacy requirements.

### Password Does Not Meet Policy

When users are creating or changing a password, you can provide specific feedback because they are actively setting a new secret. The message should explain the conditions to satisfy and help the user fix it in place.

Example:

> The password does not meet the minimum length. Please use a longer, memorable passphrase.

If the system checks against common or compromised passwords, it can notify the user:

> This password appears in a list of passwords known to be unsafe. Please choose another password.

Do not display the password the user entered in messages, logs, or URLs. Do not turn feedback into an unnecessarily complex checklist of rules. Policy should encourage long, unique passwords and support password managers; avoid enforcing arbitrary composition rules without justification.

Rules must be enforced on the server. Client-side checks only provide early feedback and improve user experience; they do not replace server-side validation.

### Password Change

When a user is signed in and actively changing their password, the UI can distinguish an error verifying the current password from a policy error on the new password. However, never display the current password or secret values in the message.

Examples:

| Situation | Appropriate Message |
|---|---|
| Current password does not match | "The current password is incorrect. Please check and try again." |
| New password is too short | "The new password does not meet the minimum length. Please use a longer passphrase." |
| New password rejected by common-password check | "Please choose another password that does not appear on the unsafe password list." |
| New password matches current password when disallowed by policy | "Please choose a password different from your current password." |
| Session expired | "Your session has expired. Please sign in again to continue." |

After a successful password change, the message should clearly state the outcome and whether other sessions were signed out, matching the system's actual policy. For example: "Your password has been updated. Other active sessions have been signed out." Only display this sentence if the system actually revoked those sessions.

### Password Recovery

The reset-request endpoint should not confirm whether an email has an account. Use a generic response:

> If an account exists for this email address, we will send password reset instructions.

Then, the system only sends the appropriate message to a registered address. Do not display the reset token in the UI or write the token to logs.

If the user provides an invalid, expired, or already used token, the same message can be displayed:

> This password reset link is no longer valid. Please request a new link.

This response does not need to distinguish between a token that never existed, one that expired, and one that was already used. Detailed states can still be recorded internally using safe event codes.

### MFA and Additional Verification

If the system requires multi-factor authentication, messages should guide users to select a valid method, check their device clock, or use a recovery code. Do not reveal unregistered methods or recovery details for an unverified account.

Example:

> Unable to verify this code. Please check the latest code or use an established recovery method.

If a user makes too many attempts, the message should explain the limit and how to proceed safely. Do not disclose the remaining attempt count if doing so exposes anti-abuse policy thresholds that could be exploited; base this decision on the threat model.

## Messages When the System Encounters a KDF Error

Internal password hashing errors can stem from libraries, configuration, memory, timeouts, secret managers, or corrupted verifier data. Users do not need to know algorithm or parameter details to proceed.

| Internal Condition | UI Response | Operational Info to Log |
|---|---|---|
| KDF timeout or busy worker | "The authentication service is busy. Please try again in a few minutes." | Error code, processing duration, queue depth, profile ID |
| Insufficient memory allocation | "Unable to complete sign-in right now. Please try again later." | Error type, memory pressure, instance, concurrency |
| Secret manager unreachable when pepper is needed | "The authentication service is temporarily unavailable." | Secret ID/version, dependency status, sanitized access error |
| Password hash fails to parse | "Unable to complete verification. Please contact support if the issue persists." | Verifier format version, profile category, pseudonymized record reference |
| Unsupported algorithm or version | "Unable to complete account verification. Please contact support." | Algorithm/version ID, release, parser result |
| Database error reading verifier | "The authentication service is temporarily unavailable." | Database error class, query duration, request ID |
| Error writing new hash during rehash | If verification succeeded and policy allows, proceed safely with sign-in; otherwise return an appropriate error | Rehash failure code, old/new profile ID, transaction result |

The critical distinction is between **password mismatch** and **unable to verify**. If the KDF times out or the verifier cannot be read, the application has no evidence to conclude that the password is wrong. Nor may it bypass verification or automatically accept sign-in just to avoid frustrating the user.

If password verification succeeds but the rehash step fails, the system may retain the old verifier and proceed with the sign-in session according to approved policy. Ensure writing the new hash is a controlled upgrade operation that does not lose the old verifier when the update fails. Log the rehash failure for operations to investigate.

## Rate-Limit and Brute-Force Protection Messages

When there are too many attempts, the system may throttle by source, account, device, or globally. Messages should help users understand why they must wait, without revealing detailed internal thresholds.

Example:

> You have made too many sign-in attempts. Please wait a moment and try again.

If an exact wait time is available and guaranteed by the system, it can be displayed:

> Please try again in about 10 minutes.

Do not display a counter like "You have 2 attempts remaining" if that policy could be used to optimize guessing. Also do not hard-lock an account solely because a single source keeps sending wrong passwords; an attacker could abuse this to cause denial of service for legitimate users.

For HTTP APIs, `429 Too Many Requests` and `Retry-After` can be used when this is a rate-limit decision. The response structure should include a stable error code and an appropriate retry time, without including account existence status.

Example:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 600
Content-Type: application/json
~~~

~~~json
{
  "code": "AUTH_RATE_LIMITED",
  "message": "You have made too many sign-in attempts. Please try again later.",
  "retry_after_seconds": 600,
  "request_id": "req-a84d9f2"
}
~~~

The 600-second value is only an example. The actual duration must come from the throttling policy and should not be hardcoded in the UI.

## Clear and Secure Password Creation Guidance

The password creation experience directly affects the quality of secrets users choose. A frustrating form can push users to pick short passwords, reuse passwords, or write them down in unsafe places.

### Surface Policy at the Right Time

Display requirements before or while the user is creating a password. Do not wait until form submission to return a generic, unexplained error.

Example help text:

- Use a long, unique password for this account.
- You can use a multi-word passphrase.
- Password managers are supported; you can paste your password or use autofill.
- Do not reuse a password from another account.
- If a password is rejected because it appears in a common or breached password list, choose a different password.

Support long passwords within designed and tested limits. Do not silently truncate passwords. If there is a maximum limit for operational reasons, state it upfront and handle it consistently across registration, sign-in, password change, and reset.

### Avoid Unusable Composition Rules

Rules like "must contain one uppercase letter, one lowercase letter, one digit, and one special character" often cause users to create predictable variations. Policy should prioritize length, uniqueness, common/breached password checks, and MFA for high-risk accounts.

If an organization still has composition requirements due to internal regulations, explain them specifically, enforce them consistently, and do not apply them differently across flows.

### Support Unicode and Password Managers

Passwords may contain Vietnamese diacritics, emoji, non-ASCII characters, or spaces. Clearly define how encoding and normalization are handled. If the application normalizes Unicode, use the exact same rule during both hash creation and verification, and do not change behavior across versions without a migration plan.

Do not automatically trim leading or trailing whitespace if users may intentionally use it as part of their password. Do not strip special characters or substitute characters. Error messages should avoid making users think a valid character was dropped.

Password forms should allow pasting and password manager autofill. A show/hide password button can be helpful, but should default to hidden, have a clear label, and not leak the value into logs or analytics.

### Display Errors Right Next to the Relevant Field

If the new password does not meet policy, place the message near the password field and use a help link or short list of requirements. Do not rely on color alone to indicate errors; include text and status attributes that support screen readers.

Example:

**UI content example:**

~~~text
New password
[••••••••••••••••]

Please use a long password matching the requirements shown on the form.
You can use a long passphrase or a password manager.

[ Update password ]
~~~

If an error occurs, preserve non-sensitive fields such as email when appropriate, but clear or avoid retaining the password value in state longer than necessary. Never place passwords in query strings, URL fragments, telemetry, or error messages.

## Designing Stable API Responses

APIs should have a consistent error schema so clients can display the right message and operations teams can look up events.

A reference structure:

~~~json
{
  "code": "AUTHENTICATION_FAILED",
  "message": "The sign-in credentials are incorrect.",
  "request_id": "req-7f3a2c1"
}
~~~

Fields should be tightly controlled:

| Field | Purpose | Notes |
|---|---|---|
| code | Stable error code for the client | Must not encode account status |
| message | Displayable text or replaceable by client localization | Must not contain KDF, hash, or exception details |
| request_id | Correlation with internal logs | Must not contain personal data |
| retry_after_seconds | Wait duration during rate limiting | Included only on rate-limited responses |
| field_errors | Validation errors for create/change password forms | Used only for input the user can fix |

Do not return stack traces, exception class names, file paths, library versions, or KDF configurations. These details can help an attacker fingerprint the environment and find ways to exploit it.

Error codes must keep stable semantics across versions. If the client needs to distinguish a new-password policy error from a current-password verification error, separate codes can be used in the authenticated password-change flow. However, public sign-in errors must keep a generic response for non-existent accounts and wrong passwords.

## Logs and Telemetry That Support Users Without Leaking Secrets

The UI needs concise messages; support teams need enough data to find root causes. A request ID can correlate responses with logs, along with standardized fields:

- Timestamp and request ID.
- Endpoint and operation type: `login`, `register`, `password_change`, `reset`, or `rehash`.
- High-level outcome: `success`, `invalid_credentials`, `rate_limited`, or `internal_error`.
- Allowlisted profile ID / algorithm label.
- Lookup, verify, rehash, and total request durations.
- Rate-limit decision and stable internal error code.
- Application version, instance, or deployment ID.

Never log passwords, full password hashes, salts, peppers, reset tokens, access tokens, refresh tokens, or session cookies. Avoid using email, username, IP, or account ID as metric labels with unbounded cardinality. If you need to correlate an account across multiple events, use an organization-approved pseudonymization mechanism with protected HMAC keys.

Support teams should investigate using request IDs or safe reference codes, never asking users to send passwords, MFA codes, or reset links via email or chat.

## Accessibility and Localization of Messages

Error messages should be easy to understand across diverse users and assistive technologies:

- Use short language, direct sentences, and familiar terminology.
- Place messages near the relevant input field or result region.
- Pair text with icons or color; never use color alone.
- Move focus to the appropriate error region after submission.
- Use `aria-live` or an equivalent mechanism so screen readers announce new messages.
- Do not auto-dismiss messages before the user has a chance to read them.
- Keep message content consistent across web, mobile, and email.
- Do not translate API error codes; translate the message by locale in the client layer or notification service.

Messages should not blame or shame users. For example, "You entered the wrong password too many times" can be replaced with "You have tried signing in multiple times. Please wait a moment and try again."

When content must protect account privacy, use a generic message while still providing helpful next steps. Consistency across languages is crucial: a Vietnamese version must not leak account existence while the English version uses a generic response.

## Testing Error Messages

A test suite should verify wording, status codes, timing, and side effects. Example matrix:

| Test Case | Input / Scenario | UI / API Expectation |
|---|---|---|
| Sign-in with non-existent account | Validly formatted identifier, no record | Generic message, same status and schema as wrong password |
| Sign-in with wrong password | Account exists, password mismatch | Same public response as non-existent account |
| Valid sign-in | Valid account and password | Creates session per policy; does not expose hash/profile |
| Rate limit | Exceeds configured threshold | Wait message, 429 / Retry-After per API contract |
| KDF timeout | Worker cannot complete verify | Generic service error; not treated as wrong password or valid sign-in |
| Memory limit | KDF cannot allocate memory | Temporary service response; internal log has error code |
| Malformed hash format | Corrupted or unsupported verifier | Does not authenticate; generic message and operational event |
| Reset for unregistered email | No account exists | Same public response as registered email |
| Expired reset token | Token past expiration | Instructs user to request a new link, without leaking detailed state |
| New password too short | Fails policy | Specific error near password field |
| Common / compromised password | Rejected by checker | Guides user to choose another password, without logging password |
| Unicode and password manager | Password with diacritics, emoji, or paste | Input handled consistently without silent trimming or truncation |

### Testing for Account Enumeration

You can use two groups of requests with the same format:

- Group A: non-existent identifier.
- Group B: existing identifier with wrong password.

Compare:

- HTTP status code.
- Response body and response length.
- Headers, cookies, and redirects.
- Response timing across multiple trials.
- Number of KDF calls, rate-limit behavior, and side effects.
- Emails or notifications sent in registration/reset flows.

Exact timing equality is not required because distributed systems have natural variance. Look for consistent differences that can classify accounts and reduce them through proper flow design. Dummy verification is only one measure; caches, database lookups, and rate limits can also introduce observable differences.

### Testing Against Sensitive Data Leakage

Create automated tests that submit identifiable dummy passwords, dummy reset tokens, and request IDs, then inspect logs, traces, error responses, and analytics. Do not search for or use production secrets in tests.

Tests should ensure:

- Passwords do not appear in logs or responses.
- Hashes and salts are not returned to clients.
- Peppers and secret manager payloads do not appear in telemetry.
- Stack traces and internal paths are not exposed externally.
- Error codes do not distinguish existing accounts from non-existent ones.
- Error messages are properly localized and readable by screen readers.

## Complete Sign-In Flow Example

Suppose a user enters an email and password:

1. The client validates required fields and basic email format.
2. The request passes through TLS, gateway, and rate limiter.
3. The server looks up the account; if not found, it uses the configured dummy verifier.
4. The server verifies the password hash with bounded parameters.
5. If verification fails, it returns the generic error used for both non-existent accounts and wrong passwords.
6. If the KDF encounters an internal error, it returns a temporary service error response and logs the internal error code.
7. If verification succeeds and the hash needs an upgrade, it performs a rehash per policy, handling write errors safely.
8. It creates a session or prompts for MFA per policy.
9. It logs an audit event containing no secrets.
10. The client displays the appropriate message and next step.

This flow separates authentication results from operational failures. Users do not need to know whether the application uses Argon2id or bcrypt, while operations teams can look up the profile ID and request ID to investigate when needed.

## Message Design Checklist

- [ ] Wrong-password sign-ins and non-existent accounts produce equivalent public responses.
- [ ] Password reset does not reveal whether an email has an account.
- [ ] Internal KDF errors are distinguished from password mismatches.
- [ ] Rate-limit responses include appropriate retry guidance.
- [ ] Password creation/change messages clearly state the requirements the user needs to fix.
- [ ] Password managers, paste, and Unicode are supported consistently.
- [ ] Passwords, hashes, salts, peppers, and tokens are never displayed or logged.
- [ ] The API uses stable error codes and never returns stack traces.
- [ ] A request ID is included for support teams to look up incidents.
- [ ] Account enumeration is tested across body, status, timing, and side effects.
- [ ] Messages are tested with screen readers and across multiple languages.
- [ ] No error path bypasses verification or creates an unintended session.

## Self-Check

**1. Why shouldn't you return "Account does not exist" when an email is missing from the database?**

This message allows the requester to determine which emails are registered. Use a generic response for both non-existent accounts and wrong passwords.

**2. If the KDF times out, should you display "Incorrect password"?**

No. A timeout means the system could not complete verification, not that the password is wrong. Return a temporary service error and log an internal error code.

**3. Why can account enumeration still happen even with identical error wording?**

Because status codes, response lengths, headers, redirects, side effects, or response timings can differ. You must inspect all observable behavior, not just the message text.

**4. Should users be allowed to paste passwords and use password managers?**

Yes. Supporting paste and autofill helps users adopt long, unique passwords. Do not force them to type manually or create predictable passwords just to fit form restrictions.

**5. Should you display the remaining attempt count before a lockout or rate limit?**

Only if your threat model and policy permit it. Detailed counters can help attackers optimize password guessing or trigger account lockouts. Messages should instruct users to wait and provide safe recovery options.

**6. How can you help support teams investigate without asking users to send their passwords?**

Use request IDs and sanitized logs to look up the timestamp, operation, error code, profile ID, and dependency status. Never ask users to send passwords, MFA codes, or reset tokens.
