# What Is Key Management?

> **Chapter:** Key Management Fundamentals  
> **Scope:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS

## 1. Why Does a System Need Key Management?

Encryption transforms readable data (plaintext) into data that is unintelligible without the appropriate key (ciphertext). However, the security level of data does not depend solely on the encryption algorithm: if an attacker obtains the key, they can decrypt the data even if the system is using a strong algorithm.

Consider a service that stores customer information:

- The database stores information encrypted with AES-256-GCM.
- The application needs the key to decrypt when processing valid requests.
- If the key is hardcoded in the source code, a leaked copy of the source code can expose the data as well.
- If the key resides on only one server and that server fails with no recovery capability, the data may never be decryptable again.
- If an employee has lost access rights but still holds a copy of the key, deleting the employee's account is not enough to prevent access to old data.

Therefore, protecting encrypted data requires managing keys **throughout the entire key lifecycle**, rather than stopping at algorithm selection.

**Key management (cryptographic key management)** is the set of processes, policies, technical mechanisms, and operational responsibilities to **generate, provision, store, use, authorize, monitor, rotate, revoke, retain for decrypting legacy data, and destroy keys** in a controlled manner.

Two objectives must be achieved simultaneously:

1. **Security:** Only authorized principals and services can use a key for its authorized purpose.
2. **Controlled availability:** The system can still perform valid cryptographic operations, recover after incidents, and read data within its retention period.

If you focus only on security and accidentally delete a key, data becomes unrecoverable. If you focus only on availability and copy keys indiscriminately, the risk of leakage increases sharply.

## 2. What Does Key Management Manage?

A **cryptographic key** is a value used by a cryptographic algorithm to encrypt, decrypt, generate a signature, verify a signature, or derive other key material. Keys must be distinguished from related components:

| Component | Purpose | Key Management Considerations |
| --- | --- | --- |
| **Symmetric key** | The same secret key is used for both encryption and decryption, e.g., AES | Keep secret, control usage permissions, expiration, and key versions |
| **Asymmetric key pair** | A public key and a private key; e.g., RSA, ECC | Protect the private key, distribute the public key reliably |
| **Signing key** | Private key creates signatures; public key verifies | Signing permissions, signature provenance, compromised or revoked keys |
| **Data Encryption Key (DEK)** | Directly encrypts application data | Data scope, lifetime, ciphertext, and accompanying authentication information |
| **Key Encryption Key (KEK)** | Wraps/encrypts a DEK to avoid storing the DEK in plaintext | Wrapping and unwrapping permissions, KEK versions, recovery |
| **Digital certificate** | Binds a public key to an identity through a trust mechanism | Certificate validity period, trust chain, certificate revocation |

**Passwords, access tokens, API keys, and database passwords** are also secrets that need protection, but they are not necessarily cryptographic keys. A *secret management* system typically manages these secrets; a *key management* system focuses on the lifecycle and operations involving cryptographic keys. The two systems can integrate, but their functions should not be conflated.

Similarly, **password hashing** is not reversible encryption. User passwords should be processed using a dedicated password hashing algorithm (such as Argon2id, bcrypt, or scrypt) with appropriate parameters; do not store passwords by encrypting them with a shared key and treating that as a replacement.

## 3. The Lifecycle of a Cryptographic Key

A good design must answer: who generates the key, who uses it, where the key lives, when it must be replaced, whether old data remains readable, and when it is permitted to be destroyed?

~~~mermaid
flowchart LR
    A[Define purpose and policy] --> B[Generate key]
    B --> C[Provision and activate]
    C --> D[Store and use]
    D --> E[Rotate or replace]
    E --> D
    D --> F[Retire or revoke]
    F --> G[Controlled retention if old data remains]
    G --> H[Destroy key when no dependencies remain]
~~~

### 3.1. Defining Purpose, Algorithm, and Scope

Before generating a key, clearly determine:

- Is the key for **data encryption**, **digital signing**, **TLS**, **key wrapping**, or another purpose?
- Which system, environment, customer, or dataset does the key belong to?
- Which services are allowed to **encrypt/decrypt/sign/verify**? Is it necessary to separate permissions by operation?
- What are the expected lifetime, rotation cycle, legacy data reading requirements, and disaster recovery capabilities?

The same key should not be used for multiple independent purposes. Separating keys by role, environment, and data scope reduces the blast radius when a key is compromised.

### 3.2. Key Generation

Keys must be generated by an appropriate cryptographic randomness source (**CSPRNG**) or a key derivation process designed for that purpose. Do not generate keys from system time, sequential numbers, fixed strings, or a general-purpose random number generator.

For example, a Java application can use **KeyGenerator** with the AES algorithm and a cryptographic randomness source provided by the platform. In real systems, generating and holding high-level keys should be handled by a KMS or HSM when appropriate.

~~~java
// Illustrative example: generating an AES key for local data encryption.
// In a KMS architecture, prefer the KMS DEK generation API when envelope encryption is needed.
KeyGenerator generator = KeyGenerator.getInstance("AES");
generator.init(256);
SecretKey dataKey = generator.generateKey();
~~~

The pattern above only illustrates **how to generate** a key; it does not address storage, access control, key wrapping, or clearing key material in memory. Those requirements are the core of key management.

### 3.3. Provisioning, Activation, and Distribution

A key or permission to use a key must be granted to the right principal. If key material must be transmitted, the transport channel must be protected and the recipient must be authenticated. For keys with high protection requirements, prefer invoking cryptographic operations through a KMS/HSM service rather than exporting the key to multiple machines.

A system typically grants permissions to a **service identity** (workload identity/service account) with specific permission policies attached, rather than using a single shared administrative account for all applications.

### 3.4. Storage and Use

Keys must be protected **at rest**, **in transit over the network**, and **in use in memory**. Several principles:

- Do not embed secret keys in source code, container images, committed configuration files, documentation, or logs.
- Separate the roles of key administrator and key-using service; follow the **principle of least privilege**.
- Restrict exporting secret key material; prefer keys that cannot be exported outside the protection boundary whenever possible.
- Keep plaintext DEKs in memory only as long as needed for the required operation, reducing uncontrolled caching.
- Attach **key ID/version**, purpose, owner, state, and operation logs to each key.

**Note:** encrypting a key when storing it in a database merely shifts the problem to the question "where is the key used to encrypt that key protected?". Therefore, an appropriate **trust boundary** such as a KMS/HSM is needed, rather than storing the root key next to the ciphertext with the same access permissions.

### 3.5. Rotation and Replacement

**Rotation** introduces a new key version into use according to policy or when risk is detected. A typical process:

1. Create a new key version and verify access permissions.
2. Switch **new encryption** operations to the new key.
3. Retain the ability to decrypt old data using the appropriate key version for as long as needed.
4. Plan to rewrap DEKs or re-encrypt old data if security objectives require it.
5. Retire and destroy the old version after confirming no dependencies remain.

Rotation **does not automatically** re-encrypt all old data, nor does it automatically revoke copies of a key that have already leaked. If a key is compromised, assess the data scope, replace the key, re-encrypt when needed, revoke permissions, and investigate access.

### 3.6. Retirement, Revocation, Retention, and Destruction

Distinguish the following states:

| State/Action | Practical Meaning |
| --- | --- |
| **Disable / suspend** | Temporarily blocks operations using the key; usually recoverable |
| **Retire** | Stops use for new data or signatures; the key may still be needed to read old data |
| **Revoke** | Revokes permissions, trust, or validity according to the applicable mechanism; digital certificates in particular have a certificate revocation process |
| **Destroy / delete** | Destroys key material according to policy; may make dependent data unrecoverable |

When an encryption key is irreversibly destroyed and no usable copy remains, data that could only be decrypted with that key can become unreadable: this is the principle of **cryptographic erasure**. However, to claim effective deletion, one must account for key copies in backups, caches, snapshots, other environments, and any plaintext data copies that already exist.

Do not destroy an old key version just because "a new key is already in use" if backups, long-lived records, or partners still need to decrypt data protected by that version.

## 4. Three Common Architectural Components: KMS, HSM, and Envelope Encryption

### 4.1. What Is a KMS?

A **Key Management Service (KMS)** provides APIs and policies to create, manage, and use keys. Depending on the product, a KMS may support:

- Key creation and management of versions, states, and lifecycles;
- Identity and permission control such as encrypt, decrypt, generate data key, sign;
- Audit logging and integration with alerting systems;
- Automated rotation, disabling workflows, or scheduled deletion;
- Protecting keys using HSM infrastructure or other security mechanisms.

A KMS **does not by itself guarantee** application security: overly broad permission policies, misconfigurations, source code logging plaintext, or storing plaintext DEKs can still cause data exposure.

### 4.2. What Is an HSM?

A **Hardware Security Module (HSM)** is dedicated hardware that provides a protective boundary for key material and cryptographic operations. The device can generate keys, hold private keys/high-level keys inside a protected region, and perform encryption or signing without exporting secret keys.

A KMS is a **management service/process**, whereas an HSM is a **hardware protection component**; a KMS may use an HSM behind the scenes. Not every system needs to operate its own HSM. The decision depends on security requirements, compliance, cost, latency, and the required level of key control.

### 4.3. What Is Envelope Encryption?

When encrypting large volumes of data, applications typically do not send every byte through the KMS. Instead, two key tiers are used:

- **DEK (Data Encryption Key):** a symmetric key used to encrypt content directly, e.g., AES-GCM.
- **KEK (Key Encryption Key):** a higher-level key in the KMS/HSM used to wrap the DEK.

~~~mermaid
flowchart TD
    APP[Authorized application] -->|Request DEK generation| KMS[KMS/HSM holding KEK]
    KMS -->|Temporary plaintext DEK + wrapped DEK| APP
    APP -->|Encrypt with DEK| DATA[Ciphertext + nonce + tag + metadata]
    APP -->|Store wrapped DEK| WDEK[Wrapped DEK + key ID/version]
    DATA --> STORE[(Data store)]
    WDEK --> STORE
~~~

**Encryption flow:**

1. The application authenticates to the KMS and is authorized to generate or wrap a DEK.
2. The KMS creates/issues a DEK and a version of the DEK wrapped by the KEK. In some designs, the APIs or data flows differ; follow the contract of the KMS in use.
3. The application uses the **plaintext DEK in memory** to encrypt the data with an authenticated encryption algorithm, such as AES-GCM.
4. The application stores **ciphertext + nonce/IV + authentication tag + wrapped DEK + key ID/version** and required metadata; it does not store the plaintext DEK.
5. The application minimizes how long the plaintext DEK stays in memory.

**Decryption flow:** the application retrieves the wrapped DEK and metadata, calls the KMS to unwrap/decrypt if authorized, and uses the returned DEK to decrypt and verify the tag. If the ciphertext or authentication information has been tampered with, the authenticated decryption operation must fail.

With AES-GCM, **the nonce/IV must never be reused with the same key**. In practice, a 96-bit random IV is often used with processes controlling the number of encryptions per key and collision risk, or a nonce generation scheme that guarantees uniqueness. **AAD (Additional Authenticated Data)** must be handled properly if you want to bind the ciphertext to a tenant ID, record ID, format version, or corresponding context; during decryption, the exact AAD used during encryption must be provided.

A payload design might look like this (illustrative, not a mandatory standard):

~~~json
{
  "formatVersion": 1,
  "algorithm": "AES-256-GCM",
  "kekKeyId": "customer-data-key",
  "kekVersion": "v3",
  "wrappedDek": "<base64>",
  "nonce": "<base64>",
  "ciphertextAndTag": "<base64>",
  "aadContext": {
    "tenantId": "tenant-42",
    "recordId": "record-1001"
  }
}
~~~

When **rotating a KEK**, DEKs can be **rewrapped** under the new KEK without re-encrypting all data, if the architecture and APIs allow it. When **replacing a DEK**, data protected by the old DEK typically needs to be decrypted and re-encrypted with the new DEK. The two operations have different costs and security implications.

## 5. An End-to-End Example in a Real Application

Suppose a **Customer Profile** service stores customers' personal identification numbers. The system is multi-tenant, uses a shared database, and uses a centralized KMS.

**When writing data:**

1. The service authenticates using a workload identity; policy allows generating a DEK under the KEK for the right environment.
2. The service generates a new DEK for the chosen scope (e.g., per record or per data group depending on design).
3. The service encrypts sensitive fields using AES-GCM, using tenant ID and record ID as AAD.
4. The service stores the ciphertext, nonce, tag, wrapped DEK, key ID, and format version.
5. The service logs only the request ID, outcome, and appropriate error codes; it does not log the DEK, plaintext, or sensitive identification details.

**When reading data:**

1. The business layer checks authorization to view customer information.
2. The service retrieves the record's corresponding ciphertext and wrapped DEK.
3. The KMS verifies the service identity and unwrap permission, while logging the key usage event.
4. The service decrypts using AAD matching the current tenant and record. If ciphertext is swapped between tenants, tag verification will fail when AAD is used properly.
5. The service returns plaintext **only to the authorized processing flow**, avoiding long-lived plaintext caching or forwarding to logs/tracing.

**When a key is suspected of compromise:** the operations team identifies which key and version are involved, blocks invalid usage permissions, reviews KMS logs and affected data, prepares a new key, replaces DEKs/KEKs and re-encrypts as needed, and handles the old key's lifecycle. Automated rotation does not replace an incident response process.

The example shows there are **two independent control layers**: business authorization decides *who can view customer information*; KMS authorization decides *which workload can use the key*. Having KMS decrypt permission does not by itself prove that the end user is authorized to view the record.

## 6. Key Access Control and Auditing

In practice, key management failures more often begin with permissions and operational processes than with AES or RSA being broken.

### 6.1. Least Privilege and Separation of Duties

A reference role model:

| Role | Recommended Permissions | Permissions to Restrict |
| --- | --- | --- |
| Data-writing service | Encrypt / GenerateDataKey on properly scoped keys | Deleting keys, modifying policies, accessing other tenants' keys |
| Data-reading service | Decrypt/Unwrap within approved scope | Key administration, unrestricted unwrapping of all keys |
| Key administrator | Creating keys, managing policies, rotation, states | Reading business plaintext if unnecessary |
| Security auditor | Reading policy configurations and logs | Using keys to decrypt or modifying policies |
| Emergency recovery process | Time-bounded, controlled, and audited special permissions | Permanent shared permissions without audit trails |

Do not use a single identity for both the application and key administration. Restrict wildcard permissions, require strong authentication for sensitive administrative operations, and verify permissions across IAM, key policies, and data access controls.

### 6.2. Logging and Monitoring

Events that should be traceable include: key creation/import, policy changes, state changes, rotation, key usage requests (as supported by platform logging), permission-denied failures, scheduled deletion, and key recovery.

For each event, typically record **timestamp, caller identity, operation type, key ID, outcome, request source, and correlation/request ID**. Logs must be protected from unauthorized modification/deletion and have a clear retention policy.

Examples of alarming signals:

- A service that normally only encrypts suddenly issues bulk decryption calls.
- A key policy is broadened to unrelated accounts or environments.
- An unusual spike in failed decryption requests or permission denials.
- Key disable/delete operations occurring outside an approved change process.

**Never put secret keys, plaintext DEKs, access tokens, or plaintext into logs**, including audit system logs.

## 7. Risks of Improper Key Management

| Mistake | Possible Consequences | Mitigation |
| --- | --- | --- |
| Hardcoding keys in source code or container images | Anyone with a copy of the source/image can extract the key | Proper KMS/secret store, leak scanning, revoke and replace exposed keys |
| Storing the KEK alongside ciphertext with the same permissions | Compromising the data store exposes both ciphertext and key | Separate security boundaries, use KMS/HSM and distinct IAM |
| All services sharing one key | A single leak spreads across multiple systems, tenants, or environments | Separate keys by purpose, data, and environment |
| Granting overly broad decrypt permissions | A compromised account can decrypt large volumes of data | Least privilege, access conditions, behavioral monitoring |
| Rotating keys without considering old data | Old data becomes undecryptable or remains exposed | Plan versioning, rewrap/re-encrypt, and legacy read capability |
| Deleting keys before checking backups | Unrecoverable data loss | Dependency checks, deletion schedules, recovery drills |
| Reusing a nonce with the same AES-GCM key | Breaks GCM security assumptions, potentially leaking information | Unique nonce generation policy and DEK usage limits |
| Not storing key ID/version in metadata | Unable to tell which key to use for decryption after rotation | Store version metadata alongside ciphertext |
| No auditing or alerting | Hard to detect abuse, hard to investigate incidents | Immutable auditing where possible, anomaly alerts |
| Protecting keys only on disk | Plaintext/DEK exposed via memory dumps, debugging, or logs | Minimize key retention time, control runtime environment and observability data |

## 8. Design Decisions to Clarify

**Choosing key boundaries:** each environment (dev, staging, production) should have separate permissions and keys. For multi-tenancy, consider per-tenant keys or strict context controls; base the decision on threat model, scale, cost, and operational capability.

**Choosing where cryptography runs:** application-level encryption protects data against certain database exposure scenarios; disk/database encryption protects the storage layer but may not protect data from a compromised application account. Multiple layers can be combined.

**Choosing availability and recovery:** you must know how the application behaves if KMS loses connectivity, whether DEK caching is allowed and for how long, whether keys/backups can be restored across regions, and who is authorized to restore. Do not manually copy private keys or KEKs across regions "just to be safe" without a copy protection policy.

**Choosing a rotation strategy:** policy should be based on risk, regulatory/internal requirements, algorithm and KMS capabilities, and the volume of data requiring re-encryption. Distinguish scheduled rotation from key compromise response. Do not treat a fixed interval as a guarantee of security for every system.

**Choosing a deletion policy:** define data retention periods, destruction responsibilities, controlled recovery mechanisms, and conditions confirming no dependent data remains before destroying key material.

## 9. Implementation Checklist for Engineers

Before releasing an encryption feature to production, ask yourself:

- [ ] What data/operations need protection? What are the threats and trust boundaries?
- [ ] Are the algorithm, purpose, scope, and owner identity of each key clearly defined?
- [ ] Are keys generated by a secure cryptographic source and protected by KMS/HSM or an appropriate solution?
- [ ] Are encrypt, decrypt, sign, and admin permissions separated and granted at least privilege?
- [ ] Does the application avoid storing plaintext keys in source, logs, configs, records, and backups?
- [ ] Does the payload contain necessary metadata: key ID, version, algorithm/format, nonce, tag, wrapped DEK, and AAD context?
- [ ] Does rotation preserve legacy data readability; do rewrap and re-encrypt have separate procedures?
- [ ] Are there procedures for disabling, revoking, responding to key compromise, recovery drills, and key destruction?
- [ ] Are auditing and anomaly alerting active without exposing secrets?
- [ ] Has the system been tested for KMS errors, wrong permissions, tampered ciphertext, disabled old keys, and lost connectivity?

## 10. Self-Check Questions

**1. Why is AES-256 encryption not enough to conclude data is secure?**  
Because the key can leak through source code, configuration, overly broad usage permissions, or memory; additionally, there is the risk of losing the key and making data unreadable.

**2. Are KMS and HSM the same thing?**  
No. A KMS is a service/mechanism for managing keys and usage policies. An HSM is a device that protects key material and performs cryptographic operations; a KMS can be built on top of an HSM.

**3. When rotating a KEK, is it mandatory to re-encrypt all data?**  
Not necessarily. In envelope encryption, DEKs can be rewrapped under the new KEK. If an old DEK is compromised or direct data-protecting keys must be replaced, decrypting and re-encrypting the data may be required.

**4. Why should old keys not be deleted immediately after rotation?**  
Backups and older ciphertexts may still need that key for decryption. Destroy only after thoroughly checking dependencies and retention policies.

**5. If a service has KMS Decrypt permission, can users calling the service automatically view all data?**  
No. Application access control over users and data must be enforced separately from the service's key usage policy.

## Key Takeaways

Key management is **governing the entire lifecycle and usage permissions of cryptographic keys**. A sound encryption architecture combines appropriate algorithms, securely generated keys, protection boundaries such as KMS/HSM, envelope encryption when needed, least-privilege policies, audit logs, planned rotation, and revocation/destruction capabilities that avoid unintended data loss.
