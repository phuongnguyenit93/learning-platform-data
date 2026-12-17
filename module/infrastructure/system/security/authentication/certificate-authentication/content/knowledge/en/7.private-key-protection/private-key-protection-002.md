# Operating System Key Stores, HSMs, and TPMs

The private key is the secret component that determines the ability to create signatures or prove control over an identity in digital certificate authentication. If a private key is copied, others can use it to impersonate the subject until the associated key and certificate are disabled or no longer accepted. Therefore, where a key is stored and how cryptographic operations are performed matter just as much as choosing an algorithm or certificate lifetime.

Three mechanisms commonly used to protect private keys are **operating system-provided key stores**, **HSMs (Hardware Security Modules)**, and **TPMs (Trusted Platform Modules)**. They can coexist within an architecture, yet they have different goals and protection boundaries. An OS key store provides management interfaces and access control for applications or users; an HSM provides a dedicated hardware environment to generate, store, and use keys; a TPM provides a root of trust bound to a specific device, supporting key protection and platform state measurement.

## 1. Why Protect Private Keys at Storage?

A digital certificate typically contains a public key and identifying information signed by a CA. The corresponding private key is not inside the certificate and must be protected separately. During an authentication session, the subject may need to sign handshake data, sign a challenge, or perform another cryptographic operation to prove possession of the key.

If a private key is stored as an ordinary file, anyone with read access to the file or access to a backup may be able to use the key. Malware running under the same account, a compromised administrative account, misconfigured permissions, a lost device, or unprotected file backups can all expose the key.

Goals of a secure key storage mechanism include:

- **Confidentiality:** prevent unauthorized parties from reading or exporting the private key.
- **Integrity:** prevent undetected substitution, modification, or misuse of the key.
- **Usage control:** allow only authorized subjects, processes, or roles to perform defined operations.
- **Non-repudiation within an appropriate scope:** help bind signing operations to a controlled key; however, cryptographic evidence does not by itself prove which individual directly initiated an action if credentials or the control environment are shared.
- **Auditability:** record who or which component requested key usage, when, for what purpose, and the outcome, without writing key contents to logs.
- **Controlled recoverability:** ensure the key can be recovered when needed without creating extra copies that are easy to steal.

No single storage mechanism eliminates all risk. The mechanism should be selected based on the key's value, threat model, operational capability, and the consequences if the key is compromised.

## 2. Operating System-Provided Key Stores

An operating system key store is a service or mechanism provided by the OS to generate, store, locate, protect, and use cryptographic keys. Applications request operations through a key management interface rather than directly reading key material from an ordinary file.

A key store can manage:

- Private and public keys.
- Digital certificates associated with keys.
- Attributes regarding owner, usage purpose, algorithm, and lifetime.
- Access permissions by user, group, service, or process.
- Policies permitting or forbidding key export.
- References to key-protecting hardware, if available.

A key store may be implemented entirely in software, protected by OS security mechanisms, or backed by hardware such as a TPM or HSM. Thus, the phrase "stored in the OS key store" is not enough to conclude that a key resides in hardware or cannot be exported. The actual storage provider and policy must be verified.

### 2.1. Common Protection Layers

An OS key store can combine multiple layers:

1. **Identity isolation:** keys belong to a specific user, service, or system identity.
2. **Access control:** only authorized components may request operations on the key.
3. **Encryption at rest:** key data is encrypted on storage media; decryption may depend on credentials or OS protection keys.
4. **Purpose binding:** keys may be restricted to signing, decryption, or a specific set of operations.
5. **Export control:** policies may prohibit exporting the private key outside the store or allow export only in a protected form.
6. **Auditing:** log key usage requests and critical administrative events.

These layers reduce the need for applications to manage key files themselves, though effectiveness depends on configuration, OS hardening, and privilege boundaries between processes.

### 2.2. Strengths and Limitations

The main strengths of an OS key store are integration with user and service identities, built-in permission mechanisms, centralized lifecycle management within the device scope, and convenient usage. For many standard applications, this is a reasonable choice if the key store is properly configured and the protection level matches the risk.

Limitations to note:

- If keys are stored in software, malware or an account with sufficient privileges may attempt to extract the key once the store has decrypted it.
- Encrypting key files at rest does not prevent a process permitted to use the key from generating unauthorized signatures if that process is hijacked.
- Overly broad administrative accounts or system privileges can weaken protection boundaries.
- Backup, migration, and recovery capabilities may allow keys to be exported or duplicated.
- Protection mechanisms and assurance levels vary by configuration and hardware; they cannot be inferred merely from the term "key store."

A critical point is distinguishing **unable to read the key** from **unable to use the key**. An application might not be able to extract the private key value yet still have permission to call the key store to sign data. If the application is compromised, an attacker can abuse signing privileges without exporting the key.

## 3. What Is an HSM?

An HSM (Hardware Security Module) is a dedicated hardware device or module for generating, storing, and executing cryptographic operations within a specifically designed security boundary. Keys can be generated inside the HSM and kept within the device's protected boundary. Applications send requests for signing, decryption, or authorized operations to the HSM; the HSM performs the operation and returns the result without exposing the private key.

HSMs are commonly used when keys are high-value, shared across multiple services, or require strict control, auditing, and governance. For example, CA signing keys, signing keys for critical authentication services, or keys used in compliance-regulated workflows may be protected by an HSM.

### 3.1. Core Functions of an HSM

- **In-hardware key generation:** generate keys using an internal entropy source and mechanisms designed to protect key generation.
- **Key storage within hardware boundary:** private keys can be marked non-exportable in plaintext.
- **Cryptographic execution:** signing, decryption, or supported operations occur inside the module.
- **Usage access management:** enforce authentication, role-based access control, and operation policies.
- **Auditing:** record usage and administrative events according to device capabilities.
- **Protection and recovery:** support encrypted key backups, cloning, or recovery under multi-party governance procedures, depending on design.

An HSM can provide stronger physical and logical protection than a software key store, but that does not mean an HSM automatically protects the entire application. If a service is allowed to ask the HSM to sign arbitrary data, an attacker who hijacks that service can still abuse that permission.

### 3.2. Non-Exportable Keys vs. Protected Exportable Keys

Many HSM implementations allow creating non-exportable keys. The key is used inside the HSM and cannot be extracted as plaintext private key material. This is an important property when limiting key duplication is required.

Some workflows require moving or backing up keys. An HSM may support exporting keys wrapped with another protection key or backing them up within a security domain. This capability must be governed by policy, administrative privileges, and multi-party approval procedures. "Non-exportable" and "securely backed up" are distinct properties; organizations must understand the exact mechanisms of the device in use.

### 3.3. Limitations and Operational Costs

- HSMs require capital investment, deployment, monitoring, maintenance, and device lifecycle management.
- Cryptographic operations via an HSM may have throughput, latency, or concurrent session limits.
- Misconfigured permissions and governance can cause account lockouts, loss of key usability, or excessive privilege grants.
- Algorithm and protocol compatibility depend on device model, firmware version, and policy.
- Redundancy, high availability, and disaster recovery planning are required; a single HSM can become a single point of failure.
- Key backups must be carefully designed so they do not negate the benefits of keeping keys in hardware.

## 4. What Is a TPM?

A TPM (Trusted Platform Module) is a dedicated security processor attached to a device or platform. A TPM provides cryptographic functions and protected storage to help establish a root of trust for the device. It can generate or protect keys, store boot-state measurements, and support platform state attestation.

Unlike an HSM, which is typically designed to serve high-value cryptographic operations for an organization or multiple services, a TPM is usually bound to a specific device and supports protecting the identity and state of that device. A TPM can help bind key usability to the platform or an approved state.

### 4.1. Key Security Functions

- **Key generation and protection:** a TPM can generate keys and retain key material within its protected boundary; keys can be used through supported operations.
- **Platform-bound keys:** certain keys can be generated or protected under TPM hierarchies and policies, making them difficult or impossible to migrate to another device.
- **Sealing:** data or key usability can be bound to platform measurement values, such as an expected boot state. Only when policy conditions match does the TPM allow releasing the data or using the key.
- **PCRs (Platform Configuration Registers):** registers storing cumulative measurements of platform state. They can serve as inputs to sealing or attestation policies.
- **Attestation:** a TPM can produce cryptographic evidence of measurements or platform state so another party can evaluate whether the device booted into an expected state.

Sealing does not mean the TPM inherently understands whether every device state is secure. Outcomes depend on how the organization selects measurements, PCR policies, trusted boot chains, and how the verifier interprets the evidence.

### 4.2. TPM and Certificate Authentication

A TPM can protect the private key corresponding to a device or service certificate. The key can be generated inside the TPM and used to sign proof-of-possession without exporting the private key into ordinary memory. A CA-issued certificate can bind that public key to a device or subject identity per policy.

A TPM can also support attestation so a relying party evaluates platform state before granting access. High-level example:

1. The device generates a key pair protected by the TPM.
2. The public key is submitted in a certificate request or registered with an identity management authority.
3. The CA or registrar verifies identity and required evidence.
4. During authentication, the device uses the TPM to sign a challenge or measurement data per the protocol.
5. The relying party verifies the signature and, if required, checks attestation evidence against device-state policy.

A certificate proves the binding between a public key and an identity under CA policy. Attestation provides additional information about platform state or measurements. Both forms of evidence serve different purposes, and attestation should not be treated as a substitute for certificate chain verification.

### 4.3. TPM Limitations

- A TPM generally has capacity and throughput suited for device identity or key protection, not necessarily for serving as a high-volume central cryptographic processor.
- Keys can be bound to the device, making migration or recovery after hardware failure complex.
- Hardware changes, boot configuration updates, or legitimate patches may alter PCR measurements and cause sealing policies to stop matching.
- Attestation is only valuable if measurements, roots of trust, verification flows, and evaluation policies are properly designed.
- A TPM cannot prevent abuse if software is allowed to ask the TPM to sign arbitrary data.
- A TPM does not replace account protection, software patching, access control, and device monitoring.

## 5. Comparing OS Key Stores, HSMs, and TPMs

| Criterion | OS Key Store | HSM | TPM |
|---|---|---|---|
| Primary goal | Manage keys tied to users, services, or devices | Protect keys and execute cryptographic operations in a dedicated module | Establish device root of trust, protect keys, and support measurement/attestation |
| Protection boundary | OS services and security mechanisms; may be hardware-backed | Dedicated hardware and firmware | Security processor bound to the platform |
| Typical scope | A single device or OS environment | Organization, critical services, or cryptographic infrastructure | A specific device or platform |
| Non-exportability | Depends on store type and storage provider | Typically supports non-exportable key policies | Keys can be protected and bound to the TPM; migration is policy-restricted |
| Operation execution | May run in software or offload to supporting hardware | Executed inside the HSM | Executes operations supported by the TPM |
| Device state binding | Depends on OS and hardware mechanisms | Not a core goal, though device authentication mechanisms may exist | Can bind to platform measurements and state |
| Governance and auditing | Integrated with OS identities and permissions | Specialized governance, role separation, and auditing | Management tied to device, key policies, and attestation |
| Main limitations | May be affected if the OS or account is compromised | Cost, complexity, throughput, and hardware dependency | Device-bound, performance limits, and dependence on measurement policies |

These three mechanisms should not be viewed as mutually exclusive options. An OS key store can provide a unified interface while the actual key is protected by a TPM or HSM. An architecture might use a TPM to protect device identity, an HSM to protect CA or central signing keys, and an OS key store to manage application permissions.

## 6. Hybrid Models and Trust Boundaries

A key protection architecture can be organized in multiple layers:

```text
Application / Service
        │ requests operation under granted permissions
        ▼
Key Store or Key Management Service
        │ checks identity, permissions, and purpose
        ├───────────────┐
        ▼               ▼
      TPM              HSM
  Device-bound keys   Critical infrastructure keys
  and attestation     and centralized cryptographic ops
        │               │
        └───────┬───────┘
                ▼
       Cryptographic result returned
       without exporting private key
```

The diagram illustrates a conceptual organization; actual architectures depend on device and service capabilities. The core principle is that applications only receive permission to use a key according to policy. Private key material may never be returned to the application.

Each layer has its own trust boundary:

- **Application:** may have bugs or be compromised; should only have permission to request necessary operations.
- **Key store/management service:** authenticates requests, enforces permissions and policies; must be configured not to grant broader permissions than needed.
- **TPM/HSM:** protects key material and executes permitted operations; still requires administration, updates, configuration, and monitoring.
- **Administrators:** can modify policies or device configurations; require separation of duties and proper approvals.
- **Relying party:** verifies certificates, proof of possession, and additional conditions before accepting an identity.

Placing a key in hardware reduces the likelihood of key extraction, but does not by itself prevent an authorized application from performing unauthorized operations. The type of data signed, permitted caller identities, frequency, session context, and approval workflows for sensitive operations must be constrained.

## 7. Selecting Storage Based on Risk Level

Choosing a key store should start by asking what the key is used for, what the impact of exposure is, and who needs to use it.

| Key Type or Scenario | Potentially Suitable Mechanism | Considerations |
|---|---|---|
| Personal or service key with moderate risk needing identity-based permissions | Well-configured OS key store | Integrates user/service permissions and simplifies management; verify actual protection level |
| Device identity key needing hardware and boot-state binding | TPM | Can protect device-bound keys and support attestation |
| CA signing key, root signing key, or very high-value service key | HSM | Requires dedicated hardware boundary, strict administrative control, and auditing |
| Service needing centralized key management interface with hardware protection | Key store/management service combined with HSM or TPM | Separates interface and usage permissions from where key material resides |
| Device needing offline operation where keys must survive failure | Consider key store with protected backup or redundant HSM architecture | Must balance recoverability against the risk of creating key copies |

This is general guidance, not a rigid rule. Some environments may use remote key management services or shared hardware modules. What must be ensured is that the chosen mechanism satisfies policy, threat model, availability requirements, and operational capabilities.

## 8. Access Control and the Principle of Least Privilege

A secure key can still be abused if too many components are permitted to use it. Policies should grant permissions according to the principle of least privilege:

- Only necessary identities or services may request operations on a key.
- Separate key store administration, approval of sensitive operations, and routine key usage.
- Restrict usage purpose by key type, such as authentication signing only or certificate signing only.
- Do not use one key for multiple unrelated purposes if keys can be separated.
- Require additional authentication or multi-party approval for high-impact operations.
- Revoke permissions immediately when a user, service, or device no longer needs to use the key.
- Audit policy changes and anomalous key usage.

Separation of duties is especially critical for CA and root keys. A single individual should not have unchecked authority to generate, approve, use, back up, and recover high-value keys. Multi-party controls reduce risk from a single compromised account or individual.

## 9. Backup, Recovery, and Availability

Non-exportable keys reduce the risk of copying, but can increase the risk of key loss if a device fails or is replaced. A protection strategy must address both confidentiality and recoverability.

### 9.1. OS Key Stores

Backup capabilities depend on how the store is implemented. If keys are exportable, backups must be encrypted, access-controlled, tracked by location, and assigned retention limits. If keys are bound to a device or hardware, backups might not restore onto a different device. Recovery procedures must be tested before an incident occurs.

### 9.2. HSMs

HSMs can support key backup and recovery via dedicated protection mechanisms, such as encrypted backup packages or cloning across devices within the same security domain. Backups require authorization, multi-party control, and integrity checks. HSM redundancy must be designed so losing one device does not disable critical keys.

Not every HSM key can be backed up or exported. For non-migratable keys, organizations may need a strategy for key replacement and certificate re-issuance if a device is lost. Policies must determine this impact beforehand.

### 9.3. TPMs

TPM-bound keys are typically device-dependent. When a device fails or the TPM is replaced, the key may not be recoverable on new hardware. Some architectures use pre-designed recovery mechanisms, wrapped keys, or identity re-enrollment workflows. One should not assume a TPM key can be cloned verbatim to another device.

### 9.4. Balancing Confidentiality and Recovery

The more convenient backups are, the more copies or attack points they usually introduce. Having no backup can eliminate recoverability. Decisions must weigh the key's criticality, ability to re-establish identity, outage impact, and governance policies.

## 10. Auditing and Monitoring Key Usage

A key protection mechanism must provide sufficient information to detect anomalous usage without exposing secrets. Events to consider logging:

- Key generation, import, attribute changes, and policy changes.
- Granting or revoking key usage permissions.
- Signing, decryption, or critical cryptographic operation requests, along with requester identity.
- Authentication failures, denied requests, and operations exceeding limits.
- Key export, backup, recovery, or deletion, if permitted.
- Hardware state, trust configuration, or firmware changes according to mechanism capability.
- Attestation failure events or platform states failing to meet policy.

Logs must be protected from tampering, restricted for read access, and retained per policy. Do not log private key values, passphrases, decrypted data, or reusable authentication credentials. Alert when a key is used from an unusual identity, time, frequency, or purpose.

## 11. Key Lifecycle Management Across Key Stores, HSMs, and TPMs

Key protection does not end after key creation. A complete lifecycle typically includes:

1. **Define requirements:** key type, purpose, algorithm, lifetime, sensitivity, and recovery requirements.
2. **Generate key:** use an approved entropy source and generation mechanism; prefer generating inside the protection boundary when non-exportability is required.
3. **Enroll and bind certificate:** place the public key in a certificate request; verify identity and purpose per CA policy.
4. **Grant usage permissions:** restrict authorized users, services, and operations.
5. **Use and monitor:** perform cryptographic operations through a protected interface; monitor and audit events.
6. **Back up or recover:** perform only if permitted by policy and protected commensurately.
7. **Rotate:** generate a new key periodically or upon risk changes; issue a new certificate and transition relying parties.
8. **Revoke:** when compromised or no longer authorized, revoke the certificate and block operations with that key.
9. **Destroy or decommission:** delete the key via store or hardware mechanisms, handle backups, and record the outcome.

For long-term data signing keys, retiring a key does not necessarily mean immediately deleting all evidence needed to verify historical signatures. Preventing new signatures must be separated from maintaining data needed to validate signatures created in the past.

## 12. Common Mistakes in Selection and Operations

- **Assuming OS key stores always keep keys in hardware:** verify the actual storage provider and non-exportability policy.
- **Assuming an HSM prevents all forgery:** an HSM protects key material, yet an authorized application can still request signatures on malicious data.
- **Treating TPMs and HSMs as identical devices:** TPMs are typically bound to a platform and attestation; HSMs typically serve dedicated key management and cryptographic operations at organization or service scope.
- **Enabling only encryption at rest:** usage permissions, export rights, backups, recovery, and governance must also be controlled.
- **Failing to distinguish unreadable from unusable:** a non-exportable key can still be abused via APIs if calling permissions are too broad.
- **Failing to plan for hardware failure:** TPM-bound or non-migratable HSM keys may lose recoverability without a prior strategy.
- **Uncontrolled key backups:** backups or weak passphrases can become an easier attack path than the original device.
- **Sharing one key across multiple purposes:** an incident in one purpose can affect all services using that key.
- **Not reviewing status and permissions:** departed users or services may continue requesting key usage if permissions are not revoked.
- **Neglecting auditing:** missing logs make detecting abuse or scoping incidents difficult.

## 13. Illustrative Selection Scenarios

| Scenario | Potentially Suitable Approach | Points to Verify |
|---|---|---|
| A service needs its own signing key, permissioned by service identity | OS key store or hardware-backed key management service | Whether the key is non-exportable, how signing permissions are constrained, and how the service account is protected |
| A device needs to prove identity bound to that physical device | TPM | Whether the key is generated and bound to the device; whether attestation and recovery workflows are clear |
| A CA needs to protect certificate-issuing keys | HSM | Role separation, multi-party approval, secure backup, and hardware redundancy |
| An organization wants centralized key governance across many services | Key management service combined with HSM or suitable hardware mechanism | Caller identities, per-key policies, auditing, partitioning, and availability |
| Personal workstation needs to protect user keys | OS key store, potentially TPM-backed | Whether keys are bound to user or device, export rights, protection upon account compromise, and recovery on device loss |

These scenarios do not replace a threat model assessment. An organization may need to combine multiple mechanisms and classify keys by sensitivity rather than picking one solution for every key.

## 14. Pre-Deployment Key Review Checklist

Before deploying a key into production, confirm:

- What is the key's purpose and what is the impact if exposed?
- Does the OS key store hold the key in software or with hardware protection?
- Does the HSM or TPM satisfy required algorithms, purposes, and protection levels?
- Is the key exportable? If so, who is permitted to export it and how is the export protected?
- Which operations can applications request? Are data, frequency, and caller identities restricted?
- Are administration, approval, and usage permissions separated?
- Are backup, recovery, redundancy, and recovery testing procedures in place?
- Was the key generated inside an appropriate protection boundary and correctly bound to its certificate?
- Do logs record critical operations without disclosing secrets?
- Are rotation, revocation, incident response, and destruction procedures defined?
- If the device or protection hardware is lost, damaged, or replaced, how will the service recover or re-issue its identity?

OS key stores, HSMs, and TPMs provide different protection boundaries. OS key stores simplify management by system identity and permissions; HSMs protect keys and execute cryptographic operations inside dedicated hardware; TPMs bind keys to a platform and can support measurement, sealing, and attestation. The right choice depends on key value, threat model, operational capability, and recovery requirements. Regardless of where a private key is stored, it still requires least privilege, auditing, rotation, and compromise response procedures.
