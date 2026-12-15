# Boundary Between Key Management and Secrets Management

> **Chapter:** Key Management Fundamentals  
> **Scope:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS

In security systems, both **cryptographic keys** and **secrets** can be sensitive data. Consequently, the terms *key management* and *secrets management* are often used interchangeably. That confusion leads to designs such as storing root encryption keys in environment variables, using a KMS like a password vault, or granting an application read access to a private key when it only needs to sign data.

**Key management** governs the lifecycle and **usage rights of keys for cryptographic operations**: key generation, provisioning, storage, use, rotation, disabling, revocation, and destruction. **Secrets management** governs the lifecycle and **delivery of secret values to components that need them**: storing, versioning, distributing, refreshing, revoking, and auditing passwords, tokens, or other credentials. The two domains overlap, yet their core security questions differ.

After this lesson, readers will be able to:

- Correctly classify an artifact as a cryptographic key, an operational secret, or belonging to both domains.
- Distinguish permission to **execute operations with a key** from permission to **read a secret value**.
- Explain the roles of KMS, HSM, secrets manager, and envelope encryption within a single architecture.
- Design rotation, revocation, and auditing processes suited to each asset type.

## 1. Definitions Start from Function, Not from Naming

### 1.1. What Does Key Management Manage?

A **cryptographic key** is material used by a cryptographic algorithm to encrypt, decrypt, generate or verify signatures, authenticate messages, derive keys, and so on. Examples:

- AES keys used in symmetric encryption.
- HMAC keys used to generate and verify message authentication codes.
- RSA or elliptic curve key pairs: **private key** for signing or decrypting depending on algorithm; **public key** for verifying or encrypting.
- Key-encryption keys (**KEK**) used to protect data keys; data-encryption keys (**DEK**) used to encrypt actual data.

Key management focuses on secure randomness generation, permitted purposes and algorithms, where key material resides, key states and versions, permissions to perform cryptographic operations, recoverability of legacy data, as well as disabling/destroying keys when due.

**Not all cryptographic keys are secret:** public keys are designed to be public; private keys and symmetric keys must be protected. Therefore, key management cannot simply be defined as "hiding secret strings".

### 1.2. What Does Secrets Management Manage?

An operational **secret** is typically a sensitive value that a process or actor must present to authenticate, access a service, or prove authorization. Examples:

- Database passwords, service account credentials, message broker passwords.
- OAuth client secrets, API tokens, bearer tokens, third-party system login credentials.
- Connection strings embedding passwords, short-lived credentials dynamically issued by a system.
- Private keys in an exportable/readable form if an application is forced to load key material to execute operations itself.

Secrets management focuses on **who receives which value, when, for how long, through what channel, and how consumers update when that value is replaced or revoked**. A secrets manager may feature versioning, workload-identity-based secret issuance, short-lived credential leases, automatic rotation, or read-access logging.

Important point: **an "API key" is usually a credential**, even though its name contains the word *key*. It is typically managed by a secrets manager. Conversely, an **AES key** is a true cryptographic key; even though it is also a secret byte sequence, it requires usage policies and a lifecycle belonging to key management.

### 1.3. Boundary Table

| Dimension | Key Management | Secrets Management |
|---|---|---|
| Typical assets | AES keys, HMAC keys, RSA/EC private keys, KEKs, DEKs | DB passwords, OAuth client secrets, API tokens, service credentials |
| Core function | Executing and controlling cryptographic operations | Issuing, refreshing, and revoking sensitive values |
| Permission question | "May this workload sign/decrypt with key X?" | "May this workload read secret Y?" |
| Preferred access pattern | Used via identifier/handle; long-lived root keys may be non-exportable | Returns secret to authenticated consumer, or issues dynamic credentials |
| Common tools | KMS, HSM, key store, signing/encryption services | Secrets manager, vault, credential-issuing systems |
| Rotation | Change key version while maintaining ability to decrypt/verify legacy data when needed | Change credential value and synchronize issuer with consumer |
| Critical risks | Key exposure, unauthorized key usage, loss of decryptability from premature destruction | Credential leakage, wrong permission grants, app outage from expired secrets |
| Audit trail | Who created/altered key state; who called Sign/Decrypt/GenerateDataKey | Who read/changed/revoked a secret; which version or lease was issued |

This is a **boundary of responsibilities**, not necessarily two separate products or operational teams. One platform can offer both services, and a secrets manager commonly uses a KMS-managed key to encrypt secrets at rest.

## 2. The Most Important Boundary: Permission to Use a Key vs. Permission to See a Key

Suppose a payment service needs to sign a message. There are two ways to grant access:

1. Let the service download the private key and sign locally. The process holds the key material; if compromised, the private key can be exfiltrated.
2. Keep the private key in a KMS/HSM supporting the algorithm. The service sends only the payload or valid digest to the `Sign` API; the private key material can be designed to be **non-exportable**.

The second approach reduces the need to distribute private keys. The service can still **abuse signing rights** if its identity is compromised. Thus, IAM policies, key scoping, use-case constraints, and operation-level auditing remain critical. **"Cannot read the key" does not mean "cannot cause harm with the key".**

With database passwords, the situation usually differs: the application or driver must supply the credential to the database engine to log in. The secrets manager authenticates the application identity and returns the credential per granted permissions. The credential may appear in process memory, even if the secret is encrypted safely at rest.

These two permissions should be designed separately:

- `secrets.read("prod/orders/db")`: reads an authentication value, typically returning plaintext to the application.
- `kms.sign(keyId, digest)` or `kms.decrypt(keyId, ciphertext)`: requests the key management system to perform an authorized operation. The API returns the signature result or plaintext of **decrypted data**, without exposing the root key.

Do not grant bulk secret read permissions merely because an application needs a key to sign. Likewise, do not grant KMS admin or key deletion permissions to an application that only needs to read a DB password.

## 3. How Do KMS, HSM, and Secrets Manager Work Together?

**KMS (Key Management Service)** provides APIs and policies to create, identify, use, rotate, disable, and sometimes import/export keys depending on product, key type, and policy. It may provide `Encrypt`, `Decrypt`, `Sign`, `Verify`, `GenerateDataKey`, or wrap/unwrap operations. Not every KMS supports every operation or algorithm.

**HSM (Hardware Security Module)** is a dedicated hardware boundary used to protect keys and execute sensitive operations. A KMS may be built on an HSM or another secure key store. An HSM is a key-protection execution component; by itself it does not replace full password distribution, secret versioning, or credential rotation workflows.

**Secrets manager** provides a secret vault, read/update access controls, versioning, history, credential issuance, or rotation. Secrets are usually encrypted at rest, potentially with a KMS-managed KEK. Upon a valid read request, the service handles decryption per policy and returns the secret to the client. Specific KMS permission details required for the caller versus the secrets manager itself **depend on integration and provider**.

```mermaid
flowchart LR
    APP["Application with workload identity"]
    SM["Secrets manager"]
    KMS["KMS / key operations service"]
    HSM["HSM or secure key store"]
    DB["Database / external service"]
    DATA["Encrypted data store"]

    APP -->|"Read credential per permissions"| SM
    APP -->|"Sign, decrypt, wrap/unwrap DEK"| KMS
    SM -->|"Protect secrets at rest"| KMS
    KMS -->|"Hold or use key material"| HSM
    APP -->|"Use credential to access"| DB
    APP -->|"Store ciphertext and wrapped DEK"| DATA
```

The diagram depicts a common architecture, **not a mandatory path** for every provider. Some storage services call KMS on behalf of the application; some KMSs do not use a separate HSM; some secrets managers integrate encryption internally.

The key intersection is: **KMS protects the key used to encrypt secrets, yet the secrets manager remains responsible for issuing secrets and orchestrating credential lifecycles**. Encryption at rest does not by itself fix misgranted read permissions, expired tokens, unrevoked credentials, or secrets written to logs.

## 4. Three Illustrative Scenarios

### Scenario A: An Application Needs a PostgreSQL Password

`orders-service` must connect to a database. The managed asset is a username/password or short-lived credential, so **secrets management is the primary interface**:

1. Operations or a credential-issuing mechanism puts the password/credential into the secrets manager.
2. The secrets manager stores the encrypted secret, assigns permissions, and attaches a version or TTL.
3. `orders-service` authenticates with workload identity and can read only its own secret.
4. The application uses the credential to log in to the DB; avoid logging, forwarding, or holding it longer than needed.
5. On rotation, the system must change the credential at the DB, deliver the new version to the app, and stop accepting the old credential in a controlled sequence.

KMS may protect the key encrypting the secret store, yet the application **does not need KEK create/delete permissions** to connect to the DB. Feeding a DB password directly into a KMS API and managing raw ciphertext in config bypasses useful secrets management features like versioning, delivery, rotation, and read auditing.

### Scenario B: Encrypting Personal Data with Envelope Encryption

An application needs to encrypt ID numbers or customer data before saving to the database. This is a **key management** problem:

1. KMS manages the long-lived **KEK** and policies on who may use the KEK.
2. The application or storage service generates an appropriate random **DEK**, typically distinct per object or data scope.
3. Data is encrypted with the DEK and an authenticated encryption algorithm (e.g., AES-GCM). The DEK is **wrapped** by the KEK; KMS can run `GenerateDataKey` or wrap/unwrap.
4. The system stores **data ciphertext**, **wrapped DEK**, and metadata needed to decrypt (algorithm, nonce/IV, key version/identifier, or appropriate routing info).
5. On read, an authorized workload uses the KEK to unwrap the DEK, then decrypts the data; plaintext DEKs should exist in memory only for as long as truly necessary.

```text
Original data --encrypted with DEK--> Data ciphertext
DEK           --wrapped with KEK-----> Wrapped DEK
                                       |
Stored: [Data ciphertext, Wrapped DEK, nonce, metadata]

Long-lived KEK is governed by KMS per permissions and key state.
```

**When rotating the KEK**, the system may need to **rewrap** DEKs with the new key; data encrypted by DEKs does not necessarily require full re-encryption. However, if a **DEK leaked** or the data encryption algorithm/mode is no longer suitable, simply rewrapping the DEK is insufficient: scope must be assessed and **data re-encryption** may be required. With some KMSs, key material version rotation is provided automatically while old keys still serve decryption; migration approaches depend on the service.

Do not place plaintext KEKs into config files, environment variables, or a secrets manager just so every application can compute operations locally when KMS/HSM can keep KEKs non-exportable.

### Scenario C: Signing JWTs and Managing Tokens

An identity service signs JWTs using an RSA/ECDSA private key inside KMS/HSM (if supported), while verifying services use the corresponding public key. The **private key** belongs to key management; `Sign` rights, key versions, and when old signatures stop being accepted must be controlled. When replacing a signing key, the new public key must be published appropriately, and the old public key is usually retained to verify still-valid tokens during a transition period.

A **bearer access token** issued by the service is a credential: anyone holding a valid token can exercise its permissions within token limits. It must be protected like a secret in transit/storage, have a bounded lifetime, and have an appropriate revocation mechanism. Yet short-lived runtime tokens **do not necessarily belong in a secrets manager**; holding them in secure memory and re-issuing via workload identity can be more appropriate.

For JWTs using **HMAC**, the signing/verifying key is a symmetric cryptographic key belonging to key management; if services must receive the same key material, secrets management also participates in distribution. When possible, limit how many parties hold an HMAC key and consider asymmetric signing so verifiers only need a public key.

## 5. Cases Lying in the Overlap

| Artifact | Primary Classification | Design Decision |
|---|---|---|
| Payment gateway API key | Credential/secret | Store and deliver via secrets manager; coordinate rotation with payment gateway |
| AES-256 KEK used to wrap DEKs | Cryptographic key | Place in KMS/HSM, restrict wrap/unwrap rights, track historical decryption capability |
| DEK used to encrypt objects | Cryptographic key | Generate securely, use briefly, and store wrapped DEK with ciphertext |
| Document-signing private key | Secret cryptographic key | Prefer KMS/HSM enabling signing without exporting private key; audit signing rights |
| Public key to verify signatures | Public cryptographic key | Manage integrity, identity, and versions; need not treat as secret |
| TLS private key with certificate | Intersection of key management and certificate management | Keep private key secure; manage issuance, deployment, expiration, and certificate revocation per PKI/certificate management |
| Dynamic DB password issued by vault | Secret/credential | Enforce TTL/lease, sync permissions on DB, and revoke upon lease expiration |
| HMAC key validating webhooks | Cryptographic key that may also require secret distribution | Protect key material and versions; if apps must receive raw keys, secrets manager must control delivery |
| Connection string containing password | Secret/credential | Store as secret; prefer separating non-secret config from credentials when possible |

**Naming alone is insufficient for classification.** A "key" may be an API access credential; a "secret" may be a cryptographic private key. Look at **how the value is consumed**, **whether raw bytes must be exposed to clients**, and **what rotation/revocation workflows dependents require**.

## 6. Where Do Lifecycles Differ?

### 6.1. Cryptographic Key Lifecycle

| Stage | What Must Be Controlled |
|---|---|
| **Generation** | Generate enough entropy from CSPRNG/HSM; select algorithm, length, and intended purpose; attach owner and metadata |
| **Provisioning / registration** | Assign key ID, alias, key policy, workload scope; prefer granting key usage permissions over distributing root keys |
| **Storage** | Protect material in KMS/HSM or appropriate key store; distinguish exportable/non-exportable, manage backups and recovery if applicable |
| **Usage** | Restrict Encrypt/Decrypt/Sign/Verify/GenerateDataKey to need; prevent key/purpose misuse; monitor operations |
| **Rotation** | Use new version for new data/signatures; keep capability to read/verify old data per policy; rewrap/re-encrypt when needed |
| **Disabling / permission revocation** | Disable key or revoke grant/policy to block further uses; assess impact on stored data |
| **Destruction** | Destroy only after retention ends, confirming data has migrated or is no longer needed; losing a key can make encrypted data unrecoverable |

In the **revocation** step, distinguish "revoking key API calling rights" from "destroying key material". Disabling a key is usually procedurally recoverable; deleting/destroying key material can be **irreversible**. Strong security does not mean deleting keys as early as possible.

### 6.2. Secret/Credential Lifecycle

| Stage | What Must Be Controlled |
|---|---|
| **Creating or receiving secret** | Generate strong passwords/tokens or receive credentials safely from an issuer; assign service owner |
| **Storage** | Encrypt at rest, control versions, avoid hardcoding and leaks via CI/CD, logs, issues, or repos |
| **Provisioning** | Authenticate workloads, grant only the right secret; minimize copies and duration outside the vault |
| **Usage** | Use only with authorized targets; never print values in traces, errors, URLs, or telemetry |
| **Rotation** | Create new credential at the **target system**, update secret and consumers; support overlap period if needed |
| **Revocation / expiration** | Revoke tokens, disable old passwords, or end leases **where credentials are verified**; deleting the vault entry alone is insufficient |
| **Deletion** | Clean up unneeded versions per retention policy and confirm the credential is disabled on the target system |

The difference is obvious during rotation: **changing a secret in a vault does not automatically change the active password in PostgreSQL**. Conversely, **changing a KEK does not mean all old ciphertexts automatically use the new KEK**; you must understand the solution's key versioning or migration mechanics.

### 6.3. Comparing Incidents

**DB password leaked:** disable the credential at the DB or IAM system, issue a new credential, update the application, review anomalous access, and check where the secret might have been written out.

**KMS `Decrypt` permission abused:** revoke workload permissions/sessions, scope which ciphertexts were decrypted, inspect operation logs and potentially exposed data. Rotating the key alone does not "take back" plaintext already read.

**KEK material leaked:** assess affected ciphertexts and wrapped DEKs, replace the KEK and run rewrap or re-encryption as warranted, inspect key export paths and usage rights. Rotating KMS access credentials alone may be insufficient if the attacker already holds the root key bytes.

**Key accidentally deleted:** revoking or rotating credentials will not restore decryptability. You need key backup/recovery plans if service type and policy permit, as well as deletion waiting periods and approvals before permanent destruction.

## 7. Designing Boundaries in a Real System

### 7.1. Authorizing by Specific Actions

Suppose you have `orders-service`, `billing-service`, and an administrative account:

- `orders-service` reads only `prod/orders/db` credentials and receives `Decrypt/GenerateDataKey` only on the key protecting order data if needed.
- `billing-service` reads only its own credentials and gets `Sign` with the invoice-signing key; it needs neither private key read access nor key policy admin rights.
- A rotation account has permission to change credentials on the target system and update secret versions per workflow; it should not simultaneously hold blanket permission to delete every KMS key.
- Permissions to create, modify policies on, and destroy KEKs should be managed separately from runtime key-usage API call permissions.

These permissions must attach to a **workload identity**, whether via IAM role, workload identity, or equivalent authentication mechanism. When an application must pre-hold a static password to log into a secrets manager, the problem creates **secret zero**. Prefer platform identities/short-lived tokens and secure bootstrap mechanisms to minimize reliance on yet another static secret.

### 7.2. Illustrating API Call Flows

The snippet below is **pseudocode illustrating responsibilities**, not any specific provider's SDK:

```text
// Flow 1: read credential for DB connection
credential = secretsManager.read("prod/orders/db", workloadIdentity)
database.connect(credential.username, credential.password)

// Flow 2: encrypt data with envelope encryption
(plainDEK, wrappedDEK, keyId) = kms.generateDataKey("orders-data-kek")
(ciphertext, nonce, tag) = aead.encrypt(plainDEK, customerData, aad)
storage.save(ciphertext, nonce, tag, wrappedDEK, keyId, aad)
disposePlainDEKAsSoonAsPossible()

// Flow 3: decrypt data
record = storage.load(recordId)
plainDEK = kms.unwrap(record.wrappedDEK, record.keyId)
customerData = aead.decrypt(
    plainDEK, record.ciphertext, record.nonce, record.tag, record.aad
)
disposePlainDEKAsSoonAsPossible()
```

In Flow 1, the application **receives a secret** and must protect it in use. In Flows 2–3, the application **calls the key service** to obtain or decrypt a DEK; the long-lived KEK can remain inside the KMS. With AEAD like AES-GCM, nonces must follow algorithm rules and **never be reused with the same key**; Additional Authenticated Data (AAD) used on decryption must match encryption. The pseudocode omits error handling, memory, timeouts, nonce controls, and protocol details to focus on responsibility boundaries.

In Java, clearing every copy of a secret from JVM memory cannot be guaranteed. Minimize how long credentials/DEKs are held, avoid converting to `String` or logging unnecessarily, and use vetted cryptographic APIs/libraries instead of rolling custom algorithms.

### 7.3. Logging and Auditing at the Right Layer

At the **secrets manager**, know which workload read/wrote/rotated which secret, which version was accessed, and whether the outcome succeeded or was denied. At the **KMS**, know which identity invoked which operation on which key ID, what policy or state changes occurred, and whether frequency/runtime region anomalies occurred.

These two log sources should correlate via request ID, workload identity, and timestamp during incidents. **Never log secret values, plaintext data, private keys, DEKs, or tokens**. For sensitive data, audit metadata itself must also have need-to-know view restrictions.

### 7.4. Common Anti-Patterns

| Anti-Pattern | Why Dangerous | Remediation |
|---|---|---|
| Storing root KEK in env vars across every app host | Key copies proliferate, hard to revoke, one compromised host affects broad data | Keep KEK in KMS/HSM when possible; grant per-workload key usage rights |
| Using KMS Encrypt for every password, storing ciphertext in config, rolling own rotation | Adds encryption yet lacks delivery, versioning, and target-system credential changes | Use a secrets manager or suitable credential management platform |
| Giving the signing private key to all verifying services | Sharply expands places where signatures can be forged | Only the issuer gets `Sign`; verifiers receive the public key |
| Changing a password in the vault without changing it in the DB | New secret and actual credential diverge, breaking logins or leaving old credentials active | Design coordinated rotation across target, secret vault, and consumers |
| Destroying old keys right upon creating new keys | Legacy ciphertexts or still-valid signatures may become unusable | Preserve decryption/verification per retention period, then retire |
| Logging tokens, secrets, or plaintext DEKs in debug logs | Logs become a credential/data leak channel | Redact at ingress, restrict telemetry and log read permissions |
| Sharing one admin permission across all of KMS and vault for all apps | Compromising one workload leads to credential leaks and widespread key abuse | Least privilege, separate runtime/rotation/admin roles, auditing |

## 8. Checklist to Choose the Right Solution

When designing a new feature, answer in sequence:

1. **What purpose does the artifact serve?** If used as input to AES, HMAC, RSA, ECDSA, etc., it belongs to key management. If used to authenticate or call an API, it belongs to secrets management. It can belong to both simultaneously.
2. **Does the app need raw bytes or just an operation?** If it only needs signing/encryption/unwrapping, consider KMS/HSM APIs and non-exportable keys. If it must present a credential to a target system, design a secret delivery flow.
3. **Who issues and verifies the value?** Secret rotation usually requires coordinating with a database/API provider; key rotation must preserve handling of legacy data/signatures.
4. **What lifetime and states apply?** Distinguish token TTL, credential lease, key version, key disable, grant revocation, and key destruction.
5. **What is the consequence if lost or leaked?** Could it allow unauthorized login, forged signatures, data decryption, or permanent data loss? Place matching preventive/recovery measures.
6. **Who needs auditing?** Define logs for secret reads, key usage, policy changes, rotations, and revocations; never log plaintext.
7. **How does the app authenticate to the store?** Prefer workload identity/short-lived credentials, avoiding accumulating static secrets just to read other secrets.

Practical decision rules:

- **Encrypting data, digital signing, protecting DEKs:** prefer key management with KMS/HSM or appropriate key stores.
- **Issuing passwords, tokens, credentials to services:** prefer secrets management with delivery, versioning, rotation, and revocation mechanisms.
- **Secrets needing encryption at rest:** typically **combine** a secrets manager with a KMS-managed key.
- **Private keys needing both protection and distribution:** clarify who genuinely needs key material. Use a secrets manager to distribute only if operations cannot stay inside a protected key boundary, while tightening permissions and lifecycles.

## 9. Conclusion Across the Entire Key Lifecycle

**Key management controls the creation and use of cryptographic capabilities; secrets management controls the delivery and revocation of operational secret values.** A private key can be both a cryptographic key and a secret, yet architectural decisions must be grounded in function, access pattern, and consequences if exposed or lost.

In a secure system, KMS/HSM protects keys and regulates operations; envelope encryption separates KEKs from DEKs and data; secrets managers govern credentials; IAM/workload identity controls who may call; auditing records who read secrets or used keys. These layers reinforce one another across the lifecycle **generation -> provisioning -> storage -> usage -> rotation -> revocation/disabling -> destruction**. Defining boundaries properly helps avoid both dangerous failures: **leaked access rights** and **loss of data usability or recoverability**.
