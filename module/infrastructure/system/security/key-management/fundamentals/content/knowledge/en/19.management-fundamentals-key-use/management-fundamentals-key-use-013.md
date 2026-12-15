# Access Decision Before Cryptographic Operations: Verifying Permissions Before Using Keys

> **Chapter:** Key use  
> **Lesson:** Access decision before cryptographic operation  
> **Module:** `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` — understand the cryptographic key lifecycle from generation, provisioning, storage, usage, rotation, to revocation and destruction; connecting symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing in secure key-protection systems.

## 1. Problem: Holding a key in an HSM does not mean signing is allowed

A payment platform holds a private signing key inside an HSM and a KEK inside KMS. Developers expose an API:

```text
POST /crypto/sign
{
  "keyId": "payment-signing-key",
  "message": "..."
}
```

The API takes `keyId` and `message` from the client, invokes the HSM using a service account with broad `Sign` permission, and returns the signature. The private key never leaves the module. At first glance, the design looks secure because the key is **non-exportable**.

Yet an unauthorized caller can ask the service to sign:

- Forged vouchers for arbitrary amounts.
- Tokens carrying `role=admin`.
- Another tenant's data.
- Messages with semantics unrelated to the key's intended purpose.
- Unapproved or expired payloads.

Attackers never need to extract the private key; they turn the API into a **signing oracle**. Likewise, a backend with overly broad `Decrypt` privileges becomes a **decryption oracle** if it accepts arbitrary ciphertext/key references from callers.

Core takeaway:

> **Every cryptographic operation must pass an access decision grounded in an authenticated principal, a trust-resolved key, a specific operation, and a valid resource/context — before entering KMS/HSM or the crypto provider.**

Holding key-usage rights at the KMS/HSM layer is **necessary but rarely sufficient**: the system must also decide **who may act on which data, for what purpose, and at what time**, then let the module enforce key-usage attributes and IAM.

### Learning objectives

After this lesson, you can:

1. Distinguish authentication, authorization, access decision, policy enforcement, and cryptographic execution.
2. Model **subject–action–key–resource–environment–context** decisions and **deny-by-default** rules.
3. Architect **Policy Enforcement Points (PEP)**, **Policy Decision Points (PDP)**, Policy Information Points (PIP), and trusted attribute sources.
4. Validate key state, key purpose, usage permissions, algorithm/mode, cryptoperiod, tenant boundaries, grants, approvals, and quotas pre-operation.
5. Differentiate permissions for **Sign/Verify, Encrypt/Decrypt, Wrap/Unwrap, GenerateDataKey, and Derive**.
6. Defend against confused deputies, signing/decryption oracles, and backend KMS credential abuse.
7. Handle time-of-check/time-of-use (TOCTOU), policy revocation, caching, timeouts, and races between authorization and execution.
8. Read a **Java 17** example implementing a policy gate and secret-free decision auditing.
9. Design negative tests, audit correlation, key inventories, and incident response.
10. Connect access decisions to envelope encryption, digital signatures, HSM/KMS, and key lifecycles.

---

## 2. What is an access decision?

An **access decision** is the result of evaluating a key-use request against policy:

```text
Subject S
  requests Action A
  on Key K
  for Resource R
  in Context C
  at Time T
          |
          v
     Policy evaluation
          |
          +--> PERMIT (with obligations)
          +--> DENY
          +--> INDETERMINATE / ERROR
```

Receiving a `PERMIT` decision **does not execute** the cryptographic operation by itself. Afterward, the service invokes KMS/HSM, which may still reject based on key state, IAM, usage attributes, or technical faults.

### 2.1. Authentication answers “who?”

Example:

```text
mTLS workload identity  = spiffe://corp/ns/payments/sa/settlement
OIDC subject             = user-opaque-421
tenant authenticated     = tenant-42
environment              = prod
```

Identities must originate from **trusted authentication channels and verifiers**. Self-asserted JSON fields like `tenantId` or `role` supplied by a client are never proof.

### 2.2. Authorization answers “what may they do to what?”

```text
subject = payment-settlement-service
action  = SIGN
resource= approved-settlement-batch-7841
key     = settlement-signing-key-v4
scope   = tenant-42/prod
```

Authorization goes beyond checking `subject has role crypto-user`. It must verify **resource scope**, purpose, and approval state.

### 2.3. Pre-operation access decisions act as a gate

A sound call flow:

```text
Authenticate caller
    -> Authorize business resource
    -> Resolve key from trusted registry
    -> Validate key policy/state/attributes
    -> Verify operation-specific conditions
    -> Permit/Deny with audit
    -> Execute via KMS/HSM with restricted IAM
    -> Verify response/record outcome
```

Crucially, **never run Sign or Decrypt first and check permissions afterward**. Once plaintext or signatures are generated and disclosed, a late `DENY` is too late.

### 2.4. “Before” does not mean checking once at startup

A service granted `Sign` at 09:00 might have its grant revoked at 09:10. Relying on a startup `authorized=true` flag for all subsequent requests prevents policy revocation from taking effect.

Design **per-request decisions or tightly scoped, short-lived capabilities**, backed by mechanisms handling privilege and key-state changes.

---

## 3. Components of the decision: who, what action, which key, for which data?

### 3.1. Subject

A subject may be:

- An authenticated end user.
- A workload/service principal.
- A batch job or scheduler identity.
- An operator holding approval.
- A delegated principal: a backend acting on a user's behalf.

An API request often carries **two identities**:

```text
Caller user           = user-opaque-11
Executing workload    = billing-api-prod
```

KMS usually sees only the **workload principal**. The application must enforce whether the **end user may read the invoice**, never letting every user ride the workload's `Decrypt` rights automatically.

### 3.2. Action

Never collapse all operations into `USE_KEY`:

| Action | Potential output | Typical risk |
|---|---|---|
| `ENCRYPT` | New ciphertext. | Encrypting under wrong tenant/alg/mode, breaking key-usage policy. |
| `DECRYPT` | Plaintext or DEK. | Decryption oracle, unauthorized data disclosure. |
| `SIGN` | Signature trusted by third parties. | Signing oracle, transaction forgery. |
| `VERIFY` | Signature verification result. | Untrusted key/issuer, algorithm downgrade. |
| `MAC_GENERATE` | Message authentication code. | Authentication oracle, forging valid messages. |
| `MAC_VERIFY` | MAC verification result. | Timing/verification oracles if mishandled. |
| `WRAP_KEY` | Wrapped key material. | Distributing keys to unauthorized recipients. |
| `UNWRAP_KEY` | Key material or key handle. | Exposing DEKs/secrets, tenant bypass. |
| `DERIVE_KEY` | Fresh keying material. | Cross-protocol reuse or exporting derived secrets. |
| `GENERATE_DATA_KEY` | New DEK, potentially plaintext DEK. | App retaining raw keys, quota/recipient misuse. |
| `CREATE_GRANT` | Key-usage capability. | Privilege persistence, IAM expansion. |
| `DISABLE/DELETE` | Lifecycle/availability changes. | Data loss, breaking retention/DR. |

**`VERIFY` is generally less sensitive regarding key secrecy than `SIGN`**, yet still demands trust mapping, issuer/key version checks, and algorithm enforcement. Not every verify requires the same approval bar as signing.

### 3.3. Key

Key identity must resolve via a **server-side trusted registry**:

```text
logicalName       = tenant-42/orders-signing
immutableKeyId    = hsm/partition-a/key-object-018
materialVersion   = v3
purpose           = DIGITAL_SIGNATURE
algorithm         = Ed25519
ownerTenant       = tenant-42
environment       = prod
lifecycleState    = ACTIVE
```

Mutable aliases alone cannot trace backing key material. Callers should not be able to pass arbitrary HSM key handles or KMS ARNs for a broadly privileged backend to execute against.

### 3.4. Resource

The resource is the business object tied to the operation:

```text
invoiceId       = invoice-7821
settlementId    = settlement-2026-11-28-a
objectGeneration= opaque-object-v7
tokenAudience   = approved-service-a
```

One key can serve multiple resources within a tenant, yet holding key access **does not implicitly grant** rights over every resource.

### 3.5. Environment and context

Relevant attributes may include:

- Tenant, project/account/region.
- `prod`, `staging`, `dev`.
- Purpose and protocol domain.
- Data classification tier.
- Approved algorithm and key strength/mode.
- User session assurance level.
- Device/workload attestation where required.
- Change window, approval, or quorum.
- Risk score from a trusted policy engine.
- Key usage counts/limits and cryptoperiod.

**Context attributes must come from verified sources**, never blindly promoting HTTP headers into trusted inputs.

---

## 4. PEP, PDP, PIP, and Policy Administration

### 4.1. Reference architecture

```mermaid
flowchart TD
    Req["Authenticated request"] --> PEP["PEP: Crypto API / workload"]
    PEP --> PDP["PDP: Policy decision"]
    PDP --> PIP["PIP: identity, resource, key state, approvals"]
    PIP --> Registry["Trusted inventory / IAM / resource DB"]
    PDP --> Decision{"Decision"}
    Decision -->|"DENY/ERROR"| Stop["Reject, audit, no crypto"]
    Decision -->|"PERMIT + constraints"| PEP
    PEP --> KMS["KMS/HSM enforcement"]
    KMS --> Result["Cryptographic result"]
    PDP --> Audit["Decision audit"]
    KMS --> Audit
```

- **PEP — Policy Enforcement Point:** mandatory choke point that cannot be bypassed.
- **PDP — Policy Decision Point:** evaluates policies and returns decisions.
- **PIP — Policy Information Point:** supplies trusted attributes.
- **PAP — Policy Administration Point:** where policies are authored, reviewed, approved, versioned, and change-controlled.

These terms describe architectural roles without mandating a specific framework.

### 4.2. The PEP must sit where it cannot be bypassed

A common flaw:

```text
App API -> PDP authorize
             |
             +-----> KMS
Other job -------------------> KMS  (direct access, skipping PDP)
```

If another job holds `Decrypt *` and reaches KMS directly, the app API's clean PEP leaves a **bypass path** intact.

A second enforcement layer is needed:

- IAM/resource policies on the key.
- HSM key-usage attributes.
- Network/service boundaries and workload identities.
- Key-specific permissions.
- Conditional grants/contexts when supported by the provider.
- Audits flagging calls outside approved workflows.

### 4.3. A PDP does not by itself “guard” the key

A PDP `PERMIT` only asserts the request met evaluated policies. KMS/HSM must still independently enforce key usage permissions. Conversely, KMS `Decrypt=SUCCESS` does not confirm business approval if key policies are overly permissive.

**Defense in depth:** business authorization in the app + key authorization in KMS/HSM.

### 4.4. Conditional policy decisions

Beyond `ALLOW`/`DENY`, decisions can return **obligations**:

```text
PERMIT only if:
  use immutable key v4
  approved audience = financial-ledger
  plaintext must not be returned to client
  operation expires at 10:30 UTC
  require second approval
  audit decision and KMS response
```

The PEP must understand and enforce all obligations before executing. If a PEP cannot satisfy a mandatory obligation, **DENY** rather than silently ignoring it.

---

## 5. Authentication prior to key-use decisions

### 5.1. Workload identity

Common mechanisms:

- mTLS with verified certificates/workload identities.
- OIDC/OAuth access tokens with issuer/audience/signature/expiry validated.
- Cloud workload identities or instance/service account identities.
- HSM token/session credentials scoped by key slot permissions.
- Human SSO plus step-up approval for administrative operations.

Never use raw headers like:

```text
X-User: admin
X-Tenant: tenant-42
```

as an identity source when clients can forge headers without an established gateway/backend trust contract.

### 5.2. Token validation and key access

Valid access tokens require checking:

```text
issuer
audience
signature / accepted algorithm
exp / nbf
subject/client identity
tenant and scopes
delegation context
```

`role=crypto-user` inside a token is meaningful only if its issuer and claims are trusted. Self-signed JWTs or tokens targeting another audience must be rejected.

### 5.3. Delegation: who calls KMS on whose behalf?

Example:

```text
End user  -> Invoice API -> KMS Decrypt
```

KMS sees the `Invoice API` workload principal, not necessarily the end user. Access decisions must capture:

```text
authenticatedUser
executingWorkload
delegationScope
businessResource
resolvedKey
```

Do not stuff arbitrary personal claims into KMS encryption context to compensate; context may leak into audits and does not create per-user IAM.

### 5.4. Human approval and separation of duties

An operator permitted to create keys should not necessarily be permitted to export, wrap, or revoke production keys unilaterally. For root KEKs, private CA keys, or disaster-recovery keys, consider requiring:

- Two-person approval.
- Change tickets and maintenance windows.
- Hardware-backed strong authentication.
- Approvals bound to exact key ID, action, resource scope, and expiry.
- Independent audits and post-reviews.

**Reusing approvals** across different actions or keys breaks policy. Approvals must stay tightly scoped.

---

## 6. Attributes to verify before cryptographic operations

### 6.1. Rule-form decision checklist

A `PERMIT` decision may require **every condition below to hold**:

```text
Authenticated principal?                YES
Principal active, not revoked?           YES
Business resource access allowed?        YES
Key ID resolved from trusted mapping?    YES
Tenant + environment match?              YES
Key lifecycle permits this action?       YES
Key usage/purpose permits action?         YES
Algorithm/mode/size approved?            YES
Context/AAD/message domain valid?        YES
Any required approval still valid?       YES
Quotas/anti-abuse constraints satisfied?  YES
KMS/HSM grant available and scoped?       YES
Audit policy requirements satisfied?     YES
                                             -> PERMIT
```

**Any mandatory check failing → DENY.** If a mandatory decision dependency is unreachable → `INDETERMINATE`, failing closed for the requested operation.

### 6.2. Operation-dependent conditions

| Operation | Business checks before call | Module-level bindings |
|---|---|---|
| `SIGN` | Signer, document type, approval status, message domain. | Private key `SIGN`, algorithm/padding, IAM. |
| `DECRYPT` | User authorized for which object/version/tenant. | KEK permission, ciphertext/context, lifecycle. |
| `ENCRYPT` | Which data may be created, data classification. | Approved DEK/algorithm/mode, key state, nonces. |
| `WRAP_KEY` | Recipient permitted to receive keying material. | `WRAP` usage, destination/wrapping mechanism. |
| `UNWRAP_KEY` | Who receives plaintext DEK/handle, object ID. | `UNWRAP` usage and KMS decrypt permission. |
| `MAC_GENERATE` | Payload/protocol/tenant permitted for authentication. | HMAC key purpose, usage, replay controls. |
| `DERIVE_KEY` | Context/domain, intended derived-key purpose. | Approved KDF/algorithm, key-usage constraints. |
| `VERIFY` | Trusted issuer/key binding, accepted algorithm. | Verify operation on matching key/version and input format. |

**Never replace this entire matrix with a single `isAdmin()` check.**

### 6.3. Key states go beyond ACTIVE/INACTIVE

A key lifecycle model:

```text
CREATED -> APPROVED -> ACTIVE -> RETIRED_FOR_NEW_USE
                           \-> SUSPENDED/REVOKED
RETIRED_FOR_NEW_USE -> DECRYPT_ONLY -> DESTROY_PENDING -> DESTROYED
```

State names are conceptual; each provider defines its own state machine.

When a key is `DECRYPT_ONLY`:

- Historical decryption may continue under policy.
- New ciphertext/signatures are forbidden.
- Arbitrary transition back to `ACTIVE` is disallowed.

When compromise is suspected, handling can be stricter: **never automatically allow decryption** merely because old ciphertext needs reading; govern exceptions via risk/incident policy.

### 6.4. Cryptoperiod and key usage

A cryptoperiod is more than an `expiresAt` timestamp. Keys may define:

- **Originator-usage period:** window permitted to create new protections.
- **Recipient-usage period:** window permitted to process/decrypt legacy data under policy.
- **Suspension/revocation state:** halts or constrains operations.
- **Operation count/usage limits:** critical for nonce-sensitive AEAD or specific protocols/key types.

Never use a certificate's expiration date as the sole lifecycle gate for all key types. Distinguish lifecycles of key material, certificates, ciphertext, and key grants.

---

## 7. Default-deny and avoiding fail-open

### 7.1. Simple yet vital rules

```text
if authentication missing         -> DENY
if authorization cannot be proven -> DENY
if tenant mismatch                -> DENY
if key metadata unknown           -> DENY
if action not in key usage policy  -> DENY
if crypto module denies            -> DENY
```

Never write:

```java
try {
    return policyService.isAllowed(request);
} catch (Exception e) {
    return true; // wrong: fails open
}
```

### 7.2. `INDETERMINATE` differs from `DENY` in investigations

If the PDP times out, block the operation yet record:

```text
decision = INDETERMINATE
reason   = PDP_UNAVAILABLE
enforcement = DENIED
```

This contrasts with:

```text
decision = DENY
reason   = USER_NOT_AUTHORIZED
```

Separating these helps teams diagnose availability outages vs. policy violations instead of disguising outages as user denials.

### 7.3. Never degrade to a local raw key when KMS fails

An anti-pattern:

```text
KMS Decrypt unavailable
   -> use hardcoded fallbackKey
   -> continue decrypt
```

This shatters key custody, IAM, and auditing. Any degraded mode must be pre-designed, approved, and tested—never improvised inside a `catch` block.

### 7.4. Never loop across multiple keys until decryption succeeds

Flawed:

```text
decrypt using keyA
if error, try keyB
if error, try keyC ...
```

when selection bypasses a trusted registry. This invites oracles, tenant boundary escapes, and key confusion. **Resolve an immutable key reference** from authenticated object metadata/registries and enforce policy against that exact key.

---

## 8. Blocking confused deputy attacks in KMS/HSM

### 8.1. What is a confused deputy?

A service holding broad KMS privileges gets tricked by a client into acting on behalf of an unauthorized caller.

```mermaid
sequenceDiagram
    participant U as Tenant A attacker
    participant B as Backend with broad KMS IAM
    participant K as KMS/HSM
    U->>B: Decrypt(ciphertext, keyId=tenant-B-key)
    Note over B: Checks valid token only, skips resource/key scope checks
    B->>K: KMS Decrypt using own broad identity
    K-->>B: Plaintext
    B-->>U: Secret plaintext (security failure)
```

KMS sees an **authorized backend**, yet the backend had no authority to **exercise that privilege for tenant A's request**.

### 8.2. Defenses

1. Establish subject/tenant from authentication.
2. Authorize access to the **business resource**.
3. Resolve the key from verified resource mappings.
4. Enforce `key.tenant == resource.tenant == authenticatedTenant`.
5. Validate action/purpose/state.
6. Call KMS targeting the **exact key ID** with context/constraints where supported.
7. Return plaintext solely to authorized recipients.
8. Correlate audits to KMS calls.

### 8.3. KMS encryption context helps but never replaces IAM

Some KMS systems accept encryption context acting like AAD during encrypt/decrypt:

```json
{
  "tenantRef": "tenant-42",
  "objectRef": "invoice-7821-v3",
  "purpose": "OBJECT_DEK"
}
```

Mismatching context triggers cryptographic failure per API. Still:

- Context is typically **not secret** and may appear in logs.
- Omit raw keys and unnecessary PII.
- Callers can supply fake context unless backend-verified.
- IAM/key policies determine whether the call is authorized.
- Bind context accurately to key/ciphertext per provider contract.

### 8.4. Clients should not pass arbitrary KMS URIs

Instead of:

```text
POST /decrypt { "keyArn": "...", "ciphertext": "..." }
```

prefer:

```text
GET /invoices/{invoiceId}
  -> authorize user/tenant for invoiceId
  -> server-side registry resolves ciphertext and immutable KEK ref
  -> scoped KMS Decrypt
```

There is no rule banning every decrypt API from accepting a key ID; what matters is **validating and binding key selection to resources and IAM**, never trusting raw user input alone.

---

## 9. Sign operation: “permitted to sign” must bind content and semantics

### 9.1. Signing oracles

Even when an HSM protects a non-exportable private key, an endpoint signing arbitrary bytes:

```text
SIGN(key=payment-key, message=attacker-input)
```

lets attackers mint valid signatures under the payment service's identity.

**Access decisions must inspect content and intent**, not merely whether the caller holds `SIGN`.

### 9.2. Settlement signing policy example

```text
subject = authorized-settlement-service
tenant = tenant-42
resource = settlement-batch-2026-11-28
status = APPROVED_BY_FINANCE
amount = approved record amount
audience = settlement-clearing-network
keyPurpose = SETTLEMENT_SIGNATURE
keyState = ACTIVE
```

Only when every check passes does the service assemble a **canonical signing payload** from trusted records and invoke HSM Sign.

Never allow callers to submit arbitrary pre-computed hashes for signing under keys carrying major legal or financial weight.

### 9.3. Domain separation

One signing key should not casually sign unrelated protocol messages risking semantic confusion. For instance:

```text
"settlement-v1" || canonicalSettlementRecord
```

and:

```text
"jwt-access-token-v1" || canonicalClaims
```

must be distinguished by policies and key separation. Strict designs use **separate keys per purpose/protocol**, not prefixes alone.

### 9.4. Algorithm and padding restrictions

RSA-PSS and RSA PKCS#1 v1.5 carry different security properties; Ed25519 differs from ECDSA. Policies must restrict algorithms/parameters to approved choices, enforced by the HSM/provider.

Never let clients choose:

```text
algorithm = "none"
padding   = arbitrary
digest    = weak
```

to evade allowlists. Verification configs must likewise prevent algorithm confusion.

### 9.5. Mathematical signature validity does not prove caller authorization

A valid signature confirms computation under a key. It does not prove:

- The transaction received approval.
- The right tenant signed it.
- The signer held business authority.
- Data stayed unmodified before hitting the Sign API.
- The key avoided abuse via a signing oracle.

Persist business approval records independently, tied via audit refs and digests of the **canonical non-secret payload** per policy.

---

## 10. Decrypt operation: protecting plaintext and data boundaries

### 10.1. Both permissions must hold simultaneously

```text
Business permission:
  user may read invoice-7821 for tenant-42

Key permission:
  billing-backend may KMS Decrypt under authorized KEK
```

Holding only the second lets the backend decrypt data across tenants. Holding only the first when KMS denies must fail cleanly without bypassing key policy.

### 10.2. Envelope encryption

```mermaid
flowchart TD
    User["Authenticated user"] --> Auth["Authorize object/tenant/version"]
    Auth --> Registry["Resolve ciphertext + wrapped DEK + KEK"]
    Registry --> Policy["Key operation access decision"]
    Policy -->|"DENY"| Stop["No KMS call"]
    Policy -->|"PERMIT"| KMS["KMS Unwrap/Decrypt DEK"]
    KMS --> AEAD["AEAD decrypt + verify tag/AAD"]
    AEAD --> Out["Release plaintext to allowed recipient"]
```

An object may carry a wrapped DEK and key reference, yet decryption must enforce **trusted object/version mappings**, never unauthenticated metadata alone.

### 10.3. AAD is a security binding, not authorization

In AES-GCM:

```text
AAD = canonical(tenantId, applicationObjectId, formatVersion)
```

catches ciphertext swapped across contexts when decryption supplies expected AAD. Yet if the backend feeds an **attacker-declared tenant ID** as expected AAD while skipping business authz, protection fails.

### 10.4. Key usage and historical decryption

Post-rotation:

```text
KEK-v3: no new wrapping; historical unwrap allowed by policy
KEK-v4: current wrapping and unwrap
```

Retiring `KEK-v3` does not mean allowing unrestricted historical reads forever. Permissions still consider caller, object, version, retention, and compromise status.

### 10.5. Never release plaintext before integrity verification

With AEAD, verify the tag before trusting plaintext. For streams, use chunked authentication/manifests or buffering; never stream unauthenticated plaintext to clients when full-message integrity is required.

---

## 11. Encrypt operation: “encrypting” also requires policy

### 11.1. Encrypt is not risk-free

A principal permitted to call Encrypt can still:

- Encrypt data under the wrong tenant's key.
- Create new dependencies on a retired KEK.
- Produce ciphertext using weak algorithms/modes.
- Violate AES-GCM nonce uniqueness.
- Misuse a wrapping key to encrypt bulk payloads.
- Exhaust quotas and inflate bills through high-volume calls.

### 11.2. Policy for new data

Example:

```text
only approved DEK source
AEAD algorithm = AES-256-GCM
nonce handling policy = unique per key
key purpose = DATA_ENCRYPTION
key state = ACTIVE_FOR_NEW_USE
tenant from verified resource
AAD binds immutable object identity
```

**Policy approval does not automatically enforce nonce uniqueness.** That invariant must be enforced by crypto code/libraries and key/nonce management.

### 11.3. Key generation and access decisions

`GenerateDataKey` APIs may return both plaintext and wrapped DEKs. Authorization checks must assess:

- Does the workload genuinely need a plaintext DEK, or can KMS/HSM perform the operation internally?
- Which KEK may be used?
- Are quotas and purposes aligned?
- Are auditing, cleanup, and memory protections configured?
- Is the DEK bound to the proper object/version/tenant?

Never turn `GenerateDataKey` into an open endpoint returning raw keys to arbitrary callers.

---

## 12. Wrap/Unwrap: key distribution requires access decisions too

### 12.1. Wrapping for whom?

`WRAP_KEY` produces an artifact decryptable by holders of the recipient key or KEK. Policy checks:

```text
sourceKeyId
recipientIdentity
destinationWrappingKeyId
algorithm/mode
allowedPurpose
exportPolicy
tenant/environment/region
approval
```

If a source key is non-exportable and the provider forbids wrapping, never alter attributes to “work around” policy.

### 12.2. Unwrapping can place secrets in memory

An unwrap API may return:

- Raw keying material into process RAM.
- A key object handle inside an HSM.
- A provider-protected key blob.

Each carries different exposure. Access decisions must establish **what form the recipient actually receives**.

### 12.3. Rewrap and key migration

Rewrapping an existing DEK under a new KEK is not generating a fresh DEK:

```text
wrappedDEK_old --(authorized unwrap + rewrap)--> wrappedDEK_new
```

Authorize via a dedicated workflow with dependency inventories, source/target key validation, approvals where needed, and auditing.

### 12.4. Enforcing non-exportability in both policy and module

A `nonExportable=true` flag in a database is insufficient. The module must enforce HSM object attributes such as `CKA_EXTRACTABLE`/`CKA_SENSITIVE` per PKCS#11 semantics or provider equivalents. Still, non-exportability never stops an attacker from **abusing** a key through Sign/Decrypt oracles if permissions are wrong.

---

## 13. KMS/HSM: three parallel layers of control

### 13.1. Application authorization

Knows user and business context:

```text
Which document may the user read?
Which voucher may the service sign?
Which tenant owns the ciphertext?
Is the transaction approved?
```

### 13.2. KMS IAM and key policies

Controls:

```text
Which principal may call which API?
Which key resource?
Which encryption context or condition?
Which account/region/network boundaries?
Which grant restrictions/expiry?
```

Exact mechanisms vary across cloud providers; never project one KMS product's semantics onto every vendor.

### 13.3. Cryptographic module key attributes

Under HSM/PKCS#11, objects carry attributes:

| Attribute | Role |
|---|---|
| `CKA_SIGN` | Permits `Sign` operations when other checks pass. |
| `CKA_VERIFY` | Permits `Verify` operations. |
| `CKA_ENCRYPT` / `CKA_DECRYPT` | Encrypt/Decrypt operations. |
| `CKA_WRAP` / `CKA_UNWRAP` | Key wrapping/unwrapping. |
| `CKA_DERIVE` | Key derivation. |
| `CKA_SENSITIVE` / `CKA_EXTRACTABLE` | Restricts material disclosure/export per semantics. |
| Key state / vendor policy | Provider-specific state and restrictions. |

Having `CKA_SIGN=true` **does not mean every service may sign**; it defines object capability alongside session authentication and authorization.

### 13.4. Effective permissions are the intersection of controls

Conceptual view:

```text
EffectiveAllowed =
    BusinessAuthorization
    AND TrustedKeyMapping
    AND KeyLifecyclePolicy
    AND KMS/HSM IAM
    AND KeyUsageAttributes
    AND OperationInputConstraints
```

This helps frame analysis; some providers combine complex explicit-deny/allow rules beyond pure boolean conjunctions.

### 13.5. Never override a provider deny using higher-layer allow

If the PDP returns `PERMIT` yet KMS denies access, **never retry with an admin credential**. Fix the credential/policy or investigate the mismatch. Bypassing provider denials defeats defense in depth.

---

## 14. Designing policies with RBAC and ABAC

### 14.1. RBAC as a baseline

Example roles:

```text
KEY_SIGNER
KEY_DECRYPTOR
KEY_WRAPPER
KEY_ROTATION_OPERATOR
KEY_AUDITOR
```

RBAC organizes broad capabilities, yet `KEY_DECRYPTOR` alone cannot tell tenant A's records from tenant B's.

### 14.2. ABAC binds resources and context

An ABAC rule might read:

```text
PERMIT DECRYPT
IF subject.tenant == resource.tenant
AND subject.environment == key.environment
AND key.purpose == OBJECT_DEK_WRAP
AND key.lifecycle permits DECRYPT
AND resource.owner approved read
AND request.objectVersion == registry.currentOrAuthorizedVersion
```

### 14.3. Separate authentication scopes from business rules

Avoid conflating:

```text
scope=kms:decrypt
```

with:

```text
user may read any invoice
```

A KMS scope governs the key operation; business authorization still demands row/object ACLs, workflow state, ownership, and consent/retention checks.

### 14.4. Deny overrides and exceptions

Policies may specify:

```text
allow: app role can decrypt invoice of same tenant
deny: key compromised
deny: legal/incident hold forbids access
deny: actor suspended
```

Resolve conflicts with clear precedence—typically **explicit denies** cannot be overridden by standard allows. Any exception requires approval, scope, expiry, and auditing, never a caller-supplied `bypass=true` flag.

---

## 15. Key lifecycle: permissions evolve over time

### 15.1. Illustrative state matrix

| Key state | New ENCRYPT | Historical DECRYPT | New SIGN | Historical VERIFY | Notes |
|---|---|---|---|---|---|
| `CREATED_NOT_ACTIVE` | DENY | DENY | DENY | Per policy, usually unused | Not yet activated/approved. |
| `ACTIVE` | May PERMIT | May PERMIT | May PERMIT | May PERMIT | Still needs principal/resource authz. |
| `RETIRED_FOR_NEW_USE` | DENY | May PERMIT | DENY | May PERMIT | Halts creating new ciphertext/signatures. |
| `SUSPENDED` | DENY | Per incident policy, usually DENY | DENY | Verify public key per trust status | Requires investigation/approval. |
| `COMPROMISED` | DENY | Controlled incident recovery only | DENY | Reassess trust/historical signatures | Never equate crypto validity with trust. |
| `DESTROYED` | Unusable | Unusable without valid copy/recovery path | Unusable | Public verification key may persist | Mistaken destruction loses data. |

**Conceptual table**, not fixed rules across all KMS platforms. `VERIFY` may need only a public key and continue even after private material is gone.

### 15.2. Cryptoperiod vs. certificate expiration

A certificate can expire while its private key material still exists. New signing may be blocked while verifying archived signatures remains necessary under trust policy.

Never destroy a key solely because an expiration date passed; evaluate data dependencies, retention, and backups first.

### 15.3. Key revocation must reach enforcement points

Updating only a metadata row:

```text
inventory.keyState = REVOKED
```

while workloads retain active HSM grants or cached tokens leaves effective permissions alive.

Synchronize across:
- PDP/PEP.
- KMS key states and grants.
- HSM sessions/usage policies.
- Workload cached capabilities.
- Aliases/registries.
- Audits/monitoring.

### 15.4. Usage permissions vs. administration permissions

`Decrypt` must not imply permission for `DisableKey` or `ScheduleKeyDeletion`. Administrative operations require separate roles and approvals due to high availability/retention impact.

---

## 16. Java 17: pre-operation policy gate — complete example

This code illustrates **separating access decisions from the cryptographic executor**. It is a self-contained demo with no real KMS/HSM connection, containing no raw keys and performing no production signing/decryption.

Key points:

1. `AuthenticatedPrincipal` models an identity verified by the authentication layer.
2. `ResourceRecord` loads from a trusted server-side registry.
3. `KeyRecord` holds immutable key ID, tenant, environment, purpose, state, algorithm, and allowed operations.
4. Decisions yield `PERMIT/DENY/INDETERMINATE` with a reason code.
5. PEP blocks **before calling `CryptoExecutor`**.
6. Clients cannot specify arbitrary `keyId`.
7. Audits log metadata only, never secrets.
8. Executor simulates key calls; real KMS/HSM must enforce IAM independently.

```java
import java.time.Instant;
import java.util.EnumSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class CryptoAccessDecisionDemo {

    enum Action {
        ENCRYPT, DECRYPT, SIGN, VERIFY, WRAP, UNWRAP
    }

    enum Purpose {
        DATA_ENCRYPTION, KEY_WRAP, BUSINESS_SIGNATURE
    }

    enum KeyState {
        ACTIVE, DECRYPT_ONLY, SUSPENDED, DESTROYED
    }

    enum Outcome {
        PERMIT, DENY, INDETERMINATE
    }

    // Verified by the authentication layer.
    record AuthenticatedPrincipal(
            String workloadId,
            String tenantId,
            String environment,
            Set<Action> grantedActions) {
        AuthenticatedPrincipal {
            grantedActions = Set.copyOf(grantedActions);
        }
    }

    // Sourced from a protected server-side registry.
    record ResourceRecord(
            String objectId,
            String ownerTenant,
            String environment,
            String immutableKeyId,
            Purpose purpose,
            boolean approvedForUse) {}

    record KeyRecord(
            String immutableKeyId,
            String ownerTenant,
            String environment,
            Purpose purpose,
            String algorithm,
            KeyState state,
            Set<Action> allowedOperations,
            Instant originatorUsageEndsAt) {
        KeyRecord {
            allowedOperations = Set.copyOf(allowedOperations);
        }
    }

    record Decision(Outcome outcome, String reasonCode) {
        static Decision permit() {
            return new Decision(Outcome.PERMIT, "POLICY_ALLOW");
        }
        static Decision deny(String reason) {
            return new Decision(Outcome.DENY, reason);
        }
        static Decision unknown(String reason) {
            return new Decision(Outcome.INDETERMINATE, reason);
        }
    }

    interface CryptoExecutor {
        // Must enforce KMS/HSM IAM independently in production.
        void execute(
                Action action,
                String immutableKeyId,
                String trustedResourceId) throws Exception;
    }

    static final class MockKmsExecutor implements CryptoExecutor {
        @Override
        public void execute(
                Action action,
                String immutableKeyId,
                String trustedResourceId) {
            // This is NOT a cryptographic operation.
            System.out.println("Mock KMS invoked: " + action
                    + " for " + trustedResourceId);
        }
    }

    static final class PolicyEngine {
        Decision decide(
                AuthenticatedPrincipal principal,
                ResourceRecord resource,
                KeyRecord key,
                Action action,
                Instant now) {

            if (principal == null || resource == null
                    || key == null || action == null || now == null) {
                return Decision.unknown("MISSING_TRUSTED_INPUT");
            }

            if (!principal.grantedActions().contains(action)) {
                return Decision.deny("ACTION_NOT_GRANTED");
            }

            if (!principal.tenantId().equals(resource.ownerTenant())
                    || !resource.ownerTenant().equals(key.ownerTenant())) {
                return Decision.deny("TENANT_MISMATCH");
            }

            if (!principal.environment().equals(resource.environment())
                    || !resource.environment().equals(key.environment())) {
                return Decision.deny("ENVIRONMENT_MISMATCH");
            }

            if (!resource.immutableKeyId().equals(
                    key.immutableKeyId())) {
                return Decision.deny("RESOURCE_KEY_MISMATCH");
            }

            if (!resource.approvedForUse()) {
                return Decision.deny("RESOURCE_NOT_APPROVED");
            }

            if (resource.purpose() != key.purpose()
                    || !key.allowedOperations().contains(action)) {
                return Decision.deny("KEY_USAGE_MISMATCH");
            }

            if (!algorithmAllowed(key, action)) {
                return Decision.deny("ALGORITHM_POLICY");
            }

            if (key.state() == KeyState.DESTROYED
                    || key.state() == KeyState.SUSPENDED) {
                return Decision.deny("KEY_NOT_USABLE");
            }

            if (key.state() == KeyState.DECRYPT_ONLY
                    && action != Action.DECRYPT) {
                return Decision.deny("KEY_RETIRED_FOR_NEW_USE");
            }

            // Minimized example: production should distinguish
            // originator/recipient usage periods per key type.
            if (action == Action.ENCRYPT
                    || action == Action.SIGN
                    || action == Action.WRAP) {
                if (!now.isBefore(key.originatorUsageEndsAt())) {
                    return Decision.deny("ORIGINATOR_PERIOD_EXPIRED");
                }
            }

            return Decision.permit();
        }

        private boolean algorithmAllowed(
                KeyRecord key, Action action) {

            if (key.purpose() == Purpose.DATA_ENCRYPTION) {
                return key.algorithm().equals("AES-256-GCM")
                        && (action == Action.ENCRYPT
                            || action == Action.DECRYPT);
            }

            if (key.purpose() == Purpose.KEY_WRAP) {
                return key.algorithm().equals("AES-KW")
                        && (action == Action.WRAP
                            || action == Action.UNWRAP);
            }

            if (key.purpose() == Purpose.BUSINESS_SIGNATURE) {
                return key.algorithm().equals("Ed25519")
                        && (action == Action.SIGN
                            || action == Action.VERIFY);
            }

            return false;
        }
    }

    // Trusted registry: user input is only an application resource ID.
    static final Map<String, ResourceRecord> RESOURCES = Map.of(
            "invoice-7821",
            new ResourceRecord(
                    "invoice-7821", "tenant-42", "prod",
                    "kms-object-key-01", Purpose.DATA_ENCRYPTION, true)
    );

    static final Map<String, KeyRecord> KEYS = Map.of(
            "kms-object-key-01",
            new KeyRecord(
                    "kms-object-key-01", "tenant-42", "prod",
                    Purpose.DATA_ENCRYPTION, "AES-256-GCM",
                    KeyState.ACTIVE,
                    EnumSet.of(Action.ENCRYPT, Action.DECRYPT),
                    Instant.parse("2030-01-01T00:00:00Z"))
    );

    static Decision authorizeAndRun(
            AuthenticatedPrincipal principal,
            String requestedObjectId,
            Action action,
            CryptoExecutor kmsExecutor,
            PolicyEngine policy,
            Instant now) throws Exception {

        Objects.requireNonNull(principal);
        Objects.requireNonNull(requestedObjectId);

        ResourceRecord resource = RESOURCES.get(requestedObjectId);

        if (resource == null) {
            // Don't reveal existence of resources in other tenants.
            return auditAndReturn(
                    principal, requestedObjectId, action, null,
                    Decision.deny("RESOURCE_NOT_AVAILABLE"));
        }

        KeyRecord key = KEYS.get(resource.immutableKeyId());

        Decision decision = policy.decide(
                principal, resource, key, action, now);

        auditDecision(
                principal, requestedObjectId, action,
                key == null ? null : key.immutableKeyId(),
                decision);

        if (decision.outcome() != Outcome.PERMIT) {
            return decision; // Fail closed: no KMS invocation.
        }

        // Production: use restrictive IAM and provider-side enforcement;
        // revalidate mutable state or carry a short-lived scoped capability.
        kmsExecutor.execute(
                action, key.immutableKeyId(), resource.objectId());

        return decision;
    }

    static Decision auditAndReturn(
            AuthenticatedPrincipal principal,
            String objectId,
            Action action,
            String immutableKeyId,
            Decision decision) {

        auditDecision(
                principal, objectId, action, immutableKeyId, decision);
        return decision;
    }

    static void auditDecision(
            AuthenticatedPrincipal principal,
            String objectId,
            Action action,
            String keyId,
            Decision decision) {

        // Demo only. Prints identifiers, never raw key material.
        // Production should use structured audit, escaping, and retention.
        System.out.println("AUDIT action=" + action
                + " objectId=" + objectId
                + " keyId=" + (keyId == null ? "n/a" : keyId)
                + " workload=" + principal.workloadId()
                + " decision=" + decision.outcome()
                + " reason=" + decision.reasonCode());
    }

    public static void main(String[] args) throws Exception {
        AuthenticatedPrincipal allowed =
                new AuthenticatedPrincipal(
                        "billing-reader", "tenant-42", "prod",
                        EnumSet.of(Action.DECRYPT));

        AuthenticatedPrincipal crossTenant =
                new AuthenticatedPrincipal(
                        "foreign-reader", "tenant-19", "prod",
                        EnumSet.of(Action.DECRYPT));

        CryptoExecutor mock = new MockKmsExecutor();
        PolicyEngine policy = new PolicyEngine();
        Instant now = Instant.parse("2026-11-28T00:00:00Z");

        Decision first = authorizeAndRun(
                allowed, "invoice-7821", Action.DECRYPT,
                mock, policy, now);

        Decision second = authorizeAndRun(
                crossTenant, "invoice-7821", Action.DECRYPT,
                mock, policy, now);

        Decision third = authorizeAndRun(
                allowed, "invoice-7821", Action.SIGN,
                mock, policy, now);

        System.out.println("Expected decisions: "
                + first.outcome() + ", "
                + second.outcome() + ", "
                + third.outcome());
    }
}
```

### 16.1. Expected output

```text
AUDIT ... decision=PERMIT reason=POLICY_ALLOW
Mock KMS invoked: DECRYPT for invoice-7821
AUDIT ... decision=DENY reason=TENANT_MISMATCH
AUDIT ... decision=DENY reason=ACTION_NOT_GRANTED
Expected decisions: PERMIT, DENY, DENY
```

These are **logically expected outputs**, not a claim that this snippet was compiled or run against a live KMS/HSM.

### 16.2. What the example demonstrates

- The request contains only `objectId`; the key ID comes from the resource registry.
- A principal holding `DECRYPT` on the matching tenant is permitted.
- A cross-tenant principal is denied **before the mock executor runs**.
- A principal holding only `DECRYPT` cannot execute `SIGN`.
- Key state, purpose/algorithm, and originator cryptoperiod checks are illustrated.
- Decision audits exclude raw DEKs/private keys.

### 16.3. What the demo does not prove

- That `AuthenticatedPrincipal` was genuinely authenticated at the gateway.
- That the caller may read individual invoices under fine-grained business ACLs.
- That registries/maps are protected, consistent, and tamper-resistant.
- That the policy engine handles all required contextual constraints.
- That real HSM/KMS checks IAM, usage attributes, context, and key state.
- That no TOCTOU/revocation races exist between `decide` and `execute`.
- That the mock executor actually encrypts/decrypts or safeguards raw keys.
- That `System.out` auditing provides integrity, confidentiality, or durability.
- That no bypass path exists via another endpoint or background job.
- That a real `DECRYPT` operation is safely authorized by resource identity alone.

**Production must add resource ACLs, capability bindings, quotas, approvals, error handling, hardening, and provider-enforced controls.**

### 16.4. Why the code never touches raw keys

In a KMS/HSM architecture, services operate through **key references/handles** when calling cryptographic operations. An app creating raw AES keys inside the JVM with JCA `SecretKeySpec` operates within a different trust boundary. When keys must be non-exportable, never load raw bytes from config and call it HSM-backed.

---

## 17. Decisions with policy versions, inventories, and attribute freshness

### 17.1. Key metadata can change between two moments

Example:

```text
10:00:00 key ACTIVE
10:00:01 PDP permits SIGN
10:00:02 security operator revokes key
10:00:03 app calls HSM Sign
```

If the HSM enforces revocation before the call arrives, the operation fails. If the provider relies on stale grants/caches, execution may succeed depending on consistency semantics.

### 17.2. Authoritative source per field

| Field | Typical trusted source |
|---|---|
| Authenticated identity | Gateway verifier / workload identity. |
| Tenant/resource ownership | Business DB/registry with authorization. |
| Key origin/purpose/version | Key inventory + KMS/HSM readback. |
| Key state | Provider state and approved lifecycle registry. |
| Policy version | Controlled PDP/PAP deployment. |
| Approval | Approved workflow record, never a user flag. |
| Quota/risk | Trusted rate limiter/risk engine with fitting consistency. |
| KMS permission | Provider IAM/grants. |
| Recipient identity | Authenticated target/workload mapping. |

### 17.3. Freshness contracts

Not all fields demand identical strong consistency. However, key state and privilege revocation are latency-sensitive.

Define bounds such as:

```text
policyCacheTtl <= approved limit
keyStateFreshness <= approved limit
revocationPropagationSla <= objective
```

Thresholds must be approved under the threat model and service SLO; never invent a generic “safe” TTL.

### 17.4. Never trust cached permits indefinitely

A cached `PERMIT` may need binding to:

```text
principal
action
immutableKeyId
resourceId
context hash/conditions
policyVersion
expiry
```

If resource versions or key states shift, older permits become invalid. Bounded caches must invalidate per policy and never override provider-side denials.

---

## 18. TOCTOU: the gap between authorization and cryptographic execution

### 18.1. Attack model

```text
Step 1: authorize tenant A access to object X
Step 2: object X alias gets remapped to object Y / tenant B
Step 3: decrypt based on mutable alias
```

Even though step 1 passed, step 3 acts on the wrong resource. This is **time-of-check/time-of-use**.

### 18.2. Do not check an ID and re-read mutable data separately

Weak pattern:

```text
authorize(invoiceId)
loadInvoice(invoiceId)       // owner/version could change post-authorize
decrypt(loadInvoice.keyId)
```

Better pattern:

1. Load a consistent resource record/version.
2. Authorize **that exact record/version**.
3. Resolve the immutable key reference from that record.
4. Carry unmodified data and key reference within the request context.
5. Let the provider enforce key IAM/state.
6. Apply optimistic version checks / conditional reads where needed.
7. On version drift, reject or re-authorize.

### 18.3. Policy decision tokens

In distributed systems, a PDP may mint a signed or MAC-protected capability with explicit scope:

```text
subject=service-A
action=DECRYPT
resourceVersion=invoice-v7
keyId=kms-key-v3
expiresAt=...
policyVersion=...
```

This helps only if the PEP/crypto service **verifies token signature, bindings, issuer, expiry, audience, and replay limits**, alongside provider IAM. A caller-crafted token carries zero authority.

### 18.4. Atomic decisions vs. remote KMS calls

A single ACID transaction cannot span business DBs, PDPs, and remote KMS nodes by default. Design for it using:

- Strongly consistent authoritative state where required.
- Scoped short-lived grants/capabilities.
- Conditional mutations tied to resource versions.
- Provider-side deny/revocation.
- Idempotency + auditing + reconciliation.
- Revocation latencies acceptable to the threat model.

### 18.5. KMS provider state remains the final gate

Even when the PDP permits, KMS may still deny due to a disabled key or missing principal permission. **That is an expected safeguard**, not an error to bypass.

---

## 19. Policy evaluation for immutable payloads and streaming

### 19.1. Policies must bind payloads

For `Sign`, a single resource ID can span multiple content revisions. Approving digest A while signing digest B certifies unapproved content.

Safe workflow:

```text
Approved resource version
    -> canonical payload digest
    -> policy decision binds digest/version
    -> Sign exactly that canonical payload
```

If an API only exposes `SignDigest`, ensure the digest was computed inside a trusted domain/boundary from verified data, never accepted blindly from callers.

### 19.2. Streaming decryption and release

For large objects:

```text
authorize object version
unwrap DEK
stream ciphertext
AEAD verify
release plaintext
```

If the algorithm/mode verifies the authentication tag at stream end, avoid streaming unauthenticated plaintext externally whenever full-message integrity is mandated. For chunked AEAD, validate per-chunk and manifest integrity per protocol.

### 19.3. Request cancellation mid-operation

If a client disconnects after the service already unwrapped a DEK:

- Never log the raw DEK.
- Clear buffers best effort.
- Record the outcome (`ABORTED`/`PARTIAL` if defined in schema).
- Never assume the ciphertext/operation went unprocessed.
- Never blindly retry signing or minting grants.

### 19.4. Authorized resource does not mean authorized output destination

An employee permitted to view an invoice inside the system is not necessarily allowed to export plaintext to an attacker-supplied URL.

For sensitive operations, decisions may also evaluate:

```text
destination principal
output channel
data classification
export policy
```

This matters deeply whenever decrypting data to forward to external recipients.

---

## 20. Caching, performance, and revocation effectiveness

### 20.1. Why cache policy decisions?

High-throughput services can require tens of thousands of decisions per second. Caching cuts PDP/IAM latency, yet faulty caching leaves permissions intact past revocation.

Cache keys should include:

```text
principal identity
tenant
action
resource ID/version
immutable key ID
policy version
relevant context
```

### 20.2. Never cache by action alone

Wrong:

```text
cache["DECRYPT"] = true
```

or:

```text
cache[userId] = canDecryptAnyKey
```

Instead enforce narrow scopes, approved TTLs, invalidation hooks, and provider-side verification.

### 20.3. Plaintext DEK caching vs. decision caching

- **Decision caches** hold authorization outcomes, containing no secrets.
- **Plaintext DEK caches** retain raw key material in memory, introducing distinct exposure risks.
- **KMS caches** obey provider-specific availability and auditing semantics.
- **HSM session caches** carry distinct grant/session lifetimes and revocation traits.

A sound policy cache never justifies keeping plaintext DEKs cached indefinitely.

### 20.4. KMS audits do not always match object access counts

An application may unwrap a DEK once, cache it in plaintext, and decrypt many objects. KMS audits will not necessarily log each individual object read.

Pair KMS/provider audits with **application-level access audits** tracking resource ID, actor, and outcome.

---

## 21. Rate limiting, quotas, and anti-abuse pre-operation

### 21.1. Volume abuse of signing oracles

Even an authorized Sign caller can suffer credential theft or app bugs triggering millions of signatures.

Additional safeguards:

- Per-key and per-principal rate limits.
- Maximum batch sizes.
- Risk-based transaction caps.
- Step-up approvals for high-value signatures.
- Anomaly detection across audiences/resources.
- KMS/HSM usage quotas/policies where available.

### 21.2. Never substitute quotas for authorization

Quotas cap volume, yet fail to block **one** high-impact unauthorized operation. Resource and tenant authorization must run first.

### 21.3. Atomic quota consumption

If 10 concurrent workers read `remaining=1`, naive read-then-write logic permits all 10. Where quotas serve as security invariants, enforce atomic reservation/commit or trusted provider rate limiting.

### 21.4. Reject oversized or malformed requests upfront

A `Decrypt` endpoint receiving gigabytes of ciphertext when policy covers only DEK blobs invites DoS. Validate sizes, formats, algorithms/parameters, and limits **before invoking the provider**.

---

## 22. Auditing decisions and cryptographic outcomes

### 22.1. Two separate event types

```text
AUTHZ_DECISION:
  principal=...
  action=DECRYPT
  resource=invoice-v7
  keyId=kms-key-01
  outcome=PERMIT
  policyVersion=v8

CRYPTO_OPERATION:
  providerRequestId=...
  action=DECRYPT
  keyId=kms-key-01
  result=SUCCEEDED / FAILED / UNKNOWN
```

A `PERMIT` does not prove the crypto call succeeded. Conversely, a KMS `SUCCESS` does not prove business authorization ran accurately.

### 22.2. Recommended audit fields

| Field | Purpose |
|---|---|
| `eventId`, `operationId`, `attemptId` | Structures the request chain. |
| `timeUtc`, `ingestedAt` | Emission and ingestion timestamps. |
| `authenticatedPrincipal`, `executingWorkload` | Identity and delegation chain. |
| `tenantRef`, `resourceId/version` | Business scope. |
| `immutableKeyId`, `keyVersion`, `keyPurpose` | Actual key material referenced. |
| `action`, `algorithm` | Operation and mode. |
| `policyId/version`, `decision`, `reasonCode` | Basis for permit/deny. |
| `providerRequestId`, `providerOutcome` | KMS/HSM correlation. |
| `recipientRef` | Destination receiving plaintext/signature when applicable. |
| `correlationId`, `traceId` | Links app–provider–audit records. |

Never log raw DEKs, KEKs, private keys, sensitive signing inputs, decrypted plaintext, passphrases, bearer tokens, or full KMS responses carrying secrets.

### 22.3. Auditing denials matters equally

Cross-tenant denials, wrong key purposes, disabled keys, or algorithm downgrade attempts reveal probing or misconfigurations.

Protect audit integrity, retention, and read access; key topology and tenant metadata can themselves be sensitive.

### 22.4. KMS caching and audit completeness

Providers or apps may cache data keys, so KMS Decrypt counts need not match plaintext releases.

Combine application audits, KMS logs, object access logs, and SIEM reconciliation rather than relying on one feed alone.

---

## 23. Pre-Sign/Decrypt entitlements and key inventories

### 23.1. Inventory as the foundation for access decisions

Key records should capture:

```yaml
keyId: kms-immutable-key-24
materialVersion: v4
keyPurpose: BUSINESS_SIGNATURE
algorithm: Ed25519
ownerTenant: tenant-42
environment: prod
allowedOperations:
  - SIGN
  - VERIFY
lifecycleState: ACTIVE
originatorUsageEndsAt: "2027-01-01T00:00:00Z"
owner: payment-security
policyVersion: crypto-key-use-v8
providerRef: hsm-partition-a
```

Conceptual schema only, not a specific KMS API format.

### 23.2. Inventories do not replace provider readbacks

A DB record showing `lifecycleState=ACTIVE` goes stale once an HSM key is disabled. Access decisions need reconciliation against the provider, particularly during rapid state transitions or incidents.

### 23.3. Never store raw keys for “policy evaluation”

Policies evaluate metadata and key references; there is never a valid reason to export private keys from an HSM just to check roles, tenants, or purposes.

### 23.4. Key dependency graphs

One KEK can wrap millions of DEKs:

```text
KEK-v4
   -> DEK-A -> object X version 1
   -> DEK-B -> object Y version 2
   -> DEK-C -> backup Z
```

Holding `UNWRAP` on a KEK carries a massive blast radius. Use inventories to scope recipients/resources and catch abuse.

---

## 24. Policy-as-code: a reviewable example

This is **pseudo-policy**, not syntax for any specific engine:

```yaml
policyId: crypto-operation-access
version: 8
defaultEffect: DENY

rules:
  - id: SIGN-SETTLEMENT
    effect: PERMIT
    action: SIGN
    when:
      subject.workloadRole: settlement-service
      subject.environment: prod
      resource.type: approved-settlement
      resource.status: APPROVED
      subject.tenantEqualsResourceTenant: true
      key.purpose: BUSINESS_SIGNATURE
      key.state: ACTIVE
      key.algorithm: Ed25519
      key.tenantEqualsResourceTenant: true
      message.canonicalDigestApproved: true
    obligations:
      - use-immutable-key-id
      - audit-decision-and-provider-result
      - require-domain-separated-payload

  - id: DECRYPT-INVOICE
    effect: PERMIT
    action: DECRYPT
    when:
      subject.actionGrant: INVOICE_READ
      resource.type: invoice
      subject.tenantEqualsResourceTenant: true
      resource.versionIsAuthorized: true
      key.purpose: KEY_WRAP
      key.lifecycleAllowsDecrypt: true
      key.tenantEqualsResourceTenant: true
    obligations:
      - verify-aead-tag-and-aad
      - release-plaintext-to-authorized-recipient-only
      - audit-decision-and-provider-result

  - id: REVOKED-KEY
    effect: DENY
    when:
      key.lifecycleStateAnyOf:
        - DESTROYED
        - REVOKED
        - COMPROMISED
```

### 24.1. Checks missing from simplified pseudo-policy

Production policies must also cover:

- Authentication and delegated identities.
- Resource ownership/access controls.
- Tenant environment and region boundaries.
- Provider-verified key ID/algorithm/usage states.
- Operation input validation.
- Approvals, quotas, and anti-replay constraints.
- Timeouts and unknown/indeterminate handling.
- Versioning and revocation propagation.
- Auditing and retention.

### 24.2. From policy to enforcement

```text
CI policy lint/test
    -> controlled review/approval
    -> versioned deployment
    -> PDP evaluation
    -> PEP enforcement
    -> provider-side KMS/HSM IAM
    -> audit/reconciliation
```

A YAML file merged into Git does not prove runtime API enforcement. Demand **negative tests and runtime evidence**.

### 24.3. Break-glass policies

Emergency overrides should record:

```text
who approved
scope of key/resource/action
start time/expiry
reason
independent audit
revoke/cleanup
post-incident review
```

Never build `skipAuthorization=true` request flags as a break-glass mechanism.

---

## 25. When should permissions be re-evaluated?

### 25.1. Per request

For sensitive `Sign` or `Decrypt` calls, per-request evaluation is standard; optimize only after risk analysis.

### 25.2. Per batch

When processing thousands of objects for one tenant, checking one object must never implicitly authorize the entire batch.

Authorize batches against an **explicit list of immutable resource IDs/versions** or a proven policy scope, bounded by quotas and expirations. Define revalidation if any object changes owner or version mid-run.

### 25.3. Per stream/session

Long-lived streams may outlive a key or user revocation. Define upfront:

- Terminate streams immediately upon revocation?
- Re-check authorization at chunk boundaries?
- Permit already-started operations to finish?
- Enforce maximum stream durations?
- Can provider-side revocation halt active streams?

No universal rule applies; document **revocation semantics** per risk tier and test them.

### 25.4. Per cryptographic session

HSM sessions retain login state/grants. An **authenticated session** never authorizes arbitrary key objects or actions inside that session. Object attributes and application decisions still apply per operation.

---

## 26. Case study: signing payment messages and decrypting multi-tenant invoices

### 26.1. Context

A SaaS platform operates:

- `Payment Service` using an Ed25519 private key in an HSM to sign settlements.
- `Invoice API` calling KMS to unwrap DEKs and AES-GCM decrypt invoice objects.
- `Identity Gateway` authenticating workloads and end users.
- `Policy Service` issuing business authorization decisions.
- `Key Inventory` storing immutable key IDs, purposes, and states.
- `Audit/SIEM` monitoring decisions and KMS calls.

### 26.2. Settlement signing flow

```mermaid
flowchart TD
    Req["Settlement request"] --> AuthN["Authenticate workload"]
    AuthN --> DB["Load approved settlement version"]
    DB --> ACL["Authorize actor, tenant, amount"]
    ACL --> Key["Resolve dedicated signing key"]
    Key --> Policy{"Key state/purpose/algorithm + approval"}
    Policy -->|"DENY"| Reject["Reject, audit"]
    Policy -->|"PERMIT"| Canon["Canonical domain-separated payload"]
    Canon --> HSM["HSM Sign under restricted IAM"]
    HSM --> Verify["Verify signature when required"]
    Verify --> Store["Record result + audit"]
```

**Never sign arbitrary caller bytes directly.** Assemble signing payloads solely from approved business records.

### 26.3. Invoice decryption flow

```mermaid
flowchart TD
    Req["Invoice read request"] --> AuthN["Authenticate user + workload"]
    AuthN --> AuthZ["Authorize invoice/tenant/version"]
    AuthZ --> Registry["Resolve immutable KEK + wrapped DEK"]
    Registry --> Policy{"Key use decision"}
    Policy -->|"DENY"| Reject["Reject, audit"]
    Policy -->|"PERMIT"| KMS["KMS Unwrap DEK"]
    KMS --> GCM["AES-GCM verify AAD/tag"]
    GCM --> Output["Return plaintext to allowed caller"]
    Output --> Audit["Audit end-to-end read"]
```

### 26.4. Exploitation when resource authz is missing

An attacker holding a tenant A account sends:

```text
GET /invoices/invoice-of-tenant-B
```

If the backend checks only `authenticated=true` and uses a global KMS Decrypt role, tenant B's data leaks. **KMS cryptography cannot fix broken authorization.**

Block this at `AuthZ` and, where feasible, scope IAM/KMS by tenant.

### 26.5. Exploitation when a signing key only checks `SIGN` usage

A compromised workload holds permission to call:

```text
HSM Sign(messageChosenByAttacker)
```

The HSM checks `CKA_SIGN=true` and signs. That proves nothing about Finance approval.

Enforce policies binding resource version, canonical payload, business approval, rate limits, and audits.

### 26.6. When a key is suspended mid-request

Suppose the PDP reads `ACTIVE`, then Security disables the key before the HSM call. Expected outcome:

- HSM/provider enforces suspended/disabled state and denies.
- Application audits crypto outcome `DENIED_BY_PROVIDER`.
- Never retry using another admin credential.
- If the call succeeded just prior to revocation, audit the real outcome without rewriting history.
- Incident response measures revocation latency and in-flight requests.

### 26.7. Illustrative RACI

| Role | Responsibility |
|---|---|
| Application owner | Business resource authz, input binding, PEP placement. |
| Identity team | Workload/user authentication, delegation, session lifecycle. |
| Crypto policy owner | Allowed actions, algorithms, cryptoperiods, approvals. |
| KMS/HSM custodian | Key state/attributes, IAM/grants, provider audits. |
| SRE/platform | Availability, policy cache/revocation, failover, runtime controls. |
| Security operations | Detection, incident response, forensic evidence. |
| Auditor | Assess control coverage, review exceptions; no raw private keys needed. |

---

## 27. Negative tests: proving denials happen before crypto calls

### 27.1. Test matrix

| Test | Scenario | Expected |
|---|---|---|
| `T-AUTH-01` | No authenticated principal. | DENY, **zero KMS calls**. |
| `T-AUTH-02` | Expired token or wrong audience. | AuthN rejects prior to PDP/KMS. |
| `T-TEN-01` | Tenant A requests Decrypt on object B. | DENY, no plaintext returned. |
| `T-RES-01` | Right tenant user lacking object permission. | DENY resource access. |
| `T-KEY-01` | Client injects arbitrary KMS key ID. | Ignored/rejected; trusted registry used. |
| `T-KEY-02` | Resource key mapping mismatches key owner tenant. | DENY. |
| `T-ACT-01` | `VERIFY`-only workload attempts `SIGN`. | DENY prior to provider. |
| `T-PUR-01` | Using an `HMAC` key for AES Decrypt. | DENY usage/algorithm. |
| `T-STATE-01` | Key disabled/compromised. | DENY at PDP/provider. |
| `T-TIME-01` | Originator period expired on new SIGN. | DENY. |
| `T-APP-01` | Settlement lacks Finance approval. | DENY signing. |
| `T-APP-02` | Caller alters payload post-approval. | Reject digest/version mismatch. |
| `T-CTX-01` | Wrong tenant/object AAD context. | AEAD/KMS denies; no plaintext released. |
| `T-ALG-01` | Client requests non-allowlisted algorithm/mode. | DENY. |
| `T-PDP-01` | Policy engine timeout. | INDETERMINATE + fail closed. |
| `T-IAM-01` | PDP permits yet KMS IAM denies. | Halt, audit provider denial; no bypass. |
| `T-TOCTOU-01` | Key/object version mutates post-decision. | Revalidate/conditional reject or provider denial. |
| `T-CACHE-01` | Grant revoked while permit remains cached. | Bounded revocation behavior, no unauthorized calls. |
| `T-QUOTA-01` | Concurrent requests exceed operation cap. | Atomic quota enforcement or deny. |
| `T-AUD-01` | Denied operation. | Reason code audited, **zero raw keys**. |
| `T-DIRECT-01` | Workload attempts direct KMS call bypassing API. | KMS IAM denies/alerts out-of-scope access. |
| `T-ROT-01` | Old key decrypts valid historical object. | Permitted strictly under recipient-use policy. |
| `T-ROT-02` | Old key used for new Encrypt/Sign. | DENY. |

### 27.2. Testing with invocation-counting mocks

In unit tests, use a mock executor counting invocations:

```text
Deny case:
  policyOutcome = DENY
  kmsInvocationCount = 0
```

This verifies the PEP blocks calls upfront rather than merely returning HTTP 403 after KMS already ran.

### 27.3. Integration tests require real provider enforcement

Passing mock tests never proves production IAM key policies work. Test against dedicated KMS/HSM test resources and matching principal scopes—never using production private keys to test export rules.

### 27.4. Failover and negative cases

Test:

- Policy service unavailable.
- Stale registry.
- KMS key disabled mid-request.
- Network retries after timeouts.
- Audit sink outage.
- Expired cached grants.
- Objects moved across tenants.
- Approved signing-batch version changes.
- Partial decrypt / tag verification failures.
- Expiring emergency approvals.

The goal is **zero unauthorized plaintext or signature disclosure** whenever any decision layer fails.

---

## 28. Monitoring, incident response, and post-decision audits

### 28.1. High-value alerts

- Spikes in cross-tenant `DENY` events.
- KMS successes lacking matching application authorization.
- Workload decrypting keys outside its allowlist.
- `Sign` spikes outside approved settlement workflows.
- Wildcard KMS grants or excessively long lifetimes.
- Stale policy caches lingering past revocation.
- Keys `ACTIVE` in inventory yet `DISABLED` at provider.
- Apps falling back to unapproved software crypto.
- Algorithm downgrades or wrong-purpose key usage.
- Audit ingestion drops or missing events.

### 28.2. Distinguishing extraction from misuse

If an unauthorized Sign call hits a non-exportable HSM key, **do not jump to concluding the raw private key was extracted**. It may be unauthorized key usage—still serious, yet distinct.

During triage, distinguish:

```text
key material compromise
unauthorized cryptographic operation
authorization policy bypass
provider/IAM misconfiguration
audit/reporting gap
```

Each drives a different rotation, revocation, or data remediation plan.

### 28.3. Responding to a decryption oracle

1. Lock down the flawed authz endpoint and revoke abused credentials.
2. Preserve application, KMS, and object-access audits.
3. Scope which ciphertexts/resources were decrypted.
4. Determine whether plaintext leaked and where copies spread.
5. Tighten principal–key–resource policies and provider IAM.
6. Consider key rotation if raw material could be exposed; never assume KEK rotation restores confidentiality to already-leaked plaintext.
7. Add negative tests and SIEM correlation rules.

### 28.4. Responding to a signing oracle

1. Halt unauthorized signing; revoke grants and sessions.
2. Gather signed message IDs, key versions, and caller identities.
3. Identify forged signatures/tokens and downstream consumers.
4. Update verifier/trust policies and revoke/replace keys as needed.
5. Reconcile business approvals against HSM Sign audits.
6. Enforce canonical payloads, domain separation, and stricter rate/approval controls.

---

## 29. Common mistakes

| Mistake | Why is it dangerous? | Fix |
|---|---|---|
| Treating KMS IAM `Decrypt` success as user read authorization | KMS lacks full business context. | Enforce app resource authz + provider IAM. |
| Checking only `authenticated=true` | Authenticated users still read others' records. | Evaluate subject–resource–action decisions. |
| Accepting arbitrary key ARNs from clients | Confused deputy / cross-tenant decryption. | Trusted registry/key mappings. |
| Granting `kms:*` across one IAM role for all workloads | Huge blast radius. | Least-privilege roles and scoped grants. |
| Grouping all operations as `USE_KEY` | Fails to separate Sign, Verify, Wrap, Decrypt. | Per-purpose/action allowlists. |
| Checking only `CKA_SIGN=true` | Ignores payload approval rules. | Business approvals and canonical payloads. |
| Signing arbitrary caller-supplied digests | Unbound message semantics. | Server-side canonicalization/input binding. |
| Assuming swapping an alias disables old keys | Grants and legacy refs may persist. | Immutable key IDs/versions and revoke workflows. |
| Changing inventory state without revoking provider grants | Effective access may remain live. | Real-state synchronization and readbacks. |
| Returning `true` on PDP timeout | Fails open during policy outages. | Return `INDETERMINATE` and fail closed. |
| Retrying with admin credentials after KMS denial | Bypasses final security boundary. | Reject and investigate IAM mismatch. |
| Caching permits indefinitely | Revocation never takes effect. | Bounded TTLs/invalidation + provider enforcement. |
| Authorizing resource A then running crypto on version B | TOCTOU race. | Immutable version/conditional bindings. |
| Trusting client-supplied encryption context | Unverified tenant/resource claims. | Server-computed context. |
| Treating AEAD tags as business authorization | Integrity never establishes caller rights. | Authorize prior to unwrap/decrypt. |
| Streaming plaintext before GCM tag verification | Unauthenticated data disclosure. | Verify integrity before release. |
| Rewrapping an exposed DEK and calling it safe | Old raw DEK stays compromised. | Rotate DEKs + re-encrypt. |
| No rate limits on Sign/Decrypt | Enables high-volume abuse and oracles. | Quotas, monitoring, and step-up checks. |
| Merging policy `PERMIT` and KMS `SUCCESS` | Masks which layer succeeded or failed. | Audit decisions and crypto operations distinctly. |
| Relying on unit mock tests without testing real KMS IAM | Provider bypass stays hidden. | Integration and negative tests. |
| Running backends as root/admin “to read any key” | Privilege inflation. | Key-specific workload identities. |
| Logging raw secrets in audits | Leaking keys into SIEM. | Opaque references and allowlisted schemas. |
| Treating merged policy-as-code as live security | PEPs may be bypassed or config drifted. | Runtime enforcement and audit evidence. |
| Deleting KEKs still protecting historical ciphertext | Permanent data loss. | Dependency gates + DR restore testing. |

---

## 30. Production checklist: pre-operation access decisions

### Authentication and authorization

- [ ] Caller/workload identities verified via trusted mechanisms.
- [ ] Delegated end users and executing workloads clearly distinguished.
- [ ] All key operations traverse an unbypassable PEP.
- [ ] Business rights over resource/tenant/version checked pre-crypto.
- [ ] Specific actions (`SIGN`, `DECRYPT`, `WRAP`, ...) explicitly allowlisted.
- [ ] Key IDs resolved from trusted mappings, never arbitrary client inputs.
- [ ] Environment, region, owner, and tenant scope cross-checked.
- [ ] Default-deny policy; timeouts yield `INDETERMINATE` and fail closed.
- [ ] Mandatory approvals/quorums verified valid and properly scoped.

### Key policies and cryptographic modules

- [ ] Key purpose and allowed operations match requested action.
- [ ] Algorithms, modes, and key parameters meet crypto policy.
- [ ] Key state, cryptoperiod, grant expiry, and key version checked.
- [ ] HSM/KMS enforce IAM and key usage independently of app PDPs.
- [ ] Non-exportability enforced inside module, not merely metadata tags.
- [ ] Zero fallbacks to hardcoded/software keys on KMS deny or outage.
- [ ] Grant lifetimes and revocation propagation defined and tested.
- [ ] Quotas/rate limits aligned with key risk.

### Context and data bindings

- [ ] Resource version authorized matches the version processed cryptographically.
- [ ] KMS encryption context / AAD built solely from trusted data.
- [ ] Signing payloads canonical, domain-separated, and business-approved.
- [ ] Decryption withholds plaintext prior to AEAD integrity checks.
- [ ] Key selection never loops through candidate keys on failure.
- [ ] Output recipients/channels authorized to receive plaintext/signatures.
- [ ] Batch/stream/session revocation semantics clearly specified.
- [ ] Policy/decision/DEK caches tightly bounded and audited.

### Auditing and lifecycle

- [ ] Audits log decisions, provider operations, and release outcomes distinctly.
- [ ] Audits capture actor, resource, key ID/version, action, and `policyVersion`.
- [ ] Zero raw DEKs, KEKs, private keys, plaintext, or bearer tokens logged.
- [ ] Inventory maps resources to immutable key versions.
- [ ] Rotations/revocations update PEP/PDP, KMS/HSM grants, and cached capabilities.
- [ ] Historical legacy reads separated from new encryption/signing rights.
- [ ] SIEM alerts fire on out-of-authz KMS usage, cross-tenant attempts, and anomalous Sign traffic.
- [ ] Incident playbooks exist for signing and decryption oracles.
- [ ] Key destruction blocked until dependency, retention, and DR checks pass.

### Testing and evidence

- [ ] Negative deny tests assert **KMS invocation count equals zero**.
- [ ] Cross-tenant, wrong-purpose, expired states, and tampered inputs fail.
- [ ] PDP outages, KMS denials, and state races tested.
- [ ] Direct KMS bypass blocked via IAM/network controls.
- [ ] Policy cache revocation/TTL and multi-node consistency verified.
- [ ] Quota concurrency and retry/idempotency tested.
- [ ] Provider integration tests use dedicated test keys without touching production keys.
- [ ] All `UNKNOWN` states reconciled rather than silently passed.
- [ ] Code/policy reviews verify live enforcement beyond documentation.

---

## 31. Self-check questions

**Question 1.** Why does a backend holding KMS `Decrypt` permission not authorize every user calling that backend to read plaintext?

**Hint:** KMS checks workload privileges, lacking object ACLs/ownership and end-user entitlements.

**Question 2.** Which elements should a policy decision evaluate?

**Hint:** Subject, action, immutable key ID/version, resource, tenant, environment, purpose, key state, context, and approvals.

**Question 3.** Distinguish PEP from PDP.

**Hint:** The PDP evaluates policy; the PEP enforces decisions and prevents denied requests from reaching crypto calls.

**Question 4.** Why must a PDP timeout never default to permit?

**Hint:** Missing proof of authorization must fail closed per policy.

**Question 5.** Do non-exportable keys still carry signing-oracle risks?

**Hint:** Yes. Raw keys stay in the HSM, yet a service with `Sign` access can still sign attacker-chosen messages.

**Question 6.** Does `CKA_SIGN=true` prove a voucher was approved?

**Hint:** No. Key-usage attributes differ from business authorization.

**Question 7.** Why must decryption APIs reject arbitrary client-supplied KMS key IDs?

**Hint:** Prevents confused deputy attacks, key/tenant mismatches, and abuse of broad service credentials.

**Question 8.** Can KMS encryption context replace authorization?

**Hint:** No. It provides cryptographic binding and provider policy conditions; values still require trusted origins.

**Question 9.** Why do `VERIFY` and `SIGN` differ in privilege and risk?

**Hint:** Verify uses public material and trust mappings; Sign creates attestations under private keys requiring content and signer validation.

**Question 10.** A key is retired yet historical ciphertext remains. Should new Encrypt calls be permitted?

**Hint:** Generally no; historical Decrypt may remain allowed separately under lifecycle policy.

**Question 11.** What risks arise if key state changes between authorization and the KMS call?

**Hint:** TOCTOU and revocation latency; mitigate with immutable bindings, provider enforcement, and revalidation.

**Question 12.** Should `canDecrypt=true` be cached indefinitely per user ID?

**Hint:** No. Access depends on resource, key, action, tenant, policy, version, and time.

**Question 13.** Why does a valid AEAD tag not replace business authorization?

**Hint:** Tags authenticate ciphertext/AAD under a key, not whether the caller may read the record.

**Question 14.** When the HSM returns `AccessDenied` after a PDP `PERMIT`, should the app retry with an admin role?

**Hint:** No. Provider denials are an active defense layer; investigate the policy mismatch.

**Question 15.** Why must quota consumption be atomic across concurrent signing workers?

**Hint:** Non-atomic read-then-write races let concurrent callers exceed caps.

**Question 16.** If signing approval binds digest A, may the service sign digest B under the same resource ID?

**Hint:** No; policy must bind the exact canonical payload and version.

**Question 17.** Can KMS audits count every object decryption when apps cache DEKs?

**Hint:** No. Pair with application- and object-level auditing.

**Question 18.** Does rewrapping a leaked DEK under a new KEK restore confidentiality?

**Hint:** No. The old DEK remains exposed; generate a fresh DEK and re-encrypt as risk dictates.

**Question 19.** Should someone holding `Sign` permission automatically receive `ScheduleKeyDeletion`?

**Hint:** No by default; key administration belongs to separate roles and approvals.

**Question 20.** How can you verify denials occur *before* cryptographic operations?

**Hint:** Run negative tests with counting mocks/providers verifying invocation count equals 0, not solely checking HTTP status codes.

**Question 21.** Must an old public key always be deleted immediately after rotation?

**Hint:** Not necessarily, as verifying archived signatures may still be required under trust/retention policy; halting new signing differs from halting verification.

**Question 22.** Does merging policy-as-code guarantee a system is secure?

**Hint:** No. Unbypassable runtime enforcement, integration tests, and audit evidence are still required.

---

## 32. Summary

**Access decisions before cryptographic operations** serve as the checkpoint preventing strong cryptographic keys from being exercised by **the wrong actor, for the wrong purpose, on the wrong resource, or at the wrong time**.

Key points to remember:

1. **Authentication and authorization differ:** knowing who called never proves what they may do.
2. **Decisions bind subject–action–key–resource–context**, never broad generic roles alone.
3. **Default deny:** reject when trusted inputs are missing or PDPs fail; never fail open.
4. **PEPs must be unbypassable**, including across background jobs and direct KMS APIs.
5. **Application business authz and KMS/HSM IAM/attributes complement each other**; neither wholly replaces the other.
6. **Non-exportable keys can still be abused via Sign/Decrypt** if grants or inputs go unchecked.
7. **Key purpose, lifecycle, cryptoperiod, algorithm, and immutable versions** must be checked per action.
8. **AAD/encryption context binds data**, yet never determines user entitlements.
9. **TOCTOU, caching, retries, quotas, and revocation propagation** are critical runtime concerns.
10. **Audit decisions and cryptographic outcomes separately**, never logging raw secrets.
11. **Rotations and revocations must reach enforcement layers**, including KMS/HSM grants and cached capabilities.
12. **Negative tests must prove zero crypto calls occur on DENY**, not merely return error codes.

Secure architecture never stops at asking **“Is the key stored in an HSM?”**—it must demonstrate:

> **At the moment of execution, an authenticated principal is authorized to use that exact key version, for that exact operation, on that resource and context; if any mandatory check fails, no cryptographic operation occurs.**

### Foundational references

- **NIST SP 800-57 Part 1**, *Recommendation for Key Management* — key usage, lifecycle, cryptoperiods, key protection, and authorization.
- **NIST SP 800-130**, *A Framework for Designing Key Management Systems* — governance, key-usage policies, and KMS architecture.
- **NIST SP 800-53 Rev. 5**, *Security and Privacy Controls for Information Systems and Organizations* — Access Control, Identification & Authentication, Audit, and System Integrity.
- **NIST SP 800-162**, *Guide to Attribute Based Access Control (ABAC) Definition and Considerations* — modeling subject–resource–action–environment attributes.
- **FIPS 140-3**, *Security Requirements for Cryptographic Modules* — roles, services, security boundaries, and key protection.
- **PKCS #11 (Cryptoki) specification** — key object usage attributes, session permissions, Sign/Decrypt/Wrap/Unwrap.
- **RFC 8446**, *The Transport Layer Security (TLS) Protocol Version 1.3* — authenticated key establishment and key usage.
- **Java SE 17 Security/JCA/JCE documentation** — APIs and provider behavior when using keys in Java.
- **OWASP Authorization Cheat Sheet** — least privilege, deny by default, and per-request checks.
- **OWASP Key Management Cheat Sheet** — key usage, IAM, rotation, access controls, and auditing.
- **OWASP Cryptographic Storage Cheat Sheet** — authenticated encryption, DEK/KEK, and secret handling.
- **OWASP Logging Cheat Sheet** — security events, prohibited log contents, and audit protection.
