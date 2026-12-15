# Expiration rules: when must a password expire and be changed?

## 1. Must passwords really be changed every 30, 60, or 90 days?

An application forces users to **change their password every 90 days**, regardless of any risk signals. To stay memorable, some users switch from `Welcome2025!` to `Welcome2026!`, or write new passwords on paper. The policy looks strict, yet can produce **more predictable passwords** and waste user time on account recovery without addressing primary attack paths.

**Password expiration** is a rule defining the time or condition under which an active password is **no longer accepted for normal use**. In modern systems, expiration should not be equated with **forcing periodic password rotation for everyone**.

NIST SP 800-63B guidance on *memorized secrets* emphasizes **not requiring arbitrary periodic password changes**, while **requiring a change when there is evidence of password compromise**. Organizations may still face specific regulatory or contractual mandates; those exceptions and their sources must be clearly identified instead of defaulting to "90 days equals security".

Within the **Password Policy** chapter, the **"Expiration rules"** topic of module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** sits inside the full password lifecycle: using Argon2id, bcrypt, scrypt, or PBKDF2 with unique salts and appropriate costs, resisting offline guessing, verifying at login, upgrading hashes, and protecting account recovery.

By the end of this lesson, learners should be able to:

1. Distinguish **password age**, **temporary passwords**, **evidence of compromise**, **hash upgrade dates**, **reset token lifetimes**, and **login session timeouts**.
2. Know when **not** to force scheduled password changes and when changes **must** be triggered by incidents.
3. Design forced-change workflows safely **without granting full sessions to suspected secrets**.
4. Combine expiration with MFA, rate limiting, blocklists, alerts, and session protection.
5. Implement, test, and operate policies that are explainable, measurable, and avoid locking out users unintentionally.

**Key takeaway:** a password does not "grow weaker" merely because 90 calendar days passed; risk depends on guessability, password hash protection, likelihood of exposure/reuse, and account activity. Time can serve as **one signal**, but must not automatically replace risk evaluation.

## 2. Distinguishing five types of "expiration" often confused

| Concept | What expires | Action required on expiration |
| --- | --- | --- |
| **Periodic password expiration** | Human-memorized password after a fixed number of days | Should not apply by default to all accounts solely based on elapsed time |
| **Compromise-triggered password change** | Password confirmed or credibly evidenced to be leaked/guessed | Force change through a verified channel, review active sessions and MFA |
| **Temporary credential expiration** | Temporary password/access secret issued by the system or admin with limited scope | Restrict usage, replace with a strong personal password per policy, prevent reuse |
| **Reset/recovery token expiration** | Random token issued for password reset or account recovery | Token expires/is single-use; **does not** mean the password hash expired |
| **Session or reauthentication timeout** | Session, refresh token, or freshness of authentication | Re-authenticate or step up; **do not force** creating a new password just because a cookie expired |

There is also **hash parameter aging**: a password hash created long ago using low-cost bcrypt, older PBKDF2 iterations, or a non-recommended algorithm. In this case, prefer **verifying the old hash and rehashing with the new algorithm/cost after valid login**; users do not necessarily have to pick a different password just because hash metadata aged.

**Pepper rotation** also differs from password expiration: changing a secret pepper requires its own plan for key versioning, compatible verifiers, and reset paths when needed. You cannot "swap the pepper inside an old hash" by editing metadata bytes without the input data needed to recompute it.

### Lifecycle example

```text
T0: User sets a strong passphrase.
    Server stores Argon2id hash + unique salt + m/t/p.

T0 + 9 months: System Argon2id cost is raised.
    Valid login -> verify old hash -> rehash with new salt/cost.
    User does not necessarily need to pick a new password.

T0 + 10 months: Evidence confirms the account's password leaked.
    Flag password change required, verify access authority,
    require a NEW secret, handle sessions/refresh tokens.

T0 + 10 months + 1 day: Session expires.
    User must re-authenticate; not automatically forced to change password again.
```

## 3. Why can periodic password rotation backfire?

### 3.1. Users tend to pick predictable variations

When forced to change passwords repeatedly, users often alter a single digit, append a character, or increment the month. Such variations have a **strong correlation** with the old password. If an attacker learns one version, guessing the next becomes far cheaper than finding an unrelated secret.

Forcing periodic changes can also drive insecure note-taking, cross-service reuse, and higher reset support load.

### 3.2. It fails to remediate breaches when they happen

If a password is phished today, a "change within 90 days" rule leaves a long exposure window. Systems need **incident detection, containment, and timely response**, not waiting for a calendar timer.

Conversely, an unguessable password with no signs of exposure—protected by Argon2id/scrypt/bcrypt/PBKDF2 with proper salt and cost—does not become guessable simply because it has been in use for a long time.

### 3.3. Rotation schedules do not replace other defenses

| Risk | Primary defense | Why scheduled expiration falls short |
| --- | --- | --- |
| Password hash DB breach | Purpose-built password KDF, unique salt, work factor, unguessable password | Attackers can crack the stolen dump immediately; later scheduled changes do not retroactively protect it |
| Credential stuffing | Unique password per service, MFA, rate limits, anomaly detection | Attackers can sign in long before the scheduled change date |
| Password phishing | Phishing-resistant MFA/passkeys, incident detection, secure sessions | Captured passwords remain valid until explicitly changed/revoked |
| Session cookie theft | Session management, reauthentication/step-up, detection and revocation | Changing a password might not invalidate already-stolen cookies |
| Exposed reset token | High-entropy token, short TTL, single-use, leak prevention in URLs/logs | Periodic rotation does not make an exposed reset link safe |
| Admin-issued temporary password | Short-lived grant, narrow scope, forced change after verification | A 90-day schedule is far too long for a temporary secret |

**Conclusion:** strong policy focuses on **creating good passwords, detecting exposure, changing at the right moment, and protecting sessions**, rather than merely increasing how often users are forced to change passwords.

## 4. Which events should trigger a password change?

Not every anomalous signal proves a password leaked. Policy must distinguish **confirmed evidence**, **credible suspicion**, and **weak anomalies**.

| Event | Confidence level | Response to consider |
| --- | --- | --- |
| User confirms entering password into a phishing site | Direct/credible evidence | Force password change, secure sessions, review MFA and recent actions |
| Password confirmed in a relevant data breach tied to the account | Depends on source quality | Block continued use of exposed secret, require secure change |
| Confirmed password-based account takeover | High | Lock/restrict access appropriately, investigate, reset password, revoke risky sessions |
| System inadvertently logged plaintext passwords | High for affected accounts | Handle data incident, restrict log access, force change for affected accounts |
| Password appears in common/breached list during **new creation** | Unsuitable password signal | Reject new password and require another value |
| Multiple failed logins from one IP | Low–medium | Rate limit, monitor, MFA step-up if needed; **insufficient** alone for forced change |
| Sign-in from a new network/device | Potentially legitimate | Risk-based step-up auth; do not assume password leaked |
| Password hash uses an older cost without secret exposure evidence | Technical verifier risk | Upgrade hash after verification; may need reset if legacy algorithm must be retired |
| User proactively requests a change | Valid intent requiring verification | Allow change after appropriate auth/reauthentication |
| Initial temporary password issued | Transitional credential | Force choosing a personal password before granting full access |

### Interpret "password in breach" evidence carefully

A **password string** appearing in a breached list is reason to **reject it as a new password**. However, one should not conclude that **this specific account has been compromised** merely because a user picked a common password. Appropriate action may be requiring a change to a non-blocklisted password alongside session/risk checks if additional signals exist.

When an incident exposes a set of accounts via database or login compromise, determine scope and confidence, respond in a controlled manner, and **avoid sending unsubstantiated mass "your password was breached" alerts**.

## 5. Building state-based policy instead of comparing dates alone

An account record can track password lifecycle state such as:

| Field | Meaning | Notes |
| --- | --- | --- |
| `password_hash` | Argon2id/bcrypt/scrypt/PBKDF2 password verifier | Salt/cost stored in hash or metadata; never plaintext |
| `password_changed_at` | Time current password was set | Server UTC; never treat as a salt |
| `must_change_password` | Whether change is required before proceeding | Server state, never accepted from client |
| `change_reason` | `compromise`, `temporary`, `policy_exception`, `user_request`… | Do not expose details aiding account enumeration |
| `credential_version` | Version for concurrency control and session revocation | Incremented on secret change; never used as salt |
| `compromise_detected_at` | Timestamp when system flagged an incident | Access-controlled, audited, privacy-protected |
| `last_strong_auth_at` | Most recent strong MFA/step-up time | Do not confuse with session refresh time |
| `password_policy_profile` | Policy applied to this account type | Regulatory/IdP exceptions may apply |

**Do not automatically add an expiration date column for every user if the product has no real requirement.** Under a non-periodic policy, `password_changed_at` remains useful for auditing, migration tracking, and risk checks, but is **not a forced-change countdown timer**.

### 5.1. State machine

```mermaid
flowchart TD
    A["Current password verified"] --> B{"Compromise / revoked indicator?"}
    B -->|Yes| C["Restrict access and run verified change/reset flow"]
    B -->|No| D{"Temporary credential or valid change mandate?"}
    D -->|Yes| E["Restricted session: only password change and required security steps"]
    D -->|No| F{"Specific max_age rule exists and reached?"}
    F -->|Yes| E
    F -->|No| G["Complete MFA and login policy"]
    E --> H["Validate new password; compute new hash/salt"]
    C --> H
    H --> I["Atomic update + credential version"]
    I --> J["Revoke sessions/grants per risk level, notify"]
    J --> G
```

This is a **conceptual** diagram. When evidence confirms credential compromise, **do not simply re-verify the exposed password and immediately grant full power to set a new secret**; require independent recovery proof or risk-appropriate step-up authentication.

### 5.2. Ordering checks matters

A sign-in flow can:

1. Check request size, rate limits, and KDF capacity.
2. Load the account record and **verify the password against the historical hash**.
3. Evaluate account/credential status, compromise indicators, and MFA requirements.
4. If a password change is required, create only a **pre-auth/restricted flow** meeting authorization requirements—**never issue a full session**.
5. Only after the change succeeds and required MFA/reauthentication finishes, issue the appropriate session.

Clients must never be able to bypass restrictions simply by sending `password_expired=false` in JSON.

## 6. When periodic rotation is mandated: transparent exception management

Some organizations face contractual obligations, legacy internal regulations, or specific audit conditions. If **maximum password age** must genuinely be enforced, document:

- **Source of obligation:** specific written policy, standard, or contract; effective date and owner.
- **Scope:** which users, account classes, apps, or IdP enforce it.
- **Threshold:** day count and UTC calculation, handling missing timestamps or legacy migrations.
- **Grace period** if permitted: access scope during grace vs. after expiration.
- **Notification mechanism:** avoid sending passwords or risky links, avoid notification fatigue/harassment.
- **Support/recovery:** handling users who lose MFA or forget passwords without permanent lockouts.
- **Effectiveness metrics:** change counts, support rate, password reuse, account takeover risk; review the exception periodically.

If the actual requirement concerns **machine-to-machine secret lifecycles (API keys, service credentials)**, do not apply that rule mechanically to human-memorized login passwords. Service keys support automated rotation under dedicated secret-management workflows.

### 6.1. Avoid "change password in 24 hours or be locked out permanently"

Approaching expiration, a service can prompt inside an authenticated session; once expired, route the user into a **restricted password-change flow** blocking sensitive data access until policy is satisfied. Forgot-password recovery must remain available, protected against account enumeration and rate-limited.

**Never create unrecoverable accounts**: if changing requires the old password and the user forgot it, provide a verified reset path. If MFA is also lost, run separate MFA recovery rather than disabling MFA automatically to "solve expiration".

### 6.2. Never replace passwords using predictable rules

Never generate new passwords like `old_password + month`, never email long-lived plaintext temporary passwords, and never derive passwords from username or birth date. Users must choose an independent, sufficiently strong secret; for temporary credentials, use secure delivery and require replacement before full access.

## 7. Python practice: backend expiration policy decisions

The code below illustrates a **pure policy module**, without HTTP, password hashing, database I/O, or identity verification. Every state field is **trusted backend-recorded data**, never taken directly from a client request.

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum


class CredentialDecision(str, Enum):
    CONTINUE_AUTHENTICATION = "continue_authentication"
    REQUIRE_RESTRICTED_CHANGE = "require_restricted_change"
    REQUIRE_SECURE_RECOVERY = "require_secure_recovery"
    REVIEW_RISK = "review_risk"


@dataclass(frozen=True)
class PasswordCredentialState:
    password_changed_at: datetime
    is_temporary: bool
    must_change_password: bool
    confirmed_compromise: bool
    suspicious_activity: bool
    # None = no periodic expiration enforced. Set days only under
    # an explicitly approved exception policy.
    maximum_age_days: int | None = None


def credential_expiration_decision(
    state: PasswordCredentialState, now: datetime
) -> CredentialDecision:
    if now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    if state.password_changed_at.utcoffset() is None:
        raise ValueError("password_changed_at must be timezone-aware")

    # Evidence of compromise requires dedicated recovery/reauth.
    # Never issue a full session based on a potentially leaked password.
    if state.confirmed_compromise:
        return CredentialDecision.REQUIRE_SECURE_RECOVERY

    if state.suspicious_activity:
        return CredentialDecision.REVIEW_RISK

    if state.is_temporary or state.must_change_password:
        return CredentialDecision.REQUIRE_RESTRICTED_CHANGE

    if state.maximum_age_days is None:
        return CredentialDecision.CONTINUE_AUTHENTICATION

    if state.maximum_age_days <= 0:
        raise ValueError("Invalid policy maximum_age_days")

    age = now - state.password_changed_at
    if age < timedelta(0):
        return CredentialDecision.REVIEW_RISK  # Inspect clock/data integrity.
    if age >= timedelta(days=state.maximum_age_days):
        return CredentialDecision.REQUIRE_RESTRICTED_CHANGE

    return CredentialDecision.CONTINUE_AUTHENTICATION
```

Example:

```python
now = datetime.now(timezone.utc)

normal = PasswordCredentialState(
    password_changed_at=now - timedelta(days=400),
    is_temporary=False,
    must_change_password=False,
    confirmed_compromise=False,
    suspicious_activity=False,
    maximum_age_days=None,
)
assert credential_expiration_decision(
    normal, now
) == CredentialDecision.CONTINUE_AUTHENTICATION

mandatory_policy = PasswordCredentialState(
    password_changed_at=now - timedelta(days=91),
    is_temporary=False,
    must_change_password=False,
    confirmed_compromise=False,
    suspicious_activity=False,
    maximum_age_days=90,
)
assert credential_expiration_decision(
    mandatory_policy, now
) == CredentialDecision.REQUIRE_RESTRICTED_CHANGE

compromised = PasswordCredentialState(
    password_changed_at=now - timedelta(days=1),
    is_temporary=False,
    must_change_password=False,
    confirmed_compromise=True,
    suspicious_activity=False,
)
assert credential_expiration_decision(
    compromised, now
) == CredentialDecision.REQUIRE_SECURE_RECOVERY
```

**Reading the example accurately:** the `normal` account has a 400-day-old password yet **is not forced to change** because no compromise indicator is present and policy sets no max age. `mandatory_policy` is restricted due to a 90-day exception mandate. `compromised` requires verified recovery even though its password is only one day old.

### 7.1. What this policy module does not do

- Does not prove the caller owns the account; password verification, MFA, and account recovery belong in separate layers.
- Does not send emails or vary responses between existing and non-existent accounts.
- Does not issue sessions or password-change authority. **Authorization** and data persistence occur separately on the server.
- Does not mutate account state; requires versioned transactions or conditional updates.
- Does not determine whether a suspicious signal qualifies as compromise evidence; flagging relies on monitoring/response processes.
- Does not upgrade KDF parameters; that belongs to password hashing and post-verify rehashing.

## 8. Forced password change workflow without creating bypass paths

An expiration policy can be exploited if an app lets a **suspected leaked password** change straight into a new password without extra proof. An attacker who knows the password could "change it before the legitimate owner" and lock them out.

### 8.1. Branching by change reason

| Reason | Before allowing a new password | After the change |
| --- | --- | --- |
| Temporary credential via trusted channel | Verify temporary credential and required onboarding/MFA conditions | Invalidate old credential, complete required enrollment |
| Max age under exception policy | Verify active password; reauthentication/MFA per risk tier | Update hash/salt, record timestamp |
| User-initiated change in session | Reauthentication/step-up for sensitive actions | Revoke risky sessions, notify |
| Evidenced password compromise | **Require additional proof or trusted recovery**, not just the leaked password | Set new secret, revoke sessions, review incident |
| Forgot password | High-entropy reset token, account/purpose-bound, TTL, single-use | New hash, enforce MFA/session controls |
| Concurrent MFA loss | Dedicated MFA recovery with proportionate independent proof | Never skip MFA solely because password change succeeded |

### 8.2. Illustrative flow

```mermaid
flowchart TD
    A["POST /login: user + candidate"] --> B["Rate limit and password KDF slot"]
    B --> C["Verify candidate with historical hash/salt/cost"]
    C --> D{"Password matches?"}
    D -->|No| E["Generic error, no session issued"]
    D -->|Yes| F["Read credential state and risk"]
    F --> G{"Confirmed compromise?"}
    G -->|Yes| H["Independent recovery/step-up channel per risk"]
    G -->|No| I{"Temporary/mandatory expiry?"}
    I -->|Yes| J["Restricted change flow"]
    I -->|No| K["Continue MFA/session policy; rehash if needed"]
    H --> L["Choose new password after sufficient verification"]
    J --> L
    L --> M["Check policy/blocklist for NEW password"]
    M --> N["New hash with random salt, current cost"]
    N --> O["Atomic update + credential_version"]
    O --> P["Revoke sessions/grants per policy and notify"]
    P --> Q["Complete MFA and issue appropriate session"]
```

The **restricted change flow** must permit only endpoints needed for changing/recovering, never acting as a full session. It must be bound to the account, transaction flow, purpose, expiration, and CSRF protection when using cookies. Never treat `must_change_password` as "MFA verified".

### 8.3. Password changes require a new hash and fresh salt

When setting a **new password**, generate a fresh Argon2id hash (or the system's chosen KDF) with an independent salt. Never hand-edit cost or salt inside an old hash, never store reversible encryption, and never send back the old password.

## 9. Writing hashes, changing passwords, and revoking sessions safely

A stolen session can remain active **even after a password changes** if sessions/refresh tokens are not handled. Therefore, expiration handling should not stop at `UPDATE password_hash`.

### 9.1. Example creating a new hash with Argon2id

```python
from argon2 import PasswordHasher

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: example; benchmark under production load
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def make_new_password_hash(new_password: str) -> str:
    # Password policy/blocklist and validation ran prior to calling.
    # Library generates a fresh CSPRNG salt on every hash() call.
    return hasher.hash(new_password)
```

This snippet illustrates **only the hashing step**; it does not prove the caller is authorized to change the password. Once computed, persist the new hash **together with** lifecycle state inside an appropriate transaction.

### 9.2. Conditional updates to prevent concurrent overwrites

Suppose request A is rehashing an old password after login while request B just finished a password reset. If A overwrites B's hash afterward, the system could accidentally **restore the old password**.

SQL logic example:

```sql
-- Pseudocode; exact syntax depends on RDBMS.
BEGIN;

UPDATE accounts
SET password_hash = :new_hash,
    password_changed_at = :now,
    must_change_password = FALSE,
    change_reason = NULL,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :expected_credential_version
  AND password_hash = :expected_old_hash
RETURNING credential_version;

-- If zero rows updated: ROLLBACK, handle conflict.
-- Clear forced-change status only after policy checks,
-- change authority, and update preconditions are validated.
-- Per policy: record session/recovery-grant revocation events
-- in the same transaction or a reliable outbox.

COMMIT;
```

Do not apply this exact SQL to every **rehash**: rehashing to raise cost may **leave `password_changed_at` untouched**, and must not clear `must_change_password` or `change_reason`. Separate the two operations:

- **Actual password change:** update `password_changed_at`, increment `credential_version`, update status, and handle sessions per policy.
- **Rehash of same password:** replace `password_hash`/KDF metadata and store `hash_updated_at` if needed; preserve `password_changed_at` and never auto-clear compromise/expiry flags. Update conditionally on hash/version to prevent races.

This is a critical distinction: "the hash was recomputed today" **does not mean** "the user chose a new password today".

### 9.3. Session revocation and notifications

After a compromise-triggered password change, consider:

1. Invalidating or revoking suspected sessions/refresh tokens via `session_version` or equivalent revocation.
2. Raising reauthentication/step-up requirements for email, MFA, and recovery changes.
3. Notifying through a registered, trustworthy channel without placing secrets in email.
4. Monitoring subsequent logins, sensitive actions, and whether an attacker added authenticators/recovery methods.
5. Providing a recovery path for legitimate users; never strip MFA automatically for convenience.

For exception-mandated rotation **without signs of intrusion**, session handling may differ. Policy should define behavior clearly—neither revoking sessions unpredictably without cause nor leaving tokens alive forever after a change.

## 10. Direct connection to Argon2id, bcrypt, scrypt, and PBKDF2

A common governance error is using "90-day expiration" to mask weak password hashing. The two concerns must stay separate.

| Algorithm/mechanism | Role | Relation to expiration |
| --- | --- | --- |
| **Argon2id** | Memory-hard password hashing; `m,t,p` params and unique salt | Raise cost via verify/rehash; do not force password changes based on hash age |
| **scrypt** | Memory-hard password KDF with `N,r,p`, salt | Preserve historical metadata on verify and upgrade safely |
| **bcrypt** | Tunable-cost hashing with embedded salt; ~72-byte input limit in many implementations | Handle compatibility during legacy migration; never treat periodic change as a "hash fix" |
| **PBKDF2-HMAC-SHA256** | Password KDF with iterations and unique salt | Increase iterations sensibly or migrate on schedule; never edit metadata without rehashing |
| **Salt** | Separates records, defeats shared precomputed tables | Generated fresh per new hash; not an expiration date |
| **Pepper** | Optional off-DB secret adding defense if kept confidential | Has its own rotation/versioning plan, distinct from password expiration |
| **Rate limiting + MFA** | Reduces online guessing/account takeover | Remains active even when a password has not "expired" |

### 10.1. Hashes can be upgraded without changing the password

Login with candidate password:

```text
stored_hash = legacy bcrypt/Argon2id/PBKDF2/scrypt hash

verify(candidate, stored_hash)  -> if valid
new_hash = Argon2id.hash(candidate)  # fresh salt and new cost
conditional_update(old_hash, new_hash)
```

A stored password hash cannot be "decrypted" to obtain the original password for rehashing; nor can `iterations` or `m/t/p` metadata simply be edited and called an upgrade. If a legacy algorithm is no longer trustworthy enough to verify, a **verified password reset** may be needed to retire the old format.

### 10.2. Password hashing is not encryption

If a system features "resend current password when expired", that signals a flawed design: password hashes **cannot be decrypted** to return old passwords. Provide a **secure reset path** using high-entropy tokens bound to account/purpose, short-lived, single-use, and protected from URL/log leaks.

## 11. User experience and expiration notices

Frustrating policies encourage weak passwords or security workarounds. UX is therefore part of secure design.

### 11.1. When should notices appear?

- **No periodic expiration:** never display "your password is old" banners purely due to elapsed days. Instead, let users proactively update passwords and manage MFA/passkeys.
- **Mandated max age:** warn early inside authenticated channels, state the date/condition and safe change path; avoid emails containing direct password-entry links on unfamiliar domains.
- **Compromise incident:** communicate proportionally to confidence, require immediate secure change; use an independent channel if email is also suspected compromised.
- **Temporary credential:** explain that this is an activation step rather than a normal login; grant only restricted access before change.

### 11.2. Avoid leaking account existence

APIs like `/password-expiration/status` or `/password-reset/request` must not expose **expiration dates, compromise flags, or account existence** to unauthenticated callers. External responses must stay generic; sensitive details belong only inside verified, authorized sessions.

Timing differences between "existing account with expired hash" and "non-existent account" also require review alongside rate limiting, sensible dummy verification, and KDF load bounds.

### 11.3. Allow long passwords and password managers

When a change is genuinely needed, do not force short memorable strings or rigid composition rules that obstruct password managers. Prioritize sufficiently long passwords/passphrases, block weak/breached values, and allow pasting and autofill. Handle Unicode and whitespace consistently; never implicitly `trim()`, strip accents, or lowercase passwords.

For new passwords, check byte limits of the chosen algorithm (especially legacy bcrypt) without silent truncation. Checks intended for **new passwords** must never block verifying an existing password to start a valid transition.

## 12. Monitoring: does the expiration policy actually reduce risk?

Measuring solely by "number of passwords changed" is inadequate. Measure **actual security outcomes and user impact**.

| Metric | Question to answer |
| --- | --- |
| Forced changes from confirmed compromise | Are active incidents handled, and how wide is the impact? |
| Password change completion rate | Can users safely regain access? |
| Support/account recovery call rate | Is policy causing lockouts or support abuse? |
| New passwords rejected by blocklist | Are users picking predictable variants or common strings? |
| Rehashes from legacy KDF configs | Are old hashes upgrading without needless forced changes? |
| Revoked sessions, suspicious login alerts | Does compromise handling block hijacked sessions? |
| Hash/verify CPU/RAM and p95/p99 | Do forced-change waves overload the KDF? |
| MFA/step-up failures during changes | Are MFA bypasses or false lockouts occurring? |
| User feedback, password reuse rates | Does the policy encourage unsafe workarounds? |

### 12.1. What should audit logs contain?

Logs may record internal `account_id`, `event_id`, UTC timestamp, action type, categorized change reason, policy decision, actor/service, before/after credential version, revoked session/grant status, and outcome.

**Never log old/new passwords, standalone salts if unnecessary, full password hashes, peppers, reset tokens, MFA OTPs, or session cookies.** Incident data and compromise flags can be sensitive; define access controls, retention, encryption, and deletion procedures.

## 13. Expiration and concurrency test suite

| ID | Case | Expected result |
| --- | --- | --- |
| EX-01 | Strong 400-day-old password, no compromise, no max age | Not forced to change by age |
| EX-02 | Approved 90-day max age, 91-day-old password | Routed to restricted change flow |
| EX-03 | Issued temporary credential | Must complete change per onboarding rules before full session |
| EX-04 | 1-day-old password confirmed breached | Requires compromise handling immediately, does not wait 90 days |
| EX-05 | Several failed logins, no exposure proof | Rate limit/risk review; no unwarranted forced change |
| EX-06 | Valid login, legacy bcrypt cost | Verify then rehash (if policy requires), leave `password_changed_at` unchanged |
| EX-07 | Compromise-driven password change | Fresh hash/salt, increment credential version, handle sessions |
| EX-08 | Hijacked session active during password change | Revoke session/refresh tokens per risk |
| EX-09 | Two concurrent password change requests | Conditional update prevents overwriting newer secret |
| EX-10 | Legacy rehash racing with password reset | Never restores old hash/password after reset |
| EX-11 | Password reset succeeds while MFA enabled | MFA is not automatically removed |
| EX-12 | User forgets password after expiration | Valid reset/recovery exists; never returns old password |
| EX-13 | Client sends `must_change_password=false` | Server ignores untrusted field |
| EX-14 | Expiration status queried for non-existent account | Existence not leaked via body, status, or obvious timing |
| EX-15 | Clock shows future `password_changed_at` | Do not trust anomalous data for full session; flag investigation |
| EX-16 | Historical password has Unicode/spaces | Verified under historical rules; no differing normalization causes lockout |
| EX-17 | Bots trigger mass verifications during forced-change wave | Rate limits and CPU/RAM quotas hold |
| EX-18 | IdP/SSO manages passwords | App respects IdP boundary, creates no local bypass |
| EX-19 | Change notice sent to suspected compromised email | Email alone is not treated as sufficient recovery proof |
| EX-20 | Max age policy retired in controlled manner | Users no longer needlessly forced; compromise flags preserved |
| EX-21 | After forced change, user tries old password | Verification fails against new password hash |
| EX-22 | Expired/used reset token | Cannot change password even with valid user ID |

### Testing the policy function

```python
def test_expiration_policy():
    now = datetime.now(timezone.utc)

    base = dict(
        password_changed_at=now - timedelta(days=365),
        is_temporary=False,
        must_change_password=False,
        confirmed_compromise=False,
        suspicious_activity=False,
    )
    assert credential_expiration_decision(
        PasswordCredentialState(**base), now
    ) == CredentialDecision.CONTINUE_AUTHENTICATION

    assert credential_expiration_decision(
        PasswordCredentialState(**base, maximum_age_days=90), now
    ) == CredentialDecision.REQUIRE_RESTRICTED_CHANGE

    compromised = dict(base)
    compromised["confirmed_compromise"] = True
    assert credential_expiration_decision(
        PasswordCredentialState(**compromised), now
    ) == CredentialDecision.REQUIRE_SECURE_RECOVERY

    future_dated = dict(base)
    future_dated["password_changed_at"] = now + timedelta(days=1)
    future_dated["maximum_age_days"] = 90
    assert credential_expiration_decision(
        PasswordCredentialState(**future_dated), now
    ) == CredentialDecision.REVIEW_RISK
```

This tests a **pure policy function** and does not prove the overall password-change system is secure. Integration tests must also cover historical KDF verification, change authorization, MFA, reset tokens, races, session revocation, IdP/KMS failures, account enumeration, and transaction rollbacks.

## 14. Case study: from "change every 90 days" to risk-based policy

A learning platform currently does:

```text
If password_changed_at > 90 days:
    reject all logins, tell user to call support.
When user calls support:
    ask name, email, date of birth, then email a temporary password.
If legacy bcrypt/PBKDF2 hash:
    only edit metadata to new parameters without recomputing.
After password change:
    all old sessions remain alive.
```

Key flaws:

1. **90 days for every account** shows no proven threat-model benefit and encourages predictable variants.
2. **Support relying on easily found personal info** as sole proof to grant password changes is vulnerable to social engineering.
3. **Editing hash metadata without rehashing** corrupts verifiers or breaks uniform security; raising cost requires a verified password or reset.
4. **Keeping old sessions alive** allows session hijackers to keep access.
5. Blocking all access without a **verified self-service change/recovery flow** locks out legitimate users.

### Improvement plan

- Stop forced scheduled changes **unless required by a specific obligation**, replacing them with strong passwords, blocklists, MFA, rate limiting, and compromise detection.
- For temporary or evidenced compromised passwords, require **timely** changes via restricted flows with risk-appropriate caller verification.
- Let users proactively change/recover via secure channels; never decrypt hashes, and never rely solely on easily looked-up personal info.
- Upgrade bcrypt/PBKDF2/scrypt/Argon2id costs via **post-verify rehashing**, without altering password age merely for a new hash.
- After compromise-triggered changes, handle sessions/refresh tokens, MFA, recovery, and auditing; protect sensitive actions with step-up auth.

### Discussion questions

1. Why does increasing forced rotation frequency not necessarily improve security?
2. When does a 1-day-old password still require forced replacement?
3. Why does a low-cost hash not automatically require forcing a scheduled password change?
4. If a new password hash is created today due to a cost increase, should `password_changed_at` be updated?
5. When an account is suspected compromised, why may re-entering the old password alone be insufficient to change it?
6. What must happen to stolen sessions and recovery grants after a forced change?
7. What are the differences among password expiration, reset token TTL, session timeout, and pepper rotation?
8. If contractual max age applies, what recovery paths prevent lockout DoS?

## 15. Implementation checklist and conclusion

- [ ] Do not enforce arbitrary periodic password changes without documented justification or binding policy.
- [ ] Enforce **compromise-triggered forced changes** and clearly classify suspicious indicators.
- [ ] Handle temporary passwords in restricted flows without immediately granting full access.
- [ ] Never conflate password age, hash cost age, session timeout, reset token TTL, and pepper rotation.
- [ ] New-password policies prioritize length, blocklists, password managers, and consistent Unicode.
- [ ] Password hashing uses Argon2id/scrypt/bcrypt/PBKDF2, unique salts, and benchmarked work factors.
- [ ] Post-verify rehashing runs **without changing the password**, resetting secret creation dates, or clearing compromise flags.
- [ ] Compromise-triggered forced changes require appropriate independent verification, not solely the potentially exposed password.
- [ ] Restricted change/recovery flows are not full sessions and never bypass MFA.
- [ ] Password changes update hashes, states, and credential versions in race-safe transactions.
- [ ] Handle sessions, refresh tokens, recovery grants, and alerts according to risk level.
- [ ] APIs never leak account existence, expiration status, or compromise state to unauthenticated callers.
- [ ] Enforce rate limiting, password KDF quotas, anti-abuse controls, and operational error observability.
- [ ] Measure false positives, account recovery, password selection behavior, and policy impact.
- [ ] Test compromise, reset, step-up, concurrent rehash, clock anomalies, and SSO scenarios.

**Points to remember:** **expiration does not mean "change passwords every 90 days".** For user passwords, prefer **avoiding arbitrary periodic rotation**; require immediate replacement upon evidence of compromise, for temporary credentials, or under specific controlled obligations. Real changes must create a new password hash with proper salt/cost while protecting change authority, sessions, and MFA. Upgrading Argon2id/bcrypt/scrypt/PBKDF2 parameters is a **rehash distinct from changing the password**, and users should not be forced to pick new passwords solely because a hash aged.

### References

- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secret policies, compromise-triggered changes, authentication, and session management (verify the applicable version).
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — authentication management, reauthentication, and abuse restriction.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salts, work factors, peppers, and hash upgrades.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reset tokens, anti-enumeration, and secure recovery.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — factor changes, recovery, and step-up.
- OWASP, [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — session lifecycle, revocation, and reauthentication.
- MITRE, [CWE-307 — Improper Restriction of Excessive Authentication Attempts](https://cwe.mitre.org/data/definitions/307.html) — risks of repeated login attempts.