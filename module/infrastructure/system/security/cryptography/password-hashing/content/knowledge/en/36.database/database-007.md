# Schema Migration for Password Verifier Databases

## 1. Why Is Changing a Password Schema Harder Than Adding a Column?

**Schema migration** is the process of altering storage structures—tables, columns, constraints, indexes, formats, and relationships—along a path allowing applications to **read, write, and verify accurately** while multiple code versions run concurrently. When the data being changed consists of **password verifiers**, an uncontrolled migration causes far worse consequences than ordinary query bugs: users lose login access, recently reset passwords get reverted, hashes get written with weak algorithms, or cryptographic data leaks into logs and unsafe backups.

The article **"Schema Migration"** belongs to the **Database** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module's objective is mastering how to store and verify passwords safely against **offline guessing**, distinguishing password hashing from standard encryption, comparing **Argon2id, bcrypt, scrypt, and PBKDF2**, and practicing salts, costs, hash upgrades, and login flow protections.

Suppose an initial table has only:

```text
users(id, email, password_hash)
```

Some accounts store bcrypt, while older records hold PBKDF2 with costs in another column. The new design stores self-describing encoded verifiers with `verifier_format`, `policy_version`, `verifier_revision`, and `credential_epoch`. Dropping `password_hash` before old Auth API versions shut down can break verification. Copying every old hash into a column named `argon2id_hash` and treating them as upgraded is **cryptographically wrong**.

> **Principle:** Schema migrations can **move old password verifiers and their metadata intact**, yet **cannot convert bcrypt/PBKDF2 into Argon2id of the original password** without knowing the plaintext password. Changing algorithms requires verifying a validly supplied password and then rehashing, or resetting/setting a new password through an authorized flow.

### Learning Objectives

After completing this article, you will be able to:

1. Distinguish **schema migration**, **format migration**, **algorithm migration**, and **password rotation/reset**.
2. Design schemas preserving algorithms, salts, KDF parameters, digests, policy versions, pepper versions, and credential states.
3. Execute the **expand → backfill → switch → contract** sequence to avoid downtime and support rolling deploys.
4. Write batched SQL migrations with controlled locks/transactions and **without placing passwords/verifiers into logs**.
5. Apply **single-writer policies**, **CAS**, credential versions, and transactions across login/rehash/change/reset.
6. Account for password history, backups, replicas, caches, and inter-service differences.
7. Design rollbacks/recovery that **never reactivate old passwords** or downgrade KDFs.
8. Build test matrices, metrics, go/no-go criteria, and evidence-backed migration runbooks.

## 2. Four Types of Migration That Must Not Be Equated

| Type | Example | Needs Plaintext Password? | Key Notes |
| --- | --- | --- | --- |
| **Schema** | Adding `verifier_format`, `credential_epoch` columns | **No**, if only adding/changing structure | Must stay compatible with running service versions |
| **Format** | Repacking a split-field PBKDF2 record into a self-describing string **still using the same PBKDF2, salt, cost, digest** | Possibly **no**, if all metadata is represented faithfully | Parser/encoding/PRF/dklen must be preserved; generates no new password |
| **Algorithm/KDF** | bcrypt → Argon2id, or old PBKDF2 cost → new cost | **Yes**, a verified candidate password or new password via reset | Must generate fresh salt and recompute KDF; never hash the old hash |
| **Credential rotation** | User changes/resets password from P1 to P2 | **Yes**, new password via authorized flow | Requires epoch, history, token/session revocation, and auditing |

Common confusion: a SQL migration setting `verifier_format='argon2id'` on every row **does not** upgrade bcrypt to Argon2id. It merely applies a **false label** to the data and breaks logins. Likewise, changing `iterations=200000` to `iterations=600000` in a column without recomputing PBKDF2 makes the verifier stop matching the password.

### 2.1. Distinguishing Password Verifiers from Passwords

A **verifier** validates candidate passwords and typically stores:

- Algorithm/variant name: Argon2id, bcrypt, scrypt, or PBKDF2-HMAC-SHA-256.
- Individual random **salt** per verifier: usually **non-secret**.
- **Work factor**: Argon2id `m/t/p`; bcrypt cost; scrypt `N/r/p`; PBKDF2 iterations and PRF.
- Digest/derived key and standard format/encoding.
- If using **pepper**: key version/scheme reference, **never** key material next to the verifier.

Verifiers **remain sensitive data**: once extracted, adversaries can guess passwords offline. Migrations must never emit full password hashes to logs, metrics, issue trackers, or broad-access ETL systems, even though hashes are not plaintext.

### 2.2. Not Every `password_hash` Field Shares One Format

| Stored Data | Example Structure | Schema-Move Considerations |
| --- | --- | --- |
| Argon2id PHC | `$argon2id$v=19$m=...,t=...,p=...$salt$digest` | Algorithm/cost metadata already embedded in string |
| bcrypt modular crypt | `$2b$12$...` | Encodes prefix/cost/salt; legacy 72-byte behavior varies by library |
| Custom PBKDF2 | `pbkdf2-sha256$iterations$salt$key` | **Illustrative format**; organizations may use other layouts |
| Custom scrypt | `scrypt$N$r$p$salt$key` | Needs known encoding and RAM/CPU limits |
| Legacy fast hashes | Direct SHA-1/MD5, possibly unsalted | High guessing risk; plan early shutdown and forced resets |

**Never guess algorithms solely from the length of a hex string.** Migrations should rely on **trusted metadata sources, documented legacy schemas, and test vectors**. Unclassifiable records go into `UNKNOWN/REQUIRES_RECOVERY`, rather than randomly trying multiple algorithms.

## 3. Target Schema Invariants

Before writing DDL, specify what **must always remain true**:

1. **Never store plaintext passwords** in new tables, temp tables, dead-letter queues, audits, or migration files.
2. **Each account has at most one authoritative current password credential**, or password login is explicitly disabled; never allow two competing active columns.
3. Verifiers retain **sufficient metadata to verify accurately** with the exact algorithm, salt, and cost used.
4. Only approved libraries/adapters and **algorithm allowlists** process formats; clients never choose hash types.
5. **Every writer** generates only current-policy formats and costs, never reverting to weak bcrypt/PBKDF2 due to slow rollouts.
6. Post-`MATCH` rehashes write **conditionally** against observed snapshot/version; never restore old passwords after concurrent resets.
7. **Password change** and **hash representation upgrade** are distinct events regarding session revocation.
8. Reset token flows, password history, and session revocation events maintain clearly designed **transaction boundaries**.
9. Service readers unaware of new formats **must never receive accounts written in new formats**.
10. Legacy stores, backups, DR, and history require separate **retention/recovery** policies—never assume data vanished when dropping a column.

### 3.1. One Authority Does Not Mean One Physical Table

Password verifiers can live in `users`, `account_credentials`, or a separate credential store. What matters is defining unambiguously which service/table **owns the authoritative current verifier** and which transactions mutate it.

If the system supports **passkeys, SSO, and passwords**, do not force `NOT NULL` password hashes on every user row. Accounts without password credentials are valid states, and schemas/constraints must model that accurately.

## 4. Before-and-After Schema Design Example

An illustrative legacy PostgreSQL schema:

```sql
-- HYPOTHETICAL PRE-MIGRATION SCHEMA
CREATE TABLE account_credentials (
    user_id BIGINT PRIMARY KEY,
    legacy_hash TEXT,
    legacy_scheme TEXT,
    password_login_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    password_changed_at TIMESTAMPTZ
);
```

This is a **simulated model** for explanation, not a recommendation to adopt this legacy table in new designs. `legacy_hash` may hold bcrypt strings, custom PBKDF2 verifiers, or other values; `legacy_scheme` is system-recorded classification metadata that **must be audited for accuracy** before relying on it.

Target schema fields:

| Field | Suggested Data Type | Meaning |
| --- | --- | --- |
| `user_id` | BIGINT/UUID | Internal account identifier, primary key |
| `password_login_enabled` | BOOLEAN | Whether the account permits password login |
| `encoded_verifier` | TEXT | Single verifier containing or paired with complete verify metadata |
| `verifier_format` | TEXT/VARCHAR | Server-assigned format ID, including variant/version |
| `hash_policy_version` | TEXT | Policy version applied when writing the verifier |
| `pepper_scheme_version` | nullable TEXT | Pepper scheme/key reference; **never** key material |
| `verifier_revision` | BIGINT | CAS and concurrent write detection on the verifier |
| `credential_epoch` | BIGINT | Authentication-authority version for revocation/session policy |
| `password_changed_at` | TIMESTAMPTZ | Timestamp when password was set/changed/reset; unchanged on rehash |
| `last_rehashed_at` | TIMESTAMPTZ | Timestamp when representation/cost changed for same password |

### 4.1. Why Separate `verifier_revision` and `credential_epoch`?

- **`verifier_revision`** increments whenever the current verifier is rewritten, covering both post-login rehashes and password changes/resets. It serves as the **CAS** guard against overwrites.
- **`credential_epoch`** increments when credential login authority **genuinely changes**—such as password changes, resets, or disabling password login—per system policy. Sessions/tokens can bind epochs for revocation.

A bcrypt → Argon2id rehash **of the same password** normally increments only revision, **without** bumping epoch or invalidating all sessions. A P1 → P2 reset may still use Argon2id yet must increment epoch so sessions are evaluated per revocation policy. Other systems may name counters differently; preserving the invariant is what counts.

### 4.2. Where Do Salt and Cost Live?

**Argon2id PHC** and bcrypt modular crypt typically embed cost/salt inside the encoded verifier. For custom PBKDF2/scrypt, metadata can live in **dedicated columns** or a versioned encoded string; whichever you pick requires one unambiguous contract.

Never strip out the salt and **drop it** from both records and strings. Never let parsers fall back to a service's current default `cost`, because defaults change between creation and verification.

## 5. Zero-Downtime Workflow: Expand → Backfill → Switch → Contract

Never run `ALTER TABLE DROP COLUMN legacy_hash` and deploy a new Auth API in one shot. A safer change breaks into phases:

```mermaid
flowchart TD
    A["Assess schema, data, and all readers/writers"] --> B["EXPAND: add nullable columns, compatible readers"]
    B --> C["Deploy readers understanding new schema and legacy formats"]
    C --> D{"Are all readers/regions/DR compatible?"}
    D -- "No" --> E["Keep new writer off; verify coverage"]
    E --> D
    D -- "Yes" --> F["SWITCH: writers write current schema + policy only"]
    F --> G["Controlled BACKFILL of metadata/legacy verifiers"]
    G --> H["Rehash-on-login or reset to migrate algorithms"]
    H --> I["Inventory unmigrated data and recovery paths"]
    I --> J{"Contract criteria met?"}
    J -- "No" --> I
    J -- "Yes" --> K["Cut off legacy login, disable old writes"]
    K --> L["CONTRACT: validate constraints, remove old columns/code"]
    L --> M["Monitor backups/DR/history and prevent regression"]
```

**Backfill and switch** ordering can vary across architectures, provided two invariants hold: no older reader ignorant of new formats ever handles newly formatted credentials, and no legacy writer continues writing old columns after switching the source of truth.

### 5.1. EXPAND Phase

**Widen the schema first**, keeping old columns while adding metadata/new columns so older code continues running smoothly. Test on production-scale counts and sizes, **without copying real user passwords into test environments**.

### 5.2. BACKFILL Phase

Copy **old verifiers intact** alongside verified metadata into the new storage layout; initialize default counters/versions **per defined semantics**. Never run a SQL "upgrade" KDF without plaintext passwords. Unclassified records must be quarantined rather than labeled arbitrarily.

### 5.3. SWITCH Phase

All registration, change/reset, admin-recovery, import, and batch writers **emit current formats and policies**. Auth readers use the new source of truth. Any legacy write after switch is a **regression**.

### 5.4. CONTRACT Phase

Once evidence confirms old readers/writers are off traffic and data is accounted for:

- Enable constraints matching the current password-login model.
- Shut off legacy logins after executing recovery plans.
- Remove legacy columns, adapters, and dependencies once no valid use cases remain.
- Confirm backup restore/DR and retention behaviors; never claim "old hashes are gone" while backups or history still hold them.

## 6. PostgreSQL: Low-Risk Schema Expansion

The statements below are **illustrative PostgreSQL SQL**, **not complete production scripts**. Table/column names, grants, PostgreSQL versions, lock timeouts, replication, and real workloads must be validated before running.

### 6.1. Adding Nullable Columns

```sql
-- EXPAND: allows older apps unaware of new columns to keep running.
ALTER TABLE account_credentials
    ADD COLUMN IF NOT EXISTS encoded_verifier TEXT,
    ADD COLUMN IF NOT EXISTS verifier_format TEXT,
    ADD COLUMN IF NOT EXISTS hash_policy_version TEXT,
    ADD COLUMN IF NOT EXISTS pepper_scheme_version TEXT,
    ADD COLUMN IF NOT EXISTS verifier_revision BIGINT,
    ADD COLUMN IF NOT EXISTS credential_epoch BIGINT,
    ADD COLUMN IF NOT EXISTS last_rehashed_at TIMESTAMPTZ;
```

**Why nullable initially?** Existing rows are not yet backfilled; enforcing `NOT NULL` immediately can fail DDL, hold long table locks, or break older write paths still deployed. Add strict constraints only after backfilling and verification.

**`IF NOT EXISTS` does not verify an existing column has the right type or semantics.** If an environment has `verifier_revision TEXT` from drift, silently skipping when the column exists leaves schemas incompatible. Migration pipelines must inspect schema versions/catalogs and fail on unexpected structures.

### 6.2. Adding Paired Constraints

```sql
-- Ensure verifier and format are set or cleared together.
-- NOT VALID defers checking existing rows; the constraint still
-- applies to new INSERT/UPDATE statements per PostgreSQL semantics.
ALTER TABLE account_credentials
ADD CONSTRAINT verifier_format_pair_ck
CHECK (
    (encoded_verifier IS NULL AND verifier_format IS NULL)
    OR
    (encoded_verifier IS NOT NULL AND verifier_format IS NOT NULL)
) NOT VALID;

-- Run VALIDATE in a separate step after reviewing lock/load impact.
ALTER TABLE account_credentials
VALIDATE CONSTRAINT verifier_format_pair_ck;
```

Do not add a `CHECK` forcing every user to have a password if SSO/passkey-only accounts exist. Tailor checks to `password_login_enabled`, credential states, and real data.

**Note:** `NOT VALID` in PostgreSQL defers scanning **pre-existing rows**, yet **does not skip checking rows written from the moment the constraint is added**. Backfill migrations must always emit valid pairs.

### 6.3. When to Apply `NOT NULL`?

Only after inspecting data:

```sql
-- Pre-check query, not a sole Go/No-Go gate.
SELECT COUNT(*) AS missing_format
FROM account_credentials
WHERE encoded_verifier IS NOT NULL
  AND verifier_format IS NULL;

SELECT COUNT(*) AS missing_current_password
FROM account_credentials
WHERE password_login_enabled
  AND (encoded_verifier IS NULL OR verifier_format IS NULL);
```

If **every account requires** a verifier, you may move to `NOT NULL` on relevant columns after testing and checking locks/versions. Where password login is optional, use a **conditional constraint** instead of table-wide `encoded_verifier NOT NULL`.

```sql
-- Apply only after all password-enabled accounts are backfilled.
ALTER TABLE account_credentials
ADD CONSTRAINT password_login_requires_verifier_ck
CHECK (
    NOT password_login_enabled
    OR (encoded_verifier IS NOT NULL AND verifier_format IS NOT NULL)
) NOT VALID;

-- Validate in a separate step once data inventory passes.
ALTER TABLE account_credentials
VALIDATE CONSTRAINT password_login_requires_verifier_ck;
```

Define transitions for **temporarily disabling** password login, deleting password credentials, and re-enabling them. Constraints check only record shape—they never prove algorithms, costs, or authorization.

## 7. Backfilling Without Plaintext: Copy Verifiers, Do Not "Rehash"

Legacy systems typically hold records like:

```text
user_id = 17
legacy_scheme = "bcrypt-2b-legacy"
legacy_hash = "$2b$12$..."  # Illustrative placeholder.
```

A schema migration moves the **intact verifier string** into `encoded_verifier` and sets `verifier_format='bcrypt-2b-legacy'`. Afterward, the new adapter **verifies with bcrypt** until a valid candidate password arrives and upgrade policies apply.

### 7.1. Batched Backfill with Row Locks

```sql
-- ILLUSTRATIVE PostgreSQL SQL inside one transaction per batch.
-- legacy_scheme must come from verified metadata, never from
-- user/client input or guessed from hash length.
WITH batch AS (
    SELECT user_id
    FROM account_credentials
    WHERE encoded_verifier IS NULL
      AND legacy_hash IS NOT NULL
      AND legacy_scheme IN ('bcrypt-2b-legacy', 'pbkdf2-sha256-v1')
    ORDER BY user_id
    FOR UPDATE SKIP LOCKED
    LIMIT 500
)
UPDATE account_credentials AS c
SET encoded_verifier = c.legacy_hash,
    verifier_format = c.legacy_scheme,
    verifier_revision = COALESCE(c.verifier_revision, 1),
    credential_epoch = COALESCE(c.credential_epoch, 1),
    hash_policy_version = COALESCE(
        c.hash_policy_version, 'legacy-import-v1'
    )
FROM batch
WHERE c.user_id = batch.user_id
  AND c.encoded_verifier IS NULL
RETURNING c.user_id;
```

**This is not a complete program**: it lacks scheduling, throttling, metrics, error handling, permissions, and record validation. `LIMIT` and `SKIP LOCKED` illustrate processing small batches, avoiding long lock holds, and skipping locked rows—they **do not guarantee zero lock or performance impact**.

**Correctness essentials:**

1. `COALESCE(..., 1)` is only an **illustrative starting point** if counters never existed before. If real revisions/epochs existed in legacy tables, **preserve them** rather than resetting lower and reviving credentials/sessions.
2. `legacy_scheme` must accurately reflect **algorithm, pre-hashing, salt, encoding, and cost**. If metadata is untrustworthy, run an audited classification phase first.
3. Under **concurrent writes**, ensure password changes/resets are never **overwritten** by a backfill job copying stale legacy snapshots. Row locks plus `encoded_verifier IS NULL` form one layer; also disable **legacy writers** and enforce CAS/transactions in the app.
4. Never print `legacy_hash` or `encoded_verifier` in `RETURNING`, job logs, or reports. The example returns only `user_id`, and production records should restrict ID exposure too.
5. If a job crashes mid-run, retries must be **idempotent**. Never assume "processed 500 rows" proves the transaction committed.
6. Never run aggressive batches that spike replica lag, transaction bloat, WAL, and login latency; measure load continuously.

### 7.2. Never Backfill Formats by Arbitrary Guessing

Tools might inspect a `$2b$` prefix and guess "bcrypt." That helps as a **sanity check**, yet fails if the legacy pipeline added **pre-hashing**, pepper, Unicode normalization, or custom encoding. Confirm the **complete scheme**, not just the KDF primitive.

For unclassifiable rows:

```text
unknown legacy format
    -> record internal classification error (never log raw hash)
    -> never synthesize fake Argon2id
    -> never brute-try weak algorithms
    -> inspect test vectors / authorized migration metadata
    -> if safe verification is impossible: verified recovery/reset
```

### 7.3. Backfill Does Not Replace Rehash-on-Login

After batching, records look like:

```text
encoded_verifier = "$2b$12$..."
verifier_format  = "bcrypt-2b-legacy"
```

That is **new schema, still old algorithm**. Only after a user supplies a matching password and `bcrypt.checkpw` returns MATCH can the service run:

```text
current_password_input + fresh_random_salt + approved_argon2id_policy
    -> new Argon2id verifier
    -> CAS update encoded_verifier / format / revision
```

Plaintext passwords **must never** be pushed to queues for delayed background rehashing unless an architecture has an explicitly approved specialized secret-handling mechanism. Practically, rehashing executes within a trusted request boundary while the verified candidate is in hand.

## 8. Dual-Reader/Single-Writer and Switching the Source of Truth

### 8.1. Readers During Transition

A transitional reader can follow:

```text
if encoded_verifier is present:
    require verifier_format is present and valid
    verify with exact stored format, salt and cost
else if legacy_hash is present AND transition policy permits:
    verify with exact legacy scheme and bounded parameters
else:
    controlled ERROR / recovery
```

**Never fall back to `legacy_hash` when `encoded_verifier` is present yet malformed.** Doing so lets a write bug or data corruption cause a **replaced password** to keep working via the old column.

The old field is strictly a **temporary path for unmigrated rows**, with a clear cutoff date. Upon switching to the new source of truth, remove the legacy read path from login and detect code rollbacks.

### 8.2. Writers Must Switch Together

To avoid **two sources of truth**, two common patterns exist:

- **Single credential writer API:** only one service holds write access to encoded verifiers; admin/import/reset flows call that API.
- **Multiple writers enforcing DB/service policy:** all paths obey identical format policies, schemas, and CAS, with zero writes to `legacy_hash` post-switch.

**Avoid default dual-writing "both new hash and old hash" for a single new password**: it prolongs weak-algorithm exposure, leaves new passwords protected by weaker legacy columns, and risks split reads across nodes. If special compatibility windows require exceptions, prove the threat model and deadline; prefer **deploying new readers before enabling new writer formats**.

### 8.3. Deployment Matrix

| Reader / Writer | Understands Legacy Column Only | Understands Both Schemas | Reads New Schema Only |
| --- | --- | --- | --- |
| **Legacy writer still active** | Normal legacy state | Bounded transition, incomplete goal | **Unsafe** if writer writes dropped/ignored column |
| **Writer writes new schema with legacy verifier format** | **May fail** as old reader ignores new column | Works when readers are compatible | Fits if new reader still supports legacy format |
| **Writer writes current Argon2id** | **Incompatible** | Safe if all readers truly support Argon2id | Target state |

This matrix highlights the distinction between **column location** and **KDF format**. A reader might support Argon2id yet **ignore the new column**, or read the new column yet **lack the Argon2id scheme**. Verify both dimensions.

## 9. Rehash-on-Login: Conditional Updates

When an account holds valid bcrypt, the login flow must:

1. Enforce rate limits and resource caps prior to KDF execution.
2. Read the current verifier from the **credential authority** with revision/epoch, never trusting clients.
3. Verify candidate using **bcrypt with stored salt/cost**.
4. On `MATCH`, check policy eligibility to rehash into current Argon2id.
5. Generate a new verifier with a **fresh salt**; verify observed version/revision before writing.
6. If CAS fails, **do not overwrite**, and re-evaluate login/session state.
7. Complete MFA/account policy/sessions independently; `MATCH` is just one factor.

### 9.1. PostgreSQL CAS When Upgrading Verifiers

```sql
-- SQL PSEUDOCODE: new_verifier was generated from a MATCHed candidate.
UPDATE account_credentials
SET encoded_verifier = :new_argon2id_verifier,
    verifier_format = 'argon2id-phc-v19',
    hash_policy_version = :target_policy_version,
    verifier_revision = verifier_revision + 1,
    last_rehashed_at = :now
WHERE user_id = :user_id
  AND verifier_revision = :observed_revision
  AND credential_epoch = :observed_epoch
  AND verifier_format = :observed_format;

-- 1 row: rehash succeeded.
-- 0 rows: conflict or record changed; DO NOT retry blind overwrite.
-- Never increment credential_epoch merely for changing format/cost of same password.
```

**Avoid holding transactions/row locks during Argon2id execution** whenever KDF computation can run outside the transaction followed by a short CAS. Also cap **RAM and concurrent KDFs**, because one login may pay **old verify + new hash**.

### 9.2. Races That CAS Prevents

```mermaid
sequenceDiagram
    participant A as Login/Rehash
    participant B as Password Reset
    participant DB as Credential DB
    A->>DB: Read verifier revision=12, epoch=5
    DB-->>A: Legacy bcrypt verifier
    Note over A: Verify candidate MATCH; compute Argon2id
    B->>DB: Valid reset: revision=13, epoch=6
    DB-->>B: Commit OK
    A->>DB: CAS expected revision=12, epoch=5
    DB-->>A: 0 rows: conflict
    Note over A: Never restore old password
    A->>DB: Recheck credential_epoch/current state
    DB-->>A: epoch=6
    Note over A: Require re-authentication per policy
```

Running only:

```sql
-- ANTI-PATTERN — DO NOT USE:
UPDATE account_credentials
SET encoded_verifier = :new_hash
WHERE user_id = :user_id;
```

allows A to **restore the old password** after B's reset succeeded. One small race during migration breaks credential revocation guarantees and erodes user trust.

## 10. Password Change/Reset: Transactions Differ from Rehashing

**Rehashing** changes how **an already-proven password is stored**. **Change/reset** creates a new credential under verified authorization, requiring updates to history, tokens, and sessions.

### 10.1. Conceptual Transaction Example

```text
BEGIN TRANSACTION
    1. Lock or CAS current credential and credential_epoch.
    2. Confirm change/reset authority and confirm reset token is valid,
       unused, within TTL; verify current password if policy requires.
    3. Check new candidate: length/blocklist/reuse per policy,
       using history verifiers with matching KDF schemes.
    4. Write new Argon2id verifier + fresh salt + format/policy version.
    5. Increment verifier_revision and credential_epoch.
    6. Archive previous verifier to password_history per retention.
    7. Consume reset token within same transaction boundary (if reset).
    8. Create outbox event for session revocation and security notification.
COMMIT

AFTER COMMIT
    - Consumer processes outbox idempotently with retries/reconciliation.
    - Report revocation complete only per actual delivery guarantees.
```

This is a **logical design**, not advice to execute Argon2id **while holding long database locks**. Run expensive KDF checks outside transactions, then **revalidate** tokens, credential revisions, states, and mutable preconditions prior to commit. Never assume pre-transaction checks still hold after waiting.

### 10.2. Minimal Conditional SQL Transaction

```sql
-- SQL PSEUDOCODE inside an authorized transaction.
UPDATE account_credentials
SET encoded_verifier = :new_verifier,
    verifier_format = :new_format,
    hash_policy_version = :policy_version,
    verifier_revision = verifier_revision + 1,
    credential_epoch = credential_epoch + 1,
    password_changed_at = :now
WHERE user_id = :user_id
  AND verifier_revision = :observed_revision;

-- If updated rows != 1: rollback/revalidate; do not
-- consume reset token, issue sessions, or audit success.

-- Within the same transaction, handle:
-- previous verifier -> password_history
-- reset token -> consumed, requiring unused/valid TTL
-- security_outbox -> revocation/notification event
-- COMMIT only when all mandatory steps succeed
```

**This SQL alone is not a complete secure reset flow**: enforce token validation, reauthentication/MFA, history constraints, uniqueness, full rollback on missing steps, and anti-enumeration. Never send a "password changed" email before transaction commit.

### 10.3. Two Counters with Distinct Meanings

| Action | `verifier_revision` | `credential_epoch` | Password History | Reset Token |
| --- | --- | --- | --- | --- |
| Rehash bcrypt → Argon2id, same password | Increments | Usually unchanged | Do not add new entry just for rehash | Unrelated |
| Increase Argon2id cost | Increments | Usually unchanged | Do not record a new password change | Unrelated |
| User changes password | Increments | Increments | Archive old verifier per policy | Not necessarily involved |
| Reset with valid token | Increments | Increments | Archive old verifier if policy requires | Consume **atomically** |
| Disable password login | May increment | Increments or separate security-state counter | Apply retention | Revoke/limit per policy |

Never use `last_rehashed_at` instead of `password_changed_at` when displaying when a user changed their password; a backend cost upgrade **is not** a user password change.

## 11. Password History Schema and Reuse Prevention

If policy forbids reusing the previous N passwords, `password_history` must also retain enough metadata to verify each entry under the algorithm used at creation. Never store fast **SHA-256(password)** for reuse checks; never store plaintext.

### 11.1. Illustrative Table

```sql
CREATE TABLE password_history (
    history_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL,
    verifier_format TEXT NOT NULL,
    encoded_verifier TEXT NOT NULL,
    hash_policy_version TEXT,
    pepper_scheme_version TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Depending on real schema/DB, add:
-- FOREIGN KEY user_id REFERENCES account_credentials(user_id)
-- index (user_id, created_at DESC)
-- retention/partitioning/cleanup per policy
```

In production, design **foreign keys, permissions, indexes, retention, and cascades** per data governance rules. This schema is illustrative; not every system should maintain password history, as policies vary and retention carries risks from storing extra old verifiers.

### 11.2. Checking Reuse Across Multiple Formats

When a user proposes a new password:

1. Check against the **current verifier** via the appropriate verify library.
2. For the N active history verifiers, dispatch by their **stored format**, salt, cost, and pepper scheme.
3. If any verifier matches, reject reuse per policy with a safe error.
4. If a library lacks support or KMS lacks keys, **do not treat as "no match"**; raise `ERROR` with operational/recovery handling.
5. Account for **N+1 KDF operations** and bound concurrency to prevent DoS.

Even after current credentials move to Argon2id, history may still hold bcrypt/PBKDF2. Removing legacy adapters from **login** does not mean history stopped needing them. Define time-bound **history-only adapters** or approved retention cutoffs so reuse checks are never silently skipped.

## 12. Indexes, Constraints, and Migration Performance

### 12.1. Never Index Passwords or Raw Verifiers to "Optimize Login"

Login locates accounts via a **normalized, separately indexed identifier**, then fetches the verifier by primary key/user ID. No index belongs on `encoded_verifier` or plaintext passwords.

- Never create unique indexes on hashes as "proof two passwords differ": **unique salts** ensure identical passwords yield different verifiers.
- Never index prefixes/digests to find "who shares the same password."
- Never place verifiers/pepper into full-text indexes, materialized views, or search engines.
- If fast inventory by `verifier_format` is needed, consider a format/bucket index **only if justified**; metrics can aggregate via authorized DB queries.

### 12.2. DDL Is Not Always "Online" Just Because It Is One Statement

In PostgreSQL, schema operations carry varying lock modes and costs:

- Adding nullable columns is usually lighter than table rewrites, yet **still takes brief locks** and can queue behind long transactions.
- Large backfills generate WAL, update churn, vacuum pressure, and **replication lag**.
- `VALIDATE CONSTRAINT` scans the table with appropriate locks/duration, though generally allowing more concurrency than heavy table-rewrite DDL.
- `SET NOT NULL`, changing column types, `DROP COLUMN`, and index builds have version- and schema-specific lock/cost behavior.
- `CREATE INDEX CONCURRENTLY` (PostgreSQL) avoids blocking writes on large tables, with caveats: **cannot run inside normal transaction blocks** and leaves invalid indexes on failure requiring cleanup.

**Never cram every DDL, backfill, index, and contract step into one giant transaction** just to feel "atomic." Multi-million-row migrations require phasing, lock timeouts, retries/backoff, monitoring, and tailored rollbacks.

### 12.3. Conditional Metadata Index Example

```sql
-- Only if inventory frequently filters by format and benchmarks justify it.
-- Run as a separate step, outside any transaction block.
CREATE INDEX CONCURRENTLY IF NOT EXISTS
    idx_credentials_format_for_inventory
ON account_credentials (verifier_format)
WHERE password_login_enabled;
```

Indexes do not speed up password hashing. They assist only metadata queries; each index adds **write amplification and storage overhead**, especially during bulk backfills. Add only when DB performance plans warrant them.

## 13. Schema Versioning and Multi-Service Compatibility

A zero-downtime migration must account simultaneously for:

- Login services **reading** new columns and old verifiers.
- Password reset/change services **writing** new schemas, new formats, and incrementing versions properly.
- Workers/admins/importers **not writing** legacy columns post-switch.
- Replicas, DR regions, and rollback binaries **reading** every current verifier they might encounter.
- API/session services **understanding** `credential_epoch` if it backs revocation.
- Outbox consumers **understanding event schemas** and handling duplicates/out-of-order delivery.

```mermaid
flowchart LR
    A["Legacy app: reads/writes legacy_hash"] --> B["Expand schema: add nullable encoded_verifier"]
    B --> C["Deploy reader: handles old/new columns"]
    C --> D["All readers/DR ready"]
    D --> E["Switch writers: encoded_verifier only"]
    E --> F["Backfill and rehash on verified passwords"]
    F --> G["Readers trust current encoded_verifier only"]
    G --> H["Contract schema: drop legacy_hash when eligible"]
```

### 13.1. Why You Must Not Roll Back Too-Old Binaries

If an old build reads only `legacy_hash`, while users already reset passwords and new writers update only `encoded_verifier`, rolling back to the old binary can:

- Lock out users because it misses the new hash; or
- **Worse**, read an undeleted `legacy_hash` and **accept a revoked old password**.

Therefore **incompatible old readers must leave traffic before writers switch**. Safe rollbacks require binaries **able to read current schemas/formats**, not merely "the last build that used to work."

### 13.2. Multi-Region Consistency and CAS

CAS via `verifier_revision` protects writes only when executed through an **authority providing reliable ordering**. If two regions accept local primary writes and sync via eventual last-write-wins, both regions can pass CAS locally and upon convergence **restore revoked credentials**.

Safer architectural patterns:

1. Single primary or per-user home region for credential writes, with **fencing** on failover.
2. Databases offering conditional writes/transactions with suitable **strong consistency semantics**.
3. Checking current **`credential_epoch`** from authority upon session issuance when stale verification is unacceptable.
4. Idempotent revocation events with monotonic epochs and reconciliation—never relying purely on "event published."

This is a **distributed credential correctness problem**, never solved by adding `updated_at` and picking the largest clock timestamp.

## 14. Migrating Pepper and Key Versions

**Pepper** is an extra secret distinct from salts. When a new schema adds `pepper_scheme_version`, that column may hold only a **non-secret identifier/version**, never pepper bytes or HMAC keys.

### 14.1. What Happens During Pepper Rotation?

| Scenario | Read/Verification | New Writes |
| --- | --- | --- |
| K1 → K2 transition | Readers may need both K1 and K2 schemes/keys | Write K2 only once all needed readers are ready |
| KMS unavailable | Return `ERROR/UNAVAILABLE`; never drop pepper | Never fall back to weak schemes |
| Remaining accounts on K1 | Track via inventory and handle via recovery/rehash | Use K2 for new passwords |
| K1 in password history/backups | Enforce key retention and history adapters | Never use K1 to mint new verifiers |
| After K1 cutoff | Stop verifying logins with K1; offer valid recovery | K2 only |

If schemes use **HMAC before or after KDF**, adapters must apply the **exact order used at creation**. Switching key IDs without migrating corresponding verifiers breaks verification or causes downgrades.

**KMS/HSMs do not automatically scrub every secret from application RAM.** Memory retention depends on how APIs materialize keys and buffers; evaluate debugger, permission, and memory-dump exposure separately.

## 15. Backups, Replicas, CDC, and Old-Schema Restores

A migration is not complete merely because the primary production schema changed. Old verifiers still persist in:

- DB snapshots and scheduled backups;
- Un-updated read replicas;
- CDC streams, change logs, data warehouses, and exports;
- Password history, dead-letter queues, and caches;
- Disaster recovery copies and test environments holding sensitive data;
- Diagnostic dumps captured during the migration.

### 15.1. Why Do Old Backups Remain Risky?

A backup containing low-cost bcrypt or legacy SHA-1/PBKDF2 verifiers still aids **offline guessing** even after production switches to Argon2id. Shutting off legacy readers in production **does not erase backup copies**. Enforce encryption, download restrictions, retention limits, and retirement plans.

### 15.2. Restores Can "Revive" Old Passwords

If a user had P1 yesterday and changed to P2 today, restoring yesterday's snapshot and accepting logins directly can make **P1 valid again**, even if both P1 and P2 used Argon2id. That is a **credential state rollback**, not an algorithm bug.

DR runbooks must:

1. Identify the backup checkpoint and post-checkpoint changes, resets, and revocations.
2. Reconcile credentials/epochs/tokens that must not regress; lacking newer trusted state, require **policy-driven resets/recovery**.
3. Verify schema versions of images/DBs after restore; never re-enable legacy parsers/writers merely for an older snapshot.
4. Test accounts with passkeys/SSO, password history, sessions, and MFA—not just a single happy-path login.
5. Protect backups as sensitive assets; never upload raw verifier snapshots to support tickets.

**Restoring a DB to a valid transactional state does not prove security state is current.**

## 16. Observability and Migration Completion Evidence

### 16.1. Useful Metrics

| Metric / Event | Purpose | Never Include |
| --- | --- | --- |
| `schema_migration_phase` | Expand/backfill/switch/contract per region | Connection strings with passwords |
| `credential_backfill_processed_total` | Committed rows by batch/format | Raw encoded verifiers |
| `credential_backfill_failed_total` | Unknown formats, missing metadata, DB errors | Passwords and raw hashes |
| `credential_current_format_count` | Current verifier inventory by format | Emails/user IDs as metric labels |
| `credential_writer_policy_version` | Detect services still writing older formats | Pepper material |
| `auth_password_verify_outcome` | MATCH/MISMATCH/ERROR by algorithm family | Candidates, hashes, OTPs |
| `auth_rehash_cas_conflict_total` | Races across rehash/change/reset | Tokens or PHC strings |
| `credential_epoch_propagation_lag` | Measure event/revocation propagation delay | Session tokens |
| `db_migration_lock_wait_ms` | Track DDL/backfill lock waits | Sensitive full SQL bind values |
| `db_replica_lag_ms` | Backfill impact and stale-read exposure | Raw DB rows |
| `auth_legacy_after_cutoff_total` | Remaining legacy code/data usage | Account identifiers in labels |

**Never treat `legacy_verify_success=0` for seven days as proof zero legacy records remain.** Dormant accounts, passwordless-first accounts, DR regions, and idle workers still exist.

### 16.2. Evidence Required Before CONTRACT

1. Every service able to handle logins/credential reads **understands the current schema/format**.
2. Every writer has **stopped emitting legacy schemas/formats**, including admin/import/worker/DR flows.
3. Current verifier inventory documents remaining formats, login states, classification errors, and recovery paths.
4. Backfill committed completely, with zero lost batch states or mis-overwritten records.
5. New constraints are **validated** against target data, not merely created `NOT VALID`.
6. Password history and legacy parsers have explicit retention decisions.
7. Backups/CDC/ETL/DR have been inventoried without falsely claiming all legacy data is gone.
8. Code/DB rollbacks cannot resurrect revoked passwords or sessions.
9. Metrics/alerts for KDF latency, errors, rate limits, replica lag, and CAS conflicts sit within approved thresholds.
10. An owner formally approves go/no-go and cutoff dates, not merely "script finished."

## 17. Protecting Data and Permissions During Migrations

Migration services often hold elevated DB privileges, creating an expanded attack surface.

### 17.1. Least Privilege and Dedicated Accounts

- Separate **schema migrator** (DDL) and **backfill worker** (scoped column updates) roles when feasible.
- Runtime apps must not hold `ALTER TABLE`, `DROP TABLE`, or bulk backup read access.
- Backfills never need plaintext passwords; they move only verifiers and metadata.
- All credential data access uses TLS, authentication, auditing, and authorized query scopes.
- Manage DB connection secrets via secret managers—never in CLI flags, Git-committed scripts, notebooks, or debug logs.

### 17.2. Logging on DDL/Backfill Failures

SQL loggers, APM tools, and exception stacks can accidentally capture **bind parameters** containing `legacy_hash`, `encoded_verifier`, or reset tokens. Enforce field allowlists and redaction **at the source** rather than relying on manual ticket cleanup.

A backfill job should emit:

```json
{
  "migration_id": "credential-schema-expand-v2",
  "batch_id": "batch-0042",
  "rows_updated": 500,
  "legacy_format_family": "bcrypt",
  "status": "committed",
  "duration_ms_bucket": "100-250"
}
```

Never log raw `password_hash`, salts, pepper, plaintext passwords, or sensitive account identifiers. In this example, `duration_ms_bucket` and batch metadata are **synthetic samples**, not real measurements.

### 17.3. Never Create a Second Password Store in Staging

Test migrations using **synthetic verifiers generated from dummy passwords**, sample schemas, and synthetic workloads. When format bugs on production data must be analyzed, enforce strict authorization and isolation—never copy full credential DBs to personal dev environments just because "passwords are hashed."

## 18. Rollback Planning Without Downgrading Security

### 18.1. Code Rollbacks and Data Rollbacks Differ

| Issue Found | What Can Roll Back | What to Avoid |
| --- | --- | --- |
| Password change/reset UI bug | UI/frontend or compatible flow | Re-enabling old passwords as a workaround |
| Backfill worker overloading DB | **Pause/throttle worker**, preserve committed data | Blindly restoring an older DB backup |
| Parser bug in new auth reader | Deploy/hotfix **reader still supporting written formats** | Rolling back to binary reading only legacy columns |
| New writer causes errors | Pause new writer and restore compliant writers | Writing new passwords as weak bcrypt |
| Premature constraint blocks valid flows | Adjust migration/constraints with approval | Removing all verifier checks permanently |
| KMS pepper version unavailable | Fix permissions/key availability; recover as needed | Dropping pepper/HMAC or swapping wrong keys |
| DB restore exposes older `credential_epoch` | Controlled reconciliation/recovery | Issuing sessions for revoked epochs and passwords |

Never "roll back data" by copying `legacy_hash` back over current verifiers for accounts that **already changed/reset passwords**. Any schema rollback must **preserve current credential states** and respect which binaries can read already-created records.

### 18.2. Points of No Easy Return

Once a writer creates **Argon2id current verifiers** unreadable by older code, reverting to older images breaks compatibility. Once a user changes P1 → P2, **you have no authority to revert to P1** to "simplify migration."

Therefore prepare **forward-compatible rollbacks** before switching: keep newer readers or hotfix-ready readers, protect DB versions, and provide verified recovery if a cohort cannot log in.

## 19. Testing Schema Migrations

### 19.1. Functional and Compatibility Matrix

| Scenario | Required Outcome |
| --- | --- |
| Old app running after EXPAND, before SWITCH | Does not break from premature nullable/constraint rules |
| New reader reads un-backfilled legacy row | Verifies with old scheme **only while transition permits** |
| New reader reads backfilled row still on bcrypt | Verifies bcrypt with stored params; not labeled Argon2id |
| New writer creates new password | Writes only approved target format + salt/cost |
| Backfill job runs twice | Idempotent; never overwrites updated current verifiers |
| Backfill collides with concurrent password reset | Row lock/CAS prevents reverting reset |
| Row has verifier yet lacks format | `INVALID_VERIFIER`, no blind fallback |
| Row has no password yet SSO enabled | Schema/constraints cleanly allow passwordless state |
| Old reader encounters migrated column/format | Rollout gates **block** this before SWITCH |
| Abnormal Argon2id PHC `m/t/p` | Never allocates RAM/CPU outside bounds on verify |
| Legacy bcrypt with input over 72 bytes | Matches stored legacy library/version behavior |
| PBKDF2/scrypt record with unusual encoding | Parser reports internal error, not mismatch |
| Password history still holds bcrypt after cutoff | Never silently bypasses reuse checks |
| Used or expired password reset token | Commits no new verifier, epoch, or outbox event |
| Rehash matches yet fails CAS | Never overwrites newer password; revalidates auth |
| Post-migration restore of old backup | Never re-accepts revoked credentials/tokens |
| DR region running old image | Blocked by compatibility gate before taking traffic |
| KMS outage when legacy pepper needed | Fails safely; never drops pepper or picks weak scheme |
| Mandatory DDL constraint conflicts with data | Caught before `VALIDATE` / `NOT NULL` |
| Logs/APM during backfill | Zero plaintext, raw verifiers, pepper, or tokens |

### 19.2. Load and Failure Testing

- Run batched backfills on large **synthetic** datasets, measuring lock waits, WAL, replica lag, transaction duration, and throughput.
- Inject mid-batch failures: worker restarts, DB failovers, network drops, batch retries; confirm **idempotency**.
- Combine concurrent logins, rehash-on-login, reset tokens, and password history inserts; check **revision/epoch** integrity and transaction outcomes.
- Test rolling deploys with partial pod readiness; **writers stay disabled until full reader coverage**.
- Load-test KDF concurrency to prevent CPU/RAM exhaustion when verify + rehash run together.
- Inject delayed, duplicated, and out-of-order outbox events; cached epochs must never regress.
- Rehearse locking DDL on large tables in production-like environments to plan timing, timeouts, and rollbacks.
- Verify cleanup/retention and legacy adapter retirement criteria rather than watching `rows_updated` alone.

### 19.3. Sample Go/No-Go Criteria

| Question | GO If | NO-GO If |
| --- | --- | --- |
| Do all readers understand the new schema? | Every traffic-capable node, including DR, is ready | Any binary only reads legacy columns/formats |
| Are legacy writers still running? | None, verified across all flows | Imports/admin/resets still write legacy |
| Are backfill errors resolved? | Classified/handled with recovery paths | Unknown errors arbitrarily assigned formats |
| Are CAS/epochs tested? | Concurrent changes/resets never overwritten | Races can revive P1 after P2 |
| Do constraints support SSO/passkeys? | Schema truth table and data validation pass | `NOT NULL` blocks valid accounts |
| Is a non-downgrading rollback ready? | Rollback builds read current verifiers; recovery ready | Requires re-enabling weak bcrypt/SHA-1 or restoring stale snapshots |
| Are backups/history inventoried? | Retention and owner approvals signed off | Dropping columns mistaken for purging all verifiers |
| Is monitoring sufficient? | Tracks formats, errors, batches, locks, KDF, and replica metrics | Debugs by logging passwords/hashes |

## 20. Common Design Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Adding `argon2id_hash` column and copying bcrypt into it | Mislabels algorithm on data | Use neutral `encoded_verifier` + accurate `verifier_format` |
| Updating `iterations`/Argon2id cost via SQL | Does not recompute KDF; breaks verification | Rehash only from verified passwords |
| Hashing old bcrypt strings with Argon2id | Hashes the **old hash**, not the original password | Verify bcrypt then rehash candidate, or reset |
| Dropping legacy column right after deploying one new pod | Other services cannot read new schema yet | Expand, roll out readers, switch, contract |
| Enabling new writer while old readers still serve traffic | Node-dependent logins; may accept old passwords | Compatibility gates and reader coverage |
| Indefinite dual-writing of new and legacy hashes | Two sources of truth, prolongs weak hashes | Single writer and bounded cutoff |
| Falling back to legacy column when `encoded_verifier` errors | Can revive reset passwords | Fall back only when **un-backfilled**, per policy |
| Backfilling millions of rows in one transaction | Massive locks, WAL, replica lag, and rollbacks | Batches, idempotency, load measurement |
| Assigning `credential_epoch=1` everywhere ignoring history | Can roll back revoked states | Preserve existing counter semantics, reconcile |
| Rehash update without `WHERE revision` | Race revives old passwords | CAS/revalidation |
| Rehash bumps epoch like password change | Unnecessarily logs out sessions | Separate `verifier_revision` and `credential_epoch` |
| Reset commits hash without atomic token/event handling | Double-used tokens, split state | Transactions/outbox, single-use tokens |
| Table-wide `NOT NULL` when SSO-only accounts exist | Breaks passwordless accounts | Conditional constraints per policy |
| Keeping `legacy_hash` as permanent source of truth | Nodes can read divergent states | One current verifier authority |
| Indexing raw hashes to "detect duplicate passwords" | Salts differentiate hashes; widens leak surface | Index identifiers; check reuse via KDF verify |
| Dumping credential DB to staging for tests | Creates sensitive secondary store | Synthetic data and restricted environments |
| Logging raw PHC/bcrypt hashes per batch | Builds offline-crackable repository | Log format family, counts, batch IDs |
| Restoring old DB snapshots post-reset without reconciling | Revives revoked credentials | Epoch-aware DR plans and authoritative reconciliation |
| Treating `backfill_done=100%` as total completion | Misses dormant/history/backups/old writers | Multi-source inventory + evidence |
| Removing all bcrypt support while history still needs it | Silently skips reuse or breaks password changes | Dedicated history-only adapter/retention |

## 21. Scenario Exercises with Solutions

### Exercise 1 — Copying Bcrypt into an Argon2id Column

**Prompt:** A migration runs `UPDATE users SET argon2id_hash = password_hash` when `password_hash` is bcrypt. Has the algorithm upgrade succeeded?

**Solution:** No. It merely moved bcrypt strings into a misnamed column. Use a neutral column name and accurate `verifier_format='bcrypt-legacy'`. Switching KDFs requires verifying user passwords and rehashing, or performing authorized resets.

### Exercise 2 — Adding `NOT NULL` Too Early

**Prompt:** 40% of DB rows are not yet backfilled, alongside SSO-only accounts. An engineer sets `encoded_verifier NOT NULL` right away. What is the risk?

**Solution:** Migrations and writes fail or block valid accounts. Expand nullable columns, backfill by state, and use a conditional constraint on `password_login_enabled` or a separate credentials table before validating.

### Exercise 3 — Two Service Versions Running Together

**Prompt:** Reader A understands the new schema; B reads only `legacy_hash`. Writer A begins writing Argon2id into `encoded_verifier`. What happens to users logging in via B?

**Solution:** B either misses the new password or accepts the old hash still sitting in the legacy column. Before switching, deploy compatible readers across **every node and DR region** and drain old readers from traffic.

### Exercise 4 — Backfill Collides with Password Reset

**Prompt:** Backfill job reads legacy verifier P1. The user resets to P2. Then the job writes its P1 snapshot into the new column. What controls are missing?

**Solution:** Row locks/CAS, verifying current verifier remained unset/unchanged, and single-writer authority. Never overwrite P2; resets and migrations need clear transaction ordering and version checks.

### Exercise 5 — Raising Cost via SQL

**Prompt:** A PBKDF2 record stores 200,000 iterations while target policy demands 600,000. A developer updates the `iterations` column to 600,000 without knowing the original password. What happens?

**Solution:** PBKDF2 verification runs the wrong round count and rejects valid passwords. Verify using the old parameters first, then build a new verifier from the valid supplied password and a fresh salt.

### Exercise 6 — Rehashing Logs Everyone Out

**Prompt:** The service bumps `credential_epoch` when auto-upgrading Argon2id costs, invalidating sessions on every login. How do you fix this?

**Solution:** Separate `verifier_revision` (for CAS) from `credential_epoch` (for real authority changes). Rehashing the same password normally bumps only revision, leaving epoch untouched.

### Exercise 7 — Password Reset Before Rehash Completes

**Prompt:** Request A verifies bcrypt P1; B resets P1 to P2 and commits; A tries to write its Argon2id verifier for P1. Why is CAS essential?

**Solution:** Without conditional updates, P1 revives after reset. A must CAS against observed revision/epoch; on conflict, discard the write and revalidate state before creating a session.

### Exercise 8 — Accounts Without Password Login

**Prompt:** Some users authenticate solely via passkeys and have no password verifier. A DBA wants every row to enforce `encoded_verifier NOT NULL`. Is that right?

**Solution:** No, if password credentials are optional. Model `password_login_enabled=false`/credential types explicitly with conditional constraints; never insert fake hashes to satisfy `NOT NULL`.

### Exercise 9 — History Still Contains PBKDF2

**Prompt:** Current hashes are Argon2id while `password_history` holds PBKDF2. The team deletes all PBKDF2 parsers and ignores failed history entries on password change. What is the risk?

**Solution:** Reuse policies are silently bypassed. Keep a bounded history-only verifier for the retention period, or update retention policies with explicit approval and documented limits.

### Exercise 10 — Batch Migration and Replica Lag

**Prompt:** One SQL transaction updates 10 million rows, spiking replica lag and timing out logins. How should this improve?

**Solution:** Use small batches with idempotency/retries while monitoring WAL, lock holds, queues, replication lag, vacuuming, and job pacing. Benchmark on production-like load so KDF/DB resources never saturate.

### Exercise 11 — Missing Schema Metadata

**Prompt:** A row has `encoded_verifier` populated yet `verifier_format` is null. The reader falls back to `legacy_hash` and accepts old P1. What went wrong?

**Solution:** A malformed new verifier must trigger **ERROR/recovery**, never fallback to legacy columns where replaced passwords might survive. Add paired constraints and strict server verification rules.

### Exercise 12 — Rolling Back to Too-Old Image

**Prompt:** Once 20% of accounts hold Argon2id in the new schema, an SRE rolls the Auth API back to an image that reads only old columns. Is this rollback safe?

**Solution:** No. The old image is incompatible—either rejecting P2 or accepting old P1. Roll back UI/hotfix changes using binaries that still read the new format; preserve the source of truth and controlled recovery.

### Exercise 13 — PostgreSQL `NOT VALID`

**Prompt:** A DBA adds `CHECK (...) NOT VALID` assuming new rows skip validation until `VALIDATE CONSTRAINT` runs. Correct?

**Solution:** Incorrect. In PostgreSQL, `NOT VALID` defers checking **existing** rows; all new `INSERT/UPDATE` rows must still satisfy the constraint immediately. Backfills running afterward must write valid pairs.

### Exercise 14 — Putting Pepper Keys in the DB

**Prompt:** To simplify migration, a script author proposes adding `pepper TEXT` to each row storing the active key. Why is this dangerous?

**Solution:** Storing keys alongside verifiers erases pepper's isolation benefit. Store only a **non-secret key/scheme version**; keep key material in a secret manager/KMS/HSM per policy with rotation/recovery plans.

### Exercise 15 — DR Restores Pre-Reset Snapshot

**Prompt:** Backup holds P1/epoch 5 while pre-incident primary held P2/epoch 6. DR restores the backup and allows sessions via P1. How should this be fixed?

**Solution:** Reconcile credentials and revocations/epochs newer than the snapshot, or enforce safe resets whenever current state cannot be proven. A technically valid DB restore is not automatically a security-valid state.

### Exercise 16 — Migration Logs Contain Hashes

**Prompt:** A worker logs `user_id, legacy_hash, new_verifier` for every row to aid debugging. Is the convenience worth the risk?

**Solution:** No. This builds an offline-crackable verifier archive. Log only batch IDs, format families, row counts, error categories, and latencies; debug using synthetic data.

### Exercise 17 — Zero Legacy Traffic

**Prompt:** For 90 days, zero successful bcrypt verifications occurred. Can legacy columns and parsers be deleted right away?

**Solution:** Not sufficient evidence alone. Dormant accounts, history entries, replicas, DR copies, idle workers, or un-backfilled rows may remain. Run multi-source inventory, recovery readiness checks, dependency audits, and retention reviews before CONTRACT.

## 22. Implementation Checklist and Completion Criteria

- [ ] Inventoried **legacy schemas, format IDs, algorithms, salts, costs, encodings, and pepper schemes** across all record types.
- [ ] Clearly separated **schema moves**, **format re-encodings**, **KDF rehashes**, and **password changes/resets**.
- [ ] Finalized target schema supporting accounts with and without password logins without forced `NOT NULL` errors.
- [ ] Encoded verifiers accurately preserve algorithm/salt/cost; clients never choose verification algorithms.
- [ ] Enforced **one authoritative current credential source of truth** without competing active password columns.
- [ ] EXPAND phase adds nullable columns and phased constraints compatible with running legacy code.
- [ ] Every reader, region, and DR node **understands new schemas/formats before writer SWITCH**.
- [ ] Every writer (registration, change/reset, import/admin, batch) creates verifiers strictly per new policy.
- [ ] Backfills copy **intact verifiers and accurate metadata**, never re-hashing old hashes or editing costs via SQL.
- [ ] Batched backfills support retries/idempotency, monitor locks/WAL/replica lag, and never log raw verifiers.
- [ ] Unknown/malformed verifiers fail safely rather than falling back blindly to legacy fields.
- [ ] Argon2id/bcrypt/scrypt/PBKDF2 verify using **stored parameters** under resource bounds and KDF concurrency caps.
- [ ] Rehash-on-login uses a fresh salt post-MATCH and **CAS on revision/epoch**, preventing revival of reset passwords.
- [ ] Password change/reset increments epoch and manages history, single-use reset tokens, and outbox transactions reliably.
- [ ] Password history (if enabled) defines formats/retention and never silently skips reuse checks when legacy parsers retire.
- [ ] Pepper stores only **key version/scheme references**, never key material inside the DB.
- [ ] Never index plaintext or raw verifiers to "find duplicate passwords"; index identifiers and metadata only when justified.
- [ ] Validate constraints post-backfill; control DDL locks/versions and avoid bundling massive migrations in one transaction.
- [ ] Code/DB rollbacks **never downgrade** algorithms or revive revoked credentials/tokens.
- [ ] Caches/replicas/sessions enforce freshness, CAS, epochs, and event idempotency aligned to multi-region threat models.
- [ ] Backups/CDC/ETL/DR/history are inventoried, encrypted, access-restricted, and retention-governed.
- [ ] Metrics/audits record only formats, counts, policies, outcomes, and batch/latency stats; **no passwords, verifiers, pepper, or tokens**.
- [ ] Thoroughly tested rolling deploys, backfill retries, concurrent changes/resets, SSO-only, KMS failures, stale replicas, and backup restores.
- [ ] Go/no-go and CONTRACT rest on **evidence of data/service coverage, recovery readiness, validated constraints, rollbacks, and operational telemetry**.
- [ ] Post-migration regression tests block legacy writers or schema readers from returning via future deploys/rollbacks.

**Completion criterion:** You can design a password-hashing schema migration that **preserves login access without weakening security**: expanding compatible columns/constraints, backfilling verifiers and metadata intact without plaintext, ordering reader/writer rollouts, rehashing only verified passwords, guarding changes/resets with CAS and transactions, governing history/pepper/backups/DR, and retiring old schemas on hard evidence—**never mistaking structural DB edits for KDF algorithm upgrades**.

### References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, bcrypt, scrypt, PBKDF2, salts, pepper, work factors, and verifier upgrades.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): verification, reauthentication, neutral errors, rate limiting.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset tokens, single-use, and recovery.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): sessions/tokens and revocation.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): permissions, pepper/KMS, and rotation.
- [PostgreSQL — ALTER TABLE](https://www.postgresql.org/docs/current/sql-altertable.html): `NOT VALID/VALIDATE` constraints, DDL operations, and locks.
- [PostgreSQL — CREATE INDEX](https://www.postgresql.org/docs/current/sql-createindex.html): `CONCURRENTLY` and non-transactional execution requirements.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): lock modes and workload impact.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `hash`, `verify`, `check_needs_rehash`.
- [Martin Fowler — Parallel Change](https://martinfowler.com/bliki/ParallelChange.html): expand-contract pattern for multi-version compatible changes.
