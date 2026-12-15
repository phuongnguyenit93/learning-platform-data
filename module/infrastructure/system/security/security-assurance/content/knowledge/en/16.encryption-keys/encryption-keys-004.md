# Key Management: Verifiable Cryptographic Key Lifecycle Governance

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **key management** and the role of cryptographic keys in protecting confidentiality, integrity, authentication, and data recoverability.
2. Distinguish symmetric/asymmetric keys, **Data Encryption Keys (DEK), Key Encryption Keys (KEK), root keys, wrapping keys, signing keys, TLS private keys**, and related credentials.
3. Describe the key lifecycle: design, generation, registration, storage, distribution, usage, monitoring, rotation, revocation, archival, recovery, and destruction.
4. Design key management architectures using **KMS/HSM, envelope encryption, key hierarchies, access policies, separation of duties, and backup/recovery**.
5. Assess risks of key exposure, overbroad decryption rights, key reuse, hard-coded secrets, key loss, incomplete rotations, and accidental key deletion.
6. Translate security objectives into traceable **key inventories, requirements, security controls, test cases, and audit evidence**.
7. Measure operational effectiveness, handle key compromises, and maintain **crypto agility and continuous assurance** as systems or cryptographic requirements evolve.

In the **SECURITY_SECURITY_ASSURANCE** module, simply turning on encryption does not prove data is protected. Organizations must demonstrate that **keys are generated properly, stored safely, used solely by authorized principals, tracked and changed per policy, recoverable when needed, and properly revoked/destroyed at end-of-life**. Key management is an end-to-end control chain linking risk assessment, architecture, operations, testing, auditing, and remediation.

## 1. What Is Key Management?

**Key management** is the set of policies, processes, roles, technologies, and evidence governing **the entire lifecycle of cryptographic keys**. The objective is to ensure keys originate from trusted sources, are adequately protected, are used solely for authorized purposes, and continue meeting requirements when rotation, recovery, or destruction is needed.

A system may use strong encryption algorithms yet still fail if:

- Keys are stored in source code, config files, or logs.
- Multiple applications share an ownerless key.
- Application accounts can read plaintext or request unlimited decryptions.
- Personnel can both grant key usage rights and self-approve/delete audit evidence.
- Rotation swaps only a KMS alias while legacy data remains dependent on the old key.
- A key is deleted before backups needing restoration are handled.
- Nobody knows which key protects which data, in which environment/account/region.

**Principle:** Key security is not just keeping key bytes secret. It also means **controlling who can request cryptographic operations, in what context, on which data, for what purpose, and with what evidence**.

### 1.1. Keys, Passwords, Tokens, and Certificates

| Concept | Role | Example |
|---|---|---|
| **Cryptographic key** | Secret or public parameter used in cryptographic algorithms | AES key, private/public key pair |
| **Password/PIN** | User-known secret, often used for authentication or unlocking authenticators | Login password |
| **API token/credential** | Evidence granting access to a service | Access token, client secret |
| **Certificate** | Binds a public key to an identity/attributes under a certification system | TLS certificate |
| **Secret** | Sensitive value needing protection—could be a key, token, password, or other credential | Database password |
| **KMS/HSM** | Service/hardware supporting key creation, storage, control, and usage | Cloud KMS, Hardware Security Module |

A **certificate is not a private key**. Certificates generally carry public keys and verification info; the corresponding private key must be protected separately. Nor does KMS automatically manage all application secrets or tokens unless the organization integrates them and designs their lifecycles.

### 1.2. Which Objectives Does Key Management Protect?

| Objective | Scenario Under Poor Key Management | Requirements to Consider |
|---|---|---|
| **Confidentiality** | Attacker obtains key or permission to decrypt data | Limit usage/decryption rights, protect key material |
| **Integrity** | Signing key leaked or wrong algorithm used | Protect signing keys, verify signatures, and rotate |
| **Authentication** | Service authentication private key compromised | Control certificate/private-key lifecycle |
| **Availability** | Key lost/wrongly destroyed renders data unreadable | Backups, recovery, key dependency inventory |
| **Accountability** | Unknown who used keys or audit logs deleted | Audit events, identities, policy versions, SoD |
| **Resilience** | Single key compromise affects all tenants/datasets | Key partitioning, blast radius limits, crypto agility |

### 1.3. Key Management Is Not Synonymous with Encryption

- **Encryption** protects data using algorithms and keys.
- **Key management** governs the ability to create, retain, use, alter, and destroy keys.
- **Access control** decides which principals can request key operations.
- **Secret management** governs diverse secrets; it may integrate with KMS yet carries a broader scope.
- **Certificate management/PKI** handles identities, certificates, issuance, and revocation.
- **Data protection** further encompasses classification, minimization, backups, audits, retention, and data erasure.

An encryption control is effective only when **algorithms, modes, implementations, key management, access rights, and testing methods** all align with the objective.

## 2. Key Types and Hierarchical Structures

### 2.1. Symmetric and Asymmetric Keys

**Symmetric cryptography** uses the same secret key for encryption/decryption or data protection operations under the corresponding algorithm. It generally suits large data volumes, though key distribution and usage permissions require careful governance.

**Asymmetric cryptography** uses a mathematically linked key pair:

- **Public key** can be distributed to verify signatures or encrypt under appropriate protocols.
- **Private key** requires strict protection; key leakage can compromise authentication, signing, or decryption capabilities per design.

Not every public-key operation is "encrypting with a private key"; **digital signing and encryption** are distinct purposes requiring proper algorithms and protocols.

### 2.2. Common Key Roles

| Key Type | Role | What Needs Governance |
|---|---|---|
| **DEK (Data Encryption Key)** | Encrypts data or a defined data scope | Scope, key version, data copies, usage rights, and rotation |
| **KEK (Key Encryption Key)** | Wraps/encrypts DEKs to protect them | Unwrap permissions, policies, key hierarchy, and recovery |
| **Root/master key** | Trust root of a key hierarchy | Strict protection, backups, quorum/dual control, and disaster recovery |
| **Wrapping key** | Protects other keys in storage or transit | Wrapping algorithms, unwrap rights, and versioning |
| **Signing key** | Generates digital signatures for artifacts, tokens, or messages | Authorized signers, key custody, timestamps, verification, compromise response |
| **TLS private key** | Proves endpoint identity during TLS | Certificate binding, renewal, deployment, revocation, export rights |
| **Key agreement key** | Participates in deriving shared secrets per protocol | Parameters, protocol, validation, and key derivation |
| **HMAC key** | Generates/verifies message authentication codes | Purpose separation, key scope, and rotation capability |

**Do not reuse a single key across incompatible purposes.** An encryption key should not by default double for signing, HMAC, or key wrapping. Purpose separation limits risks from a flaw or compromise spilling across multiple mechanisms.

### 2.3. Key Hierarchy and Envelope Encryption

A common architecture is **envelope encryption**:

1. The system generates a DEK for data or a designated scope.
2. The DEK encrypts data using an approved algorithm/mode.
3. KMS/HSM uses a KEK to **wrap the DEK**.
4. The application stores ciphertext and the wrapped DEK alongside necessary metadata.
5. On read, an authorized app asks KMS to unwrap the DEK, then decrypts within an appropriate scope.

~~~mermaid
flowchart TD
    A["Application / data service"] --> B["Generate or obtain DEK"]
    B --> C["Encrypt data"]
    C --> D[("Ciphertext + wrapped DEK<br/>+ key version metadata")]
    B --> E["KMS/HSM: wrap DEK"]
    E --> F["KEK protected by<br/>KMS/HSM boundary"]
    G["Authorized read path"] --> H["KMS policy decision"]
    H --> I["Unwrap DEK"]
    I --> J["Decrypt within<br/>approved application boundary"]
    D --> J
~~~

Envelope encryption decouples **bulk data encryption** from **root key governance**, supporting KEK rotation without necessarily re-encrypting all ciphertext in every design. However:

- Anyone authorized to ask KMS to unwrap a DEK may gain the ability to read data.
- If the app writes plaintext to logs or memory dumps, envelope encryption does not prevent exposure there.
- Wrapped DEKs must be stored with appropriate **algorithm, key ID/version, and context/AAD** metadata.
- KEK rotation may require **rewrapping DEKs**, yet does not automatically swap DEKs or re-encrypt data.
- Check backups, replicas, caches, exports, and copies holding old wrapped DEKs.

### 2.4. How Do DEKs and KEKs Differ?

| Attribute | DEK | KEK |
|---|---|---|
| Purpose | Encrypts/decrypts data | Wraps/unwraps DEKs or other keys |
| Where used | Data service or cryptographic boundary | KMS/HSM or key management service |
| Impact scope | Dataset/object/record per design | All dependent DEKs |
| Rotation | May require re-encryption or data migration | Can rewrap DEKs, yet requires checking metadata and copies |
| Risk | Exposure can leak corresponding data | Exposure can widen impact across numerous DEKs |

One KEK supporting too many dependent DEKs creates a large **blast radius**. Organizations should partition by application, environment, tenant, or sensitivity level where fitting, balancing operations against impact containment.

## 3. Threat Modeling for Key Management

### 3.1. Primary Risk Scenarios

| Risk Scenario | Consequence | Assurance Question |
|---|---|---|
| Private key/DEK leaked | Data decrypted or signatures forged | Is key material exportable? Who can read/unwrap? |
| Overbroad KMS permissions | Services or users decrypt unnecessary data | Is policy scoped by principal, action, resource, and context? |
| Hard-coded key in repo | Key persists in Git history, artifacts, and forks | Is there secret scanning, revocation, and cleanup evidence for all copies? |
| Shared key across environments | Dev/test compromise affects production | Are keys and policies separated by environment? |
| Unrotated keys | Old keys persist excessively beyond cryptoperiod | Are there triggers, schedules, tracking, and completion criteria? |
| Incomplete rotation | Portion of data still depends on legacy key | Is there dependency inventory and post-rotation reconciliation? |
| Accidental KEK deletion | Data becomes undecryptable/unrecoverable | Are approvals, backups, and restore tests enforced before deletion? |
| Key backup lost or exposed | Availability loss or widened compromise | Are backups protected, privilege-separated, and recovery-tested? |
| KMS/HSM admin alters policy | Self-grants rights or disrupts operations | SoD, change control, audit, and independent review? |
| Signing key compromised | Forged artifacts/tokens/certificates | Are revocation, trust updates, key replacement, and incident playbooks ready? |
| Logs miss key operations | Sensitive actions untraceable | Are audit coverage and telemetry health verified? |
| Vendor retains key management rights | Unclear accountability and auditability | Shared responsibility, contracts, and evidence scope? |

### 3.2. Assets and Trust Boundaries

When threat modeling, do not draw only KMS. Identify:

- **Key material:** root keys, DEKs, KEKs, private keys, backup copies, and wrapped keys.
- **Key metadata:** key IDs, aliases, versions, algorithms, purposes, states, dependencies, and owners.
- **Principals:** application identities, operators, administrators, service accounts, vendor support.
- **Cryptographic operations:** generate, encrypt, decrypt, wrap, unwrap, sign, verify, import, export, disable, schedule deletion.
- **Data stores:** DBs, object storage, backups, queues, caches, logs, artifacts, and local volumes.
- **Control planes:** KMS policies, HSM admins, cloud IAM, CI/CD, secrets managers, and approval workflows.
- **Recovery boundaries:** standby regions, separate accounts, offline backups, quorum custodians, and disaster recovery processes.

~~~mermaid
flowchart LR
    A["Application identity"] -->|"Encrypt / Decrypt request"| K["KMS API"]
    O["Key operator"] -->|"Admin / policy change"| K
    K --> H["HSM / protected key boundary"]
    K --> L[("Key operation audit")]
    A --> D[("Database / object storage")]
    D --> B[("Backup / DR account")]
    V["Vendor support"] -. "Support / delegated access" .-> K
    C["CI/CD and secrets workflow"] --> A
~~~

**Control planes and data planes** must be assessed separately. KMS might protect key material securely, yet an administrator can alter a policy allowing an application identity overly broad unwrap rights; or a pipeline might deploy an identity mistakenly granted unwrap privileges. Hardware protection does not replace permission and change controls.

### 3.3. Determining Blast Radius

For every key, answer:

1. Which **datasets, tenants, services, environments, or artifacts** does the key protect?
2. How many DEKs/key objects depend on it?
3. Which applications and principals can invoke cryptographic operations?
4. If leaked, can an attacker **decrypt historical stored data**, future data, or forge signatures?
5. If deleted or disabled, which services lose read/write or verification capability?
6. Which backups/replicas depend on that version?
7. Can it be **isolated, revoked, rotated, and recovered** within an acceptable timeframe?

A key ID lacking dependency mapping stalls incident response scoping. Key inventories must connect **key → data/applications → permissions → copies → owner → evidence**.

## 4. Cryptographic Key Lifecycle

Key management is a lifecycle, not a single "create key in KMS" action.

~~~mermaid
stateDiagram-v2
    [*] --> DESIGNED
    DESIGNED --> GENERATED
    GENERATED --> REGISTERED
    REGISTERED --> ACTIVE
    ACTIVE --> ROTATING
    ROTATING --> ACTIVE: New version verified
    ACTIVE --> DISABLED: Suspend / incident
    DISABLED --> ACTIVE: Approved reactivation
    DISABLED --> REVOKED
    ACTIVE --> RETIRED
    RETIRED --> ARCHIVED
    ARCHIVED --> DESTROYED
    REVOKED --> DESTROYED
    DESTROYED --> [*]
~~~

This diagram is a conceptual model. Real systems may include states like **pending import, pending deletion, compromised, recovery-only, decrypt-only, expired, quarantined**. States must hold clear operational meaning in the system and reflect accurately in the inventory.

### 4.1. Design Before Creation

Every key needs a defined **purpose and scope**:

- Used for encrypt, decrypt, sign, verify, wrap, unwrap, or key agreement?
- Who are the business owner, system owner, and control owner?
- Which algorithm/mode/length/parameters meet the approved baseline?
- Is the key exportable or strictly non-exportable inside HSM/KMS?
- Which data and copies depend on it?
- What are the cryptoperiod, rotation triggers, expiry, and revocation conditions?
- Are backup/recovery, dual control, or quorum required?
- Upon compromise or key loss, who decides and responds?

Do not create a "platform-wide shared key" without blast radius analysis and proper approval.

### 4.2. Generation — Creating Keys Securely

Keys must be generated using a **cryptographically secure random number generator (CSPRNG)** or trusted key generation mechanism inside an appropriate cryptographic module.

Verify:

- Entropy sources and CSPRNG are supported/validated per organizational requirements.
- Key size, algorithm, mode, and parameters meet the current baseline.
- Never substitute **standard random, timestamps, UUIDs, or predictable values** for key generation.
- Never invent custom algorithms or "extra hash mixing" without an evaluated design.
- Key material never appears in console output, logs, crash dumps, source code, or tickets.
- Generation metadata records **key ID, algorithm, purpose, owner, timestamp, version, and status**, without recording secret bytes.

If importing keys generated outside KMS, govern **origin, key ceremonies, secure transfer/wrapping, participants, and test evidence**. A successful import does not by itself prove prior generation and transit were safe.

### 4.3. Registration and Inventory

After creation/import, register:

- Key ID/alias, version, purpose, and algorithm.
- Key type, owner, application/system, environment, and tenant scope.
- KMS/HSM/account/region, custody location, and exportability state.
- DEK/KEK relationships, data dependencies, and wrapped-key metadata.
- Principals allowed to execute each operation.
- Creation, activation, cryptoperiod, rotation due, expiry, and destruction schedule dates.
- Backup/recovery references, exceptions, incidents, and evidence IDs.

**A key inventory must never store raw key material.** It is a catalog of metadata and dependency relationships; access to view the inventory must also be governed because it reveals architecture and asset scope.

### 4.4. Storage — Protecting at Rest

Keys must be stored within an approved boundary, such as **KMS/HSM or an approved secrets/key vault**. Avoid:

- Hard-coding in source, Docker images, build artifacts, or unprotected IaC state.
- Placing private keys/DEKs in shared drives, personal disks, or tickets.
- Storing keys in the same privilege domain as data without proper separation controls.
- Reusing identical keys across dev/test/prod without a documented risk decision.
- Copying raw keys via email/chat or turning logs into key stores.

If key material must live outside HSM/KMS due to architecture, enforce **encryption-at-rest, access control, process isolation, memory protection, backup protection, and audits** per threat model; exceptions require owners and boundaries.

### 4.5. Distribution and Import/Export

When distributing keys or wrapped keys:

1. Verify **sender, recipient, purpose, and permissions**.
2. Use approved key wrapping mechanisms or protocols; protect integrity and prevent substitution.
3. Never transmit raw keys over ordinary channels or push them to clients absent a fitting architecture.
4. Verify key ID/version and context at the receiver.
5. Log events, human/machine identities, timestamps, and outcomes.
6. If export is permitted, record **justification, duration, approver, destination, and temporary-copy erasure**.

For private keys requiring non-exportability, testing must prove **export paths are blocked** by policy, rather than relying solely on a config checkbox.

### 4.6. Usage — Controlling Key Operations

An encrypt/decrypt/sign request must be evaluated on:

- Which principal requests it, and are they reliably authenticated?
- Does the operation match the **key purpose, resource, environment, and context**?
- Are there limits by tenant/object/field or data scope?
- Is approval or step-up needed for sensitive operations?
- Are audit events and correlation IDs generated?
- Are results handled inside a trusted zone; does plaintext escape into logs, memory dumps, or exports?
- Are rate limiting, anomaly detection, and proper failure handling active?

**Permission to use a key differs from reading raw key material.** An application can call KMS decrypt without ever seeing the KEK. However, if the app can feed arbitrary ciphertext and receive plaintext, it effectively becomes a **decryption oracle**. Restrict operations by context and business authorization.

### 4.7. Rotation — Transitioning Keys

Rotation is moving operations to a **new key version** per policy or trigger. Do not treat all key rotation types identically.

Questions to answer:

- Can rotating a **KEK** rewrap DEKs or does it require another process?
- Does rotating a **DEK** require re-encrypting legacy data or merely using the new key for new data?
- Do new signing keys require updating trust stores, verifiers, and token validation?
- Are new TLS private keys/certificates deployed across every endpoint?
- Which versions do backups/replicas/exports and legacy consumers still require?
- Is there an approved **decrypt old / encrypt new** phase? When does the old key stop being used?
- How do you prove **no workload still relies on the old key** before retiring/destroying it?

Rotation must include a **migration plan, rollback, monitoring, and reconciliation**. Pointing an alias to a new version does not automatically migrate data or clients to the new key.

### 4.8. Disabling, Revocation, and Compromise

**Disabling** temporarily halts usage; **revoking** invalidates trust/authorization in context, such as certificates or signing keys; **destroying** removes key material per procedure. These actions carry distinct meanings.

When key compromise is suspected:

1. Identify key ID/version, purpose, timeframe, and indicators.
2. Assess potentially impacted **data/tenants/services/signatures**.
3. Per approved playbooks, restrict operations, revoke/disable, or replace the key, weighing availability.
4. Issue and deploy a new key version and update dependent systems.
5. Assess whether encrypted data needs re-encryption, certs/tokens need revocation, and past signatures need review.
6. Inspect audit logs, backups, replicas, exports, and places potentially holding raw/wrapped keys.
7. Preserve investigation evidence, notify stakeholders, and log findings.
8. Retest, assess residual risk, and update inventory/policies.

Do not immediately delete a suspected compromised key if doing so **destroys forensic evidence or breaks data recovery** without an incident owner decision. Nor should you continue using it normally; execute planned containment.

### 4.9. Archival, Backup, Recovery, and Destruction

A key may stop encrypting new data while still needed to **decrypt archived data** for an authorized retention period. That state must be restricted to **decrypt-only/archive** per policy rather than leaving broad usage rights intact.

Before destruction:

- Verify no dataset, backup, replica, archive, or artifact still requires the key.
- Verify migration/rewrap/re-encryption completed and passed checks.
- Assess retention obligations, legal holds, and recovery needs.
- Obtain proper approvals, separation of duties, and **destruction evidence**.
- Check all key backups/escrows or replicas holding key material.
- Post-destruction, test that no valid operations succeed with the key and that retained data remains intact.

**Losing a key** can mean permanent data loss. Backup/recovery must therefore be protected at or above the primary key's level, with privilege separation and realistic recovery tests; never accept "backup job succeeded" as proof of recoverability.

## 5. Cryptoperiod, Rotation Policies, and Crypto Agility

### 5.1. What Is a Cryptoperiod?

A **cryptoperiod** is the time span a key is permitted for a specific cryptographic purpose under policy. It may divide into a window allowed for **signing/encrypting** and a window allowed for **verifying/decrypting old data**.

No single timeframe fits all keys. Decisions depend on:

- Algorithm, key size, use case, and internal/applicable standards.
- Data/operation volumes and exposure likelihood.
- Sensitivity, dependency scope, and compromise consequences.
- Protection mechanisms, audits, non-exportability, and access scope.
- Ability to transition data, devices, certificates, and consumers.
- Legal, contractual, standard, and operational requirements.

Do not hardcode one universal rotation number across all keys. The **security/crypto owner** must approve cryptoperiods per baseline and risk assessment, backed by tracking evidence.

### 5.2. Rotation Triggers

Rotation may be triggered by:

- Reaching the approved cryptoperiod deadline.
- Suspected or confirmed **key compromise**.
- Staff/vendors with management rights departing roles or changing permissions.
- Changes to algorithms, key sizes, protocols, or baselines.
- Architecture, tenant, environment, or data sensitivity shifts.
- Operational incidents, HSM/KMS errors, or loss of key inventory integrity.
- Requests from auditors, customers, contracts, or applicable regulations.

### 5.3. Rotation Is Not Re-encryption

| Activity | Meaning | Outcome to Verify |
|---|---|---|
| **KEK rotation** | Replaces key wrapping DEKs | DEKs rewrapped or handled by design; old KEK has zero dependencies |
| **DEK rotation** | Replaces data encryption key | In-scope data re-encrypted or properly version-managed |
| **Signing key rotation** | Transitions to new signing key | Verifiers/trust chains receive new key; old tokens/artifacts handled per policy |
| **TLS key/certificate renewal** | Replaces endpoint private key/certificate | All endpoints/consumers use new cert; old cert handled/revoked properly |
| **Credential rotation** | Replaces service password/token/secret | Workloads use new credential; old credential revoked; no old copies left |

**Example:** KMS automatically creates a new KEK version while DEKs remain wrapped under the old version. If policy allows decrypting with the old key, data remains readable; yet one cannot claim **all DEKs were rewrapped** or that the old key can be destroyed.

### 5.4. Crypto Agility

**Crypto agility** is the capability to swap algorithms, parameters, keys, and protocols in a controlled manner when baselines or risks shift, rather than arbitrarily changing algorithms in a single deploy.

Designs supporting agility:

- Store **algorithm/version/key ID** metadata alongside ciphertext or artifacts.
- Never hard-code assumptions of a single key alias or algorithm across the app.
- Inventory systems and data relying on specific algorithms.
- Test **reading old data, writing new data, and migrating** during transitions.
- Plan for legacy clients, backups, certificate trusts, and vendors.
- Set retirement dates for old algorithms/key versions and gather evidence proving zero remaining usage.

When an algorithm weakens, organizations must evaluate **long-lived stored data and harvest-now-decrypt-later risks** if applicable; rotating keys today does not retroactively protect previously exfiltrated ciphertext if the algorithm or old key was compromised.

## 6. KMS and HSM: Responsibilities and Limitations

### 6.1. Key Management Service (KMS)

KMS typically provides APIs/management for metadata, policies, versions, cryptographic operations, and audit integration. Depending on the service, key material may reside inside dedicated hardware or provider architectures.

Points to verify:

- **Key origin:** generated inside KMS, imported, or external key store?
- **Key custody/exportability:** who controls material and can it be exported?
- **Policy:** which principals, actions, resources, contexts, and conditions are allowed?
- **Version/rotation:** automatic or manual; which versions do consumers use?
- **Audit:** which events are logged, retention, and storage location?
- **Availability/region:** dependencies, failover, and operational limits during service outages?
- **Recovery/deletion:** backups, key disable/deletion schedules, and recoverability?
- **Provider responsibility:** what the provider operates vs. what the customer configures?

### 6.2. Hardware Security Module (HSM)

An **HSM** is dedicated hardware protecting key material and executing certain cryptographic operations within a designed boundary. It can support non-exportable keys, access controls, audits, and specialized administration workflows.

An HSM does not automatically solve:

- Who can call APIs requesting signatures/decryptions.
- Whether apps apply operations to unauthorized data.
- How policies, backups, quorums, operator separation, and recovery are operated.
- Whether logs are shipped and protected independently.
- Whether integrated systems store plaintext/secrets elsewhere.

### 6.3. Comparing KMS and HSM

| Criterion | Managed KMS Service | HSM |
|---|---|---|
| Purpose | Key management and cryptographic operations via service | Protecting key material and crypto processing in hardware |
| Integration | APIs, IAM, cloud services | PKCS#11/JCE/providers or supported interfaces |
| Governance | Often features service-supported policies, lifecycles, and audits | May require key ceremonies, partitions, operators/quorums |
| Responsibility | Shared responsibility with provider | Depends on deployment, operations, physical, and governance setup |
| Risks | Overbroad policies, misconfiguration, provider dependency | Device administration, backups, quorum, availability, integration |
| Assurance | Inspect configs, identities, operation logs, provider evidence | Inspect firmware/configs, ceremonies, roles, logs, recovery |

There is no blanket rule that "HSM is always safer than KMS" across all architectures. Choose based on **objectives, threat models, certification needs, custody, availability, operations, and verifiability**.

## 7. Access Control and Separation of Duties for Keys

### 7.1. Separating Privileges

Do not bundle all operations into a single `KeyAdmin` role. Consider separating:

- **Key creator/provisioner:** generates or imports keys per workflow.
- **Key administrator:** manages metadata, policies, and lifecycle.
- **Key user/consumer:** invokes encrypt/decrypt/sign within allowed scope.
- **Security approver:** approves permission changes, rotations, or exceptions per authority.
- **Auditor/assurance reviewer:** reads evidence and runs independent checks.
- **Backup/recovery custodian:** participates in recovery under privilege-separation/quorum mechanisms.
- **Incident responder:** holds emergency permissions per playbook, subject to strict auditing.

One person may hold multiple duties in smaller teams, yet evaluate **toxic combinations**: creating keys, self-granting decrypt, modifying policies, deleting logs, and self-certifying control compliance.

### 7.2. Least Privilege by Cryptographic Operation

Permissions should be constrained along:

| Dimension | Example |
|---|---|
| **Principal** | Specific application identity, not all accounts |
| **Operation** | Encrypt allowed, while decrypt is restricted to one service |
| **Key/resource** | Only key IDs/versions belonging to the app or tenant |
| **Context** | Environment, encryption context/AAD, or valid request attributes |
| **Data scope** | Dataset, object, or purpose by design |
| **Time** | JIT access, permission expiry, and re-approval |
| **Network/workload** | Trusted workload identity, endpoint, and execution context |

Encryption context/AAD can bind ciphertext to metadata such as tenant/object IDs in a sound design; however, it **does not replace authorization**. An attacker can exploit an app authorized to unwrap if it omits user-level object permission checks.

### 7.3. Dual Control and M-of-N

For root keys or high-impact operations, organizations may require **two independent people or an M-of-N quorum** for certain administrative/recovery steps.

Verify:

- Custodians hold separate identities, permissions, and documented responsibilities.
- Secret sharing/custody procedures prevent one person from unilaterally recovering the full key.
- Quorum thresholds, approvals, and audits are tested.
- Backup/custodian changes trigger rotation and revocation processes.
- Emergency processes carry time limits and post-action reviews.

Do not confuse **two accounts** with two independent people; one individual might control multiple accounts. SoD must rest on verified identities and responsibility domains per policy.

### 7.4. Controlling KMS Policy Changes

Altering a policy can effectively grant decryption rights. A change workflow should:

1. Require a change request naming key ID, purpose, principals, and operations to add/remove.
2. Analyze blast radius and current/inherited permissions.
3. Undergo review by an appropriately independent, authorized party.
4. Test policies in a safe environment or via an approved method.
5. Deploy with version/change ID and verify effective policy.
6. Run positive/negative cryptographic operation tests.
7. Monitor audit events and roll back if policies cause failures.

## 8. Key Inventory and Structured Policies

### 8.1. What Should a Key Inventory Contain?

| Category | Required Metadata | Assurance Value |
|---|---|---|
| **Identity** | Key ID, alias, version, status | Identifies key and prevents version mix-ups |
| **Purpose** | Encrypt/decrypt/sign/wrap/TLS | Prevents cross-purpose misuse |
| **Cryptography** | Algorithm, mode, size/parameters, module | Baseline verification |
| **Ownership** | Business/system/control owners | Clear accountability |
| **Location** | KMS/HSM, account, region, partition | Defines protection boundaries |
| **Dependencies** | DEKs, datasets, applications, certificates, backups | Blast radius and migration planning |
| **Access** | Principals, operations, context, approvals | Least privilege and SoD |
| **Lifecycle** | Created, active, rotation due, expiry, retire/destroy | Tracks lifecycle state |
| **Recovery** | Backup/escrow reference, quorum, restore tests | Availability |
| **Assurance** | Policy version, test/evidence IDs, findings | Traceability and auditability |

Never store **raw keys, seeds, private keys, recovery shares, or secrets** in the inventory. Use access-controlled references and non-sensitive metadata.

### 8.2. YAML Example

This is an **educational sample**, not a standard schema for a specific KMS:

~~~yaml
keyRecord:
  id: KEY-PAYMENTS-KEK-PROD
  alias: payments-prod-data-kek
  version: "7"
  status: active
  purpose: wrap-dek

  ownership:
    businessOwner: Payments Data Owner
    systemOwner: Payments Platform Owner
    controlOwner: Cryptographic Controls Lead
    riskOwner: Payments Risk Owner

  cryptography:
    algorithmReference: APPROVED-KEY-WRAPPING-BASELINE
    keyMaterialExportable: false
    protectionBoundary: managed-kms-hsm

  location:
    providerAccount: payments-production
    regionReference: APPROVED-KEY-REGION
    keyStoreReference: payments-prod-kms

  dependencies:
    wrappedKeyInventory: DEK-INVENTORY-PAYMENTS
    datasets:
      - PAYMENT-INSTRUCTIONS
      - REFUND-RECORDS
    applications:
      - payment-api
      - refund-worker
    backups:
      - payment-db-backup

  access:
    allowedPrincipals:
      - payment-api-workload
      - refund-worker-workload
    allowedOperations:
      - wrap
      - unwrap
    policyReference: POLICY-PAYMENTS-KEK
    adminChangeApproval: CRYPTO-CHANGE-APPROVAL

  lifecycle:
    createdAt: "2026-01-15"
    activatedAt: "2026-01-15"
    cryptoperiodReference: CRYPTOPERIOD-PAYMENTS-KEK
    nextReviewReference: KEY-REVIEW-CALENDAR
    rotationPlan: ROTATE-KEK-REWRAP-DEKS
    retirementCriteria: NO-DEPENDENT-WRAPPED-KEYS

  recovery:
    backupReference: KEY-RECOVERY-PROCEDURE
    quorumReference: KEY-CUSTODIAN-POLICY
    lastRestoreTestReference: TEST-KEY-RECOVERY-04

  assurance:
    requirementIds:
      - KEY-01
      - KEY-ACCESS-02
      - KEY-ROTATION-03
      - KEY-RECOVERY-04
    controlIds:
      - CTRL-KMS-LEAST-PRIVILEGE
      - CTRL-KEY-ROTATION
      - CTRL-KEY-RECOVERY
    evidenceIds:
      - EV-KMS-POLICY-REVIEW
      - EV-KEY-OPERATION-AUDIT
    openFindings:
      - FIND-LEGACY-DEK-DEPENDENCY
~~~

Reference fields like `TEST-KEY-RECOVERY-04` do not prove a test actually ran. To serve as assurance evidence, records must show **results, date, environment, key version, executor, expected/actual, and limitations**.

### 8.3. Key States Must Hold Operational Meaning

| State | Interpretation | What to Verify |
|---|---|---|
| **PLANNED** | Designed but not yet created | Owner, purpose, approval, and baseline |
| **ACTIVE** | Authorized for use per policy | Effective access, operations, and audit |
| **ROTATING** | Transitioning to a new version | Dependency coverage, rollback, and progress |
| **DISABLED** | Temporarily suspended from use | Reason, impact, and re-enablement rights |
| **REVOKED** | No longer trusted/authorized for purpose | Have verifiers/consumers and dependent systems updated? |
| **DECRYPT_ONLY / ARCHIVED** | Needed solely to read old in-scope data | Restricted principals/operations and end date |
| **COMPROMISED** | Evidence or suspicion of key exposure | Incident owner, containment, and replacement |
| **PENDING_DESTRUCTION** | Awaiting destruction per workflow | Dependency scan, approvals, retention, and recovery |
| **DESTROYED** | Material destroyed with evidence | Destruction record and copy verification |

Never treat `DISABLED` as equivalent to `DESTROYED`. A disabled key may still exist and be re-enabled; destruction requires **evidence and impact assessment**.

## 9. Testing Key Management

### 9.1. Three Assurance Layers

| Layer | Question | Evidence |
|---|---|---|
| **Design effectiveness** | Do lifecycle, permissions, cryptoperiods, backups, rotation, and incident processes address risk scenarios? | Policies, threat models, key hierarchy, RACI, recovery design |
| **Implementation** | Are KMS/HSM, IAM, apps, and backups configured per design? | Key inventory, policy snapshots, IaC/configs, deployment/change records |
| **Operating effectiveness** | Were keys used/rotated/revoked/recovered properly during the period? | Operation logs, rotation runs, access reviews, recovery drills, findings/retests |

### 9.2. Test Matrix

| Test | Expected Behavior | Evidence |
|---|---|---|
| Unauthorized principal calls decrypt | Denied | Negative KMS/API test, audit event |
| Encrypt-only app tries to decrypt | Denied if policy separates rights | Effective policy and operation test |
| Dev workload tries prod key | Blocked | Cross-environment negative test |
| Unauthorized raw key export | Export impossible | HSM/KMS config and authorized-method test |
| Unapproved KMS policy change | Blocked or detected/escalated | Change workflow, audit log, alert test |
| KEK rotation | Dependent DEKs rewrapped or clearly dispositioned | Dependency inventory, rewrap report, decrypt tests |
| DEK rotation | In-scope data migrated/read accurately by version | Data migration results, version coverage, integrity tests |
| Old key disabled | No workloads still depend on it outside exceptions | Usage logs, dependency scan, negative test |
| Key recovery | Recoverable via quorum without exposing material | Recovery drill, participants, evidence |
| Key destruction | Zero valid dependencies; destruction approved | Approvals, dependency scan, provider destruction record |
| Signing key rotation | Consumers verify new version and handle old key | Signature verification tests, trust metadata |
| Audit pipeline drops logs | Coverage marked degraded and owner alerted | Synthetic failure, monitoring/alert evidence |

Never run destructive tests against production keys without approved procedures and recovery plans. Use **test keys, sandboxes, non-production data, and controlled simulations**; conclusions must note deviations from production.

### 9.3. Illustrative Gherkin

~~~gherkin
Feature: Key management assurance

  Scenario: An unauthorized workload cannot decrypt payment data
    Given key K1 is restricted to the approved payment workloads
    And workload W1 is outside the approved principal scope
    When W1 requests a decrypt operation using K1
    Then the operation must be denied
    And the denial must be recorded in the key audit trail

  Scenario: A KEK rotation preserves approved data access
    Given DEKs are wrapped by KEK version 6
    And KEK version 7 is approved and active
    When the controlled rewrap process completes
    Then each in-scope DEK must have a verified wrapping disposition
    And authorized workloads must decrypt approved test data
    And no untracked dependency on version 6 may be reported as complete

  Scenario: A disabled key is not used by a legacy workload
    Given key K2 has been disabled after a controlled migration
    When a legacy workload attempts a cryptographic operation with K2
    Then the operation must be denied
    And the dependency must be investigated or documented as an approved exception

  Scenario: Key recovery requires the approved custodians
    Given the recovery policy requires an authorized quorum
    When fewer than the required independent custodians participate
    Then the recovery operation must not complete
    And the failed attempt must be auditable

  Scenario: A key cannot be destroyed while required data depends on it
    Given dataset D1 still requires key K3 for approved recovery
    When a destruction request for K3 is submitted
    Then the request must be blocked or escalated for an authorized decision
    And the dependency and decision must be recorded

  Scenario: Key operation telemetry failure is visible
    Given key operations must be sent to the security audit platform
    When the audit pipeline stops receiving expected events
    Then monitoring must report degraded assurance coverage
    And the designated control owner must be notified
~~~

### 9.4. Tests Must Verify Business Side Effects

A KMS API returning `AccessDenied` is useful, yet assurance must confirm:

- No **plaintext, wrapped DEKs, or business state** leaked externally.
- No silent retries or policy-violating fallbacks to another key occurred.
- No alternative workload/credential executed the same operation.
- Logs capture **principal, key ID/version, operation, context, time, outcome** without secrets.
- Alerts/tickets route to the right owner upon anomalies.

For rotation, verifying decryption on one sample post-rewrap is insufficient if the **DEK population** spans millions of records. Reconcile against inventory and tabulate **total, succeeded, failed, pending, and exceptions**.

## 10. Audit Evidence and Bounded Conclusions

### 10.1. Traceability Chain

~~~mermaid
flowchart TD
    O["Data protection objective"] --> R["Risk: key disclosure,<br/>loss or misuse"]
    R --> Q["Key requirement /<br/>cryptoperiod / scope"]
    Q --> P["Key policy, hierarchy,<br/>owner and access controls"]
    P --> X["KMS/HSM operations,<br/>rotation, backup, recovery"]
    X --> T["Negative tests, rotation test,<br/>restore and audit review"]
    T --> E["Config, key inventory,<br/>operation logs, test results"]
    E --> D{"Evidence covers<br/>the actual dependencies?"}
    D -- "No" --> F["Finding, risk decision,<br/>remediation and retest"]
    F --> P
    D -- "Yes" --> A["Assurance claim<br/>with scope and limits"]
    A --> M["Monitoring, crypto agility<br/>and lifecycle review"]
    M --> R
~~~

### 10.2. Evidence Package for a Key

A verification dossier should include:

1. **Key ID/version, purpose, algorithm reference, owner, and status**.
2. System/environment/account/region and **dependency inventory**: datasets, DEKs, apps, backups, certificates/artifacts.
3. KMS/HSM effective policy, allowed operations, principals, contexts, and change history.
4. Key generation/import metadata, key ceremony/approval references where applicable.
5. Cryptoperiod, rotation plan, triggers, and migration status.
6. Audit events for generate/use/unwrap/sign/disable/rotation/export/admin changes.
7. Backup/recovery procedures, custodians, restore drills, and results.
8. Negative/positive tests, expected/actual, version, and environment.
9. Exceptions, compromise incidents, findings, action owners, and retests.
10. Destruction/retirement records and dependency reconciliation upon closure.

**Never place key bytes, private keys, DEKs, KEKs, seeds, or recovery shares inside evidence packages.** Store metadata and controlled pointers to protected evidence stores.

### 10.3. Claim–Argument–Evidence–Limitations

Example:

> **Claim:** KEK `KEY-PAYMENTS-KEK-PROD` is used to wrap DEKs for payment datasets within the inspected production scope; unwrap permissions are restricted to the workloads listed in the current policy.
>
> **Argument:** The key resides inside the KMS boundary; policies bind principals/operations; the inventory maps DEKs and datasets; audit events log operations; negative tests confirm out-of-scope principals are denied.
>
> **Evidence:** Key inventory version, effective policy snapshot, IAM principal list, KMS operation logs, negative tests, deployment IDs, and access reviews.
>
> **Limitations:** A set of legacy exports and backups in a vendor account lack complete dependency/recovery evidence; conclusions do not extend to those copies until verified.

Conclusions must state **key versions, data, environments, assessment period, and dependency coverage**. "Uses KMS" or "key is non-exportable" are only parts of design/implementation, not proof that decryption permissions are constrained or backups can restore.

## 11. Verifiable Rotation and Migration

### 11.1. Safe Rotation Process

1. **Initiate change:** Key ID, reason, rotation type, scope, owner, cryptoperiod, and risk.
2. **Build dependency inventory:** Datasets/DEKs, applications, backups, replicas, vendors, certificates, and consumers.
3. **Create new version:** Per baseline; verify key metadata, state, and policies.
4. **Update consumers:** Update key references/configs per change plan; never swap aliases casually.
5. **Migrate/rewrap/re-encrypt:** Execute per exact key type, idempotently, tracking per-dependency state.
6. **Verify:** Test encrypt/decrypt/sign/verify by version; check integrity and access scope.
7. **Reconcile:** Cross-check the population and all dependency states; monitor errors and exceptions.
8. **Retire old version:** Transition to decrypt-only/disabled/revoked per policy once conditions are met.
9. **Destroy when authorized:** Confirm no required dependencies remain, approvals are signed, and recovery/retention needs are satisfied.
10. **Close evidence:** Change records, tests, logs, findings, assessors, and residual risk.

### 11.2. Failure Modes to Design For Upfront

| Failure | Consequence | Required Control |
|---|---|---|
| New version created yet apps don't use it | New data still encrypted with old key | Runtime key usage monitoring and rollout evidence |
| Legacy worker left un-updated | Incomplete rotation | Dependency inventory, version usage scans |
| Rewrap fails mid-run | Some DEKs remain on old KEK | Idempotent workflows, checkpoints, reconciliation |
| Alias changed yet ciphertext metadata unchanged | Consumers don't know key version | Explicit key ID/version metadata |
| Old key disabled too early | Backups or dependent data unreadable | Pre-retirement dependency tests |
| Rollback reuses compromised key | Risk re-introduced | Incident-aware rollback policy, no blind rollbacks |
| Audit pipeline loses events | Unknown what migration processed | Local job evidence + telemetry health |
| Restore from old snapshot | Old wrapped DEKs return | Restore compatibility and lifecycle reconciliation |

### 11.3. Reconciliation Pseudocode

~~~text
rotation = createRotationRun(oldKeyVersion, newKeyVersion, approvedScope)
dependencies = loadVerifiedKeyDependencies(rotation.scope)

for dependency in dependencies:
    result = migrateAccordingToKeyType(dependency, rotation)
    recordExpectedAndActual(dependency, result)

    if result.failed or result.unverified:
        markDependencyOutstanding(dependency)
        notifyControlOwner(rotation, dependency)

coverage = reconcileAllDependencies(dependencies, rotation.results)

if coverage.hasUnknown or coverage.hasOutstanding:
    keepOldKeyInApprovedSafeState()
    doNotMarkRotationComplete()
    escalateGapsAndRisk()
else:
    runCryptographicAndBusinessIntegrityTests()
    obtainIndependentCompletionReview()
    retireOldKeyAccordingToApprovedPolicy()
~~~

This is illustrative logic. Never destroy an old key based solely on successful job counts; determine a **reliable dependency denominator and out-of-band copies**.

## 12. Key Backup and Disaster Recovery

### 12.1. Why Is Key Backup a Distinct Problem?

Database loss can be recovered from backups if keys survive. Yet losing the **sole KEK** protecting all DEKs can render data backups useless. Conversely, unprotected backup key material can become a **wider compromise vector than the primary key**.

### 12.2. Principles to Evaluate

- Backup/recovery has an approved policy with clear **scope, owner, custodians, and retention**.
- Key backups are suitably protected; access permissions are **separated from data operators**.
- M-of-N/quorum or dual control applies where threat models require it.
- Cross-region/account/physical boundary copies exist per recovery objectives.
- Recovery prevents any single individual from extracting full key material outside procedures.
- Restore tests use **test data, actual key versions, and real procedures**; verify decryption and integrity.
- Key hierarchy or provider changes update backup/recovery dependencies.
- If recovery shares or escrow exist, manage their lifecycles, custodian changes, and destruction per policy.

### 12.3. Recovery Drill

A drill should verify:

1. Triggering scenario and authorized approvers.
2. Qualified, independent custodians participating.
3. Keys/versions restored accurately within scope without leaking raw material.
4. Applications can unwrap DEKs and decrypt test data.
5. Restored data passes **integrity and completeness** criteria.
6. RPO/RTO targets are met where applicable.
7. Audit logs, evidence, cleanup, and post-drill permission revocation.

Do not merely record "key recovered successfully." Prove **legitimate workloads actually used the key** and that temporary permissions were revoked post-drill.

## 13. Key Compromise and Incident Response

### 13.1. Indicators to Investigate

- Anomalous decrypt/sign requests by principal, key, or timeframe.
- Policy, exportability, key state, or rotation changes lacking change IDs.
- Spikes in authentication/authorization errors against KMS/HSM.
- Key material appearing in repositories, images, logs, tickets, or workstations.
- Exposed private keys/certificates, anomalies in signatures or TLS deployments.
- Out-of-process backup/escrow access or unexpected custodian changes.
- Missing, interrupted, or unreconcilable key operation logs vs. workloads.

A single alert does not prove compromise. Verify **actor, operation, resource, context, timestamp, effect, and telemetry source**.

### 13.2. Response Workflow

| Phase | Action | Evidence |
|---|---|---|
| **Triage** | Identify key ID/version, key type, indicators, and confidence | Alerts, KMS/HSM logs, incident ID |
| **Scope** | Identify dependent data, apps, tenants, certs, backups, and consumers | Dependency inventory, key usage history |
| **Containment** | Restrict/revoke/disable or isolate principals per playbook | Decisions/approvals, state changes, timestamps |
| **Replacement** | Generate new keys, update consumers and trust | New key metadata, deployments/configs, tests |
| **Data remediation** | Re-encrypt/rewrap, assess plaintext exposure, rotate linked credentials | Migration/reconciliation and integrity outcomes |
| **Recovery** | Ensure essential data and services remain operational | Recovery tests, RPO/RTO if applicable |
| **Investigation** | Preserve logs, determine root cause, copies, and actions taken | Evidence chain, findings |
| **Closure** | Retest, update inventory/policies, residual risk, notify per obligations | Incident report, owner sign-off, follow-ups |

Not every key compromise shares the same handling. A **signing key** may require trust updates and assessing issued signatures; a **DEK** may require ciphertext review and re-encryption; a **KEK** may require bulk DEK rewrapping. Playbooks must mirror exact key purposes.

## 14. Cloud and Third-Party Shared Responsibility

### 14.1. Responsibility Map

| Component | What Provider May Manage | What Customer/Organization Must Still Verify |
|---|---|---|
| KMS service availability | Service infrastructure per SLA | Dependencies, failover, error handling, and business recovery |
| HSM boundary | Hardware/firmware within provider scope | Key policies, principals, operations, import/export, admin separation |
| Default encryption | Platform encryption mechanism | Key choice, access, customer-managed keys, and exports |
| Key rotation feature | Service-level version creation/rotation | Consumer migration, dependency coverage, old key retirement |
| Audit events | Emitting service events | Ingestion, retention, alert routing, and independent evidence |
| Backup/key recovery | Certain backup/replication features | Recovery design, permissions, quorums, restore tests, obligations |
| Managed database | Service-layer KMS integration | DB users, app plaintext, exports, snapshots, and logs |

### 14.2. Questions for Vendors

- Who holds **administrative access** to key management?
- Under what circumstances can the provider access or recover key material?
- Inside which **KMS/HSM boundary** are keys protected, and what is the scope of evidence/certifications?
- How do rotation/disabling/deletion work; does the customer hold active control?
- Can keys be exported, imported, or migrated to another provider?
- Which logs are provided; does the customer receive full principal/operation/outcome fields?
- Upon service termination, how are data and keys returned/deleted?
- If the provider suffers an outage, key inaccessibility, or discontinuation, what is the recovery plan?

Provider certifications only support conclusions within the **assessed service, version, period, and scope**. They do not prove customer tenant policies, app authorizations, or key dependencies are accurate.

## 15. Measuring Key Management Effectiveness

### 15.1. Metrics to Track

| Metric | Meaning | Interpretation Caveat |
|---|---|---|
| **Key inventory coverage** | % of in-scope key resources recorded | Unscanned KMS/accounts cannot count as empty |
| **Owner coverage** | Keys with valid owners/control owners | Named owner does not prove active accountability |
| **Policy review coverage** | Key policies reviewed on schedule | Reviews skipping effective permissions may be superficial |
| **Rotation compliance** | Due keys processed per policy | Alias changes do not prove dependency migration |
| **Outstanding dependencies** | Datasets/workloads still using old keys | Must know denominator and discovery sources |
| **Unauthorized operation attempts** | Signals of bad permissions or anomalies | Zero alerts may reflect missing logs |
| **Recovery test success** | Ability to recover keys and data | One test does not represent every version/region |
| **Key compromise response time** | Time from containment/replacement per playbook | Separate detection, decision, and completion |
| **Keys past cryptoperiod** | Overdue or unassessed keys | Exceptions must not be lumped into compliant |
| **Destruction evidence coverage** | Key destructions with approvals and dependency checks | Disable does not equal destroy |
| **Audit pipeline health** | Key events ingested completely | Failing jobs must flag degraded |

### 15.2. Example Rotation Coverage Calculation

Suppose an old KEK has **500 dependent DEKs** in a verified inventory. A rotation run rewraps 470 DEKs successfully, 20 fail, and 10 remain unverified:

~~~text
Verified rewrap coverage = 470 / 500 = 94%
Outstanding dependencies = 20 + 10 = 30
~~~

You cannot report rotation 100% complete merely because KMS generated a new version. The 30 outstanding dependencies need **owners, states, risks, actions, and retest criteria**. If the inventory omitted a backup account, the 500 denominator itself remains uncertain.

### 15.3. Do Not Optimize Key Count Alone

Fewer keys simplify operations yet create a **large blast radius**; more keys improve isolation yet raise inventory, rotation, backup, and audit overhead. Choose granularity based on:

- Tenant isolation and data partitioning.
- Sensitivity, scale, and purpose.
- Ability to constrain principals and operations.
- Ability to rotate/rewrap/recover within required timeframes.
- Cost, quotas, latency, and operational resilience.
- Ability to prove coverage, not just key object counts.

## 16. Synthesis Scenario: KMS Has a New Key Version Yet Data Still Relies on the Old Key

A payment platform stores transaction data in databases and object storage. The cloud team enables **automatic KEK rotation**, and dashboards show the key advancing from version 4 to version 5. Assurance reports state "rotation complete."

Deeper inspection reveals:

1. New apps use KEK version 5, yet a **legacy batch worker** retains the old alias/version.
2. Some DEKs remain wrapped by version 4; no **dependency reconciliation** exists to report exact counts.
3. DR backups in another account hold old wrapped DEKs, yet no restore test ran post-rotation.
4. One service identity holds **Decrypt** rights on KEKs across both staging and production.
5. An operator can edit policies and delete logs in the same account without independent review.
6. A CSV export sits in plaintext inside a secondary bucket, untouched by KEK rotation.

### 16.1. Why Was the Initial Conclusion Wrong?

| Assumption | Reality |
|---|---|
| Version 5 active means all DEKs migrated | New version may apply only to new operations |
| KMS rotation succeeded means old data rewrapped | Must verify rotation mechanics and per-dependency state |
| Encrypted backups are restorable | Key versions, permissions, and restores weren't tested |
| Shared service account is convenient | Can create overly broad cross-environment decrypt rights |
| KMS protects keys so logs are safe | Operators could delete evidence lacking separation |
| All data is encrypted by the KEK | Plaintext CSV sits outside the key hierarchy |

### 16.2. Remediation Plan

**Inventory:** List DEKs, wrapped key versions, datasets, batch workers, backups, exports, tenants, and principals. Reconcile independently against KMS and storage sources.

**Access control:** Split service identities by environment and purpose; narrow decrypt/unwrap privileges; separate policy administration from editing/deleting audit evidence.

**Migration:** Determine whether rewrap or re-encryption suits each dependency; execute in checkpointed batches with safe retries.

**Backup/recovery:** Test restoring backups holding old wrapped DEKs and verify data; retire the old KEK only with sufficient basis and formal decisions.

**Plaintext exports:** Assess bucket permissions, retention, download paths, and eliminating/migrating copies per policy; never assume rotation protected them.

**Audit:** Verify KMS operation events, policy changes, pipeline health, and alert routing; protect logs independently.

**Assurance retest:** Test out-of-scope workloads, cross-environment access, legacy batches, DEK rewrap coverage, restores, and old-key disabling; save expected/actual and residual gaps.

### 16.3. Bounded Assurance Conclusion

> **Claim:** KMS generated and activated KEK version 5 for recorded operations in production at inspection time.
>
> **Evidence:** Key metadata, rotation config, and KMS key-version events.
>
> **Limitations:** Not yet proven that all DEKs were rewrapped, legacy batches migrated, old backups remain restorable, decrypt rights are separated by environment, or plaintext exports are protected.
>
> **Follow-up:** Log findings for dependency coverage, cross-environment access, backup recovery, audit SoD, and export protection; mark rotation complete only after reconciliation and retests.

## 17. Common Mistakes

| Mistake | Why Insufficient? | Improvement |
|---|---|---|
| Treating encryption enabled as passing key management | Does not prove lifecycle, permissions, or recovery | Inspect lifecycle and evidence |
| Storing raw keys in repos/configs | Commit history and artifacts retain copies | KMS/secret manager, rotate and revoke leaked keys |
| One key used for multiple purposes | Increases blast radius and protocol misuse risks | Separate keys by purpose |
| Sharing keys across dev/staging/prod | Weaker environments can compromise production | Separate keys/policies by environment |
| Bundling encrypt/decrypt/admin into one role | Overbroad privileges, hard to audit | Separate principals and operations |
| Assuming non-exportable prevents abuse | Apps can still invoke decrypt/sign | Context-based authorization and monitoring |
| Swapping aliases and calling rotation done | Dependencies still use old versions | Version inventory, reconciliation, and retests |
| Treating rewrap and re-encryption as identical | Different data scope and operations | Specify exact rotation type |
| Deleting old keys right after activating new ones | Backups/replicas may still depend on them | Dependency checks, restore tests, and approvals |
| Backing up keys without testing recovery | Quorum may fail or data fail to decrypt | Recovery drills with test data |
| Assuming HSM/KMS solves everything automatically | Policies/apps/operations/logs can still fail | Shared responsibility and control testing |
| Allowing KMS admins to delete logs | Destroys independent evidence | SoD, log integrity, and external audit stores |
| Storing secret material in key inventory | Turns inventory into a key-leak target | Store only access-controlled metadata/references |
| Equating Disable with Destroy | Keys still exist and may be re-enabled | Distinct states and destruction evidence |
| Lacking a key dependency map | Incidents/rotations lack known scope | Link key–dataset–workload–backup |
| Ignoring plaintext exports | Rotation never protects copies outside the boundary | Data inventory, export controls, and lifecycle |
| Reporting 100% from a single KMS source | Misses out-of-scope, imported, or legacy keys | Reconcile multiple sources and mark unknowns |

## 18. Practical Exercises

### Exercise 1 — Designing a Key Hierarchy

A system stores **customer profiles, payment instructions, and audit logs** across databases, object storage, and backups across dev/staging/prod environments.

**Task:** Design a key hierarchy including DEKs/KEKs or suitable structures partitioned by purpose/environment/tenant, with owners, principals, and recovery dependencies. Explain why a single shared key should not cover all three data groups.

### Exercise 2 — Analyzing KMS Permissions

One application identity holds encrypt/decrypt permissions across every key in a production account. One operator can modify policies, create keys, and delete audit logs.

**Task:** Identify at least **six risks**, propose policies scoped by principal/operation/resource/context, role separation, and negative tests. Define evidence demonstrating the policy works in practice.

### Exercise 3 — Distinguishing Rotation Types

A KEK automatically rotates its version. 1,000 DEKs remain wrapped under the old version; some ciphertexts reside in backups.

**Task:** Write a **KEK rewrap** plan detailing coverage criteria, error handling, backup checks, and criteria to disable/destroy the old version. Explain why completion cannot be claimed solely from a "new key version created" event.

### Exercise 4 — Handling Key Compromise

A service's private signing key shows signs of exposure inside a CI artifact. Tokens and artifacts were signed over an unknown timeframe.

**Task:** Build an incident plan from triage/scope through revocation, issuing a new key, updating verifiers/trust, evaluating old signatures, auditing, and notifications. Specify evidence to preserve and how to test that consumers stopped trusting the old key.

### Exercise 5 — Verifying Backup/Recovery

An organization holds a KMS-managed key, cross-account backups, and a recovery process requiring three custodians. In the last drill, a single operator ran the restore command alone.

**Task:** Identify design/implementation/operating gaps, design a quorum-enforced recovery drill, test data decryption, and revoke temporary rights. Write acceptance criteria for a "recoverable" conclusion.

### Exercise 6 — Audit Evidence

A security team provides a "key is enabled" screenshot, an encryption dashboard, and a CSV listing key aliases. No principal lists, key dependency maps, rotation tests, or operation logs are present.

**Task:** Write **Claim–Argument–Evidence–Limitations**, specify what can be concluded, and list at least six additional pieces of evidence/tests needed before declaring key management effective.

### Exercise 7 — Crypto Agility

A system relies on a legacy algorithm baseline; data requires long-term retention with multiple copies across analytics/vendors. A baseline update requires migrating to an organization-approved algorithm.

**Task:** Build a dependency inventory, migration plan, dual-read/new-write strategy if fitting, backup/restore plan, consumer compatibility, integrity tests, and criteria to sunset the old algorithm. Explain how to manage legacy data that cannot yet migrate.

### Exercise 8 — Validating Key Destruction

A KEK nears its scheduled destruction date. KMS logs zero operations for 90 days, yet old backups and vendor archives haven't been reconciled.

**Task:** Explain why "no recent operations" does not prove zero dependencies remain. Construct dependency reconciliation, retention/legal reviews, independent approvals, restore tests, and destruction evidence.

## 19. Key Management Assessment Checklist

- **Purpose:** Does every key have an approved purpose, scope, owner, and algorithm/baseline?
- **Generation:** Are keys generated via appropriate sources/CSPRNG with metadata and no leaked material?
- **Hierarchy:** Do DEK, KEK, root/signing/TLS keys have clear roles and relationships?
- **Inventory:** Are key ID/version, dependencies, workloads, data copies, environments, and statuses recorded?
- **Storage:** Do keys reside in fitting boundaries; is raw material absent from repos, images, logs, and tickets?
- **Access:** Do principal/operation/resource/context enforce least privilege; are encrypt/decrypt/admin separated?
- **SoD:** Are creators, permission granters, users, approvers, destroyers, and log reviewers properly segregated?
- **Usage:** Do KMS requests enforce authorization, context, audits, and decryption-oracle defenses?
- **Rotation:** Are cryptoperiods and triggers approved; do migration/reconciliation cover all dependencies?
- **Revocation:** Upon compromise, is there a playbook for scope/containment/replacement/retests?
- **Backup:** Does key recovery feature protection, quorum/custodians, and realistic restore drills?
- **Destruction:** Are dependency checks, retention/hold reviews, approvals, and destruction evidence enforced?
- **Crypto agility:** Is there an algorithm/key version inventory, migration plan, and safe deprecation path?
- **Third party:** Are provider/vendor responsibilities, key custody, logs, recovery, and contract scopes verified?
- **Testing:** Are negative tests, rotation, backup/recovery, access reviews, telemetry health, and failure paths tested?
- **Evidence:** Are policy versions, key metadata, effective permissions, operation logs, expected/actual, and limitations recorded?
- **Continuous assurance:** Do workload, data flow, KMS policy, vendor changes, or incidents trigger reviews and retests?

**Key takeaway:** Key management does not end at creating keys in KMS or enabling database encryption. It is **the controlled governance of the entire lifecycle and every dependency of a key**: who generates it, who uses it, which data it protects, who can alter it, whether rotations migrated everything, whether backups remain restorable, and when it can safely be destroyed. In **security assurance**, only conclude keys are managed effectively when **inventories are reliable, effective permissions are tested, lifecycles are evidenced, recoveries are rehearsed, and exceptions/weaknesses are tracked through resolution**.
