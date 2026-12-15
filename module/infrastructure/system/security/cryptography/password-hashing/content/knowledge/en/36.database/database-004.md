# Encryption at Rest: Encrypting Stored Data in Password Systems

## 1. What Problem Does Encryption at Rest Solve?

Within the **Database** chapter, the article **"Encryption at Rest"** focuses on protecting data while it **resides on disks, volumes, snapshots, backups, or persistent storage media**, rather than only protecting data sent over the network.

An authentication system typically stores many kinds of data: **password hashes**, salts, KDF parameters, account details, session state, recovery data, audit records, and sometimes application keys or secrets. If a drive is stolen, a snapshot is mis-shared, or a backup is copied without authorization, attackers can read the raw storage files. **Encryption at rest** aims to render those encrypted bytes unreadable to anyone **lacking the proper decryption key**.

However, the most important lesson in the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module is this: **encrypting data at rest does not replace storing passwords with dedicated password hashing**. This module teaches how to store and verify passwords against offline guessing, distinguish password hashing from standard encryption, compare **Argon2id, bcrypt, scrypt, PBKDF2**, and apply salts, work factors, and login flow protections.

A database with full-disk encryption will still serve `SELECT password_hash` results to an authorized application or DB account. If a **decrypted** copy of password hashes is exfiltrated, an adversary can still run offline guessing attacks using each record's scheme, salt, and cost. Both defensive layers must be evaluated separately.

### 1.1. Learning Objectives

After completing this article, you will be able to:

1. Distinguish **encryption at rest**, **encryption in transit**, **encryption in use**, and **password hashing**.
2. Explain disk/volume encryption, database TDE, backup encryption, and application-layer field encryption.
3. Build threat models covering disks, snapshots, backups, read replicas, database exports, and compromised DB accounts.
4. Identify scenarios where **TDE protects** versus where TDE **cannot stop valid but abusive SQL queries**.
5. Understand **AEAD, key encryption keys (KEKs), data encryption keys (DEKs), and envelope encryption**.
6. Apply rules for managing nonces, AAD, authentication tags, and key versions without inventing algorithms.
7. Design KMS/HSM permissions, rotation, rewrapping, re-encryption, and post-incident recovery.
8. Inspect leak vectors in transaction logs/WAL, temporary files, crash dumps, exports, and telemetry.
9. Distinguish **public salts**, **secret pepper**, and **encryption keys** in authentication systems.
10. Build checklists, test matrices, and metrics that prove real protection rather than ticking an "encryption enabled" checkbox.

### 1.2. An Opening Scenario

Suppose a platform runs PostgreSQL on an encrypted volume. The application stores:

```text
user_id, email, password_hash, password_scheme, created_at

42, user@example.test,
$argon2id$...,
argon2id,
2026-11-01T10:00:00Z
```

This row is **illustrative**, not a real credential. Volume encryption prevents outsiders from directly reading blocks off an encrypted disk when they only possess locked files or hardware. Yet while the database runs normally, an authorized application can query and receive **password hashes already decrypted by the database at the storage layer**. Password hashes must still use individual salts, appropriate costs, and dedicated KDF verification.

## 2. Comparing Data at Rest, in Transit, in Use, and Password Derivation

| Mechanism | Target / Boundary | Protects Against | Does Not Automatically Protect Against |
|---|---|---|---|
| **Encryption at rest** | Bytes on disk, volumes, DB files, snapshots, backups | Stolen storage media or ciphertext copies without keys | SQL queries against unlocked DB, compromised app, exposed keys |
| **Encryption in transit** | Data from client to server or between services | Network eavesdropping/tampering when TLS is properly configured | Endpoints capturing plaintext, logs, malware |
| **Encryption in use** | Data during processing, potentially specialized confidential computing | Certain memory/host threat models, depending on technology | All memory access or compromised code automatically |
| **Password hashing** | Password verifiers stored in credential stores | Slows offline guessing when hash DB is leaked | Phished passwords, runtime plaintext, stolen tokens |
| **MFA / passkeys** | Additional factors or RP-bound public keys | Many password-only account takeovers | SQL injection reading DB, stored data leaks, token/session theft |
| **Token hashing/secret management** | Reset tokens, API tokens, key material | Token verifier leaks, secret access depending on design | Bad issuance, logging, TTL, and revocation |

**At rest does not mean "data stays encrypted in every situation."** Once a database is unlocked to serve queries, storage layers like TDE transparently decrypt data pages before the application reads query results.

### 2.1. Password Hashing Is Not Encryption

**Standard encryption** involves a key and a decryption operation. **Password hashing** is designed to produce/verify a costly **one-way** derived value from a candidate password, with neither the need nor any mechanism to "decrypt the password."

Wrong example:

```text
# DO NOT STORE USER PASSWORDS LIKE THIS
password_ciphertext = AES_Encrypt(database_key, plaintext_password)
# Login: AES_Decrypt(...) -> compare original password
```

If the key is exposed, large numbers of passwords can be decrypted directly. Proper password hashes have no key to recover plaintext; adversaries must **guess candidates** and pay the KDF cost per guess.

Sound conceptual model:

```text
When setting a password:
  hash_record = PasswordKDF.hash(
      password,
      fresh_random_salt,
      approved_cost
  )
  database.store(hash_record)

At login:
  record = database.get_password_hash(user_id)
  ok = PasswordKDF.verify(record, candidate_password)
  if ok: continue account/MFA/session policy
```

In real implementations, use the `hash`/`verify` APIs of a maintained library. Do not manually piece together salts, algorithms, or digest comparisons with custom code when libraries provide safer primitives.

### 2.2. Should a Database Containing Password Hashes Also Be Encrypted?

**Yes.** Password hashes + salts/costs and account info remain sensitive data worth protecting. Database encryption at rest adds a layer against physical disk, backup, or snapshot loss while in ciphertext form.

Never switch to `SHA256(password)` or plaintext simply because TDE is enabled. **Layered defense:** password KDFs protect when **usable stored verifiers are extracted**, whereas encryption at rest protects when **only storage media are taken without the keys**.

## 3. Threat Model: What Does the Attacker Actually Hold?

To judge encryption at rest, do not merely ask "is AES-256 enabled?"—determine **what data the adversary holds** and **whether decryption keys lie within the compromised boundary**.

### 3.1. Scenario Matrix

| Scenario | What Does the Attacker Have? | Does Encryption at Rest Help? | Other Protections Still Needed |
|---|---|---|---|
| SSD stolen from powered-off server | Ciphertext blocks, no keys and no unlocked session | **Very helpful** if keys are managed separately | Key erasure, boot policy, backup security |
| Ciphertext-only snapshot leaked | Encrypted snapshot without KMS permissions | **Helpful** if keys/policies are uncompromised | IAM, KMS, auditing |
| Backup exported as plaintext file | Data already decrypted by DB prior to export | **Insufficient**; source volume TDE does not cover the new file | Dedicated backup/export encryption |
| SQL injection on running DB | Ability to execute queries and read results | **Usually does not stop** once DB transparently decrypts | Parameterized queries, least privilege, app-level auth |
| DB account with `SELECT` compromised | Ability to query data through the DB | **Insufficient** for TDE | DB IAM, row-level access, app-layer field encryption where fitting |
| App server compromised with KMS decrypt access | SQL results plus permission to request decryption | **Limited**, depending on key isolation/access split | Isolation, KMS policies, segmentation, monitoring |
| Object-storage backup leaked, separately encrypted | Ciphertext without backup DEK/KEK | **Helpful** | Key permissions, retention, integrity |
| Full core dump of Auth service leaked | May contain plaintext passwords, tokens, and keys in RAM | **Cannot stop automatically** | Secret lifetimes, crash policies, reporter allowlists |
| Encryption key and ciphertext both leaked | Adversary has both data and decryption capability | **Can fail completely** for that data | Key separation, rotation, incident response |
| DB dump containing decrypted password hashes | Scheme, salt/cost, and digests | Source TDE **cannot stop offline cracking** | Argon2id/bcrypt/scrypt/PBKDF2, password quality, MFA |

### 3.2. Query Access Differs from Disk File Access

This distinction is essential:

- **Storage thief:** obtains physical blocks/snapshots/files; does not necessarily hold DB operator rights. Volume/TDE typically protects well if keys live outside the same boundary.
- **Authorized-but-compromised DB session:** queries through a running database. TDE may decrypt transparently and return data to that session.
- **Application compromise:** malicious code inside the process sees decrypted data or calls KMS using the service's identity if authorized.
- **Key management compromise:** impacts the entire scope of data under that key and can span multiple backups.

**Claiming "TDE protects against SQL injection" usually misstates the boundary.** TDE does not fix query injection, application authorization, or valid DB access.

### 3.3. Why Are Multiple Layers Needed?

Every defensive layer can fail under different conditions:

```mermaid
flowchart TD
    A["User data / password verifiers"]
    B["Password KDF + per-hash salt and cost"]
    C["DB access control + safe queries"]
    D["Encryption at rest: volume/TDE/backup"]
    E["KMS/HSM + key policies"]
    F["IAM, minimal logging, monitoring"]
    G["Stolen snapshot or disk"]
    H["SQL injection / stolen DB credentials"]
    I["App / key compromise"]
    A --> B
    A --> C
    A --> D --> E
    C --> F
    D -. "Blocks raw block reads without key" .-> G
    C -. "Reduces DB read privileges" .-> H
    E -. "Limits key scope and access" .-> I
```

The diagram depicts **defensive layers**, not a transformation chain where password hashes are "multi-encrypted" in a strict pipeline. Real architectures combine these controls across tiers.

## 4. Three Common Tiers of Encryption at Rest

### 4.1. Full-Disk / Block-Volume Encryption

This encrypts **storage blocks** at the disk/volume tier, such as OS-managed or cloud-managed volume encryption.

**Advantages:**

- Minimal changes to application code and database schemas.
- Covers multiple data files placed on the same volume.
- Often integrates smoothly with platform backups/snapshots when configured properly.
- Protects data if storage hardware is removed or ciphertext snapshots are taken.

**Limitations:**

- Once mounted/unlocked, processes with filesystem read rights typically see plaintext bytes.
- Cannot distinguish a caller permitted to read `email` from sensitive columns.
- Does not guarantee dumps/exports/backups stored **outside the volume** are encrypted.
- Offers no protection if unlock keys or volume-unlock rights are compromised.

### 4.2. Database Transparent Data Encryption (TDE)

TDE is a common name for database-layer file or page encryption, varying by engine, edition, and vendor. Implementations differ across DBMS products; never assume PostgreSQL, MySQL, SQL Server, Oracle, or managed cloud databases share identical APIs or file coverage.

**Common characteristics:**

- Engine writes encrypted data to disk and decrypts on read while serving queries.
- Applications can run SQL virtually unchanged.
- Manages master keys, database encryption keys, or KMS integrations.
- Engines differ in how they cover data files, logs, or temporary files; check exact documentation and versions.

**Boundary:** after the engine decrypts pages to execute a query, authorized users/sessions still receive plaintext column values. TDE **does not replace row-level authorization or SQL injection defenses**.

### 4.3. Application-Level / Field-Level Encryption

The application encrypts **specific field values** before writing to the database. For example, a `recovery_contact` column, a sensitive document, or special personal data can be protected with application-controlled AEAD.

**Potential advantages:**

- The database or users with `SELECT` privileges who **lack decrypt permissions** see only ciphertext.
- Supports per-tenant, per-data-class, or per-record keys to shrink blast radius.
- Can separate DB operator access from reading raw sensitive data if key infrastructure is truly isolated.

**Costs and limitations:**

- The application must handle keys, encryption metadata, decryption errors, schemas, and rotation.
- Searching, sorting, indexing, uniqueness checks, and aggregation on ciphertext become difficult or impossible.
- Applications or workers authorized to decrypt can still be compromised.
- Third-party analytics tools needing data access require careful permission design.
- Must not be used to **reversibly encrypt account passwords** in place of a password KDF.

### 4.4. Quick Comparison

| Criterion | Volume Encryption | TDE | Application Field-Level Encryption |
|---|---|---|---|
| Deployment layer | OS/cloud block storage | Database engine/managed DB | Application/service |
| App code changes | Usually minimal | Usually minimal | Substantial; needs schema and key handling |
| Normal SQL queries preserved | Yes | Usually yes | Restricted for ciphertext fields |
| Protects raw disk theft | Yes if keys unexposed | Yes if file scope covered | Yes for encrypted fields |
| Protects unauthorized DB `SELECT` | No | Usually no | Possible if DB actor lacks decrypt key |
| Key management | OS/cloud/storage platform | DB/KMS/key management system | App + KMS/HSM/secret management |
| Rotation concerns | Volume/key lifecycle | DB master/data key lifecycle | DEK/KEK versioning and data migration |
| Reliance on app permissions | Still needed | Still needed | Crucial, especially along decrypt path |

You do not have to pick **just one** tier. Many systems use volume/TDE for the whole store plus field encryption on select high-risk columns. Any added layer should justify its complexity and operational overhead.

## 5. Easily Overlooked Locations Beyond Primary Data Tables

A database is more than one table data file. When deploying encryption, map every copy that can be generated:

- **Write-ahead logs (WAL), redo/transaction logs:** may store alternate representations of data or change records depending on the engine.
- **Temporary files:** sort/hash-join spills to disk, query temp tables, or index builds.
- **Database exports:** `pg_dump`, logical backups, CSV exports, admin UI downloads, data warehouse syncs.
- **Snapshots and read replicas:** created in other regions, accounts, or tenants.
- **Incremental/full backups and log shipping:** long lifetimes and differing key rotation cycles from primary.
- **Change data capture (CDC):** stream messages may carry decrypted column values.
- **Application logs/APM:** ORM debug logs, SQL bind parameters, exception contexts.
- **Crash dumps/heap snapshots:** may hold plaintext candidate passwords, bearer tokens, or DEKs in memory.
- **Object storage and attachments:** data exports attached to tickets or investigation reports.
- **Caches/search indexes:** Redis, full-text search, OLAP, or app caches keeping plaintext copies.
- **Staging/test:** production data copied for debugging into environments with weaker keys/permissions.

### 5.1. Encrypting the "Source DB" Does Not Automatically Protect All Copies

If the primary volume is encrypted yet an export job creates `users.csv` **in plaintext**, that new file inherits no protection from the original volume once moved elsewhere.

Conversely, an application-level backup encrypted with its own key continues protecting data even outside original storage. Always inspect the **final format of data at every storage and destination point**.

### 5.2. Snapshots and KMS Permissions Must Be Evaluated Together

An encrypted snapshot helps only if an adversary obtaining the snapshot **cannot also use the decryption key**. If a policy grants one role both `snapshot:read` and `kms:decrypt` on the same keys, the protective boundary may be weaker than assumed.

Audit permissions for copying/sharing snapshots, restoring, decrypting, key grants, key aliases, backup operators, and cross-account/region replication. A KMS key name or "customer-managed" label does not guarantee least privilege.

## 6. KMS, HSM, and Key Boundaries

### 6.1. Four Concepts That Must Not Be Mixed Up

- **Plaintext:** original data before encryption.
- **Data encryption key (DEK):** symmetric key used directly to encrypt data, e.g., via AES-GCM.
- **Key encryption key (KEK):** key used to wrap/encrypt DEKs.
- **Key Management Service (KMS):** service providing access controls, auditing, lifecycles, and key operations; may be HSM-backed depending on provider/key type.

An **HSM** is hardware/functionality protecting keys and performing cryptographic operations per policy. Yet calling a KMS/HSM API does not mean the plaintext DEK **never** enters application memory: several envelope encryption models give the application the plaintext DEK to encrypt locally.

### 6.2. Who Should Be Allowed to Decrypt?

Design distinct identities:

1. **Database engine/storage:** authorized to access TDE or volume keys on startup/reads.
2. **Auth service:** authorized to view password hashes for verification; normally **never needs to decrypt original passwords**.
3. **Profile/recovery service:** decrypts only specific fields when authorized.
4. **Backup/restore jobs:** scoped encryption, backup, and restore rights; never blanket-decrypting all production data by default.
5. **DB administrators:** manage schemas/backups; with good field encryption and key separation, they can lack decrypt rights on sensitive fields.
6. **Security operations:** controlled audit/rotation rights without needing bulk plaintext reads.

Separating **ciphertext read access** from **decrypt call permissions** is a major benefit of field-level encryption. However, if a compromised application holds both privileges, attackers can abuse the app's decryption path.

### 6.3. Never Store Keys Next to Ciphertext Without Isolation

This pattern defeats key separation entirely:

```text
users table:
  encrypted_recovery_data
  encryption_key_plaintext  <-- same DB and same backup!
```

Anyone grabbing a backup gets both data and key. A DEK can be stored **wrapped** under a KEK held in KMS/HSM with isolated access policies; ciphertext and wrapped DEKs may sit near one another, while the **raw KEK** must never appear in data dumps.

### 6.4. Salt, Pepper, and Encryption Keys Play Three Different Roles

| Component | Is It Secret? | What Is It Used For? |
|---|---|---|
| Password KDF **salt** | Normally **no** | Makes each verifier independent, reducing precomputation/cross-account optimizations |
| Password **pepper** | **Yes** | Adds a server-side secret if adopted by design |
| **DEK** | **Yes** | Encrypts/decrypts data fields or objects |
| **KEK** | **Yes** | Protects DEKs and governs key lifecycle |
| AEAD **authentication tag** | Does not need secrecy | Verifies integrity/authenticity of ciphertext |
| AEAD **nonce/IV** | Usually does not need secrecy | Ensures safe cipher operation under uniqueness rules |

**Do not put salts in KMS** to "make them more secure"; a password hash salt is not a key. Conversely, never place pepper or KMS credentials inside a `salt` column thinking that makes them properly protected secrets.

## 7. Authenticated Encryption: Why AEAD Matters

When building **field-level encryption**, keeping data confidential is not enough; the application must also detect whether data was **tampered with** in the DB, backups, or storage paths.

A standard primitive in modern applications is **Authenticated Encryption with Associated Data (AEAD)**, such as **AES-GCM** or **ChaCha20-Poly1305** from an evaluated library.

### 7.1. Components of an AEAD Record

```text
plaintext
  + DEK (secret)
  + nonce (per algorithm rules, never dangerously reused)
  + AAD (bound metadata, unencrypted)
      |
      v
Authenticated Encryption
      |
      +--> ciphertext
      +--> authentication tag

Storage may hold: key_id + nonce + ciphertext + tag + AAD context
```

- **Ciphertext:** encrypted data.
- **Tag:** detects modified ciphertext/AAD or wrong key/nonce; decryption fails if verification fails.
- **Nonce:** AES-GCM typically uses a 96-bit nonce with a strategy guaranteeing **no reuse under the same key**.
- **AAD (Additional Authenticated Data):** non-secret context bound to the ciphertext, e.g., `tenant_id`, `record_id`, `field_name`, schema version.
- **Key ID/version:** identifies the right key for decryption and supports rotation; key ID itself is not a secret key.

### 7.2. Nonce Reuse Can Break Security

**Reusing the same nonce with the same key in AES-GCM is a critical failure.** It can compromise both confidentiality and integrity under certain conditions. Never build nonces from low-resolution timestamps, `user_id % 1000`, or counters that reset on restart without collision-prevention design.

Even with 96-bit random nonces, evaluate the **encryption budget per key**, collision probability, and library/standard guidance. For high-volume workloads, design dedicated nonce/counter or key rotation strategies rather than claiming "12 random bytes are infinitely safe."

### 7.3. AAD Prevents Ciphertext Swapping Across Rows or Columns

If two records share the same key and layout, an attacker with DB write access could copy ciphertext from account A into account B. If AAD binds `tenant_id`, `record_id`, and `field_name`, moving ciphertext elsewhere causes tag verification to **fail** when decrypting with the expected AAD.

**AAD must be constructed from trusted context** of the retrieved record, never blindly accepted from an attacker-supplied field. Not every piece of metadata belongs in AAD; choose fields based on the threat model and row lifecycle (for instance, changing a primary key can make records undecryptable unless re-encrypted).

### 7.4. Do Not Invent Ad-Hoc "AES + SHA-256" Constructions

Do not glue `AES-CTR(plaintext)` with `SHA256(ciphertext)` to create a "tag": an unkeyed digest cannot authenticate data like a proper MAC/AEAD construction.

Use a maintained AEAD library, check decryption return status, reject malformed ciphertexts/tags, and classify errors without logging plaintext, keys, or long ciphertexts unnecessarily.

## 8. Envelope Encryption: DEKs for Data, KEKs to Protect DEKs

**Envelope encryption** is commonly used when an application must encrypt fields or objects without storing plaintext encryption keys in the database.

### 8.1. Encryption Workflow

1. The application or KMS generates a **random DEK** matching an approved algorithm and key length.
2. Data is encrypted using the DEK, typically via AEAD.
3. The DEK is **wrapped/encrypted** under a KEK managed inside KMS/HSM.
4. The database stores **ciphertext + nonce/tag + wrapped DEK + key ID + metadata**, never the plaintext DEK.
5. When reading, an authorized application calls KMS to unwrap the DEK, decrypts via AEAD, and verifies tag/AAD.
6. The plaintext DEK resides in application memory during the decryption window; minimize its lifetime, copies, and exposure.

```mermaid
sequenceDiagram
    participant A as Application
    participant K as KMS/Key service
    participant DB as Database
    A->>K: Generate/authorize DEK and wrap under KEK
    K-->>A: Temporary plaintext DEK + wrapped DEK
    A->>A: AEAD encrypt data with nonce + AAD
    A->>DB: Store ciphertext/tag/nonce/wrapped DEK/key ID
    DB-->>A: Commit succeeded
    Note over A,K: KEK permissions separated from DB read permissions
    A->>DB: Read ciphertext and metadata
    DB-->>A: Ciphertext + wrapped DEK
    A->>K: Request unwrap per permissions and context
    K-->>A: Temporary plaintext DEK if authorized
    A->>A: AEAD decrypt and verify tag/AAD
```

This is a **conceptual model**, not one universal API. Some KMS providers offer `GenerateDataKey` returning both plaintext and encrypted DEKs, while others expose `encrypt/decrypt` APIs with specific payload rules. Adapt designs to actual provider and runtime behavior.

### 8.2. How Much Data Should Share One DEK?

Several strategies exist:

- **One DEK per record/object:** narrow key scope, simpler nonce management in some designs, though metadata and KMS call volume can be high.
- **One DEK per tenant or data group:** lowers overhead, yet a leaked DEK impacts many records; nonce uniqueness and rotation must be strictly controlled.
- **One DEK per session/batch:** balances overhead and blast radius; requires key/nonce/batch-closure planning.
- **Key derivation under a master secret:** viable in reviewed designs, though never invent a custom encryption-key KDF without deep domain analysis.

With AES-GCM, using a dedicated DEK per record and performing a single encryption per DEK simplifies nonce uniqueness. Even then, re-encryption, field updates, and retries must follow proper DEK/nonce rules—never reuse a key+nonce pair when encrypting different content.

### 8.3. Trade-Offs of Key Caching

Calling KMS on every read incurs latency, cost, and availability coupling. Some applications cache unwrapped DEKs in memory with a short TTL. This reduces KMS load yet extends **plaintext key lifetime inside the process**, raising heap/crash-dump exposure and decryption risk if compromised.

There is no absolute rule that "caching DEKs is always wrong" or "always right." Evaluate the threat model, TTL, key count caps, isolation, and whether KMS key revocation **takes effect against cached keys**.

## 9. Python Practice: Encrypting a Field with AES-GCM and a Mock KMS

The example below demonstrates **DEK/KEK separation** using AEAD with nonces and AAD. It **does not implement a real KMS**, real DB persistence, or production credentials. `wrap_key` and `unwrap_key` are abstract interfaces that must be backed by an approved KMS/HSM.

```python
# Illustrative Python structure; requires the "cryptography" library.
# Do not copy verbatim into a production endpoint.
import base64
import json
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

KEY_ID = "kms://example/production/customer-data/v3"
SCHEMA_VERSION = 1

def b64e(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")

def b64d(value: str) -> bytes:
    return base64.b64decode(value, validate=True)

def make_aad(tenant_id: str, record_id: str) -> bytes:
    # Canonical encoding must be versioned and deterministic.
    fields = {
        "field": "recovery_contact",
        "record_id": record_id,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
    }
    return json.dumps(
        fields, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")

def encrypt_recovery_contact(
    plaintext: bytes,
    *,
    tenant_id: str,
    record_id: str,
    kms
) -> dict:
    if len(plaintext) > 16_384:
        raise ValueError("Input exceeds approved field limit")

    # Fresh random DEK dedicated to this record.
    dek = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)  # 96-bit nonce; strictly one encrypt per DEK.
    aad = make_aad(tenant_id, record_id)
    ciphertext_and_tag = AESGCM(dek).encrypt(
        nonce, plaintext, aad
    )

    # KMS must verify permissions, key ID, and encryption context.
    # Never store plaintext DEK in database or logs.
    wrapped_dek = kms.wrap_key(
        key_id=KEY_ID,
        key_bytes=dek,
        encryption_context={
            "tenant_id": tenant_id,
            "purpose": "recovery_contact",
        }
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "key_id": KEY_ID,
        "wrapped_dek_b64": b64e(wrapped_dek),
        "nonce_b64": b64e(nonce),
        "ciphertext_b64": b64e(ciphertext_and_tag),
    }

def decrypt_recovery_contact(
    stored: dict,
    *,
    tenant_id: str,
    record_id: str,
    kms
) -> bytes:
    # Authorization for tenant/record must occur BEFORE this step.
    if stored["schema_version"] != SCHEMA_VERSION:
        raise ValueError("Unsupported encrypted record format")
    if stored["key_id"] != KEY_ID:
        # Production needs an approved key registry/version list.
        raise ValueError("Key ID outside approved policy")

    dek = kms.unwrap_key(
        key_id=stored["key_id"],
        wrapped_key=b64d(stored["wrapped_dek_b64"]),
        encryption_context={
            "tenant_id": tenant_id,
            "purpose": "recovery_contact",
        }
    )
    plaintext = AESGCM(dek).decrypt(
        b64d(stored["nonce_b64"]),
        b64d(stored["ciphertext_b64"]),
        make_aad(tenant_id, record_id),
    )
    return plaintext

# Never print plaintext, DEK, wrapped key, or tokens.
# No KMS adapter here: this code is a design contract.
```

### 9.1. Why Does the Example Bind the Record via AAD?

`tenant_id`, `record_id`, field name, and schema version go into AAD during encryption. During decryption, the application reconstructs AAD from the **authenticated record context**. If person A's ciphertext is copied onto record B with a different `record_id`, decrypting with B's AAD fails.

**However:** AAD does not perform authorization on its own. If the server lets an attacker pick `tenant_id` or `record_id` to look up unauthorized records, **independent authorization checks** are needed before calling KMS. A valid tag does not prove the caller is authorized to view the plaintext.

### 9.2. Why Does the Encryption Function Take Only `bytes`?

A secret or data field needs explicit encoding. If one service encodes UTF-8 while another decodes UTF-16 or silently runs `trim`, data can mutate unexpectedly. Define one encoding/schema version and test compatibility.

### 9.3. Limitations of the Illustrative Code

- Lacks a real KMS, DB transactions, retries, and full parser bounds.
- Hardcoded `KEY_ID` is illustrative only; production requires a key registry supporting older key versions.
- `os.urandom(12)` is a 96-bit random nonce; because each record uses a **fresh DEK and single encryption**, key+nonce reuse is avoided. Reusing one DEK across multiple records requires a dedicated nonce strategy.
- KMS `wrap_key` can fail after AES encryption; never persist a record missing its wrapped key. Transactions and retries must be handled properly.
- Plaintext DEK exists in memory and may linger in runtime copies; Python does not guarantee zeroization. Never take raw heap dumps from sensitive services.
- The KMS adapter must bind `encryption_context` on both wrap and unwrap, alongside permission enforcement.
- Never allow users to supply arbitrary `key_id`/KMS ARNs causing the app to use out-of-policy keys.
- Tag verification failures must **fail closed**—never return altered data or fall back to plaintext.
- Never log raw exceptions/locals/the `stored` object on decryption errors.
- The illustrated scope is a **recovery contact field**, not an account password.

### 9.4. Why Not Encrypt Account Passwords Using This Pattern?

If `plaintext` in this example were a user password and the backend stored decryptable ciphertext, a compromised KMS key could expose **every plaintext password** stored under that key. That is not an appropriate password verification design.

For login passwords, use **Argon2id/bcrypt/scrypt/PBKDF2** with individual salts and benchmarked costs. Envelope encryption suits **data the business genuinely needs to recover in original form**, such as contact details or documents, after evaluating permissions and query needs.

## 10. How Are Indexes, Search, and Analytics Affected?

Field-level encryption can substantially alter database capabilities.

### 10.1. Ciphertext Does Not Preserve Plaintext Equality

With AEAD and random nonces, encrypting the same plaintext multiple times yields **different** ciphertexts. This prevents leaking **equality patterns**, yet makes queries like:

```sql
-- Plaintext lookups do not work directly against
-- AEAD-encrypted recovery_contact_ciphertext.
SELECT user_id
FROM accounts
WHERE recovery_contact_ciphertext = :email_plaintext;
```

meaningless compared to matching raw emails. You cannot encrypt with a fresh nonce and test equality to find an existing row.

### 10.2. Options Based on Search Requirements

- **Decrypt after filtering a small row set** by verified tenant/account ID; suits cases without global search needs.
- **Blind index** such as keyed HMAC over normalized values: enables equality matching in certain designs, though it leaks equality/frequency and requires key, normalization, and rotation management.
- **Extract minimal non-sensitive metadata** for pre-filtering before decryption if permitted.
- **Use an equivalently authorized and protected search service** for complex queries, avoiding uncontrolled plaintext search indexes.

**Deterministic encryption** produces identical ciphertext for identical plaintext to allow equality searches, yet **leaks duplicate patterns**; for low-cardinality domains like gender, region code, or boolean flags, frequency reveals substantial information. Never simulate deterministic encryption with "AES-GCM using a fixed nonce": that design is dangerous.

### 10.3. A Blind Index Is Not Free Cryptography

An HMAC index enables equality queries, yet:

- Requires keeping its secret key separate from the DB.
- Requires consistent, versioned input normalization.
- Does not fully protect against frequency and metadata analysis.
- Key rotation may require rebuilding the index.
- Unsuitable for automating weak-password lookups by storing `HMAC(password)` as an analytics index.

Adding new indexes should be reviewed by security and data engineering. Never store plaintext copies "for faster queries" while still claiming data is encrypted at rest.

### 10.4. Decrypt Permissions Can Reshape Applications

If a worker only needs to verify account existence, do not grant it permission to decrypt full PII profiles. If a report needs aggregate statistics, consider aggregating/minimizing rather than decrypting millions of records.

**Decrypt privilege** must be tied to business purpose, account/tenant authorization, and auditing. Storing ciphertext in a DB does not make arbitrary `decrypt_all()` calls legitimate.

## 11. Key Lifecycle: Creation, Authorization, Rotation, and Destruction

### 11.1. Lifecycle of a Key

```mermaid
flowchart TD
    A["Create key in KMS/HSM per policy"]
    B["Attach key ID, owner, scope, algorithm"]
    C["Grant encrypt/decrypt by service identity"]
    D["Encrypt/unwrap with auditing and context"]
    E["Monitor usage, detect anomalous behavior"]
    F{"Rotate/revoke needed?"}
    G["Create new key version, update default for new writes"]
    H["Rewrap DEKs or re-encrypt data as needed"]
    I["Verify restores, replicas, and legacy decrypt"]
    J["Disable old key per schedule"]
    K["Destroy key after retention expires and verified"]
    A --> B --> C --> D --> E --> F
    F -- "Not yet" --> D
    F -- "Yes" --> G --> H --> I --> J --> K
```

Do not immediately delete an old key upon switching key aliases if backups, snapshots, or records remain decryptable only by the old key. Premature key destruction renders data **unrecoverable**.

### 11.2. Rewrapping DEKs Differs from Re-Encrypting Data

- **Rewrap:** unwraps or transforms the **wrapped DEK** from old KEK to new KEK, keeping the plaintext DEK and field ciphertext unchanged. Lighter-weight and can use provider key re-encryption APIs.
- **Re-encrypt:** decrypts data and encrypts anew with a **fresh DEK/nonce**, updating ciphertext and metadata. Incurs higher IO/CPU cost and broader plaintext exposure.
- **Rotating key material in KMS:** depending on provider, may create a new backend KEK version while still decrypting older ciphertexts; it does not mean every row's DEK changed.

If a **plaintext DEK** was exposed, merely rewrapping that DEK under a new KEK **does not make the old DEK secret again**. Consider re-encrypting data with fresh DEKs and assess previously exposed snapshots.

If a **KEK is suspected compromised**, evaluate to what extent an attacker could unwrap existing DEKs with it, whether they possess DB snapshots, as well as rotation/revocation policies.

### 11.3. Restoring Data from Old Backups

A two-year-old ciphertext backup may use a key version that is no longer the default. Disaster recovery plans must:

- Preserve **decrypt capability** for key versions within valid retention windows.
- Restrict restore-environment IAM; avoid sharing broad production rights.
- Verify full key alias/region/account and wrapped DEK metadata.
- Periodically test restores with synthetic data or in authorized environments.
- After restore, never enable sensitive APIs before verifying permissions and session state.

Do not design rotation while testing only "encrypt/decrypt a freshly created record." The system must **read historical data** throughout the required retention period.

### 11.4. Key Destruction Is High-Risk

Once a key is truly destroyed, corresponding ciphertext becomes undecryptable. While intentional for *crypto-shredding* data erasure designs, key deletion should not be treated as absolute legal/complete erasure in all situations.

Account for previously exported plaintext copies, logs, caches, backups under different keys, in-memory DEK copies, and retention rules. Destroying a key in KMS does not erase plaintext copies already written outside KMS.

## 12. Encryption at Rest for Backups, Snapshots, and Disaster Recovery

### 12.1. Different Types of Backups

| Backup Type | What to Verify |
|---|---|
| **Physical snapshot** | Is the snapshot ciphertext? Which key decrypts it? Who can restore/copy/share? |
| **Logical SQL export** | Is output plaintext after DB reads data? Is there a separate backup encryption layer? |
| **Continuous WAL/PITR archive** | Where are logs encrypted? Are keys kept long enough for arbitrary point-in-time restore? |
| **Cross-region replication** | Cross-region keys, account trust, grants, and failover policies |
| **Read replicas** | Is disk/TDE enabled on replicas? Who holds DB credentials? |
| **Data warehouse/CDC sink** | Was data decrypted prior to streaming? Encryption/privacy of the sink? |
| **Developer support snapshot** | Does it use real production data, and do keys/retention match? |

A **logical dump** created via SQL may contain password hashes, emails, or recovery metadata **in plaintext inside the dump file**, even when underlying disk TDE is always on. Encrypt backup/export files at an appropriate tier with separate key management.

### 12.2. Do Not Confuse Encrypted Backups with Verified Restores

An encrypted backup that cannot be restored is an availability failure. Test all of:

1. Reading/decrypting the backup with the proper key.
2. Restoring the database consistently to a chosen point in time.
3. Checking roles/grants, DB connectivity, and application health.
4. Confirming password hashes stayed intact, including scheme/salt/cost.
5. Testing synthetic logins via `verify`, without real passwords.
6. Testing rotation: older backups still restore after key changes.
7. Testing KMS outages and approved alternate recovery workflows.

### 12.3. Blast Radius of Backup Keys

If many backups/tenants share one broad-permission KEK, one KMS compromise can expose years of data. Keys can be partitioned by tenant, environment, region, or data class to limit damage—at the trade-off of higher complexity, cost, and key count.

Never use **development keys** to encrypt production backups, or send production backups to test environments with looser decryption rights.

## 13. Password Databases: What Needs Encryption and What Must Still Be Hashed?

### 13.1. Sample Credential Table

A baseline design might store:

```sql
-- Illustrative structure, not prescribing a schema for all DBs.
CREATE TABLE password_credentials (
    user_id BIGINT PRIMARY KEY,
    scheme VARCHAR(32) NOT NULL,
    encoded_hash TEXT NOT NULL,
    profile_version INTEGER NOT NULL,
    credential_version BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
```

A self-describing `encoded_hash` or metadata columns must suffice to verify with the **salt and cost that created the record**. When setting a new password, use a fresh unique salt and an approved KDF profile.

Volume/TDE encrypts the **physical storage** holding this table, making raw disk theft without keys ineffective. Still, the Auth service with DB access reads encoded hashes to verify, and logical dumps may contain them. Password hashes must be **strong independently of TDE**.

### 13.2. Should Whole Encoded Password Hashes Also Be Encrypted at the Application Layer?

Some organizations encrypt stored hashes with an extra layer for specific threat models. Consider the trade-offs:

- The Auth service must **decrypt encoded hashes before verification**; a compromised app or caller with decrypt rights still reads the hashes.
- Every login requires a KMS call or key cache, adding latency, availability dependency, and key lifecycle complexity.
- A KMS outage could block **every user from logging in**, even while the password DB works.
- If keys leak alongside a DB dump, the extra encryption layer loses value.
- Misconfiguration can break hash upgrades, resets, or backup restores.
- In many systems, TDE + proper password KDF + tight DB permissions strike a better balance than custom field encryption for hashes.

**Do not claim field-encrypting password hashes is always wrong**, yet require a clear threat model, review, backup/rotation plan, and benchmarks. Never use a custom AES wrapper to hide that password hashes are still fast MD5 or SHA-1.

### 13.3. Does Pepper Serve the Same Role as DB Encryption Keys?

No. Pepper is a server-side secret that may participate in creating/verifying password verifiers; TDE/DEK keys encrypt stored data. They have distinct **permissions, purposes, and lifecycles** and must not share one secret "for convenience."

If using pepper, verify it is isolated from the hash database, absent from crash dumps, and rotatable without locking out all users. Pepper still **does not replace** per-hash salts and KDF costs.

### 13.4. Do Not Store Passwords with AES Just to "Retrieve Them for Users"

A backend offering a **"view current password"** feature typically indicates passwords are stored in decryptable form or plaintext. This increases mass password exposure if keys or admin accounts are compromised.

The right flow is **password reset** after authorization verification, creating a new hash with fresh salt/cost—never emailing or displaying current passwords from the database. Letting users save their own passwords is the role of a user-side **password manager/vault**, not an Auth service decryption feature.

## 14. Read/Write Flows Must Keep Clear Boundaries

### 14.1. Writing Data

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Application
    participant K as KMS
    participant DB as Database/TDE
    U->>A: Sensitive data over TLS
    A->>A: Authorization, validation, data minimization
    A->>K: Request DEK/wrap or encrypt per policy
    K-->>A: Key material/handle per contract
    A->>A: AEAD encrypt (nonce + AAD + tag)
    A->>DB: Write ciphertext + metadata
    DB->>DB: TDE/volume encrypt when writing storage
    DB-->>A: Commit result
```

For a **new password**, replace the AEAD data-encryption step with a **password KDF hash + fresh salt/cost**; do not use application AEAD to store decryptable passwords.

### 14.2. Reading Data

1. Verify identity and **authorization to view the specific record/field** first.
2. Query ciphertext using least-privilege DB access.
3. Validate metadata version, key ID, and nonce/tag/AAD formats.
4. Request unwrap/decrypt from KMS under the service identity and proper context.
5. Verify the AEAD tag before consuming plaintext.
6. Use plaintext strictly within minimal business scope; avoid logging or queueing externally.
7. Emit audit metadata (event code, identity, purpose) without secrets.

### 14.3. When Decryption Fails

An authentication tag error may stem from modified ciphertext, wrong key/nonce/AAD, swapped records, or corruption. Never return partially decrypted data and never fall back to plaintext.

Never log `plaintext`, raw keys, or entire secret-bearing objects to "make debugging easier." You may log `DECRYPT_TAG_INVALID`, `KEY_UNAVAILABLE`, `FORMAT_UNSUPPORTED`, an authorized record correlation ID, and key version (without key material). Error classification also aids incident detection, while user-facing responses must not reveal key or tenant existence.

### 14.4. Transactions and Retries

If the application encrypts data and the DB write fails, a retry may reuse the **exact same** ciphertext if business logic permits. When **re-encrypting different content**, ensure an old key+nonce pair is never reused.

When updating an encrypted field, use a **credential/data version** or transaction to prevent lost updates, handle concurrent key rotation, and avoid mixing metadata from one version with ciphertext from another.

## 15. Distributed Systems: Scoping Keys by Service, Tenant, and Environment

### 15.1. Do Not Grant `kms:decrypt` Broadly Just Because the App Uses Encryption

Separate:

- Services allowed to **encrypt** new data.
- Services allowed to **decrypt** a specific data class/tenant/field.
- Backup jobs allowed to **copy ciphertext** without necessarily decrypting.
- Key administrators allowed to rotate/manage policies without reading plaintext data.
- Auditors allowed to read metadata/audits without keys or decrypted records.

Many platforms support service accounts, roles, and **encryption context**. Use them to bind operations to `tenant_id`, `data_class`, and `purpose` as supported by the provider; do not treat encryption context alone as a strong independent authorization layer.

### 15.2. Separating Development, Staging, and Production Environments

Production keys and production ciphertext should not enter unguarded dev/staging environments merely for debugging. When testing migrations/restores, prefer **synthetic** data and dedicated keys; if anonymized production data is used, evaluate re-identification risk and key scope.

Never lend production decrypt access to development services via shared KMS roles. Isolate accounts/projects, key policies, logs, backup retention, and operator permissions according to protection tiers.

### 15.3. Multi-Tenancy and Blast Radius

An application-layer authorization bug can cause a data leak even when ciphertext uses proper AEAD. Verify **tenant binding** before reads/writes; AAD helps block ciphertext swapping but does not replace access control.

Keys can be partitioned by tenant or data class to bound affected records if one key/role is compromised. Still, that raises key counts, API calls, and restore/rotation error risk. Choose partitioning based on threat model and operational capacity rather than defaulting to "one KMS key per record."

### 15.4. KMS Outages and Login Availability

When KMS becomes temporarily unavailable:

- Unlocked volumes/TDE may continue operating for some time or be affected upon restart depending on engine/provider; **never assume** identical behavior.
- Application field decryption may fail if valid cached DEKs are unavailable.
- Backup restores or key rotations may be blocked.
- If password hashes are field-encrypted and **every verify requires decryption**, logins may also fail.

Never mitigate an outage by **writing plaintext instead of ciphertext** or **skipping password verification**. Maintain fail-closed policies, bounded retries, circuit breakers, and tested key recovery runbooks.

## 16. After Data Exposure: How Much Does Encryption at Rest Reduce Risk?

Incident decisions cannot rest on "database encryption was turned on." Determine **whether exposed artifacts were ciphertext or plaintext**, whether keys were compromised, and what accesses actually occurred.

### 16.1. Classifying Exposed Artifacts

| Exposed Artifact | Investigation Question | Risks to Assess |
|---|---|---|
| Raw encrypted volume snapshot | Was the snapshot truly ciphertext? Did the adversary have key grants? | Lower risk if keys stayed isolated, though metadata may still be sensitive |
| Logical DB dump after engine decryption | What `password_hash`, PII, or tokens are in the dump? | Offline password guessing, leaked PII and credential metadata |
| Encrypted field values + wrapped DEKs | Were unwrap rights or KEKs compromised? | Scope by key, tenant, AAD, KMS grants |
| Read-only database account | Does the DB engine return plaintext under TDE? | TDE normally does not stop reading granted columns |
| KMS credentials/service identity | Which keys had decrypt rights? Was matching ciphertext also taken? | Potential bulk decryption depending on policy |
| Unencrypted backup file | How was it exported from DB and where stored? | May expose full decrypted dataset |
| Process dump/heap snapshot | Are DEKs, candidate passwords, or bearer tokens in RAM? | Runtime exposure outside at-rest boundaries |
| Encryption audit logs | Any anomalous requests, key IDs, or access patterns? | Verification and scoping signals, not complete proof alone |

### 16.2. Evaluation Across Two Example Cases

**Case A — encrypted drive stolen, keys safe:** adversary holds only volume ciphertext, without KEKs/DEKs or the unlocked host environment. The at-rest layer can block reading stored data if algorithms/configs/permissions were sound. Still check whether plaintext exports or core dumps accompanied it.

**Case B — SQL injection extracts logical export:** adversary obtains data returned by the database behind TDE, including encoded password hashes. Here TDE **does not block** the export, allowing offline guessing and PII abuse. Password KDFs, MFA/passkeys, abuse defenses, and incident response become the next lines of defense.

### 16.3. What to Do If a Hash Database Is Exposed?

If a dump contains usable password hashes:

1. Identify schemes, salts/costs/versions, and affected account counts.
2. Assess fast/legacy algorithms, weak passwords, and likely cracked records.
3. Coordinate incident response, forced resets, MFA/passkeys, and credential-stuffing detection.
4. Revoke sessions/refresh tokens per threat model, especially if tokens were included.
5. Upgrade KDF profiles for new credentials and run controlled verify-then-rehash or resets.
6. Check old backup snapshots: rehashing current records **does not delete dumps already stolen**.
7. Never send full password hashes into analytics tools for "quick investigation."

With plaintext passwords, risk is different and potentially severe; **never argue "the KDF is very slow" to downplay a plaintext leak**.

## 17. Designing Permissions and Control Evidence for Auditing

### 17.1. Control Map to Demonstrate

A review process should require evidence for:

- Which databases/volumes/backups **actually have encryption enabled**.
- Algorithms/key management supported by providers and configured per policy.
- KMS key owners, key policies, grants, and principals allowed to decrypt/rotate/delete.
- Snapshots/exports/replicas/CDC carrying matching protection levels.
- Audits covering snapshot creation, restores, decryption, key policy edits, and object access.
- Rehearsed key rotation and backup restore capabilities.
- Documented exceptions: unencrypted environments and remediation timelines.
- Password KDF status by scheme/cost/salt/legacy account count.
- Proof that logs/crash reporters do not emit passwords, tokens, or raw DEKs.

A screenshot showing "Encryption: Enabled" is a **configuration indicator**, not proof that every copy is encrypted or key access is constrained.

### 17.2. Separation of Duties

If one role can **export plaintext data, decrypt all ciphertexts, and disable auditing**, compromising that role has massive blast radius. Separate:

- Data operators managing DB availability without bulk PII field decryption rights.
- Key administrators managing lifecycles without reading DB rows.
- Application identities decrypting scoped by tenant/purpose.
- Security auditors reviewing policies and access events without handling secrets.

**Separation of duties** breaks if an app role is overly broad or everyone can impersonate the app role. Audit indirect permissions and workload identities, not only direct role assignments.

### 17.3. Correlating Audits Without Logging Secrets

Record events such as:

```text
ENCRYPTION_KEY_CREATED
KMS_DECRYPT_ALLOWED
KMS_DECRYPT_DENIED
KEY_POLICY_CHANGED
BACKUP_SNAPSHOT_CREATED
SNAPSHOT_SHARED
DATA_EXPORT_STARTED
DATA_EXPORT_COMPLETED
RESTORE_VALIDATION_PASSED
KEY_ROTATION_STARTED
KEY_ROTATION_COMPLETED
TAG_VERIFICATION_FAILED
```

Events use **key ID, purpose, principal/role, and correlation ID** at minimal detail—never plaintext passwords, raw DEKs, refresh tokens, or full SQL data. Sensitive audit data requires proper access control, retention, and tamper protection.

### 17.4. Never Confuse Compliance Checkboxes with Absolute Security

A compliance rule may mandate at-rest encryption, yet threat models still apply: a SQL injection returning plaintext does not vanish because of a compliance checkbox. Evaluate results by combining **configuration, permissions, practical testing, and password hashing**.

## 18. Performance and Availability When Enabling Encryption

Data encryption carries CPU/IO/KMS overhead depending on tier and hardware acceleration. Many cloud volumes/databases deliver low overhead in common workloads, yet claiming zero impact everywhere is inaccurate.

### 18.1. Sources of Overhead

| Layer | Possible Overhead Sources | How to Measure |
|---|---|---|
| Volume encryption | Crypto on IO path, block access, key mount/unlock | Before/after latency and IOPS throughput under load |
| TDE | DB page encryption, cache/read/write/log behavior | Query p95/p99, checkpoints, WAL, CPU, restarts |
| Field AEAD | Per-record encrypt/decrypt, data conversion | Request latency by payload size |
| Envelope encryption | Fetching/unwrapping DEKs, KMS quotas/network calls | KMS latency, errors, throttling, key cache hit rate |
| Key rotation | Rewrapping/re-encrypting, IO, KMS/API quotas | Job progress, DB locks, CPU, throughput |
| Backup restore | Decrypting backups, loading historical keys, data copy | Actual RTO/RPO, restore success |
| Password KDF | Argon2id/bcrypt/scrypt/PBKDF2 prior to login | KDF RAM/CPU p95/p99, concurrency, and queues |

**Password KDFs** and **data encryption** serve different purposes. If login slows down when enabling field encryption for user data, measure KDF, DB reads, KMS unwrapping, and session issuance separately to locate the real bottleneck.

### 18.2. How to Handle KMS Unavailability

- Never switch to **writing plaintext** when KMS/field encryption fails.
- Never allow reading encrypted fields without verifying tags.
- Never issue sessions when password verification cannot complete per policy.
- Use bounded retries, backoff/jitter, circuit breakers, and clear temporary error messages.
- Control slots/queues so retry storms do not overload KMS and Auth services.
- Never broaden `kms:decrypt` permissions just to "fix errors."

Some workloads may keep serving features **not requiring decryption** during an outage. Define this per business capability rather than letting sensitive read paths "fail open."

### 18.3. Large Key Rotations Can Trigger Write Amplification

Rotating DEKs and re-encrypting millions of rows forces the DB to read ciphertext, decrypt, re-encrypt, and write new versions—creating WAL/replication lag, lock contention, IOPS spikes, and KMS call surges.

Use **bounded concurrency, batching, checkpoints, idempotency, and CAS/versioning** to throttle load. Never let rotation jobs starve logins or password resets. Separate **KEK rewrapping** goals from **full data re-encryption** before committing to the cost.

### 18.4. Metrics to Monitor

- Percentage of fields encrypted by schema version.
- Allowed versus denied key/decryption access rates.
- KMS request latency, throttling, and outages.
- AEAD tag failure rate, separating data corruption from key errors.
- Backup encryption coverage and restore drill pass rate.
- Count of out-of-policy exports or replicas.
- KDF/credential profile coverage, especially legacy password hashes still logging in.
- p95/p99 latency for login, recovery, and sensitive reads/writes.
- Failed key rotations, pending rewraps, and legacy keys still tied to live data.

## 19. Migration: From an Unencrypted Database to Encryption at Rest

A live system may need upgrading from **plaintext storage** to volume/TDE or field-level encryption. Never mutate bulk production data without backup and restore plans.

### 19.1. Preparation Workflow

1. **Inventory** tables, files, WAL, snapshots, backups, exports, CDC, and read replicas.
2. **Classify data:** password hashes, PII, reset tokens, encrypted fields, audits.
3. **Lock down threat model** and target encryption tiers.
4. **Provision keys/roles/KMS policies** in proper environments and test decrypt rights.
5. **Test restores** and rotation strategies on synthetic data.
6. **Benchmark** IO/CPU/KMS quotas and latency changes.
7. **Plan rollout** by instance/volume/table or cohort with viable rollbacks.
8. **Verify all data paths** mid-migration: old/new nodes, replicas, exports, and app versions.

### 19.2. Enabling TDE/Volume Encryption May Require Infrastructure Operations

Some engines/providers enable encryption by provisioning a new encrypted volume/snapshot and migrating, while others offer managed TDE workflows. Never assume generic SQL or configuration commands apply across all databases.

**Before acting**, check current DB/OS/cloud documentation and versions, downtime/rollback plans, backup compatibility, and migration methods. Production key or volume changes should be executed by operators with appropriate authority.

### 19.3. Field-Level Encryption Migration

If a column previously stored plaintext:

```text
Old state:
  recovery_contact_plaintext

Transition state:
  recovery_contact_plaintext (controlled migration read-only)
  recovery_contact_ciphertext
  encryption_key_id / wrapped_dek / nonce / schema_version

New state:
  ciphertext + metadata only; purge plaintext per policy
```

A workable path:

1. Create the new schema.
2. Deploy code reading both old/new formats while **writing new records strictly encrypted**.
3. Batch re-encrypt older records within quota using fresh keys/nonces and defined AAD.
4. Use conditional updates to avoid overwriting concurrent modifications.
5. Test reads/writes, replay, rollback, and AEAD tag verification.
6. Close the plaintext read path only once all active records are upgraded or dispositioned.
7. Remove plaintext columns and plaintext-containing backups/exports per retention, auditing what cannot yet be purged.

**Warning:** dropping a plaintext column does not guarantee plaintext disappeared from WAL, snapshots, backups, or old storage pages. Enforce erasure, retention, and media/backup lifecycle policies.

### 19.4. Encryption Migration Does Not Replace Password Hash Migration

If legacy password hashes are still fast MD5/SHA-1, enabling TDE **does not turn stored verifiers into Argon2id**. Both efforts can run concurrently, yet remain distinct:

- **Storage encryption migration:** protects bytes on disk and in copies.
- **Password KDF migration:** upgrades hash creation/verification from verified passwords or resets with new salts/costs.
- **Recovery/session migration:** adjusts tokens, MFA/passkeys, and revocation capabilities per threat model.

Enabling TDE while leaving weak KDFs untouched still leaves logical SQL dumps vulnerable to cheap offline guessing.

## 20. Case Study: "TDE Was Enabled," Yet Password Hashes Still Leaked

A hypothetical service runs a cloud managed relational DB with:

- TDE/volume encryption enabled on the primary database.
- `password_credentials` still holding many low-cost bcrypt hashes and some legacy `SHA256(password)` records.
- Auth service connecting via an overly privileged DB account allowed to read both account and recovery tables.
- A SQL injection endpoint allowing extraction from the running database.
- Support engineers creating a logical backup for troubleshooting and uploading the CSV to object storage lacking proper encryption/ACLs.
- Operations believing "TDE protected the whole DB" and deprioritizing offline guessing risk.

### 20.1. Root Causes

**Mistake 1 — confusing protection layers:** TDE protects disk blocks, not data returned by the DB for executed SQL.

**Mistake 2 — overly broad DB permissions:** the application can read far more data than a request needs.

**Mistake 3 — legacy password hashing:** `SHA256(password)` has no work factor, enabling fast offline guessing from a logical dump.

**Mistake 4 — unmanaged exports:** CSV files hold decrypted data placed where encryption, key policies, and retention fail to match.

**Mistake 5 — missing inventory:** exports, backups, and object storage were not recognized as sensitive data stores.

### 20.2. Remediation Steps

1. Patch SQL injection with **parameterized queries**, audit the data-access layer, and test inputs.
2. Restrict DB privileges per account and service; isolate credential reads from unrelated workflows.
3. Lock down ad-hoc export tools; enforce separate encryption/IAM/retention on logical backups.
4. Scope the exposed dump; inspect password schemes/costs and PII.
5. Migrate legacy hashes to a dedicated KDF via verify-then-rehash or controlled resets—never "wrap" old digests and pretend migration is clean.
6. Select target KDF profiles by CPU/RAM benchmarks and guard KDF concurrency.
7. Audit MFA/passkeys, password resets, account takeover indicators, and session revocation.
8. Inspect TDE, snapshots, cross-region backups, and roles with KMS decrypt grants.
9. Track coverage for both **password KDFs** and **encryption at rest** separately rather than collapsing them into one score.

### 20.3. Desired Outcome

Operations should answer two separate questions:

- If attackers take only **raw encrypted disks/snapshots**, do they hold keys to read them?
- If attackers obtain a **logical password hash dump**, what is the offline guessing cost of every verifier, and how strong are remaining login/recovery defenses?

It is normal for those two questions to have different answers: **two technologies address two distinct threat models**.

## 21. Test and Verification Matrix

### 21.1. Testing At-Rest Encryption

| Test | Security Expectation |
|---|---|
| Volume detached / key missing | Cannot read data from ciphertext via unauthorized recovery paths |
| Snapshot copied to another account | Cannot restore/decrypt without proper key grants |
| Logical SQL export | Output file classified/encrypted separately; does not rely on source TDE |
| Read replica/cross-region | Encryption policies and key permissions apply in target region/account |
| Scheduled backups/PITR | WAL/logs and snapshots covered by encryption; restore test succeeds |
| DB crash/logs/temporary files | No plaintext written to uncontrolled stores |
| KMS key disabled in test env | System fails per design; no plaintext fallback |
| Key rotation across versions | Old data remains decryptable within retention; new key used for writes |
| AEAD ciphertext/tag tampered | Decryption fails, returns no data |
| Record `tenant_id`/`record_id` swapped | AAD/authorization stops cross-tenant substitution |
| Nonce generation/retries | No dangerous key+nonce reuse; metadata stays consistent |
| Data migration backfill | No active plaintext or unapproved plaintext read paths remain |
| Read/write performance | p95/p99, KMS/DB latency, and retries stay within guardrails |
| KMS auditing | Principal, action, scope identifiable; raw keys never logged |
| Restoring old-key backups | Succeeds in authorized sandbox with least privilege |

### 21.2. Testing Password Hashing and Authentication

| Test | Expectation |
|---|---|
| New password | Dedicated KDF + per-hash salt + approved cost |
| Old password | Verifies with stored salt/cost, rehashes when eligible |
| Malformed hash record | Fails safely, never accepts out-of-policy KDF parameters |
| Hypothetical leaked DB dump | KDF still resists offline guessing per stated assumptions |
| Password change/reset | Authorization checked, new hash generated, revocation per policy |
| Synthetic SQL injection | Cannot access beyond scope; parameterized queries |
| KMS/TDE outage | Never skips password verification or opens plaintext fallback |
| Exports/logging | Never writes plaintext passwords, pepper, JWTs, reset tokens, or full hashes |
| Browser/mobile | TLS enforced, no secrets sent to analytics/session replay |
| Sessions after password change | Tokens rejected per designed auth epoch/expiry/revocation |

### 21.3. Why Never Test with Real Credentials?

Use **synthetic data** and test accounts. Never export real user password hashes or hand production dumps to vendors merely to prove encryption works. Security testing that scatters real credentials can trigger an incident itself.

Verification should favor properties observable **without knowing plaintext passwords**: scheme/salt/cost metadata, KMS permissions, audits, file encryption status, synthetic restores, and KDF verification results on synthetic credentials.

### 21.4. You Cannot Prove Everything Just by "Not Seeing Plaintext in One Snapshot"

Running grep and finding no passwords in ciphertext is expected, yet it does not prove:

- Keys are unexposed or properly restricted.
- Logical exports/CDC lack plaintext copies.
- KMS key rotation preserves readability.
- TDE blocks SQL injection.
- Password hashes carry adequate work factors.
- Crash dumps omit tokens/passwords.

Test **end-to-end across control plane, data plane, and copy lifecycles**.

## 22. Common Misconceptions

| Misconception | Accurate Explanation |
|---|---|
| "Enabling TDE means we don't need bcrypt/Argon2id" | TDE protects storage; password KDFs defend verifiers against offline guessing |
| "Encryption at rest blocks SQL injection" | SQL on an open DB usually receives decrypted data |
| "AES-256 for passwords beats password hashing" | If passwords are decryptable, a leaked key exposes mass plaintext |
| "Salt itself is an encryption key" | Salt is non-secret; keys/pepper require separate protection |
| "Using KMS means keys never enter RAM" | Envelope encryption often delivers plaintext DEKs to processes |
| "Keeping keys in the same DB is fine because the DB is encrypted" | Anyone taking both DB and key can decrypt |
| "All backups auto-encrypt because source DB uses TDE" | Logical exports can be plaintext and need separate protection |
| "Full-disk encryption protects while unlocked" | Processes with read access see plaintext files |
| "A minidump can't hold DEKs/tokens" | Captured memory regions can contain keys and secrets |
| "Reusing an AES-GCM nonce is harmless" | Nonce reuse under the same key can break confidentiality and integrity |
| "An authentication tag is a hash of plaintext" | AEAD tags must be computed/verified with the right algorithm and key |
| "AAD removes the need for server authorization" | AAD binds context, not access rights |
| "Randomized encryption still supports direct equality search" | Ciphertexts vary per nonce; different query designs are needed |
| "Deterministic encryption leaks nothing" | Leaks equality/frequency, especially on small value domains |
| "Rewrapping a DEK replaces a leaked DEK" | Rewrapping only changes key protection; leaked DEKs call for re-encryption |
| "After rotating KEK, delete the old key right away" | Old backups/records may become undecryptable |
| "Dropping a plaintext column erases all copies" | WAL/snapshots/backups/exports may still hold plaintext |
| "Customer-managed keys are automatically safer" | IAM, grants, rotation, backups, and blast radius determine real security |
| "One shared key for all data classes is simpler and fine" | Shared keys enlarge blast radius; partitioning by risk may fit better |
| "Passkeys make database encryption unnecessary" | PII, session/recovery data, and backups still need protection |

## 23. Implementation Checklist and Self-Check Questions

### 23.1. Threat Model and Design Checklist

- [ ] Identified assets to protect: password hashes, PII, recovery metadata, session tokens, and backups.
- [ ] Distinguished storage thieves, DB SQL readers, app compromises, and KMS key compromises.
- [ ] Selected volume/TDE/field encryption based on threat model, not just available toggles.
- [ ] All password credentials use Argon2id/bcrypt/scrypt/PBKDF2 with approved salts/costs; never reversibly encrypted.
- [ ] Mapped WAL/logs, temporary files, snapshots, logical exports, CDC, replicas, and analytics.
- [ ] Separated DB and decrypt permissions by service/tenant/data class as needed.
- [ ] Protected KEKs/DEKs and managed key IDs/versions properly; never stored plaintext keys with data.
- [ ] Where AEAD is used, standard-library algorithms, per-key unique nonces, verified tags, and context-binding AAD.
- [ ] Never use AES-GCM with a fixed nonce to fake deterministic encryption.
- [ ] Designed search/indexing for ciphertext fields accounting for equality/frequency leakage.
- [ ] Implemented safe failures on decrypt/tag/KMS errors with zero plaintext fallback.

### 23.2. Operations Checklist

- [ ] TDE/volume encryption genuinely active across primaries, backups, replicas, and regions per policy.
- [ ] Logical exports separately encrypted and never uploaded to public buckets.
- [ ] KMS grants, key administrators, decrypt callers, and snapshot shares audited regularly.
- [ ] Key rotation distinguishes KEK rewrapping from DEK re-encryption; old keys not destroyed prematurely.
- [ ] Backup restores and PITR rehearsed with older key versions in authorized environments.
- [ ] p95/p99 measured separately for KMS, DB, decryption, and password KDF.
- [ ] Migrations use versioning/CAS and bounded concurrency without crashing Auth services.
- [ ] Logs/APM/crash reports exclude candidate passwords, raw DEKs, pepper, tokens, and full hashes.
- [ ] Alerts configured for anomalous decrypts, key policy edits, snapshot shares, and unauthorized exports.
- [ ] Runbooks ready for KMS outages, key compromises, ciphertext corruption, and DB dump leaks.
- [ ] Data retention and backup lifecycles address historical plaintext copies post-migration.
- [ ] Full testing uses synthetic credentials, never unapproved production dumps.

### 23.3. Self-Check Questions

1. What attacker types does encryption at rest stop, and which does it not stop?
2. Why can a TDE-enabled database still return password hashes via SQL `SELECT`?
3. How does password hashing differ from standard encryption regarding reversibility?
4. Why must new passwords use a dedicated KDF even when the entire volume is encrypted?
5. What are the differences among volume encryption, TDE, and field-level encryption?
6. Is a logical SQL dump automatically encrypted when the primary DB runs TDE?
7. How do KEK, DEK, and wrapped DEK differ in role?
8. Why must plaintext DEKs/KEKs never reside in the same backup as ciphertext?
9. Can a KMS return a plaintext DEK to an application? What memory-dump risk does that create?
10. What extra problem does AEAD solve beyond confidentiality-only encryption?
11. How dangerous is reusing an AES-GCM nonce under the same key?
12. How can AAD prevent swapping ciphertexts across tenants or rows?
13. Why does AAD not replace account-level authorization?
14. How does randomized-nonce field encryption affect equality searches?
15. What limitations and risks come with blind indexes?
16. How does rewrapping a DEK differ from re-encrypting data?
17. If a plaintext DEK was once exposed, is rotating only the KEK enough?
18. Why cannot old keys be destroyed immediately after rotation if old backups still need restoring?
19. During a KMS outage, which fallback approaches are unsafe?
20. Why does dropping a plaintext column not guarantee data disappeared from WAL and snapshots?
21. How do password salts, pepper, and data encryption keys differ in purpose and secrecy?
22. When a decrypted database dump leaks, which remaining defenses matter most?
23. How do you distinguish account-level password hash coverage from encrypted-storage coverage?
24. What leak paths exist beyond encrypted data files?
25. How can you test encryption at rest without exposing real passwords/hashes?

**Key takeaway:** **Encryption at rest and password hashing are independent yet complementary defensive layers.** Volume/TDE and backup encryption protect data when storage media or ciphertext copies are stolen without keys; field-level AEAD can further protect selected fields against database-only readers lacking decrypt rights. Even so, SQL injection, compromised apps, plaintext exports, core dumps, and key compromises require their own defenses. Account passwords must be stored via **Argon2id, bcrypt, scrypt, or PBKDF2 with individual salts and proper costs**, never decryptable encryption. Real security depends on **key management, access controls, backups, recovery, rotation, monitoring, and real testing**, not simply checking an "encryption enabled" box.
