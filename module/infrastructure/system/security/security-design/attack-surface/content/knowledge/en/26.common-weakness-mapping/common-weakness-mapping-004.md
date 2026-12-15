# Cryptographic failure

Cryptographic failure occurs when a system fails to protect the confidentiality, integrity, authenticity, or origin non-repudiation of data due to missing cryptographic mechanisms, outdated algorithms, flawed key management, or insecure protocol implementations. Flaws can reside in an API, library, certificate, repository, deployment pipeline, or the entire data lifecycle.

In attack surface design, cryptography is a protective layer spanning multiple boundaries: user and application, service and service, workload and platform, application and database, internal systems and vendors. Strong encryption at one point does not guarantee the entire data flow is safe. Data may be encrypted in transit yet exposed in logs; backups may be encrypted while keys sit alongside the backup; an API may use TLS without verifying the server certificate; passwords may be hashed using an algorithm too fast to resist guessing.

This lesson guides how to inventory cryptographic assets, identify data and boundaries requiring protection, choose appropriate mechanisms, manage keys and certificates, audit TLS configurations, protect passwords and tokens, detect implementation errors, run scoped tests, and handle cryptography-related incidents.

## Learning objectives

After this lesson, learners can:

- Explain cryptographic failure and distinguish encryption, hashing, MACs, digital signatures, key derivation, and key management.
- Identify data, keys, certificates, secrets, libraries, and protocols on the attack surface.
- Select cryptographic mechanisms based on security objectives and data lifecycles.
- Identify weak algorithms, TLS misconfigurations, reused nonces, low entropy, and certificate validation flaws.
- Design workflows for generating, storing, using, rotating, revoking, and destroying keys.
- Assess protection of passwords, tokens, stored data, backups, and inter-service communications.
- Build test cases covering both valid access and behaviors that must be denied.
- Propose containment, key replacement, and recovery when cryptographic mechanisms or keys are suspected compromised.

## 1. What is cryptographic failure?

Cryptography is the set of mathematical techniques and protocols that protect information against unauthorized actors. Cryptographic failure happens when intended security properties are not achieved due to design, algorithm choice, implementation, configuration, or operations.

Properties typically needing protection:

| Property | Meaning | Common mechanisms |
|---|---|---|
| Confidentiality | Only authorized principals can read data. | Symmetric or asymmetric encryption. |
| Integrity | Detect unauthorized modification of data. | AEAD, MAC, digital signatures, hashes combined with appropriate protocols. |
| Authentication | Verify identity or sender origin. | Certificates, digital signatures, MACs, authentication protocols. |
| Appropriate non-repudiation | Cryptographic evidence supporting verification of a signing action. | Digital signatures with key management and control procedures. |
| Freshness and replay protection | Distinguish fresh messages from replayed old messages. | Nonces, sequence numbers, timestamps, expirations, and anti-replay state. |

No single algorithm solves every objective. Hashing is not encryption; Base64 is not encryption; TLS does not replace authorization; digital signatures do not hide contents; and encryption does not automatically prove input data is valid.

A system can suffer cryptographic failure even when using a strong algorithm. For instance, AES-GCM can lose protection severely if nonces are reused under the same key; a certificate with a valid signature can still be accepted erroneously if an application skips hostname checks; a strong private key can still be stolen if logged or baked into an image.

## 2. Identifying the cryptographic attack surface

Cryptographic inventory must follow data flows and asset lifecycles, not merely library lists. Start with data needing protection, points data traverses, consuming subjects, protective mechanisms, and key storage locations.

Areas to include in inventory:

- Web, mobile, desktop apps, APIs, and inter-service protocols.
- Databases, caches, object storage, filesystems, search indexes, and document stores.
- Backups, snapshots, archives, logs, traces, crash dumps, and exported data.
- Login systems, password stores, sessions, refresh tokens, API keys, and workload credentials.
- TLS termination, reverse proxies, load balancers, service meshes, VPNs, and admin connections.
- PKI, CAs, certificates, trust bundles, HSMs, KMS, secret managers, and token issuers.
- CI/CD, container images, packages, artifacts, deployment configs, and software signing systems.
- Integrations with vendors, webhooks, partners, and cloud services.
- Endpoints, IoT devices, firmware, hardware security modules, and device-bound keys.

Each item needs an owner, purpose, data type, environment, algorithm, key size, implementing library or service, key location, lifetime, rotation workflow, and verification evidence.

### Cryptographic asset inventory table

| Asset | Questions to answer | Evidence |
|---|---|---|
| Data | Which data requires encryption, signing, or verification? | Data inventory and data classification. |
| Keys | Who creates, who uses, where stored, and who has access? | Key inventory, KMS policies, audit logs. |
| Certificates | What are subject, issuer, SAN, purpose, and expiration? | Certificate inventory and trust bundles. |
| Protocols | What are versions, cipher suites, and peer verification? | TLS configuration and test results. |
| Libraries | Which versions, what sources, are security updates applied? | Dependency inventory and SBOM. |
| Application secrets | How are secrets provisioned, distributed, rotated, and revoked? | Secret manager policies and rotation records. |
| Copies | Are backups, archives, and exports protected at the same level? | Backup policies and restore tests. |
| Lifecycle | When owners change or services retire, how are assets handled? | Revocation, destruction, and decommission workflows. |

Never place raw keys, tokens, or secrets in inventory documents. Store only reference identifiers, management locations, and required metadata.

## 3. Threat model and impact

When assessing cryptographic flaws, consider adversary capabilities, data placement, required confidentiality duration, and consequences if a key is compromised.

| Scenario | Exploitable weakness | Impact |
|---|---|---|
| Traffic eavesdropping | Unencrypted HTTP or weak TLS. | Exposure of credentials, personal data, or tokens. |
| Server spoofing | Client fails to verify certificates or hostnames. | Users send data to attacker endpoints. |
| Message tampering | Unauthenticated encryption or skipped MAC checks. | Altered transactions or control commands. |
| Key guessing | Short keys, low entropy, or shared keys. | Data decryption or forged signatures/MACs. |
| Nonce reuse | Duplicate nonces under the same key in modes requiring uniqueness. | Breaks AEAD confidentiality and integrity. |
| Offline password cracking | Passwords stored with fast hashes or without unique salts. | Mass account takeover after data store exposure. |
| Root key exposure | Encryption or private keys stored alongside data. | Broad decryption or identity spoofing. |
| Protocol downgrade | Weak versions/ciphers or insecure fallbacks allowed. | Exploiting legacy settings and lowering protection. |
| Flawed signature validation | Failing to check algorithms, issuers, key IDs, or context. | Accepting forged artifacts, tokens, or messages. |
| Unrevoked keys | Compromised credentials remain valid. | Adversary retains access after incident detection. |

Distinguish direct impact from cascading impact. A service's key may protect multiple data types or span multiple environments, making incident scope larger than the initial resource.

Evaluate data at rest, data in transit, and data in use. Data can be decrypted in memory, appear in logs, or leak via crash dumps even when disks and transport are encrypted.

## 4. Choosing the right cryptographic mechanism

Define the goal before picking algorithms. Using a mechanism for the wrong purpose is a common source of error.

| Mechanism | Use for | Do not use instead of |
|---|---|---|
| Symmetric encryption | Protecting data contents with a shared secret key. | Digital signatures or authorization. |
| Asymmetric encryption | Key exchange or protecting data under suitable public/private key models. | A secure private-key storage solution. |
| Cryptographic hash | Generating one-way digests or serving as a protocol building block. | Encryption or storing passwords directly. |
| MAC/HMAC | Verifying integrity and origin among parties sharing a secret. | Publicly verifiable signatures checked by third parties. |
| Digital signature | Verifying signing origin and integrity. | Encrypting content. |
| KDF | Deriving keys or slowing password guessing per KDF purpose. | A fresh source of entropy. |
| AEAD | Encrypting while authenticating data and associated metadata. | Business authorization checks. |
| CSPRNG | Generating cryptographic random numbers. | Ordinary pseudo-random generators meant for simulation. |

Prefer maintained, well-documented, organizationally approved cryptographic libraries and APIs. Avoid inventing custom algorithms, modes, or protocols. Internal wrappers should only standardize calling vetted libraries, managing parameters, and handling errors.

### 4.1. Data encryption

For symmetric encryption, AES-GCM and ChaCha20-Poly1305 are common AEAD options when implemented correctly. They protect confidentiality and detect tampering. Adhere to nonce requirements for the chosen mode, manage keys, and verify the tag before using plaintext.

AES-XTS is typically used for sector/storage-device encryption. It does not provide message integrity like AEAD and is unsuitable as a replacement for application message encryption.

Do not default to CBC or legacy modes simply because libraries still support them. If legacy systems must be retained, assess the threat model, authenticate ciphertexts appropriately by design, restrict compatibility scope, and maintain a migration plan.

### 4.2. Hashing and signatures

SHA-256 or SHA-384 suit many modern cryptographic hashing needs. Never use MD5 or SHA-1 for new signatures or tamper-resistance goals. Using a standalone hash to verify passwords is unsuitable because high speed lets adversaries try huge numbers of guesses.

For signatures, use supported algorithms and libraries, verifying allowed algorithms, public keys, key usage, signing context, and signed data. Common choices include Ed25519, ECDSA with appropriate curves and parameters, or RSA-PSS with current key sizes per organizational policy.

Never infer algorithms from untrusted data and accept any option. Policies must specify permitted algorithms and reject unsuitable ones.

### 4.3. Keys and key sizes

Key sizes must follow current standards, regulatory requirements, platform support, and data protection lifetimes. Do not pick numbers from old habits or copy random online examples. For long-lived systems, consider retention durations, migration paths, and cryptographic agility.

## 5. Random number generation and entropy

Many cryptographic mechanisms rely on unpredictable values: keys, nonces, salts, reset tokens, session identifiers, and challenges. With weak randomness, strong algorithms can still fail.

Common flaws:

- Using random functions meant for simulations or UI instead of CSPRNGs.
- Seeding generators with timestamps, process IDs, or predictable values.
- Reusing seeds across instances or containers.
- Writing custom pseudo-random generators.
- Using fixed nonces or IVs when encryption modes require unique or unpredictable values.
- Generating salts from a shared constant or reusing salts across passwords.
- Building tokens by concatenating low-entropy values.

Use the operating system's CSPRNG or high-level cryptographic APIs of the runtime. Do not manage custom entropy pools without specialist expertise and approved justification.

### 5.1. Nonces, IVs, and salts

These terms serve distinct roles:

- **Nonce:** a value used once within a protocol or encryption operation; exact requirements depend on mode.
- **IV:** initialization parameter of an encryption mode; uniqueness or randomness requirements depend on the algorithm.
- **Salt:** a public random value unique to each password or KDF input; helps prevent shared lookup tables.

Do not use these terms interchangeably. Not every IV must be secret, and not every nonce must be random. With AES-GCM, reusing a nonce under the same key can break security guarantees; nonce issuance designs must prove uniqueness within the key's scope, even when multiple processes encrypt in parallel.

If systems restart, scale horizontally, or restore from snapshots, assess the risk of nonce counters reverting to prior values. Never assume UUIDs or timestamps automatically satisfy every requirement of a cryptographic mode.

## 6. Encrypting and authenticating data with AEAD

AEAD (Authenticated Encryption with Associated Data) encrypts plaintext while producing an authentication tag. Associated Data (AAD) is unencrypted metadata authenticated alongside the ciphertext, such as tenant ID, record type, or version.

General processing flow:

~~~mermaid
flowchart TD
    P[Plaintext] --> E[AEAD Encrypt]
    K[Secret key] --> E
    N[Unique nonce] --> E
    A[AAD metadata] --> E
    E --> C[Ciphertext plus authentication tag]
    C --> S[Store or transmit]
    S --> D[AEAD Decrypt and verify tag]
    K2[Same key] --> D
    N2[Nonce] --> D
    A2[Expected AAD] --> D
    D --> V{Tag valid?}
    V -->|Yes| O[Use plaintext]
    V -->|No| X[Reject and record safe error]
~~~

Key principles:

- Nonces meet algorithm requirements and never repeat within a key's scope.
- Keys are managed by purpose, environment, and data scope.
- AAD is reconstructed from trusted metadata and verified properly.
- Never use plaintext if the tag is invalid.
- Never return detailed errors that leak internal details or create decryption oracles.
- Never log plaintext, keys, or entire sensitive ciphertexts without approved purpose.
- Include key version or identifier to support decryption during key transitions.

Never skip tag verification when decryption fails. Do not sequentially try multiple keys or algorithms in ways that let attackers infer the right key from differing responses without controlled design.

## 7. Cryptographic key management

Keys are high-value assets. Encrypting data with weak key management can render the entire protection meaningless.

The key lifecycle includes:

1. Defining purpose and owner.
2. Generating keys using an appropriate cryptographic source.
3. Distributing keys over protected channels.
4. Storing keys in appropriate KMS, HSM, or secret managers.
5. Granting usage permissions by role and purpose.
6. Monitoring usage, changes, and access.
7. Rotating per cryptoperiod or event triggers.
8. Revoking when expired, compromised, or no longer needed.
9. Securely destroying keys at end of life after handling data retention requirements.

### 7.1. Key classification

| Key type | Purpose | Critical controls |
|---|---|---|
| Data Encryption Key (DEK) | Encrypts a dataset or object. | Narrow scope, rotation, and versioning. |
| Key Encryption Key (KEK) | Encrypts DEKs in envelope encryption. | Stored in KMS/HSM, restricted unwrap permissions. |
| Private signing key | Signs artifacts, tokens, or messages. | Controlled signing rights and per-use auditing. |
| TLS private key | Authenticates endpoints or workloads. | Certificate lifecycle and private key protection. |
| HMAC key | Authenticates messages or requests between parties. | Separated by partner, endpoint, and environment. |
| Password pepper | Optional secret in password protection workflows if designed. | Stored separately from password store with replacement plan. |
| Recovery key | Recovers data or systems. | Two-person workflows, offline controls, and auditing. |

Never use one key across multiple independent purposes. Separate signing keys, encryption keys, TLS keys, and HMAC keys to limit blast radius if one key is exposed.

### 7.2. Envelope encryption

Envelope encryption uses a DEK to encrypt data, then uses a KEK inside KMS/HSM to protect the DEK. Applications store ciphertext alongside the wrapped DEK, while access to the KEK is governed separately.

~~~mermaid
flowchart TD
    D[Application data] --> E[Encrypt with DEK]
    DEK[Data Encryption Key] --> E
    E --> C[Ciphertext]
    DEK --> W[Wrap DEK with KEK]
    KEK[Key Encryption Key in KMS/HSM] --> W
    W --> WD[Wrapped DEK]
    C --> DB[(Encrypted storage)]
    WD --> DB
    DB --> R[Authorized application]
    R --> U[Unwrap DEK through KMS]
    KEK --> U
    WD --> U
    U --> DEK2[DEK in protected memory]
    C --> DEC[Decrypt data]
    DEK2 --> DEC
    DEC --> P[Plaintext for authorized use]
~~~

This model lets you rotate KEKs or restrict decryption access without re-encrypting all data in every case. However, protect KMS call permissions, validate metadata, bound unwrap rates, and ensure DEKs are never written to logs or temporary files.

### 7.3. Key access permissions

Apply least privilege across create, encrypt, decrypt, wrap, unwrap, sign, verify, rotate, disable, and delete operations. Never grant key management rights to an application that only needs to decrypt a subset of records.

Separate roles for operators, approvers, and key-using workloads. For high-impact operations, consider multi-party approvals, short-lived grants, and independent recovery workflows.

### 7.4. Rotation and cryptoperiod

A cryptoperiod is the policy-defined duration a key is authorized for use. Duration depends on key type, algorithm, data volume, sensitivity, compromise detection capability, and organizational mandates.

Rotation plans must specify:

- When new keys are provisioned.
- The overlap window where two versions coexist.
- How key IDs/versions are recorded in metadata.
- When encryption with old keys stops.
- How old data is decrypted and re-encrypted if needed.
- How old keys are retired/revoked.
- How backups, caches, and downstream systems are verified updated.

Scheduled rotation does not remediate an already-compromised key. When compromise is suspected, follow incident response and emergency revocation procedures.

## 8. PKI, certificates, and identity verification

Public Key Infrastructure (PKI) supports issuing, distributing, verifying, and revoking digital certificates. Certificates bind public keys to identities and usage constraints per issuer policy.

Common components include:

- Root CAs and intermediate CAs.
- Registration Authorities or identity-proofing workflows.
- Certificate issuance and renewal.
- Certificate repositories or trust bundles.
- CRL, OCSP, or equivalent revocation mechanisms.
- Automated certificate distribution and rotation systems.
- Procedures for CA or private-key compromise.

When validating certificates, verify trust chain, validity period, SAN/hostname or URI identity, key usage, extended key usage, intended purpose, revocation status per policy, and trust domain. Never verify merely that a certificate bears a valid signature.

### 8.1. Common certificate verification flaws

- Disabling certificate validation to bypass environment errors.
- Accepting arbitrary self-signed certificates without designed pinning or trust policies.
- Ignoring hostname/SAN mismatches.
- Trusting legacy Common Names when policy requires SAN.
- Skipping chain validation or trusting unrelated CAs.
- Failing to update trust bundles when CAs change.
- Sharing one private key across multiple hosts or environments.
- Failing to revoke certificates after workloads are decommissioned.
- Letting applications ignore expired-certificate errors.

Clients must verify servers; servers must verify clients when mTLS is required. Each side must check identity against the intended service and enforce authorization after authentication.

## 9. Protecting data in transit with TLS

TLS establishes a secure channel between connection endpoints. Secure configuration defines protocol versions, cipher suites, certificate validation, hostname verification, key exchange, and session handling.

Operational recommendations:

- Prefer TLS 1.3; use TLS 1.2 where compatibility remains required, configured with secure cipher suites.
- Disable SSL and obsolete TLS versions per policy.
- Remove weak cipher suites, outdated algorithms, and modes lacking proper authentication.
- Enable certificate chain and hostname validation on clients.
- Use certificates with accurate SANs; manage expirations and rotation.
- Never allow arbitrary downgrades when handshakes fail.
- Protect private keys on servers, proxies, load balancers, and service meshes.
- Inspect hops behind TLS termination points.
- Enable HSTS for HTTPS websites where appropriate.
- Control redirects, cookies, tokens, and sensitive headers.
- Monitor handshake failures, expiring certificates, and unexpected TLS versions.

TLS terminating at a reverse proxy does not mean data stays encrypted all the way to backends. If backends sit across another network boundary or trust domain, define protection requirements for subsequent hops, such as internal TLS or mTLS.

### 9.1. Downgrades and fallback configurations

Some systems attempt to fall back automatically to weaker protocols or ciphers when connections fail. Fallbacks can open attack paths if adversaries interfere with handshakes or force legacy modes.

Configure an explicit set of permitted protocols, remove obsolete choices, test compatibility, and set expiration dates on exceptions. Never use "accept all" or "insecure" flags in production to work around certificate errors.

### 9.2. TLS termination and trust boundaries

Illustrative diagram:

~~~mermaid
flowchart LR
    C[Client] -->|TLS| E[Edge proxy]
    E -->|TLS or mTLS| A[Application service]
    A -->|TLS| D[(Database)]
    A -->|TLS/mTLS| Q[Message broker]
    A -->|TLS| X[External provider]
    K[KMS/PKI] -.-> E
    K -.-> A
    K -.-> D
~~~

Each segment has its own endpoints, certificates, trust anchors, and owners. Inspect auxiliary connections, health checks, metrics, and administrative ports too. One unprotected secondary endpoint can bypass TLS on the primary path.

## 10. Protecting passwords and authentication credentials

User passwords must not be stored using decryptable encryption or general-purpose fast hashes. Authentication systems should store password verifiers produced by dedicated algorithms designed to slow guessing, with unique salts and appropriate cost parameters.

Common options include Argon2id, scrypt, bcrypt, or PBKDF2 depending on platform and compliance standards. Follow current library and organizational guidance. Never lower cost parameters just to speed up logins.

### 10.1. Salts, peppers, and cost parameters

- Salts must be randomly generated, unique per password, and stored alongside the password verifier.
- Peppers are optional architectural secrets and must be stored separately from the password database.
- Cost parameters must be high enough to raise offline guessing costs without making the system vulnerable to DoS.
- Upon successful login, verifiers may be upgraded to stronger parameters.
- Never log passwords, full password verifiers, or peppers.

Standalone SHA-256 is not a password hashing scheme. Fast hashes allow attackers to test massive numbers of passwords if a database copy leaks.

### 10.2. Tokens, sessions, and API keys

Tokens are typically bearer credentials: anyone holding a token can use it within its granted scope. Therefore:

- Issue short-lived tokens suited to purpose.
- Restrict audience, scope, tenant, and operation types.
- Protect refresh tokens and provide revocation mechanisms.
- Never place tokens in URLs or logs.
- Never share API keys across applications or environments.
- Issue separate keys per partner, endpoint, or workload.
- Verify signature, issuer, audience, expiration, and token type.
- Never trust claims merely because a token is formatted as a JWT; verify signatures and policies.
- Maintain processes to detect and replace leaked tokens.

## 11. Digital signatures, MACs, and message authentication

Digital signatures use private keys to sign and public keys to verify. MACs use shared secrets to authenticate messages among parties holding the key. HMAC is a common MAC construction built on cryptographic hashes.

When designing message authentication, explicitly specify:

- Which byte sequence is signed and how data is canonicalized.
- Which algorithms and key identifiers are accepted.
- Signing context, purpose, and intended recipient.
- How expiration, nonces, or sequences are verified against replay.
- How keys are managed and revoked.
- How invalid signatures and error messages are handled.
- How provenance is preserved across proxies, queues, or brokers.

Never sign part of the data while letting unsigned fields drive authorization decisions. For JSON or formats with multiple equivalent encodings, enforce canonicalization or standardized signed envelopes to prevent discrepancies between signer and verifier.

### 11.1. Signature verification

Recipients must reject messages when signatures fail, keys are untrusted, algorithms fall outside the allowlist, key usage mismatches, or content has changed. Never automatically retry another algorithm after signature verification fails.

A valid signature only proves data was signed by the corresponding key and unmodified under the check. Applications must still verify signer permissions, business state, expiration, audience, and key origin.

### 11.2. Artifact and supply chain signing

For packages, container images, firmware, and releases, signatures must bind to signer identity, build process, artifact source, and provenance metadata. Protect private signing keys in HSMs or controlled signing services; restrict who can request signatures and audit every signing operation.

Never accept an artifact merely because a signature file exists. Verify the signature, trust root, signer identity, release policy, and that the artifact digest matches deployed contents.

## 12. Encrypting data at rest and backups

Encryption at rest protects data if devices, volumes, or copies are accessed unexpectedly. Clarify which layer performs encryption and who holds decryption permissions.

Layers to evaluate:

- Database tablespaces, volumes, or field-level encryption.
- Object storage, file shares, and file exports.
- Caches, search indexes, temporary files, and spool directories.
- Backups, snapshots, replicas, archives, and disaster recovery copies.
- Laptops, mobile devices, removable media, and edge devices.
- Logs, traces, analytics warehouses, and data lakes.

Volume encryption does not necessarily protect data from applications permitted to read the volume. Field-level encryption reduces exposure across tiers but increases complexity for searching, rotation, and key handling. Pick encryption layers based on threat model and access requirements.

### 12.1. Backups

Backups must be protected with appropriate keys and access controls. Separate backup administration permissions from production data administration, control restores, and verify keys remain usable during recovery.

If backups are encrypted with one key lacking a secure recovery copy, losing the key renders data unrecoverable. Conversely, if backup keys sit alongside backups under shared permissions, attackers can steal both.

### 12.2. Data deletion and crypto-erasure

Crypto-erasure renders encrypted data unreadable by securely destroying or revoking required keys. This method is reliable only when every key copy, wrapped DEK, replica, cache, and export is handled properly. Deleting one alias in KMS does not prove all key copies are gone.

Define retention windows, legal hold rules, backups, downstream copies, and destruction evidence per policy.

## 13. Secret management in applications and pipelines

Secrets include service passwords, API keys, tokens, private keys, database credentials, and bootstrap credentials. Secrets can leak in source code, images, CI logs, command histories, environment variables, configuration files, or crash dumps.

Controls to enforce:

- Store secrets in an approved secret manager or KMS.
- Never commit secrets to repositories; run secret scanning and pre-commit/CI checks.
- Never bake secrets into container images or packages.
- Inject secrets at runtime using workload identities and least privilege.
- Isolate secrets by environment and service.
- Restrict who can read, update, or export secrets.
- Use short-lived or automatically rotated secrets where possible.
- Mask secrets in logs, error messages, and traces.
- Maintain revoke-and-replace workflows when leaks occur.
- Check for lingering secrets in repository history, artifacts, and backups.

Deleting a secret line in a new commit does not remove the secret from Git history or released artifacts. Once exposed, treat the secret as compromised and replace it per process; rewriting history is only supplemental hygiene.

## 14. Cryptographic implementation pitfalls

Many common bugs stem from misusing APIs, mishandling errors, or violating invariants required by libraries.

### 14.1. Homegrown algorithms

Rolling custom ciphers, mixing hashes and encryption ad hoc, or inventing proprietary protocols can introduce subtle flaws. Use maintained cryptographic libraries and high-level APIs. Wrappers, if needed, should standardize usage without altering underlying algorithms.

### 14.2. Unauthenticated encryption modes

Encryption alone only hides content from passive reading. Without integrity checks, attackers can alter ciphertexts and manipulate decrypted data. Prefer AEAD or a vetted authenticated construction.

### 14.3. Reusing nonces or IVs

Reusing nonces in modes requiring uniqueness can leak plaintext or allow forgeries. Design controlled nonce issuance across all instances sharing a key. Account for rotation and counter state across restarts/restores.

### 14.4. Ignoring verification outcomes

Never proceed when tag, MAC, signature, or certificate validation fails. Check outcomes across all branches and avoid falling back to unauthenticated modes.

### 14.5. Non-constant-time comparisons

When comparing MACs or secret tokens, use constant-time comparison functions provided by libraries where appropriate. Standard equality checks can leak timing side-channel details in certain contexts.

### 14.6. Error leakage and side channels

Distinct error messages for padding, tags, key IDs, or decryption states can create oracles. Standardize external responses, enforce rate limits, and keep diagnostic details in protected logs. Evaluate timing, cache, power, or memory access side channels when processing high-value keys and data.

### 14.7. Failing to protect plaintext after decryption

Once decrypted, data can linger in memory, temporary files, logs, or telemetry. Minimize plaintext lifetime, restrict process access, avoid unnecessary memory dumps, and clear sensitive buffers where platforms support it reliably.

## 15. Common protocol and configuration errors

| Flaw | How to detect | How to fix |
|---|---|---|
| HTTP for sensitive data | Observe live endpoints and flows in approved environments. | Switch to HTTPS and protect every hop. |
| Outdated TLS | Inspect endpoint configs and handshakes. | Remove weak versions/ciphers. |
| Unverified certificates | Review client code and trust configs. | Enable chain, SAN/hostname, and expiry validation. |
| Shared private keys | Cross-check key IDs, fingerprints, and inventories. | Separate keys by service/environment and rotate. |
| Hardcoded secrets | Secret scanning and artifact inspection. | Revoke, reissue, migrate to secret manager. |
| Tokens lacking proper audience | Check claims and resource server policies. | Bind audience and scope. |
| No replay protection | Test replaying requests/messages. | Apply nonces, expirations, sequences, or idempotency. |
| Ignored decryption errors | Inspect error branches and responses. | Fail closed and handle safely. |
| Unrotated keys | Inspect key ages and audits. | Establish rotation plans and retire old keys. |
| Backups missing recovery keys | Test restores in approved environments. | Protect backup key copies and recovery workflows. |

## 16. Integrating cryptography in distributed systems

A request may traverse gateways, services, brokers, workers, databases, and external vendors. Each hop may use distinct identities, keys, and protocols.

Reference flow diagram:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant G as API Gateway
    participant A as Application
    participant K as KMS
    participant D as Database
    participant Q as Message Broker
    U->>G: HTTPS request
    G->>G: Verify server/client identity
    G->>A: TLS or mTLS request
    A->>A: Authenticate and authorize
    A->>K: Request data key operation
    K-->>A: Wrapped key or authorized result
    A->>A: AEAD encrypt sensitive fields
    A->>D: Store ciphertext and key metadata
    A->>Q: Publish authenticated event
    Q-->>A: Acknowledge
    A-->>U: Response over protected channel
~~~

Do not pass the same key or token unchanged across all hops. Each service should receive only the credentials and data needed for its function. When delegation is required, define actor, subject, audience, and scope.

For asynchronous messages, preserve provenance metadata and verify signatures/MACs per design. Consumers must not trust messages solely because they came through an internal broker. For external providers, evaluate endpoints, certificates, request signing, token scopes, data retention, and incident response processes.

## 17. Testing cryptographic failures

Testing must verify security behavior within approved environments and scope. Use test identities, test keys, and synthetic data. Never attempt to decrypt production data, extract real private keys, or alter production trust roots without authorization.

### 17.1. Algorithms and configuration

- Endpoints reject protocols or ciphers outside the allowlist.
- Clients verify certificate chains and hostnames.
- Expired or SAN-mismatched certificates are rejected.
- Clients reject certificates from untrusted CAs.
- Downgrades cannot force connections to weak modes.
- APIs do not continue when MAC, signature, or AEAD tag verification fails.

### 17.2. Keys and nonces

- Keys are generated via CSPRNG.
- Each purpose and environment has a distinct key scope.
- Nonces satisfy algorithm requirements and never repeat in tests.
- Restarts/scaling/restores do not revert nonce counters to prior values.
- Encrypt/decrypt/sign/unwrap permissions are restricted.
- Rotation creates new keys and retires old keys as planned.
- Revocation prevents credentials from being accepted further.

### 17.3. Passwords and tokens

- Password verifiers use dedicated KDFs, unique salts, and approved cost parameters.
- Tokens with wrong issuer, audience, signature, expiration, or scope are rejected.
- Revoked or expired tokens cannot continue to be used per policy.
- Secrets never appear in logs, traces, URLs, or error responses.
- Refresh tokens and API keys have rotate/revoke workflows.

### 17.4. Data and backups

- Tampered ciphertext does not decrypt into accepted data.
- Mismatched AAD causes operations to fail.
- Backups are encrypted and only authorized roles can restore them.
- Recovery workflows access needed keys without excessive permissions.
- Exports, caches, and temporary files are inspected across the data lifecycle.

### 17.5. Testing boundaries

Halt testing if operations risk corrupting real data, production keys, trust roots, authentication services, or payment systems; when out-of-scope data is discovered; or when testing risks service disruption. Record environment, test key identifier, endpoint, algorithm, version, timestamp, and correlation ID. Never store secrets or private keys in reports.

## 18. Monitoring and detecting anomalies

Telemetry must enable tracing key usage without exposing keys. Record key ID, principal, operation, resource scope, policy decision, outcome, and correlation ID.

Signals to monitor:

- Unusual spikes in decrypt, unwrap, or sign operations.
- A workload using keys outside its baseline.
- KMS access from new environments or identities.
- Changes to policies, key aliases, trust bundles, or CAs.
- Certificates nearing expiration, renewal failures, or revoked certificates.
- Spikes in TLS handshake failures or unexpected protocol versions.
- Increases in password verification failures or abnormal credential resets.
- Tokens with wrong audiences or failed signature checks.
- Multiple AEAD tag/MAC/signature errors within a short window.
- Secret scanning detecting keys or tokens in repositories/artifacts.
- Backups failing verification or restores failing due to missing keys.
- Abnormal increases in decrypted data volume.

Never log raw keys, tokens, passwords, or sensitive plaintext. Logs must be protected from tampering, read-restricted, and retained appropriately. Metric labels should not contain tokens or raw personal identifiers.

## 19. Responding to key or cryptographic compromise

When private keys, secrets, or encryption keys are suspected exposed, treat it as a security incident potentially affecting all data and identities protected by that key.

### 19.1. Containment

1. Identify key ID, key type, owner, purpose, and using systems.
2. Determine exposure timeframe and potential locations holding copies.
3. Block or restrict key usage per incident policy.
4. Revoke affected certificates, tokens, or credentials.
5. Preserve audit logs, KMS events, deployment records, and related evidence.
6. Check workloads, environments, and partners sharing the key.
7. Assess data decrypted, signed, or authenticated during the affected window.

### 19.2. Key replacement and recovery

- Generate new keys from a secure cryptographic source.
- Issue new certificates/tokens and update trust policies.
- Rotate secrets everywhere they are used.
- Re-encrypt data if data encryption keys were exposed and risk requires it.
- Revoke old keys after confirming recoverability and retention requirements.
- Check backups, replicas, caches, and downstream copies.
- Update inventories, owners, rotation schedules, and alerts.
- Assess data already read or forged; replacing keys cannot recall plaintext copies already stolen by adversaries.

### 19.3. When a CA or trust root is compromised

This can be a wide-ranging incident because fraudulent certificates can be issued and accepted by trusting systems. Identify affected CAs/issuers, halt issuance per procedure, revoke or replace trust anchors, reissue legitimate certificates, update trust bundles, and verify all service peers.

Never delete old logs or certificates before preserving investigative evidence. Never replace only one endpoint's private key if the root or intermediate CA may have been compromised.

## 20. Example: designing customer data encryption

An application stores customer identifying information and must share certain attributes with an order-processing service. The design can use envelope encryption:

1. The application authenticates workloads and users per policy.
2. The application requests KMS to generate or authorize use of a DEK.
3. The DEK encrypts sensitive fields using AEAD.
4. Tenant, record type, and schema version metadata are placed in AAD.
5. The DEK is wrapped by a KEK and stored alongside ciphertext as a wrapped key.
6. The database stores only ciphertext, key version, and required metadata.
7. Services reading data must hold unwrap rights and verify tenant/resource access.
8. Logs record only key ID, principal, operation, and outcome; never keys or plaintext.
9. On rotation, the system writes new data with the new key version and handles older data per plan.
10. When a service retires, revoke KMS permissions, related secrets, and certificates.

Illustrative metadata example:

~~~yaml
cryptographic_record:
  algorithm_profile: approved-aead-profile
  key_reference: kms://customer-data/dek-version-7
  key_version: 7
  nonce: stored-per-record
  authentication_tag: stored-with-ciphertext
  associated_data:
    tenant_id: tenant-identifier
    record_type: customer-profile
    schema_version: 3
  access:
    allowed_workload: customer-profile-service
    operation: decrypt
    tenant_binding: required
  lifecycle:
    rotation_policy: managed
    audit: required
~~~

This is an illustrative structure describing metadata and policy, not a standard schema for a specific KMS. Nonces must adhere to chosen algorithm requirements; key references must not contain secrets; and AAD must be built from trusted sources so attackers cannot tamper with metadata.

## 21. Practical scenario

An internal service encrypts customer data before saving to object storage. Operations discovers a private key baked into a container image, TLS clients skipping certificate errors in staging, and some recent records failing to decrypt after horizontal scaling.

Analyze:

1. Which cryptographic assets and data flows must be inventoried?
2. What risks does baking the private key into the image pose to the registry, build pipeline, and all instances?
3. Why can skipping certificate validation turn staging into an attack path?
4. What causes could make records fail to decrypt after horizontal scaling, especially regarding nonces, key versions, or metadata?
5. How can nonce errors, tag errors, AAD mismatches, and wrong keys be distinguished without creating decryption oracles?
6. Which keys must be revoked and replaced, and in what order?
7. How must old images, artifacts, caches, backups, and logs be inspected?
8. Which tests must be added prior to redeploying?

An appropriate response isolates images containing secrets, revokes the exposed private key, injects runtime credentials via a secret manager or KMS, enables full certificate validation, audits nonce generation across all instances, verifies key versions/AAD, and tests data recovery in an isolated environment. Afterward, evaluate affected records, rotate keys per plan, and add tests for restarts, scaling, restores, and validation errors.

## 22. Cryptographic failure review process

Use this workflow for an application or service group:

1. Identify data, sensitivity, required protection duration, and owners.
2. Map data flows across clients, gateways, services, brokers, databases, backups, and vendors.
3. List algorithms, protocols, libraries, certificates, keys, secrets, and storage locations.
4. Clarify each mechanism's objective: confidentiality, integrity, authentication, or signatures.
5. Check algorithms, parameters, key sizes, nonces/IVs, salts, and CSPRNGs.
6. Check TLS, certificate chains, hostnames, SANs, trust bundles, and downgrade policies.
7. Review KMS/HSM, key permissions, key separation, rotation, and revocation.
8. Check password hashing, tokens, API keys, and secret distribution.
9. Inspect data at rest, backups, exports, caches, logs, and temporary files.
10. Verify signatures, MACs, AEAD tags, and replay protections.
11. Inspect dependencies, library versions, and update procedures.
12. Execute scoped negative tests and inspect error handling.
13. Review auditing, alerting, incident response, and recovery.
14. Record risks, owners, priorities, and remediation deadlines.
15. Update the inventory when algorithms, keys, endpoints, data, or vendors change.

### Review evidence table

| Item | Criterion | Evidence to collect |
|---|---|---|
| Data inventory | Sensitive data and copies identified. | Data flows, classification, retention. |
| Algorithms | Approved algorithms suited to purpose. | Crypto configurations, dependency docs. |
| Randomness | CSPRNG and nonces/salts meet requirements. | Code reviews, API usage, test evidence. |
| Key management | Keys have owners, scope, rotation, and revocation. | KMS policies, audit events, key inventory. |
| PKI/TLS | Peer identities and certificates verified. | TLS configs, certificate chains, test results. |
| Passwords | Dedicated password KDF and proper parameters used. | Password verifier metadata and configuration. |
| Integrity | MAC/signature/AEAD tags verified. | Negative tests and error handling. |
| Storage | Data, backups, exports, and caches protected. | Storage policies, restore tests. |
| Secrets | Secrets absent from source/images/logs. | Secret scans, image scans, CI evidence. |
| Monitoring | Key usage and cryptographic errors tracked. | Audits, alerts, dashboards. |
| Recovery | Keys can be replaced and data restored safely. | Rotation/recovery exercises. |

## 23. Common mistakes to avoid

**Treating Base64 as encryption.** Base64 is merely data encoding; anyone can decode it. Use real encryption to protect contents.

**Using fast hashes to store passwords.** General-purpose hashes do not slow guessing enough. Use maintained password KDFs with appropriate cost parameters.

**Inventing custom algorithms or protocols.** Even simple-looking designs can fail in nonces, padding, authentication, or key management. Use standard libraries and protocols.

**Sharing keys across all environments.** Compromising a staging key affects production if keys are shared. Separate keys and permissions by environment.

**Skipping certificate validation.** Encrypted channels can still terminate at spoofed servers. Verify chains, SAN/hostname, expiration, and certificate purpose.

**Encrypting only primary copies.** Exports, backups, caches, logs, or replicas may hold plaintext. Track the full lifecycle and copies.

**Lacking key recovery plans.** Losing a key can render data unreadable. Protect recovery paths and test restores.

**Relying solely on periodic rotation.** Compromised keys need immediate revocation and replacement per incident processes. Scheduled rotation does not replace incident response.

**Ignoring error details.** Differing responses can create oracles or leak internal state. Standardize external errors and protect diagnostic logs.

**Assuming a valid signature is enough.** Verify signer, context, audience, expiration, and permissions. Signatures do not replace authorization.

## 24. Completion criteria

A system controls cryptographic failure when it can demonstrate:

- Data and boundaries needing protection are inventoried along flows.
- Each cryptographic mechanism has a clear purpose and uses the right primitive.
- Algorithms, parameters, and libraries comply with current policies.
- Keys are generated securely, separated by purpose, stored safely, and granted least privilege.
- Nonces, IVs, salts, and entropy comply with algorithm requirements.
- TLS and certificate validation accurately verify identities on both ends.
- Passwords use dedicated password KDFs; tokens have audience, scope, and expiration.
- Signatures, MACs, and AEAD tags are verified prior to using data.
- Backups, exports, caches, logs, and downstream copies fall within protection scope.
- Secrets are never embedded in source, images, artifacts, or telemetry.
- Rotation, revocation, recovery, and key destruction workflows exist.
- Negative test cases and cryptographic monitoring are active.
- Incident response plans exist for compromised keys, CAs, tokens, or data.

If you cannot identify who owns a key, what data it protects, which services can use it, or how to revoke it upon exposure, that is a priority gap to address.

## Key terms to remember

- **Cryptographic failure:** failure to protect data or authentication due to missing, weak, wrong, or misimplemented cryptographic mechanisms.
- **CSPRNG:** cryptographically secure pseudo-random number generator.
- **Nonce:** a value used once as required by a protocol or algorithm.
- **IV:** initialization parameter for an encryption mode.
- **Salt:** a unique random value per KDF input, commonly used when storing password verifiers.
- **AEAD:** authenticated encryption protecting both content and associated metadata.
- **AAD:** unencrypted auxiliary data authenticated alongside ciphertext.
- **KDF:** function deriving keys from secrets or other inputs.
- **HMAC:** message authentication mechanism built on hashing and a shared secret.
- **PKI:** infrastructure managing digital certificates and public keys.
- **KMS:** cryptographic key management service.
- **HSM:** hardware security module protecting keys and performing key operations.
- **DEK:** data encryption key.
- **KEK:** key used to protect other keys.
- **Cryptoperiod:** policy-defined period during which a key may be used.
- **Crypto-erasure:** rendering data unreadable by destroying required keys.
