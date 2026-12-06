# Encryption in Transit and Encryption at Rest

A Java service stores customer profiles in PostgreSQL. JDBC connections use TLS, database disks are encrypted, and backups live in object storage with encryption enabled. Is the data completely safe? **Not yet.** Each mechanism protects against a different threat class. TLS does not stop a DB account with `SELECT` privileges from reading plaintext; volume encryption does not hide data from the running database process; application-level field encryption does not replace authorization and transactions either.

Within the **Data Safety** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, this lesson focuses on designing and verifying **encryption in transit** and **encryption at rest**—from Java/JDBC connections, databases, caches, WAL, and backups to key management, recovery, and testing.

> **Principle:** before choosing an encryption solution, identify where data appears, who is permitted to decrypt it, who holds the keys, which accounts hold read permissions, and what proves connections and stored copies are genuinely protected.

## 1. Learning Objectives

After this lesson, learners can:

- Distinguish data in transit, at rest, and in use; identify every point where plaintext appears.
- Explain how TLS protects payloads per hop and separate channel encryption from server identity verification.
- Configure PostgreSQL JDBC to use TLS with CA **and hostname verification**, testing that invalid certificates are rejected.
- Understand how mTLS, certificate lifecycles, and connection pools affect secure connectivity.
- Compare volume encryption, backup encryption, transparent/database encryption, and application-layer encryption.
- Use AEAD such as AES-GCM with proper nonces, authentication tags, AAD, and key versioning.
- Design key storage, KMS/HSM permissions, key rotation, and recovery of encrypted data.
- Protect replication, WAL, caches, exports, logs, snapshots, and backup/restore pipelines.
- Distinguish encryption from password hashing, tokenization, masking, parameterized SQL, and authorization.
- Build TLS tests, ciphertext tests, key-rotation tests, and fail-closed error handling.

## 2. Threat Model Before Configuration

A persistence system spans multiple boundaries:

~~~mermaid
flowchart LR
    U["Client"] -->|HTTPS| G["API Gateway"]
    G -->|TLS/mTLS if needed| J["Java Service"]
    J -->|JDBC TLS| P[("PostgreSQL Primary")]
    P -->|Replicated WAL| R[("Standby")]
    P -->|Backup path| B["Backup Storage"]
    J -->|TLS| C[("Cache / Broker")]
    J -->|TLS + identity| K["KMS / Key Service"]
~~~

| Threat | What could be exposed or altered | Protection to consider |
|---|---|---|
| Network eavesdropping Java–DB | SQL, parameters, query results | TLS on connections, server verification |
| Rogue server or DNS hijacking | Connection routed to attacker | Certificates, CA, and hostname validation |
| Stolen disk or snapshot | Data files, WAL, dumps | Encryption at rest, key access control and lifecycle |
| Backup stored in wrong region or bucket | Full copy of all data | Backup encryption, IAM, region isolation, audit |
| Compromised DB superuser or app credential | Plaintext via legitimate `SELECT` | Least privilege; application-level encryption if needed |
| Tampering with encrypted records | Swapped or altered ciphertexts | AEAD and context-bound AAD |
| Leaks from logs, heap dumps, caches | PII after application decryption | Data minimization, masking, hardening, retention |
| Loss of decryption keys | Inability to recover stored backups | Key backups, DR, restore drills, key version tracking |
| SQL injection | Manipulated queries | `PreparedStatement`, least privilege; encryption does not replace these |

### 2.1. Three States to Protect

- **In transit:** bytes traveling between browser–API, proxy–service, Java–DB, primary–replica, or DB–backup.
- **At rest:** bytes written to data files, indexes, WAL, temporary files, disks, snapshots, logs, exports, object storage, or persistent caches.
- **In use:** plaintext inside the JVM, `ResultSet`, buffers, DB processes, memory, debuggers, or crash dumps.

TLS and disk encryption do not fully protect data **in use**. Whenever an application must display a name or process a field for business logic, plaintext exists within the authorized scope.

### 2.2. Confidentiality Does Not Equal Correctness

An AES-encrypted record can still suffer invalid state updates or duplicate writes on `COMMIT` timeout. Encryption does not replace ACID, optimistic locking, backups, audits, idempotency, row-level security, or tenant access control. These responsibilities must be designed together.

## 3. TLS Protects Transport Per Hop

When properly configured, TLS provides confidentiality, message integrity, and endpoint authentication according to the handshake. Network observers cannot read SQL/HTTP payloads inside a TLS session, and payload tampering in transit is detected.

However, protection applies only to **the connection segment** over which TLS is established:

~~~text
Browser --HTTPS--> Gateway --HTTP--> Java --TLS--> PostgreSQL
~~~

In this diagram, the gateway terminates HTTPS and the gateway–Java hop uses plaintext HTTP. You cannot claim "end-to-end encryption" simply because the outer edges enable TLS. With reverse proxies, load balancers, service meshes, or TLS termination, map every single hop and where plaintext appears.

TLS also does not completely hide metadata such as IP addresses, ports, traffic sizes, or connection timing.

### 3.1. Server Verification Matters More Than Just Enabling SSL

A TLS channel to a rogue server can still be read by that rogue server. Clients must:

1. Trust properly governed CAs/root certificates.
2. Validate the certificate chain and validity conditions.
3. Verify the target hostname matches the certificate's identity.
4. Reject expired, mismatched-hostname, or untrusted certificates.
5. Never silently downgrade to non-TLS when policy mandates encryption.

This sequence is especially vital for JDBC because queries carry personal data and connection credentials.

## 4. PostgreSQL JDBC: Choosing the Right `sslmode`

PgJDBC supports SSL/TLS modes with different guarantees:

| `sslmode` | Basic meaning | Notes |
|---|---|---|
| `disable` | No SSL/TLS | Unsuitable where encryption is required |
| `allow`/`prefer` | May negotiate non-TLS via preference/fallback | Do not use to enforce TLS |
| `require` | Requires encrypted channel, not a contract for full CA and hostname checks | Insufficient against server impersonation under strict auth |
| `verify-ca` | Verifies certificate chain against trusted CA | Does not verify hostname at `verify-full` level |
| **`verify-full`** | TLS, CA verification, and server hostname check | Strongly preferred when policy requires server auth |

Exact driver/`SSLFactory` behavior can vary across versions/configs; this table describes design-level rules for PostgreSQL JDBC. Verify your driver version and test from the real application.

### 4.1. JDBC URL with Hostname Verification

~~~properties
spring.datasource.url=jdbc:postgresql://db.prod.example.internal:5432/orders?sslmode=verify-full&sslrootcert=/etc/app/certs/db-ca.pem
spring.datasource.username=orders_app
# Password supplied from secret manager, never written in sample files.
~~~

Requirements:

- The DNS name in the URL must match a certificate SAN issued for the real endpoint.
- `db-ca.pem` contains trusted public CA/certificates, **not the server private key**.
- Trust files must be distributed through an environment-appropriate config mechanism.
- Username and password still require protection, least privilege, and separate rotation.
- Never "fix" certificate errors by turning off hostname verification or trusting all certificates.

The path above is an illustrative Linux container path. In other environments, choose trust-anchor and `SSLFactory` management supported by your driver.

### 4.2. Configuration Mistakes to Avoid

~~~text
# Do not use for production DB connections with a TLS policy:
jdbc:postgresql://db.prod.example.internal/orders?sslmode=disable

# Do not treat encryption-only without identity checks
# as equivalent to verify-full:
jdbc:postgresql://db.prod.example.internal/orders?sslmode=require
~~~

If `verify-full` fails, inspect endpoint DNS, SANs, CA chain, certificate rotation, proxy SSL termination, system clocks, and truststores. **Mandatory test:** wrong hostname and untrusted CA must cause connection failure without silent downgrade.

### 4.3. Checking TLS on an Active Connection

~~~sql
SELECT ssl, version, cipher, bits
FROM pg_stat_ssl
WHERE pid = pg_backend_pid();
~~~

`ssl=true` shows the current PostgreSQL session uses TLS; `version`/`cipher` describe the protocol and cipher suite. It **does not prove** the application verified CA and hostname; confirm that via client configuration and integration tests.

## 5. Connection Pools and TLS Lifecycle

HikariCP/`DataSource` creates physical connections, and PgJDBC runs the TLS handshake when opening a new connection. Calling `Connection.close()` on a pooled handle typically returns the logical handle rather than negotiating a fresh TLS session per query.

Consequences:

- Rotating server certificates or CAs may affect only **new connections**; existing open sessions follow their own lifecycle.
- Pools need `maxLifetime`, validation, and controlled connection recycling when rotating certificates.
- Truststore configuration must be present on every instance/worker, not just one host.
- A `SELECT 1` health check does not prove certificate validation policies are active.
- Never create a new pool per request; manage pools at application lifecycle scope.
- When using a proxy, verify TLS both from app to proxy and on the proxy–DB hop as needed.

Example:

~~~java
HikariConfig config = new HikariConfig();
config.setJdbcUrl(
    "jdbc:postgresql://db.prod.example.internal:5432/orders"
    + "?sslmode=verify-full"
    + "&sslrootcert=/etc/app/certs/db-ca.pem"
);
config.setUsername(dbUser);
config.setPassword(secretProvider.currentDbPassword());
config.setPoolName("orders-db");
config.setMaximumPoolSize(20); // Syntax example only.
HikariDataSource dataSource = new HikariDataSource(config);
// Close DataSource on application shutdown per lifecycle.
~~~

Avoid logging connection strings containing secrets. Pool sizes and timeouts must match workload and instance count rather than being copied verbatim from examples.

## 6. PostgreSQL Server, Client Authentication, and mTLS

A self-managed PostgreSQL server enables TLS via server config:

~~~conf
ssl = on
ssl_cert_file = 'server.crt'
ssl_key_file = 'server.key'
~~~

Private keys must be protected with file permissions, key lifecycles, and reload/rotation compatible with the OS and PostgreSQL version. On managed databases, use the provider's certificate mechanism rather than assuming access to server files.

Illustrative `pg_hba.conf` rule:

~~~conf
# Example for one internal IPv4 subnet only, not a complete policy.
hostssl orders orders_app 10.20.0.0/16 scram-sha-256
~~~

A `hostssl` rule matches TLS connections; **it does not disable non-TLS if another rule permits it**. Review all rules, ordering, IPv6, network ACLs, and firewalls.

### 6.1. Server Identity and User Identity Are Two Questions

- Server authentication answers: *Did the app connect to the real DB endpoint?*
- Client/user authentication answers: *Who is logging in, with what permissions?*

SCRAM or certificate client authentication handles user authentication, yet the DB account still needs least privileges on required schemas/tables/functions. An mTLS certificate is not a license to read every table.

### 6.2. Using Mutual TLS

With mTLS, the server also requires clients to present valid certificates authenticating connection identity. This requires:

- A CA and issuance workflow for client certificates with accurate identities.
- Secure storage and restricted permissions for client private keys.
- Rules mapping client identity to DB roles/authorization where supported.
- Rotation, revocation, and handling expired or compromised certificates.
- Testing CA/cert swaps while connection pools hold existing sessions.

### 6.3. Other Hops Must Be Checked Independently

JDBC TLS does not protect Java–Redis, Java–Kafka, API–KMS, database–replica, backup–object storage, or internal service–service traffic. Every route carrying sensitive data needs an encryption-in-transit policy, endpoint verification, and clear boundaries. Checking JDBC alone is insufficient for the full persistence pipeline.

## 7. Data Is Stored in More Places Than Main Tables

Encryption at rest protects data **on storage media**. A complete data map must account for copies, logs, and temporary files:

| Storage location | Data that may appear | What to protect |
|---|---|---|
| Table data files and indexes | Plaintext column and index values | Volume/storage encryption, filesystem permissions |
| WAL/redo/transaction logs | Data changes for crash recovery | Encryption of volumes and WAL archives |
| Temporary files, swap, sort spills | Intermediate copies during DB/JVM execution | Disk encryption, temp limits, OS permissions |
| Snapshots/volume clones | Full copies of the database | Snapshot encryption and access control |
| Logical dumps/CSV exports | Readable `SELECT` outputs | File encryption, TLS in transit, retention |
| Full backups and WAL archives | Recovery data | Encryption, backup read permissions, restore tests |
| Read replicas and DR sites | Data copies on other nodes | Independent encryption at rest and TLS policies |
| Redis/search indexes/brokers | Projections, events, cache entries | Per-system encryption/identity/TTL |
| Logs/APM/heap dumps | SQL parameters, PII, tokens | Redaction, read restrictions, retention caps |

**A single unmanaged plaintext copy can undermine the entire database encryption effort.** For example, an encrypted data volume paired with a CSV dump sitting in a public bucket still leaks data.

### 7.1. Classify Data Before Choosing Encryption Layers

For each field, document:

- Is it public, internal, PII, credentials, financial data, or otherwise sensitive?
- Who needs plaintext, in which workflow step, and for how long?
- Are `WHERE`, `LIKE`, `ORDER BY`, `JOIN`, or indexes needed on its contents?
- Which caches, logs, search indexes, exports, or backups receive copies?
- What is the acceptable blast radius if decryption keys are lost?
- Do regulations/contracts mandate customer-managed keys, residency regions, or rotation schedules?

Not every column needs application-layer encryption. Choose layers aligned with the threat model and usage requirements.

## 8. Layers of Encryption at Rest

### 8.1. Volume and Disk Encryption

Block/volume encryption protects stored data if physical disks or snapshots are stolen **without the attacker accessing decryption keys**.

Strengths: usually requires minimal code changes, covers multiple file types on the same volume, and integrates with infrastructure KMS.

Limitations:

- While the volume is mounted and the DB runs, PostgreSQL reads plaintext logically; authorized SQL accounts still `SELECT` plaintext.
- Does not automatically encrypt logical dumps exported elsewhere.
- Does not block processes holding valid OS/DB permissions from reading data.
- Backups, snapshots, swap, temp files, and WAL archives need separate inventory.

### 8.2. Transparent Database Encryption or DB-Managed Encryption

Some DBMSs or managed services support encrypting tablespaces, data files, or storage objects. Coverage scope, key management, and WAL/temp/backup behavior depend on the exact product/version.

Before choosing it, verify:

1. Which exact files are actually encrypted?
2. Who holds and can invoke keys—DBAs or cloud operators?
3. Are snapshots, backups, replicas, and temp files covered?
4. When rotating keys, how is older data re-encrypted?
5. Do `SELECT` and logical exports return plaintext to authorized accounts?

Never assume all PostgreSQL distributions share the same TDE capabilities. Verify against the exact platform and configuration running.

### 8.3. Database-Side Field Encryption

Encryption functions or extensions like `pgcrypto` in PostgreSQL can encrypt columns. Yet if SQL sends plaintext and keys to the DB, the database engine sees plaintext and may record it in memory buffers or logs depending on usage.

Thus DB-side column encryption does not prove DB operators cannot observe plaintext. This model requires careful review of key transport, decrypt function grants, and sensitive parameter logging.

### 8.4. Application-Layer Field Encryption in Java

For highly sensitive fields, Java can encrypt **before writing via JDBC**, keeping keys outside database access:

~~~text
Plaintext in Java service
       |
       v
AEAD encryption (key + nonce + AAD)
       |
       v
keyId + nonce + ciphertext + authentication tag
       |
       v
JDBC TLS -> PostgreSQL stores ciphertext
~~~

Strengths:

- Database dumps contain only ciphertext for app-encrypted fields.
- `SELECT` privilege in the DB does not automatically grant decryption capability.
- Key-usage policies can be separated from table-read privileges.

Trade-offs:

- `LIKE`, `ORDER BY`, range queries, and indexes on plaintext no longer work directly.
- Must manage key versions, ciphertext formats, decrypt failures, and rotation.
- The Java service holds plaintext in memory during processing.
- An attacker compromising an app authorized to decrypt can still access data within those permissions.

### 8.5. Choosing Layers by Threat Model

| Mechanism | Network eavesdropping | Offline file theft | DB-only reader sees plaintext? | Normal SQL on field |
|---|---|---|---|---|
| TLS | Protects TLS hop | No | Yes, if user has privileges | Yes |
| Disk/volume encryption | Does not protect network | Yes, if keys protected | Usually yes | Yes |
| DB/TDE | Does not protect network | Yes per engine scope | Usually yes if `SELECT` permitted | Usually yes |
| App-level field encryption | Hides field before leaving app; still use TLS | Yes for ciphertext | Can prevent, with key separation | Restricted |
| Authorization/RLS | Does not replace TLS | Does not replace encryption | Limits which users read | Yes within scope |

Protection layers are typically **combined**, not chosen exclusively.

## 9. AEAD: Authenticated Encryption

For field encryption in Java, prefer well-vetted primitives like **AES-GCM** through supported cryptographic APIs. AEAD (*authenticated encryption with associated data*) provides:

- Confidentiality against parties lacking the key.
- Detection of tampered ciphertext or authentication tags.
- Integrity verification over unencrypted metadata (*AAD*) binding the record context.

An envelope needs at minimum:

~~~text
formatVersion + keyId + nonce + ciphertextAndTag
~~~

In Java, `Cipher` with `AES/GCM/NoPadding` outputs ciphertext concatenated with the authentication tag from `doFinal`.

### 9.1. Nonces and Keys

AES-GCM typically uses a 96-bit (12-byte) nonce. Nonces **do not need secrecy** and may be stored alongside ciphertext, yet a `(nonce, key)` pair must never be reused across two encryptions. Reuse severely compromises security.

- Generate nonces with `SecureRandom` or a rigorously designed uniqueness scheme.
- Never use a fixed IV, simple timestamp, or static string across records.
- With random nonces, calculate encryption volume limits per key and collision risk at scale.
- With counters, prevent duplicates across restarts, multiple instances, and failovers.
- Never assemble custom crypto from AES-ECB or unauthenticated CBC.

### 9.2. AAD: Preventing Ciphertext Swapping Across Records

AAD is authenticated—not encrypted—metadata, e.g.:

~~~text
AAD = encode(tenantId, recordId, fieldName)
~~~

Encoding must be unambiguous: use fixed lengths or length prefixes rather than naive string concatenation that could collide. Decryption must pass the exact same AAD; ciphertext copied from Tenant A onto Tenant B will fail tag verification when keys/AAD match properly.

**AEAD does not prevent replaying an older valid ciphertext within the exact same context.** Preventing rollback to stale record versions requires versioning, invariants, and durable transactions at the business/persistence layer.

### 9.3. Do Not Confuse Encoding with Encryption

Base64 is binary representation, **not data hiding**. Unkeyed hashes are not reversible encryption. Encryption, hashing, and encoding solve distinct problems; pick each for its intended purpose.

## 10. Java Example: AES-GCM Field Encryption

This example demonstrates encryption at the **application boundary** before data crosses JDBC. Keys come from an abstract `KeyProvider`; never hardcode keys in source or store them unprotected in the same table.

### 10.1. Key Contract and Envelope

~~~java
import javax.crypto.SecretKey;

public record KeyRef(String keyId, SecretKey key) {}

public interface KeyProvider {
    KeyRef currentForEncryption();
    SecretKey forDecryption(String keyId);
}

public record CipherEnvelope(
    String keyId,
    String nonceB64,
    String ciphertextAndTagB64
) {}
~~~

Base64 merely represents binary bytes as strings—it is **not** encryption. In production systems, add an envelope `formatVersion` and size bounds on each field.

### 10.2. Encryption and Decryption Implementation

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Base64;
import java.util.Objects;
import java.util.UUID;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class CustomerFieldCrypto {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    private final SecureRandom random = new SecureRandom();
    private final KeyProvider keys;

    public CustomerFieldCrypto(KeyProvider keys) {
        this.keys = Objects.requireNonNull(keys);
    }

    public CipherEnvelope encrypt(
            String plaintext,
            long tenantId,
            UUID recordId,
            String fieldName) throws GeneralSecurityException {

        Objects.requireNonNull(plaintext);
        Objects.requireNonNull(recordId);
        Objects.requireNonNull(fieldName);

        KeyRef current = keys.currentForEncryption();
        byte[] nonce = new byte[NONCE_BYTES];
        random.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE,
            current.key(),
            new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(aad(tenantId, recordId, fieldName));

        byte[] encrypted = cipher.doFinal(
            plaintext.getBytes(StandardCharsets.UTF_8)
        );

        return new CipherEnvelope(
            current.keyId(),
            Base64.getEncoder().encodeToString(nonce),
            Base64.getEncoder().encodeToString(encrypted)
        );
    }

    public String decrypt(
            CipherEnvelope value,
            long tenantId,
            UUID recordId,
            String fieldName) throws GeneralSecurityException {

        Objects.requireNonNull(value);
        byte[] nonce = Base64.getDecoder().decode(value.nonceB64());
        if (nonce.length != NONCE_BYTES) {
            throw new GeneralSecurityException("Invalid nonce size");
        }

        SecretKey key = keys.forDecryption(value.keyId());
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE,
            key,
            new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(aad(tenantId, recordId, fieldName));

        byte[] plaintext = cipher.doFinal(
            Base64.getDecoder().decode(value.ciphertextAndTagB64())
        );
        return new String(plaintext, StandardCharsets.UTF_8);
    }

    private static byte[] aad(
            long tenantId,
            UUID recordId,
            String fieldName) {

        byte[] field = fieldName.getBytes(StandardCharsets.UTF_8);
        return ByteBuffer.allocate(8 + 16 + 4 + field.length)
            .putLong(tenantId)
            .putLong(recordId.getMostSignificantBits())
            .putLong(recordId.getLeastSignificantBits())
            .putInt(field.length)
            .put(field)
            .array();
    }
}
~~~

This is **illustrative code**, not a full KMS implementation. Add null/length bounds on cipher input, format versioning, key-usage policies, per-key encryption limits, provider error handling, and memory/log protections.

Key points:

- Every encryption creates a fresh nonce; `SecretKey` must be a valid AES key supplied securely.
- `GCMParameterSpec(128, nonce)` specifies a 128-bit authentication tag.
- `updateAAD` binds ciphertext to tenant, record, and field name.
- `doFinal` in decrypt mode verifies the authentication tag; wrong key/AAD/ciphertext fails.
- The envelope preserves `keyId` to decrypt historical records encrypted under older key versions.
- Plaintext strings and byte arrays reside in JVM memory; never log them or return them in error responses.
- Changing `recordId`, `tenantId`, or `fieldName` requires re-encryption because AAD changes.
- Guarantee **no nonce reuse under the same key** when scaling across multiple instances.

### 10.3. Essential Crypto Tests

| Test | What to verify |
|---|---|
| Round trip | Decrypts accurately with matching key and AAD |
| Encrypting same plaintext twice | Distinct nonces and distinct ciphertexts under random nonce scheme |
| Modifying ciphertext or tag | Decryption fails; never returns forged plaintext |
| Swapping tenant/record/field | AAD verification fails |
| Older key version | Still decrypts per retention policy |
| Missing key | Fail-closed with controlled error |
| Malformed Base64/nonce size | Payload rejected |
| Unicode/size limits | Correct encoding, bounded memory consumption |
| SQL logs, exceptions, traces | Zero plaintext or key leaks |

Testing only "encrypt then decrypt matches original string" is insufficient; unauthenticated ciphers pass that too.

## 11. Storing Ciphertext and Query Limitations on Encrypted Data

A simple schema for profiles with a sensitive field:

~~~sql
CREATE TABLE customer_profiles (
    tenant_id bigint NOT NULL,
    customer_id uuid NOT NULL,
    display_name text NOT NULL,
    secret_key_id text NOT NULL,
    secret_nonce bytea NOT NULL,
    secret_ciphertext bytea NOT NULL,
    version bigint NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, customer_id)
);
~~~

You can store the envelope across three columns or as a versioned binary blob; `bytea` stores raw bytes without Base64 overhead. Standardize format, `keyId`, nonce, tag, and format migration paths.

**All metadata needed for decryption must be persisted atomically with the ciphertext.** Updating `keyId` while leaving an old ciphertext makes the record undecryptable. With concurrent writers, use optimistic versioning, transactions, and constraints to prevent overwrites.

### 11.1. Java Write Flow

~~~text
API authenticates tenant + permissions
  -> Validate business input
  -> Fetch active key version from KeyProvider
  -> AES-GCM encrypt with AAD binding tenant/record/field
  -> BEGIN DB transaction
  -> INSERT/UPDATE keyId + nonce + ciphertext + version
  -> COMMIT
  -> Return authorized DTO, never log plaintext
~~~

Computing ciphertext **before acquiring a DB connection** reduces connection hold time if KMS calls take latency. Yet if AAD depends on a DB-generated ID or new version, ensure those values are stable and consistent with the transaction. A failed transaction leaves computed ciphertext in memory without committing; no record was persisted.

On `COMMIT` timeout, never assume "not written". Retry using a stable business key/idempotency; re-encrypting with a fresh nonce produces a different ciphertext yet must never create duplicate business records.

### 11.2. Ciphertext Breaks Direct Searchability

With randomized AEAD, encrypting the same plaintext twice with the same key and fresh nonces yields different ciphertexts. Consequently:

~~~sql
-- Cannot find an exact plaintext email by
-- re-encrypting the input email and comparing ciphertexts.
SELECT customer_id
FROM customer_profiles
WHERE secret_ciphertext = :encrypted_again;
~~~

`LIKE`, prefix search, range comparisons, and `ORDER BY` on plaintext also cease working directly on ciphertext. In persistence design, decide among:

- Looking up by non-sensitive `customerId`/business ID and decrypting fields after authorization checks.
- Maintaining read projections/search indexes under a separate risk policy.
- For equality lookups, considering a blind index via **keyed HMAC** over normalized values.
- Using a tokenization/lookup service to reduce direct exposure of raw values.
- Avoiding ad-hoc "searchable/order-preserving encryption" schemes without rigorous cryptographic and leakage evaluation.

### 11.3. Blind Indexes Still Leak Equality Patterns

Mental model:

~~~text
normalizedEmail = normalize(email)
lookupToken     = HMAC(indexKey, normalizedEmail)
~~~

An HMAC index supports equality lookup yet still reveals equality, frequency distributions, and query patterns. If `indexKey` leaks, attackers can run dictionary attacks; low-entropy domains are especially easy to infer from patterns.

Requirements:

- Separate the HMAC index key from the encryption key.
- Normalize strictly per business semantics; do not blindly lowercase every identifier.
- Maintain a process to rotate the index key and rebuild indexes while preserving `UNIQUE` consistency.
- Never use unkeyed `SHA-256` on emails/phone numbers and call it encryption.
- Never treat blind indexes as safe prefix/range search.

### 11.4. Encryption Does Not Replace Database Invariants

AEAD detects tampered ciphertexts via tag failure, yet does not prove an older valid ciphertext was not replayed under the same AAD. Nor does it stop an authorized Java path from modifying fields against business rules. Record versions, authorization, audits, transactions, and constraints remain essential.

## 12. Key Management Matters Just as Much as the Algorithm

The decisive question is not merely "AES-256 or AES-128", but **who issues keys, who can decrypt, where keys live, how long they live, and what happens if a key is lost or compromised**.

### 12.1. What Not to Do

- Hardcode keys in repositories or commit them to Git.
- Store plaintext decryption keys in the same table/backup as ciphertexts without independent protection.
- Put keys in URLs, SQL strings, logs, metric labels, or exceptions.
- Reuse a single key across every tenant, environment, and purpose without assessing blast radius.
- Grant KMS admin rights to every app instance that only needs to decrypt specific fields.
- Delete old keys immediately upon switching writers to a new key before re-encrypting historical data.
- Confuse "encrypting a key with another key stored in the same config file" with real key separation.

### 12.2. KMS, HSM, and Key Hierarchy

An envelope encryption design may use:

- **KEK (key-encryption key):** managed inside KMS/HSM, used to protect data keys.
- **DEK (data-encryption key):** application encryption key; scoped per record, tenant, or data epoch by design.
- **Encrypted DEK:** DEK wrapped under the KEK; stored alongside record metadata or in an appropriate key store.
- **Key ID/version:** identifies which KEK or DEK to use during decryption.

~~~mermaid
flowchart TD
    K[("KMS / KEK")] -->|wrap / unwrap per identity| D["DEK in service during use"]
    D -->|AEAD encrypt| C[("DB stores ciphertext")]
    K --> W[("DB/metadata stores wrapped DEK")]
    C --> R["Decrypt path"]
    W --> R
    R -->|KMS unwrap per permissions| K
~~~

This diagram shows the logical flow; real KMSs provide `GenerateDataKey`/`Encrypt`/`Decrypt` APIs or equivalents. Depending on SLOs and access controls, services either call KMS directly or cache data keys in memory with tight limits.

**Envelope encryption does not mean the database holds or sees plaintext DEKs.** When the app encrypts before JDBC and the DB sees only ciphertext, decryption privileges can stay separate from DB read privileges.

### 12.3. Least Privilege for Key Usage

Consider two services:

- Order Service may encrypt/decrypt specific order fields.
- Reporting Service needs only order counts per tenant and never needs to decrypt PII.

Do not grant decrypt rights to Reporting Service just because it `SELECT`s from the same database. Provide de-identified projections instead of handing raw ciphertexts and keys to every worker.

In multi-tenant apps, per-tenant keys or scoped keys can be considered, though key count, performance, and governance overhead grow. Derive tenant identity from a trusted security context, never from client-supplied fields.

### 12.4. Separating Key Availability from Data Availability

If the database is healthy while KMS is unreachable, the app can query ciphertexts yet **cannot decrypt**. Choose a policy: fail closed, queue work, rely on policy-approved cached data keys, or return temporary service errors.

Never fall back to serving plaintext from unprotected caches or backups. A security-breaking "fallback" can cause far worse damage than an outage.

### 12.5. Controlling Plaintext Key Lifetimes

Keys decrypted into memory should:

- Be restricted to authorized processes/instances.
- Stay out of logs, heap dumps, debug endpoints, and serialization.
- Have bounded cache TTLs and refresh policies.
- Use proper secret distribution and short-lived identities/roles.
- Trigger alerts on abnormal KMS access, policy edits, and decryption failures.

A single `Arrays.fill` cannot guarantee every copy of key bytes is wiped from JVM memory if libraries created copies; harden the runtime and restrict memory-read permissions.

## 13. Rotation: Three Distinct Operations

### 13.1. Rotating TLS Certificates

Goal: replace private keys/certificates or trust anchors for new connections. Typical steps:

1. Issue new certificate and verify SANs/hostnames.
2. Distribute new CA chains or trust anchors to clients before cutover when changing CAs.
3. Deploy server certificates.
4. Test new connections from every app/region/instance.
5. Monitor handshake failures; recycle old pooled connections per pool lifecycle.
6. Revoke old certificates after overlap windows and incident plans.

Swapping CA and server certificates simultaneously disconnects every client lacking the new trust anchor.

### 13.2. Rotating Field Encryption Keys

A workable workflow:

~~~text
key-v1: can decrypt existing data
key-v2: active for new encryptions
        |
        +-- New records -> keyId=v2
        +-- Old v1 records -> still decrypted via key-v1
        |
        v
Batch backfill re-encrypt v1 -> v2
        |
        v
Reconcile zero remaining v1 dependencies in scope
        |
        v
Disable key-v1 access per policy/retention
~~~

**Never delete `key-v1` as soon as `v2` goes live** if older rows, backups, or snapshots still depend on `v1` for restoration. Backups holding `v1`-encrypted data still need valid recovery access to that key version, or a tested safe rewrap/re-encryption strategy.

### 13.3. Rotating KEKs vs. Re-Encrypting Data with New DEKs

When envelope encryption supports rewrapping DEKs under a new KEK, you may avoid decrypting and re-encrypting every record payload. However, KEK rewrapping **does not neutralize a compromised DEK**. If a DEK is suspected compromised, generate a fresh DEK and re-encrypt affected data per incident response.

Distinguish clearly:

- **Alias switch:** pointer moves to a new key, while old ciphertexts still depend on old key versions.
- **KEK rotate/rewrap:** changes the key protecting DEKs.
- **DEK rotate/re-encrypt:** changes the key directly protecting record data.
- **Revocation:** removes key usage rights; renders dependent data undecryptable if done prematurely.

### 13.4. Idempotent Batch Re-Encryption

A batch re-encryption job reads the current `keyId`, decrypts, re-encrypts under the new key version, and runs `UPDATE` conditioned on `expectedVersion`/old `keyId`. If another writer updates the record concurrently, the `UPDATE` must fail or retry against the fresh row—never overwrite newer data with stale plaintext read earlier.

Use checkpoints and track scope:

~~~sql
SELECT secret_key_id, COUNT(*) AS rows_per_key
FROM customer_profiles
GROUP BY secret_key_id
ORDER BY secret_key_id;
~~~

Seeing old-key row counts drop to zero **in the live table** does not prove backups, archives, offline replicas, or event logs no longer depend on the old key. Rotation plans must cover retention windows and DR.

## 14. Protecting Backups, WAL, Replicas, and Recovery

Encrypting a database column does not automatically secure recovery components. For critical data, inspect the entire **write – replicate – store – restore** lifecycle.

### 14.1. WAL and Point-in-Time Recovery

PostgreSQL uses WAL for crash recovery and replication. When plaintext columns are written normally, WAL records contain change details needed for recovery; encrypting data files without protecting WAL archives is insufficient.

Questions to answer:

- Which volumes hold WAL? Are those volumes encrypted?
- Where are WAL archives shipped over TLS, and how are they stored?
- Who holds permissions to download WAL and backups?
- Does WAL retention align with RPO, restores, and data-deletion policies?
- If using app-level field encryption, do WAL and full backups contain only ciphertext for those fields, or does another path still write plaintext?

Never log paths containing credentials, tokens, or sensitive dumps in operational logs for debugging convenience.

### 14.2. Replication Needs Encryption on Both Ends

~~~text
Primary data volume: encrypted
      |
      | WAL streaming over TLS-verified connection
      v
Replica data volume: must also be protected
      |
      v
Replica snapshots/backups: protected separately
~~~

An encrypted primary does not guarantee replicas share the same policy. Adding standbys in managed services, cross-region DR, or staging restores creates new data locations. Check TLS endpoints, IAM, volume encryption, and service-account permissions at DR sites.

An encrypted replica **does not replace backups**: accidental deletes or bad writes replicate promptly. Historical backups and recovery drills are separate controls.

### 14.3. Restores Must Recover Both Data and Key Access

A valid restore test must prove:

1. Database restores cleanly to the required target point.
2. Application-encrypted rows retain valid `keyId` and envelopes.
3. `KeyProvider`/KMS in the restore environment holds **valid permissions** for needed key versions.
4. Historical records decrypt and pass tag and AAD verification per contract.
5. Recovery users/roles are not granted excessive permissions just to "make restore work".
6. Backups contain necessary key-version mapping metadata without accidentally embedding plaintext master keys.
7. TLS, auditing, and network policies are restored appropriately.

Two distinct outages exist: **database unrecoverable** and **database recovered yet data undecryptable due to lost keys**. Rehearse both scenarios.

### 14.4. Backup Encryption Can Use Separate Keys

Backup encryption keys need not match field-level or disk encryption keys. Separating keys shrinks blast radius while adding version-tracking and recovery governance work.

For CSV/PDF exports outside the DB, govern when plaintext files may be generated, who may download them, deletion deadlines, delivery channels, and whether application-level file encryption is required.

## 15. How Encryption, Hashing, Tokenization, and Masking Differ

| Technique | Can recover original plaintext? | Typical purpose | Caution |
|---|---|---|---|
| Symmetric encryption (AES-GCM) | Yes, with key | Protecting PII that must be read back | Nonce/key/tag/AAD and key lifecycle |
| Proper password hashing | No by design | Verifying passwords | Use Argon2id, scrypt, or bcrypt per policy and current libraries; unique salts, proper cost |
| HMAC / blind index | Not a decryption mechanism | Equality lookup or message authentication | Needs separate key; still leaks equality/frequency |
| Tokenization | Via vault by design | Reducing scope of real data handling | Vault and detokenize privileges are sensitive |
| Masking/redaction | Not intended for full recovery | Hiding data in UIs/logs | Does not replace encryption at rest |
| Base64/hex | Decodable without secrets | Binary encoding | Not encryption at all |
| Compression | Decompressible | Reducing size | Zero security guarantee |

### 15.1. Never Use AES to Store User Passwords

Systems typically need only to **verify** passwords, never recover original strings. Use dedicated password hashing designed to resist brute-force attacks with tuned resource cost.

Never substitute plain SHA-256 or reversible AES encryption for password hashing. When an external-system credential truly must be recovered (e.g., an API secret to call a third party), that is a secret-storage problem with access control, rotation, and KMS—not user password hashing.

### 15.2. Masking Does Not Remove Plaintext from the Database

An API returning `09*****123` does not mean the database column is encrypted. Masking changes only presentation. Anyone with `SELECT` on the source column still sees full data without authorization and encryption.

## 16. Encryption in Multi-Tenant Models and Sensitive Data

Multi-tenancy requires separating:

- **Data isolation:** Tenant A cannot read Tenant B's data.
- **Key isolation:** which tenant or service may use decryption keys for which dataset.
- **Operational isolation:** whether backups/restores/logs/caches/search separate tenant scopes.

App-level AEAD with `tenantId` in AAD catches cross-tenant ciphertext tampering at decryption time, yet **does not replace `WHERE tenant_id` queries or RLS**. An endpoint selecting both tenants before decrypting can still leak metadata or fail unexpectedly.

### 16.1. Application and Persistence Boundaries

~~~text
API request
   |
   +-- Authenticate principal
   +-- Authorize tenant, action, purpose
   |
   v
Application Service
   |
   +-- Fetch key for authorized identity / scope
   +-- Encrypt or decrypt targeted fields
   |
   v
Repository/DAO
   |
   +-- Parameterized SQL with tenant scope
   +-- Write ciphertext and metadata atomically
   +-- Enforce expectedVersion/concurrency
~~~

Never let controllers pass arbitrary `keyId`s to pick any key in KMS. Stored `keyId` metadata must be verified against the active data scope and identity. Letting an app decrypt every key under one broad role undermines separating DB readers from decryptors.

### 16.2. AAD, Record IDs, and Data Migration

If AAD binds `tenantId + customerId`, transferring record ownership from Tenant A to B or changing `customerId` cannot simply update the `tenant_id` column while keeping old ciphertext. Decryption will fail under the new AAD.

Define a formal migration workflow:

1. Read and verify the record in the old context.
2. Authorize the ownership transfer.
3. Re-encrypt with the new context's AAD/key policy and a fresh nonce.
4. Persist updated metadata/ciphertext and tenant/record mapping atomically where possible.
5. Test the new read path; reconcile and dispose of old records per retention.

Never disable AAD to make tenant transfers "easier"; that reopens cross-context ciphertext swapping.

### 16.3. Caches and Logs Are Bypass Paths

A service that decrypts DB data and caches a plaintext DTO in Redis may expose sensitive data in a store with broader access. Likewise, logging a Java record via `toString()` after decrypting creates durable plaintext copies in observability tools.

Define rules for:

- Which fields may be cached, in plaintext or ciphertext, and for how long?
- Who has read access to caches and traces?
- Do cache keys include tenant/actor/scope?
- When data or access is revoked, how do caches/invalidations respond?
- Can records be retrieved via search indexes bypassing Java authorization?

## 17. Migrating Plaintext to Ciphertext Without Downtime

Suppose a system has a plaintext `customer_phone` column and wants to introduce field-level encryption. This mirrors **data evolution** with backfills and mixed-version rollouts, not a single `ALTER COLUMN`.

### 17.1. Expand Schema

~~~sql
ALTER TABLE customer_profiles
ADD COLUMN phone_key_id text,
ADD COLUMN phone_nonce bytea,
ADD COLUMN phone_ciphertext bytea;
~~~

Temporarily retain the plaintext `phone` column during transition if compatibility requires. Because **two representations coexist** during this window, risk exposure increases—tightly bound duration, privileges, and logging.

### 17.2. Deploy Compatible Writers

During transition, new writers may write both legacy plaintext and new ciphertext in the same transaction per rollout policy; or use a separate phase switching all new writers to encrypted-only once readers are ready. Inventory every API, batch job, consumer, and admin tool so no legacy writer omits ciphertext.

**Do not expect PostgreSQL triggers to perform app-level encryption using keys the DB must never know.** If keeping decryption keys away from the DB is the goal, backfills and writers must run in app/worker processes holding proper key access.

### 17.3. Batch Backfill Without Holding Stale Plaintext Long

~~~text
Select N records missing ciphertext
    |
    +-- Read plaintext in protected DB/Java scope
    +-- Encrypt with active key, fresh nonce, proper AAD
    +-- UPDATE ciphertext with expectedVersion/current-state guard
    +-- COMMIT batch
    +-- Save checkpoint for idempotent replay
    +-- Track error/tag/NULL/mismatch counts
~~~

If a worker reads plaintext and waits long before `UPDATE`, another writer may update the phone number meanwhile. Backfills must guard with `expectedVersion` or compare against current source values and retry on conflicts—never overwriting newer writes with stale ciphertext.

Avoid storing plaintext inside job checkpoints, logs, or queues. Jobs can resume by record ID and status without writing customer phone numbers into job files.

### 17.4. Pre-Cutover Reconciliation

Checks:

- Every record in scope has valid `keyId`, nonce, and ciphertext.
- Decrypting ciphertext with the right AAD/key matches source plaintext within a consistent snapshot.
- No writers omit ciphertext or use wrong key versions.
- Accounts without decrypt privileges see only ciphertext even when `SELECT`ing the table.
- New app read paths, search, exports, caches, and APIs no longer depend on the legacy column.
- Encrypted backups restore cleanly with required key versions.
- Decryption failure rates, KMS latency, and query latency stay within SLOs.

Full reconciliation can incur substantial KMS calls; use batching/canaries and concurrency caps. Sampling alone cannot prove 100% correctness if strict guarantees are required; design bounded full checks.

### 17.5. Contract and Remove Legacy Plaintext

After switching readers/writers, do not immediately `DROP` the plaintext column just because the new version deployed. Ensure:

- An observation window with proof of stable new reads/writes.
- Feasible rollback/forward-fix plans if decryption or KMS errors surface.
- Inventory of old logs, exports, snapshots, and backups still holding plaintext.
- Clear retention/deletion policies and access controls on historical backups.
- Recognition that `DROP` does not instantly physically erase old bytes from storage/WAL/snapshots.

If your threat model demands purging historical plaintext traces, maintain runbooks for retention, re-encryption/secure deletion, and infrastructure-specific copy controls—not just an `ALTER TABLE`.

## 18. Security Testing Under Failure Scenarios

Testing a single happy-path connection or encrypt/decrypt round trip is insufficient. A secure system must **reject misconfigurations** and recover safely when dependencies fail.

### 18.1. TLS/JDBC Tests

| Scenario | Expectation |
|---|---|
| Server with trusted CA cert and matching hostname | `verify-full` connection succeeds |
| Server with valid cert yet mismatched hostname | Connection fails |
| Server cert signed by CA outside configured trust anchor | Connection fails |
| Expired or not-yet-valid certificate | Connection fails |
| Server lacks TLS under mandatory policy | No fallback to non-TLS |
| Proxy terminates TLS and forwards unapproved plaintext hop | Architecture review detects and blocks |
| CA/server cert rotated | New connections verified; pool recycles cleanly |
| One instance missing CA truststore | Readiness/health check catches it, stays out of traffic |
| mTLS client missing valid client certificate | Connection rejected per policy |
| Correct password yet invalid server certificate | Still rejected |

Use a dedicated integration environment with PostgreSQL and test certificates. Never commit production certificates or reuse production private keys in unit tests.

### 18.2. Data-at-Rest Tests

- Write a profile with distinctive sensitive test data and verify the DB stores only ciphertext in target columns.
- Check backups, exports, logs, and caches to ensure plaintext never leaks outside approved sinks.
- Verify components without decrypt rights can query needed metadata without recovering plaintext.
- Swap ciphertexts across tenants, customer IDs, or fields to confirm AAD checks fail decryption.
- Flip one byte in ciphertext/tag to verify errors rather than silent garbage output.
- Test `key-v1`/`key-v2` coexistence during migration windows.
- Restore an old backup with its historical key version and verify authorized decryption succeeds.
- Simulate KMS outage: API handles temporary failure cleanly without falling back to unprotected plaintext sources.
- Measure memory/latency across batch encryptions, ensuring KMS waits never hold DB transactions and exhaust pools.
- Test rotation/re-encryption under concurrent writes so stale plaintexts never overwrite newer updates.

### 18.3. Key-Provisioning and Partial-Write Tests

~~~text
T1: reads profile version 7, decrypts with key-v1
T2: updates profile to version 8, writes new ciphertext
T1: re-encrypts stale read under key-v2
T1: UPDATE WHERE version=7 -> 0 rows
T1: reloads version 8, re-encrypts fresh data properly
~~~

If a rotation job updates solely by ID without `expectedVersion`, it overwrites T2's valid update. That is a **concurrency/persistence** bug, not an AES bug.

`keyId`/nonce/ciphertext columns must commit atomically. If encryption succeeds yet SQL `UPDATE` fails, never report success. If `COMMIT` loses its ACK, inspect state by ID/version or replay idempotently without creating duplicate business records.

### 18.4. Observability and Metrics Without Logging Secrets

| Metric or event | Purpose |
|---|---|
| TLS handshake failures by type | Catch CA, cert, DNS, and policy issues |
| Certificate expiry window | Rotate proactively before expiration |
| Current/legacy key usage | Track records still tied to old keys |
| KMS latency and error rate | Measure impact on API p95/p99 |
| Decrypt/auth-tag failures | Alert on corruption, wrong keys, or tampering |
| Re-encryption backlog and mismatches | Track migration progress |
| Backup restore success with historical keys | Verify real DR capability |
| Log/export data-leakage scans | Catch unauthorized plaintext sinks |
| IAM/key policy changes | Audit access-control changes |
| DB query/pool latency | Spot performance impact from encryption and routing |

Never put plaintext, key bytes, sensitive tokens, or raw ciphertexts into high-cardinality metric labels. Use correlation IDs, key versions, error categories, and safe metadata for investigations.

## 19. Case Study: Customer Profiles in an Order Service

### 19.1. Context

An ordering system has:

- Java Spring Boot handling customer profiles, shipping addresses, and orders.
- PostgreSQL primary + read replica.
- Redis serving select read projections.
- Backups using snapshots and WAL archives.
- Object storage holding approved exported reports.
- KMS governing application key usage.

Goal: reduce exposure of sensitive fields if PostgreSQL dumps or read-only `SELECT` accounts are compromised, while preserving lookups by `orderId` and `tenantId`.

### 19.2. Proposed Design

~~~mermaid
flowchart TD
    A["HTTPS API request"] --> B["Spring Service"]
    B --> C["Tenant authorization"]
    C --> D["AES-GCM encrypt PII with AAD"]
    D --> E["JDBC TLS verify-full"]
    E --> F[("PostgreSQL ciphertext + metadata")]
    B --> K["KMS via service identity"]
    F --> R[("Replica with encryption + TLS")]
    F --> Q["Encrypted backup + WAL archive"]
    B --> O["Minimal-data DTO"]
    O --> X["Cache/logs hold only approved content"]
~~~

Decisions:

1. HTTPS from clients to gateway and TLS/mTLS across internal hops as needed.
2. PgJDBC `verify-full` targeting the real DB endpoint and CA.
3. Infrastructure volume encryption across primary, replicas, snapshots, and backups.
4. Sensitive fields like addresses/contacts encrypted via AES-GCM in Java before JDBC when threat model requires.
5. Ciphertexts store key version, nonce, tag, and AAD binding tenant/customer/field.
6. `orderId`, `tenantId`, and business statuses stay unencrypted at field level when needed for querying/indexing under proper access controls.
7. Caches/read models never store plaintext PII beyond approved display fields.
8. KMS decrypt rights granted strictly to required services/use cases, withheld from reporting workers.
9. Re-encryption jobs and backup restores tested before rotating/deleting old key versions.
10. SQL grants, RLS where appropriate, transactions, and optimistic concurrency remain protected independently.

### 19.3. Decision Table

| Situation | What not to assume | Right action |
|---|---|---|
| TLS enabled Java to DB | Every hop uses TLS | Verify gateway, replica, broker, and backup paths |
| Volumes are encrypted | DB users cannot read plaintext | Enforce privileges and consider app-level field encryption |
| Read-only DB account leaks | All PII is immediately exposed if fields are encrypted with separate keys | Assess DB/metadata scope and verify key separation |
| KMS times out | DB lost data | Classify key/decrypt failures and fail closed |
| Backup restore completes | All fields decrypt cleanly | Test key versions, AAD, and decryption post-restore |
| Same field re-encrypted on same record | Ciphertext must match | Randomized AEAD produces fresh nonce/ciphertext |
| App changes `customerId` | Old ciphertext remains valid | Re-encrypt if AAD binds the old ID |
| Key alias updated | All backups are safe under new key | Verify key wrapping and historical dependencies |

## 20. Self-Check Exercises

### A. TLS Without Hostname Verification

Java connects using `sslmode=require` and succeeds. DNS is hijacked to an attacker's rogue server with its own certificate.

**Question:** Why is channel encryption alone insufficient, and how should it be fixed?

**Hint:** The client did not fully verify server identity. Use `verify-full` with the proper trust anchor and hostname; test that wrong certificates are rejected.

### B. Encrypted Volume Yet Compromised DB Account

PostgreSQL disks use cloud KMS encryption. An application account with table-wide `SELECT` privileges leaks.

**Question:** Does disk encryption stop reading records while the DB is running?

**Hint:** No. The DB reads plaintext after storage decryption. Enforce credential security, least privilege, query authorization, monitoring, and optionally field-level encryption with key separation.

### C. Same IV Across Every Record

A developer fixes the AES-GCM nonce so encrypted outputs are deterministic and easy to test.

**Question:** What is the danger?

**Hint:** Reusing nonces under one key breaks GCM security. Generate fresh nonces per operation and test round trips rather than hardcoding IVs.

### D. Valid Ciphertext Moved to Another Tenant

An attacker copies ciphertext + tag from Tenant A into a Tenant B record sharing the same encryption key.

**Question:** What detects this?

**Hint:** AAD binding `tenantId`, `recordId`, and `fieldName`; decrypting with Tenant B's AAD fails the tag check. Tenant-scoped SQL and authorization remain mandatory.

### E. Rotating Keys and Deleting the Old Key Immediately

All new writes use `key-v2`, while 30% of rows and last week's backups still use `key-v1`. An engineer deletes `key-v1`.

**Question:** What happens?

**Hint:** Historical rows become undecryptable and restores can fail. Retain read access to old key versions until migration/retention ends and test DR.

### F. Field Encryption and Email Lookup

Emails use randomized AES-GCM. The team tries looking up users by re-encrypting the login email and matching ciphertexts.

**Question:** Why does this fail?

**Hint:** Fresh nonces yield different ciphertexts. Use an appropriate indexing/lookup design such as a risk-evaluated keyed blind index or ID lookup; never drop random nonces.

### G. User Passwords

A team needs login password verification without needing plaintext recovery, yet plans to encrypt passwords with AES-GCM for "strong encryption".

**Question:** Is there a better choice?

**Hint:** Dedicated password hashing such as Argon2id/scrypt/bcrypt with salts and tuned cost parameters; never store reversible passwords unnecessarily.

### H. Database Restored Yet Unreadable

A database restores to staging from an old snapshot, yet the service lacks permissions or the key version to decrypt historical records.

**Question:** Can the restore be considered fully successful?

**Hint:** No. Verify key lifecycles, KMS policies, and sample decryption/invariants post-restore.

### I. Migrating Plaintext to Ciphertext

Backfill reads phone number version 3; a concurrent writer updates it to version 4; backfill still `UPDATE`s ciphertext computed from version 3.

**Question:** How do you prevent overwriting newer data?

**Hint:** Condition `UPDATE` on `expectedVersion` or current source match, retry against fresh data, and ensure rollout writers honor the contract.

### J. TLS Only at the Gateway

Browsers use HTTPS, yet the gateway calls Java over HTTP on an internal network; Java calls PostgreSQL over TLS.

**Question:** Can you claim data is encrypted across the entire transit path?

**Hint:** No. Assess the gateway–Java hop, apply TLS/mTLS at boundaries, and document termination points.

## 21. Persistence Encryption Design Checklist

- [ ] Maintain a data flow map, classification, and threat model per field and hop.
- [ ] Know everywhere plaintext appears across Java, DB, proxies, caches, logs, and backups.
- [ ] PostgreSQL JDBC enforces TLS per policy, verifying CA and hostname against server impersonation.
- [ ] Never disable certificate verification to fix connection errors; test fail-closed behavior.
- [ ] Inspect all relevant hops, not just API ingress or JDBC.
- [ ] Server/CA/client certificates have owners, rotation lifecycles, and expiry alerts.
- [ ] Connection pools are tested across cert/CA rotations; zero hardcoded secrets in source.
- [ ] Primary, replicas, data files, WAL, temp, backups, snapshots, and exports have explicit encryption-at-rest policies.
- [ ] Verified encryption capabilities/limits on the exact DB product/version deployed.
- [ ] Do not confuse volume/TDE encryption with preventing DB users from `SELECT`ing plaintext.
- [ ] For field encryption, use supported AEAD; never reuse nonces under the same key.
- [ ] Persist ciphertext alongside `keyId`, nonce, tag, and format version under one contract.
- [ ] Encode AAD unambiguously, binding tenant/record/field as required.
- [ ] Field encryption preserves required queries/indexes/`UNIQUE` via verified alternatives.
- [ ] Encryption, HMAC/index, and backup keys have separated permissions, scopes, and lifecycles.
- [ ] KMS/HSM policies enforce least privilege, auditing, rotation, and DR readiness.
- [ ] Never delete old keys while live ciphertexts or valid backups still depend on them.
- [ ] Plaintext → ciphertext migrations include writer compatibility, idempotent backfills, and reconciliation.
- [ ] Data retention, log/trace redaction, and cache scoping prevent plaintext leaks via side paths.
- [ ] User passwords use proper password hashing, never reversible AES unnecessarily.
- [ ] Integration tests cover bad certs/hostnames, tampered AEAD tags, KMS outages, and backup restores.
- [ ] Authorization, tenant isolation, parameterized SQL, transactions, and idempotency remain protected independently.
- [ ] Metrics track TLS handshakes, key usage, decryption failures, rotation progress, and restore success.

## 22. Conclusion

**Encryption in transit** protects bytes moving across each connection; **encryption at rest** protects records on storage media within designed key scopes and boundaries. Neither replaces the other, nor do they replace authentication, authorization, or persistence correctness.

For Java and PostgreSQL, a sound architecture starts with fully verified TLS, storage/backup encryption, least-privilege roles, secret management, and tested recovery. Add application-layer encryption only where the threat model calls for it, pairing AEAD, nonces, AAD, key versioning, and clear query/rotation strategies.

The hallmark of a secure design is not merely "encryption is enabled", but that **operators can prove data is protected across required hops and copies, systems reject weak configs, keys follow controlled lifecycles, and data remains recoverable during incidents**.
