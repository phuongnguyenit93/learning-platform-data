# PKCS#11

PKCS#11 is a programming interface standard for cryptographic devices and modules, commonly referred to as Cryptoki. It defines how applications locate tokens, open sessions, authenticate users, create and manage key objects, and request the device to perform operations such as signing, verification, encryption, decryption, key wrapping, and unwrapping. A token can be an HSM, smart card, TPM bridge, or a software implementation of PKCS#11; PKCS#11 itself is not synonymous with an HSM or a specific security certification level.

In Java, the `SunPKCS11` provider bridges the JCA/JCE interface to a vendor's native PKCS#11 library. This allows applications to use familiar APIs such as `KeyStore`, `KeyPairGenerator`, `Signature`, `Cipher`, and `KeyGenerator`, while private keys remain inside the token and cryptographic operations execute within the device's security boundary. Applications typically receive a `PrivateKey` object representing a key handle; this object is not a byte array containing the private key.

PKCS#11 is an important part of the Java KeyStore architecture when keys must reside in an HSM or token. It connects key generation, storage, authorization, usage, rotation, backup, and destruction with operational policies and auditing. Integration requires verifying the capabilities of the token, provider, JDK version, and supported cryptographic mechanisms.

## 1. What problem does PKCS#11 solve?

If an application stores a private key in a file keystore, the process typically must be able to read or decrypt the key material before using it. This introduces additional points of potential secret exposure: the filesystem, backups, memory dumps, process permissions, deployment copies, and password provisioning workflows. With an HSM or PKCS#11 token, private keys can be generated directly inside the device, tagged with non-exportable attributes, and used only through permitted operations.

For example, an artifact-signing service needs an RSA private key. The service can invoke `Signature` in Java with the `SunPKCS11` provider; the provider forwards the signing request to the HSM. The HSM uses the internal private key and returns the signature. The application receives the signature result without receiving the raw private key. If the token policy allows signing and forbids decryption or export, a compromise inside the application is less likely to expose the key material.

PKCS#11 is useful when you need to:

- Generate and keep private or symmetric keys within a dedicated security boundary.
- Set key object attributes such as non-extractable, sensitive, and allowed operations.
- Share a cryptographic device across multiple applications with authorization and auditing.
- Integrate an HSM with Java JCA/JCE without writing native cryptographic protocols manually.
- Separate device administration privileges, key-usage login credentials, and application deployment permissions.
- Support backup, recovery, rotation, and key destruction workflows per vendor capabilities.

PKCS#11 does not verify business identities, design rotation processes, or automatically ensure an application calls only authorized keys. Those controls must still be built at the IAM, application, CA, inventory, and operational layers.

## 2. Overall architecture

A Java application typically passes through multiple layers before an operation executes on the token:

1. The application calls JCA/JCE APIs, such as `Signature`, `Cipher`, or `KeyStore`.
2. JCA selects the provider supplying the requested service and algorithm.
3. `SunPKCS11` maps Java operations to corresponding Cryptoki functions.
4. The vendor's native PKCS#11 library communicates with the HSM, smart card, or token.
5. The token checks the session, login state, key object attributes, and operation permissions.
6. The device performs the cryptographic operation and returns the result to the provider.

```mermaid
flowchart TD
    A[Java application] --> B[JCA / JCE API]
    B --> C[SunPKCS11 provider]
    C --> D[Vendor PKCS#11 native library]
    D --> E[PKCS#11 slot]
    E --> F[Token: HSM / smart card / software token]
    F --> G[Key objects and mechanisms]
    G --> H[Signature / encryption / key management result]
    H --> A
```

The provider is an integration layer, not where private keys are stored. Key material is managed by the token according to the device's attributes and mechanisms. Some providers may cache metadata or manage session pools, but that does not mean raw private keys are downloaded to the application.

### 2.1. PKCS#11 components

| Component | Meaning | Example |
|---|---|---|
| PKCS#11 module/library | Native library implementing the Cryptoki API | `libvendor-pkcs11.so`, `vendorpkcs11.dll` |
| Slot | Communication endpoint that can hold a token or device | Slot 0, slot 1 |
| Token | Logical area providing key objects, certificates, login, and cryptographic mechanisms | HSM partition, smart card |
| Session | Logical connection between application and token | Read-only or read-write session |
| Object | Item stored or managed inside a token/session | Private key, public key, certificate, secret key |
| Attribute | Property describing an object and usage permissions | `CKA_LABEL`, `CKA_SIGN`, `CKA_EXTRACTABLE` |
| Mechanism | Algorithm or operation variant supported by the token | `CKM_RSA_PKCS`, `CKM_ECDSA`, `CKM_AES_GCM` |
| PIN/role | Authentication credential for a token user or role | User PIN, Security Officer (SO) PIN |

A slot does not necessarily correspond to a single physical device. An HSM can expose multiple logical partitions or tokens; a token may be presented via one or more slots depending on the driver. Verify the exact slot, token label, and partition in the vendor documentation.

## 3. Slots, tokens, sessions, and login

### 3.1. Slots and tokens

A slot is the access point to a token. When initializing the provider, an application can select a slot by specific slot number or index in the slot list. These two concepts differ: `slot` is the ID reported by the module, whereas `slotListIndex` is the position of the slot in the list returned by the module. If misconfigured, the application may connect to the wrong token or fail to find a token.

A token can persistently store key objects and provide device info, login status, and a mechanism list. The token label is often used for operational identification, but should not be treated as a unique identifier or secret. Inventories should link vendor, serial, partition, slot, token label, and provider configuration.

### 3.2. Sessions

A session is the working context with a token. PKCS#11 distinguishes read-only sessions from read/write sessions. A session can create temporary objects or operate on token objects depending on permissions. Objects with `CKA_TOKEN = false` are typically session objects and disappear when the session closes; objects with `CKA_TOKEN = true` are token objects and persist according to the device mechanism.

Java applications using `SunPKCS11` generally do not open and close individual PKCS#11 sessions directly. The provider manages sessions to serve JCA/JCE. If an application calls native PKCS#11 APIs directly, it must manage session lifecycles, errors, concurrency, and cleanup per the module documentation.

### 3.3. User PIN and SO PIN

Tokens may distinguish between Security Officer (SO) and User roles. SO is typically used for token initialization, PIN management, or device-supported administrative tasks. User login is used to access private objects and perform cryptographic operations per policy. Exact roles and behavior depend on the token.

Never use the SO PIN in business applications. Applications should receive credentials through a secret management mechanism or HSM authentication integration; never hardcode PINs in source code, version-controlled config files, command lines, or logs. Some tokens enforce retry limits and lock the PIN after repeated wrong attempts. Unbounded automatic retries can lock the token and disrupt the entire service.

### 3.4. Login and logout

On some tokens, login state has a broader scope than a single session; sessions within the same application may share authentication state. Specific behavior depends on the module and token. `KeyStore.load(null, pin)` in `SunPKCS11` is often where the provider performs login to access the token. Do not assume all providers share identical semantics for login, logout, session pooling, or concurrent access.

## 4. Key objects and important attributes

PKCS#11 manages keys as objects. Each object has a class, key type, and attributes that determine identity, usage permissions, exportability, and lifecycle.

| Attribute | General meaning | Security note |
|---|---|---|
| `CKA_CLASS` | Object class, e.g., public key, private key, secret key, or certificate | Must verify the exact class before use |
| `CKA_KEY_TYPE` | Key type such as RSA, EC, or AES | Does not replace checking algorithms and parameters |
| `CKA_TOKEN` | Whether the object persists as a token object or only within the session | `true` is typically used for objects that must survive session closure |
| `CKA_PRIVATE` | Whether the object requires login to access per token semantics | Does not imply the object is a private key; public/certificate objects can also be private |
| `CKA_LABEL` | Human-readable label of the object | Can be duplicated or changed; do not use as a unique identifier |
| `CKA_ID` | Object identifier often used to link a key pair and certificate | Should be managed stably according to organizational conventions |
| `CKA_SENSITIVE` | Restricts reading sensitive attributes such as the key value | Helps prevent key material exposure via API |
| `CKA_EXTRACTABLE` | Indicates whether the key can be extracted/wrapped per token rules | Set to `false` when policy requires non-exportable keys; also inspect separate backup mechanisms |
| `CKA_SIGN` | Permits using the key for signing | Enable only if the key's purpose is signing |
| `CKA_VERIFY` | Permits using the public key for verification | Not equivalent to signing permission |
| `CKA_ENCRYPT` | Permits encryption with an appropriate key | Do not enable for signing-only keys |
| `CKA_DECRYPT` | Permits decryption | Private or secret keys must be scoped to their purpose |
| `CKA_WRAP` | Permits using the key to wrap other keys | Control KEK/DEK relationships |
| `CKA_UNWRAP` | Permits using the key to unwrap other keys | Can widen impact if granted too broadly |
| `CKA_DERIVE` | Permits key derivation via supported mechanisms | Control input, mechanism, and scope of derived keys |
| `CKA_ALWAYS_AUTHENTICATE` | Requires additional authentication per operation as supported by the token | Useful for high-risk keys; affects UX and throughput |

Not every token supports every attribute or permits changing attributes after creation. Some attributes are immutable; some can only be set during generation/import. Providers may apply default values. Therefore, configurations must be tested on the exact HSM model, firmware, and PKCS#11 module.

### 4.1. Sensitive and extractable are not the same

`CKA_SENSITIVE = true` restricts reading sensitive values of the object. `CKA_EXTRACTABLE = false` prevents extracting the key per token rules. The two attributes are related but not synonymous. A key can be sensitive yet still extractable via an authorized wrapping mechanism; a non-extractable key is not automatically safe from unauthorized use if an attacker has permission to invoke `CKA_SIGN` or `CKA_DECRYPT`.

Therefore, you must control both reading key material and key-usage permissions. For a signing key, allow `CKA_SIGN` and deny decrypt, wrap, or export. For a KEK, allow wrap/unwrap in a specific context and deny signing. Permissions must reflect the exact purpose and threat model.

### 4.2. Linking private key, public key, and certificate

Tokens often store the private key, public key, and certificate as separate objects. `CKA_ID` can be used to link objects belonging to the same key pair; `CKA_LABEL` aids human identification. How `KeyStore` aliases map to these objects depends on the provider and token.

Do not assume the alias always equals `CKA_LABEL` or `CKA_ID`. When importing a certificate into a token, ensure the public key in the certificate matches the private key object and links properly according to provider rules. If multiple objects share duplicate labels or IDs, the application may locate the wrong key.

## 5. Mechanisms and token cryptographic capabilities

A mechanism describes an algorithm or operation variant supported by a token. A token might support RSA key generation but lack a specific padding mode; it might support AES-GCM but lack AES-KW; or it might restrict key sizes.

Common mechanisms:

| Mechanism | Purpose | Notes |
|---|---|---|
| `CKM_RSA_PKCS_KEY_PAIR_GEN` | Generate an RSA key pair | Check supported key sizes and parameters |
| `CKM_RSA_PKCS` | RSA PKCS#1 v1.5 operation for the corresponding mechanism | Distinguish signing vs encryption by API/operation |
| `CKM_SHA256_RSA_PKCS` | Sign/verify RSA with SHA-256 via integrated mechanism | Cross-check JCA `SHA256withRSA` mapping |
| `CKM_EC_KEY_PAIR_GEN` | Generate an EC key pair | Curve must be supported by the token |
| `CKM_ECDSA` | Perform ECDSA | Pay attention to PKCS#11 signature format and JCA provider mapping |
| `CKM_AES_KEY_GEN` | Generate an AES key | Define length and secret key attributes |
| `CKM_AES_GCM` | AEAD encryption/decryption AES-GCM | Nonce, tag, and AAD must be managed accurately |
| `CKM_AES_KEY_WRAP` | Wrap/unwrap keys via AES Key Wrap | Verify support and wrap/unwrap attributes |
| `CKM_SHA256` | SHA-256 hash | Can be used standalone or combined in signing mechanisms depending on provider |

The mechanism names here are illustrative examples. Not every token or provider version supports all of them. Inspect the token's mechanism list and flags, vendor documentation, and the JDK's JCA mapping. Never assume that because an algorithm exists in Java, the HSM also supports it.

### 5.1. JCA algorithms and PKCS#11 mechanisms

JCA uses high-level algorithm names such as `SHA256withRSA`, `RSASSA-PSS`, `AES/GCM/NoPadding`, or `ECDSA`. PKCS#11 uses mechanism IDs and parameter structures. `SunPKCS11` maps between the two layers. Mappings can vary by JDK, token, mechanism, and provider configuration.

Some operations may be split by the provider between Java and the token. For example, the digest might be computed in a software provider and only the RSA operation performed by the HSM, depending on the mapping. If policy requires the entire operation to execute inside the HSM, verify the actual mechanism used and configure the provider to prevent accidental software fallback.

### 5.2. Restricting mechanisms

The `SunPKCS11` provider can be configured to restrict or disable mechanisms. This is useful when an organization wants to block weak or unapproved algorithms. However, disabling mechanisms can prevent applications from initializing `Signature`, `Cipher`, or `KeyPairGenerator`. Test compatibility before rolling out a new policy.

## 6. Java JCA and the SunPKCS11 provider

Java Cryptography Architecture (JCA) provides APIs and a provider mechanism for cryptographic services. JCE adds services such as ciphers and key agreement. A provider is an implementation supplying concrete algorithms. `SunPKCS11` is a bridge provider translating Java operations to a native PKCS#11 module.

On modern JDKs, the `SunPKCS11` provider is typically configured from the base provider via `Provider.configure(...)`. The configured provider name usually has a suffix matching `name` in the config file, such as `SunPKCS11-HSM`. This is the configured provider name, distinct from the base provider name `SunPKCS11`.

Some minimal runtimes may not bundle the `jdk.crypto.cryptoki` module; confirm that the JDK module and provider are present. Provider configuration methods and capabilities may vary across JDK vendors/versions.

## 7. Configuring SunPKCS11

`SunPKCS11` uses a configuration file to specify the provider name, native library path, and slot/token. Minimal example:

```properties
name = HSM
library = /opt/vendor/lib/libvendor-pkcs11.so
slot = 0
```

On Windows, `library` points to the vendor-installed DLL. The path must match the Java process architecture (32-bit/64-bit), library version, and native dependencies. On Linux, check read/execute permissions, loader path, and dependent libraries.

You can choose `slotListIndex` instead of `slot`. The two options have different meanings: `slot` selects a specific slot ID, while `slotListIndex` selects a position in the slot list. Do not configure both simultaneously if the provider forbids it. Verify the slot after module initialization, especially in environments with multiple partitions or devices that change order.

### 7.1. Default attributes during key generation

`SunPKCS11` allows declaring PKCS#11 attributes applied to objects created via the provider. Syntax and capabilities depend on the JDK/provider; illustrative example for an RSA key pair:

```properties
name = HSM
library = /opt/vendor/lib/libvendor-pkcs11.so
slot = 0

attributes(generate, CKO_PRIVATE_KEY, CKK_RSA) = {
  CKA_TOKEN = true
  CKA_PRIVATE = true
  CKA_SENSITIVE = true
  CKA_EXTRACTABLE = false
  CKA_SIGN = true
}

attributes(generate, CKO_PUBLIC_KEY, CKK_RSA) = {
  CKA_TOKEN = true
  CKA_VERIFY = true
}
```

The example sets the private key as a token object, private, sensitive, and non-extractable; the public key is allowed to verify. This is not a universal policy for all keys. If a key needs to decrypt, wrap, or derive, the corresponding attributes must be designed specifically. A token may reject certain attributes or require a separate backup mechanism. Always inspect object attributes after creation using a vendor-supported tool.

### 7.2. Configuring the provider in the JDK

Example for Java 9 and later:

```java
import java.security.Provider;
import java.security.Security;

public final class Pkcs11ProviderLoader {
    public static Provider load(String configPath) {
        Provider base = Security.getProvider("SunPKCS11");
        if (base == null) {
            throw new IllegalStateException(
                "SunPKCS11 provider is unavailable in this JDK"
            );
        }

        Provider configured = base.configure(configPath);
        if (Security.getProvider(configured.getName()) == null) {
            Security.addProvider(configured);
        }
        return configured;
    }
}
```

`configure` returns the configured provider; do not assume the original base provider has become the token-specific provider. The application must use the exact configured provider instance or name when obtaining `KeyStore`, `Signature`, and other services.

On older JDKs, provider configuration mechanisms may differ. Do not copy Java 9+ examples into legacy runtimes without checking the corresponding documentation.

## 8. Using PKCS#11 as a Java KeyStore

Java KeyStore is an abstraction for accessing key entries and certificate entries. When using a file-based keystore such as JKS or PKCS12, data resides in a file. With `PKCS11`, the keystore is mapped by the provider to a token; data is managed by the HSM/token rather than a regular keystore file.

| Characteristic | JKS/PKCS12 | PKCS11 KeyStore |
|---|---|---|
| Storage location | File or application-managed storage | Token/HSM via PKCS#11 module |
| Opening keystore | Read file and password | Typically `load(null, pin)` after provider is configured |
| Private key | Can be stored encrypted in the keystore file | Can reside in the token and be non-exportable |
| Lifecycle | File, backup, permissions, and password | Token object, HSM policy, PIN, session, and vendor backup |
| Portability | File can be copied if allowed | Depends on the token's backup/restore mechanism and security domain |
| Writability | Per keystore implementation | Depends on provider/token; do not assume all KeyStore operations are supported |

When opening a PKCS11 KeyStore, the `InputStream` is typically `null` because there is no file to read. The password argument is used as the PIN per `SunPKCS11` and token implementation. Some providers require a callback or separate login mechanism.

### 8.1. Listing aliases and certificates

The Java example below loads the token and lists aliases/certificates. PIN retrieval is abstracted to avoid placing the PIN in source code.

```java
import java.security.KeyStore;
import java.security.Provider;
import java.security.cert.Certificate;
import java.util.Enumeration;

public final class TokenInventory {
    public static void list(Provider pkcs11, char[] pin)
            throws Exception {
        if (pin == null) {
            throw new IllegalArgumentException("PIN must be supplied");
        }
        KeyStore keyStore = KeyStore.getInstance("PKCS11", pkcs11);
        try {
            keyStore.load(null, pin);

            Enumeration<String> aliases = keyStore.aliases();
            while (aliases.hasMoreElements()) {
                String alias = aliases.nextElement();
                Certificate certificate = keyStore.getCertificate(alias);

                System.out.println("Alias: " + alias);
                System.out.println("Key entry: "
                    + keyStore.isKeyEntry(alias));
                System.out.println("Certificate entry: "
                    + keyStore.isCertificateEntry(alias));
                if (certificate != null) {
                    System.out.println("Certificate type: "
                        + certificate.getType());
                }
            }
        } finally {
            java.util.Arrays.fill(pin, '\0');
        }
    }
}
```

This snippet illustrates an inventory operation; in production, avoid printing sensitive aliases or certificate metadata if logs have broad access scope. The PIN must come from an appropriate secret source and the character array cleared best-effort after use. Clearing the array does not prove every internal copy in the provider/JVM was erased from memory.

### 8.2. Obtaining a private key handle and signing

The following example assumes the token already holds an RSA private key and corresponding certificate. Signing is performed through the PKCS#11 provider; the private key object is never converted to a byte array.

```java
import java.security.KeyStore;
import java.security.PrivateKey;
import java.security.Provider;
import java.security.Signature;
import java.security.cert.Certificate;
import java.util.Arrays;

public final class HsmSigning {
    public static byte[] sign(
            Provider pkcs11,
            char[] pin,
            String alias,
            byte[] message) throws Exception {

        if (pin == null) {
            throw new IllegalArgumentException("PIN must be supplied");
        }
        KeyStore keyStore = KeyStore.getInstance("PKCS11", pkcs11);
        try {
            keyStore.load(null, pin);

            if (!keyStore.isKeyEntry(alias)) {
                throw new IllegalArgumentException(
                    "Alias does not identify a key entry"
                );
            }

            PrivateKey privateKey = (PrivateKey) keyStore.getKey(alias, null);
            Certificate certificate = keyStore.getCertificate(alias);
            if (privateKey == null || certificate == null) {
                throw new IllegalStateException(
                    "Private key or certificate is unavailable"
                );
            }

            Signature signer = Signature.getInstance("SHA256withRSA", pkcs11);
            signer.initSign(privateKey);
            signer.update(message);
            byte[] signature = signer.sign();

            Signature verifier = Signature.getInstance("SHA256withRSA");
            verifier.initVerify(certificate.getPublicKey());
            verifier.update(message);
            if (!verifier.verify(signature)) {
                throw new IllegalStateException(
                    "Signature verification failed"
                );
            }
            return signature;
        } finally {
            Arrays.fill(pin, '\0');
        }
    }
}
```

The example uses `SHA256withRSA`; the key, mechanism, and token must support this algorithm. If the token uses ECDSA or RSA-PSS, choose the appropriate JCA algorithm and parameters. Do not skip certificate/key mapping verification in real systems. Verification code only confirms the sign/verify pair is compatible; production also requires checking signer identity, policy, content to be signed, and auditing.

### 8.3. Generating a key pair inside the token

When supported by the provider and token, Java can request key pair generation directly inside the token:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Provider;

public final class HsmKeyGeneration {
    public static KeyPair generateRsa(Provider pkcs11)
            throws Exception {
        KeyPairGenerator generator =
            KeyPairGenerator.getInstance("RSA", pkcs11);
        generator.initialize(3072);
        return generator.generateKeyPair();
    }
}
```

The resulting `PrivateKey` is an object handle managed by the provider. For the key to persist after the session closes or process restarts, the `CKA_TOKEN` attribute and object defaults must be configured properly. Do not rely on provider defaults; verify the object on the token after creation. The 3072 size is only an example and must be selected per policy and HSM capabilities.

## 9. Configuration and usage with keytool

`keytool` can access a PKCS11 token as a non-file-based keystore. When the provider has been configured in `java.security` or loaded through an appropriate mechanism, the token can be listed with:

```bash
keytool -list \
  -keystore NONE \
  -storetype PKCS11 \
  -providerName SunPKCS11-HSM
```

`NONE` tells `keytool` that the keystore is not a file. `SunPKCS11-HSM` must match the configured provider name; the actual name depends on `name` in the configuration. `keytool` can prompt for the PIN. Avoid passing the PIN via `-storepass` on the command line because it can be exposed through process listings, shell history, or logs.

Operations such as `-genkeypair`, `-importcert`, `-delete`, or `-changealias` may depend on the provider and token. Do not assume every file keystore operation is supported on PKCS11. Test on a staging token and consult JDK/vendor documentation before operating on production keys.

## 10. Security configuration and usage permissions

PKCS#11 integration requires configuring key objects and permissions so only the right workload can invoke the right operations. Core principles:

- Generate private keys inside the token if non-exportable protection is required.
- Set `CKA_SENSITIVE` and `CKA_EXTRACTABLE` per policy; verify actual values after creation.
- Enable `CKA_SIGN`, `CKA_DECRYPT`, `CKA_WRAP`, `CKA_UNWRAP`, or `CKA_DERIVE` only when required by purpose.
- Separate signing keys, KEKs, DEKs, and CA keys; never reuse one key for multiple roles.
- Restrict token login, PINs, service accounts, and access permissions to the native library.
- Protect provider config files because library paths, slots, and mechanisms can reveal topology or affect the security boundary.
- Never let applications use the SO role or token administration privileges when they only need to sign.
- Monitor failed logins, session exhaustion, anomalous key usage, and object modifications.
- Maintain procedures for rotation, backup, restoration, and destruction per actual token capabilities.

`CKA_EXTRACTABLE = false` reduces the risk of exporting key material, but does not stop an attacker from using the key to sign if they obtain the credentials and invocation rights. Therefore, authorization must be enforced at both the HSM and application layers. Key operations can be scoped by service identity, partition, application allowlist, or vendor policy where supported.

## 11. Session management, concurrency, and performance

HSMs have limits on session count, signing throughput, and concurrent operations. The Java provider may pool or reuse sessions, but management behavior depends on the JDK and provider. Applications must handle transient errors, timeouts, token removal, network partitions, login expiration, and session exhaustion.

Practical considerations:

- Do not recreate providers or initiate new logins for every request unnecessarily.
- Do not share a mutable `Signature` object across multiple threads.
- Create `Signature` instances per operation or per thread according to the application's concurrency model.
- Check session limits and pooling behavior; avoid unclosed sessions in native integrations.
- Use bounded concurrency and backpressure so requests do not overwhelm the HSM.
- Handle bounded retries and idempotency for suitable operations; never retry indefinitely on wrong PINs.
- Measure latency, throughput, queue depth, session errors, and HSM health.
- Test failover and recovery after token or network disconnection.

Not all operations are safe to blindly retry. For example, creating a key object can create duplicate objects if the client does not know whether the prior request succeeded. Require a request ID or lookup rule by `CKA_ID` to handle indeterminate states.

## 12. Key object lifecycle management

PKCS#11 supports object operations, but lifecycle must be governed at a higher layer. Inventories should record `key_id`, version, token/partition, object class, key type, `CKA_ID`, label, purpose, attributes, owner, creation event, and status.

### 12.1. Creation and registration

When creating keys, use in-token generation whenever possible. Choose attributes before creation because many attributes are immutable afterward. Record key references and stable IDs in the inventory. For key pairs, link public key/private key/certificate by ID and verify that the public key in the certificate matches the key object.

### 12.2. Usage

Every operation must have explicit authorization and purpose. Signing keys only sign; KEKs only wrap/unwrap; key agreement keys are used only for approved mechanisms. Applications should not allow callers to pass arbitrary aliases without checking tenant, resource, purpose, and key version status.

### 12.3. Rotation

Rotation typically creates a new object with a new `CKA_ID` or key reference, followed by updating certificates/workloads. If historical data requires decryption, keep the old version within the approved scope and retention window; do not delete the old object immediately upon generating the new key. For certificate signing, issue a new certificate and handle the old certificate under PKI policy.

### 12.4. Backup and recovery

Backing up keys in an HSM is not necessarily a standard private key export. Vendors may require a secure backup domain, quorum, wrapping key, backup appliance, or proprietary replication mechanism. Do not treat `KeyStore.store()` as an assumption that the entire HSM token has been backed up. Test restoration per provider documentation and verify that objects, attributes, certificate mappings, and access permissions are properly restored.

### 12.5. Destruction

Deleting an object from a token may require specific permissions, logins, or device states. Deleting an object does not delete backups or replicas. Before destruction, check dependencies, certificates, ciphertexts, wrapped DEKs, backups, legal holds, and recovery paths. After destruction, record a tombstone/audit event so old snapshots do not recreate destroyed keys against policy.

## 13. PKCS#11 and certificates

HSMs typically store private key objects alongside certificate objects. A certificate is public data signed by a CA; the private key is secret. A certificate can be imported after CA issuance and linked to the private key via `CKA_ID` as supported by the token/provider.

Typical workflow:

1. Generate the key pair in the HSM.
2. Export the public key from the token.
3. Generate a CSR using a provider/tool capable of signing with a key handle.
4. Submit the CSR to the CA and complete identity verification.
5. Receive the certificate and verify SAN, issuer, validity, KU/EKU, and chain.
6. Import the certificate object into the token or certificate repository.
7. Link the certificate with the private key object matching the right ID.
8. Verify actual TLS/signature operations.

The standard JDK does not provide a general API to issue CSRs for all certificate types. Applications typically use a suitable PKI library or CA/provider tooling to generate CSRs; confirm that the library can use a private key handle through JCA without requiring export of key material.

Do not treat a certificate's presence in a PKCS11 KeyStore as proof that the corresponding private key exists or matches. Verify the key entry, certificate chain, and proof-of-possession via a sign/verify operation.

## 14. PKCS#11 and envelope encryption

In envelope encryption, an application generates or requests a DEK to encrypt data, then uses a KEK in an HSM/KMS to wrap the DEK. The HSM can keep the KEK non-extractable and perform wrap/unwrap; the application receives only the wrapped DEK and may receive the DEK depending on the provider's design. Some services perform encryption/decryption entirely inside the boundary, while others return the plaintext DEK to the application. Distinguish between these two models.

```mermaid
sequenceDiagram
    participant App as Java application
    participant HSM as PKCS#11 token
    participant Store as Data store
    App->>App: Generate or obtain DEK per policy
    App->>App: Encrypt payload with DEK
    App->>HSM: Wrap DEK using KEK handle
    HSM-->>App: Wrapped DEK
    App->>Store: Store ciphertext + wrapped DEK + metadata
    App->>Store: Read ciphertext and wrapped DEK
    App->>HSM: Unwrap DEK per permissions and context
    HSM-->>App: DEK or key handle per provider
    App->>App: Decrypt payload
```

If the DEK is returned as raw bytes, the application must protect memory, logs, crash dumps, and lifetime. If the provider supports non-exportable key handles, the design can keep more operations inside the token, though capability and performance must be verified. AAD, tenant ID, resource ID, and purpose should be bound into context via appropriate mechanisms; prevent wrapped DEKs from being used across tenants.

## 15. Integrating PKCS#11 in multi-application environments

One HSM may serve multiple services or tenants. Partition key objects, roles, partitions, credentials, and policies. Do not share a single PIN or an overly permissive key object across multiple applications if they can be separated by service identity.

Design questions:

- Does each application have its own token/partition, or do they share a partition with separate policies?
- Are `CKA_ID` and labels namespaced to prevent collisions?
- Who is authorized to create, list, sign, wrap, unwrap, back up, and delete objects?
- Can HSM audit logs tie operations to specific service identities?
- Are operation counts, rates, and sessions bounded per workload?
- Does cluster failover preserve object IDs, attributes, and replication consistency?
- How do you prevent a workload from knowing another tenant's alias and using that key?

In the application, an alias must never act as an authorization token. Before using an alias, the service must authenticate the caller and cross-check the key inventory against tenant, resource, purpose, and status. HSM policy should act as the final enforcement layer if supported by the product.

## 16. Common mistakes when integrating PKCS#11

- **Selecting the wrong native library:** 32/64-bit architecture or dependency mismatches prevent the provider from loading.
- **Confusing slot ID and slot list index:** the application connects to the wrong token or cannot locate the token.
- **Using the wrong provider name:** `SunPKCS11` is the base provider; the configured name may be `SunPKCS11-HSM`.
- **Failing to configure `CKA_TOKEN`:** key objects may exist only in the session and vanish when the session closes.
- **Misconfiguring `CKA_EXTRACTABLE` or `CKA_SENSITIVE`:** keys may be exportable or unable to satisfy required operations.
- **Assuming labels are unique:** aliases can point to the wrong object when labels collide; managed IDs and mappings are needed.
- **Putting the SO PIN in the application:** expands administrative privileges and increases blast radius if the application is compromised.
- **Hardcoding PINs or passing them via command line:** credentials can appear in source, process lists, shell history, or logs.
- **Assuming all JCA algorithms run on the HSM:** the token may lack the mechanism or provider mapping.
- **Silent fallback to software:** private keys or operations may no longer stay inside the intended security boundary.
- **Not checking key/certificate pairs:** the certificate may not match the private key alias.
- **Not handling session exhaustion:** high load causes the HSM to reject requests or spike latency.
- **Uncontrolled retries:** wrong PINs can lock the token; key generation can create duplicate objects.
- **Treating a PKCS11 KeyStore like a file:** `KeyStore.store()` and write operations may be unsupported or have different semantics.
- **Confusing PKCS#11 with FIPS validation:** using PKCS#11 does not itself prove the HSM/module is certified or operating in a required mode.
- **Not testing backup/restore:** objects may fail to restore with the right partition, attributes, certificate mapping, or permissions.

## 17. Testing and verifying deployments

Before going to production, test on the corresponding token and firmware. Test suites should cover:

| Test group | Scenario | Expected outcome |
|---|---|---|
| Provider loading | Wrong path, missing dependency, wrong native architecture | Initialization fails clearly; no unintended fallback |
| Slot/token | Non-existent slot, token not inserted, or wrong partition | Deterministic error reported; wrong token is not used |
| Authentication | Wrong PIN, expired PIN, retry limit | Safe rejection without unbounded retries |
| Object attributes | Private key sensitive/non-extractable | Cannot read raw key or export against policy |
| Operation policy | Signing key attempts decrypt or wrap | Token rejects unauthorized operation |
| Mechanism | Unsupported or disabled algorithm | Clear error; application does not switch to an unauthorized provider |
| Key/certificate mapping | Certificate does not match key pair | Proof-of-possession check fails |
| Concurrency | Exceeding session limits or concurrent requests | Bounded backpressure/retry, no session leaks |
| Failover | Loss of HSM node or network | Switches nodes as designed; no lost or mismatched key versions |
| Lifecycle | Rotation, backup, restore, revoke, and destroy | Inventory, object attributes, and states remain consistent |

Do not test only successful operations. Negative tests are needed to prove the token rejects invalid permissions, keys are non-exportable, and deleted objects cannot continue to be used. Record test ID, provider/JDK version, firmware, slot/partition reference, mechanism, and audit event; never log PINs or key material.

## 18. Complete configuration and deployment example

A deployment configuration may consist of three parts: installing the native library, creating the provider config, and configuring the application. Illustrative sequence:

1. Install the PKCS#11 driver/library with the right version and architecture.
2. Create the partition/token on the HSM per administrative and quorum procedures.
3. Create the User PIN/credential via a secure channel; do not use the SO PIN for applications.
4. Write the provider config with `name`, `library`, and `slot` or `slotListIndex`.
5. Verify provider loading and token visibility using vendor tools/utilities.
6. Configure attributes for key generation; generate a test key.
7. Inspect object attributes, key/certificate mapping, and operations.
8. Integrate JCA in the application; measure latency and concurrency.
9. Establish auditing, alerts, backup, restore, and rotation runbooks.
10. Deploy to production only after security review and recovery tests pass.

Never place configuration files containing internal paths, PINs, SO credentials, or sensitive HSM information in public repositories. Config files may not necessarily hold secrets, yet they can influence device selection and permitted mechanisms.

## 19. Inventory example for keys in an HSM

Inventories should record metadata and references, never raw keys.

```yaml
key_object:
  key_id: artifact-signing-key
  version: "v4"
  provider: SunPKCS11-HSM
  token:
    vendor: example-hsm
    partition_reference: signing-partition
    slot_id: 0
    token_label: ARTIFACT-SIGNING
  object:
    class: CKO_PRIVATE_KEY
    key_type: CKK_RSA
    cka_id: "artifact-signing-v4"
    cka_label: "artifact-signing"
  attributes:
    token: true
    private: true
    sensitive: true
    extractable: false
    sign: true
    decrypt: false
    wrap: false
    unwrap: false
  purpose: code-signing
  lifecycle:
    status: ACTIVE
    owner: release-security
    created_at: "2026-11-28T03:00:00Z"
  certificate:
    serial: "03A81F20"
    issuer: "Example Code Signing CA"
```

This is illustrative data. `slot_id`, `token_label`, `CKA_ID`, and provider name must come from the actual environment. Never put PINs, private keys, recovery shares, or credentials into the inventory.

## 20. Real-world scenario: Java service signing artifacts with an HSM

A release pipeline needs to sign every artifact with the organization's private key. Previously, the key was stored in a PKCS12 file on build machines. That model meant every agent potentially needed to read the file and password, while creating copies in images, backups, and workspaces.

The team moved the signing key into an HSM. The key pair was generated in a dedicated partition with `CKA_TOKEN = true`, `CKA_PRIVATE = true`, `CKA_SENSITIVE = true`, `CKA_EXTRACTABLE = false`, and `CKA_SIGN = true`. The public key was used to issue a code-signing certificate. The Java service configured `SunPKCS11`, loaded the PKCS11 KeyStore, and obtained the private key handle under the registered alias.

The pipeline authenticates only via an approved workload identity. The signing service checks release authorization, artifact digest, key version, and certificate status before invoking `Signature`. The HSM performs the signing operation and returns the signature. Audits record service identity, key ID/version, timestamp, digest reference, and operation result; logs contain neither the private key nor the PIN.

During rotation, the team generates a new key version in the HSM, issues a new certificate, updates the signing service, and verifies artifacts with the corresponding public key/certificate. The old key is retained for the necessary period to verify historical artifacts if required by policy, then destroyed through the HSM backup/replica/destruction workflow. The team does not delete the old key immediately at cutover because already-released artifacts may still require verification.

## 21. PKCS#11 operational checklist

- [ ] Correct PKCS#11 module, vendor library, version, and native architecture identified.
- [ ] Slot ID, slot list index, token label, and partition verified.
- [ ] `SunPKCS11` provider properly configured; exact configured provider instance/name used.
- [ ] JDK includes the `jdk.crypto.cryptoki` module and is compatible with the provider.
- [ ] User PIN retrieved via secret channel; SO PIN absent from the application.
- [ ] PIN is never hardcoded, passed on the command line, or written to logs.
- [ ] Key objects have `CKA_TOKEN`, `CKA_PRIVATE`, `CKA_SENSITIVE`, and `CKA_EXTRACTABLE` matching policy.
- [ ] Sign/decrypt/wrap/unwrap/derive attributes accurately reflect purpose.
- [ ] `CKA_ID`, labels, and alias mappings are managed to prevent object confusion.
- [ ] JCA algorithms map to mechanisms actually supported by the token.
- [ ] No unintended software fallback when policy requires in-HSM operations.
- [ ] Private keys are generated inside the token if non-exportable protection is required.
- [ ] Certificates match the public key and selected private key object.
- [ ] Sessions, concurrency, timeouts, retries, and failover are tested.
- [ ] Audits record actor, key ID/version, operation, and outcome.
- [ ] Dedicated runbooks exist for backup/restore, rotation, revocation, and destruction.
- [ ] Both allowed operations and operations that must be rejected have been tested.
- [ ] Inventory contains only metadata/references, never key material or credentials.

## 22. Self-check questions

1. Is PKCS#11 an interface standard or a type of HSM? Explain the relationship between Cryptoki module, slot, and token.
2. Distinguish `slot` from `slotListIndex`. Why can misconfiguring them cause the application to use the wrong partition?
3. How does a session object differ from a token object? Which attribute determines persistence scope?
4. Which aspects do `CKA_PRIVATE`, `CKA_SENSITIVE`, and `CKA_EXTRACTABLE` protect?
5. Why does non-extractable not mean a key cannot be abused for signing?
6. How should `CKA_SIGN` and `CKA_DECRYPT` be designed according to purpose?
7. How do `CKA_ID` and `CKA_LABEL` support linking keys/certificates? Why should a label not serve as a unique identifier?
8. How does `SunPKCS11` map JCA algorithms to PKCS#11 mechanisms?
9. Why must actual mechanisms be checked instead of assuming every JCA algorithm exists in the HSM?
10. What object does `Provider.configure(...)` return on modern JDKs, and why must the exact configured provider name be used?
11. Why is a PKCS11 KeyStore typically loaded with `load(null, pin)`?
12. Why should PINs never be passed on the command line or hardcoded in source?
13. How do you prove a certificate object and a private key object belong to the same key pair?
14. Why must CA signing keys, artifact signing keys, and KEKs be separated?
15. When an HSM runs out of sessions, how should the application handle concurrency and retries?
16. Why can `KeyStore.store()` not be assumed to serve as an HSM backup?
17. During rotation, what determines when the old key object can be destroyed?
18. Does PKCS#11 itself guarantee FIPS validation or complete auditing procedures? Explain.

PKCS#11 provides a standard interface for Java to use tokens and HSMs through providers, but actual protection depends on object attributes, login permissions, mechanisms, provider configuration, and operational procedures. When private keys are generated and kept inside the token, Java only needs to work with key handles and JCA APIs; organizations must still properly manage identity, purpose, sessions, backups, rotation, auditing, and destruction to maintain security throughout the key lifecycle.
