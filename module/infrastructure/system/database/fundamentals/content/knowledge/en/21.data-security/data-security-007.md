# Encryption in Transit, Encryption at Rest, and Protection Boundaries

A customer-profile management application connects to a database over a network. If an attacker eavesdrops on the wire, they can read exchanged data if the connection is unencrypted. If a server or disk is lost, data stored on the device can be accessed if unprotected. Therefore, the system needs **encryption in transit** and **encryption at rest**.

These two mechanisms protect data in different states. Encryption in transit protects data moving between the application, DBMS, replicas, and other services. Encryption at rest protects data residing on devices, volumes, snapshots, or backups. Both require **key management**, proper configuration, and coordination with authentication, authorization, monitoring, and recovery procedures.

This lesson belongs to the **Data Security** chapter of the **DATABASE_FUNDAMENTALS** module, connecting DBMS fundamentals, storage, transactions, accounts, concurrency, and data operations. Technical examples use PostgreSQL; specific TDE, volume encryption, and key management mechanics depend on the operating system, service provider, and version.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish encryption in transit from encryption at rest, and identify where data is encrypted and decrypted.
2. Explain how TLS protects application–DBMS connections and how server identity is verified.
3. Configure PostgreSQL to require TCP connections over TLS and verify connections with `sslmode=verify-full`.
4. Compare encryption at the volume/disk, database/TDE, column, and application layers.
5. Identify data copies that require protection: data files, WAL, temporary files, backups, snapshots, replicas, exports, and logs.
6. Describe the roles of KMS, KEK, DEK, envelope encryption, and key-rotation workflows.
7. Distinguish reversible encryption from one-way password hashing.
8. State the limits of encryption and build a verification checklist aligned with a threat model.

## 2. Two Data States That Require Protection

A database system handles data across multiple states:

- **Data in transit:** data moving across a network between clients, DBMS, replicas, backup services, or other applications.
- **Data at rest:** data written to storage media, such as data files, WAL, snapshots, backups, or dumps.
- **Data in use:** data actively being processed in memory by the DBMS or application, such as after decryption for filtering, computation, or display.

```mermaid
flowchart LR
    A["Application"] -->|"TLS: encryption in transit"| B["DBMS"]
    B -->|"Decrypt for processing"| C["Memory / buffers"]
    C -->|"Write to storage"| D["Data files / WAL"]
    D -->|"Volume or storage encryption"| E["Disk / snapshot / backup"]
    B -->|"TLS replication"| F["Standby / replica"]
```

TLS protects the transport channel up to the TLS termination point. Encryption at rest protects data residing on devices or storage services within its configured scope. When the DBMS needs to process queries, data must be decrypted at some point; therefore, these two mechanisms **do not automatically keep data encrypted everywhere at all times**.

### 2.1. Example Across a Record's Lifecycle

A customer submits a delivery address:

1. The application sends the address over a TLS connection to the DBMS.
2. The DBMS receives and decrypts the data within its processing workflow.
3. The DBMS writes the data into heap pages and generates WAL per engine mechanics.
4. Storage encryption protects the pages while they reside on an encrypted volume or device.
5. A backup job reads the data and writes a copy to a backup store; the backup must be encrypted separately or protected by storage encryption at the destination.
6. During restore, the system needs key access to decrypt storage/backups before the DBMS can use the data.

Enabling only TLS does not automatically encrypt backups. Enabling only disk encryption leaves network traffic vulnerable to eavesdropping if connections do not use TLS.

## 3. Encryption in Transit

### 3.1. What Does TLS Protect?

**TLS (Transport Layer Security)** establishes an encrypted channel between two endpoints. In an application–PostgreSQL connection, TLS can provide:

- **Confidentiality:** eavesdroppers on the wire cannot directly read SQL text, query results, and credentials transmitted inside the TLS session.
- **Integrity:** data tampered with in transit is detected by TLS integrity checks.
- **Server authentication:** the client inspects the digital certificate to confirm it is connecting to a server with the expected identity, provided certificate and hostname verification are configured properly.
- **Client certificate authentication (optional):** clients can be required to present a matching certificate alongside or instead of other DB authentication methods per policy.

TLS does not replace PostgreSQL authentication. Users still need valid credentials or an allowed client authentication method in `pg_hba.conf`.

### 3.2. High-Level Handshake

```mermaid
sequenceDiagram
    participant C as Client
    participant S as PostgreSQL
    C->>S: Request TLS connection
    S-->>C: Server certificate and TLS parameters
    C->>C: Verify CA, validity period, hostname/SAN
    C->>S: Complete handshake and establish session keys
    C->>S: SQL and data inside encrypted channel
    S-->>C: Query results inside encrypted channel
```

The diagram shows the high-level flow only. Modern TLS negotiates algorithms and session keys during the handshake; application data is then protected with authenticated symmetric encryption. Do not design custom encryption protocols or hand-pick cryptographic primitives inside applications when TLS libraries and server configurations already provide standard mechanisms.

### 3.3. Digital Certificates and Hostnames

A server certificate must:

- Be signed by a CA trusted by the client, or an internal CA distributed securely.
- Be valid, unexpired, and unrevoked per verification policy.
- Include a Subject Alternative Name (SAN) matching the hostname the client connects to.
- Have its corresponding private key protected on the server.

If the application connects to `db.example.internal`, the certificate must include that DNS name in its SAN. Encrypting a connection without verifying server identity can allow clients to be tricked into connecting to an impostor server.

## 4. PostgreSQL: Enabling TLS on the Server

PostgreSQL supports TLS for TCP connections when the server is configured with a valid certificate and private key.

### 4.1. Illustrative Server Configuration

In `postgresql.conf`, the corresponding configuration may include:

```conf
ssl = on
ssl_cert_file = 'server.crt'
ssl_key_file = 'server.key'
ssl_min_protocol_version = 'TLSv1.2'
```

The paths above are examples relative to the PostgreSQL configuration directory. Place certificates and private keys in the proper locations with proper permissions following your organization's certificate-management process.

On Unix systems, the private key must generally be owned by the account running PostgreSQL and unreadable by group/others (typically `0600` permissions). On Windows, configure ACLs restricting private-key read access to the service account and authorized administrators.

Do not put private keys into Git, shared images, public directories, or logs. Public certificates can be distributed to clients; private keys must be protected separately.

### 4.2. Restricting Unencrypted Connections in pg_hba.conf

Example policy for an application network:

```conf
# TLS TCP connections allowed via SCRAM
hostssl  appdb  app_user  10.20.0.0/16  scram-sha-256

# Same source and database without TLS are rejected
hostnossl appdb app_user 10.20.0.0/16 reject
```

PostgreSQL evaluates lines in `pg_hba.conf` in order and uses the first matching line. Place non-TLS rejection rules before broader `host` rules that could otherwise allow the connection. Audit the entire active policy, including IPv4, IPv6, replication, and other roles/databases.

`hostssl` applies to TCP connections using TLS. Local connections over Unix-domain sockets (or named pipes on Windows) are not TCP TLS; protect them via OS permissions and separate `local` rules.

### 4.3. Client Authentication and TLS Are Two Separate Layers

In the example, `scram-sha-256` is the PostgreSQL user authentication method. TLS protects transport and authenticates server identity when the client checks the certificate. Client certificates can be added if the system needs TLS-layer client authentication.

Do not interpret `hostssl` as "anyone with TLS gets access." The client must still pass authentication rules and SQL authorization.

## 5. PostgreSQL Client: Verifying the Server with verify-full

For `libpq` and tools built on `libpq`, `sslmode` controls how the client uses TLS.

| sslmode | General Behavior | Recommendation |
|---|---|---|
| `disable` | Does not use TLS | Unsuitable for network connections requiring security |
| `allow` / `prefer` | May connect without TLS depending on negotiation | Do not use as an enforced TLS policy |
| `require` | Requires TLS, but does not verify hostname like `verify-full` | Encrypts transit, but does not fully verify server identity |
| `verify-ca` | Requires TLS and verifies certificate chain against trusted CA | Verifies CA, but does not check full hostname |
| `verify-full` | Requires TLS, verifies CA and hostname | Appropriate choice for clients needing server authentication |

### 5.1. Illustrative Connection String

```text
postgresql://app_user@db.example.internal:5432/appdb
  ?sslmode=verify-full
  &sslrootcert=/etc/myapp/certs/root-ca.crt
```

This is a sample connection string without a password. Applications should obtain credentials from a secret manager or suitable secrets-management system, never embedding passwords into source code or logged URLs.

The CA path must point to a securely distributed trusted CA. The hostname in the URL must match a SAN on the server certificate. If verification fails, the client should refuse to connect rather than falling back to an unverified mode.

### 5.2. Why Not Just Use require?

`sslmode=require` enforces an encrypted connection, but does not provide the same level of server identity verification as `verify-full`. If DNS, routing, or the network environment is manipulated, the client must be able to detect a certificate that does not represent the expected hostname.

Therefore, in operations, validate the DB endpoint, configure the right CA and hostname, and use `verify-full`.

## 6. Inspecting TLS Connections in PostgreSQL

### 6.1. Checking Server Configuration

```sql
SHOW ssl;
SHOW ssl_min_protocol_version;
```

`ssl = on` indicates the server is configured to support TLS; it does not prove every client is connecting with TLS. Check individual session status.

### 6.2. Viewing TLS Status of Sessions

```sql
SELECT
    a.pid,
    a.usename,
    a.application_name,
    a.client_addr,
    s.ssl,
    s.version,
    s.cipher
FROM pg_stat_activity AS a
JOIN pg_stat_ssl AS s USING (pid)
WHERE a.backend_type = 'client backend'
ORDER BY a.pid;
```

Columns typically show whether each session uses SSL/TLS, the protocol version, and the negotiated cipher. Visibility of some columns may depend on user privileges and PostgreSQL version.

### 6.3. Checking from psql

After connecting with a client configured with `sslmode=verify-full`, the following command displays connection details:

```text
\conninfo
```

Verify that the connection uses SSL and that certificate/hostname validation succeeded. Seeing `ssl = on` on the server alone is not enough.

## 7. Encryption at Rest

Encryption at rest protects data while it resides on storage media. There are multiple implementation layers, each with its own scope and trade-offs.

### 7.1. Disk or Volume Encryption

The operating system, storage device, or cloud provider can encrypt an entire volume/disk. Implementations may use OS disk-encryption technology or cloud-provider-managed volume encryption.

Advantages:

- Protects multiple file types together without modifying individual SQL queries.
- Usually has minimal impact on applications and data models.
- Can cover data files, WAL, and temporary files if all reside on encrypted volumes.

Limitations:

- Once a volume is mounted and the system is running, the DBMS reads plaintext data through the OS.
- If a running server is compromised, volume encryption does not stop an authorized user from reading data via the DBMS.
- Confirm that WAL, tablespaces, temp, backups, snapshots, and replicas are all within scope or encrypted separately.
- Volume-unlock keys must be managed; losing keys or KMS access can block startup and recovery.

### 7.2. Database-Layer Encryption (TDE)

**Transparent Data Encryption (TDE)** encrypts data at the DBMS storage layer, usually transparently to SQL statements and applications. When the DBMS reads a page, it decrypts it for processing; when writing a page, it encrypts it before persisting.

TDE scope depends on product and deployment:

- May cover data files and potentially logs/backups depending on product design.
- May integrate with KMS or a dedicated key-management mechanism.
- Not every DBMS or distribution provides the same feature set.

Do not assume community PostgreSQL has a universal built-in TDE switch covering all cluster files. For PostgreSQL, consult documentation for your exact version, distribution, extensions, or managed service. Where suitable TDE is unavailable, volume and backup encryption are common options.

### 7.3. Column-Level or Application-Level Encryption

Certain sensitive data may require dedicated encryption, such as national IDs, financial details, or special personal data.

Two common approaches:

- **Application-level encryption:** the application encrypts data before sending it to the DBMS and decrypts it after reading.
- **Column-level encryption:** only specific columns or fields are encrypted via appropriate features/extensions; keys must be managed securely.

Advantages:

- Reduces the scope of plaintext accessible to certain DBMS roles.
- Allows different key policies for different data classes.
- Can protect dumps or copies containing ciphertext if keys are not included alongside them.

Trade-offs:

- Applications must manage encryption, decryption, key errors, and key rotation.
- Search, sorting, `JOIN`, or indexing on ciphertext is restricted.
- Deterministic encryption can reveal whether two values are identical; randomized encryption generally does not support direct equality comparisons.
- If keys are sent to the DBMS for an extension to decrypt, users with sufficiently high server privileges may access plaintext or keys during processing.

Never invent encryption algorithms. Use vetted cryptographic libraries and authenticated encryption modes (AEAD) per platform security guidance.

## 8. What Counts as "Data at Rest"?

Encrypting only the main data directory may be insufficient. A DBMS system has many copies and auxiliary files holding sensitive data.

| Component | Why It Needs Protection |
|---|---|
| Heap/table files | Store business records |
| Index files | Can expose keys, identifiers, or indexed values |
| WAL / transaction logs | Contain details to replay changes; may hold sensitive data |
| Temporary files | Sorts/hashes/queries may spill data to disk |
| Other tablespaces | May reside on separate volumes |
| Physical backups | Can contain complete data and required logs |
| Logical dumps/exports | Can contain plaintext data in export format |
| Volume/VM snapshots | Can copy entire storage state |
| Replicas/standbys | Store another copy of system data |
| Application/audit logs | May inadvertently record SQL, parameters, or personal data |
| Temp and swap files | May persist contents processed in memory |

### 8.1. WAL and Backups

WAL must be protected because it can contain enough information to reconstruct data changes. If WAL archives are shipped to object storage, encrypt both transport and stored objects, and restrict read/delete permissions.

Backups need their own encryption policy or storage on a service/volume with verified encryption at rest. Do not assume a backup inherits primary-disk encryption when exported to another system.

### 8.2. Replicas and Failover

Network replication requires TLS if data crosses untrusted networks. Standby storage also needs encryption at rest; primary volume encryption does not automatically protect replica volumes.

Whether using synchronous or asynchronous replication, data is shipped per the respective mechanism, yet confidentiality must still be configured separately for both the transport channel and storage destinations.

## 9. Encryption Key Management

Encryption is meaningful only when keys are protected and available when needed. **Losing keys can make data unrecoverable**, even if all backup files remain intact.

### 9.1. DEK and KEK

- **DEK (Data Encryption Key):** key used to encrypt actual data.
- **KEK (Key Encryption Key):** key used to encrypt or wrap the DEK.
- **KMS (Key Management Service):** service managing key lifecycles, access permissions, auditing, and rotation.

A common model is **envelope encryption**:

```mermaid
flowchart TD
    A["Application / service"] --> B["Generate or obtain DEK"]
    B --> C["Encrypt data with DEK"]
    B --> D["KMS protects DEK using KEK"]
    C --> E["Ciphertext stored in DB / object storage"]
    D --> F["Wrapped DEK stored with metadata"]
    E --> G["On read: obtain permission to decrypt DEK"]
    F --> G
    G --> H["KMS unwraps DEK"]
    H --> I["Decrypt data per authorization"]
```

A DEK can apply to an object, a record, or a data group depending on design. The KEK is normally held inside a KMS/HSM or controlled key-management system; never store a plaintext KEK next to ciphertext.

### 9.2. Separating Data Access from Key Access

Separate duties:

- DBAs manage schemas, backups, and DBMS operations.
- Applications have read/write access to required tables.
- A security team or dedicated service manages keys.
- Decryption permissions for sensitive data are granted separately per business need.

If one account can read all ciphertext and also fetch all decryption keys, column encryption may not provide the expected security boundary.

### 9.3. Key Rotation

Key rotation can include:

1. Creating a new KEK in KMS.
2. Rewrapping existing DEKs under the new KEK if supported by the design.
3. Updating metadata and access permissions.
4. Verifying decryption of both new and historical data.
5. Disabling the old KEK only after confirming all required backups, replicas, and archives no longer depend on it.

If a DEK itself is replaced, data encrypted with the old DEK may need to be decrypted and re-encrypted. Rotation plans must account for duration, load, consistency, and rollback capability.

### 9.4. Key Backups and Recoverability

Keys require separate backup/recovery procedures, controlled access, and auditing. Test restoring an encrypted backup in an isolated environment to verify:

- The backup is intact.
- The correct key version is accessible.
- KMS or the key-recovery mechanism works.
- Decryption permissions are granted to the right roles.
- The system recovers data within the required RTO.

Do not check only that "KMS is up"; test the real recovery path using data encrypted across different key eras.

## 10. Encryption Is Not Password Hashing

Login passwords should **not be stored using reversible encryption**. The system needs to verify that a user entered the right password, not retrieve the original password.

| Technique | Recovers Original Data? | Purpose |
|---|---|---|
| Symmetric encryption | Yes, with the key | Protect data that must be read back |
| Asymmetric encryption | Decryptable with matching key | Data exchange, signatures, and public-key workflows |
| Dedicated password hash | No | Store password-verification values |
| General hash like bare SHA-256 | No, yet too fast for password storage | Should not be used alone to store user passwords |

For passwords, use a specialized algorithm with salt and tunable computational cost, such as Argon2id, scrypt, bcrypt, or PBKDF2 per platform requirements and current policy. Never invent hash algorithms.

Hashing does not protect data that must be read back, such as addresses or transaction details. Those require encryption if the threat model calls for it.

## 11. What Encryption Protects—and What It Does Not

### 11.1. Encryption in Transit Protects

- Makes it difficult for network eavesdroppers to read session contents.
- Detects tampering of data in transit.
- Lets clients verify the server if certificate chains and hostnames are properly checked.

**Does not automatically protect against:**

- Compromised client or server endpoints.
- Decrypted data in memory or displayed on screens.
- Legitimate users with overly broad query privileges.
- Connections from an application to a proxy if that leg lacks TLS.
- Network metadata such as timing, packet sizes, and traffic frequency.

### 11.2. Encryption at Rest Protects

- Lost disks, volumes, devices, or snapshots while keys remain locked.
- Unauthorized access to backups or object storage if ciphertext and keys are managed separately.
- Certain device-reclamation or storage-decommissioning scenarios.

**Does not automatically protect against:**

- A running server with mounted volumes.
- DBAs or processes permitted to read plaintext through the DBMS.
- A compromised application authorized to read data.
- SQL injection executing under an authorized role.
- Insiders granted overly broad privileges.
- Authorized but business-erroneous deletes or modifications.

### 11.3. TLS Termination at a Proxy

If TLS terminates at a load balancer, service mesh, or connection proxy, data may be decrypted at the proxy before forwarding to the DBMS. If the proxy–DBMS segment traverses a network needing protection without its own TLS, data can be exposed on that segment.

Diagram every connection hop and identify where TLS terminates, where data is decrypted, and where re-encryption is needed.

### 11.4. Encryption Does Not Replace Access Control

A user granted `SELECT` on an entire table can still read data through the DBMS. TLS protects only the wire; volume encryption protects only unlocked/unmounted devices. Combine with:

- Roles and least privilege.
- Row-level security or column-level privileges where appropriate.
- Strong authentication and secret management.
- Auditing of sensitive data access.
- Network segmentation and endpoint protection.
- Patching, backups, monitoring, and incident response.

## 12. Example PostgreSQL Data-Protection Architecture

A reference architecture for an internal application:

```mermaid
flowchart TB
    U["User"] --> A["Application"]
    A -->|"TLS verify-full"| P["PostgreSQL Primary"]
    P -->|"TLS replication"| R["Standby"]
    P --> W["WAL archive"]
    P --> D["Encrypted volume: data + WAL + temp"]
    R --> RD["Encrypted volume: replica"]
    W --> B["Encrypted backup/object storage"]
    K["KMS / key policy / audit"] --> D
    K --> RD
    K --> B
```

This is a high-level diagram. If using TDE or column encryption, include the corresponding key boundaries. KMS does not necessarily encrypt individual pages directly; it may protect volume keys or DEKs depending on deployment architecture.

### 12.1. Connection Checklist

- Server has `ssl = on`.
- Server certificate is valid with SAN matching hostname.
- Private key read permissions are protected.
- `pg_hba.conf` has appropriate `hostssl` rules and no broad rules allowing fallback to non-TLS connections.
- Clients use trusted CAs and `sslmode=verify-full`.
- All network hops requiring protection, including replication and backup transfers, use TLS or an equivalent secure channel.
- Connections verified via `pg_stat_ssl` or client tools.

### 12.2. Data-at-Rest Checklist

- Data files and tablespaces are encrypted.
- WAL and WAL archives are encrypted.
- Temporary files and spill areas are protected.
- Physical backups, logical dumps, snapshots, and object storage have dedicated encryption or verified storage encryption.
- Replicas/standbys and spare media have encryption at rest.
- Logs and exports contain no unnecessary sensitive data; where present, they are properly protected.
- Keys reside in KMS/HSM or a managed secret store with auditing and least privilege.
- Key rotation and key-recovery workflows have been tested.

### 12.3. Verification Checklist

1. Test valid TLS connections with matching hostname and CA.
2. Test mismatched hostname or untrusted CA; the client must reject the connection.
3. Confirm application sessions use TLS via `pg_stat_ssl`.
4. Verify all volumes, backups, and WAL archives via storage management tools.
5. Restore an encrypted backup using the real key workflow in a test environment.
6. Verify DBA, app role, and column-decryption privileges follow least privilege.
7. Verify auditing, certificate-expiration alerts, and KMS access events.

No single SQL query proves an entire cluster, WAL, backups, and snapshots are encrypted at rest. Cross-check DBMS settings, OS, storage provider, KMS, and restore testing.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Turning on TLS means database data is encrypted." | TLS protects only connections; data on disk needs separate at-rest mechanisms. |
| "Disk encryption prevents DBAs from reading data." | Once the volume is unlocked, DBMS/OS can read plaintext per granted privileges. |
| "`ssl = on` means every client uses TLS." | Check individual sessions and `pg_hba`/client policies. |
| "`sslmode=require` properly verifies the server." | It requires encryption, but does not verify hostname like `verify-full`. |
| "A valid certificate needs no hostname check." | Clients must verify SAN/hostname to prevent connecting to spoofed endpoints. |
| "Backups sit on the same encrypted volume, so every copy is protected." | Backups exported elsewhere require separate encryption and permission checks. |
| "Replicas replace backups." | Replicas replicate accidental deletes and committed bad data as well. |
| "Column encryption always allows searching like plaintext." | Ciphertext typically restricts search/range queries; deterministic encryption leaks equality patterns. |
| "Hashing and encryption are the same." | Password hashing is one-way; encryption uses a key to decrypt data. |
| "If KMS is running, data is guaranteed recoverable." | Key versions, permissions, and actual restore tests must be maintained. |
| "Encryption stops SQL injection." | SQL injection can still read plaintext through application privileges. |
| "Encryption protects data in RAM." | DBMS/applications usually need plaintext during processing; data-in-use requires separate controls. |

## 14. Applied Exercises

### Exercise 1. Distinguishing Two Encryption Layers

A company enabled TLS for application-to-PostgreSQL connections, but stores logical dump backups on unencrypted object storage.

1. Which data is protected?
2. Which data remains at risk of being read if object storage is accessed without authorization?
3. Propose how to protect the backups.

### Exercise 2. Server Verification

A client connects with `sslmode=require`. Why is the connection encrypted yet still not fully verifying server identity? What must be configured to verify the CA and hostname?

### Exercise 3. Identifying At-Rest Scope

A PostgreSQL cluster stores data files on volume A, WAL on volume B, temporary files on volume C, and backups on object storage D. Only volume A is encrypted.

List the remaining components needing protection and how to verify them.

### Exercise 4. Column or Volume Encryption?

A system has a personal ID number field whose visibility must be restricted even from users with normal DB access. Compare volume encryption with application/column-layer encryption. State search and key-management trade-offs.

### Exercise 5. Key Management

A DEK encrypting backups is wrapped by a KEK in KMS. The organization wants to rotate the KEK.

Describe the rewrap procedure and why the old KEK must not be deleted before verifying recoverability of historical backups.

### Exercise 6. Protection Boundaries

An application already uses TLS and storage encryption. An application account leaks, and an attacker runs `SELECT` queries on the customers table.

Why did neither encryption layer stop this data read? State at least three additional measures.

<details>
<summary>Suggested Answers</summary>

**Exercise 1.** TLS protects data in transit between the application and DBMS. Logical dumps are data at rest and can contain plaintext; if object storage is accessed without authorization, the data can be read. Encrypt backups using tooling or object-storage encryption, restrict IAM, encrypt upload/download transit, separate key management, and test restores.

**Exercise 2.** `require` enforces TLS, but does not verify hostname like `verify-full`. The client needs a trusted CA via `sslrootcert`, a hostname matching the SAN, and `sslmode=verify-full`; the certificate must be unexpired with a valid chain.

**Exercise 3.** WAL on B, temp on C, and backups on D lack verified encryption. Encrypt volumes B/C as well, enable object-storage encryption on D or encrypt backups before upload, protect related snapshots/replicas, verify KMS/IAM, and perform restore tests.

**Exercise 4.** Volume encryption protects devices while locked, yet the DB and DBAs can read plaintext while running. Column/application encryption can limit plaintext exposure if keys are kept separate from the DB; in exchange, applications must manage keys, search/range/`JOIN` on ciphertext are restricted, and rotation/recovery become more complex.

**Exercise 5.** Create a new KEK in KMS, verify permissions, rewrap old DEKs with the new KEK, update metadata, and test decrypting data and restoring from both old and new backups. Retire the old KEK only after all required backups, replicas, and archives no longer depend on it. Early deletion can leave backup files intact yet undecryptable.

**Exercise 6.** Applications need plaintext to return results; TLS and storage encryption do not block an authenticated account querying through the DBMS. Additional measures: narrow app role privileges, separate roles for sensitive data, row/column-level controls, MFA/secret rotation, auditing and anomalous-query alerts, parameterized queries, patching, and network restrictions.

</details>

## 15. Summary

- **Encryption in transit** protects data on the network; TLS also authenticates the server if clients properly verify the CA and hostname.
- **Encryption at rest** protects data on volumes, disks, snapshots, or backups within configured scope; it does not automatically protect decrypted data on a running server.
- PostgreSQL can enforce TLS via `ssl = on`, `hostssl` policies, and client `sslmode=verify-full`; verify individual sessions with `pg_stat_ssl`.
- At-rest encryption can be implemented at the volume, TDE, or column/application layers. Each layer has its own scope, searchability, and management overhead.
- Protect data files, WAL, temp, tablespaces, backups, snapshots, replicas, exports, and logs; do not assume they all inherit one setting.
- Keys require separated permissions, management via KMS/HSM or a suitable system, planned rotation, and recovery testing.
- Password hashing differs from encrypting data that must be read back; use dedicated password hashing instead of storing decryptable passwords.
- Encryption does not replace authentication, authorization, auditing, endpoint protection, SQL injection controls, backups, and incident response.

When designing data security, ask: **"Where is data encrypted, where is it decrypted, who controls the keys, and which incident scenarios does this mechanism defend against?"** Answering all four questions helps choose the right encryption layers and avoids expecting a single setting to protect the entire data lifecycle.
