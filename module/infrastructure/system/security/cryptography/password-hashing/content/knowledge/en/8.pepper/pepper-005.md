# Pepper Rotation: Rotating Secrets Used in Password Hashing

> **Chapter:** Pepper
>
> **Module Scope:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — storing and verifying passwords securely against offline guessing, distinguishing password hashing from general encryption; understanding Argon2id, bcrypt, scrypt, and PBKDF2, using salts, tuning costs, upgrading hashes, and protecting login flows. This lesson focuses on **pepper rotation**: replacing an old pepper secret while maintaining controlled verification of registered accounts.

## 1. What Is Pepper Rotation and Why Is It Necessary?

A **pepper** is an additional secret managed by the authentication service, residing **outside the password database**. Unlike a random salt unique per record, a pepper is typically shared across a group of accounts or deployment version. A pepper can add a layer of defense when an attacker only steals the password hash table without obtaining the application-managed secret.

**Pepper rotation** is the process of replacing an old pepper with a new pepper, updating password verification accordingly, and eventually **retiring the old key**. This is necessary when policy mandates secret rotation, when changing key management infrastructure, or especially when a pepper is suspected of being compromised.

| Component | Must Be Secret? | How It Is Used | When It Changes |
| --- | --- | --- | --- |
| **Password** | Yes, known only to the user. | Verification input; never stored in plaintext. | When the user changes or resets their password. |
| **Salt** | Does not need to be secret. | Random and unique per hash; stored alongside the hash. | Fresh salt generated on each hash or rehash. |
| **Pepper** | **Must be secret.** | Stored in a secret manager/HSM/KMS, separated from the database; used by the application when hashing/verifying. | Follows a rotation and legacy-version revocation plan. |
| **Work factor** | Not secret. | CPU/memory cost of Argon2id, scrypt, bcrypt, or PBKDF2. | Adjusted per policy and benchmarks; rehashed when a valid password is available. |

A pepper is an **optional protection layer**, not a replacement for salts, Argon2id, or anti-guessing defenses. If an application only uses `HMAC(pepper, password)` and stores the result, candidate testing is far too fast once the pepper leaks. A proper design must continue using a **dedicated password hashing/KDF with high computational cost**.

In this lesson, the implementation example chooses **pre-hash pepper**: computing `HMAC-SHA-256` with the pepper key over the password, then feeding the output into Argon2id. This is one concrete approach to explain rotation; not every system shares the same format or key rotation method.

```text
User password
       |
       v
HMAC-SHA-256(key = pepper version v, message = password)
       |
       v
Argon2id(HMAC output, random salt, work factor)
       |
       v
Store { password_hash, pepper_version } in database

Actual pepper: stored in secret store, NOT stored in the record above.
```

## 2. The Core Challenge of Rotation: The System Does Not Know the Original Password

Suppose an account is stored using `Argon2id(HMAC(K1, password), salt1, cost1)`. When changing the pepper from `K1` to `K2`, the server **cannot compute** `Argon2id(HMAC(K2, password), salt2, cost2)` from the stored hash alone: Argon2id is a one-way function, and the original password is not stored.

Therefore, with a **pre-hash pepper** model or a **non-reversible HMAC layer over the hash output**, changing the pepper for an account usually requires:

1. Receiving the valid original password again when the user logs in, changes their password, or resets their password.
2. Verifying that password against the **exact legacy version** of the pepper and hash parameters.
3. Upon successful verification, creating a new hash from the **just-entered password**, using the new pepper, a fresh salt, and the current work factor.
4. Safely updating the record, then retiring reliance on the old pepper once affected accounts are handled.

Never "rehash the old hash directly" and claim it has migrated to the new pepper. For example, `Argon2id(HMAC(K2, old_hash), new_salt)` merely hashes a different string and no longer corresponds to a hash derived from the user's password.

### Two Rotation Approaches to Distinguish

| Storage Design | Can Pepper Be Changed Without the Original Password? | Notes |
| --- | --- | --- |
| Pre-hash HMAC with pepper then Argon2id | **No.** Requires a valid password or password reset. | Supports gradual migration on login; requires time-bounded support for legacy keys. |
| Non-reversible pepper-keyed **HMAC** over password hash output, storing only HMAC'd value | **No**, if the raw hash output is not retained. | Must recompute from the password; do not store the raw hash publicly next to the MAC if the goal is preventing DB-only offline guessing. |
| Authenticated encryption of the entire password hash string using an external secret key | **Yes**, the *wrapping key* can be rotated by decrypting and re-encrypting without knowing the password. | A different architecture from HMAC pepper; requires proper AEAD/KMS design and never storing the raw hash exposed alongside ciphertext. Never roll your own crypto. |

This lesson continues with pre-hash HMAC because it clearly illustrates the relationship between pepper, password hashing, and verification via login.

## 3. Designing the System to Support Multiple Pepper Versions

To rotate safely, you first need to know **which record uses which version**. A simple approach is storing `pepper_version` alongside `password_hash`:

```text
users
  id
  email
  password_hash      # e.g., Argon2id PHC string containing salt/cost
  pepper_version     # e.g., 1 or 2; not a secret
  password_changed_at

Secret manager / KMS / HSM
  pepper/v1          # Secret K1, readable only by auth service
  pepper/v2          # Secret K2, readable only by auth service
```

`pepper_version` is a **version identifier**, not the pepper itself. Never store `K1`, `K2`, HMAC keys, or key-derivable variants in the users table, logs, or source code. With a proper secret management architecture, the key store can provision keys by ID/version and audit service access.

Design prerequisites to prepare:

- **Each version has a freshly generated secure key:** e.g., a random 32-byte HMAC-SHA-256 key from a CSPRNG or key management system; do not merely rename a key or reuse the same secret string.
- **The hash format remains self-describing:** Argon2id stores a unique random salt per hash and cost parameters. `pepper_version` selects the outer HMAC key.
- **Controlled ability to read legacy versions:** during the transition period, the service supports still-valid key IDs; a specific account is verified **only with the version bound to that record**, never trying every pepper to "see if one matches."
- **Multiple deployments must stay compatible:** before the system starts writing with `v2`, every instance capable of handling logins must already know how to verify `v2`. Avoid split deployments where older nodes cannot verify newer hashes.
- **Do not let admins or clients arbitrarily alter `pepper_version`:** this field is integrity-sensitive authentication metadata; restrict write permissions and validate key IDs against an allowlist.
- **Fail closed when a key is missing:** if the required secret cannot be fetched, raise an operational error with alerts; never verify with a default key, skip HMAC, or "attempt pepperless login."

## 4. Planned Rotation Workflow Without Breaking Logins

Suppose the service runs `pepper/v1` and needs to migrate to `pepper/v2`:

| Phase | Action | Advancement Criteria |
| --- | --- | --- |
| **1. Prepare** | Create key `v2` in the secret store; check permissions, access, backups, and rollback mechanisms. | All target environments can read `v2` with least privilege. |
| **2. Roll out verification support** | Deploy code able to read both `v1` and `v2`, while still creating new hashes with `v1`. | All instances, login workers, and password change/reset handlers support `v2`. |
| **3. Switch active write key** | Set `v2` as the version used for registration, password changes/resets, or rehashing. | All new hashes use `v2`; old hashes still verify with `v1`. |
| **4. Gradual upgrade** | On valid login against a `v1` hash, create a new hash with `v2` and a fresh salt, then update conditionally against the old record. | Proportion of `v1` records declines without abnormal auth error spikes. |
| **5. Handle inactive accounts** | Notify and set deadlines for remaining `v1` accounts; apply appropriate verification/password reset workflows. | No active accounts depend on `v1`, or a clear forced-reset policy is in place. |
| **6. Revoke** | Stop hashing with `v1`, end verification with `v1`, revoke permissions, and destroy/disable the old key per retention policy. | `v1` is unnecessary in production; plan exists for old snapshots/backups. |

### Login Flow During the Transition Period

```mermaid
flowchart TD
    A["Receive login password over TLS"] --> B["Load password_hash + pepper_version record"]
    B --> C{"Is key for stored version still valid?"}
    C -- "No" --> X["Fail closed; ops alert / account recovery"]
    C -- "Yes" --> D["HMAC password with exact stored pepper version"]
    D --> E["Argon2id verify against stored hash and salt"]
    E --> F{"Password correct?"}
    F -- "No" --> G["Return generic authentication failure"]
    F -- "Yes" --> H{"Pepper/cost outdated?"}
    H -- "Yes" --> I["Rehash submitted password with new pepper + fresh salt"]
    I --> J["Conditional update; recheck if concurrent write occurred"]
    H -- "No" --> K["Check MFA, policies, session"]
    J --> K
```

Supporting `v1` verification is a **time-bounded transition step**, not a guarantee to keep old keys forever. An account that does not log in for years will not automatically migrate to `v2`; clear decisions are needed on deadlines and password resets for that group.

## 5. Python Example: Pre-Hash HMAC, Argon2id, and Login-Time Upgrade

The sample below uses `argon2-cffi` and `HMAC-SHA-256` from the Python standard library. It assumes that during the transition period the process receives two hex-encoded HMAC secrets via environment variables **injected from a secret manager**. After `v1` is revoked, the process only needs `v2`; the code must run normally when the `v1` variable is absent. In production, prefer direct key-management integration if infrastructure supports it; never put keys in source code, committed config files, or logs.

```bash
pip install argon2-cffi
```

```python
import hmac
import os

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError


def load_pepper(name: str) -> bytes:
    # Environment variables are only an injection example here;
    # production apps may read via secret manager / HSM.
    key = bytes.fromhex(os.environ[name])
    if len(key) < 32:
        raise RuntimeError("Pepper key length is insufficient")
    return key


# v2 is mandatory; v1 exists only during a controlled transition window.
PEPPERS = {2: load_pepper("AUTH_PEPPER_V2_HEX")}
if "AUTH_PEPPER_V1_HEX" in os.environ:
    PEPPERS[1] = load_pepper("AUTH_PEPPER_V1_HEX")
ACTIVE_PEPPER_VERSION = 2

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: 64 MiB per hash computation
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


class PepperUnavailable(Exception):
    """Required pepper version missing; operational error, must not fall back."""


def peppered_input(password: str, version: int) -> bytes:
    key = PEPPERS.get(version)
    if key is None:
        raise PepperUnavailable("Required pepper version is unavailable")
    # HMAC avoids ad-hoc pepper + password concatenation errors.
    # Keep UTF-8/Unicode rules consistent between creation and verification.
    return hmac.digest(key, password.encode("utf-8"), "sha256")


def create_hash(password: str) -> tuple[str, int]:
    version = ACTIVE_PEPPER_VERSION
    encoded_hash = hasher.hash(peppered_input(password, version))
    # Argon2id library automatically generates a unique salt for this hash.
    return encoded_hash, version


def verify_and_plan_upgrade(
    password: str,
    stored_hash: str,
    stored_version: int,
) -> tuple[bool, tuple[str, int] | None]:
    try:
        candidate = peppered_input(password, stored_version)
        hasher.verify(stored_hash, candidate)
    except VerifyMismatchError:
        return False, None
    except (InvalidHashError, VerificationError) as exc:
        # Malformed/corrupted records must be handled and alerted safely.
        # Do not log password, candidate, hash, or pepper values.
        raise RuntimeError("Stored password hash could not be verified") from exc

    needs_upgrade = (
        stored_version != ACTIVE_PEPPER_VERSION
        or hasher.check_needs_rehash(stored_hash)
    )
    return True, create_hash(password) if needs_upgrade else None
```

If `stored_version == 1`, the function **only uses `PEPPERS[1]` to verify**. When the password matches and `ACTIVE_PEPPER_VERSION == 2`, it creates a new hash with `PEPPERS[2]`; Argon2id generates a **fresh salt**. `check_needs_rehash()` also allows upgrading Argon2id cost simultaneously with pepper migration.

`PepperUnavailable` and corrupted hash errors must be treated as **operational incidents / authentication unavailability** (returning a generic external message while logging internal metrics/alerts); never treat them as a reason to skip the pepper check. To protect resources, enforce input size bounds, rate limiting, and concurrent hashing limits before invoking the verifier.

### Updating Records Conditionally (Compare-and-Swap)

After successful verification, replacing the hash must avoid overwriting a **concurrent password change**. Example pseudocode:

```text
user = load_user(identifier)
ok, upgrade = verify_and_plan_upgrade(
    password_input, user.password_hash, user.pepper_version
)

if not ok:
    return generic_authentication_failure()

if upgrade is not None:
    new_hash, new_version = upgrade
    affected_rows = SQL(
        "UPDATE users SET password_hash = ?, pepper_version = ? "
        "WHERE id = ? AND password_hash = ? AND pepper_version = ?",
        new_hash, new_version,
        user.id, user.password_hash, user.pepper_version,
    )
    if affected_rows == 0:
        # Concurrent modification occurred (e.g., password reset).
        # Reload auth state; if no longer valid, reject—
        # never issue a session based on a superseded record.
        return recheck_auth_state_or_fail()

return complete_mfa_and_establish_session()
```

For non-existent accounts, continue applying generic error responses and timing-leak mitigations, without inventing fake pepper versions to "verify anyway." **Never store HMAC outputs as passwords**, never log plaintext passwords, and never send hashes or peppers to the browser.

### Edge Cases to Verify

| Condition | Expected Behavior |
| --- | --- |
| `v1` hash, valid password, `v1` key active | Verify `v1` succeeds; create `v2` hash from entered password; conditional update. |
| `v1` hash, wrong password | Fails; no rehash; do not try `v2` looking for a match. |
| `v2` hash, outdated Argon2id cost | Verify with `v2`, rehash with `v2`, new cost, and fresh salt. |
| `v1` hash, secret store cannot supply `v1` | Fail closed, alert; may require password reset. |
| `v1` hash, user just changed password on another device | CAS avoids overwriting the newer hash; recheck validity before issuing session. |
| DB read without pepper store exposure | Adversary cannot directly test candidates under this HMAC + Argon2id design without the pepper key. |

## 6. Handling Inactive Accounts and Legacy Pepper Revocation Policy

This is the central challenge of rotation: after `v2` becomes the active pepper, some `v1` records remain un-upgraded. Deleting `v1` immediately makes those accounts **unable to verify their old passwords**. Keeping `v1` forever leaves an old secret as a sensitive component in the system.

Establish an **explicit expiration policy**: monitor account counts by `pepper_version`; prompt remaining `v1` accounts to change/reset passwords; address long-inactive accounts; disable `v1` verification after an appropriate deadline and force resets via identity verification. Once no valid flow needs `v1`, revoke read permissions and stop distributing the old key to runtime.

No single transition duration fits every service. Balance risk level, account policy, number of infrequent logins, operational needs, and password reset support capacity. During the transition, only necessary services may read `v1`, and all unexpected access must be monitored.

**Note on backups:** a backup created before rotation still contains `v1` hashes. If an attacker already holds both an old backup and `pepper v1`, deleting `v1` from the live system does not eliminate offline guessing against the stolen copy. Factor backups, restore permissions, and retention policies into incident planning.

## 7. Routine Rotation vs. Suspected Compromise Rotation

| Scenario | Primary Objective | Strategy |
| --- | --- | --- |
| **Planned pepper rotation**, no signs of compromise | Gradual transition while users log in normally. | Allow `v1` verification for a bounded window; new hashes use `v2`; track and address remaining `v1` accounts. |
| **Old pepper compromised or strong evidence of exposure** | Stop continued reliance on a compromised secret. | Create a new key outside the affected zone, investigate scope, consider **immediately stopping `v1` acceptance and forcing resets** for affected records; revoke permissions, keys/sessions per incident scope. |
| **Old pepper lost/inaccessible** | Restore legitimate access without bypassing authentication. | Cannot verify with `v1`; use identity recovery and password reset workflows, storing hashes with the new pepper. |
| **Only adjusting Argon2id cost, pepper remains safe** | Make each offline guess more resource-intensive. | Keep active pepper, rehash on successful login; pepper rotation not strictly required. |

### When There Are Signs of Pepper Compromise

The dilemma is that **you cannot both guarantee an exposed key is immediately invalidated and keep verifying all hashes dependent on that key** without an alternative authentication mechanism. Therefore, make risk-based trade-offs according to severity:

1. **Contain and assess evidence:** which key leaked, whether the hash table leaked alongside it, and whether there are signs of account abuse or secret-infra access.
2. **Create a new secret in a trusted environment:** control read permissions, never copy old key material, and ensure all auth services can use the new key.
3. **Stop using the old key per risk level:** if risk is high, stop verifying with the suspected key and route affected accounts into password resets; do not keep "old-key logins" running merely for migration convenience.
4. **Remediate sessions and affected accounts:** may require revoking sessions, forcing re-authentication, reviewing fraud, restricting high-risk accounts, and issuing appropriate notifications.
5. **Revoke, audit, and monitor:** revoke the old secret, close the leak vector, review audit logs and backups, and alert on any attempts to use the old key after revocation.

Even after every account migrates to `v2`, rotation **does not undo past data exposure**. If an adversary retains old hashes and the old pepper, they can still guess passwords in that historical copy; requiring users to set new passwords may be necessary.

## 8. Common Rotation Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Changing pepper directly in config without versioning hashes. | Old hashes fail verification, locking out masses of users. | Store `pepper_version` and execute a transition plan. |
| Writing `v2` hashes while some servers only read `v1`. | Random login failures depending on which instance handles the request. | Roll out `v2` verifier support to the entire fleet before switching the write key. |
| Keeping `v1` indefinitely with no deadline. | Attack surface and legacy secret dependency grow. | Set a cutoff date, measure `v1` account counts, force reset for unmigrated accounts. |
| Deleting `v1` before handling remaining `v1` records. | Cannot verify old passwords; users unexpectedly forced into account recovery. | Prepare resets and notifications, or execute an intentional emergency cutoff. |
| Storing the pepper next to password hashes in the DB. | An attacker with DB access alone obtains both layers. | Manage peppers in a secret manager/HSM/KMS with restricted read permissions. |
| "Rotating pepper" by rehashing stored hash strings. | No longer corresponds to the original password, breaking logins. | Rehash from the newly verified password or use a reset flow. |
| Trying every pepper version on each login. | Increases auth cost and causes ambiguous behavior during migration. | Pick the exact key by `pepper_version`, reject invalid versions. |
| Using only HMAC with pepper and dropping Argon2id/bcrypt/scrypt/PBKDF2. | When the pepper leaks, password guessing is far too fast. | Always use dedicated password hashing and an appropriate work factor. |
| Logging key details, HMAC outputs, or passwords on migration errors. | Creates a self-inflicted secret leak path. | Log only version IDs, error codes, and aggregate metrics; restrict log access. |

### Distinguishing from General Encryption

Password hashing is a **one-way** mechanism. A pepper is an auxiliary secret for the hashing process, whereas encryption algorithms like AES-GCM are **decryptable** with the key. If a system deliberately chooses to encrypt entire password hashes with a wrapping key (*key wrapping*), it can rotate the wrapping key without the original password; that is a different architecture from pre-hash HMAC and requires proper authenticated encryption design and nonce/AAD/key management. Never infer from encryption key rotation that an HMAC pepper can be swapped arbitrarily without the password.

## 9. Monitoring Rotation and Operational Handover Checklist

During rollout, operations teams must observe metrics to confirm migration progresses without increasing login errors:

- **Record counts by `pepper_version`:** how many accounts still need upgrading; progress chart toward the revocation deadline.
- **Verification failure rate and missing-key errors:** distinguish wrong passwords from secret retrieval failures or corrupted hashes; return only generic errors to users.
- **Successful rehashes and CAS update failures:** detect contention with password changes/resets and handle auth state properly.
- **Hashing latency and resource usage:** Argon2id uses RAM/CPU; when raising work factors alongside rotation, benchmark and limit concurrent verifications.
- **Access audits for `v1`, `v2`:** who/which service accesses keys, from which environment, and past which deadline; never log key contents.

Before revoking `v1`, verify you can answer: do all application versions support `v2`; are there zero valid records still relying on `v1` or is a reset workflow ready; how are old backups controlled; will users be locked out by a deployment rollback; and are alerts configured for reads of the revoked key?

**Key principle to remember:** Pepper rotation means **replacing an off-database secret**, which differs from changing each hash's salt. With pre-hash HMAC, safe version migration requires verifying the real password, creating a new password hash with a fresh pepper and salt, updating atomically, and addressing inactive accounts before revoking the old key. When pepper compromise is suspected, prioritize risk containment and resets over keeping a compromised key active indefinitely.

**Further reading:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html), [RFC 9106 — Argon2](https://www.rfc-editor.org/rfc/rfc9106). During implementation, cross-check update requirements for your hashing library, secret management system, and organizational incident response procedures.
