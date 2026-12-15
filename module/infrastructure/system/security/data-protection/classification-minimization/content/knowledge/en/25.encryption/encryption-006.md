# Application-Level Encryption: Purpose- and Lifecycle-Aligned Encryption at the Application Layer

> **Chapter:** Encryption  
> **Topic:** Application-level encryption  
> **Scope:** Protecting data right before it leaves the application's processing boundary using authenticated encryption tied to sensitivity classification, collection/sharing minimization, decryption authorization, key management, and copy lifecycles. Encryption supplements—**never replaces**—masking, retention, deletion, log controls, backups, and test data governance within the SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION module.

## Learning Objectives

After this lesson, learners can:

1. Explain **application-level encryption** and how it differs from TLS, full-disk encryption, database TDE, storage-side encryption, hashing, and tokenization.
2. Identify **threat models, trust boundaries, data types, and processing purposes** to choose which fields, records, or objects need encryption before storage or sharing.
3. Design **authenticated encryption with associated data (AEAD)** using AES-GCM or library-supported ChaCha20-Poly1305, properly managing **nonces, tags, AAD, envelope formats, and keys**.
4. Distinguish **data encryption keys (DEK)** from **key-encryption keys (KEK)**, explaining envelope encryption, KMS/HSM, key wrapping, and separating ciphertext read rights from decrypt rights.
5. Enforce **purpose + actor + tenant + record + field + classification** policies so plaintext is never decrypted or disclosed beyond recipient need.
6. Analyze search, filtering, indexing, equality leakage, blind indexes, deterministic encryption, ciphertext copying, and metadata; understand why encryption never automatically makes data anonymous.
7. Design key rotation, key-compromise response, decrypt-permission revocation, backup/restore, and crypto-shredding with realistic boundaries.
8. Read Java/JCA examples, Spring Boot pseudocode, JSON/YAML contracts, SQL, and tests covering tampering, wrong AAD, nonce reuse, cross-tenant access, and logging leaks.
9. Clearly articulate what encryption **does not protect against**: compromised applications, plaintext in RAM/browsers/logs, overly broad decryption grants, metadata inference, and data already delivered to recipients.

## 1. What Is Application-Level Encryption?

**Application-level encryption** is a mechanism where **the application proactively encrypts data using appropriate keys and algorithms before storing it in places where plaintext readability must be restricted**. Encryption typically occurs inside services, domain boundaries, data access adapters, or dedicated cryptographic components invoked by the app. When data is needed, the application **checks permissions, purposes, and context** before letting an authorized component decrypt.

For example, a delivery platform handles addresses and contact numbers classified as sensitive personal data under internal taxonomy. The service can:

- Collect only the **address needed for the current delivery trip** instead of a full residential profile.
- Encrypt **delivery_address** and **recipient_contact** with AEAD before writing.
- Store an envelope holding **ciphertext, nonce, algorithm, and key reference**, storing no plaintext in protected columns.
- Send delivery statuses to Notification Service **without decrypting the address**.
- Decrypt the address strictly for the assigned courier during the delivery workflow and only when needed.
- Revoke decryption or data read permissions once the assignment ends.
- Apply deletion policies to ciphertexts and copies when retention expires.

**Encryption does not make an unneeded field needed.** If Notification Service only needs order status, do not send encrypted addresses expecting consumers to ignore them; omit the field altogether.

### 1.1. Three Goals to Keep Separate

1. **Confidentiality:** parties lacking keys or proper decryption permissions cannot read plaintext from ciphertext.
2. **Ciphertext and context integrity/authenticity:** detects data tampering or unauthorized context swapping via AEAD and AAD when properly used.
3. **Purpose limitation and minimization:** the application decides **whether to process/decrypt/share data**, independent of whether ciphertext exists.

AEAD does not prove **who created a record** or **whether a user may read it**; those require identity sources, authorization, write-origin controls, and separate auditing.

## 2. Comparing Data Protection Layers

| Mechanism | Primary Protection | Does Not Automatically Protect |
| --- | --- | --- |
| **TLS** | Data in transit between authenticated endpoints | Plaintext inside apps, logs, DBs, or endpoints |
| **Full-disk encryption** | Devices/disks against offline theft under specific states | OS/DB-authorized reads once volumes are mounted |
| **Database TDE** | Database files, WAL, or certain backups per DB mechanics | Valid DB engine queries or authorized SQL accounts |
| **Storage-side encryption** | Objects/blobs encrypted by storage at the storage layer | Services authorized to read plaintext via storage APIs |
| **Application-level AEAD** | Fields/documents encrypted before writing/crossing a boundary | Pre-encryption/post-decryption app state, overly broad decrypt rights |
| **Field masking** | Limits displayed values for a recipient | Backend raw copies if still sent/logged |
| **Tokenization** | Replaces raw values with tokens; mappings in protected zones | Linkability and vault mapping access permissions |
| **Cryptographic hash** | Produces one-way digests for suitable purposes | Not reversible encryption; low-entropy data can be brute-forced |
| **Password hashing/KDF** | Verifies passwords without storing originals | Does not replace encryption for data needing readback |

**These layers complement one another.** An app-encrypted address still requires TLS, restricted DB permissions, key protection, backups, monitoring, and retention. TDE does not protect fields from authorized SQL readers.

### 2.1. Encryption Differs from Digital Signatures

AEAD tags verify data wasn't altered without access to the shared symmetric key and matching AAD. **Digital signatures** use asymmetric public/private keys under a distinct model; they do not encrypt content. When proving document origin across parties is required, **digital signatures or separate origin verification** may be needed alongside encryption.

## 3. Start with Threat Models Rather Than Algorithms

Before picking AES-GCM, determine:

- **Assets:** fields, files, OCR text, tokens, identity documents, caches, or derived copies?
- **Adversaries/risks:** overly broad DB readers, SQL dumps, leaked backups, insiders, storage providers, compromised services, export files, or logs?
- **Trust boundaries:** which apps, DBs, KMS instances, data warehouses, and consumers may see plaintext?
- **Functionality:** does the system need readback, search, exact matching, reporting, raw sharing, or computed results only?
- **Data in use:** when does plaintext sit in RAM, UI, requests, responses, or analytics?
- **Keys:** who holds them, who uses them, and what happens on revocation or compromise?
- **Lifecycle:** when are data, keys, wrapped DEKs, indexes, and copies deleted?
- **Operations:** KMS latency, bulk rotation, DR/restores, network outages, failure modes?

### 3.1. Illustrative Threat–Control Table

| Threat | How Can App-Level AEAD Help? | Additional Controls |
| --- | --- | --- |
| DB dump leaked | Reduces readability of encrypted fields | Keys outside DB, IAM, backup encryption |
| SQL reader has SELECT | Reads ciphertext only when app encrypts before DB | Avoid sensitive plaintext/indexes, RLS |
| Backups hold legacy copies | Ciphertext stays confidential if keys don't leak | Backup key separation, restore reconciliation |
| Tenant A receives Tenant B ciphertext | AAD detects context swap if properly verified | Tenant/record authorization across all APIs |
| Service compromised with decrypt rights | **Cannot prevent plaintext reads** | Least privilege, isolation, rate limits, detection |
| Raw data logged before encryption | DB AEAD does not help | Never log bodies; redaction and audits |
| Plaintext export file downloaded | DB encryption cannot control downloaded bytes | Export authz, output protection, lifecycle |
| Key exposed alongside ciphertext | Protection may collapse | KMS/HSM, rotation, investigation, key scoping |
| Bad data before encryption | Encryption preserves bad values faithfully | Validation, accuracy, provenance |
| Querying encrypted values | Can leak patterns or fail queries | Reviewed blind indexes with bounded leakage |

### 3.2. Encryption Never Replaces Authorization

A service **permitted to call KMS Decrypt for every tenant** can still decrypt any ciphertext if other controls are weak. Architectures must evaluate **actor–purpose–tenant–resource–field** prior to decryption, including for internal workloads.

## 4. Choosing Granularity: Field, Record, Object, or Tenant

| Unit | When Fitting | Advantages | Challenges |
| --- | --- | --- | --- |
| **Field-level** | Phone, address, ID, medical notes | Decrypts only needed fields | Querying/indexing, mapping, nested fields |
| **Record-level** | A record used and governed as one unit | Easy to seal/restrict per record | Reading 1 field may require decrypting the whole record |
| **Document/object-level** | PDFs, photos, OCR files, ZIPs | Protects files and backup copies | Previews/search, size, streaming |
| **Dataset/batch** | Exports or pipelines with dedicated recipients | Governs a full delivery package | Hard to restrict per row/field |
| **Per-tenant key domain** | Isolates privileges by tenant | Smaller blast radius than system-wide keys | Many key refs, strict tenant validation |
| **Per-record/per-object DEK** | High sensitivity requiring narrow lifecycles | Finer rotation/crypto-shredding | Metadata, KMS/wrapping latency, cost |

**Encryption units need not match permission units.** A single encrypted document still requires **field redaction, role-based viewers, and export controls** if a user may see only part of it.

### 4.1. Do Not Encrypt Everything Mechanically

Primary keys, timestamps, and region codes may require filtering/joining. Blindly encrypting everything breaks indexes, inflates costs, and tempts developers to create **plaintext shadow columns**. Select **fields needing encryption, clear metadata fields, minimal queries, and acceptable leakage** per threat model.

## 5. AEAD: Encrypting and Authenticating Data Together

**Authenticated Encryption with Associated Data (AEAD)** delivers **confidentiality** for plaintext and **integrity authentication** for ciphertext plus **AAD (additional authenticated data)**. Two common choices in maintained crypto libraries are **AES-GCM** and **ChaCha20-Poly1305**; exact selection depends on platform, policy, and hardware acceleration.

Conceptual AES-GCM operation:

~~~text
Input:
  plaintext = data permitted for encryption
  DEK = secret key used with the algorithm
  nonce = value never reused with the same key
  AAD = stable context requiring integrity binding

Output:
  ciphertext || authentication_tag

Decrypt:
  key + nonce + AAD + ciphertext_and_tag
  -> plaintext or AUTHENTICATION_FAILURE
~~~

**Tag verification must succeed before trusting or passing plaintext into business logic.** In Java/JCA, `doFinal` returns plaintext or throws an exception on invalid tags; never inspect intermediate plaintext when decryption fails.

### 5.1. Why Not Combine AES-CBC and Checksums Manually?

Unauthenticated AES-CBC allows ciphertext tampering or padding oracle attacks if errors are mishandled. Any non-AEAD alternative requires **standard encrypt-then-MAC** using proper libraries and specialist expertise. For new applications, use **vetted AEAD** instead of hand-rolling cipher, IV, and MAC combinations.

### 5.2. Strong Algorithms Alone Are Insufficient

Even with AES-GCM, duplicate nonces, hardcoded keys, omitted AAD, key services handing out keys to any actor, or loggers dumping plaintext will cause leaks. **Strong cryptography is one architectural component**, not an automatic protection guarantee.

## 6. Key, Nonce, Tag, and AAD: Four Distinct Concepts

| Component | Secret? | Role | Rule |
| --- | --- | --- | --- |
| **DEK/secret key** | Yes | Decrypts data | Protected via KMS/HSM/keystore, least privilege |
| **AEAD Nonce/IV** | Need not be secret | Ensures distinct cryptographic state per key operation | Never reuse with the same key per algorithm requirements |
| **Authentication tag** | Not a secret key | Detects ciphertext/AAD modification or wrong key/nonce | Never skip verification |
| **AAD** | Not secret, yet authenticated | Binds context like tenant/record/field | Exact byte sequence must match across encrypt/decrypt |
| **Key reference/algorithm ID** | Usually non-secret | Aids decryption routing/rotation | Govern integrity, versions, and access |
| **Plaintext** | Potentially sensitive | Value requiring protection | Never log or retain out of scope |

### 6.1. Nonce Uniqueness with AES-GCM

Typically, AES-GCM uses a **96-bit nonce** and **128-bit tag**. **Reusing a nonce under the same key can catastrophically break security.** Proper `SecureRandom` nonces suit bounded, assessed encryption volumes; at massive scale or across concurrent processes, implement **explicit uniqueness guarantees**, key/nonce partitioning, or key lifetime caps. Never claim 96-bit randomness makes collisions impossible.

If using counter-based nonces, guard against **reuse across restarts, rollbacks, backup restores, multi-instance races, and VM clones**. Never simply use timestamps or record IDs without proving uniqueness per key.

### 6.2. Never Reuse Nonces on Retries

A retried encryption request should **re-encrypt with a fresh nonce** or return the previously sealed artifact idempotently. Never reuse a fixed nonce with new plaintext. Replaying identical ciphertext is **artifact replay**, distinct from a fresh encrypt call.

### 6.3. Do Not Arbitrarily Truncate Tags

Tag lengths and limits must follow approved algorithms, libraries, and profiles. This lesson uses a **128-bit tag** for AES-GCM. Never pick very short tags just to save a few bytes without analyzing forgery probabilities and usage caps.

## 7. Associated Data: Binding Ciphertext to the Right Context

Ciphertext can be copied from record A to record B if an app stores bare ciphertext under a shared key. **AAD** detects context swapping bound during encryption.

Example AAD:

~~~text
format=enc-v1
tenantRef=TENANT-DEMO
assetType=order_contact
recordRef=ORDER-DEMO-021
fieldPath=delivery.recipientPhone
contextVersion=1
~~~

On decryption, the application must **reconstruct expected AAD from verified server context**, never accepting attacker-supplied AAD. If ORDER A's ciphertext is transplanted into ORDER B, the expected `recordRef` differs and AEAD verification fails.

### 7.1. AAD Is Not Encrypted

AAD is **authenticated, not hidden**. Never put phone numbers, note contents, or secret tokens into AAD for convenience; metadata appears in storage, logs, or queries. **Record/tenant references can still link individuals**, requiring suitable classification and permissions.

### 7.2. Stable AAD vs. Mutable Data

Avoid placing mutable labels—such as **current classification** or read-time purpose—into AAD if legitimate updates would break decryption of existing records. Instead:

- Bind AAD to **stable identity/field/record/version** contracts.
- Store **AAD format versions** for migrations.
- Evaluate policies and authorization **at runtime** independent of AAD.
- When bound identity/context legitimately changes, **decrypt and re-encrypt under control**, rather than merely editing metadata alongside ciphertext.

### 7.3. Canonical Encoding

AAD components require **deterministic field order and byte encoding**, UTF-8 for text, unambiguous delimiters/lengths, and normalized IDs. Two services differing by whitespace or field order will fail decryption. Never allow free-form user input that creates ambiguous AAD.

## 8. Envelope Format: Every Ciphertext Must Know How to Decrypt

Never store a bare Base64 string relying on current global config to guess which algorithm/key produced it. A **cipher envelope** may include:

~~~json
{
  "formatVersion": 1,
  "algorithm": "AES-256-GCM",
  "keyRef": "kms://illustrative/tenant-dek-7",
  "nonceB64": "BASE64_NONCE_DEMO",
  "ciphertextAndTagB64": "BASE64_CIPHERTEXT_TAG_DEMO",
  "aadFormat": "tenant-record-field-v1"
}
~~~

**BASE64_..._DEMO** strings are undecodable placeholders illustrating schema only. Envelope encryption designs may add **wrappedDEK**, wrapping algorithm, KEK reference, and version; these represent metadata/wrapped keys and must never hold raw DEKs.

### 8.1. Parsing Does Not Mean Trusting

Attackers may tamper with **keyRef, algorithm, nonce, and metadata** in storage. The system must:

1. Restrict algorithms and format versions via approved allowlists.
2. Reject "NONE" algorithms or downgrades from inputs.
3. Verify `keyRef` belongs to the **matching tenant/key domain** and policy.
4. Build expected AAD server-side.
5. Return plaintext only after tag verification and authorization succeed.
6. Bound input sizes and handle errors to prevent resource exhaustion.

### 8.2. Ciphertext Is Not Self-Standardizing

Base64 is **encoding**, not encryption. Binary payloads can pack **nonce + ciphertext + tag**, yet require clear format/versioning for future decryption. Never rely on undocumented ad-hoc byte layouts.

## 9. Key Hierarchy: DEK, KEK, KMS, and HSM

**Envelope encryption** typically involves:

- **DEK (data encryption key):** symmetric key directly encrypting data.
- **KEK (key-encryption key):** key wrapping/unwrapping DEKs under an approved mechanism.
- **KMS:** service governing key permissions, lifecycles, and operations.
- **HSM:** dedicated hardware protecting or executing certain key operations; not every architecture requires standalone HSMs.
- **Wrapped DEK:** encrypted data key storable alongside ciphertext when matching threat models.

~~~mermaid
flowchart TD
    A[App: approved data] --> B[Temporary DEK in trusted zone]
    C[KMS/HSM manages KEK and policy] --> D[Wrap or Unwrap DEK]
    B --> E[AEAD: plaintext + nonce + expected AAD]
    E --> F[Ciphertext + tag + envelope metadata]
    D --> G[Wrapped DEK]
    G --> F
    F --> H[(DB, object store, backup)]
    I[Actor request + purpose + label] --> J[PDP/PEP]
    J -->|ALLOW| K[Unwrap DEK in right domain]
    C --> K
    K --> L[AEAD decrypt + verify tag/AAD]
    H --> L
    L --> M[Needed fields only in response]
    J -->|DENY| N[Do not decrypt or release raw]
~~~

### 9.1. Separate KMS Permissions from DB Permissions

A DB-read-only account sees ciphertext yet **lacks Unwrap/Decrypt permissions**. A KMS-authorized service does not automatically hold query rights to all records. Place **two or more independent permission boundaries** so compromising one credential does not unlock everything.

### 9.2. Key Scopes

| DEK Scope | Advantages | Risks/Trade-Offs |
| --- | --- | --- |
| App-wide shared | Minimal metadata, simple start | Large blast radius, hard rotation |
| Per tenant | Isolates tenants, simplifies policy governance | Does not isolate records within a tenant |
| Per data group/purpose | Aligns with permission groups and lifecycles | Needs careful mapping and migrations |
| Per record/object | Narrower key revocation or disposal | Many DEKs/wrapped DEKs and management cost |
| Per sensitive field | High granularity | Complex indexing, read paths, latency, and lifecycles |

No universal option fits all cases: select based on **sensitivity, record counts, revoke/restore needs, load, threat model, and metadata governance**.

### 9.3. Caching DEKs

Short-lived DEK caching cuts KMS call volume, yet **places extra plaintext key copies in RAM**. Bound TTLs, sizes, isolation, process permissions, compromise handling, rotation, and cache clearing/restarts. Never cache DEKs forever in a singleton and claim full KMS protection.

## 10. Workflow for Writing Encrypted Data

Illustrative design for **recipientPhone**:

1. API accepts the field only when required by task/purpose; reject or strip excess inputs prior to logging.
2. Authenticate actor and verify **write_contact** permission for exact tenant/record.
3. Validate format, length limits, and normalize per business contract.
4. Select valid key domain and DEK per policy; obtain keys via protected KMS/keystores.
5. Generate a **fresh per-key unique nonce** for the operation.
6. Build **stable AAD from record/tenant/field**.
7. AEAD encrypt, obtaining ciphertext and tag; assemble versioned envelope.
8. Write ciphertext/envelope transactionally without storing shadow plaintext.
9. Emit events **without raw contact values** for consumers not needing them.
10. Record audit **metadata** for the action and version; omit plaintext/keys.

~~~text
Client -> authenticated API -> field necessity/validation
       -> policy/key selection -> AEAD encrypt with AAD
       -> ciphertext envelope -> database
       -> event metadata/projection (not raw values)
~~~

### 10.1. Pre-Encryption Leaks Are More Dangerous Than Post-Encryption Bugs

Reverse proxies, request loggers, error handlers, debuggers, tracing, and analytics SDKs can record raw bodies **before encryption code runs**. Application-level encryption cannot hide data already leaked along those paths. Govern the **entire ingress path**.

## 11. Workflow for Reading and Decrypting on Demand

An endpoint needing only status should never decrypt phones and strip them before returning responses. Proper flow:

~~~text
GET /orders/{ref}/status
 -> authorize read_status
 -> query projection (orderRef, status)
 -> return status

GET /orders/{ref}/delivery-contact
 -> authenticate actor, verify tenant/assignment/purpose
 -> authorize read_sensitive_contact
 -> fetch encrypted field envelope for approved record
 -> resolve right keyRef with KMS authorization
 -> reconstruct expected AAD from trusted identifiers
 -> AEAD decrypt and verify tag
 -> return only recipient-allowed output
 -> audit metadata
~~~

### 11.1. Decrypt on Demand

Decrypt **as close to the moment of use as possible**, strictly on needed records. Avoid loading full `CustomerEntity` objects and decrypting every field out of habit when business logic needs only a region code or status.

### 11.2. Decryption Rights Differ from Sharing Rights

An actor authorized for **read_raw_contact** on a screen is not automatically permitted **bulk_export**, **share_external**, or **download_unredacted_document**. File-generating gateways or workers may constitute **new recipients** with separate lifecycles. Never reuse one action's decision for another.

## 12. Java/JCA: AES-GCM Field Encryption Example

The Java code below illustrates **AEAD primitives and data envelopes**, not a complete production service. Deploy only after key management, authorization, metadata, and lifecycles are designed. The Java runtime must support key lengths matching the chosen algorithm.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class FieldAead {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RNG = new SecureRandom();

    public record Envelope(
        int formatVersion,
        String algorithm,
        String keyRef,
        String nonceB64,
        String ciphertextAndTagB64,
        String aadFormat
    ) {}

    public static Envelope encrypt(
            byte[] plaintext,
            SecretKey dek,
            String approvedKeyRef,
            byte[] canonicalAad) throws GeneralSecurityException {

        if (plaintext == null || dek == null || canonicalAad == null)
            throw new IllegalArgumentException("Missing input");

        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce); // policy must bound usage count under same DEK

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, dek,
                    new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(canonicalAad);
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        return new Envelope(
            1, "AES-256-GCM", approvedKeyRef,
            Base64.getEncoder().encodeToString(nonce),
            Base64.getEncoder().encodeToString(ciphertextAndTag),
            "tenant-record-field-v1"
        );
    }

    public static byte[] decrypt(
            Envelope env,
            SecretKey approvedDek,
            byte[] expectedCanonicalAad) throws GeneralSecurityException {

        if (env == null || approvedDek == null ||
            expectedCanonicalAad == null || env.formatVersion() != 1 ||
            !"AES-256-GCM".equals(env.algorithm()) ||
            !"tenant-record-field-v1".equals(env.aadFormat())) {
            throw new GeneralSecurityException("Invalid envelope");
        }

        byte[] nonce = Base64.getDecoder().decode(env.nonceB64());
        byte[] encrypted = Base64.getDecoder()
                .decode(env.ciphertextAndTagB64());

        if (nonce.length != NONCE_BYTES || encrypted.length < TAG_BITS / 8)
            throw new GeneralSecurityException("Invalid AEAD length");

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, approvedDek,
                    new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(expectedCanonicalAad);

        // If ciphertext/tag/AAD/key mismatches, doFinal fails.
        return cipher.doFinal(encrypted);
    }

    private FieldAead() {}
}
~~~

**Mandatory prerequisites before adoption:**

- This code **does not generate/store/manage keys**. DEKs must originate from a controlled key management system; **never hardcode** or put DEKs in source/configs/logs.
- The `AES-256-GCM` label is accurate only when **DEK is 256-bit AES**; live apps must verify key type/length before labeling or encrypting.
- **approvedKeyRef** must come from trusted registries/authorities, never self-declared input.
- 96-bit random nonces carry collision risk rising with per-key usage; **govern usage quotas/lifecycles and concurrency** per approved design.
- Enforce **size limits, Base64 error handling, DoS protection, transactions, and ciphertext envelope parsing** in outer layers.
- Return plaintext as **byte[]** rather than long-lived immutable `String`s where feasible; Java does not guarantee wiping all heap/runtime copies.
- Never use output **after a tag authentication failure**; audit reason codes without printing plaintext/ciphertext/tags/keys.
- Never let DB metadata switch `keyRef` to another tenant or purpose.

### 12.1. Building AAD from Trusted Sources

A helper can build AAD via safe canonical delimiters or length-prefixed formats. Conceptual example:

~~~java
public record CryptoContext(
    String tenantRef, String recordRef, String fieldPath
) {}

public static byte[] aad(CryptoContext ctx) {
    // Illustrative: IDs must be normalized and contain no delimiters.
    // Real systems may use binary length-prefix encoding.
    String encoded = "tenant-record-field-v1|" +
        ctx.tenantRef() + "|" +
        ctx.recordRef() + "|" +
        ctx.fieldPath();
    return encoded.getBytes(StandardCharsets.UTF_8);
}
~~~

Never accept **expected AAD** from clients; services build it from **authenticated tenants, asset records, and permitted field paths**. For records legitimately moved across records/tenants, **decrypt under verified old context → re-encrypt under new context**.

## 13. Spring Boot: Service Boundaries and Pre-Decrypt Authorization

An implementation pattern:

~~~java
// Structural illustration: domain/KMS/PEP dependencies undefined.
public final class ContactReader {
    private final AccessPolicy policy;
    private final EncryptedContactRepository repository;
    private final AuthorizedKeyResolver keys;

    public ContactReader(
            AccessPolicy policy,
            EncryptedContactRepository repository,
            AuthorizedKeyResolver keys) {
        this.policy = policy;
        this.repository = repository;
        this.keys = keys;
    }

    public String readForActiveDelivery(
            AuthenticatedActor actor, String orderRef) throws Exception {
        var resource = repository.requireTrustedOrder(
            actor.tenantRef(), orderRef);

        policy.requireAllowed(
            actor, "read_delivery_contact",
            resource, "active_delivery");

        var envelope = repository.readContactEnvelope(
            actor.tenantRef(), orderRef);

        // KMS/key resolver verifies keyRef, tenant, and workload identity.
        var dek = keys.resolveForApprovedDecrypt(
            envelope.keyRef(), actor.tenantRef(), resource);

        byte[] canonicalAad = AadCodec.forField(
            actor.tenantRef(), orderRef, "delivery.recipientPhone");

        byte[] plaintext = FieldAead.decrypt(
            envelope, dek, canonicalAad);

        // Example returns String per contract; restrict plaintext lifetime
        // and avoid writing to logs, traces, or analytics.
        return new String(plaintext, java.nio.charset.StandardCharsets.UTF_8);
    }
}
~~~

**AccessPolicy, AuthenticatedActor, AuthorizedKeyResolver, and AadCodec** are hypothetical domain interfaces; this sample **does not compile standalone**. It demonstrates the sequence: **verify identity → permission/record/purpose → key policy → AEAD tag/AAD → minimal response**.

### 13.1. Preventing Bypasses via Alternate Paths

A controller may enforce policy while **batch workers, GraphQL resolvers, BI queries, admin consoles, or object downloads** call decrypting repositories directly. Place decryption behind a **shared service boundary** with scoped IAM; audit every consumer, not just web controllers.

### 13.2. Do Not Equate "Decrypt Succeeded" with "Authorized"

If a user calls an internal decrypt API and `doFinal` returns plaintext, that proves only **the key matched**. Authorization is a separate decision over **actor/action/purpose/resource**. Never design "anyone submitting ciphertext gets plaintext back."

## 14. Envelope Encryption with KMS: Controlled Sequence

For a **per-object DEK** model:

~~~text
WRITE
  1. Policy checks purpose and scope.
  2. KMS supplies or helps generate a DEK per approved key domain.
  3. App uses DEK for AEAD encryption with nonce/AAD.
  4. App receives wrapped DEK or KMS wraps DEK with KEK.
  5. Store ciphertext + wrappedDEK + keyRef + format metadata.
  6. Never store raw DEK, never log plaintext.

READ
  1. Actor/session/purpose verified.
  2. Fetch exact object and valid envelope only.
  3. KMS/IAM verifies workload, keyRef, tenant/key domain.
  4. Controlled DEK unwrap.
  5. AEAD decrypt with expected AAD; return permitted fields only.
~~~

### 14.1. Difference Between KMS Wrapping and Holding DEKs

Some KMSs perform direct crypto operations on size-capped payloads; larger objects typically use **app-side DEKs + KMS KEKs**. Never push data keys into loggers, message brokers, or business events. Key material inside app processes is a risk requiring governance.

### 14.2. Key Policies Must Bind Workloads

KMS may not know which end user is reading which record. Thus a **service identity's** KMS call rights must pair with service/PEP policies. Never grant **Decrypt across the whole key ring** to every instance or statistical jobs.

### 14.3. Avoid Encrypting Indefinitely Under One Global Key

Sharing one DEK across all records creates a large blast radius and unmanageable nonce budgets. Envelopes and key domains isolate risk at the cost of added complexity; design by threat model rather than defaulting to extreme per-field keys for every byte.

## 15. AAD and Defending Against Cross-Tenant Data Swapping

Suppose a system stores an encrypted field:

~~~text
tenant=A, order=1, phoneCiphertext=C1
tenant=B, order=2, phoneCiphertext=C2
~~~

If the app decrypts using nonce + key alone, someone with DB write access could copy **C1 into row B**. With a shared key and no context binding, row B would return tenant A's data.

Proper design:

- AAD is built from verified **tenantRef + recordRef + fieldPath + formatVersion**.
- Reading row B sets expected AAD to **B/order2/phone**.
- Swapping A's ciphertext into B fails tag authentication when encrypted with distinct AAD.
- Simultaneously, **row-level authorization** prevents B from requesting A via APIs.
- Per-tenant key domains add extra defense where fitting.

### 15.1. Legitimate Transfers Between Tenants/Records

Never copy raw ciphertext and just change `keyRef` or AAD metadata. Migrations require:

1. Authorization and valid purpose decisions.
2. Source/target validation and tenant ownership checks.
3. Decryption under old expected AAD/keys.
4. Re-encryption with target nonces/keys and AAD.
5. Recording provenance, versions, and legacy copy lifecycles.
6. Verifying recipient permissions without logging plaintext.

## 16. When Plaintext Cannot Be Queried: Search and Indexing

Randomized AEAD intentionally causes **identical plaintext to yield distinct ciphertexts**. That strengthens confidentiality yet breaks standard queries like **WHERE encrypted_phone = ?**.

Options:

| Need | Approach | Risks to Assess |
| --- | --- | --- |
| Fetch by record ID | Index minimal metadata, then decrypt approved fields | IDs/relationships may still be sensitive |
| Filter by non-sensitive category | Keep approved classification/task attributes in separate columns | Metadata leakage |
| Exact match | **Keyed blind index/HMAC** over canonicalized values | Leaks equality, frequency, online oracle guessing |
| Full-text search on sensitive data | Assess whether feature is needed or reducible | Searchable encryption is complex with significant leakage |
| Analytics aggregation | Compute approved outputs inside trusted boundaries or aggregate | Group granularity and re-identification |
| Prefix/range queries | Redesign workflows or use coarse values | Order/frequency leakage from specialized schemes |
| Password checks | Salted password hashing and dedicated KDFs | Never use reversible encryption by default |

### 16.1. Basic Blind Index

Blind indexes can use **HMAC with a dedicated key** over contract-normalized values:

~~~text
normalized = normalizePhone(input)
blindIndex = HMAC(indexKey, tenantRef || fieldPath || normalized)

database:
  phone_ciphertext = AEAD_Encrypt(DEK, normalized, AAD)
  phone_blind_index = blindIndex
~~~

**Never use bare SHA-256** on phone numbers or small domains; dictionary attacks are trivial. HMAC mitigates offline guessing while `indexKey` stays protected, yet **does not hide equality/frequency** within the domain, does not stop API-oracle guessing on its own, and does not enforce query permissions.

### 16.2. Separate Index Keys from Encryption Keys

Index HMAC keys should be **distinct from DEKs**, with dedicated domains and rotation. Rotating index keys may require rebuilding indexes from authorized decrypted data. Never arbitrarily share one key across AES-GCM, HMAC, tokens, and passwords.

### 16.3. Deterministic Encryption Is Not the Default

Deterministic encryption supports equality yet leaks patterns; never select AES-GCM with a **fixed nonce** to match ciphertexts—that is a severe bug. If deterministic/searchable encryption is genuinely required, use **explicitly designed, reviewed schemes** documenting leakage/trade-offs rather than breaking AEAD nonce uniqueness.

## 17. Encryption vs. Tokenization and Masking

**Tokenization** replaces raw values with tokens mapped inside a vault or isolated store. **Encryption** transforms values into key-decryptable ciphertext. **Masking** transforms outputs so recipients see less information.

Example:

~~~text
Approved source:
  phone (plaintext only at required boundary)

Vault / encrypted store:
  phone -> ciphertext (+ encrypted key metadata)

Notification consumer:
  contactRelayRef = CONTACT-DEMO-021

Support dashboard:
  maskedPhone = "***-***-0123"

Assigned shipping:
  rawPhone only if relays cannot work and permissions hold
~~~

### 17.1. Derived Data Can Still Be Personal

Ciphertexts, tokens, reference IDs, and masked values can **link to individuals** via record IDs, mappings, permissions, or auxiliary fields. Never auto-label them Public simply because raw digits are hidden.

### 17.2. Share Less Data Before Needing Decryption

If a service needs only **ageEligible=true** or **documentVerified=true**, producers can verify inside trusted boundaries and return controlled booleans instead of granting decryption keys for identity document photos. Such booleans can still be sensitive and require dedicated policies.

## 18. Encrypting Structured Fields and Unstructured Data

### 18.1. Nested JSON and Fields

A JSON object may hold:

- Personal text fields;
- Free-text notes containing unexpected sensitive info;
- Relational/tenant attributes;
- File references and attachment metadata.

Never assume **encrypting a few known keys** protects all content. Inventory field paths, validate inputs, use classification scanners to assist reviews, and restrict free text. Encrypting whole JSON blobs protects storage yet can force excess decryption just to read one field.

### 18.2. PDFs, Images, and OCR

File pipelines often spawn multiple copies:

~~~text
Raw upload -> thumbnail -> OCR text -> searchable metadata
           -> redacted version -> export PDF
           -> provider cache -> backup
~~~

Each copy has **labels, recipients, decrypt rights, and retention**. Encrypting raw images does not hide plaintext OCR stored in search indexes or embedding stores. PDFs may carry **text layers, annotations, metadata, and embedded files**; redacted copies require true redaction, not just an encrypted display overlay.

### 18.3. Large Objects and Streaming

For large files, avoid loading everything into RAM to encrypt if libraries/architectures support chunking. **Never reuse one AES-GCM nonce/key across chunks** assuming the whole file is safe; use **chunk-specific nonces, integrity, ordering, lengths, and finalization** via a vetted streaming AEAD format and library. Lacking a reviewed format, consider well-governed storage SDK encryption.

## 19. APIs, Message Brokers, and Ciphertext vs. Needed Payloads

An event producer may publish ciphertext instead of raw values to cut broker leaks. However:

- **Every consumer receiving ciphertext** still gets metadata copies and potentially unneeded decrypt permissions.
- Sharing keys across multiple consumers widens the security boundary.
- KeyRefs, recordRefs, and event metadata can leak relationships.
- Replays, DLQs, and topic retention still create data lifecycles.
- Adding encrypted fields to events can trigger **contract drift** despite lacking plaintext.

### 19.1. Tailor Events per Recipient Instead of Sending Full Encrypted Entities

~~~mermaid
flowchart LR
    A[(Encrypted orders and contacts)] --> B[Order Service]
    B --> C[OrderStatusChanged: ref + status]
    B --> D[ShipmentAssigned: scoped contact capability]
    B --> E[DeliverySummary: aggregate]
    C --> F[Notification]
    D --> G[Assigned Shipping]
    E --> H[Analytics]
~~~

Notification needs no address ciphertext. Analytics needs no DEK. Shipping may use contact tokens or decrypt through an approved boundary. **Encryption does not make over-sharing minimal.**

### 19.2. Never Send Raw DEKs in Events

Encrypted envelopes may carry `keyRef`/`wrappedDEK`, yet **never publish raw DEKs** over Kafka, queues, or webhooks. Recipient decryption rights must remain independently governed.

## 20. Plaintext Boundaries: RAM, Logs, APM, and Errors

Application-level encryption protects post-encryption storage, yet plaintext still exists in:

- Request bodies prior to processing;
- Service memory during validation/normalization/decryption;
- Error handlers or exception messages;
- Loggers, APMs, tracing, request replays, and debug dumps;
- Process heap dumps and crash reports;
- Browser responses, client caches, or clipboards;
- Temporary export files;
- SDKs/providers invoked post-decryption;
- Screenshots, PDF previews, or analytics tools.

### 20.1. Minimal Logging

An audit event may store:

~~~json
{
  "eventType": "sensitive_field.decrypt.allowed",
  "actorRef": "USER-DEMO-031",
  "assetRef": "ORDER-DEMO-021",
  "fieldRef": "delivery.recipientPhone",
  "purposeRef": "active_delivery",
  "policyRef": "contact-access-v4",
  "keyDomainRef": "TENANT-DEMO",
  "outcome": "ALLOW"
}
~~~

**Never log plaintext, secret keys, wrapped DEKs, raw tokens, full nonces/ciphertexts, or Authorization headers just for debugging.** Even references can link individuals; audits need dedicated permissions/retention.

### 20.2. Handling Tag Authentication Errors

Return uniform user-facing errors like **ciphertext invalid/unavailable**, avoiding details like "wrong tenant," "wrong key," or "tag mismatch" that enable internal probing. Internally, record limited reason codes without sensitive data. Alert on spikes in tag errors, which signal corruption, migration bugs, or tampering.

### 20.3. Limits of Zeroization

Minimize plaintext/key RAM lifetime, prefer byte arrays at boundaries, and clear buffers after use. However, **Java GC, immutable `String`s, serialization, JIT, heap dumps, and SDKs** can retain copies not deterministically erased by one fill call. Never claim all memory bytes are guaranteed wiped if the runtime offers no such guarantee.

## 21. Key Rotation: Switching KEKs, DEKs, and Data

**Key rotation** replaces keys to manage key age, compromise risk, or policy changes. Distinguish:

| Change | What Does It Do? | Re-Encrypt Plaintext? |
| --- | --- | --- |
| **Rotate KEK / rewrap DEK** | Re-wraps DEK under new KEK/version | Not necessarily needed if DEK remains unchanged |
| **Rotate DEK / re-encrypt data** | Decrypts with old DEK, encrypts with new DEK and fresh nonce | Yes |
| **Change key domain/tenant** | Moves ciphertext to another policy/key domain | Usually needs decrypt/re-encrypt and new AAD |
| **Change AAD format** | Alters encoding/context binding | May need controlled migration |
| **Disable key for decrypt** | Blocks key use in KMS | Can render legacy data unreadable |
| **Retire old key version** | Ends usage of legacy key | Only once all retained ciphertexts are verified |

### 21.1. Safe Rotation Sequence

1. Inventory ciphertexts/envelopes using legacy `keyRef`/versions.
2. Separate **KEK rewraps** from **DEK re-encrypts**.
3. Provision new key versions, apply policies/IAM, and test.
4. For DEK rotation, decrypt under old AAD and re-encrypt with new nonces/AAD/DEKs.
5. Write new envelopes via **atomic updates/version preconditions**.
6. Monitor failed/unreadable records and backup/DR copies.
7. Rebuild blind indexes if index keys also changed.
8. Verify reads/writes, latency, and absence of mixed old/new metadata.
9. Retire/revoke legacy keys only when retention, backups/restores, and migrations allow.
10. Record evidence without logging keys or plaintext.

### 21.2. Do Not Treat KEK Rotation as Fixing a Compromised DEK

If a **DEK was compromised**, rewrapping that same DEK under a new KEK **does not stop the exposed DEK from decrypting old ciphertexts**. Evaluate re-encryption with new DEKs, scope of accessed ciphertexts, legacy keys in backups/caches, and incident response.

### 21.3. Key Rotation Requires a Rollback/Restore Plan

Never delete old keys mid-migration. Track which copies use legacy versions, error recovery, and approved retirement timing. **Encrypted backup ciphertexts lacking decryption keys become unrecoverable backups.**

## 22. Key Compromise Response: When a Key Leaks

Key exposure requires addressing **permissions, data, and copies**:

- Block unauthorized actors/services from calling KMS or accessing key material.
- Revoke/rotate credentials and inspect affected service keys/instances.
- Determine **which DEKs/KEKs were exposed**, scoped by tenant/record/version and timeframe.
- Determine whether ciphertexts were read/exported, including backups, logs, and providers.
- Where needed, **re-encrypt data with new DEKs**, not just rewrapping.
- Temporarily restrict decryption rights to essential tasks under review.
- Audit plaintext that passed through logs, crash dumps, staging, and files.
- Follow incident-response and notification rules per applicable policies/frameworks.
- Check whether legacy copies remain decryptable with the exposed key.
- Document clearly what is VERIFIED vs. unverified.

### 22.1. Never Promise Recovered Security for Already-Copied Ciphertexts

Re-encryption protects **new ciphertexts**, yet **old ciphertexts already exfiltrated** remain decryptable if attackers hold the old DEK. Likewise, if plaintext was read, rotation does not erase memory or downloaded files. Assess impact and apply controls beyond rotation.

## 23. Revoking Decryption Rights vs. Destroying Keys

**Revoking decrypt permission** blocks an actor/workload from calling KMS or decryption paths while **DEKs/KEKs remain intact** for other users or valid retention.

**Destroying key material** can make data unrecoverable under remaining keys, depending on design. This is potentially destructive and requires strict governance.

### 23.1. Revocation Must Cover Multiple Paths

| Path | Check |
| --- | --- |
| Application policy | Does actor still hold `read_raw` on records/fields? |
| KMS IAM/grants | Does workload still hold unwrap/decrypt rights? |
| Cached DEK | Do instances retain prior plaintext keys? |
| Session/JWT | Do old permissions linger in tokens or caches? |
| Async worker | Do jobs revalidate before decrypting? |
| Backup/restore | Could old IAM/key policies resurrect? |
| Exports/clients | Downloaded plaintext files do not self-delete |
| Providers | Do external parties hold own keys or prior plaintext? |

### 23.2. Key Deletion Is Destructive, Not a Shortcut for Revocation

If a key is shared across records or tenants, deleting it to revoke one user breaks decryption for **other people's data**. Narrow key domains and separated permissions are **prerequisites** for accurate revocation and crypto-shredding.

## 24. Crypto-Shredding and the Limits of Key-Based Erasure

**Crypto-shredding / cryptographic erasure** makes encrypted data **undecryptable by removing required keys**, assuming key copies and plaintext copies are properly controlled. Useful when files/backups lack instant partial deletion, yet disabling a key in KMS never proves absolute deletion.

Conditions to verify:

1. Data **exists solely as ciphertext** in target stores, with zero raw shadow copies.
2. Removed keys represent **the sole keys or sufficient set to decrypt**, fully inventoried.
3. No DEKs/KEKs remain in caches, exports, key backups, escrow, devices, or providers for the claimed scope.
4. No valid plaintext remains in logs, search indexes, analytics, PDFs, caches, or other consumers.
5. Key scope matches target assets exactly without breaking unrelated retained data.
6. No conflict with retention exceptions/preservation holds or verified restore needs.
7. Execution evidence exists, acknowledging unobserved copies.

### 24.1. Why Deleting One KEK May Not Suffice

If raw DEKs were stored outside KMS, or unwrapped and cached in RAM/other services, deleting the KEK **cannot stop those DEKs from decrypting ciphertext**. DEKs wrapped under multiple KEKs or retained in backups pose the same issue.

### 24.2. Crypto-Shredding Does Not Erase Delivered Files

Plaintext PDFs, decrypted images, or CSVs downloaded by partners are untouched by source key destruction. Enforce **recipient obligations, copy-level deletion/retention, and practical verification**.

### 24.3. Backups and Immutable Media

Immutable snapshots may hold ciphertext; if matching decryption keys are confirmed gone with evidence, crypto-erasure helps reduce readability, yet claiming "deleted" depends on **regulations, threat models, storage mechanics, and proof scope**. Never make universal legal promises.

## 25. Retention, Deletion, and Encrypted Backups

Encryption does not alter retention principles: **keep data strictly for approved purposes and durations**. Artifacts may persist in:

- Database ciphertexts.
- Wrapped DEKs or key material in KMS/keystores.
- Plaintext in logs, exports, temp files.
- Derived data: indexes, aggregates, OCR, tokens, thumbnails, embeddings.
- Data warehouses and downstream copies.
- Backups, transaction logs, and object versions.
- Staging snapshots or CI artifacts.
- Partner/user downloaded files.

### 25.1. Scoped Deletion Flow

~~~text
1. Verify requester/asset/tenant/field and deletion authority.
2. Compute baseline retention + active exceptions/holds.
3. Locate copies and plaintext instances.
4. Block unnecessary use/sharing mid-processing if needed.
5. Delete or minimize data in active stores per decision.
6. Handle ciphertexts, key material, and indexes within exact scope.
7. Notify/reconcile authorized downstream recipients.
8. Record backup expiry plans and restore reconciliation.
9. Verify read paths no longer serve deleted data.
10. Report targets as VERIFIED, PENDING, or authorized exceptions.
~~~

### 25.2. Restores Can Resurrect Data or Old Permissions

Backups restore legacy ciphertexts and metadata versions; mismatched key registries may fail reads, or reopened old keys may revive disposed data. During restores:

- Restore policy/revocation/deletion manifests and trusted key versions.
- Reapply active corrections/deletions/holds before serving.
- Rebuild indexes/caches without retaining expired raw fields.
- Check ciphertext decryptability against current retention and permissions.
- Hold off opening downloads/BI/analytics until reconciled.

**Never keep old keys forever just to recover expired data**; conversely, never destroy keys erasing preserved evidence.

## 26. Application Encryption in Test Data and Non-Production Environments

Staging, QA, and CI can accidentally hold:

- Production keys copied into configs.
- Production snapshots alongside live ciphertext and valid decrypt grants.
- Raw plaintext samples in test fixtures, screenshots, or CI logs.
- Real customer PDFs/OCR/images copied to reproduce bugs.
- Developer cloud credentials holding production KMS permissions.
- Heap dumps from services that decrypted real data.

### 26.1. Testing Defaults

- Generate **synthetic data** matching production labels and field paths with fake values.
- Use **test keys** and separate KMS/projects/keyrings.
- Block test workloads from accessing production DEKs/KEKs.
- Never hardcode test secrets identical to production keys.
- Test encryption/decryption with valid vectors/fixtures while obeying nonce rules.
- Keep real personal plaintext out of unit tests.
- Restrict access to build artifacts and CI logs.
- Any real-data exception needs approved owners, purposes, minimization, retention, and cleanup.

### 26.2. During Data Migrations

Never let broad-privilege staging environments decrypt and re-encrypt production without security plans. Migration workers require **dedicated identities, scopes, quotas, monitoring, expiring grants, and recovery plans**, keeping neither DEKs nor plaintext once finished.

## 27. Policy-as-Code: Label- and Purpose-Bound Encryption

YAML example is an **educational specification**, not native config for any specific KMS or policy engine.

~~~yaml
policy_id: application_encryption_data_protection
version: 4
taxonomy_ref: company-data-classification-v2

defaults:
  unknown_label: review_required
  unapproved_new_recipient: deny
  raw_personal_field_in_operational_log: forbidden
  decryption_without_task_purpose: deny
  key_reference_from_untrusted_client: reject

data_profiles:
  - id: DELIVERY_CONTACT
    category: personal.contact
    classification: confidential
    collection_purpose: active_delivery
    encryption:
      boundary: before_database_write
      algorithm_profile: AES_256_GCM_AEAD
      key_domain: per_tenant_or_narrower
      aad_format: tenant_record_field_v1
      nonce_strategy_ref: reviewed_unique_nonce_strategy
      tag_bits: 128
    decrypt_authorization:
      action: read_delivery_contact
      require:
        - trusted_actor_identity
        - tenant_match
        - active_shipment_assignment
        - approved_purpose
      default_projection: masked_or_relay_reference
    retention_ref: approved_delivery_contact_lifecycle

  - id: IDENTITY_DOCUMENT
    category: personal.identity_document
    classification: restricted
    encryption:
      boundary: before_object_storage
      key_domain: per_document_or_scoped_key
      aad_format: tenant_document_version_v1
    decrypt_authorization:
      action: read_case_document
      require:
        - case_assignment
        - case_purpose
        - authorized_document_scope
    retention_ref: approved_document_lifecycle

key_governance:
  keys_not_in_source_or_plain_config: true
  separate_kms_and_database_privileges: true
  audit_decrypt_without_plaintext: true
  rotate_keys_with_versioned_envelopes: true
  review_crypto_shredding_scope: true
  restore_requires_reconciliation: true

verification:
  test_tamper_and_wrong_aad: true
  test_cross_tenant: true
  test_missing_key: true
  test_nonce_lifecycle: true
  test_no_raw_in_log_event_export: true
~~~

### 27.1. Policies Must Wire into Enforcement

A policy file does not stop code from calling decrypt. Map it to **PDPs, PIPs, PEPs, KMS IAM, APIs, jobs, object stores, and audits**. Changes to labels, recipients, schemas, or key profiles must trigger reviews and regression tests.

## 28. Orchestration Pseudocode: Encrypt, Authorize, Decrypt

~~~text
function storeSensitiveField(actorToken, recordRef, field, rawInput):
    actor = authenticateFromTrustedSource(actorToken)
    resource = loadAuthorizedResource(recordRef, actor.tenant)
    policy = resolveApprovedFieldPolicy(resource, field)

    if field not necessary for current task/purpose:
        return DENY_COLLECTION

    authorize(actor, write_field, resource, policy)
    normalized = validateAndMinimize(rawInput, policy)

    keyDomain = trustedKeyDomain(resource, policy)
    dek = keyService.getAuthorizedEncryptionKey(keyDomain)
    nonce = nonceService.nextUniqueNonceForKey(dek)
    aad = canonicalAad(resource.tenant, resource.id, field, policy.aadFormat)

    envelope = AEAD.encrypt(dek, nonce, normalized, aad)
    repository.saveVersionedEnvelope(resource.id, field, envelope)
    auditMetadataOnly(actor, field, policy.version)

function readSensitiveField(actorToken, recordRef, field, purpose):
    actor = authenticateFromTrustedSource(actorToken)
    resource = loadAuthorizedResource(recordRef, actor.tenant)
    policy = resolveApprovedFieldPolicy(resource, field)

    authorize(actor, read_field, resource, purpose, policy)

    if only masked or derived answer needed:
        return produceApprovedMinimalAnswerWithoutRawWhenPossible()

    envelope = repository.readVersionedEnvelope(resource.id, field)
    key = keyService.unwrapAuthorizedKey(
        envelope.keyRef, resource.tenant, policy.keyDomain
    )
    aad = canonicalAad(resource.tenant, resource.id, field, envelope.aadFormat)

    plaintext = AEAD.decryptAndVerifyTag(key, envelope, aad)
    output = minimizeForRecipient(plaintext, actor, purpose, policy)
    auditMetadataOnly(actor, field, policy.version)
    return output

# Never log rawInput/plaintext, never trust client-provided AAD/keyRef,
# never release plaintext if authorization or tag verification fails.
~~~

### 28.1. Common Pitfalls

- **Encrypting before assigning `recordRef`:** if AAD requires a stable `recordRef`, assign the **ID before encryption** within proper transactions.
- **Many records sharing one DEK/nonce strategy:** guarantee nonce lifecycles across instances, retries, and restores.
- **Stale tokens/cached policies:** reauthorize at decryption/download time.
- **Skipping tag verification:** loses integrity and plaintext safety.
- **Reading AAD from the envelope:** enables out-of-context ciphertext transplantation.
- **Error leaks:** exception serializers dumping raw data.
- **Adding plaintext search:** breaks source-column protection goals.
- **Label/purpose changes:** do not automatically unlock legacy permissions; keep AAD migrations separate from access policies.
- **Long-lived ciphertext:** still requires retention and copy governance.

## 29. Security and Quality Testing for AEAD

| Test Case | Expected Result |
| --- | --- |
| Valid encrypt–decrypt key/nonce/AAD | Exact plaintext recovered within scope |
| Flip one ciphertext byte | Decryption fails on tag verification |
| Flip one authentication tag byte | Decryption fails |
| Wrong key | Decryption fails; returns no raw data |
| Wrong AAD/`recordRef`/`tenantRef` | Decryption fails or authorization denies |
| Copy Tenant A ciphertext to B | Fails decryption under context B |
| Duplicate nonce under same DEK in controlled test | Mechanism/policy detects or design prevents reuse; never a production pattern |
| Encrypt same plaintext twice | With distinct nonces, ciphertexts differ under randomized AEAD |
| Unknown envelope algorithm | Rejected; zero downgrades |
| Malformed envelope / wrong nonce length | Safely rejected without logging secrets |
| Missing `keyRef`/DEK | Controlled failure; zero plaintext fallback |
| KMS unavailable | Never bypasses decryption policy |
| Actor loses assignment | Never calls decrypt or releases raw data |
| Separate role with `read_status` | Never decrypts phone |
| Stale JWT claim post-revocation | Never opens raw access beyond active policy |
| Cross-tenant object copy | AAD + auth block swapping |
| Valid `recordRef` migration | Re-encrypted with target AAD; never blind-copied |
| KEK rotation | DEKs unwrap validly after rewrap; rollback plan intact |
| DEK rotation | New envelopes/key versions without mixing old/new |
| Old key retired prematurely | Recovery tests catch error before production |
| Blind index matching | Returns records only within tenant/purpose; no open oracle |
| Plaintext shadows in PDF/OCR | Inventory detects and governs copies |
| Event/queue/log/APM errors | Zero plaintext, keys, tokens, or raw files emitted |
| Key cache/heap dump policy | Memory/key material bounded and managed |
| Backup restore | Syncs policies/keys/deletions; serves no expired data |
| Crypto-shredding workflow | Never declared done if out-of-scope DEKs/plaintext remain |
| Provider holds copies | `NOTIFIED`/`ACK`/`APPLIED`/`VERIFIED` states separated |
| Test environments | Zero production keys/PII by default |

### 29.1. Given–When–Then

~~~text
Given:
  - phone field of ORDER-A belongs to tenant A
  - field is AEAD encrypted with AAD tenant=A, record=ORDER-A
When:
  - ciphertext is copied into ORDER-B row belonging to tenant B
  - server builds expected AAD for tenant=B, record=ORDER-B
Then:
  - decrypt must fail authentication or be blocked earlier by policy
  - A's phone value is never returned to B
  - audit logs reason code, never plaintext

Given:
  - staff may view order status, lacking raw contact permission
When:
  - staff calls status API and raw contact API
Then:
  - status returns from projection without decryption
  - raw contact is denied at PEP/KMS boundary
  - zero raw values appear in errors or traces

Given:
  - legacy key version holds many unmigrated ciphertexts
When:
  - key rotation runs
Then:
  - each record is rewrapped or re-encrypted matching rotation type
  - unmigrated records stay readable per current policy
  - old key is never retired prior to full verification
~~~

### 29.2. Never Build "Known-Answer Tests" from Real Personal Data

Use synthetic fixtures and verified test vectors; keep real customer contacts out of CI logs and documentation. A unit test verifying only that ciphertext differs from plaintext **proves neither AEAD use nor absence of alternate leaks**.

## 30. Threat-Focused Code Review Checklist

- **Classification:** Fields/objects carry labels, purposes, and matching key domains.
- **Necessity:** Is collecting and storing the raw field truly necessary?
- **Algorithm:** AEAD from maintained libraries; zero custom AES-CBC/MAC stitching.
- **Key size/type:** Matches algorithm profile; never mislabel AES-256.
- **Nonce:** Per-key uniqueness and volume caps; retries/restores never reuse.
- **AAD:** Canonical, versioned, built from trusted sources, secret-free.
- **Tag:** Checked; never expose plaintext after failure.
- **Envelope:** Complete version/algorithm/keyRef/nonce/ciphertext-tag; safe parsing.
- **KMS:** DB and KMS rights separated; not every workload unwraps every key.
- **Key cache:** Scopes/TTLs and memory risks assessed.
- **AuthZ:** Actor/action/purpose/tenant/record/field verified prior to decryption.
- **Field projection:** Never decrypt and send full objects expecting clients to strip fields.
- **Search:** Zero plaintext shadow columns or bare SHA-256 over guessable IDs.
- **Tokens:** Never log signed URLs/access tokens/secrets on errors.
- **Events:** Subscribers receive needed fields only, even as ciphertext.
- **Files:** OCR/thumbnails/metadata/search indexes and attachment copies governed.
- **Logs:** Gateways, apps, APMs, and audits record zero plaintext, keys, or raw headers/bodies.
- **Rotation:** Rewrap/re-encryption plans, reading old versions, and verification.
- **Revoke:** Distinguish halting decrypt rights from destroying keys and deleting ciphertext.
- **Deletion:** Inventory, retention/holds, and bounded crypto-shredding assessment.
- **Backup:** Old keys/metadata/restored records reconciled.
- **Nonprod:** Synthetic data and test keys isolated from production.
- **Recipients:** Assessed everywhere plaintext appears post-decryption.
- **Evidence:** Tested tampering, wrong AAD/keys, cross-tenant, KMS outages, and key retirement.
- **SLAs:** Realistic limits documented for stale tokens, offline clients, and key caches.

## 31. Observability and Operating Encrypted Systems

Metrics must avoid leaking sensitive content.

| Metric | Meaning | Caveats |
| --- | --- | --- |
| AEAD decryption failures | Tag errors, wrong AAD/keys, data corruption | Never expose details to clients |
| Key unwrap failures | IAM/KMS/key policy or `keyRef` errors | Classify via safe reason codes |
| Time spent in KMS | Decrypt/encrypt latency impact | Never log key material in traces |
| Data encrypted coverage | Are sensitive assets encrypted at the right boundary? | Complete metadata never replaces testing |
| Nonce budget/usage | Encryption volume per key/partition | Plan before hitting thresholds |
| Number of active key versions | Keys in use and not yet retired | Never optimize by deleting old versions |
| Rotation progress | Rewrapped/re-encrypted ciphertext percentage | Test live reads/restores |
| Raw plaintext leakage findings | Logs/exports/search still holding raw values? | Scanners may miss items or false-alarm |
| Unauthorized decrypt requests | Unusual enforcement/actor activity | Do not immediately assume malice |
| Cross-tenant decrypt denials | Detects bad mappings or probing | Review false positives and risks |
| Crypto-shred verification coverage | Which targets genuinely lack keys/plaintext? | Limited across partners/copies |
| Backup restore failures | Missing key versions, AAD mismatches, stale policies | Controlled drills |
| Key material in nonprod | Risk of prod keys copied | Block via IAM and secret scanners |

**Do not optimize for maximizing encrypted field counts.** Encrypting every field while over-retaining, decrypting broadly, logging plaintext, or neglecting copy deletion still fails minimization.

## 32. Case Study: Encrypting Recipient Details for Delivery Logistics

A commerce platform has:

~~~text
orders(
  order_ref, tenant_ref, shipment_state,
  recipient_phone, delivery_address,
  recipient_note, status, created_at
)

delivery_documents(
  document_ref, order_ref, object_ref,
  ocr_text_ref, classified_label
)

shipment_assignments(
  shipment_ref, courier_ref, active
)
~~~

Current issues:

1. Phone, address, and free-text notes are stored plaintext in the database.
2. DB backups and a reporting team SQL reader see raw fields.
3. Notification Service needs only status yet receives full `OrderEntity`.
4. Assigned couriers need contacts yet continue seeing raw details post-delivery.
5. Certain PDFs use storage-side encryption while OCR text in the search index is plaintext.
6. Export API runs `SELECT *` generating CSVs with phones/addresses.
7. Logging interceptor records request bodies; error handlers sometimes print DTOs.
8. Staging uses a production snapshot.
9. Partners download files via signed URLs and may keep local device copies.
10. The platform needs key rotation, expired-data deletion, and backup recovery.

### 32.1. Data Classification and Scope Design

| Asset | Necessity | Protection Design |
| --- | --- | --- |
| `orderRef`/status | Broadly used per business rights | Needs no field encryption itself; still enforce row/purpose scoping |
| `recipientPhone` | Needed only when contacting for delivery | Field AEAD, key domain, record/field AAD, relays/masking |
| `deliveryAddress` | Needed only for assigned delivery task | AEAD, decrypt on demand, row/time bounds |
| `recipientNote` | Free text may carry unexpected sensitive info | Minimize collection, classify, AEAD, restrict recipients |
| Document PDF | Potentially sensitive; lifecycle-bound | Object encryption + ACLs; dedicated DEKs if suitable |
| OCR text | Derived from PDF; potentially equal sensitivity | Encrypt/restrict indexes and purposes independently |
| Notification event | Needs only `orderRef`/status/`notificationRef` | Omit phone ciphertext if unneeded |
| Analytics | Regional counts reporting | Aggregates; zero raw decrypt permissions |
| Support viewer | May need masked details | Server-side masking/projection; separate raw rights |
| Backups | Recovery | Ciphertext + key/version lifecycles, restore reconciliation |
| Test datasets | Format testing and mock data | Synthetic values, test KMS/key domains |

### 32.2. Target Architecture Design

~~~mermaid
flowchart TD
    A[Checkout: workflow-required fields] --> B[Service verifies purpose + actor]
    B --> C[AEAD Encrypt phone/address/note]
    D[KMS: KEK + key policy] --> C
    C --> E[(DB holds cipher envelopes only)]
    E --> F[API status projection]
    F --> G[Notification: status only]
    E --> H[PEP: active shipment assignment]
    H --> I{read_raw approved?}
    I -->|Yes| J[Authorized unwrap + AEAD decrypt]
    I -->|No| K[Do not release raw]
    J --> L[Assigned courier/relay]
    E --> M[Retention + deletion/copy registry]
    M --> N[Backup, log, export, partner review]
~~~

### 32.3. Illustrative Contracts

Delivery workflow request:

~~~json
{
  "orderRef": "ORDER-DEMO-021",
  "recipientContact": "PHONE-DEMO-PLACEHOLDER",
  "deliveryAddress": "ADDRESS-DEMO-PLACEHOLDER"
}
~~~

Field storage envelope:

~~~json
{
  "fieldPath": "delivery.recipientPhone",
  "recordRef": "ORDER-DEMO-021",
  "encryptedValue": {
    "formatVersion": 1,
    "algorithm": "AES-256-GCM",
    "keyRef": "TENANT-DEMO/DEK-V7",
    "nonceB64": "BASE64_NONCE_DEMO",
    "ciphertextAndTagB64": "BASE64_CT_TAG_DEMO",
    "aadFormat": "tenant-record-field-v1"
  }
}
~~~

Notification response/event:

~~~json
{
  "eventType": "OrderStatusChanged",
  "orderRef": "ORDER-DEMO-021",
  "status": "IN_DELIVERY",
  "notificationRef": "NOTIFY-DEMO-021"
}
~~~

**Example payloads hold no real ciphertexts or nonces.** Real encryption must generate nonces and tags via crypto APIs, never writing placeholders to databases.

### 32.4. Upgrade Roadmap

1. Inventory every location holding phones/addresses/notes: DB, views, indexes, caches, logs, events, providers, and exports.
2. Classify fields, verify purposes and necessity, trim unneeded inputs.
3. Choose **field-level AEAD** for contacts and object encryption for documents matching threat models.
4. Establish KMS key domains, IAM, DEK/KEK policies, and owners.
5. Design canonical AAD: `tenantRef + orderRef + fieldPath + formatVersion`.
6. Pick versioned envelope schemas; implement **encrypt before storage** write paths.
7. Enforce field authorization / on-demand decryption for assigned couriers.
8. Trim events and analytics to statuses/aggregates without publishing full encrypted entities.
9. Audit plaintext shadows in DB/indexes/logs/APMs/CSVs/OCR; govern per lifecycle.
10. Migrate legacy records under control without logging plaintext or retaining unneeded plaintext copies.
11. Deploy key rotation, nonce budgets, and legacy restore testing.
12. Set retention, revocation, and deletion policies across sources/copies/key scopes.
13. Isolate keys and synthetic fixtures for staging/CI.
14. Test cross-tenant access, wrong AAD/tags/keys, exports, partners, and backups.
15. Measure coverage and evidence, honestly documenting limits on off-system ciphertexts or downloaded files.

### 32.5. Advanced Challenge: Offline Couriers

Couriers may need addresses without network connectivity. You cannot assume every decrypt calls online KMS. Decide:

- Download **only assigned trips**, never the entire tenant.
- Minimal fields: use drop-off points and relays instead of raw phones where possible.
- Offline keys/payloads need scoped domains, expiry, and device protection.
- Decrypted data may sit in RAM/caches; device encryption does not stop valid users from copying it.
- If a device is lost or assignment revoked, remote wipe may not run immediately.
- Once back online, revalidate assignments and clean up.
- Safety-critical workflows need approved fallback paths without leaving unlimited raw caches.

### 32.6. Acceptance Criteria

- DB/backups contain **valid ciphertexts** for selected fields; no unreviewed shadow plaintext.
- Decryption requires valid **actor, purpose, tenant, record, field, key policy**.
- AAD and tags block record/tenant swapping in tests.
- Keys never hardcoded or placed in configs/source/logs; narrow workload IAM.
- Nonce strategies enforce caps with zero reuse across retries/concurrency/restores.
- Notification and analytics need neither keys nor phone ciphertexts.
- Couriers cannot read raw contacts for completed trips via standard APIs.
- PDFs and OCR text governed across originals, derivatives, and metadata.
- Exports/logs/APMs never leak raw contacts on decryption failures or successes.
- Rotation includes rewrap/re-encryption evidence without breaking retained data.
- Retention/deletion and crypto-shredding include clear conditions and copy accounting.
- Backup restores never re-serve expired data or permissions.
- Tests use synthetic data and keys isolated from production.
- Limitations on downloaded files and partners/offline devices are stated honestly.

### 32.7. Self-Check Questions

1. How does application-level encryption differ from TDE and TLS?
2. Why does encryption not justify keeping dates of birth "for later"?
3. Why does AEAD protect both confidentiality and integrity?
4. What risks does AES-GCM nonce reuse introduce?
5. Which fields belong in AAD, and why must sensitive data stay out?
6. Why must expected AAD be built from trusted server context?
7. Does KMS replace per-record authorization in the application?
8. How does KEK rewrapping differ from re-encrypting with a new DEK?
9. If a DEK leaks, is rewrapping alone enough?
10. Why does UI phone masking fail to guarantee raw values aren't leaked?
11. Do HMAC blind indexes make queries completely leak-free?
12. Why must fixed-nonce AES-GCM never be used to support searching?
13. Does encrypting an original PDF protect OCR text in a search index?
14. When might crypto-shredding fail to satisfy deletion requirements?
15. Why can destroying keys while backups still require recovery cause data loss?
16. Does a successful decrypt call prove the actor is authorized?

## 33. Common Implementation Mistakes

**Mistake 1 — "Enabling TDE provides application-layer encryption."**  
The DB engine still returns plaintext to SQL readers; application-level encryption adds a boundary before the DB when used properly.

**Mistake 2 — "Ciphertext is stored, so we can collect every field."**  
Minimization and purpose must be decided before encryption, not after.

**Mistake 3 — "We use AES-GCM, but with the same nonce across all records."**  
Nonce reuse under the same key can break security severely; never trade nonce safety for easier querying.

**Mistake 4 — "Tags are overhead; drop them to save space."**  
Without tag verification, designed AEAD guarantees vanish.

**Mistake 5 — "AAD is where secret metadata goes."**  
AAD is unencrypted; use stable, non-sensitive context metadata.

**Mistake 6 — "Any `keyRef` stored in the DB can be used to decrypt."**  
Storage `keyRef` values aren't self-authorizing; validate domain/tenant and policy.

**Mistake 7 — "The service holds KMS rights, so any caller can decrypt."**  
Enforce PEPs over actor, action, purpose, row/field, and key access.

**Mistake 8 — "Tokens/masked values are definitely anonymous."**  
Derived data can link to individuals; apply classification and retention.

**Mistake 9 — "Using `SHA-256(phone)` as an index is totally safe."**  
Low-entropy inputs are easily brute-forced; keyed indexes still leak equality and need review.

**Mistake 10 — "Key rotation always just swaps the KEK."**  
If DEKs are exposed or policy demands new DEKs, evaluate data re-encryption.

**Mistake 11 — "Revoking a key deletes all data."**  
DEKs, plaintext, backups, downloaded files, and provider copies may persist.

**Mistake 12 — "Encrypting the original field suffices; OCR/thumbnails need no governance."**  
Derived copies can hold the same sensitive details.

**Mistake 13 — "Decrypted Java `String`s vanish from RAM immediately after use."**  
Runtimes retain copies; minimize lifetimes and protect process/heap dumps.

**Mistake 14 — "Testing successful plaintext decryption is enough."**  
Test tampering, wrong AAD, wrong keys, cross-tenant access, schema/key rotation, logging, restores, and access permissions.

## 34. Application-Level Encryption Implementation Checklist

Before approving designs or deploying to production:

- **Purpose:** Every encrypted field has a concrete necessity and purpose.
- **Scope:** Assets/tenants/records/fields, versions, and recipients defined.
- **Classification:** Categories, labels, lineage, verification sources, and conflicts reviewed.
- **Threat model:** Adversaries and remaining plaintext boundaries understood.
- **Layering:** TLS/TDE/storage encryption treated as distinct layers, not confused with app AEAD.
- **Algorithm:** Vetted library AEAD used; zero custom ciphers/MACs.
- **Keys:** Scoped DEKs/KEKs, never hardcoded, KMS/IAM separated from DB.
- **Nonces:** Per-key uniqueness covering concurrency, retries, and restores.
- **Tags:** Profile-compliant lengths verified before trusting plaintext.
- **AAD:** Expected context built server-side, canonical, and versioned.
- **Envelope:** Complete algorithm/keyRef/nonce/ciphertext-tag; safe parsing.
- **Authorization:** Actor/action/purpose/tenant/row/field verified pre-decrypt.
- **Minimal output:** Return status/relays/masked/aggregates where enough; skip excess decryption.
- **Queries:** Zero plaintext shadow columns; blind indexes have leakage reviews.
- **Files:** PDFs/OCR/thumbnails/search/backups classified and governed.
- **Events:** Never broadcast raw DEKs or ciphertexts of fields consumers don't need.
- **Logs:** Gateways, apps, APMs, and audits record zero plaintext, keys, or tokens.
- **Key caches:** Bounded lifetimes and scopes.
- **Rotation:** Rewrap/re-encryption plans, legacy version reads, and rollback/restores.
- **Compromise:** Procedures covering key leaks and previously copied ciphertexts.
- **Revocation:** Separate halting decrypt rights from destroying keys.
- **Retention:** Deletion by asset/copy/purpose, checking holds and exceptions.
- **Crypto-shred:** Never claim absolute erasure without accounting for keys/plaintext copies.
- **Nonproduction:** Keys/test data isolated from production.
- **Availability:** On KMS errors, never bypass encryption or permissions.
- **Monitoring:** Metrics track AEAD/key errors, coverage, nonce budgets, and rotation.
- **Tests:** Tampering, AAD mismatches, wrong keys, tenant isolation, jobs/exports/logs, and restores.
- **Evidence:** Document proven results alongside items still `PENDING`.

## 35. Summary

**Application-level encryption** protects fields and documents **before storage or crossing boundaries where applications must hide plaintext**. Reliable designs start with **data classification and necessity**, then choose **AEAD, nonces never reused per key, context-binding AAD, versioned envelopes, KMS/DEK/KEK, and actor/purpose/tenant/field decrypt authorization**. It must operate alongside data controls across **UI/APIs, events, search, logs, exports, PDFs/OCR, caches, backups, tests, and recipients**.

The practical workflow is **define purpose and threat model → minimize collected/shared data → pick boundaries and encryption units → provision and protect keys → AEAD encrypt with proper nonces/AAD → store ciphertext envelopes → authorize prior to decryption → return minimal outputs → execute rotation/revocation/retention/deletion across copies → test and audit honestly**.

Sound encryption **never justifies keeping data past purpose, never protects plaintext exposed elsewhere, and never replaces copy accountability**. A system meets the bar only when exact principals, for exact tasks, at exact times can decrypt solely needed data; keys, metadata, and ciphertexts follow governed lifecycles; and protection limits are verified rather than overstated.
