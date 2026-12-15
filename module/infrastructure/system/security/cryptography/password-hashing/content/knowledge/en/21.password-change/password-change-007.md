# Preventing Rapid-Fire Password Changes

A user just changed their password after suspecting account compromise. Seconds later, a burst of additional password-change requests arrives from unfamiliar login sessions. What should the system do? **Blocking all changes for 24 hours** sounds safe, yet it can lock the rightful owner out of recovering their account. Conversely, with no limits at all, an attacker holding a hijacked session can repeatedly swap credentials, causing disruption or exhausting the server's password-hashing resources.

**Preventing rapid-fire password changes** means designing limits, verification, and coordination for repeated password-change operations within a short period. The goal is not to stop users from proactively changing their passwords, but to **prevent abuse, ensure only sufficiently authenticated actors can alter credentials, prevent overwrites across competing requests, and preserve an emergency recovery path**.

This lesson belongs to the **Password Change** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module covers storing and verifying passwords against offline guessing, distinguishing password hashing from general-purpose encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, and practicing salts, work factor tuning, hash upgrades, and login-flow defense. This lesson focuses on **securing the password-change flow**, from rate limiting and reauthentication to safe DB writes, session handling, and monitoring.

## 1. "Rapid-Fire Changes" Can Be Legitimate or an Attack

Operations cannot be classified solely by how many changes occurred in a short window:

| Situation | Possible Cause | Risk to Consider |
| --- | --- | --- |
| User changes password and notices a typo | Legitimate action | Overly rigid cooldown causes unnecessary lockout |
| User's password just leaked, needs immediate second change | Legitimate incident response | Blocking emergency change traps the user |
| Attacker stole a session | Unauthorized operation from active session | Changing credential to seize control or obstruct owner |
| Two devices submit change requests concurrently | Race condition, retries, or duplicate submissions | Nondeterministic final outcome, newer password overwritten |
| Bot hammers the password-change endpoint | Resource abuse | CPU/RAM exhaustion from Argon2id, bcrypt, scrypt, PBKDF2 |
| Reset flow sends repeated emails/tokens | Recovery path abuse | Spam, recovery-channel takeover, inconsistent token state |
| User's password manager syncs slowly | Legitimate action with retries | Unclear errors can provoke further duplicate requests |

Therefore, the system must distinguish **request attempts** (*attempt*), **committed actual changes**, the **acting session/subject**, and the **authentication level**. Simply storing a `last_password_changed_at` timestamp and rejecting every new request is insufficient.

## 2. Password Change and Password Reset Are Two Separate Flows

**Change password** is normally initiated by a signed-in user; many systems require the current password and reauthentication or MFA. **Reset password** uses an independent recovery workflow when the user forgot their password or cannot sign in; it requires strong recovery proof, typically an expiring single-use token.

| Criterion | Password Change While Signed In | Password Reset via Recovery |
| --- | --- | --- |
| Starting point | Authenticated session | Account/identity recovery proof |
| Authority check | Old password/re-authentication/MFA or policy equivalent | Valid recovery token and risk-based extra verification |
| Primary risks | Stolen session, CSRF, concurrent changes | Email compromise, token guessing/theft, notification abuse |
| Frequency limits | Per user, session/source, and system-wide | Per token-issuance request, token redemption, account/source/global |
| Emergency changes | May require step-up, avoid permanent hard locks | Maintain a safe recovery path independent of old password |

**Never use a change-flow cooldown to completely disable legitimate reset flows.** Once compromise risk is identified, users need a separately protected recovery path. Conversely, reset must not become a bypass around limits and reauthentication.

## 3. Defense Layers Against Rapid-Fire Changes

No single control handles every attack vector:

| Defense Layer | Question It Answers |
| --- | --- |
| **Reauthentication / step-up** | Does the session holder have sufficient authority to change the password? |
| **Policy & risk-based MFA** | Is extra proof needed for a new device/IP or anomalous behavior? |
| **Rate limiting before KDF** | Does it stop bots from forcing unbounded server verify/hash work? |
| **Per-account and per-source limits** | Does it catch concentrated or distributed rapid changes? |
| **Soft cooldowns and alerts** | Does it slow abnormal frequency without locking out the victim? |
| **Transactions / CAS on credential version** | Can two requests overwrite each other? |
| **Revoking required sessions and tokens** | After a change, can old sessions still be abused? |
| **Auditing and user notifications** | Will the account owner learn about unintended changes? |
| **Independent reset/recovery flow** | Can the real user regain control if credentials are compromised? |

Key point: **rate limiting controls operation count; reauthentication controls authority; session controls bound impact; CAS protects consistency**. Never rely on one counter to replace all of them.

## 4. Safe Password-Change Workflow

A clear workflow can proceed in this order:

```mermaid
flowchart TD
    A[User requests password change] --> B[HTTPS, CSRF if needed, validate session]
    B --> C[Rate limit source/account/session and KDF budget]
    C --> D{Admitted?}
    D -->|No| E[Throttling/step-up or controlled recovery]
    D -->|Yes| F[Policy reauthentication]
    F --> G{Sufficient current proof?}
    G -->|No| H[Reject, record risk signal]
    G -->|Yes| I[Validate new password and policy]
    I --> J[Hash anew server-side with fresh salt]
    J --> K[Transaction/CAS on credential version]
    K --> L{Commit succeeded?}
    L -->|No| M[Do not overwrite; require reload/reauth]
    L -->|Yes| N[Revoke sessions/tokens as needed, notify]
    N --> O[Monitor successful change events]
```

To ensure safety:

1. **Identify the user from the server-verified session/account**, never taking an arbitrary `account_id` from the request body as the target account.
2. **Enforce source controls and rate limits before KDF work** to prevent both spam and CPU/RAM exhaustion.
3. **Require appropriate reauthentication for sensitive actions**, especially on stale sessions or takeover signals. Measures include re-entering the current password, MFA, passkey challenges, or another designed step-up.
4. **Verify the current password against the stored verifier** if policy requires it. Never compare plaintext directly to a hash or generate a new hash with a new salt to compare strings.
5. **Validate the new password** for length, breached/common lists, and consistent byte/Unicode rules. Never silently truncate, lowercase, or alter it.
6. **Generate the new verifier server-side** using Argon2id or an approved password hasher, with a fresh salt and current cost.
7. **Apply an atomic conditional update** on credential version so stale requests never overwrite newer ones.
8. **Handle sessions, refresh tokens, notifications, auditing, and success responses** per risk policy.

Steps may be arranged differently in specific systems; the invariants are **never grant credential-change authority from a weak session alone**, never log plaintext passwords, and never report success unless the DB committed.

## 5. Reauthentication Matters More Than Time-Based Locks

A session created days ago may still be valid, yet it **is not necessarily** fresh enough proof for a password change. If holding a live cookie alone lets someone replace credentials, a cookie thief can lock the rightful owner out.

A pragmatic policy evaluates:

- **Authentication recency:** does a sensitive action require re-verification if the session is too old?
- **Authentication factors:** is an MFA/passkey challenge needed on password change or elevated risk?
- **Context shifts:** new device, unusual network address, recovery method edits, or rapid repeated changes.
- **Session assurance:** which factors created the session, what privileges it carries, and whether required step-up passed?

The current password can be checked via `verify(stored_verifier, current_password)`. With MFA or passwordless methods, provide an equivalent policy step-up rather than assuming everyone has an old password. **Evidence used for step-up must never come solely from the untrusted request itself.**

Decision examples:

| Situation | Reasonable Response |
| --- | --- |
| Session recently completed MFA, first password change | Check conditions, perform change per policy |
| Stale session, rapid repeated change requests | Require reauthentication or step-up |
| Multiple requests from suspicious new session/source | Throttle, alert, require stronger verification |
| User reports password compromise | Permit an **emergency path with strong verification**, without forcing a long hard cooldown |
| Device lost, user has no trusted session | Route to a separately protected recovery workflow |

**Do not impose arbitrary periodic password-rotation policies** to "increase security." Modern authentication guidelines discourage scheduled rotation without compromise evidence. Anti-abuse throttling must remain distinct from forced periodic changes.

## 6. Designing Multi-Layer Rate Limiting for the Password-Change Endpoint

To stop bots, accidental user repeats, and distributed attackers, rate limiters can key on:

| Limit Key | Purpose | Pitfall to Avoid |
| --- | --- | --- |
| **Trusted source IP/prefix** | Curb spam from one network | Treating NAT-sharing users as one attacker |
| **Authenticated account ID** | Block concentrated changes across many IPs | Letting an attacker hard-lock a victim's account with a few requests |
| **Verified session/device** | Curb repeated requests from one session | Relying solely on spoofable cookies or fingerprints |
| **Tenant / cluster-wide** | Protect service budget during abuse spikes | Overly tight limits disrupting an entire organization |
| **Failed reauth attempts** | Throttle guessing old passwords or MFA | Mixing with counters for successful password changes |
| **Committed password changes** | Observe actual credential churn | Incrementing success counter before DB commit |
| **Reset / token / email requests** | Prevent recovery-flow spam | Leaving reset endpoints unthrottled |

Example thresholds like "3 change requests/minute/session" or "5 successful changes/day/account" **are design discussion examples only**, not universal standards. Depending on the product, legitimate users may need several changes close together, especially during account recovery.

### Count Attempts and Successful Changes Separately

```text
Attempt limiter:
    Applied BEFORE verifying the old password or hashing the new password.
    Purpose: bound CPU/RAM usage and trial count.

Successful-change signal:
    Incremented ONLY AFTER the verifier-update transaction commits.
    Purpose: spot anomalous churn, audit, and trigger step-up.

Failure/risk signal:
    Tracks failed reauth, invalid reset tokens, multiple devices.
    Purpose: assess abuse without granting credential-change authority.
```

If two requests pass admission control at the same time, **that does not guarantee both may commit**. Successful-change quotas, credential versions, and account security status must be checked/updated **atomically** at commit time.

### Fixed Window, Sliding Window, and Token Bucket

| Algorithm | Characteristics | Details to Check |
| --- | --- | --- |
| **Fixed window** | Counts within fixed intervals; easy to implement | Boundary bursts; atomic increments and TTLs |
| **Sliding window** | Counts over rolling intervals; smooths spikes | State count, TTLs, storage cost |
| **Token bucket** | Allows small bursts then refills at steady rate | Capacity, refill rate, atomic updates, and clocks |

For distributed rate limiters, never use non-atomic `GET` -> `SET` sequences. Redis scripts, managed gateways, or limiter services with clear consistency semantics prevent lost updates. Checking multiple keys via separate calls **does not automatically form an atomic multi-key transaction**, especially on Redis Cluster.

## 7. Soft Cooldowns Instead of Indefinite Hard Locks

A **cooldown** spaces out actions. It helps prevent accidental duplicate submissions, yet backfires if an adversary can trigger a cooldown against someone else's account.

| Policy | Advantage | Risk |
| --- | --- | --- |
| No cooldown, reauthentication only | Minimal friction for emergency recovery | Abusable if limiter/step-up is weak |
| Short per-session/source pacing | Curbs spam and double-submits | Needs clean retry handling and clear UI |
| Account-level soft cooldown + step-up | Curbs rapid bulk changes while allowing well-proven changes | Requires secure step-up design |
| Fixed multi-hour account lock after a few changes | Simple to code | Attackers can intentionally lock victims; blocks real incident response |
| Escalated review under high risk | Suits anomalous behavior | Increases support load and impacts UX |

**Prefer risk-based escalation over absolute bans.** You can inform the user that another change requires reauthentication, MFA, or recovery verification. When takeover signs exist, policy should allow a **strongly authenticated, audited emergency password change** even if normal thresholds were hit.

Cooldowns do not replace current-password checks, CSRF protection, or resource throttling. A client blasting 1,000 requests during a cooldown must still be rejected early.

## 8. Password Hashing Makes Password Changes Resource-Heavy

During a standard password change, the server may need to:

1. **Verify the current password**, running the password KDF with stored parameters.
2. **Check whether the new password matches the current password or history**, potentially incurring extra verifies under a history policy.
3. **Hash the new password** with current parameters and a fresh salt.
4. **Commit** the update and run post-commit tasks.

Consequently, a password-change request **can execute more KDF operations** than a normal login request. With Argon2id or scrypt, working memory can be substantial; with bcrypt and PBKDF2, CPU load may bottleneck.

Suppose one Argon2id run uses roughly **64 MiB** of working memory. If 80 requests are permitted to hash concurrently, a simple capacity estimate for one hashing phase per request is:

```text
80 × 64 MiB = 5,120 MiB ≈ 5 GiB
```

This is an **illustrative estimate**, excluding overhead and not claiming 80 requests consume exactly 5 GiB across every library. If a single request runs verify, history checks, and new hashing **sequentially**, peak memory is not necessarily the sum of all three. If a system executes multiple KDF calls in parallel, memory pressure differs. Measure peak RAM, CPU, latency, and concurrency.

Required safeguards:

- **Admission control before the KDF**, limiting change attempts per source/session/account.
- **Worker pool or semaphore** capping concurrent password hash/verify tasks, sharing capacity budgets with login, signup, and reset.
- **Bounded queues**, timeouts, and backpressure; never persist plaintext passwords in durable queues to hash later.
- **Benchmark p50/p95/p99** for both verify/hash and end-to-end APIs; monitor OOMs, CPU throttling, and queue length.
- **Never lower work factors or swap in fast SHA-256** under endpoint spam; solve load at rate limiting and infrastructure layers.

**Online rate limiting cannot stop offline guessing** if password verifiers are stolen. Regardless of change frequency, always store new passwords using a proper password hasher, unique salt, and evaluated cost.

## 9. Preventing Race Conditions: Credential Version and Compare-and-Swap

Suppose an account holds verifier `H0` and `credential_version=7`. Two change requests A and B run closely together:

```text
Time 1: A reads H0, version=7; verifies current password -> valid.
Time 2: B reads H0, version=7; verifies current password -> valid.
Time 3: A computes verifier H_A for new password A.
Time 4: B computes verifier H_B for new password B.

With unconditional UPDATE:
    A writes H_A, B overwrites with H_B -> A thinks change succeeded,
    yet new password A no longer logs in.

With credential_version UPDATE:
    A: UPDATE WHERE version=7 -> succeeds, version=8.
    B: UPDATE WHERE version=7 -> 0 rows, must handle conflict.
```

Avoid "last writer wins" updates for credentials. One solution is **optimistic concurrency control** using `credential_version` and the account ID from the authenticated session.

### Illustrative SQL

```sql
-- Minimal schema using PostgreSQL syntax.
CREATE TABLE password_credentials (
    user_id BIGINT PRIMARY KEY,
    password_verifier TEXT NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- The system already verified change authority and computed :fresh_verifier.
-- :expected_version is the version read prior to verification.
UPDATE password_credentials
SET password_verifier = :fresh_verifier,
    credential_version = credential_version + 1,
    changed_at = NOW()
WHERE user_id = :authenticated_user_id
  AND credential_version = :expected_version
RETURNING credential_version, changed_at;
```

**Report that the password changed only when UPDATE returns exactly one row and the transaction commits.** If 0 rows match, a concurrent change, moved record, or invalid state occurred; never fall back to an unconditional `UPDATE` to "force success."

In production, checking **successful-change quotas** per account may need to happen inside the **same transaction or atomic operation** as updating the credential. Checking quota in one place and updating asynchronously elsewhere lets two concurrent requests slip past the cap even with CAS. Depending on policy, briefly lock a state record, verify policy, and update related fields together; **never hold DB locks throughout KDF execution** if a safer design exists.

### Handling Retries and Network Failures

After the DB commits, the connection may drop before the client receives the response. A client retrying with the old password will fail because the password already changed. Therefore:

- **Never automatically re-run the change** using a stale password without re-verifying state.
- You may use an **idempotency key bound to actor/session and time**, without storing plaintext passwords in caches or idempotency tables. A sanitized status record can answer retries per policy.
- When two requests collide, return a conflict error/safe notice prompting the user to reload, re-login, or follow proper recovery.
- Ensure notification callbacks and audit events never claim success before transaction commit is confirmed.

```mermaid
flowchart TD
    A[Read verifier H0, version 7] --> B[Verify old password + step-up]
    B --> C[Hash new password to H1]
    C --> D[UPDATE WHERE credential_version=7]
    D --> E{Row updated and committed?}
    E -->|No| F[Do not overwrite; conflict, re-check]
    E -->|Yes| G[Version 8; write audit/outbox]
    G --> H[Revoke sessions/tokens per policy]
    H --> I[Report success]
```

## 10. Python Example: Orchestrating Safe Password Changes

This example uses `argon2-cffi` and hypothetical repository/auth components to illustrate how sensitive decisions are ordered. It is **not a drop-in complete endpoint**: interfaces must be backed by real transactions, distributed rate limiters, reauthentication policies, and session management.

```python
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


class ChangeOutcome(str, Enum):
    CHANGED = "changed"
    AUTH_REQUIRED = "auth_required"
    DENIED = "denied"
    CONFLICT = "conflict"
    TEMPORARILY_UNAVAILABLE = "temporarily_unavailable"


@dataclass(frozen=True)
class ChangeResult:
    outcome: ChangeOutcome


# LAB configuration: benchmark on production-like infrastructure.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, e.g., 64 MiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def change_password(
    session,
    old_password: str,
    new_password: str,
    *,
    limiter,
    auth,
    repo,
    password_policy,
    session_manager,
    audit,
) -> ChangeResult:
    # user_id must come from server-side session, never client body.
    user_id = auth.authenticated_subject(session)
    if user_id is None:
        return ChangeResult(ChangeOutcome.AUTH_REQUIRED)

    # Admission control before any KDF work. Source/session/account keys
    # and KDF concurrency bounds are managed server-side.
    if not limiter.allow_password_change_attempt(session, user_id):
        return ChangeResult(ChangeOutcome.DENIED)

    if not auth.has_required_recent_reauthentication(session, user_id):
        return ChangeResult(ChangeOutcome.AUTH_REQUIRED)

    # Validate non-hashing policy checks first to reduce load.
    password_policy.validate_candidate(new_password)
    credential = repo.read_password_credential(user_id)
    if credential is None:
        return ChangeResult(ChangeOutcome.DENIED)

    # In production, repo/parser must validate algorithm/params and
    # resource bounds before calling verify.
    if not repo.is_supported_verifier(credential.password_verifier):
        return ChangeResult(ChangeOutcome.DENIED)

    # Step 1: CURRENT password must verify.
    try:
        hasher.verify(credential.password_verifier, old_password)
    except VerifyMismatchError:
        return ChangeResult(ChangeOutcome.DENIED)
    except (InvalidHashError, VerificationError):
        # Corrupted verifier or verification failure: fail closed; emit sanitized
        # error code in application logs, do not treat as wrong password.
        return ChangeResult(ChangeOutcome.TEMPORARILY_UNAVAILABLE)

    # Step 2: NEW password must not match current password.
    # VerifyMismatchError here is the desired outcome (they differ).
    try:
        hasher.verify(credential.password_verifier, new_password)
    except VerifyMismatchError:
        pass
    except (InvalidHashError, VerificationError):
        return ChangeResult(ChangeOutcome.TEMPORARILY_UNAVAILABLE)
    else:
        return ChangeResult(ChangeOutcome.DENIED)

    # Successful-change quota checks, risk signals, and override/emergency
    # policies must be validated by repo at commit time.
    fresh_verifier = hasher.hash(new_password)  # Fresh salt from CSPRNG.
    changed = repo.compare_and_swap_change_with_policy(
        user_id=user_id,
        expected_version=credential.credential_version,
        new_verifier=fresh_verifier,
        actor_session_id=session.id,
    )
    if not changed:
        return ChangeResult(ChangeOutcome.CONFLICT)

    # Session revocation and outbox/audit must be triggered durably on commit;
    # see sections on transactions and outbox.
    session_manager.revoke_other_sessions(user_id, current=session.id)
    audit.record_password_change_event(user_id)
    return ChangeResult(ChangeOutcome.CHANGED)
```

**Technical notes on the example:**

- `argon2-cffi` raises `VerifyMismatchError` (a subclass of `VerificationError`) on mismatch: when verifying the **current password**, mismatch must reject; when verifying the **new password**, mismatch confirms the two passwords differ. Therefore catch `VerifyMismatchError` **before** `VerificationError` rather than sharing one handler for both purposes.
- When ensuring the new password **does not match the old one**, calling `verify(old_verifier, new_password)` costs an extra KDF and must be resource-bounded. Exceptions other than mismatch require separate classification/monitoring in real code rather than falling into success.
- If the system holds legacy bcrypt, scrypt, or PBKDF2 records, dispatch verification by stored algorithm identifier and parameters; never blindly feed legacy verifiers into Argon2id.
- Breached-password lookups, long-password rules, Unicode/byte encoding, and MFA must be enforced by dedicated components **without logging passwords**.
- `compare_and_swap_change_with_policy` must enforce inside the DB that the **credential version still matches and commit rules allow the change**; a naive repo `UPDATE` ignoring state can bypass quotas or account protections.
- In production, calling session manager/audit after the DB call is not atomic by itself. Use an outbox or safe retry mechanism as described next.

## 11. Post-Change: Sessions, Tokens, and Notifications

If the password changes while unauthorized sessions remain valid, an attacker with a stolen session retains access. A password-change policy must specify:

1. **Which sessions are revoked?** Many products revoke other sessions and require re-login; under high risk, revoke even the current session after completion.
2. **Refresh tokens, remember-me tokens, and long-lived tokens:** are they invalidated or blocked via an incremented credential/session version?
3. **Multi-device apps:** does revocation state propagate promptly? Avoid clearing cookies only in the active browser while old tokens stay valid elsewhere.
4. **Change notifications:** sent to a verified contact channel without passwords/verifiers, offering a way to report unauthorized changes?
5. **Related changes:** recovery emails, MFA enrollment, passkeys, and trusted devices—do they require extra auth and independent audits?

Not every product must revoke all sessions in all cases; decisions depend on threat model, UX, and regulations. Still, **there must be a clear, tested policy and mechanism to contain compromised sessions**.

### DB Commit and Side Effects Must Be Consistent

Common mistake: the DB saved the new password, yet the token revocation service timed out or the audit event dropped. The system cannot treat "password changed" as automatically meaning "all sessions revoked."

One approach:

- **In the same transaction**, update the verifier/version, successful quota state, change timestamp, durable audit/outbox entries, and (if supported) increment `session_version`.
- **Post-commit**, a trusted worker processes the outbox to revoke sessions/tokens and send notifications; tasks must be idempotent with retries.
- Where **immediate** revocation is required, check `session_version` or `token_version` on every request so old tokens lose access even before session records are cleaned up.
- When dependencies fail, maintain monitoring, retries, and mitigations; **never report all sessions revoked without proof**.

Never place plaintext passwords or full verifiers in outboxes, queues, or emails. Store only event IDs, account IDs, credential/session versions, and minimal metadata per security policy.

## 12. Should Reusing Old Passwords Be Prohibited?

**Password history** is a distinct policy from rate limiting. Organizations may need to block reusing recent passwords, especially under specific compliance requirements. Implementation demands care:

- **Never store old passwords in plaintext.** If blocking reuse, store only needed old verifiers and bound count/retention per policy.
- **Verify a candidate sequentially against each historical hash** to check for matches; never compare strings because salts differ. With N historical hashes, this can incur N CPU/RAM-heavy KDF runs.
- **Historical hashes expand sensitive data at rest if the DB leaks.** Weigh policy value against storing extra verifiers; restrict read access, lifetime, and count.
- **Do not force arbitrary periodic password rotation** just to "increase safety"; it encourages predictable patterns and burdens users.
- **Common/breached password lists** serve a different goal: blocking guessable passwords without storing every past user password.

Logic example (pseudocode):

```text
after_reauthentication:
    if new_password == current_password:
        reject("Choose a different password")

    for previous_verifier in bounded_allowed_history:
        if password_hasher.verify(previous_verifier, new_password):
            reject("Previously used password")

    fresh = password_hasher.hash(new_password)
    atomic_change_with_history_and_version(fresh)
```

In real code, `verify` may **raise exceptions on mismatch**, requiring separation from corrupted hashes. Never run unbounded verifies over an unexpectedly long history from corrupted data; cap cost, algorithms, record count, and concurrency.

**Avoid citing "rapid-fire changes to evade password history" as a reason for long forced waits.** If policy tracks the last N passwords, enforce that bounded list and update history atomically. Cooldowns are operational rate guards, not a replacement for history tracking.

## 13. Distinguishing Password Change from Password Hash Upgrades

Sometimes a verifier is **rehashed after a valid login** to raise the work factor or migrate algorithms, even though the user **did not change their password**. That internal operation should not count toward a user's "rapid-fire password change" quota.

| Action | Did Original Password Change? | New Verifier Created? | Counts Toward Password-Change Quota? |
| --- | --- | --- | --- |
| User changes to a new password | **Yes** | Yes, fresh salt and policy | Normally yes |
| User resets and sets a new password | Yes | Yes | Per separate reset policy; tied to account signals |
| Lazy rehash after valid login | **No** | Possibly | **Should not** count as user-initiated change |
| Raising cost by editing old hash metadata | No | **Technically wrong** | Must never be done |
| Renaming algorithm in verifier via string replace | No | **Technically wrong** | Must never be done |

Argon2id, bcrypt, scrypt, and PBKDF2 encode costs differently; always verify using **stored parameters** before rehashing into the new configuration from the verified password. Internal upgrades also need CAS so they never overwrite a concurrent password change.

Example when login and change overlap:

```text
Login: reads verifier H0, verifies valid, plans rehash -> H1
Change: reads verifier H0, verifies authority, changes to new password -> H2

If Change commits H2 first:
    Login rehash H1 may write ONLY if H0/version is unchanged.
    CAS fails -> MUST NOT overwrite H2 with H1.
```

**A login rehash must not alter session/password-change quota policies as if the user changed their password.** Audits should separate `password_changed` from `password_hash_upgraded`.

## 14. Notifications, Error Responses, and Observability

The password-change endpoint can accidentally leak details through overly verbose errors or unchecked logs. Separate data **exposed to the authenticated user** from **internal metadata**:

| Situation | Public Response to Consider | Internal Logging |
| --- | --- | --- |
| Attempt threshold exceeded | Retry later or complete step-up per policy | Pseudonymized source/account, limiter tier, resource status |
| Current password mismatch | Generic notice prompting re-entry | `reauth_failed` and abuse signals |
| New password fails policy | Explain rule to fix, never log password | Policy reason code, never raw string |
| Credential version conflict | Prompt reload/re-verification, never fake success | `credential_conflict`, sanitized versions |
| DB/secret service outage | Temporary unavailability notice | Dependency code, correlation ID, alerts |
| Change succeeded | Confirm change and explain session impact | Audit password change, actor, and timestamp |

**Never log** old/new passwords, password verifiers, peppers, OTPs, or reset tokens. Record only access-controlled account IDs, event codes, credential versions, auth factors, and correlation IDs as needed. Avoid putting raw usernames/emails into Redis keys or analytics when pseudonymized keys work.

If a user clicks submit repeatedly due to UI lag, disable the button per request state on the client **to improve UX**, while still enforcing server-side rate limits and CAS: clients can be bypassed or modified.

Monitor both **failed changes** and **committed changes**; rapid successive successful changes across different sessions is a stronger warning sign than rate-limited bursts. Yet never assume every rapid series is an attack: cross-check emergency recoveries, tenant traits, software updates, and retry bugs.

## 15. Scenarios to Handle

### Scenario A — User Needs an Immediate Second Change

Right after changing their password, the user realizes their password manager saved the wrong string. A rigid "no changes for 24 hours" rule blocks them from fixing it.

**Assessment:** this restriction risks self-inflicted DoS. Use reauthentication/step-up to allow legitimate changes, or maintain a safe recovery path; avoid hard locks with no exceptions.

### Scenario B — Victim's Session Is Stolen

A stale session that has not passed MFA in days attempts repeated password changes. If the API checks only an unexpired cookie, the attacker swaps credentials and locks out other sessions.

**Assessment:** sensitive actions require policy-backed reauthentication, MFA/step-up where needed, risk monitoring, and appropriate session/token revocation upon commit.

### Scenario C — Two Tabs Change Password Simultaneously

Both tabs read verifier version 10 and verify the old password. Tab A changes to password A; Tab B changes to password B.

**Assessment:** CAS `WHERE credential_version=10` allows only one tab to update. The losing tab must not overwrite; report conflict and prompt re-verification.

### Scenario D — Bot Blasts Thousands of Requests with Wrong Old Passwords

The bot does not know the current password, yet every request triggers Argon2id verification on the server.

**Assessment:** admission control before KDF, per-source/session/account rate limits, bounded worker pools, and finite queues. Never wait for hash mismatch before limiting request volume.

### Scenario E — Redis Limiter Goes Down

The distributed rate limiter fails. The application defaults to permitting unlimited password-change requests.

**Assessment:** a dangerous fail-open choice for a sensitive, KDF-heavy endpoint. Define controlled degradation: temporary denial, evaluated strict local limiter, or extra verification; monitor and recover.

### Scenario F — New Password Matches Old Password

The user submits a new string identical to the current password; the app creates a fresh salt so the new hash looks different from the old hash.

**Assessment:** never compare new and old verifier strings. Compare secrets per policy or verify the candidate against the old verifier post-reauthentication; avoid unbounded redundant KDF work.

### Scenario G — History Not Updated in the Same Transaction

Two concurrent changes cause an old verifier to drop out of the history table, letting the user reuse a forbidden password.

**Assessment:** update history and credential inside a controlled transaction, check version/quota at commit, and bound historical verifiers and verify cost.

### Scenario H — Login Hash Upgrade Overwrites New Password

The login path reads the old hash, verifies it, and starts rehashing while the user changes to a new password in another session.

**Assessment:** login rehashes must use CAS on the old verifier/version and abort if version changed. Never clear change history or session state during internal upgrades.

### Scenario I — Change Succeeds Yet Old Sessions Keep Running

The DB updates the new hash, but the session service times out and stolen tokens keep working.

**Assessment:** use version-based invalidation or safe outbox/retry mechanisms; verify tokens/sessions are genuinely revoked and alert if incomplete.

### Scenario J — Rapid Reset Emails Used to Harass User

An adversary triggers hundreds of reset emails trying to lock the password-change button via a coupled cooldown.

**Assessment:** use separate limiters for token issuance, token redemption, and change flows; curb spam/enumeration and never let email spam auto-lock legitimate change/recovery paths.

## 16. Implementation and Testing Checklist

| Question | Completion Criterion |
| --- | --- |
| Are change, reset, and hash upgrade separated? | Each has distinct policies, quotas, and audits |
| Is the target user taken from server-side session? | Never accepts self-declared account IDs as change target |
| Are HTTPS, contextual CSRF, and reauthentication enforced? | Session must be fresh/strong enough for sensitive action |
| Are attempts throttled before KDF execution? | Rate limiters and worker pools bound CPU/RAM |
| Are limits applied by source, account, session, and globally? | Does not rely on a single bypassable/DoS-prone key |
| Are distributed limiter failures handled? | Atomic counters, TTLs, and defined policy when Redis fails |
| Does cooldown block emergency recovery paths? | Step-up or strongly verified recovery remains accessible |
| Is the new password hashed with a fresh salt? | Uses current password hasher and approved cost |
| Are password mismatches separated from corrupted verifiers? | Fail closed with distinct telemetry |
| Are concurrent change races prevented? | CAS/`credential_version`; transaction checks successful quota |
| Are races between login rehash and password change prevented? | Rehash also uses CAS; never overwrites newer passwords |
| Is history checked without storing plaintext? | Bounded verifiers, controlled verify cost |
| Are sessions/tokens revoked post-commit per policy? | Session/token versions or durable outbox/retries |
| Are anomalous changes monitored and notified? | Secret-free audits, notices via verified channels |
| Are network drops post-commit handled on retry? | No blind re-change; state check and idempotency |
| Can legitimate users change again right away if needed? | No rigid lockout merely for two close changes |

### Suggested Test Cases

```text
01. Valid single change with proper reauthentication -> COMMIT one new verifier
02. Wrong current password                           -> DENY, no new hash/credential write
03. Stale session without step-up                    -> AUTH_REQUIRED
04. Burst of requests from same source in seconds    -> throttled before KDF
05. Multiple sources targeting one account             -> account/risk limiter triggers
06. User validly changes twice after incident        -> no unreasonable hard lock
07. Two requests with same credential_version        -> only one commits, other gets CONFLICT
08. Login lazy rehash racing with password change    -> does not overwrite new password
09. Malformed verifier/cost parameters               -> DENY before unbounded KDF
10. DB UPDATE affects 0 rows                         -> never reports change succeeded
11. Response lost after DB commit                    -> retry neither overwrites nor loops blindly
12. Other sessions / old tokens post-change          -> lose access per policy
13. Session revoke service fails                     -> outbox/retry or token version mitigates risk
14. Redis limiter outage                             -> defined degradation policy applies
15. New password matches old password                -> handled properly despite different salts
16. Multiple history hashes                          -> bounded verify loop and storage
17. Nonexistent account / no password                -> never creates credential from change request
18. Logs, traces, queues, emails                     -> contain no passwords/verifiers
19. Repeated reset token requests                    -> separate limiter, does not break change
20. Incomplete MFA step-up                           -> does not commit change
```

## 17. Key Takeaways

- **Preventing rapid-fire changes does not mean banning password changes.** Block bots and hijacked sessions while letting account owners perform emergency changes via strong authentication.
- **Throttle requests before KDF execution**, combining source/session/account/cluster limits and concurrency caps, because verifying old passwords, checking history, and hashing anew are all resource-intensive.
- **Reauthentication/MFA governs authority to change; quotas govern frequency.** The two complement rather than replace each other.
- **Never turn hard cooldowns into targeted lockouts.** Prefer step-up, paced throttling, and an independent recovery flow.
- **Update credentials with transactions and CAS/`credential_version`.** This stops concurrent changes or login rehashes from overwriting a freshly updated password.
- **Handle post-change sessions/tokens, audits, and notifications**, not just writing a new verifier. Design versions/outboxes so session revocation is not dropped when dependencies fail.
- **Never log plaintext passwords or lower work factors to shed load.** Use properly tuned Argon2id/bcrypt/scrypt/PBKDF2, fresh salts, log redaction, and server resource limits.

### References

- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication for sensitive functions, anti-guessing controls, and error handling.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): password resets, single-use tokens, rate limiting, and safe recovery.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle, renewal/revocation upon sensitive credential changes.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): salts, Argon2id/scrypt/bcrypt/PBKDF2, work factors, and safe rehashing.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): password policies, authentication throttling, reauthentication, and credential lifecycles.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2id parameters, memory-hard goals, and per-hash cost.
