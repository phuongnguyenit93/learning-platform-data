# Test provider compatibility

Test provider compatibility is the process of verifying whether a Java application can properly use cryptographic services across supported Java Security Providers and deployment environments. Testing must verify algorithms, transformations, parameters, key types, data formats, error behaviors, and actual cryptographic results. A provider merely listing an algorithm name does not prove the application can use that algorithm across every key size, mode, parameter spec, or key type.

In the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, provider compatibility directly impacts key generation, storage, signing, encryption, decryption, and recovery. Changing JDKs, upgrading providers, altering provider ordering, or swapping HSM/PKCS#11 libraries can all alter behavior. Therefore, tests must run under the target runtime configuration and retain evidence of which provider actually executed each operation.

## 1. Why test provider compatibility?

Java Cryptography Architecture (JCA) and Java Cryptography Extension (JCE) provide standard APIs for applications to invoke cryptographic services. Providers supply implementations for services such as MessageDigest, Signature, Cipher, Mac, KeyAgreement, KeyPairGenerator, KeyGenerator, KeyFactory, SecretKeyFactory, and KeyStore.

An application may run smoothly on a developer machine yet fail in production because:

- JDK vendors or versions differ.
- The provider is missing, unregistered, or ordered with different priority.
- A newer provider version drops legacy aliases or alters parameter handling.
- The algorithm is present, but a specific transformation is unsupported.
- Key sizes, curves, padding, digests, or tag lengths are rejected.
- Keys created by one provider cannot be parsed or used as key objects by another provider.
- PKCS#11 libraries, HSM firmware, token policies, or FIPS modes differ from test environments.
- JDK cryptographic policies restrict key sizes or disable algorithms.

Compatibility testing catches deployment issues early, prevents unintended fallbacks, and ensures key material operations continue working after infrastructure upgrades.

## 2. Dimensions of compatibility to test

Compatibility should not be recorded merely as "AES is supported." Specify the exact combination of environment and operation:

| Test dimension | Example values | Question to answer |
|---|---|---|
| JDK | Vendor, version, build, security properties | Do runtime APIs and policies match the target environment? |
| Provider | Name, version, registration order | Which provider is actually selected? |
| Service/algorithm | Cipher AES, Signature SHA256withRSA | Are the service and algorithm implemented? |
| Transformation | AES/GCM/NoPadding | Do the mode and padding work? |
| Parameters | GCM tag length, OAEP digest/MGF, EC curve | Are the specific parameters accepted? |
| Key | Key size, key class, key format, extractability | Can the provider operate on the real key type? |
| Storage | PKCS12, JKS, PKCS11 | Can entries be loaded/stored or accessed properly? |
| Platform | OS, architecture, container image | Are native libraries and providers compatible? |
| Hardware | HSM model, firmware, partition, PKCS#11 library | Does the device support the required operations and policies? |
| Security policy | Approved mode, disabled algorithms, key-size limits | Does configuration permit the algorithms and parameters? |
| Interoperability | Data or signatures across providers | Can data produced in one environment be processed in the other? |

Scope the compatibility matrix to combinations actually deployed. You do not need to test every JDK/provider on the market, but you must cover production, disaster recovery, and planned upgrade combinations.

## 3. Distinguishing service, algorithm, and transformation

JCA selects implementations by service type and algorithm. For Cipher, transformation names also specify mode and padding. This is a common source of confusion during provider discovery:

| Concept | Example | Meaning |
|---|---|---|
| Service type | Cipher | JCA service category |
| Algorithm | AES | Base algorithm registered by the provider |
| Transformation | AES/GCM/NoPadding | Algorithm combined with mode and padding |
| Parameter spec | GCMParameterSpec | Specific parameters passed when initializing the engine |
| Key type | SecretKey/AES | Key class supplied to the operation |

Providers often register Cipher services under base algorithms like AES. Seeing Cipher.AES in a provider's service list does not prove AES/GCM/NoPadding, AES/CCM/NoPadding, or every other transformation works. Invoke Cipher.getInstance with the full transformation and execute operations using real keys and parameter specs.

Similarly, a provider may support Signature with RSA without supporting every variant such as RSASSA-PSS with specific digests/MGFs. Algorithm names must be tested alongside parameters and key types.

## 4. Identifying the provider actually used

When calling getInstance without specifying a provider, JCA searches registered providers by runtime priority order. JDK configuration, application code, or third-party libraries can alter this order.

You can inspect registered providers:

~~~java
import java.security.Provider;
import java.security.Security;

public class ProviderInventory {
    public static void main(String[] args) {
        for (Provider provider : Security.getProviders()) {
            System.out.println(
                    provider.getName() + " / " + provider.getVersionStr());
        }
    }
}
~~~

Provider.getVersionStr() has been available since Java 9. If applications must run on Java 8, use that runtime's provider version API and standardize version formatting in reports.

To determine which provider executed a specific operation, check the provider on the engine after instantiation:

~~~java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
System.out.println("Selected provider: " + cipher.getProvider().getName());
~~~

In production, if security requirements depend on a specific provider, specify the provider explicitly or verify the selected provider at startup. For example:

~~~java
Provider required = Security.getProvider("RequiredProvider");
if (required == null) {
    throw new IllegalStateException("Required provider is unavailable");
}

Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding", required);
~~~

Provider names in examples are placeholders. Applications must configure exact approved provider names and verify versions. Never add unauthenticated providers or alter provider priority merely to turn a failing test into a passing one.

## 5. Inspecting service and algorithm lists

You can list services advertised by providers:

~~~java
import java.security.Provider;
import java.security.Security;

public class ProviderServices {
    public static void main(String[] args) {
        for (Provider provider : Security.getProviders()) {
            System.out.println("Provider: " + provider.getName());
            for (Provider.Service service : provider.getServices()) {
                System.out.println(
                        service.getType() + "." + service.getAlgorithm());
            }
        }

        System.out.println(
                "MessageDigest algorithms: "
                        + Security.getAlgorithms("MessageDigest"));
    }
}
~~~

This listing is useful for inventory and diagnostics, but reflects only metadata advertised by providers. Aliases, casing, and canonical names can vary. Do not build production logic by rigidly string-matching list outputs and concluding an algorithm works.

You can look up a specific service via Provider.getService(type, algorithm). However, service lookup also fails to verify full transformations, key sizes, parameter specs, or actual operations. Combine discovery with functional tests.

## 6. Testing key size and parameter constraints

Provider compatibility depends on key sizes and parameters:

- AES may support 128-bit keys while restricting or omitting 192/256-bit keys in some configurations.
- RSA may support signing while restricting modulus sizes or padding modes.
- EC may support certain named curves while rejecting others.
- AES-GCM may accept specific IV lengths and authentication tag lengths.
- RSA-OAEP requires agreeing on digest, MGF algorithm, MGF digest, and label.
- RSA-PSS requires agreeing on digest, MGF, salt length, and trailer field.

Cipher.getMaxAllowedKeyLength(transformation) reports the maximum key size permitted by runtime cryptographic policy for the queried transformation. That value does not prove a specific provider or HSM supports that key size. Test with keys of the exact type and verify provider documentation.

For algorithms taking parameter specs, tests should initialize engines with exact production configurations. Never stop at verifying getInstance succeeds and conclude compatibility.

## 7. Functional tests and known-answer tests

Functional tests check whether an operation executes and succeeds. Known-answer tests (KATs) compare outputs against known vectors, catching implementations that return wrong results without throwing exceptions.

For example, SHA-256 over the string abc has the standard digest:

~~~text
ba7816bf8f01cfea414140de5dae2223
b00361a396177a9cb410ff61f20015ad
~~~

Java example testing digests across providers:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.Provider;
import java.util.HexFormat;

public static void testSha256(Provider provider) throws Exception {
    byte[] actual = MessageDigest.getInstance("SHA-256", provider)
            .digest("abc".getBytes(StandardCharsets.US_ASCII));

    String expected =
            "ba7816bf8f01cfea414140de5dae2223"
            + "b00361a396177a9cb410ff61f20015ad";

    if (!HexFormat.of().formatHex(actual).equals(expected)) {
        throw new AssertionError("SHA-256 known-answer test failed");
    }
}
~~~

HexFormat requires Java 17+. On older Java versions, use a test utility byte-to-hex converter. If a provider does not support SHA-256, tests must record unsupported explicitly rather than skipping silently.

For Cipher, use standard vectors matching the transformation and parameters. For instance, AES-128-GCM with an all-zero 16-byte key, all-zero 12-byte IV, and empty plaintext yields empty ciphertext and the authentication tag:

~~~text
58e2fccefa7e3061367f1d57a4e7455a
~~~

This vector can test AES-GCM implementations in isolated tests. When writing tests, distinguish ciphertext and tag per provider API conventions; many Java Cipher implementations return ciphertext concatenated with the tag from doFinal. Never use test vectors as keys or nonces for production data.

KATs do not replace tests with realistic data, production parameters, KMS/HSM key objects, and interoperability checks.

## 8. Testing Cipher transformations and AEAD

For each critical transformation, verify:

1. Engine is instantiated from the right provider.
2. Key size and key class match requirements.
3. Parameter specs are accepted.
4. Encrypt and decrypt recover the original plaintext.
5. Modifying ciphertext, nonce, or AAD fails tag verification.
6. Nonces are generated and managed per mode rules.
7. The provider does not silently switch to another transformation when requested config is unsupported.

Example AES-GCM round-trip test:

~~~java
import java.security.SecureRandom;
import java.security.Provider;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public static void testAesGcm(
        Provider provider, SecretKey key) throws Exception {
    byte[] nonce = new byte[12];
    new SecureRandom().nextBytes(nonce);
    byte[] plaintext = "provider compatibility".getBytes(
            java.nio.charset.StandardCharsets.UTF_8);

    Cipher encryptor = Cipher.getInstance("AES/GCM/NoPadding", provider);
    encryptor.init(
            Cipher.ENCRYPT_MODE, key, new GCMParameterSpec(128, nonce));
    byte[] ciphertext = encryptor.doFinal(plaintext);

    Cipher decryptor = Cipher.getInstance("AES/GCM/NoPadding", provider);
    decryptor.init(
            Cipher.DECRYPT_MODE, key, new GCMParameterSpec(128, nonce));
    byte[] recovered = decryptor.doFinal(ciphertext);

    if (!Arrays.equals(plaintext, recovered)) {
        throw new AssertionError("AES-GCM round-trip failed");
    }
}
~~~

This tests Cipher in an isolated environment; keys must come from fixtures compatible with the provider or via KeyGenerator if that provider supports the service. KeyGenerator can be tested separately:

~~~java
KeyGenerator generator = KeyGenerator.getInstance("AES", provider);
generator.init(128);
SecretKey testKey = generator.generateKey();
~~~

Separating both checks pinpoints whether failures occur in KeyGenerator or Cipher. For HSMs, use key objects created on the right token/partition to exercise hardware execution paths. Never reuse nonces under the same key in real applications. Add negative tests: flip a byte in ciphertext or AAD and verify doFinal fails with the right authentication error.

## 9. Testing Signatures and cross-provider interoperability

One provider may generate signatures that another provider fails to verify due to differing algorithms, encodings, parameters, or formats. Interoperability tests should generate key pairs and signatures with provider A, then verify with provider B.

For RSA/ECDSA:

- Agree on signature algorithm and digest.
- Verify key size or EC named curve.
- Confirm public key formats transfer between providers if export is allowed.
- Verify signatures created by A validate successfully on B.
- Modify message or signature and verify validation fails.

For ECDSA, Java Signature typically uses ASN.1 DER signature encoding. Some protocols or devices require fixed-width r||s encoding; interoperability tests must verify format and convert per protocol specs when needed.

For RSA-PSS, never rely on provider defaults. Explicitly configure digest, MGF algorithm, MGF digest, salt length, and trailer field via unified parameter specs. Two providers may both support RSASSA-PSS yet fail interoperability if their defaults differ.

For non-exportable HSM private keys, there is no need to transfer the private key to provider B. Sign inside the HSM, then pass the signature and public key/certificate to provider B to verify. This tests hardware boundaries more realistically.

## 10. Testing KeyStore and key format interoperability

KeyStore compatibility goes beyond file format. Test:

- Keystore types such as PKCS12, JKS, or PKCS11.
- Creating provider and reading provider.
- PrivateKeyEntry, SecretKeyEntry, and TrustedCertificateEntry.
- Key formats such as PKCS#8, X.509 SubjectPublicKeyInfo, and RAW if supported.
- Certificate chains and certificate signature algorithms.
- Password protection and how providers handle entry protection.
- Aliases, metadata, and key attributes after loading.

Interoperability tests should create a keystore using one JDK/provider combination and load it using the second combination in a test environment. Inspect certificate chains, aliases, and key usage operations. Never assume all PKCS12 providers behave identically regarding secret key entries or entry protection algorithms.

With PKCS11, key data may reside inside a token/HSM rather than a file. Test provider configuration, token login, slots/partitions, object attributes, and access permissions. Never apply file-backed KeyStore expectations to token-backed KeyStores.

## 11. Testing PKCS#11 and HSM compatibility

The PKCS#11 provider bridges Java and tokens/HSMs. Compatibility depends simultaneously on:

- JDK and Java provider version.
- PKCS#11 library and native library version.
- HSM model, firmware, partition, and token configuration.
- Algorithm mechanisms advertised by the device.
- Key object attributes and client permissions.
- Login, PIN, session, and slot configuration.
- Operating system, CPU architecture, and native library loading.

Tests must run against the exact target test device or partition:

1. Initialize the provider and confirm the expected token/slot.
2. Log in with a restricted test identity.
3. Create or access key objects per policy.
4. Execute required Sign/Verify, Encrypt/Decrypt, or KeyAgreement operations.
5. Confirm sensitive operations execute on the HSM via audit/device evidence.
6. Verify keys are non-exportable when policy requires non-extractability.
7. Log out, reconnect, and verify sessions/key handles.
8. Test token unavailable, wrong PIN, session exhaustion, and native library errors.

Do not conclude HSM compatibility merely because Cipher or Signature getInstance succeeded. An engine can instantiate yet fail on init/doFinal/sign when the device rejects the mechanism or key object.

## 12. Provider selection, fallbacks, and fail-safe behavior

Fallbacks can broaden environment compatibility, but can also shift security boundaries. For instance, if an application requires HSM signing and the HSM provider fails, falling back to a software provider could process private keys outside hardware.

Implementation rules:

- Define an allowlist of approved providers for each service/algorithm.
- Record actual provider names/versions in startup diagnostics.
- Never auto-fallback to weaker algorithms or unapproved providers.
- If a mandatory provider is unavailable, fail closed for sensitive operations.
- If an approved fallback exists, strictly validate conditions, key sources, and audits.
- Never alter provider ordering mid-flight between requests.
- Test behavior when providers are removed, native libraries are missing, or HSMs are offline.

Compatibility errors must report enough diagnostic detail without exposing passwords, tokens, or key material.

## 13. Testing FIPS and security policies

Some environments require cryptographic providers or modules to run in an evaluated/certified mode, such as FIPS 140. Compatibility tests must verify the exact module version, approved mode configuration, and permitted algorithms.

Never conclude an environment is compliant merely because a provider's name contains FIPS or an API call succeeds. Check:

- Module/provider version and applicable certification scope.
- Approved mode configuration per vendor documentation.
- Permitted algorithms, key sizes, modes, and parameters.
- Key generation source and key operation execution boundary.
- Absence of fallbacks outside the evaluated module.
- JDK security properties and disabledAlgorithms.

An algorithm may still be advertised by a provider for legacy compatibility while disabled by policy in a specific environment. Tests must distinguish unsupported, disabled by policy, and provider failures for accurate reporting.

## 14. Compatibility matrix and test reporting

Store results per environment combination:

| JDK | Provider/version | Platform/HSM | Transformation/service | Key/parameters | Outcome |
|---|---|---|---|---|---|
| JDK build A | Provider X version 1 | Linux x86_64 | AES/GCM/NoPadding | AES-128, tag 128, IV 12 bytes | PASS/FAIL |
| JDK build A | Provider Y version 3 | HSM partition test | SHA256withRSA | RSA-3072, non-extractable private key | PASS/FAIL |
| JDK build B | Provider X version 2 | Windows x64 | PKCS12 KeyStore | PrivateKeyEntry + chain | PASS/FAIL |

Reports should record:

- JDK vendor/version/build and OS/architecture.
- Provider names/versions and registration order.
- Service, algorithm, transformation, and parameter specs.
- Key class, key size, key format, or key object source.
- HSM model/firmware/PKCS#11 library if applicable.
- KAT, round-trip, negative test, and interoperability outcomes.
- Sanitized exception types, provider error codes, and request IDs.
- Policy/FIPS mode and relevant security properties.

Do not record key bytes, passwords, PINs, tokens, or private keys in reports. Key IDs/aliases may be recorded if permitted by data classification policies.

## 15. Common errors and diagnostics

| Symptom | Possible cause | Diagnostic steps |
|---|---|---|
| NoSuchAlgorithmException | Service/algorithm/transformation missing in available providers | Check exact name, provider, JDK, and aliases |
| NoSuchProviderException | Provider not installed or wrong provider name | Check Security.getProvider and startup configuration |
| InvalidKeyException | Incompatible key class, key size, key usage, or token policy | Check key source, attributes, and key type support |
| InvalidAlgorithmParameterException | Unsupported parameter spec, curve, IV, tag, or padding | Verify exact parameters and provider documentation |
| SignatureException or BadPaddingException | Wrong key, wrong parameters, corrupted data, or incompatibility | Check key version, format, digest, MGF, and inputs |
| ProviderException | Implementation, native library, token, or HSM error | Check provider/HSM logs, firmware, sessions, and connectivity |
| Passes in dev, fails in production | Differing JDK, provider order, policies, or hardware | Compare against compatibility matrix |
| Engine instantiates but operation fails | Metadata present yet actual capability missing | Test init and execution with real keys/parameters |
| Signs cleanly yet other provider fails verify | Differing signature encoding or parameters | Check DER/raw, digest, curve, PSS/MGF |

Never catch all exceptions and continue using a default provider. Classify errors and halt sensitive operations when security requirements are unmet.

## 16. Implementation checklist

- [ ] List supported JDK vendors/versions/builds and operating systems.
- [ ] Record provider names/versions and runtime provider ordering.
- [ ] Specify exact services, algorithms, and transformations.
- [ ] Test key sizes, parameter specs, curves, modes, padding, and tag lengths.
- [ ] Test with the exact key classes, key formats, and production-like key sources.
- [ ] Run known-answer tests for core algorithms.
- [ ] Run round-trip and negative tests for Cipher/AEAD.
- [ ] Test sign-verify across providers or between providers and external systems.
- [ ] Test KeyStore formats and PKCS#11/HSM in target environments.
- [ ] Verify the right provider executes operations with no out-of-policy fallback.
- [ ] Verify FIPS/approved mode and disabled algorithm policies where applicable.
- [ ] Re-test after upgrading JDKs, providers, SDKs, native libraries, or firmware.
- [ ] Store compatibility matrices and secret-free reports.

Test provider compatibility must prove the application executes cryptographic operations accurately with real providers, keys, and parameters across every supported environment. Combining discovery, known-answer tests, round-trip tests, negative tests, and interoperability checks surfaces discrepancies prior to deployment while ensuring provider selection never weakens key protection boundaries.
