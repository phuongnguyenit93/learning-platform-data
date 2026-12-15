# Migrating Without Knowing Passwords: Upgrading Password Hashes Without Storing Plaintext

An authentication system may have operated for years with **MD5, SHA-1, direct SHA-256, bcrypt, PBKDF2, or legacy scrypt configurations**. When reassessing **offline password guessing** risk, the engineering team wants to move to **Argon2id** with unique salts and benchmarked computational costs. Yet the database holds only **password verifiers** — no plaintext passwords. So can millions of accounts be converted simply by running a script against the DB?

**You cannot directly produce a standard `Argon2id(password)` verifier from a one-way hash `H_old(password)` without re-obtaining the password or finding an equivalent way to verify it.** This is an intentional property of password hashing: the original password cannot be recovered from stored data via a standard cryptographic transformation. Computing `Argon2id(H_old(password))` is a **different mechanism**, not `Argon2id(password)`, and requires its own verification flow.

Therefore, **migrating without knowing passwords** in this lesson means **a strategy to gradually transition login credentials when the organization does not possess plaintext passwords**: continuing to verify legacy verifiers safely during a controlled window, creating new hashes when users **supply valid passwords**, or executing **password resets** via protected recovery channels. At the same time, you must manage inactive accounts, hash versions, multiple replicas, rollbacks, secret keys, and the risk of previously leaked legacy data.

This topic belongs to the **Algorithm Migration** chapter of the **Security Cryptography Password Hashing** module. It connects selecting Argon2id/bcrypt/scrypt/PBKDF2, salts, work factors, hash upgrades, and securing login flows so migration never turns into a shortcut for attackers.

## 1. Why Can't You "Rehash the Whole DB" into Standard Argon2id?

Suppose at registration, a user chose password `P` and the old system stored:

\[
V_{\text{old}} = H_{\text{old}}(P, \text{salt}_{\text{old}}, \text{cost}_{\text{old}}).
\]

The new system wants to store:

\[
V_{\text{new}} = \operatorname{Argon2id}(P,\text{salt}_{\text{new}},m,t,p).
\]

However, a migration script knows only `V_old`, the old salt, and the old cost—**not `P`**. No general transformation converts `V_old` into `V_new` without re-establishing the original password. Storing the old salt or cost in plaintext **does not** make inversion valid.

### Commonly Misunderstood Operations

| Operation | Produces Standard Argon2id Verifier of the Same Password? | Notes |
| --- | --- | --- |
| Reading bcrypt/PBKDF2 hash and swapping prefix to `argon2id` | **No** | Changing labels does not change the algorithm or security properties |
| Running Argon2id directly on the old hash string | **No** | Produces a hash of the **old hash value** |
| Raising the DB cost column without recomputing KDF | **No** | Corrupts metadata and may break verification |
| Generating a fresh salt while keeping the old digest | **No** | Old salt and digest are tied together by the original computation |
| Having candidate password on login and **verifying it** | **Yes** | Generates a new verifier from the newly supplied password |
| Recovering identity validly and letting user **set a new password** | **Yes** | Needs no old password; user establishes a new secret |
| Wrapping/encrypting old hash data with a new protection layer | **No, not yet standard migration** | Can be an auxiliary layer depending on architecture, yet still depends on understanding the old verifier |

**Never attempt to crack all users' passwords to "obtain plaintext for migration."** Doing so creates extra data risk, guarantees no full coverage, and contradicts credential protection goals. Operations teams should never set new passwords and email them in plaintext as a substitute for recovery workflows.

## 2. Threat Model When Transitioning Algorithms

A migration project faces more threats than swapping a function in code:

| Risk | Scenario | Required Protection |
| --- | --- | --- |
| Offline guessing | DB/backup holding old verifiers is stolen | Minimize exposure window of weak hashes, protect backups, require new passwords when needed |
| Login lockout | New service fails to verify old hashes | Maintain legacy verification path during transition window |
| Downgrade | Client/API permitted to force server onto weak algorithm | Algorithm decided by server record and policy, never client |
| Race with password change/reset | Rehash from old password overwrites newly changed password | Conditional updates (CAS) or versioned transactions |
| KDF overload | A single login runs old verify plus new Argon2id hash | Cap concurrency, bound queues, measure p95/p99/RSS |
| Account enumeration | Legacy and new hashes have differing verify timings | Consistent public responses, timing measurements, abuse controls |
| Plaintext leak during migration | Passwords saved in queues, logs, or background events | Use password only while inside a protected request |
| Locking out inactive users | Legacy support removed before accounts upgrade | Deadlines, notifications, and secure reset paths |
| Pepper/KMS failure | Cannot verify old verifiers | Never fail-open or treat infrastructure errors as password mismatch |
| Rollback | Old code cannot read new hashes | Verify-before-write, phased rollout, compatible rollback |

**Migration does not fix past breaches.** If an adversary already obtained a copy of MD5/SHA-1/low-cost bcrypt verifiers prior to the upgrade, updating records in today's DB **does not erase the dump in their possession**. When breach evidence exists, assess **forcing password changes, revoking sessions, strengthening account defenses, and incident notifications** rather than merely reporting "100% migrated."

## 3. Three Practical Paths When Original Passwords Are Unknown

| Path | What Must the User Do? | Yields Clean New Verifier? | When to Use |
| --- | --- | --- | --- |
| **Rehash-on-login** | Log in and supply current password | **Yes**, if verified and app rehashes from that password | Most active accounts |
| **Verified password reset** | Complete recovery, pick a new password | **Yes**, from the new password | Long-inactive accounts, overly weak hashes, urgent risk, or legacy expiration |
| **Keep legacy verifier for a limited window** | Nothing immediately | **Not yet** | Preserve continuity before accounts migrate or reset |

An organization can combine all three **in phases**, while setting clear deadlines and risk limits for data still in legacy formats.

### Rehash-on-Login Does Not Mean the Server "Already Knew the Password"

When a user enters `candidate` on a new login, the app temporarily holds that value in RAM to check against the old verifier. If it matches, **at that point** the app has the input required to build a standard Argon2id verifier. Plaintext is neither read from nor stored in the DB, because the DB never held it.

### Reset Is Not Converting an Old Hash Into a New Hash

Upon verified recovery, the user chooses a **new password `P_new`**. The app stores `Argon2id(P_new)`; the old password is replaced. This is **secret replacement**, not a mathematical transform of `V_old`. Recovery must be as secure as authentication itself: CSPRNG tokens, short TTL, single-use, anti-enumeration, never unconditionally skipping MFA, and revoking old sessions per policy.

## 4. Rehash-on-Login: Typical Upgrade Flow

```mermaid
flowchart TD
    A[User submits password over TLS] --> B[Admission control, rate limit, and input checks]
    B --> C[Read credential record and policy version]
    C --> D{Algorithm/format in allowlist?}
    D -->|No| E[AUTH_UNAVAILABLE / handle record]
    D -->|Yes| F[Verify candidate with old or current verifier]
    F --> G{Password matches?}
    G -->|No| H[Generic AUTH_FAILED]
    G -->|Yes| I{Needs upgrade?}
    I -->|No| J[Proceed to MFA and session policy]
    I -->|Yes| K[Argon2id.hash candidate with fresh salt]
    K --> L[Conditional CAS update on version]
    L --> M{Write succeeded?}
    M -->|Yes| J
    M -->|No| N[Stale record: reload and handle contention]
    N --> O[Never issue session from superseded verifier]
```

Logical sequence:

1. Look up the auth record by **internal account ID** and read `scheme`, `verifier`, and `version`.
2. Validate format and **bound cost and size** before running any KDF.
3. Verify using the **exact algorithm, salt, encoding policy, and parameters of the old record**.
4. If the password **mismatches**, reject; never compute a new verifier from a wrong password.
5. If valid and needing upgrade, create a **new Argon2id verifier from the submitted password itself**, with a unique CSPRNG salt.
6. Write the new record **conditionally** on `credential_version` or the old verifier to avoid overwriting concurrent updates.
7. On update contention, **never blindly issue a session** from the stale record: refresh state and re-verify or require retry per policy.
8. Complete MFA and separate authorization checks; `password verified` **does not mean** fully logged in.

### Should Rehashing Happen Before or After MFA?

This is an **architectural decision**, not identical across every system:

- Rehashing **right after valid password verification** avoids holding passwords across an extended session waiting for MFA; the verifier update must still be tightly scoped and CAS-protected. It **must never issue a full login session**.
- If policy permits updating credentials **only after complete authentication**, design the flow carefully so plaintext passwords are never stored in cookies, databases, distributed caches, or durable queues while awaiting MFA. You can trigger upgrades during a fully authenticated interactive password step instead.

Either choice must ensure **MFA is never bypassed**, access tokens are not issued early, and passwords never enter logs or message brokers.

## 5. Mixed Formats and Versioned Policies

During transition, a database may simultaneously contain:

```text
account A -> scheme=legacy-sha256-v0, verifier=<64 hex>
account B -> scheme=bcrypt-2b,       verifier=$2b$...
account C -> scheme=pbkdf2-sha256,   verifier=<record with iterations/salt>
account D -> scheme=argon2id,        verifier=$argon2id$v=19$...
```

These lines are merely **examples of multiple formats**, not real hashes and not usable for verification.

A schema might include:

| Field | Purpose |
| --- | --- |
| `user_id` | Identifies account; never trust client-supplied account IDs during password changes |
| `scheme` or format identifier metadata | Selects right legacy/current verifier from allowlist |
| `password_hash` | Stores verifier string or legacy digest per defined format |
| `credential_version` | Version incremented on change/reset/rehash; guards against races |
| `input_policy_version` | Unicode/UTF-8/prehash rule matching the credential |
| `pepper_key_id` if used | Selects the right secret key during transition |
| `credentials_updated_at` | Auditing and lifecycle policy |

**Not every column is mandatory if the verifier is fully self-describing**, yet there must be a reliable way to trace the exact algorithm and input policy for every record. An Argon2id PHC prefix may suffice for modern formats; legacy records usually require explicit labels rather than heuristic guesses.

### Never Let Clients Choose the Algorithm on Login

Clients submit only **an identifier and candidate password** over a protected channel. They must never submit `scheme=legacy-sha256` to force the server into a weak verifier. Select algorithms **from server-side controlled records and policy allowlists**. Disallow using old algorithms to **create new verifiers** once the migration policy takes effect.

**Never alter `scheme` from bcrypt to Argon2id via an UPDATE without replacing the digest.** That merely corrupts data without changing security.

## 6. Python: Verify Legacy Then Transition to Argon2id

This example intentionally uses legacy **unsalted SHA-256** to show an upgrade path from **existing weak data**. **Never use direct SHA-256 when creating new accounts.** Real applications may need legacy bcrypt/PBKDF2/scrypt matching historical implementations; never substitute the SHA-256 code below for those verifiers.

The code uses `argon2-cffi`, Python's `hashlib`, and `hmac`. It **does not** call a database directly: a CAS callback is passed from the storage layer to test behavior under concurrent credential updates.

```python
import hashlib
import hmac
import re
from dataclasses import dataclass
from enum import Enum
from typing import Callable

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    HashingError,
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class PasswordStep(str, Enum):
    MATCH = "password_match_pending_other_factors"
    MISMATCH = "password_mismatch"
    UNAVAILABLE = "auth_unavailable"
    STALE = "credential_changed_retry"


@dataclass(frozen=True)
class CredentialRow:
    user_id: str
    scheme: str
    verifier: str
    version: int


@dataclass(frozen=True)
class StepResult:
    status: PasswordStep
    verified_version: int | None = None


new_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: illustrative config, must benchmark
    time_cost=3,
    parallelism=1,
)

# CAS checks user_id, version, and old verifier before atomically
# swapping scheme/hash and incrementing credential_version.
CasUpdate = Callable[[CredentialRow, str, str], bool]


def check_candidate(row: CredentialRow, candidate: str) -> bool:
    if row.scheme == "legacy-sha256-v0":
        # ONLY read/verify weak legacy for upgrade. Never generate
        # direct SHA-256 hashes for new accounts.
        if re.fullmatch(r"[0-9a-f]{64}", row.verifier) is None:
            raise ValueError("Invalid legacy digest encoding")
        raw = candidate.encode("utf-8")
        actual_hex = hashlib.sha256(raw).hexdigest()
        return hmac.compare_digest(actual_hex, row.verifier)

    if row.scheme == "argon2id":
        # Production must validate PHC version/cost/memory caps
        # before letting the library allocate resources.
        if not row.verifier.startswith("$argon2id$"):
            raise ValueError("Invalid Argon2id record")
        try:
            return bool(new_hasher.verify(row.verifier, candidate))
        except VerifyMismatchError:
            return False
        except (InvalidHashError, VerificationError) as exc:
            raise ValueError("Cannot verify Argon2id record") from exc

    raise ValueError("Unsupported credential scheme")


def verify_and_migrate(
    row: CredentialRow,
    candidate: str,
    cas_update: CasUpdate,
) -> StepResult:
    if not isinstance(candidate, str):
        return StepResult(PasswordStep.MISMATCH)

    try:
        is_match = check_candidate(row, candidate)
    except (UnicodeError, ValueError):
        # Record/encoding errors must be classified separately at auth layer,
        # not counted as a password KDF mismatch.
        return StepResult(PasswordStep.UNAVAILABLE)

    if not is_match:
        return StepResult(PasswordStep.MISMATCH)

    try:
        upgrade = row.scheme == "legacy-sha256-v0"
        if row.scheme == "argon2id":
            upgrade = new_hasher.check_needs_rehash(row.verifier)

        if not upgrade:
            # Session creation must still confirm version didn't
            # change during MFA/account checks.
            return StepResult(PasswordStep.MATCH, row.version)

        # New hash only after valid match; uses fresh CSPRNG salt.
        new_verifier = new_hasher.hash(candidate)
    except (
        HashingError, InvalidHashError, VerificationError,
        ValueError, MemoryError,
    ):
        return StepResult(PasswordStep.UNAVAILABLE)

    # Never hold DB locks while Argon2id computes; callback performs
    # atomic compare-and-swap at the database.
    if not cas_update(row, "argon2id", new_verifier):
        return StepResult(PasswordStep.STALE)

    # This is only the password step outcome, NOT completed login.
    return StepResult(PasswordStep.MATCH, row.version + 1)


# Synthetic fixture illustrating an existing weak SHA-256 verifier.
# This line is ONLY for testing legacy read/verify, not a path for
# creating new production password verifiers.
old_password = "Mật khẩu kiểm thử migration có dấu"
legacy = CredentialRow(
    user_id="account-fixture",
    scheme="legacy-sha256-v0",
    verifier=hashlib.sha256(old_password.encode("utf-8")).hexdigest(),
    version=7,
)

updated = {}


def fake_cas(row: CredentialRow, scheme: str, verifier: str) -> bool:
    updated["credential"] = CredentialRow(
        row.user_id, scheme, verifier, row.version + 1
    )
    return True


result = verify_and_migrate(legacy, old_password, fake_cas)
assert result.status is PasswordStep.MATCH
assert result.verified_version == 8
assert updated["credential"].scheme == "argon2id"
assert new_hasher.verify(updated["credential"].verifier, old_password)

# Wrong password must never invoke CAS callback or migrate.
updated.clear()
wrong = verify_and_migrate(legacy, "password không đúng", fake_cas)
assert wrong.status is PasswordStep.MISMATCH
assert not updated

# Simulated race: callback rejects because credential changed concurrently.
stale = verify_and_migrate(legacy, old_password, lambda *_: False)
assert stale.status is PasswordStep.STALE
```

### Understanding the Example's Limitations

- `legacy-sha256-v0` is a **weak algorithm read solely for migration**, not a modern design. When a large set of direct SHA-256 hashes is found, assess risk and limit how long it stays supported.
- `fake_cas` **is not a real transaction**. Replace it with a conditional DB UPDATE; the callback illustrates only the storage contract.
- Missing **versioned Unicode policy**, legacy byte-length caps, PHC cost bounds, peppers, rate limits, dummy verifiers, MFA, account states, or session issuance.
- A tampered Argon2id record can declare huge memory costs. Checking the prefix alone **is insufficient**; production must validate allowlists/formats/parameters before calling `verify`.
- Never keep passwords in background queues or pending MFA sessions just to rehash. Maintain strict RAM boundaries and clear credential update policies.
- If CAS fails because a concurrent reset/password change occurred, **never issue a session from the old verifier** merely because the prior check matched.

The legacy verification branch still exists in the example because old records have not vanished. "Adding the Argon2id library to the service" **does not mean all accounts have migrated**.

## 7. SQL: Compare-and-Swap Prevents Overwriting New Passwords

A severe bug can occur:

1. Request A reads the old password hash, verifies successfully, and begins computing a new Argon2id hash.
2. Request B completes a password reset with a **different** password and writes the new hash.
3. Request A overwrites B's hash with the hash derived from the **old password**.

Migration could thereby **restore login access using a superseded password**.

To prevent this, use **CAS (compare-and-swap)** on the version or verifier value read:

```sql
-- PostgreSQL pseudocode: users table already has credential_version.
-- :old_version is the verified version;
-- new_verifier was computed from the validly verified candidate.

UPDATE users
SET password_scheme = 'argon2id',
    password_hash = :new_verifier,
    credential_version = credential_version + 1,
    credentials_updated_at = CURRENT_TIMESTAMP
WHERE id = :user_id
  AND credential_version = :old_version
  AND password_scheme = :old_scheme
  AND password_hash = :old_verifier;
```

If **0 rows are updated**, **never force-overwrite**; reload state and handle per policy. Updating **1 row** proves only that the record still matched what was checked at UPDATE time, not that MFA/session checks are complete.

All **password change, reset, and migration** paths must increment `credential_version` consistently. If a password write path omits incrementing version, race detection degrades.

### Login Sessions and Credential Version Checks

Even when no rehash is needed, one request might verify an old password just as another request resets the password. Upon completing MFA and issuing a session, check current account/credential state at grant time. For example, bind the session to `credential_version` or `credentials_epoch` and confirm it did not change mid-flow.

**Never treat `PasswordStep.MATCH` as an immediate license to issue an access token.** It shows only that the candidate matched the checked record at one instant.

## 8. When Users Never Log In: You Cannot Wait Forever

Rehash-on-login reaches only users who **stay active and supply valid passwords**. In a system with many dormant accounts, legacy verifiers can remain sizable after many months.

Approaches:

| Account Group | Controlled Approach |
| --- | --- |
| Frequent activity | Migrate on next valid password verification |
| Infrequent logins | Retain legacy verify within risk limits; plan reset/upgrade |
| Inactive for years | Apply legacy expiration policy; force recovery on return |
| Legacy hash uses overly weak algorithm or data leaked | Consider **immediate forced reset** based on incident severity rather than waiting for login |
| Privileged accounts | Prioritize early migration; verify MFA and high-assurance recovery |
| SSO/passwordless accounts with no local password | **Never create fake password hashes**; migrate only if local credentials exist |
| Accounts whose old pepper is unreachable | Never fail-open; route to appropriate recovery |

Never assume inactive accounts are harmless: recovery emails may still work, old tokens may remain valid, or credentials may be reused elsewhere. Conversely, **auto-deleting every unmigrated account** can breach data retention duties or strip user rights; establish an approved roadmap and recovery path.

### Timelines Should Follow Policy, Not Fabricated Universal Thresholds

A plan can set milestones **based on organizational risk decisions**:

- Enable legacy verify and write Argon2id for all new passwords.
- Auto-migrate when users log in successfully.
- Track remaining legacy percentage among active accounts.
- Send valid notices to un-upgraded cohorts before support ends.
- After the approved cutoff, disable legacy verification and route remaining accounts through recovery.

There is no universal rule like "drop all bcrypt after 30/90 days." Balance weakness of the old algorithm, compromise evidence, user impact, security mandates, and operations.

## 9. Forced Password Reset: Migrating When Old Verification Is Impossible

For accounts with overly weak hashes, compromised credentials, or past end-of-support dates, **password reset** is usually safer than waiting for users to enter old passwords.

A secure flow includes:

1. User submits a recovery request via an official channel.
2. System returns a **generic response** revealing neither account existence nor verifier type.
3. Issue a **high-entropy CSPRNG** recovery token, short-lived, bound to user and purpose, storing the token digest instead of the plaintext token.
4. Send link to a verified channel per policy; fixed domain/route, HTTPS, never trusting client-supplied Host headers.
5. GET renders only UI, **never consumes the token** since email scanners may prefetch links.
6. POST with valid token and **new password**; check breached blocklist/Unicode/length, hash with Argon2id and fresh salt.
7. Within one transaction, verify token is unexpired/unused, update verifier and version, mark token used; only one request may succeed.
8. Revoke old sessions and reset tokens per policy, send security notice, never auto-disable MFA, and require reauthentication.

**Never email a plaintext temporary password** to "migrate quickly." If users lost access to recovery email, the workflow requires another assurance method; never strip MFA merely because someone requested a reset.

### Rehash-on-Login and Forced Reset Can Run in Parallel

During transition, users with allowlisted old verifiers can log in and auto-rehash, while expired cohorts go through recovery. Decisions must follow **server-side policy**, never allowing clients to pick a weaker route via an API parameter.

## 10. Can "Hash of a Hash" Solve the Problem?

A common proposal:

```text
Currently stored: H_old(password)
Want to change:   Argon2id(H_old(password))
```

Computationally, the system **can** hash the old digest because it has that digest. Yet the result **is not** a direct Argon2id verifier of the original password. Replacing old records with hashes of digests requires verifying candidate passwords by **computing `H_old(candidate)` first, then verifying the Argon2id layer**.

### Two Concepts That Must Be Distinguished

| Concept | Meaning |
| --- | --- |
| **Standard rehash from original password** | `Argon2id(password)`, with fresh salt; independent of legacy computation |
| **Wrapping a legacy verifier** | `Argon2id(H_old(password))` or keyed/encrypted wrapper over old record; a **new structurally distinct format and verifier** |

Wrapping legacy records can raise attack costs on **new records**, **provided** it is properly designed and the original record was never leaked. However:

- **The legacy layer logically persists.** You must retain exact knowledge of the old algorithm, salt/encoding/pepper, and legacy input calculation even years later.
- **Does not protect an old leaked dump** taken before wrapping. Adversaries with the legacy digest still crack at the old cost.
- Wrapped verifiers cannot be treated as standard PHC `Argon2id(password)`; they require distinct scheme names and exact test vectors.
- If clients were ever allowed to submit the **legacy digest instead of the password**, **pass-the-hash** risk arises: stolen digests become password-equivalent. APIs must accept passwords per contract, never verifiers/digests as credentials.
- Can introduce new **complexity, timing, RAM costs, and migration bugs**. A wrapper does not erase old algorithm input quirks like bcrypt truncation when recomputing under legacy semantics.
- If the approach only **encrypts records at rest** with a separate key, its primary value is protecting against DB-read-only attackers; if the service is compromised or the key leaks, legacy verifiers retain their original properties.

**Never build custom "double hashing" as the default migration solution.** It is a custom construction requiring cryptographic design review, compatibility testing, and a retirement plan once users enter passwords or reset. For most systems, **rehash-on-login + forced reset** is simpler and easier to audit.

### When Might a Temporary Protection Layer Be Considered?

If a system has special constraints preventing immediate user interaction alongside weak legacy verifiers, **application-level encryption, out-of-DB keyed HMAC, or a reviewed wrapping construction** may be evaluated to mitigate DB-read-only risks. Even then, never claim "all passwords have been converted to standard Argon2id."

Document threat models, key management, key rotation, recovery, historical credential-dump risk, and the **exit path out of the wrapper** once original passwords are re-entered.

## 11. Legacy bcrypt Passwords and the 72-Byte Limit

A practical migration cannot check only Argon2id and ignore **legacy bcrypt semantics**:

- Many bcrypt implementations process up to **72 input bytes**. Older versions silently truncated, while newer versions may reject long passwords.
- Length is measured in **UTF-8 bytes**, not visible characters. A Vietnamese passphrase with diacritics can exceed 72 bytes well before 72 characters.
- Prefixes/variants `$2a$`, `$2b$`, `$2y$` can differ across libraries and deployment histories.
- Systems may have used **custom prehashing** before bcrypt (such as HMAC with pepper or SHA rules). Never alter preprocessing when verifying legacy records without an explicit migration policy.

**Never truncate new passwords to 72 bytes** to "match bcrypt" before hashing with Argon2id. That preserves a weak behavior and collapses distinct password strings into one value. New systems should define input policies suited to Argon2id and support long passphrases within resource-protection caps.

When testing legacy, know the **exact input rules of the version that created the verifier**. If old libraries truncated input, temporary verification may need to preserve that behavior for those accounts; after verification, creating an Argon2id hash from the **full password the user just entered** under the new policy requires careful evaluation. If two different strings previously verified identically under bcrypt due to truncation, migrating can make one of them the new canonical password—a semantic shift that must be documented/tested, or resolved by requiring a new password when risk is unacceptable.

## 12. Unicode, Encoding, and Peppers During Algorithm Transitions

**Visually identical passwords** become different byte sequences if Unicode policies diverge.

| Factor | Common Mistake | Proper Handling |
| --- | --- | --- |
| Unicode normalization | Legacy used raw UTF-8; new service applies NFC before verify | Use per-credential **`input_policy_version`** when verifying legacy |
| Whitespace | New system auto-`trim()`s passwords | Never silently alter secrets; preserve old semantics on verify, state new policy clearly |
| NUL/byte encoding | Legacy native C API truncates or encodes differently from Python/JVM | Cross-language testing with synthetic fixtures |
| Pepper | Old verifier used `pepper-v1`, new uses `pepper-v2` | Version keys and verify per old record; never fail-open |
| bcrypt prehash | SHA/HMAC before bcrypt differs from new path | Preserve exact legacy verify; generate standard Argon2id once candidate is available |
| Length | Legacy limit differs from new policy | Never silently truncate or lock out users with valid legacy inputs |

### Pepper Rotation Differs from Algorithm Migration

If old hashes rely on a secret pepper, **missing the pepper is not equivalent to a password mismatch**. Never delete an old pepper before dependent verifiers are resolved. Plan **key versioning, access control, rollback, and reset**.

Never store the pepper inside the hash DB so migration scripts can compute locally; that defeats separating keys from data. If the secret manager errors out, **return an unverifiable state** rather than omitting the pepper and retrying a weaker path.

## 13. Planning Compatible Rollouts Across Multiple Services

A real application may run multiple concurrent versions and multiple services reading verifiers. If one version starts writing Argon2id before older versions can verify it, rollbacks or load balancing can lock users out.

**Typical safe sequence:**

1. **Inventory:** tally algorithms/versions/costs and legacy account counts without extracting passwords.
2. **Add read/verify:** deploy new code capable of **reading both legacy and Argon2id** before enabling new-format writes.
3. **Verify compatibility:** run cross-language, Unicode, and failure test vectors; even older services still in the deployment must handle formats that will appear.
4. **Flip write policy:** all new registrations, password changes, and resets write Argon2id while maintaining controlled legacy verification.
5. **Enable rehash-on-login:** with CAS/versioning, rate limits, and KDF impact monitoring.
6. **Canary:** watch login success rates, KDF errors, p95/p99, RAM, CAS conflicts, and legacy ratio.
7. **Un-upgraded account plan:** notices, deadlines, and forced resets for relevant cohorts.
8. **Remove legacy safely:** never drop old verification libraries while dependent records remain or without clear recovery paths.

```mermaid
flowchart TD
    A[Inventory verifiers and threat model] --> B[Deploy verify legacy + Argon2id]
    B --> C[Test cross-version, canary, and rollback]
    C --> D[Switch all new write flows to Argon2id]
    D --> E[Rehash-on-login + CAS]
    E --> F[Monitor % legacy and KDF errors]
    F --> G{Legacy accounts remain?}
    G -->|Yes| H[Notify / recovery / forced reset per policy]
    H --> F
    G -->|No or handled by recovery| I[Disable legacy verify after approval]
```

### Rollback Must Be Designed Before Deployment

A rollback is safe only if the rollback version **can read every verifier written** during the canary. Once a new format has been emitted, you cannot simply revert to a binary knowing only the old algorithm. You may need to:

- Keep Argon2id verification present in every release eligible for rollback.
- Separate the **verify algorithm** flag from the **write algorithm** flag.
- Enable read capability first, write capability second.
- On error, turn off **new upgrades/writes** rather than replacing new records with old verifiers that cannot be constructed anyway.

**Never downgrade Argon2id back to legacy hashes just to roll back.** During incident recovery, preserve upgraded verifiers and run an app version capable of verifying them.

## 14. Transition Cost: One Login May Run Two KDFs

When a user logs in with an old verifier and gets upgraded, the system typically computes:

1. **Legacy verify** — cost of old bcrypt/PBKDF2/scrypt/Argon2id.
2. **`Argon2id.hash(candidate)`** — cost of the new algorithm/profile.

Combined with MFA, DB lookups, risk checks, and session creation, response time increases. Hypothetical breakdown:

| Step | Illustrative Time |
| --- | ---: |
| DB lookup and input validation | 12 ms |
| Verify legacy bcrypt | 110 ms |
| Generate new Argon2id verifier | 160 ms |
| CAS update credential | 8 ms |
| MFA/session/HTTP handling | 40 ms |
| **Illustrative total** | **330 ms** |

**These numbers are purely hypothetical**, not benchmarks or standards. Measure in your real environment across verifier types and traffic mixes; never extrapolate production p99 from laptop speeds.

### Argon2id Memory and Concurrency

With an illustrative `memory_cost=65536` KiB, each Argon2id KDF takes roughly **64 MiB of algorithmic memory**. With 16 concurrent operations:

\[
16 \times 64\ \mathrm{MiB}=1024\ \mathrm{MiB}=1\ \mathrm{GiB}.
\]

This **is not total service RSS**: runtime, thread/native buffers, queues, and other components also consume memory. Measure real peak memory and cap concurrent KDFs.

A **rehash wave** can hit when many users return after long absences, after cost bumps, or when a service requires reauthentication. Protect with:

- Rate limiting against credential stuffing/brute force.
- **KDF concurrency cap** and bounded queues; monitor queue wait times.
- Admission control ahead of RAM-heavy operations.
- Aggregated metrics by KDF type and rehash count without putting passwords/verifiers in traces.
- Controlled rollout policies, **never lowering per-request cost** or falling back to direct SHA-256 at peak load.

### Is Deferring Rehash Under High Load Safe?

If the password verified and policy permits, you can consider **deferring the verifier upgrade** during one login to protect availability, keeping the old record until the next login. However, **never push plaintext passwords into durable queues to hash later**. Track migration backlog and enforce deadlines, especially for dangerously weak algorithms.

In severe incidents, security policy may **forbid login via legacy hashes altogether**, forcing recovery. Keep that decision explicit rather than silently toggling security levels under load.

## 15. What to Monitor to Prove Migration Is Actually Advancing

You cannot measure success by counting a code deploy. Metrics must reflect **actual account data**.

| Metric | Meaning and Notes |
| --- | --- |
| `credential_count_by_scheme` | Remaining Argon2id/bcrypt/PBKDF2/legacy records |
| `legacy_credential_fraction` | Ratio of old verifiers over total local-password records |
| `active_legacy_accounts` | Active accounts still not upgraded |
| `successful_rehash_count` | Successful CAS updates creating new verifiers |
| `rehash_cas_conflict_count` | Contention with concurrent changes/resets/requests |
| `rehash_failures_by_reason` | Format, cost, DB, KMS, memory, or library errors |
| `login_password_verify_ms` | p50/p95/p99 by algorithm/cost |
| `auth_429_rate`, `auth_503_rate` | Errors from rate limiting and inability to verify |
| `kdf_active_operations` and peak RSS | Memory/CPU utilization under heavy rehash |
| `forced_reset_completion_rate` | Users completing recovery past deadline |

**Never attach passwords, peppers, tokens, or full verifier strings to metrics or logs.** Aggregate by scheme/cost bucket, policy version, cluster, or time bucket under proper access controls.

### Migration Rates Can Mislead If the Wrong Denominator Is Chosen

For instance, if 95% of **this week's logins** used Argon2id, that does not prove 95% of **accounts** have upgraded. A small group of frequent users generates most logins, while many infrequent accounts still retain legacy hashes.

Report both **per-account** and **per-activity** metrics. When summing totals, separate local-password accounts from SSO/passwordless accounts, disabled accounts, test accounts, and verifiers slated for deletion under data policies.

## 16. Testing Migration: Right Passwords, Zero Lost Accounts

| Scenario | Expected Behavior |
| --- | --- |
| Valid legacy verifier, right candidate | Verifies; can generate new Argon2id hash from candidate |
| Wrong candidate | Generates no new hash; writes no new `scheme` |
| Two Argon2id hashes of same password | Outputs differ thanks to random salt |
| Corrupt/unsupported legacy format | `AUTH_UNAVAILABLE` or appropriate recovery; never fail-open |
| Argon2id PHC declaring huge memory cost | Rejected by allowlist before KDF; no OOM |
| Legacy hash using old pepper | Verifies with matching key version; KMS failure is not mismatch |
| Unicode NFC vs raw | Preserves old record's input policy; cross-language tested |
| bcrypt 72 bytes / legacy truncation | Matches behavior of the library that created the record |
| Password change concurrent with rehash | CAS stops old-password hash from overwriting new password |
| Reset finishes while old login in flight | Never issues session against stale credential version |
| Two logins rehash simultaneously | Only one CAS succeeds; other handles stale safely |
| MFA incomplete | Never issues full access token despite password match |
| Old and new services running together | All services verify formats that may be written |
| Canary rollback | Retains ability to verify newly created hashes |
| Long-inactive account | Recovery/reset path exists when legacy verify closes |
| Argon2id/KDF resource failure | Never falls back to fast hash or reports false password mismatch |
| Heavy rehash load | Measure p95/p99, RSS, queues, KDF concurrency, and rate limiting |
| Inspect logs/APM | No plaintext passwords, peppers, tokens, or full verifiers |
| Old backup data still exists | Protection/retention/response plan does not assume migration erased past risk |

### Testing Rollback with Real Builds

Build staging with **synthetic data**:

1. Version A writes only legacy yet must verify the new format prior to the write phase.
2. Version B enables rehash-on-login and writes Argon2id for a test cohort.
3. Roll back to Version A **already supporting Argon2id verification**.
4. Verify all migrated accounts still log in without needing password resets.
5. Test concurrent access, password resets, MFA, and malformed formats.

Never test using real user passwords or verifiers without proper legal basis and data controls.

## 17. Common Migration Mistakes

| Mistake | Consequence | Better Approach |
| --- | --- | --- |
| Changing old hash prefix to Argon2id | Breaks verification and corrupts data | Generate new hash **from verified password** |
| Using `Argon2id(old_hash)` and calling it standard `Argon2id(password)` | Changes semantics, breaks compatibility, retains legacy dependency | Separate wrappers from migration; prefer login/reset |
| Brute-forcing all hashes via script to get plaintext | Exposure risk and incomplete coverage | Rehash-on-login / forced reset |
| Arbitrarily truncating legacy bcrypt passwords | Can alter secrets and lock out users | Preserve versioned semantics; test 72 bytes |
| Omitting versions or scheme identifiers | Unclear how to verify old records | Self-describing formats or explicit metadata |
| Letting clients pass `algorithm=weak` | Downgrade or data mishandling | Server record/policy solely dictates algorithm |
| Dropping legacy support on initial deploy | Locks out infrequent users | Track remainder and offer recovery |
| Enabling Argon2id writes before rollback binary reads it | Rollbacks break logins | Verify-before-write rollout |
| Rehashing on wrong password | Can write verifier mismatched with user's secret | Rehash only after valid verification |
| Writing new hashes without CAS | Overwrites concurrent reset/change passwords | Versioned atomic updates |
| Issuing sessions from stale data after CAS conflict | Might accept a superseded password | Re-fetch/re-verify or retry per policy |
| Queuing plaintext to rehash later | Creates a new plaintext store | Keep candidates only inside protected requests |
| Treating corrupt hashes/pepper errors as wrong passwords | Locks out valid users and masks outages | Return unavailable; alert/monitor |
| Unbounded KDF dummy verifier | Bots trigger RAM/CPU exhaustion via fake usernames | Admission control and KDF concurrency caps |
| Lowering Argon2id cost when p99 rises | Weakens offline guessing resistance | Benchmark, scale capacity, or lower concurrency |
| Assuming "migrated" resolves prior leaked dumps | Adversaries still hold old hashes to crack | Incident response; force password changes as needed |

## 18. Self-Assessment Scenarios

### Scenario A — SQL Script Converting Millions of Hashes

A team has 2 million `SHA256(password)` records and wants a single SQL statement converting all to `Argon2id(password)` without user interaction.

**Question:** Can a standard verifier be built from existing data?

**Suggested Answer:** No, because the DB lacks original passwords. Let users log in and **rehash on valid match**, or require new passwords via verified recovery. A hash of a hash is a different structure, not `Argon2id(password)`.

### Scenario B — Users Never Return

After 6 months, most logins use Argon2id, yet 40% of accounts still store old bcrypt/PBKDF2.

**Question:** How can both stats be true simultaneously?

**Suggested Answer:** Frequent users generate most logins, while inactive accounts never submit passwords to trigger rehash. Report per-account metrics and prepare recovery/forced reset paths when retiring legacy support.

### Scenario C — Rehash Overwrites Reset

Login A verifies an old password and starts Argon2id hashing. Reset B writes a new password, but A overwrites the record afterward.

**Question:** What mechanism is missing?

**Suggested Answer:** CAS/versioned updates. Update only when `credential_version` and verifier still match what A read; on conflict, reload and never issue sessions from superseded credentials.

### Scenario D — Enabling Argon2id Then Rolling Back

A new release starts writing Argon2id. After rolling back to an old build knowing only bcrypt, many users fail to log in.

**Question:** What is the right rollout order?

**Suggested Answer:** Ship **both legacy and Argon2id verification** to all services and rollback-eligible releases first, then enable Argon2id writes and rehashing. Never revert new verifiers back to bcrypt to "fix" it.

### Scenario E — Old Hashes Previously Stolen

An MD5/SHA-1 backup was stolen three months ago. Today the system migrates all active users to Argon2id and declares the old incident harmless.

**Question:** What remains unaddressed?

**Suggested Answer:** Adversaries still hold the old dump and can crack passwords at the old cost. Conduct incident response and assess password resets, session revocation, and account protection; rehashing today does not invalidate leaked dumps.

### Scenario F — Hash-of-Hash and Pass-the-Hash

A wrapper stores `Argon2id(SHA256(password))` while the login API accepts **client-sent SHA-256 digests** to "save bandwidth."

**Question:** What threat emerges?

**Suggested Answer:** The legacy digest becomes a **password-equivalent credential**; anyone holding the digest can authenticate without knowing the original password. Servers must verify per password contract, never accepting client-supplied hashes as auth proof. Wrapper designs need dedicated review.

### Scenario G — Old Pepper Vanishes

Old PBKDF2 verifiers require `pepper-v1`. The secret manager fails; the service drops the pepper, tries verification, and logs wrong passwords.

**Question:** Why is this wrong?

**Suggested Answer:** Verification cannot succeed without the secret ingredient. Never fail-open or treat it as a password mismatch; return unavailable, restore pepper access, or route to valid recovery.

### Scenario H — bcrypt Input Truncation

A legacy account has a Vietnamese password over 72 bytes; after a library upgrade, bcrypt verification rejects it instead of preserving old behavior.

**Question:** What must migration account for?

**Suggested Answer:** Identify the version and byte/truncation semantics of old credentials. Test fixtures and plan transitions to Argon2id or fresh password setups; never arbitrarily truncate new passwords or silently switch Unicode policies.

## 19. Checklist for Migrating Without Knowing Passwords

1. **Accept the one-way limit:** standard verifiers cannot be built from old hashes without original passwords.
2. **Inventory records:** scheme, cost, format, pepper/input policy version, and un-upgraded account counts.
3. **Pick strategies:** rehash-on-login for active accounts, verified forced reset when needed, temporary legacy verify per policy.
4. **Emit no new legacy hashes:** all new registrations/changes/resets use approved password KDFs, unique salts, and benchmarked parameters.
5. **Verify legacy accurately:** match exact algorithm, variant, salt, cost, Unicode/UTF-8, bcrypt 72-byte behavior, and pepper version.
6. **Prevent client downgrades:** algorithm and format come from server records/allowlists, never request parameters.
7. **Bound costs before KDF:** never run Argon2id/scrypt/PBKDF2 with tampered DoS parameters.
8. **Rehash after valid match:** use the submitted candidate password; never store plaintext in DB, queues, logs, or sessions.
9. **CAS all updates:** `credential_version` or old-verifier predicates, safe conflict handling, and safe session issuance.
10. **Keep MFA independent:** password match grants no full access; never let migration bypass MFA.
11. **Protect traffic:** rate limiting, KDF concurrency caps, bounded queues, and p95/p99/RSS monitoring.
12. **Verify-before-write rollout:** every service and rollback binary reads new hashes before writes begin.
13. **Manage remaining legacy:** report per account and active cohort, with deadlines and verified recovery.
14. **Never equate wrappers with migration:** hash-of-hash/envelope encryption are auxiliary structures requiring separate review.
15. **Maintain pepper/key lifecycle:** never retire old secrets before resolving dependent verifiers; never fail-open on KMS errors.
16. **Address past incidents:** leaked hash dumps don't vanish via rehash; evaluate resets, session revocation, and notices.
17. **Test mixed data:** cross-version, Unicode, long bcrypt inputs, malformed hashes, concurrent resets, and rollbacks.
18. **Clean up legacy safely:** remove old code and expire data/backups per policy only after proving migration/recovery completion.

**Migrating without knowing passwords is an account-lifecycle and compatibility problem, not a quest for a magical hash conversion.** For one-way password verifiers, the standard upgrade path is **verifying passwords when users re-enter them and hashing with the new algorithm**, or **verifying recovery authority to set a new password**. Doing so safely requires bounded multi-format support, preserving legacy semantics, conditional updates preventing races, verify-before-write deployments, measured Argon2id resource costs, and clear handling of inactive accounts. Together, these steps steadily reduce weak-hash exposure without storing plaintext, skipping MFA, or locking out legitimate users.
