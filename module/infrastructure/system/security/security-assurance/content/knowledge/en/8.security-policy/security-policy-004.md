# Encryption Policy: Setting Requirements, Key Management, and Proving Protective Effectiveness

## Learning Objectives

After this lesson, learners can:

1. Explain an **encryption policy** in a security governance system, distinguishing policy from technical standards, implementation guides, and control evidence.
2. Identify **which data must be encrypted, in which state, and across which trust boundaries**, based on data classification and risk assessment.
3. Distinguish protection of data **in transit, at rest, and in use**, along with the practical limitations of each mechanism.
4. Establish verifiable requirements for **algorithms, protocols, authenticated encryption, key management, and access control**.
5. Describe the key lifecycle: creation, usage, authorization, storage, rotation, revocation, recovery, and destruction, including in cloud or third-party environments.
6. Design **security controls, testing, auditing, finding handling, and evidence** to assess continuous policy enforcement.
7. Evaluate exceptions, residual risk, and situations where encryption alone cannot guarantee business objectives.

In the **SECURITY_SECURITY_ASSURANCE** module, an encryption policy forms part of the chain **security objectives → risk analysis → requirements → security controls → implementation → testing/audit → evidence and remediation**. Concluding "data is encrypted" is credible only when specifying **which data, where, via which mechanism, who manages keys, what attacker capabilities are assumed, and what evidence verifies it**.

## 1. What Is an Encryption Policy and What Must It Solve?

An **encryption policy** is an organizationally approved set of principles and requirements to protect information using cryptographic techniques within a defined scope. Policy establishes **mandatory obligations**, **accountabilities**, **exceptions**, **compliance verification methods**, and **review cycles**. Technical standards and implementation procedures operationalize the policy into algorithm selections, configurations, operations, and tests.

Example:

- **Policy:** "Customer data classified as sensitive must be protected in transit across network boundaries and at rest across in-scope systems."
- **Standard:** "These connections must use protocol suites and ciphers approved by the security team; protocol versions or cipher suites deprecated by the active baseline are prohibited."
- **Procedure:** "The platform team issues certificates, configures mTLS between designated services, rotates keys, and monitors expiration."
- **Control:** "Ingress/gateway rejects non-compliant connections; storage enables encryption and keys reside in a key management service with restricted permissions."
- **Evidence:** "Configuration check outputs, handshake tests, KMS permissions, unauthorized-decryption tests, change records, and deployment metadata."

A policy stating "all data must be encrypted with strong technology" lacks information needed for **execution and assessment**: what does "all data" include, which technologies are approved, who is accountable, how compatibility is handled, who approves exceptions, and how is it tested?

### 1.1. What Does Encryption Protect, and What Does It Not?

Encryption transforms **plaintext** into **ciphertext** under key control; only a party holding the key or authorized decryption capability can read the contents. When **authenticated encryption** is properly used, systems can also detect unauthorized tampering with ciphertext and authenticated context data.

However:

- Encryption **does not replace authorization**: an API authorized to decrypt yet lacking proper object-level checks can still expose data to unauthorized users.
- Encryption **does not validate business correctness**: a validly encrypted transaction can still carry an incorrect amount or recipient.
- Encryption **does not protect a compromised endpoint**: data can be read in memory or after the application decrypts it.
- Encryption **does not automatically ensure availability**: losing decryption keys can render backups unusable.
- Encryption **does not inherently authenticate the issuer**: key models, authenticated principals, and context must be defined; digital signatures, MACs, and certificates serve distinct purposes.
- Encryption **does not solve over-collection or excessive retention**: data minimization and deletion still require governance.

Therefore, encryption policy must align with a **threat model and complementary controls** such as access control, segregation of duties, logging, anti-replay, recovery, and monitoring.

### 1.2. Terms to Use Precisely

| Term | Meaning in Policy |
|---|---|
| **Plaintext / ciphertext** | Data before/after encryption; ciphertext often carries metadata such as nonce, key ID, and version |
| **Encryption / decryption** | Encrypting/decrypting using a specified mechanism and key |
| **AEAD** | Authenticated Encryption with Associated Data: protects confidentiality and enables integrity/authenticity checks under the key model |
| **Nonce / IV** | Algorithm input with uniqueness/unpredictability requirements depending on mode; usually not secret |
| **AAD** | Contextual data authenticated without encryption, e.g., tenant ID or record ID |
| **DEK (data encryption key)** | Key that directly encrypts data |
| **KEK (key encryption key)** | Key used to protect/wrap other keys in a key hierarchy |
| **KMS / HSM** | Key management service / dedicated hardware security module; assurance depends on configuration, permissions, and usage |
| **Key rotation / rekey / re-encryption** | Switching active keys, replacing keys, or re-encrypting data; not always synonymous |
| **Cryptographic agility** | Ability to update algorithms, libraries, keys, and versions while preserving authorized data access |

## 2. Structure of an Enforceable Encryption Policy

A policy should be version-controlled, formally approved, and linked to detailed standards. Common sections include:

| Section | Governance Question to Answer |
|---|---|
| **Purpose and objectives** | What types of data or transaction losses are we protecting against? |
| **Scope** | Which units, apps, environments, accounts, vendors, and data are covered? |
| **Data classification** | Which classification tiers mandate which protection mechanisms? |
| **In-transit/at-rest/in-use rules** | Which boundaries require encryption, where is decryption allowed, and what exceptions exist? |
| **Cryptographic baseline** | Who approves algorithms, modes, protocols, parameters, and deprecation schedules? |
| **Key management** | Who may create, use, rotate, recover, revoke, destroy, and audit keys? |
| **Ownership** | How do data owners, system owners, key/control owners, security assurance, and risk owners coordinate? |
| **Verification and monitoring** | What evidence must be retained, which tests are mandatory, and who verifies effectiveness? |
| **Exceptions, remediation, escalation** | When policy cannot be met, who assesses/approves exceptions, expiration, and compensating controls? |
| **Maintenance** | On what cadence or events is policy reviewed, and who confirms enforcement on live deployments? |

**Normative language** should be crisp: "must" for mandatory requirements; "should" for adaptable recommendations. Never confuse an illustrative algorithm in study material with an **officially approved organizational baseline**.

## 3. Scoping Encryption from Data and Risk Scenarios

### 3.1. Start with Information Classification

Before choosing algorithms, determine **data value, origin, storage locations, authorized consumers, lifespan, and consequences of disclosure or tampering**.

| Data Category | Example Risk Scenario | Encryption Requirements to Consider |
|---|---|---|
| Sensitive customer info | Backups copied or object storage accessed outside authorized paths | Encryption at rest/copies, decryption access policy, appropriate dedicated key management |
| Payment data in communication | Third party observes/modifies payloads in transit | Authenticated, cryptographically protected channel to trusted endpoints |
| Approved instructions and state | Contents altered after approval yet still executed | AEAD/MAC/signatures for message protection **plus** business-invariant checks |
| User passwords | Account database leaked | Dedicated **salted password hash with appropriate cost**; generally avoid reversible encryption for passwords |
| Access tokens, API secrets | Secrets logged to files, configs, or artifacts | Access-controlled secret store, transit/rest protection, prevent log leaks; revocation |
| Public data | Attacker tampers with downloadable files | Integrity and origin protection; may need digital signatures or HTTPS even without secrecy |
| Audit logs with sensitive details | Logs copied or edited to conceal activity | Confidentiality, integrity, and log-admin access controls; segregated storage privileges |

These examples do not imply every asset must share the same algorithm or key. **Data classification must drive specific rules for every flow and copy**, not just tags on the primary database.

### 3.2. Trace the Data Lifecycle

For customer records, trace:

```mermaid
flowchart LR
    A["User / partner"] -->|"Data in transit"| B["API Gateway"]
    B -->|"Data entering app"| C["Business Service"]
    C --> D[("Primary DB")]
    C --> Q["Queue / DLQ"]
    C --> L[("Logs & traces")]
    D --> K[("Backup / snapshot")]
    C --> E["Report/export"]
    E --> V["Partner/SaaS"]
```

Questions to answer at each point:

1. **In transit:** Which channels are protected, where does TLS terminate, and are any internal segments or vendor hops out of scope?
2. **At rest:** Are DBs, disks, object storage, caches, queues/DLQs, exports, logs, backups, and non-prod environments covered by appropriate policy?
3. **In use:** Where does the application decrypt in memory, which roles may decrypt, and might plaintext leak into logs/telemetry?
4. **End of lifecycle:** How are keys and copies revoked/deleted/retained per policy, and are there recovery or legal retention mandates?
5. **At trust boundaries:** Which accounts, regions, organizations, or services receive data, and who owns protection there?

**Common mistake:** Confirming "DB encrypted at rest" while overlooking object storage holding export files or snapshots copied to another account. Policy must follow **every path and copy** of the asset.

## 4. Data-in-Transit Encryption Requirements

The primary goal is protecting communication contents from reading or tampering by actors able to observe/intercept **paths within the threat model**, while authenticating the right endpoint.

### 4.1. Setting Specific Requirements

- Use protocols and cipher suites **approved by the organization** for communications carrying sensitive data; prefer modern configurations like TLS 1.3 where supported.
- Where TLS 1.2 compatibility is needed, permit only evaluated, approved configurations; disable weak protocol versions/ciphers per current baseline.
- Verify certificates and endpoint hostnames; never disable certificate or hostname verification in application code.
- Where the threat model requires mutual authentication, consider **mTLS** with service identity policies and certificate management.
- Explicitly map **TLS termination and re-encryption points**: client → load balancer → gateway → service → database → provider spans multiple segments needing separate evaluation.
- For messages/webhooks traversing intermediaries, consider **application-layer message verification** (e.g., HMAC or digital signatures) and anti-replay if transport encryption alone is insufficient.
- Manage certificate lifecycles, automate expiration tracking, and test rotation to prevent outages.

**Do not** assume internal networks, service meshes, or VPNs automatically form strong enough trust boundaries. Inspect actual routes, endpoint identities, network permissions, and misconfiguration failure modes.

### 4.2. TLS Termination Defines Protection Scope

Example:

```mermaid
flowchart LR
    U["Client"] -->|"TLS"| LB["Load balancer<br/>TLS termination"]
    LB -->|"Internal connection"| API["Application API"]
    API -->|"DB connection"| DB[("Database")]
    API -->|"HTTPS"| PSP["Payment provider"]
```

Stating "clients connect over HTTPS" **proves protection for only one segment**. `LB → API`, `API → DB`, and `API → provider` require separate requirements, configurations, and evidence. If an internal segment is permitted unencrypted due to accepted risk, document the exception and network boundaries—never treat it as safe merely because it is "internal."

### 4.3. Required Testing

| Test | Expected Outcome | Evidence |
|---|---|---|
| Handshake with banned protocol/cipher | Connection rejected | Scanner/handshake output with endpoint and timestamp |
| Expired certificate or hostname mismatch | Client rejects invalid endpoint | Integration tests and client configuration |
| Inspect path after TLS termination | Internal segment meets issued requirements | Network diagrams, gateway/service policies, live configs |
| Service lacks valid cert when mTLS required | Trusted connection cannot be established | Negative tests, policies, handshake logs |
| New certificate issuance | No loss of valid auth or outage above threshold | Rotation drill results, alerts, and runbook |

## 5. Data-at-Rest Encryption Requirements

The main objective is typically protecting data if hardware, backups, storage, or snapshots are accessed/acquired **outside the authority of key holders or authorized decryptors**.

### 5.1. Distinct Encryption Layers

| Layer | What Does It Protect Against? | Limitations to Assess |
|---|---|---|
| **Full-disk / volume encryption** | Physical theft or out-of-band volume copying | Once unlocked, authorized apps/accounts can still read data |
| **Storage/service-managed encryption** | Protects stored data via provider keys/modes | Must understand storage admin permissions, KMS, exports, replication, and customer responsibilities |
| **Database TDE** | Encrypts storage pages/files via DB engine | Typically does not block valid SQL queries by over-privileged accounts |
| **Application/field-level encryption** | Limits plaintext exposure to components lacking decryption keys | Complicates search, indexing, rotation, and business logic; requires careful key/AAD management |
| **Client-side/end-to-end encryption** | Prevents intermediate servers from reading content if keys truly stay off-server | Reduces server-side processing, backup/recovery, and user support; metadata can still leak |

Do not layer encryption simply because "more layers is better": identify **which actor can read data at each layer**. For example, field-level encryption decrypted inside the API still will not stop a compromised API from reading plaintext post-decryption. Combine with authorization, monitoring, and least privilege.

### 5.2. Do Not Overlook Copies and Metadata

Apply policy across:

- Backups, snapshots, multi-region replicas, and restore-test datasets.
- Object storage, file exports, attachments, caches, search indices, logs, and message queues.
- Organization-controlled endpoints or mobile devices when in scope.
- Data sent to contractors/partners and non-production environments.
- Sensitive metadata such as tenant IDs, account identifiers, or transaction hints if metadata itself poses risk.

Encryption does not replace **retention and deletion rules**. When deleting a record, account for remaining copies, backups, key versions, and retention obligations.

### 5.3. Data in Use

Most conventional systems decrypt data in memory for computation. Policy must define **which actors/processes may decrypt, within what scope data may be used, and how plaintext exposure in duration and scope is minimized**.

Controls may include process permissions, process isolation, limiting debug dumps, keeping secrets out of logs, minimizing in-memory sensitive lifetimes, admin controls, and evaluating confidential computing where genuinely warranted by the threat model. Never claim "data-in-use encryption" merely because TLS and disk encryption are enabled.

## 6. Algorithms, Modes, and Managing Cryptographic Change

Policy typically designates **who approves the cryptographic baseline**; technical standards specify algorithms, key sizes, modes, protocols, and parameters suited to concrete systems.

### 6.1. Selection Principles (Examples)

- Prefer **widely analyzed mechanisms, maintained libraries, and approved configurations**; never invent custom algorithms or cryptographic protocols.
- For symmetric encryption needing ciphertext integrity, consider AEAD such as **AES-GCM** or **ChaCha20-Poly1305** per deployment conditions and baseline.
- When using AES-GCM, guarantee **nonces/IVs are never reused under the same key** and verify authentication tags; generation, key-usage limits, and nonce management belong in design requirements.
- Avoid obsolete or error-prone choices like ECB; avoid unauthenticated encryption where tampering detection is needed without a sound verification mechanism.
- Each ciphertext should carry format metadata identifying **data version, key ID/version, and nonce/AAD interpretation** without disclosing keys.
- Establish mechanisms to replace algorithms and keys when weaknesses emerge, requirements shift, or platforms migrate.

**Note:** Identical algorithm names provide unequal guarantees if nonces, keys, modes, parameters, libraries, or error handling differ. Security evaluations must examine **the complete usage**.

### 6.2. Distinguishing Encryption, Hashing, MAC, and Signatures

| Mechanism | Appropriate Purpose | Does Not Guarantee by Itself |
|---|---|---|
| **Encryption** | Keep data confidential from parties lacking decryption authority | Correct business permissions after server-side decryption |
| **AEAD** | Maintain confidentiality and detect payload/AAD tampering under the key model | Business-level anti-replay or correctness of user-entered values |
| **Cryptographic hash** | Compare data against a trusted digest to detect corruption | Defense against an attacker able to alter both data and digest |
| **HMAC/MAC** | Verify a message was produced by a shared-secret holder without tampering | Unique sender attribution when multiple parties share the key |
| **Digital signature** | Allow verification via public key and trusted signing-key source | Valid business content or proof the private key was never leaked |
| **Dedicated password hashing** | Store password verifiers resistant to guessing compared to fast general hashes | Decryption back to the original password (nor is that a goal) |

For passwords, policy should require **dedicated password hashing**, unique per-password salts, and governed parameters (e.g., Argon2id where supported; other accepted choices per organizational constraints). Never store passwords with reversible encryption merely to "keep them secret," unless an explicitly evaluated edge case cannot use a better verification scheme.

### 6.3. Cryptographic Agility

Organizations must plan for **deprecated algorithms, revoked keys, or mandatory library updates**. Designs should include:

1. Versioned ciphertext formats and deterministic key lookup during decryption.
2. Support for transitioning from old to new key versions with a plan for historical data.
3. Compatibility evaluation across services, clients, backups, and partners.
4. Rollback/recovery testing during algorithm transitions while preventing unsafe downgrade configurations.
5. An inventory of cryptographic usage sites so teams know where to act on new advisories.

Never assume **"key rotated" equals all historical data is now encrypted under the new key**. That depends on rotation type and key hierarchy.

## 7. Key Management: The Core of Encryption Policy

Strong cryptography fails if keys are exposed publicly, unauthorized callers can invoke decryption APIs, or the organization cannot recover keys when needed.

### 7.1. Key Lifecycle

```mermaid
flowchart LR
    A["Generate key from suitable<br/>random source"] --> B["Provision / record<br/>owner and purpose"]
    B --> C["Store / protect key<br/>and restrict access"]
    C --> D["Use + audit<br/>sensitive operations"]
    D --> E["Rotate / replace<br/>per policy or event"]
    E --> F["Retire from new encryption;<br/>retain decrypt if needed"]
    F --> G["Revoke, destroy, or archive<br/>per obligations/recovery"]
    D --> H["Suspected compromise:<br/>respond and scope impact"]
    H --> E
```

**Generation:** Use proper random sources and mechanisms; never derive keys from simple passwords or hardcoded constants. Key IDs are not secret, yet **key material** and key-usage permissions must be protected.

**Storage and usage:** Prefer KMS or HSM when aligned with requirements; restrict who can administer, wrap, decrypt, and export keys. Control **both policy-configuration permissions and data-use permissions**, since anyone able to edit key policies can grant themselves access.

**Rotation:** Triggered by events like suspected compromise, personnel changes, standard updates, key age, or risk review. Scheduled rotation intervals must reflect published requirements, operational capability, and algorithm properties—never assume 30/90 days fits every key.

**Revocation and destruction:** Distinguish retiring a key from new encryption versus keeping it available to decrypt backups or retained records. Destroying keys prematurely can cause permanent data loss.

**Recovery:** Maintain policy-compliant key backup/recovery or hierarchy plans and test them on representative data. Encrypted backups whose keys are irretrievable fail recovery objectives.

### 7.2. Envelope Encryption

Instead of encrypting all data directly with one master key, a common pattern is:

```mermaid
flowchart TD
    K["KMS/HSM holds KEK<br/>and usage policy"] -->|"Wrap/unwrap DEK"| W["Encrypted DEK<br/>stored with metadata"]
    G["DEK used for a data scope"] -->|"AEAD encryption"| C["Ciphertext + nonce + tag + AAD context"]
    K -. "KEK need not leave KMS/HSM" .-> G
    W -. "Used on valid decryption" .-> G
```

- **DEKs** encrypt data and may be scoped per record set, object, or chosen security boundary.
- **KEKs** protect DEKs and can stay inside KMS/HSM with restrictive access policies.
- Systems store **wrapped DEKs** and needed metadata, never persisting plaintext DEKs long-term or writing them to logs.
- **Rewrapping** a DEK under a new KEK differs from **re-encrypting** all data with a new DEK. If a DEK leaked, rewrapping alone does not strip decryption ability from anyone holding that DEK.
- Permissions on KEKs/DEKs and read access to ciphertext must be evaluated together: any actor holding both can obtain plaintext.

Key models depend on tenant isolation, data volume, performance, recovery needs, and administrative boundaries. No single DEK/KEK split fits every system.

### 7.3. What Belongs in a Key Inventory Record?

| Field | Purpose |
|---|---|
| **Key ID/version** | Identify the right key and track rotation |
| **Purpose** | Which data and environment it encrypts; prohibit misuse across purposes |
| **Key owner / custodian** | Accountability for policy and operations |
| **Algorithm/length/mode** | Approved configuration |
| **Scope and governance boundary** | Tenant, account, region, service, dataset |
| **Usage/management permissions** | Who may encrypt, decrypt, wrap, rotate, revoke, or update policy |
| **Timestamps (created, active, rotated, retired, destroyed)** | Lifecycle traceability |
| **Recovery dependencies** | Which backups/historical datasets still depend on which key versions |
| **Evidence** | Access reviews, KMS policies, key-use logs, rotation drills, restore tests |

**Never place real key material into asset registers, tickets, config screenshots, or audit reports.** Evidence key management via policies, identifiers, verifiable test outputs, and sanitized logs.

## 8. Java Example: Authenticated Encryption with AES-GCM

The example below illustrates **encrypting a small payload** using an already-provisioned AES key, a fresh nonce, and AAD for context binding. This is an **educational sample**, not a complete production cryptography library.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class EncryptedRecord {
    private static final int NONCE_LENGTH = 12; // 96-bit nonce for GCM
    private static final int TAG_BITS = 128;
    private static final SecureRandom RNG = new SecureRandom();

    public record Payload(byte[] nonce, byte[] ciphertext) {}

    // key is provisioned from a key management system; never hardcode or log it.
    public static Payload encrypt(byte[] plaintext, SecretKey key,
                                  String tenantId, String recordId)
            throws GeneralSecurityException {
        byte[] nonce = new byte[NONCE_LENGTH];
        RNG.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                    new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(context(tenantId, recordId));
        // Standard JCA providers return ciphertext concatenated with the authentication tag.
        return new Payload(nonce, cipher.doFinal(plaintext));
    }

    public static byte[] decrypt(Payload input, SecretKey key,
                                 String tenantId, String recordId)
            throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                    new GCMParameterSpec(TAG_BITS, input.nonce()));
        cipher.updateAAD(context(tenantId, recordId));
        // Wrong key, nonce, AAD, or modified ciphertext/tag must fail decryption.
        return cipher.doFinal(input.ciphertext());
    }

    private static byte[] context(String tenantId, String recordId) {
        // Simplified format for illustration; production needs canonical,
        // versioned, unambiguous field encoding.
        return ("record-v1:" + tenantId.length() + ":" + tenantId
                + ":" + recordId.length() + ":" + recordId)
                .getBytes(StandardCharsets.UTF_8);
    }
}
```

**What this example illustrates:**

- Uses standard-library AES-GCM with tag verification rather than rolling custom cryptography.
- Generates a **fresh nonce per encryption**; decryption requires the matching nonce and identical AAD.
- If the payload is altered, the tag is invalid, or AAD differs, decryption fails and **unauthenticated plaintext is never used**.
- AAD binds ciphertext to tenant/record IDs, provided those IDs come from trusted server-side sources.

**Missing obligations for real production use:**

1. **Guarantee nonces are never reused with the same key.** Generating random 96-bit nonces works only within evaluated invocation bounds; high-volume systems need invocation tracking and appropriate nonce/key lifecycle strategies. GCM suffers catastrophic loss of guarantees upon nonce reuse with the same key.
2. **Manage and distribute keys via KMS/secrets systems**, enforce encrypt/decrypt permissions, define key scoping, persist key versions, and test rotation/recovery.
3. **Use canonical, versioned AAD/ciphertext encoding**, encoding byte lengths (not just character lengths) and defining unambiguous serialization across systems and languages.
4. **Do not blindly trust input data** merely because decryption succeeded; enforce validation, authorization, state machines, idempotency, and data policies.
5. **Prevent plaintext or keys from leaking into logs or exceptions**; handle decryption errors per policy without giving clients oracle signals.
6. **Test key/algorithm rotation and recovery** before protecting critical data; protect metadata integrity and link key ID/nonce/AAD to the right version.

**Notably:** AES-GCM detects unauthorized ciphertext modification under a key, yet **cannot stop an actor authorized to encrypt from producing valid ciphertext for a wrong amount**. Business integrity still depends on invariants, authorization, and dedicated tests.

## 9. Translating Policy into Controls and Assurance Evidence

### 9.1. Required Traceability Chain

```mermaid
flowchart TD
    O["Objective: maintain confidentiality and<br/>protect sensitive data"] --> R["Risks and scope of<br/>data/flows"]
    R --> P["Policy clauses and<br/>applicable standards"]
    P --> C["Security controls<br/>and control owners"]
    C --> T["Tests, live configs,<br/>and audit evidence"]
    T --> D{"Criteria met?"}
    D -- "Not yet" --> F["Finding, risk decision,<br/>and remediation"]
    F --> C
    D -- "Met" --> A["Assurance conclusion<br/>stating scope and limits"]
    A --> M["Monitor changes<br/>and re-verify"]
    M --> R
```

**A policy statement is not evidence.** Verify deployment on live systems, accurate control scoping, and reproducible or independently auditable proof.

### 9.2. Requirement – Control – Evidence Matrix

| ID | Verifiable Requirement | Control and Implementer | Verification Method / Evidence |
|---|---|---|---|
| **ENC-01** | Channels carrying sensitive data use approved TLS configs and verify endpoints | Gateway/API owners, platform/network | Endpoint scans, gateway/client configs, negative certificate tests |
| **ENC-02** | Sensitive stored data and in-scope copies are encrypted per baseline | Storage/DB owners | Inspect DB, object stores, backups, logs/exports; inventory and config reports |
| **ENC-03** | Keys are never hardcoded/logged and only authorized principals decrypt | Key custodian, IAM/KMS owner | Secret scans, unauthorized-access tests, KMS policies, and key-use logs |
| **ENC-04** | AEAD is used properly, nonces are never reused per rules, and tags are verified | Application crypto/control owner | Code review, negative tampering tests (tag/nonce/AAD), load/bound checks |
| **ENC-05** | Keys have lifecycle governance, rotation, and recovery per policy | KMS owner + service owner | Key inventory, access reviews, rotation/recovery drills, change records |
| **ENC-06** | Ciphertext/secrets cannot be decrypted in wrong environments or tenants | Service/data owner | Cross-tenant, cross-environment, negative authorization tests |
| **ENC-07** | Suspected key compromise has a runbook and blast-radius limits | Security operations + key owner | Tabletop exercises, incident simulations, key revocation/rewrap tests |
| **ENC-08** | Vendor-held data and keys are governed per shared responsibility | Vendor manager + system owner | Contracts, shared responsibility matrix, scoped vendor assurance, customer configs |
| **ENC-09** | Exceptions have authorized decisions, expirations, and compensating controls | Risk owner, approver | Exception register, approvals, expiry tracking, condition checks |

This matrix is an **illustrative template**. Organizations must tailor specific requirements per data classification, service, and mandatory standard, with unambiguous pass/fail criteria.

### 9.3. Example Structured Policy Record

The YAML below is a **learning model**, not a configuration ready to deploy directly to KMS, TLS servers, or cloud services. Real algorithms and decisions must be evaluated, approved, and maintained by the organization.

```yaml
policy:
  id: POL-ENC-001
  title: Encryption Policy
  ownerRole: Security Governance Lead
  approvedByRole: Information Security Steering Committee
  version: 1
  scope:
    environments:
      - production
      - staging-with-sensitive-data
    assets:
      - customer-records
      - payment-instructions
      - encrypted-backups

requirements:
  inTransit:
    controlId: ENC-01
    rule: Use organization-approved authenticated transport
    verifyPeerIdentity: true
    ownerRole: Platform Networking Lead
  atRest:
    controlId: ENC-02
    rule: Encrypt classified sensitive data and copies
    includes:
      - database
      - object-storage
      - exports
      - backups
    ownerRole: Data Platform Lead
  keyManagement:
    controlId: ENC-03
    useApprovedKms: true
    separationOfDuties: true
    prohibitedStorage:
      - source-code
      - application-logs
    ownerRole: Key Management Lead

assurance:
  releaseId: refund-release-2026-11
  evidence:
    - TLS-CHECK-REFUND-11
    - STORAGE-CONFIG-CHECK-08
    - KMS-ACCESS-REVIEW-03
    - CRYPTO-NEGATIVE-TEST-RUN-17
  limitations:
    - Historical export files require separate verification
  exceptionsRegister: ENC-EXCEPTIONS
  nextReview: 2026-12-15
```

An `evidence` identifier is only a **reference**; auditors or assurance reviewers must inspect the **actual test outputs, targets, timestamps, versions, executors, and limitations**. Writing `useApprovedKms: true` in a document does not prove KMS is used properly.

### 9.4. Evaluating Evidence Quality

| Question | What Quality Evidence Should Answer |
|---|---|
| **Right target?** | Which asset, endpoint, bucket, DB, backup, tenant, region, and environment? |
| **Right version?** | Which release/build/config was evaluated? Does it match production? |
| **Right threat?** | Who is prevented from reading or altering data, and what attacker privilege is assumed? |
| **Right control?** | Were cipher modes, key permissions, certificate verification, and denial paths tested? |
| **Sufficiently fresh?** | Have configs or keys changed since the evaluation date? |
| **Reproducible?** | Are procedures, test inputs, expected/actual outcomes, logs, and linked IDs included? |
| **Properly independent?** | Did the implementer self-certify or did an independent reviewer evaluate per policy? |
| **What limitations?** | Which flows, copies, vendors, or legacy secrets remain out of scope? |

## 10. Roles: Who Is Accountable for Encryption Policy?

Organizations may use different titles, yet **decision authority and evidence obligations must be clearly assigned**.

| Role | Typical Responsibilities |
|---|---|
| **Security governance / policy owner** | Draft/maintain policy, standardize requirements, coordinate approvals and reviews |
| **Data / information owner** | Classify data, define protection requirements, and retention/deletion obligations |
| **System owner** | Identify where systems store/transmit/process data, coordinate controls and evidence |
| **Key owner / custodian** | Operate key lifecycle, manage permissions, rotation, recovery, and key-usage reporting |
| **Control owner (platform / application)** | Implement TLS, storage encryption, API encryption, secret management, and corresponding tests |
| **Risk owner** | Assess impact and residual risk, choose risk treatments, escalate decisions |
| **Security assurance / QA** | Design or execute verification, assess evidence sufficiency, log findings |
| **Internal audit** | Independently evaluate policy, enforcement, and exception records per mandate |
| **Risk-acceptance authority** | Approve retaining residual risk within delegated limits and conditions |

**Practical example:** The data owner classifies order data as sensitive. The system owner identifies that orders appear in DB, CSV exports, and backups. The storage control owner enables encryption and provides configs. The key custodian governs KMS permissions. Security assurance tests whether out-of-scope service accounts can decrypt. The risk owner decides how to handle findings if gaps remain. No single person or group automatically replaces all other roles.

## 11. Exceptions, Residual Risk, and Handling Findings

### 11.1. Exceptions Are Conditional Decisions

Occasionally legacy systems or partner appliances cannot support approved configurations. An exception must document:

1. **Which requirement is unmet**, and which data, systems, environments, and flows are affected.
2. **Threat model and residual risk**: who could read/modify data under what conditions, and with what impact.
3. **Options evaluated**: upgrades, vendor replacement, feature deprecation, scope reduction, controlled gateway/proxy.
4. **Justified compensating controls**: network segmentation, stripping sensitive fields, isolation, temporarily disabling features, enhanced monitoring.
5. **Owner**, authorized approver, effective date, and expiration date.
6. **Remediation plan**, action owner, review milestones, and reopening triggers.
7. **Evidence** verifying that exception conditions are actually enforced.

Hypothetical example: A connection to a legacy device supports only a baseline-noncompliant protocol. The system owner proposes isolating the device on a segmented network, stripping sensitive fields if possible, monitoring access, and scheduling device replacement. The risk owner assesses residual risk; the authorized approver **may reject** the exception if it exceeds risk appetite. "It has run fine for years" is never sufficient grounds for acceptance.

**Constraint:** An organization cannot use internal exceptions to bypass mandatory legal or contractual obligations without valid external authorization.

### 11.2. When Misconfigured Encryption Is Found

A finding of missing encryption or exposed keys must move through:

```mermaid
flowchart LR
    A["Finding / alert / audit"] --> B["Identify data, keys,<br/>scope, and impact"]
    B --> C["Isolate or reduce<br/>immediate risk"]
    C --> D["Assign fix,<br/>milestones, and decision owner"]
    D --> E["Fix config/keys,<br/>evaluate historical data"]
    E --> F["Retest + verify<br/>on live deployment"]
    F --> G["Update residual risk,<br/>evidence, and monitoring"]
```

**Example:** An overly broad IAM decryption permission is discovered on a key. Narrowing permissions today does not prove data went untouched earlier; inspect KMS use logs, affected data/key versions, evidence retention windows, abuse indicators, and whether key replacement, re-encryption, or notifications are required.

### 11.3. Suspected Key Compromise

Runbooks must specify **who triggers the incident, who may disable/rotate keys, how permissions are isolated, how affected data is scoped, and how recovery proceeds**. Depending on key structure, one compromised key could span multiple tenants or years of records; maintain a key-usage inventory to determine blast radius.

Measures may include revoking or restricting permissions, issuing replacement keys, re-encrypting still-sensitive data as needed, updating partner integrations, inspecting logs, and executing legal/policy notifications. Assess secondary risks from **destroying keys while backups/data still need recovery**.

## 12. Continuous Policy Testing and Monitoring

### 12.1. Pre-Release and Post-Change Testing

| Change Scenario | Appropriate Tests |
|---|---|
| Enabling new route/API | Verify TLS version, certificates, peer auth, and TLS termination hops |
| Creating new bucket or DB | Verify encryption, read permissions, KMS permissions, copies/backups |
| Adding tenant or service account | Verify cross-tenant decryption fails, KMS permissions, environment isolation |
| Changing algorithm/ciphertext format | Test compatibility, legacy data, migration, and rejection of invalid ciphertext |
| Key rotation | Test decrypting historical data, encrypting new data, and backup restoration |
| Upgrading crypto library | Negative tests tampering with nonce/AAD/ciphertext/tag; confirm unauthenticated plaintext is rejected |
| Adding vendor or cloud region | Review shared responsibility, key governance, data residency, vendor evidence |
| Suspected key compromise | Drill permission isolation, risk-based rotate/re-encrypt, controlled recovery |

### 12.2. Recommended Operational Metrics

- Percentage of **sensitive assets and copies** identified, assigned owners, and backed by valid encryption evidence.
- Number of endpoints permitting non-baseline protocols/configs, segmented by risk severity.
- Number of **expiring, expired, or unowned certificates/keys**.
- Percentage of KMS keys reviewed on schedule and count of overly broad decrypt permissions.
- Findings of **hardcoded secrets or secrets in logs/artifacts** and time to remediate.
- Count of encryption exceptions **past expiration or lacking compensating controls**.
- Percentage of critical datasets with verified **rotation and restore tests**; incidents of unreadable historical data.
- Percentage of security controls whose evidence **matches live production versions** after release.

A dashboard reporting "100% encrypted" **can mislead** if it measures only the primary database while ignoring CSV exports and backups, or never checks who can decrypt. Metrics require defined denominators, scope, owners, and data sources.

### 12.3. When Should Policy Be Reviewed?

- Newly approved algorithms/protocols emerge or older configurations leave the baseline.
- Key compromise, encryption failure, recovery loss, or major audit findings occur.
- Sensitive data processing expands, new regions launch, or new vendors onboard.
- Key governance models, IAM, CI/CD, applications, or environments change.
- Certificates expire, operational ownership shifts, or systems merge/retire.
- Legal, contractual, or data classification obligations change.

Policies need both scheduled reviews **and** event-driven triggers. Do not wait for the annual audit if an application just began writing sensitive records to a new queue or export.

## 13. Comprehensive Scenario: "DB Encrypted" Yet Data Still Exposed

An e-commerce platform stores customer and order data in a database with **encryption at rest**. Browser-to-gateway traffic uses HTTPS. After an assessment, the application team reports: "All customer data is encrypted."

Security assurance uncovers:

1. A reporting job exports **multi-customer CSVs** to object storage with broad link permissions and excessive link TTLs.
2. Services write **tokens and sensitive fields** into debug logs.
3. The application's service account is permitted to call **decrypt on more keys** than needed.
4. The gateway uses TLS, yet the gateway → service hop carries plaintext over an unassessed internal network.
5. Backups are encrypted, yet no **restore test combining key-access recovery** has ever run.

### 13.1. Risk Scenario Analysis

| Asset / Objective | Scenario | Current Control Limitation | Evidence Needed |
|---|---|---|---|
| Customer data / confidentiality | Unauthorized party downloads CSV | DB encryption does not protect exports once the app decrypts | Storage config, link permissions, unauthorized download tests, retention |
| Tokens and sensitive info / confidentiality | Log reader extracts secrets | TLS and TDE do not stop plaintext from reaching logs | Redaction tests, secret scans, log access reviews |
| Decryption keys / least privilege | App account decrypts out-of-scope data | KMS exists, yet policy is overly permissive | KMS policies, key-use logs, negative decrypt tests |
| Data in transit | Internal network observer reads/alters gateway → service | Client HTTPS protects only up to the gateway | Flow diagrams, internal connection configs, test outputs |
| Recoverability | Backups cannot open due to missing key version or permission | "Encrypted backup exists" does not prove recoverability | Restore drills, post-restore data checks, key recovery evidence |

### 13.2. Remediation and Decision-Making

The **system owner** coordinates inventory of data and paths. The **data owner** confirms sensitivity and retention rules. **Control owners** enforce CSV access rules, strip secrets from logs, tighten KMS permissions, and secure internal segments per baseline. The **risk owner** evaluates residual risk and escalates if exceptions are needed. **Security assurance** re-verifies on the target deployment.

For CSVs, server-side storage encryption **does not prevent a link holder from reading contents**; enforce download authorization, TTLs, tenant isolation, and retention. For keys, separate shareable key IDs from restricted key material and decrypt rights. For backups, verify restoring **both ciphertext and authorized key access**.

### 13.3. Clearly Bounded Assurance Conclusion

An accurate conclusion might state:

> **Claim:** Data in the primary database is encrypted per verified configuration for deployment X.
>
> **Evidence:** DB configuration, encryption admin permissions, key version metadata, and environment-matched assessment results.
>
> **Limitation:** This conclusion excludes CSV exports, debug logs, internal gateway hops, overly broad KMS permissions, and backup recoverability; those items carry open findings and separate verification plans.

This conclusion holds **within the narrow scope backed by evidence**. To conclude customer data is protected across **its entire lifecycle**, the omitted paths must be remediated and re-verified.

## 14. Common Mistakes

| Mistake | Why Is It Insufficient? | How to Address It |
|---|---|---|
| Writing "strong encryption" without baseline or owner | Provides no criteria for implementation or assessment | Designate approved standards, accountability, and tests |
| Encrypting only the primary DB | Misses queues, caches, logs, CSVs, backups, devices, and vendors | Trace every copy and full data lifecycle |
| Assuming HTTPS protects every hop | TLS terminates and hops vary | Verify each trust boundary and connection |
| Rolling custom algorithms or unauthenticated modes | Risks data leakage or undetected tampering | Use trusted libraries, AEAD, and sound nonce design |
| Putting keys in code, exposed env vars, or logs | Anyone reading code/artifacts/logs can decrypt | Use secret managers/KMS with tight access controls |
| Enabling KMS and assuming "secure" | Policies may allow overly broad decryption | Inspect IAM permissions, key-use logs, and negative tests |
| Rotating a KEK and treating all old data as safe | Rewrapping does not replace a compromised DEK | Scope key exposure and re-encrypt when necessary |
| Deleting keys without checking historical data | Backups/records may become unrecoverable | Test restores and retain keys per obligations |
| Using fast hashes for passwords | Enables much faster offline guessing than specialized KDFs | Use salted password hashing with tuned cost parameters |
| Treating valid ciphertext as a valid transaction | Encryption does not enforce business rules | Check authorization, invariants, and anti-replay |
| Submitting an "encrypted" screenshot as complete evidence | Lacks scope, owner, key permissions, and effectiveness | Collect evidence by asset, environment, version, and tests |
| Non-expiring exceptions | Risk persists indefinitely without oversight | Enforce authorized approvals, conditions, deadlines, and retests |

## 15. Practice Exercises

### Exercise 1 — Writing Testable Policy Clauses

A company operates an Order API. Order data is stored in a DB, queued, exported to CSV, sent to a shipping partner, and backed up.

**Prompt:** Write at least **five clauses** specifying requirement ID, asset, boundary, ownership, and verification criteria. Cover data in transit, at rest, keys, logs/secrets, and backups.

**Hint:** "ENC-xx: CSV files containing sensitive data must be protected in storage with access controls and retention; unauthorized access tests must fail" is far more concrete than "files are encrypted."

### Exercise 2 — Evaluating Control Choices

An API uses TLS to the gateway, DB TDE, and AES-GCM for stored tokens, yet the decryption key sits in the code repository alongside source code. An endpoint lets support accounts query tokens from other tenants.

**Prompt:** Identify which properties are partially protected, **two critical weaknesses unaddressed by TDE/TLS**, at least three key-management and authorization changes, and tests proving remediation.

**Hint:** An endpoint with flawed authorization can validly decrypt data and return it to the wrong person; encryption never replaces object-level authorization.

### Exercise 3 — Rotation and Recovery

A KMS key wrapping many DEKs reaches rotation age. The team wants to destroy the old key version immediately, though three-year-old backups depend on it.

**Prompt:** Distinguish rewrapping from re-encryption, explain the risk of premature key destruction, propose a migration plan with restore tests, and describe how to record policy-compliant evidence.

**Hint:** Actually test decrypting historical data after migration; never treat "rotation command succeeded" as proof every backup remains restorable.

### Exercise 4 — Writing Audit Conclusions Bounded by Evidence

You receive: a screenshot showing DB encryption enabled, a TLS certificate list, one KMS policy, and a public-endpoint scan report. You lack test results for internal hops, service-account decrypt permissions, or CSV exports.

**Prompt:** Write an **appropriately scoped claim**, list evidence gaps, propose at least four negative tests or supplemental checks, and state the responsibilities of the system owner, control owner, and risk owner.

**Hint:** Conclusions must separate **configuration exists** from **control works for the defined threat and scope**.

## 16. Encryption Policy Implementation and Assessment Checklist

- **Scope:** Are sensitive data, objectives, copies, environments, vendors, and data flows identified?
- **Scenarios:** Are threat models defined for transit eavesdropping, storage copying, decryption abuse, and key loss?
- **Requirements:** Does policy distinguish data in transit, at rest, in use, and data lifecycle?
- **Standards:** Do algorithms, protocols, modes, and crypto libraries match approved baselines with migration paths?
- **Authenticated cryptography:** Are nonces, AAD, tags, and invalid-data rejection tested where applicable?
- **Keys:** Are owners, least-privilege permissions, rotation, revocation, retention/recovery, and live drills established?
- **Copies:** Have backups, exports, queues, DLQs, logs, caches, artifacts, and test data been reviewed?
- **Identity & authorization:** Is it controlled who may request decryption and which assets they may read?
- **Shared responsibility:** Are vendor and customer controls assigned owners with properly scoped evidence?
- **Evidence:** Can each policy clause be traced to a control owner, config, test cases, actual outcomes, and release?
- **Exceptions:** Are authorized approvers, scopes, deadlines, compensating controls, and remediation plans recorded?
- **Continuous:** Are drift, expiration, key leaks, config changes, releases, and reassessment triggers monitored?

**Key takeaway:** An effective encryption policy is a **verifiable commitment** spanning assets, algorithms and keys, usage authorization, data lifecycle, operational controls, and governance accountability. In **security assurance**, success is not merely "turning encryption on," but proving **protections address the right risks, cover the right scope, operate on live systems, and govern gaps properly when found**.
