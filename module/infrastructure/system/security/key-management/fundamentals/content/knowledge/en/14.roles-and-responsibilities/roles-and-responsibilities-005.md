# Application owner — The application owner's role in cryptographic key management

## 1. Who is an application owner?

An **application owner** is the individual or organizational role **accountable** for an application throughout design, development, deployment, operations, and decommissioning. In **cryptographic key management**, the application owner must ensure the application **uses keys for the right purpose, within the right scope, under proper permissions, in compliance with approved policy**, and is prepared to respond when keys require rotation, revocation, or destruction.

For example, a Java order-management service uses AES-GCM to protect customer addresses, KMS to wrap data keys, TLS to protect connections, and digital signatures to authenticate events sent to partners. The application owner of the Orders service **does not necessarily hold raw private keys or raw DEKs directly**. However, they must know which keys protect which data, which workloads may use them, who owns operations, and what happens when a key is no longer trusted.

Within the **Roles and responsibilities** chapter of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, the application owner bridges **business needs, system design, security policies, and key management operations** across the entire lifecycle: **generation, provisioning, storage, usage, rotation, revocation, and destruction**. These responsibilities connect symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing.

> **Core takeaway:** **Being accountable for an application does not mean being permitted to do everything with that application's keys.** The application owner has authority to request, verify, and coordinate within scope, but does not inherently gain rights to export private signing keys, unilaterally alter key policies, or self-approve sensitive key destruction.

### 1.1. Application owner vs. workload identity

The **application owner** is a governance and risk accountability role. A **workload identity** is the technical identity of a process or service account authenticated when calling KMS/HSM. The person accountable for a service is not the identity authorized to decrypt every tenant's data.

Distinguish clearly:

| Concept | Primary function |
| --- | --- |
| **Application owner** | Accountable for the application meeting business and security requirements |
| **Service/product owner** | May overlap with application owner depending on org; focuses on service/product quality |
| **Key owner / custodian** | Accountable for policy or safeguarding key material as assigned |
| **Workload identity** | Technical principal authenticated and authorized by KMS/IAM for operations |
| **Data owner** | Decides data classification, retention, and authorized uses of data |

Never create a broad IAM group named **application-owner** that grants every member export/decryption rights across all keys. **Execution permissions must be bound to tasks, operations, resources, and environments.**

## 2. Core responsibilities of the application owner

The application owner must translate general policy into concrete **requirements, controls, and evidence** for the application.

1. **Identify protection needs:** Coordinate with the Data owner and Security to determine which data and messages require confidentiality, integrity, authentication, and long-term verifiability.
2. **Specify key purposes:** Distinguish Encrypt/Decrypt keys, Wrap/Unwrap keys, Sign/Verify keys, MAC keys, peppers, traffic keys, and private/public keys.
3. **Maintain key inventory:** Track key ID/version, owner, algorithm, environment, tenant, KMS reference, key state, and dependent assets.
4. **Ensure proper integration:** The application uses vetted cryptographic APIs; no hardcoded keys, no logging raw secrets, and no bypassing tag or signature verification.
5. **Coordinate usage permissions:** Request and review IAM grants, service identities, role separation, and KMS/HSM policies.
6. **Design for rotation/revocation:** Plan key replacement, version compatibility, ciphertext migration, JWKS/truststore updates, and cache handling.
7. **Prepare incident response:** Identify the blast radius of DEKs, KEKs, signing/MAC keys, and emergency isolation paths.
8. **Ensure monitoring and auditing:** Log key ID, principal, operation, outcome, and change history without logging key bytes.
9. **Ensure DR and recovery:** Test KMS outage scenarios, backup restoration, and unavailable legacy keys.
10. **Govern end-of-life:** Confirm remaining data obligations, hand over ownership, revoke grants, and destroy keys only once dependencies clear.

### 2.1. Decisions outside the application owner's unilateral authority

- **Algorithm standards and cryptographic exceptions:** Require Security or appropriate governance board approval; never select outdated algorithms just to avoid code changes.
- **Data retention and deletion:** Fall under the Data owner and applicable legal/policy requirements.
- **Exporting raw keys, modifying KMS policies, destroying keys:** Governed by separated permissions and workflows; the application owner cannot perform them by default.
- **Organizational incident command:** Owned by Incident Response/Security per procedure; the AO provides dependencies and implements application-level actions.
- **Granting a user access to a resource:** Still requires user/tenant/record-level authorization. Holding KMS Decrypt permission does not grant business authorization.

The application owner is **accountable for ensuring all layers work together**, not necessarily for executing every technical command personally.

## 3. Map of collaborating roles

| Role | Typical responsibilities | Coordination point with application owner |
| --- | --- | --- |
| **Application owner (AO)** | Governs key controls, dependencies, risk, and lifecycle within application scope | Accountable for sign-off and ongoing system protection |
| **Data owner (DO)** | Data classification, retention, legal holds, and authorized usage | Confirms data domains, retention periods, and crypto-erasure needs |
| **Security/Cryptography (SEC)** | Algorithm standards, policies, threat models, exception reviews | Reviews crypto design, compromise containment, and evidence requirements |
| **Key custodian / KMS-HSM team (KC)** | Creates and manages key resources, protects HSMs, backup/rotation mechanisms | Provisions keys, applies approved disable/rotation/delete actions |
| **IAM/Identity team (IAM)** | Workload identities, roles, grants, session revocation | Enforces least privilege and duty separation |
| **Developers / Technical lead (DEV)** | Writes JCA/JCE, AEAD, Verify, tests, and error handling | Implements the design inside the application |
| **SRE / Operations (OPS)** | Deployment, observability, DR, backups, rollouts, rollbacks | Ensures key version/cache handling and recoverability |
| **Incident Response (IR)** | Coordinates incidents, containment, investigation, aftermath | Receives dependency maps and app-level key replacement plans |
| **Audit / Compliance (AUD)** | Verifies evidence and procedures against policy | Reconciles changes, permissions, and audit activities |

**Job titles may differ** across organizations. One person may wear multiple hats on small teams, yet **conflicts of interest** must still be assessed and independent review applied to sensitive operations.

### 3.1. Every application must have a reachable owner

An inventory should never list just **Backend Team** with no one able to make decisions when a key is exposed at midnight. Establish a **primary owner, backup/on-call delegate, escalation channel, review schedule**, and update workflow upon personnel changes.

## 4. RACI for the cryptographic key lifecycle

**RACI** comprises **Responsible (R)** — executes, **Accountable (A)** — holds decision accountability, **Consulted (C)** — provides input, and **Informed (I)** — is notified.

The sample matrix below must be tailored to governance rules; each row shows **one primary A**, which does not remove other required cross-functional approvals.

| Activity | AO | DO | SEC | KC/IAM | DEV/OPS |
| --- | :---: | :---: | :---: | :---: | :---: |
| Define key purpose and app requirements | **A** | C | C | C | R |
| Data classification and retention | C | **A** | C | I | R |
| Approve algorithms/crypto exceptions | R | C | **A** | C | C |
| Request/provision approved key resource | **A** | C | C | R | I |
| IAM grants for application workloads | **A** | I | C | R | C |
| Implement encryption/signing and tests | **A** | I | C | C | R |
| Inventory and dependency map | **A** | C | C | C | R |
| Application key rotation | **A** | C | C | R | R |
| Organization-wide incident response | R | C | **A** | R | R |
| Business data deletion decision | C | **A** | C | C | R |
| Execute approved key destruction | R | C | C | **A** | R |
| Reconcile application security evidence | R | C | **A** | C | C |

For production KEKs/roots or private signing keys, enforce **separation of duties**: the requester must not self-approve and execute every step; KMS admins do not unilaterally decide retention; developers do not inherently get Export or Destroy permissions. Where **break-glass** exists, enforce scope, TTL, auditing, and post-incident review.

## 5. Critical decisions before an application creates keys

An application needs a **key design record**: documentation specifying **data, protection goals, algorithms, key scope, distribution, usage permissions, and incident plan**. The application owner is accountable for aligning this record with authorized stakeholders.

### 5.1. Protection goals determine primitives

| Application need | Suitable mechanism | What AO must verify |
| --- | --- | --- |
| Encrypt sensitive data in a database | AEAD such as **AES-GCM**, DEK/KEK | Who can read, nonces, AAD, key versions, retention, backups |
| Authenticate partner webhooks | **HMAC** or digital signatures per trust model | Canonical bytes, key ID, replay protection, secret scope |
| Sign invoices or reports | **Digital signatures** with protected private signing key | Signer identity, Verify policy, certificates, signature history |
| Service-to-service Java communication | **TLS 1.3/mTLS** where appropriate | Truststores, endpoint identity, cert rotation, API permissions |
| Protect user passwords | **Argon2id/scrypt/PBKDF2** with salt; pepper if required | Never store plaintext; KDF cost, salt, pepper rotation |
| Transfer secrets/DEKs to partners | KMS wrapping, HPKE, or vetted protocols | Recipient authentication, key usage, permissions, recovery |

**The application owner does not invent cryptographic algorithms.** They require vetted primitives/protocols implemented via approved libraries/providers. For example, SHA-256(password) does not become safe password hashing simply because the site uses HTTPS.

### 5.2. Usage scope and blast radius

Before generating keys, determine:

1. **How many assets does one key protect?** Per tenant, record, file, environment, or session?
2. **Who can call which operations?** Encrypt, Decrypt, Sign, Verify, Wrap, Unwrap, and GenerateMac must be separated.
3. **Where does the key reside?** Managed KMS key, HSM, secret manager, wrapped DEK, or ephemeral session memory?
4. **Which domains are trusted?** Production, staging, DR, regions, cloud accounts, tenants, and service identities?
5. **How long is the old key needed for history?** Ciphertexts, signatures, tokens, backups, audit obligations?
6. **What if the key is compromised?** Can usage be blocked, keys rotated, ciphertexts located, and affected customers identified in a timely manner?

Never pick a single DEK shared across all tenants solely to reduce key records without assessing risk. Conversely, a DEK per record increases metadata overhead; balance **blast radius, performance, rotation, and crypto-erasure**.

### 5.3. Technical requirements for sign-off

The application owner coordinates with Security/DEV to verify:

- AES-GCM uses **mode-compliant nonces/IVs that never repeat under the same DEK**; tag and AAD are verified before returning plaintext.
- HMAC is computed over **accurately canonicalized bytes** and bound context; replay protection is enforced.
- Digital signatures Verify using **public keys from a trusted source**, not arbitrary keys attached to payloads.
- DH/ECDH operates inside **authenticated key establishment** with KDFs and protocol transcript binding.
- A single key is never arbitrarily reused across encryption, MAC, signing, or separate environments.
- Certificate, signature, or authentication tag verification is never skipped when errors occur.
- Encrypted data formats include appropriate **key ID/version, algorithm policy, IV, ciphertext/tag, and wrapped DEK**.

## 6. Key inventory: the application owner must know exactly which keys exist

**A key cannot be safely rotated, revoked, or destroyed without knowing which data or services depend on it.** An application's inventory should hold **metadata and references**, never secret key material.

| Inventory field | Example | Meaning |
| --- | --- | --- |
| **applicationId / owner / on-call** | orders-service / orders-platform | Accountable party and contact |
| **key ID / version / alias** | orders-dek-v3 / 3 / orders-active | Identifies material across rotation; aliases never replace key IDs |
| **key type / purpose** | symmetric / encrypt-order | Prevents wrong-purpose usage |
| **algorithm / policy** | AES-256-GCM / nonce-v2 | Supports reviews and migrations |
| **environment / tenant / region** | production / tenant-a / primary-region | Permission boundary and incident scope |
| **KMS/HSM reference** | approved key resource | Links management store and policies |
| **parent/child relationship** | KEK → wrapped DEK → ciphertext | Maps blast radius if KEK/root is exposed |
| **lifecycle/security status** | active / retired / compromised | Distinguishes normal usage from incidents |
| **created/activated/retired time** | UTC timestamps | Supports rotation scheduling and investigations |
| **IAM principal / usage policy** | orders-prod-service | Audits effective permissions |
| **retention / recovery owner** | data-policy-v2 / data-owner | Prevents destruction while recovery obligations remain |
| **audit/change reference** | CHG-2026-421 | Traces approvals and changes |

### 6.1. Example key governance metadata

~~~yaml
# Illustrates internal metadata only; not ready-to-run KMS config.
applicationId: orders-service
applicationOwner: orders-platform
onCallTeam: orders-oncall
environment: production
keyRecords:
  - keyId: orders-dek-v3
    version: 3
    purpose: encrypt-order-pii
    algorithm: AES-256-GCM
    tenantScope: tenant-a
    wrappedBy: orders-kek-prod-v2
    storageType: application-envelope
    lifecycleState: active
    changeReference: CHG-2026-421
  - keyId: orders-signing-v2
    version: 2
    purpose: sign-order-event
    algorithm: Ed25519
    storageType: managed-hsm
    verificationKeySource: trusted-signing-registry
    lifecycleState: active
controls:
  prohibitRawKeyInLogs: true
  requireLeastPrivilege: true
  requireRotationRunbook: true
  requireCrossEnvironmentApproval: true
~~~

In many architectures, **a DEK does not map to its own dedicated KMS key resource**. KMS may manage the KEK while DEKs are generated and used ephemerally in the application, then stored wrapped. The AO must understand the mapping among **logical key ID, key material, and key resource** so dependencies are never misjudged.

### 6.2. Inventory must be reconciled against reality

An Active record in a database does not guarantee KMS still accepts the key; a Retired key may still be used by older workloads due to caching.

The AO must coordinate periodic reconciliations of:

- Key resources/versions and actual KMS/HSM states.
- IAM grants and permitted workload identities.
- Ciphertexts/wrapped DEKs still referencing older key versions.
- Certificates/JWKS/truststores or verifiers still accepting legacy signers.
- Backups, DR, replicas, and retention obligations.

Key findings to catch: **orphan keys, missing owners, excess permissions, conflicting key states, or raw secrets in the wrong environment**. Never scan raw keys to build an inventory.

## 7. Application owner responsibilities across lifecycle phases

| Phase | What AO must ensure | Appropriate evidence |
| --- | --- | --- |
| **Generation** | Correct algorithm, purpose, entropy, KMS/HSM, and usage domain | Design review, key ID/version, approval |
| **Provisioning** | Exact workload/tenant/environment and exact IAM operations | KMS policy, roles/grants, deployment change |
| **Storage** | No hardcoded/logged secrets; protected backups and DR | Secret scanning, storage architecture, inventory |
| **Usage** | Correct AEAD/AAD/nonces, Verify, authorization, error handling | Code review, integration tests, audits |
| **Rotation** | Runbook, legacy version read compatibility, migration plan | Migration plan, data conversion rate, tests |
| **Revocation** | Block untrusted keys at usage/verification points | Incident ID, negative tests, propagation evidence |
| **Destruction** | Cleared dependencies, retention satisfied, proper approvals | Inventory, approval, KMS/HSM destruction evidence |
| **Monitoring/review** | Monitor key usage, permissions, drift, and residual risk | Review reports, alerts, audit logs |

### 7.1. Generation and provisioning: using cryptographic randomness

AES/HMAC keys must be generated with an appropriate **CSPRNG/KMS/HSM**, never timestamps, `java.util.Random`, or hardcoded strings. Private signing keys should remain inside appropriate protection boundaries, potentially **non-exportable** when required by the model.

The AO should require **API usage permissions** rather than transferring raw keys between hosts, while verifying actual API constraints. Different KMS providers do not necessarily support identical HMAC/ECDH/KEM types or export/import features.

### 7.2. Usage: KMS does not replace application authorization

A workload holding KMS Decrypt permission **does not mean** a user is authorized to read every invoice. Alongside KMS policies, the application must verify **user/tenant/resource/action**; for AEAD, AAD/encryption context must bind trusted context where needed.

Never share a single key across Encrypt/Sign/GenerateMac without a properly vetted purpose-separation mechanism. Never downgrade encryption modes or skip tag verification when a provider error occurs.

## 8. Application owner at the KMS/HSM boundary

~~~mermaid
flowchart TD
    AO["Application owner<br/>Purpose + inventory + lifecycle"]
    SEC["Security + Data owner<br/>Standards + retention + exceptions"]
    IAM["IAM / Workload identity<br/>Authorized principals"]
    KMS["KMS/HSM<br/>Key material + policy + audit"]
    APP["Java Application<br/>Encrypt/Decrypt/Sign/Verify"]
    DATA["Data store<br/>Ciphertext + wrapped DEK"]
    AO --> SEC
    AO --> IAM
    AO --> APP
    SEC --> KMS
    IAM --> KMS
    APP -->|"Approved cryptographic APIs"| KMS
    APP --> DATA
    KMS -->|"Protected operations"| APP
~~~

The application owner must verify that the KMS/HSM team can answer:

1. Are keys held in **managed KMS, dedicated HSM, or secret manager**? Are they non-exportable?
2. Who can call **Encrypt/Decrypt/Sign/Unwrap**, and who can call **Create/Disable/ChangePolicy/Delete**?
3. What does KMS rotation actually do? Replace key material, rewrap DEKs, or merely swap alias/version?
4. Which operations are audited, where are logs stored, and for how long?
5. How are keys backed up or replicated, and how does DR recovery work?
6. If a key is compromised, how fast can principals be revoked and APIs blocked? Do exported raw keys leave remaining copies?
7. During key destruction, which state means **scheduled/pending**, and which means **executed and verified**?

### 8.1. Non-exportable does not prevent all abuse

If a private signing key sits inside an HSM and cannot be exported, yet a workload authorized for **Sign** is compromised, an attacker can still request the HSM to sign forged messages. The AO must enforce **controls over what can be signed, principal-scoped Sign permissions, logging, and anomaly detection**.

### 8.2. Environment-scoped permissions

Production, staging, and test must use **separate key material and IAM roles**. Never grant a test workload Unwrap access to a production KEK merely for integration testing convenience. When transferring data is necessary, run an approved process to **sanitize/tokenize or re-encrypt** under the target environment's keys.

DR may represent a production recovery environment requiring approved access to production keys, yet that **never grants default access to sandbox/test environments**.

## 9. Envelope encryption: decisions the AO must make

**Envelope encryption** is a design where **a DEK encrypts data directly** while **a KEK protects the DEK**. The application owner must define DEK boundaries, retention, and metadata storage so the application operates safely.

~~~mermaid
sequenceDiagram
    participant APP as Java Application
    participant KMS as KMS/HSM
    participant STORE as Data Store
    Note over APP: AO defines tenant, purpose, and data scope
    APP->>KMS: GenerateDataKey per IAM/KMS policy
    KMS-->>APP: Ephemeral plaintext DEK + wrapped DEK
    APP->>APP: AES-GCM with fresh IV and AAD
    APP->>STORE: Ciphertext/tag, IV, wrapped DEK, key ID/version
    APP->>STORE: Read record
    STORE-->>APP: Envelope + metadata
    APP->>APP: Check read authorization for data/tenant
    APP->>KMS: Unwrap DEK per permissions
    KMS-->>APP: Ephemeral DEK if policy allows
    APP->>APP: Verify tag/AAD then decrypt
~~~

### 9.1. Choosing DEK scope

| Strategy | Advantages | Trade-offs to evaluate |
| --- | --- | --- |
| One DEK across multiple records within safety budget | Simplifies key reference count | Requires nonce/usage limits, larger blast radius |
| Dedicated DEK per tenant | Tenant isolation, eases offboarding/data erasure | More wrapped keys, inventory, and rotation complexity |
| Dedicated DEK per file/object | Minimizes breach granularity, supports crypto-erasure | Higher metadata, unwrap cost, and recovery tracking |
| KMS directly encrypts small messages | Limits plaintext keys in app if API fits | Size limits, API cost, and latency |

The AO must not optimize solely for the fewest keys. Decisions must consider **Data owner requirements, multi-tenancy, retention, performance, AES-GCM nonces, and DR**.

### 9.2. Rewrap vs. re-encrypt

- **Rewrap**: Wraps the same DEK under a new KEK. Suitable for **routine KEK rotation** when the DEK remains safe.
- **Re-encrypt**: Decrypts within authorized boundaries and encrypts data with **a new DEK**.
- If a **raw DEK was exposed**, rewrapping the same old DEK **does not restore data confidentiality**; evaluate re-encryption and the impact of copied data.
- Changing only the KEK while keeping the old DEK **does not reset that DEK's nonce/IV budget**.

### 9.3. Backups and historical data

The AO must check which key IDs backups/snapshots still reference, KMS/HSM recovery readiness in DR, and whether revoked states could inadvertently resurrect during a restore. Never destroy a KEK or DEK solely because live traffic moved to v2 while **backups still need v1 to read valid data**.

## 10. Java 17: policy gate designed around AO responsibilities

The example below illustrates a **metadata check layer before calling KMS**. The application owner specifies requirements and ensures implementation rather than manually approving each Encrypt/Decrypt request.

Assumptions: **WorkloadIdentity** comes from platform authentication, and **KeyRecord** comes from an inventory with write protection. The code **does not replace IAM/KMS policies** and handles no raw keys.

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public final class ApplicationKeyPolicyDemo {
    enum Operation { ENCRYPT, DECRYPT, WRAP, UNWRAP, SIGN, VERIFY, GENERATE_MAC }
    enum State { PRE_ACTIVE, ACTIVE, RETIRED, SUSPENDED, REVOKED, DESTROYED }

    record WorkloadIdentity(
            String principalId,
            String environment,
            Set<String> allowedTenants,
            Set<Operation> allowedOperations
    ) {}

    record KeyRecord(
            String keyId,
            int version,
            String applicationOwnerId,
            String environment,
            String tenantScope,
            String purpose,
            State state,
            Set<Operation> permittedOperations
    ) {}

    record PolicySnapshot(String policyVersion, Instant validUntil) {}

    static boolean isAllowed(
            WorkloadIdentity workload,
            KeyRecord key,
            PolicySnapshot policy,
            String requestedTenant,
            String expectedPurpose,
            Operation operation,
            Instant now
    ) {
        if (workload == null || key == null || policy == null ||
                requestedTenant == null || expectedPurpose == null ||
                operation == null || now == null) {
            return false;
        }

        if (policy.policyVersion() == null ||
                policy.policyVersion().isBlank() ||
                policy.validUntil() == null ||
                !now.isBefore(policy.validUntil())) {
            return false; // Expired policy snapshot: deny.
        }

        if (workload.principalId() == null ||
                workload.principalId().isBlank() ||
                key.keyId() == null || key.keyId().isBlank() ||
                key.version() < 1 || key.state() != State.ACTIVE ||
                key.applicationOwnerId() == null ||
                key.applicationOwnerId().isBlank()) {
            return false;
        }

        if (!Objects.equals(workload.environment(), key.environment()) ||
                !Objects.equals(requestedTenant, key.tenantScope()) ||
                !Objects.equals(expectedPurpose, key.purpose())) {
            return false;
        }

        return workload.allowedTenants() != null &&
                workload.allowedTenants().contains(requestedTenant) &&
                workload.allowedOperations() != null &&
                workload.allowedOperations().contains(operation) &&
                key.permittedOperations() != null &&
                key.permittedOperations().contains(operation);
    }

    public static void main(String[] args) {
        Instant now = Instant.parse("2026-11-28T00:00:00Z");
        var workload = new WorkloadIdentity(
                "orders-prod-service", "production",
                Set.of("tenant-a"),
                Set.of(Operation.ENCRYPT, Operation.DECRYPT)
        );
        var snapshot = new PolicySnapshot(
                "orders-key-policy-v2", now.plusSeconds(120));
        var active = new KeyRecord(
                "orders-dek-v3", 3, "orders-platform",
                "production", "tenant-a", "encrypt-order-pii",
                State.ACTIVE,
                Set.of(Operation.ENCRYPT, Operation.DECRYPT)
        );
        var revoked = new KeyRecord(
                "orders-dek-v2", 2, "orders-platform",
                "production", "tenant-a", "encrypt-order-pii",
                State.REVOKED,
                Set.of(Operation.ENCRYPT, Operation.DECRYPT)
        );

        System.out.println("Active key allowed: " +
                isAllowed(workload, active, snapshot, "tenant-a",
                        "encrypt-order-pii", Operation.ENCRYPT, now));
        System.out.println("Revoked key allowed: " +
                isAllowed(workload, revoked, snapshot, "tenant-a",
                        "encrypt-order-pii", Operation.ENCRYPT, now));
        System.out.println("Wrong tenant allowed: " +
                isAllowed(workload, active, snapshot, "tenant-b",
                        "encrypt-order-pii", Operation.DECRYPT, now));
    }
}
~~~

Expected output:

~~~text
Active key allowed: true
Revoked key allowed: false
Wrong tenant allowed: false
~~~

### 10.1. Security limitations of the example

1. **Data provenance:** If a client can alter KeyRecord to ACTIVE or spoof a production workload identity, the gate is meaningless; identities and registries must be authenticated.
2. **Business authorization:** Checking the tenant does not prove the end user may view a specific order. Record-level authorization is still required.
3. **Policy freshness:** An unexpired snapshot may still lag behind the **latest revocation event**; invalidation and/or a revocation epoch are required.
4. **KMS policy:** Even after the gate returns true, IAM/KMS/HSM must still validate the exact resource, operation, and encryption context.
5. **Race conditions:** A key can be revoked between the check and the KMS call; enforcement must exist at execution time, not only in Java.
6. **Recovery paths:** Data encrypted with a retired key may require Decrypt under a dedicated recovery workflow; never open all key states to general traffic.
7. **Owner metadata:** The `applicationOwnerId` field provides accountability and **does not grant permissions** to the calling principal.

## 11. Rotation: AO responsibilities before, during, and after key replacement

A rotation can disrupt an entire system if services fail to track exact key IDs/versions. The application owner must prepare a **runbook, dependency list, compatibility plan, and test criteria**.

### 11.1. Planned rotation runbook

1. **Reason and scope:** Scheduled rotation, usage limit, legacy algorithm, owner change, or security incident?
2. **Inventory:** v1/v2, wrapped DEKs, ciphertexts, signers, webhook consumers, JWKS caches, and backups.
3. **Prepare v2:** KMS/HSM provisions the new key, IAM and policies are reviewed, and key IDs/versions align.
4. **Deploy read/verify first:** Consumers can read/Verify the new version via trusted sources.
5. **Switch write/sign:** Encrypt/Sign/GenerateMac with v2 at a coordinated milestone.
6. **Migration:** Rewrap/re-encrypt where needed, preserve data integrity, and test restores.
7. **Observe:** Monitor Verify/Decrypt errors, v1 record counts, stale instances/caches, and unupdated partners.
8. **Stop v1 per policy:** Ensure no new transactions use v1; allow controlled historical access if needed.
9. **Retire/destroy when eligible:** Verify retention and backup/DR before deleting key material.

### 11.2. Emergency revocation differs from planned rotation

In planned rotation, receivers may accept both v1 and v2 during a controlled overlap window. **If v1 is compromised**, a long acceptance window for v1 permits forged webhooks/tokens or unauthorized decryption. The AO must coordinate with IR/Security to evaluate **terminating trust in v1 early** instead of mechanically following an overlap schedule.

### 11.3. Rollback must never resurrect an untrusted key

If the application has begun writing ciphertexts with v2 while an older release only reads v1, rolling back will fail. Deploy **read compatibility before switching writes**. If v1 is revoked, rollback must preserve the **denial policy against v1**, even if older code includes fallback logic.

## 12. Incident response: what does the application owner provide?

When key exposure is suspected, the application owner supports Incident Response with **dependency maps, isolation capabilities, and data protection scenarios**.

~~~mermaid
flowchart TD
    ALERT["Detect key exposure or KMS API abuse"] --> IR["IR triages and decides containment"]
    IR --> AO["AO provides inventory and owner contacts"]
    AO --> SCOPE["Identify key version, service, tenant,<br/>ciphertexts, tokens, backups, and time window"]
    SCOPE --> BLOCK["Block permissions and risky operations<br/>across IAM/KMS/application"]
    BLOCK --> NEW["Create new key, update permissions and metadata"]
    NEW --> MOVE["Rewrap, re-encrypt, update trust<br/>or reset passwords by key type"]
    MOVE --> TEST{"Negative tests, data integrity,<br/>and cache/DR all pass?"}
    TEST -->|"No"| SCOPE
    TEST -->|"Yes"| CLOSE["Approved retire/destroy<br/>Record audit and residual risk"]
~~~

### 12.1. Questions the AO must answer upon an alert

- Which key: **ID, version, type, purpose, algorithm, environment, owner**?
- Which data: **ciphertexts, wrapped DEKs, backups, tenants, tokens, signatures, messages**?
- Did the adversary likely obtain **raw keys**, only **abuse APIs**, or swap a **public verification key**?
- Which permissions must be blocked: Encrypt, Sign, GenerateMac, Unwrap, Export, policy-admin?
- Can new writes be halted while still protecting legitimate data recovery?
- Have KMS/clients/caches picked up the new state? Do **negative tests** prove the banned key is no longer accepted?
- Who must be notified: Data owner, partners, support teams, IR, or compliance?

### 12.2. Responses tailored by key type

| Incident | How AO must assist |
| --- | --- |
| **Plaintext DEK exposed** | Stop Encrypt with v1, identify ciphertexts, generate new DEK and plan re-encryption |
| **KEK/root key exposed** | Inventory wrapped DEKs/child keys, classify blast radius, and plan migration |
| **Private signing key exposed** | Block Sign, update certificates/JWKS, evaluate issued signatures and tokens |
| **MAC key exposed** | Rotate shared secrets across parties, stop accepting old key, check replay/transactions |
| **Pepper exposed** | Assess password hashes, migrate/reset, maintain proper password KDF |
| **KMS principal compromised** | Revoke IAM/sessions/grants, inspect API outputs; do not assume raw key was extracted |
| **GCM nonce reused** | Stop using affected DEK, identify ciphertexts, and fix nonce policy |

**Rotating a key cannot erase data an attacker already copied.** The AO must provide business impact analysis while IR, Security, and the Data owner handle notifications, legal obligations, and risk mitigation per their authority.

## 13. Handover, application decommissioning, and key destruction

When an application is transferred, merged, or decommissioned, the application owner must ensure **no orphaned keys remain and no valid data is lost due to premature key deletion**.

### 13.1. Ownership handover

1. Hand over **key inventory**, key IDs/versions, owners, KMS/HSM references, and dependency map.
2. Confirm the receiving team has permissions and runbooks for **rotation, certificate renewal, revocation, and incident response**.
3. Review IAM grants, service accounts, CI/CD secrets, and former staff access; revoke unneeded permissions.
4. Test backups/DR and Verify/Decrypt capability for historical data per retention.
5. Update on-call/escalation rosters, contacts, audit ownership, and exception records.
6. Reconcile against real KMS/IAM rather than only editing the owner field in documentation.

### 13.2. Prerequisites before destruction

The AO must hold evidence that:

- No remaining **ciphertexts or wrapped DEKs need to be read** with the key slated for destruction.
- No remaining **signatures, MAC tags, documents, or tokens** require verification under policy.
- The **Data owner** has cleared data retention and legal holds.
- Backups, DR, replicas, and secret caches have documented handling for remaining copies.
- Workloads and partners have cut over to new keys and old grants are revoked.
- Independent approval is completed per policy and KMS/HSM outcome is evidenced.

**Pending deletion does not mean destroyed.** If a key was ever exposed, destroying key material in KMS does not recall copies held by an adversary.

## 14. Environments, DR, and application availability requirements

The application owner must prevent dev/test/staging from becoming a backdoor into production:

- Use **separate DEKs/KEKs, HMAC keys, private signing keys, and peppers** across independent environments per policy.
- Never grant a test principal Decrypt permission on a prod KEK for testing convenience.
- If production data is needed in test, coordinate with the Data owner and Security to **anonymize/transform data and re-encrypt** under authorized target keys.
- Never trust environment, tenant, or key ID declared by an HTTP client for authorization decisions.
- DR serves production recovery and requires specially designed key access; it **is not a default entitlement for non-prod environments**.

### 14.1. KMS/HSM outage: never fall back to unsafe shortcuts

When KMS is unavailable:

1. **Fail closed** for operations that cannot verify encryption/verification or policy-compliant key usage.
2. Alert owners/on-call and collect error metrics by key ID/operation without exposing raw keys.
3. Use approved HA/DR; **never switch to plaintext, hardcode DEKs, or disable Verify/tag checks** just to keep the service running.
4. Verify key versions, IAM grants, and data after recovery.
5. Reconcile caches and aliases to avoid using revoked/compromised keys.

The application owner should set **availability and recovery objectives** at design time and test them periodically. A critical application should never first discover it lost decryption capability during a real KMS outage.

### 14.2. Metrics to monitor

| Metric | Why is it useful? |
| --- | --- |
| **Inventory coverage** | Percentage of key resources and wrapped DEKs with clear owner/purpose/version |
| **Excess permissions** | Overbroad or cross-environment IAM/KMS permissions needing remediation |
| **Key rotation age** | Keys approaching policy usage/time limits or overdue for rotation |
| **Legacy version usage** | Volume of old key calls post-cutover |
| **Decrypt/Verify failure rate** | Detects version mismatches, AAD errors, trust source issues, or integration bugs |
| **Revocation propagation lag** | Delay from decision until workloads/verifiers actually reject the key |
| **Unowned keys** | Existing keys lacking an accountable owner |
| **DR restore success** | Ability to restore valid data and permissions in backup environments |
| **Incident containment time** | Speed of halting key abuse |

## 15. Case study: Application owner of Payments Service

A Java microservices system includes:

- **Payments Service** encrypting payment tokens with AES-GCM and storing them in a database.
- **KMS** managing the production KEK, while DEKs are generated/unwrapped under envelope encryption.
- **Webhook Service** using HMAC to authenticate partner requests.
- **Identity Service** issuing JWTs signed by a private key inside an HSM.
- **Data owner** governing financial data retention periods.
- **OPS/SRE** operating multiple instances and a DR region.

### 15.1. During the design phase

The Payments application owner:

1. Coordinates with the Data owner to classify data and encryption scope.
2. Chooses per-tenant or grouped DEK model, IV/nonce policy, and AAD.
3. Requests KC/IAM to provision production KEKs and exact workload operations, isolated from staging.
4. Requires ciphertexts to store **key ID/version, IV, tag, and wrapped DEK** in a clear format.
5. Coordinates with Webhook Service to use **separate MAC keys per environment/partner** and validate timestamps/request IDs.
6. Ensures JWT verifiers use **trusted issuer/trust sources**, verifying signatures and business claims.
7. Establishes tests for KMS outages, key rotation, stale caches, nonce reuse, AAD mismatches, backup restores, and cross-tenant data.

### 15.2. During a KEK rotation

The KMS team proposes rotating production KEK v1 to v2. The application owner must check:

- Which wrapped DEKs and backups still depend on KEK v1?
- Can DEKs be safely **rewrapped** without re-encrypting payloads?
- Have all instances rolled out support for the new key ID/version?
- Are both new and old records readable post-rollout? Can DR restore from backups?
- Are any Unwrap calls still hitting the old KEK after retirement cutoff?

The AO **must not sign off on rotation simply because a KMS API reported creating the new key**; end-to-end test evidence and dependency reconciliation are required.

### 15.3. During a raw DEK exposure incident

A Payments Service crash dump containing raw DEK v1 is accessed without authorization. Response plan:

1. AO supplies key ID, tenants/ciphertexts, and usage window of v1 to Incident Response.
2. IR/Security coordinate containment; IAM/KMS and OPS stop new Encrypt calls using DEK v1.
3. DEV/OPS deploy a new DEK and **re-encrypt** affected data per approved plan.
4. AO/Data owner evaluate potentially read data and business impact.
5. Inspect backups, old ciphertexts, and DEK copies; **destroying DEK v1 in KMS does not retrieve copies already held by an attacker**.
6. Preserve incident evidence and fix the crash dump source or secret-handling flaw.

### 15.4. Acceptance test cases

| Test | Expected result |
| --- | --- |
| Dev workload attempts Decrypt with prod KEK | Denied by application policy and IAM/KMS |
| Client swaps tenant in request | Blocked by record-level authorization and AAD/context |
| AES-GCM tag or AAD tampered | Plaintext is never returned |
| Revoked principal attempts Sign/Unwrap | Denied at KMS/HSM with audit event |
| KEK rotation with retained data | Records decrypt accurately by key version |
| DEK v1 compromised | Stop new Encrypt, switch DEKs, and evaluate re-encryption |
| API verifier still caches revoked JWT signing key | Rejects untrusted tokens per policy |
| Restore old DR snapshot | Does not resurrect revoked grants or key states |
| Destroy key while retention data remains | Blocked by inventory/approval workflow |

## 16. Common anti-patterns

| Anti-pattern | Risk | Mitigation |
| --- | --- | --- |
| "We have KMS so we don't need an application owner." | No one owns key purpose, data scope, or rotation | Designate AO, key inventory, and runbooks |
| "AO must be allowed to do everything with keys." | Key leakage, privilege conflicts, accidental destruction | Separation of duties, least privilege, approvals |
| Listing owner in docs with no on-call | No one responds after hours | Primary owner and clear backup/escalation |
| Not knowing which ciphertexts depend on which key | Rotation or destruction causes data loss | Inventory and key ID/version inside ciphertexts |
| Sharing KEK across dev/test/prod | Non-prod incident impacts production | Separate key material, IAM, and environments |
| Exporting private keys from HSM to debug | Expands secret exposure scope | Use authorized Sign/Verify APIs and audits |
| Skipping authorization because KMS Decrypt succeeded | Cross-tenant/record data exposure | Enforce user/tenant/resource/action checks |
| Ignoring tag or signature errors under failure | Accepting tampered/forged content | Fail closed and test error paths |
| Storing ciphertexts without key ID/version | Unreadable after rotation | Clear envelope format and migration |
| Rotating KEK and assuming DEK was replaced | Old DEK and nonce budget remain unchanged | Distinguish rewrap from re-encrypt |
| Keeping a compromised key for compatibility | Adversaries keep exploiting the old key | Emergency revocation and disruption mitigation |
| Skipping monitoring because HSM key is non-exportable | Compromised app still calls Sign/Unwrap | IAM, authorization, and anomaly detection |
| Destroying keys immediately upon app shutdown | Loss of data and signatures under retention | Data owner approval, inventory, restore tests |
| Logging raw keys to investigate issues | Amplifies secret disclosure | Log key ID, actor, operation, result, incident ID |
| Never reconciling inventory with KMS/IAM | Orphan keys, stale grants, state drift | Periodic reconciliation, reviews, and auditing |

## 17. Checklist for application owners

Before application acceptance or during every security review, verify:

1. **Ownership:** Are AO, backup/on-call, key custodian, and escalation paths assigned?
2. **Data:** Has the Data owner defined classification, purpose, retention, and recovery obligations?
3. **Purpose:** Does each key have explicit key usage and algorithm, avoiding cross-purpose secret reuse?
4. **Inventory:** Are key ID/version, environment, tenant, owner, KMS reference, state, and dependency map recorded?
5. **Generation:** Are keys generated by CSPRNG/KMS/HSM without weak RNGs or hardcoding?
6. **Storage:** Are raw keys/private keys/peppers absent from Git, logs, container images, and unprotected backups?
7. **Permissions:** Do workloads hold only needed permissions, with usage, administration, export, and destruction separated?
8. **Data access:** Is authorization enforced by user/tenant/record and AEAD tag/signature verified before using data?
9. **Crypto parameters:** Are nonces/IVs, AAD, KDFs, security strength, and canonicalization applied properly?
10. **Rotation:** Are runbooks, old/new version compatibility, migration, and safe rollbacks in place?
11. **Revocation:** Can compromised keys be blocked/distrusted across KMS, app, PKI/JWKS, and caches?
12. **Incidents:** Are inventory, blast radius, IR contacts, and negative tests ready to prove containment?
13. **Availability:** Are KMS/HSM outages, backup restores, and DR tested?
14. **Destruction:** Prior to deletion, are ciphertexts, wrapped DEKs, historical signatures, retention, and copies addressed?
15. **Auditing:** Are key ID/version, principal, operation, result, and policy changes logged without raw secrets?
16. **Reviews:** Is there a cadence to reconcile key grants, orphan keys, crypto exceptions, and policy edits?
17. **Handover:** Upon owner changes or app retirement, are permissions, keys, and obligations transferred or revoked?

## 18. Key takeaways

- **The application owner is accountable for the application's key management**, yet does not automatically have permission to export or use all key material.
- **Data owners, Security, KMS/HSM administrators, IAM, DEV, OPS, and IR** hold distinct authorities. **RACI, least privilege, dual control, and separation of duties** keep boundaries sharp.
- **Key inventory** underpins tracking keys and dependent data across the full lifecycle; without key ID/version, owner, purpose, environment, and dependency maps, changes become unsafe.
- **KMS/HSM protect key material and enforce permissions**, yet the application must still perform **business authorization, AAD, tag/signature verification, and replay protection where needed**.
- **Rewrap is not re-encrypt.** When a raw DEK is exposed, rotating only the KEK does not restore confidentiality to old ciphertexts.
- **Rotation, revocation, and destruction** must be verified at enforcement points and across backups/DR; flipping a state label in a registry is never enough.
- **Ownership accountability requires runbooks, testing, auditing, and evidence**, even when applications change teams or shut down.

Three questions every **application owner** must be able to answer: **"Which keys does the application depend on?", "Who has permission to use and change them?", and "If a key is exposed, must be replaced, or is destroyed, can we prove valid data remains protected and the system recovers safely?"** Only when answered with inventory, policy, and real test results does ownership become an effective security control.
