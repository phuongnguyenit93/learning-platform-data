# Algorithm Baseline: Verifiable Cryptographic Algorithm Selection Standards

## 1. What Is an Algorithm Baseline?

An **algorithm baseline** is an organization-approved rule set specifying **algorithms, protocols, parameters, key lengths, usage rules, and lifecycle statuses** permitted for each information-protection purpose. A baseline enables development and operations teams to select cryptography consistently, avoiding obsolete algorithms, weak configurations, unsafe implementations, or misusing a primitive for the wrong purpose.

In the **Encryption and Keys** chapter of the **SECURITY_SECURITY_ASSURANCE** module, a valuable baseline must answer:

- Which data requires protection, against what threats, and for how long?
- Should **symmetric encryption, public-key encryption, digital signatures, MACs, hashes, KDFs, or specific protocols** be used for that purpose?
- Which **mode, nonce/IV, tag, key size, curve, parameters, padding, and protocol version** apply to the algorithm?
- Who approves the baseline, who implements it, who manages keys, and who assesses evidence?
- Does the system verify runtime configurations, block downgrades, and detect off-baseline algorithm usage?
- When algorithms or keys weaken, keys leak, or new standards emerge, how does the organization **migrate, rotate, revoke, and reassess**?
- Is there sufficient evidence to prove the claim "data is protected by appropriate cryptography" within exact scope?

For instance, a Java/Spring Boot learning platform stores exams and grades. Recording "database encryption enabled" does not prove data is properly protected. You must know **algorithms and modes**, nonce generation, key storage, who can decrypt, whether backups are protected, how inter-service TLS behaves, and how the system responds to key compromise.

**Security assurance** connects risk → security requirements → baseline → implementation → testing → evidence → findings/remediation → continuous monitoring. An algorithm considered strong on paper can still be mis-implemented, run in the wrong mode, or have its key exposed.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish algorithms, cryptographic primitives, modes, parameters, protocols, and key management.
2. Design baselines aligned to data classification, threat models, protection lifetimes, and compliance mandates.
3. Classify algorithms into **approved, approved with conditions, deprecated, prohibited, or exception**.
4. Select appropriate algorithm families for encryption, AEAD, hashing, MAC, signatures, KDFs, key exchange, and TLS.
5. Recognize risks of nonce reuse, weak randomness, key reuse, downgrades, algorithm confusion, and hard-coded secrets.
6. Apply baselines across Java/Spring Boot, KMS/HSM, PKI, and CI/CD pipelines.
7. Build test matrices, evidence packages, deprecation/migration workflows, and crypto agility.

> **Principle:** Never approve an algorithm name detached from its usage. A baseline must state **algorithm + purpose + parameters + key management + deployment conditions + verification evidence**.

## 2. Why Does an Organization Need a Baseline?

Without a unified baseline, each team picks different libraries, algorithms, modes, and parameters. Consequences surface years later when systems resist upgrades or legacy data stays bound to weak keys/algorithms.

| Scenario | Problem | Assurance Consequence |
| --- | --- | --- |
| One service uses AES-GCM, another uses AES-ECB. | Lack of mode rules and implementation checks. | Cannot claim all data shares the same protection level. |
| Developer hashes passwords directly with SHA-256. | Fast hashes fail against password guessing. | Password database easily brute-forced if leaked. |
| Uses AES-CBC without MAC or with flawed padding checks. | Lacks integrity/authentication; can create padding oracles. | Ciphertext can be tampered with or leak plaintext. |
| Uses RSA-1024 for new certificates. | Weak parameters per modern baselines. | Cryptanalysis risks and policy non-compliance. |
| Generates IVs with `java.util.Random`. | PRNG unfit for cryptographic secrets. | Nonces/IVs become predictable or repeat. |
| Encryption key sits beside ciphertext in source repo. | Lacks separation of duties/key protection. | Anyone reading a data copy can also grab the key. |
| Checks configs only at deployment time. | Runtime drift or downgrades go undetected. | Stale evidence no longer represents current state. |
| Lacks crypto inventory. | Unknown where old algorithms/keys live. | Cannot assess impact during deprecation. |

A baseline establishes **a versioned reference point** shared by architects, developers, platform teams, assessors, and auditors. It also embeds policy into **code, configuration, CI checks, runtime telemetry, and change management**.

## 3. Distinguishing Algorithms, Primitives, Modes, Parameters, and Protocols

These terms are often used interchangeably yet describe distinct layers:

| Component | Meaning | Example |
| --- | --- | --- |
| **Cryptographic primitive** | Fundamental cryptographic function. | Encryption, hash, MAC, signature, key agreement. |
| **Algorithm** | Specific algorithm implementing the function. | AES, SHA-256, HMAC, RSA-PSS, ECDSA, Ed25519. |
| **Mode/construction** | Way of applying a primitive to process data or yield security properties. | GCM, CCM, XTS, HKDF construction. |
| **Parameter** | Parameter governing security and interoperability. | Key length, nonce length, tag length, curve, iteration count. |
| **Protocol** | Rules coordinating multiple algorithms and messages. | TLS 1.3, SSH, IPsec, OAuth token signing profiles. |
| **Implementation/provider** | Library, runtime, module, or hardware executing crypto. | JCA/JCE providers, OpenSSL, HSM, cloud KMS. |
| **Key management** | Lifecycle of generating, storing, distributing, using, rotating, revoking, and destroying keys. | KMS, HSM, envelope encryption, key rotation. |

**Example:** "Uses AES-256" leaves critical gaps: AES-GCM or CBC? How are nonces/IVs handled? Is the tag long enough? Where are keys generated and stored? Who can decrypt? How are keys rotated?

A solid baseline might specify:

```text
Purpose:        Protect stored exam data
Primitive:      Symmetric authenticated encryption
Algorithm:      AES-256-GCM (if required/approved by profile)
Nonce:          96-bit, unique under same key per construction
Authentication: 128-bit tag
Key source:     Securely generated DEK; KEK governed in KMS/HSM
Key scope:      Separate production / staging / development
AAD:            Tenant, object ID, schema version, purpose
Evidence:       Configs, KMS policies, test vectors, tamper tests, audits
```

This is a sample policy record; final selections must fit the organization's standards/versions and deployment limits.

## 4. Governance: Algorithm Statuses in the Baseline

Do not keep merely an "allowed/disallowed" binary list. Model **statuses and conditions** so teams know how to treat both new and legacy systems.

| Status | Meaning | How to Use |
| --- | --- | --- |
| **APPROVED** | Permitted for designated purposes and parameters. | Use for new systems and in-scope upgrades. |
| **APPROVED_WITH_CONDITIONS** | Permitted if explicit conditions are met. | E.g., algorithm allowed strictly for compatibility or bounded use cases. |
| **DEPRECATED** | Disallowed in new designs; existing systems require migration plans. | Assign owner, deadline, risk acceptance if needed, and track in inventory. |
| **PROHIBITED** | Forbidden within policy scope. | Block in CI/configs/runtime; detections must open findings. |
| **EXCEPTION** | Specific system granted temporary authority-approved waiver. | Scope, rationale, compensating controls, expiry, and remediation. |
| **NOT_ASSESSED** | Lacks sufficient basis to classify. | Do not assume approved; requires review. |

### Required Fields in a Baseline Record

- Baseline ID and version, effective date, approver.
- Purpose/use case and data classification.
- Primitive, algorithm, mode/construction, parameters, and protocol version.
- Providers/libraries/runtimes/HSM/KMS and configuration conditions.
- Key sizes, cryptoperiods, key separation, rotation/revocation rules.
- Compatibility constraints and legacy algorithms permitted solely to read old data.
- Status, review/deprecation dates, exception authority.
- Automated checks, runtime evidence, owners, and assessors.

**Never assign a global status to an algorithm name while ignoring purpose.** An algorithm suitable for checksum hashing in one context is unfit for password hashing; a storage mode suited to disk-sector encryption is unsuitable for arbitrary API messages.

## 5. Choosing Baselines by Risk and Data Lifespan

Baselines must be built from **security objectives**, not chasing the trendiest algorithm names.

| Factor | Question | Impact on Selection |
| --- | --- | --- |
| **Confidentiality** | Can attackers read data by capturing storage/network/backups? | Encryption, key separation, protocols. |
| **Integrity/authenticity** | Must tampering or forged messages be detected? | AEAD, MAC, digital signatures. |
| **Data sensitivity** | Public, internal, exam grades, PII, or secrets? | Protection strength, key access, audits, retention. |
| **Protection lifetime** | Must data stay secret for days or decades? | Key sizes, algorithm lifespan, PQC migration. |
| **Adversary capability** | Can attackers grab DBs, execute code, hijack cloud accounts, or worse? | Threat model, HSM/KMS, separation, protocols. |
| **Environment** | Mobile, browser, server, embedded, cloud, FIPS-mandated? | Compatible primitives/protocols/providers. |
| **Performance/availability** | Throughput, latency, offline access, recovery? | Modes, key hierarchies, caching, availability design. |
| **Interoperability** | Must diverse systems/vendors/protocols exchange data? | Standards-based suites, version negotiation, crypto agility. |
| **Compliance/contracts** | Are specific algorithms or validated modules mandated? | Approved algorithms/modules per exact profile. |
| **Operational maturity** | Do KMS, key custodians, rotation, and incident response exist? | Pick solutions operable securely in practice. |

### Data Classification Examples

| Data Class | Example | Baseline Considerations |
| --- | --- | --- |
| **Public** | Public course materials. | Distribution source integrity/authenticity; not all data needs dedicated encryption. |
| **Internal** | Non-secret configs, operational docs. | TLS in transit per policy, access control, integrity. |
| **Confidential** | Submissions, contact info, internal docs. | Encryption at rest/in transit, key access restrictions, audits. |
| **Restricted** | Exam grades, sensitive identifiers, secrets. | Stronger key governance, separation, access reviews, incident/retention controls. |
| **Cryptographic secrets** | DEKs, KEKs, private keys, API signing secrets. | KMS/HSM/secret vaults, strict access, rotation, zero source/log exposure. |

Never infer data class purely from table names. Maintain a **data inventory and owners**.

## 6. Symmetric Encryption: AES and ChaCha20

**Symmetric encryption** uses one shared secret key (or related derived keys) for encryption and decryption. It suits bulk data with high throughput, making key confidentiality and integrity paramount.

| Algorithm | Common Usage | Baseline Notes |
| --- | --- | --- |
| **AES-128** | Symmetric encryption/AEAD. | Strong protection for many apps; not every system inherently requires AES-256. |
| **AES-192** | Symmetric encryption. | Defined in AES yet uncommon in app profiles. |
| **AES-256** | Symmetric encryption/AEAD. | Selectable per data lifetime/profile; cannot compensate for weak key handling. |
| **ChaCha20-Poly1305** | AEAD, often helpful on hardware lacking AES acceleration. | Nonce and usage must follow spec/construction; never split ChaCha20 and Poly1305 arbitrarily. |

**Never invent encryption algorithms.** Use approved libraries/crypto providers, high-level APIs, and proper settings. Never rely on `java.util.Random`, custom XORs, bit rotations/shifts, or "Base64 encryption" to guard secrets.

### Key Length Does Not Equal Overall Security

AES-256 will not secure an application if:

- Keys are hard-coded or logged.
- GCM nonces repeat under the same key.
- Ciphertext goes unauthenticated.
- Attackers can call a decryption API arbitrarily.
- Plaintext leaks in caches, traces, or temp files.
- Key backups and recovery lack protection.

## 7. AEAD: Authenticated Encryption

**Authenticated Encryption with Associated Data (AEAD)** delivers both confidentiality and ciphertext authentication, while authenticating unencrypted metadata via **AAD**. It is the preferred choice for many new applications.

| Construction | Usage | Conditions to Govern |
| --- | --- | --- |
| **AES-GCM** | Widely used AEAD for apps and protocols. | Non-repeating nonces under same key; tag verified; spec parameters/usage limits met. |
| **AES-CCM** | AEAD in certain protocol/embedded contexts. | Nonce, tag length, and message limits per profile. |
| **ChaCha20-Poly1305** | Cross-platform AEAD. | Nonce uniqueness and key/nonce construction per RFC/spec. |

### What Is AAD Used For?

Suppose ciphertext holds a student's exam grades. AAD can include `tenantId`, `studentRecordId`, `purpose` (e.g., `grade-record`), `schemaVersion`, and `keyVersion`. If an attacker transplants student A's ciphertext into record B, decrypting with B's AAD fails authentication—**provided metadata comes from trusted sources and binds accurately**. AAD is not secret; it is authenticated alongside ciphertext.

### Critical Pitfalls

- Reusing a nonce with the same AES-GCM key.
- Ignoring authentication tag errors or returning partial plaintext.
- Truncating tags outside approved profiles.
- Skipping AAD checks or trusting client-supplied AAD.
- Reusing keys across undesigned purposes.
- Logging ciphertext/metadata carelessly when metadata carries sensitive info.

**AES-GCM is not an "automatic safe default."** Baselines must specify nonce strategies, key usage/rotation limits, tags, AAD, error handling, and tamper tests.

## 8. Legacy Modes and Specialized Use Cases

| Mode / Construction | Assessment | Baseline Handling |
| --- | --- | --- |
| **ECB** | Leaks repeating plaintext structure; unfit for general data encryption. | Prohibit in new apps; locate and migrate legacy uses. |
| **CBC** | Confidentiality only; demands separate integrity protection and flawless padding/error handling. | Avoid in new designs where AEAD fits; legacy allowed only conditionally with review. |
| **CTR** | Stream-like mode; unauthenticated; nonce/counter reuse is catastrophic. | Use only inside authenticated constructions with parameter controls. |
| **XTS** | Designed for sector/disk storage encryption; lacks AEAD-style authentication. | Strictly for block/sector storage profiles; never use on messages/API payloads. |
| **GCM** | AEAD. | Preferred when matching profile; enforce nonce and tag checks. |
| **CCM** | AEAD. | Only when protocol/device profiles require and limits are verified. |

Never encrypt a JSON record with XTS and assume it is authenticated. Never stitch "AES-CBC + SHA256" manually lacking standard constructions, MAC-then/encrypt-then ordering, and error handling. Legacy compatibility requires **threat models, compensating controls, expiry, and migration plans**.

## 9. Hash Functions: Integrity, Fingerprints, and Limitations

A **cryptographic hash** maps arbitrary-length input to a fixed-size digest. Hashing is not encryption: there is no decryption key and no inherent guarantee of who created the data.

| Algorithm | Baseline Guidance | Notes |
| --- | --- | --- |
| **SHA-256 / SHA-384 / SHA-512** | Approved for many hashing/signature uses per standards. | Common choice; evaluate output/strength against protocols. |
| **SHA-3 family** | Approvable per profile. | Distinct structure from SHA-2; apply per specification. |
| **SHA-1** | Deprecated/prohibited for new signatures and collision-resistance claims. | Evaluate legacy verification separately; never issue new SHA-1 signatures. |
| **MD5** | Prohibited for security-sensitive integrity/signature uses. | Collision flaws; never rely on for authenticity. |

### Hashes Do Not Replace MACs or Signatures

If a client sends data beside a SHA-256 digest, an attacker can alter both. When proving data came from a secret-holder, use a **MAC**; when verifying via public keys, use a **digital signature** per protocol.

### Password Hashing Is a Separate Use Case

Never run raw SHA-256/SHA-512 directly on passwords. Passwords have low entropy and attackers test billions of candidates offline. Use **dedicated password hashing/KDFs** with unique salts and tuned cost parameters (see KDF section below).

## 10. MAC and HMAC: Secret-Based Message Authentication

A **Message Authentication Code (MAC)** enables holders of a shared secret to verify integrity and source authenticity within a shared-key model.

| Construction | Purpose | Conditions |
| --- | --- | --- |
| **HMAC-SHA-256 / HMAC-SHA-384** | Authenticates messages/API payloads or derives/verifies per fitting profiles. | Sufficient key entropy, key separation, constant-time comparison. |
| **KMAC** | SHA-3-based MAC per specification. | Use only if approved by provider/protocol. |
| **Poly1305** | MAC inside constructions like ChaCha20-Poly1305. | Never reuse one-time keys or separate from spec. |

Never hand-roll `hash(secret || message)` as a MAC. Use standard HMAC constructions and vetted libraries. When comparing tags/MACs, prevent timing leaks via constant-time comparison APIs.

**HMAC and digital signatures differ:** HMAC verifiers also hold the secret and can thus forge MACs; digital signatures sign with private keys and verify with public keys, fitting asymmetric trust/distribution models.

## 11. Digital Signatures: Verifying Origin and Integrity

Digital signatures are not encryption. They help confirm data was signed by the matching private-key holder and remained intact per construction, yet **do not prove the signer holds business authority** or that claims inside are truthful.

| Algorithm Family | Example | Baseline Conditions |
| --- | --- | --- |
| **RSA signatures** | RSA-PSS with approved hashes. | Key size/profile, padding, digest, randomness, library support. |
| **ECDSA** | P-256/P-384 per profile. | Approved curves; safe nonce/signing implementation; public key validation. |
| **EdDSA** | Ed25519/Ed448. | Use only when permitted by protocols, providers, and compliance profiles. |
| **DSA/SHA-1 legacy** | Legacy systems. | Disallowed in new designs; inventory/deprecation/migration. |

### Signature Flaws to Catch

- Mixing RSA encryption padding with signature padding or vice versa.
- Accepting signing algorithms chosen by untrusted headers/requests.
- Skipping certificate chain, revocation/status, key usage, or trust anchor checks required by protocol.
- Reusing one environment's key in another environment.
- Leaving private keys in source code, images, logs, or unmanaged developer laptops.
- Lacking key rotation/revocation and historical signature verification rules.

**RSA-PSS** is generally favored for new RSA signatures where supported; **RSA PKCS#1 v1.5 signatures** may persist for compatibility yet require standards/protocol/policy evaluation. Never conflate all PKCS#1 v1.5 usages: encryption padding and signature encoding are separate use cases.

## 12. Key Agreement and Key Exchange

Key agreement lets two parties derive a shared secret across a public channel, powering TLS and modern protocols.

| Family | Example | What Baseline Must Specify |
| --- | --- | --- |
| **ECDH** | P-256, P-384 per profile. | Curves, public-key validation, protocol context, key derivation. |
| **X25519** | ECDH function common in modern protocols. | Protocol/provider/compliance compatibility and context binding. |
| **Finite-field DH** | Standardized FFDHE groups. | Group sizes, parameter validation, and protocol. |
| **Static RSA key transport** | Legacy TLS configurations. | Avoid in new TLS designs; favor forward-secret key exchange. |

Never use raw shared secrets directly as AES keys without protocol KDF/context separation. Key agreement must pair with **authentication** to stop man-in-the-middle attacks; unauthenticated ECDH does not verify peer identities.

## 13. TLS and Protecting Data in Transit

TLS baselines must specify **protocol versions, cipher suite policies, certificates, key exchange, peer verification, and lifecycles**, not merely an HTTPS flag.

| Protocol | Guidance |
| --- | --- |
| **TLS 1.3** | Preferred for new connections when systems and clients support it. |
| **TLS 1.2** | Approvable with secure cipher suites and profile compatibility. |
| **TLS 1.1 / TLS 1.0 / SSL** | Deprecated/prohibited for new systems; remove via migration plans. |
| **Cleartext HTTP for sensitive data** | Prohibited except strictly approved isolated channels/conditions; never transmit secrets across untrusted networks. |

### TLS Baseline Checks

- Live runtime-negotiated TLS versions and cipher suites.
- Certificate chains, SAN/hostname checks, trust stores, and expiries.
- Server private key storage and permissions.
- Mutual TLS (if applicable): client certificate identities and authorization.
- Blocking downgrades to weaker protocols/ciphers absent policy approval.
- TLS termination at load balancers/service meshes; are **all post-termination hops** protected?
- Certificate/key rotation, revocation, and expiry alerts.
- Never disabling certificate validation just to clear connection errors.

**TLS does not replace encryption at rest** and never shields plaintext inside apps, logs, memory dumps, or backups.

## 14. Password Hashing and Key Derivation Functions

Distinguish these two use cases:

- **Password hashing:** protects password verifiers upon DB compromise; must make each offline guess computationally expensive.
- **KDF (Key Derivation Function):** derives keys from high-entropy inputs/secrets or passwords via specialized constructions.

| Construction | Purpose | Baseline Conditions |
| --- | --- | --- |
| **Argon2id** | Memory-hard password hashing. | Unique salts; memory/time/parallelism tuned to environment and library version. |
| **scrypt** | Memory-hard password hashing. | Strong parameters, unique salts, resource bounds. |
| **bcrypt** | Common/legacy password hashing. | Cost factors, input length limits, version handling. |
| **PBKDF2** | Password-based KDF useful in specific compliance/provider contexts. | HMAC/hash, policy-aligned iteration counts, unique salts. |
| **HKDF** | Derives keys from appropriately high-entropy keying material. | Salt/info/context separation and output length per use case. |

### Password Hashing Rules

1. Random, unique salt per password; store salt with verifier.
2. Benchmark cost parameters on real infrastructure and raise per policy.
3. Include version/metadata to rehash upon login when baselines tighten.
4. Any pepper must live separately in a secret manager/KMS, never in the same DB.
5. Rate limiting and MFA remain vital; password hashing doesn't stop credential stuffing.
6. Never log passwords, secret salts/peppers, full verifiers, or reset tokens.

**Never apply fast hashes like raw SHA-256** to passwords. Where FIPS-validated modules are mandated, verify the password KDF and implementation fit validated profiles; never assume compliance merely from algorithm names.

## 15. Randomness, Nonces, IVs, and Salts

Random values play distinct roles:

| Value | Role | Rule |
| --- | --- | --- |
| **Key** | Secret controlling encryption/MAC/signatures. | Cryptographic random/key gen or KMS/HSM; check entropy and access. |
| **Nonce** | Single-use/non-repeating value per construction. | Guarantee uniqueness per key; never reuse arbitrarily. |
| **IV** | Initialization vector per mode/protocol. | Length and uniqueness/unpredictability per exact mode/spec. |
| **Salt** | Differentiates password hashes/KDFs across records. | Random, unique; need not be secret. |
| **Challenge** | Anti-replay in protocols. | Unpredictable/fresh and bound to session/context. |
| **Ephemeral key** | Temporary key for key agreement. | Freshly generated per protocol; never reused against spec. |

### In Java

- Use `java.security.SecureRandom` or fitting APIs/providers for cryptographic randomness.
- Never use `java.util.Random`, timestamps, simple UUIDs, or hashed usernames as encryption keys/nonces.
- Never invent counter-based nonce schemes without proven atomicity, rollback safety, multi-node coordination, and persistence.
- For AES-GCM, 96-bit nonces are standard; baselines must guarantee **zero nonce repeats under one key** and enforce usage/rotation caps per chosen standard.
- Password hash salts require uniqueness, not secrecy.

**Nonce reuse in AES-GCM is a severe defect** capable of breaking confidentiality and authenticity. If a system cannot prove nonce uniqueness/bounds, re-evaluate design and key scoping rather than tweaking one line of code.

## 16. Key Management: Strong Algorithms Still Fail with Weak Keys

Key management spans the entire key lifecycle:

```mermaid
flowchart TD
    A["Governance: purpose, owner, cryptoperiod"] --> B["Generate / import key securely"]
    B --> C["Store in KMS / HSM / protected vault"]
    C --> D["Authorize and use under policy"]
    D --> E["Monitor usage and audit"]
    E --> F{"Rotate, compromise or retire?"}
    F -- "Rotate" --> G["Create new key version / rewrap"]
    G --> D
    F -- "Compromised" --> H["Revoke, contain, assess exposure"]
    H --> I["Re-encrypt / restore / investigate"]
    F -- "Retire" --> J["Destroy when approved and retention permits"]
    I --> J
```

### Key Lifecycle

| Phase | Required Controls | Evidence |
| --- | --- | --- |
| **Plan** | Purpose, owner, key type, cryptoperiod, backup/recovery, access policies. | Key inventory/design approval. |
| **Generate** | CSPRNG/KMS/HSM, approved entropy and algorithms. | KMS audit/config, module/provider evidence. |
| **Distribute/import** | Secure channels, authentication, dual control where appropriate. | Import logs, approvals, key custody. |
| **Store** | Non-exportable where fitting, least privilege, separation of duties. | KMS/HSM policies, access reviews. |
| **Use** | Workload identity, allowed operations, scope, rate/usage limits. | API logs, key-use audits, anomaly detection. |
| **Rotate** | Per cryptoperiod/risk/event, controlled multi-version support. | Rotation records, decrypt/re-encrypt tests. |
| **Revoke/compromise** | Disable/revoke, incident response, impact assessment. | Revocation evidence, incident timelines. |
| **Archive/retain** | Preserve verify/decrypt capability for retention data under narrow rights. | Archive policies, access tests. |
| **Destroy** | Safe destruction once zero obligations remain, checking backups/replicas. | Destruction records, verification. |

### Minimum Key Inventory

- Key ID, key version, algorithm, key size/curve, purpose, environment.
- Owner, service/workload identity, and business data scope.
- KMS/HSM/provider, region, exportability, access policy.
- Created/activated/last-used/rotated/expiry/revocation/destroy timestamps.
- Cryptoperiod, rotation triggers, dependencies, and recovery/backups.
- Certificate/key references, associated data/ciphertext formats.
- Exceptions, last review, evidence refs, and next assessment.

**Never store raw keys in inventories or tickets.** Use key identifiers and references; protect secret material properly.

## 17. KMS, HSM, and Envelope Encryption

**KMS** provides key management services; an **HSM** is hardware/partitions guarding operations and key material per deployment model. Using KMS/HSM does not ensure proper config automatically, yet supports access controls, audits, key separation, and cryptographic ops.

### Envelope Encryption

A common pattern:

1. KMS/HSM governs **Key Encryption Keys (KEKs)** or key-wrapping operations.
2. Services generate or request fitting **Data Encryption Keys (DEKs)**.
3. DEKs encrypt data via AEAD inside approved apps or services.
4. KEKs protect DEKs (wrapping/encrypting) for storage alongside ciphertext metadata.
5. On decrypt, authorized services ask KMS to unwrap the DEK and decrypt ciphertext.

```mermaid
flowchart LR
    APP["Spring Boot service"] -->|"Request DEK"| KMS["KMS / HSM"]
    KMS -->|"Plain DEK (protected channel / scoped use)"| APP
    APP -->|"AEAD encrypt + AAD"| CIPH["Ciphertext + nonce + tag"]
    APP -->|"Wrap DEK under KEK"| KMS
    KMS -->|"Wrapped DEK"| STORE[("Database / object storage")]
    CIPH --> STORE
    STORE -->|"Ciphertext + wrapped DEK"| APP
    APP -->|"Authorized unwrap"| KMS
```

### Metadata Stored Alongside Ciphertext

- Algorithm/construction and format version.
- Key ID/version or wrapped DEK reference.
- Nonce/IV and AEAD tag.
- AAD context or sufficient trusted data to reconstruct AAD.
- Ciphertext and schema/data version.

**Never store plaintext DEKs with ciphertext.** Examine memory handling, caching, process dumps, telemetry, and key lifetimes inside services. KMS policies must constrain who can invoke encrypt/decrypt/unwrap and on which resources.

### Key Separation

Separate keys by **purpose, environment, tenant, or data class** where risk/architecture dictates. Never share one secret for password resets, JWT signing, database encryption, and HMAC audits. If one key leaks, blast radius must not spread across unrelated functions.

## 18. Rotation, Re-encryption, and Cryptoperiods

**Key rotation** switches keys on schedule or triggers; **re-encryption** moves data to new keys/algorithms. These can be distinct actions:

- Using envelope encryption with per-object/batch DEKs allows **rewrapping DEKs** under a new KEK without decrypting and re-encrypting every payload, depending on design.
- Where DEKs encrypt data directly, batch decrypt/re-encrypt jobs with integrity checks and migration tracking may be required.
- For signatures, rotating a signing key doesn't invalidate old signatures; retain public keys/certificates and historical verification policies appropriately.
- Upon key compromise, scheduled rotation isn't enough: **revoke/contain immediately per incident plans** and scope impacted data/credentials.

### Cryptoperiods Have No Single Number for All Keys

Lifespans hinge on key type, exposure, operation volume, protocol, standards/laws, rotation mechanics, and compromise impact. Baselines must reference approved guidance and risk decisions—never impose "rotate every key every 90 days" without distinguishing:

- Object- or dataset-level DEKs.
- KEKs inside KMS.
- TLS server certificates/private keys.
- JWT signing keys.
- HMAC integration secrets.
- Password hashing parameters (not key rotation in the same sense).
- Long-term signing/archive keys.

### Migration Must Preserve Valid Data Readability

When changing algorithms, support reading legacy formats during a controlled phase, migrate to the new format, verify checksums/authentication, and monitor remaining unmigrated shares. Upon completion, block new encryptions under legacy algorithms while **retaining old decrypt/verify capability** where retention demands under tight safeguards.

## 19. PKI and Certificate Lifecycles

Public-key cryptography often relies on **Public Key Infrastructure (PKI)** binding public keys to identities/subjects via certificates and trust chains.

### Components to Inspect

- CA hierarchy, trust anchors, and issuance policies.
- Subject/SAN, key usage, extended key usage, and validity.
- Algorithms, key sizes/curves, signature algorithms.
- Certificate issuance, renewal, rotation, revocation/status.
- Private key storage, exportability, and access control.
- Hostname verification and trust-store governance.
- Certificate transparency/monitoring if profile applies.
- Expiry alerts, emergency replacement, and dependency inventories.

### Common Errors

- Disabling hostname verification or trusting all certificates to "fix TLS."
- Using self-signed certificates without explicit trust/bootstrap policies.
- Certificates expiring without monitoring alerts.
- Sharing one private key across services/tenants.
- Failing to revoke certificates after key compromise or server retirement.
- Using certificates contrary to key usage/profile constraints.

**A valid certificate does not prove business authorization.** mTLS authenticates workload identities per trust configs; services must still check roles/scopes and resource rights.

## 20. FIPS and Compliance Profiles: Algorithm Approval vs. Module Validation

In environments requiring **FIPS**, distinguish:

- **Standardized/permitted algorithms** in the applicable profile.
- **Cryptographic modules** evaluated/validated against exact requirements.
- **Configuration and operational environment** falling within certification/validation scope.
- **Applications actually calling approved modules/providers** rather than silently falling back elsewhere.

FIPS 140-3 governs cryptographic module validation. An algorithm appearing in FIPS standards **does not prove** an app uses a validated module; conversely, a validated module does not guarantee all app APIs/configs are used properly or key management addresses every risk.

### Evidence to Review in Compliance Profiles

1. Are certificate/module identifiers and validation statuses suitable?
2. Are module versions, providers, runtimes, and operating environments in scope?
3. Are algorithm implementations and parameters approved per profile?
4. Are there fallbacks to unapproved providers?
5. Do key generation/import/storage/access follow requirements?
6. Are module/provider updates or expiring validations governed?

**Never self-label "FIPS compliant"** merely for using AES-256 or running on cloud KMS. Formal evidence and scope assessment are mandatory.

## 21. Crypto Agility: Swapping Algorithms Without Rewriting Everything

**Crypto agility** is the ability to switch algorithms, parameters, providers, or protocols smoothly when standards shift, keys compromise, or new mandates arrive.

| Hard-to-Upgrade Design | Agility-Supporting Design |
| --- | --- |
| Hard-codes `AES/GCM/NoPadding` across modules with no format version. | Managed crypto service/abstraction, versioned formats, allowlisted algorithm IDs. |
| Key IDs hard-coded in source. | Policy-driven key resolver by ID; clients barred from arbitrary keys. |
| Legacy data lacks algorithm metadata. | Ciphertext envelope records algorithm/format/key version. |
| Requires big-bang single-deploy migration. | Dual-read/controlled-write, batched migration, progress metrics, rollback plans. |
| Lacks crypto inventory. | CBOM/crypto inventory, dependency scans, owners. |
| Cannot inspect runtime-negotiated algorithms. | Telemetry/config conformance and downgrade detection. |

Agility does not mean runtime accepts arbitrary algorithms from headers/requests. **Allowlists must be enforced**; clients cannot demand downgrades or weaker ciphers.

## 22. Post-Quantum Cryptography (PQC) Readiness

Future large-scale quantum computers could weaken certain current public-key constructions, notably factoring- and discrete-logarithm-based systems. This creates **harvest now, decrypt later** exposure for data requiring multi-decade confidentiality.

### Readiness Steps

1. **Inventory:** locate TLS, VPN, PKI, signing, key exchange, certificates, libraries, and hardware.
2. **Classify lifetimes:** identify data needing 10–20+ years of secrecy vs. short-lived data.
3. **Map dependencies:** vendors, protocols, firmware, client ecosystems, HSM/KMS, interoperability.
4. **Follow standards:** track NIST PQC standards and authority-selected migration profiles.
5. **Pilot safely:** test hybrid key establishment or PQC profiles where supported and approved.
6. **Plan migrations:** certificate sizes, handshake sizes, performance, storage, logging, backups, recovery, fallbacks.
7. **Avoid premature custom crypto:** never stitch post-quantum primitives with ECDH/RSA outside vetted profiles.

### Published NIST PQC Standards

First post-quantum FIPS standards published by NIST in 2024 include:

- **FIPS 203 – ML-KEM:** key encapsulation mechanism.
- **FIPS 204 – ML-DSA:** digital signature.
- **FIPS 205 – SLH-DSA:** stateless hash-based digital signature.

Baselines must record **versions/profiles and purposes**; never equate KEM with direct encryption or signing. Protocol compatibility, provider validation, certificate ecosystems, and migration guidance must be evaluated before production rollout.

**PQC is not a reason to automatically replace AES-256** across all use cases. Prioritize inventorying public-key dependencies and long-confidentiality-lifetime data; symmetric algorithms follow different impact evaluations.

## 23. Java/Spring Boot: Encrypting Data with AES-GCM

The example below illustrates **Java Cryptography Architecture (JCA)** with AES-GCM. Keys come from KMS/secure key providers; the lesson includes zero real keys and never derives keys from passwords.

### 23.1. Encrypting with Random Nonce and AAD

```java
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AeadEncryption {
    private static final int NONCE_BYTES = 12; // 96-bit GCM nonce
    private static final int TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    public record EncryptedValue(
            String formatVersion,
            String keyId,
            byte[] nonce,
            byte[] ciphertextAndTag) {}

    public static EncryptedValue encrypt(
            byte[] plaintext,
            byte[] aad,
            SecretKey dataKey,
            String keyId) throws Exception {

        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, dataKey,
            new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);

        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        return new EncryptedValue(
            "v1", keyId, nonce, ciphertextAndTag);
    }
}
```

**Critical conditions:**

- Data keys must originate from approved mechanisms with key ID/version and scope—never hard-coded.
- 96-bit nonces come from `SecureRandom`, yet systems must still govern **nonce uniqueness/usage caps** per key and construction. Randomness alone does not excuse ignoring collision/volume limits.
- AAD must derive from trusted metadata (e.g., tenant/object/purpose/version), never raw client inputs.
- `doFinal` appends the authentication tag per provider; never strip tags or omit nonces/key IDs/format versions.
- Production requires key rotation, exception handling, memory hygiene, serialization, and auditing.

### 23.2. Decrypting and Checking Authentication Tags

This is a **method excerpt** referencing `EncryptedValue` from above. `KeyResolver`, `UnsupportedCryptoFormatException`, and `InvalidCiphertextException` are app-defined types; implement resolvers with allowlists, scope/purpose checks, and safe error mapping. This excerpt is not a standalone compilable class.

```java
public static byte[] decrypt(
        EncryptedValue value,
        byte[] trustedAad,
        KeyResolver keyResolver) throws Exception {

    if (!"v1".equals(value.formatVersion())) {
        throw new UnsupportedCryptoFormatException();
    }

    // Resolver enforces an allowlisted key ID and purpose/scope.
    SecretKey dataKey = keyResolver.resolveForDecrypt(value.keyId());
    if (value.nonce().length != 12) {
        throw new InvalidCiphertextException();
    }

    Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
    cipher.init(Cipher.DECRYPT_MODE, dataKey,
        new GCMParameterSpec(128, value.nonce()));
    cipher.updateAAD(trustedAad);

    // Authentication failure must reject the whole message.
    return cipher.doFinal(value.ciphertextAndTag());
}
```

**Never return partial plaintext on tag failure.** Never log raw ciphertext/plaintext/keys; distinguish errors internally for debugging while avoiding leaking to callers whether the key ID or specific tag failed.

### 23.3. Building Structured AAD

Also a method excerpt inside a Java class; requires importing `java.util.UUID` and `java.nio.charset.StandardCharsets`. Delimiter concatenation illustrates the concept; production requires unambiguous, versioned canonical encoding.

```java
static byte[] buildAad(
        UUID tenantId, UUID recordId, String purpose, int schemaVersion) {
    String canonical = tenantId + "|" + recordId + "|"
        + purpose + "|" + schemaVersion;
    return canonical.getBytes(StandardCharsets.UTF_8);
}
```

Illustrative serialization. Production needs **unambiguous canonical encoding**, length-prefixing or stable binary formats, versioning, and schema-change tests. Reconstruct AAD strictly from trusted server-side sources.

## 24. Spring Boot Configuration and Crypto Policy

Do not let individual services pick providers or ciphers. Build a **central crypto policy component** exposing approved constructions and rejecting off-baseline configurations.

### Sample Policy Configuration (Illustrative)

```yaml
security:
  cryptography:
    policy-version: "crypto-baseline-2026-01"
    encryption:
      approved:
        - "AES/GCM/NoPadding"
      tag-bits: 128
      nonce-bits: 96
      key-source: "managed-kms"
      aad-required: true
    password-hashing:
      approved: "argon2id"
      per-account-salt: true
      parameters-managed-by: "password-policy"
    signatures:
      approved:
        - "RSASSA-PSS"
        - "SHA256withECDSA"
      key-source: "managed-signing-key"
    tls:
      minimum-version: "TLSv1.2"
      preferred-version: "TLSv1.3"
      reject-legacy-protocols: true
```

This is an **illustrative** configuration, not a standard Spring Boot schema and cannot simply be pasted to secure TLS/crypto. Properties, providers, and parameters require typed config/validation; tests must verify runtime states and cipher negotiations.

### PasswordEncoder in Spring Security

For passwords, use a reviewed password-hashing implementation:

```java
// Example API; verify constructor/defaults against the project's
// actual Spring Security version and the approved password policy.
PasswordEncoder encoder =
    Argon2PasswordEncoder.defaultsForSpringSecurity_v5_8();

String verifier = encoder.encode(rawPassword);
boolean matches = encoder.matches(candidatePassword, verifier);
```

**Never blindly accept defaults without review:** cost/memory/parallelism must fit production capacity, library versions, and compliance constraints. Never log `rawPassword`; support upgrading verifiers when parameters change and track un-rehashed accounts.

## 25. JWT, JWS, and Algorithm Confusion

Systems using JWT require baselines for **token signing/validation**. Never let tokens dictate trusted algorithms solely via headers.

| Check | Requirement |
| --- | --- |
| `alg` | Accept only allowlisted algorithms per issuer/profile; reject `none` and unapproved algorithms. |
| `kid` | Resolve keys solely from configured/allowlisted sources; block arbitrary URLs/paths from tokens. |
| Signature | Verify exact key, algorithm, and key usage. |
| `iss` | Exact issuer bound to tenant/trust domain. |
| `aud` | Token intended for exact API/client. |
| `exp`, `nbf`, `iat` | Validity and clock skew per policy. |
| Token type/use | Never accept ID tokens as access tokens or vice versa. |
| Key rotation | Support controlled overlap/retirement and previously issued tokens. |

**Never write custom JWT parsers/crypto.** Use explicitly configured, updated frameworks/libraries and negative tests. A valid signature doesn't prove an IdP-issued role claim reflects current business permissions; apps still enforce authorization and lifecycles.

## 26. Algorithm Deprecation and Migration

Algorithms become deprecated via cryptanalysis, computing advances, protocol flaws, implementation defects, or new standards. Organizations need a **detect → classify → decide → migrate → verify → retire** workflow.

### Workflow

1. **Discover:** scan source, dependencies, configs, certificates, traffic, DB formats, KMS keys, and vendor products.
2. **Inventory:** map algorithms/parameters/providers to data, services, owners, and protection lifespans.
3. **Assess:** evaluate weakness severity, exploitability, confidentiality lifetime, and compliance impact.
4. **Set status:** APPROVED, DEPRECATED, or PROHIBITED with effective dates and conditions.
5. **Plan:** target algorithm/profile, compatibility, key migration, data re-encryption, rollback, and owners.
6. **Pilot:** test with synthetic data, realistic load, interoperability, and recovery.
7. **Migrate:** controlled rollout; dual-read/controlled-write if needed, tracking progress and errors.
8. **Verify:** confirm migrated data, zero new legacy encryptions, negative/downgrade tests.
9. **Retire:** revoke/destroy legacy keys once safe and retention rules permit; retain evidence.

### Deprecation Examples

| Legacy | Action |
| --- | --- |
| SHA-1 certificate signatures | Block new issuance; inventory old chains; migrate CAs/certs per profile and check client trust. |
| TLS 1.0/1.1 | Remove from new listeners; gauge client compatibility; migrate clients/servers; verify zero negotiation. |
| AES-ECB | Block on new data; locate old formats, migrate to AEAD with integrity. |
| Below-policy RSA key sizes | Inventory certs/keys; generate new keys; swap certs, rotate, verify trust. |
| Legacy password hashes | Rehash on login or migrate via approved flows; secure resets for dormant accounts. |

**Never remove legacy decryption prematurely.** If legacy data must remain readable legally, keep old decrypt/verify keys in restricted boundaries until migration/retention finishes.

## 27. Threat Modeling for Algorithm Baselines

| Threat ID | Scenario | Impact | Control |
| --- | --- | --- | --- |
| **THR-CRY-01** | Developer uses off-baseline mode/algorithm. | Weakened confidentiality/integrity. | Approved libraries/APIs, CI scanning, code reviews. |
| **THR-CRY-02** | GCM nonce reused under same key. | Loss of confidentiality and authenticity. | Nonce strategy, usage caps, tests, key rotation. |
| **THR-CRY-03** | Key hard-coded in Git/image/log. | Attackers decrypt/sign/impersonate. | Secret scanning, KMS/HSM, key separation, incident response. |
| **THR-CRY-04** | TLS downgraded or weak cipher negotiated. | MITM or weak cryptographic protection. | Protocol allowlists, negotiation tests, telemetry. |
| **THR-CRY-05** | JWT algorithm confusion/`kid` injection. | Forged tokens accepted. | Strict algorithm/key allowlists, trusted issuers/key sources. |
| **THR-CRY-06** | Passwords stored with fast SHA-256. | Offline cracking upon DB leak. | Argon2id/scrypt/PBKDF2 policy, salts, rate limiting, MFA. |
| **THR-CRY-07** | HMAC/signing key shared across dev/prod. | Cross-environment blast radius. | Environment separation, access reviews. |
| **THR-CRY-08** | Overbroad KMS role decrypts all data. | Compromised service/insider bulk-decrypts data. | Least privilege, context conditions, rate/anomaly monitoring. |
| **THR-CRY-09** | Uninventoried legacy algorithm persists. | Missed in migrations or exploited. | Crypto inventory/CBOM, runtime discovery, owner attestations. |
| **THR-CRY-10** | Compromised key rotated only on schedule. | Attackers continue abusing leaked key. | Emergency revoke/incident playbooks. |
| **THR-CRY-11** | Expired cert / misconfigured CA trust. | Service outages or trusting wrong peers. | PKI inventory, expiry/revocation tests. |
| **THR-CRY-12** | Custom unstandardized PQC hybridization. | Interoperability/security failures. | Follow approved standards/profiles, pilots, reviews. |

Threat models must connect **data flows, key boundaries, trust boundaries, and attacker capabilities**. Not every crypto incident is an algorithm flaw; many stem from key custody, authorization, deployment, or operational failures.

## 28. Sample Control Baseline for Algorithm Governance

These IDs are **educational samples** to help organizations build control registers—not official NIST/ISO clauses.

| Control ID | Objective | Evidence / Assessment |
| --- | --- | --- |
| **CRY-01** | Algorithm inventory/CBOM mapped by service, data class, and owner. | Source/dependency/config/runtime scans, reconciliation. |
| **CRY-02** | Every algorithm/mode/parameter holds clear baseline status. | Approved policy version, allowlists, exception register. |
| **CRY-03** | Primitives used strictly for intended purposes. | Design reviews: encryption vs. hash/MAC/signature/KDF. |
| **CRY-04** | AEAD/nonces/IVs/tags/AAD properly constructed. | Unit/property tests, tamper/nonce tests, code reviews. |
| **CRY-05** | Password storage uses dedicated password hashing. | Config/encoded-hash reviews, parameter tests, zero fast-hash paths. |
| **CRY-06** | Random/key gen uses fitting CSPRNG/KMS/HSM. | Provider configs, KMS generation audits, negative scans. |
| **CRY-07** | Key access, separation, rotation, revocation, and destruction governed. | Key inventories, IAM policies, rotation/revocation tests. |
| **CRY-08** | TLS/protocols/certificates comply with baseline. | Runtime handshake scans, cert validation/expiry tests. |
| **CRY-09** | JWT/signature verification blocks algorithm confusion/downgrades. | Wrong-key/alg/issuer/aud/type tests. |
| **CRY-10** | Crypto modules/providers meet compliance profiles if applicable. | Validation evidence, module/version/runtime verification. |
| **CRY-11** | Legacy algorithms carry deprecation/migration deadlines. | Crypto inventories, migration metrics, exception/retire evidence. |
| **CRY-12** | Crypto agility and PQC readiness match data lifetimes. | Dependency inventories, migration plans, pilot assessments. |
| **CRY-13** | Crypto errors and key compromises have detection/response. | Alert tests, incident playbooks, revoke/restore drills. |
| **CRY-14** | Evidence, findings, owners, and periodic reviews maintained. | Assessment reports, retests, risk decisions, review records. |

## 29. Test Matrix: Proving Baseline Enforcement

| Test ID | Scenario | Expected Result |
| --- | --- | --- |
| **TC-CRY-01** | New service uses approved baseline algorithm/mode. | CI/config validation accepts for fitting use case. |
| **TC-CRY-02** | Developer adds AES-ECB into production module. | CI/policy gate catches and blocks. |
| **TC-CRY-03** | AES-GCM ciphertext modified by one bit. | Decryption fails authentication; zero plaintext returned. |
| **TC-CRY-04** | Tenant/object AAD mismatch. | Decryption fails; zero cross-record reads. |
| **TC-CRY-05** | Nonce repeated under same key in test harness. | Nonce guard detects or test proves construction prevents reuse. |
| **TC-CRY-06** | Un-allowlisted key ID sent to decrypt API. | Rejected; zero arbitrary KMS calls. |
| **TC-CRY-07** | KMS role lacks decrypt permissions. | Operation denied and audited. |
| **TC-CRY-08** | Password verifier uses fast hash or lacks salt. | Policy test/scan fails; release blocked. |
| **TC-CRY-09** | Password hashing parameters fall below baseline. | Rejected or logged as finding; clear migration path. |
| **TC-CRY-10** | TLS client attempts TLS 1.0/1.1 or banned cipher. | Handshake rejected. |
| **TC-CRY-11** | TLS cert has wrong hostname/expired/untrusted. | Client/server rejects per policy without disabling validation. |
| **TC-CRY-12** | JWT uses `alg=none`, wrong key, or off-allowlist algorithm. | Token rejected. |
| **TC-CRY-13** | JWT has valid signature yet wrong issuer/audience/type. | Token rejected. |
| **TC-CRY-14** | Signing key rotation inside overlap window. | New key active; old key restricted to verify per policy/window. |
| **TC-CRY-15** | DEK rewrapped to new KEK. | Ciphertext remains decryptable; old wrapped DEK retired per plan. |
| **TC-CRY-16** | KMS/provider unavailable. | Safe failure behavior; zero unpermitted key/plaintext fallbacks. |
| **TC-CRY-17** | Simulated key compromise in tabletop/lab. | Revoke, rotate, scope assessment, incident evidence per playbook. |
| **TC-CRY-18** | Certificate nearing expiry. | Alerts/renewal workflows fire before outage. |
| **TC-CRY-19** | Legacy ciphertext needs post-migration decryption. | Only authorized readers read legacy; data verified and re-encrypted. |
| **TC-CRY-20** | Source contains synthetic canary key/secret. | Secret scanner flags; pipeline handles per policy. |
| **TC-CRY-21** | Runtime config drifts off baseline. | Monitoring/attestation fires alert/finding. |
| **TC-CRY-22** | FIPS provider expected yet app falls back elsewhere. | Runtime compliance check catches mismatch. |
| **TC-CRY-23** | PQC/hybrid pilot meets incompatible client. | Approved profile fallback/negotiation—no arbitrary downgrade. |
| **TC-CRY-24** | Algorithm baseline version changes. | Impact analysis, regression, approvals, and evidence updated. |

### Testing Must Cover

- **Positive:** valid format/algorithm/key decrypts/verifies cleanly.
- **Negative:** tampered ciphertext/tag/signature/cert/token/parameter rejected.
- **Failure:** KMS down, revoked key, provider mismatch, clock skew, rotation overlap.
- **Concurrency/scale:** multi-node nonce/key usage, throughput, queue retries, migration batches.
- **Compatibility:** legacy clients/protocols/certs/key versions within permitted scope.
- **Runtime:** live post-deploy configuration, not solely unit tests.

Never run unapproved fuzz/penetration tests against production HSMs/KMSs; use test environments or approved test workflows.

## 30. Evidence Package for Security Assurance

| Artifact | What It Must Show | Limitations to Note |
| --- | --- | --- |
| **Crypto baseline** | Version, approved algorithms/parameters, use cases, owners, exceptions. | Policy alone doesn't prove runtime compliance. |
| **Crypto inventory/CBOM** | Algorithms, libraries, providers, certificates, key refs, services. | Scanners can miss dynamic/runtime/managed crypto. |
| **Architecture/data-flow** | Encryption boundaries, key custody, KMS/HSM, TLS termination, trust. | Diagrams require reconciliation against deployments. |
| **Code/config review** | Primitives/modes/parameters, error handling, key access. | Doesn't prove runtime operations or key safety. |
| **Automated test results** | Positive/negative/failure cases, builds/versions, test data. | Scope explicit; tests don't cover every environment. |
| **Runtime handshake/config evidence** | Live TLS versions, cipher suites, cert chains, actual negotiation. | Timestamped snapshots with endpoint/region. |
| **KMS/HSM evidence** | Key policies, modules/providers, audits, access reviews, rotation. | Never export raw keys; verify module validation scope. |
| **Migration evidence** | Legacy inventory, re-encryption/rewraps, validation, remaining backlog. | Unmigrated data plus rationale/expiry. |
| **Incident/exception records** | Key compromises, algorithm exceptions, approvers, expiries, compensating controls. | Risk acceptance never turns failed controls into passes. |
| **Continuous monitoring** | Drift, key/cert expiry, provider health, weak algorithm detections. | Lost telemetry counts as a coverage gap. |

### Evidence Quality

Every artifact requires **source, timestamp, environment, service, baseline version, algorithm parameters, build/provider version, reviewer, result, coverage, and limitations**. Never put key material, sensitive plaintext, or credentials in reports. Use key IDs, fingerprints/certificate references, and protected metadata.

## 31. Exceptions and Risk Acceptance

A legacy system might not swap cipher suites immediately due to older hardware/partners. Exceptions require time-bound governance:

| Field | Content |
| --- | --- |
| Exception ID | Unique identifier. |
| Baseline requirement | Unmet algorithm/mode/protocol/parameter. |
| Scope | Service, endpoint, data class, environment, client population. |
| Rationale | Why migration can't happen yet; affected dependencies. |
| Risk assessment | Confidentiality/integrity, exposure, lifetime, impact, uncertainty. |
| Compensating controls | Network isolation, access limits, data minimization, monitoring. |
| Owner/approver | Control owner, risk owner, and authorized decision-maker. |
| Expiry/milestones | Expiration date, migration milestones, revocation triggers. |
| Evidence | Periodic tests/monitoring and reviews. |
| Closure | Retest against new baseline; verify legacy path turned off. |

**Exceptions do not make weak algorithms approved.** Controls still record gaps/exceptions; mandatory legal/regulatory rules cannot simply be signed away internally.

## 32. RACI and Responsibilities

| Role | Responsibility |
| --- | --- |
| **Cryptography/standard owner** | Maintains baseline, versions, approved lists, deprecation policy, and standard reviews. |
| **Security architect** | Analyzes use cases, threat models, crypto designs, key hierarchies, and crypto agility. |
| **Application/service owner** | Implements baseline in code/configs, manages data formats, tests, and remediation. |
| **Platform/KMS/HSM owner** | Manages providers/modules, key generation/storage/access/rotation, and availability. |
| **PKI owner** | Certificate issuance, trust, renewal, revocation, and private key custody. |
| **DevSecOps** | CI checks, dependency/secret scanning, SBOM/CBOM, runtime drift detection. |
| **Security assessor/auditor** | Verifies implementation/operation/evidence and reports independent findings. |
| **Risk owner** | Decides risk treatment/residual risk within authority. |
| **Incident responder** | Handles key compromises, weak crypto exposures, and impact investigations. |

### Illustrative RACI

R = Responsible; A = Accountable; C = Consulted; I = Informed.

| Activity | Standard Owner | App Owner | Platform/KMS | Assessor | Risk Owner |
| --- | :---: | :---: | :---: | :---: | :---: |
| Publish algorithm baseline | **A/R** | C | C | C | C |
| Design crypto per use case | C | **A/R** | R | C | I |
| Manage key/KMS policies | C | C | **A/R** | C | I |
| Enforce CI/runtime conformance | A | **R** | R | C | I |
| Assess and report findings | C | C | C | **A/R** | I |
| Remediate crypto/code/configs | C | **A/R** | R | C | C |
| Accept residual risk/exceptions | C | C | C | C | **A/R** |
| Deprecation/migration programs | **A** | R | R | C | C |

Tailor RACI to real authorities. Developers must not self-approve production exceptions simply because they understand compatibility constraints; assessors do not own remediation instead of service owners.

## 33. Case Study: Grade Data Using AES-GCM Yet Reusing Nonces

### Context

A service encrypts exams and grades with AES-GCM. A developer uses a static nonce configured in the environment to save random-generation overhead. Unit tests pass encrypt/decrypt, so the control is marked PASS.

During a review, an assessor discovers the same key is used across multiple records with the exact same nonce. Ciphertext still decrypted normally, hiding the flaw from happy-path tests.

### Analysis

| Component | Observation | Conclusion |
| --- | --- | --- |
| Algorithm | AES-GCM is a baseline-approved AEAD construction. | Naming the right algorithm doesn't ensure right usage. |
| Nonce | Fixed static value under the same key. | **Nonce reuse** violates security requirements of the construction. |
| Key scope | One key shared across records/nodes. | Usage/uniqueness risk increases; examine key hierarchy. |
| Test coverage | Only round-trip encrypt/decrypt. | Missed nonce uniqueness, tampering, and concurrent writes. |
| Assurance claim | "Data is encrypted with AES-GCM so it's safe." | Overbroad claim ignoring implementation failure. |

### Handling and Remediation

1. **Containment:** halt the flawed encryption path via change/incident processes; stop generating new ciphertext with the unsafe nonce strategy.
2. **Impact assessment:** identify affected keys, records, timeframes, nodes, backups, and potential plaintext/ciphertext exposure; coordinate with incident response.
3. **Key strategy:** determine necessary key rotation/revocation, DEK scopes, and KMS hierarchy—don't merely change nonce config and ignore legacy data.
4. **Data migration:** design a new versioned format, re-encrypt in-scope data, verify tags/integrity and restorability.
5. **Implementation:** adopt a baseline-verified nonce strategy, enforce usage caps, and prevent node/retry collisions.
6. **Testing:** add nonce collision/reuse guards, tamper/AAD mismatch, concurrency, KMS failure, and legacy-read tests.
7. **Evidence:** archive code/config reviews, builds, test reports, key rotation/incident records, and migrated data counts.
8. **Closure:** assessor retests; control owner updates inventory/baseline; risk owner decides residual risk and monitoring.

### Post-Remediation Claim

"Within the assessed service and build, new data uses AES-GCM per the approved profile; the nonce strategy and key usage were tested across in-scope nodes, AAD binds to tenant/record, and tamper tests fail cleanly. Legacy data was classified and migrated per plan; unverified records remain tracked in a separate finding."

Never state "completely remediated" without reconciling backups, replicas, exports, and out-of-inventory ciphertexts.

## 34. Continuous Assurance: Metrics and Triggers

| KPI/KRI | Monitoring Objective | Interpretation Caution |
| --- | --- | --- |
| **Crypto inventory coverage** | Services/dependencies/runtimes with mapped algorithms and owners. | Source scanning misses many managed services. |
| **Approved baseline conformance** | % of endpoints/workloads meeting version/profile. | Establish denominators and telemetry freshness. |
| **Prohibited/deprecated usage** | Instance counts, severities, exception ages. | Never hide by dropping from inventory. |
| **Key rotation/revocation compliance** | Due keys rotated/revoked on triggers. | Never apply one cadence to all key types. |
| **KMS/HSM access anomalies** | Unusual decrypt/export/admin activity. | Verify sensor/alert health. |
| **Certificate expiry posture** | Expiring/expired certs and ownership. | One expired cert can break multiple services. |
| **TLS negotiation posture** | Live negotiated versions/cipher suites. | Config files may differ from LB/client paths. |
| **Crypto exception aging** | Overdue gaps and milestones. | Risk acceptance never reduces technical weaknesses. |
| **Migration progress** | Data/keys remaining on legacy formats. | High % doesn't show if the remainder carries highest risk. |
| **Test coverage** | AEAD tamper, nonce, key rotation, downgrade, JWT algorithm tests. | Test counts don't replace risk-based coverage. |

### Reassessment Triggers

- New advisories or standard/profile revisions.
- Library/JDK/OpenSSL/KMS/HSM/provider updates.
- Certificate/key compromises, suspected leaks, secret scanning findings.
- Adding services, data classes, regions, processors, or protocols.
- Changes to key hierarchies, rotation, KMS IAM policies, or HSM configs.
- TLS endpoint/ingress/service mesh changes.
- Adding workloads, mobile/embedded clients, or vendors failing baseline support.
- PQC standard/profile or threat-horizon updates.
- Expiring exceptions, stalled migrations, or lost runtime telemetry coverage.

Every trigger demands **impact analysis**: which algorithms, keys, data, services, tests, and evidence are affected—never carry over out-of-scope PASS conclusions.

## 35. Common Mistakes

| Mistake | Why Wrong? | Correction |
| --- | --- | --- |
| "AES-256 is secure enough for anything." | Ignores mode, nonce, key management, integrity, and data lifetime. | Complete use-case baseline. |
| "Hashing data is encrypting data." | Hashes cannot decrypt and prove no origin. | Separate encryption/hash/MAC/signatures. |
| "SHA-256 works fine for storing passwords." | Fast hash cracks easily offline. | Use Argon2id/scrypt/PBKDF2 per profile. |
| "AES-GCM nonces can stay static." | Reusing nonces under one key breaks AEAD security. | Unique nonce strategy and usage caps. |
| "CBC just needs right padding." | Lacks integrity; risks padding oracles. | Prefer AEAD; legacy needs MAC and reviewed construction. |
| "XTS is AEAD too." | XTS lacks authentication like GCM. | Restrict to storage sector contexts. |
| "Having HTTPS solves TLS." | Downgrades, wrong certs, or cleartext post-termination hops may exist. | Runtime handshake/cert/peer verification. |
| "Signed JWT means trust the `alg` header." | Algorithm confusion and key selection attacks. | Allowlist, issuer/audience/type, trusted key resolver. |
| "KMS means keys can't be exposed." | Policies/identities/decrypt rights may be overbroad. | Least privilege, audits, separation, incident plans. |
| "Rotate every key type every 90 days." | Ignores cryptoperiods, key types, and usage limits. | Risk/standard-driven policies per key class. |
| "FIPS algorithm means FIPS compliant." | Module validation and operational scope are separate requirements. | Inspect modules/providers/versions/environments. |
| "Zero crypto in source means zero crypto used." | Managed services, runtime configs, and protocol termination exist. | Crypto inventory/CBOM and runtime discovery. |
| "PQC means swapping AES for new algorithms." | PQC impacts public-key families primarily; complex migrations. | Inventory, standards, pilots, protocol transitions. |
| "Signed exception means control PASS." | Risk acceptance never erases the gap. | Preserve exception status and deadlines. |

## 36. Scenario Exercises and Suggested Answers

### Scenario A — AES-256-CBC Without MAC

A service encrypts sensitive data using AES-256-CBC, storing the IV beside ciphertext. The developer claims 256-bit keys ensure safety.

**Question:** What must the baseline evaluate?

**Guidance:** CBC lacks authentication; examine integrity/padding oracles, MAC construction, error handling, and migration to AEAD. Key size never compensates for missing authentication.

### Scenario B — Hashing Passwords with SHA-512

A database stores `SHA-512(password)` with one system-wide static salt.

**Question:** Where is the flaw?

**Guidance:** Fast hashes and shared salts fail password storage; switch to dedicated password KDFs, unique per-user salts, tuned parameters, migration/rehashing, and incident response if the DB leaked.

### Scenario C — TLS 1.0 Lingering at Load Balancer

A Spring Boot app configures TLS 1.3 only, yet the public load balancer still negotiates TLS 1.0.

**Question:** Which evidence governs?

**Guidance:** Runtime handshakes at the edge and every hop; inspect load balancers, service meshes, certs, and client paths. Backend source config is insufficient.

### Scenario D — KMS Role Lets Every Service Decrypt

One shared role holds decrypt rights for every production key.

**Question:** Does KMS inherently mitigate the risk?

**Guidance:** No. Scope by purpose/key/tenant, workload identities, separation, audit/anomaly detection, key access reviews, and unauthorized-role negative tests.

### Scenario E — Legacy System Using RSA-1024

An old partner supports only legacy certificates/keys.

**Question:** Can this stay indefinitely?

**Guidance:** No. Inventory it, assess exposure/data lifetime/compliance, issue a time-bound exception with compensating controls and migration milestones, and check live negotiation.

### Scenario F — AES-GCM Tag Fails Yet API Still Returns Data

A developer catches decryption exceptions and returns previously cached plaintext to prevent errors.

**Question:** What is violated?

**Guidance:** Bypasses authentication failure and risks returning corrupt/dangerous data. Must fail closed per policy, never return unauthenticated plaintext; log safely and add tamper tests.

### Scenario G — JWT `kid` Fetched from URL

A JWT header supplies a URL as `kid`; the backend fetches the verification key from that URL.

**Question:** What is the risk?

**Guidance:** Attacker-controlled key sources, SSRF, and algorithm confusion. Look up `kid` solely inside trusted key sets/issuers—never fetch arbitrary URLs.

### Scenario H — New PQC Standards

A vendor proposes combining a custom post-quantum algorithm with current RSA in TLS.

**Question:** Should this deploy immediately?

**Guidance:** Never invent custom hybrid crypto. Verify official standards/profiles, protocol/provider interoperability, hybrid migration guidance, performance, certificates, logging, and pilot tests.

## 37. Checklist and References

Before declaring an **algorithm baseline implemented and meeting security assurance**, verify:

1. **Purpose:** Are security objectives, data classifications, and protection lifetimes clear?
2. **Inventory:** Does a crypto inventory/CBOM span source, dependencies, certificates, KMS/HSM, and runtime?
3. **Governance:** Does the baseline hold a version, owner, approver, effective date, and review triggers?
4. **Algorithm:** Are primitives, algorithms, modes/constructions, and purposes specified?
5. **Parameters:** Are key lengths, nonces/IVs, tags, curves, padding, KDF costs, and protocol versions defined?
6. **AEAD:** Are nonce uniqueness, tag verification, AAD binding, and failure behaviors verified?
7. **Hash/MAC/signature:** Are right primitives used without confusing integrity/hashes with authenticity?
8. **Passwords:** Are password KDFs, unique salts, parameter reviews, and migration/rehashing enforced?
9. **Randomness:** Are CSPRNG/key generation used properly without hard-coding or weak PRNGs?
10. **Key management:** Are KMS/HSM, key separation, IAM, rotation, revocation, backups, recovery, and destruction governed?
11. **TLS/PKI:** Are protocol negotiation, cert chains/hostnames, private keys, expiry/revocation, and all hops verified?
12. **JWT/protocol:** Are algorithm allowlists, issuer/audience/type/time, key selection, and downgrade controls verified?
13. **Compliance:** Are module/provider validations within exact scope if FIPS/contracts require?
14. **Legacy:** Do deprecated/prohibited algorithms carry migrations, exception expiries, and reader controls?
15. **Crypto agility/PQC:** Are metadata/versions, dependency inventories, data lifetimes, and migration readiness maintained?
16. **Tests:** Are positive, negative, failure, tamper, nonce, concurrency, rotation, revocation, and runtime tests covered?
17. **Evidence:** Are source, build, environment, baseline version, reviewer, coverage, and limitations clear?
18. **Ownership:** Are standard, app, platform/KMS, PKI, assessor, and risk owners clear?
19. **Findings:** Do gaps have remediation, retests, deadlines, and authorized residual risk decisions?
20. **Continuous:** Are drift, key/cert expiry, advisories, provider updates, and telemetry health monitored?

**Key takeaway:** An algorithm baseline is not a decorative list of algorithm names. It is a **verifiable rule set governing how cryptography is selected and used** per purpose—encompassing parameters, providers, keys, lifecycles, tests, and evidence. A credible **security assurance** program proves algorithms are well-chosen, implementations are sound, keys are protected, and systems can adapt safely when standards or risks evolve.

### Guiding References

- **NIST SP 800-57 Part 1:** Recommendations for cryptographic key management, key types, cryptoperiods, and lifecycles.
- **NIST SP 800-131A:** Transitioning cryptographic algorithms/key lengths and versioned approval/deprecation statuses.
- **NIST SP 800-38A / 800-38D:** Block cipher modes and GCM authenticated encryption.
- **FIPS 197:** Advanced Encryption Standard (AES).
- **FIPS 180-4 / FIPS 202:** Secure Hash Standard and SHA-3.
- **FIPS 186-5:** Digital Signature Standard.
- **FIPS 140-3:** Security requirements for cryptographic modules; verify exact certificates/scope.
- **FIPS 203, FIPS 204, FIPS 205:** Initial PQC standards for ML-KEM, ML-DSA, and SLH-DSA.
- **RFC 8446 and RFC 9325:** TLS 1.3 and secure configuration guidance for TLS/DTLS.
- **RFC 5869:** HKDF; **RFC 9106:** Argon2; **RFC 9180:** HPKE.
- **OWASP Cryptographic Storage Cheat Sheet and Password Storage Cheat Sheet:** Implementation guidance for encryption, key handling, and password hashing.
- **Java Cryptography Architecture (JCA/JCE) and Spring Security documentation:** APIs/providers and password encoders; verify against exact project versions.

Status tables, parameters, SQL/code, YAML, test IDs, and examples in this lesson are **educational/design guidance**, not certification that any production system complies. When applying them, inspect **exact standard editions, legal/contractual profiles, providers/modules, environments, key lifecycles, risks, and runtime evidence**.
