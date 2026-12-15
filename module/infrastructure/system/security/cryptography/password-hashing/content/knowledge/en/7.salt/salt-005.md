# Where Is Salt Stored?

**Salt is usually stored right next to the password hash, inside the same account record or the same password verifier string.** Salt is not a secret that needs to be hidden from the database. When a user logs in, the system must read back the exact salt used to create the hash previously; if it generates a new salt at verification time, the result will differ and a valid password may be rejected.

This lesson belongs to the **Salt** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module focuses on storing and verifying passwords securely against offline guessing risks, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, using salt, tuning computational cost, upgrading hashes, and protecting the login flow. This lesson addresses the specific question: **where is salt stored, what is stored alongside salt, and how should data be structured for safe verification, backup, and upgrades?**

## 1. Direct Answer: Salt Can Reside in the Same Database as the Hash

Imagine an accounts table containing a `password_verifier` field. In a system using Argon2id, this field can store a self-describing string in PHC format, consisting of the algorithm name, version, cost parameters, salt, and hash value:

```text
users
┌────┬───────────────────┬─────────────────────────────────────────┐
│ id │ email             │ password_verifier                       │
├────┼───────────────────┼─────────────────────────────────────────┤
│ 42 │ an@example.test   │ $argon2id$v=19$m=65536,t=3,p=1$...$...  │
│ 43 │ binh@example.test │ $argon2id$v=19$m=65536,t=3,p=1$...$...  │
└────┴───────────────────┴─────────────────────────────────────────┘
```

The `...` marks here are solely **illustrative placeholders**, not valid encoded values. A real PHC string contains salt and hash segments encoded in an appropriate representation, which can be parsed by the library to check passwords. The value `m=65536` in the Argon2id example is in KiB, equivalent to 64 MiB; `t` and `p` are the other cost parameters. **This is a format example, not a fixed parameter set recommended for all systems.**

This design is safer than storing plaintext passwords because the system only holds **password verification** data (*password verifier*). If the `users` table leaks, attackers cannot immediately read the original passwords. However, they can take the verifiers to their own machines for **offline guessing**. Thus protection still relies on hard-to-guess passwords, a dedicated algorithm, and appropriate hash cost.

### Why Does Salt Not Need to Be Hidden?

Salt is **non-secret** data, randomly generated uniquely for each hash operation. It ensures two accounts using the same password still have different hashes and limits reusing precomputed hash tables across multiple users. To resist guessing, salt must be **sufficiently random, sufficiently long, and not arbitrarily reused**; salt does not have to live in a secret location.

If an attacker only knows the salt without the hash/verifier, salt alone does not reveal the password. If they obtain **both salt and hash**, they can try guessing, yet must re-run the algorithm with the corresponding parameters for each candidate. That is precisely the scenario defended against by properly configured Argon2id, scrypt, bcrypt, or PBKDF2.

**Do not confuse salt with pepper.** Pepper is an optional server-side secret that must reside inside a separate access boundary (such as a secret manager or HSM). Storing pepper in the same `users` table, same export file, or backup that an attacker acquires eliminates pepper's additional protective benefit.

## 2. Two Common Storage Approaches

### Approach A — A Self-Describing Verifier String: Usually Preferred

Many password hashing libraries provide high-level APIs returning **a single string already containing all metadata** required for verification. The application stores that string in a text column, such as `password_hash` or `password_verifier`.

Illustrative example of an Argon2id PHC string:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
  │         │    │                     │              │
  │         │    │                     │              └─ Hash value
  │         │    │                     └─ Unique, public salt
  │         │    └─ Memory cost, iterations, parallelism
  │         └─ Argon2 version
  └─ Algorithm
```

Values inside `<...>` are documentation placeholders; **do not manually assemble strings according to this diagram**. The library is responsible for generating the salt, encoding the output, and parsing the verifier at login.

Advantages of a single self-describing string:

- Hard to accidentally **mix up the salt or parameters** of one account with another account's hash.
- Easier backup and recovery: copying a single verifier value preserves the complete verification dataset.
- Enables managing multiple algorithms/costs per account during **gradual upgrades**.
- The verification API knows how to read the right salt and parameters from the stored value, reducing the risk of developers manually wiring processing steps.

An important condition is using a **trusted library** and understanding the format the library actually produces. For example, bcrypt typically uses the *modular crypt* format:

```text
$2b$12$<22-characters-of-encoded-salt-and-hash-portion>
```

In bcrypt, the salt and hash portion are laid out in the same string using a specific layout; you cannot extrapolate Argon2id's PHC syntax to bcrypt. If the library already generates and stores the salt inside the bcrypt string, **there is no need to generate an extra external salt** just to put into another column.

### Approach B — Multiple Columns or a Versioned Data Structure

Some systems need to store components separately due to integration protocols or existing database schemas. In that case, components may reside in different columns:

```sql
-- Illustrative schema; not required to use these exact column names.
CREATE TABLE user_credentials (
    user_id        BIGINT PRIMARY KEY,
    kdf_algorithm  VARCHAR(32) NOT NULL,
    kdf_version    VARCHAR(32),
    cost_params    TEXT NOT NULL,
    salt           BYTEA NOT NULL,
    hash_value     BYTEA NOT NULL
);
```

When using this form, the application must ensure `kdf_algorithm`, `kdf_version`, `cost_params`, `salt`, and `hash_value` are always created, updated, and read **as one consistent dataset**. They should belong to the same record or unambiguously linked structure, updated within a single transaction. `BYTEA` is an illustrative PostgreSQL type; other database engines have corresponding binary types.

**There is no cryptographic requirement forcing salt to be separated into another table.** Splitting tables may serve an access-control architecture, yet it does not make salt secret or inherently raise the hash's security level. Conversely, if a design makes it easy for hash and salt to lose association during backup, migration, or upgrade, the system may lock users out of logging in.

| Criterion | Self-describing verifier string | Multiple separate columns |
| --- | --- | --- |
| Where salt is stored | Inside the hash/verifier string | `salt` column or corresponding binary field |
| Where parameters are stored | Inside the verifier | Version/parameter columns |
| Main advantage | Simple and aligns with library hash/verify APIs | Easy to query metadata or integrate with existing schemas |
| Implementation risk | Picking an incompatible library or format | Mismatching algorithm, salt, cost, and hash; unsynchronized updates |
| Algorithm migration | Stores old and new verifiers in supported formats | Requires versioned schema and record-reading logic |

## 3. When Is Salt Generated and When Is It Read?

**A new salt is generated at the time a password hash is created**, typically when a user registers, changes their password, resets their password, or when the system rehashes after a successful verification. Salt **must not be generated fresh on every login attempt**.

```mermaid
flowchart TB
    A[Registration or password change] --> B[Library generates a new random salt]
    B --> C[Password KDF processes password, salt, and cost]
    C --> D[Store verifier with algorithm, parameters, salt, and hash]
    D --> DB[(Database)]
    E[Subsequent login] --> F[Fetch stored verifier]
    DB --> F
    F --> G[Library reads old salt and cost from verifier]
    G --> H[Verify against newly entered password]
    H --> I{Password correct?}
    I -->|No| J[Reject login]
    I -->|Yes| K[Continue authentication flow and create session]
```

Hypothetical example: a user sets the password `TaoViDu123!`. The first hash creation uses salt `S1` to produce verifier `H1`. When that user logs in, the system must reuse **S1**, not create `S2`. Using `S2` will typically yield a different output even for the same password. Once the user **changes their password**, the system creates a new verifier and should generate a new salt `S3`.

A **16-byte (128-bit)** salt generated by a cryptographic random number generator (*CSPRNG*) is a common choice; many reputable libraries handle this automatically. With 128 random bits, the risk of two salts colliding at typical account scales is tiny. Specific salt length and format must meet the requirements of the algorithm/library in use.

Do not generate salts from timestamps, `Math.random()` in environments not designed for secrets, email addresses, usernames, or a static string in a configuration file. Those values can be predicted or duplicated, reducing protection against lookup tables and cross-account computation sharing.

### Minimal Pseudocode

```text
register(user_id, password):
    verifier = password_hasher.hash(password)
    # Library generates a unique salt and embeds parameters into verifier.
    save(user_id, verifier)

login(user_id, entered_password):
    verifier = read_verifier(user_id)
    valid = password_hasher.verify(verifier, entered_password)
    # verify extracts the exact salt and parameters from the stored verifier.
    if not valid:
        return_generic_error()
    if password_hasher.needs_rehash(verifier):
        new_verifier = password_hasher.hash(entered_password)
        conditional_update(user_id, old_verifier=verifier,
                           new_verifier=new_verifier)
    proceed_to_MFA_check_and_create_session()
```

This is pseudocode, not a fixed API for every library. In a real implementation, handle nonexistent records, malformed verifiers, verification exceptions, and account-existence information leaks. When updating due to a rehash, a **conditional operation based on the old value** avoids overwriting a concurrent password change from another flow.

## 4. Python Example: Library Manages Salt and Stores in One Column

The following example uses the `argon2-cffi` API. The practical choice for password authentication is to let `PasswordHasher` manage the salt and verifier string; the application simply stores the returned output and passes that exact output into `verify`:

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher()


def create_verifier(password: str) -> str:
    # Random salt and parameters reside in the library-generated PHC string.
    return hasher.hash(password)


def check_verifier(saved_verifier: str, password: str):
    try:
        hasher.verify(saved_verifier, password)
    except (VerificationError, InvalidHashError):
        return False, None

    if hasher.check_needs_rehash(saved_verifier):
        # Generate a new verifier, typically with a fresh random salt.
        return True, hasher.hash(password)
    return True, None


# Example connection with data layer:
# saved = create_verifier(password_on_registration)
# database.store_verifier(user_id, saved)
# ok, replacement = check_verifier(database.get_verifier(user_id), password_input)
# if ok and replacement is not None:
#     database.update_if_current_value_matches(user_id, saved, replacement)
```

In a real application, `database` is the system's data layer; the save/update calls at the end merely illustrate the idea. Do not call `create_verifier` on every login check and compare two newly generated strings, because each string has its own salt and cannot be compared via plain string equality. Do not write input passwords into logs, monitoring exports, or error messages.

Library default parameters may change across versions; production configuration must be audited against the system's performance requirements and threat model. When raising configuration settings, an API like `check_needs_rehash` helps identify old verifiers needing replacement after successful verification.

## 5. Does Storing Salt with the Hash Make the Database Less Secure?

**No.** Salt is assumed from the start to be visible to attackers. A proper password hashing design must remain protective when all salts, hashes, and computation parameters are leaked. What matters is that the attacker does not have the original password readily available, and testing each candidate must incur significant computation/memory cost.

| Leaked data | What can an attacker do? | Design implication |
| --- | --- | --- |
| Salt only | Knows public random data, lacks a verifier to confirm candidates | No reason to guard salt like a secret key |
| Salt and fast hash like `SHA-256(password + salt)` | Can guess offline at high speed even with different salts | Salt does not turn SHA-256 into a sufficiently slow password storage algorithm |
| Salt and properly costed Argon2id verifier | Can guess offline, but each trial must pay substantial cost | Still requires hard-to-guess passwords and controls limiting verifier exposure |
| Plaintext password in DB/logs | Directly readable without guessing | Never store plaintext passwords in persistent storage |
| DB together with pepper or server-side secret key | Can lose pepper's extra protective benefit | Separate access boundaries between secret vault and verifier storage |

Even though salt is not secret, the **password verifier remains sensitive data**. Do not return salt/hash to clients, include them in profile APIs, let every staff member read the verifier column, send them to analytics systems, or log full account records. Once verifiers are stolen, adversaries can test passwords offline.

Disk encryption, backup encryption, and TLS are all useful, yet they do not turn salt into a secret and do not replace password hashing. Anyone with valid `SELECT` permissions or a decrypted dump can still read verifiers. Restricting read privileges and using an appropriately costed password hashing algorithm are both required.

## 6. How Does Salt Differ from Pepper, Nonce, and Secret Keys?

| Term | Secret? | Where stored? | Role |
| --- | --- | --- | --- |
| **Salt for password hash** | No | With the verifier in DB or in the corresponding record | Separates hashes across identical passwords and limits precomputed tables |
| **Pepper** (optional) | **Yes** | Secret manager, HSM, or key vault with separate permissions | Raises barrier if only the DB leaks; requires rotation/revocation plan |
| **Encryption Nonce/IV** | Usually not secret; requires uniqueness/randomness depending on algorithm | Alongside ciphertext and encryption metadata | Ensures correctness/security of the encryption mode |
| **Encryption key** | **Yes** | KMS/HSM or appropriate key management mechanism | Enables encryption and decryption; key compromise breaks confidentiality |
| **Password hash/verifier** | Not the original password, yet exposure must be restricted | Auth DB, with access control and protected backups | Verifies passwords; verifier leak opens the door to offline guessing |

Do not treat salt as if it were a *secret token* or encryption key. An Argon2id salt is not a nonce to be passed automatically into AES-GCM; the two mechanisms have different generation and usage rules. For password hashing, what must be stored is the **salt used to create the verifier**; for authenticated encryption, store the nonce per the encryption algorithm's rules and protect the key separately.

If the application uses pepper, carefully define the order of application (such as an analyzed and reviewed HMAC-based mechanism), access permissions, secret manager availability, and the impact of changing pepper. Do not casually "add pepper" by concatenating strings onto the beginning/end of a password without reviewing the library and system lifecycle.

## 7. Salt in Backups, Recovery, and Data Synchronization

Because salt is part of the password verifier, backups must preserve the **exact hash–salt pair** along with the algorithm, version, and cost parameters. If a restore brings back hashes while generating new salts, password verification will fail for original passwords. If a sync job updates hash and salt at two different times, users may also be temporarily locked out of logging in.

```mermaid
flowchart LR
    V[Complete verifier] --> B[(Controlled backup)]
    B --> R[Restore exact version / parameters]
    R --> A[Verify API uses original salt]
    A --> C{Password correct?}
    C -->|Yes| S[Log in or upgrade hash]
    C -->|No| E[Reject securely]
```

Key operational principles:

- **Back up the verifier as an atomic unit:** preserve the entire PHC/modular crypt string or synchronize all fields comprising the verification record together.
- **Protect backups with access controls, encryption, and retention limits:** public salt does not make the overall verifier public data.
- **Ensure compatibility on restore:** post-restore software must understand legacy algorithms, versions, and costs, or have a valid recovery path.
- **Synchronize per record/transaction:** avoid states with a new hash and old salt, or new parameters and old hash.
- **Do not export verifiers unnecessarily:** reporting systems, customer support tools, and analytics warehouses usually only need account IDs or statuses, not salts/hashes.

Systems may encrypt the whole database or verifier column at rest to mitigate risks at certain access layers. This is an auxiliary layer; the application must still use password hashing. Moving salt to a separate service should never be used as an excuse to drop access controls on where hashes are stored.

## 8. What Changes During Password Change or Hash Upgrade?

### Password Change and Password Reset

When a user changes or resets their password, the system should generate a **new hash with a fresh random salt** under the current configuration. Do not reuse the old salt merely because it is the same account. The new verifier record replaces the old one; the reset flow must be protected with time-limited, single-use tokens and login session controls.

### Upgrading from Old Parameters to New Parameters

An old record might hold Argon2id at a low cost; new records require a stronger configuration after benchmarking. If the verifier stores full metadata, the system can verify using the old parameters, then **rehash once the user enters the correct password**. Rehashing typically generates a new salt, replaces the hash, and updates parameters together.

```text
Before:
  algorithm = argon2id
  params    = config A
  salt      = salt_A
  hash      = hash_A

After successful verify and rehash needed:
  algorithm = argon2id
  params    = config B
  salt      = new, random salt_B
  hash      = hash_B
```

The system **cannot properly upgrade merely by swapping the salt or bumping the iteration count in metadata** without the original password. The new hash must be recomputed from the valid password the user just entered (or created in a valid reset flow). For dormant accounts that have not logged in for a long time and whose legacy algorithm is no longer supported, a password reset may be required.

### Migrating from Insecure Password Storage

If a legacy system stored unsalted `SHA-256(password)`, simply adding a `salt` column to the DB **does not turn old digests into salted hashes**. A migration workflow can temporarily support verifying the old algorithm, then replace it with a new verifier computed from the real password the user provides upon verification; at the same time, establish a timeline to stop accepting the weak format. Never assume merely "re-hashing the old digest" equals a standard password hasher.

If plaintext passwords were previously stored, standard hashes can be generated from those existing values in a controlled migration pass; however, assess all existing plaintext copies, logs, backups, and prior breach risks. Dropping a plaintext column from the current table **does not undo passwords that were previously exposed**.

## 9. Common Mistakes About Where to Store Salt

| Design mistake | Consequence | Fix |
| --- | --- | --- |
| Generating a new salt when **verifying** a password | Even correct passwords fail to match the old hash | Read the salt from the stored verifier |
| One shared salt in a config file for all accounts | Loses independence across records; enables sharing guessing work | Generate a unique random salt for each hash creation |
| Deriving salt from email/username or timestamp | Value is predictable, can collide or change | Let the library generate via CSPRNG |
| Keeping salt in a secret service without consistent backup/restore | Losing salt can prevent users from verifying passwords | Store alongside the verifier; isolate and keep **pepper** secret if used |
| Salt already inside PHC string but manually appending another salt | Inconsistent verification logic or reliance on ad-hoc schemes | Use the library's hash/verify APIs; avoid manual concatenation |
| Storing only `salt` and `hash` while omitting version or cost | Unknown old parameters for verification and upgrades | Store complete verification metadata |
| Returning verifiers over APIs because "salt is public" | Exposes hashes, increasing offline attack risk | Restrict access to the entire verifier |
| Changing salt in the DB without recomputing the hash | Can no longer verify the password | Generate a new salt/hash pair from a valid password |
| Storing pepper inside the DB due to confusion with salt | If the DB leaks, pepper's extra protection may be lost | Manage pepper in a separate privilege boundary |
| Using salt with a single SHA-256 pass and considering it safe enough | Salt does not make a fast hash resistant to guessing | Use Argon2id, scrypt, bcrypt, or PBKDF2 with appropriate cost |

## 10. Scenario Exercises: Where Should Salt Be Placed?

**Scenario 1 — PostgreSQL stores a single `password_hash` column:** the application uses Argon2id via a high-level library and receives a PHC string already containing the salt. **Solution:** store the raw string in `password_hash`; at login pass that exact string to the verify function. No extra salt column is needed.

**Scenario 2 — Integration requires separating `salt` and `hash_value`:** the system stores algorithm, version, cost, salt, and hash in the same credential record. **Solution:** acceptable if all fields are always kept synchronized and properly formatted APIs are used. Ensure conversion from storage representation to the input expected by the verification library is consistent.

**Scenario 3 — Staff proposes putting salt in KMS so DB attackers cannot see it:** **Unnecessary for password hash security.** Storing salt alongside the verifier is simpler and easier to operate. If you want an extra secret outside the DB, evaluate **pepper** with its own architecture, permissions, and key rotation plan.

**Scenario 4 — Two users accidentally have the same password:** if salts are generated randomly and uniquely, the two verifiers still typically differ. **Do not try to block users from sharing passwords by comparing hashes**; focus defenses on breached/common passwords, password selection guidance, and login flow security.

**Scenario 5 — Restoring a backup that contains only hashes, without salts:** the application cannot verify old passwords by generating replacement salts. **Solution:** locate a complete backup or use a valid password reset flow; fix the backup design to preserve full verifier metadata going forward.

**Scenario 6 — Switching configuration from bcrypt to Argon2id:** some accounts still have bcrypt verifiers with salts inside modular crypt strings, while new accounts use Argon2id PHC strings. **Solution:** support reading the legacy format properly during transition, verify successfully, then rehash to Argon2id with a new salt. Do not manually convert a bcrypt salt into Argon2id format.

## 11. Pre-Deployment Design Checklist

| Check question | Expected result |
| --- | --- |
| Is salt created by a cryptographic random source? | Yes; prefer letting a reputable library generate it |
| Does each password verifier creation have a unique salt? | Yes; avoid shared salts and predictable salts |
| Is salt stored alongside the hash and parameters needed to verify? | Yes; a self-describing verifier string or a consistent column set |
| Does the application reuse the stored salt at login? | Yes; never generate a new salt during verification |
| Are algorithm/version/cost stored alongside the hash? | Yes; supports verifying legacy records and safe upgrades |
| Are hashes/salts exposed via APIs, logs, exports, or analytics? | Restrict the entire verifier even though salt is not secret |
| Is pepper outside the DB and outside the permissions of someone who can only read verifiers? | Yes, if the system actually uses pepper |
| Do backup/restore workflows preserve complete verifier metadata? | Yes; verify consistency and compatibility |
| On password change/rehash, is a new salt generated and the entire set updated? | Yes; update safely and prevent concurrent overwrites |
| Are password storage cost and algorithm suited to offline threats? | Benchmarked and kept updated; have a migration plan |

## 12. Key Takeaways

- **Storing salt alongside the password hash is normal and proper design.** Many libraries embed salt, algorithm, version, and cost into a single verifier string; some systems store components in separate columns.
- **Salt does not need to be secret; the password verifier still must have restricted read access.** If hash and salt leak, attackers can guess passwords offline, so properly costed password hashing is mandatory.
- **Generate a fresh random salt when creating a hash; reuse the stored salt when verifying.** Do not reset the salt on login or change the salt field in isolation.
- **Salt and pepper are different.** Salt is stored next to the hash; pepper is an optional secret protected outside the DB with its own management lifecycle.
- **Backups and upgrades must preserve consistency.** Sufficient metadata is needed to verify old hashes, and replacement with a new hash must only happen after obtaining a valid password or via an appropriate recovery flow.

### References

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): salt, pepper, algorithm selection, work factors, and password hash upgrades.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2 input structure, salt, and parameters.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): storing password verifiers against offline guessing and managing authentication processes.
