# Replicas and Read-Only

**Replicas and read-only** in authentication system databases concern how **password records are replicated** and how read operations are structured while ensuring **changed/reset passwords are truly revoked**, sessions are never issued from stale data, and password hash upgrades remain intact. Read replicas can scale read capacity, improve availability, and separate application permissions, yet **they do not guarantee freshness at the moment access decisions are made**.

This article belongs to the **Database** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module scope covers storing and verifying passwords with **Argon2id, bcrypt, scrypt, and PBKDF2**, per-hash salts, cost tuning, hash upgrades, and protecting logins against offline guessing. Placing password hashes into topologies with a **primary database**, **read replicas**, caches, and multiple deployment regions requires careful design around **replication lag, read consistency, conditional updates, login sessions, and secrets inside data copies**.

> **Principle:** a replica may hold structurally valid password hashes yet still **lack the latest credential state**. For authentication or authorization decisions requiring immediate knowledge that a password/MFA factor was revoked, use a **state source with matching consistency guarantees** (typically the primary/authoritative store) or a strong credential-version/revocation verification protocol. Never treat `read_only=true` or "usually tiny" replica lag as proof of safe authentication.

## 1. What Are Primary, Read Replica, and Read-Only Really?

A typical database topology includes:

- **Primary/writer:** receives authoritative writes such as creating password hashes, changing passwords, incrementing `credential_version`, revoking authenticators, or updating metadata.
- **Read replica:** copy serving read queries; receives changes from primary via **synchronous or asynchronous** replication depending on engine and configuration.
- **Read-only connection/role:** a DB connection or user restricted from write operations. This restriction is an **access permission**, not a guarantee that data is up to date.
- **Authoritative credential state:** current state the system must rely on when making authentication decisions. Usually hosted by the writer, though architectures may use strongly consistent stores or other consensus mechanisms.

```mermaid
flowchart TD
    U["Client"] --> L["Login / auth service"]
    L --> P[("Primary DB / authoritative credential store")]
    P -->|"Replication (may lag)"| R1[("Read replica A")]
    P -->|"Replication (may lag)"| R2[("Read replica B")]
    S["Signup / password reset / credential change"] --> P
    L -.->|"Some read workloads"| R1
    L -.->|"Some read workloads"| R2
    L --> K["Password KDF verifier"]
    L --> V["Session / revocation state"]
```

**Key point:** user-entered passwords **do not need to be written to the database** to be verified. The auth service reads the **password record**—encoded hash, algorithm, salt/cost, and metadata—runs the KDF inside the auth service or a controlled verifier, and decides whether it matches. Password hashing is a **one-way** derivation, not ciphertext decrypted to obtain the original password.

### Two Types of "Read-Only" That Must Not Be Equated

| Concept | What It Guarantees | What It **Does Not** Guarantee |
| --- | --- | --- |
| DB connection with `SELECT` only | App cannot directly `UPDATE` via that role | Latest record, nor leak immunity if account is compromised |
| Physical/logical read replica | Holds a replicated copy of data | Always caught up with primary at every instant |
| `READ ONLY` transaction | No writes within the transaction per DB rules | Latest snapshot or linearizable reads |
| Cache with TTL | Data reusable for a bounded window | Immediate enforcement of password/MFA revocation |
| Primary read under consistency contract | Can deliver authoritative state per implementation | Automatically resolving races between verify and session issuance |

Distinguish **read permission**, **data freshness**, and **atomicity of grant decisions**—they are three independent properties.

## 2. Why Is Replica Lag a Security Risk in Authentication?

Under asynchronous replication, the primary can acknowledge a committed transaction **before a replica applies it**. Thus, for some window, primary and replica hold two different versions of a password record.

Suppose an account initially holds password hash `H_old`. The user resets their password successfully, the writer commits `H_new`, yet the replica lags behind:

```text
Time          Primary (writer)            Read replica
---------     ----------------            -----------------
t0            password_hash = H_old        H_old
t1 RESET      password_hash = H_new        H_old  (log not applied yet)
t2 LOGIN      H_new                        H_old  (lagging)
t3            H_new                        H_new  (caught up)
```

If a login request at `t2` reads the replica and an attacker submits the **old password**, the KDF matches `H_old` and issues a session even though that password was just revoked on the primary. **The verifier had no cryptographic bug**: it verified an authentic hash, yet acted on a **stale record**.

This is why **replication lag is not merely a UX annoyance** ("wait a bit after changing your password")—it can open a **window accepting superseded credentials**.

### Distinguishing Two Failure Directions

| Request and Read Source | Possible Consequence |
| --- | --- |
| User submits **new password** while replica still holds `H_old` | Rejected despite entering the right new password; availability/UX bug |
| Attacker submits **old password** while replica still holds `H_old` | May receive a session violating revocation; **security risk** |
| User resets MFA while replica holds old MFA state | May accept revoked authenticator or reject new one |
| Admin disables account on primary, replica un-updated | May issue sessions for a supposedly locked account |
| Rehash raises cost while password stays unchanged | Older KDF record used longer; usually migration pacing rather than secret change |

**Never use average lag or replica lag under an observed threshold** as absolute proof that stale reads cannot happen. Measurements carry reporting delay, sampling gaps, network partitions, and failover anomalies.

## 3. Classifying Auth Data by Required Consistency Level

Not every `SELECT` in an auth service has to hit the primary. Rather than banning all replicas, classify the **impact of reading a stale version**.

| Data or Action | Stale-Read Sensitivity | Design Choice |
| --- | --- | --- |
| Display name, avatar, non-sensitive content | Usually low | Replicas or TTL caches are fine |
| Device list for display only | Context-dependent | Replica acceptable if not governing access |
| Password hash at login | **High** right after password change/reset | Prefer authoritative read or strong **freshness/revocation gate** |
| `credential_version`, locked/disabled flags | **Very high** | Read from sufficiently consistent source when granting sessions/rights |
| MFA factors and revocation state | **High** | Never rely on lagging copies to accept removed factors |
| Consumed raw reset tokens | **Very high** | Verify and consume once via atomic transaction on authoritative store |
| Password change / recovery email edit | **Very high** | Write on authoritative writer with policy checks and transactions |
| Algorithm/cost inventory for dashboards | Usually low | Replica or batch acceptable with lag caveats |
| Rehash rate and load analytics | Usually low | Read-only analytics replica if permissions/data protection hold |

**Pragmatic architectural guidance:** default to the **primary/authoritative credential store on authentication paths**; reserve replicas for freshness-tolerant reads or analytics. If scale forces verifying from replicas, design an explicit **credential-version verification protocol** instead of just swapping DB endpoints.

### Decisions Requiring Strong Consistency

Pay special attention to **privilege-loss events**: password reset, password change, passkey deletion, MFA removal, account disablement, compromise detection, and session revocation. Here, **refusing stale state** outweighs saving a few milliseconds of read latency.

## 4. What Must a Password Record Store So Multiple Nodes Verify Correctly?

A self-describing password record lets every node interpret it identically even as default costs or algorithms evolve.

| Field | Example | Purpose |
| --- | --- | --- |
| `account_id` | Internal ID | Links record to account |
| `password_hash` | Argon2id PHC or encoded bcrypt | Tag, salt, library-supported parameters |
| `scheme` | `argon2id` / `bcrypt` / `scrypt` / `pbkdf2-hmac-sha256` | Selects verifier |
| `text_profile` | `nfc-utf8-v1`, `raw-utf8-v1` | Reconstructs exact password bytes |
| `hash_policy_id` | `argon2id-v4` | Drives rehash/anti-downgrade policy |
| `password_record_version` | Integer incremented on record edits | CAS between rehash and reset |
| `credential_version` | Integer incremented when secret/authority changes | Revokes/rejects old sessions |
| `credential_changed_at` | Server timestamp | Auditing and age policy, **never replaces version** |
| `pepper_key_id` (if used) | Managed key reference | Selects right secret from KMS/HSM |

For Argon2id, PHC normally encodes `argon2id`, version, `m/t/p`, salt, and tag. Encoded bcrypt hashes hold prefix, cost, salt, and output. Self-managed scrypt/PBKDF2 may need separate `N/r/p` or `iterations/PRF/salt/digest` columns, or a versioned record format.

### Illustrative SQL with Metadata and Versions

```sql
-- PostgreSQL-style DDL PSEUDOCODE, adapt to real schema/DB.
CREATE TABLE account_credentials (
    account_id              BIGINT PRIMARY KEY,
    password_scheme         TEXT NOT NULL,
    password_hash           TEXT NOT NULL,
    text_profile            TEXT NOT NULL,
    hash_policy_id          TEXT NOT NULL,
    password_record_version BIGINT NOT NULL DEFAULT 1,
    credential_version      BIGINT NOT NULL DEFAULT 1,
    credential_changed_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    pepper_key_id           TEXT NULL
);
```

This is only a **storage template**: it omits domain constraints, foreign keys, MFA lifecycles, locks, and tenant policies. Not every KDF packs all metadata into **one** `password_hash` string; multi-scheme setups need clear **read/write adapters**. Cost values read from records must be **validated prior to running the KDF**, never trusting the DB as unbounded input.

**Avoid conflicting duplicate metadata:** if `password_scheme='bcrypt'` yet `password_hash` starts with `$argon2id$`, the verifier must **reject the inconsistent record**, never try both and pick whichever "seems to work."

## 5. Why Password Hashing Does Not Use Replicas to "Distribute Plaintext"

The server typically executes:

```text
Candidate password (temporary input)
      |
      v
Per text profile: Unicode -> UTF-8
      |
      v
Password KDF.verify(candidate, stored encoded hash)
      |
      v
MATCH / MISMATCH / TECHNICAL ERROR
```

Password hashing is **one-way**, unlike decryptable encryption; there is no reason to send plaintext passwords to the database or replicate plaintext across replicas. The auth service reads the **stored record** to verify, then clears candidate password buffers it owns when no longer needed.

**Salt** is unique randomness per hash produced by a **CSPRNG** and typically stored inside the encoded hash; it is **not a secret** and never needs "cluster-wide single-salt synchronization." **Pepper**, if used, is a server-side secret kept in KMS/HSM/secret manager—**never stored alongside password hashes** on primaries or replicas.

### Replication Expands the Hash Exposure Surface

A dump from either primary or read replica can contain:

- Argon2id/bcrypt PHC strings, salts, costs, and tags;
- scrypt/PBKDF2 records with salts, iterations/`N/r/p`, and digests;
- Account metadata, login identifiers, version history;
- MFA/recovery flags if the schema replicates within the same database.

Attackers can extract hashes from **any replica** to guess offline on private machines. **Read-only status does not prevent extracting password hashes.** Therefore:

- Enforce least privilege, TLS, network segmentation, and monitoring on **every replica**, not only the writer.
- Encrypt storage/backups properly; restrict snapshot and replication-log access.
- Avoid creating extra analytics replicas containing credentials unless truly required.
- Never log plaintext passwords, raw reset tokens, pepper, or full encoded hashes into centralized logging.
- Use Argon2id/scrypt/bcrypt/PBKDF2 with proper salts/costs to **limit offline guessing efficiency**, while still protecting hash records from theft.

**API rate limiting does not slow an attacker testing hashes extracted from a replica**: those attempts execute offline outside your system.

## 6. Three Strategies for Reading Password Records and Their Trade-Offs

### Option A — Read Authoritative Store During Authentication

Every login reads from the primary/authoritative source; password resets/changes update that same source.

**Advantages:** easy to reason about, avoids replica stale reads, straightforward to combine account status/credential version checks at the decision point. **Costs:** higher read load on the writer, cross-region latency impact, capacity/availability demands, and transaction design.

**Caveat:** reading the primary at the start **does not automatically eliminate races** if a reset occurs **after the read but before session issuance**. You may still need credential-version checks at commit/issuance, appropriate locking/transactions, and/or version checks when sessions are used.

### Option B — Verify from Replica, Then Recheck Authoritative Version

The auth service reads from a replica, executes the KDF, and **before issuing a session** confirms current account/credential state from the authoritative source. It accepts the result only if the verified hash/record version **remains the active state**.

**Advantages:** offloads part of record reads to replicas. **Costs:** still requires an authoritative check during login; may need re-verification if the replica was stale; adds complexity around races, timeouts, and consistency contracts.

**Warning:** checking `credential_version` with a non-atomic read and then issuing a token still leaves a **TOCTOU** (*time-of-check to time-of-use*) window if the credential changes right after the check. Define a linearization point, control issuance, or verify version/revocation on session usage per policy.

### Option C — Replica-Only, Relying on Low Lag or TTL

Simpler and cheaper on writer load, yet **provides no immediate revocation guarantee**. A changed password can remain accepted across the replication lag window, even when normal lag is tiny.

This option is acceptable only if the product **explicitly evaluates the risk, documents the consistency model, and adds compensating controls**; it should not be the default for sensitive accounts, admin privileges, or immediate reset/revocation commitments.

| Option | Simplicity | Guarantee Right After Password Reset | Notes |
| --- | --- | --- | --- |
| Primary authoritative read | Relatively high | Better when paired with issuance/version control | Must still handle post-read races |
| Replica + authoritative gate | Lower | Strong if gating protocol is sound | Still hits primary and faces TOCTOU |
| Pure replica, lag/TTL-based | Easy initial rollout | No immediate revocation guarantee | Prone to stale-password acceptance window |

## 7. Read-Only Verifiers and Writes Accompanying Login

Login is rarely a purely read-only operation:

- **Rate limiting/failed-attempt counters:** must update attempt budgets in a sufficiently consistent store/Redis mechanism.
- **Account lock/unlock:** modifies sensitive account state.
- **Rehash on login:** after valid verification, writes a new hash with current salt/cost.
- **Last login / risk signals:** logs audits or activity metadata.
- **MFA challenge state:** creating and consuming challenges, OTPs, or recovery codes requires atomic replay prevention.
- **Session issuance/refresh tokens:** writes to session store, tied to credential version.

A read-only connection **cannot execute those writes** on a replica. Designs must **separate read paths and write paths**, rather than letting read-only services silently skip controls.

```mermaid
flowchart TD
    A["Login request"] --> B["Rate-limit / admission control"]
    B --> C["Read sufficiently fresh credential"]
    C --> D["Password KDF.verify"]
    D -->|"Mismatch"| E["Record event / counters per policy"]
    D -->|"Match"| F["Check MFA, state, and credential version"]
    F --> G{"Rehash permitted?"}
    G -->|"Yes"| H["Writer: CAS rehash"]
    G -->|"No"| I["Session issuance gate"]
    H --> I
    I --> J["Issue session per assurance/scope"]
```

**Never use `UPDATE on read-only replica` errors as an excuse to skip lockouts, MFA, CAS, or session revocation.** If a required write path cannot reach the writer, follow an explicit degraded/fail policy instead of pretending the update succeeded.

### Rehashing Does Not Require Keeping Passwords in Replicas

The auth service verifies against the candidate password held **temporarily** in RAM. If an old record needs upgrading, it generates the **new hash from the verified candidate** on the auth service, sending **only the encoded hash and metadata** to the writer for CAS update. Never push plaintext passwords into job queues/brokers, and never let the database compute `hash(password)` by storing plaintext first.

## 8. Conditional Updates: Protecting Resets from Stale Rehashes

A login request can verify an old hash right as a password reset changes the credential. If rehash writes without checking version, it can overwrite the new password.

```text
t0 Login A reads H_old, record_version=7
t1 Login A verifies H_old successfully, begins creating H_upgrade
t2 Reset B writes H_reset, record_version=8, COMMIT
t3 Login A writes H_upgrade without checking record_version
   => H_reset gets overwritten; user loses new password
```

**Enforce compare-and-swap (CAS) on the writer**:

```sql
-- SQL PSEUDOCODE using bound parameters, never string interpolation.
UPDATE account_credentials
SET password_hash = :new_encoded_hash,
    password_scheme = :new_scheme,
    text_profile = :new_text_profile,
    hash_policy_id = :new_policy,
    password_record_version = password_record_version + 1
WHERE account_id = :account_id
  AND password_record_version = :version_read_before_verify
  AND password_hash = :hash_read_before_verify;

-- Commit rehash only when row_count=1.
-- If row_count=0, DO NOT retry overwriting H_upgrade by dropping conditions.
```

**Distinguish two version numbers:**

1. `password_record_version` increments whenever the serialized password record changes, including salt/cost changes during rehash; supports CAS.
2. `credential_version` increments when authentication secrets, methods, or revocation states change, and **can** invalidate old sessions. Rehashing the same password to a newer KDF **does not automatically** require invalidating every session.

Every `change_password`/`reset_password` flow must update versions under the same contract. If reset fails to increment revision, login CAS risks missing edits. When a reset commits between verification and issuance, check `credential_version`/authorization state at session issuance per your consistency contract.

### Preventing Downgrades from Replicas Holding Old Policies

If a replica has not yet reflected a high-cost Argon2id rehash, a node might see an older-cost record and rehash it to a **weaker** hash under an unsynchronized policy. Use a **transition allowlist** and inspect the current record/version on the writer before committing; CAS will reject updates if the writer already holds a stronger record.

Do not rely solely on `hasher.check_needs_rehash` against local defaults; during rolling deploys, older nodes may view newer records as "different config" and try downgrading costs. Policy progression must be an **organizational decision**, never inferred from `m` or `iterations` alone.

## 9. Checking Credential Version and Issuing Sessions: Avoiding TOCTOU

Reading the latest password hash is not the sole guard for authentication. A user can reset their password **right after** the server verifies yet **before** it issues an access token or cookie.

```text
t0  Auth A reads H_old from primary (credential_version=10)
t1  Auth A verifies old password successfully
t2  Reset B commits H_new (credential_version=11)
t3  Auth A issues full session based on version=10
```

There is zero replica lag in this scenario, yet **a TOCTOU bug still occurs** unless the system enforces version/transaction contracts.

### Defining the Decision Point

One pattern can:

1. Run the KDF outside long transactions to avoid holding locks while burning CPU/RAM.
2. Before issuing a session, read/lock current credential state in a short transaction on the authoritative store and **compare against the verified version/hash**.
3. If state changed, **do not issue a session from the stale result**; require re-authentication against the new record.
4. If still valid and all mandatory MFA factors succeeded, create a **session record** stamped with `credential_version` per the designed issuance transaction/protocol.
5. On sensitive session usages, verify the session is unrevoked and its **credential version remains active** per consistency contract, rather than trusting self-asserting JWT signatures alone.

**Never assume checking version once before minting a JWT guarantees immediate revocation.** A password reset can still commit immediately after the JWT is signed; if APIs verify only signatures and `exp` without checking version/revocation, old tokens stay valid until expiry.

### Session Design by Risk Tier

| Management Approach | Effect | Limitation |
| --- | --- | --- |
| Opaque session ID, server-side state | Centralized revocation and version checks | Must ensure consistency of the session store |
| Self-contained signed JWT, long TTL | Fewer state lookups | Hard to revoke immediately if APIs check only signature and expiry |
| Short-TTL JWT + server refresh token | Shrinks lifetime of self-contained tokens | Still no instant cutoff for unexpired access tokens |
| JWT/session carrying `credential_version` checked on sensitive calls | Curbs old-token rights post-reset | Version source must be fresh; stale caches remain risky |
| Session binding + server-side revocation/epoch | Finer-grained control | Requires transactional/replicated revocation state design |

No single mechanism fits every product. The goal is **stating a clear revocation commitment**: immediate, near-immediate within a defined window, or at next refresh. For admin accounts, compromise-triggered resets, or sensitive actions, an acceptance window for old tokens can be a major risk.

### When Should `credential_version` Increment?

Typically when a password actually changes or resets, MFA/passkeys are revoked, accounts are disabled, or security events invalidate credentials/sessions. **Rehashing storage format for the same password** may increment only `password_record_version` without altering `credential_version` if policy does not require invalidating sessions. The two versions serve distinct purposes.

## 10. Python Pseudocode: Verify Then Check Authoritative State

The following example shows **data and permission boundaries**, not a standalone runnable API. It assumes a database abstraction with transactions and a dedicated verifier; `db`, `tx`, `session_store`, and `kdf` must match real system semantics.

```python
# PSEUDOCODE: NOT a verbatim deployable endpoint.
async def login_password_step(identifier: str, candidate: str, deps):
    # 1. Cheap guards before KDF, applied even to non-existent identifiers.
    await deps.rate_limiter.check_login_budget(identifier)
    await deps.input_policy.validate(candidate)

    # 2. Read credential from authoritative source.
    # May read replica only if paired with an equivalent freshness gate later.
    record = await deps.db.read_authoritative_credential(identifier)

    # Never return "user not found" publicly. If using dummy KDF to
    # reduce timing enumeration, it must still pass admission control.
    await deps.kdf_slots.acquire()
    try:
        if record is None:
            await deps.kdf.verify_dummy_candidate(candidate)
            return deps.public_auth_failure()

        # Validate scheme, cost, size, salt/tag, text profile BEFORE KDF.
        deps.policy.validate_record_before_kdf(record)
        matched = await deps.kdf.verify(candidate, record)
    finally:
        deps.kdf_slots.release()
        # Clear owned buffers if any; never put candidate into jobs/logs.

    if not matched:
        await deps.rate_limiter.record_failure(identifier)
        return deps.public_auth_failure()

    # 3. Decision transaction: record/user must still be valid.
    async with deps.db.authoritative_transaction() as tx:
        current = await tx.get_credential_for_update(record.account_id)
        if (
            current.password_record_version
            != record.password_record_version
            or current.credential_version != record.credential_version
            or current.disabled
        ):
            return deps.public_auth_failure()

        # Create only "password verified" state; MFA is not finished yet.
        partial_session = await tx.insert_partial_auth_session(
            account_id=current.account_id,
            credential_version=current.credential_version,
            scope="password_step_only",
        )

    # 4. Use temporary session solely to continue MFA. Never issue full session.
    return deps.start_mfa_or_finish_policy(partial_session)
```

**Limitations of this pseudocode:**

- Lacks concrete **Argon2id/bcrypt/scrypt/PBKDF2** hash verification; that requires the appropriate verifier, record salt/cost, and resource bounds.
- `verify_dummy_candidate()` can narrow timing differences between real and fake identifiers, yet does not make endpoints strictly constant-time. It consumes KDF slots and must not become a DoS vector.
- `rate_limiter` needs reliable multi-node state/counters. Never expose observable rate-limit differences tied to account existence.
- The transaction above is a **desired contract**, not a guarantee that every DB driver makes `get_credential_for_update` and `insert_partial_auth_session` atomic automatically. Apply proper transaction isolation and locking.
- `partial_session` confirms only the password step; upgrading to a full session must require **MFA and rechecking credential version/revocation** at the state transition.
- If the session store resides outside the authoritative DB, there is no automatic distributed transaction. Use an outbox, commit protocol, or version checks on session usage to prevent granting access from uncommitted state.
- If the password changes **after the transaction completes**, revocation policies and enforcement must invalidate newly issued sessions; one login transaction cannot freeze credentials forever.

### Why Avoid Holding Transaction Locks During Argon2id?

Argon2id can consume tens of MiB of RAM and take much longer than typical DB queries. Holding a row lock during the KDF blocks concurrent password resets/changes for that account and invites lock contention/DoS. A helpful pattern is **verifying outside the transaction**, then **rechecking versions inside a short transaction** before creating authorization state. Evaluate full races and session-store consistency.

## 11. Rate Limiting and Lockout Cannot Rely on Stale Read Replicas

Password KDFs make offline guessing expensive, yet **online** brute-force defense still requires rate limiting, MFA/passkeys, credential-stuffing detection, and state controls.

A common broken design:

```text
Auth A reads failed_attempts=3 from replica
Auth B reads failed_attempts=3 from replica
Both A and B allow 2 more attempts
Actual attempt budget exceeded because replica missed recent UPDATEs.
```

Reading `failed_attempts` from a replica **cannot serve as an atomic attempt-limit counter**. Use a rate limiter with sufficiently consistent increment/check operations, or explicit reservations/quotas. Options include Redis scripts/transactions, conditional DB updates, or dedicated rate-limiting services—accounting for distribution, failover, and infrastructure failures.

### Types of State to Distinguish

| State Type | Requirement | Why Plain Replicas May Be Insufficient |
| --- | --- | --- |
| IP/source rate limit | Shared or instance-budgeted quotas/bursts | Multiple nodes let one source multiply attempts |
| Identifier rate limit | No account enumeration, stops spraying | Lagging counters grant extra guesses beyond policy |
| Lockout/risk hold | Lock state effective in login decisions | Lagging replica sees account still unlocked |
| MFA OTP attempt budget | Tight cap preventing short-code brute force | Two nodes simultaneously accept over-limit tries |
| Single-use recovery codes | Atomic consumption/collision control | Stale replica treats used code as unused |

**Never rely purely on hard account lockouts** as the sole defense: attackers can intentionally lock out victims. Combine multiple rate-limit signals with anti-enumeration rules.

### When the Rate Limiter Fails

Never default to "Redis timed out, let all requests run KDFs unthrottled." Define a **resource-capped degraded mode** and clear per-action policies; high-risk operations may need temporary rejection. Never turn infrastructure errors into MFA bypasses or skipped single-use token updates.

## 12. MFA, Recovery Tokens, and Single-Use Operations

An account with a strong password hash can still be compromised via **weak recovery paths**. Tokens and MFA factors frequently require **single-use** or **timely revocation** guarantees.

### Example: Single-Use Reset Token

A design can store **digests/HMACs of high-entropy reset tokens**, purpose, TTL, and consumed status. When a user submits a token, the server must **verify and consume atomically** on the authoritative store.

```sql
-- PSEUDOCODE: validate token/purpose/account outside or inside
-- proper transaction; expiry checked against trusted DB clock.
UPDATE password_reset_tokens
SET consumed_at = now()
WHERE token_id = :token_id
  AND account_id = :account_id
  AND purpose = 'password_reset'
  AND consumed_at IS NULL
  AND expires_at > now();

-- Proceed with reset only if exactly 1 row was updated.
-- Updating password_hash and incrementing credential_version must share
-- the transaction/consistency contract with token consumption.
```

**Never read `consumed_at IS NULL` from a replica and permit reset without an atomic conditional write.** Two requests on two nodes can both observe the token as "unused"; updating afterward without a guard allows multiple uses.

For TOTP codes, replay tracking, attempt limits, and time windows must synchronize per policy; for recovery codes, marking used also requires atomicity. For WebAuthn/passkeys, verifiers must check challenge, RP ID, origin, signature, and UP/UV flags per policy; **challenge state** and revoked credential lists should not rely on lagging replicas when granting access.

### Should Password Reset Automatically Remove MFA?

**Not by default.** Password resets normally replace only the password secret and increment `credential_version`/revoke related sessions. If a user truly lost MFA, require a dedicated high-assurance recovery flow; never let an email reset token automatically strip all passkeys/MFA. Bind such updates with transactions and audits.

## 13. Replica Read Permissions: Read-Only Does Not Mean Harmless

A DB account holding only `SELECT` cannot alter hashes over that connection, yet if compromised it can **read and extract every password hash it is allowed to see**. Those records fuel offline guessing regardless of KDF salting.

### Minimizing Access Permissions

- Separate an **auth verifier role** reading only needed credential fields from a **writer role** handling changes/resets/rehashes.
- Never grant reporting/BI read access to credential tables unnecessarily. Create **credential-stripped views/replicas** for analytics where appropriate.
- Never share one DB superuser across all auth pods; avoid combining read and write privileges without justification.
- Where DB engines support them, use views, column privileges, row-level security, or service boundaries to restrict data. **Do not assume role-name-based RLS suffices** if the application holds bypass rights.
- Protect replication accounts, backup services, CDC connectors, and monitoring agents—they can read far more data than a single app request.
- Enforce TLS/mTLS on app–DB and primary–replica links as platform supports; restrict networks/IPs and manage certificates.
- Protect connection strings, DB secrets, IAM credentials, and rotation lifecycles; never log SQL containing candidate passwords or raw tokens.

### Illustrative SQL Separating Roles

```sql
-- Conceptual PostgreSQL privilege separation example.
-- Evaluate actual schema/table owners and default privileges.
CREATE ROLE auth_reader NOLOGIN;
CREATE ROLE auth_writer NOLOGIN;

GRANT USAGE ON SCHEMA auth TO auth_reader, auth_writer;
GRANT SELECT ON auth.account_credentials TO auth_reader;
GRANT SELECT, UPDATE ON auth.account_credentials TO auth_writer;

-- Individual app roles are assigned via proper operational procedures.
-- Never grant auth_reader update rights just to make rehashing easier.
```

**Caveat:** granting table-wide `UPDATE` to the writer role here is purely illustrative. Production can tighten further with stored procedures, service boundaries, row/column privileges, and auditing. A connection using a reader role against the **primary** remains read-only in privileges, yet delivers different freshness than a reader connection against a **replica**.

### Never Send Credentials into Unneeded Downstream Replication/CDC Logs

Hash edits can appear in **WAL/binlogs, logical replication, CDC events, snapshots, and backups**. Depending on DB setup, old/new values may live in logs or streams. Never route those streams to broadly accessible analytics/queues or long-retention sinks. Enforce policies on **encryption, access rights, replication purpose, TTL, and copy deletion**.

**Never replicate pepper alongside hashes to "have enough data to verify on replicas."** Pepper is a server-side secret managed via an independent key system; database read replicas must never become pepper stores.

## 14. KDFs, Encodings, and Configuration Across Multiple Nodes

A DB replica may copy the **exact encoded hash** yet reading nodes verify differently if they mismatch libraries or input pipelines.

| Metadata/Policy Area | Mismatch Risk | Control |
| --- | --- | --- |
| Argon2id `m/t/p`, PHC version | Node rejects `$argon2id$v=19...` or fails to cap RAM | Verifier allowlist, version compatibility, cost bounds |
| bcrypt prefix/cost | Older/newer nodes handle 72-byte input differently | Test prefixes, legacy profiles, never silently truncate new passwords |
| scrypt `N/r/p/dklen` | Node misreads custom record schema/limits | Versioned metadata, pre-KDF validation |
| PBKDF2 PRF/iterations | Node uses current default instead of record rounds | Read PRF/iterations from record; never compare raw hashes blindly |
| Unicode normalization | Node A uses NFC, Node B uses raw UTF-8 | Per-record `text_profile`, cross-platform test vectors |
| Pepper key strategy | One node holds key v2 while another lacks it | Provision KMS/secret access and per-record key IDs |
| Current creation policy | One node still writes lower cost | Verifier-first rollout, policy epochs, anti-downgrade |

### What Never to Do

```python
# ANTI-PATTERN: calling current policy to generate a new hash and comparing raw strings.
new_hash = argon2_current.hash(password_candidate)
if new_hash == stored_hash:
    login_success()
```

Because `hash()` generates a fresh salt every call, two encoded hashes differ even for the right password. Use the **right algorithm's verifier** with the **stored record's** salt/cost metadata, such as `PasswordHasher.verify(stored_phc, candidate)` for Argon2id.

When changing algorithms, **you cannot "decrypt" old hashes** to obtain original passwords; only after successful verification can you rehash from the candidate password. When replicas hold legacy records, upgrades require **writer CAS** and must never downgrade costs to match older node configs.

## 15. Failover and Multi-Region: Promoting a Replica Is Not Automatically Safe

When the primary fails, orchestration can **promote** a replica to become the new writer. Yet if the promoted replica **has not applied every transaction committed by the old primary**, credential state after failover can **regress**.

### Dangerous Example

```text
Primary A committed:
  t1: User resets password -> H_new; credential_version = 42
  t2: A loses connectivity / goes down

Lagging Replica B holds only:
  H_old; credential_version = 41

Failover promotes B as new primary:
  post-failover provisional/effective state = H_old, version 41
```

If B is immediately treated as authoritative and accepts the old password, a reset that **had already succeeded before the outage** is effectively undone. This is not just "login latency"—it involves **RPO (data potentially lost on failover)** and credential revocation guarantees.

### Questions Before Selecting a Topology

1. Is replication **asynchronous, semi-synchronous to specific replicas, quorum-based, or strong consensus**? What does each guarantee on failover?
2. After primary acknowledges a commit, can transactions be lost when promoting a replica? What is the stated RPO?
3. Who elects the new writer? Is there **fencing** preventing the old primary from accepting writes (*split brain*)?
4. Are session/revocation states and credential versions recovered **in the same order** as password hashes?
5. Should sensitive actions be **temporarily denied** post-failover until credential state reconciles?
6. Can the system detect **version regression**, or cases where a user saw reset completion yet the new writer lacks that change?

**"Synchronous replication" does not automatically imply linearizable reads on every replica.** Inspect exact acknowledgment mechanics, snapshot isolation, routing, read consistency, and failover semantics for your deployed DB/cluster. Avoid inferring guarantees from a generic mode name.

### Active-Active Multi-Writer Setups

Allowing concurrent writes in two regions can produce conflicting password changes. Server-timestamp "last write wins" is **not safe enough** for credentials due to clock skew, lost updates, and revocation ordering. You need an **authoritative decision source**, credential-aware conflict resolution, contracted monotonic versions/epochs, and session binding. Never let one region independently accept credentials already revoked in another.

## 16. Caches, CDC, and Analytics Replicas Serve Different Roles

Beyond traditional read replicas, password records can appear in caches or data pipelines.

| Component | Purpose | Risk When Holding Credentials |
| --- | --- | --- |
| DB read replica | Scale `SELECT`, offload read/analytics traffic | Stale credentials, `SELECT` access leaks hashes |
| Redis/cache in auth service | Cut repeated lookups, store sessions/rate limits | TTL-cached password hashes can verify revoked passwords |
| CDC event stream | Sync data to downstream services | Creates long-lived hash copies in brokers/DLQs/logs |
| Search index/analytics DB | Account/login reporting | Needs no password hashes; leaks through BI access |
| Backups/snapshots | Disaster recovery | Holds full historical hashes and metadata |
| Audit store | Log credential change events | Should store event types/versions, not raw password hashes |

### Should Password Hashes Be Cached for Faster Logins?

Only with a **sufficiently strong consistency/revocation contract**. A short TTL does not prevent a reset password **from still verifying against a cached old hash**. Versioned caches or message-bus invalidation events can also lag or drop messages. If security policy demands immediate revocation, caches must be validated against authoritative versions or avoided on decision paths.

**Never use CDNs or public edge caches for password records.** Saving DB reads never justifies distributing hashes into systems with no business holding credentials.

### Reporting Replicas Can Exclude Credentials

If the goal is dashboards of user counts by algorithm or migration progress, export **aggregates** such as `scheme`, `hash_policy_id`, and grouped counts instead of copying full `password_hash` values to BI. Still evaluate access controls, identifier confidentiality, and statistical lag, yet most reports never need raw hashes.

## 17. When Replicas Are Unavailable or Stale: Fail-Safe Choices

Not every outage merits the same response. Crucially, **never turn an availability issue into a security bypass**.

| Failure | Wrong Response | Design Needed |
| --- | --- | --- |
| Read replica timeout | Assume `password_hash=NULL` means valid password | Route to authoritative read if allowed, or return temporary error |
| Replica lag exceeds threshold | Keep using stale data to issue sessions | Block grants from stale state; use writer/strong consistency path |
| Primary unreachable for version check | Issue long-lived JWT solely on replica match | Fail closed for grants requiring version verification |
| KMS/pepper unavailable | Omit pepper from verification | Fail closed; return technical error without account disclosure |
| Rate limiter down | Run unbounded KDFs against replica | Degraded mode with request/KDF budget or reject |
| Incompatible password record format | Try SHA-256 or cycle algorithms until match | Reject, emit event, route to migration/reset |
| Failover drops committed password reset | Treat version regression as normal | Reconcile, inspect RPO/fencing, and apply credential recovery policy |
| Read-only replica when rehash needed | Drop version check and run unconditional primary UPDATE | Rehash via writer CAS or safely defer rehash |

### Designing Degraded Modes

**For sensitive logins:** if current credential validity cannot be proven, never issue full sessions solely from a stale replica. Present a temporary service error with safe retry guidance without revealing account existence.

**For non-sensitive operations:** profile display lookups, public listings, or reports can continue using stale data with appropriate indicators.

**For rehashing:** this is a storage upgrade that can **be deferred** while the writer is unavailable, provided verification and authorization still satisfy security requirements. Never let rehash failure convert a valid password check into an uncontrolled session.

**For resets/recovery:** if single-use token consumption, credential version bumps, and session revocation cannot execute reliably, pause the operation—never report "reset succeeded" when transactions failed to commit.

## 18. Monitoring Replication and Authentication Correctness

Tracking replica lag is necessary yet **insufficient**. Monitor **alignment between authentication decisions and current credential state**.

| Illustrative Metric / Event | What to Learn | Security Note |
| --- | --- | --- |
| `db_replica_replay_lag_seconds{region,replica}` | Log apply / replication delay | Observation signal, never certifies absolute freshness |
| `credential_stale_read_rejected_total` | Cases where replica version/hash differed from writer | Never attach usernames as metric labels |
| `credential_version_regression_total` | Detected version decrease after failover/reconciliation | Requires investigating lost transactions |
| `password_reset_committed_total` | Resets committed on writer | Never count uncommitted requests as successes |
| `auth_session_rejected_old_epoch_total` | Sessions rejected due to older credential version | Verifies revocation enforcement |
| `auth_password_rehash_cas_conflict_total` | Record changed before rehash committed | Do not assume every conflict is an attack |
| `auth_password_verify_duration_ms{scheme,policy}` | KDF latency per profile | Never record raw hashes or passwords |
| `auth_kdf_inflight` / `auth_kdf_queue_depth` | CPU/RAM DoS exposure | Keep label cardinality bounded |
| `auth_db_connection_errors{role}` | Primary/replica/read-only routing errors | Never put connection strings/secrets in logs |
| `auth_recovery_token_consume_conflict_total` | Detects replay attempts on single-use tokens | Audit under appropriate access controls |

### Actionable Alerts

- Replica lag breaches policy threshold **while auth still routes there** → reroute traffic or stop issuing sessions.
- Spike in stale credential reads post-deploy → check read routing, invalidation, and transactions.
- Sessions continue working after password reset despite old versions → check API enforcement and revocation-store consistency.
- Post-failover `credential_version` drop → investigate lost updates/replication topology.
- Rising rehash CAS conflicts → examine concurrent resets, retry loops, and load; never retry unconditional overwrites.
- Credential table appears in a new CDC/BI sink → audit data minimization and access rights.
- Rising KDF errors, OOMs, or timeouts → reduce concurrency/queues per capacity; **never automatically lower hash costs**.

**Never log** candidate passwords, full encoded hashes, pepper, OTPs, reset tokens, access tokens, or cookies. Audit events like `PASSWORD_RESET_COMMITTED`, `PASSWORD_HASH_REHASH_SKIPPED_CONFLICT`, or `AUTH_STALE_CREDENTIAL_REJECTED` suffice for investigations alongside correlation IDs and policy versions under tight access controls.

### Does "Replica Lag = 0 Seconds" Prove Safety?

Not necessarily. Metrics can be rounded, sampled, delayed, or decoupled from a specific transaction. To prove a password reset applied before a read, rely on **DB-supported causal consistency, commit positions, LSN/GTID, or equivalent contracts** and verify exact semantics. Never invent a "sleep 1 second then read" workaround.

## 19. Database- and Flow-Level Test Matrix

Test suites should **deliberately inject replica lag** in authorized test environments, rather than checking only the happy path where nodes stay nearly in sync.

| Case | Security Expectation |
| --- | --- |
| Signup creates new Argon2id with CSPRNG salt | Encoded record matches profile; zero plaintext stored |
| Verify Argon2id with hash from primary | Uses salt/cost in PHC; never hashes anew to compare |
| Synced read replica | Verification matches primary for identical record |
| Reset commits on primary while replica holds `H_old` | Old password **does not** yield full session violating policy |
| Reset commits while replica lacks `H_new` | New password is not mysteriously rejected if authoritative path exists |
| Reset token submitted concurrently on two nodes | Only one consumption succeeds; never resets twice |
| Two logins rehash the same old record | CAS commits only matching state; never updates blindly |
| Rehash races with reset | Rehash never overwrites new hash from reset |
| Reset races with session issuance | Session tied to old version rejected/revoked per contract |
| Node with read-only DB role attempts UPDATE | Fails; routes via writer cleanly without skipping controls |
| Replica failover missing reset transaction | Never silently re-grants old authority; RPO/reconciliation verified |
| Primary temporarily unavailable for version gate | Never issues full session solely from stale replica |
| Redis rate-limiter outage | Never falls open to unbounded KDFs |
| MFA factor deleted on writer while replica lags | Revoked factor never accepted |
| Used recovery code while replica holds stale copy | Cannot be reused |
| Legacy bcrypt password exceeding 72 bytes | Handled per defined profile without reckless rehashing |
| Composed vs. decomposed Unicode `é` | Bytes match record profile consistently across nodes |
| Huge PBKDF2 iterations or scrypt `N/r/p` | Rejected before KDF; never exhausts CPU/RAM |
| Replica granted to analytics role | Dashboards cannot read raw credentials unnecessarily |
| CDC/snapshots/backups holding password hashes | Access, encryption, and retention enforced |
| Password reset right before failover | Verify credential version does not regress beyond commitment |
| JWT issued prior to reset | Revocation/version enforced per policy; signature alone insufficient |

### Organizing Tests

1. Create **two synthetic accounts** using dedicated random test passwords, never production accounts.
2. Configure **controlled replication lag** or a stub replica returning stale versions.
3. Execute reset/change on the writer while sending concurrent logins with **old/new passwords** to auth nodes.
4. Assert **zero sessions issue in violation of policy**; verify proper temporary error handling if returned.
5. Exercise rehash, lockout, OTP/recovery token consumption, session revocation, and failover.
6. Measure KDF concurrency/RSS under load without DoS-ing real systems.
7. Confirm logs, metrics, and test backups **contain zero plaintext/tokens/pepper**.

**A unit test proving `bcrypt.checkpw()` or `argon2.verify()` returns True is insufficient.** Test **record read timing, credential versions, and grant transactions**, since bugs routinely live outside the cryptographic primitive.

## 20. Practical Case Study: "Changed Password, Yet Old Password Still Logs In"

**Hypothetical scenario:** a SaaS service runs one primary PostgreSQL instance and three regional read replicas. Backend chose Argon2id `m=65536 KiB, t=3, p=1` for new passwords; some legacy accounts still hold bcrypt/PBKDF2. All logins run:

```text
GET account credential from nearest read replica
    -> Verify password with stored hash
    -> Issue JWT access token for 60 minutes
    -> Log "login success"
```

Password change runs:

```text
Verify current password / recovery token
    -> UPDATE primary password_hash = H_new
    -> Send "Your password has been changed"
```

There is no `credential_version`, APIs validate only JWT signatures and expiry, and post-login rehashing executes an unconditional `UPDATE` against primary.

### Sequence of Events

1. Suspecting compromise, the account owner immediately resets their password. Primary commits `H_new`; confirmation email goes out.
2. Region B's replica lags by 20 seconds, still holding `H_old`.
3. Someone holding the old password logs in via Region B. The server matches `H_old` with Argon2id and issues a 60-minute JWT.
4. Seconds later the replica catches up, yet the already-minted JWT stays accepted by APIs until expiry.
5. Another legitimate login hits a legacy record, rehashes `H_old`, and writes to primary **after the reset**, accidentally overwriting `H_new`.
6. Support looks only at a low average `db_replica_lag_seconds` metric and concludes "a security bug is impossible."

### Root-Cause Analysis

| Symptom | Primary Flaw | Not the Cause |
| --- | --- | --- |
| Old password matches after reset | Reading **stale credential** from replica | Argon2id "computing wrong hash" |
| JWT keeps working after replica catches up | Missing **credential version/session revocation** checks | Random password hash salts |
| Rehash overwrites new password | Missing **CAS** and transaction versioning | Legacy bcrypt/PBKDF2 themselves |
| Low average lag metric despite vulnerability | Not enforcing **transaction-specific freshness** | Missing fixed `sleep()` calls |
| Analytics replica also carries password hashes | Poor data minimization and permissions | Missing TLS between browser and server |

**Crucial insight:** both Argon2id and salts worked properly. Risk arose because the system **used stale data for authorization** and omitted session revocation checks.

### Prioritized Remediation Plan

**Step 1 — Close the stale-password acceptance window.** Route login credential reads to the authoritative source or enforce a freshness gate confirming the **verified record remains active** before creating sessions.

**Step 2 — Control transactions at session issuance.** Run KDF verification outside heavy transactions, recheck record/credential versions in a short transaction when completing the password step, and enforce post-reset session revocation. For self-contained JWTs, add revocation/version checks or risk-aligned TTLs; never promise instant revocation when reality waits for JWT expiration.

**Step 3 — Block rehash races.** Every reset/change increments `password_record_version` and `credential_version` per policy. Rehash uses `WHERE password_record_version=:old` and checks row count; on conflict, never overwrite the newer hash.

**Step 4 — Harden logins against abuse.** Distributed rate limits prior to KDF, Argon2id in-flight/RAM caps, MFA/passkeys, and non-enumerating responses.

**Step 5 — Isolate DB data and permissions.** Auth readers access credentials only as needed; reporting/BI receive aggregates stripped of raw hashes; replicas, WAL, CDC, and backups enforce matching permissions, encryption, and retention. Keep pepper in KMS/HSM, never replicas.

**Step 6 — Measure what actually matters.** Test under forced replica lag, concurrent resets/logins, failovers, live JWTs, KMS/Redis outages, and Unicode/legacy costs. Track `stale_credential_rejected` and `session_old_version_denied` to measure **real security**, not merely average replication delay.

### Case Analysis Questions

1. If a replica catches up in 20 seconds yet JWT TTL is 60 minutes, how long can potential exposure last?
2. Does increasing Argon2id `memory_cost` prevent old passwords from being accepted off a lagging replica?
3. What conditions must be checked when login rehash races with a password reset?
4. Why does a read-only DB role fail to prove credential queries are fresh enough?
5. Can reporting read `hash_policy_id` metadata without reading `password_hash`?
6. During a primary outage, what should the app do if it cannot confirm whether the latest credential was revoked?

## 21. Common Misconceptions

**"Read-only replicas are safer for logins."** They may restrict write permissions, yet **do not guarantee fresh data** and still expose password hashes if `SELECT` is compromised.

**"If replica lag is only a few milliseconds, old passwords can never slip through."** False. Even tiny windows can overlap resets; failovers and partitions also create far larger delays or lost updates.

**"KDF verify returning True means the user definitely has login permission."** False. It proves only that the candidate matched **the supplied record**; you must still check account status, MFA, credential version, and revocations.

**"All password hashes must run on primary because replicas can't hash."** False. KDFs run in the auth service against fetched records; the real concern is **record freshness and authorization decisions**, not replica compute capability.

**"Read replicas lack UPDATE rights, so the app doesn't need to handle rehashes."** False. Rehashing is a legitimate post-verify storage upgrade; send conditional updates to the writer or defer per policy.

**"Changing the server's default KDF automatically raises hash costs on replicas."** False. Old costs live inside stored password records; only post-verify rehashes or password resets produce new-cost records.

**"Replicas hold different hashes because each node has a different salt."** Not so. Per-hash salts make **newly created hashes differ**; a replica of a single record reflects that record via replication unless it is lagging on an older version.

**"Pepper is just salt and can replicate inside the DB."** False. Salts are generally non-secret; pepper is a secret managed independently with tight access controls.

**"Putting `credential_version` in a JWT gives instant revocation."** False. Unless APIs verify current versions or avoid stale caches, old JWTs remain accepted.

**"Reading primary once at login start removes all races with resets."** False. A reset can commit after the read and before session issuance; transaction/version/revocation contracts are still needed.

**"A CAS conflict means an invalid password."** False. The password matched the earlier record; a CAS conflict simply signals the record changed mid-flight so it must not be overwritten.

**"Backing up a replica is less sensitive than backing up the primary."** False. Snapshots carry password hashes and metadata supporting identical offline attacks.

**"Rate limiting via `failed_attempts` on a replica is global."** False. Nodes reading stale counters grant excess attempts cluster-wide.

**"Changing a password automatically invalidates already-signed tokens."** False. Self-contained tokens remain valid unless TTL/revocation/version enforcement invalidates them.

**"Synchronous replication automatically makes every SELECT on every node linearizable."** Cannot be assumed broadly; it depends on topology consistency semantics, read routing, transaction isolation, and failover rules.

**"Skipping MFA when writer/KMS fails keeps the service available."** False. If required proof cannot be verified, fail safely rather than downgrading authentication.

## 22. Design Checklist and Self-Check Questions

### Checklist Before Using Replicas for Password Authentication

- [ ] Distinguished **primary/writer**, read replicas, DB read-only roles, and authoritative credential state?
- [ ] Documented **replication mode, lag, commit/ack semantics, RPO/RTO, and failover** for the topology?
- [ ] Identified operations **intolerant of stale reads**: post-reset logins, account disables, MFA recovery, session revocations?
- [ ] Logins use **authoritative reads or strong freshness/revocation gates**, not merely TTLs or average lag?
- [ ] Guarded against **TOCTOU between password verify and session issuance**, even when reading primary?
- [ ] Sessions carry and/or check `credential_version`/revocation per stated revocation guarantees?
- [ ] Password records store scheme/version, salt/cost/tag, text profile, hash policy, and record/credential versions?
- [ ] KDF verifies using the **stored record's** salt/cost without creating new salts; new records use unique CSPRNG salts?
- [ ] Record parameters for Argon2id, bcrypt, scrypt, and PBKDF2 are validated before KDF execution?
- [ ] Legacy 72-**byte** bcrypt limits and Unicode normalization follow record profiles without silent truncation or byte mutation?
- [ ] Rehashes run only after successful verification, sending **new encoded hashes** to the writer via CAS without queueing plaintext?
- [ ] Credential resets/changes increment versions properly and cannot be overwritten by stale rehashes?
- [ ] Rate limiting, lockouts, OTPs, and single-use recovery tokens use sufficiently consistent counters/transactions, never stale replicas?
- [ ] Pepper/KMS are managed independently outside the database with proper access on auth nodes?
- [ ] Read-only roles follow least privilege, and analytics/reporting lack raw hash access unless essential?
- [ ] Replicas, WAL/binlogs, CDC, snapshots, backups, and log collectors are protected as credential-bearing assets?
- [ ] Degraded/fail policies exist for primary, replica, rate-limiter, and KMS outages without bypassing checks?
- [ ] Tested failovers for lost transactions, version regressions, fencing, and stale credentials?
- [ ] Monitored both replica lag **and** stale credential/session-version rejections, CAS conflicts, and audit commits?
- [ ] Tested concurrent resets/logins/MFA, live JWTs, lagging replicas, and multi-region partitions?

### Self-Check Questions

1. What is the difference between a DB connection with read-only permissions and a read replica?
2. Why can reading password hashes from a replica accept an **old password** right after a reset?
3. Why do proper Argon2id hashing and CSPRNG salts not automatically prevent stale-read bugs?
4. What does a successful KDF verification prove—and **what does it not prove** about current authorization?
5. In what cases can reporting/statistics safely use replicas without authoritative reads?
6. Why does incrementing `failed_attempts` via replicas fail to enforce cluster-wide attempt caps?
7. Why is CAS needed when login rehashing runs concurrently with password resets?
8. What distinct purposes should `password_record_version` and `credential_version` serve?
9. Does reading primary at the start of login eliminate every race with a reset prior to issuing a JWT?
10. For self-contained access tokens, what extra mechanism is needed to enforce immediate revocation after password reset?
11. Against which data source must single-use reset tokens and recovery codes be checked and consumed, and why?
12. When a read replica is promoted while missing committed reset transactions, what security risk arises?
13. Does "synchronous replication" automatically make all reads across all replicas linearizable?
14. Why does maintaining more copies of password hashes expand the attack surface for offline cracking?
15. If a read-only DB role can read all `password_hash` values, what risk persists?
16. Why should pepper never replicate inside the DB alongside salts and encoded hashes?
17. If the primary is unreachable to confirm credential version, should full admin sessions be issued solely from a stale replica?
18. When the KDF verifier runs in the auth service, what metadata does it need from legacy password records?
19. What tests prove old passwords cannot create sessions under deliberate replica lag?
20. In a scenario with 60-minute JWT TTL and 20-second replica staleness, why can the impact last far longer than 20 seconds?

**Remember:** **a read replica is a copy of data, not proof of current credential authority.** Password hashing via **Argon2id, bcrypt, scrypt, or PBKDF2** with unique CSPRNG salts and proper costs defends against offline guessing; it **does not** stop old passwords from being accepted off stale records. When using replicas/read-only connections in authentication, pick a **clear consistency contract**, verify and revoke sessions by credential version, enforce CAS during rehashes/resets, protect single-use tokens with atomic transactions, restrict access across all hash copies, and test failovers and replication lag. Combine rate limiting, MFA/passkeys, auditing, and safe error handling to defend the entire login lifecycle.
