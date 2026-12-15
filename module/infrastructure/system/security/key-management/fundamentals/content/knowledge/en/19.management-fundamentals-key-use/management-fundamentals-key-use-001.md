# Key usage restriction

## 1. What is key usage restriction?

**Key usage restriction** is the practice of defining and enforcing **which key is permitted to perform which operation, by which identity, within which data/context scope, at which time, and under which conditions**.

A cryptographic key is not a "universal password." A **private signing key** should only be used for signing in accordance with its approved purpose; a **public verification key** serves signature verification; a **KEK** protects a DEK via Wrap/Unwrap; a **DEK** encrypts content; an **HMAC key** generates/verifies MACs; and a **private KEM key** performs decapsulation per protocol. Using the right algorithm with the **wrong purpose, wrong principal, or wrong tenant** can still cause severe incidents.

For example: an invoicing system has a KEK in KMS. If `invoice-writer` only needs **Wrap/GenerateDataKey**, granting it `Decrypt/Unwrap` across all historical data widens the blast radius if the service is compromised. Similarly, a private signing key may reside in a non-exportable HSM, yet an account holding `Sign` permission can still request unauthorized message signing. **Non-exportable does not mean key operations cannot be abused.**

This lesson belongs to the **Key use** chapter of the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module, connecting directly to the key lifecycle from **generation, provisioning, storage, usage, and rotation to revocation and destruction**, alongside symmetric/asymmetric cryptography, digital signatures, KMS/HSM, **envelope encryption**, IAM, and auditing. Key usage restriction is the protection layer at **time of use**, complementing secure key generation and storage.

### 1.1. Learning objectives

After this lesson, you can:

1. Distinguish **key purpose, allowed operation, principal authorization, data authorization, cryptoperiod, and key state**.
2. Identify appropriate operations for **DEK, KEK, AES-GCM, HMAC, signing keys, KEM/DH keys, and public keys**.
3. Design policies enforcing **deny by default**, least privilege, and separation of duties across service, tenant, environment, and validity period.
4. Understand the limits of **IAM/key policy/KMS grants, HSM key attributes, X.509 KeyUsage/EKU, and JWK `use`/`key_ops`**.
5. Distinguish **originator use period** from **recipient use period** during rotation, legacy decryption, and signature verification.
6. Bind operations to **key ID/version, purpose, encryption context/AAD, and business data**.
7. Recognize risks such as **confused deputy, cross-tenant decrypt, signing oracle, MAC forgery, exported secrets, and API abuse**.
8. Build a **Java 17** example with a deny-by-default policy and AES-GCM to simulate ACTIVE/DECRYPT_ONLY key states.
9. Establish a **testing matrix**, audit events, operational metrics, and an incident runbook for overly broad permissions.
10. Organize rotation, revocation, key compromise response, backup/DR, and destruction without losing the ability to read data that must be retained.

## 2. The essence of key usage restriction: five questions

Before every key operation, the system must be able to answer:

| Question | Example | Primary enforcement layer |
| --- | --- | --- |
| **What is this key used for?** | `invoice-kek` is only for wrapping DEKs, not signing JWTs | Crypto policy, key metadata, HSM/KMS key usage attributes |
| **Which operation is permitted?** | Writer `Wrap`, reader `Unwrap`; verifier `Verify`, issuer `Sign` | KMS/HSM operation policy, IAM grants, crypto adapter |
| **Who is permitted to call?** | Workload `invoice-reader` with an authenticated principal | IAM, mTLS/workload identity, service authorization |
| **On which data and scope?** | Only tenant A, authorized invoices, production environment | Business authorization, tenant mapping, AAD/context |
| **When and in what state?** | v3 is retired: legacy Unwrap allowed, no new Wrap | Key lifecycle policy, key state, cryptoperiod, approval |

A scenario may satisfy the first four questions and still fail the last: for example, **encrypting with a key whose period for creating new ciphertexts has expired**. Conversely, if a key is ACTIVE and the operation is valid, but the principal is unauthorized, the request must still be denied.

### 2.1. A secure decision requires combining multiple conditions

```text
ALLOW(key operation) only when:

  authenticated principal
  AND principal authorized for operation
  AND exact key/version approved
  AND key purpose/algorithm match
  AND key state and time permit usage
  AND environment/tenant/object access allowed
  AND context/AAD/wrapping policy satisfied
  AND required approvals/limits are satisfied

If any mandatory condition is missing or cannot be verified:
  DENY or DEFER per policy; never infer ALLOW.
```

**The default policy should be to grant no permission.** Do not default to `allow=true` when metadata fields are empty, an owner is missing, or KMS returns an error and the system falls back to a local key.

### 2.2. Authentication differs from authorization

- **Authentication:** knowing whether the caller is `invoice-writer` or `invoice-reader` via trusted workload identity/mTLS/tokens.
- **Authorization:** what that caller **is permitted to do** with which key and which object/tenant.
- **Cryptographic enforcement:** key metadata, provider/HSM attributes, and algorithms **disallow use** of the wrong key type or wrong operation when supported.
- **Data authorization:** whether the user/business principal has permission to view the invoice; KMS `Decrypt success` **does not prove** this.

A valid TLS/mTLS certificate only authenticates the peer per configuration; it does not grant permission to decrypt all business data.

## 3. Taxonomy: do not use every key for every operation

Common operations include:

| Operation | Purpose | Typical key material | Key conditions |
| --- | --- | --- | --- |
| **Encrypt** | Encrypt content | AES DEK | Correct AEAD suite, nonce uniqueness, data authorization |
| **Decrypt** | Decrypt and authenticate ciphertext | Same AES DEK | Valid tag/AAD, correct object/tenant/version |
| **Wrap/EncryptKey** | Protect another key | KEK/wrapping key | Scheme, integrity, recipient/context binding |
| **Unwrap/DecryptKey** | Recover DEK from wrapped form | KEK and exact key ref | IAM, retention, no out-of-purpose key export |
| **Sign** | Sign message/token | Private signing key | Key purpose, permitted signing content, approval/rate limit |
| **Verify** | Verify signature | Public verification key | Trust store/JWKS/PKI and claims policy |
| **GenerateMac** | Generate MAC | HMAC/CMAC secret | Shared-secret custody, message policy |
| **VerifyMac** | Verify MAC | Same MAC secret or HSM capability | Do not infer "verify-only" if raw bytes are present |
| **DeriveKey** | Derive subkeys | Master/IKM/DH shared secret | Standard KDF, context/domain separation, scope |
| **Encapsulate** | Create shared secret + KEM ciphertext | Public encapsulation key | Public-key authenticity, protocol binding |
| **Decapsulate** | Recover shared secret from KEM ciphertext | Private decapsulation key | IAM, error handling/oracle resistance |
| **Import/Export** | Move material across a trust boundary | Key material/wrapped package | Custody, approval, provenance, audit |
| **Rotate/Disable/Destroy** | Lifecycle management | Key reference/metadata | Separation of duties, dependencies, retention |

**Note:** names like `Wrap`, `GenerateMac`, or `Decapsulate` are business-level descriptions. Actual API names and permissions vary by provider, key type, and SDK. Do not assume every cloud KMS supports all operations on the same key object.

### 3.1. Choose the right algorithm before choosing the operation

- **AES-GCM** is authenticated symmetric encryption, not a digital signature.
- **HMAC-SHA256** generates a MAC using a shared secret; there is no public verification key.
- **Ed25519** is a digital signature algorithm, not an ECDH key pair for encrypting data.
- **X25519/ECDH** is for establishing a shared secret, not directly a digital signature.
- **KEM** establishes a shared secret via encapsulation/decapsulation; data still requires an appropriate KDF/AEAD.
- **HKDF** derives subkeys from high-entropy input, not password hashing in place of Argon2id/PBKDF2.
- **RSA-OAEP** is for encryption/key transport per protocol; **RSA-PSS** is for signatures—do not swap their purposes arbitrarily.

An API call executing successfully is not sufficient proof that the operation is **permitted by design**.

## 4. Key purpose separation and the one-key-one-purpose principle

**Key purpose separation** means avoiding using the same key material for independent functions without explicit protocol analysis and policy approval.

Example:

```text
Wrong:
  secretK = 32 bytes
  AES-GCM encrypt with secretK
  HMAC-SHA256 with secretK
  password reset token = hex(secretK)
  use secretK to derive another key by ad-hoc hashing

Following common safe patterns:
  DEK_AES    <- CSPRNG/KMS or approved KDF context "invoice/aead/v1"
  HMAC_KEY   <- CSPRNG/KMS or approved KDF context "webhook/mac/v1"
  TOKEN_KEY  <- CSPRNG/KMS or approved KDF context "token/v1"
  KEK        <- managed KMS/HSM, restricted to wrapping purpose
```

### 4.1. Why is reuse dangerous?

When a single key serves multiple purposes, a compromise in one interface can affect other interfaces:

- A service that only needs to generate HMACs is given a raw AES DEK.
- A bug in a signing API allows signing data that another system accepts as an authorization token.
- A KEK can be used directly to encrypt large payloads, breaking DEK management boundaries.
- Monitoring cannot distinguish purposes, making it difficult to determine blast radius upon key compromise.

Not every reuse is mathematically insecure in every protocol. However, **purposes should be separated by default**, and reuse should only be allowed when a design has been explicitly analyzed and approved.

### 4.2. KDFs can separate domains when properly designed

If a system has a high-entropy master secret, **HKDF** can be used with independent `info`/domain separation values:

```text
High-entropy master secret
           |
           v
    HKDF approved suite
       /       \
  info=enc/v1  info=mac/v1
      |            |
  AEAD key      HMAC key
```

Subkeys can be used independently under the KDF's security proof and appropriate assumptions. However, **master key compromise can affect all derived keys**, so `DeriveKey` permissions must be controlled and the master secret must not be exported unnecessarily.

## 5. Four policy layers that must be enforced together

```mermaid
flowchart TD
    A["Authenticated caller/request"] --> B["Business authorization: tenant/object/data"]
    B --> C["Key registry: purpose, algorithm, version, state"]
    C --> D["IAM/key policy: principal + operation + context"]
    D --> E["KMS/HSM enforcement: key type/attributes"]
    E --> F["AEAD/Signature/MAC/KEM operation"]
    F --> G["Audit + usage limits + metrics"]
    X["Fail closed if conditions are missing"] -.-> B
    X -.-> C
    X -.-> D
```

### 5.1. Layer 1 — Business controls

The business service must determine:

- Does the caller have permission to **read/write/sign** the specific object?
- Which **tenant** and classification does the object belong to?
- Is the action within a valid workflow (e.g., signing only an approved manifest)?
- Are approvals, quotas, rate limits, or time restrictions required?

KMS typically has no visibility into these business rules. Therefore, a principal with `Decrypt` permission must not automatically return all plaintext to users.

### 5.2. Layer 2 — Trusted key registry

The registry holds metadata: **key ID/version, owner, environment, purpose, algorithm, state, consumers, and cryptoperiod**. Callers must not pass an arbitrary KMS URI for a crypto broker to invoke.

A reliable registry must:

- Be modified only through authorized, audited, and reviewed workflows.
- Maintain **exact key/version mapping** for historical data.
- Never store raw KEKs/private keys merely for lookup convenience.
- Distinguish keys **active for new use** from keys for **legacy decrypt/verify**.
- Reconcile key metadata with provider Describe/attributes and inventory.
- Support dependency inventorying to determine which versions can be retired/destroyed.

### 5.3. Layer 3 — IAM/key policy/grants

IAM or key policies check whether a principal has permission to call an **operation on the actual resource**. Policies must restrict by environment, service, region, and provider-supported context; time-bound approvals and conditional grants can be added.

**Note on evaluation semantics:** an identity policy **ALLOW** does not guarantee a request is accepted if the resource/key policy has a DENY, and vice versa; semantics depend on the provider. Do not describe every vendor's IAM model as a fixed OR/AND operation.

### 5.4. Layer 4 — HSM/KMS key attributes

Some HSMs support object-level key attributes/usage flags, for example:

- Key is restricted to `Encrypt` or `Decrypt`.
- Private key is restricted to `Sign` or `Unwrap`.
- `extractable=false` or equivalent property.
- Key created inside a specific token/partition.

These attributes **can establish a harder boundary** than application logic, though they depend on the algorithm, provider, token, and key lifecycle. **Do not assume a flag shown in a UI is enforced by the cryptographic module**; verify via actual API testing and product documentation.

### 5.5. Do not grant key usage by handing out raw bytes

If an application holds **raw HMAC/AES key bytes**, you cannot effectively enforce a "Verify-only" policy at the provider layer for those bytes: the caller can compute MACs or decrypt directly using a local library.

To enforce operation restrictions:

1. **Do not distribute raw material** whenever possible.
2. Grant only a **cryptographic capability** via KMS/HSM/crypto broker.
3. Set operation permissions at the provider layer and bind purpose/identity.
4. Separate administrative permissions from usage permissions, and audit invocations.

A secret manager governs the distribution of raw secrets, but **does not enforce operation restrictions once the bytes have been retrieved**.

## 6. Restricting key usage by user, workload, and role

### 6.1. Use workload identity instead of shared credentials

Production systems should distinguish principals:

| Principal | Legitimate need | Should not have by default |
| --- | --- | --- |
| `invoice-writer` | Generate DEKs or Wrap/Encrypt for new data | Unwrap/Decrypt all historical invoices |
| `invoice-reader` | Unwrap/Decrypt authorized objects | CreateKey, Rotate, Destroy, or Sign JWT |
| `auth-issuer` | Sign with a specific signing key | Export private key, arbitrarily modify JWKS trust |
| `jwt-verifier` | Verify with a trusted public key | Private Sign |
| `webhook-producer` | GenerateMac for valid messages | Export HMAC secret, use MAC key for AES |
| `webhook-consumer` | VerifyMac; if holding raw secret, manage risk | Key administration, disabling audit |
| `backup-restore` | Legacy Unwrap/Decrypt in DR workflows | Unrestricted standing production permissions |
| `key-administrator` | Provision/Rotate/Disable per approval | Unilaterally decrypt all data or destroy without controls |
| `security-auditor` | List/Describe/read audit evidence | Encrypt/Decrypt/Sign/Destroy or view raw secrets |
| `incident-responder` | Isolate/manage under break-glass | Arbitrarily bypass approvals, retention, or logging |

A shared `crypto-admin` account that modifies policies, decrypts payloads, and deletes logs prevents an organization from detecting key abuse and establishing accountability.

### 6.2. Role-based and attribute-based restrictions

**RBAC** restricts by role: `invoice-writer` has `Encrypt`. **ABAC**/attribute-based policies can evaluate additional attributes:

- `environment=prod`;
- `tenantId=tenant-01`;
- `keyPurpose=invoice-payload`;
- `dataClassification=confidential`;
- `region=approved-region`;
- `requestTime` within a maintenance window;
- signed/verified `approvalRef`;
- `deviceTrust` or endpoint constraints when required by the system.

**A role name is not the source of truth.** Attributes must come from a trusted identity provider and domain registry; never trust caller-supplied headers like `X-Role`, `tenant`, or `userId`.

### 6.3. Least privilege and time-bound access

Sensitive permissions such as `Decrypt, Unwrap, Sign, Export, ScheduleDestroy` should:

- Be scoped to exact key resources/versions when feasible.
- Have time bounds/grant expiration for non-routine tasks.
- Record an approver distinct from the requester/executor.
- Enforce API/cost/rate limits to mitigate abuse.
- Be revoked when a service is decommissioned, a principal is compromised, or a project ends.
- Include verification of effective grants, not just a role documentation table.

## 7. Restrictions by key state and time

Key usage restriction is part of the **key lifecycle**. A key may still exist while **no longer permitted for new operations**.

| Policy state | New Encrypt/Wrap/Sign | Historical Decrypt/Unwrap/Verify | Administrative behavior |
| --- | --- | --- | --- |
| **Created/Pending approval** | No | No, except authorized tests | Awaiting approval and activation |
| **Active** | Yes, if permitted | Yes, if permitted | Monitor usage/version |
| **Decrypt-only/recipient-use** | **No** | Yes, within permitted window | Support legacy data |
| **Disabled/Suspended** | No | Typically no via API | May investigate/recover per policy |
| **Revoked trust/compromised** | No | Separate decision by key type, data, and trust | Incident workflow |
| **Pending destruction** | No | Per provider policy; usually blocked | Check dependencies/retention |
| **Destroyed** | No | No, if material is truly destroyed | Retain necessary audit metadata |

**This is an illustrative business state machine.** A provider may only offer `Enabled/Disabled/PendingDeletion` without a native `Decrypt-only` state. In that case, **originator/recipient policy must be enforced at IAM/broker**; do not attach a dummy flag to a key assuming the HSM understands it automatically.

### 7.1. Originator-usage period vs. recipient-usage period

- **Originator use:** the period during which a key is permitted to **create new data/signatures/MACs**.
- **Recipient use:** the period during which a key or public verification material is still needed to **read/verify historical data**.

These two periods can differ. For KEK v3:

```text
2026-01             2026-07                 2027-07
   |--------------------|------------------------|
   KEK v3 new Wrap      Retire v3                Retention ends
   & valid Unwrap       Historical Unwrap only   Consider destroying v3
   ^                    ^
   originator end       recipient may continue
```

Do not continue **new Wraps** with v3 after policy retires it from new use simply because v3 is still needed to Unwrap backups. Separate the two operations in both policy documentation and enforcement.

### 7.2. Old signing keys and Verify permissions

When a private signing key is retired:

- The issuer must stop **new Signing** with the old private key.
- Verifiers may still need the old public key to **verify historical signatures** depending on trust, expiry, and validation policy.
- If the private key is compromised, **the math of old signatures does not change**, though signature acceptance policy may change.
- For JWT/JWS, account for **JWKS rollout, issuer/audience, expiry, revocation, and caching**; do not merely delete the private key on the issuer.

### 7.3. Key expiration does not mean all data has expired

A key may pass its **cryptoperiod for new Encryption** while records under **data retention** still must be read. Before destruction, inventory **live data, archives, backups, queues, external consumers, and legal holds**, not just `lastUsedAt`.

## 8. Restrictions by algorithm and cryptographic parameters

A key may only be used with its appropriate algorithm/suite:

| Key type | Operations to consider | Risks when misused |
| --- | --- | --- |
| AES DEK | AEAD Encrypt/Decrypt, e.g., AES-GCM | ECB, nonce reuse, unauthenticated AAD |
| AES KEK | Key Wrap/Unwrap per AES-KW/KWP or provider scheme | Direct use to encrypt payloads out of purpose |
| HMAC-SHA256 secret | Generate/Verify HMAC | Mixing with AES or authenticating cross-domain messages |
| Ed25519 private key | Sign | Extracting raw private key or arbitrary use as ECDH/KEM key |
| Ed25519 public key | Verify from a trusted source | Trusting a public key chosen by token/untrusted sender |
| RSA private key | RSA-PSS Sign or RSA-OAEP Decrypt per **key purpose/policy** | Using the same key across incompatible protocols |
| X25519 private key | ECDH/derive per protocol | Using as Ed25519 Sign |
| KEM private key | Decapsulate per parameter set | Out-of-scope decapsulation secret use / poor error handling |
| HKDF source/master | Derive subkeys per approved context | Arbitrary derivation leaking cross-app/tenant relationships |

### 8.1. Do not select mode/padding from untrusted requests

If an API accepts a client-supplied `algorithm` field and runs whatever cipher is supported, an attacker can force weak modes or algorithm confusion.

Enforce a **server-side allowlist**:

- Algorithm family and parameters are within policy.
- Key type is confirmed by the provider.
- Ciphertext envelope has a known format version and algorithm suite.
- The parser rejects unknown critical fields and algorithm downgrades.
- Never fall back from AEAD to CBC/ECB or "decrypt without tag" for compatibility.

### 8.2. AES-GCM: nonce restriction is part of key usage

An AES-GCM key must never be used with **a repeated nonce under the same key**. Therefore, key usage policy must govern:

- Nonce strategy (counter/partitioned counter or random with proper usage bounds).
- Number of `Encrypt` calls under the same key and multi-instance coordination.
- Key/nonce state across restarts, clones, rollbacks, and backups.
- AAD schema and key/tenant/context binding.
- Blocking new Encrypts before approaching usage limits.

**A CSPRNG does not guarantee zero nonce collisions** when using random 96-bit nonces at large scale. Invocation limits and rotation policies remain necessary.

### 8.3. Quotas are not just for cost control

Rate limits and usage quotas on **Decrypt/Sign/Unwrap** reduce the blast radius of a compromised principal. However, limits must fit the workload; a legitimate DR restore may require a high volume of Unwraps under an approved, time-bound exception.

Do not rely on quotas as the sole control: an attacker can cause major damage with a small number of calls.

## 9. How do KMS/HSM enforce key usage?

### 9.1. KMS key purpose/operations

Cloud KMS services typically distinguish key types and supported operations. For instance, a signing key cannot turn into a symmetric decryption key merely by changing an alias. However, the granularity of operation permissions, key versions, and context varies by provider.

Engineers and auditors should verify:

1. Actual **key spec/algorithm/key origin** at the provider.
2. Effective **policies/grants** and the identity being used.
3. **Operation APIs** supported by the provider for that key type.
4. Key **state** and behavior for old versions.
5. Whether **provider encryption context/AAD** applies to that operation.
6. **Non-exportability** and how data-key APIs may return raw DEKs.
7. Whether **logging/metrics** cover the operation and principal.

### 9.2. HSM/PKCS#11 usage attributes

In PKCS#11 HSMs, attributes such as `CKA_ENCRYPT`, `CKA_DECRYPT`, `CKA_SIGN`, `CKA_VERIFY`, `CKA_WRAP`, `CKA_UNWRAP`, `CKA_DERIVE`, or `CKA_EXTRACTABLE` restrict object capabilities.

**Key considerations:**

- Not every algorithm/implementation permits every attribute combination.
- Attributes are enforced by the token/module; application policies outside the HSM still require IAM.
- `CKA_EXTRACTABLE=false` prevents material extraction via standard APIs, **but does not stop `Sign` abuse** if a principal is authorized.
- Do not confuse key attributes with X.509 certificate KeyUsage or JWT metadata `key_ops`.
- Review device documentation, version, allowed mechanisms, and actual enforcement; do not rely solely on configuration screenshots.

### 9.3. KMS does not inherently know object-level authorization

`KMS Decrypt(success)` means the provider allowed the API call per its contract and parameters; **it does not prove** the end user is authorized to view the invoice. If a crypto broker holds broad Decrypt permissions, business authorization must be checked **before calling KMS** and before returning plaintext.

### 9.4. Key versions and managed rotation

Some providers rotate backing material **inside a single logical KMS key**, keeping the logical key ID stable and automatically selecting older material when decrypting ciphertext blobs. In such cases:

- Do not invent an internal `keyVersion=v3` that the provider does not expose.
- Key usage restrictions may apply at the **logical resource and operation** level rather than every internal version.
- If the application manages **multiple separate key resources/versions**, maintain exact mappings.
- Retain ciphertext/wrapped DEKs in the provider's format to support legacy decrypt/restore.

## 10. IAM and separation of duties for key usage

**Separation of duties (SoD)** prevents one person from having the power to create, approve, use, and erase traces of a key.

| Task | Appropriate person/software | Conflict to control |
| --- | --- | --- |
| Propose key/purpose | Data/service owner | Must not grant themselves unlimited admin rights |
| Approve CreateKey/rotation | Key owner + security governance | Creator must not self-approve sensitive keys |
| Provision key | Key custodian/automation | Must not grant themselves Decrypt on all data |
| Wrap/Encrypt | Writer identity | Does not need Unwrap on all archives |
| Unwrap/Decrypt | Reader identity after data auth | Must not modify key policy |
| Sign | Issuer/signing service | Must not unilaterally alter trust/verifier policy |
| Manage IAM grants | IAM administrator via workflow | Must not grant themselves Sign/Decrypt and delete logs |
| Schedule/Destroy | Authorized operator under dual control | Must not be sole requester and sole approver |
| Audit | Independent auditor | Does not need raw keys or destructive capability |

### 10.1. Break-glass is an exceptional privilege, not a shortcut

An emergency may require `Decrypt` or `Disable` beyond routine permissions. Yet break-glass access should still:

- Require strong identity verification.
- Be bound by purpose, target key, time limit, and appropriate approval.
- Emit events/alerts even when normal workflows are disrupted.
- Undergo post-incident review and grant revocation.
- Never disable auditing or place a raw master key in a shared configuration file.

### 10.2. Dual control is not two accounts

If both approvers are controlled by the same individual, merely counting two account IDs does not achieve dual control. Organizations must verify **individual identity, role, delegation authority, target, and approval timing**.

## 11. Key usage restriction in envelope encryption

**Envelope encryption** separates:

- **DEK:** encrypts data using AEAD.
- **KEK:** wraps the DEK; typically kept inside KMS/HSM.
- **Wrapped DEK:** stored alongside the ciphertext.
- **Key ID/version:** routes to the correct KEK across generations.
- **AAD/encryption context:** binds ciphertext and wrapped DEK to metadata, tenant, object, or purpose.

```mermaid
sequenceDiagram
    participant W as Invoice writer
    participant R as Trusted key registry
    participant K as KMS/HSM
    participant S as Storage
    participant D as Invoice reader
    W->>R: Resolve approved KEK for invoice Wrap
    R-->>W: Key ref + allowed operation
    W->>K: GenerateDataKey/Wrap with principal + context
    K-->>W: Wrapped DEK + temporary DEK per API
    W->>W: AES-GCM encrypt with fresh nonce and AAD
    W->>S: Store ciphertext, nonce/tag, wrapped DEK, ref/version
    D->>D: Authorize authenticated caller for invoice
    D->>S: Load exact envelope
    S-->>D: Ciphertext + envelope metadata
    D->>K: Unwrap/Decrypt with allowed reader principal/context
    K-->>D: DEK or provider-specific result
    D->>D: AEAD verify/decrypt; return only authorized data
```

### 11.1. Writers and readers do not need the same KMS grants

One pattern:

| Identity | `GenerateDataKey/Wrap` | `Unwrap/DecryptKey` | `ScheduleDestroy` |
| --- | --- | --- | --- |
| `invoice-writer` | ALLOW for exact KEK/purpose | DENY | DENY |
| `invoice-reader` | DENY | ALLOW per tenant/object policy | DENY |
| `backup-restore` | DENY routinely | CONDITIONAL/JIT during DR | DENY |
| `key-admin` | Per provisioning policy | DENY unless tasked | CONDITIONAL + approvals |

**Provider adjustment:** some `GenerateDataKey` APIs require different permissions/conditions than `Encrypt/Wrap` and return a plaintext DEK. Do not apply a conceptual table verbatim as IAM JSON across all clouds.

### 11.2. Context/AAD binds usage; it does not replace authorization

Example metadata:

```yaml
formatVersion: 2
contentAlgorithm: AES-256-GCM
kekReference: billing/prod/invoice-kek
kekVersion: v4
tenantId: tenant-01
objectId: INV-0042
aadSchema: invoice-payload-v2
wrappedDek: "<opaque-encrypted-dek>"
nonce: "<base64url-nonce>"
ciphertextAndTag: "<base64url-output>"
```

Stored `tenantId/objectId` payloads can be tampered with by an attacker. The backend must obtain ownership/tenant from **authenticated domain context**, compare against metadata, and then construct canonical AAD.

If a KEK rewrap changes `kekVersion` while `kekVersion` is already inside **payload AAD**, you must update authentication/tags/payloads accordingly rather than merely swapping the wrapped DEK and version field. You can design a stable payload AAD and a separate wrapping AAD for fast rewraps, provided you **independently authenticate the wrapping header/key reference**.

### 11.3. Do not use `Decrypt` as an oracle or for key enumeration

A crypto broker must not try all KEKs sequentially, or reveal to callers:

```text
"Key X exists, key Y does not, key Z is disabled"
```

unless that metadata is authorized for viewing. Instead, use **exact trusted key references**, safe error handling, rate limits, and internal auditing with request IDs. Never let clients pick a KMS URI or provider account via untrusted headers.

## 12. Signing key restriction: digital signatures, JWT, and X.509

### 12.1. `Sign` is a high-risk capability

A non-exportable private signing key can still be abused if a caller is permitted to `Sign` arbitrary byte sequences.

A signing service should restrict:

- **Message type:** JWT access token, release manifest, firmware digest, or document approval?
- **Issuer/audience/tenant:** which claims and subjects may be signed?
- **TTL/expiry:** is the JWT lifetime within policy?
- **Key ID/algorithm:** exact signing key, algorithm allowlist, no `alg=none`.
- **Requester identity:** is the calling service authorized?
- **Rate/approval:** does a transaction or firmware release require two-person approval or a signed build manifest?
- **Audit:** subject/reference, signing request ID, key/version, and result—never log the private key.

### 12.2. Public Verify differs from private Sign

```mermaid
flowchart LR
    I["Issuer identity + policy"] --> S["HSM/KMS private Sign"]
    S --> T["Signed JWT/document"]
    T --> V["Verifier"]
    P["Trusted JWKS/PKI public key"] --> V
    V --> C["Signature + claims/trust checks"]
    E["No private-key access for verifier"] -.-> V
```

Routine verifiers **only need the public verification key**. Use `kid` as a key-selection hint bound to a **trusted issuer/JWKS/PKI**; do not fetch arbitrary `jku`/`x5u` URLs specified in a token without policy controls.

### 12.3. X.509 KeyUsage and ExtendedKeyUsage

An X.509 certificate can carry **KeyUsage** and **ExtendedKeyUsage (EKU)** fields specifying the key/certificate's intended purpose:

- KeyUsage includes bits such as `digitalSignature`, `keyEncipherment`, `keyAgreement`, `keyCertSign`, and `cRLSign`.
- EKU specifies contexts such as **TLS server authentication** or **client authentication** within corresponding profiles.
- CA/PKI policy determines how certificate constraints are checked and interpreted.

**Do not treat this as a firewall around the private key.** X.509 KeyUsage/EKU takes effect only when **the verifier or protocol actually validates the certificate and purpose**. Someone holding the raw private key can still attempt to use it outside the certificate profile elsewhere. Therefore, supplement it with **private key custody and HSM/IAM operation restrictions**.

### 12.4. JWT/JWK `use` and `key_ops`

In JSON Web Key metadata, fields may declare:

```json
{
  "kty": "OKP",
  "crv": "Ed25519",
  "kid": "issuer-2026-v4",
  "use": "sig",
  "key_ops": ["verify"],
  "x": "<public-key-coordinate>"
}
```

This is an example of a **public JWK**; `x` is a placeholder. `use` and `key_ops` convey **intended usage**, not **automatic enforcement on private material**. Consumers must validate issuer, algorithm, key type, key provenance, purpose, and compatibility constraints per standard/profile.

Do not attach `key_ops: ["verify"]` to a raw private key and claim it cannot Sign if the material has been distributed to callers.

### 12.5. Retiring a signing key while maintaining historical trust

Public verification keys and signature/PKI/timestamp evidence may be retained longer than the private key's new-signing period. For key compromise, review revocation and trust policy; **destroying a private key does not mathematically invalidate prior signatures**.

## 13. HMAC/MAC restriction: "Verify-only" has limits

**HMAC** uses the same shared secret to generate and verify tags. If two services hold the raw HMAC secret, both can **GenerateMac**, even if one application only implements a `verify()` method.

| Model | True separation of Generate/Verify? | Considerations |
| --- | --- | --- |
| Raw HMAC bytes on producer and consumer | **No at the material level** | Both sides possess tag-generation capability |
| Secret manager returns raw HMAC key | No, once the app receives the bytes | IAM only controls secret retrieval |
| Non-exportable HSM/KMS key with operation policy | **Possible**, if supported and enforced by provider | Flags/permissions, key type, audit |
| Asymmetric digital signatures | Separates private Sign / public Verify | Trust mapping and private-key custody |

### 13.1. Replay protection is still needed even with valid HMAC

A webhook with a valid HMAC can still be **replayed** if the server does not check timestamps, nonces/event IDs, idempotency, and expiry windows. Usage restrictions can require MACs to apply only to **canonical messages** and specific contexts.

### 13.2. Key rotation for HMAC

When rotating a shared secret:

- The producer switches to the new key to generate MACs.
- The verifier may accept the old key **within an approved narrow overlap window**.
- Use an authenticated key ID/version source to select the exact secret.
- Do not blindly try every key without limits.
- When a key leaks, identify which messages/tokens could have been forged rather than simply swapping the secret manager value.

## 14. Restrictions for key establishment, DH, and KEM

### 14.1. Key agreement has scope and identity

In ECDH/X25519, private keys derive a shared secret per protocol; the peer's public key **must be authenticated** to prevent MITM attacks. The shared secret typically passes through HKDF/a key schedule to derive domain-separated traffic keys or subkeys.

Do not use a raw ECDH shared secret directly as an AES-GCM key while bypassing KDF/context and protocol checks. Do not use a private ECDH key as an Ed25519 signing key merely because the same curve family is mentioned.

### 14.2. KEM encapsulate and decapsulate

With a KEM:

- **Public encapsulation key:** used by the sender to encapsulate a shared secret.
- **Private decapsulation key:** kept secret by the recipient, authorized for Decapsulate.
- **KEM ciphertext:** transmitted/stored with metadata for the recipient to decapsulate.

Required restrictions:

1. Key pair/parameter set conforms to policy.
2. Public key comes from an authenticated source, not swapped by an attacker.
3. Decapsulation principal is controlled; private bytes are not distributed loosely.
4. KDF/AEAD/protocol binding of the shared secret is implemented properly.
5. Invalid ciphertexts are handled per specification, avoiding verbose-error oracles.
6. Key ID/version and archive dependencies are managed prior to rotation/destruction.

**KEM Decapsulate does not automatically authenticate the sender.** If the protocol requires sender authentication, a properly designed mechanism must be added.

## 15. Restrictions by tenant, environment, and data classification

A multi-tenant system may use:

- **Per-tenant KEKs** to reduce blast radius; or
- **A shared KEK with tenant-separating context/policy**, when accepted by the risk model;
- **Per-object DEKs** or per-batch/partition DEKs.

### 15.1. Do not trust client-supplied tenant headers

A crypto broker with Unwrap permissions across multiple tenants is a dangerous target. If it executes:

```text
request.tenantId = "tenant-02"
request.keyId = "billing/prod/tenant-02/kek"
broker uses broad KMS grant without verifying requester ownership
```

then a tenant A service can trick the broker into decrypting tenant B's DEK. This is a **confused deputy**: the broker uses its own privilege on unauthorized instructions.

The correct approach:

```mermaid
sequenceDiagram
    participant C as Authenticated caller
    participant B as Crypto broker
    participant R as Service/tenant/key registry
    participant K as KMS/HSM
    C->>B: Request with object ID
    B->>B: Resolve caller identity and object authorization
    B->>R: Resolve permitted key ref/purpose/operation
    R-->>B: Exact approved resource
    B->>K: Allowed operation + authenticated context
    K-->>B: Crypto result
    B-->>C: Only data authorized for caller
    B->>B: Audit caller + key + decision
```

### 15.2. Do not let staging use production keys

Environments must have separate **identities, key resources, and policies**. If staging has `Decrypt` access to production "for testing convenience," a typically less-hardened dev/staging environment becomes a data exfiltration path.

Test datasets should be **sanitized** or encrypted with dedicated test keys. Never copy a raw production KEK into test fixtures or CI.

### 15.3. Data classification also shapes usage

Keys protecting financial data, health records, root CAs, or firmware releases may require:

- Stronger authentication or step-up authorization.
- Dual approval for signing/export/destruction.
- Stricter quotas and monitoring.
- HSM-backed non-exportable custody.
- Shorter grant lifetimes, though not necessarily shorter cryptoperiods in all cases.
- Appropriate audit retention and incident escalation.

These requirements must be **formally approved by policy**, not assumed to apply identically across all organizations.

## 16. Java 17: simulating key usage restriction by principle of least privilege

The following example uses **Java 17+** and JCA AES-GCM to demonstrate **usage policy checked prior to the cryptographic operation**.

Model:

- Key `invoice-data-key:v1` is in **DECRYPT_ONLY** state: new Encrypts are prohibited.
- Key `invoice-data-key:v2` is **ACTIVE**: writer may perform new Encrypts, reader may Decrypt per policy.
- `invoice-writer` has no Decrypt permission.
- `invoice-reader` has no Encrypt permission.
- Permissions and key scope must match **tenant, purpose, key ID/version, and time**.
- The envelope includes key ID/version, tenant, object, and **length-prefixed AAD**.
- Altering key version, ciphertext, or object context must never return plaintext.

**This is a local demo**: key bytes reside in an in-process registry; **it does not replace HSM/KMS enforcement**. Identity and object ownership in the example are simulated trusted data that in production must be verified by IAM/DB.

### 16.1. Source: `KeyUsageRestrictionDemo.java`

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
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

public final class KeyUsageRestrictionDemo {

    enum Operation { ENCRYPT, DECRYPT }
    enum State { ACTIVE, DECRYPT_ONLY, DISABLED, DESTROYED }

    static final String KEY_ID = "billing/invoice-data-key";
    static final String PURPOSE = "invoice-payload";
    static final int GCM_TAG_BITS = 128;
    static final int GCM_NONCE_BYTES = 12;
    static final SecureRandom RNG = new SecureRandom();

    record KeyRef(String id, String version) {}

    // Identity MUST come from a trusted authentication layer.
    record Identity(
        String principalId,
        String tenantId,
        Set<String> roles
    ) {}

    record KeyMeta(
        KeyRef ref,
        String tenantId,
        String purpose,
        State state,
        Instant notBefore,
        Instant encryptUntil,
        Instant decryptUntil
    ) {}

    record KeyResource(KeyMeta meta, SecretKey material) {}

    // Demo DTO only: production must defensive-copy byte arrays.
    record Envelope(
        KeyRef ref,
        String tenantId,
        String objectId,
        byte[] nonce,
        byte[] ciphertextAndTag
    ) {}

    static final class TrustedRegistry {
        private final Map<KeyRef, KeyResource> keys = new HashMap<>();

        void register(KeyResource resource) {
            keys.put(resource.meta().ref(), resource);
        }

        KeyResource require(KeyRef ref) {
            KeyResource key = keys.get(ref);
            if (key == null) {
                throw new SecurityException("KEY_NOT_APPROVED");
            }
            return key;
        }
    }

    static SecretKey newAesKey() throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static void requireAllowed(
        Identity caller,
        KeyResource resource,
        Operation operation,
        String expectedTenant,
        Instant now
    ) {
        if (caller == null || resource == null || operation == null
                || expectedTenant == null || now == null
                || caller.roles() == null) {
            throw new SecurityException("INVALID_AUTH_CONTEXT");
        }

        KeyMeta meta = resource.meta();
        if (isBlank(caller.principalId())
                || isBlank(caller.tenantId())
                || !Objects.equals(caller.tenantId(), expectedTenant)
                || !Objects.equals(meta.tenantId(), expectedTenant)
                || !KEY_ID.equals(meta.ref().id())
                || !PURPOSE.equals(meta.purpose())
                || meta.state() == State.DISABLED
                || meta.state() == State.DESTROYED
                || now.isBefore(meta.notBefore())) {
            throw new SecurityException("KEY_SCOPE_OR_STATE_DENIED");
        }

        switch (operation) {
            case ENCRYPT -> {
                if (meta.state() != State.ACTIVE
                        || !now.isBefore(meta.encryptUntil())
                        || !caller.roles().contains("invoice-writer")) {
                    throw new SecurityException("ENCRYPT_NOT_ALLOWED");
                }
            }
            case DECRYPT -> {
                if ((meta.state() != State.ACTIVE
                        && meta.state() != State.DECRYPT_ONLY)
                        || !now.isBefore(meta.decryptUntil())
                        || !caller.roles().contains("invoice-reader")) {
                    throw new SecurityException("DECRYPT_NOT_ALLOWED");
                }
            }
        }
    }

    static void writeField(DataOutputStream out, String s)
            throws IOException {
        byte[] bytes = s.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    // Stable, versioned, length-prefixed AAD.
    static byte[] aad(Envelope envelope) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            writeField(out, "invoice-payload/aead/v1");
            writeField(out, envelope.ref().id());
            writeField(out, envelope.ref().version());
            writeField(out, envelope.tenantId());
            writeField(out, envelope.objectId());
        }
        return bytes.toByteArray();
    }

    static Envelope encrypt(
        TrustedRegistry registry,
        Identity writer,
        KeyRef selectedKeyFromTrustedConfig,
        String tenant,
        String objectId,
        byte[] plaintext,
        Instant now
    ) throws Exception {
        KeyResource key = registry.require(selectedKeyFromTrustedConfig);
        requireAllowed(writer, key, Operation.ENCRYPT, tenant, now);
        if (isBlank(objectId) || plaintext == null) {
            throw new SecurityException("INVALID_OBJECT");
        }

        byte[] nonce = new byte[GCM_NONCE_BYTES];
        RNG.nextBytes(nonce);
        Envelope header = new Envelope(
            key.meta().ref(), tenant, objectId, nonce, null
        );

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE, key.material(),
            new GCMParameterSpec(GCM_TAG_BITS, nonce)
        );
        cipher.updateAAD(aad(header));
        return new Envelope(
            header.ref(), tenant, objectId, nonce,
            cipher.doFinal(plaintext)
        );
    }

    static byte[] decrypt(
        TrustedRegistry registry,
        Identity reader,
        Envelope envelope,
        String expectedTenantFromAuthenticatedDomain,
        String expectedObjectIdFromDomain,
        Instant now
    ) throws Exception {
        if (envelope == null || envelope.ref() == null
                || isBlank(envelope.ref().id())
                || isBlank(envelope.ref().version())
                || isBlank(envelope.tenantId())
                || isBlank(envelope.objectId())
                || envelope.nonce() == null
                || envelope.nonce().length != GCM_NONCE_BYTES
                || envelope.ciphertextAndTag() == null
                || envelope.ciphertextAndTag().length < 16) {
            throw new SecurityException("INVALID_ENVELOPE");
        }

        // expectedTenant/Object are verified by the domain layer.
        if (!Objects.equals(
                envelope.tenantId(),
                expectedTenantFromAuthenticatedDomain)
                || !Objects.equals(
                    envelope.objectId(),
                    expectedObjectIdFromDomain)) {
            throw new SecurityException("OBJECT_CONTEXT_DENIED");
        }

        KeyResource key = registry.require(envelope.ref());
        requireAllowed(
            reader, key, Operation.DECRYPT,
            expectedTenantFromAuthenticatedDomain, now
        );

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE, key.material(),
            new GCMParameterSpec(
                GCM_TAG_BITS, envelope.nonce()
            )
        );
        cipher.updateAAD(aad(envelope));
        return cipher.doFinal(envelope.ciphertextAndTag());
    }

    static boolean isBlank(String s) {
        return s == null || s.isBlank();
    }

    public static void main(String[] args) throws Exception {
        Instant now = Instant.parse("2026-11-28T08:00:00Z");
        TrustedRegistry registry = new TrustedRegistry();
        KeyRef v1 = new KeyRef(KEY_ID, "v1");
        KeyRef v2 = new KeyRef(KEY_ID, "v2");

        registry.register(new KeyResource(
            new KeyMeta(
                v1, "tenant-01", PURPOSE, State.DECRYPT_ONLY,
                Instant.parse("2025-01-01T00:00:00Z"),
                Instant.parse("2026-09-01T00:00:00Z"),
                Instant.parse("2027-09-01T00:00:00Z")
            ),
            newAesKey()
        ));

        registry.register(new KeyResource(
            new KeyMeta(
                v2, "tenant-01", PURPOSE, State.ACTIVE,
                Instant.parse("2026-09-01T00:00:00Z"),
                Instant.parse("2027-09-01T00:00:00Z"),
                Instant.parse("2028-09-01T00:00:00Z")
            ),
            newAesKey()
        ));

        Identity writer = new Identity(
            "principal://prod/billing/writer",
            "tenant-01", Set.of("invoice-writer")
        );
        Identity reader = new Identity(
            "principal://prod/billing/reader",
            "tenant-01", Set.of("invoice-reader")
        );
        Identity otherTenantReader = new Identity(
            "principal://prod/other/reader",
            "tenant-02", Set.of("invoice-reader")
        );

        byte[] message = "invoice=INV-42;amount=1000"
            .getBytes(StandardCharsets.UTF_8);
        Envelope envelope = encrypt(
            registry, writer, v2, "tenant-01", "INV-42",
            message, now
        );
        byte[] recovered = decrypt(
            registry, reader, envelope,
            "tenant-01", "INV-42", now
        );
        System.out.println(
            "Valid decrypt: "
            + MessageDigest.isEqual(message, recovered)
        ); // true

        // v1 DECRYPT_ONLY -> new Encrypt is not allowed.
        boolean retiredEncryptDenied = false;
        try {
            encrypt(
                registry, writer, v1,
                "tenant-01", "INV-43", message, now
            );
        } catch (SecurityException expected) {
            retiredEncryptDenied = true;
        }
        System.out.println(
            "Retired Encrypt denied: " + retiredEncryptDenied
        ); // true

        // Writer lacks reader role -> Decrypt is not allowed.
        boolean writerDecryptDenied = false;
        try {
            decrypt(
                registry, writer, envelope,
                "tenant-01", "INV-42", now
            );
        } catch (SecurityException expected) {
            writerDecryptDenied = true;
        }
        System.out.println(
            "Writer Decrypt denied: " + writerDecryptDenied
        ); // true

        // Another tenant cannot use the same DEK through the service.
        boolean crossTenantDenied = false;
        try {
            decrypt(
                registry, otherTenantReader, envelope,
                "tenant-01", "INV-42", now
            );
        } catch (SecurityException expected) {
            crossTenantDenied = true;
        }
        System.out.println(
            "Cross-tenant denied: " + crossTenantDenied
        ); // true

        // Modifying ciphertext must be rejected by the AEAD tag.
        byte[] tampered = envelope.ciphertextAndTag().clone();
        tampered[0] ^= 1;
        Envelope altered = new Envelope(
            envelope.ref(), envelope.tenantId(),
            envelope.objectId(), envelope.nonce(), tampered
        );
        boolean tamperRejected = false;
        try {
            decrypt(
                registry, reader, altered,
                "tenant-01", "INV-42", now
            );
        } catch (AEADBadTagException expected) {
            tamperRejected = true;
        }
        System.out.println(
            "Tampering rejected: " + tamperRejected
        ); // true

        Arrays.fill(message, (byte) 0);
        Arrays.fill(recovered, (byte) 0);
        Arrays.fill(tampered, (byte) 0);
    }
}
```

### 16.2. Running the demo

Save as `KeyUsageRestrictionDemo.java` and run in a terminal with JDK 17+ and a provider supporting AES-256-GCM:

```bash
javac KeyUsageRestrictionDemo.java
java KeyUsageRestrictionDemo
```

Expected output:

```text
Valid decrypt: true
Retired Encrypt denied: true
Writer Decrypt denied: true
Cross-tenant denied: true
Tampering rejected: true
```

### 16.3. What makes this example meaningful?

- **Deny by default:** keys missing from the registry, invalid states, or mismatched role operations are denied.
- **Encrypt and Decrypt are separate permissions:** `DECRYPT_ONLY` cannot produce new ciphertexts.
- **Exact key reference:** the envelope records `id/version`; no `current` alias is used for historical decryption.
- **Tenant scope:** readers from another tenant are blocked before the cryptographic operation.
- **Canonical AAD:** key ID/version, tenant, and object are authenticated together with the ciphertext.
- **AEAD integrity:** tampering with ciphertext fails and never returns unauthenticated plaintext.
- **No hardcoded secret key:** the demo generates AES keys via JCA `KeyGenerator`/`SecureRandom`.

### 16.4. Limitations of the example

1. **No real KMS/HSM:** the Java process holds `SecretKey`; an attacker controlling the process can bypass the policy adapter and call Cipher directly. Strong enforcement requires **non-exportable KMS/HSM keys + provider operation restrictions**.
2. **No real IAM:** `Identity` is constructed in the demo. Production must authenticate principals via workload identity/mTLS/tokens rather than trusting self-asserted records.
3. **No object-level ACL:** the example only compares tenant/object fields; production must also verify user ownership/permissions for the record against a trusted database.
4. **Local key metadata can be altered:** a real registry requires access control, change approval, integrity, and auditing.
5. **Illustrative DEK per key version:** production envelopes typically generate a **unique DEK per object/batch** wrapped by a KEK in KMS/HSM; do not use one long-lived AES key across all records when the threat model disagrees.
6. **Random 96-bit nonce:** apply a strategy guaranteeing uniqueness/usage bounds at production scale; do not assume collisions are impossible.
7. **No serialization/defensive copying of byte arrays:** `Envelope` is a demo record; production must enforce schemas/limits/copies and atomic persistence.
8. **No replay/rollback defense:** AAD authenticates data but does not prove the record is the latest version.
9. **No key destruction, rotation migration/backup:** establish dedicated runbooks before deleting v1.
10. **No real rate limits/auditing:** APIs need rate limits on Decrypt/Sign and abuse detection.
11. **Fixed timestamp for reproducible demo:** in production, policies must take time from a trusted source, never from client-supplied timestamps.
12. **No absolute zeroization:** `Arrays.fill` on app-owned arrays does not clear every copy inside the JVM/provider.

**On safety:** never add a `decryptUnsafe()` method that bypasses policy just to fix a migration bug. Emergency paths must be approved, restricted, and audited.

## 17. Example policy-as-code for key usage

A declarative policy lets both the system and auditors inspect conditions. Academic YAML example:

```yaml
policyId: invoice-key-usage-v4
scope:
  environment: production
  service: invoice-platform
  tenantScope: tenant-01
key:
  reference: billing/prod/invoice-kek
  keyType: symmetric-wrapping
  origin: managed-kms
  exportable: false
  intendedPurpose: invoice-dek-wrapping
  algorithmSuite: provider-approved-wrapping
defaultDecision: DENY
rules:
  - id: WRITER_WRAP
    principals: [invoice-writer]
    operations: [Wrap, GenerateDataKey]
    when:
      keyState: ACTIVE_FOR_NEW_USE
      businessAction: invoice-create
      tenantOwnershipVerified: true
    decision: ALLOW

  - id: READER_UNWRAP
    principals: [invoice-reader]
    operations: [Unwrap]
    when:
      keyState: [ACTIVE_FOR_NEW_USE, DECRYPT_ONLY]
      businessAction: invoice-read
      objectReadAuthorizationVerified: true
      envelopeContextVerified: true
    decision: ALLOW

  - id: DR_RESTORE
    principals: [backup-restore]
    operations: [Unwrap]
    when:
      emergencyApprovalVerified: true
      timeBoundGrant: true
      restoreTicketPresent: true
    decision: ALLOW_CONDITIONAL
audit:
  include: [principal, keyRef, operation, tenantScope, requestId, result]
  exclude: [rawKey, rawDek, plaintext, bearerToken, password]
```

**This is not the IAM syntax of any specific cloud KMS.** Flags such as `tenantOwnershipVerified` must be verified by the application/crypto broker or a trusted enforcement engine; KMS does not understand client-provided YAML flags.

### 17.1. From YAML policy to enforcement

A pipeline can operate as follows:

1. The owner defines **key purpose and allowed operations**.
2. Security governance reviews the policy/version and separation of duties.
3. Automation provisions KMS/HSM key attributes + IAM grants within provider capabilities.
4. The crypto broker/application adapter enforces **business object/tenant context**.
5. Integration tests verify both allowed and denied operations.
6. Runtime auditing logs principal, operation, ref/version, policy decision, and provider result.
7. Periodic policy reviews reconcile **declared vs. configured vs. observed**.
8. Key rotation/incident workflows apply evidenced state transitions.

**Do not treat a committed YAML policy as already enforced.** Verify that the live system runs the proper configuration and that no access path can bypass it.

## 18. Time, quotas, approvals, and dynamic usage restrictions

### 18.1. Time-based restrictions

Examples:

- A signing key may only `Sign` release manifests during an approved release window.
- Break-glass `Decrypt` is valid only for the duration of an incident ticket.
- A retired KEK may only perform legacy `Unwrap` during the retention period.
- Expired client certificates/credentials are rejected.
- A key rotation deadline blocks new-use on older versions.

Avoid trusting caller-supplied timestamps. KMS/brokers should use **server time** and state from a trusted policy store.

### 18.2. Count/volume restrictions

Some cryptosystems impose **limits on data volume or encryption counts** under a given key/nonce strategy. Limits can also include:

- Maximum `Sign` operations per approved service/workflow.
- `Decrypt` limits per principal/rate/time window to detect exfiltration.
- KMS quotas to curb API abuse and cost.
- AEAD nonce invocation bounds and key rotation thresholds.

Do not enforce a single blanket quota without accounting for batches/DR, nor grant unlimited access out of latency fears.

### 18.3. Approval and content restrictions

For firmware signing, a signature should only be generated when:

- The build artifact has a recorded hash/manifest.
- Build provenance/CI checks pass required validations.
- Two people or an approval workflow have signed off on the release per policy.
- The signing key matches the target product/environment and the signer cannot alter approvals.
- The HSM signs the **digest/message bound to that approval**.

A non-exportable HSM key only prevents exporting key material; **it cannot tell "legitimate firmware" apart from "attacker-uploaded firmware."**

## 19. Rotation, revocation, and destruction from a key usage perspective

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Active: Approved/provisioned
    Active --> DecryptOnly: New-use cutover/rotation
    Active --> Disabled: Incident/policy
    DecryptOnly --> Disabled: Temporary hold
    Disabled --> DecryptOnly: Authorized restore
    DecryptOnly --> PendingDestroy: Retention/dependencies cleared
    Disabled --> PendingDestroy: Destruction preflight approved
    PendingDestroy --> Destroyed: Provider completes
    Destroyed --> [*]
```

This is a **policy model**, not the API state machine of a specific KMS.

### 19.1. Key rotation is not just swapping an alias

When rotating from v3 to v4:

1. Writers/issuers must stop **new Encrypt/Wrap/Sign** under v3.
2. Readers/verifiers may continue **old Decrypt/Unwrap/Verify** per policy.
3. IAM and broker policies must reflect that distinction.
4. Historical ciphertexts/wrapped DEKs/signatures must retain compatible version/trust metadata.
5. Backup/DR must retain readability for data within retention.
6. Monitor **new-use by old keys** to catch producers that failed to cut over.

### 19.2. Rewrap vs. re-encrypt

- **Rewrap:** re-encrypts a DEK from an old KEK to a new KEK; the DEK itself remains unchanged.
- **Re-encrypt:** uses a new DEK to re-encrypt the payload, replacing ciphertext/tag.
- **Signing trust rollover:** updates issuer/verifier/PKI/JWKS rather than simply rewrapping a private key.

If a **DEK has been compromised**, rewrapping it under a strong KEK does not restore confidentiality to the old DEK. If a private signing key is leaked, destroying the KMS copy does not delete copies held by the attacker.

### 19.3. Revoke vs. Disabled vs. Destroyed

- **Revoking an IAM grant:** blocks a principal from calling key APIs; key material may remain intact.
- **Disabling a key:** the provider blocks operations within its management scope; typically reversible depending on permissions.
- **Certificate/JWKS distrust/revocation:** affects **acceptance** of signatures or trust.
- **Destroy/zeroize:** eliminates key material within verifiable boundaries, potentially making historical decryption impossible.

A `PermissionDenied` error does not prove a key is Destroyed. Auditors must check authoritative state as well as copies/backups.

### 19.4. Destruction preflight

Before destroying a KEK or private decapsulation key, verify:

- Exact resource/version and owner.
- Live/archive/queue/backup/external dependencies.
- Legal hold and retention clearance.
- Migration/rewrap evidence or restore compatibility.
- IAM/dual approval and separation of duties.
- Provider operation/state and contract waiting periods.
- Assessment of imported/exported copies.
- Audit/incident holds if an investigation is ongoing.

**Do not grant automated `Destroy` privileges based solely on cryptoperiod age** while data still needs to be retained.

## 20. Incident response when key usage restrictions are broken

A key can be properly generated and securely stored in an HSM yet still be **abused** if a principal or API policy is compromised.

### 20.1. Incident types to distinguish

| Incident | What is actually threatened | Response direction |
| --- | --- | --- |
| Principal granted overly broad `Decrypt` | Unauthorized plaintext/DEK retrieval | Narrow grants, investigate logs and data scope |
| HSM signer `Sign` abused | Forged signatures created without exporting private key | Block Sign, review trust/revocation, inspect signed outputs |
| Raw KEK exported | Wrapped DEKs can be unwrapped outside KMS | Assess key copies, rotate, run data incident response |
| Raw DEK exposed | Corresponding ciphertexts can be decrypted | Re-encrypt with new DEK as needed, check backups/exports |
| HMAC secret exposed | Attacker can forge valid MACs | Rotate shared secret, limit overlap, analyze replay |
| KEM private decapsulation key exposed | Protocol shared secrets/ciphertexts at risk | Rotate/migrate, assess archival/protocol exposure |
| Legacy key keeps Encrypting/Signing | New data bound to expired version | Block producer, inventory data, fix policy |
| Crypto broker trusts tenant header | Cross-tenant confused deputy | Fix authorization, IAM segmentation, incident assessment |
| Admin disables audit or alters grants | Loss of detection/traceability | Separate roles, restore logging, forensic review |

### 20.2. Abbreviated runbook

1. **Confirm the event:** principal, operation, key ref/version, data scope, timestamp, outcome.
2. **Classify:** raw material exfiltration or **API capability abuse**? Possibly both.
3. **Contain:** revoke grants/sessions/credentials or disable operations/keys in a controlled manner.
4. **Preserve evidence:** KMS/HSM logs, broker traces, IAM changes, tickets, and timestamps; never copy raw keys into reports.
5. **Scope dependencies:** ciphertexts, wrapped DEKs, signatures/tokens, backups, tenants, third parties.
6. **Generate clean keys/credentials** from an approved source when required.
7. **Migrate:** rewrap/re-encrypt/roll out trust/rotate secrets depending on key type and exposure.
8. **Test functionality and restore** before destructive actions.
9. **Enforce controls to prevent recurrence:** least privilege, SoD, rate/tenant binding, approvals.
10. **Postmortem** and notifications per applicable obligations.

**Do not delete a production KEK protecting retained backups** merely because an anomalous IAM grant was found; response must balance risk containment with recoverability.

## 21. Auditing and monitoring key usage

### 21.1. Audit events should contain only safe metadata

```yaml
event: crypto.key.use
eventTime: "2026-11-28T09:00:00Z"
requestId: "req-kuse-0028"
principal: "principal://prod/billing/invoice-reader"
authenticatedService: invoice-reader
tenantScope: tenant-01
objectReference: INV-0042
keyReference: billing/prod/invoice-kek
keyVersion: v4
operation: Unwrap
policyVersion: invoice-key-usage-v4
keyStateAtOperation: DECRYPT_ONLY
authorizationDecision: ALLOW
providerOperationReference: kms-op-0028
result: success
secretMaterialLogged: false
```

These fields are an **illustrative schema**. Never log raw DEKs/KEKs/private keys/HMAC secrets/passwords/seeds, plaintext, or bearer tokens. Key IDs and object IDs can be sensitive, so apply appropriate RBAC and retention to the audit store itself.

### 21.2. Signals to monitor

| Metric/signal | Risk/question |
| --- | --- |
| `Encrypt/Wrap` using a retired key | Producer has not cut over, policy bypass |
| `Decrypt/Unwrap` from a new/unusual principal | IAM drift, compromised workload |
| `Sign` spike or outside release window | Signing oracle abuse |
| Cross-tenant denied requests | Key/authorization probing? |
| Quota/operation volume per key/version | Abuse, nonce/cryptoperiod bounds, capacity |
| `GenerateMac` from verify-only workflow | Improper separation of raw secrets/permissions |
| Unapproved `Import/Export` | Secret custody failure |
| Unapproved `Disable/Destroy` | Destructive privilege misuse |
| Unknown key ID/version | Metadata tampering or migration bug |
| KMS logs missing vs. broker/API counters | Logging/ingestion gap |
| Key without owner/purpose | Key sprawl, unmanaged legacy material |
| Expired break-glass grant | Access not revoked |

### 21.3. Audit completeness and tamper resistance are distinct

An immutable log capturing only 80% of operations **does not prove usage is fully controlled**. Auditors must reconcile:

- KMS provider operation logs with broker/app correlation IDs.
- Effective principals/grants in IAM.
- Inventory/declared key purposes with configured key attributes.
- Key use events across accounts/regions/tenants.
- Request metrics vs. log ingestion gaps.
- Local/offline use of exported keys where KMS has no visibility.

### 21.4. Distinguish design effectiveness from operating effectiveness

- **Design:** policy states writer only Wraps, reader only Unwraps.
- **Operation:** during the period, IAM actually blocked writer Unwrap, proven by KMS logs and negative tests.

A YAML file stating `DENY` is insufficient, just as a one-day IAM screenshot does not prove the policy operated all quarter.

## 22. Case study: writer granted out-of-duty Unwrap permission

### 22.1. Context

`invoice-platform` uses envelope encryption:

- `invoice-writer` needs GenerateDataKey or Wrap.
- `invoice-reader` needs Unwrap/Decrypt per object authorization.
- `backup-restore` needs legacy Unwrap during DR.
- KMS holds a non-exportable KEK.
- Writer and reader have separate service accounts.

A hurried configuration assigned the same `kms-crypto-user` role to both writer and reader. That role allowed **both Wrap and Unwrap**. KMS audits later recorded Unwrap calls from the writer.

### 22.2. Why is this a problem?

- The writer can extract DEKs from historical invoices' wrapped DEKs if it obtains the ciphertext/context.
- If the writer principal is compromised, the attacker gains data-reading capability.
- A non-exportable KEK does not block `Unwrap` if IAM permits it.
- A KMS `Unwrap success` log does not by itself prove data was read; correlation with storage/object access is required.
- If the broker accepts a self-declared tenantId, the risk can spread to other tenants.

### 22.3. Investigation and remediation

1. Reconcile actual IAM grants, key policies, and all principals sharing the role.
2. Inspect KMS usage logs by key/version, principal, outcome, time, and context.
3. Cross-check storage/object access events, crypto broker audits, and authenticated request identities.
4. Narrow writer grants to only approved **new-use operations**.
5. Keep reader `Unwrap` bound to proper object/tenant authorization.
6. Separate DR grants with approvals/time limits rather than granting them permanently to the writer.
7. Run negative tests: writer `Unwrap` must be denied; valid writer `Wrap` still succeeds.
8. Assess data exposure and decide whether rotation/re-encryption is needed.
9. Document the finding, remediation owner, and independent retest.

### 22.4. Illustrative finding

```yaml
findingId: KUSE-2026-014
control: key-usage-least-privilege
condition: invoice-writer had Unwrap permission on production KEK
criteria: writer may only create/wrap data keys for authorized objects
evidence:
  - iam-policy-snapshot-2026-11-28
  - kms-usage-report-kuse-014
risk: unauthorized DEK retrieval if writer principal is compromised
owner: billing-platform
severity: HIGH
correctiveActions:
  - remove-Unwrap-grant-from-writer
  - review-affected-usage-events
  - enforce-tenant-object-context-in-broker
closureTests:
  - writer-Unwrap-denied
  - writer-Wrap-succeeds
  - grants-and-usage-reconciled
status: OPEN
```

Severity here is **illustrative** and must be calibrated based on blast radius, data sensitivity, effective permissions, compensating controls, and evidence.

## 23. Case study: private signing key used out of workflow

### 23.1. Context

An organization stores an Ed25519 private key in an HSM to sign **release manifests**. The key is non-exportable. The release pipeline designates an official signer, but the signing API initially accepts **any digest** from a shared service account.

An adversary compromising pipeline credentials can call `Sign` on an unapproved manifest. **No private key bytes need to be extracted** to produce a valid signature.

### 23.2. Required controls

- IAM restricts private key usage strictly to the authorized signing service.
- The signing API verifies **manifest provenance, target product, version, artifact digest, and approval**.
- Separate release approvers from key policy administrators.
- Audit key ID/version, release ID, input digest/reference, and approvers; never log private material.
- Apply rate limiting, anomaly detection, and JIT approval for sensitive operations.
- Verifiers check the exact public key/PKI, artifact identity, and release trust policy.

### 23.3. If the key is abused

You cannot merely "rotate the HSM key" and treat everything signed during the compromise window as trustworthy. You must:

1. Scope affected signing events and artifacts.
2. Update signer IAM/credentials and close the unauthorized signing path.
3. Identify signatures requiring distrust/revocation per the trust model.
4. Distribute the new public key via an authenticated channel upon rotation.
5. Manage historical signatures, verifier caches, offline devices, and audit trails.

**A mathematically valid signature can still be rejected by policy** if the key or signing workflow was compromised.

## 24. Common misconceptions

| Misconception | Reality |
| --- | --- |
| "AES-256 is strong enough, so operation limits aren't needed." | Strong keys can still be misused for the wrong purpose or by the wrong principal. |
| "Non-exportable HSM keys cannot be abused." | `Sign/Decrypt/Unwrap` can be abused via APIs. |
| "IAM Decrypt permission means the user is allowed to view the data." | Object/tenant/business authorization must be checked. |
| "Using one key for AES and HMAC is fine since both are secure." | Separate purposes; reuse requires an analyzed protocol. |
| "Writer needs Wrap, so grant Unwrap too for convenience." | Violates least privilege and expands blast radius. |
| "Verifiers need the private signing key." | Typically only the trusted public verification key is needed. |
| "JWK `key_ops` automatically blocks API misuse." | Metadata must be actively enforced by the verifier/engine. |
| "X.509 KeyUsage stops raw private keys from all other uses." | Certificate constraints apply only where validated; custody/provider policies are required. |
| "An HMAC verifier cannot forge a MAC even with the raw key." | Anyone holding the shared secret can generate MACs. |
| "Retired keys must be destroyed immediately." | Legacy decrypt/verify and backups may still need them. |
| "Rotating an alias automatically rekeys old ciphertexts." | Wrapped DEKs/ciphertexts still depend on old versions until migrated. |
| "KMS providers always expose internal key-material versions." | Managed rotation may keep a logical key ID and hide backing versions. |
| "Client-supplied timestamps are enough for authorization." | Use server-trusted time and policy state. |
| "mTLS means the tenant request is authorized." | Peer authentication differs from tenant/object authorization. |
| "Random AES-GCM nonces never collide." | Usage bounds/nonce strategies are needed; random nonces carry collision probability. |
| "KMS operation success proves the AEAD payload is valid." | AEAD verify/tag and business data validation are separate steps. |
| "Rewrapping a compromised DEK makes it secret again." | Anyone with a raw copy can still decrypt; re-encryption may be needed. |
| "Destroying a private signing key invalidates old JWT signatures." | Verifiers may still trust the old public key; trust/revocation policy is needed. |
| "`Destroy` permission can be auto-granted by key age." | Retention, legal hold, backups, and dual control must be evaluated. |
| "Use the `admin` role to simplify auditing." | Overbroad roles create privilege conflicts and blur accountability. |
| "A YAML policy stating DENY means the API enforces it." | Verify IAM/provider/broker behavior directly. |
| "Zero Decrypt events means the key was never used." | Local/exported key usage and log gaps may be missed. |
| "Quotas alone prevent signing abuse." | A single unauthorized signature can be devastating. |
| "A key ID can point to any client-selected key." | Trusted registry, key purpose, and allowlists are required. |

## 25. Key usage restriction testing matrix

| Category | Scenario | Expected outcome |
| --- | --- | --- |
| **Unknown key** | Caller supplies a key ID absent from trusted registry | DENY prior to crypto operation. |
| **Wrong purpose** | `jwt-signing` key selected to Wrap a DEK | DENY. |
| **Wrong algorithm** | Header requests a cipher outside allowlist | DENY; no downgrade. |
| **Writer role** | Writer calls Wrap on valid KEK | ALLOW when object/tenant/state are valid. |
| **Writer misuse** | Writer calls historical Unwrap | DENY at IAM/broker/provider where supported. |
| **Reader role** | Reader calls Unwrap on authorized object | ALLOW after business authorization. |
| **Reader misuse** | Reader calls CreateKey/Sign/ScheduleDestroy | DENY. |
| **Key state** | Disabled key used for Encrypt/Decrypt | DENY or provider-specific fail closed. |
| **Originator expiry** | DECRYPT_ONLY key used for new Encrypt | DENY. |
| **Recipient window** | DECRYPT_ONLY key used for Decrypt within period | ALLOW when retention/auth are valid. |
| **Recipient expiry** | Decrypt after period/retention | DENY or approved exception workflow. |
| **Wrong tenant** | Tenant A selects tenant B's key/record | DENY before KMS call. |
| **Staging/prod** | Staging principal calls production KEK | DENY. |
| **Confused deputy** | Broker trusts self-declared `X-Tenant` | Test must fail; fix binding. |
| **KMS API** | App policy ALLOWs but provider IAM DENYs | Operation remains DENY. |
| **Non-exportable** | Caller attempts to Export private KEK | API/attributes reject per policy. |
| **Signing content** | Signer requests signing an unapproved manifest | DENY even if signing key is valid. |
| **Verifier trust** | JWS `kid` from untrusted issuer | DENY. |
| **HMAC** | Raw HMAC key sent to verify-only app | Finding: capability separation no longer holds via written policy. |
| **KEM** | Decapsulation key used with wrong suite/context | DENY, no oracle. |
| **GCM tampering** | Modify ciphertext/tag/AAD | AEAD decrypt fails. |
| **GCM nonce** | Encrypt repeats nonce under same key | Test/monitor detects and triggers incident response. |
| **Rate limit** | Abnormal spike in Sign/Decrypt | Alert, throttle per policy. |
| **Break-glass** | Expired grant or missing approval | DENY, audit. |
| **Rotation** | Writer still Wraps with v3 after cutover | Alert/finding, block new use. |
| **Legacy restore** | Backup contains wrapped DEK v3 | Decrypt per recipient policy within retention. |
| **Destruction preflight** | Live count=0 but DR snapshot still depends on it | Block destroy. |
| **Audit evidence** | Logs contain raw DEK/KEK/private key | Violation, handle exposure. |
| **Failure mode** | KMS unavailable, policy store fails | Fail closed; no hardcoded fallback key. |
| **Incident** | Sign principal compromised | Revoke grants, evaluate signed artifacts/trust. |

## 26. Production checklist for key usage restriction

1. **Key purpose:** does every key have a clear purpose (DEK, KEK, Sign, MAC, KEM, master/derive)?
2. **Algorithm:** do key type/suite/parameters match policy and actual provider capabilities?
3. **Allowed operations:** are Encrypt/Decrypt/Wrap/Unwrap/Sign/Verify/GenerateMac/Derive/Decapsulate cleanly separated?
4. **No arbitrary reuse:** are raw keys prevented from being arbitrarily shared across AES, HMAC, JWT, or tokens?
5. **Authentication:** is the caller an authenticated principal via IAM/mTLS/workload identity?
6. **Authorization:** are operations granted to the right principal and exact key resource/version?
7. **Business scope:** are tenant, object ID/ownership, purpose, and classification verified before use or returning plaintext?
8. **Key registry:** are key ID/version/purpose/state/owner managed in a trusted source?
9. **Default DENY:** do missing metadata, IAM/grants, policy store errors, or missing context fail closed?
10. **Provider enforcement:** are key attributes/KMS purpose flags/grants actually enforced, not just written in YAML?
11. **Non-exportability:** are private signing keys/KEKs kept in KMS/HSM where appropriate, while still protecting API capabilities?
12. **Raw DEK:** does the app need plaintext DEKs; are lifetime, memory, logging, and storage controlled?
13. **Separate writer/reader:** do writers Wrap/Encrypt and readers Unwrap/Decrypt per duty without shared admin principals?
14. **Signing:** is Sign restricted to approved messages/issuers/releases with approvals and rate limits?
15. **Verification:** do verifiers use public keys from trusted JWKS/PKI with no Sign permissions?
16. **X.509/JWK:** are KeyUsage/EKU/`key_ops` validated where applicable without confusing metadata for HSM enforcement?
17. **HMAC:** since raw shared secrets cannot enforce verify-only, are capabilities and risks properly designed?
18. **KEM/DH:** are proper schemes/parameter sets, authenticated peer public keys, KDF/context, and oracle defenses in place?
19. **Nonce/AAD:** are AES-GCM nonces unique per key, and are tenant/object/key metadata and versions authenticated?
20. **Cryptoperiod:** are originator-use and recipient-use separated so DECRYPT_ONLY keys cannot perform new Encrypt/Wrap/Sign?
21. **State:** are Created/Active/Retired/Disabled/PendingDestroy/Destroyed accurately mapped to provider and policy?
22. **Rotation:** are new-use cutover, legacy decrypt/verify, key rings, and data dependencies verified?
23. **Backup/DR:** can historical ciphertexts be restored with the exact key versions throughout retention?
24. **Rate/quotas:** are Sign/Decrypt/Unwrap limits and anomaly alerts sufficient to catch abuse?
25. **SoD:** who creates, approves, uses, alters IAM, disables, and destroys? Are there conflicts of interest?
26. **Break-glass:** are grants time-bound, target-specific, approved, audited, and reviewed?
27. **Export/import:** where do materials/copies reside, and what are custody and deletion scopes?
28. **Audit:** are principal, operation, ref/version, tenant scope, decision, timestamp, and provider result logged without raw keys?
29. **Coverage:** are KMS/HSM event logs reconciled against broker/API logs, accounts/regions, and local key use?
30. **Negative tests:** are wrong role, key, tenant, algorithm, state, expiry, missing policy, and tampered data all denied?
31. **Incidents:** does response distinguish key material exfiltration from API capability abuse?
32. **Destruction:** does destruction occur only after resolving dependencies, retention/legal hold, restores, approvals, and final state evidence?

**Remember:** **Key usage restriction** is the principle that **a key is used only for its intended purpose, by the authorized identity, for the permitted operation, on authorized data, and in the appropriate lifecycle phase**. Strong algorithms, non-exportable KMS/HSM keys, or TLS/mTLS do not replace IAM and business authorization. A secure policy combines **key metadata, a trusted registry, provider/HSM enforcement, least privilege, separation of duties, authenticated context, auditing, and negative testing**. When rotating, separate **new-use** from **legacy decrypt/verify**; during compromise, distinguish **raw key leakage** from **API abuse**; before destruction, inventory **all dependent data and backups**. A well-protected key has real security value only when the right to use it is governed across its entire lifecycle.
