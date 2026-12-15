# File Key Storage — Storing Cryptographic Keys Securely in Files

Within the **Key storage** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, **file key storage** refers to storing key material, public information, or a **keystore** as files on a filesystem. Familiar examples include a TLS PEM private key, `.p12`/`.pfx` files for certificates and private keys, legacy Java `.jks` files, encrypted PKCS#8, a file holding a **wrapped DEK**, or a configuration file referencing keys inside a KMS/HSM.

The key point is that **storing a key in a file does not automatically mean storing it securely**. Even a file restricted to read-only access for an application can still be exfiltrated via backups, snapshots, host administrator privileges, container images, or a compromised application account. A PEM file with `BEGIN PRIVATE KEY` is not encrypted by default; **Base64 is encoding, not encryption**. Even full-disk encryption does not prevent an actor with privileges on a host while the disk is unlocked from reading file contents.

This lesson focuses on **selecting formats, protecting keys at rest and when loaded, preventing file substitution/overwriting, managing passwords and wrapping keys, OS permissions, Java keystores, Kubernetes/CI, backups, rotation, and secure destruction**. It places file storage within the full key lifecycle—**generation, provisioning, storage, usage, rotation, revocation, and destruction**—connecting symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **public keys**, **private keys**, **symmetric keys**, **wrapped DEKs**, **keystores**, and **key references** when stored as files.
- Explain the purpose and limits of **PEM, DER, PKCS#8, encrypted PKCS#8, PKCS#12, JKS, JCEKS, OpenSSH key formats, and JWK/JWKS**.
- Design a **key-encryption-at-rest** model using passphrases/PBE or a KEK in a KMS/HSM, with authenticated metadata and a separated key hierarchy.
- Apply the principle of **least privilege** to owners, groups, ACLs, file modes, directories, container volumes, service accounts, backups, and audits.
- Explain risks involving **symlinks, race conditions, non-atomic writes, overly broad permissions, secret-leaking logs, secret mounts, and snapshots**.
- Use **Java 17 `KeyStore` of type PKCS12** to read a private key entry more safely and understand the limits of keystores loaded into the JVM.
- Read a **Java 17 AES-GCM example protecting a DEK before writing it to a file**, distinguishing a demo from a complete production key storage system.
- Build runbooks for **rotation, recovery, compromise, retention, and destruction** without losing the ability to decrypt historical data.

## 2. What Is File Key Storage and When Is It Reasonable?

A key storage file may contain **direct key material**, **encrypted material**, **a key identifier in another system**, or **certificates/public keys**. These options carry vastly different attack surfaces.

```mermaid
flowchart TB
    A["Application needs cryptographic capability"] --> B{"What is stored in the file?"}
    B --> C["Public key / certificate"]
    B --> D["Private key / symmetric key"]
    B --> E["Encrypted / wrapped key"]
    B --> F["KMS/HSM key reference"]
    C --> G["Protect authenticity and trust"]
    D --> H["Secret resides on filesystem: high risk"]
    E --> I["Must protect wrapping key and verify metadata"]
    F --> J["Secret can stay outside the app filesystem"]
    H --> K["IAM, ACLs, encryption, rotation, backups, audits"]
    I --> K
    J --> K
```

**Reasonable examples:**

- A web server needs to read a **PKCS#12 keystore** containing a TLS private key and certificate chain. The system grants dedicated file permissions to the service account, protects the keystore with a passphrase, and manages the certificate lifecycle.
- An offline signing tool running only in an isolated environment requires an **encrypted PKCS#8 private key** under an approval-gated workflow.
- An application stores a **wrapped DEK** next to ciphertext; the unwrapping KEK resides in KMS, and metadata is authenticated per protocol.
- A client needs a **public verification key** distributed over a trusted channel to verify signatures. Public keys are not secrets, yet still require protection of **integrity and provenance**.

**Examples that should not be accepted by default:**

- Placing an unencrypted `private-key.pem` in a repository, Docker image, or web-downloadable static directory.
- Writing an AES key in `Base64` or `hex` in a config file and calling it "encrypted."
- Storing both a **wrapped DEK** and its **plaintext KEK** side by side under the same ACLs and backups, eliminating most benefits of wrapping.
- Exporting a non-exportable private signing key from an HSM merely for "easy file backup."
- Sharing one private key file across production, staging, and multiple tenants purely for deployment convenience.

### 2.1. When to Prefer KMS/HSM Over Files?

For **root keys, CA signing keys, wide-blast-radius KEKs, or sensitive signing keys**, evaluate generating and using keys inside a **KMS/HSM** to avoid exporting secrets into the OS and application. A file may contain only a **key ID/handle**, while `Sign`/`Unwrap` operations execute outside the process.

However, **non-exportability does not automatically prevent abuse**: if an application is compromised while holding `Sign` permissions on an HSM, an attacker can still request signatures via the API. Key protection requires both **secret confidentiality** and **operation authorization**.

## 3. What "Key" Is the File Actually Holding?

Before choosing a format, know the nature of the material.

| Stored Data | Is It Secret? | Example | Key Controls |
| --- | --- | --- | --- |
| **Public key** | No, by definition. | Ed25519 public key for verification. | Trusted source, anti-substitution, and exact key ID. |
| **X.509 certificate/chain** | Usually no. | `tls.crt`, certificate chain. | Verify trust chain, hostname, validity, revocation per policy. |
| **Private signing key** | **Yes**. | RSA-PSS/ECDSA/Ed25519 private key. | Do not export unnecessarily; restrict `Sign` and file read access. |
| **Recipient private key** | **Yes**. | RSA-OAEP recipient private key. | Compromise can affect historical ciphertexts. |
| **Symmetric DEK** | **Yes**. | AES-256 DEK encrypting records. | File-at-rest protection, purpose, usage/nonce policies. |
| **Symmetric KEK** | **Yes, often highly sensitive**. | KEK wrapping many DEKs. | Separate from wrapped DEKs and minimize permissions. |
| **HMAC secret** | **Yes**. | Webhook HMAC-SHA256 key. | Restrict by partner, storage, rotation, anti-replay. |
| **Wrapped DEK** | Protected material, yet context-sensitive. | DEK encrypted under a KEK. | Ciphertext integrity, key reference, KEK lifecycle, and IAM. |
| **Key handle/reference** | Usually not raw secret, yet sensitive metadata. | KMS key ARN/ID or PKCS#11 URI. | Maintain integrity; do not treat a reference as usage authorization. |
| **Password/pepper/seed** | Can be extremely sensitive. | Keystore passphrase, pepper. | Never store plaintext alongside the keystore; never log. |

**A private key can leak without any file named "key"**: applications may hold keys in `.env`, YAML, environment variables, databases, memory dumps, backups, or CI/CD artifacts. Assessments must trace the **secret's full path**, not just file extensions.

## 4. Identifying Formats: PEM, DER, PKCS#8, and PKCS#12

### 4.1. PEM and DER Are Representation Formats, Not Security Policies

**DER** is a binary encoding for ASN.1 structures; **PEM** is typically a Base64 text wrapper with headers and footers. Merely being in "PEM format" **does not indicate whether a file is encrypted or not**.

Common header examples:

Typical identification labels in the header/footer of a PEM block are:

| PEM Label | Typical Content |
| --- | --- |
| `PUBLIC KEY` | Public key represented as SubjectPublicKeyInfo. |
| `PRIVATE KEY` | Unencrypted PKCS#8 private key. |
| `ENCRYPTED PRIVATE KEY` | Encrypted PKCS#8 private key; the protection algorithm still must be verified. |
| `RSA PRIVATE KEY` | Traditional PKCS#1 RSA private key format. |
| `EC PRIVATE KEY` | Traditional SEC1 EC private key format. |
| `CERTIFICATE` | X.509 certificate, not a private key. |

These labels are **structural identifiers**, not proof that the file is properly protected or from a trusted source.

Distinguish:

- `BEGIN PUBLIC KEY` typically represents a **SubjectPublicKeyInfo** structure.
- `BEGIN PRIVATE KEY` typically represents an unencrypted **PKCS#8 PrivateKeyInfo**.
- `BEGIN ENCRYPTED PRIVATE KEY` indicates an **EncryptedPrivateKeyInfo** structure, though actual protection strength depends on the PBE algorithm, KDF, password strength, and passphrase storage.
- `BEGIN RSA PRIVATE KEY` may be a traditional **PKCS#1 RSA private key**; `BEGIN EC PRIVATE KEY` is typically SEC1 EC encoding. These **are not identical to PKCS#8** despite using PEM headers.
- `BEGIN OPENSSH PRIVATE KEY` is a different format for SSH tools; it may or may not have passphrase protection depending on configuration.

**Never rename extensions or swap header strings to "convert key formats."** Conversion must properly understand key structure, algorithms, encryption layers, and providers.

### 4.2. Format Selection Table

| Format | Typical Content | Protection Capability | When to Consider |
| --- | --- | --- | --- |
| **PEM public key/certificate** | Public key or X.509 chain. | Confidentiality not required; authenticity must hold. | Distributing verification keys, TLS chains. |
| **Unencrypted PKCS#8 PEM** | Plaintext private key in Base64 structure. | No encryption inside the file. | Only with strong external boundaries and formal approval. |
| **Encrypted PKCS#8** | Private key encrypted via PBE or suitable mechanism. | Depends on KDF, cipher, passphrase, and implementation. | File-based private key storage when policy permits export. |
| **DER** | Binary ASN.1 encoding of certs/keys. | DER itself is **not** encryption. | Protocols or APIs requiring binary encoding. |
| **PKCS#12 (`.p12`/`.pfx`)** | Keystore containing private keys, cert chains, and possibly secret entries per provider. | Password-based protection/integrity per configured algorithms. | TLS keystores, Java ecosystem, controlled private-key/cert exchange. |
| **JKS** | Legacy Java KeyStore format. | Older mechanisms; should not be default for new designs. | Legacy Java systems requiring compatibility and migration. |
| **JCEKS** | Proprietary/legacy Java keystore supporting some secret key entries. | Protection depends on provider; review against current policy. | Legacy situations; avoid defaulting for new systems. |
| **OpenSSH private key** | Personal/host SSH key. | Can be encrypted with passphrase depending on format/config. | SSH clients/agents, host administration. |
| **JWK/JWKS** | Keys represented in JSON; JWKS usually holds public keys. | Plain JSON is not encryption. | Distributing public verification keys; private JWKs must be protected separately. |
| **PKCS#11 object handle** | Reference to a key object inside a module. | Key can reside in an HSM with no raw secret file in the app. | Sensitive keys requiring a hardware boundary. |

**PKCS#12 does not automatically mean "maximally strong"**: you must inspect the provider's protection algorithms, password strength, tool versions, file permissions, and where secrets are loaded. A keystore with password `changeit` or a passphrase sitting right next to the file remains a major risk.

### 4.3. Public JWK Differs from Private JWK

A **JWKS** used to publish public verification keys should contain only **public** components. Exposing private key fields such as `d` on a public endpoint is a **critical incident**. Conversely, a public JWK must not be trusted merely because it has `kty`, `kid`, `n`, or `x` fields; verifiers must validate **the issuer and key source**, allowed algorithms, and trust policies.

## 5. Threat Model: How Do Attacks on Key Files Happen?

| Scenario | What the Attacker Has | Consequence | Appropriate Controls |
| --- | --- | --- | --- |
| Read via misconfigured permissions | Read access on the secret file. | Exposure of private key/DEK/HMAC. | ACLs, owner/service account, file encryption-at-rest. |
| Steal backup/snapshot | Copy of disk/backup without external KEK. | Can offline brute-force passphrase; immediate exposure if plaintext. | Encrypted key files, separated KEK, backup encryption. |
| Compromise workload | Code execution under the key-using app's identity. | Can read the file or call legitimate `Sign/Decrypt`. | Runtime isolation, least-privilege IAM, pre-crypto authorization, detection. |
| Compromise host root/admin | Control of the running OS. | Can read files/RAM/credentials or modify binaries. | HSM/KMS to reduce export, privilege segmentation, hardening; never rely solely on `chmod`. |
| Modify file/metadata | Write access to file, alter key reference, or swap public key. | Key substitution, DoS, impersonation, or cross-tenant errors. | Signed/AEAD metadata, trusted registry, trusted deployment. |
| Rollback to old file | Replace new file with an older valid version. | Reactivates revoked keys or stale policies. | Monotonic versioning, anti-rollback at trusted source, auditing. |
| Accidental commit to repo/image | Access to source repo, CI artifacts, or image registry. | Secrets propagate widely and are hard to revoke. | Secret scanning, exclude secrets from builds, rotate upon exposure. |
| Symlink/path race | Ability to modify directory/path or swap symlinks. | Service reads/writes wrong file, overwrites/substitutes keys. | Trusted directories, symlink checks, atomic writes, path validation. |
| Log/debug leaks | Read access to logs, telemetry, crash dumps. | Secrets appear outside the keystore. | Never print raw keys, protect dumps/logs, minimize RAM copies. |
| Loss of file or KEK | Disk, KMS, account, or HSM failure. | Unable to decrypt data/backups. | Approved replicas/backups, restore drills, dependency inventory. |

**`chmod 600` protects only under a model where the attacker lacks owner/root privileges and has no other access path.** It cannot stop all scenarios. Similarly, **full-disk encryption (FDE)** helps when a drive is lost or powered off, yet once the volume is mounted and the OS is running, accounts with read permissions can still read plaintext files.

### 5.1. Must Protect Confidentiality, Integrity, and Availability

- **Confidentiality:** only authorized principals know the private/secret key or can invoke the cryptographic capability.
- **Integrity/authenticity:** no one can swap private/public keys, alter `kid`/key IDs, change permissions, or tamper with ciphertext bytes and have the system still accept them.
- **Availability/recoverability:** the system can recover keys needed to read historical data without granting unbounded permissions.
- **Accountability:** know who requested, provisioned, read, rotated, or destroyed key files; keep logs trustworthy enough for investigation.

An encrypted file lacking **tamper/rollback protection and key provenance** can still cause severe failures. AEAD protects ciphertext and AAD integrity, yet **does not automatically prevent rollback** if an attacker substitutes an older valid ciphertext sharing the same context.

## 6. OS-Layer File Protection

### 6.1. File and Directory Permissions on Linux/Unix

Example service account model:

```text
/etc/myservice/keys/
    owner: root
    group: myservice
    directory mode: 0750 or stricter per threat model

/etc/myservice/keys/identity.p12
    owner: root
    group: myservice
    file mode: 0640 if group needs read, or 0600 for a dedicated owner

Workload:
    runs as minimal identity
    has read access only to needed files
    cannot modify the key file or containing directory
```

This is an **illustrative layout**, not a rigid instruction to apply identical paths and modes everywhere. Key directories must control **search/traverse** permissions; in particular, **write** permission on a directory can allow replacing entries or symlinks even when the file itself is read-only.

Tools such as `chown`, `chmod`, POSIX ACLs, SELinux/AppArmor, and systemd sandboxing can be applied per environment. Mode `0400` may complicate service reloads if ownership is misconfigured; **choose permissions based on actual principals**, not simply a "safe-looking" number.

### 6.2. On Windows

Windows uses **NTFS ACLs and access tokens**, not POSIX mode bits directly. Grant permissions to specific service accounts or service SIDs; avoid overly broad groups like `Everyone` or directories with uncontrolled inherited ACLs. Platform features like **DPAPI** may be evaluated, though recoverability, roaming/service identity, and the threat model must be verified.

Do not assume `Files.setPosixFilePermissions` works on every filesystem Java runs on. POSIX sample code requires a separate design for Windows ACLs and cloud mounts.

### 6.3. Path and File Operation Principles

- **Avoid world-readable files** and avoid giving workloads write access to key directories when they only need to read.
- Use **application/admin-managed paths**; never build filenames from unvalidated client input.
- Never follow **untrusted symlinks** when opening secret files; verify parent directories and guard against substitution between check and read.
- When creating new files, apply **permissions atomically at creation time** if the API/OS supports it; never create a world-readable file and `chmod` afterward.
- When updating, write to a **temporary file in a trusted directory**, flush as needed, and perform an **atomic rename/move** per filesystem capabilities; handle failures/crashes before flipping pointers.
- Never overwrite in place a key file actively read by multiple processes; avoid **partial writes**.
- Protect **file write permissions** and registry/trust metadata: attackers need not read a private key if they can substitute the public key or key configuration.
- Do not assume network FS mounts or file sync services guarantee full POSIX atomicity; verify specific storage semantics.

**An atomic move alone does not guarantee safe access** if an attacker can replace directories or plant symlinks at the target. Protect **the entire path hierarchy** and deployment access permissions.

## 7. Encrypting Keys Before Writing to Files

Distinguish three layers:

1. **Filesystem/disk encryption:** protects data on physical media, especially when the volume is locked.
2. **File/keystore encryption:** private/secret keys are encrypted **inside the file contents**, traveling with the file and requiring another secret to open.
3. **KMS/HSM operation boundary:** secrets need **not be exported** into application files; the app sends a key reference and operation request to a key-protection service.

No single layer replaces the other two across all threat models.

### 7.1. Passphrase-Based Encryption

With **encrypted PKCS#8** or **PKCS#12**, keys are protected by a password/passphrase via PBE mechanisms defined by the format and provider. A conceptual model:

```text
Passphrase
   |
   +-- Password-based KDF (salt, cost, algorithm)
              |
              v
      File-encryption key
              |
              v
      Encrypt private-key material + integrity protection
              |
              v
      Encrypted key file
```

Notes:

- Passphrases must have **sufficiently high unpredictability**. If the file is stolen, attackers can attempt offline guessing depending on the protection mechanism.
- KDFs require a salt, adequate cost parameters, and vetted algorithms/modes. **Never build custom encryption using `SHA-256(passphrase)` directly as an AES key.**
- Supported format/provider parameters must be verified in practice; do not assume all PKCS#12 files use identical KDFs/ciphers.
- Keystore passwords **must not be placed in command lines, source code, Dockerfiles, CI logs, or files in the same directory**.
- Environment variables are merely a convenient delivery mechanism, **not a secure vault**; they can leak via process inspection, debugging, crash dumps, or config metadata.
- Once the application opens the keystore, private/secret keys can enter process memory; file encryption does not protect against all runtime compromises.

**Never use `changeit` or sample passwords as production secrets.** If a keystore contains only public certificates, its goals and controls differ from a private key store.

### 7.2. Encryption Using a KEK in KMS/HSM

Instead of relying on human passphrases, a secret file can be protected with a **KEK managed by a KMS/HSM**:

```mermaid
flowchart LR
    DEK["Exportable DEK / private-key material"] --> ENC["AEAD encrypt / key wrap"]
    KEK["KMS/HSM KEK or wrapping service API"] --> ENC
    ENC --> FILE["File: ciphertext + nonce/tag + key metadata"]
    FILE --> LOAD["Authorized recovery process"]
    LOAD --> KMS["KMS/HSM authorization and unwrap/decrypt"]
    KMS --> USE["Use secret per purpose"]
```

Rules:

- The KEK must be protected **separately from the encrypted file**, ideally via a KMS/HSM or explicit key hierarchy.
- The file must record the **actual KEK key ID/version** so readers know which key decrypts the ciphertext.
- Use **authenticated encryption** or an appropriate key-wrapping mechanism; never encrypt using modes lacking integrity and skip authentication.
- **Nonces/IVs are not secrets**, yet must satisfy the scheme's uniqueness rules under the same KEK.
- Metadata governing key type, purpose, tenant, version, and wrapping key must be **cryptographically bound** via AAD/MAC/signatures per protocol.
- KMS IAM restricts who can unwrap and when; the application must still verify **permission to read the business object**.
- Do not assume a KMS `Decrypt` API automatically verifies which tenant owns the file without corresponding encryption context/policies.

### 7.3. Wrapped Keys Differ from Plaintext Keys and HSM Private Keys

A **wrapped DEK** in a file can sit alongside data ciphertext without exposing the plaintext DEK. However, if an attacker can also invoke KMS `Decrypt` for arbitrary wrapped DEKs or steal the KEK, the protection boundary weakens.

For **non-exportable private signing keys inside an HSM**, there is typically no file containing the raw private key: files hold only the key handle/URI, provider config, and possibly public keys/certificates. "Backing up the private key" must use **vendor-supported backup/replication**; never force plaintext export for file-storage compatibility.

## 8. Archive Envelopes and Metadata Binding

An encrypted key file must identify **how to decrypt, which key is wrapped, and within what scope**.

An **illustrative** JSON example (not a standardized production format):

```json
{
  "formatVersion": 1,
  "archiveRecordId": "arc-2026-0751",
  "originalKeyId": "billing/dek-v3",
  "keyType": "AES-256",
  "purpose": "decrypt-invoice-archive",
  "tenantId": "tenant-17",
  "encryptionScheme": "AES-256-GCM",
  "wrappingKekRef": "archive/kek-v4",
  "nonce": "<base64url-nonce>",
  "encryptedKeyAndTag": "<base64url-ciphertext-and-tag>",
  "policyVersion": 12,
  "retentionReviewAt": "2029-12-01T00:00:00Z"
}
```

**Note:** a JSON file like this **is not secure merely because it contains these fields**. Critical fields must be authenticated and tampering with purpose, tenant, or key references prevented.

### 8.1. AAD Helps Prevent Key Substitution

When using AES-GCM, stable metadata can be included in **AAD (Additional Authenticated Data)**:

```text
AAD = canonicalEncode(
  "key-file-v1",
  originalKeyId,
  tenantId,
  purpose,
  wrappingKekRef,
  formatVersion
)

EncryptedKeyAndTag = AES-GCM-Encrypt(KEK, nonce, rawKey, AAD)
```

On read, altering `originalKeyId`, `tenantId`, or `purpose` causes the authentication tag to fail when properly bound in AAD. You still need:

- A **trusted registry** verifying the file truly belongs to the requested object/key/version.
- **Authorization** checking actor and tenant, not just the tag.
- **Rollback prevention** via versions/counters or latest-state proof stored at a trusted source; AEAD cannot detect replacement with an **older, valid** record.
- **Size limits and version parsing** to prevent DoS, misparsing, or downgrade attacks.
- **Scheme-compliant encryption behavior**: never reuse nonces under the same KEK; avoid ambiguous custom serialization.

## 9. Java 17: Reading a PKCS#12 Keystore Containing a Private Key

**Java `KeyStore`** accesses keystores through providers. For modern Java systems, `PKCS12` is typically the right format when a file keystore is needed, especially for TLS or storing a private key alongside a certificate chain.

The following example **only reads** an existing `PrivateKeyEntry` and prints the **public key's algorithm**, without logging private keys or printing passwords. Paths and aliases must come from trusted configuration; real applications would receive the passphrase from a secret manager rather than the console.

```java
import java.io.Console;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.security.KeyStore;
import java.util.Arrays;

public final class ReadPkcs12KeyStore {

    static KeyStore.PrivateKeyEntry loadPrivateEntry(
            Path path, String alias, char[] password) throws Exception {
        if (!Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS)) {
            throw new SecurityException("Key store path is not a regular file");
        }

        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(path)) {
            store.load(in, password);
        }

        KeyStore.ProtectionParameter protection =
                new KeyStore.PasswordProtection(password);
        KeyStore.Entry entry = store.getEntry(alias, protection);

        if (!(entry instanceof KeyStore.PrivateKeyEntry privateEntry)) {
            throw new SecurityException("Expected a private key entry");
        }
        if (privateEntry.getCertificate() == null) {
            throw new SecurityException("Missing certificate metadata");
        }
        return privateEntry;
    }

    public static void main(String[] args) throws Exception {
        // Use only fixed/validated paths from configuration.
        Path file = Path.of("secrets", "service-identity.p12");
        String alias = "service-tls";

        Console console = System.console();
        if (console == null) {
            throw new IllegalStateException(
                    "Console required for interactive demo");
        }
        char[] password = console.readPassword("Keystore password: ");
        if (password == null || password.length == 0) {
            throw new SecurityException("Missing password");
        }

        try {
            KeyStore.PrivateKeyEntry entry =
                    loadPrivateEntry(file, alias, password);
            System.out.println("Public key algorithm: " +
                    entry.getCertificate().getPublicKey().getAlgorithm());
            System.out.println("Certificate chain count: " +
                    entry.getCertificateChain().length);

            // Never call entry.getPrivateKey().getEncoded() for printing/logging.
            // TLS apps use keys via provider/KeyManager per policy.
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
```

### 9.1. What the Example Demonstrates

1. `KeyStore.getInstance("PKCS12")` selects the **keystore format**; it does not generate private keys or verify certificate trust.
2. `store.load(...)` parses the file structure and applies provider protections.
3. `getEntry(alias, PasswordProtection)` retrieves the target entry; in practice, **key entry passwords** may need to match the store password depending on format/provider.
4. `PrivateKeyEntry` bundles a private key and certificate chain; **having a certificate** does not make it automatically trusted.
5. `System.console().readPassword` avoids hardcoding passwords in source or arguments; it is unsuitable for most daemons, so production needs **controlled secret injection**.
6. `Arrays.fill(password, '\0')` shortens the lifetime of the app-owned password array, yet **does not guarantee wiping every copy** in the provider/JVM/heap.
7. `Files.isRegularFile(..., NOFOLLOW_LINKS)` is an **illustrative check only**; if an attacker can modify the directory, the file can be swapped between check and open (**TOCTOU**).
8. Loading a PKCS#12 file can still place the private key in JVM RAM; keeping keys **non-exportable** requires an HSM/provider-backed design.

### 9.2. `KeyStore` Does Not Replace Certificate Validation

A TLS application must verify **certificate chains, hostnames, validity, CA/trust anchors, and PKI constraints** per protocol. Simply having a certificate in `.p12` does not mean it should be accepted for any peer.

If a system uses a key pair to sign JWTs, never confuse a **private-key keystore** with a **public-key JWKS**. Verifiers must trust the issuer, algorithm, and key source—never fetch arbitrary public keys from token metadata.

## 10. Java 17: Demonstrating DEK Protection Before Saving to a File

The example below uses **AES-GCM** to protect **an exportable AES-256 DEK** under a **wrapping key/KEK** supplied across a trust boundary. Once written, the file contains a **version header, key ID, KEK reference, nonce, encrypted key, and authentication tag**.

**Scope:** an illustrative utility class for demos/tests; **the KEK is neither generated nor stored in this file** and must come from a secure source (KMS/HSM or an authorized unwrapping service). This is **not** a standardized key file format, nor does it prove multi-node nonce management or backup integrity. The example writes **a new wrapped file only**, without overwriting existing files.

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class EncryptedDekFile {
    private static final int MAGIC = 0x4B465331;  // "KFS1"
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_SIZE = 12;
    private static final int KEY_SIZE = 32;

    record Envelope(
            String originalKeyId, String wrappingKekRef,
            byte[] nonce, byte[] encryptedKeyAndTag) {}

    static byte[] aad(String keyId, String kekRef) throws Exception {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            writeText(out, "file-dek:v1");
            writeText(out, keyId);
            writeText(out, kekRef);
        }
        return buffer.toByteArray();
    }

    static void writeText(DataOutputStream out, String text)
            throws Exception {
        byte[] data = text.getBytes(StandardCharsets.UTF_8);
        if (data.length == 0 || data.length > 256) {
            throw new SecurityException("Invalid metadata size");
        }
        out.writeInt(data.length);
        out.write(data);
    }

    static String readText(DataInputStream in) throws Exception {
        int length = in.readInt();
        if (length <= 0 || length > 256) {
            throw new SecurityException("Invalid metadata size");
        }
        byte[] data = in.readNBytes(length);
        if (data.length != length) {
            throw new SecurityException("Truncated key file");
        }
        return new String(data, StandardCharsets.UTF_8);
    }

    static Envelope protectDek(
            SecretKey dek, SecretKey kek,
            String originalKeyId, String wrappingKekRef) throws Exception {
        byte[] rawDek = dek.getEncoded(); // Only when policy permits DEK export
        if (rawDek == null || rawDek.length != KEY_SIZE) {
            throw new SecurityException("Expected exportable AES-256 DEK");
        }
        try {
            byte[] nonce = new byte[NONCE_SIZE];
            RNG.nextBytes(nonce);
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE, kek,
                    new GCMParameterSpec(128, nonce));
            cipher.updateAAD(aad(originalKeyId, wrappingKekRef));
            return new Envelope(
                    originalKeyId, wrappingKekRef,
                    nonce, cipher.doFinal(rawDek));
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    static void saveNewFile(Path path, Envelope e) throws Exception {
        // Parent directory and ACLs must be pre-created/managed securely.
        // CREATE_NEW prevents overwriting an existing target path;
        // not yet a full atomic-publish/secure-permissions pattern.
        try (DataOutputStream out = new DataOutputStream(
                Files.newOutputStream(path,
                        StandardOpenOption.CREATE_NEW,
                        StandardOpenOption.WRITE))) {
            out.writeInt(MAGIC);
            writeText(out, e.originalKeyId());
            writeText(out, e.wrappingKekRef());
            out.write(e.nonce());
            out.writeInt(e.encryptedKeyAndTag().length);
            out.write(e.encryptedKeyAndTag());
        }
    }

    static Envelope load(Path path) throws Exception {
        // Bound file size to prevent DoS from arbitrary file data.
        if (Files.size(path) > 8192) {
            throw new SecurityException("Unexpected key file size");
        }
        try (DataInputStream in = new DataInputStream(
                Files.newInputStream(path))) {
            if (in.readInt() != MAGIC) {
                throw new SecurityException("Unexpected key file format");
            }
            String keyId = readText(in);
            String kekRef = readText(in);
            byte[] nonce = in.readNBytes(NONCE_SIZE);
            if (nonce.length != NONCE_SIZE) {
                throw new SecurityException("Invalid nonce length");
            }
            int size = in.readInt();
            if (size < 16 || size > 1024) {
                throw new SecurityException("Invalid ciphertext size");
            }
            byte[] encrypted = in.readNBytes(size);
            if (encrypted.length != size || in.read() != -1) {
                throw new SecurityException("Truncated or trailing data");
            }
            return new Envelope(keyId, kekRef, nonce, encrypted);
        }
    }

    static SecretKey recoverDek(Envelope e, SecretKey kek)
            throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, kek,
                new GCMParameterSpec(128, e.nonce()));
        cipher.updateAAD(aad(e.originalKeyId(), e.wrappingKekRef()));
        byte[] raw = cipher.doFinal(e.encryptedKeyAndTag());
        try {
            if (raw.length != KEY_SIZE) {
                throw new SecurityException("Invalid DEK length");
            }
            return new SecretKeySpec(raw, "AES");
        } finally {
            Arrays.fill(raw, (byte) 0);
        }
    }
}
```

### 10.1. Proper Role-Based Usage

- **Writer/provisioning service:** authorized to generate new DEKs and protect them using the **exact KEK**; stores only ciphertext+tag/metadata.
- **Reader/recovery service:** authorized to obtain the KEK under policy and decrypt the **exact historical DEK** after verifying identity/tenant/object.
- **Key registry:** stores actual key IDs, versions, policies, origins, owners, and dependencies; never holds plaintext DEKs.
- **Security/KMS admin:** manages permissions, rotates KEKs, audits, handles compromises, and governs destruction.

### 10.2. Limitations Preventing This Code from Being a Production File Keystore

1. **File permissions:** `CREATE_NEW` prevents naive overwrites, yet the code does not set ACLs atomically at creation, write through a temp file, or perform atomic moves. Files must be created in trusted directories with proper permissions **before the file appears**.
2. **KEK availability:** the class accepts an already-decrypted KEK inside the JVM; real systems should prefer **KMS wrapping APIs** to avoid exporting the KEK, or use providers/HSMs performing operations inside the module.
3. **Nonce uniqueness:** each wrap must use a **non-repeating nonce under the same KEK**. Generating a random 96-bit nonce is an illustration for bounded volume, not proof of infinite safety across all files/nodes.
4. **AAD and identity:** key ID and KEK ref are bound into the tag, yet the code **does not verify actor, tenant, purpose, or registry**. An attacker can still swap the entire file for an older valid envelope unless anti-rollback controls exist.
5. **Races and symlinks:** `Files.size` followed by `Files.newInputStream` is vulnerable to TOCTOU if an attacker controls the directory; protect the path hierarchy and file-opening method.
6. **Memory handling:** `getEncoded()` copies the DEK into a byte array; `SecretKeySpec` may hold a copy. `Arrays.fill` clears some copies yet **cannot guarantee zeroizing the entire JVM/provider**.
7. **Versioning:** magic `KFS1` only identifies the demo format; production needs schema/version migrations, canonical AAD, algorithm allowlists, and explicit error handling.
8. **Atomic updates:** rotation requires creating a new versioned file, verifying it, and **publishing atomically** per filesystem, never overwriting a file actively read by readers.
9. **Tamper tests:** test single-byte tampering, truncation, wrong KEK, wrong key ID, and missing permissions; all must fail safely.
10. **Destruction:** deleting a file does not guarantee erasing copies on SSDs or backups. Plan destruction of **key material and all copies** per policy.

**The example avoids using `String` to hold raw keys** and avoids printing seeds or secrets to logs, yet still requires strict memory and permission management in production.

## 11. File Storage Architecture Combined with Envelope Encryption

In a common design, data is encrypted with a **DEK**, while the DEK is encrypted/wrapped by a **KEK inside a KMS/HSM**:

```mermaid
sequenceDiagram
    participant App as Data writer
    participant KMS as KMS/HSM
    participant File as Protected file/object store
    participant Reader as Authorized reader
    App->>KMS: GenerateDataKey or Wrap(DEK) per API
    KMS-->>App: DEK and wrappedDEK per permissions/provider
    App->>App: AES-GCM Encrypt(data, DEK, nonce, AAD)
    App->>File: Ciphertext + wrappedDEK + key refs + tag
    Reader->>File: Read authorized object
    Reader->>KMS: Unwrap exact wrappedDEK with context
    KMS-->>Reader: DEK per API if authorized
    Reader->>Reader: AEAD Decrypt + verify tag and AAD
```

The data file may contain:

```json
{
  "schemaVersion": 2,
  "dataCipher": "AES-256-GCM",
  "dataKeyRef": "deks/invoice-273",
  "wrappingKekRef": "kms/billing-kek-v4",
  "wrappedDek": "<base64url>",
  "nonce": "<base64url>",
  "ciphertextAndTag": "<base64url>",
  "tenantId": "billing-tenant-17",
  "objectId": "invoice-273"
}
```

This schema is illustrative only. **Critical metadata must be authenticated** via AAD or an equivalent guarantee. Holding `wrappingKekRef` in a file does not grant permission to call the KEK; the app still needs IAM, tenant policies, purpose validation, and auditing.

### 11.1. Rewrapping Differs from Re-encryption

**Rewrap:** changing the KEK wrapping a DEK, usually without re-encrypting the entire payload.

```text
Before: Data ciphertext = AEAD(DEK-v1, plaintext)
        WrappedDEK     = Wrap(KEK-v2, DEK-v1)

After:  Data ciphertext can stay unchanged
        WrappedDEK     = Wrap(KEK-v3, DEK-v1)
```

**Re-encrypt:** generating a new DEK and re-encrypting the data with an appropriate new nonce/tag.

If **DEK-v1 was exposed**, merely rewrapping it under KEK-v3 **does not restore confidentiality** of ciphertexts an attacker already holds. If **KEK-v2 was exposed** and old wrapped DEKs were stolen, the associated DEKs may be compromised. Handle this through **incident response**, not merely replacing files/aliases.

## 12. Containers, Kubernetes, Docker, and CI/CD

### 12.1. Docker Images and Container Runtimes

**Never bake secrets into an image layer** thinking a `rm` in a later layer removes them from history. Image registries, build caches, and artifacts may still retain that data.

Choose runtime secret delivery paths:

- Runtime secret mounts or volumes with strict permission policies.
- Secret manager sidecars/agents if available and securely configured.
- KMS/HSM key references and workload identities when raw private keys need not be exported.
- Authorized init steps writing keystores with proper owners/ACLs, keeping raw secrets out of build layers.

Container isolation **is not an absolute key-protection boundary on its own**; host admins or privileged runtimes can access mounts and memory. Never run workloads with broad privileges just to read a secret file.

### 12.2. Kubernetes Secrets

A Kubernetes `Secret` is an **API resource**; manifest values are typically **Base64-encoded**, **not encrypted**. Verify:

- Encryption at rest enabled for etcd per cluster configuration, plus protected etcd backups.
- RBAC restricted strictly to workloads/namespaces needing the secret.
- Controls over pod creation mounting other secrets, service accounts, and admission policies.
- Mounting secrets as files with appropriate permissions per threat model; avoid passing raw keys on command lines or in logs.
- Secret projections can update asynchronously; applications must **reload/reopen** keystores in a controlled manner.
- Mounts using `subPath` may **not receive automatic Secret updates**; never assume rotation reached every pod.
- Secrets can still exist in process memory, node memory, snapshots, or backups; consider external secrets/KMS/HSM where needed.

Do not assume a new deployment has picked up the new keys if **old pods, old regions, or cached keystores** remain.

### 12.3. CI/CD and Developer Machines

- Never commit `.p12`/`.pem` files containing secrets, `.env` files with keys, or raw private JWKs to source control.
- Enable secret scanning, PR reviews, and strict access controls on artifacts, caches, and runner logs.
- Never pass passwords via command-line args if the OS/tools may capture them.
- Separate production secrets from development; developers should use **dedicated test keys**.
- If a private key is committed and removed in a later commit, **treat it as potentially exposed**; rewriting Git history does not guarantee all forks/caches purged it. Assess and rotate/revoke per impact.

## 13. Rotation: Replacing Key Files Without Breaking the Application

A rotation must separate **physical files**, **key versions**, **data objects**, and **permission states**.

```mermaid
flowchart TD
    A["Key file v1 ACTIVE"] --> B["Generate key version v2"]
    B --> C["Place v2 into protected storage"]
    C --> D["Test load, permissions, cert/public key"]
    D --> E["Distribute v2 to readers/verifiers first"]
    E --> F["Switch writers/signers to v2"]
    F --> G["Forbid new protection with v1"]
    G --> H["Retain v1 for historical decrypt/verify per policy"]
    H --> I["Rewrap / re-encrypt / expire old data"]
    I --> J{"Dependencies and retention finished?"}
    J -->|"No"| H
    J -->|"Yes"| K["Archive or destroy per approval"]
```

### 13.1. Use New Versioned Files Instead of Overwriting

Example keystore files:

```text
service-identity-v3.p12
service-identity-v4.p12

Trusted deployment config:
    activeSigningKeyVersion = v4

File v3:
    no new Sign operations
    retained only if authorized historical need exists
```

An **atomic rename/symlink switch inside a strictly admin-managed directory** can be used, though symlinks pointing to attacker-controlled paths are dangerous. In many designs, **immutable config versions/key IDs** are easier to audit than an alias obscuring the exact target.

### 13.2. Do Not Delete the Old Key Immediately After Deploying v2

For **DEK/KEK**:

- Old ciphertexts require the exact DEK/KEK version.
- Cold backups may still hold DEKs wrapped under KEK v1.
- Rewrap/migration must be verified with actual restores, not just counting modified files.

For **private signing keys**:

- Stop using private key v1 for new signatures; public verification keys/certificates may still be needed for older signatures.
- JWT verifiers may need to accept old public keys during a policy-defined window covering token TTL, caches, and clock skew.
- Never retain a private signing key indefinitely **merely because verifying old signatures is still needed**.

### 13.3. File State Does Not Equal KMS State

Deleting a `key-ref.json` file does not destroy key material inside KMS. Changing an alias does not stop a workload from calling the old key ID directly if IAM still permits it. Conversely, disabling a KEK in KMS can block historical `Unwrap` calls and render old data unreadable. **Synchronize the registry, IAM, KMS/HSM, and file deployments.**

## 14. Backup and Disaster Recovery for Key Files

**A backup containing ciphertext without the required key** can be useless. Yet backing up raw keys with broad permissions increases leakage risk. Balance confidentiality and recoverability.

### 14.1. Dependency Catalog

```text
Invoices encrypted with DEK-v7
    |
    +--> Wrapped DEK under KEK-v3
               |
               +--> KEK-v3 in KMS/HSM
               +--> KMS policy / role grant / backup recovery process

Older immutable backup:
    Wrapped DEKs under KEK-v2
    -> KEK-v2 is still needed for restore or must be migrated.
```

If an application stores a `.p12` containing a private key to decrypt historical data, backing up `.p12` also requires the passphrase and provider-compatible decryption. Keeping the file while **losing the passphrase or archival KEK** can still cause data loss.

### 14.2. Restore Drills

A restore test must verify:

1. Retrieving the **exact version of the key file or wrapped key** from backup using an authorized actor.
2. Loading and verifying checksums/integrity; checking metadata/key ID and trusted source.
3. Obtaining the wrapping key/passphrase via the approved recovery path.
4. Opening the keystore / decrypting the wrapped DEK and **decrypting sample data with a valid authentication tag**.
5. Reading with wrong tenant, wrong key ref, wrong passphrase, missing permissions, or single-byte tampering must **fail**.
6. Never grant new `Sign`/`Encrypt` permissions to a deactivated private/secret key simply because a restore is occurring.
7. Audits record who acted, when, outcomes, and the recovery environment, without logging raw keys.
8. Clean up temporary secrets and revoke grants once finished.

**Do not merely check that backup files exist.** Periodic restore tests uncover missing KEKs, incompatible keystore formats, or accidentally revoked KMS permissions.

### 14.3. Legal Holds and File Retention

Secret files should not be kept "forever just in case." Yet expiration of the **protection cryptoperiod** does not automatically permit deleting the file if ciphertexts still need to be read. Inventory backups, cold storage, tenants, disaster recovery, retention obligations, and **legal holds** before deletion.

## 15. File Deletion, Crypto-Shredding, and Key Destruction Scope

Deleting a file via standard APIs usually modifies only filesystem metadata, **without guaranteeing all raw key bytes are overwritten**. SSD wear leveling, snapshots, replicas, backups, crash dumps, sync systems, and copies can retain material much longer.

System-dependent approaches:

- **Avoid creating raw key files at all** if KMS/HSM can supply the required capability.
- If files contain **wrapped/encrypted secrets**, manage KEK destruction within exact scope to remove decryption capability, while inventorying **all KEK copies**, DEKs, backups, and caches.
- Use platform-supported, policy-approved **secure deletion/crypto erase** mechanisms when needed.
- Remove copies and credentials created across CI, backups, object stores, and test environments per applicable obligations.
- Record **destruction evidence**: key ID/version, file/ref, system, approvers, actors, timestamps, and outcomes.

**Crypto-shredding** is the strategy of rendering data unrecoverable by destroying key material. It achieves its goal only when no alternate decryption path or uncontrolled key copy remains. Never promise "permanently erased" if the file was copied or the secret was previously exposed.

## 16. Permissions, Auditing, and Incident Response

### 16.1. Sample Permissions Model

| Principal | Should Be Permitted | Should Not Have by Default |
| --- | --- | --- |
| **Provisioning service** | Write new key files or references per approved change. | Read all tenant keys, delete audits. |
| **Runtime reader/signer** | Read designated keystore/DEK file, use key for proper purpose. | Overwrite files, modify policies, export keys unnecessarily. |
| **Key Owner** | Approve purpose, cryptoperiod, retention, and dependencies. | Directly export private keys merely by being owner. |
| **KMS/HSM administrator** | Create/rotate KEKs, configure grants per approval. | Decrypt business data arbitrarily without authorization. |
| **Recovery operator** | Read/unwrap legacy key files under approval, narrow scope, and TTL. | Sign/encrypt new data with old keys. |
| **Auditor** | Read metadata, states, inspect permissions and logs. | Read raw private keys, delete logs, or modify key files. |

An account with permission to **read a private key file** can use that key outside KMS control points. Therefore, read permission on a secret file must be treated as a sensitive **cryptographic execution privilege**, not mere resource read access.

### 16.2. Events to Record

- `KEY_FILE_CREATED`, `KEY_FILE_DEPLOYED`, `KEY_FILE_ROTATED`, `KEY_FILE_RETIRED`.
- `KEYSTORE_LOADED` at an appropriate level, permission/format/password errors, or metadata mismatches.
- `KEY_WRAP`/`KEY_UNWRAP` and all significant KMS IAM decisions.
- `KEY_POLICY_CHANGED`, alias/version changes, ACL modifications, and backup permission changes.
- `KEY_RESTORE_REQUESTED`/`KEY_RESTORE_COMPLETED`, approvals, grant TTLs, outcomes.
- `KEY_DESTRUCTION_SCHEDULED`/`KEY_DESTROYED` along with dependency reviews.
- Spikes in key file reads, inode/hash changes outside change windows, or access by unexpected processes.

Never log **private keys, plaintext DEKs, HMAC secrets, keystore passwords, seeds, credentials, or active tokens**. Logging file paths/tenants/key IDs can also expose sensitive metadata, so control read permissions.

### 16.3. Responding When a Key File Is Exposed

Response workflow:

1. **Scope** where the file leaked, who could access it, and which backups/repositories/images received copies.
2. **Revoke access** and preserve evidence; do not merely delete the file at its primary location.
3. Identify the **key type**, usage, version, protected ciphertexts/objects, and actual extent of exposure.
4. For **private signing keys**: generate a new key pair, stop trusting the old signing source per trust policy, and assess forged signatures.
5. For **DEKs**: replace the DEK and evaluate **re-encrypting data** if confidentiality was threatened; rewrapping alone does not restore confidentiality.
6. For **KEKs**: evaluate impacted wrapped DEKs and ciphertexts; changing the KEK alone does not ensure an attacker lacks older DEKs.
7. For **HMAC secrets**: change the shared secret, coordinate with partners, and assess forgery/replay.
8. Update key inventory, audits, incident references, and appropriate notification obligations.
9. Verify all workloads have migrated keys; inspect logs to confirm no new protections are created with the compromised secret.

**Deleting a commit or changing file permissions after a secret has been taken does not make the old secret confidential again.** Handle it as a **key material compromise**, not merely a filesystem configuration bug.

## 17. File Key Storage Testing Matrix

| Test | Expected Result |
| --- | --- |
| Plaintext private key file placed in public directory | Caught/blocked by policy and deployment checks. |
| PKCS12 file with right password and right alias | Loads successfully for authorized principal. |
| Wrong password/alias/entry type | Fails safely without printing secrets in logs. |
| Actor lacks filesystem permissions | Cannot read file or load keystore. |
| Actor has file read access but lacks business authorization | Crypto operation blocked at business/IAM gate. |
| Encrypted key file tampered by one byte | AEAD/tag or integrity verification fails. |
| File with swapped `tenantId`/`keyId` | Rejected by AAD/trusted registry/authorization. |
| Valid file from an older revoked version | Rejected per anti-rollback/trust policy. |
| Truncated file | Not loaded/not published; error reported. |
| Symlink pointing to untrusted location | Blocked or rejected by path policy. |
| File rotated while reader opens it | Reader sees a consistent version, never a half-written file. |
| New keystore deployed while process caches v1 | Alert raised and controlled reload/restart runs. |
| KMS unavailable when unwrapping | Fails closed with approved DR/exception plan; never creates weak KEKs. |
| Old KEK disabled while backups hold wrapped DEKs | Restore drill catches the dependency before production impact. |
| Private key leaked via repo/CI artifact | Secret scanner/incident runbook catches it; revoked/rotated per scope. |
| File deleted while backups still hold raw keys | Destruction evidence not marked complete while unhandled copies exist. |

Do not test only the happy path "application opens file successfully." The value of testing lies in proving **unauthorized actors cannot obtain secrets**, tampered data is rejected, and valid data remains recoverable after rotation.

## 18. End-to-End Scenario: Java Service Storing Records, Signing JWTs, and Sending Webhooks

A Java system has three needs:

**A. Storing encrypted records**

- Data is encrypted using **AES-256-GCM DEKs** per key scope/nonce policy.
- DEKs are wrapped under a KMS/HSM KEK; files/objects store **wrapped DEK, actual KEK reference, ciphertext, tag, and authenticated metadata**.
- Reader services have business authorization and narrow KMS `Unwrap` permissions; no need to store raw KEKs on the filesystem.
- KEK rotation uses controlled rewrapping; DEK compromise requires considering payload re-encryption.

**B. Signing JWTs**

- The private signing key may reside in a **PKCS12 keystore** if the trust model permits; for higher requirements, use a **non-exportable HSM/KMS**.
- The application never logs private keys and never loads files from attacker-controlled directories.
- Public verification keys are distributed via a trusted JWKS/trust registry; JWT verifiers enforce `alg`, `iss`, `aud`, `exp`, and session policies.
- Expiration of the signing cryptoperiod does not imply immediately deleting the public verification key needed for older tokens.

**C. HMAC webhooks**

- Per-partner HMAC secrets, never committed to configs/repositories.
- Use an appropriate secret manager/mount, key IDs/versions, and bounded overlap during rotation.
- Timestamps/nonces/request IDs must be MAC-protected; receivers enforce anti-replay.
- If the secret leaks, deleting the local file alone does not stop attackers from forging MACs.

### 18.1. Flow of Responsibilities

```text
Security/Key Owner:
    Approves purpose, algorithm, retention, risk, rotation.

KMS/HSM administrator:
    Manages KEK/signing keys in provider, grants, audits, backups.

Provisioning pipeline:
    Delivers encrypted key files or key references over trusted channels,
    verifies permissions, versions, and integrity.

Java workloads:
    Load the right key file/handle, enforce tenant and business permissions,
    use proper cipher/signature schemes, never log keys.

Auditor:
    Inspects permissions, file/alias changes, recovery drills, and key lifecycles.
```

**If a single pipeline can deploy files while also reading secrets, modifying key policies, and deleting audits**, review **separation of duties**: compromising one point could expose or replace the entire data-protection system.

## 19. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Treating PEM/Base64 as encryption. | Private keys can be read directly. | Distinguish encoding, PBE/wrapping, and access control. |
| Storing `BEGIN PRIVATE KEY` in a repository. | Secrets spread to clones, caches, and artifacts. | Block commits, rotate if exposed, manage secrets separately. |
| Using `changeit`/sample passwords in production. | Keystores easily opened if files are stolen. | Strong secrets, delivery channels, and proper KDFs/providers. |
| Storing the passphrase right next to the encrypted file. | One read privilege yields both file and unlock key. | Separate secret/KEK storage boundaries, KMS/secret managers. |
| Relying solely on `chmod` and ignoring root/host compromise. | Privileged attackers still read keys. | Threat model, HSM/KMS, sandboxing, and monitoring. |
| Using FDE and assuming secret files are safe at runtime. | Processes with plaintext read access can still be compromised. | File-level encryption and operation IAM. |
| Failing to check symlinks/path hierarchy. | Attackers swap or redirect files. | Trusted directories, path policies, and safe opening. |
| Overwriting an in-use key file directly. | Partial writes, app errors, or inconsistent key reads. | Versioned files and atomic publish/reload. |
| Encrypting raw keys without authenticating metadata. | Key substitution, cross-tenant confusion. | AEAD AAD, signed metadata, trusted registry. |
| Assuming AEAD tags stop rollback. | Older valid files can still be replayed. | Monotonic versions and trusted state sources. |
| Storing a plaintext KEK beside wrapped DEKs. | Loses most benefits of envelope encryption. | Keep KEKs in KMS/HSM or separate trust boundaries. |
| Putting private keys inside Docker images. | Image layers/caches/registries retain secrets long-term. | Runtime injection, secret-free builds. |
| Treating Base64 Kubernetes Secrets as encrypted. | Secrets exposed via API/etcd/backup permissions. | Encryption at rest, RBAC, secret mounts/KMS. |
| Rotating Secrets without reloading the app. | Pods keep signing/encrypting with old keys. | Controlled reloads and version tracking. |
| Using `subPath` and expecting secret updates automatically. | Updates may never reach mounted files. | Appropriate projection/restart designs. |
| Destroying a KEK once key file v2 deploys. | Older backups with wrapped DEKs still need KEK v1. | Dependency inventory, rewrapping, restore drills. |
| Keeping a private signing key just to verify old JWTs. | Prolongs signature-forgery risk unnecessarily. | Retain public keys/trust evidence when sufficient. |
| Logging raw private keys while debugging keystore loads. | Leaks into logging/monitoring systems. | Log only key metadata and sanitized errors. |
| Deleting a file on SSD and claiming the key vanished. | Backups/snapshots/copies still retain secrets. | Secure/crypto erase per policy and copy scope. |
| Exporting an HSM non-exportable key for "easy backup." | Breaks key boundary; may be unsupported by APIs. | Provider-supported HSM backup/replicas or migration. |

## 20. File Key Storage Design Checklist

1. **Material classification:** does the file contain public certificates, plaintext secrets, encrypted keys, wrapped DEKs, or just key references?
2. **Threat model:** have attackers with file-read, snapshot, root, process, backup, CI, or config-write access been evaluated?
3. **Formats:** are PEM/DER/PKCS#8/PKCS#12/OpenSSH/JWK chosen appropriately and is real encryption understood?
4. **Protection level:** is PBE, KEK/KMS/HSM, file encryption, disk encryption, or a combination needed?
5. **Key hierarchy:** are wrapping KEKs kept separately, with key IDs/versions, backups, and rotation?
6. **ACLs:** are owner/group/ACLs on files and **directory hierarchies** minimal across Windows/Linux/containers?
7. **Write safety:** are files created with restrictive permissions upfront, with symlink checks, atomic publish, and crash safety?
8. **Read safety:** are paths trusted, entry types/aliases/formats validated, and arbitrary client filenames rejected?
9. **Integrity:** do files and metadata use appropriate AEAD/MAC/signatures preventing key substitution and rollback?
10. **Secret injection:** are passphrases/KEKs kept out of repos, Dockerfiles, argv, logs, and adjacent files?
11. **Runtime security:** who can read the file and who can call `Sign`/`Decrypt`? Are business checks enforced?
12. **Tenant isolation:** where are key ID, owner, purpose, environment, and tenant scope enforced?
13. **Crypto operations:** are AEAD tags/AAD, nonce strategies, signing algorithms, and KDFs appropriate?
14. **Key inventory:** are actual key IDs/versions, algorithms, origins, states, cryptoperiods, and dependencies recorded?
15. **Rotation:** are versioned files, reload/restart, key overlap, and stopping new protections with old secrets implemented?
16. **Backup/DR:** are backups secret-safe, are KEK/passphrase recoveries established, and are restore drills tested?
17. **Auditing:** are actors, actions, key IDs, policy versions, approvals, and outcomes logged without raw secrets?
18. **Incidents:** can key-file exposure scopes be traced and rotate/re-encrypt/revoke executed when needed?
19. **Retention:** are backups, snapshots, legal holds, and historical data checked before destruction?
20. **Destruction:** is there evidence of key material destruction across all control domains, not just deleting one path?

## 21. Self-Check Questions

1. Why can a file with a `BEGIN PRIVATE KEY` header expose the entire secret even though its contents look like unreadable Base64?
2. How do PEM and DER differ? Do they automatically encrypt private keys?
3. Distinguish `BEGIN PRIVATE KEY` and `BEGIN ENCRYPTED PRIVATE KEY`; does the encrypted format automatically prevent offline password guessing?
4. What can PKCS#12 store? Why shouldn't legacy JKS/JCEKS be treated as the best default choice for new designs?
5. Why is `chmod 0600` insufficient against a compromised application account or root compromise?
6. How do ACLs on the **key's parent directory** matter if an attacker has write access to the directory while the secret file is read-only?
7. If an attacker can swap a trusted public key file, how can the signature system be compromised even though the private key never leaked?
8. What risk does binding `tenantId`/`keyId` via AAD in an encrypted key file mitigate, and why is anti-rollback still needed?
9. Is storing a wrapped DEK file next to ciphertext wrong or valid? What is the role of the KEK in KMS/HSM?
10. Why does full-disk encryption not block a process authorized to read files while the machine is running?
11. How does Java `KeyStore.getInstance("PKCS12")` differ from `KeyStore.getEntry(...)`? When can private keys still enter JVM memory?
12. In the `EncryptedDekFile` example, why does having `CREATE_NEW` still fall short of full atomic publishing, permissions, and symlink protection?
13. Is a Kubernetes `Secret` protected solely by Base64? When rotating secrets, what must be checked regarding `subPath` and reloading?
14. Why shouldn't raw private keys be placed in Docker images or command-line arguments?
15. When rotating from KEK v2 to v3, when might rewrapping DEKs suffice and when must re-encryption be evaluated?
16. Why can destroying a KEK immediately once v3 begins active use render old backups undecryptable?
17. If a private signing key leaks via a file, does disabling the signer in KMS stop an attacker from signing externally?
18. Why does retaining a public key to verify historical signatures differ from retaining a private key for new signing?
19. Is `Files.delete(path)` sufficient proof that raw keys have vanished from SSDs, snapshots, and backups?
20. What evidence should be preserved when archiving, restoring, rotating, and destroying key files without leaking secrets?

**Key takeaway:** **File key storage is secure only when an organization controls confidentiality, integrity, usage authorization, copies, and the full key lifecycle.** PEM/DER are formats, not security mechanisms; PKCS#12 or encrypted PKCS#8 require sufficiently strong passwords/KDFs and proper file permissions; keys with wide impact typically belong in a KMS/HSM or protected under a KEK in an independent boundary. Combine **least privilege, authenticated encryption, trusted metadata, atomic deployment, key inventory, rotation, restore drills, auditing, and destruction** so key files never become a leak vector or cause historical data to become unrecoverable.
