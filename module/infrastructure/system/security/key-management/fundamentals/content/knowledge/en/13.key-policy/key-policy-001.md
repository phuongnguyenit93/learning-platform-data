# Cryptographic policy: cryptographic policies for the entire key lifecycle

## 1. Why is a cryptographic policy needed?

A Java system can implement AES-256-GCM, Ed25519, and TLS 1.3 with the right algorithms and still suffer serious risks:

- A microservice uses a **shared key across all tenants** to decrypt data that does not belong to it.
- A developer switches to **AES/ECB** because an online example is shorter.
- An integration team disables TLS **hostname validation** when encountering a certificate error.
- A revoked encryption key is still used to protect new data because the application caches the key for too long.
- A private signing key is held in an HSM, yet any service account can invoke **Sign**.
- Backups retain ciphertexts for years while the **KEK needed to unwrap the DEK** has already been destroyed.
- Algorithm names and parameters are allowed to change directly based on client-supplied data.

Those errors are not merely programming bugs. They reflect a lack of organizational consistency in deciding: **which cryptography is permitted, who has permission to use a key, which purposes and lifetimes are valid, when keys must be rotated, and where control evidence is stored**.

**Cryptographic policy** is an organization's authoritative set of requirements for selecting and using **cryptographic algorithms, protocols, keys, parameters, trust mechanisms, access control, storage, auditing, and lifecycle**. A policy must be clear enough to implement, test, and detect violations, while having a versioning mechanism to adapt as standards, threat models, and environments evolve.

> **A cryptographic policy is not just a list of algorithm names.** An effective policy must connect algorithms to **data types, key purpose, tenant scope, key lifecycle, IAM, KMS/HSM, backups, audit, and incident response procedures**.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this lesson belongs to the **Key policy** chapter and focuses on answering: *How do we turn cryptography and key management principles into enforceable requirements in a Java system?*

### Learning objectives

After this lesson, you can:

1. Distinguish **cryptographic policy**, **cryptographic standard**, **procedure/runbook**, and **configuration**.
2. Define policy scope by **data, system, tenant, environment, algorithm, and risk level**.
3. Design an **algorithm allowlist** and requirements for AEAD, TLS, digital signatures, HMAC, hashes, KDFs, and passwords.
4. Set policies for **key generation, distribution, storage, use, rotation, revocation, destruction, and recovery**.
5. Connect policy to **key inventory, owner, custodian, key usage, cryptoperiod, KMS/HSM, and IAM least privilege**.
6. Explain **policy enforcement** across multiple layers: Java applications, TLS providers, KMS/HSM, IAM, CI/CD, and auditing.
7. Read a Java 17 example implementing a **policy gate before AES-GCM Encrypt/Decrypt** and understand the boundaries of illustrative code.
8. Manage **exceptions, legacy migration, crypto-agility, auditing, and incident response** without self-downgrading security.
9. Write checklists and test cases that prove policy is enforced rather than existing only on paper.

## 2. What is a cryptographic policy and how does it differ from related documents?

An organization typically has multiple levels of documentation addressing cryptography. Avoid merging them into a single configuration set without clear ownership over who may modify it.

| Level | Question answered | Example |
| --- | --- | --- |
| **Cryptographic policy** | How **must** the organization protect each type of data and key? | Sensitive stored data must use authenticated encryption, with authorized key use and audit |
| **Cryptographic standard/profile** | Which algorithms, versions, sizes, and parameters are allowed for a use case? | Data profile uses AES-GCM; signature profile uses an approved scheme |
| **Procedure/runbook** | Who acts, in what order, and how are approvals and checks performed? | Runbook for KEK rotation, HSM recovery, signing certificate revocation |
| **Architecture/design** | Which components does the system use to fulfill the requirements? | KMS holds the KEK, the application receives short-lived DEKs, the database stores wrapped DEKs |
| **Configuration/policy-as-code** | Which rules are expressed for machines to enforce or verify? | IAM grants, TLS policy, key state, fixed algorithm configuration |
| **Evidence/audit** | How do we prove the rules have been applied? | KMS audit, change approval, CI tests, inventory reconciliation |

### 2.1. A policy statement must be verifiable

Vague requirement:

> Applications must use strong encryption algorithms.

More testable requirement:

> For **sensitive data stored in production**, the service must use an **authenticated encryption** mechanism from the approved list. Every ciphertext must include **key reference/version, nonce, authentication tag, and required metadata**. Keys must be provisioned through an approved mechanism, and only authorized principals may call Encrypt/Decrypt; each key use must comply with policy regarding tenant, key state, and usage limits.

The second statement enables **test cases, controls, and audit evidence**. Not every algorithmic detail needs to live in one sentence; the policy can reference a versioned **cryptographic profile**.

### 2.2. Requirement levels

A good document should use consistent terminology:

- **MUST / REQUIRED:** if not met, the operation must be rejected or handled through a formal exception mechanism.
- **MUST NOT / PROHIBITED:** behavior that must not be deployed, such as disabling certificate validation in production.
- **SHOULD / RECOMMENDED:** followed by default, deviating only with justification, risk assessment, and appropriate approval.
- **MAY / OPTIONAL:** choice permitted within a defined scope.

Do not treat these terms as an official copy of an external regulation on their own. The organization must formally **approve the semantics and authority** of the policy document.

### 2.3. Policy is not a cryptographic library

Java provides primitives such as **Cipher, Signature, Mac, KeyAgreement, and SecureRandom**. They can perform mathematical operations, but they do not know the full enterprise policy:

- Who owns the data?
- Which tenant does the service account belong to?
- Has the key exceeded its cryptoperiod?
- Which document types is the signature allowed to issue?
- Is there an active legacy exception?
- Was approval granted for a KEK change?

Therefore, **JCA/JCE is the tooling layer**, while cryptographic policy is the set of **decisions and conditions** enforced through applications, KMS/HSM, IAM, infrastructure, and processes.

## 3. Policy scope: protecting the right assets and boundaries

Do not write policy along the lines of "every system must have one AES-256 key" without classifying assets. Policy should begin by asking **what is being protected, against whom, and for how long**.

### 3.1. Asset types typically covered

- **Data in transit:** HTTP/TLS, message brokers, RPC, internal and partner connections.
- **Data at rest:** files, databases, object storage, long-lived records, and backups.
- **Credentials:** login passwords, API secrets, PSKs, and signing credentials.
- **Digital signatures:** signatures on artifacts, webhooks, tokens, vouchers/documents, and manifests.
- **Key material:** DEKs, KEKs, root/master secrets, private keys, MAC keys, derived/session keys.
- **Trust material:** CAs/trust anchors, certificates, public verification keys, and JWKS.
- **Recovery material:** encrypted backups, recovery shares, HSM quorum credentials.
- **Cryptographic metadata:** key ID, key version, salt, nonce, tag, AAD format, algorithm/profile version.

Some metadata does not need secrecy, yet its **integrity** must be protected. For example, modifying a public verification key in a trust store can cause the system to accept forged signatures even if the real private signing key was never leaked.

### 3.2. Data classification and threat model

Policy must align with sensitivity and protection duration. An illustrative matrix:

| Data/asset | Objective | Primary controls required |
| --- | --- | --- |
| Production payment information | Confidentiality, integrity, tenant isolation | AEAD, DEK/KEK, IAM, AAD, audit, rotation, and recovery |
| Inter-service APIs | Confidentiality and peer authentication | Standard TLS, certificate/identity validation, authorization |
| Signed webhooks | Source authenticity and integrity | Trusted verification key, signature, timestamp/idempotency |
| Password verifier | Limit offline guessing | Password-based KDF, salt, cost, never store raw passwords |
| Release artifacts | Publisher authenticity | Protected signing key, manifest, trust, and audit |
| Long-term encrypted backups | Confidentiality + recoverability | DEK/KEK retention, key version, restore test |
| High-level Root/KEK | Prevent mass exposure of child keys | KMS/HSM, non-exportability when appropriate, quorum, SoD |

**There is no single optimal configuration for every asset.** For example, short-lived session keys should not be backed up like a KEK used for data stored for many years.

### 3.3. Trust boundaries

Policy must explicitly identify boundaries:

~~~mermaid
flowchart TD
    U["Users / partners"] --> API["Java API / TLS boundary"]
    API --> AUTH["Authentication + business authorization"]
    AUTH --> APP["Data-processing application"]
    APP -->|"KMS SDK governed by IAM / key policy"| KMS["KMS/HSM key boundary"]
    APP -->|"AES-GCM and wrapped DEK"| DB["Database / storage"]
    KMS --> LOG["Operations and policy audit"]
    APP --> LOG
    OWNER["Key owner + security policy"] --> APPROVAL["Approved policy / exceptions"]
    APPROVAL --> APP
    APPROVAL --> KMS
~~~

In this diagram:

- **TLS** protects the transport connection; it does not replace user/tenant authorization checks.
- **KMS/HSM** can keep KEKs/private keys non-exportable; it does not know every business rule of a record.
- **The application** may receive a plaintext DEK if the GenerateDataKey API supports it, so application RAM/logs remain a boundary requiring protection.
- **Key owner/security** decides policy, whereas key custodians/administrators only implement it with granted permissions and appropriate evidence.
- **Audit** must be protected against unauthorized modification/deletion, not merely enabled.

## 4. Foundational principles of cryptographic policy

A useful policy typically starts with vendor-neutral principles.

### 4.1. Approved cryptography only

Applications may only use algorithms, modes, parameters, and protocols from **approved profiles** for a given use case.

- Do not use custom-designed primitives instead of standard algorithms.
- Do not let clients send an algorithm name and force the server to use it if it does not match policy.
- Do not use an algorithm for a purpose it was not designed for, such as **Ed25519** for key agreement or **plain SHA-256** as a MAC.
- Do not use deprecated algorithms in production merely to support a legacy file, unless under a **bounded migration exception**.

### 4.2. Key purpose separation

A key must have an explicit **key type, purpose, and allowed operations**. For example:

- **DEK:** AES-GCM Encrypt/Decrypt for data within the authorized scope.
- **KEK:** Wrap/Unwrap DEKs; do not substitute as a private signing key.
- **Private signing key:** Sign permitted content; public counterpart Verify per trust policy.
- **HMAC key:** GenerateMac/VerifyMac per protocol.
- **Root/IKM:** Derive child keys via a KDF with domain separation.
- **ECDH private key:** KeyAgreement within an authenticated protocol.
- **TLS traffic key:** used only within the designated session/direction/protocol phase.

A key having a length compatible with two algorithms **is not a reason** to reuse the same key material.

### 4.3. Least privilege and separation of duties

- Workloads may only use the **exact key ID/usage** needed.
- Key administrators do not inherently have permission to decrypt data.
- Those who approve key policy should not execute changes and delete logs themselves.
- Auditors must have access to review evidence without needing Sign/Decrypt permissions.
- Emergency access (*break-glass*) must have activation conditions, time bounds, logging, and revocation.

### 4.4. Fail closed and secure defaults

When a key is missing, an algorithm is wrong, a tag is invalid, a certificate fails validation, or a key is revoked, the system **rejects the operation** rather than downgrading.

For example, an **AES-GCM tag failure** must never turn into "fall back to AES-CBC" or "retry without AAD." A **TLS certificate error** must never be handled with a TrustManager that accepts all certificates.

### 4.5. Crypto-agility without algorithm confusion

**Crypto-agility** is the ability to change algorithms, parameters, and protocol versions in a controlled manner as risks evolve.

It does **not** mean accepting any arbitrary algorithm string from a request and instantiating the corresponding Cipher. Versions and algorithms must be selected from a **server-managed allowlist**, with a migration path, deadline, and downgrade protection.

### 4.6. Visibility and accountability

Every critical key must track its **owner, custodian, storage reference, key state, version, purpose, data dependencies, review/rotation schedule, and audit trail**. Without a reliable inventory, policy usually cannot be enforced consistently.

## 5. Algorithm policy: allowing the right combinations

An **algorithm allowlist** is not just a list like AES, RSA, SHA-256. It must specify **algorithm + mode + parameters + use case + key source + version**.

### 5.1. Symmetric encryption profile

Example for **new data** stored in production:

| Component | Illustrative policy | Why |
| --- | --- | --- |
| **Cipher** | AES-GCM with an approved key length | Provides authenticated encryption |
| **Key source** | Sufficiently strong random DEK from CSPRNG/KMS | Never use raw passwords as keys |
| **Nonce/IV** | 96-bit nonce with a uniqueness strategy under the same DEK | Prevents GCM nonce reuse |
| **Authentication tag** | Full tag length per profile, verified before using plaintext | Prevents ciphertext/AAD tampering |
| **AAD** | Ciphertext bound to resource, tenant, and purpose in a deterministic byte schema | Reduces cross-context relocation risk |
| **Encryption at rest** | DEK wrapped under KEK/KMS per data classification | Separates key and data lifecycles |
| **Key ID/version** | Store enough metadata to decrypt old records | Supports rotation/restore |

**AES-128 and AES-256** are both AES variants used across many standard systems; selection should be based on profile/risk/interoperability. Using the label **256** does not rescue a design if nonces repeat, keys leak, or the application skips tag verification.

Mechanisms such as **ChaCha20-Poly1305** may be appropriate when supported and permitted by protocols, libraries, and policy. Do not add an algorithm to the allowlist just because a provider supports it.

### 5.2. Choices to prohibit or restrict

- **AES-ECB:** unsuitable for general-purpose data encryption because it leaks structure and lacks authentication.
- **DES/3DES** for new data encryption: should not be the default choice for new systems; handle legacy via an approved migration program.
- **RC4** and obsolete mechanisms: do not use for new connections/data.
- **Unauthenticated CBC**: cannot replace AEAD with raw CBC and retain the same protection.
- **Hashing a password once with SHA-256** to derive an encryption key.
- **Algorithms or modes specified by an untrusted client** outside the allowlist.

If legacy ciphertexts remain, policy may permit **controlled decryption** for migration while **disallowing new encryptions** under the old mechanism. Specify **deadline, owner, inventory, dependent data, and migration target**.

### 5.3. AES-GCM nonce rules must be operational

~~~text
Within the scope of ONE AES-GCM key:
   Encrypt(K, nonce1, ...)   OK if nonce1 is fresh
   Encrypt(K, nonce2, ...)   OK if nonce2 differs from nonce1
   Encrypt(K, nonce1, ...)   MUST NOT repeat under the same K
~~~

A distributed system must account for:

- Multiple threads/processes/instances sharing a DEK.
- Restarts, snapshots, failovers, and counter rollbacks.
- The number of records encrypted under one DEK.
- Random nonces and collision probability as key usage increases.
- Key rotation when reaching algorithm or policy limits.

**A policy stating "use a 12-byte random nonce" is incomplete** without limiting ciphertext count, defining nonce allocation, and operating safely at scale. For high-assurance environments, an appropriate unique nonce allocation strategy must be designed and verified.

### 5.4. AEAD does not inherently prevent replay or rollback

Valid ciphertext, AAD, and tag can still be replayed intact. Application policy must add **event IDs, sequences, authenticated timestamps, versions/counters, or idempotency state** when freshness is required.

Never treat a valid tag as proof that "the transaction has not already been processed."

## 6. Hash, HMAC, digital signature, and KDF policies

### 6.1. Hashes check integrity, not source authenticity

**SHA-256** or the SHA-2 family can compute digests. However:

~~~text
digest = SHA-256(message)
~~~

If an attacker can alter both the message and its accompanying digest, they can compute a new digest. To prevent forgery, use a **reference digest from a trusted source**, HMAC, or a digital signature per the threat model.

Policy should specify:

- Which hashes are permitted for new use cases.
- Which hashes are read-only for legacy compatibility.
- Whether protection against intentional tampering is required or only detection of storage/transmission errors.
- The trust source for digests/manifests and verification evidence.

### 6.2. HMAC

**HMAC-SHA256** can generate/verify MACs with an appropriate secret key:

~~~text
MAC = HMAC(macKey, canonicalMessageBytes)
VerifyMAC = ConstantTimeCompare(
    HMAC(macKey, receivedMessageBytes), receivedMAC
)
~~~

Any party holding the raw HMAC key can mathematically **generate MACs**, not just verify them. If **VerifyMac-only** is required, use a KMS/HSM mechanism or controlled service that never exposes the raw key to the verifier. Do not distribute a shared HMAC key to every client and claim clients can only verify.

Policy must specify **key rotation, tag length if truncated, message format, anti-replay, and allowed principals**. Never construct an ad-hoc MAC like **SHA256(secret || message)**.

### 6.3. Digital signatures and trust policy

A signature profile may permit **Ed25519, ECDSA with an appropriate curve/hash, or RSA-PSS** depending on requirements and platform support.

All of the following must be controlled together:

1. Private signing keys are generated/held within an appropriate boundary.
2. **Sign** permission is granted only to required workloads and for an approved **purpose**.
3. Signed payloads have a **deterministic byte format**; critical fields such as tenant/issuer/audience/amount must be inside the protected portion.
4. Public verification keys come from a **trusted registry/certificate/JWKS** bound to the right issuer.
5. Algorithm, key type, key ID/version, and key usage are bound together.
6. A successful Verify must still be paired with **authorization, validity window, and anti-replay** as needed.
7. Key rotation/revocation must update verifiers and preserve evidence for historical verification.

Never let a client supply an arbitrary public key and treat **Verify=true** as proof of identity.

**RSA-OAEP** is an asymmetric encryption mechanism suitable for certain use cases, not a signature scheme. **RSA-PSS** is for signatures; never swap the two functions just because both use RSA.

### 6.4. KDF and domain separation

With **strong input key material**, **HKDF** or a standard key schedule can derive multiple subkeys:

~~~text
Root / ECDH shared secret
       |
       +-- KDF(info = "billing/v1|tenant-A|encrypt") -> encryption key
       +-- KDF(info = "billing/v1|tenant-A|mac")     -> MAC key
       +-- KDF(info = "billing/v1|tenant-A|wrap")    -> wrapping key
~~~

The labels above are illustrative only, not a production protocol. Policy must specify **KDF algorithm, salt, info encoding, output length, purpose, and root/IKM scope**. In particular, context must be built from **authenticated values** when used for tenant isolation.

**Fast HKDF does not replace a password-based KDF** when the input is a guessable password. For password hashing or passphrase-based encryption, use **Argon2id, scrypt, or PBKDF2-HMAC-SHA256** per policy and environment capabilities, with **unique salts, cost parameters, versioning, and a migration plan**.

Never use a database password verifier as a data encryption key. If the verifier leaks, an attacker could obtain the actual key material in use.

### 6.5. Key agreement and identity authentication

For **ECDH/X25519**, policy must require:

- Only approved groups/curves and providers.
- Validation of public inputs/shared secrets per protocol.
- **Authenticated key establishment** instead of unauthenticated ECDH.
- Never use raw shared secrets directly as an AES key outside a designed key schedule.
- Separate traffic keys by role/direction and enforce session limits.
- Destroy ephemeral keys/session secrets when no longer needed.
- Respect the **forward secrecy** guarantees the protocol actually provides.

**ECDH does not inherently prevent MITM**; the math can succeed with an impersonator. For typical Java services, using **TLS 1.3/JSSE** is preferable to writing custom protocols.

## 7. TLS, certificate, and key establishment policies

### 7.1. Purpose of transport policy

A TLS profile must ensure:

- Secure channels use **permitted protocol versions and cipher suites**.
- Server identity is verified using appropriate certificates/trust chains.
- **Hostname/service identity validation** is never disabled.
- When mTLS is required, client identity is also verified and mapped to a principal.
- Key exchange/protocols match **forward secrecy** requirements.
- Clear policy on **PSK, session resumption, and 0-RTT**.
- Key logging/debug secrets are restricted in production.
- Keys and certificates have lifecycles, renewal, and revocation/incident processes.

### 7.2. TLS 1.3 and exceptions

Many systems prefer **TLS 1.3** for its modern key schedule and narrower suite selection, but avoid sweeping claims such as "TLS 1.3 provides FS in all modes."

| Case | Policy checkpoint |
| --- | --- |
| Full handshake with ephemeral (EC)DHE | Verify peer authentication and session secret lifecycle to achieve appropriate FS guarantees |
| PSK-only key establishment | Does not inherently provide FS if the PSK is later compromised |
| PSK combined with DHE | Can provide FS guarantees for traffic under protocol conditions |
| 0-RTT early data | Carries replay risk and lacks the same FS properties as data sent after fresh DHE |
| Legacy TLS 1.2 | Allow only approved configurations if needed; control key exchange/cipher suites |

Payment systems should have an explicit policy for **0-RTT**, especially forbidding it for non-idempotent operations lacking replay protection.

### 7.3. Certificate and trust governance

An X.509 certificate holds a public key and identity info, yet **successfully parsing a certificate does not mean trusting it**. Verifier policy must define:

- Which trust anchors/CAs are approved.
- Which identities are accepted for hostnames/services/issuers.
- Checks for validity window, chain, key usage/extended key usage.
- Risk-based revocation checking and handling when revocation status is unreachable.
- Certificate lifetime, owner, rotation/renewal, and response to private key compromise.
- Change controls protecting trust anchors and public keys from tampering.

Any change to a **JWKS URL/trust store/certificate pin** must be treated as a **security change**, not a routine config string edit.

### 7.4. TLS does not replace IAM

A client can establish a valid mTLS connection and still **lack permission to read tenant B's data**. Cryptographic policy must require all three simultaneously:

~~~text
TLS authenticated channel
        +
Workload/user authentication
        +
Business authorization per tenant/resource
        =
Request may proceed, if all other conditions hold
~~~

Never treat a certificate or shared key as an unrestricted access pass.

## 8. Key generation and key material protection policies

### 8.1. Key generation

Each key type requires specific generation rules:

- **Symmetric DEK/KEK:** use a CSPRNG or an appropriate KMS/HSM generation mechanism.
- **Signing key pair:** appropriate KeyPairGenerator/provider/HSM with the right algorithm.
- **ECDH ephemeral keys:** generated per protocol to derive key material for a session or bounded session group.
- **HMAC key:** secret with sufficient entropy; never use an unprocessed password.
- **Password-derived material:** password-oriented KDF with policy-compliant salt/cost.
- **Root/master secret:** high-assurance boundary with dedicated creation and recovery procedures.

Never derive secret keys from **timestamps, tenant IDs, predictable UUIDs, hostnames, or configuration strings**.

### 8.2. Non-exportability and key locality

For high-value keys, a policy may require **non-exportable private signing keys or KEKs** where supported by the provider. You must verify:

- Can **Sign/Decrypt/Unwrap** run without key material leaving the protection boundary?
- Must **plaintext DEKs** be exported to the application for data encryption?
- Does policy prevent operational accounts from **calling sensitive APIs** too broadly?
- Does the HSM/KMS actually support the required **algorithm/key type/operation**?
- Do backup and recovery preserve non-exportability under the provider's model?

**Non-exportable does not mean unabusable.** A workload with KMS Decrypt permission can retrieve plaintext or DEKs via API in many architectures; **usage permissions** must be controlled, not just raw byte export.

### 8.3. Never write secrets to uncontrolled locations

Policy must prohibit or restrict placing:

- Private keys, root keys, HMAC keys, plaintext DEKs/KEKs.
- Shared secrets/HKDF PRKs, TLS traffic secrets.
- Passwords, peppers, recovery shares.
- Access tokens or decrypted sensitive payloads.

into **logs, metrics, traces, crash dumps, source code, repositories, build artifacts, chat, email, or tickets** that lack an adequate security boundary.

On the JVM, **Arrays.fill** reduces the lifetime of some byte/char arrays, yet cannot guarantee erasing every copy in providers/heap/native memory. Prioritize **not exporting secrets**, limiting object lifetimes, and protecting runtimes/dumps.

## 9. Key lifecycle policy: generation, use, rotation, revocation, destruction

An effective cryptographic policy must specify requirements for the **entire lifecycle**, not just the initial Encrypt step.

~~~mermaid
flowchart LR
    CREATE["Generate / Import"] --> REG["Register inventory + owner/custodian"]
    REG --> ACT["Activate + grant minimal rights"]
    ACT --> USE["Use for approved purpose"]
    USE --> REVIEW{"Cryptoperiod / risk review"}
    REVIEW -->|"Still valid"| USE
    REVIEW -->|"Replace key"| ROT["Rotate / rekey / migrate"]
    ROT --> LEG["Retire old key for new operations"]
    LEG --> ARCH["Legacy verify/decrypt if permitted"]
    ARCH --> DEST["Destroy after dependency check"]
    REVIEW -->|"Compromise"| REVOKE["Suspend / revoke + incident response"]
    REVOKE --> ROT
~~~

### 9.1. Key inventory is part of policy

For critical keys, the inventory should record at minimum:

| Field | Meaning |
| --- | --- |
| **keyId / version** | Unambiguously identifies the key material or version |
| **keyType / algorithm / usage** | DEK, KEK, signing, HMAC, root; allowed operations |
| **service / environment / tenantScope** | Business scope and boundary |
| **owner / custodian** | Who approves policy, who exercises custody |
| **kmsReference / storageMode** | Where the key is held, non-exportability requirement |
| **state / cryptoperiod** | Whether key is active, read-only, suspended, revoked, or pending deletion |
| **createdAt / rotateDue / reviewDue** | Lifecycle tracking milestones |
| **recoveryPolicy / dependencies** | Wrapped DEKs, backups, certs, or dependent data |
| **policyVersion / approvals** | Approved configuration and change evidence |
| **auditRef** | Link to operation logs and governance history |

Inventory **must not store raw keys, private keys, recovery shares, or secrets**. It is a governance tool, not a secret vault.

### 9.2. Cryptoperiod and key state

A key may expire for **new Encrypt or Sign operations** while remaining needed to **Decrypt or Verify old data**. Policy should distinguish permissions by phase:

| Illustrative policy state | New Encrypt/Sign | Old Decrypt/Verify |
| --- | --- | --- |
| **ACTIVE** | Yes, per IAM and purpose | Yes, per IAM and purpose |
| **LEGACY_READ_ONLY** | No | Limited, if policy permits |
| **SUSPENDED** | No | Denied or handled per incident policy |
| **REVOKED** | No | Disallowed for revoked use case; historical handling per separate policy |
| **DESTROYED** | No | Cannot rely on lost key |

These state names are an **illustrative application model**. A KMS provider may only support **Enabled/Disabled/PendingDeletion** or another model; implement a policy layer matching real capabilities rather than assuming every provider supports decrypt-only identically.

### 9.3. Rotation, rewrap, and re-encrypt

~~~text
Initial:
  DEK-v1 --AES-GCM--> Ciphertext-v1
  KEK-v1 --Wrap(DEK-v1)--> WrappedDEK-v1

Rewrap:
  KEK-v2 --Wrap(DEK-v1)--> WrappedDEK-v2
  Ciphertext-v1 can remain unchanged.

Re-encrypt:
  DEK-v2 --AES-GCM, new nonce--> Ciphertext-v2
  Approved KEK --Wrap(DEK-v2)--> WrappedDEK-v2
~~~

**Rewrap** changes how the DEK is protected without necessarily changing encrypted data. **Re-encrypt** changes the actual data key and typically requires generating new ciphertext/tag/nonce.

If a DEK is compromised, **merely rewrapping the same DEK is insufficient**. If an old KEK is exposed alongside old wrapped DEKs, assess impacted data/child keys and copies an attacker may have captured.

### 9.4. Revocation is not deletion

- **Disable/revoke:** blocks or modifies key usage permissions per policy; key material may be retained for legal/forensic/controlled recovery needs.
- **Rotate:** transitions to new key material, potentially requiring overlap/migration.
- **Destroy:** erases key material or its recovery conditions; can render data unreadable.

Before destroying a KEK/root or private key with long-term dependencies, require **owner approval, dependency inventory, backup/restore testing, retention review, and audit evidence**.

### 9.5. Backup and recoverability policy

A policy may require:

1. Identifying which key types **need backup** and which must remain ephemeral and **never persisted**.
2. Never exporting raw keys from an HSM without an approved scheme.
3. Storing **wrapped DEKs, key IDs/versions, and nonce/tag/AAD/KDF metadata** alongside ciphertexts.
4. Retaining KEKs/valid unwrap paths for historical data according to retention policy.
5. Testing restores periodically **including actual decryption**, not just verifying backup hashes.
6. Governing **recovery shares/quorum** and break-glass access with separation of duties.
7. Ensuring recovery operations have approvals, audit, and revocation of temporary privileges.

**A successful ciphertext backup means nothing if the KEK was destroyed and no DEK recovery path exists.**

## 10. Policies for KMS/HSM, IAM, and key custodians

### 10.1. Responsibility extends beyond the security team

| Role | Responsibility in cryptographic policy | What is not granted by default |
| --- | --- | --- |
| **Policy owner / security governance** | Issue profiles, assess risk, approve exceptions | Reading every raw key or data payload |
| **Key owner** | Define purpose, data scope, cryptoperiod, and recovery needs | Exporting KEKs/private keys directly |
| **Key custodian** | Safeguard keys, execute custody/backup/rotation per procedure | Decrypting or Signing arbitrary content |
| **Key administrator** | Manage KMS key state/grants under approval | Self-approving sensitive permissions |
| **Application owner** | Map key usage to business authorization | Bypassing policy solely for latency |
| **Workload identity** | Call Encrypt/Decrypt/Sign/Unwrap within scope | Altering key policy, deleting audit logs |
| **Security auditor** | Reconcile inventory, KMS logs, policy, and evidence | Signing or decrypting data for testing convenience |

### 10.2. Two-tier IAM and authorization

A KMS can permit a workload to call **Decrypt** on a key ID. It does not necessarily know whether that request is authorized to read **invoice ID** for tenant B.

Both are required:

~~~text
KMS authorization:
  Is caller permitted to use key X for Unwrap/Decrypt?

Business authorization:
  Is caller permitted to read record R of tenant T?

Proceed only if both conditions hold.
~~~

Never pick a key solely from a client-supplied tenant ID header. Use authenticated identity sources and check resource permissions at the application tier.

### 10.3. Encryption context/AAD

Some KMS platforms support **encryption context** to bind a wrapped key to metadata. For example:

~~~json
{
  "service": "billing",
  "purpose": "invoice-data-key",
  "environment": "production",
  "tenant": "tenant-A"
}
~~~

- Context is generally **non-secret** and may appear in audit logs.
- Do not include passwords, tokens, or unnecessary sensitive data.
- Context during unwrap must match per API/provider and policy.
- **KMS context on a wrapped DEK does not replace AES-GCM AAD on application data ciphertexts.**
- IAM/key policy must restrict who may use a key, rather than trusting self-asserted request context alone.

### 10.4. Separation of duties and approvals

For high-risk KEK/root/signing keys, require where appropriate:

- **Dual approval** when changing grants/exportability, recovering an HSM, or destroying keys.
- **Separate owner, custodian, executor, and auditor** where feasible.
- **Time-bound grants** for maintenance/break-glass.
- **Key ceremony** when generating/importing/recovering root keys per policy.
- **Quorum or split knowledge** for recovery materials if designed and supported.

Do not confuse **dual control** with **m-of-n secret sharing**: one is an approval control, the other is a mechanism for splitting secrets/recovery capability. Never split a raw key manually and call it a standard threshold scheme.

## 11. Sample cryptographic policy for a Java service

A policy can be written as an **approved document**, then partially translated into **machine-checkable configuration**. Below is an **illustrative YAML model**, not a mandatory format or direct configuration for any provider.

~~~yaml
policyId: billing-crypto-policy
policyVersion: 3
environment: production
ownerTeam: security-governance
approvedBy: change-approval-reference
reviewDue: "2027-02-01"

profiles:
  invoiceAtRest:
    purpose: billing-invoice-content
    dataClass: confidential
    newEncryptions:
      algorithm: AES-256-GCM
      keySource: CSPRNG-or-approved-KMS
      nonceLengthBytes: 12
      authenticationTagBits: 128
      requireContextAAD: true
      requireKeyIdAndVersion: true
      requireWrappedDEK: true
    decryption:
      requireAuthorizedTenantAndObject: true
      requireAuthenticatedTag: true
      allowOnlyApprovedKeyVersions: true

  releaseSignatures:
    purpose: signed-release-manifest
    algorithms:
      - Ed25519
    privateKeyStorage: approved-KMS-or-HSM
    requireApprovedSignerIdentity: true
    requireTrustedVerificationKey: true

  serviceTransport:
    minPreferredProtocol: TLSv1.3
    requirePeerAuthentication: true
    requireHostnameOrServiceIdentityValidation: true
    allowZeroRttForFinancialMutations: false

keyGovernance:
  requireOwnerAndCustodian: true
  requireLeastPrivilege: true
  requireAuditOfKeyUseAndPolicyChange: true
  requireDocumentedRotation: true
  requireRecoveryDependencyInventory: true
  requireApprovalBeforeDestroy: true

exceptions:
  requireRiskAcceptance: true
  requireOwnerAndExpiry: true
  requireCompensatingControls: true
~~~

**Important limitations of the example:**

- Values such as algorithm, nonce/tag length, and profile names represent **an illustrative baseline**, not statutory law or mandatory settings for every system.
- Password KDF parameters or cipher suites must be tuned to **current standards/policies, threat model, provider capabilities, and interoperability**, not guessed from YAML.
- **approvedBy** is a reference, not proof by itself just because a string was typed; approval must be verified via a trusted workflow.
- A YAML file alone **does not enforce KMS grants, nonce uniqueness, certificate validation, or replay defense**.
- Never accept policy files or algorithm names directly from untrusted clients to alter server configuration.
- Never store **raw keys, DEKs, KEKs, private signing keys, passwords, or recovery shares** inside a policy file.

### 11.1. Separating baseline from exceptions

Policy should define:

~~~text
Approved baseline profile
        |
        +-- production: mandatory
        |
        +-- legacy profile:
              owner, use case, data scope,
              risk acceptance, compensating controls,
              effective start and end dates,
              migration deadline, supervisor
~~~

Do not create a system-wide `"allowLegacy=true"` toggle without **scope, expiry, and monitoring**.

### 11.2. Avoiding policy drift

**Policy drift** occurs when documentation states one thing while actual configuration differs:

- Policy requires AES-GCM, yet new code uses ECB.
- KMS policy grants Decrypt to a principal absent from inventory.
- A service certificate has hostname validation disabled to work around a connection error.
- Key owner changed, yet inventory still lists the former person.
- Legacy cipher suites are re-enabled after migration finishes.

Automatically reconcile **configuration -> approved policy version -> evidence**. Where automation is not possible, enforce clear review cadences, owners, and checklists.

## 12. From policy to enforcement: who actually blocks bad operations?

A **policy document** is the source of requirements; a **policy enforcement point (PEP)** is what actually blocks invalid actions. Do not place all trust in a custom check method inside the application.

### 12.1. Implementation layers

~~~mermaid
flowchart TD
    GOV["Approved crypto policy + profiles"] --> REG["Key inventory / policy registry"]
    GOV --> CI["CI/CD security tests + configuration review"]
    GOV --> INF["TLS / platform configuration"]
    GOV --> IAM["KMS/HSM/IAM policy & grants"]
    REG --> APP["Java application policy gate"]
    INF --> APP
    IAM --> APP
    APP --> DEC{"Identity + resource + key usage + state + algorithm"}
    DEC -->|"Reject"| NO["Fail closed + audit"]
    DEC -->|"Allow"| OP["JCA/JCE or KMS operation"]
    OP --> DATA["Authenticated result only"]
    OP --> AUD["Audit operation + key ID/version"]
    NO --> AUD
    CI --> AUD
    IAM --> AUD
~~~

A design typically includes:

1. **Policy authority:** group/role approving policy.
2. **Policy registry:** trusted configuration/scope source and versions.
3. **Policy decision:** determines whether a request satisfies requirements.
4. **Policy enforcement:** KMS/IAM, API gateway, service code, TLS provider.
5. **Observation/audit:** evidence of operations, configurations, and changes.
6. **Review/exception:** mechanisms to govern and remediate changing requirements.

### 12.2. Enforcement must sit close to the protected resource

A flawed example:

~~~text
Java API checks "canDecrypt=true"
        |
        v
Workload holds KMS credential allowing Decrypt on all keys/tenants
        |
Attacker compromises workload and calls KMS directly,
bypassing every Java check.
~~~

A better example:

- Java checks **principal, tenant, and resource ownership**.
- KMS key policy/role restricts **key ID and action**, using encryption context when supported.
- Raw root/private keys are never issued to workloads.
- Workload identities are scoped by environment and time.
- KMS audit logs help detect requests bypassing business APIs.

**No single layer solves everything**: KMS does not know all invoice permissions, and a Java application cannot prevent its KMS account from being abused if grants are overly broad.

## 13. Java 17 example: policy gate before using AES-GCM

The following snippet illustrates an **application-level policy check** before Encrypt/Decrypt. It connects three requirements:

1. **Valid identity/tenant/resource and operation permission.**
2. **Valid key purpose, algorithm, key state, and operation.**
3. **Proper AES-GCM usage** with nonce, AAD, and tag.

The program generates a **random DEK inside the JVM for demonstration**. In production, use **GenerateDataKey/KMS envelope encryption** and handle plaintext DEKs per policy. This is **not** a KMS client, a complete policy engine, or a replacement for real IAM.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Objects;
import java.util.Set;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class CryptographicPolicyDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int GCM_TAG_BITS = 128;
    private static final String PURPOSE = "billing-invoice-content";
    private static final String ALGORITHM = "AES-256-GCM";

    enum Role {
        BILLING_WRITER, BILLING_READER, AUDITOR, KEY_ADMIN
    }

    enum Operation {
        ENCRYPT, DECRYPT
    }

    enum KeyState {
        ACTIVE, LEGACY_READ_ONLY, SUSPENDED, DESTROYED
    }

    // Assumes actor has already been authenticated by a real identity system.
    record Actor(
            String principalId, String tenantId,
            Role role, boolean authenticated) {}

    // Metadata from a trusted registry; contains no raw keys.
    record KeyDescriptor(
            String keyId, String tenantScope,
            String purpose, String algorithm,
            KeyState state, Set<Operation> allowed) {

        KeyDescriptor {
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(tenantScope);
            Objects.requireNonNull(purpose);
            Objects.requireNonNull(algorithm);
            Objects.requireNonNull(state);
            allowed = Set.copyOf(allowed);
        }
    }

    record CiphertextRecord(
            String keyId, byte[] nonce, byte[] ciphertextAndTag) {}

    static void requireAllowed(
            Actor actor, KeyDescriptor key,
            Operation operation, String authoritativeTenant) {

        if (actor == null || !actor.authenticated()
                || actor.principalId() == null
                || actor.principalId().isBlank()
                || authoritativeTenant == null
                || !authoritativeTenant.equals(actor.tenantId())
                || !authoritativeTenant.equals(key.tenantScope())) {
            throw new SecurityException("Crypto use denied");
        }

        if (!PURPOSE.equals(key.purpose())
                || !ALGORITHM.equals(key.algorithm())
                || !key.allowed().contains(operation)) {
            throw new SecurityException("Crypto use denied");
        }

        if (operation == Operation.ENCRYPT) {
            if (actor.role() != Role.BILLING_WRITER
                    || key.state() != KeyState.ACTIVE) {
                throw new SecurityException("Crypto use denied");
            }
        } else if (operation == Operation.DECRYPT) {
            if (actor.role() != Role.BILLING_READER
                    || (key.state() != KeyState.ACTIVE
                        && key.state() != KeyState.LEGACY_READ_ONLY)) {
                throw new SecurityException("Crypto use denied");
            }
        } else {
            throw new SecurityException("Crypto use denied");
        }
    }

    // AAD is a length-prefixed sequence of fields, not naive concatenation.
    static byte[] aad(String tenant, String invoiceId)
            throws IOException {

        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            putField(out, "billing-policy/v1");
            putField(out, PURPOSE);
            putField(out, tenant);
            putField(out, invoiceId);
        }
        return buffer.toByteArray();
    }

    private static void putField(DataOutputStream out, String field)
            throws IOException {

        byte[] bytes = field.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    static CiphertextRecord encrypt(
            Actor actor, KeyDescriptor descriptor, SecretKey dek,
            String authoritativeTenant, String invoiceId,
            byte[] plaintext) throws Exception {

        requireAllowed(
            actor, descriptor, Operation.ENCRYPT, authoritativeTenant);

        // Simple demo: fresh random nonce per Encrypt call.
        // Production must have a strategy guaranteeing no repeats
        // under the same DEK, even across multiple instances/failovers.
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, dek,
            new GCMParameterSpec(GCM_TAG_BITS, nonce));
        cipher.updateAAD(aad(authoritativeTenant, invoiceId));

        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        return new CiphertextRecord(
            descriptor.keyId(), nonce, ciphertextAndTag);
    }

    static byte[] decrypt(
            Actor actor, KeyDescriptor descriptor, SecretKey dek,
            String authoritativeTenant, String invoiceId,
            CiphertextRecord stored) throws Exception {

        requireAllowed(
            actor, descriptor, Operation.DECRYPT, authoritativeTenant);

        // Never let untrusted data pick a different key ID.
        if (!descriptor.keyId().equals(stored.keyId())
                || stored.nonce() == null
                || stored.nonce().length != NONCE_BYTES) {
            throw new SecurityException("Invalid encrypted record");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, dek,
            new GCMParameterSpec(GCM_TAG_BITS, stored.nonce()));
        cipher.updateAAD(aad(authoritativeTenant, invoiceId));

        // doFinal returns plaintext only after tag verification succeeds.
        return cipher.doFinal(stored.ciphertextAndTag());
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey demoDek = generator.generateKey();

        KeyDescriptor key = new KeyDescriptor(
            "billing-dek-v3", "tenant-A", PURPOSE, ALGORITHM,
            KeyState.ACTIVE,
            Set.of(Operation.ENCRYPT, Operation.DECRYPT));

        Actor writerA = new Actor(
            "writer-A", "tenant-A", Role.BILLING_WRITER, true);
        Actor readerA = new Actor(
            "reader-A", "tenant-A", Role.BILLING_READER, true);
        Actor readerB = new Actor(
            "reader-B", "tenant-B", Role.BILLING_READER, true);
        Actor auditorA = new Actor(
            "auditor-A", "tenant-A", Role.AUDITOR, true);

        byte[] plaintext = "invoice=154;amount=250000"
            .getBytes(StandardCharsets.UTF_8);

        CiphertextRecord stored = encrypt(
            writerA, key, demoDek, "tenant-A", "invoice-154",
            plaintext);

        byte[] restored = decrypt(
            readerA, key, demoDek, "tenant-A", "invoice-154",
            stored);

        System.out.println("Authorized read: "
            + Arrays.equals(plaintext, restored));

        try {
            decrypt(readerB, key, demoDek,
                "tenant-A", "invoice-154", stored);
            throw new AssertionError("Expected deny");
        } catch (SecurityException expected) {
            System.out.println("Foreign tenant denied: true");
        }

        try {
            decrypt(auditorA, key, demoDek,
                "tenant-A", "invoice-154", stored);
            throw new AssertionError("Expected deny");
        } catch (SecurityException expected) {
            System.out.println("Auditor decrypt denied: true");
        }

        try {
            decrypt(readerA, key, demoDek,
                "tenant-A", "invoice-999", stored);
            throw new AssertionError("Expected tag failure");
        } catch (AEADBadTagException expected) {
            System.out.println("Wrong record AAD rejected: true");
        }

        KeyDescriptor retired = new KeyDescriptor(
            "billing-dek-v3", "tenant-A", PURPOSE, ALGORITHM,
            KeyState.LEGACY_READ_ONLY,
            Set.of(Operation.ENCRYPT, Operation.DECRYPT));

        try {
            encrypt(writerA, retired, demoDek,
                "tenant-A", "invoice-155", plaintext);
            throw new AssertionError("Expected deny");
        } catch (SecurityException expected) {
            System.out.println("Retired key encrypt denied: true");
        }

        // Never log DEKs or sensitive plaintext in production logs.
    }
}
~~~

Expected output:

~~~text
Authorized read: true
Foreign tenant denied: true
Auditor decrypt denied: true
Wrong record AAD rejected: true
Retired key encrypt denied: true
~~~

### 13.1. What the code illustrates

- **Fail closed** on wrong principal, tenant, role, purpose, algorithm, key usage, or state.
- **Encrypt** only with ACTIVE key state and an authorized writer for the tenant.
- **Decrypt** may use LEGACY_READ_ONLY per policy, but only for authorized readers.
- **AAD** binds ciphertext to tenant and invoice ID using deterministic byte encoding.
- **Authentication tag** blocks decryption if data context differs or ciphertext was modified.
- **Key ID** must not be taken arbitrarily from the record to pick keys outside a trusted registry.
- **Auditor role** does not inherently grant permission to read plaintext.
- **Nonce** is generated per ciphertext in the example; guaranteeing uniqueness at production scale requires dedicated design.

### 13.2. What the code does not solve

**This is a teaching model, not a production security library.**

1. **Actor.authenticated** is a simulated pre-authenticated flag; clients must never be able to set it to true.
2. **KeyDescriptor** must come from a trusted registry/config, not from a caller's payload.
3. The code lacks a real KMS: **KeyGenerator generates a DEK in the JVM**, without KEK, wrapped DEKs, or IAM grants.
4. The code does not emit KMS audit logs or handle real key versioning/migration.
5. **CiphertextRecord** contains mutable byte arrays; production requires defensive copies and safe serialization.
6. Random 96-bit nonces do not inherently guarantee zero collisions under high key volume or multiple instances; a strategy and usage limit are required.
7. Fine-grained resource authorization for **invoice ID** is missing. An actor authorized for a tenant may not be authorized for every invoice; the application layer must verify.
8. Demo data has no replay/rollback protection against substituting an older valid ciphertext.
9. Logging, quotas, persistence, backup/restore, KMS context, break-glass, and approvals are omitted.
10. An application account with overly broad IAM Decrypt permissions can still **call KMS directly**, bypassing the Java check function. KMS/IAM must enforce its own boundaries.

**The example's value lies in turning policy requirements into testable conditions, not claiming a single requireAllowed method can replace a full key management system.**

## 14. Real-world case: policy for a multi-tenant PaymentService

### 14.1. Business requirements

PaymentService stores invoice data, calls payment partners over HTTPS, and emits digitally signed webhooks. Tenants must be isolated, with long-term backups, auditing, and incident response capability.

The policy must cover **three key groups**:

| Purpose | Key and primitive | Policy conditions |
| --- | --- | --- |
| **Invoice at rest** | DEK + AES-GCM; KEK in KMS | Tenant/resource authorization, nonce/AAD, key ID/version, wrapped DEK |
| **Service transport** | TLS authenticated key establishment | Peer identity, certificate validation, protocol/group policy, business anti-replay |
| **Webhook signing** | Private signing key; trusted public verification key | Purpose-scoped Sign, key rotation, issuer/claims, timestamp/event ID |

### 14.2. Processing flow

~~~mermaid
sequenceDiagram
    participant U as Authorized client
    participant P as PaymentService
    participant K as KMS/HSM
    participant D as Database
    participant A as Audit system

    U->>P: Request over authenticated TLS
    P->>P: Verify principal + tenant/resource authorization
    P->>P: Select approved cryptographic profile + key reference
    P->>K: GenerateDataKey / Wrap per IAM + context
    K-->>P: Ephemeral plaintext DEK + wrapped DEK
    P->>P: AES-GCM Encrypt, nonce, expected AAD
    P->>D: Ciphertext + tag + nonce + wrapped DEK + version
    P->>P: Minimize plaintext DEK retention
    K->>A: Audit key use/policy
    P->>A: Audit request/key ID/version (do not log secret)
    P-->>U: Controlled result
~~~

### 14.3. Mandatory checks

- **If tenant B requests invoice A:** deny **before** using any DEK, even if KMS Unwrap could technically succeed.
- **If key state is LEGACY_READ_ONLY:** disallow encrypting new data while allowing legacy Decrypt per policy.
- **If AES-GCM tag is invalid:** never use any plaintext.
- **If a partner's certificate is untrusted:** never disable hostname/trust checks to keep sending data.
- **If a signing key is revoked:** stop issuing new webhooks with that key; update verifiers/trust and handle historical records.
- **If an old KEK is slated for destruction:** inventory data/backups still holding wrapped DEKs under it, test restores, and obtain approval.
- **If KMS Decrypt is abused:** treat it as a **key usage compromise**, even with no evidence of raw KEK export.

### 14.4. Policy cannot stay solely within the security team

Turning requirements into reality requires coordination:

- **Security governance:** approves algorithms, risk acceptance, cryptoperiods, and exceptions.
- **Platform/KMS team:** manages key references, grants, HSM controls, rotation, auditing, and recoverability.
- **Java application team:** implements business authorization, proper AAD, fail closed, and replay protection.
- **SRE/operations:** manages certificate renewal, secrets hygiene, backups, disaster recovery, and monitoring.
- **Auditor:** reconciles evidence across sources, detects drift, and flags overly broad permissions.

## 15. Exceptions, legacy migration, and crypto-agility

Not every enterprise can replace an entire system in a single deployment. Therefore **cryptographic policy must include an exception mechanism without letting exceptions become permanent shortcuts**.

### 15.1. What does a valid exception require?

At minimum:

1. **Use case and asset:** system, tenant, data type, and non-compliant algorithm/profile.
2. **Risk owner:** who holds authority to accept the risk.
3. **Technical/business rationale:** why immediate compliance is not possible.
4. **Risk assessment:** attack likelihood, affected data, and blast radius.
5. **Compensating controls:** network segmentation, permission limits, auxiliary protections, monitoring, rate limits, or scope reduction.
6. **Expiration/deadline:** clear end date and migration plan.
7. **Approval evidence:** an approval workflow that cannot be spoofed from a request.
8. **Monitoring:** who tracks exception usage and alerts on out-of-scope use.
9. **Rollback/kill switch:** how to block the use case if risk increases.

### 15.2. Disallow dangerous fallbacks

Anti-pattern:

~~~text
try AES-GCM with current policy
    if tag fails:
        try CBC legacy without authentication
    if still fails:
        use raw plaintext from request
~~~

Such an approach turns an **authentication failure** into a downgrade mechanism.

For a valid migration:

- Legacy data has a **trusted format/version**.
- The legacy read path has a **scope and expiry**, not driven by arbitrary attacker values.
- Upon successful read, data can be **re-encrypted to the new profile** per plan.
- **No new ciphertexts** are created using deprecated algorithms.
- Track remaining legacy record counts and deprecation progress.
- Never bypass authentication/authorization even when processing legacy formats.

### 15.3. Crypto-agility and versioning

An easily upgradable design requires:

- Explicitly recording **key ID/version and algorithm profile**.
- **Versioned** byte serialization for AAD, signatures, and KDF info.
- Avoiding hard-coded algorithms scattered throughout the codebase.
- Rejecting arbitrary algorithm strings from clients.
- Having **positive and negative tests** for old and new algorithms.
- Supporting switching new writes while handling historical data.
- Having safe **roll-forward/rollback** procedures considering key dependencies.
- Tracking emerging standards, library/provider capabilities, and compatibility needs.

### 15.4. Post-quantum transition

Systems requiring long-term data confidentiality should track **post-quantum key establishment/signature standards** and hybrid options as platforms support them, especially against **"harvest now, decrypt later"** threats.

However, cryptographic policy should not ask developers to manually concatenate **ECDH shared secrets + KEM secrets** using a custom formula or modify TLS handshakes themselves. Adopt **standardized/evaluated profiles, protocols, and implementations**, with versioning, threat modeling, interoperability tests, and legacy key handling plans.

**Classical ECDHE forward secrecy against signing key compromise** does not automatically guarantee protection against every future computational capability. This is one reason cryptographic policy must be **reviewed periodically**, rather than freezing algorithm names forever.

## 16. Auditing, compliance evidence, and violation detection

### 16.1. Which events should be logged?

| Event | Useful evidence |
| --- | --- |
| **Key creation/import** | Key ID/version, owner/custodian, algorithm, policy/approval reference |
| **Grant/policy change** | Principal, action, before/after, change ticket, approver |
| **Crypto use** | Key ID/version, workload, operation, timestamp, result, request ID |
| **Rotation/rekey** | Old/new keys, state transition, migration/rewrap progress |
| **Certificate/trust change** | Issuer, certificate/public key metadata, approval, validity, trust source |
| **Backup/restore** | Recovery plan, restore test results, key dependencies |
| **Suspension/revocation** | Reason, timestamp, client/cache updates |
| **Destruction** | Approval, dependency validation, KMS evidence |
| **Exception** | Risk owner, scope, duration, compensating controls, and review |
| **Incident** | Permissions/key material investigation, audit findings, corrective actions |

**Never log** raw keys, private keys, plaintext DEKs/KEKs, HMAC secrets, TLS traffic secrets, passwords, peppers, recovery shares, or sensitive plaintext.

### 16.2. Audits must protect integrity

If a single account can both use a KEK and delete audit logs, post-compromise forensics becomes very difficult. Separate write/read/delete permissions, define retention, use protected storage, include correlation IDs, and reconcile against **KMS logs, IAM history, change tickets, and inventory**.

Never equate "having logs" with "having prevented bad actions." **Enforcement must block violations upfront**; auditing serves detection and traceability.

### 16.3. Metrics to monitor

- Count/percentage of keys **without an owner/custodian**.
- Count of keys past cryptoperiod, review, or rotation due dates.
- Count of grants allowing Decrypt/Sign/Unwrap broader than scope.
- Rate of Encrypt/Decrypt failures due to key state, algorithm mismatch, or AEAD tag errors.
- Count of configs with certificate validation disabled.
- Percentage of services not yet on an approved TLS profile.
- Count of legacy ciphertexts/connections still using expired exceptions.
- Success rate of restore tests including unwrap capability.
- Incidents of manual key export or key logging appearing in production.
- Policy drift count and time to remediate.
- Count of break-glass actions and time to revoke privileges.
- Count of trust store/JWKS/key policy updates lacking approval.

Every metric needs an **owner and action** when thresholds are crossed; a pretty dashboard does not replace operational decisions.

## 17. Testing: proving policy enforcement

### 17.1. Positive and negative tests

A policy gate should test both permitted and prohibited cases:

| Test | Expectation |
| --- | --- |
| Tenant A writer Encrypts using tenant A's ACTIVE DEK | **ALLOW** |
| Tenant A reader Decrypts valid tenant A record | **ALLOW** |
| Tenant B reader requests Decrypt on tenant A record | **DENY** |
| LEGACY_READ_ONLY key used for new Encrypt | **DENY** |
| LEGACY_READ_ONLY key used for historical Decrypt per policy | **Conditional ALLOW** |
| Ciphertext or AAD modified | **AUTHENTICATION FAILURE** |
| Key ID not in trusted registry | **DENY** |
| Client-chosen algorithm outside allowlist | **DENY** |
| Signature valid under attacker-supplied public key | **DENY trust**, even if Verify returns true |
| KMS grant mismatches purpose/tenant | **DENY** |
| TLS certificate has wrong hostname or untrusted chain | **DENY connection** |
| Legacy algorithm exception expired | **DENY new operation** |
| KMS key disabled/revoked | **DENY use** per policy |
| Backup missing required KEK/DEK | **RESTORE TEST FAILURE** to fix before an incident |

### 17.2. Configuration and CI/CD testing

Include:

- Static checks detecting prohibited APIs/modes such as **AES/ECB**, insecure TrustManagers, and hard-coded secrets.
- Unit tests for **role-tenant-resource-key-operation** policy mappings.
- Integration tests against real **KMS IAM/key policies** or an equivalent test environment.
- TLS tests for certificate validation, hostname, and protocol/profile policy.
- Tests for AES-GCM tag/AAD/nonce strategy, input sizes, and error handling.
- Secret scanning across repositories, build artifacts, and configs.
- Migration tests reading old formats while only writing new formats.
- Restore tests recovering encrypted data along with key dependencies.

Never test using production private keys or log session secrets for debugging convenience. Test data and keys should be **isolated from production**.

### 17.3. Runtime drift detection

After deployment, verify:

- Are there new KMS grants outside the approved inventory?
- Did a certificate rotate while a client trust store remains stale?
- Was a workload given broad roles during an infrastructure-as-code refactor?
- Was a key deactivated while a plaintext DEK remains cached?
- Is a new service using a default provider/cipher differing from the approved profile?
- Are endpoints enabling legacy/0-RTT modes outside approved exceptions?

Passing CI does not guarantee runtime stays compliant; policy enforcement requires **monitoring actual changes**.

## 18. Incident response under cryptographic policy

### 18.1. Incident types to distinguish

| Incident type | Typical impact | Response direction |
| --- | --- | --- |
| **Raw DEK leaked** | Ciphertexts under that DEK risk decryption | Revoke access, generate new DEK, and re-encrypt as needed |
| **Raw KEK/root leaked** | Multiple DEKs/derived keys may be impacted | Assess blast radius, rotate/rekey/migrate |
| **KMS grant abused** | Decrypt/Sign possible via API despite non-exportable key | Revoke principal/grant, audit operations already performed |
| **Private signing key leaked** | Attacker can forge signatures/impersonate identity | Revoke/rotate, update trust/verifiers |
| **Trust anchor/JWKS tampered** | Verify accepts forged keys | Restore trust, investigate previously accepted messages |
| **AES-GCM nonce reuse** | Confidentiality and integrity may be lost | Stop using DEK, investigate data, replace key |
| **TLS certificate validation disabled** | MITM may occur | Restore configuration, investigate traffic/credentials |
| **Password verifier leaked** | Offline password guessing | Assess KDF/cost, notify/reset per policy |
| **Backup lost KEK** | Data cannot be recovered | Check recovery paths; may be irreversible data loss |
| **Policy/approval tampered** | Attacker grants permissions or weak algorithms | Restore baseline, reconcile IAM/KMS/audit |

### 18.2. Minimum response runbook

1. **Identify the affected key type or control**, not just the algorithm name.
2. **Isolate the principal/workload** or block the risky key operation.
3. **Preserve evidence**: KMS/HSM, IAM, key inventory, audit logs, and change history.
4. **Determine scope**: key IDs/versions, tenants, ciphertexts, signatures, backups, and processed data.
5. **Distinguish key material exposure from key usage compromise**: the two require different actions.
6. **Revoke permissions or keys** based on risk, avoiding premature destruction of keys still needed to recover unaffected data.
7. **Generate new keys/certificates**, updating trust and policies.
8. **Rewrap/re-encrypt/re-sign** based on the model and affected data; never assume one operation fixes everything.
9. **Test operations and backup/restore** after remediation.
10. **Post-incident policy drift review**: why did controls fail to prevent the issue, and which docs, CI checks, IAM, KMS, or runbooks must be updated?

**Changing a key ID does not make an attacker forget copied raw keys or plaintext.** Policy must prioritize assessing actual scope rather than simply marking "rotation complete."

## 19. Common mistakes when building cryptographic policy

| Mistake | Consequence | Adjustment |
| --- | --- | --- |
| **Policy only lists algorithm names** | Fails to govern purpose, mode, nonce, trust, lifecycle | Define profiles by use case and key type |
| **No data classification** | One rigid baseline for both ephemeral keys and long-term backups | Tie requirements to data class/retention |
| **Believing KMS non-exportable solves everything** | Workloads can still abuse Decrypt/Sign APIs | IAM least privilege + audit + business authorization |
| **Key owner without custodian** | No one operates rotation/recovery | Inventory owner/custodian and succession |
| **Letting clients pick arbitrary algorithms/key IDs** | Downgrade, key confusion, cross-tenant access | Trusted profiles and identity-based mapping |
| **Using AES-256-GCM while reusing nonces** | Loss of confidentiality/integrity | Nonce management and usage limits |
| **Skipping tag/AAD checks on errors** | Accepting tampered data | Fail closed |
| **Using raw passwords or SHA-256(password)** | Efficient offline guessing | Password-based KDF or random DEK/KMS |
| **Verifying signatures with request-supplied keys** | Attacker self-signs and supplies their own key | PKI/trusted registry/JWKS policy |
| **Disabling TLS hostname validation** | MITM | Never bypass; fix chain/trust properly |
| **No replay protection** | Reprocessing valid events/transactions | State, event ID, sequence, and expiry |
| **Omitting key version/metadata** | Migration/restore failures | Versioned envelopes and registry |
| **Retaining old KEKs indefinitely** | Increases exposure window | Cryptoperiods and destruction after dependency checks |
| **Destroying KEKs too early** | Loss of ability to open ciphertexts/backups | Restore tests + dependency inventory |
| **Exceptions without expiry** | Legacy algorithms persist forever | Risk owner, deadline, metrics |
| **Client-supplied policy-as-code** | Attacker downgrades policy | Signed/approved configs from trusted sources only |
| **Checking only in Java with broad KMS grants** | Bypassing application checks via direct API calls | Enforcement in both KMS/IAM and app |
| **Audit logs containing raw secrets** | Secret leakage through observability | Log minimal metadata, apply redaction |
| **Treating rotation as erasing prior leaked data** | Misjudging incident impact | Distinguish rewrap, re-encrypt, and exfiltration |
| **Not reviewing when standards/threat models change** | Accumulation of obsolete algorithms/paths | Crypto-agility, periodic reviews |

## 20. Checklist for building a cryptographic policy

### Governance and scope

1. **Ownership:** Does the document clearly specify policy owner and approval authority?
2. **Scope:** Does it cover required applications, environments, data classifications, tenants, and partners?
3. **Validity:** Are there `reviewDue`/version, changelog, and emergency change mechanisms?
4. **Responsibilities:** Are owner, custodian, key user, admin, and auditor roles separated?
5. **Exceptions:** Are risk acceptance, scope, expiry, compensating controls, and migration plans defined?

### Algorithms and implementation

6. **Allowlist:** Are algorithms, modes, parameters, key sizes, providers, and use cases fully specified?
7. **AEAD:** Does sensitive data use authenticated encryption and fail closed?
8. **Nonce/AAD:** Are per-key uniqueness strategies and trusted-source byte encodings/contexts defined?
9. **Hash/MAC:** Are plain SHA-256 hashes distinguished from HMAC/Signatures?
10. **Signatures:** Do signing keys have defined purposes and do verification keys come from trusted sources?
11. **KDF:** Is HKDF used for strong IKM and a password-based KDF used for passwords?
12. **Key agreement:** Are there authenticated handshakes, key schedules, and peer identity validation?
13. **TLS:** Are certificate/hostname/mTLS/PSK/0-RTT/resumption covered by policy?
14. **Provider/JDK:** Are libraries and security providers updated/tested without homegrown primitives?

### Key lifecycle and access control

15. **Generation:** Are keys generated via CSPRNG/KMS/HSM using approved algorithms?
16. **Inventory:** Are key ID/version, owner, custodian, purpose, state, and dependencies tracked?
17. **Usage:** Are Encrypt/Decrypt, Sign/Verify, Wrap/Unwrap, and Derive restricted per principal?
18. **IAM:** Are both KMS grants and business authorization enforced?
19. **Non-exportable:** Are high-value keys kept in appropriate boundaries and plaintext DEKs handled safely?
20. **Cryptoperiod:** Are lifetimes defined for new protection vs. legacy reading?
21. **Rotation:** Are KEK rewrap and DEK re-encrypt clearly distinguished?
22. **Backup/recovery:** Have restores been tested including key dependencies and context?
23. **Revocation/destruction:** Are approvals, fast permission revocation, and pre-destruction dependency checks in place?
24. **Secret hygiene:** Are raw keys/private keys/passwords excluded from logs/CI/repositories?

### Operations and compliance proof

25. **Enforcement:** Are real policy gates active in Java, IAM/KMS, TLS, and CI/CD?
26. **Fail closed:** Are bad configs/keys/certificates/tags/algorithms rejected properly?
27. **Negative testing:** Are wrong tenants, key states, algorithms, tags, certs, and replays tested?
28. **Audit:** Do key operations and policy changes produce protected log evidence?
29. **Monitoring:** Are drift, expired exceptions, overly broad grants, and overdue cryptoperiods detected?
30. **Incident response:** Are separate playbooks ready for raw key compromise, key usage compromise, and trust compromise?
31. **Crypto-agility:** Is there a migration/protocol-versioning roadmap and long-term requirement review?
32. **Operational recovery:** During security incidents or KMS outages, are safe fail-safe mechanisms used instead of bypassing crypto?

## 21. Self-check questions

**Q1.** Are cryptographic policy and algorithm allowlist the same thing?

**Answer:** No. An allowlist is one component of a policy. Policy must also govern **key purpose, access control, lifecycle, key material protection, cryptoperiod, audit, recovery, exceptions, and change governance**.

**Q2.** A service uses AES-256-GCM, yet the same DEK and nonce appear across two records. Does this satisfy secure encryption policy?

**Answer:** No. Reusing a nonce under the same GCM key can break confidentiality and integrity. A 256-bit key size does not fix nonce errors.

**Q3.** If KMS holds a non-exportable KEK, can a poorly scoped workload be granted Decrypt across all tenants?

**Answer:** No. An attacker compromising the workload can abuse the KMS API to unwrap/decrypt plaintext even without exporting the KEK. **IAM least privilege** and tenant/resource checks are required.

**Q4.** Why is storing only ciphertext and a wrapped DEK insufficient for future decryption?

**Answer:** Decryption may also require **key ID/version, KMS context, nonce, tag, AAD/format, and KEK access permissions**. Missing key dependencies can cause restores to fail even with intact ciphertexts.

**Q5.** Should a JWT token be allowed to specify an arbitrary JWKS URL and use the returned key for Verify?

**Answer:** No. Endpoints and issuers must be **trusted via configuration**; key IDs only select within the permitted key set. Otherwise, an attacker can forge tokens, signatures, and public keys.

**Q6.** Does TLS 1.3 automatically permit a service to read invoices across all tenants?

**Answer:** No. TLS secures the transport channel and authenticates peers per configuration. Reading records still requires **business authorization** by principal and tenant.

**Q7.** Why can a key stop being allowed for new Encrypts while still being permitted to Decrypt old records?

**Answer:** Policy can separate the **new-data protection cryptoperiod** from the phase needed to process historical data. After rotation, a key may remain in a **legacy read-only** state if platform/policy allows.

**Q8.** Does KEK rotation mandate replacing DEKs and re-encrypting ciphertexts?

**Answer:** No. The **same DEK can be rewrapped** under the new KEK, keeping old ciphertexts intact. However, if a DEK or raw KEK/wrapped DEK was exposed, DEK replacement/re-encryption must be assessed separately.

**Q9.** Why doesn't a cryptographic policy YAML file guarantee system compliance by itself?

**Answer:** It only expresses requirements/configuration. **Enforcement** is required across Java, KMS/HSM IAM, TLS/providers, CI/CD, and actual audits. If grants allow bypassing the Java gate, the policy is not fully enforced.

**Q10.** Can a legacy algorithm exception be kept indefinitely because customers have not upgraded yet?

**Answer:** It should not be. It must have a **risk owner, scope, compensating controls, expiry, migration deadline, and review**. If the risk becomes unacceptable, operations must be denied instead of extending exceptions forever.

**Q11.** Why do Argon2id/PBKDF2 differ from HKDF in policy?

**Answer:** Password-based KDFs raise the computational cost of guessing passwords; HKDF is for **strong key material** and domain separation. Fast HKDF does not replace offline guessing resistance for weak passwords.

**Q12.** If a private signing key is protected inside an HSM, is it safe to let an app Sign any payload?

**Answer:** No. A workload with Sign permission can be abused to produce valid signatures on unauthorized content. **Purpose, principal, payload schema, approval, and audit** must be constrained.

**Q13.** Given a valid AEAD tag on a transaction, why is idempotency still necessary?

**Answer:** A ciphertext/message with a valid tag can still be replayed. AEAD protects integrity/authenticity under a key; business logic needs **freshness and state** to avoid duplicate processing.

**Q14.** Why does cryptographic policy need both a key owner and a key custodian?

**Answer:** The owner decides **purpose and risk**, while the custodian is responsible for **custody and lifecycle execution**. Without clear accountability, grants, rotation, backups, and revocation get neglected during personnel changes.

**Q15.** If a root key is compromised, does changing only the HKDF label restore confidentiality for old data?

**Answer:** No. An attacker with the root key and public context can re-derive old child keys. Assess the root scope, affected child keys/data, and execute an appropriate rekey/re-encrypt plan.

**Q16.** Can certificate validation be turned off if a target service has a certificate error and the API must work immediately?

**Answer:** It should not be. Doing so removes peer authentication and can allow MITM attacks. Fix the chain/trust/certificate through proper procedures, or apply a risk-analyzed contingency plan without stripping core protections.

**Q17.** How does key usage compromise differ from raw key compromise?

**Answer:** In a key usage compromise, an attacker has **permission to call Sign/Decrypt/Unwrap** via API without seeing raw key bytes. In a raw key compromise, an attacker holds the secret bytes and can operate outside the controlled system. Both require incident response, though **scope and actions** may differ.

**Q18.** Why must policy include crypto-agility without accepting client-chosen algorithms?

**Answer:** Crypto-agility is the ability to switch profiles/versions **with approval and migration**, not letting attackers dictate algorithms. Systems must choose algorithms from an **allowlist/trusted configuration** and block downgrades.

## Conclusion

**Cryptographic policy** translates cryptographic principles into requirements with **owners, scope, controls, and enforcement evidence**. An effective policy defines **permitted algorithms, key purposes and permissions, key generation sources, storage, cryptoperiods, rotation, revocation, destruction, recovery, and auditing**, while separating responsibilities across **key owners, custodians, administrators, workloads, and auditors**.

In Java systems, policy must be carried consistently across **JCA/JCE, TLS/JSSE, KMS/HSM, IAM, DEKs/KEKs, and envelope encryption**, not just in one configuration file. **AEAD nonce/AAD/tag handling, digital signature trust, password KDFs, authenticated key establishment, key usage limits, fail-closed behavior, and business authorization** must be tested against real use cases.

**A strong algorithm used outside policy can still protect the wrong object or operate improperly. Cryptographic policy only holds real value when every key and algorithm decision has an enforcement point, an accountable owner, and verifiable evidence.**
