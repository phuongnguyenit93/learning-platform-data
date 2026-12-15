# Password reset — Password reset requirement specification

## 1. Why is password reset an authentication path?

Password reset is the workflow allowing an account owner to set a new password when unable to use their current password. This workflow typically relies on alternative evidence, such as control of a previously verified mailbox. Anyone holding valid reset evidence can change the sign-in secret, making this an authentication path with direct impact on account control.

In the **Authentication requirements** chapter, the specifier's task is turning the goal "users regain access without attackers taking over accounts" into concrete, measurable, and verifiable behaviors. Requirements must cover request submission, token generation, link delivery, new-password validation, session revocation, notifications, and incident investigation.

A well-protected password sign-in flow can still be bypassed if the reset page permits token guessing, account enumeration, trusts an unverified email address, or allows reusing old links. Recovery design must enter the threat model from the very beginning.

### Distinguishing operations that look similar

| Operation | Typical evidence used | Consequences to specify |
|---|---|---|
| Password change | Valid session and reauthentication with current credential or approved method | Account controller actively changes password |
| Password reset | Token or alternative evidence issued via recovery workflow | Does not require remembering old password; alternative evidence must be protected |
| Account recovery | Broader workflow when losing multiple factors or notification channels | May require identity proofing and manual controls |
| MFA recovery | Evidence to replace or re-enroll a second factor | Must never run automatically just because password was reset |
| Admin-assisted reset | Operational privileges plus evidence and approval per policy | Must have accountability, rate limits, and audit logs |

In this lesson, the primary model is an application managing local passwords and sending reset links to a previously verified email. If an external identity provider is authoritative for passwords, the application must redirect users to that provider's approved workflow. Never add a local password-setting path that bypasses federated identity policies.

## 2. Identifying assets, trust boundaries, and risks

Assets to protect include account control, the new password, reset tokens, recovery addresses, active sessions, and audit data. Reset tokens are typically **bearer secrets**: anyone holding a valid token can exercise the reset authority it grants.

An email delivery flow crosses multiple boundaries: browser, gateway, application, token store, queue, email provider, and recipient mailbox. Anywhere a URL or request payload is copied can become a token-leakage point.

| Risk ID | Threat scenario | Control objective |
|---|---|---|
| R-01 | Trying many emails and observing responses to find existing accounts | Reduce account enumeration via response body, status, and timing |
| R-02 | Guessing or reconstructing tokens from predictable data | Tokens have sufficient randomness and attempt limits |
| R-03 | Stealing links via logs, referrers, analytics, or email contents | Limit where secrets appear and their lifetime |
| R-04 | Reusing tokens or sending two concurrent requests | One token completes at most one reset |
| R-05 | Injecting Host or redirect URLs to send users to fake sites | Links and redirects rely on trusted configuration |
| R-06 | Flooding requests to invalidate victim's link or cause email flooding | Issuance rate limits and availability protection |
| R-07 | Stolen sessions remain active after account owner resets password | Revoke sessions and related tokens within committed time |
| R-08 | Password reset disables MFA or changes recovery email | Limit scope of reset evidence |
| R-09 | Support staff bypass workflow via an admin action | Control permissions, evidence, approvals, and audit logs |
| R-10 | Backup restore reactivates already-used tokens | Data recovery procedures preserve secure state |

If a mailbox is the sole evidence, compromising the mailbox can allow resetting the password. This is a trust assumption that must be documented explicitly. For privileged accounts, the design team may require additional independent evidence or a different recovery process; never treat email as sufficient for every risk tier.

## 3. Writing requirements as measurable contracts

Every requirement should carry an ID, target, trigger condition, mandatory behavior, enforcement point, and acceptance evidence. Time limits must clearly define start and end points.

Insufficiently clear example:

> Reset links must be secure, expire quickly, and be single-use.

Testable example:

> **PR-TOK-01:** The reset service must generate the secret part of the token using a cryptographic random generator with at least 32 random bytes. Tokens expire 15 minutes from the server-recorded issuance timestamp. Tokens are valid only for one account and the password-reset purpose. After a reset transaction succeeds, that token and all active reset tokens for the same account must be invalidated.

Thresholds in this lesson are **illustrative configurations**, not claims of compliance with a specific standard or obligation. Development teams must pick values suited to actual risk, operations, and user experience, documenting the rationale.

A sample profile:

| Attribute | Illustrative decision | Check boundary |
|---|---|---|
| Token secret | At least 32 random bytes before representation encoding | At token generation component |
| Token lifetime | 15 minutes from issuance | Token invalid when server time is greater than or equal to `expires_at` |
| Per-account send limit | Max 3 notifications in a 15-minute sliding window | At issuance and notification service |
| Per-source request limit | Max 20 requests in 5 minutes before additional throttling | At gateway combined with anti-abuse signals |
| Related sessions & access tokens | Stop accepting within at most 60 seconds after reset transaction commits | Across all regions and in-scope verification points |
| Password-changed notification | Enqueue event reliably in the same transaction; begin sending within 1 minute when mail service is healthy | From commit to first send attempt |

Do not treat IP as a single person's identity: corporate networks share IPs, while attackers distribute sources. Source limits must combine with target account and aggregate signals. Email provider latency is also not fully under the application's control, so separate internal processing targets from inbox delivery time.

## 4. Requirements for receiving reset requests

### 4.1. Never disclose accounts via public responses

The reset request endpoint should return the same structure and message for existing accounts, non-existent accounts, disabled accounts, or accounts disallowed from resetting this way. For example:

> If the information matches an account eligible for password reset, we will send instructions to the registered channel.

A concrete specification:

> **PR-REQ-01:** For syntactically valid requests, the API returns `202 Accepted` and the same public message regardless of whether the account exists or hit the per-account send limit. Never include partially masked emails, usernames, internal IDs, or account classification reasons in the response.

Per-source rate limits may return a rate-limit error if that decision is independent of whether the target account exists. System-wide outages may return another response if applied uniformly. Never use a distinct status code for "email not in system."

Processing time can also leak information. Avoid having the existing-account branch wait for email sending while the non-existent branch returns immediately. Requests can be accepted via a common asynchronous path with conditional issuance handled in the background. Do not claim adding a fixed sleep makes all responses identical; tests must compare timing distributions under load and near-realistic conditions.

### 4.2. Send only to authoritative channels

- Recipient address must come from the verified account profile, never directly from a caller-chosen "send link to email" field.
- Identifier lookup must follow the account system's normalization rules; never add custom rules that might merge two accounts mistakenly.
- Changing recovery addresses must be a separate flow with appropriate authentication and notifications.
- Do not require the old password at the reset-request step; the user may have forgotten it.
- Submitting a request must never alter the current password, lock the account, or create a sign-in session.

### 4.3. Preventing abuse without creating an account-lockout vector

Enforce rate limits on reset requests, mail sends, concurrent valid tokens, and token-checking operations. When per-account limits are exceeded, the public response still follows PR-REQ-01; the system logs internally and curbs downstream work.

Do not automatically invalidate an unexpired link merely upon receiving another unauthenticated request. If every resend invalidates the prior link, an attacker can repeatedly request resets so the victim can never use the email just received.

One option is allowing up to 3 valid tokens within the same 15-minute window, keeping issued tokens active and stopping further issuance once capped. When one token completes a reset, all remaining tokens for that account are invalidated. This choice still requires assessing quota-exhaustion risk and user support measures; no single rate limit solves all abuse forms alone.

## 5. Requirements for generating and storing tokens

### 5.1. Mandatory properties

Reset tokens need the following properties:

1. **Unpredictable:** generated from a cryptographic random source, never from timestamps, emails, account numbers, predictable UUIDs, or simulation PRNGs.
2. **Right subject:** linked to the account server-side; never let callers swap `account_id` to use the same token for someone else.
3. **Right purpose:** reset tokens must not work as email-verification, sign-in, or MFA-change tokens.
4. **Time-limited:** the server checks expiration against a managed time source; clients never dictate validity.
5. **Single-use:** consumption state is protected against concurrent race conditions.
6. **Revocable:** invalidated after defined events such as successful reset, account disablement, or incident handling.

Base64url or hex strings are merely representations; they do not add entropy. Type-identifying prefixes or public lookup IDs also must not count toward secret bytes.

### 5.2. Verification store and data to persist

For high-entropy random tokens, the server can store a cryptographic digest or HMAC of the secret portion rather than the plaintext token. This mechanism differs from password hashing: machine-generated tokens lack the predictability of human-chosen passwords. If using HMAC, the HMAC key must be managed outside the token store, versioned, and have compromise handling procedures.

A conceptual record:

```text
PasswordResetRecord
  token_id                 non-secret lookup ID
  account_id               target account
  purpose                  PASSWORD_RESET
  token_verifier           digest or HMAC of the secret portion
  verifier_key_version     if verification mechanism requires versioned keys
  issued_at
  expires_at
  consumed_at              empty when unused
  revoked_at               empty when unrevoked
  credential_version       credential version at issuance
```

Field names merely illustrate data responsibilities. The verifier must re-check current account status and credential version at completion rather than trusting issuance-time state alone. Compare derived secret values in a way that avoids creating exploitable timing leaks.

Signed self-contained tokens do not inherently satisfy single-use. If the verifier only checks signature and expiry, the same token can be replayed repeatedly. Limiting usage requires consumption state, credential versioning, or an equivalent concurrency-safe mechanism.

### 5.3. Distinguishing the verifier from mail-delivery data

The verification store may avoid holding plaintext tokens, yet the system must still deliver the link to the user. If a queue or outbox holds the link, that payload still contains a usable secret.

> **PR-TOK-STORE-01:** The verification store does not retain plaintext tokens. Mail payloads containing tokens must be encrypted at rest, readable only by the delivery component, have short retention, and never be emitted to logs, support UIs, or analytics systems. Deletion rules must cover replicas and related backup policies.

Do not use "we only hash tokens" as an excuse to ignore queues, caches, or mail-testing tools. Trace the actual path of the secret and identify every component allowed to read it.

## 6. Requirements for reset links and pages

### 6.1. Preventing malicious links and URL leakage

Links must use HTTPS and a configured trusted domain. Never construct links by directly concatenating `Host`, `X-Forwarded-Host`, or redirect parameters from public requests. If supporting multiple tenant domains, tenant-to-domain mappings must come from managed configuration with verified ownership.

The token-receiving page requires:

- Load no third-party resources, analytics, or scripts capable of accessing the token or password input.
- Apply `Referrer-Policy: no-referrer` and `Cache-Control: no-store` on responses containing sensitive recovery data.
- Scrub tokens from logs at gateways and layers in front of the application; filtering in the app is too late if proxies already logged URLs.
- Minimize token lifetime in the address bar by transitioning to a protected recovery context or scrubbing the URL appropriately. Never claim this erases copies already existing in history or infrastructure.
- Allow post-completion redirects only to internal destinations or an approved allowlist; never forward tokens to arbitrary URLs.
- Never echo tokens or passwords in error HTML, JSON responses, crash reports, or support messages.

### 6.2. Opening the link must not consume the token

Browsers, link previewers, and email security scanners may automatically open links. Therefore, a GET request may only render UI or perform preliminary checks; it must never change the password or mark the token used merely because the page was opened.

> **PR-WEB-01:** Tokens are consumed only when a valid confirmation action completes the password reset transaction. GET, HEAD, preflight checks, or page reloads must not alter the password or consume the token.

If the application exchanges the token for a temporary recovery context to clean the URL, that context must have narrow scope, lifetime not exceeding the original token, and never be a full sign-in session. Creating the context must not let mail scanners inadvertently invalidate the user's right to reset.

Final confirmation must use POST or an equivalent write mechanism with proper request-forgery controls. If using a temporary recovery cookie, enforce protective cookie flags, origin checks, and architectural CSRF defenses. Do not require the user to hold a cookie from the device that initiated the request: they may open the email on another device.

## 7. Requirements for checking tokens and new passwords

Before mutating data, the server must verify the token is well-formed, exists, matches purpose, is unexpired, unused, unrevoked, and still consistent with account state. All checks are re-verified at the write point to prevent state changes between page load and confirmation.

Error messages for invalid tokens should guide users to request a new link without publicly disclosing details helpful for token guessing. Reasons like expired, already used, or invalid verifier can be distinguished in secret-filtered internal events.

### 7.1. Enforcing the same password policy

The reset path must enforce the same authoritative password policy as other password-setting paths. Never allow weaker passwords merely because the user arrived via email.

Product policy example:

- 15 to 128 Unicode code points after NFC normalization; normalization rules consistent with sign-in.
- Allow pasting and password managers; preserve whitespace per published policy without silent truncation.
- Reject passwords in the disallowed list per system matching rules.
- Never send plaintext passwords to external services to check strength or breach status.
- Store password verifiers using a purpose-built derivation function like Argon2id with unique salts and a configuration evaluated on real infrastructure.

These values are examples for the lesson's product. If the organization has another policy, reset requirements must reference the exact version and test uniform enforcement.

Enforce request size and token length limits prior to expensive operations. Never compute costly password hashes for clearly invalid request strings, while avoiding response discrepancies that classify accounts.

### 7.2. Limiting privileges of reset evidence

A reset token authorizes setting a new password only for the bound account. It does not permit reading profiles, changing email, issuing API keys, disabling MFA, or enrolling new authenticators. Upon completion, the page directs the user to normal sign-in without automatically creating a full session.

Configured MFA must still be required at the next sign-in. If the user lost MFA, they must use the corresponding recovery flow. For accounts without local passwords, this token must never create an unauthorized local sign-in method.

## 8. Atomic transactions and concurrency handling

Single-use must be guaranteed at the data-write boundary, not merely via an application-level `consumed_at` read. Two processes can both read an unused token and both apply updates without proper synchronization.

A transaction contract must include:

1. Re-verifying the token and account conditions at write time.
2. Updating the password verifier and incrementing the credential version or corresponding security state.
3. Marking the token consumed and invalidating sibling reset tokens for the same account.
4. Writing session-revocation intents and notification events recoverably.

Core changes must be consistent: never commit "token used" while the password remains unchanged, or change the password while leaving the token reusable. Database transactions, row locks, or conditional updates can be used depending on architecture.

Pseudocode illustrating responsibilities, not production-ready code:

```text
completeReset(token, newPassword):
    enforceRequestSizeAndAttemptLimits()
    record = lookupAndVerifyToken(token)
    validatePasswordPolicy(newPassword)
    newVerifier = derivePasswordVerifier(newPassword)

    begin transaction
        lock account and reset record using a consistent lock order
        recheck current account state, expiry, verifier and credential version
        reject if token is consumed or revoked
        update password verifier
        advance account security version
        consume this token and revoke sibling reset tokens
        append durable session-revocation and notification events
    commit transaction

    return reset completed; require normal sign-in
```

Password derivation can run before the transaction to shorten lock duration, after initial checks and rate limits. Conditions must still be re-checked inside the transaction. When two different tokens for the same account are submitted concurrently, locking or versioning must ensure at most one transaction succeeds for that credential generation.

If a client retries due to a lost response, do not perform a second change with an already-consumed token. If using idempotency to return the previous result, bind it to the transaction and never let used evidence execute a new mutation. Never reveal the password or auto-sign-in to help the client infer outcomes.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Reset Service
    participant D as Identity Store
    participant Q as Trusted Delivery Channel
    U->>A: Request reset
    A-->>U: Generic response
    A->>D: Check conditions, issue time-limited token
    A->>Q: Send link to verified channel
    Q-->>U: Instruction email
    U->>A: GET open reset page
    A-->>U: Form, token not consumed
    U->>A: POST token and new password
    A->>D: Transaction re-checks, changes password, consumes token
    D-->>A: Commit succeeded
    A-->>U: Completed, require normal sign-in
    A->>Q: Process durably recorded revocation and notification events
```

In real implementations, token issuance and mail-delivery intent also require consistency. If sending fails, the system must retry within token lifetime; never send an already-expired link after long queue backlogs.

## 9. Session revocation and notifications after reset

### 9.1. Identifying exactly what must become invalid

Changing a password hash does not automatically invalidate existing sign-in sessions. Session cookies, refresh tokens, and self-contained access tokens may still verify independently.

> **PR-SES-01:** In the illustrative product model, after the password reset transaction commits at time T0, all user sign-in sessions, refresh tokens, and access tokens belonging to the account must be rejected for new requests at or after T0 plus 60 seconds across all production regions.

This requirement drives architectural choices: verifiers must check the current security version, query revocation status, or use another mechanism meeting the bound. A 30-minute access token verified solely by signature fails a 60-second revocation contract.

Specify handling when the state store is unreachable or a region misses events. The system must never claim full revocation is guaranteed simply because an event entered a queue.

For API keys, integration credentials, or sessions managed by other providers, make separate decisions based on the risk model and control scope. If the response objective is ending all attacker access, inventory these paths; changing a password alone does not guarantee that goal.

### 9.2. Notifications and operational observability

Password-changed notifications must go to channels verified prior to the event, never to an address newly supplied by the reset request. Content must include timestamp, steps if the user did not initiate it, and how to reach trusted support. Never include the new password or used token in the email.

Notification events must be persisted durably for retries. If the email provider fails after the password changed, never roll back the password asynchronously and never tell the user the password did not change. Password-change state and notification-delivery state must be tracked separately.

## 10. Logging, data, and support procedures

### 10.1. Evidence to retain

Events should capture timestamp, request ID, internal subject or account ID, operation type, outcome, categorized reason, and source details per data policy. View permissions, retention limits, and usage purposes must be defined.

| Potentially needed for audit | Must never be logged verbatim |
|---|---|
| Non-secret token lookup ID, event ID, and correlation ID | Token secret portion, full reset link |
| Issued, expired, completed, or revoked timestamps | Old password, new password, and confirmation field contents |
| Verification results and internal reason labels | Authorization headers, session cookies, and recovery cookies |
| Access-controlled target account | TOTP seeds, OTPs, or recovery codes |
| Notification delivery status and retry counts | Mail payloads containing secrets in logs or support UIs |

Inspect gateways, reverse proxies, traces, analytics, crash reports, and support tools. An application that avoids logging tokens can still leak them if an upstream layer logs full query strings.

### 10.2. Manual support must not become a bypass

Support procedures must define authorized roles, accepted identification evidence, when additional approvals are needed, and post-action notifications. Never rely on easily searchable security questions or claims like "I own the account."

Support staff must never ask users to read out passwords, tokens, OTPs, or send photos of authentication seeds. If a tool triggers resending instructions, it must have rate limits, audit logs, and still send only to the authoritative channel. If that channel is lost, transition to a dedicated identity recovery workflow.

### 10.3. System restoration and data sanitization

After restoring an old backup, used or revoked tokens must never become valid again. A safe option is invalidating all reset tokens created prior to the restoration point and requiring re-issuance once the system is ready. This also applies to old mail-delivery payloads so invalid links are not sent.

If restoring data could revert password verifiers or security versions to older states, procedures must reconcile or invalidate affected sessions and credentials before opening access. Recovery objectives must cover security-state correctness, not just whether the database boots.

## 11. Traceability matrix and acceptance criteria

| Risk | Requirement to implement | Responsible component | Acceptance evidence |
|---|---|---|---|
| R-01: account enumeration | PR-REQ-01 and response-time requirements | API, queue, and gateway | Compare structure, status codes, and timing distributions across account states |
| R-02: token guessing | PR-TOK-01 and attempt limits | Token generator, verifier | Verify RNG source, secret length, and limit enforcement |
| R-03: token leakage | PR-TOK-STORE-01 and recovery-page rules | Data store, mailer, proxy, observability | Tagged synthetic token absent from logs and third parties |
| R-04: replay and races | PR-WEB-01 and transaction contract | Identity service, database | GET does not consume; concurrent submits yield only one mutation |
| R-05: malicious links | Trusted URL source requirements | Link builder and tenant config | Spoofed Host or redirect URLs do not alter link target |
| R-06: resend abuse | Rate limits and rule not to cancel active tokens on new request | Issuance and mail service | Repeated requests neither change passwords, cancel valid links, nor exceed quota |
| R-07: stale sessions alive | PR-SES-01 | Session store, gateway, and all verifiers | Requests with old sessions/tokens rejected across all regions after deadline |
| R-08: MFA bypass | Scoping reset token permissions | Reset API and authentication system | MFA preserved; token cannot call factor-change or email-change APIs |
| R-09: unauthorized support action | Support workflow with permissions and evidence | Operational tooling | Insufficient roles rejected; valid actions leave audit trails |
| R-10: unsafe state restore | Invalidation requirements on restore | Backup and recovery procedures | Old tokens and revoked sessions stay inactive post-restore |

### Behavioral test scenarios

```gherkin
Scenario: Do not disclose accounts via reset requests
  Given an existing identifier and a non-existent identifier
  When two requests with identical structure are sent under the same rate-limit conditions
  Then public responses share the same status code and message structure
  And no field describes account existence or recipient address

Scenario: Link scanners do not consume tokens
  Given a valid password reset token
  When a scanner performs GET and HEAD requests to the link
  Then the current password remains unchanged
  And the user can still complete one reset with that token

Scenario: Two concurrent requests do not change password twice
  Given a valid token and two distinct compliant new passwords
  When two completion requests are sent concurrently with the same token
  Then exactly one password-change transaction succeeds absent infrastructure errors
  And the token can no longer perform a new mutation

Scenario: Reject strictly at expiration boundary
  Given a token with expires_at equal to E
  When the server processes a completion request at timestamp E
  Then the token is rejected
  And password and security version remain unchanged

Scenario: Resend requests do not break active links
  Given a user has received a still-valid link
  When additional unauthenticated reset requests arrive externally
  Then that link does not become invalid solely due to new requests
  And notification send limits remain enforced

Scenario: Successful reset does not bypass MFA
  Given an account with MFA enabled
  When a password reset completes successfully
  Then no full sign-in session is auto-created
  And signing in with the new password still requires MFA

Scenario: Old sessions are revoked per contract
  Given an account with active sessions and access tokens across all regions
  When the reset transaction commits at T0
  Then new requests using old sessions and tokens are rejected at or after T0 plus 60 seconds
  And the result remains accurate when a verifier holds stale cache
```

Concurrency tests should also cover two different tokens for the same account and account disablement between opening the page and confirming. Time tests should use a controllable clock in the test environment to check strictly before, at, and after expiration.

Never use real credentials to produce test evidence. Log inspection and authentication load testing must use synthetic accounts, fake secrets, and authorized environments.

## 12. Mistakes to avoid when specifying

| Incomplete decision | Problem | Requirement to add |
|---|---|---|
| "Signed token so it's single-use" | Signatures only prove data authenticity | Add consumption state or equivalent, checked atomically |
| "Delete token immediately on link open" | Email scanners can strip users' reset capability | Consume only when confirmation transaction completes |
| "Password change logs out everywhere" | Sessions and access tokens may be independent of password hashes | Add revocation contract and enforcement at all verifiers |
| "Send link to caller-entered email" | Attackers can redirect evidence delivery | Use only verified authoritative channels |
| "Not logging tokens at backend suffices" | URLs may already be logged at proxies or analytics | Scrub at all collection points prior to export |
| "Every new request cancels old links" | Creates DoS vector against recovering users | Resend policy preserving active links with proper rate limits |
| "Disable MFA after reset for convenience" | Email evidence gets elevated beyond scope | Factor recovery is a separate flow with commensurate assurance |
| "Email error means treat as unchanged" | Password may have already committed | Separate mutation result from delivery result; retry notifications |

## 13. Deliverables required before implementation

A password reset specification must provide user and API flows, token lifecycle, sufficient conditions to change passwords, failure behaviors, and component responsibilities. Requirement IDs must link to risks and acceptance evidence.

The design team must finalize:

1. Which evidence is allowed to reset passwords for each account group, and who manages that evidence.
2. How tokens are generated, stored, delivered, verified, consumed, and revoked, with exact time bounds.
3. How account enumeration, brute-forcing, and resending are thwarted while preserving usability.
4. Transaction boundaries among password update, token invalidation, session revocation, and event recording.
5. Impact scope across MFA, recovery email, sessions, access tokens, and integration credentials.
6. What data is retained for investigation, what must be excluded, and how to restore systems safely.

A complete password reset requirement lets implementers know precisely when a secret may be changed, testers know how to prove behavior, and operators know how to detect and handle abuse of the recovery path.
