# Encrypting Data on OSS, Cloud Disks, and Databases on Alibaba Cloud

## 1. Lesson Objectives and Context

In the **CLOUD_PROVIDERS_ALIBABA** module, learners design and operate applications on Alibaba Cloud spanning accounts, RAM, VPC, ECS, OSS, databases, containers, serverless, security, monitoring, and cost control. This lesson belongs to the **Data and Secrets Protection** chapter and focuses on **data-at-rest** encryption across **Object Storage Service (OSS)**, **ECS cloud disks**, and **managed databases** such as ApsaraDB RDS.

After this lesson, learners can:

1. Distinguish encryption **at rest**, **in transit**, and **in use**, and identify which risks each mitigates.
2. Explain **envelope encryption** and the roles of **Key Management Service (KMS)**, data encryption keys (DEKs), key encryption keys (KEKs), and customer master keys (CMKs).
3. Configure and verify **SSE-OSS** and **SSE-KMS**, and know when **client-side encryption** is required, especially regarding legacy objects.
4. Provision **encrypted ECS disks**, convert unencrypted disks via snapshots/images, and verify encryption after restore.
5. Distinguish **RDS cloud disk encryption** from **Transparent Data Encryption (TDE)** and column/application-level encryption; interpret limits by database engine, edition, and version.
6. Design key usage permissions, monitoring, costs, backup/restore, and procedures to prevent data loss if a KMS key is disabled or deleted.

**Running scenario:** the Java Spring Boot service `order-service` runs on ECS or ACK; invoices and product images live in OSS; temporary import files sit on cloud disks; order data resides in RDS MySQL. The enterprise needs storage-layer protection against unauthorized access while allowing valid applications to read/write and recover after incidents.

> Principle: storage encryption is one defense layer. Someone authorized to read objects or run database queries can still receive plaintext. Encryption must be paired with RAM policies, authentication, authorization, TLS, network protection, logging, and backups.

## 2. Which Risks Does Encryption Mitigate?

| Risk | Primary Measure | Still Must Add |
| --- | --- | --- |
| Direct access to disk copies, snapshots, images, or objects | OSS SSE, encrypted cloud disks, TDE | Controls over snapshot/backup sharing and lifecycle |
| Traffic eavesdropping in transit to OSS/RDS | HTTPS, TLS, and endpoint verification | Encryption at rest at the destination |
| Compromised app calling APIs with valid permissions | App authorization, RAM/DB least privilege | Auditing, egress limits, anomaly detection |
| SQL injection, IDOR, customer data read via valid SQL | Prepared statements, object-level authorization | TDE does not block authorized query results |
| Compromised admin/key accounts | IAM/RAM, temporary roles, MFA, KMS key policies | Rotation, credential revocation, auditing |
| Deleting or disabling an active key | Resource-to-key dependency inventory, deletion protection, change workflows | Restore testing and key backup management |
| Accidental deletion, ransomware, app bugs | Snapshots, backups, versioning, replication, PITR where supported | Encryption **is not** a recovery backup |

### 2.1. Three Data States

- **At rest:** ciphertext stored on object/block storage/database files—for example, SSE-KMS, ESSD encryption, or TDE.
- **In transit:** data crossing networks protected by HTTPS/TLS and server certificate/identity verification.
- **In use:** data decrypted in memory or processed by the database/application; standard SSE and TDE do not hide plaintext from authorized processing components.

```mermaid
flowchart LR
    Client["Java app / user"] -->|"TLS/HTTPS"| Service["OSS or RDS API/Engine"]
    Service -->|"Encrypt before saving"| Disk[("Object, block storage, or DB files")]
    Disk -->|"Decrypt when authorized"| Service
    Service -->|"Plaintext for valid callers"| Client
    KMS["KMS / key management"] -. "Protects data keys" .-> Service
```

For sensitive data where the storage provider must never see plaintext, consider **client-side encryption** before upload or application-side column encryption. Evaluate impacts on search, sorting, querying, key rotation, and restores, as these become significantly harder.

## 3. Envelope Encryption and KMS

To encrypt large volumes of data, storage services rarely encrypt every byte directly with a CMK. Instead:

1. Generate a **DEK**: a symmetric key encrypting actual data bytes.
2. Encrypt the DEK with a **KEK**, usually an appropriate KMS key/CMK.
3. Store **ciphertext** and the **encrypted DEK** (or equivalent metadata) alongside the resource.
4. When reading data, an authorized component uses KMS to unwrap the DEK and then decrypts data at the designated layer.

```mermaid
flowchart TD
    Plain["Plaintext"] --> Enc["Encrypt with DEK"]
    DEK["Data encryption key (DEK)"] --> Enc
    Enc --> Cipher["Stored ciphertext"]
    KEK["KMS key / CMK (KEK)"] --> Wrap["Wrap DEK"]
    DEK --> Wrap
    Wrap --> EDEK["Encrypted DEK"]
    Cipher --> Read["Authorized read"]
    EDEK --> Read
    KEK -. "KMS permits unwrap" .-> Read
```

This is a **conceptual model**; exact details differ across OSS, ECS, and databases. The shared principle is that data access permissions and key usage permissions can act as **two distinct boundaries**.

### 3.1. Service-Managed Keys vs. Customer-Managed Keys

| Criterion | Service-Managed Key | Customer-Managed KMS Key / CMK |
| --- | --- | --- |
| Management | Cloud service manages lifecycle | Enterprise controls keys, policies, and parts of lifecycle |
| Setup | Simple, often auto-created/integrated via console | Select/create key in exact region, authorize service roles |
| Disable/delete | Service keys typically cannot be deleted/disabled by users | Can be disabled or scheduled for deletion |
| Suitable for | Baseline encryption needs | Compliance, key isolation, auditing, and lifecycle control |
| Operational risk | Fewer key-management errors | Loss of decryption access on bad policies, expired/disabled/deleted keys |
| Cost | Free options available | Depends on key type, KMS instance, and API operation counts |

Never confuse "customer-managed key" with "key existing only on customer premises". KMS keys reside and are managed inside KMS; if bringing your own material (BYOK), you must also understand key material import and rotation policies.

**Regional rule:** resources in a given region require compatible keys in that same region. Replicating data to another region does not automatically make keys, policies, decrypt rights, or backups usable at the destination.

### 3.2. Key Availability Is Data Availability

Keys encrypting OSS objects, disks, snapshots, or DBs are **production dependencies**. If a CMK is disabled, pending deletion, inactive due to billing/config, or loses key material, the system may fail to decrypt data. For ECS, docs warn of losing access to disks/snapshots/images; for RDS MySQL TDE, an unavailable key can block restores or prevent instances from booting after restarts.

Before altering or deleting a key, identify **which resources depend on it**, inspect key associations, prepare a restore plan, and obtain formal change approval. Deleting a key is never a safe way to test data deletion.

## 4. OSS: SSE-OSS, SSE-KMS, and Client-Side Encryption

### 4.1. Three Ways to Protect Objects

**SSE-OSS (Server-Side Encryption with OSS-managed keys):** OSS encrypts objects with AES-256 before writing, manages keys itself, and decrypts transparently on valid `GetObject` calls. Fits baseline encryption needs with simple rollout and no custom CMK governance.

**SSE-KMS:** OSS uses KMS-managed keys, either a default service key or a specified CMK. Fits when key control, auditing, and governance are required. Principals working with SSE-KMS objects need sufficient OSS permissions **plus** relevant KMS permissions per product docs.

**Client-side encryption:** the SDK/application encrypts objects **before uploading**, stores ciphertext and encrypted data-key metadata on OSS, and decrypts locally after downloading. Fits when plaintext must never reach OSS; requires strict key/metadata management because losing them renders objects undecryptable.

| Property | SSE-OSS | SSE-KMS | Client-Side Encryption |
| --- | --- | --- | --- |
| Where encryption happens | OSS | OSS using KMS-managed key | Application before upload |
| Who decrypts when permitted | OSS automatically | OSS + KMS permissions | Client |
| Who manages keys | OSS | Service key or enterprise CMK | Client / KMS + application |
| Object metadata protection | Not treated as separate metadata encryption | **Does not encrypt metadata** alongside object body | Per SDK format; decryption metadata must be preserved |
| Complexity | Low | Medium | High |
| Notable risk | Overly broad OSS read rights | Wrong KMS permissions, disabled key | Lost keys or encrypted metadata |

**Note:** Object keys, filenames, custom metadata, and HTTP headers can expose information; never embed passwords, ID numbers, tokens, or card numbers in object names or metadata merely because SSE-KMS is enabled.

### 4.2. Enabling Bucket Default Encryption

In the **OSS Console**, select the region/bucket, open **Data Security / Server-side Encryption** (menu names vary by UI version), and choose a method:

- **SSE-OSS / AES256** if default server-side encryption suffices.
- **SSE-KMS / KMS** and either the default service key or a CMK per key governance policy.

This can also be configured via `PutBucketEncryption`. Example XML payload for SSE-KMS (requires a properly signed OSS API request; **not a complete HTTP command**):

```xml
<ServerSideEncryptionRule>
  <ApplyServerSideEncryptionByDefault>
    <SSEAlgorithm>KMS</SSEAlgorithm>
    <KMSMasterKeyID>YOUR_KMS_KEY_ID</KMSMasterKeyID>
  </ApplyServerSideEncryptionByDefault>
</ServerSideEncryptionRule>
```

For SSE-OSS:

```xml
<ServerSideEncryptionRule>
  <ApplyServerSideEncryptionByDefault>
    <SSEAlgorithm>AES256</SSEAlgorithm>
  </ApplyServerSideEncryptionByDefault>
</ServerSideEncryptionRule>
```

`KMSMasterKeyID` applies only with algorithm `KMS`; it requires a valid key in the same region and appropriately authorized roles/identities. Individual objects can still specify encryption options on upload/copy, and **object-level settings can override bucket defaults**. Therefore, default policies are only step one—audit critical object groups individually.

### 4.3. Encrypting a Single Upload Request

`PutObject` accepts corresponding headers:

```http
# SSE-OSS method
x-oss-server-side-encryption: AES256
```

```http
# SSE-KMS method
x-oss-server-side-encryption: KMS
x-oss-server-side-encryption-key-id: YOUR_KMS_KEY_ID
```

These snippets illustrate **headers** only and are insufficient to upload without endpoint, signature, body, and standard headers. In real apps, prefer compatible SDKs/OSS APIs. Never embed AccessKeys in source code or Git examples.

### 4.4. Legacy Data Is Not Automatically Re-Encrypted

**The most critical OSS fact:** enabling or changing a bucket's default encryption **does not retroactively apply to existing objects**. To encrypt old objects, plan `CopyObject`/re-upload/overwrite with the new encryption setting and **verify objects afterward**.

If bucket **Versioning** is enabled, account for older versions, lifecycle/replication copies, and version read permissions. Never delete originals before confirming checksums, metadata, versions, and decryptability of new copies. For cross-region replication, verify keys and policies on both buckets, encryption-preservation rules, and KMS permissions.

### 4.5. Verifying OSS Encryption Properly

Check two levels:

1. **Default configuration:** `GetBucketEncryption` or console confirms bucket uses `KMS`/`AES256`; does not prove legacy objects.
2. **Actual object attributes:** `HeadObject` or `GetObject` response headers `x-oss-server-side-encryption` and key ID if present.

**Simulated** response example:

```http
HTTP/1.1 200 OK
x-oss-server-side-encryption: KMS
x-oss-server-side-encryption-key-id: YOUR_KMS_KEY_ID
```

Audit evidence must come from real responses. Test downloads with an authorized role and a role lacking permissions. With SSE-KMS and custom CMKs, distinguish **OSS access denied** from **KMS decrypt permission denied**; never grant broad `kms:*` to silence test errors.

**Important limitation:** SSE operates **at the storage tier**. If a bucket exposes public `GetObject` or a reader role is overly broad, valid OSS-tier callers still receive plaintext. Bucket policies/RAM and private access remain essential.

### 4.6. When to Choose Client-Side Encryption

Choose when business or policy requires data **already encrypted before reaching the cloud provider**, such as ultra-sensitive files. Alibaba Cloud's OSS SDK supports client-side envelope encryption. When using it:

- Each object carries a DEK and decryption metadata that must be backed up/protected.
- Client CMKs or KMS-managed CMKs require lifecycle governance, rotation, and recovery testing.
- Never invent custom cryptographic formats, IV/nonce schemes, AES modes, or protocols when supported SDKs exist.
- Test downloading/decrypting, copying objects, and migrations with metadata intact before operational sign-off.
- Still enforce HTTPS to protect authentication headers and metadata in transit.

## 5. ECS Cloud Disk Encryption

Cloud disks provide block storage for ECS. Enabling **disk encryption** encrypts data at rest on the disk using data keys protected by KMS, while transparently decrypting for authorized filesystems/applications. No Java code changes are needed to read/write files on encrypted disks.

### 5.1. Creating Encrypted System and Data Disks

In the ECS Console, during instance creation or standalone disk creation:

1. Choose the right **region**, **zone**, instance family, and encryption-capable disk category.
2. Enable **Encryption** on the **System Disk** and/or **Data Disks** to protect.
3. Select service key `alias/acs/ecs` or an authorized customer-managed KMS key.
4. If using a CMK, authorize ECS as instructed, e.g., service role `AliyunECSDiskEncryptDefaultRole`.
5. Provision resources, verify `Encrypted` attribute and key ID, and confirm normal disk reads/writes.

APIs like `RunInstances` or `CreateDisk` accept `Encrypted` and `KMSKeyId` parameters. **Parameter schematic** (not a complete API request):

```text
CreateDisk:
  Encrypted = true
  KMSKeyId  = <valid-region-key-id>
  ZoneId    = <supported-zone>
  DiskCategory = <supported-ESSD-category>
```

Per October 2026 ECS documentation, encrypted disks apply to supported **ESSD-series** disks and have instance-type and region restrictions. Check current region support for disk categories and CMKs; do not assume all cloud disks, local disks, or ECS families share identical capabilities.

### 5.2. How to Convert Existing Unencrypted Disks

An **unencrypted ECS cloud disk cannot have encryption enabled in place**. Replacement workflow:

**Data disks:**

1. Quiesce the application or flush the filesystem to a consistent state before snapshotting.
2. Create a snapshot of the old disk.
3. Copy the snapshot into an **encrypted snapshot**, selecting the target KMS key.
4. Create a **new encrypted disk** from the encrypted snapshot.
5. Attach, mount, verify data and permissions on a test ECS, then cut over during a maintenance window.
6. Delete the old disk only after backup and rollback evidence exist.

**System disks:**

1. Create a custom image from the instance.
2. Copy the image with encryption enabled.
3. Launch a new ECS or replace the system disk from the encrypted image via supported workflows.
4. Verify boot, drivers, applications, secrets, networking, and smoke tests.

An **already-encrypted disk cannot be converted back to unencrypted in place**. Changing encryption state requires creating a copy via supported procedures and evaluating security consequences.

### 5.3. Snapshots, Images, Copies, and Key Lifecycle

Snapshots of encrypted cloud disks are typically encrypted; disks/images created from encrypted snapshots must also have their encryption/keys verified separately. When copying/sharing cross-region or cross-account:

- Check which key is selected at the destination, service role/CMK permissions, and encrypted snapshot copy support.
- Test **restoring** from encrypted snapshots; having a snapshot does not guarantee decryptability if the key is lost.
- Retain keys and source snapshots throughout required retention periods; never disable keys while dependent copies exist.
- Verify application consistency, especially for self-managed databases running inside ECS.

```mermaid
flowchart LR
  D["Encrypted ECS disk"] --> S["Encrypted snapshot"]
  S --> Copy["Encrypted snapshot copy"]
  Copy --> New["New encrypted disk"]
  K["KMS key / policy"] -. "Needed for decryption" .-> D
  K -. "Needed for recovery" .-> New
```

Disk encryption does not hide plaintext from someone with root access on a running ECS, does not automatically protect HTTP traffic, and does not encrypt files when an app copies them to an unencrypted OSS bucket.

## 6. Databases: Cloud Disk Encryption, TDE, and Column Encryption

ApsaraDB RDS is a managed service. Two primary mechanisms protect **data at rest**:

- **RDS cloud disk encryption:** encrypts block storage holding DB files. Applications and DB engines require no query syntax changes.
- **Transparent Data Encryption (TDE):** database engine encrypts data files before writing to storage; applies at database/table/index level depending on engine and edition.

Additionally, **TLS/SSL** protects app–DB network connections and **column/always-confidential encryption** exists in specific DB features.

| Mechanism | Layer Applied | Protection Unit | Valid App Queries Receive Plaintext? | Notes |
| --- | --- | --- | --- | --- |
| RDS cloud disk encryption | Block storage | Entire instance data disk | Yes | Snapshots, disk types, and keys vary by instance; not TDE |
| RDS MySQL TDE | Database engine | Tables enabled for encryption | Yes | Enabling instance TDE does not auto-encrypt existing tables |
| RDS PostgreSQL TDE | Database engine | Tables/indexes as supported | Yes | Requires compatible engine/minor version/cloud disk |
| RDS SQL Server TDE | Database engine | Selected databases | Yes | Certificate/key hierarchy and disable behavior differ from MySQL |
| Column/client-side encryption | Field or payload | Selected columns/values | Depends on decryption design | May alter drivers/apps and querying capabilities |
| TLS/SSL connection | Network transport | Connection session | Yes after TLS | Must validate certificate and hostname |

### 6.1. RDS Cloud Disk Encryption

For RDS MySQL on cloud disks, August 2026 docs specify AES-256 disk encryption with no code changes and **snapshot backups inheriting encryption**. Read conditions **before enabling**:

- Primary instance must use a supported storage type; constraints apply when read-only instances are attached.
- **General-purpose instances** typically support only service-managed keys; **dedicated instances** add customer-managed key options within current limits.
- Disk encryption can be enabled on certain **existing instances** if eligible. Enabling on a running instance or changing keys can cause brief disruption; ensure automatic reconnection.
- **Disk encryption cannot be disabled** once enabled.
- Under current product guidance, enabling disk encryption on RDS MySQL imposes limits on **point-in-time backups** and **downloading backup files**. Check PITR/backup requirements beforehand; never assume all backup capabilities stay identical.
- If a paid KMS key expires or is disabled/deleted, RDS may become unavailable.

Because limits vary by engine, edition, and updates, do not reuse one playbook across all RDS flavors. For systems with read replicas or strict PITR needs, verify constraints and recoverability **before** making changes.

### 6.2. RDS MySQL TDE: Configuration and Scope

September 2026 Alibaba Cloud docs state TDE applies to **MySQL 5.6/5.7/8.0** at qualifying minor engine versions, primarily **High-availability Edition** or **Cluster Edition**; the service must be authorized to access KMS. Key facts:

1. In **RDS Console → Instance → Data Security → TDE**, enable TDE per supported engine/edition and choose a service key or appropriate CMK.
2. **Enabling TDE can restart/switch over the primary instance**, causing brief disruption; schedule a maintenance window and enable reconnect logic.
3. **Once enabled on RDS MySQL, TDE cannot be disabled and the chosen key cannot be changed per documentation.** Do not extrapolate this to SQL Server or other engines.
4. **Existing MySQL tables are not automatically encrypted** when enabling instance-level TDE; run engine-specific DDL explicitly.

Example on **TDE-enabled** RDS MySQL **5.7/8.0**:

```sql
-- Run only when instance, table, and engine meet prerequisites.
-- Test in staging; evaluate locks/CPU/I/O and back up before DDL.
ALTER TABLE shopdb.orders ENCRYPTION='Y';

-- Verify table attributes afterward.
SHOW CREATE TABLE shopdb.orders;
```

For MySQL 5.6, Alibaba Cloud uses `ALTER TABLE ... ENGINE=InnoDB, BLOCK_FORMAT=ENCRYPTED`. Never copy this DDL onto PostgreSQL, SQL Server, or instances where TDE is not enabled.

TDE protects selected data files/copies, yet authorized SQL users still read plaintext rows. Never treat TDE as a substitute for prepared statements, database least privilege, application RBAC, VPC segmentation, or connection security.

### 6.3. Differences Across Engines

**RDS PostgreSQL:** TDE has PostgreSQL major/minor version, cloud disk, and edition requirements. 2026 docs cite PostgreSQL 10+, qualifying minor versions, and read-only replicas also meeting requirements. Table/index scope, syntax, and activation differ from MySQL.

**RDS SQL Server:** TDE operates within the SQL Server engine with its own key hierarchy (service master key, database master key, certificate/key). Some scenarios allow disabling TDE by re-decrypting the database, though this consumes heavy CPU/I/O and time; do not assume MySQL can disable TDE likewise.

**PolarDB:** also offers TDE with cluster- and engine-specific configuration mechanics. Consult dedicated PolarDB docs rather than applying RDS procedures directly.

### 6.4. TLS for Java Spring Boot Connections to RDS

Example `application.yml` using **MySQL Connector/J** aimed at verifying certificate and hostname:

```yaml
spring:
  datasource:
    url: jdbc:mysql://rds-private.example.internal:3306/shopdb?sslMode=VERIFY_IDENTITY
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
```

This is an illustrative example: the hostname is a placeholder. Production RDS requires an **endpoint with a matching certificate**, trusted CA/truststore, and version-appropriate JDBC options. `sslMode=VERIFY_IDENTITY` enforces full server identity verification and fails if cert/hostname/truststore mismatch. Test in staging before enforcing TLS on production RDS.

Additionally:

- Use private endpoints and IP allowlists/security groups scoped to workloads.
- Grant DB users minimal privileges; never use root/admin for normal requests.
- Read credentials from Secrets Manager/secret injection or secure deployment tooling; never commit plaintext to repositories.
- Rotate credentials via zero-disruption workflows; monitor failed logins and connection errors.
- Align RDS backups/restores and auditing with compliance requirements.

## 7. Designing a Layered Encrypted Ordering System

```mermaid
flowchart TB
  Web["Users"] -->|"HTTPS"| ALB["ALB / API Gateway"]
  ALB --> App["Spring Boot order-service<br/>ECS/ACK"]
  App -->|"OSS API over TLS"| OSS[("OSS private bucket<br/>SSE-KMS invoices")]
  App -->|"Database TLS"| RDS[("RDS MySQL<br/>TDE or disk encryption")]
  App -->|"Read/write files"| Disk[("ECS encrypted ESSD")]
  KMS["KMS keys / service keys"] -. "Protect keys" .-> OSS
  KMS -. "Protect keys" .-> Disk
  KMS -. "Protect keys" .-> RDS
  Logs["ActionTrail / KMS audit / SLS / Cloud Config"] -. "Observability" .-> OSS
  Logs -. "Observability" .-> RDS
```

For **invoices** needing dedicated key control: OSS SSE-KMS, private bucket, RAM role reading/writing `invoices/*`, and scoped KMS key access. For **public images**: SSE-OSS may suffice at rest, while public read policies and CDN are decided independently. For **temporary disks**, enable encrypted ESSD at instance creation. For **RDS**, choose disk encryption or TDE based on engine/version, backup/DR rules, granularity, and downtime tolerance.

**No single mechanism replaces another:** ALB TLS does not encrypt RDS data files; RDS TDE does not protect OSS objects; OSS SSE-KMS does not encrypt application logs holding invoice data on an ECS disk.

### 7.1. Boundary and Permission Matrix

| Sample Resource | Authorized Users | Encryption | Least Privilege | Recovery |
| --- | --- | --- | --- | --- |
| `oss://shop-invoices/invoices/*` | `order-service`, billing team | SSE-KMS with CMK | OSS read/write on prefix + required KMS access | Download/decrypt and restore versioned copies |
| `oss://shop-images/*` | Uploader, authorized viewers | SSE-OSS | Restricted uploads, business read policy | Object replication / versioning |
| `ecs-order-data` | Application on ECS | Encrypted ESSD | Instance/role and OS principals only | Encrypted snapshot → test disk |
| `rds-shop-mysql` | `order-service` | TDE or RDS disk encryption | Query-scoped DB account, key service role | DB backup/restore test |
| Invoice KMS CMK | Storage service and security admin | Key governance | Workload key-use, admin manages lifecycle | Key stays available during restore |

Paths and names in the table are **illustrative**, not real resources. In production, add region, key ID, owner, retention, key state, account, and last restore test date.

## 8. Key Operations: Permissions, Rotation, Deletion, and Auditing

### 8.1. Separation of Duties

- **Application identity:** access only needed objects/disks/databases; if SSE-KMS/CMK requires KMS permissions, grant only the minimum needed.
- **Key administrator:** manages key lifecycle, policies, rotation, and dependencies, without default permission to read business data.
- **Security auditor:** inspects configs and audit logs, without automatic `kms:Decrypt` or `oss:GetObject` across all data.
- **Backup operator:** restores to test environments and uses keys per process, without permission to wipe all backups.

Use RAM roles or STS temporary credentials instead of long-lived AccessKeys. For ECS CMKs, authorize service role `AliyunECSDiskEncryptDefaultRole` per console guidance; for RDS and OSS, use service roles/permissions tailored to each operation.

### 8.2. Rotation Does Not Re-Encrypt Every Byte

A rotation may switch the DEK-protecting version or issue a new key for future writes; migrating **historical data** to a new key may require re-encryption/copying depending on service mechanics. Runbooks must record:

1. Key IDs and which data/resources depend on each key.
2. Supported rotation mechanics in that exact service.
3. How key changes affect objects, snapshots, disks, DB backups, and cross-region replicas.
4. Who can enable/disable/revoke key permissions, change windows, and rollbacks.
5. Post-rotation decryption/restore verification results.

### 8.3. Critical Alert: Disabling or Deleting a CMK

KMS supports **scheduling deletion** for user-managed keys; once pending deletion, keys cannot perform cryptographic operations. Once permanently deleted, data depending on that key generally becomes permanently undecryptable.

**Runbook when a key enters Disabled / Pending Deletion:**

1. Identify key ID, region, and acting principal from ActionTrail/KMS audit logs.
2. Halt further destructive actions; notify owner/operations team.
3. Inventory all dependent bucket objects, disks, snapshots, images, and DBs/backups.
4. Per recovery policy, re-enable the key or cancel scheduled deletion while within the waiting window and authorized.
5. Verify a `GetObject` SSE-KMS request, disk snapshot mount, and DB restore in a test environment.
6. Audit data integrity and add controls/alerts to prevent recurrence.

Never delete a real key to prove DR; simulate **missing decrypt permissions** using a test role so production data is never endangered.

## 9. Backups, Replication, and Recoverability

Encryption and backup serve different goals: a backup is useful only when it **exists, is intact, and can be decrypted/restored**.

| Data Type | Backup Input | Required Evidence |
| --- | --- | --- |
| OSS SSE-KMS | Active objects and retained versions | Restored or downloaded by valid role; metadata and key remain active |
| ECS encrypted disk | Snapshots, images, and copies | New disk created, attached, and files/hashes verified |
| RDS TDE | Supported DB backups or snapshots | Restored to test instance, queried, and key verified |
| RDS disk encrypted | Snapshot backups per edition/mechanics | Restored instance created; PITR/download limits reviewed |
| Client-side encrypted object | Ciphertext + encrypted DEK metadata + key | Client decrypts and validates checksums |

**Cross-region/cross-account:** never assume keys replicate automatically alongside objects/disks. Check key selection in destination region/account, recipient permissions, and copy/sharing limits. In particular, RDS MySQL TDE cross-region restores depend on storage type; cross-region backups may be supported while restores in certain configurations are restricted.

**RPO/RTO:** define tailored targets for your system. If a key is inactive or KMS permissions are revoked, recovery time can spike far beyond projections even when backups are intact.

## 10. Performance, Cost, and Auditing

### 10.1. Performance and Disruption

| Layer | Impact to Measure | Operational Risk Examples |
| --- | --- | --- |
| OSS SSE-OSS | Upload/download latency, request failures | Old objects still unencrypted; bad bucket policy |
| OSS SSE-KMS | KMS permissions, API/key costs, latency | `AccessDenied` from inactive key |
| OSS client-side encryption | CPU, RAM, streaming, metadata overhead | SDK lacks key, undecryptable post-copy |
| ECS encrypted disk | I/O and boot times, snapshot restores | Disk fails to mount when key unavailable |
| RDS disk encryption | Restart/switchover per instance state, backup limits | Read replicas and PITR fail policy expectations |
| RDS MySQL TDE | CPU, DDL on large tables, switchover duration | Connection timeouts, DDL locks |

RDS MySQL TDE can increase CPU usage and cause instance switchovers; never promise fixed overhead percentages. Measure p95/p99 latency, CPU, memory/I/O, and reconnection time in staging under representative load.

### 10.2. Cost

OSS SSE-OSS encryption is typically free, though standard OSS storage/request/transfer fees apply. OSS SSE-KMS with custom CMKs or KMS instances can incur fees; default service keys have separate pricing terms. Encrypted ECS disks generally share standard disk pricing, while self-managed KMS keys can incur separate subscription/call charges. RDS disk encryption and TDE may add no separate encryption surcharge, yet RDS capacity, backup, CPU/I/O, and paid KMS key fees still apply. Check the **latest pricing by region, edition, and key type**—never assume zero total cost simply because an "Encrypt" checkbox shows price 0.

### 10.3. Auditing and Drift Detection

- **Cloud Config:** checks buckets for proper default encryption; rule `oss-default-encryption-kms` monitors bucket SSE-KMS requirements, yet **does not prove old objects** are encrypted.
- **ActionTrail:** audits encryption setting changes, IAM/RAM permissions, KMS key lifecycle, and backup/snapshot sharing.
- **KMS Security Audit:** monitors key access, decryption errors, and anomalies per feature/tier.
- **OSS logs / RDS audit:** correlates data reads and database queries.
- **Asset inventory:** tracks encryption status, key ID, region, retention, owner, and last restore test date.

Sample alerts: new bucket lacks encryption policy, CMK scheduled for deletion, KMS permission failures spike, RDS connection errors spike after enabling TDE, or encrypted snapshot shared outside allowed accounts.

## 11. Step-by-Step Hands-on Lab

### 11.1. Inputs

Assume three resources in a **test environment**:

- OSS bucket `shop-invoices-lab` with object `invoices/sample.pdf` (dummy file) and several older unencrypted objects.
- ECS data disk `disk-order-lab` for a temporary import/export service; one new disk and one older unencrypted disk.
- RDS MySQL instance `rds-shop-lab` holding a dummy `shopdb.orders` table, with engine/version/edition documented.

**Never use real customer data or production KMS keys** for labs.

### 11.2. Part A – OSS

1. Check region, bucket ACL/policy, and current encryption rule.
2. Choose SSE-OSS or SSE-KMS per key management needs; enable bucket default encryption via console/SDK.
3. Upload a new object and use `HeadObject` to inspect `x-oss-server-side-encryption` and key ID (if applicable).
4. Pick an object uploaded **before enabling the rule**; prove it did not automatically encrypt.
5. Copy/re-upload the old object safely; re-read metadata and compare checksums.
6. Test downloading with an authorized role and a lacking role, recording exact error types.

**Deliverables:** bucket rule, old/new object metadata, permission test results, and a short explanation of why a bucket default policy does not prove all objects are encrypted.

### 11.3. Part B – ECS

1. Create an **encrypted ESSD** using a service key or region-appropriate CMK.
2. Inspect disk `Encrypted`, key ID, type, and region attributes; attach to a test ECS and write dummy data files.
3. Snapshot the disk, create a new encrypted disk from the snapshot, and attach to another ECS or test volume.
4. Compare checksums/contents post-restore and document the KMS key's role in the workflow.
5. Write a runbook migrating an unencrypted disk: snapshot → encrypted snapshot copy → encrypted disk → remount and verify.

**Deliverables:** disk/snapshot attributes and restore evidence or migration procedure with clear downtime/rollback steps.

### 11.4. Part C – RDS

1. Record engine version, minor version, edition, storage type, number of read replicas, and PITR/backup needs.
2. Compare suitability of RDS disk encryption vs. TDE; choose only features supported by the lab instance.
3. For supported MySQL TDE, enable TDE in staging and run encryption DDL on the **dummy table** per exact version syntax.
4. Verify table/instance encryption status, connect from Java over TLS, and run test queries.
5. Perform backup/restore per supported mechanics; note PITR/backup download restrictions if disk encryption was selected.
6. Measure outage duration, retry/reconnect behavior, and performance during the operation.

**Deliverables:** support matrix, encryption status, query outputs, and restore test report.

### 11.5. Part D – Key Governance

Build this table:

| Resource | Region | Encryption | Key ID/type | Who Can Decrypt | Backup/Key Dependency | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| OSS invoices | ... | SSE-KMS | ... | ... | ... | ... |
| ECS disk | ... | Encrypted disk | ... | ... | ... | ... |
| RDS | ... | Disk encryption/TDE | ... | ... | ... | ... |

Describe handling two incidents: **`KMS AccessDenied`** when reading an OSS object and **CMK Pending Deletion** while snapshots/backups still depend on the key. Detail root-cause isolation, authorized restoration of permissions/key state, and post-fix restore checks.

### 11.6. Evaluation Criteria

| Criterion | Passing Standard |
| --- | --- |
| Theoretical understanding | Distinguishes at-rest, in-transit, in-use, SSE-OSS, SSE-KMS, TDE, and disk encryption |
| OSS | Shows evidence for new objects and a plan for old objects |
| ECS | Explains and verifies encrypted disks + snapshot/restore |
| Database | Picks right engine/edition and understands TDE/disk encryption limits |
| Key management | Understands key dependencies, least privilege, and CMK deletion risks |
| Recovery | Provides restore test or executable restore plan |
| Cost | Distinguishes primary resource fees from KMS/key/operation fees |

### 11.7. Self-Check Questions

1. Why is enabling SSE-KMS today insufficient to prove all older objects in the bucket are encrypted?
2. Does a caller with proper `GetObject` permission on an SSE-OSS bucket receive plaintext?
3. How does client-side encryption differ from SSE-KMS in **where encryption happens** and **where decryption happens**?
4. Why can't encryption be toggled directly on an existing unencrypted ECS data disk?
5. How do encrypted disks and encrypted snapshots depend on KMS keys during restores?
6. How does RDS cloud disk encryption differ from RDS MySQL TDE in protection layer and data scope?
7. Why is enabling TDE on a MySQL instance insufficient to encrypt all existing tables?
8. Why is reading RDS backup/PITR limits mandatory before enabling disk encryption?
9. If JDBC enables TLS without verifying the server certificate, what risk remains?
10. Why can an encrypted backup become useless if its CMK was deleted?
11. Does key rotation automatically re-encrypt all historical data?
12. What must be checked when copying encrypted snapshots/objects to another region?

## 12. Common Misconceptions and How to Avoid Them

**Myth 1 – "Enabling bucket encryption encrypts all objects."** Check both new and old objects. Old objects require copy/re-upload; with versioning, handle historical versions too.

**Myth 2 – "Having KMS means no need for careful RAM permissions."** KMS protects keys; OSS, ECS, and RDS still require IAM/RAM, DB privileges, bucket policies, private networking, and TLS.

**Myth 3 – "TDE hides data even from valid SQL users."** TDE protects data files at the DB storage layer, yet authorized queries receive plaintext; IDOR/SQL injection defenses and privilege controls remain in the app/database.

**Myth 4 – "Having a snapshot guarantees successful restores."** If the key becomes inactive, restores can fail. Test restores with matching permissions and active keys.

**Myth 5 – "RDS and ECS disk encryption work the same way."** ECS cannot flip an existing disk with one switch; RDS may support enabling on existing instances, subject to edition/replica/backup constraints and disruption.

**Myth 6 – "KMS key rotation means deleting the old key and making a new one."** Deleting keys destroys decryption capability for encrypted data keys and backups. Rotate via product-specific APIs/lifecycles.

**Myth 7 – "TLS means no hostname verification needed."** TLS without server identity validation fails to stop endpoint spoofing; configure proper CAs/truststores.

**Myth 8 – "Encryption is completely free."** Service keys may have zero surcharge, yet OSS/DB/storage/backup/network charges still apply, and custom CMKs/KMS instances carry their own fees.

## 13. Official Alibaba Cloud Documentation

The following links help verify configuration steps, regional/edition limits, updated features, and pricing:

1. [OSS – Data encryption](https://www.alibabacloud.com/help/en/oss/user-guide/data-encryption/): SSE-OSS, SSE-KMS, client-side encryption, and TLS.
2. [OSS – Server-side encryption](https://www.alibabacloud.com/help/en/oss/user-guide/server-side-encryption-8): KMS permissions, legacy objects, and bucket defaults.
3. [OSS – PutBucketEncryption](https://www.alibabacloud.com/help/en/oss/developer-reference/putbucketencryption): API and XML rule.
4. [OSS – Client-side encryption](https://www.alibabacloud.com/help/en/oss/user-guide/client-side-encryption): protecting keys and metadata when encrypting client-side.
5. [ECS – Disk encryption](https://www.alibabacloud.com/help/en/ecs/user-guide/encryption-overview): creating encrypted disks, converting old disks via snapshots/images, and limits.
6. [ECS – Encryption-related permissions](https://www.alibabacloud.com/help/en/ecs/user-guide/encryption-related-permissions): service keys and roles for CMKs.
7. [RDS – Data encryption](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/data-encryption): TLS, TDE, cloud disks, and always-confidential features.
8. [RDS MySQL – Disk encryption](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-the-disk-encryption-feature-for-an-apsaradb-rds-for-mysql-instance): instances, read replicas, backup/PITR, and keys.
9. [RDS MySQL – Configure TDE](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-tde-for-an-apsaradb-rds-for-mysql-instance): prerequisites, disruption, and table DDL.
10. [RDS PostgreSQL – TDE](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/tde/): TDE capabilities by engine.
11. [RDS SQL Server – TDE](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-sql-server/configure-tde-for-an-apsaradb-rds-for-sql-server-instance): database protection and disabling.
12. [KMS – Cloud services integrated with KMS](https://www.alibabacloud.com/help/en/kms/key-management-service/alibaba-cloud-services-that-can-be-integrated-with-kms): key support per service.
13. [KMS – Key management FAQ](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/key-management-faq): key deletion and loss of decryption.
14. [Cloud Config – OSS default encryption with KMS](https://www.alibabacloud.com/help/en/cloud-config/latest/oss-default-encryption-kms): evaluating bucket configuration drift.

**Practical takeaway:** choose encryption tailored to boundaries and data types, configure it for **both new and existing data**, verify encryption using actual resource/object attributes, keep KMS keys active across the full retention lifecycle, and test decryption/restores regularly. An `Encrypted` flag in the console is the start of control—not proof of full-lifecycle data protection.
