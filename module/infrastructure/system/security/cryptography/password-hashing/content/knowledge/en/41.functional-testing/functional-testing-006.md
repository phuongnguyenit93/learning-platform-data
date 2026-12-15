# Testing the Reset Flow: Functional Testing for Secure Password Reset Workflows

**Chapter:** Functional Testing  
**Topic:** Testing the Reset Flow  
**Module Scope:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — safely storing and verifying passwords against offline guessing attacks; distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning work factors, upgrading hashes, and protecting the login flow.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Describe the state machine of a forgot-password and password-reset workflow, from reset request through committing the new credential.
2. Write functional tests for reset requests, token issuance, email delivery, token validation, password updates, and post-reset session handling.
3. Verify that reset tokens have sufficient entropy, are bound to the right account/purpose, carry a TTL, are single-use, and are consumed atomically.
4. Verify that the system does not disclose account existence via responses, timing, email side effects, or rate-limit behavior.
5. Test password policies, Unicode input profiles, Argon2id/bcrypt/scrypt/PBKDF2 hashing, and saving new verifiers.
6. Verify that resets do not accidentally alter email addresses, MFA factors, recovery methods, or out-of-scope account privileges.
7. Test concurrency, replay, expiry, token guessing, CSRF, host-header injection, open redirects, and email delivery failures.
8. Verify session revocation, refresh tokens, audit events, and policy-driven notifications after a successful reset.
9. Design test fixtures, fake mail providers, isolated databases, and automation that never leak real passwords/tokens/hashes into logs.
10. Build a matrix of functional, negative, security regression, and failure-injection tests for the reset flow.

## 1. What Is the Reset Flow and Why Test End-to-End?

Password reset is a workflow allowing users to regain access by setting a new password when they forget or cannot use their current password. The workflow typically starts from a registered email address, phone number, or verified recovery channel. The system generates a time-limited token or verification code, sends it over the verified channel, validates the token upon submission, and updates the password verifier.

A typical reset flow:

~~~text
User selects "Forgot password"
        ↓
Submits registered identifier
        ↓
Server returns generic response
        ↓
If account is eligible:
  generate random reset token
  store token state
  create notification/outbox event
        ↓
Send email/SMS via provider
        ↓
User opens reset link
        ↓
Enters new password + confirmation
        ↓
Server validates token and password policy
        ↓
Generate fresh salt + password KDF verifier
        ↓
Atomically consume token + update credential
        ↓
Revoke sessions per policy
        ↓
Send security notification
~~~

Testing only one endpoint or checking only that an email was sent is insufficient. A flow can return HTTP 200 while issuing tokens for non-existent accounts, never expiring tokens, allowing multi-use tokens, or updating the password without marking the token used. Old sessions might also stay active despite policy requiring revocation.

**The goal of functional testing is verifying outcomes and invariants across the entire workflow**, including database state, email side effects, sessions, and failure behavior.

## 2. Scope and Assumptions

This lesson uses an email-based reset model with random tokens. Real systems may use SMS, authenticators, helpdesk-assisted recovery, or multi-factor combinations. Principles of purpose binding, expiry, replay prevention, atomic consumption, and anti-enumeration must be adapted per channel.

Illustrative assumptions:

- Account has a verified email address.
- Server generates tokens using a cryptographically secure random generator.
- Tokens are bound to an account ID and the `PASSWORD_RESET` purpose.
- Database stores a token verifier/digest or secure reference, not the plaintext token unless architecture requires otherwise.
- Email contains a single-use reset link with a TTL.
- New passwords are stored using an approved password KDF, preferring Argon2id where supported.
- Token consumption and password updates use proper transactions/CAS.
- Session revocation and notifications follow product policy.
- Tests use synthetic accounts, emails, tokens, and passwords in an isolated environment.

This is a learning model, not a single prescriptive design for every system. If a product has a different recovery policy, tests must reflect the approved policy and its corresponding security invariants.

## 3. Define the State Machine Before Writing Tests

An explicit state machine prevents tests from relying purely on status codes.

~~~mermaid
stateDiagram-v2
    [*] --> NoRequest
    NoRequest --> Requested: valid request accepted
    Requested --> TokenIssued: account eligible
    Requested --> GenericAccepted: unknown or ineligible account
    TokenIssued --> LinkOpened: GET reset page
    LinkOpened --> TokenPresented: POST new password
    TokenPresented --> Rejected: invalid, expired or used
    TokenPresented --> PasswordValidated: token valid
    PasswordValidated --> Committed: atomic consume + credential update
    PasswordValidated --> Rejected: policy or transaction failure
    Committed --> SessionsRevoked: according to policy
    SessionsRevoked --> NotificationQueued
    NotificationQueued --> Completed
    Completed --> [*]
    GenericAccepted --> [*]
    Rejected --> [*]
~~~

| State | Meaning |
| --- | --- |
| NO_REQUEST | No reset requested yet |
| REQUEST_ACCEPTED | Request accepted with generic response |
| TOKEN_ISSUED | Token generated and securely stored |
| DELIVERY_PENDING | Email/SMS awaiting delivery |
| DELIVERY_FAILED | Provider reported failure or unconfirmed delivery |
| LINK_OPENED | Reset page opened |
| TOKEN_VALID | Token matches purpose, account, TTL, and is unused |
| TOKEN_REJECTED | Token invalid, expired, used, or malformed |
| PASSWORD_VALIDATED | New password passed policy and input checks |
| RESET_COMMITTED | Token consumed and new credential committed |
| SESSION_REVOCATION_PENDING | Session invalidation executing per policy |
| COMPLETED | All mandatory side effects recorded |
| BLOCKED/REVIEW | Backend or security state cannot be safely verified |

Applications do not necessarily store every state in a dedicated column. This is a model for designing tests and observability; implementations may use token records, transactions, outboxes, and events.

## 4. Define Security Invariants

Before writing test cases, establish what must always hold true:

- **Account privacy:** public responses do not disclose whether an identifier exists.
- **Token entropy:** tokens are CSPRNG-generated, unpredictable, and carry sufficient entropy per design.
- **Purpose binding:** tokens work solely for `PASSWORD_RESET` on the matching account.
- **Expiration:** tokens are valid only within the configured window, checked against server time.
- **Single use:** tokens can be consumed successfully at most once, even under concurrent requests.
- **Atomic update:** token consumption and password verifier update never leave partial state.
- **KDF correctness:** new passwords are hashed using the active scheme/policy, a fresh salt, and an input profile consistent with login.
- **Scope limitation:** password reset never automatically changes email, disables MFA, or elevates privileges.
- **Session policy:** sessions/refresh tokens are revoked or handled strictly per policy after reset.
- **Secret minimization:** passwords, reset tokens, OTPs, encoded verifiers, and peppers never appear in logs/traces/metrics.
- **Failure safety:** backend errors, timeouts, or transaction conflicts never degrade authentication guarantees.
- **Notification integrity:** reset notifications emit strictly according to committed state; events are handled idempotently.

Functional tests must verify every invariant across happy paths, negative paths, and failure paths.

## 5. Testing Reset Requests with a Valid Identifier

An active user with a verified email submits a forgot-password request:

~~~http
POST /password/forgot
Content-Type: application/json

{
  "email": "user@example.test"
}
~~~

### Expected Outcomes

- API returns a generic response per contract.
- Returns no password hash or account security metadata.
- A reset token is generated via CSPRNG.
- Token is bound to the exact account and purpose.
- Token carries an expiry per policy.
- Token verifier/reference is stored per design.
- Notification/outbox event is created once the request qualifies.
- Email is sent via the fake mail provider in tests.
- Audit event contains no token or password.

### Database Checks

Verify that:

- A new reset-token record exists.
- Account ID matches.
- Purpose is `PASSWORD_RESET`.
- `created_at` and `expires_at` are valid.
- `used_at`/`revoked_at` are null.
- Token digest/reference is not the raw token if the design hashes tokens.
- No password verifier is altered during the request step.

Do not assert that plaintext tokens reside in the database. The fake mail provider can capture the link for testing while the DB holds only a digest or token reference.

## 6. Testing Non-Existent Identifiers: Anti-Account Enumeration

Submit a request with an unregistered email:

~~~http
POST /password/forgot
Content-Type: application/json

{
  "email": "unknown@example.test"
}
~~~

The response should share the exact public contract as a valid identifier:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "message": "If the account is eligible, password reset instructions will be sent."
}
~~~

### Checkpoints

- HTTP status and response schema do not reveal account existence.
- Message text is indistinguishable.
- Does not return account ID, active status, email-verified status, or MFA enrollment.
- Creates no usable reset token for a non-existent account.
- Sends no email to the unregistered address.
- No public log/response reveals `UNKNOWN_ACCOUNT` on the response path.
- Internal telemetry may distinguish outcomes using restricted codes, without leaking via the API.

### Timing

Responses do not need to match down to the exact millisecond. However, evaluate major timing discrepancies that could disclose account existence—especially when existing accounts trigger DB/KMS/email work while missing accounts return immediately.

Asynchronous delivery, bounded dummy work, or appropriate response scheduling can help, without running expensive KDFs unboundedly for random identifiers. Functional tests should measure timing distributions across many samples with reasonable regression thresholds; a single sample does not prove constant timing.

## 7. Testing Invalid Identifiers and Input Normalization

Test requests should include:

- Missing email field.
- Empty string or whitespace-only.
- Overly long email.
- Unicode in identifier.
- Control characters or newlines.
- Malformed JSON.
- Unsupported `Content-Type`.
- Request body exceeding size limits.
- Invalid email syntax.
- Alias/case handling per the product's identity rules.

Expected outcomes:

- Input is validated before querying or sending emails.
- No crashes or stack traces returned.
- Raw request bodies are not logged if they contain sensitive data.
- Identifier normalization never conflates two distinct accounts.
- Password/account state remains unchanged.
- Response reveals no account existence details.

Email normalization must follow the defined identity policy. Do not arbitrarily lowercase entire local-parts or transform Unicode unless registration and login apply identical rules.

## 8. Testing Token Generation: Entropy and Uniqueness

Reset tokens must be unpredictable. A common design generates random tokens using a CSPRNG with high entropy—for example 256 bits—and URL-safe encoding.

### Functional Assertions

- Token matches the expected format and encoded length.
- Token comes from a CSPRNG, not timestamps, sequential IDs, or insecure PRNGs.
- Consecutive tokens in test samples do not collide.
- New tokens differ from other accounts' tokens.
- Tokens do not embed account IDs/emails or guessable details.
- Tokens are bound to purpose/account/expiry.
- Tokens never enter application logs or analytics.

### Uniqueness Tests Do Not Prove Entropy

Generating non-colliding tokens is a useful sanity check, yet **does not prove the CSPRNG has sufficient entropy**. Validate the random generator via code review/provider validation alongside behavioral integration tests.

Tests should not try to judge entropy by inspecting a handful of tokens. Verify the CSPRNG API used, runtime configuration, and encoding.

## 9. Testing Token Storage

One implementation stores a digest/HMAC of the reset token, while the raw token appears only in the emailed link. When the user submits the token, the server computes the corresponding digest and performs lookup/comparison.

~~~text
Raw reset token:
  exists only in email provider response / test fixture

Database:
  token_digest
  account_id
  purpose
  created_at
  expires_at
  used_at
  revoked_at
~~~

Assertions:

- DB does not store raw reset tokens in `token_digest`.
- Token digest is produced suitably for token entropy and threat model.
- Token lookup does not allow clients to override `account_id` in requests.
- Purpose is validated server-side.
- Token records store no candidate passwords or new password verifiers.
- Logs, traces, and metrics contain neither raw tokens nor digests.
- Database backups and access controls protect reset-token records.

For high-entropy random tokens, a one-way hash can suffice for lookup; HMAC with a server-side secret is also a valid design choice. Select based on threat model, key lifecycle, and verification flow. Never use fast hashes for human-chosen passwords; high-entropy random reset tokens have fundamentally different entropy properties than user passwords.

## 10. Testing TTL and Expiration

Tokens must expire according to server time, never trusting client clocks.

| Time | Expected Result |
| --- | --- |
| Before expiry | Token may be valid |
| Exactly at expiry | Explicitly defined behavior; typically expired at `now >= expires_at` |
| 1 second past expiry | Rejected |
| Skewed client clock | Does not affect server decision |
| Token record missing `expires_at` | Fail closed/review |
| Negative or abnormally distant expiry | Rejected by validation |
| Clock source unavailable/invalid | Never fail open to accept tokens |

Use a controllable fake clock in tests instead of real `sleep` calls. This keeps boundary tests deterministic, fast, and independent of CI run speed.

~~~python
def test_token_expires_at_boundary(reset_service, fake_clock, valid_token):
    fake_clock.set("2030-01-01T00:00:00Z")
    assert reset_service.validate(valid_token).is_valid

    fake_clock.set("2030-01-01T00:15:00Z")
    result = reset_service.validate(valid_token)

    assert result.is_valid is False
    assert result.reason == "EXPIRED"
~~~

This example assumes a 15-minute token TTL and expiration semantics at `now >= expires_at`. Actual durations must follow product policy.

## 11. Testing Token Purpose Binding

A reset token must work strictly for `PASSWORD_RESET`. Never allow it to change emails, disable MFA, enroll new authenticators, generate recovery codes, log in directly, escalate privileges, or delete accounts.

Negative tests:

- `PASSWORD_RESET` token sent to email-change endpoint.
- `EMAIL_VERIFY` token sent to reset endpoint.
- Account A's token submitted with account B's ID.
- Revoked token.
- Token minted in another environment.
- Token from another tenant.
- Token with an unsupported issuer/key version.

The server must derive account and purpose from the verified token record, never trusting client-supplied `account_id` or `purpose`.

## 12. Testing GET Links and Link Scanners

Many email security scanners automatically fetch URLs to check for phishing/malware. If a GET request to the reset link immediately consumes the token, legitimate users may find their link unusable.

A typically suitable design:

- GET renders the reset page and performs non-consuming token validation.
- POST submitting the new password performs atomic consumption.
- Never alter passwords or revoke tokens merely because an email scanner fetched the page.
- Never execute security side effects on prefetch/link previews.

Functional tests:

1. GET on a valid reset link does not mark the token used.
2. Repeated GETs still render the expected page.
3. HEAD/prefetch does not consume the token.
4. Link scanner GET does not complete the reset.
5. Confirmation POST consumes the token.
6. POST with invalid/expired token leaves credentials untouched.
7. Browser reload triggers no duplicate side effect.
8. HTML never exposes raw verifiers or sensitive account details.

If a product intentionally uses a different mechanism, tests must reflect that behavior and assess link-scanner impact.

## 13. Testing URLs, Host Headers, and Redirect Safety

Reset links are typically built from the application's base URL. Never build links by trusting unvalidated `Host` or `X-Forwarded-Host` headers directly.

An attacker could send:

~~~http
POST /password/forgot HTTP/1.1
Host: attacker.example
X-Forwarded-Host: attacker.example
Content-Type: application/json
~~~

If an email is delivered with a reset link pointing to `attacker.example`, tokens can be redirected to the attacker's domain.

Tests:

- Unusual `Host` headers do not alter the canonical reset URL.
- `X-Forwarded-Host` is trusted only from allowlisted proxies.
- HTTPS scheme is enforced per canonical configuration.
- Ports/paths cannot be injected by attackers.
- `return_to` redirects cannot point to unapproved external origins.
- URLs contain no passwords/hashes/session tokens.
- Email links are properly encoded and immune to newline/header injection.

Use a configured public origin or controlled URL builder. Test exact hostnames, schemes, paths, and redirect allowlists.

## 14. Testing Referrers, Browser Storage, and Token Exposure

Tokens in query strings can appear in browser history, reverse proxy/access logs, APM URL captures, `Referer` headers when loading third-party assets, screenshots, or support tools.

Protecting the reset page:

- Enforce HTTPS.
- Set an appropriate `Referrer-Policy`, typically `no-referrer` on pages carrying tokens.
- Avoid unnecessary third-party analytics, fonts, scripts, and images.
- Never transmit tokens to external origins.
- Never persist tokens in `localStorage` unnecessarily.
- Strip tokens from the URL after moving into proper state, without leaking them to logs.
- Prevent service workers/caches from sharing tokens across accounts.
- Exclude query strings containing tokens from access logs/APM.
- Set cache headers appropriately so pages/tokens are never publicly cached.

Tests:

- Response headers include the configured `Referrer-Policy`.
- Reset page loads no third-party resources outside the allowlist.
- Redirects do not forward tokens to other origins.
- Browser console/network tests show no tokens in analytics payloads.
- Application/proxy logs contain no tokens.
- Cache headers comply with policy.

Removing the token from the address bar does not replace preventing capture at servers/proxies.

## 15. Testing Password Policy for New Passwords

The reset flow must enforce the same password policy as signup/password change, avoiding a weaker path just because a user forgot their password.

Test groups:

- Missing or empty password.
- Password shorter than policy minimum.
- Password exceeding input limits.
- Common/breached passwords on blocklist.
- Password matching identifier or context if disallowed by policy.
- Unicode passwords.
- Composed/decomposed Unicode per input profile.
- Leading/trailing whitespace.
- Control characters.
- New password and confirmation mismatch.
- Passwords exceeding legacy bcrypt byte limits if migrating.
- Valid long passphrases not silently truncated.

### Unicode Normalization

If login uses a consistent input profile, reset must use that exact profile. Test composed/decomposed characters to confirm a password set during reset can log in using identical handling. Never alter normalization rules solely in the reset endpoint.

### No Silent Truncation

Some legacy libraries/formats impose length limits. Tests must establish explicit behavior: reject with an informative message or follow an approved compatibility policy. Never silently truncate a password and store a verifier for a string different from what the user thinks they set.

## 16. Testing Password Confirmation and Form Validation

In UI/API flows, new-password and confirm-password fields prevent typos.

Tests:

- Matching fields under the input profile succeed.
- Mismatched fields are rejected.
- Missing fields are rejected.
- Passwords are never echoed in responses.
- Validation errors never populate passwords back into HTML `value` attributes.
- Passwords are not retained in browser storage longer than necessary.
- Passwords are never sent in query strings.
- Request bodies are excluded from frontend analytics.
- Submit buttons disable/guard against double-clicks, while the backend still enforces replay/concurrency safety.
- Accessibility/error messages do not unnecessarily reveal token validity if exploitable.

Client validation only improves UX; the server must always revalidate.

## 17. Testing KDF Integration: New Verifiers Must Verify

Once the token validates and the new password passes policy, the service must generate a verifier under the target policy.

Assertions:

- New scheme matches target policy, e.g., Argon2id.
- Fresh salt is CSPRNG-generated.
- Salts are never reused across two resets.
- Encoded verifier contains accurate parameters/version.
- Verifying the new password against the newly created verifier returns `true`.
- Verifying the old password against the new verifier returns `false`.
- No plaintext password is saved.
- Salts, digests, and PHC strings are never logged.
- Fast hashes such as single-round SHA-256 are never used as password verifiers.
- KDF metadata is validated and resource-bounded.

### Testing Argon2id

Verify:

- Variant is Argon2id.
- Version is supported by the library.
- `m/t/p` match the target policy.
- Salt meets policy length.
- Encoded format parses and verifies cleanly.
- KDF calls run within configured worker/resource budgets.

Do not hardcode one set of parameters in tests if policy is managed via configuration; assert against the policy fixture/version instead.

### Legacy Compatibility

If the system still supports legacy bcrypt/scrypt/PBKDF2, password resets should normally create new verifiers using the target scheme. Tests ensure reset does not continue minting legacy hashes merely because the old account used one, unless an approved migration policy dictates otherwise.

## 18. Testing Atomicity: Token Consumption and Password Update Must Share Fate

A critical bug is marking the token used while the password update fails, stranding the user without a token while the old password remains. The opposite bug is updating the password while failing to mark the token used, allowing token replay.

Within a single transaction or equivalent consistency protocol:

- Verify the token record matches account/purpose/expiry/unused state.
- Conditionally consume the token atomically.
- Update password verifier and credential revision.
- Update password secret version/session epoch per policy.
- Write the security outbox event.
- Commit.

If any mandatory step fails, roll back the transaction so no partial state persists.

### Illustrative SQL

~~~sql
BEGIN;

UPDATE password_reset_tokens
SET used_at = CURRENT_TIMESTAMP
WHERE token_digest = :token_digest
  AND account_id = :account_id
  AND purpose = 'PASSWORD_RESET'
  AND used_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP;

-- Must confirm exactly one row was consumed.
-- If 0 rows: ROLLBACK.

UPDATE account_credentials
SET password_verifier = :new_verifier,
    password_scheme = 'argon2id',
    verifier_revision = verifier_revision + 1,
    password_secret_version = password_secret_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND verifier_revision = :observed_revision;

-- Check affected rows. If not exactly one, ROLLBACK.

UPDATE account_security_state
SET session_revocation_epoch = session_revocation_epoch + 1
WHERE account_id = :account_id;

INSERT INTO security_outbox(event_id, account_id, event_type)
VALUES (:event_id, :account_id, 'PASSWORD_RESET_COMPLETED');

COMMIT;
~~~

This SQL is illustrative and must be adapted to your DB schema/isolation level. If token consumption and credential update span separate systems without a shared transaction, design and test a protocol ensuring no access is granted in intermediate states.

### Where Should the KDF Run Relative to Transactions?

Argon2id can consume substantial CPU/RAM. Typically, compute the new verifier **before opening the transaction**, after checking password policy, then open the transaction to re-check token/revision and atomically consume. Never hold DB transactions open while running expensive KDFs.

If the transaction fails, discard the computed verifier and ask the user to retry. Never write passwords or verifiers into durable queues to finish later.

## 19. Testing Single-Use and Replay

After a successful reset, re-submitting the same token must fail.

Scenario:

1. Create an account and reset token.
2. Use the token to set password `P1`.
3. Confirm the transaction commits.
4. Resubmit the same token with password `P2`.
5. Confirm the second request is rejected.
6. Verify the stored verifier still matches `P1`.
7. Confirm session/security versions did not increment beyond policy.
8. Confirm no second success notification is sent.

Replay variations:

- Submit the token to the confirm endpoint twice.
- Submit the token across two server instances.
- Submit the same token across two regions.
- Reuse the token after logging out.
- Reuse the token after changing the password elsewhere.
- Use a token already revoked by a newer reset request.

Single-use enforcement must live in the authoritative store via atomic updates/unique constraints/transactions. Marking used only in one app instance's memory is insufficient.

## 20. Testing Concurrency: Two Requests Consuming One Token

Two nearly simultaneous requests can both read the token state as unused if the implementation is non-atomic:

~~~text
Request A: read token unused
Request B: read token unused
Request A: update password P1
Request B: update password P2
~~~

Broken outcomes include both requests returning success, one overwriting the other, or inconsistent session state.

Expected behavior:

- At most one request consumes the token successfully.
- The other receives a rejection/conflict.
- The final credential matches the single committed transaction.
- Password secret version increments strictly per valid commit.
- Notifications/outbox events do not duplicate outside idempotency policies.
- No active reset tokens remain after successful reset.
- No full session is issued to the failed request.

Use barriers/latches to launch both requests simultaneously rather than arbitrary sleeps. Verify DB state after both finish. Test on a DB engine close to production, as locking/isolation differ across SQLite, PostgreSQL, MySQL, and distributed stores.

## 21. Testing Multiple Reset Requests and Token Invalidation Policy

An account may request multiple resets. A common policy revokes older reset tokens upon issuing a new one; some systems permit a small set of parallel tokens briefly. Upon a successful reset, active remaining reset tokens for the account usually must be revoked.

| Scenario | Outcome Under Single-Active-Token Policy |
| --- | --- |
| Reset request 1 | Token T1 active |
| Reset request 2 | T1 revoked, T2 active |
| Use T1 | Rejected |
| Use T2 | Succeeds if within TTL |
| After successful reset | T2 used, other tokens revoked |
| New request after reset | New token issued only per policy |

Do not assume every product mandates strictly one active token. What must be tested is that the token lifecycle never leaves old tokens with unintended privileges.

## 22. Testing Rate Limiting and Abuse Controls

Reset endpoints can be abused to bomb victims with emails, enumerate accounts, run up SMS/email bills, saturate DB/token generation, or cause social-engineering fatigue.

Control layers:

- Source/IP/device rate limits.
- Account-level request budgets.
- Tenant/global notification budgets.
- Provider spend/velocity limits.
- Token verification attempt budgets.
- CAPTCHA/risk step-up when appropriate.
- Backoff and abuse monitoring.

Avoid simple hard lockouts on account resets, or attackers can permanently block victims' recovery.

Tests:

- Exceeding source limits throttles requests.
- Repeated requests against one account are controlled.
- Spraying many accounts from one source is detected.
- Repeated token guesses are blocked before triggering unnecessary KDF work.
- Rate-limit store outages never permit unlimited requests.
- Rate-limit errors do not leak account existence.
- Email provider budgets/quotas hold.
- Retries do not spawn floods of duplicate tokens/emails.

Reset tokens have high entropy and do not need password KDFs like human passwords; still, token lookup, rate limits, and comparisons must be protected per design.

## 23. Testing CSRF and Browser Flows

If reset confirmation uses cookies/sessions or browser state, define and test the CSRF model:

- POST reset form enforces proper CSRF protection.
- `SameSite` cookies are configured per design.
- Reset tokens do not silently mint unrestricted authenticated sessions.
- Another origin cannot force a browser to submit a new password unexpectedly.
- CORS prevents untrusted origins from reading/driving the flow.
- GET link does not consume the token.
- Double-submits and refreshes do not change the password twice.
- Browser back/forward does not re-enable a consumed token.

A token in a URL is a bearer secret. Never pass it to third-party scripts or referrers. Separate CSRF tokens do not replace reset tokens; each serves a distinct purpose.

## 24. Testing Session Revocation After Reset

A password reset is often a strong security signal—the user may be recovering a compromised account. Session policy must be explicit.

Some systems revoke all sessions/refresh tokens after a reset, while authenticated password-change flows may keep the current session. **Reset flows and password-change flows may have distinct policies.**

Functional tests:

- Old sessions/refresh tokens are rejected per policy.
- Session epoch/version increments on reset commit if versioned.
- Self-contained access tokens obey revocation/expiry checks per policy.
- Never issue a full session solely on a valid reset token if policy requires re-login.
- Reset tokens cannot be used as access tokens.
- MFA factors are not deleted unless an explicit recovery policy permits.
- Device trust and remembered sessions follow policy.
- Global logout propagates across required regions/caches.
- Refresh-token races against reset cannot mint new sessions from stale state.

### Testing Stale Replicas/Caches

If the auth service reads security state from replicas or caches, test committing a reset on primary and immediately attempting to use old sessions/passwords on other nodes. Never authorize from stale verifier/session state when policy requires immediate revocation.

## 25. Testing MFA and Account Recovery Boundaries

Resetting a password **does not inherently prove MFA recovery**.

Ensure tests verify:

- Password reset does not disable MFA.
- Registered passkeys/authenticators are preserved.
- New recovery codes are not automatically generated.
- Recovery email/phone is not changed.
- Adding authenticators still requires step-up.
- Losing both password and MFA routes through a dedicated higher-assurance recovery flow.
- Single-use recovery codes are consumed atomically.
- MFA resets emit distinct audit events and notifications.
- Admin-assisted recovery enforces policy approvals/audits.

If a product offers a combined "reset password and MFA" flow, it must be an explicit higher-assurance policy—never let a password-reset endpoint perform both accidentally.

## 26. Testing Email Delivery and Outbox

Reset emails are side effects external to the DB. Sending email before committing the token record can hand users broken links. Committing the token while the email provider fails requires controlled retry state.

~~~text
DB transaction:
  insert reset token verifier
  insert notification outbox event
  commit
       ↓
Outbox worker:
  fetch pending event
  build link from canonical origin
  send email
  mark delivered/retry
~~~

Tests:

- Token and outbox event commit in the same transaction.
- Rollbacks send no email.
- Provider timeouts do not spawn endless new tokens.
- Retries use consistent event IDs/idempotency keys per provider capabilities.
- Duplicate deliveries do not make a token multi-use.
- Email links use the canonical HTTPS origin.
- Recipient matches the verified account.
- Subject/body contain no passwords or password hashes.
- Event payloads omit raw tokens if the architecture can build/send safely via references.
- Delivery failures are recorded without disclosing account existence publicly.
- Dead-letter queues contain no out-of-scope credential material.

If raw reset tokens must traverse workers for email delivery, protect payloads/secret transport, enforce short retention, and never log them. Never assume an internal outbox queue makes plaintext tokens safe.

## 27. Testing Notifications After Successful Reset

After a reset commits, the system may notify the user that their password was reset.

Appropriate content:

- Notice that the password changed.
- Server timestamp of the event.
- Instructions to contact support if unauthorized.
- Link to the canonical security page.
- Contains no new password.
- Contains no password hash.
- Contains no reset token.
- Discloses no unnecessary account details.

Tests:

- Notification sends strictly after commit succeeds.
- Transaction rollbacks send no "reset succeeded" message.
- Retries do not send duplicates outside idempotency policies.
- Notification failures do not roll back committed credentials.
- Events carry correlation IDs and audit references.
- Email provider responses do not log bodies/tokens.
- Notifications never go to an unverified new email supplied in the request.

## 28. Testing Error Handling and Failure Injection

A functional suite must deliberately inject faults at critical steps:

| Failure Point | Expected Result |
| --- | --- |
| Database lookup unavailable | Generic public response or temporary failure per contract; no token created |
| CSPRNG unavailable | No weak token generated; fail closed |
| Token store write failure | No link sent without a stored token record |
| Outbox insert failure | Transaction rolls back or explicit recovery protocol |
| Email provider timeout | Idempotent retry; no token leaked in logs |
| Email provider rejects recipient | Public response reveals no account state |
| KDF backend error | Password unchanged; no fallback to fast hash |
| KMS/pepper unavailable | Fail closed if scheme relies on pepper |
| Credential update conflict | Token consumption rolls back/reconciles |
| Token already used | Rejected |
| Token expired while KDF ran | Transaction rechecks expiry, refuses commit |
| DB commit response timeout | Reconciles via authoritative state/request ID |
| Session revocation store unavailable | Behavior follows security policy, never grants invalid access |
| Notification queue unavailable | Credential commit still persists; retry/outbox per policy |
| Replica lag | Never uses stale state to confirm reset |
| Worker crashes after email send | Idempotency prevents duplicate side effects |

Never swallow exceptions into false successes. Public responses may remain generic, while internal telemetry must classify failure reasons via a controlled enum.

## 29. Testing Idempotency and Retries

Clients may retry after timeouts even though the server already committed the reset.

Request idempotency helps identify repeated operations. However, do not treat every request with the same email as identical; bind idempotency keys strictly to request/action scope, expiry, and principal/context.

Tests:

- Same idempotency key and payload returns consistent contract result.
- Same key with different payload is rejected.
- Retrying after response timeout never applies two credential updates.
- Retrying never reactivates a consumed token.
- Outbox events do not emit duplicates.
- Provider delivery retries use appropriate operation/event IDs.
- Idempotency records expire per policy.
- Client-supplied keys are length/format-validated against log injection.

Initial reset requests may intentionally return generic responses and issue tokens per policy. Define idempotency clearly to avoid email floods without blocking users from requesting a fresh token when needed.

## 30. Testing Audits, Telemetry, and Secret Leakage

Functional tests must inspect not only API outcomes, but also data emitted to sinks.

Must never appear in standard logs:

- Plaintext new passwords.
- Raw reset tokens.
- OTPs/recovery codes.
- Encoded password verifiers.
- Salts and peppers.
- Session/refresh tokens.
- Full reset URLs containing tokens.
- Login/reset/change request bodies.
- SQL bind values containing verifiers/tokens.
- Exception messages holding secrets.

Appropriate metadata:

- Event type: `PASSWORD_RESET_REQUESTED` / `COMPLETED`.
- Outcome enum.
- Scheme and policy version.
- Credential revision.
- Server-generated request ID.
- Timestamp.
- Account reference in access-controlled audit stores.
- Error code and latency bucket.

### Sentinel Testing

Use synthetic password/token/hash fixtures containing unique markers. Exercise reset request, email delivery, confirmation, replay, and failure paths. Inspect app logs, gateway logs, APM, traces, metrics, SQL binds, outboxes, email provider test sinks, and CI artifacts.

Logger unit tests alone cannot prove middleware does not capture request bodies. Run integration tests across the real observability pipeline in an authorized environment.

## 31. Testing Client Responses and Account Enumeration

A secure reset flow returns generic responses for existing, missing, and ineligible accounts, while internally classifying outcomes for operations:

| Scenario | Public Response | Internal Event |
| --- | --- | --- |
| Existing account, request handled | Generic accepted | `RESET_REQUEST_ELIGIBLE` |
| Account does not exist | Same generic accepted | `RESET_REQUEST_UNKNOWN` |
| Disabled account | Per generic contract | `RESET_REQUEST_INELIGIBLE` |
| Rate limited | Generic throttle/429 per policy | `RESET_REQUEST_THROTTLED` |
| Email provider error | Reveals no existence | `RESET_DELIVERY_FAILED` |
| Backend unavailable | Temporary failure per contract | `RESET_BACKEND_ERROR` |

Never return `"Email does not exist"` or `"Account is locked"` on reset requests. When returning 429, ensure enforcement does not create an oracle distinguishing existing accounts. Consider timing, response size, and side effects too.

## 32. Testing Multi-Region Consistency

Multi-region systems may have a primary database and read replicas. Reset token consumption and credential updates require an authoritative source.

Scenario:

1. Create token and reset password in Region A.
2. Region B replica has not yet caught up.
3. Replay token against Region B.
4. Attempt login with old password via Region B.
5. Attempt login with new password via Region B.
6. Verify session revocation and account security versions.

Expected behavior:

- Used tokens are rejected in every region authorized to process resets.
- Old passwords never receive full sessions post-reset per consistency policy.
- New passwords verify per read-your-writes/authoritative read contracts.
- Two reset transactions cannot both succeed off stale reads.
- Failovers never resurrect old token/password states once committed.
- If freshness/authoritative state cannot be verified, the flow fails closed or returns temporary unavailable per policy.

Never rely solely on an eventual replica to decide whether a token is unused or a password verifier is still current.

## 33. Testing UI Accessibility and Usability

Resets often happen when users are stressed or on unfamiliar devices. Functional tests should cover:

- "Forgot password" link is easy to find and keyboard accessible.
- Form fields have clear labels.
- Password managers/autofill work per policy.
- Error messages explain fixes without exposing account existence.
- Password strength guidance does not rely solely on arbitrary composition rules.
- Confirm-password visibility toggle works per UX.
- Screen readers announce statuses and errors.
- Focus moves to status/error announcements after submission.
- Mobile layouts do not truncate tokens/URLs.
- Expired token pages guide users safely to request a new link.
- Users are not asked for old passwords during recovery if forgotten, yet must pass the recovery proof.
- Passwords/tokens are not left in browser storage or analytics.

Usability must never weaken single-use tokens, TTLs, MFA, or session controls.

## 34. Automation Strategy: Unit, Integration, End-to-End

Do not put every case into slow, flaky browser E2E tests. Layer tests appropriately:

| Layer | Scope | Examples |
| --- | --- | --- |
| Unit | Token policy, expiry, password policy, URL builder | Purpose mismatch, boundary TTL |
| Repository integration | Transactions/CAS/atomic consumption | Concurrent token consumption |
| API functional | Contracts and responses | Valid/unknown/invalid requests |
| Mail integration | Outbox and email contents | Canonical links, no secret in payloads |
| KDF integration | Hash/verify and migration | New verifier matches only new password |
| Session integration | Revocation/versioning | Old refresh tokens rejected |
| Browser E2E | User journey | Forgot → email → set new password → login |
| Security regression | Abuse and leakage | Replay, enumeration, CSRF, logs |
| Failure injection | Backend outages | DB/KMS/provider timeouts |
| Load/concurrency | Bursts and races | Simultaneous confirms |

### Fixture Isolation

- Create per-test or namespaced fixture accounts.
- Never use real user emails.
- Fake clocks instead of `sleep`.
- Fake mail provider capturing links in a test-only channel.
- Database transaction/cleanup isolation per test.
- Unit tests may use lighter KDF parameters, while integration tests must verify the target policy config.
- Never log tokens/passwords/hashes in failure diagnostics.
- Never share reset tokens across parallel tests.

## 35. Pseudocode: Happy-Path Functional Test

The following pytest-style pseudocode uses application-specific API and fixture names that must be adapted:

~~~python
def test_reset_flow_happy_path(
    client,
    account_factory,
    fake_mail,
    credential_repository,
    session_repository,
):
    account = account_factory(
        email="reset-user@example.test",
        password="Old-TEST-only-password",
        email_verified=True,
    )

    request_response = client.post(
        "/password/forgot",
        json={"email": account.email},
    )
    assert request_response.status_code == 202

    reset_link = fake_mail.latest_reset_link_for(account.email)
    token = extract_reset_token(reset_link)
    assert token

    old_revision = credential_repository.get_revision(account.id)

    confirm_response = client.post(
        "/password/reset",
        json={
            "token": token,
            "password": "New-TEST-only-password",
            "confirm_password": "New-TEST-only-password",
        },
    )
    assert confirm_response.status_code in (200, 204)

    new_record = credential_repository.get(account.id)
    assert new_record.verifier_revision == old_revision + 1
    assert password_verifier.verify(
        "New-TEST-only-password",
        new_record,
    )
    assert not password_verifier.verify(
        "Old-TEST-only-password",
        new_record,
    )

    assert session_repository.old_sessions_are_revoked(account.id)
~~~

This test requires fake mail, a fake clock, a test KDF adapter, and session policies. Do not pull raw tokens from the database if production stores only digests; retrieve the link from the fake mail sink or a test-only notification adapter.

## 36. Pseudocode: Replay and Concurrent Confirmation

~~~python
from concurrent.futures import ThreadPoolExecutor

def test_reset_token_can_only_be_used_once(
    reset_client,
    valid_reset_link,
):
    token = extract_reset_token(valid_reset_link)

    def confirm(password):
        return reset_client.post(
            "/password/reset",
            json={
                "token": token,
                "password": password,
                "confirm_password": password,
            },
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        a = pool.submit(confirm, "First-TEST-only-password")
        b = pool.submit(confirm, "Second-TEST-only-password")
        results = [a.result(), b.result()]

    successes = [
        response for response in results
        if response.status_code in (200, 204)
    ]
    assert len(successes) == 1
~~~

This is only a starting check. Additionally assert:

- Exactly one token record was consumed.
- Credential revision incremented exactly once.
- Final password matches the winning request.
- Outbox/notifications contain no duplicate success outside policy.
- The losing request created no session.
- Tests repeat reliably against a production-like DB.

Never use `sleep` to engineer races. Use barriers/latches or test hooks to synchronize both requests right before the consume step.

## 37. Comprehensive Functional Test Matrix

| Group | Case | Expected |
| --- | --- | --- |
| Request | Existing account email | Generic accepted, accurate token/outbox |
| Request | Non-existent email | Identical public response contract, no email |
| Request | Disabled/ineligible account | No status leakage |
| Input | Malformed/oversized email | Validation error, no side effects |
| Input | Malformed JSON/body | Safe error, no stack trace |
| Token | Randomness/format | CSPRNG integration, accurate format |
| Token | Purpose mismatch | Rejected |
| Token | Account mismatch | Rejected |
| Token | Expired | Rejected |
| Token | Revoked | Rejected |
| Token | Used | Rejected |
| Token | Wrong environment/tenant | Rejected |
| Token | Guessing attempts | Rate limited |
| Link | GET | Does not consume token |
| Link | HEAD/prefetch | Does not consume token |
| URL | Host header spoofing | Canonical origin |
| URL | Open redirect | Rejected destination |
| Browser | Referrer policy | Token never sent to external origins |
| Password | Empty/short/blocked | Rejected |
| Password | Confirmation mismatch | Rejected |
| Password | Unicode | Consistent input profile |
| Password | Long input | No silent truncation |
| KDF | Target scheme | New verifier per policy |
| KDF | Fresh salt | New salt |
| KDF | Old password | Verifies false |
| KDF | New password | Verifies true |
| DB | Token consume | Atomic, exactly one row |
| DB | Credential update failure | Token consume rolled back |
| DB | Token expires during KDF | Rechecked before commit |
| DB | CAS conflict | No overwrite |
| Concurrency | Two confirms | At most one success |
| Replay | Same token twice | Second rejected |
| Multiple tokens | New token invalidates old | Per policy |
| Session | Old refresh token | Rejected/revoked per policy |
| Session | Old access token | Revocation/expiry policy enforced |
| MFA | Password reset | MFA factors preserved |
| MFA | MFA recovery | Separate approved flow |
| Email | Outbox commit | Sent only after commit |
| Email | Provider timeout | Idempotent retry |
| Email | Notification content | No password/hash/token |
| Audit | Reset committed | Accurate event semantics |
| Logs | Application/APM/SQL | No secrets |
| Failure | DB/KMS/KDF unavailable | Fail closed |
| Multi-region | Stale replica | No stale token/password acceptance |
| UX | Expired link | Safe guidance to request new link |
| E2E | Full user journey | New password logs in |
| Load | Reset burst | Rate limits and bounded resources |

## 38. Anti-Patterns When Testing the Reset Flow

| Anti-Pattern | Why It Is Wrong | Better Approach |
| --- | --- | --- |
| Testing only HTTP 200 | Does not prove DB/token/session state | Assert authoritative state and side effects |
| Different responses for existing accounts | Creates account enumeration | Uniform public responses |
| GET link auto-consumes token | Email scanners break links | Consume on confirmation POST |
| Unscoped tokens without purpose | Usable on other endpoints | Purpose-bound tokens |
| Token expiry via client clock | Clients can manipulate clocks | Server-side clock |
| Non-atomic token check then update | Races and replays | Conditional update/transaction |
| Consume token first, update password outside tx | User loses token without password change | Atomic protocol |
| Update password first, consume afterward | Token can be replayed | Atomic protocol |
| Not testing concurrent requests | Misses double-spends | Barrier/latch race tests |
| Tokens in access logs | Bearer secrets get copied | Query redaction/no capture |
| Building email links from Host header | Links can point to attacker domain | Canonical origin |
| Email errors endlessly spawn new tokens | Email floods | Outbox/idempotency |
| Sending success emails before commit | False notifications | Publish after commit |
| Reset auto-disables MFA | Recovery bypass | Separate assurance flow |
| Not revoking sessions per policy | Attacker retains old session | Version/revocation tests |
| Reset uses weak KDF | Creates weak password storage path | Unified target policy |
| Tests use production credential dumps | Expands secret exposure | Synthetic fixtures |
| Assertion failures print whole records | Hashes/tokens leak into CI | Error codes/IDs only |
| Testing only one region | Misses stale reads | Multi-region consistency tests |
| Relying on logger unit tests alone | APM/ORM/proxies remain untested | End-to-end sentinel |
| Real `sleep` to test expiry | Flaky and slow | Fake clock |
| Random delays to test races | Unstable | Barriers/latches |
| Unconditional POST retries | Duplicate side effects | Idempotency/reconciliation |
| Skipping rollback tests | Partial states | Failure injection |

## 39. Scenario Exercise

An application uses Argon2id for new passwords while keeping bcrypt for some legacy accounts. Email resets use a 15-minute token TTL. A user requests two resets within one minute. Meanwhile, the email provider times out and two browser tabs submit a new password simultaneously.

Hypothetical scenario data:

- Request 1 generates token `T1`.
- Request 2 generates token `T2`.
- Policy dictates the latest token revokes prior tokens.
- `T1` email delivered successfully.
- `T2` email delivery timed out, though outbox remains pending.
- Two confirmation POSTs with `T2` hit two auth instances nearly simultaneously.
- Instance A reads primary; Instance B reads an un-updated replica.

### Question 1. Is `T1` accepted?

**Hint:** No, if the single-active-token policy revoked `T1` when issuing `T2`. State must be checked against the authoritative source.

### Question 2. Does `T2` email timeout mean the token is lost?

**Hint:** No. Outbox/provider state may be indeterminate; idempotent retry is needed without creating unbounded tokens/emails.

### Question 3. Can both `T2` confirms succeed?

**Hint:** No. Atomic consume/transaction/CAS must ensure at most one request succeeds.

### Question 4. Should Replica B claiming `T2` is unused be trusted?

**Hint:** No if the replica can be stale. Token consumption must execute on the authoritative write path or equivalent consistency guarantee.

### Question 5. What if Argon2id finishes computing, yet the token expired before commit?

**Hint:** Recheck expiry inside the transaction; never commit password updates or consume expired tokens.

### Question 6. Must a successful reset revoke sessions?

**Hint:** Follow defined policy. If required, increment the revocation epoch or invalidate refresh sessions, and test across regions.

### Question 7. Can password reset also disable MFA because the user clicked the email link?

**Hint:** Never automatically. MFA recovery requires a dedicated flow and assurance.

### Question 8. What data may appear in audits?

**Hint:** Event type, restricted account reference, credential revision, outcome, timestamp, and request ID; never passwords, tokens, hashes, or peppers.

## 40. Self-Check Questions

**1. Why does the reset flow need a state machine?**  
To define valid states, transitions, and side effects rather than checking only status codes.

**2. Why must reset request responses be identical for existing and non-existent accounts?**  
To mitigate API-based account enumeration.

**3. What properties must reset tokens satisfy?**  
High entropy, purpose binding, account binding, expiry, single-use, and secure storage/transport.

**4. Should GET on a reset link consume the token?**  
Normally no, because email scanners and link previews may automatically fetch GET links.

**5. Why must token consumption and password updates be atomic?**  
To prevent losing a token without changing the password, or changing the password while leaving the token replayable.

**6. Should the KDF run inside a long database transaction?**  
Normally no; compute the verifier before the transaction, then recheck token/revision and commit atomically.

**7. Does password reset automatically reset MFA?**  
No. MFA recovery is a sensitive privilege requiring its own policy and flow.

**8. Why validate Host headers when constructing reset URLs?**  
So attackers cannot trick emails into pointing reset links at attacker-controlled domains.

**9. Why must tokens never appear in access logs?**  
Tokens are bearer secrets; anyone obtaining one can use it for the remaining TTL.

**10. What must reset request rate limiting avoid?**  
Creating account enumeration or letting attackers lock victims out of recovery.

**11. Is rehashing a password reset?**  
No. Rehashing replaces the verifier for an already-verified password; resetting establishes a new secret.

**12. Why test concurrency on a production-like DB?**  
Locking and isolation vary across engines; in-memory tests can miss real races.

**13. Does an email provider timeout roll back credentials?**  
Not necessarily. Outboxes and credential transactions have distinct lifecycles; retries must be idempotent.

**14. Why never store plaintext passwords to rehash later?**  
Creates another secret storage surface and widens exposure; rehashing needs verified candidates in secure flows.

**15. Can a stale replica claiming a token is unused be trusted?**  
No without consistency guarantees; consumption belongs on the authoritative store.

**16. What should reset flow log checks verify?**  
No passwords, tokens, verifiers, salts, peppers, OTPs, session tokens, or full reset URLs appear in any sink.

## Core Takeaways

**Testing the reset flow must prove the entire recovery workflow is secure, not just that an endpoint returns success.** Verify request privacy, token entropy/purpose/TTL/single-use, non-consuming GETs, canonical URLs, password policies, and target KDFs. Token consumption, password verifier updates, and security versions need one transaction or equivalent protocol to block replays/races; recheck expiry and revisions immediately prior to commit. Post-reset, enforce session revocation, MFA boundaries, and notifications per policy. Test email provider/DB/KMS failures, retries, concurrency, multi-region stale reads, CSRF, host-header injection, and secret leaks. Use **fake clocks, fake mail, synthetic accounts, test KDF adapters, and authoritative database fixtures**; keep passwords, reset tokens, hashes, salts, and peppers out of logs/CI. A trustworthy reset flow is one where **at most one valid request can change the credential, every failure state grants no unintended access, and users can log in with their new password per policy**.

## References

- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reset tokens, expiry, response privacy, and reset flows.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salts, peppers, and work factors.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — authentication, rate limiting, MFA, and account enumeration.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — session lifecycle, token protection, and invalidation.
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) — CSRF protection for browser flows.
- [OWASP Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html) — controlling redirect destinations.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — avoiding logging passwords, tokens, and sensitive data.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id and password KDF parameters.
- [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt parameters.
- [RFC 8018 — PKCS #5 Password-Based Cryptography](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2-HMAC.
- [Python secrets module](https://docs.python.org/3/library/secrets.html) — generating cryptographically secure random tokens for authentication.
- [pytest documentation](https://docs.pytest.org/en/stable/) — fixtures, parametrization, and functional tests.
- [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) — application security verification requirements by level.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — authenticators, recovery, and authentication.
