# Generating an AES Key with SecureRandom

In this hands-on exercise, you will generate an AES key using Java's cryptographic random source, inspect key properties, and use that key with AES-GCM to encrypt and decrypt a sample message. The exercise helps you understand the role of `SecureRandom`, `KeyGenerator`, `SecretKey`, and the parameters required when using AES in a Java application.

This lesson belongs to the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module, focusing on the cryptographic key lifecycle from generation and provisioning to storage, usage, rotation, and revocation. In real-world systems, key generation is only the first step: keys also need to be protected, access-controlled, audited, and recovered according to policy.

## 1. Exercise Objectives

After completing this lesson, you will be able to:

- Explain why `SecureRandom` is needed instead of `Random` or `Math.random`.
- Generate an AES-256 key using `KeyGenerator` and `SecureRandom`.
- Distinguish `KeyGenerator` from generating raw key bytes with `SecureRandom`.
- Inspect the algorithm and key length without printing key material.
- Use `AES/GCM/NoPadding` to encrypt and decrypt sample data.
- Verify that modified data fails the authentication tag check.
- Identify what needs to be added when moving from a lab exercise to a production application.

## 2. Environment Setup

You need:

- JDK 17 or higher.
- A terminal with `javac` and `java` commands available.
- A dedicated directory for creating the exercise files.

Check the Java version:

~~~bash
java -version
javac -version
~~~

The example below uses AES-256. If the runtime or cryptographic policy of your environment does not allow this size, check the JDK/provider configuration and deployment requirements. You can run an AES-128 variant by changing the key size constant to 128; do not automatically downgrade the key size in production applications without approval.

## 3. Understanding the Components to Be Used

| Component | Role |
|---|---|
| SecureRandom | Provides random bytes suitable for cryptographic purposes |
| KeyGenerator | Generates a key object for an algorithm such as AES |
| SecretKey | Represents a secret key used in cryptographic operations |
| Cipher | Performs encryption and decryption |
| GCMParameterSpec | Configures the authentication tag length and nonce/IV for GCM |
| AEAD | Mechanism that both protects confidentiality and authenticates ciphertext and additional authenticated data |

`SecureRandom` is a cryptographically secure pseudo-random number generator (CSPRNG). Java's provider manages the seeding and random number generation mechanism. Typically, you can instantiate it with `new SecureRandom()`; you do not need to manually seed it with system time, PID, or predictable data.

`KeyGenerator` is recommended for creating AES keys because it produces a key object aligned with the algorithm and provider. Passing `SecureRandom` to `init` specifies the random source used during key generation:

~~~java
SecureRandom random = new SecureRandom();
KeyGenerator generator = KeyGenerator.getInstance("AES");
generator.init(256, random);
SecretKey key = generator.generateKey();
~~~

Do not use `java.util.Random` or `Math.random` to generate keys, nonces, or cryptographic material. Those APIs are not designed to resist prediction.

## 4. Creating the Lab Project

Create a new directory, for example `aes-key-lab`, and then create the file `AesKeyGenerationLab.java` with the contents in the next section. Only use sample data in this exercise; do not put generated keys into source control, tickets, logs, or chat.

## 5. Writing the Complete Program

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesKeyGenerationLab {
    private static final int AES_KEY_BITS = 256;
    private static final int GCM_NONCE_BYTES = 12;
    private static final int GCM_TAG_BITS = 128;

    private AesKeyGenerationLab() {
    }

    public static void main(String[] args) throws Exception {
        SecureRandom secureRandom = new SecureRandom();
        SecretKey key = generateAesKey(secureRandom);

        byte[] encodedKey = key.getEncoded();
        if (encodedKey == null) {
            throw new IllegalStateException("Test key is not extractable");
        }

        try {
            int actualKeyBits = encodedKey.length * Byte.SIZE;
            if (actualKeyBits != AES_KEY_BITS) {
                throw new IllegalStateException(
                        "Unexpected AES key size: " + actualKeyBits);
            }

            System.out.println("Algorithm: " + key.getAlgorithm());
            System.out.println("Key size: " + actualKeyBits + " bits");
        } finally {
            // Best-effort clearing of the encoded copy returned by getEncoded().
            Arrays.fill(encodedKey, (byte) 0);
        }

        byte[] nonce = new byte[GCM_NONCE_BYTES];
        secureRandom.nextBytes(nonce);

        byte[] aad = "customer-record:v1".getBytes(StandardCharsets.UTF_8);
        byte[] plaintext =
                "Key storage and encryption lab".getBytes(StandardCharsets.UTF_8);

        byte[] ciphertext = encrypt(key, nonce, aad, plaintext);
        byte[] recovered = decrypt(key, nonce, aad, ciphertext);

        boolean roundTripPassed = Arrays.equals(plaintext, recovered);
        if (!roundTripPassed) {
            throw new AssertionError("AES-GCM round-trip failed");
        }
        System.out.println("AES-GCM round-trip: PASS");

        byte[] tamperedCiphertext = ciphertext.clone();
        tamperedCiphertext[0] ^= 1;
        try {
            decrypt(key, nonce, aad, tamperedCiphertext);
            throw new AssertionError("Tampered ciphertext was accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("Tamper detection: PASS");
        }

        Arrays.fill(recovered, (byte) 0);
        Arrays.fill(plaintext, (byte) 0);
        Arrays.fill(tamperedCiphertext, (byte) 0);
        Arrays.fill(ciphertext, (byte) 0);
        Arrays.fill(nonce, (byte) 0);
        Arrays.fill(aad, (byte) 0);
    }

    private static SecretKey generateAesKey(SecureRandom random)
            throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(AES_KEY_BITS, random);
        return generator.generateKey();
    }

    private static byte[] encrypt(
            SecretKey key, byte[] nonce, byte[] aad, byte[] plaintext)
            throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE,
                key,
                new GCMParameterSpec(GCM_TAG_BITS, nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(plaintext);
    }

    private static byte[] decrypt(
            SecretKey key, byte[] nonce, byte[] aad, byte[] ciphertext)
            throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE,
                key,
                new GCMParameterSpec(GCM_TAG_BITS, nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(ciphertext);
    }
}
~~~

The program does not print key bytes. It only displays the algorithm name, key length, and verification results. The code clears accessible byte buffers after use; this is best effort, not proof that every copy in the heap or inside the provider has been zeroized. For sensitive data, memory management and key storage locations must be designed more appropriately.

## 6. Compiling and Running

From the directory containing the file:

~~~bash
javac AesKeyGenerationLab.java
java AesKeyGenerationLab
~~~

Expected output:

~~~text
Algorithm: AES
Key size: 256 bits
AES-GCM round-trip: PASS
Tamper detection: PASS
~~~

Error details may vary across JDKs/providers. If the program fails to run:

- `NoSuchAlgorithmException`: check whether the provider supports `AES` or `AES/GCM/NoPadding`.
- `InvalidKeyException`: check the key size and the runtime's cryptographic policy.
- `InvalidAlgorithmParameterException`: check the GCM nonce and tag length.
- `AEADBadTagException` on a normal decryption call: check whether the nonce, AAD, ciphertext, and key match.

If the tampering test does not throw `AEADBadTagException`, check how the ciphertext was modified and ensure the program is using GCM with an authenticated tag.

## 7. Generating Raw AES Key Bytes Directly

`KeyGenerator` is the preferred choice in Java applications. To understand how `SecureRandom` generates bytes, you can try generating raw key bytes and wrapping them into a `SecretKey` using `SecretKeySpec`:

~~~java
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;

SecureRandom random = new SecureRandom();
byte[] rawKey = new byte[32]; // 32 bytes = 256 bits
random.nextBytes(rawKey);

SecretKey key = new SecretKeySpec(rawKey, "AES");
Arrays.fill(rawKey, (byte) 0);
~~~

`SecretKeySpec` copies the input data to create the key object, so clearing `rawKey` does not guarantee clearing the internal copy inside the key object. Java also does not guarantee absolute zeroization for all copies in the heap. This approach is useful for understanding raw key material or integrating with APIs that require a byte array; for general code, prefer `KeyGenerator`.

Do not save `rawKey` to a file, do not print it in hexadecimal/base64 form, and do not include it in exception messages. If the key needs to be stored, use a protected key store and a separate management process.

## 8. Why Does the AES-GCM Nonce Also Need SecureRandom?

AES-GCM requires a nonce/IV for each encryption operation. In common usage, the nonce is 96 bits (12 bytes) long. A nonce is not a secret key and can typically be stored alongside the ciphertext, but the same nonce must never be reused under the same key.

In this lab, the nonce is generated as follows:

~~~java
byte[] nonce = new byte[12];
secureRandom.nextBytes(nonce);
~~~

Every new encryption using the same AES key must use a new nonce. For systems with a large volume of ciphertexts or multiple instances, nonce management must be designed with an appropriate collision probability or a unique allocation mechanism at scale. Simply calling `SecureRandom` in each instance does not replace evaluating collision probability and usage scale.

The nonce needs to be stored with the ciphertext for decryption. AAD can be used to bind metadata such as tenant ID, record ID, or schema version without encrypting those fields. The AAD during decryption must match the AAD during encryption exactly.

## 9. Extension Exercises

Complete each exercise and record the results in your lab notes:

### Exercise A — Change the Key Size

- Change `AES_KEY_BITS` from 256 to 128.
- Re-run the program and verify that the key length is 128 bits.
- Try an invalid value such as 100 bits and observe the error from the provider.
- Explain why an application should validate configuration before startup.

### Exercise B — Generate Two Independent Keys

- Call `generateAesKey` twice with the same `SecureRandom` instance.
- Compare the two key encodings in test memory.
- Verify that the two keys are not identical.
- Do not print or save the two key bytes.

Note: checking once that two keys differ is only a smoke test; it does not prove that the random source has good entropy or that the implementation is free of bias. CSPRNG quality must rely on the implementation/provider and an appropriate evaluation process.

### Exercise C — Verify AAD

- Encrypt with AAD set to `customer-record:v1`.
- Decrypt using the exact same AAD and verify success.
- Try decrypting with AAD set to `customer-record:v2`.
- Verify that the authentication tag is invalid and the data is rejected.

### Exercise D — Verify Tampered Ciphertext

- Modify one byte of the ciphertext.
- Attempt decryption and observe `AEADBadTagException`.
- Restore the original ciphertext and verify decryption succeeds.
- Explain why an application must not return partial plaintext when tag verification fails.

### Exercise E — Test Multiple Encryptions

- Use the same key to encrypt multiple messages.
- Generate a new nonce for each operation.
- Store the nonce, ciphertext, and tag in a test data structure.
- Decrypt each ciphertext and verify the contents.
- Propose how an application can prevent accidental nonce reuse.

## 10. Self-Check Questions

1. Why is `SecureRandom` more suitable for generating key material than `java.util.Random`?
2. What is the role of `KeyGenerator.init(256, secureRandom)`?
3. How many bits do 32 bytes correspond to?
4. Why should key bytes not be printed to verify the program?
5. What properties of data does AES-GCM protect?
6. What happens if a nonce is reused with the same key?
7. How does AAD differ from encrypted plaintext?
8. Why must tampered ciphertext be rejected?
9. Why is clearing a byte array in Java only best effort?
10. In production, when should a KMS/HSM be used instead of keeping an AES key in the heap?

## 11. Completion Criteria

- [ ] Able to compile the program with the target JDK.
- [ ] Able to generate an AES key using `KeyGenerator` and `SecureRandom`.
- [ ] Verified that the algorithm is `AES` and the key size matches the configuration.
- [ ] Did not print, log, or commit key material.
- [ ] AES-GCM round-trip returns the exact sample plaintext.
- [ ] Tampered ciphertext is detected via the authentication tag.
- [ ] Wrong AAD causes decryption to fail.
- [ ] Each encryption uses a new nonce.
- [ ] Able to explain the limitations of clearing byte arrays in Java.
- [ ] Completed at least two extension exercises.

## 12. Applying Knowledge to Real-World Systems

This lab generates a key in the memory of a Java process to learn the API. In production, keys should not by default be stored in source code, configuration files, databases, or logs. An appropriate storage model must be selected:

- For small applications or local tools, use a protected `KeyStore`, manage the password separately, and restrict filesystem access.
- For service-oriented systems, consider a KMS to manage key versions, policies, audits, and cryptographic operations.
- For requirements that protect key material with hardware, consider an HSM and verify key attributes/non-extractability according to the Security Policy.
- Use workload identity and least privilege to grant permissions to the right service.
- Design backup/recovery, rotation, revocation, and destruction before deployment.
- Monitor audit events for key creation, usage, permission changes, and revocation.

Do not reuse the sample key from this lab for real data. When an application uses a KMS/HSM, it can let the service generate a DEK, encrypt data with the DEK in the application, and store only the encrypted DEK; the KEK is managed in the KMS/HSM. Plaintext DEKs must be protected during their lifetime in memory and never written to logs.

The exercise is complete when you can generate an AES key with `SecureRandom`, verify it through an AES-GCM operation, and explain how to protect key material after the program ends. This provides the foundation for practicing `KeyStore`, KMS/HSM, envelope encryption, and key rotation in subsequent lessons.
