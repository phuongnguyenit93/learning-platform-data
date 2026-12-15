# Test key generation

**Test key generation** is the process of verifying whether an application's or key management service's key generation function creates keys with the right algorithm, parameters, and purpose, and whether they can be used safely within the intended architecture. Testing covers symmetric keys, asymmetric key pairs, cryptographic providers, storage locations, and key-associated metadata.

A successful test does not merely prove that an API returns a Key or KeyPair object. The key must satisfy cryptographic policy, work properly with the intended operation, be stored and retrieved correctly, have appropriate access permissions, and not expose key material. With KMS/HSM, both service behavior and the key protection boundary must be verified.

Key generation testing also requires understanding its limits: unit tests can verify algorithm, size, compatibility, and cryptographic operations, but cannot prove that a random number generator has good entropy merely by generating a few keys and comparing them. Randomness source quality must rely on a trusted SecureRandom/provider, platform configuration, implementation review, and specialized validation.

## 1. Objectives of key generation testing

A test plan should answer these questions:

- Does the API generate keys using a policy-approved algorithm?
- Are the key size, curve, or parameters configured accurately?
- Do the public/private key pair correspond and perform the intended cryptographic operation?
- Does the symmetric key work with Cipher or Mac according to its granted purpose?
- Is the selected provider the deployed provider and does it support the required algorithms?
- Are keys stored in the KeyStore, KMS, or HSM according to policy?
- Are key usage permissions, key ID, state, and audit metadata accurate?
- Are configuration errors or disallowed algorithms rejected?
- Do logs, exceptions, test reports, and artifacts avoid containing key material or secrets?

Functional testing must be distinguished from cryptographic validation. Unit tests and integration tests verify application behavior; they do not replace provider certification, HSM validation, algorithm assessment, or the organization's cryptographic approval process.

## 2. Test scope classification

| Test type | Objective | Example |
|---|---|---|
| Unit test | Verify key creation logic and parameter configuration | Generate RSA 2048-bit, EC secp256r1 |
| Cryptographic behavior test | Verify that the key performs the right operation | Sign then verify, encrypt then decrypt |
| Provider integration test | Verify that the actual provider supports the algorithm | JCA provider, PKCS#11 provider |
| KeyStore integration test | Verify storing and reloading entries | PrivateKeyEntry, SecretKeyEntry |
| KMS/HSM integration test | Verify operations with non-exportable keys | Sign, Decrypt, GenerateDataKey |
| Policy/security test | Verify algorithms and permissions are properly restricted | Reject overly short RSA or wrong key usage |
| Operational test | Verify audit, rotation, backup, and cleanup | Create key version, log event, destroy test key |

Unit tests generally run fast and do not depend on external services. Integration tests require an isolated environment, test credentials, and a cleanup procedure. Do not use production keys or production data in tests.

## 3. Testing symmetric keys and asymmetric key pairs

The two key categories have different testing approaches.

**Symmetric keys** such as AES or HMAC have only a single secret key material. Tests usually verify:

- The key is generated with the required algorithm and length.
- The key works with Cipher or Mac for the right purpose.
- Encrypted data can be decrypted with the same key and parameters.
- Generated MAC tags can be verified, while modified data must be rejected.
- The key is not exported or logged outside policy.

**Asymmetric key pairs** such as RSA, EC, or Ed25519 have a linked public key and private key. Tests usually verify:

- Both components exist and have the right algorithm.
- The public key verifies signatures created by the corresponding private key.
- Signatures over different data or modified signatures must be invalid.
- For key agreement algorithms such as X25519, both sides derive the same shared secret.
- The private key is stored and used according to policy; the public key is distributed with authentication.

Do not use the exact same test for every key type. For example, Ed25519 is used for signatures; X25519 is used for key agreement. A test calling Signature on an X25519 key is a misuse of purpose even though the API may return a clear error.

## 4. Testing algorithms and parameters

Algorithm name is only one part of configuration. Tests must verify specific parameters:

| Algorithm | Attributes to verify | Example |
|---|---|---|
| RSA | Modulus size, public exponent per policy | 2048 or 3072 bits depending on requirements |
| EC | Named curve and field size | secp256r1 |
| Ed25519 | Algorithm and provider support | KeyPairGenerator Ed25519 |
| X25519 | Key agreement purpose and provider | KeyPairGenerator X25519 |
| AES | Allowed key length | 128 or 256 bits per policy |
| HMAC | MAC algorithm and key length per policy | HmacSHA256 |

Tests should not only check the **getAlgorithm()** string. For RSA, you can check **RSAPublicKey.getModulus().bitLength()**. For EC, you can check the curve parameters of **ECPublicKey**. For non-exportable keys in an HSM, use metadata or attributes provided by the provider; do not require **getEncoded()** to return bytes.

Environment policy should be separated from test fixtures. For example, RSA 2048-bit might be used in a compatibility test, while production policy might require 3072-bit. Tests should confirm that the actual configuration matches the passed-in policy rather than scattering a hardcoded number in many places.

## 5. Testing an RSA pair via sign and verify

A practical way to verify that two RSA keys correspond is to sign a message with the private key and verify the signature with the public key. The test does not need to export or print key material.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.Signature;
import org.junit.jupiter.api.Test;

class RsaKeyGenerationTest {
    @Test
    void generatedPairCanSignAndVerify() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048, new SecureRandom());

        KeyPair pair = generator.generateKeyPair();

        assertNotNull(pair.getPrivate());
        assertNotNull(pair.getPublic());
        assertEquals("RSA", pair.getPrivate().getAlgorithm());
        assertEquals("RSA", pair.getPublic().getAlgorithm());
        assertEquals(
            2048,
            ((java.security.interfaces.RSAPublicKey) pair.getPublic())
                .getModulus().bitLength()
        );

        byte[] message = "key-generation-test".getBytes(
            java.nio.charset.StandardCharsets.UTF_8
        );

        Signature signer = Signature.getInstance("SHA256withRSA");
        signer.initSign(pair.getPrivate());
        signer.update(message);
        byte[] signed = signer.sign();

        Signature verifier = Signature.getInstance("SHA256withRSA");
        verifier.initVerify(pair.getPublic());
        verifier.update(message);

        assertTrue(verifier.verify(signed));

        Signature wrongMessageVerifier = Signature.getInstance("SHA256withRSA");
        wrongMessageVerifier.initVerify(pair.getPublic());
        wrongMessageVerifier.update("different-message".getBytes(
            java.nio.charset.StandardCharsets.UTF_8
        ));
        assertFalse(wrongMessageVerifier.verify(signed));
    }
}
~~~

This test verifies that the key pair works together with SHA256withRSA. In newer systems, signature policy may require RSA-PSS instead of PKCS#1 v1.5; in that case, the test must use the exact algorithm and parameters specified by the protocol.

Negative tests should be added: verifying a signature with a different message must fail; verifying with the public key of another pair must also fail. There is no need to print the signature or key encoding to the console when a test fails.

## 6. Testing EC and Ed25519

For EC, tests must specify a named curve to avoid relying on provider defaults.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.Signature;
import java.security.spec.ECGenParameterSpec;
import org.junit.jupiter.api.Test;

class EcKeyGenerationTest {
    @Test
    void generatedEcPairUsesExpectedCurveAndVerifies() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
        generator.initialize(
            new ECGenParameterSpec("secp256r1"),
            new SecureRandom()
        );

        KeyPair pair = generator.generateKeyPair();

        assertNotNull(pair.getPrivate());
        assertNotNull(pair.getPublic());
        assertEquals(
            256,
            ((java.security.interfaces.ECPublicKey) pair.getPublic())
                .getParams().getCurve().getField().getFieldSize()
        );

        byte[] message = "ec-key-test".getBytes(
            java.nio.charset.StandardCharsets.UTF_8
        );

        Signature signer = Signature.getInstance("SHA256withECDSA");
        signer.initSign(pair.getPrivate());
        signer.update(message);
        byte[] signed = signer.sign();

        Signature verifier = Signature.getInstance("SHA256withECDSA");
        verifier.initVerify(pair.getPublic());
        verifier.update(message);

        assertTrue(verifier.verify(signed));
    }
}
~~~

For Ed25519, tests can use **KeyPairGenerator.getInstance("Ed25519")** and **Signature.getInstance("Ed25519")**. This algorithm has fixed parameters, so it does not need initialization with an RSA size or EC curve. Verify that the target JDK and provider support Ed25519.

For X25519, use **KeyAgreement** to verify that two independent key pairs derive the same shared secret. Do not use Signature for X25519. After testing key agreement, the actual application must pass the shared secret through an appropriate KDF before using it as a session key.

## 7. Testing AES and HMAC keys

For AES keys, a round-trip test can verify that the newly generated key works with AES-GCM. A fresh nonce must be generated for each encryption under the same key; do not reuse nonces in repeated test runs or shared fixtures.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.AEADBadTagException;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import org.junit.jupiter.api.Test;

class AesKeyGenerationTest {
    @Test
    void generatedAesKeyEncryptsAndDecrypts() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(128, new SecureRandom());
        SecretKey key = generator.generateKey();

        byte[] nonce = new byte[12];
        new SecureRandom().nextBytes(nonce);

        byte[] plaintext = "aes-key-test".getBytes(
            java.nio.charset.StandardCharsets.UTF_8
        );

        Cipher encryptor = Cipher.getInstance("AES/GCM/NoPadding");
        encryptor.init(
            Cipher.ENCRYPT_MODE,
            key,
            new GCMParameterSpec(128, nonce)
        );
        byte[] ciphertext = encryptor.doFinal(plaintext);

        Cipher decryptor = Cipher.getInstance("AES/GCM/NoPadding");
        decryptor.init(
            Cipher.DECRYPT_MODE,
            key,
            new GCMParameterSpec(128, nonce)
        );
        byte[] recovered = decryptor.doFinal(ciphertext);

        assertArrayEquals(plaintext, recovered);

        byte[] tampered = ciphertext.clone();
        tampered[0] ^= 1;

        Cipher tamperDecryptor = Cipher.getInstance("AES/GCM/NoPadding");
        tamperDecryptor.init(
            Cipher.DECRYPT_MODE,
            key,
            new GCMParameterSpec(128, nonce)
        );
        assertThrows(
            AEADBadTagException.class,
            () -> tamperDecryptor.doFinal(tampered)
        );
    }
}
~~~

Negative tests should modify the ciphertext or AAD and verify that decryption is rejected, typically via AEADBadTagException. Partial plaintext must not be used before tag verification succeeds.

For HMAC, generate a key with **KeyGenerator.getInstance("HmacSHA256")**, compute a tag with Mac, and verify with a Mac initialized with the same key. Tests should verify that a valid tag is accepted and a tag for a modified message is rejected. Use **MessageDigest.isEqual** to compare tags in application verification logic.

## 8. Testing SecureRandom and key uniqueness

KeyPairGenerator and KeyGenerator require a cryptographic randomness source. Tests should verify that the application uses SecureRandom or a source provided by a trusted provider/KMS/HSM, and that the provider is configured appropriately for the environment.

Do not use java.util.Random, timestamps, counters, or fixed strings as a key generation source. Do not manually seed SecureRandom with a fixed value in production.

Some tests may generate multiple keys and verify that they do not collide as a smoke test. However:

- Non-collision does not prove sufficient entropy.
- A small sample size cannot prove a random number generator is secure.
- Checking byte frequency or simple statistical tests does not replace entropy source assessment.
- Tests should not expect identical keys across runs.

If you need to test algorithms with deterministic vectors, separate test vectors from production key generation tests. Simulated randomness may only be used in isolated fixtures to test logic; it must not be used to evaluate or implement actual key generation.

## 9. Testing providers and deployment environments

JCA allows multiple providers to implement the same algorithm. Passing tests on a software provider does not guarantee that a PKCS#11 or HSM provider behaves identically.

Check the following:

- Is the algorithm registered in the actual provider?
- Is the selected provider the approved name and version?
- Does the provider support the right parameters, curve, padding, and key size?
- Does KeyPairGenerator or KeyGenerator perform key generation inside the HSM when requested?
- Is the returned key object a handle/opaque key?
- Are Sign, Decrypt, or MAC operations executed within the device boundary?
- When the HSM loses connection or the partition is unavailable, does the application handle the error properly?

You may record **getProvider().getName()** and the algorithm name in the test report. Do not log encoded private keys or secret keys. With an HSM, **getEncoded()** may return null because the key is non-exportable; that may be expected behavior by design.

## 10. Testing storage in KeyStore

Successful key generation does not prove that the key was stored securely. Integration tests must verify:

- The right entry type is created: PrivateKeyEntry or SecretKeyEntry.
- The alias is correct and does not unintentionally overwrite another entry.
- Entry protection is applied according to policy.
- The entry can be reloaded with the provided credentials.
- The certificate chain attached to the private key is accurate when using PrivateKeyEntry.
- File or backend KeyStore access permissions are restricted.
- Test cleanup removes temporary keystores and test keys upon completion.

Do not use the same keystore password or entry password across all environments. Test fixtures may create temporary keystores in the test runner's dedicated directory, but must ensure they are not included in artifacts or committed.

For HSM-backed keys, the KeyStore may only contain a reference to the key. Tests must verify that the handle can still perform authorized operations after reloading the provider/session, rather than expecting the private key to be serialized into bytes.

## 11. Testing KMS/HSM and non-exportable keys

Integration tests with KMS/HSM must run in an isolated test account, project, partition, or tenant. Do not use production keys to test creation, deletion, or policy changes.

Scenarios to test:

- Create a key with the specified algorithm, key size, and usage.
- Key ID/version and metadata are returned accurately.
- Authorized principals can perform the right operations.
- Unauthorized principals are denied.
- Keys cannot be exported if policy requires non-exportable.
- Signing or decryption operations succeed without bringing key material back to the application.
- Audit logs record actor, key ID, operation, and outcome.
- Disable, rotation, and cleanup behave properly.
- Quota exhaustion, timeouts, or disconnections do not cause the application to fall back to an unapproved key.

Do not test non-exportability by attempting to read key contents and logging the error to the report. Verify key attributes and API behavior according to provider documentation; if calling getEncoded() per supported API, only check that the result cannot be exported without logging the object or bytes.

## 12. Negative tests and policy checks

Negative tests verify that the system rejects disallowed configurations or actions.

| Scenario | Expected outcome |
|---|---|
| Unsupported algorithm requested | Clear error, no silent fallback |
| RSA key size below policy | Rejected before storing or activating the key |
| Unapproved EC curve | Parameter rejected |
| Key usage mismatch for operation | Reject signing, decryption, or key agreement for wrong purpose |
| Principal lacks permission to create key | Access denied and audit event |
| Alias already exists outside overwrite policy | Existing entry is not overwritten |
| Wrong KeyStore password or entry password | Entry cannot be loaded |
| KMS/HSM unavailable | Operational error reported, no unapproved fallback key used |
| HSM key export prohibited | No key material returned to caller |
| Key creation exceeds quota | Controlled error returned and event logged |

Negative tests should not merely verify that an exception is thrown. Verify that the system does not create partial resources, does not write invalid metadata, does not grant broader permissions, and can clean up resources created before the failure occurred.

## 13. Testing metadata, audit, and lifecycle

Every generated key needs sufficient metadata for management throughout its lifecycle:

- Stable key ID or alias.
- Algorithm and parameters.
- Key usage or intended purpose.
- Owner, service, environment, and classification.
- Creation timestamp, state, and version.
- Provider, KMS key reference, or HSM partition.
- Policy and authorized principals.
- Expected rotation schedule and dependencies.

Tests should verify that the key creation event is logged without containing key material. Subsequent events such as activate, use, rotate, disable, revoke, and destroy must also correlate to the same key identity and version.

A lifecycle test can create a key in a temporary environment, verify operations, rotate to a new version, confirm old data remains readable per policy, and clean up the test key. Do not delete production keys or keys with real data dependencies in tests.

## 14. Test isolation, fixtures, and cleanup

Key generation tests often create sensitive resources. Manage them as resources with a lifecycle:

- Each test or test suite has its own easily identifiable, non-conflicting key/alias.
- Use dedicated test accounts, namespaces, HSM partitions, or KMS projects.
- Do not use production secrets, certificates, or private keys.
- Do not commit fixtures containing real key material.
- Clean up in finally, @AfterEach, or an appropriate teardown hook.
- If cleanup fails, log the resource ID and raise a warning; do not log key bytes.
- Parallel tests must avoid sharing aliases or mutating shared policies.
- Set quotas and cost limits so tests do not generate infinite keys or KMS requests.

For HSM tests, do not automatically delete keys if the fixture has not verified ownership and the test environment. You can attach tags or test run metadata so cleanup only selects test-created resources.

## 15. Common mistakes and how to avoid them

| Mistake | Consequence | Prevention |
|---|---|---|
| Checking only that API returns a KeyPair | Fails to detect non-working pairs or wrong parameters | Sign/verify or execute the corresponding operation |
| Checking only getAlgorithm() | Fails to verify key size, curve, or usage | Inspect algorithm attributes and policy |
| Using a different provider than production | Tests pass while real deployment fails | Include integration tests with the real provider |
| Expecting getEncoded() to always have data | Invalid test for non-exportable HSM keys | Check metadata and operations through the provider |
| Using Random or a fixed seed | Generates predictable keys | Use SecureRandom or a trusted source |
| Treating distinct keys as proof of entropy | Misjudges RNG quality | Distinguish smoke tests from entropy validation |
| Testing only the happy path | Misses policy denials and misconfigurations | Add negative tests and failure injection |
| Using production keys in tests | Risk of exposing or destroying real data | Use isolated test environments and test keys |
| Not cleaning up test keys | Increases attack surface and cost | Teardown, resource tagging, and orphan tracking |
| Logging key bytes for debugging | Exposes key material in CI/logs | Log only metadata and safe error codes |

## 16. Secure implementation principles

- Test the exact algorithm, key size, curve, key usage, and provider specified by policy.
- Use SecureRandom or key generation sources provided by KMS/HSM; do not build custom RNGs.
- Verify key pairs using actual operations such as sign/verify or key agreement.
- Test symmetric keys with encrypt/decrypt or MAC/verify using secure parameters.
- Add negative tests for invalid algorithms, parameters, policies, and permissions.
- Include integration tests with real providers and KMS/HSM in an isolated environment.
- Accept that HSM keys may be non-exportable; test operational capability instead of byte encoding.
- Do not treat repeated key generation tests or simple statistical checks as proof of entropy.
- Do not write key material, secrets, or plaintext to test output, logs, and artifacts.
- Associate test keys with an owner and test run, and clean up in a controlled manner.
- Verify audits and metadata to trace keys from creation to destruction.
- Separate functional testing from provider certification, HSM validation, and specialized cryptographic QA.

Key generation testing must verify both the generation output and the ability to use, store, and manage the key in a real environment. By combining unit tests, cryptographic behavior tests, provider/KMS/HSM integration tests, and negative tests, teams can detect wrong algorithms, parameters, policies, or protection boundaries early. These checks support secure key management processes, but do not replace specialized evaluation of randomness source quality and cryptographic device assurance.
