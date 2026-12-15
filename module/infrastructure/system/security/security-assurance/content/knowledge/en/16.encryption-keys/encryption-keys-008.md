# HSM (Hardware Security Module): Protecting Cryptographic Keys with a Dedicated Trust Boundary

A payment platform issues e-invoices and digitally signs transaction records. The Java application stores its private key in an encrypted keystore file on the server to sign invoices. Although the file is encrypted, the OS account running the application can read the file and pull its password from configuration. If the server is compromised, an attacker can copy the key and forge signatures even after the application is restored.

The Security team proposes a **Hardware Security Module (HSM)**. An HSM can generate, store, and use keys within a protected hardware boundary, reducing the likelihood of private keys being exported externally. However, that alone leaves several assurance questions unanswered:

- Who is authorized to ask the HSM to sign, decrypt, or generate keys?
- Can a compromised application instruct the HSM to sign arbitrary data?
- Under what processes are keys backed up, synchronized, restored, and destroyed?
- Who administers the HSM, who holds cryptographic control, and are multi-party approvals required?
- If an HSM node fails, updates firmware, or loses connectivity, does the system fail open?
- What evidence proves actual configurations, privileges, algorithms, key lifecycles, and audit logs meet requirements?

An **HSM** is a dedicated cryptographic device or module engineered to execute cryptographic operations and safeguard key material inside a controlled boundary. HSMs typically support key generation, key storage, signing, decryption, key wrapping/unwrapping, and other cryptographic primitives. Private keys can be configured as **non-exportable in plaintext** from the HSM; applications receive only operation outputs or a reference handle to the key.

In the **Encryption and Keys** chapter of `SECURITY_SECURITY_ASSURANCE`, an HSM must be evaluated as a **lifecycle-governed security control**, not simply a purchased box. Assurance must connect **risk → key protection requirements → trust boundary design → configuration and access control → testing/auditing → evidence → remediation and reassessment**.

> **Principle:** An HSM protects key material within the scope of its hardware and policies. An HSM **does not automatically ensure applications send valid requests, input data to sign is legitimate, users are authorized for the business action, or the broader system isn't compromised**. Assurance depends equally on who is allowed to invoke the HSM and how allowed operations are controlled.

## 1. What Is an HSM and What Problem Does It Solve?

A **Hardware Security Module** is a specialized cryptographic module combining hardware, firmware, and administrative mechanisms built to protect keys and run cryptographic operations inside a defined trust boundary.

Depending on product and configuration, an HSM can provide:

- Key generation using controlled random sources and mechanisms.
- Storage for symmetric keys, asymmetric private keys, and cryptographic objects.
- Digital signing, verification, encryption/decryption, wrapping/unwrapping, or key derivation.
- Governance of key attributes such as intended usage, exportability, lifespans, and access rights.
- Logical partitioning or separation of administrative domains (partitions/crypto domains).
- Operator/client authentication, audit events, and multi-party controls.
- Protected key backup/restore via vendor-supported mechanisms.
- HA clustering or replication/redundancy per supported architecture.

HSMs are commonly applied to high-impact keys: **root/KEKs, code- or document-signing keys, CA private keys, token-signing keys, payment keys, database encryption keys, sensitive data protection keys, and identity infrastructure keys**.

### 1.1. Why Not Simply Store Private Keys in Files?

Suppose a private key sits inside an encrypted keystore file on a server. File encryption protects data at rest before unlocking, yet when the application needs to sign, the process must access or unlock the private key. If an attacker compromises that process's privilege level and captures both the file and unlocking secret, the boundary fails.

With an HSM, the application typically sends a **signing request** to the module. The private key never needs to leave in plaintext to the app. The HSM executes the math and returns the signature. While this sharply curbs private key theft, the risk remains that **an attacker abuses a compromised app to make the HSM sign malicious payloads** if calling permissions aren't constrained.

### 1.2. Properties an HSM Can Support

| Property | Meaning | What Must Be Verified |
|---|---|---|
| **Key isolation** | Key material stays inside a protected cryptographic boundary | Key attributes, export policies, module boundaries |
| **Non-exportability** | Private keys cannot be extracted in plaintext per policy | Test export APIs, operator privileges, key object settings |
| **Controlled cryptographic operations** | Clients must authenticate and hold authorization for operations | Client identities, roles, partition policies, authz logs |
| **Tamper resistance/evidence** | Hardware mechanisms detect or react to physical tampering by design | Model, firmware, validation scope, physical controls |
| **Key lifecycle** | Mechanisms to create, back up, rotate, suspend, and destroy keys | Ceremony records, lifecycle states, restore/destroy evidence |
| **Auditability** | Admin and cryptographic operations are logged | Audit settings, retention, integrity, monitoring |

Not all HSMs deliver identical features, protection levels, or APIs. Inspect the **exact model, firmware, license, configuration, operational mode, and official documentation** of the deployed product.

## 2. Distinguishing HSM, KMS, TPM, TEE, and Software Keystores

These technologies can complement one another yet **do not automatically substitute for each other**.

| Technology | Typical Role | Protection Boundary | Assurance Questions |
|---|---|---|---|
| **HSM** | Protects keys and executes dedicated crypto operations | Governed hardware/firmware and crypto domains | Are keys, operations, operators, and clients tightly restricted? |
| **KMS (Key Management Service)** | API/service managing key lifecycles, policies, grants, and audits | Managed service; may use HSMs underneath | What backs KMS keys, who administers, and what is the service scope? |
| **Cloud HSM** | Hardware HSM offered as a cloud service, often with tighter direct controls than standard KMS APIs | HSM/partition/cluster per provider model | What are isolation levels, customer control, HA, backups, and shared responsibility? |
| **TPM (Trusted Platform Module)** | Device-bound boot measurement, device identity, sealing, and key ops | Chip/module bound to device hardware | Does it secure boot/device state and key binding per use case? |
| **TEE / Secure Enclave** | Isolates executing code/data in a protected CPU/platform region | Trusted execution environment | How strong are attestation and runtime protection limits? |
| **Software keystore** | Holds keys in files, processes, OS keychains, or secret managers | Software, OS, and access controls | How are unlock secrets, memory exposure, backups, and host compromise controlled? |

**KMS is not synonymous with HSM.** A KMS may rely on internal HSMs to guard key material while exposing only a management API to customers. Conversely, a self-managed HSM may require the organization to run hardware, firmware, backups, partitions, and key ceremonies. Select architecture based on **control level, availability, performance, operational ownership, cost, and required evidence**.

### 2.1. An HSM Does Not Replace Other Protection Layers

- An HSM does not authenticate end users or business permissions.
- An HSM does not validate whether input data is accurate.
- An HSM does not protect apps from SQL injection, SSRF, or account takeover.
- An HSM does not guarantee private keys serve only legitimate purposes if clients can send arbitrary signing requests.
- An HSM does not replace IAM, network segmentation, secure boot, patching, backup governance, or incident response.

## 3. HSM Deployment Models

### 3.1. Network-Attached HSM

HSM connects over a secured network. Applications or crypto services call the HSM via client libraries/protocols. This model serves multiple apps well, yet requires governing **client authentication, network paths, partitions, rate limits, timeouts, and HA**.

### 3.2. PCIe or Host-Attached HSM

Devices install directly inside servers or dedicated hosts. This reduces network dependencies, yet introduces hardware, placement, operational, scaling, and DR constraints. Manage hosts, physical access, and hardware replacement.

### 3.3. Cloud HSM

Providers deliver HSMs via cloud infrastructure under varied management models. Customers may administer clusters, partitions, clients, keys, or operators depending on the service. Never assume all cloud HSMs grant identical control; review **service boundaries, SLAs, key export/backups, regions, access models, and provider duties**.

### 3.4. Managed HSM / HSM-Backed KMS

A service may expose a simple KMS interface while executing certain operations inside an HSM. Understand **key types, key custody, isolation, administrative controls, audit visibility, and service-specific limits**. A product name containing "HSM" never replaces architectural verification and evidence.

## 4. Trust Boundary Architecture of an HSM-Backed System

Consider a Java platform signing e-invoices. The `invoice-service` sends hashes/documents to a signing gateway. The gateway authenticates service identity, verifies purpose and signing rights, and calls the HSM. The HSM guards the private key and returns the signature.

```mermaid
flowchart LR
    U["Business workflow"] --> API["Invoice API"]
    API --> G["Signing gateway / policy enforcement"]
    ID["Workload identity / IAM"] -. "Authenticated client" .-> G
    REG["Key registry + approval policy"] -. "Key alias / purpose / scope" .-> G
    G --> H["HSM client / PKCS#11"]
    H --> P["HSM partition / crypto domain"]
    P --> K[("Non-exportable private key")]
    P --> AUD["HSM audit events"]
    H --> G
    G --> API
    AUD --> SIEM["Central audit / SIEM"]
    OPS["Security officers / custodians"] -. "Quorum / key ceremony" .-> P
```

### 4.1. Boundaries That Must Be Defined

| Boundary | What Needs Trusting | Required Controls |
|---|---|---|
| User → Invoice API | Requester and business flow hold signing authority | Authentication, business authorization, approvals |
| API → Signing gateway | Calling workload is a registered service | mTLS/workload identity, client allowlist, audience |
| Gateway → HSM client | Client authorized to use specific partition/key | HSM client identity, role, key ACLs |
| HSM client → HSM | Channel, protocol, and hardware are authentic | TLS/secure channel if supported, network controls, device identity |
| Operator → HSM admin plane | Administrator holds authority | MFA, dual control, quorum, privileged access monitoring |
| HSM → Backup/DR | Key copies properly protected | Backup wrapping, custodians, restore ceremonies, region policies |
| HSM → Audit platform | Audit events complete and tamper-evident | Secure export, retention, integrity, alerting |

**An HSM guards one boundary, not the entire request path.** If a signing gateway is compromised and authorized to sign any payload with the invoice key, attackers can forge valid signatures without extracting the private key. Hence **operation-calling privileges and authorized signing content** must be evaluated as part of the control.

## 5. Key Hierarchy and How HSMs Protect Keys

### 5.1. Common Key Tiers

Systems may structure keys across tiers:

- **Root/master key inside HSM:** protects lower keys or anchors internal protection domains per product architecture.
- **KEK (Key Encryption Key):** key wrapping/encrypting data keys or subordinate keys.
- **DEK (Data Encryption Key):** key encrypting application data, often used outside the HSM for large volumes under envelope encryption.
- **Signing key:** private key for digital signatures, separated by purpose, environment, tenant, or system where needed.
- **Transport/wrapping key:** protects keys moved between domains or in backups via designed mechanisms.

Exact naming and structure vary by system. **Never assume every HSM shares an identical "master key" or standard hierarchy**; inspect product docs and organizational key management diagrams.

### 5.2. Envelope Encryption

For large data, apps typically encrypt data with DEKs; HSM/KMS guards the KEK and wraps DEKs. Databases store ciphertext alongside wrapped DEKs and metadata.

```mermaid
flowchart TD
    D["Plaintext data"] --> ENC["Application / data encryption layer"]
    GEN["HSM: generate or protect KEK"] --> KEK["KEK"]
    GEN --> DEK["Generate DEK or approve key use"]
    DEK --> ENC
    ENC --> C[("Ciphertext")]
    DEK --> W["Wrap DEK under KEK via HSM/KMS"]
    KEK --> W
    W --> WD["Wrapped DEK"]
    C --> DB[("Data store")]
    WD --> DB
    DB --> DEC["Read path: unwrap DEK via trusted service"]
    KEK --> DEC
    DEC --> OUT["Authorized plaintext consumer"]
```

Exact flows vary: the HSM might generate DEKs, wrap keys, or KMS might orchestrate. Crucially, **plaintext DEKs exist only where encryption/decryption happens**, while KEKs stay protected per policy. If apps use plaintext DEKs, the HSM cannot shield data from processes able to read DEKs in memory.

### 5.3. Separating Keys by Purpose and Scope

| Key | Purpose | Principle |
|---|---|---|
| `K-SIGN-INVOICE-PROD` | Sign production invoices | Only signing service calls specific op |
| `K-ENCRYPT-CUSTOMER-KEK` | Wrap customer data DEKs | Scope decrypt/unwrap by service and data scope |
| `K-TLS-EDGE` | TLS cert for one boundary | Lifecycle per certificate/PKI |
| `K-CODE-SIGN` | Sign release artifacts | Tied to release approvals and provenance |
| `K-BACKUP-WRAP` | Protect backup key material | Independent custody and restore governance |
| `K-DEV-SIGN` | Sign in development env | Zero privilege/key sharing with production |

Sharing one key across purposes inflates **blast radius**. A fresh key per request creates needless operational burden. Key scoping balances **isolation, performance, rotation, backups, and audit needs**.

## 6. Typical HSM Cryptographic Operations

| Operation | Meaning | Assurance Questions |
|---|---|---|
| **GenerateKey / GenerateKeyPair** | Generates symmetric keys or key pairs | Who is allowed, what algorithms/sizes, entropy sources, and key attributes? |
| **Sign** | Creates signatures using private key | Which callers may sign, what payloads/purposes, rates, and approvals? |
| **Verify** | Verifies signatures using public key | Are trust stores and algorithm policies right? |
| **Encrypt / Decrypt** | Encryption/decryption | Who can decrypt; does data leave the HSM? |
| **Wrap / Unwrap** | Protects or opens subordinate keys | Wrapping keys, targets, backups, and import/export policies? |
| **DeriveKey** | Derives keys per supported mechanisms | Parameters, context separation, and key usage? |
| **DestroyKey** | Destroys key objects | Do copies, wrapped copies, backups, or replicas persist? |
| **Random generation** | Cryptographic random numbers | Do DRBG/entropy claims and module states align? |

Not all algorithms or operations are supported across every HSM, firmware, or validation mode. **Choose algorithms per approved standards and policies**, verify live module support, and plan transitions when algorithms weaken or retire.

## 7. Key Lifecycle: From Creation to Destruction

A key lifecycle can be modeled as:

```text
REQUEST → APPROVE → GENERATE/IMPORT → ACTIVATE → USE
                                      ↓
                       MONITOR → ROTATE / SUSPEND
                                      ↓
                          ARCHIVE / REVOKE
                                      ↓
                                  DESTROY
```

### 7.1. Request and Approval

A key creation request should specify:

- Business purpose and linked risks/controls.
- Key type, algorithm, parameters, environment, and key usage.
- Technical owner, data owner, and approvers.
- Service/tenant/region scope and requested operations.
- Lifespan, rotation triggers, and backup/restore needs.
- Sensitivity tier and multi-party control rules.

Never allow a developer to unilaterally generate production keys and self-grant usage rights bypassing policy approvals.

### 7.2. Generation or Import

Prefer generating keys inside the HSM where use cases and products permit, minimizing key material exposure. If importing is required, verify origin, wrapping/transport mechanisms, custody, participants, and evidence proving zero exposure during transit.

**Key import is not inherently wrong**, yet demands matching rationale and controls. A key generated outside an HSM before import could have leaked prior to reaching the hardware.

### 7.3. Activation and Usage

Keys can be created inactive. Upon activation, confirm exact key ID, attributes, owner, partition, purpose, allowed mechanisms, and expiry/rotation rules. Every client invoking keys must authenticate and enforce **least privilege**.

### 7.4. Rotation

Rotation replaces an active key with a new key per policy or event. Distinguish:

- **New key generation:** creating the new key.
- **Key activation:** switching new data/operations to the new key.
- **Re-encryption/rewrap:** migrating ciphertext or wrapped DEKs to the new key if needed.
- **Old key retention:** keeping old keys long enough to read/verify valid historical data.
- **Old key destruction:** destroying only when zero retention or recovery obligations remain.

For signing keys, govern certificates, public key distribution, verification windows, revocation, and historical signatures. Deleting a private key doesn't erase existing signatures; verifiers must know **which public key/certificate and trust state applied at signing time**.

### 7.5. Suspend, Revoke, and Destroy

- **Suspend/disable:** temporarily halts key use; reversible per policy.
- **Revoke:** removes trust or authorization in context—such as certificates, credentials, or key references.
- **Destroy:** destroys key objects via HSM mechanisms; check wrapped copies/backups/replicas.
- **Crypto erase:** can use key destruction to render ciphertext undecryptable, yet only when key topology and all copies are verified controlled.

**Never confuse deleting a key object on one partition with destroying every decrypt-capable copy.** Check backups, replication, export-wrapped keys, disaster recovery, and architectural key material copies.

## 8. Key Attributes and Non-Exportability

An HSM stores key objects alongside attributes governing usage. Conceptual examples:

| Attribute | Meaning | Review Question |
|---|---|---|
| **Sensitive** | Restricts plaintext visibility of key material | Matches policy and API semantics? |
| **Extractable / non-extractable** | Controls whether key can be exported per product mechanics | Exportable wrapped or plaintext? Who has rights? |
| **Sign / Decrypt / Encrypt / Wrap** | Permitted operations | Granted more operations than use case needs? |
| **Token / persistent object** | Object persistence per token/HSM model | How are backup/restore and ownership handled? |
| **Label / ID** | Reference identifier | Can aliases be spoofed or collide? |
| **Key type / mechanism** | Key type and algorithms/operations | Meets crypto policy and validation mode? |
| **Allowed client/partition** | Authorized subjects/domains | Dev/prod and tenants properly segregated? |

Exact attribute names depend on APIs, such as PKCS#11. Never assume `CKA_EXTRACTABLE=false` proves no other extraction path exists; inspect **backups, wrapping, operator roles, firmware, vendor features, and admin interfaces**.

**Non-exportable does not mean non-abusable.** A service authorized to sign can still use the key to sign invalid business content unless the signing gateway checks purpose and approvals.

## 9. Partitions, Roles, Dual Control, and Quorum

### 9.1. Partitions / Crypto Domains

Partitions provide logical boundaries separating key objects, clients, and roles. Actual isolation varies by product: some deploy separate physical appliances, others run logical partitions on shared HSMs. Verify **shared resources, admin planes, backup domains, and failure domains**.

Example:

| Partition | Environment | Contents | Permitted Clients |
|---|---|---|---|
| `PART-DEV` | Development | Test keys | Dev CI, developer tests |
| `PART-STAGE` | Staging | Integration test keys | Staging services |
| `PART-PROD-SIGN` | Production | Invoice signing keys | Production signing gateway |
| `PART-PROD-ENC` | Production | Customer data KEKs | Data encryption service |
| `PART-DR` | DR | Standby resources per policy | DR operators / approved clients |

**Partition names do not enforce isolation on their own.** Check client privileges, cross-access paths, admin policies, networking, and restore/replication behavior.

### 9.2. Separation of Duties

Typical roles:

- **Security officer:** governs security policies/roles and monitors security settings.
- **Crypto officer/key custodian:** participates in key management tasks per assigned authority.
- **Application operator:** operates apps/clients without implicit key lifecycle admin rights.
- **Backup/DR operator:** runs backups/restores per procedure.
- **Auditor:** reads audit evidence without altering keys.
- **Approver/risk owner:** approves risks or key ceremonies within authority.

One person should not execute the entire chain of **creating keys → granting permissions → approving → exporting/backing up → verifying** when policies demand separation.

### 9.3. Dual Control and M-of-N Quorum

**Dual control** requires multiple people to jointly participate/authorize sensitive actions. **M-of-N quorum** requires at least M of N people/secret shares/custodians to execute designed steps.

For instance, restoring a key domain requires 2 of 3 custodians. Clarify:

- Does each custodian hold an independent identity and privilege?
- Can a single individual gather enough shares to bypass quorum?
- Are share storage and recovery mechanisms protected?
- How are lost custodians or personnel changes handled?
- Do emergency actions have bypass paths, and who performs post-use reviews?
- Do logs prove the exact participants and approval sequence?

**M-of-N is not magic:** if an operator can alter config to disable quorum or all shares live in the same vault, the control loses effectiveness.

## 10. Key Ceremonies: Controlled Key Generation and Governance

A **key ceremony** is a planned, evidence-recorded procedure for critical cryptographic operations like initializing HSMs, creating root/CA keys, backup/restore, swapping custodians, or destroying keys.

### 10.1. Pre-Ceremony

- Define purpose, scope, key type, algorithm, attributes, and partition.
- Assign operator, custodian, witness, approver, and auditor roles.
- Prepare physical/network environment, hardware, firmware, and procedure docs.
- Define abort conditions, rollback, and error handling.
- Verify clocks, logging, and camera/physical evidence if required and appropriate by policy.
- Build checklists, runbooks, and evidence IDs.

### 10.2. During Ceremony

- Verify identities and authority of all participants.
- Follow the approved runbook step by step.
- Verify key attributes and key references.
- Enforce quorum/dual control; never share credentials out-of-policy.
- Record timestamps, HSM ID, firmware, partition, operator actions, and results.
- Never write plaintext keys, PINs, or secrets into minutes/logs.

### 10.3. Post-Ceremony

- Inspect key objects and policies via approved read tools/paths.
- Execute a safe test operation (e.g., signing a test payload), avoiding unnecessary real data.
- Archive audit records and evidence packages per access/retention rules.
- Update key inventory, owners, rotation/expiry, and DR docs.
- Log deviations, exceptions, and remediation tasks.

```mermaid
sequenceDiagram
    participant A as Approver
    participant C1 as Custodian 1
    participant C2 as Custodian 2
    participant H as HSM
    participant AU as Audit system
    A->>C1: Verify duties and scope
    A->>C2: Verify quorum/role
    C1->>H: Join ceremony per privileges
    C2->>H: Co-approve operation
    H-->>C1: Key handle / operation result
    H-->>C2: Status
    H->>AU: Audit event
    C1->>AU: Ceremony record
    C2->>AU: Witness/approval record
    AU-->>A: Evidence package
```

This diagram illustrates principles, not a provider's exact API sequence. **Key ceremonies require product-specific procedures** that are tested and approved.

## 11. Backup, Restore, HA, and Disaster Recovery

### 11.1. Distinguishing HA, Replication, and Backup

| Mechanism | Purpose | Does Not Automatically Guarantee |
|---|---|---|
| **High availability (HA)** | Maintains service when a node/link fails | Recovery after full-domain loss or accidental deletion |
| **Replication** | Syncs keys/config/state across nodes per architecture | Independent backups or protection from replicated destructive actions |
| **Backup** | Stores point-in-time recovery copies per procedure | Restorability if lacking quorum, wrapping keys, or compatible firmware |
| **Disaster recovery (DR)** | Recovers services/keys in another domain post-disaster | Meeting RPO/RTO absent live drills and measurements |

A common mistake is treating an **HA cluster as a backup**. If a key is deleted or a partition misconfigured and replicated, the whole cluster suffers together.

### 11.2. Key Material Backups

HSM backups must follow vendor-supported mechanisms, such as wrapped backups, backup appliances, security domains, or quorums. Check:

- Are backups encrypted/wrapped per approved mechanisms?
- Where do backup-protecting keys reside and who controls them?
- Are independent quorum/custodians required during restores?
- Are backup copies protected physically, logically, and by region?
- Can they restore onto compatible models/firmware/partitions?
- Do restores reproduce exact key objects/attributes per policy?
- Do logs and evidence capture backup/restore actions?
- Does backup retention align with key lifecycles and obligations?

Never copy HSM host filesystems or device data via unsupported vendor-bypass methods.

### 11.3. DR Exercises

A DR drill should measure:

1. Time to restore the HSM/partition and client connectivity.
2. Ability to recover key objects and attributes.
3. Ability to execute required business operations.
4. Quorum/custodian workflows when certain people are unavailable.
5. Ability to verify certificates/public keys and historical signatures.
6. Whether audit trails stay continuous or reconcile post-DR.
7. Whether failover accidentally widens permissions or downgrades to weaker keys.

**RTO/RPO remain targets until proven by test evidence.** Record actual times, errors, and corrective actions.

## 12. HSM Performance and Availability

An HSM is a finite specialized resource with limits on operations/second, concurrent sessions, key slots, network latency, or algorithm throughput.

### 12.1. Capacity Questions

- What are peak signing/decryption throughput and latency?
- Can single requests trigger multiple ops or require batching?
- Are there session, connection pool, or login context limits?
- Which HSM/partition acts as the bottleneck?
- How do quotas and licenses constrain scaling?
- If the HSM slows down, how does the app queue/back off?
- Can traffic fail over to another node without shifting trust/key semantics?
- When the HSM is unavailable, does the system fail closed for sensitive operations?

### 12.2. Avoiding Dangerous Fallbacks

Some systems configure fallbacks to file-based private keys when the HSM is unreachable. That can defeat the entire purpose of hardware key protection. If any fallback exists, it requires:

- Explicit risk assessment and formal approval.
- A distinct key with constrained permissions/purpose—never copying the HSM private key to disk.
- Alerting, time limits, and return-to-normal conditions.
- Zero automatic fail-open upon HSM errors.
- Evidence identifying which requests used fallback and who authorized it.

For sensitive signing or decryption, **safe denial/deferral** usually beats silently routing to a weaker key path. Still, availability decisions weigh business impact against threat models; document trade-offs explicitly.

## 13. HSM Interfaces: PKCS#11, JCA/JCE, KMIP, and Service APIs

Applications must not talk to hardware via custom protocols. Use **supported APIs/SDKs** and understand boundaries.

| Interface | Role | Review Points |
|---|---|---|
| **PKCS#11** | Standard API for tokens/crypto devices, key objects, and crypto ops | Mechanism support, sessions, object attributes, login roles, error handling |
| **Java JCA/JCE Provider** | Integrates crypto algorithms via providers in Java | Provider implementation, provider selection, key handles, fallbacks |
| **KMIP** | Protocol managing key objects between clients and key services | Authentication, TLS, object lifecycle, policy mapping |
| **Vendor SDK/API** | Device/service-specific API | Version, dependencies, supported ops, audits, upgrade paths |
| **KMS API** | Service interface for keys/policies/crypto ops | Key custody, service scope, IAM, audits, rate limits |

### 13.1. PKCS#11 Conceptually

PKCS#11 typically models:

- **Slot/token:** represents the device or cryptographic domain.
- **Session:** connection context to the token.
- **Object:** key/certificate/data object.
- **Attributes:** properties like key type, usage, extractability, and sensitivity.
- **Mechanism:** supported operations/algorithms.
- **User role/login:** token/object access privileges per policy.

An app must never infer that "token logged in" permits using every key in every partition. Enforce access control per **client, role, key object, and operation**.

### 13.2. JCA/JCE in Java

Java Cryptography Architecture lets apps use APIs like `Signature`, `Cipher`, and `KeyStore` through providers. An HSM can integrate via **SunPKCS11** or vendor-supplied providers.

Key checks:

- Select the exact intended provider; avoid accidentally executing ops on software providers when the HSM is unreachable.
- Confirm key objects are genuinely token/HSM-backed keys, not file copies.
- Handle session, login, timeout, and failover errors cleanly.
- Never log PINs, secrets, private keys, or sensitive signing inputs.
- Verify algorithm/mechanism mappings and parameters.
- Do not rely on `getEncoded()` returning `null` as sole proof of non-exportability; it may reflect provider quirks rather than full policy.
- Manage JDK, provider, and native library versions under change control.

## 14. Java 17: Signing Data via PKCS#11 Provider

The example below illustrates **JCA using the SunPKCS11 provider** to reference an HSM-resident private key. PKCS#11 config files and native libraries depend on device/OS/vendor; this code cannot run verbatim on every HSM.

### 14.1. Illustrative Provider Configuration

Deployment-managed config file example:

```text
name = CorpHsm
library = /opt/vendor/lib/libpkcs11.so
slotListIndex = 0
```

Library path and slot are placeholders. Verify exact signing library, slot/token, firmware, and provider compatibility with the active Java version.

### 14.2. Java Signing Adapter

```java
import java.security.KeyStore;
import java.security.PrivateKey;
import java.security.Provider;
import java.security.Security;
import java.security.Signature;
import java.util.Arrays;
import java.util.function.Supplier;

public final class HsmSigner {
    private HsmSigner() {}

    public static byte[] sign(
            String pkcs11Config,
            String keyAlias,
            byte[] payload,
            Supplier<char[]> pinSupplier) throws Exception {

        if (pkcs11Config == null || keyAlias == null
                || keyAlias.isBlank() || payload == null
                || pinSupplier == null) {
            throw new IllegalArgumentException("Invalid signing input");
        }

        Provider base = Security.getProvider("SunPKCS11");
        if (base == null) {
            throw new IllegalStateException(
                    "SunPKCS11 provider is unavailable");
        }

        Provider hsmProvider = base.configure(pkcs11Config);
        Security.addProvider(hsmProvider);

        char[] pin = pinSupplier.get();
        if (pin == null || pin.length == 0) {
            throw new IllegalStateException("HSM credential unavailable");
        }

        try {
            KeyStore token = KeyStore.getInstance(
                    "PKCS11", hsmProvider);
            token.load(null, pin);

            // PrivateKey is a handle provided by the provider.
            // Do not read or store private key material in the app.
            PrivateKey privateKey = (PrivateKey)
                    token.getKey(keyAlias, null);

            if (privateKey == null) {
                throw new IllegalStateException(
                        "HSM key alias not found");
            }

            Signature signer = Signature.getInstance(
                    "SHA256withRSA", hsmProvider);
            signer.initSign(privateKey);
            signer.update(payload);
            return signer.sign();
        } finally {
            Arrays.fill(pin, '\0');
        }
    }
}
```

**What this example does not prove on its own:**

- `pinSupplier` must fetch credentials from a protected mechanism—never return hardcoded PINs, broad environment variables, or log entries.
- `keyAlias` must be validated against a server-side key registry and policy; never allow clients to pick production keys arbitrarily.
- The HSM/provider must genuinely support `SHA256withRSA` and the underlying mechanism; some configs demand specific parameters/providers.
- `Security.addProvider` and provider configs must be managed carefully in multi-app environments to avoid name collisions or unintended provider resolution.
- The example uses `throws Exception` for brevity; production requires categorized error handling, timeouts, session exhaustion, safe retries, and audit correlation.
- Zeroing the PIN `char[]` reduces exposure only inside app-managed memory; it does not prove all heap/GC copies vanished instantly.
- Receiving a signature does not prove the payload holds business approval; the gateway must verify content, requester, purpose, and approvals prior to invoking the HSM.

### 14.3. Gateway Signing Policy

Never let arbitrary clients invoke arbitrary key aliases directly. A signing gateway policy layer can constrain aliases, purposes, and data types. The `VerifiedSigningContext` input below must derive from trusted authentication/authorization and approval workflows.

```java
import java.util.Set;

record VerifiedSigningContext(
        String workloadId,
        String purpose,
        String keyAlias,
        boolean approvalVerified) {}

enum SigningDecision {
    PERMIT,
    DENY,
    REVIEW_REQUIRED
}

final class SigningPolicy {
    private SigningPolicy() {}

    static SigningDecision evaluate(
            VerifiedSigningContext context,
            Set<String> allowedWorkloads,
            Set<String> allowedAliases,
            Set<String> allowedPurposes) {

        if (context == null || allowedWorkloads == null
                || allowedAliases == null || allowedPurposes == null) {
            return SigningDecision.REVIEW_REQUIRED;
        }

        if (context.workloadId() == null
                || context.keyAlias() == null
                || context.purpose() == null) {
            return SigningDecision.REVIEW_REQUIRED;
        }

        if (!allowedWorkloads.contains(context.workloadId())
                || !allowedAliases.contains(context.keyAlias())
                || !allowedPurposes.contains(context.purpose())
                || !context.approvalVerified()) {
            return SigningDecision.DENY;
        }

        return SigningDecision.PERMIT;
    }
}
```

This is a **policy demo**, not a full authorization system. Allowlists must come from governed, versioned registries/configs; `approvalVerified` must never be accepted from clients as a self-asserted boolean. Production requires binding **payload digests, document types, tenants, amount/transaction scopes, key versions, idempotency, and rate limits** per use case.

### 14.4. JUnit 5 for Signing Policy

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.Set;
import org.junit.jupiter.api.Test;

class SigningPolicyTest {
    private static final Set<String> WORKLOADS =
            Set.of("invoice-signing-service");
    private static final Set<String> ALIASES =
            Set.of("K-SIGN-INVOICE-PROD");
    private static final Set<String> PURPOSES =
            Set.of("invoice-signing");

    @Test
    void permitsApprovedWorkloadAndPurpose() {
        var context = new VerifiedSigningContext(
                "invoice-signing-service",
                "invoice-signing",
                "K-SIGN-INVOICE-PROD",
                true);

        assertEquals(SigningDecision.PERMIT,
                SigningPolicy.evaluate(
                        context, WORKLOADS, ALIASES, PURPOSES));
    }

    @Test
    void deniesUnapprovedWorkload() {
        var context = new VerifiedSigningContext(
                "debug-service", "invoice-signing",
                "K-SIGN-INVOICE-PROD", true);

        assertEquals(SigningDecision.DENY,
                SigningPolicy.evaluate(
                        context, WORKLOADS, ALIASES, PURPOSES));
    }

    @Test
    void deniesWrongPurposeAndAlias() {
        var context = new VerifiedSigningContext(
                "invoice-signing-service", "code-signing",
                "K-SIGN-CODE-PROD", true);

        assertEquals(SigningDecision.DENY,
                SigningPolicy.evaluate(
                        context, WORKLOADS, ALIASES, PURPOSES));
    }

    @Test
    void deniesMissingApproval() {
        var context = new VerifiedSigningContext(
                "invoice-signing-service", "invoice-signing",
                "K-SIGN-INVOICE-PROD", false);

        assertEquals(SigningDecision.DENY,
                SigningPolicy.evaluate(
                        context, WORKLOADS, ALIASES, PURPOSES));
    }

    @Test
    void requiresVerifiedContext() {
        assertEquals(SigningDecision.REVIEW_REQUIRED,
                SigningPolicy.evaluate(
                        null, WORKLOADS, ALIASES, PURPOSES));
    }
}
```

These unit tests exercise **policy logic** only. Integration tests against an HSM test partition are required to verify real keys are used, private keys remain non-exportable per config, unauthorized clients are rejected, audit events emit, failovers work, and no out-of-policy software fallback occurs.

## 15. Threat Modeling HSMs with STRIDE and Misuse Cases

| STRIDE / Abuse | Scenario | Controls to Inspect | Evidence |
|---|---|---|---|
| **Spoofing** | Client impersonates signing service or operator | Mutual authentication, client identity, MFA, cert lifecycle | Invalid client/operator tests, IAM config |
| **Tampering** | Altering key attributes, firmware, provider config, or trust policy | Change control, signed firmware/updates, dual control | Config diffs, approvals, firmware inventory |
| **Repudiation** | Operator denies signing or backup action | Audit logs binding actor, time, key ID, correlation | Log integrity, time sync, review trail |
| **Information disclosure** | Leaking PINs, key material, backup shares, or plaintext in logs | Non-exportability, secure ceremonies, secret handling, access restrictions | Export tests, secret scans, backup reviews |
| **Denial of service** | HSM/network/partition exhausts sessions or loses node | HA, capacity, monitoring, DR | Failover/load/failure tests |
| **Elevation of privilege** | App role permitted to use admin keys or edit ACLs | Separation of duties, least privilege, quorum | Role matrix, negative authz tests |
| **Misuse by authorized client** | Compromised app makes HSM sign unauthorized payloads | Signing gateway, purpose/payload policies, approvals, rate limits | Abuse-case tests, request audits |
| **Key lifecycle failure** | Old keys remain usable post-rotation/revocation | State machines, inventories, disable/destroy checks | Key status diffs, retests, DR/backup evidence |

### 15.1. Critical Questions on Misuse

- Can a client sign **arbitrary bytes** or only business-approved payloads?
- Can production key aliases be invoked from dev/test?
- Can an operator change key permissions without a second party?
- Does a key hold both `SIGN` and `DECRYPT` when only signing is needed?
- Can keys be created without expiry/owners or omitted from inventories?
- When the HSM is unreachable, does the app auto-fallback to software keys?
- Can audit events be deleted or logging disabled without triggering alerts?
- Can key backups restore into another unplanned HSM/partition?

HSMs must be evaluated across the **entire key-usage threat path**, rather than merely proving the enclosure resists physical tampering.

## 16. FIPS 140-3 and Interpreting Validation

Some organizations require cryptographic modules validated under schemes like **FIPS 140-3**. Interpret accurately:

- FIPS 140-3 specifies security requirements for **cryptographic modules**.
- Validation applies to a **specific module** under its exact certificate, version, firmware, operational environment, and defined mode.
- A product with multiple configurations or firmware releases does not carry validation across every configuration.
- Using a validated HSM **does not prove the overall application, key policies, IAM, backup workflows, or operations comply**.
- Verify validation status/certificates and usage conditions from authoritative sources at assessment time; never submit marketing logos as evidence.

Assurance records should record **module name, model, hardware/firmware revision, certificate reference, operational mode, and actual usage scope**. If policy mandates a specific mode, verify the HSM runs in that mode—never infer from model names.

**Validation is not an unhackable guarantee.** It is evidence that a cryptographic module passed evaluation against requirements within a defined scope, not certification that the entire system is impervious.

## 17. HSM Control Mapping: From Risk to Evidence

| Risk | Requirement | Control | Assessment Method / Test | Evidence |
|---|---|---|---|---|
| `RISK-HSM-01`: private key extracted | Sensitive keys protected inside approved module | `CTRL-HSM-01`: non-exportable key policy | Export attempts with appropriate roles, key attribute reviews | Key object attributes, HSM policies, negative tests |
| `RISK-HSM-02`: unauthorized app signing | Only approved workloads/purposes invoke operations | `CTRL-HSM-02`: client identity + signing gateway | Unauthorized client, wrong purpose, payload abuse tests | IAM mappings, policy configs, request audits |
| `RISK-HSM-03`: admin unilaterally modifies keys | Sensitive actions require dual control/quorum | `CTRL-HSM-03`: role separation and ceremonies | Single-admin negative test, quorum exercises | Role matrices, ceremony logs, approvals |
| `RISK-HSM-04`: key lost after outage | Key backups/DR restore securely | `CTRL-HSM-04`: protected backup and restore | Restore exercises, operation tests, RTO/RPO | Backup evidence, restore logs, DR reports |
| `RISK-HSM-05`: old keys stay usable | Lifecycle and revocation enforced | `CTRL-HSM-05`: rotation/revocation controls | Disabled-key operation tests, legacy cert checks | Key states, certificate statuses, retests |
| `RISK-HSM-06`: missing/altered audits | Operations/admin events retained and monitored | `CTRL-HSM-06`: protected audit pipeline | Log completeness/tampering tests | HSM audit exports, SIEM alerts, retention |
| `RISK-HSM-07`: insecure firmware/config | Only approved changes deployed | `CTRL-HSM-07`: firmware/config change control | Version/config comparisons, rollback tests | Vendor release notes, change approvals |
| `RISK-HSM-08`: HSM outage causes fail-open | Sensitive ops enforce safe failure behavior | `CTRL-HSM-08`: HA and safe degradation | Node/network/session failure tests | Load/failover tests, incident evidence |

These IDs are internal lesson examples, not standard clauses. Real mappings must cite approved **risk registers, security requirements, crypto policies, and control catalogues**.

## 18. Testing HSMs: Positive, Negative, Operational, and Lifecycle

An assessment plan should span multiple layers:

| Test ID | Scenario | Expected Result | Evidence |
|---|---|---|---|
| `TEST-HSM-01` | Authorized client signs with right key alias | HSM returns valid signature | HSM operation log + signature verification |
| `TEST-HSM-02` | Client lacking role calls signing key | Denied | Authorization denial/audit event |
| `TEST-HSM-03` | Attempt private key export under client role | Cannot export plaintext per policy | Key attributes + negative export test |
| `TEST-HSM-04` | Dev app calls production partition | Denied | Client/partition policy evidence |
| `TEST-HSM-05` | Compromised app sends wrong-purpose payload | Signing gateway rejects prior to HSM op | Abuse-case test, request audit |
| `TEST-HSM-06` | Single operator tries quorum-required action | Insufficient authority | Dual-control negative test |
| `TEST-HSM-07` | Valid custodians/quorum run key ceremony | Succeeds with complete audit | Ceremony package |
| `TEST-HSM-08` | Restore backup per DR procedure | Restores exact keys/attributes and ops work | Restore test, verification |
| `TEST-HSM-09` | HSM node or network path fails | Fails over or fails closed per policy | HA/failure evidence |
| `TEST-HSM-10` | HSM exhausts sessions/hits capacity | Backpressure, alerts, zero unpermitted fallback | Load tests, logs |
| `TEST-HSM-11` | Key expired/disabled/revoked | New operations blocked per semantics | Key state, retests |
| `TEST-HSM-12` | Rotate signing key | New key signs; old key handled per verify policy | Key inventory, cert transition |
| `TEST-HSM-13` | Firmware/config update | Accurate version/mode, approval and rollback plan | Change record, firmware evidence |
| `TEST-HSM-14` | Audit pipeline stopped or interrupted | Alerts/buffering triggered per policy | Alert tests, log completeness |
| `TEST-HSM-15` | Same key alias in different partition/env | Zero accidental cross-key usage | Namespace/partition negative tests |
| `TEST-HSM-16` | Backup/replication contains destroyed key | Does not silently resurrect out of policy | Backup/restore lifecycle tests |

**Not all tests run directly on production.** Use test partitions or authorized environments, and define how production configs/runtimes reconcile. Physical tamper, firmware fault, or key destruction tests can damage hardware/keys; run them only under approved procedures, never as routine checks.

## 19. Claim – Argument – Evidence for HSM Assurance

Assurance conclusions must be bounded by **HSM, partitions, keys, operations, clients, period, and environment**.

| Component | Example |
|---|---|
| **Claim** | In-scope production invoice signing private keys are protected inside the identified HSM; only the approved signing gateway can invoke them for allowed purposes; key lifecycles and audits are verifiable |
| **Argument** | Key attributes and partition policies restrict export/use; client identities and gateway govern ops; dual control governs admin; backup/DR and audits are tested |
| **Evidence: module** | Model/firmware, validation ref/mode if applicable, HSM inventory |
| **Evidence: key** | Key registry, attributes, owner, lifecycle state, ceremonies/approvals |
| **Evidence: access** | Client identities, role/partition ACLs, negative authz tests |
| **Evidence: operation** | Signing gateway policies, request approvals, signature verification, HSM audits |
| **Evidence: operations** | Backup/restore, HA/failover, firmware changes, capacity, monitoring |
| **Assumptions** | Vendor module operates per documentation; hosts/gateways and IAM are protected under linked controls |
| **Limitations** | One legacy client still uses software keystores; DR drill hasn't tested alternate custodians |
| **Conclusion** | Pass/fail/insufficient evidence in scope; owned residual risks and findings |

**A validated HSM never supports the claim "all signatures are valid for business."** That claim demands evidence covering callers, payloads, approvals, purposes, and how applications process results.

### 19.1. Design, Implementation, and Operating Effectiveness

| Level | Question | Example Evidence |
|---|---|---|
| **Design effectiveness** | Do architecture, roles, key hierarchies, and lifecycles address risks? | Architecture, threat models, crypto policies, RACI |
| **Implementation effectiveness** | Are HSM, partitions, clients, key attributes, and providers configured accurately? | Config snapshots, key attribute reviews, client tests |
| **Operating effectiveness** | During the period, did key ops, admin actions, rotations, backups, and audits run per policy? | HSM logs, access reviews, ceremony records, DR reports |
| **Remediation effectiveness** | Were permission/lifecycle findings fixed and retested? | Change records, negative tests, production checks |

A single passing test signature does not prove non-exportability. Inspecting a key attribute does not prove apps cannot misuse keys. Support each claim with **diverse evidence types**.

## 20. Sample HSM Assurance Record in YAML

The sample below is educational data. Replace placeholders with verified references in organizational use.

```yaml
hsm_assurance_id: "HSM-ASSURE-008"
module: "SECURITY_SECURITY_ASSURANCE"
scope:
  environment: "production"
  application: "invoice-service"
  operations: ["SIGN"]
  partitions: ["PART-PROD-SIGN"]
  assessed_period: "<start-to-end>"
hsm:
  vendor: "<verified-vendor>"
  model: "<exact-model>"
  hardware_revision: "<revision>"
  firmware_version: "<version>"
  operational_mode: "<approved-mode>"
  validation:
    scheme: "<FIPS-140-3-or-none>"
    certificate_reference: "<verified-reference-or-none>"
    scope_confirmed: "PENDING"
key:
  key_id: "K-SIGN-INVOICE-PROD"
  key_type: "RSA"
  key_size: "<approved-parameter>"
  algorithm: "SHA256withRSA"
  owner: "<key-owner>"
  purpose: "invoice-signing"
  partition: "PART-PROD-SIGN"
  export_policy: "NON_EXPORTABLE"
  lifecycle_state: "ACTIVE"
  rotation_due: "<date>"
  backup_policy: "<approved-backup-reference>"
access:
  allowed_clients: ["invoice-signing-gateway"]
  operator_roles: ["security-officer", "crypto-custodian"]
  dual_control: true
  quorum: "2-of-3"
controls:
  - id: "CTRL-HSM-01"
    evidence_refs: ["<key-attributes-review>", "<export-negative-test>"]
  - id: "CTRL-HSM-02"
    evidence_refs: ["<client-authorization-test>", "<signing-policy-review>"]
  - id: "CTRL-HSM-04"
    evidence_refs: ["<backup-restore-exercise>"]
assessment:
  release: "<application-release>"
  tested_at: "<ISO-8601>"
  tests: ["TEST-HSM-02", "TEST-HSM-03", "TEST-HSM-08"]
  result: "INCONCLUSIVE"
  limitations:
    - "DR quorum recovery with alternate custodian not tested"
findings:
  - "<open-finding-or-none>"
decision:
  approver: "<authorized-risk-owner>"
  status: "PENDING"
  residual_risk: "<documented-risk-reference>"
reassessment_triggers:
  - "Firmware, provider, partition or trust policy change"
  - "Key rotation, suspected compromise or HSM incident"
  - "New client, operation or production use case"
```

Never insert PINs, key material, split secrets, private cert passwords, or HSM access credentials into assurance records. Use **reference IDs** pointing to access-controlled source evidence stored per retention policies.

## 21. Sample Finding: Overbroad Key Usage Rights on Signing Gateway

Suppose `invoice-signing-gateway` can call `SIGN` with the production key on arbitrary payloads while the application omits invoice status and approval checks.

| Field | Example |
|---|---|
| **Finding ID** | `FND-HSM-008` |
| **Criteria** | `REQ-HSM-02`: only approved workloads, purposes, and business flows may use signing keys |
| **Condition** | HSM ACL constrains only client identity; gateway does not enforce document type or approval state |
| **Evidence** | HSM role config, API review, test sending payload untied to valid invoice |
| **Risk** | Compromised app can forge valid signatures for unauthorized content |
| **Root cause to verify** | Design treated non-exportability as sufficient, skipping operation authorization |
| **Owner** | Invoice team, IAM/HSM team, and Security |
| **Remediation** | Purpose/payload validation, approval workflow, key-specific policies, rate/abuse monitoring |
| **Verification** | Valid/invalid business tests, HSM audits, and production config checks |
| **Residual risk** | Emergency signing rights and batch/legacy paths require separate review |

Even though the private key remains non-exportable, **the security objective fails** because the key operation can be abused. Fix this at the signing gateway and client privileges rather than just tweaking key attributes.

## 22. Auditing HSMs: Checking Population and Evidence Quality

Auditors should begin from **inventories of HSMs, partitions, keys, clients, operations, and admin roles**, reconciling against live deployments.

### 22.1. Population Completeness

Determine:

- All in-scope HSMs/cloud HSMs/managed key services.
- All partitions/crypto domains and critical key objects.
- All client applications, service identities, and integrations.
- All operator/custodian roles and assigned individuals.
- All key operations, lifecycle events, and backup/restore jobs during the period.
- Any lingering legacy software keys or fallback paths.
- Vendor- or cloud-managed HSMs/keys within shared responsibility scope.

An HSM console report can miss **other KMSs, legacy file keystores, or externally copied keys**. Reconcile against application inventories, crypto discovery, and deployment configs within scope.

### 22.2. Sampling Checks

Suppose an auditor selects 15 key objects from the inventory, finding 2 lack owners and 1 lacks a rotation review. The exact conclusion is that **3/15 sampled keys exhibit the respective deviations**; do not extrapolate rates across all keys unless sampling design supports statistical inference. If the baseline inventory omitted partitions, sampling reliability drops further.

### 22.3. Evidence Quality

| Attribute | Question |
|---|---|
| **Relevance** | Does evidence support key custody, operation authorization, or lifecycle claims? |
| **Completeness** | Does it cover HSMs, partitions, keys, clients, admins, and backups? |
| **Provenance** | Who/which tool produced it, HSM ID, firmware, timestamp, and environment? |
| **Integrity** | Could logs/configs be altered or deleted undetected? |
| **Freshness** | Does evidence match active keys/policies/releases? |
| **Repeatability** | Are test steps and expected results explicit? |
| **Independence** | Did key admins self-approve or close their own findings? |
| **Confidentiality** | Does evidence leak PINs, secret shares, or key material? |

Never rely on one dashboard screenshot as sole proof of all attributes. Combine **config exports, key inventories, approval records, operation logs, negative tests, restore exercises, and independent checks**.

## 23. HSM Governance Metrics

| Metric | Meaning | Limitation |
|---|---|---|
| **Key inventory coverage** | Discovered/registered keys / total identifiable in-scope keys | Hard to confirm if keys hide in files or vendors |
| **Non-exportable key coverage** | Protected keys verified with non-exportable policy | Does not prove no alternative backup/export path exists |
| **Owner and purpose coverage** | Key objects with valid owners/purposes | Complete metadata doesn't prove right usage permissions |
| **Privileged access review completion** | Roles/operators reviewed during period | Completed reviews don't prove runtime separation |
| **Rotation compliance** | Keys rotated per policy and verified | Rotation doesn't mean old keys are destroyed |
| **Verified revocation/destruction** | Disabled/revoked/destroyed keys/certs with evidence | Must include backups/replicas/wrapped copies |
| **Dual-control coverage** | Sensitive actions guarded by policy quorum | Must test bypasses and custodian lifecycles |
| **Backup/restore test success** | DR/restore drills passing criteria | One test doesn't prove all recovery cases |
| **HSM availability and latency** | Ability to serve crypto operations | Reveals nothing about key security or authorization |
| **Audit event completeness** | Operations/admin actions producing matching events | Verify integrity and alert response |
| **Open high-risk findings** | Unresolved critical risks | Weigh impact, not merely counts |

Never cite `99.9% HSM uptime` to claim `99.9% key security`. Availability, confidentiality, integrity, lifecycle, and authorization are distinct properties.

## 24. Governance and Responsibilities

| Role | Responsibility |
|---|---|
| **Crypto/key owner** | Defines purpose, scope, key lifecycle, rotation, and authorized users |
| **HSM platform owner** | Operates hardware, firmware, capacity, HA, monitoring, and maintenance |
| **Security officer** | Governs security roles, policies, access reviews, and ceremonies |
| **Key custodian** | Participates in key creation/backup/restore/authorization per assigned rights |
| **Application owner** | Controls use cases, payloads, client identities, and operation requests |
| **IAM/Platform team** | Workload authentication, networking, client certificates, and authorization |
| **Backup/DR owner** | Backup protection, custody, restore drills, and recovery evidence |
| **Auditor/assessor** | Independently inspects scope, control effectiveness, and evidence |
| **Risk owner** | Decides residual risk/exceptions within authority |

### 24.1. Change Management

Changes triggering reviews:

- Upgrading HSM models, firmware, client libraries, or JDKs/providers.
- Creating/deleting partitions, altering crypto domains, or trust relationships.
- Changing key attributes, algorithms, key sizes, or operation policies.
- Adding clients, workloads, APIs, tenants, or key usage purposes.
- Altering backup/DR designs, custodians, quorums, or regions.
- Changing certificate/CA chains or validation modes.
- HSM outages, suspected compromises, audit gaps, or key incidents.
- Changes in legal, contractual, or crypto policy mandates.

All changes require **impact assessment, approvals, test plans, rollbacks, evidence, and inventory updates**. Never manually modify production firmware or policies without change records.

## 25. Continuous HSM Assurance in SDLC and Operations

| Phase | Required Activities | Evidence |
|---|---|---|
| **Architecture** | Select HSM/KMS model, key hierarchy, trust boundaries, HA/DR | Architecture decisions, threat models, crypto policies |
| **Development** | Use proper providers/APIs, zero hardcoded PINs/keys, purpose-specific ops | Code reviews, dependency inventories, unit tests |
| **CI/CD** | Protect configs/providers, branches/releases, and signing flows | Pipeline policies, provenance, signing audits |
| **Pre-production** | Test client ACLs, non-exportability, quorum, backup/restore, failure modes | Test reports, ceremony/DR evidence |
| **Release** | Verify key aliases, partitions, certificates, approvers, and fallbacks | Release checklists, config/version snapshots |
| **Production** | Monitor operations, admin edits, capacity, errors, and audit pipelines | HSM logs, SIEM alerts, access reviews |
| **Rotation/revocation** | Swap keys, migrate data/verification, and check old-key behavior | Rotation plans, key states, retests |
| **Incident** | Isolate clients/partitions, handle credential/key compromise, inspect misuse | IR records, audit queries, recovery/rotation evidence |
| **Decommission** | Revoke clients, keys, partitions, backups, and hardware per policy | Destruction/retirement records, custody evidence |

A strong program tests both **the HSM and every client invoking it**. Watching only hardware health while ignoring how many operations the signing gateway calls or who requested them leaves assurance incomplete.

## 26. Common Misconceptions

| Misconception | Why Wrong | Accurate Understanding |
|---|---|---|
| "With an HSM, private keys can't be abused." | Apps can still request valid operations for unauthorized business actions | Protect key custody and control key usage separately |
| "Non-exportable means zero copies exist." | Backups, wrapping, replication, and vendor features may hold copies | Inspect entire key lifecycle and copy topology |
| "HSM replaces KMS/IAM." | HSM guards crypto boundaries; KMS/IAM govern policies/services/identities | Clarify each layer and accountability |
| "A separate partition means physical isolation." | Partitions may be logical isolation | Verify isolation model and shared failure domains |
| "HA clustering equals backup." | Accidental deletion/bad configs replicate | Independent backups and DR exercises |
| "Rotating keys destroys old keys." | Old keys may stay needed for decrypt/verify or persist in backups | Lifecycle transitions and destruction evidence |
| "Validated HSM means the whole system complies." | Validation scopes a specific module | Verify certificates/modes and surrounding controls |
| "Apps calling the HSM over TLS suffices." | Clients may hold rights to sign any payload | Workload authn, purpose/approvals, and key ACLs |
| "PINs in environment variables are safe secrets." | Readable via processes/configs/logs | Secret management and access boundaries |
| "A valid signature proves a valid transaction." | Signatures prove key math only, not business validity | Verify business authorization and payloads |
| "Disabling a key deletes it permanently." | Disable can be reversed; wrapped copies persist | Distinguish suspend/revoke/destroy/crypto erase |
| "If HSM fails, fall back to software keys for uptime." | Weakens controls and creates bypass vectors | Fail safely per risk and authorized exceptions |
| "Audit logs inside the console suffice." | May miss retention, integrity, alerting, or external review | Test end-to-end log pipelines |
| "Java unit tests prove production HSMs work." | Unit tests miss hardware, providers, roles, firmware, and DR | Integration tests on fitting partitions plus runtime evidence |

## 27. Scenario Exercise

A Java platform signs invoices and encrypts customer data using an HSM. The system uses three partitions: dev, staging, and production. A review finds:

- Production `invoice-service` and a debug job share the same client identity holding signing permissions.
- Private keys are marked non-exportable, yet backup procedures omit who holds wrapping credentials.
- An operator can change key ACLs without quorum.
- During HSM outages, the app automatically falls back to a file-based private key.
- HSM audit logs retain locally for 7 days without forwarding to central monitoring.
- Production keys rotated, yet no rule specifies when old keys may be destroyed.
- Assurance reports conclude "keys protected because HSM is FIPS validated."

**Analyze:**

1. Map trust boundaries from user/API to signing gateway, HSM, backups, and audit systems.
2. Identify at least **six risk scenarios** spanning key custody, operation misuse, separation of duties, backups, and availability.
3. Write requirements/controls for **client identities**, key ACLs, quorum, backup/DR, and audit integrity.
4. Explain why `non-exportable` and module validation fail to support a system-wide conclusion.
5. Design positive/negative tests covering the debug client, wrong purposes, quorum bypasses, and software fallback.
6. Propose a key rotation/old-key retention/destruction plan for historical signatures.
7. Specify evidence required to close findings post-remediation.
8. Write a bounded **Claim–Argument–Evidence** naming module/firmware/mode, partitions, keys, clients, period, and residual risks.

**Self-check guidance:** separate **key extraction risk** from **key operation misuse**; distinguish HA from backups; confirm quorum is enforced by the HSM rather than just on paper; software fallback must be tightly controlled or eliminated per risk decision; historical signing keys need archival verification policies. A validated module does not prove clients, gateways, backups, audits, and governance are controlled.

## 28. HSM Assessment Checklist

- [ ] **Scope:** HSM, model, firmware, partitions, key types, operations, clients, and environments defined.
- [ ] **Trust boundary:** user/workload → gateway → HSM → backup/DR → audit flow documented.
- [ ] **Technology choice:** rationale provided for HSM, Cloud HSM, KMS, TPM, or alternative.
- [ ] **Validation:** certificates/scope, module versions, firmware, modes, and operational environments verified if mandated.
- [ ] **Key inventory:** every key lists ID, owner, purpose, algorithm, attributes, partition, and lifecycle state.
- [ ] **Key hierarchy:** root/KEK/DEK/signing/wrapping relationships and copy topologies documented.
- [ ] **Non-exportability:** key attributes, export paths, backup/wrapped copies, and operator rights checked.
- [ ] **Least privilege:** clients hold only needed ops/keys/partitions; dev/staging/prod separated.
- [ ] **Signing authorization:** caller, purpose, payload, tenant/transaction scope, and approvals checked outside the HSM.
- [ ] **Roles/SoD:** operators, security officers, custodians, app owners, and auditors properly segregated.
- [ ] **Dual control/quorum:** sensitive ops enforce M-of-N with bypass tests.
- [ ] **Key ceremonies:** runbooks, participants, witnesses, approvals, timestamps, and evidence exist.
- [ ] **Rotation/revocation/destruction:** states and timing substantiated; old keys/backups/certs handled.
- [ ] **Backup/DR:** backups protected, restore/quorum rehearsed, real RTO/RPO measured.
- [ ] **HA/failure:** node/network/session failures never fail open or trigger unpermitted fallbacks.
- [ ] **Performance:** throughput/latency/session/connection limits tested at expected load.
- [ ] **Firmware/config:** versions, updates, rollbacks, vendor advisories, and change approvals tracked.
- [ ] **Physical/security operations:** access, tamper evidence, custody, and hardware swaps controlled.
- [ ] **Audit:** key operations/admin actions logged, time-synced, integrity-checked, retained, and alerted.
- [ ] **Testing:** positive/negative, integration, failover, lifecycle, and DR evidence complete.
- [ ] **Findings/remediation:** owners, risks, deadlines, retests, and residual risks documented.
- [ ] **Continuous review:** client, key, firmware, partition, policy, provider, or threat changes trigger reassessment.
- [ ] **Assurance claims:** conclusions bounded to modules/keys/clients/period—never generalized from logos or single tests to "absolute security."

**Key takeaway:** An **HSM** establishes a dedicated protection boundary for keys and cryptographic operations, yet its value hinges on **key lifecycles, non-exportability, client authorization, role separation, quorum, backup/DR, firmware, auditing, and operational testing**. In `SECURITY_SECURITY_ASSURANCE`, credible conclusions prove not merely **that keys sit inside an HSM**, but **who can invoke them, for which operations, what happens upon failure/rotation/restore, and which evidence substantiates those claims**.
