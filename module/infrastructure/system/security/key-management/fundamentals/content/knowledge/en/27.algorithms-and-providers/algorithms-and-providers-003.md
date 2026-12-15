# Algorithm Name

In the Java Cryptography Architecture (JCA), an **algorithm name** is the identifier an application uses to request a cryptographic service from Java APIs and Security providers. For example, SHA-256 is a hash algorithm name, SHA256withRSA is a signature algorithm name, AES/GCM/NoPadding is a cipher transformation, and RSA is an asymmetric key algorithm name commonly used when generating or handling key pairs.

An algorithm name is not merely a string typed into code. It specifies the requested service type, influences provider selection, dictates how parameters are passed, determines compatible key types, and governs interoperability between systems. Choosing the wrong name or misunderstanding its meaning can cause an application to use the wrong algorithm, mode, padding, or a mechanism that violates security policy.

This lesson falls under **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, chapter **Algorithm and Provider**. It connects algorithm names to the key lifecycle—generation, distribution, storage, usage, backup, rotation, revocation, and destruction—while addressing symmetric cryptography, asymmetric cryptography, digital signatures, certificates/PKI, KMS/HSM, access control, and auditing.

## 1. What Are Algorithm Names Used For?

JCA provides engine classes such as MessageDigest, Signature, Cipher, Mac, KeyGenerator, and KeyPairGenerator. When instantiating an engine object, the application passes an algorithm name to request the desired service.

Examples:

~~~java
MessageDigest digest = MessageDigest.getInstance("SHA-256");
Signature signature = Signature.getInstance("SHA256withRSA");
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
Mac mac = Mac.getInstance("HmacSHA256");
KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
~~~

Each name is interpreted in the context of its engine class:

- SHA-256 in MessageDigest requests a hash function.
- SHA256withRSA in Signature requests a signature algorithm combining SHA-256 and RSA.
- AES/GCM/NoPadding in Cipher requests AES encryption in GCM mode without block padding.
- HmacSHA256 in Mac requests a message authentication mechanism based on HMAC and SHA-256.
- RSA in KeyPairGenerator requests an RSA key pair generation service.

The same string can mean different things when passed to a different engine class. Therefore, when reading configurations, always inspect both the engine/service type and the algorithm name.

## 2. Distinguishing Common Name Types

Not every string resembling an algorithm name is a JCA algorithm name.

| Name category | Example | Meaning |
|---|---|---|
| Message digest | SHA-256 | Hash function producing a digest. |
| Signature algorithm | SHA256withRSA | Signing and verification algorithm. |
| Cipher transformation | AES/GCM/NoPadding | Encryption algorithm, mode, and padding. |
| MAC algorithm | HmacSHA256 | Message authentication code. |
| Key algorithm | RSA, EC, AES, Ed25519 | Key type or key algorithm. |
| Key derivation algorithm | PBKDF2WithHmacSHA256 | Derives keys from input and salt. |
| KeyStore type | PKCS12, JKS, PKCS11 | Keystore format or backend type. |
| TLS protocol | TLSv1.3 | Security protocol version. |
| TLS cipher suite | TLS_AES_128_GCM_SHA256 | Suite of algorithms negotiated by TLS. |
| Object alias | payments-signing-key-v4 | Identifier of an entry/key object in a system. |
| ASN.1 object identifier | 1.2.840.113549.1.1.11 | OID identifying an algorithm or object in ASN.1 structures. |

For instance, TLS_AES_128_GCM_SHA256 is a TLS 1.3 cipher suite name, not a transformation to pass directly to Cipher.getInstance. Conversely, AES/GCM/NoPadding is a JCA transformation, not a TLS cipher suite.

## 3. Algorithm Names Are Bound to Engine Classes

JCA identifies services by pairs of service type and algorithm name. Important engine classes include:

| Engine class | Example names | Purpose |
|---|---|---|
| MessageDigest | SHA-256 | Compute digests. |
| Signature | SHA256withRSA, SHA256withECDSA, Ed25519 | Sign and verify. |
| Cipher | AES/GCM/NoPadding, RSA/ECB/OAEPWithSHA-256AndMGF1Padding | Encrypt and decrypt. |
| Mac | HmacSHA256 | Generate and verify MACs. |
| KeyGenerator | AES, HmacSHA256 | Generate symmetric keys. |
| KeyPairGenerator | RSA, EC, Ed25519 | Generate key pairs. |
| KeyFactory | RSA, EC, Ed25519 | Convert between key specifications and key objects. |
| KeyAgreement | ECDH | Agree on a shared secret. |
| SecretKeyFactory | PBKDF2WithHmacSHA256 | Create secret keys from key specifications. |
| AlgorithmParameters | GCM, OAEP, EC | Represent algorithm parameters. |
| SecureRandom | DRBG | Cryptographic random number generation. |
| KeyStore | PKCS12, JKS, PKCS11 | Access keystores. |

The name passed to getInstance belongs to the corresponding engine class context. You cannot pass SHA-256 to KeyPairGenerator or use RSA as a MessageDigest name.

## 4. Standard Names and Aliases

A **standard (canonical) name** is the name published by JCA/JDK documentation for a service or algorithm. An **alias** is an alternative name that a provider maps to the same service.

For example, a provider may publish the standard name SHA256withRSA alongside one or more compatible aliases. Aliases may be kept to support legacy applications, historical names, or conventions of another library.

Do not guess aliases from spelling alone. A name accepted by one provider may be unsupported by another. When portability is required, use standard names from the Java Standard Algorithm Names specification or approved provider documentation.

Providers may publish aliases via properties like Alg.Alias.<service-type>.<alias> or via service metadata. Service types and algorithm names in the JCA framework are generally matched case-insensitively, though external configurations, third-party libraries, and PKI systems may enforce stricter rules. Maintain canonical spelling so configurations remain readable and auditable.

## 5. How JCA Resolves Algorithm Names

When an application calls:

~~~java
Signature signature = Signature.getInstance("SHA256withRSA");
~~~

JCA searches registered providers for one offering the Signature service type and matching algorithm. If no provider is specified, the runtime applies provider selection rules based on configuration and capability.

You can specify a provider explicitly:

~~~java
Signature signature =
        Signature.getInstance("SHA256withRSA", "SunRsaSign");
~~~

Or pass a Provider object:

~~~java
Provider provider = java.security.Security.getProvider("SunRsaSign");
if (provider == null) {
    throw new IllegalStateException("Required provider is unavailable");
}

Signature signature = Signature.getInstance("SHA256withRSA", provider);
~~~

If no matching service is found, getInstance typically throws NoSuchAlgorithmException. If a nonexistent provider name is specified, the corresponding overload may throw NoSuchProviderException. Instantiating an engine object does not prove the key, parameters, or backend will work; further validation is needed at init and operation time.

## 6. Digital Signature Algorithm Names

Signature names typically express the signing algorithm and, for many schemes, the hash function applied prior to signing.

| JCA name | General meaning | Typical key type |
|---|---|---|
| SHA256withRSA | SHA-256 combined with RSA signature per PKCS#1 v1.5 profile | RSA |
| SHA384withRSA | SHA-384 combined with RSA PKCS#1 v1.5 signature | RSA |
| SHA256withECDSA | SHA-256 combined with ECDSA | EC |
| SHA384withECDSA | SHA-384 combined with ECDSA | EC |
| RSASSA-PSS | RSA-PSS signature; requires appropriate PSS parameters | RSA |
| Ed25519 | EdDSA signature with Ed25519 | Ed25519 |

SHA256withRSA is not synonymous with RSASSA-PSS. SHA256withRSA usually indicates an RSA PKCS#1 v1.5 signature, whereas RSA-PSS is a distinct scheme with salt and dedicated parameters. If a protocol mandates PSS, select the exact algorithm and configure PSSParameterSpec; never substitute names arbitrarily.

Example using SHA256withRSA:

~~~java
Signature signer = Signature.getInstance("SHA256withRSA");
signer.initSign(privateKey);
signer.update(message);
byte[] signed = signer.sign();

Signature verifier = Signature.getInstance("SHA256withRSA");
verifier.initVerify(publicKey);
verifier.update(message);
boolean valid = verifier.verify(signed);
~~~

The example assumes privateKey and publicKey form a matching pair, the message is encoded per shared conventions, and the provider supports this key type.

## 7. RSA-PSS and Signature Parameters

RSASSA-PSS is a parameterized RSA signature scheme comprising hash algorithm, mask generation function, salt length, and trailer field. Recording only RSASSA-PSS may be insufficient for two systems to produce identical results or verify compatibly.

Example configuring PSS with SHA-256:

~~~java
import java.security.Signature;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.PSSParameterSpec;

PSSParameterSpec pss = new PSSParameterSpec(
        "SHA-256",
        "MGF1",
        MGF1ParameterSpec.SHA256,
        32,
        1);

Signature signer = Signature.getInstance("RSASSA-PSS");
signer.setParameter(pss);
signer.initSign(privateKey);
signer.update(message);
byte[] signed = signer.sign();
~~~

Providers may require setting parameters at different points or enforce specific init/setParameter ordering depending on API and version. Test with the actual provider and mirror the configuration on the verifier. Both sides must agree on hash, MGF, MGF1 hash, salt length, and trailer field.

With Ed25519, the algorithm name encompasses the scheme and does not prepend SHA256 like SHA256withRSA. Do not pre-hash the message yourself before calling Ed25519 unless the protocol specifies a separate prehash mechanism like Ed25519ph.

## 8. Cipher Transformation Names

For Cipher, the transformation string generally takes the form:

~~~text
algorithm/mode/padding
~~~

Where:

- algorithm indicates the base algorithm, e.g., AES or RSA.
- mode indicates the mode of operation, e.g., GCM or CBC.
- padding indicates how non-block-aligned input is padded, or an asymmetric padding scheme.

Examples:

| Transformation | Meaning |
|---|---|
| AES/GCM/NoPadding | AES in GCM mode, providing authenticated encryption (AEAD). |
| AES/CBC/PKCS5Padding | AES-CBC with PKCS5/PKCS7-style padding per block size; does not inherently provide integrity. |
| AES/CTR/NoPadding | AES in counter mode; requires separate authentication when protecting data. |
| RSA/ECB/OAEPWithSHA-256AndMGF1Padding | RSA-OAEP with SHA-256 in the transformation name; requires verifying full OAEP parameters. |

For RSA, the ECB segment in the transformation name is a Cipher API naming convention; it does not mean RSA operates in ECB block mode like AES.

Avoid calling Cipher.getInstance("AES") for new data, as mode and padding may depend on provider defaults. Specify the full transformation and pass required parameters.

## 9. AES-GCM and Transformation Names

AES/GCM/NoPadding is a common choice for authenticated encryption. GCM produces ciphertext and an authentication tag, enabling detection of tampered data. Applications must manage nonces/IVs properly: never reuse a nonce under the same key.

Example:

~~~java
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import java.security.SecureRandom;

byte[] nonce = new byte[12];
new SecureRandom().nextBytes(nonce);

Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(
        Cipher.ENCRYPT_MODE,
        aesKey,
        new GCMParameterSpec(128, nonce));

byte[] ciphertext = cipher.doFinal(plaintext);
~~~

This is a minimal example; the nonce must be stored alongside the ciphertext for decryption. For high-volume writers, a mechanism guaranteeing per-key nonce uniqueness across multiple instances and post-restore is needed. Calling SecureRandom alone does not automatically solve uniqueness at all scales.

## 10. RSA-OAEP and Encryption Parameters

The transformation name RSA/ECB/OAEPWithSHA-256AndMGF1Padding is commonly used for RSA-OAEP. However, the transformation name does not always reflect every MGF1 parameter applied by a provider. When strict compatibility is needed, pass an explicit OAEPParameterSpec.

~~~java
import javax.crypto.Cipher;
import javax.crypto.spec.OAEPParameterSpec;
import javax.crypto.spec.PSource;
import java.security.spec.MGF1ParameterSpec;

OAEPParameterSpec oaep = new OAEPParameterSpec(
        "SHA-256",
        "MGF1",
        MGF1ParameterSpec.SHA256,
        PSource.PSpecified.DEFAULT);

Cipher cipher = Cipher.getInstance(
        "RSA/ECB/OAEPWithSHA-256AndMGF1Padding");
cipher.init(Cipher.ENCRYPT_MODE, recipientPublicKey, oaep);
byte[] wrapped = cipher.doFinal(dataKeyBytes);
~~~

The example illustrates wrapping a short data key; RSA-OAEP is not used to encrypt large data payloads. In envelope encryption, data is encrypted with a symmetric DEK, while RSA-OAEP or a KEK/KMS can wrap the DEK.

## 11. Hash Function Names

MessageDigest uses hash function names. Common names:

| Name | Output |
|---|---|
| SHA-256 | 256-bit digest |
| SHA-384 | 384-bit digest |
| SHA-512 | 512-bit digest |
| SHA3-256 | 256-bit SHA-3 digest |
| SHA3-512 | 512-bit SHA-3 digest |

Example:

~~~java
MessageDigest digest = MessageDigest.getInstance("SHA-256");
byte[] fingerprint = digest.digest(certificate.getEncoded());
~~~

Do not confuse a digest with a signature. SHA-256 computes a hash value but does not prove who created the data. Origin authentication requires a digital signature or MAC per the threat model.

MD5 and SHA-1 may still appear in legacy data or compatibility APIs, but should not be chosen for new security designs. A provider supporting an algorithm name does not mean it satisfies current policy.

## 12. MAC Names

MAC (Message Authentication Code) verifies data integrity and origin between parties sharing a secret key. Common names are HmacSHA256 or HmacSHA384.

~~~java
import javax.crypto.Mac;
import javax.crypto.SecretKey;

Mac mac = Mac.getInstance("HmacSHA256");
mac.init(hmacKey);
byte[] tag = mac.doFinal(message);
~~~

HmacSHA256 is a Mac service name, not a MessageDigest name. Do not pass HmacSHA256 to MessageDigest.getInstance or SHA-256 to Mac.getInstance when HMAC is desired.

MAC comparison must use a timing side-channel resistant method, such as MessageDigest.isEqual in relevant Java contexts. Never use String.equals for secrets or tags where constant-time comparison is required.

## 13. Key Generation Algorithm Names

KeyGenerator uses symmetric key algorithm names; KeyPairGenerator uses asymmetric key pair algorithm names.

~~~java
KeyGenerator aesGenerator = KeyGenerator.getInstance("AES");
aesGenerator.init(256);
SecretKey aesKey = aesGenerator.generateKey();

KeyPairGenerator rsaGenerator = KeyPairGenerator.getInstance("RSA");
rsaGenerator.initialize(3072);
KeyPair rsaPair = rsaGenerator.generateKeyPair();
~~~

Common names:

| Engine | Algorithm name | Example |
|---|---|---|
| KeyGenerator | AES | Generate an AES secret key. |
| KeyGenerator | HmacSHA256 | Generate an HMAC-SHA-256 key. |
| KeyPairGenerator | RSA | Generate an RSA key pair. |
| KeyPairGenerator | EC | Generate an EC key pair; requires specifying curve/parameters. |
| KeyPairGenerator | Ed25519 | Generate an Ed25519 key pair on supported runtimes. |

Algorithm names often do not contain full key size or curve details. For instance, EC requires a parameter spec or named curve; RSA requires a key size. Configure parameters explicitly per policy rather than relying on defaults.

## 14. KeyFactory and KeyAgreement Algorithm Names

KeyFactory converts between key specifications and key objects. KeyAgreement performs shared secret agreement.

Example KeyFactory names:

- RSA for RSA keys.
- EC for elliptic curve keys.
- Ed25519 for Ed25519 keys when supported by runtime/provider.

Example KeyAgreement names:

- ECDH for Elliptic Curve Diffie-Hellman.
- DH for classical Diffie-Hellman.

These names describe the algorithm or key family without specifying all parameters. For ECDH, both parties must use compatible curves and parameters. The KeyAgreement output must be passed through an appropriate KDF before being used as application keys, per the defined protocol.

## 15. KDF and SecretKeyFactory Names

SecretKeyFactory can provide services that create secret keys from a KeySpec. For example, PBKDF2WithHmacSHA256 is a common name for PBKDF2 using HMAC-SHA-256.

~~~java
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;
import java.util.Arrays;

char[] password = passwordProvider.getPassword();
byte[] salt = saltGenerator.createSalt();

PBEKeySpec spec = new PBEKeySpec(password, salt, iterationCount, 256);
try {
    SecretKeyFactory factory =
            SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
    byte[] derivedKey = factory.generateSecret(spec).getEncoded();
    // Protect derivedKey and clear it when no longer needed.
} finally {
    spec.clearPassword();
    Arrays.fill(password, '\0');
}
~~~

iterationCount and saltGenerator in the example are supplied by application policy. Never copy a literal iteration count from an example as a universal standard; choose parameters per current guidance, performance targets, and password protection requirements. PBKDF2 is a KDF, not a direct data encryption algorithm.

KDF names must be supported by the provider. KDFs like Argon2 may require additional libraries/providers; do not assume every JDK provides them out of the box.

## 16. AlgorithmParameters Names

Some algorithms require parameters beyond the key, such as IV, nonce, salt, curve, or OAEP parameters. JCA provides the AlgorithmParameters and AlgorithmParameterGenerator engines.

Common names:

| Name | Associated parameters |
|---|---|
| GCM | Nonce/IV and authentication tag length |
| OAEP | Hash, MGF, MGF parameters, and label |
| EC | Curve/domain parameters |
| PBE | Salt and iteration count |
| DH | Prime, generator, and domain parameters |

AlgorithmParameters names do not necessarily match Cipher transformation names. For example, the Cipher transformation AES/GCM/NoPadding typically uses GCMParameterSpec; the AlgorithmParameters engine may use the name GCM depending on the provider.

## 17. KeyStore Type Is Not a Cryptographic Algorithm Name

KeyStore.getInstance accepts a type name to select the storage format or backend:

~~~java
KeyStore fileStore = KeyStore.getInstance("PKCS12");
KeyStore legacyStore = KeyStore.getInstance("JKS");
~~~

Names such as PKCS12, JKS, or PKCS11 identify keystore types or provider services. They are not encryption algorithms used to protect business data.

Similarly, provider names like SunJCE or SunPKCS11 are provider identifiers, not algorithm names. A keystore alias such as app-signing-key is an entry identifier, not an algorithm.

## 18. Algorithm Names and ASN.1 Object Identifiers (OIDs)

In X.509 certificates, CSRs, CMS/PKCS#7, and ASN.1 structures, algorithms are typically identified by an **Object Identifier (OID)**. JCA usually uses string names, whereas ASN.1 structures use OIDs alongside accompanying parameters.

Examples:

| Algorithm/object | Common name | OID |
|---|---|---|
| RSA public key | rsaEncryption | 1.2.840.113549.1.1.1 |
| SHA-256 with RSA | sha256WithRSAEncryption | 1.2.840.113549.1.1.11 |
| EC public key | id-ecPublicKey | 1.2.840.10045.2.1 |
| ECDSA with SHA-256 | ecdsa-with-SHA256 | 1.2.840.10045.4.3.2 |
| Ed25519 | Ed25519 | 1.3.101.112 |

An OID in a certificate can describe the certificate signing algorithm, the public key algorithm in SubjectPublicKeyInfo, or an algorithm used in another structure. Those locations carry distinct meanings.

For instance, a certificate may hold an RSA public key in SubjectPublicKeyInfo while being signed by the CA using ECDSA. Do not read the public key OID and infer the issuer's signature algorithm.

JCA names and OIDs do not always map one-to-one when parameters are involved. For RSA-PSS, AlgorithmIdentifier carries PSS parameters such as hash, MGF, and salt length. When converting between JCA and ASN.1, preserve both the OID and its parameters accurately.

## 19. Algorithm Names in TLS

TLS uses several distinct kinds of names:

- TLSv1.2 or TLSv1.3 are protocol version names.
- TLS_AES_128_GCM_SHA256 is a cipher suite name.
- RSA, ECDSA, or Ed25519 may describe key/signature types used in authentication.
- AES/GCM/NoPadding is a JCA Cipher transformation.
- SHA-256 is a digest name.

In TLS 1.3, a cipher suite like TLS_AES_128_GCM_SHA256 specifies the AEAD and the hash for HKDF/transcript; key exchange and certificate authentication are negotiated in other parts of the handshake. Do not read a cipher suite name as a complete Cipher transformation name.

In Java, SSLContext.getInstance("TLS") requests a JSSE TLS service; it is not a direct data encryption algorithm name.

## 20. Checking Names and Services on a Provider

You can inspect algorithms advertised by the runtime:

~~~java
import java.security.Provider;
import java.security.Security;

for (String name : Security.getAlgorithms("Signature")) {
    System.out.println(name);
}

Provider provider = Security.getProvider("SunRsaSign");
if (provider != null) {
    Provider.Service service =
            provider.getService("Signature", "SHA256withRSA");
    System.out.println(service == null ? "not supported" : service.getAlgorithm());
}
~~~

Security.getAlgorithms returns the set of names registered across providers for a service type. Provider.getService checks a specific service. This verifies availability before instantiating an engine object.

For Cipher, providers often register the service under the base algorithm, such as AES. Mode and padding are specified in the transformation and should be verified by instantiating Cipher with the full transformation name:

~~~java
import java.security.Provider;
import java.security.Security;
import javax.crypto.Cipher;

Provider cipherProvider = Security.getProvider("SunJCE");
if (cipherProvider == null
        || cipherProvider.getService("Cipher", "AES") == null) {
    throw new IllegalStateException("AES cipher service is unavailable");
}

Cipher gcm = Cipher.getInstance("AES/GCM/NoPadding", cipherProvider);
~~~

To check the provider actually selected:

~~~java
Signature signature = Signature.getInstance("SHA256withRSA");
System.out.println(signature.getProvider().getName());
~~~

Do not merely inspect advertised name lists and assume an operation will succeed. Providers may still reject key sizes, curves, parameters, modes, or key objects during init.

## 21. Testing Algorithm Names in Real Environments

A testing procedure should include:

1. Identify the engine class and standard name to use.
2. Identify the approved provider and key-holding backend.
3. Verify the service exists in the provider.
4. Instantiate the engine object using the exact name and provider.
5. Initialize with production-equivalent keys and parameters.
6. Run known-answer tests or approved test vectors.
7. Verify outputs, error handling, encoding, and interoperability.
8. Verify auditing for provider, key ID, operation, and result.

For example, with AES/GCM/NoPadding, do not verify only that Cipher.getInstance succeeds. Verify GCMParameterSpec is accepted, nonce/tag are handled properly, and modified data is rejected upon decryption.

For signatures, sign and verify using the exact algorithm, key type, parameters, and signature format. RSA-PSS and RSA PKCS#1 v1.5 signatures are not interchangeable merely by changing the name.

## 22. Algorithm Names Can Differ Across Providers

Providers can differ in:

- Canonical names and registered aliases.
- Supported algorithms, key sizes, and curves.
- Which mode/padding combinations exist in transformations.
- Default parameters and parameter interpretation.
- Accepted key object types.
- Required JDK versions or native libraries.
- Error behavior when an algorithm is disabled.

One provider may support SHA256withRSA while lacking Ed25519; another may support Ed25519 while lacking a specific RSA transformation. An algorithm appearing in Java Standard Names does not guarantee every provider implements it.

Do not automatically switch to a similar-looking alias if a service is missing. When cross-provider compatibility is needed, define the list of supported names/providers, test on each runtime, and log the actual selection.

## 23. Algorithms Restricted by Security Policy

The JDK has security properties and provider policies to restrict weak or deprecated algorithms. For instance, TLS and certificate path validation can have separate disabled algorithm lists.

An algorithm appearing in a supported list does not mean the application is allowed to use it in every context. Algorithms may be blocked by:

- JDK security properties.
- TLS or certificate path policies.
- Provider or HSM configuration.
- FIPS requirements or internal standards.
- KMS/IAM policies by key purpose.
- Protocol or partner rules.

Do not relax security policy or enable weak algorithms just for compatibility with a legacy system. Identify affected data and partners, create a time-bound transition plan, and document approvals.

## 24. Naming Algorithms in Configuration and Inventory

To avoid ambiguity, configurations should separately record engine/service type, algorithm/transformation, provider, key reference, and parameters:

~~~yaml
operation: sign
engine: Signature
algorithm: RSASSA-PSS
provider: ApprovedHsmProvider
keyId: document-signing-v7
parameters:
  digest: SHA-256
  mgf: MGF1
  mgfDigest: SHA-256
  saltLength: 32
~~~

The example above is illustrative metadata and contains no key material. Provider and key ID values must be set per environment. For an AES-GCM encryption operation, inventory should store the transformation, key ID/version, nonce policy, and tag length; never write secret keys or nonce reuse state to inappropriate locations.

Do not use freeform display labels like "Strong RSA" instead of precise algorithm names. Display names can appear in UIs, but operational configs require exact canonical values, parameters, and providers.

## 25. Common Mistakes

- Confusing digest name SHA-256 with signature name SHA256withRSA.
- Passing HmacSHA256 to MessageDigest instead of Mac.
- Passing TLS_AES_128_GCM_SHA256 as a Cipher transformation.
- Calling only Cipher.getInstance("AES") and leaving mode/padding to defaults.
- Confusing SHA256withRSA with RSASSA-PSS.
- Choosing RSA without configuring key size or OAEP/PSS parameters per policy.
- Assuming all providers support identical names and aliases.
- Using a provider's internal alias as a portable algorithm name.
- Confusing PKCS12/JKS with data encryption algorithms.
- Confusing provider names SunJCE/SunRsaSign with algorithm names.
- Checking only getInstance without calling init and executing operations.
- Dropping OID parameters when processing certificates or CMS.
- Converting algorithm names while losing salt length, MGF digest, IV, or tag length.
- Choosing a weak algorithm merely because a provider still advertises it.
- Omitting the actual provider and key version from audit logs.

## 26. Practical Example: Choosing Algorithm Names for a Service

A service requires three capabilities: data encryption, metadata signing, and message authentication between two workloads.

The design can specify:

1. Data encryption: Cipher with AES/GCM/NoPadding, AES DEK, unique per-key nonce, and agreed tag length.
2. DEK wrapping: KMS/HSM using a KEK or RSA-OAEP per approved profile; store key ID/version and required parameters.
3. Metadata signing: Signature with RSASSA-PSS or another signature algorithm supported by both sides; explicitly specify PSS parameters.
4. Workload authentication: Mac with HmacSHA256 and a dedicated workload-scoped secret key.
5. Fingerprint hashing: MessageDigest with SHA-256.
6. Provider check: confirm the provider supports the exact engine, algorithm, key type, and parameters.
7. Auditing: log engine, algorithm/transformation, provider, key ID/version, principal, and operation; never log key bytes.

Each capability has its own purpose and key type. Do not use a single key or generic algorithm name across every operation simply to simplify configuration.

## 27. Algorithm Name Selection Checklist

Before configuring or invoking a cryptographic service, confirm:

- [ ] Correct engine class/service type is identified.
- [ ] Standard name is chosen per JCA/JDK docs or approved provider documentation.
- [ ] Algorithm name, alias, transformation, key type, OID, and protocol/cipher suite are clearly distinguished.
- [ ] For Cipher, algorithm, mode, and padding are explicitly specified.
- [ ] For Signature, hash, scheme, and required parameters are defined.
- [ ] For RSA-PSS/OAEP, hash, MGF, salt length, or label are fully specified.
- [ ] For AES-GCM, nonce policy and tag length are clearly established.
- [ ] Compatible key type, key size, curve, and key version are defined.
- [ ] Approved provider/backend is specified.
- [ ] Service is verified to actually exist on the target runtime.
- [ ] Engine is initialized with keys/parameters and appropriate tests are run.
- [ ] Security properties, compliance, and internal policy are verified.
- [ ] OID/parameter mapping is verified if exchanging certificates or ASN.1.
- [ ] Engine, algorithm, provider, key ID/version, and operation are recorded in inventory/audit.
- [ ] No automatic fallback to weak algorithms or unapproved aliases exists.

An algorithm name is a contract between the application, the JCA provider, and data-exchanging systems. Using it safely requires specifying the exact service type, standard name, parameters, key type, and provider. When this information is managed alongside key IDs/versions and audits, organizations can deploy algorithms consistently, replace providers under control, and maintain compatibility throughout the key lifecycle.
