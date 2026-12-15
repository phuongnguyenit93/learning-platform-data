# Services Using Keys

## 1. What Does "Service Using a Key" Mean?

In a **Key inventory**, **Services using keys** identifies **which services, workloads, or system components depend on a given key or key version**, for which cryptographic operations, under which identity and permissions, in which environment, and to protect which resources.

For example, the key `invoice-kek/prod:v4` may be used by:

- `invoice-writer` calling KMS to **wrap DEKs** for new invoices.
- `invoice-reader` calling KMS to **unwrap DEKs** when reading invoices.
- `billing-backup-restore` decrypting authorized backups during recovery.
- A legacy batch job reading invoices encrypted under earlier key versions.

If the inventory records only `owner: billing-team`, you **cannot conclude** that only one service uses the key, nor determine which components will break if an older version is disabled.

"Services using keys" must therefore be modeled as a **verifiable many-to-many relationship**, rather than a single descriptive text field:

\[
\text{Service} \longleftrightarrow \text{Key Version}
\]

This relationship also requires context: **operations (`Encrypt`, `Decrypt`, `Sign`, `Verify`, `Wrap`, `Unwrap`, `GenerateMac`, `Decapsulate`, etc.), purpose, IAM principal, tenant, environment, data dependencies, and lifecycle state**.

This lesson belongs to the **Key inventory** chapter of the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module. To govern keys securely from **create → provision → store → use → rotate → revoke → destroy**, an organization must tie service key usage to symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing.

**Expected outcome:** given any key, you can answer "which services break if this key is revoked or destroyed?"; given any service, you can answer "which keys can this service access and with what privileges?" Both questions are vital during incidents.

After this lesson, you will be able to:

1. Distinguish **service owner**, **key owner**, **key consumer**, **IAM principal**, and **cryptographic operator**.
2. Model **service ↔ key version ↔ operations ↔ data dependencies**.
3. Capture evidence states **declared, configured, observed** rather than guessing from service names.
4. Design inventories supporting **least privilege**, separation of duties, and cross-tenant/cross-environment detection.
5. Distinguish services using **DEKs/KEKs, HMAC keys, signing keys, public verification keys, and private decapsulation keys**.
6. Analyze **blast radius**, rotation, revocation, compromised workloads, and retirement before reaching `Destroyed`.
7. Build inventory tables, audit queries, and a Java 17 **policy guard** preceding KMS calls.
8. Construct audit checklists and test suites for governing keys across microservice architectures.

## 2. Separate Who Owns a Key from Who Uses a Key

Multiple entities interact with a single key:

| Concept | Role | Example |
| --- | --- | --- |
| **Key owner** | Accountable for policy, cryptoperiod, and lifecycle decisions | `security-platform` |
| **Service owner** | Operates the service and maintains its code/config | `billing-team` |
| **Consuming service** | Component actively depending on the key for a task | `invoice-reader` |
| **Workload identity / principal** | Authenticated identity calling KMS/HSM or reading secrets | `principal:billing-prod-invoice-reader` |
| **Cryptographic operator** | Component executing the operation (KMS, HSM, sidecar, or in-process library) | `kms-adapter` |
| **Data owner** | Governs data access, retention, and deletion rules | `finance-data-owner` |
| **Verifier** | Component verifying signatures/MACs or data integrity | `api-gateway`, `jwt-verifier` |

**One service name does not always map to one principal:** a single service can run across prod and staging, multiple regions, accounts, or tenants with distinct IAM identities. Conversely, sharing one principal across multiple services blurs accountability and widens blast radius upon compromise.

Example:

```text
Key owner          : platform-security
Key resource       : billing/invoice-kek
Key version        : v4
Key purpose        : wrap/unwrap invoice DEK
Service owner      : billing-team
Consuming service  : invoice-reader
Workload principal : principal://prod/billing/invoice-reader
Allowed operation  : UnwrapKey (scoped strictly to authorized data)
Environment        : production
Tenant scope       : billing-tenant-01
```

Storing merely `service: billing-api` omits granular operations, actual principals, key versions, and dependency paths—a classic sign of an **incomplete inventory** during audits.

### 2.1. "Using a Key" Can Be Direct or Indirect

Services consume keys in several ways:

- **Direct KMS/HSM calls:** `payments-api` calls `Encrypt` or `Sign` using its IAM identity.
- **Via crypto gateway/broker:** `billing-api` calls `crypto-service`, which calls KMS on its behalf.
- **In-process usage:** app holds secrets fetched from a secret manager, file, memory, or keystore.
- **Public-key verification:** `resource-server` verifies via JWKS public keys, **neither calling KMS nor holding private keys**.
- **Indirect via SDK/sidecar:** app passes payloads through an embedded library or sidecar.
- **Historical data dependency:** an infrequently run service still needs old key versions for backup restores or dead-letter queues.

Record both the **business service** and the **cryptographic executor**. If KMS logs show only `crypto-service`, you cannot tell whether traffic originated from `billing-api` or `risk-worker`.

### 2.2. Separate Two Distinct Relationship Types

1. **Can-use (authorized/configured):** a service or principal *holds permission* to use the key.
2. **Did-use (observed):** logs or telemetry show the service/principal *actually used* the key at a point in time.

An IAM grant can sit unused for years. Conversely, observed log events prove past calls, yet **do not prove other permissions were denied** or that data dependencies ended.

Reconcile **configured grants**, **observed behavior**, and **data dependencies**—never rely solely on `lastUsedAt` or static config files.

## 3. Modeling Service – Key – Operation – Data

A complete inventory link spans four dimensions:

- **Service identity:** caller, owning team, environment, tenant.
- **Key identity:** key resource, **version**, algorithm, purpose, state.
- **Operation:** permitted calls, access path, time bounds.
- **Protected resource:** data, ciphertexts, tokens, contracts, or sessions tied to the key.

```mermaid
flowchart LR
    S1["invoice-writer"] -->|"Wrap DEK"| K["invoice-kek / v4"]
    S2["invoice-reader"] -->|"Unwrap DEK"| K
    S3["backup-restore"] -->|"Unwrap backup data"| K
    K -->|"Protects"| D1["Wrapped DEKs / new invoices"]
    K -->|"Protects"| D2["Wrapped DEKs / historical invoices"]
    K -->|"Dependencies"| D3["Snapshots & DR"]
    I["IAM / trusted policy"] -.-> S1
    I -.-> S2
    I -.-> S3
```

**Multiple services using the same key rarely need identical permissions.** An invoice writer needs `Wrap` without broad `Unwrap`; a reader needs `Unwrap` without key-policy administration.

### 3.1. Service → Key and Key → Service Answer Different Questions

**Starting from a service:**

- Which keys can it access?
- Does it hold overly broad `Decrypt`/`Sign` permissions?
- Is it calling deprecated keys or disallowed algorithms?
- Does it hold plaintext secrets in memory?

**Starting from a key/version:**

- Who holds permissions? Who actually called it recently?
- Which services still decrypt/verify historical records?
- Which tenants or datasets are exposed if the key leaks?
- Which components must update before rotating, revoking, or destroying?

Inventories must support **bidirectional lookups**, not just a flat column of service names.

### 3.2. Do Not Equate Key Access with Business Authorization

Even if KMS lets an identity call `Decrypt` on a KEK, that **does not authorize** the service to expose every invoice protected by that KEK. Systems must verify **tenant, account, object, and purpose permissions** prior to returning decrypted results.

A crypto gateway holding broad KMS grants easily becomes a **confused deputy**: accepting a request from Service A and using its gateway role to decrypt Service/Tenant B's data. Bind caller identity, resource owner, key version, encryption context/AAD, and authorization at enforcement.

## 4. Essential Fields for Service-Key Relationships

Model this relationship as an explicit **binding/access edge** between service and key/version rather than packing strings into a single text column.

| Group | Illustrative Fields | Purpose |
| --- | --- | --- |
| **Service** | `serviceId`, `serviceOwner`, `environment`, `region`, `tenantScope` | Identify workload and business boundary. |
| **Identity** | `principalId`, `roleRef`, `authMethod` | Identify exact caller calling KMS/HSM or secret manager. |
| **Key** | `keyId`, `keyVersion`, `keyType`, `algorithm`, `keyPurpose` | Prevent mismatched resources, versions, or key types. |
| **Operations** | `allowedOperations`, `requiredOperations`, `accessPath` | Scope by Encrypt/Decrypt/Sign/Verify/Wrap/Unwrap/MAC/Decapsulate. |
| **Constraints** | `resourceScope`, `tenantBinding`, `encryptionContextPolicy` | Block cross-tenant and out-of-purpose usage. |
| **Lifecycle** | `bindingStatus`, `approvedAt`, `reviewBy`, `expiresAt` | Prune stale grants and ensure periodic owner reviews. |
| **Observation** | `lastObservedAt`, `firstObservedAt`, `observationSource` | Separate declared grants from actual observed calls. |
| **Dependencies** | `dataInventoryRef`, `backupRef`, `consumerRef` | Scope rotation and destruction impact. |
| **Evidence** | `approvalRef`, `policyVersion`, `evidenceRef` | Support audits and drift detection. |

**Key inventory must never store raw private keys, DEKs/KEKs, MAC secrets, passwords, session tokens, or plaintext.** Store **metadata and references** under role-appropriate read controls—remembering even key–service graphs reveal valuable targets to attackers.

### 4.1. Sample Key Record and Service Bindings

Illustrative YAML **design example** (not a vendor-specific KMS schema):

```yaml
key:
  keyId: billing/prod/invoice-kek
  version: v4
  keyType: symmetric
  algorithm: AES-256
  purpose: invoice-dek-wrapping
  providerRef: kms://prod/billing/invoice-kek/v4
  environment: production
  owner: security-platform
  state: ACTIVE_FOR_NEW_USE

serviceBindings:
  - serviceId: invoice-writer
    serviceOwner: billing-team
    principalId: principal://prod/billing/invoice-writer
    environment: production
    tenantScope: billing-tenant-01
    accessPath: direct-kms
    allowedOperations: [Wrap]
    bindingStatus: APPROVED
    approvalRef: IAM-2026-041
    lastObservedAt: "2026-11-27T09:15:00Z"
    observationSource: kms-audit
  - serviceId: invoice-reader
    serviceOwner: billing-team
    principalId: principal://prod/billing/invoice-reader
    environment: production
    tenantScope: billing-tenant-01
    accessPath: direct-kms
    allowedOperations: [Unwrap]
    bindingStatus: APPROVED
    approvalRef: IAM-2026-042
    lastObservedAt: "2026-11-27T09:16:00Z"
    observationSource: kms-audit
  - serviceId: billing-backup-restore
    serviceOwner: sre-backup
    principalId: principal://prod/backup/restore-job
    environment: production
    tenantScope: billing-tenant-01
    accessPath: restore-kms
    allowedOperations: [Unwrap]
    bindingStatus: CONDITIONAL
    approvalRef: DR-2026-019
    dataInventoryRef: backup-index-2026-11
    observationSource: approved-restore-test
```

**Mark a binding `APPROVED` only after verifying actual approval** from an authoritative system. Writing an `approvalRef` string in YAML proves nothing on its own.

### 4.2. Metadata Is Sensitive, Yet Distinct from Key Material

Record **key references, principals, operations, and timestamps**—never export private keys or invoke `GetSecretValue` merely to confirm service usage. Where evidence is inconclusive, assign `UNKNOWN` or `NEEDS_REVIEW`.

For services using **public verification keys**, record the trusted public-key source and issuer scope; never mark a verifier as holding `Sign` merely because it validates signatures.

## 5. How Services Use Keys in Practice

### 5.1. Symmetric Encryption and Envelope Encryption

Consider an invoicing system using **random DEKs** with AES-GCM for payloads and a KMS **KEK** wrapping DEKs:

```mermaid
sequenceDiagram
    participant W as invoice-writer
    participant K as KMS/HSM
    participant D as Invoice DB
    W->>W: Generate random DEK, AEAD encrypt invoice
    W->>K: Wrap DEK using authorized KEK
    K-->>W: Wrapped DEK + key reference/version
    W->>D: Store ciphertext, nonce, tag, wrapped DEK
    participant R as invoice-reader
    R->>D: Read envelope per business authorization
    D-->>R: Ciphertext + wrapped DEK + key version
    R->>K: Unwrap DEK with exact key/version
    K-->>R: DEK or service-mediated result
    R->>R: AEAD decrypt + verify tag/AAD
```

Track **at least both service relationships** (writer and reader) alongside **data dependencies**. If a crypto broker proxies calls to KMS, log **caller → crypto service → KMS principal** so upstream origins are never lost.

**Note:** Not every KMS names APIs `Wrap` and `Unwrap`; some expose `Encrypt`/`Decrypt` or `GenerateDataKey` endpoints. Inventory must capture **actual provider operations** mapped cleanly to business semantics.

### 5.2. Digital Signatures and Public Verification Keys

Suppose `auth-issuer` signs JWTs with an Ed25519 private key while `api-gateway` and `resource-service` verify via trusted JWKS public keys.

| Service | Key Material or Reference | Operation | Protection Focus |
| --- | --- | --- | --- |
| `auth-issuer` | Private signing key or KMS/HSM Sign access | `Sign` | Tight IAM; non-exportable; validate issued token contents. |
| `api-gateway` | Public verification key from issuer/JWKS | `Verify` | Bind issuer/algorithm/key ID, caching, trust policy. |
| `resource-service` | Public verification key | `Verify` | Validate `iss`, `aud`, `exp`, scope/tenant—beyond signature math. |
| `key-admin` | Key lifecycle metadata/policy | `Rotate/Disable` when authorized | Separate from token-issuance rights. |

Verifiers **never need private signing key access**. Lumping all services into "uses signing key" without separating **Sign vs. Verify** skews blast-radius analysis and least-privilege reviews.

If the private signing key leaks, rotating keys fails if verifiers still trust the old public key. Inventory must enumerate **all verifiers and JWKS caches** needing trust updates.

### 5.3. HMAC/MAC Keys

In **HMAC**, producers and verifiers often share the same secret or corresponding MAC API access. Any verifier holding raw HMAC key bytes can cryptographically **forge tags too**.

Some KMS/HSMs separate `GenerateMac` and `VerifyMac` via IAM, though **not all platforms support it**, and API permissions do not create asymmetric non-repudiation. Record whether a service **holds raw secret bytes** or **calls a scoped API**.

Sharing one MAC key across too many services lets one compromised verifier forge messages elsewhere. Partition MAC keys by purpose, issuer, environment, and risk tier.

### 5.4. KEM, ECDH, and Decapsulation

In a KEM protocol:

- Senders `Encapsulate` using the recipient's **public key**.
- Recipients `Decapsulate` using their **private key** to obtain the shared secret.
- Applications apply standard **key schedules/KDFs and AEAD** to protect data.

Separate services requiring **only the public encapsulation key** from services holding **decapsulation privileges**. Never treat "sender holds public key" as private-key access. Destroying static private KEM keys too early can lock historical envelopes permanently.

### 5.5. Password KDFs and Random Tokens

An auth service using **Argon2id** for password hashes and `SecureRandom` for reset tokens does **not automatically imply KMS key usage**.

However, if password hashing adds a **pepper from a secret manager/KMS**, record that read/usage dependency. If reset tokens are indexed via `HMAC(serverSecret, token)`, record the HMAC key binding.

**Do not cram every keyless hash or ephemeral token into the key inventory as standalone key resources.** Create service–key bindings when managed key material or lifecycle-governed secrets exist; track keyless algorithms and short-lived tokens in complementary asset/secret inventories as appropriate.

## 6. Workload Identity and IAM: What Can a Service Actually Do?

Services authenticate via IAM roles/service accounts, workload identities, mTLS client certs, Kubernetes service accounts mapped to cloud roles, or HSM principals. **Deployment names are not KMS-verified identities.**

Key dimensions to bind:

1. **Concrete principal:** never just team names or hostnames.
2. **Resource/version:** exact key IDs permitted.
3. **Operation:** Encrypt, Decrypt, Wrap, Unwrap, Sign, VerifyMac, GenerateMac, Decapsulate...
4. **Environment and tenant:** block unintended staging/prod or tenant A/B overlap.
5. **Purpose/context:** allowed message or object classes.
6. **Time constraints:** temporary grants, rotations, reviews, emergency windows.
7. **Access path:** direct KMS, proxy/broker, local keystore, or secret manager.

### 6.1. Least-Privilege Access Patterns

| Principal | Permitted | Denied by Default |
| --- | --- | --- |
| `principal://prod/billing/writer` | `Wrap` DEKs with authorized tenant invoice KEK | Blanket `Unwrap`, token `Sign`, KMS admin. |
| `principal://prod/billing/reader` | `Unwrap` matching exact key and object context | Unauthorized `Wrap`, cross-tenant reads. |
| `principal://prod/identity/issuer` | `Sign` with approved private signing key | Export private key, use payment keys. |
| `principal://prod/gateway/verifier` | Read trusted public verification keys/JWKS | `Sign` with private keys. |
| `principal://prod/backup/restore` | `Unwrap` during approved recovery windows | Unbounded year-round access. |
| `principal://prod/security/auditor` | `List/Describe` metadata and audits | `Decrypt`, `Sign`, secret extraction. |

Some KMSes lack fine-grained operation separation or version-level IAM. Compensate at **adapter, service, and data authorization layers** alongside monitoring—never claim granular provider enforcement in inventory that the platform cannot enforce.

### 6.2. Avoid Shared Identities and Over-Privileged Accounts

If `billing-api`, `payments-worker`, and `audit-job` share **one service account** holding `Decrypt` across all production keys, KMS audits lose attribution and compromising one service threatens all of them.

Mitigations:

- Issue distinct workload identities scoped per purpose.
- Separate prod/staging and tenants where policy requires.
- Use short-lived credentials wherever supported.
- Keep static access tokens/API credentials out of unprotected source/config.
- Track any shared-identity exceptions as findings with owners, deadlines, and remediation plans.

### 6.3. Key Policy Does Not Replace Data Authorization

Even when KMS authenticates the caller and allows Decrypt, the backend must still:

- Verify the **requester** is authorized to read that object.
- Enforce **tenant** and record boundaries.
- Bind **encryption context/AAD** as supported by algorithm and provider.
- Prevent clients from picking arbitrary key IDs or cross-tenant ciphertexts.
- Audit metadata distinguishing KMS permission from business authorization.

Broad `Decrypt` privileges may be justified for backup/DR, yet require **approvals, break-glass gates, and post-incident auditing**.

## 7. Data Sources for Discovering Which Services Use Keys

Never merely ask developers "who uses this key?" and save a static list. Forgotten cron jobs, legacy code, secret copies, and indirect brokers routinely lurk undetected.

| Evidence Source | What It Reveals | Limitations |
| --- | --- | --- |
| **KMS/HSM audit logs** | Which principal called which operation, key ref, timestamp, outcome | Proxies hide upstream callers; logs may drop or lag. |
| **IAM / key policies** | Who is *authorized* to use the key | Permission does not prove active usage. |
| **Application tracing** | Business service flows passing through crypto adapters | Protect correlation IDs; keep secrets out of traces. |
| **Config / deployment metadata** | Key IDs/aliases, service accounts, environments | May reflect dormant or fallback configs. |
| **Source / dependency scans** | SDKs, key references, API calls | Cannot tell live runtime usage from decommissioned code. |
| **KMS describe/list APIs** | Key type, state, version, tags, provider ID | Often unaware of external consumers. |
| **Envelope / ciphertext metadata** | Which key version protects stored data | Does not identify which services hold decrypt rights. |
| **Backup / DR catalogs** | Which archives still need a key version | May omit external or cold copies. |
| **Service registry / CMDB** | Owners, service identities, lifecycles | Can lag behind rapid service changes. |
| **Approvals / tickets** | Why a binding was granted | Approval does not prove accurate implementation. |

### 7.1. Three Evidence States to Track

- **DECLARED:** service owner declares key usage.
- **CONFIGURED:** policy or config binds service/principal to key.
- **OBSERVED:** trusted logs or traces confirm runtime calls.

All three coexist. `CONFIGURED + NOT_OBSERVED` does not prove a key is obsolete; it may serve rare failover or indirect callers.

Track `evidenceSource`, `observedAt`, `confidence`, `reviewStatus`, and links to logs/approvals (without copying secrets into inventory).

### 7.2. Crypto Brokers Require End-to-End Correlation

```mermaid
flowchart LR
    A["billing-api / principal A"] -->|"Request with authenticated identity A"| B["crypto-broker"]
    B -->|"KMS call as principal B"| K["KMS/HSM key-v4"]
    B -->|"Audit: caller A + key + purpose"| L["Trusted audit store"]
    K -->|"Audit: principal B + key + operation"| L
```

Relying solely on KMS audits leaves inventory thinking **only the broker uses the key**. Impact analysis requires preserving **upstream caller A** alongside broker B.

Gateways/brokers must **authenticate callers**, enforce policy prior to calling KMS, and log correlation IDs. **Never trust self-asserted `X-Service-Name` headers** without authenticated transport/credential verification.

### 7.3. Inactivity Does Not Equal Zero Dependency

Jobs like `backup-restore`, `annual-report-export`, or offline device access may run once every few months. An old `lastObservedAt` is a **review prompt**, never sufficient cause to delete bindings or destroy keys.

Consult owners, data catalogs, job schedules, and restore drills before revoking grants or destroying material.

## 8. Relational Inventory Model: Many-to-Many

A relational schema may include:

```text
services
  service_id (PK)
  owner, environment, tenant_scope, lifecycle_state

workload_principals
  principal_id (PK)
  service_id (FK)
  identity_provider, environment, active

keys
  key_id (PK)
  owner, key_type, purpose, provider_ref

key_versions
  (key_id, version) (PK)
  algorithm, key_state, created_at, retire_at

service_key_bindings
  binding_id (PK)
  service_id (FK)
  principal_id (FK)
  key_id, key_version (FK)
  operation, access_path, tenant_scope
  binding_status, policy_ref, approval_ref
  created_at, expires_at, last_observed_at, evidence_ref

key_data_dependencies
  dependency_id (PK)
  key_id, key_version (FK)
  resource_type, resource_ref, owner
  needs_decrypt_or_verify, retention_until, restore_evidence_ref
```

In production, avoid storing operations as comma-separated strings if precise querying is required; model **one row per binding + operation** or a normalized child table with foreign keys and enums.

**Key version is part of identity** because post-rotation services often write with `v5` while still reading `v3/v4`.

### 8.1. Query: "Which Services Are Impacted If Key v3 Is Destroyed?"

Conceptual SQL:

```sql
SELECT
    s.service_id,
    s.owner,
    b.principal_id,
    b.operation,
    b.binding_status,
    b.last_observed_at
FROM service_key_bindings b
JOIN services s ON s.service_id = b.service_id
WHERE b.key_id = :target_key_id
  AND b.key_version = :target_version
  AND b.binding_status IN ('APPROVED', 'CONDITIONAL')
ORDER BY s.service_id, b.operation;
```

This lists **declared/authorized bindings**, yet never replaces querying `key_data_dependencies`, since backups or archives may need the key even with zero active services calling it routinely.

### 8.2. Query: "Which Principals Hold Broad Decrypt Access?"

```sql
SELECT
    principal_id,
    COUNT(DISTINCT key_id) AS distinct_keys,
    COUNT(DISTINCT tenant_scope) AS tenant_scopes
FROM service_key_bindings
WHERE operation IN ('Decrypt', 'Unwrap')
  AND binding_status = 'APPROVED'
GROUP BY principal_id
HAVING COUNT(DISTINCT key_id) > :approved_key_threshold
    OR COUNT(DISTINCT tenant_scope) > :approved_tenant_threshold;
```

This flags **risk candidates**, not automatic violations. Tune thresholds to service scope and policy; backup/DR roles may hold controlled exceptions.

### 8.3. Query: "Authorized Services Not Recently Observed"

```sql
SELECT service_id, principal_id, key_id, key_version, operation,
       last_observed_at, approval_ref
FROM service_key_bindings
WHERE binding_status = 'APPROVED'
  AND (last_observed_at IS NULL
       OR last_observed_at < :review_cutoff);
```

Returned bindings need **owner review**, never blind deletion when logs are missing. Factor in batch schedules, access cadence, dependency graphs, and recovery needs before revoking grants.

## 9. Java 17: Policy Guard for Service Key Usage

This Java example executes no live KMS calls. It demonstrates enforcing **service–principal–key/version–operation–environment–tenant** against a trusted registry, **failing closed** whenever a binding is missing.

In production, loading `trustedBindings` requires integrity protection and freshness; this guard **never replaces KMS IAM/key policies** and still requires per-record data authorization.

```java
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class ServiceKeyInventoryDemo {

    enum Operation {
        WRAP, UNWRAP, SIGN, VERIFY, GENERATE_MAC, VERIFY_MAC
    }

    enum KeyPurpose {
        INVOICE_DEK_WRAPPING, JWT_SIGNING, WEBHOOK_MAC
    }

    enum KeyState {
        ACTIVE, LEGACY_READ_ONLY, DISABLED, DESTROYED
    }

    record Workload(
        String serviceId,
        String principalId,
        String environment,
        String tenantId
    ) {}

    record KeyVersion(
        String keyId,
        String version,
        String environment,
        String tenantId,
        KeyPurpose purpose,
        KeyState state
    ) {}

    record Binding(
        String serviceId,
        String principalId,
        String keyId,
        String keyVersion,
        String environment,
        String tenantId,
        KeyPurpose expectedPurpose,
        Set<Operation> allowedOperations,
        boolean approved,
        Instant expiresAt
    ) {}

    record Decision(boolean allowed, String reason) {
        static Decision deny(String reason) {
            return new Decision(false, reason);
        }
        static Decision allow() {
            return new Decision(true, "Approved by trusted binding");
        }
    }

    static boolean compatible(KeyPurpose purpose, Operation op) {
        return switch (purpose) {
            case INVOICE_DEK_WRAPPING ->
                op == Operation.WRAP || op == Operation.UNWRAP;
            case JWT_SIGNING ->
                op == Operation.SIGN || op == Operation.VERIFY;
            case WEBHOOK_MAC ->
                op == Operation.GENERATE_MAC
                    || op == Operation.VERIFY_MAC;
        };
    }

    static Decision check(
        Workload caller,
        KeyVersion key,
        Operation operation,
        List<Binding> trustedBindings,
        Instant now
    ) {
        if (caller == null || key == null || operation == null
                || trustedBindings == null || now == null) {
            return Decision.deny("Missing trusted input");
        }

        if (!Objects.equals(caller.environment(), key.environment())
                || !Objects.equals(caller.tenantId(), key.tenantId())) {
            return Decision.deny("Environment/tenant boundary mismatch");
        }

        if (!compatible(key.purpose(), operation)) {
            return Decision.deny("Operation incompatible with key purpose");
        }

        if (key.state() == KeyState.DISABLED
                || key.state() == KeyState.DESTROYED) {
            return Decision.deny("Key is unavailable");
        }

        // Prevent creating new signatures/DEKs with legacy-read-only keys.
        if (key.state() == KeyState.LEGACY_READ_ONLY
                && operation != Operation.UNWRAP
                && operation != Operation.VERIFY
                && operation != Operation.VERIFY_MAC) {
            return Decision.deny("Key is legacy-read-only");
        }

        boolean approved = trustedBindings.stream().anyMatch(b ->
            b.approved()
            && b.expiresAt() != null
            && now.isBefore(b.expiresAt())
            && Objects.equals(b.serviceId(), caller.serviceId())
            && Objects.equals(b.principalId(), caller.principalId())
            && Objects.equals(b.environment(), caller.environment())
            && Objects.equals(b.tenantId(), caller.tenantId())
            && Objects.equals(b.keyId(), key.keyId())
            && Objects.equals(b.keyVersion(), key.version())
            && b.expectedPurpose() == key.purpose()
            && b.allowedOperations() != null
            && b.allowedOperations().contains(operation)
        );

        return approved
            ? Decision.allow()
            : Decision.deny("No approved binding for exact operation");
    }

    public static void main(String[] args) {
        Instant now = Instant.parse("2026-11-28T09:00:00Z");

        KeyVersion kek = new KeyVersion(
            "billing/prod/invoice-kek", "v4",
            "production", "tenant-01",
            KeyPurpose.INVOICE_DEK_WRAPPING, KeyState.ACTIVE
        );

        Workload writer = new Workload(
            "invoice-writer",
            "principal://prod/billing/invoice-writer",
            "production", "tenant-01"
        );

        Binding writeGrant = new Binding(
            writer.serviceId(), writer.principalId(),
            kek.keyId(), kek.version(),
            "production", "tenant-01",
            KeyPurpose.INVOICE_DEK_WRAPPING,
            Set.of(Operation.WRAP),
            true, now.plusSeconds(3600)
        );

        List<Binding> trustedBindings = List.of(writeGrant);
        System.out.println(
            check(writer, kek, Operation.WRAP, trustedBindings, now)
        );
        // allowed=true

        System.out.println(
            check(writer, kek, Operation.UNWRAP, trustedBindings, now)
        );
        // allowed=false: writer holds WRAP permission only.

        Workload otherTenant = new Workload(
            writer.serviceId(), writer.principalId(),
            "production", "tenant-02"
        );
        System.out.println(
            check(otherTenant, kek, Operation.WRAP, trustedBindings, now)
        );
        // allowed=false: tenant mismatch.
    }
}
```

### 9.1. Meaning of the Guard Steps

- **Match exact key ID and version**: prevents unintended fallback to mutable aliases.
- **Match service + principal**: a self-claimed service name fails without matching principal.
- **Match environment/tenant**: stops staging or cross-tenant key access.
- **Purpose and operation**: blocks using a signing key to unwrap DEKs.
- **Approved, unexpired binding**: grants carry lifetimes rather than existing indefinitely.
- **Key state**: disabled/destroyed keys fail; legacy-only permits only policy-approved historical operations.
- **Fail closed**: missing inputs or matching grants result in denial.

### 9.2. Example Limitations

Production requires stronger guarantees:

1. `trustedBindings` must load from a **trusted, integrity-verified policy source**, never client headers/JSON.
2. `Workload` must come from authenticated ingress/transport identity, never a self-reported `serviceId`.
3. Matching `tenantId` across shared services/keys may not suffice—verify **specific object ownership and business rights**.
4. KMS/HSM APIs still require independent **IAM/authorization**; never rely solely on app-side guards.
5. Providers may expose versions via aliases or envelope blobs—adapt mappings to exact APIs.
6. `LEGACY_READ_ONLY` is an illustrative convention; HMAC verification policies require dedicated replay/risk design.
7. Access via a **crypto-broker** requires full caller–broker–KMS attribution.
8. Mitigate **TOCTOU** if key state, bindings, or authorization shift immediately post-check.
9. Avoid leaking internal details in external error messages; log detailed reasons to protected audit channels.
10. Never invoke `Sign`/`Decrypt` on arbitrary caller payloads simply because this check returned `allowed=true`.

This demonstrates why **per-service inventory** needs **identities, operations, purposes, and versions**, not just a column of software names.

## 10. Rotation: Knowing Which Services Must Update

Rotating `invoice-kek:v3` to `v4` affects services differently:

```mermaid
flowchart TD
    V3["KEK v3: legacy"] --> R1["invoice-reader: Unwrap legacy data"]
    V3 --> B["backup-restore: Unwrap snapshots"]
    V4["KEK v4: active"] --> W["invoice-writer: Wrap new data"]
    V4 --> R2["invoice-reader: Unwrap new data"]
    I["Service–Key inventory"] --> V3
    I --> V4
```

### 10.1. Inventory-Driven Rotation Runbook

1. **Query key → services:** list every service, principal, operation, tenant, region, and dataset tied to `v3`.
2. **Confirm with owners:** service and data owners verify mappings, including rare batch jobs, DR, and partners.
3. **Provision `v4`:** generate the new key with approved algorithm and IAM policy.
4. **Ready consumers:** roll out v4 decryption/reading support and update registry/alias configs in controlled environments.
5. **Cut over producers:** switch writers to wrap DEKs or encrypt new data under v4.
6. **Keep controlled historical reads:** preserve reader/restore `Unwrap` on v3 within required scope.
7. **Monitor live traffic:** reconcile KMS logs and traces to ensure zero new Writes/Wraps still hit v3.
8. **Migrate data as needed:** rewrap DEKs or re-encrypt per design; verify record counts and backup restore drills.
9. **Prune old grants:** strip Write/Wrap from v3, then retain or revoke Read/Unwrap per retention.
10. **Destroy only with proof:** zero remaining dependencies, formal approval, and provider audit state.

**"Switched the current alias to v4" never proves services or legacy data stopped depending on v3.**

### 10.2. Digital Signatures and JWTs Differ from DEK/KEK

In JWT systems:

- **Issuer** moves new signing from `sign-v3` to `sign-v4`.
- **Verifiers** load public key v4 from **trusted** JWKS/registries.
- During normal overlap, verifiers retain public key v3 for unexpired tokens.
- If v3 is compromised, **distrust/revoke immediately**, regardless of unexpired tokens.
- Never delete **public verification key** evidence needed for archival signatures merely because the private key retired.

Inventory must separate **signer vs. verifier** services; otherwise cutovers cause token outages or leave forged tokens accepted.

### 10.3. MAC/KEM and Historical Data

- For **HMAC**, `VerifyMac` consumers still require the secret or API access for valid recent messages—creating an active key path needing governance.
- For **KEM**, recipients retain legacy private decapsulation keys if historical envelopes remain unmigrated.
- For **AEAD ciphertexts**, decoders need exact key version, nonce, and AAD rather than guessing against newer keys.

Thus, **one key version can be retired for new writes yet remain active for historical reads/verifications**. Inventory must model this distinction.

## 11. Revoking a Service: Revoke Access First or Rotate Key First?

When a service is breached, response depends on **what the service could touch**:

| Scenario | Threat | Primary Action |
| --- | --- | --- |
| Principal breached; private key non-exportable in HSM | API abuse of `Sign`/`Decrypt` | Revoke principal/credentials, audit operations, review payloads/policies; rotate/distrust as needed. |
| Service held raw symmetric key in memory/config | Attacker may have **copied key bytes** | Treat key as potentially compromised; rotate and assess exposed data. |
| Broad-privilege gateway with breached caller | **Confused deputy** abuse via proxy | Block caller, inspect broker authorization, trace correlation logs and accessed resources. |
| JWT issuer breached | Forged tokens issued using signing access | Revoke Sign, review signing key trust and all verifiers/JWKS. |
| Backup/DR principal breached | Bulk historical decryption | Isolate privileges, assess snapshot/restore access and data scope. |
| Held only public-key `Verify` access | Cannot forge signatures using private key alone | Inspect trust registry and other defects; do not assume private key leaked. |

An accurate service–key binding table answers:

- Which **operations** could the attacker invoke?
- Was the key **exportable**, or confined behind KMS?
- How many **datasets, tenants, and other services** share the key?
- Which **logs/traces** prove what executed?
- Must **signers, verifiers, consumers, or registries** update to revoke trust?

### 11.1. From Compromised Service to Blast Radius

```mermaid
flowchart TD
    A["Compromised invoice-reader principal"] --> G["IAM grants and service-key bindings"]
    G --> K1["KEK v4: Unwrap"]
    G --> K2["KEK v3: Unwrap legacy"]
    K1 --> D1["Active-scope invoices"]
    K2 --> D2["Historical invoices/backups"]
    G --> Q["Audit: operations & object access"]
    Q --> R["Incident assessment"]
    D1 --> R
    D2 --> R
```

**Blast radius cannot be computed from keys alone.** Combine IAM scopes, protected datasets, request parameters, compromise window, logs, and whether plaintext or raw DEKs could have been exfiltrated.

**Rotation does not restore confidentiality to already-exposed data**, and **destroying a KMS key does not erase key copies** already exported by an attacker. Incident runbooks must distinguish key-material protection from **key-usage capability**.

## 12. Service Decommissioning and Key Retirement

When retiring a service, never simply delete its name from the inventory and call key cleanup done.

Safe decommissioning workflow:

1. Mark the service **decommission planned** with a target shutdown date.
2. Enumerate all **service→key bindings**, direct/indirect, including old versions.
3. Check **cron jobs, queues, workflows, DR/backups** still referencing the service or key.
4. Hand over data and ownership to successor services where needed.
5. Revoke IAM permissions, credentials, and secret distribution once cutover verifies.
6. Monitor KMS audits to confirm zero lingering calls from the old principal.
7. Terminate or narrow **key grants**, **without auto-destroying keys** still needed by other services or historical data.
8. Record decommission evidence, approver, and timestamp.
9. Test fail-closed: old principal cannot `Decrypt`/`Sign`; replacement service succeeds.
10. Schedule key version destruction solely under lifecycle, retention, and backup workflows.

### 12.1. Ghost Services and Orphaned Grants

A **ghost service** is a shut-down service whose identity or stale config lingers. An **orphaned grant** is a key permission lacking a valid owner or confirmed consumer.

Risks include:

- Stale credentials/principals still holding `Decrypt`/`Sign`.
- Nobody rotating keys nearing cryptoperiod expiration.
- Rare audit entries dismissed because "that service was deleted."
- Unknown backups still relying on the key.
- New workloads accidentally reusing old principal/service names with inherited broad access.

Assign `ORPHANED`, `NEEDS_REVIEW`, or open findings with owners—never delete relationships and evidence just to make tables look tidy.

## 13. Risks Across Tenants, Regions, Environments, and External Consumers

### 13.1. Cross-Tenant

If one KMS key spans multiple tenants, document `tenantScope` per service binding and data scope. Unauthenticated `tenantId` request headers must never switch key authorization.

In multi-tenant setups, a shared-access crypto broker must bind **authenticated tenant**, resource ID, and policy before execution—using encryption context/AAD where supported, though context **never replaces authorization**.

### 13.2. Staging vs. Production

Staging services must never decrypt production keys simply because key IDs or aliases look alike. Inventory must explicitly track **account/project, environment, identity, and key resource** rather than relying on loose path strings or request-controlled env variables.

Integration tests should prove a `staging` principal calling a `production` key fails—even if both run shared library code.

### 13.3. Cross-Region and DR

Services often span regions, while KMS keys follow regional or global vendor semantics. Never assume a cross-region replica acts identically in all scenarios.

Inventory **regions, provider resource references, backup dependencies, IAM grants, and replica states**. DR drills must confirm data/keys restore **under proper authorization** without creating uncontrolled secret exports.

### 13.4. External Partners and Consumers

Partners may use **public KEM keys** to encapsulate, **public verification keys** to verify, or shared HMAC secrets—often absent from internal IAM audits.

Record external consumers, contract/integration owners, key distribution channels, algorithms, versions, support windows, rotation/revocation mechanisms, and cutover confirmations.

**Never hand private keys or raw DEKs to partners just to simplify inventory.** Architect proper key-type distribution and trust boundaries.

## 14. Auditing and Inventory Quality

### 14.1. Events to Capture

| Event | Critical Metadata | Monitoring |
| --- | --- | --- |
| **Key created/rotated** | Key ID/version, algorithm, owner, environment, policy | Ownerless keys or out-of-process creations. |
| **Grant created/changed** | Principal, service, operation, scope, approver, timestamp | Unexpected expansion of `Decrypt`/`Sign`. |
| **Crypto operation** | Key/version, operation, principal, success/failure, correlation ID | Unusual call rates, regions, or identities. |
| **Broker request** | Authenticated caller, target key, purpose, verdict | Confused deputy attempts, unauthorized callers. |
| **Binding review** | Reviewer, evidence, keep/revoke decision, due date | Grants lingering after service decommission. |
| **Key retirement/destroy** | Dependency inventory, restore proof, approvals, provider state | Destroying keys with live service/data dependencies. |
| **Incident change** | Compromised principal, impacted bindings, revoked grants | Un-updated verifiers or consumers. |

Never log **raw keys, secrets, private keys, plaintext DEKs, full tokens, or plaintext**. Even key IDs, service IDs, and correlation IDs expose topology and require access controls and retention limits.

### 14.2. Useful Metrics

- **Coverage:** percentage of key versions with owners, purposes, service bindings, and dependency mappings.
- **Unowned bindings:** count of grants lacking valid service owners.
- **Excess privilege:** count of principals holding `Decrypt`/`Sign` beyond approved scope.
- **Mismatch:** declared bindings diverging from live IAM or observed usage.
- **Stale grants:** bindings overdue for review or tied to retired services.
- **Legacy operations:** count of new Encrypt/Sign calls hitting retired keys.
- **Rotation readiness:** count of services not yet confirming support for a new key version.
- **Destroy blockers:** count of key versions with remaining backup/queue/consumer dependencies.
- **Incident response latency:** time from spotting a compromised principal to revoking grants and updating consumers.

**High coverage alone does not prove accuracy.** Sample-verify sources, reconcile logs with owners, and track `UNKNOWN`/`CONFLICTING_EVIDENCE` findings explicitly.

### 14.3. Catching Drift Between Policy and Behavior

Example:

```text
Declared:
  invoice-writer -> KEK v4 -> Wrap only

Configured:
  invoice-writer principal -> KMS Encrypt + Decrypt

Observed:
  invoice-writer -> KMS Decrypt on v3 (yesterday)

Finding:
  unexpected decrypt capability and legacy use

Action:
  verify caller identity, object scope, usage cause;
  reduce IAM, correct service binding, and inspect data impact.
```

Never quietly update inventory from `Wrap only` to `Wrap + Unwrap` just because logs showed a `Decrypt` call. Determine first whether it was **approved behavior or a policy violation**.

## 15. Case Study: Rotating an Invoice Platform KEK

### 15.1. Context

A platform runs four components:

- `invoice-writer` creates invoices and wrapped DEKs.
- `invoice-reader` reads invoices and unwraps DEKs.
- `monthly-exporter` runs monthly to export authorized data.
- `backup-restore` restores snapshots during incidents.

KEK `invoice-kek:v3` nears end of cryptoperiod. Security plans cutover to `v4`.

Old inventory shows:

```yaml
keyId: invoice-kek
usedBy: billing-team
```

This **fails to reveal** the infrequent `monthly-exporter`, `backup-restore`'s dependency on v3 snapshots, or which services hold Wrap vs. Unwrap.

### 15.2. Improved Inventory

| Service | Principal | v3 | v4 Post-Cutover | Dependencies |
| --- | --- | --- | --- | --- |
| `invoice-writer` | `billing-writer-prod` | Stop new Wraps | Wrap | New data. |
| `invoice-reader` | `billing-reader-prod` | Unwrap legacy | Unwrap | Old and new invoices. |
| `monthly-exporter` | `billing-exporter-prod` | Scheduled legacy Unwrap | Unwrap as needed | Month-end reports. |
| `backup-restore` | `backup-restore-prod` | Unwrap under approved DR | Unwrap correspondingly | Retained snapshots per policy. |

Verification plan:

1. Writer encrypts new records under v4 and ceases Wrap calls to v3.
2. Reader successfully decrypts both v3 and v4 records.
3. Exporter passes batch test against historical data.
4. Backup restore succeeds against real retained snapshots.
5. Writer IAM lacks broad Unwrap.
6. KMS audits map principals/operations cleanly; broker calls carry correlation IDs.
7. Key v3 is **not destroyed** until backup retention and migration finish.

### 15.3. How Relying Only on `lastUsedAt` Fails

Suppose logs show `backup-restore` made **zero Unwrap v3 calls in 90 days**. That reflects zero disasters—**not** zero backup dependency on v3.

Destroying v3 based on `lastUsedAt` destroys DR recoverability. Conversely, an ownerless principal holding `Decrypt` across many keys demands immediate review even if recently idle.

### 15.4. If One Service Is Compromised

If `monthly-exporter` is breached, inventory immediately shows which keys its principal accesses, which tenants are exposed, and when Unwrap calls occurred—letting security:

- Revoke exporter credentials and grants.
- Audit key usage, object access, and data exports.
- Provision a new least-privilege principal.
- Assess whether key material could have been exported.
- Decide rotation/re-encryption or containment actions based on evidence.

**Do not automatically assume a key leaked because a service was breached**, yet never assume data is safe just because a KEK is non-exportable if the service could call KMS Unwrap for DEKs/plaintext.

## 16. Common Misconceptions and Design Flaws

| Misconception | Impact | Proper Approach |
| --- | --- | --- |
| `owner` equals the service using the key | Misses consumers and blast radius | Separate key owner, service owner, consumer, and principal |
| One service uses only one key | Hides multi-version, MAC/Sign/Wrap usage | Many-to-many bindings with exact versions |
| KMS log showing `crypto-broker` reveals full consumer | Loses upstream caller attribution | Authenticated caller→broker→KMS correlation |
| IAM permission proves active key use | Mixes authorized and observed | Track declared/configured/observed separately |
| No recent usage means safe to destroy | Breaks backups/DR and rare batch jobs | Dependency inventory, retention, restore tests |
| `Decrypt` permission authorizes reading all ciphertexts | Cross-tenant leaks and confused deputy | Object/tenant authorization and encryption context |
| Sharing one principal across services | Widens blast radius and obscures audits | Per-workload identity, least privilege |
| Signature verifiers need `Sign` access | Raises token/signature forgery risk | Public-key verify only with trust policy |
| HMAC verifier holding secret can "only verify" | Shared secret bytes allow forging tags too | Document access mode; consider separated MAC APIs |
| Public keys can be fetched from anywhere | Key substitution, spoofed issuers, encrypting to attackers | Trusted registry/PKI and pinned policies |
| Alias rotation migrates legacy data automatically | Breaks historical decrypt/unwrap | Explicit versions and rewrap/migration workflows |
| Deleting service record revokes IAM | Leaves orphaned grants behind | Revoke grants/credentials and verify at provider |
| Checking only prod, ignoring staging/DR | Privilege leaks and broken DR restores | Full environment/region modeling |
| Letting clients choose key ID/tenant via headers | Abuses crypto services across scopes | Bind to authenticated caller and object policy |
| Dumping raw keys for "accurate inventory" | Duplicates secrets and adds leak paths | Use trusted metadata/list/describe/audit APIs |
| Destroying a key deletes stolen copies | Attackers may retain exported secrets/DEKs | Scope incidents and assess external copies |
| KMS `success` suffices for business approval | Skips user/data authorization | Separate crypto execution from authorization |

## 17. Service–Key Inventory Test Matrix

| Test Group | Scenario | Expected Outcome |
| --- | --- | --- |
| **Valid principal** | Writer calls Wrap v4 with approved identity | Permitted by IAM and app policy. |
| **Wrong principal** | Same service name with another caller's credential | Denied. |
| **Wrong operation** | Writer with Wrap attempts Unwrap | Denied. |
| **Wrong purpose** | JWT signing key invoked as KEK | Denied. |
| **Wrong tenant** | Tenant A tries Unwrap on Tenant B data | Denied by data auth and key policy. |
| **Wrong environment** | Staging principal calls production key | Denied. |
| **Wrong key version** | Ciphertext v3 tries Unwrap with v4 without migration | No blind bulk fallback; resolve exact version. |
| **Unapproved binding** | IAM grant exists without valid approval | Flagged and blocked/remediated per policy; not compliant. |
| **Expired binding** | Grant passed review/expiry cutoff | Revoked or denied per policy, audited. |
| **Broker attribution** | Caller A calls KMS via Broker B | Logs attribute A, B, and key/version. |
| **Public verify** | Gateway verifies JWT | Needs zero private Sign access; checks issuer/audience/expiry. |
| **Rotation overlap** | v3 reads old, v4 writes new | Enforced per policy; no new writes under v3. |
| **Backup restore** | Backup still holds v3 wrapped DEKs | Blocks v3 destruction until restored/migrated. |
| **Orphaned grant** | Service decommissioned, IAM grant remains | Detected, assigned to owner, revoked via workflow. |
| **Unknown usage** | Missing KMS logs, only config/declaration | Marked `UNKNOWN`/`REVIEW`; never assumed dependency-free. |
| **Compromise** | Reader principal compromised | Immediately reveals all impacted keys, ops, tenants, ciphertexts. |
| **Audit hygiene** | Tracing enabled during decrypt/sign | Zero raw keys, DEKs, plaintext, or tokens in logs. |
| **Destroy preflight** | Key has zero grants yet retains backup dependencies | Destruction blocked pending restore/retention evidence. |

## 18. Production Checklist for Services Using Keys

Before approving a key binding or lifecycle change, verify:

1. **Service identity:** stable service ID, owner, environment, region, and tenant scope defined?
2. **Authenticated principal:** real workload identity bound to service rather than self-claimed names?
3. **Key identity:** binding targets exact key ID and **version**, not ambiguous aliases?
4. **Key purpose:** key used strictly for approved Encrypt/Decrypt, Wrap/Unwrap, Sign/Verify, HMAC, or KEM?
5. **Least privilege:** operations, resource scopes, and grant lifetimes minimized?
6. **Direct/indirect use:** business service, crypto broker/sidecar, and KMS caller principal all recorded?
7. **Data authorization:** object/tenant access and encryption context/AAD enforced where applicable?
8. **Evidence:** DECLARED, CONFIGURED, and OBSERVED separated with trusted sources and timestamps?
9. **Public keys:** verifiers/encapsulators read trusted public keys without excess private-key access?
10. **HMAC secrets:** services holding raw secrets distinguished from MAC-API callers?
11. **Envelope encryption:** KEKs linked to wrapped DEKs, DEKs to ciphertexts, and services to exact versions?
12. **Rotation:** all producers, consumers, batches, DR/backups, and partners identified ahead of cutover?
13. **Legacy reads:** historical read/verify services tracked separately from new-write services?
14. **Compromise:** can you rapidly trace compromised principal → keys → operations → impacted data/tenants?
15. **Decommission:** service shutdown revokes grants and checks dependencies before removing bindings?
16. **Destruction:** blocked whenever data dependencies, external consumers, retention, or restore checks remain open?
17. **Audit:** logs capture identity, operation, key/version, decision, and correlation ID without secret leakage?
18. **Quality:** inventory assigns owners for `UNKNOWN`/mismatch findings, scheduled reviews, and drift checks?

**Takeaway:** **"Services using keys" is not merely an app name sitting in a Key inventory column.** It is a **governed relationship linking workload identity, key ID/version, cryptographic operation, purpose, data scope, and observed usage evidence**. Maintaining this model empowers least-privilege KMS/HSM access, anomaly detection, rapid blast-radius assessment on service or key compromise, zero-downtime rotations, and safe key destruction without accidentally losing protected data.
