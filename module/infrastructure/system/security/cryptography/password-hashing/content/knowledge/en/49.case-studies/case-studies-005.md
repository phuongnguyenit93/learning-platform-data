# Case Study: Secure Password Reset

## Context

The hypothetical company Sao Mai operates an HR portal for roughly 28,000 employees. Users log in with their corporate email and password. The authentication service stores password hashes in a dedicated database; new passwords are hashed using Argon2id with parameters benchmarked on production infrastructure. Each record has a unique salt, and the hash format stores all information required by the library for verification.

The support desk receives a surge of "I forgot my password" requests after long holidays. The legacy process required employees to call in, provide their employee ID, and answer security questions. Support staff then set a temporary password and read it over the phone. That approach created extra workload, caused transcription errors, and risked disclosing temporary passwords to someone other than the account owner.

The product team wants to move to an email-based self-service flow. The security team supports reducing recovery time, but mandates that the new workflow resist account enumeration, resist email-sending abuse, protect reset tokens, and ensure new passwords are stored using proper password hashing.

This is a simulated scenario for learning design and operations. Company names, account counts, and rollout milestones do not describe any real-world system.

## Problems to Solve

During an initial assessment, the team identified four weaknesses across the legacy workflow and the initial draft design:

1. The forgot-password screen planned to return "Email does not exist" when an account was not found. Attackers could abuse this response to harvest an employee directory.
2. The initial design generated tokens by concatenating the employee ID with the request timestamp. That value is predictable and lacks sufficient entropy.
3. The team proposed storing raw tokens in the database for convenient lookup. If the token table were read without authorization, an attacker could redeem still-valid reset links.
4. To save development time, a prototype branch updated passwords with raw SHA-256. This is unsuitable for human-chosen passwords because SHA-256 is far too fast and lacks tunable password-hashing cost.

The design goal is to allow employees to set a new password via a verified recovery channel while protecting accounts even if someone probes identifiers, floods requests, or obtains a copy of token records.

## Threat Analysis

The team models potential behaviors before choosing solutions:

| Actor or Event | Objective | Risk to Address |
|---|---|---|
| Account enumerator | Identify which emails belong to employees | Leaking employee directory via messages or response timing |
| Bulk-request bot | Flood mailboxes or email queues | Denial of service, increased cost, and causing employees to ignore legitimate emails |
| Token thief | Change another user's password | Account takeover while the token remains valid |
| Database reader | Find active tokens or password hashes | Redeeming plaintext tokens if stored raw; offline guessing if password hashes are taken |
| Email scanner | Automatically open links for safety inspection | Consuming the token before the employee actually opens the link |
| Legitimate user | Regain access quickly | Getting stuck due to vague messages, expired links, or confusing instructions |
| Email hijacker | Read reset emails | Could reset the password if email is the sole recovery channel |

A verified email address is a common recovery channel, yet mailbox control is not absolute proof that the requester is the account owner. Consequently, privileged accounts or accounts exhibiting high-risk signals may require additional verification, such as existing MFA or a controlled support workflow.

## Chosen Design

The team agrees on the following decisions:

- Send reset links only to the verified corporate email currently bound to the account.
- Return identical messages and response structures for both existing and nonexistent identifiers.
- Generate tokens using a CSPRNG with 32 random bytes. Tokens are scoped exclusively to password reset, carry a short lifetime, and are single-use.
- Store the SHA-256 digest of the token in the database. Because random tokens have high entropy, a fast hash is suitable for digest lookup; user passwords must still use a slow password hash such as Argon2id.
- Never consume tokens when a browser merely loads the page via GET. Tokens are consumed only when the user submits the POST form to complete the reset and the server verifies the token.
- Generate new password hashes using the approved Argon2id library with a fresh salt. Never use raw SHA-256 for passwords.
- Within a single transaction, mark the token consumed, update the hash, and revoke the account's other reset tokens. Only one concurrent request is permitted to succeed.
- Revoke sessions and refresh tokens per policy, preserve enrolled MFA, and send a security notification after a successful change.
- Never lock accounts solely because of repeated reset requests; enforce multi-dimensional rate limits so the reset feature cannot be weaponized for denial of service.

### Flow Architecture

~~~mermaid
flowchart TD
    A[Employee enters email] --> B[Reset request API]
    B --> C[Normalize identifier and rate limit]
    C --> D{Account exists and email verified?}
    D -->|Yes| E[Generate random token]
    E --> F[Store digest and expiration]
    F --> G[Enqueue email delivery]
    D -->|No| H[Do not create token]
    G --> I[Generic response]
    H --> I
    I --> J[Employee opens reset page]
    J --> K[Enter new password and submit POST]
    K --> L[Validate token and password policy]
    L --> M[Transaction: consume token and update hash]
    M --> N[Revoke sessions and other tokens]
    N --> O[Notify password reset success]
~~~

Email delivery is queued so the API responds consistently without depending directly on email provider latency. The queue carries only data required to send the message; raw tokens must be protected as secrets and never appear in logs or analytics systems.

## Data Model

The existing account table includes the following relevant fields:

| Field | Meaning |
|---|---|
| `account_id` | Internal account identifier |
| `verified_email` | Verified recovery email address |
| `password_hash` | Argon2id hash and metadata in library format |
| `credential_version` | Credential version used to control concurrent updates if applied by the system |
| `mfa_state` | Status of enrolled MFA methods |
| `account_state` | Operational status of the account |

The reset token table is designed as follows:

| Field | Meaning |
|---|---|
| `token_id` | Token record identifier |
| `account_id` | Account authorized for reset |
| `purpose` | Scoped purpose, always `password_reset` for this flow |
| `token_digest` | SHA-256 digest of the random token |
| `created_at` | Creation timestamp |
| `expires_at` | Expiration timestamp |
| `consumed_at` | Redemption timestamp; null when unused |
| `revoked_at` | Early revocation timestamp if applicable |

Never store the raw token. The token table must have proper indexes for digest lookup and expired-record cleanup. Verification queries always bind the token to the matching account, purpose, expiration window, and unused state.

## Step-by-Step Implementation

### Step 1: Receiving the Request

The employee opens the login page, selects **Forgot password?**, and enters their email. The UI checks basic formatting and submits the request to the API.

The API normalizes the email consistently with registration rules. Do not arbitrarily lowercase or strip dots/plus tags according to email-provider conventions unless the system's identity policy explicitly defines that rule.

The API enforces rate limits by normalized identifier, IP, device or risk signal, and aggregate traffic. When thresholds are exceeded, the system still returns the generic response without generating new emails. Never lock accounts, as an attacker could intentionally flood reset requests to block the legitimate owner from logging in.

UI response:

> If this address matches an account, we will send password reset instructions. Please check your inbox and spam folder. You can request a new link if the current link expires.

This message does not confirm whether the email exists. The API should return the same status code, payload structure, and handling behavior whether or not the account exists in the system. Email sending runs asynchronously to limit response-timing discrepancies.

### Step 2: Generating and Storing the Token

When the account exists, is active under policy, and has a verified recovery email, the service generates a token using a cryptographic random generator. Pseudocode example:

~~~text
raw_token = CSPRNG(32 bytes)
token_for_email = BASE64URL_ENCODE(raw_token)
token_digest = SHA256(raw_token)

database.insert({
    account_id: account.id,
    purpose: "password_reset",
    token_digest: token_digest,
    created_at: now,
    expires_at: now + configured_short_lifetime,
    consumed_at: null,
    revoked_at: null
})

enqueue_email(
    recipient = account.verified_email,
    reset_link = official_reset_url(token_for_email)
)
~~~

32 random bytes correspond to 256 bits of entropy. Guessing such a token is practically infeasible when generated properly. The exact lifetime must balance risk, mail delivery speed, and user experience—for example, trialing 20 minutes and measuring completion versus expiration rates to tune accordingly.

SHA-256 is used to store the token digest because the token is randomly generated with high entropy. Never apply this same choice to human-chosen passwords, which have far lower entropy and require a password hashing algorithm with appropriate computational cost.

When issuing a new token, the service revokes earlier reset tokens for the same account per policy to reduce the number of active links. Token creation and prior-token revocation must be handled consistently so two concurrent requests cannot both leave unintended valid tokens behind.

### Step 3: Sending the Email and Protecting the Link

Emails are sent exclusively to the verified recovery address. The message clearly states that a reset was requested, that the link expires, how to request a new link, and how to report if the user did not initiate the request. Emails never contain temporary passwords or password hashes.

Links must use HTTPS and an official hostname taken from trusted configuration. Never build URLs by concatenating a client-supplied `Host` header. If the design places the token in the URL, you must:

- Scrub paths or query strings containing tokens from access logs, proxy logs, APM, error trackers, and analytics.
- Set `Referrer-Policy: no-referrer` and an appropriate CSP policy.
- Load no third-party scripts, tracking pixels, or external resources on the reset page.
- Never forward tokens via redirects to domains outside an allowlist.
- Remove the token from the address bar as soon as the page captures it and before loading unnecessary content.

One option is placing the token in the URL fragment so the browser reads it and submits it in the POST body; fragments are not transmitted in normal HTTP requests. Whichever approach is chosen, the token must still be protected in browser memory and never logged.

### Step 4: Opening the Reset Page

When the employee clicks the link, the page renders the form to set a new password. Some email security gateways automatically open links with GET requests to scan them. Therefore, GET only loads the page and may perform non-destructive checks; it must never consume the token or change the password.

The interface should:

- Explain password requirements before form submission.
- Allow show/hide password, pasting, and password managers.
- Support keyboards, screen readers, and clear text error messages.
- Not ask the user for their current password since they are in a recovery flow.
- Provide clear instructions when a link is expired or already used: return to the login page and request a new link.

If the token arrives via URL fragment, the browser-side app reads the value and clears the fragment from the address bar using browser history APIs, then submits the token inside the POST body to the reset API.

### Step 5: Verifying the Token and New Password

The API validates CSRF protection and rate limits on the reset endpoint. It hashes the submitted token and looks up the matching record. A record is valid only if:

- The digest matches.
- The purpose is `password_reset`.
- The token has not expired.
- The token has not been consumed or revoked.
- The account remains in a state eligible for recovery under policy.

Next, the API validates the new password. The system allows long passwords, supports password managers, does not silently truncate, and checks against common or compromised passwords per policy. Do not force rigid composition rules if they hinder users from choosing strong passwords.

The new password is passed to the approved password hashing library. The library generates a fresh salt and computes an Argon2id hash with benchmarked parameters. The complete hash string and metadata are stored on the account record. Never use the token digest, an old salt, or the reset token as the password salt.

### Step 6: Atomic Token Consumption and Account Update

Token verification, marking the token consumed, and replacing the password hash must be structured to prevent two requests from succeeding concurrently. Pseudocode:

~~~text
submitted_digest = SHA256(submitted_token)
token = find_token_by_digest(submitted_digest)

if token is missing
   or token.purpose != "password_reset"
   or token.expires_at <= now
   or token.consumed_at is not null
   or token.revoked_at is not null:
    reject_reset()

validate_new_password_policy(submitted_password)
new_hash = ARGON2ID_HASH(submitted_password, approved_parameters)

begin transaction

consumed = update token
    set consumed_at = now
    where token_digest = submitted_digest
      and purpose = "password_reset"
      and expires_at > now
      and consumed_at is null
      and revoked_at is null

if consumed_rows != 1:
    rollback
    reject_reset()

replace account.password_hash with new_hash
increment account.credential_version
revoke other reset tokens for account
revoke sessions and refresh tokens according to policy

commit
~~~

In a real system, verify the updated row count and ensure the transaction rolls back if any required step fails. A conditional update statement can substitute for row locking provided only one request can transition the token from unused to consumed. Hashing can run before the transaction to shorten lock duration; however, the token must still be re-checked and consumed atomically inside the transaction prior to commit.

If two requests submit the same token almost simultaneously, one consumes it successfully; the second sees the token already used and is rejected. The second request must never be allowed to overwrite the password just set by the first.

### Step 7: Completion and Notification

Once the transaction commits:

- Revoke sessions and refresh tokens per company policy. If the current session is kept, that behavior must be explicitly defined and tested.
- Preserve enrolled MFA. Password resets must never automatically disable MFA or remove authenticators.
- Send a password-changed notification email to the verified contact channel. The email explains how to contact support if the user did not perform the action.
- Log the successful reset event with internal account ID, timestamp, and session revocation outcome; never log passwords, tokens, digests, or hashes.
- Display a clear confirmation and guide the user to log in again.

If sending the notification email fails after the transaction commits, do not roll back the new password. Log the mail failure and let the queue retry via operational mechanisms; the updated account must remain in a consistent state.

## Pre-Release Test Results

The team tests using simulated accounts in staging. Critical test cases:

| Test Case | Expected Result |
|---|---|
| Reset request for existing vs. nonexistent email | Identical message, status code, and response structure |
| Unverified email | No reset link sent to that address |
| Repeated requests from one identifier or IP | Rate limits enforced; accounts not locked to deny legitimate access |
| Generated token | High entropy, scoped purpose, time-limited, and digest-only storage |
| Expired, invalid, used, or revoked token | Safely rejected with instructions to request a new link |
| Email scanner opening URL via GET | Does not consume token or alter password |
| Two concurrent POSTs with same token | Only one request succeeds |
| New password fails policy | Rejected with understandable guidance |
| Valid new password | Argon2id hash stored with fresh salt; no plaintext stored |
| Successful reset | Old sessions and tokens revoked per policy; MFA intact; notification email queued |
| Logs and APM | No tokens, passwords, hashes, or sensitive URLs |
| Transient email provider outage | API still returns generic response; queue retries under monitoring |

Additional security testing covers CSRF, open/external redirects, referrer leaks, token brute forcing, token replay, cross-account access, transaction failures, and unauthorized access to the token table.

## Staging Incident

During testing, QA noticed that the test environment's email scanner automatically opened reset links immediately after delivery. The initial implementation marked the token as used on GET. When the test employee opened the email afterward, the link reported itself expired.

The team halted rollout and identified the root cause: the GET endpoint both rendered the page and consumed the token. That behavior is incompatible with email environments using automated link scanning.

Remediation:

1. Separate GET page rendering from POST reset completion.
2. GET makes no changes to token state, hashes, or sessions.
3. POST verifies and consumes the token inside the same transaction that updates the password hash.
4. Add automated tests simulating an email scanner issuing multiple GETs before the user submits POST.
5. Re-audit logs to confirm tokens do not appear in access logs or telemetry.

Once tests passed, the team resumed rollout across user cohorts. The key takeaway is that reset links may be fetched automatically by intermediary systems; security state must change only when the user explicitly submits a verified completion request to the server.

## Rollout and Operational Results

The team rolls out in three stages:

| Stage | Scope | Gate to Expand |
|---|---|---|
| Internal trial | QA staff and operations team | Zero token, hash, session, or log-leakage defects |
| Limited rollout | Volunteer employee cohort | Completion rate and latency within thresholds; no enumeration signals |
| Company-wide rollout | Eligible accounts | Dashboards, alerts, support readiness, and response runbooks active |

The team monitors aggregate metrics:

- Percentage of reset requests resulting in completion.
- Time from request to setting a new password.
- Rate of tokens expiring before use.
- Number of requests throttled by identifier, IP, and aggregate volume.
- Email delivery failure rate and queue processing time.
- Number of resets requiring support intervention.
- Count of successful reset events and revoked sessions.

Metrics are aggregated over time and operational cohorts. The team does not collect passwords, tokens, or hashes for UX analysis. When token expirations rise, the team inspects lifetimes, email latency, and UI instructions; when throttled requests spike, they check for abuse and tune thresholds deliberately.

## Lessons Learned

This case study demonstrates that password reset is a full authentication flow with direct impact on account control. Good design integrates user experience, token protection, and password hashing:

- Generic responses curb account enumeration while still guiding users to check email and request new links.
- Reset tokens must be random, high-entropy, purpose-bound, time-limited, and single-use.
- Fast digests like SHA-256 are appropriate for storing high-entropy random tokens; user passwords require dedicated password hashing such as Argon2id with unique salts.
- GET must never consume tokens because email scanners fetch links automatically. POST must verify and update state atomically.
- Successful resets must handle sessions, refresh tokens, MFA preservation, and security notifications per policy.
- Logs, queues, APM, and analytics can all leak tokens if not carefully controlled.

## Discussion Questions

1. Why is using SHA-256 to store the digest of a reset token acceptable, whereas using raw SHA-256 to store passwords is unsafe?
2. If a system returns "Email does not exist" for an unregistered identifier, how can an attacker exploit that information?
3. Why shouldn't a GET request mark a reset token as consumed?
4. If two reset requests submit the same token nearly simultaneously, what must the transaction guarantee?
5. After a successful reset, why consider revoking sessions and refresh tokens while keeping enrolled MFA intact?
6. If reset emails are delayed and token expiration rates climb, which metrics should operations examine before extending token lifetimes?

Learners should answer by linking each decision to an attack path or practical user friction point, then identifying evidence that confirms the control works properly.
