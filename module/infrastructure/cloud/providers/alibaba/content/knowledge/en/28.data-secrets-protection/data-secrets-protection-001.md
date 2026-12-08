# KMS, Encryption Keys, and Key Management Separation of Duties

## 1. Objectives and Context

In a system using **Alibaba Cloud**, data may be stored in Object Storage Service (OSS), ApsaraDB RDS, ECS Elastic Block Storage disks, or processed in ACK, Function Compute, and event-integrated services. Even when data is encrypted, an application can still leak information if a principal with permission to read data is also permitted to decrypt it; conversely, an administrator accidentally deleting a key can render valid data unrecoverable.

**Key Management Service (KMS)** is a service that manages cryptographic key lifecycles and provides cryptographic operations for applications or integrated cloud services. KMS helps protect, authorize, rotate, and track key usage. However, the ultimate level of security depends on how data access permissions, key usage permissions, workload identities, and operational procedures are designed.

This lesson belongs to the **Data and Secrets Protection** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, tied to designing and operating secure, scalable, observable, and cost-controlled infrastructure. After this lesson, learners can:

- Distinguish between plaintext data, **data encryption key (DEK)**, **key encryption key (KEK)**, KMS key, and application secret.
- Choose the appropriate KMS key type for Alibaba Cloud service SSE or application-implemented encryption.
- Describe **envelope encryption**, the DEK generation and decryption flow, and the metadata that must be stored for future decryption.
- Design **separation of duties (SoD)**: key administrator, key user, data operator, auditor, and key deletion approver.
- Distinguish controls using **RAM policy**, **key policy**, and **Application Access Point (AAP)** according to how KMS is accessed.
- Build a plan for rotation, decommissioning, recovery, logging, and access-denial testing.

## 2. What Problems Do Data Encryption and Key Management Solve?

### 2.1. Encryption Does Not Replace Authorization

Consider a Spring Boot application storing invoice PDFs in an OSS bucket. Enabling SSE-KMS protects object content at rest. However, if the API allows user A to download user B's object, OSS may still return decrypted data for an IAM-valid request. Therefore, at least three independent layers are required:

1. **Business authorization:** which user can view which invoice, and which tenant owns which data.
2. **Data authorization:** which role can read/write buckets, objects, RDS tables, or backups.
3. **Key usage authorization:** which role can invoke DEK generation, encryption, decryption, or key administration operations.

The principle is **granting only the necessary permissions** and testing ungranted permissions. KMS protects key material and controls cryptographic operations; KMS does not itself decide invoice or order ownership.

### 2.2. Terms That Must Be Kept Distinct

| Term | Role | Example |
| --- | --- | --- |
| Plaintext | Unencrypted data | Invoice PDF, customer identification number |
| Ciphertext | Encrypted data | Encrypted file in OSS, encrypted sensitive field in DB |
| DEK / data key | Symmetric key that directly encrypts content | Dedicated AES-256 key for a file or group of records |
| KEK / wrapping key | Key used to protect a DEK, usually a KMS key | KMS key of the invoicing application |
| Customer Master Key (**CMK**) | Key created and lifecycle-managed by the customer in KMS | Dedicated CMK for production invoice data |
| Default key / service key | Default key serving server-side encryption of Alibaba Cloud services | Default key used by OSS when SSE-KMS is enabled |
| Secret | Application secret value, not synonymous with a KMS key | RDS password, third-party token, API credential |
| Alias | Convenient reference name to a key | Alias by application and environment; permission to change alias must be controlled |
| Key version | Version of key material generated during rotation | Old versions remain necessary to decrypt historical data |

**Key takeaway:** someone permitted to view key metadata is not necessarily permitted to use the key to decrypt; someone permitted to use a key should not by default have permission to disable or delete it. Decryption permission **alone** is not enough to read data if the principal cannot access the ciphertext, but combining both permissions creates a clear path to plaintext.

### 2.3. Three Security Objectives When Choosing Keys

- **Confidentiality:** prevent unauthorized reading of data; manage access to ciphertext and decryption operations.
- **Integrity:** prevent tampering with ciphertext/metadata and verify integrity using an authenticated algorithm such as AES-GCM when the application performs its own encryption.
- **Availability:** preserve the ability to use keys when needed; avoid key loss, accidental deletion, key material expiration, or dependence on a single KMS connection path.

Data retention regulations, region placement, key ownership, recoverability, latency limits, and cryptographic operation costs also influence the design.

## 3. Choosing Keys and Encryption Mechanisms in Alibaba Cloud KMS

Under the current KMS classification, there are **default keys** for server-side encryption of integrated services and **CMKs** created by customers for more flexible management. For CMKs, you can choose software protection, HSM hardware protection, or external key options depending on the available feature scope.

| Option | Suitable Use Case | Control and Trade-offs |
| --- | --- | --- |
| SSE-OSS | Need object encryption at rest without needing custom KMS key management | OSS manages keys; fewest operational tasks |
| SSE-KMS with default/service key | Need encryption at rest using a default key for integrated cloud services | Convenient to deploy; limited administrative control, modification, and key usage scope |
| Software-protected KMS CMK | Need custom key policy, audit, rotation, application-level encryption | More control over lifecycle and permissions; incurs instance/key/call costs |
| HSM-protected KMS CMK | Require hardware-backed key protection or specific compliance criteria | Requires HSM/instance configuration and consideration of availability and cost |
| External key / BYOK | Organization has key material ownership processes or hybrid requirements | Must manage material source, external dependencies, recovery procedures, and integration compatibility |

**Do not conflate options:** a default key serves encryption for Alibaba Cloud services; for an application to call cryptographic APIs directly and manage DEKs, an appropriate **CMK** in a KMS instance is typically needed. Do not put a DB password into a slot designed for a KMS key; to manage passwords and rotation, look at **KMS Secrets Manager** together with secret read permissions.

### 3.1. Encryption at Rest, in Transit, and at the Application Level

| Protection Layer | Common Mechanism | What Still Needs to Be Handled |
| --- | --- | --- |
| **At rest** in OSS | SSE-OSS or SSE-KMS | Who can call GetObject? Are KMS permissions appropriate? Are older objects encrypted yet? |
| **At rest** in RDS/disks | Service encryption features, depending on type/edition | DB query permissions, backups, snapshots, key configuration, and impact of a disabled key |
| **In transit** | HTTPS/TLS, DB connections over TLS | Certificates, mutual authentication if needed, TLS termination points |
| **Application level** | Encrypting fields or files with a DEK before writing | Managing DEK/nonce/tag/metadata, search design, latency, and decryption permissions |

Enabling bucket or DB encryption does not change **authentication and business authorization** logic. For data requiring tenant isolation, consider separate keys or key policies per data group if requirements and budget allow.

## 4. Envelope Encryption: Protecting Data with Two Key Layers

### 4.1. Why Not Call KMS to Encrypt Every Byte?

If an application had to send an entire multi-megabyte file to KMS for encryption, network traffic, cost, quota usage, and latency would increase. **Envelope encryption** uses a random DEK to encrypt data where it is processed, and then uses a KMS key to protect the DEK. KMS manages the root key, while the application does not need to store the DEK in plaintext long-term.

~~~mermaid
flowchart LR
  KMS["Alibaba Cloud KMS<br/>CMK / KEK"]
  APP["Spring Boot Application<br/>ACK / ECS / Function Compute"]
  STORE[("OSS / RDS<br/>ciphertext + wrapped DEK + metadata")]
  KMS -->|"GenerateDataKey: plaintext DEK + wrapped DEK"| APP
  APP -->|"AES-GCM encrypt content locally"| STORE
  STORE -->|"Ciphertext and wrapped DEK"| APP
  APP -->|"Decrypt(wrapped DEK, parameters)"| KMS
  KMS -->|"Plaintext DEK after permission check"| APP
  APP -->|"AES-GCM decrypt, verify tag"| APP
~~~

**Encryption flow:**

1. The authenticated application calls **GenerateDataKey** on an appropriate CMK, requesting a DEK of suitable length (such as 32 bytes for AES-256).
2. KMS returns the **plaintext DEK** for application-side encryption and the **DEK encrypted** by the CMK. With the corresponding API interface, also store related parameters such as algorithm, IV, and AAD required for later DEK decryption.
3. The application uses the plaintext DEK with a trusted cryptographic library, such as **AES-256-GCM**, generates an appropriate nonce/IV for that content encryption operation, ensures the nonce is never reused with the same key, and produces the ciphertext and authentication tag.
4. Write the **content ciphertext**, wrapped DEK, KMS key ID, algorithm metadata, IV/nonce, and tag. Do not store the plaintext DEK in the database, object metadata, or logs.
5. Clear/overwrite the plaintext DEK copy in memory within practical language and library limits; minimize secret lifetime and do not assume garbage collection equals secure erasure.

**Decryption flow:**

1. First authenticate the caller and check permission to read **the exact record/tenant**.
2. The application fetches the ciphertext together with the wrapped DEK and required metadata.
3. Using an authorized identity, call KMS **Decrypt** to unwrap the wrapped DEK.
4. Use the plaintext DEK and saved AES-GCM parameters to decrypt; the library must verify the authentication tag before returning plaintext.
5. Remove the plaintext DEK from memory as practically as possible, and log only metadata needed for tracing—never log plaintext or the DEK.

Conceptual storage model:

~~~json
{
  "schemaVersion": 1,
  "kmsKeyId": "KEY_ID",
  "kmsCiphertextDataKey": "<base64-wrapped-dek>",
  "kmsCiphertextAlgorithm": "<algorithm-returned-by-kms>",
  "kmsCiphertextIv": "<base64-iv-returned-by-kms>",
  "kmsCiphertextAad": "<aad-used-with-kms-if-applicable>",
  "dataAlgorithm": "AES-256-GCM",
  "dataNonce": "<base64-unique-nonce>",
  "dataAuthTag": "<base64-auth-tag>",
  "encryptedPayload": "<base64-ciphertext>"
}
~~~

This is a **metadata model**, not a fixed response format across all KMS SDK versions. With APIs such as GenerateDataKey on KMS 3.0, you must preserve **CiphertextBlob, Iv, Algorithm, and Aad** as required by the API. Sensitive data in AAD or metadata must also be protected separately. When implementing, store only the fields actually needed and standardize format/versioning for long-term compatibility.

### 4.2. Flow-Safe Pseudocode

~~~text
function encryptInvoice(invoice, authenticatedTenant):
    assert invoice.tenantId == authenticatedTenant
    assert callerHasBusinessPermission(invoice)
    dataKey = kms.generateDataKey(keyId=INVOICE_KEY, length=32)
    try:
        nonce = secureRandomNonceForAESGCM()
        cipher, tag = aes256gcmEncrypt(
            plaintext=invoice.pdfBytes,
            key=dataKey.plaintext,
            nonce=nonce,
            aad=bindMetadata(invoice.tenantId, invoice.id)
        )
        save(cipher, tag, nonce, dataKey.encryptedKey,
             dataKey.kmsDecryptParameters, INVOICE_KEY)
    finally:
        bestEffortClear(dataKey.plaintext)

function decryptInvoice(invoiceId, caller):
    assert callerHasBusinessPermission(invoiceId)
    stored = loadCiphertextAndMetadata(invoiceId)
    dataKey = kms.decrypt(stored.encryptedKey,
                          stored.kmsDecryptParameters)
    try:
        return aes256gcmDecryptAndVerify(
            stored.cipher, stored.tag, stored.nonce,
            dataKey.plaintext, boundMetadata(invoiceId)
        )
    finally:
        bestEffortClear(dataKey.plaintext)
~~~

The pseudocode separates two metadata layers: **parameters used by KMS to unwrap the wrapped DEK** and **parameters used by AES-GCM to encrypt the payload**. Do not mix the IVs of the two operations. The AAD used during encryption and decryption must match; otherwise authentication verification will fail.

### 4.3. When Does an Application Not Need to Implement Envelope Encryption Itself?

If you only need to protect objects in OSS at rest, **SSE-KMS** usually reduces encryption steps at the application tier: the cloud service manages DEKs and performs server-side encryption/decryption. Implement application-level encryption yourself only when the threat model or compliance requirements call for an extra layer of protection (for example, protecting data from principals who have direct permission to read objects in the service). That approach increases the complexity of search, sharing, backup, rotation, and recovery.

## 5. Key Management Separation of Duties

### 5.1. Roles and Access Paths

Organizations should separate **those who can modify keys** from **those who can use keys**, **data operators**, and **auditors**. Example production governance architecture:

| Role | Permitted | Disallowed by Design |
| --- | --- | --- |
| **KMS Key Administrator** | Create, assign policies, monitor, and manage lifecycle of assigned keys | Call Decrypt/GenerateDataKey on behalf of applications, read business data |
| **Crypto User — invoice app** | GenerateDataKey/Decrypt only on the invoice CMK; OSS operations on the right bucket/prefix | Create/delete/disable keys, view tenant data outside business permissions |
| **OSS/RDS Data Operator** | Administer data, backups, or only required operations in the assigned environment | Full decryption permission across all CMKs or modifying KMS policies |
| **Security Auditor** | View inventory, status, key policies, and relevant ActionTrail/SLS records | Modify policies, use keys to decrypt, or delete logs |
| **Approver / Break-glass** | Approve high-risk operations, restore access during incidents with additional controls | Operate routinely using supreme administrative privileges |

This separation must hold **across all authorization mechanisms**, not merely in group names. A broad IAM/RAM policy can defeat the separation intended in a key policy. Principals permitted to modify key policies or tags used for authorization are an especially high-risk group because they can create new access paths.

~~~mermaid
flowchart TB
  APPROVER["Approver / break-glass"]
  ADMIN["Key Admin<br/>lifecycle administration"]
  CRYPTO["Application<br/>cryptographic operations"]
  DATA["Data Operator<br/>storage/DB administration"]
  AUD["Auditor<br/>read logs and policies"]
  KEY[("KMS CMK<br/>invoice-prod")]
  DB[("OSS/RDS data")]
  LOG[("ActionTrail / SLS")]
  APPROVER -.->|"approve high-risk operations"| ADMIN
  ADMIN -->|"manage key, no decrypt"| KEY
  CRYPTO -->|"GenerateDataKey / Decrypt"| KEY
  CRYPTO -->|"read/write within scope"| DB
  DATA -->|"administer assigned data"| DB
  AUD -->|"review events"| LOG
  KEY -.->|"management/usage logs as supported"| LOG
~~~

Try asking audit questions: if the application account is compromised, can the attacker delete the key? If the Key Admin account is compromised, can the attacker read invoices? If an account can delete backups, does it also have enough permission to delete keys or delete logs? Answers are only trustworthy after testing with **real identities and real access paths**.

### 5.2. RAM Policy, Key Policy, and AAP Are Not a Single Mechanism

In Alibaba Cloud KMS, the authorization mechanism depends on the path into KMS:

| Mechanism | Attached Where? | When Used? |
| --- | --- | --- |
| **RAM identity policy** | RAM user, group, or RAM role | Defines KMS APIs/actions and resources an identity may call |
| **KMS key policy** | A CMK in a KMS instance | Allows/denies principals to manage or use that specific key via the **KMS service endpoint** |
| **AAP permission policy** | Application Access Point in KMS | Restricts keys/secrets, operations, and access sources when apps use the **KMS instance endpoint** via AAP |
| **OSS/RDS policy and DB privileges** | Bucket/object, DB account, or other cloud resources | Defines who reads/writes ciphertext or service-decrypted results |

According to KMS documentation on **key policy** updated in 2026:

- For RAM users/roles in the **same account**, access via the KMS service endpoint is **allowed if RAM policy *or* key policy permits it**, provided there is no **explicit deny**. Do not assume both must explicitly allow it.
- For **cross-account** principals, both the key-owning account's key policy **and** the external account's RAM policy must allow it; explicit deny still takes precedence.
- **A KMS instance key policy does not govern the KMS instance endpoint path**; that path is evaluated by the corresponding **AAP permission policy**.

Therefore, a proper SoD design must audit **all effective grants**, including directly attached policies, group/role memberships, trust policies, key policies, AAP/client keys, service roles, and role assumption paths. After each change, use test accounts to prove both granted permissions and denied permissions.

### 5.3. Key Policies Have Administrator and User Roles

The key policy configuration interface for CMKs supports common permission groups:

- **Administrator**: key administration, excluding cryptographic operations in this default role.
- **User**: using the key for cryptographic operations, excluding lifecycle administration in this default role.
- **Cross-account User**: allows identities outside the account to perform cryptographic operations when configured.

Selecting roles in a key policy is only **part** of effective access control. If a same-account principal still receives broad permissions via RAM, you must narrow the RAM policy or use an intentionally designed explicit deny; do not treat the default Administrator/User groups as a sufficient "fence" if other grants exist. Avoid modifying policies using the root account for day-to-day work.

### 5.4. Example RAM Policy Allowing Use of Only One Key

The following JSON is an **illustrative template for an application RAM role** calling the KMS service endpoint. Replace REGION_ID, ACCOUNT_ID, and KEY_ID with real values; verify the API/ARN and access path before deploying:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "kms:GenerateDataKey",
        "kms:Decrypt"
      ],
      "Resource": [
        "acs:kms:REGION_ID:ACCOUNT_ID:key/KEY_ID"
      ]
    }
  ]
}
~~~

This is an **allowlist for cryptographic operations**; do not grant **kms:CreateKey**, **kms:DisableKey**, **kms:ScheduleKeyDeletion**, **kms:UpdateKeyPolicy**, or decryption permissions on other keys. For write-only workloads, consider granting only **GenerateDataKey**; for read-only workloads, consider **Decrypt**. SDKs may require additional metadata-view permissions depending on specific calls. If the application uses an **alias**, consider permissions for the corresponding alias resource and restrict who can change aliases. Do not blindly widen all resources to a wildcard to "fix AccessDenied errors".

**Note:** a RAM role may receive additional permissions from other policies. The JSON above does not prove a principal cannot perform other actions. You must inspect key policies, all RAM grants, trust/assume-role permissions, and the AAP path if applicable. Do not use a RAM policy as a substitute configuration for AAP when the application actually uses a KMS instance endpoint.

### 5.5. Workload Identities: ECS, ACK, and Function Compute

- For **ECS**, prefer instance RAM roles and short-lived tokens instead of static AccessKeys in configuration files.
- For **ACK**, use a mechanism binding Pod/service account identity to a RAM role such as **RRSA** when appropriate; do not let many Pods inherit overly broad permissions from a node role.
- For **Function Compute**, use an execution role with least privilege for target services; verify permission scope and credential format per runtime.
- If using the **KMS Instance SDK** via an instance endpoint, applications can use **AAP/client keys** per the SDK version documentation. A client key is a sensitive credential that requires safekeeping and rotation; do not confuse it with a CMK or DEK.

Separate roles by **application, environment, and data group**: a production API role must not decrypt staging data or out-of-scope backups; a CI/CD role should only receive deployment permissions it needs, not default access to every key.

## 6. Key Lifecycle: From Creation to Safe Deletion

### 6.1. Critical States

Each CMK needs an entry in a **key inventory** containing: key ID/alias, region, environment, key type, owner, purpose, dependent systems, data sensitivity level, IAM/AAP policies, rotation schedule, logs, and retirement plan.

| Stage | Activities | Required Controls |
| --- | --- | --- |
| **Key creation** | Choose key type, region, instance/HSM if needed, owner, and policy | Verify only intended principals can create and configure keys |
| **Activation** | Select workflows permitted to use the CMK | Test intended key usage, confirm wrong principals are denied |
| **Operation** | Monitor call counts, errors, costs, grants, and audit queries | Alert on anomalous Decrypt calls or policy changes |
| **Rotation** | Create a new key version as supported per key type | Test decrypting old data and encrypting new data; verify dependencies |
| **Disable** | Temporarily stop key use following an approved procedure | Identify which systems will fail and define a rollback path |
| **Schedule deletion** | Schedule deletion once guaranteed no data still needs decryption | Inventory evidence, recovery testing, approval, and waiting period |
| **Deleted** | Key is permanently removed | Data requiring this key may become permanently undecryptable |

Do not treat disabling a key as harmless "cleanup". A key serving OSS, DBs, snapshots, images, long-term archives, or multiple accounts may still be needed in infrequent flows such as incident recovery.

### 6.2. What Does Rotation Do—and Not Do?

For supported key types, rotation creates a **new key version** and uses the new version for new encryption operations; the **key ID/alias does not change**. Older versions are retained to decrypt data encrypted with them. Rotation **does not automatically re-encrypt historical ciphertext**. To move historical data onto a new key/key version, a tested re-encryption or migration process is required.

Not all key types support the same rotation behavior:

- Software **symmetric keys generated by KMS** support scheduled or manual rotation within the current service scope.
- Keys using **imported key material**, asymmetric keys, and HSM-protected keys have different rotation constraints; consult the support matrix for the specific key type.
- **Default keys** have their own rotation mechanisms and service/cost terms. Do not apply assumptions from CMKs in a KMS instance to default service keys.

In applications implementing envelope encryption, ensure metadata maps wrapped DEKs properly to the key, and test decrypting data from **before and after** rotation. With **OSS SSE-KMS**, when changing the key in bucket settings, existing objects still use the old key; never delete the old key merely because the bucket now points to a new key.

### 6.3. Disabling and Deleting Keys: Risk of Permanent Data Loss

KMS requires **scheduling deletion**, with a waiting period of **7 to 366 days** for deletable keys according to current documentation. During pending deletion, the key is unavailable; if needed, scheduled deletion can be canceled before expiration. Once deletion completes, the key cannot be recovered and dependent data may lose the ability to be decrypted. **Service keys** managed by cloud services cannot be arbitrarily deleted by users.

Safety checklist before scheduling deletion:

1. Identify all buckets, objects, records, snapshots, backups, applications, and accounts depending on the key, including long-term archives.
2. Check key usage logs; understand that **absence of recent logs does not prove the key is no longer used**.
3. Stop using the key for new encryption operations; if appropriate, try disabling it temporarily under monitoring with a recovery path.
4. Complete required migration/re-encryption, test restoring from backups, and decrypt real sample data.
5. Require independent approval, enforce a waiting period, set alerts for ScheduleKeyDeletion/DisableKey/CancelKeyDeletion, and document the record.

With **BYOK/imported material**, manage the external key material lifecycle separately. If a key is permanently deleted, importing the same material into a new key does not guarantee decrypting data bound to the old key ID; verify recovery options and do not rely on "recreating" the key.

## 7. Applying KMS to OSS, RDS, ECS, and Applications

### 7.1. Example: SSE-KMS Invoice Bucket with a Dedicated CMK

Suppose the operations team runs the **invoices-prod** bucket storing invoice PDFs and uses the CMK **invoice-prod-key**. Target configuration:

- Bucket is **private** by default; block public access at the appropriate scope; HTTPS required in transit.
- Enable **SSE-KMS** using the selected CMK. Verify new objects are written with the expected encryption header/configuration.
- **Invoice-issuing app** has PutObject permission on the prefix, plus KMS permissions needed for the supported upload flow.
- **Invoice-downloading app** has GetObject permission on the prefix and **kms:Decrypt** on the corresponding CMK; the API must still verify the tenant before returning the file.
- **Key Admin** manages rotation and policies but cannot use GetObject/Decrypt via the key administration role.
- **Auditor** has permission to read KMS events and bucket/key change history, without permission to read plaintext invoices.

In OSS SSE-KMS, required KMS permissions can differ across **bucket configuration**, **upload**, and **download** operations. For example, OSS documentation notes that uploading to a CMK-encrypted bucket may require **GenerateDataKey** and **Decrypt** along with key-describe permissions; downloading objects requires the corresponding decryption permission. Do not assume GetObject alone suffices when the CMK policy is tightly controlled.

Important: **enabling or changing a bucket's default encryption method does not re-encrypt existing objects**. You must review historical objects and plan copy/rewrite operations according to data requirements. SSE-KMS encrypts **object content**, not automatically metadata; avoid placing sensitive information in object keys or metadata.

### 7.2. Example: Sensitive Fields in RDS

An application can enable RDS encryption-at-rest according to service edition capabilities while encrypting certain sensitive fields at the application layer using envelope encryption:

~~~text
HTTP caller
    |
    v
Spring Boot API -- checks tenant authorization
    |
    +--> KMS CMK -> GenerateDataKey / Decrypt DEK
    |
    +--> AES-GCM encrypt/decrypt sensitive field
    |
    +--> RDS stores ciphertext, wrapped DEK, metadata
~~~

Evaluate trade-offs: application-level encryption can eliminate direct search/sorting on the field; implementing secondary indexes, tokenization, or searchable representations must be evaluated separately for information leakage. Use only approved cryptographic algorithms and libraries—never design custom encryption algorithms.

### 7.3. Environment Partitioning and Failure Scenarios

An operationally clean approach is **separate keys for production and non-production**, and further separation by application or sensitivity when justified. For multi-account/multi-region systems, review keys, cross-account policies, service copy/replication support, quotas, costs, and where data is decrypted. Do not assume ciphertext tied to one key/region can be unwrapped in every region.

In event-driven systems, an event-consuming worker may need Decrypt permission even if the primary API does not use the key; include workers in the inventory and test them separately. When using autoscaling, measure KMS call volume at peak hours and reduce repeated calls through sound envelope encryption design, without caching plaintext DEKs indefinitely just to save quota.

## 8. Auditing, Anomaly Detection, and Operations

### 8.1. Management Auditing vs. Cryptographic Operation Auditing

**ActionTrail** records KMS management events and certain supported key usage flows. **Simple Log Service (SLS)** is used for cryptographic operation logs in self-managed applications with KMS instances and client key logs where applicable. Lookup paths depend on key type, endpoint, and event category.

According to KMS documentation updated in 2026:

- **Key/secret management** in a KMS instance: query via ActionTrail.
- **Encryption operations with integrated cloud services**: queryable via ActionTrail according to supported event types.
- **Cryptographic operations of apps using a KMS instance**: query via SLS/KMS.
- **Reading secrets**: log source varies depending on whether the KMS service endpoint or KMS instance endpoint is used.
- Free event queries in ActionTrail typically have a **90-day window**; KMS logs on SLS may have a **180-day window** per documentation. If longer retention is needed, configure appropriate delivery and retention, and check costs.

Investigations must correlate **identity, timestamp, key ID, API, source IP, outcome, and application correlation ID**. Avoid placing plaintext, tokens, secrets, or DEKs in logs. Permission to read or delete audit logs should be separated from application roles and data operator roles wherever possible.

### 8.2. Recommended Alerts

| Signal | What to Investigate | Action |
| --- | --- | --- |
| Key policy/RAM policy/AAP change | New principal gaining admin or decryption capabilities | Review change, verify ticket/approval, roll back if unauthorized |
| DisableKey or ScheduleKeyDeletion | Applications risk losing decryption capability | Halt deletion workflow, verify dependencies and owner |
| Sudden spike in Decrypt | Bulk data reading or application retry bug | Isolate identity, IP/endpoint, application, and traffic |
| Increase in KMS access denied errors | Policy changed, wrong key/region, expired credentials | Check KMS logs, role, key state, AAP/client key, and restore config |
| Quota/QPS or latency increase | API slowdowns, queue backlogs | Optimize call frequency, backoff, and quotas within allowed limits |
| AAP client key nearing expiration | Loss of access to KMS instance endpoint | Rotate ahead of expiry and test cutover |

When configuring alerts, understand **actual log coverage**. Do not conclude "no Decrypt operations occurred" merely because a dashboard lacks data from the endpoint actually in use.

### 8.3. Incident Response Procedure When Credentials Are Compromised

When a role/credential with KMS access is suspected of compromise:

1. Collect and preserve relevant logs, correlating GetObject/DB/KMS operations for the suspect identity.
2. Revoke or restrict the compromised credential/role/client key; verify application impact to avoid uncontrolled service outages.
3. Assess the scope of data potentially read: **KMS permissions + ciphertext access + business permissions**.
4. Perform rotation, re-encryption, or issue a new key if required by the incident model; do not assume rotation automatically revokes already-leaked plaintext.
5. Re-audit RAM policies/key policies/AAP, application code, pipelines, and credential impersonation paths.
6. Document the timeline, affected data, recovery decisions, and verification evidence.

## 9. Testing Separation of Duties and Key Resilience

Testing should be conducted in an authorized environment with test data, a rollback path, and owner confirmation. Observing **denied outcomes** is mandatory, because a policy that looks right on paper may be overridden by another grant.

| Test | Expectation | Evidence |
| --- | --- | --- |
| App calls GenerateDataKey/Decrypt with granted CMK | Succeeds and logs via the appropriate API path | Request ID, success log, timestamp, and role |
| App calls Decrypt on another service's CMK | Denied | AccessDenied log, identity, and effective policies |
| App calls DisableKey/ScheduleKeyDeletion | Denied | Denial log and IAM review |
| Key Admin attempts to call Decrypt and read invoice object | Denied per SoD design | Combined KMS and OSS test |
| Auditor attempts to modify policy, read secret, or decrypt | Denied | Test result/ActionTrail |
| App uses a different AAP | Cannot use out-of-scope keys | AAP policy + access logs |
| File/record encrypted before rotation | Decryptable while old key/version remains available | Pre/post-rotation data test |
| Key disabled during drill | App fails gracefully and recovers when re-enabled | Runbook, test results, recovery time |
| Old SSE-KMS object after changing default CMK | Still requires old key or proactive re-encryption | Metadata/CMK check and re-download test |
| View management and crypto usage logs | Locate exact events where logs are actually written | Lookup link/timestamp/key ID, retention |

**Completion criteria**: key inventory exists, approved permission matrix, allow/deny test evidence per principal, rotation/deletion documentation, alerts, and recovery runbook. A configuration is considered compliant only after being tested **with real roles and real endpoints**.

## 10. Hands-on Lab: Designing KMS for an Invoicing Application

**Context:** an enterprise operates a Spring Boot API on ACK, storing invoices in OSS and order information in RDS. The API has an invoice-issuing flow, an invoice-download flow, and an event-processing worker. The security team wants to separate key administrators, key users, and audit viewers. The system requires controlled rotation without losing the ability to read old invoices.

Proceed in sequence:

1. **Draw the architecture:** users → ALB/API → RDS/OSS; API/worker → KMS; audit flow → ActionTrail/SLS. Specify IAM roles and KMS endpoints used.
2. **Choose mechanisms:** compare SSE-KMS with a dedicated CMK against application-level envelope encryption; specify which data needs which mechanism and why.
3. **Design keys:** define name, owner, region, environment, key type, dependent apps, alias, rotation schedule, and disable/deletion procedures.
4. **Design SoD:** build a role matrix for Key Admin, API, worker, Data Operator, Auditor, and Approver; define KMS, OSS, DB, ActionTrail/SLS permissions, and assume-role capabilities.
5. **Write policies:** create a RAM policy allowing the API to use only the invoice CMK; configure key policy or AAP depending on endpoint; remove broad grants and verify no escalation path exists.
6. **Test:** issue and download an invoice for the right tenant; deny cross-tenant download; deny Decrypt on another key; deny API delete/disable key actions; verify management and crypto usage logs.
7. **Rehearse lifecycle:** create test data before rotation, rotate the key per service capabilities, create new data, verify decrypting both; plan retiring the old key without data loss.
8. **Prepare handover package:** key inventory, policy screenshots or excerpts without secrets, test evidence, residual risks, owners, and estimated costs/quotas.

### 10.1. Sample Permission Matrix for the Lab

| Principal | Manage key | GenerateDataKey | Decrypt | OSS object | Read audit |
| --- | --- | --- | --- | --- | --- |
| Key Admin | Assigned keys only | No | No | No | Can view assigned administrative metadata |
| Invoice-creating API | No | Yes on invoice CMK | As needed by flow | Put/Get on right prefix and business tenant | No |
| Invoice-download/processing worker | No | Only if actually needed | Yes on invoice CMK | Get on right prefix | No |
| Data Operator | No | No | No | Data administration within scope | No |
| Auditor | No | No | No | No | Yes, read-only |

This table is a **design target**. In practice, SSE-KMS may require additional KMS permissions depending on specific OSS operations; inspect the API and effective policies rather than enforcing a rigid fixed permission set. Also guard against principals who could re-grant permissions to themselves.

### 10.2. Review Questions

1. Why might someone with permission to read OSS data but without CMK decryption permission still encounter an error when downloading an SSE-KMS object?
2. Why does **rotating a CMK version** not mean all old objects now use the new version?
3. Within the same Alibaba Cloud account, if a key policy intends to deny but a RAM policy still allows, how is permission evaluated? How does an explicit deny affect this?
4. Distinguish between the KMS service endpoint and the KMS instance endpoint access paths when auditing policies.
5. If a backup system still retains objects encrypted with an old CMK, can the CMK be deleted immediately after switching the alias to a new key?
6. When KMS Decrypt succeeds but the API denies access to another tenant's invoice, which control layer is operating?

## 11. Common Design Mistakes

- **Using one CMK and one role for all applications:** blast radius increases sharply if credentials are compromised or the key is disabled.
- **Granting `kms:*` on all resources:** allows operational principals to escalate privileges or destroy decryption capability; narrow actions/resources and review conditions.
- **Inspecting only key policies and ignoring RAM/AAP:** can miss effective grants due to how KMS evaluates policies by endpoint.
- **Logging plaintext DEKs or passwords:** disk encryption does not protect data written to logs; filter logs and restrict log read permissions.
- **Treating rotation as historical re-encryption:** old data still depends on old keys/versions unless an appropriate migration is run.
- **Deleting keys by project end date without checking backups:** can destroy incident recovery capability months or years later.
- **Enabling SSE-KMS without checking API permissions and metadata:** data can still leak via misconfigured bucket permissions or wrong app endpoints; old objects and metadata must be handled separately.
- **Having alerts without owners/runbooks:** nobody knows who must respond when a key is disabled or a client key expires.

## 12. Alibaba Cloud Reference Documentation

The links below are official documentation for verifying key types, API versions, region/edition conditions, and policies at deployment time:

1. [Understanding KMS keys — key types and usage capabilities](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/overview-of-key-management).
2. [Use envelope encryption — how to generate, wrap, and decrypt DEKs](https://www.alibabacloud.com/help/en/kms/key-management-service/use-cases/use-envelope-encryption).
3. [GenerateDataKey — API request and metadata](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/generatedatakey-2).
4. [How KMS works with RAM — identity-based access control](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/how-kms-works-with-ram).
5. [Key policy overview — same-account, cross-account, and endpoint evaluation rules](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/overview-of-key-policies).
6. [Configure a key policy — Administrator/User roles](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/modify-a-key-policy).
7. [Examples of custom RAM policies](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/sample-custom-permission-policies).
8. [Overview of Application Access Points](https://www.alibabacloud.com/help/en/kms/key-management-service/aap-overview).
9. [Key rotation — key versions and support scope](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/configure-key-rotation).
10. [Key management FAQs — disable, schedule deletion, and dependent data](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/key-management-faq).
11. [OSS server-side encryption — SSE-KMS, permissions, and old objects](https://www.alibabacloud.com/help/en/oss/user-guide/server-side-encryption-8).
12. [Query usage records for keys and secrets — ActionTrail and SLS](https://www.alibabacloud.com/help/en/kms/key-management-service/use-cases/query-usage-records-for-kms-keys-and-secrets).

**Expected outcome:** learners can not only enable SSE-KMS, but also prove **who administers keys, who is allowed to decrypt, which key protects which data, what happens after rotation/disable, and how to recover in an incident**. A KMS design is complete only when data permissions and key permissions are verified independently, alongside clear lifecycle management and operational ownership.
