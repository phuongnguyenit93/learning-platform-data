# Purpose — Key Purpose in a Key Inventory

## 1. What Is Purpose in a Key Inventory?

**Purpose** is the **approved intended use of a cryptographic key**. In a **key inventory**, this field answers: **"Which asset, workflow, or protocol does this key exist to protect, and which cryptographic functions are permitted within that scope?"**

For example, although both are AES-256 keys, these two assets **do not share the same purpose**:

- `billing-record-dek-v3`: encrypts Billing invoice records using AES-GCM.
- `billing-kek-v2`: wraps/unwraps Billing DEKs under a key management scheme.

Likewise, a private key used for **signing electronic invoices** must never automatically be reused to sign **authentication JWTs** or **software releases**, even though a library can execute the signing algorithm with both.

Within the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, Purpose bridges **business intent** and **key lifecycle governance**: creation, provisioning, storage, usage, rotation, revocation, and destruction. It also ties symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing together.

> **Principle:** **A key should serve only explicitly approved purposes.** Writing `purpose` into an inventory **does not enforce policy by itself**: applications, IAM, KMS/HSM, protocols, and operations must actively block out-of-purpose usage.

### Short Example

A system has two ECDSA P-256 private signing keys:

~~~text
keyId: billing-invoice-signing-v2
purpose: INVOICE_SIGNATURE
allowedOperation: Sign
approvedWorkload: billing-invoice-signer

keyId: identity-access-token-signing-v5
purpose: ACCESS_TOKEN_SIGNATURE
allowedOperation: Sign
approvedWorkload: identity-token-issuer
~~~

Both produce ECDSA signatures, yet their **business intent, authorized callers, signed data types, retention periods, and incident responses differ**. With only `algorithm=ECDSA`, an organization cannot explain why a given signature is legitimate.

## 2. Distinguishing Purpose, Algorithm, Key Usage, and Permission

These attributes often sit in the same record yet **cannot substitute for one another**.

| Attribute | Question Answered | Example |
| --- | --- | --- |
| **Purpose** | Why does this key exist and what does it protect? | `INVOICE_SIGNATURE`, `CUSTOMER_DATA_AT_REST` |
| **Algorithm** | Which cryptographic primitive is used? | `AES-256-GCM`, `ECDSA P-256`, `HMAC-SHA-256` |
| **Key type** | What class of key is it? | Symmetric secret, RSA private/public, EC agreement key |
| **Key usage** | Which cryptographic operations are permitted? | Sign, Verify, Encrypt, Decrypt, Wrap, Unwrap, Derive |
| **IAM permission** | Who may invoke operations on the key resource? | Service account granted `Sign` on one key ID |
| **Data scope** | Which data or objects are protected? | Tenant A invoices, identity service tokens |
| **Environment** | Where is the key used? | Production, staging, development |
| **Key state** | What lifecycle stage is the key in? | Pre-activation, Active, Suspended, Deactivated |
| **Cryptoperiod** | During which window may it protect new data? | Activation date through new-use cutoff |
| **Owner/custodian** | Who makes governance decisions and operates it? | Billing security owner / KMS team |

A **valid key usage decision** can be modeled as:

~~~text
Allowed(request, key) =
    key.purpose == request.approvedPurpose
    AND request.dataScope matches key.approvedDataScope
    AND request.environment == key.environment
    AND requestedOperation is allowed by key.keyUsage
    AND caller has required permission on exact key/version
    AND key state and cryptoperiod allow this operation
    AND algorithm/protocol constraints are satisfied
    AND required business approvals are satisfied
~~~

This is a **logical model**, not an automatic rule enforceable by every KMS natively. Providers often understand only algorithms, key IDs, and API permissions; conditions like "invoice is approved" must be enforced at the **business layer**.

### Same Operation Does Not Imply Same Purpose

`Sign` applies to TLS certificates, invoices, software manifests, JWTs, or transaction approvals. If a system checks only `operation=Sign`, a single key could be misused across **unrelated data types** against policy.

Conversely, one purpose may span multiple operations over its lifecycle. For instance, **protecting data at rest** allows `Encrypt` while active and controlled `Decrypt` to read legacy records after stopping new encryption. **Purpose must never be reduced to a single API operation name.**

## 3. Why Must Key Inventory Record Purpose Clearly?

### 3.1. Preventing Cross-Purpose Key Reuse

Out-of-purpose **key reuse** widens *blast radius* upon compromise and invites cross-protocol vulnerabilities. Sharing one signing key across JWT issuance and invoice signing means an identity-service breach compromises invoice integrity, even though both workflows require distinct responses and retention periods.

### 3.2. Defining Least Privilege

With an explicit purpose, permissions can be scoped to **exact key + operation + workload + environment + data scope**, instead of granting broad roles like "application can use all keys."

### 3.3. Supporting Rotation and Legacy Data Readability

Purpose dictates how a key rotates:

- **Signing key:** stop signing new data with the old version while retaining historical verification metadata per policy.
- **DEK:** replacing a DEK may require re-encrypting dependent data.
- **KEK:** replacing a KEK may require only **rewrapping** DEKs without re-encrypting payload ciphertexts.
- **HMAC key:** account for tags/webhooks still awaiting verification and retry windows.
- **ECDH ephemeral key:** short-lived; typically does not need individual long-term governance records per session.

If inventory records only `purpose=security`, operations teams won't know how to respond when the key expires or leaks.

### 3.4. Generating Audit Evidence

Auditors need answers to: **Why was this key created? Who approved it? Which assets depend on it? Was every usage within scope?** Purpose forms part of that proof alongside owner, policy, key version, logs, and operational evidence.

## 4. Common Purpose Categories

The taxonomy below is **illustrative**; organizations may define their own codes as long as semantics stay clear and stable.

| Suggested Purpose | Typical Key Material | Primary Functions | Protected Asset |
| --- | --- | --- | --- |
| `DATA_AT_REST_ENCRYPTION` | Symmetric DEK, e.g., AES-GCM | Encrypt/Decrypt | Stored records or objects |
| `DEK_KEY_WRAPPING` | KEK in KMS/HSM | Wrap/Unwrap DEKs | Data keys and recoverability |
| `BACKUP_ENCRYPTION` | Backup DEK/KEK | Encrypt/Decrypt/Wrap | Backups and archives |
| `INVOICE_SIGNATURE` | RSA-PSS/ECDSA private signing key | Sign invoices | Invoice signatures |
| `SOFTWARE_RELEASE_SIGNATURE` | Private signing key | Sign artifacts/manifests | Software releases |
| `ACCESS_TOKEN_SIGNATURE` | Private signing key or HMAC key per protocol | Sign/MAC tokens | Authentication tokens |
| `TLS_SERVER_AUTHENTICATION` | Private key and certificate | Authenticate server in TLS | Server session identity |
| `SESSION_KEY_AGREEMENT` | ECDH/X25519 private agreement key | Derive shared secret | Session secret establishment |
| `WEBHOOK_AUTHENTICATION` | HMAC key | Generate/Verify MAC | Webhook payloads |
| `PASSWORD_DERIVED_KEY_WRAP` | Password-derived KEK | Wrap/Unwrap DEKs | Password-locked user data |
| `RECOVERY_KEY_WRAP` | Recovery KEK in KMS or approved recovery material | Unwrap/Wrap per workflow | DEK recovery when primary path is lost |
| `CA_CERTIFICATE_SIGNING` | CA private signing key | Sign certs/CRLs per PKI | Certificate trust infrastructure |
| `TIMESTAMP_TOKEN_SIGNING` | TSA private signing key | Sign timestamp tokens | Trusted time evidence |
| `DEVICE_ATTESTATION` | Hardware/device private key | Sign attestation per protocol | Device identity and posture |

**Never assume** every KMS supports all of these key types and operations. Cloud KMSes, HSMs, TPMs, PKCS#11 tokens, and keystores differ significantly in algorithms, export rules, and permission granularity.

### "Single Key, Multiple Purposes" Cases

In certain legacy systems or protocols, multiple operations might share key material. Never blindly reject every instance without analysis, yet **explicitly document approved purposes**, analyze algorithmic interactions, trust boundaries, and compromise blast radius.

For greenfield systems, **key separation by purpose** is far easier to govern: separate signing keys from agreement keys, release signing keys from token signing keys, and DEKs from KEKs.

## 5. Purpose by Material Type and Key Lifecycle

### 5.1. DEK: Data Encryption Key

An AES-GCM DEK with purpose `DATA_AT_REST_ENCRYPTION` must identify **data type, tenant, version, and record scope**. Inventory must link the DEK or key family to ciphertexts needing decryption if the key is suspended or replaced.

Beyond Purpose, AES-GCM demands **unique nonces per key** and tag/AAD verification. A clear purpose cannot compensate for nonce reuse or raw key leakage.

### 5.2. KEK: Key Encryption Key

A KEK with purpose `DEK_KEY_WRAPPING` should not directly encrypt bulk application records. In **envelope encryption**, DEKs encrypt data while KEKs wrap DEKs under an independent lifecycle.

When a KEK rotates from `v1` to `v2`, legacy wrapped DEKs may still need `v1` for unwrapping or controlled rewrapping. `DEK_KEY_WRAPPING` therefore ties directly to **historical data recoverability**, not just active encryption.

### 5.3. Private Signing Key

Signing keys must name **exact signed artifacts and approval workflows**, not merely `SIGN`.

Example:

~~~text
purpose = SOFTWARE_RELEASE_SIGNATURE
scope   = product:billing-service; channel:production
caller  = approved-release-signing-workload
input   = manifest/digest from approved pipeline
~~~

Even with a **non-exportable** private key in an HSM, an attacker abusing `Sign` turns the service into a **signing oracle** unless business contents are strictly validated.

### 5.4. HMAC Key

An HMAC key for `WEBHOOK_AUTHENTICATION` should be scoped per partner, tenant, or risk tier. Because both parties hold the secret and can generate valid MACs, Purpose must document **every party sharing the secret** and revocation/distribution mechanics upon breach.

### 5.5. ECDH/X25519 Key

`SESSION_KEY_AGREEMENT` serves key agreement, not digital signatures. For **static agreement keys**, inventory tracks key ID, owner, peer trust, and cryptoperiod. For **ephemeral ECDHE keys**, govern **policy and session telemetry** rather than storing persistent inventory records per scalar.

Plain ECDH **does not authenticate peers**; bind Purpose to authenticated protocols and proper KDFs, such as TLS 1.3.

### 5.6. Password-Derived Keys

A **password verifier** is neither a DEK nor a KEK and must never decrypt data. If a password derives a KEK wrapping a DEK, inventory should document `PASSWORD_DERIVED_KEY_WRAP` alongside recovery paths, KDF parameters, and protection duties—**never storing plaintext passwords, derived KEKs, or recovery secrets** in inventory.

## 6. How Specific Should Purpose Be?

If Purpose is too vague, e.g., `ENCRYPTION`, it fails to distinguish **databases**, **backups**, **webhooks**, and **key wrapping**. If it becomes free-form prose per team, querying, authorization, and auditing break down.

A practical design pairs a **standardized purpose code** with **structured context**:

~~~text
purposeId          = DATA_AT_REST_ENCRYPTION
purposeDescription = Encrypt finalized invoice records
businessService    = billing-platform
dataClassification = CONFIDENTIAL
dataDomain         = invoice-records
tenantScope        = tenant-A
environment        = production
allowedOperations  = [Encrypt, Decrypt]
keyType            = symmetric
algorithm          = AES-256-GCM
~~~

Thus:

- **`purposeId`** drives policy, classification, and reporting.
- **`purposeDescription`** explains business meaning.
- **`dataDomain`, `tenantScope`, `environment`** bound scope.
- **`allowedOperations`**, **`keyType`**, **`algorithm`** enforce technical capabilities.
- **Owner, approvals, state, and cryptoperiod** handle governance and lifecycle.

### Naming Rules for Purpose

1. Use **stable codes** in consistent uppercase/underscore or organizational convention.
2. Name both **target and action** where relevant, e.g., `INVOICE_SIGNATURE` instead of `SIGN`.
3. Ban vague labels like `MISC`, `GENERAL_SECURITY`, or `TEST` in production.
4. When scope varies widely, store **separate context fields** instead of stuffing everything into `purposeId`.
5. Maintain a **taxonomy version** so auditors know how legacy codes were defined.
6. Never treat key names or aliases as the sole source of truth for Purpose.

**Resource names like `prod-key-7` are not Purpose.** Simply renaming a key to `payment-signing` changes neither key usage, IAM, nor approval history.

## 7. Key Inventory Data Model with Purpose

An inventory record must capture more than key names—it must state **why the key exists, where it is protected, who may use it, and lifecycle dependencies**.

### YAML Example — Invoice Signing Key

~~~yaml
inventoryRecordVersion: "1"
keyId: "billing-invoice-signing-v2"
keyVersion: "v2"
environment: "production"
serviceName: "billing-platform"
purpose:
  id: "INVOICE_SIGNATURE"
  taxonomyVersion: "2026-01"
  description: "Sign approved invoices"
  dataDomain: "invoice-documents"
  allowedOperations:
    - "Sign"
  prohibitedUses:
    - "JWT issuance"
    - "Software release signing"
    - "Key agreement"
crypto:
  keyType: "EC private signing key"
  algorithm: "ECDSA P-256 with SHA-256"
  keyMaterialLocation: "HSM key handle, contains no private key"
  exportPolicy: "NON_EXPORTABLE"
governance:
  owner: "billing-key-owner"
  custodian: "security-key-custodian"
  approvedWorkloads:
    - "billing-invoice-signer"
  approvalReference: "approval-id"
  policyVersion: "signing-policy-v4"
lifecycle:
  state: "ACTIVE"
  activatedAtUtc: "2026-11-01T00:00:00Z"
  newUseUntilUtc: "2027-11-01T00:00:00Z"
  rotationPlanReference: "rotation-plan-id"
  legacyVerificationPolicy: "verify-historical-invoices"
audit:
  keyCreationEvent: "audit-event-id"
  currentPolicyReview: "review-id"
~~~

This is an **illustrative schema**, not a directly provisionable KMS resource. **Metadata alone does not grant access, sign data, or prove live HSM accuracy.** Every field must reconcile against authoritative sources.

### YAML Example — KEK for Invoice DEKs

~~~yaml
keyId: "billing-dek-wrapping-kek-v3"
keyVersion: "v3"
purpose:
  id: "DEK_KEY_WRAPPING"
  description: "Wrap DEKs for production invoice records"
  dataDomain: "invoice-records"
  allowedOperations:
    - "WrapKey"
    - "UnwrapKey"
  explicitlyNotFor:
    - "Direct record encryption"
    - "Document signing"
crypto:
  keyType: "symmetric KMS-managed key"
  algorithm: "Approved key wrap / KMS mechanism"
  keyMaterialLocation: "KMS key resource"
governance:
  owner: "billing-data-protection-owner"
  custodian: "platform-kms-team"
  approvedWorkloads:
    - "billing-encryption-service"
lifecycle:
  state: "ACTIVE"
  oldWrappedDekHandling: "Per retention and rewrap plan"
dependencies:
  inventoryMapping: "DEK version -> wrappedKey -> KEK version"
~~~

**Never store raw DEKs, KEKs, HMAC secrets, or private keys** in the key inventory. Wrapped keys, key IDs, and metadata may reside at the data layer under dedicated permissions, integrity protection, and backup rules.

### Typical Minimum Fields

| Info Group | Suggested Fields | Why Needed |
| --- | --- | --- |
| **Identity** | `keyId`, `keyVersion`, `providerResourceId`, `alias` | Identify exact material and version |
| **Purpose** | `purposeId`, `description`, `taxonomyVersion` | State approved intent |
| **Scope** | `service`, `environment`, `tenant`, `dataDomain` | Block out-of-context usage |
| **Cryptography** | `keyType`, `algorithm`, `keyUsage`, `exportPolicy` | Enforce technical capabilities |
| **Governance** | `owner`, `custodian`, `policyRef`, `approvalRef` | Anchor accountability and approvals |
| **Lifecycle** | `state`, `createdAt`, `activatedAt`, `newUseUntil`, `rotationPlan` | Manage active use and retirement |
| **Dependencies** | `dependentData`, `signingClients`, `wrappedDekVersions` | Prevent destructive errors |
| **Audit** | `createdBy`, `lastReview`, `lastUse`, `auditCorrelation` | Investigations and compliance proof |

**Not every provider or key requires the exact same field set.** Distinguish **required**, **not applicable**, and **unknown** instead of entering fake defaults.

## 8. Where Must Purpose Be Enforced?

Declared purpose is **governance policy**. Enforcement spans multiple layers:

~~~mermaid
flowchart TD
    Owner[Key owner and approver] --> Policy[Define Purpose + scope + key usage]
    Policy --> Inventory[Key inventory and lifecycle registry]
    Inventory --> Control[Control plane: activation, rotation, policy]
    App[App requests Sign/Encrypt/Unwrap] --> Business[Validate data type and business approval]
    Business --> Gate[Purpose + tenant + environment + state gate]
    Inventory --> Gate
    Gate -->|Wrong Purpose/access| Deny[Deny and audit]
    Gate -->|Policy valid| KMS[KMS/HSM: check principal + operation + key state]
    KMS -->|Allowed| Crypto[Cryptographic operation]
    KMS -->|Denied| Deny
    Crypto --> Audit[Audit: key version, purpose, caller, result]
    Deny --> Audit
    Control --> KMS
~~~

### 8.1. Business Layer

Validate the target object. For instance, an `INVOICE_SIGNATURE` key signs only digests of **finalized, approved invoices**, never arbitrary bytes submitted by a client.

KMS/HSMs usually have no awareness of invoice approval states, so **a non-exportable private key cannot replace business approval checks**.

### 8.2. IAM / KMS / HSM Layer

Grant **least privilege** to identities invoking operations on exact key resources. Separate policy admins from key users. Block private-key export where possible and restrict provider APIs (`Sign`, `Decrypt`, `DeriveKey`, `GenerateMac`, `Wrap/Unwrap`).

**A KMS may not natively understand `purposeId`.** Map Purpose onto dedicated identities, key resources, IAM conditions, key policies, application routes, and validation checks. If an app account can call KMS directly bypassing a gateway, enforcing Purpose only at the gateway is **insufficient**.

### 8.3. Data and Protocol Layer

Protocols add bindings: **AAD, key ID/version, algorithm suite, canonical serialization, transcripts**, certificate key usage, and directional separation—all validated per specification.

Never stick `purpose=invoice-sign` inside AAD or a JSON tag and assume you have **authorization**. AAD ensures integrity only under proper AEAD; key authorization must be checked independently.

### 8.4. Continuous Auditing

Inventory records **intended** purpose; auditing verifies whether **actual** activity complies. Correlate usage events against purpose, principal, key state, policy version, and data scope rather than counting raw API calls.

## 9. Mapping Purpose to Standards and Protocol Metadata

Several formats carry purpose-like fields that **do not capture full business context**:

| Mechanism | Related Fields / Concepts | Limitations |
| --- | --- | --- |
| **X.509 certificate** | `KeyUsage`, `ExtendedKeyUsage (EKU)`, certificate policies | Constrains PKI cert/key use; **does not replace** invoice signing approvals or app policies |
| **JWK/JWKS** | `use` (`sig`/`enc`), `key_ops` (`sign`/`verify`/`encrypt`) | Self-declared metadata; must be enforced by verifiers and policy |
| **PKCS#11/HSM** | Key attributes like `CKA_SIGN`, `CKA_DECRYPT`, `CKA_DERIVE` | Limits token operations; unaware of specific tenants or invoices |
| **Cloud KMS** | Key type, key usage, supported ops, IAM/grants, key state | Granularity and enforcement capabilities vary by provider |
| **Java JCA/JCE** | `Key` algorithm, `Signature`, `Cipher`, `KeyAgreement`, alias | Algorithms and aliases do not enforce business purpose |
| **Internal CMDB/inventory** | `purposeId`, owner, environment, data scope, approval | Must sync and verify against live resources |

### X.509 KeyUsage Is Not Full Purpose

A certificate declaring `digitalSignature` does **not** permit its private key to sign every organizational document. EKUs like `serverAuth` constrain TLS validation, yet PKI fields never replace IAM, issuance rules, or app-level identity validation.

**TLS 1.3** uses an authentication private key to sign handshakes and ECDHE ephemeral keys for session secret agreement—never label both "TLS encryption key" or reuse material across them.

### JWK `use` and `key_ops`

In JWK, `use` groups signing vs. encryption, while `key_ops` lists permitted operations. Neither proves **the key issuer is trustworthy**. JWT verifiers must enforce **issuer, audience, allowed algorithms, trusted JWKS source, and key ID**, never picking an arbitrary public key solely because `use=sig`.

### PKCS#11 and KMS Providers

Attributes like `CKA_SIGN` or `CKA_DERIVE` block mismatched cryptographic primitives inside an HSM. Yet an HSM cannot tell "this signature belongs to tenant B's invoice" unless your architecture adds input bindings and policy enforcement. **Purpose requires both a business gate and a cryptographic operation gate.**

## 10. Java 11+: Purpose-Based Policy Gate Example

This example demonstrates validating **Purpose + operation + principal + environment + tenant + state** prior to cryptographic calls. It is educational **metadata** logic that **neither generates real keys nor calls KMS/HSM**, showing why two signing keys sharing an algorithm are not interchangeable.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.EnumSet;
import java.util.Objects;

public final class KeyPurposePolicyDemo {

    enum Purpose {
        INVOICE_SIGNATURE,
        ACCESS_TOKEN_SIGNATURE,
        RECORD_ENCRYPTION,
        DEK_WRAPPING,
        WEBHOOK_MAC,
        SESSION_AGREEMENT
    }

    enum Operation {
        SIGN, VERIFY, ENCRYPT, DECRYPT,
        WRAP, UNWRAP, GENERATE_MAC, VERIFY_MAC, DERIVE_KEY
    }

    enum State {
        PRE_ACTIVATION, ACTIVE, SUSPENDED,
        DEACTIVATED, COMPROMISED, DESTROYED
    }

    static final class KeyMetadata {
        final String id;
        final Purpose purpose;
        final String environment;
        final String tenant;
        final String approvedPrincipal;
        final State state;
        final Instant activeFrom;
        final Instant newUseUntil;
        final EnumSet<Operation> permitted;

        KeyMetadata(
                String id, Purpose purpose, String environment,
                String tenant, String approvedPrincipal, State state,
                Instant activeFrom, Instant newUseUntil,
                EnumSet<Operation> permitted) {

            if (id == null || id.isEmpty() || purpose == null
                    || environment == null || tenant == null
                    || approvedPrincipal == null || state == null
                    || activeFrom == null || newUseUntil == null
                    || !activeFrom.isBefore(newUseUntil)
                    || permitted == null) {
                throw new IllegalArgumentException("Invalid key metadata");
            }
            this.id = id;
            this.purpose = purpose;
            this.environment = environment;
            this.tenant = tenant;
            this.approvedPrincipal = approvedPrincipal;
            this.state = state;
            this.activeFrom = activeFrom;
            this.newUseUntil = newUseUntil;
            this.permitted = permitted.clone();
        }
    }

    static void requireAuthorizedNewUse(
            KeyMetadata key, Purpose requestedPurpose, Operation operation,
            String principal, String environment, String tenant, Clock clock) {

        Objects.requireNonNull(key, "key");
        Objects.requireNonNull(clock, "clock");

        // Fail closed on missing/mismatched purpose, principal, or scope.
        if (requestedPurpose == null || requestedPurpose != key.purpose
                || operation == null
                || !key.approvedPrincipal.equals(principal)
                || !key.environment.equals(environment)
                || !key.tenant.equals(tenant)) {
            throw new SecurityException("Purpose or scope denied");
        }
        if (key.state != State.ACTIVE
                || !key.permitted.contains(operation)) {
            throw new SecurityException("Key state or operation denied");
        }

        Instant now = clock.instant();
        if (now.isBefore(key.activeFrom)
                || !now.isBefore(key.newUseUntil)) {
            throw new SecurityException("Outside new-use cryptoperiod");
        }
    }

    public static void main(String[] args) {
        Clock demo = Clock.fixed(
                Instant.parse("2030-01-15T10:00:00Z"), ZoneOffset.UTC);
        Instant from = Instant.parse("2030-01-01T00:00:00Z");
        Instant until = Instant.parse("2031-01-01T00:00:00Z");

        KeyMetadata invoiceKey = new KeyMetadata(
                "billing-invoice-sign-v2",
                Purpose.INVOICE_SIGNATURE,
                "production", "tenant-a", "billing-invoice-signer",
                State.ACTIVE, from, until, EnumSet.of(Operation.SIGN));

        requireAuthorizedNewUse(
                invoiceKey, Purpose.INVOICE_SIGNATURE, Operation.SIGN,
                "billing-invoice-signer", "production", "tenant-a", demo);
        System.out.println("Invoice signing: allowed");

        try {
            requireAuthorizedNewUse(
                    invoiceKey, Purpose.ACCESS_TOKEN_SIGNATURE, Operation.SIGN,
                    "billing-invoice-signer", "production", "tenant-a", demo);
            throw new AssertionError("Wrong purpose must fail");
        } catch (SecurityException expected) {
            System.out.println("Token signing with invoice key: denied");
        }

        try {
            requireAuthorizedNewUse(
                    invoiceKey, Purpose.INVOICE_SIGNATURE, Operation.ENCRYPT,
                    "billing-invoice-signer", "production", "tenant-a", demo);
            throw new AssertionError("Wrong operation must fail");
        } catch (SecurityException expected) {
            System.out.println("Encrypt with invoice key: denied");
        }

        try {
            requireAuthorizedNewUse(
                    invoiceKey, Purpose.INVOICE_SIGNATURE, Operation.SIGN,
                    "billing-invoice-signer", "production", "tenant-b", demo);
            throw new AssertionError("Wrong tenant must fail");
        } catch (SecurityException expected) {
            System.out.println("Cross-tenant signing: denied");
        }
    }
}
~~~

**Expected output:**

~~~text
Invoice signing: allowed
Token signing with invoice key: denied
Encrypt with invoice key: denied
Cross-tenant signing: denied
~~~

### What the Example Proves

- Two requests both performing `SIGN` are differentiated by **business Purpose**.
- **Tenant, environment, and principal** belong to scope and cannot be inferred from algorithm names.
- Keys execute only when `ACTIVE`, inside new-use boundaries, and within permitted operations.
- Authorization checks never rely solely on `keyId` or aliases.

### What Production Must Add

1. **Trusted metadata source**: callers must never construct `KeyMetadata` with forged Purpose.
2. **Authentic principal, tenant, and payload checks**: never trust three unverified client strings.
3. **Business approval**: confirm an invoice is finalized and approved prior to signing.
4. **KMS/HSM IAM and key policies**: services must not bypass the gate to hit the provider directly.
5. **Key versions/revisions** and race/TOCTOU protection: a key might be suspended immediately after metadata lookup.
6. **Key type/algorithm compatibility** with operations and live provider key usage.
7. **Historical data rules**: e.g., `Decrypt` on a deactivated DEK may remain valid under a dedicated policy; this function covers **new use** only.
8. **Tamper-evident audits** and negative tests proving misuse paths fail closed.

**Never rely on this mock code as your sole access control.** It illustrates separating business Purpose from cryptographic operation, yet cannot protect key material itself.

## 11. Purpose Across the Lifecycle: Proposal to Destruction

Purpose must be established **before creating a key**, checked at provisioning, and preserved as reference across state transitions.

| Stage | Purpose-Related Responsibilities | Evidence |
| --- | --- | --- |
| **Proposal** | Define purpose, protected data, business scope, risk, cryptoperiod | Approval, data classification, key owner |
| **Creation** | Select key type/algorithm/entropy aligned to Purpose | Key ID, algorithm, provenance, KMS/HSM event |
| **Pre-activation** | Validate usage, IAM, scope, client readiness, backups | Negative tests, policy review, sign-off |
| **Active** | Permit exact operations, principals, and data scope | KMS logs, app audits, compliance checks |
| **Suspended** | Block usage during investigation or per policy | Incident record, deny evidence, cache handling |
| **Deactivated** | Stop new data protection; handle legacy reads per Purpose | Dependency inventory and retention |
| **Compromised** | Evaluate data/signatures/tags/sessions by Purpose | Blast-radius analysis, rotation/revocation plan |
| **Destroyed** | Eliminate material after dependencies and retention clear | Destruction approval and backup verification |

### Can a Key's Purpose Change After Creation?

**Never alter Purpose casually.** Changing `purposeId` in a database from `INVOICE_SIGNATURE` to `ACCESS_TOKEN_SIGNATURE` **does not mint a new key**, revoke past signatures, or eliminate cross-protocol risks.

When business needs genuinely shift, follow a safe path:

1. **Propose the new purpose** and review algorithm, key usage, and risks.
2. **Generate new key material** with matching owner, scope, and permissions instead of relabeling the old key.
3. Transition clients/partners to the new public key/certificate or key version.
4. Handle legacy data, signatures, MACs, and ciphertexts per retention.
5. Retire the old key from new operations and destroy per policy.

**Purely descriptive edits** (fixing typos or updating a team label) can go through versioned metadata revisions with full change history so auditors know **which Purpose was approved at any usage time**.

### State and Purpose Are Distinct

`ACTIVE` alone is **insufficient** for use: operations must still fit Purpose. `SUSPENDED` must block operations even if Purpose matches. `DEACTIVATED` may still allow legacy `Decrypt` or public-key verification depending on design.

Avoid assuming "the key is active, so any call to it is valid."

## 12. Purpose in Rotation, Rewrap, and Data Recovery

### 12.1. Rotating Signing Keys

When replacing `billing-invoice-signing-v1` with `v2`, `INVOICE_SIGNATURE` stays constant while **key material, key ID/version, certificates, and policies** are governed as a new version. Distribute verification keys before signing new invoices, and retain **historical signature verification** via `v1` public keys/certs per retention.

Ending `v1`'s `Sign` permission does not invalidate verifying old signatures. Conversely, if `v1` is compromised, evaluate past signatures using trusted timestamps and PKI status rather than `Verify` math alone.

### 12.2. Rotating KEKs

Keys with Purpose `DEK_KEY_WRAPPING` handle two workflows: wrapping new DEKs and unwrapping old DEKs. Once `kek-v2` becomes active for **new wraps**, `kek-v1` may stay scoped to **unwrap** until rewrapping finishes.

**Rewrap** unwraps a DEK under the old KEK and wraps it under the new KEK via approved paths; payload ciphertexts usually stay unchanged. Yet if the **DEK leaked**, rewrapping cannot restore confidentiality to legacy payloads.

### 12.3. Rotating DEKs

For `DATA_AT_REST_ENCRYPTION`, rotating a DEK typically requires re-encrypting data to sever dependence on the old key. Alongside key versions, inventory must map **data ↔ wrapped DEK ↔ KEK ↔ algorithm/nonce** for safe rotation.

### 12.4. Recovery Purpose

**Recovery keys** need a specific Purpose such as `RECOVERY_KEY_WRAP`, never broad discretionary decryption. KMS/HSM recovery should require documented attestation/approvals, scope **who, which data, and for how long**, log audits, and revoke break-glass access afterward.

If a service claims **end-to-end/zero-knowledge** confidentiality, keeping a server-side recovery KEK fundamentally changes the secrecy model. Recovery Purpose and powers must be disclosed accurately to users and the organization.

## 13. Purpose Provisioning and Separation of Duties

### Who Decides Purpose?

| Role | Responsibilities | Restrictions |
| --- | --- | --- |
| **Key owner** | Approves Purpose, data/business scope, risk tier, cryptoperiod | Does not automatically hold key-material access |
| **Key custodian** | Creates/stores/rotates keys; configures KMS/HSM per approved Purpose | Cannot edit Purpose to self-grant permissions |
| **Application owner** | Defines use case, data scope, workflows, dependencies | Cannot self-approve security exceptions |
| **Security reviewer** | Reviews algorithms, separation of duties, IAM, blast radius | Approvals cannot bypass technical enforcement gates |
| **IAM/KMS administrator** | Translates Purpose into permissions, key policies, provider settings | Cannot open `Decrypt/Sign` outside approvals |
| **Auditor** | Reconciles metadata, live usage, changes, and retention | Cannot alter audit records or extract key material |

### Suggested Approval Flow

~~~mermaid
sequenceDiagram
    participant App as Application owner
    participant Owner as Key owner
    participant Sec as Security reviewer
    participant KM as Key custodian / KMS
    participant Inv as Inventory / Control plane
    participant Run as Workload
    App->>Owner: Propose Purpose + data scope + operations
    Owner->>Sec: Request risk and algorithm review
    Sec-->>Owner: Conditions and recommendations
    Owner->>Inv: Approve purposeId/version
    Inv->>KM: Request key creation per policy
    KM->>KM: Generate/protect appropriate key material
    KM-->>Inv: Key ID/version + metadata, no secrets sent
    Inv->>KM: Activate approved permissions
    Run->>KM: Cryptographic operation with key ID
    KM-->>Inv: Audit event (caller, operation, result)
    Inv->>Owner: Usage reports and periodic reviews
~~~

This illustrates separation of duties. **Inventory approval alone does not guarantee live IAM matches**; run live policy tests and exception reviews.

### Emergencies

Emergency suspension or rapid key replacement must use pre-defined incident authorities, full audits, and post-incident approvals per policy. Never invoke an emergency to let an out-of-purpose key arbitrarily sign everything or decrypt unbounded data.

## 14. Reconciling Purpose Against Live Keys

An un-reconciled inventory quickly drifts from reality—aliases shift, service accounts gain extra grants, or legacy apps keep calling old keys out of scope.

### Reconciliation Process

1. **Enumerate live key resources** across authorized KMS/HSM/keystores.
2. Match on **key ID/version, resource ID, and alias history** in inventory—never display name alone.
3. Compare **algorithm, type, state, key usage, and export policy** between inventory and providers.
4. Inspect **IAM, key policies, grants, and principals** against approved Purpose and data scope.
5. Reconcile **audit usage**: which operations, from which workloads, on which key versions, and when.
6. Reconcile **dependencies**: data, certificates, artifacts, partners, webhooks, and wrapped DEKs.
7. Flag **orphan keys**, purposeless keys, vague Purposes, overdue rotations, or out-of-purpose calls.
8. Open issues/incidents with owners and SLAs; never auto-delete keys with unresolved dependencies.

### Anomalous Signals to Alert On

| Signal | Potential Risk | First Action |
| --- | --- | --- |
| `INVOICE_SIGNATURE` key called with `Sign` by JWT issuer | Out-of-purpose usage or compromised principal | Block grant, inspect requests and issued signatures |
| KEK seeing direct bulk data `Encrypt` traffic | Misused key role | Inspect policies and data scope |
| Active key missing owner or approval | Missing accountability and controls | Flag for review; freeze risky modifications |
| Production key invoked from staging | Environment boundary breach | Verify caller identity, network, IAM, and credentials |
| Alias points to new version absent in inventory | Mismatched key version / cutover drift | Reconcile routing and dependencies |
| `Sign` calls continuing after deactivation | Lifecycle breach | Isolate, check stale caches/grants, audit |
| Wrapped DEKs depending on KEK slated for destruction | Data loss risk | Halt deletion schedule; plan rewrap/retention |

### Distinguish "No Logs" from "No Usage"

Not every in-memory DEK operation writes a KMS log. An app may unwrap a DEK once and encrypt thousands of times. Evaluating Purpose therefore combines **KMS logs, application logs, caches, key versions, and business telemetry**—never claiming "unused" solely from quiet KMS APIs.

## 15. Design Scenario: Billing with Three Distinct Purposes

Suppose `billing-platform` encrypts invoice records, issues digital signatures, and delivers partner webhooks. Engineering initially proposes "one master key for convenience" with generic Purpose `BILLING_SECURITY`.

That design breaks governance because each purpose carries **distinct secrecy models and privileges**.

### Recommended Key Separation

| Need | Purpose | Key Type | Primary Rights | Dependencies to Track |
| --- | --- | --- | --- | --- |
| Encrypt invoice records | `DATA_AT_REST_ENCRYPTION` | AES-GCM DEK | Encrypt/Decrypt | Ciphertexts, nonces, AAD, key versions |
| Wrap DEKs | `DEK_KEY_WRAPPING` | KMS KEK | Wrap/Unwrap | Wrapped DEKs and rewrap schedules |
| Sign invoices | `INVOICE_SIGNATURE` | HSM private signing key | Workflow-gated Sign | Public keys/certs, verifiers |
| Authenticate webhooks | `WEBHOOK_AUTHENTICATION` | Per-partner HMAC key | Generate/Verify MAC | Partner key versions, retries, rotations |
| Sign access tokens | `ACCESS_TOKEN_SIGNATURE` | Identity signing key | Sign tokens | Issuer, audience, JWKS, expiration |

~~~mermaid
flowchart TD
    Invoice[Finalized invoice] --> AEAD[AES-GCM with DEK Purpose DATA_AT_REST]
    AEAD --> C[(Ciphertext + nonce + AAD)]
    DEK[Random DEK] --> AEAD
    KEK[KMS KEK Purpose DEK_KEY_WRAPPING] --> W[Wrap / Unwrap DEK]
    DEK --> W
    W --> C
    Invoice --> Approval[Business approval check]
    Approval --> Sign[HSM signing key: INVOICE_SIGNATURE]
    Sign --> Signature[Signature and verification info]
    Event[Webhook event] --> MAC[HMAC key: WEBHOOK_AUTHENTICATION]
    MAC --> Tag[Partner MAC tag]
    Auth[Identity service] --> Token[Key: ACCESS_TOKEN_SIGNATURE]
    Token --> JWT[Issued JWT]
~~~

### What Happens When One Key Leaks?

- **Partner A's HMAC key leaks:** contain Partner A's webhook stream without forcing invoice signing key rotation.
- **Invoice signing key leaks:** assess invoice signatures and certificates; never use it to rewrap or recover DEKs.
- **KEK suspected compromised:** assess wrapped DEKs and unwrap logs; **rewrap** as needed, or re-encrypt if DEKs also leaked.
- **DEK leaks:** data under that specific DEK is exposed even if the KEK stayed safe.
- **JWT signing key leaks:** update token trust, JWKS, active tokens, and sessions—distinct from invoice certificate revocation.

**Purpose bounds blast radius and selects the right runbook**, provided key material and privileges are genuinely separated.

## 16. Incident Handling: Detecting Out-of-Purpose Key Usage

Scenario: audit logs show `identity-token-issuer` calling `Sign` on an `INVOICE_SIGNATURE` key—caused by wrong key ID config, overly broad IAM, an alias bug, or a compromised account.

### Conceptual Runbook

1. **Confirm facts:** exact key ID/version, approved Purpose at incident time, caller principal, operation, algorithm, and outcome.
2. **Isolate the wrong path:** suspend the grant or route allowing out-of-purpose `Sign`; suspend the key per procedure if severe compromise is suspected.
3. **Preserve logs:** capture request IDs, artifact/digest hashes, timestamps, sources, policy version, key state, and related calls—never logging private keys or secret tokens.
4. **Find root cause:** misconfigured alias mapping, missing tenant check, copied credentials, broad permissions, or active attacker.
5. **Assess generated outputs:** were out-of-scope JWTs or payloads signed? Which verifiers trust that public key? What release or legal fallout exists?
6. **Remediate:** separate signing keys if shared, tighten IAM, fix key-selection logic, add negative tests, and update Purpose records. If material leaked, rotate keys and update trust/certificates.
7. **Approved recovery:** verify out-of-purpose calls fail closed at both KMS/HSM and app boundaries; monitor post-deploy.
8. **Post-mortem:** refine taxonomy, grant approvals, ownership, alerts, and regression suites.

### When Must Keys Rotate?

A single out-of-purpose call **does not automatically prove private key extraction**. Rotation depends on abuse scope, material exportability, protocol properties, issued-signature trust impact, and policy. Either way, **never edit the Purpose label afterward** to rubber-stamp past misuse.

## 17. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting `purpose=security` on all keys | Unbounded scope and broken lifecycle governance | Standardized taxonomy with codes and clear descriptions |
| Storing algorithm while omitting Purpose | Cannot separate two keys sharing AES/ECDSA | Combine Purpose + scope + usage + IAM |
| Sharing one signing key across JWTs and invoices | Larger blast radius and tangled revocation | Separate key pairs, policies, and owners |
| Treating `keyId`/alias as proof of Purpose | Aliases shift or get misconfigured | Inventory with approvals, key versions, authoritative sources |
| Recording Purpose in DB while KMS grants broad `Sign` | Callers bypass app and hit KMS directly | Provider-level least privilege and policy gates |
| Using a DEK as a KEK just because both are AES | Mixes roles; complicates rotation and audits | Enforce DEK/KEK separation by design |
| Using an ECDSA private key for ECDH casually | Confuses key usage and threat models | Dedicated keys for signing vs. key agreement |
| Trusting JWK `use=sig` from untrusted sources | Accepts attacker public keys outside policy | Enforce trusted issuers, algorithms, and sources |
| Assuming `digitalSignature` cert authorizes all docs | Confuses PKI capability with business authorization | Combine business approval + IAM + PKI |
| Relabeling an old key's Purpose instead of rotating | Does not isolate material, legacy data, or old grants | Provision a fresh key when purpose genuinely changes |
| Destroying old KEK after Purpose/version update | Loses ability to unwrap legacy DEKs | Dependency mapping and rewrapping |
| Deleting public certificates when retiring signing keys | Breaks historical signature verification | Retain public keys/certs/evidence per retention |
| Copying DEKs/private keys into inventory for "completeness" | Turns CMDB/logs into a secret-leak target | Store only key IDs, handles, and metadata |
| Neglecting periodic grant reviews | Live privileges drift away from Purpose | Periodic reconciliation and drift alerts |
| Not separating prod/staging/tenants | Cross-environment or cross-tenant key misuse | Explicit scope, IAM boundaries, negative tests |
| Assuming zero KMS calls means unused | Cached DEKs and archived data still depend on it | Combine dependency inventory and app audits |
| Testing only happy paths, skipping misuse tests | Purpose gates can be bypassed silently | Negative tests and deny auditing |

## 18. Checklist for Designing the Purpose Field in Key Inventory

Before approving a new key or reviewing an active one, verify:

1. **Definition:** Does Purpose carry a standardized code, business description, and taxonomy version without vague catch-alls?
2. **Assets:** Are protected datasets, protocols, documents, tokens, or DEKs explicitly mapped?
3. **Scope:** Are `environment`, `tenant`, `service`, `dataDomain`, and external partners specified?
4. **Crypto role:** Is the key classified as DEK, KEK, signing key, HMAC key, agreement key, or recovery key?
5. **Algorithm:** Do algorithm, size/curve, and parameters fit Purpose and security policy?
6. **Allowed operations:** Are Encrypt/Decrypt, Wrap/Unwrap, Sign/Verify, MAC, and DeriveKey scoped strictly to key type?
7. **Business approval:** Who approves requests before sensitive `Sign` or `Unwrap` calls? Can HSM/KMS enforce it?
8. **IAM:** Which principals may invoke exact key/version? Can admins self-grant out-of-purpose permissions?
9. **Enforcement:** Is out-of-purpose usage blocked at both app and KMS/HSM APIs, not merely via naming?
10. **State/cryptoperiod:** Are keys usable only inside valid states and lifetimes, with explicit policies for legacy operations?
11. **Inventory fields:** Are key ID, version, provider resource, owner, custodian, approval, data scope, location, and audit refs complete?
12. **Key material:** Is inventory guaranteed free of plaintext private keys, DEKs, KEKs, HMAC secrets, recovery secrets, and passwords?
13. **Rotation:** Are rotation schedules and migration plans ready for dependent data, tags, signatures, and sessions per Purpose?
14. **Recovery:** Do DEKs/KEKs have backups, rewrap, restore, and retention plans; do signing keys retain historical verification proof?
15. **Cross-purpose reuse:** Do checks catch shared key material across unapproved purposes or mispointed aliases?
16. **Reconciliation:** Are inventory records reconciled against live key resources, IAM grants, certificates, and usage logs?
17. **Audit:** Do logs record `purposeId`, key ID/version, caller, operation, timestamp, outcome, and approvals without exposing secrets?
18. **Incident response:** Do runbooks distinguish DEK/KEK, signing, HMAC, ECDH compromises, and out-of-purpose usage?
19. **Activation/destruction:** Are readiness checks enforced pre-Active and dependency checks pre-Destroyed, never deleting keys on alias flips?
20. **Periodic review:** Do owners periodically attest that Purpose remains accurate against live architecture, policy, and data?

### Takeaways

**Purpose** captures why a key exists and its **approved usage scope** inside a **key inventory**. It is distinct from **algorithm**, **key usage**, **IAM permissions**, **key state**, and **cryptoperiod**, though all must align consistently. A useful inventory tracks **`purposeId`, description, data scope, environment, owner, custodian, key ID/version, allowed operations, approvals, and dependencies**—never secret key material. Across **DEKs/KEKs, signing keys, HMAC, ECDH, and recovery keys**, Purpose governs permissions, auditing, rotation, compromise containment, and historical retention. **Purpose remains passive metadata until enforced through real policies at applications and KMS/HSM.** Dedicated per-purpose keys, frequent reconciliation, and negative misuse testing keep the key lifecycle secure, accountable, and verifiable.
