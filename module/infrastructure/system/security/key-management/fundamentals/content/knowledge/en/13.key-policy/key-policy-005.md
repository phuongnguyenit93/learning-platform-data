# Key usage policy: governing who may use cryptographic keys, for what, and under what conditions

> **Chapter:** Key policy  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS

A cryptographic key can be generated with the right algorithm, stored safely in a KMS/HSM, and marked non-exportable, yet the system **can still be compromised** if applications are allowed to use the key for the wrong purpose. For example, a workload that only needs to encrypt invoices also holds **Decrypt** permissions across all customer records; a signing service uses the same private key to sign arbitrary JSON; or a JWT verifier accepts signatures from a key belonging to a different issuer. These are failures of **key usage policy**.

**Key usage policy** is the set of rules defining **which cryptographic operations a key or key version may perform, by which principals, for which purposes/data, in which environments, and within what time windows and limits**. It also specifies when operations must be denied, how usage is audited, and how permissions change upon rotation, suspected compromise, or retirement.

A good policy is not just written in documentation; it must be **enforced wherever the key can actually be used**: HSM/KMS key object attributes, IAM/resource policies/grants, signing/encryption services, key-version routing layers, and data-level authorization logic. A `purpose: "signing"` flag in a database provides defensive value only if no alternate path lets a workload use that same key for decryption or MAC generation.

Within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, key usage policy bridges symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, auditing, and the key lifecycle **generate -> provision -> store -> use -> rotate -> revoke -> destroy**. This lesson focuses on **usage rules**, without conflating them with all features of a single KMS vendor.

After this lesson, learners can:

- Distinguish **key usage policy**, IAM, provider key policies, HSM key attributes, cryptoperiods, and business authorization.
- Express rules in terms of **principal, key ID/version, action, purpose, resource/tenant, time, state, and limits**.
- Separate **Encrypt/Decrypt**, **Wrap/Unwrap**, **Sign/Verify**, **GenerateMac/VerifyMac**, and **Encapsulate/Decapsulate** permissions per threat model.
- Understand why a **non-exportable key** can still be abused as a signing/decryption oracle.
- Design key usage policies for **DEK/KEK and envelope encryption**, signing keys, HMAC, KEM, peppers, and legacy data.
- Use configuration and Java 17 examples to illustrate policy evaluation; build checklists, tests, and incident response workflows.

## 1. What is a key usage policy and what does it protect?

A key usage policy must answer at minimum:

1. **Which key?** Immutable key ID, material version, algorithm, and management origin.
2. **Who uses it?** Workload/service identity, role, operator, or authenticated client.
3. **What may they do?** Encrypt, decrypt, wrap, unwrap, sign, verify, MAC, derive keys, or decapsulate.
4. **On what data?** Tenant, object, document type, environment, data classification, and purpose.
5. **Under what conditions?** Active/retired state, cryptoperiod, approvals, quotas, key version, and protocol constraints.
6. **How is it proven?** Audit events, approval ID, policy version, denial reason codes, and monitoring metrics.

Conceptually, an authorization decision can be modeled as:

\[
\operatorname{Allow}(p,k,a,c,t) =
\operatorname{Authenticated}(p)
\land \operatorname{ValidKey}(k)
\land \operatorname{PermittedOperation}(k,a)
\land \operatorname{AuthorizedContext}(p,k,a,c)
\land \operatorname{WithinUseWindow}(k,a,t)
\land \operatorname{WithinLimits}(k,a).
\]

Where:

| Symbol | Meaning |
|---|---|
| \(p\) | Principal / authenticated workload or actor identity |
| \(k\) | Specific key, including ID and version when supported |
| \(a\) | Requested operation, e.g., `SIGN` or `DECRYPT` |
| \(c\) | Trusted context: environment, tenant, object, purpose, approval |
| \(t\) | Execution timestamp from an authoritative clock |

**Default deny** is the right posture: when information is missing, purpose mismatches, or authorization cannot be proven, refuse the operation. However, a policy engine must have a clear contract on evaluation order, multi-layer permissions, and error handling; writing a logical formula alone does not secure a system.

### 1.1. Simple example

An organization runs three services:

```text
orders-writer:
  may Encrypt with orders-dek-v3 for orders of the matching tenant.
  may not Decrypt data belonging to another tenant.

orders-reader:
  may Decrypt records the caller is authorized to read.
  may not unilaterally Rotate/Delete keys.

invoice-signer:
  may Sign approved invoices with invoice-sign-v5.
  may not sign JWTs or payment orders with this key.
```

Here, policy goes beyond **whether the key API can be called**: `orders-reader` still needs **per-record** authorization before decrypting, and `invoice-signer` must verify approval of the **specific payload** before signing.

### 1.2. Four common security objectives

- **Confidentiality:** restrict who can produce or recover plaintext via Encrypt/Decrypt/Unwrap.
- **Integrity and authenticity:** restrict who can create signatures, MACs, or tag-valid ciphertexts.
- **Blast-radius reduction:** partition keys by tenant, environment, purpose, and lifetime so one flaw does not expose the entire system.
- **Auditability:** know who used a key, under which permission, when, and why.

Policy does not replace sound cryptography: a properly authorized DEK that reuses an AES-GCM nonce under the same key still breaks security.

## 2. Distinguishing related policy layers

Cloud products may use **key policy** to mean a specific resource policy. This lesson uses **key usage policy** in the sense of an **end-to-end usage policy**, broader than a single IAM JSON document or HSM flag.

| Layer | Primary decision | Example | Limitation |
|---|---|---|---|
| **System-wide key usage policy** | Purpose, role, operations, cryptoperiod, allowed data | "Only service A signs approved invoices" | Must be implemented/enforced by lower layers |
| **KMS key policy/resource policy/IAM** | Which principal can call which action on which key ID/ARN | Allow role `billing-signer` to call `Sign` on specified key | KMS usually does not understand invoice workflows or object rights |
| **HSM key object attributes** | Algorithms and operations supported/allowed by key object | `sign=true`, `decrypt=false`, `extractable=false` where supported | Provider-dependent; does not replace content approvals |
| **Application authorization (RBAC/ABAC)** | Can caller act on specific resource/tenant? | User X can read invoice Y | Bypassed if caller can invoke KMS directly |
| **Cryptoperiod/lifecycle policy** | When key may create new output vs. process old data | Stop new Encrypt from day N | Does not automatically update IAM, aliases, or caches |
| **Protocol/cryptographic rules** | Are algorithm, nonce, KDF, tag, key usage compliant with specs? | Unique AES-GCM nonce per DEK | Does not know whether caller/tenant is authorized |
| **Audit/monitoring policy** | Record and alert on usage behaviors | Alert on `Sign` outside approval flow | Detection does not replace pre-action prevention |

**Important note:** each cloud KMS combines identity policies, resource policies, grants, and conditions differently. Never assume "an IAM allow definitely grants key access" or "resource policy always overrides IAM" without checking the provider's permission model. The safe path is to **test effective permissions in the actual target environment**.

### 2.1. Usage policy vs. key administration policy

Permissions like creating keys, updating policies, disabling, scheduling deletion, or exporting differ from `Encrypt` or `Sign`. Group them clearly:

- **Usage permissions:** Encrypt, Decrypt, GenerateDataKey, ReEncrypt, Sign, Verify, GenerateMac, VerifyMac, DeriveKey, WrapKey, UnwrapKey, or Decapsulate depending on service.
- **Administrative permissions:** create, import, set aliases, rotate, grant/revoke access, update policies, disable, and destroy.
- **Audit permissions:** read non-secret metadata and logs, monitor changes.

If a runtime principal has both `Sign` and permission to **edit the key policy to grant itself more rights**, separation of roles on paper becomes meaningless.

### 2.2. X.509 key usage is not the full usage policy

**X.509** certificates can carry **Key Usage (KU)** and **Extended Key Usage (EKU)** extensions to constrain certificate purpose, such as digital signature or server authentication. This is **a verifier/PKI policy layer**, distinct from the policy controlling private key use inside an HSM.

A certificate with a valid `serverAuth` EKU does not authorize using that private key to **sign invoices**, and an HSM allowing `Sign` does not guarantee a certificate suits every purpose. For TLS/PKI, verify full chains, names/SANs, KU/EKU, validity periods, and revocation in context.

## 3. Rule model: who, which key, which operation, which scope?

To make policy testable, structure each rule concretely rather than writing vague rules like "only trusted services may use keys."

| Policy axis | What must be defined | Example |
|---|---|---|
| **Principal** | Workload identity/role, environment, org/partner | `serviceAccount:invoice-signer-prod` |
| **Key selector** | Provider key ID, material version, logical purpose | `invoice-sign-v5` |
| **Operation** | Operations in allowlist | `SIGN`, never `DECRYPT` |
| **Algorithm/key type** | Algorithm and key properties | Ed25519 signing key; AES-256-GCM DEK |
| **Purpose** | Security-meaningful purpose | `invoice-approval` |
| **Resource** | Tenant, object, data classification | `tenant=T-42`, `document=INV-014` |
| **Environment/region** | Prod/staging, data region, cluster | `env=prod`, `region=eu-1` |
| **Time/lifecycle** | Active, new-use window, legacy-use window | `notBefore`/`stopNewUseAt` |
| **Limits** | Rate, quota, invocation count, max data volume | Bounded by key budget and policy |
| **Approval/evidence** | Document or action requiring approval | `approvalId` bound to approved digest |
| **Decision/audit** | Allow/deny, reason, and policy version | `DENY_PURPOSE_MISMATCH` |

### 3.1. Never trust client-asserted context

Suppose a request sends:

```json
{
  "tenantId": "T-42",
  "keyId": "prod-key-of-T-42",
  "purpose": "invoice-approval",
  "approved": true
}
```

If the API trusts all those fields merely because they appear in JSON, an attacker can self-assert `approved=true` and pick someone else's key. **Policy context must be derived from or verified against trusted sources**:

- Tenant from authenticated identity/session and server-side mappings.
- Object permissions from a controlled authorization service/database.
- Key ID from a key registry binding tenant and purpose.
- Approval from a trusted workflow, bound to the **exact data being signed**.
- Time from a server/authoritative clock; never trust a client clock to extend access.

**Client-supplied info can be an input**, but never self-sufficient proof of authorization.

### 3.2. Default deny, explicit deny, and policy composition

A service may span multiple layers: KMS allow, HSM key attributes, IAM allow, business deny, lifecycle deny. The effective result must be **no broader than** any enforcing layer.

```mermaid
flowchart TD
    REQ["Key usage request"] --> ID["Authenticate principal / workload"]
    ID --> CTX["Obtain tenant, object, purpose from trusted source"]
    CTX --> USE{"Operation and algorithm match key usage?"}
    USE -->|"No"| DENY["Deny + audit"]
    USE -->|"Yes"| TIME{"Lifecycle and cryptoperiod permit?"}
    TIME -->|"No"| DENY
    TIME -->|"Yes"| AUTH{"IAM/KMS/HSM and business permissions?"}
    AUTH -->|"No"| DENY
    AUTH -->|"Yes"| LIMIT{"Quota, approval, key/nonce budget valid?"}
    LIMIT -->|"No"| DENY
    LIMIT -->|"Yes"| OP["Execute cryptographic operation"]
    OP --> EVENT["Record audit + usage metrics"]
```

This diagram shows an **intended architecture**. Specific allow/deny rules depend on the KMS and policy engine; ensure all critical checks are enforced **before irreversible actions** like signing a document or decrypting and returning plaintext to a caller.

## 4. Key usage: how key families differ

Never apply one generic action list across all algorithms. Each key has a specific **purpose** and **cryptographic capability**.

| Key/secret | Typical operations | Do not allow arbitrarily |
|---|---|---|
| **AES DEK** | `Encrypt`, `Decrypt` in approved mode | `Sign`, exporting raw key to every app, repeating nonces |
| **KEK / wrapping key** | `WrapKey`, `UnwrapKey`, or KMS data-key ops | Directly encrypting arbitrary objects outside design |
| **RSA/EC/EdDSA private signing key** | `Sign` message/digest per scheme | Decrypting/signing unrelated purposes or exporting private key |
| **Public verification key** | `Verify` signatures | Trusting attacker-supplied key without authenticating issuer |
| **HMAC key** | `GenerateMac`, `VerifyMac` | Sharing across all tenants/partners or repurposing as another secret |
| **KEM recipient private key** | `Decapsulate` when permitted | Signing or letting any caller decapsulate arbitrary records |
| **KEM recipient public key** | `Encapsulate` | Using keys not authenticated to the right recipient |
| **Key agreement private key** | `DeriveKey / ECDH` inside approved protocol | Reusing for signing or off-protocol purposes |
| **Password pepper** | Auxiliary secret in password verification per design | Storing in DB alongside verifier, using as password salt |
| **Password salt** | Public input to password KDF | Treating as a secret key needing KMS Decrypt/Sign gates |

### 4.1. Purpose separation: one key does not do everything

A private key for **JWT signing** should not automatically be used for **software release signing** merely because both call `Sign`. If compromised, a single breach would hit two otherwise independent systems. Separating keys by **purpose, tenant, and environment** limits blast radius.

**Key separation** also applies to derived keys. From a root secret with sufficient entropy, **HKDF** with context info and domain separation can derive distinct subkeys per protocol. However, merely naming two variables `jwtKey` and `invoiceKey` that point to the same key bytes **is not** key separation.

### 4.2. Key algorithms and usages are not interchangeable

- **Ed25519** is a signature algorithm; **X25519** is typically for key agreement. Never share the same key material casually across both.
- **AES-GCM** is AEAD; integrity relies on its tag and unique nonces, and it does not produce publicly verifiable digital signatures.
- **HMAC-SHA-256** creates a MAC from a shared secret; it does not provide non-repudiation like an asymmetric signature scheme under appropriate system assumptions.
- **ML-KEM** is a post-quantum key encapsulation mechanism, not the **ML-DSA** digital signature scheme.
- **RSA-PSS** is a signing scheme, whereas **RSA-OAEP** is a public-key encryption scheme; never switch purpose merely by swapping padding on the same RSA key without dedicated policy and review.

Policy must identify **algorithm and parameter set** (where applicable), not simply `asymmetric=true`.

## 5. Separating creation from verification permissions

A defining trait of key usage policy is that **creation** operations carry different security value than **verification** operations:

| Purpose | Creation permission | Verification permission | Why separate? |
|---|---|---|---|
| **Digital signatures** | `Sign` with private key | `Verify` with public key | Verifiers need no private key; prevents unauthorized signature forgery |
| **HMAC** | `GenerateMac` | `VerifyMac` | Even with a shared secret, API roles can be split to curb abuse |
| **AEAD** | `Encrypt` | `Decrypt/Open` | Reading plaintext is often more sensitive than producing ciphertext |
| **Envelope encryption** | `WrapKey` | `UnwrapKey` | Unwrapping grants access to DEKs and historical data |
| **KEM** | `Encapsulate(pk)` | `Decapsulate(sk)` | Senders only need the public key; decapsulate permission must be guarded |

Not every provider supports fine-grained action splits as shown above. If a symmetric key enters process memory whole, the application holding the key bytes can compute operations unseen by IAM. When **operation-level permissions** must be enforced, pick an architecture keeping keys inside **HSM/KMS** with matching APIs/policies, or isolate keys, apps, and trust boundaries.

### 5.1. "Verify only" for HMAC is not identical to public signature Verify

With digital signatures, a verifier holding **only the public key** is cryptographically unable to forge new signatures. With HMAC, any party holding the **raw HMAC key** can generate tags. An HSM/KMS API offering a `VerifyMac`-only permission narrows exposure within that service boundary, yet if a verifier holds a copy of the raw key, "verify only" is no longer strictly enforced.

### 5.2. Non-exportable does not mean non-abusable

If an HSM holds a non-exportable private signing key yet service A can call `Sign` on **arbitrary digests**, an attacker compromising service A can have the HSM sign fraudulent instructions without ever extracting private key bytes. Similarly, `Decrypt/Unwrap/Decapsulate` rights can be exploited as a **decryption oracle**.

Preventing abuse requires **content checks, context, object permissions, rate limits, and approvals** in front of the KMS/HSM; auditing aids detection/investigation rather than serving as the sole defense.

## 6. Where do KMS/HSM enforce key usage policy?

A typical deployment includes at least four control boundaries:

```mermaid
sequenceDiagram
    participant U as Caller / user
    participant A as Business application
    participant S as Crypto service / policy gate
    participant K as KMS/HSM
    participant L as Audit / security monitoring
    U->>A: Request operation on resource
    A->>A: Authenticate + authorize object/tenant
    A->>S: Request with verified context
    S->>S: Check key ID, purpose, operation, lifecycle, limits
    S->>K: Encrypt / Sign / Unwrap on permitted key
    K->>K: Key status, resource policy, IAM/grant, key attributes
    K-->>S: Result or error
    S-->>A: Policy-compliant output, no excess secrets
    S-->>L: Audit metadata, key ID, principal, decision
    A-->>U: Business result
```

### 6.1. Key objects and key attributes

Key creation must set proper **key type, algorithm, supported operations, and exportability**. Attributes enforced by the HSM/keystore reduce the risk of mis-typed calls succeeding. Some attributes are immutable after KeyGen; if a key was created with the wrong type/purpose, the safe fix is usually **creating a new key**, rather than relabeling it at the application layer.

### 6.2. Identity and resource policies

KMS/HSM can allow or deny requests based on principal, key ID, permission, and environment/tag/condition per provider features. Out-of-scope key usage should be blocked even if an app calls the API directly or a service is partially compromised.

**Never assume every provider shares identical action names, condition keys, or resource policy semantics.** Labels like `Sign`, `Decrypt`, and `GenerateDataKey` below are conceptual; map to actual APIs and policy languages during implementation.

### 6.3. Application policy gate

The policy gate checks attributes KMS usually cannot see: can this user view this record, is this invoice approved, does the recipient belong to the right tenant, is the transaction within limits? This path **should have no bypass** allowing external callers to invoke a broad-permission KMS principal directly.

### 6.4. Observability and auditing

KMS/HSM events record who called `Sign` or `Decrypt` and which key was used. Application logs should correlate via **request ID, non-sensitive object ID or digest, approval ID, and policy decision**. Never log private keys, plaintext DEKs, shared secrets, or bearer tokens just to "improve auditability."

### 6.5. What if the policy gate fails?

When the policy engine, registry, or authorization service is unavailable:

- For sensitive actions, **fail closed** is normally the right default: do not use keys when authorization cannot be verified.
- For legacy reads needed to restore service, **break-glass** exceptions must be defined, scoped, time-limited, and independently audited.
- Never cache "allow" forever; account for policy changes, session expiry, revocation, and cache invalidation.
- Distinguish **transient errors** from **policy denials** during investigations without leaking sensitive info to callers.

## 7. Key usage policy for DEK/KEK and envelope encryption

**Envelope encryption** separates data encryption keys (**DEKs**) from DEK-protecting keys (**KEKs**). It exemplifies purpose- and lifecycle-driven policy.

Conceptual flow:

```mermaid
flowchart TD
    USER["Workload authorized to Encrypt"] --> GATE["Check tenant, object, purpose"]
    GATE --> DEK["Generate/receive fresh DEK per policy"]
    DEK --> ENC["AES-GCM Encrypt with valid nonce and AAD"]
    INPUT["Authorized plaintext"] --> ENC
    DEK --> WRAP["Wrap DEK with approved KEK"]
    KMS["KMS/HSM: KEK and IAM"] --> WRAP
    WRAP --> W["Wrapped DEK + KEK key ID"]
    ENC --> C["Ciphertext + nonce + tag"]
    C --> RECORD["Encrypted record with key metadata"]
    W --> RECORD
```

### 7.1. Policy for DEKs

Example rules:

- DEKs must be **symmetric keys of the approved algorithm**, generated by a trusted CSPRNG/KMS.
- Use a DEK strictly within its designated **purpose and tenant**; never take production DEKs into test environments.
- Every AES-GCM encryption requires a **fresh non-repeating nonce under the same DEK** per scheme, bounded by invocation/volume budgets.
- AAD binds fields like tenant, object type, schema version, or purpose when security-relevant.
- After producing ciphertext, keep raw DEKs in memory only as long as needed; never write them to logs or queues.
- If a DEK is suspected compromised or suffers nonce reuse, halt new Encrypts with that DEK and evaluate affected data.

For **per-object DEKs**, policy can focus on generation, data classification, and retention. For **reused DEKs**, add version tracking, invocation counters, and tighter rotation triggers.

### 7.2. Policy for KEKs

Because KEKs usually span broader scope than single DEKs, **Unwrap/Decrypt** permissions impact many records:

| Principal | Permitted | Avoid by default |
|---|---|---|
| **Encryption writer** | Generate data keys or wrap DEKs with service/tenant KEK | Unwrapping all historical DEKs unnecessarily |
| **Authorized reader** | Unwrap DEK tied to an authorized object | Reading wrapped DEKs across all tenants |
| **Key administrator** | Create, configure policies, rotate under approval | Implicitly decrypting business plaintext |
| **Migration worker** | Rewrap/re-encrypt within approved object list/scope | Exporting KEKs or skipping migration audits |
| **Auditor** | Read key metadata, policy versions, usage logs | Reading raw DEKs/KEKs or calling Decrypt |

A KMS-supported **encryption context** can bind ciphertexts/key operations to verified metadata and/or policy conditions, yet **cannot guarantee caller object rights** if callers can assert arbitrary context. Verify principal <-> tenant/resource mappings **outside or prior to** KMS API calls.

### 7.3. Rewrap vs. re-encrypt

When rotating a KEK from v1 to v2:

- **Rewrap DEK**: changes the wrapper protecting the DEK while keeping the raw DEK and payload ciphertext intact.
- **Re-encrypt data**: creates a new DEK and re-encrypts plaintext, producing new ciphertext, nonce, tag, and metadata.

Policy must state **which operation is permitted** and who executes it. Giving a migration worker rewrap rights should not require exposing plaintext data; designs should minimize privileges.

**Never assume rotating a KEK fixes a compromised DEK or AES-GCM nonce reuse.** When the flaw lies in the DEK or payload ciphertext, rotate the DEK and re-encrypt affected records.

### 7.4. Legacy decrypt vs. new encrypt

After an old key ends its cryptoperiod for creating new data, existing records may still require **Decrypt** or **Unwrap**:

```text
KEK v4:
  allow WRAP_NEW_DEK:  false
  allow UNWRAP_LEGACY: true (only for authorized objects)

KEK v5:
  allow WRAP_NEW_DEK:  true
  allow UNWRAP:        per production policy

DEK v12:
  allow ENCRYPT_NEW:   false
  allow DECRYPT_OLD:   true, within retention/migration
```

This is a **logical policy**; some providers block **both directions** when a key enters `Disabled`. Achieving "decrypt-only" may require **role separation in app/IAM** while the key object remains technically enabled, or using official provider features where supported.

## 8. Key usage policy for digital signatures and JWTs

A valid digital signature proves a mathematical link among content, signature, and the private key matching the verification public key. It **does not prove a transaction was approved**, that the signer holds business authority, or that the public key belongs to a trusted issuer.

### 8.1. What content may be signed?

Suppose a signing service can use `invoice-sign-v3`. Policy must constrain:

1. **Purpose:** `invoice-approval` only, never `jwt-access-token` or `software-release`.
2. **Principal:** specific workload and environment; build/test systems cannot touch prod keys.
3. **Message:** canonical bytes containing tenant, invoice ID, amount, currency, recipient, schema version, and required validity bounds.
4. **Approval:** approval must bind to the **exact digest/content** to be signed; never sign content modified after approval.
5. **Algorithm:** key and scheme from allowlist; never accept arbitrary client-chosen algorithms.
6. **Audit:** request/approval ID, key ID, reference hash (where appropriate), policy version, and outcome.

A **signing oracle** arises if a workload with `Sign` on an official key accepts arbitrary attacker-supplied digests without business binding. An HSM can guard the private key flawlessly while still issuing **valid signatures for fraudulent payloads**.

### 8.2. JWT: verifying signatures does not replace authorization

For signed tokens:

- Verifiers accept only configured **issuers (`iss`)** and public keys from a trusted JWKS/registry.
- Bind `kid` to the right issuer/tenant; `kid` is not proof of identity.
- Enforce an **algorithm allowlist** matching key type; never trust a token's `alg` header blindly to select arbitrary modes.
- Validate `aud`, `exp`, `nbf`, token type, and scope/resource authorization.
- Define which old keys may **Verify** during rotation; upon compromise, distrust immediately if required.

A key usage policy for **Sign JWT** cannot replace a full **token validation policy**. They are closely coupled layers with different roles.

### 8.3. Public-key trust is part of usage

`Verify` normally needs no private key, yet a verifier can still fail if the public key comes from an attacker. With X.509/PKI, evaluate trust chains, subject names/SANs, KU/EKU, validity, revocation, and purpose per standards. With key pinning or JWKS, protect **write access to the trust registry** and verify key provenance.

**Never activate a new signing key at the signer before required verifiers trust the new public key**, unless the protocol uses a designed rollover/overlap window.

## 9. Key usage policy for HMAC, webhooks, and peppers

### 9.1. HMAC: both sides hold the secret, so no public Verify exists

HMAC typically authenticates messages and integrity via a **shared secret**. Two services sharing an HMAC key can both generate MACs if they hold the raw key, so:

- **Never share one HMAC key across all partners/tenants** when blast-radius isolation is needed.
- Grant `GenerateMac` only to authorized producers; verifiers use `VerifyMac` or protected raw keys per design.
- Bind messages to **purpose, issuer, recipient, timestamp/message ID** per protocol.
- Enforce **replay windows/idempotency**; a valid HMAC does not prove a message hasn't been seen before.
- During rotation, producer and verifier coordinate **key versions**; never accept old keys indefinitely.

Example:

```text
partner-webhook-key-A-v2:
  keyPurpose: webhook-auth
  producer: orders-webhook-prod
  recipient: partner-A
  allowedOperations: [GENERATE_MAC, VERIFY_MAC]
  disallowFor: [password-pepper, object-encryption]
  messageBinding: [method, path, body, timestamp, messageId]
```

**If the producer holds the raw key**, KMS IAM cannot govern individual HMAC computations in the producer's memory. Narrowing rights requires limiting key distribution or running crypto operations inside suitable hardware/service APIs.

### 9.2. Pepper: a secret distinct from password salt

**Password salts** are normally public and unique per credential, not secret keys requiring KMS `Decrypt`. A **pepper** (optional) is an auxiliary secret shared within a designed scope to protect password verification if only the verifier table leaks.

Pepper policy may mandate:

- Only the **authentication service** may read/use the pepper version under approved algorithms.
- Raw pepper never lives in the same database as password verifiers or in source/logs.
- Define **pepper versioning**, backups, migration, and compromise/loss handling.
- When holding a pepper as an HMAC key in KMS/HSM, never assume a VerifyMac API replaces full password hashing algorithms; design and test the full workflow.

**Never treat a pepper as a salt**, use a pepper as an AES KEK for customer data, or assume enabling a new pepper automatically upgrades existing verifiers.

## 10. Key usage policy for KEM and key agreement

A **Key Encapsulation Mechanism (KEM)** typically exposes `KeyGen`, `Encaps(publicKey)`, and `Decaps(privateKey, ciphertext)`. Policy must distinguish:

| Party | Required permission | Must verify |
|---|---|---|
| **Sender** | Use **authenticated public key** for Encaps | Correct recipient, algorithm/parameter set, key version, context |
| **Recipient** | Decapsulate using protected private key | Principal, object authorization, matching KEM ciphertext/key ID |
| **Key administrator** | KeyGen, policy/rotation under approval | Does not automatically gain customer data access |
| **Verifier/trust service** | Validate public key origin and metadata | Never accept replacement keys from untrusted input |

**Base KEM does not authenticate the sender.** Anyone holding the recipient's public key can encapsulate. When sender authentication is needed, use a protocol with signatures/PSKs/authenticated HPKE or an equivalent designed mechanism.

### 10.1. Static recipient keys and forward secrecy

A long-lived private KEM key for **data at rest** may remain active for years to decapsulate old ciphertexts. If compromised later while an attacker harvested past encapsulations, historical data can be decrypted. Policy must reflect **cryptoperiod and retention**, never assuming KEM provides forward secrecy merely because Encaps uses fresh randomness.

For **ephemeral key agreement**, policy can require per-handshake ephemeral keys, prohibit out-of-scope reuse, and wipe secrets immediately afterward; this serves a different security model than static data-recovery KEM keys.

### 10.2. Supporting ML-KEM and hybrid algorithms

**ML-KEM** is a post-quantum KEM standardized in FIPS 203, with parameter sets ML-KEM-512/768/1024. Not all KMS/HSM platforms support every KEM or version automatically. Policy must specify **algorithm ID, parameter set, wire format, KDF combiner, and authentication protocol**, especially when pairing ECDHE/classical with post-quantum components.

Never permit a **downgrade** from hybrid to classical-only simply because a client proposes it without transcript authentication and fallback policy. "PQC supported" in config does not prove handshakes **actually** negotiated the intended suite.

## 11. Time-based policy: Active, cryptoperiod, and historical use

A key may remain valid for **new outputs** only up to a deadline, while a key retired from new outputs remains needed for **historical Decrypt/Verify**.

| Logical state | New Encrypt/Sign/MAC | Old Decrypt/Verify | Notes |
|---|---|---|---|
| **Pre-active** | No | Usually no dependent data yet | Can test in approved environments |
| **Active** | Per granted operation/purpose | Per object authorization | Enforce nonce, quota, algorithm controls |
| **Retired for new use** | No | Allowed within retention | Never keep old keys active indefinitely |
| **Suspended/disabled** | Policy-dependent or blocked | May also be blocked in KMS | Provider states carry distinct semantics |
| **Compromised** | Must not allow new use | Historical access only under incident plan | Assess plaintext leaks/forged signatures |
| **Destroyed** | No | Cannot use erased material without alternate path | Premature destruction causes data loss |

### 11.1. Originator-use vs. recipient-use

- **Originator-use period**: window allowing creation of new ciphertexts, signatures, MACs, or wrapped keys.
- **Recipient-use period**: window during which existing items may still need decryption, verification, or unwrapping.

When ending originator-use, do not blindly **disable the KMS key** if doing so blocks Decrypt/Unwrap for records still in retention. Choose enforcement methods compatible with the provider and use case.

### 11.2. Why key creation time is not enough

A DEK created yesterday might already have exceeded its **encryption budget** or repeated an AES-GCM nonce. A private key created last year might still be needed to **Verify historical signatures** even though new Sign calls are banned. Time policy must account for **purpose, algorithm, and dependent data**, not merely `now - keyCreatedAt`.

### 11.3. How key rotation changes policy

In normal rotation:

1. Create new key/version under approved algorithm and policy.
2. Grant permissions/test, publish public key/trust if needed.
3. Make the new key the target for **new operations**.
4. Stop selecting the old key for new operations; retain scoped legacy permissions per retention.
5. Rewrap/re-encrypt/migrate data and retire/destroy once eligible.

**Swapping an alias does not re-key already issued ciphertexts or signatures.** Records/tokens need explicit key IDs/versions or accurate legacy-key resolution. On compromise, trigger emergency handling rather than running a standard grace period blindly.

## 12. Usage limits: rate, counts, and cryptographic budgets

Key usage policy also requires **quantitative limits**, not just an `allow=true` flag:

| Limit type | Purpose |
|---|---|
| **Rate / burst** | Mitigate signing/decryption oracles, brute force, and DoS |
| **Per-principal quota** | Cap blast radius of a compromised workload |
| **Per-tenant quota** | Prevent one tenant from exhausting KMS capacity for others |
| **Cryptoperiod limit** | Halt new protection at approved cutoff |
| **Total encryption invocations/bytes per DEK** | Enforce algorithmic bounds, e.g., AEAD nonce/record budgets |
| **Approval/human control** | Gate high-value actions like signing legal documents |
| **Max data size / message purpose** | Prevent turning services into arbitrary-payload oracles |

### 12.1. AES-GCM limits go beyond key age

With **AES-GCM**, `(key, nonce)` pairs must never repeat across encryptions requiring unique nonces. With 96-bit random nonces, collision probability grows with total encryptions under the **same DEK**; enforce a standard-compliant key budget and nonce construction.

Encryption counts are the **sum across all nodes/writers** sharing that key. Rotating the **KEK** while keeping the **DEK** does not reset the DEK's nonce budget. Policy should track the actual key ID/version used rather than aliases alone.

### 12.2. Limits in distributed systems

If each pod counts `SignRequests < 1000` in local memory across 500 pods, the service-wide limit is not 1,000. Enforce **scope-appropriate quotas/budgets**, durable state, or controlled delegation, handling concurrency and retries.

For hard security limits, do not rely solely on post-hoc metrics. Metrics help spot trends yet cannot stop an unauthorized request that has already signed a payload or decrypted plaintext.

## 13. Policy-as-code: expressing clear, versioned rules

For organizations managing many keys/services, usage rules should follow a **versioned schema** with peer review and automated tests. Policies must be explicit enough to implement without assuming a YAML file automatically configures every cloud KMS's IAM.

Example **application-level illustrative format**, not any provider's syntax:

```yaml
schemaVersion: 1
policyId: orders-data-key-policy
policyVersion: "2026-11-28.1"
defaultDecision: DENY

key:
  keyId: "orders/dek/v13"
  type: SYMMETRIC
  algorithm: AES-256-GCM
  ownerService: orders-service
  environment: production
  keyState: ACTIVE
  nonExportable: true   # Only accurate if architecture/provider enforces it.

scope:
  tenantBinding: "trusted-workload-and-object-metadata"
  allowedObjectTypes: [order]
  purpose: orders-data-encryption
  allowedRegions: [region-a, region-b]

useWindow:
  encryptNotBefore: "2026-11-28T00:00:00Z"
  stopNewEncryptAt: "2027-02-01T00:00:00Z"
  legacyDecryptUntil: "2028-02-01T00:00:00Z"

grants:
  - principal: "orders-writer-prod"
    operations: [ENCRYPT]
    requiresObjectAuthorization: true
  - principal: "orders-reader-prod"
    operations: [DECRYPT]
    requiresObjectAuthorization: true

cryptographicRequirements:
  nonceScheme: "AES-GCM-96-bit-unique-per-DEK"
  authenticationTagBits: 128
  aadFields: [tenantId, objectId, schemaVersion, purpose]
  keySelection: "explicit-version-in-record"

limits:
  perPrincipalRatePolicy: "kms-use-ratelimit-v3"
  perKeyEncryptionBudgetPolicy: "aes-gcm-dek-budget-v2"

controls:
  auditRequired: true
  separationOfDuties: true
  requireReadbackTestBeforeActivation: true
  denyDirectKeyExport: true
  onMissingPolicy: DENY
  onCompromise: "STOP_NEW_USE_AND_INCIDENT_RESPONSE"
```

This is an **intent model**. Setting `nonExportable: true` in YAML does not create physical enforcement if the key was generated exportable or the runtime holds raw keys. **Verification and enforcement** are needed across provider, HSM, IAM, applications, and monitoring.

### 13.1. Rules apply to new actions only while the key is active

For instance, the YAML key allows new Encrypts from late November 2026 until early February 2027. After `stopNewEncryptAt`, the system **must not perform new encryptions with this DEK**, though it may allow **Decrypt** on records within retention per policy. KMS permissions must match; if a provider only toggles the entire key enabled/disabled, use role separation and an application policy gate.

### 13.2. Data context must originate from trusted sources

`tenantId`, `objectId`, and `purpose` in AAD protect metadata integrity under AEAD, yet **do not create authorization**. Callers must never swap `tenantId` in a request to escalate access. The policy gate must reconcile tenant from **server-side identity and object storage**.

### 13.3. Policies need reconciliation against actual config

A governance pipeline should compare:

1. **Declared policy:** YAML/schema defining intent.
2. **Effective KMS/HSM/IAM configuration:** what the provider actually permits.
3. **Application runtime policy:** routing, caches, feature flags, context/authorization.
4. **Observed use:** logs of executed operations and actual key IDs.

If declared policy forbids Decrypt while a principal succeeds calling Decrypt directly, treat it as **policy drift/bypass**, not normal operation.

## 14. Java 17: illustrating key usage policy evaluation before a cryptographic call

The snippet below models a **pure-logic policy gate**, holding no raw keys and **calling no real KMS**. It verifies:

- Requested key ID and environment match policy.
- Principal holds a grant for the **exact operation**.
- Tenant from trusted identity matches the object's tenant.
- Business authorization approved the action on the object.
- Key is active or retired and within the corresponding usage window.

**Warning:** This is an educational example, not an authorization server, cannot stop bypass if callers can invoke KMS directly, and omits database transactions, real multi-tenant authz, cache invalidation, KMS/IAM, or quotas.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Map;
import java.util.Set;

public final class KeyUsagePolicyDemo {
    enum Operation { ENCRYPT, DECRYPT, SIGN, VERIFY }
    enum KeyState { ACTIVE, RETIRED, COMPROMISED }

    record KeyRule(
            String keyId,
            String environment,
            String tenantId,
            KeyState state,
            Instant activeFrom,
            Instant stopNewUseAt,
            Instant legacyReadUntil,
            Map<String, Set<Operation>> grants) {}

    // TrustedRequest must be built only from verified identity
    // and permissions, NEVER copied verbatim from client JSON.
    record TrustedRequest(
            String principal,
            String keyId,
            Operation operation,
            String environment,
            String authenticatedTenant,
            String objectTenant,
            boolean objectAccessApproved) {}

    record Decision(boolean allowed, String reason) {
        static Decision permit() {
            return new Decision(true, "PERMIT");
        }
        static Decision deny(String reason) {
            return new Decision(false, reason);
        }
    }

    static boolean isLegacyRead(Operation op) {
        return op == Operation.DECRYPT || op == Operation.VERIFY;
    }

    static Decision evaluate(
            KeyRule policy, TrustedRequest req, Instant now) {
        // Null requests/policies must be rejected at the API boundary.
        if (policy == null || req == null || now == null) {
            return Decision.deny("INVALID_CONTEXT");
        }
        if (!policy.keyId().equals(req.keyId())
                || !policy.environment().equals(req.environment())) {
            return Decision.deny("KEY_OR_ENV_MISMATCH");
        }
        if (!policy.tenantId().equals(req.authenticatedTenant())
                || !policy.tenantId().equals(req.objectTenant())
                || !req.objectAccessApproved()) {
            return Decision.deny("OBJECT_NOT_AUTHORIZED");
        }
        Set<Operation> allowedOps =
                policy.grants().getOrDefault(req.principal(), Set.of());
        if (!allowedOps.contains(req.operation())) {
            return Decision.deny("OPERATION_NOT_ALLOWED");
        }
        if (policy.state() == KeyState.COMPROMISED) {
            return Decision.deny("KEY_COMPROMISED");
        }
        if (now.isBefore(policy.activeFrom())) {
            return Decision.deny("NOT_ACTIVE_YET");
        }

        if (isLegacyRead(req.operation())) {
            if (policy.state() != KeyState.ACTIVE
                    && policy.state() != KeyState.RETIRED) {
                return Decision.deny("INVALID_KEY_STATE");
            }
            if (!now.isBefore(policy.legacyReadUntil())) {
                return Decision.deny("LEGACY_READ_EXPIRED");
            }
        } else {
            if (policy.state() != KeyState.ACTIVE
                    || !now.isBefore(policy.stopNewUseAt())) {
                return Decision.deny("NEW_USE_EXPIRED_OR_RETIRED");
            }
        }
        return Decision.permit();
    }

    public static void main(String[] args) {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T09:00:00Z"),
                ZoneOffset.UTC
        );
        KeyRule rule = new KeyRule(
                "orders-dek-v13",
                "production",
                "T-42",
                KeyState.ACTIVE,
                Instant.parse("2026-11-28T00:00:00Z"),
                Instant.parse("2027-02-01T00:00:00Z"),
                Instant.parse("2028-02-01T00:00:00Z"),
                Map.of(
                        "orders-writer", Set.of(Operation.ENCRYPT),
                        "orders-reader", Set.of(Operation.DECRYPT)
                )
        );

        TrustedRequest permitted = new TrustedRequest(
                "orders-writer", rule.keyId(),
                Operation.ENCRYPT, "production",
                "T-42", "T-42", true
        );
        TrustedRequest crossTenant = new TrustedRequest(
                "orders-reader", rule.keyId(),
                Operation.DECRYPT, "production",
                "T-42", "T-99", true
        );
        TrustedRequest wrongOperation = new TrustedRequest(
                "orders-writer", rule.keyId(),
                Operation.DECRYPT, "production",
                "T-42", "T-42", true
        );

        System.out.println(
                evaluate(rule, permitted, clock.instant()));
        System.out.println(
                evaluate(rule, crossTenant, clock.instant()));
        System.out.println(
                evaluate(rule, wrongOperation, clock.instant()));
    }
}
```

### 14.1. Expected results

| Request | Decision | Why? |
|---|---|---|
| Writer Encrypts with right key, tenant, approved object | `PERMIT` | Meets all illustrative conditions |
| Reader Decrypts object belonging to another tenant | `OBJECT_NOT_AUTHORIZED` | Identity tenant and object tenant mismatch |
| Writer calls Decrypt despite holding only Encrypt | `OPERATION_NOT_ALLOWED` | Action outside grant |

In Java, `Set.of` and `Map.of` produce immutable collections/maps; production policy versions should likewise be managed **immutably per snapshot/epoch**, preventing requests from mixing half of an old policy with half of a new one mid-cutover.

### 14.2. What is missing for production use

1. **No principal authentication from strings**: service must validate workload identity/tokens/mTLS and pass only trusted data to the policy engine.
2. **No KMS-side enforcement**: still requires proper IAM/grants/resource policies/HSM attributes; deny key use to clients bypassing the policy gate.
3. **No cryptographic operation**: real AES-GCM requires proper nonce/AAD/tag, key ID/version, and key budgets.
4. **No persistent policies, policy versions, or audit transactions**: requires a source of truth, conditional updates, and tamper-resistant logging.
5. **No quotas or break-glass**: pick enforcement layers fitting multi-node/multi-region scopes.
6. **Incomplete key-type rules**: `SIGN/VERIFY` in the enum are illustrative only; never permit an AES key to sign without type/algorithm checks.
7. **Incomplete input/runtime error handling**: production needs safe parsing/validation, denying invalid data without leaking sensitive details in rejection messages.

**Key learning point:** checking `allowedOps.contains(operation)` is necessary; using a key safely requires checking **context, state, time, data permissions, and KMS/HSM enforcement**.

## 15. Effective permissions: verifying policy actually works

A policy reviewed in Git does not prove runtime cannot abuse the key. Testing must span from **concrete requests** to **KMS/HSM operations executed or denied**, including direct call paths.

### 15.1. Minimum test matrix

| Scenario | Expected outcome |
|---|---|
| Right workload calls granted action on right key | Succeeds if object authorization permits |
| Right workload calls ungranted action | **DENY** before KMS or rejected by KMS |
| Workload from another environment tries prod key | **DENY** |
| Tenant A selects tenant B's key or object | **DENY** |
| Key state `RETIRED`, new Encrypt/Sign request | **DENY** |
| Key retired, authorized Decrypt of old record within retention | May **ALLOW** per policy |
| Key compromised, new Sign request | **DENY** and route to incident flow |
| Client self-asserts approval/tenant without server proof | **DENY** |
| App policy gate denies yet direct KMS grant still allows | **FAIL TEST**: bypass path detected |
| Bad AEAD nonce/tag/AAD or unapproved algorithm | Denied per scheme/crypto policy |
| Policy service/KMS unavailable | Fail closed or follow approved exception path |
| Request rate/quota exceeded | **DENY/THROTTLE** within stateful trusted scope |

### 15.2. Both positive and negative tests matter

One successful Encrypt/Decrypt test only proves **one permitted path works**. Negative tests prove **prohibited paths actually fail**. For high-value keys, test using real principals/roles mirroring production without touching sensitive data.

When provider IAM supports multiple authorization mechanisms, evaluate **combined effective permissions** instead of reading a single policy document. Leftover grants from migrations/rotations can leave unintended access open.

### 15.3. Policy drift and dynamic config

Policy drift happens when **declared usage rules** diverge from actual state:

- Alias points to new key while app still caches old key.
- Workload moved to new role while old role keeps `Decrypt`.
- Key marked retired in registry while KMS grants remain directly callable.
- Another region replica has stale key trust or policies.
- HSM key object allows `Sign` while application labels its purpose Decrypt-only.

The fix is **periodic reconciliation** of declared policy against provider state, usage logs, and key inventory; archive results and alert on discrepancies instead of waiting for an incident.

## 16. Changing key usage policy across the key lifecycle

A key usage policy is never static forever. It evolves when **creating a new key**, **onboarding a workload**, **changing algorithms**, **changing tenant owners**, **rotating keys**, **retiring new writes**, or **handling incidents**.

### 16.1. State transitions and per-phase permissions

```mermaid
stateDiagram-v2
    [*] --> PreActive: KeyGen/Import + policy registration
    PreActive --> Active: Readiness/approval + grants
    Active --> Suspended: Temporarily block usage per policy
    Suspended --> Active: Review and approval
    Active --> Retired: Stop creating new outputs
    Suspended --> Retired: Decision to retire
    Retired --> Destroyed: Legacy dependencies resolved
    PreActive --> Destroyed: Discard unused key
    Active --> Compromised: Suspected or confirmed key compromise
    Retired --> Compromised: Historical key compromise discovered
    Compromised --> Destroyed: Remediated and eligible for destruction
    Destroyed --> [*]
```

This is a **logical state diagram**, not a specific cloud KMS state machine. Providers may use Enabled/Disabled/PendingDeletion or other states, and **Disabled** may block both Decrypt and Encrypt.

When transitioning states, do not just flip a `status` field. Check **effective IAM grants, application routing, caches, cryptoperiods, public key distribution, and dependent data**.

### 16.2. Multi-step policy change process

1. **Proposal:** specify principal, key ID/version, operation, purpose, tenant, window, rationale, and ticket/approval.
2. **Blast-radius analysis:** check which ciphertexts/signatures/tokens depend on the key, and whether it is shared across tenants/regions.
3. **Preflight:** verify algorithm/key attributes, IAM, apps, trust distribution, key usage tests, and rollback plan.
4. **Review:** separation of duties or dual control for high-value operations; verify approver authority.
5. **Rollout:** update policies in KMS/HSM and application registry in proper order; use **epoch/CAS** if needed to avoid overlapping writes.
6. **Live testing:** positive/negative tests with matching roles, canary checks, and inspecting actual key IDs in outputs.
7. **Observe:** watch permission denials, Decrypt/Verify/Sign errors, old-workload traffic, and audits.
8. **Retire/post-cleanup:** revoke redundant grants, migrate/retain legacy data, update key inventory.

### 16.3. Should policies be rolled back?

**Control-plane rollback** may be necessary if a rollout spikes errors, yet evaluate security carefully:

- If the old key is **not compromised**, remains within cryptoperiod, and has not exceeded its key budget, temporarily rolling back new-use routing may be an approved mitigation.
- If the old private signing key **is compromised**, **never** re-enable Sign merely to accommodate verifiers that have not updated.
- If data was already encrypted under the new key, rolling back an alias **does not change that data**; records must still track the actual key ID/nonce/tag used.
- If the new policy closed a dangerous vulnerability, unconditional rollback reopens it.

**Safe rollback is a threat-model decision**, not an automatic assumption that "reverting to the prior config is always safer."

## 17. Key usage policy in multi-node and multi-region clusters

Clusters running hundreds of service instances face three common challenges:

1. **Asynchronous policy propagation:** caches, IAM propagation, and alias changes incur delay.
2. **Decentralized limits:** per-node quota checks do not equal total usage across the key.
3. **Multiple KMS call paths:** background workers, migration jobs, or debug paths might bypass the main policy gate.

### 17.1. Policy versions and epochs

Attach a version to each approved policy:

```text
policyId: orders-data-key-policy
policyVersion: "2026-11-28.1"
epoch: 43
activeKeyId: "orders/dek/v13"

Encryption request:
  effectivePolicyEpoch = 43
  selectedKeyId = "orders/dek/v13"
  output metadata contains keyId, algorithm, nonce, tag...
```

If a node runs an older epoch, **temporarily block new-use** or operate inside an approved overlap window. Never rely solely on local pod timestamps to claim every node switched keys.

### 17.2. Retries and idempotency

When an Encrypt request retries:

- Re-saving the **same ciphertext + nonce + tag** is not a new encryption.
- Calling **Encrypt again under the same DEK** must use a fresh valid nonce per scheme.
- If the key version rotated mid-retry, each ciphertext must record the **actual key ID used**, not just the current key alias.

Policy may require an **operation ID** and per-business-event limits, yet never let clients assert "already approved earlier" without checking server state.

### 17.3. Data residency policies

If data must be stored/processed in specific regions, policy must bind **principal/tenant/resource to permitted regions**. Keeping a KMS key in the right region does not stop decrypted plaintext from crossing boundaries afterward; govern the **data path, network, logging, backups, and service authorization**.

## 18. Auditing and monitoring usage policy

A useful audit event answers:

**"Who requested which operation on which key, under which policy version, on which object, and with what outcome?"**

Illustrative example:

```json
{
  "eventType": "KEY_USAGE_DECISION",
  "eventVersion": 1,
  "timestamp": "2026-11-28T09:12:00Z",
  "requestId": "req-4918",
  "principal": "orders-reader-prod",
  "keyId": "orders-dek-v13",
  "keyVersion": "v13",
  "operation": "DECRYPT",
  "purpose": "orders-data-encryption",
  "tenantId": "T-42",
  "objectReference": "order:87310",
  "policyId": "orders-data-key-policy",
  "policyVersion": "2026-11-28.1",
  "decision": "DENY",
  "reason": "OBJECT_NOT_AUTHORIZED",
  "kmsInvocationPerformed": false
}
```

Never log **AES key bytes, private keys, HMAC keys, KEM shared secrets, full access tokens, or customer plaintext** in audits. Even key IDs, object IDs, and tenant IDs can be sensitive metadata: restrict read access, retention, and processing scope.

### 18.1. Minimum signals to monitor

| Signal | Why it matters |
|---|---|
| Spike in `Sign/GenerateMac` | Potential compromised service, signing/MAC oracle |
| Unusual spike in `Decrypt/Unwrap/Decapsulate` | Potential bulk unauthorized data exfiltration |
| Direct KMS calls lacking app authorization trace | Suggests policy gate bypass or uninstrumented flow |
| Unknown workload granted policy/access changes | Expands key attack surface |
| Usage from wrong environment/tenant/region | Authorization and data isolation risk |
| New-use on retired key | Stale cache, direct call, or policy drift |
| Operations nearing nonce/key budget | Need to rotate/split key before limit |
| Rising tag/AAD/KEM decapsulation errors on data path | Potential metadata mismatch, ciphertext tampering, or algorithm misconfig |
| Off-hours access or exceeded approval limits | Needs investigation of request legitimacy |
| Key inventory missing owner/purpose/status | Hinders enforcement and incident response |

### 18.2. Audit completeness and enforcement

If the policy engine logs `DENY` yet the caller uses another **IAM credential** to hit KMS directly, seeing a deny log does not prove safety. Inspect **actual KMS usage events** and reconcile with application authorization, especially for actions returning plaintext or authoritative signatures.

Some KMS calls succeed when apps fail to log enough business metadata; use **correlation IDs, key IDs, timestamps, principals, and request IDs** to join sources. Never log secrets merely to achieve perfect log correlation.

### 18.3. Alerts and change evidence

Sensitive permissions like `ScheduleKeyDeletion`, `Export`, editing key policies, or widening Decrypt should be audited separately from routine usage events. Record change ticket, approval, actor, before/after state, and reconciliation results. **Destroying a key** differs from revoking permissions; premature destruction can ruin data recoverability.

## 19. Key usage policy incidents: leaked key, abused permission, or policy drift?

Usage policy incidents can occur even when algorithms and key material remain unbroken:

| Scenario | Potential impact | Initial response |
|---|---|---|
| Raw AES/KEK/private key leaked | Attacker can use key outside KMS | Halt new use, issue replacement key, assess affected data and copies |
| Workload with `Sign` compromised | Forged signatures valid under official key | Revoke sessions/grants, isolate signer, investigate signed commands |
| Overly broad `Decrypt` rights | Unauthorized data reads without exporting keys | Tighten IAM/object authorization, investigate data access |
| Public-key trust registry tampered | Verifiers/recipients trust attacker key | Restore trust, investigate falsely accepted/misrouted outputs |
| Retired key still used for new Encrypt | Exceeds cryptoperiod/policy | Block new-use, audit key ID/routing and record scope |
| DEK reused AES-GCM nonce | Can break confidentiality and integrity | Stop encrypting under DEK, replace DEK, assess/re-encrypt data |
| Pepper leaked alongside DB verifiers | Raises offline password guessing risk | Assess credentials, reset/rotate/migrate per risk |
| Disabled KMS key breaks legacy Decrypt | Outage or data loss if key destroyed | Restore legacy read access if key remains safe; check retention |

### 19.1. Step-by-step response workflow

```mermaid
flowchart TD
    DETECT["Detect abuse / bad policy / key compromise"] --> CLASS["Identify principal, key ID, action, tenant, time"]
    CLASS --> CONTAIN["Halt unauthorized new-use, revoke IAM/grants/sessions"]
    CONTAIN --> EVIDENCE["Preserve policy version, KMS audits, approvals, and dependent data"]
    EVIDENCE --> CHOOSE{"Key material leaked or trust lost?"}
    CHOOSE -->|"Yes"| REPLACE["Create new key/trust, migrate/revoke per threat model"]
    CHOOSE -->|"No; permission abuse only"| REVIEW["Audit executed operations and remaining permissions"]
    REPLACE --> RESTORE["Verify data, Sign/Verify, Decrypt, tokens, and backups"]
    REVIEW --> RESTORE
    RESTORE --> FIX["Fix policy/enforcement, run negative tests, audit"]
    FIX --> RETIRE["Retire/destroy old key when eligible"]
```

**Step 1 — Scope.** Identify key ID/version, operation, principal, tenant, onset time, and API path. Halt harmful paths and revoke compromised credentials/grants.

**Step 2 — Distinguish material loss from permission abuse.** If **private key bytes leaked**, revoking IAM does not erase the attacker's copy. If only a workload with `Sign` was compromised on a non-exportable key, still audit already issued signatures and residual usage risk.

**Step 3 — Assess dependent data.** Which ciphertexts, wrapped DEKs, tokens, signatures, MACs, certificates, key registries, and backups depend on the key? Replacing the KEK alone does not cure an exposed DEK or ciphertexts created with repeated nonces.

**Step 4 — Remediate.** Activate new keys via proper policies/trust, fix object authorization and entitlements, verify migrations and revocations. If data was already read or forged signatures were issued, take corresponding business action; **no cryptographic operation can un-copy plaintext already exfiltrated**.

**Step 5 — Verify.** Test not only that "valid paths work" but that **prohibited paths actually fail**, check policy drift, and review live audits. Destroy keys only when dependencies end and retention permits.

### 19.2. When usage policy was wrong yet no anomaly appears in logs

Finding no strange Sign/Decrypt logs **does not prove the key is safe** if auditing was incomplete or off-KMS key usage paths existed. Tightening permissions closes the hole, yet determining incident scope requires examining:

- Key copies, export rights, backups, and host logs.
- Which principals had access while the bad policy was live.
- Completeness of auditing/tracing.
- Which ciphertexts/signatures could have been created or decrypted during that window.

When evidence is incomplete, state **uncertainty explicitly** instead of concluding "no incident occurred because no alert fired."

## 20. Case study: Key usage policy for a multi-tenant platform

Suppose a SaaS platform processes invoices for multiple enterprises. It runs `billing-writer`, `billing-reader`, `invoice-signer`, `key-rotation-controller`, and a KMS/HSM.

### 20.1. Objectives

- Tenant A cannot use tenant B's key to Decrypt.
- Writer only encrypts invoices; it cannot read full customer records.
- Invoice signer signs only invoices approved by workflow.
- Rotation preserves decryption/verification of historical records.
- If one workload is compromised, attackers gain no direct path to all keys or tenants.

### 20.2. Separating keys by purpose

```text
Tenant A:
  billing-a-dek-v7   -> AES-GCM for invoice data
  billing-a-kek-v3   -> KMS wrap/unwrap DEK

Tenant B:
  billing-b-dek-v4
  billing-b-kek-v2

Platform issuer:
  invoice-sign-v5    -> only signs approved manifests/invoices
  jwt-sign-v3        -> only signs access tokens

Webhooks:
  webhook-mac-A-v2   -> HMAC for partner A
  webhook-mac-B-v1   -> HMAC for partner B
```

Not every SaaS needs this exact key count; this is **one blast-radius reduction design**. A shared KEK with strict encryption context and tight IAM can work if threat model, cost, and governance suit, provided compromise impact is understood.

### 20.3. Permissions by role

| Principal | Key/action | Conditions |
|---|---|---|
| `billing-writer-A` | Encrypt with DEK A or GenerateDataKey via KEK A | Tenant A resources only; proper nonce/AAD |
| `billing-reader-A` | Decrypt/Unwrap authorized record A | Object authorization prior to KMS |
| `billing-writer-B` | Encrypt with DEK B or KEK B | No grants to key A |
| `invoice-signer` | Sign with `invoice-sign-v5` | Approval bound to canonical invoice digest |
| `token-service` | Sign with `jwt-sign-v3` | Approved token type/issuer/audience and lifetime |
| `rotation-controller` | Create, update key routing, retire per ticket | No automatic right to read all plaintext |
| `auditor` | View policy metadata and KMS use events | No raw keys/Sign/Decrypt |

### 20.4. A denied Decrypt request

```text
Caller authenticated as tenant A
Requested object: invoice of tenant B
Requested keyId: billing-b-dek-v4
Operation: DECRYPT

Policy gate:
  identity tenant: A
  object owner: B
  requested key tenant: B
  result: DENY_OBJECT_NOT_AUTHORIZED

KMS:
  no Decrypt call should be made.
```

Relying solely on caller authentication while omitting **object owner/key mapping** checks allows an IDOR bug to decrypt another tenant's data. If the caller's KMS role can Decrypt all keys, an object-level deny enforced only in the frontend can be bypassed via another API path.

### 20.5. Cutover and handling historical data

Once DEK A v8 becomes active for new Encrypts, older records still carry metadata `keyId=billing-a-dek-v7`. Readers can Decrypt using v7 during retention if policy allows. Never overwrite key IDs on old ciphertexts just to report "rotation 100% done."

When signing keys rotate, the issuer must publish the new public key via a trusted registry before switching the signer, keeping historical signature verification intact. Old JWT keys can be retired once token lifetimes/revocations expire; invoice signatures follow different retention rules.

### 20.6. If the signer workload is compromised

KMS/HSM may still hold the private key non-exportable, yet an attacker can request Sign if they bypass approvals. Separate **permission to call KMS** from **permission to approve signable content**, bind approvals to digests, monitor anomalies, and support emergency Sign halts. Never share `jwt-sign` and `invoice-sign` just because both use RSA/Ed25519, containing cross-system fallout.

## 21. Anti-patterns: key usage policies creating false security

| Anti-pattern | Real risk | Remedy |
|---|---|---|
| Putting `purpose` in metadata while allowing any principal any op | No enforcement of intended purpose | Bind key type/actions in KMS/HSM and policy gate |
| Runtime role has `Encrypt`, `Decrypt`, `Sign` on all keys | One compromised identity yields broad impact | Least privilege per principal, action, key ID, and environment |
| Non-exportable private key allowed to `Sign` arbitrary digests | Attacker uses HSM as signing oracle | Validate canonical message, approval, and purpose before Sign |
| "Already AES-GCM encrypted" so no nonce policy needed | Repeating `(key, nonce)` breaks confidentiality/integrity | Enforce nonce allocation, total invocations, and key budgets |
| Same key for JWT, invoices, and software releases | Compromise spreads across trust domains | Separate keys by purpose/issuer/environment |
| Sharing HMAC key across all tenants for convenience | One leaked secret compromises multiple partners | Per-tenant/per-partner keys or analyzed isolation |
| KMS allows Decrypt so user must be allowed to read record | KMS lacks object-level authorization | Check resource/tenant before KMS; block direct bypass |
| Trusting client-asserted tenant, approval, or key ID | Caller picks context to bypass access checks | Derive/verify context from identity, workflows, server data |
| Checking only `kid` when verifying JWT | Public key could come from untrusted issuer | Trusted issuer/JWKS mapping, algorithm allowlist, claim validation |
| Trusting sender-supplied public keys blindly | Valid math with wrong identity | PKI, key pinning, or authenticated registry |
| Using KEM and assuming sender authentication | Base KEM does not authenticate sender | Authenticated handshake, signature/PSK per protocol |
| Switching alias to new key and rewriting key ID on old records | Old data wasn't re-keyed; Decrypt breaks | Keep actual key version and migrate with verification |
| Disabling old key right after new-use cutover | Breaks legacy Decrypt/Unwrap | Separate new-use retirement from recipient-use retention |
| Rotating KEK to remediate leaked DEK | DEK/ciphertexts remain exposed | Evaluate DEK replacement and data re-encryption |
| Enforcing policy only in frontend | Workers, batch jobs, or direct KMS APIs bypass it | Protect every key-calling path |
| Evaluating access against local client clock | Clock can be skewed or forged | Authoritative server clock/state |
| Judging KMS config from an unreconciled YAML file | Declared policy diverges from effective access | Reconciliation and negative integration tests |
| Keeping old grants after rotation "just in case" | Old keys remain usable past cryptoperiod | Clear overlap windows and grant retirement deadlines |
| Logging raw DEKs/HMAC keys/private keys for audit | Logs become a secret leak source | Log only metadata/correlation IDs and protect logs |
| Policy engine defaults to ALLOW on error | Broadens access when control fails | Fail closed or use approved/audited break-glass |
| Ignoring cluster-wide limits across pods | Per-pod quota multiplies by pod count | Scope-wide quotas and per-version key budgets |
| Deleting keys by age without checking dependent data | Cannot Decrypt/Verify historical items | Inventory/dependency/retention checks before destruction |

## 22. Key usage policy implementation checklist

**A. Key identity, algorithm, and purpose**

- [ ] Every key has clear **key ID/version, owner, environment, algorithm, key type, purpose**.
- [ ] **DEK, KEK, signing key, HMAC key, KEM key, session key, and pepper** clearly distinguished?
- [ ] Key attributes/capabilities in KMS/HSM reflect permitted operations?
- [ ] Distinct use cases have **separate keys or domain-separated derived keys** as appropriate?
- [ ] **Imported keys**, generation provenance, and cryptoperiods controlled when keys are not provider-generated?

**B. Identity, action, and context**

- [ ] Principal/workload identities authenticated; never trust self-asserted user/tenant/approval?
- [ ] `Encrypt/Decrypt`, `Wrap/Unwrap`, `Sign/Verify`, `MAC`, `KEM` operations granted separately as needed?
- [ ] Key permissions tied to **object/resource authorization and tenant isolation**?
- [ ] Runtime cannot edit key policies, export keys, disable, or destroy?
- [ ] **Direct KMS calls** bypassing the application policy gate controlled?
- [ ] Trust registries/JWKS/certificates, key IDs, and algorithms verified, versioned, and tamper-protected?

**C. Cryptography and usage limits**

- [ ] AES-GCM/AEAD enforces valid nonce/AAD/tag and total Encrypt budget per DEK?
- [ ] KDF/HKDF enforces key separation and protocol-accurate context binding?
- [ ] Digital signature rules bind message, purpose, approval, issuer, and canonical bytes?
- [ ] HMAC is versioned per partner/tenant with anti-replay where required?
- [ ] KEM enforces public-key authentication, Decaps authorization, and scheme-compliant key schedule?
- [ ] Quotas/limits per principal/tenant/key plus anomaly alerts in place?
- [ ] **Originator-use** and **recipient-use** periods and Active/Retired/Compromised states separated?

**D. Lifecycle, operations, and response**

- [ ] Plan covers **Prepare -> Validate -> Approve -> Activate -> Observe -> Retire -> Migrate -> Destroy**?
- [ ] Alias switches, DEK rewraps, and data re-encryption clearly distinguished?
- [ ] Historical data/signatures carry accurate key IDs/versions and valid Decrypt/Verify paths?
- [ ] Versioning/epochs and multi-writer/region/cache controls handled during rollout?
- [ ] Key administrator, rotation operator, signer/decryptor, and auditor roles separated?
- [ ] Negative tests cover wrong principal, tenant, purpose, key ID, state, and direct bypass?
- [ ] Declared policy **reconciled against effective KMS/HSM/IAM permissions**?
- [ ] Audit records actor, action, key ID, policy version, trusted context, and outcome without secrets?
- [ ] Plan covers **revoking grants/sessions, replacing keys, updating trust, migrating, and handling exposed data** during incidents?
- [ ] Break-glass workflows require approval, time limits, and independent auditing?

## 23. Self-check questions

**1. A key was created with AES-256 and stored in a non-exportable HSM. Is that secure enough?**  
Not by itself. Verify who may call Encrypt/Decrypt, that data/tenant/purpose match, plus nonce/AAD/tag and cryptoperiods. An HSM protects key material yet does not enforce every business permission.

**2. What is the difference between a KMS key policy and a key usage policy?**  
A KMS key/resource policy is **one provider authorization layer**. A key usage policy is the end-to-end requirement covering **operations, identities, context, time, limits, lifecycle, and auditing**, requiring multiple coordinated layers.

**3. Why can a service with `Sign` permission still pose a vulnerability even with a non-exportable private key?**  
An attacker compromising the service can sign unauthorized content and obtain valid signatures. That creates a **signing oracle**; least privilege and pre-Sign approval/message binding are required.

**4. Why must an application holding KMS Decrypt permission still check tenant and object?**  
KMS typically checks whether the **principal can use the key**, without knowing whether a user may read a **specific object**. Resource-layer authorization and blocking direct bypasses are mandatory.

**5. Should the same private key sign both JWTs and invoices?**  
No by default. Both purposes have distinct trust and risk profiles. Separating keys limits blast radius and allows independent lifecycles and permissions.

**6. Does a signature passing Verify with a sender-supplied public key prove the sender is the issuing company?**  
No. Unless the public key is **authenticated and bound to an identity**, an attacker can sign with their own key and attach that public key.

**7. Does an HMAC key provide public Verify like an Ed25519 signature?**  
No. HMAC uses a shared key; anyone holding raw key bytes can produce MACs. HSM/KMS APIs can separate create/verify roles, yet do not turn HMAC into publicly verifiable signatures.

**8. Does a key usage policy help prevent AES-GCM nonce reuse?**  
It can mandate nonce rules and DEK budgets, yet only works when **enforced properly on the Encrypt path**. IAM allows alone do not guarantee unique nonces.

**9. Does rotating a KEK make data encrypted under an old, leaked DEK safe again?**  
No. Rewrapping changes only the DEK's wrapper; if the DEK leaked, **generate a new DEK and re-encrypt the data**.

**10. Why does "key retired" not mean "key destroyed"?**  
Retired usually means stopping **new use**. The key may still be needed to Decrypt/Unwrap/Verify legacy data until retention or migration completes.

**11. A KMS key remains Enabled while app policy marks it PRE_ACTIVE. Is the key guaranteed unusable?**  
No. If principals hold direct KMS grants, they can bypass app state. Enforcement must align across KMS/IAM, applications, and routing.

**12. For JWTs, is verifying the signature and `kid` enough?**  
No. Issuer/JWKS trust, algorithm allowlists, `iss`, `aud`, validity windows, token types, and business authorization are all needed.

**13. Does KEM prove who the sender is via Encaps/Decaps alone?**  
No. Base KEM allows anyone knowing the recipient's public key to encapsulate. Sender authentication requires additional protocol guarantees, public-key trust, and access checks.

**14. Why isn't a 1,000-request limit inside each pod a 1,000-request system-wide limit?**  
Because multiple pods maintain independent counters, total operations multiply. Key usage limits must be enforced across the **actual key/service scope** with suitable state/coordination.

**15. A policy-as-code config declares `DENY`, yet KMS still lets a role call Decrypt. How should this be assessed?**  
That is **policy drift or bypass**. Config files represent intent; audit and fix effective IAM/grants/HSM/runtime enforcement.

**16. After a private signing key leaks, can you recover safely by just revoking IAM permissions?**  
No. If raw key bytes leaked, attackers can sign outside KMS. Replace the key/trust, investigate issued tokens/signatures, and address impacted scope.

**17. Why does pepper rotation differ from salt rotation?**  
Salts are usually public and tied to individual password verifiers. A pepper is a secret with separate access/lifecycle; changing peppers affects verifying existing credentials and requires migration/reset planning.

**18. Should raw KEM shared secrets or DEKs be logged to prove thorough auditing?**  
No. Audits need **who used which key, action/purpose/context, outcome, and correlation ID**, never raw key material. Logging keys can cause a new incident.

## 24. Key takeaways

**Key usage policy is the security contract governing cryptographic key use**, not just a list of IAM permissions. Policy must specify **which key, who uses it, what operations, for which data/purposes, under which states and time windows, and within what limits**; exceptions must be controlled and auditable.

The core lesson is **multi-layer enforcement**: algorithm and key-object capabilities in KMS/HSM, identity/usage permissions in IAM, object authorization and approvals in applications, sound cryptography for DEK/KEK, Sign/MAC/KEM, plus versioning, cryptoperiods, rotation, and auditing. **Non-exportable keys can still be abused through Sign/Decrypt permissions; algorithmically valid signatures can still authorize fraudulent content; KMS Decrypt access does not mean a caller may view every object.**

Across the lifecycle **generate -> provision -> store -> use -> rotate -> revoke -> destroy**, usage policy adapts at each stage: **active for new outputs, retired from new-use, preserved for legacy decrypt/verify as needed, distrusted on compromise, and destroyed only after reviewing retention and dependencies**. A truly secure policy is **clearly defined, properly implemented, tested on prohibited paths, reconciled against effective permissions, and continuously monitored**.
