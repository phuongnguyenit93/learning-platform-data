# Credential Storage

A credential is information used by a user, application, or service to prove identity or access rights. Examples include passwords, API tokens, client secrets, database passwords, SSH keys, TLS certificates, and cryptographic keys. **Credential storage** is how a system creates, stores, provisions, uses, rotates, and revokes this information.

Not every credential should be stored the same way. Login passwords must be stored as password verifiers so the system can verify without recovering the original password. High-entropy API tokens often only need a stored hash for validation. A client secret that a service must read back needs to be stored in a secret manager or encrypted via an appropriate key management mechanism. High-value private keys and encryption keys should be managed in a protected keystore, KMS, or HSM as required.

In cryptographic key lifecycle management, credential storage is the control layer ensuring secrets are granted only to the right identity, for the right purpose, at the right time, with every access and change auditable.

## 1. What is a credential and which types need storing?

"Credential" is a broad concept. Before choosing a storage approach, determine what the credential is used for and whether the system needs to recover the original value.

| Credential type | Examples | Appropriate storage |
|---|---|---|
| User password | Web or application login password | Dedicated password hashing/KDF; store verifier, salt, and parameters |
| API token or personal access token | System-issued bearer token | Generate with strong randomness; store hash and metadata if verification only is needed |
| Recoverable service secret | Database password, OAuth client secret, third-party service credential | Secret manager or encrypted secret store with access control |
| Private key | TLS private key, SSH private key, signing key | Protected keystore, KMS, or HSM; restrict key export |
| Symmetric key | AES key, HMAC key | KMS/HSM or key management system; envelope encryption may be used |
| Certificate and public key | X.509 certificate, public key | Can be stored and distributed publicly, but origin and integrity must be verified |

Two design-deciding questions are: **Does the system only need to verify the credential or retrieve its original value?** and **Is the credential a cryptographic key that must perform cryptographic operations directly?** Answering these two questions properly avoids storing plaintext passwords, unnecessarily encrypting verifiers, and placing critical keys into application databases.

## 2. Design principles for credential storage

A secure credential storage system should follow these principles:

- **Store as little as possible:** store only credentials needed for business operations; do not collect or replicate secrets unnecessarily.
- **Choose storage by purpose:** passwords use one-way verifiers; recoverable secrets use secret managers or encryption; cryptographic keys use key management systems.
- **Deny access by default:** only authenticated and authorized identities may read or use a credential.
- **Least privilege:** each service may access only the exact secrets, operations, and environments required.
- **Minimize lifetime:** prefer short-lived credentials, expiring tokens, and automatic renewal mechanisms.
- **Separate secrets from source code and regular data:** never embed secrets in source code, repositories, images, logs, or deployment documentation.
- **Auditing and traceability:** record who or which service created, read, modified, rotated, or revoked a credential.
- **Maintain a recovery plan:** protect backups, test recovery, and define how to handle lost or exposed secrets.

Disk or database encryption is a useful protective layer, but insufficient if the same process can read both ciphertext and the decryption key. Access permissions must be separated, encryption keys protected, and identities allowed to request decryption strictly limited.

## 3. Storing user passwords using password verifiers

For login passwords, the application does not need to recover the original password. During registration or password change, the system computes a password verifier using a dedicated algorithm and stores the verifier along with the salt, algorithm, version, and cost parameters.

At login, the application runs the same algorithm with the user-entered password and verifies the output against the stored verifier format. If valid, the application issues a session or expiring token; it never needs to store the plaintext password.

Common options include:

| Algorithm | Operational characteristics |
|---|---|
| Argon2id | Memory-hard; generally the preferred choice for password hashing when vetted libraries and platform support exist |
| scrypt | Memory-hard, increasing memory cost per password attempt |
| bcrypt | Includes a cost factor; must handle implementation length limits and encoding rules properly |
| PBKDF2 | Based on HMAC and iteration count; broadly supported, useful in certain Java environments and compatibility requirements |

Every password record requires a unique salt. Salts are not secrets and can be stored alongside the verifier. A pepper can be used as an additional secret stored separately from the database, such as in a secret manager or HSM. A pepper does not replace a salt and requires a rotation and recovery plan.

Never store plaintext passwords, reversibly encrypted passwords, or single fast hashes like SHA-256 for login authentication. Fast hashes make offline password guessing far cheaper. Never use a user's encryption key or API token as a password verifier.

## 4. Storing API tokens and bearer credentials

API tokens are typically system-generated random strings sent by users or services in every request. If a token has sufficiently high entropy and the system only needs to verify it, a hash can be stored instead of the original token.

A common implementation pattern:

1. Generate the token via a CSPRNG with sufficient random length, e.g., 32 bytes.
2. Encode the token as URL-safe Base64 for convenient transmission in HTTP headers.
3. Return the token to the user or service exactly once; never write plaintext tokens to logs.
4. Store a prefix or public identifier for record lookup and store the token's hash for verification.
5. On incoming requests, use the prefix to locate the record, hash the presented token, and compare securely against the stored hash.
6. Check token status, expiration, scope, audience, and permissions before executing business logic.

Example generating a token and storing its hash in Java:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

public final class ApiTokenSupport {
    private static final SecureRandom RANDOM = new SecureRandom();

    public record IssuedToken(String value, String prefix, byte[] hash) {}

    public static IssuedToken issue() throws Exception {
        byte[] randomBytes = new byte[32];
        RANDOM.nextBytes(randomBytes);

        String token = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(randomBytes);
        String prefix = token.substring(0, 8);
        byte[] hash = MessageDigest.getInstance("SHA-256")
                .digest(token.getBytes(StandardCharsets.US_ASCII));

        java.util.Arrays.fill(randomBytes, (byte) 0);
        return new IssuedToken(token, prefix, hash);
    }

    public static boolean verify(String presented, byte[] storedHash)
            throws Exception {
        byte[] candidate = MessageDigest.getInstance("SHA-256")
                .digest(presented.getBytes(StandardCharsets.US_ASCII));
        return MessageDigest.isEqual(candidate, storedHash);
    }
}
```

In this example, `value` is returned only once; the database stores only `prefix` and `hash`. Because the token is randomly generated with 256 bits, SHA-256 hashing does not suffer from the weaknesses of hashing human-chosen passwords. If a token has low entropy or is user-chosen, an appropriate password hashing/KDF is required or the design must be changed so tokens are randomly generated.

In large systems, HMAC with a separately held pepper can be used to strengthen resistance if an attacker only obtains the token hash database. Compare hashes using an appropriate constant-time method; never compare secret strings with logic that stops at the first mismatching byte. Never store tokens in HTTP logs, traces, analytics, exceptions, or support systems.

## 5. Storing recoverable service secrets

Some credentials must be read back so an application can connect to other services, such as database passwords, OAuth client secrets, SMTP credentials, or vendor API access keys. For this category, one-way hashing is unsuitable because the application needs the actual value to authenticate.

Prefer storing these secrets in a dedicated secret manager. The application authenticates to the secret manager using a workload identity, service identity, or short-lived credential, then retrieves only the secrets it is permitted to use. Never store a single master password in configuration allowing all services to unlock the entire secret store.

If forced to store secrets in a database or file store, encrypt them using envelope encryption:

1. Generate a random DEK to encrypt the secret with AEAD.
2. Use a KEK managed in a KMS/HSM to wrap the DEK.
3. Store the ciphertext, wrapped DEK, nonce, tag, key ID, algorithm version, and metadata.
4. Grant decrypt or unwrap permissions strictly to the exact workload needing the secret.
5. Audit unwrap/decrypt operations, without logging the secret value.

```mermaid
flowchart TD
    A[Workload identity] --> B[Secret manager / KMS authorization]
    B --> C[Read authorized secret]
    C --> D[Application uses in memory]
    E[KEK in KMS/HSM] --> F[Unwrap DEK]
    F --> G[DEK decrypts secret]
    G --> D
    H[Ciphertext + wrapped DEK + metadata] --> G
```

If a secret manager already provides encryption, authorization, auditing, and rotation, use those built-in capabilities rather than building a custom encryption layer. Encrypting with a KMS also does not protect a secret from a process that already holds decrypt permissions; runtime hardening and least-privilege workload permissions remain necessary.

## 6. Storing private keys and cryptographic keys

TLS private keys, signing keys, AES keys, and HMAC keys must be managed according to their cryptographic roles. Never store plaintext keys in business tables or ordinary configuration files.

| Key type | Typically suitable management |
|---|---|
| TLS private key | Protected keystore or HSM; restrict read and sign/handshake permissions |
| Signing private key | HSM/KMS if high protection is required; grant signing permission by identity and purpose |
| AES/DEK | KMS/HSM or envelope encryption; never log key values |
| KEK/master key | KMS/HSM, separated administrative permissions, controlled backup and recovery |
| Public key/certificate | Can be stored in data stores or distribution repositories, but signature and trust chain must be verified |

Java `KeyStore` can store `PrivateKeyEntry`, `SecretKeyEntry`, and `TrustedCertificateEntry`. A keystore password protects loading the store or entries depending on format/provider; it does not turn a file into an HSM and does not protect keys from a process already authorized to read and decrypt them.

For keys requiring non-extractability, consider generating and keeping keys inside an HSM or an HSM-backed KMS service. The application invokes sign, decrypt, or unwrap operations via API/provider without needing to extract private keys outside the protective boundary, where supported by the service and algorithm.

## 7. Schema for storing credential metadata

Databases often need to store metadata to manage permissions, expiration, and status. For password verifiers or API tokens, the table can hold the verifier/hash value. For recoverable secrets, the table should hold only a reference to the secret manager or ciphertext encrypted per design.

Illustrative conceptual schema:

```sql
CREATE TABLE credential_record (
    credential_id      VARCHAR(64) PRIMARY KEY,
    owner_id           VARCHAR(128) NOT NULL,
    credential_type    VARCHAR(32) NOT NULL,
    public_prefix      VARCHAR(16),
    verifier_or_hash   VARCHAR(512),
    secret_reference   VARCHAR(512),
    key_id             VARCHAR(128),
    scopes             VARCHAR(2048),
    created_at         TIMESTAMP NOT NULL,
    expires_at         TIMESTAMP,
    last_used_at       TIMESTAMP,
    revoked_at         TIMESTAMP,
    version            INTEGER NOT NULL
);
```

This is an illustrative schema; data types and scope representation must be adapted to the target database engine. Never name a column `verifier_or_hash` and store plaintext secrets in it. For recoverable secrets, `secret_reference` should point to a secret manager; if storing ciphertext in the database, maintain dedicated columns/metadata for ciphertext, nonce, wrapped DEK, and key version.

Important metadata includes owner, credential type, purpose, scopes, creation/expiration timestamps, last-used timestamp, revocation status, and version. Never store plaintext credential values in metadata or audit records.

## 8. Access control and workload identity

Credential storage must verify the requester's identity before granting a secret. For applications running on cloud or container platforms, prefer workload identities or platform identity mechanisms rather than baking a long-lived access key into an image.

Access control must restrict by:

- **Identity:** which service account or workload may access.
- **Resource:** which specific secret or key may be read.
- **Operation:** read-only, create new version, rotate, unwrap, decrypt, or sign.
- **Environment:** development, staging, and production must be separated.
- **Time:** permissions and credentials should be time-bound and revocable.
- **Context:** workload, namespace, project, network, or other platform conditions.

Do not grant secret manager administrative permissions to every application merely because it needs one secret. Separate roles for secret creators, approvers, operators, and consuming workloads when sensitivity warrants it. For key export or master key recovery operations, dual control or multi-party approval may be required.

## 9. Delivering credentials safely into Java applications

Applications must fetch credentials at runtime from a secret manager or platform-provided secret delivery mechanism. Exact integration depends on the vendor, but the workflow should include these steps:

1. Authenticate the workload using platform identity.
2. Request the specific authorized secret by name or version.
3. Verify that the secret exists, matches the expected version, and is still active.
4. Pass the secret to the consuming component while minimizing copies and memory lifetime.
5. Clear application-owned `char[]` arrays or buffers when no longer needed.
6. Never write secrets into logs, exceptions, metric labels, traces, or crash reports.

Example modeling an interface to decouple the application from secret manager vendors:

```java
import java.util.Optional;

public interface SecretProvider {
    Optional<char[]> readSecret(String secretName, String version);
}
```

The `SecretProvider` implementation uses the platform's official SDK or provider to authenticate the workload and read the secret. Avoid writing custom secret manager encryption, authentication, or rotation protocols when an official supported SDK exists.

When passing secrets into JDBC libraries or HTTP clients, verify whether the library retains credential copies and whether it supports credential rotation without restarting the application. For periodically rotated secrets, design pool/connection refreshes so new connections use new credentials and old connections close gracefully.

## 10. Preventing credential leaks in pipelines and runtime

Credentials can leak in many places outside the database:

- Source code, Git commits, pull requests, issues, and accidentally committed `.env` files.
- Container images, build artifacts, packages, layers, or CI caches.
- Environment variables, command-line arguments, and process details readable by authorized processes or users.
- Application logs, HTTP access logs, traces, metric labels, exceptions, and telemetry.
- Heap dumps, core dumps, crash reports, debug endpoints, and session recordings.
- Backups, snapshots, database clones, temporary files, and developer workstations.

Never bake secrets into Dockerfiles, source code, or images. Avoid passing secrets via command-line arguments because arguments can appear in process listings or logs. Environment variables are not always exposed, yet can surface in diagnostics, crash dumps, process inspection, or be inherited by child processes; use them only when protected adequately by the platform and no better mechanism exists.

Prefer workload identity paired with a secret manager to fetch short-lived credentials at runtime. If file injection is required, use protected mounts with minimal filesystem permissions and appropriate temporary storage. Secrets in process memory can still be extracted by malware or users with debug privileges; restrict process privileges and harden hosts/containers.

In CI/CD, prefer federation or OIDC so pipelines receive short-lived credentials. Never share one long-lived production access key across all jobs. Masking secret values in logs does not substitute for avoiding printing secrets in the first place.

## 11. Rotation, expiration, and revocation

Credentials require an owner, an expiration, and a replacement workflow. Rotation reduces the window during which an exposed secret can be used, though improper rollout can cause service outages.

A secure rotation workflow typically includes:

1. Create a new credential or key version.
2. Grant workload access and update the secret manager.
3. Allow a controlled transition period if old and new credentials must work concurrently.
4. Update applications, connection pools, clients, or dependent services.
5. Verify new requests succeed with the new credential.
6. Revoke the old credential once confirmed no workloads rely on it.
7. Audit and close legacy sessions/connections per policy.

For API tokens, a new token can be issued, both tokens permitted for a short window, clients migrated, and the old token revoked. For database passwords, coordinate updates between the database and application to avoid downtime. For signing private keys, account for certificates, key IDs, previously created signatures, and long-term verification requirements.

Revocation must take effect promptly. If a credential is exposed, revoke it immediately within system capabilities, invalidate related sessions or tokens, inspect access logs, and assess whether data keys require rotation. Never wait for natural expiration once compromise indicators appear.

## 12. Backup, recovery, and incident response

Credential backups may be needed to restore services, yet copies are also sensitive assets. Backups require encryption, access control, version control, auditing, and retention limits. If backups contain ciphertext, ensure KEKs and recovery metadata remain available per policy.

Periodic recovery drills should verify:

- The exact required secret or key version can be restored.
- The recovery identity holds least privilege and proper approvals.
- Applications can use the credential after restoration.
- Audits record the recovery operation and actor.
- Old copies are handled according to retention and destruction policies.

When a credential is exposed, identify the credential type, owner, permission scope, exposure window, and dependent systems. Then revoke or rotate it, invalidate sessions, review logs, check for anomalous access, and assess impact on protected data. If an encryption key is exposed, identify which data was encrypted under that key and plan re-encryption or risk remediation per policy.

Never merely delete a secret from the current repository and assume the incident is closed. Secrets may linger in Git history, forks, caches, artifacts, images, backups, and logs. Revoke the credential first, then remediate lingering copies per response procedures.

## 13. Credential storage evaluation checklist

- Classify credentials: password, API token, service secret, private key, symmetric key, or public certificate.
- Determine whether the system needs a verifier/hash or needs to recover the secret value.
- Store passwords using dedicated password hashing with unique salts and upgradeable parameters.
- Ensure API tokens have high entropy; store only hash/prefix if reading the token back is unnecessary.
- Store service secrets in a secret manager or as ciphertext encrypted via envelope encryption with a separate KEK.
- Manage cryptographic keys in a protected keystore, KMS, or HSM according to sensitivity.
- Enforce workload identity and least privilege per secret, operation, and environment.
- Ensure no credentials exist in source code, Git, images, logs, traces, command lines, or artifacts.
- Maintain owner, scope, version, expiration, last-used tracking, rotation, and revocation.
- Protect backups and test recovery workflows.
- Enable access auditing and anomalous-access alerts; keep secret values out of logs.
- Maintain incident playbooks for compromised passwords, tokens, service secrets, or cryptographic keys.

Credential storage is more than placing a secret string into an encrypted location. Proper design starts with classifying credentials and intended usage, picking the right verifier or secret store, restricting accessing identities, and maintaining rotation, auditing, backups, and revocation throughout the lifecycle. For high-value cryptographic keys, connect credential storage to KMS/HSM and overall key management policy.

## References

- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [NIST SP 800-57 Part 1 Rev. 5: Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
- [NIST SP 800-63B-4: Authentication and Authenticator Management](https://csrc.nist.gov/pubs/sp/800/63/b/4/final)
- [Java SE API: `KeyStore`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/KeyStore.html)
