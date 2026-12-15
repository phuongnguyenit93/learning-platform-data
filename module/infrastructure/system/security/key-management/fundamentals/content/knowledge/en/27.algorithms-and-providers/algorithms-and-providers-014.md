# Avoid Relying on Non-Standard Behavior

When programming cryptography in Java, applications must rely on **specified and documented behavior**, rather than incidental details observed in a particular JDK, Security provider, or device. Code may pass on a developer machine yet fail after upgrading the JDK, switching providers, moving from a file keystore to an HSM, or deploying to another OS if it depends on defaults, proprietary aliases, internal formats, or unguaranteed behaviors.

In the Java Cryptography Architecture (JCA), the same API can be backed by multiple providers. Standard APIs enable substitutability, yet do not promise every provider supports identical algorithms, parameters, key types, formats, or extensions. Consequently, applications must define their cryptographic contract explicitly, verify support in target environments, and handle incompatibilities deliberately.

This lesson falls under **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, chapter **Algorithm and Provider**. It connects application portability to the key lifecycle—generation, distribution, storage, usage, backup, rotation, revocation, and destruction—covering symmetric cryptography, asymmetric cryptography, digital signatures, certificates/PKI, KMS/HSM, access control, and auditing.

## 1. Specified Behavior vs. Implementation-Dependent Behavior

When reading an API or protocol, distinguish:

| Behavior type | Meaning | Usage rule |
|---|---|---|
| Specified | Contract defined in the Java API, JCA spec, algorithm standard, or protocol | Safe to rely on within stated versions and conditions. |
| Documented extension | Feature added by a provider or vendor with documented guarantees | Use only when accepting dependency on that provider/version. |
| Implementation-specific | Behavior chosen by a single JDK/provider/device and not guaranteed universally | Never use as a portable contract; isolate and test explicitly. |
| Unspecified | Standard does not mandate a single outcome for that case | Never infer a universal result from testing one environment. |
| Invalid or unsupported | Input/operation violates contract or provider lacks the capability | Fail explicitly; never silently switch to another algorithm. |

"Non-standard" does not mean every provider extension is bad. A specialized HSM feature may be necessary. Problems arise when applications depend on that extension silently without declaring constraints, or mistake one implementation's behavior for a universal Java guarantee.

For example, if an application works only because the first provider in the list happens to support a proprietary alias, it depends on a concrete runtime configuration. Once provider order shifts, the alias disappears and the application breaks.

## 2. Why Relying on Non-Standard Behavior Is Dangerous

Implicit dependencies cause several categories of incidents:

- **Post-upgrade failures:** JDK or provider updates alter defaults, drop legacy aliases, or tighten weak algorithms.
- **Environment drift:** developer machines carry providers or native libraries absent in production.
- **Divergent outputs:** two providers interpret default parameters differently or serialize data with different encodings.
- **Lost recoverability:** keystores/backups can only be read by a provider or version no longer installed.
- **Unintended fallbacks:** HSM fails and the application silently drops to a software provider, pulling private keys outside the protection boundary.
- **Weakened security:** the application relies on default modes/paddings or older algorithms still offered by a provider.
- **Broken auditing:** logs capture only generic algorithm names without actual provider, version, key ID, and parameters.

In key management, a minor discrepancy in how keys are generated, serialized, or selected can render historical data undecryptable or signatures unverifiable. Portability must therefore be designed alongside security and the key lifecycle.

## 3. Read the Contract Before Relying on Behavior

Determine authoritative behavior from sources in priority order:

1. Java API Specification for the exact JDK version.
2. JCA/JCE, JSSE, and Java Standard Algorithm Names documentation.
3. Cryptographic/protocol standards used by the system, such as RFCs or relevant standards.
4. Provider, HSM/KMS, and native library documentation if using dedicated extensions.
5. Runtime verification on the exact target environment confirming documented behavior.

A passing test proves only that a single combination of JDK/provider/config succeeded under test conditions. It does not convert observed behavior into a cross-version guarantee.

When docs leave a detail unspecified, never extrapolate from how the current implementation behaves. Choose a standardized usage pattern, or document the dependency explicitly with dedicated compatibility tests.

## 4. Do Not Blindly Rely on the Default Provider

JCA lets you obtain engine objects without specifying a provider:

~~~java
Signature signature = Signature.getInstance("SHA256withRSA");
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
~~~

Here, JCA selects a provider using runtime lists and selection rules. This works if the application accepts centrally governed providers and every registered provider in the runtime is trusted.

If the application mandates running inside an HSM or an approved module, never rely on the default provider. Look up the configured provider and pass it explicitly:

~~~java
Provider hsmProvider = Security.getProvider("ApprovedHsmProvider");
if (hsmProvider == null) {
    throw new IllegalStateException("Required HSM provider is unavailable");
}

Signature signer =
        Signature.getInstance("SHA256withRSA", hsmProvider);
~~~

The provider name in this snippet is illustrative. Production systems must use the exact approved provider for their environment. If the mandatory provider is unavailable, handle the error per policy; never fall back automatically to a software provider to keep signing.

## 5. Do Not Treat Provider Order as an Implicit Contract

Provider lists can be configured in java.security or altered via Security.addProvider, insertProviderAt, and removeProvider. Order governs implementation lookup when callers omit a provider.

Never write logic such as:

~~~java
Provider provider = Security.getProviders()[0];
Signature signature =
        Signature.getInstance("SHA256withRSA", provider);
~~~

The top provider can differ across JDKs, distributions, containers, or security configurations. Look up providers by configured name, check required services, and record actual versions.

Never add or remove providers per request. The provider list is JVM-wide shared security configuration; dynamic mutations can cause different components to select conflicting implementations. Register providers during bootstrap and govern changes via review, testing, and rollback.

## 6. Do Not Use Provider-Specific Aliases as Standard Names

A provider may publish a canonical name alongside compatibility aliases. Proprietary aliases may disappear or be absent in other providers.

Prefer standard names published in Java/provider documentation:

~~~java
MessageDigest digest = MessageDigest.getInstance("SHA-256");
Signature signature = Signature.getInstance("SHA256withRSA");
~~~

Never guess aliases from naming conventions. A name accepted by one provider may fail on another. When a vendor-supplied alias is unavoidable, document provider, version, and supporting documentation, and verify it in startup health checks.

Algorithm names also belong to specific engine classes. SHA-256 in MessageDigest is a digest; SHA256withRSA in Signature is a signature; AES/GCM/NoPadding in Cipher is a transformation. Never pass a name string to the wrong service type.

## 7. Do Not Rely on Cipher's Default Transformation

Avoid calling:

~~~java
Cipher cipher = Cipher.getInstance("AES");
~~~

Short names leave mode and padding up to provider defaults or implementation rules. When encrypting new data, specify the complete transformation:

~~~java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
~~~

Beyond transformation, supply required parameters such as nonce/IV and tag length. For AES-GCM, nonces must never repeat under the same key. If multiple instances encrypt under one key, establish a uniqueness strategy spanning instances and recovery restores.

Never assume providers generate identical IVs automatically or apply identical IV/tag lengths if parameters are omitted. Specify parameters in the data format and test decryption across different providers.

## 8. Do Not Rely on Default Padding or OAEP Parameters

RSA-OAEP carries parameters including hash, MGF, MGF1 hash, and label. Naming only the transformation does not always clarify every parameter needed for cross-provider interoperability.

Pass explicit parameters:

~~~java
OAEPParameterSpec oaep = new OAEPParameterSpec(
        "SHA-256",
        "MGF1",
        MGF1ParameterSpec.SHA256,
        PSource.PSpecified.DEFAULT);

Cipher cipher = Cipher.getInstance(
        "RSA/ECB/OAEPWithSHA-256AndMGF1Padding");
cipher.init(Cipher.ENCRYPT_MODE, recipientPublicKey, oaep);
~~~

Similarly, RSA-PSS requires specifying hash, MGF, MGF digest, and salt length. Never rely on a provider's PSS defaults, as peers may pick differing values.

For CBC, explicitly define IV and padding; CBC provides no built-in data authentication. For GCM, specify nonce, tag length, and authentication tag framing. Make parameters an explicit part of the versioned protocol/data format.

## 9. Do Not Rely on Default Key Sizes or Curves

Some APIs allow calling initialize without passing a key size or parameter spec, letting the provider pick defaults:

~~~java
KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
SecureRandom random = new SecureRandom();
generator.initialize(3072, random);
KeyPair pair = generator.generateKeyPair();
~~~

This snippet specifies key size explicitly. For EC, specify a named curve or ECParameterSpec per approved profile:

~~~java
KeyPairGenerator ec = KeyPairGenerator.getInstance("EC");
ec.initialize(new ECGenParameterSpec("secp256r1"), random);
KeyPair ecPair = ec.generateKeyPair();
~~~

Curve names must be supported by the provider and meet policy. Never rely on provider or OS default curves.

Key sizes and curves must align with the algorithm, usage lifetime, internal standards, and recipient compatibility. Record these details in the key inventory alongside key ID/version.

## 10. Do Not Confuse Algorithm Support with Authorization to Use

A provider listing an algorithm does not mean it fits every scenario. Providers often keep legacy algorithms to read old data while organizational security policy forbids using them for new data.

Examples:

- MD5 or SHA-1 may appear in legacy systems but are unsuitable for new collision-resistant designs.
- RSA PKCS#1 v1.5 may exist for compatibility while new profiles mandate RSA-PSS.
- DES/3DES may remain in providers for legacy data but are unfit for new encryption.
- ECB may be implemented yet unsuitable for encrypting structured or repeating data.

Separate "supported by provider" from "permitted by policy." Check Java security properties, TLS/certificate policies, FIPS mandates if applicable, and KMS/HSM policies.

## 11. Do Not Rely on Provider-Specific Key Objects

PrivateKey, PublicKey, and SecretKey interfaces define the API contract. Providers return concrete internal implementations. Never cast key objects to a vendor's internal class unless the application is explicitly coupled to that provider.

Never assume every private key is exportable:

~~~java
byte[] encoded = privateKey.getEncoded();
~~~

getEncoded() can return null when a key is non-exportable or the provider omits encoding. For HSM-backed keys, the Java object may simply wrap a device key handle.

Pass key objects directly into matching engines:

~~~java
Signature signer = Signature.getInstance("SHA256withRSA", hsmProvider);
signer.initSign(privateKey);
signer.update(message);
byte[] signed = signer.sign();
~~~

The key object's provider and the executing engine's provider must be compatible. If a key belongs to an HSM, use a provider able to access that key; never export private keys into software providers to bypass compatibility issues.

## 12. Do Not Rely on Internal Formats of Keys or Signatures

Never parse private keys by assuming internal byte layouts or implementation classes. When serialization is required and policy permits export, use defined standards such as PKCS#8 for private keys, X.509 SubjectPublicKeyInfo for public keys, or PKCS#12 for containers.

For signatures, never assume all algorithms emit identical formats:

- RSA signatures typically have lengths tied to modulus size.
- ECDSA signatures in many APIs/formats are ASN.1 DER encoded, whereas other systems expect fixed-width r || s.
- Ed25519 has a fixed algorithm-defined signature length.

When sending signatures over APIs or storing them long-term, define the exact encoding in the protocol. Never use toString() of key, certificate, or signature objects as an interchange format.

For certificates, parse X.509 using CertificateFactory or proper ASN.1 libraries; never slice PEM text assuming every file contains exactly one certificate or a fixed ordering.

## 13. Do Not Rely on Default Charsets or Implicit Byte Conversions

Cryptography operates on bytes, while applications often handle text. Never rely on the JVM's default charset when converting strings to bytes:

~~~java
byte[] message = text.getBytes();
~~~

Always specify encoding explicitly:

~~~java
byte[] message = text.getBytes(StandardCharsets.UTF_8);
String restored = new String(message, StandardCharsets.UTF_8);
~~~

Systems with different default charsets produce different byte sequences from the same string, breaking digests or signatures. For structured data, define encoding, normalization, field ordering, canonicalization, and serialization versions before hashing or signing.

Never assume integer byte order, timestamp formatting, or JSON/XML key ordering match across libraries. Signed data requires a canonical representation agreed upon by both parties.

## 14. Do Not Rely on Default SecureRandom or Manual Seeding

SecureRandom is the standard API for cryptographic randomness. Never substitute java.util.Random, timestamps, homemade UUIDs, or application-level PRNGs.

Never manually seed SecureRandom with predictable values like current time:

~~~java
SecureRandom random = new SecureRandom();
byte[] nonce = new byte[12];
random.nextBytes(nonce);
~~~

Letting the provider/JDK manage platform entropy sources is safer than injecting weak seeds. Never call setSeed with low-entropy data thinking it strengthens randomness.

When policy requires a specific DRBG or random source, choose algorithms/providers per JDK docs and approved modules, verify availability at startup, and avoid silent fallbacks.

## 15. Do Not Rely on Thread-Safety of Engine Objects

Do not share a single Cipher, Signature, Mac, or MessageDigest instance across threads unless API/provider docs explicitly guarantee thread-safety. Most engine objects mutate internal state across init, update, doFinal, sign, or verify.

Safer pattern: instantiate per operation or use a pool with explicit reset and ownership:

~~~java
byte[] encrypt(SecretKey key, byte[] nonce, byte[] plaintext)
        throws GeneralSecurityException {
    Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
    cipher.init(
            Cipher.ENCRYPT_MODE,
            key,
            new GCMParameterSpec(128, nonce));
    return cipher.doFinal(plaintext);
}
~~~

Never assume an engine object stays reusable after every exception. If reusing, re-call init per contract and verify state; instantiating fresh objects for sensitive operations is simpler where performance allows.

## 16. Do Not Rely on Uniform Engine Auto-Reset After Errors

Each engine has its own lifecycle. For example, MessageDigest.digest() completes the digest and resets the object per API contract; Cipher.doFinal() completes the operation, while subsequent reuse must follow Cipher init and state rules.

Never assume a given provider auto-resets or preserves state identically after exceptions. Re-initialize with the proper key/parameters for the next operation, or instantiate a fresh engine object. For signatures, track initSign/initVerify transitions explicitly and never mix data across operations.

With HSM/KMS providers, network failures can leave session state indeterminate. Never blindly reuse stale objects if the provider requires reopening sessions or re-authenticating.

## 17. Do Not Infer Error Causes Solely from Exception Messages

Exception messages vary across JDKs, providers, locales, and native libraries. Never branch logic on message strings like "Invalid key" or "Bad padding."

Handle errors by exception type and operation:

| Exception | Meaning to evaluate |
|---|---|
| NoSuchAlgorithmException | Runtime/provider lacks the requested service/algorithm. |
| NoSuchProviderException | Specified provider is absent or unregistered. |
| InvalidKeyException | Key is invalid or incompatible with the operation/provider. |
| InvalidAlgorithmParameterException | Parameters are invalid or unsupported. |
| UnrecoverableKeyException | Key entry retrieval failed, potentially due to password or backend. |
| BadPaddingException | Invalid padding/authentication or input for the operation; never parse message strings to distinguish causes reliably. |
| AEADBadTagException | AEAD authentication failed, e.g., tag mismatch. |
| ProviderException | Provider or backend error; inspect cause and vendor documentation. |

Never catch and ignore Exception, and never fall back to weak algorithms. Log exception class, operation, provider, classified key ID, and correlation ID; never log passwords, plaintext, or key bytes.

## 18. Do Not Turn Provider Errors into Weak Security Fallbacks

An anti-pattern is:

~~~java
try {
    return signWithHsm(data);
} catch (Exception e) {
    return signWithLocalPrivateKey(data);
}
~~~

If policy mandates private keys stay inside the HSM, this fallback breaches the protection boundary and risks unauthorized key exposure.

Fallbacks are valid only when architecture pre-defines equivalent backends sharing identical security properties, permissions, algorithms, and auditing. Log the selected backend, enforce health checks, and fail closed when conditions are unmet.

For encryption, decryption, or signing, retries also require idempotency and state controls. Never infinitely retry an operation that consumes quotas or creates KMS/HSM side effects.

## 19. Do Not Rely on Aliases or Default KeyStore Types

Avoid:

~~~java
KeyStore keyStore = KeyStore.getInstance(KeyStore.getDefaultType());
~~~

when the application expects a concrete format or backend. Default type depends on JDK and environment configuration. Specify types explicitly:

~~~java
KeyStore keyStore = KeyStore.getInstance("PKCS12");
~~~

Aliases are scoped to a single keystore/provider. Never use aliases as global identifiers for key material. Inventories must record store/provider, key ID, version, owner, purpose, and certificate fingerprint if present.

Never assume setKeyEntry, deleteEntry, load, or store share identical semantics across PKCS#12 files, JKS, and HSM/PKCS#11. Consult provider docs, particularly around entry passwords, exportability, backups, and persistence.

## 20. Do Not Rely on Default TLS Configurations

Do not treat SSLContext.getInstance("TLS") as a promise that protocols/ciphers stay uniform across JDKs. Runtimes disable legacy protocols or algorithms via security properties; providers and trust stores can also differ.

Applications must:

- Set minimum/maximum protocol versions per policy.
- Use explicitly configured KeyManager/TrustManager instances.
- Enable client hostname verification.
- Validate certificate chains, SANs, validity periods, and revocation policies.
- Never deploy trust-all managers or disable hostname verification.
- Verify cipher suites and signature schemes on the target runtime.
- Test handshakes across all supported client/server versions.

Never treat default cipher suites or negotiation orders seen on a dev laptop as a deployment contract. TLS spans multiple components; never confuse TLS cipher suite names with JCA Cipher transformations.

## 21. Do Not Rely on Provider Names to Claim FIPS

A provider having "FIPS" in its name or marketing compliance docs does not prove an application operates within certified scope.

When FIPS is required, verify:

- Exact cryptographic module and validation certificate number.
- Module version, binary, firmware, and operational environment covered by certification.
- Properly configured security policy and operational mode.
- Operations, algorithms, key sizes, and key management staying within allowed scope.
- Zero fallback to providers outside the approved module.
- Operational and audit evidence.

FIPS is a property of a module in a defined configuration and environment, not a blanket label for an entire application or every algorithm a provider advertises.

## 22. Do Not Rely on Proprietary Behavior When Serializing or Backing Up Keys

Never assume a keystore file transfers seamlessly across every JDK/provider/HSM. Some files rely on proprietary PBE algorithms, MACs, provider-specific attributes, or format versions.

When portability is needed:

1. Choose standard formats supported by all target systems.
2. Verify key types, certificate chains, attributes, and protection algorithms.
3. Export private keys only when policy permits.
4. Keep key ID/version and purpose metadata independent of aliases.
5. Test import/restore on the exact target provider.
6. Verify with real cryptographic operations, not merely opening the file.

For non-exportable HSMs, use official vendor backup/clone/restore mechanisms. Never attempt to extract raw key material to build "portable" backups if doing so breaks policy.

## 23. Documenting Algorithm and Provider Contracts

Each sensitive operation should carry metadata sufficient to reproduce configurations and support audits:

~~~yaml
operation: encrypt
engine: Cipher
transformation: AES/GCM/NoPadding
provider: ApprovedCryptoProvider
keyId: customer-data-kek-v3
keyPurpose: envelope-encryption
parameters:
  nonceLengthBytes: 12
  tagLengthBits: 128
serialization:
  formatVersion: 1
  textEncoding: UTF-8
~~~

This is illustrative metadata containing no key material or secrets. Real values must match your system's provider, policy, and protocol.

Audit events should record principal, operation, provider/version, key ID/version, key parameters, timestamp, outcome, and request ID. Never log passwords, private key bytes, plaintext DEKs, or sensitive plaintext.

## 24. Compatibility Testing Across JDKs and Providers

A test matrix should cover all genuinely supported combinations:

| Test axis | Questions |
|---|---|
| JDK vendor/version | Does the target runtime share identical APIs and security properties? |
| Provider/version | Do required services and aliases exist? |
| Key origin | Does a key created by provider A work in provider B? |
| Algorithm/parameters | Are transformation, curve, padding, nonce, tag, and PSS/OAEP parameters compatible? |
| Encoding | Do certificates, keys, signatures, and ciphertexts share agreed interchange formats? |
| Security policy | Are algorithms disabled or rejected by policy? |
| Backend failure | How are HSM/KMS timeouts, disconnects, or quotas handled? |
| Lifecycle | Do rotation, old-key decryption, backup/restore, and destruction work? |

Testing should include:

- Known-answer tests for digests, MACs, ciphers, and signatures.
- Negative tests for wrong keys, bad tags, invalid padding, and invalid parameters.
- Interoperability tests between producers and consumers running different providers.
- Regression tests after JDK/provider upgrades.
- Recovery tests restoring backups made under prior versions.
- Audit checks confirming operations traverse the mandated backend.

Never run test vectors using production keys or live customer data. Use test keys, synthetic data, and approved test environments.

## 25. JDK or Provider Upgrade Procedure

Before upgrading:

1. Catalog active engine classes, algorithm names, providers, key types, and parameters.
2. Record current JDK/provider versions and security properties.
3. Inspect vendor release notes and compatibility changes.
4. Run the test suite on the new runtime, including negative and interoperability cases.
5. Test reading legacy keystores/backups and operating on retained key versions.
6. Verify TLS handshakes, certificate paths, and algorithm constraints.
7. Measure latency/error behavior when providers connect to HSM/KMS.
8. Deploy canary, monitor audits, and retain a tested rollback plan.
9. Decommission the old runtime only after verifying data and DR paths remain accessible.

Never swap providers or JDKs directly in production simply because dev tests passed. Gather evidence for all critical operations and recovery paths.

## 26. Practical Example: Migrating an Application from a Software Provider to an HSM

A service previously signed documents using a private key inside PKCS#12. The organization moves to an HSM so private keys become non-exportable.

Changes to specify:

1. Select an approved HSM provider and version.
2. Generate a new key pair inside the HSM if keys must never have left hardware.
3. Issue a new certificate for the new public key.
4. Update aliases/key IDs and inventory.
5. Pin the HSM provider explicitly for Signature operations.
6. Test signature encoding and verification against existing consumers.
7. Restrict the old private key strictly to historical data/signatures within approved scope.
8. Define HSM disconnect handling; never fall back to the old private key file for new signings.
9. Rehearse HSM backup/restore, rotation, and destruction per vendor procedures.
10. Audit provider, key ID/version, principal, and operation.

If the application previously relied on getEncoded() to export private keys or relied on the default provider, migration exposes those assumptions. Fix the contract before switching backends.

## 27. Common Mistakes

- Relying on provider defaults without knowing what they are.
- Relying on whichever provider sits first in the list.
- Using proprietary aliases instead of standard algorithm names.
- Omitting mode, padding, nonce, IV, tag, or PSS/OAEP parameters.
- Relying on unverified default key sizes, curves, or SecureRandom settings.
- Casting key objects to vendor implementation classes.
- Assuming all keys are exportable via getEncoded().
- Relying on internal byte formats of signatures or certificates.
- Using default charsets when hashing/signing text data.
- Sharing Cipher/Signature/Mac instances across threads.
- Relying on post-exception state or guessing how engines auto-reset.
- Classifying errors via exception message text.
- Falling back from HSM to software keys upon backend errors.
- Treating provider algorithm support as proof policy allows it.
- Treating "FIPS" in a provider name as proof of compliance.
- Skipping compatibility tests after upgrading JDK/providers.

## 28. Checklist to Avoid Relying on Non-Standard Behavior

Before releasing a cryptographic application, confirm:

- [ ] Specified behavior, documented extensions, and implementation-specific behavior are clearly distinguished.
- [ ] Standard engine/service and algorithm names are selected.
- [ ] Mandatory providers are pinned explicitly or allowed provider lists are governed.
- [ ] No reliance on incidental provider ordering or undocumented proprietary aliases exists.
- [ ] Cipher transformations and all critical parameters are explicitly specified.
- [ ] Key size, curve, PSS/OAEP, nonce, IV, and tag length comply with policy.
- [ ] No reliance on default charsets or non-canonical serialization exists.
- [ ] No assumptions that key objects are exportable or portable across arbitrary providers exist.
- [ ] Engine object state and concurrency are managed per specification.
- [ ] Exceptions are handled by type and operation, never by message text.
- [ ] No fallback alters key protection boundaries outside policy.
- [ ] TLS hostnames, chains, protocols, and algorithm constraints are verified.
- [ ] FIPS/compliance is verified against the concrete module and configuration.
- [ ] Keystores, backups, and key versions are tested on the target runtime.
- [ ] Interoperability, negative, regression, and recovery tests are in place.
- [ ] Audits log provider/version, key ID/version, principal, and operation.

Avoiding reliance on non-standard behavior keeps Java applications bound to explicit cryptographic contracts across upgrades and backend changes. Use specified APIs and standard algorithm names, specify critical parameters, govern providers deliberately, and test on target environments. Whenever a vendor extension is mandatory, document it as a managed dependency alongside its version, policy, tests, and recovery plan.
