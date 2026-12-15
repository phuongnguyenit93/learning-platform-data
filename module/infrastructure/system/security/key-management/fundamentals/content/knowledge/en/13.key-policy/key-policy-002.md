# Key naming policy: Governable and auditable naming conventions for cryptographic keys

> **Chapter:** Key policy  
> **Lesson:** Key naming policy  
> **Module:** `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` — understanding and managing the cryptographic key lifecycle from generation, provisioning, storage, usage, rotation, and revocation through destruction; connecting AES/HMAC, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing.

## 1. Problem statement: Key names are not just for readability

Suppose a platform has 40 microservices, three environments (`dev`, `stg`, `prod`), multiple tenants, one KMS, and one HSM. Its resource list contains names like:

```text
key1
key-final
prod-key
aes-secret
payments-new2
customer-john@example.com
backup-key-active
```

When `Payment Service` needs to rotate a key, the operations team struggles to know:

- Which keys belong to production and which are experimental?
- Which keys are for **data encryption**, which for **HMAC**, and which for **digital signatures**?
- Is `payments-new2` a **new key**, an **alias**, or just an arbitrary label?
- When `prod-key` is repointed to another key, which version did older ciphertexts use?
- Who has permission to `Sign`, `Decrypt`, `GenerateMac`, rotate, or disable?
- Do these names leak customer emails, sensitive data, or internal structure?

**Key naming policy** is a set of rules for naming, standardizing, registering, using, and maintaining **governance-meaningful identifiers** for cryptographic keys. The goal is not merely "pretty names," but also to:

1. Identify **environment, usage boundary, owner, and purpose**.
2. Prevent confusion between keys or key versions.
3. Support **key inventory**, rotation, incident response, auditing, and IaC.
4. Reduce the risk of accidentally using a key belonging to another tenant, system, or business domain.
5. Maintain traceability when aliases change or keys are disabled.
6. Avoid leaking sensitive information through names, logs, URLs, and metadata.

> **Key principle:** Key names aid navigation and governance; **they do not inherently create authentication, authorization, or cryptographic guarantees**. A syntactically valid alias does not prove the caller is authorized to use that key.

### Learning objectives

After this lesson, you can:

- Distinguish **logical name**, **alias**, **immutable key ID**, **key version**, **key handle**, **JWK `kid`**, **fingerprint**, and **resource reference**.
- Design a naming grammar with clear **scope, environment, owner, and purpose**.
- Separate stable names from mutable metadata and key versions.
- Write Java 17 code to validate names, parse syntax, and detect duplicates.
- Design a registry and atomic provisioning/rotation flows.
- Avoid risks of **cross-tenant confusion**, alias hijacking, name reuse, wildcard IAM, and information disclosure.
- Connect naming policy to DEK/KEK lifecycles, digital signatures, HMAC, KMS/HSM, and auditing.

---

## 2. First, distinguish six types of identifiers

In practice, the term "key name" can refer to very different concepts.

| Concept | Meaning | Mutable? | Is it a raw key? |
|---|---|---|---|
| **Logical name** | Organization-defined name expressing purpose and scope, e.g., `k1/prod/shared/orders/enc/records`. | Usually kept stable for a usage intent; changes if semantics change. | No. |
| **Alias** | Indirect reference to a key or key version, e.g., an alias for new signing operations. | **Target can change** if platform and policy permit. | No. |
| **Immutable key ID** | Fixed ID identifying a specific key/material or key object. | Should not be reused for another key. | No. |
| **Key version ID** | ID of a material version within a key hierarchy. | Meaning should not change; history must be preserved. | No. |
| **Key handle / resource URI** | Reference issued by an HSM/KMS/provider for an object. | Rules depend on provider; usually a reference, not a secret. | No. |
| **Fingerprint / public key thumbprint** | Value derived from public key data for identification/comparison. | Depends on exact public key and canonicalization method. | Not proof of identity by itself. |

**Do not use these concepts interchangeably.**

For example:

```text
logicalName : k1/prod/shared/orders/enc/order-records
alias       : alias/orders-data-active
keyId       : kms-key-7b3f...       (illustrative)
keyVersion  : version-004
algorithm   : AES-256
purpose     : WRAP_DATA_KEYS
```

Here, the logical name expresses intended usage. The alias can be repointed to a new key version. However, **old ciphertexts must still trace back to the immutable key ID/version that actually protected the DEK**, not merely the current alias.

### 2.1. A logical name is not necessarily a KMS physical name

Different KMS platforms impose different character limits, lengths, resource structures, and renaming capabilities. Organizations should therefore distinguish:

```text
Organization canonical name: k1/prod/shared/orders/wrap/order-deks
Provider-specific alias:     alias/prod/orders/order-deks
Provider key resource:       Immutable URI/ID issued by provider
```

The canonical name is an **internal logical representation**. Never assume a string containing `/` can be sent verbatim to every HSM/KMS. Use an adapter/registry to map the canonical name to a supported physical locator.

### 2.2. Dynamic aliases and immutable IDs

Suppose:

```text
T0: alias/orders-data -> immutableKeyId=key-v3
T1: alias/orders-data -> immutableKeyId=key-v4
```

If historical data records only store `alias/orders-data`, after T1 the system might attempt to open ciphertext with `key-v4` even though it was wrapped under `key-v3`.

Better design:

```text
ciphertext record:
  dataKeyId      = dek-record-104
  wrappingKeyId  = key-v3
  wrappingVersion= material-version-3
  algorithm      = AES-GCM
  wrapMetadata   = ...
```

An alias can select **the key for new creation operations**. Signed/encrypted records should store the **actual immutable reference** needed to verify or decrypt according to the system's format and mechanism.

### 2.3. JWK `kid` is only a key selector

A JWT/JWS header may contain:

```json
{
  "alg": "EdDSA",
  "kid": "signing-2026-q4"
}
```

`kid` helps locate the public key for verification, yet this value is **supplied by the sender inside the untrusted message being verified**. It **does not prove** the key belongs to the issuer or a valid tenant.

The verifier must pin or constrain **issuer, audience, permitted algorithms, and trusted key set**, and only then use `kid` to select within that trusted set. Never turn `kid` into a file path, an arbitrary fetch URL, or a KMS name that lets a client pick any key.

---

## 3. Goals of a good naming policy

### 3.1. Identifiable without leaking secrets

A name may need to express:

- Environment (`dev`, `stg`, `prod`).
- Boundary (`shared`, `tenant`).
- Logical owner/domain (`orders`, `identity`, `billing`).
- Purpose (`enc`, `wrap`, `mac`, `sign`, `agree`).
- Target object or data domain (`records`, `webhooks`, `invoices`).

However, a name **must not contain**:

- Passwords, passphrases, HMAC secrets, raw DEKs/KEKs.
- Private keys, seeds, recovery codes.
- Customer emails, phone numbers, national IDs, account numbers.
- Login tokens or recovery codes.
- Health/financial data or other unnecessary confidential details.
- Sensitive classification labels that unnecessarily expose high-value attack targets.

**Readability** does not mean **stuffing all metadata into the name**.

### 3.2. Easy trust boundary separation

Production and development environments should never accidentally share keys. Including `prod` or `dev` in a name is a helpful governance signal; **IAM, account/project/partition isolation, and key policies** are the layers that actually enforce separation.

Never rely solely on logic like:

```java
if (keyName.contains("prod")) {
    // allow using production key
}
```

A name can be attacker-supplied or confused. **Authenticated identity and resource policy** must determine access.

### 3.3. Stable across rotation

Logical names should be stable for a **role**. For example:

```text
k1/prod/shared/orders/wrap/order-deks
```

still expresses "key wrapping order service DEKs" when transitioning from version `v3` to `v4`.

Do not set a stable name to:

```text
orders-aes256-key-v3-current-final
```

and edit it on every rotation cycle. That couples configuration to versions, risks downtime, and quickly turns strings like `current` and `v3` contradictory.

### 3.4. Historically traceable

A key inventory must answer:

- Which logical names are currently active?
- Which key ID/version does an alias point to?
- Which ciphertexts, signatures, or messages depend on older versions?
- Who approved the most recent alias switch?
- At the time of an incident, which key was the alias pointing to?

Names must link to a **history-aware registry**, not be recomputed from current config and retroactively applied to old data.

### 3.5. Clear grammar, validation, and ownership

Do not let every team invent 10 different structures:

```text
prod-order-key
Orders_PROD_AES
key/order/data
customer-key-2026-final
prd_k_orders
```

Enforce a **standard syntax/version** and clear name registration rules. Apply this policy at resource provisioning time, not only when exporting audit reports.

---

## 4. Proposed logical name grammar

Consider an **illustrative** convention for an organization:

```text
k1/<environment>/<scope>/<owner>/<purpose>/<resource>
```

Explanation:

| Segment | Meaning | Example |
|---|---|---|
| `k1` | **Naming schema** version, not key material version. | `k1` |
| `environment` | Deployment environment/trust boundary. | `dev`, `stg`, `prod` |
| `scope` | Applicability scope type. | `shared`, `tenant` |
| `owner` | Workload/domain or opaque tenant identifier per scope. | `orders`, `identity`, `tnt-8f3a` |
| `purpose` | Cryptographic operation class allowed by policy. | `enc`, `wrap`, `mac`, `sign`, `agree` |
| `resource` | Distinguishes object groups/data streams per purpose. | `records`, `webhooks`, `invoices` |

Examples:

```text
k1/prod/shared/orders/enc/order-records
k1/prod/shared/orders/wrap/order-deks
k1/prod/shared/billing/mac/partner-webhooks
k1/prod/shared/identity/sign/service-tokens
k1/prod/shared/edge/agree/tls-sessions
k1/stg/shared/orders/enc/order-records
k1/prod/tenant/tnt-8f3a/enc/documents
```

**These are logical names, not valid syntax across every KMS API.** Provider-specific mappings determine actual aliases/handles.

### 4.1. Character rules

To minimize ambiguity across runtimes, shells, YAML, URLs, SQL, IAM, and registries, an example rule set specifies:

- Only lowercase ASCII `a-z`, digits `0-9`, and hyphens `-`.
- Segments separated by `/` at the logical schema level.
- Non-empty segments starting with a letter or digit.
- No whitespace, underscores, dots, `..`, or control characters.
- No Unicode, avoiding look-alike (*homoglyph*) strings or inconsistent normalization.
- Fixed maximum lengths per segment and full name; in this example, flexible segments are at most 32 characters.
- Enforce casing via **canonical form checks**, rather than silently lowercasing arbitrary input.

An approximate regex for free-form segments:

```regex
[a-z0-9](?:[a-z0-9-]{0,30}[a-z0-9])?
```

Regex only validates **syntax**. It cannot verify whether a name belongs to the right tenant, has the right purpose, or contains sensitive information. Business validation and a registry are required.

### 4.2. `k1` is the convention version, not `keyVersion`

Suppose:

```text
logicalName = k1/prod/shared/orders/wrap/order-deks
schemaVersion = k1
keyId = immutable-kms-id-27...
materialVersion = 5
```

Here:

- `k1` describes the **naming specification**.
- `materialVersion=5` describes the **actual key material**.
- `keyId` describes the **specific key object** issued by the key management system.
- `alias` can map logicalName to an active key/version.

Upgrading the policy grammar to `k2` does not mean every DEK must rotate immediately. Name migration and key material migration are **two separate activities**, even when coordinated.

### 4.3. Should algorithm name or key length appear in the logical name?

**Not necessarily, and for stable aliases it should generally be avoided.**

For example:

```text
k1/prod/shared/orders/enc/order-records
```

indicates purpose without hard-coding `AES-256` into the name. `algorithm`, `keyLengthBits`, `mode`, and `parameterSet` belong in **verifiable metadata**.

Reasons:

1. You can migrate from one mechanism/parameter set to another under policy.
2. An alias can point to new key material with a more appropriate size.
3. Algorithm and mode are technical details that should come from a trusted source.
4. A string like `aes256` becomes misleading when the underlying key changes.

If a **trust boundary or protocol** requires names to distinguish two algorithm classes running in parallel, a governed segment/label may be added. That decision requires explicit design so nobody mistakes an alias for being immutable.

### 4.4. Should region/account appear in the name?

Yes, if they are genuinely part of **namespace uniqueness**. Consider:

- Does the KMS resource URI already include project/account/region?
- Must the name be portable across DR regions?
- Can the region change while the key role stays the same?
- Is name reuse across regions allowed or disallowed?
- Must key material be separated by region for data residency or policy?

One approach stores `environment`, `region`, `account/project`, and `tenant` in **separate registry columns**, placing a unique constraint on the full namespace. Avoid duplicating everything into the logical string if it produces overly long, hard-to-migrate names.

---

## 5. Purpose catalogs must bind to cryptographic behavior

Short codes in `purpose` keep structure stable, yet **each code must have a clear definition**.

| Purpose | Suggested meaning | Typical algorithm/key | Do not confuse with |
|---|---|---|---|
| `enc` | Encrypting application data. | AES-GCM DEK or key used for direct encryption per policy. | Digital signing and HMAC. |
| `wrap` | Wrapping/unwrapping DEKs. | KEK in KMS/HSM. | DEKs encrypting content directly. |
| `mac` | Generating/verifying MACs. | HMAC-SHA-256 key. | Publicly verifiable signatures. |
| `sign` | Creating and/or verifying digital signatures. | Ed25519, ECDSA, RSA-PSS. | AES decryption or RSA-OAEP transport. |
| `agree` | Key agreement/establishment with peers. | X25519/ECDH or selected mechanism. | Digital signatures if key roles differ. |

In production, add policy-approved groups such as `transport`, `auth`, `derive`, or classify by **allowed operations** instead of a single word. For instance, a `sign` key may have:

```text
allowedOperations = [SIGN]
verificationPublicKeyOperations = [VERIFY]
```

Meanwhile, a `wrap` key might permit KMS operations `Encrypt`, `Decrypt`, `ReEncrypt`, yet **only for wrapping DEKs** per application policy, not arbitrarily decrypting tenant payloads.

### 5.1. Names do not determine algorithms

`sign` only states purpose. To know whether the actual key is RSA-PSS or Ed25519, the inventory must record:

```text
algorithm = Ed25519
parameterSet = Ed25519
keyPurpose = DIGITAL_SIGNATURE
signaturePolicy = ...
```

Similarly, `enc` does not prove ciphertexts use AEAD or proper nonces/AAD. **Naming policy does not replace cryptographic policy.**

### 5.2. Name DEKs and KEKs separately

For example:

```text
k1/prod/shared/orders/enc/order-records     # logical group for DEKs
k1/prod/shared/orders/wrap/order-deks       # KEK for wrapping DEKs
```

The inventory may record:

```text
DEK:  keyId=dek-916, logicalName=.../enc/order-records
KEK:  keyId=kek-33, logicalName=.../wrap/order-deks
Relation: dek-916 wrappedBy kek-33 version=5
```

When rotating the KEK, only replace the DEK wrapper when allowed; **do not automatically assume DEKs changed**. If a raw DEK leaks, consider generating a new DEK and re-encrypting data, rather than renaming or rewrapping and claiming security is restored.

---

## 6. Naming policy and key inventory must go together

A logical name is meaningful only when the registry preserves **relationships among names, actual keys, and historical states**.

### 6.1. Recommended metadata schema

| Field | Example | Guarantees required |
|---|---|---|
| `logicalName` | `k1/prod/shared/orders/enc/order-records` | Canonical, unique within the chosen namespace. |
| `namingSchemaVersion` | `k1` | Do not confuse with material key version. |
| `environment` | `prod` | Derived from trusted tenant/project/workload context. |
| `scope` | `shared` | Key ownership boundary. |
| `ownerId` | `orders-team` | Has an accountable owner and approver. |
| `tenantId` | Opaque identifier or `null` | Never use email/PII; bind to actual tenant. |
| `purpose` | `enc` | Tied to allowed operations. |
| `algorithm` | `AES` | Read/verified from actual KMS/HSM/source. |
| `keyLengthBits` | `256` | Includes unit and appropriate length kind. |
| `keyId` | Immutable KMS/HSM ID | Never reused to point to a different key. |
| `keyVersion` | `version-5` | Records actual material version. |
| `providerRef` | KMS resource path/handle | Never treat a dynamic alias as an immutable version. |
| `alias` | Active key alias | Maintains target change history. |
| `keyState` | `ACTIVE`/`DISABLED` | Do not encode state by renaming keys. |
| `origin` | `HSM_GENERATED` | Key creation/import source. |
| `exportPolicy` | `NON_EXPORTABLE` | Enforced by provider/IAM. |
| `createdAt`, `rotateBy` | ISO 8601 UTC | Dedicated lifecycle tracking info. |
| `policyVersion` | `key-policy-2026-v1` | Enables auditing policy at creation/change time. |
| `lastVerifiedAt` | ISO 8601 UTC | Evidence of metadata reconciliation. |

### 6.2. Example JSON record

```json
{
  "logicalName": "k1/prod/shared/orders/wrap/order-deks",
  "namingSchemaVersion": "k1",
  "environment": "prod",
  "scope": "shared",
  "ownerId": "orders-team",
  "tenantId": null,
  "purpose": "wrap",
  "algorithm": "AES",
  "keyLengthBits": 256,
  "keyId": "kms-immutable-key-074",
  "keyVersion": "material-v5",
  "providerRef": "kms://example/key/074",
  "alias": "alias/orders-data-active",
  "keyState": "ACTIVE",
  "origin": "KMS_GENERATED",
  "exportPolicy": "NON_EXPORTABLE",
  "createdAt": "2026-04-01T00:00:00Z",
  "rotateBy": "2027-04-01T00:00:00Z",
  "policyVersion": "key-policy-example-v1"
}
```

This is **illustrative data only**, not a specific vendor's API format.

### 6.3. Do not encode state in names

Names like these cause confusion:

```text
orders-key-active
orders-key-old
orders-key-new
orders-key-final
orders-key-retired
```

Once rotation happens, "new" and "old" flip meaning. A `DISABLED` key version may still be retained for historical verification, and the name "old" tells you nothing about current policy.

**Right:** put state in `keyState`, `allowedOperations`, `activeFrom`, `disableAt`, `destroyAfter`, or event logs; let the name describe a **stable function**.

### 6.4. Names are not credentials

Do not use a logical name as a secret or sole condition for access:

```text
Knowing "k1/prod/shared/payments/sign/receipts"
does not mean permission to call Sign.
```

Likewise, a name containing `prod` provides no guarantee that the request actually came from production. Authentication + authorization + infrastructure environment are the source of truth.

---

## 7. Name uniqueness rules and preventing tenant confusion

### 7.1. Uniqueness scope must be declared

The same name string could collide across two providers or accounts. Decide whether uniqueness is:

```text
globally across the organization?
per environment?
per cloud account/project?
per region?
per tenant?
per provider?
```

For example, a registry conceptual unique constraint:

```sql
UNIQUE (organization_id, environment, scope, logical_name)
```

Even if `logical_name` already encodes environment and scope, redundant columns can help **reconcile consistency**, provided the two fields are never allowed to conflict.

### 7.2. Opaque tenant identifiers

Do not name keys like:

```text
k1/prod/tenant/nguyen.van.a@gmail.com/enc/documents
```

Instead, use a tenant identifier **without direct PII**:

```text
k1/prod/tenant/tnt-8f3a/enc/documents
```

`tnt-8f3a` is only an example string. In practice, use an identifier that is **sufficiently unique and registry-managed**. An opaque ID can still be linkable to a user or business, so it **is not absolute anonymization**; read access to the inventory must still be controlled.

### 7.3. Tenant confusion / confused deputy

Suppose a client sends:

```json
{
  "tenantId": "tenant-b",
  "keyName": "k1/prod/tenant/tenant-b/enc/documents"
}
```

The server authenticates a principal of `tenant-a` yet directly uses the client-supplied keyName. Even though the keyName is syntactically valid, the server could **access another tenant's key** if IAM is overly broad.

Remediation:

1. Authenticate the principal and determine the authorized tenant **from a trusted source**.
2. Server constructs or resolves the logical name from the authenticated tenant.
3. Verify ownership/allowed operations in the registry and KMS policy.
4. Only then perform encrypt/decrypt/wrap/sign.
5. Audit principal, tenant, logicalName, immutable key ID, and outcome.

**Never let attacker input directly select a provider key object with privileges beyond their scope.**

### 7.4. What is the risk of reusing old names?

If a key is deleted and its old name is immediately assigned to an entirely different key, cached configs, old ciphertexts, audit logs, or backups can point to the wrong key.

Use a **tombstone/reservation**:

```text
logicalName = k1/prod/shared/orders/wrap/order-deks
state = RETIRED
reservedUntil = per retention policy
```

Allow reuse only with an explicit, governed decision, and never reuse an **immutable key ID** for different key material. For high-assurance systems, consider never reusing logical names tied to sensitive purposes.

---

## 8. Aliases and rotation: keeping names stable while history stays accurate

### 8.1. Alias switching diagram

```mermaid
flowchart TB
    Alias["Logical name / stable alias"] -->|"T0"| V3["Key material v3"]
    Alias -->|"T1"| V4["Key material v4"]
    V3 --> Old["Historical ciphertexts/signatures"]
    V4 --> New["New creation operations"]
    Old --> Registry["Registry stores immutable key reference"]
    New --> Registry
```

This diagram illustrates target switching over time; **it does not mean an alias points to two keys simultaneously**. The system audits every target change and preserves historical bindings.

### 8.2. Recommended rotation workflow

1. Registry identifies logicalName, active key ID/version, owner, and dependencies.
2. Approve rotation based on policy and risk.
3. Create the new key in KMS/HSM or a controlled process.
4. Verify algorithm, purpose, key length, key origin, and allowed operations.
5. Add an **immutable key version record** for the new key.
6. Test key operations in an authorized environment/with test data.
7. Switch the alias/active pointer **conditionally and with auditing**.
8. Ensure applications use the new version for **new creation** operations.
9. Retain or migrate historical ciphertexts/signatures per actual mechanisms.
10. Block discontinued operations on the old key; destroy only after dependencies and retention are addressed.

### 8.3. Do not treat alias switching as re-encryption

For example:

```text
alias/orders-wrap -> KEK-v3
alias/orders-wrap -> KEK-v4
```

This **does not prove** that DEKs have been rewrapped under `KEK-v4`, and certainly **does not prove** data encrypted with DEKs changed algorithms or key sizes.

Distinguish:

- **Alias cutover:** pointing a logical name to a new target.
- **DEK rewrap:** unwrapping a DEK with the old KEK and wrapping it under the new KEK.
- **DEK rotation:** generating a new DEK.
- **Data re-encryption:** decrypting and re-encrypting payload under a new DEK.
- **Signing-key rotation:** publishing a new public key/certificate while preserving verification of old signatures.

Each action must be represented by events and dependency metadata, never equated to changing a name string.

### 8.4. Alias cutover must be atomic

If two pipelines concurrently generate keys for one logicalName, use a registration lock or conditional update:

```text
EXPECTED: active key = v3
UPDATE:   active key = v4
REJECT:   if active key is already v5 or registry version changed
```

Avoid cases where pipelines A and B both think they activated the new version, leaving regions running different keys unintentionally.

### 8.5. Retiring old keys and long-term evidence

In digital signatures, historical public keys/certificates may still be needed for verification. In encryption, old private/secret keys may be needed to decrypt unmigrated backups.

Naming policy must allow immutable versions to coexist with independent states:

```text
logicalName -> activeVersion = v4
v3 -> allowedOperations = [VERIFY_HISTORICAL] (if applicable)
v4 -> allowedOperations = [SIGN_NEW, VERIFY]
```

This is illustrative only. Never repurpose an old signing key for decryption, and never escalate historical verification permissions into new signing permissions.

---

## 9. Key naming policy cannot replace IAM

### 9.1. Authorization must rely on resources and trusted identities

A system with clean names but overly broad IAM remains dangerous:

```text
Allow principal "any-service" to use Sign/Decrypt for "k1/prod/*"
```

Restrict permissions by:

- Actual principal/workload identity.
- Environment/account/project, tenant, and region where applicable.
- Immutable key ID or registry-verified key resource.
- Operation (`Sign`, `Verify`, `GenerateMac`, `Encrypt`, `Decrypt`, `ReEncrypt`, `ScheduleDeletion`).
- Provider-supported context/conditions securely configured.
- Approvals and separation of duties for administrative actions.

Never use wildcards in names as automatic proof that every matching resource should be accessible.

### 9.2. Alias hijacking risk

If someone authorized to edit aliases—but lacking signing permissions—can point a signing alias to a different key, they can cause identity confusion or service disruption.

Therefore, permissions to **create aliases**, **modify aliases**, **delete aliases**, and **invoke cryptographic operations** must be separated according to the threat model.

A trusted signing key does not merely have a name:

```text
k1/prod/shared/identity/sign/tokens
```

it requires mapping **issuer -> public key/certificate -> immutable key ID**, signing policy, and audit. Verifiers must never trust a request-supplied dynamic alias to determine the signer.

### 9.3. Encryption context and AAD

With AEAD or KMS encryption context, metadata can be bound such as:

```text
tenantId
purpose
objectId
algorithmVersion
```

These values must be built from **authenticated/authorized context**, following canonicalization rules.

**Key names do not replace AAD.** Including a logicalName in AAD can support domain separation in a protocol, yet consider **rename/alias migration**: if AAD binds to a mutable name, an uncontrolled rename can render ciphertexts undecryptable. Immutable identifiers and trusted object context are usually better suited for protecting historical data.

### 9.4. Never use an alias as an identity authentication source

A header containing:

```text
X-Key-Alias: k1/prod/shared/payments/sign/receipts
```

is merely a sender-asserted claim. The server cannot conclude the request came from `Payment Service` based on this header alone. It must verify the signature, public key/trust registry, freshness, and authorization.

---

## 10. Multi-KMS/HSM compatibility and provider constraints

### 10.1. Separate canonical names from provider locators

An organization may operate across multiple systems:

```text
Canonical logical name:
    k1/prod/shared/orders/wrap/order-deks

Provider A resource:
    providerA://.../key/immutable-123

Provider B key version:
    providerB://.../cryptoKeys/orders/cryptoKeyVersions/7

HSM object:
    partition-id + object handle + key label
```

The names and locators above are **conceptual illustrations**; each vendor has its own real syntax and API.

Adapters must ensure they:

- Never lose owner/tenant/purpose meaning.
- Never silently truncate names in a way that merges two distinct names into one.
- Never replace `/` or `-` in a way that causes collisions.
- Never convert uppercase/lowercase inconsistently.
- Never allow attackers to inject raw URLs or locators outside an allowlist.
- Can query key length/algorithm metadata from the provider without exporting private/secret keys.

### 10.2. Providers may disallow renaming

An HSM/KMS object may have labels, aliases, or resource names with different constraints. Not every object can be renamed in-place.

To change conventions, you can:

1. Create a new logical name in the registry.
2. Link it to the existing immutable key ID **when policy allows**.
3. Migrate clients/configs to the new logical name per plan.
4. Keep the old alias temporarily or tombstone it; log audit events.
5. Do not change key material solely because a display name changed.
6. Verify ciphertexts/signatures and backups before removing old locators.

### 10.3. Avoid non-portable provider prefixes

One system may support aliases prefixed with `alias/`, another ties key names to project/location, and an HSM uses slot/object handles.

Accordingly, this document uses `k1/...` as a **logical namespace**, without claiming that string is usable directly in any specific KMS.

### 10.4. BYOK, imports, and external keys

With **BYOK (Bring Your Own Key)** or imported keys, a logicalName does not prove:

- The key was generated from an adequate entropy source.
- Key length/algorithm were verified.
- How many key copies exist in external systems.
- Whether raw private/secret keys were exposed.
- Whether ownership/authorization verification completed.

The registry must store `origin`, `importEventId`, `algorithm`, `keySpec`, `exportPolicy`, and reconciliation evidence from trusted sources. Never assume all validly named keys share the same protection level.

---

## 11. Java 17: Validator and parser for logical key names

The following example establishes an **illustrative logical naming rule**:

```text
k1/<env>/<scope>/<owner>/<purpose>/<resource>
```

The handler:

- Accepts only environments `dev`, `stg`, `prod`.
- Accepts only scopes `shared`, `tenant`.
- Accepts only purposes `enc`, `wrap`, `mac`, `sign`, `agree`.
- Rejects arbitrary strings containing spaces, Unicode characters, dots, internal slashes, or excessive length.
- Validates **exactly 6 segments**.
- Keeps names in canonical form; never silently rewrites invalid input.
- Uses an illustrative registry to demonstrate uniqueness; stores no key material.

**Code alone cannot detect all PII or validate tenant ownership.** Review input data, policies, and application-level authorization.

```java
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Pattern;

public final class KeyNamingPolicyDemo {
    private static final String PREFIX = "k1";
    private static final Pattern SEGMENT =
            Pattern.compile("[a-z0-9](?:[a-z0-9-]{0,30}[a-z0-9])?");
    private static final Set<String> ENVS =
            Set.of("dev", "stg", "prod");
    private static final Set<String> SCOPES =
            Set.of("shared", "tenant");
    private static final Set<String> PURPOSES =
            Set.of("enc", "wrap", "mac", "sign", "agree");

    private KeyNamingPolicyDemo() {}

    public record KeyName(
            String env,
            String scope,
            String owner,
            String purpose,
            String resource) {

        public KeyName {
            requireAllowed(env, ENVS, "env");
            requireAllowed(scope, SCOPES, "scope");
            requireSegment(owner, "owner");
            requireAllowed(purpose, PURPOSES, "purpose");
            requireSegment(resource, "resource");

            if (scope.equals("tenant") && !owner.startsWith("tnt-")) {
                throw new IllegalArgumentException(
                        "Tenant scope requires opaque tenant ID");
            }
            if (scope.equals("shared") && owner.startsWith("tnt-")) {
                throw new IllegalArgumentException(
                        "Shared scope must use workload/domain owner");
            }
        }

        public String canonical() {
            return String.join(
                    "/", PREFIX, env, scope, owner, purpose, resource);
        }

        public static KeyName parse(String input) {
            if (input == null || input.length() > 200) {
                throw new IllegalArgumentException("Invalid name length");
            }
            String[] fields = input.split("/", -1);
            if (fields.length != 6 || !PREFIX.equals(fields[0])) {
                throw new IllegalArgumentException(
                        "Expected k1/env/scope/owner/purpose/resource");
            }
            KeyName name = new KeyName(
                    fields[1], fields[2], fields[3],
                    fields[4], fields[5]);
            if (!name.canonical().equals(input)) {
                throw new IllegalArgumentException(
                        "Noncanonical key name");
            }
            return name;
        }
    }

    private static void requireAllowed(
            String s, Set<String> allowed, String field) {
        requireSegment(s, field);
        if (!allowed.contains(s)) {
            throw new IllegalArgumentException(
                    "Unsupported " + field);
        }
    }

    private static void requireSegment(String s, String field) {
        if (s == null || !SEGMENT.matcher(s).matches()) {
            throw new IllegalArgumentException(
                    "Invalid " + field);
        }
    }

    // Illustrative registry: this key ID is metadata ID, NOT a raw key.
    public static final class KeyNameRegistry {
        private final Map<String, UUID> ids =
                new ConcurrentHashMap<>();

        public UUID reserve(KeyName keyName) {
            UUID candidate = UUID.randomUUID();
            UUID old = ids.putIfAbsent(
                    keyName.canonical(), candidate);
            if (old != null) {
                throw new IllegalStateException(
                        "Logical key name already reserved");
            }
            return candidate;
        }

        public UUID lookup(KeyName keyName) {
            return ids.get(keyName.canonical());
        }
    }

    public static void main(String[] args) {
        KeyNameRegistry registry = new KeyNameRegistry();

        KeyName enc = KeyName.parse(
                "k1/prod/shared/orders/enc/order-records");
        KeyName wrap = KeyName.parse(
                "k1/prod/shared/orders/wrap/order-deks");

        registry.reserve(enc);
        registry.reserve(wrap);
        System.out.println("Valid ENC: " + enc.canonical());
        System.out.println("Valid WRAP: " + wrap.canonical());
        System.out.println("ENC registered: "
                + (registry.lookup(enc) != null));

        try {
            KeyName.parse("k1/prod/shared/orders/ENC/order-records");
            throw new IllegalStateException(
                    "Uppercase should be rejected");
        } catch (IllegalArgumentException expected) {
            System.out.println("Uppercase rejected: true");
        }

        try {
            registry.reserve(enc);
            throw new IllegalStateException(
                    "Duplicate should be rejected");
        } catch (IllegalStateException expected) {
            System.out.println("Duplicate rejected: true");
        }
    }
}
```

### 11.1. Expected output

```text
Valid ENC: k1/prod/shared/orders/enc/order-records
Valid WRAP: k1/prod/shared/orders/wrap/order-deks
ENC registered: true
Uppercase rejected: true
Duplicate rejected: true
```

The output above is **expected per the example logic**, not a claim of having compiled or executed it across all JDKs.

### 11.2. Why not call `toLowerCase()` automatically?

If the server silently rewrites:

```text
K1/PROD/Shared/Orders/ENC/Records
```

into a different name, systems may log inconsistent inputs and canonical IDs. For **security identifiers**, accepting only an explicit canonical form is generally easier to audit.

`Locale` is imported in the example solely to highlight that **locale-dependent case folding is unnecessary**; in real code, drop unused imports. What matters is **rejecting non-conforming input** instead of silently "fixing" key identifiers.

### 11.3. Why is `UUID.randomUUID()` in the registry not a DEK?

`UUID` in the example is used solely as a **simulated metadata identifier**. It **must never be used as an AES key, HMAC key, or recovery secret**. When generating cryptographic key material, use **`KeyGenerator`, a securely configured `SecureRandom`, or KMS/HSM APIs** appropriate for the algorithm/purpose.

A production key registry must obtain the **real immutable key ID from the KMS/HSM**, record full mappings, and use transactions/persistence. Never replace a KMS key ID with an internal UUID without storing the relationship between them.

### 11.4. Demo limitations

- The registry is in-memory only; it lacks distributed uniqueness, HA, backups, migration, event sourcing, or multi-service transaction concurrency.
- `tenant` scope only checks a prefix; **it does not verify the tenant ID belongs to the caller**.
- Regex does not detect indirect PII or names revealing business sensitivity.
- It does not validate provider-specific reserved words, max lengths, or adapter normalization.
- It omits KMS metadata, allowed operations, lifecycle, key versions, and alias pointers.
- It omits tenant/workload authentication, authorization, approvals, or auditing.
- Do not use `UUID.randomUUID()` as key material.
- It lacks `CreateKey` API idempotency controls and post-timeout retry handling.

This is a **lesson on naming policy**, not a complete KMS or IAM system.

---

## 12. Registering names in the provisioning workflow

### 12.1. Standard flow diagram

```mermaid
flowchart TD
    R["Key creation request"] --> Auth["Authenticate principal + check permissions"]
    Auth --> Parse["Validate canonical logicalName"]
    Parse --> Policy["Check env/scope/owner/purpose, PII, and algorithm policy"]
    Policy --> Reserve["Reserve unique name in registry"]
    Reserve --> Create["KMS/HSM CreateKey per key spec"]
    Create --> Confirm["Read back provider metadata/key ID"]
    Confirm --> Persist["Persist immutable key version + mapping"]
    Persist --> Alias["Set conditional alias/cutover"]
    Alias --> Audit["Audit, owner, rotation schedule"]
```

Note: there is no default atomic transaction **spanning KMS and a database**. If key creation succeeds in KMS yet fails when writing to the registry, a state machine is needed to reconcile rather than creating keys repeatedly on every retry.

### 12.2. Provisioning state machine

For example:

```text
REQUESTED
  -> NAME_RESERVED
  -> KEY_CREATED
  -> METADATA_VERIFIED
  -> ACTIVE
```

On failure:

```text
NAME_RESERVED -> FAILED_RETRYABLE
KEY_CREATED   -> RECONCILE_REQUIRED
```

Store provider operation IDs/resource IDs and use an **idempotency token** if the API supports it. A job may succeed in creating a new key while losing the response; blind retries can create extra keys outside inventory.

### 12.3. Approving names and purposes

Checking regex is not enough. Someone authorized to create keys in `dev` is not automatically allowed to register:

```text
k1/prod/shared/payments/sign/settlement
```

Creating this name requires:

- Permitted environment.
- Appropriate owner.
- Digital signing purpose matching the workload role.
- Policy-approved algorithm/size.
- Accountable person identifier and rotation window.
- Approval or separation of duties when needed.
- Revocation plan and evidence retention if it is a signing key.

### 12.4. IaC and GitOps

An infrastructure-as-code declaration might contain:

```yaml
logicalName: k1/prod/shared/orders/wrap/order-deks
requestedPurpose: wrap
requestedAlgorithm: AES
requestedKeyBits: 256
owner: orders-team
rotationPolicyRef: key-rotation-standard
```

**Never include raw key material** in IaC. The pipeline must verify actual metadata post-provisioning, check for drift, and never automatically replace a key simply because a label changed.

Managing `imported key material`, BYOK, and lifecycle deletion requires dedicated approvals/runbooks. Replacing a key can impact backup ciphertexts invisible to Terraform/CI.

---

## 13. Detecting name collisions and drift

### 13.1. Common collision patterns

- Two teams register the same logicalName.
- The system lowercases names and collapses two names into one.
- An adapter truncates strings due to provider length limits.
- Stripping `/` or `-` during normalization makes two names collide.
- Using identical names across two regions when the registry ignores region.
- A staging `active` alias accidentally points to a production key.
- Reusing an old `keyId` after key material was destroyed.
- Caching the logicalName -> key ID mapping too long after alias cutover.

### 13.2. Controls

1. Logical names use a canonical grammar.
2. Uniqueness constraints and atomic reservation per namespace.
3. Provider adapters reject any conversion that causes collisions.
4. Periodic reconciliation of **logicalName -> provider key ID/version**.
5. Audit all changes to aliases, scope, owner, and allowed operations.
6. Versioned/TTL caches with rotation-triggered invalidation.
7. Never reuse names/immutable IDs outside policy.
8. Check ciphertext dependencies before disabling/deleting.

### 13.3. Example of drift to detect

```text
Registry:
  k1/prod/shared/orders/wrap/order-deks
  -> immutableKeyId=key-5

Provider:
  alias/orders-wrap
  -> immutableKeyId=key-6
```

This is **drift**, not a reason to silently update the registry to match the provider. You must:

- Check who changed the alias and under which approval.
- Verify key length, purpose, policy, account/region.
- Identify operations that used `key-6` during the drift window.
- Restore or approve the new state per runbook.
- Record the timeline and investigation evidence.

---

## 14. Privacy and defense via naming policy

### 14.1. Key names often appear across many surfaces

Even when key material is protected inside an HSM, **names/aliases** may appear in:

- Cloud consoles and asset inventories.
- IAM policies.
- API logs/traces.
- CI/CD logs.
- Billing/usage metadata.
- URLs/resource URIs.
- Tickets, dashboards, and alerts.
- Partner exports or compliance reports.

Never treat key names as a place to store sensitive data or secrets. An attacker with read access to an asset list can learn architecture details from names, so **names should convey governance meaning without exposing unnecessary details**.

### 14.2. Overly descriptive names also carry risk

Avoid examples like:

```text
k1/prod/tenant/customer-anna-ssn-.../enc/medical-records
```

This name leaks PII and highly sensitive data categories. Substitute an opaque tenant ID and approved label, using access-controlled registry metadata to store owner/business entity details.

### 14.3. An opaque ID is not encryption

```text
tnt-a82d
```

does not directly expose an email, yet it can still correlate data if multiple logs share the same ID. To reduce tracking and disclosure risk, apply read-access restrictions, retention limits, pseudonymization practices, and environment separation.

### 14.4. Preventing injection/path traversal

If logicalName is used to build file paths, object names, or URLs, inputs such as:

```text
../../private-key
prod/../stg/...
%2fadmin%2fkeys
```

can cause path traversal or canonicalization confusion if handled poorly. Validators should **reject characters outside an allowlist** and always resolve logical names to provider references via a verified registry, never concatenating directly into critical paths or endpoints.

Similarly, never let users supply a complete locator and have the server call arbitrary KMS URLs; depending on architecture, this risks SSRF or confused deputy attacks.

---

## 15. Managing keys across the lifecycle with stable names

| Phase | What naming policy must do | Mistakes to avoid |
|---|---|---|
| **Creation** | Assign canonical name, unique reservation, owner, purpose, and metadata. | Creating keys and arbitrarily naming them `key-final`. |
| **Provisioning** | Map logicalName to immutable key ID and usage rights. | Trusting client-supplied keyName as proof of access rights. |
| **Storage** | Link DEK/KEK, ciphertext, versions, and alias history. | Storing only current alias, losing history. |
| **Usage** | Controlled resolution, log actual key ID/version, enforce authz. | Using dynamic alias to decrypt historical data lacking metadata. |
| **Rotation** | Conditional alias cutover, clear active pointer, keep old key versions. | Manually renaming `"new"` to `"old"`. |
| **Revocation** | Update state/allowed ops, revoke related sessions/grants. | Only appending `-disabled` suffix while IAM still permits use. |
| **Destruction** | Check dependencies, retention, tombstone, and audit. | Reusing names/IDs or deleting keys still needed to decrypt/verify. |

### 15.1. Logical names must not dictate cryptoperiod

`/v1`, `2026`, or `active` in a name do not replace fields like:

```text
createdAt
activatedAt
rotateBy
disableAt
destroyAfter
lastUsedAt
```

Key policy must rely on time, security level, usage volume, protected data, and compromise risk. Policy itself must be versioned independently for auditing.

### 15.2. Keeping names stable across passphrase changes

If a DEK is wrapped by a KEK derived from a passphrase, the user may change the passphrase and **rewrap the same DEK**. The data's logicalName can stay the same while `wrappedDekVersion`, KDF parameters, and KEK metadata change.

Do not generate a new logicalName every time a user changes a passphrase unless application/policy design explicitly requires it. However, revoke old wrappers on copies within your control.

### 15.3. Never use naming to disguise key compromise

If a raw DEK leaks, switching an alias from:

```text
k1/prod/shared/orders/enc/records-old
```

to:

```text
k1/prod/shared/orders/enc/records-new
```

does nothing to restore secrecy of the old DEK. Replace the key material and affected data according to risk scope, and investigate exposed copies/ciphertexts.

---

## 16. Case study: Naming convention for a multi-tenant sales platform

### 16.1. Context

A sales platform manages:

- AES DEKs for order data.
- KMS KEKs for wrapping DEKs.
- HMAC keys authenticating partner webhooks.
- Ed25519/RSA signing keys for invoices and tokens.
- TLS private keys or workload authentication keys.
- Recovery keys and backup data.
- Dev/staging/production across multiple tenants.

The system currently has names like:

```text
prod-key
orders-256
payments-key-final
webhook-secret-tenant-email@example.org
new-jwt-private-2026
```

Weaknesses: lacks stable semantics, lacks tenant namespace, leaks email in name, confuses key version with key purpose.

### 16.2. Proposed naming policy model

| Resource | Illustrative logical name | Role |
|---|---|---|
| Orders data | `k1/prod/shared/orders/enc/order-records` | DEK group protecting order content |
| Orders KEK | `k1/prod/shared/orders/wrap/order-deks` | KMS KEK protecting DEKs |
| Payment webhook | `k1/prod/shared/billing/mac/partner-webhooks` | HMAC key per partner/credential registry |
| Token signing | `k1/prod/shared/identity/sign/service-tokens` | Signing key for tokens |
| Invoice signing | `k1/prod/shared/billing/sign/invoices` | Invoice signing key |
| Tenant documents | `k1/prod/tenant/tnt-8f3a/enc/documents` | DEK group for authenticated tenant |

In practice, a `partner-webhooks` label is too broad if multiple partners share **the same raw HMAC key**. Use a per-partner registry/credential ID level:

```text
Logical key group: k1/prod/shared/billing/mac/partner-webhooks
Credential ID: partner-07
Immutable HMAC key ID: hmac-key-7v2
```

Or create separate logical names per credential with `resource` set to an opaque partner ID fitting naming limits. The goal is **each trust boundary has distinct permissions and key material**, never letting a group name become an excuse to share secrets across partners.

### 16.3. Registry and flow

```mermaid
flowchart TD
    Request["Service request with authenticated principal"] --> Registry["Canonical key registry"]
    Registry --> IAM["Scope / operation authorization"]
    IAM --> Resolve["Resolve logicalName to immutable key ID"]
    Resolve --> KMS["KMS/HSM operation"]
    KMS --> Audit["Audit key ID/version, principal, action"]
    Resolve --> Record["Data record stores actual version used"]
```

**Do not allow** a request from tenant A to specify tenant B's keyName and invoke KMS if the workload holds overly broad KMS permissions. The server must authenticate the tenant and enforce mapping constraints.

### 16.4. Signing key replacement flow

1. `identity/sign/service-tokens` currently points to Ed25519 key material `v3`.
2. Create key `v4`, verify metadata and public key distribution.
3. Record `v4` in registry; obtain key switch approval per policy.
4. Switch alias to `v4` for **new** tokens.
5. Old tokens continue verifying with `v3`'s corresponding public key for the required window.
6. Stop signing with `v3`; ensure `kid` resolves **only within the trusted key set**.
7. Stop verifying `v3` once the policy window ends; retain audit/evidence per obligations.

**Never let a client-sent JWT `kid` arbitrarily make an alias point to an attacker's key.** The verifier must use issuer/trust config to constrain key selection.

### 16.5. Changing a KEK does not change data names

A DEK for `orders/enc/order-records` is wrapped under KEK `v3`. After rotating KEK to `v4`, the logical names remain identical, while the key version/reference inside records changes via rewrap.

Test:

- Decrypting new data.
- Decrypting old/backup records.
- Safe DEK rewrap with integrity verification.
- Ensuring no ciphertext loses metadata referencing the old KEK.
- DR recovery without restoring stale alias targets unauthorizedly.

### 16.6. Naming policy tests

| Test | Expected result |
|---|---|
| `k1/prod/shared/orders/enc/records` | Valid syntax; IAM/policy still checked |
| `k1/PROD/shared/orders/enc/records` | Rejected as non-canonical |
| `k1/prod/shared/orders/sign/../admin` | Rejected due to invalid segment/structure |
| `k1/prod/tenant/email@example.org/enc/records` | Rejected per grammar and PII rules |
| Registering the same logical name twice | One registration succeeds, duplicate rejected |
| Rotate active key `v3->v4` | Alias points to new target; immutable history preserved |
| Connection lost after KMS creates key | Registry reconciles via operation/resource ID, avoiding blind duplicate creation |
| Pod stale cache still holds key `v3` | Version mapping mismatch detected and policy applied |
| Restoring old registry snapshot | Rollback or drift must be detected |
| Token contains arbitrary `kid` | Cannot escape trusted issuer key set |
| Cross-tenant keyName | Authorization denies even with valid syntax |
| Deleting key version with dependent ciphertexts | Blocked/routed through retention/migration |

---

## 17. Common key naming mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `key1`, `new-key`, `final-key` | Unknown owner/purpose/true state | Grammar with env/scope/owner/purpose |
| Embedding `active`, `old`, `final` in name | Becomes stale after rotation | Keep state and active alias in metadata |
| Putting customer email/name in keyName | Leaks PII via consoles/logs | Opaque IDs, access-controlled metadata |
| Same name in dev/prod without scope separation | Easy environment mix-up | Separate accounts/IAM and namespaces |
| Equating logicalName with immutable key ID | History lost on alias cutover | Versioned mapping registry |
| Storing only alias when encrypting data | Historical ciphertexts can point to wrong key | Store immutable key ref/version |
| Treating keyName as a credential | Anyone guessing the name can attempt access | Real authentication + authorization |
| Granting IAM based on name prefix | Aliases can change or input is untrusted | Policy by principal/resource/context |
| Letting any tenant supply arbitrary keyName | Confused deputy, cross-tenant access | Resolve from authenticated tenant |
| Unicode/homoglyph characters in names | Collisions, spoofing, difficult auditing | Canonical ASCII schema |
| Provider adapter truncating names | Two distinct names collide | Reject/validate one-to-one mapping |
| Auto-converting uppercase to lowercase | Inconsistent logs and key selection | Reject noncanonical names |
| Reusing IDs after key deletion | Historical data points to wrong key | Immutable IDs and tombstones |
| Embedding algorithm/size in stable alias | Hard crypto migration, metadata drift | Store algorithm in trusted metadata |
| Assuming `sign` name proves non-repudiation | Signer identity, time, and authz unverified | PKI, key policy, signing audit |
| One `webhook` name sharing secret across partners | One compromise hits all partners | Separate credentials/keys per trust boundary |
| Treating rename as key rotation | Neither key material nor ciphertext changes | Distinguish rename, rewrap, re-encrypt |
| Deleting key because of a rename | Loss of old decrypt/verify capability | Check dependencies, retention |
| Logging raw private key to help reconcile names | Leaks cryptographic secrets | Log only key ID/version/metadata |

---

## 18. Checklist for applying key naming policy in production

### Naming standards

- [ ] Documented grammar and naming schema version.
- [ ] Logical names include environment, scope, owner, purpose, and resource per policy.
- [ ] Accept canonical form only; never silently normalize variants.
- [ ] Character set, length, reserved words, and provider mappings constrained.
- [ ] No PII, secrets, tokens, seeds, or raw key material in names.
- [ ] Registry enforces uniqueness and checks reserved/tombstoned names.
- [ ] Immutable key ID, material version, alias, and logical name clearly separated.

### IAM and multi-tenant

- [ ] Authenticate principal before resolving names.
- [ ] Tenant ID derived from trusted context, not request input alone.
- [ ] Allowed operations checked against key purpose and scope.
- [ ] Alias-modification permissions separated from key-usage permissions where needed.
- [ ] Requests cannot supply arbitrary KMS locators/files/URLs.
- [ ] Prefixes `prod`, `sign`, or `admin` are never treated as authorization proof.
- [ ] Auditing covers create, rename, alias cutover, and key use.

### Key lifecycle

- [ ] Alias/active pointers update conditionally and record history.
- [ ] Encrypted/signed data stores appropriate immutable key ref/version.
- [ ] DEKs and KEKs classified separately; key hierarchy has dependency mapping.
- [ ] Renaming is never confused with rotating or rewrapping.
- [ ] Caches and state are controlled during rotation/cutover.
- [ ] Name migration does not automatically delete old keys still needed for history.
- [ ] Tombstone, disable/destroy, and backup/DR processes exist.

### Operations

- [ ] Inventory collectors/provider adapters are read-only during reconciliation.
- [ ] Reconciliation runs between registry and KMS/HSM.
- [ ] Detection exists for key mapping drift, collisions, and stale aliases.
- [ ] IaC pipelines validate schema and permissions before CreateKey.
- [ ] Partial-failure recovery exists between KMS and registry.
- [ ] Clear owner/approval and policy version recorded.
- [ ] Tested for multi-node, concurrent creation, restore, and backward compatibility.

---

## 19. Self-check questions

**Q1.** Why is `orders-key-current-v3` a confusing name after rotation?

**Hint:** `current` changes while `v3` is specific; logical names should remain stable, while active key ID and version belong in metadata.

**Q2.** If `alias/orders-data` switches from KEK-v3 to KEK-v4, what must old ciphertext records store?

**Hint:** The actual immutable wrapping key reference/version or metadata sufficient to locate the old wrapping key, not just the current alias.

**Q3.** Is the name `k1/prod/shared/orders/sign/invoices` enough to allow a request to call KMS Sign?

**Hint:** No. Principal authentication, IAM/policy, business authorization, and key state are required.

**Q4.** Should customer email addresses be placed in logicalName for easier searching?

**Hint:** No. Names can appear in logs/consoles; use opaque IDs and protected registry metadata.

**Q5.** Why does `kid` in a JWT not prove who signed it?

**Hint:** `kid` is carried in the header; the verifier must constrain public key selection to the trusted key set of an authenticated issuer.

**Q6.** Does using the same logicalName for dev and prod automatically cause the two environments to share a key?

**Hint:** Depends on namespace/provider mapping; confusion risk increases without separating environment/account/IAM. Names must reflect boundaries, yet IAM actually enforces permissions.

**Q7.** Why does changing a KEK alias not mean DEKs have been rewrapped?

**Hint:** An alias only repoints a reference; existing wrapped DEKs may still depend on KEK v3.

**Q8.** An HSM key has a name violating the new grammar but has signed documents for 5 years. Should it be deleted and recreated immediately?

**Hint:** No; assess identity, evidence, cryptoperiod, and historical verification needs. Migrate logical mapping first and retain old material per policy.

**Q9.** Why is regex insufficient to prevent cross-tenant access?

**Hint:** Regex only checks syntax. Tenant ownership and permissions must be verified from trusted session/registry/KMS policies.

**Q10.** Why are tombstones needed for retired logicalNames?

**Hint:** To prevent reuse from causing caches, backups, audits, or legacy clients to resolve to an unrelated key.

**Q11.** Should `keyLengthBits=256` live in the name instead of metadata?

**Hint:** Do not rely on names as the source of truth. Size/algorithm must be verified via key spec/provider to support migration and auditing.

**Q12.** When IaC runs CreateKey successfully but loses the response before writing to the registry, what should happen?

**Hint:** Reconcile using provider resource ID/operation ID/idempotency; avoid creating duplicate keys via unconditional retries.

---

## 20. Summary

**Key naming policy** is a convention helping systems identify and govern the **role, scope, and accountability** of cryptographic keys. Distinguish:

- **Logical name:** describes stable intended use.
- **Alias:** mutable target reference.
- **Immutable key ID/material version:** actual key reference used to encrypt, sign, or wrap DEKs.
- **Metadata:** algorithm, key length, owner, state, policy, cryptoperiod, origin, and data relationships.

A secure naming policy requires **grammar, namespace uniqueness, tenant/environment controls, PII restrictions, registry reconciliation, alias history, IAM, auditing, and migration processes**. Good names do not replace authorization; renaming does not replace rotation, rewrapping, or re-encrypting data.

Within the key management module, naming policy forms a **governance and traceability layer** so generation, provisioning, storage, usage, rotation, revocation, and destruction can proceed without losing track of the link between **actual keys, protected data, access permissions, and historical evidence**.

### Foundational references

- **NIST SP 800-57 Part 1**, *Recommendation for Key Management* — key identification, usage, lifecycle, and key management.
- **NIST SP 800-130**, *A Framework for Designing Key Management Systems* — architectural design and requirements for key management systems.
- **NIST SP 800-152**, *A Profile for U.S. Federal Cryptographic Key Management Systems* — sample requirements and governance for key management systems.
- **RFC 7517**, *JSON Web Key (JWK)* — parameters and meaning of key ID (`kid`) in JWK.
- **RFC 7515**, *JSON Web Signature (JWS)* — key selection, headers, and protocol signature verification.
- **OWASP Key Management Cheat Sheet** — practices for managing, classifying, and protecting keys.
- **OWASP Secrets Management Cheat Sheet** — governing secrets, metadata, and access controls.
