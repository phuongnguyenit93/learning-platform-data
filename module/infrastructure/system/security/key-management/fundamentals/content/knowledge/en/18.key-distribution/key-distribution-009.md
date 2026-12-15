# Cross-Tenant Key Distribution: Securely Distributing Key Usage Permissions and Encrypted Data

> **Chapter:** Key distribution  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS

In a multi-tenant SaaS platform, each **tenant** is typically an organization or administrative domain with its own data, users, and security policies. Tenant A may need to share a report with tenant B, collaborate with partner C, or transfer data access to a new organization after a merger. Once data is encrypted, the challenge becomes harder than sending a file: **which key is permitted to be used, who controls the key, how does the recipient authenticate, how do we prevent opening another tenant's data, and what happens when permissions are revoked?**

**Cross-tenant key distribution** is the process of allowing a tenant or workload in one trust domain to **receive key-usage permissions, receive a protected key, or access encrypted data** from another tenant under an approved policy. It does not always mean **transferring raw key bytes**. In practice, secure models usually prefer **key references, KMS/HSM operations, encrypted data keys (wrapped DEKs), recipient public keys**, and **scoped grants** rather than directly handing over plaintext DEKs/KEKs/private keys.

Within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, this lesson connects cross-tenant key distribution to symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, auditing, and the entire lifecycle **generation → provisioning → storage → usage → rotation → revocation → destruction**.

After completing this lesson, you will be able to:

- Distinguish **tenant identity**, **user/workload identity**, **key ownership**, **data ownership**, and **permission to decrypt specific data**.
- Choose among **not transferring keys**, **scoped KMS grants**, **per-recipient-tenant wrapped DEKs**, and **public-key wrapping/KEM**.
- Design sharing protocols with **recipient identity verification, public key authentication, data owner approval, and purpose binding**.
- Use **encryption context/AAD**, IAM, and resource authorization to mitigate **cross-tenant decryption oracle** risks.
- Distinguish **onboarding, rotation, key versions, rewrap, re-encrypt, offboarding, and revocation**.
- Understand cryptographic limits: **revoking a grant does not revoke already-delivered plaintext/DEK copies**, and deleting a wrap slot does not erase data the recipient already copied.
- Read a Java 17 example demonstrating **AES-GCM DEK + per-recipient RSA-OAEP wrapped DEK**, along with the limitations preventing the demo from replacing production KMS/HSM.
- Build checklists, runbooks, test cases, and audit evidence for multi-tenant key distribution workflows.

## 1. What Boundaries Does "Cross-Tenant" Mean?

A **tenant** is a logical or organizational domain whose data and permissions the platform must keep independent. Two tenants may run on the same cluster yet remain **two separate security principals and administrative scopes**. Sharing physical infrastructure **does not grant mutual read permissions**.

Distinguish five identities:

| Entity | Role | Must not be confused with |
|---|---|---|
| **Tenant A (data owner)** | Principal deciding to share an object/dataset | Platform-wide KMS admin account |
| **Tenant B (recipient)** | Organization permitted to receive data or decryption capability | Any user self-asserting `tenantId=B` |
| **User/actor** | Individual requesting or approving sharing | Automatic consent of the entire tenant |
| **Workload identity** | Service performing rewrap, KMS Decrypt, transport, or consumption | End-user identity |
| **Key custodian/KMS principal** | Principal managing or executing key operations | Someone holding business object permissions |

For example: a **report-sharing service** running under an internal service account may hold KMS permissions to distribute DEKs. That **does not prove** a user in tenant A approved sharing the report with B. Conversely, a user in A permitted to read a report is not automatically authorized to create a key grant for B.

### 1.1. Three Distinct Permission Boundaries

A secure share usually requires all three simultaneously:

1. **Business/data authorization:** which object the owner shared with tenant B, under what scope and duration.
2. **Cryptographic/key authorization:** which principal or recipient key may unwrap/decrypt the corresponding DEK.
3. **Transport/trust authorization:** whether the recipient, endpoint, public key, and session context are authenticated.

Satisfying only one is insufficient. **KMS allowing Unwrap does not mean B may view every record**; a share record in the database likewise does not enable B to decrypt without an appropriate wrapped DEK.

### 1.2. Cross-Tenant Is Not Necessarily Cross-Account

Multiple tenants may share one **cloud account/KMS service** while maintaining separate **namespaces, policies, and key references**. Conversely, two tenants may reside in **separate cloud accounts, regions, clusters, or operational organizations**. Designs must specify both **logical isolation** and **infrastructure isolation**.

## 2. What Is Distributed: Permissions, Key Handles, Wrapped DEKs, or Raw Keys?

The term *key distribution* easily leads to assuming "we must send a key". In fact, there are multiple sharing levels:

| Distributed item | Does recipient get raw secrets? | Example |
|---|---|---|
| **Object access permission** | Not necessarily | Tenant A grants B read access to a doc; service Decrypts and returns authorized data |
| **KMS/HSM operation permission** | Receives no raw KEK/private key | Scoped grant allowing a service to call Unwrap/Decrypt on a specific key |
| **Key ID/handle** | No, if reference only | B knows `keyRef` and calls APIs with valid permissions |
| **Wrapped DEK** | Not plaintext on receipt; can unwrap if granted capability | DEK encrypted specifically for recipient B |
| **Public key/certificate** | Non-secret | A uses B's trusted public key to wrap the DEK |
| **Raw DEK** | Yes | Some apps must hold plaintext DEKs in memory for AES Decrypt |
| **Raw KEK/private key** | Yes, and usually very high impact | Normally **should not be exported/transferred across tenants** |

**Primary goal:** grant the **least capability** for B to open only the shared data, never handing over a root KEK capable of unlocking all of tenant A's DEKs.

### 2.1. Key Ownership Is Not Data Ownership

A SaaS provider may be the **KMS key administrator**, while the tenant is the **data owner**. One key may serve multiple objects/tenants depending on design. Never assume that because tenant A created a key resource they may read every ciphertext encrypted with it; read access must still be enforced at the application/resource layer.

### 2.2. Do Not Transfer Raw Root Keys for "Convenience"

If KEK-A protects millions of tenant A's DEKs, sending raw KEK-A to B potentially lets B unlock **all wrapped DEKs B obtains**, not just one report. A leak at B could impact tenant A's data en masse. Distributing **per-object/permitted-group wrapped DEKs** or a scoped KMS capability narrows the blast radius.

## 3. Security Goals and Threat Model

Designs must clearly specify properties to protect:

- **Confidentiality:** tenant B cannot read unshared data; tenant C cannot read data granted to B.
- **Integrity:** ciphertexts, wrapped DEKs, key references, object IDs, and policies cannot be silently substituted.
- **Authenticity:** A knows the public key belongs to B; B knows the package/authorization comes from a trusted source.
- **Least privilege:** distribution workloads open only the strictly required keys/DEKs and objects.
- **Freshness / replay controls:** grants and messages cannot be reused beyond their expiration/purpose.
- **Isolation & availability:** failures/compromises of one tenant do not cause unbounded risk to other tenants.
- **Auditability:** identify who shared what, with whom, under which key version, and when it was revoked.
- **Lifecycle control:** rotation/revocation/offboarding do not break data for parties still holding valid rights.

| Threat | Example | Core control |
|---|---|---|
| **Tenant impersonation** | Client sets `tenantId=B` directly | Tenant derived from authenticated identity/server-owned mapping |
| **Confused deputy** | Service with broad KMS Decrypt opens A's DEK at C's command | Check object sharing policy before KMS and restrict key operations |
| **Public-key substitution** | Attacker swaps recipient B's public key for their own | Authenticated key registry/PKI, fingerprints, and key versions |
| **Metadata tampering** | Altering `recipientTenant` or `keyRef` in package | Canonical AAD/OAEP label, allowlists, integrity signatures if needed |
| **Cross-tenant KEK leakage** | A sends raw KEK-A to B | Non-exportable KEK, per-recipient wrapped DEK, or KMS grant |
| **Replay of share grant** | Token issued to B reused after revocation | Grant ID, expiry, status, idempotency/replay checks |
| **Overbroad IAM** | B's role has `Decrypt` on all prod keys | Resource-specific policies scoped by recipient and purpose |
| **Key version mismatch** | B uses new private key to unwrap DEK wrapped for old public key | Immutable recipient key IDs/versions and controlled retention |
| **Compromised recipient** | B's host is compromised; attacker steals unwrapped DEK | Shrink scope, expiry, rekey when needed; acknowledge revocation limits |
| **Backup/replication leak** | Old packages remain in DR or logs | Encryption/retention/secure erase where possible |
| **Unauthorized resharing** | B sends plaintext or DEK to C | Policy, contractual controls, trusted execution if appropriate; basic crypto cannot stop copying plaintext |

### 3.1. "Tenant Isolation" Must Be Measured by Effective Permissions

Separating secret prefixes or naming keys `tenant-A-key` **does not guarantee** isolation if a role holds `kms:Decrypt` or `ReadSecret` on all keys. Assessments must inspect **effective IAM/resource grants**, data authorization, and direct access paths bypassing service APIs.

### 3.2. Once B Can Read Data, You Cannot Assume B's Memory Can Be Wiped

Even with strong KMS/HSMs, once tenant B receives **plaintext or a raw DEK**, they can save a copy. Revoking a grant blocks **new accesses across the control boundary**, but cannot erase data B already copied. State this clearly before designing revocation SLAs, sharing contracts, or "cryptographic erasure".

## 4. Architectural Models for Cross-Tenant Key Distribution

No single model is optimal for every SaaS. Four common approaches differ in where plaintext appears, permissions, and cost:

| Model | How it works | Pros | Cons |
|---|---|---|---|
| **A. Server-mediated access** | B calls service; service checks policy then decrypts/streams data | No key material transferred to B; online revocation easier | Service handles plaintext, needing strong trust/IAM/auditing |
| **B. Scoped KMS/HSM grant** | B or B's workload gets permission to invoke key operations on specific resources | Non-exportable keys; centralized auditing | Provider-specific; grants can be broad at key level without object awareness |
| **C. Per-recipient wrapped DEK** | One DEK wrapped separately for each recipient tenant | Object/recipient granularity, supports offline transfers | Post-unwrap B can copy DEK/plaintext; metadata/versioning complex |
| **D. Re-encrypt/copy per tenant** | Creates dedicated data copy and DEK for B | Better lifecycle/key-budget isolation | High CPU, storage, migration, and consistency costs |

A system can combine them: **B uses server-mediated access online**, while exporting an approved **package with wrapped DEK** for offline workflows.

### 4.1. High-Level Selection Flow

```mermaid
flowchart TD
    NEED["Tenant A wants to share object with B"] --> POLICY["Verify owner, object scope, B identity, and purpose"]
    POLICY --> CHOICE{"Does B need to hold decryption capability directly?"}
    CHOICE -->|"No"| PROXY["Service-mediated Decrypt with ACL checks"]
    CHOICE -->|"Yes"| TRUST{"Valid recipient public key / KMS trust?"}
    TRUST -->|"Yes"| WRAP["Create dedicated wrapped DEK for B"]
    TRUST -->|"No"| STOP["STOP: verify identity/key or use another trusted path"]
    POLICY --> GRANT{"Cloud KMS contract supports scoped grants?"}
    GRANT -->|"Yes and fits threat model"| KMS["Can grant narrow KMS operation permission"]
    GRANT -->|"No"| CHOICE
    PROXY --> AUDIT["Audit + lifecycle/expiry"]
    WRAP --> AUDIT
    KMS --> AUDIT
```

**Choosing an approach is not authorization.** Regardless of model, require data owner approval, trusted tenant mapping, and anti-oversharing policies.

## 5. Model A: No Keys Shared, Only Service-Mediated Read Permissions

If B only needs to view a report inside the SaaS portal, you may **never need to distribute DEKs/KEKs to B**:

```text
Tenant B user --> authenticated application API
             --> check A->B share grant for report R
             --> data service uses KMS/HSM to Unwrap DEK-R
             --> AEAD Decrypt R inside trusted service
             --> return authorized fields over TLS to B
```

Advantages:

- A can **revoke the application grant** and block subsequent downloads.
- B receives no raw DEK/KEK, reducing key material copying risks.
- Platform unifies authentication, rate limits, object access, and auditing.

Limitations:

- If B already downloaded plaintext, revoking does not delete that copy.
- The service must hold Unwrap/Decrypt rights, so if compromised it can become a **decryption oracle**.
- Plaintext appears inside the service and transport to B; restrict logging, memory, exports, and caching.

### 5.1. Check Permissions Before Touching KMS

Right sequence:

1. Authenticate B's user/workload.
2. Verify B holds a valid grant for **A's object R**.
3. Block if the grant is expired/revoked or out of scope.
4. Only then use the record's KMS key reference to unwrap.
5. AEAD decrypt and return strictly the data B is authorized to view.

A `KMS Decrypt success` statement does not replace step (2). KMS generally does not know business rules like "B may view only October's report, not the entire payroll".

## 6. Model B: Scoped Cross-Tenant KMS/HSM Grants

In some cross-account/cross-project setups, tenant A or the platform can allow tenant B's principal to **use a KMS key** for a defined set of operations without exporting raw key material.

Aspects to define:

- Does the **Grantor** hold authority to issue grants and authorization from the data owner?
- Which workload identity is the **Grantee principal**, in which account/project/region?
- Does the **Key resource** protect only the shared data?
- Can **Allowed operations** be restricted to Encrypt/Decrypt/GenerateDataKey/Unwrap/Sign per feature?
- Do **Encryption context/grant constraints** support binding object/tenant/purpose in the provider?
- Do effective permissions also arrive via other IAM paths?
- Is there dedicated auditing for grant create/use/revoke, and when does revocation actually take effect?

### 6.1. The Shared KEK Problem

If KEK-A protects DEKs for **all tenant A records**, granting B `Decrypt` on KEK-A can allow B to unwrap **more DEKs than intended** if B obtains the corresponding ciphertexts/wrapped DEKs. Therefore, never treat a key-level KMS grant as equivalent to an **object-level read grant**.

Scope-narrowing options:

- Dedicated KEK for the **shared dataset** or collaboration domain.
- Application broker enforcing object grants before calling KMS.
- KMS constraints on encryption context, **if genuinely enforced by the mechanism** and context cannot be forged by clients.
- Per-recipient wrapped DEKs instead of direct permissions on a broad KEK.

### 6.2. Beware Provider-Specific API/Policy Names

AWS KMS, Azure Key Vault/Managed HSM, Google Cloud KMS, and standalone HSMs have different **semantics** for key grants, ciphertext blobs, cross-account access, exportability, automatic rotation, and authentication context. Never take an example like `kms:Decrypt` or `keyVersion=v3` and assume every provider supports that exact syntax. Base designs on the **API contract of your actual system** and integration tests.

## 7. Model C: One DEK, Multiple Per-Recipient Wrapped DEKs

**Envelope encryption** uses a **DEK (Data Encryption Key)** to encrypt data and a **KEK (Key Encryption Key)** or public key to protect the DEK. When A shares the same ciphertext with B and C, it can create **two separate wrapped copies of the same DEK**:

```mermaid
flowchart TD
    P["Tenant A plaintext document R"] --> AES["AES-GCM Encrypt once using DEK-R"]
    DEK["DEK-R from CSPRNG/KMS"] --> AES
    AES --> DATA["Ciphertext-R + nonce + tag + data AAD"]
    DEK --> W_B["Wrap DEK-R for B's public key/KMS"]
    DEK --> W_C["Wrap DEK-R for C's public key/KMS"]
    W_B --> EB["Envelope slot: recipient B + B-key-v2 + wrappedDEK-B"]
    W_C --> EC["Envelope slot: recipient C + C-key-v1 + wrappedDEK-C"]
    DATA --> STORE["Encrypted object + authorized recipient slots"]
    EB --> STORE
    EC --> STORE
```

Strength: B and C do not need **tenant A's root KEK**, needing only the capability to decrypt **their own** wrapped DEK. Object ciphertext is reused without necessarily duplicating data.

### 7.1. Mandatory Conditions

1. **DEK-R is generated with sufficient entropy and exact algorithm**, e.g., AES-256 per policy.
2. Data ciphertext must use AEAD with **valid nonces**, tags, and object-binding AAD.
3. **B/C public keys are authenticated** before wrapping; never accept keys from an unverified request.
4. Each recipient slot must hold **recipient identity, immutable recipient key ID/version, scheme, wrapped DEK**, and context.
5. Distribution service checks A's grant for the exact object/recipient before creating slots.
6. Tenant B is allowed to **read B's slot**, never arbitrarily grabbing C's slot and calling KMS/Decrypt on C's behalf.
7. Once B unwraps DEK-R and reads plaintext, **deleting B's slot cannot revoke old copies**.

### 7.2. One Ciphertext, Multiple Recipients: Pros and Cons

| Property | Impact |
|---|---|
| Storage size | Avoids duplicating large ciphertexts; adds only wrapped DEK slots |
| Access control | Can select recipients via slots and grants; must still verify business ACLs |
| Rotating B's public key | Normally requires **rewrapping DEK-R for B's new public key** |
| Revoking B | Can stop serving slots/decrypt services in the future; **B may have copied DEK/plaintext** |
| DEK compromise | Can affect all recipients sharing DEK-R |
| Auditing | Must log each slot add/remove and each recipient key version |
| Storage migration | Must update slots atomically or version the container |

### 7.3. Separating Data AAD and Recipient Wrapping Context

If the **data ciphertext** AAD embeds the list `[A,B,C]`, adding D invalidates the old data tag unless re-encrypted. A more rewrap-friendly format is:

- **Data AAD:** domain, object ID, owner tenant, data format version, immutable content revision.
- **Recipient wrap context:** owner tenant, object ID, recipient tenant, recipient key ID/version, purpose, wrap format.
- **Share-grant metadata:** grant ID, expiry, and status belonging to the authorization service; can be signed/authenticated per policy.

This **does not grant B access on its own**: wrap metadata prevents context swapping, while grants must be verified before returning slots or plaintext. **If policy requires binding ACL versions into data ciphertext**, weigh re-encryption/tag updates and trade-offs when grants change.

## 8. Model D: Re-Encrypting Dedicated Data per Tenant

For ultra-sensitive data, A sometimes produces a **dedicated ciphertext copy for B**, using DEK-B and a dedicated metadata domain:

```text
Document R (owner A)
  A's copy: DEK-A-R, ciphertext-A-R, KEK-A wrap
  B's copy: DEK-B-R, ciphertext-B-R, KEK-B/public-key-B wrap
```

Advantages:

- Copy B's DEK cannot decrypt copy A; isolates **key budgets, nonce strategies, rotation, and blast radius**.
- B can apply an independent retention/lifecycle per agreement.
- If B leaks DEK-B, **raw DEK-A is not compromised**.

Limitations:

- Requires decrypting/re-encrypting data, costing CPU, storage, and bandwidth.
- Plaintext passes through a trusted transformer; that boundary must enforce permissions and protect memory/logs.
- If A updates the original, decide **snapshot vs. live sync**; never silently overwrite B's changes.
- Revocation still cannot pull back copies B already holds.

Choose this model when needing **stronger isolation between recipient data copies** or independent data-lifetime policies. Never equate it with creating multiple wrapped DEK slots for **the same DEK**.

## 9. Identifying and Authenticating the Recipient Public Key

When A uses B's public key to wrap a DEK, **confidentiality depends on that public key genuinely belonging to B**. If an attacker swaps B's key for theirs, A encrypts the DEK for the attacker even though RSA-OAEP or KEM executes flawlessly.

### 9.1. Trusted Public Key Sources

Depending on model:

- **PKI/certificate chains:** verify CA signatures, trust anchors, key usage/EKU, validity window, and revocation status where applicable.
- **Tenant key registry:** a mapping `tenantB → recipientKeyId/version → public key fingerprint` governed by identities and approvals.
- **Out-of-band fingerprint verification:** compare fingerprints via an authenticated channel, avoiding trusting the same untrusted channel.
- **Pinning:** pin public keys/fingerprints in an established trust relationship, with a pin-rotation workflow.
- **Federated trust:** organizations use a trust framework with clear issuers, audiences, rotation, and key lifecycles.

**Public keys are not secret, yet their authenticity is paramount.** Self-signed certificates or public keys taken from request bodies do not prove B's identity.

### 9.2. Recipient Identity and Key Version Are Two Independent Fields

Example:

```json
{
  "recipientTenant": "tenant-B",
  "recipientKeyId": "tenant-B/data-receiver-v3",
  "recipientKeyFingerprint": "sha256:<trusted-fingerprint>",
  "recipientKeyPurpose": "DATA_KEY_UNWRAP",
  "recipientKeyStatus": "ACTIVE_FOR_NEW_SHARES"
}
```

After rotation, B may create `data-receiver-v4`, yet old wrapped DEKs under v3 **cannot automatically open with private key v4**. Retain v3 for legacy unwraps per policy or rewrap slots to v4 before destroying v3.

### 9.3. Avoiding TOCTOU in Key Lookups

A **time-of-check to time-of-use** bug:

1. Verify B's public key v3 is valid.
2. Re-lookup `tenant-B/current` after an alias flipped to v4.
3. Wrap with v4 while recording metadata v3.

Systems should **resolve and pin the immutable key ID/fingerprint** for the entire share operation; metadata must describe the **exact key actually used**.

### 9.4. Key Usage Permissions

Never use an **Ed25519 signing public key** as an RSA-OAEP encryption key; never conflate **X25519 key agreement** with **RSA encryption** or **ML-KEM encapsulation**. Recipient key algorithms/schemes must be allowlisted and specified clearly by protocol contracts.

## 10. RSA-OAEP, HPKE/KEM, and Wrapping Path Security

An illustrative approach is **RSA-OAEP** using B's public key to encrypt an **appropriately small DEK**. B uses its matching private key to decrypt the DEK.

Key constraints:

- Choose RSA modulus/key size and **OAEP digest/MGF1 digest** per policy; never rely implicitly on provider defaults.
- RSA-OAEP suits encrypting **short secrets** only; large data should use AES-GCM via a DEK.
- Bind **tenant/object/recipient/key version** in authenticated context/protocols. RSA-OAEP supports `PSource.PSpecified` labels on some APIs; both sides must supply identical bytes on decrypt.
- Never assume **public-key encryption proves the sender**: attackers can also encrypt to B's public key.
- Never return overly detailed padding error diagnostics to external callers; rate-limit and block decryption oracles.

### 10.1. KEM/HPKE Differs From Direct RSA-OAEP

With **HPKE (Hybrid Public Key Encryption)** or standard KEM schemes, the sender encapsulates a secret from the **recipient public key**, using a **KDF/key schedule** to derive AEAD/wrapping keys per protocol. Algorithms and parameter sets must be specified explicitly (e.g., X25519 DHKEM, ML-KEM parameter sets where supported). Never pretend arbitrary public keys can be interchanged across RSA, X25519, and ML-KEM.

**Base KEM does not provide sender authentication.** If B must prove the package came from A, use an **authenticated mode, digital signature, or sender-authenticated protocol**, plus a trust registry. Never build custom KEM protocols by concatenating arbitrary bytes.

### 10.2. Signing a Share Manifest When Sender Authenticity Is Needed

An offline share package may include:

```text
SignedShareManifest
  ownerTenant: A
  recipientTenant: B
  objectId: R
  shareGrantId: G
  recipientKeyId: B-data-v3
  wrappedDekDigest: H(wrappedDEK)
  ciphertextDigest: H(data ciphertext + metadata)
  schemaVersion: 1
  expiresAt: ...
  signature: Sign_A(canonicalManifestBytes)
```

B must **verify the signature using a pre-trusted public key of A** and check grant/expiry/audience. If B trusts a public key embedded in the package itself without a trust chain, the signature does not prove A's identity. A signed manifest also **does not force recipients to delete plaintext after reading**.

### 10.3. Replay and Idempotency

A share-grant token can be replayed. Enforce **grant ID, object revision, audience/recipient, expiry, purpose**, and server-side replay rules. Wrapping the same DEK multiple times with RSA-OAEP produces different wrapped bytes due to randomness; therefore, **idempotency must rely on grant/operation IDs and state**, not byte-comparing wrapped DEKs.

## 11. Versionable Encrypted-Share Package Format

A package sent from A to B should bind **data cipher metadata**, **recipient-specific wrap slots**, and **authorization references**:

```json
{
  "formatVersion": 1,
  "object": {
    "ownerTenant": "tenant-A",
    "objectId": "document-729",
    "objectRevision": 8,
    "dataCipher": "AES-256-GCM",
    "dataNonceB64": "<base64-nonce>",
    "dataCiphertextAndTagB64": "<base64-ciphertext>",
    "dataAadSchema": "share:data:v1"
  },
  "recipientSlot": {
    "recipientTenant": "tenant-B",
    "recipientKeyId": "tenant-B/data-receiver-v3",
    "wrapScheme": "RSA-OAEP-SHA256-MGF1SHA256",
    "wrapContextSchema": "share:wrap:v1",
    "wrappedDekB64": "<base64-wrapped-dek>"
  },
  "authorization": {
    "shareGrantId": "grant-9918",
    "grantRevision": 4,
    "expiresAt": "2026-12-31T00:00:00Z",
    "purpose": "approved-document-review"
  }
}
```

Angle-bracket values are placeholders only. Production packages need **canonical serialization, maximum field lengths, algorithm allowlists, authenticated metadata, and sender trust**. Never accept raw `recipientKeyId` or `shareGrantId` from clients as proof of owner approval.

### 11.1. What Is Encrypted, and What Is Only Authenticated?

| Field | Needs confidentiality? | Needs integrity/authentication? |
|---|---|---|
| Data plaintext | Yes | Yes |
| Data ciphertext | Not necessarily | **Yes**, via AEAD tag |
| Wrapped DEK | Not a raw secret | **Yes** scheme/context binding; prevent swapping |
| Nonce | Not secret | Must be accurate, processed in AEAD |
| Owner/recipient IDs | Usually metadata | **Yes** in AAD/manifest/policy |
| Recipient public key | Not secret | **Yes**, must bind to trusted identity |
| Recipient private key / raw DEK | **Yes** | Strictly protect confidentiality and usage rights |
| Grant ID/expiry | Usually not secret | **Yes**: must come from trusted authorization service |

### 11.2. Format Version Differs From Key Version

Distinguish:

- `formatVersion`: how the package is serialized.
- `dataCipherFormat`: nonce/tag/AAD layout.
- `recipientKeyId`: version of B's public/private key.
- `wrappingSchemeVersion`: wrapping algorithm/parameter suite.
- `shareGrantRevision`: lifecycle of **sharing permissions**, not key material versions.

A single shared `version: 3` field easily causes bugs when only one layer changes.

## 12. Encryption Context and AAD in Cross-Tenant Distribution

**AAD (Additional Authenticated Data)** binds non-secret metadata to ciphertext. In multi-recipient architectures, separate **data AAD** from **wrap AAD**:

```text
Data AAD:
  domain = "share:data:v1"
  ownerTenant = A
  objectId = R
  objectRevision = 8

Wrapped DEK context for B:
  domain = "share:wrap:v1"
  ownerTenant = A
  recipientTenant = B
  objectId = R
  recipientKeyId = B-data-v3
```

Reason: to add recipient C or rotate B's public key, we can **rewrap the same DEK**, without altering data ciphertext merely because the recipient list changed. If data AAD held a **mutable recipient list**, every ACL update would break the old data tag unless re-encrypted/retagged.

### 12.1. Canonical Encoding

Do not concatenate `owner + recipient + object` without delimiters because `"ab"+"c"` and `"a"+"bc"` match identically. Use canonical serialization or **length prefixes** (e.g., each field encoded as length + UTF-8 bytes) with versioning. When changing Unicode normalization/serialization, retain old decoders long enough to read historical packages.

### 12.2. AAD Does Not Replace ACLs

If an attacker can create a new ciphertext with AAD `tenant=B`, the tag will still validate. Therefore:

1. Authenticate caller.
2. Authorize object/share grant.
3. Resolve key reference from trusted registry.
4. Only then invoke KMS/HSM and AEAD.

A caller-supplied metadata field does not become policy simply because it is named `encryptionContext`.

### 12.3. What If a Key-Wrap Scheme Does Not Support AAD?

Not all wrapping primitives offer AAD like AES-GCM. You can:

- Use an **authenticated envelope format/manifest** binding key ID/recipient/object.
- If the scheme supports a standard **label/context** (e.g., RSA-OAEP labels), follow the exact scheme contract.
- Use **HPKE authenticated info/AAD** per API and suite.
- Maintain server-side policy mapping and reject wraps of unknown origin.

Never "tack on AAD" via an unchecked hash step or by tampering with opaque provider encrypted blobs.

## 13. Sharing Over APIs and Networks: TLS Alone Cannot Prove Authorization

When packages/wrapped DEKs cross the network:

- **TLS** protects transport and authenticates endpoints per configured trust.
- **mTLS** authenticates both ends at connection level; **tenant mapping** must still be verified.
- **OIDC/JWT/workload identity** can carry issuer/audience/subject/tenant claims, yet claims must never be trusted without verifying signatures and issuers.
- **Resource authorization** checks the share grant and object right at the API, not merely "logged in".
- **KMS/HSM IAM** constrains Unwrap/Decrypt and key scopes after the API allows.
- **Auditing** combines caller identity, grant ID, key version, and outcome.

### 13.1. Avoid "Decrypt by Arbitrary Key ID"

Anti-example API:

```text
POST /tenant-share/decrypt
{
  "tenantId": "B",
  "keyId": "kms://some-key",
  "encryptedDEK": "...",
  "ciphertext": "..."
}
```

If the backend has IAM permission to decrypt multiple keys, callers can exploit it as a **cross-tenant decryption oracle**. APIs should accept **verified `objectId` or `grantId`**, load metadata from server-controlled sources, and decrypt only authorized objects.

### 13.2. Better API Pattern

```text
POST /shares/{shareGrantId}/accept
  -> authenticate tenant B's user/workload
  -> verify shareGrantId belongs to B, current and approved
  -> retrieve A-owned object R from trusted registry
  -> validate recipient key identity/version
  -> prepare B-specific wrapped DEK or broker access
  -> audit acceptance with correlation ID

GET /shares/{shareGrantId}/content
  -> repeat authz/expiry check
  -> return only authorized ciphertext slot or plaintext
```

An **accepted** grant does not mean permanent download permission; re-verify expiry/revocation and scope on every sensitive access.

## 14. Share Grant Lifecycle: Approve First, Wrap Later

In multi-tenant sharing systems, generating a wrapped DEK or KMS grant must tie to an approved **business sharing grant**.

Illustrative state machine:

```mermaid
stateDiagram-v2
    [*] --> Requested: Owner A proposes sharing object
    Requested --> Approved: Verify owner/recipient/purpose
    Requested --> Rejected: Fails policy
    Approved --> Prepared: Verify recipient public key/KMS
    Prepared --> Active: Wrap DEK / create scoped grant and verify
    Active --> Expired: TTL elapsed
    Active --> Revoked: Owner/incident revokes
    Active --> Suspended: Anomaly/compromise
    Suspended --> Revoked: Not recoverable
    Suspended --> Active: Approved reactivation if still safe
    Active --> Migrating: Recipient key rotation / rewrap
    Migrating --> Active: Verified and committed
    Revoked --> [*]
    Expired --> [*]
```

**State machines express business logic only**; KMS providers may have different grant states and revocation lag. Reconcile both permission layers.

### 14.1. Minimum Fields for a Grant

| Field | Meaning |
|---|---|
| `grantId` and revision | Identity/idempotency and overwrite protection |
| `ownerTenant` | Tenant authorized to share |
| `recipientTenant` | Authenticated receiving tenant |
| `objectId/objectRevision` | Exact dataset shared, avoiding oversharing |
| `allowedPurpose/actions` | View/download/processing strictly per policy |
| `recipientKeyId/version` | Trusted recipient public key/KMS key |
| `notBefore/expiresAt` | Validity window, limiting replay |
| `approver/approvalDigest` | Who approved the exact scope |
| `status` | Requested, Active, Suspended, Revoked, Expired |
| `policyVersion` | Policy applied at transfer time |

Never store **raw DEKs** or recipient private keys in grant records. Grant metadata may also contain sensitive organizational info requiring proper IAM/auditing.

### 14.2. Distribution Transaction Sequence

```mermaid
sequenceDiagram
    participant UA as Owner/user A
    participant S as Share service
    participant P as Trusted policy & key registry
    participant K as KMS/HSM
    participant B as Workload tenant B
    UA->>S: Request sharing object R to B
    S->>P: Authorize owner + recipient + purpose
    P-->>S: Approved grant G + trusted recipient key-v3
    S->>K: Authorized access to DEK-R / Rewrap for B
    K-->>S: B-specific wrapped DEK or provider grant
    S->>P: Commit grant, key reference, revision
    P-->>S: ACTIVE, confirmed
    S-->>B: Notification with grant ID, not raw KEK
    B->>S: Authenticate + request G package
    S->>P: Check ACTIVE/expiry/object/resource ACL
    P-->>S: ALLOW only for B and object R
    S-->>B: Encrypted package + B's wrapped DEK
    Note over B: B uses its authorized private key/KMS and validates tags
```

### 14.3. Handling Partial States

Suppose KMS generated a wrapped DEK for B yet committing the ACTIVE grant to the database failed. B **must not receive the package** merely because wrapped bytes sit at an unprotected object storage path. Require:

- **Prepare → Verify → Commit** with expected grant revision.
- Non-public pending artifacts with TTL and cleanup.
- **Idempotency keys** so retries neither create duplicate grants nor expose keys to the wrong tenant.
- If a KMS grant was issued yet commit failed, **revoke/compensate** per provider.
- Audit **PENDING/FAILED/INDETERMINATE** states rather than lumping them into SUCCESS.

### 14.4. Scope Changes Require Fresh Approval

A grant saying "B may read document R for 7 days" never grants B permission to "read all of A's documents for 90 days". When modifying owner, recipient, object set, key scope, purpose, or duration, tie to a new approval version; never let operators extend deadlines via raw database edits.

## 15. Recipient Key Rotation and Wrapped DEK Versions

Tenant B may rotate its private recipient key from `B-key-v3` to `B-key-v4`. Packages already wrapped under public key `v3` still require **private key `v3`** unless rewrapped.

### 15.1. Rotation Plan

1. B generates recipient key `v4` in an approved source/device, setting proper key usage and non-exportability as needed.
2. B publishes public key `v4` via a **trusted registry/PKI**, with timestamp and appropriate proof-of-possession/verification.
3. A/Share service verifies `v4`, pins fingerprint, and checks trust/algorithm.
4. **New shares** go to B under `v4`.
5. For older shares under `v3`, decide whether to **retain `v3` for legacy decrypt** or rewrap DEKs to `v4` per retention/compromise policy.
6. Rewrap with authorization, transactions/CAS, and verification; update each slot's actual `keyRef`.
7. Retire/destroy `v3` only when inventory/DR/backups have no remaining dependencies or retention ends.

### 15.2. Never Just Rename Metadata

Wrong:

```text
recipientKeyId: B-key-v3
wrappedDEK: RSA-OAEP_encrypt(public-v3, DEK)

UPDATE recipientKeyId = B-key-v4
-- wrappedDEK is still ciphertext for v3: private-v4 cannot open it.
```

Right: **generate an actual new wrapped DEK for `v4`**, then commit `wrappedDEK/keyId/wrapScheme/context` atomically.

### 15.3. Multiple Recipients and DEK Versions

When the same `DEK-R` is issued to B and C:

- B rotating private key `v3→v4` can rewrap **only B's slot**.
- C's slot can keep key `C-v1` until its rotation deadline.
- Data ciphertext stays unchanged if `DEK-R` and data AAD remain stable.
- Yet **exposure of `DEK-R`** compromises **all** recipient slots, not only B.

For KMS-grant sharing, rotation may involve updating recipient principals/IAM or key references rather than public-key wrapping. Never apply the term "rotate public key" to a symmetric KMS key that has no public key.

## 16. Revocation and Offboarding: What Can Be Revoked, and What Cannot?

This is the most critical section for avoiding false expectations.

### 16.1. Three Levels of Revocation

| Measure | What does it block? | What does it NOT guarantee? |
|---|---|---|
| **Revoke application share grant** | Future fetches via grant-enforcing APIs | Previously downloaded plaintexts or packages at B |
| **Revoke KMS operation grant** | New KMS calls via that principal/grant per provider semantics | Raw DEKs/plaintexts that already left KMS; other IAM paths |
| **Delete recipient wrapped-DEK slot** | B cannot retrieve new slots from A-controlled storage | Copies of the slot + private key or cached DEKs B already holds |
| **Re-encrypt object with new DEK** | Blocks old DEK from opening **new ciphertext versions** | Old plaintexts/ciphertexts B already saved |
| **Destroy A-managed key material** | Can achieve crypto-erasure for dependent data if no copies remain | Does not delete already-exported plaintexts/raw keys |

### 16.2. Revocation Is Effective in the Online-Access Model

With the **server-mediated** model, B never possesses the DEK; A revokes the grant and the API stops serving data. This generally offers **stronger future access control**, even though it cannot erase files B already downloaded.

With **offline** packages containing wrapped DEKs for B's private key, B can hold both package and private key, so server-side revocation **does not stop B from decrypting copies already in hand**.

### 16.3. Offboarding Tenant B

A workflow may include:

1. Halt issuing new share grants to B.
2. Revoke B's API tokens, workload IAM roles, and KMS grants.
3. Hide/remove B-recipient slots from online stores.
4. Identify objects shared with B that need **rekeying/re-encrypting** to protect future versions.
5. Scrub tenant-scoped caches, snapshots, and backups within **A/platform-controlled scope**.
6. Send notices and enforce B's data retention/deletion obligations per contract/law.
7. Audit that B can no longer make API/Unwrap calls; **do not claim all copies at B were erased**.

### 16.4. Conditional Crypto-Erasure

If **all** copies of the DEK, wrapped DEKs, and key material capable of opening data are destroyed via controlled mechanisms, remaining ciphertexts become practically unreadable. However, if B received a raw DEK or plaintext, or unpurged backups/escrow exist, claiming "fully crypto-shredded" **is unfounded**.

## 17. Key Compromise and Response When a Tenant Is Compromised

### 17.1. Tenant B's Private Key Is Exposed

If private key `B-v3` leaks, attackers can open wrapped DEKs destined for `B-v3` that they hold or capture. Workflow:

1. Isolate compromised workloads/credentials; revoke grants/API access.
2. Identify **share packages/objects** using `recipientKeyId` `B-v3`.
3. Assess whether attackers obtained wrapped DEKs and corresponding data ciphertexts.
4. Generate key pair `B-v4` in a secure boundary; verify/publish via registry.
5. **Rewrap** for `B-v4` for future access, without assuming rewrap removes `v3` exposure risk.
6. If DEKs or plaintexts may have leaked, evaluate **re-encrypting with a new DEK**, historical data, and breach notification duties.
7. Preserve evidence, audit, and check whether other trust bindings were tampered with.

### 17.2. Tenant A's Sharing Service Is Compromised

When a service permitted to unwrap A's DEKs is compromised:

- Attackers can call KMS as a **decryption oracle** if application authorization is weak.
- Restrict principals/IAM, block requests, and inspect key-use logs, actors, and object scopes.
- Never just rotate service credentials and assume no leak: **DEKs/plaintexts may have been copied**.
- Check integrity of key registries and public-key mappings: attackers might swap B's key for their own.

### 17.3. Shared KEK Compromise

If a KEK shared across tenants is exposed, the blast radius can be huge. **Rewrapping** DEKs to a new KEK is a control-plane recovery step; if attackers already unwrapped DEKs or hold old ciphertexts+wrapped DEKs, consider **replacing DEKs/re-encrypting data**, tracing copies, and assessing cross-tenant impact.

### 17.4. What Do Digital Signatures Help—and Not Help—With?

A **signed manifest** lets B verify package origin if A's public signing key is trusted, and detects metadata tampering. Yet it:

- Does not stop attackers from **copying plaintext** after B decrypts.
- Does not establish **user A had permission to share**; requires bound business approval.
- Does not replace TLS/authentication or object authorization.
- A valid signature under a key not bound to A's trusted identity proves nothing about the issuer.

## 18. Rotation, Rewrap, and Re-Encrypt in Multi-Tenant Environments

Three transitions often confused:

| Operation | DEK material | Wrapped DEK/recipient slot | Data ciphertext |
|---|---|---|---|
| **Rotate recipient private/public key** | Can stay unchanged | Rewrap B's slot for `B-v4` | Can stay unchanged |
| **Rotate A/B's KEK** | Can stay unchanged | Rewrap under new KEK | Can stay unchanged |
| **Revoke app grant** | Unchanged | Can remove new slot from store | Old copies unchanged |
| **Re-encrypt per recipient** | **New DEK** | Create new slot/KEK | **New ciphertext** |
| **Re-encrypt entire object** | **New DEK** | Recreate slots for still-authorized recipients | **New ciphertext** |

### 18.1. Never "Rename Key Version"

Switching alias `currentRecipientKey` from `v3` to `v4` does not turn old wrapped DEKs into ciphertexts for `v4`. Perform the actual cryptographic operation and update metadata atomically.

### 18.2. Data AAD and Rotation Planning

To rewrap recipient slots without altering data ciphertext, data AAD must not depend on **recipient key versions or changing recipient lists**. Mutable metadata like expiry/grant revisions can be bound via **authenticated manifests or dedicated wrap context** and verified at access time.

### 18.3. DEK Reuse and Nonce Budgets

If one DEK AES-GCM encrypts multiple revisions, enforce **unique nonces per encryption under the same key** and track key budgets across **all writers/regions**. Adding a recipient slot is not a new data encryption; however, re-encrypting an update under the same DEK needs a valid nonce. If nonce reuse occurs, **rotating KEKs or recipient public keys does not fix** the risk to data ciphertexts.

### 18.4. Multi-Worker Migrations

Worker 1 reads grant revision 12 and rewraps for `B-v4`; Worker 2 revokes the grant at revision 13. Worker 1 **must not overwrite a revoked grant with an ACTIVE `v4` slot**. Enforce **CAS/transactions** over grant + recipient key version + object revision, or a race-free protocol.

```text
Read: grant G revision=12, ACTIVE, recipientKey=B-v3
Prepare: new wrappedDEK for B-v4
Commit if grant G revision==12 and status==ACTIVE

If conflict:
  re-read G
  if REVOKED -> discard pending slot, no activation
  if KEY_CHANGED -> validate and retry under new approved plan
```

Never consider a job successful as a finished migration without **readback verification and accurate effective state**.

## 19. Cross-Account, Multi-Region, BYOK, and Data Residency

A platform may serve tenant A in one geographic region and B in another. Cross-tenant distribution then also involves **key material provenance, KMS authority, cross-region capability, and data-movement limits**.

### 19.1. Cross-Account Does Not Mean Sharing Raw Material

Two cloud accounts can establish trust/IAM and key resource policies permitting authorized principals to call specific KMS operations on keys managed by A, **if supported by the provider**. This does not automatically export key bytes.

Design questions:

- Is B granted permissions via **resource policy/grants, cross-account IAM**, or a broker service?
- Is the key backed by **provider-managed material** or BYOK/imported material?
- Does the provider support using **data key encrypted blobs** across accounts/regions?
- If key A is disabled/destroyed or account A is locked, can B still decrypt stored data?
- How does tenant A have **authority to revoke new calls** yet cannot erase externally exported caches/plaintexts?

### 19.2. Multi-Region and Key Replication

Never assume copying `keyId=foo` to Region B creates **the same key material**. Some KMS platforms offer multi-region keys or supported replicas; others do not. If B needs keys in another region:

1. Select a provider-documented model: replica keys, recipient-specific wrapping, or re-encryption.
2. Confirm laws/data residency allow **ciphertexts, wrapped DEKs, and secret material** to reside/move as planned.
3. Track **region/account/key version** mappings accurately; never infer versions from aliases.
4. Test DR when Region A is unavailable, including provider/IAM and business grants.
5. Never copy raw KEKs outside HSMs merely for cross-region convenience.

### 19.3. BYOK/HYOK and Tenant Control

**BYOK (Bring Your Own Key)** lets tenants import/supply key material per provider capabilities; **HYOK (Hold Your Own Key)** typically emphasizes keeping keys outside the platform. Exact interpretations vary by product and contract; never deduce assurance levels from the model name alone.

Mandatory questions:

- Who holds **raw material/backups** and can revoke/delete?
- Who can call **Unwrap/Decrypt/Sign** and potentially abuse keys despite non-exportability?
- When B needs A's shared data, whose key (A's or B's) applies within which boundary?
- If A withdraws keys, how might exported ciphertexts of A/B persist?
- Do rotation/restore/DR workflows depend on an external tenant-operated HSM?

### 19.4. Key Transport Differs From Data Residency

Even though a wrapped DEK is not plaintext, it remains **encrypted key material** subject to data-movement policies/contracts. Never assume "it's encrypted so it can move anywhere". Classify **plaintext, ciphertext, wrapped keys, key metadata, and trust evidence** per applicable rules.

## 20. Inventory, Auditing, and Operational Responsibilities

Cross-tenant distribution creates **long-lived links** among objects, owners, recipients, key versions, and grants. Without an inventory, knowing whom to update during key rotation or tenant offboarding is hard.

### 20.1. Inventory Metadata for a Share

| Category | Information to manage |
|---|---|
| **Object** | Object ID, owner tenant, immutable object revision, retention |
| **Business grant** | Grant ID, recipient tenant, allowed purpose, start/end, status |
| **Data crypto** | DEK ID/generation, AEAD format, nonce/key budget if DEK reused |
| **Recipient wrap** | Recipient key ID/version, wrap suite, wrapped DEK digest/reference |
| **Key provenance** | Public key trust source, material generated/importedAt if available |
| **Permissions** | KMS principal, grant/resource policy version, effective scope |
| **Migration** | Current/old slots, rewrap status, idempotency/operation IDs |
| **Audit** | Request identity, approvals, producer/consumer events, correlation ID |
| **Dependencies** | Backups, offline packages, DR, delayed messages, known third-party copies |

Never build an "inventory" by storing all **plaintext DEKs/KEKs/private keys** in a summary table; that creates a massive secret-exposure target.

### 20.2. Illustrative Audit Event

```json
{
  "eventType": "CROSS_TENANT_KEY_DISTRIBUTION",
  "timestamp": "2026-11-28T09:40:00Z",
  "operation": "ADD_RECIPIENT_WRAPPED_DEK",
  "ownerTenant": "tenant-A",
  "recipientTenant": "tenant-B",
  "objectReference": "document-729",
  "shareGrantId": "grant-9918",
  "grantRevision": 4,
  "recipientKeyId": "tenant-B/data-receiver-v3",
  "dataCipherFormat": "AES-256-GCM",
  "wrapSuite": "RSA-OAEP-SHA256-MGF1SHA256",
  "actorIdentity": "share-service-prod",
  "approvalReference": "approval-305",
  "result": "SUCCESS",
  "rawDekLogged": false
}
```

This is an illustrative event; do not claim any real provider uses these exact field names. **Never log raw DEKs, KEKs, private keys, plaintext objects, bearer tokens, or unredacted sensitive wrapped-key context.** Tenant/record IDs in audits may still require access controls.

### 20.3. Signals Requiring Monitoring

| Signal | What to investigate |
|---|---|
| Wrapped DEK generated for tenant lacking a grant | Bypassed business authorization |
| Recipient public key/fingerprint changed outside change window | Key substitution, registry compromise |
| Sudden spike in KMS Unwrap/Decrypt by service | Decryption oracle or runaway job |
| Spike in cross-tenant AccessDenied | IAM drift, tenant mismatch, probing |
| Package carries a retired recipient key ID | Stale cache, broken rollout |
| Grant revoked while API still serves slots | Stale cache/replica, race, or missing enforcement |
| Multiple unexplained ACTIVE versions for same grant | Rotation race, duplication |
| B granted access to key protecting all of A's objects | Overbroad KMS grant |
| Rewrap jobs failing after key rotation | Key version mismatch, wrong context, lost updates |
| Tenant offboarded yet KMS grant remains | IAM orphan and compliance gap |

### 20.4. Minimal RACI

| Activity | Tenant A owner | Tenant B recipient | Platform operator | Security approver |
|---|---|---|---|---|
| Approve object to share | **A** | C | R executes | C per risk |
| Publish recipient public key | C verifies | **A/R** for B's key | R maintains registry | C |
| Create B-specific wrap/grant | A for business scope | I | **R** per plan | C/approve if sensitive |
| Verify decryption at B | I | **R** | C | I |
| Rotate B's key | I/sync | **A/R** | R assists migration | C |
| Offboarding/revoke | **A** | I | **R** enforcement and audit | C |
| Cross-tenant compromise investigation | C/R | C/R | R containment | **A** per incident policy |

RACI is a reference guide. **Actual authority depends on contracts and governance models**; never assume the platform can unilaterally grant data-sharing rights on a tenant owner's behalf.

## 21. Java 17: Demonstrating AES-GCM + Per-Tenant RSA-OAEP Wrapped DEK

The self-contained example below simulates:

1. Tenant A holds document D and a **random DEK**.
2. Data is encrypted using **AES-256-GCM** with data AAD binding owner/object/revision.
3. The DEK is wrapped using **RSA-OAEP (SHA-256, MGF1-SHA-256)** separately for owner A and granted tenant B.
4. When B reads, the program checks the **grant/recipient slot**, uses private key `B-v1`, and verifies the GCM tag.
5. When B rotates to `B-v2`, an authorized service **rewraps B's slot** without modifying data ciphertext.
6. When the grant is revoked, **service-mediated reads are denied**, even though B might have previously saved plaintext.

**Critical limitations:** the example holds RSA private keys inside the demo process memory, does not connect to KMS/HSM, does not authenticate users via IdP, and lacks persistent ACLs/audits or transactions. In production, **private keys/KEKs may need to reside inside HSM/KMS**, public keys must be verified from registries, and business approvals enforced by independent services. This code **is not a production data-sharing protocol**.

```java
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.OAEPParameterSpec;
import javax.crypto.spec.PSource;
import javax.crypto.spec.SecretKeySpec;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.Key;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.spec.MGF1ParameterSpec;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public final class CrossTenantKeyDistributionDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final String AES_GCM = "AES/GCM/NoPadding";
    private static final String RSA_OAEP =
            "RSA/ECB/OAEPWithSHA-256AndMGF1Padding";

    record TrustedRecipientKey(
            String tenant, String keyId, PublicKey publicKey) {}

    record RecipientSlot(
            String recipientTenant,
            String recipientKeyId,
            byte[] wrappedDek) {}

    record EncryptedPackage(
            String ownerTenant,
            String objectId,
            long objectRevision,
            byte[] dataNonce,
            byte[] ciphertextWithTag,
            Map<String, RecipientSlot> slots) {}

    // Simulates trust registry. Production must verify public key,
    // fingerprint, key purpose, version, and publishing provenance.
    static final class TrustedKeyRegistry {
        private final Map<String, TrustedRecipientKey> keys =
                new HashMap<>();

        private static String lookupKey(String tenant, String keyId) {
            return tenant + "/" + keyId;
        }

        void register(TrustedRecipientKey key) {
            String lookup = lookupKey(key.tenant(), key.keyId());
            if (keys.putIfAbsent(lookup, key) != null) {
                throw new IllegalArgumentException(
                        "Key identity already registered");
            }
        }

        TrustedRecipientKey require(String tenant, String keyId) {
            TrustedRecipientKey found =
                    keys.get(lookupKey(tenant, keyId));
            if (found == null) {
                throw new SecurityException("Recipient key not trusted");
            }
            return found;
        }
    }

    // Simulates ACL from trusted database. Never accept client-asserted
    // tenantId/grant as proof of approval.
    static final class ShareGrants {
        private final Set<String> active = new HashSet<>();

        private static String key(
                String owner, String objectId, String recipient) {
            return owner + "|" + objectId + "|" + recipient;
        }

        void approve(String owner, String objectId, String recipient) {
            active.add(key(owner, objectId, recipient));
        }

        void revoke(String owner, String objectId, String recipient) {
            active.remove(key(owner, objectId, recipient));
        }

        void require(String owner, String objectId, String recipient) {
            if (!owner.equals(recipient)
                    && !active.contains(key(owner, objectId, recipient))) {
                throw new SecurityException("Share grant not active");
            }
        }
    }

    // Canonical length-prefix makes field combinations unambiguous.
    static byte[] context(String... fields) {
        byte[][] bytes = new byte[fields.length][];
        int size = 0;
        for (int i = 0; i < fields.length; i++) {
            bytes[i] = fields[i].getBytes(StandardCharsets.UTF_8);
            size += 4 + bytes[i].length;
        }
        ByteBuffer out = ByteBuffer.allocate(size);
        for (byte[] field : bytes) {
            out.putInt(field.length);
            out.put(field);
        }
        return out.array();
    }

    static byte[] dataAad(EncryptedPackage p) {
        return context(
                "share:data:v1", p.ownerTenant(), p.objectId(),
                Long.toString(p.objectRevision()));
    }

    static byte[] wrapLabel(
            EncryptedPackage p, String tenant, String keyId) {
        return context(
                "share:wrap:v1", p.ownerTenant(), p.objectId(),
                Long.toString(p.objectRevision()), tenant, keyId);
    }

    static Cipher rsaCipher(
            int mode, Key key, byte[] contextLabel) throws Exception {
        Cipher cipher = Cipher.getInstance(RSA_OAEP);
        OAEPParameterSpec parameters = new OAEPParameterSpec(
                "SHA-256", "MGF1", MGF1ParameterSpec.SHA256,
                new PSource.PSpecified(contextLabel));
        cipher.init(mode, key, parameters);
        return cipher;
    }

    static byte[] nonce() {
        byte[] n = new byte[12]; // 96-bit AES-GCM nonce.
        RNG.nextBytes(n);
        return n;
    }

    static RecipientSlot wrapFor(
            EncryptedPackage p,
            TrustedRecipientKey recipient,
            byte[] rawDek) throws Exception {
        Cipher cipher = rsaCipher(
                Cipher.ENCRYPT_MODE, recipient.publicKey(),
                wrapLabel(p, recipient.tenant(), recipient.keyId()));
        return new RecipientSlot(
                recipient.tenant(), recipient.keyId(),
                cipher.doFinal(rawDek));
    }

    static byte[] unwrapFor(
            EncryptedPackage p,
            String tenant,
            PrivateKey recipientPrivateKey,
            TrustedKeyRegistry trust,
            ShareGrants grants) throws Exception {
        // Object permissions must be checked BEFORE decryption.
        grants.require(p.ownerTenant(), p.objectId(), tenant);
        RecipientSlot slot = p.slots().get(tenant);
        if (slot == null || !slot.recipientTenant().equals(tenant)) {
            throw new SecurityException("Recipient slot unavailable");
        }
        trust.require(tenant, slot.recipientKeyId());

        Cipher cipher = rsaCipher(
                Cipher.DECRYPT_MODE, recipientPrivateKey,
                wrapLabel(p, tenant, slot.recipientKeyId()));
        byte[] rawDek = cipher.doFinal(slot.wrappedDek());
        if (rawDek.length != 32) {
            Arrays.fill(rawDek, (byte) 0);
            throw new SecurityException("Unexpected DEK length");
        }
        return rawDek;
    }

    static EncryptedPackage create(
            String owner,
            String objectId,
            long revision,
            byte[] plaintext,
            TrustedRecipientKey ownerKey,
            TrustedRecipientKey recipientKey,
            ShareGrants grants) throws Exception {
        if (!owner.equals(ownerKey.tenant())) {
            throw new SecurityException("Wrong owner key");
        }
        grants.require(owner, objectId, recipientKey.tenant());

        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        SecretKey dek = generator.generateKey();
        byte[] rawDek = dek.getEncoded(); // Demo only.
        try {
            byte[] dataNonce = nonce();
            EncryptedPackage metadata = new EncryptedPackage(
                    owner, objectId, revision, dataNonce,
                    new byte[0], Map.of());
            Cipher dataCipher = Cipher.getInstance(AES_GCM);
            dataCipher.init(
                    Cipher.ENCRYPT_MODE,
                    new SecretKeySpec(rawDek, "AES"),
                    new GCMParameterSpec(128, dataNonce));
            dataCipher.updateAAD(dataAad(metadata));
            byte[] ciphertext = dataCipher.doFinal(plaintext);

            EncryptedPackage base = new EncryptedPackage(
                    owner, objectId, revision, dataNonce,
                    ciphertext, Map.of());
            RecipientSlot ownerSlot = wrapFor(
                    base, ownerKey, rawDek);
            RecipientSlot recipientSlot = wrapFor(
                    base, recipientKey, rawDek);
            return new EncryptedPackage(
                    owner, objectId, revision, dataNonce, ciphertext,
                    Map.of(
                            owner, ownerSlot,
                            recipientKey.tenant(), recipientSlot));
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    static byte[] read(
            EncryptedPackage p,
            String authenticatedTenant,
            PrivateKey recipientPrivateKey,
            TrustedKeyRegistry trust,
            ShareGrants grants) throws Exception {
        byte[] rawDek = unwrapFor(
                p, authenticatedTenant, recipientPrivateKey,
                trust, grants);
        try {
            Cipher cipher = Cipher.getInstance(AES_GCM);
            cipher.init(
                    Cipher.DECRYPT_MODE,
                    new SecretKeySpec(rawDek, "AES"),
                    new GCMParameterSpec(128, p.dataNonce()));
            cipher.updateAAD(dataAad(p));
            return cipher.doFinal(p.ciphertextWithTag());
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    static EncryptedPackage rewrapForNewRecipientKey(
            EncryptedPackage old,
            TrustedRecipientKey newRecipientKey,
            PrivateKey ownerPrivateKey,
            TrustedKeyRegistry trust,
            ShareGrants grants) throws Exception {
        grants.require(
                old.ownerTenant(), old.objectId(),
                newRecipientKey.tenant());

        // Fake migration: owner opens DEK via its own slot.
        // Production prefers KMS/HSM rewrap without exposing raw DEKs.
        byte[] rawDek = unwrapFor(
                old, old.ownerTenant(),
                ownerPrivateKey, trust, grants);
        try {
            RecipientSlot updated = wrapFor(
                    old, newRecipientKey, rawDek);
            Map<String, RecipientSlot> next =
                    new HashMap<>(old.slots());
            next.put(newRecipientKey.tenant(), updated);
            // Data ciphertext/nonce remain unchanged.
            return new EncryptedPackage(
                    old.ownerTenant(), old.objectId(),
                    old.objectRevision(), old.dataNonce(),
                    old.ciphertextWithTag(), Map.copyOf(next));
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    static KeyPair createRsaKeyPair() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072, RNG);
        return generator.generateKeyPair();
    }

    public static void main(String[] args) throws Exception {
        KeyPair ownerKeys = createRsaKeyPair();
        KeyPair bV1 = createRsaKeyPair();
        KeyPair bV2 = createRsaKeyPair();
        TrustedKeyRegistry trust = new TrustedKeyRegistry();
        TrustedRecipientKey ownerRef = new TrustedRecipientKey(
                "tenant-A", "A-receiver-v1", ownerKeys.getPublic());
        TrustedRecipientKey bRef1 = new TrustedRecipientKey(
                "tenant-B", "B-receiver-v1", bV1.getPublic());
        TrustedRecipientKey bRef2 = new TrustedRecipientKey(
                "tenant-B", "B-receiver-v2", bV2.getPublic());
        trust.register(ownerRef);
        trust.register(bRef1);
        trust.register(bRef2);

        ShareGrants grants = new ShareGrants();
        grants.approve("tenant-A", "doc-17", "tenant-B");

        byte[] plaintext =
                "Shared demo document".getBytes(StandardCharsets.UTF_8);
        EncryptedPackage first = create(
                "tenant-A", "doc-17", 1, plaintext,
                ownerRef, bRef1, grants);

        byte[] bReadV1 = read(
                first, "tenant-B", bV1.getPrivate(), trust, grants);
        System.out.println("B-v1 reads: "
                + Arrays.equals(plaintext, bReadV1));
        Arrays.fill(bReadV1, (byte) 0);

        EncryptedPackage moved = rewrapForNewRecipientKey(
                first, bRef2, ownerKeys.getPrivate(), trust, grants);
        System.out.println("B new key ID: "
                + moved.slots().get("tenant-B").recipientKeyId());
        System.out.println("Data ciphertext unchanged: "
                + Arrays.equals(
                        first.ciphertextWithTag(),
                        moved.ciphertextWithTag()));

        byte[] bReadV2 = read(
                moved, "tenant-B", bV2.getPrivate(), trust, grants);
        System.out.println("B-v2 reads: "
                + Arrays.equals(plaintext, bReadV2));
        Arrays.fill(bReadV2, (byte) 0);

        // Demonstrate data AEAD rejects modified ciphertext.
        byte[] corrupted = moved.ciphertextWithTag().clone();
        corrupted[0] ^= 0x01;
        EncryptedPackage tampered = new EncryptedPackage(
                moved.ownerTenant(), moved.objectId(),
                moved.objectRevision(), moved.dataNonce(),
                corrupted, moved.slots());
        try {
            read(tampered, "tenant-B",
                    bV2.getPrivate(), trust, grants);
            throw new AssertionError("Tampering was accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("AEAD tampering rejected");
        }

        // Revocation blocks new service-mediated accesses.
        grants.revoke("tenant-A", "doc-17", "tenant-B");
        try {
            read(moved, "tenant-B", bV2.getPrivate(), trust, grants);
            throw new AssertionError("Revoked grant still accepted");
        } catch (SecurityException expected) {
            System.out.println("Revoked grant denied");
        }

        byte[] ownerRead = read(
                moved, "tenant-A", ownerKeys.getPrivate(),
                trust, grants);
        System.out.println("Owner still reads: "
                + Arrays.equals(plaintext, ownerRead));
        Arrays.fill(ownerRead, (byte) 0);
        Arrays.fill(plaintext, (byte) 0);
    }
}
```

### 21.1. Expected Output

```text
B-v1 reads: true
B new key ID: B-receiver-v2
Data ciphertext unchanged: true
B-v2 reads: true
AEAD tampering rejected
Revoked grant denied
Owner still reads: true
```

The program demonstrates four points:

- The same data ciphertext can have **multiple distinct recipient wraps**.
- Rotating public key `B-v1→B-v2` can **rewrap B's slot** without changing data ciphertext.
- The AEAD tag rejects modified ciphertext.
- Once a grant is revoked, **grant-enforcing services** block new calls; plaintext B may have saved earlier **is not revoked by this operation**.

### 21.2. Limitations to Remember

1. **Both owner's private key and B's private key live in the same demo JVM**, not a true cross-tenant architecture. Production must separate trust boundaries, IAM, KMS/HSM, and access permissions.
2. `TrustedKeyRegistry.register()` simply puts public keys into a map; it **does not verify PKI/certificates/proof-of-possession**, nor handle key revocation or authentic fingerprints.
3. `ShareGrants.approve()` is a mock action; it **does not verify whether the requester is the owner** and lacks TTLs/approval signatures/revisions.
4. `authenticatedTenant` is assumed from the identity layer; real products must never trust client-supplied parameters.
5. No durable persistence, per-user server authorization, auditing, quotas, transport security, cluster-wide nonce budgets, canonical record serialization, or replay protection.
6. Code uses RSA-OAEP **with an OAEP label** as context binding recipient/object/version in the demo. The receiving end must supply **those exact label bytes**; never silently switch schemes or digest defaults.
7. Java records containing `byte[]` **are mutable**, needing defensive copies and size/format validation. In practice `SecretKey.getEncoded()` and `SecretKeySpec` also copy raw DEKs in memory; zeroing one buffer does not guarantee wiping all copies.
8. Demo rewrap decrypts the DEK using the owner's private key; production should prefer **server-side KMS/HSM rewrap** or at minimum handle raw DEKs inside a controlled migration worker if required by protocol.
9. Revocation exists only in **in-memory grants**; offline packages saved with wrapped DEK + matching private key can still be opened outside the service.
10. When committing production rewrap, require **atomic updates/CAS** of slots and grant revisions; this code does not handle races with revocation or changing data revisions.

**Do not use this example as a production key-sharing library.** Its goal is to clarify AEAD, RSA-OAEP, recipient key identity, and the impossibility of revoking already-exposed data.

## 22. Cross-Tenant Key Distribution Test Matrix

Positive tests are necessary, yet **negative tests** catch most isolation bugs. Tests must run with **real test-environment identities, keys, and IAM**, not solely unit tests on an encryption function.

| Scenario | Expectation |
|---|---|
| Tenant A approved B to read object R | B receives right slot or service-mediated access |
| Unapproved tenant C sends `recipientTenant=B` | **Denied before Unwrap/Decrypt** |
| B alters `objectId` in package | Rejected by context/AAD/manifest/ACL |
| B uses private key `B-v2` to unwrap slot made for `B-v1` | Fails cryptographically as expected |
| Attacker replaces trusted B public key with theirs | Registry/trust workflow rejects or detects fingerprint change |
| B rotates key `v1→v2` and rewraps slot | Same data ciphertext still opens per scheme |
| B's grant revoked on online API | Cannot download/unwrap further via service |
| B saved package and raw DEK before revocation | **Must not claim cryptographic revocation** |
| B's KMS role has overly broad permissions outside sharing API | Negative IAM test catches bypass |
| A shares R yet service exports wrapped DEK for entire document set | Rejects wrong object scope |
| Wrapped DEK slot has modified `recipientKeyId` | Rejected by OAEP label/context/manifest or resolver |
| Data ciphertext/nonce/tag modified | AEAD authentication error; no plaintext returned |
| Grant expires while download retries | Server checks policy against current time and defined state |
| Owner A revokes concurrently with rewrap worker | CAS/transaction prevents re-activating slot |
| Two-person approval spoofed by one actor creating two accounts | Identity/SoD validation rejects |
| Rewrap job crashes after KMS success, before DB commit | Pending artifact not auto-published; retry idempotent |
| Cross-region DR lacks recipient private key or KEK | Fails safely, alerts missing dependency |
| Key compromised yet operator flips alias to roll back | Rejected per incident policy |
| Backup restores REVOKED grant back to ACTIVE | Reconciliation detects and withholds access |
| One tenant floods Unwrap requests | Auditing, throttling/rate limits/abuse detection |

### 22.1. Interoperability Fixtures

Keep encrypted **test packages** across suites/formats/key versions to test after SDK/HSM upgrades. Avoid storing production private keys or sensitive plaintexts in repositories. For HSM-resident private keys, fixtures should use **dedicated test-environment key objects** or an isolated test harness.

### 22.2. Do Not Test Only "B Can Decrypt"

A design might encrypt properly yet give every tenant read permissions on the KEK. Therefore run **effective-permission tests**, not merely checking valid AES-GCM tags:

- Tenant C **cannot** access B's grants/slots.
- B **cannot** call KMS Unwrap across all of KEK-A if granted only object R.
- Admin services lacking approvals **cannot** create valid share G.
- Rotation jobs cannot export private keys/KEKs.
- Audit administrators need no DEK/plaintext read rights to verify evidence.

## 23. Case Study A: SaaS Report Sharing Between Two Companies

A supply-chain platform has tenant **Manufacturer A** and tenant **Distributor B**. A wants B to read report `shipping-report-77` for 14 days, while A's other payroll/cost records remain private.

### 23.1. Dangerous Initial Design

The dev team considers:

```text
Create one KEK-A protecting all tenant A documents.
Grant KMS Decrypt on KEK-A to B's service account.
Send B the list of permitted object IDs via API.
```

If B obtains wrapped DEKs for unlisted objects due to logs, backups, or API bugs, broad Decrypt access on KEK-A allows opening them. An application-layer object list **cannot enforce KMS grants** if B can call KMS directly.

### 23.2. Improved Design

Pick **server-mediated** for online viewing or **per-recipient wrapped DEK** if B needs offline packages:

1. User A with `ShareReport` permission creates a grant request for exact report R.
2. Platform authenticates B and retrieves approved **public recipient key `B-v3`**.
3. Service verifies data owner, purpose, expiry, and issuer before Unwrapping `DEK-R`.
4. Creates **recipient slot `B-v3`** or serves data online per ACL; never exports `KEK-A`.
5. Records grant ID, object revision, B key version, and audits.
6. After 14 days, blocks new API downloads; if B received offline packages, discloses exact revocation limits.

### 23.3. Incident When B Rotates Keys

On day 7, B rotates public recipient key `v3→v4`. One consumer holds a stale `v3` cache, producing a new wrapped DEK labeled `keyId=v4` yet encrypted under `v3`. B cannot unwrap it.

Fix: **pin the exact public key reference** inside each operation; record the **actual key ID/fingerprint used**; rewrap slots transactionally with readback. Never fudge metadata `v3/v4` to mask errors.

### 23.4. Why Audits Need Both Sides

The platform must know **A authorized sharing** and **B received/accessed**; yet a download event only proves the package was downloaded, not necessarily decrypted/read by B. If formal receipts or non-repudiation are required, build a dedicated confirmation protocol rather than inferring from KMS Decrypt events.

## 24. Case Study B: Tenant B Leaves the Platform After Receiving Offline Data

Tenant B received thousands of documents from A via encrypted packages, each carrying a wrapped DEK for B's private key. When the contract ends, A demands "revoke all ability to read the data immediately".

### 24.1. What the Platform Can Actually Do

- Revoke share grants and KMS/IAM access so B cannot download new packages.
- Stop issuing wrapped DEKs for B's public key.
- Delete B slots in **platform-controlled online storage** per retention.
- Rotate keys/re-encrypt **new versions of A's data**, granting B no access.
- Restrict caches, snapshots, and DR within managed control.
- Audit requests after offboarding.

### 24.2. What Cannot Be Claimed

- Cannot prove every package B already downloaded disappeared.
- Cannot use an API revocation to delete plaintexts B copied.
- If B retains its private key and saved wrapped DEKs, B can continue opening matching **old ciphertexts**.
- Deleting B's public key in the registry does not destroy B's private key.

### 24.3. Designing to Revocation Requirements

If contracts require **blocking new access after a deadline**, prefer **online service-mediated access** with per-request ACL enforcement rather than handing out offline packages containing long-lived Decrypt capability.

If offline access is needed, **disclose limitations upfront** and combine data retention/deletion agreements, watermarking/auditing, or trusted hardware where genuinely suitable; never describe an administrative control as an absolute cryptographic guarantee.

### 24.4. Key Separation Reduces Blast Radius

If A uses **dedicated DEKs per object/recipient copy**, a compromise at B affects only B's copy; with one DEK shared across recipients, leaking `DEK-R` compromises every ciphertext under `DEK-R`. Conversely, per-recipient re-encryption costs storage/compute. Choose based on sensitivity and revocation/isolation requirements.

## 25. Cross-Tenant Key Distribution Runbook

The workflow below is a reference model for **owner A → recipient B**, to be adapted to providers and threat models.

### Phase A — Intake and Approval

1. Authenticate actor A; confirm actor holds authority to share **object R**.
2. Identify **recipient tenant B** via trusted identity, never raw client inputs.
3. Confirm purpose, access scope, expiration, and legal/data residency constraints.
4. Create grant ID/version, approval evidence, and policy snapshot.
5. Choose pattern: broker access, scoped KMS operation, per-recipient wrap, or re-encrypt.
6. Define halt conditions and partial-failure handling.

### Phase B — Trust and Key Readiness

7. Verify **recipient public key/KMS key** via trusted registry/PKI with matching algorithm/key usage.
8. Pin immutable recipient key ID/version and fingerprint; verify key is valid for new shares.
9. Verify **source DEK/KEK** and object encryption metadata against A's registry.
10. Verify effective IAM, data authorization, KMS grants/encryption context, and audit readiness.
11. If using KEM/HPKE, verify protocol/suite and sender authentication requirements.

### Phase C — Controlled Execution

12. Unwrap/Decrypt `DEK-R` **only after** object/grant authorization PASSES.
13. Create recipient-specific wrapped DEK or scoped KMS grant per policy.
14. Ensure data AEAD/nonce/tag and wrap context are properly versioned.
15. Persist grant/recipient slot via transaction/CAS, avoiding races with revoke/rotation.
16. Keep raw KEKs/private keys out of packages, logs, and audits.
17. Publish package only after metadata, recipient identity, and grant state are VERIFIED/ACTIVE.

### Phase D — Readback and Handoff

18. Verify recipient key ID/algorithm, grant status, object revision, and ciphertext metadata.
19. Test Decrypt using **test data** or controlled end-to-end read with authorized principal B.
20. Test **tenant C cannot read**, expired grants are rejected, and bad `keyRef` triggers no fallback.
21. Record audit/correlation IDs; notify recipient over an authenticated channel.
22. Update key inventory, owner/recipient dependencies, and rotation obligations.

### Phase E — Rotation/Revocation

23. When recipient keys rotate, verify new public key and rewrap per scope.
24. When grants expire/revoke, stop issuing new slots/Decrypts and pull related IAM paths.
25. If a key is compromised, assess potentially exposed DEKs/data to decide on re-encryption.
26. On offboarding, inspect snapshots, pending artifacts, queues, and DR within controlled scope.
27. Explicitly report **offline copies that cannot be cryptographically revoked**, never falsely marking complete success.

### 25.1. Completion Criteria

A share operation reaches **COMPLETED** only when:

- Grant has approved, unexpired owner/recipient/object/purpose.
- Recipient key comes from the **right trust source** with pinned version.
- Package/wrapped DEK or KMS grant matches exact scope.
- Valid access by B succeeds and C is denied.
- No raw KEK/private key was leaked.
- Audits contain request/approval/key IDs and final status, without secrets.
- No pending artifacts/grants remain with unintended broader rights.

### 25.2. Stop Conditions

**STOP / BLOCK** if B's public key cannot be verified, owner A has not approved, object ownership is unclear, key usage is wrong, KMS IAM is overly broad, context/metadata conflict, key is compromised, grant expired, or atomic transition cannot be assured. Never open wildcard permissions just to get past `AccessDenied`.

## 26. Anti-Patterns: Improper Cross-Tenant Key Distribution

| Anti-pattern | Risk | Right approach |
|---|---|---|
| Sending raw KEK-A to B so B can read one report | B can open many other wrapped DEKs of A | Scoped operations or per-object wrapped DEKs |
| Using one shared AES key across all tenants | One leak impacts everywhere | Per-tenant/per-domain key separation or explicit blast-radius controls |
| Trusting `tenantId` in request body | Tenant impersonation | Authenticate identity and server-side tenant mapping |
| Granting KMS Decrypt on shared KEK while guarding objects only in frontend | B can bypass API and unwrap others | Backend object authorization and narrow KMS permissions |
| Taking recipient public key from caller input | Attacker swaps key, receives DEK | Authenticated registry/PKI and pinned fingerprints |
| Using HTTPS alone and assuming B may read | TLS knows nothing about data ACLs | Grant/owner approval and IAM/object policies |
| Encrypting DEK with B's public key without checking key usage | Wrong scheme/trust or key type | Key usage/suite allowlists and registry |
| Using Ed25519 key as a KEM recipient key | Algorithm purpose mismatch | Use keys matching RSA-OAEP/HPKE/KEM schemes |
| Not binding object/recipient in context | Easy to swap slots/metadata across docs | Canonical AAD/wrap labels/manifests and ACLs |
| Sharing one `version` field for grant, recipient key, and cipher format | Rotation/migration confusion | Separate versions and immutable refs |
| Updating only `recipientKeyId` on rotation | Wrapped DEK remains encrypted under old key | Perform real rewrap and update atomically |
| Letting B read C's slot on the same object | Cross-tenant metadata/capability leak | Recipient-specific authorization and policy |
| Signing manifest with self-asserted private key claiming to be A | Public key lacks identity trust | Verify with trusted signing key of A |
| Assuming KEM Encaps authenticates sender | Anyone knowing recipient public key can encapsulate | Authenticated protocol/signature/identity |
| Writing custom KEM from hashes and arbitrary byte concatenation | Hard to prove security, encoding bugs | Use vetted standards/libraries |
| Logging raw DEKs in audits to reconcile across tenants | Leaks data and keys | Log metadata/key references and request IDs |
| Grant revoked while public package stays downloadable via old URL | Cache/CDN/object ACL bypass | Authorization on every access path, TTLs, and revocation |
| Deleting B's slot and claiming B can no longer read | B may have copied DEK/plaintext | State exact limits, rekey future data, contractual controls |
| Rotating B's private key and deleting `B-v1` immediately | Old packages cannot unwrap | Legacy retention/rewrap + verify before destroy |
| Rewrapping slots when data AAD depends on recipient list | Old AEAD tags break | Separate stable data AAD from wrap-specific context |
| Storing grant expiry in JSON without server-side checks | B continues downloading past expiry | Enforce at API/authorization service |
| Revoking concurrently with rewrap without CAS | Old slot gets re-activated | Transactions/expected grant revisions |
| Sharing cross-region by copying key ID names | Material is not guaranteed identical | Provider-supported replication or rewrap/re-encrypt |
| Assuming BYOK means tenant always has total control | Provider/admin may still retain access or recovery | Verify custody, grants, backups, and real APIs |
| Not inventorying offline packages on offboarding | Unclear lingering exposure/lifecycle | Inventory, retention, and custody bounds |
| Testing only that B can decrypt | Tenant C might decrypt too | Negative tests for IAM, ACLs, tampering, unauthorized key refs |
| Granting wildcard rights to fix AccessDenied | Breaks tenant isolation | Fix exact principal/action/key/tenant |
| Assuming non-exportable key material is enough | Sign/Decrypt oracles can still be abused | Authorization & auditing before operations |

## 27. Multi-Tenant Key Distribution Implementation Checklist

**A. Identity and Data Permissions**

- [ ] Tenant A/B authenticated from **trusted identity sources**, never self-asserted strings.
- [ ] Actor A holds permission to **share specific objects**, distinct from read-only permission.
- [ ] Grants specify owner, recipient, object/revision, purpose, TTL, and version.
- [ ] Checked data residency, contracts, retention rules, and offline sharing risks.
- [ ] Revocation/offboarding workflow exists, accurately documenting **inability to revoke already-delivered copies**.
- [ ] Every fetch/download path checks grants/authorization, including caches/CDNs/object storage.

**B. Key Isolation and Distribution Model**

- [ ] Selected server-mediated, scoped KMS grant, per-recipient wrap, or per-recipient re-encrypt matching threat model.
- [ ] Never distribute raw KEKs/root private keys when only object read permission is needed.
- [ ] Key references, public key fingerprints, and recipient versions come from an authenticated registry.
- [ ] KMS grants/IAM restrict **principal, operation, key resource, and context** per provider.
- [ ] No service role can decrypt across all tenants lacking independent authorization.
- [ ] Distinguished **DEK generation/version** from **recipient wrapping key version** and **grant revision**.

**C. Cryptography and Format**

- [ ] DEKs generated via CSPRNG/KMS; never seeded from time, PID, or `Random`.
- [ ] Data uses proper AEAD, enforcing unique nonces per scheme and full tags.
- [ ] RSA-OAEP/HPKE/KEM use exact suites/key purposes; never mix primitives arbitrarily.
- [ ] Data AAD binds owner/object/revision; wrap context binds recipient/keyId.
- [ ] Context encoding is **canonical/versioned**, without ambiguous concatenation.
- [ ] Packages have separate schema version, data cipher info, recipient slot, and grant reference.
- [ ] Where sender authenticity is required, includes **signature or authenticated protocol** with trusted sender public key.
- [ ] Never log raw DEKs, KEKs, private keys, or plaintexts.

**D. Operations and Lifecycle**

- [ ] Recipient key rotation has rewrap plans or legacy private key retention per retention policy.
- [ ] Slot rewraps and grant/key refs update atomically/CAS.
- [ ] PENDING/ACTIVE/REVOKED/EXPIRED states are enforced, not merely displayed.
- [ ] KMS grant revocation and application grant revocation are reconciled for effective access.
- [ ] Maintained key inventory and dependency graphs across live/backup/offline/DR.
- [ ] Cross-region/BYOK/HYOK verified for provider semantics and custody.
- [ ] When keys are compromised, plans exist to evaluate exposed DEKs/plaintexts and re-encrypt as needed.
- [ ] Private/key material destroyed only after verifying dependencies and approvals.

**E. Testing and Auditing**

- [ ] Authorized B opens the right object; unauthorized C is denied before KMS.
- [ ] Tampering with owner/recipient/keyId/nonce/ciphertext/tag is detected.
- [ ] Wrong recipient private key cannot unwrap.
- [ ] Rewrap `B-v1→B-v2` succeeds with data ciphertext unchanged when permitted by design.
- [ ] Concurrent revocation during rewrap does not recreate ACTIVE grants.
- [ ] Audits log actor, owner, recipient, grant, key version, action, result without secrets.
- [ ] DR/restore tests include encrypted fixtures across multiple key versions and policies.
- [ ] Alerts configured for orphaned grants, key ID mismatches, IAM drift, and unusual KMS decrypt traffic.

## 28. Self-Check Questions

**1. Does "cross-tenant key distribution" require sending raw keys from A to B?**  
No. You can use **server-mediated access, scoped KMS operations, per-recipient wrapped DEKs, or dedicated re-encryption** without handing over raw KEKs/private keys.

**2. Tenant B is granted permission to read one report. Should B receive Decrypt permission on KEK-A protecting all of A?**  
Not by default. Broad key-level grants can let B open DEKs outside the report if B obtains matching ciphertexts. Enforce **object scope** and pick scoped wrapping/grants.

**3. B's public key is not secret, so why must it be authenticated?**  
Because an attacker can swap in their own public key and trick A into wrapping the DEK for the attacker. **Public key authenticity** dictates who actually receives decryption capability.

**4. How do DEKs, KEKs, and recipient public keys differ?**  
DEKs encrypt data; KEKs protect DEKs in a symmetric model; recipient public keys can wrap/encapsulate secrets for recipients holding the corresponding private key.

**5. Can the same data ciphertext be shared with B and C?**  
Yes. Create **two recipient-specific wrapped DEK slots for the same DEK**. Each slot uses separate keys/context, yet if the shared raw DEK leaks, all ciphertexts under that DEK are impacted.

**6. Does rewrapping B's slot after B changes public keys force re-encrypting the data ciphertext?**  
Not necessarily. If the raw DEK and data AAD stay unchanged, a new wrapped DEK can be created under `B-v4` while keeping the old data ciphertext/nonce/tag.

**7. Why should data AAD avoid a mutable recipient list if rewrapping is desired?**  
Because adding/removing recipients alters AAD, invalidating old data authentication tags. Separate **stable data AAD** from wrap/grant metadata.

**8. Does signing a share manifest prevent B from copying plaintext?**  
No. Signatures authenticate provenance/integrity if A's public signing key is trusted, **but cannot stop saving plaintext copies** post-decryption.

**9. Does KEM Encaps prove the sender is tenant A?**  
No. Base KEM allows anyone knowing the recipient's public key to encapsulate. Additional sender authentication per protocol is needed.

**10. Does expiring a grant in the database stop an offline wrapped DEK from decrypting?**  
No, if B holds the package and matching private key; grant TTLs only take effect where **server-side enforcement** exists.

**11. Does revoking a KMS grant delete DEKs B already saved?**  
No. Revocation blocks future calls via that grant per provider semantics, never pulling back exported/copied bytes.

**12. When B-v1's private key leaks, do generating B-v2 and rewrapping completely secure historical data?**  
No. Attackers may hold old wrapped DEKs/ciphertexts destined for `v1`. Assess **potential DEK/data exposure**, re-encrypt when needed, and handle trust/incidents.

**13. If B lacks permission on object R yet a server role can call KMS Decrypt, what bug can arise?**  
**Confused deputy/decryption oracle**: the service opens ciphertexts beyond B's permissions. Verify object authorization before KMS.

**14. Why is `tenantId` from a request insufficient to select the recipient?**  
Clients can spoof another tenant. Use authenticated identities and server-side mappings; `tenantId` alone carries no authority.

**15. Are cross-account KMS grants identical in syntax across all cloud providers?**  
No. IAM, key resource policies, ciphertext formats, and cross-region semantics differ; check exact APIs/documentation/provider tests for your environment.

**16. Does a non-exportable private key completely block Decrypt abuse?**  
No. A principal permitted to call HSM/KMS APIs can still create a **decryption oracle** if permissions/authorization are too broad.

**17. Does changing `recipientKeyId` from `v3` to `v4` migrate the wrapped DEK to `v4`?**  
No. Perform an actual **cryptographic rewrap** under the new public key/KEK and update the slot atomically.

**18. If a grant is revoked while a worker is rewrapping, how do we prevent re-granting?**  
Use **expected grant revision/CAS/transactions**, verifying the grant remains ACTIVE at commit; on conflict, discard pending results or reconcile.

**19. How do offline copies alter revocation promises?**  
The server can stop issuing new packages, yet **cannot delete plaintexts/raw DEKs/packages** already downloaded and stored by the recipient.

**20. Can dedicated keys per tenant be used to reduce blast radius?**  
Yes; it is a strong choice when strict isolation is needed, though it increases key counts, quotas, cost, and complexity. Match to threat model and IAM/KMS capacity.

**21. When B and C share `DEK-R`, does B leaking `DEK-R` affect C?**  
Potentially yes. Exposure of raw `DEK-R` endangers **all ciphertexts encrypted under `DEK-R`**, not only B's slot.

**22. Why not rely solely on key names or aliases to identify the wrapping version?**  
Aliases can shift. Persist the **immutable key reference/version** actually used and protect mapping trust.

**23. When restoring in another region, is copying the key ID enough to open ciphertexts?**  
No. You need **access to use the matching key material** per provider mechanism, right permissions/context, or pre-prepared rewrap/re-encryption.

**24. How does data residency apply when sending only wrapped DEKs?**  
Wrapped DEKs remain encrypted key material potentially subject to residency/custody rules; assess contracts/regulations rather than assuming ciphertext can move everywhere.

**25. When A's raw KEK leaks, is rewrapping DEKs under a new KEK enough?**  
Not guaranteed. Attackers may already have unwrapped DEKs from old wraps. Assess affected data and consider **replacing DEKs/re-encrypting**.

**26. Why distinguish grant revision from recipient key version?**  
Grant revision tracks sharing permissions; recipient key version tracks key material. Changing one does not change the other; conflating them causes races and wrong-key errors.

**27. Should raw DEKs be logged to prove delivery to B?**  
No. Logging key material turns audits into leak vectors. Use grant IDs, owner/recipient, key IDs/versions, operation IDs, outcomes, and verifiable evidence.

**28. How do you know a share distributed successfully?**  
Grant/policy approved, recipient key verified, slot or KMS grant created and read back, B succeeds, C is denied, and complete audits exist; not merely one step returning HTTP 200.

**29. If B downloaded a file and A later revokes, is it guaranteed B can no longer read it?**  
No. With offline packages, B may hold both key/DEK and ciphertext. Systems can control only **access paths still under their authority**, never revoking plaintexts B already saved.

**30. What is the single most important principle of cross-tenant key distribution?**  
**Never grant cryptographic capabilities broader than the approved object and purpose**, always verify recipient keys, maintain tenant isolation, and never confuse **revoking new access** with erasing data that already crossed the trust boundary.

## 29. Glossary

| Term | Meaning |
|---|---|
| **Tenant** | Customer/organizational domain with separate data, permissions, and policies |
| **Owner/recipient tenant** | Party owning data / party granted access |
| **Data owner** | Principal with authority to decide object sharing |
| **Workload identity** | Platform-authenticated identity of a service/process |
| **Share grant** | Sharing permission with object/recipient/purpose/expiry/state |
| **DEK** | Data Encryption Key encrypting data |
| **KEK** | Key Encryption Key protecting DEKs |
| **Wrapped DEK** | DEK encrypted/protected by a KEK or recipient public key |
| **Recipient slot** | Wrapped DEK and metadata for a specific recipient |
| **KMS/HSM** | Service/device protecting keys and executing key operations |
| **Key handle/reference** | Key identifier; not raw secret material |
| **Non-exportable** | Raw key export disallowed by API/design; operations can still be abused |
| **Public-key trust** | Proof a public key genuinely belongs to the identified entity |
| **RSA-OAEP** | Asymmetric encryption mechanism suited to wrapping short secrets under RSA |
| **KEM/HPKE** | Secret encapsulation/establishment mechanism and hybrid encryption model per protocol |
| **AEAD/AES-GCM** | Authenticated encryption; nonces, tags, and AAD must match scheme |
| **AAD/encryption context** | Authenticated metadata binding ciphertext/DEK to context |
| **Domain separation** | Isolating usage contexts of keys and cryptographic data |
| **Rewrap** | Producing a new wrap of the same DEK under a new recipient key/KEK |
| **Re-encrypt** | Re-encrypting data, typically with a fresh DEK/nonce/tag |
| **Key rotation** | Switching active key versions per cryptoperiod and policy |
| **Revocation** | Revoking usage permissions within corresponding control paths |
| **Offboarding** | Terminating a tenant's relationship, grants, roles, and new access |
| **Confused deputy** | Privileged service tricked into acting outside the caller's permissions |
| **Decryption oracle** | Service abused to decrypt ciphertexts without authorization |
| **CAS** | Compare-and-swap, conditional writes preventing version overwrites/races |
| **Data residency** | Rules restricting where/how data/keys are stored or processed |
| **BYOK/HYOK** | Models where tenants supply or retain key control per product |
| **Crypto-erasure** | Rendering data undecryptable by destroying key material, subject to copy assumptions |
| **Audit trail** | Evidence of who did what, on which object/key/grant, when, and with what outcome |

## 30. Key Takeaways

**Cross-tenant key distribution must not be interpreted as sending raw KEKs/private keys between organizations.** The real goal is giving **the right tenant B** the ability to read **the right object R of tenant A**, within **the right timeframe and purpose**, with least privilege. This can be achieved via server-mediated access, scoped KMS operations, recipient-specific wrapped DEKs, or re-encrypting data with dedicated keys.

A secure protocol begins with **authenticated tenant identities and owner approval**, followed by **trusted recipient public keys/KMS key versions**, choosing the right wrapping/encryption scheme, **canonical metadata/AAD**, IAM/KMS permissions, and auditing. With envelope encryption, data can be encrypted with a DEK and shared via **recipient-specific wrapped DEK slots** without exporting the root KEK. When rotating recipient keys, perform an **actual rewrap and commit atomically**, never just renaming the key ID.

**Revoking a grant blocks new access where controls remain; it does not revoke raw DEKs, plaintexts, or encrypted packages the recipient already copied.** On key compromise, assess the scope of potentially exposed DEKs/ciphertexts and consider re-encryption. On offboarding, reconcile grants, IAM, key versions, caches, backups, and data obligations, while honestly documenting cryptographic limits.

Throughout the lifecycle **generation → provisioning → storage → usage → rotation → revocation → destruction**, multi-tenant systems protect sharing boundaries only by combining **object-level business authorization, key usage policies, KMS/HSM non-exportability, public key verification, AEAD integrity, versioning, auditing, and recoverability**. The ultimate goal is **distributing minimum permissions, never spreading root secrets, and proving which tenant holds access to which data**.
