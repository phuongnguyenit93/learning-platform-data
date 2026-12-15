# Encryption Key Management

## 1. Learning Objectives and Context

After this lesson, learners will be able to:

- Explain why protecting **encryption keys** is just as important as choosing the encryption algorithm.
- Distinguish between Data Encryption Keys (DEKs), Key Encryption Keys (KEKs), public/private keys, and the roles of KMS/HSM.
- Design the key lifecycle from generation, provisioning, usage, rotation, and deactivation to destruction; handle recovery and key-compromise response.
- Connect key management decisions to privacy: minimizing collected data, limiting purpose, authorization, secure sharing, retention, and deletion of personal data.
- Detect common operational mistakes and propose appropriate monitoring and testing.

Within **SECURITY_DATA_PROTECTION_PRIVACY**, encryption is a technical control protecting personal data across its processing lifecycle. Key management determines whether that control is truly effective. A database encrypted with a strong algorithm can still be read if keys are hardcoded in source code, granted overly broad permissions, or stored right alongside the data without commensurate controls.

**Core principle:** data must be processed for legitimate purposes, minimized right at collection, and only individuals/systems with a valid need may access keys to decrypt it. Encryption does not replace transparent notice, lawful processing bases, access controls, or fulfilling data subject rights.

## 2. What Is an Encryption Key, and What Needs Protection?

An **encryption key** is a secret value, or part of a key pair, used by a cryptographic algorithm to encrypt, decrypt, authenticate, or digitally sign data. Encrypted data is typically called **ciphertext**; the original data is **plaintext**. Keys must match the purpose, algorithm, and scope of use.

The system must simultaneously protect three properties:

| Property | Meaning in key management | Incident example |
| --- | --- | --- |
| **Confidentiality** | Unauthorized parties cannot obtain or use the key to decrypt data. | Key is committed to a public repository or written to logs. |
| **Integrity** | Nobody can silently replace keys, policies, or usage contexts. | A compromised account alters KMS configuration to an attacker's key. |
| **Availability** | Valid data remains decryptable when needed, even after system changes or recovery. | Deleting an old key version before migrating all ciphertexts. |

The key itself is only part of the protection system. **Permission to call decryption APIs** is also a sensitive asset: an attacker can read data through the application or KMS even without extracting raw key material.

### 2.1. Common Key Types

| Concept | Primary function | Design notes |
| --- | --- | --- |
| **DEK — Data Encryption Key** | Directly encrypts records, files, or data fields. | Scope should be limited: per object, dataset, or tenant depending on isolation and deletion requirements. |
| **KEK — Key Encryption Key** | Encrypts/wraps DEKs, enabling data key governance at scale. | KEK usage permissions must be restricted; typically managed via KMS/HSM. |
| **Public/private key pair** | Key exchange, asymmetric encryption, or digital signatures depending on the algorithm. | Public keys can be distributed; private keys must be protected and purpose-limited. |
| **Signing or HMAC key** | Ensures authenticity/integrity of messages. | Never arbitrarily reuse data encryption keys for signing/authentication purposes. |
| **Root/master key** | The root of trust in a key hierarchy. | Administrative actions must be restricted and backed by a controlled recovery strategy. |

In enterprise applications, terms like *customer-managed key* or *service-managed key* describe **who administers the key**; they do not inherently designate a specific algorithm or a specific tier in the DEK/KEK structure.

### 2.2. Key Management Tools

- **KMS (Key Management Service):** a service that creates keys, manages usage permissions, logs operations, and supports key rotation/versioning; some services wrap and unwrap DEKs.
- **HSM (Hardware Security Module):** hardware or a hardware-backed service that protects and performs certain cryptographic operations within a controlled security boundary. Specific assurance levels depend on the product, configuration, and certification evaluations.
- **Secrets manager:** manages passwords, tokens, and application secrets; may integrate with KMS, but is not synonymous with a full encryption key management system.

Do not store keys in configuration files, long-lived environment variables, Docker images, source code, or data tables if dedicated key services and workload identities can be used. Environment variables remain at risk of exposure via processes, dumps, or observability tools.

## 3. Envelope Encryption Architecture

Directly encrypting every record with a single shared root key creates an excessively large blast radius if the key is compromised. **Envelope encryption** separates two roles: the DEK protects the content; the KEK protects the DEK. A record may store the ciphertext, wrapped DEK, KEK version identifier, nonce/IV, and required authentication parameters.

~~~mermaid
flowchart TD
    A["Personal data to protect"] --> B["Encrypt with DEK"]
    B --> C["Ciphertext + nonce + tag"]
    D["KMS/HSM: KEK and usage policy"] --> E["Wrap DEK"]
    F["Randomly generated DEK"] --> B
    F --> E
    E --> G["Wrapped DEK + key version ID"]
    C --> H[("Data store")]
    G --> H
    I["Authorized application"] --> J["Request KMS to unwrap DEK"]
    H --> J
    D --> J
    J --> K["Decrypt and verify tag"]
    H --> K
~~~

**Write flow:**

1. The application authenticates the user and checks processing purpose and permissions before accepting personal data; collect only fields genuinely needed.
2. Generate a DEK using a cryptographically secure random number generator, or request KMS to generate a data key, depending on architecture.
3. Encrypt data using an evaluated algorithm, such as AES-GCM, with a nonce **that must not collide under the same key**, and appropriate AAD (*additional authenticated data*).
4. Wrap the DEK with a KEK managed in KMS/HSM; store the ciphertext alongside the wrapped DEK and minimal metadata for decryption.
5. Limit how long plaintext DEKs exist in memory and never write them to logs, crash dumps, or monitoring systems.

**Read flow:** verify record access permissions and purpose first; only a properly authorized application may request KMS to unwrap the DEK; decrypt and verify authenticity, then return only the needed data. If tag/AAD verification fails, reject the result and log an appropriate security event.

Pseudocode illustrating the idea (function names depend on SDK, not production code):

~~~text
function encryptRecord(principal, recordId, tenantId, personalData):
    authorize(principal, "write", tenantId, recordId)
    context = { tenant_id: tenantId, record_id: recordId }
    (plainDek, wrappedDek, kekVersion) = kms.generateDataKey(context)
    nonce = secureRandomBytes(12)
    (ciphertext, tag) = AES_GCM.encrypt(plainDek, nonce, personalData, aad=context)
    bestEffortClear(plainDek)
    database.store(recordId, ciphertext, nonce, tag, wrappedDek, kekVersion)

function decryptRecord(principal, recordId, tenantId):
    authorize(principal, "read", tenantId, recordId)
    row = database.get(recordId)
    context = { tenant_id: tenantId, record_id: recordId }
    plainDek = kms.unwrapDataKey(row.wrappedDek, row.kekVersion, context)
    result = AES_GCM.decrypt(plainDek, row.nonce, row.ciphertext, row.tag, aad=context)
    bestEffortClear(plainDek)
    return onlyFieldsAuthorizedFor(principal, result)
~~~

**Implementation notes:** a 12-byte nonce is a common choice for AES-GCM, but the API must be used correctly and must ensure no nonce reuse with the same DEK. AAD must be represented/canonicalized consistently during encryption and decryption; do not put sensitive personal information into KMS metadata or context if the provider might log it. Clearing data from memory via **bestEffortClear** has runtime-dependent limitations, especially in garbage-collected languages.

When applying encryption at rest at the disk level, understand that applications or database accounts with read privileges can still see plaintext after automatic decryption. Field- or record-level encryption, application authorization, and key isolation can reduce blast radius but increase operational overhead.

## 4. Key Management Lifecycle

Keys must be controlled from generation until the end of their responsibility for protecting the associated data.

| Phase | Required actions | Privacy checkpoint |
| --- | --- | --- |
| **Planning** | Classify data, select algorithms, key hierarchy, owners, lifetimes, scope, and usage permissions. | Does each processing purpose, data type, or tenant need its own key domain? |
| **Key generation** | Use CSPRNG/HSM/KMS, configure algorithm and initial permissions. | Never generate weak, predictable, or infinitely shared keys. |
| **Provisioning & usage** | Grant permissions by workload identity, task, and environment; authenticate and log usage. | Prevent applications from decrypting data beyond actual need. |
| **Storage & backup** | Protect key material, store versions, control copies/recovery per policy. | Ensure backup keys do not become a bypass path to personal data. |
| **Rotation** | Create new version, switch to it for new writes; update legacy data/DEKs on schedule. | Prevent prolonged key exposure while keeping legacy data legitimately processable. |
| **Deactivation / revocation** | Block a key or identity from continued use, investigate, and assess impact. | Reduce data exposure window when permissions are revoked or compromise is suspected. |
| **Destruction** | Verifiably delete/destroy key copies and material when no longer needed. | Execute only when aligned with retention schedules, deletion requests, legal obligations, and recoverability. |

A key may have multiple versions. **The version used for new data** and **versions retained to read old data** are two distinct states. Never delete an old version until you are certain no valid ciphertexts or backups depend on it.

### 4.1. Defining Key Scope

Choose scope based on *blast radius* (extent of impact if a key is compromised), independent deletion capability, and administrative cost:

- **One DEK for the entire system:** easy to implement, but a key compromise can affect every record; makes per-person cryptographic deletion difficult.
- **DEK per tenant or dataset:** improves customer/data-group isolation, though key destruction affects that entire scope.
- **DEK per object/record:** supports isolation and selective key destruction, in exchange for increased metadata, key count, and rotation work.

This partitioning must remain consistent across copies, backups, search indexes, reports, exports, and third-party systems. Sharing a single KEK does not automatically break isolation if DEKs are separate and usage permissions are properly designed, yet **destroying a shared KEK** will affect multiple DEKs.

### 4.2. Rotation Does Not Mean Key Destruction

Two operations must be distinguished:

1. **KEK rotation / DEK rewrap:** create or use a new KEK version to re-wrap DEKs. Data content does not necessarily need to be re-encrypted if the DEK remains unchanged.
2. **DEK rotation / data re-encryption:** generate a new DEK and re-encrypt the content; required when a DEK is suspected of compromise or to reduce the volume of data protected by one DEK.

Some KMS providers rotate KEK versions automatically yet do **not** automatically re-encrypt all ciphertexts. When making changes, test reading legacy data, evaluate rollback capability, inspect backups, and maintain a migration roadmap for all related data.

Rotation intervals must be based on data classification, key purpose, data volume, usage duration, contractual/regulatory constraints, and the threat model. **There is no single fixed day count suitable for every system.** Out-of-band rotation must be triggered when key compromise is suspected, permissions were misconfigured, personnel/partners change, or cryptographic flaws are discovered.

## 5. Key Usage Permissions and Separation of Duties

The focus is not only on who can **view** key material, but also on who can **invoke decryption functions**. Authentication, authorization, and data controls must be enforced in both the application and KMS.

| Role | Permissions that should be granted | Permissions to restrict |
| --- | --- | --- |
| **Data-processing application** | Encrypt/decrypt with the permitted keys, data, environment, and tenant. | Exporting root keys, administering key policies, arbitrarily decrypting all tenants. |
| **Platform / KMS administration** | Configure, rotate, monitor, and recover per duties. | Accessing business plaintext without an approved justification. |
| **Security team** | View policies, alerts, access logs, and audits. | Bulk decryption privileges merely for monitoring. |
| **Privacy / data governance team** | Define purposes, retention schedules, deletion requests, sharing, and impact assessments. | Accessing keys or plaintext outside necessary procedures. |

Implementation measures:

- Use **least privilege**, per-environment service accounts, strong authentication, and short-lived workload identities; separate **production**, **staging**, and **development**.
- Separate *key administration*, *key usage*, and *data read* permissions. High-risk actions like deleting keys or modifying policies require appropriate approval workflows.
- Bind permission conditions to purpose and data scope; for instance, a payment processing service has no permission to decrypt health records or other tenants.
- Establish time-bound emergency access (**break glass**) with logging and post-event review; revoke once the need ends.
- Periodically review inactive accounts, unexpectedly broadened permissions, mispointed key aliases, and third-party integrations.

**KMS does not replace business access control:** if an application holds permissions to decrypt every record, an API authorization flaw can still expose data. Both control layers must reinforce each other.

## 6. Key Management Across the Personal Data Lifecycle

In Privacy by Design, key decisions begin **before data is collected**. The following checklist table can be used at each stage:

| Data stage | Design question | Key-related measure |
| --- | --- | --- |
| **Purpose specification / collection** | Is this field truly necessary? What is its sensitivity? | Do not encrypt and over-collect; classify data before selecting key tiers. |
| **Storage** | Who needs to decrypt and for how long? | Scoped DEK/KEK, KMS, monitoring, and separation of duties. |
| **Use / analytics** | Is full plaintext needed? | Decrypt on demand, return minimal fields; consider tokenization, masking, or aggregated data. |
| **Sharing / transfer** | Which data does the recipient need, and for how long? | Transmit via protected channel; scope permissions/key wrapping per recipient, never send secret keys over the same unprotected channel. |
| **Retention / backup** | How long must it be kept? Which copies depend on the key? | Inventory ciphertexts, keys, versions, and backups; set appropriate deletion schedules. |
| **Deletion / expiration** | Is there a valid deletion request? Are there retention obligations? | Delete records and related copies; consider cryptographic erasure where design permits. |
| **Incident response** | Which keys/records were affected, and who decrypted them? | Revoke permissions, rotate keys, assess access history and privacy impact. |

### 6.1. Encryption, Masking, and Anonymization Are Not the Same

- **Encryption:** transforms plaintext into ciphertext decryptable with the appropriate key. Encrypted data generally remains personal data when linkability/identity recovery remains possible.
- **Masking:** obscures part of a value in UIs, logs, or test data, e.g., displaying a phone number as **09******42**. Masking does not protect the underlying original if the backend or users can still retrieve plaintext.
- **Tokenization/pseudonymization:** replaces identifying values with representative codes; the mapping table or reverse-linking capability must still be protected.
- **True anonymization:** requires assessing re-identification likelihood within a specific context; encryption, masking, or tokenization do not inherently make data anonymous.

A good option may be **not decrypting at all**: summary reports only need counts, customer support only needs the last four digits, or test environments use synthetic data.

### 6.2. Data Subject Rights and Cryptographic Erasure

**Cryptographic erasure (crypto-shredding)** renders ciphertext undecryptable by destroying the appropriate key. This approach achieves its goal only when it can be verified that:

1. The data scope requested for deletion is protected by a dedicated key, not shared with data that must be retained.
2. No readable plaintext, key caches, exports, log entries, or copies exist outside the destroyed key's scope.
3. All key copies, backups, and recovery mechanisms have been handled per policy; no other key version can still decrypt it.
4. Deletion does not violate mandatory retention requirements, legal obligations, or legal hold states.

Therefore, **deleting a key does not always equal deleting all personal data**. If multiple users share a DEK, destroying that DEK wipes access for the entire group; if plaintext still exists in a secondary store, crypto-erasure is incomplete. Procedures for fulfilling deletion requests must inventory source systems, replicas, backups, shared data, and deletion execution schedules.

## 7. Key Monitoring, Auditing, and Incident Response

The system should log at minimum: service/request identity, key action, timestamp, key ID and version, allow/deny outcome, environment, tenant, or permitted scope. **Never log plaintext, unwrapped DEKs, access tokens, or sensitive data**. Define log retention policies appropriate for auditing purposes.

Signals requiring alerts include:

- Sudden spikes in decryption calls, from new identities, unusual tenants, or outside expected hours.
- Changes to key policies, key export permissions, key deletion/disabling, or authorized principals.
- Mass failed accesses or attempts to use old key versions after a transition period.
- Keys nearing end-of-life, ownerless keys, unrestorable backups, or KMS latency exceeding thresholds.

**If key compromise is suspected**, incident response should proceed in a logical order:

1. **Stop ongoing access:** revoke sessions, service identities, or related KMS permissions; consider disabling the key based on operational continuity impact.
2. **Contain:** identify key type, version, ciphertext scope, tenants, personal data, and exposure window; correlate application and KMS logs.
3. **Restore protection:** generate new keys, switch to encrypting new data, and rewrap/re-encrypt affected data depending on compromise severity; do not assume rotating the KEK alone suffices.
4. **Assess privacy impact:** determine potentially accessed data, impact severity, and notification/remediation obligations under applicable laws, contracts, and internal procedures.
5. **Root cause review:** close the key exposure vector, tighten permissions, test recovery, and add detection capabilities.

Accurately assessing the scope of data exposure must account for **the possibility that the attacker already decrypted data before permissions were revoked**. Revoking a key only blocks future operations; it does not retract plaintext already copied.

## 8. Design Example: Customer Profiles on a Multi-Tenant Platform

Suppose an application stores **full name, email, phone number, and support request history** for customers belonging to multiple enterprises. Users can request to view or delete their data per policy; support teams only need to see partial information.

**Recommended design:**

1. **Minimize collection:** store only fields needed for functionality and define retention periods by purpose. Do not store profile copies in debug logs.
2. **Scope isolation:** encrypt sensitive fields at the application layer with per-record or per-object DEKs if independent deletion is needed; KEK in KMS; namespaces/permissions bound to the tenant.
3. **Access permissions:** support staff see display name and masked phone number; operations needing the full phone number require business authorization and logging.
4. **Sharing:** when integrating a notification partner, transmit only approved fields over a secure channel; never hand over KEK/DEK keys for the partner to decrypt the data store directly.
5. **Retention and deletion:** deletion requests trigger deletion of records, indexes, and related exports; if using independent keys, evaluate crypto-erasure and handle restorable backups; record proof of deletion without sensitive content.
6. **Key rotation:** when KEKs rotate periodically, rewrap DEKs; if a record's DEK is suspected of compromise, re-encrypt that record with a new DEK; verify reading old data before destroying old keys.

**Illustrating two bad decisions:**

- All tenants share a single key and the same service account with permission to decrypt everything. An API vulnerability in tenant A could lead to exposing tenant B's data.
- The system deletes the DEK after deleting a profile from the database, yet manually exported CSV files containing plaintext still remain. The deletion request has not been completely fulfilled.

**When is a Privacy Impact Assessment required?** When the system processes personal data posing significant risk—such as large scale, sensitive data, multi-party sharing, or architectural changes increasing identity linkability—the responsible team must conduct an impact assessment per applicable regulations and procedures. The assessment must describe data flows, purposes, accessing parties, key management, residual risks, and mitigating controls; not merely state that the data is encrypted.

## 9. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Hardcoding keys, accidentally committing keys, or logging keys | Keys are easily copied unintentionally. | Use KMS/secrets manager, secret scanning, log restrictions, and rotate immediately upon exposure. |
| Using the same key across multiple purposes, environments, or too many tenants | A single key exposure causes widespread impact. | Separate keys by purpose and environment; consider isolation per tenant/object. |
| Developing custom algorithms or reusing AES-GCM nonces | Can break confidentiality or integrity. | Use evaluated cryptographic libraries, proper APIs, and verify nonce strategies. |
| Granting overly broad KMS decryption permissions | Compromised app principals read more data than intended. | Combine IAM/KMS with record-level and business-purpose authorization. |
| Rotating keys and immediately deleting old versions | Unable to decrypt historical data or backups. | Manage versions, inventory dependent ciphertexts, migrate, and test restoration before destruction. |
| Treating encryption as equivalent to anonymization/deletion | Mishandling personal data responsibilities. | Continue enforcing retention limits, data subject requests, and re-identification assessments. |
| Uncontrolled backup keys, untested recovery | Key leaks through side channels or data loss during recovery. | Authorize backups, control copies, and rehearse recovery with test data. |
| Only encrypting disks while ignoring decryption permissions in the app | Compromised app accounts can still read plaintext. | Add application-level controls, least-privilege access, and decryption monitoring. |

## 10. Pre-Production Checklist

- [ ] Clearly define processing purposes, personal data categories, and retention limits; eliminate unnecessary fields.
- [ ] Select appropriate algorithms/libraries, define DEK/KEK, data scope, and key versions.
- [ ] Store and manage keys in a dedicated system with least privilege; separate environments and roles.
- [ ] Do not store plaintext keys, secrets, or unnecessary personal data in logs, source code, or deployment artifacts.
- [ ] Design read/write flows, business permission checks, encrypted data authenticity, and decryption error handling.
- [ ] Establish processes for KEK rotation, DEK rewrap, and data re-encryption when needed; verify legacy data readability.
- [ ] Maintain retention schedules, backup inventories, deletion procedures, and crypto-erasure verification criteria if applicable.
- [ ] Record appropriate audit logs, alert on anomalous operations, and maintain key-compromise response procedures.
- [ ] Rehearse controlled recovery, assess multi-tenant impact, and assign operational ownership.
- [ ] Conduct a privacy impact assessment if the processing activity requires one.

## 11. Self-Check Questions and Exercise

**Question 1.** Why can data using AES-GCM still be exposed if KMS permissions are overly broad?

*Hint:* distinguish algorithm strength from the ability of users/applications permitted to invoke decryption and read original data.

**Question 2.** When rotating a KEK, is it mandatory to re-encrypt every record with a new DEK? When is re-encryption needed?

*Hint:* distinguish rewrapping a DEK from replacing a DEK, and consider the case where DEK material is suspected of compromise.

**Question 3.** A customer requests profile deletion. If the system uses per-tenant DEKs, can the DEK be destroyed to delete only that customer's profile?

*Hint:* whose data does the DEK scope cover, and do any other plaintext copies exist?

**Applied exercise:** design key management for an HR records system where HR can view entire records while direct managers only view job-relevant information. Describe: data classification, DEK and KEK scope, roles and decryption permissions, key rotation flow, workflow for fulfilling valid deletion requests, KMS unavailability scenario, and how to conduct a privacy impact assessment.

**Conclusion:** good key management combines sound cryptographic design, controlled authorization, auditable operations, and lifecycle governance of personal data. Only by knowing who can decrypt which data, for what purpose, for how long, and how to safely revoke decryption capability does a system genuinely realize Privacy by Design.
