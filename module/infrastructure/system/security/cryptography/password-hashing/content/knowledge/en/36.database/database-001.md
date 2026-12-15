# Password Hash Storage Schema: Designing a Database for Secure Password Verification and Upgrades

## 1. Why Is the Password Storage Schema a Security Decision?

A learning platform deploys Argon2id for new accounts while still having legacy users with bcrypt, scrypt, and PBKDF2. If the database only has a `password_hash VARCHAR(60)` column, writing a longer Argon2id string may fail or get truncated. If the column only stores the digest without salt, cost, or algorithm, the application cannot know how to verify historical records. If, during a cost upgrade, a rehash job overwrites a password that was just reset, the user may be locked out or the old password may unexpectedly become valid again.

These are **schema design and data lifecycle** bugs that cannot be fixed simply by choosing a strong cryptographic library. A proper database must:

1. Store a **one-way password verifier**, not plaintext passwords or decryptable secrets used to "resend the password."
2. Store or derive from a standard format the **algorithm, version, salt, work factor, and output** sufficient for future verification.
3. Separate **cryptographic metadata** from **account state, multi-factor authentication, recovery tokens, and sessions**.
4. Support **new hashes with fresh salts/costs**, **verification of historical hashes**, **rehash-on-login**, and password change/reset.
5. Enforce **data constraints, access control, auditing, backups, and atomic updates** to prevent unauthorized modification or reading.
6. Allow changes to schemas, libraries, and algorithms without causing downtime or breaking login capability.

The article **"Password Hash Storage Schema"** belongs to the **Database** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. Its content aligns with the module's goals: storing and verifying passwords against **offline** guessing attacks, distinguishing password hashing from standard encryption, comparing Argon2id/bcrypt/scrypt/PBKDF2, using salts, tuning costs, upgrading hashes, and protecting login flows.

**Core message:** **the schema does not need to know the original password; it needs to preserve the exact verifier and sufficient context for the system to verify, migrate, and revoke credentials safely.**

## 2. Threat Model: When the Database Is Read or Modified Without Authorization

| Scenario | What the Attacker Obtains | Requirements Placed on Schema and Architecture |
| --- | --- | --- |
| **Read-only database dump** | Verifier, salt, cost, metadata, and possibly account data | Use a dedicated KDF, per-hash salt, appropriate work factor; avoid plaintext passwords |
| **Backup/replica exposure** | Copies of password verifiers that may persist long-term | Access control, backup encryption, retention periods, and data destruction |
| **Query/ORM log exposure** | Possibly verifiers or input values if logged improperly | Do not log passwords, tokens, or pepper; restrict verifier output |
| **Read-only SQL injection** | Ability to extract the credential table | Parameterized queries, least-privilege DB roles, no indiscriminate `SELECT` grants |
| **Attacker with DB write access** | Can alter hashes, profiles, reset flags, and account states | Write access controls, auditing, separation of duties, and integrity anomaly detection |
| **Auth application compromise** | Can observe passwords during requests and query the database | Runtime hardening, secret handling, logging, KMS, and authorization; the schema alone does not prevent RCE |
| **Pepper/KMS key exposure** | Adds ability to test verifiers if a dump is obtained | Keep pepper outside the database; manage access/rotation and incident response |
| **Online password guessing** | Sends many login requests, potentially exhausting KDF RAM | Rate limiting, MFA, and KDF concurrency limits; not a standalone function of the schema |

**Salt is not a secret.** A per-hash salt usually sits right inside the password hash string alongside its parameters. Anyone with the database can see it; the benefit of a salt is eliminating certain cross-hash shared optimizations, not hiding the algorithm.

**Hashing is not encryption.** Disk/database-at-rest encryption and TLS protect other channels and surfaces; they **do not replace** password hashing with a work factor. If a verifier dump is exposed, an attacker can test candidate passwords on their own hardware, free from API rate limits.

## 3. Minimum Data of a Password Verifier

The information needed to verify a password hash includes:

| Attribute | Role | Is It a Secret? |
| --- | --- | --- |
| **Algorithm / variant** | Distinguishes Argon2id, bcrypt, scrypt, PBKDF2-HMAC-SHA256… | No |
| **Format / algorithm version** | Correctly decodes legacy structures and supported variants | No |
| **Salt** | Per-hash unique random value, reused during verification | No |
| **Work factor** | Argon2id `m,t,p`; bcrypt cost; scrypt `N,r,p`; PBKDF2 iterations | No |
| **Digest / verifier output** | Derived result for verifying candidates | Not a plaintext password, but **sensitive** |
| **Input policy version** | Unicode/UTF-8/legacy preprocessing rules | No, but critical for accurate verification |
| **Pepper key ID**, if used | Selects the right off-DB secret version | Key ID is not the pepper; must be controlled |
| **Credential state/version** | Detects changes/resets or revocations while a request is in flight | Not a secret, but requires integrity protection |

Some formats like **Argon2id PHC strings** or bcrypt strings already contain the algorithm, cost, salt, and digest. **There is no need to duplicate individual fields** such as `argon2_memory`, `argon2_salt`, `argon2_hash` if the library's official parser reads everything from one standard string. However, the application may still need separate metadata **for input policies, account state, and versions for concurrency control**.

### 3.1. Two Storage Options

**Option A — self-describing verifier:** a single `verifier` column holding an Argon2id PHC or bcrypt MCF string, plus server-managed `scheme_id`/`input_policy_version`. Suitable when the library outputs a long-term supported formatted string.

**Option B — split metadata columns:** used when PBKDF2/scrypt or legacy systems **do not have a chosen standard self-describing string**. Store `algorithm`, `format_version`, `salt`, `iterations/N/r/p`, `digest`, and input policy. Requires a corresponding parser/adapter and strict constraints.

There is no single `$scrypt$...` or PBKDF2 string understood identically by every library. If you design a custom **serialized envelope**, it is a versioned data format, not a reason to write your own KDF algorithm.

## 4. Argon2id and Bcrypt Strings: How Is Data Laid Out in the Format?

### 4.1. Argon2id PHC

An illustrative string showing **structure**, not an actual hash:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<digest-base64>
```

Here `m` is typically memory in KiB, `t` is the number of passes, and `p` is parallelism. The salt and digest are encoded according to the PHC format. Libraries may store other parameters depending on version; applications should use the official parser/`verify()` instead of manually splitting with `split("$")` and reimplementing the algorithm.

When creating a new hash with `PasswordHasher.hash()`, the library typically generates a CSPRNG salt automatically and packs the cost into the verifier. At login, `PasswordHasher.verify(stored_hash, candidate)` uses the **historical salt/cost from the stored string**, without generating a new salt.

### 4.2. Bcrypt MCF

An illustrative structural form:

```text
$2b$12$<bcrypt-salt-and-digest-encoded>
```

Prefixes like `$2a$`, `$2b$`, `$2y$` reflect the variant/library history; cost is a logarithmic parameter. Many bcrypt formats are **60 ASCII characters** long. **Do not use `VARCHAR(60)` as the standard size for all algorithms**: Argon2id/PBKDF2 or other envelopes can be longer.

Note the **72-byte limit** of many bcrypt implementations: 72 bytes **is not 72 Unicode characters**; some older versions truncate input while newer ones may reject it. The schema cannot fix this issue; an appropriate `input_policy_version` and legacy verifier are required.

### 4.3. Do Not Identify an Algorithm by Length Alone

32 hex characters might be MD5, or it might be an ID or token. 64 hex characters might be a direct SHA-256 digest or other data. **Do not guess a "legacy hash" and try multiple MD5/SHA-1/SHA-256 formulas** when lacking a trusted source. For unidentified records, require verified reset/recovery or investigate system history.

## 5. Baseline PostgreSQL Schema Design: One Active Password Credential

The following example uses **PostgreSQL** and makes explicit assumptions:

- Each account has at most **one active password credential**. MFA/passkeys and sessions are stored in other tables.
- Every verifier is represented by **a structured string understood by the application's registry**. Legacy PBKDF2/scrypt can use an adapter encoding a versioned format or a separate metadata table.
- `scheme_id` is a **server** profile name, never supplied by the client.
- Password hashes are not public data; only authentication code has read permission.

### 5.1. Illustrative DDL

```sql
-- PostgreSQL: educational schema, do not apply directly to production
-- without considering migrations/permissions/workload.

CREATE TABLE accounts (
    account_id UUID PRIMARY KEY,
    login_identifier TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE password_credentials (
    account_id UUID PRIMARY KEY
        REFERENCES accounts(account_id) ON DELETE CASCADE,

    -- Self-describing verifier string or versioned internal format.
    -- COLLATE "C" prevents accidental locale comparison/normalization on this column;
    -- DO NOT use SQL comparison instead of KDF.verify().
    verifier TEXT COLLATE "C" NOT NULL,
    scheme_id TEXT NOT NULL,
    input_policy_version TEXT NOT NULL,
    pepper_key_id TEXT NULL, -- Key ID only, absolutely no pepper.

    -- Incremented when the user changes/resets the secret or the credential is replaced.
    password_secret_version BIGINT NOT NULL DEFAULT 1,
    -- Incremented when the verifier record changes, including rehash with the same password.
    hash_revision BIGINT NOT NULL DEFAULT 1,

    password_changed_at TIMESTAMPTZ NOT NULL,
    hash_updated_at TIMESTAMPTZ NOT NULL,
    must_reset_password BOOLEAN NOT NULL DEFAULT FALSE,

    CONSTRAINT pc_verifier_size
        CHECK (octet_length(verifier) BETWEEN 32 AND 1024),
    CONSTRAINT pc_scheme_nonempty
        CHECK (length(scheme_id) BETWEEN 1 AND 80),
    CONSTRAINT pc_input_policy_nonempty
        CHECK (length(input_policy_version) BETWEEN 1 AND 80),
    CONSTRAINT pc_password_secret_version_positive
        CHECK (password_secret_version >= 1),
    CONSTRAINT pc_hash_revision_positive
        CHECK (hash_revision >= 1),
    CONSTRAINT pc_hash_not_before_password
        CHECK (hash_updated_at >= password_changed_at)
);
```

The limits of **32–1024 bytes** and **80 characters** only illustrate **technical ceilings**; real and legacy formats must be measured before deciding. The timestamp constraint `hash_updated_at >= password_changed_at` is a simple assumption suitable if timestamps are recorded consistently within the same system; **imported data or clock skew may require prior migration/checking** rather than mechanical enforcement.

If the application supports SSO/passkey-only users, there may be no row in `password_credentials`. **Do not auto-generate a default password** just to populate the table. A 1–1 relationship here does not mandate that every account must have a password.

### 5.2. Why Use `TEXT` Instead of Fixed-Length Columns?

| Column Type | Pros/Cons for Password Verifiers |
| --- | --- |
| `CHAR(60)` | Has padding and fixed-length assumptions unsuitable when moving to Argon2id/PBKDF2 |
| `VARCHAR(60)` | Compatible with some bcrypt strings but insufficient for PHC or other envelopes |
| `VARCHAR(255)` | May fit some formats, but easily requires schema changes when adding metadata |
| `TEXT` + checked size constraint | Flexible, allows technical ceilings and format versioning; suitable for the example |
| `BYTEA` | Useful when storing binary output with separate metadata; requires clear parser/type handling |

In PostgreSQL, `TEXT` has no arbitrary length limit of its own; therefore use **application validation and corresponding constraints** to block abnormal data. Do not choose a 1024 ceiling if valid real formats in the system are longer.

### 5.3. Collations for Verifiers and Identifiers Differ

Verifiers must preserve **exact byte/string serialization**. Do not use a case-insensitive database collation or call `LOWER(verifier)`. Base64 characters are case-sensitive; changing one character can corrupt the hash.

Conversely, `login_identifier` may have its own normalization rules and unique key (email/username); **do not apply identifier normalization rules to transform passwords**. Do not make a mutable email the primary key of credentials: linking via a stable `account_id` ensures email changes do not require moving hashes.

## 6. With PBKDF2 or scrypt: When Should Separate Metadata Be Stored?

If a system directly calls `hashlib.pbkdf2_hmac` or `hashlib.scrypt` APIs, the library may return **digest bytes** without an accompanying common formatted string. In that case, a schema with separate metadata is easier to audit.

### 6.1. Illustrative Table for Split Legacy Fields

```sql
-- Use when legacy records genuinely have separated KDF parameters.
-- No need to create this table if the current self-describing format
-- is sufficient and has an approved official parser.
CREATE TABLE legacy_password_verifiers (
    account_id UUID PRIMARY KEY
        REFERENCES accounts(account_id) ON DELETE CASCADE,
    algorithm_id TEXT NOT NULL,
    format_version SMALLINT NOT NULL,
    salt BYTEA NOT NULL,
    derived_key BYTEA NOT NULL,
    pbkdf2_iterations INTEGER NULL,
    scrypt_n INTEGER NULL,
    scrypt_r INTEGER NULL,
    scrypt_p INTEGER NULL,
    input_policy_version TEXT NOT NULL,
    pepper_key_id TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CHECK (octet_length(salt) BETWEEN 8 AND 64),
    CHECK (octet_length(derived_key) BETWEEN 16 AND 128),
    CHECK (format_version > 0),
    CHECK (
        (algorithm_id = 'pbkdf2_hmac_sha256'
         AND pbkdf2_iterations > 0
         AND scrypt_n IS NULL AND scrypt_r IS NULL AND scrypt_p IS NULL)
        OR
        (algorithm_id = 'scrypt'
         AND pbkdf2_iterations IS NULL
         AND scrypt_n > 1 AND scrypt_r > 0 AND scrypt_p > 0)
    )
);
```

This is a **migration model**, not a requirement to create two tables holding two simultaneous active verifiers for the same account. If an application has both a legacy table and a current table, it must **explicitly define a single source of authentication truth, migration state, and read order** so it does not accidentally accept an old password after migration.

**A `iterations > 0` constraint is not enough to prevent DoS.** The application must still maintain an **allowlist of permitted historical profiles** and CPU/RAM caps before running the KDF. For scrypt, parameter `N` must also satisfy algorithmic constraints (e.g., power of two) and a memory cap; a simple SQL CHECK only prevents absurdly invalid data.

### 6.2. Do Not "Roll Your Own Password Hashing"

Designing an envelope or metadata table only decides **how to store and read a verifier**, not inventing formulas like `SHA256(salt || password)` or `SHA256(SHA256(password))`. Human-chosen passwords have uneven entropy, so ordinary fast hashes are unsuitable against offline guessing.

If choosing a new KDF, consider Argon2id when appropriate; scrypt, bcrypt, and PBKDF2 depending on environment, history, and compliance requirements. Use a **maintained library**, per-hash salt, and benchmarked work factor, rather than basing the choice on "which algorithm produces a longer digest."

## 7. Versioning Formats, Algorithms, Input Policies, and Pepper

A record might carry:

```text
account_id              = internal UUID
scheme_id               = argon2id_phc_v19
verifier                = $argon2id$v=19$m=...$...
input_policy_version    = nfc_utf8_v1
pepper_key_id           = NULL  (if pepper is not used)
password_secret_version = 3
hash_revision           = 8
password_changed_at     = timestamp when current secret was chosen
hash_updated_at         = timestamp of most recent rehash
```

**`scheme_id` and the prefix/format inside the verifier must be consistent.** If `scheme_id=argon2id_phc_v19` yet the payload starts with `$2b$`, that is conflicting data; do not try random fallbacks. The parser/adapter is chosen from the server's registry and must validate shape, version, cost, and input limits before verification.

### 7.1. Distinguishing Two Types of Versions

- **`password_secret_version`:** indicates when the secret used to prove identity was **changed, reset, or revoked**; used when deciding whether current sessions remain valid.
- **`hash_revision`:** indicates when the **verifier record** changed, including simply rehashing the same password to raise cost; used for CAS and data synchronization.

If both are merged into one field, every maintenance rehash could **unnecessarily invalidate sessions** or complicate stale-auth logic. If using a single field, the policy must be documented and its session impact explicitly tested; two fields make the model sharper.

### 7.2. Input Policies Must Not Change Silently

There is a difference between raw UTF-8 Unicode and NFC:

```python
import unicodedata

a = "\u00e9"     # U+00E9
b = "e\u0301"    # U+0065 U+0301

assert a != b
assert a.encode("utf-8") != b.encode("utf-8")
assert unicodedata.normalize("NFC", a) == unicodedata.normalize("NFC", b)
```

If a legacy hash was created from raw input, turning on NFC for all accounts can **change the set of accepted passwords**. Store `input_policy_version` and change it only according to an evaluated plan. Never automatically `trim()`, `lower()`, or strip accents from passwords as done with emails.

### 7.3. Pepper Key ID Is Not the Pepper Secret

If pepper is used, **the secret value must reside outside the password hash database**, such as in a KMS/HSM/secret manager—never stored in `pepper_key_id` or a `pepper_value` column. The key ID only helps select an authorized version. When KMS fails, do not drop the pepper or fall back to verifying with a weak formula.

## 8. Creating a New Password: What Must the Database Write Path Guarantee?

A valid registration or password change/reset flow typically:

1. Verifies authorization to perform the action and account state, MFA/step-up, or recovery token depending on context.
2. Receives the **new password** over TLS, checking size, length policy, weak/breached password blocklist, and published Unicode rules.
3. Selects an **approved target profile** (e.g., Argon2id with benchmarked `m,t,p`), never letting the client choose cost.
4. Calls the hashing library to generate a **fresh CSPRNG salt** and new verifier.
5. Writes verifier + metadata + related versions/timestamps **atomically**, handling conflicts and sessions.
6. Never writes passwords, OTPs, recovery tokens, or pepper into logs/queues/jobs.

### 8.1. Python Example Using `argon2-cffi`

```python
from argon2 import PasswordHasher

# Example profile, NOT universal parameters for all environments.
# Must benchmark CPU/RAM/latency/concurrency and evaluate security policy.
PASSWORD_HASHER = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: roughly 64 MiB per hash operation.
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

CURRENT_SCHEME = "argon2id_phc_v19"
CURRENT_INPUT_POLICY = "nfc_utf8_v1"


def prepare_new_password(password: str) -> bytes:
    # Validation/password blocklist/input bounds already ran earlier.
    # Apply the exact same UTF-8/NFC rule when creating and verifying this verifier.
    import unicodedata
    normalized = unicodedata.normalize("NFC", password)
    return normalized.encode("utf-8", "strict")


def make_password_verifier(new_password: str) -> dict[str, str]:
    prepared = prepare_new_password(new_password)
    return {
        "verifier": PASSWORD_HASHER.hash(prepared),  # Fresh salt every time.
        "scheme_id": CURRENT_SCHEME,
        "input_policy_version": CURRENT_INPUT_POLICY,
    }
```

The example above **does not prove the user is authorized to create/change a password**, nor does it perform full strength checks. A concrete password policy must be enforced, and **secrets must never be put in the database by adding a `password_plaintext` column** to aid migration.

### 8.2. No Need for a Separate `salt` Column with Standard PHC

`PasswordHasher.hash()` automatically generates a salt and embeds it into the PHC string. Adding a duplicated `salt` column copied from the verifier is usually **unnecessary** and can even cause data drift if both copies are not updated together.

If using a non-self-describing KDF API (raw PBKDF2/scrypt), it **is necessary** to store salt/cost separately or pack them into a versioned envelope; that is a different case. Whether stored in one place or several, there must be a **single source of truth** and a consistent parser.

## 9. Verifying a Password: How the Schema Helps Select the Right Historical Verifier

The login flow should read the exact **credential record for the account**, then select an adapter based on trusted metadata.

```mermaid
flowchart TD
    A["POST /login + password over TLS"] --> B["Rate limit, size check, KDF budget"]
    B --> C["Lookup account_id and password_credentials"]
    C --> D{"scheme/input policy valid?"}
    D -->|No| E["Generic error; recovery/investigation per policy"]
    D -->|Yes| F["Verify using historical format, salt, cost, and input policy"]
    F --> G{"Password match?"}
    G -->|No| H["Generic auth error; do not issue session"]
    G -->|Yes| I["Evaluate must_reset, compromise, MFA, and account state"]
    I --> J{"Rehash needed and within budget?"}
    J -->|Yes| K["Rehash with target profile, fresh salt"]
    K --> L["CAS update, do not overwrite reset/change"]
    J -->|No| M["Verify secret version is still valid"]
    L --> M
    M --> N["Create session only after completing auth policy"]
```

### 9.1. Why Not Write `WHERE password_hash = :candidate`?

Candidate is the **plaintext password** entered by the user; a password verifier is not a password to compare directly in SQL. Do not pass the candidate into a SQL query or ask the database to compute `MD5(candidate)`.

**Wrong:**

```sql
-- ANTI-PATTERN, do not use:
SELECT account_id
FROM accounts
WHERE login_identifier = :login
  AND password_hash = MD5(:candidate_password);
```

**Correct boundary:**

```sql
-- Query fetches metadata by account_id/identifier without putting password into SQL.
SELECT account_id, verifier, scheme_id, input_policy_version,
       pepper_key_id, password_secret_version, hash_revision,
       must_reset_password
FROM password_credentials
WHERE account_id = :account_id;
```

The candidate password only enters the **KDF verify library** in the authentication service. Note that queries must use true driver/ORM parameter binding, never string concatenation from input.

### 9.2. Error Responses and Account Enumeration

If a non-existent account returns an error quickly while an existing account runs Argon2id, response times may differ. For systems needing to reduce this information leak, a **dummy verify with a prepared valid hash** can be considered, though it consumes real CPU/RAM. Rate limiting and KDF concurrency must be placed **before** even the dummy verify branch.

Do not expose details like `scheme_id=legacy_bcrypt`, `must_reset_password=true`, or failed password attempt counts to unauthenticated requests. Operational error details should remain in controlled internal audits.

## 10. Rehash-on-Login: Needs Transactions and Two Version Types

Rehashing means using a **just-verified password** to create a new hash with a fresh salt/cost. It does not mean the user changed their password, because the secret they remember remains the same.

### 10.1. Dangerous Race Condition

```text
T1: Request A reads old verifier and verifies old password successfully.
T2: Request A begins Argon2id rehash.
T3: Request B resets password; writes new verifier, increments secret version.
T4: Request A finishes rehash and writes verifier for the old password.

If UPDATE only filters by account_id:
    The old password can become accepted again after reset.
```

This is why **`account_id` as primary key is not enough for a rehash write statement**. Compare-and-swap (CAS) against the read data and revision is required.

### 10.2. Conditional Update SQL

```sql
-- Only after successful verification on the read record.
-- :new_verifier must have a fresh CSPRNG salt and an approved target profile.

UPDATE password_credentials
SET verifier = :new_verifier,
    scheme_id = :new_scheme_id,
    input_policy_version = :target_input_policy_version,
    pepper_key_id = :new_pepper_key_id,
    hash_revision = hash_revision + 1,
    hash_updated_at = :now
WHERE account_id = :account_id
  AND verifier = :previous_verifier
  AND scheme_id = :previous_scheme_id
  AND hash_revision = :previous_revision
  AND password_secret_version = :observed_secret_version
  AND must_reset_password = FALSE
RETURNING hash_revision;
```

If **no rows are returned**, a change occurred or the record is no longer eligible; discard the rehash result, and do not retry with an unconditional `UPDATE account_id`. With pepper, the verifier/profile/key ID fields must be updated **in the same statement/transaction**.

**Do not automatically change `input_policy_version`** when only increasing cost if doing so alters how passwords are interpreted. Only switch normalization after evaluating compatibility. Also never modify `password_changed_at` or clear compromise/forced reset states in the rehash flow.

### 10.3. CAS Alone Is Not Enough to Issue a Session

Even when CAS fails properly, **request A verified the old password before request B's reset**. If A still issues a full session without rechecking `password_secret_version`, it may act on stale authentication proof.

Before completing login, check that the observed secret version is still active, along with account status and MFA; if the secret was changed/reset, require re-authentication per policy. Session checking and issuance must also be designed against races, such as binding sessions to the secret version and rejecting older-version sessions on sensitive actions.

## 11. Password Change/Reset Must Be Its Own Transaction, Not a Rehash

Unlike rehash, a **real password change/reset** creates a new secret and requires:

- Verifying permission to change via current password + step-up, or a high-entropy, purpose-bound, short-lived, single-use reset token.
- Generating a new verifier with a **fresh salt** and current profile.
- Updating `password_secret_version`, `hash_revision`, `password_changed_at`, and `hash_updated_at`.
- Handling forced reset/compromise states **only after verifying** the flow per policy.
- Revoking or invalidating appropriate sessions/refresh tokens/risk grants.
- Recording audits and sending notifications through appropriate channels, without containing the new password.

Example SQL **executed inside a transaction after change authorization is verified**:

```sql
BEGIN;

UPDATE password_credentials
SET verifier = :new_password_verifier,
    scheme_id = :current_scheme,
    input_policy_version = :current_input_policy,
    pepper_key_id = :pepper_key_id,
    password_secret_version = password_secret_version + 1,
    hash_revision = hash_revision + 1,
    password_changed_at = :now,
    hash_updated_at = :now,
    must_reset_password = FALSE
WHERE account_id = :account_id
  AND password_secret_version = :expected_secret_version
RETURNING password_secret_version;

-- If no row returned: ROLLBACK, handle conflict.
-- Side effects for sessions and reset-token consumption must be
-- atomic or coordinated via a reliable outbox/transaction.

COMMIT;
```

**The `expected_secret_version` condition does not replace token/reauthentication verification.** Used/expired reset tokens, requests missing MFA, or unauthorized accounts must be rejected **before updating**. For single-use tokens, marking as used and changing the password should happen within the same transaction or an equivalent mechanism preventing replay.

### 11.1. Outbox Instead of "Changed Password but Forgot to Revoke Sessions"

If a system has multiple services handling sessions/notifications, updating the password and emitting events separately can lead to a situation where the DB commit succeeds, the message bus fails, and old sessions remain active. A **transactional outbox** writes the event in the same transaction for a worker to dispatch later. However, **do not rely solely on asynchronous processing** to immediately block revoked sessions; checking `password_secret_version` in authorization/session middleware may be necessary.

## 12. MFA, Passkeys, Reset Tokens, and Sessions Do Not Share the Password Hash Column

A clean schema separates **objects with different lifecycles and security semantics**.

| Object | Suggested Storage | Notes |
| --- | --- | --- |
| Password credential | `password_credentials` | One-way verifier, salt/cost/format, state/version |
| Passkey/WebAuthn | `webauthn_credentials` | Public key, credential ID, counter/flags/metadata; do not store user private key |
| TOTP authenticator | `mfa_authenticators` with encrypted protected secret | TOTP seed is a secret **needed to compute codes**, unlike a password hash |
| Recovery codes | `recovery_codes` | Digest/HMAC of high-entropy, single-use codes per account |
| Reset tokens | `password_reset_tokens` | Store only digest of sufficient-entropy token, expiry, and used/revoked |
| Session/refresh tokens | `sessions` or token store | Secret token, TTL, revoke/version/session policy |
| Audit events | `auth_events` | Reason/status without passwords, OTPs, pepper, or tokens |

A TOTP seed cannot be verified under the same model as a password hash when the system must generate/check TOTP codes; it typically requires proper encryption/secret management. Conversely, **user passwords should never be stored in a decryptable encrypted form**.

### 12.1. Illustrative Reset Token Table

```sql
CREATE TABLE password_reset_tokens (
    token_id UUID PRIMARY KEY,
    account_id UUID NOT NULL
        REFERENCES accounts(account_id) ON DELETE CASCADE,
    token_digest BYTEA NOT NULL UNIQUE,
    purpose TEXT NOT NULL DEFAULT 'password_reset',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ NULL,
    revoked_at TIMESTAMPTZ NULL,
    CHECK (octet_length(token_digest) = 32),
    CHECK (expires_at > created_at)
);
```

This example assumes reset tokens are generated from a **high-entropy CSPRNG**, the server stores only the **SHA-256 digest** of the token, and checks single-use/expiry. Do not infer from this that **direct SHA-256 is sufficient for storing human-chosen passwords**: passwords typically have far lower entropy. Token usage must also bind `account_id` and `purpose`, and be consumed atomically in the reset flow.

### 12.2. Separating Auth Version from Session Lifetime

Cookies can be refreshed without fresh authentication. Do not treat session refresh time as `password_changed_at` or `auth_time`. When a password changes, active sessions must be handled per policy; storing the secret/version in the session helps middleware detect sessions created before the password change.

## 13. Queries, Indexes, and Scalability

Do not optimize the password hash table like an ordinary analytics table. Most requests need:

1. Looking up `accounts` by normalized identifier (properly indexed/unique per policy).
2. Looking up a `password_credentials` row by `account_id` via **primary key**.
3. Verifying in the **application service**, not running KDF operations in SQL.
4. When needed, CAS-updating a single credential record.

Do not create an index over the entire `verifier` just to "speed up password lookup." There is no valid business query to "find everyone with the same password hash": random salts ensure two users with the same password normally have different verifiers.

### 13.1. Inventory by Algorithm

To plan migrations, statistics may be needed:

```sql
-- Run by an authorized operational role,
-- returns aggregate counts only, never verifiers.
SELECT scheme_id, input_policy_version, COUNT(*) AS credential_count
FROM password_credentials
GROUP BY scheme_id, input_policy_version
ORDER BY credential_count DESC;
```

Such metadata still requires disclosure controls because it can reflect the system's security posture. For small groups that could reveal individual accounts, apply appropriate thresholds/suppression policies.

### 13.2. Should Algorithms Be Stored as an Enum?

An `ENUM` or `CHECK scheme_id IN (...)` helps prevent invalid values, but every new algorithm/profile requires a schema migration. For systems transitioning across many versions, an **application-controlled registry** and minimal data constraints can be more flexible. If using a DB enum/checklist, a **compatible schema must be deployed before new code writes new values**. Do not pick a solution based on "more column constraints equals safer" while ignoring operability.

### 13.3. Do Not Partition or Indiscriminately Store Password Verifier History

A `password_hash_history` table containing every old verifier gives anyone who obtains a dump **even more guessing targets**. If policy requires preventing password reuse, evaluate appropriate evidence storage, retention, hash scope, and associated risks; do not retain all old verifiers indefinitely by default.

**Do not delete mandatory audit history just to reduce risk**, though audits should store **minimal events/metadata** rather than passwords or full verifiers without a clear justification.

## 14. Database Permissions, Backup Protection, and Logging

### 14.1. Principle of Least Privilege

| Actor | Typical Required Permissions | Permissions to Avoid |
| --- | --- | --- |
| Auth service | Read/write verifiers scoped to service-verified accounts; CAS | `DROP TABLE`, superuser, or uncontrolled bulk reads |
| Non-auth API | Likely only `account_id`/non-sensitive profile | Reading full `verifier`/pepper key ID |
| Analytics | Approved aggregations | Dumping all hashes into a data lake or logs |
| Support | Limited support status and audit views | Viewing passwords, full hashes, reset tokens |
| DBA/backup | Necessary operational permissions, audited and controlled access | Using unencrypted backups/sharing via tickets |
| Migration job | Time-bound, planned permissions, version checks | Bypassing authorization/recovery or exporting plaintext passwords |

Isolating credentials into a separate table allows **sensible table/column permissions** and prevents ORM `SELECT *` from accidentally leaking hashes into user profile APIs. In larger systems, credentials can sit behind an owning service with network segmentation, KMS, and auditing.

### 14.2. Backups and Replicas Are Sensitive Copies

An old database dump still contains hashes at historical costs even after production has upgraded. You must:

- Encrypt backups, control who can download/restore them, log audits, and limit retention.
- Enforce policies on bringing production backups to staging: **do not copy real users' password hashes** when synthetic data can be used.
- Protect replicas, snapshots, disaster recovery, exports, and BI tools.
- Run controlled restore drills; maintain procedures to revoke access and delete backups per policy.
- Assess whether passwords must be reset if there is evidence a backup with weak hashes was exposed.

### 14.3. Never Log Verifiers or Passwords

Do not log request bodies containing passwords, credential object `repr()`, SQL bind values with verifiers, exceptions containing inputs, pepper, TOTP seeds, reset tokens, or session cookies. When debugging verifier errors, log **event ID, scheme/profile ID, error category, app version, timestamp, and minimal rule ID**; keep secrets out of logging/tracing/metrics.

## 15. Schema Migration in a Live Environment

A legacy system might only have `accounts.password_hash`. Moving to `password_credentials` should avoid data loss or forcing mass password resets.

### 15.1. Expand–Migrate–Contract Sequence

1. **Inventory:** tally legacy algorithms/formats from trusted sources, check salts/costs/input policies; do not guess 32/40/64 hex strings as specific algorithms.
2. **Expand:** add new tables/columns, constraints, and read code with legacy fallback **based on verified metadata**, without dropping old columns immediately.
3. **Backfill metadata:** move verifiers **intact**, tagging justified profile IDs; unknown records need separate tracking.
4. **Controlled dual-read:** during transition, define the source of truth and precedence. **Do not allow two different hashes to be simultaneously valid** outside documented policy.
5. **Reader before writer:** every node must verify the new format before enabling Argon2id hash creation/rehashing.
6. **Feature-flagged migration:** gradually enable writes on the new schema, using CAS, monitoring, and rollback readiness.
7. **Contract:** drop legacy columns/tables only when no accounts depend on them or verified reset/recovery paths exist.

### 15.2. Never Assign a New Cost to an Old Hash

If a PBKDF2 digest was created with 200,000 iterations, rewriting `iterations=600000` **without recomputing** breaks verification. Nor can you prepend `m=65536` to a bcrypt hash and call it Argon2id.

To rehash, you must **verify a real candidate password against the old salt/cost**, generate a new hash with a new salt/cost, and CAS update. With only the old verifier and no password, you cannot cryptographically convert it to Argon2id; use rehash-on-login or verified reset.

### 15.3. Rollback Code Must Read New Data

If new nodes already created Argon2id hashes while the rollback build only understands bcrypt, rolling back code can prevent recently registered/rehashed users from logging in. The new schema might be compatible while **written verifier formats are incompatible**.

Prepare an **old-reader/new-reader × old-hash/new-hash** matrix before rollout. Keep the old writer until all readers support the new format, then enable the writer via feature flag. Do not downgrade hashes to weak algorithms just for a quick rollback.

## 16. Common Schema Mistakes

| Anti-pattern | Why It Is Dangerous | Alternative |
| --- | --- | --- |
| `password VARCHAR(255)` storing plaintext | DB leak directly exposes passwords | Password KDF with salt/cost |
| Decryptable `encrypted_password` to resend | Key exposure exposes passwords en masse | One-way verifier; secure reset |
| `SHA256(password)` in SQL | Too fast, trivial offline guessing | Properly configured Argon2id/scrypt/bcrypt/PBKDF2 |
| Service-wide or fixed salt | Loses per-hash salt benefits | Fresh CSPRNG salt per verifier |
| `VARCHAR(60)` for all hashes | Insufficient for Argon2id/other formats | `TEXT` with appropriate validation |
| Storing hashes with case-insensitive collation | Can alter/compare verifier strings wrongly | Preserve bytes/serialization; verify via library |
| Omitting cost/format | Cannot verify legacy hashes | Versioned PHC/MCF or metadata |
| Writing pepper next to hash | DB dump leaks both verifier and protective secret | Pepper in separate KMS/HSM |
| Permanent `is_mfa_verified` column on user | Mixes session/MFA state with credential | Time-bound MFA event/session/step-up policy |
| Storing plaintext reset tokens | DB leak allows using unexpired tokens | High-entropy token digest, TTL, single-use |
| `SELECT *` returning hash in profile API | Unnecessary verifier exposure | Separate table/role, explicit DTO fields |
| Updating hash solely by `account_id` | Rehash can overwrite new password | CAS by version/revision/old hash |
| Rehash modifying `password_changed_at` | Corrupts expiration/audit history | Distinguish `hash_updated_at` |
| Indiscriminately accepting hashes in both old and new tables | Can keep revoked passwords valid | Single source of truth; stateful migration |
| Dropping legacy column before all accounts migrate | Locks out users | Reader-first/writer-later, recovery |
| Raising cost by editing the number in the hash | Verifier no longer matches | Rehash from verified password |
| Relying solely on DB `CHECK` against KDF DoS | High costs can still be parsed/executed | Profile allowlist + KDF quota before verify |

## 17. Test Suite for Password Hash Schemas

| ID | Scenario | Expected Result |
| --- | --- | --- |
| DB-01 | Create new account/password | No plaintext stored; Argon2id verifier has proper salt/cost |
| DB-02 | Two accounts with same password | Hashes normally differ due to independent salts |
| DB-03 | Verify correct password | Uses historical salt/cost; does not generate new salt on verify |
| DB-04 | Verify wrong password | No session issued / no rehash |
| DB-05 | Hash longer than 60 characters | Schema stores intact, no truncation |
| DB-06 | Legacy PHC/bcrypt format | Reads approved format and profile accurately |
| DB-07 | Old PBKDF2 iterations or scrypt `N/r/p` | Adapter verifies per historical metadata |
| DB-08 | Algorithm metadata contradicts payload | Safely rejects, no weak fallback |
| DB-09 | Malformed or oversized hash | Validation fails without causing KDF DoS |
| DB-10 | Abnormally huge Argon2id cost | Does not invoke KDF before checking profile/ceiling |
| DB-11 | Bcrypt Unicode password over 72 bytes | Follows legacy policy/version, no silent truncation for new hashes |
| DB-12 | Password with NFC/decomposed/whitespace | Follows exact `input_policy_version` |
| DB-13 | Pepper version with active KMS | Selects right key from metadata, no secret stored in DB |
| DB-14 | KMS unavailable | Does not bypass pepper or grant login |
| DB-15 | Successful rehash | `hash_revision` increments, `password_changed_at` unchanged |
| DB-16 | Rehash concurrent with password reset | CAS does not overwrite new hash |
| DB-17 | Password reset completes before session issued | Session not based on stale secret version |
| DB-18 | Valid password change | Increments secret version and hash revision; revokes appropriate sessions |
| DB-19 | Reset token used twice concurrently | At most one accepted |
| DB-20 | Expired or wrong-purpose reset token | Password not changed |
| DB-21 | SSO/passkey-only account | No dummy password credential row needed |
| DB-22 | Lost MFA and password reset | Does not automatically remove MFA; separate recovery |
| DB-23 | User profile API | Does not return unnecessary password hash/pepper metadata |
| DB-24 | Support/analytics role | Cannot bulk-read verifiers without authorization |
| DB-25 | Query logs and exceptions | Do not log passwords, OTPs, verifiers, pepper, or tokens |
| DB-26 | Backup/restore | Encrypted/access-controlled and still verifies legacy hashes per policy |
| DB-27 | Migration dual-read | Does not simultaneously accept revoked old passwords |
| DB-28 | Old reader receives new hash during rolling deploy | Reader already compatible or new writer still off |
| DB-29 | Rollback after rehash | Rollback build still reads written format |
| DB-30 | Inventory query | Returns aggregates only, does not export individual verifiers |
| DB-31 | Bot sends many login requests | Rate limiting and KDF concurrency limits enforced |
| DB-32 | Non-existent account | Response does not reveal status via obvious body/status/timing |
| DB-33 | Two concurrent create/change password commands | Versioning/transaction preserves a single valid secret |
| DB-34 | Schema CHECK mismatches old imported data | Migration detects it, does not drop data or silently truncate hashes |
| DB-35 | Weak breached password gets rehashed | Do not treat rehash as compromise remediation; forced change/recovery per policy |

### 17.1. Argon2id and Salt Round-Trip Test

```python
def test_schema_verifier_roundtrip():
    password = "Synthetic-passphrase-not-used-anywhere!🔒"
    first = make_password_verifier(password)
    second = make_password_verifier(password)

    assert first["scheme_id"] == "argon2id_phc_v19"
    assert first["verifier"] != second["verifier"]

    prepared = prepare_new_password(password)
    assert PASSWORD_HASHER.verify(first["verifier"], prepared)
    assert PASSWORD_HASHER.verify(second["verifier"], prepared)
```

This test validates the **illustrative KDF function itself**, without proving DDL, transactions, and access controls work. Integration suites must run against a staging/simulated DB, restricted user roles, multiple application versions, and **synthetic password** fixtures created from historical libraries.

### 17.2. CAS and Stale Authentication Test

```text
Given:
  account_id = A
  password_secret_version = 7
  hash_revision = 20

Request X reads record revision 20, verifies OLD password.
Request Y resets password, increments secret_version = 8,
  revision = 21, stores NEW verifier.
Request X sends CAS with version 7, revision 20.

Expected:
  X's CAS updates 0 rows.
  New password remains valid, old password is not restored.
  Request X must not receive a session from version 7 proof.
```

### 17.3. Testing Access Control Principles

Execute tests using **dedicated roles on synthetic data**, confirming support/analytics roles cannot `SELECT verifier`, while the auth service only holds necessary privileges; test backup/restore scenarios and verify logs contain no sensitive values. Never put real user passwords/hashes in fixture files or CI logs.

## 18. Case Study: `VARCHAR(60)` Column and Rehash Breaking Accounts

A legacy service has this schema:

```sql
-- ANTI-PATTERN:
CREATE TABLE users (
    id UUID PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash VARCHAR(60) NOT NULL,
    password_changed_at TIMESTAMPTZ
);
```

The development team wants to upgrade from bcrypt to Argon2id with this snippet:

```python
# ANTI-PATTERN — do not use in production.
if bcrypt_verify(account.password_hash, candidate_password):
    new_hash = argon2_hasher.hash(candidate_password)
    save_user_password_hash(account.id, new_hash)
    account.password_changed_at = now
    return create_full_session(account)
```

The system suffers from four issues:

1. **The schema holds at most 60 characters**, insufficient to store many full Argon2id strings; the DB may reject writes or an application layer may truncate/corrupt data.
2. **No algorithm/input policy/version**, making it impossible to reliably distinguish new and old verifiers by guessing length alone.
3. **No CAS:** a rehash request can overwrite a new password from a concurrent reset.
4. **Updating `password_changed_at` on rehash** corrupts the user's password selection history; furthermore, `create_full_session` may bypass MFA and account state checks.

### 18.1. Ordered Remediation Plan

**Step A — Expand schema:** add the `password_credentials` table with `verifier TEXT`, profile/input policy, secret version, and hash revision; test migration and compatible reads from the old bcrypt column.

**Step B — Reader before writer:** deploy code verifying legacy bcrypt and the new Argon2id profile through a controlled registry; do not enable Argon2id writes while old nodes still cannot read it.

**Step C — Safe rehash:** after successful bcrypt verification and appropriate account policy checks, hash with Argon2id using a fresh salt, CAS by version, and preserve `password_changed_at`.

**Step D — Block stale sessions:** if the password secret version changed during verification, the stale login result must not create a session. MFA/step-up remains mandatory.

**Step E — Operations:** monitor login errors, cost, CPU/RAM, rehash conflicts, and legacy account counts; ensure backups/rollbacks can read written formats; finally remove the old column.

### Analysis Questions

1. Why does a 60-character bcrypt verifier not justify using `VARCHAR(60)` for all algorithms?
2. Why must `scheme_id` match the hash prefix and never be client-selected?
3. Why does salt not need secret storage, whereas pepper should not live in the database?
4. What is the difference between `password_secret_version` and `hash_revision`?
5. CAS prevents rehash from overwriting a password reset, so why is it still necessary to recheck the version before issuing a session?
6. Should rehashing the same password update `password_changed_at`?
7. If a system has legacy PBKDF2/scrypt, what data must be retained for accurate verification?
8. Why should reset tokens not be stored in plaintext, and why should fast SHA-256 not be used directly to store passwords?
9. What risk can an old backup continue to pose even after production has upgraded to Argon2id?
10. During a rolling deployment, why is "reader first, writer later" necessary?

## 19. Implementation Checklist and Summary

- [ ] Database **does not store plaintext passwords or decryptable encryption** for ordinary login.
- [ ] Password verifiers use Argon2id/scrypt/bcrypt/PBKDF2 per approved profile, with unique CSPRNG salts and benchmarked work factors.
- [ ] Schema stores full format/algorithm, salt, cost, output, or self-describing string; never assigns a new cost to an old verifier.
- [ ] Hash column is not arbitrarily capped at 60 characters and does not use a collation that alters strings.
- [ ] `input_policy_version` is present to handle Unicode/UTF-8 and legacy records consistently.
- [ ] Pepper secrets remain outside the DB; the DB holds only key IDs/versions when needed.
- [ ] `password_changed_at` is distinguished from `hash_updated_at`.
- [ ] Secret version (change/reset) is distinguished from record revision (rehash/CAS).
- [ ] Clients cannot choose verifier, cost, normalization, or alter forced-reset flags.
- [ ] Rehash runs only from a **verified** password, with fresh salt, approved target profile, and CAS update.
- [ ] Password change/reset uses transactions, single-use tokens, credential versions, and session handling per policy.
- [ ] MFA, WebAuthn, recovery tokens, and sessions have separate schemas/lifecycles, not merged into timeless flags.
- [ ] Login queries by account ID and runs KDF verification in the auth service, never comparing plaintext or MD5 in SQL.
- [ ] Rate limiting, KDF cost controls, and anti-enumeration error messages are enforced.
- [ ] Least-privilege roles separate auth service, analytics, and support; no verifiers or secrets are logged.
- [ ] Backups/replicas/snapshots are encrypted, access-restricted, and governed by retention.
- [ ] Migrations follow expand–migrate–contract; reader before writer; rollbacks can read written formats.
- [ ] Synthetic fixtures and tests cover legacy PBKDF2/scrypt/bcrypt/Argon2id, Unicode, CAS, and system failures.
- [ ] Migration stats come from aggregate metadata without exporting individual hashes/passwords.
- [ ] Upon evidence of password exposure, execute change/reset and session handling; **rehashing the same secret is insufficient**.

**Key takeaway:** a solid **password hash storage schema** stores a one-way verifier and enough metadata to verify historical hashes without knowing the original password; separates secret/version/revision to support **contention-free rehashes and password resets**; keeps MFA, sessions, and recovery tokens in tables matching their lifecycles; and protects data through least privilege, safe backups/logging, and tested migrations. The schema is only the foundation: offline guessing defense still depends on **password policy, Argon2id/scrypt/bcrypt/PBKDF2, per-hash salts, and work factors**, while online defense requires rate limiting, MFA, and session management.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — algorithms, salts, work factors, pepper, and hash upgrades.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — password verification, error messages, MFA, and rate limiting.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reset tokens, single-use semantics, and recovery flows.
- OWASP, [Database Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html) — access control, data access protection, and sensitive information management.
- OWASP, [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — pepper/KMS/HSM management and secret lifecycles.
- PostgreSQL, [Data Types](https://www.postgresql.org/docs/current/datatype.html), [Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html), and [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) — column types, constraints, and concurrent updates.
- Python, [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html) — hash, verify, salt/cost, and rehash.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106.html) — Argon2id, parameters, and cost model.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914.html) — scrypt and `N,r,p` metadata.
- RFC 8018, [PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018.html) — PBKDF2.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secret requirements and authentication per applicable version.
