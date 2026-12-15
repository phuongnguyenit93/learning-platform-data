# Key Store

A **key store** is a repository or management interface used to store, look up, and provide usage access to cryptographic objects such as private keys, secret keys, certificates, and certificate chains. Applications access a key store via an alias, key identifier, or platform API instead of manually managing raw key bytes everywhere.

In cryptographic key management, a key store is part of the key lifecycle: generating or importing keys, storing them, granting usage permissions, distributing certificates, backing up, rotating, revoking, and destroying keys. A key store can be a PKCS#12 file, an operating system certificate store, Java KeyStore, Android Keystore, an HSM device, or a cloud KMS service. Thus, the term "key store" describes the role of storing and accessing keys; it does not necessarily refer to a single specific file format.

This lesson falls under **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, connecting key stores to symmetric cryptography, asymmetric cryptography, digital signatures, certificates/PKI, KMS/HSM, envelope encryption, access control, and auditing.

## 1. What Problem Does a Key Store Solve?

An application needs keys to encrypt, decrypt, sign, or verify. If each component independently stores keys in source code, configuration files, or separate directories, the organization struggles to control who may use a key, which key is active, whether a key has expired, and how to revoke or replace keys during an incident.

A key store provides a structured management point:

- Stores keys and certificates under clear identifiers.
- Separates key usage from direct reading of key material.
- Supports access control by application, user, role, or device.
- Associates private keys with corresponding certificates and certificate chains.
- Allows applications to select the right key or version via alias/key ID.
- Supports backup, restore, rotation, and auditing according to platform capabilities.

For example, an HTTPS server needs a private key to sign messages during a TLS handshake and a certificate to provide identity. The application can load the certificate from the key store while the private key is invoked through a provider. With an HSM-backed key store, the private key may never leave the device; the application only asks the HSM to perform the signing operation.

## 2. What Types of Entries Does a Key Store Hold?

A key store can contain multiple object types. In the Java KeyStore API, common entry types are:

| Entry Type | Contents | Purpose |
|---|---|---|
| PrivateKeyEntry | Private key and certificate chain attached to the corresponding public key | TLS server/client authentication, digital signing, and tasks requiring a private key. |
| SecretKeyEntry | Symmetric keys such as AES or HMAC keys | Encryption, decryption, MACs, or data protection. |
| TrustedCertificateEntry | Public certificate configured as trusted | Stores trust anchors or certificates for verification. |

Not every platform has the exact same entry types or representations. An HSM/KMS may store key objects, certificate objects, policies, and metadata separately. Some platforms store only a handle/alias on the application side, while actual key material resides inside a remote device or service.

Certificates typically contain public keys and public metadata. Private keys and secret keys are secrets requiring protection. During inventory, classify each entry to apply appropriate access permissions, backup policies, and retention periods.

## 3. How Does a Key Store Differ from a Trust Store?

These two concepts are often mentioned together in TLS but serve different roles:

- A **key store** typically holds the application's or subject's own private keys, along with its certificates and chains.
- A **trust store** holds trust anchors or certificates that the application uses to verify peers.

For example, when a Java service acts as a TLS server, it needs its own private key and certificate from its key store. When that service connects to another HTTPS API, it needs a trust store to verify the partner API's certificate.

| Scenario | Key Store | Trust Store |
|---|---|---|
| Server providing TLS identity | Server's private key and certificate | May not be needed if not authenticating client certificates. |
| Client authenticating server | Client private key may not be needed if not using mutual TLS | Root/intermediate trust anchors to verify the server. |
| Mutual TLS | Client/server's respective private key and certificate | Trust anchors to verify the other party's certificate. |
| Verifying document signatures | Private key if new documents need to be signed | Trusted certificates/public keys to verify the signer. |

A file can be configured as a key store or a trust store depending on how the application uses it; the filename does not dictate its role. Do not put the application's private key into the trust store just because that is where certificates are kept.

~~~mermaid
flowchart TD
    A["TLS Application"] --> B["Application's own key store"]
    B --> C["Private key + certificate"]
    A --> D["Trust store"]
    D --> E["Trust anchors / CA certificates"]
    C --> F["Proves control of private key"]
    E --> G["Verifies peer's certificate"]
~~~

## 4. Is a Key Store a File Format or a Service?

Key stores can be implemented across multiple layers:

| Deployment Model | Examples | Characteristics |
|---|---|---|
| File-based key store | PKCS#12, JKS | Easy to deploy and move; security relies on file encryption, passwords, filesystem permissions, and backup handling. |
| OS certificate/key store | Windows Certificate Store, Apple Keychain | Integrates user/machine identities, OS permissions, and hardware backing. |
| Application/platform keystore | Java KeyStore, Android Keystore | Provides standard or platform APIs for applications to access key entries. |
| Hardware-backed key store | HSM, TPM, or Secure Enclave | Can generate and use keys inside hardware boundaries, restricting key material export. |
| Managed key service | Cloud KMS or enterprise key management service | Manages key objects, versions, policies, audits, and cryptographic operations via API. |

A key store API can serve as an abstraction layer over multiple backends. For example, Java KeyStore can read PKCS#12 files, yet also supports providers integrated with HSMs or cryptographic devices. Therefore, seeing an application use the KeyStore API does not necessarily mean the private key is stored in a file.

When designing a system, explicitly identify the actual backend, where key material resides, which operations can be performed, whether keys are exportable, and who administers that backend.

## 5. Common Key Store Formats

### PKCS#12

PKCS#12 is a standard container format commonly used to bundle a certificate, private key, and certificate chain. Files typically carry `.p12` or `.pfx` extensions. The container can be protected with a password and encryption/integrity mechanisms.

PKCS#12 is convenient for TLS deployment and exchanging certificates alongside private keys, but a file containing a private key must be treated as a secret asset. If an attacker obtains both the file and the password, the key can be exposed. Do not place the file and its password in the same directory or in the same backup system with equivalent access permissions.

### JKS

JKS (Java KeyStore) is a legacy Java format. It was historically common in Java applications for storing private keys, secret keys, and trusted certificates. For new applications, PKCS#12 is generally a more cross-platform compatible choice. Check Java versions and providers when migrating formats.

### JCEKS and Other Formats

JCEKS was historically used to store secret keys in the Java ecosystem. It is a legacy format; it should not be chosen for new designs when modern supported formats/providers exist. Some platforms have proprietary formats, such as Android Keystore or key stores managed by HSM vendors.

| Format/Type | Commonly Used For | Notes |
|---|---|---|
| PKCS#12 | Private keys, certificates, and chains | Widely supported; can carry private keys outside if exportable. |
| JKS | Legacy Java apps, trusted certificates, and key entries | Evaluate when migrating legacy systems. |
| JCEKS | Secret keys in legacy Java apps | Check compatibility and cryptographic policy before continuing use. |
| OS/Hardware store | Keys tied to user, device, or hardware | Permissions and features depend on OS/device. |
| KMS/HSM object store | Centrally managed keys | Typically accessed via API/provider, without necessarily having a key store file. |

Format and provider are two separate concepts. A PKCS#12 file describes how data is packaged; the provider determines how Java or the application reads and interacts with that content.

## 6. Alias, Key ID, and Metadata

Applications need a stable identifier to locate the right entry. In Java KeyStore, the identifier is typically an **alias**. In KMS/HSM, systems may use a key ID, URI, object handle, or resource name.

Metadata should help identify:

- Key owner and applications permitted to use the key.
- Purpose: TLS, digital signing, data encryption, HMAC, or verification.
- Algorithm, key length/curve, and exportability attribute.
- Version, creation timestamp, activation, expiration, and status.
- Certificate fingerprint, serial number, issuer, and chain if applicable.
- Backend location, environment, tenant, and access policy.
- Relationships between KEKs, DEKs, and protected data.

An alias is not proof of identity or integrity. Two different key stores can use the same alias for completely different keys. Do not use an alias as a unique identifier across environments; pair it with the appropriate key store/provider, key ID, or fingerprint.

For encrypted data, store the exact key ID and version alongside the ciphertext or wrapped DEK. If an alias points to a new version after rotation, older data must still have a way to locate the old version for decryption.

## 7. What Does a Key Store Password Protect?

File-based key stores often use a password to open the container or protect entries. The password may participate in encryption key derivation and integrity checking. However, a password does not replace comprehensive protections:

- Anyone with file read permissions can copy the file to attempt offline attacks.
- Weak or exposed passwords negate the protection.
- If the file and password are stored in the same place, an attacker can take both.
- If the application process is compromised while the key store is open, keys can be abused via API or extracted depending on the provider.
- Passwords in command lines, environment dumps, logs, or source code can leak.

Some formats/providers have both a store-level password and an entry-level password. Do not assume the two passwords are always independent or that every format supports identical semantics. Check provider documentation and use explicit configuration.

For critical keys, consider HSM/KMS to restrict usage rights and disallow private key export. If a file key store must be used, protect the file with strict filesystem permissions, device encryption, secret management, controlled backups, and access monitoring.

## 8. Hardware-Backed and Non-Exportable Keys

A key store may simply store key material in a file, or it may interface with hardware protecting the keys. HSMs, TPMs, Secure Enclaves, and Android Keystore can support generating/keeping keys in an isolated boundary.

With a **non-exportable** key, the application cannot obtain plaintext private key bytes. Instead, the application sends a request to sign, decrypt, or perform permitted operations to the provider; the provider executes the operation inside the device and returns the result.

Advantages:

- Reduces the chance of private keys being copied out of the protection boundary.
- Can bind operations to policies, devices, users, or authentication states.
- Can provide auditing and multi-person controls for sensitive operations.
- Supports separating device administration permissions from key usage permissions.

Limitations to account for:

- Keys may be tied to a specific device, security domain, or provider.
- Backup/restore may require compatible HSMs and administrative quorum.
- Applications must handle latency, network errors, quotas, and device outages.
- One cannot assume a non-exportable key can be migrated to another backend.
- An API returning a key handle does not mean key material was exported.

Do not equate non-exportable with absolute security. If an application is compromised, an attacker can still invoke signing or decryption APIs if the application's identity is authorized. Therefore, both key usage permissions and export permissions must be restricted.

## 9. Key Stores in Java

Java provides the KeyStore API to interact with provider-supported key store types. Common operations include:

- Creating or obtaining a KeyStore instance by type/provider.
- Loading a store from an InputStream or initializing an empty store.
- Reading aliases and entry types.
- Retrieving certificates, certificate chains, or key entries when permitted.
- Adding trusted certificates or storing key entries per policy.
- Writing the store to an OutputStream when supported by the backend.

For PKCS#12 files, explicitly specify the store type rather than relying on runtime defaults. The example below illustrates loading a file and retrieving a private key and certificate by alias. Passwords are supplied from an application-managed secret source; the example does not hardcode passwords in source code.

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.Key;
import java.security.KeyStore;
import java.security.PrivateKey;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import java.util.Arrays;

public final class KeyStoreReader {
    public static void inspectEntry(
            Path storePath,
            String alias,
            char[] storePassword,
            char[] entryPassword) throws Exception {

        try {
            KeyStore keyStore = KeyStore.getInstance("PKCS12");

            try (InputStream input = Files.newInputStream(storePath)) {
                keyStore.load(input, storePassword);
            }

            if (!keyStore.containsAlias(alias)) {
                throw new IllegalArgumentException("Unknown key alias");
            }

            if (!keyStore.isKeyEntry(alias)) {
                throw new IllegalStateException("Alias is not a key entry");
            }

            Key key = keyStore.getKey(alias, entryPassword);
            if (!(key instanceof PrivateKey)) {
                throw new IllegalStateException("Entry is not a private key");
            }

            Certificate certificate = keyStore.getCertificate(alias);
            if (!(certificate instanceof X509Certificate x509)) {
                throw new IllegalStateException("Missing X.509 certificate");
            }

            Certificate[] chain = keyStore.getCertificateChain(alias);
            System.out.println("Key algorithm: " + key.getAlgorithm());
            System.out.println("Certificate subject: "
                    + x509.getSubjectX500Principal());
            System.out.println("Certificate chain length: "
                    + (chain == null ? 0 : chain.length));

            // Do not call key.getEncoded() or print private-key material.
        } finally {
            Arrays.fill(storePassword, '\0');
            Arrays.fill(entryPassword, '\0');
        }
    }
}
~~~

This is an entry-reading example to demonstrate the API. In a real application, handle exceptions, password sources, file permissions, auditing, and object lifecycles appropriately. Clearing char array contents after use reduces how long passwords remain in application-managed arrays, though it does not guarantee all copies inside the JVM/provider vanish. Some providers may make internal copies.

Do not call getEncoded() to obtain private key bytes solely for inspection. With an HSM provider, the key object may be a non-exportable handle; the application should use the key object through supported signing or cryptographic APIs.

## 10. Using Key Stores in Java TLS

Java typically combines KeyStore, KeyManagerFactory, TrustManagerFactory, and SSLContext to set up TLS:

- KeyStore holds the application's private key and certificate when it must prove identity.
- KeyManagerFactory creates key managers so TLS selects the appropriate certificate/private key.
- TrustStore is loaded into TrustManagerFactory to verify the peer's certificate.
- SSLContext combines key managers and trust managers to create TLS connections.

Logical configuration example:

~~~java
KeyStore identityStore = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(identityPath)) {
    identityStore.load(in, identityPassword);
}

KeyManagerFactory keyManagers = KeyManagerFactory.getInstance(
        KeyManagerFactory.getDefaultAlgorithm());
keyManagers.init(identityStore, identityEntryPassword);

KeyStore trustStore = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(trustPath)) {
    trustStore.load(in, trustPassword);
}

TrustManagerFactory trustManagers = TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm());
trustManagers.init(trustStore);

SSLContext context = SSLContext.getInstance("TLS");
context.init(
        keyManagers.getKeyManagers(),
        trustManagers.getTrustManagers(),
        null);
~~~

This snippet only shows the relationship between components; applications must manage password lifecycles, select appropriate protocol/cipher policies, enforce hostname verification, and handle certificate status as required. Do not disable hostname verification or install a trust-all TrustManager to make a connection "work."

## 11. Access Permissions and Separation of Duties

A key store must protect both file read access and permission to perform cryptographic operations. A sound policy distinguishes:

| Permission | Capability | How to Control |
|---|---|---|
| List/Discover | List aliases, key IDs, or metadata | Grant only to necessary inventory tools. |
| Read certificate/public key | Read public data | Can be granted more broadly, but requires integrity and provenance checks. |
| Use key | Sign, decrypt, unwrap, or encrypt | Restrict by workload, purpose, tenant, and resource. |
| Export key | Export key material | Disabled by default; enabled only under specially approved procedures. |
| Create/import | Create or import keys | Restrict by key owner and provisioning workflow. |
| Rotate/Disable/Revoke | Change status or version | Separate operational permissions from routine usage permissions. |
| Delete/Destroy | Destroy key object or key material | Require independent approval, dual control/quorum, and audit. |
| Administer store | Change config, provider, policy, or permissions | Not granted by default to runtime applications. |

An application normally needs only narrow key-usage permissions. It does not need permissions to export, delete, or change key store policies. Infrastructure administrators do not necessarily need permission to use a private key to sign documents or decrypt business data.

In multi-tenant environments, policies must bind keys to tenant, purpose, application, and resource. Do not rely on client-supplied aliases without verifying access permissions.

## 12. Key Stores and KMS/HSM

Key stores typically provide key storage and lookup; KMS/HSM adds lifecycle management, policies, and execution of cryptographic operations within a controlled environment.

| Component | Primary Role |
|---|---|
| Key store file | Stores entries in a container/file, usually opened by the application or OS. |
| KMS | Manages key objects, versions, policies, audits, and cryptographic operation APIs. |
| HSM | Hardware device or service protecting key material and performing cryptographic operations inside a security domain. |
| Key store provider | Adapter bridging application APIs to files, OS stores, HSMs, or KMS. |

Some KMS offerings use HSMs as the root protection layer for keys. Some HSMs offer providers for applications to use via the Java Cryptography Architecture (JCA/JCE). However, compatibility, algorithms, exportability, backups, and individual operation semantics depend on the vendor.

When selecting a solution, verify:

- Where keys are generated and whether key material ever leaves the backend.
- Whether the provider supports the algorithms and operations the application requires.
- Whether permissions are evaluated via IAM, device policy, or both.
- Whether versioning, rotation, disable, revoke, and destroy are supported.
- Which compatible device, security domain, or quorum backup/restore requires.
- Whether audit logs capture identity, key ID, operation, and outcome.
- How the system behaves when the backend disconnects or exceeds quota.

## 13. Key Stores in Envelope Encryption

With envelope encryption, data is typically encrypted using a Data Encryption Key (DEK), while the DEK is wrapped by a Key Encryption Key (KEK). The key store or KMS holds the KEK and provides wrap/unwrap operations.

~~~mermaid
flowchart TD
    A["Application requests encryption"] --> B["Generate or obtain DEK"]
    B --> C["Encrypt data with DEK"]
    B --> D["Request key store/KMS to wrap DEK"]
    D --> E["KEK in key store"]
    C --> F["Ciphertext"]
    D --> G["Wrapped DEK + key ID/version"]
    F --> H["Store data and metadata"]
    G --> H
~~~

The application stores the ciphertext along with the wrapped DEK and necessary metadata. When reading, the application uses the exact key ID/version to unwrap the DEK and then decrypt the ciphertext.

The key store must support explicit version identifiers. If only a generic alias is stored and the alias is repointed to a new KEK, the application must still know the old KEK version to unwrap previously wrapped DEKs. Rotating a KEK does not mean the old version can be deleted immediately.

Do not store plaintext DEKs in a key store merely for convenience if the DEK can be kept in memory for a limited duration and wrapped with a KEK. Conversely, if DEKs are kept in a key store, apply corresponding access permissions, backups, and retention policies.

## 14. Loading a Key Store Safely

The key store loading workflow must ensure the right file, right format, right password, and right provenance:

1. Specify the store/provider type explicitly, such as PKCS#12 or an HSM provider.
2. Retrieve the file from a trusted location with least-privilege filesystem permissions.
3. Obtain passwords or credentials from an appropriate secret manager/identity provider.
4. Verify file and certificate metadata if required by the workflow.
5. Load the store, checking alias, entry type, certificate chain, and validity.
6. Provide the key object only to components that need to use it.
7. Log access activity for audit without logging passwords or key material.
8. Close streams and release resources; limit how long credentials remain in memory.

If a key store file is replaced with a forged file, the application could use an attacker's private key. Therefore, control artifact integrity, directory write permissions, distribution sources, and deployment pipelines. File hashes are only useful when obtained from a trusted channel.

## 15. Backing Up and Restoring Key Stores

Key store backups can contain private keys and secret keys, so they must be classified according to the sensitivity of the entries inside. A compromised key store backup alongside its password can be equivalent to compromising the private key.

Before backing up:

- Determine which entries are allowed to be backed up and which must not be exported.
- Encrypt backups using an approved mechanism and an independent protection key.
- Retain metadata, aliases, key IDs/versions, and certificate chains needed for recovery.
- Separate permissions for creating backups, reading backups, and restoring.
- Store copies in separate fault domains when DR requirements dictate.
- Do not store passwords next to backup files or in the same log/ticket.

When restoring:

1. Verify backup provenance, integrity, and version.
2. Verify approver and restore permissions.
3. Restore into the right type of key store/provider and security domain.
4. Check aliases, key IDs/versions, certificate chains, and policies.
5. Test cryptographic operations using test data.
6. Check audit logs and update inventory.

With non-exportable HSM/KMS keys, you cannot assume a file store can simply be copied to another device. Use the platform's official backup/clone/replication mechanisms and verify compatibility conditions before putting them into production.

## 16. Rotating and Updating Key Stores

When a key expires or needs replacement, the rotation workflow may create a new entry or key version, update the certificate, and transition the application to the new key.

Typical steps include:

1. Generate a new key according to approved policy and purpose.
2. Create a CSR and request a new certificate if the key is used for PKI.
3. Add the new entry to the key store or create a new key object in KMS/HSM.
4. Update the application to use the new alias/version for new operations.
5. Retain access to the old key for dependent data or signatures if needed.
6. Rewrap or re-encrypt data according to plan.
7. Revoke the old certificate or retire the key per policy.
8. Delete/destroy old copies after confirming no dependencies remain.

Do not overwrite an active entry with a different key without a migration plan. If multiple instances update non-simultaneously, the system might sign with two different keys or fail to decrypt recently written data. Use explicit versioning and a rollout/rollback strategy.

## 17. Revoking Certificates and Destroying Key Store Entries

Revoking a certificate and deleting an entry from a key store are two distinct actions:

- Revoking a certificate changes the trust status published by the CA via CRL/OCSP.
- Deleting an alias may only remove a reference or entry from a specific key store.
- Destroying key material requires eliminating key material according to backend semantics and handling all copies.

Deleting an alias does not ensure the private key vanishes from backup files, snapshots, HSM backup blobs, or another key store. Conversely, deleting a certificate from a trust store does not automatically delete the corresponding private key in the subject's key store.

When a private key is compromised, isolate usage permissions, revoke the certificate, generate a new key pair, update dependent systems, and handle old key copies according to incident/key destruction procedures. If you only delete the entry from one file while an old backup remains restorable, the exposed key could return to active use.

## 18. Managing Multiple Environments and Multi-Tenancy

Do not share a single key store and set of credentials across development, staging, and production. Separating environments reduces the risk that a single compromised account or file affects the entire system.

For multi-tenant architectures:

- Use separate keys per tenant or within an approved sharing scope.
- Bind operations to tenant ID and resource context.
- Enforce permissions on the backend; do not trust arbitrary aliases or key IDs sent by clients.
- Separate export, decrypt, sign, and admin policies by tenant.
- Audit workload identity, tenant, key version, and operation.
- Verify backups/restores do not mix keys across tenants.

If sharing a KEK to wrap DEKs across multiple tenants, maintain a clear threat model and policy. Sharing reduces key count but increases the blast radius if the KEK or access permissions are compromised.

## 19. Monitoring and Auditing

A key store must generate sufficient trails to answer who accessed it, which entry was used, and what action occurred. Depending on the backend, audit events may include:

- User or workload identity.
- Key store/provider, alias or key ID, and version.
- Operation: list, read certificate, sign, decrypt, wrap, unwrap, import, export, rotate, disable, or destroy.
- Timestamp, access source, request ID, and result.
- Policy/approval associated with sensitive operations.

Do not log passwords, private key bytes, plaintext DEKs, or secrets. Logs must be tamper-protected, access-controlled, and retained per policy.

Useful operational metrics:

| Metric | Meaning |
|---|---|
| Key store load failures | Detects wrong passwords, corrupted files, provider errors, or bad filesystem permissions. |
| Key operation errors/latency | Tracks sign/decrypt/wrap/unwrap and backend incidents. |
| Certificate expiry horizon | Alerts on certificates nearing expiration. |
| Unauthorized access attempts | Detects access to aliases or operations outside policy. |
| Key inventory coverage | Percentage of entries with clear owner, purpose, version, and status. |
| Backup/restore drill results | Measures actual recoverability of the key store. |

## 20. Common Mistakes

- Storing key store passwords in source code or committed configuration files.
- Placing the key store file and its password side by side with the same access permissions.
- Treating PKCS#12/JKS as completely secure merely because it has a password.
- Sharing key stores across multiple environments or tenants without isolation.
- Granting private key export permission to an application that only needs to sign or decrypt.
- Confusing a key store with a trust store and installing trust-all certificate validation.
- Using an alias as a unique identifier without managing provider and version.
- Overwriting an active entry during rotation, leaving the application unable to decrypt old data.
- Deleting an alias while ignoring backups, snapshots, replicas, and HSM backup blobs.
- Assuming non-exportable keys cannot be abused via APIs.
- Not testing restores or failing to verify certificate chains after restore.
- Failing to distinguish certificate revocation, key disabling, and key material destruction.
- Not auditing sign, decrypt, export, and policy-change operations.

## 21. Example: Key Store for a Java HTTPS Service

A Java service serves HTTPS and calls another internal API:

1. The platform team generates the service's private key in an HSM or a protected PKCS#12 file.
2. The CA issues a certificate with a SAN matching the service name.
3. The service's key store contains the private key and certificate chain.
4. The trust store contains the CA certificate permitted to verify the internal API.
5. Java KeyManagerFactory retrieves the server identity from the key store.
6. TrustManagerFactory verifies the partner API's certificate.
7. IAM and filesystem policies allow only the service identity to read or use the key store.
8. Audits record key usage and alert when the certificate nears expiration.
9. During rotation, the service deploys the new certificate/key version in a controlled rollout; the old key is retained only while data or connections still depend on it.

If the private key is held in an HSM, the service's configuration file might contain only the provider reference and alias. Backing up configuration does not equate to backing up key material; the DR plan must cover HSM/KMS recovery procedures.

## 22. Key Store Design and Operations Checklist

Before placing a key store into use, verify:

- [ ] Backend type is defined: file, OS store, Java provider, HSM, or KMS.
- [ ] Private keys, secret keys, certificates, and trusted certificates are classified.
- [ ] Key store and trust store are separated by application role.
- [ ] A compatible and still-supported format/provider is chosen.
- [ ] Alias/key ID/version and owner are defined for each entry.
- [ ] Algorithm, purpose, exportability, and validity period are defined.
- [ ] Passwords/credentials are retrieved from a proper source and not hardcoded.
- [ ] File permissions, IAM, MFA, and administrative privileges are restricted.
- [ ] Applications have permission only to perform necessary operations.
- [ ] Critical private keys are protected by HSM/KMS where appropriate.
- [ ] Key material is not logged or exported without authorization.
- [ ] Backup/restore has fault domains, approvals, and testing.
- [ ] Plans exist for rotation, revocation, disabling, and destruction.
- [ ] Inventory, audit logs, alerting, and accountable owners are in place.
- [ ] DR capabilities have been tested against the actual provider/backend.

A key store is a critical control point between applications and cryptographic material. A sound design must specify where keys reside, who may use them, what applications are permitted to do, how to recover during incidents, and how to decommission keys at end-of-life. When key stores are managed alongside certificates, KMS/HSM, access controls, and auditing, an organization can sustain cryptographic identities and protect data throughout the key lifecycle.
