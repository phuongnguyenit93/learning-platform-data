# Envelope Metadata (Metadata in Envelope Encryption)

## 1. What Is Envelope Metadata and Why Does It Matter?

**Envelope metadata** is the set of information accompanying encrypted data under the **envelope encryption** model, enabling the system to determine **the format, algorithm, wrapping key, wrapped data key, AEAD parameters, and authenticated context** so it can decrypt correctly even years later across rotations, backups, migrations, or application changes.

In envelope encryption, two keys typically serve distinct roles:

- **DEK (Data Encryption Key):** directly encrypts plaintext into ciphertext, usually with AES-GCM or another suitable AEAD algorithm.
- **KEK (Key Encryption Key):** wraps/protects the DEK; typically resides inside KMS/HSM with its own IAM policies and lifecycle.
- **Encrypted/wrapped DEK:** the DEK protected by the KEK, which can be stored next to the ciphertext without exposing the plaintext DEK.

Metadata acts as the bridge telling a reader **which DEK encrypted a ciphertext, which KEK wrapped that DEK, which algorithm/version was used, and what AAD/context is required**.

For example, an invoice is encrypted in 2025, the KEK rotates in 2026, and it is restored from a backup in 2028. If the record contains only ciphertext without keeping the encrypted DEK, nonce, tag, key reference, and exact schema version, the application may **lose the ability to decrypt it**, even though both the data and KMS still exist.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this lesson links metadata directly to the key lifecycle from **generation, provisioning, storage, usage, rotation, revocation, to destruction**, while connecting symmetric cryptography, digital signatures, KMS/HSM, IAM, auditing, and recoverability.

**Core point:** metadata typically **does not need to be secret like a DEK**, yet it must be **accurate, complete, stably formatted, and integrity-protected according to the trust model**.

## 2. Recap of the Envelope Encryption Flow

~~~mermaid
flowchart LR
    P["Plaintext + trusted context"] --> E["AEAD Encrypt with DEK"]
    G["CSPRNG / KMS generates DEK"] --> E
    G --> W["KMS/HSM: Wrap DEK under KEK"]
    E --> C["Ciphertext + nonce + tag"]
    W --> D["Encrypted DEK + KEK reference"]
    C --> M["Envelope record + metadata"]
    D --> M
    V["Format / algorithm / tenant / AAD version"] --> M
~~~

Conceptual representation:

\[
(C,T)=\operatorname{AEAD.Enc}(DEK,N,P,A)
\]

\[
E_{DEK}=\operatorname{Wrap}_{KEK}(DEK,\operatorname{context})
\]

Where:

- \(P\) is plaintext; \(C\) is ciphertext; \(T\) is the authentication tag.
- \(N\) is the AEAD nonce; \(A\) is additional authenticated data.
- \(E_{DEK}\) is the encrypted DEK; context is binding data for the wrap/KMS mechanism if supported.
- The KEK may be a key managed by KMS/HSM that is never exported in plaintext.

**Never assume every KMS exposes an API named GenerateDataKey or Wrap, and never conflate a KMS encryption context with the data AEAD's AAD.** Specific behavior depends on the provider.

### 2.1. An Envelope Is a Data Structure, Not Just Ciphertext

An envelope typically includes a **header/metadata** section, one or more **encrypted key material** entries, and the **payload ciphertext**. Never store bare ciphertext expecting the application to "remember" the key version or algorithm by creation date.

### 2.2. Why Is the Encrypted DEK Stored Alongside Ciphertext?

The encrypted DEK only yields the plaintext DEK with the **appropriate KEK, unwrap permission, and valid context**. Storing the encrypted DEK with the object simplifies backups, data movement, and reduces reliance on separate mapping tables; however, **never place plaintext KEKs, plaintext DEKs, or broad KMS permissions inside the same storage-read trust boundary**.

## 3. Groups of Metadata Fields

An envelope record needs to clearly identify **format**, **key binding**, **cryptographic parameters**, **business context**, and **lifecycle**.

| Group | Illustrative Fields | Purpose |
|---|---|---|
| **Format** | envelopeVersion, encodingVersion, algorithmSuite | Selects the parser and allowed algorithm suite |
| **Payload cipher** | contentAlgorithm, nonce, tag, ciphertext | Decrypts and authenticates content |
| **Data key** | encryptedDek, dekLength, dekId if present | Recovers DEK without storing plaintext DEK |
| **Wrapping** | wrapAlgorithm, kekRef, kekMaterialVersion, wrappingContextVersion | Finds the right KEK and unwrap context |
| **Data binding** | tenantId, objectId, purpose, aadSchemaVersion | Prevents record swapping, scope mix-ups, and purpose confusion |
| **Lifecycle** | createdAt, dataKeyVersion, policyVersion, rotationGeneration | Supports auditing, migration, and reading historical data |
| **Integrity extension** | headerSignature or MAC if design requires | Protects header fields outside data AEAD |
| **Operational** | recordId, migrationRevision, storageChecksum | Supports operations and prevents duplicate work |

**Not every system needs every field above.** What is mandatory is that all information required to select the exact algorithm/key and reconstruct AAD/context bytes is present or obtainable **from a stable, trusted source**.

### 3.1. Public Metadata Does Not Mean Harmless Metadata

Tenant IDs, key references, regions, algorithms, ciphertext lengths, or timestamps can reveal operational details or correlate users. Therefore, metadata is usually **not a cryptographic secret**, yet it can still constitute **privacy- or infrastructure-sensitive data** needing access control.

### 3.2. Never Store Secrets in Metadata for Recovery Convenience

Do not put in the header:

- Plaintext DEK/KEK or recovery seeds.
- Passwords or HMAC/shared secrets.
- Private signing keys.
- KMS credentials or bearer tokens.
- Plaintext sensitive business data.

**A key reference is not a secret key, yet a password/credential accompanying a key reference remains a secret.**

## 4. Example of a Self-Describing Envelope Record

~~~json
{
  "envelopeVersion": 3,
  "suite": "AES-256-GCM+KMS-WRAPPED-DEK",
  "payload": {
    "nonce": "BASE64_12_BYTE_NONCE",
    "ciphertextAndTag": "BASE64_CIPHERTEXT_AND_16_BYTE_TAG"
  },
  "key": {
    "kekRef": "kms/prod/region-x/orders-kek",
    "kekMaterialVersion": "provider-specific-v4",
    "encryptedDek": "BASE64_WRAPPED_32_BYTE_DEK",
    "wrapContextVersion": 1
  },
  "binding": {
    "tenantId": "tenant-42",
    "objectId": "invoice-901",
    "purpose": "invoice-storage",
    "aadSchemaVersion": 2
  },
  "createdAt": "2026-11-28T03:00:00Z"
}
~~~

All Base64 values here are **placeholders**, not real ciphertexts or keys; the example cannot be decrypted directly.

**Envelope version** versions the overall format; **key material version** describes provider-managed material; **AAD schema version** and **wrap context version** define how authentication contexts are reconstructed. They **are not the same thing**.

### 4.1. Store the Tag Separately or Combined with Ciphertext?

Many Java libraries return ciphertext with the tag appended at the end from AES-GCM `doFinal`; some other APIs use a separate tag field. Both layouts can be sound as long as **encoding, tag length, and parsing rules are explicitly specified**.

Never let a reader guess where the tag lies, as parsing errors can cause data loss or lead to accepting unauthenticated data.

### 4.2. Never Let the Algorithm Field Become a Security Downgrade Vector

The `suite` field must be checked against an **application allowlist**, e.g., allowing only approved versions using AES-GCM and a compatible DEK-wrapping mechanism. Metadata from storage is **untrusted input**; attackers must not be able to turn it into AES-ECB, an unauthenticated cipher, or "none".

## 5. Four Types of Versions to Distinguish

| Version | What Does It Describe? | When Does It Change? |
|---|---|---|
| **Envelope format version** | Layout/serialization of the entire record | When header structure, parser, or layout changes |
| **Payload algorithm suite version** | Algorithm, key/nonce/tag sizes, and AEAD scheme | When replacing the cipher suite or parameters |
| **KEK material reference/version** | Key material and reference used to unwrap the DEK | When rewrapping encrypted DEK to another KEK or provider rotates version via API |
| **AAD/wrapping context schema version** | Rules to construct AAD bytes and KMS context | When changing included fields or canonicalization rules |

A record can have **envelopeVersion=3** while wrapped under KEK v7, with AAD schema still at v2. Do not collapse all of them into one generic version field and guess logic from it.

### 5.1. When a KEK Alias Changes

An alias like `orders-kek/current` may be updated after rotation. That **does not necessarily** allow all old encrypted DEKs to be unwrapped with the new key. Store **a key reference suitable for the provider's mechanism** and verify how the provider manages version/history.

Do not assume a provider's `keyMaterialVersion` field is an arbitrary string you can choose freely; in some KMS services, the encrypted key blob already embeds internal routing/version information.

### 5.2. Define Compatibility Up Front

Readers must know:

- Which format versions are supported.
- When to reject unknown future versions.
- Whether migration/retention limits exist for old formats.
- How to handle data encrypted with algorithms removed from policy.
- Which metadata must be persisted so future readers never have to "guess".

**Fail-closed:** if no valid parser/algorithm matches, **reject** rather than falling back to a weak algorithm.

## 6. Data AEAD Nonce/IV: Meaning and Storage

With **AES-GCM**, the nonce (IV) is used with the DEK during Encrypt; Decrypt requires **the exact same nonce**. Nonces **do not need to be secret**, yet **uniqueness of each (DEK, nonce) pair** is a critical design requirement.

### 6.1. 96-Bit Nonces in GCM

96-bit nonces are commonly used because they align with GCM's structure and standard APIs. However:

- **Never reuse** a nonce with the same DEK.
- Random 96-bit nonces provide only probabilistic uniqueness within a bounded usage limit.
- With multiple writers, VM snapshots, or retry logic, design an explicit **nonce strategy**.
- Storing the nonce alongside ciphertext does not violate confidentiality.
- Never derive a nonce from a password or `objectId` and pretend it acts as a new DEK.

### 6.2. The Tag Must Be Verified

The GCM tag protects integrity/authenticity of the ciphertext together with the AAD. When the tag fails, the application must **reject the plaintext** and never consume unauthenticated data.

In Java JCA, `AES/GCM/NoPadding` typically accepts `GCMParameterSpec` with a tag length, and `doFinal` during Decrypt throws an authentication error if the tag is invalid.

### 6.3. How Many Records Should One DEK Encrypt?

If each object has an independent DEK, nonce management is simpler at the cost of more encrypted DEKs. If one DEK covers multiple objects/chunks, you must manage nonce uniqueness, usage limits, and key versions across all writers.

**Never rely solely on "observing different nonces in a small sample" as proof of system-wide safety.**

## 7. AAD: Binding Metadata to Ciphertext

**AAD (Additional Authenticated Data)** is data whose integrity is checked in AEAD without **being encrypted**. It is typically used to bind ciphertext to its business context.

Example logical AAD:

~~~text
protocol = invoice-envelope
aadSchemaVersion = 2
tenantId = tenant-42
objectId = invoice-901
purpose = invoice-storage
dataFormatVersion = 3
~~~

If Encrypt and Decrypt pass the **exact same AAD bytes**, altering any bound metadata causes authentication failure during tag verification.

### 7.1. Never Concatenate Strings Arbitrarily

Strings like:

~~~text
a|bc
ab|c
~~~

create ambiguity if concatenation is unstructured and delimiters can appear inside values. With JSON, property ordering, whitespace, Unicode normalization, and number encoding can vary across runtimes.

**Define a stable byte-level encoding**: for instance UTF-8 length-prefixing, fixed field ordering, explicit versioning, length bounds, and Unicode rules if needed.

### 7.2. AAD Must Come from a Trusted Scope Source

If an attacker can both alter `tenantId` in the database and supply an arbitrary `tenantId` in the request, AAD matching a self-declared record **does not by itself prove** the user is allowed to read that tenant.

Safe flow:

1. Authenticate the principal and obtain tenant/scope from a trusted source.
2. Verify ownership/authorization for the target object.
3. Construct AAD from expected tenant/object/purpose.
4. Call KMS Unwrap within permitted key scope.
5. Perform AEAD Decrypt/Verify; return plaintext only if every step succeeds.

**AAD protects contextual integrity when the right DEK is available; it does not replace business authorization.**

### 7.3. Which Header Fields Should Be Bound?

Commonly consider **tenantId, objectId, purpose, data format version, suite identifier, classification**, and any property affecting how plaintext is consumed. Unbound fields should have a clear rationale.

Be cautious with **independently mutable metadata**: if AAD includes a `keyRef` or the encrypted DEK's bytes, **rewrapping the DEK** changes the header and can invalidate the payload tag. Therefore, separate **stable payload AAD** from **wrapping metadata that can change on rotation**, protecting each with the right mechanism.

## 8. KMS Encryption Context Differs from Payload AAD

Some KMS services allow supplying an **encryption context** when wrapping/unwrapping a DEK. That acts as AAD for **the DEK encryption operation inside KMS**, distinct from the AAD of **AES-GCM data encryption**.

~~~mermaid
flowchart TB
    M["Trusted tenant/object/purpose"] --> C["Canonical data AAD"]
    M --> K["KMS encryption context"]
    D["Data plaintext"] --> E["AES-GCM Encrypt with DEK"]
    C --> E
    E --> P["Payload ciphertext + tag + nonce"]
    R["DEK"] --> E
    R --> W["KMS Wrap under KEK"]
    K --> W
    W --> B["Encrypted DEK"]
    P --> S["Envelope record"]
    B --> S
~~~

### 8.1. Do Not Assume Both Contexts Are Automatically Linked

The application must explicitly establish **the same identity, object scope, or verified binding** in both domains. Some KMS providers use context to bind the ciphertext blob, while others expose different APIs and semantics.

**Never put passwords, tokens, or sensitive PII in the context** merely because it is a KMS parameter: many providers log context into audit logs and do not treat it as secret.

### 8.2. Example Context

~~~json
{
  "purpose": "invoice-storage",
  "tenant": "tenant-42",
  "object": "invoice-901",
  "contextVersion": "1"
}
~~~

This is an **example**. With this context, substituting another object during Unwrap should cause failure if the provider binds context as designed. The application must still verify business authorization before calling Unwrap.

### 8.3. Independent Contexts Enforce Checks at Two Layers

- **KMS wrap context:** binds the wrapped DEK to a context.
- **Payload AAD:** binds ciphertext to a context once the DEK is obtained.
- **Authorization:** verifies the requester is allowed access to that context.
- **Audit:** confirms principal/key/operation usage complies with policy.

No single layer completely replaces the others.

## 9. Metadata and the Swapping Threat Model

Not all metadata is authenticated the same way. Identify plausible tampering scenarios.

| Attacker Action | Without Proper Binding | Mitigation |
|---|---|---|
| Change tenantId/objectId | May cause application to pick wrong scope | Business authz + payload AAD |
| Change suite to a weak cipher | Algorithm downgrade | Algorithm allowlist + version policy |
| Swap keyRef | KMS selects out-of-scope KEK or fails unwrap | Key reference allowlist + IAM/context |
| Remove or swap encrypted DEK | Decryption fails or key substitution | Authenticated wrap/context, payload tag, and key scope |
| Copy entire valid record to another object | Replay / cross-object substitution | **Expected object identity** from trusted source bound into AAD |
| Alter createdAt / lifecycle state | Bad decisions if metadata lacks integrity | Metadata integrity, registry, and auditing |
| Alter nonce/tag | Decryption fails, or security breaks if writer misuses nonces | AEAD verification + nonce strategy |
| Truncate/reorder chunks | Lost or reordered ciphertext parts | Authenticated chunk index, total count, stream context |

### 9.1. Swapping the Entire Envelope

If an attacker copies an **entire valid envelope** from object A to object B, both the ciphertext and tag can remain valid under the accompanying DEK. To prevent presenting A's data as B's, the system must **bind expected object identity** obtained from storage path/record ownership or an independent trusted source, and include that identity in AAD or an appropriate guard.

Constructing AAD solely from **metadata inside the envelope that an attacker can copy wholesale** does not automatically detect full-record swapping.

### 9.2. Mutable vs. Immutable Fields

**Immutable payload binding:** tenant/object/purpose/format/suite tied to the data version.

**Mutable wrapping metadata:** KEK reference, encrypted DEK, and related wrapping context may change during rewrap **without changing the plaintext DEK or ciphertext**.

By design, ensure mutable metadata **is protected via KMS/key-wrap/context and workflows**, rather than merely dropping it from payload AAD and allowing arbitrary edits.

## 10. Distinguishing Authentication from Authorization

**AEAD authentication** proves plaintext and AAD were not improperly altered under the chosen key, per algorithmic guarantees. **Authorization** determines whether a user or service **is permitted** to access the data/key.

For example, a service holds KMS Decrypt on a shared KEK, while only authorized to access tenant A. Successfully decrypting an encrypted DEK belonging to tenant B **does not prove** the request is authorized for tenant A.

Required controls:

- Authenticate end-user and workload identity.
- Verify object ownership against a trusted source.
- Permit only `keyRef` values within the approved tenant/service scope.
- Configure KMS grants and encryption contexts if supported by the provider.
- Bind payload metadata via AAD.
- Audit data access alongside KMS operations via correlation IDs.

**Never use `keyRef`, `kid`, or filename as an authorization token.**

## 11. Parser: Treat Envelope Metadata as Untrusted Data

Readers may receive records from databases, object stores, backups, message queues, partners, or users. Even when stored in "internal systems", metadata requires **input validation**.

Useful guards:

1. Allow only known **`envelopeVersion`** values; reject unknown or deprecated versions.
2. Allow only **`algorithmSuite`** and tag lengths in an allowlist.
3. Bound lengths of **`keyRef`, `tenantId`, `objectId`, `encryptedDek`, `nonce`, and `ciphertext`** before buffer allocation.
4. Verify **`nonce` length** per suite; e.g., 12 bytes for AES-GCM 96-bit nonce.
5. Verify `ciphertextAndTag` is at least tag length (e.g., 16 bytes for a 128-bit tag).
6. Reject missing fields, ambiguous duplicate JSON keys, invalid Base64, and malformed metadata.
7. Enforce **canonical encoding**, Unicode rules, versions, and field consistency.
8. Validate **`keyRef`/tenant/purpose** against trusted scope before calling KMS.
9. Prevent DoS: limit JSON depth, total size, encrypted recipient count, and KDF cost parameters if present.
10. Never expose internal exceptions containing key material or sensitive data.

Never fall back to **plaintext mode, AES-ECB, or skip-tag** merely because a newer metadata version could not be parsed.

## 12. Java 17: Explicit Metadata Model with KMS Abstraction

This example uses **Java JCA** AES-GCM encryption and a KMS interface to illustrate the boundary between payload metadata and wrapping metadata. In the demo:

- Payload metadata is pinned at **format v3, suite AES-256-GCM-v3**.
- AAD uses **length-prefixed encoding** binding tenant, object, purpose, and format.
- KMS context is constructed from the same **trusted Scope**, but acts as a parameter to **DEK wrapping**, not payload AES-GCM.
- The KEK is never exported in plaintext; storage keeps the wrapped DEK.
- Readers receive **expected Scope and expected KEK reference from an authenticated/authorized layer**, never trusting arbitrary client-sent values.
- `KeyService` is an abstraction without a concrete cloud KMS implementation. **Never hard-code a KEK** to fake KMS protection.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Map;
import java.util.Objects;

import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class EnvelopeMetadataExample {
    private static final int VERSION = 3;
    private static final String SUITE = "AES-256-GCM-v3";
    private static final int NONCE_LEN = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RNG = new SecureRandom();

    // Scope obtained after authentication and business authorization checks.
    public record Scope(
        String tenantId,
        String objectId,
        String purpose
    ) {}

    // Returned by KMS: plaintext DEK for temporary use only.
    public record DataKey(
        byte[] plaintextDek,
        byte[] wrappedDek
    ) {}

    public interface KeyService {
        DataKey generateDataKey(
            String authorizedKekRef,
            Map<String, String> context
        ) throws Exception;

        byte[] unwrap(
            String authorizedKekRef,
            byte[] wrappedDek,
            Map<String, String> context
        ) throws Exception;
    }

    // Fields permitted for persistence in the data store.
    // byte[] inside record is mutable: production needs
    // cloning/immutable storage, parsers, and schema validation.
    public record Envelope(
        int version,
        String suite,
        String kekRef,
        String tenantId,
        String objectId,
        String purpose,
        byte[] wrappedDek,
        byte[] nonce,
        byte[] ciphertextAndTag
    ) {}

    private static void requireScope(Scope s) {
        Objects.requireNonNull(s);
        requireText(s.tenantId());
        requireText(s.objectId());
        requireText(s.purpose());
    }

    private static void requireText(String s) {
        if (s == null || s.isBlank()
                || s.getBytes(StandardCharsets.UTF_8).length > 255) {
            throw new IllegalArgumentException(
                "Invalid scope component");
        }
    }

    private static Map<String, String> wrapContext(Scope s) {
        return Map.of(
            "contextVersion", "1",
            "tenant", s.tenantId(),
            "object", s.objectId(),
            "purpose", s.purpose()
        );
    }

    // Never rely on map/JSON ordering or ambiguous concatenation.
    private static byte[] payloadAad(Scope s) throws Exception {
        requireScope(s);
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            out.writeInt(VERSION);
            writeField(out, SUITE);
            writeField(out, s.tenantId());
            writeField(out, s.objectId());
            writeField(out, s.purpose());
        }
        return buffer.toByteArray();
    }

    private static void writeField(
            DataOutputStream out, String value) throws Exception {
        byte[] utf8 = value.getBytes(StandardCharsets.UTF_8);
        if (utf8.length == 0 || utf8.length > 255) {
            throw new IllegalArgumentException("Invalid AAD field");
        }
        out.writeShort(utf8.length);
        out.write(utf8);
    }

    public static Envelope encrypt(
            KeyService kms, String authorizedKekRef,
            Scope scope, byte[] plaintext) throws Exception {
        Objects.requireNonNull(kms);
        Objects.requireNonNull(plaintext);
        requireText(authorizedKekRef);
        requireScope(scope);

        DataKey generated = kms.generateDataKey(
            authorizedKekRef, wrapContext(scope));

        if (generated == null
                || generated.plaintextDek() == null
                || generated.plaintextDek().length != 32
                || generated.wrappedDek() == null
                || generated.wrappedDek().length == 0) {
            throw new IllegalStateException("Invalid KMS response");
        }

        byte[] plaintextDek = generated.plaintextDek();
        try {
            byte[] nonce = new byte[NONCE_LEN];
            RNG.nextBytes(nonce);

            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(
                Cipher.ENCRYPT_MODE,
                new SecretKeySpec(plaintextDek, "AES"),
                new GCMParameterSpec(TAG_BITS, nonce)
            );
            cipher.updateAAD(payloadAad(scope));
            byte[] ciphertextAndTag = cipher.doFinal(plaintext);

            return new Envelope(
                VERSION, SUITE, authorizedKekRef,
                scope.tenantId(), scope.objectId(), scope.purpose(),
                generated.wrappedDek().clone(),
                nonce, ciphertextAndTag
            );
        } finally {
            // Best-effort zeroing only on arrays owned by this code.
            Arrays.fill(plaintextDek, (byte) 0);
        }
    }

    public static byte[] decrypt(
            KeyService kms,
            String expectedKekRef,
            Scope trustedScope,
            Envelope record) throws Exception {
        Objects.requireNonNull(kms);
        Objects.requireNonNull(record);
        requireScope(trustedScope);
        requireText(expectedKekRef);

        // expectedKekRef must come from a trusted policy/registry,
        // never simply copied from the record or client request.
        if (record.version() != VERSION
                || !SUITE.equals(record.suite())
                || !expectedKekRef.equals(record.kekRef())
                || !trustedScope.tenantId().equals(record.tenantId())
                || !trustedScope.objectId().equals(record.objectId())
                || !trustedScope.purpose().equals(record.purpose())
                || record.nonce() == null
                || record.nonce().length != NONCE_LEN
                || record.ciphertextAndTag() == null
                || record.ciphertextAndTag().length < 16
                || record.wrappedDek() == null
                || record.wrappedDek().length == 0) {
            throw new SecurityException(
                "Envelope scope or format mismatch");
        }

        byte[] plaintextDek = kms.unwrap(
            expectedKekRef, record.wrappedDek().clone(),
            wrapContext(trustedScope)
        );

        if (plaintextDek == null || plaintextDek.length != 32) {
            throw new SecurityException("Invalid data key");
        }
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(
                Cipher.DECRYPT_MODE,
                new SecretKeySpec(plaintextDek, "AES"),
                new GCMParameterSpec(TAG_BITS, record.nonce())
            );
            cipher.updateAAD(payloadAad(trustedScope));
            // doFinal will fail if the GCM tag is invalid.
            return cipher.doFinal(record.ciphertextAndTag());
        } finally {
            Arrays.fill(plaintextDek, (byte) 0);
        }
    }
}
~~~

### 12.1. Which Part Is Payload Metadata?

**`version`, `suite`, `tenantId`, `objectId`, and `purpose`** are included in AAD. **`nonce` and `ciphertextAndTag`** are the AEAD parameter and ciphertext. Readers use an authorized independent **`Scope`** to reconstruct AAD, ensuring that swapping a record to another tenant/object does not become valid merely because the envelope carries self-declared metadata.

### 12.2. Which Part Is Wrapping Metadata?

**`kekRef`, `wrappedDek`, and `wrapContext`** serve KMS. They **are omitted from payload AAD in this sample** so the DEK can be rewrapped to a new KEK without forcing payload re-encryption, provided data/DEK are uncompromised and the update workflow is protected.

This **does not permit modifying wrapping fields arbitrarily**: the application must verify the KEK is in an allowed scope, KMS validates the context, and migration enforces transactions/versions/approvals.

### 12.3. Limitations to Recognize

This is a **data logic** example, not a production component:

- **`KeyService` is unimplemented.** Provider KMS behavior cannot be proven from an interface alone.
- **`Envelope` holds mutable byte arrays**; production requires defensive copies, immutable representations, or serialization boundaries.
- **Lacks JSON/CBOR parser, storage, KMS SDK, key version mapping, or a `main` method.**
- **Does not enforce end-user authz**; `trustedScope` and `expectedKekRef` are meaningful only when supplied by a trusted layer.
- **Lacks comprehensive ciphertext/wrapped key length or response size bounds.**
- **`Arrays.fill` does not guarantee zeroizing every copy in JCE/JVM.**
- **Randomly generated 96-bit nonces** require scale/usage-limit evaluation; infinite uniqueness is not guaranteed.
- **Lacks KMS retries/idempotency**, persistence, transactions, and cache invalidation.
- **Never store plaintext key material/credentials in audits or exceptions.**

The right usage is as a reference for designing clean interfaces, then integrating with a KMS/HSM provider using IAM policies and negative permission tests.

## 13. Serialization: Choosing Formats and Exact Byte Normalization

Envelopes can be serialized as JSON, CBOR, Protocol Buffers, Avro, or a tightly designed custom binary format. No format guarantees security on its own if parsing is ambiguous.

| Format | Benefits | Controls Needed |
|---|---|---|
| **JSON + Base64** | Easy to inspect/log/debug schema | Duplicate keys, number coercion, Unicode, schema, Base64 validation |
| **CBOR** | Compact binary, typed values | Canonical CBOR if signing/header MAC needed, parser limits |
| **Protocol Buffers** | Typed schema, backward compatibility | Unknown fields, field presence, canonical bytes if used in AAD |
| **Binary TLV/length-prefix** | Byte-explicit, easy to define AAD | Overflow, length bounds, endianness, versioning |
| **Multipart envelope** | Large payloads can stream/chunk | Chunk count, ordering, per-chunk AEAD tag, and manifest integrity |

### 13.1. Never MAC or Sign "Arbitrary JSON"

If part of metadata must carry an independent signature/MAC, signer and verifier must process **the exact same bytes**. JSON objects can often serialize with different key ordering, whitespace, or Unicode escaping.

There are two conceptual choices:

1. **Canonicalize** a format using well-specified rules tested across languages.
2. **Sign/MAC a byte-defined binary structure** along with its version.

Never construct AAD by concatenating `"tenant + object + version"` without ambiguity-preventing delimiters or length-prefixes.

### 13.2. Distinguish Transport, Storage, and Cryptographic Payload Integrity

- **TLS** protects the transport channel within protocol limits; it does not prove a record remained intact at rest.
- **Object storage checksums** detect corruption or incomplete uploads; they do not replace authentication tags against attackers who can also modify checksums.
- **AEAD tag** verifies payload and AAD under the DEK per the algorithm.
- **Wrap authentication/context** protects the wrapped DEK per KMS mechanics.
- **Header signature/MAC** may be required if metadata sits outside payload AAD and wrap context yet still needs protection.

Never treat an ordinary checksum like CRC32/SHA-256 as **authentication** if an attacker can modify both data and checksum.

## 14. One Envelope with Multiple Recipients/KEKs

Some designs use **one DEK to encrypt the payload**, while wrapping the DEK multiple times for different recipients or key domains. Metadata may then look like:

~~~json
{
  "envelopeVersion": 3,
  "suite": "AES-256-GCM",
  "payload": {
    "nonce": "BASE64_NONCE",
    "ciphertextAndTag": "BASE64_CIPHERTEXT_TAG"
  },
  "recipients": [
    {
      "recipientId": "team-analytics",
      "kekRef": "kms/.../analytics-kek",
      "encryptedDek": "BASE64_WRAPPED_DEK_1"
    },
    {
      "recipientId": "team-accounting",
      "kekRef": "kms/.../accounting-kek",
      "encryptedDek": "BASE64_WRAPPED_DEK_2"
    }
  ]
}
~~~

**New risk:** every recipient capable of unwrapping the DEK can decrypt the entire payload within that scope. Adding a recipient is a **permission expansion**, not a harmless metadata edit.

### 14.1. Design Rules

- Cap recipient count and header size to avoid DoS.
- Never select a recipient solely because a client sent an arbitrary `recipientId`.
- Bind each recipient's authorization to key policy/owner and purpose.
- Define recipient revocation clearly: merely deleting one `encryptedDek` entry **does not revoke a plaintext DEK** already obtained by that recipient.
- To prevent a party from decrypting new data, a new DEK/recipient set is required per design.
- Evaluate how to protect **integrity of the recipient list**: modifications may be grant/revoke operations requiring auditing and approval.

### 14.2. Multi-KEK Rotation

Individual recipients may be rewrapped independently, but you must manage **transactions/revisions** and prevent races between add/remove recipient and rotation. If the DEK or any KEK is compromised, the exposure affects **the shared payload**, not merely a single header entry.

## 15. Envelope Metadata for Large Data and Chunked Encryption

For large payloads, reading/encrypting everything in RAM may not fit. A design can encrypt into multiple AEAD chunks, each with its own nonce/tag, using one or more DEKs per a key schedule.

~~~mermaid
flowchart TD
    H["Envelope header: suite, keyRef, wrapped DEK"] --> M["Authenticated manifest"]
    M --> C0["Chunk 0: nonce0 + ciphertext0 + tag0"]
    M --> C1["Chunk 1: nonce1 + ciphertext1 + tag1"]
    M --> C2["Chunk N: nonceN + ciphertextN + tagN"]
    A["Trusted object ID + expected total chunks"] --> M
~~~

### 15.1. Metadata Must Be Extended

- **Chunk index/sequence number**, authenticated total chunk count or end marker.
- **Nonce derivation strategy** and per-chunk key ID/version if changed.
- **Total length** and object identity must be bound.
- **Manifest integrity** prevents deleting, reordering, duplicating, or truncating chunks.
- **Format version** lets readers distinguish a whole-payload AEAD tag from per-chunk tags.

**Never slice ciphertext of a single AES-GCM operation into parts and assume each part is independently authenticated.** If using per-chunk encryption, a dedicated protocol must authenticate ordering and completeness.

### 15.2. Avoid Nonce Reuse on Retries/Multi-Writers

If chunks share the same DEK, the nonce strategy must guarantee uniqueness across multi-writers, restarts, retries, and rollbacks. Never reuse the same `(key, nonce)` for different plaintext merely because a chunk index reset to 0 after reconnecting.

### 15.3. Never Output Plaintext Chunks Before Overall Structure Is Valid

Even when each chunk has a valid AEAD tag, a truncated stream can have valid leading chunks while missing the tail. The application must detect **truncation/reordering/replay**, and avoid irreversible business processing before whole-stream integrity is verified per protocol.

## 16. Metadata in Databases and Object Storage

An illustrative relational schema:

~~~sql
CREATE TABLE protected_objects (
    object_id             VARCHAR(128) PRIMARY KEY,
    tenant_id             VARCHAR(128) NOT NULL,
    envelope_version      INTEGER NOT NULL,
    suite_id              VARCHAR(64) NOT NULL,
    kek_ref               VARCHAR(512) NOT NULL,
    encrypted_dek         BYTEA NOT NULL,
    gcm_nonce             BYTEA NOT NULL,
    ciphertext_and_tag    BYTEA NOT NULL,
    aad_schema_version    INTEGER NOT NULL,
    record_revision       BIGINT NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL
);
~~~

This syntax resembles **PostgreSQL** and is only a template. A real implementation requires provider-appropriate key version/context fields, indexes, access controls, retention, validation, schema migrations, and size constraints.

### 16.1. Store Alongside Ciphertext or Separate Manifest?

Both patterns can work:

- **In-band envelope:** header + encrypted DEK + ciphertext in a single blob; easy to back up atomically and move.
- **Out-of-band metadata:** metadata in DB/registry, payload in object storage; convenient for indexing, but must preserve **reference consistency**.

If metadata is separate:

1. Use object ID/ETag/version to lock onto the exact payload version.
2. When changing wrapping entries, use revision/CAS to block stale writers.
3. Backups must capture both payload and corresponding metadata.
4. Never store a "new encrypted DEK" while leaving an old `keyRef` in metadata.
5. Verify that replicas receive consistent updates.

### 16.2. Metadata Is Part of Backups

Backing up only ciphertext while losing the nonce, tag, encrypted DEK, or exact `keyRef` can make data **undecryptable**. Test restoring envelopes, schemas, KEK availability, and IAM recovery paths together.

## 17. KEK Rotation: Which Metadata Changes, Which Stays?

When rotating a **KEK** in normal conditions and the **DEK is uncompromised**, you can **rewrap the same DEK** under the new KEK. Usually:

| Component | Changes? | Why? |
|---|---|---|
| **Plaintext data / ciphertext** | Not necessarily | Old DEK is still used to read the payload |
| **Payload nonce/tag** | No | Payload AEAD was not re-run |
| **Payload AAD schema** | Usually no | Object/purpose bindings did not change |
| **Wrapped DEK** | **Yes** | DEK is wrapped by a different KEK/key material |
| **KEK ref/material version** | **Yes** | Readers must point to the new Unwrap path |
| **Wrap context/version** | Possibly | If wrap mechanism/context changed per policy |
| **Envelope record revision** | **Yes** | Supports transactional concurrency and blocks stale updates |
| **Audit/rotation event** | **Yes** | Tracks who/when/under which approval |

~~~mermaid
sequenceDiagram
    participant M as Rotation worker
    participant K as KMS/HSM
    participant D as Envelope store
    M->>D: Read envelope revision 12
    M->>K: Rewrap encrypted DEK v1 -> KEK v2
    K-->>M: New wrapped DEK + key reference
    M->>D: CAS update wrapped DEK, kekRef, revision 13
    D-->>M: Success or conflict
    M->>D: Readback version/context
    Note over M,D: Do not modify ciphertext/tag if DEK stays unchanged
~~~

### 17.1. Do Not Put Mutable Wrapping Fields into Payload AAD Without Planning

If the payload tag was computed with AAD containing **encrypted DEK bytes or KEK ref v1**, changing wrapping fields during rewrap causes readers to compute new AAD so **the old tag no longer matches**.

Design options:

- **Keep payload AAD stable** over tenant/object/purpose/suite/format, while protecting wrapped DEK via KMS context and metadata update controls.
- Or, if AAD must cover wrapping fields, **recompute the tag using a valid cryptographic operation** and verify consistency, rather than editing metadata independently.

Producing a valid new tag without recreating authentic AEAD encryption via an approved provider is not a simple "tag patch".

### 17.2. If the KEK or DEK Is Compromised

**Rewrap does not automatically cure plaintext DEK exposure.** If a DEK leaked, evaluate **generating a new DEK and re-encrypting payloads**. If a KEK leaked, adversaries may have collected old wrapped DEKs and unwrapped them offline; assess affected data/DEKs in the blast radius rather than only changing metadata.

## 18. DEK Rotation or Algorithm Suite Rotation: Metadata Impact

Replacing a **DEK** generally entails:

1. Generating a new DEK via CSPRNG/KMS/HSM.
2. Validly decrypting the old payload (with authorization and tag verification).
3. Re-encrypting under the new DEK, new nonce, and new tag.
4. Wrapping the new DEK under an allowed KEK.
5. Updating encrypted DEK, nonce, ciphertext/tag, key references, and format/revision as needed.
6. Committing atomically or through a checkpointed/CAS workflow.
7. Testing decryption/restore and preventing the old DEK from encrypting new data.

### 18.1. Algorithm Migration Is Not Just Renaming a Field

You cannot change `suite` from AES-GCM to another cipher while keeping the old ciphertext/tag. You must **validly decrypt and re-encrypt under the new protocol**, while handling historical data per versioning policy.

### 18.2. AAD Schema Migration

If the AAD schema changes from v2 to v3, readers still need to reconstruct v2 AAD for old ciphertexts. To bind additional fields into historical data's AAD, you must **regenerate the authentication tag** through an appropriate encryption/authentication operation, usually paired with migration/re-encryption.

**Never let decrypters drop AAD upon error**: doing so weakens or defeats contextual integrity checks.

## 19. Metadata Consistency Under Distributed Updates

Envelopes may be read/written by multiple services, jobs, or regions. A stale request can lose a key reference or overwrite a newly wrapped DEK.

### 19.1. Classic Failure Mode

1. Job A reads encrypted DEK wrapped by KEK v1 at revision 7.
2. Job B rewraps and updates to KEK v2 at revision 8.
3. Job A updates another metadata field using its stale record copy and accidentally writes back encrypted DEK v1.
4. The registry says v2, while the object points to v1 or loses its mapping.

If v1 is later destroyed, the data may become impossible to unwrap.

### 19.2. Compare-and-Swap

~~~sql
-- Illustrative syntax; varies by database/transaction.
UPDATE protected_objects
SET encrypted_dek = :new_wrapped_dek,
    kek_ref = :new_kek_ref,
    record_revision = record_revision + 1
WHERE object_id = :object_id
  AND tenant_id = :tenant_id
  AND record_revision = :expected_revision;
~~~

If updated rows equal 0, you must **re-read the record, inspect state, and re-evaluate**, never drop the revision predicate to force an overwrite.

### 19.3. No Shared ACID Transaction Between Database and KMS

KMS Rewrap and DB UPDATE usually do not share an ACID distributed transaction. Use:

- **Operation ID/idempotency key** and PREPARING/APPLYING/VERIFYING states.
- **KMS rewrap** under approved permissions.
- **CAS update** on headers with revision.
- **Readback** of encryptedDEK/keyRef/decryption capability per policy.
- **Reconciler** for timeouts/failures; never auto-destroy v1.
- **Audit events** recording old/new key references, actor, and outcome without plaintext DEKs.

### 19.4. Mind Multi-Region Replication

Data may replicate to region B before the new KEK is available or DR permissions are sufficient. Never treat a "region A metadata update succeeded" event as proof that all backups/replicas can decrypt.

## 20. Backups and Disaster Recovery: Metadata Must Also Be Restored

Even if ciphertext and encrypted DEKs are backed up completely, data may still be unreadable if **nonces, tags, `keyRef`/versions, AAD schemas, or KMS encryption contexts** are lost.

| Component | If Missing | Mitigation |
|---|---|---|
| Ciphertext | Encrypted data is lost | Storage backups and integrity checks |
| Nonce/tag | Cannot AES-GCM Decrypt/Verify | Store alongside record; specify tag layout |
| Encrypted DEK | Cannot recover data key | Back up atomically with payload/manifest |
| KEK reference/version | Selects wrong or missing key | Version-aware registry and provider metadata |
| KEK availability | Encrypted DEK exists but cannot unwrap | Key recovery/DR per policy |
| AAD/context schema | Cannot reconstruct verification bytes | Versioned encoding and test fixtures |
| Trusted object/tenant identity | Cannot prove exact data scope | Persist ownership in a trusted source |
| IAM recovery permissions | Recovery principal is denied | DR roles/JIT approval and audit |

### 20.1. Never Back Up Plaintext KEKs Next to Ciphertext

If plaintext KEKs sit alongside database snapshots in a bucket with shared read access, the boundary between key and data holds little value if that bucket leaks.

**Encrypted DEKs next to ciphertext are normal; plaintext KEKs belong in KMS/HSM or a separately protected recovery domain.**

### 20.2. Restore Tests Must Actually Decrypt

A meaningful recovery drill should:

1. Restore the envelope and metadata with matching versions.
2. Verify `keyRef`, material version, and trusted scope.
3. Have an approved recovery role call KMS with the corresponding context.
4. Unwrap the DEK, reconstruct the exact AAD, Decrypt, and Verify the tag.
5. Compare content against a test oracle or protected verification data.
6. Write audits and ensure no raw keys leaked into logs/snapshots.
7. Verify the same workflow across regions and historical backups per retention.

**Backup success does not guarantee decrypt/restore success.** Never destroy old KEKs until dependent encrypted DEKs have been rewrapped or retention obligations have expired.

## 21. Envelope Metadata Across the Key Lifecycle

~~~mermaid
flowchart LR
    G["Generate DEK / choose KEK"] --> E["Create envelope metadata"]
    E --> S["Store ciphertext + encrypted DEK"]
    S --> U["Decrypt per expected scope"]
    U --> R["Rotate: KEK rewrap / DEK re-encrypt"]
    R --> V["Update version + verify"]
    V --> T["Retire old key when dependencies clear"]
    T --> D["Revoke / Destroy upon approval"]
    A["Audit + inventory"] --> E
    A --> R
    A --> D
~~~

| Stage | What Role Does Metadata Play? |
|---|---|
| **Generation** | Records key origin, algorithm, key usage, owner, and KEK/DEK references |
| **Provisioning** | Binds tenant/purpose and IAM to key scope |
| **Encrypt** | Persists suite/version, nonce/tag, wrapped DEK, AAD/context schema |
| **Storage** | Protects record integrity, retention, and revision |
| **Decrypt** | Selects right key/version, checks AAD/authz, verifies tag |
| **Rotate KEK** | Updates encryptedDEK + KEK ref/context and metadata revision |
| **Rotate DEK** | Updates ciphertext/nonce/tag and new DEK material |
| **Revoke** | Supports tracing records/key versions and cached consumers |
| **Destroy** | Demonstrates encrypted DEK/backup dependencies have been resolved |

### 21.1. Key Inventory Linked to Envelopes

~~~text
KEK / material version
   |
   +-- encrypted DEK references
         |
         +-- dataset / object / tenant
         +-- envelope format + AAD schema
         +-- snapshots / archive / DR replicas
~~~

If you cannot trace encrypted DEKs relying on a KEK, operators have no sound basis to destroy the KEK without risking data loss.

### 21.2. Status Metadata Does Not Replace Provider Enforcement

A `status=REVOKED` column in a database does not block KMS Decrypt if the provider still allows it or the application cached the plaintext DEK. Verify **KMS observed state, IAM, reader behavior, cache invalidation, and audit**.

### 21.3. Crypto-Shredding Is Not Deleting `keyRef`

Crypto-shredding is only justified when the key material needed to decrypt has **genuinely been destroyed**, no in-scope copies/recovery paths remain, and other tenants' data is unaffected. Deleting `keyRef` from a database does not mean the KEK/DEK ceased to exist.

## 22. Fail-Safe Handling When Envelope Metadata Fails

| Situation | Do Not Do | How to Handle |
|---|---|---|
| Unknown envelopeVersion | Guess a parser | Reject or run an approved migration |
| Unknown suite | Fall back to AES-ECB or unencrypted | Reject per allowlist |
| Missing nonce/tag | Return unauthenticated plaintext | Reject record |
| Wrong encryption context | Brute-force many keys/contexts | Fail and inspect metadata source |
| AAD mismatch | Drop AAD to make it readable | Treat as integrity/authz failure |
| Unknown keyRef | Use a default master key | Check registry/key policy, fail-closed |
| Tag verification failure | Consume unauthenticated output | Never return plaintext |
| Oversized header / deep nesting | Allocate buffers arbitrarily | Enforce schema and size bounds before decode |
| KMS timeout/outage | Generate a hard-coded emergency key | Fail-safe or approved recovery path |
| Stale revision | Overwrite newer metadata | CAS, retry/reconcile after re-reading |
| Duplicated JSON fields | Pick whichever parser chooses | Reject ambiguous input |
| Audit lacks coverage | Claim zero misuse occurred | State evidence gaps explicitly |

Errors returned to clients should avoid revealing whether **another tenant's key or object exists**, while internal logs may need error codes sufficient for investigation without **containing plaintext DEKs, passwords, bearer tokens, or sensitive data**.

## 23. Case Study: Swapping Envelopes Between Two Tenants

A SaaS stores invoices for tenants A and B. The reader takes `tenantId` from the JSON envelope to build AAD without **comparing it against the authenticated tenant**. An attacker copies a complete valid envelope from tenant B into tenant A's object path.

### 23.1. Why Can the Tag Still Pass?

The ciphertext, DEK, and AAD read from envelope B remain self-consistent. A valid AEAD tag **does not automatically prove the content belongs to object A**.

### 23.2. How to Fix It

1. Authenticate user/tenant A via the identity provider.
2. Verify read permission on `invoice-901` against a trusted registry/data model.
3. Build AAD from **expected tenant/object/purpose** obtained from verified data, not solely from the envelope.
4. Validate `keyRef` belongs to scope A and pass the exact KMS context.
5. Decrypt with AAD derived from expected scope and verify the tag.
6. Reject when B's envelope was swapped onto object A; audit the cross-tenant anomaly.

**Lesson:** envelope metadata must be bound to **independent identity and object ownership sources**, never validating permissions from fields an attacker can copy.

## 24. Case Study: KEK Rewrap Breaks Payload Tag

A system defines AES-GCM AAD containing `tenantId`, `objectId`, **`kekRef`, and `encryptedDEK` bytes**. When rotating KEK v1 to v2, the worker only rewraps the DEK and replaces `keyRef`/`encryptedDEK` in the header.

### 24.1. Result

The payload did not change, yet readers compute new AAD, causing the old GCM tag to mismatch. Data can become **undecryptable** after a rotation meant to change only the wrapper.

### 24.2. Redesign

- Choose **stable payload AAD** over tenant/object/purpose/suite/format.
- Protect wrapped DEKs with **KMS authenticated context and key policy**, preventing callers from altering `keyRef` arbitrarily.
- Use transactions/CAS for updating wrapped DEK, `keyRef`, and revision.
- Verify readers can still unwrap the DEK and validate the payload tag.
- Do not destroy KEK v1 before all required objects/backups have migrated.

If historical data already bound wrapping fields inside AAD, migrate by legitimately recomputing payload AEAD/tags rather than altering metadata on its own.

## 25. Case Study: Archive Still Has Ciphertext but Lacks Envelope Metadata

An archive preserves ciphertexts and encrypted DEKs, yet discarded **wrap context version, original `objectId`, and KEK material reference**. Several years later, the KEK alias changed and the AAD schema was upgraded.

Backup restoration succeeds, yet KMS Unwrap or AES-GCM Verify fails.

### 25.1. Prevention

- Define a **self-describing envelope** and versioned schemas.
- Retain provider-appropriate key references/material versions, context schemas, and trusted object identities.
- Keep **test fixtures/known-answer records** for every format version.
- Test DR on multi-generation archives, not just the newest data.
- Maintain KEK availability/reader support throughout retention.
- Rewrap/migrate before retiring legacy KEKs/parsers.
- Never skip tag verification or guess keys using uncontrolled heuristics.

**Sufficient metadata is not everything:** if the KEK was genuinely destroyed with no recovery path remaining, metadata cannot recreate lost random key material.

## 26. Envelope Metadata Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Envelope matches valid suite/version/keyRef/context | KMS Unwrap + AEAD Verify succeed |
| Unsupported envelopeVersion | Reject |
| Suite changed to AES-ECB/none | Reject per allowlist |
| Nonce length mismatches sample AES-GCM suite | Reject |
| Tag/ciphertext altered by 1 byte | Decryption fails |
| Trusted scope tenant A differs from record tenant B | Reject before KMS call |
| Entire envelope copied from object B to A | Denied from being read as object A |
| `keyRef` altered out of scope | Rejected by IAM/key policy/allowlist |
| Encrypted DEK bytes corrupted | Unwrap or AEAD verification fails |
| KMS context differs from wrap time | Unwrap fails if provider binds context |
| Header contains duplicate JSON keys | Parser rejects per schema |
| Malformed Base64/format or oversized header | Reject before large allocations |
| Supported legacy AAD schema version | Reader constructs exact old AAD bytes |
| Banned legacy insecure algorithm | Reject/migrate, never downgrade |
| KEK rewrap with unchanged DEK and stable AAD | Wrapped DEK/keyRef change; payload tag stays valid |
| Rewrap alters fields bound in old AAD | Negative test catches error |
| DEK rotation | Ciphertext, nonce/tag, and wrapped DEK update |
| Multi-recipient, unauthorized addition | Rejected by approval/policy |
| Removing a recipient wrapper after DEK leak | Do not treat plaintext DEK as revoked from that party |
| Chunked stream reordered/truncated | Authenticated chunk manifest detects it |
| Nonce repeated under same DEK/multi-writer | Prevented or errored by design/tests |
| KMS rewrap succeeded yet DB update failed | Handled by reconciler; not reported completed |
| CAS conflict between rotation jobs | Stale write rejected, controlled retry |
| Backup missing nonce/wrapped DEK/context | Caught by restore tests |
| Old KEK still has archive dependencies | Blocked by destruction guard |
| KMS disabled while app caches plaintext DEK | Caught by cache-handling and revocation tests |
| Audit of envelope operations | Actor, keyRef/version, suite/outcome; no raw keys |
| Cross-region backup | Verified key recovery and decryption capability |

**Do not run only Encrypt/Decrypt round-trips**, because a program can still decrypt successfully while IAM is overly broad, headers allow key substitution, or readers omit tenant authorization checks.

## 27. Common Mistakes, Checklist, and Self-Check Questions

### 27.1. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing plaintext DEK next to ciphertext | Storage leak exposes data | Wrapped DEK, separate KEK in KMS/HSM |
| Missing nonce/tag | Data cannot AEAD Decrypt/Verify | Self-describing envelope |
| Storing only a "current" alias | Cannot decrypt old data after rotation | Provider-appropriate key ref/version |
| Confusing envelopeVersion with KEK version | Reader chooses wrong format or key | Separate version fields |
| Letting headers freely select the cipher suite | Algorithm downgrade | Algorithm allowlist |
| Building AAD from non-canonical JSON | Reader builds different bytes | Binary length-prefix / canonical schema |
| Taking tenant from client or self-declared envelope | Cross-tenant decryption oracle | Trusted expected scope |
| Failing to bind object identity | Copying envelope onto another object | Bind AAD to expected object |
| Ignoring tag/AAD upon error | Accepts unauthenticated plaintext | Fail-closed |
| Putting encryptedDEK/keyRef in payload AAD while expecting independent rewrap | Rotation breaks valid tags | Separate mutable wrapping from stable payload binding |
| Leaving wrapping metadata unprotected | Key substitution / recipient tampering | KMS context, IAM, and workflow |
| Changing algorithm field while keeping old ciphertext | Corrupted data and policy violation | Decrypt/re-encrypt migration |
| Unbounded header size / JSON depth | Denial of service | Parser bounds |
| Logging DEKs/secrets during investigation | Creates a new leak vector | Metadata-only audits |
| Unverified recipient lists | Expands DEK sharing access | Approvals and access scope |
| Chunking without a manifest | Truncation/reordering undetected | Authenticated chunk protocol |
| Updating KMS/DB without revisions | Stale writer rolls back metadata | CAS, idempotency, reconciliation |
| Destroying KEK while backups still hold encrypted DEKs | Loss of recoverability | Dependency inventory and DR tests |
| Deleting `keyRef` and calling it crypto-shredding | Secrets/backups may still exist | Verify physical destruction/recovery state |
| Testing only the newest format | Legacy data becomes unreadable | Versioned fixtures and backward compatibility |

### 27.2. Production Design Checklist

Before approving an **Envelope metadata** format:

- **Scope:** are purpose, tenant, object, algorithm/key usage, and retention defined?
- **Required fields:** are envelope/suite version, keyRef/material version, encryptedDEK, nonce, tag, and context schema sufficient for decryption?
- **Key protection:** are plaintext DEK/KEK isolated from ciphertext read access?
- **AAD:** is the byte-level format stable, using expected object/tenant/purpose from a trusted source?
- **KMS:** does wrap context fit provider rules, and are keyRef in allowlist and grants scoped?
- **Authorization:** are user/workload/tenant/object checked before Unwrap?
- **Format policy:** are unsupported suites, duplicate keys, invalid inputs, and downgrades rejected?
- **Nonce/tag:** is AES-GCM nonce unique per DEK, and is the tag checked before consuming plaintext?
- **Mutable metadata:** is there a dedicated workflow for wrapped DEK/keyRef/revision that preserves payload AAD?
- **Versioning:** are envelope, suite, key material, and AAD/context schema distinguished?
- **Multi-recipient:** do adding/removing recipients enforce approvals, audits, and limits?
- **Chunking:** are sequences, total length, and authenticated manifests protected?
- **Concurrency:** are CAS, operation IDs, retries/idempotency, and KMS/DB reconciliation implemented?
- **Backup/DR:** are metadata, schemas, and KEK recovery preserved; have restores across versions been tested?
- **Lifecycle:** are rewrap vs. re-encrypt, revocation, cached DEKs, and destruction dependencies addressed?
- **Audit:** are actor, keyRef/version, operation, and outcome logged without raw secrets?
- **Tests:** are tampering, cross-tenant, parsing, nonces, downgrades, regions, migrations, and rollbacks tested?

### 27.3. Self-Check Questions

**Question 1. Can an encrypted DEK be stored alongside ciphertext?**  
**Answer:** Yes. That is the standard envelope encryption pattern as long as the KEK and Unwrap permissions are protected separately and the wrapped DEK is appropriately guarded.

**Question 2. Are `envelopeVersion` and KEK material version the same?**  
**Answer:** No. One describes the format, while the other describes the key material used for unwrapping.

**Question 3. Do AES-GCM nonces and tags need to be kept secret?**  
**Answer:** Typically no. Nonces must be unique under the same key, and tags must be verified.

**Question 4. How does AAD differ from a KMS encryption context?**  
**Answer:** AAD authenticates the payload data; KMS context can authenticate DEK wrapping. They are not automatically linked unless designed by the application.

**Question 5. If an entire valid envelope is copied from object A to object B, can the tag still pass?**  
**Answer:** Yes. Expected object identity from a trusted source is required to prevent object swapping.

**Question 6. Why should encrypted DEK bytes not be put into payload AAD if you want independent rewrap?**  
**Answer:** Rewrap alters the encrypted DEK bytes, causing the old tag to mismatch the new AAD. Protect wrapping fields separately.

**Question 7. When a DEK is compromised, is rewrapping under a new KEK enough?**  
**Answer:** No. Anyone holding the plaintext DEK can still decrypt ciphertexts; evaluate replacing the DEK and re-encrypting.

**Question 8. Is `keyRef` a decryption permission?**  
**Answer:** No. IAM/KMS policies and object/tenant authorization govern access.

**Question 9. Why must metadata sizes be bounded before decoding?**  
**Answer:** To prevent unbounded memory allocation or KMS calls from forged inputs, mitigating DoS risks.

**Question 10. When KMS rewrap succeeds but the DB has not yet updated, what should be done?**  
**Answer:** Use workflows/reconcilers and revisions to recover consistently; never declare completion or delete the old KEK.

**Question 11. Are backing up ciphertext and encrypted DEK alone enough to restore?**  
**Answer:** Not necessarily. You also need nonces, tags, format/AAD/context schemas, KEK availability, and recovery permissions.

**Question 12. Does crypto-shredding mean deleting `keyRef` in metadata?**  
**Answer:** No. You must destroy actual key material and account for all copies and recovery paths.

**Question 13. Is a `headerSignature`/MAC always required?**  
**Answer:** No. It depends on which fields are already covered by AEAD AAD, authenticated wrapping, or a trusted metadata domain.

**Question 14. In chunked encryption, does a valid tag on every chunk guarantee the whole file is intact?**  
**Answer:** No. You must protect chunk count, ordering, and stream completeness.

**Question 15. Does KMS `DisableKey` automatically invalidate a DEK cached in RAM?**  
**Answer:** Not automatically. Enforce TTLs/usage limits, cache invalidation, and policy checks in consumers.

---

**Key takeaway:** **Envelope metadata** is the data and cryptographic safety contract enabling selection of the **right DEK/KEK, algorithm, nonce/tag, AAD, KMS context, key material version, and trusted object scope**. A solid design both **separates plaintext keys from ciphertext** and protects **critical metadata from swapping/downgrades**, preserving the ability to **rewrap, re-encrypt, back up/restore, audit, revoke, and destroy** without losing valid data or opening cross-tenant decryption paths.
