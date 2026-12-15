# Key Separation by Tenant

## 1. What is tenant-aware key isolation?

**Key separation by tenant (tenant-aware key isolation)** is the design of managing **key material, key usage permissions, and key-dependent data** per organization/customer/workspace (*tenant*) in a multi-tenant system. The goal is that permissions, operational errors, or incidents affecting tenant A **do not inherently** allow reading, modifying, signing, or decrypting data belonging to tenant B.

For example, an invoice-management SaaS platform serves `tenant-A` and `tenant-B`. If all invoices are encrypted with **a single shared static DEK**, leaking that DEK can compromise data across both tenants. Using **per-object DEKs** and **per-tenant KEKs** in KMS allows unauthorized access to a single DEK or KEK to be *more tightly contained*, provided that **IAM, service authorization, registries, AAD, and backups are also properly separated**.

An important clarification: **“each tenant has its own key” does not mean “each tenant is completely safe from other tenants”**. If a crypto broker holds `Decrypt/Unwrap` permission for all tenants and trusts a client-supplied `tenantId` parameter, an adversary can still abuse the broker itself as a *confused deputy* to unlock another tenant's data. Both **key material and key usage capability** must be controlled.

This article belongs to the **Key use** chapter of module `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS`. The module focuses on understanding the **cryptographic key lifecycle from generation, provisioning, storage, usage, rotation, and revocation to destruction**, connecting symmetric/asymmetric cryptography, digital signatures, KMS/HSM, **envelope encryption**, IAM, and auditing to design key-protection systems. Tenant-aware key separation concretely applies the principles of **least privilege, purpose separation, blast-radius reduction, and lifecycle ownership**.

### Learning objectives

After this article, you can:

1. Distinguish **data isolation, key material isolation, cryptographic capability isolation, identity isolation, and audit isolation**.
2. Compare **shared KEK**, shared KEK with encryption context, **per-tenant KEK**, per-tenant/object DEK, and separate KMS resources/accounts/projects/HSM partitions.
3. Build a **key hierarchy**: root of trust → tenant KEK → per-object DEK → ciphertext, avoiding raw KEKs/DEKs in code or databases.
4. Bind tenant/object/key ID/version using a **trusted registry, KMS encryption context, AEAD AAD, and domain authorization**.
5. Explain why a client-submitted key ID **is not proof of authorization**, and how to prevent cross-tenant decryption / confused deputy attacks.
6. Design **cryptoperiods, rotation, rewrap/re-encrypt, offboarding, backup/DR, deletion, and crypto-erasure** per tenant.
7. Understand options like **BYOK, HYOK/external keys, tenant-managed keys, non-exportable KMS/HSM**, and their limitations.
8. Evaluate **cost, latency, quotas, caching, region residency, compliance, and operational scalability** as key counts grow.
9. Practice Java 17 simulating **per-tenant KEKs, per-object DEKs, two-layer AES-GCM, AAD, and negative tests**.
10. Apply checklists, test matrices, audits, and runbooks when a tenant key leaks or is misused.

## 2. First, define “tenant”

A tenant can be a customer enterprise, organization, workspace, or policy-separated unit. Never equate a tenant with a **logged-in user**, **hostname**, **subdomain**, or **HTTP parameter** without a trusted mapping.

For example:

- Company `Acme` has an immutable tenant ID of `t-4f7a...`.
- A user may belong to **multiple tenants** with different roles in each.
- A workspace may transfer ownership, change its name, or change domains.
- Backup/archive data must preserve historical **tenant identity** for decryption.
- A backend service may process multiple tenants, requiring corresponding business authorization per request.

**A tenant ID used in key policies should be stable and never arbitrarily reused.** Do not use a display name like `acme-corp` as the sole key identity if names can change or be reassigned to another customer.

### 2.1. Isolation layers to consider

| Layer | Question | Typical control |
| --- | --- | --- |
| **Business data** | Is caller allowed to read this tenant's object? | Row-level authorization, object ownership, trusted tenant filter |
| **Key material** | Whose data is exposed if one key leaks? | Per-tenant KEK, per-object DEK, independent generation |
| **Key capability** | Which keys can a principal call Decrypt/Sign on? | IAM, key policies, grants, non-exportable KMS/HSM |
| **Key routing** | Does the envelope select the right key resource/version? | Trusted key registry, exact reference, allowlist |
| **Cryptographic binding** | Can ciphertext/wrapped DEKs be swapped across tenants? | AEAD AAD, wrapping context, authenticated metadata |
| **Operations/lifecycle** | Does tenant A rotating/deleting break tenant B? | Versioned inventory, independent cutover, DR |
| **Network/host** | Does a service or broker share overly broad permissions? | mTLS/workload identity, process/host isolation |
| **Auditing** | Can key usage be traced per tenant? | KMS/broker audit, correlation IDs, reconciled logs |

**No single key-per-tenant schema automatically guarantees every layer.** Tenant keys may have separate material while sitting under a single admin principal able to delete them all; operational blast radius remains large.

### 2.2. Separating tenant isolation from key purpose separation

Within the same tenant, there should still be **different keys for different purposes** where appropriate:

```text
Tenant t-01
  ├── KEK: invoice DEK wrapping
  ├── Key: document signing
  ├── Secret: webhook HMAC
  └── Key: backup/archive or app-specific domain

Tenant t-02
  ├── KEK: invoice DEK wrapping
  ├── Key: document signing
  ├── Secret: webhook HMAC
  └── Key: backup/archive or app-specific domain
```

A KEK used for Wrap/Unwrap should not be casually reused as a private signing key, HMAC secret, or general AES-GCM DEK. **Tenant separation and purpose separation are two independent dimensions of key policy.**

## 3. Threat model: why isolate keys by tenant?

Assume a SaaS system stores ciphertext for multiple tenants in the same database or object storage.

### 3.1. Incidents to contain

1. **Raw DEK exposure:** an attacker can read objects/batches encrypted with that DEK if they have the ciphertext.
2. **Tenant A KEK exposure:** can unwrap wrapped DEKs under KEK A; tenant B's data should not automatically be decryptable with KEK A.
3. **KMS credential compromise:** if a principal has `Decrypt` rights across all tenant KEKs, material separation will not stop API abuse.
4. **Broker lacking authorization:** a tenant A caller alters `tenantId=B` or `keyId=B` to trick the broker into unwrapping.
5. **Storage metadata swapping:** pairing tenant A ciphertext with tenant B's wrapped DEK or AAD.
6. **Mis-scoped rotation:** updating A's alias redirects every tenant onto one key or an already-retired key.
7. **Backups/exports containing plaintext keys:** any per-tenant key design is defeated if raw KEKs are backed up alongside the database.
8. **Accidental key destruction:** deleting tenant A's KEK can lose invoices still under A's retention; if shared, it harms other tenants too.
9. **Insider/administrator:** an operator with cross-tenant authority can impact multiple keys simultaneously.
10. **Region/data-residency mismatch:** tenant data must stay in a specific region, yet KMS or key backups reside outside the approved boundary.

### 3.2. Blast radius has multiple dimensions

| Incident | What does key-per-tenant help limit? | What else is still needed? |
| --- | --- | --- |
| Exposure of one **per-object DEK** | One object or dataset using that DEK | AEAD, access control, rotation, forensics |
| Exposure of **tenant A KEK** | Can reduce direct impact on B's wrapped DEKs | Key independence, no copied material, IAM |
| Exposure of **workload credential** | Not necessarily reduced if credential reaches all KEKs | Per-tenant identity, broker policy, IAM scoping |
| Exposure of **KMS admin** | Key material may be non-exportable, yet operations are abused | Separation of duties, dual approval, auditing |
| Exposure of **root/master deriving keys** | Can compromise **every derived tenant key** | Root isolation, derivation design, incident scope |
| Wrong **tenant mapping** | Per-tenant keys can still be misselected via a broker | Authenticated tenant resolution, AAD/context |
| Loss of **metadata/version** | Ciphertext cannot tell which key was used | Atomic envelopes, backups, key inventory |

**The right goal is not merely “more keys” but reducing incident propagation across material, operations, and administration.**

## 4. Key separation models and isolation levels

| Model | Mechanism | Benefits | Trade-offs / risks |
| --- | --- | --- | --- |
| **One DEK shared across all tenants** | Single key directly encrypts all data | Simple initially | Large blast radius; nonce/rotation difficult, usually unsuitable for sensitive data |
| **One shared KEK, per-object DEK** | All DEKs wrapped under the same KEK | Per-object DEK narrows exposure on one DEK leak | KEK exposure/abuse affects multiple tenants |
| **Shared KEK + authenticated context** | One KEK; wrapping/AAD binds tenant/object | Prevents some ciphertext/context swapping; simpler ops | **No material isolation** between tenants; IAM often hard to split per key |
| **Per-tenant KEK + per-object DEK** | Each tenant gets a KEK resource; each object a random DEK | Separates blast radius and lifecycle; per-tenant audit/cutover | More key resources, quotas, cost, IAM/policy complexity |
| **Separate KEK/key ring per tenant and data domain** | Invoices vs documents vs logs use distinct KEKs | Adds purpose isolation | Increases key/permission management overhead |
| **Per-tenant KMS project/account** | Isolates IAM/admin/billing/resources at account/project level | Can reduce shared control-plane risk | Cost/automation/HA/DR/operational complexity |
| **Dedicated HSM partition/tenant** | Isolates partitions/slots/key policies | Stronger hardware/logical boundary per product | Licensing, throughput, ceremonies, backups, HA |
| **BYOK/CMEK/HYOK** | Customer manages or holds key material/permissions | Increases customer control, meets contracts | Availability, key custody, support, recovery, and blast radius depend on model |

No single “strongest” design fits every SaaS. Policies must clarify the **threat model** and **SLA/compliance** requirements before choosing the isolation tier.

### 4.1. Does sharing a KEK while binding tenant context count as key separation?

If all tenants share **the same raw KEK**, passing `tenantId` in encryption context **does not turn the KEK into multiple independent keys**. Context binds a wrapped DEK to a tenant and supports IAM conditions **if enforced by the provider**, yet an entity capable of using/knowing the raw KEK broadly can still affect multiple tenants.

Therefore, describe this accurately as **logical tenant separation via context and policy**, not **cryptographic key-material isolation**.

### 4.2. Per-tenant KEKs alone are not full isolation

If every KEK is created by the same admin account and that account holds `Decrypt` across all tenants, **centralized control risk** remains. Additional safeguards include:

- Per-service/per-tenant IAM.
- Separating approval/admin from usage.
- Resource-level policies, tags/conditions when supported and verified by the provider.
- Crypto broker verifying authenticated tenant/operation.
- Quotas, monitoring, KMS audits, and incident workflows.
- Account/project/region separation for high-sensitivity tenants.

### 4.3. Never confuse “tenant-specific key ID” with “tenant-specific key material”

Two distinct key references can point to **the same key material**, e.g., due to alias misconfiguration or reused imported material. Inventories must record **origin, version, material provenance, and actual provider resource** rather than relying on display names.

## 5. Recommended model: per-tenant KEK, per-object DEK

A design that often balances security and operability:

- Each tenant has a **KEK** or key ring in KMS/HSM, scoped by purpose/environment.
- Each object/batch gets an **independent random DEK** generated via CSPRNG/KMS.
- Data is encrypted using **AES-GCM** or an approved AEAD.
- The DEK is **wrapped/encrypted** by the tenant's KEK.
- Only **wrapped DEK**, ciphertext/tag, nonce, **key reference/version, and AAD schema** are persisted.
- **Raw KEKs** never reside in source code, databases, or logs.
- On decryption, the application verifies **business authorization** and key policy before calling Unwrap.

```mermaid
flowchart TD
    ROOT["Root of trust: managed KMS/HSM"] --> A["Tenant A: KEK/key ring"]
    ROOT --> B["Tenant B: KEK/key ring"]
    A --> AW1["Wrapped DEK A1"]
    A --> AW2["Wrapped DEK A2"]
    B --> BW1["Wrapped DEK B1"]
    AW1 --> AC1["AES-GCM ciphertext: A/object-1"]
    AW2 --> AC2["AES-GCM ciphertext: A/object-2"]
    BW1 --> BC1["AES-GCM ciphertext: B/object-1"]
    IAM["IAM + tenant/purpose policy"] -.-> A
    IAM -.-> B
    REG["Trusted tenant-key registry"] -.-> A
    REG -.-> B
```

**Isolation depth depends on implementation:** if a root trust/HSM admin can manage both A and B, administrative risk still spans both tenants. “Independent KEKs” is a statement about **material**, not proof that **system permissions** are separated.

### 5.1. Per-object or per-tenant DEKs?

| DEK strategy | Selection rationale | Caveats |
| --- | --- | --- |
| **Per-object DEK** | Need fine-grained compromise containment, easy per-object crypto-erasure | High wrapped DEK count; plan throughput/quotas |
| **Per-batch DEK** | High volume; balances performance/operation count | Compromise affects the entire batch |
| **Per-tenant DEK** | Small datasets or specific protocols, fewer DEKs | Larger intra-tenant blast radius, complex nonce management |
| **Cross-tenant shared DEK** | Rarely satisfies sensitive SaaS isolation requirements | Cross-tenant blast radius; requires explicit risk exception |

Generating dedicated DEKs **does not require making every DEK a KMS resource**. Many KMS platforms provide data-key APIs, or one KEK wraps large numbers of DEKs as opaque wrapped blobs.

### 5.2. Key ID/version and aliases

- **Key ID**: resource/identifier of the KEK.
- **Key version**: material generation as managed by the application/provider.
- **Current alias**: pointer for new writes; mutable.
- **Wrapped DEK**: ciphertext of the DEK; may embed provider-internal metadata.
- **Envelope format version**: version of data encoder/parser, **distinct from key version**.

Some managed KMS systems keep a constant **logical key ID** during automatic backing-material rotation and emit opaque encrypted data-key blobs containing decryption routing info. Never fabricate backing key versions that the provider does not expose. If the app manages **separate KEK resources**, store the exact reference/version actually used.

## 6. Encryption flow: authenticate the tenant before selecting the KEK

```mermaid
sequenceDiagram
    participant U as Authenticated caller
    participant S as Invoice writer
    participant R as Trusted tenant-key registry
    participant K as KMS/HSM
    participant D as Database
    U->>S: Create invoice for authorized tenant
    S->>S: Check object/tenant authorization
    S->>R: Resolve active KEK for authenticated tenant + purpose
    R-->>S: Exact key reference/version
    S->>K: Generate/Wrap DEK with authorized KMS principal/context
    K-->>S: Wrapped DEK + temporary DEK/key handle per API
    S->>S: AEAD Encrypt with tenant/object-bound AAD
    S->>D: Atomic envelope write
    D-->>S: Stored
```

### 6.1. Mandatory steps for the writer

1. **Authenticate caller**, extracting the principal from the identity layer; the selected tenant must belong to the tenants the caller is permitted to operate on.
2. **Authorize the business write** for the object or tenant—never treat a `tenantId` in JSON as sufficient.
3. Query the **trusted key registry** using the immutable tenant ID, environment, purpose, and data classification.
4. Check KEK state: only **ACTIVE_FOR_NEW_USE** keys may be used for new Wrap/Encrypt calls.
5. Generate a DEK from **CSPRNG/KMS** with the approved algorithm/size.
6. Wrap the DEK with the tenant's KEK via KMS/HSM/approved key-wrap scheme; bind **tenant/object/purpose** via appropriate context/AAD.
7. Produce an AES-GCM nonce **never repeated under the same DEK** per the approved strategy.
8. Encrypt plaintext using the DEK and **canonical AAD** binding the data context.
9. Persist **atomically**: ciphertext/tag, nonce, wrapped DEK, tenant/object, key reference/version, and schema.
10. Emit safe audit metadata without logging plaintext, raw KEK/DEK, or credentials.

If an alias advances between calls, the writer must store the **resource/version actually used**, not guess from the final alias state.

### 6.2. Do not use a client-provided tenant ID as a standalone KMS parameter

The following pattern is wrong:

```text
client sends { tenantId: "tenant-B", keyId: "B-KEK" }
backend blindly invokes KMS.Unwrap(keyId)
```

Even though KMS requires IAM, a broad backend principal may hold permission to do exactly that. The right path:

```text
authenticated principal + verified tenant membership
    -> business authorization for object
    -> trusted registry resolves exact KEK
    -> operation policy and KMS IAM
    -> wrap/encrypt
```

## 7. Decryption flow: multi-layer defense against cross-tenant decryption

```mermaid
sequenceDiagram
    participant U as Authenticated reader
    participant A as API / crypto adapter
    participant DB as Storage
    participant R as Trusted key registry
    participant K as KMS/HSM
    U->>A: Read invoice objectId
    A->>A: Verify tenant membership and object read permission
    A->>DB: Load authorized object's envelope
    DB-->>A: tenant, key ref/version, wrapped DEK, ciphertext
    A->>A: Compare trusted domain tenant/object with envelope
    A->>R: Resolve exact approved tenant KEK/version
    R-->>A: Approved historical key or DENY
    A->>K: Unwrap DEK under scoped principal/context
    K-->>A: Temporary DEK or operation result
    A->>A: AEAD decrypt and verify tenant/object AAD
    A-->>U: Only authorized plaintext
```

### 7.1. Three checks that must never substitute for one another

1. **Business authorization:** is the user/principal permitted to view this object?
2. **Key authorization:** is the principal/service permitted to use the tenant's KEK for Unwrap?
3. **Cryptographic authentication:** do ciphertext/tag, wrapped DEK, and AAD match the context?

A valid AEAD tag **does not confirm** the user is allowed to read the object. An IAM `Decrypt success` **does not confirm** the object belongs to the claimed tenant. A query with `WHERE tenant_id = ?` does not replace ciphertext authentication either.

### 7.2. Never take authority from an unauthenticated envelope

An envelope fetched from a database, object storage, or message queue can be altered by an attacker or operational fault. It is **input data**, not authority:

- Do not read `tenantId` from the envelope and grant the caller access from it.
- Do not let `keyRef` point to arbitrary KMS projects/accounts.
- Do not trust a self-declared `algorithm` to run a non-policy cipher.
- Do not brute-force all KEKs if Unwrap fails.
- Do not reveal details like “tenant B key exists” to unauthorized callers.

Use **trusted domain records** and principal identity to establish expected tenant/object before processing any key reference.

### 7.3. When tenant A submits valid ciphertext from B

If a service skips object authorization, an attacker can submit **a valid envelope of B** along with B's key ID. When the backend has Decrypt rights on B, the tag validates under B's key; **cryptography cannot intrinsically tell that the caller is tenant A**.

Hence, **key-per-tenant + AEAD** must be paired with **API/broker authorization**; missing any one of the three layers leaves cross-tenant data exposure possible.

## 8. Binding tenant/object with authenticated context and AAD

### 8.1. What is AAD?

In AES-GCM, **Additional Authenticated Data (AAD)** consists of bytes **not encrypted** yet **authenticated** alongside ciphertext and tag. AAD can include immutable tenant ID, object ID, format version, purpose, and domain separation.

Example:

```text
payload-AAD:
  domain       = "invoice/payload/v1"
  format       = 1
  tenantId     = "t-tenantA"
  objectId     = "INV-0042"
  algorithm    = "AES-256-GCM"

wrap-AAD:
  domain       = "invoice/dek-wrap/v1"
  format       = 1
  tenantId     = "t-tenantA"
  objectId     = "INV-0042"
  kekId        = "tenantA/invoice-kek"
  kekVersion   = "v3"
```

If an attacker alters tenant/object without possessing the key and recomputing a valid tag, AEAD decryption must fail. **AAD does not make tenant IDs secret**, nor does it prove object-level authorization.

### 8.2. Payload AAD and wrapped-DEK AAD should be designed separately

Two options exist:

| Design | What payload AAD includes | When changing KEK / re-wrapping |
| --- | --- | --- |
| **Bind full envelope header** | Tenant, object, **KEK ID/version**, algorithm, format | Changing KEK metadata alters payload AAD; requires updating payload authentication properly, usually decrypt/re-encrypt with new nonce |
| **Separate stable data context** | Tenant, object, content suite, immutable data context; **omits mutable KEK ref** | Payload ciphertext/tag can stay intact while re-wrapping DEK, **if wrapping layer authenticates header/key/tenant/object properly** |

The second design generally enables large-scale KEK rotation without decrypting every payload. However, if you omit KEK reference from payload AAD and also **fail to authenticate the wrap header**, attackers can swap metadata causing confusion or DoS; bind it at the **wrapping layer** and registry.

### 8.3. AAD must be canonical

Avoid ambiguous string concatenation like:

```text
tenant + "|" + objectId
```

if values may contain delimiters or inconsistent encodings. Use **binary length-prefix**, a specified canonical CBOR, or canonical JSON with a verified serializer/parser.

Polyglot systems (Java, Go, Node.js) must emit the **exact same byte sequence**. Changing an AAD schema requires versioning/migration—never drop AAD verification on legacy records.

### 8.4. KMS encryption context is not a secret

Some providers offer **encryption context** cryptographically bound to the encrypted data key and usable in IAM conditions. However:

- Not all KMS providers/algorithms/operations support context identically.
- Context may appear in audits, so **never put raw tokens/passwords/sensitive PII** in it.
- Values must come from an authenticated domain, not self-declared user input.
- Tenant-specific context under a **shared KEK does not create independent key material**.
- Context helps reduce misuse when checked by the provider; **it does not replace business authorization**.

## 9. Envelope design storing tenant and key references

An encrypted envelope may use a schema such as:

```json
{
  "formatVersion": 1,
  "tenantId": "t-tenantA",
  "objectId": "INV-0042",
  "contentAlgorithm": "AES-256-GCM",
  "aadSchema": "invoice-payload-v1",
  "kekReference": "tenantA/invoice-kek",
  "kekVersion": "v3",
  "wrapAlgorithm": "PROVIDER-WRAP",
  "wrappedDek": "<opaque-encrypted-dek>",
  "dataNonce": "<base64url-96-bit-nonce>",
  "ciphertextAndTag": "<base64url-aead-output>"
}
```

Angle brackets `<...>` indicate placeholders, not an official KMS format. If using AES-GCM to wrap DEKs at the application layer, the envelope also needs **wrap nonce/tag**; if using AES-KW/KWP or opaque provider ciphertext blobs, the structure differs.

### 9.1. Metadata to persist

| Field | Why store it | Safety rule |
| --- | --- | --- |
| `tenantId` | Routing and scope check | Immutable ID, verified against trusted domain owner |
| `objectId` | Binds data object | Canonical representation, no arbitrary reuse |
| `formatVersion` | Parser/migration | Do not confuse with key version |
| `contentAlgorithm` | Encryption suite | Server-side allowlist, never trust client choice |
| `aadSchema` | Reconstruct AAD bytes | Matches exact data format/version |
| `kekReference` | Locate tenant KEK | Resolved via trusted registry/allowlist |
| `kekVersion` | Historical decryption | Store only real routable app/provider version |
| `wrappedDek` | Recover DEK via KEK | Never replace with raw DEK |
| `dataNonce`, `ciphertextAndTag` | AEAD decrypt + integrity | Nonce strategy, tag length/schema |
| `recordVersion` | Supports optimistic concurrency/anti-rollback | Not proof of freshness if stored solely inside an attacker-modifiable record |

**Key IDs/versions typically need not be secret**, yet they can reveal topology/tenants; restrict read access to inventories and audits.

### 9.2. Illustrative SQL schema

```sql
CREATE TABLE encrypted_invoices (
    tenant_id          VARCHAR(128) NOT NULL,
    object_id          VARCHAR(128) NOT NULL,
    record_version     BIGINT NOT NULL,
    format_version     INTEGER NOT NULL,
    kek_reference      VARCHAR(512) NOT NULL,
    kek_version        VARCHAR(128),
    aad_schema         VARCHAR(80) NOT NULL,
    content_algorithm  VARCHAR(80) NOT NULL,
    wrapped_dek        BYTEA NOT NULL,
    wrap_nonce         BYTEA,
    data_nonce         BYTEA NOT NULL,
    ciphertext_tag     BYTEA NOT NULL,
    PRIMARY KEY (tenant_id, object_id)
);
```

During migration, update **metadata, wrapped DEK, and dependent AEAD fields atomically**; never update `kekVersion` in one transaction and `wrappedDek` in another.

### 9.3. Data models are not enforcement

A `(tenant_id, object_id)` primary key organizes data, yet does not mean the DB automatically enforces every row-level permission. You still need tenant-scoped queries, row-level security where available, domain authorization, policy tests, and API-level tests for “reading an object using another tenant's ID.”

**DB tenant partitioning and cryptographic tenant isolation complement each other**; neither replaces the other.

### 9.4. Tenant ID renaming, merging, or splitting

A tenant's **display name** can change, whereas **cryptographic tenant ID** should remain immutable. When merging/splitting tenants, editing only the DB tenant column can break AAD tags or undermine access control.

Plan the steps:

1. Verify ownership and data-transfer approvals.
2. Identify the current DEK/KEK/tenant AAD.
3. Decrypt/verify under the old key with valid authorization.
4. Re-encrypt/re-wrap under the new tenant/key ring with matching AAD and consent/retention.
5. Record the migration atomically, audit it, and verify restore/rollback.
6. Retire old grants and keys once dependencies clear.

## 10. Tenant-aware IAM and crypto brokers

### 10.1. Two identity models

**Model A — One dedicated workload identity per tenant:** callers hold direct IAM permissions to the tenant's KEK. Reduces cross-tenant IAM exposure when configured accurately, though operationally heavy at very large tenant counts.

**Model B — A shared crypto broker:** the broker holds access to multiple KEKs; requires an **authoritative mapping** from authenticated caller → allowed tenant/object/purpose → exact key reference before exercising broad privileges.

Neither choice fits every scale; Model B's primary risks are **confused deputy** attacks and harder attribution.

### 10.2. Permission matrix

| Principal | Tenant A KEK | Tenant B KEK | Condition |
| --- | --- | --- | --- |
| `invoice-writer-A` | Wrap/GenerateDataKey | DENY | Tenant A data write authorization |
| `invoice-reader-A` | Unwrap/DecryptKey | DENY | Tenant A object read authorization |
| `invoice-writer-B` | DENY | Wrap/GenerateDataKey | Tenant B |
| `invoice-reader-B` | DENY | Unwrap/DecryptKey | Tenant B |
| `crypto-broker` | May ALLOW | May ALLOW | **Must enforce caller/tenant/object mapping inside broker** |
| `backup-restore` | Conditional | Conditional | DR ticket, approval, time-bound grant |
| `key-admin` | Key state/policy | Key state/policy | Not automatically permitted to Decrypt objects |
| `security-auditor` | Describe/audit | Describe/audit | Cannot read raw keys/DEKs |

Operation names are **business descriptions**; providers vary (`Encrypt/Decrypt` or `GenerateDataKey`), and key policy/grant semantics differ. Map to real APIs and run negative tests.

### 10.3. Key selection must come from a trusted registry

```text
Authenticated caller
     |
     v
Resolve permitted tenant(s) and object authorization
     |
     v
Trusted registry: (tenantId, purpose, environment)
     -> (exact KEK resource, version/state, allowed operations)
     |
     v
KMS/HSM IAM + encryption context
     |
     v
Cryptographic result
```

Never accept client-supplied URLs, cloud accounts, KMS resource IDs, or tenant key IDs to construct an **arbitrary-key oracle**.

### 10.4. Non-exportable KEKs can still be abused

If a broker has `Unwrap` on all KEKs and its principal is compromised, an attacker can call Unwrap without exporting any KEK. Therefore:

- Narrow grants/routing per tenant wherever feasible.
- Rate-limit and detect anomalous access patterns.
- Audit upstream principal, broker principal, key ref/version, and operation.
- Separate key policy administration from key usage.
- Enforce object authorization and encryption context.
- Protect broker credentials, mTLS/workload identity, and secret handling.

## 11. Key generation: independent material or master-derived?

### 11.1. Independently generated KEKs

Each KEK is **generated via CSPRNG/KMS/HSM per key spec**. Compromising one tenant's KEK does not materially enable deriving other KEKs, assuming proper generation, storage, import, and policies.

This is the advantage of **independent keys**. Still, if an attacker compromises a **shared admin/IAM principal** or a backup containing all keys, other tenants remain exposed.

### 11.2. Tenant-derived keys with HKDF

Some systems use a high-entropy master secret and HKDF to derive subkeys:

```text
                    High-entropy master secret
                               |
                 HKDF with approved context
                    /          |          \
        tenant=t-A     tenant=t-B     tenant=t-C
           |              |              |
        KEK-A          KEK-B           KEK-C
```

**Mandatory requirements:**

- Strong master secret tightly protected with its own cryptoperiod/version.
- Approved KDF with explicit **domain separation** across tenant/purpose/version.
- Canonical tenant IDs never semantically reused.
- Derived keys match required algorithm/length and are not carelessly exported.
- Clear policy on master rotation: all derived keys may need migration.
- Never replace HKDF with `SHA256(master || tenantId)` without standard protocol/security analysis.

**Major limitation:** master exposure can compromise **every tenant-derived key** if the attacker knows the derivation inputs. Though mathematically separated, subkeys **do not have an independent failure domain from the master**. When policy demands completely independent custody per tenant, independent KEK resources fit better.

### 11.3. Never turn a tenant ID into a key

Flawed example:

```java
// WRONG: Tenant IDs and UUIDs are not allowed as raw AES keys.
byte[] rawKey = java.security.MessageDigest
    .getInstance("SHA-256")
    .digest(tenantId.getBytes(java.nio.charset.StandardCharsets.UTF_8));
```

An attacker who knows or guesses the tenant ID recomputes the key. **Hashing creates zero entropy from a public identifier.**

### 11.4. Randomness and nonces in multi-tenancy

Giving each object its own DEK reduces per-DEK nonce-reuse risk when combined with a sound strategy. Yet do not overlook:

- AES-GCM **forbids nonce reuse under the same key**.
- Multiple writers/regions/restores require a unified strategy.
- An AES-GCM KEK wrapping many DEKs carries its own **nonce limits** if dictated by provider/scheme.
- Key rotation/cryptoperiods must account for invocation counts.
- CSPRNG unpredictability **does not alone guarantee every random nonce is collision-free**.

## 12. Java 17: per-tenant KEK + per-object DEK example

The example below illustrates a **single multi-tenant service** using:

1. A **trusted registry** holding per-tenant/version KEKs.
2. A **fresh AES-256 DEK per object** generated via `KeyGenerator`/`SecureRandom`.
3. **AES-GCM wrapping of the DEK** under the tenant KEK with wrap AAD (demo only).
4. **AES-GCM payload encryption** under the DEK with stable AAD.
5. An envelope persisting `tenantId`, `objectId`, `kekId/version`, both nonces, wrapped DEK, and ciphertext/tag.
6. Verifying authenticated tenant/object, exact registry mapping, and AEAD authentication.
7. Negative tests: caller from another tenant, swapped tenant/key reference, tampered wrapped DEK, altered payload.

**Important:** This is a **local demo illustrating boundaries**, not a real KMS/HSM integration. KEKs live inside the JVM; anyone controlling the process can bypass `TenantKeyRegistry`. Production must use **non-exportable KMS/HSM KEKs**, standard wrapping APIs such as AES-KW/KWP or provider-native schemes, IAM, and backend-enforced object authorization.

### 12.1. Source: `TenantKeyIsolationDemo.java`

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class TenantKeyIsolationDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int FORMAT_VERSION = 1;
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final String DATA_ALG = "AES-256-GCM";
    private static final String WRAP_ALG = "AES-256-GCM-DEMO-WRAP";

    record KeyRef(String tenantId, String kekId, String version) {}

    record Principal(
        String principalId, String tenantId, Set<String> roles
    ) {}

    // Mutable byte[]: production DTOs must defensively copy.
    record Envelope(
        int formatVersion,
        String tenantId,
        String objectId,
        String contentAlgorithm,
        String wrappingAlgorithm,
        String kekId,
        String kekVersion,
        byte[] wrapNonce,
        byte[] wrappedDek,
        byte[] dataNonce,
        byte[] ciphertextAndTag
    ) {}

    static final class TenantKeyRegistry {
        private final Map<KeyRef, SecretKey> keys = new HashMap<>();
        private final Map<String, KeyRef> activeKeys = new HashMap<>();

        void registerActive(KeyRef ref, SecretKey kek) {
            keys.put(ref, kek);
            activeKeys.put(ref.tenantId(), ref);
        }

        KeyRef currentKeyFor(String tenant) {
            KeyRef result = activeKeys.get(tenant);
            if (result == null) {
                throw new SecurityException("No approved tenant key");
            }
            return result;
        }

        SecretKey requireExact(KeyRef ref) {
            SecretKey result = keys.get(ref);
            if (result == null) {
                throw new SecurityException("Unapproved key reference");
            }
            return result;
        }
    }

    static SecretKey newAes256() throws GeneralSecurityException {
        KeyGenerator gen = KeyGenerator.getInstance("AES");
        gen.init(256, RNG);
        return gen.generateKey();
    }

    static byte[] randomNonce() {
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);
        return nonce;
    }

    static void add(DataOutputStream out, String value)
            throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    // Payload AAD excludes mutable KEK ref/version.
    static byte[] payloadAad(Envelope e) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            add(out, "invoice/payload/v1");
            out.writeInt(e.formatVersion());
            add(out, e.contentAlgorithm());
            add(out, e.tenantId());
            add(out, e.objectId());
        }
        return bytes.toByteArray();
    }

    // Wrapping AAD includes tenant/object and exact KEK reference.
    static byte[] wrapAad(Envelope e) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            add(out, "invoice/wrap/v1");
            out.writeInt(e.formatVersion());
            add(out, e.wrappingAlgorithm());
            add(out, e.tenantId());
            add(out, e.objectId());
            add(out, e.kekId());
            add(out, e.kekVersion());
        }
        return bytes.toByteArray();
    }

    static byte[] aesGcm(
        int mode, SecretKey key, byte[] nonce,
        byte[] input, byte[] aad
    ) throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(mode, key, new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(input);
    }

    static void requireTenantRole(
        Principal caller, String expectedTenant, String role
    ) {
        // Caller must come from an authenticated identity layer.
        if (caller == null || caller.principalId() == null
                || caller.principalId().isBlank()
                || caller.roles() == null
                || !Objects.equals(caller.tenantId(), expectedTenant)
                || !caller.roles().contains(role)) {
            throw new SecurityException("Tenant or role not authorized");
        }
    }

    static Envelope encrypt(
        TenantKeyRegistry registry,
        Principal writer,
        String trustedTenantId,
        String trustedObjectId,
        byte[] plaintext
    ) throws Exception {
        requireTenantRole(writer, trustedTenantId, "invoice-writer");
        if (trustedObjectId == null || trustedObjectId.isBlank()
                || plaintext == null) {
            throw new SecurityException("Invalid object");
        }

        KeyRef ref = registry.currentKeyFor(trustedTenantId);
        SecretKey kek = registry.requireExact(ref);
        SecretKey dek = newAes256();
        byte[] dekBytes = dek.getEncoded();
        if (dekBytes == null || dekBytes.length != 32) {
            throw new GeneralSecurityException("Invalid demo DEK");
        }

        byte[] wrapNonce = randomNonce();
        byte[] dataNonce = randomNonce();
        Envelope header = new Envelope(
            FORMAT_VERSION, trustedTenantId, trustedObjectId,
            DATA_ALG, WRAP_ALG, ref.kekId(), ref.version(),
            wrapNonce, null, dataNonce, null
        );

        try {
            byte[] wrappedDek = aesGcm(
                Cipher.ENCRYPT_MODE, kek, wrapNonce,
                dekBytes, wrapAad(header)
            );
            byte[] ciphertextAndTag = aesGcm(
                Cipher.ENCRYPT_MODE, dek, dataNonce,
                plaintext, payloadAad(header)
            );
            return new Envelope(
                FORMAT_VERSION, trustedTenantId, trustedObjectId,
                DATA_ALG, WRAP_ALG, ref.kekId(), ref.version(),
                wrapNonce, wrappedDek, dataNonce, ciphertextAndTag
            );
        } finally {
            Arrays.fill(dekBytes, (byte) 0);
        }
    }

    static byte[] decrypt(
        TenantKeyRegistry registry,
        Principal reader,
        Envelope e,
        String expectedTenantFromDomain,
        String expectedObjectFromDomain
    ) throws Exception {
        // Production: domain auth must resolve object ownership first.
        requireTenantRole(
            reader, expectedTenantFromDomain, "invoice-reader"
        );
        if (e == null || e.formatVersion() != FORMAT_VERSION
                || !DATA_ALG.equals(e.contentAlgorithm())
                || !WRAP_ALG.equals(e.wrappingAlgorithm())
                || !Objects.equals(
                    e.tenantId(), expectedTenantFromDomain)
                || !Objects.equals(
                    e.objectId(), expectedObjectFromDomain)
                || e.kekId() == null || e.kekVersion() == null
                || e.wrapNonce() == null
                || e.wrapNonce().length != NONCE_BYTES
                || e.dataNonce() == null
                || e.dataNonce().length != NONCE_BYTES
                || e.wrappedDek() == null
                || e.wrappedDek().length < 16
                || e.ciphertextAndTag() == null
                || e.ciphertextAndTag().length < 16) {
            throw new SecurityException("Invalid envelope/context");
        }

        KeyRef ref = new KeyRef(
            e.tenantId(), e.kekId(), e.kekVersion()
        );
        SecretKey kek = registry.requireExact(ref);

        byte[] dekBytes = aesGcm(
            Cipher.DECRYPT_MODE, kek, e.wrapNonce(),
            e.wrappedDek(), wrapAad(e)
        );
        try {
            if (dekBytes.length != 32) {
                throw new GeneralSecurityException("Invalid DEK size");
            }
            SecretKey dek = new SecretKeySpec(dekBytes, "AES");
            return aesGcm(
                Cipher.DECRYPT_MODE, dek, e.dataNonce(),
                e.ciphertextAndTag(), payloadAad(e)
            );
        } finally {
            Arrays.fill(dekBytes, (byte) 0);
        }
    }

    static Envelope withHeader(
        Envelope e, String newTenant, String newKekId
    ) {
        return new Envelope(
            e.formatVersion(), newTenant, e.objectId(),
            e.contentAlgorithm(), e.wrappingAlgorithm(),
            newKekId, e.kekVersion(), e.wrapNonce(),
            e.wrappedDek(), e.dataNonce(), e.ciphertextAndTag()
        );
    }

    public static void main(String[] args) throws Exception {
        TenantKeyRegistry registry = new TenantKeyRegistry();
        String kekIdA = "billing/t-A/invoice-kek";
        String kekIdB = "billing/t-B/invoice-kek";
        registry.registerActive(
            new KeyRef("t-A", kekIdA, "v1"), newAes256()
        );
        registry.registerActive(
            new KeyRef("t-B", kekIdB, "v1"), newAes256()
        );

        Principal writerA = new Principal(
            "service://writer-A", "t-A", Set.of("invoice-writer")
        );
        Principal readerA = new Principal(
            "service://reader-A", "t-A", Set.of("invoice-reader")
        );
        Principal readerB = new Principal(
            "service://reader-B", "t-B", Set.of("invoice-reader")
        );

        byte[] invoice = "invoice=INV-42;total=1000"
            .getBytes(StandardCharsets.UTF_8);

        Envelope a = encrypt(
            registry, writerA, "t-A", "INV-42", invoice
        );
        byte[] recovered = decrypt(
            registry, readerA, a, "t-A", "INV-42"
        );
        System.out.println(
            "Tenant A decrypt valid: "
            + MessageDigest.isEqual(invoice, recovered)
        ); // true

        // Tenant B must not open tenant A's object.
        boolean crossTenantDenied = false;
        try {
            decrypt(registry, readerB, a, "t-A", "INV-42");
        } catch (SecurityException expected) {
            crossTenantDenied = true;
        }
        System.out.println(
            "Cross-tenant request denied: " + crossTenantDenied
        ); // true

        // Header tampered to tenant B + key B:
        // policy/registry resolves B, yet A's wrapping tag
        // cannot be unwrapped using KEK B.
        Envelope tamperedTenant = withHeader(
            a, "t-B", kekIdB
        );
        boolean wrongKekRejected = false;
        try {
            decrypt(
                registry, readerB, tamperedTenant,
                "t-B", "INV-42"
            );
        } catch (AEADBadTagException expected) {
            wrongKekRejected = true;
        }
        System.out.println(
            "Swapped tenant/KEK rejected: " + wrongKekRejected
        ); // true

        // Flipping one ciphertext byte must fail AEAD verification.
        byte[] modified = a.ciphertextAndTag().clone();
        modified[0] ^= 1;
        Envelope altered = new Envelope(
            a.formatVersion(), a.tenantId(), a.objectId(),
            a.contentAlgorithm(), a.wrappingAlgorithm(),
            a.kekId(), a.kekVersion(), a.wrapNonce(),
            a.wrappedDek(), a.dataNonce(), modified
        );
        boolean tamperRejected = false;
        try {
            decrypt(registry, readerA, altered, "t-A", "INV-42");
        } catch (AEADBadTagException expected) {
            tamperRejected = true;
        }
        System.out.println(
            "Tampered ciphertext rejected: " + tamperRejected
        ); // true

        Arrays.fill(invoice, (byte) 0);
        Arrays.fill(recovered, (byte) 0);
        Arrays.fill(modified, (byte) 0);
    }
}
```

### 12.2. Running with JDK 17+

```bash
javac TenantKeyIsolationDemo.java
java TenantKeyIsolationDemo
```

Expected output:

```text
Tenant A decrypt valid: true
Cross-tenant request denied: true
Swapped tenant/KEK rejected: true
Tampered ciphertext rejected: true
```

### 12.3. Lessons from the example

- Both KEKs have **independent key material**, not merely two key-name strings.
- Each Encrypt call generates a **fresh DEK** for the object.
- The writer uses the **authenticated tenant's current KEK**; the reader uses the exact reference stored in the envelope.
- **Payload AAD** binds immutable tenant/object/data format without mutable KEK versions.
- **Wrap AAD** binds tenant/object/KEK ID/version; changing tenant/header fails to unwrap the DEK without a valid key/tag.
- Reader B is **unauthorized** to view tenant A, even when B submits cryptographically valid ciphertext.
- Modifying ciphertext is rejected by AES-GCM authentication.
- No raw AES keys are printed, only pass/fail results.

### 12.4. Limitations so you do not copy verbatim into production

1. **Key registry resides in the JVM:** enforces no HSM/IAM permissions; anyone with process access can bypass it.
2. **Key resources are non-durable:** restarting creates fresh KEKs, so demo ciphertext **cannot be recovered after restart**. Production needs KMS/HSM and key rings/backups.
3. **Demo AES-GCM wrapping:** uses random nonces per Wrap; production must check wrapping scheme/provider, usage bounds, and may prefer **AES-KW/KWP/KMS-native**.
4. **Object authorization is assumed:** `expectedTenant/Object` must be resolved from an authenticated domain/DB, never supplied by the caller.
5. **Records hold mutable `byte[]`:** production must defensively copy and defend against TOCTOU/aliasing.
6. **No parser/serialization hardening:** production needs length limits, canonical encoding, and atomic persistence.
7. **No OS/HSM tenant isolation:** holding multiple keys in one process does not block memory exfiltration.
8. **No rotation/migration/DR:** demo covers KEK v1 only and omits legacy data.
9. **No anti-rollback/freshness:** AEAD tags do not prove a record is the newest version if an attacker replays an entire older valid envelope.
10. **No real rate limiting/auditing:** a KMS broker must log caller, key/version, operation, object, and outcome.
11. **Java zeroization is not absolute:** `Arrays.fill` only shortens the overwritten array's lifetime; providers/JVM can retain copies.
12. **No compliance validation:** “AES-256” and “JCA” do not prove module approval/FIPS compliance.

## 13. KMS/HSM, BYOK, CMEK, and tenant-managed keys

### 13.1. Dedicated KMS resource per tenant

A cloud design may provision a **dedicated KMS key resource per tenant**, carrying:

- Owner, environment, immutable tenant ID, and key purpose.
- Algorithm/spec, origin/provider, key state, rotation policy.
- Per-tenant/workload IAM resource policies/grants.
- Key ID / logical resource reference.
- Backup/replica/region strategy.
- Audit policy and reference to the data dependency inventory.

However, **never assume every cloud KMS supports permissions scoped per material version**. Some manage backing material internally and expose only a logical key ID + opaque ciphertext.

### 13.2. Customer-managed keys and BYOK

A customer may require self-managed keys or bring their own key material:

| Model | Who controls what? | What to evaluate |
| --- | --- | --- |
| **Provider-managed key** | SaaS/provider configures keys and IAM | SaaS admin permissions, tenant scope, provider SLA |
| **Customer-managed key / CMEK** | Customer manages resource/policy within integration scope | Who holds `Decrypt`, revocation capability, uptime, offboarding |
| **BYOK** | Key material generated externally and imported via supported mechanism | Originals/copies, import channel, origin, deletion scope |
| **External key / HYOK-like model** | Customer holds key/capability outside provider domain per architecture | Network dependency, latency, outages, audits, recovery, vendor contract |

**These names do not share identical technical meanings across all products.** Inspect **who holds raw material, who may call crypto operations, who can destroy keys, and how the provider handles outages**.

### 13.3. When a customer revokes a key

If a customer disables or revokes KMS permissions:

- The SaaS may lose the ability to decrypt that tenant's data.
- The key may still exist; revoking capability **does not equal destruction**.
- Previously cached or backed-up plaintext or DEKs may still exist.
- SLAs, notifications, retention, and support/restore behavior upon re-enablement must be defined.
- Never silently bypass revocation via a hardcoded global KEK.

If contracts promise customers a **kill switch on access**, the system must prove **every decryption path** honors it, including caches, exports, backups, and background jobs.

### 13.4. An HSM partition is not merely a namespace string

If hardware-backed isolation is needed, verify the product's partitions/tokens/slots, key attributes (non-extractable/allowed operations), operator roles, backups, HA, and auditing. A key ID prefixed with a tenant name **does not prove** an independent hardware partition was created.

## 14. Policy-as-code for tenant key usage

This illustrative YAML describes a business policy **and is not valid syntax for all KMS platforms**:

```yaml
policyId: tenant-key-isolation-v3
environment: production
tenantIsolation: per-tenant-kek
defaultDecision: DENY
keyPurpose: invoice-dek-wrapping
tenantKeyRegistry: trusted://crypto/tenant-kek-registry
allowedContentAlgorithm: AES-256-GCM
rules:
  - id: TENANT_WRITER
    callerRole: invoice-writer
    operation: Wrap
    when:
      authenticatedTenantMatchesObject: true
      keyTenantMatchesAuthenticatedTenant: true
      keyState: ACTIVE_FOR_NEW_USE
      encryptionContextVerified: true
    decision: ALLOW

  - id: TENANT_READER
    callerRole: invoice-reader
    operation: Unwrap
    when:
      objectReadAuthorizationVerified: true
      keyTenantMatchesAuthenticatedTenant: true
      keyState: [ACTIVE_FOR_NEW_USE, DECRYPT_ONLY]
      encryptionContextVerified: true
    decision: ALLOW

  - id: TENANT_DR_RESTORE
    callerRole: backup-restore
    operation: Unwrap
    when:
      recoveryTicketApproved: true
      grantTimeBound: true
      tenantRecoveryScopeVerified: true
    decision: ALLOW_CONDITIONAL
auditing:
  include:
    - tenantRef
    - keyRef
    - keyVersion
    - principal
    - operation
    - requestId
    - decision
  exclude:
    - rawKek
    - rawDek
    - plaintext
    - bearerToken
```

**Key takeaway:** conditions such as `objectReadAuthorizationVerified` and `authenticatedTenantMatchesObject` must be **computed by a trusted backend**. Never pass a client-sent boolean field as authorization proof.

### 14.1. “Declared policy” vs. “enforced policy”

Audits should compare three states:

- **Declared:** Tenant A maps to KEK A; reader-A only Unwraps A.
- **Configured:** Do actual IAM/provider policies/grants enforce that?
- **Observed:** Do KMS/broker logs show any cross-tenant operations?

If declared rules look sound yet configured IAM gives `crypto-broker` access to all keys without scope checks, **the threat model has not met its isolation goal**.

## 15. Rotating a tenant's key without disrupting other tenants

Rotations happen due to cryptoperiods, policy migrations, compromise, provider changes, or customer requests.

### 15.1. Key states

| Logical state | New Wrap/Encrypt | Historical Unwrap/Decrypt | Meaning |
| --- | --- | --- | --- |
| **CREATED/PENDING_APPROVAL** | No | No | Newly provisioned key |
| **ACTIVE_FOR_NEW_USE** | Yes per policy | Yes per policy | Tenant's current active key |
| **DECRYPT_ONLY** | **No** | Yes within retention | Legacy key post-cutover |
| **DISABLED/SUSPENDED** | No | Typically blocked by provider | Temporary quarantine |
| **PENDING_DESTRUCTION** | No | Provider policy, usually blocked | Awaiting destructive workflow |
| **DESTROYED** | No | No if material is truly destroyed | Cannot re-enable the same material |

These states represent **business policies**, not necessarily direct provider API states. If KMS lacks native `DECRYPT_ONLY`, enforce it in IAM/broker layers and test it in production.

### 15.2. Independent rotation for tenant A

```mermaid
flowchart TD
    A["Tenant A: KEK v1 ACTIVE"] --> N["Provision KEK v2"]
    N --> I["IAM + registry + recovery checks"]
    I --> C["Cut over A new writes to v2"]
    C --> R["A v1 DECRYPT_ONLY"]
    R --> M["Rewrap old DEKs when needed"]
    M --> V["Verify live/backup/DR dependencies"]
    V --> D["Retire/destroy v1 only when approved"]
    B["Tenant B: KEK v7"] -.-> ST["Unchanged by tenant A rotation"]
```

Other tenants should not have to rotate just because A changes its KEK. However, a shared root/credential/admin compromise can demand a broader response.

### 15.3. Rewrap vs. re-encrypt

- **Rotate KEK:** create/select a new KEK version for new data.
- **Rewrap DEK:** the same DEK is wrapped again under the new KEK; payload ciphertext can remain untouched if **payload AAD does not bind mutable KEK metadata** and the wrapping header is authenticated.
- **Re-encrypt with a new DEK:** changes the payload encryption material; needed when a DEK leaks/weakens or algorithms change.
- **Move tenant:** may require changing KEK/DEK, updating tenant AAD, and data ownership rather than editing only a DB column.
- **Revoke IAM:** stops KMS API calls without deleting raw keys already cached in memory or exported.

If a **DEK has leaked**, simply re-wrapping that DEK under a new KEK **does not restore confidentiality** for older ciphertext already collected by an attacker.

### 15.4. When payload AAD includes KEK version

If content AAD includes `kekVersion=v1`, updating to v2 breaks the content tag. A valid migration must decrypt and authenticate the payload, then re-encrypt/re-tag under the new AAD (using a fresh nonce if reusing the DEK), or else design upfront for **stable payload AAD and a separately authenticated wrapping header**.

That trade-off must be decided **before** encrypting billions of records.

## 16. Tenant offboarding, deletion, and cryptographic erasure

### 16.1. Deleting a tenant is not simply deleting a KEK

An offboarding tenant can leave behind:

- Live database rows.
- Backups/snapshots/archives.
- Wrapped DEKs, encrypted indexes, and search caches.
- Message queues, export files, data warehouses, analytics copies.
- Customer-operated clients or external processors.
- Local key caches and imported/exported KEK copies.
- Legal holds or retention obligations.

Destroying a tenant KEK before resolving obligations can make retained mandatory data **unrecoverable**. Conversely, if plaintext or raw DEKs still exist elsewhere, destroying the KEK **does not prove** cryptographic deletion.

### 16.2. Tenant-level crypto-erasure

**Cryptographic erasure** can be understood as making ciphertext practically unrecoverable because the necessary keys were destroyed across **all recovery paths within scope**.

Common prerequisites:

1. Tenant data was encrypted with a sound scheme and keys of sufficient entropy.
2. No **raw DEKs/KEKs** or key material copies capable of decrypting the data remain.
3. Backups/replicas/escrow/imported copies are handled per policy.
4. No plaintext remains in logs/exports/indexes out of scope.
5. Provider confirms final key destruction per contract.
6. Retention/legal holds, backup/DR, and data ownership are cleared.
7. Audit evidence documents scope and timestamps.

**Deleting an alias/key reference does not destroy material.** `Disabled` differs from `Destroyed`. An original BYOK copy inside a customer's HSM can still be re-used if not destroyed.

### 16.3. Offboarding one tenant must not destroy another tenant's key

This is a major benefit of per-tenant KEKs. Still, verify:

- Key IDs/owners/tenants are never mis-mapped.
- Shared parent keys/HSM partitions are never deleted instead of the tenant child.
- Restore paths or tenant merges no longer depend on the key slated for destruction.
- Destruction enforces explicit target resources, approvals, and negative tests on neighboring tenants.
- Audit records retain appropriate metadata without retaining raw secrets indefinitely.

## 17. Backups, disaster recovery, and cross-region

A backup holding ciphertext without the corresponding KEK/key version **may be unrecoverable**.

### 17.1. Each tenant needs a dependency inventory

```yaml
tenantId: t-A
keyPurpose: invoice-dek-wrapping
keyRef: billing/t-A/invoice-kek
activeVersion: v2
historicalVersions: [v1]
liveEncryptedObjects:
  - storageRef: invoices/t-A
    keyVersions: [v1, v2]
backupDependencies:
  - backupRef: monthly-archive-2026-10
    requiredVersion: v1
  - backupRef: nightly-2026-11
    requiredVersion: v2
recoveryPolicyRef: tenant-dr-v3
lastRestoreTest: "2026-11-28"
```

Illustrative schema; stores no raw keys. Tenant/object reference details can still be sensitive and require access control and retention policies.

### 17.2. Restore drills must verify end-to-end

1. Select the backup matching the tenant and retention period.
2. Restore ciphertext, wrapped DEK, tenant/object IDs, schema/version metadata.
3. Verify the trusted tenant-key registry still holds exact required keys/refs.
4. Verify restore IAM/principal holds access under an approved DR ticket.
5. Unwrap the right KEK version and verify AES-GCM tag/AAD.
6. Validate record counts, integrity, and ownership of restored data.
7. Record per-tenant evidence without printing plaintext/raw DEKs.
8. Revoke the DR grant upon completion.

Checking solely that “the backup file downloads” does not prove tenant data **decrypts and restores cleanly**.

### 17.3. Regions, replication, and key references

Cloud KMS resource IDs often encode project/account/region. When tenants require data residency:

- Identify where **raw key material, encrypted blobs, KMS operations, and backups** reside per provider contract.
- Choose regions/replicas aligned with policy and legal/compliance reviews.
- Never manually rewrite key ID strings inside ciphertext during cross-region restores.
- Use official replication/import/re-wrap/migration mechanisms.
- Test failover together with permissions and wrapping context.
- Never broaden IAM across every region solely for “easier DR.”

### 17.4. Outage risks for customer-managed keys

A tenant may disable its key or allow a KMS subscription to expire. The system must define its behavior:

- Halt reads/writes on affected data, or operate in an explicit degraded mode?
- Notify the tenant owner, support, and SRE?
- Retain ciphertext and audits intact without decrypting?
- Is there any contractually/retention-authorized recovery path?
- Never fall back to a global plaintext key contrary to customer expectations.

## 18. Caching, quotas, performance, and cost

**Per-tenant KEKs** improve isolation yet raise operational overhead. At tens of thousands of tenants, factor in key counts, KMS API quotas, IAM grants, inventory size, billing, and latency.

### 18.1. Choosing cache points

| Cache | Benefit | Risks / controls |
| --- | --- | --- |
| **Key ID/metadata registry** | Fewer KMS Describe calls, fast resolution | TTL/invalidations, reject stale state post-revocation |
| **Wrapped DEK** | Can live long-term beside ciphertext | Ciphertext only; still requires integrity/tenant binding |
| **Plaintext DEK** | Cuts KMS unwrap latency | Memory exfiltration, cross-tenant cache-key collisions, stale grants |
| **Key handle/session** | Reduces provider connection setup | Session timeout, authz context, identity rotation |
| **Public signing key/JWKS** | Fast verification | TTL, issuer trust, revocation/rotation |

When caching raw DEKs, cache keys must incorporate **authenticated tenant, object, key ID/version, encryption context, and relevant purpose** per architecture; never key solely by `objectId` if IDs can collide across tenants.

**Revoking KMS permissions does not immediately evict raw DEKs already cached.** If contracts mandate immediate tenant revocation, you need eviction/invalidation policies, process security, and tight lifetimes for plaintext keys.

### 18.2. Quotas and API rates

Metrics to size:

- Objects encrypted/decrypted per second?
- One KMS call per object or per batch?
- Can one tenant's traffic spike throttle other tenants?
- What quotas apply per account/project/key/region?
- Can simultaneous DR recovery of millions of objects exceed limits?
- Can local AEAD with ephemeral DEKs wrapped via KMS batch calls cleanly?

Quotas are not only billing issues: one tenant can create **noisy-neighbor** exhaustion and starve other tenants' key operations. Admission controls, per-tenant budgeting, backoff, and capacity planning are required.

### 18.3. Never sacrifice isolation purely for latency

An anti-pattern is caching a **global plaintext KEK** or storing key bytes in a shared singleton to “avoid calling KMS.” An optimization can turn one process compromise into a cross-tenant breach.

Before tuning, distinguish **KMS Wrap/Unwrap latency**, **local AES-GCM throughput**, metadata caching, and threat-model tolerance.

## 19. Auditing: tracing key use per tenant

### 19.1. Illustrative event schema

```yaml
event: crypto.tenant-key.use
eventTime: "2026-11-28T09:00:00Z"
requestId: "req-tenant-047"
authenticatedPrincipal: "principal://prod/billing/invoice-reader"
tenantId: t-A
objectRef: INV-0042
keyReference: billing/t-A/invoice-kek
keyVersion: v2
keyPurpose: invoice-dek-wrapping
operation: Unwrap
policyVersion: tenant-key-isolation-v3
businessAuthorization: ALLOW
kmsOperationRef: kms-op-047
result: success
rawKeyMaterialLogged: false
```

Academic schema only. Never log raw DEKs/KEKs/private keys, plaintext, bearer tokens, sensitive salts if used, seeds, or HSM session secrets. **Key IDs/tenant IDs can also be sensitive**; restrict audit readers, retention, and exports.

### 19.2. Metrics and alerts

| Signal | Potential indicator |
| --- | --- |
| Tenant B Unwrap by a routine tenant A principal | Cross-tenant IAM/broker bug or abuse |
| Tenant A's KMS resource accessed from staging | Environment separation failure |
| Key ref mismatch between envelope and registry | Metadata tampering or migration bug |
| Unusual decryption volume for one tenant | Data exfiltration / compromised workload |
| Retired KEK still used for new Wraps | Incomplete rotation cutover |
| Missing key ref/version on encrypted object | Recoverability at risk |
| One tenant spawning excessive keys | Key sprawl, quota abuse, or loop bug |
| Spike in Unwrap/Decrypt denials | IAM drift, attack probing, or provider outage |
| Missing broker→KMS audit correlation | Traceability or logging gap |
| Unwrap activity for an offboarded tenant past revocation date | Unclosed grants, caches, or recovery paths |

### 19.3. Audit coverage

KMS logs typically see the **direct caller principal**. If a crypto broker fronts multiple users/tenants, emit a **correlation ID** and broker audit logs to link the upstream authenticated caller, object, and tenant.

When raw KEKs/DEKs are exported and used locally, KMS **cannot observe every key use**; this is another reason to curb exports and prefer key handles/operations where fitting.

### 19.4. Avoid high-cardinality metric explosions and metadata leaks

Do not embed unbounded tenant IDs/object IDs as metric labels on every time series. Aggregate by tier, region, status, and operation, relying on **secured logs/traces** for per-tenant drill-downs. Audit stores themselves must satisfy security policies.

## 20. Case study: invoice SaaS on a single shared KEK

### 20.1. Initial situation

A SaaS platform with 500 tenants:

- Every invoice gets its own DEK.
- All DEKs are wrapped under **one KEK `invoice-global-kek`** in KMS.
- `invoice-reader` uses a single service account holding `Decrypt` across this KEK.
- Tenant ID sits only in a DB column, with no AAD or context.
- When one tenant offboards, operators cannot cryptographically erase only that tenant's data while preserving others.

### 20.2. Risks

1. Exposing the raw global KEK unlocks wrapped DEKs of **all tenants** if an attacker holds ciphertext and context.
2. Any broker authorized on the global KEK can decrypt objects of other tenants if business authorization has a flaw.
3. Metadata/ciphertext swapped across tenants may evade AEAD detection if tenant/object are unbound.
4. Customer-requested rotation affects the shared KEK or demands custom migration logic.
5. Crypto-erasure of tenant A via KEK destruction is impossible while that KEK protects other tenants.
6. Audits show only the global key, obscuring the tenant unless the broker records context.

### 20.3. Phased remediation

**Phase 1 — Close authorization gaps:**

- Fix row/object permissions and authenticated tenant resolution.
- Never trust client-supplied tenant/key references.
- Bind tenant/object into AAD/wrapping context on new writes.
- Separate writer/reader IAM and add per-tenant monitoring.

**Phase 2 — Provision per-tenant KEKs:**

- Create KEKs A/B/C... in KMS per approved scheme.
- Trusted registry maps immutable tenant ID → KEK resource/version.
- Restrict IAM/broker policies to exact purposes and scopes.
- Writers switch to tenant-specific KEKs for **new wrapped DEKs**.

**Phase 3 — Historical migration:**

- Inventory records and backups still under the global KEK.
- For legacy wrapped DEKs, **authenticate/decrypt under proper context before migrating**.
- Re-wrap to the new tenant KEK; if payload AAD changes, re-encrypt/re-tag per schema.
- Use optimistic locking / atomic envelope updates, audits, and restore tests.
- Retain the global KEK in legacy state per retention, destroying it only once dependencies clear.

**Phase 4 — Harden the control plane:**

- Scope permissions on per-tenant resources and operations; consider segregated accounts/partitions for sensitive customers.
- Monitor tenant-key usage, grant drift, rotations, and anomalous unwraps.
- Run cross-tenant negative tests and DR restore drills.
- Review imported copies/secret caches and key-compromise runbooks.

### 20.4. Expected outcomes—never pre-claimed

A finished design **can narrow the blast radius** of one KEK and allow per-tenant rotation/offboarding. Yet you must verify **KMS grants, broker policy, key material independence, AAD integrity, backup dependencies, and cache behavior** before claiming the desired isolation is achieved.

## 21. Case study: customer requires self-managed keys

An enterprise customer demands:

> “Our data must use a key we can disable or rotate without impacting other customers.”

### 21.1. Questions to align on

- Does the customer control the **KMS resource/policy**, raw material, or merely an alias?
- When the customer disables the key, within what window must the service **stop returning plaintext**?
- Does the app cache DEKs, what is the TTL, and are they purged on revocation?
- Where do backups/DR keep KEKs or imported copies?
- Are there data residency, FIPS/validation, or dedicated audit demands?
- Is rotation **customer-initiated** or SaaS-executed under SLA?
- When customer KMS is unavailable, does the system error out, queue requests, or use an approved DR path?
- Who bears liability for data loss if the customer destroys key material before retention expires?

### 21.2. Conditional design

One option gives each tenant a **CMEK/KMS resource** managed by the customer or SaaS under contract. The SaaS calls Wrap/Unwrap over an approved linked IAM/credential. Data keys wrap under the tenant's key, metadata/versions persist with ciphertext, and audits can be shared as permitted.

However, if the customer expects disabling a key to **immediately render all plaintext inaccessible**, the system must prove **no cached raw keys/plaintext or export paths remain usable**. Such promises must be empirically verified, not inferred from a KMS console toggle.

### 21.3. Unsuitable approach

Never copy a raw customer KEK into application config and market it as “customer-controlled encryption.” When the SaaS keeps a private raw KEK copy the customer cannot revoke, the customer's revocation right may be meaningless by design.

## 22. Incident response: tenant A key exposure

### 22.1. Distinguishing material exfiltration from capability abuse

| Incident | Possible scope | Factors guiding decisions |
| --- | --- | --- |
| Tenant A object raw DEK exposed | Object/batch encrypted by that DEK | Was ciphertext accessed? Is the DEK still active? |
| Tenant A raw KEK exposed | Wrapped DEKs of tenant A | Backups, exports, key copies, data dependencies |
| Reader-A principal compromised | Operations permitted by IAM/broker | Grant scope, logs, caches, tenant binding |
| Global broker principal compromised | Many tenants if permissions are broad | Key policies, business auth, KMS logs |
| Master-derived key root exposed | All tenants derived from that root | KDF inputs, derivation metadata, rotation strategy |
| Key registry tampered | Misdirection/cross-tenant or DoS | Registry integrity, change logs, authoritative mappings |
| Single-region KMS outage | Availability for tenants in that region | DR key continuity, IAM, failover |

### 22.2. Runbook

1. **Detect and confirm:** key ref/version, tenant, key type, principal, operation, time window.
2. **Contain impact:** revoke grants, isolate compromised credentials/broker instances, or disable the key per runbook.
3. **Preserve evidence:** KMS/HSM operation logs, broker/data access logs, change history, backup references.
4. **Scope data:** wrapped DEKs, ciphertext, exports, queues, snapshots linked to that key version.
5. **Check cross-tenant paths:** could the attacker invoke other KEKs via admin or broker roles?
6. **Generate clean KEK/DEK** via CSPRNG/KMS/HSM commensurate with exposure.
7. **Migrate at the right layer:** rewrap DEKs if only key wrapping broke while DEKs remained protected; re-encrypt with new DEKs if raw DEKs/data leaked or policy demands.
8. **Update IAM/registry/caches**, preserving authenticated tenant mapping.
9. **Execute read/restore tests** for tenant A and **regression tests for tenant B**.
10. **Retire/destroy per retention/legal holds**, ensuring copies outside KMS are also addressed.
11. **Notify, audit, and conduct postmortem** per obligations and contracts.

**Never declare tenant B safe merely because it has a separate KEK** if shared credentials, a master/root key, or an HSM admin were compromised.

### 22.3. Rewrap does not invalidate an exposed DEK

If an attacker holds a **raw DEK**, re-wrapping that DEK under a new KEK does not render previously captured ciphertext unreadable. Consider **re-encrypting payloads with new DEKs**, assessing plaintext exposure, and sanitizing copies/exports.

### 22.4. Key destruction does not erase copies

Deleting tenant A's KEK in KMS **does not remove raw KEKs already exported/imported elsewhere**. KMS `Disabled` also does not prove material destruction. Proof of destruction requires provider state and copy-inventory reconciliation.

## 23. Common misconceptions

| Misconception | Reality |
| --- | --- |
| “Having a `tenant_id` column in the DB means keys are isolated.” | Metadata proves neither independent key material nor proper IAM. |
| “Shared KEK + tenant context gives each tenant a separate key.” | Context binds data; it does not create independent key material. |
| “Per-tenant KEKs make cross-tenant decryption impossible.” | Flawed broker/IAM/tenant auth can still pick KEK B. |
| “A tenant's Key ID is a secret credential.” | Key IDs are generally references; IAM and business auth grant access. |
| “A non-exportable KEK cannot be abused.” | `Unwrap/Decrypt` APIs can still be abused. |
| “One DEK per tenant is always best.” | Intra-tenant blast radius can be large; per-object/batch DEKs are often better. |
| “A tenant ID works as an AES key because it's a UUID.” | Tenant IDs are identifiers without guaranteed secret entropy. |
| “Hashing a tenant ID yields a secure 256-bit key.” | Hashing adds zero entropy to a public input. |
| “HKDF-derived tenant keys are completely independent of the master.” | Master compromise can compromise all derived keys. |
| “KMS encryption context is always available for every operation.” | Support and semantics vary by provider and key type. |
| “Valid AAD eliminates the need for business authorization.” | AAD authenticates bytes; it does not prove the caller may read them. |
| “mTLS between services suffices to authorize tenants.” | Workload identity differs from object/tenant authorization. |
| “Changing `current` alias makes historical data automatically use the new key.” | Legacy wrapped DEKs/ciphertexts still need their historical version or migration. |
| “Rotating a KEK rotates every object's DEK.” | DEKs often stay unchanged after rewrap. |
| “Re-wrapping a leaked raw DEK restores safety.” | An attacker holding the DEK can still read captured ciphertext. |
| “Random GCM nonces can never collide.” | Random nonces still carry birthday-bound risk; apply usage limits/strategies. |
| “Separate KMS accounts per tenant prevent admin compromise from affecting others.” | Shared trusts/admins/automation can span multiple accounts. |
| “Destroying tenant A's KEK erases all data of A.” | Backups, raw DEKs, plaintext exports, and copies may remain. |
| “Disabling a customer key always cuts off reads instantly.” | Apps may cache plaintext/DEKs or have recovery paths. |
| “A shared backup key doesn't harm isolation.” | Shared recovery material/permissions create a common failure domain. |
| “Caching DEKs by object ID is enough.” | Object IDs can collide across tenants; scope by tenant/context/version. |
| “Logging only the service broker in KMS audits traces tenants well enough.” | Upstream authenticated caller and object/tenant correlation are needed. |
| “Sharing one database precludes cryptographic isolation.” | Per-tenant KEKs / per-object DEKs can work, yet all controls must be assessed. |
| “Storing tenant name in AAD is best.” | Display names change; use immutable IDs and versioned contexts. |

## 24. Tenant key isolation test matrix

| Area | Scenario | Expected behavior |
| --- | --- | --- |
| **Tenant membership** | User A calls API against tenant B | Rejected before any crypto operation. |
| **Object ownership** | Reader A supplies object ID of B | Rejected even if reader holds IAM Decrypt-A. |
| **Key registry** | Tenant A selects keyRef of B | Rejected on exact mapping/purpose. |
| **Principal IAM** | Writer-A invokes Unwrap-B | Denied by provider/broker. |
| **Shared broker** | Broker receives header `X-Tenant=B` from A | Header never treated as authorization. |
| **Per-tenant KEK** | Raw KEK A tries to unwrap wrapped DEK B | Authenticated unwrap fails for independent keys. |
| **Payload AAD** | Ciphertext of A tagged with `tenant=B` | Rejected by AEAD tag or trusted context. |
| **Wrap AAD** | Wrapped DEK A labeled with B's keyRef/tenant | Rejected by authentication/registry. |
| **Wrong object** | Attaching ciphertext A-001 to A-002 | Rejected by AEAD or domain authorization. |
| **Tampered nonce/tag** | Flipping one byte of GCM ciphertext/tag/nonce | AEAD decryption fails. |
| **Algorithm downgrade** | Header requests `AES/ECB` | Rejected by allowlist, zero fallback. |
| **Key version** | Retired KEK v1 still invoked by writer | New Wrap blocked, producer alerted. |
| **Legacy decrypt** | Backup holds wrapped DEK under v1 | Authorized reader/DR can Unwrap while in retention. |
| **Rotation isolation** | Rotating KEK A v1→v2 | B keeps Encrypt/Decrypt working seamlessly. |
| **Migration atomicity** | Wrapped DEK updates without updating keyRef | Partial update never committed. |
| **Concurrent migration** | Two jobs rewrap the same object | Optimistic locking/transactions prevent conflict. |
| **KMS encryption context** | Unwrapping with another tenant's context | Fails per provider contract where supported. |
| **Cross-region DR** | Restore tenant A in secondary region | Trusted mapping/provider recovery succeeds; no ad-hoc key ID edits. |
| **BYOK revoke** | Customer disables key | Behavior honors SLA with no global fallback secret. |
| **Cache revocation** | Raw DEK A cached after revocation | Eviction/invalidation policy takes effect per design. |
| **Admin compromise** | One admin controls all tenant keys | Flagged in SoD review; never claimed as full isolation. |
| **Master compromise** | Root-derived key exposed | All dependent tenants assessed. |
| **Backup isolation** | Backup A contains raw KEK B | Violation; quarantine and investigate. |
| **Tenant merge/split** | Moving objects from A to B | Migrate AAD/key material/auth, not just `tenant_id`. |
| **Tenant offboarding** | Delete tenant A while B stays active | B unaffected; destruction targets only A. |
| **Restore after deletion** | Restore backup A after KEK is Destroyed | Never assumed decryptable; resolved prior to destruction. |
| **Monitoring** | Sudden Unwrap spike from A | Alert fired with object/identity/key correlation. |
| **Audit logging** | Event contains raw DEK/KEK | Rejected/redacted and handled as secret exposure. |
| **Quota/noisy neighbor** | Tenant A triggers KMS throttling | Tenant B keeps meeting SLA per capacity/isolation plan. |
| **Parser limits** | Oversized keyRef/tenant header | Rejected before allocations/KMS calls. |

## 25. Production checklist: key separation by tenant

1. **Tenant model:** Is there an immutable tenant ID with clear owner/membership/roles, never substituting display names?
2. **Threat model:** Are we mitigating raw DEK leaks, raw KEK leaks, KMS API abuse, or shared admin failure?
3. **Isolation level:** Is shared KEK/context, per-tenant KEK, per-purpose key, or separate account/HSM partition justified?
4. **Key material:** Are KEKs genuinely independent where policy requires, not aliases pointing to identical material?
5. **Key purpose:** Are invoices, HMACs, signing, KEMs, and backups governed by distinct per-tenant usage limits?
6. **DEK granularity:** Does per-object/batch/tenant DEK sizing align with blast radius and throughput?
7. **Key generation:** CSPRNG/KMS/HSM with proper algorithm/strength, never hashing tenant IDs into keys?
8. **Root of trust:** Would a master/derived-key compromise impact other tenants?
9. **KMS custody:** Are KEKs/private keys non-exportable when needed, with copies/imports/BYOK origin tracked?
10. **Authentication:** Are caller/workload identities verified rather than trusting client-declared `tenantId`?
11. **Business authorization:** Are tenant/object permissions checked before Unwrap/Decrypt/returning plaintext?
12. **Trusted registry:** Does exact mapping `(tenant, purpose, environment) → (key resource, version/state)` have ownership and auditing?
13. **IAM:** Is reader-A blocked from Unwrap-B and writer-A blocked from Decrypt-B, verified by negative tests?
14. **Crypto broker:** If a shared principal has broad access, are upstream identity and tenant/object scopes checked against confused deputy attacks?
15. **Encryption context:** Are tenant/object context/AAD cryptographically bound per provider/suite without treating context as secret?
16. **AAD schema:** Canonical, versioned, with domain separation between payload and wrapping?
17. **Algorithm policy:** Only approved AEAD/wrapping suites allowed, denying client cipher choice?
18. **Nonce strategy:** AES-GCM avoids nonce reuse per key, with usage bounds and multi-instance planning?
19. **Envelope:** Are tenant/object, key ID/version, wrapped DEK, nonces/tags, and format persisted atomically?
20. **No raw secrets:** Are Git, DBs, logs, CI, images, and co-located backups free of raw DEKs/KEKs/peppers/private keys?
21. **States:** Are `ACTIVE_FOR_NEW_USE`, `DECRYPT_ONLY`, `DISABLED`, and `DESTROYED` mapped/enforced cleanly on the provider?
22. **Rotation:** Can tenant A rotate independently of B while keeping legacy decrypt/backup working?
23. **Rewrap trade-off:** Does payload AAD bind KEK version, and are rewrap vs. re-encrypt triggers defined?
24. **Tenant move:** Do merges/splits/renames migrate keys/AAD/authorization/metadata cleanly?
25. **Customer-managed keys:** Is the impact of customer disable/revoke/expiry on availability, caches, DR, and SLAs documented?
26. **Caching:** Are cache keys scoped by tenant+object+key ref/version/context, and raw DEK lifetime/revocation enforced?
27. **Quotas:** Are key counts, API rates, KMS costs, noisy-neighbor risks, and DR bursts accounted for?
28. **Region:** Do data residency and key/replica/storage locations comply with policies?
29. **Backup/DR:** Does each tenant have a dependency inventory and restore drills testing legacy KEK/versions?
30. **Offboarding:** Are retention/legal holds, backups, exports, caches, and imported copies resolved prior to destruction?
31. **Crypto-erasure:** Claimed only after all material recovery paths in scope are handled with evidence?
32. **Auditing:** Log tenant, principal, operation, key/version, and provider ref secret-free with broker→KMS correlation?
33. **Monitoring:** Alerting on cross-tenant Unwrap, unknown key refs, key state drift, quota abuse, decryption spikes?
34. **Incident response:** Can responders distinguish DEK-A exposure, KEK-A exposure, broker credential compromise, and master/root compromise?
35. **Negative tests:** Wrong tenant/object/key, tampered AAD/ciphertext, retired key, failed restore, KMS outage, and rollback?
36. **Ownership:** Which team owns provisioning, rotation, grants, customer support, offboarding, and final destruction?

**Remember:** **Key separation by tenant** narrows incident blast radius, yet its effectiveness hinges on **both key material and key usage permissions**. A commonly effective design combines **per-tenant KEKs + per-object DEKs**, persists wrapped DEKs and key references/versions alongside ciphertext, authenticates tenant/object bindings via AAD and wrapping context, and enforces IAM plus business authorization before every operation. Never confuse **a shared KEK with tenant context** for material isolation, never turn key IDs into credentials, never treat public tenant IDs as secrets, and never let a crypto broker become a confused deputy. Safe operation across the full lifecycle also demands **per-tenant rotation, historical backup readability, monitoring, incident response, offboarding, and verifiable destruction**; only then does key separation genuinely protect one tenant's data from incidents in another.
