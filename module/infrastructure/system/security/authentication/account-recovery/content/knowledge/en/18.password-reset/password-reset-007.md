# Password Reset Completion — Securely Finalizing Password Resets

In the **Password Reset** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, the completion step is the moment the system swaps out the active authentication secret. This is more than storing a new hash string: it determines which tokens lose validity, which sessions must be revoked, which proofs remain required for the next sign-in, and how the user is notified.

This lesson focuses on the span from when the user submits the new password with valid reset authority until the transaction is durably persisted. The goal is reducing account-takeover risk even under concurrent requests, lost responses, or auxiliary service failures.

## 1. What Does "Completion" Mean?

A password reset is complete once the authoritative data source has committed the mandatory changes:

1. The new password is stored using an appropriate password-hashing mechanism.
2. The used token or grant is marked consumed.
3. The password version and old-authority invalidation state are updated.
4. Session policy and related reset grants take effect.
5. Outcome and notification events are durably recorded.

Notification emails may be sent after commit. Whether the user has received the email is not the condition deciding whether the password changed.

A successful HTTP response also does not prove business correctness if the system updated the wrong account or still permits reusing the token.

### 1.1. Distinguishing Closely Related Flows

| Flow | Input Proof | Meaning |
|---|---|---|
| Change password while signed in | Re-authentication per policy, potentially including current password or another authenticator | Credential management while user still has sufficient authentication capability |
| Reset forgotten password | Token or reset grant issued after suitable recovery proof | Replace password without needing to know the old password |
| Recover MFA, passkeys, or devices | Policy proof for the lost authenticator | Handles other authenticators; not implicitly included in password-reset authority |
| Recover account suspected of compromise | Independent proof and remediation of attacker changes | Broader scope than a single password change |

Do not require users who forgot their password to enter the old password to complete a reset. Also never automatically remove MFA, delete passkeys, or change email merely because password reset succeeded.

## 2. Invariants of the Completion Step

Invariants to preserve regardless of framework or database:

- **Exact account:** target account comes from the verified reset grant, never from an arbitrary `user_id` in the request.
- **Exact purpose:** a grant for `PASSWORD_RESET` grants no authority to alter other factors.
- **Sufficient proof:** a valid token suffices only when current policy permits the completed proof combination.
- **At most one completion per grant:** replaying the same token never changes the password a second time.
- **Consistency:** consuming the grant and updating the password commit together or roll back together.
- **No old authority reuse:** tokens and sessions revoked by policy cannot continue being used.
- **No auto-login:** reset completion must not automatically become a full session.
- **No secret leaks:** passwords, tokens, and verifiers never enter logs, emails, or error responses.

A key invariant can be stated as:

~~~text
For each reset_grant_id:
  committed completions <= 1

For each committed completion:
  password update + grant consumption + version/epoch update
  belong to the same authoritative decision.
~~~

OWASP recommends users sign in through normal mechanisms after reset rather than automatically signing in, and requires notifying about the password change without sending the password in email. [OWASP Forgot Password, User Resets Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#user-resets-password).

## 3. Inputs and Authority Model

A completion request might contain:

~~~json
{
  "resetToken": "<secret token, placeholder only>",
  "newPassword": "<new password>",
  "confirmPassword": "<confirm new password>"
}
~~~

Values in the example are not real credentials. Requests must travel over HTTPS; secret fields must never be written to access logs, traces, or error reports.

Another design exchanges the link token for a scoped reset session before the user enters a password. In that case, the final request sends the reset session credential and appropriate anti-CSRF proof. Either way, authority serves only resetting and needs a clear lifecycle.

### 3.1. Tokens and Passwords Have Different Storage Designs

Suppose a reset token has 32 cryptographically random bytes encoded in Base64url. A cryptographic digest of the token can be stored for lookup; never store raw tokens. Unpredictability comes from the token's entropy, not from appending an email or timestamp to the string.

Human-chosen passwords have a different distribution. They require a salted password-hashing function with an appropriate work factor; never copy fast token hashing over to passwords.

Tokens must be parsed strictly in the issued format. With Base64url, hyphens may be part of the data; never apply hyphen-stripping or case-folding rules meant for another code format.

### 3.2. State That Must Be Re-Checked

Before deciding to change the password, check:

- Grant exists, has the right purpose, is unused, unrevoked, and unexpired.
- Grant belongs to the right account and security state version.
- Reset context binding still matches if the design uses bindings.
- Additional proofs are completed and sufficiently fresh.
- Account is currently eligible for reset per policy.
- Account is permitted to have a local password.

Never automatically add a local password to an SSO-only or passkey-only account if policy forbids it. Doing so can create a new login path outside the identity provider's control.

Lock states also require distinction: temporary lockouts from failed logins differ from suspended accounts or security holds. Never use a vague `locked` flag that accidentally bypasses suspensions or locks users out of valid recovery flows.

## 4. Validating the New Password Before Consuming the Grant

A password failing policy should not forfeit an otherwise valid reset grant. Check syntax, length, confirmation, and policy requirements prior to final consumption.

### 4.1. Use a Unified Policy

Reset and registration/password-change must share one unified backend policy. If the UI accepts a password that the login backend processes differently, a user could reset successfully and then be unable to sign in.

When applying NIST SP 800-63B-4, note requirements on minimum length by password role, blocklists, long-password support, and checking the entire password. Do not fall back on a habitual "8 characters for everything" or mandatory uppercase/lowercase/digit/symbol composition rules. [NIST SP 800-63B-4, Password Verifiers](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#password-verifiers).

For example, NIST requires a minimum of 15 characters when a password is a single-factor authenticator; shorter passwords may be allowed when used strictly in MFA, though still at least 8 characters. If a product picks one higher universal threshold for simplicity, enforce it consistently everywhere. [NIST SP 800-63B-4, Section 3.1.1.2](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#password-verifiers).

### 4.2. Unicode, Length, and Confirmation

If supporting Unicode, specify normalization and encoding before hashing. NIST recommends NFC; the chosen rule must match the sign-in step. Never use email or backup-code normalizers for passwords. [NIST SP 800-63B-4, Password Verifiers](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#password-verifiers).

In Java, `String.length()` counts UTF-16 code units, not always Unicode code points. Counting and input limits must align with policy, paired with request size caps to prevent resource exhaustion.

Never silently truncate long passwords, lowercase everything, or strip spaces. If a product has any processing rules, they must be intentional and uniform; users need to know which inputs are accepted.

The confirmation field catches typing mistakes, but does not replace any authentication proof. Allow password managers, autofill, and pasting; avoid forcing manual entry of hard-to-remember secrets.

### 4.3. Blocklists and Breached Secrets

Check new passwords against the system's blocklist policy. Never send plaintext passwords to an external service to ask whether they are leaked. If using a breach-check provider, evaluate its data-protection protocol and behavior when unavailable.

Never call slow external services while holding account locks. If checking policy changes between preparation and commit, verify the version again or rerun appropriate checks.

Never expose sensitive password history via reset endpoints. If the organization enforces reuse rules, implement them as controlled policy checks; never keep plaintext passwords for later comparison.

## 5. Preparing Password Hashes and Resource Limits

New passwords must be hashed using a suitable library and algorithm—such as Argon2id where supported—with a unique salt and parameters chosen for security, performance, and deployment environment. If an environment mandates approved algorithms, choices must comply with those mandates.

Never invent custom password hashing by looping SHA-256 or encrypting passwords so they can be read back. OWASP directs using adaptive password-hashing algorithms and explains salts, peppers, and work factors. [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

### 5.1. Hash Outside Short-Lock Transactions

Password hashing can consume significant CPU and memory. Holding database locks throughout increases contention and invites abuse.

One way to organize it:

~~~text
Check input and attempt limits
  -> preliminary grant check from authoritative source
  -> check password policy
  -> compute password hash
  -> open short transaction
  -> lock account and re-check all conditions
  -> consume grant, store hash, update state
  -> commit
~~~

Preliminary checks do not determine success. The grant may be consumed or expire during hashing; the transaction step must catch this change. Unused computed hashes can simply be discarded.

Limit concurrent hashing jobs and queue depth. Never let arbitrary Internet tokens trigger unbounded expensive hashing. Rate limits and preliminary grant checks must precede resource-intensive work.

### 5.2. Java Pseudocode for Processing Boundaries

Classes in the example are an illustrative model, not a specific framework API:

~~~java
ResetResult complete(ResetCommand command) {
    requestLimits.check(command);
    resetLimiter.check(command.context());

    VerifiedGrantHint hint =
            grants.precheck(command.resetToken(), command.context());

    PasswordPolicySnapshot policy =
            passwordPolicies.currentFor(hint.accountId());

    PreparedPassword prepared =
            policy.validateAndPrepare(
                    command.newPassword(),
                    command.confirmPassword());

    EncodedPassword encoded =
            passwordHasher.encode(prepared);

    // Callback must commit successfully before returning Completed.
    return transactions.execute(tx ->
            commitReset(tx, hint, command.context(), policy, encoded));
}
~~~

`commitReset` must re-read the grant and account state inside the transaction, rather than blindly trusting `hint`. `hint.accountId` comes from the server-verified grant record, not a client-chosen account.

Never mark the token used inside `precheck`, since the user could still submit an invalid password or hashing could fail. Clear secrets from memory to the extent the library permits and avoid copying them into long-lived objects; Java `String` does not guarantee memory erasure.

## 6. Data Model and Versioning

A minimal design contains the following entities:

| Entity | Key Fields | Purpose |
|---|---|---|
| `account_security` | `user_id`, `recovery_allowed`, `local_password_allowed`, `password_version`, `reset_epoch`, `session_epoch`, `recovery_policy_version` | Authoritative state and coordination point |
| `password_credential` | `user_id`, `password_hash`, `changed_at` | Current password verifier |
| `password_reset_grant` | `id`, `user_id`, `token_digest`, `purpose`, `issued_password_version`, `issued_reset_epoch`, `policy_version`, `expires_at`, `consumed_at`, `revoked_at` | Password reset authority |
| `password_reset_completion` | `operation_id`, `grant_id`, `user_id`, `new_password_version`, `completed_at` | Durable outcome for auditing and retry reconciliation |
| `security_outbox` | `event_id`, `event_type`, `user_id`, `payload`, `created_at` | Post-commit work items |

If using reset sessions, grants also need bindings and proof-state fields. Primary keys, foreign keys, and same-account constraints must be thoroughly designed.

Versions serve distinct roles:

- `password_version` increments when the password is changed.
- `reset_epoch` invalidates whole batches of reset grants issued before a point.
- `session_epoch` drives session revocation per policy.
- `recovery_policy_version` identifies the policy active when authority was granted.

Avoid collapsing everything into one variable without evaluating consequences. For instance, resetting a password does not automatically mean deleting passkeys; revoking sessions does not mean changing the password verifier.

Example constraints:

~~~sql
CREATE UNIQUE INDEX uq_reset_token_digest
    ON password_reset_grant (token_digest);

CREATE UNIQUE INDEX uq_completion_per_grant
    ON password_reset_completion (grant_id);
~~~

Each grant has at most one completion. Lookup efficiency must never replace purpose, account, expiry, and state checks. SQL snippets in this lesson use PostgreSQL and are not complete migrations.

## 7. Completion Transaction

### 7.1. Lock Ordering and Write Paths

An example ordering choice:

~~~text
account_security
  -> password_reset_grant
  -> password_credential
  -> completion and outbox
~~~

All password-change paths, grant issuance, recovery locks, and related operations must coordinate via the same lock point or equivalent version comparison. If only the reset endpoint locks the account while the change-password endpoint skips it, races remain.

Issuing new grants must capture `password_version` and `reset_epoch` consistently. After a reset, a grant minted from an older snapshot must never become valid authority.

### 7.2. PostgreSQL Transaction Skeleton

`ASSERT` in comments indicates an application condition that **must be checked and rolled back if false**, not an executable SQL statement. Parameters `:locked_*` come from locked rows; `:server_*` come from verified authority.

~~~sql
BEGIN;

-- 1. Lock account state by grant's user_id.
SELECT user_id, recovery_allowed, local_password_allowed,
       password_version, reset_epoch, session_epoch,
       recovery_policy_version
FROM account_security
WHERE user_id = :server_user_id
FOR UPDATE;

-- ASSERT: account is permitted to reset local password.

-- 2. Lock and re-read grant.
SELECT id, user_id, purpose, issued_password_version,
       issued_reset_epoch, policy_version, expires_at,
       consumed_at, revoked_at
FROM password_reset_grant
WHERE id = :server_grant_id
  AND user_id = :server_user_id
  AND token_digest = :server_token_digest
FOR UPDATE;

-- ASSERT: exact purpose PASSWORD_RESET;
-- bindings and additional proofs remain valid;
-- policy_version matches current policy;
-- issued_password_version = locked version;
-- issued_reset_epoch = locked reset_epoch.
-- Confirm password policy used to prepare hash still applies.

-- 3. Conditional consumption at decision time.
UPDATE password_reset_grant
SET consumed_at = clock_timestamp()
WHERE id = :server_grant_id
  AND user_id = :server_user_id
  AND purpose = 'PASSWORD_RESET'
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > clock_timestamp()
  AND issued_password_version = :locked_password_version
  AND issued_reset_epoch = :locked_reset_epoch
  AND policy_version = :locked_recovery_policy_version
RETURNING id;

-- ASSERT: exactly one row.

-- 4. Store prepared hash; never store plaintext password.
UPDATE password_credential
SET password_hash = :encoded_password,
    changed_at = clock_timestamp()
WHERE user_id = :server_user_id;

-- ASSERT: exactly one row in a password-enabled account model.

-- 5. Increment versions and revoke per example policy.
-- This example automatically invalidates older sessions.
UPDATE account_security
SET password_version = password_version + 1,
    reset_epoch = reset_epoch + 1,
    session_epoch = session_epoch + 1
WHERE user_id = :server_user_id
RETURNING password_version, reset_epoch, session_epoch;

-- Save returned values as corresponding :new_* parameters.

-- 6. Revoke sibling reset grants.
UPDATE password_reset_grant
SET revoked_at = clock_timestamp()
WHERE user_id = :server_user_id
  AND id <> :server_grant_id
  AND consumed_at IS NULL
  AND revoked_at IS NULL;

-- 7. Record durable completion.
INSERT INTO password_reset_completion (
    operation_id, grant_id, user_id,
    new_password_version, completed_at
) VALUES (
    :operation_id, :server_grant_id, :server_user_id,
    :new_password_version, clock_timestamp()
);

-- 8. Record event; payload contains no secrets.
INSERT INTO security_outbox (
    event_id, event_type, user_id, payload, created_at
) VALUES (
    :event_id, 'PASSWORD_RESET_COMPLETED', :server_user_id,
    :metadata_without_secrets, clock_timestamp()
);

COMMIT;
~~~

Only after the transaction commits successfully may the API return a completed outcome. If saving the hash, completion, or outbox fails, all changes must roll back, including `consumed_at`.

Grant expiration is checked using database time at consumption, after waiting for locks. If policy requires another deadline, express it explicitly; never use a timestamp captured at request start to overlook a token expiring while waiting.

If a reset grant was previously exchanged for a reset session, the original token may already have been consumed at exchange time. In that case, the final transaction must consume the **grant or reset session holding password-change authority**, neither trying to re-consume an already-closed token nor skipping single-use enforcement on the new authority.

### 7.3. Successful Flow

~~~mermaid
sequenceDiagram
    actor U as User
    participant A as Reset API
    participant H as Password Hasher
    participant D as Authoritative Database
    participant W as Outbox Worker
    U->>A: Submit reset authority and new password
    A->>A: Rate limits, precheck, and policy validation
    A->>H: Compute password hash
    H-->>A: Verifier encoded in storage format
    A->>D: BEGIN, lock, and re-check
    A->>D: Consume grant, store hash, increment versions
    A->>D: Revoke old rights, write completion and outbox
    A->>D: COMMIT
    D-->>A: Commit succeeded
    A-->>U: Completed; route to normal sign-in
    W->>D: Read committed event
    W-->>U: Security notification
~~~

Epoch increments must be enforced wherever tokens are used. A changed database row does not automatically invalidate cookies or JWTs in services that do not check that state.

## 8. Handling Concurrency and Races

### 8.1. Two Requests Using the Same Grant

If two instances precheck a valid token concurrently, both may compute hashes. Only the transaction decides which request commits.

| Time | Request A | Request B |
|---|---|---|
| 1 | Precheck succeeds, computes hash A | Precheck succeeds, computes hash B |
| 2 | Locks account and grant | Waits for lock |
| 3 | Consumes grant, changes password, commits | |
| 4 | | Re-reads state after acquiring lock |
| 5 | | Sees grant used or version changed, rejects |

The correct outcome is one completion and one version increment. Never allow "last writer wins" when the same grant has already been used.

In PostgreSQL `READ COMMITTED`, concurrent updates may wait for the prior transaction and re-evaluate conditions against the new row version. However, that isolation level does not automatically guarantee multi-row invariants; the design still requires locks and write-path conventions as in section 7. [PostgreSQL 18, Read Committed](https://www.postgresql.org/docs/18/transaction-iso.html#XACT-READ-COMMITTED).

### 8.2. Two Different Grants for the Same Account

A user may request links multiple times. If grants A and B were both issued at `password_version=7`, `reset_epoch=3`, completion from A advances to version 8 and epoch 4. B loses authority to overwrite the password even if B's own expiry has not passed.

Revoking sibling grant rows helps manage state; version/epoch checks provide an additional fence. Both issuance and consumption must enforce the same model, otherwise a grant minted from a stale snapshot can slip through.

Never revoke sessions or change passwords solely upon receiving an unverified request for a new link. A stranger knowing an email must not gain the ability to lock out the account owner.

### 8.3. Reset Racing with Signed-In Password Change

Authenticated password-change paths must also invalidate old reset grants per policy. If they merely write a hash without updating versions/epochs, an old link could later change the password back.

Locks and versions establish authoritative ordering. Never use the timestamp when a user opened a page to arbitrate priority; an open page has no right to freeze security state forever.

### 8.4. Concurrent Login Using the Old Password

A subtler race condition:

~~~text
Login L reads hash and password_version=7
  -> verifying old password; hashing work is still running

Reset R commits:
  -> password_version=8, session_epoch increments

Login L continues:
  -> if it reads the new epoch and issues a session without re-checking
     the verified password version, the old password could mint a new session.
~~~

The login path must bind verification results to the exact version read. Before minting a session, re-check authoritative state or use an appropriate version comparison. If the version changed, an old verification must never be promoted into a session carrying the new epoch.

Do not handle races only at the reset endpoint. Refresh-token, remember-me, and session-creation paths must also obey current state versions.

## 9. Revoking Sessions and Old Recovery Authority

### 9.1. Defining Explicit Policy

The example transaction in this lesson chooses **automatic revocation of old sessions** after reset by incrementing `session_epoch`. That is a design choice that must be enforced end to end, not an automatic behavior provided by a framework.

In routine forgot-password flows, products may adopt a different clearly evaluated policy. When handling suspected account compromise, never let a UI convenience option preserve an attacker's session.

Each authority type requires separate consideration:

| Authority Type | Handling Under Illustrative Policy |
|---|---|
| Browser sessions | Check epoch or revocation status on the backend |
| Refresh tokens | Reject tokens/families belonging to older state |
| Remember-me tokens | Invalidate or place under the same versioning mechanism |
| Other reset grants | Revoke and block via reset epoch/password version |
| Other recovery grants able to change credentials | Evaluate and revoke if capable of restoring old access |
| Self-contained access tokens | Have corresponding lookup or revocation mechanisms |
| API keys, app passwords | Dedicated policy; not implicitly revoked merely by password change |

Do not delete passkeys or TOTP seeds as an undocumented side effect. Yet if an authenticator is confirmed compromised, handle it in the appropriate incident workflow.

### 9.2. Epochs Do Nothing If Nobody Checks Them

A properly signed, unexpired JWT will still be accepted if resource servers check only signature and `exp`. Incrementing a number in a database does not change that on its own.

To make revocation effective within promised bounds, use authoritative state checks, introspection, denylists, or an equivalent version-management scheme. When using caches, bound the stale-data window and define behavior when cache updates fail.

Short TTLs only bound maximum survival time; they do not equal instant revocation. Without system-wide revocation enforcement, state the design's true limits rather than claiming all sessions are blocked immediately upon commit.

### 9.3. Races with Refresh and In-Flight Requests

If a refresh token was verified before reset yet mints a token after reset, the outcome must still bind to the verified version. Never stamp the new epoch onto an old proof to keep it alive.

Revocation also does not automatically undo a business transaction already authorized before revocation. Sensitive actions may need state checks right at their own commit points.

Never rely solely on an email-sending outbox as the revocation mechanism if the system promises immediate cutoff. The outbox can assist cleaning session stores, while token-acceptance points must enforce state fences meeting the commitment.

## 10. Retries, Double Submits, and Ambiguous Commits

### 10.1. Classifying Failures by Commit Boundary

| Incident | Meaning | Behavior |
|---|---|---|
| Password fails policy | Final consumption decision not reached | Show clear error; do not forfeit valid grant |
| Hashing failure or overload | Change not committed | Temporary error; do not mark completed |
| Hash or completion write error | Transaction rolls back | Old password and grant state remain consistent |
| Commit succeeded, HTTP response lost | Reset completed | Do not reuse grant to change password again |
| Connection dropped during commit | API outcome unknown | Reconcile completion against authoritative source |
| Email or cache cleanup failed post-commit | Password changed | Retry auxiliary tasks; do not reopen grant |

Never report "password not changed" merely because a request timed out. A timeout only indicates the client did not receive the response in time.

### 10.2. Reconciling via Completion Records

`password_reset_completion` indicates which operation committed, for which account/grant, and at which version. It contains no passwords, raw tokens, or password hashes.

Outcome lookups must bind to the reset context or a controlled receipt; never expose a public endpoint letting anyone knowing an email probe when an account changed its password.

An old completion proves only that the operation completed when recorded. It does not guarantee the current password is still the one set then, because the user may have changed it again afterward.

Never determine commit success by attempting to sign in with the new password. Doing so can mint sessions, trigger rate limits, depend on MFA, and still fail to explain transaction state fully.

### 10.3. If Adding Idempotency

Idempotency keys can bind an operation to the verified grant and context. After completion, the same operation returns only the existing outcome receipt without rerunning updates.

Specify the contract clearly when a later request sends a different password. Never imply "the new password in the later request was accepted" if the server is only returning the prior operation's receipt. Clients can be directed to query status via a separate flow or have resubmissions rejected per the API contract.

Never store an extra SHA-256 of the password just to recognize retry payloads: it creates a fast verifier for offline password guessing. Idempotency designs should avoid retaining unnecessary secrets or new verification digests.

Double submits from clicking twice must be handled safely by the backend even without dedicated idempotency. Disabling UI buttons only helps UX.

### 10.4. Never Use Compensating Transactions to Revive Old Authority

After commit, failed email delivery or client-reported errors are never reasons to restore the old hash or set `consumed_at=NULL`. Such compensation can resurrect a stolen token.

If a fresh reset is needed, issue new authority after proper proof. Never email a server-generated new password to "fix" delivery errors.

## 11. Completion UI and Re-Signing In

### 11.1. Opening a Link Is Not Consuming Authority

Email scanners, link previewers, and browsers may send `GET` automatically. Never change the password or consume password-change authority merely because a link was opened.

If there is a step exchanging the link for a scoped context, design it so automated scanner visits do not silently strip the user's reset capability. Completing the password change requires an intentional request carrying necessary proof and inputs.

Reset pages should minimize token exposure surfaces: omit unnecessary analytics tools, redact sensitive details in logs, and set appropriate referrer/cache policies. For example:

~~~http
Cache-Control: no-store
Referrer-Policy: no-referrer
~~~

Tokens in the initial link URL can still reach infrastructure logs if not scrubbed at intake; page headers do not erase already-recorded logs. Once the context is established, users can be moved to a token-free URL under a secure design.

When using a reset-context cookie, apply `Secure`, `HttpOnly`, appropriate `SameSite`, and anti-CSRF controls. Check request origin and context binding per architecture; never assume having a token in some random field eliminates all CSRF risk.

### 11.2. Post-Commit Messaging

Example text:

> Your password has been reset. Please sign in with your new password. If you did not perform this action, please open security support.

Display completion only after the backend returns an authoritative outcome. Never put tokens, full emails, or passwords into the success page, redirect URLs, or toast messages.

If using POST/Redirect/GET, pick a server-controlled destination and ensure the redirect carries no secret data. A `returnUrl` parameter must never create an open redirect.

Never echo the new password from the server to refill browser inputs. Confirmation inputs must follow the same published rules; policy errors must never leak tokens or account data.

### 11.3. Signing In via Normal Mechanisms

After reset, users sign in through the standard flow. If the account has MFA, MFA must still be completed. If MFA is also lost, route to a dedicated recovery workflow; never skip a factor merely because the user just reset their password.

When creating a new session upon sign-in, generate a fresh session identifier via the framework rather than promoting the reset-context cookie into a full-privilege session. OWASP requires regenerating session IDs upon privilege transitions to mitigate session fixation. [OWASP Session Management, Renew the Session ID](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#renew-the-session-id-after-any-privilege-level-change).

If the browser is signed into another account, the target account still comes from the grant. Prevent reset actions from silently switching the identity of an active session. The UI should explain the next login step without revealing details beyond permitted context.

## 12. Notifications, Audits, and Post-Commit Outbox

An event may include internal references and versions; values below are illustrative only:

~~~json
{
  "eventId": "evt-reset-example-01",
  "eventType": "PASSWORD_RESET_COMPLETED",
  "operationRef": "op-example-23",
  "accountRef": "account-internal-42",
  "grantRef": "grant-internal-17",
  "passwordVersion": 8,
  "sessionEpoch": 12,
  "outcome": "COMMITTED"
}
~~~

Record trusted timestamps, flow type, and minimum necessary risk metadata. Include no passwords, password hashes, tokens, token digests, or cookies in the payload.

Audits and outbox entries are written inside the same transaction. Workers send notifications via registered channels evaluated by policy as safe. Content must contain no new passwords or unlimited reset links.

An "it wasn't me" channel needs a controlled incident-response workflow; never allow an easily spoofable request to reset the password again or permanently lock the account.

Outboxes typically need retries and may emit duplicate events. Consumers should deduplicate using `eventId` where possible. Version-related events must also tolerate out-of-order delivery: never let an epoch-11 event arriving after epoch-12 regress state back to 11.

A session-cleanup job must revoke strictly the old session scope without accidentally deleting valid sessions created after the reset due to late events. Events can carry epochs or version watermarks rather than issuing an indiscriminate "delete all as of worker run time."

Useful metrics include committed completions, transaction errors, spent-token rejections, lock wait times, hasher load, outbox event age, and session revocation latency. Never use raw account identifiers or tokens as metric labels.

## 13. Password Reset in Suspected-Compromise or IdP Systems

### 13.1. Changing Password Alone Is Not Full Control Recovery

Attackers may still hold sessions, refresh tokens, API keys, or authenticators they added. They may also have altered contact information earlier.

Incident workflows must review authenticators and unauthorized changes using trustworthy proof per policy. Never merely send notifications or new codes to a recently changed address and declare the account safe. OWASP emphasizes that a single password reset may not regain control of a compromised account. [OWASP Forgot Password, Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise).

Never blindly revert all old addresses or phone numbers: they might have been changed because access was lost. History aids evidence evaluation, not automatic reversal of every change.

### 13.2. When Passwords Reside at an IdP or External Service

The PostgreSQL transaction in this lesson covers only mutations within that single authoritative data source. It does not make an HTTP password-change call to an IdP atomic with the local database.

If an IdP manages passwords, use completion flows supported by the IdP and record its authoritative outcome. Never create a fallback local password to work around integration errors.

When coordinating multiple systems, durable state tracking is needed, such as:

~~~text
PENDING_EXTERNAL
  -> PROVIDER_CONFIRMED
  -> LOCALLY_FINALIZED
~~~

This is an illustrative model. Operations must be bound, replay-protected, and reconcilable on timeouts; use provider idempotency if available. Never treat a request timeout as proof the IdP did not change the password, and never let an uncertain-outcome operation arbitrarily grant further permissions.

When displaying success, reflect what has actually been confirmed. If policy mandates revocation at both IdP and RP, track both instead of flipping one local flag.

## 14. Common Design Mistakes

| Design | Consequence |
|---|---|
| Consume token and commit separately before saving hash | User loses reset authority while password stays unchanged |
| Save hash first, consume token later in another transaction | Token can change the password multiple times |
| Trust `user_id` in request body | One account's token can mutate another account |
| Check token only when opening the page | Expired or revoked tokens still complete |
| Auto-sign in and skip MFA | Password reset becomes a control-bypass vector |
| Delete only the current cookie | Sessions or tokens on other devices stay active |
| Send email before commit | Success notice sent for a rolled-back change |
| Reopen token when notification fails | Resurrects potentially compromised authority |
| Increment epoch without services checking it | Revocation exists only on paper |
| Verify old password then issue session with new version | Login race outlives the just-completed reset |
| Put password into fast-hash retry fingerprint | Creates an offline password-guessing surface |
| Use password fallback for SSO-only accounts | Creates an out-of-policy access path |
| Change hash via support tool skipping version/epoch | Old links and sessions can come back to life |
| Restore pre-reset snapshot | Old passwords and tokens can reappear |

Restores require a dedicated policy: replay trusted revocation history or invalidate affected authorities before serving traffic. Failovers risking loss of committed transactions also bound single-use guarantees; application algorithms cannot repair lost history.

## 15. Practical Scenario and Required Verifications

### 15.1. User Submits Twice, First Response Lost

Mai forgot her password, still holds policy-required methods, and receives a valid reset grant.

1. Mai enters a new password; request A passes validation, computes the hash, and enters the transaction.
2. Due to slow network, the browser sends request B with the same grant.
3. A consumes the grant, stores the hash, increments version/epoch, records completion, and commits.
4. Response A is lost before reaching the browser.
5. B acquires the lock afterward, sees the grant used or epoch mismatched, and does not write the hash again.
6. Controlled outcome reconciliation identifies operation A as completed, or the UI directs signing in per product contract.
7. Mai signs in with the set password and still completes MFA if required.
8. Notification email may arrive later; slow delivery does not revert operation A to incomplete.

If B carries a different password, the server must never switch to password B and call it a retry. A grant allows only one completion.

### 15.2. Scenarios That Must Be Proven

The table below states design verification requirements, not executed test results on an application.

| Scenario | Required Outcome |
|---|---|
| Valid grant, compliant password | One completion, new hash, and versions incremented exactly once |
| Weak password or mismatched confirmation | Password unchanged; valid grant unconsumed |
| Grant with wrong purpose or different account | Rejected; no credential modification |
| Used, expired, or revoked grant | No new completion created |
| Two requests using same grant across two instances | At most one committed update |
| Two grants from same account snapshot | Losing grant does not overwrite outcome after version/epoch changed |
| Grant expires while hashing or waiting for locks | Re-checked and rejected per deadline |
| Password or recovery policy changes before commit | Stale snapshot not used against current policy |
| Completion or outbox write fails | Both hash and grant state roll back |
| Commit succeeds while response drops | No second reset; appropriate outcome reconciliation |
| Concurrent login with old password | Never mints a new session from an old-version proof |
| Refresh token racing with reset | Never revives authority with the new epoch |
| Unexpired old JWT | Behavior matches actual revocation mechanism and commitments |
| User with MFA or lost MFA | Never skips MFA due to password reset |
| SSO-only account | Never adds a local password |
| Email error or duplicate/out-of-order events | Never reverts password or decrements epoch |
| Scanner opens link via GET | Never completes password change or strips reset rights unexpectedly |
| Active session belongs to another account | Target account remains determined by grant |
| Body, URL, trace, and error reports | Never leak passwords or tokens |
| Restore/failover to older data | Fences handle affected rights and states |

Concurrency testing requires multiple independent connections or processes observing completions, password versions, and actually accepted sessions. Counting HTTP 200 responses or inspecting only the final hash is insufficient to catch every erroneous write.

## 16. References and Scope of Examples

- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): setting a new password, re-signing in, tokens, and incident handling.
- [NIST SP 800-63B-4 — Password Verifiers](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#password-verifiers): password policy and handling.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password hashing, salts, and work factors.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle and session ID regeneration.
- [PostgreSQL 18 — Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html): concurrent updates and isolation level limits.

The version/epoch model, table names, Java, SQL, and automatic session-revocation policy in this lesson are illustrative designs. They must be fully integrated with the system's authoritative credential, session, MFA, and recovery stores; they are not production-ready deployment code or compliance certification.
