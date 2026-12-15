# Key Protection at Rest

## 1. Why Is Key Protection at Rest the Foundation of Key Management?

**Key protection at rest** is the set of **technical, cryptographic, and organizational** measures designed to prevent secret key material from being read, copied, modified, substituted, used without authorization, or rendered unrecoverable during its lifetime on a device, key management system, backup, or other storage medium.

A strong algorithm such as **AES-256-GCM, Ed25519, or RSA-PSS** can still lose its value if a **DEK, KEK, or private key** is written into Git, a plaintext configuration file, logs, snapshots, or a storage area readable by multiple parties. An attacker does not need to break the algorithm if they can obtain the key itself.

For example, an invoicing system encrypts each record with AES-GCM and wraps the DEK under a KEK. If the KEK is stored as Base64 in a configuration file, anyone who can read that file may gain the ability to unwrap every associated DEK. **Base64 is encoding, not encryption.** Conversely, storing the KEK in a KMS/HSM reduces the exposure surface of key material, but if a service account has overly broad `Decrypt`/`Unwrap` permissions, an adversary who compromises the service can still abuse the **capability to use** the key.

This lesson belongs to the **Key storage** chapter of the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module. The module covers the key lifecycle from **generation, provisioning, storage, usage, and rotation to revocation and destruction**, combining symmetric cryptography, asymmetric cryptography, digital signatures, **KMS/HSM**, envelope encryption, IAM, and auditing. Secure key storage cannot be separated from those phases: from key generation time, you must decide **where it is allowed to be stored, whether it can be exported, who may use it, how it is backed up, and to what scope it can be destroyed**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **data encryption at rest** from **key material protection at rest**, and identify where key-dependency cycles form.
2. Explain **key custody, trust boundary, root of trust, key hierarchy, and non-exportability**.
3. Compare **KMS, HSM, secret manager, encrypted keystore, OS key store, and file and disk encryption** according to a threat model.
4. Design **DEK–KEK envelope encryption**, key wrapping, key separation, and key version management.
5. Protect **symmetric keys, private signing keys, HMAC keys, private decapsulation keys, and root keys** according to their differing requirements.
6. Apply **IAM/least privilege, dual control, tenant isolation, key inventory, auditing, and monitoring**.
7. Use a **Java 17 PKCS12 keystore** example to demonstrate password-protected storage and retrieval of an AES key, while understanding the limits of a keystore compared to a KMS/HSM.
8. Plan **backup/restore, rotation, revocation, destruction, and key compromise response**.
9. Execute a production checklist and testing matrix.

## 2. What Threats Must Keys Be Protected Against?

"The key is encrypted on disk" is not yet a complete conclusion. You need to examine **who can obtain the key's ciphertext, who can unlock it, who can invoke cryptographic operations, and how recovery works**.

| Threat | Concrete Example | Controls to Consider |
| --- | --- | --- |
| **Reading key material** | `private.pem` file, raw DEK in database, exposed keystore password | Key wrapping/encrypted keystore, KMS/HSM, file ACLs, non-exportability |
| **Abuse of key usage permissions** | Compromised service account calling KMS `Decrypt` or HSM `Sign` | Least-privilege IAM, identity isolation, data authorization, auditing |
| **Key modification/substitution** | Replacing a public key, key ID, metadata, or wrapped DEK | Integrity/authenticity, trusted registry, version binding, AEAD/AAD |
| **Operational leakage** | Secrets in CI/CD logs, crash dumps, telemetry, backups | Secret hygiene, memory dump controls, redaction, scanning |
| **Provider/insider exposure** | Admin with overly broad privileges on HSM/KMS or secret store | Dual control, split knowledge, privileged access controls, auditing |
| **Loss of key material** | Destroying a KEK while backups still hold old wrapped DEKs | Backup/restore strategy, version retention, pre-destruction checks |
| **Availability disruption** | Accidentally revoked IAM grant, KMS regional service outage | HA/DR, key availability, controlled break-glass access |
| **Uncontrolled cloning/snapshots** | VM image containing a local keystore, raw key in a memory snapshot | Never bake secrets into images, manage snapshots/copies |
| **Incorrect encryption or missing context** | GCM nonce reuse, wrapping without tenant binding | Approved AEAD/wrapping suite, nonce policy, AAD/context |
| **False deletion** | Deleting an alias while material or exported copies remain | Provider destruction evidence, copy inventory, media sanitization |

### 2.1. Three Security Properties That Must Be Evaluated Together

- **Confidentiality:** only authorized principals can access key material or cryptographic capabilities.
- **Integrity/authenticity:** keys, metadata, and public-key mappings cannot be modified without authorization; the system does not silently use a forged key.
- **Availability/recoverability:** retained data must still have an appropriate decrypt/verify path; the system does not lose recoverability after rotation, disaster, or an accidental destroy operation.

If you increase security by deleting all key backups while the organization still must restore archives, you may partially achieve confidentiality but **violate availability**. Conversely, keeping dozens of plaintext KEK copies "to be sure we can restore" creates confidentiality risks. Policy must balance these properties according to data classification and retention obligations.

### 2.2. Distinguishing Key Material from Key Usage Capability

A KMS/HSM can keep a private key **non-exportable**, meaning the application cannot retrieve raw bytes directly through supported APIs. However, an application with `Sign` permission can still ask the module to generate signatures.

Therefore, there are two fronts:

1. **Preventing secret export:** protecting key bytes as well as key backups/replicas.
2. **Preventing capability abuse:** restricting **Encrypt, Decrypt, Wrap, Unwrap, Sign, GenerateMac, and Decapsulate**, and controlling the data/context a caller is authorized to process.

**Do not claim "the key cannot be abused" solely because it is non-exportable.**

## 3. How Does Key Storage Fit into the Key Lifecycle?

Key storage is a phase, yet it is also a **cross-cutting property** of the lifecycle.

```mermaid
flowchart TD
    A["Generate key: CSPRNG / KMS / HSM"] --> B["Register: key ID/version, owner, purpose"]
    B --> C["Protect at rest: KMS/HSM/keystore/wrapping"]
    C --> D["Provision access: IAM + service identity"]
    D --> E["Use: encrypt, decrypt, sign, MAC, KEM"]
    E --> F["Rotate / rewrap / re-encrypt"]
    F --> G["Retire: no new use, historical use may remain"]
    G --> H["Destruction preflight: data + backup + retention"]
    H --> I["Destroy material with confirmation"]
    C -.-> J["Backups / DR / encrypted replicas"]
    J -.-> H
    E -.-> K["Audit + inventory + anomaly monitoring"]
    K -.-> H
```

Decisions to answer at key generation time:

- **What purpose** does the key serve: DEK, KEK, HMAC, signing, KEM, or root CA?
- **Where** is the key generated: application CSPRNG, KMS, HSM, or BYOK?
- Is the key **exportable**, or used only via a handle/API?
- How long is the **cryptoperiod**? Which versions remain allowed for new use, and which only serve legacy data?
- Which **consumers, tenants, data, and backups** depend on the material?
- Can it be **irreversibly destroyed** once retention expires?

If this metadata is never created, a few years later the organization may not know what data a key on a filesystem still protects or who has the authority to delete it.

## 4. Data Encryption at Rest Differs from Key Protection at Rest

An encrypted database file on disk usually must be decrypted while the service is running. Once the machine has booted and the volume is mounted, someone with read permissions at the appropriate application/OS layer **can access data decrypted by the operating system**, depending on the protection model.

| Layer | Primary Protection | Does Not Automatically Protect Against |
| --- | --- | --- |
| **Full-disk/volume encryption** | Removed drives, lost devices, block-level snapshots without access keys | Processes with file read permissions after the volume is mounted; holders of the unlock capability |
| **Database transparent encryption (TDE)** | Storage files, certain backups depending on DB mechanism | Legitimate but unauthorized DB queries, accounts permitted to read plaintext |
| **Application-level AEAD** | Field/record/object ciphertext even inside the database | Compromised service or key-using API authorized to decrypt |
| **Encrypted keystore** | Key material file encrypted and/or integrity-protected per provider | Exposed password, admin with read/open permissions on the store, key loaded into memory |
| **KMS/HSM key storage** | Master/private key material inside a managed boundary, with controlled key operations | Principal with overly broad Decrypt/Sign permissions; plaintext exposed by the service itself |
| **True end-to-end encryption** | Can restrict the server/provider from viewing plaintext depending on the protocol | Compromised user endpoint/keys or insecure recovery mechanisms |

**These layers complement one another; they do not replace one another.** If a raw KEK is stored in a TDE-protected database, a database admin with permission to query the secrets table may still read the raw KEK. You must **separate data access permissions from key material permissions**, typically via a KMS/HSM or a separately administered keystore.

### 4.1. The "Key to the Box Holding the Keys" Problem

If a raw DEK is encrypted with a KEK, the next question is **where is the KEK stored?** If the KEK is in turn encrypted with another key, that forms a **key hierarchy**. The chain must terminate at an independently protected **root of trust**, such as an HSM/KMS root key, an approved hardware mechanism, or a password/credential protected by appropriate procedures.

```mermaid
flowchart TB
    R["Root of trust: KMS/HSM/approved secret custody"] --> K["KEK or wrapping key"]
    K --> W1["Wrapped DEK A"]
    K --> W2["Wrapped DEK B"]
    W1 --> C1["Ciphertext dataset A"]
    W2 --> C2["Ciphertext dataset B"]
    P["IAM + operator policy"] -.-> R
    I["Inventory/version/backup"] -.-> K
```

**Do not solve the problem by storing the decryption key inside the same file it decrypts**, or by placing the keystore password in the same Git repository where anyone who has the file can always read it as well.

### 4.2. Separating Trust Boundaries

A good design can separate:

- **Data plane:** databases/object storage hold only ciphertext, metadata, and wrapped DEKs.
- **Key plane:** KMS/HSM holds KEKs, private signing keys, or root keys.
- **Identity/control plane:** IAM, policies, and approvals determine which services have permissions.
- **Audit plane:** independent logs record key operations, actors, and outcomes, without logging secrets.

When layers are separated, someone who steals a database backup **does not automatically** gain the ability to call KMS; someone permitted to view KMS metadata **does not automatically** gain read access to business ciphertext. Nevertheless, a service legitimately authorized for both planes still requires strong controls and monitoring.

## 5. Comparing Key Storage Options

| Mechanism | When Suitable | Advantages | Limitations / Risks |
| --- | --- | --- | --- |
| **Cloud KMS managed key** | KEKs, master keys, signing keys per provider capabilities | Key policies, IAM, auditing, rotation, centralized API | Cost/latency, service availability, permissions, replicas, provider contract |
| **HSM / HSM cluster** | Root, CA, signing, KEKs with high custody requirements | Hardware isolation, non-exportable objects, product-dependent dual control | Operations, HA/backup, integration, privilege/availability |
| **OS keystore/TPM/secure enclave** | App/device-bound keys where platform supports it | Can bind to device/OS and access controls | Export/backup and migration capabilities are platform-dependent |
| **Encrypted file keystore (PKCS12...)** | Applications, dev/test, certain workloads requiring key files | Portability and JCA integration | Password/ACLs, process memory, snapshots, manual distribution |
| **Secret manager** | Secrets/config/credentials needing distribution and rotation | Versioning, IAM, auditing, and injection | Secrets are typically delivered in plaintext to the application; not equivalent to an HSM |
| **Encrypted database/blob** | Storing wrapped keys, DEK packages, ciphertext metadata | Easy integration with backups and applications | Wrapping/root key must reside in a separate trust boundary |
| **Plain file/config/env variable** | Non-secret data only | Simple | **Unsuitable for storing raw production keys** without sufficiently strong compensating controls; env vars leak easily via debug/process inspection |
| **Hardcoded key in binary/source** | Unsuitable for production secret keys | No security advantages | Reverse engineering, Git history, cannot be rotated properly |

There is no universal "every key must be in an HSM" rule for every application. You must choose based on **threat model, key sensitivity, cost, latency, access requirements, regulatory/compliance obligations, and recoverability**.

### 5.1. When to Prioritize KMS/HSM?

Strongly consider it when:

- Private keys sign tokens, firmware, certificates, or high-value transactions.
- A KEK has a **large blast radius** because it wraps many DEKs.
- **Non-exportability** or centralized key custody governance is required.
- Dual control, auditing, and per-operation key usage permissions are needed.
- Policy requires rotation/versioning, business continuity, disaster recovery, or certified cryptographic modules.

### 5.2. A Secret Manager Is Not Magic Concealment for Secrets

A secret manager may encrypt secrets at rest, but when an application retrieves them, **the raw secret can still be decrypted and loaded into memory**. From there, you must protect the process, CI/CD, telemetry, crash dumps, injection mechanisms, service identity, and secret lifetime.

If a secret manager uses a KMS behind the scenes, **the KMS protecting the secret manager's storage key** does not prevent a user/application from obtaining the plaintext secret via the secret manager API. You must inspect **authorization at both layers**.

### 5.3. Disk Encryption Is Only Part of the Design

Full-disk encryption is very useful against **device theft, media disposal, and detached disks**, but it does not stop an application permitted to read the decrypted key file after boot. For production servers, combine **file ACLs + encrypted keystore/KMS/HSM + IAM + backup controls**, rather than stopping at the claim "the disk is encrypted."

## 6. Envelope Encryption: Separating Data Storage and Key Storage

**Envelope encryption** is a common pattern to reduce master key exposure and simplify rotation management:

- **DEK (Data Encryption Key):** encrypts data with an AEAD suite, such as AES-GCM.
- **KEK (Key Encryption Key):** wraps or protects the DEK; typically resides in a KMS/HSM.
- **Wrapped DEK:** the encrypted form of the DEK, which can be stored alongside business ciphertext.
- **Key reference/version:** a reference enabling the KMS to locate the exact KEK material for unwrapping.
- **Nonce/tag/AAD/schema:** metadata required to decrypt and authenticate the exact object.

```mermaid
sequenceDiagram
    participant W as invoice-writer
    participant K as KMS/HSM
    participant DB as Invoice storage
    participant R as invoice-reader
    W->>K: Create/Wrap DEK via authorized identity
    K-->>W: Temporary DEK or handle + wrapped DEK
    W->>W: AES-GCM encrypt with DEK + nonce + AAD
    W->>DB: Ciphertext, nonce, tag, wrapped DEK, KEK version
    R->>DB: Read envelope after data authorization
    DB-->>R: Ciphertext + metadata
    R->>K: Unwrap DEK with exact KEK version
    K-->>R: DEK or result per KMS API
    R->>R: AEAD decrypt and verify tag/AAD
```

**Not every KMS exposes APIs named `Wrap`/`Unwrap`.** Some use Encrypt/Decrypt or GenerateDataKey/Decrypt; you should describe operations according to the provider's actual API and map them to the business purpose.

### 6.1. Why Can a Wrapped DEK Be Stored Alongside Ciphertext?

If the data store contains only the **wrapped DEK**, **no plaintext KEK**, and no KMS permissions, stealing a storage snapshot is not sufficient to decrypt the data on its own. However, if the same backup contains both the **plaintext DEK/KEK**, the trust-boundary separation benefit can disappear.

An illustrative envelope format (for demonstration only):

```json
{
  "formatVersion": 2,
  "algorithm": "AES-256-GCM",
  "keyReference": "billing/prod/invoice-kek",
  "keyVersion": "v5",
  "wrappedDek": "<base64url-wrapped-dek>",
  "nonce": "<base64url-96bit-nonce>",
  "ciphertextAndTag": "<base64url-ciphertext-tag>",
  "aadSchemaVersion": 1,
  "tenant": "tenant-01",
  "objectId": "invoice-0042"
}
```

In a real format, context-defining fields such as **key ID/version, tenant, object ID, and format version** must be bound by design using **AAD and/or the wrapping scheme's authentication**. Never trust client-modified metadata to select an unauthorized key or tenant.

### 6.2. AEAD Is Not Synonymous with Key Wrapping

AES-GCM can protect a DEK if the protocol defines nonce/AAD/tag properly and uses the key and nonce correctly. However, dedicated **key wrapping** mechanisms exist such as **AES-KW/AES-KWP** or provider-specific suites; selection must follow policy and contract. Do not simply concatenate `encrypt(DEK)` and ignore integrity/metadata binding requirements.

### 6.3. Key Granularity Determines Blast Radius

| DEK Scope | Benefits | Trade-offs |
| --- | --- | --- |
| **Per object/record** | Containment if a DEK is exposed; supports fine-grained crypto-erasure | More wrapped DEKs and operations to manage |
| **Per batch/partition** | Balances key count and performance | DEK exposure affects the entire group |
| **Per tenant** | Easier authorization and data partitioning | DEK exposure affects all records of that tenant if reused long-term |
| **Single DEK for entire application** | Simple initially | Very wide blast radius, complex nonce management |

There is no single mandatory granularity. Design according to **encryption frequency, rotation capability, retention, KMS cost, key volume, and threat model**.

### 6.4. AES-GCM Nonces Are Not Secrets, But Must Never Repeat

With AES-GCM, **the nonce/IV is typically stored publicly alongside the ciphertext**, but **reuse under the same key** must be avoided. Random 96-bit nonces carry a probabilistic collision risk; high-volume systems need usage bounds, a uniqueness strategy, monitoring, and appropriate rotation.

Strong key protection cannot cure a repeated AES-GCM nonce; that failure can compromise both confidentiality and authenticity.

## 7. Storing Symmetric DEK/KEK, HMAC, and Derived Keys

### 7.1. Symmetric DEK

A DEK must:

- Be generated using an approved **CSPRNG/KeyGenerator/KMS**.
- Have the right length/algorithm and carry a **key ID or envelope reference** for routing.
- Remain in **memory for the shortest reasonable duration** if the application must encrypt locally.
- Never be printed/logged/placed into exceptions, metrics, tracing, Git, or analytics libraries.
- Be **wrapped with a KEK** or kept under a KMS/HSM handle per the architecture.
- Have a sound backup/restore plan for **wrapped material** and KEK versions.
- Be destroyed/rotated when its cryptoperiod ends or upon an incident per policy.

### 7.2. KEK and Root/Master Keys

A KEK protects many DEKs, so its exposure risk propagates widely. If a plaintext KEK is stored alongside wrapped DEKs, envelope encryption loses nearly all of its custody separation benefits.

For KEKs:

- Prefer an appropriately managed KMS/HSM boundary with export restrictions.
- Restrict **Wrap/Unwrap/Decrypt** by principal, operation, purpose, and tenant.
- Assign an owner, version, rotation policy, backup/replication, and logging.
- Avoid reusing the same KEK for unrelated purposes when policy requires isolation.
- Control **aliases/current pointers** and ciphertext references pointing to older versions.
- Account for imported/external copies when destruction or crypto-erasure claims are needed.

### 7.3. HMAC/MAC Secrets

HMAC uses a **shared secret**; anyone holding the raw secret bytes can generate tags, not merely verify them. If you want to separate `GenerateMac` and `VerifyMac`, a provider/API must enforce that permission split—**not merely naming roles differently**.

An HMAC key stored in a secret manager may still be exported to multiple services. The inventory must track **the exact consumers, access types, and lifecycle**. Do not treat HMAC like an asymmetric digital signature with a public verification key.

### 7.4. Derived Keys

Multiple subkeys can be derived from a high-entropy master secret using **HKDF or an approved KDF** with proper **domain separation**:

```text
Master secret (tightly protected)
        |
       HKDF
        |
        +-- info = "invoice/encrypt/v1" -> encryption subkey
        +-- info = "invoice/mac/v1"     -> MAC subkey
        +-- info = "invoice/wrap/v1"    -> wrapping subkey
```

**A KDF does not create new entropy from a weak password.** Storing the master secret requires high protection because compromise can impact many derived keys. If derivation occurs outside an HSM, assess whether the secret input is exposed into process memory.

## 8. Storing Private Signing Keys, Public Keys, and Private KEM Keys

### 8.1. Private Signing Keys

For **Ed25519, ECDSA, and RSA-PSS**, the private key is used for **Sign** and must be tightly protected. Non-exportable HSM/KMS storage fits when centralized usage governance is needed. The public verification key may be published, but **the authenticity of the public-key mapping** must be protected.

Important controls:

- Only the signer/issuer has `Sign` permission for the approved purpose.
- Do not export the private key to verifiers, CI workers, or dashboards for integration convenience.
- Public keys/JWKS/certificates must be obtained from a **trusted issuer/PKI/registry**.
- Replacing a private key requires planning for **verifier rollout, trust caches, cryptoperiod, and revocation**.
- Historical signatures can continue to be verified using the corresponding public key after the private key is destroyed.
- If a private key is stolen, destroying the copy in KMS **does not revoke the adversary's copy**.

### 8.2. X.509/PKI and Certificates

An X.509 certificate contains a public key, an identity, and a CA signature; **a certificate is not a storage container for a private key**. When protecting TLS/server signing keys, appropriate PEM/PKCS12/HSM formats can be used, but the private key must be protected separately and renewal, backup, and deployment controlled.

Do not confuse:

- `cert.pem`: typically holds the public certificate.
- `private-key.pem`: holds the private key and must be protected.
- `keystore.p12`: a container that may hold private keys/certificates and is protected per provider/password.
- `truststore`: holds trust anchors/public certificates; **should not hold private keys** if used solely for verification.

### 8.3. Private KEM/Decapsulation Keys

With **ML-KEM** or DHKEM under an appropriate protocol, the sender uses the public encapsulation key; the recipient must protect the **private decapsulation key**. If a static private KEM key is used long-term, compromise can impact historical records depending on the protocol and captured traffic/data.

Therefore:

- Do not distribute the private key to multiple services simply because they all need the public key.
- Document the **decapsulation principal**, algorithm/parameter set, key ID/version, and storage origin.
- Track **encapsulation ciphertexts/DEK envelopes** still dependent on that key version.
- Do not destroy a version while archives still legally or operationally require decryption.
- Do not treat migrating to a new KEM as merely changing an algorithm field in a database.

### 8.4. Root CA, Firmware Signing, and Platform Keys

Highly sensitive root keys may require:

- Offline storage or HSM custody, dual control, and multi-party ceremonies per risk policy.
- Protected backup/escrow, copy inventory procedures, and recovery workflows.
- Separation of root keys from intermediate/operational keys.
- Integrity verification of firmware, packages, and signing manifests.
- Retention of trust anchors, certificates, and historical signatures.
- Emergency procedures if signing capability is abused.

Do not share a single root private key across all build agents; build systems may require an **HSM-backed signing service** with signed-content controls and auditing.

## 9. File Keystores and Java: Benefits, Limits, and Responsibilities

**Java KeyStore (JKS/PKCS12/provider-specific keystore)** provides an API to store keys/certificates in a store format. Java 17 commonly supports `PKCS12`, though support for specific **entry types**, protection algorithms, and hardware-backed handles can vary by provider.

**Do not equate a password-protected keystore with an HSM**:

- A keystore file can be copied; anyone holding the file and password can open it.
- Once a key is loaded as a `SecretKey`/`PrivateKey` in a process, its usability/exportability depends on the provider and implementation.
- A weak password increases the risk of offline guessing attacks against a stolen file.
- File permissions, ACLs, disk encryption, backups, and host security still matter.
- If a non-exportable hardware key is required, use an approved **KMS/HSM/PKCS#11/provider integration** rather than storing private bytes in a regular file.

### 9.1. Where Should the Keystore Password Be Placed?

Never hardcode passwords in source code or test fixtures reused in production. Avoid passing passwords in command-line arguments (which can be captured by process monitoring/logs). Consider:

- Reading from a **secure console** or a controlled secret delivery system.
- Using **workload identity** to fetch the password from a secret manager when architecture requires it.
- Limiting memory lifetime; prefer `char[]` over `String` when APIs allow.
- Not reusing the same password across environments/tenants outside policy.
- Having rotation, recovery, break-glass, and restart-retrieval policies.
- Never logging the password or exposing it in shell history.

**A fundamental question:** if the keystore password is stored in plaintext in the same directory with the same permissions as the keystore file, the password layer does not separate trust boundaries.

### 9.2. File Permissions and Backups

- Restrict **read/write permissions** on the keystore to the service identity; do not rely on the password alone.
- On Linux, use POSIX permissions/ownership; on Windows, configure **NTFS ACLs**. Container/volume/mounted secrets require dedicated configuration.
- Do not place keystores in repositories, Docker images, or broadly downloadable artifacts.
- Back up only through approved protected channels, managing copies and retention.
- Avoid shared local folders for keys belonging to multiple services/tenants without isolation.

## 10. Java 17: Example Storing an AES Key in a PKCS12 Keystore

The following example is an **educational demo runnable on Java 17** with a provider supporting `PKCS12 SecretKeyEntry`. It generates an **AES-256 SecretKey** via `KeyGenerator`, writes a new keystore file, and reopens it to verify the entry.

**Scope:** this demo proves only **password-protected storage/retrieval** via Java KeyStore; it is not a production design that automatically replaces a KMS/HSM. It intentionally **does not print raw key bytes** and uses `CREATE_NEW` to avoid overwriting an existing keystore file.

```java
import java.io.Console;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public final class KeyStoragePkcs12Demo {
    private static final String ENTRY_ALIAS = "invoice-dek-v1";

    public static void main(String[] args) throws Exception {
        Console console = System.console();
        if (console == null) {
            throw new IllegalStateException(
                "Run in an interactive terminal with System.console(); "
                + "do not hardcode or log the keystore password."
            );
        }

        char[] password = console.readPassword(
            "New PKCS12 keystore password: "
        );
        if (password == null || password.length == 0) {
            throw new SecurityException("Password is required");
        }

        Path file = Path.of("demo-key-storage.p12");
        try {
            // Generate a key using an approved JCA provider/CSPRNG.
            KeyGenerator generator = KeyGenerator.getInstance("AES");
            generator.init(256, new SecureRandom());
            SecretKey dataKey = generator.generateKey();

            KeyStore store = KeyStore.getInstance("PKCS12");
            store.load(null, password);

            // Provider must support SecretKeyEntry for PKCS12.
            KeyStore.PasswordProtection protection =
                    new KeyStore.PasswordProtection(password);
            try {
                store.setEntry(
                    ENTRY_ALIAS,
                    new KeyStore.SecretKeyEntry(dataKey),
                    protection
                );
                // CREATE_NEW prevents overwriting an existing keystore.
                // DEMO ONLY: place in a pre-protected directory. In
                // production configure POSIX permissions / Windows ACL
                // and secure backing storage BEFORE storing secret.
                try (OutputStream out = Files.newOutputStream(
                        file,
                        StandardOpenOption.CREATE_NEW,
                        StandardOpenOption.WRITE)) {
                    store.store(out, password);
                }

                // Re-open and validate metadata, never print key bytes.
                KeyStore reopened = KeyStore.getInstance("PKCS12");
                try (InputStream in = Files.newInputStream(file)) {
                    reopened.load(in, password);
                }

                KeyStore.Entry entry = reopened.getEntry(
                    ENTRY_ALIAS, protection
                );
                if (!(entry instanceof KeyStore.SecretKeyEntry sk)) {
                    throw new SecurityException(
                        "Stored entry is not a secret key"
                    );
                }

                System.out.println(
                    "Alias exists: " + reopened.containsAlias(ENTRY_ALIAS)
                );
                System.out.println(
                    "Key algorithm: " + sk.getSecretKey().getAlgorithm()
                );
                // Never call getEncoded() for logging.
            } finally {
                protection.destroy();
            }
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
```

Run from an **interactive terminal** supporting `System.console()`, not inside an unsupported IDE console:

```bash
javac KeyStoragePkcs12Demo.java
java KeyStoragePkcs12Demo
```

With a compatible provider, the program can print:

```text
New PKCS12 keystore password: [input hidden by terminal]
Alias exists: true
Key algorithm: AES
```

Running it again in the same directory will fail because `demo-key-storage.p12` already exists. This is intentional to prevent overwriting. **Do not delete or overwrite a production keystore file to test the demo.**

### 10.1. Why Does This Example Still Have Many Limitations?

1. **File ACLs:** `CREATE_NEW` prevents overwriting, but **does not guarantee the file is readable only by the service**; the file is created with the directory's default permissions/ACL. In production, it must be created in an area with strict permissions configured **before writing secrets**.
2. **Password strength:** the example only checks for a non-empty password, lacking entropy policies, rate limiting, lifecycle, or secret-manager integration. The file could be copied and brute-forced offline.
3. **Provider support:** not every JCA/PKCS12 provider supports the same `SecretKeyEntry` and entry encryption algorithms; you must verify the specific provider.
4. **Key material in memory:** `dataKey` still exists inside the JVM per provider behavior; `PasswordProtection.destroy()` does not wipe every copy of the key in the process.
5. **At-rest encryption:** PKCS12 is designed to protect keystores, but **cipher/PBE/MAC algorithms, parameters, and implementations depend on the provider**; review before production.
6. **Not an HSM:** the file can be copied and the key can be loaded into the application; never claim non-exportability.
7. **No rotation/version store:** the demo has only one alias, lacking key metadata, versioning, backups, and key rollover policies.
8. **No IAM/KMS:** user permissions here are OS/keystore-level; there is no per-tenant KMS `Unwrap` auditing.
9. **No structured audit:** it does not print secrets, but production needs administrative event logs sent to a protected destination.
10. **No restore drill:** you must prove keystore backups and password/key references can be recovered per policy.

**If the actual requirement is a non-exportable production private signing key or large-scale KEKs**, design with a KMS/HSM instead of turning a demo into an ad hoc secret-storage service.

### 10.2. If You Want to Use an HSM in Java

Typically, you use a **JCA provider connecting to PKCS#11/HSM** or a vendor SDK so that `KeyStore`/`Signature`/`Cipher` operate on key handles per module capabilities. However, **provider configuration, login, key generation mechanisms, and authorization vary by product**.

Do not put `SecretKeySpec(rawKeyBytes, "AES")` into an application and document it as an HSM-backed key. Claiming non-exportability requires verifying **key attributes, provider/slot, HSM policy, and evidence**.

## 11. KMS/HSM Integration Pseudocode Instead of Storing Raw KEKs

An application should typically hold only a **key reference**, never a raw production KEK:

```text
function encryptInvoice(invoice, principal, tenant):
    authorizeBusinessWrite(principal, tenant, invoice.id)

    keyRef = trustedKeyRegistry.currentKekFor(tenant)
    material = kms.generateDataKey(
        keyRef, approvedEncryptionContext(tenant, invoice.id)
    )

    // Provider contract determines whether plaintext DEK or key handle is returned.
    dek = material.plaintextDekOrKeyHandle
    wrappedDek = material.encryptedDek

    nonce = newNonceUnderApprovedAeadPolicy(dek)
    ciphertext = aeadEncrypt(dek, invoice, nonce,
                             canonicalAad(tenant, invoice.id, keyRef))

    securelyDisposeTemporaryDekWhenSupported(dek)
    storeEnvelope(ciphertext, wrappedDek, nonce,
                  keyRef.id, keyRef.version, aadVersion)
```

```text
function decryptInvoice(envelope, principal, tenant):
    authorizeBusinessRead(principal, tenant, envelope.objectId)

    keyRef = trustedKeyRegistry.resolveExactVersion(
        envelope.keyId, envelope.keyVersion
    )
    requireKeyAllowedForLegacyDecrypt(keyRef, principal, tenant)

    dek = kms.unwrapDataKey(
        keyRef, envelope.wrappedDek,
        approvedEncryptionContext(tenant, envelope.objectId)
    )
    plaintext = aeadDecryptAndVerify(
        dek, envelope.ciphertextAndTag, envelope.nonce,
        canonicalAad(tenant, envelope.objectId, keyRef)
    )

    securelyDisposeTemporaryDekWhenSupported(dek)
    return plaintext
```

This is **architectural pseudocode**, not a universal KMS API. Not every provider offers `generateDataKey` or `unwrapDataKey` with these exact names or outputs. A real design must verify **AAD/encryption context, usage authorization, exact key/version, error handling, and provider capabilities**.

### 11.1. How to Avoid Confused Deputy?

If a crypto broker has permission to unwrap many DEKs, applications calling the broker must be **strongly authenticated** and **bound to the object/tenant**. Never let a client pass an arbitrary `keyId` and ask the broker to use its KMS permissions to decrypt someone else's data.

Encryption context/AAD binds data at the protocol layer, yet **does not automatically replace business authorization**. You must verify the user has rights to the invoice/object before performing decryption and before returning plaintext.

## 12. IAM, Key Governance, and Separation of Duties

**Secure key storage depends on who can actually use the key.** Systems that only divide roles into "admin" and "user" struggle to limit key abuse risks.

| Role | Policy-Granted Duties | Permissions It Should Not Inherently Have |
| --- | --- | --- |
| **Key creator/provisioner** | Generate keys with proper algorithm, owner, environment | `Decrypt` all data; self-approve destruction |
| **Key administrator** | Manage aliases, versions, rotation, disabling per process | Export private keys; unwrap all ciphertexts autonomously |
| **Encryption writer** | `Encrypt`/`Wrap` for the right key and tenant | `Decrypt` entire archives; modify key policies |
| **Decryption reader** | `Decrypt`/`Unwrap` within data authorization | `Sign` with issuer keys, administrative privileges |
| **Signing issuer** | `Sign` with the designated private key/purpose | Export private key or arbitrarily modify trust registry |
| **Verifier** | Read trusted public keys/JWKS | `Sign` or raw private-key access |
| **Backup/DR operator** | Restore per approved runbook, time-bound | Unwrap any tenant without auditing |
| **Security auditor** | `List/Describe`/read metadata and audit evidence | `Decrypt`, `Sign`, `Destroy`, or read raw secrets |
| **Incident responder** | Isolate access, rotate/revoke under emergency privileges | Bypass dual control/retention without a runbook |

### 12.1. Dual Control and Split Knowledge

For sensitive keys (root, wide-scope KEKs, CA/firmware-signing), organizations may require:

- **Dual approval/four-eyes:** different individuals participate in approving sensitive operations.
- **Separation of duties:** requester, approver, and executor do not hold overlapping roles outside policy.
- **Split knowledge/quorum:** in an evaluated key ceremony or recovery scheme, no single individual can reconstruct the entire material alone.
- **Just-in-time access:** time-bounded grants that are audited and expire automatically upon completion.
- **Tamper-resistant audit:** logs managed separately from KMS admin privileges.

**Do not split a raw AES key into several chunks and email them around as a homemade split-knowledge scheme.** If quorum/secret sharing is needed, use approved procedures and primitives, with verified recovery and inventory tracking for every custody path.

### 12.2. Protecting Public Key Mappings as Well

For digital signatures and KEMs, public keys need not stay secret, yet **they must come from a trusted source**. An attacker who replaces a JWKS, key registry, or certificate mapping can trick verifiers into trusting their signatures or clients into encapsulating to a rogue public key.

IAM must separate `Publish/Modify trusted public key` from ordinary public-key read permissions; updates to the trust registry require approval, versioning, provenance, and auditing.

## 13. Key Inventory: You Cannot Protect What You Do Not Know Exists

A **key inventory** should contain **metadata**, not raw secrets:

```yaml
keyId: invoice-kek/prod
keyVersion: v5
owner: billing-security
environment: production
region: primary-region
classification: sensitive
keyType: symmetric
algorithmFamily: AES
keyPurpose: invoice-dek-wrapping
provider: managed-kms
providerResourceRef: provider://project/key/version
origin: provider-generated
exportability: non-exportable
state: ACTIVE_FOR_WRAP
allowedOperations:
  - Wrap
  - Unwrap
serviceConsumers:
  - invoice-writer
  - invoice-reader
  - backup-restore
policyRef: kms-key-policy-v4
dependencyInventoryRef: invoice-dek-dependencies-v5
backupEvidenceRef: dr-key-ring-review-2026-11
```

This example is only an **educational inventory schema**: not every KMS has version-level IAM or an API named `Wrap`.

### 13.1. Must Be Able to Query Key → Services and Key → Data

From any key/version, you must know:

- Which services/principals **have permission** and **have actually used it**?
- How many wrapped DEKs, ciphertexts, queues, archives, snapshots, or partners still depend on it?
- Is the key allowed to **create new ciphertexts/signatures** or only **read/verify legacy data**?
- Where are the algorithm, key size, key origin, and provider verified from?
- Are there imported/exported copies or key backups?
- If disabled/destroyed, what is the **blast radius** across tenants and datasets?

If the inventory does not know which backups still require KEK v3, destroying v3 based on `lastUsedAt` can render backups unreadable.

### 13.2. Declared, Configured, and Observed Differ

- **Declared:** the owner states a service needs to use the key.
- **Configured:** IAM/keystore policy actually grants the service permission.
- **Observed:** KMS/HSM/app audit logs record which operations occur and when.

A record stating `declared: Wrap only` while IAM grants `Decrypt` and logs show `Unwrap` must become a finding to investigate—**do not simply update the declaration to legitimize it**.

## 14. Backup, Escrow, Disaster Recovery, and Key Availability

**A ciphertext backup without the corresponding decryption key can be a useless backup.** Conversely, overly broad backups of raw KEKs create new exfiltration paths. Key backup must therefore be **part of key storage design**, not an ad hoc disk snapshot task.

### 14.1. Mandatory Questions When Designing Key Backups

1. **What data must be recovered?** Which retention/legal hold policies apply to the backups?
2. **Which keys are required for recovery?** DEKs, wrapped DEKs, KEK versions, private decapsulation keys, password peppers?
3. **Is export supported?** Does the KMS/HSM provide official backup/replica mechanisms or only non-exportable local handles?
4. **Where is the backup trust boundary?** Are backup storage and KMS permissions controlled by the same principal?
5. **Who has restore authority?** Are quorum, emergency access, data-owner authorization, and auditing enforced?
6. **Which environments/regions?** Does DR have access to the right keys/material?
7. **Key lifecycle:** how long do old backups still depend on retired versions?
8. **Destruction scope:** when destroying a key, are backup/imported copies handled per policy?

### 14.2. Avoid Backups Containing Both Ciphertext and Plaintext Keys

Bad example:

```text
backup-2026-11/
  invoices.enc
  invoice-dek.txt       # RAW DEK
  kms-key-password.txt  # Password to unlock keystore
```

If an attacker steals the whole directory, they can bypass the KEK/HSM to decrypt the data. A better design stores only **encrypted/wrapped DEKs** and metadata with backup encryption/ACLs/retention, while keeping **the KEK in a separately managed boundary** with corresponding recovery procedures.

### 14.3. A Restore Drill Is More Than "The Backup File Downloads Successfully"

A meaningful restore test must:

1. Select a backup still within retention and identify the exact key versions.
2. Restore ciphertexts, wrapped DEKs, and metadata.
3. Restore/route **key references** per the approved DR strategy.
4. Unwrap the DEK using the appropriate KEK version.
5. Perform AES-GCM decryption, check AAD/tags, and verify business data.
6. Reconcile record counts/integrity, logging outcomes and operators.
7. Protect test data; never inadvertently export production keys into staging.

A failed restore test may stem from **IAM/region/alias/format/version** issues, not just missing key bytes. Runbooks must classify failures without leaking secrets or creating an oracle.

### 14.4. Escrow Does Not Mean Free Copying of Keys

**Key escrow/recovery** is an approach for keeping a controlled, governed recovery path. If used, specify:

- Legal/business purpose, target keys, and retention.
- Who holds recovery authority, who approves, quorum rules, and logging.
- Whether material is backed up as an encrypted blob or a provider-managed HSM-wrapped package.
- How escrow copies are replaced or destroyed when no longer needed.
- Impact on **crypto-erasure** claims: if a recovery copy can still decrypt the data, you cannot claim every decryption path has been eliminated.

## 15. Rotation, Rewrap, Re-encryption, and Changing Key Storage

### 15.1. Rotation Does Not Automatically Re-key Historical Ciphertexts

Suppose `invoice-kek:v3` protects wrapped DEKs in the live DB and backups. Operations creates `v4` and switches the `current` alias to v4. From that point:

- New writers can use v4 to wrap new DEKs.
- Readers may still need v3 to unwrap old wrapped DEKs.
- Backups/DR may still contain wrapped DEKs under v3.
- Key v3 must not be destroyed before remaining required dependencies are handled.

### 15.2. Rewrapping DEKs Differs from Re-encrypting Data

| Operation | What Changes | When Appropriate | Limitations |
| --- | --- | --- | --- |
| **Rotate KEK / alias** | Version used for new operations | Routine rotation cycles | Does not automatically re-wrap stored wrapped DEKs |
| **Rewrap DEK** | Wrapping layer from old KEK to new KEK | DEK is still safe; want to retire dependency on old KEK | Does not cure a weak or exposed DEK |
| **Re-encrypt with new DEK** | Direct data-encryption key and ciphertext/tag | DEK compromised, algorithm migration, policy requirement | Expensive; requires original data or valid decryption path |
| **Migrate KMS/HSM** | Root/key custody/provider, sometimes key material/format | Changing platform or trust boundary | Cannot simply "copy" a non-exportable key; requires provider-supported plan |
| **Revoke/Disable** | Usage permissions/state | Incident containment or retirement | Usually does not destroy key material |
| **Destroy** | Material within managed scope | End of lifecycle/qualified crypto-erasure | May render data unrecoverable |

### 15.3. Migrating from a File Keystore to KMS/HSM

A safe plan may include:

1. Inventory key IDs, origins, algorithms, consumers, and ciphertext dependencies.
2. Create a **new key in the KMS/HSM** per policy; if legacy material must be kept, verify **import/export capabilities** and assess risks.
3. Grant IAM to services via workload identity, avoiding hardcoded administrative credentials.
4. Update application adapters/APIs: use handles/wrap/unwrap instead of raw key files where appropriate.
5. Switch producers to the new key while keeping consumers able to read legacy data during migration.
6. Rewrap/re-encrypt per architecture; verify **AAD, metadata format, versioning, and restore**.
7. Revoke access to the old file, handle backups/copies, record audit events, and plan destruction.
8. Do not delete the old keystore until confirming historical data has another valid read path.

**Not every private key can be "imported as-is" into every HSM.** For certain key types or when policy mandates non-exportability from creation, you may need to **generate a new key pair and distribute the public key** to verifiers/consumers.

## 16. Destruction and Cryptographic Erasure of Stored Keys

**Destroy/zeroization** attempts to eliminate key material within a managed scope. **Cryptographic erasure (crypto-shredding)** is the outcome where ciphertext becomes infeasible to decrypt because no necessary secret or recovery path remains.

**Conditions for crypto-erasure** typically include:

- Data was encrypted using a secure algorithm/scheme and a key with sufficient entropy.
- No other DEK/KEK or wrapped path remains that could recover the secret targeted for destruction.
- **Exports, caches, backups, replicas, escrow, and partners** have been evaluated within scope.
- No plaintext remains in logs, indexes, exports, or systems outside the claimed scope.
- Retention, legal holds, and historical evidence needs have been resolved.
- There is **authoritative provider evidence** that material in the managed boundary was destroyed, rather than merely `Disabled` or having an alias deleted.

### 16.1. Do Not Confuse States

| State/Action | Might Secret Material Still Exist? | Meaning |
| --- | --- | --- |
| **Disabled** | Usually yes | Provider blocks usage; may be re-enabled depending on permissions |
| **Retired** | Usually yes | Not used for new operations; may still read historical data |
| **Revoked** | Possibly yes | Changes trust/permissions; does not equate to wiping bytes |
| **Pending deletion** | Depends on provider | Awaiting destructive action; some providers allow cancellation |
| **Destroyed** | Not within confirmed scope | Material cannot be reused via an enable operation |
| **Deleted alias/file record** | Unknown | Deleting metadata does not prove zeroization of all copies |

### 16.2. Deleting a File on an SSD Does Not Guarantee Material Erasure

A normal file deletion may remove only the directory entry, while bytes remain in snapshots, journals, caches, backups, or wear-leveled storage. Do not run `rm`, Windows Delete, or manual file overwrites and then claim key material is unrecoverable.

Use **media sanitization/cryptographic erasure** per approved procedures for the device and storage class. If the key is in an HSM/KMS, use the destructive API per contract and verify the scope of provider-managed copies.

### 16.3. Java Heap/Memory Is Not Proof of Destruction

`Arrays.fill(secretBytes, (byte) 0)` only reduces the lifetime of **that specific array**; the JVM/GC/JIT/native provider or copied secrets may hold other copies. Do not cite it as proof of a Destroyed state; always protect processes, heap dumps, and key exports.

## 17. Auditing and Monitoring Key Storage

A key protection system must prove both **that configuration is correct** and **that operations actually run properly in practice**.

### 17.1. Required Audit Events

```yaml
event: key.operation
eventTime: "2026-11-28T03:00:00Z"
principal: principal://prod/billing/invoice-reader
service: invoice-reader
keyRef: billing/prod/invoice-kek
keyVersion: v5
operation: Unwrap
policyVersion: key-access-v4
environment: production
region: primary-region
result: success
requestId: req-2026-0710
source: kms-management-audit
```

Illustrative schema, **not a standard log format of any specific provider**. Never log raw KEKs/DEKs, private keys, plaintext, passwords, tokens, or seeds. Key IDs, tenant IDs, and service relationships can also be sensitive, requiring access controls and retention.

### 17.2. Monitoring Risky Signals

| Signal | Risk | Response |
| --- | --- | --- |
| Unknown service receives `Decrypt`/`Sign` grant | Capability abuse | Verify approval, revoke/isolate as needed |
| Out-of-process key export or import | Unmanaged leaks/copies | Inspect audit, custody, scope |
| Keystore file accessed by inappropriate principal | Exfiltration | Investigate endpoint/ACLs, rotate if warranted |
| Logging disabled or retention anomalously changed | Concealing key abuse | Restore logs, investigate, separate admin roles |
| Retired key still performs new `Encrypt` | Incomplete cutover | Block new use and identify producer |
| Abnormal burst of `Unwrap`/`Decrypt` | Potential bulk data exfiltration | Compare object access, principal, rate, incident response |
| Restore fails with old key version | Risk of unrecoverable data | Block destruction, inspect key/version/backups |
| Secret appears in Git/logs/CI artifacts | Raw material exposed | Stop propagation, revoke/rotate/re-encrypt per assessment |
| Key has no owner or no consumers | Orphan key / key sprawl | Reconcile inventory, review lifecycle |
| KMS/HSM unavailable or permission drift | Availability loss | HA/DR, alert, and inspect policies |

### 17.3. Checking Log Integrity and Coverage

An append-only log cannot be modified after writing yet **may still miss events**. Correlate KMS metrics, gateway requests, broker tracing, regions/accounts, ingestion gaps, and provider behavior. If a key was ever exported and used locally, KMS audits **cannot observe every local use of the raw key**.

Keep audit permissions **separate from key admins**; control who can disable logging, alter retention, and delete evidence. Log management must also prevent exposing sensitive metadata from the inventory itself.

## 18. Case Study: Protecting the KEK for a Multi-Tenant Invoicing Platform

### 18.1. Context

`invoice-platform` stores invoices for multiple tenants. Each invoice is encrypted with an AES-256-GCM DEK, and DEKs are wrapped with the system's KEK. There are four services:

- `invoice-writer` creates ciphertexts and wrapped DEKs.
- `invoice-reader` decrypts invoices after verifying business authorization.
- `monthly-exporter` runs on a schedule, reading authorized invoices.
- `backup-restore` recovers snapshots during incidents.

Initially, the KEK was stored as Base64 in `application-prod.yml`, and both ciphertexts and configuration files were included in the same scheduled backup.

### 18.2. Design Flaws

```yaml
# INSECURE EXAMPLE - DO NOT COPY TO PRODUCTION.
crypto:
  kekBase64: "REPLACE_WITH_RAW_KEY_BASE64_IF_THIS_WERE_UNSAFE"
  decryptAnyTenant: true
  rotate: false
```

Risks:

- **Base64 does not encrypt** the KEK; reading the config suffices to obtain key material.
- Backups containing **both ciphertext and raw keys** defeat custody separation.
- One principal authorized to decrypt any tenant creates a massive blast radius.
- No key versioning/rotation; difficult to track dependent archives.
- Configuration files may end up in CI artifacts, images, or Git history.
- No evidence of owner, approval, KMS usage, or key destruction.

### 18.3. Improved Design

```mermaid
flowchart TD
    A["Approved key provisioner"] --> K["Non-exportable KEK in KMS"]
    W["invoice-writer / tenant-bound identity"] --> D["DEK from CSPRNG/KMS"]
    D --> E["AES-GCM encrypt + nonce/AAD"]
    K --> P["Wrap DEK via IAM"]
    D --> P
    E --> M["Ciphertext + nonce + tag"]
    P --> N["Wrapped DEK + KEK version"]
    M --> DB["Invoice storage/backup"]
    N --> DB
    DB --> R["invoice-reader / authorization"]
    R --> Q["KMS Unwrap exact key version"]
    Q --> X["AEAD decrypt/verify"]
    L["Audit & anomaly detection"] -.-> K
    L -.-> R
```

Control plan:

1. Key provisioner creates the KEK in KMS/HSM with proper algorithm, purpose, owner, and environment.
2. Grant `Wrap` only to writer, and `Unwrap` to reader/exporter/DR strictly within actual scope.
3. Each object/batch uses a DEK per granularity/nonce policy; raw DEKs live minimally in process memory.
4. Store envelope metadata including `kekId/version`, wrapped DEK, nonce/tag, and AAD schema.
5. Separate the key plane and identity plane from database backups.
6. Set alerts for anomalous KMS access; inspect logs by principal and tenant.
7. Rotation: writer switches to KEK v6; reader supports v5/v6 for data within retention.
8. Rewrap/migrate wrapped DEKs as needed; test restoring historical snapshots.
9. Before destroying v5, require **dependency inventory, retention clearance, restore evidence, and dual approval**.

### 18.4. When KEK v5 Is Suspected Compromised

If KEK v5 was ever exported into a backup file, deleting it in KMS **does not delete that backup copy**. Responders must:

- Isolate sources able to read the file, audit downloads, and check principals.
- Assess which ciphertexts/wrapped DEKs and partners may have been obtained.
- Generate a clean KEK, restrict permissions, and **rewrap DEKs** where appropriate.
- If DEKs/raw plaintext may also have been exposed, evaluate **re-encrypting with new DEKs**; rewrapping alone does not make an exposed DEK secret again.
- Review backups/retention, forensic artifacts, notifications, and destroy old keys under verified decisions.

## 19. Case Study: Storing a Private Signing Key for JWTs or Firmware

### 19.1. Scenario

A team issues tokens or signs firmware packages with an Ed25519 private key. If the private key is copied into every signer container, compromising any container risks secret export and forged signatures.

A better design:

1. Generate the private key in KMS/HSM as **non-exportable** where supported by the provider.
2. Signer calls `Sign` via workload identity; it cannot read raw private bytes.
3. Public verification keys/JWKS or certificates are distributed via an authenticated source.
4. Sign requests must undergo **content/purpose authorization**, rate limits, and auditing.
5. Do not grant verifiers `Sign` permission; do not let signers arbitrarily modify the trust registry.
6. During rotation, publish the new public key ahead of an appropriate cutover, handling verifier caches and historical signatures.
7. Upon compromise, evaluate **Sign API abuse** differently from **private key export**; update trust/revocation per protocol as needed.

**Destroying a private key in an HSM does not automatically invalidate already-issued JWTs** if verifiers still trust the old public key and the claims/tokens remain valid. A separate **token/trust revocation** process is required.

## 20. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "The disk is encrypted so a raw KEK in config is completely safe." | Applications/admins with read access after mount can still view the KEK. |
| "Base64/hex encrypts the key." | It is only encoding; anyone who can read it can decode it. |
| "Putting keys in environment variables eliminates all risk." | Env vars can leak through processes, debugging, crash dumps, or config dumps. |
| "KMS has non-exportable keys so nobody can abuse them." | Principals with `Decrypt`/`Sign` permissions can still abuse the API. |
| "A secret manager guarantees the app never sees plaintext." | Many APIs return plaintext secrets to the application. |
| "Database TDE protects keys stored in the same data tables." | Anyone permitted to query the secrets table can read raw keys. |
| "The keystore password can sit right next to the keystore file." | Can completely defeat trust-boundary separation. |
| "A PKCS12 file is always as strong as an HSM." | Files can be copied; passwords, OS ACLs, providers, and memory are weak points. |
| "Public keys are not secret so they can be fetched from any URL." | Public-key authenticity/trust is an essential property. |
| "An HMAC verifier only knows the HMAC secret to verify, not create tags." | Anyone holding shared secret bytes can generally generate MACs. |
| "Rotating an alias automatically re-encrypts old data." | Old wrapped DEKs/ciphertexts still reference older key versions. |
| "Rewrapping an exposed DEK restores confidentiality." | If an adversary has the DEK/ciphertext, rewrapping does not revoke their copy. |
| "KMS Encrypt success means the user is authorized to view the data." | KMS policy does not replace business authorization. |
| "Backing up ciphertext is enough; no need to back up keys." | Data may become unrecoverable if the KEK/version is lost. |
| "Backing up the raw KEK alongside ciphertext is convenient for DR." | Creates a single point where both data and key are lost together. |
| "Deleting a key alias/file is cryptographic erasure." | Material/copies may still exist. |
| "`PermissionDenied` on Decrypt proves Destroyed." | Could merely be IAM or Disabled state. |
| "`Arrays.fill` proves the key disappeared from the JVM." | Copies may remain in provider/native memory/GC/crash dumps. |
| "Destroying a KMS key makes the attacker lose their exported copy." | Stolen bytes cannot be remotely revoked. |
| "An immutable audit log records every key use." | Logs may miss local uses or suffer ingestion gaps. |

## 21. Key Protection at Rest Testing Matrix

| Category | Scenario | Expected Result |
| --- | --- | --- |
| **File permissions** | Principal outside the service attempts to read keystore | Blocked by ACLs/permissions. |
| **Password** | Incorrect keystore password | Load/entry retrieval fails without leaking raw keys. |
| **Provider compatibility** | PKCS12 provider lacks SecretKeyEntry support | Caught prior to deployment; never falls back to plaintext. |
| **Key material logging** | Exception or debug path tries to print key bytes | Tests/secret scanning detect and block it. |
| **Disk snapshot** | Backup contains keystore file | File is encrypted and password/custody are separated. |
| **Container image** | Image contains private key/keystore password | Image blocked from release; secret removed and rotated if exposed. |
| **KMS IAM** | Writer has `Wrap` but attempts `Unwrap` | Denied per provider/app policy. |
| **Tenant isolation** | Tenant A requests decryption of Tenant B data | Blocked before KMS and verified by context/AAD. |
| **Non-exportable key** | Caller attempts to export HSM private key | API disallows per policy; attempt audited. |
| **Capability abuse** | Attacker uses an unauthorized `Sign` grant | Detection, rate limits, incident runbook, and trust review. |
| **Envelope integrity** | Ciphertext/tag/AAD/key reference modified | AEAD/wrapping validation or policy rejects. |
| **Nonce uniqueness** | AES-GCM nonce repeated under same key | Detected/bounded per usage policy; incident handled. |
| **Key version** | Ciphertext v3 automatically tried with v4 | Never blindly fall back; route to exact version. |
| **Rotation** | Producer uses v4 while backups remain on v3 | Keep v3 decrypt-only per retention, block destruction. |
| **DR restore** | Primary-region key provider unavailable | Follows designed DR behavior, no ad hoc secret export. |
| **Imported copy** | Key destroyed in KMS while original BYOK remains in vault | Do not claim all copies are destroyed. |
| **Destruction** | Alias deleted while key material remains | Do not mark as Destroyed. |
| **Auditor** | Auditor requests raw DEK for inspection | Denied; use safe metadata/test evidence instead. |
| **Shared principal** | Multiple services share the same KMS identity | Flag attribution/blast-radius risk; prefer separate identities. |
| **Audit coverage** | Local key cache/use absent from KMS logs | Evaluate app/broker logs and other telemetry sources. |

## 22. Production Checklist for Key Protection at Rest

Before promoting any key-holding system to production, verify:

1. **Classification:** is each key a DEK, KEK, HMAC, private signing, KEM private key, root, or public verification key?
2. **Threat model:** could adversaries be disk readers, DBAs, cloud admins, compromised services, CI workers, insiders, or partners?
3. **Generation source:** are keys created with an approved CSPRNG/KeyGenerator/KMS/HSM using appropriate algorithms and sizes?
4. **Trust boundary:** is the ciphertext/data plane separated from the KEK/key plane and IAM/control plane?
5. **Key wrapping:** are DEKs wrapped with a KEK using an integrity-protected mechanism, with no raw KEK stored alongside data?
6. **At-rest layers:** what specific risks do disk/TDE/application encryption/keystore/KMS mitigate; are capabilities misunderstood?
7. **Exportability:** do private/root/KEK keys require non-exportability? Does the provider genuinely enforce it?
8. **File keystore:** if using PKCS12/JKS, are passwords, ACLs, backups, provider algorithms, and process memory protected?
9. **Secret manager:** can only authorized principals fetch secrets; have plaintext delivery and rotation been addressed?
10. **IAM:** which services have Encrypt/Decrypt/Wrap/Unwrap/Sign/VerifyMac/Decapsulate; is least privilege enforced per tenant/resource?
11. **Business authorization:** KMS permission alone is insufficient; are object/tenant contexts checked prior to decryption?
12. **Key inventory:** are owner, purpose, algorithm, version, origin, location, consumers, dependencies, and audit refs recorded?
13. **Public-key trust:** are JWKS/certificates/KEM public keys distributed/verified from trusted sources?
14. **Application memory:** are raw DEK lifetimes minimized and dumps/logs/telemetry kept free of secrets?
15. **Nonce/AAD:** for AES-GCM, do nonces never repeat under the same key, and does AAD bind context and data?
16. **Backup/DR:** are KEKs/versions/copies inventoried, escrow protected, and restores tested against data still within retention?
17. **Rotation:** do producers/consumers support current and legacy versions per policy; is there a rewrap/re-encrypt plan?
18. **Root/key hierarchy:** is the "who protects the KEK" problem solved with a separate root of trust?
19. **Separation of duties:** do key admin, approver, data owner, backup operator, and auditor have conflicting privileges?
20. **Incident response:** if a key is exported or an API abused, can blast radius be scoped and revoke/rotate/re-encrypt/trust updates executed?
21. **Destruction:** before destruction, are dependency inventory, retention/legal hold, restore evidence, approvals, and provider final state verified?
22. **Audit:** do logs capture actor, operation, key ID/version, time, policy, and result without secrets; do logs have integrity and coverage?
23. **Operations:** have provider outages, IAM drift, quotas, latency, secret delivery, deployments, and multi-region failures been tested?
24. **Negative tests:** have wrong password, wrong key/version, tenant mismatch, tampered ciphertext, bad IAM grant, unavailable KMS, and restore failures been tested?

**Key takeaway:** Key protection at rest is not simply "encrypting one more file." The core is **keeping secret material inside the proper trust boundary, choosing KMS/HSM or keystores according to risk, separating KEKs from data, granting least-privilege operational permissions, controlling every copy/backup, and maintaining complete lifecycle evidence**. A non-exportable key can still be abused via APIs, an encrypted backup can still become unrecoverable if the KEK is lost, and a Destroy operation cannot revoke already-copied secrets. Therefore, a secure key storage architecture must simultaneously ensure **confidentiality, integrity, availability, and auditability**, from key creation until the material is genuinely destroyed within its verified scope.
