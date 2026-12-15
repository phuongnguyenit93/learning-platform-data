# Database Key Storage — Securely Storing Cryptographic Keys Related to Databases

> **Chapter:** Key storage  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — understanding the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction; connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to design secure key protection systems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **storing keys in a database**, **storing wrapped data keys in a database**, and **database encryption at rest** such as TDE—three related concepts that are not equivalent.
2. Explain why placing **plaintext DEKs/KEKs/private keys** in the same database as ciphertexts typically creates a severe risk.
3. Design an **envelope encryption** architecture: DEKs encrypt data, KEKs reside in a KMS/HSM, and the database stores only data ciphertexts alongside wrapped DEKs and metadata.
4. Establish a **trust boundary** model, least privilege, separation of DBA/app/KMS duties, authentication, and tenant/object-level authorization.
5. Design a schema storing `key ID/version`, algorithm, nonce/IV, AAD schema, wrapped DEK, encryption format, lifecycle metadata, and provenance **without storing raw keys**.
6. Understand how to handle **transaction consistency, key rotation, rewrap/re-encrypt, backup/restore, replicas, migrations, and cryptographic erasure**.
7. Read **PostgreSQL SQL** and **Java 17/JCA** examples for storing ciphertexts and wrapped data keys with explicitly stated security limitations.
8. Evaluate **data leakage, compromised DBAs, SQL injection, compromised applications, log/backup leakage, metadata tampering, rollback, and KMS outages**.
9. Build checklists, negative tests, and response runbooks when key material is discovered stored in the wrong place.

## 2. What Is Database Key Storage?

**Database key storage** can mean several different things in practice:

- **Storing key material directly in the database:** an `aes_key` column containing plaintext symmetric keys or private keys; this typically increases risk substantially.
- **Storing wrapped/encrypted keys:** the database holds `wrapped_dek` **without unrestricted access to the KEK** needed to unwrap it; this is the common envelope encryption pattern.
- **Storing key metadata:** key IDs, aliases, versions, owners, purposes, statuses, references to KMS/HSM; containing no raw secrets.
- **Database-side encryption/TDE:** the DBMS uses a key hierarchy to encrypt files/pages/logs; applications do not necessarily see data keys.

You must pinpoint **which keys live where**, **who can use them**, and **which adversaries each layer protects against**.

### 2.1. Comparing Three Options

| Option | What the Database Stores | Where the KEK or Root of Trust Resides | Characteristics |
| --- | --- | --- | --- |
| **A — Common mistake** | Encrypted data **and** plaintext AES keys in another table | Same DB, same privileges | Stealing a DB dump yields both keys and ciphertexts |
| **B — Envelope encryption** | Data ciphertext, nonce/tag, **wrapped DEK**, key reference | KMS/HSM/keystore with a separate IAM boundary | A DB dump alone is hard to decrypt unless KEK or runtime secrets are also compromised |
| **C — TDE** | Tablespaces/pages/logs encrypted at the storage layer per DBMS | TDE key hierarchy/keystore/KMS depending on product | Protects matching files/volumes/backups, yet valid DB queries still return plaintext |

A system may combine **TDE + application-level envelope encryption**. The two layers address different risks; never write "TDE is enabled so data access controls are unnecessary."

### 2.2. What Kind of "Key Stored in DB" Is Acceptable?

A **wrapped DEK** is **ciphertext of key material**; it remains a sensitive asset with respect to integrity, provenance, availability, and lifecycle dependencies. However, it differs from a **plaintext DEK**: someone with read-only database access, lacking KEK rights or a valid unwrap path, cannot simply turn a wrapped DEK into a usable AES key.

**Do not infer** that "encrypted once" guarantees safety. Verify that:

- The key-wrapping algorithm provides **integrity protection** and is applied properly.
- **The KEK** resides outside what can be read alongside the database.
- `Decrypt`/`Unwrap` permissions at KMS are granted only to authenticated, authorized workloads.
- Wrapped key metadata cannot be arbitrarily altered or copied to bypass object/tenant authorization.
- Versioning, rotation, backups, and recoverability lifecycles exist.

## 3. Distinguishing Three Database Encryption Layers

### 3.1. Encryption at Rest on Disk or Cloud Volumes

Disk/volume encryption protects storage media or snapshots when the corresponding key is absent. Once the volume is mounted and the DB process has read access, queries typically still return plaintext.

**It does not protect against a DBA with `SELECT` access**, an application compromised by SQL injection, or data exported to APIs/logs. Each technology carries provider-specific capabilities and responsibilities.

### 3.2. Transparent Data Encryption (TDE)

**TDE** is how a DBMS encrypts part or all of its datafiles, logs, and related components depending on the product. Its key hierarchy may use a **database encryption key** wrapped by a certificate/master key/keystore or KMS.

TDE helps protect **physical database files and backups** within supported scope, yet:

- The DBMS decrypts transparently when serving valid queries.
- `SELECT sensitive_column FROM ...` still returns plaintext to authorized principals.
- SQL injection or overly broad roles can still access plaintext.
- TDE key management may be operated by the DBMS/provider; **never assume the key lives strictly inside an HSM or is always non-exportable**.
- Coverage across temporary files, replication logs, dumps, backups, caches, and exports **must be verified per product**.

### 3.3. Application-Level / Field-Level Encryption

The application encrypts values **before sending data to the database**, so the database typically receives only ciphertext for selected fields.

With **envelope encryption**, the app can:

1. Request a data key from KMS or use a key handle per design.
2. Use the DEK to encrypt fields/files with an AEAD like AES-GCM.
3. Persist ciphertext, nonce, tag, AAD schema, wrapped DEK, and key reference.
4. On read, verify object authorization, call KMS unwrap, and run AEAD verify/decrypt.

This reduces the ability of a DB-only attacker to read plaintext, **yet the app needs DEKs/plaintext during processing**, so a compromised application can still leak data or abuse KMS.

### 3.4. Comparing Threat Coverage

| Adversary / Scenario | Disk Encryption | TDE | App-Level Envelope Encryption |
| --- | --- | --- | --- |
| Physical disk removed/stolen | Usually helpful when keys are separate | Helpful for files within scope | Data already encrypted at app layer |
| Database file/snapshot stolen | Depends on snapshot/key handling | Usually helpful if backups are properly protected | DB dump holds ciphertext/wrapped DEKs |
| DBA querying plaintext | Usually **does not** protect | Usually **does not** protect | Can restrict sensitive-field reading if DBA lacks DEKs/KMS |
| SQL injection in application | Does not solve | Does not solve | Still needs authorization; ciphertext can be read/swapped |
| App server & KMS creds compromised | Does not solve | Does not solve | **Can be decrypted** if attacker holds unwrap/object rights |
| Key leaked via logs or memory dumps | Not specifically addressed | Depends on system scope | Risk remains if plaintext DEKs exist in app |
| Backup restore | Requires key/volume controls | Requires proper TDE key hierarchy | Requires wrapped DEK, KEK/key version, nonce/tag/AAD |

**No encryption layer replaces access controls, auditing, and incident response.**

## 4. Threat Modeling Before Choosing Key Storage

Before designing a `crypto_keys` table or choosing a KMS, answer:

1. **Assets:** plaintext data, DEKs, KEKs, signing keys, credentials, metadata, audit evidence.
2. **Adversaries:** DB-dump thief, internal DBA, SQL-injection attacker, compromised app, KMS admin, cloud operator, insider, attacker controlling backups.
3. **Adversary capabilities:** read tables? modify columns? call KMS? read process memory? edit IAM? trigger restores? read audits?
4. **Boundaries:** database, app runtime, KMS/HSM, IAM identities, network, CI/CD, secrets, backups, and DR regions.
5. **Properties to protect:** confidentiality, integrity, availability, separation of duties, tenant isolation, key provenance, revocation.
6. **Blast radius:** one row, one tenant, multiple key versions, or a shared master KEK?
7. **Recoverability:** would key loss or deletion render historical data unreadable?
8. **Compliance obligations:** personal/financial data, retention/legal holds, HSM requirements, algorithms, and cryptoperiods.

### 4.1. Three Scenarios to Separate

**Scenario A — Only DB backup leaked.** If app-level data is ciphertext + wrapped DEKs and the KEK stays outside the DB uncompromised, the attacker struggles to decrypt assuming sound primitives and key management.

**Scenario B — Attacker modifies data in the DB.** They may attempt to swap ciphertexts, metadata, or wrapped DEKs; AEAD/wrapping detects many tampering attempts, yet **does not automatically block replaying an entire valid old blob**, swapping a whole row, or manipulating unauthenticated metadata.

**Scenario C — App runtime compromised.** Attackers can read in-request plaintext or use the app's `KMS Decrypt` rights. **Envelope encryption is not a silver bullet** against full application compromise; workload identity, IAM scoping, object authorization, monitoring, data minimization, and egress controls are still required.

### 4.2. Do Not Confuse "Non-Exportable Key" with "Unabusable Key"

A non-exportable KEK inside an HSM can still be abused via **`Decrypt`/`Unwrap` APIs** if a compromised workload holds rights to call them.

Controls must combine: key policies, workload identity, app-layer access control, tenant/object checks, KMS encryption context where appropriate, auditing, rate limiting, anomaly detection, and revocation capability.

## 5. Separating DEKs, KEKs, and the Root of Trust

### 5.1. Recommended Architecture

```mermaid
flowchart TB
    U["Authenticated caller"] --> A["Application: object authorization"]
    A --> K["KMS/HSM: KEK handle + IAM policy"]
    K -->|GenerateDataKey / Unwrap| A
    A -->|AES-GCM on data| D["Database: ciphertext + nonce/tag"]
    A -->|Store key ciphertext| W["Database: wrapped DEK + key reference"]
    D --- W
    O["Key owner + audit + rotation policy"] --> K
    O --> R["Key inventory / dependency graph"]
    W --> R
```

In this design:

- **DEK** encrypts a row/object/field or bounded dataset.
- **KEK** resides in KMS/HSM and wraps/unwraps DEKs.
- **Wrapped DEK** can sit with ciphertext to facilitate restore/migration.
- **Key reference** ties to provider resource/version semantics.
- **Key inventory** records owner, purpose, data dependencies, access policy, cryptoperiod, and backups.
- **Application** decides whether the caller has object/tenant rights before using keys.

### 5.2. Never Store a Plaintext KEK in Another Table

Architectural flaw:

```text
TABLE customer_data:
  tenant_id | ciphertext | aes_key_id

TABLE secret_keys:
  aes_key_id | plaintext_aes_key
```

If the same DB principal or DB dump can read both tables, **splitting tables creates no meaningful cryptographic boundary**. SQL grants may add hurdles for some principals, yet DBA/admin access, backups, snapshots, and app SQL permissions remain exposed.

### 5.3. Separate Wrapped Records Do Not Prove Distinct DEKs

A sound key hierarchy can use one KEK wrapping many DEKs. However, if the app accidentally reuses the same DEK across every object, having many wrapped DEK records yields no real key independence.

Generate DEKs with an **approved CSPRNG/KMS**, following designed scope, and enforce nonce/usage limits.

### 5.4. A Wrapped Key Can Have Multiple Recipients

One DEK can be wrapped under multiple KEKs or recipient public keys across systems. The database then holds **multiple key envelopes**:

```text
Plaintext DEK (only while processing)
  ├── wrapped under KEK-A (prod region)
  ├── wrapped under KEK-B (approved DR)
  └── wrapped for designated recipient C
```

More wrappers mean more DEK recovery paths to govern. **Deleting one wrapper does not make recipients forget a DEK they already unwrapped**, and cryptographic erasure must verify **all valid copies and wrapping paths**.

## 6. Key and Secret Types Related to Databases

| Asset | Store Plaintext in DB? | Recommended Storage / Management |
| --- | --- | --- |
| **DEK** | No, except evaluated special models with other boundaries | Wrapped DEK + metadata; plaintext only in trusted runtime as needed |
| **KEK/master key** | Typically **no** | KMS/HSM/keystore with independent policies |
| **TDE key** | Per DBMS/provider; avoid manual copying | DBMS keystore/KMS with governance and DR |
| **Private signing key** | Never plaintext in business tables | Appropriate HSM/KMS/keystore; DB holds key ref only |
| **Public key/certificate** | Can store if appropriate; not secret | Fingerprints, trust anchor/identity validation, versioning |
| **HMAC key** | Never plaintext next to MACed data | Appropriate KMS/HSM/secret manager or wrapped secret |
| **Password pepper** | Never alongside password hash DB | Secret manager/KMS/HSM per design |
| **Password salt** | Yes | Salts are non-secret; pair with password KDF |
| **AES-GCM nonce/IV** | Yes | Must guarantee per-key uniqueness and metadata integrity |
| **Key ID, alias/version, algorithm** | Yes | Modifiable/audited metadata; never blindly trust arbitrary IDs |
| **Wrapped DEK** | Yes | Integrity-protected wrapping, bound to context and permissions |
| **PSKs, recovery secret shares** | Avoid plaintext in business DBs | Secret stores/secure provisioning, quorum where appropriate |

### 6.1. Key Registry vs. Encrypted Data Table

A **key registry** manages assets at the **logical key family / KMS KEK resource** level, while each encrypted row holds its own **wrapped DEK** and parameters.

Example:

```text
crypto_key_registry
  key_ref -> kms resource + owner + purpose + lifecycle policy

encrypted_document
  tenant_id + doc_id + ciphertext + nonce + wrapped_dek
  + wrapping_key_ref + format_version + timestamps
```

**The registry need not hold raw KEKs/DEKs.** Never create an accessible `key_registry` table and dump plaintext secrets into it.

## 7. Data Write Flow with Envelope Encryption

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Application
    participant K as KMS
    participant DB as Database
    C->>A: Create document(tenant, content)
    A->>A: Authenticate + authorize caller/tenant
    A->>K: GenerateDataKey(approved KEK, context)
    K-->>A: Plaintext DEK (sensitive) + wrapped DEK
    A->>A: Generate unique IV and AES-GCM Encrypt with AAD
    A->>DB: INSERT ciphertext, tag, IV, wrappedDEK, keyRef, format
    DB-->>A: COMMIT
    Note over A: Bound and clear DEK copies in RAM where possible
    A-->>C: Result + object ID
```

Notable security steps:

1. **Authenticate the caller** and derive tenant/object from trusted sources.
2. Select an **approved KEK per policy**, never accepting arbitrary client-sent `kekId`.
3. If the API returns a **plaintext DEK**, keep it as briefly as possible.
4. Encrypt with an **AEAD like AES-GCM**, proper nonce/IV, and canonicalized AAD.
5. Persist **ciphertext and key envelope** plus metadata inside one database transaction.
6. If DB write fails, never log the DEK; handle retries/idempotency to avoid orphaned artifacts.
7. Return business success only after the database commit succeeds per contract.

### 7.1. Never Assume KMS `GenerateDataKey` Always Returns Identical Types

Provider APIs differ: `GenerateDataKey` may return raw DEK + wrapped DEK, whereas `CreateKey` creates a key resource/handle, and `Encrypt` wraps an external secret. **Read your provider's API contract before designing.**

Specifically: if the app receives a plaintext DEK, never claim "DEKs never leave KMS."

### 7.2. Who Selects AAD?

AAD should derive from **verified metadata** (e.g., server-managed tenant ID and object ID), with versioned, unambiguous encoding.

Conceptual example:

```text
aad = canonicalEncode(
    protocol = "encrypted-document-v1",
    tenantId = authorizedTenantId,
    objectId = serverAssignedDocumentId,
    formatVersion = 1
)
```

Never concatenate strings arbitrarily like `tenant + "|" + objectId` when fields can contain delimiters without canonical encoding. Production protocols should use **length prefixes or a canonicalized standard format**.

### 7.3. KMS Context Differs from AES-GCM AAD

A KMS may support **encryption context/AAD for the wrapped DEK ciphertext**. Application AES-GCM also has its own AAD for **data ciphertext**.

These two layers relate yet are not identical:

- KMS context must be supplied identically to unwrap if required by the provider.
- AES-GCM AAD must match byte-for-byte on decryption.
- Never treat encryption context as secret; providers may log context.
- Never treat client-asserted context as proof of authorization.
- Format changes require versioned migrations/compatibility.

## 8. Data Read and Decryption Flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Application
    participant DB as Database
    participant K as KMS
    C->>A: Read document(tenant, object)
    A->>A: Authenticate + authorize tenant/object
    A->>DB: SELECT ciphertext, wrappedDEK, IV, keyRef, format
    DB-->>A: Stored encrypted record
    A->>A: Validate keyRef/algorithm/format against policy
    A->>K: Unwrap(wrappedDEK, approved context)
    K-->>A: Plaintext DEK (sensitive)
    A->>A: AES-GCM decrypt + verify tag and AAD
    A-->>C: Plaintext only after successful authentication
```

### 8.1. Order Matters

**Never** call KMS `Decrypt` on ciphertext first and ask afterward whether the caller may read the object. Whenever possible, authenticate/authorize **before** unwrapping to prevent KMS abuse, side channels, and unnecessary cost.

In multi-layered apps, final authorization checks must still execute at the data-read point, even if a gateway authenticated the session.

### 8.2. What to Validate When Reading from the DB?

- Exact **tenant/object** matching verified authorization.
- `format_version` and `algorithm` metadata within the allowlist.
- `wrapping_key_ref` permitted for this domain/tenant.
- Reasonable sizes for wrapped DEK and ciphertext; reject unbounded blobs from the DB.
- Proper lengths for nonce/IV and tag.
- KMS decrypt/unwrap invoked with **exact context** and service identity.
- If the AEAD tag fails, **never return partial plaintext** and never fall back to unauthenticated decryption.
- Audit failures cleanly without logging raw secrets or sensitive data.

### 8.3. Why Still Validate Metadata Integrity?

A DB attacker could modify `algorithm` or `key_ref` if those columns are unprotected. If the app trusts row values blindly to pick algorithms or keys, downgrade/confusion or unintended key access can occur.

**Allowlist** algorithms, versions, and key references against server-side policy; bind key metadata into **AAD/wrapping context** per protocol, and rely on trusted sources outside the DB for authorization-critical values.

## 9. SQL: Schema for Storing Ciphertext and Wrapped DEKs

The PostgreSQL example below illustrates **one DEK per document**. `bytea` columns store ciphertexts/nonces/wrapped DEKs—**never plaintext key material**. The model does not depend on a specific KMS library or DBMS product.

### 9.1. Key Registry Holding Metadata Only

```sql
-- Illustrative PostgreSQL. This database NEVER stores raw DEKs or raw KEKs.
CREATE TABLE crypto_key_registry (
    key_ref              TEXT PRIMARY KEY,
    key_kind             TEXT NOT NULL,
    purpose              TEXT NOT NULL,
    environment          TEXT NOT NULL,
    owner_team_id        TEXT NOT NULL,
    custodian_team_id    TEXT NOT NULL,
    kms_provider_ref     TEXT NOT NULL,
    lifecycle_state      TEXT NOT NULL,
    allow_new_encryption BOOLEAN NOT NULL,
    created_at           TIMESTAMPTZ NOT NULL,
    last_review_at       TIMESTAMPTZ,
    CHECK (key_kind IN ('KEK', 'PUBLIC_VERIFY', 'SIGNING_REF')),
    CHECK (lifecycle_state IN (
        'PENDING', 'ACTIVE', 'DECRYPT_ONLY',
        'DISABLED', 'PENDING_DELETION', 'DESTROYED'
    ))
);
```

**Note:** `key_ref` must be a system-issued/canonicalized identifier reconciled with canonical KMS key identities, never blindly trusting request inputs. A registry row alone does not validate `owner_team_id`; join against directory/approval policies.

### 9.2. Encrypted Document Storage Table

```sql
CREATE TABLE encrypted_document (
    tenant_id        TEXT NOT NULL,
    document_id      UUID NOT NULL,
    crypto_format    SMALLINT NOT NULL,
    data_algorithm   TEXT NOT NULL,
    nonce            BYTEA NOT NULL,
    ciphertext_tag   BYTEA NOT NULL,
    wrapped_dek      BYTEA NOT NULL,
    wrapping_key_ref TEXT NOT NULL
                     REFERENCES crypto_key_registry(key_ref),
    aad_schema       TEXT NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, document_id),
    CHECK (crypto_format = 1),
    CHECK (data_algorithm = 'AES-256-GCM'),
    CHECK (octet_length(nonce) = 12),
    CHECK (octet_length(ciphertext_tag) >= 16),
    CHECK (octet_length(wrapped_dek) > 0)
);
```

**`CHECK` constraints enforce only minimal syntax**, not valid AEAD tags, per-key nonce uniqueness, tenant ownership of key references, or caller identity. A SQL-valid ciphertext row can still fail decryption.

### 9.3. Important Characteristics

- `PRIMARY KEY (tenant_id, document_id)` unambiguously identifies the object.
- `wrapped_dek` travels with the record for recovery when KMS permissions allow; it still requires integrity and access protection.
- `wrapping_key_ref` references the registry yet **does not prove** KMS material/versions match.
- 12-byte `nonce` fits the chosen AES-GCM profile; **uniqueness must be enforced by the encryption process**, not just `CHECK length`.
- `ciphertext_tag` holds ciphertext and authentication tag bytes; no plaintext attached.
- `aad_schema` specifies how to reconstruct AAD; **never trust arbitrary schemas** from attackers—allow only approved versions.
- RLS/column grants may be layered on, yet **never replace** application authorization and key IAM.

### 9.4. Why Never Put Raw DEKs in Tables?

Anti-pattern:

```sql
-- WRONG: if DB dump leaks, attacker gets both ciphertext and plaintext DEK.
CREATE TABLE insecure_document (
    document_id UUID PRIMARY KEY,
    ciphertext BYTEA NOT NULL,
    dek_plaintext BYTEA NOT NULL
);
```

Storing `dek_plaintext` **under an obscure column name or Base64** is still storing a plaintext key. Base64/hex changes representation only, **adding zero security**.

### 9.5. Key Versions and Wrapped Ciphertext Formats

Some providers embed key references/versions inside the wrapped ciphertext blob; others use external parameters or provider-specific material version semantics.

Never assume every KMS uses an independent `keyVersion=v1` or permits choosing arbitrary key IDs at decryption. Production schemas must store **exact recovery parameters required by the provider**, plus format/provenance for future migrations.

## 10. Transaction Consistency and Failure Modes

### 10.1. A Ciphertext Record Must Stay Atomic with Its Envelope

Writing ciphertext and wrapped DEK in separate transactions easily creates undecryptable data if one step fails. Typically use **a single database transaction** persisting ciphertext, nonce, wrapped DEK, key reference, and format metadata together.

```text
KMS GenerateDataKey
    ↓
AES-GCM encrypt
    ↓
BEGIN TRANSACTION
    INSERT encrypted_document(
        ciphertext_tag, nonce, wrapped_dek, wrapping_key_ref, ...
    )
COMMIT
    ↓
Return business result
```

**KMS and the database do not share one ACID transaction** by default. If KMS generates a data key cleanly and the DB insert fails, handle retries/idempotency cleanly—never assume a DB rollback "erases" generated key material or KMS audit events.

### 10.2. Failure Types

| Failing Step | Consequence | Handling Approach |
| --- | --- | --- |
| KMS `GenerateDataKey` fails | No approved DEK available | Fail closed; never fall back to seed/time |
| App encryption fails | No valid ciphertext produced | Write no bogus record; best-effort clear owned buffers |
| DB insert fails | Ciphertext not saved | Retry per contract, avoid duplicate creates |
| DB commit uncertain | May have committed before client timeout | Use idempotency keys and query state |
| KMS unwrap fails on read | Cannot recover plaintext | Check IAM/key state/context; never fall back to plaintext keys |
| AEAD tag failure | Integrity/metadata/key mismatch | Reject data and investigate per severity |
| Key version disabled | Legacy data unreadable | Restore/roll over per runbook; never grant blanket permissions |
| Partial migration write | Mix of old/new envelopes across rows | Use versioned formats, atomic CAS, and resumability |

### 10.3. Never Write Plaintext to "Temporary Staging Tables"

Some pipelines decrypt data in the app and write plaintext into a `staging_table` before running a re-encryption job. If staging lives in the same DB, redo/WAL logs, backups, and replication can carry **plaintext** much longer than intended.

Prefer **bounded in-memory streaming/batching**, tight transaction boundaries, and secure temporary storage where needed. If staging is unavoidable, treat it as **sensitive data** with its own lifecycle, policy, encryption, retention, and auditing.

## 11. Access Permissions: DBA, Application, and KMS Hold Different Roles

A system involves at least these actors:

| Actor | Needs to Perform | Should Not Have by Default |
| --- | --- | --- |
| **DBA** | Tuning, backups, replication, schema migrations per authority | `KMS Decrypt` on all customer DEKs |
| **Application write service** | Create/update ciphertexts and key envelopes | Modify master KEKs, export HSM keys |
| **Application read service** | Read authorized objects and unwrap matching DEKs | Cross-tenant rights or full KMS admin |
| **KMS administrator** | Manage key policies/rotations per workflow | Read all customer application plaintext |
| **Key owner** | Define purpose, cryptoperiod, scope, grants | View raw keys merely for being owner |
| **Security/SOC** | Audit, detect abuse, incident response | Copies of plaintext DEKs/KEKs |
| **Backup/DR service** | Controlled recovery of data and key references | Standing read access to all tenants' data |
| **End user** | Read/edit objects they own | Specify arbitrary key references or KMS contexts |

### 11.1. TDE Does Not Replace Row-Level Authorization

A user may authenticate with valid SQL credentials yet lack permission to read another tenant's document. TDE encrypts pages, yet when the DB serves a query, plaintext flows to any DB-permitted client.

You need:

- Application-level object/tenant authorization.
- DB roles and **row-level security** where suitable, never as the sole defense.
- Separate read/write/admin roles and production/non-production environments.
- KMS permission scoping by workload identity, key, and context.
- Auditing of both DB access and KMS `Decrypt`/`Unwrap` events.

### 11.2. Preventing Confused Deputy

Suppose an app holds `KMS Decrypt` permissions across multiple KEKs. If a client can pass `keyRef="other-tenant-key"`, the app becomes a **confused deputy** unwrapping on the attacker's behalf.

Select key references from **server-side mappings and policies** derived from authenticated tenant/object identity—never trust key IDs in request payloads. On DB reads, cross-check stored key references against governed allowlists and identity/data ownership, as DB rows can also be tampered with.

### 11.3. Limiting KMS Roles Alone Is Not Enough

KMS sees a service's workload identity, not necessarily the **end user** or business object being accessed. An `invoice-reader` service permitted to decrypt many invoices must still verify permissions **at user, tenant, and object levels** on every request.

## 12. Integrity: From Ciphertext to Metadata and Anti-Replay

### 12.1. What Does AES-GCM Protect?

AES-GCM produces an **authentication tag** bound to ciphertext and AAD under a specific key and nonce. If ciphertext, tag, or AAD is altered **inconsistently with the key**, verification fails.

Yet the following properties **are not achieved automatically**:

- Anti-replay of whole valid older ciphertexts.
- Proof that the caller holds business permissions.
- Proof that a DB `tenant_id` is legitimate if ciphertext/AAD and row metadata were tampered together consistently.
- Preventing a DBA from deleting records or withholding responses.
- Proof that DB timestamps/versions were not rolled back.

### 12.2. Cut-and-Paste and Rollback

Suppose an attacker has **write** access to the database. They can:

1. Replace ciphertext with random bytes → AEAD tag fails.
2. Copy an **entire blob of ciphertext + wrapped DEK + metadata** from object A into object B → if AAD does not bind object identity, the app may decrypt the wrong object.
3. Roll back entire row B to an older valid snapshot → AEAD still verifies because tags carry no monotonic freshness.
4. Alter `keyRef`/algorithm/format to trigger wrong code paths if the app trusts DB metadata.

You must:

- Bind tenant/object/format properly in **data AAD** and **KMS encryption context** where appropriate.
- Cross-check key ref/algorithm against server-side policy; reject arbitrary algorithms.
- Prevent rollback with **monotonic versions/revisions controlled outside the same attacker's reach**, consensus/trusted transaction logs, or compatible freshness controls when the threat model demands it.
- Audit data/key metadata modifications and apply integrity controls.
- Restrict DB privileges to reduce row alteration/deletion risks.

**Never claim AAD alone prevents all rollbacks** when an attacker can swap both the record and its AAD inputs.

### 12.3. Unique Nonces Need More Than `UNIQUE(nonce)` in the DB

With one DEK per document, identical nonces across two independent DEKs do not violate per-key uniqueness. Conversely, if one DEK is shared across multiple rows, **you must guarantee nonces never repeat under that specific DEK**, even across shards/DBs.

A table-wide `UNIQUE(nonce)` constraint can be simultaneously too strict across distinct keys and insufficient if ciphertexts are created outside the DB or after snapshot restores. Nonce management must rest on **key scope, invocation counters, random IV limits, and runtime coordination** per AEAD standards.

## 13. Keys in KMS/HSM, Data in DB: Security Limits

### 13.1. What Can KMS Do?

Depending on the provider, KMS can:

- Generate or protect **KEKs** inside a dedicated security boundary.
- Generate/unwrap **DEKs** under key policies.
- Provide auditing, key disabling, rotation, or key-material versioning.
- Restrict `Encrypt`/`Decrypt`/`GenerateDataKey`/`Sign`/`Unwrap` by identity/context.
- Decouple key lifecycles from database lifecycles.

This **does not replace** app-level object/tenant authorization, nor does it stop apps from logging plaintext DEKs.

### 13.2. HSM and Non-Exportable KEKs

With an HSM:

- Key handles can be non-exportable per policy and capability.
- Certain operations execute solely inside the HSM.
- Backup/restore/replication generally requires dedicated domain/quorum procedures.
- An app permitted `Unwrap`/`Decrypt` can still receive **plaintext DEKs** if the API returns them, even though the KEK is never exported.

**Never equate a non-exportable KEK with data plaintext never entering app memory.**

### 13.3. When Can Wrapped Keys Rightfully Sit in the DB?

Valid patterns include:

- Each row/object holds a **wrapped DEK** with the KEK managed by KMS.
- A key family stores wrapped DEKs in a separate key-envelope table referenced by data rows.
- A recipient has a **verified public encryption key**, and DEKs are wrapped/transported via appropriate RSA-OAEP or HPKE.
- Database TDE uses a keystore/KMS per DBMS design.

All of these must clearly answer **who can unwrap, which metadata must persist, which keys rotate, and which backups depend on them**.

### 13.4. When Can a DB Keystore Be Used Directly?

Some DBMSs manage TDE master keys and keystore/HSM integrations natively. This can work for the **database-at-rest key hierarchy**, provided you carefully verify:

- Which form of key material the DBMS retains.
- Whether the KEK/master key lives in the DB, OS keystore, cloud KMS, HSM, or external key manager.
- Who can unlock the keystore or rotate keys.
- What backup export/import and standby/replicas require.
- How key loss affects backups/logs/datafiles.
- Which DBAs can view plaintext via queries.

Never take one DBMS example and assume identical metadata/versioning semantics across all products.

## 14. Java 17: Example Storing Encrypted Rows and Wrapped DEKs

This example illustrates **design boundaries** in Java/JCA: the app obtains a DEK from an **abstract KMS gateway**, encrypts with AES-256-GCM, and saves **ciphertext alongside the wrapped DEK**. No vendor-specific KMS code appears because providers differ in APIs and semantics.

Interfaces `KmsGateway`, `DocumentStore`, and `AccessPolicy` represent components you must implement separately; this example **cannot be used as-is in production**. It highlights where authorization checks, error handling, and plaintext DEK copy minimization belong.

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;

import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class EncryptedDocumentService {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final int FORMAT_VERSION = 1;

    public record Principal(String subject, String authenticatedTenant) {}

    // Gateway must enforce IAM/policy and invoke real provider APIs.
    public interface KmsGateway {
        DataKey generateDataKey(
                String approvedKekRef, Map<String, String> context)
                throws Exception;

        byte[] unwrapDataKey(
                String approvedKekRef, byte[] wrappedDek,
                Map<String, String> context) throws Exception;
    }

    // Arrays in DataKey are secrets; caller owns them and must perform
    // best-effort cleanup after finishing the task.
    public record DataKey(byte[] plaintextDek, byte[] wrappedDek) {}

    public record StoredDocument(
            String tenantId,
            UUID documentId,
            int formatVersion,
            String algorithm,
            byte[] nonce,
            byte[] ciphertextAndTag,
            byte[] wrappedDek,
            String kekRef
    ) {}

    public interface DocumentStore {
        void insertAtomically(StoredDocument record) throws Exception;
        StoredDocument find(String tenant, UUID id) throws Exception;
    }

    public interface AccessPolicy {
        // Every method must rely on verified identity and real policy.
        void requireCreate(Principal principal, UUID documentId);
        void requireRead(Principal principal, UUID documentId);

        // Fetch KEK from trusted registry, NEVER from client-supplied input.
        String approvedKekForNewWrite(String tenant);

        // Permit historical key matching tenant/object during reads.
        void requireApprovedHistoricalKek(
                String tenant, UUID documentId, String kekRef);
    }

    private final KmsGateway kms;
    private final DocumentStore store;
    private final AccessPolicy policy;

    public EncryptedDocumentService(
            KmsGateway kms, DocumentStore store, AccessPolicy policy) {
        this.kms = Objects.requireNonNull(kms);
        this.store = Objects.requireNonNull(store);
        this.policy = Objects.requireNonNull(policy);
    }

    public UUID write(Principal principal, byte[] plaintext)
            throws Exception {

        Objects.requireNonNull(principal);
        Objects.requireNonNull(plaintext);
        String tenant = principal.authenticatedTenant();
        UUID id = UUID.randomUUID();

        policy.requireCreate(principal, id);
        String kekRef = policy.approvedKekForNewWrite(tenant);
        Map<String, String> kmsContext = context(tenant, id);

        DataKey dataKey = kms.generateDataKey(kekRef, kmsContext);
        byte[] dek = Objects.requireNonNull(dataKey.plaintextDek());

        try {
            if (dek.length != 32) {
                throw new GeneralSecurityException(
                    "Expected a 256-bit data key");
            }

            // Each document gets an independent DEK; encrypted once.
            byte[] nonce = new byte[NONCE_BYTES];
            RNG.nextBytes(nonce);

            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(
                Cipher.ENCRYPT_MODE,
                new SecretKeySpec(dek, "AES"),
                new GCMParameterSpec(TAG_BITS, nonce)
            );
            cipher.updateAAD(aad(tenant, id, FORMAT_VERSION));
            byte[] ciphertext = cipher.doFinal(plaintext);

            // Never persist plaintext DEK. Persist all fields in one transaction.
            StoredDocument record = new StoredDocument(
                tenant,
                id,
                FORMAT_VERSION,
                "AES-256-GCM",
                nonce,
                ciphertext,
                dataKey.wrappedDek(),
                kekRef
            );
            store.insertAtomically(record);
            return id;

        } finally {
            // Best-effort cleanup for this array only.
            // Provider/JVM/Cipher may create copies that cannot be zeroized.
            Arrays.fill(dek, (byte) 0);
        }
    }

    public byte[] read(Principal principal, UUID id) throws Exception {
        Objects.requireNonNull(principal);
        Objects.requireNonNull(id);

        String tenant = principal.authenticatedTenant();
        policy.requireRead(principal, id);

        StoredDocument record = store.find(tenant, id);
        if (record == null) {
            throw new SecurityException("Document not found");
        }

        if (!tenant.equals(record.tenantId())
                || !id.equals(record.documentId())
                || record.formatVersion() != FORMAT_VERSION
                || !"AES-256-GCM".equals(record.algorithm())
                || record.nonce() == null
                || record.nonce().length != NONCE_BYTES
                || record.ciphertextAndTag() == null
                || record.ciphertextAndTag().length < TAG_BITS / 8) {
            throw new SecurityException("Invalid encrypted record");
        }

        // Never call KMS for a key reference outside tenant policy.
        policy.requireApprovedHistoricalKek(
            tenant, id, record.kekRef());

        Map<String, String> kmsContext = context(tenant, id);
        byte[] dek = kms.unwrapDataKey(
            record.kekRef(), record.wrappedDek(), kmsContext);

        try {
            if (dek == null || dek.length != 32) {
                throw new GeneralSecurityException(
                    "Invalid unwrapped data key");
            }

            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(
                Cipher.DECRYPT_MODE,
                new SecretKeySpec(dek, "AES"),
                new GCMParameterSpec(TAG_BITS, record.nonce())
            );
            cipher.updateAAD(aad(tenant, id, FORMAT_VERSION));

            // doFinal returns valid plaintext only if the AEAD tag verifies.
            return cipher.doFinal(record.ciphertextAndTag());

        } finally {
            if (dek != null) {
                Arrays.fill(dek, (byte) 0);
            }
        }
    }

    private static Map<String, String> context(String tenant, UUID id) {
        return Map.of(
            "purpose", "encrypted-document-v1",
            "tenant", tenant,
            "document", id.toString()
        );
    }

    // Binary encoding with explicit length prefixes and format version.
    private static byte[] aad(String tenant, UUID id, int version) {
        byte[] t = tenant.getBytes(StandardCharsets.UTF_8);
        ByteBuffer b = ByteBuffer.allocate(4 + t.length + 16 + 4);
        b.putInt(t.length);
        b.put(t);
        b.putLong(id.getMostSignificantBits());
        b.putLong(id.getLeastSignificantBits());
        b.putInt(version);
        return b.array();
    }
}
```

### 14.1. What the Example Gets Right

- `write` generates the **document ID before requesting the DEK**, binding the ID into AAD and KMS context.
- `AccessPolicy` derives **tenant from verified identity**, not an unverified parameter.
- `approvedKekForNewWrite` chooses the KEK from a **trusted registry/owner policy**, never letting clients pick.
- `read` checks tenant, ID, algorithm, format, and historical key reference prior to unwrapping.
- Data ciphertext uses **AES-256-GCM**, while wrapped DEKs come from KMS per contract.
- Each document in this example receives a fresh DEK and **single encryption**, minimizing nonce-reuse complexity; proper RNG and retry semantics still apply.
- `StoredDocument` holds ciphertext and wrapped DEK, **never the plaintext DEK**.
- `dek` cleanup runs in `finally` even if encryption, DB, or KMS throws.

### 14.2. Security Limitations You Must Know

1. `record` fields hold `byte[]` **without defensive copying**; production should clone mutable arrays and enforce strict buffer ownership so code cannot mutate metadata post-validation.
2. `SecretKeySpec` and `Cipher` may retain key copies in JVM/provider memory; `Arrays.fill` is not absolute zeroization. For higher assurance, use key handles/HSMs/APIs where suitable.
3. Lacks rate limiting, timeouts, circuit breakers, retries, key caching policies, audit logging, KMS error classification, and DB pooling.
4. `AccessPolicy` has no implementation. **Missing real authorization = insecure**, even if AES-GCM is right.
5. Lacks input size bounds on `wrappedDek`/`ciphertextAndTag` across all paths; production requires resource limits against DoS.
6. `KmsGateway` must verify provider key identities, key usages, cryptographic contexts, and IAM; never trust a DB `kekRef` without validation.
7. Example has no strategy against **rollback of valid older data** or optimistic concurrency handling.
8. `UUID.randomUUID()` provides object IDs; **never use it to generate DEKs**.
9. Lacks strategies for **retention, cryptoperiod, backup/DR, and rotation**—addressed architecturally below.

### 14.3. One Key per Document or a Key Cache?

Throughput can be tuned by caching decrypted DEKs in memory briefly, though this widens **key exposure duration**, complicates permission revocation, and introduces key-reuse/nonce risks. If caching is used, enforce:

- Bounded lifetimes and invocation limits.
- Cache partitioning by key/tenant/purpose.
- Invalidation upon revocation/rotation.
- No logging and no spilling cache to disk/swap outside policy.
- Risk assessment of app-process compromise.

A **fresh DEK per object** simplifies isolation, trading off extra wrapped DEK/metadata storage and KMS calls.

## 15. Managing Key References, Versions, and Compatibility

### 15.1. Key References Are Not Secrets, Yet Determine Decryptability

When data is first written, metadata must identify:

- The appropriate KMS/HSM provider or trust domain.
- Key resource or alias/version per provider semantics.
- Wrapping mode and algorithm/profile used for the DEK.
- KMS context/AAD, if required by the API.
- Crypto format version for the data ciphertext.
- Key state and legacy decryption rights per lifecycle.

If you **lose track of which key wrapped a DEK**, ciphertext backups can become unrecoverable even with an intact DB.

### 15.2. Aliases Can Change Targets

An alias such as `invoice-kek-current` typically serves new writes, yet should never be the sole lookup for decrypting old records. After rotation, the alias points elsewhere while older records still need historical key material.

Store **stable resource identities** or provider-supported ciphertext/key-version semantics. Never fabricate versions from timestamps unless the provider actually resolves versions that way.

### 15.3. Format Versioning and Migrations

An encrypted record should separate:

- `crypto_format`: overall envelope serialization layout.
- `data_algorithm`: AES-GCM or allowlisted mode.
- `nonce`/tag: data encryption parameters.
- `wrapping_key_ref`: reference to the KEK.
- `wrapped_dek`: ciphertext of the DEK.
- `aad_schema`: how to reconstruct AAD bytes.
- `migration_revision`: version counter for CAS/optimistic locking if needed.

A format version is **not** a key material version. Two documents sharing format v1 can still use different KEK versions.

### 15.4. Never Accept Arbitrary Algorithms from Untrusted Data

Never write:

```java
// DANGEROUS if dbRow.algorithm() can be arbitrarily tampered:
Cipher c = Cipher.getInstance(dbRow.algorithm());
```

Verify `algorithm` belongs to an **approved allowlist**, tied to a verified format version and tenant/data policy. Never fall back from AES-GCM to unauthenticated AES-ECB/CBC just "to make decryption succeed."

## 16. Rotation: Changing KEKs, Rewrapping DEKs, and Re-encrypting Data

A system must cleanly distinguish **changing the wrapping key**, **changing the data key**, and **changing permission states**.

| Operation | What Changes? | Database Impact |
| --- | --- | --- |
| **Rotate KEK** | Use a new KEK for new wraps | New rows hold new `wrapping_key_ref`; old rows still need old key |
| **Rewrap DEK** | Same DEK wrapped under the new KEK | Updates `wrapped_dek` and `wrapping_key_ref` (possibly context/format) |
| **Rotate DEK + re-encrypt** | Generate fresh DEK, re-encrypt plaintext data | Updates ciphertext/tag, nonce, wrapped DEK, format/key reference |
| **Revoke KMS grant** | Restrict caller usage rights | Does not alter DB data or wipe already-exported DEKs |
| **Disable old KEK** | Block API usage per provider | Data stays in DB yet may become undecryptable |
| **Destroy key** | Eliminate key usability per policy | Can cause permanent data loss if dependencies remain |

### 16.1. Rewrap Workflow

Conceptual rewrap flow:

```mermaid
sequenceDiagram
    autonumber
    participant M as Migration Worker
    participant DB as Database
    participant K as KMS
    M->>DB: Fetch row + wrapped DEK + old KEK ref
    DB-->>M: Encrypted row metadata
    M->>M: Verify tenant/key scope + row revision
    M->>K: ReEncrypt/rewrap old -> new KEK, with contexts
    K-->>M: New wrapped DEK
    Note over M,K: Provider may support server-side rewrap or require separate APIs
    M->>DB: CAS UPDATE wrappedDEK, KEK ref, revision
    DB-->>M: Updated / conflict
    M->>M: Log metadata, retry conflict safely
```

Some providers offer **server-side rewrap** without returning plaintext DEKs to the app; others require unwrapping and re-wrapping. Pick the right API and permissions for your product. If the migration app receives plaintext DEKs, apply controls equal to the encryption path.

### 16.2. Rewrapping Cannot Cure an Exposed DEK

If an attacker already holds the plaintext DEK, wrapping **that same DEK** under a new KEK does not restore secrecy. Evaluate:

- Was only the KEK at risk, or was the DEK exposed?
- Could the attacker have stolen old wrapped DEKs/ciphertexts?
- Was the old DEK unwrapped during the suspected compromise window?
- Is a **fresh DEK and data re-encryption** needed?

Never assume rewrapping alone suffices after a KEK compromise, because the attacker **may have used that KEK to recover DEKs**.

### 16.3. Database Migrations Require Optimistic Concurrency

If the application updates a document concurrently while a worker rewraps it, risks include:

- The worker overwriting a newly encrypted ciphertext with an older version's wrapped DEK.
- Desynchronization between key ref and key envelope on the record.
- Clients reading half-old, half-new metadata.

Add a revision counter:

```sql
ALTER TABLE encrypted_document
ADD COLUMN encryption_revision BIGINT NOT NULL DEFAULT 1;

-- Compare-and-swap pattern:
UPDATE encrypted_document
SET wrapped_dek = :new_wrapped_dek,
    wrapping_key_ref = :new_key_ref,
    encryption_revision = encryption_revision + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenant_id
  AND document_id = :document_id
  AND encryption_revision = :expected_revision
RETURNING encryption_revision;
```

**0 rows returned** means the record changed or was missing. The worker must **re-read** and decide safe retry logic—never ignore conflicts. Note `:...` placeholders indicate SQL client parameters, **not direct `psql` syntax**.

### 16.4. Never Destroy Key v1 Merely Because Alias Switched to v2

Reconcile first:

1. Which versions do all active rows currently reference?
2. Do backups/snapshots/WAL/archives still hold DEKs wrapped under the old key?
3. Can DR regions access the old KEK/material for restores?
4. Are keys wrapped for other recipients?
5. Have historical data decryption and migration exceptions been tested?
6. Have data/key owners approved retirement?

If dependencies remain, the right state is **decrypt-only**, not destruction.

## 17. Backups, Replicas, and Disaster Recovery

### 17.1. Restoring a Database Does Not Guarantee Decryption Capability

A backup of `encrypted_document` may contain everything stored there:

```text
ciphertext
AES-GCM nonce / tag
wrapped DEK
wrapping_key_ref
crypto_format
tenant/object metadata
```

Yet if the **unwrapping KEK/private key** is lost, disabled, or stranded in an unreachable KMS region, the backup can be **useless** for recovering plaintext.

Rehearse restoring **both the database and key availability, key policies, identities, and algorithms**.

### 17.2. Mandatory DR Questions

- Does the KEK support replication/backup in the DR region per provider?
- Does an identically named key/alias in region B actually share the same material or unwrap compatibility?
- Do ciphertext backups record **exact wrapping-key versions/contexts**?
- Do DR workloads have IAM roles and network paths to call KMS/HSM?
- If a key was disabled/revoked in an incident, which permissions require controlled restoration?
- For non-exportable HSM keys, what is the HSM backup/restore procedure?
- Are old key copies subject to retention/legal holds?
- Have backups been tested across **multiple key generations**, not just the current key?

### 17.3. Protecting Database Backups

Even with app-level encryption, backups still expose:

- Tenant metadata, object IDs, key references, and usage patterns.
- Columns not encrypted at the application layer.
- Data from other tables, indexes, full-text search, audits, and operational history.
- Risk of **replay/rollback** if an attacker swaps a DB snapshot.
- Wrapped DEKs that become decryptable if an attacker later compromises KMS.

Therefore backups require **encryption, access controls, immutability/retention policies, integrity checks, auditing, and restore tests**. Never claim app-level encryption of one field secures an entire database backup.

### 17.4. Replicas, WAL, CDC, and Data Pipelines

A DB commonly feeds:

- Read replicas.
- Write-ahead logs / redo logs.
- Change Data Capture (CDC) streams.
- ETL/analytics pipelines.
- Search indexes, caches, materialized views.
- Error logs or diagnostic dumps.

If the app writes **ciphertext** into the DB, these downstream consumers mostly see ciphertext for that column, yet metadata and **unencrypted columns** remain exposed. If the DB relies on TDE, replication/CDC/exports may carry product-specific semantics.

**Trace the full path of plaintext** and verify where encryption/decryption occurs—never rely on a generic "database encrypted" label.

## 18. Integrity, Freshness, and Preventing Key Metadata Tampering

### 18.1. Protecting Schemas and Policy References

Key metadata dictates algorithm selection, key versioning, and unwrapping. Columns like `tenant_id`, `wrapping_key_ref`, `data_algorithm`, and `crypto_format` must be:

- Validated against allowlists/policies.
- Subject to write access control and auditing.
- Bound into AAD/wrapping context where appropriate.
- Verified via **trusted sources** for fields driving authorization.

A SQL foreign key to the registry stops orphan references yet **does not prove** the registry wasn't tampered with or matches the real provider identity.

### 18.2. Metadata Tampering and Key Substitution

If an attacker alters `wrapping_key_ref` to a key they control and wraps a matching DEK, a naive app trusting DB row values can be tricked. Therefore:

1. Never permit key refs outside **trusted tenant/key policies**.
2. Call KMS unwrap using verified context and identity.
3. Use AEAD/AAD binding tenant/object/format.
4. Require approvals and audits to register new keys in the trusted registry.
5. Never let callers pass arbitrary key IDs via APIs to escape scope.

### 18.3. Replay of Valid Ciphertexts

AEAD does not prevent all replay. If an attacker restores a row to an **older version with a valid tag**, the app reads stale content undetected.

When business logic requires **freshness/monotonicity** (e.g., balances, access grants, transaction state), enforce version/counter sources **beyond that attacker's write reach**, consistency protocols, trusted transaction logs, or compatible controls. Putting `updated_at` in AAD **does not stop replay** if the attacker reverts the entire old row consistently.

### 18.4. AAD Is Not Secret and Can Leak Sensitive Metadata

AES-GCM does not encrypt AAD. If AAD embeds medical records, national IDs, or emails, metadata leaks even when ciphertext stays unreadable. Prefer **minimal opaque identifiers** and classify their sensitivity.

## 19. Multi-Tenant Key Storage

### 19.1. Per-Tenant vs. Shared KEK Designs

| Model | Benefits | Must Control |
| --- | --- | --- |
| **Per-tenant KEK** | Separates key policies/revocation per tenant | Many KMS keys, quotas, key inventory, cost |
| **Shared KEK + per-object DEK** | Fewer KEKs, centralized management | Wide blast radius and broad KMS grants |
| **Per-tenant DEK** | Fewer wrapped DEKs | Nonce reuse, usage limits, single DEK protecting many objects |
| **Customer-managed/BYOK** | Customers control key availability | External dependency, contracts, DR, support |
| **HYOK/external key manager** | Specialized boundary and custody control | Latency, availability, trust, integration |

No default fits every workload; choose by **data classification, tenant isolation, KMS costs/limits, retention, and incident blast radius**.

### 19.2. RLS / SQL Filtering Alone Is Insufficient

A query:

```sql
SELECT *
FROM encrypted_document
WHERE tenant_id = :requested_tenant;
```

is safe only if `requested_tenant` derives from an **authenticated, authorized principal**. If an attacker chooses the tenant ID, cross-tenant exposure occurs even if ciphertext remains encrypted.

Moreover, an app holding broad `KMS Decrypt` rights can still be exploited even when queries filter by tenant. Controls must exist at **API object authorization and KMS scope**.

### 19.3. Encryption Context Alone Does Not Isolate Tenants

KMS encryption context can be required to unwrap ciphertext. Yet if a caller holds broad decryption grants and supplies arbitrary context values, context **does not replace IAM authorization**.

Bind tenant/purpose to workload identity, trusted key policies, and object authorization. Since context can appear in KMS audit logs, never embed sensitive plaintext data inside it.

### 19.4. Cross-Tenant Checks During Migration and Restore

High-privilege migration workers can accidentally:

- Read tenant A's wrapped DEK and write it into tenant B's record.
- Use a KEK from the wrong account/region.
- Move ciphertext without compatible AAD/object IDs.
- Decrypt before verifying authorization.
- Leak data across tenants via caches or concurrency bugs.

Workers need **scoped jobs, immutable migration inputs, idempotent operations, auditing, and negative tests**—not a single admin account permitted on all keys.

## 20. Performance and Cost Without Compromising Key Boundaries

### 20.1. Per-Object KMS/DEK Overhead

Calling KMS to generate a data key on every write and unwrap on every read introduces:

- Network latency.
- KMS throughput quotas/rate limits.
- Per-request costs.
- Availability exposure to KMS outages.
- High audit event volume.

**Optimization must never start by storing plaintext DEKs in the DB or hardcoding keys.**

### 20.2. Valid Optimization Approaches

- **Batching** where APIs support it without breaking key scope.
- **Bounded caching** of plaintext DEKs in trusted memory with TTL/revocation/tenant isolation; evaluate exposure carefully.
- **Key hierarchies** with per-object/per-tenant policies balancing request counts.
- Tuning **connection pools**, retry backoff, and envelope metadata.
- Separating latency-sensitive KMS workflows from async batch workflows.
- Preferring **server-side rewrap** where supported so migration never brings plaintext DEKs into app memory.
- Reducing redundant decrypts of the same object **without** uncontrolled plaintext caching.

### 20.3. Outage Handling

If KMS becomes unavailable:

1. Distinguish network errors, permission errors, key state, quotas, context mismatches, and provider outages.
2. Apply bounded retries with backoff/idempotency where appropriate.
3. Never fall back to hardcoded raw keys, timestamp seeds, or skipping tag verification.
4. **Fail closed** on operations requiring fresh keys/unwraps.
5. Execute tested DR/failover plans with proper identities and key material.
6. Audit and alert so incident teams know the affected data scope.

A KMS outage affects **availability**; balancing that risk belongs in SLO/RTO/RPO design—never paper over it with insecure fallbacks.

## 21. Combining TDE and Application Encryption: When to Use Both?

### 21.1. Layered Protection

An architecture may combine:

```mermaid
flowchart TD
    A["Application: check object/tenant authorization"] --> B["AEAD encrypt field/document with DEK"]
    B --> C["Database stores ciphertext and wrapped DEK"]
    C --> D["DBMS TDE encrypts datafiles/logs within scope"]
    D --> E["Storage/volume encryption and backup controls"]
    F["KMS/HSM holds KEK for application"] --> B
    G["DBMS keystore / TDE key manager"] --> D
    H["Audit, IAM, owner, and retention"] --> F
    H --> G
```

Combining both helps when:

- You want **physical database files/snapshots** protected by TDE.
- You want to restrict DBAs from reading **highly sensitive fields** via app-level encryption.
- Separate KMS/HSM, IAM, and governance lifecycles exist for both layers.
- Non-app-encrypted data (indexes, search, metadata) still needs storage protection.

### 21.2. Do Not Overclaim "Double Encryption"

Two encryption layers add value only when **threat boundaries and key governance are genuinely independent**. If an attacker compromises both key material and decrypt permissions together, encrypting twice adds little extra safety.

Specifically, **TDE and field encryption do not replace row-level authorization**, do not stop SQL injection, and do not keep plaintext out of logs or app memory.

### 21.3. Searchability Over Encrypted Data

Field-level encryption complicates:

- Indexing and range queries.
- Sorting/filtering on plaintext content.
- Full-text search.
- SQL aggregations.
- Plaintext-based unique constraints.

Never "solve" this with ECB or homemade deterministic encryption. Analyze leakage profiles of search/blind-index/tokenization schemes against your threat model: an index can still leak **frequency or equality** even while the main ciphertext stays protected.

## 22. Key Traceability, Ownership, and Key Inventory

Systems must govern both **where keys live** and **end-to-end key traceability**.

### 22.1. Relationships to Track

```text
Data asset / tenant
    -> Encrypted record
        -> wrapped DEK
            -> KEK resource / version
                -> KMS/HSM provider + region
                -> owner + custodian + policy
                -> IAM grants / access reviews
                -> cryptoperiod / rotation / backup
```

Before a KEK can be destroyed, find **all wrapped DEKs/ciphertexts** still referencing it—including backups, snapshots, and archive exports.

### 22.2. What a Registry Record Needs

| Field | Meaning |
| --- | --- |
| `key_ref` / provider ID | Stable key identifier |
| `key_kind` / algorithm | DEK, KEK, private key, TDE key, etc. |
| `owner_team_id` | Team accountable for lifecycle |
| `custodian_team_id` | Team operating the key platform |
| `purpose` / usage allowlist | Distinguishes wrap, encrypt, sign, decrypt |
| `tenant_scope` / data class | Blast radius and permissions |
| `key_state` / cryptoperiod | New encryption vs. legacy decryption |
| `kms_provider_ref` / region | Where key material is protected |
| `dependencies` | Related rows/objects/backups |
| `lastReviewAt` / audit ref | Governance evidence |
| `recoveryRunbookRef` | Restore capability |
| `exceptionRef` | Time-bounded policy exception if any |

### 22.3. Ownerless Keys Must Not Be Deleted Immediately

If wrapped DEKs point to an ownerless KEK, treat it as an **investigation finding**, not an excuse to delete the resource.

Steps:

1. Assign a temporary accountable owner and escalate.
2. Inspect KMS policies/audits, apps/tenants, backups, and dependencies.
3. Identify the true business owner; never guess solely from `createdBy` or the latest caller.
4. Assess cryptoperiod/rotation and active grants.
5. Approve retirement/destruction only after confirming data and retention status.

### 22.4. Reconciling Database and KMS

Query active key references in use:

```sql
SELECT
    wrapping_key_ref,
    COUNT(*) AS encrypted_document_count
FROM encrypted_document
GROUP BY wrapping_key_ref
ORDER BY encrypted_document_count DESC;
```

Reconcile results against **KMS/HSM inventory and backups**, not merely the live registry. A key absent from live DB rows may still be needed by old backups; a key sitting in KMS might no longer have dependent ciphertexts.

## 23. Incident Response When Keys Are Stored in the Wrong Place

### 23.1. Scenario: Plaintext DEK Found in the Database

An engineer discovers a 32-byte `dek_raw` column in a production table. Do not merely rename the column or Base64-encode it and call it fixed.

Actions:

1. **Stop new plaintext key writes** and restrict table/backup read access.
2. Identify affected keys, rows/tenants, and exposure start date.
3. Audit who held `SELECT`, backup, replica, export, log, and CI dump access.
4. Assess whether attackers could access both raw DEKs and ciphertexts.
5. Generate fresh DEKs via approved CSPRNG/KMS and **re-encrypt affected data** as needed.
6. Protect new DEKs under proper KEKs and policies; store wrapped DEKs with metadata.
7. Handle plaintext key copies in backups/snapshots and retention per policy.
8. Review app memory/logging/secret exposure and IAM.
9. Test new/legacy data, restores, audits, and incident notifications as required.
10. Never declare "secure again" merely because the live table dropped `dek_raw`.

### 23.2. Scenario: KEK or KMS Grants Exposed / Abused

If a KEK leaks or an attacker holds `KMS Decrypt` over many wrapped DEKs:

- Scope affected key references and potentially unwrapped DEKs.
- Inspect KMS audits, workload IAM, application data access, and DB reads.
- Revoke/restrict grants, rotate credentials, and assess affected keys/ciphertexts.
- Rotate the KEK; evaluate **whether DEKs must be replaced and data re-encrypted**.
- Never assume rewrapping DEKs fixes data where attackers obtained plaintext DEKs.
- Verify DR/backups, owner sign-off, and copies outside primary environments.

### 23.3. Scenario: Data Altered While AEAD Tag Remains Valid

If the application suddenly reads an older version **with a valid GCM tag**, rollback/replay is possible. Inspect:

- Where monotonic data revisions/states are protected.
- Whether unauthorized snapshot restores or admin writes occurred.
- Who has write access to tenant/object IDs, key references, and metadata.
- Audit/CDC/replication logs and transaction boundaries.
- Whether business operations need stronger freshness/anti-replay controls.

### 23.4. Response Flowchart

```mermaid
flowchart TD
    A["Plaintext key or anomalous decrypt detected"] --> B["Containment and evidence preservation"]
    B --> C["Query inventory: keys, tenants, objects, backups"]
    C --> D["Assess attacker access: DB, app, KMS, logs"]
    D --> E{"Key material exposed or potentially abused?"}
    E -->|"Yes"| F["Revoke credentials/grants, generate new keys"]
    E -->|"Unclear"| G["Investigate further, tighten privileges, monitor"]
    F --> H["Re-encrypt/rewrap per risk scope"]
    G --> H
    H --> I["Verify integrity, restore, data access policy"]
    I --> J["Audit, owner sign-off, and notifications as needed"]
```

**Key storage balances confidentiality and availability.** Mistakenly deleting or disabling keys during an incident can destroy data the organization is obligated to retain.

## 24. Case Study: InvoiceService Database Holding Wrapped DEKs

### 24.1. Context

A SaaS company stores e-invoices for multiple tenants:

- **InvoiceAPI** ingests and serves invoices.
- **PostgreSQL** stores metadata and ciphertexts.
- **KMS** holds KEKs for `GenerateDataKey`/`Decrypt`.
- **ArchiveWorker** reads invoices authorized by object/tenant.
- **BackupService** takes snapshots for retention.
- **SOC** monitors KMS decrypts, IAM changes, and incidents.

Previously, only **TDE** was enabled. A DBA with `SELECT` could read `invoice_payload` in plaintext. New requirements demand mitigating exposure if only a **DB dump or DBA account** is compromised.

### 24.2. Design Plan

1. Keep TDE enabled for DB files/backups within its scope.
2. Apply **app-level AES-256-GCM** to invoice payloads.
3. Generate a **dedicated DEK per invoice** via approved KMS/CSPRNG.
4. Wrap DEKs under domain/tenant **KEKs** per policy.
5. Persist **ciphertext, nonce/tag, wrapped DEK, keyRef, and crypto format** in one row.
6. Protect KEKs in KMS, granting access only to authorized services.
7. Verify **end-user/object authorization** before KMS unwrap.
8. Use trusted tenant/document identities for data AAD and KMS context.
9. Track key versions, owners, migrations, and backup dependencies.
10. Test DR/rotation and simulated app-credential compromise.

### 24.3. Adversary Assessment

| Adversary | Expected Outcome | Still Needed |
| --- | --- | --- |
| DB dump only | Sees ciphertext/wrapped DEK/metadata, **not raw DEKs** | KEK uncompromised; wrapping/AEAD sound |
| DBA querying DB | App-encrypted payload remains ciphertext | DB grants, audits, no KMS access for DBAs |
| Tenant A client | Cannot obtain Tenant B plaintext | Authn + object-level authz + KMS scoping |
| Compromised app runtime | Can abuse unwraps and read plaintext | Least privilege, monitoring, workload isolation |
| Backup operator | Holds encrypted backups without automatic decrypt | Backup ACLs, KMS/DR policies, restore tests |
| DBA with write access | Can alter/delete/rollback rows | AEAD + metadata trust, rollback controls, auditing |

### 24.4. Migration Bug Caught During Review

Initially the team wanted to run:

```text
UPDATE invoice_table
SET ciphertext = encrypt(payload, app_key)
WHERE encrypted = false;
```

where `app_key` came from another table inside PostgreSQL, and a batch job staged plaintext payloads. That **lacked trust boundaries** despite using AES-GCM.

After review, the team switched to:

- Generating DEKs and wrapped DEKs via KMS per document.
- Never storing raw DEKs in tables.
- Running migration in an IAM-scoped worker without plaintext staging tables.
- Updating each row atomically alongside envelope metadata.
- Using revision/CAS to prevent overwrites during concurrent writes.
- Reconciling backups and old key versions.
- Testing negative cases: wrong tenant, wrong AAD, invalid tag, KMS unavailable.

### 24.5. KEK Rotation Scenario

Once KEK v1 ends its origination-usage period, KEK v2 becomes the wrapping key for new data. Legacy invoices keep wrapped DEKs under v1.

The team schedules gradual **rewrapping** per policy, keeping v1 **decrypt-only** until:

- Active rows are reconciled.
- Valid backups are reviewed/migrated or retained dependencies permitted.
- Historical restores succeed.
- Zero new wraps occur under v1.
- Owners and security approve retirement.

Never delete KEK v1 merely because the alias switched to v2.

### 24.6. Expected Outcomes

- Anyone with only a database copy gains no raw DEKs/KEKs from the DB.
- Every ciphertext carries sufficient metadata for valid decryption/verification.
- Tenant/object authorization executes prior to KMS calls.
- Rotation and DR work without breaking data recoverability.
- Key owners, grants, wrapped DEK dependencies, and audits are traceable.
- Invalid keys or AEAD failures fail closed.

**Case conclusion:** storing **wrapped DEKs in a database** is sound when KEK access and plaintext handling are enforced **outside the DB boundary** and the full lifecycle is governed.

## 25. Database Key Storage Design Checklist

| Question | Passing Criterion |
| --- | --- |
| **Threat model** | Addresses DB dumps, DBAs, app compromise, KMS compromise, and rollback |
| **Encryption layers** | Distinguishes disk, TDE, and app-level encryption |
| **Key hierarchy** | DEKs encrypt data; KEKs protect DEKs per policy |
| **Root of trust** | KEKs/masters reside in managed boundaries, never raw next to ciphertext |
| **Key generation** | DEKs generated with approved CSPRNG/KMS |
| **Algorithms** | Integrity-protected AEAD/wrapping schemes from allowlist |
| **Nonces** | Unique per key, with usage limits/restart strategies |
| **DB schema** | Ciphertext/tag, nonce, wrapped DEK, key ref, explicit format |
| **No raw secrets** | Zero plaintext DEK/KEK/private keys in tables/logs/CSVs |
| **KMS access** | `GenerateDataKey`/`Decrypt`/`Unwrap` scoped by service/context |
| **Object authorization** | Checks principal + tenant + object prior to unwrapping |
| **Key reference integrity** | Never trusts arbitrary DB/client `keyRef`; policy-enforced |
| **AAD/context** | Canonicalized, secret-free, binds object appropriately |
| **Metadata versioning** | Separates algorithm/crypto format/key semantics for migration |
| **DB constraints** | Catches missing metadata without conflating with crypto validation |
| **Transaction atomicity** | Persists ciphertext/envelope together; handles partial failures |
| **Concurrency** | Revision/CAS protects concurrent rewrap/re-encryption |
| **Rotation** | Distinguishes KEK rotation, DEK rewrap, data re-encryption |
| **Historical keys** | Retains needed decrypt/verify rights until dependencies clear |
| **Backup/DR** | Restore tested across DB + KMS/key versions + IAM |
| **Replicas/CDC** | Traces plaintext/metadata paths across secondary systems |
| **Monitoring** | Tracks DB writes, KMS decrypt/grant edits, tag errors, anomalous access |
| **Incident plan** | Covers DEK/KEK leaks, nonce reuse, DB tampering, key loss |
| **Retention** | Blocks destruction while backups or legal holds remain |
| **Governance** | Owner, custodian, cryptoperiod, access reviews, audits |

## 26. Essential Negative Tests

| Test | Simulation | Expected Outcome |
| --- | --- | --- |
| Plaintext DEK leak | Scan schemas/logs/test artifacts | Zero raw keys in DB and logs |
| DB dump only | Restore DB in environment lacking KMS grants | Cannot decrypt sensitive payloads |
| Wrong tenant | Tenant A principal reads document B | Rejected prior to KMS unwrap |
| Unapproved KEK | Swap `wrapping_key_ref` to out-of-tenant key | Fails closed |
| AEAD ciphertext tampering | Flip byte in ciphertext/tag | Returns no plaintext |
| AAD mismatch | Alter trusted tenant/document ID | Tag verification fails |
| Invalid nonce length | 8 bytes instead of 12 in format v1 | Rejects invalid format |
| Algorithm downgrade | Change field to `AES/ECB/NoPadding` | Rejects unknown algorithm |
| KMS context mismatch | Supply wrong encryption context | KMS unwrap fails per provider |
| KMS outage | Block KMS endpoint | Never falls back to raw keys or weak RNG |
| Old KEK disabled | Read object still depending on that key | Runbook/alert triggered; ciphertext preserved |
| Partial migration | Crash after rewrap before DB update | Idempotent retry and CAS recover cleanly |
| Concurrent write | App updates row during migration rewrap | Never loses fresh ciphertext/envelope |
| Valid rollback | Replay valid older ciphertext row | Freshness/business controls catch if required |
| SQL injection | Controlled query injection test | DB grants/app auth constrain damage; zero raw keys exposed |
| Lost KMS grant | Revoke read service role | Blocks unauthorized unwraps; audited |
| Backup restore | Restore snapshot using old key version | Decrypts cleanly per retention |
| Cross-region | DR region has mismatched material/grants | Mismatch detected; never uses wrong key |
| Key rotation | Alias switches v1→v2 | Legacy data resolves exact version |
| KMS audit anomaly | Burst `Decrypt` from unusual workload | Alerts and incident workflows fire |

### 26.1. Do Not Treat Round-Trip Tests as Enough

A test that encrypts and decrypts successfully proves only the **happy path**. It does not prove:

- DEKs have sufficient entropy.
- Keys are not persisted in plaintext elsewhere.
- Callers are properly authorized.
- Nonces will never repeat after a million requests or a snapshot restore.
- Legacy keys stay readable after rotation/DR.
- DB admins cannot abuse KMS through the app.
- Data rollback cannot defeat freshness controls.

Test across **multiple boundaries and failure cases**, not just calling `encrypt` then `decrypt`.

## 27. Self-Check Exercises

**Question 1.** An application stores ciphertexts in table A and plaintext DEKs in table B within the same database. Does this achieve envelope encryption?

**Hint:** No. Separating tables does not separate trust boundaries; a DB dump or admin can read both. You need wrapped DEKs and a KEK protected outside the DB boundary.

**Question 2.** TDE is enabled, and a DBA has `SELECT` rights on a column holding private data. Can the DBA read plaintext?

**Hint:** Likely yes, because the DBMS decrypts when serving legitimate queries. TDE primarily protects storage files/backups per product; it does not replace authorization or app-level field encryption.

**Question 3.** Is storing a wrapped DEK next to ciphertext in a DB always insecure?

**Hint:** No. That is standard when wrapping is sound, the KEK stays outside the DB, IAM is restricted, and metadata/backups are governed.

**Question 4.** KMS `GenerateDataKey` returns a raw DEK and wrapped DEK. Can you claim plaintext DEKs never leave KMS?

**Hint:** No. The plaintext DEK resides in app memory; limit exposure, avoid logging, and perform best-effort cleanup.

**Question 5.** Why must the app verify tenant/object rights before calling KMS unwrap?

**Hint:** To avoid decrypting on behalf of unauthorized callers, shrink KMS abuse exposure, and enforce business authorization.

**Question 6.** If a wrapped DEK uses context `tenant=A`, can callers freely pass `tenant=A` even if they belong to tenant B?

**Hint:** No. Context does not authenticate identity. Tenant must come from verified principals and object ownership policy.

**Question 7.** Does a valid AES-GCM tag prove the record wasn't rolled back to last month's state?

**Hint:** No. Old blobs can retain valid tags; monotonic freshness/revisions controlled outside the attacker's reach are required if rollback protection is needed.

**Question 8.** Why does `CHECK(octet_length(nonce)=12)` not guarantee AES-GCM safety?

**Hint:** It validates length only, not per-key uniqueness or usage limits.

**Question 9.** If two documents use distinct DEKs yet happen to share a nonce value, does that automatically violate GCM rules?

**Hint:** GCM mandates nonce uniqueness **under the same key**; still verify keys are genuinely distinct and properly generated.

**Question 10.** An app reads `wrapping_key_ref` from a row and calls KMS without checking an allowlist. What is the risk?

**Hint:** Key substitution / confused deputy: an attacker edits the row or client input to force unwrapping with an out-of-scope key; enforce trusted policies and identity checks.

**Question 11.** Does rotating KEK v1→v2 require re-encrypting every ciphertext with new DEKs?

**Hint:** Not necessarily. DEKs can be rewrapped if the DEKs are uncompromised and the threat model permits. If a DEK leaked, rewrapping is insufficient.

**Question 12.** Why do backups still need old KEKs/key versions after an alias points to a new key?

**Hint:** Historical backups/ciphertexts can hold DEKs wrapped under old keys; retain unwrap capability or verified migrations.

**Question 13.** If an attacker steals only a database dump and the KEK did not leak, can you assert all company information is safe?

**Hint:** No. Other columns, metadata, indexes, tables, or backups might lack app-level encryption; review TDE, backups, access, and data classification.

**Question 14.** Does a non-exportable KEK in an HSM stop a workload with `Decrypt` from being abused?

**Hint:** No. The workload can still call HSM/KMS APIs to unwrap DEKs per its grants; enforce IAM and object authorization.

**Question 15.** A migration worker updates `wrapped_dek` without updating `wrapping_key_ref` in the same transaction. What is the risk?

**Hint:** Metadata and wrapped key fall out of sync, breaking decryption. Use atomic updates and concurrency control.

**Question 16.** Why does `UPDATE...WHERE encryption_revision=:expected` help during rewrapping?

**Hint:** Compare-and-swap prevents overwriting changes made by concurrent writes/migrations; handle the 0-rows-updated case properly.

**Question 17.** Can key v1 be deleted simply because KMS `lastUsedAt` reports no recent usage?

**Hint:** No. Backups/archived data may require v1 far later; verify dependencies, retention, and restore tests.

**Question 18.** An app encrypts every row with one master key stored in an environment variable across all replicas. Identify two risks.

**Hint:** Massive blast radius, wide key replication across runtimes/deployments, hard revocation, and exposure risk via dumps/configs. Separate DEKs/KEKs and keep root keys in KMS/HSM.

**Question 19.** What does TDE add when envelope encryption is already in place?

**Hint:** Protects physical files/logs/backups per DBMS and columns not encrypted at the app layer; TDE keys must still be managed separately.

**Question 20.** Why must DB dumps containing only ciphertext and wrapped DEKs still be access-restricted?

**Hint:** Sensitive metadata, replay/tampering risks, future KEK exposure, and unencrypted columns; wrapped DEKs also remain protected assets.

**Question 21.** A DBMS replica in region B has an alias with the same name as region A. Can backups automatically be read with that key?

**Hint:** No. Matching alias names do not prove identical key material or compatible unwrap permissions; test DR realistically.

**Question 22.** If a DBA copies row A completely over into row B, will AES-GCM automatically detect it?

**Hint:** If AAD does not bind the exact object ID, maybe not. If trusted object identity is bound and reconstructed properly, the tag fails; however, rolling back the same row remains a separate issue.

**Question 23.** A developer wants to store an AES key as Base64 in a `secret_keys` table. Does Base64 make it safer?

**Hint:** No. Base64 is reversible encoding; raw keys remain exposed to anyone reading the table.

**Question 24.** A KMS outage prevents the read path from decrypting. Should the app fall back to a hardcoded KEK?

**Hint:** No. Fail closed or follow a designed, tested DR path; fallbacks break envelope encryption's trust boundary.

**Question 25.** After finding plaintext DEKs in an old SQL backup dump, is dropping the live column enough?

**Hint:** No. Audit access to dumps/logs/replicas, assess exposed data, generate new DEKs and re-encrypt as needed, and update retention and audits.

**Question 26.** If an app needs to search plaintext values of an encrypted column, can it switch to AES-ECB for easier indexing?

**Hint:** No. ECB leaks patterns and lacks authenticated encryption. Use search/indexing designs properly analyzed for leakage under your threat model.

**Question 27.** Does a key owner need `KMS Decrypt` on all customer rows to govern a key?

**Hint:** No. Accountability differs from key-usage privileges; separate owner/custodian/workload and apply least privilege.

**Question 28.** During an incident, you observe valid AEAD tags yet business values reverted to an older version. What do you investigate first?

**Hint:** Check rollback vectors, external version/state records, audit/CDC logs, write privileges, and the integrity/freshness model. Valid AEAD tags do not rule out replay.

## 28. Key Takeaways

1. **Database key storage does not equal TDE.** Distinguish raw keys in DBs, wrapped DEKs in DBs, and DBMS/storage key hierarchies.
2. **Never keep plaintext DEKs/KEKs beside ciphertext if the same attacker can reach both.** Separate the root of trust and unwrap capability via KMS/HSM/keystores.
3. **Envelope encryption is a practical architecture:** DEKs encrypt data, KEKs protect DEKs; databases hold ciphertext + nonce/tag + wrapped DEK + key reference + format metadata.
4. **TDE protects datafiles/backups per DBMS scope, not against DBAs or queries authorized to read plaintext.** App-level encryption adds protection for sensitive fields.
5. **Non-exportable KMS KEKs do not prevent API abuse.** Enforce least privilege, workload identity, tenant/object authorization, KMS context, and auditing.
6. **AES-GCM protects ciphertext/AAD yet does not stop rollback/replay of older blobs.** Metadata and freshness carry distinct risks; authorization never comes from attacker-modifiable DB rows.
7. **Envelope consistency matters.** Persist ciphertext, wrapped DEK, key ref, and nonce atomically; use revisions/CAS for concurrent rewrapping or re-encryption.
8. **KEK rotation, DEK rewrapping, and data re-encryption are separate actions.** Rewrapping does not cure exposed DEKs; destroying old keys can break backups/retention.
9. **Backup/DR must restore both data and usable key access with exact versions, IAM, algorithms/contexts**, not just SQL dumps.
10. **Secure key storage means full-lifecycle governance:** owners, inventory, access, cryptoperiods, monitoring, incident response, retirement, and cryptographic erasure.

### References

- **NIST SP 800-57 Part 1 — Recommendation for Key Management: General:** key usage, lifecycles, cryptoperiods, backups, compromise, and destruction.
- **NIST SP 800-57 Part 2 — Best Practices for Key Management Organizations:** role governance, policies, inventory, and key management execution.
- **NIST SP 800-38D — Galois/Counter Mode (GCM):** IV/nonce requirements, authentication tags, AES-GCM limits.
- **FIPS 197 — Advanced Encryption Standard (AES):** AES-128/192/256 and the AES algorithm.
- **RFC 3394 / RFC 5649 — AES Key Wrap / Key Wrap with Padding:** profile-based key wrapping/unwrapping mechanisms.
- **NIST SP 800-130 — A Framework for Designing Cryptographic Key Management Systems:** CKMS, key storage, and design responsibilities.
- **NIST SP 800-133 — Recommendation for Cryptographic Key Generation:** principles for cryptographic key generation.
- **OWASP Cryptographic Storage Cheat Sheet:** cipher selection, key handling, encryption at rest, and DEKs/KEKs.
- **OWASP Key Management Cheat Sheet:** key generation, distribution, storage, rotation, revocation, and destruction.
- **OWASP Database Security Cheat Sheet:** DB permissions, hardening, account isolation, and auditing.
- **Java Platform SE JCA/JCE Reference Guides:** `Cipher`, `SecretKeySpec`, `SecureRandom`, and `GCMParameterSpec`.
- **Documentation of your deployed DBMS and KMS/HSM provider:** TDE scope, key hierarchies, versioning, backups, replicas, auditing, latency, and IAM semantics.

**Note:** Java code, SQL schemas, key references, abstract KMS APIs, and models in this lesson are educational, not copy-paste production libraries. Real deployments must verify against your **DBMS, KMS/HSM provider, cryptographic policy, data classification, threat model, and actual access controls**. Specialist QA reviews and product testing follow in subsequent stages.
