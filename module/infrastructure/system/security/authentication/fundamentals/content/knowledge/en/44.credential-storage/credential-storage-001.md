# Credential storage

**Credential storage** is how a system creates, stores, retrieves, protects, rotates, and revokes data used to prove identity or access rights. Credentials can be password verifiers, refresh tokens, API keys, TOTP seeds, recovery codes, private keys, or device-bound keys/certificates. Each type has different characteristics: some only need to be stored for comparison during verification; others must be recoverable for signing, decryption, or generating authentication codes; and others should reside in secure hardware and never be exported in plaintext.

Secure credential storage design begins with the question: **what does the system need to do with the credential after receiving it?** If it only needs to verify a password, store a salted password hash rather than a decryptable password. If it needs to reuse a TOTP seed or client secret, encrypt it with a separately managed key. If it needs to sign with a private key, prefer keeping the key in an HSM, Secure Enclave, or Android Keystore. If a credential has high entropy and only needs matching, store a hash/fingerprint instead of the raw value.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module helps learners understand identity authentication from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery, while also modeling trust boundaries and preventing phishing, replay, and login abuse. In the **Credential Storage** chapter, this lesson presents principles for selecting storage mechanisms based on credential type, threat model, and operational lifecycle.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish among password verifiers, bearer tokens, shared secrets, private keys, public keys, and certificates.
2. Choose between hashing, encryption, secure hardware storage, and a secret manager based on how the credential is used.
3. Explain salts, password hashing, peppers, and why passwords must not be stored in plaintext or reversible encryption.
4. Design storage for refresh tokens, API keys, client secrets, TOTP seeds, recovery codes, and session IDs.
5. Describe envelope encryption, KMS/HSM, key hierarchy, and rotation.
6. Apply least privilege, workload identity, separation of duties, and auditing to secret reads.
7. Protect credentials in logs, crash dumps, backups, CI/CD, runtime environments, and mobile devices.
8. Build processes to provision, distribute, use, rotate, revoke, and destroy credentials.
9. Handle incidents when a database, secret manager, device, or private key is compromised.
10. Design tests proving credentials are not stored or used across improper trust boundaries.

## 2. A credential is not a single data type

The term credential is often used for many kinds of information. Proper storage depends on whether the system needs to verify, send, sign, decrypt, or simply look up that credential.

| Credential type | Examples | Typically appropriate storage | Why |
| --- | --- | --- | --- |
| Password | Login password | Dedicated password hashing with a unique per-account salt | The server only needs to verify the password; it does not need to recover the original password. |
| High-entropy bearer token | Refresh token, random session ID | Hash or keyed fingerprint if only matching is needed; encryption if it must be resent verbatim | Reduces risk if the data store is read. |
| API key | Partner integration key | Store hash of the secret portion; display the secret once | The server needs to verify the key, not read the secret back. |
| Reusable shared secret | TOTP seed, OAuth client secret | Authenticated encryption using a separately managed key | The server must retrieve the secret to compute codes or authenticate the client. |
| Private key | Signing key, DPoP key, device key | HSM, Secure Enclave, Keychain/Keystore; prefer non-exportable | Needs to perform signing operations, usually without exporting the key externally. |
| Public key | WebAuthn credential public key | Store directly alongside metadata | A public key is not a secret; it is used to verify signatures. |
| Certificate | X.509 public certificate | Store directly; protect integrity and chain metadata | A certificate typically contains a public key and identity info, not a private key. |
| Recovery code | One-time recovery code | Hash each code and mark as consumed | Only needs to verify the submitted code; each code can be used only once. |
| Biometric template | Fingerprint/face template | Managed by the OS or authenticator | Applications should not collect or store biometric templates themselves. |

Do not apply a single rule like "encrypt everything" or "hash everything." Password hashing requires a slow algorithm, a salt, and proper configuration. Random token hashing can use a fast cryptographic hash because tokens have high entropy. TOTP seeds require encryption because the server must reuse the seed to verify codes. Private keys should remain in a secure execution boundary when supported by the architecture.

## 3. Modeling trust boundaries

Before choosing a technology, map the credential's path and identify where plaintext can be observed.

~~~mermaid
flowchart TD
    U[User / Device] -->|Enters or generates credential| C[Client / Mobile App]
    C -->|TLS, required credential| A[Authentication Service]
    A -->|Hash or encrypted secret| D[(Credential Database)]
    A -->|Encryption / decryption request| K[KMS / HSM]
    A -->|Audit metadata, no raw secret| L[Audit / Security Monitoring]
    K -->|Key operation| A
    D -->|Encrypted backup| B[(Encrypted Backup)]
    S[Secret Manager] -->|Short-lived secret / workload identity| A
    A -->|Access token| R[Resource Server]
~~~

Trust boundaries to evaluate:

- **Client/device:** may be lost, rooted/jailbroken, infected with malware, running a debug build, or backed up unintentionally.
- **Network:** may be eavesdropped on, modified, or redirected if TLS, certificate validation, or endpoint trust is misconfigured.
- **Application runtime:** processes may hold plaintext credentials in memory during use.
- **Credential database:** may be read, modified, deleted, or restored from backup by users with overly broad permissions.
- **KMS/HSM/Keystore:** protects key material and cryptographic operations; still requires controlling who can invoke operations.
- **Secret manager:** stores and issues secrets to workloads; it is itself a high-privilege system.
- **Logs/telemetry/analytics:** often accessible to many people and systems; never turn them into a credential store.
- **Build/deploy pipeline:** source code, artifacts, CI variables, and deployment configurations can leak secrets.

Explicitly document:
1. Who creates the credential?
2. Who is permitted to read or use the credential?
3. Does the credential ever need to be output in plaintext?
4. Where does plaintext exist, and for how long?
5. When a credential is compromised, where can it be revoked?
6. Do backups, replicas, and logs contain the credential or a copy of it?
7. Does database administrative access simultaneously grant permission to decrypt secrets?

The goal is to minimize the number of components that can see raw secrets and reduce how long credentials exist in a usable form.

## 4. Password storage: store verifiers, not passwords

When a user registers or changes a password, the server needs to store a password verifier. Upon login, the server receives the password over a secure channel, runs the same hashing procedure, and compares it against the stored verifier.

### 4.1. Dedicated password hashing

Use a password hashing function designed to resist offline password guessing, such as Argon2id. Other options may include scrypt, bcrypt, or PBKDF2 in environments with compatibility/compliance requirements. Select an algorithm according to current security guidance, library capabilities, and system requirements; never write your own hash function.

A password hash must include:
- **Random, per-password salt:** prevents two accounts with the same password from having the same verifier and reduces the effectiveness of precomputed lookups.
- **Work factor/cost:** makes each password guess consume significant resources; Argon2id also includes memory cost and parallelism.
- **Algorithm and parameter metadata:** stored alongside the verifier so configuration can be upgraded in the future.
- **Safe comparison:** use the library's verification API; avoid writing custom comparisons that are prone to bugs.
- **Rehash when needed:** after successful password verification, upgrade parameters if the verifier uses an outdated configuration.

A salt is not a secret. It can be stored alongside the password hash. Salts must be generated using a CSPRNG and never arbitrarily reused across passwords.

Example password verifier storage format:

~~~text
account_id
password_hash = encoded_argon2id_verifier
password_changed_at
password_hash_updated_at
~~~

The encoded verifier format typically includes the algorithm name, parameters, salt, and digest. Use a library capable of parsing and verifying that format; do not manually split strings to guess parameters.

### 4.2. Why not use plain SHA-256 for passwords?

SHA-256 is a fast cryptographic hash suitable for many integrity and fingerprinting purposes, but it is far too fast when used directly for storing passwords. An attacker with a copy of the database can test massive numbers of passwords at high speed. Dedicated password hashing functions make each guess cost more time and/or memory, raising the cost of offline cracking.

Do not use:
- Plain SHA-256(password).
- MD5 or SHA-1 for storing passwords.
- Password + salt concatenated and hashed in a single fast pass.
- A single static salt shared across all accounts.
- Reversible password encryption "so passwords can be emailed back to users."

If a user forgets their password, use a verified reset/recovery workflow. There is no legitimate reason for support staff to read back a user's original password.

### 4.3. Pepper

A pepper is an additional secret used during password verification, kept separate from the password database, such as in a KMS/HSM or secret manager. If implementing a pepper:
- Do not store the pepper in the same database as the verifiers.
- Restrict which service identities are allowed to use the pepper.
- Have a versioning and rotation plan.
- Understand how to handle old password verifiers during pepper transitions.
- Do not invent a custom cryptographic scheme; follow guidance from a vetted library or architecture.

A pepper does not replace salts, password hashing functions, rate limiting, or MFA. If the pepper is exposed alongside the database, its added benefit may be lost.

### 4.4. Cost configuration and upgrades

There is no single parameter set suitable for every system. Benchmark on production-like hardware, choose a cost level that fits latency and capacity budgets, and test DoS resilience under high concurrent login traffic. Enforce input length limits and rate limits before or around hashing operations to prevent attackers from exhausting CPU/RAM.

When upgrading hash configurations:
1. The user logs in with their password.
2. The server verifies using the stored parameters.
3. If the old parameters are weaker than the current policy, the server rehashes the password with the new configuration.
4. Atomically update the verifier.
5. Record version metadata without logging the password.

## 5. Storing bearer tokens, session IDs, and API keys

Random high-entropy tokens differ from passwords. If the server only needs to verify a token submitted by a client, it can store a hash/fingerprint instead of the raw token.

### 5.1. Refresh tokens and session IDs

A common design:
- Generate tokens using a CSPRNG with high entropy.
- Display/issue the raw token to the client only once.
- Store a hash or keyed fingerprint along with necessary metadata.
- When receiving a token, compute its fingerprint and look up the record.
- Verify issuer/client/subject/scope/expiry/revoked state and token family.
- When rotating, mark the old token as used or revoked; issue a new token and update lineage.
- Never write raw tokens to logs, audits, or exceptions.

If the system needs to resend the token to another component after issuance, hash-only storage is insufficient; evaluate whether the token can be passed directly within the transaction or must be stored encrypted in a server-side vault.

### 5.2. API keys

An API key often has a prefix/public identifier part and a random secret part. The prefix enables record lookup without hashing against every key; the secret serves as the bearer credential.

Illustrative format example:

~~~text
sh_live_<public-prefix>.<random-secret>
~~~

The database can store:
- key ID or prefix.
- owner/service account.
- hash of the secret.
- scopes/permissions.
- created_at, expires_at, last_used_at, revoked_at.
- allowed environment or binding metadata if applicable.

Display the raw API key only at creation time. If a user loses a key, generate a new key and revoke the old one; do not provide a button to reveal a hashed secret. Each integration should have its own key for independent revocation and auditing. Avoid sharing a single key across multiple services, users, or environments.

### 5.3. Hash or HMAC fingerprint?

For sufficiently random tokens, a standard cryptographic hash is typically sufficient to store a verifier. HMAC with an out-of-database pepper/key can reduce lookup matching if the database is compromised, but adds key management dependencies. Choose one consistent approach with versioning and rotation capability. Do not use fast hashes for passwords; do not use slow password hashes for random tokens unless there is a specific reason.

## 6. Reusable secrets: authenticated encryption

Some secrets must be recoverable for server use: TOTP seeds, OAuth client secrets, shared keys, or sensitive private configuration. In these cases, storing a hash does not meet requirements. Encrypt them using an authenticated encryption algorithm via a vetted library, and manage the encryption key separately from the database.

### 6.1. Encryption at rest and authenticated encryption

Authenticated encryption provides both confidentiality and integrity. If ciphertext is tampered with, decryption must fail rather than return untrusted data.

Use a standard library with a current authenticated encryption algorithm such as AES-GCM or ChaCha20-Poly1305 according to your environment and implementation guidelines. Do not roll your own encryption modes, padding, nonce generation, or key derivation. Nonces/IVs must obey per-key uniqueness requirements and algorithm limits.

Each encrypted record should store the metadata needed for decryption:
- ciphertext.
- nonce/IV.
- authentication tag if not bundled into the format.
- key ID or key version.
- algorithm/version identifier.
- associated data reference if applicable.

Never store the encryption key alongside the ciphertext in the same database or the same backup. If an attacker obtains both, encryption at rest no longer protects the data.

### 6.2. Envelope encryption

Envelope encryption uses a Data Encryption Key (DEK) to encrypt data; the DEK is encrypted/wrapped by a Key Encryption Key (KEK) managed by a KMS/HSM.

~~~mermaid
flowchart LR
    A[Secret plaintext] --> B[DEK]
    B --> C[Authenticated encryption]
    C --> D[Ciphertext + nonce + tag]
    B --> E[Wrap DEK]
    E --> F[KMS / HSM KEK]
    D --> G[(Credential DB)]
    E --> G
    F -. unwrap only for authorized workload .-> E
~~~

General flow:
1. An authorized workload requests the KMS to generate or use a DEK.
2. The DEK encrypts the secret using authenticated encryption.
3. The DEK is wrapped using the KEK.
4. The database stores the ciphertext, nonce/tag, wrapped DEK, and key version.
5. When needed, a workload with a valid identity requests the KMS to unwrap the DEK.
6. The workload decrypts in memory, uses the secret, and clears plaintext when no longer needed.

Benefit: KEK rotation can rewrap DEKs without re-encrypting every payload, depending on KMS capabilities. However, plaintext still appears in the workload's memory during use; runtime access must be protected.

### 6.3. Associated data

Authenticated encryption can bind unencrypted but authenticated associated data (AAD), such as credential ID, tenant ID, secret type, or schema version. During decryption, the AAD must match what was used during encryption; if a record is moved to another tenant or its metadata is altered, authentication will fail.

Do not put secrets or sensitive PII into AAD expecting it to be encrypted. AAD is generally visible in storage or protocols.

## 7. KMS, HSM, and key management

A KMS/HSM manages key material and performs certain cryptographic operations according to policy. They do not automatically make a system secure if every service has permission to decrypt every secret.

### 7.1. Distinctions

- **KMS:** a service managing keys, policies, key versions, auditing, and encryption/decryption/signing operations.
- **HSM:** secure hardware designed to protect key material and perform cryptographic operations within a hardware boundary.
- **Secret manager:** a store for managing and distributing secrets such as database passwords, API credentials, certificates, or sensitive config.
- **Secure Enclave/Android Keystore:** device platform mechanisms that protect keys and may provide device-bound cryptographic operations.

A single product may combine several roles. Read the security model and limitations of the specific service rather than relying solely on product names.

### 7.2. Key hierarchy and separation of duties

Design a clear key hierarchy:
- Root/master keys protected inside a KMS/HSM.
- KEKs used to wrap DEKs.
- DEKs used to encrypt data or record groups.
- Token/certificate signing keys with dedicated purposes and scopes.
- Strict separation across development, staging, and production keys.

Apply separation of duties:
- Database operators do not automatically have permission to decrypt.
- Application runtimes are only permitted to invoke necessary key operations.
- Key administrators do not need permission to read business data.
- Break-glass access requires approval, time bounds, and auditing.
- Do not share a single key across encryption, signing, and all environments if purposes can be separated.

### 7.3. Key lifecycle

Keys have a lifecycle:
1. Generate or import under a controlled process.
2. Activate and attach purpose, owner, environment, algorithm, and policy.
3. Distribute via KMS/identity mechanisms; restrict export.
4. Use with least privilege and auditing.
5. Rotate on schedule or upon compromise events.
6. Disable/deactivate when no longer used for new issuance.
7. Re-encrypt/rewrap necessary data.
8. Revoke/destroy according to retention and recovery policies.

Do not delete an old key before knowing which data still requires decryption. Prematurely destroying a key can render backups unrecoverable. Conversely, keeping keys indefinitely increases the impact if a key is compromised. Establish approved retention, legal hold, and destruction workflows.

## 8. Storing TOTP seeds, recovery codes, and MFA credentials

A TOTP verifier requires the shared secret to compute time-based codes, so the server must protect the seed in a reusable way. Never store seeds in plaintext in the database.

### 8.1. TOTP seeds

When a user enrolls in TOTP:
1. The server generates a seed using a CSPRNG.
2. Display the QR/provisioning URI only within an authenticated enrollment flow.
3. The user scans it with an authenticator app.
4. The server verifies a valid TOTP code before activating MFA.
5. The server encrypts the seed using envelope encryption and stores the key version.
6. The server restricts which service identities can decrypt the seed.
7. When the user replaces an MFA device or performs account recovery, enforce a seed revocation/rotation workflow.

A TOTP seed is a shared secret; if an attacker obtains the seed, they can generate valid codes within the active time window. Never put QR codes, provisioning URIs, or seeds into logs, analytics, support tickets, or screenshots. Never redisplay the seed after enrollment completes unless through a secure re-enrollment flow.

### 8.2. Recovery codes

Recovery codes should:
- Have sufficiently high entropy, generated randomly via CSPRNG.
- Be displayed only once upon creation.
- Store verifiers as hashes; raw codes do not need to be stored.
- Be single-use and marked consumed atomically.
- Support rotating the entire set upon user request or suspected exposure.
- Trigger notifications when a recovery code is used if policy permits.

Do not use short, sequential, or personal-info-based recovery codes. Rate-limit and monitor code attempts.

### 8.3. WebAuthn/passkeys

In WebAuthn, the server stores the credential ID, public key, sign counter/metadata, and account binding according to the protocol. The private key is held by the authenticator/platform authenticator; the server never receives or stores passkey private keys.

This clearly illustrates the principle of **storing on the right side**:
- The server stores the public key to verify assertions.
- The authenticator keeps the private key for signing.
- The client does not export the private key merely for server storage.
- Biometrics or PINs unlock the authenticator per platform mechanisms; the server receives assertions, not biometric templates.

## 9. Private keys and certificates

Private keys and certificates often go together, but serve different roles:
- A private key is a secret used for signing or decryption.
- A public key can be shared.
- A certificate is a CA-signed structure binding a public key to an identity/attributes under policy.

### 9.1. Storing private keys

Prefer:
- HSM or cloud KMS signing operations for server-side keys.
- Secure Enclave/Keychain or Android Keystore for device-bound keys.
- Non-exportable keys when the application only needs to sign and the platform supports it.
- Separate key purposes; do not share signing and encryption keys without an explicit design.
- Access control, user presence, or biometric gating for sensitive operations where appropriate.

If a private key must be exported for backup/migration, require an encrypted workflow, recipient controls, retention, and auditing. Never send private keys over email/chat or commit them to a source repository.

### 9.2. Certificate storage

Public certificates can be stored in a database or filesystem because certificates themselves are not secrets. However, you must:
- Validate the chain, issuer, validity, key usage, and extended key usage.
- Track expiry and renewal.
- Bind the certificate to the correct private key reference.
- Check revocation/status per policy and system capabilities.
- Never treat an unexpired certificate alone as sufficient to authenticate every request; still verify trust chain, purpose, identity mapping, and authorization.

Do not confuse a certificate with a private key file. A bundle/container may hold both a certificate and a private key; inspect its contents before storing or distributing it.

## 10. Credential storage on mobile and browser

### 10.1. iOS

Use Keychain Services to store appropriate credentials/secrets. Choose the accessibility class based on device lock requirements, background access, and UX. Consider non-synchronizable items for device-bound credentials. For key pairs, prefer Secure Enclave when supported by key type and API.

Never store plaintext tokens in UserDefaults, plists, log files, unprotected caches, or the pasteboard. Do not assume uninstalling the app guarantees Keychain item removal; implement dedicated account removal and credential cleanup.

### 10.2. Android

Use Android Keystore to protect key material. Applications can generate keys in Keystore and use them to encrypt secrets stored in app-private storage. Prefer hardware-backed/StrongBox keys when supported by the device and required by policy. Configure backup/data extraction rules so credentials are not copied unintentionally; test restore behavior on reinstall or device migration.

Keystore protects keys; it does not automatically make all app data hardware-protected. Plaintext tokens can still appear in process memory when the app needs to use them.

### 10.3. Browsers and web applications

For session-based web apps:
- Use authentication cookies with appropriate HttpOnly, Secure, and SameSite flags.
- Store session state in a server-side store if centralized revocation is required.
- Do not place long-lived bearer tokens in localStorage merely for JavaScript convenience.
- If using a BFF, the browser holds the session cookie; the backend holds OAuth tokens and manages them server-side.
- Protect against CSRF, XSS, cookie scope issues, and logout gaps.
- Never send credentials in URL query strings.

If the architecture forces the browser to hold tokens, require a concrete threat model, short lifetimes, XSS defenses, rotation, and appropriate storage. No browser storage API can make a bearer token unusable by malicious script running in the same origin.

## 11. Secret managers and runtime configuration

A secret manager separates secrets from source code and artifacts. Workloads should fetch secrets using short-lived identities or workload identity mechanisms rather than a single static master credential.

### 11.1. Principles

- Never hardcode secrets in source code, test fixtures, Docker images, or packages.
- Never commit real `.env` files to a repository.
- Segregate secrets by service, environment, tenant, and purpose.
- Use workload identity/short-lived credentials wherever possible.
- Deliver secrets to the right runtime, right service, and right timeframe needed.
- Do not grant all developers or workloads list/read permissions across the entire secret store.
- Rotate secrets when personnel, services, environments, or threat models change.
- Audit reads, writes, versions, disables, and deletions.
- Avoid passing secrets via command-line arguments, which can leak in process listings/history.
- Never print secrets in build output or deployment logs.

### 11.2. Are environment variables secure enough?

Environment variables can be useful in certain runtimes, but they are not a secret manager. Values can leak via process inspection, crash dumps, diagnostics, child processes, or deployment configs. If used:
- Restrict who can inspect processes/configurations.
- Avoid dumping the environment into logs.
- Limit lifetime and scope.
- Prefer tightly permissioned file mounts or secret retrieval via workload identity if supported by the platform.
- Never leave secrets inside build artifacts or image layers.

No secret distribution method is completely immune once a process must use the secret. The goal is to narrow permissions, shorten lifetimes, audit access, and maintain rotation/revocation capabilities.

### 11.3. CI/CD

Pipelines must:
- Retrieve secrets from a secret manager using an identity scoped to the job/repository/environment.
- Prefer short-lived federation/OIDC over static cloud access keys.
- Never run untrusted pull request jobs with permissions to read production secrets.
- Mask/redact output, but never rely on masking as the sole control.
- Separate deployment approvals and secret access by environment.
- Revoke runner/job credentials upon completion.
- Scan repositories/history and artifacts for accidentally committed secrets.

If an already-committed secret is discovered, removing the line from source is insufficient: revoke/rotate the secret and assess exposed Git history, forks, caches, artifacts, and logs.

## 12. Access control, auditing, and data minimization

A secure credential store must control both data and operations:
- **Least privilege:** services read or use only the exact credentials they require.
- **Separation of duties:** database operators do not implicitly hold permission to decrypt secrets.
- **Tenant isolation:** one tenant's credentials cannot be looked up or used for another tenant.
- **Purpose binding:** signing keys must not be arbitrarily used for encryption.
- **Short-lived access:** workload identities and store access credentials should be short-lived.
- **Audit:** record actor/workload, secret reference, operation, timestamp, outcome, and policy; never log raw secrets.
- **Alerting:** detect bulk access or anomalies by service, time, or region.
- **Data minimization:** store only genuinely necessary credentials and metadata.

Audit events should use a secret ID/fingerprint that cannot be reversed into a raw credential. Protect audit logs from unauthorized modification/deletion, restrict query access, and set appropriate retention.

## 13. Backups, replication, and disaster recovery

Backups can become an overlooked credential leak vector. If a database encrypts secrets but backups contain plaintext snapshots, the security objective fails.

Design requirements:
1. Encrypt backups with a dedicated key or appropriate KMS policy.
2. Restrict permissions to create, download, restore, and delete backups.
3. Separate database access from backup decryption permissions.
4. Encrypt replicas and log shipping if they carry credential data.
5. Manage key versions so older data remains decryptable within the retention period.
6. Test restores in an isolated environment.
7. After a restore, verify that revoked credentials are not resurrected.
8. Do not use production data containing real secrets in dev/test environments without masking/rotation workflows.
9. Enforce retention and destruction across backups, replicas, exports, and archives.

Critical point: restoring an old snapshot can return revoked tokens or consumed recovery codes to an active state if revocation state is not synchronized. Design a tombstone/revocation ledger or post-restore reconciliation against the authoritative current state.

## 14. Rotation, revocation, and destruction

The credential lifecycle should be explicitly modeled:

~~~mermaid
stateDiagram-v2
    [*] --> Provisioned
    Provisioned --> Active: Bind to owner / activate
    Active --> Rotating: Scheduled or event-based rotation
    Rotating --> Active: New credential verified and committed
    Active --> Revoked: Logout / compromise / owner request
    Rotating --> Revoked: Rotation failure or compromise
    Revoked --> Retained: Audit / recovery retention
    Retained --> Destroyed: Retention expires and approval
    Destroyed --> [*]
~~~

### 14.1. Rotation

Rotation can occur:
- On a schedule based on risk and policy.
- Upon suspected or confirmed credential compromise.
- When personnel/service owners leave a role.
- When changing tenants, clients, environments, or permissions.
- When key algorithms/parameters are no longer adequate.
- When a certificate approaches expiration.

Safe rotation requires controlled overlap:
1. Generate the new credential.
2. Distribute it to authorized workloads.
3. Verify the new credential works.
4. Shift workloads to the new credential.
5. Monitor usage of the old credential.
6. Revoke the old credential.
7. Delete old copies per retention policy.

Do not rotate all secrets simultaneously if doing so could cause an outage; roll out by service/tenant with a safe rollback plan. However, during an active compromise, prioritize containment and rapid revocation over continuity if dictated by the threat model.

### 14.2. Revocation

Revocation must be checked at the point of use. Marking a credential revoked in a database is insufficient if services cache state indefinitely. Define:
- Propagation time to all verifiers/resource servers.
- Maximum cache TTL.
- Behavior when the credential store or KMS is unavailable.
- Cache/event invalidation mechanisms.
- How in-flight requests are handled.
- How to prevent old refresh tokens/sessions from re-activating credentials.

### 14.3. Destruction

When retention expires, delete ciphertexts, wrapped keys, replicas, exports, and backups according to policy. With envelope encryption, crypto-shredding by destroying the key can render data undecryptable, provided you ensure no valid key/backup copies remain and retention obligations are met. Key destruction does not replace deleting metadata or checking external copies.

## 15. Threat model: common credential exposure patterns

| Threat | Impact | Primary controls |
| --- | --- | --- |
| Stolen database dump | Password hashes, token verifiers, or encrypted secrets exposed | Proper password hashing; hash high-entropy tokens; envelope encryption; separate KMS and DB permissions. |
| Secret committed to Git | Credential may be copied persistently | Secret scanning, short-lived credentials, immediate revoke/rotate, audit history/artifacts. |
| Logs/crash dumps containing tokens | Anyone with log access can replay tokens | Source redaction, avoid logging headers/bodies, restrict dumps and telemetry access. |
| Unencrypted backups | Credentials exposed outside production | Backup encryption, access separation, restore testing, and retention. |
| Workload allowed to read all secrets | Lateral movement and large blast radius | Workload identity, per-service secret scope, least privilege. |
| Overly broad key manager policy | Mass decryption/signing possible | Key separation, operation/resource-scoped policies, approvals, and auditing. |
| Lost or rooted mobile device | On-device tokens/secrets risk extraction or misuse | Keychain/Keystore, non-exportable keys, device revocation, short lifetimes, and risk controls. |
| Insider misuse | Credentials read or misused improperly | Separation of duties, JIT access, independent auditing, and alerting. |
| Restoring an old backup | Revoked tokens or used recovery codes may revive | Revocation ledger, post-restore reconciliation, and version/state checks. |
| Unsynchronized rotation | Outage or old credentials remain active | Staged rollout, time-bounded overlap, controlled verification and revocation. |
| Plaintext in memory | Process compromise can extract active credentials | Minimize lifetime, reduce process privileges, avoid extra copies, isolate workloads. |
| TOTP seed or QR exposed | Attackers can generate valid OTPs | Encrypt seeds, one-time enrollment, avoid logging/re-displaying, re-enroll and revoke. |

### 15.1. Credential stuffing and password database theft

Credential stuffing uses passwords leaked from other services to attempt logins. This is an authentication and abuse-control issue, yet credential storage still affects the blast radius if a database is stolen:
- Slow password hashing raises the cost of offline cracking.
- MFA and passkeys reduce reliance on passwords alone.
- Rate limiting and breached-password screening curb online abuse.
- Never store plaintext or reversible passwords.
- Reset/recovery flows must resist takeover and avoid leaking account state.

## 16. Illustrative pseudocode and schemas

The following examples illustrate the flow only. Use vetted password hashing libraries, crypto providers, KMS SDKs, and secret managers; never write custom cryptographic primitives.

### 16.1. Storing a password verifier

~~~text
registerPassword(accountId, password):
    validatePasswordPolicy(password)
    salt = secureRandomSalt()
    verifier = passwordHashingLibrary.hash(
        password,
        algorithm = currentPasswordHashPolicy,
        salt = salt
    )
    storePasswordVerifier(
        accountId,
        encodedVerifier = verifier,
        changedAt = now()
    )
~~~

Upon login:

~~~text
verifyPassword(accountId, candidate):
    record = loadPasswordVerifier(accountId)
    if record is missing:
        performEquivalentWorkIfNeeded()
        rejectGenericAuthenticationFailure()

    valid = passwordHashingLibrary.verify(
        encodedVerifier = record.encodedVerifier,
        candidate = candidate
    )

    if not valid:
        rejectGenericAuthenticationFailure()

    if needsRehash(record.encodedVerifier, currentPasswordHashPolicy):
        updated = passwordHashingLibrary.hash(candidate, currentPasswordHashPolicy)
        compareAndSwapVerifier(accountId, expectedVersion=record.version, updated)

    acceptAuthentication
~~~

Never write candidates, raw passwords, or encoded verifiers to application logs. Generic failures help reduce account enumeration; rate limiting and risk detection remain essential.

### 16.2. Storing a shared secret with envelope encryption

~~~text
storeReusableSecret(secretId, plaintext, purpose, tenantId):
    assert callerMayCreateSecret(purpose, tenantId)

    dataKey, wrappedDataKey, keyVersion = kms.generateDataKey(
        keyEncryptionKey = configuredKek,
        encryptionContext = {
            "secretId": secretId,
            "purpose": purpose,
            "tenantId": tenantId
        }
    )

    nonce = cryptoProvider.generateNonce(dataKey)
    aad = encode(secretId, purpose, tenantId, schemaVersion)

    ciphertext, tag = cryptoProvider.authenticatedEncrypt(
        key = dataKey,
        nonce = nonce,
        plaintext = plaintext,
        associatedData = aad
    )

    store(
        secretId,
        ciphertext,
        nonce,
        tag,
        wrappedDataKey,
        keyVersion,
        purpose,
        tenantId,
        schemaVersion
    )

    clearSensitiveMemoryBestEffort(dataKey, plaintext)
~~~

When used:

~~~text
useReusableSecret(secretId, requestedOperation):
    record = loadSecretRecord(secretId)
    authorizeWorkload(currentIdentity, record.purpose, requestedOperation)

    dataKey = kms.unwrapDataKey(
        record.wrappedDataKey,
        keyVersion = record.keyVersion,
        encryptionContext = record.expectedContext
    )

    plaintext = cryptoProvider.authenticatedDecrypt(
        key = dataKey,
        nonce = record.nonce,
        ciphertext = record.ciphertext,
        tag = record.tag,
        associatedData = record.expectedAssociatedData
    )

    result = performOnlyAuthorizedOperation(plaintext)
    clearSensitiveMemoryBestEffort(dataKey, plaintext)
    audit(secretReference=secretId, operation=requestedOperation, result=result)
    return result
~~~

Clearing plaintext from memory is only best-effort in managed runtimes; garbage collectors, copy-on-write, crash dumps, or runtime internals may retain copies. It is better to minimize copies, restrict process access, and use direct KMS/HSM operations when private key export is unnecessary.

### 16.3. Suggested metadata schema

| Field | Meaning | Is it a secret? |
| --- | --- | --- |
| credential_id | Internal ID | No, but requires access control. |
| subject_id / owner_id | Credential owner | Identity data, requires protection. |
| credential_type | password_verifier, refresh_token, totp_seed, api_key... | No. |
| verifier_hash | Token/password verifier hash | Not a raw secret; still sensitive. |
| ciphertext | Encrypted secret | Holds sensitive value. |
| nonce / tag | Authenticated encryption metadata | Not a key; requires integrity and valid format. |
| wrapped_dek | Wrapped DEK | Sensitive, usable only with KMS policy. |
| key_version | KEK version | No. |
| scopes / purpose | Permissions and intended usage | No, but critical for authorization. |
| created_at / expires_at | Lifecycle timestamps | No. |
| last_used_at | Usage tracking | No. |
| revoked_at / status | Status | No. |
| version / generation | Prevents overwrites/race conditions | No. |

Do not create a single generic table for all credentials if doing so muddles semantics. Password verifiers, encrypted shared secrets, public keys, and token verifiers may require different schemas, indexes, access policies, and lifecycles.

## 17. Lab exercise: designing Credential Storage for StudyHub

**Context:** StudyHub has a web app, a mobile app, a Course API, and an admin portal. Users log in with passwords or passkeys; some accounts use TOTP MFA. The mobile app uses refresh tokens. Some partners integrate via API keys. The backend holds an OAuth client secret and a private key used to sign certain assertions. Credential data resides in a shared database, workloads run across multiple instances, and periodic backups are taken.

Design storage that satisfies:
1. Passwords are stored only as password verifiers using a dedicated algorithm.
2. Refresh tokens and API keys are stored as verifiers/hashes when the server only needs to verify them.
3. TOTP seeds and OAuth client secrets are encrypted using envelope encryption.
4. Private keys are kept in a KMS/HSM or appropriate secure boundary, non-exportable unless required.
5. Passkey server-side storage keeps only public keys and credential metadata.
6. Mobile refresh tokens are stored in OS-managed secure storage.
7. Each service is authorized to read/decrypt only credentials matching its purpose.
8. Database operators do not implicitly have permission to decrypt.
9. Backups, logs, CI/CD, and telemetry contain no raw credentials.
10. Rotation/revocation can propagate to all instances and does not resurrect old credentials upon restore.
11. Processes exist for handling compromised credentials and auditing.
12. Password hashing parameters or KEKs can be updated without losing the ability to verify/decrypt still-valid data.

### 17.1. Design decisions to document

- Credential inventory and how each type is used.
- How verifiers, hashes, ciphertexts, or key references are stored.
- Password hashing algorithm, salt, cost, and rehash policy.
- Token entropy, hash/HMAC strategy, and token family reference.
- TOTP seed encryption, enrollment, and recovery flow.
- Key hierarchy, KMS/HSM policy, DEK/KEK versions, and rotation.
- Workload identity, service-to-secret mapping, and least privilege.
- Mobile Keychain/Keystore, backups, and device revocation.
- Log redaction, audit schema, and retention.
- Backup/restore, revocation ledger, and disaster recovery.
- Incident response for password DB dumps, token leaks, client secret leaks, and private key compromises.

### 17.2. Acceptance test suite

| Case | Expected outcome |
| --- | --- |
| Password registration | Database contains only the password verifier; no original password. |
| Two accounts with same password | Distinct salts produce different verifiers. |
| Password hash using plain SHA-256 | Security tests reject the configuration. |
| Old password verifier with low cost | Successful login can trigger a rehash per policy. |
| Incorrect password submitted | No leakage of password, verifier, or account enumeration via detailed errors. |
| Password database dump | No raw passwords; verifiers use approved algorithm/parameters. |
| Missing pepper or KMS unavailable | System fails safely without falling back to a weak scheme. |
| Stored refresh token | Only verifier/hash or encrypted form as truly needed; raw token does not appear in DB/logs outside policy. |
| Newly created API key | Secret displayed only once; database stores verifier and metadata. |
| Revoked API key | All verifiers/resource servers reject within defined SLA. |
| TOTP enrollment | Seed displayed only during enrollment flow; server stores ciphertext. |
| Tampered TOTP seed ciphertext | Authenticated decryption fails. |
| Compromised TOTP seed | MFA credential can be revoked/rotated and re-enrollment required. |
| Recovery code used a second time | Second attempt rejected; consumed state committed atomically. |
| Passkey registration | Server stores public key/credential ID; receives no private key or biometric template. |
| Private key signing | Authorized workload invokes signing operation; cannot export key if policy is non-exportable. |
| Expired certificate | Renewal/alert triggered; certificate not trusted merely for being in the store. |
| DB operator reads ciphertext | Cannot decrypt on their own without separate KMS permissions. |
| Workload service A reads service B's secret | Authorization denied and audit event recorded. |
| Secret appears in Git or build logs | Secret scanning detects it; revoke/rotate workflow triggered. |
| Secret appears in crash report | Test fails; redaction/diagnostics must strip it. |
| Backup containing credentials | Backup encrypted, access separated, and restore test succeeds. |
| Restoring an old snapshot | Revoked tokens/recovery codes are not resurrected. |
| KEK rotation | DEKs rewrapped or data migrated; valid secrets remain usable. |
| Revoking cached credentials | All instances reject within propagation SLA. |
| KMS outage | System does not fall back to plaintext or hardcoded keys. |
| CI job from untrusted pull request | Cannot read production secrets. |
| Lost device | Sessions/tokens/device keys revoked within proper scope. |
| Audit event | Contains reference, actor, operation, and outcome; no raw credentials. |
| Log redaction | Authorization headers, Cookies, token bodies, passwords, and private keys do not appear. |

### 17.3. Self-assessment questions

1. When should a credential be hashed versus encrypted?
2. Why do password verifiers need a salt and a dedicated password hashing function?
3. How does a pepper differ from a salt, and where should it be stored?
4. Why can random refresh tokens be stored as hashes while TOTP seeds usually must be encrypted?
5. Why should private keys be kept in an HSM/Keystore if only signing is needed?
6. How do certificates and private keys differ?
7. Does passkey server-side storage keep the public key or the private key?
8. How does envelope encryption use DEKs and KEKs?
9. Is database encryption at rest sufficient if the database operator also has decryption permissions?
10. Why must logs, backups, and CI/CD be included in the threat model?
11. How can restoring an old backup resurrect revoked credentials?
12. How does rotation differ from revocation and destruction?
13. Why are environment variables not a secret manager?
14. When an API key is exposed, what must be done beyond deleting the key line from source code?
15. How can you prove each workload can only use credentials for its intended purpose?

**Completion criteria:** Learners can classify credentials based on verification or reuse requirements, select hashing/encryption/secure hardware appropriately, model key hierarchies and access policies, design rotation/revocation/backups, and verify via tests that raw secrets do not leak through databases, logs, CI/CD, or devices.

## 18. Monitoring and incident response

Metrics to monitor:
- Active credentials by type, owner, service, and environment.
- Percentage of credentials nearing expiration or already expired.
- Secret read/decrypt counts by workload, purpose, and key version.
- Failed or anomalous KMS/HSM operations.
- Password rehash counts and percentage of verifiers using legacy parameters.
- Revoked token/API key counts and propagation latency.
- Reuse/replay attempts or rejections after revocation.
- Secret scanning alerts in repositories, artifacts, and CI output.
- Backup restore counts and revocation reconciliation outcomes.
- Access requests denied by policy.

When credential exposure is suspected:
1. Identify the affected credential type, owner, scope, issuer, service, and environment.
2. Block the abused access path; disable or revoke the credential according to scope.
3. Rotate related secrets/keys and update authorized workloads.
4. Revoke token families/sessions/certificates/device bindings as appropriate.
5. Inspect audits, API activity, logs, and backup access across the relevant timeframe.
6. Identify the leak source: Git, logs, database, backup, endpoint, device, CI/CD, or insider.
7. Remove secret copies from the leak source, without treating that as a substitute for revocation.
8. Notify users/partners via verified channels when data or accounts are affected.
9. Verify caches, replicas, and restore paths no longer accept the old credential.
10. Document timeline, impact, decisions, and preventive measures.

Never delete audit evidence during incident handling. Restrict access to evidence and comply with retention rules. If a private signing key is compromised, review tokens/assertions/certificates signed by that key, rotate trust configurations, and notify relying parties according to procedure.

## 19. Common design mistakes

- **Storing passwords in plaintext or reversible encryption:** creates the ability to read back user passwords.
- **Hashing passwords with fast functions:** makes offline brute-forcing drastically cheaper.
- **Reusing a shared salt:** undermines precomputation resistance and enables correlation.
- **Storing the pepper in the same database:** nullifies the benefit of secret separation.
- **Hashing TOTP seeds or client secrets:** the server cannot reuse the shared secret for verification.
- **Encrypting high-entropy tokens when only verification is needed:** adds unnecessary complexity and decryption privileges.
- **Storing raw API keys to redisplay them:** turns the database into a bearer credential store.
- **Placing ciphertext and encryption keys side by side:** attackers can obtain both together.
- **One key for all purposes/environments:** expands blast radius and complicates rotation.
- **Services permitted to read all secrets:** enables lateral movement.
- **Assuming KMS solves authorization on its own:** workloads still require least-privilege policies.
- **Storing exportable private keys unnecessarily:** widens the extraction surface.
- **Confusing certificates with private keys:** risks accidentally distributing secrets.
- **Storing passkey private keys or biometric templates server-side:** breaks the WebAuthn model and increases sensitive data risk.
- **Logging requests/responses for debugging:** risks exposing passwords, tokens, seeds, and keys.
- **Failing to protect backups/replicas:** exposes secrets outside production.
- **Failing to synchronize revocation:** revoked credentials may still be accepted.
- **Rotating without verification:** risks outages or leaving old credentials active indefinitely.
- **Only deleting secrets from Git:** committed secrets still persist in history, forks, artifacts, and caches.
- **Not testing restores:** revoked credentials can resurrect from old snapshots.

## 20. References and further reading

- **NIST SP 800-63B — Digital Identity Guidelines: Authentication and Lifecycle Management:** requirements for passwords, authenticators, and lifecycles.
- **OWASP Password Storage Cheat Sheet:** password hashing algorithms, salts, peppers, and work factors.
- **OWASP Secrets Management Cheat Sheet:** storage, provisioning, rotation, access control, and auditing.
- **OWASP Cryptographic Storage Cheat Sheet:** algorithm selection, key management, and encryption at rest.
- **OWASP MASVS — Storage:** protecting sensitive data in mobile applications.
- **RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications:** Argon2 specification.
- **RFC 6749 / RFC 9700:** OAuth token lifecycle and refresh token protection.
- **WebAuthn specification:** storing public key credentials and verifying assertions.
- **Apple Keychain Services documentation:** managing credentials/keys on iOS.
- **Android Keystore documentation:** generating and using OS/hardware-protected keys.
- **Deployment platform's Cloud KMS/HSM documentation:** key hierarchy, access policy, rotation, and auditing.

In real deployments, cross-check the exact versions of standards, libraries, and platform documentation in use. Password hashing parameters, key policies, retention periods, and rotation schedules must be benchmarked and approved against your threat model; never copy an illustrative configuration into a production policy without verification.

**Conclusion:** Secure credential storage starts by properly classifying credentials and storing only what the system actually needs. Passwords are stored as verifiers using dedicated password hashing; random tokens can be stored as hashes when only verification is needed; shared secrets must be encrypted with separated key management; private keys should reside in non-exportable protected boundaries whenever possible; and public keys/certificates are stored according to their verification role. Least privilege, auditing, backups, rotation, revocation, and incident response complete the lifecycle. Protecting the database alone is insufficient if credentials can still leak through runtimes, logs, CI/CD, devices, or backups.
