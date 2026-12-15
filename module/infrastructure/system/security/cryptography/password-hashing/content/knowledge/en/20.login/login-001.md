# Reading Password Hashes in a Secure Login Flow

## 1. What does "reading a password hash" actually do?

In the **Login** chapter, the **"Reading Password Hashes"** lesson focuses on a very specific step of password authentication: **after receiving an account identifier, the authentication service retrieves the exact stored password hash record to verify the password the user just entered**.

At this step, the system **does not read back the original password**: password hashing is a one-way mechanism. The data read from the credential store is the password KDF output along with the information needed for verification, typically including the algorithm, version, salt, and cost. The hash is kept on the server side and passed into **a trusted library's verifier**, never returned to the browser.

This is part of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, aimed at storing and verifying passwords securely against offline guessing threats; distinguishing password hashing from general encryption; comparing **Argon2id, bcrypt, scrypt, and PBKDF2**; and practicing salt, work factor, hash upgrades, and login flow protection.

After this lesson, you will be able to:

- Describe where reading the password hash fits in the entire login pipeline.
- Design a credential query that targets **the right account, uses parameterized queries, enforces least privilege, and does not leak data**.
- Distinguish **self-describing hash strings** from schemas with separate algorithm/salt/cost/digest columns.
- Validate the scheme, format, parameters, and compatibility before invoking the password KDF.
- Handle non-existent accounts, locked accounts, corrupted hashes, DB errors, and concurrent credential changes.
- Connect the hash-reading step with verification, MFA, session management, and rehashing after a successful login.
- Perform security testing and system observability **without logging passwords or full hashes**.

## 2. The full login flow: where does the password hash live?

A password login can be modeled as follows:

```mermaid
flowchart TD
    A["Client sends identifier + password over TLS"]
    B["Validate request and anti-abuse policy"]
    C["Normalize identifier per policy"]
    D["Read credential for the exact account"]
    E{"Record retrieved?"}
    F["Use precomputed dummy hash if appropriate"]
    G["Validate scheme, cost, salt, and hash structure"]
    H["Verify candidate password using password KDF"]
    I{"Password matches and account valid?"}
    J["Perform MFA / risk checks"]
    K["Create secure session and consider rehashing"]
    L["Generic failure response / controlled throttling"]
    A --> B --> C --> D --> E
    E -- "No account found" --> F --> G
    E -- "Record found" --> G
    G --> H --> I
    I -- "No" --> L
    I -- "Yes" --> J --> K
```

The diagram is an **architectural model**, not a single mandatory order for every system. For example, a system may need to acquire a slot from a KDF pool before lookup or after checking some metadata. The goal is to ensure hash reading, verification, and session issuance follow proper responsibility boundaries.

**Key takeaway:** reading a credential **does not prove the user knows the password**. It only retrieves the data required for verification. Access may only be granted after a valid `verify` result and completion of additional factors.

### 2.1. What gets read?

Depending on the scheme and framework, a record may contain:

```text
account_id          = internal identifier
login_key           = normalized lookup key
password_hash       = encoded hash or opaque credential string
credential_version  = version for safe conditional update
account_status      = active / disabled / recovery-required / ...
```

If the hash string does not self-contain the full algorithm and parameters, separate fields may be required such as `algorithm`, `iterations`, `N/r/p`, `salt`, `digest`, `pepper_key_version` (if pepper is used under a designed scheme). These fields must belong together to **one exact credential**.

**Do not read plaintext passwords:** there is no standard password hash decryption operation to recover a stored password. If a system can "read a password" from a DB column, that is a signal requiring serious investigation because that column may contain plaintext or a reversible encryption form.

### 2.2. Who is allowed to read password hashes?

Only the **authentication service** and authorized, audited security administration processes should be permitted to read credential material. A hash is not a secret equivalent to a plaintext password, yet it remains **sensitive data**: if stolen, an adversary can run offline guessing on dedicated hardware.

Do not grant password hash read access to the frontend, BI reports, default support tools, user profile APIs, or behavioral analytics systems. Even administrative accounts authorized to view user information do not necessarily need to read hashes.

## 3. Designing the password hash storage schema

### 3.1. Self-describing strings vs. separate metadata

Two common design approaches:

| Storage approach | Logical example | Advantages | Caveats |
|---|---|---|---|
| **Self-describing hash string** | `$argon2id$...` or `$2b$...` | Typically carries version, cost, salt, and digest in one value; library verifies directly | Must validate parser, cost limits, and compatibility |
| **Multiple versioned columns** | `scheme`, `iterations`, `salt`, `digest` | Easy to manage some PBKDF2/scrypt formats depending on framework | Must never mix fields from different versions or different accounts |
| **Framework-managed scheme** | A string/record with its own prefix and serialization rules | Reduces custom code | Must understand how the library reads the format and maintain cross-version compatibility |

Example **Argon2id PHC** structure (syntax illustration only; values inside `<...>` are not valid hashes):

```text
$argon2id$v=19$m=65536,t=3,p=1$<encoded-salt>$<encoded-digest>
```

In this format, `m` is typically memory cost (KiB), `t` is time cost, `p` is parallelism, and salt and digest are encoded. When reading, **do not extract only the trailing digest** and discard metadata: the verifier needs every component to recompute accurately.

A bcrypt string may start with `$2b$...` and carry cost plus salt/digest in bcrypt's format. Formats `$2a$`, `$2y$`, or other variants require corresponding compatibility support in the library.

For **scrypt** or **PBKDF2**, serialization depends on the library/framework. Do not assume every record has a prefix understood by every library. If managed manually, store the complete profile, version, salt, digest, and PRF/HMAC algorithm (for PBKDF2).

### 3.2. An illustrative SQL schema

```sql
-- Design illustration only; not a production-ready migration.
CREATE TABLE user_credentials (
    user_id            BIGINT PRIMARY KEY,
    login_key          VARCHAR(320) NOT NULL UNIQUE,
    password_hash      TEXT NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    account_status     VARCHAR(32) NOT NULL DEFAULT 'active',
    updated_at         TIMESTAMP NOT NULL
);
```

With this design, `password_hash` holds a **self-describing string** from an appropriate library. For multi-column schemas, corresponding constraints and a consistent reading mechanism are required.

The `login_key` length and table constraints are **examples only**, not a substitute for an actual identifier policy; databases and email/username formats have different rules. Do not assume `login_key` is always an email or must always be fully lowercased.

### 3.3. What is `credential_version` used for?

`credential_version` is not `argon2id version`. It is an **application record** version number, typically incremented on password change or credential update. It enables:

- Knowing whether the record changed since login began.
- Performing **compare-and-swap** during rehashing, preventing overwriting a concurrent password change.
- Safely tracking migration progress without relying on the raw hash string.

Some systems use the old hash value for conditional updates instead of a version. An explicit version usually helps decouple application logic from password hash representation.

## 4. Querying the right account using a normalized identifier

### 4.1. Normalization does not mean altering the password

Typically, a system can normalize the **lookup identifier** (login key) according to a rule agreed upon at registration. However, **you should not arbitrarily normalize or trim passwords** just because the login key is normalized. These are two different types of data with two different policies.

For example, with a username type that the system **has defined** as case-insensitive, a canonical `login_key` can be stored and used for lookup. For email, Unicode, or other identity providers, rules must be defined by product policy to avoid duplicates or incorrect account merges.

Crucially: **the rules for constructing the login key at registration, identifier change, and login must be identical**.

### 4.2. Use parameterized queries, never SQL concatenation

Query example:

```sql
SELECT
    user_id,
    password_hash,
    credential_version,
    account_status
FROM user_credentials
WHERE login_key = :login_key
LIMIT 1;
```

`:login_key` is a bound parameter passed by the DB driver. Never construct SQL by concatenating user input directly.

```python
# BAD PSEUDOCODE — SQL injection risk
sql = "SELECT password_hash FROM user_credentials WHERE login_key = '" \
      + login_key + "'"
```

```python
# DB-API example with SQLite for illustration.
# In PostgreSQL/MySQL, placeholder syntax depends on the driver.
row = conn.execute(
    """
    SELECT user_id, password_hash, credential_version, account_status
    FROM user_credentials
    WHERE login_key = ?
    LIMIT 1
    """,
    (login_key,),
).fetchone()
```

**Do not use `SELECT *`** if the endpoint only needs authentication fields. Restricting retrieved columns reduces exposure surface in memory, ORM objects, and telemetry. Avoid returning hashes in JSON, GraphQL, user profiles, or response headers.

### 4.3. Checking tenant and identity store scope

In multi-tenant systems, `login_key` may only be unique **within a single tenant**, not across the entire platform. In that case, the query must bind `tenant_id` (or identity store ID) obtained from a **verified context**, not arbitrary client input.

Logical example:

```sql
SELECT user_id, password_hash, credential_version, account_status
FROM user_credentials
WHERE tenant_id = :trusted_tenant_id
  AND login_key = :login_key
LIMIT 1;
```

If the schema can hold multiple credentials or authentication methods per account, you must also select **the active password credential record**. Do not mistakenly retrieve hashes of API tokens, recovery codes, historical old passwords, or another account.

## 5. Access control: hashes must not leave the authentication boundary

### 5.1. Principle of least privilege

The service should use an identity/DB role with only the required permissions:

- Read the credential columns needed for verification.
- Update credentials only through controlled registration, password change, reset, or rehash flows.
- Do not grant permissions to list or bulk-export all hashes to unrelated services.
- Protect backups, snapshots, data warehouses, staging copies, and DB logs according to their sensitivity level.
- Monitor and audit unusual access patterns, especially **bulk reads**.

In some architectures, credential write privileges are separated from read/verify processes. If the login service needs to rehash, it can call a controlled writer component rather than granting unrestricted update permissions to every process.

### 5.2. Protecting data in transit and at rest

Client-to-service connections require TLS; Auth-service-to-DB connections also require protection appropriate to the environment, even on internal networks. Encryption at rest, infrastructure access control, and secret management serve as defense-in-depth layers.

**Database encryption at rest does not replace a password KDF**: if the DB and decryption keys are compromised, or the application already decrypts data on read, an attacker can still obtain hashes and run offline guessing.

**Do not leak hashes into logging systems** via indirect channels such as SQL debug logs, ORM object dumps, trace tags, exception messages, APM breadcrumbs, error reports, or test snapshots.

### 5.3. Should password hashes be cached?

Caching credentials sometimes reduces DB latency, but it creates **additional copies of sensitive data** and increases complexity when users change passwords, disable accounts, or revoke sessions.

If the architecture uses a cache, it must define:

- Only the authentication component has access to the cache.
- Encryption, network isolation, TTL, eviction policy, and data minimization.
- Invalidation mechanisms when credentials or account status change.
- Never cache password hashes in browser-side caches or public CDNs.
- When cache is out of sync with the DB, **never verify against a superseded hash** or grant access outside policy.

For many systems, an indexed DB query with an adequately sized connection pool is simpler than caching password hashes.

## 6. Reading a record does not mean trusting all metadata

A self-describing password hash string can provide the **original algorithm and cost** for the verifier to operate. However, a record may be corrupted, use an unsupported legacy format, or have been tampered with.

Before running the KDF, validate:

1. **Scheme/variant:** on the supported allowlist, never arbitrarily chosen by the request.
2. **Version:** do the parser and verifier understand this format?
3. **Cost:** within the allowed profile set, including approved legacy profiles.
4. **Sizes:** hash string, salt, and digest within reasonable bounds to prevent abnormal allocations.
5. **Encoding:** can the data be parsed by the library's standard parser?
6. **Account boundaries:** does the record match the expected account, tenant, credential version, and auth method?
7. **Resources:** has the request been granted a KDF slot without exceeding CPU/RAM budgets?

### 6.1. Do not trust excessive cost just because it is in the DB

For example, an Argon2id PHC string can contain `m` (memory cost), `t` (time cost), and `p` (parallelism). If these fields are excessively large relative to the server, calling verify immediately can trigger abnormal memory, CPU, or time consumption.

Scrypt with `N/r/p` or PBKDF2 with huge iteration counts carry similar risks. Use a **policy-driven parser/allowlist** to decide which profiles are permitted to execute; never let clients dictate KDF configurations.

**At the same time, do not block all legacy hashes simply because their cost differs from the new policy.** During upgrades, keep a safe verification path for approved legacy profiles or provide a password reset flow.

### 6.2. Do not infer the verifier from hex length

A 32-character hex string could be MD5, an NT hash, or other data. It is not sufficient to select a verifier. Likewise, a recognizable prefix does not prove a record is valid.

Store or determine the algorithm based on **trusted metadata and verified library formats**. Never implement "try SHA-1, if mismatch try MD5, if still mismatch try bcrypt" based on user input; that is a downgrade path prone to confusion and expanded attack surface.

### 6.3. Distinguishing read failure from password mismatch

- **Not found:** no active account/credential corresponds to the login key.
- **Malformed credential:** record exists, but hash is missing fields, has invalid encoding, or fails format checks.
- **Unsupported scheme:** record uses an algorithm/version outside the allowed policy.
- **Resource policy failure:** cost exceeds safety bounds.
- **Database failure:** timeout, lost connection, or query error.
- **Password mismatch:** **after** the verifier successfully computes on a valid record and confirms the password does not match.

These states should be classified **in internal telemetry**. To public clients, messages must avoid revealing account existence or credential details; **never** turn a DB, parse, or KDF error into "login succeeded".

## 7. From the retrieved password hash to correct verification

When creating a new hash, the library generates a fresh random salt and uses the current cost. When verifying a **stored hash**, the system must reuse the **salt and cost in that record** with the newly entered password.

Conceptually:

```text
stored = read_credential(account)
candidate_digest = KDF(
    password_entered,
    stored.salt,
    stored.algorithm,
    stored.cost,
)
password_matches = safe_compare(candidate_digest, stored.digest)
```

In production, **prefer the library's `verify` API** rather than manually parsing or comparing bytes for Argon2id/bcrypt.

| Algorithm | Data to read | Appropriate verification method |
|---|---|---|
| **Argon2id** | PHC string containing variant/version/m/t/p/salt/digest | `PasswordHasher.verify(stored_hash, password)` in an appropriate library |
| **bcrypt** | String containing variant/cost/salt/digest | `bcrypt.checkpw(password_bytes, stored_hash_bytes)` or a tested wrapper |
| **scrypt** | N/r/p, salt, derived key, version/scheme | Use framework verifier or re-derive from validated metadata and compare digest safely |
| **PBKDF2** | PRF/HMAC, iterations, salt, digest, version | Use framework verifier or `pbkdf2_hmac` with stored cost/salt, `compare_digest` for digest bytes |

Salt is normally **not secret**. The library reads it directly from the hash string. Do not generate a new salt during verification, as that will produce a different digest.

### 7.1. Bcrypt and long UTF-8 passwords

Many bcrypt implementations have a **72-byte** input limit, not 72 characters. Older versions silently truncate, while newer ones raise an error. When reading legacy hashes, you must know the **encoding policy and library used at creation time**; if the legacy verifier only checked the first 72 bytes, a match **does not prove the original long suffix**. Migrating to a KDF without silent truncation requires a password change path or appropriate additional verification, rather than trusting unchecked bytes.

### 7.2. Pepper (if used) is not stored like salt

If a credential scheme uses a pepper, the pepper secret must be kept **outside the hash store**, such as in a key management service. The record may carry a **key version** but must not contain the pepper key itself. During verification, the application must apply the exact designed scheme, manage incidents/rotation, and preserve version compatibility. Never arbitrarily add/remove pepper or concatenate strings in an unvetted way.

## 8. SQL and Python example: fetching the hash server-side and verifying with Argon2id

The example below simulates an **in-memory** SQLite credential store and the `argon2-cffi` API. It only returns the result of the **password verification step**, without issuing sessions or bypassing MFA. A real product needs DB/pool connections, anti-abuse, error handling, KDF workers, MFA, and full account policies.

Key points illustrated:

- The identifier is already converted into a `login_key` per policy.
- DB queries use **placeholders**, never SQL concatenation.
- Only verification-related fields are selected.
- The hash stays inside the service and is never included in responses/logs.
- Missing-account hashes are substituted with a **precomputed dummy hash** to reduce work disparity.
- PHC strings are length-bounded and **checked against allowed profiles** before verification.
- A positive password verification result **does not automatically mean full account authentication**.

```python
import sqlite3
from argon2 import PasswordHasher, extract_parameters
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

# API illustration only. Production must use an approved, benchmarked profile.
MEMORY_KIB = 32 * 1024
TIME_COST = 2
PARALLELISM = 1

hasher = PasswordHasher(
    time_cost=TIME_COST,
    memory_cost=MEMORY_KIB,
    parallelism=PARALLELISM,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

# Precompute at service startup, not on every non-existent user request.
DUMMY_HASH = hasher.hash("dummy-password-not-a-real-account")

QUERY = """
SELECT user_id, password_hash, credential_version, account_status
FROM user_credentials
WHERE login_key = ?
LIMIT 1
"""

def supported_profile(encoded_hash: str) -> bool:
    # Bound input before the parser performs work.
    if not isinstance(encoded_hash, str):
        return False
    if len(encoded_hash) > 512 or not encoded_hash.startswith("$argon2id$"):
        return False

    try:
        params = extract_parameters(encoded_hash)
    except (InvalidHashError, ValueError, TypeError):
        return False

    # Example allows only one profile. Real projects may maintain
    # an allowlist of approved legacy profiles.
    return (
        params.type == Type.ID
        and params.version == 19
        and params.memory_cost == MEMORY_KIB
        and params.time_cost == TIME_COST
        and params.parallelism == PARALLELISM
        and params.salt_len == 16
        and params.hash_len == 32
    )

def verify_password_step(conn, login_key: str, password: str) -> bool:
    # Password step only. Do not issue sessions in this function.
    if not isinstance(login_key, str) or not isinstance(password, str):
        return False
    if len(login_key) > 320 or len(password.encode("utf-8")) > 2048:
        return False

    # DB errors should be safely propagated to the service layer, not swallowed as mismatch.
    row = conn.execute(QUERY, (login_key,)).fetchone()

    # Avoid letting missing accounts skip the password KDF completely.
    encoded_hash = row["password_hash"] if row is not None else DUMMY_HASH

    if not supported_profile(encoded_hash):
        # Malformed record is a data error, not a successful verification.
        return False

    try:
        matched = hasher.verify(encoded_hash, password)
    except VerifyMismatchError:
        matched = False
    except (InvalidHashError, VerificationError):
        # Production: emit safe technical telemetry at the service layer.
        return False

    # Even if password accidentally matches dummy, never authorize a fake user.
    if row is None or not matched:
        return False
    if row["account_status"] != "active":
        return False

    # Password step passed. Caller must still perform MFA/risk/session.
    return True


conn = sqlite3.connect(":memory:")
conn.row_factory = sqlite3.Row
conn.execute("""
CREATE TABLE user_credentials (
    user_id INTEGER PRIMARY KEY,
    login_key TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    credential_version INTEGER NOT NULL,
    account_status TEXT NOT NULL
)
""")

example_hash = hasher.hash("password-chi-la-vi-du")
conn.execute(
    "INSERT INTO user_credentials VALUES (?, ?, ?, ?, ?)",
    (101, "demo-account", example_hash, 1, "active"),
)
conn.commit()

assert verify_password_step(conn, "demo-account", "password-chi-la-vi-du")
assert not verify_password_step(conn, "demo-account", "sai-mat-khau")
assert not verify_password_step(conn, "khong-ton-tai", "password-chi-la-vi-du")
conn.close()
```

### 8.1. Scope and limitations of the sample code

This is an **educational example** with a single profile, not a complete authentication library. A real service needs:

- **Consistent login key normalization** across registration and login; the example uses a pre-normalized `demo-account`.
- A DB connection pool, timeouts, bounded retries, and transaction policies appropriate for the DB engine.
- **Do not classify record errors as "wrong password" in telemetry**: distinguish internal causes while returning a safe public response.
- Execute the KDF inside a **worker pool** with proper concurrency and memory limits. Dummy hashes also consume CPU/RAM.
- Support **approved legacy profiles** if the system has older cost records; never replace the allowlist with "accept any parameters".
- Complete account policy, MFA, session management, risk checks, and recovery policy.
- A rehash step after successful verification if the record uses parameters needing an upgrade.
- Handle concurrent credential changes while the request is in flight, especially before granting access.
- Never treat `return True` from the password step function as complete login authorization.

**Specifically regarding DB errors:** in the sample code, exceptions from `conn.execute` propagate to the caller to be handled as a controlled service error rather than a wrong password. In production, never expose stack traces or queries containing sensitive data in HTTP responses.

### 8.2. Why not run the KDF immediately after finding a hash?

If a `password_hash` record is invalid, simply retrieving a string does not make it safe to pass straight into the library. With Argon2id, an out-of-policy `memory_cost` can trigger RAM pressure; with scrypt, `N/r/p` can cause memory errors; with PBKDF2, huge iteration counts cause CPU exhaustion.

Therefore, validation and admission control must occur **before** consuming heavy resources. Checking with a standard parser and profile allowlist is part of the transition from **reading** to **verifying**.

## 9. Non-existent accounts and preventing user enumeration

If the application returns immediately when `login_key` is not found, while real accounts must run expensive Argon2id/scrypt/bcrypt/PBKDF2, response times can differ noticeably. Adversaries can exploit this signal to guess **account existence**, even when response bodies are identical.

One design approach is using a **precomputed dummy hash**, sending the "not found" branch through a comparably expensive verification. However:

- The dummy hash must be precomputed with a clear scheme/cost; never generate a fresh `hash(password)` on every non-existent user request.
- No dummy verification may ever let a non-existent account log in, even if the candidate happens to match the dummy value.
- DB lookup latency (hit/miss), caches, legacy hashes, account status, MFA, and infrastructure can still differ.
- Dummy KDFs **increase load** when bots probe many non-existent usernames, so requests must pass anti-abuse and concurrency limits first.
- Evaluate alongside generic error messages, status/headers/body, and password reset flows.

**Do not treat a dummy hash as proof that the entire endpoint is constant-time.** The goal is to reduce an observable leakage channel under your threat model; you must test with synthetic requests across multiple states.

### 9.1. Disabled accounts or accounts with MFA

Do not use account status to leak sensitive information before authorization checks. For instance, on a public login screen, displaying "this administrator account is locked" leaks unnecessary details.

Conversely, never issue a session solely because the password matched: if the account is ineligible, MFA is incomplete, or risk requires step-up, policy must still be enforced. User messages must balance **avoiding account enumeration** and **safe recovery UX**.

## 10. Hash read correctly, but the account changed password concurrently?

### 10.1. A record is a snapshot at query time

Suppose request A starts a login and reads `credential_version=7`. While the KDF is running, the user completes a password change in request B, bumping the version to 8.

If A still issues a session based on the old password, the outcome may violate desired policy (for example, password changes are expected to **immediately invalidate authentication with the old password**). Handling depends on the system's account/session design.

Mechanisms to consider:

- Re-read or re-check version/account status before issuing a session when policy requires it.
- Bind sessions to an authentication epoch/version so the system can revoke them after credential changes.
- When rehashing, perform a **conditional update** to avoid overwriting newer credentials.
- Choose an appropriate transaction or optimistic concurrency model; do not hold a long DB transaction open across an expensive KDF without good reason.

### 10.2. Compare-and-swap example during rehashing

After the user is **validly verified** and policy permits rehashing, use the newly entered password to generate a **new hash with a new salt**, then write conditionally:

```sql
-- Example: update only if the credential did not change during login.
UPDATE user_credentials
SET password_hash = :new_hash,
    credential_version = credential_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND credential_version = :old_credential_version;
```

The application must check **the affected row count**. If it is 0, the record changed or is no longer valid; do not blindly overwrite again. This branch should be tested against the product's login/session policy.

**Never rehash by feeding the old digest into Argon2id and claiming it equals rehashing from the password.** A true new password hash requires a verified/new password with appropriate assurance, or a protected reset workflow.

### 10.3. Note on legacy bcrypt

When migrating from bcrypt that **silently truncated inputs longer than 72 bytes**, a matching verification may only prove the prefix, not the suffix. Therefore, do not automatically use the full long candidate password to create a new scheme and treat every byte as verified; use a step-up path or password reset based on risk assessment.

## 11. High-cost KDFs and resource protection after reading

Reading a string from a DB is typically much cheaper than verifying a password hash with a slow KDF. When deploying, account for **two distinct limits**:

1. **Credential read limits:** connection pools, query timeouts, indexes, query-flooding protection, tenant isolation.
2. **KDF limits:** CPU/RAM per verify, concurrent tasks, bounded queues/backpressure, allowed cost profiles.

| KDF | Primary cost and risks | What to watch when reading a record |
|---|---|---|
| **Argon2id** | RAM, memory bandwidth, CPU, and time | `m/t/p`, PHC version, memory ceiling, KDF slot |
| **scrypt** | N/r/p, RAM, and CPU | Allowed N/r/p profiles, overhead, `maxmem` if supported by API |
| **bcrypt** | CPU with exponential cost scaling | Variant, cost, typical 72-byte input limit |
| **PBKDF2** | CPU and iterations | PRF/HMAC, iterations, salt, length; iteration cap |

Concurrency limits must reflect **actual shared resources**. If a pod runs 4 processes and each allows 8 concurrent KDFs, the total can reach 32. Especially with Argon2id/scrypt, cumulative algorithmic memory across tasks can OOM the container.

When an HTTP request is canceled while native KDF execution is still running, do not release the pool permit prematurely. Permits must bind to **actual execution lifetime**, not just request lifetime.

## 12. Never leak hashes via logs, APIs, traces, or caches

Several data leakage paths are subtle when writing code:

| Leak vector | Failure example | Mitigation |
|---|---|---|
| **HTTP response** | Profile API uses `SELECT *` and serializes `password_hash` | DTO/serializer allowlist with public fields only |
| **SQL logging** | Logging statements and bind parameters containing credential hashes | Disable/redact sensitive fields, control log levels |
| **ORM debug** | `repr(user)` or dumping objects on error | Mark sensitive fields, use structured error logging |
| **APM/tracing** | Attaching `password_hash` as a span attribute | Emit only scheme group, status, latency, and aggregated error codes |
| **Cache** | Storing hashes in a cache without access controls | Avoid unnecessary caching; if used, restrict access/TTL/invalidation |
| **Backup/staging** | Copying production DB into dev environments | Use synthetic data, audited permissions and storage |
| **Support tools** | Support staff able to view hashes or bulk-export | Show only allowed metadata; never raw credentials |
| **Error pages** | Exception messages containing hashes/SQL inputs | Generic responses; sanitized internal telemetry |

A hash must never be treated as public just because it cannot be directly decrypted. Copies of hashes can still be used for offline guessing.

### 12.1. What can be logged?

Lower-risk operational metrics include:

- `credential_lookup_latency`, lookup success/failure counts (as aggregate counters).
- `password_verify_latency`, `kdf_queue_depth`, `kdf_active`.
- **Aggregated** algorithm/cost groups (without storing raw hashes).
- Unsupported parser/scheme errors, DB timeouts, and memory pressure (without passwords).
- Rehash rates and migration progress by version, remaining legacy credentials.

Control **cardinality and privacy**: do not attach email/user ID/hash to broadly accessible metric labels. If per-event investigation is needed, use an access-controlled audit trail with data minimization.

## 13. Failure cases that must fail closed

An authentication system should explicitly define safe responses:

| Event | Expected handling |
|---|---|
| Account not found | Do not issue session; return generic response and consider dummy path |
| Password hash is null/empty | Do not fall back to a default password; data error or controlled recovery |
| Unsupported prefix/scheme | Do not auto-fallback to MD5/SHA-1; use recovery/migration flow |
| Hash too long or invalid encoding | Do not parse unboundedly; controlled error, emit safe telemetry |
| Cost too high outside policy | Do not run KDF with abnormal resources; handle resource error |
| DB timeout or lost connection | Do not treat as verified; return appropriate failure/service error |
| KDF worker pool exhausted | Backpressure/timeout; never issue a session due to overload |
| Account disabled | Do not issue session even if password matches; enforce policy |
| MFA incomplete | Do not issue fully authenticated session; maintain protected challenge state |
| Credential changed mid-request | Do not overwrite new hash; review session issuance policy |
| Rehash failed after verify | Handle per transaction policy; do not corrupt credential data or grant access outside policy |

**Fail closed** means never turning abnormal conditions into granted access; it does **not** mean lumping every error into "wrong password" in logs. Operations needs to distinguish user typos, corrupted data, and infrastructure outages.

## 14. Practical scenario: API accidentally returns `password_hash`

An application has a profile endpoint returning the entire ORM entity:

```python
# BAD PSEUDOCODE
def get_profile(user):
    return serialize(user)  # password_hash accidentally included
```

In the same system, the login endpoint uses the query:

```sql
SELECT * FROM user_credentials WHERE login_key = :login_key;
```

and returns immediately when the account is not found, while running Argon2id verification when found.

### Fault analysis

1. **Sensitive data exposed to client:** hashes are not plaintext passwords, but they enable offline guessing.
2. **Unrestricted read access:** the profile path can read credentials unnecessarily.
3. **Too many columns queried:** `SELECT *` increases the chance ORM objects or logs accidentally carry sensitive fields.
4. **Timing disparity:** the non-existent account branch skips the KDF, creating an account enumeration risk.
5. **Potentially missing profile validation:** if Argon2id parses cost from the record without bounds, a corrupted record can cause overload.

### Remediation

- Separate or isolate credential storage from the public profile entity; only the Auth service reads hashes.
- Use projection/DTO allowlists: profile responses include only necessary public fields.
- Use parameterized queries selecting only authentication columns.
- Evaluate precomputed dummy hashes to reduce timing disparity, with admission control to prevent DoS.
- Validate scheme/cost/record before KDF; enforce worker pool limits, rate limiting, and backpressure.
- After successful verification, still enforce account policy, MFA, and session management.
- Audit logs, traces, caches, and backups to see if hashes were previously exposed; if exposed, treat as a security incident, not just a DTO fix.

**Scenario question:** If hashes were previously sent to clients, does changing the code today erase old copies of those hashes? **No.** You must assess leak scope, timeframe, hash cost, password guessing risk, and appropriate incident response actions.

## 15. Minimum test suite for reading hashes

When building an authentication flow, use **test accounts** with deliberately prepared states. Never use real credentials to export reports or test scheme changes.

| Test | Expectation |
|---|---|
| Valid login key, correct password | Reads exact credential, verifies successfully; does not issue session if MFA remains |
| Valid login key, wrong password | Returns generic error, does not log password/hash |
| Non-existent login key | No access granted, no status leak via messages or easily avoidable timing differences |
| Input containing special SQL characters | Parameterized query, does not alter SQL syntax or select wrong account |
| Two tenants sharing the same login key | Always selects the exact verified tenant |
| Hash with bad format/version | Fails closed, classifies error internally, never auto-falls back to weak schemes |
| Hash with cost above ceiling | Does not allocate above budget; controlled error |
| DB timeout, exhausted connection pool | Not treated as wrong password in telemetry; no session issued |
| Disabled/locked account | Correct password still does not issue session outside policy |
| Concurrent password change during login | Checks version/epoch and CAS policy |
| Rehash immediately after verify | New salt, conditional update, preserves rollback compatibility |
| HTTP timeout while KDF is running | Permit released only when KDF actually finishes |
| User profile and support APIs | Never return or log `password_hash` |
| Majority of users on legacy hashes | Verifier uses approved profile; migration does not lock accounts en masse |
| Load tests and simulated bot traffic | CPU/RAM, KDF queue, and latency stay within design bounds |

### Metrics to track

To manage performance and authentication risk, separate **DB lookup latency** from **KDF verify latency**, as well as queue wait and overall API p95/p99. A system with fast lookups but a long KDF queue requires different fixes than one with poor DB indexing or an exhausted connection pool.

When tuning Argon2id/scrypt costs, inspect peak memory alongside concurrency. With bcrypt/PBKDF2, monitoring CPU/throughput is equally important. Evaluate measurements under realistic load and degraded conditions rather than picking costs from a development laptop.

## 16. Implementation checklist and self-check questions

**Checklist:**

- [ ] Password hashes are read only within the **Auth service** boundary or authorized components; raw hashes are never returned to clients, profiles, or default support tools.
- [ ] Lookup queries are parameterized and target the exact login key, tenant, and active credential.
- [ ] `SELECT *` is avoided when only authentication columns are needed.
- [ ] **Identifier** normalization is consistent; **passwords** are never arbitrarily Unicode-modified or trimmed.
- [ ] Hashes store complete scheme, version, cost, salt, and digest, or use a library-supported self-describing format.
- [ ] Structure, length, and approved legacy profile allowlist are checked before the KDF.
- [ ] Passwords are verified using **stored salt/cost**, never generating a new salt during verification.
- [ ] Verifier is never selected by hex length or auto-fallback to weak algorithms.
- [ ] Non-existent account path mitigates enumeration, with anti-abuse and a dummy KDF budget if used.
- [ ] DB errors, malformed hashes, excessive costs, and resource exhaustion fail closed.
- [ ] DB permissions are scoped, backups/caches/traces are protected, and passwords/hashes/tokens are never logged.
- [ ] Account status, MFA, and session policy are checked before granting access.
- [ ] Credential version checks and compare-and-swap rehashing are implemented.
- [ ] KDF worker pool, memory/CPU budget, bounded queue, and cancellation behavior are tested under load.
- [ ] Canary/rollback for new schemes and migration plan for weak hashes are prepared.

**Self-check questions:**

1. Does reading a password hash mean reading back the original password from the DB? Why or why not?
2. Why is a hash still sensitive data even though it cannot be decrypted back into a password?
3. Why should login queries use placeholders and select minimal columns?
4. How can a multi-tenant scenario retrieve the wrong credential if tenant scoping is missing?
5. What is the difference between a self-describing password hash and a schema storing salt/iterations separately?
6. After reading an Argon2id hash, why shouldn't arbitrary `m/t/p` values be passed straight into the verifier?
7. Why do we not generate a new salt during verification, yet we must generate a new salt during rehashing?
8. For a non-existent account, what problem does a dummy hash solve and what cost does it introduce?
9. Should DB errors and password mismatches look the same or different in HTTP responses vs. internal telemetry?
10. If a password changes while a login is verifying an old hash, what must the application control?
11. Why must a safe rehash use a conditional update?
12. When migrating from bcrypt to Argon2id, how does legacy bcrypt's 72-byte limit affect migration?
13. Besides SQL queries, where else can password hashes accidentally leak?
14. What risks does an endpoint face if it uses a very strong KDF without bot protection and concurrency limits?

**Key takeaway:** "Reading a password hash" means **retrieving the exact sensitive credential for server-side verification**, not reading back a password. Doing this right requires parameterized queries with accurate account and tenant scoping, least privilege, no hash leakage via APIs or logs, metadata/cost validation before consuming KDF resources, and fail-closed error handling. Only after the verifier confirms the candidate password matches under the **stored record's salt, algorithm, and cost** may the system proceed with MFA/risk policies and session issuance; rehashing if needed means **creating a new hash with a new salt** via a conditional update.
