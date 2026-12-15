# OWASP Cryptographic Storage Cheat Sheet

The OWASP Cryptographic Storage Cheat Sheet is a practical guide on protecting sensitive data at rest using cryptography. It emphasizes identifying data that genuinely requires protection, selecting proven algorithms and libraries, using authenticated encryption modes, managing keys securely, and avoiding building custom cryptographic algorithms.

In cryptographic key management, data encryption is only part of the problem. A system can use strong AES yet still fail if keys are hardcoded in source code, nonces are reused, decryption permissions are overly broad, or backups lose access to keys. Therefore, cryptographic storage guidance must be connected to the key lifecycle, KMS/HSM, envelope encryption, access control, backups, rotation, and auditing.

## 1. Learning Objectives

After completing this lesson, you will be able to:

- Explain the purpose and scope of the OWASP Cryptographic Storage Cheat Sheet.
- Identify which data needs encryption and choose appropriate protective controls.
- Distinguish encryption, hashing, MACs, and digital signatures.
- Select appropriate algorithms, encryption modes, and libraries.
- Properly use AEAD, nonces/IVs, and associated data.
- Design key storage, authorization, rotation, and backups.
- Identify common mistakes such as ECB, hardcoded keys, nonce reuse, and rolling custom crypto.
- Build testing and review workflows for cryptographic storage.

## 2. Role of the OWASP Cryptographic Storage Cheat Sheet

The OWASP Cheat Sheet Series provides concise technical guidance to help development and security teams avoid common implementation pitfalls. The Cryptographic Storage Cheat Sheet focuses on protecting sensitive data stored in applications, databases, files, object storage, or other storage systems.

This is practical guidance—not a cryptographic algorithm, certification protocol, or standalone compliance standard. When applying it, combine OWASP guidance with your threat model, legal requirements, organizational standards, library documentation, and current KMS/HSM configurations.

Core principles:

1. Do not store sensitive data without a business need.
2. Use proven cryptographic algorithms and libraries.
3. Choose the right primitive for the goal: encryption for confidentiality, MAC/signatures for integrity authenticity, hashing for one-way digests.
4. Prefer authenticated encryption to detect tampered data.
5. Separate keys from data and protect keys with appropriate management mechanisms.
6. Restrict key usage permissions, monitor activity, and maintain rotation/recovery plans.

## 3. Start with Data Classification

Not all data requires application-layer encryption. Before choosing an algorithm, determine which data is sensitive, who can access it, the impact of exposure, and where the data resides.

Examples of data that may require protection:

- Personally identifiable information and financial data.
- Tokens, API credentials, client secrets, and authentication data.
- Health data or contractually regulated data.
- Private keys, seeds, secrets, and cryptographic material.
- High-value business data or data subject to regulatory security requirements.

Data classification must cover primary stores and all copies: caches, logs, temporary files, exports, backups, snapshots, replicas, message queues, and analytics environments. Encrypting a database table does not protect a CSV exported to a shared folder.

A simple classification table:

| Data Class | Examples | Reference Controls |
|---|---|---|
| Public | Content permitted for public release | Appropriate integrity and change controls |
| Internal | Configuration without secrets | Access control, risk-based storage protection |
| Sensitive | Customer information, transactions | Encryption at rest/in transit, authorization, and auditing |
| Privileged Secrets | Passwords, tokens, private keys | Secret manager/KMS/HSM, expiration, rotation, and auditing |

Classification levels must reflect the impact if data is exposed or altered. Do not use a generic "encrypted" label to replace defining owners, retention, and access permissions.

## 4. Choosing the Right Mechanism for the Goal

Cryptography provides multiple primitives, each solving a different problem.

| Mechanism | Purpose | Example Usage |
|---|---|---|
| Encryption | Preserve confidentiality; plaintext recoverable using a key | Encrypting records, files, backups |
| Hash | Generate a one-way value for comparison or verification | Content hashes, fingerprints |
| Password hashing | Store passwords in a manner resistant to offline guessing | Argon2id, scrypt, bcrypt, PBKDF2 |
| MAC/HMAC | Authenticate origin and integrity with a shared secret | Authenticating internal messages |
| Digital signature | Authenticate and verify integrity with an asymmetric key pair | Signing artifacts, tokens, documents |

Never encrypt passwords so they can be decrypted back at login. User passwords must be stored using dedicated password hashing with a unique salt and appropriate cost factors. Never use a fast hash function such as plain SHA-256 to store passwords.

Conversely, business data that must be read back—such as account numbers or customer records—may require encryption. One-way hashing does not satisfy data recovery requirements.

## 5. Never Roll Your Own Cryptographic Algorithms

Never design custom ciphers, modes, padding, key exchanges, MAC constructions, or protocols. Custom designs easily fail in subtle details such as nonces, padding oracles, message authentication, key management, and error handling.

Prefer:

- Widely used and actively maintained cryptographic libraries.
- High-level APIs with secure defaults.
- Standard primitives and modes that have undergone public analysis.
- KMS/HSM or secret manager integration for key protection and usage.
- Patched library versions with a vulnerability monitoring process.

Never write your own algorithm to reduce dependencies or save a few lines of code. If you need a primitive unsupported by your current library, evaluate another proven library instead of implementing it yourself.

## 6. Symmetric Encryption Algorithms

Symmetric encryption uses the same secret key to encrypt and decrypt. It is the standard choice for protecting large data due to high performance.

Modern options typically include:

- AES with 128- or 256-bit keys using an appropriate mode.
- ChaCha20-Poly1305 in suitable environments or platforms.

Key length is only one factor. Choosing AES-256 while using ECB, reusing GCM nonces, or storing keys alongside ciphertext still produces an insecure design.

Never use DES or RC4 for new systems. 3DES is deprecated and should not be chosen for new designs. If legacy data must be maintained, establish a migration plan toward modern algorithms and modes.

## 7. Selecting an Encryption Mode

The encryption mode determines how a block cipher processes data larger than one block and its accompanying security properties.

| Mode | Characteristics | Recommendation |
|---|---|---|
| AES-GCM | Authenticated encryption; protects confidentiality and integrity | Popular choice for new designs when nonces are managed properly |
| ChaCha20-Poly1305 | Stream-cipher-based authenticated encryption combined with MAC | Modern choice when supported by library/platform |
| AES-CCM | AEAD, common in certain protocols and devices | Use per verified profiles and libraries |
| AES-CBC | Provides confidentiality only; does not authenticate ciphertext | Use only for compatibility, paired properly with Encrypt-then-MAC |
| AES-CTR | Turns block cipher into stream-like mode; not self-authenticating | Use only with independent MAC and proper counter management |
| AES-ECB | Encrypts each block independently; leaks repeating data patterns | Never use to protect application data |

Prefer AEAD (Authenticated Encryption with Associated Data). AEAD simultaneously encrypts and authenticates both ciphertext and associated data, enabling applications to detect altered data or swapped metadata.

If legacy systems force using CBC or CTR, construct an independent MAC with a separate key and verify the MAC before decrypting using Encrypt-then-MAC. Avoid combining encryption and MAC in arbitrary order. Padding errors or differing responses prior to MAC verification can create padding oracles.

## 8. Nonces, IVs, and Non-Reuse Requirements

A nonce or IV is a parameter accompanying an encryption operation. They usually do not need secrecy, yet must satisfy mode requirements.

For AES-GCM:

- A 96-bit nonce is the standard size.
- Never reuse the same nonce with the same key.
- Nonces must be generated or allocated by a mechanism guaranteeing uniqueness by design.
- Ciphertext must store the nonce for decryption.
- The authentication tag must be preserved intact and verified before using plaintext.

Nonce reuse in GCM can break both confidentiality and integrity, allowing attackers to deduce information or forge tags. In distributed systems, do not assume every process generating random nonces suffices if they share a single key at high request volume. Design unique counters, per-node nonce partitions, or synchronized allocation; enforce per-key usage limits and rotate before exceeding safe limits.

For CBC, IVs must be random and unpredictable as required by the mode. Never use a fixed IV across records. Never reuse IVs in a way that leaks relationships between plaintexts.

An IV/nonce is neither a password nor a key. It may be stored alongside ciphertext, provided formatting stays intact and it is not arbitrarily altered.

## 9. Authenticated Encryption and Associated Data

AEAD provides confidentiality and integrity/authenticity in a single operation. For instance, AES-GCM produces ciphertext and an authentication tag. During decryption, the tag must be verified successfully before the application uses plaintext.

Associated data (AAD) is metadata that is authenticated without being encrypted. AAD can bind ciphertext to:

- Tenant ID.
- Record ID.
- Data type.
- Schema version.
- Usage purpose or record context.

For example, invoice ciphertext generated with AAD containing tenant and invoice ID will fail decryption under different AAD if an attacker copies the ciphertext to another tenant.

AAD is not secret and does not replace authorization. Do not place personal data or secrets inside AAD merely because it is authenticated. Standardize encoding, field ordering, and schema versions so producers and consumers build the exact same byte sequence.

When the authentication tag is invalid, the application must reject the data and never return partial plaintext. Never ignore tag errors or fall back to an unauthenticated mode.

## 10. Example Encrypted Data Structure

A record may store the following fields:

| Field | Purpose | Must Be Secret? |
|---|---|---|
| `ciphertext` | Encrypted data and tag if API combines tag | Can be exposed with access controls |
| `nonce` | Parameter for decryption | No, but must remain intact |
| `algorithm` | Identifies algorithm/mode | No |
| `key_id` | Identifier of key used to encrypt | Usually no |
| `key_version` | Key version | No |
| `aad_schema` | AAD structure version | No |
| `context` | Metadata needed to reconstruct AAD | Depends on fields; avoid sensitive data |

Never store key material alongside the record. `key_id` and `key_version` select the correct key without trying every key in the system. Metadata should be authenticated or sourced reliably so an attacker cannot arbitrarily manipulate key references.

## 11. AES-GCM Example in Java

The following example illustrates encryption using JCA. The key is passed in from a secure key management source; the example does not generate or store key material in source code.

~~~java
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.nio.ByteBuffer;

final class AesGcmStorage {
    private static final int NONCE_LENGTH = 12;
    private static final int TAG_LENGTH_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    static byte[] encrypt(
            SecretKey key, byte[] plaintext, byte[] aad)
            throws GeneralSecurityException {
        byte[] nonce = new byte[NONCE_LENGTH];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE,
            key,
            new GCMParameterSpec(TAG_LENGTH_BITS, nonce)
        );
        cipher.updateAAD(aad);
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        return ByteBuffer.allocate(
            nonce.length + ciphertextAndTag.length
        ).put(nonce).put(ciphertextAndTag).array();
    }

    static byte[] decrypt(
            SecretKey key, byte[] stored, byte[] aad)
            throws GeneralSecurityException {
        ByteBuffer input = ByteBuffer.wrap(stored);
        if (input.remaining() <= NONCE_LENGTH) {
            throw new GeneralSecurityException("Invalid encrypted payload");
        }

        byte[] nonce = new byte[NONCE_LENGTH];
        input.get(nonce);
        byte[] ciphertextAndTag = new byte[input.remaining()];
        input.get(ciphertextAndTag);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE,
            key,
            new GCMParameterSpec(TAG_LENGTH_BITS, nonce)
        );
        cipher.updateAAD(aad);
        return cipher.doFinal(ciphertextAndTag);
    }
}
~~~

This illustrates JCA APIs. Production applications must obtain `SecretKey` via a KMS/HSM or approved key provider, store `key_id`/version with the payload, and handle authentication errors securely. The example uses a random 96-bit nonce; high-volume systems or multi-node deployments sharing one key must design guaranteed non-repeating nonces and enforce usage limits per library/algorithm guidance. Do not substitute this snippet for a production-scale nonce strategy evaluation.

## 12. Asymmetric Encryption and Hybrid Encryption

Asymmetric encryption uses a public key to encrypt or establish secrets and a private key to decrypt or complete the corresponding process. It suits key exchange and certain authentication scenarios, yet is generally inefficient for directly encrypting large data.

The standard design is hybrid encryption:

1. Generate a random DEK using a CSPRNG.
2. Encrypt data using AEAD with the DEK.
3. Wrap the DEK using a public key or managed KEK.
4. Store ciphertext, nonce, tag, encrypted DEK, and key reference.
5. On read, authorize the principal, unwrap the DEK with the private key/KEK, and decrypt ciphertext.

For RSA, use modern padding schemes such as OAEP where appropriate; never use raw RSA or legacy padding in new designs. For systems using key agreement, use proven protocols and libraries with identity authentication and downgrade protection.

Do not use public-key encryption as a substitute for all digital signature requirements. Encryption and signing serve different goals.

## 13. Hashing and Password Storage

A hash is a one-way function not designed to recover original data. When storing passwords, use dedicated password hashing with a unique salt per password and sufficient cost to slow guessing.

Common choices include:

- Argon2id when supported by libraries and environment.
- scrypt.
- bcrypt.
- PBKDF2 with parameters suited to requirements and environment.

Salts do not require secrecy and must differ across passwords. Salts may be stored alongside the password hash. A pepper is an optional architecture-dependent secret; if used, store it separately from the database, such as in a secret manager or KMS.

Never use AES to encrypt passwords and store the decryption key in the same system. When verifying passwords, compare password-hashing results using the library's safe comparison API.

For recoverable data, password hashing is unsuitable; use encryption with proper key management.

## 14. Key Generation and Random Material

Keys must be generated using a cryptographically secure pseudorandom number generator (CSPRNG) or created inside a KMS/HSM using an approved mechanism.

Never use:

- `Math.random()` or PRNGs intended for simulations.
- Timestamps, simple counters, or application names as keys.
- Password hashes or fixed strings directly as keys.
- Default values hardcoded in source code.
- A single key pair shared broadly across unrelated applications.

Key sizes and algorithms must comply with current policy, intended usage, library support, and compatibility requirements. Never truncate or concatenate strings to assemble key bytes. For password-based encryption, use an appropriate KDF rather than using the password directly as an AES key.

## 15. Key Management: Separating Keys from Data

Encryption keys should not be stored alongside ciphertexts inside the same access domain. If an attacker obtains both, encryption may no longer protect the data.

Storage and protection options:

| Mechanism | Role | Considerations |
|---|---|---|
| KMS | Manage key resources, policies, versions, and cryptographic operations | Restrict principals, scope, and operations |
| HSM | Protect key material in a hardware boundary and execute operations | Manage partitions, quorum, backups, and admin permissions |
| Secret manager | Store secrets/credentials and distribute to workloads | Read access control, rotation, and auditing |
| OS keystore / protected file | Store keys on controlled server environments | Protect file permissions, backups, and host admin access |
| Envelope encryption | Use DEKs to encrypt data, KEKs to protect DEKs | Separate DEK usage rights from KEK administration rights |

Do not treat environment variables or config files as vaults. They may serve as delivery mechanisms for passing secrets into a process, yet require strict control over process read permissions, dumps, logs, images, and orchestration platforms.

## 16. Envelope Encryption

Envelope encryption uses DEKs to encrypt data and KEKs to protect DEKs. Applications can encrypt data locally with DEKs while KMS manages KEKs and performs wrap/unwrap operations.

Benefits:

- Reduces KMS calls per data block.
- Separates data keys from key-protecting keys.
- Supports KEK rotation by rewrapping encrypted DEKs.
- Restricts permissions: workloads receive only operations matching their function.
- Generates metadata to trace key IDs and versions.

Envelope encryption does not solve every risk on its own. Plaintext DEKs must be protected in memory, time-bounded, and never logged. DEK caching requires policies on TTL, processed data volume, and key compromise handling.

During KEK rotation, DEKs can be rewrapped if DEKs remain uncompromised. When a DEK is exposed, rewrapping alone is insufficient; generate a new DEK and re-encrypt the data.

## 17. Key Usage Authorization

Permissions for reading metadata, encrypting, decrypting, signing, exporting, rotating, disabling, and destroying must be separated. Never grant full administrative permissions merely because an application needs a single cryptographic operation.

Apply:

- Distinct identity per workload.
- Least-privilege resource scope.
- Only necessary operations allowed.
- Separation of policy administration permissions from key usage permissions.
- Temporary permissions for migration or recovery tasks.
- Independent approval for export, policy changes, or destruction where risk demands.
- Revocation of role bindings when workloads or personnel no longer need access.

For example, a data-writing service may need only encrypt or wrap; only reading services need decrypt or unwrap. Never assume every consumer needs both permissions.

## 18. Rotation, Revocation, and Key Destruction

Keys require a managed lifecycle:

1. Generate the key using an approved algorithm and purpose.
2. Assign owner, metadata, scope, and policy.
3. Grant usage permissions to consumers.
4. Monitor activity and state.
5. Rotate on schedule or upon events.
6. Disable or revoke upon incident or end of need.
7. Retire and destroy once data, backup, retention, and approval criteria are met.

Rotation must account for data encrypted under older versions. Never destroy an older version before verifying that ciphertexts, backups, and archives no longer depend on it or have a recovery path.

If key material is exposed, treat it as a security incident: restrict permissions, generate a new key, assess affected data, and rewrap/re-encrypt according to key type. Merely changing the active version without revoking exposed credentials or permissions is insufficient.

## 19. Backup and Recovery

Backups of encrypted data must preserve sufficient metadata and access to associated key versions. Backing up ciphertext without the needed keys can render data unrecoverable.

Required controls:

- Back up key metadata and policy configurations securely.
- Protect key material backups using KMS/HSM mechanisms and dual control where needed.
- Separate backup administration permissions from business data read permissions.
- Test restores in an isolated environment.
- Verify restored data with checksums or business checks.
- Retain older key versions aligned with backup and archive retention.
- Audit recovery operations and key usage.

Never export key material to ordinary files just to simplify backups. Use backup/restore features designed for KMS/HSM or corresponding key protection procedures.

## 20. Data Storage and Encryption Layers

Encryption at the database, disk, or cloud storage layer can protect against unauthorized access to physical devices or snapshots outside authorized environments. However, while the application and database are running, data may be decrypted for authorized principals.

Application-layer encryption protects specific fields or objects prior to database writes, yet increases responsibility for managing keys, nonces, metadata, and migrations.

Select encryption layers based on your threat model:

| Layer | Protects Well Against | Limitations |
|---|---|---|
| Disk/storage encryption | Device theft, unauthorized raw volume or snapshot access | Does not stop legitimate principals from reading via application |
| Database/TDE | Certain database file or raw backup access scenarios | Database engine still decrypts for authorized queries |
| Application-level encryption | Database operators or dumps see only ciphertext for encrypted fields | Application must manage keys, metadata, and decrypt permissions |
| Field-level encryption | Protecting specific fields | Search, indexing, and business processing become more complex |

Layers can complement each other. Never treat disk encryption as an excuse to skip access controls, auditing, or backup protection.

## 21. Error Handling and Secure Responses

Cryptographic errors must be handled consistently:

- Never return plaintext if the authentication tag or MAC is invalid.
- Never reveal details in error messages that help attackers distinguish padding, valid key IDs, or secret state.
- Never automatically fall back from AEAD to CBC/ECB or weaker modes.
- Never try multiple keys arbitrarily if key reference metadata is missing or invalid.
- Log diagnostic details such as request ID, non-secret key ID, operation, and error category; never log key material or plaintext.
- Separate authorization errors, data errors, provider errors, and configuration errors so operations respond accurately.

If decryption fails, the application should return a protocol-appropriate error while keeping technical details in protected logs. Never ignore tag errors to "attempt reading" data.

## 22. Cryptographic Agility and Compatibility

Cryptographic agility is the ability to swap algorithms, key sizes, providers, or key versions when security requirements change without rewriting the entire system.

Designs supporting agility:

- Store algorithm identifiers and format versions alongside ciphertext.
- Store key ID and key version rather than inferring them from filenames or storage paths.
- Use abstractions or adapters for KMS/HSM.
- Maintain a migration path from legacy to modern algorithms.
- Enforce an algorithm allowlist on reads; reject disallowed algorithms.
- Track dependencies and compatibility across application versions.

Never let incoming data dictate arbitrary algorithm selection without policy enforcement. Algorithm metadata is untrusted input that must be validated against an allowlist.

## 23. Anti-Patterns to Avoid

- Using AES-ECB to encrypt application data.
- Unsafely reusing GCM nonces or CBC IVs.
- Using CBC/CTR without a MAC authenticating ciphertext.
- Using MD5 or SHA-1 for new security designs.
- Using fast plain SHA-256 to store passwords.
- Hardcoding keys, passwords, tokens, or private keys in source code.
- Storing keys next to ciphertext or in the same unprotected backup.
- Using a single key for multiple unrelated purposes.
- Rolling custom algorithms, padding, or protocols.
- Logging plaintext, secrets, or key material in logs, traces, and exceptions.
- Encrypting only the database while overlooking exports, caches, logs, and backups.
- Failing to store the key version or nonce needed for decryption.
- Destroying old keys before completing migration and restore verification.
- Granting broad decrypt or export permissions to every workload.

## 24. Testing Cryptographic Storage

Tests must verify both correct behavior and rejection of invalid inputs:

1. Valid data encrypts and decrypts back to the original plaintext.
2. Modified ciphertext, invalid tags, or mismatched AAD must be rejected.
3. Nonces are generated per the designed mechanism and never reused.
4. Key ID/version is stored and selected accurately on read.
5. Principals lacking decrypt or export permissions are denied.
6. Rotation does not break reading historical data.
7. Backup/restore works with the required key versions.
8. Logs contain no plaintext, key material, or credentials.
9. Provider errors and timeouts do not cause fallback to weak algorithms.
10. KMS/HSM audit events record principal, operation, key ID/version, and outcome.

Integration tests should run against test KMS/HSM resources and production-like policies. Unit tests may use fake providers for application logic, but never replace verifying real provider semantics.

## 25. Example Secure Storage Architecture

Suppose a Customer Profile service stores sensitive identification numbers:

1. The workload authenticates using workload identity.
2. The application asks KMS to generate a DEK or obtain one via envelope encryption.
3. The plaintext DEK is used in memory to encrypt the data field with AES-GCM.
4. The application constructs AAD from tenant ID, record ID, and schema version.
5. The database stores ciphertext, nonce, key ID/version, and AAD metadata.
6. The encrypted DEK is stored with the record or metadata, never the plaintext DEK.
7. On read, the application checks user and workload permissions before requesting unwrap/decrypt.
8. The application verifies the GCM tag against the exact AAD before returning data to the business layer.
9. KMS logs audit events; the application logs request ID and business outcome without plaintext.
10. KEK rotation rewraps DEKs; DEK rotation re-encrypts per policy.

~~~mermaid
flowchart TD
    A[Application workload] --> B[Authenticate and authorize]
    B --> C[Request DEK operation]
    C --> D[KMS or HSM: protect KEK]
    D --> E[Plaintext DEK in protected process memory]
    E --> F[AEAD encrypt/decrypt with AAD]
    F --> G[(Database: ciphertext, nonce, key reference)]
    D --> H[Audit event]
    B --> H
    F --> H
~~~

This architecture illustrates how cryptographic storage coordinates with key management. Real-world implementations must bound DEK lifetime in memory, manage caches, restrict KMS permissions, and protect metadata.

## 26. OWASP Cryptographic Storage Checklist

- [ ] Data is classified and all copy locations are identified.
- [ ] Sensitive data is stored only when business-justified.
- [ ] Right primitive chosen for goal: encryption, password hashing, MAC, or signature.
- [ ] Proven and updated cryptographic libraries are used.
- [ ] AEAD such as AES-GCM or ChaCha20-Poly1305 is preferred where appropriate.
- [ ] ECB, DES, RC4, or deprecated algorithms are avoided in new designs.
- [ ] Legacy CBC/CTR uses Encrypt-then-MAC and secure error handling.
- [ ] Nonces/IVs satisfy mode requirements and are never reused.
- [ ] AAD is standardized and excludes unnecessary sensitive data.
- [ ] Keys are generated using a CSPRNG or KMS/HSM.
- [ ] Key material is separated from ciphertext and protected by appropriate KMS/HSM/secret manager.
- [ ] Key ID, version, owner, purpose, and policy are clearly defined.
- [ ] Encrypt/decrypt/sign/export/rotate permissions follow least privilege.
- [ ] Rotation, revocation, backup, and recovery are implemented and tested.
- [ ] Logs exclude plaintext, secrets, and key material.
- [ ] Integrity, authorization, rotation, and restore tests are in place.
- [ ] A migration plan exists away from legacy algorithms or formats.

## Conclusion

The OWASP Cryptographic Storage Cheat Sheet emphasizes that cryptographic data protection must begin with data classification and selecting the right primitive, followed by algorithm, mode, and implementation details. For recoverable data, prefer authenticated encryption and proper nonce/IV management; for passwords, use dedicated password hashing; for integrity and authenticity, choose suitable MACs or signatures. Keys must be securely generated, separated from data, permission-restricted, and managed across a lifecycle covering rotation, backup, recovery, and destruction. KMS/HSM, envelope encryption, auditing, and testing transform algorithm choices into an operational, verifiable secure storage system.
