# KeyStore entry

In Java KeyStore, an **entry** is an item stored in the keystore representing a specific type of cryptographic material or credential information. An application accesses an entry via an **alias** (identifier name), while the entry type indicates whether that item holds a private key, a secret key, or a trusted certificate.

Understanding entries properly helps applications select the right APIs, protect the right kind of cryptographic material, and avoid confusing storing a certificate with storing the corresponding private key. This is part of key lifecycle management: generating or importing keys, storing them, granting usage permissions, replacing them during rotation, and removing them when no longer needed.

## 1. Where do entries sit in the KeyStore model?

**KeyStore** is the Java API representing a repository holding keys and certificates. The store may be saved in a file, provided by a cryptographic provider, or mapped to a security device such as an HSM or PKCS#11 token. Thus, a `KeyStore` object in a program is not synonymous with a specific file format.

When working with an entry, distinguish three elements:

- **Alias:** the name the application uses to look up the entry. An alias is neither a key nor a password.
- **Cryptographic material:** the data stored by the entry, such as a private key with a certificate chain, a symmetric key, or a trusted certificate.
- **ProtectionParameter:** information passed to the API so the provider can protect or access the entry—typically a password, though it can also be another mechanism.

Java represents these items using the nested interface **KeyStore.Entry**. The three common entry classes are **PrivateKeyEntry**, **SecretKeyEntry**, and **TrustedCertificateEntry**.

| Entry type | Stored material | Use cases |
|---|---|---|
| **PrivateKeyEntry** | A private key and its corresponding certificate chain | Server identity, mTLS, digital signing |
| **SecretKeyEntry** | A secret key, typically used for symmetric cryptography | Data encryption or decryption |
| **TrustedCertificateEntry** | A certificate configured as a trusted certificate | Truststore, certificate chain verification |

The provider and KeyStore type determine which entry types are supported as well as how they are serialized and protected. Do not assume every format supports every entry type in the exact same way.

## 2. The three main entry types

### 2.1. PrivateKeyEntry

**PrivateKeyEntry** holds a **PrivateKey** object together with a certificate array (**Certificate[]**) forming the key's certificate chain.

The first element in the chain must be the certificate containing the public key corresponding to the private key. Subsequent elements are the certificates of issuing authorities at higher levels. Whether the root certificate is included in the chain depends on the PKI configuration and exchange requirements with the recipient.

For example, an HTTPS server can store its TLS private key along with the server certificate and intermediate certificates in a `PrivateKeyEntry`. When the server performs a TLS handshake, the TLS library uses the private key to prove ownership of the identity and sends the certificate chain to the peer for verification.

Key points to remember:

- A certificate contains a public key and identity information; it does not contain a private key.
- The private key and certificate chain must match. If mismatched, signing operations or TLS handshakes may fail.
- This entry must be protected properly because exposing the private key can allow an attacker to impersonate the identity or decrypt data in certain protocols and configurations.
- Not every provider allows exporting the private key as bytes. For keys residing in an HSM, the `PrivateKey` object may merely be a reference to a non-exportable key.

### 2.2. SecretKeyEntry

**SecretKeyEntry** holds a **SecretKey** object, typically a symmetric key such as AES or HMAC. The same key may be used for encryption and decryption, or for generating and verifying message authentication codes, depending on the algorithm.

For example, a service might store an AES key used to decrypt encrypted data. The application retrieves the entry by alias, then passes the key object to the appropriate cryptographic API.

A secret key does not have a certificate chain like `PrivateKeyEntry`. Whether a provider supports storing this key type depends on the format and provider in use. Verify compatibility on the exact JDK and deployment environment before choosing a format for the system.

### 2.3. TrustedCertificateEntry

**TrustedCertificateEntry** stores a certificate configured as trusted by the application. This entry contains no private key.

A truststore may hold root CA certificates or certificates directly trusted under organizational policy. When verifying a TLS connection, the trust management component can use these certificates as the basis for building and validating certificate chains.

The presence of a certificate in a KeyStore by itself does not prove that the certificate is valid in every context. The application must still enforce chain checks, validity period, key usage, revocation status, and appropriate trust policies.

Never use `TrustedCertificateEntry` to store the certificate accompanying the application's own private key. For an identity with a private key, use `PrivateKeyEntry` to keep the key and certificate chain together in the same entry.

## 3. Aliases identifying entries

An alias is the logical name an application uses to operate on an entry. For example:

- **api-server-tls**
- **partner-root-ca**
- **customer-data-aes-v3**

Aliases should be concise, stable, and reflect intended usage. Never put passwords, keys, access tokens, or sensitive data into an alias. Never use an alias as an authorization mechanism: knowing an alias does not mean the caller is permitted to use the key.

When designing aliases, keep in mind:

- Treat aliases as case-insensitive to avoid collisions when converting between providers or formats.
- Establish consistent naming and versioning conventions across services.
- Check whether an alias already exists before adding an entry. Write operations to an existing alias may replace the old entry.
- Do not rely on alias enumeration order to determine the newest or most important entry.
- Do not treat the creation date returned by **getCreationDate** as sole audit evidence; this information depends on the provider and may be insufficient for audit requirements.

An alias can be checked with **containsAlias**. You can use **entryInstanceOf**, **isKeyEntry**, or **isCertificateEntry** to determine the entry type before retrieving cryptographic material.

## 4. Entry protection and store-wide protection

Java separates the entry-access API from how a provider stores and protects data. Two common protection layers are:

1. **Store protection:** the password passed to **load** or **store** may be used by the provider to check integrity, protect contents, or perform format-specific handling.
2. **Entry protection:** the **ProtectionParameter** passed to **getEntry** or **setEntry** for the provider to protect entry material. The common mechanism is **KeyStore.PasswordProtection**.

These two layers may use the same password or different credentials. Exact behavior depends on the format and provider. Do not assume all KeyStore types share the same private-key encryption, integrity verification, or entry-password handling.

Example of password protection:

~~~java
KeyStore.PasswordProtection protection =
    new KeyStore.PasswordProtection(entryPassword);

try {
    keyStore.setEntry(
        "api-server-tls",
        new KeyStore.PrivateKeyEntry(privateKey, certificateChain),
        protection
    );
} finally {
    try {
        protection.destroy();
    } finally {
        Arrays.fill(entryPassword, '\0');
    }
}
~~~

This example illustrates passing protection parameters when writing an entry and actively destroying the password copy managed by `PasswordProtection`. In production code, handle exceptions during destruction, ensure the password array is owned by the calling snippet, and avoid clearing an array still used by another component.

**ProtectionParameter** is an abstraction. Beyond `PasswordProtection`, a provider or application may use other mechanisms supported by the API. Do not hardcode the assumption that every entry is password-protected.

## 5. Working with entries using the Java API

### 5.1. Creating a KeyStore and adding entries

The example below creates a new PKCS#12 store, adds a private key along with its certificate chain, and writes the store to a file. The snippet assumes the application already has a `PrivateKey`, a valid certificate chain, and passwords obtained from a secure source.

~~~java
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.PrivateKey;
import java.security.cert.Certificate;
import java.util.Arrays;

public class KeyStoreEntryWriter {
    public static void create(
            Path path,
            PrivateKey privateKey,
            Certificate[] certificateChain,
            char[] storePassword,
            char[] entryPassword) throws Exception {

        KeyStore keyStore = KeyStore.getInstance("PKCS12");
        keyStore.load(null, storePassword);

        KeyStore.PasswordProtection protection =
            new KeyStore.PasswordProtection(entryPassword);

        try {
            KeyStore.PrivateKeyEntry entry =
                new KeyStore.PrivateKeyEntry(privateKey, certificateChain);

            keyStore.setEntry("api-server-tls", entry, protection);
        } finally {
            try {
                protection.destroy();
            } finally {
                Arrays.fill(entryPassword, '\0');
            }
        }

        try (OutputStream output = Files.newOutputStream(path)) {
            keyStore.store(output, storePassword);
        }
    }
}
~~~

In the example:

- **getInstance("PKCS12")** explicitly selects the KeyStore type to avoid relying on environment defaults.
- **load(null, storePassword)** initializes a new empty store.
- **PrivateKeyEntry** groups the private key and certificate chain into a single logical entry.
- **setEntry** writes the entry under the alias **api-server-tls** and receives the entry protection parameter.
- **store** writes the store state to disk. The store password is handled by the provider according to PKCS#12 and provider rules.

This is an API illustration example. In deployment, ensure the storage directory has appropriate permissions, the file is not unintentionally overwritten, passwords are not in source code, and the provider in use supports the desired entry type.

A trusted certificate can be added using the dedicated API:

~~~java
keyStore.setCertificateEntry("partner-root-ca", trustedCertificate);
~~~

This API creates an entry holding a trusted certificate. To store a symmetric key, use `SecretKeyEntry` when supported by the provider:

~~~java
KeyStore.SecretKeyEntry entry =
    new KeyStore.SecretKeyEntry(secretKey);

keyStore.setEntry(
    "customer-data-aes-v3",
    entry,
    new KeyStore.PasswordProtection(entryPassword)
);
~~~

### 5.2. Reading and checking entries

To read an existing store, the application loads the data using the appropriate KeyStore type and credentials. Then, the application retrieves the entry by alias and checks its type before use.

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.PrivateKey;
import java.util.Arrays;

public class KeyStoreEntryReader {
    public static PrivateKey readPrivateKey(
            Path path,
            String alias,
            char[] storePassword,
            char[] entryPassword) throws Exception {

        KeyStore keyStore = KeyStore.getInstance("PKCS12");

        try (InputStream input = Files.newInputStream(path)) {
            keyStore.load(input, storePassword);
        }

        if (!keyStore.containsAlias(alias)) {
            throw new IllegalArgumentException("Alias does not exist: " + alias);
        }

        if (!keyStore.entryInstanceOf(
                alias, KeyStore.PrivateKeyEntry.class)) {
            throw new IllegalArgumentException(
                "Entry does not contain a private key: " + alias
            );
        }

        KeyStore.PasswordProtection protection =
            new KeyStore.PasswordProtection(entryPassword);

        try {
            KeyStore.Entry entry = keyStore.getEntry(alias, protection);

            if (!(entry instanceof KeyStore.PrivateKeyEntry)) {
                throw new IllegalStateException(
                    "Entry type does not match expectations"
                );
            }

            KeyStore.PrivateKeyEntry privateKeyEntry =
                (KeyStore.PrivateKeyEntry) entry;

            return privateKeyEntry.getPrivateKey();
        } finally {
            try {
                protection.destroy();
            } finally {
                Arrays.fill(entryPassword, '\0');
            }
        }
    }
}
~~~

**getEntry** returns an object of type **KeyStore.Entry**. After confirming the type, the application can access the appropriate material:

- **PrivateKeyEntry.getPrivateKey()** retrieves the private key.
- **PrivateKeyEntry.getCertificateChain()** retrieves the certificate chain.
- **SecretKeyEntry.getSecretKey()** retrieves the secret key.
- **TrustedCertificateEntry.getTrustedCertificate()** retrieves the trusted certificate.

**getKey(alias, password)** can be used when only the key is needed. However, `getEntry` explicitly exposes the entry type and allows handling certificates associated with a private key. Never call `getKey` and blindly assume the result is always a private key: the result could be a secret key.

When using keys from an HSM or non-exportable provider, do not assume **getEncoded()** will return the key bytes. The value may be `null`, or the key may be represented by a non-exportable object. The application should pass the key object directly to compatible cryptographic APIs.

### 5.3. Listing, replacing, and deleting entries

Common APIs for managing entries:

| API | Purpose |
|---|---|
| **aliases()** | Lists existing aliases |
| **containsAlias(alias)** | Checks whether an alias exists |
| **entryInstanceOf(alias, type)** | Checks whether an entry belongs to the specified class |
| **isKeyEntry(alias)** | Checks whether an alias points to a key entry |
| **isCertificateEntry(alias)** | Checks whether an alias points to a certificate entry |
| **getEntry(alias, protection)** | Retrieves the entry by alias |
| **setEntry(alias, entry, protection)** | Adds or replaces an entry at the alias |
| **deleteEntry(alias)** | Removes the entry from the store |
| **getCertificate(alias)** | Retrieves the certificate attached to the alias, if any |
| **getCertificateChain(alias)** | Retrieves the certificate chain of a key entry |

Exercise particular caution when writing to an existing alias. If an application accidentally reuses an alias, the old entry may be replaced. For keys currently serving transactions, verify usage status and transition plans before replacing.

Deleting an entry only removes the item from the KeyStore operated upon. This does not guarantee all copies of the key have been erased from memory, backups, other servers, or other devices. Similarly, deleting a certificate from a truststore does not mean the CA or issuer has revoked that certificate system-wide.

## 6. Entries in the key management lifecycle

An entry is an essential unit of operation at each phase of key management:

1. **Creation or import:** generate keys in a suitable provider or import keys through a controlled procedure. For private keys, prepare a matching certificate chain.
2. **Aliasing and storage:** choose an alias per convention, pick the entry type matching the purpose, and provide appropriate protection parameters.
3. **Granting usage permissions:** restrict processes, OS accounts, and application components permitted to open the store or ask the provider to use keys. An alias does not replace access control.
4. **Usage:** retrieve the right entry, verify its type, and use the key directly in required cryptographic operations. Minimize exporting keys to byte format or unnecessary copying.
5. **Rotation:** create an entry for the new key version, update the application to use the new key, verify operation, and remove the old entry only once retention policies, old-data decryption, or signature verification have been addressed.
6. **Revocation or removal:** if a certificate is revoked, update certificate status checks and truststores as needed. If a key is no longer permitted for use, block access and execute removal procedures across all locations holding copies.
7. **Backup and recovery:** protect KeyStore backups along with information needed for recovery. Backups containing private or secret keys must have protection equivalent to the active store.

A versioned alias convention like **customer-data-aes-v3** helps applications identify the key in use and supports controlled transitions. However, merely renaming an alias does not create a new key; the system must actually generate or import new key material and update related references.

## 7. Common mistakes and how to prevent them

| Mistake | Consequence | Prevention |
|---|---|---|
| Storing a server certificate as a TrustedCertificateEntry when a private key is needed | The application has no private key to sign or prove identity | Use `PrivateKeyEntry` with the private key and certificate chain |
| Retrieving an entry without checking its type | Wrong cast or using the wrong key type | Use `entryInstanceOf` or check the object's type |
| Assuming every provider supports SecretKeyEntry | Errors when saving or reading symmetric keys in the deployment environment | Verify support on the exact provider and JDK version |
| Reusing an alias without checking | The old entry may be unexpectedly overwritten | Check existence, manage versioning, and control write operations |
| Writing passwords in source code or logs | Anyone with code/log read access can access the store or entry | Obtain secrets from a secret manager or suitable provisioning mechanism; never log |
| Assuming deleting an entry destroyed all key copies | The key may still exist in backups or other systems | Execute disposal procedures across the entire storage and usage scope |
| Assuming certificates in a truststore are always valid | May bypass expiration, revocation, or validation policies | Perform complete certificate checks and trust policies |

## 8. Secure design principles

- Explicitly choose the KeyStore type and provider in deployment configurations. Do not let behavior implicitly depend on the JDK default type.
- Use `PrivateKeyEntry` for identities with private keys, `SecretKeyEntry` for secret keys, and `TrustedCertificateEntry` for certificates configured as trusted.
- Separate responsibilities for store administration, granting key usage permissions, and operating applications. Someone who can read a file should not necessarily be permitted to use every key inside it.
- Protect passwords and PINs with a secret management mechanism. Never store them next to the KeyStore file in a way where a file leak simultaneously exposes the unlocking credentials.
- Restrict read and write permissions on KeyStore files, protect storage paths, and control backup access permissions.
- For high-value keys, consider providers connecting to an HSM or security device to keep keys inside a protected boundary and restrict key exportability.
- Record entry creation, replacement, reading, or deletion events in an appropriate audit system. Logs should contain only alias, operation identifier, timestamp, and necessary outcome; never log key material or passwords.
- Test recovery and rotation workflows. Successfully saving an entry does not prove the application can recover and use the key after an incident.

When designing internal application APIs, encapsulate entry retrieval in a component responsible for checking aliases, entry types, access permissions, and error handling. Business components should only receive the key objects needed for cryptographic operations, avoiding opening stores and managing passwords in multiple places.
