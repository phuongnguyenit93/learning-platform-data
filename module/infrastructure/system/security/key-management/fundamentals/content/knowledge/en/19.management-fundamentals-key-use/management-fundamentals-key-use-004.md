# Key purpose metadata: Declaring and enforcing cryptographic key purpose

A payment platform uses KMS/HSM to protect several key types: **KEKs** wrapping DEKs, **DEKs** encrypting data with AES-GCM, **private signing keys** signing invoices, **HMAC keys** authenticating webhooks, and **root secrets** for key derivation. The keys are generated with strong algorithms and stored in a trusted provider. One day, however, the development team discovers the same AES key was used both to **encrypt customer data** and to **wrap DEKs**, because the application stored only **algorithm = AES-256** without recording a **purpose** field or restricting allowed operations.

The issue is not that AES-256 suddenly grew weak. The issue is **failing to separate key roles in the design**, leaving operators unable to tell which key must rotate, which services are permitted to use it, whether a Decrypt error could become an Unwrap oracle, and how much data is affected upon compromise.

**Key purpose metadata** is structured information describing **which cryptographic and business purpose a key was created and permitted to serve**. For example:

- Key **customer-data-dek-v7**: encrypt/decrypt AES-GCM payloads for tenant A; never used to wrap other keys.
- Key **tenant-a-kek-v3**: protect DEKs via Wrap/Unwrap per policy; never directly encrypt business data.
- Key **billing-sign-v4**: generate invoice signatures via the Sign API; never export the private key or use it for encryption.
- Key **webhook-partner-x-hmac-v2**: generate and verify HMACs for a specific webhook protocol; never used as a JWT signing key.
- Key **tenant-root-kdf-v1**: used only for DeriveKey under defined contexts/namespaces; never distribute root material to all microservices.

A well-structured metadata record aids **design, implementation, auditing, and lifecycle management**, yet **a purpose label alone cannot block wrong operations**. To stay secure, purpose must map to **key type/algorithm, allowed operations, KMS/HSM attributes, IAM/key policies, application authorization, and data-plane checks**.

In the **Key use** chapter of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, this lesson connects key purpose metadata to the lifecycle from **generation, provisioning, storage, usage, and rotation to revocation/destruction**, symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, authorization, and auditing.

## 1. Learning objectives

After this lesson, you can:

1. Define **key purpose metadata** and distinguish it from **key algorithm**, **allowed operation**, **business purpose**, **certificate keyUsage**, **key state**, and **IAM permissions**.
2. Design a key inventory covering **key ID/version, type, purpose, tenant, environment, owner, provider, storage, exportability, lifecycle, cryptoperiod, and operations**.
3. Verify whether an operation is valid for the **purpose, key state, identity, tenant, data, and time** before touching key material.
4. Relate metadata to **JWK use/key_ops, X.509 KeyUsage/EKU, PKCS#11 usage attributes**, and real KMS/HSM policies without conflating fields.
5. Prevent **cross-purpose key reuse, algorithm confusion, key substitution, cross-tenant unwrap, signing oracles, and metadata tampering**.
6. Understand how **domain separation**, KDF contexts, AEAD AAD, and envelope key versions support purpose separation without **replacing IAM**.
7. Apply key purpose metadata to **rotation/revocation, migration, backup/restore, cryptoperiod, auditing**, and incident investigation.
8. Run a **Java 17** example enforcing a metadata policy gate before AES-GCM and Ed25519, illustrating the limits of application-only enforcement.

## 2. What is key purpose, and what is it not?

### 2.1. Purpose answers a different question than algorithm

| Field | Question answered | Example | What cannot be inferred |
|---|---|---|---|
| **Algorithm** | Which algorithm is used? | AES-256-GCM, Ed25519, HMAC-SHA256 | Should AES-256 serve as a KEK or DEK? |
| **Key type/class** | What kind of material is the key? | Symmetric, asymmetric private/public, secret, key handle | Is the key allowed to sign any document? |
| **Cryptographic purpose** | Which cryptographic function does the key serve? | CONTENT_ENCRYPTION, DATA_KEY_WRAPPING, DIGITAL_SIGNATURE | Which records may the caller access? |
| **Business purpose** | Which business workflow does it serve? | BILLING_INVOICE_SIGNING, CUSTOMER_PII, WEBHOOK_PARTNER_X | Does the provider enforce this business rule? |
| **Allowed operations** | Which APIs may be called? | ENCRYPT, DECRYPT, WRAP, UNWRAP, SIGN, VERIFY | Is the operation allowed on all data? |
| **Authorized principals** | Who may use the key? | billing-signer, customer-reader, restore-worker | Can an end user view a specific invoice/record? |
| **Key state** | What lifecycle phase is the key currently in? | ACTIVE, DECRYPT_ONLY, SUSPENDED, DESTROYED | Does the original purpose change when state changes? |
| **Exportability** | May raw material leave the provider? | NON_EXPORTABLE, APPROVED_WRAP_ONLY | Can Sign/Decrypt APIs still be abused? |
| **Key ID/version** | Which physical/logical key version? | tenant-a-kek/v3 | Is a principal authorized just by knowing the ID? |

For example, **AES-256** can appear in two places:

~~~text
Key A:
  keyType     = SYMMETRIC
  algorithm   = AES-256-GCM
  purpose     = CONTENT_ENCRYPTION
  operations  = ENCRYPT, DECRYPT
  scope       = tenant-A / invoice-data

Key B:
  keyType     = SYMMETRIC
  algorithm   = AES-KW (AES-based KEK)
  purpose     = DATA_KEY_WRAPPING
  operations  = WRAP, UNWRAP
  scope       = tenant-A / envelope-DEK
~~~

**The two keys require separate key material** even though both belong to the AES family. Never take the same 32 bytes of Key A as Key B's KEK just because both APIs accept a 32-byte array.

### 2.2. Purpose is not an arbitrary label

Names like **production-master-key** or **current-secret** fail to tell you:

- whether the key is for **MAC** or **encryption**;
- whether **raw keys** or only key handles are issued;
- whether **Sign** is permitted outside an approval workflow;
- which tenant owns the key and whether cross-tenant sharing is allowed;
- how the cryptoperiod for new Encrypt differs from historical Decrypt/Verify;
- who owns rotation, revocation, destruction, and restoration.

Purpose should follow a **stable taxonomy, version control, ownership, key usage policy, and validation**. Avoid free-form values like **purpose = misc** or **purpose = any** in production. Exceptions require explicit approval, scope, TTL, and separate auditing.

### 2.3. Two tiers: "what is the key for" and "who may do it"

~~~mermaid
flowchart TD
    R["Request: principal, tenant, record, operation, keyRef"] --> I["Authenticate workload/user identity"]
    I --> B["Business authorization: permitted for record?"]
    B --> M["Trusted key inventory: purpose, algorithm, state, version"]
    M --> P["Key-use policy: purpose + allowed operations + principal"]
    P --> K["Provider KMS/HSM/IAM enforcement"]
    K --> C["Crypto operation: Sign / Decrypt / Wrap / MAC"]
    C --> A["Audit: decision, keyRef, operation, outcome"]
~~~

A key record stating **purpose = CUSTOMER_DATA** will not block an over-privileged KMS role with broad **Decrypt**. **Metadata informs decisions; enforcement must exist at the boundary where the operation executes.**

## 3. Recommended metadata structure for key inventory

### 3.1. Core field groups

| Group | Suggested fields | Meaning |
|---|---|---|
| **Identity** | keyId, version, providerKeyRef, familyId | Uniquely and immutably identifies a key version/material |
| **Cryptography** | keyType, algorithm, keySize/curve, keyPurpose, allowedOperations | Pinpoints mechanism and prevents key reuse |
| **Business scope** | businessPurpose, tenantId, environment, resourceDomain | Separates data/applications and sensitivity tiers |
| **Ownership** | keyOwner, securityOwner, technicalCustodian | Who approves, operates, inspects, and bears accountability |
| **Storage** | provider, region/partition, HSM/KMS/vault, exportability | Where material resides and export boundaries |
| **Lifecycle** | state, createdAt, activatedAt, encryptUntil, decryptUntil, retirementAt | Distinguishes new-ciphertext window from historical reading |
| **Authorization** | allowedPrincipals, policyRef/revision, constraints | Connects metadata to real IAM/key policies |
| **Protocol binding** | dataFormatVersion, aadSchema, kdfContext, issuer/audience | Ensures protocol/namespace accuracy |
| **Recovery** | backupDomain, dependencies, migrationStatus, rotationPlan | Prevents destroying keys still protecting archives |
| **Audit** | lastReview, lastUsed, policyChangeRef, incidentRef | Governance traceability without storing raw keys |

**Not every provider must expose these exact fields.** Many belong to an **application key registry/inventory**, not native attributes enforced directly by KMS/HSM. Link the two layers via trusted references and check for drift.

### 3.2. Example schema: Three distinct key purposes

~~~yaml
schemaVersion: 1
keys:
  - keyId: tenant-a-invoice-dek
    version: 7
    type: SYMMETRIC_SECRET
    algorithm: AES-256-GCM
    keyPurpose: CONTENT_ENCRYPTION
    businessPurpose: INVOICE_PII
    tenantId: tenant-a
    environment: production
    state: ACTIVE
    allowedOperations: [ENCRYPT, DECRYPT]
    owner: invoice-data-owner
    storage: APPROVED_CRYPTO_BOUNDARY
    exportability: RESTRICTED
    contentAadSchema: invoice-record-v2
  - keyId: tenant-a-kek
    version: 3
    type: SYMMETRIC_SECRET
    algorithm: AES-KW
    keyPurpose: DATA_KEY_WRAPPING
    businessPurpose: ENVELOPE_DEK_PROTECTION
    tenantId: tenant-a
    environment: production
    state: ACTIVE
    allowedOperations: [WRAP, UNWRAP]
    owner: platform-key-owner
    storage: APPROVED_KMS_HSM
    exportability: NON_EXPORTABLE
    providerKeyRef: provider/account/region/tenant-a-kek-v3
  - keyId: billing-signing
    version: 4
    type: ASYMMETRIC_PRIVATE
    algorithm: Ed25519
    keyPurpose: DIGITAL_SIGNATURE
    businessPurpose: BILLING_INVOICE_SIGNATURE
    tenantId: tenant-a
    environment: production
    state: ACTIVE
    allowedOperations: [SIGN]
    owner: billing-key-owner
    storage: APPROVED_HSM
    exportability: NON_EXPORTABLE
    providerKeyRef: provider/partition/billing-sign-v4
~~~

This YAML is an **illustrative model** to explain metadata; **it is not an executable KMS/HSM configuration**. Do not add fields or modify lesson metadata from this sample. Names like **keyId**, **providerKeyRef**, and **tenant** represent no real assets. Fields like **exportability = NON_EXPORTABLE** must be verified via **provider attributes**; writing that text in a custom YAML file **does not** make a key non-exportable.

### 3.3. When should purpose split into two fields?

Cryptographic purposes are universal (**DIGITAL_SIGNATURE**, **DATA_KEY_WRAPPING**, **HMAC_AUTHENTICATION**), whereas business purposes require organization-specific detail (**INVOICE_SIGNATURE**, **CUSTOMER_PII_AT_REST**, **PAYMENT_WEBHOOK**).

Splitting into two fields helps with:

- **Crypto validation:** a Digital Signature key permits only SIGN/VERIFY by key type; never used as a KEK.
- **Resource authorization:** an invoice-signing key signs only **approved invoices**, never arbitrary messages.
- **Inventory reporting:** find all signing keys and filter down to Billing keys.
- **Incident scope:** leaking partner X's HMAC key does not mean all organization HMAC keys leaked.

Do not turn business purpose into an unbounded free-text string where every request spawns a new type. **Taxonomy should follow a managed hierarchy or codebook**, mapping stable purposes to policies.

## 4. Classifying purposes by key type

| Key purpose | Typical key/material | Allowed operations | Should not be used for |
|---|---|---|---|
| **CONTENT_ENCRYPTION** | AES-GCM DEK | ENCRYPT, DECRYPT | Wrapping other DEKs, Sign, GenerateMac |
| **DATA_KEY_WRAPPING** | AES-KW/KWP KEK or KMS wrapping key | WRAP, UNWRAP | Arbitrary payload encryption, general HMAC |
| **DIGITAL_SIGNATURE** | Ed25519/ECDSA/RSA-PSS private key | SIGN; public key VERIFY | Decrypting DEKs, encrypting customer data |
| **PUBLIC_KEY_ENCRYPTION** | RSA-OAEP private/public keypair | Public ENCRYPT/WRAP, private DECRYPT/UNWRAP per protocol | Signing with the same unapproved keypair |
| **HMAC_AUTHENTICATION** | HMAC-SHA256 secret | GENERATE_MAC, VERIFY_MAC | Encryption or non-repudiation signing key |
| **KEY_DERIVATION** | HKDF root/IKM or provider KDF handle | DERIVE_KEY for permitted contexts | Exporting root to every microservice |
| **TLS_CLIENT_AUTH** | mTLS private key/certificate per profile | TLS handshake/Proof-of-possession | Signing business invoices or unwrapping DEKs |
| **TOKEN_SIGNING** | JWT/JWS issuer private key | SIGN tokens matching issuer/audience/policy | Signing firmware or unrelated business docs |
| **FIRMWARE_CODE_SIGNING** | Private code-signing key | SIGN release-approved artifacts | Signing JWTs or webhook payloads |
| **BACKUP_RECOVERY** | HSM recovery share/backup wrapping key | RECOVER/RESTORE under quorum | Arbitrary data encryption or auto-expanding IAM |

**Never infer allowed operations solely from algorithm.** For instance, Ed25519 can power both **JWT signing** and **firmware signing**, yet you should use **two distinct keypairs** so a service holding Sign permissions for one protocol cannot forge valid signatures in the other.

### 4.1. Symmetric: DEK, KEK, and HMAC

An AES-256 DEK for **payload content encryption** and an AES-256 KEK for **key wrapping** may share the same bit length, yet **do not share the same purpose**. Generate material independently; if a key hierarchy is used, apply a KDF with clear domain separation and boundary policies.

**HMAC keys** must be scoped per sender/receiver and protocol. Any party knowing the HMAC key can produce valid tags, so HMAC **does not provide non-repudiation** like asymmetric digital signatures. Never use an HMAC webhook secret as a root to derive database keys.

### 4.2. Asymmetric: Signing differs from encryption

Never give a private signing key to a Verify-only service. Conversely, a public encryption key used to wrap DEKs requires **recipient identity authentication**, not just key-length verification. For RSA, even though a keypair mathematically supports multiple primitives, **reusing one keypair for both RSA-OAEP and RSA-PSS** should not be the default; separate by purpose/protocol and provider policy.

### 4.3. KDF roots and domain separation

With HKDF, one master/IKM can derive multiple keys, provided **info/context and output length/type** are cleanly distinguished:

~~~text
IKM (protected by KMS/HSM)
   |
   +-- HKDF(info="app:v1/tenant-A/invoice-encryption")
   |      -> DEK_Invoice_Tenant_A
   |
   +-- HKDF(info="app:v1/tenant-A/webhook-hmac")
   |      -> HMAC_Webhook_Tenant_A
   |
   +-- HKDF(info="app:v1/tenant-B/invoice-encryption")
          -> DEK_Invoice_Tenant_B
~~~

Values above are logical labels, **not a complete production KDF design**. Follow **HKDF-Extract/Expand, IKM entropy, salt handling, info encoding, output length, and provider contracts**; never replace a KDF with ad-hoc SHA-256(root || text). **Domain separation lowers cross-use risk across derived keys** without fixing a **compromised root secret** or over-broad `DeriveKey` permissions.

## 5. Key purpose metadata in JWK, X.509, PKCS#11, and KMS/HSM

There is no single universal **purpose** field across all cryptographic systems. Standards, certificates, and products carry **different semantics**. Distinguish **descriptive metadata**, **provider-enforced constraints**, and **business policies**.

### 5.1. JWK: `use`, `key_ops`, `alg`, and `kid`

A **JSON Web Key (JWK)** may carry these members:

| JWK member | Meaning | Notes |
|---|---|---|
| **kty** | Key type, e.g., OKP, EC, RSA, oct | Insufficient alone to determine purpose or allowed callers |
| **crv** | Curve/type for certain key types | Must align with algorithm and library |
| **use** | Public key use, commonly **sig** or **enc** | Expresses intent, not IAM |
| **key_ops** | Allowed operations, e.g., sign/verify/encrypt/decrypt/wrapKey/unwrapKey/deriveKey | If paired with `use`, must remain semantically consistent |
| **alg** | Intended algorithm for the key per JOSE | Never accept arbitrary algorithms from token headers |
| **kid** | Key identifier | Neither a secret nor an access grant |

A **public** JWK showing metadata for signature verification:

~~~json
{
  "kty": "OKP",
  "crv": "Ed25519",
  "kid": "billing-sign-v4",
  "use": "sig",
  "key_ops": ["verify"],
  "alg": "EdDSA",
  "x": "<BASE64URL_PUBLIC_KEY_BYTES>"
}
~~~

The **placeholder** above is not a live key; it illustrates fields only. **Never include private key members in a public JWKS.** An issuer keeps its private key separately; JWKS publishes public verification material.

Key points:

- **use = sig** and **key_ops = verify** in a public JWK make sense: the public key only verifies, while the private key signs separately.
- **use = enc** does not authorize opening every tenant's EDK; recipient identity and application policies still govern access.
- Declared **key_ops** and **alg** do not secure a key if the verifier **skips checks** or **trusts an untrusted JWK**.
- For JWTs, **`alg`/`kid` from the token header are untrusted inputs**. Verifiers must fix an algorithm allowlist, issuer, audience, trust source, and key selection logic.
- A server may publish a new JWK in JWKS while **verifier caches** hold old keys; key rotation/withdrawal needs TTL, trust, and token-lifetime policies.

Inconsistencies that must be rejected or handled per protocol policy:

~~~text
JWK: use = "sig", key_ops = ["unwrapKey"]
Contradiction: key intended for signing yet declares unwrap.

JWK: alg = "EdDSA", key type = oct (shared symmetric secret)
Incompatible with the key type expected for EdDSA.

Request: JWT header asks for "alg":"none" or an arbitrary key URL
Verifier policy must never be overridden by self-declared token headers.
~~~

### 5.2. X.509: KeyUsage and ExtendedKeyUsage (EKU)

An X.509 certificate can carry:

- **KeyUsage**: permitted public-key operations or uses attested by the certificate, e.g., digitalSignature, keyEncipherment, keyAgreement, keyCertSign.
- **ExtendedKeyUsage (EKU)**: narrower application contexts, e.g., serverAuth, clientAuth, codeSigning, or other profiles.
- **Subject Alternative Name (SAN)**: identities (DNS, URI, etc.) verified by the CA per enrollment policy.

For an **mTLS client certificate**, checking "signed by a CA" is not enough. The peer must check **certificate path, validity, SAN/trust domain, KeyUsage/EKU per profile, revocation status**, and authorization for the service/route.

For a **code signing certificate**, matching keyUsage and EKU indicate **CodeSigning** intent, yet the certificate **does not prove the build pipeline approved the artifact** or that the private key remained uncompromised.

**Never equate X.509 KeyUsage = JWK use = inventory `keyPurpose`.** They complement each other with distinct scopes and enforcement mechanisms. A certificate lacking EKU or carrying broad EKU must be checked against a **validation profile**, never blindly accepted for all purposes.

### 5.3. PKCS#11: Usage attributes on key objects

In PKCS#11, keys/tokens can hold attributes controlling operations and extractability:

| Conceptual attribute | Usage meaning |
|---|---|
| **CKA_ENCRYPT / CKA_DECRYPT** | Key permits Encrypt/Decrypt under matching mechanisms |
| **CKA_SIGN / CKA_VERIFY** | Key permits Sign/Verify |
| **CKA_WRAP / CKA_UNWRAP** | Key permits Wrap/Unwrap of material |
| **CKA_DERIVE** | Key permits DeriveKey |
| **CKA_SENSITIVE** | Constrains querying sensitive components per token |
| **CKA_EXTRACTABLE** | Controls exportability of key material |
| **CKA_LABEL / CKA_ID** | Object identifier/label, not authorization |

**Specific attributes have token/provider-dependent semantics and mutability constraints.** A token can block unsupported operations inside the HSM. Even when **CKA_SIGN = true**, you must control **who logs into the token/session and what content may be signed**. An HSM can become a signing oracle if policy checks only the operation while ignoring business purpose.

Conversely, setting **purpose = INVOICE_SIGNATURE** inside `CKA_LABEL` or an external registry **does not create token-enforced restrictions** on invoice content.

### 5.4. KMS: Provider usage differs from business purpose

A KMS typically models **key type, key usage, allowed algorithms, state, IAM/key policies, resource tags/labels, and grants**. Field names and valid combinations vary by vendor; for instance, a provider may separate **encrypt/decrypt** keys from **sign/verify** keys without offering a native field for **"sign only manager-approved invoices."**

Design in multiple layers:

~~~text
Application key inventory:
    keyPurpose = BILLING_INVOICE_SIGNATURE
    owner = billing-security-owner
    tenant = tenant-a
    allowedService = billing-signer
    keyRef = provider key ID/version

Provider crypto policy:
    key type = asymmetric signing key
    algorithms = approved signature suite
    allow principal billing-signer -> Sign
    deny raw private key export / policy mutation

Business authorization:
    invoiceId belongs to tenant-a
    invoice status = approved for signing
    canonical message = matches invoice schema

Audit:
    requestId, principal, invoiceRef, keyRef/version,
    authorization decision, Sign result, timestamp
~~~

**Tags/labels usually aid management, reporting, or conditional policies where supported; they do not inherently lock cryptographic operations.** If a principal can edit tags or registry metadata to flip purpose, design against **metadata tampering** and privilege escalation such as "change label to allowed then call Sign."

### 5.5. Comparing three control types

| Type | Example | What it can assure | What it cannot assure alone |
|---|---|---|---|
| **Descriptive metadata** | Inventory keyPurpose, owner, label | Querying, management, review, policy input | Blocking HSM math if application is bypassed |
| **Provider-enforced attribute/policy** | HSM CKA_WRAP; KMS key usage and IAM | Rejecting operations disallowed by provider | Whether caller is authorized for specific business records |
| **Application/domain authorization** | Billing may Sign approved invoices | Binding requests to purpose, tenant, business state | Stopping direct KMS calls if provider grants are too broad |

Strong control requires **all three layers tied together via exact identity/key references**, without any layer claiming to replace another.

## 6. Architecture for checking purpose on key use

### 6.1. Standard flow: request → metadata → provider

~~~mermaid
sequenceDiagram
    participant Caller as Authenticated caller
    participant App as Crypto application
    participant Registry as Trusted Key Registry
    participant Policy as Policy decision
    participant KMS as KMS/HSM
    participant Audit as Audit store
    Caller->>App: action, recordRef, desired key purpose
    App->>App: AuthN + resource/tenant authorization
    App->>Registry: Resolve immutable keyRef/version
    Registry-->>App: purpose, algorithm, state, owner, policyRef
    App->>Policy: Check action + purpose + principal + resource + state
    alt Denied
        Policy-->>App: DENY + reason code
        App->>Audit: Deny event, no raw secret
        App-->>Caller: Controlled denial
    else Allowed
        Policy-->>App: ALLOW under approved constraints
        App->>KMS: Operation with scoped identity/keyRef/context
        KMS-->>App: Crypto result or provider denial
        App->>Audit: KeyRef/version, operation, principal, outcome
        App-->>Caller: Authorized result
    end
~~~

**Fetch metadata from a trusted registry using a validated keyRef**, rather than trusting fields from an HTTP request as policy. Because **aliases** can shift, resolve **immutable provider key references/versions** for historical ciphertexts/signatures.

### 6.2. Conditions that must all hold

Before calling a crypto API, decision logic should verify at least:

1. **Identity:** valid token/certificate, issuer/audience/subject; is principal allowed to use the key?
2. **Resource authorization:** is the caller authorized for the requested invoice/record/tenant?
3. **Environment/tenant:** is the key scoped strictly to production/staging and the tenant?
4. **Key reference:** exact key ID, version, provider account/partition/region—never altered by untrusted input?
5. **Purpose:** does the operation match both `keyPurpose` and `businessPurpose`?
6. **Algorithm/key type:** is the algorithm allowlisted and compatible with material and protocol?
7. **Key state/cryptoperiod:** ACTIVE for new Encrypt/Sign; historical Decrypt/Verify permitted per policy?
8. **Exportability:** could the operation expose raw private key/KEK outside boundaries against policy?
9. **Quotas/usage policy:** limits, approvals, grant TTLs, signing or unwrapping conditions?
10. **Provider enforcement:** does the provider itself enforce AuthN/AuthZ rather than client-side checks alone?

**Correct metadata alone does not stop RCE.** An attacker compromising a workload permitted to call KMS/HSM directly can bypass a controller-only gate. Use **scoped KMS/HSM policies, separated workload roles, or a crypto gateway** to seal bypass paths per threat model.

### 6.3. Separating administrator and user roles

| Role | Responsibilities | Should not have by default |
|---|---|---|
| **Key owner** | Define keyPurpose and businessPurpose, cryptoperiod, data dependencies | Unilateral export of raw root/KEK |
| **Security administrator** | Approve taxonomy, policies, IAM, exportability, SoD | Sign/Decrypt permissions on business data |
| **KMS/HSM operator** | Create/rotate/backup/restore keys per approval | Using any key for any arbitrary purpose |
| **Service owner** | Define operation needs and business resource scope | Editing keyPurpose to gain extra permissions |
| **Workload principal** | Call only granted crypto operations | ManagePolicy, ExportKey, DestroyKey |
| **Independent auditor** | Reconcile metadata, provider attributes, grants, logs | Editing policies and self-approving findings |

**Never let a principal allowed to Sign modify purpose metadata or CreateGrants** to expand its capabilities. Sensitive actions like changing `keyPurpose`, exporting raw material, altering key policies, or destroying keys require **independent approval and an audit trail**.

## 7. Purpose metadata in envelope encryption

A typical envelope record looks like:

~~~text
Plaintext record
    |
    | AES-GCM Encrypt with DEK purpose=CONTENT_ENCRYPTION
    v
Content ciphertext + tag + nonce

Plaintext DEK
    |
    | Wrap with KEK purpose=DATA_KEY_WRAPPING
    v
Encrypted DEK (EDK)

Envelope stores:
  contentCiphertext/tag/nonce
  encryptedDEK/wrap parameters
  content keyRef/version, wrapping keyRef/version
  format, algorithm, tenant, record, AAD context
~~~

**DEK and KEK have distinct purposes**. Key purpose metadata stops the system from passing a **content DEK** into a **WrapKey** API as a KEK simply because both carry 256-bit entropy.

### 7.1. Content purpose and wrapping purpose are separate namespaces

An envelope can declare two independent references:

~~~json
{
  "envelopeVersion": 2,
  "tenantId": "tenant-a",
  "recordId": "invoice-001",
  "content": {
    "algorithm": "AES-256-GCM",
    "keyPurpose": "CONTENT_ENCRYPTION",
    "dekRef": "tenant-a-invoice-dek/v7",
    "nonce": "<BASE64_CONTENT_NONCE>",
    "ciphertextWithTag": "<BASE64_CONTENT_CIPHERTEXT>"
  },
  "wrapping": {
    "algorithm": "AES-KW",
    "keyPurpose": "DATA_KEY_WRAPPING",
    "kekRef": "tenant-a-kek/v3",
    "encryptedDek": "<BASE64_EDK>"
  }
}
~~~

This format is **illustrative only**, not a replacement for provider ciphertext blobs or approved envelope schemas. **Any purpose field read from storage could be tampered with** if storage is untrusted; verify against a **trusted registry + authenticated context** instead of trusting self-describing JSON.

### 7.2. AAD and purpose binding

With AES-GCM, AAD can bind **tenant, record, content format version, key purpose, and DEK identifier**:

~~~text
contentAAD =
    encodeLengthPrefixed(
      "content:aes-gcm:v2",
      tenantId, recordId, contentDekId, contentPurpose
    )
~~~

**AAD is not secret and does not prove caller authorization.** If an attacker supplies **tenantId = victim** to a service holding overly broad KMS Unwrap grants, the tag might validate even though authorization failed. Verify tenant/record against the authenticated principal and storage ownership **before Unwrapping**.

**Keeping content AAD separate from wrapping metadata** matters during KEK rewraps. If the content tag binds **KEK version** and that version changes, content ciphertexts will fail verification unless re-encrypted/re-authenticated under a migration plan.

### 7.3. Purpose after rotation

When rotating **KEK-v3 → KEK-v4**:

- Purpose stays **DATA_KEY_WRAPPING**; key ID/version updates to point to the new material.
- Historical EDKs may still require KEK-v3 to Unwrap.
- **Rewrap** preserves the DEK and updates only its wrapping protection; content purpose does not change.
- If **DEK-v7 leaked**, rewrapping does not restore confidentiality; evaluate **DEK rotation and re-encryption**.

Changing purpose from **CONTENT_ENCRYPTION** to **DATA_KEY_WRAPPING** is not a metadata rotation. It is a **change in security boundary design**; safely create a new key with the proper purpose and migrate data under a controlled workflow.

## 8. Purpose metadata in digital signatures, JWT, and mTLS

### 8.1. Signing invoices differs from signing JWTs

Both systems might use Ed25519:

~~~text
billing-signing:
   purpose = BILLING_INVOICE_SIGNATURE
   operation = SIGN invoice canonical bytes
   allowedPrincipal = billing-signer
   provider = HSM non-exportable key

jwt-issuer-signing:
   purpose = JWT_ACCESS_TOKEN_SIGNATURE
   operation = SIGN token per issuer/audience/claims policy
   allowedPrincipal = token-issuer
   provider = KMS/HSM signing key
~~~

**Do not reuse the same private key across both purposes** without explicit justification and security review. If one private key leaks or its Sign permission is abused, separating key material prevents one incident from impacting both protocols.

Even when both services hold **SIGN**, key purpose metadata cannot confirm whether a message is an **approved invoice** or a **validly claimed JWT**. That requires **domain authorization, canonical message encoding, issuer/audience checks, approvals, and auditing**.

### 8.2. Token headers, JWKS, and algorithm confusion

A JWT/JWS verifier requires:

- A set of trusted **issuers and public keys**—never fetch keys from arbitrary token URLs.
- An **algorithm allowlist** binding key type/alg/issuer rather than trusting modes from unverified headers.
- `kid` resolved within a trusted JWKS/key registry, not treated as a bearer credential.
- Checks for **issuer, audience, expiry, token type, signature, and business authorization**.
- Policies for **retired/compromised verification keys**, JWKS caching, and session history.

**Key purpose metadata = JWT_SIGNATURE** helps block using an invoice-signing key to Verify an access token, yet does not replace full token validation.

### 8.3. mTLS and certificate purpose

A `clientAuth` certificate authenticates a service to a gateway, yet **does not grant KMS Unwrap rights**. X.509 **EKU, SAN, chain, and trust** are verified at the TLS layer; afterward, key-use policy decides whether that service identity may use **tenant A's KEK**.

Never treat **certificate keyUsage digitalSignature** as permission to sign arbitrary business records. TLS client authentication and invoice signing are **distinct business purposes** and should have separate keypairs, trust, and approvals when appropriate.

## 9. Purpose, key state, and cryptoperiod: Three independent axes

Suppose a private signing key is created with **purpose = BILLING_INVOICE_SIGNATURE**. That purpose never changes just because the key changes state:

~~~mermaid
stateDiagram-v2
    [*] --> PRE_ACTIVE: Create and validate policy
    PRE_ACTIVE --> ACTIVE: Approve/activate
    ACTIVE --> RETIRED: New-signing window ends
    ACTIVE --> SUSPENDED: Incident or pause
    SUSPENDED --> ACTIVE: Review/approval if safe
    SUSPENDED --> COMPROMISED: Evidence of material leak
    RETIRED --> DESTROYED: Retention/dependencies end
    COMPROMISED --> DESTROYED: Migration/retention review
    DESTROYED --> [*]
~~~

This is a **conceptual state model**, not the exact state list of every KMS. In practice:

- **ACTIVE** allows new SIGN/ENCRYPT while the cryptoperiod remains valid.
- **RETIRED** may allow **historical VERIFY/DECRYPT** per policy and key type, while barring new Sign/Encrypt.
- **SUSPENDED** blocks operations pending review, depending on threat model/provider.
- **COMPROMISED** triggers incident response; never flip back to ACTIVE merely by editing metadata.
- **DESTROYED** happens only after reviewing **ciphertexts, EDKs, archives, backups, escrow, and Verify needs**.

A **cryptoperiod** does not always equal the key object's lifetime. A key can pass its deadline for **new signatures** while its public key remains needed to **verify historical signatures**. Conversely, a compromised non-exportable private key must not keep Signing merely because its scheduled period has time left.

### 9.1. Operation matrix by state

| Model state | New ENCRYPT/SIGN/WRAP | Historical DECRYPT/VERIFY/UNWRAP | Notes |
|---|---|---|---|
| **PRE_ACTIVE** | No | No, except tests in approved environments | Awaiting activation/policy review |
| **ACTIVE** | Yes, if purpose/IAM/cryptoperiod match | Yes, if authorized | Does not mean every caller has access |
| **RETIRED** | No | Possibly, per retention/trust policy | Requires historical version and algorithm |
| **SUSPENDED** | No | No, or heavily restricted per provider | Never bypass just for availability |
| **COMPROMISED** | No | Only via controlled incident workflows | Assess key replacement and data migration |
| **DESTROYED** | No | No using destroyed material | Account for all copies/recovery paths |

**Existence of a `keyRef` does not prove usability.** State checks must read from a **trusted registry/provider** respecting **effective times and propagation**, never trusting an unbounded state cache.

### 9.2. Key ID/version differs from purpose

Example:

~~~text
billing-signing / version 4:
    purpose = BILLING_INVOICE_SIGNATURE
    state   = RETIRED (no new Sign)

billing-signing / version 5:
    purpose = BILLING_INVOICE_SIGNATURE
    state   = ACTIVE
~~~

**Rotation generates/activates new material** for the same purpose. Never edit v4's metadata version field to 5 and claim the key rotated. Additionally, an alias like **billing-signing-current** can change target; historical signatures and ciphertexts must record their **immutable key ID/version**.

### 9.3. Handling an actual purpose change

Changing from **JWT_TOKEN_SIGNING** to **CODE_SIGNING** is not updating a label. Required steps:

1. **Key owner** confirms the new business purpose, trust impact, and recipients.
2. **Security** reviews algorithm/key usage, key reuse, and cross-protocol attacks.
3. **KMS/HSM operator** creates a new key in an appropriate boundary with separate grants.
4. **Application** updates canonical message schema, keyRef, protocol validation, IAM, and auditing.
5. **Verifiers/recipients** receive new public keys/trust anchors/versions from trusted sources.
6. **Historical data** is preserved or migrated per policy; the old key is retired/revoked properly.

Never let a service sign arbitrary data with an existing private key simply because JCA allows calling `Signature.sign()`.

## 10. Governance and metadata quality

### 10.1. Who creates, approves, and modifies purpose?

| Action | Proposer | Accountable | Implementer | Verification |
|---|---|---|---|---|
| Create purpose taxonomy | Security architecture | Security governance | Platform registry team | Independent reviewer |
| Provision key with new purpose | Service owner | Key owner | KMS/HSM operator | Security + audit |
| Grant Sign/Unwrap access | Application owner | Key owner + Security per risk | IAM/KMS operator | Negative test |
| Transition key state | Service/key owner | Key owner | Authorized operator | Lifecycle audit |
| Rotate key | Key owner or incident team | Key owner | Operator/migration worker | Restore/Verify test |
| Change business purpose | Service owner | Security + Key owner | New-key migration team | Audit & compatibility test |
| Destroy key | Key owner | Approver per retention/SoD | KMS/HSM custodian | Dependency + backup review |

When **changing purpose or allowed operations**, record **before/after metadata, policy revision, approver, principal, timestamp, impact assessment, and provider verification outcomes**. One person must never approve policy changes to allow Sign and then sign data outside workflow.

### 10.2. Checking consistency from inventory to provider

Example drift:

~~~text
Inventory:
    purpose = DATA_KEY_WRAPPING
    allowedOperations = [WRAP, UNWRAP]

Provider:
    IAM grant for service-X includes out-of-scope Decrypt and GenerateMac
    or HSM token has CKA_SIGN=true on the key

=> Inventory looks clean, while provider permits other usage paths.
~~~

Reconcile periodically or on change:

- Does **provider key type/algorithm** match purpose and inventory?
- Do **provider grants/roles** exceed allowed operations/tenants?
- Do **PKCS#11 attributes** enable unintended operations?
- Do **JWK/JWKS** declare `use`/`key_ops`/`alg` consistently with key type?
- Do **X.509 certificate profiles** enforce matching EKU/SAN and trust?
- Are **key states/rotations** synchronized to consumers/caches/trust stores?
- Are **owners/services** still active rather than orphaned keys or leavers?

**Mismatches must be tracked as exceptions with an owner, priority, deadline, and mitigation**—never silently edit inventory labels to "legitimize" overly broad permissions.

### 10.3. Do not treat arbitrary data as source of truth

An attacker can alter envelope metadata to **keyPurpose = JWT_SIGNATURE** or flip JWK **use = sig**. If the application trusts storage/token metadata without checking a trusted registry, an attacker can pull off **purpose substitution**.

Source classification:

| Source | Appropriate trust level |
|---|---|
| **Trusted key registry** with IAM, change approval, and audit | Primary reference for purpose/keyRef by design |
| **Provider-verified KMS/HSM key attributes** | Enforcement source for key type/usage/state |
| **Certificates/JWKs from trusted issuers** | Public metadata per protocol trust/policy |
| **Envelopes/JSON in database** | Mutable data requiring authenticity/binding and authorization |
| **HTTP body/query/JWT header** | Untrusted input, never a policy source |
| **Logs or imported CSV files** | Evidence/auxiliary only; validate before updating permissions |

Never use a **client-provided `keyPurpose`** to edit the key registry or grant permissions. When a request legitimately specifies a desired purpose, treat it as **a claim for policy to validate**, never as proof that policy permits it.

## 11. Java 17: Policy gate enforcing key purpose metadata before key use

The example creates **two key families with independent material**: AES-GCM for **CONTENT_ENCRYPTION** and Ed25519 for **BILLING_INVOICE_SIGNATURE**. Metadata sits in an **application-trusted mock registry**, never accepted from an HTTP body. Each key tracks **immutable keyRef/version, algorithm, purpose, business purpose, tenant, environment, key state, cryptoperiod, and per-service grants**.

A **PolicyGate** checks:

- Service identity is authenticated (mocked via a flag in the demo).
- Tenant/environment matches key metadata.
- Business authorization for the record is verified.
- Expected purpose and business purpose match the authoritative metadata.
- Algorithm is compatible with purpose, and operation is permitted by both purpose and grants.
- Key state is **ACTIVE** for new Encrypt/Sign; **RETIRED** permits Decrypt/Verify per policy.
- New-operation window has not expired.

If ALLOWED, the crypto layer calls Java JCA. For Ed25519, the service signs a **versioned, length-prefixed canonical invoice message**, never arbitrary user strings. For AES-GCM, AAD binds tenant, record, and purpose.

**Important:** This is an academic demo; **it lacks IdP/KMS/HSM, real provider IAM, approval workflows, or non-exportable keys**. In production, Java-layer metadata checks must be backed by **KMS/HSM key usage attributes and IAM** so an attacker cannot bypass them via direct provider calls. The code writes no files unless a learner saves the Java source locally to run it.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.Signature;
import java.time.Duration;
import java.time.Instant;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class KeyPurposeMetadataDemo {
    enum Purpose {
        CONTENT_ENCRYPTION, DATA_KEY_WRAPPING,
        DIGITAL_SIGNATURE, HMAC_AUTHENTICATION
    }
    enum Operation {
        ENCRYPT, DECRYPT, WRAP, UNWRAP,
        SIGN, VERIFY, GENERATE_MAC, VERIFY_MAC
    }
    enum Algorithm {
        AES_256_GCM, AES_KW, ED25519, HMAC_SHA256
    }
    enum State {
        ACTIVE, RETIRED, SUSPENDED, COMPROMISED
    }

    private static final SecureRandom RNG = new SecureRandom();
    private static final String ENVIRONMENT = "production";

    record KeyRef(String keyId, int version) {
        KeyRef {
            if (keyId == null || keyId.isBlank() || version < 1) {
                throw new IllegalArgumentException("Invalid key reference");
            }
        }
    }

    record Metadata(
            KeyRef ref,
            Purpose purpose,
            String businessPurpose,
            Algorithm algorithm,
            String tenantId,
            String environment,
            State state,
            Instant newUseUntil,
            Map<String, Set<Operation>> grants) {
        Metadata {
            Objects.requireNonNull(ref);
            Objects.requireNonNull(purpose);
            Objects.requireNonNull(algorithm);
            Objects.requireNonNull(state);
            Objects.requireNonNull(newUseUntil);
            if (businessPurpose == null || businessPurpose.isBlank()
                    || tenantId == null || tenantId.isBlank()
                    || environment == null || environment.isBlank()
                    || grants == null) {
                throw new IllegalArgumentException("Invalid metadata");
            }
            // Demo uses immutable Sets; provider policies must still enforce.
            Map<String, Set<Operation>> copy = new HashMap<>();
            grants.forEach((principal, operations) ->
                    copy.put(principal, Set.copyOf(operations)));
            grants = Map.copyOf(copy);
        }

        Metadata withState(State updated) {
            return new Metadata(
                    ref, purpose, businessPurpose, algorithm,
                    tenantId, environment, updated,
                    newUseUntil, grants);
        }
    }

    record Entry(
            Metadata metadata,
            SecretKey symmetricKey,
            KeyPair signingKeyPair) {}

    static final class TrustedRegistry {
        private final Map<KeyRef, Entry> entries = new HashMap<>();

        void add(Entry entry) {
            Objects.requireNonNull(entry);
            if (entries.putIfAbsent(
                    entry.metadata().ref(), entry) != null) {
                throw new IllegalArgumentException("Duplicate keyRef");
            }
        }

        Entry get(KeyRef ref) {
            return entries.get(ref);
        }

        // Demo only: production requires approvals and IAM to alter state.
        void setState(KeyRef ref, State state) {
            Entry old = entries.get(ref);
            if (old == null) {
                throw new IllegalArgumentException("Unknown key");
            }
            entries.put(ref, new Entry(
                    old.metadata().withState(state),
                    old.symmetricKey(), old.signingKeyPair()));
        }
    }

    record Identity(
            String principal,
            String tenantId,
            String environment,
            boolean authenticated) {}

    record Request(
            Identity identity,
            KeyRef keyRef,
            Purpose expectedPurpose,
            String expectedBusinessPurpose,
            Operation operation,
            boolean resourceAuthorized) {}

    record Decision(boolean allowed, String reason) {}

    static boolean compatible(
            Purpose purpose, Algorithm algorithm, Operation operation) {
        return switch (purpose) {
            case CONTENT_ENCRYPTION ->
                    algorithm == Algorithm.AES_256_GCM
                    && (operation == Operation.ENCRYPT
                        || operation == Operation.DECRYPT);
            case DATA_KEY_WRAPPING ->
                    algorithm == Algorithm.AES_KW
                    && (operation == Operation.WRAP
                        || operation == Operation.UNWRAP);
            case DIGITAL_SIGNATURE ->
                    algorithm == Algorithm.ED25519
                    && (operation == Operation.SIGN
                        || operation == Operation.VERIFY);
            case HMAC_AUTHENTICATION ->
                    algorithm == Algorithm.HMAC_SHA256
                    && (operation == Operation.GENERATE_MAC
                        || operation == Operation.VERIFY_MAC);
        };
    }

    static boolean historical(Operation operation) {
        return operation == Operation.DECRYPT
                || operation == Operation.UNWRAP
                || operation == Operation.VERIFY
                || operation == Operation.VERIFY_MAC;
    }

    static Decision authorize(TrustedRegistry registry, Request req) {
        if (req == null || req.identity() == null
                || req.keyRef() == null || req.expectedPurpose() == null
                || req.operation() == null
                || req.expectedBusinessPurpose() == null) {
            return new Decision(false, "INVALID_REQUEST");
        }
        Identity caller = req.identity();
        if (!caller.authenticated()) {
            return new Decision(false, "IDENTITY_NOT_TRUSTED");
        }
        Entry entry = registry.get(req.keyRef());
        if (entry == null) {
            return new Decision(false, "KEY_NOT_FOUND");
        }
        Metadata meta = entry.metadata();
        if (!meta.tenantId().equals(caller.tenantId())
                || !meta.environment().equals(caller.environment())
                || !req.resourceAuthorized()) {
            return new Decision(false, "RESOURCE_OR_SCOPE_DENIED");
        }
        if (meta.purpose() != req.expectedPurpose()
                || !meta.businessPurpose().equals(
                        req.expectedBusinessPurpose())) {
            return new Decision(false, "PURPOSE_MISMATCH");
        }
        if (!compatible(
                meta.purpose(), meta.algorithm(), req.operation())) {
            return new Decision(false, "ALGORITHM_OR_OP_MISMATCH");
        }
        Set<Operation> serviceOps =
                meta.grants().get(caller.principal());
        if (serviceOps == null || !serviceOps.contains(req.operation())) {
            return new Decision(false, "PRINCIPAL_NOT_GRANTED");
        }
        if (meta.state() == State.SUSPENDED
                || meta.state() == State.COMPROMISED) {
            return new Decision(false, "KEY_STATE_DENIED");
        }
        if (meta.state() == State.RETIRED
                && !historical(req.operation())) {
            return new Decision(false, "RETIRED_HISTORICAL_ONLY");
        }
        if (!historical(req.operation())
                && !Instant.now().isBefore(meta.newUseUntil())) {
            return new Decision(false, "NEW_USE_PERIOD_EXPIRED");
        }
        return new Decision(true, "APPROVED_FOR_KEY_USE");
    }

    static Entry require(
            TrustedRegistry registry, Request req) {
        Decision decision = authorize(registry, req);
        if (!decision.allowed()) {
            throw new SecurityException(decision.reason());
        }
        return registry.get(req.keyRef());
    }

    static void putString(DataOutputStream out, String value)
            throws Exception {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    static byte[] contentAad(
            String tenant, String record, KeyRef ref) throws Exception {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(output)) {
            out.writeInt(1);
            putString(out, "CONTENT_ENCRYPTION");
            putString(out, tenant);
            putString(out, record);
            putString(out, ref.keyId());
            out.writeInt(ref.version());
        }
        return output.toByteArray();
    }

    record Envelope(byte[] nonce, byte[] ciphertextWithTag) {
        Envelope {
            nonce = nonce.clone();
            ciphertextWithTag = ciphertextWithTag.clone();
        }
        @Override
        public byte[] nonce() {
            return nonce.clone();
        }
        @Override
        public byte[] ciphertextWithTag() {
            return ciphertextWithTag.clone();
        }
    }

    static Envelope encrypt(
            TrustedRegistry registry, Request req,
            String recordId, byte[] plaintext) throws Exception {
        if (req.operation() != Operation.ENCRYPT) {
            throw new SecurityException("Wrong crypto entrypoint");
        }
        Entry entry = require(registry, req);
        byte[] nonce = new byte[12];
        RNG.nextBytes(nonce);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, entry.symmetricKey(),
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(contentAad(
                req.identity().tenantId(), recordId, req.keyRef()));
        return new Envelope(nonce, cipher.doFinal(plaintext));
    }

    static byte[] decrypt(
            TrustedRegistry registry, Request req,
            String recordId, Envelope envelope) throws Exception {
        if (req.operation() != Operation.DECRYPT) {
            throw new SecurityException("Wrong crypto entrypoint");
        }
        Entry entry = require(registry, req);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, entry.symmetricKey(),
                new GCMParameterSpec(128, envelope.nonce()));
        cipher.updateAAD(contentAad(
                req.identity().tenantId(), recordId, req.keyRef()));
        return cipher.doFinal(envelope.ciphertextWithTag());
    }

    static byte[] canonicalInvoice(
            String tenant, String invoiceId, long amountMinor)
            throws Exception {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(output)) {
            out.writeInt(1);
            putString(out, "BILLING_INVOICE_SIGNATURE");
            putString(out, tenant);
            putString(out, invoiceId);
            out.writeLong(amountMinor);
        }
        return output.toByteArray();
    }

    static byte[] sign(
            TrustedRegistry registry, Request req,
            byte[] canonicalMessage) throws Exception {
        if (req.operation() != Operation.SIGN) {
            throw new SecurityException("Wrong crypto entrypoint");
        }
        Entry entry = require(registry, req);
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(entry.signingKeyPair().getPrivate());
        signer.update(canonicalMessage);
        return signer.sign();
    }

    static boolean verify(
            TrustedRegistry registry, Request req,
            byte[] canonicalMessage, byte[] signature)
            throws Exception {
        if (req.operation() != Operation.VERIFY) {
            throw new SecurityException("Wrong crypto entrypoint");
        }
        Entry entry = require(registry, req);
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(entry.signingKeyPair().getPublic());
        verifier.update(canonicalMessage);
        return verifier.verify(signature);
    }

    static Request request(
            Identity who, KeyRef ref, Purpose purpose,
            String businessPurpose, Operation operation) {
        // resourceAuthorized=true is ONLY simulated mock data.
        return new Request(
                who, ref, purpose, businessPurpose, operation, true);
    }

    public static void main(String[] args) throws Exception {
        TrustedRegistry registry = new TrustedRegistry();
        Instant newUseUntil = Instant.now().plus(Duration.ofDays(7));

        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        KeyRef dataRef = new KeyRef("tenant-a-content-dek", 7);
        registry.add(new Entry(new Metadata(
                dataRef, Purpose.CONTENT_ENCRYPTION,
                "INVOICE_PII", Algorithm.AES_256_GCM,
                "tenant-a", ENVIRONMENT, State.ACTIVE,
                newUseUntil, Map.of(
                        "invoice-writer", Set.of(Operation.ENCRYPT),
                        "invoice-reader", Set.of(Operation.DECRYPT))),
                generator.generateKey(), null));

        KeyPairGenerator pairGenerator =
                KeyPairGenerator.getInstance("Ed25519");
        KeyRef signRef = new KeyRef("billing-signing", 4);
        registry.add(new Entry(new Metadata(
                signRef, Purpose.DIGITAL_SIGNATURE,
                "BILLING_INVOICE_SIGNATURE", Algorithm.ED25519,
                "tenant-a", ENVIRONMENT, State.ACTIVE,
                newUseUntil, Map.of(
                        "billing-signer", Set.of(Operation.SIGN),
                        "billing-verifier", Set.of(Operation.VERIFY))),
                null, pairGenerator.generateKeyPair()));

        Identity writer = new Identity(
                "invoice-writer", "tenant-a", ENVIRONMENT, true);
        Identity reader = new Identity(
                "invoice-reader", "tenant-a", ENVIRONMENT, true);
        Identity signer = new Identity(
                "billing-signer", "tenant-a", ENVIRONMENT, true);
        Identity verifier = new Identity(
                "billing-verifier", "tenant-a", ENVIRONMENT, true);
        Identity otherTenant = new Identity(
                "invoice-writer", "tenant-b", ENVIRONMENT, true);

        byte[] sample = "Synthetic invoice payload"
                .getBytes(StandardCharsets.UTF_8);
        Envelope envelope = encrypt(
                registry, request(writer, dataRef,
                        Purpose.CONTENT_ENCRYPTION,
                        "INVOICE_PII", Operation.ENCRYPT),
                "invoice-001", sample);
        byte[] recovered = decrypt(
                registry, request(reader, dataRef,
                        Purpose.CONTENT_ENCRYPTION,
                        "INVOICE_PII", Operation.DECRYPT),
                "invoice-001", envelope);
        System.out.println("AES-GCM roundtrip: "
                + Arrays.equals(sample, recovered));
        Arrays.fill(recovered, (byte) 0);

        byte[] invoice = canonicalInvoice(
                "tenant-a", "invoice-001", 100_000L);
        byte[] signature = sign(
                registry, request(signer, signRef,
                        Purpose.DIGITAL_SIGNATURE,
                        "BILLING_INVOICE_SIGNATURE", Operation.SIGN),
                invoice);
        System.out.println("Invoice signature verifies: "
                + verify(registry, request(verifier, signRef,
                        Purpose.DIGITAL_SIGNATURE,
                        "BILLING_INVOICE_SIGNATURE", Operation.VERIFY),
                        invoice, signature));

        Decision wrongPurpose = authorize(registry, request(
                signer, dataRef, Purpose.DIGITAL_SIGNATURE,
                "BILLING_INVOICE_SIGNATURE", Operation.SIGN));
        System.out.println("Sign using DEK denied: "
                + !wrongPurpose.allowed());

        Decision crossTenant = authorize(registry, request(
                otherTenant, dataRef, Purpose.CONTENT_ENCRYPTION,
                "INVOICE_PII", Operation.ENCRYPT));
        System.out.println("Cross-tenant denied: "
                + !crossTenant.allowed());

        registry.setState(signRef, State.RETIRED);
        Decision retiredSign = authorize(registry, request(
                signer, signRef, Purpose.DIGITAL_SIGNATURE,
                "BILLING_INVOICE_SIGNATURE", Operation.SIGN));
        System.out.println("Retired cannot Sign: "
                + !retiredSign.allowed());
        System.out.println("Retired can Verify under demo policy: "
                + verify(registry, request(verifier, signRef,
                        Purpose.DIGITAL_SIGNATURE,
                        "BILLING_INVOICE_SIGNATURE", Operation.VERIFY),
                        invoice, signature));

        Arrays.fill(sample, (byte) 0);
        Arrays.fill(invoice, (byte) 0);
        // SecretKey/Cipher/KeyPair may retain copies in the JVM.
        // This is NOT a guarantee of complete zeroization of all copies.
    }
}
~~~

Save the code above as **KeyPurposeMetadataDemo.java** and run with **JDK 17+**:

~~~bash
javac KeyPurposeMetadataDemo.java
java KeyPurposeMetadataDemo
~~~

Expected logical output:

~~~text
AES-GCM roundtrip: true
Invoice signature verifies: true
Sign using DEK denied: true
Cross-tenant denied: true
Retired cannot Sign: true
Retired can Verify under demo policy: true
~~~

### 11.1. What the example actually proves

The example separates two independent key materials with distinct metadata:

| Test | Key purpose / operation | Outcome |
|---|---|---|
| Writer uses AES-GCM for invoice | CONTENT_ENCRYPTION + ENCRYPT | Permitted for valid principal |
| Reader decrypts same key version | CONTENT_ENCRYPTION + DECRYPT | Permitted and GCM tag verified |
| Billing signs invoice | DIGITAL_SIGNATURE + SIGN | Permitted and Ed25519 signs canonical message |
| Passing DEK into SIGN path | Purpose/algorithm/operation mismatch | Blocked by policy gate |
| Tenant B uses tenant A's DEK | Tenant mismatch | Denied before crypto |
| Signing key transitions to RETIRED | New SIGN | Denied |
| Verifier uses public key of retired version | Historical VERIFY | Permitted under simulated policy |

**In production, public-key Verify usually requires no access to the private key.** The demo stores `KeyPair` in the same registry for brevity; real systems should maintain a **separate public-key distribution/trust store**, keep private signing keys non-exportable, and validate signatures by issuer/record/time policy.

### 11.2. Mandatory caveats when translating from demo to production

1. **Identity is mocked with a boolean `authenticated`**; it does not replace checking token/certificate issuer, audience, signature, expiry, or device/workload attestation.
2. **Business authorization uses a boolean `resourceAuthorized`**; if an API accepts this flag from a request body, it can be bypassed. Decisions must come from a trusted authorization system.
3. **The metadata registry lives in memory and can be mutated by in-process code**; production needs IAM, tamper-resistant auditing, approvals, and provider enforcement.
4. **Keys are generated and held in the JVM**, not non-exportable; key objects/JCA providers can retain copies and cannot be completely zeroized via `Arrays.fill`.
5. **No KMS/HSM IAM, CKA attributes, or secure key usage policy**; ALLOW in Java does not prove the provider allows or forbids the operation.
6. **State RETIRED is a custom model**; real providers may suspend all operations or define different states. Verification trust for old signatures needs its own profile.
7. **No TTL for historical Decrypt/Verify**; production requires retention, key revocation, and business validity/trust policies.
8. **Random 96-bit AES-GCM nonces have non-zero collision probability**; the demo Encrypts once. Across multiple replicas, implement a nonce strategy and invocation limits per DEK.
9. **No envelope wrapping/KEK**, backup/restore, or persistence. When the process drops `SecretKey`, demo ciphertexts cannot be recovered.
10. **No rate limits, quotas, anti-replay, request signing, data classification, persistent auditing, or incident response**.
11. **No comprehensive domain separation across protocols**; invoice signing needs an approved canonical schema, anti-replay, and approval state checks.
12. **Does not prevent direct API bypass** if a workload holds broad provider permissions. Configure provider policies and separate grant creation from Sign/Decrypt permissions.
13. **Does not automatically validate KeyUsage/EKU/JWK `key_ops`**; protocol adapters must check source metadata per applicable standard.
14. **Does not handle state propagation/revision caches**; multi-region KMS/grant updates may not apply instantaneously.

**Key takeaway:** Key purpose should never be inferred from algorithms or filenames. A **trusted metadata + policy gate** helps apps reject bad operations early, yet **ultimate assurance relies on the provider and protocol enforcing those exact same boundaries**.

## 12. Threat model: When purpose metadata is ignored or manipulated

| Mistake / attack vector | Possible consequence | Primary countermeasure |
|---|---|---|
| **Storing only algorithm, omitting purpose** | AES key reused simultaneously as DEK, KEK, or unrelated secret | Initialize immutable purpose and key usage policy per version |
| **Single private key for JWT and invoice signing** | Compromise in one protocol hits the other; cross-domain Sign oracle | Separate keypairs, canonical messages, protocol-bound authz |
| **Signing-purpose key granted Decrypt/Unwrap in HSM** | Provider grants exceed inventory; cross-purpose use | Map purpose → key type/attributes, audit provider policies |
| **Enabling CKA_SIGN on a Wrap-only key** | Token can execute out-of-purpose operations | HSM attribute validation and config reconciliation |
| **Altering purpose label to request new permissions** | Metadata-based privilege escalation | Trusted registry, write IAM/SoD, independent approvals |
| **Trusting keyPurpose from envelope JSON** | Attacker swaps purpose/keyRef | Cross-check registry, authenticated metadata, key ID/version checks |
| **Checking JWK `use` only while trusting token headers** | Algorithm/key substitution, bad signature acceptance | Trusted issuer/JWKS, key type/alg allowlist, JWT validation |
| **Fetching public keys from client-specified URLs** | Encrypts DEKs to attacker or Verifies forged signatures | Authenticated recipient/issuer key distribution |
| **Confusing X.509 clientAuth with business Sign** | mTLS identity signs invoices outside authority | EKU/SAN checks + separate business purpose authorization |
| **Sharing one HMAC key across multiple partners** | One partner leak compromises all partners | Key per partner/protocol, rotation, TTL, anti-replay |
| **Deriving keys without domain separation** | Derived key collision across tenants/purposes | Independent canonical KDF context/encoding, root governance |
| **Expired cryptoperiod yet key keeps Encrypting** | Raises exposure, breaks policy and usage limits | Check ACTIVE/new-use deadline, enforce provider state |
| **Retired key blocks all historical Verify** | Legacy signatures or archives become unusable | Separate new-use cryptoperiod from historical retention |
| **Compromised key gets "purpose fixed" and re-enabled** | Fails to restore secrecy; trusts leaked key | Incident response, fresh material, trust/key migration |
| **`current` alias used to open historical ciphertexts** | Rotation points to wrong version | Immutable keyRef/version stored in ciphertext/envelope |
| **Overly broad KMS Decrypt grant** | Workload becomes multi-tenant decryption oracle | Least privilege, tenant/resource authz, purpose checks |
| **App checks policy while direct KMS calls stay open** | Policy gate bypassed via RCE | Provider policies, separate identities, or trusted crypto gateway |
| **Missing metadata provenance** | Cannot prove who altered purpose, version, or grant | Approved changes, revisions, immutable auditing |
| **Deleting KEK after editing state/label only** | Loses ability to unwrap old EDKs | Dependency inventory, restore tests, retention review |
| **Logging key material alongside purpose to debug** | Creates copies of DEK/KEK/private key in logs | Metadata-only audits, secret redaction, dump controls |

### 12.1. Example key substitution when metadata is unauthenticated

~~~text
Storage record:
    keyRef = tenant-A-dek-v7
    declaredPurpose = CONTENT_ENCRYPTION

Attacker modifies record:
    keyRef = tenant-B-kek-v2
    declaredPurpose = CONTENT_ENCRYPTION

Vulnerable service:
    Trusts declaredPurpose from JSON
    Uses an IAM role allowed to Decrypt/Unwrap any key
    Calls API before verifying tenant/key owner

Secure service:
    Authenticates principal/resource tenant first
    Resolves keyRef from trusted registry in exact namespace/version
    Verifies keyType, purpose, state, algorithm, and allowed operations
    Provider IAM rejects out-of-scope keys
    AEAD/AAD detects invalid context afterward
~~~

**A GCM tag verifies ciphertext integrity for the key/AAD used**, not whether the user is permitted to read a record. If an app already performed an unauthorized Unwrap via an over-broad role, checking the tag afterward does not fix the prior authorization failure.

### 12.2. Cross-protocol signing oracle

Suppose a token issuer and an invoice signer share an Ed25519 private key. If an invoice-signing API accepts **arbitrary bytes** from a client instead of building a canonical invoice record from a database, an attacker can feed JWT/JWS-structured bytes into that API and obtain a valid issuer signature (subject to protocol encoding and attack conditions).

Not every protocol shares identical byte encodings; **domain separation via separate keypairs, structured message prefixes, purpose authorization, and control of signed content** mitigate the risk. Adding a purpose label in metadata while still letting a signer sign arbitrary byte arrays **is insufficient**.

### 12.3. Vulnerability from slow metadata synchronization

In multi-region setups:

~~~text
revision 20: key v7 ACTIVE / allowed ENCRYPT
revision 21: key v7 RETIRED / DECRYPT only

Region B receives revision 21.
Region A caches revision 20 and continues new Encrypts.
Revision 20 event arrives late after revision 21 at a consumer.
~~~

Require **monotonic revisions, effective times, bounded cache TTLs, notification/reconciliation**, and policies defining whether stale windows are tolerable. If risk prohibits staleness, **provider permissions** must halt the operation as well—not just a metadata flip on a dashboard.

## 13. Rotation, revocation, retention, and destruction by purpose

### 13.1. Lifecycle for content encryption DEKs

1. **Generate:** DEK from CSPRNG/KMS, record `CONTENT_ENCRYPTION` purpose, AES-GCM algorithm, and tenant/record scope.
2. **Provision:** grant Encrypt/Decrypt to exact workloads per principal, data, and time.
3. **Use:** unique nonces per DEK, AAD binding record/tenant, no raw key logging.
4. **Rotate:** switch new Encrypts to the new DEK version; for old data, **re-encrypt** if payload-protecting material must change.
5. **Retire:** keep old DEK for archive Decrypts if policy requires.
6. **Compromise:** assess affected data; merely changing KEK/rewrapping does not restore confidentiality to an exposed DEK.
7. **Destroy:** only after all dependent ciphertexts/backups/replicas are handled and retention permits.

**Never claim "data is crypto-erased" simply by deleting a row in key inventory.** Account for key material, copies, backups, wrapped DEKs, and recovery paths.

### 13.2. Lifecycle for DATA_KEY_WRAPPING KEKs

~~~text
KEK-v3 ACTIVE:
    Wrap new DEKs and Unwrap old EDKs when permitted

KEK-v4 ACTIVE, KEK-v3 RETIRED:
    Wrap new DEKs with v4
    Unwrap old EDKs under v3 per retention
    Rewrap EDK v3 -> v4 per migration if needed

KEK-v3 DESTROY:
    Only after auditing dependent EDKs/backups/archives and restore testing
~~~

**Rewrap** changes the wrapper of **the same DEK**, not **DEK rotation**. If a KEK's purpose metadata suddenly mutates (e.g., flipped to `CONTENT_ENCRYPTION`), treat it as a **governance conflict**, never running an unchecked automated migration.

### 13.3. Lifecycle for signing keys

- Upon creation, provision **SIGN** solely to approved principals; the public key may be distributed more widely through trusted sources.
- When the new-Sign cryptoperiod ends, move signing to a new version; old signatures may still require **VERIFY** per retention/trust profiles.
- If the raw private key leaked, signatures can be created offline; revoking KMS Sign alone cannot stop that copy.
- Update **JWT JWKS/kid or certificate/trust stores**, handling affected signatures/tokens by issuer and timestamp.
- **Mathematical Verify success** does not mean a signature remains trusted post-compromise/revocation.

### 13.4. Lifecycle for HMAC

- Bind HMAC keys to partner/service, protocol namespace, and key version.
- **GENERATE_MAC** and **VERIFY_MAC** can stop at different times to support version transition windows.
- Receivers need replay protection via timestamps, nonces/message IDs, or session controls per protocol.
- Upon secret exposure, every party holding the secret can generate MACs; rotate secrets and retire old versions promptly.
- Never change an HMAC key's purpose to digital signature, as HMAC does not gain non-repudiation.

### 13.5. Offboarding and responsibility transfer

If a service owner or Security administrator leaves, **the key's purpose does not change**, though owner, grants, approvers, and credentials may need updates. You must:

- Transfer ownership and HSM custodian/quorum roles per policy.
- Revoke the departing individual's IAM grants, human sessions/tokens, PATs/SSHs/certificates.
- Assess shared secrets known to that person for rotation; check raw key exposure separately.
- Preserve legitimate machine identities after transferring operational ownership rather than indiscriminately disabling production bots.
- Reconcile key purpose metadata with provider access after changes.

### 13.6. When is changing purpose dangerous?

A metadata migration might populate `businessPurpose` on a legacy key if historical documentation is trustworthy; however, if the key was already used across multiple operations, editing metadata cannot turn the past into safe key separation.

For a **legacy multi-purpose key**:

1. Inventory actual usages, algorithms, tenants, and dependent systems.
2. Create **dedicated keys** per purpose, preferring non-exportable keys in suitable providers.
3. Migrate consumers to new keys and update key ID/version metadata.
4. For historical readability, build a controlled **Decrypt/Verify migration** plan.
5. Restrict the old key to historical operations and eventually retire/destroy it properly.

**Never reuse raw bytes of a legacy key across multiple new key IDs** and claim they are separated. New IDs and labels do not create independent secret material.

## 14. Auditing, metrics, and reconciling metadata with actual key usage

### 14.1. What questions should audits answer?

For each request or policy change, the organization should be able to determine:

1. **Who** (human/workload principal and identity source) proposed and executed?
2. **Which key** (provider, key ID/version, tenant/environment, key family)?
3. **Which purpose** is declared in trusted inventory, and which business purpose did the request claim?
4. **Which operation** was requested, and did KMS/HSM actually execute or deny it?
5. **Which state/cryptoperiod** applied at that moment?
6. **Which authorization decision** came from which policy version, with what event ID/correlation ID and reason code?
7. Was there an **approval** when altering purpose, principal grants, exportability, or state?
8. Are there **key material copies or dependent data** needing rotation/re-encryption/re-verification?

### 14.2. Log sufficiently without logging key bytes

| Should log | Why needed | Never log |
|---|---|---|
| key ID/version, keyPurpose, businessPurpose | Trace exact key family and intent | Raw DEK/KEK, HMAC secret, private key PEM |
| principal, tenant, environment, operation | Detect cross-tenant/cross-purpose use | Access tokens/passwords or secrets in headers |
| PII-minimized resourceRef, request ID | Tie to business authorization | Customer plaintext, full unnecessary invoices |
| ALLOW/DENY decision, reason code | Investigate policy mismatches | Debug dumps containing key material |
| provider result, effectiveAt, policy revision | Distinguish API acceptance from effective enforcement | Full KMS Decrypt/GenerateDataKey responses |
| approval/change ticket, actor | Prove SoD and change control | PINs/HSM shares/recovery secrets |
| rotation/migration outcome, dependencies | Track key lifecycle | Copies of ciphertexts/EDKs outside audit scope |

Key IDs and purposes are generally **not raw secrets**, yet can reveal **tenant names, service topology, and sensitive applications**. Protect the log/audit store with appropriate access controls, retention, and integrity. Never let someone who can alter key policies erase audit trails invisibly.

### 14.3. Detecting purpose drift

Key metrics:

- **Keys lacking purpose or owner**, especially production keys.
- **Keys with purpose = OTHER/ANY**, or shared across distinct business domains/services.
- **Keys whose inventory allowed operations diverge from provider-enforced operations**.
- **Keys whose keyType/algorithm conflicts with purpose**, e.g., Ed25519 marked for payload ENCRYPT.
- **Sign/Decrypt/Unwrap operations on retired or expired-cryptoperiod key versions**.
- **Grants still allowing ChangePolicy/Export/Destroy outside authorized roles**.
- **HMAC secrets shared across multiple partners/tenants** and their rotation age.
- **Envelopes lacking immutable keyRef/version or AAD schema**.
- **Signing keys exportable as raw bytes against policy**.
- **Open exceptions**: owner, expiry, compensating controls, and closure evidence.

A key **unused recently** is not automatically safe to destroy, as it may serve archives or long-lived signatures. Audit coverage and retention also have limits; missing events do not prove a key was never used.

## 15. Testing purpose policies before production

### 15.1. Test table covering both ALLOW and DENY

| Test case | Expected | Verification layer |
|---|---|---|
| Billing Signs approved invoice with exact signing key | **ALLOW** | Business policy + KMS/HSM Sign |
| Billing attempts to Sign JWT with invoice signing key | **DENY** | Purpose/business domain |
| Token issuer attempts to sign invoice with JWT signing key | **DENY** | Grants + purpose separation |
| Customer writer uses DEK to Encrypt valid record | **ALLOW** | Resource auth + AES-GCM |
| Customer writer uses DEK as KEK Wrap | **DENY** | Key purpose/operation mismatch |
| Customer reader uses another tenant's KEK | **DENY** | Tenant + IAM/KMS boundary |
| Service sends `purpose=SIGN` in JSON for an AES DEK | **DENY** | Trusted registry ignores caller input |
| Ed25519 key declared with algorithm AES-GCM | **DENY** | Algorithm/type compatibility |
| RETIRED KEK used for new Wrap | **DENY** | Lifecycle/cryptoperiod |
| RETIRED KEK used to Unwrap valid archive | **ALLOW per policy** | Historical key use |
| RETIRED signing key used for new Sign | **DENY** | Lifecycle/cryptoperiod |
| Retired public key Verifies old still-trusted signature | **ALLOW per trust policy** | Signature trust/verification |
| SUSPENDED key called for any crypto operation | **DENY per provider policy** | Effective key state |
| Provider grant allows SIGN against inventory purpose | **Detect drift/violation** | Direct provider negative tests |
| JWK has conflicting `use`/`key_ops` | **DENY** | JOSE adapter/policy |
| TLS client cert has wrong service SAN | **DENY** | PKI trust/identity |
| API token has valid issuer but wrong audience | **DENY** | Workload identity validation |
| Ciphertext/AAD tampered | **AEAD failure** | Data integrity |
| Old envelope replayed to replace newer version | **Detected if anti-rollback required** | Record revision/business policy |
| KMS outage or policy engine timeout | **Fail closed** | Availability/no unsafe fallback |

**A passing positive test does not prove least privilege.** Run **negative operation tests** against both application endpoints and direct provider APIs in an authorized test environment. Never bring production key material into unit-test logs.

### 15.2. Testing JWK/X.509/PKCS#11

- **JWK/JWS:** verify rejection of unallowlisted algorithms, `kid` outside the issuer, `key_ops` contradicting `use`, or mismatched key types/curves.
- **Certificates:** verify rejection of wrong chains/SANs, mismatched KeyUsage/EKU, and expired or revoked certificates per validator policy.
- **HSM tokens:** check `CKA_SIGN`/`CKA_WRAP`/`CKA_EXTRACTABLE` and actual cryptographic execution; never rely only on `CKA_LABEL`.
- **KMS:** reconcile grants/key usage/algorithms and attempt forbidden operations per provider contract. Many providers lack a native business-purpose field; application-level authz is mandatory.

### 15.3. Testing metadata modification

An essential test is **metadata tampering**:

~~~text
Before:
  key = tenant-a-kek-v3
  trustedPurpose = DATA_KEY_WRAPPING
  allowedOps = WRAP/UNWRAP

Attempt:
  request body claims purpose = DIGITAL_SIGNATURE
  or database envelope claims purpose = DIGITAL_SIGNATURE

Expected:
  Trusted registry still yields purpose = DATA_KEY_WRAPPING.
  SIGN API is denied; no new grant is created.
  If a true purpose change is needed, perform a new-key migration.
~~~

Also test **policy revision rollback**. If a consumer receives an old update that widens allowed operations after revocation, reconciliation must detect and block it.

### 15.4. Testing during rotation and recovery

- During **KEK rotation**, old encrypted DEKs unwrap using historical key versions per policy; rewrap does not alter content purpose.
- During **DEK rotation**, records are re-encrypted if payload-protecting keys must change; version/AAD/nonce must be correct.
- During **signing key rotation**, new public keys distribute via trusted channels; historical signatures follow retention/revocation rules.
- During **HMAC rotation**, receivers accept old/new versions only within the approved grace period and reject afterward.
- During **KDF root rotation**, derived keys may be affected; assess data/consumers relying on old outputs.
- During **backup restore**, confirm exact provider key ID/version, purpose, allowed operations, and encryption context; never drop policy checks just to recover faster.

Never assume **KMS DisableKey** clears raw DEKs cached in the JVM or ends all issued JWTs. Understand provider effectiveness, session TTLs, data planes, and external material copies.

## 16. Incident response: Is a purpose mismatch a key compromise?

**Not every purpose mismatch proves key bytes leaked.** Metadata drift can come from migration bugs, alias swaps, bad IAM edits, operator errors, or deliberate exploitation. Still, never dismiss a purpose mismatch as a cosmetic bug if it **allowed out-of-policy cryptographic operations**.

### 16.1. Response runbook

1. **Log the event:** keyRef/version, trusted purpose, actual operation, caller, tenant, policy/provider revision, timestamp.
2. **Verify sources:** is the inventory accurate, how did provider attributes/grants change, are stale caches/events involved?
3. **Determine data-plane exposure:** did out-of-scope Sign/Decrypt/Unwrap/GenerateMac calls actually succeed, or were requests blocked?
4. **Contain appropriately:** revoke grants or restrict key usage based on risk, weighing availability and ciphertext/Verify dependencies.
5. **Assess material exposure:** were raw keys exported, could plaintext DEKs/HMAC secrets have reached processes, which signatures might be forged?
6. **Update policies and material proportionally:** for misconfigured grants, revoke and fix SoD; for raw key leaks, evaluate rotate/re-encrypt/trust revocation.
7. **Recover:** restore metadata/registry from trusted sources, validate provider state and exact key versions, and run positive/negative checks.
8. **Postmortem:** audit and address root causes—metadata governance, default permissions, reviews, CI/CD, identity, sessions.

### 16.2. Three cases to distinguish

| Scenario | Initial assessment | Response path |
|---|---|---|
| Inventory says KEK is Wrap-only, KMS role accidentally had Decrypt; no API calls observed | **Permission drift**, key/DEK leak not proven | Revoke grant, negative test, audit history |
| Workload called Unwrap out of tenant, receiving plaintext DEK | **Probable data-key exposure**, despite non-exportable KEK | Isolate workload, identify EDKs/records, consider DEK rotation/re-encrypt |
| Raw private signing key downloaded to an artifact and used offline | **Probable private-key compromise** | Rotate signing key, revoke trust/certs/JWKS in scope, audit signatures/tokens |

**Rewrapping a DEK with another KEK does not fix an exposed DEK.** **Editing a purpose label does not fix a copied raw private key.** Actions must match the material type and blast radius.

### 16.3. When the key stays inside the HSM yet the Sign API is abused

A non-exportable private key may **not have leaked raw bytes**, yet an attacker used an over-privileged service to issue bad signatures. The runbook goes beyond rotation:

- Revoke or constrain **Sign grants/sessions** for the affected principal.
- Scope **message hashes, request IDs, business records, and signed artifacts**.
- Evaluate whether valid and illicit signatures can be separated via audits and data provenance.
- Move signing to a new key version if risk/trust policy requires, updating verifiers.
- Place **business authorization** ahead of HSM Sign; forbid signing arbitrary client byte arrays.

Key point: **purpose metadata** must drive decisions **before operations execute**, not merely serve as a post-incident label.

## 17. Case study: Key purpose metadata for a multi-tenant payment platform

### 17.1. Context

The platform comprises:

~~~text
Billing Service            -> Signs electronic invoices
Customer Data Writer       -> AES-GCM Encrypts customer data
Customer Data Reader       -> AES-GCM Decrypts per record permissions
Envelope Key Gateway       -> Wraps/Unwraps DEKs under tenant KEKs
Webhook Gateway            -> HMACs outbound messages per partner
Token Issuer               -> Signs JWT access tokens
KMS/HSM                    -> Manages key materials and grants
Key Registry / Audit       -> Purpose, owner, lifecycle, metadata, events
~~~

A developer notices KMS APIs return **key ID, algorithm, state**, so they build a key registry with just those three fields. AES keys lack **DEK/KEK** boundaries, and one Ed25519 keypair serves both **invoices** and **JWTs**. When an alias rotates, some customers fail to decrypt archives, and the security team cannot tell which purpose a service used a key for.

### 17.2. Weak design

~~~yaml
keys:
  - name: current-aes-key
    algorithm: AES-256
    state: active
  - name: current-signing-key
    algorithm: Ed25519
    state: active
~~~

This configuration lacks:

- Immutable **material key ID/version**; alias `current` can switch targets.
- **Purpose, operation, tenant, environment, and business domain**.
- **Owner, allowed principals, provider account/partition, exportability**.
- **Content vs. wrapping AAD and envelope key dependencies**.
- **Lifecycle/cryptoperiod**: new Encrypt/Sign deadline vs. historical Decrypt/Verify.
- **Approvals, auditing, migration/backup**.

Because metadata fails to specify purpose, operators struggle to notice the same AES key both Wraps DEKs and Encrypts payloads; a service having Sign permission does not clarify whether it may sign invoices or tokens.

### 17.3. Improved design

**Step 1 — Build a controlled taxonomy.** Define CONTENT_ENCRYPTION, DATA_KEY_WRAPPING, BILLING_INVOICE_SIGNATURE, JWT_ACCESS_TOKEN_SIGNATURE, PARTNER_WEBHOOK_MAC, KDF_DERIVATION, TLS_CLIENT_AUTH. Separate cryptographic purpose from business purpose; define compatible operations and algorithms.

**Step 2 — Provision distinct key materials.** Customer DEKs, tenant KEKs, Billing Ed25519 keypairs, JWT Ed25519 keypairs, and per-partner HMAC secrets receive independent key IDs/versions. Never copy the same material and apply multiple labels.

**Step 3 — Attach owners and provider references.** Key inventory stores key ID/version scoped to exact KMS/HSM resources, not just aliases; owners manage rotation and retention.

**Step 4 — Configure enforcement.** IAM/KMS/HSM grant operations matching exact key purpose: Billing Signs on `billing-sign`, Token Issuer Signs on `jwt-sign`, Envelope Gateway Wraps/Unwraps tenant KEKs; no service receives default `ExportRawKey` or `Destroy`.

**Step 5 — Bind business authorization.** Billing signs only approved records; Customer Reader reads only tenant- and caller-authorized records; JWT issuer enforces claims/issuer/audience; Webhooks use per-partner HMAC with anti-replay.

**Step 6 — Enforce formats.** Envelopes store separate content DEK and wrapping KEK references with AAD for tenant/record/key purpose; signatures use canonical bytes and versions; verifiers select public keys from trusted sources.

**Step 7 — Complete lifecycle controls.** RETIRED keys allow historical Decrypt/Verify per policy; new Encrypt/Sign use only Active/current versions. Migrations use concurrency controls and restore tests.

**Step 8 — Run negative tests.** Attempt using a DEK to Wrap, using Billing key to sign JWT, cross-tenant Unwrap, modifying client-provided purpose, and Signing with a Retired key; all out-of-policy attempts must be denied even if targeting the provider directly.

**Step 9 — Audit and reconcile.** Compare effective grants/attributes and actual usage against inventory to spot orphan keys, purpose drift, and overly broad IAM.

### 17.4. Expected outcomes

- An exposed **DEK** impacts only its scoped record/object/batch, without forcing raw KEKs into the JVM.
- **KEK rotation** can rewrap EDKs without changing content purpose; archives retain an Unwrap path via exact key versions.
- A **Billing signing key** cannot be used by the Token Issuer merely for sharing Ed25519.
- Partner A's **HMAC key** cannot authenticate Partner B's messages.
- Audits prove **which principal performed which operation on which keyPurpose** under an approved policy.
- During incidents, security distinguishes **permission drift, API misuse, and material compromise** and responds appropriately.

These outcomes do not come from a **lone `keyPurpose` field**. They require synchronizing **metadata, trust, provider restrictions, data formats, business authorization, and lifecycle**.

## 18. Pre-deployment checklist for key purpose metadata

1. **Taxonomy:** is there a governed cryptographic purpose list forbidding arbitrary OTHER/ANY in production?
2. **Business purpose:** are invoice signing, JWT signing, webhook HMAC, customer data, and firmware signing kept distinct?
3. **Key identity:** does each material carry an immutable key ID/version, provider reference, and tenant/environment?
4. **Algorithm:** are key type/curve/size/algorithm compatible with purpose and protocol?
5. **Operations:** are allowed operations declared by purpose and mapped to exact provider APIs?
6. **No key reuse:** do you avoid sharing material between CONTENT_ENCRYPTION and DATA_KEY_WRAPPING, or JWT and invoice signing?
7. **KDF context:** when deriving keys from a root, are domain separation, info encoding, purpose/tenant scope, and root protection enforced?
8. **Owner:** are Key owner, Security owner, custodian, and on-call assigned?
9. **Provider policy:** do IAM/key grants and HSM/PKCS#11 attributes genuinely enforce usage rather than relying on tags?
10. **JWK:** are `use`, `key_ops`, `alg`, `kid`, key type, and trusted issuer consistent per JOSE profile?
11. **X.509:** are KeyUsage/EKU, SAN, chain, and revocation validated appropriately for the application?
12. **Identity:** do service tokens carry trusted issuer, audience, subject, expiry, and scope?
13. **Business authorization:** is the caller authorized for the specific data/record before Sign/Decrypt/Unwrap?
14. **Storage:** do raw DEKs/KEKs/private keys remain inside permitted boundaries, with exportability confirmed at the provider?
15. **State/cryptoperiod:** is ACTIVE required for new Sign/Encrypt, with RETIRED/COMPROMISED/DESTROYED handled per policy?
16. **AAD:** are tenant, record, and purpose/keyRef encoded canonically and authenticated where the protocol requires?
17. **Envelope:** do DEKs and KEKs keep separate metadata with immutable versions without mixing content and wrapping purposes?
18. **Rotation:** does replacing key material/cryptoperiod never get faked by editing a virtual label/version?
19. **Rewrap vs. re-encrypt:** is swapping an EDK's KEK distinguished from replacing payload-encrypting DEKs?
20. **Nonce:** do AES-GCM nonces never repeat under a DEK/KEK across multi-instance deployments and restores?
21. **Audit:** are before/after metadata, revisions, actors, approvers, and usage outcomes logged without raw keys?
22. **SoD:** are requesters of grants/purpose changes blocked from altering provider policies and erasing audits?
23. **Drift:** is inventory reconciled against provider key usage/attributes, role grants, and certificate profiles?
24. **Tampering:** is purpose from untrusted requests/JSON/JWKs checked against trusted registries and trust anchors?
25. **Negative tests:** are wrong purpose, wrong algorithm, cross-tenant, retired-key new-use, direct KMS bypass, and metadata tampering all denied?
26. **Historical use:** do previously signed records/transactions retain key versions/trust for Decrypt/Verify across retention?
27. **Backup/DR:** are archives, wrapped DEKs, KEK versions, root recovery, and restore permissions tested?
28. **Revocation:** are IAM revocation, key disabling, secret rotation, certificate revocation, and material destruction clearly distinguished?
29. **Offboarding:** are new owners, grants, HSM custodians, and shared secrets reviewed when staff/services leave?
30. **Incident response:** are separate playbooks maintained for metadata drift, KMS API misuse, and raw key compromise?
31. **Cache:** do key state/purpose/grant caches enforce TTLs, revisions, and effective-time semantics against stale re-grants?
32. **Public metadata:** do key IDs/JWKS/certs maintain integrity and trust rather than merely being fetchable or hard to guess?

## 19. Self-check questions

**Question 1.** How does key purpose metadata differ from algorithm?

**Answer:** Algorithm specifies the mechanism, e.g., AES-256-GCM or Ed25519; purpose specifies **which function the key is authorized to serve**, such as CONTENT_ENCRYPTION, DATA_KEY_WRAPPING, or BILLING_INVOICE_SIGNATURE. Two keys using the same algorithm may require isolated material and permissions.

**Question 2.** Does putting `keyPurpose = DATA_KEY_WRAPPING` in YAML automatically prevent services from calling Decrypt or Sign?

**Answer:** **No.** That may be descriptive metadata only. Configure IAM/KMS/HSM operations properly and verify identity and policy at the enforcement boundary.

**Question 3.** Should an Ed25519 private key that signs invoices also sign JWT access tokens?

**Answer:** **Not by default.** Use separate keypairs per business purpose and protocol to prevent cross-protocol signing oracles and reduce blast radius.

**Question 4.** Does JWK `use = sig` prove a public key was issued by a trusted issuer?

**Answer:** **No.** `use` only describes intended usage. Verifiers must validate public key/JWKS origin, issuer, audience, algorithm, and token claims per policy.

**Question 5.** Does X.509 KeyUsage `digitalSignature` mean an mTLS client certificate is authorized to sign invoices?

**Answer:** **No.** KeyUsage/EKU describes the certificate's profile; invoice signing is a separate business authorization requiring dedicated keys where appropriate.

**Question 6.** What do PKCS#11 `CKA_WRAP` and `CKA_UNWRAP` control?

**Answer:** They describe/constrain a key object's ability to perform Wrap/Unwrap per token/provider. A `CKA_LABEL` alone does not enforce a business purpose.

**Question 7.** If tenant B learns tenant A's `keyId`, can tenant B Unwrap because metadata isn't secret?

**Answer:** **No.** A `keyId` is not a bearer credential. Business authorization and provider IAM/key policies must deny cross-tenant use.

**Question 8.** Why is repurposing a DEK into a KEK via metadata edits dangerous?

**Answer:** Because the original raw material may already have encrypted content under different copies, nonces, and security assumptions. Editing a label neither creates independent material nor migrates data; provision a new purpose-built KEK.

**Question 9.** Can a RETIRED key still perform historical VERIFY or DECRYPT?

**Answer:** **Possibly**, per trust/retention and provider policy. It must not Sign/Encrypt new data once its cryptoperiod ends; compromised/suspended keys follow stricter rules.

**Question 10.** If a configuration switches the `current` alias from KEK-v3 to v4, are all old EDKs automatically rewrapped?

**Answer:** **No.** Track EDKs still depending on v3 and migrate them explicitly. Alias changes never alter existing EDK bytes.

**Question 11.** When a DEK leaks, does rewrapping that same DEK with a new KEK restore confidentiality?

**Answer:** **No.** Anyone holding the raw DEK can still decrypt ciphertexts created under it. Evaluate DEK rotation and re-encryption.

**Question 12.** Does AAD prove a caller is authorized to use a key simply because `tenantId` matches?

**Answer:** **No.** AAD protects byte integrity of context under AEAD; it does not replace permission checks via trusted identities and resource ownership.

**Question 13.** If an HSM key has `CKA_SIGN = true`, does that mean every signed message is business-approved?

**Answer:** **No.** The HSM authorizes the cryptographic operation, while invoice/firmware/token approval logic must live in the policy/gateway and be audited.

**Question 14.** What is the difference between `keyPurpose` and key state?

**Answer:** Purpose describes **intended function**; state describes **lifecycle availability**. A billing signing key transitions from ACTIVE to RETIRED while remaining a billing signing key.

**Question 15.** Why shouldn't a system immediately honor a JSON purpose self-declared by a client?

**Answer:** Client JSON can be forged or modified. Resolve purpose/keyRef from a trusted registry and provider attributes, verifying algorithm, state, identity, and authorization before running crypto.

**Question 16.** Does a purpose mismatch prove raw key material leaked?

**Answer:** **No.** It may indicate drift or misconfiguration; investigate actual operations, grants, exports, and exposure. If raw keys leaked, run rotation/trust/data remediation.

**Question 17.** If provider IAM allows Sign on a key while app policy DENYs it, can an RCE-compromised workload bypass it?

**Answer:** **Potentially**, if the principal can call KMS/HSM directly. Enforce at the provider, tighten grants, or isolate via a crypto gateway/identity per threat model.

**Question 18.** When a signing key's cryptoperiod expires, should its public key immediately be deleted from JWKS/trust stores?

**Answer:** **Not by default.** Verifiers may still need the public key to Verify historical tokens/signatures. Trust duration depends on expiry, revocation, and protocol.

**Question 19.** If a KDF root leaks, is changing `info` labels enough to protect derived keys?

**Answer:** **No.** An adversary holding the root can re-derive branches once contexts are known. Evaluate replacing the root and affected derived material.

**Question 20.** Once metadata is complete and every API returns HTTP 200, can you assume key policies are enforced accurately?

**Answer:** **Not yet.** Verify provider attributes/grants, effective data-plane states, direct API negative tests, audits, and rotation/revocation behavior.

## 20. Summary

**Key purpose metadata** is a vital governance contract specifying **which cryptographic and business purpose a key serves**. It is neither an algorithm, nor an IAM grant, nor merely a display label. Combined with **key type, algorithm, allowed operations, tenant/owner, key ID/version, state, cryptoperiod, and provider policies**, metadata prevents key misuse, guides rotation planning, and scopes incidents.

Core principles to maintain:

- **Separate key material by purpose:** DEKs differ from KEKs, JWT signing differs from invoice signing, HMAC secrets follow protocol/partner scope, and KDF roots are protected independently.
- **Never trust untrusted metadata:** resolve key references/purposes from authoritative sources; enforce JWK/X.509/PKCS#11/KMS semantics properly.
- **Enforce across layers:** service identity, business authorization, trusted registries, provider usage attributes/IAM, and auditing must align on one policy.
- **Never confuse purpose with lifecycle:** RETIRED keys may permit historical use per policy, while compromised material cannot be "cured" by relabeling.
- **Test both ALLOW and DENY:** verify wrong purpose, wrong principal, wrong tenant, wrong algorithm, expired cryptoperiod, direct KMS bypass, and metadata tampering.

**Bottom line:** A strong key is only used safely when **the right actor, right data, right operation, right purpose, and right lifecycle moment** align. Key purpose metadata establishes a shared language for those constraints; **KMS/HSM, IAM, applications, and auditing** must enforce them together rather than leaving a pretty field sitting in a key inventory.
