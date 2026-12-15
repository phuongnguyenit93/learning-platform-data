# Envelope Encryption in Databases

> **Chapter:** Envelope encryption  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. What Is Envelope Encryption in Databases?

**Envelope encryption in databases** is a design in which sensitive data is **encrypted using a data encryption key (DEK)**, and the DEK is then **protected by a key encryption key (KEK)**. The database stores **ciphertext, the wrapped DEK, and metadata needed for decryption**, while the KEK is typically managed inside KMS/HSM or an approved trust boundary. When reading a record, the application must check permissions, unwrap the DEK in the right context, and then decrypt and verify data integrity.

For example, an orders database stores payout bank account numbers. The application can generate a dedicated AES-256 DEK per record, encrypt the account number field with AES-GCM, and use KMS KEK `payments-kek/v4` to wrap the DEK. The table holds only unreadable bytes alongside a key reference. An attacker obtaining only a database copy **does not possess the KEK** to open millions of DEKs, provided the application and KMS are uncompromised, algorithms/nonces are sound, and plaintext copies do not exist elsewhere.

Significance of the two key layers:

1. **DEK:** operates at the data layer; may be scoped to a row, an object, or a group of data.
2. **KEK:** protects the DEK; carries distinct `Wrap/Unwrap` policies, cryptoperiod, rotation, and audit controls.
3. **Envelope:** the stored package holding ciphertext and wrapped DEK along with version/nonce/tag/context.
4. **Key inventory:** tracks which KEK version protects which DEKs and which owner is responsible.
5. **KMS/HSM:** enforces permissions on the KEK and can perform key wrapping without exposing the raw KEK outside the protection boundary.

**Do not equate** envelope encryption with "database encryption is turned on". A database may use **Transparent Data Encryption (TDE)** to encrypt files on disk while still returning plaintext to users holding SQL access. Application-tier envelope encryption can establish a different security boundary, but only when **application, identity, KMS/IAM, and operations** are designed consistently.

### Learning Objectives

After this lesson, you can choose an appropriate encryption boundary among TDE, database-side, and application-side options, design schemas storing ciphertext and wrapped DEKs, pick DEK granularity, apply AES-GCM with proper AAD/nonces, implement a Java 17 example, manage transactions and concurrency, understand SQL query/indexing limitations, handle backups/WAL/CDC/analytics, safely rotate KEKs or re-encrypt DEKs, and build an incident investigation runbook.

## 2. Threat Model: Who Should the Database Defend Against?

Before picking algorithms, define **which components an adversary might control**. Encryption protecting against stolen disk copies may not block someone authorized to run SQL or compromise the application service.

| Scenario | Risk | How Far Can Envelope Encryption Help? |
| --- | --- | --- |
| Attacker steals a **database dump/snapshot/backup** without the KEK | Direct reading of sensitive fields | **Can protect confidentiality** if only ciphertext/wrapped DEK are stored without raw keys |
| DBA holds `SELECT` privilege on encrypted columns | Viewing row values | Sees only ciphertext if plaintext is encrypted at the app layer and DBA lacks unwrap paths |
| DBMS is compromised and records are altered | Substituting ciphertext or metadata | AEAD/AAD detects content/context tampering, **does not prevent deletion or rollback to valid older records** |
| **Application service** is compromised | Calls KMS unwrap and reads plaintext | Hard to defend with envelope encryption alone; requires IAM, resource authorization, monitoring, and least privilege |
| KMS principal holding `Decrypt/Unwrap` is compromised | Extracts DEKs via API | Requires scoped IAM, audit, rate limits, containment, and assessing unwrapped DEKs |
| **Raw KEK** plus wrapped DEKs leak | Offline DEK unwrapping | Boundary is broken; assess new DEKs and re-encryption |
| Plaintext copies exist in **logs, caches, WAL, CDC, ETL** | Exposure outside the primary table | Not protected merely by encrypting one column; inspect the entire data pipeline |
| Attacker controls **app + DB + KMS** | Reading/forging data within privileges | Envelope encryption alone cannot stop this; needs isolation, business controls, and detection |

**Protection boundary to state explicitly in architecture:** when the application has valid permission to unwrap a DEK, plaintext exists in application memory to serve business logic. Encryption at rest **does not mean** data never exists in plaintext anywhere.

### 2.1. Three Distinct Objectives

- **Confidentiality at rest:** stealing storage copies does not directly expose sensitive fields.
- **Integrity of encrypted values:** swapping/modifying ciphertexts cannot easily succeed unnoticed; supported by AEAD tags and context binding.
- **Authorization:** who may read which fields of which records; must be enforced by the application, IAM, and KMS policies.

A design with strong ciphertexts but missing per-tenant authorization turns into a **universal decryption oracle**. A design with strong IAM that **reuses AES-GCM nonces under the same DEK** still suffers severe cryptographic failure.

## 3. How Do TDE, Database-Side Encryption, and Application-Side Encryption Differ?

| Approach | Where Plaintext Usually Appears | Primary Protected Boundary | Typical Limitations |
| --- | --- | --- | --- |
| **TDE / storage encryption** | Database engine after page/file decryption | Disk files, physical backups depending on product capabilities | Privileged DBAs or authorized SQL queries still generally see plaintext |
| **Database-side column/function encryption** | Database engine/functions or key-holding extensions | Specific columns/data stored in tables | DB processes/roles holding keys can decrypt; query plans/logs must be audited |
| **Application-side field encryption** | Authorized application before writes / after reads | DB admins/dumps cannot easily read protected fields | Arbitrary SQL queries directly on fields no longer work; app/KMS become sensitive boundaries |
| **Client-side / end-to-end field encryption** | Client or a trusted decrypting endpoint | Server database and sometimes intermediary apps | Search/validation/authorization and key distribution are complex |
| **Envelope encryption** | Depends on where DEK/KEK are implemented | Protects DEK with KEK, supporting multi-tier lifecycle | **It is a key-organization pattern**, not by itself deciding client/app/database encryption placement |

**TDE and envelope encryption can be combined.** For instance, the database keeps TDE enabled while the application encrypts bank account numbers with DEKs wrapped in KMS. TDE protects the broader storage layer; application encryption shields sensitive columns if a database snapshot or SQL access leaks. Never claim this setup prevents plaintext from appearing in logs, queries, or application memory.

### 3.1. Is Application-Layer Encryption Truly Independent from DBAs?

Only when DBAs **lack access** to the KEK or application unwrap roles and cannot deploy code or read application secrets. If one operator holds both DBA privileges and application/KMS IAM admin privileges, the real boundary is weaker than the architecture diagram implies.

### 3.2. Do Not Rely on Feature Marketing Names

DBMSs and cloud services use "column encryption", "always encrypted", "client-side encryption", or "encrypted fields" with **differing semantics**. Before choosing, verify who holds the DEK/KEK, where decryption occurs, query support, metadata/versioning, backups, and provider capabilities. This lesson uses **application-side envelope encryption** as its main example rather than claiming a specific database feature provides every control automatically.

## 4. Write Flow: From Plaintext to an Encrypted Database Row

~~~mermaid
sequenceDiagram
    participant Caller as Caller
    participant App as Data service
    participant Auth as Identity + resource policy
    participant KMS as KMS/HSM holding KEK
    participant DB as Database
    Caller->>App: Write sensitive data for tenant A
    App->>Auth: Check actor, tenant, record, and purpose
    Auth-->>App: Permit / deny
    App->>App: Generate trusted record ID and fresh DEK
    App->>App: AES-GCM Encrypt + nonce + AAD
    App->>KMS: Wrap DEK using approved KEK/version
    KMS-->>App: Wrapped DEK / provider key reference
    App->>DB: INSERT/UPDATE ciphertext, tag, nonce, wrapped DEK, metadata
    DB-->>App: Commit result / revision
    App-->>Caller: Record ID (no raw keys)
~~~

### 4.1. Checks Before Calling KMS

The application authenticates the principal and resolves the tenant from a **trusted source**, such as verified claims combined with resource policies. Never let clients specify arbitrary `kekKeyId` or `tenantId` values and pass them straight into KMS.

### 4.2. Generating the DEK

The DEK needs high entropy. For AES-256, use an appropriate **CSPRNG or KMS data-key generation API**. Never use `Math.random()`, `java.util.Random`, password hashes, or timestamps as a key generator.

### 4.3. AEAD Encryption

Use **AES-GCM** or an approved AEAD; nonces/IVs must obey algorithm rules, especially **never repeating under the same DEK**. AAD can bind ciphertext to `tenantId`, `recordId`, data type, and `formatVersion`.

### 4.4. Wrapping the DEK

KMS/HSM uses the KEK to produce a wrapped DEK; depending on the API, KMS may also generate the DEK and return a **temporary** plaintext DEK to the workload. Some wrap APIs support authenticated encryption contexts, whereas some AES-KW mechanisms omit AAD. Never assume all providers behave identically.

### 4.5. Transactional Storage

The database must persist **ciphertext and wrapped DEK as a consistent unit**, along with key version/nonce/format. Never allow a half-updated state with a new ciphertext version paired with an old wrapped DEK due to missing transactions.

## 5. Read Flow: Decrypting While Preserving Authorization Boundaries

~~~mermaid
sequenceDiagram
    participant Caller as Caller
    participant App as Data service
    participant Auth as Resource/tenant policy
    participant DB as Database
    participant KMS as KMS/HSM
    Caller->>App: GET record X for tenant A
    App->>Auth: Check permission to view X
    Auth-->>App: Permit / deny
    App->>DB: SELECT by tenant + record ID
    DB-->>App: Envelope row + KEK reference
    App->>App: Validate version, lengths, and context
    App->>KMS: Unwrap exact KEK version with permission and context
    KMS-->>App: Temporary DEK or protected operation
    App->>App: AES-GCM Decrypt and verify tag/AAD
    App-->>Caller: Return authorized fields only
~~~

**Mandatory rule:** when `AES-GCM` tag verification fails, never return partial plaintext and never continue guessing arbitrary keys. If `Unwrap` is denied, return a controlled error, write an appropriate technical audit, and **never expose key blobs, secrets, or sensitive stack traces** to the caller.

### 5.1. KMS IAM Does Not Replace Resource Authorization

KMS may know that `billing-api` is permitted to `Unwrap` using `billing-kek`, yet KMS does not necessarily know which user is reading which invoice. The application must enforce **caller → tenant → record → field/purpose** before unwrapping and before returning data.

### 5.2. Preventing Decryption Oracles

Never expose an API such as `POST /decrypt {wrappedDek, ciphertext, keyId}` to arbitrary users. Doing so turns the backend into a **decryption oracle** using the service's KMS credentials to decrypt data the caller does not own. Only decrypt **server-fetched records matching verified authorization**, with validated key bindings.

### 5.3. Catching Authentication Errors Safely

Avoid having an endpoint return overly distinguishing responses such as "wrong KEK" versus "wrong AES-GCM tag" to adversaries if those distinctions form an oracle. Log structured error codes internally; return safe messages aligned with error classification and security policy.

## 6. Choosing DEK Granularity: Per-Row, Per-Object, Per-Tenant, or Per-Table?

**DEK granularity** defines how much data shares one secret. No single partitioning fits every system.

| Granularity | Advantages | Trade-offs / Risks |
| --- | --- | --- |
| **One DEK per row** | Compromise of one DEK affects only one row; clear re-encryption target | More wrapped DEKs, higher KMS/metadata overhead and migration work |
| **One DEK per object/document** | Fits invoices, files, or logical multi-column records | Must manage distinct nonces across parts encrypted within the same object |
| **One DEK per tenant** | Fewer key objects, aligns with tenant isolation | One leaked DEK affects many rows; multi-node nonce strategy is crucial |
| **One DEK per table/collection** | Minimal metadata, simple governance | Very large blast radius, hard to scope incidents |
| **One DEK per session or batch** | Can optimize ephemeral workloads | Strict retention, mapping, and reuse rules needed |

**Example:** a system storing sensitive card data should consider per-record/per-field granularity matching PCI/threat-model scope, rather than one perpetual DEK across all tenants. Conversely, storing billions of low-sensitivity logs with one key per row may incur unnecessary cost and throughput limits; evaluate data classification and access patterns.

### 6.1. One DEK Across Multiple Columns in One Row

One DEK can encrypt multiple fields provided **each AES-GCM operation uses a distinct nonce** and fields are bound to **field name/type** in AAD. If two fields share **the same DEK and the same nonce**, AES-GCM security can break.

A simpler pattern is **encrypting a combined structured payload** under one DEK/nonce for the whole object, or using separate DEKs per field when access isolation demands it. Balance query/update needs against field-level access requirements.

### 6.2. Caching DEKs

DEK caching cuts KMS calls yet extends how long raw DEKs sit in app RAM, weakening immediate revocation and enlarging host-compromise exposure. If caching is approved, enforce **TTLs, tenant scoping, size caps, access tracking**, alignment with cryptoperiods, and incident cache-purge procedures.

**Never store raw DEKs in Redis, session stores, or distributed caches not designed as secret stores solely for speed.**

## 7. Designing Database Schema for Envelopes

Using PostgreSQL as **reference SQL syntax**, we can define a table storing one ciphertext payload per `(tenant_id, record_id)`. Other DBMS engines require adjusting types and syntax; this schema is illustrative rather than a mandatory envelope standard.

~~~sql
CREATE TABLE confidential_record (
    tenant_id          VARCHAR(80)  NOT NULL,
    record_id          UUID         NOT NULL,
    format_version     SMALLINT     NOT NULL,
    aead_algorithm     VARCHAR(40)  NOT NULL,
    ciphertext_and_tag BYTEA        NOT NULL,
    nonce              BYTEA        NOT NULL,
    wrapped_dek        BYTEA        NOT NULL,
    wrapping_algorithm VARCHAR(80)  NOT NULL,
    kek_key_ref        VARCHAR(255) NOT NULL,
    kek_version        VARCHAR(80)  NOT NULL,
    context_version    SMALLINT     NOT NULL,
    row_revision       BIGINT       NOT NULL DEFAULT 0,
    created_at         TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ  NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, record_id),
    CHECK (format_version >= 1),
    CHECK (context_version >= 1),
    CHECK (octet_length(nonce) = 12),
    CHECK (octet_length(ciphertext_and_tag) >= 16),
    CHECK (octet_length(wrapped_dek) > 0),
    CHECK (row_revision >= 0)
);

CREATE INDEX idx_confidential_record_tenant_created
    ON confidential_record (tenant_id, created_at);
~~~

**`ciphertext_and_tag`** here is AES-GCM output containing ciphertext plus authentication tag; hence **no separate `tag` column** exists. Another layout may split `tag` as long as offset/length are explicit. Checking `nonce=12 bytes` enforces **the chosen AES-GCM 96-bit nonce profile**, not a universal rule for all AEADs.

### 7.1. Why Store Versions?

- **`format_version`:** encoding layout of the payload and encrypted fields.
- **`context_version`:** rules constructing AAD and encoding tenant/record/field.
- **`aead_algorithm`:** e.g., `AES-256-GCM` profile.
- **`wrapping_algorithm`:** AES-KW/KWP, KMS blob, or provider-specific mechanism.
- **`kek_key_ref` + `kek_version`:** KEK material identifier or key reference so historical data remains decryptable.
- **`row_revision`:** optimistic concurrency control; **not automatically included in AAD** if revisions bump solely for rewrap.

These fields are **not all sensitive plaintext**, yet can expose key hierarchy, tenancy, or access patterns. **Restrict metadata read permissions** and apply proper retention/auditing.

### 7.2. Why Not Store Only `keyAlias=current`?

An alias may switch from KEK `v4` to `v5`. Records wrapped under `v4` do not magically transition to `v5`. Storing only `current` without a self-routing provider blob and versioning rules can leave **historical data impossible to unwrap**.

### 7.3. Input Bounds Remain Necessary

The DB schema contains only basic `CHECK` constraints. The application must still cap **ciphertext size, wrapped DEK size, headers, format versions, and compression**; avoid unbounded allocations when reading malformed or adversarial blobs.

## 8. AAD: Binding Ciphertext to Tenant, Record, and Field

**AAD (Additional Authenticated Data)** is authenticated in AEAD **without being encrypted**. In databases, AAD binds ciphertext to **record context**, rather than proving merely that some DEK produced it.

Example AAD for a payout account field:

~~~text
formatVersion = 2
purpose = "PAYMENT_ACCOUNT"
tenantId = "tenant-42"
recordId = "7c13...uuid..."
fieldName = "bank_account"
~~~

When decrypting, the application must reconstruct **the exact same AAD bytes** from **verified** tenant/record/purpose values, never blindly from metadata an attacker can alter. If an attacker alters `tenantId` or swaps ciphertext onto another row, AES-GCM verification fails because AAD mismatches.

### 8.1. Why Is Ad-Hoc String Concatenation Unsafe?

Writing `tenantId + recordId` lets distinct tuples collide, such as `("ab","c")` and `("a","bc")`. Use **length-prefixing or canonical serialization** under a declared **format/context version**.

Binary layout example:

~~~text
[domainSeparator][length(tenantId)][tenantId UTF-8]
[length(recordId)][recordId UTF-8]
[length(purpose)][purpose UTF-8]
[formatVersion]
~~~

### 8.2. Do Not Confuse AAD with Authorization

An attacker can submit a `tenantId` matching their target ciphertext even while **unauthorized to read it**. AAD does not know whether the caller holds access rights. Enforce **resource ownership and IAM** separately before unwrapping.

### 8.3. What If Tenant or Record ID Changes?

If `recordId` sits in AAD and the application **alters the primary key or transfers a row to another tenant**, decrypting with the new AAD fails. That is a good anti-swapping property, meaning updates require **authorized migration: decrypt under the old context and re-encrypt under the new context**.

**Rewrapping a DEK cannot alter ciphertext AAD.** Changing AEAD-authenticated context usually requires **creating a new ciphertext/tag**, even if the DEK stays unchanged. To simplify nonce rules and minimize reuse risk, generating a **new DEK** during migration is preferred.

### 8.4. KEK Context Differs from Data AAD

Some KMS services support **encryption context** on wrap/unwrap APIs; it acts as AAD for the KEK layer under provider semantics. AES-GCM encrypting data has **its own AAD**. Never assume KMS encryption context protects fields/rows if the data layer omits AAD or the app fails to enforce resource authorization.

## 9. Nonces, Key Reuse, and Record Updates

In AES-GCM, **every `(DEK, nonce)` pair must be unique** per encryption. With random 96-bit nonces, collision probability grows with invocations under the same DEK; apply usage/cryptoperiod limits or a nonce strategy offering proper uniqueness guarantees.

### 9.1. One DEK per Record

When each row gets a **new DEK**, assigning a random nonce for the initial insert is straightforward. However, if a row undergoes multiple **UPDATE** operations while reusing the same DEK, each UPDATE needs a **fresh nonce never previously used with that DEK**. Even a DB transaction rollback **does not make a used nonce safe to reuse** if the produced ciphertext/tag could have been observed or emitted externally.

### 9.2. Concurrent Writes Across Nodes

If multiple app instances share one DEK for a tenant, **nodes must coordinate their nonce strategy**. Never use a local counter that resets across restarts/snapshots or collides across nodes. Alternatives include generating a fresh DEK per row/update or partitioned/managed counter namespaces.

### 9.3. Rewrap Needs No Data Re-encryption

When swapping only the KEK wrapping a DEK, ciphertext, nonce, and data AAD **stay unchanged**. Because the DEK is not invoked to encrypt data again, rewrap **generates no new nonce at the data layer**. If changing DEK or AAD, re-encrypt using valid nonces for the new DEK.

### 9.4. Never Downgrade on Nonce Errors

Never fall back to unauthenticated AES-ECB/CBC just to "avoid nonce management". For extreme throughput needs, adopt **standard AEAD/nonce constructions with documented usage bounds** rather than inventing custom cipher modes.

## 10. Database Transactions and Envelope Consistency

An envelope is **one logical unit**, even across multiple columns. On INSERT/UPDATE, maintain consistency across:

- `ciphertext_and_tag` and `nonce`.
- `wrapped_dek` and `kek_key_ref/version`.
- `format_version` and `context_version`.
- `tenant_id`, `record_id` bound in AAD.
- Key states permitted under key policy.

### 10.1. KMS Calls Sit Outside the Database Transaction

KMS/HSM is typically an **external** service that does not join the database's ACID transaction. Consequently:

1. App may **generate/unwrap/wrap a DEK** and then the DB transaction fails.
2. App may **commit to DB** before HTTP times out and caller retries.
3. A rewrap job may time out right after the DB update succeeded.
4. DB commits a blob pointing to a new KEK before **KMS state/policy** propagates everywhere.

Solve this with **idempotency, clear transaction boundaries, operation IDs, reconciliation, and conditional retries**. Never let retries produce duplicate divergent rows or overwrite unexpected key versions.

### 10.2. Optimistic Concurrency

With `row_revision` on records, use compare-and-swap:

~~~sql
UPDATE confidential_record
SET wrapped_dek = ?,
    kek_key_ref = ?,
    kek_version = ?,
    row_revision = row_revision + 1,
    updated_at = now()
WHERE tenant_id = ?
  AND record_id = ?
  AND row_revision = ?
  AND kek_version = ?;
~~~

**Only an update count = 1** proves the database transitioned the expected revision/version; 0 means the row changed, vanished, or no longer satisfied preconditions. The job must re-read and decide whether to proceed/abort/retry **without blind overwrites**.

### 10.3. Preventing Lost Updates Between Users and Rotation Workers

Suppose a user edits plaintext while a job migrates wrapped DEK from KEK `v2` to `v3`. If the job took a stale snapshot and `UPDATE`s the entire row, it could **overwrite the user's newer ciphertext**. Rewrap workers should **update only wrapped DEK / KEK reference columns** under a revision guard, leaving unowned data columns untouched while handling conflicts cleanly.

## 11. Java 17: Single-Row Encrypt, Decrypt, and Rewrap Pattern

The example below runs on **JDK 17 with a provider supporting `AESWrap` and `AES/GCM/NoPadding`**, needing no cloud connectivity. It demonstrates:

1. A new AES-256 DEK per record.
2. DEK encrypting plaintext via AES-GCM, 12-byte nonce, 128-bit tag.
3. DEK wrapped by a KEK in **`DemoKekStore`**, simulating KMS.
4. AAD encoded as length-prefixed binary over tenant/record/format.
5. Reading ciphertext requiring **trusted tenant/record context** and tag validation.
6. `rewrap` changing KEK version **without altering ciphertext or DEK**.

**WARNING:** `DemoKekStore` keeps raw KEKs inside JVM memory for learning purposes only. In production, replace it with a **KMS/HSM SDK**, enforcing IAM, key state, encryption context, and auditing; never treat this demo as root-key protection.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Map;
import java.util.Objects;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class DatabaseEnvelopeDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final int FORMAT_VERSION = 1;

    record EnvelopeRow(
            String tenantId, String recordId, int formatVersion,
            String kekVersion, byte[] nonce, byte[] wrappedDek,
            byte[] ciphertextAndTag) {
        EnvelopeRow {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(recordId);
            Objects.requireNonNull(kekVersion);
            nonce = Objects.requireNonNull(nonce).clone();
            wrappedDek = Objects.requireNonNull(wrappedDek).clone();
            ciphertextAndTag =
                    Objects.requireNonNull(ciphertextAndTag).clone();
        }
        @Override public byte[] nonce() { return nonce.clone(); }
        @Override public byte[] wrappedDek() { return wrappedDek.clone(); }
        @Override public byte[] ciphertextAndTag() {
            return ciphertextAndTag.clone();
        }
    }

    static SecretKey newAes256() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    // DEMO ONLY: replace with real KMS/HSM adapter in production.
    static final class DemoKekStore {
        private final Map<String, SecretKey> keys;
        DemoKekStore(Map<String, SecretKey> keys) {
            this.keys = Map.copyOf(keys);
        }
        byte[] wrap(String version, SecretKey dek) throws Exception {
            SecretKey kek = required(version);
            Cipher cipher = Cipher.getInstance("AESWrap");
            cipher.init(Cipher.WRAP_MODE, kek);
            return cipher.wrap(dek);
        }
        SecretKey unwrap(String version, byte[] blob) throws Exception {
            SecretKey kek = required(version);
            Cipher cipher = Cipher.getInstance("AESWrap");
            cipher.init(Cipher.UNWRAP_MODE, kek);
            return (SecretKey) cipher.unwrap(
                    blob, "AES", Cipher.SECRET_KEY);
        }
        private SecretKey required(String version) {
            SecretKey key = keys.get(version);
            if (key == null) {
                throw new SecurityException("KEK version unavailable");
            }
            return key;
        }
    }

    static void writeField(DataOutputStream out, String field)
            throws Exception {
        byte[] utf8 = field.getBytes(StandardCharsets.UTF_8);
        out.writeInt(utf8.length);
        out.write(utf8);
    }

    static byte[] aad(String tenantId, String recordId, int format)
            throws Exception {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(buffer);
        writeField(out, "DB-ENVELOPE-AEAD");
        writeField(out, tenantId);
        writeField(out, recordId);
        out.writeInt(format);
        out.flush();
        return buffer.toByteArray();
    }

    static EnvelopeRow seal(
            DemoKekStore kms, String tenant, String record,
            String kekVersion, byte[] plaintext) throws Exception {
        Objects.requireNonNull(kms);
        Objects.requireNonNull(plaintext);
        if (tenant == null || tenant.isBlank()
                || record == null || record.isBlank()
                || kekVersion == null || kekVersion.isBlank()) {
            throw new IllegalArgumentException("Invalid identity/context");
        }
        SecretKey dek = newAes256();
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad(tenant, record, FORMAT_VERSION));
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        byte[] wrappedDek = kms.wrap(kekVersion, dek);
        return new EnvelopeRow(tenant, record, FORMAT_VERSION,
                kekVersion, nonce, wrappedDek, ciphertextAndTag);
    }

    static byte[] open(
            DemoKekStore kms, EnvelopeRow row,
            String authorizedTenant, String trustedRecordId)
            throws Exception {
        Objects.requireNonNull(kms);
        Objects.requireNonNull(row);
        // REAL app must verify record access permissions BEFORE this.
        if (!row.tenantId().equals(authorizedTenant)
                || !row.recordId().equals(trustedRecordId)
                || row.formatVersion() != FORMAT_VERSION
                || row.nonce().length != NONCE_BYTES
                || row.wrappedDek().length == 0
                || row.wrappedDek().length > 1024
                || row.ciphertextAndTag().length < 16) {
            throw new SecurityException("Envelope context invalid");
        }
        SecretKey dek = kms.unwrap(row.kekVersion(), row.wrappedDek());
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, row.nonce()));
        cipher.updateAAD(aad(
                authorizedTenant, trustedRecordId, FORMAT_VERSION));
        return cipher.doFinal(row.ciphertextAndTag());
    }

    static EnvelopeRow rewrap(
            DemoKekStore kms, EnvelopeRow row, String newKekVersion)
            throws Exception {
        SecretKey dek = kms.unwrap(
                row.kekVersion(), row.wrappedDek());
        byte[] newWrapped = kms.wrap(newKekVersion, dek);
        // Keep AES-GCM data, AAD, and nonce intact since NO re-encryption occurs.
        return new EnvelopeRow(
                row.tenantId(), row.recordId(), row.formatVersion(),
                newKekVersion, row.nonce(), newWrapped,
                row.ciphertextAndTag());
    }

    public static void main(String[] args) throws Exception {
        DemoKekStore kms = new DemoKekStore(Map.of(
                "kek-v1", newAes256(), "kek-v2", newAes256()));
        byte[] plaintext = "Example private field"
                .getBytes(StandardCharsets.UTF_8);
        EnvelopeRow original = seal(kms, "tenant-42",
                "record-91", "kek-v1", plaintext);

        byte[] recovered = open(
                kms, original, "tenant-42", "record-91");
        if (!Arrays.equals(plaintext, recovered)) {
            throw new AssertionError("Decrypt mismatch");
        }

        // Rotate KEK; ciphertext stays identical.
        EnvelopeRow rotated = rewrap(kms, original, "kek-v2");
        if (!Arrays.equals(
                original.ciphertextAndTag(),
                rotated.ciphertextAndTag())) {
            throw new AssertionError("Rewrap changed data ciphertext");
        }
        if (!Arrays.equals(plaintext,
                open(kms, rotated, "tenant-42", "record-91"))) {
            throw new AssertionError("Rewrapped envelope failed");
        }

        // Copying same ciphertext onto another record is blocked by AAD.
        EnvelopeRow tampered = new EnvelopeRow(
                "tenant-42", "record-92", rotated.formatVersion(),
                rotated.kekVersion(), rotated.nonce(),
                rotated.wrappedDek(), rotated.ciphertextAndTag());
        boolean rejected = false;
        try {
            open(kms, tampered, "tenant-42", "record-92");
        } catch (AEADBadTagException expected) {
            rejected = true;
        }
        if (!rejected) {
            throw new AssertionError("Context swap was accepted");
        }

        // Never print plaintext, DEK, KEK, or credentials.
        System.out.println("Database envelope demo: PASS");
    }
}
~~~

### 11.1. Why Does the Demo Generate a New DEK per Row?

Every `seal` call creates its own DEK and encrypts a single payload, simplifying nonce tracking in the example. When updating an existing record, use a **new DEK/nonce or non-overlapping nonce strategy**; never reuse the same `(key, nonce)` pair.

### 11.2. Why Doesn't `rewrap` Modify Ciphertext?

It replaces only **the DEK's wrapping layer**, keeping the DEK and encrypted data intact. That suits **routine KEK rotation** when the DEK remains trusted. If **the DEK was compromised**, evaluate rotating the DEK and **re-encrypting**, not merely rewrapping.

### 11.3. Limitations to Keep in Mind

- `DemoKekStore` is not a real KMS, HSM, IAM, or key custody system; raw KEKs live inside JVM memory.
- Checking `authorizedTenant` in the demo is illustrative: production needs a **trusted authentication/authorization service**, never taking `authorizedTenant` from an unauthenticated caller.
- `EnvelopeRow` clones byte arrays to avoid accidental mutation, yet **does not guarantee zeroizing every secret copy** in memory.
- `KeyGenerator` and `Cipher` require approved providers/algorithms; never fall back to ECB if `AESWrap` is unavailable.
- This snippet has no SQL, transactions, backups, or provider-native encryption contexts.
- Lacks full payload-size bounds for ingestion; production requires **input validation, resource quotas, error handling, and auditing**.
- The demo AAD uses string `record-91`; with UUID columns in databases, apply **canonical UUID encoding** consistently.

## 12. Java JDBC: Storing Envelopes Transactionally

At the persistence layer, store only **encrypted bytes** plus metadata. The SQL/JDBC sketch below illustrates **integration scaffolding** assuming `EnvelopeRow` above and the PostgreSQL schema in Section 7; real code needs real UUIDs, connection pools, authentication APIs, and application-controlled mappers.

~~~java
// Sketch: executes inside a transaction/application service;
// row.recordId() must be a valid server-generated UUID created before seal().
static void insertEnvelope(
        java.sql.Connection conn, DatabaseEnvelopeDemo.EnvelopeRow row)
        throws java.sql.SQLException {
    String sql = """
        INSERT INTO confidential_record
        (tenant_id, record_id, format_version, aead_algorithm,
         ciphertext_and_tag, nonce, wrapped_dek, wrapping_algorithm,
         kek_key_ref, kek_version, context_version)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """;
    try (java.sql.PreparedStatement ps = conn.prepareStatement(sql)) {
        ps.setString(1, row.tenantId());
        ps.setObject(2, java.util.UUID.fromString(row.recordId()));
        ps.setInt(3, row.formatVersion());
        ps.setString(4, "AES-256-GCM");
        ps.setBytes(5, row.ciphertextAndTag());
        ps.setBytes(6, row.nonce());
        ps.setBytes(7, row.wrappedDek());
        ps.setString(8, "AES-KW");
        ps.setString(9, "approved-kek-ref"); // demo placeholder
        ps.setString(10, row.kekVersion());
        ps.setInt(11, 1);
        if (ps.executeUpdate() != 1) {
            throw new java.sql.SQLException("Insert did not affect one row");
        }
    }
}

// Caller controls begin/commit/rollback (or framework transaction).
// Never concatenate tenantId/recordId inputs into SQL to prevent SQL injection.
~~~

### 12.1. Atomicity and Ordering of Operations

- Generate record ID and DEK **before INSERT**; do not expect the database to assign an ID after insertion and somehow match AAD encrypted beforehand.
- Commit **in one transaction** ciphertext, nonce, wrapped DEK, KEK version, and context version columns.
- Record audit/correlation IDs to detect retries, while **never putting raw DEKs or plaintext into SQL logs**.
- If DB commit fails after KMS wrap, the freshly generated DEK goes unused; depending on architecture, discarding the transient DEK can be safe, provided no orphaned blobs or uncontrolled side effects remain.
- If an HTTP response times out after DB commit, apply an **idempotency key** so retries do not create duplicate records or divergent versions for the same command.

### 12.2. Do Not Hold Database Transactions Open Waiting on KMS

KMS calls incur network latency. Holding a DB transaction open across long KMS waits amplifies lock contention and connection pool pressure. You can prepare the envelope prior to starting the DB transaction, then INSERT quickly with optimistic concurrency/idempotency; ensure **authorization, context, and record state did not shift** during preparation. Choose the path fitting consistency needs.

## 13. Queries, Indexes, JOINs, and Searching Over Encrypted Data

**Proper encryption eliminates plaintext queryability.** For instance, AES-GCM with random nonces emits different ciphertexts for the same input, so searching by encrypted email via fresh-ciphertext equality fails:

~~~sql
-- DOES NOT work like plaintext lookup if each encryption
-- uses a different DEK/random nonce:
SELECT * FROM confidential_record
WHERE ciphertext_and_tag = ?;
~~~

### 13.1. Operations That Still Work

The database can still:

- Filter on **unencrypted metadata** classified as safe, e.g., `tenant_id`, `record_id`, or non-sensitive business statuses.
- Index `tenant_id`, `created_at`, and approved categories.
- `JOIN` on **stable surrogate keys** leaking no secrets, rather than joining on sensitive field ciphertexts.
- Fetch matching ciphertexts and decrypt **inside trusted application code** under appropriate limits and authorization.

**Yet metadata can still be sensitive:** tenant, access timestamps, transaction counts, or account types can leak behavioral details. Never turn database telemetry/analytics into a side channel.

### 13.2. Blind Indexes / Search Tokens

When exact lookup on a sensitive field is required, some systems maintain a **blind index** computed via HMAC of normalized values:

\[
\mathrm{token}=\operatorname{HMAC}_{K_{\mathrm{index}}}
(\mathrm{domain}\parallel \mathrm{tenant}\parallel \mathrm{normalizedValue})
\]

**`K_index` is a dedicated key**, never a reused DEK or KEK. The token column can serve equality lookups if permitted by policy.

~~~sql
-- Token column is strictly for equality lookup and contains no plaintext.
ALTER TABLE confidential_record
    ADD COLUMN lookup_token BYTEA;

CREATE INDEX idx_confidential_lookup
    ON confidential_record (tenant_id, lookup_token);
~~~

**Warning:** blind indexes **leak equality and frequency**; over low-entropy or predictable domains, leaking `K_index` or token-generation rights enables dictionary attacks. Nor do blind indexes support `LIKE`, sorting, range queries, or arithmetic over ciphertexts generally. Evaluate **normalization, domain separation, key rotation, token truncation/collisions, and side channels**.

### 13.3. Deterministic Encryption, Tokenization, and Searchable Encryption

Deterministic encryption produces identical ciphertext for identical plaintext, which likewise leaks equality/frequency. Never switch AES-GCM to a static nonce just for determinism; **reusing nonces under the same key** is a severe flaw. If specialized secure search is needed, evaluate **tokenization/vaults, blind indexes, standardized deterministic AEAD, or vetted searchable encryption**, with explicit leakage models and query constraints.

### 13.4. Unique Constraints and Validation

If a plaintext email column previously had a `UNIQUE` constraint, after randomized encryption a constraint on ciphertext **no longer guarantees email uniqueness**. Use HMAC index tokens or business-layer validation with strict concurrency/transactions, accounting for equality leakage and race conditions.

**Never decrypt millions of rows per request just to search by email** without strict throughput/quota design; doing so creates an enormous unwrap bottleneck and a DoS vector.

## 14. AAD, Schema Evolution, and Primary Key Changes

Once encrypted rows bind `tenantId`, `recordId`, and `fieldName` into AAD, **schema migration** is no longer just `ALTER TABLE`; it directly impacts decryption compatibility.

### 14.1. Changing `record_id`

If an app changes a row's UUID without re-encrypting ciphertext or retaining the original authenticated identifier in an approved schema, AAD changes and AES-GCM rejects decryption. Changing identifiers requires:

1. Authorization for record/tenant.
2. Reading the old envelope and opening under **the old context**.
3. Creating new ciphertext with **the new AAD context** and a valid nonce; simplest is a new DEK.
4. Writing new ciphertext and key metadata **transactionally**.
5. Verifying readability, auditing, and expiring old copies per retention.

**Do not strip `recordId` from AAD merely because migrations get harder** if preventing row-swapping is a genuine security requirement.

### 14.2. Moving Records Between Tenants

Tenant transfer shifts an authorization boundary. Never just update `tenant_id` in SQL and keep the same blob, as doing so can:

- Break AAD matching and cause decrypt failures.
- Leave wrapped DEKs protected under the source tenant's KEK.
- Leak data due to mismatched permissions in the target tenant.

A controlled process **authenticates both source release and target acceptance**, decrypts inside an authorized boundary, re-encrypts under target tenant DEK/KEK and AAD, checks backups/dependencies, and closes source tenant access.

### 14.3. Changing Format or Algorithms

When upgrading `formatVersion=1` to `formatVersion=2`, legacy rows must still be read by a **controlled legacy decoder** until migration finishes. Whitelist supported versions; never let client-supplied algorithm names invoke deprecated ciphers or unapproved providers.

**AAD/format metadata must stay bound to the actual encrypted bytes.** Never mutate `format_version` in SQL post-encryption expecting decryption to keep working.

### 14.4. Record Anti-Rollback Protection

AEAD tags detect ciphertext alteration, yet if an attacker replaces a current row with **an older valid row having identical AAD**, the old tag still verifies. Defending against **historical data rollback/replay** requires controls such as **monotonic versions kept outside the attacker's write domain, integrity-protected append-only audits, transactions backed by trusted counters, or anti-replay protocols**.

**A `row_revision` stored inside the same compromised database does not provide independent anti-rollback.** It supports optimistic concurrency, whereas an attacker able to rewrite entire rows can reset the revision too.

## 15. KMS/HSM, Trust Boundaries, and KEK Permissions

A database envelope architecture keeps **raw KEKs out of the database**, storing only wrapped DEKs and key references. A managed KMS/HSM can keep KEKs **non-extractable** per key type and supported APIs.

| Component | Appropriate Data/Permissions | Should Not Hold or Manage Unconditionally |
| --- | --- | --- |
| **Database** | Ciphertext, nonce/tag, wrapped DEK, KEK reference, version/metadata | Raw KEK, raw DEK, or sensitive plaintext fields |
| **Application service** | **Transient** plaintext DEK when needed, resource authorization, AAD logic | Long-lived raw KEK, cross-tenant credentials, plaintext logs |
| **KMS/HSM** | KEK, Wrap/Unwrap APIs, key states, policies/audits | Full business rules governing every row's read permissions |
| **Identity/authorization service** | Principals, tenant/resource permissions, approvals | Unnecessary cryptographic key material |
| **Key inventory** | Logical KEK, version, owner, cryptoperiod, provenance, dependencies | Raw secrets or token passwords |
| **Auditor** | Read access to logs/metadata, compliance checks | Default `Decrypt/Unwrap/ExportKey` permissions |

### 15.1. KMS IAM Limits

If KMS knows only that `payments-api` holds `Unwrap`, it cannot decide whether user A may read user B's record. **Authorize the data access first**, then ask KMS for a cryptographic operation within the service's granted scope.

If the provider supports **encryption context**, bind contexts like tenant/purpose to wrapped blobs; the app must still ensure context comes from a trusted source and is applied consistently.

### 15.2. Non-Extractable Does Not Mean Unabusable

A non-exportable KEK can still be abused via `Unwrap` API calls if an attacker steals workload credentials. Enforce **least privilege, role separation, rate limits/monitoring, network controls, and fast revocation runbooks**.

### 15.3. Key Generation and Provenance

For broad-scope KEKs, key owners may require:

- Key generation **inside an approved KMS/HSM boundary** via vetted entropy/DRBGs.
- Non-extractability enforced by the provider.
- Registration of key ID/version, `createdAt`, `activationAt`, policy revision, and owner.
- Separation between `Wrap/Unwrap` and `DeleteKey`, policy edits, or export/import.
- Quorum approvals for sensitive root/KEK operations per risk tier.

A KEK **generated in the JVM and imported into an HSM** lacks the same provenance as one generated inside the HSM, because copies outside the HSM may persist.

## 16. KEK Rotation in Databases: Rewrapping DEKs Without Touching Ciphertext

**Routine KEK rotation** shifts to new KEK material while **DEKs and encrypted data remain trusted**. Envelope encryption lets you replace the wrapping layer without reading, decrypting, or re-encrypting all plaintext.

~~~mermaid
flowchart TD
    A[KEK v4 nearing end of new-use period] --> B[Approve KEK v5 + prepare KMS]
    B --> C[Activate v5, switch primary to WRAP_NEW]
    C --> D[Read wrapped DEKs + versions in batches]
    D --> E[Provider unwrap v4 / rewrap v5]
    E --> F[CAS update wrapped DEK + kekVersion + revision]
    F --> G{DB update count = 1?}
    G -->|No| H[Conflict: re-read, reconcile, or conditional retry]
    G -->|Yes| I[Verify decrypt and write audit]
    H --> D
    I --> J[Scan backups / snapshots / outbox / legacy rows]
    J --> K{Any KEK v4 dependencies left?}
    K -->|Yes| D
    K -->|No| L[Retire/destroy v4 per retention]
~~~

### 16.1. Operational Procedure

1. **Inventory:** enumerate DEKs/rows/backups wrapped under the old KEK version, not just the main table.
2. **Successor:** create the new KEK, register version/owner, verify IAM, quotas, backups, and activation.
3. **Cutover:** switch new DEK wrapping to the new KEK while allowing unwrapping of the old version during transition.
4. **Batch rewrap:** call the appropriate KMS/HSM API; prefer server-side re-encrypt/rewrap without exporting raw DEKs when supported by policy.
5. **CAS update:** update `wrapped_dek`, `kek_key_ref`, `kek_version` in one DB transaction checking `row_revision`.
6. **Canary and verification:** test decrypting selected/representative records and check integrity.
7. **Backup/retention:** confirm whether snapshots, archives, and downstream stores still need the old KEK.
8. **Retire/destroy:** never destroy old KEKs until dependencies clear or deliberate crypto-erasure is approved.

### 16.2. Do Not Copy `wrapped_dek` to a New KEK by Renaming Labels

Setting `kek_version = 'v5'` in SQL without **performing an actual rewrap** breaks unwrap or causes key confusion. A `current` alias is not key material; explicit key versions drive exact routing.

### 16.3. When Should You Not Merely Rewrap?

If DEKs are weak, exposed, or an adversary may have grabbed **the old KEK alongside old wrapped DEKs**, rewrapping live rows **does not erase copies already collected**. Evaluate **new DEKs and re-encryption**, along with historical ciphertext/backup exposure.

## 17. Non-Disruptive DEK Rotation and Re-encryption

**DEK rotation** replaces data-encrypting key material, generating fresh ciphertexts and tags. Unlike KEK rewrap, it can require reading and processing large plaintext volumes inside an authorized environment.

### 17.1. When Should DEKs Be Replaced?

- Suspected DEK or generator compromise / weak entropy.
- A DEK exceeded its cryptoperiod, nonce/usage limit, or permitted data volume.
- Algorithm/format/AAD upgrade or tenant/resource boundary shift.
- Organization wishes to shrink blast radius on a long-lived DEK.
- New security/compliance mandates requiring re-encryption.

### 17.2. A Safe Procedure

~~~text
1. Verify migration authorization and record operationId.
2. Read old envelope by tenant + record ID + row_revision.
3. Unwrap old DEK using exact key version.
4. Verify old tag and hold plaintext in trusted memory.
5. Generate new DEK via approved source.
6. Encrypt plaintext with AEAD, new nonce/AAD per new format.
7. Wrap new DEK under active KEK.
8. CAS-update entire envelope + metadata transactionally.
9. Re-read, verify, audit, and handle old copies/backups per policy.
~~~

**Failure handling:** if verification or DB commit fails, keep the old row readable; never drop old KEKs/DEKs before the new row commits consistently. If a row changes concurrently, roll back and retry from the newer version without overwriting user edits.

### 17.3. Resource Impact

Re-encryption can consume heavy **DB reads/writes, CPU, KMS calls, RAM, network, storage/WAL, and wall time**. Run small canaries, bound concurrency, checkpoint progress, and build pause/resume controls. Never run a single transaction locking millions of rows.

### 17.4. Re-encryption Does Not Undo Prior Disclosure

If an attacker already read plaintext before rotation, re-encryption mitigates **future** access. Never claim "data is completely safe again" once copies escaped.

## 18. Online Migration: Dual Read, Single Write, and Backfill

Changing encryption formats under live traffic requires **controlled version transition**:

~~~mermaid
flowchart TD
    Start[Deploy reader supporting old + new formats] --> Gate[Verify negative tests, KMS policies, and metrics]
    Gate --> Write[Writers write new format only]
    Write --> Backfill[Batch-backfill legacy rows via CAS]
    Backfill --> Check{Errors, conflicts, or pending rows?}
    Check -->|Yes| Retry[Checkpoint + reconcile + conditional retry]
    Retry --> Backfill
    Check -->|No| Audit[Verify decryption/backups/consumers]
    Audit --> Retire[Retire legacy writers/readers when eligible]
    Retire --> Destroy[Destroy old keys per retention and approval]
~~~

### 18.1. Dual-Version Readers

Readers use `formatVersion` to dispatch to an **approved codec/algorithm profile**. Never let arbitrary DB fields invoke banned algorithms. During migration, read old and new formats per policy while **writers emit only the new format** after cutover.

### 18.2. Batch Backfill

Jobs track **stable-key cursors/checkpoints**, batch sizes, and throttling; updates enforce `row_revision` guards. After mid-job crashes, resuming avoids clobbering already-migrated rows. Watch **replica lag, WAL bloat, and lock contention**.

### 18.3. Is Dual Write Necessary?

Simultaneously writing both old and new ciphertexts creates **two sensitive copies, doubling storage and complexity**. If used for backward compatibility, protect both versions and plan cutover, auditing, and consistency carefully. Most systems favor the simpler **dual read + single new write + background backfill** approach.

### 18.4. Cutover and Rollback

If the new format hits bugs, rolling back app code must never let legacy writers write under retired KEKs or leave older decoders unable to read newly written rows. Confirm **rollback windows, reader compatibility, key availability, and version policies** before deployment.

## 19. Backups, WAL, CDC, Replication, and Analytics: Where Plaintext Can Leak

Encrypting only the main column **is insufficient** if surrounding data pipelines still export plaintext elsewhere.

| Component | What to Inspect | Mitigation |
| --- | --- | --- |
| **Database backups/snapshots** | Which ciphertexts/wrapped DEKs and metadata exist? Any legacy plaintext rows? | Retention, key dependencies, backup encryption, restore drills |
| **WAL / transaction logs** | What gets logged before/after encryption? | Encrypt at application layer prior to SQL; inspect DBMS/extensions |
| **CDC (Change Data Capture)** | Are emitted events ciphertext or plaintext? | Classify connectors, restrict downstream IAM, forbid ad-hoc decrypt |
| **Read replicas** | Do replicas hold unwrap capability or key access? | Replicas usually need no KEK; constrain reader apps |
| **ETL/analytics/BI** | Do pipelines invoke decrypt to read raw fields? | Data minimization, tokenization, scoped access, audit |
| **SQL query logs / APM traces** | Do bind parameters or results capture plaintext? | Redaction, omit raw values, restrict log access |
| **ORM events / DB triggers** | Do triggers copy plaintext into auxiliary tables? | Mapping reviews, migrations, end-to-end tests |
| **Caches / search services** | Does Redis, search indexes, or logs store plaintext? | Encrypt/tokenize or isolate trust boundaries per policy |
| **Exports / support bundles** | Are dumps copied out of production? | KMS boundary checks, anonymized sandbox data, retention, approvals |

### 19.1. WAL and CDC Depend on Where Encryption Happens

If **the application encrypts before sending SQL**, the DB engine normally receives ciphertext, so INSERT WAL entries carry ciphertext for encrypted columns. Yet if the app triggers **database-side decryption** or writes plaintext into staging tables/triggers, logs and replication streams may capture plaintext.

**Never assume WAL/backups are automatically safe**: it depends on encryption placement, DBMS engine, extensions, logging settings, and unmigrated tables.

### 19.2. Restore Tests Must Include KEKs

A database backup carrying `wrapped_dek` becomes **unreadable** if its KEK version was destroyed. Restore drills must check:

1. Are KMS key ID/version and region reachable?
2. Can encryption context/AAD be reconstructed cleanly from metadata?
3. Do credentials, IAM, HSM partitions, and key states match the restore environment?
4. Do older records require legacy decoders?
5. Could restore accidentally **enable/write** using production keys inside test environments?

Never copy raw KEKs into sandboxes just for fast restores. Use **approved DR mechanisms** and proper test data/keys.

## 20. Key Inventory and DEK–KEK Dependency Maps

Every database row carrying a wrapped DEK need not be listed individually in a **central key inventory**. The inventory can track **KEK key versions alongside data scopes, tables, DEK counts, and backup links**, while per-row mappings stay inside the DB or an integrity-protected index.

### 20.1. KEK Metadata to Track

| Attribute | Meaning |
| --- | --- |
| `keyId/version` | Specific KEK material, not just an alias |
| `ownerTeam`, `custodian` | Accountability and operator |
| `purpose` | `WRAP/UNWRAP`, DB/tenant/service scope |
| `algorithm`, `providerRef` | Wrapping mechanism, KMS/HSM boundary |
| `createdAt`, `activationAt` | Provenance and validity start |
| `newUseUntil`, `oldUseUntil` | Cryptoperiods for new wrapping and historical unwrapping |
| `lifecycleState` | PRE_ACTIVE/ACTIVE/RETIRED/REVOKED... |
| `wrappedDekCount` | Dependencies in DB and specific version |
| `dependentSystems`, `backupRefs` | Required before retire/destroy |
| `policyRevision`, `auditRef` | Evidence of decisions and operations |

### 20.2. Example Inventory Record

~~~json
{
  "keyId": "payments-kek",
  "keyVersion": "v5",
  "ownerTeam": "payments-security",
  "purpose": ["WRAP", "UNWRAP"],
  "tenantScope": "production/payments",
  "providerRef": "kms://example/payments-kek/v5",
  "generationBoundary": "MANAGED_KMS",
  "lifecycleState": "PRE_ACTIVE",
  "createdAt": "2026-11-28T08:00:00Z",
  "activationAt": "2026-12-01T00:00:00Z",
  "newUseUntil": "2027-03-01T00:00:00Z",
  "oldUseUntil": "2027-09-01T00:00:00Z",
  "policyRevision": 22,
  "dependentTables": ["confidential_record"],
  "wrappedDekCount": 0,
  "auditRef": "audit-keygen-00281"
}
~~~

This example is conceptual, not a schema/API standard for any KMS. Status **PRE_ACTIVE** aligns with the future activation timestamp at creation time. `wrappedDekCount=0` illustrates a brand-new unused version, not live telemetry.

## 21. Revocation, Key Destruction, and Crypto-Erasure in Databases

**Disable**, **revoke**, **retire**, **destroy**, and **cryptographic erasure** carry distinct meanings:

- **Retire:** stop using a version for new protection while potentially preserving historical unwrapping.
- **Disable:** provider state typically blocking all key operations; not synonymous with decrypt-only.
- **Revoke:** withdraw permission/trust due to incident or policy change; must propagate to consumers.
- **Destroy:** permanently eliminate key material per provider workflow, potentially irreversible.
- **Crypto-erasure:** intentionally making data undecryptable by destroying required keys, assuming no recoverable key copies or plaintext remain.

### 21.1. Destroying a KEK Can Lose Valid Data

Before destroying KEK `v4`, verify:

1. Does the live database retain any `v4` wrapped DEKs?
2. Do snapshots, WAL archives, or backups need `v4` to restore?
3. Do consumers, replicas, ETL, or offline jobs still use `v4`?
4. Do rewrapped rows genuinely unwrap/decrypt under `v5`?
5. Are there legal holds, retention rules, or recovery needs confirmed by the data owner?

If dependencies persist, **do not destroy** unless the organization deliberately accepts losing decryption capability under authorized approval.

### 21.2. Key Destroyed While Copies Persist?

If raw DEKs or KEKs linger in backups, heap dumps, logs, key exports, DR copies, or attacker hands, deleting an object in KMS **does not prove crypto-erasure succeeded**. Evaluate secret recoverability against the threat model.

### 21.3. Deleting a Single Record

When each record uses its own DEK, **eliminating recoverability of that unique DEK** supports crypto-erasure of that record, provided you account for wrapped DEK/DEK copies in backups, caches, replicas, plaintext exports, and shared DEKs. Deleting only `wrapped_dek` in the primary DB while backups remain is **insufficient**.

## 22. Operations: KMS Outages, Latency, Quotas, and Caching

Applications depend on KMS to unwrap DEKs on demand, creating **latency and availability trade-offs**, particularly over network calls.

### 22.1. When KMS Is Unavailable

Controlled design options include:

- **Fail closed:** never return plaintext when authentication or unwrap fails.
- **Retry with backoff/jitter:** retry only transient errors; never spin indefinitely on revoked keys or denied policies.
- **Circuit breakers / rate limiters:** shield app, KMS, and DB from retry storms.
- **Approved HA/DR:** use multi-region/cluster KMS configurations with provider-supported key availability and references.
- **Short-lived DEK cache if policy permits:** boosts availability yet lengthens raw DEK presence; enforce TTLs, scoping, and incident eviction.

**Never fall back to raw KEKs in environment variables or files** if policy mandates KMS/HSM custody. That collapses the protection boundary entirely.

### 22.2. Reducing KMS Cost

Per-row DEKs can generate heavy wrap/unwrap traffic. Optimize via **controlled batching, short-lived data-key caching, DEK scoping, or provider re-encrypt APIs**, understanding each shifts **blast radius, key lifetime, tenant isolation, or audit granularity**. Evaluate by workload and risk tier.

### 22.3. Suggested Metrics

| Metric / Alert | Meaning |
| --- | --- |
| `kmsUnwrapP95/P99` | Read latency on encrypted columns |
| `kmsPermissionDenied` | Misconfigured permissions, compromise, or IAM drift |
| `kmsThrottleRate` | Quotas/throttling and retry-storm risk |
| `aeadTagFailureRate` | Corrupted blobs, AAD mismatches, or tampering |
| `unknownKekVersion` | Unsynchronized key/backup/migration mappings |
| `rewrapBacklog` | Remaining dependencies on old KEKs |
| `decryptOldVersionVolume` | Consumers still reading legacy formats/KEKs |
| `noncePolicyViolations` | Risk of `(key, nonce)` reuse |
| `rowVersionConflict` | CAS conflicts during backfill/rotation |
| `backupRestoreFailures` | Risk of unreadable historical backups |
| `rawDataLoggingAlerts` | Plaintext/secrets caught in traces/logs |

**Never include DEKs, KEKs, or plaintext inside metric labels, trace attributes, or error reports.** Even key refs, tenant IDs, and request patterns can be sensitive metadata.

## 23. Incidents: Lost Database Dump Only, Stolen KMS Credential, or Leaked Raw KEK?

Different incidents call for different responses. Never wave them away with "the DB is encrypted so we are fine" or "just rotate the KEK".

| Incident | What to Investigate | Containment / Remediation |
| --- | --- | --- |
| **Database dump leaked** | Any raw DEK/KEK, plaintext logs, search tokens, or sensitive metadata inside? | Contain dump, audit key/backup exposure, review confidentiality guarantees and access paths |
| **App server compromised** | Raw DEKs in RAM/cache, plaintext, KMS call abilities, reachable records? | Revoke principal, disable exposed APIs, inspect audits and read records |
| **KMS `Unwrap` credential stolen** | Which wrapped DEKs were unwrapped and returned? | Revoke grants/sessions, bound blast radius, evaluate new DEKs |
| **Raw KEK leaked** | Which wrapped DEKs/ciphertexts/backups could the attacker access? | Replace KEK, evaluate new DEKs/re-encryption; live rewrap does not recall leaked copies |
| **Single DEK leaked** | Which rows/fields/revisions used that DEK? | Re-encrypt under a new DEK; handle old copies and confidentiality impact |
| **Nonce reuse** | How many ciphertexts shared `(key, nonce)`? | Contain, replace DEK, re-encrypt, evaluate confidentiality/integrity loss |
| **Cross-tenant ciphertext swap** | Did AAD and authorization stop it? | Check tags/contexts, quarantine invalid records, audit and investigate permissions |
| **KEK accidentally destroyed** | Backups, replicas, recovery copies, and retention | Follow approved incident recovery; never restore raw keys from untrusted sources |

### 23.1. The Truth About Rewrap After Compromise

Suppose an attacker grabbed:

~~~text
KEK_v4
wrappedDEK_v4 = Wrap(KEK_v4, DEK_A)
ciphertext_v1 = AEAD_Encrypt(DEK_A, plaintext)
~~~

The app provisions `KEK_v5` and writes `Wrap(KEK_v5, DEK_A)`. **The attacker still holds `KEK_v4` and the old `wrappedDEK_v4`**, letting them recover `DEK_A` and decrypt the stolen ciphertext. Rewrapping stored rows does not delete copies in the attacker's hands.

When a **DEK has or may have leaked**, evaluate rotating the DEK and re-encrypting. Even then, data already read or copied earlier **cannot be "revoked" cryptographically**.

### 23.2. Timestamps and Key Provenance

Key inventories/audits need **key ID/version, generation source, activation, cryptoperiod, provider audits, principals, operation IDs, and dependency maps** to scope affected records. Never promote a client-reported `createdAt` timestamp into proof of provider generation.

## 24. Case Study: Multi-Tenant SaaS Invoicing System

An invoicing platform serves **200 tenants**, each with millions of rows. Engineering must protect **bank account numbers** against database dump leaks and prevent DBAs from reading that field in plaintext.

### 24.1. Initial Design

- Database had TDE enabled, yet **`bank_account` column stored plaintext**.
- BI reporting teams held direct `SELECT` privileges and could read account numbers.
- Backups/CDC streams were occasionally copied to test environments.
- One shared service account could query multiple tenants.

TDE protected physical disk volumes within its scope, yet **did not stop privileged SQL, BI queries, or exports**.

### 24.2. Envelope Encryption Design

1. **Data owner** classifies account numbers and sets retention.
2. **Key owner** approves KEKs per tenant or logical tenant group, defining owners, purposes, cryptoperiods, and KMS wrap/unwrap permissions.
3. **Data service** allocates a row UUID and fresh DEK, encrypting the account number via AES-GCM/AAD binding `tenantId, recordId, fieldName`.
4. Database stores `ciphertext_and_tag, nonce, wrapped_dek, kekVersion, formatVersion` with zero plaintext.
5. **Only the authorized payout processing service** unwraps DEKs and accesses plaintext transiently in memory.
6. Reporting services consume **minimal metadata** or tokenized/aggregated views instead of decrypting everything.
7. Every KMS unwrap and sensitive row access logs an audit/correlation ID.

### 24.3. Exact Account-Number Lookup Challenge

Support previously ran `WHERE bank_account = ?`. With randomized ciphertexts, that fails. Options:

- Query via payment-system reference tokens where feasible.
- Build a **per-tenant blind index using an isolated HMAC key**, accepting equality/frequency leakage after threat review.
- Restrict lookup tools to authorized app flows without exposing raw columns to BI.

**Never switch AES-GCM to static nonces just to preserve SQL equality.**

### 24.4. Cutover

Engineering deploys **readers supporting controlled legacy plaintext rows and new encrypted rows**, switches writers solely to encrypted format, backfills batches with `row_revision` guards verifying correctness, telemetry, and backups, and drops legacy plaintext reads only upon completion. Legacy plaintext in backups/CDC/ETL expires per retention.

### 24.5. Rotation and Incidents

At KEK rotation, the team activates a new primary KEK, rewraps DEKs, and tests restores. If a DEK or KMS principal is compromised, security **identifies exposed rows**, rotates DEKs/re-encrypts affected rows rather than merely rewrapping.

**Scenario conclusion:** success does not come from adding a `wrapped_dek` column. Success comes from aligning **clear access boundaries, key lifecycle, query strategy, migrations, backups, and audits** with the real threat model.

## 25. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Enabling TDE and claiming DBAs cannot read columns | Misunderstood boundary | Analyze where plaintext exists; consider app-side encryption |
| Storing raw KEK in the same database as wrapped DEKs | Collapses protection boundary | Use KMS/HSM or isolated key custody |
| Storing raw DEK next to ciphertext for convenience | DB dumps expose plaintext | Persist only wrapped DEKs; minimize plaintext DEKs in RAM |
| Generating DEKs with `Random` or timestamps | Weak key entropy | Use CSPRNG / KMS-approved data keys |
| Using AES-GCM with static nonces for searchability | Breaks confidentiality and integrity | Unique nonces; dedicated search/token designs |
| One endless shared DEK across all tenants | Massive blast radius, hard nonce management | Scope keys and cryptoperiods |
| Omitting tenant/record from AAD | Risks context swapping/replay | Canonical AAD and resource authorization |
| Feeding client `tenantId` directly into AAD/KMS context | Cross-tenant decryption risk | Trusted context sources and permission checks |
| Changing `record_id` without re-encrypting | AAD mismatch makes rows unreadable | Migrate data cleanly with new context |
| Indexing randomized ciphertext for search | Equality lookups fail | Separate metadata, vetted blind indexes, or tokenization |
| Assuming blind indexes leak nothing | Leaks equality/frequency; vulnerable to guessing | Threat modeling, dedicated keys, normalization |
| Storing only `keyAlias=current` in rows | Cannot locate historical KEK versions | Persist stable key IDs/versions |
| Updating wrapped DEK without updating KEK ref together | Inconsistent envelope | Transactional/CAS updates over all linked metadata |
| Rotation worker overwriting new ciphertexts from stale reads | Lost user updates | Optimistic locking and scoped column updates |
| Assuming KMS calls join DB ACID transactions | Orphaned keys or broken retries | Idempotency, reconciliation, audits |
| Only rewrapping compromised DEKs | Adversary retains the same DEK | Rotate DEKs and re-encrypt as needed |
| Destroying KEK while backups still hold old wrapped DEKs | Backups become unrecoverable | Dependency inventory and restore rehearsals |
| Assuming AEAD tags prevent full-row rollback | Valid old rows still verify | Independent counters/audits and trusted revisions |
| Leaving plaintext in DB logs/CDC/BI | Breaks intended boundary | Audit full data pipelines, redact, migrate |
| Letting app unwrap any row because KEK is non-extractable | App/KMS principal can be abused | IAM + tenant/resource authz and monitoring |
| Falling back to env-var KEK during KMS timeouts | Security downgrade | Fail-closed and approved DR |
| Skipping tag verification before returning plaintext | Accepts tampered data | Full AEAD decrypt/verify |
| Logging AAD, DEKs, plaintext, or raw SQL bind parameters | Data leaks into observability | Minimal sanitized metadata logs and strict ACLs |

## 26. Production Deployment Checklist

- [ ] Clearly distinguished **TDE, database-side encryption, and application-side envelope encryption**?
- [ ] Threat model specifies protection limits against DB dumps, DBAs, host compromises, KMS principals, and row tampering?
- [ ] Assigned **Key owner, Data owner, custodian, and audit duties** for KEKs/DEKs?
- [ ] DEKs generated via **CSPRNG/KMS** with justified per-row/per-object/per-tenant granularity?
- [ ] KEKs reside in an approved boundary with key ID/version, `Wrap/Unwrap` usage, and non-extractability per policy?
- [ ] AES-GCM/AEAD enforces **nonce uniqueness**, tags, and per-key ciphertext limits?
- [ ] AAD canonically binds **tenant/record/purpose/format**?
- [ ] Application checks **caller → tenant → record** before unwrapping and returning data?
- [ ] Database holds zero raw KEKs, raw DEKs, or classified plaintext fields?
- [ ] Schema consistently stores **ciphertext/tag, nonce, wrapped DEK, KEK ref/version, and format/context versions**?
- [ ] SQL/JDBC uses prepared statements, input/size caps, and sound transactions?
- [ ] Implemented **idempotency, optimistic concurrency, and CAS** for UPDATEs and rotation jobs?
- [ ] Query/index/search strategies redesigned, with blind-index/tokenization leakage reviewed?
- [ ] Supports schema/algorithm versioning; tenant transfers and PK edits preserve valid AAD?
- [ ] Protected against **old-row rollback/replay** where required by the threat model?
- [ ] Verified KMS IAM, scoped grants, encryption context, quotas, and audits in practice?
- [ ] Any DEK cache bounds TTL/scope and has an incident revocation procedure?
- [ ] KEK rotation uses batch rewrap, canaries, CAS, checkpoints, and restore checks?
- [ ] DEK rotation supports re-encryption, synchronized format/AAD, and concurrent-update handling?
- [ ] Online migrations follow dual-read/single-new-write/backfill or a tested equivalent?
- [ ] Confirmed backups/WAL/CDC/replicas/ETL/BI/logs/traces emit no unguarded plaintext paths?
- [ ] Tested restoring **database + exact KEK versions + legacy decoders + IAM**?
- [ ] Runbooks distinguish **DB dump leak, app compromise, KMS API abuse, and raw KEK/DEK leak**?
- [ ] Zero fallback to software/raw KEKs during KMS outages?
- [ ] Negative tests cover wrong tenant, wrong record AAD, tampered tag, wrong KEK version, and expired/revoked keys?
- [ ] Key inventory maintains **provenance, cryptoperiods, dependencies, owners, and evidence** prior to retirement/destruction?
- [ ] Export/delete/root-KEK and crypto-erasure actions require risk-tier approvals/quorums?

## 27. Self-Check Questions

**1. Does envelope encryption in databases differ from TDE?**  
Yes. TDE primarily protects data at the DB storage layer; envelope encryption models DEKs encrypting data and KEKs wrapping DEKs. When apps encrypt before SQL, the database may see only field-level ciphertexts.

**2. Why store the wrapped DEK alongside ciphertext?**  
So authorized readers can recover the right DEK later without storing raw DEKs at rest inside the database.

**3. When is per-row DEK better than per-table DEK?**  
When bounding blast radius and scoping incidents/rotations per record outweigh extra metadata and key-operation costs.

**4. Why does AES-GCM require distinct nonces under the same DEK?**  
Reusing `(key, nonce)` can break GCM confidentiality and integrity. On updates, change nonce or DEK per an approved strategy.

**5. Does AAD with `tenantId` and `recordId` replace authorization?**  
No. AAD catches cryptographic context mismatches; the application still must confirm the caller has permission on that record/tenant.

**6. Why can't you search directly over randomized AES-GCM ciphertexts?**  
Because encrypting the same plaintext with different keys/nonces yields different ciphertexts. Use safe metadata filters, vetted blind indexes/tokenization, or alternative search designs.

**7. Does an HMAC blind index completely hide whether two rows share the same value?**  
No. Deterministic tokens for identical values typically leak equality/frequency; evaluate guessing risks and key isolation.

**8. When changing a record ID bound inside AAD, is updating the SQL primary key sufficient?**  
No. New AAD differs; migrate and re-encrypt/re-authenticate data under the new context.

**9. During KEK rotation, must every ciphertext be re-encrypted?**  
Not necessarily. While the DEK stays trustworthy, DEKs can be rewrapped under the new KEK leaving data ciphertexts untouched.

**10. If a DEK is compromised, is rewrapping under a new KEK enough?**  
No. The old DEK remains exposed; evaluate generating a new DEK and re-encrypting data.

**11. Why do row rewrap updates need `row_revision`?**  
To prevent lost updates/conflicts when users, apps, or rotation workers edit the same row concurrently, ensuring wrapped DEK and key metadata commit consistently.

**12. Does AEAD stop an attacker from restoring an intact older row?**  
Not automatically. Old tags stay valid; anti-rollback requires trusted revisions/audits or an independent state store.

**13. Why do old wrapped DEKs in database backups affect KEK deletion?**  
Because backup restores may need the old KEK version to unwrap DEKs. Deleting early can make backups unreadable.

**14. If a DB dump leaks while the KEK stays safe, is data guaranteed safe?**  
Not unconditionally. Verify key generation, algorithms/nonces, plaintext copies, metadata/search tokens, app/KMS credentials, and the full threat model.

**15. Should an app fall back to an environment-variable KEK when KMS fails?**  
Not if policy requires KEKs inside KMS/HSM. Use approved HA/DR or fail-closed rather than widening secret exposure boundaries.

## Key Takeaway

**Envelope encryption in databases is more than "encrypting a column".** It is an end-to-end **DEK–KEK management architecture** spanning application, database, and KMS/HSM: DEKs encrypt data via AEAD; KEKs wrap DEKs; databases hold properly formatted ciphertext, wrapped DEK, nonce/tag, key reference/version, and metadata. Real security requires **resource authorization prior to Unwrap, tenant/record-bound AAD, nonce uniqueness, transactions/CAS, key inventories, and auditing**. Production systems must also address **query/index/search leakage, schema migrations, backups/WAL/CDC/analytics, KMS outages, cryptoperiods, rotations, and incident response**. Above all, **KEK rewrap differs from DEK re-encryption**, and destroying KEKs must account for live data and dependent backups alike. Combining **key owners, generation policies, KMS/HSM, least privilege, quorums where warranted, restore drills, and full-lifecycle governance** turns envelope encryption into a reliable database defense.
