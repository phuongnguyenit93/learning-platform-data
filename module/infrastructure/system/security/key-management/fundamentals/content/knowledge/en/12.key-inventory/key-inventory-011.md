# Environment in Key Inventory — Managing Keys by Deployment Environment

## 1. What Is Environment in a Key Inventory?

In a **key inventory**, **Environment** identifies the **operational environment or deployment boundary in which a key is created, managed, and permitted to operate**. Common values include **development (dev)**, **test**, **staging/pre-production**, **production (prod)**, and **disaster recovery (DR)**. This is far more than a reporting tag: environment dictates **who may use a key, which data it encrypts, which KMS/HSM policies govern it, where it is backed up, and when it rotates or gets destroyed**.

For example, a Java application uses two AES-256 keys to encrypt customer profiles:

- **DEK-PROD**: protects real customer records in production.
- **DEK-TEST**: protects synthetic test data in test.

Both keys share the same algorithm, bit length, and technical purpose, yet **they must never be treated as interchangeable**. If a test service holds permission to decrypt production data, or a production DB copy wrapped with production keys lands in test, a weakness in test becomes a backdoor to live customer data.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, Environment is inventoried alongside **key ID/version, algorithm, purpose, owner, deployment region, access permissions, state, and DEK/KEK dependencies**. Governing it properly protects keys across the **create, provision, store, use, rotate, revoke, and destroy** lifecycle, integrating symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, and auditing.

> **Principle:** **Environment is an enforceable security boundary**, not just a string like `"prod"` or `"test"` in a database. Environment labels guide inventory and policy decisions; **workload identities, IAM/KMS rules, infrastructure segmentation, and data flows** determine whether that boundary actually holds.

## 2. Common Environments and Protection Levels

| Environment | Purpose | Data / Keys to Use | Minimum Controls |
| --- | --- | --- | --- |
| **Local / Development** | Coding, debugging, unit tests | Synthetic data, dedicated dev-only keys | Never keep production keys in source code, laptops, or logs |
| **Test / QA** | Integration, regression, load testing | Synthetic or policy-compliant sanitized data; dedicated test keys | Isolate identities, KMS keys, secrets, and grants from prod |
| **Staging / Pre-production** | Pre-release validation mirroring prod | Similar topology, **not production data/keys by default** | Strict access control, bounded accounts, controlled data flows |
| **Production** | Live customer data and transactions | Production keys, live data | Least-privilege IAM, separation of duties, audit logging, rotation, DR, incident response |
| **Disaster Recovery (DR)** | Service recovery during regional/system outages | Only authorized replicas and recovery keys per design | Test replication/restore, recovery permissions, usability, failover gates |
| **Sandbox / Training** | Feature trials or training | Fake data, isolated short-lived keys | Zero links to production registries or broad grants |

These names are **illustrative conventions**, not universal enums standardized by all KMS vendors. Organizations may merge QA with test, split production by region, or define **regulated-prod** for strictly governed workloads.

**What never to do:** assume staging "mirrors production" so it may share the **same KEK/DEK**, or copy raw production databases to test just for convenience.

### 2.1. Environment Is Not the Sole Sensitivity Indicator

Production systems hold both public and restricted data. Conversely, a specialized test environment might require high controls if authorized to process scoped real data. Thus, **environment does not replace data classification**.

For instance:

~~~text
environment = production
dataClassification = confidential
tenant = tenant-a
region = primary-region
purpose = encrypt-customer-profile
~~~

conveys a vastly more precise scope than `environment = production` alone.

## 3. Environment Differs from Region, Account, Tenant, and Key Purpose

A common inventory mistake is cramming unrelated attributes into `environment`.

| Attribute | Question Answered | Example |
| --- | --- | --- |
| **Environment** | Which SDLC / operational tier owns the key? | `production` |
| **Cloud account / project / subscription** | Which infrastructure administrative boundary holds the resource? | `prod-security-account` |
| **Region / locality** | Where logically do the key or KMS services operate? | `primary-region` |
| **Tenant / business domain** | Which customer or business domain relies on the key? | `tenant-a`, `billing` |
| **Key purpose / usage** | What operations may the key execute? | `encrypt`, `wrap`, `sign`, `verify` |
| **Key type / algorithm** | Which material and cryptographic primitive apply? | `AES-256`, `RSA-PSS`, `HMAC-SHA-256` |
| **Lifecycle state** | Is it currently usable? | `active`, `retired`, `compromised` |
| **Owner** | Who owns policy, rotation, and incident response? | `payments-platform` |

**You cannot infer region from environment:** production spans multiple regions. **You cannot infer tenant from environment:** production serves multiple tenants. And a `production` key is not automatically allowed to perform Encrypt, Decrypt, Sign, and GenerateMac all at once.

### 3.1. Why Standardize Environment Identifiers?

If one team writes `prod`, another `production`, and a third `live`, reports drop keys silently. When designing key inventory:

1. Define a **canonical environment enum** and map legacy names onto it.
2. Designate an **authoritative source** per workload: infrastructure account, namespace, deployment identity, or governed config.
3. Restrict who may **modify a key record's environment**.
4. Bind **environment to actual key IDs/versions**, rather than guessing from alias strings.
5. Audit environment changes as **security events** so users cannot relabel records to bypass policy.

You don't have to pack every attribute into the key's name; structured, consistent inventory fields beat free-form naming conventions.

## 4. What to Persist for Environment in a Key Inventory

Records must serve both human operators and automated policy gates. This structure is **illustrative**, not a mandatory vendor schema:

~~~json
{
  "keyId": "profile-dek-2026-11-v2",
  "keyVersion": 2,
  "environment": "production",
  "cloudAccount": "prod-security-account",
  "region": "primary-region",
  "tenantScope": "tenant-a",
  "owner": "customer-data-platform",
  "keyType": "symmetric",
  "algorithm": "AES-256-GCM",
  "keyPurpose": "encrypt-customer-profile",
  "lifecycleState": "active",
  "kmsKeyReference": "approved-kms-key-reference",
  "parentKeyId": "profile-kek-prod-v3",
  "dataClassification": "confidential",
  "createdAt": "2026-11-01T00:00:00Z",
  "lastReviewedAt": "2026-11-20T00:00:00Z",
  "rotationPolicyId": "customer-profile-dek-policy-v2",
  "auditOwner": "security-platform"
}
~~~

In many architectures, apps **neither create nor see a dedicated KMS object per DEK**. DEKs are generated ephemerally and saved as **wrapped DEKs** next to ciphertexts. Here `keyId`, `parentKeyId`, and inventory metadata serve as purposefully designed **logical identifiers**, not necessarily directly queryable KMS resource IDs.

### 4.1. Which Fields Must Be Trusted?

- `environment`, `tenantScope`, `keyPurpose`, and `lifecycleState` must originate from **access-controlled registries/configs**, never blindly trusted from client requests.
- `kmsKeyReference` must identify the exact **resource and environment**. Aliases shift targets and cannot prove key-material identity during forensics.
- `parentKeyId` and wrapping links calculate **blast radius** if a KEK/root key leaks or awaits destruction.
- `lastReviewedAt`, `owner`, and `rotationPolicyId` expose **orphan keys**—keys still lingering with no accountable owner.
- Though non-secret, metadata **exposes system topology** and requires access control, integrity protection, and retention rules.

**Never store raw DEKs, KEKs, private signing keys, MAC keys, or peppers inside the inventory.** Keep **references, attributes, policies, and states** in inventory while KMS/HSM or secret stores hold key material.

### 4.2. Relationship Between Key ID, Key Version, and Environment

A key advances **versions** within the same environment on rotation. Moving raw material from test to prod **is never a valid rotation merely by relabeling environment**.

Treat the tuple:

~~~text
(environment, tenant/owner scope, purpose, key ID, key version)
~~~

as the basis for resolution and policy evaluation. Even if global **key IDs** embed parts of this tuple, access decisions must rely on verified resources and authenticated identities rather than string-parsing key names.

## 5. Security Boundaries Between Environments

Environment isolation typically relies on layered enforcement:

1. **Separate infrastructure accounts/projects:** place production and non-production in distinct administrative boundaries whenever feasible.
2. **Separate KMS/HSM key material:** never share DEKs, KEKs, HMAC keys, signing keys, or peppers across environments without explicit design and approval.
3. **Separate IAM/service identities:** test workloads must never hold default `Decrypt` or `Unwrap` access to production keys.
4. **Separate networks and secret distribution:** production credentials, tokens, KMS endpoints, and provisioning pipelines stay out of dev/test.
5. **Separate data copies:** production backups stay governed; using production-shaped data in test requires approved **sanitization/tokenization or re-encryption**.
6. **Separate policies and monitoring:** maintain dedicated audit trails and alerts for cross-environment access attempts.

~~~mermaid
flowchart TD
    subgraph DEV["Development / Test"]
        TAPP["Test application"]
        TKMS["KMS/test key policy"]
        TDATA["Test data + wrapped test DEK"]
        TAPP --> TKMS
        TAPP --> TDATA
    end
    subgraph PROD["Production"]
        PAPP["Production application"]
        PKMS["KMS/prod key policy"]
        PDATA["Real data + wrapped prod DEK"]
        PAPP --> PKMS
        PAPP --> PDATA
    end
    SEC["Identity/IAM + key inventory<br/>enforces boundary"]
    SEC --> TKMS
    SEC --> PKMS
    TAPP -.->|"Cross-env Decrypt: DENY"| PKMS
    TAPP -.->|"Cross-env data access: DENY"| PDATA
~~~

**This diagram states desired policy, not a guarantee that labels alone block access.** Actual isolation comes from IAM/KMS policies, network controls, resource policies, service identities, and data access checks.

### 5.1. Same Algorithm Does Not Mean Same Key

Both dev and prod may run **AES-256-GCM**, yet require **independent DEKs and KEKs**. Sharing an algorithm imposes zero requirement to share key material.

If non-prod accidentally loads a production ciphertext without production keys, decryption must fail cleanly rather than brute-forcing other keys until one succeeds.

### 5.2. Environment Policy Does Not Replace Authorization

A production workload holding KMS permissions on `prod-key` still may not read **every tenant's profile**. Verify at least:

- Does the workload match the environment and hold permission on the **KMS key resource**?
- Do key purpose and operation align (Encrypt, Decrypt, Sign, Wrap/Unwrap)?
- Is the caller/workflow authorized for that **tenant and record**?
- Does encryption context/AAD bind environment, tenant, or record ID appropriately?

Some KMSes authenticate **encryption context** like AAD or evaluate it in IAM conditions; context is **not secret**, and **cannot replace authorization** if copied blindly from unverified client inputs.

## 6. Environment and the DEK–KEK–Root Key Hierarchy

**Envelope encryption** protects data with DEKs and DEKs with KEKs. Ideal designs provision separate KEKs per environment, and—where risk warrants—per tenant or data domain.

~~~mermaid
flowchart TD
    CONTROL["Key inventory / policy control plane"]
    CONTROL --> PD["Environment: production"]
    CONTROL --> TD["Environment: test"]
    PD --> PKEK["Prod KEK in KMS/HSM"]
    TD --> TKEK["Test KEK in KMS/HSM"]
    PKEK --> PDEK1["Wrapped prod DEK: tenant A"]
    PKEK --> PDEK2["Wrapped prod DEK: tenant B"]
    TKEK --> TDEK["Wrapped test DEK"]
    PDEK1 --> PC1["Prod ciphertext A"]
    PDEK2 --> PC2["Prod ciphertext B"]
    TDEK --> TC["Test ciphertext"]
~~~

**Never assume a single enterprise-wide root key** or expect visibility into vendor-internal root hierarchies. Application inventories typically track **the key resources and relationships within organizational visibility**.

### 6.1. Never Move Data Across Environments by Copying Raw Ciphertexts

Copying production ciphertexts straight into test creates problems:

- Test **fails to decrypt** lacking prod KEK/DEK permissions—which is the intended safety behavior.
- If someone grants test access to prod KMS "to fix the error," the environment boundary shatters.
- Where real data is forbidden in test, copying even ciphertexts can violate data policy—especially if metadata or AAD carries sensitive attributes.

Proper cross-environment data movement follows a governed path: **approve extraction → sanitize/anonymize if needed → encrypt under target-environment keys → scope target permissions → verify**. Never equate `Decrypt` access with permission to copy data across boundaries.

### 6.2. Sharing DEKs Breaks Nonce and Lifecycle Controls

With **AES-GCM**, nonces/IVs must never repeat under one DEK. Sharing a DEK between dev and prod lets uncoordinated environments generate colliding nonces, causing catastrophic cryptographic failure even if each side thinks its own call volume is safe.

Separating DEKs per environment ensures:

- Contained blast radius when one environment is breached.
- Scoped nonce tracking and invocation limits.
- Independent rotation, retirement, or destruction per environment.
- Reduced secret exposure via non-prod debug logs or CI/CD runners.

## 7. Environment Across the Key Lifecycle

An effective key inventory records more than creation environment—it tracks **state, owner, and permitted operations per environment**.

| Stage | Environment-Specific Question | Control |
| --- | --- | --- |
| **Generation** | In which environment and from which RNG was the key generated? | Approved CSPRNG/KMS/HSM; independent material per policy |
| **Provisioning** | Which environment's workloads may receive/use the key? | Authenticated identity delivery; keep prod secrets out of test |
| **Storage** | In which accounts, regions, and backups do keys/metadata/wrapped keys sit? | Governed secret stores, KMS policies, replication, key versions |
| **Usage** | Are requests crossing environments, tenants, or purposes? | Fail closed, IAM, authorization, auditing |
| **Rotation** | Which environment owns the new key? Which versions protect legacy data? | Cut over workloads per environment; keep versions and migration plans |
| **Deactivation/Revocation** | In which environment was the key stopped, and have all nodes synced? | Policy sync, cache invalidation, KMS permissions |
| **Destruction** | Do dependencies linger in other environments or DR/backups? | Pre-destruction inventory and evidence preservation |
| **Incident response** | Could a dev key leak impact prod? | Trace material/credential sharing; bound blast radius |

### 7.1. Rotation Never Crosses Environments

When `prod-dek-v1` needs rotation, generate `prod-dek-v2` inside production and migrate data/routes per plan. Never substitute `test-dek-v2` simply because it was generated more recently.

**Changing a key record's `environment` tag from test to production does not produce independent key material.** If a key touched developer laptops, build caches, or debug logs, relabeling cannot erase prior copies.

### 7.2. Compromised State by Environment

If a test MAC key leaks:

- When **keys, permissions, and data are truly isolated**, impact remains confined to test.
- If the same MAC material also ran in prod, prod faces message-forgery risk.
- If a test service account held access to prod KMS, audit prod activity even if raw test keys differ from prod keys.

**Never look solely at environment tags** during incidents. Verify actual key material lineage, identities, grants, and audit logs.

### 7.3. Destroying Keys by Environment

Destroying a `staging` key should never break reading production ciphertexts—provided **keys and dependencies were genuinely separated**. Prior to destruction, inventory key versions, wrapped DEKs, backups, DR, shared accounts, and retention rules.

## 8. Is Disaster Recovery (DR) a Separate Environment?

Depending on architecture, **DR** can be an isolated operational environment or a failover region for production. Both models carry distinct security implications.

### 8.1. Model A — DR as Production Failover

Here, production data replicates to DR and must remain decryptable on failover. Organizations must:

1. Use KMS/HSM-supported **key replication or recovery mechanisms** rather than copying raw keys over ad-hoc channels.
2. Gate **DR workload permissions** to activate only under defined failover conditions.
3. Verify key IDs/regions, wrapped DEKs, and metadata so restores never select wrong keys.
4. Run authorized DR failover/restore drills, logging outcomes and temporary permission escalations.
5. Revoke elevated failover privileges promptly afterward per policy.

Under Model A, DR may legitimately **access production-protecting keys** as an explicitly architected, approved exception—**never an excuse for general non-prod environments to access prod keys**.

### 8.2. Model B — Independent DR / Restore Testing

A drill environment can use **sanitized or re-encrypted** copies under dedicated keys so live production data stays inaccessible. This works well when testing software or operational procedures rather than restoring verbatim production datasets.

**Never slap the label `dr` onto a workload to justify `Decrypt` on all prod keys.** Inventory must document **recovery targets, failover modes, owners, and conditional access windows**.

### 8.3. Restoring Backups Can Resurrect Old Keys

Restoring an older database or config snapshot can roll back key aliases, grants, or environment metadata to pre-rotation/pre-revocation states. If a key was compromised or destroyed, recovery orchestration must enforce **durable state/tombstone history** to avoid accidentally re-enabling untrusted keys.

A **versioned, timestamped** key inventory provides the baseline to reconcile state before and after restores.

## 9. Controlling Cross-Environment Key Usage

**Cross-environment key usage** occurs when a workload in Environment A tries to use a key belonging to Environment B. Almost all such attempts should fail; approved exceptions like DR failover or controlled migration require **explicit audited workflows**.

### 9.1. Preflight Checks Before Key Access

1. **Authenticate the workload** via verified service identity—never trust arbitrary client headers claiming environment.
2. **Fetch key metadata from a trusted inventory**, checking environment, owner, purpose, key state, region/account, and version.
3. **Evaluate scope:** which environment, tenant, and operations may this workload invoke?
4. **Match data:** in which environment and domain does the target ciphertext reside; are sanitization or re-encryption required?
5. **Enforce live KMS/HSM/IAM policies** prior to execution rather than relying solely on app code checks.
6. **Grant exceptions strictly from approved records** with explicit scope, time bounds, and audits—deny whenever evidence is lacking.

~~~mermaid
flowchart TD
    REQ["Workload requests Encrypt/Decrypt/Unwrap"] --> AUTH["Authenticate identity<br/>determine trusted environment"]
    AUTH --> LOOKUP["Look up key inventory<br/>key ID/version, env, owner, purpose"]
    LOOKUP --> CHECK{"Identity + env + tenant + purpose<br/>permitted and key active?"}
    CHECK -->|"No"| DENY["DENY + audit"]
    CHECK -->|"Yes"| KMS["IAM/KMS/HSM policy checks next"]
    KMS --> OPS["Execute permitted operation"]
    OPS --> LOG["Audit metadata; never log raw keys"]
    KMS -.->|"Denied"| DENY
~~~

### 9.2. Client Inputs You Must Never Trust

A payload such as:

~~~json
{
  "environment": "production",
  "tenant": "tenant-a",
  "keyId": "profile-dek-2026-11-v2",
  "operation": "decrypt"
}
~~~

**never grants authorization** simply because `"environment": "production"` appears in the JSON. Those fields are **untrusted request parameters** that must be verified against authenticated identity, resource permissions, KMS policies, and data ownership. In particular, never let clients pass an arbitrary **key ARN/resource** straight through a broad-privilege service account to KMS.

## 10. Java: Enforcing Environment Using Trusted Metadata

This Java 17 snippet models a **policy gate** preceding key operations. It demonstrates:

- Separating **authenticated workload environment** from **key resource environment**.
- Validating **key state, purpose, and tenant** alongside environment.
- **Denying cross-environment access** by default.
- Requiring dedicated approved workflows for DR/migration without **silent fallbacks**.

~~~java
import java.util.Objects;
import java.util.Set;

public final class KeyEnvironmentPolicyDemo {
    enum Environment {
        DEVELOPMENT, TEST, STAGING, PRODUCTION, DR
    }

    enum Operation {
        ENCRYPT, DECRYPT, WRAP, UNWRAP, SIGN, VERIFY, GENERATE_MAC
    }

    enum State {
        ACTIVE, DEACTIVATED, SUSPENDED, COMPROMISED, DESTROYED
    }

    record WorkloadIdentity(
            String principalId,
            Environment trustedEnvironment,
            Set<String> permittedTenants,
            Set<Operation> permittedOperations
    ) {}

    record KeyRecord(
            String keyId,
            int version,
            Environment environment,
            String tenantScope,
            State state,
            Set<Operation> permittedPurposes
    ) {}

    static boolean allow(
            WorkloadIdentity workload,
            KeyRecord key,
            String requestedTenant,
            Operation operation
    ) {
        if (workload == null || key == null || operation == null ||
                requestedTenant == null) {
            return false;
        }
        if (workload.principalId() == null ||
                workload.principalId().isBlank()) {
            return false;
        }
        if (workload.trustedEnvironment() == null ||
                key.environment() == null ||
                workload.trustedEnvironment() != key.environment()) {
            return false; // Cross-environment access denied by default.
        }
        if (key.version() <= 0 || key.keyId() == null ||
                key.keyId().isBlank() || key.state() != State.ACTIVE) {
            return false;
        }
        if (!Objects.equals(key.tenantScope(), requestedTenant) ||
                !workload.permittedTenants().contains(requestedTenant)) {
            return false;
        }
        return workload.permittedOperations().contains(operation) &&
                key.permittedPurposes().contains(operation);
    }

    public static void main(String[] args) {
        WorkloadIdentity testService = new WorkloadIdentity(
                "orders-test-svc",
                Environment.TEST,
                Set.of("tenant-a"),
                Set.of(Operation.ENCRYPT, Operation.DECRYPT)
        );

        KeyRecord testKey = new KeyRecord(
                "orders-test-v1", 1, Environment.TEST, "tenant-a",
                State.ACTIVE,
                Set.of(Operation.ENCRYPT, Operation.DECRYPT)
        );

        KeyRecord prodKey = new KeyRecord(
                "orders-prod-v2", 2, Environment.PRODUCTION, "tenant-a",
                State.ACTIVE,
                Set.of(Operation.ENCRYPT, Operation.DECRYPT)
        );

        System.out.println("Test key access: " +
                allow(testService, testKey, "tenant-a", Operation.DECRYPT));
        System.out.println("Prod key from test service: " +
                allow(testService, prodKey, "tenant-a", Operation.DECRYPT));
    }
}
~~~

**Expected output:**

~~~text
Test key access: true
Prod key from test service: false
~~~

### 10.1. Defense in Depth—This Does Not Replace IAM/KMS

This check holds only if `WorkloadIdentity.trustedEnvironment` comes from an **authenticated identity provider** and `KeyRecord` comes from an integrity-protected inventory. If a client can forge either object, the gate provides zero protection.

Production requires:

1. **IAM/KMS resource policies** pinned to exact key ARNs/resources, never relying solely on string comparisons of environment names.
2. User and **record-level authorization** in the application—a production workload still must not read every tenant's data.
3. **Encryption context/AAD** binding environment, tenant, purpose, or record ID where appropriate, populated from verified context (context is non-secret).
4. Validating key versions and crypto suites so clients cannot **downgrade algorithms** or swap key resources outside policy.
5. Separate approved, time-bound, audited workflows for **DR/cross-environment migrations**—never relaxing `allow` into "all DR reads all prod."
6. Safe inventory sync/caching so **revoked/compromised** keys do not remain trusted in stale caches beyond policy limits.

**Never log raw keys, plaintext, secret tokens, or credentials** alongside policy verdicts; log only safe metadata (key ID, environment, principal, operation, tenant, denial reason).

## 11. Inventory and Auditing: Detecting Environment Violations

Standardized Environment metadata unlocks automated detections:

| Signal / Condition | Potential Risk | Action |
| --- | --- | --- |
| Test workload invokes **Decrypt** on prod key | Broken environment boundary or stolen credentials | Block, alert, audit IAM and request origin |
| Key lacks environment tag/field | Unknown policy/owner or legacy migration artifact | Queue for classification; restrict usage pending review |
| Environment tag conflicts with account/owner | Corrupt metadata, tampered tags, or unapproved move | Verify authoritative sources; never trust tags blindly |
| Prod DEK found inside test secret manager | Material leak or misprovisioning | Isolate, assess compromise, rotate keys if needed |
| Prod DB restored into test with prod wrapped DEKs | Invites cross-env grants or real-data exposure | Block, enforce data policy, re-encrypt/sanitize |
| Staging key active after project deletion | Orphan key, lingering secrets and costs | Verify owner/retention; rotate/retire/destroy properly |
| DR principal holds year-round Unwrap on all keys | Excessive blast radius | Narrow scope; enforce failover activation gates and reviews |
| Inventory says active while KMS says disabled | State drift risking outages or blind spots | Reconcile inventory with KMS APIs and audits |

### 11.1. Reconciling Inventory Against Live Infrastructure

Never rely solely on **self-declared records**. Periodically reconcile authorized scopes against **KMS/HSM resources, secret managers, certificate inventories, IAM policies, and deployment metadata**.

Reconciliation surfaces:

- **Abandoned keys** lacking active owners.
- Keys with **missing or conflicting environments**.
- Keys still called after entering **retired/deactivated** state.
- Unapproved cross-environment grants lacking change tickets.
- Wrapped DEKs/ciphertexts still pointing at keys slated for destruction.

**Never scan or export raw key material to populate inventory.** Rely on metadata APIs, controlled logs, references, and dependency links.

### 11.2. Useful Audit Fields

A key-usage audit event should capture:

~~~text
time
principalId / workloadIdentity
workloadEnvironment (authenticated source)
keyId + keyVersion + keyEnvironment
operation (Encrypt/Decrypt/Sign/Unwrap/...)
tenantScope / dataDomain
policyDecision (allow/deny)
kmsResult / incidentOrChangeId
~~~

You never need to log ciphertexts, raw DEKs, private keys, or plaintext to spot a test workload calling a production key.

### 11.3. Review Status and Cadence

For production keys, inventory should record **when the owner last attested environment and scope**, not only `createdAt`. Recurring reviews target **overly broad permissions, legacy key versions, orphan keys, and cross-environment access paths**.

## 12. Critical Deployment Scenarios

### 12.1. Copying Production Databases to Staging

**Scenario:** Engineering wants realistic test data. The DB holds ciphertexts encrypted with production DEKs and metadata pointing to production KEKs.

**Wrong fix:** Granting the staging service account `kms:Decrypt` on production KEKs to unblock testing quickly.

**Proper approach:** Determine first whether real data is even permitted. If test data is needed, extract through governed pipelines to **sanitize/tokenize per policy**, then **re-encrypt under dedicated staging DEKs/KEKs**. Never move prod keys or prod grants into staging. Even rare regulated debugging needing real data requires strict dedicated boundaries and approvals, never standard staging.

### 12.2. Reusing Webhook HMAC Keys Across Test and Prod

**Scenario:** A partner sends both test and prod webhooks, and the app shares one MAC key for simplicity.

**Risk:** If the test key leaks via logs or debugging tools, attackers can forge valid MAC tags accepted in production unless protocols and permissions strictly separate environments.

**Better design:** Provision **separate MAC keys per environment** with distinct key IDs and endpoints, authenticate context fields, enforce anti-replay, scope permissions, and rotate independently.

### 12.3. Code-Signing Keys in CI/CD

**Scenario:** An experimental build pipeline receives permission to call the **production private code-signing key** for debug artifacts.

**Risk:** Lower-trust runners or pipelines can sign arbitrary artifacts that verify as production-trusted. Even when the signing key is non-exportable inside an HSM, **Sign API abuse** remains a critical hazard.

**Better design:** Separate **test signing keys** from **production signing keys**, lock production signing behind hardened release pipelines with provenance/approval checks, and govern verification keys and trust policies per environment.

### 12.4. Production Failover to DR

**Scenario:** The primary region goes down and encrypted data must restore in DR.

**Design:** Inventory must pinpoint **exact keys and versions needed for recovery**, supported KMS/HSM replication, DR permission scopes, failover triggers, and post-incident privilege revocation—never relying on raw keys accidentally lingering in unmanaged backup files.

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `env=prod` as a decorative label | Dev workloads still reach prod keys | Enforce IAM/KMS, identities, and data boundaries |
| Sharing one DEK or KEK across dev, test, and prod | Non-prod breach compromises prod; blocked independent rotation | Provision independent key material per environment |
| Trusting client-supplied `environment` | Callers claim prod to bypass gates | Derive environment from authenticated workload identity |
| Resolving keys via alias instead of ID/version | Alias shifts target; audits track wrong material | Inventory key IDs/versions and authoritative sources |
| Conflating environment with tenant or region | Misallocated access or incomplete reports | Track fields and policies independently |
| Copying prod ciphertexts to test and granting prod Decrypt | Data exposure and broken trust boundaries | Sanitize/re-encrypt with approved data transfer flows |
| Sharing MAC or signing keys across environments | Webhook or release artifact forgery in prod | Dedicated keys, purposes, and Sign/Verify controls |
| Flagging prod keys in DR as errors | Blocks legitimate disaster recovery | Model DR explicitly: authorized prod failover vs. isolated test restore |
| Letting DR decrypt all prod keys permanently | Excess blast radius and hard forensics | Scope by key, role, failover condition, and time window |
| Editing environment tag instead of rotating | Reuses old material and leaves copies exposed | Rotate material/versions per policy |
| Checking AES-GCM usage only per app instance | Misses global nonce budget across shared DEK | Track cumulative usage across the key's entire scope |
| Deleting non-prod keys without checking backups/DR | Breaks restores or leaves orphaned copies | Dependency inventory and pre-destruction checks |
| Backup restore reviving compromised keys | System accepts untrusted keys again | Maintain durable tombstones/state and reconcile post-restore |
| Storing raw keys in inventory | Turns inventory into a single breach target | Keep metadata/references only; protect keys in KMS/HSM |
| Neglecting orphan key reviews | Stale keys linger past lifetimes without owners | Reconcile, assign owners, retire/destroy per policy |

## 14. Checklist for Auditing Environment in Key Inventory

Before considering your inventory complete, confirm:

1. **Definitions:** Which canonical environment values exist? Are legacy names mapped cleanly?
2. **Source of truth:** Does key environment come from KMS resource/account boundaries or an editable tag? Who can alter it?
3. **Identity:** Is workload environment derived from authenticated deployment identity rather than request inputs?
4. **Isolation:** Do dev/test/staging/prod maintain separate key material, identities, and secret distribution?
5. **Scope:** Does inventory record tenant, account, region, purpose, owner, algorithm, key ID, and version separately from environment?
6. **Permissions:** Do IAM/KMS/HSM actively deny cross-env `Decrypt`, `Unwrap`, `Sign`, and `GenerateMac` outside approved exceptions?
7. **Encryption:** Do DEKs/KEKs, key IDs, and AAD/encryption context enforce environment boundaries where appropriate?
8. **Data flows:** Are exports/restores from production to non-prod governed with sanitization and re-encryption?
9. **DR:** Is production failover clearly separated from isolated test restores, with tested failover gates and access reviews?
10. **Lifecycle:** Are rotation, revocation, compromise states, and destruction executed cleanly per environment and version?
11. **Backups:** Are wrapped key replicas, KMS/HSM regions, and restore targets inventoried?
12. **Auditing:** Do logs record workload environment, key environment, key ID/version, operation, tenant, and verdicts without raw keys?
13. **Reconciliation:** Can automation detect keys missing environment, placed in wrong accounts, lacking owners, or holding unapproved grants?
14. **Testing:** Have you tested test workloads calling prod keys, disabled keys, tampered metadata, shifted aliases, and legacy backup restores?
15. **Incidents:** When a non-prod key leaks, can you prove material/permission independence from prod or rapidly isolate blast radius?

## 15. Takeaways

- **Environment in key inventory** defines a key's deployment boundary: dev, test, staging, production, or DR—serving **security governance and policy**, not passive reporting.
- **Environment differs from region, cloud account, tenant, data classification, and purpose.** A solid record keeps these attributes distinct.
- **Environment labels never block access by themselves.** Enforce isolation via workload identity, IAM, KMS/HSM policies, business authorization, and auditing.
- **Never share DEKs, KEKs, MACs, private signing keys, or peppers between prod and non-prod** without explicitly reviewed and approved designs. Separation shrinks blast radius and enables safe rotation and crypto-erasure.
- **Envelope encryption, key IDs/versions, AAD, and encryption context** bind context cleanly without replacing key or data authorization.
- **DR must be modeled explicitly:** production recovery may require authorized key recovery paths, which never grants staging/test access to production keys.
- **Inventory must reconcile continuously against live infrastructure** across creation, provisioning, storage, usage, rotation, revocation, and destruction.

Whenever an inventory key displays **Environment = production**, ask: **"Who attested this label?", "Do KMS/IAM actively stop other environments from calling it?", and "If this key leaks, rotates, or gets destroyed, which datasets and environments are impacted?"** Answering those three questions turns Environment into an active pillar of secure key management.
