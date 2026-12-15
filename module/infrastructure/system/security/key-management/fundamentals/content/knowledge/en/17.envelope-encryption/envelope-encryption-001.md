# What Is Envelope Encryption? — Envelope Encryption in Cryptographic Key Management

In the **Envelope encryption** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, *envelope encryption* is a **key management architectural pattern**: data is encrypted using a **Data Encryption Key (DEK)**, and the DEK is then **protected by a Key Encryption Key (KEK)** or an equivalent key-wrapping mechanism. The system stores the **data ciphertext** together with the **wrapped/encrypted DEK**, rather than storing the plaintext DEK in the data store.

This idea appears in object storage, application-level data encryption, backups, databases, multi-tenant systems, and services using **KMS/HSM**. It solves the problem: *how do you encrypt large volumes of data with short-lived or narrow-scoped data keys while still managing root keys, access control, rotation, auditing, and recovery at scale?*

**Key point to remember immediately:** envelope encryption **is not a new cryptographic algorithm**. It is a way of **combining a data encryption algorithm** (typically an AEAD such as AES-GCM), a **DEK protection mechanism** (key wrapping, AEAD, or the corresponding KMS service), **authenticated metadata**, **access control**, and **key lifecycle**. The design can be very secure, but it can also fail if nonces are misused, the KEK is exposed, business authorization is bypassed, or a key is destroyed while backups still depend on it.

This lesson connects envelope encryption with the rest of the module: the **key lifecycle from generation, provisioning, storage, usage, rotation, and revocation to destruction**, symmetric/asymmetric cryptography, digital signatures, KMS/HSM, IAM, and auditing.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain envelope encryption using the **DEK — KEK — ciphertext** model and distinguish data keys from management keys.
- Describe each step of **encrypt**, **decrypt**, **wrap/unwrap**, AEAD tag verification, and key ID/version traceability.
- Understand why **DEK and KEK have different lifecycles, usage permissions, and blast radii**.
- Design an **envelope record** containing algorithm, nonce/IV, tag, wrapped DEK, key reference, AAD, and trusted metadata.
- Distinguish **encryption-at-rest**, **envelope encryption**, **key wrapping**, **public-key hybrid encryption**, **TLS**, and **digital signature**.
- Identify the roles of **KMS/HSM**, key policy, IAM, encryption context, per-tenant isolation, auditing, and backups.
- Distinguish **rewrap/re-encrypt DEK** from **re-encrypt payload**, as well as handle KEK/DEK compromise properly.
- Read a self-contained **Java 17 AES-GCM** example to understand the principles, along with critical constraints when moving to production.
- Build a checklist for testing, rotation, incident response, and secure key destruction.

## 2. Quick Mental Model: Why Is It Called an "Envelope"?

Imagine a sensitive file locked with **a key dedicated to that file**. That key is placed inside a **sealed envelope** that only the key management department is authorized to open. When the file needs to be read, an authorized system opens the envelope, retrieves the key, and decrypts the file.

In cryptography:

- **Plaintext:** the original data, such as an invoice or customer information.
- **DEK — Data Encryption Key:** the key used to encrypt the actual data.
- **KEK — Key Encryption Key:** the key used to wrap/encrypt the **DEK**; typically managed centrally by a KMS/HSM.
- **Wrapped DEK / encrypted DEK:** the DEK protected under the KEK.
- **Ciphertext + authentication tag:** the encrypted data along with authentication proof according to the AEAD mechanism.
- **Envelope metadata:** information that helps select the right algorithm, DEK/KEK, nonce, tenant, and policy during recovery.

```mermaid
flowchart TD
    P["Plaintext data"] --> E["AEAD Encrypt with DEK"]
    D["Random DEK"] --> E
    D --> W["Wrap/Encrypt DEK under KEK"]
    K["KEK in KMS/HSM"] --> W
    E --> C["Data ciphertext + tag + nonce"]
    W --> X["Wrapped DEK + wrap metadata"]
    C --> S["Envelope in object store / database"]
    X --> S
    S --> R["Authorized reader"]
    R --> U["KMS unwrap DEK + policy check"]
    U --> V["AEAD Decrypt data + verify tag"]
```

A simplified representation:

\[
C_{\mathrm{data}} = \operatorname{AEAD.Enc}(DEK, N_{\mathrm{data}}, P, A_{\mathrm{data}})
\]

\[
W_{\mathrm{DEK}} = \operatorname{Wrap}(KEK, DEK, A_{\mathrm{wrap}})
\]

Where:

- \(P\): plaintext; \(C_{\mathrm{data}}\): ciphertext including the tag if the format combines the tag.
- \(N_{\mathrm{data}}\): nonce/IV for the data encryption operation.
- \(A_{\mathrm{data}}\): Additional Authenticated Data (AAD), such as tenant and object ID.
- \(W_{\mathrm{DEK}}\): the DEK after being wrapped/encrypted.
- \(A_{\mathrm{wrap}}\): the protection context for the DEK, if supported by the algorithm/API.

**Notation note:** `Wrap` can be a dedicated key-wrapping algorithm or a properly used AEAD mechanism to encrypt key material. Not every service names the API `WrapKey`; some KMSs support `Encrypt/Decrypt` or `GenerateDataKey` to achieve the same governance goal.

### 2.1. Why Not Encrypt All Data Directly with the KEK?

If a single KMS key had to directly encrypt every piece of data, the system could encounter:

- **API/length limits:** many KMSs only handle small plaintexts or have quotas, unsuitable for encrypting multi-gigabyte files.
- **Cost and latency:** calling a remote KMS for every block or every message can be expensive and increase latency.
- **Blast radius:** all data depends directly on one key, making rotation and per-object/per-tenant access control harder.
- **Difficulty isolating workloads:** it is not easy to create short-lived, per-object, or per-batch data keys while keeping the KEK within a strong boundary.

Envelope encryption allows **bulk data encryption with a DEK close to the application**, while the **KEK is protected and managed centrally**. However, the **DEK may appear in application memory** depending on the API; the architectural pattern does not automatically eliminate runtime compromise risks.

### 2.2. Distinguishing the Roles of DEK and KEK

| Criterion | DEK | KEK |
| --- | --- | --- |
| **Purpose** | Encrypts/decrypts the **payload**. | Protects/recovers the **DEK**. |
| **Scope** | Can be dedicated per object, file, tenant, batch, or session. | Typically protects many DEKs, but should be scoped by tenant/service. |
| **Algorithm example** | AES-256-GCM for data. | AES key-wrap, AES-GCM, or an approved KMS/HSM wrapping scheme. |
| **Where it exists** | May reside in application memory during encrypt/decrypt; wrapped form is stored with payload. | Typically inside a KMS/HSM/secret boundary; not necessarily exportable. |
| **Critical permissions** | `Encrypt`, `Decrypt` data within scope. | `Wrap`/`Unwrap` or `GenerateDataKey`/`Decrypt` depending on provider. |
| **Rotation** | May require re-encrypting old data. | May only require **rewrapping** the DEK without changing the payload. |
| **When compromised** | Ciphertexts using that DEK may be directly affected. | All wrapped DEKs that an attacker can unwrap under that KEK are at risk. |
| **Key destruction** | Must consider dependent data ciphertexts. | Must consider all dependent wrapped DEKs and backups. |

**A DEK may be wrapped under multiple KEKs** for multi-region, migration, or authorized sharing requirements. This increases flexibility but also creates **additional wrapped DEK copies, unwrap permissions, and dependencies** that must be inventoried. Do not add multiple KEKs just because you can.

## 3. How Keys Are Organized in Practice

### 3.1. One DEK per Object

For example, each invoice or each file has its own DEK:

```text
invoice-101 -> DEK-101 -> wrapped under KEK-billing
invoice-102 -> DEK-102 -> wrapped under KEK-billing
invoice-103 -> DEK-103 -> wrapped under KEK-billing
```

The advantage is **blast-radius isolation**: if DEK-101 is compromised, objects using other DEKs are not automatically exposed. An individual DEK can be destroyed when the object expires, provided no other copies/recovery paths remain.

In return, the system must manage many DEKs, metadata, and wrap/unwrap operations. You must account for **KMS quotas, caching, batch processing, and concurrency**.

### 3.2. One DEK per Tenant, Batch, or Phase

A DEK can be reused with limits per tenant or batch to reduce the number of administrative operations. In return, the **blast radius is larger** and requires strict management of **nonce uniqueness, usage budgets, and cryptoperiods**.

Do not choose a per-tenant DEK and reuse it indefinitely without limits simply because each tenant already has a different KEK.

### 3.3. One KEK per Tenant or Security Domain

```text
Tenant A:
  KEK-A  -> DEK-A1, DEK-A2, ...

Tenant B:
  KEK-B  -> DEK-B1, DEK-B2, ...

Do not allow:
  Tenant A's Writer/Reader to unwrap Tenant B's DEK.
```

Separating KEKs per tenant makes it easier to restrict permissions and isolate blast radius. However, if multiple tenants still share one KMS admin account or one service role with `Decrypt` across all KEKs, merely separating key names **does not create complete isolation**.

## 4. End-to-End Encryption Flow for an Object

Suppose a Java service needs to store an invoice. The system uses AES-256-GCM for the payload; the KEK is managed by KMS/HSM.

### 4.1. Step 1 — Select Policy and Check Permissions

The service verifies:

- The sender is authorized to create an invoice for the right **tenant** and **object**.
- Data classification permits storing the object in this system.
- Policy specifies the allowed algorithm/mode and key scope.
- The actual KMS key reference (not just a dynamic alias) and workload identity are correct.
- Object ID/version have a stable interpretation and integrity protection.

**Do not let the client pass another tenant's key ID** and accept it merely because the key ID exists.

### 4.2. Step 2 — Generate the DEK

The application generates a DEK using an approved CSPRNG or calls a KMS API to generate a data key. For AES-256, the DEK has **256 random bits** via the appropriate mechanism.

Two common approaches:

- **Client-side DEK generation:** the application generates the DEK, then calls KMS `Wrap/Encrypt` to protect it. The plaintext DEK exists in the application.
- **KMS-generated data key:** an API such as `GenerateDataKey` from some providers can return a **plaintext DEK** for the encryption session and an **encrypted DEK** for storage. Exact APIs and protection levels depend on the provider.

**Do not infer that KMS-generated DEK means the application never sees the plaintext DEK.** You must read the exact API contract and limit how long the DEK is retained in memory.

### 4.3. Step 3 — Encrypt the Payload with AEAD

The application:

1. Selects an approved AEAD, such as **AES-256-GCM**.
2. Generates/allocates a nonce under rules that guarantee **nonces do not repeat with the same DEK**.
3. Builds a **stable AAD** containing tenant ID, object ID, content version, and schema-defined domain separation information.
4. Encrypts the plaintext, obtaining **ciphertext and authentication tag**.
5. Does not output the plaintext DEK to logs, URLs, exceptions, telemetry, or config files.

**Nonces do not need to be secret**; they must satisfy the mode's uniqueness requirement. GCM with a 96-bit nonce is a common choice, but **random nonce generation does not guarantee zero collision probability**. You must consider encryption count, throughput, and key scope; when needed, use a unique nonce allocation mechanism.

### 4.4. Step 4 — Protect the DEK with the KEK

If the DEK was not already returned by the KMS in encrypted form, the service sends the DEK to an approved wrap/encrypt mechanism to obtain the **wrapped DEK**. The KMS checks permission to use the KEK; if supported, require binding **encryption context/AAD** for the right tenant, object, and purpose.

For the KMS-generated data key model, the **encrypted DEK** may already have been returned in step 2; there is no need to re-wrap it manually if the API and policy do not require it.

### 4.5. Step 5 — Store the Envelope

Store an object containing **data ciphertext, data nonce/tag, wrapped DEK, and metadata for recovery**. Even if the object store/database is not fully trusted, there must be a way to **authenticate both data and metadata**.

### 4.6. Step 6 — Clear Unnecessary Plaintext References

After encryption:

- Do not store the plaintext DEK in the database, logs, or long-lived caches or return it in responses.
- Minimize the lifetime of buffers holding plaintext/DEK.
- In Java/JVM, `Arrays.fill` can clear an array controlled by the application, but it **does not guarantee that all copies in the provider/heap have been erased**.
- If the system needs to cache DEKs, there must be a policy on TTL, scope, memory limits, auditing, and invalidation upon compromise.

```mermaid
sequenceDiagram
    participant Client as Caller
    participant App as Authorized writer
    participant KMS as KMS/HSM
    participant Store as Object store
    Client->>App: Write invoice(tenant, objectId, plaintext)
    App->>App: Authenticate + authorize request
    App->>KMS: GenerateDataKey / Wrap per KEK policy
    KMS-->>App: Plain DEK + encrypted DEK (API-dependent)
    App->>App: AEAD Encrypt(payload, DEK, nonce, AAD)
    App->>Store: Ciphertext/tag + nonce + wrapped DEK + metadata
    App->>App: Clear plaintext buffers/DEK when no longer needed
    App-->>Client: Object reference, do not return key
```

## 5. Decryption Flow: From Envelope Back to Plaintext

Decryption is the reverse process, but **you must never skip permission checks just because the DEK can be retrieved**.

1. **Authenticate caller:** identify workload, user, tenant, and read purpose.
2. **Authorize data access:** verify the caller has permission to read the exact object/version, not just permission to call the KMS.
3. **Read metadata:** check schema version, sizes, algorithm allowlist, actual KEK key reference, object ID, and nonce.
4. **Select the right KEK:** KMS/HSM identifies the key that actually protects the DEK; do not trust a key reference from the file if it points to an unauthorized domain.
5. **Unwrap/decrypt DEK:** call the KMS with an authorized principal and the corresponding encryption context if applicable.
6. **Recover DEK within needed scope:** minimize plaintext lifetime; do not cache indefinitely.
7. **AEAD Decrypt payload:** use the exact data nonce and AAD, verifying the authentication tag. **If the tag is invalid, reject the entire result.**
8. **Return plaintext over an authorized channel:** do not log data, keys, or exceptions containing secrets.
9. **Audit:** record actor, key ID/version, tenant, object scope, operation, and outcome according to policy.

```mermaid
sequenceDiagram
    participant Caller as Authorized caller
    participant App as Reader service
    participant Store as Object store
    participant KMS as KMS/HSM
    Caller->>App: Read(tenant, objectId)
    App->>App: Authn + object-level authz
    App->>Store: Fetch envelope
    Store-->>App: Ciphertext, tag, nonce, wrapped DEK, refs
    App->>App: Validate schema + trusted object metadata
    App->>KMS: Unwrap wrappedDEK with context / IAM
    KMS-->>App: DEK per API if permitted
    App->>App: AEAD Decrypt + verify tag/AAD
    App-->>Caller: Plaintext only when all checks PASS
```

**Common pitfall:** a successful `Decrypt` does not prove the caller is allowed to view the data. The KMS typically knows **keys and principals**, but does not necessarily know full business permissions on invoices, medical records, employees, or tenants. Application-layer authorization decisions remain mandatory.

## 6. Envelope Format: What Exactly Should Be Stored?

An envelope must contain enough information to **recover the right key and content** after rotation, restore, or provider migration.

**Illustrative** JSON structure, not a standard format or specific KMS request:

```json
{
  "schemaVersion": 1,
  "recordId": "invoice-2026-000147",
  "tenantId": "tenant-a",
  "contentVersion": 7,
  "dataAlgorithm": "AES-256-GCM",
  "dataKeyId": "dek/invoice-2026-000147/v1",
  "dataNonce": "<base64url-data-nonce>",
  "dataCiphertextAndTag": "<base64url-payload>",
  "keyWrapAlgorithm": "provider-managed",
  "wrappingKekRef": "kms/region-a/billing-kek-v3",
  "wrapVersion": 2,
  "wrappedDek": "<base64url-encrypted-DEK>",
  "policyVersion": 12
}
```

### 6.1. Which Fields Are Minimal?

| Field | Purpose | Risk When Missing/Wrong |
| --- | --- | --- |
| **schemaVersion** | Know how to parse and validate the record. | Version confusion, downgrade, or incorrect encoding handling. |
| **dataAlgorithm** | Select the right AEAD from an allowlist. | Wrong mode used or attacker forces weak algorithm. |
| **dataNonce/IV** | Decrypt the payload using the same nonce used for encryption. | Decryption failure or cryptographic risk if encryption reuses nonces. |
| **ciphertextAndTag** | Encrypted data and authentication tag. | Modifications go undetected if the tag is ignored. |
| **wrappedDek** | Protected form of the DEK. | Unable to recover the DEK for decryption. |
| **actual KEK key ref/version** | Points to the exact historical KEK rather than relying on a current alias. | After rotation, unwrap may fail or fail to find the key. |
| **tenantId/objectId** | Context binding and authorization. | Cross-tenant/key substitution if unauthenticated. |
| **dataKeyId/contentVersion** | Traceability for DEK and content version. | Difficult rotation, replay/rollback protection, and investigation. |
| **wrap algorithm/version** | Know how to handle the wrapped DEK and migration. | Wrong mechanism used or incompatible decryption. |
| **policyVersion** | Links to security/audit decisions. | Unable to explain why an operation was permitted. |

**Do not store plaintext DEK, raw KEK, or KMS authentication credentials in the envelope.** Metadata stored alongside ciphertext must be treated as **untrusted input until verified**.

### 6.2. Base64 Is Encoding, Not Encryption

A `wrappedDek` field is often Base64/Base64URL-encoded for JSON storage. Base64 **provides no security**; confidentiality must come from wrapping/encrypting the DEK. If the field actually contains a **Base64-encoded plaintext DEK**, the entire envelope design pattern is broken.

### 6.3. Independent Data Nonce and Wrapping Nonce

If AES-GCM is used to encrypt both the payload and the DEK, there will be **two separate encryption operations**:

```text
Data encryption:
  key     = DEK
  nonce   = dataNonce
  AAD     = dataAAD
  output  = dataCiphertext + dataTag

DEK protection (when using AEAD wrap):
  key     = KEK
  nonce   = wrapNonce
  AAD     = wrapAAD
  output  = wrappedDEK + wrapTag
```

The two nonces do not strictly have to differ byte-for-byte if **two completely independent keys** are used, but **each encryption must obey uniqueness for its own key**. To reduce confusion, generate and store separate nonces for the two layers. Some algorithms like **AES Key Wrap (RFC 3394)/KWP (RFC 5649)** do not use GCM-style nonces; follow the specific scheme.

## 7. AAD, Authenticated Metadata, and Preventing Key Substitution

One of the hardest bugs to detect is **key substitution**: an attacker does not need to know the plaintext DEK, only swap the encrypted DEK or metadata so the service uses the wrong context/tenant.

With AEAD, **Additional Authenticated Data (AAD)** is bound to the authentication tag without being encrypted. It can be used to bind the ciphertext to:

- `tenantId` and `objectId`;
- data type or domain separation (`invoice:v1`, `customer-note:v2`);
- `contentVersion` and schema version;
- DEK purpose, immutable key ID, and approved policy.

For example:

```text
dataAAD = canonicalEncode(
  "invoice-data:v1",
  tenantId,
  objectId,
  contentVersion,
  dataKeyId
)

wrapAAD = canonicalEncode(
  "invoice-dek-wrap:v1",
  tenantId,
  objectId,
  dataKeyId,
  wrappingKekRef,
  wrapVersion
)
```

**Distinguishing payload AAD from wrapped-DEK AAD is crucial.** If data AAD binds `wrappingKekRef`, a **DEK rewrap under a new KEK** could invalidate the payload tag, forcing payload re-encryption even though the DEK did not change. Place **fields immutable across the content's lifecycle into data AAD**, while metadata that changes during rewrap belongs in **wrap AAD** or an appropriate separate authentication layer.

### 7.1. Canonicalization: Both Sides Must Produce Identical AAD Bytes

AAD is not "a JSON object with equivalent meaning." AEAD authenticates an **exact byte sequence**. For instance, the following two strings may mean the same thing to a human but have **different bytes**:

```text
tenant-a | invoice-17
tenant-a|invoice-17
```

Concatenating strings without clear boundaries can introduce ambiguity between fields. Use an encoding with **explicit length, type, and deterministic ordering**, or an evaluated canonical serialization standard. Key IDs, tenant IDs, and versions should be validated from a trusted source rather than taking attacker input verbatim and treating the tag as authorization.

### 7.2. AEAD Does Not Automatically Prevent Rollback

If an attacker replaces the current envelope with **an older envelope that still has a valid authentication tag**, AEAD may decrypt it successfully. Therefore:

- Store a **monotonic version/counter** or current state in a trusted database/registry.
- Check object version, revocation state, legal hold, and current policy.
- On read, compare the envelope against the **source of truth**, not just "tag matches."
- Manifests/records can be signed if long-term proof is required, but trust/signing keys must be managed separately.

**Encryption, integrity, and freshness are three related but distinct properties.**

## 8. Choosing Data Encryption and Key-Wrapping Algorithms

### 8.1. Payload: Prefer an Approved AEAD

**AES-GCM** is a common choice for data. Operational requirements include:

- DEK with strong entropy and valid length.
- Nonce uniqueness per key/nonce pair.
- Authentication tag generated and **verified before trusting plaintext**.
- Consistent AAD between writer and reader.
- Limits on data volume, key invocation counts, and rotation policies.
- For large files, design **authenticated chunking/streaming** rather than arbitrarily splitting blocks and reusing the same nonce.

**ChaCha20-Poly1305** is also an AEAD option in supported environments/protocols, though you should not arbitrarily swap out a policy-approved algorithm. Nonce and key schedule details must strictly follow the specific mode.

### 8.2. Protecting the DEK: Multiple Mechanisms Available

| Mechanism | Idea | What Must Be Checked |
| --- | --- | --- |
| **AES Key Wrap** | Algorithm dedicated to wrapping key material. | Provider, format, input size, integrity/unwrap failure. |
| **AES Key Wrap with Padding** | Variant supporting other input lengths. | Compatibility with standard and provider. |
| **AES-GCM wrapping** | Encrypts the DEK with AEAD under the KEK. | Nonce uniqueness, tag, AAD, and metadata. |
| **KMS encrypt/decrypt** | Provider handles DEK protection via API. | Payload size, encryption context, IAM, key usage, and audit. |
| **KMS GenerateDataKey** | Provider generates DEK and encrypted version. | Which plaintext/ciphertext forms the API returns, and who is authorized. |
| **Public-key recipient wrapping / KEM** | Protects secret for recipient public key, then derives wrapping key. | Public key authentication, protocol-compliant OAEP/KEM/KDF/AEAD. |

**Do not use AES-ECB to wrap a DEK** merely because the input matches the block size; use an established key-wrap or AEAD mechanism. Do not "encrypt" a DEK with simple XOR or a one-way hash with no valid recovery path.

### 8.3. Can Envelope Encryption Use Asymmetric Cryptography?

**Yes.** In a **hybrid encryption** model:

1. The sender generates a random DEK to encrypt the payload with AEAD.
2. The DEK is protected for the recipient using **RSA-OAEP** or **KEM + KDF + AEAD** per the protocol.
3. The recipient uses the corresponding private key to recover the key and decrypt the payload.

This still follows the idea of **"encrypting data with a random key and protecting that key with another mechanism."** However, distinguish:

- **RSA-OAEP** is a key transport/encryption scheme, not an RSA-PSS signature.
- **X25519/ECDH** produces a shared secret; requires a KDF/key schedule and peer authentication.
- **ML-KEM** is a post-quantum KEM; not a signature algorithm and requires standardized parameter sets/combiners when used in hybrid schemes.
- The recipient's public key must be **authenticated**; if an attacker substitutes the public key, the DEK could be wrapped for the attacker.
- A cloud KMS may use an internal symmetric KEK without needing public-key crypto for each object.

## 9. KMS/HSM in Envelope Encryption Architecture

A **KMS (Key Management Service)** provides key management APIs, IAM, and auditing; an **HSM (Hardware Security Module)** is a dedicated hardware device/cryptographic protection boundary. They can work together, though **not every KMS is exclusively an HSM** nor does every HSM expose the exact same APIs as a cloud KMS.

### 9.1. What Does a KMS Do?

Depending on the provider:

- Generates and protects the **KEK/master key**.
- Permits `GenerateDataKey`, `Encrypt`, `Decrypt`, `ReEncrypt`, or equivalent wrapping APIs.
- Enforces authorization by principal, key ID, algorithm, key policy, and encryption context.
- Tracks key versions, states, grants, scheduled deletion, and rotation.
- Logs administrative operations and data-plane calls per service capabilities.

**Do not assume** every KMS supports a toggle that "blocks only new wraps while allowing historical unwraps." Some `DisableKey` operations block both directions; verify specific API/permission contracts.

### 9.2. Should Data Key Caching Be Used?

Caching plaintext DEKs can reduce latency and KMS costs, but simultaneously **extends secret lifetime in RAM** and increases the number of objects exposed if the process is compromised.

A sound caching policy must consider:

- Short TTL and limits on encryption count/bytes under a DEK.
- Cache scoping by tenant/purpose/key version to prevent cross-tenant reuse.
- Never caching raw KEKs in the app if the architecture aims to keep them inside KMS/HSM.
- Invalidation upon policy change, rotation, incident, or revocation.
- Enforcing usage budgets and nonce generation for **all writers**, including cache hits.
- Preventing the cache from becoming an IAM bypass when a principal loses access.

If caching is unnecessary, **do not add caching just because it is envelope encryption**.

### 9.3. KMS Grants Differ from Business Permissions

For example:

```text
KMS:
  principal billing-reader is permitted to Decrypt with billing/KEK-v4

Business service:
  that principal may only read invoices of tenant-a
  and only invoices with appropriate status/authorization

Cannot infer:
  "Decrypt grant exists" -> "all invoices may be read".
```

The KMS does not replace business authorization. If KMS permissions are overly broad, an attacker can unwrap many DEKs even when **unable to export the KEK**.

## 10. Java 17: Two-Layer Envelope Encryption Example with AES-GCM

The following example illustrates the entire workflow:

1. Generate a random **AES-256 DEK** and **AES-256 KEK**.
2. Use the DEK to encrypt the payload with **AES-GCM** and `dataAAD`.
3. Use the KEK to encrypt the **raw DEK** with another AES-GCM using `wrapAAD`.
4. Store an envelope model containing two `nonce + ciphertext/tag` pairs, key ID, and metadata.
5. Recover the DEK using the KEK, then decrypt the payload.
6. Test the case where an attacker alters `tenantId`: verification fails.

**Important limitation:** the demo generates the **KEK inside the JVM** solely to run standalone. **Production should keep the KEK in a KMS/HSM** and replace `wrapDek`/`unwrapDek` with authorized APIs—never store/export raw KEKs just to fit this example. The code also omits file/DB persistence, atomic writes, cross-tenant IAM, and clearing all plaintext copies from the heap.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class EnvelopeEncryptionDemo {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    // Illustrative record only; byte[] is copied to prevent external mutation.
    record Blob(byte[] nonce, byte[] ciphertextAndTag) {
        Blob {
            nonce = nonce.clone();
            ciphertextAndTag = ciphertextAndTag.clone();
        }
        @Override public byte[] nonce() { return nonce.clone(); }
        @Override public byte[] ciphertextAndTag() {
            return ciphertextAndTag.clone();
        }
    }

    record Envelope(
            String tenantId,
            String objectId,
            String dataKeyId,
            String wrappingKekRef,
            Blob payload,
            Blob wrappedDek) {}

    static SecretKey newAes256() throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RANDOM);
        return generator.generateKey();
    }

    static byte[] aad(String domain, String... fields) throws Exception {
        // Length-prefixed encoding prevents ambiguity at field boundaries.
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            putField(out, domain);
            for (String field : fields) {
                putField(out, field);
            }
        }
        return bytes.toByteArray();
    }

    static void putField(DataOutputStream out, String field) throws Exception {
        byte[] encoded = field.getBytes(StandardCharsets.UTF_8);
        if (encoded.length == 0 || encoded.length > 1024) {
            throw new IllegalArgumentException("Invalid metadata");
        }
        out.writeInt(encoded.length);
        out.write(encoded);
    }

    static Blob seal(SecretKey key, byte[] plaintext, byte[] context)
            throws GeneralSecurityException {
        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(context);

        return new Blob(nonce, cipher.doFinal(plaintext));
    }

    static byte[] open(SecretKey key, Blob blob, byte[] context)
            throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, blob.nonce()));
        cipher.updateAAD(context);
        // If AAD/tag/ciphertext is wrong, doFinal must fail.
        return cipher.doFinal(blob.ciphertextAndTag());
    }

    static byte[] dataAad(Envelope e) throws Exception {
        // Omit KEK ref from data AAD because rewrap can change the KEK.
        return aad("data:v1",
                e.tenantId(), e.objectId(), e.dataKeyId());
    }

    static byte[] wrapAad(Envelope e) throws Exception {
        return aad("dek-wrap:v1",
                e.tenantId(), e.objectId(),
                e.dataKeyId(), e.wrappingKekRef());
    }

    static Envelope encrypt(String tenantId, String objectId,
            String dataKeyId, String kekRef,
            byte[] plaintext, SecretKey kek) throws Exception {
        SecretKey dek = newAes256();

        Envelope metadata = new Envelope(
                tenantId, objectId, dataKeyId, kekRef, null, null);
        Blob encryptedData = seal(dek, plaintext, dataAad(metadata));

        // Raw DEK export is needed in the demo to encrypt under KEK.
        // Production: use KMS wrapping / GenerateDataKey API.
        byte[] rawDek = dek.getEncoded();
        if (rawDek == null || rawDek.length != 32) {
            throw new SecurityException("Expected AES-256 DEK");
        }
        try {
            Blob wrapped = seal(kek, rawDek, wrapAad(metadata));
            return new Envelope(tenantId, objectId, dataKeyId,
                    kekRef, encryptedData, wrapped);
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    static byte[] decrypt(Envelope e, SecretKey kek) throws Exception {
        // Caller must verify tenant/object and key ID against registry.
        byte[] rawDek = open(kek, e.wrappedDek(), wrapAad(e));
        try {
            if (rawDek.length != 32) {
                throw new SecurityException("Invalid AES DEK size");
            }
            SecretKey dek = new SecretKeySpec(rawDek, "AES");
            return open(dek, e.payload(), dataAad(e));
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        SecretKey demoKek = newAes256(); // Demo ONLY

        byte[] message = "Hoa don noi bo"
                .getBytes(StandardCharsets.UTF_8);

        Envelope e = encrypt(
                "tenant-a", "invoice-17",
                "dek/invoice-17/v1", "kms/billing-kek-v3",
                message, demoKek);

        byte[] recovered = decrypt(e, demoKek);
        System.out.println("Round-trip OK: " +
                Arrays.equals(message, recovered)); // true

        // Simulate attacker altering tenant metadata.
        Envelope tampered = new Envelope(
                "tenant-b", e.objectId(), e.dataKeyId(),
                e.wrappingKekRef(), e.payload(), e.wrappedDek());
        try {
            decrypt(tampered, demoKek);
            throw new AssertionError("Tampering unexpectedly accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("Tampering rejected: true");
        }

        Arrays.fill(message, (byte) 0);
        Arrays.fill(recovered, (byte) 0);
    }
}
```

Expected output:

```text
Round-trip OK: true
Tampering rejected: true
```

### 10.1. Key Takeaways from the Code

- **Two distinct `seal` calls:** one uses the DEK for the payload; one uses the KEK for the DEK. Each generates its own random nonce.
- **`Blob` stores nonce and ciphertext/tag.** Do not store plaintext keys in the blob.
- **`dataAad`** binds tenant, object, and data key ID, **not KEK ref**, to avoid inadvertently forcing payload re-encryption on a simple rewrap.
- **`wrapAad`** binds DEK wrapping info and KEK ref; altering this metadata without regenerating the corresponding wrapped DEK causes tag verification to fail.
- **`AEADBadTagException`** indicates GCM verification failed in the wrong-AAD/tag scenario; when building APIs, do not expose error details that could become an oracle for an attacker.
- **`new SecretKeySpec(rawDek, "AES")`** creates a key object for Java Cipher; zeroizing the raw array only reduces some copies and does not guarantee all key bytes vanish from the JVM.
- **`getEncoded()`** is valid only if the key is exportable. With a non-exportable HSM, the design must use **provider APIs** rather than forcing key export.
- **`Arrays.equals` in the demo** only verifies the round-trip, not a constant-time secret comparison for authenticating tokens/MACs; the GCM tag is verified inside Cipher.

### 10.2. Requirements to Add Before Production

1. **KEK outside the JVM:** replace the demo raw KEK with a KMS/HSM key reference and controlled wrapping APIs.
2. **IAM + business authz:** verify principal, tenant, object, and purpose from a trusted source **before** calling the KMS or reading plaintext.
3. **Persistent encoding:** define schema version, canonical serialization, size limits, and parsing rules; the example omits file/DB I/O.
4. **Nonce budgeting:** for a KEK wrapping many DEKs, guarantee non-repeating nonces and bound usage per the model. Evaluate random GCM nonces for long-lived KEKs; when appropriate, select a dedicated **key-wrap algorithm/provider**.
5. **Integrity + freshness:** AAD prevents altering bound metadata but does not stop replay of an old valid envelope; a trusted registry/version state is needed.
6. **Provider behavior:** KMS encryption context, ciphertext portability, key import, regions, and API semantics vary across providers.
7. **Memory:** Java does not guarantee complete zeroization; minimize lifetime and limit copies of raw DEKs.
8. **Failure handling:** if KMS, storage, crypto operation, or authentication tag fails, **do not return partial plaintext** and never fall back to plaintext or weak algorithms.
9. **Key lifecycle:** rotation, rewrap, backup, cryptoperiod, deactivation, legal hold, and destruction must be governed by policy outside the code.
10. **Audit/observability:** log key ID, operation, policy, actor, context, and result; do not log raw secrets, unnecessary ciphertext, or sensitive plaintext.

**Critical design limitation:** the demo is a proof of concept; you cannot drop the class as-is into a production service and claim compliant encryption at rest.

## 11. Rotation: Does Changing the KEK Require Re-Encrypting Data?

**Usually not necessarily.** This is a major benefit of envelope encryption.

Suppose:

```text
Payload:
  C = AEAD(DEK-v1, plaintext)

Before:
  W-old = Wrap(KEK-v2, DEK-v1)

After KEK rotation:
  W-new = Wrap(KEK-v3, DEK-v1)

Payload C can remain unchanged.
```

This process is called **rewrap**: retrieving the DEK via an authorized unwrap path and re-wrapping it under the new KEK; some providers allow **re-encrypting the wrapped key inside the service** without the application ever receiving the plaintext DEK. API names and guarantees vary by KMS.

### 11.1. KEK Rewrap and Payload Re-Encryption Are Two Different Things

| Activity | What Changes? | When Used? |
| --- | --- | --- |
| **Rotate KEK, new writes only** | New DEKs are wrapped by the new KEK; old records still require the old KEK. | Periodic rotation when supporting historical keys is acceptable. |
| **Rewrap DEK** | Replaces `wrappedDek`/wrap nonce/context/key ref; **DEK is unchanged**. | When migrating old wrapped DEKs to a new KEK without touching the payload. |
| **Re-encrypt payload with new DEK** | Generates new DEK, new data nonce/tag/ciphertext, then wraps the new DEK. | When the DEK must change or the old DEK is at risk of compromise. |
| **Full re-encrypt under new schema/algorithm** | May change cipher, content encoding, and key hierarchy. | Algorithm migration, data format changes, or new security requirements. |

**Do not claim "rotating the KEK changed the DEK"** when only rewrapping was performed. The DEK may still be the exact same secret as before, used to decrypt existing payloads.

### 11.2. AAD and Rotation

If **data AAD** contains `kekRef` or `wrapVersion` that changes, the payload tag may become invalid after rewrap. A typical good schema:

- Keeps data AAD based on **immutable properties of the payload**.
- Allows wrap AAD to change when the KEK changes and **regenerates the corresponding wrapped DEK + wrap tag**.
- Uses versioned metadata and a trusted registry to verify the link between the two layers.
- Never silently alters object ID/tenant during rewrap while bypassing AAD and data permissions.

### 11.3. Safe Rewrap Runbook

1. Inventory objects/wrapped DEKs using **actual KEK-v2** along with region, tenant, backups, and key versions.
2. Generate/activate KEK-v3 in KMS/HSM, separating `Wrap-new` and `Unwrap-historical` permissions where feasible.
3. Switch writers to KEK-v3 for all new DEKs; verify no new wraps occur under v2.
4. Run rewrap with **idempotency, checkpoints, rate limits, and auditing**.
5. Verify each new object via decryption/tag test and metadata checks; do not lose data AAD.
6. Check immutable backups, cold storage, offline consumers, and DR before scheduling v2 for destruction.
7. Once the dependency inventory on v2 is resolved, destroy the key per approvals, retention, and legal hold.

**Do not call `DisableKey` to block new wraps with v2 if that action simultaneously causes all historical `Unwrap` calls to fail.** Understand exact provider semantics and plan rewrap/segregation beforehand.

## 12. DEK Rotation, Cryptoperiod, and Usage Budget

A DEK may:

- Be generated **per-object** and used once to encrypt that object; its protection cryptoperiod ends early, while decryption capability remains needed for data retention.
- Be reused **per-segment/per-tenant/batch** with time/usage budgets, requiring nonce uniqueness and an acceptable blast radius.
- Be derived from a master secret via an approved KDF with explicit context/domain separation.

Do not confuse **how long a DEK must be kept to decrypt** with **how long a DEK is permitted to create new encryptions**.

### 12.1. KEK Cryptoperiod

A KEK may stop **wrapping new DEKs** while still needed to **unwrap historical DEKs**. Policy should define:

- `activatedAt` and `protectionExpiresAt` for **new wraps**.
- `rotationDueAt` to prepare a replacement key.
- Historical unwrap policy tied to dependencies and IAM.
- `retentionReviewAt` or archival review milestones.
- `destroyAfter` only as a **projected target**, not an automatic deletion trigger.

**Expiring for new protection does not mean immediate destruction.** Destroying a KEK while backups still hold DEKs wrapped under it can render data permanently unrecoverable.

## 13. Multi-Tenant: Envelope Encryption Does Not Automatically Isolate Data

A multi-tenant model may use:

- **One KEK per tenant** to reduce blast radius and simplify policy enforcement.
- **One shared KEK per service** combined with encryption context and strict IAM, when the threat model permits.
- **Per-object DEKs** to limit the impact if a single DEK is exposed.

However, key separation is **part** of tenant isolation, not the whole picture.

### 13.1. Confused Deputy Scenario

Suppose a service has `Decrypt` on KEKs of both tenant A and tenant B. A tenant A client sends envelope metadata:

```text
tenantId = "tenant-b"
wrappedDek = <DEK belonging to tenant B>
objectId = "invoice-b-99"
```

If the application simply trusts the fields in the file and calls the KMS, it may decrypt tenant B's data even though the caller lacks authorization. Mitigations:

1. Caller's true tenant ID comes from a **trusted identity token/session**.
2. Resource authorization verifies tenant/object in a **trusted database/registry**.
3. KMS key policy/encryption context binds the proper principal/tenant if supported by the provider.
4. DEK and data ciphertext AADs bind tenant/object/purpose.
5. Never select an arbitrary key reference from user input; use an allowlist and trusted mapping.

**A KMS grant does not replace object-level authorization.** A service authorized by the system to open a KEK must still deny requests for data not belonging to the caller.

### 13.2. Auditing and Key IDs

Every envelope should be traceable by:

```text
requestId
tenantId / objectId
dataKeyId / DEK version (if applicable)
actualKekRef / KEK version
algorithm / schemaVersion
policyVersion
encrypt/decrypt/rewrap action
actor/service identity
timestamp + outcome
```

Do not write raw KEK, plaintext DEK, shared secrets, bearer tokens, or sensitive content into audit logs. Metadata such as object ID also requires view access control.

## 14. Availability, KMS Outages, and Caching

Envelope encryption typically **depends on the KMS when creating/recovering DEKs**. Data may be stored safely in the object store yet **cannot be decrypted when the KMS or IAM is unavailable**.

### 14.1. Failure Scenarios

| Incident | Impact | Appropriate Response |
| --- | --- | --- |
| **KMS outage** | Cannot create/unwrap DEKs in some flows. | Retry with backoff, DR, reasonable quotas, fail closed; do not drop encryption. |
| **IAM revoked** | Unwrap denied. | Review permissions, verify intentional change, do not create overly broad temporary credentials. |
| **Wrong KEK ref** | Cannot unwrap or wrong trust domain. | Use actual key version, reconcile inventory; do not blindly try every key. |
| **DEK cache TTL expired** | Must call KMS again; higher latency. | Bounded cache and metrics; do not bypass permissions. |
| **KEK disabled/deleted** | Wrapped DEKs may be unopenable. | Dependency inventory and restore drills prior to disable/destroy. |
| **Cross-region DR** | KEK/DEK/ref may be incompatible or not replicated. | Test provider-specific backup/replicas; verify synchronized data/keys. |
| **Tampered envelope** | AEAD tag/metadata validation fails. | Deny, report incident, never return partial plaintext. |
| **Nonce reuse** | May break GCM confidentiality/integrity guarantees. | Stop new encryptions, investigate scope, rotate keys, and assess data. |

**Do not store a plaintext KEK in the application merely to avoid KMS dependency** when the entire architectural goal is to keep the KEK in a strong protection domain. To improve availability, design appropriate replication/backup/grants and run periodic DR tests.

### 14.2. What Does Having DEKs in RAM Mean?

Envelope encryption **does not completely eliminate plaintext keys from runtime**. For client-side encrypt/decrypt, the application typically needs the plaintext DEK in RAM for some period. Complementary controls:

- Process isolation, restricting debug/core dumps and memory access permissions.
- Limiting lifetime, number of concurrent DEKs, and workload permissions.
- Never serializing DEKs to JSON/strings/logs or sending them via telemetry.
- Being cautious when caching DEKs on disk or in shared Redis; encryption must have a threat model.
- Revoking sessions/grants and invalidating caches during an incident.
- For stricter requirements, evaluate providers/HSMs executing crypto within a secure boundary without exporting secrets to the app, accepting performance trade-offs.

## 15. Threat Model and Impact of Key Compromise

### 15.1. DEK Compromise

Suppose an attacker obtains the DEK for `invoice-17`. If they have the corresponding ciphertext, they can decrypt it without the KEK. **Rewrapping the old DEK under a new KEK does not make the attacker forget the DEK.** You must assess data scope and **re-encrypt with a new DEK**, as well as potential prior plaintext exposure.

### 15.2. KEK Compromise

If an attacker obtains **KEK-v2** and has collected many wrapped DEKs under v2, they can decrypt those DEKs depending on the scheme. Switching to KEK-v3 prevents new wraps under v2 but **does not erase past data exposure**. Identify all affected wrapped DEKs and corresponding ciphertexts, and potentially re-encrypt payloads with new DEKs.

### 15.3. Compromised Workload with `Decrypt` Permission

Even with a non-exportable KEK in an HSM, a workload with KMS `Decrypt/Unwrap` permission can call the API to obtain plaintext DEKs and read data. This is **capability abuse**, not necessarily KEK export. Protection requires IAM least privilege, object authorization, rate limiting, anomaly detection, data scoping, and token restrictions.

### 15.4. Tampered Envelope Record

If only the payload ciphertext tag is checked without **properly authenticating metadata**, an attacker can swap `wrappedDek`, `tenantId`, `keyId`, or `contentVersion`, causing disruption or cross-context errors. AEAD/AAD solves part of this, alongside a **trusted registry and anti-rollback**.

### 15.5. Object Store Compromised While KEK Is Safe

If an attacker only obtains **ciphertext + wrapped DEK** without the KEK, plaintext DEK, or unwrap permissions, envelope encryption can protect confidentiality given proper algorithms and configuration. However:

- **Metadata** such as tenant/object IDs may still be exposed.
- If a passphrase/KEK is also exposed elsewhere, protection is weakened.
- Data confidentiality does not replace integrity, access control, or deletion capability.
- An encrypted object may continue existing unintentionally in snapshots/backups.

### 15.6. Do Not Confuse with Digital Signatures

**Envelope encryption provides confidentiality and AEAD integrity under a key model**, but **does not inherently provide non-repudiation or prove who signed something**. If you need to prove document origin to a third party, use a **digital signature** or appropriate authentication/provenance mechanism alongside PKI/public-key trust. A service holding the KEK/DEK can generate a new ciphertext/tag; an AEAD tag is not a digital signature.

## 16. Security Testing: Test Failure Paths Too

An envelope encryption system should have tests for the **data layer**, **key layer**, and **authorization layer**.

| Test | Expected Result |
| --- | --- |
| Valid round-trip encrypt/decrypt | Plaintext recovered identically byte-for-byte. |
| Modify one byte of data ciphertext | AEAD verification fails, no plaintext returned. |
| Modify data nonce | Decryption/tag verification fails. |
| Modify wrapped DEK | Unwrap fails when integrity or key checks are enforced properly. |
| Modify tenant/object ID in AAD | Fails, no cross-tenant decryption. |
| Rewrap to new KEK | Data ciphertext remains unchanged **if schema permits**; unwrap/verify still pass. |
| After rewrap, use old KEK to unwrap new wrapped DEK | Fails per policy/crypto. |
| Use wrong KEK / wrong key version | Fails, no weak fallback attempted. |
| Caller has KMS grant but lacks object permission | Blocked before returning plaintext. |
| Tenant A caller requests tenant B object | Denied; do not trust client-asserted tenant ID. |
| Nonce reuse with same key (policy test) | Prevented/detected in nonce allocation mechanism. |
| Change schemaVersion to unsupported version | Rejected. |
| Old valid envelope replayed after revocation | Rejected by anti-rollback/trusted state. |
| KMS timeout/unavailable | Fail closed, bounded retry, do not write plaintext. |
| Compromised DEK/KEK | Incident workflow determines scope, rotation, and re-encryption if needed. |
| Post-rotation backup still holds old wrapped DEK | Restore drill succeeds with proper keys/rights or migration. |
| KEK scheduled for deletion still has dependencies | Governance alerts and delays destruction until resolved. |
| Data key cache exceeds TTL/usage budget | New DEK generated, cache entry evicted; stale key not used. |

### 16.1. Testing the Java 17 Demo

Beyond tenant spoofing, you should test:

- Changing `objectId` while keeping ciphertext/tag.
- Changing `wrappingKekRef` to the wrong key.
- Flipping one byte of `wrappedDek.ciphertextAndTag`.
- Flipping one byte of `payload.ciphertextAndTag`.
- Supplying a wrapped DEK encrypted under a different KEK.
- Using a key of the wrong algorithm/size or a provider not supporting GCM.
- Verifying error paths **do not print raw keys/plaintext**.

Do not test security by **deliberately reusing nonces in production**. Test nonce allocation/quota logic in simulation or unit tests.

## 17. Real-World Scenarios: Invoices, Backups, and Signing Services

### 17.1. Long-Term Invoice Storage

A company uses a Java service to store millions of invoices in an object store:

1. An authorized writer for the tenant/object generates a new DEK for the invoice.
2. The payload is encrypted with AES-GCM; the DEK is wrapped under KMS **KEK-billing-v3**.
3. Object storage holds the envelope + ciphertext/tag; the database stores owner, version, and retention mappings.
4. An authorized reader authenticates caller/object, calls KMS to unwrap the DEK, and verifies the AEAD tag.
5. When KEK-billing-v4 is introduced, new writes switch to v4; old envelopes can be batch-rewrapped.
6. DR backups are tested: old backups using v3 remain openable until migrated.
7. The key owner approves v3 destruction only after dependencies, retention, and legal holds are cleared.

**Lesson learned:** KEK rotation does not necessarily require re-encrypting millions of payloads, but **destroying v3 before migrating** can make backups unrecoverable.

### 17.2. Database Backups

A backup system may generate a DEK per backup and wrap it under an archival KEK. When a backup expires past retention:

- Delete the payload and replicas per policy.
- Evaluate destroying the corresponding DEK or wrapped DEK after verifying no other copies exist.
- Destroy the archival KEK only when no backups/wrapped DEKs depend on it.
- Destroying a KEK can render multiple backups unreadable at once, requiring a **dependency manifest and dual approval**.

### 17.3. Digital Signatures and Encrypted Data Are Two Layers

A release pipeline may:

- **Encrypt** sensitive artifacts with DEK and KEK using envelope encryption.
- **Digitally sign** the artifact manifest/hash using a separately managed private signing key.

The receiver verifies the signature with a trusted public key and decrypts per authorization. **Do not use an AES DEK as a private signing key.** If the signing key is compromised, merely rewrapping the DEK does not fix trust; if the KEK is compromised, rotating the signing key does not restore confidentiality.

## 18. Common Anti-Patterns

| Mistake | Consequence | Replace With |
| --- | --- | --- |
| Using the same key as both DEK and KEK. | Unseparated key hierarchy, cross-purpose risk. | Generate separate DEK/KEK with separate IAM and cryptoperiods. |
| Storing plaintext DEK in JSON next to ciphertext. | Payload encryption becomes pointless if file is read. | Store **wrapped DEK**, keep KEK in a separate domain. |
| Storing raw KEK alongside wrapped DEK with same ACL. | One read permission yields both layers. | KEK in KMS/HSM or independent domain. |
| Only Base64-encoding the DEK. | Zero cryptographic confidentiality. | Approved key wrapping/AEAD. |
| Using AES-ECB/custom algorithm to wrap. | Lacks proper key-wrapping/integrity guarantees. | AES Key Wrap/KWP, AEAD, or KMS API. |
| Repeating GCM nonces under the same key. | Can break confidentiality/integrity. | Nonce uniqueness strategy and usage budget. |
| Trusting `tenantId` from the envelope as authorization. | Confused deputy and cross-tenant decryption. | Trusted identity/resource mapping, KMS context, and AAD. |
| Using only `alias=current`, omitting actual KEK key ID. | Cannot identify historical key version after rotation. | Store immutable key ref/version for wrapped DEK. |
| Allowing algorithm selection directly from untrusted JSON. | Downgrade or parser confusion. | Algorithm allowlist and versioned schema. |
| Binding `wrappingKekRef` in data AAD while wanting payload-unchanged rewrap. | Tag mismatch after KEK change. | Separate immutable data AAD and versioned wrap AAD. |
| Assuming AEAD prevents all replay/rollback. | Valid old envelopes can be replayed. | Trusted monotonic version/state and anti-rollback. |
| Ignoring AEAD tag or returning plaintext before verification. | Accepts tampered data, leaks information. | Authenticate completely before use. |
| Assuming non-exportable KMS eliminates need to restrict `Decrypt`. | Authorized workload can still unwrap DEKs en masse. | IAM least privilege, object authz, and auditing. |
| Caching plaintext DEKs indefinitely. | Expands exposure scope on process compromise. | TTL/usage budget, memory protection, invalidation. |
| Rotating KEK and claiming old DEKs changed. | Misjudges rotation effectiveness. | Distinguish rewrap from data re-encryption. |
| Compromised DEK only gets rewrapped. | Attacker still knows DEK to read old ciphertext. | Evaluate re-encrypt with new DEK and incident scope. |
| Destroying old KEK as soon as new key goes live. | Wrapped DEKs in backups cannot be opened. | Migration, restore drills, and dependency review. |
| Failing to track backups/replicas/multi-region. | Unable to recover after outage. | Inventory and real DR testing. |
| Logging plaintext DEKs for debugging. | Leaks secrets via logs, traces, and backups. | Log only key IDs, operation refs, and outcomes. |
| Treating envelope encryption as a digital signature. | Lacks required origin/non-repudiation proof. | Combine with signatures/trust when required. |

## 19. Envelope Encryption Design Checklist

1. **Goal:** what data types are encrypted, what is the confidentiality/retention period, and what is the threat model?
2. **DEK scope:** per-object, batch, tenant, or session? Are blast radius and usage budgets appropriate?
3. **DEK generation:** CSPRNG/DRBG or KMS data-key API with sufficient entropy and correct algorithm?
4. **AEAD:** AES-GCM or approved scheme, unique nonces, verified tags, consistent AAD?
5. **KEK:** used to wrap DEKs, not used directly for bulk data encryption outside design?
6. **Isolation:** KEK in KMS/HSM or separate trust domain; no raw KEK stored beside ciphertext?
7. **Key wrapping:** appropriate scheme/provider, valid integrity and encryption context?
8. **Envelope schema:** includes schema version, data nonce, ciphertext/tag, wrapped DEK, and **actual** KEK ref/version?
9. **Metadata:** tenant/object/purpose authenticated and validated against trusted registry, not client JSON?
10. **AAD:** data AAD binds immutable payload context, wrap AAD binds key-wrapping context, with domain separation?
11. **Anti-rollback:** latest version/state held at a trusted source, not relying solely on AEAD tag?
12. **IAM:** which principals can GenerateDataKey/Wrap/Unwrap; is object-level business authorization enforced?
13. **Runtime:** where do plaintext DEKs exist, for how long, are they cached, how are they invalidated?
14. **Audit:** logs key ID, actor, tenant, operation, policy version, and result without logging keys/plaintext?
15. **Key policy:** do DEK and KEK have distinct cryptoperiods, rotation due dates, historical decrypt, and retention?
16. **Rotation:** distinguishes new writes, KEK rewrap, DEK re-encryption, and cipher algorithm changes?
17. **Availability:** do KMS outage/region DR have fail-closed runbooks and backup/replication plans?
18. **Backups:** are wrapped DEKs and old KEK refs inventoried; have restore drills been tested?
19. **Incident:** when DEK/KEK or `Decrypt` permissions are compromised, is scope identified and historical data addressed?
20. **Destruction:** are approvals, dependencies, legal holds, and copies resolved prior to destruction?

## 20. Self-Check Questions

1. Is envelope encryption an algorithm or an architectural pattern? What roles do the **DEK** and **KEK** play?
2. Why is encrypting payloads directly via KMS block-by-block usually ill-suited for large data?
3. What are the benefits of encrypting each object with its own DEK compared to one DEK shared across all tenants?
4. Which fields does an envelope record need in order to decrypt properly after KEK rotation?
5. Why is a Base64 `wrappedDek` not proof by itself that the key is encrypted?
6. In a KMS `GenerateDataKey` model, can the application see the plaintext DEK? What about the KEK?
7. Distinguish `dataNonce` from `wrapNonce`; to which key does the uniqueness condition apply?
8. If an attacker modifies `tenantId` in the envelope, what does AAD do? Why are IAM and object authorization still needed?
9. Why should `wrappingKekRef` generally not be in data AAD when the design supports rewrap?
10. Can an AEAD tag detect an attacker replacing the entire envelope with an older valid one? How do you prevent rollback?
11. Does a rewrap from KEK-v2 to KEK-v3 change the DEK and data ciphertext?
12. If an old DEK is compromised, why doesn't rewrapping under a new KEK restore data confidentiality?
13. If an old KEK is compromised, which wrapped DEKs are at risk?
14. When should public keys/certificates/trust and digital signatures be stored **alongside** envelope encryption?
15. If an application has KMS `Decrypt` permissions across all tenants, why is a non-exportable KEK insufficient for data isolation?
16. What scenario with historical data can KMS `DisableKey` break?
17. If caching DEKs to reduce KMS calls, what limits and revocation mechanisms must be added?
18. With immutable backups, why must you not destroy the old KEK as soon as writers switch to the new key?
19. What did the Java 17 demo guarantee regarding GCM/AAD, and what is still missing for production?
20. How can availability and multi-region resilience be improved without placing a raw KEK on the application filesystem?

**Key takeaway:** **Envelope encryption encrypts data with a DEK and protects the DEK with a KEK or equivalent key-wrapping mechanism.** By separating these two layers, a system can manage keys centrally in a KMS/HSM and rotate KEKs via **rewrap** without necessarily re-encrypting payloads. True security still requires **proper AEAD/nonces, authenticated metadata, IAM and business permissions, reliable key IDs/versions, bounded caching, auditing, backups, and tested rotation**. When a **DEK or KEK is compromised**, future key rotation does not automatically restore confidentiality of past data; the entire key lifecycle and all dependent copies must be assessed and remediated.
