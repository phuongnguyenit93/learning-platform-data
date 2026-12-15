# Wrapping a DEK with a KEK

## Exercise Objectives

In this hands-on exercise, you will build a small envelope encryption flow in Java 17. Data is encrypted using a Data Encryption Key (DEK); the DEK is wrapped using a Key Encryption Key (KEK). The application stores the ciphertext and wrapped DEK along with metadata so it can decrypt using the exact key version.

Upon completion, you will be able to:

- Explain the distinct roles of a DEK and a KEK.
- Generate a DEK and a KEK using `KeyGenerator` with `SecureRandom`.
- Encrypt a payload with AES-GCM and authenticate Additional Authenticated Data (AAD).
- Wrap and unwrap a DEK with AES Key Wrap (AES-KW, RFC 3394) via Java JCA.
- Store an envelope containing only the wrapped DEK, nonce, ciphertext/tag, and key reference.
- Handle wrong KEK, modified wrapped DEK, wrong AAD, and wrong key version.
- Describe how to swap a KEK by rewrapping the DEK without re-encrypting the payload.
- Distinguish rewrap from re-encryption when a DEK is compromised.
- Transition the local lab model to a KMS/HSM without exporting the KEK.

## 1. Problem Statement

An invoice storage service needs to encrypt data before writing it to object storage. If a single key is used directly for all records, key rotation or key exposure could impact a large scope of data. The team chooses envelope encryption:

- Each record has a random DEK.
- The DEK encrypts the payload using AES-256-GCM.
- A separately managed KEK is used to wrap the DEK.
- Object storage only stores the wrapped DEK and ciphertext along with necessary metadata.
- The KEK is referenced by key ID/version; in production, the KEK resides in a KMS/HSM.

When reading a record, the application resolves the exact KEK version, unwraps the DEK, and then uses the DEK to authenticate and decrypt the payload. The KEK never needs to leave the cryptographic boundary.

## 2. Architecture to Build

```mermaid
flowchart TD
    P[Plaintext invoice] --> E[AES-256-GCM encrypt]
    D[Generate random DEK] --> E
    D --> W[AES-KW wrap]
    K[KEK in KMS/HSM or local lab] --> W
    E --> C[Ciphertext and tag]
    W --> WD[Wrapped DEK]
    C --> ENV[Stored envelope]
    WD --> ENV
    N[Nonce] --> ENV
    M[Key ID/version and metadata] --> ENV
```

The two keys have distinct responsibilities:

| Component | Responsibility | Storage location in production |
|---|---|---|
| DEK | Encrypt/decrypt the payload | In memory only as long as needed; persisted form is wrapped |
| KEK | Wrap/unwrap the DEK | KMS/HSM or protected cryptographic boundary |
| Wrapped DEK | Allows recovering the DEK when authorized to use the KEK | Database/object metadata |
| Key reference | Selects the right KEK resource/version | Verified envelope/configuration |
| Nonce and tag | AES-GCM parameters and authentication proof | Stored with ciphertext |

## 3. Distinguishing Encryption from Key Wrapping

This lab uses two separate operations:

1. `AES/GCM/NoPadding` encrypts the payload using the DEK. GCM provides confidentiality and integrity/authenticity; the tag is verified before plaintext is returned successfully.
2. `AESWrap` wraps the DEK using the KEK according to AES Key Wrap (RFC 3394). This is a key wrapping algorithm with a dedicated integrity check for the wrapped key.

Do not use the KEK directly to encrypt invoices. Do not use a DEK as a KEK either. Separating roles keeps rotation and access control clear.

## 4. Environment Setup

Requirements:

- JDK 17 or higher.
- A Java Cryptography Architecture (JCA) provider supporting `AES/GCM/NoPadding` and `AESWrap`.
- An empty Java project or dedicated lab directory.
- If using JUnit, add JUnit Jupiter 5 to the build tool's test scope.

In the lab, the KEK is generated in memory to make the flow easy to observe. This is strictly a simulation. Production must create or manage KEKs inside a KMS/HSM; do not place KEKs in source code, `.properties` files, environment variables, or object storage.

Check the JDK:

```bash
java -version
javac -version
```

You do not need to load production secrets or real data to complete this exercise.

## 5. Data and Metadata Rules

A minimal envelope needs to store:

| Field | Meaning |
|---|---|
| `formatVersion` | Envelope format version |
| `kekId` | KEK identifier or KMS key reference |
| `kekVersion` | Specific version used to wrap the DEK |
| `wrappingAlgorithm` | `AES-KW` / RFC 3394 in the lab |
| `dataAlgorithm` | `AES-256-GCM` |
| `wrappedDek` | Wrapped DEK; not a plaintext DEK |
| `nonce` | 96-bit GCM nonce for the payload |
| `ciphertextAndTag` | Ciphertext with authentication tag |

AAD is typically constructed from trusted context such as tenant ID, record ID, purpose, and format version. AAD does not need to be secret, but must be byte-for-byte identical during decryption. In production, reconstruct AAD from verified metadata; do not blindly trust client-supplied AAD.

## 6. Step 1: Create KEK and DEK

Create two independent AES keys. The KEK is for wrapping; the DEK is for data encryption.

```java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

final class LabKeyFactory {
    private static final SecureRandom RANDOM = new SecureRandom();

    private LabKeyFactory() {}

    static SecretKey newAesKey(int bits) throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(bits, RANDOM);
        return generator.generateKey();
    }
}
```

Execute:

1. Call `LabKeyFactory.newAesKey(256)` to create a lab KEK.
2. Call the method again to create an independent DEK.
3. Do not print key bytes or call `getEncoded()` to log keys to the console.
4. Note in lab variables that the two keys have different purposes.

In production, DEKs may be generated via KMS `GenerateDataKey` or an in-process CSPRNG per policy. KEKs should be generated and kept in a KMS/HSM.

## 7. Step 2: Encrypt Payload with AES-GCM

GCM uses a 12-byte nonce per common profile and a 128-bit tag. Never reuse a nonce under the same key. In this lab, each envelope has its own DEK and the nonce is randomly generated using `SecureRandom`.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

final class DataEncryption {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    private DataEncryption() {}

    static byte[] newNonce() {
        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);
        return nonce;
    }

    static byte[] encrypt(SecretKey dek, byte[] plaintext,
                          byte[] nonce, byte[] aad)
            throws GeneralSecurityException {
        if (nonce == null || nonce.length != NONCE_BYTES || aad == null) {
            throw new IllegalArgumentException("Invalid GCM nonce or AAD");
        }
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(plaintext);
    }

    static byte[] decrypt(SecretKey dek, byte[] ciphertextAndTag,
                          byte[] nonce, byte[] aad)
            throws GeneralSecurityException {
        if (nonce == null || nonce.length != NONCE_BYTES || aad == null
                || ciphertextAndTag == null
                || ciphertextAndTag.length < TAG_BITS / 8) {
            throw new IllegalArgumentException("Malformed GCM input");
        }
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(ciphertextAndTag);
    }
}
```

During decryption, `doFinal` verifies the tag. If the tag or AAD is wrong, the provider throws an authentication error such as `AEADBadTagException`; the application must not return partial plaintext or fall back to an unauthenticated mode.

## 8. Step 3: Build AAD from Context

AAD binds the ciphertext to the tenant, record, and purpose. Modifying a field must cause decryption to fail.

Example lab context:

```java
import java.nio.charset.StandardCharsets;

final class InvoiceContext {
    private InvoiceContext() {}

    static byte[] aad(String tenantId, String invoiceId) {
        String canonical = "v1|tenant=" + tenantId
                + "|invoice=" + invoiceId
                + "|purpose=invoice-data";
        return canonical.getBytes(StandardCharsets.UTF_8);
    }
}
```

The lab uses controlled IDs that do not contain the `|` delimiter. Production should use versioned canonical encoding with unambiguous field representation, such as length-prefixed serialization or a specified canonical format. Do not arbitrarily concatenate strings containing user-controlled data.

## 9. Step 4: Wrap the DEK with AES-KW

Java JCA provides the `AESWrap` transformation on supported providers. `Cipher.WRAP_MODE` accepts the KEK and `wrap` accepts the DEK. With AES-KW per RFC 3394, the input must be at least 16 bytes long and a multiple of 8 bytes. An AES-256 DEK is 32 bytes long, satisfying the requirement; the wrapped output is 40 bytes long.

```java
import java.security.GeneralSecurityException;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;

final class KeyWrapping {
    private KeyWrapping() {}

    static byte[] wrapDek(SecretKey kek, SecretKey dek)
            throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AESWrap");
        cipher.init(Cipher.WRAP_MODE, kek);
        return cipher.wrap(dek);
    }

    static SecretKey unwrapDek(SecretKey kek, byte[] wrappedDek)
            throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AESWrap");
        cipher.init(Cipher.UNWRAP_MODE, kek);
        return (SecretKey) cipher.unwrap(
                wrappedDek, "AES", Cipher.SECRET_KEY);
    }
}
```

Execute:

1. Use the KEK created in step 1.
2. Call `KeyWrapping.wrapDek(kek, dek)`.
3. Verify that the wrapped DEK length is 40 bytes for a 32-byte DEK per RFC 3394.
4. Do not serialize or log plaintext DEK/KEK.
5. Store the wrapped DEK as part of the envelope.

AES-KW does not use a nonce or AAD like AES-GCM. If context binding is needed in KMS, use the encryption context/API policy supported by the KMS. In this lab, AAD protects the payload authenticated at the AES-GCM layer; do not confuse it with KMS context binding.

## 10. Step 5: Model the Envelope

The envelope stores key references and encrypted bytes. Arrays are defensively copied so callers cannot mutate internal data after creating the record.

```java
import java.util.Objects;

record Envelope(
        int formatVersion,
        String kekId,
        int kekVersion,
        String wrappingAlgorithm,
        String dataAlgorithm,
        byte[] wrappedDek,
        byte[] nonce,
        byte[] ciphertextAndTag) {

    Envelope {
        Objects.requireNonNull(kekId);
        Objects.requireNonNull(wrappingAlgorithm);
        Objects.requireNonNull(dataAlgorithm);
        Objects.requireNonNull(wrappedDek);
        Objects.requireNonNull(nonce);
        Objects.requireNonNull(ciphertextAndTag);
        if (formatVersion < 1 || kekVersion < 1) {
            throw new IllegalArgumentException("Invalid envelope version");
        }
        if (nonce.length != 12 || ciphertextAndTag.length < 16) {
            throw new IllegalArgumentException("Malformed GCM envelope fields");
        }
        wrappedDek = wrappedDek.clone();
        nonce = nonce.clone();
        ciphertextAndTag = ciphertextAndTag.clone();
    }

    @Override
    public byte[] wrappedDek() {
        return wrappedDek.clone();
    }

    @Override
    public byte[] nonce() {
        return nonce.clone();
    }

    @Override
    public byte[] ciphertextAndTag() {
        return ciphertextAndTag.clone();
    }
}
```

Do not include KEK or plaintext DEK in the record. `kekId` and `kekVersion` are routing metadata; the application must validate them against tenant, purpose, and a trusted inventory before resolving the key.

## 11. Step 6: Combine the Encrypt and Wrap Flow

Logical sequence:

1. Generate a new DEK for the record.
2. Generate a new nonce.
3. Build AAD from verified tenant/record/purpose.
4. Encrypt the plaintext using the DEK and AES-GCM.
5. Wrap the DEK using the KEK and AES-KW.
6. Construct the envelope with KEK ID/version, wrapped DEK, nonce, and ciphertext/tag.
7. Persist the envelope along with the record ID and business metadata.

```mermaid
sequenceDiagram
    participant App as Invoice service
    participant K as KEK provider
    participant DB as Object storage
    App->>App: Generate DEK and nonce
    App->>App: AES-GCM encrypt(plaintext, AAD)
    App->>K: Wrap DEK using KEK reference
    K-->>App: Wrapped DEK
    App->>DB: Store envelope metadata and ciphertext
```

In the local lab, `KeyWrapping` takes `SecretKey kek`. In production, replace this call with KMS/HSM `WrapKey` or `Encrypt` per the provider's contract; the KEK is referenced only by ID and never exported to the application.

## 12. Step 7: Unwrap DEK and Decrypt

When reading a record:

1. Read the envelope and extract key ID/version.
2. Verify that the key reference belongs to the right tenant/environment/purpose.
3. Resolve the exact KEK version.
4. Use the KEK to unwrap the DEK.
5. Reconstruct AAD from trusted context.
6. Use the DEK, nonce, ciphertext/tag, and AAD to decrypt with AES-GCM.
7. Return plaintext only after the tag is verified.

Do not fall back to the "current KEK" if the version in the envelope does not exist. If the key version cannot be found, return a controlled error and generate an audit event; falling back could select the wrong key or cross a tenant boundary.

## 13. Step 8: Complete Lab Program

Combine the `LabKeyFactory`, `DataEncryption`, `InvoiceContext`, `KeyWrapping`, and `Envelope` classes above. Add the local lab resolver and the following service to perform bidirectional operations:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Objects;
import javax.crypto.SecretKey;

interface LabKekResolver {
    SecretKey resolve(String kekId, int kekVersion);
}

final class InvoiceEnvelopeService {
    private static final String WRAP_ALGORITHM = "AES-KW-RFC3394";
    private static final String DATA_ALGORITHM = "AES-256-GCM";

    private InvoiceEnvelopeService() {}

    static Envelope encryptAndWrap(
            String kekId, int kekVersion, SecretKey kek,
            String tenantId, String invoiceId, String plaintext)
            throws GeneralSecurityException {
        SecretKey dek = LabKeyFactory.newAesKey(256);
        byte[] nonce = DataEncryption.newNonce();
        byte[] aad = InvoiceContext.aad(tenantId, invoiceId);
        byte[] clear = plaintext.getBytes(StandardCharsets.UTF_8);
        byte[] ciphertextAndTag = DataEncryption.encrypt(
                dek, clear, nonce, aad);
        byte[] wrappedDek = KeyWrapping.wrapDek(kek, dek);

        return new Envelope(
                1, kekId, kekVersion, WRAP_ALGORITHM, DATA_ALGORITHM,
                wrappedDek, nonce, ciphertextAndTag);
    }

    static String unwrapAndDecrypt(
            Envelope envelope, LabKekResolver resolver,
            String expectedKekId, int expectedKekVersion,
            String tenantId, String invoiceId)
            throws GeneralSecurityException {
        Objects.requireNonNull(envelope);
        if (envelope.formatVersion() != 1
                || !WRAP_ALGORITHM.equals(envelope.wrappingAlgorithm())
                || !DATA_ALGORITHM.equals(envelope.dataAlgorithm())
                || !expectedKekId.equals(envelope.kekId())
                || expectedKekVersion != envelope.kekVersion()) {
            throw new IllegalArgumentException(
                    "Envelope metadata does not match trusted key policy");
        }

        SecretKey kek = Objects.requireNonNull(
                resolver.resolve(expectedKekId, expectedKekVersion),
                "KEK version is unavailable");
        SecretKey dek = KeyWrapping.unwrapDek(kek, envelope.wrappedDek());
        byte[] aad = InvoiceContext.aad(tenantId, invoiceId);
        byte[] plaintext = DataEncryption.decrypt(
                dek, envelope.ciphertextAndTag(), envelope.nonce(), aad);
        return new String(plaintext, StandardCharsets.UTF_8);
    }
}
```

This is a local teaching sample. `LabKekResolver` returns an in-memory key solely to simulate the lab registry. In production, the resolver must validate tenant/purpose and invoke KMS/HSM unwrap by key reference; it does not return KEK bytes to the application. `expectedKekId`/version must come from trusted policy rather than being read back from the unverified envelope itself. You also need input size limits, tenant authorization checks, auditing, timeouts/retries, and in-memory plaintext management. Java/JVM/providers may create copies of keys in memory; you cannot claim complete erasure solely by overwriting a single array.

## 14. Step 9: Run the Happy Path

Generate a lab KEK, then:

```java
import javax.crypto.SecretKey;

SecretKey kek = LabKeyFactory.newAesKey(256);
LabKekResolver resolver = (keyId, version) -> {
    if (!"lab/tenant-a/kek".equals(keyId) || version != 1) {
        throw new IllegalArgumentException("Unknown lab KEK reference");
    }
    return kek;
};
Envelope envelope = InvoiceEnvelopeService.encryptAndWrap(
        "lab/tenant-a/kek", 1, kek,
        "tenant-a", "invoice-1001", "Hoa don thang 11");

String recovered = InvoiceEnvelopeService.unwrapAndDecrypt(
        envelope, resolver, "lab/tenant-a/kek", 1,
        "tenant-a", "invoice-1001");

if (!"Hoa don thang 11".equals(recovered)) {
    throw new AssertionError("Round-trip failed");
}
System.out.println("Envelope round-trip: PASS");
```

The expected output is `Envelope round-trip: PASS`. Do not print KEKs, DEKs, or plaintext in production logs; the print statement here is only a summary test result.

## 15. Step 10: Test Wrong KEK

Create another independent KEK and use it to unwrap the envelope. The AES-KW integrity check must reject the wrapped DEK.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.security.InvalidKeyException;
import javax.crypto.SecretKey;
import org.junit.jupiter.api.Test;

@Test
void wrongKekCannotUnwrapDek() throws Exception {
    SecretKey kek = LabKeyFactory.newAesKey(256);
    SecretKey wrongKek = LabKeyFactory.newAesKey(256);
    Envelope envelope = InvoiceEnvelopeService.encryptAndWrap(
            "lab/tenant-a/kek", 1, kek,
            "tenant-a", "invoice-1001", "synthetic invoice");

    assertThrows(InvalidKeyException.class, () ->
            KeyWrapping.unwrapDek(wrongKek, envelope.wrappedDek()));
}
```

Place the test methods inside a JUnit 5 test class, such as `EnvelopeCryptoTest`. If the test does not fail as expected, check the provider, transformation, and how the test obtains the independent KEK. Do not "fix" the test by removing the integrity check.

## 16. Step 11: Test Modified Wrapped DEK

AES-KW has an integrity check. Modifying one byte of the wrapped DEK must cause unwrapping to fail.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.security.InvalidKeyException;
import javax.crypto.SecretKey;
import org.junit.jupiter.api.Test;

@Test
void modifiedWrappedDekIsRejected() throws Exception {
    SecretKey kek = LabKeyFactory.newAesKey(256);
    SecretKey dek = LabKeyFactory.newAesKey(256);
    byte[] wrapped = KeyWrapping.wrapDek(kek, dek);
    wrapped[wrapped.length - 1] ^= 0x01;

    assertThrows(InvalidKeyException.class,
            () -> KeyWrapping.unwrapDek(kek, wrapped));
}
```

Do not confuse the AES-KW integrity check with the AES-GCM authentication tag. The two layers protect two different artifacts: the wrapped DEK and the payload.

## 17. Step 12: Test Wrong AAD and Ciphertext

The DEK may unwrap successfully, yet the payload must still fail if the AAD or ciphertext is wrong.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import javax.crypto.AEADBadTagException;
import javax.crypto.SecretKey;
import org.junit.jupiter.api.Test;

@Test
void wrongAadCannotDecryptPayload() throws Exception {
    SecretKey dek = LabKeyFactory.newAesKey(256);
    byte[] nonce = DataEncryption.newNonce();
    byte[] originalAad = InvoiceContext.aad("tenant-a", "invoice-1001");
    byte[] ciphertext = DataEncryption.encrypt(
            dek, "synthetic invoice".getBytes(java.nio.charset.StandardCharsets.UTF_8),
            nonce, originalAad);
    byte[] wrongAad = InvoiceContext.aad("tenant-b", "invoice-1001");

    assertThrows(AEADBadTagException.class, () ->
            DataEncryption.decrypt(dek, ciphertext, nonce, wrongAad));
}
```

Create additional tests that modify one byte in the ciphertext/tag and modify the nonce. Both must be rejected by GCM authentication. Never return plaintext when the tag is invalid.

## 18. Step 13: Check Metadata and Tenant Isolation

A valid wrapped DEK can still be attached to the wrong tenant or record. Verify:

- `kekId` belongs to the right tenant and environment.
- `kekVersion` exists and is allowed for recipient usage.
- `formatVersion`, wrapping algorithm, and data algorithm are on the allowlist.
- AAD is constructed from verified tenant/record/purpose.
- Key reference cannot be replaced by the caller with an arbitrary ID.
- Tenant A cannot use tenant B's envelope to obtain plaintext.

Try changing `expectedKekId`, version, tenant ID, and invoice ID. Metadata mismatches must be rejected before unwrapping or decrypting.

Example test ensuring version mismatch verifies that the resolver was not invoked:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import javax.crypto.SecretKey;
import org.junit.jupiter.api.Test;

@Test
void wrongKekVersionIsRejectedBeforeResolve() throws Exception {
    SecretKey kek = LabKeyFactory.newAesKey(256);
    Envelope envelope = InvoiceEnvelopeService.encryptAndWrap(
            "lab/tenant-a/kek", 1, kek,
            "tenant-a", "invoice-1001", "synthetic invoice");
    LabKekResolver mustNotResolve = (keyId, version) -> {
        throw new AssertionError("Resolver must not run for mismatched metadata");
    };

    assertThrows(IllegalArgumentException.class, () ->
            InvoiceEnvelopeService.unwrapAndDecrypt(
                    envelope, mustNotResolve, "lab/tenant-a/kek", 2,
                    "tenant-a", "invoice-1001"));
}
```

## 19. Step 14: Persist the Envelope

In the lab, you can serialize the envelope into JSON/Base64 or write it to a binary file. Note:

- Binary fields must be encoded consistently, such as Base64URL.
- Do not write plaintext DEKs or KEKs.
- Store key ID/version, algorithms, and format version.
- Do not use a mutable alias as the sole identifier.
- AAD must be reconstructed from trusted metadata or stored in a canonical format with integrity binding.
- Database access and envelope backups still require access control.

Illustrative JSON example; byte values have been replaced with placeholders:

```json
{
  "formatVersion": 1,
  "kekId": "lab/tenant-a/kek",
  "kekVersion": 1,
  "wrappingAlgorithm": "AES-KW-RFC3394",
  "dataAlgorithm": "AES-256-GCM",
  "wrappedDek": "BASE64URL_WRAPPED_DEK",
  "nonce": "BASE64URL_NONCE",
  "ciphertextAndTag": "BASE64URL_CIPHERTEXT_AND_TAG"
}
```

Placeholders are not decryptable data. Do not use this example as a production configuration.

## 20. Step 15: KEK Rotation via Rewrap

Suppose an envelope is using KEK version 1. Upon rotation, create KEK version 2. If the DEK is still trustworthy and has not been compromised, you can:

1. Resolve KEK version 1.
2. Unwrap the old DEK.
3. Wrap the same DEK with KEK version 2.
4. Update `kekId`/`kekVersion` in the envelope atomically.
5. Keep ciphertext, nonce, and tag unchanged.
6. Verify decryption after rewrap.
7. Retire KEK version 1 only when no envelopes/backups need it.

Rewrapping replaces the protection layer around the DEK; it does not require decrypting and re-encrypting the payload. However, if the DEK has been compromised, rewrapping the same DEK does not restore confidentiality. In that case, a new DEK must be generated and the data re-encrypted.

To preserve the ability to rewrap without re-encrypting the payload, the data encryption AAD in the example binds tenant, record, purpose, and format version, not KEK version. Key ID/version must still be verified by a trusted resolver/policy; with a KMS, a dedicated encryption context can be used for wrap/unwrap operations.

## 21. Step 16: KMS/HSM in Production

In production, the application should not receive KEK bytes. A typical model:

```mermaid
sequenceDiagram
    participant App as Application
    participant KMS as KMS/HSM
    participant Store as Database
    alt KMS generates the DEK
        App->>KMS: GenerateDataKey
        KMS-->>App: Plaintext DEK and encrypted DEK
    else Application generates the DEK
        App->>KMS: WrapKey(DEK)
        KMS-->>App: Wrapped DEK
    end
    App->>App: AES-GCM encrypt with DEK
    App->>Store: Store ciphertext and wrapped DEK
    Note over App: Discard plaintext DEK as soon as practical
    App->>KMS: UnwrapKey(wrapped DEK, context)
    KMS-->>App: Plaintext DEK to authorized workload
    App->>App: AES-GCM verify and decrypt
```

Specific APIs depend on the provider. `GenerateDataKey` typically lets the KMS generate a DEK and return both the plaintext DEK and an encrypted DEK; `WrapKey`/`Encrypt` may accept an application-generated DEK and return wrapped bytes. These are two alternative flows; choose based on provider and policy. Requirements:

- Use short-lived workload identities.
- Grant `GenerateDataKey`/`Encrypt`/`Decrypt`/`UnwrapKey` permissions for the exact key and purpose.
- Use encryption context if supported by the KMS to bind tenant/purpose.
- Do not log plaintext DEKs or credentials.
- Keep KEKs non-exportable if required by policy.
- Audit principal, key ID/version, operation, context, and outcome.

## 22. Step 17: Testing Failures and Retries

Simulate the following failures:

- KMS timeout before processing the request.
- KMS finishes processing but the response times out.
- Workload identity expires.
- Key version is disabled or scheduled for deletion.
- Permission is revoked mid-batch.
- Database write of the envelope fails after the DEK was wrapped.
- Audit sink fails to receive events.

Design idempotency and reconciliation to avoid creating orphan envelopes or losing wrapped DEKs. Do not retry infinitely on wrong key, tag, or policy errors. When an operation's outcome is unknown, look up by request ID/idempotency token before retrying.

## 23. Step 18: Testing Backup and Restore

Backups must preserve ciphertext, wrapped DEK, nonce, tag, version metadata, and key dependencies. A successful backup does not prove the data can be restored.

Perform a restore in a test environment:

1. Restore the object and metadata.
2. Resolve the exact KEK version or an approved replica.
3. Unwrap the DEK.
4. Reconstruct AAD from verified context.
5. Decrypt and verify the tag.
6. Compare the plaintext against a known fixture or digest.
7. Revoke temporary recovery permissions after the test.

Do not export a KEK outside the HSM solely to make backups easier. Use the provider's backup/restore mechanisms and dual control when required.

## 24. Common Errors

| Error | Cause | How to handle |
|---|---|---|
| `NoSuchAlgorithmException: AESWrap` | Provider does not support the transformation | Check provider/JDK and allowed profiles |
| `InvalidKeyException` during unwrap | Wrong KEK, modified wrapped DEK, or integrity check failure | Check key reference/version and preserve envelope for investigation |
| `AEADBadTagException` | Wrong DEK, nonce, AAD, ciphertext, or tag | Do not return plaintext; inspect metadata/context and data source |
| Key not found on decrypt | Wrong or retired key ID/version | Resolve inventory and recovery policy; do not fall back randomly |
| Restore failed | Backup missing wrapped DEK/metadata or key dependency | Fix backup manifest and run a restore drill |
| Rotation breaks readability | Retired old KEK before rewrap/retention completed | Retain controlled recipient access for old data |

Do not write stack traces containing secrets or plaintext to logs. Log only error category, request ID, key reference, and correlation ID per policy.

## 25. AES-KW and AES-KWP

AES-KW per RFC 3394 is suitable for key material with a minimum length of 16 bytes and a multiple of 8 bytes. AES-KWP per RFC 5649 adds padding to support inputs that do not meet AES-KW's length requirements.

Do not manually pad a DEK and call AES-KW without a defined format/policy. Select the proper wrapping algorithm and record it explicitly in metadata. JCA providers may name transformations differently; verify provider documentation and corresponding test vectors.

NIST SP 800-38F specifies the AES Key Wrap and AES Key Wrap with Padding methods. RFC 3394 and RFC 5649 are the technical specifications for these two formats.

## 26. Lab Completion Checklist

- [ ] Generated independent KEK and DEK using `KeyGenerator`/`SecureRandom`.
- [ ] Used an AES-256-GCM DEK to encrypt the payload.
- [ ] Used a fresh nonce and a 128-bit tag.
- [ ] Constructed AAD from tenant, record, and purpose.
- [ ] Used `AESWrap` with `Cipher.WRAP_MODE` to wrap the DEK.
- [ ] Used `Cipher.UNWRAP_MODE` to recover the DEK.
- [ ] Envelope stores only wrapped DEK and metadata, never plaintext KEK/DEK.
- [ ] Round-trip returns the exact fixture plaintext.
- [ ] Wrong KEK is rejected by the AES-KW integrity check.
- [ ] Modified wrapped DEK is rejected.
- [ ] Wrong AAD/ciphertext/tag is rejected by AES-GCM.
- [ ] Wrong key ID/version/tenant is rejected by the policy gate.
- [ ] Rewrapping with a new KEK keeps ciphertext unchanged when the DEK is still trusted.
- [ ] Re-encrypted with a new DEK when the DEK is compromised.
- [ ] Backup/restore verified with the appropriate key version.
- [ ] No key material or sensitive plaintext in logs/artifacts.

### Deliverables to Submit

1. Source code for key generation, AES-GCM, AES-KW, envelope, and encrypt/decrypt service.
2. Test report for happy path, wrong KEK, tampered wrapped DEK, wrong AAD, and tampered ciphertext/tag.
3. A sample envelope containing only placeholders or encrypted test bytes; do not submit raw keys.
4. Wrap/unwrap flow diagram and description of where the KEK is held in production.
5. Short note explaining when rewrapping is sufficient and when a new DEK must be generated to re-encrypt.

### Passing Criteria

- Able to recover the exact fixture plaintext after unwrap and AES-GCM decrypt.
- All wrong key/context or modified data cases fail safely.
- Metadata selects the right KEK ID/version without falling back to an arbitrary key.
- Envelope contains neither KEK nor plaintext DEK.
- The participant can explain why KEKs reside in KMS/HSM and why rewrapping does not fix a compromised DEK.

## 27. Extension Exercises

1. Replace the local KEK with a `KekProvider` interface so either local JCA or a KMS adapter can be used.
2. Write a `KeyResolver` that validates tenant, purpose, key ID, and version before unwrapping.
3. Add format version 2 with canonical metadata encoding.
4. Write a batch rewrap from KEK version 1 to version 2 with checkpointing and idempotency.
5. Simulate a compromised DEK: generate a new DEK and re-encrypt the payload, then compare with rewrapping the same DEK.
6. Add audit events `DataKeyWrapped`, `DataKeyUnwrapped`, and `EnvelopeRewrapped` containing metadata only.
7. Test that a workload identity cannot unwrap another tenant's key.

## 28. Self-Check Questions

**1. How do a DEK and a KEK differ?**

A DEK encrypts data; a KEK wraps and protects the DEK.

**2. Why not encrypt every payload directly with the KEK?**

Separating data encryption from key protection helps bound blast radius, manage access control, and simplify rotation.

**3. What are AES-GCM and AES-KW used for in the lab?**

AES-GCM encrypts the payload; AES-KW wraps the DEK.

**4. What does `Cipher.WRAP_MODE` mean?**

Initializes the cipher to wrap a key using a wrapping key.

**5. What does `Cipher.UNWRAP_MODE` mean?**

Initializes the cipher to recover a key from wrapped key bytes.

**6. Why does an AES-256 DEK fit AES-KW RFC 3394?**

The DEK is 32 bytes long, which is a multiple of 8 and greater than the 16-byte minimum.

**7. How many bytes long is the wrapped DEK in this example?**

40 bytes: AES-KW RFC 3394 adds an 8-byte integrity value to a 32-byte input.

**8. Does AES-KW use a nonce/AAD?**

No. It is a key wrapping mode; context binding requires a separate mechanism such as KMS encryption context or AAD at the data encryption layer.

**9. Why store KEK ID/version?**

To resolve the exact key that wrapped the DEK; you must not guess or fall back to the current key.

**10. What happens if the wrong KEK is used?**

The AES-KW integrity check must cause unwrapping to fail.

**11. What happens if the wrapped DEK is modified?**

The AES-KW integrity check rejects the wrapped key.

**12. What happens if the AAD is wrong?**

AES-GCM tag verification fails and plaintext is not returned successfully.

**13. Why must a GCM nonce be fresh?**

A nonce must never be reused under the same key because doing so can break confidentiality and integrity.

**14. Does rewrapping change the ciphertext?**

No. Rewrapping only replaces the wrapped DEK using a new KEK.

**15. When is rewrapping insufficient?**

When the DEK has been compromised; a new DEK must be generated and the data re-encrypted.

**16. Should a KEK reside in the database?**

No. Production should keep KEKs in a KMS/HSM and store key references.

**17. Should an envelope store a plaintext DEK?**

No. Store only the wrapped DEK.

**18. What does an envelope backup require?**

Ciphertext, wrapped DEK, nonce, tag, metadata, and the ability to resolve the key version.

**19. How does AES-KWP differ from AES-KW?**

AES-KWP supports padding for inputs that do not satisfy AES-KW's length requirements.

**20. Why is tenant binding needed in AAD/context?**

So that ciphertext cannot be moved to another tenant/record and still authenticate successfully.

## 29. Conclusion

Envelope encryption uses a DEK to encrypt data and a KEK to protect the DEK. In the lab, AES-GCM provides confidentiality and integrity for the payload; AES-KW per RFC 3394 protects the DEK at rest. The envelope retains the wrapped DEK, nonce, ciphertext/tag, and key reference/version so the exact key can be recovered.

Upon KEK rotation, you can unwrap and rewrap the DEK with the new KEK without changing the ciphertext if the DEK remains trustworthy. If the DEK has been compromised, rewrapping does not restore confidentiality; a new DEK must be created and the data re-encrypted. In production, KEKs should stay in a KMS/HSM, workload identities should carry only needed permissions, context should be bound, audits should contain no secrets, and backup/restore must be tested.
