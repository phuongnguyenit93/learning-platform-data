# Storing Key ID Alongside Ciphertext

## 1. Why Must Ciphertext Be Accompanied by a Key ID?

**Storing the key ID alongside ciphertext** is the practice of recording a **managed key identifier or key reference** directly inside the *envelope* (the encrypted data packaging record), so the system knows **which key to retrieve during decryption**, even across key version changes, data migrations, backup restores, or deployment updates.

Crucial point: **a key ID is not key material.** It is merely **routing information that may be public within authorized boundaries**. A string like `billing/prod/invoice-kek` is not 256 bits of an AES key and alone confers no permission to call KMS `Decrypt`. Cryptography still relies on **protected secret material**, algorithms, integrity verification, and authorization.

Imagine an invoice encrypted today with a DEK, and that DEK wrapped under KEK version `v4`. Six months later, a new KEK `v5` is used for new invoices. If the old record saved only ciphertext without storing a **KEK reference/version** or an equivalent self-describing **wrapped DEK**, readers may not know which key opens historical data. Trying keys one by one until "one decrypts" is not a reliable key management strategy.

This lesson sits in the **Envelope encryption** chapter of module `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS`. The module covers the lifecycle from **generation, provisioning, storage, usage, rotation, revocation, and destruction**, connecting symmetric/asymmetric cryptography, digital signatures, **KMS/HSM**, envelope encryption, IAM, and auditing. Storing key IDs/versions alongside ciphertext looks like a data format detail, yet directly affects **rotation, integrity, recoverability, and blast radius during incidents**.

### After This Lesson, You Will Be Able To

1. Distinguish **key ID**, **key version**, **alias**, **key material**, **wrapped DEK**, and provider **key reference**.
2. Design an **encrypted envelope** containing enough fields to decrypt years later.
3. Understand why **key IDs are non-secret**, yet must be **authenticated and bound to data/tenant**.
4. Use AEAD **AAD (Additional Authenticated Data)** to bind key metadata to ciphertext; never trust client-modified metadata.
5. Design a **trusted key registry** and scope `Decrypt/Unwrap` using IAM, purpose, and object-level authorization.
6. Distinguish **application key versions** from **internal versions of managed KMS keys**, avoiding claims that every provider exposes identical APIs.
7. Store metadata and ciphertext in **the same transaction/object** to prevent version skew on writes, backups, or rewraps.
8. Write a **Java 17 two-layer AES-GCM (DEK/KEK)** example with key ID/version, canonical AAD, tampering tests, and key rotation.
9. Plan **rewrap, re-encrypt, restore, destroy**, and respond to key compromise or untrusted metadata.
10. Verify common bugs using a **test matrix and production checklist**.

## 2. The Key Routing Problem When Multiple Versions Coexist

Consider this timeline:

| Time | Action | KEK Wrapping DEK | Stored Data |
| --- | --- | --- | --- |
| January | Create invoice A | `invoice-kek:v1` | Ciphertext A + wrapped DEK A |
| April | Rotate KEK | `invoice-kek:v2` | Old invoices do not automatically re-key |
| May | Create invoice B | `invoice-kek:v2` | Ciphertext B + wrapped DEK B |
| August | Restore January backup | **Still requires v1** if unmigrated | Reader must resolve the right version |
| September | Rewrap DEK A to v2 | `invoice-kek:v2` | Atomically replace wrapped DEK and related metadata |

**The `current` alias may point to v2**, yet that does not automatically rewrap wrapped DEK A. If decrypting invoice A always queries `current`, the system may error out or lose historical readability.

The proper path is typically:

1. Read A's envelope.
2. Retrieve the stored **key reference/version**, or let the provider route via an opaque wrapped-key blob when supported by contract.
3. Verify the key reference belongs to the **trusted key catalog for the tenant/purpose**.
4. Call KMS/HSM or the corresponding key registry under an authenticated identity.
5. Unwrap DEK, then AES-GCM decrypt using the envelope's **nonce/tag and AAD**.
6. Verify data authorization before returning plaintext to the caller.

**Never use "try every key" as a default.** It adds latency, widens oracles, muddies audits, breaks KMS call bounds, and can accept a key of the wrong purpose.

### 2.1. Two Queries to Support

**From ciphertext:** which key, version, format, tenant/object did this use, and is it still readable?

**From key/version:** which ciphertexts, wrapped DEKs, tables, archives, queues, backups, and consumers still depend on that version?

To decide **whether KEK v1 may be destroyed**, knowing v2 is active is insufficient; you need a **dependency inventory** mapping key versions back to historical data.

## 3. Concepts to Keep Separate

| Concept | Example | Secret? | Purpose |
| --- | --- | --- | --- |
| **Key material** | 32 AES key bytes | **Yes** | Executes encryption/decryption operations. |
| **Key ID** | `invoice-kek/prod` | Usually no | Identifies a key object in a registry. |
| **Key version** | `v4` | No | Distinguishes key material generations or application versions. |
| **Key alias** | `invoice-kek/current` | No | Pointer whose target can shift upon rotation. |
| **Provider key reference** | Resource ID or KMS URI/ARN | Usually no | Locates resource within provider/account/region. |
| **DEK** | AES-256 `SecretKey` for invoice A | **Yes** | Encrypts payload. |
| **KEK** | KMS key wrapping DEKs | **Yes** | Protects DEKs at rest. |
| **Wrapped DEK** | Authenticated ciphertext of DEK | Not plaintext secret | Stored beside ciphertext; requires KEK to open. |
| **Nonce/IV** | 12 bytes for AES-GCM | Usually no | Must satisfy uniqueness under the same key. |
| **AEAD tag** | 128-bit authentication tag | No | Detects data/AAD/key mismatch. |
| **AAD/context** | Tenant, object, schema, key metadata | Usually no | Authenticates context during decryption. |
| **`kid` in JWT/JWS** | Header identifying signing key | No | Key-selection hint; **does not prove trust**. |

### 3.1. ID Is a Pointer, Not Proof of Usage Rights

Reading `keyId` does not let an attacker derive the DEK or break AES when key material is properly protected. Still, key IDs can leak **architecture, environment, customer, or data classification**, so avoid exposing them needlessly.

More importantly, **never treat a key ID like a password**:

```text
WRONG:
  Anyone sending a valid keyId is allowed to Decrypt.

RIGHT:
  Authenticated principal
       + business permission for object/tenant
       + key policy/IAM
       + exact key reference approved by trusted registry
       + AEAD/wrapping authentication
  => only then proceed to decrypt.
```

### 3.2. Version Is Not Alias

`invoice-kek/current` is typically a **mutable pointer**. `invoice-kek:v4` is a version **fixed at write time** per the registry/provider contract.

When writing new data, you can resolve `current` to an approved key/version. Then **store the actual identity used**, not the literal `current`, if the format and provider require exact historical versions.

**Important exception:** not every cloud KMS lets applications select or observe individual material versions. A **managed KMS key** can rotate backing material **internally** while keeping the logical key ID constant; the provider's ciphertext blob embeds routing data to pick the right backing material. In that case:

- Store the **logical key reference** and **opaque provider ciphertext/wrapped DEK** per contract.
- Never invent `version=v5` for backing material the provider does not expose.
- If the application rotates **separate key resources** or **app-managed versions**, store the exact app-level key reference/version.
- Retain decrypt capability per storage retention and verify restores before retirement/destruction.

### 3.3. Key ID in the Envelope Is a *Claim*, Not a Trust Root

Records in object storage/DB can be modified by an attacker with write access. The `keyId` from ciphertext is therefore **untrusted input**.

The system may use it only as a **hint to select a key within an approved set**, after verifying tenant, environment, purpose, algorithm, ID format, registry, and IAM. Never let an envelope point to an arbitrary KMS URI, secret path, JWKS URL, or provider account and fetch it automatically.

## 4. What Must an Envelope Contain?

A well-designed envelope holds just enough to **route and verify**, with no plaintext keys:

```json
{
  "formatVersion": 2,
  "contentAlgorithm": "AES-256-GCM",
  "wrappingAlgorithm": "PROVIDER-KMS-WRAP",
  "kekReference": "billing/prod/invoice-kek",
  "kekVersion": "v4",
  "encryptedDek": "<opaque-provider-wrapped-dek>",
  "nonce": "<base64url-96-bit-nonce>",
  "ciphertextAndTag": "<base64url-aes-gcm-output>",
  "aadSchema": "invoice-v2",
  "tenantId": "tenant-01",
  "objectId": "INV-0042"
}
```

Values in `<...>` are placeholders only. This example does not represent any specific cloud KMS format.

**Never store `rawDek`, `rawKek`, private signing keys, HMAC secrets, or keystore passwords inside an envelope.**

### 4.1. Which Fields Are Mandatory vs. Protocol-Dependent?

| Field | Role | Notes |
| --- | --- | --- |
| `formatVersion` | Distinguishes formats and parsers | Do not confuse with **key version**. |
| `contentAlgorithm` | Payload AEAD suite | Allowlist only; never trust arbitrary client-chosen algorithms. |
| `wrappingAlgorithm` | Method encrypting/wrapping DEK | May be self-described by provider blob; never guess. |
| `kekReference` / `keyId` | Routes to KEK or data key | Validate registry/purpose/tenant prior to KMS call. |
| `kekVersion` | App/provider material version | **May be absent** if managed provider exposes only logical key IDs. |
| `encryptedDek` | Wrapped/encrypted raw DEK | Provider-native blob may carry internal key metadata. |
| `wrapNonce` | Nonce when using AEAD directly to wrap DEK | Not required for AES-KW/KWP or opaque provider blobs. |
| `nonce` | Nonce/IV for payload AEAD | Proper length; avoid reuse under same DEK. |
| `ciphertextAndTag` | Payload and authentication tag | Tag may be stored separately or concatenated per versioned format. |
| `aadSchema` | How canonical AAD is built | Must remain compatible across migrations. |
| `tenantId`, `objectId` | Business context | Must match **verified** backend context. |
| `createdAt` or `rotationBatchId` | Traceability, governance | Not necessarily cryptographic; if security depends on them, authenticate them. |

When **encrypting directly with a long-lived data key** without per-record wrapped DEKs, you can store **`dataKeyId + version`** and nonce/tag. With **envelope encryption**, you generally need **KEK reference + wrapped DEK**. Never assume a record must have both a separate DEK ID and KEK ID if the system does not manage DEKs as independent resources.

### 4.2. Store Tag Separately or Concatenated?

AES-GCM produces **ciphertext and authentication tag**. Some libraries return `ciphertext || tag`, others expose a separate tag field. Both are valid if **`formatVersion`** clearly specifies layout, policy-permitted tag length, and the parser checks bounds.

Never blindly slice off the last 16 bytes of ciphertext without verifying algorithm, provider, and tag length.

### 4.3. Should Raw Metadata JSON Be Kept Before and After Encryption?

JSON is merely a **storage representation**. If AAD is computed from raw JSON bytes, true canonical serialization is needed (field order, Unicode, escaping, numbers, whitespace, and nulls). Never assume two semantically identical JSON objects produce the **same byte sequence**.

Simpler and safer is defining a **fixed, versioned, length-prefixed AAD encoding**, parsing metadata via schema, and reconstructing exact bytes per spec—or using a standardized, consistently implemented canonical encoding.

## 5. Flow for Encrypting and Saving Key ID with Ciphertext

```mermaid
sequenceDiagram
    participant W as Invoice writer
    participant R as Trusted key registry
    participant K as KMS/HSM
    participant S as Database/object storage
    W->>R: Resolve active KEK for tenant/purpose
    R-->>W: Approved key resource + version
    W->>K: Create/wrap DEK under approved KEK
    K-->>W: Wrapped DEK + actual provider reference
    W->>W: AES-GCM encrypt payload with fresh DEK/nonce
    W->>W: AAD binds tenant/object/key metadata
    W->>S: Atomic envelope write (ID/version + wrapped DEK + ciphertext)
    S-->>W: Persisted
```

### 5.1. Mandatory Writer Steps

1. **Authorize write** for tenant/object.
2. Obtain **key reference from trusted config/registry**, never accepting arbitrary client key IDs.
3. Verify **purpose, algorithm, key state, region, environment**, and caller permissions.
4. Generate a random DEK via CSPRNG/KMS or an approved key schedule.
5. Call KMS/HSM to wrap the DEK under KEK or equivalent API; receive wrapped DEK/opaque blob.
6. Generate an AES-GCM nonce under a strategy ensuring **non-repetition under the same DEK**.
7. Construct **canonical AAD** with domain separation binding tenant/object/key metadata.
8. AEAD encrypt, obtaining ciphertext/tag; never log raw DEKs, KEKs, or plaintext.
9. Persist **the entire envelope atomically**: key reference, wrapped DEK, nonce, ciphertext/tag, and version/schema.
10. Log **safe metadata** (key ID/version, operation, principal, request ID) per policy.

Never encrypt under v4 while storing metadata claiming v5 because an alias flipped between resolution and persistence. When a provider returns an opaque blob, save the **actual response metadata** per contract rather than guessing.

### 5.2. When Is a New KEK/DEK Created?

A common pattern: each object or batch gets a **fresh DEK**; many DEKs are wrapped under the same **managed KEK**. This narrows blast radius on a single DEK leak and simplifies nonce management.

No single granularity fits all systems. Decide based on **data size, throughput, operation quotas, key lifetimes, rotation, and crypto-erasure needs**.

## 6. Decryption Flow: Key ID Used Only After Trust Checks

```mermaid
sequenceDiagram
    participant C as Authenticated reader
    participant A as API/crypto adapter
    participant D as Storage
    participant R as Trusted key registry
    participant K as KMS/HSM
    C->>A: Read objectId in tenant
    A->>A: Authorize object and tenant
    A->>D: Load encrypted envelope
    D-->>A: Key ID/version, wrapped DEK, nonce, ciphertext
    A->>R: Resolve exact approved historical key reference
    R-->>A: Allowed provider key or deny
    A->>K: Unwrap/Decrypt DEK with context and IAM
    K-->>A: DEK or provider-specific cryptographic result
    A->>A: Reconstruct canonical AAD
    A->>A: AES-GCM decrypt + verify tag
    A-->>C: Authorized plaintext or generic failure
```

**Fail-closed** checkpoints:

- Key ID/version missing from **trusted registry** → reject or trigger controlled recovery workflow.
- Key outside allowed environment/tenant/purpose → reject.
- Key is `Disabled/Destroyed` or barred from historical decryption → reject per policy.
- Invalid `wrapped DEK`, nonce, tag, or AAD → reject; **never return unauthenticated plaintext**.
- Missing IAM/business authorization → reject; **do not bypass** by trying other keys.
- Corrupted data/incomplete metadata → handle via incident/repair workflows; never invent key versions.

### 6.1. Why Not Trust the `tenantId` Inside the Envelope?

An attacker with record write access could alter `tenantId` from A to B. The backend must compare tenant/object **authenticated from the request and domain model** against the envelope. AAD binding detects metadata altered relative to the original ciphertext, yet **AAD does not replace authorization**.

If the server simply pulls tenant from the record and treats it as permission, it creates a **confused deputy** or cross-tenant leak. Permissions must be established from **authenticated caller + resource ownership** prior to unwrapping.

### 6.2. Never Pass Envelope Key IDs Directly to Arbitrary Endpoints

Never let stored data specify:

- Attacker-controlled KMS/secret manager URLs.
- Unallowlisted `kid`/`jku`/`x5u` pointers to download public keys/secrets.
- Accounts/regions/tenants outside the trusted registry.
- A key designated for `jwt-signing` to attempt DEK unwrapping.

Envelope fields are **untrusted data needing validation**, not IAM or network routing commands.

## 7. Binding Key ID/Version with AAD to Prevent Metadata Substitution

During AEAD encryption, **AAD** allows **unencrypted** bytes to be **authenticated** alongside the ciphertext. This fits binding metadata like `keyId`, `keyVersion`, `tenantId`, and `objectId` to the data.

### 7.1. What Happens Without Metadata Binding?

Suppose two tenants use two different KEKs. An attacker modifies the `keyId` or `tenantId` field on a record:

- If the new key ID lacks permission or fails to unwrap the DEK, the operation must fail.
- Yet if the application has **fallbacks, multi-key loops, or skips tenant authorization**, tampered metadata can cause confusion, oracles, misuse, or unintended access paths.
- Even when ciphertext carries a GCM tag, **the tag authenticates only the AAD you actually feed in** and the plaintext/ciphertext under that key. Unless protected metadata is placed in AAD or key-wrapping context, the tag cannot prove that metadata stayed untouched.

The benefit of authenticated metadata: **unauthorized tampering with key ID/version/tenant/object causes verification/decryption to fail** in a sound design, exposing record tampering.

### 7.2. Do Not Throw Everything into AAD Arbitrarily

AAD should include **properties affecting security semantics**, for example:

```text
domain = "invoice-payload/v2"
formatVersion = 2
contentAlgorithm = "AES-256-GCM"
wrappingAlgorithm = "provider-kms-wrap"
kekReference = "billing/prod/invoice-kek"
kekVersion = "v4"
tenantId = "tenant-01"
objectId = "INV-0042"
```

Be explicit about **which AAD includes the KEK key ID/version**:

- **Payload AEAD AAD:** authenticates ciphertext–tenant/object–envelope metadata relationship.
- **Wrapping AEAD AAD or KMS encryption context:** authenticates wrapped DEK–tenant/object–KEK reference relationship per provider capabilities.
- **Key registry/IAM:** checks the key is genuinely approved and the caller is authorized.

If the KEK reference sits in payload AAD, **rewrapping to a new KEK requires updating payload authentication**. You cannot simply swap headers and wrapped DEK without updating the AEAD tag or re-encrypting the payload per the scheme. This is an important architectural trade-off.

### 7.3. Two AAD Options and Rewrap Consequences

| Option | Payload AAD Contains | When Rewrapping DEK |
| --- | --- | --- |
| **A. Bind full envelope header** | Tenant, object, format, **KEK ID/version**, algorithm | Changing KEK ref/version → requires **re-authenticating/re-encrypting payload** so tag matches (or a dedicated authenticated header update mechanism). |
| **B. Separate immutable data context** | Tenant, object, content suite, stable data ID/DEK context; **omits mutable KEK ref** | Can rewrap only the DEK and update **wrapping-authenticated metadata**, leaving payload ciphertext/tag untouched if DEK/payload AAD stay constant. |

**Neither option fits every goal.** If **fast rewrap without decrypting bulk payloads** is required, Option B is typically better, provided you **independently authenticate** KEK reference, key version, wrapped DEK, and its link to data context. Otherwise, an attacker could alter headers undetected until the unwrap step.

In the Java example below, to highlight tight coupling, we implement **Option A**: the same header is authenticated in both wrapping and payload encryption. Thus the example **does not claim to support rewrapping merely by swapping `wrappedDek`**; migration must properly validate and regenerate payload/tag.

### 7.4. AAD Can Be Public, Yet Must Be Canonical

AAD does not need to be secret; it needs **identical bytes on encryption and decryption**. Avoid unseparated concatenation:

```text
"tenant=" + tenant + "|object=" + object
```

if values may contain `|`, Unicode variations, or inconsistent encodings. Better choices: **length-prefix**, versioned binary schemas, or canonical CBOR/JSON per a single specification with cross-language tests.

Never "patch the format" by dropping old AAD to decrypt historical data; explicitly version and support migrations.

## 8. Storing Envelopes So Key ID Never Drifts from Ciphertext

### 8.1. Same Record/Object or Separate Table?

Metadata can live:

1. **Inside the same object/blob** as ciphertext, e.g., JSON/CBOR/binary envelope.
2. **In the same database row:** `key_id`, `key_version`, `wrapped_dek`, `nonce`, `ciphertext`.
3. **In a separate metadata table**, linked via object ID/version using proven transactions or consistency protocols.
4. **In object storage metadata**, if size limits, synchronization, and integrity are guaranteed.

**Recommendation:** treat key ref and encrypted data as **one versioned logical unit**, written/updated **atomically** whenever possible. Never let a metadata table show v5 while the ciphertext table still holds payload/tag under AAD v4.

### 8.2. Records Carry Two Kinds of Versions

Example row:

```sql
CREATE TABLE encrypted_invoices (
    tenant_id          VARCHAR(128) NOT NULL,
    object_id          VARCHAR(128) NOT NULL,
    record_version     BIGINT NOT NULL,
    format_version     INTEGER NOT NULL,
    content_algorithm  VARCHAR(64) NOT NULL,
    kek_reference      VARCHAR(512) NOT NULL,
    kek_version        VARCHAR(128),
    wrapped_dek        BYTEA NOT NULL,
    wrap_nonce         BYTEA,
    data_nonce         BYTEA NOT NULL,
    ciphertext_tag     BYTEA NOT NULL,
    aad_schema         VARCHAR(64) NOT NULL,
    PRIMARY KEY (tenant_id, object_id)
);
```

- `record_version`: optimistic locking/transaction version of business data.
- `format_version`: version of envelope encoder/parser.
- `kek_version`: key version per design.
- `aad_schema`: authenticated context canonicalization version.

**Never collapse all four into a single ambiguous `version` column.**

### 8.3. Transactions and Optimistic Concurrency

When rewrapping or upgrading format:

```sql
UPDATE encrypted_invoices
SET kek_reference = :new_kek_ref,
    kek_version = :new_kek_version,
    wrapped_dek = :new_wrapped_dek,
    wrap_nonce = :new_wrap_nonce,
    ciphertext_tag = :new_ciphertext_and_tag,
    record_version = record_version + 1
WHERE tenant_id = :tenant_id
  AND object_id = :object_id
  AND record_version = :expected_record_version;
```

This is **illustrative SQL** for Option A from Section 7 (requiring payload authentication updates when AAD includes KEK reference). **Payload ciphertext/tag must be properly regenerated** prior to the update. To avoid reading/re-encrypting bulk payloads, use Option B AAD with an independent authenticated wrap context and matching schema/transactions.

**Never update `kek_version` first and update wrapped DEK in a separate transaction;** a mid-flight failure creates an undecryptable record.

### 8.4. Parsers and Encoding

When reading envelopes from untrusted storage:

- Verify **`formatVersion` is supported** and reject unknown critical fields.
- Bound string ID, array, ciphertext, and wrapped DEK sizes before allocating memory or calling APIs.
- Validate Base64url/canonical form where applicable; never assume any decodable string is valid.
- Never let parsers allocate arbitrary memory from attacker-supplied length fields.
- Verify AEAD nonce/tag lengths and **exact algorithm allowlists**.
- Never auto-run migrations on records that have not passed authorization/integrity checks.
- Never log full untrusted payloads or plaintext on error.

## 9. Java 17 Example: Two-Layer AES-GCM with Key ID/Version and AAD

The example below runs standalone on **Java 17+** with an AES-256-GCM provider. It intentionally avoids calling a real cloud KMS, instead simulating a **trusted key registry**: the application records `keyId` and `keyVersion` in the envelope, generates a fresh DEK with `KeyGenerator`, encrypts the DEK with a **KEK version**, and uses the DEK for the payload.

**This is an educational demo:** KEKs reside in process memory for illustration. **Production should replace the local registry with a managed KMS/HSM/secret-manager strategy**, using provider-supported wrapping APIs/suites rather than exporting raw KEKs into the application.

### 9.1. Source: `KeyIdWithCiphertextDemo.java`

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
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class KeyIdWithCiphertextDemo {
    static final SecureRandom RNG = new SecureRandom();
    static final String CONTENT_ALG = "AES-256-GCM";
    static final String WRAP_ALG = "AES-256-GCM-DEK-WRAP-DEMO";
    static final int NONCE_BYTES = 12;
    static final int GCM_TAG_BITS = 128;
    static final int VERSION = 1;
    static final String KEK_ID = "billing/prod/invoice-kek";

    // Composite identity: avoids ambiguous string concatenation.
    record KeyRef(String id, String version) {}

    record Header(
        int formatVersion,
        String kekId,
        String kekVersion,
        String contentAlgorithm,
        String wrappingAlgorithm,
        String tenantId,
        String objectId
    ) {}

    record Envelope(
        Header header,
        byte[] wrapNonce,
        byte[] wrappedDek,
        byte[] dataNonce,
        byte[] ciphertextAndTag
    ) {}

    static final class TrustedKeyRegistry {
        private final Map<KeyRef, SecretKey> keys = new HashMap<>();

        void add(KeyRef ref, SecretKey kek) {
            keys.put(ref, kek);
        }

        SecretKey requireApproved(KeyRef ref)
                throws GeneralSecurityException {
            SecretKey key = keys.get(ref);
            if (key == null) {
                throw new GeneralSecurityException(
                    "Exact key reference is not approved/available"
                );
            }
            return key;
        }
    }

    static SecretKey newAes256Key() throws GeneralSecurityException {
        KeyGenerator gen = KeyGenerator.getInstance("AES");
        gen.init(256, RNG);
        return gen.generateKey();
    }

    static byte[] newNonce() {
        byte[] iv = new byte[NONCE_BYTES];
        RNG.nextBytes(iv);
        return iv;
    }

    // Canonical length-prefix encoding, independent of JSON key order.
    static void field(DataOutputStream out, String value)
            throws IOException {
        byte[] utf8 = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(utf8.length);
        out.write(utf8);
    }

    static byte[] aad(String domain, Header header)
            throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            field(out, domain);
            out.writeInt(header.formatVersion());
            field(out, header.contentAlgorithm());
            field(out, header.wrappingAlgorithm());
            field(out, header.kekId());
            field(out, header.kekVersion());
            field(out, header.tenantId());
            field(out, header.objectId());
        }
        return buffer.toByteArray();
    }

    static byte[] aesGcmEncrypt(
        SecretKey key, byte[] nonce, byte[] plaintext, byte[] aad
    ) throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
            new GCMParameterSpec(GCM_TAG_BITS, nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(plaintext);
    }

    static byte[] aesGcmDecrypt(
        SecretKey key, byte[] nonce, byte[] ciphertext, byte[] aad
    ) throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
            new GCMParameterSpec(GCM_TAG_BITS, nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(ciphertext);
    }

    static Envelope encrypt(
        TrustedKeyRegistry registry,
        KeyRef selectedKek,
        String tenantId,
        String objectId,
        byte[] plaintext
    ) throws Exception {
        // Production: selectedKek must be approved by trusted registry/IAM,
        // never taken from untrusted user input.
        SecretKey kek = registry.requireApproved(selectedKek);
        Header header = new Header(
            VERSION, selectedKek.id(), selectedKek.version(),
            CONTENT_ALG, WRAP_ALG, tenantId, objectId
        );

        SecretKey dek = newAes256Key();
        byte[] rawDek = dek.getEncoded();
        if (rawDek == null || rawDek.length != 32) {
            throw new GeneralSecurityException("DEK not exportable in demo");
        }

        try {
            // Two distinct keys: KEK for wrapped DEK, DEK for payload.
            byte[] wrapNonce = newNonce();
            byte[] wrappedDek = aesGcmEncrypt(
                kek, wrapNonce, rawDek, aad("dek-wrap/v1", header)
            );

            byte[] dataNonce = newNonce();
            byte[] dataCiphertext = aesGcmEncrypt(
                dek, dataNonce, plaintext, aad("payload/v1", header)
            );

            return new Envelope(
                header, wrapNonce, wrappedDek,
                dataNonce, dataCiphertext
            );
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    static byte[] decrypt(
        TrustedKeyRegistry registry,
        Envelope envelope,
        String expectedTenantId,
        String expectedObjectId
    ) throws Exception {
        Header header = envelope.header();

        // Reject arbitrary algorithms/formats/keys from DB.
        if (header.formatVersion() != VERSION
                || !CONTENT_ALG.equals(header.contentAlgorithm())
                || !WRAP_ALG.equals(header.wrappingAlgorithm())
                || !KEK_ID.equals(header.kekId())) {
            throw new GeneralSecurityException(
                "Unsupported or untrusted envelope header"
            );
        }

        // expectedTenant/Object must come from authenticated domain data.
        if (!Objects.equals(expectedTenantId, header.tenantId())
                || !Objects.equals(expectedObjectId, header.objectId())) {
            throw new GeneralSecurityException(
                "Authenticated object context mismatch"
            );
        }

        if (envelope.wrapNonce().length != NONCE_BYTES
                || envelope.dataNonce().length != NONCE_BYTES
                || envelope.wrappedDek().length < 16
                || envelope.ciphertextAndTag().length < 16) {
            throw new GeneralSecurityException("Invalid envelope lengths");
        }

        KeyRef exactRef = new KeyRef(
            header.kekId(), header.kekVersion()
        );
        SecretKey kek = registry.requireApproved(exactRef);

        byte[] rawDek = aesGcmDecrypt(
            kek, envelope.wrapNonce(), envelope.wrappedDek(),
            aad("dek-wrap/v1", header)
        );
        try {
            if (rawDek.length != 32) {
                throw new GeneralSecurityException(
                    "Unwrapped DEK has invalid size"
                );
            }
            SecretKey dek = new SecretKeySpec(rawDek, "AES");
            return aesGcmDecrypt(
                dek, envelope.dataNonce(),
                envelope.ciphertextAndTag(),
                aad("payload/v1", header)
            );
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        TrustedKeyRegistry registry = new TrustedKeyRegistry();
        registry.add(new KeyRef(KEK_ID, "v1"), newAes256Key());
        registry.add(new KeyRef(KEK_ID, "v2"), newAes256Key());

        // Rotation: writer uses v2; reader can still support v1.
        KeyRef active = new KeyRef(KEK_ID, "v2");
        byte[] plaintext = "invoice=INV-42;amount=1000"
            .getBytes(StandardCharsets.UTF_8);

        Envelope stored = encrypt(
            registry, active, "tenant-01", "INV-42", plaintext
        );
        byte[] result = decrypt(
            registry, stored, "tenant-01", "INV-42"
        );

        System.out.println("Stored KEK ID: "
            + stored.header().kekId());
        System.out.println("Stored version: "
            + stored.header().kekVersion());
        System.out.println("Decrypt matches: "
            + MessageDigest.isEqual(plaintext, result));

        // Swap version from v2 to v1 -> unwrap tag fails.
        Header changedHeader = new Header(
            VERSION, KEK_ID, "v1", CONTENT_ALG, WRAP_ALG,
            "tenant-01", "INV-42"
        );
        Envelope altered = new Envelope(
            changedHeader, stored.wrapNonce(), stored.wrappedDek(),
            stored.dataNonce(), stored.ciphertextAndTag()
        );
        boolean wrongVersionRejected = false;
        try {
            decrypt(registry, altered, "tenant-01", "INV-42");
        } catch (AEADBadTagException expected) {
            wrongVersionRejected = true;
        }
        System.out.println("Wrong version rejected: "
            + wrongVersionRejected);

        // Swap object context from INV-42 to INV-99 -> fail closed.
        boolean wrongObjectRejected = false;
        try {
            decrypt(registry, stored, "tenant-01", "INV-99");
        } catch (GeneralSecurityException expected) {
            wrongObjectRejected = true;
        }
        System.out.println("Wrong object rejected: "
            + wrongObjectRejected);

        // Intentionally tamper with payload ciphertext -> AEAD tag mismatch.
        byte[] tampered = stored.ciphertextAndTag().clone();
        tampered[0] ^= 1;
        boolean tamperRejected = false;
        try {
            decrypt(
                registry,
                new Envelope(stored.header(), stored.wrapNonce(),
                    stored.wrappedDek(), stored.dataNonce(), tampered),
                "tenant-01", "INV-42"
            );
        } catch (AEADBadTagException expected) {
            tamperRejected = true;
        }
        System.out.println("Tampered payload rejected: "
            + tamperRejected);

        Arrays.fill(plaintext, (byte) 0);
        Arrays.fill(result, (byte) 0);
        Arrays.fill(tampered, (byte) 0);
    }
}
```

Run from terminal with Java 17+:

```bash
javac KeyIdWithCiphertextDemo.java
java KeyIdWithCiphertextDemo
```

Expected output:

```text
Stored KEK ID: billing/prod/invoice-kek
Stored version: v2
Decrypt matches: true
Wrong version rejected: true
Wrong object rejected: true
Tampered payload rejected: true
```

### 9.2. What the Demo Demonstrates

- **A registry/key ring** holds two KEK versions. New data uses v2; old data can still rely on v1.
- **Header** stores KEK ID, exact version, algorithms, tenant, and object.
- **Two distinct AEAD layers:** KEK encrypts DEK; DEK encrypts payload. Separate nonces are allocated per operation per key.
- **Canonical length-prefixed AAD with domain separation** between `dek-wrap/v1` and `payload/v1`.
- **Tampered version** is rejected even though the registry holds a key named v1.
- **Caller object context** must match the envelope; mismatches fail closed.
- **Invalid tags** yield no plaintext; code never loops over all KEKs.
- No raw KEK/DEK logged, no hardcoded secret keys.

### 9.3. Demo Limitations and Steps to Productionize

1. **No real KMS/HSM:** KEKs sit in Java memory. Use cloud/provider APIs to protect large-impact KEKs, key policies, and audits.
2. **No real serialization/persistence:** the `Envelope` record represents fields to persist. Production needs bounded schemas, canonical encoding, and atomic writes.
3. **No object authorization:** `expectedTenantId` and `expectedObjectId` must come from authenticated caller, resource ownership, and policy—never arbitrary client inputs.
4. **No defensive copies on record arrays:** `byte[]` fields are mutable; production DTOs/parsers must copy/validate and prevent aliasing/TOCTOU.
5. **Random 96-bit GCM nonces:** must obey usage bounds, multi-instance uniqueness, and key rotation; never claim collisions are impossible.
6. **Raw DEK bytes:** `getEncoded()` and `SecretKeySpec` are for local in-process wrapping demos only; KMS SDKs/`KeyHandle`s have different contracts—avoid exporting material needlessly.
7. **Two-layer AES-GCM demo:** production may choose **AES-KW/KWP or KMS-native wrapping** rather than rolling custom wrappers. Follow strict nonce/AAD rules if wrapping with AEAD.
8. **Hardcoded KEK ID in the demo is only a public reference**, not a KEK secret; production reads from governed registries/configs.
9. **No retention/rotation migration:** updating the KEK header in this specific design alters payload AAD, requiring payload re-authentication/re-encryption rather than just swapping wrapped DEK.
10. **No metrics, quotas, retries, or DR:** mandatory additions per SLA, provider semantics, and threat model.
11. **No absolute zeroization:** `Arrays.fill` limits a few arrays' lifetimes, without guaranteeing all key material copies vanish from JVM/providers.
12. **Do not expose granular crypto error distinctions to clients:** detailed messages belong in internal audits, while external responses prevent key enumeration and oracles.

## 10. Key ID and Key Version During Rotation

Rotation typically spans two distinct periods:

- **Originator use:** key/version permitted to create new ciphertexts, wrapped DEKs, or signatures.
- **Recipient use:** key/version still permitted to decrypt/unwrap/verify historical data per retention.

```mermaid
flowchart LR
    K1["KEK v1 (legacy)"] --> A["Invoice A / wrapped DEK v1"]
    K2["KEK v2 (active)"] --> B["Invoice B / wrapped DEK v2"]
    K1 -.-> R["Reader knows historical version"]
    K2 -.-> R
    I["Key ID + version in envelope"] --> R
    R --> D["Authorized decrypt/verify"]
```

### 10.1. Cutover Plan

1. **Create a new KEK** or configure managed rotation per provider.
2. **Provision permissions/registry:** writers get access to the new active key; readers keep policy-compliant legacy decryption paths.
3. **Create new envelopes:** persist actual reference/version and data/wrap context.
4. **Monitor logs:** confirm no new `Wrap` calls occur under keys retired from new use.
5. **Migrate historical data if needed:** rewrap or re-encrypt per your AAD scheme and key hierarchy.
6. **Test restoring backups:** verify data saved with old metadata remains readable.
7. **Shrink legacy permissions:** revoke unnecessary grants once dependencies clear.
8. **Destroy only** once all required data and copies/backups satisfy the destruction policy.

### 10.2. Provider Internal Versions vs. App Versions

Some managed KMSs keep multiple backing key materials inside one logical key resource. Provider ciphertexts can identify older generations **without exposing a `keyVersion` like `v1/v2`** to the app.

Never lose data by inventing a synthetic version field and using it in place of provider logic. Distinguish:

- **Logical KMS resource ID**, which can stay constant across managed rotations.
- **Application key set version**, e.g., when creating a new KMS resource.
- **Internal key-material generation**, which may be known only to the provider.
- **Envelope format version**, governing parser/encoding only.
- **Data record version**, used for optimistic concurrency.

Operational docs must clearly specify what each version means.

### 10.3. Where Is the `current` Alias Used?

- **Encrypt new:** may use a policy-approved trusted alias/current pointer.
- **Decrypt historical:** use exact references/compatible opaque provider blobs; never default to `current`.
- **Audit:** record resolved key resource/operation ID when returned by the provider; an alias alone does not prove which material generation ran.
- **Recovery:** after migration/alias repointing, retain a path to resolve old documents.

## 11. Rewrap and Re-Encrypt When Metadata Is Authenticated

A common design mistake: "since the DEK doesn't change, just swap `keyId` and `wrappedDek` in the DB."

That holds **only when key wrapping and payload authentication allow it**; if payload AAD includes the old KEK ID/version, the existing tag becomes **invalid** after changing the header.

### 11.1. Rewrap Workflow Under Option A (Full Header AAD)

```mermaid
flowchart TD
    A["Load old envelope"] --> B["Authorize + validate + old Unwrap"]
    B --> C["AEAD decrypt old payload + verify tag"]
    C --> D["Select new approved KEK/version"]
    D --> E["Wrap existing DEK under new KEK"]
    E --> F["Build new header/AAD"]
    F --> G["AEAD re-encrypt payload with fresh nonce"]
    G --> H["Atomic write new wrapped DEK + metadata + payload/tag"]
    H --> I["Readback + restore verification + audit"]
```

You may keep the same DEK if uncompromised and allowed by policy; **if re-encrypting the payload under the same DEK, you must use a fresh nonce**. Never take old ciphertext and try to compute a "new tag" via an operation unsupported by the API/protocol.

### 11.2. Fast Rewrap Under Option B (Stable Payload AAD)

If payload AAD **does not depend on mutable KEK metadata**, you can:

- Keep the DEK and ciphertext/tag unchanged.
- Open the old wrapped DEK with the approved old KEK.
- Re-wrap the DEK under the new KEK.
- Update **wrapping AAD/context** containing stable data ID/tenant and new key metadata.
- Atomically persist the new wrapped DEK and authenticated wrapping header.

Design carefully so **attackers cannot swap wrapped DEKs between two objects/tenants**. Permission- and integrity-sensitive metadata must be authenticated by the wrapping layer and/or an authenticated manifest.

### 11.3. When Must You Re-Encrypt with a New DEK?

- The old DEK leaked or had low entropy.
- The old algorithm/nonce strategy no longer satisfies policy.
- Key granularity or crypto policy needs to change.
- Risk from overusing the old DEK makes retaining it unsafe.

**KEK rewrap does not make a leaked DEK secret again.** If an attacker already holds the raw DEK/ciphertext, they can still decrypt collected old ciphertexts.

### 11.4. Changing Metadata Can Require Payload Migration

If a record's `tenantId` or `objectId` changes while those values are inside payload AAD, simply updating DB columns breaks decryption. Depending on policy, decrypt/verify and re-encrypt with the new AAD, or design stable immutable object IDs to avoid needless migrations.

## 12. KMS/HSM Integration: Do Not Rely on an Imaginary Universal Format

### 12.1. Provider-Native Ciphertext May Embed the Key Reference

Some KMSs return **encrypted data keys** as opaque ciphertext blobs in which the provider embedded metadata identifying key resource/generation on decrypt. Then you can:

- Store the **opaque blob** returned by KMS intact.
- Store a **logical key reference** for auditing, policy enforcement, and DR/migration where useful.
- Avoid manually parsing/editing blob contents outside official APIs.
- Check provider docs on whether `keyId` must be passed on decrypt and which encryption context is required.

**Do not assume every KMS lets you pick `v3` directly or read internal key-material versions.** With automatic KMS rotation, the logical key ID may stay unchanged.

### 12.2. Provider-Enforced Encryption Context

Some KMS services support **encryption context/AAD** to bind tenant/object/purpose. When used:

- Build context from **authenticated domain data**, never raw client metadata.
- Preserve/reconstruct full context for decryption.
- Standardize types/encodings, avoiding whitespace, Unicode, and case mismatches.
- Never place unnecessary secrets/PII into context/logs; contexts may appear in audit logs.
- Verify the provider enforces context for the **exact operation/key type**.

Encryption context is an added layer, **never replacing IAM and data authorization**.

### 12.3. BYOK/Imported Material

If a KEK is generated externally and imported, the original may live in another HSM or backup. Storing key ID/provider reference in the envelope does not mean **every copy of the key material** is controlled. Inventory must track source/custody and scope of each copy.

Destroying an imported key in one KMS does not automatically delete raw material still residing in the source system.

### 12.4. KMS Key Policy and Crypto Brokers

If business services call through a `crypto-broker`, KMS audits may see only the broker's principal. Maintain end-to-end attribution:

```text
Authenticated caller
    -> broker policy (tenant/object/purpose)
    -> KMS principal + exact key resource
    -> provider operation ID
    -> audit correlation ID
```

Never trust an unauthenticated `X-Service-Name` header to decide who may choose a key ID.

## 13. Key ID/Metadata Security: Not Secret, Yet Not Harmless

### 13.1. Metadata Disclosure

A key ID like `finance/acquirer-xyz/prod/top-secret-accounts` reveals customers, environments, or business classification. Even if insufficient to decrypt, publishing it helps attackers map your system.

Best practices:

- Choose opaque IDs or names minimal enough for operations.
- Avoid putting sensitive account/project/region identifiers into public URLs needlessly.
- Restrict access to ciphertext inventories, key registries, and audit metadata.
- Avoid security-through-obscurity: a secret-looking key ID **never replaces** IAM.

### 13.2. Metadata Integrity and Availability

An attacker able to alter metadata might not decrypt data, yet can:

- Force requests toward non-existent keys → causing **DoS**.
- Trigger excessive KMS lookups → quota/cost exhaustion.
- Redirect records to old versions, generating log noise/incidents.
- Break recoverability by wiping key ID fields.
- Trigger a **confused deputy** if the app picks the wrong key/tenant.

Mitigations: authenticated metadata, trusted registries, parser bounds, access control, rate limits, and auditing—never rely on the AEAD tag alone.

### 13.3. Key IDs Enable Routing, Not Enumeration

Do not return errors to clients like:

```text
Key billing/prod/customer-123/v4 exists but you cannot Decrypt it.
```

unless truly warranted. Return generic errors externally while recording error codes, request IDs, and authorized key references internally. Avoid turning decrypt APIs into **key existence oracles**.

## 14. Multi-Tenant: Key IDs Must Bind to Authenticated Tenant/Object

### 14.1. Key-Per-Tenant vs. Shared KEK

Both models exist:

| Model | Advantages | Risks / Conditions |
| --- | --- | --- |
| **Dedicated KEK per tenant** | Easy blast-radius and permission scoping | Managing many keys, quotas/cost, lifecycle |
| **Shared KEK with domain/context** | Fewer key resources, simpler operations | Wider blast radius; mandates object-level auth and context binding |
| **Dedicated DEK per object** | Isolates ciphertexts on DEK exposure | More wrapped DEKs and operations/audits |
| **Dedicated DEK per batch/partition** | Balances performance and complexity | Key exposure affects multiple records in batch |

No single multi-tenant design is universally mandated. What matters is that registry and IAM enforce **real permissions**, not just naming conventions.

### 14.2. Multi-Tenant Verification Flow

1. Read caller identity from the authentication layer.
2. Determine authorized tenant and verify object ownership in DB/domain.
3. Load the envelope for the **exact object**.
4. Match `tenantId/objectId` against verified context.
5. Look up `keyId/version` in the **tenant/purpose trusted mapping**.
6. Call KMS/HSM per IAM and proper encryption context.
7. Verify AEAD tag and return only authenticated plaintext.

If an API takes `tenant=foo` from a query parameter and uses it to select keys without authorization, an attacker can steer a broadly privileged crypto gateway onto data they do not own.

## 15. Key ID in Ciphertext vs. Digital Signature `kid`: Similar Yet Different

In **JWS/JWT**, the `kid` header helps a verifier select a public verification key; in envelope encryption, `keyId` helps a reader select a KEK/data key. **Both are key-selection hints**, never sufficient proof to accept data.

| Topic | Envelope Encryption | JWT/JWS Verification |
| --- | --- | --- |
| **Key selected** | KEK or data key to unwrap/decrypt | Public verification key to check signature |
| **Data beside payload** | Key ID/version, wrapped DEK, nonce, tag | `kid`, `alg` headers and signature |
| **Trust anchor** | Trusted key registry + IAM/context | Trusted issuer/JWKS/PKI, allowed algorithms |
| **Verification point** | AEAD tag + wrapping auth + business authorization | Signature verification + issuer/audience/expiry/claims policy |
| **Common mistake** | Picking any KMS key from untrusted header | Trusting arbitrary `kid`/`jku` or accepting disallowed `alg` |

**Never equate JWT `kid` 1:1 with KEK versions.** A public key may be distributed via JWKS, whereas KEK material stays private and usable only through KMS. Even a mathematically valid signature does not automatically make claims acceptable.

### 15.1. When a Private Signing Key Is Compromised

Destroying a private signing key at the issuer **does not invalidate already-issued signatures**: verifiers may still trust the old public key. Manage key IDs, JWKS caches, issuer trust/revocation, and token expiry properly.

### 15.2. HMAC Key IDs Also Require Management

With HMAC, a key ID sent with a message/MAC helps verifiers pick the right shared secret version. Yet anyone holding the raw HMAC secret can **forge tags**, not just verify them. If separating `GenerateMac` and `VerifyMac` via KMS/HSM, verify the provider/IAM genuinely enforces that split.

## 16. Backup/DR: Key IDs Aid Restore, Never Replace Key Material

A complete backup for encrypted records needs:

- Ciphertext and authentication tag.
- Wrapped DEK or provider-native encrypted data key blob.
- Nonce/IV, AAD schema/context, and metadata format.
- **Key ID/version** when format/registry needs it to locate material.
- Access to the KEK/legacy key per policy or an **approved recovery path**.
- Authorization and auditing for the restore workload.

```mermaid
flowchart TD
    B["Backup snapshot with ciphertext + envelope"] --> P["Restore parser reads format/key ref"]
    P --> R["Trusted registry / region mapping"]
    R --> K["KMS/HSM with valid old key material"]
    K --> D["Unwrap DEK"]
    D --> A["AEAD decrypt/verify"]
    A --> C["Restore data + business integrity check"]
    X["Key version Destroyed"] -.-> F["No decrypt path if unmigrated"]
    P -.-> F
```

### 16.1. Questions to Ask Before Destroying a Key Version

- Are any **live** records or archives still under this version?
- Which cold/offline backups must still be retained and read?
- Do infrequent jobs, retry queues, or partners still hold old ciphertexts?
- Is there proof of **successful rewrap/re-encrypt**, not just "alias rotated"?
- Do restore drills with the post-destruction key ring pass?
- Are imported/exported key copies accounted for in inventory?
- Have legal holds and data retention cleared?

**Never destroy a version merely because zero KMS usage appeared over 30/90 days.** Data may be read only during rare DR scenarios.

### 16.2. Cross-Region and Provider Migration

Cloud KMS key IDs may carry account/region/resource semantics. When restoring across regions, never rewrite key ID strings in envelopes and pretend the KEK moved.

Use official provider mechanisms, replica/migration policies, or rewrap from an authorized source alongside **trusted version mapping, compatibility tests, and auditing**. Never export private KEKs out of policy for a "fast restore."

### 16.3. Back Up Metadata Itself

If `keyId`/`keyVersion` is lost due to a faulty database migration, ciphertext may remain intact yet the system loses how to decrypt it. Keep metadata in the **same retention/backup/restore plan** as ciphertext, with schema versions and consistency checks.

## 17. When Key IDs Are Lost, Altered, or Keys Are Destroyed

### 17.1. Losing Metadata Differs from Exposing Key Material

If a key ID is lost while KMS still holds the material, there may be a **verifiable metadata recovery path** via backups, audits, inventories, or provider blobs. Never brute-force thousands of keys to "auto-recover."

Required steps:

1. Halt/limit processing of affected records.
2. Reconcile metadata backups and version histories.
3. Verify ownership, ciphertext integrity, and key provenance.
4. Execute an owner/approval/audited recovery procedure.
5. Document confidence levels; never guess key versions from approximate dates.

### 17.2. Key ID Modified

If an attacker alters key ID/version or context:

- Trusted registry may reject before KMS.
- KMS unwrap may reject due to wrong key/context.
- AEAD tag may reject when AAD mismatches.
- Still, this can cause DoS, quota abuse, or logic errors if code lacks checks.

Systems need **logging, alerts, and recovery**, never silent fallbacks to unrelated keys.

### 17.3. Key Compromised While Metadata Stays Intact

If raw DEK/KEK was stolen, intact metadata **does not restore ciphertext confidentiality**. Perform scope assessment, rotate, rewrap/re-encrypt depending on what leaked, update grants, and assess read data.

**Destroying the key in KMS does not delete leaked copies.**

### 17.4. Key Truly Destroyed

Once the provider confirms key material/version destruction, if ciphertexts still depend on it with no valid copy/recovery path, data may be **permanently undecryptable**. Knowing the key ID only explains why—it cannot regenerate lost random secrets.

Use a full pre-destruction checklist; never treat a key ID as a "key backup."

## 18. Auditing and Inventorying Dependencies by Key ID/Version

A major benefit of storing key IDs alongside ciphertext is **counting data dependent on each version**.

Illustrative SQL example:

```sql
SELECT
    kek_reference,
    kek_version,
    COUNT(*) AS encrypted_record_count
FROM encrypted_invoices
GROUP BY kek_reference, kek_version
ORDER BY kek_reference, kek_version;
```

If the provider does not expose `kek_version`, use **logical key references and other contract metadata** without fabricating fake versions.

### 18.1. Querying Records Needing Migration

```sql
SELECT tenant_id, object_id, record_version,
       kek_reference, kek_version
FROM encrypted_invoices
WHERE kek_reference = :target_kek_id
  AND kek_version = :old_version
ORDER BY tenant_id, object_id;
```

This query covers only **this table**, omitting backups, object storage, downstream copies, queues, or partners. Never treat `COUNT(*) = 0` as permission to destroy a KEK.

### 18.2. What Should Logs Record?

```yaml
event: invoice.crypto.decrypt
eventTime: "2026-11-28T02:00:00Z"
principal: "principal://prod/billing/invoice-reader"
tenantScope: "tenant-01"
objectRef: "INV-0042"
kekReference: "billing/prod/invoice-kek"
kekVersion: "v4"
contentAlgorithm: "AES-256-GCM"
operation: "UnwrapThenDecrypt"
requestId: "req-0042"
providerOperationRef: "kms-op-090"
result: "success"
```

This is an **illustrative** schema. Never log raw KEKs, DEKs, plaintext, unredacted tokens, full sensitive ciphertexts, or seeds. Key references and object IDs can also be sensitive; restrict audit log access and retention.

### 18.3. Useful Metrics

- **Encrypted record counts per key ID/version** in live storage.
- **Legacy Unwrap/Decrypt request counts** per time bucket.
- **Records missing key references or using unsupported formats**.
- **Decrypt failures by missing key, invalid tag, or IAM deny**, safely bucketed.
- **Key versions with dependent backups** and restore evidence.
- **Cutover ratio** from old KEK to new KEK.
- **Untrusted key IDs** rejected at registry and quota overhead.
- **Orphaned key references** pointing to deleted registry entries.

**Never collect raw keys into metrics** to check entropy or "simplify debugging."

## 19. Case Study: Multi-Tenant Invoice System and KEK Rotation

### 19.1. Context

`invoice-platform` serves hundreds of tenants. Each invoice uses an AES-256-GCM DEK; DEKs are wrapped by a KMS KEK. Three service groups:

- `invoice-writer` encrypts invoices and writes envelopes.
- `invoice-reader` reads invoices per user permissions.
- `backup-restore` restores snapshots during incidents.

Initially the app stored:

```json
{
  "id": "INV-0042",
  "ciphertext": "<ciphertext>",
  "nonce": "<nonce>"
}
```

Lacking clear key reference/version, wrapped DEK, or tag/AAD format, when rotating the KEK the service knew only `CURRENT_KEK` from config. Old backups became undecryptable.

### 19.2. Improved Design

```json
{
  "formatVersion": 2,
  "tenantId": "tenant-01",
  "objectId": "INV-0042",
  "contentAlgorithm": "AES-256-GCM",
  "aadSchema": "invoice-v2",
  "kekReference": "billing/prod/invoice-kek",
  "kekVersion": "v4",
  "encryptedDek": "<opaque-encrypted-dek>",
  "nonce": "<12-byte-base64url-nonce>",
  "ciphertextAndTag": "<aead-output>"
}
```

- Writer uses **trusted active KEK** and persists exact version.
- Reader verifies caller/tenant/object before calling KMS.
- KMS policy restricts `Wrap/Unwrap` to the right services by purpose.
- Key ID/version and data context are authenticated via wrapping/payload AAD under an explicit schema.
- Backups capture full envelopes, preserving key ring/DR plans.
- KMS audit/metadata traces operators and versions.

### 19.3. Rotating v4 → v5

| Component | v4 | v5 |
| --- | --- | --- |
| Writer | Stops wrapping new data | Starts wrapping |
| Reader | Unwraps historical envelopes within retention | Unwraps new data |
| Backup/DR | Needs v4 for unmigrated snapshots | Needs v5 for new snapshots |
| Inventory | Counts v4 dependencies and retention period | Tracks new-use records |
| Destroy policy | Blocks destruction while v4 dependencies exist | Unrelated to immediate v4 cleanup |

If planning a rewrap, check the **AAD schema**. If the payload tag binds `kekVersion=v4`, you cannot simply edit `kekVersion=v5` and wrapped DEK; you must **migrate authentication properly** or design a stable AAD architecture upfront.

### 19.4. If an Attacker Changes Key IDs

An attacker with record edit permissions could switch `kekVersion` to v3 or `tenantId` to another tenant. A sound system:

1. Rejects key selection outside the trusted registry/scope.
2. Verifies tenant/object ownership.
3. Validates wrapping AAD/context and payload tag.
4. Audits tampering without leaking key details.
5. Never falls back to looping across versions.

### 19.5. If Key v4 Is Compromised

- Isolate IAM permissions and distinguish exfiltration vs. capability abuse.
- Pinpoint **wrapped DEKs/ciphertexts** tied to v4, including backups/exports.
- Provision a clean key and apply least-privilege IAM.
- Decide between **DEK rewrap** or **re-encrypt with new DEKs** based on which raw DEKs/ciphertexts may have leaked.
- Never treat key destruction as revoking bytes already copied by an attacker.
- Test restores and retention prior to destruction.
- Use key ID/version metadata as **investigation input**, not automatic proof that any record is safe.

## 20. Common Mistakes

| Mistake | Consequence | Right Way |
| --- | --- | --- |
| Storing only ciphertext without key ID/metadata | Readers/DR cannot locate historical material | Envelope with reference/schema/version/nonce/tag/wrapped DEK |
| Saving `current` alias instead of exact version for app-managed versions | Reads wrong key post-rotation | Resolve identity at encryption; save exact app-level reference |
| Inventing internal KMS key versions | Logic breaks under managed rotation | Follow provider contract; use logical ID + opaque blob |
| Treating key ID as secret/credential | API grants Decrypt just because ID matches | IAM, trusted registry, and object authorization |
| Reading key ID from record and calling arbitrary KMS URIs | SSRF/confused deputy/cross-account | Registry/allowlist/purpose/tenant scope |
| Changing `kekVersion` without updating wrapped DEK/tag | Data cannot decrypt | Atomic migration, AAD/wrap consistency |
| Putting KEK version in payload AAD while advertising "rewrap touches no payload" | New tag mismatches | Pick appropriate AAD scheme, document trade-offs |
| Not authenticating tenant/object metadata | Metadata confusion or cross-tenant misuse | AEAD AAD, KMS context, business auth |
| Using field-order-dependent JSON serialization as AAD | Decrypt fails across languages/versions | Canonical encoding/version/length-prefix |
| Accepting client-supplied algorithm strings | Downgrade/algorithm confusion | Approved suite allowlist and policy |
| Storing raw DEK beside ciphertext | Defeats envelope protection | Wrapped DEK only; keep KEK in KMS/HSM |
| Omitting nonce/tag | Cannot AEAD decrypt/verify | Persist proper format, tag length, and nonce strategy |
| Using random nonces and claiming absolute uniqueness | Collision risk at scale | Usage bounds/rotation/counter strategy |
| Looping over keys when decrypt fails | Oracle, quota waste, unclear audits | Exact resolution, fail closed |
| Equating KMS `Decrypt success` with user read permission | Skips object authorization | Check permissions before returning plaintext |
| Old key version missing from DR registry | Backups cannot restore | Key continuity, restore tests, retention |
| Deleting key v4 because live DB query count=0 | Snapshots/queues/partners still depend on it | Full dependency inventory |
| Deleting alias and marking key Destroyed | Material may still exist | Provider authoritative state and copy inventory |
| Rewrapping leaked DEK and calling data safe | Attacker still holds old DEK/ciphertext | Evaluate re-encrypting with new DEK and compromise scope |
| Logging raw DEK/secrets to debug routing | Creates key leak channel | Log only metadata and evidence refs |
| Omitting optimistic lock when updating envelopes | Metadata/ciphertext skew | Atomic writes and version checks |
| Failing to bound attacker-supplied field sizes | Memory/CPU/KMS cost DoS | Schema validation, size/rate limits |

## 21. Test Matrix for Key ID Stored with Ciphertext

| Category | Scenario | Expectation |
| --- | --- | --- |
| **Exact version** | Writer creates v2 envelope; reader has right key | Valid decrypt after authorization. |
| **Key rotation** | Old v1 and new v2 coexist | Reader uses exact reference from record, never blindly `current`. |
| **Unknown key ID** | Envelope points to unregistered key | Rejected prior to KMS call or controlled recovery. |
| **Unknown key version** | Metadata claims `v999` | Does not try other keys; fails closed. |
| **Tampered key ID** | Change `billing` to `payments` | Registry/purpose/AAD rejects. |
| **Tampered version** | Change `v2` to `v1` | Unwrap/tag mismatch; returns neither DEK nor plaintext. |
| **Tampered tenant** | Tenant A record changed to tenant B | Business auth/context and AEAD reject. |
| **Tampered object ID** | Change `INV-42` to `INV-99` | Context mismatch/tag failure. |
| **Tampered wrapped DEK** | Flip one byte in blob | Wrapping authentication fails. |
| **Tampered ciphertext/tag** | Flip one byte in payload | AEAD decrypt fails. |
| **Tampered nonce** | Modify data/wrap nonce | Decrypt/tag fails per suite. |
| **Wrong AAD schema** | Parser applies schema v1 to v2 record | Rejected or controlled migration; never skip AAD. |
| **Algorithm downgrade** | Metadata requests `AES/ECB` or `none` | Allowlist rejects. |
| **KMS provider rotation** | Resource ID unchanged after managed rotation | Uses opaque provider blob/contract; no invented internal versions. |
| **Concurrent rewrap** | Two workers update concurrently | Optimistic lock/transaction prevents field skew. |
| **Partial storage failure** | New wrapped DEK saved while old ciphertext/tag remains | Atomic update or rollback. |
| **Cross-region DR** | Restore in another region | Trusted key mapping/provider recovery; no arbitrary ID edits. |
| **Missing metadata** | Ciphertext has tag but lost key ref | Evidenced backup recovery; no key brute-forcing. |
| **Legacy backup** | Backup holds v1 wrapped DEK | Preserves versioned capability/restore across retention. |
| **Destroy preflight** | Live count=0 yet archive still holds v1 | Blocks destruction; requires full dependency inventory. |
| **Access denied** | Caller has ciphertext + key ID without IAM | KMS denies; no fallback. |
| **Audit metadata** | Logs key ID and operation | Zero raw KEK/DEK/plaintext. |
| **Oversized invalid header** | Abnormally long `keyId` | Parser rejects before allocation/lookup. |
| **Compromised KEK** | Attacker obtains raw v1 KEK | Scope traced by key ID/version; incident and migration triggered. |

## 22. Production Checklist: Storing Key ID Alongside Ciphertext

1. **Identifiers:** distinguished key material, key ID, app-level version, provider version, alias, and format version?
2. **Scope:** envelope stores KEK reference for wrapped DEK or direct data-key reference matching architecture?
3. **Provider contract:** does managed KMS rotation expose real versions, or do opaque ciphertext blobs route material automatically?
4. **Key registry:** are IDs/versions looked up via trusted source rather than arbitrary URIs or key names from untrusted envelopes?
5. **IAM:** is the principal permitted to Unwrap/Decrypt the right resource/purpose/tenant/environment?
6. **Business authorization:** must the caller hold object permissions before plaintext is returned?
7. **Envelope fields:** includes format version, content algorithm, key ref/version when needed, wrapped DEK, nonce, tag, and AAD schema?
8. **No raw keys:** no plaintext DEK/KEK/private keys saved beside ciphertext or in Git/logs/backup configs?
9. **Authenticated metadata:** are key ref, version, tenant, and object bound via AAD/wrapping context or authenticated manifest?
10. **Canonical encoding:** are AAD bytes canonicalized/versioned, independent of JSON field ordering?
11. **Scheme design:** explicitly chosen full-KEK-header AAD vs. stable payload context, understanding rewrap impact?
12. **Algorithm policy:** headers barred from dictating arbitrary ciphers, padding, or key purposes?
13. **Nonces:** does AES-GCM enforce uniqueness strategy/usage bounds with nonce and tag stored properly?
14. **Atomicity:** are key ID/version and ciphertext/wrapped DEK/tag saved or updated in a single transaction/logical unit?
15. **Concurrency:** does migration use optimistic locking/version checks to avoid writer/rewrap races?
16. **Validation:** does the parser check lengths, formats, Base64url, nonce/tag, and key ID prior to API calls?
17. **Error handling:** do missing keys, wrong versions, invalid tags, and IAM denies fail closed without exposing key enumeration?
18. **Rotation:** do writers use active versions while readers support legacy decrypt across retention?
19. **Managed KMS:** avoids forcing users to supply internal backing-key versions unexposed by the provider?
20. **Migration:** do rewrap/re-encrypt match AAD, wrapping integrity, and compromise scope?
21. **Backups:** do snapshots save full envelope metadata with tested key continuity/DR?
22. **Destruction:** are all live/archive/queue/backup/external dependencies checked prior to destroying a version?
23. **Cross-region:** are ID/provider reference mappings approved rather than editing metadata as a shortcut?
24. **Tenants:** verified authenticated tenant/object against registry mapping to prevent confused deputies?
25. **Audit:** logs principal, operation, key ref/version, outcome, policy, and correlation ID without secrets?
26. **Monitoring:** alerts on unknown keys, legacy new use, tampering, missing metadata, KMS abuse, and quota anomalies?
27. **Compromise:** can you trace all ciphertexts tied to a compromised key version and choose rewrap vs. re-encrypt?
28. **Recovery:** on lost key ID/version, is there an evidenced metadata recovery workflow without guessing or trying all keys?
29. **Testing:** negative tests for tampered metadata, wrong tag, wrong tenant, unknown key, concurrent migration, and DR?
30. **Ownership:** are service/data/key owners accountable for schemas, rotation, retention, and final deletion?

**Key takeaway:** **Storing the key ID alongside ciphertext** is essential for knowing **which key protects which data**, particularly in envelope encryption with **DEKs wrapped by KEKs** and multiple coexisting key versions. Yet **the key ID is only routing metadata, not a secret and not an access permission**. For real security, keep **KEK/private material in KMS/HSM or an appropriate management domain**, resolve keys via a **trusted registry**, enforce **IAM + business authorization**, bind metadata via **AAD/wrapping authentication**, save **envelopes atomically**, and manage **rotation, backups, migration, auditing, and destruction** by exact version. Done right, ciphertexts can be decrypted and verified years later **without guessing keys**, while giving the organization clear evidence to inventory and revoke keys safely.
