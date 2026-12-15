# Reset rules: designing a secure and enforceable password reset policy

**Password reset policy** is the set of rules defining **when an account needs a password reset, who is authorized to initiate it, what evidence suffices to complete it, what requirements the new password must meet, and how existing access sessions are handled**. It governs the **credential lifecycle**, not merely the lifetime of an emailed link.

A poorly designed policy causes two opposite harms. Too loose, and adversaries abuse the "forgot password" path to take over accounts without defeating password hashing or MFA. Too rigid, and the system forces constant password changes, encourages guessable passwords, or turns reset requests into a user-harassment tool. A sound policy must therefore be **risk- and evidence-based**, provide legitimate recovery, and be enforced through testable technical controls.

Within module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, the objective is storing and verifying passwords safely against offline guessing; distinguishing one-way password hashing from general-purpose encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salts, work factors, hash upgrades, and login protection. This lesson belongs to the **Password Policy** chapter and focuses on **reset rules** and the coordination among password policies, reauthentication, account recovery, new hashing, and session management.

## 1. Distinguishing reset, change, rehash, and recovery

These terms are often conflated, yet their authorization requirements and credential effects differ.

| Operation | Does the user need the current password? | Required evidence | Effect on credential |
|---|---|---|---|
| **Password change** | Usually yes, or must reauthenticate via an approved method | Valid session, recent reauthentication/MFA per risk tier | New hash of the new password with a fresh salt |
| **Password reset** | **Not necessarily** | Token or recovery flow authorized to replace the credential | New hash of the new password with a fresh salt |
| **Forced reset** | Does not necessarily know old password | System security decision, followed by user proving recovery authority | Old credential no longer eligible for normal sign-in per policy |
| **Rehash/hash upgrade** | Requires valid plaintext at verification or when user sets a new one | Valid password match; satisfy policy preconditions | New hash of the **same** password, with a fresh salt and/or updated cost |
| **MFA/email recovery** | Not identical to password reset | Dedicated factor/channel recovery policy | Can affect access channels, but does not by itself grant password-change authority |

**Rehashing is not resetting.** If an account still holds low-cost bcrypt, the system can rehash after a valid login without forcing the user to pick a different password when there is no evidence of exposure. Conversely, if the **plaintext password itself was exposed**, raising cost and generating a fresh salt for that same password does not stop an adversary who already knows the string.

## 2. When should users be required to reset their password?

Modern policies should **prioritize event- and risk-driven resets** rather than arbitrary scheduled rotation without evidence of risk. Organizations may carry specific industry or regulatory obligations; document those exceptions and their basis clearly.

### Signals that can trigger a reset

1. **Confirmed exposure of the password or plaintext credential:** requires replacing the actual secret, not just swapping salts.
2. **Credible evidence of account takeover**: unauthorized logins or actions, abnormal recovery channel changes, or stolen sessions.
3. **Password hash database exposure:** evaluate algorithm, salt, work factor, scope, and offline-guessing exposure to decide on forced resets or proportionate action.
4. **Active password detected in a breached dataset:** may require choosing a new password under a risk-assessed policy, even before takeover evidence appears.
5. **User-requested reset:** forgotten password, lost access, or voluntary replacement due to suspected exposure.
6. **Account provisioned with a valid temporary password under a special workflow:** require setting a personal password on first use; never carelessly email plaintext temporary passwords.
7. **Controlled administrator protective action:** applied to scoped accounts during an approved incident, with auditing and notification.
8. **Obsolete storage mechanism detected:** upgrade hash or reset depending on circumstances; parameter upgrades alone do not always require changing plaintext if exposure risk is absent.

### Reasons that should not automatically mandate a reset

- **30/60/90 days elapsed** with no risk signal, unless bound by a specific requirement.
- **User signs in from a new device** after completing strong authentication with no other anomalies.
- **Argon2id/bcrypt library upgraded** when it can still verify legacy hashes and rehash after valid authentication.
- **A reset request sent to the user's email**, because that request itself could have been triggered by an attacker for harassment.
- **A few wrong password entries**, which may be typos or an attacker trying to force continuous resets on a victim.
- **MFA not yet enabled**, where the appropriate measure is encouraging MFA enrollment or enforcing additional authentication policy.

There is no universal "every password must rotate periodically to stay safe" rule. Overly frequent resets drive predictable patterns, inflate support costs, and lock out legitimate users.

## 3. Decision matrix by event and confidence level

| Event | Known certainty | Suggested decision | What not to claim |
|---|---|---|---|
| **New** password blocked at creation for appearing in breached set | Newly entered input belongs to risky set | Reject password on the form, suggest another | That the current account was definitely breached |
| **Current** password discovered in breached dataset | Value is no longer suitable | Require or prioritize password change per policy | That our own system definitely leaked |
| Repeated failed logins | Sign of guessing attempts | Rate limit, abuse detection, optional step-up; do not default to reset | That the password is already known |
| Evidence of unauthorized login | Credible takeover likelihood | Force reset, revoke sessions, audit MFA/email changes | That all data was read unless verified |
| Exposed Argon2id/bcrypt/PBKDF2/scrypt hash table | Offline cracking risk; severity depends on parameters and password strength | Analyze risk and scope, decide reset/rotation | That hash exposure equals plaintext exposure for all users |
| Confirmed potential plaintext password access | Direct risk to underlying secret | Force reset and respond to sessions/MFA proportionally | That merely raising work factor repairs the secret |
| Only KDF cost needs upgrading from old policy | Stored hash needs upgrade | Rehash on valid verify, or controlled reset if unconvertible | That every account must pick a new password because an algorithm updated |
| User clicks "forgot password" | Reset requested, owner not yet verified | Send rate-limited challenge to registered channel; do not alter credential | That the requester owns the account |

**A forced reset decision must rest on clear evidence or policy conditions**, with an accountable owner/mechanism and an appeal path. Never let a client self-flag "high risk" to force others into resets or trigger unbounded emails.

## 4. Policy states that must be managed

Rather than relying on a single UI boolean `must_change_password`, systems should model state clearly enough for all services to enforce **active permissions and conditions**.

~~~text
account_security:
  account_id
  password_policy_version
  credential_version
  password_action_state
  password_action_reason_code
  password_action_created_at
  password_action_resolved_at
  session_security_epoch
  account_status

password_reset_challenge:
  challenge_id
  account_id
  purpose = "password-reset"
  token_digest
  issued_at
  expires_at
  consumed_at
  revoked_at
  challenge_version
~~~

These fields form an **illustrative data model**, not mandatory DDL. `password_action_reason_code` should be a controlled internal code without storing plaintext passwords or unnecessary investigative details. `credential_version` is a record version for concurrency handling; it is **distinct** from password KDF algorithm versions and policy versions.

### Lifecycle of a forced reset

~~~mermaid
stateDiagram-v2
    [*] --> NORMAL: Credential valid per policy
    NORMAL --> ROTATION_REQUIRED: Risk event or valid rule
    ROTATION_REQUIRED --> RECOVERY_PENDING: Issue challenge
    RECOVERY_PENDING --> ROTATION_REQUIRED: Token expired / invalid / revoked
    RECOVERY_PENDING --> NEW_CREDENTIAL_COMMITTED: Authority verified + new password committed
    NEW_CREDENTIAL_COMMITTED --> SESSION_RECONCILIATION: Apply revocation / re-auth
    SESSION_RECONCILIATION --> NORMAL: Policy satisfied
~~~

**Never clear forced-reset state simply because a notification email was sent.** State must resolve only once the system has proof that the **new credential committed** and remaining policy conditions actually executed.

### Authorization while reset is required

Depending on risk, an application may:

- Reject all logins using the old password and permit only the recovery path.
- Grant a **restricted session** strictly to complete the reset after appropriate proof, blocking business APIs.
- Require additional step-up/recovery for high-privilege accounts.
- Revoke old sessions/tokens per policy; never grant full access from a client flag claiming the password changed.

The common invariant is **server-side state enforcement**, never relying on the frontend to redirect users to a password-change screen.

## 5. Self-service flow when a user forgets their password

A typical self-service reset flow:

1. User submits account identifier over HTTPS.
2. Server checks rate limits, input validity, and challenge-issuance eligibility.
3. Server returns a **neutral message**, without confirming whether the identifier has an account.
4. If eligible, server generates a high-entropy CSPRNG token, stores its digest/HMAC and TTL, and delivers it to the **policy-approved registered channel**.
5. User opens the link; GET must not consume the token, change the password, or grant a full session.
6. User submits the new password on the official page; server validates token, password policy, and resource bounds.
7. Server computes the new password hash with a fresh salt using the approved KDF.
8. Inside a short transaction, server **rechecks** that the token is unexpired/unused/unrevoked, consumes the token, and replaces the credential atomically.
9. Server revokes/adjusts sessions, resolves forced-reset state if appropriate, writes audit logs, and sends a safe notice.

~~~mermaid
sequenceDiagram
    actor U as User
    participant API as Reset API
    participant DB as Account/Challenge store
    participant MAIL as Registered channel
    participant KDF as Password KDF
    participant S as Session service

    U->>API: Request reset over TLS
    API->>API: Rate limit + non-enumerating response
    API->>DB: Create challenge with purpose/TTL/single-use
    API->>MAIL: Queue rate-limited notification
    API-->>U: If eligible, instructions will arrive
    U->>API: GET reset page (non-consuming)
    API-->>U: New password form
    U->>API: POST token + new password
    API->>DB: Check token validity and scope
    API->>API: Check new password policy and cost bounds
    API->>KDF: Hash new password with fresh CSPRNG salt
    KDF-->>API: Encoded password hash
    API->>DB: Transaction: recheck token + consume + replace credential
    DB-->>API: Commit / conflict / expired
    alt Commit succeeded
        API->>S: Apply revocation / credential epoch
        API-->>U: Reset successful per policy
    else Invalid or conflict
        API-->>U: Safe recovery guidance
    end
~~~

**A reset token is authorization to set a new password—not a password or a login access token.** It does not by itself authorize changing email, disabling MFA, exporting data, or calling account APIs.

## 6. Lifetime and usage of reset tokens

Recovery challenges must have a **lifetime short enough for the threat model yet practical for email delivery and user experience**. No single TTL fits every product.

An explicit validity rule:

\[
\operatorname{usable}=(t_{\mathrm{server}} < t_{\mathrm{expires}})
\land \neg\operatorname{consumed}
\land \neg\operatorname{revoked}
\land \operatorname{purposeValid}.
\]

At `serverNow == expiresAt`, the token is **already expired** when policy compares `now < expiresAt`. Clocks and expiration timestamps must be controlled by an **authoritative server**—never trust browser clocks or client-sent `expires_at` values.

Illustrative example, **not a mandatory standard lifetime**:

~~~text
issued_at  = 2026-11-29T10:00:00Z
expires_at = 2026-11-29T10:20:00Z

10:19:59Z -> potentially valid if unconsumed/unrevoked
10:20:00Z -> expired
10:20:01Z -> expired
~~~

### How should tokens be managed?

- **Strong randomness:** CSPRNG, e.g. 32 random bytes URL-safe encoded, never derived from timestamps/email/account ID.
- **Tight scope:** bound to `account_id`, `purpose=password-reset`, and corresponding policy/recovery case.
- **Single-use:** once a password-setting commit succeeds, the token cannot be reused even before TTL expires.
- **Revocation:** when issuing a new link under a single-active-token strategy, after successful reset, or upon major security events.
- **Never store raw tokens in the database:** prefer a digest/HMAC of a high-entropy random token; protect logs, URLs, analytics, emails, and backups.
- **Guessing bounds:** short OTPs need strict max attempts; even long tokens need rate limits against DoS.
- **Final check:** verify TTL and token state **at commit time**, not just on GET or before running the KDF.

For high-entropy random tokens, a digest such as `SHA256(rawToken)` can suit lookups alongside proper access controls and protections. **That does not mean direct SHA-256 is suitable for storing human-chosen passwords.** Passwords have low entropy and require a slow password KDF with unique salts.

### Handling token resends

A clean approach issues a **new token**, fresh timestamp/TTL, and **revokes the old token** if policy allows one active challenge. If multiple unused tokens may coexist, each keeps its own TTL and all remaining tokens are invalidated once a reset succeeds.

**Never extend the same old token endlessly** by adding TTL on every "resend" click. Enforce quotas per destination email, source, and global service so reset never becomes a spam vector.

## 7. Rules for the new password

Once reset authority is verified, the system must decide **whether the proposed new password is acceptable**. Policy should be understandable and focused on resisting guessing.

### Requirements to prioritize

1. **Reasonable minimum length** matching account class and the app's ability to handle long passwords/passphrases.
2. **Support for long passwords** and password managers; input byte limits exist for resource/algorithm constraints, not to force short passwords.
3. **Reject passwords in breached or overly common datasets**, using safe lookup mechanisms without carelessly leaking plaintext externally.
4. **Avoid reusing old secrets confirmed unsafe**, especially when resetting after credential exposure.
5. **Do not enforce rigid composition rules** like requiring exactly one uppercase letter, digit, and special character if they encourage predictable patterns.
6. **Consistent Unicode/encoding rules**, without implicitly trimming or mutating characters outside documented policy.
7. **Safe storage policy:** store solely a self-describing password hash with salt and cost; never plaintext or decryptable ciphertext.

### Avoid self-contradictory rules

| Policy | Potential problem | Sensible approach |
|---|---|---|
| "Force changes every 30 days" | Encourages sequential variants and raises support load | Apply only under clear requirements; prioritize risk-based resets |
| "Password must have 1 special character" | May add little real guessing resistance | Prioritize length, uniqueness, and breached lists |
| "Disable password pasting" | Hinders password managers | Allow paste/autofill on legitimate forms |
| "Max 12 characters" | Blocks long passphrases and random generated passwords | Support generous length with sensible byte caps |
| "New hash differs from old hash so password changed" | Fresh salt alone makes two hashes differ | Verify candidate plaintext against policy in a protected context |
| "72 characters of bcrypt is plenty" | Many bcrypt implementations process only **72 bytes**, not characters | Measure bytes/encoding properly and avoid silent truncation |
| "Reject all Unicode for simplicity" | Restricts user password choices | Handle UTF-8/normalization deliberately and consistently with verification |

### How to check for password reuse

You cannot compare old and new hash strings to infer distinct plaintexts because **different salts produce different hashes**. If rejecting the exact current password is required:

~~~text
if passwordVerifier.verify(currentStoredHash, candidateNewPassword):
    reject("Please choose a password different from your current password")
else:
    createNewPasswordHash(candidateNewPassword, freshSalt, currentPolicy)
~~~

This verification costs one extra KDF run and must stay within resource limits. When forbidding reuse across multiple prior passwords, evaluate a bounded history of **individually salted password hashes** per policy; never store plaintext history or fast unsalted hashes. For accounts with exposed passwords, preventing reuse of the compromised secret matters far more than merely re-salting **that same secret**.

## 8. Password reset must not weaken MFA

MFA-enabled accounts require proportionate recovery policy. If login demands password + MFA while an email reset link **automatically wipes all MFA factors**, recovery becomes an easy bypass.

Separate permissions clearly:

| Permission | Conditions required to grant | What must not be allowed |
|---|---|---|
| Set new password | Token/reset flow verified for right account/purpose and policy | Auto-disabling MFA or issuing a full session without required factors |
| Re-enroll MFA | Dedicated MFA recovery with adequate proof, potentially step-up | Relying solely on birth date or caller ID |
| Change recovery email | Reauthentication or high-assurance lost-channel recovery | Proving old account ownership via an OTP sent to the **newly entered email** |
| Issue full session | All required factors and account state valid | Using a reset token as an access token or MFA bypass |
| Revoke sessions | Verified and audited system authority | Allowing arbitrary clients to revoke/lock other accounts |

### When users lose both email and MFA

Never promise support can "immediately recover" based on public personal information. Safe options include pre-issued recovery codes, backup passkeys/devices, or enhanced verification with independent approval for high-privilege accounts.

When all evidence is lost, sometimes **ownership cannot be proved reliably enough to restore access**. Policies should explain escalation/support procedures and recovery limits rather than creating a secret override that reduces MFA to login-screen decoration.

## 9. Forced resets must be enforced on the server across all login paths

A reset-required flag in the database does not protect an account if an API still mints access tokens or keeps accepting old sessions.

### Policy model for reset state

~~~text
PasswordAction = {
  NONE,
  CHANGE_RECOMMENDED,
  RESET_REQUIRED,
  ACCOUNT_RECOVERY_REVIEW
}
~~~

- `CHANGE_RECOMMENDED`: displays guidance and a change path without necessarily blocking access, depending on risk.
- `RESET_REQUIRED`: authentication paths must enforce defined restrictions before issuing full sessions or continuing access.
- `ACCOUNT_RECOVERY_REVIEW`: high-risk events requiring deeper review rather than automatically emailing a reset link sufficient to reopen the account.

### Mandatory enforcement points

1. **Web/mobile/legacy API logins:** uniformly honor reset state and MFA, with no legacy endpoint minting tokens from passwords alone.
2. **Refresh tokens/session renewals:** do not extend old grants once policy mandates revocation.
3. **Business APIs:** if policy invalidates old sessions, check security epoch, session status, or equivalent revocation controls.
4. **Recovery endpoints:** prevent expired/used tokens from clearing reset state.
5. **Password change/reset:** transition state to resolved only after commit succeeds and policy conditions are fulfilled.
6. **Admin overrides:** require RBAC authorization, rationale, approvals where warranted, and auditing—never arbitrary clearing of reset flags.

Never trust `mustReset=false` sent by a client. **Authorization decisions execute on the server** using authoritative current records and security versions.

## 10. Password hashing on reset: fresh salt and current work factor

**A proper reset always computes a fresh password hash from the new user-supplied password**, unless a specialized passwordless flow is intentionally used.

~~~text
Before reset:
  stored = Argon2id(oldPassword, oldSalt, oldParameters)

After valid reset:
  newSalt = CSPRNG(...)
  stored = Argon2id(newPassword, newSalt, approvedCurrentParameters)
~~~

These lines illustrate logic only. In practice, invoke a high-level `hash` API that auto-generates a fresh salt and outputs a self-describing hash string rather than manually concatenating digests/salts or writing direct SHA-256.

| Algorithm | Requirement on reset | Pitfalls to avoid |
|---|---|---|
| **Argon2id** | Fresh salt, benchmarked m/t/p, bounded RAM/CPU | Letting clients supply parameters or accepting unbounded huge costs |
| **bcrypt** | Fresh 128-bit library-generated salt, current policy cost | Ignoring the **72-byte** input cap in many implementations |
| **scrypt** | Fresh random salt, approved N/r/p and output length | Memory exhaustion under parallel resets |
| **PBKDF2-HMAC** | Fresh random salt, versioned PRF/iterations/dkLen | Low legacy iteration counts or direct SHA-256 |
| **Direct MD5/SHA-1/SHA-256** | **Never use for new password hashes** | Assuming MFA or strong reset tokens make offline cracking irrelevant |

**Raising cost and changing salt do not protect an already-exposed old password.** If an attacker knows `oldPassword`, resetting must require a **new plaintext secret**, not just rehashing the old one. Stolen older hash dumps also remain exposed even after the live database updates.

### Parameters and load resilience

Mass forced resets can generate bursts of expensive KDF calls simultaneously. With memory-hard Argon2id, bound concurrent executions, cap queues, and benchmark on target hardware. **Never lower work factors just because load spikes**; doing so leaves newly reset accounts with weak hashes.

## 11. Atomic transactions and race-condition defense

A reset token may be submitted simultaneously from two browser tabs, or a user might change their password on device A while a reset request on device B is mid-hash. Checking state with `SELECT` followed by an unconditional write risks:

- **Replay:** reusing one token to set multiple passwords.
- **Overwrite:** a stale reset overwriting a newer password set through another secure flow.
- **False confirmation:** telling the user "reset succeeded" when the credential failed to commit.
- **Session desync:** password updated while session revocation or forced-reset resolution did not apply.

### Coordinating via credential versions and tokens

~~~text
function completePasswordReset(rawToken, newPassword, request):
    requireTLSAndValidInput(request)
    enforceResetRateLimits(request)
    validateTokenSyntaxAndSize(rawToken)

    challenge = loadChallengeByDigest(rawToken)
    if challenge is absent or wrongPurpose(challenge):
        return genericResetFailure()
    if challenge.consumed or challenge.revoked or serverNow() >= challenge.expiresAt:
        return genericResetFailure()

    validateNewPasswordPolicy(newPassword)
    withBoundedKdfPermit():
        replacementHash = passwordHasher.hash(
            encodeByCurrentPasswordPolicy(newPassword),
            approvedCurrentPolicy
        )  # Fresh salt.

    begin short transaction
        # Recheck at commit: grant might expire while KDF ran.
        claimed = consumeChallengeIf(
            challenge.id,
            purpose = "password-reset",
            notConsumed = true,
            notRevoked = true,
            expiresAtAfter = trustedTimeAtFinalCheck()
        )
        if not claimed:
            rollback
            return genericResetFailure()

        replacePasswordHashAndIncrementCredentialVersion(
            accountId = challenge.accountId,
            expectedAccountState = allowedStateForReset(challenge),
            newHash = replacementHash
        )
        invalidateOutstandingRecoveryChallenges(challenge.accountId)
        resolvePasswordResetRequirementIfConditionsMet(challenge.accountId)
        recordRevocationEpochAndAuditEvent(challenge.accountId)
        enqueueSecurityNoticeInOutbox(challenge.accountId)
    commit

    ensureSessionPolicyIsEnforced(challenge.accountId)
    return safeResetSuccessResponse()
~~~

This is **pseudocode**, not copy-paste production API code. If any required update fails, the transaction must **roll back both token consumption and the password hash change**. When credential DBs and session stores are separated, explicitly define **when old access stops working** and maintain cross-service consistency.

**Never run Argon2id/scrypt/bcrypt/PBKDF2 inside long-locked credential row transactions.** Compute the hash first, then execute a brief conditional transaction with conflict checks. When policy requires catching credential modifications during processing, condition on `credential_version` or a **reset/security epoch bound at token issuance** so competing changes invalidate older challenges per rules.

### Conditional SQL example

~~~sql
-- Illustrates incrementing credential_version after reset authority
-- is validly claimed within the same transaction.
UPDATE account_credential
SET password_hash = :new_encoded_hash,
    credential_version = credential_version + 1,
    password_changed_at = :server_time
WHERE account_id = :account_id
  AND credential_version = :expected_version;
~~~

If **0 rows** update, a conflict or state change occurred. Do not report success and never overwrite unconditionally. For takeover resets, special policies may permit replacing credentials after re-verifying identity, but **that choice must be explicit and enforced**, never left to an accidental race winner.

## 12. Session and token management after reset

A password reset is a security event, yet **updating `password_hash` does not automatically invalidate existing session cookies or refresh tokens**.

| Target | Policy decision required |
|---|---|
| User's active session | Retain after appropriate reauth, restrict scope, or require fresh login? |
| Sessions on other devices | Revoke per incident/risk tier; support "sign out all devices"? |
| Refresh tokens and remember-me | Rotate/revoke when `credential_version`/`security_epoch` advances? |
| Self-contained access tokens | Do downstream APIs verify revocation/epoch or rely solely on short expiry? |
| Partial MFA/recovery sessions | Invalidate upon password/MFA changes? |
| High-privilege accounts | Require step-up and revoke all high-risk sessions? |

If using `session_security_epoch`:

~~~text
account.session_security_epoch = 12
session.issue_epoch            = 11

API policy:
  if issue_epoch < account.session_security_epoch
  -> reject session / require reauthentication
~~~

This is an illustrative model. It works only if token validation points **actually read or receive synchronized** epochs/revocations. A JWT remains accepted until expiration unless fresh state is checked.

### Reset does not inherently remove MFA

Authority to set a new password should only set a new password. If MFA was previously required, **retain MFA enforcement or route through separate MFA recovery**. Never issue a full session solely because a reset token succeeded.

## 13. Anti-enumeration, anti-spam, and reset abuse defense

"Forgot password" endpoints typically let unauthenticated callers submit account identifiers. If responses diverge noticeably:

~~~text
Email exists         -> "Reset link sent"
Email does not exist -> "Account does not exist"
~~~

adversaries can enumerate user lists. A more neutral response:

> If this address belongs to an eligible account, we will send password reset instructions.

A neutral message does not mean emailing every arbitrary address or running a password KDF solely to equalize timing. Combine:

1. **Multi-dimensional rate limits** by target account/identifier, trusted source, flow, device where appropriate, and global quotas.
2. **Resend cooldowns/deduplication** so adversaries cannot flood a victim's inbox.
3. **Attempt caps on tokens/OTPs**, especially short codes.
4. **Timing and response parity** between existing and missing accounts without inviting DoS via unbounded dummy KDFs.
5. **Side-effect-free GET links**: email scanners often prefetch URLs before users click.
6. **Prevent tampering with account IDs in URLs to target victims**: backend binds tokens strictly to account/purpose.
7. **Audit abuse** without logging plaintext passwords, raw tokens, or unnecessary PII.
8. **Never auto-force resets from stranger spam**: forced resets require reliable risk/policy evidence.

Users behind NAT or campuses share IPs; bots rotate across many IPs. Never rely solely on IPs or permanently lock accounts over unauthenticated bogus requests.

## 14. Implementable policy rule templates

Instead of writing "reset when the system thinks it's needed", express each rule by **input conditions, evidence, decision, user permissions, and resolution criteria**.

### Rule RP-01 — Newly chosen password appears in breached set

~~~text
WHEN:
  newPassword matches approved breached/common-password screening
THEN:
  reject chosen password before storing a credential
  show actionable, neutral guidance
DO NOT:
  assert that this account has already been compromised
~~~

### Rule RP-02 — Active password discovered at risk of exposure

~~~text
WHEN:
  current password is assessed unsafe under approved evidence policy
THEN:
  set password rotation state according to risk tier
  notify via trusted channel
  enforce new password not equal to compromised secret
  consider active sessions/MFA exposure
DO NOT:
  treat rehash of same plaintext as sufficient by itself
~~~

### Rule RP-03 — Confirmed or credible suspected takeover

~~~text
WHEN:
  credible account takeover or high-risk credential exposure is confirmed
THEN:
  protect access immediately according to incident policy
  require authorized recovery/reset before full access
  revoke or invalidate affected sessions
  review recovery email and MFA changes
  preserve audit evidence without secrets
DO NOT:
  assume a password reset alone removes stolen sessions
~~~

### Rule RP-04 — User forgot password

~~~text
WHEN:
  unauthenticated reset request is received
THEN:
  respond without account enumeration
  issue scoped, random, expiring, single-use challenge if eligible
  enforce per-target/source/global rate limits
  require proof before changing credential
DO NOT:
  reveal whether an identifier has an account
  accept a new email/phone as proof of ownership by itself
~~~

### Rule RP-05 — KDF algorithm/cost upgrade

~~~text
WHEN:
  stored hash is valid but has legacy parameters
THEN:
  verify with stored algorithm/salt/cost
  rehash with fresh salt and current policy after approved verification
  use conditional update to prevent overwriting a newer credential
DO NOT:
  force plaintext password change solely due to a cost update,
  unless a separate risk or regulation requires it
~~~

These rules require **versions, owners, effective dates, approved exception lists, and audit trails**. When policy updates, web, mobile, legacy APIs, and support must never interpret rules inconsistently.

## 15. Example implementation of new-password validation policy

The pseudocode below illustrates only the **policy decision layer**, not standard password hashing APIs:

~~~text
function evaluateNewPassword(candidate, accountContext, resetReason):
    requireAppropriateByteAndLengthBounds(candidate)

    if matchesApprovedBreachedPasswordDataset(candidate):
        return Reject("Choose a different, unique, hard-to-guess password")

    if violatesDocumentedPasswordLengthPolicy(candidate):
        return Reject("Password does not meet length requirements")

    if resetReason.requiresDifferentPlaintextSecret:
        # Check only when safely verifiable against current credential
        # or permitted stored history; bound KDF count.
        if passwordVerifier.verify(
            accountContext.currentHash,
            candidate
        ):
            return Reject("New password must not match current password")

    return Accept()

function saveNewPasswordAfterAuthorizedReset(account, candidate, proof):
    requireAuthorizedRecoveryProof(proof, account)
    requireAccept(evaluateNewPassword(
        candidate, account, proof.resetReason
    ))
    withBoundedKdfPermit():
        encoded = approvedPasswordHasher.hash(
            candidate,
            approvedCurrentPolicy
        ) # Library generates fresh CSPRNG salt.
    atomicConsumeProofAndCommitCredential(account, proof, encoded)
    enforceSessionAndSecurityEpochPolicy(account)
~~~

**Pre-hash checks must never leak secrets** to logs or external APIs. When using third-party breached datasets, evaluate disclosure-minimizing protocols or host locally; never send plaintext passwords to arbitrary services. Not appearing in a breached set **does not prove** a password was never exposed.

### Active hash format and parameters

Never store a bare unattributed digest:

~~~text
WRONG:
  password_hash = SHA256(newPassword)

RIGHT per model:
  password_hash = passwordHasher.hash(newPassword)
  # e.g. Argon2id PHC format self-describing algorithm,
  # version, m/t/p, salt, and digest.
~~~

At login, `passwordHasher.verify(storedHash, candidate)` must use the stored record's own salt and cost; **never generate a fresh salt during verification**. Only generate a new salt when writing a replacement credential.

## 16. Practical scenarios

### Scenario A — All accounts forced onto scheduled rotation

An enterprise forces all users to change passwords every 30 days regardless of account class, incidents, or password strength.

**Analysis:** The rule increases friction and drives predictable variations. Review concrete compliance obligations; absent mandatory duties, prioritize long/unique passwords, breached checks, MFA, risk monitoring, and resets upon credible events.

### Scenario B — Admin triggers "reset" and treats it as done

An admin clicks send-email and the system clears `RESET_REQUIRED` immediately, before the user sets a new password.

**Analysis:** Sending a notice or issuing a token **does not mean** the credential changed. Reset status resolves only after the new password commits and policy conditions finish. Admin actions must be audited and rate-limited against harassment.

### Scenario C — Reset token expires right as the user submits the form

The link was valid when opening the page but expired while the user typed a new password, just before backend commit.

**Analysis:** The server must recheck TTL and unused/revoked status in the final transaction—never rely on GET-time checks or UI clocks. If expired, guide the user to request a fresh token under quotas and **leave the credential unchanged**.

### Scenario D — Concurrent password resets across two devices

Two requests submit the same token with different passwords, or a reset races with a password change inside an existing session.

**Analysis:** Consume tokens atomically, update credentials via version/CAS, and handle conflicts without blind overwrites. Never display "password changed" unless commit succeeded.

### Scenario E — Admin forces thousands of resets after DB breach

The system confirms old password hash backups may have been accessed. Mass concurrent resets overload CPU/RAM.

**Analysis:** Never switch to direct SHA-256 or cut Argon2id cost to boost throughput. Prioritize by risk, cap KDF concurrency, use bounded queues, scale within budget, and communicate accurately from evidence. If old hashes leaked, never assume rehashing the same plaintext removes data already held by attackers.

### Scenario F — Password reset automatically disables MFA

An account enforces MFA. An emailed reset link sets a new password while wiping all MFA factors, then issues a full-privilege session.

**Analysis:** Password reset and MFA recovery carry separate authorization scopes. Preserve or re-verify required factors, or route through a dedicated proportionate MFA recovery flow without granting full sessions prematurely.

### Scenario G — Password "changed" but only the hash differs

A user re-enters their exact prior password. Because the library generates a new salt, the new hash string differs, so the system marks the secret replacement complete.

**Analysis:** Different salts create different hashes, while the **plaintext may be identical**. On compromise-triggered resets, enforce non-reuse of that secret rather than comparing salted hash strings.

### Scenario H — Attacker spams reset requests for a victim's email

Every request sends a new link and email while automatically setting `RESET_REQUIRED` on the target account.

**Analysis:** That creates harassment and DoS. Public requests may only **initiate challenges** within quotas, never prove the victim suffered a breach. Enforce resend limits, idempotency, and force resets only from trustworthy signals/policies.

### Scenario I — Switching KDF from PBKDF2 to Argon2id

Infrastructure wants to force everyone to change passwords immediately to upgrade hashes, even with no plaintext leak evidence and while PBKDF2 verification remains safe during migration.

**Analysis:** Rehash upon successful verification when eligible with a fresh salt and Argon2id policy, or schedule controlled resets if migration cannot complete per requirements. **Upgrading format/cost** differs from forcing a **new plaintext choice**.

### Scenario J — User lost access to old email

A caller claims they lost email access and asks support to send a reset token to a newly supplied address, attaching a simple ID photo.

**Analysis:** A new email proves only control over the new channel. Require pre-registered recovery methods or policy-defined enhanced verification—never let support bypass MFA or swap channels using easily forged details.

## 17. Acceptance test suite for reset rules

| Test case | Expected behavior |
|---|---|
| User requests reset for existing vs. missing account | Neutral response and rate limits, resisting account enumeration |
| Third party requests reset for victim | Never changes credential or sets forced reset from request alone |
| Valid unexpired token | Usable **once** when authority and account state are valid |
| `serverNow == expiresAt` or past expiry | Token rejected, password hash unchanged |
| Reset page opened before expiry, POSTed after expiry | Rejected at commit; never trusts client clock |
| Consumed/revoked/wrong-purpose token | Safely rejected with attempt rate limits |
| Two concurrent resets with same token | At most one commit succeeds |
| Reset racing with password change or rehash | Never overwrites newer credential; proper CAS handling |
| Reset email sent, password not yet changed | `RESET_REQUIRED` not automatically cleared |
| New password equals exposed password | Rejected when policy mandates a new secret |
| New password in breached/common set | Blocked per policy without reckless plaintext leakage |
| Long valid Unicode new password | Handled consistently per encoding/byte bounds |
| bcrypt receives password > 72 bytes | No silent truncation or false acceptance |
| Password reset with mandatory MFA | Does not auto-disable MFA or grant full session |
| High-privilege or ATO-investigated account | Proportionate verification/recovery, no skipped review |
| New hash after reset | Approved KDF, fresh salt, current cost, verifies new password cleanly |
| Legacy account with weak hash | Reset creates compliant new credential, never writes legacy hash |
| Successful reset with active old refresh tokens | Revocation/epoch enforced across all token consumers |
| KDF pool under mass-reset surge | Resource bounds and finite queues hold without lowering work factor |
| Spammed email resends | Cooldown/quota/deduplication blocks unlimited sends |
| Email scanner prefetches GET link | Does not consume token or change credential |
| Email provider merely reports accepted | Not treated as delivered/actioned/password changed |
| DB failure after claiming token | Transaction rolls back, no reset success reported |
| Client tries sending custom TTL/algorithm/cost | Cannot override server policy |
| KMS/pepper failure (if used) | Fails closed, never drops pepper or falls back weakly |
| Logs/analytics/support tickets | Zero plaintext passwords, OTPs, raw tokens, peppers, or unneeded sensitive hashes |
| Policy version changes mid-reset | Rules are versioned; final decision avoids unintended privilege shifts |
| Legitimate user blocked by lost channel | Proportionate recovery/escalation exists without arbitrary bypasses |

Testing goes beyond confirming an email sent or two hashes differ. Prove **the right person received authority**, **the right new password stored cleanly**, **tokens cannot replay**, **old sessions were handled**, and **every login path enforces reset state**. Use simulated clocks for TTL boundaries and database concurrency tests—not single-shot dev API calls.

## 18. Design mistakes to avoid

| Mistake | Why dangerous | Remediation |
|---|---|---|
| Forced periodic rotation for everyone regardless of risk | Adds burden, drives predictable variations | Prioritize changes upon incident evidence or clear mandates |
| Security questions with guessable facts for recovery | Vulnerable to social engineering/data leaks | Pre-issued recovery codes/passkeys or enhanced policy verification |
| Emailing temporary plaintext passwords | Exposes credentials in mailboxes, forwards, and logs | Narrow-scope, expiring, single-use token letting user choose password |
| Clearing forced-reset flag upon sending reset email | Account still allows old password | Resolve only after commit per policy |
| Reusable or infinitely extended tokens | Replay and widened takeover window | Fresh tokens, TTL, atomic consumption, revocation |
| Concurrent resets without CAS | Overwrites newer credential changes | Conditional updates, versioning/transactions |
| Rehashing same password and calling an exposed secret fixed | Adversary may already know plaintext | Mandate a **different**, unique, safe password |
| Hashing new passwords with direct MD5/SHA-1/SHA-256 | Rapid offline cracking | Argon2id/bcrypt/scrypt/PBKDF2 with proper salts/costs |
| Email reset automatically disables MFA | Second-factor bypass vector | Separate password reset from MFA recovery |
| Redirecting only on frontend for forced resets | Old APIs/tokens remain usable | Enforce policy on backend and token validation points |
| Swapping salt during verify before valid input | Hash fails to match stored record | Verify with stored hash/salt/cost; fresh salt only on creation |
| Ignoring byte lengths/Unicode | Verification bugs or bcrypt truncation | Explicit encoding policy and practical bounds |
| Running unbounded KDFs during mass resets | Exhausts CPU/RAM | Admission control, KDF semaphore, bounded queues |
| Leaking account existence in responses | Account enumeration | Neutral wording plus timing/rate-limit controls |

## 19. Reset policy implementation checklist

- [ ] Clearly distinguish password change, reset, forced reset, rehash, and MFA/email recovery.
- [ ] Trigger forced resets from substantiated events/policies, never automatically from anonymous requests.
- [ ] Avoid arbitrary periodic rotation without a commensurate mandate or risk rationale.
- [ ] Maintain versioned, owned, audited rules defining evidence thresholds and per-state behavior.
- [ ] Keep reset flows non-enumerating; rate limit by source, target, and global service.
- [ ] Generate recovery tokens via CSPRNG with account/purpose binding, TTL, single-use, and digest/HMAC storage.
- [ ] Keep GET links non-consuming; re-verify authority and TTL in the final commit transaction on POST.
- [ ] Enforce resend quotas/cooldowns; document active-token policy and old-token revocation.
- [ ] Guide users to long, unique passwords absent from breached sets; support password managers.
- [ ] When resetting for password exposure, mandate a **new secret** rather than rehashing the old plaintext.
- [ ] Compute new hashes with approved Argon2id/bcrypt/scrypt/PBKDF2, **fresh CSPRNG salt**, and benchmarked work factor.
- [ ] Never store plaintext, never use decryptable encryption for passwords, and never log raw tokens/peppers/OTPs.
- [ ] Use version/CAS and atomic transactions when consuming tokens and updating credentials.
- [ ] Define handling for sessions, refresh tokens, credential/security epochs, and downstream revocation.
- [ ] Ensure password reset never grants email changes, MFA removal, or full-auth bypasses.
- [ ] Restrict support to least privilege, with rigorous verification when all factors are lost and audits on high-risk overrides.
- [ ] Bound KDF CPU/RAM and never lower costs during mass-reset surges.
- [ ] Match user notices to real commit state, never claiming "changed" solely because an email queued.
- [ ] Test token expiry/replay, concurrency, legacy KDFs, Unicode, provider/KMS errors, and anti-enumeration.
- [ ] Maintain procedures for unrecoverable accounts, legitimate user support, and false-positive reviews.

**Conclusion:** **Password reset policy** must answer **when a secret must change, who is authorized, how far a token reaches, whether the new password passes policy, and how old access is handled**. Avoid arbitrary periodic rotation solely as a "security checkbox", and never let an unguarded email link bypass MFA. Upon valid resets, servers must compute a **fresh password hash using a dedicated KDF with random salt and approved cost**, consume tokens atomically, reconcile sessions, and log audits. **A strong reset policy pairs risk evidence with genuine protective actions**, while keeping recovery safe and usable for legitimate users.