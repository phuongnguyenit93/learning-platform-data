# Key Security Objectives

## 1. Why Must Cryptographic Keys Be Protected?

A cryptographic key is a value used by a cryptographic algorithm to encrypt, decrypt, generate or verify digital signatures, authenticate messages, and perform many other security operations. A system's security depends not only on strong algorithms, but also on how keys are generated, stored, used, and retired at the end of their lifecycle.

For example, a database containing complete customer records may have been encrypted using AES-256-GCM. However, if the decryption key is hardcoded directly in source code, anyone holding a copy of the database and source code can still read the data. Conversely, if the key is permanently lost, the organization may never recover the data even though the ciphertext remains intact.

In the **Key Management Fundamentals** chapter, the central question of this lesson is: **when is a key considered secure—which properties must be guaranteed, against which risks, and through which controls?** These objectives form the basis for designing key management across symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, and envelope encryption.

> **Foundational principle:** Cryptographic data protection is meaningful only when the system protects the keys that must remain secret, authenticates the keys that must be trusted, and controls who is authorized to use keys for what purpose.

## 2. Objectives Depend on Key Type

Not every key requires the same kind of secrecy. Determine a key's function before setting its security objectives.

| Key Type | Role | Priority Objectives |
| --- | --- | --- |
| **Symmetric key** (e.g., AES key) | Same secret used for encryption and decryption, or as input to a MAC | Keep secret; preserve integrity; restrict usage permissions; maintain recoverability when needed |
| **Private key** | Decryption in certain asymmetric schemes or generating digital signatures | Keep secret; prevent unauthorized signing/decryption; ensure key belongs to the rightful principal |
| **Public key** | Verifying signatures or encrypting to the corresponding private key holder | Ensure authenticity, integrity, and accurate binding to identity; normally does **not** need secrecy |
| **Data Encryption Key (DEK)** | Encrypting application data | Protect key in plaintext; keep separate from encrypted data; control data scope and decryption rights |
| **Key Encryption Key (KEK)** | Encrypting or wrapping other keys | Restrict extraction, usage, and modification; protect the many DEKs depending on the KEK |

A common design mistake is requiring a public key to be kept secret while failing to verify whether that public key truly belongs to the partner. An attacker can substitute a partner's public key with their own to deceive the system. Therefore, **public key authenticity** is usually more important than its secrecy.

## 3. Core Security Objectives

### 3.1. Confidentiality

Secret keys and private keys must only be exposed to components that genuinely need to use them, for the minimum duration and scope. Keys must be protected across all three states:

- **At rest:** Never leave plaintext keys in source code, Git, config files, databases, backups, or VM images. Keys can be stored wrapped by a KEK while keeping the KEK inside a KMS/HSM.
- **In transit:** Use authenticated and encrypted channels such as appropriate TLS; verify the recipient before provisioning or transmitting key material.
- **In use:** Minimize bringing plaintext keys outside secure boundaries. If an application must process a key in memory, restrict lifetime, process access rights, dump generation, and logging. Zeroing byte arrays after use helps in some situations, yet does not guarantee clearing every copy created by the runtime.

A KMS (Key Management Service) helps manage keys, access policies, and cryptographic operations; an HSM (Hardware Security Module) is a hardware component dedicated to protecting key material and performing cryptographic operations inside a controlled boundary. **Using KMS/HSM does not automatically protect against all abuse:** a compromised application that still holds permission to call decryption operations can continue extracting plaintext data.

### 3.2. Integrity

Keys and accompanying information must not be altered, replaced, or swapped unintentionally. Protecting key material alone is insufficient: the system must also protect **key identifier, version, purpose, owner, state, and access policies**.

For example, if customer A's ciphertext is attached to customer B's record and the application lacks context binding, the data could be decrypted in the wrong place. Authenticated encryption (AEAD), such as AES-GCM, verifies ciphertext/tags and additionally authenticates associated data (AAD) like tenant ID, record ID, or intended purpose. A KMS supporting encryption context can also bind wrap/unwrap operations to context, depending on service features.

For public keys, verifying a signature against **just any key** is insufficient to authenticate the signer. You must verify key provenance and a trustworthy binding between the key and identity (e.g., certificate chains and proper certificate issuance/revocation processes).

### 3.3. Availability and Recoverability

Authorized principals must be able to execute cryptographic operations when business operations require them. If a decryption key is lost, data recoverability may be lost along with it; if the KMS goes down, dependent services may fail to process requests.

Typical controls include:

- Designing KMS/HSM availability, network connectivity, and policies to match system recovery needs.
- Key backup or recovery mechanisms protected at a level commensurate with the primary key; test recovery periodically, including permissions and operational procedures.
- Dependency management: knowing which DEKs are protected by which KEKs, and which versions remain needed to read legacy data.
- Requiring approval workflows and appropriate waiting periods before disabling/deleting critical keys.

**Availability does not mean granting broader permissions.** When KMS fails, systems must never silently skip permission checks or persist secret keys long-term in less secure locations. Some systems may use short-lived key caching, yet must explicitly evaluate time limits, data scope, memory leakage risks, and impact on permission revocation.

### 3.4. Authenticity and Provenance

The system must be able to answer: *Who or what component generated this key? Which entity does it belong to? Am I using the right key?*

Keys should be generated by a cryptographically suitable random number generator (CSPRNG) or inside a trusted KMS/HSM, with key lengths and algorithms meeting security requirements. Never use guessable strings, timestamps, ordinary random functions, or raw passwords as AES keys.

When distributing public keys or certificates, verify trust chains, identities, and intended usage. When receiving keys from another system, authenticate the source and verify integrity before placing them into use.

### 3.5. Authorization and Usage Control

A key can remain secret yet still be **abused**: a compromised account calls bulk decryption APIs, an employee uses a signing key to issue unauthorized signatures, or a service attempts to decrypt another tenant's data.

Therefore, distinguish **permission to access key material** from **permission to perform operations using the key**. A KMS/HSM can keep keys non-exportable while still allowing policy-governed cryptographic operations. Key mechanisms include:

1. **Least privilege:** Grant only the exact actions needed, such as Encrypt, Decrypt, Sign, or Verify.
2. **Separation of duties:** Policy administrators, operators, and key-using applications do not automatically hold each other's full permissions.
3. **Identity and context binding:** Use workload identity, environment, tenant, data type, and policy conditions to constrain requests.
4. **Key separation by purpose:** Avoid using the same key across unrelated algorithms, environments, or purposes; separate encryption keys from signing keys, and production from development.
5. **Restrict key export:** Prefer operations inside HSM/KMS whenever the processing model allows.

A successful API call **does not prove the operation is valid in business terms**. Applications must still authenticate users, verify record access authorization, and prevent valid accounts from reading out-of-scope data.

### 3.6. Accountability and Auditability

Every critical operation needs a trail sufficient to investigate and demonstrate policy enforcement: key creation, permission changes, key usage, access denials, rotation, disabling, recovery, and deletion.

Audit logs should record **who** requested, **what** was done, **on which key**, **when**, **outcome**, and **relevant context**. Never log plaintext keys, plaintext data, authentication secrets, or unnecessary sensitive data. Protect logs from unauthorized tampering, set retention periods, and alert on signals like spikes in Decrypt calls, abnormal policy changes, or usage from unfamiliar workloads.

Auditing enables incident detection and forensics; it does not replace blocking unauthorized actions upfront.

## 4. Objectives Must Be Maintained Across the Entire Key Lifecycle

| Stage | What Must Be Guaranteed | Typical Mistakes |
| --- | --- | --- |
| **Generation** | Sufficient randomness; proper algorithm/length; known origin and owner | Generating keys from guessable strings or unintended key reuse |
| **Provisioning / distribution** | Right recipient, right environment, authenticated and protected channel | Sending keys over insecure channels or granting wrong workloads access |
| **Storage** | Confidentiality, integrity, authorization, and secure backups | Hardcoding keys, storing keys next to ciphertext, plaintext key backups |
| **Usage** | Right purpose, principal, context; minimize key exposure in memory | One service using Decrypt permission to read every tenant's data |
| **Rotation** | New key available; legacy data readable during transition; version control | Deleting old keys too early or assuming changing KEK re-encrypts all data |
| **Disable / revoke** | Block further use of untrusted keys or identities; assess data impact | Updating config in one place while replicas/caches or other grants stay active |
| **Destruction** | Keys no longer needed deleted per policy, including recoverable copies | Deleting keys serving long-term archival data; forgetting keys in backups |

**Rotation, revocation, and destruction are distinct actions.** Rotation creates or selects a new key; revocation/disabling blocks usage per policy; destruction removes key material once retention obligations end. Deleting a sole DEK can render data undecryptable (cryptographic erasure), yet that conclusion holds only if no usable key copies remain in caches, backups, standby environments, or other systems.

When key compromise is detected, generating a new key **does not erase** plaintext copies already exfiltrated earlier. You must block old key permissions, determine impact scope, replace keys and re-encrypt affected data when needed, review logs, and handle remaining valid copies/sessions. For signing keys, also account for already-issued signatures, timestamps, verification rules, and certificate revocation mechanisms.

## 5. Example: Protecting Customer Encryption Keys with Envelope Encryption

Suppose a Java application stores customer information in a database. The system wants data to remain unreadable when an attacker obtains only a copy of the database.

Common design:

- The **KEK** is managed inside KMS/HSM, with policies allowing only authorized workloads to execute required operations.
- A **DEK** is created per appropriate data scope (e.g., per object, group of records, or data batch). The DEK encrypts data using an AEAD algorithm such as AES-GCM.
- The application stores **ciphertext**, **nonce/IV**, **authentication tag**, **wrapped DEK**, KEK identifier/version, and required metadata. Never persist plaintext DEKs long-term with the record.
- When decryption is needed, the application must pass business authorization checks before calling KMS to unwrap the DEK under the proper context.

~~~mermaid
sequenceDiagram
    participant App as Java Application
    participant KMS as KMS / HSM
    participant DB as Database
    App->>KMS: Request DEK creation with KEK and context
    KMS-->>App: Temporary plaintext DEK + wrapped DEK
    Note over App: AES-GCM encryption, AAD binding record
    App->>DB: Store ciphertext + nonce + tag + wrapped DEK + metadata
    Note over App: Minimize plaintext DEK time in memory
    App->>DB: Read encrypted record
    DB-->>App: Ciphertext + metadata + wrapped DEK
    App->>KMS: Unwrap DEK by identity and context
    KMS-->>App: Plaintext DEK if permitted
    Note over App: Verify tag/AAD and decrypt
~~~

This is an **illustrative** flow: depending on the KMS, DEK creation may return both plaintext and wrapped DEKs. This reduces persisting plaintext DEKs, though during encryption/decryption the application must still protect the DEK in memory. Other designs execute cryptographic operations directly inside KMS/HSM or use different key-issuance mechanisms.

How security objectives manifest here:

| Objective | How Addressed in the Design |
| --- | --- |
| Confidentiality | KEK is protected in KMS/HSM; DEK is stored wrapped; database holds no plaintext DEKs |
| Integrity | AES-GCM verifies tag; AAD ties ciphertext to record/tenant; metadata and key IDs are controlled |
| Usage authorization | KMS checks workload permissions; application checks whether the user has permission to read the record |
| Availability | Retain KEK versions needed to unwrap legacy data; maintain KMS/key recovery plan |
| Accountability | Log creation, unwrap, and policy-change operations without exposing DEKs or customer data |

A conceptual processing flow:

~~~text
Write data:
  authenticate user and check write authorization
  (DEK, wrappedDEK) = KMS.generateDataKey(KEK, context)
  nonce = CSPRNG.generateNonce()         # never reuse nonce with the same DEK
  (ciphertext, tag) = AEAD.encrypt(DEK, nonce, plaintext, AAD)
  store(ciphertext, tag, nonce, wrappedDEK, keyId, contextMetadata)
  minimize time plaintext DEK stays in memory

Read data:
  authenticate user and check record read authorization
  read(ciphertext, tag, nonce, wrappedDEK, keyId, contextMetadata)
  DEK = KMS.unwrap(wrappedDEK, keyId, context)
  plaintext = AEAD.decryptAndVerify(DEK, nonce, ciphertext, tag, AAD)
  return data only when tag/AAD verification succeeds
~~~

**Practical implementation notes:** With AES-GCM, nonces must never repeat across encryptions under the same key; nonce generation must fit algorithm bounds and encryption rates. AAD on decryption must match AAD from encryption. Never implement cryptographic algorithms yourself; use vetted libraries and APIs, treating authentication errors as complete operation failures.

### When Rotating Keys

If only **changing the KEK**, each old DEK can be unwrapped with the old KEK and rewrapped with the new KEK, depending on service capabilities; data ciphertext usually does not need to change. If **changing the DEK**, the data protected by that DEK must be decrypted and re-encrypted. The system must maintain version info and migration plans so existing data never loses decryptability.

## 6. Failure Scenarios to Recognize

| Scenario | Violated Objectives | Consequences and Remediation |
| --- | --- | --- |
| AES key sits in repository alongside code | Confidentiality, usage control | Anyone with code can decrypt data; remove legacy distribution path, replace key, assess affected data, and move secrets to proper management |
| Attacker replaces partner's public key | Authenticity, integrity | Data encrypted to wrong recipient or signatures attributed to wrong identity; verify distribution channels and trust chains |
| Service account holds Decrypt on all keys | Authorization, accountability | One credential leak widens impact scope; scope keys/permissions by workload and environment, monitor anomalies |
| Staff accidentally deletes an active KEK | Availability, recoverability | Many DEKs cannot be unwrapped, data unreadable; restrict deletion rights, require approvals and recovery plans |
| New key deployed while old key stays active in other processes | Revocation, lifecycle consistency | Attackers can keep using the compromised key; manage state, versions, caches, and disable timing system-wide |
| Logs record raw DEKs or decrypted content | Confidentiality, secure auditing | Logs become a secret leak; mask/redact sensitive data, restrict access, and remediate distributed copies |

## 7. Questions to Evaluate a Key Management Design

When reviewing a service, walk through sequentially:

1. **Identification:** What type of key is this, what assets does it protect, who owns it, and in which environment is it used?
2. **Key generation:** Is the key created with suitable randomness, and do algorithm and length meet requirements?
3. **Secrecy:** Which keys must remain secret? Do they appear in plaintext in code, env vars, logs, dumps, backups, or monitoring systems?
4. **Trust:** If it is a public key/certificate, how does the system prove it belongs to the right principal?
5. **Permissions:** Who can use the key, perform which actions, and under what conditions? How much data could a single compromised workload affect?
6. **Integrity:** Are ciphertext/tags verified and properly bound to tenant, record, key version, and metadata?
7. **Recovery:** If KMS goes down or a key is accidentally deleted, which data stops being readable, and has the recovery procedure been tested?
8. **Change:** Are there plans for rotation, compromise response, permission revocation, and dependent data migration?
9. **Destruction:** When retention expires, have all copies and dependent systems been identified before key destruction?
10. **Auditing:** Can we determine who used/modified keys and detect anomalous behavior without logging secrets?

## 8. Key Takeaways

- **Confidentiality** protects keys that must not be exposed; **integrity and authenticity** ensure the right key from the right source is used; **availability** preserves legitimate access.
- **Purpose-based authorization** limits damage even when key material does not leak. KMS/HSM are critical components, yet applications must still enforce data access control.
- **Lifecycle management** keeps these objectives consistent from generation to destruction, including versions, backups, caches, and incident response.
- **Accountability** provides evidence for monitoring and forensics, while logs themselves must be protected.

A good key management design always starts by determining **which keys must be secret, which must be authenticated, who is authorized to use them, and what happens if a key is compromised, replaced, or unavailable**.
