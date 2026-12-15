# ASVS Cryptography Requirements

Within the **Standards and Assurance** chapter of module SECURITY_KEY_MANAGEMENT_FUNDAMENTALS, this lesson explains the cryptography requirements of the OWASP Application Security Verification Standard (ASVS), how to read requirement identifiers, verification levels, and how to turn requirements into testable evidence. The focus is chapter V11 Cryptography of ASVS 5.0.0: managing key lifecycles and inventory, secure primitive implementation, encryption, hashing, random values, public-key cryptography, and protecting data in use.

ASVS helps organizations define target security outcomes and verify applications. It is not a KMS/HSM configuration manual for every vendor, nor does it replace a dedicated key management standard. ASVS V11.1.1 requires a key management and lifecycle policy grounded in a standard such as NIST SP 800-57; specific procedures must be tailored to key type, data, threat model, and deployment platform.

## 1. What is ASVS?

The **OWASP Application Security Verification Standard (ASVS)** is a set of verifiable security requirements for web applications and web services. ASVS serves three primary purposes:

- Provide a benchmark to evaluate application security assurance levels.
- Guide development teams in building testable security controls.
- Serve as a basis for embedding security requirements into procurement, contracts, and vendor assessments.

ASVS describes required security outcomes. It does not mandate that every system use the same product, architecture, or library. An application can satisfy requirements via KMS, HSM, proven cryptographic libraries, or a combination of suitable mechanisms, provided outcomes are demonstrated and meet applicable standards.

ASVS also distinguishes requirements from implementation guidance. For example, a requirement may mandate a vetted cryptographic implementation; picking a Java provider, configuring an HSM, or writing specific tests depends on corresponding technical documentation.

## 2. Versions and Referencing Requirements

At the time of writing this lesson, **ASVS 5.0.0 is the stable release**. The main development branch may contain changes under review; when assessing compliance or producing reports, anchor to a fixed release rather than referencing unstable content.

ASVS 5.0 introduced major structural changes compared to 4.x. The cryptography chapter was previously V6 Stored Cryptography in ASVS 4.0.3; in ASVS 5.0.0, this content resides in **V11 Cryptography**. Do not copy requirement numbers from older versions and relabel them with the new version without verifying the mapping.

OWASP recommends including the version in requirement identifiers. For example:

~~~text
v5.0.0-11.1.1
~~~

This identifier explicitly designates requirement 11.1.1 of ASVS 5.0.0. When upgrading ASVS versions, re-verify content and mappings because major releases may reorganize structure and numbering.

## 3. ASVS Verification Levels

ASVS defines three verification levels. Higher levels build upon lower ones; to achieve a level, an application must satisfy applicable requirements at that level and all lower levels.

| Level | Meaning | How to Use |
|---|---|---|
| L1 | Minimum baseline, focusing on common and easily exploited risks | Starting point for every application |
| L2 | Standard level, covering most real-world applications | Suitable target for most applications, especially when handling sensitive data |
| L3 | High assurance level, adding in-depth controls and defense-in-depth | Critical applications, high-value data, or high-trust requirements |

Each V11 requirement carries its own applicability level. For instance, using only approved ciphers/modes belongs to L1; maintaining a key inventory belongs to L2; cryptographic discovery and certain constant-time controls belong to L3.

Do not pick a level solely based on industry name. Organizations should evaluate data sensitivity, impact of losing confidentiality/integrity/availability, threat actors, contractual mandates, and assurance capabilities. An L3 requirement can be prioritized earlier if the threat model demands it.

## 4. Scope of V11 Cryptography

V11 aims to ensure applications use cryptography properly, adapt to change, and operate secure key management. This chapter covers:

- Cryptographic asset inventory and documentation.
- Vetted cryptographic implementations and crypto agility.
- Encryption algorithms and integrity protection.
- Hashing, HMAC, and key derivation.
- Generating random values with a CSPRNG.
- Public-key generation, digital signatures, and key exchange.
- Protecting data while in use.

V11 does not cover every aspect involving cryptography. ASVS places transport security/TLS in chapter V12 Secure Communication; dedicated areas such as secrets management appear elsewhere in the standard. Thus, when evaluating TLS endpoints or secret distribution, consult the appropriate chapters rather than forcing every control into V11.

## 5. Full Map of V11 Requirements

The following table summarizes the 24 requirements in chapter V11 of ASVS 5.0.0. L1/L2/L3 indicate the level assigned in the standard; descriptions below interpret the objective to assist design and testing.

| Req ID | Level | Verification Topic |
|---|---:|---|
| 11.1.1 | L2 | Key management and lifecycle policy following a suitable standard; avoid overly broad key sharing |
| 11.1.2 | L2 | Up-to-date inventory for keys, algorithms, and certificates; document usage scope and data types |
| 11.1.3 | L3 | Discovery mechanism to locate all uses of encryption, hashing, and signing |
| 11.1.4 | L3 | Inventory includes a transition plan to new cryptographic standards, including PQC |
| 11.2.1 | L2 | Use vetted cryptographic implementations, including libraries and hardware acceleration |
| 11.2.2 | L2 | Crypto agility design to swap algorithms, parameters, keys, and re-encrypt data |
| 11.2.3 | L2 | Primitives achieve at least 128-bit security strength per algorithm, key size, and configuration |
| 11.2.4 | L3 | Cryptographic operations exhibit constant-time behavior, avoiding leaky branches/comparisons |
| 11.2.5 | L3 | Cryptographic modules fail securely without creating oracles or similar flaws |
| 11.3.1 | L1 | Avoid insecure block modes like ECB or weak padding like PKCS#1 v1.5 in prohibited contexts |
| 11.3.2 | L1 | Use only approved ciphers and modes, such as AES-GCM |
| 11.3.3 | L2 | Protect ciphertext against unauthorized modification via AEAD or encryption combined with suitable MAC |
| 11.3.4 | L3 | Nonces/IVs and one-time values are not improperly reused; generation fits the algorithm |
| 11.3.5 | L3 | When combining encryption and MAC separately, use encrypt-then-MAC |
| 11.4.1 | L1 | Use only approved hash functions; never use MD5 for cryptographic purposes |
| 11.4.2 | L2 | Store passwords using sufficiently costly password hashing/KDF with current-guidance parameters |
| 11.4.3 | L2 | Hashes for signatures, authentication, and integrity meet collision/second-preimage resistance and output length rules |
| 11.4.4 | L2 | Use an approved KDF and key stretching when deriving keys from passwords |
| 11.5.1 | L2 | Unpredictable values generated by a CSPRNG with at least 128 bits of entropy |
| 11.5.2 | L3 | Random generation remains secure under high demand |
| 11.6.1 | L2 | Use approved algorithms for key generation/seeding and creating/verifying digital signatures |
| 11.6.2 | L3 | Use approved key exchange algorithms with secure parameters |
| 11.7.1 | L3 | Protect sensitive data in use, including full memory encryption as required |
| 11.7.2 | L3 | Minimize exposed data during processing and re-encrypt immediately after use or as early as possible |

## 6. V11.1 — Cryptographic Inventory and Documentation

V11.1 requires the organization to know where cryptography is used, which assets depend on it, and who is accountable. You cannot manage key lifecycles without knowing which keys exist, what data they protect, and which components have permission to use them.

### 11.1.1 — Key management and lifecycle policy

Applications must have a key management and lifecycle policy based on an appropriate standard, such as NIST SP 800-57. Policy must cover creation, provisioning, storage, usage, rotation, revocation, backup, recovery, and destruction.

ASVS emphasizes avoiding broad key sharing. Examples cited in the requirement note that shared secrets should not be shared among more than two entities, and private keys should not be shared by more than one entity. This principle limits entities capable of generating MACs/signatures or using secrets; organizations must clearly define entities, service identities, custody, and exceptions in real architectures.

Evidence may include key management policies, key owner registers, access policies, KMS/HSM configurations, rotation records, revocation procedures, and approval records.

### 11.1.2 — Cryptographic inventory

The inventory must include all keys, algorithms, and certificates used by the application. For each asset, record:

- ID, version, key type, and algorithm.
- Owner, purpose, environment, tenant, and sensitivity level.
- Where the key is permitted and prohibited from use.
- Data types the key is authorized to protect.
- KMS/HSM/provider, policies, and authorized principals.
- Creation date, cryptoperiod, state, and rotation schedule.
- Consumers, backups, archives, and dependencies.
- Retirement, recovery, and destruction plans.

An inventory is more than a list of key names. It must document usage boundaries to prevent a key from being misused across purposes—such as using an HMAC key as an encryption key or reusing a signing key for another service.

### 11.1.3 — Cryptographic discovery

At L3, organizations need discovery mechanisms to identify every location performing encryption, hashing, or signing. Manual inventories easily miss legacy code, embedded libraries, batch jobs, microservices, deployment scripts, appliances, or third-party systems.

Discovery can combine:

- Scanning source code and dependencies for cryptographic APIs.
- Analyzing provider, certificate, and keystore configurations.
- Inspecting KMS/HSM audit logs and key usage.
- Observing runtime telemetry and service dependencies.
- Scanning artifacts, container images, and configs to detect hardcoded secrets/keys.
- Reconciling discovery findings against owner-confirmed inventories.

Do not conclude cryptography is absent simply because a single source-code search finds no direct calls. Libraries or external services may perform operations on the application's behalf.

### 11.1.4 — Migration plan to new standards and PQC

At L3, the inventory must be paired with a transition plan to new cryptographic standards, including Post-Quantum Cryptography (PQC). The plan should identify active algorithms, dependencies, long-lived data, certificates/trust chains, and key/algorithm replacement capability.

A PQC plan does not mean immediately enabling experimental algorithms. Monitor approved standards, vetted implementations, interoperability, and protocol requirements. Crypto agility in V11.2.2 provides the foundation to migrate once new standards are ready.

## 7. V11.2 — Secure Cryptography Implementation

V11.2 focuses on implementation quality and the ability to adapt cryptography as the threat landscape evolves.

### 11.2.1 — Vetted implementations

Cryptographic operations must use industry-vetted implementations, including libraries and hardware-accelerated implementations. Avoid writing custom ciphers, hashes, MACs, random generators, or protocol cryptography.

In Java, use JCA/JCE APIs with an appropriate, maintained, and evaluated provider. When using an HSM/KMS provider, verify the provider properly delegates operations to the device/service rather than inadvertently exporting keys or falling back to a software provider outside policy.

Evidence includes dependency inventories, provider configurations, vendor validations/certifications where applicable, versions, security advisory reviews, and test vectors.

### 11.2.2 — Crypto agility

Crypto agility is the ability to change algorithms, key lengths, rounds, ciphers, modes, random generators, authenticated encryption, MACs, or hashes without rewriting the entire system.

Applications must also support key/password replacement and data re-encryption. If an algorithm weakens or a new standard is mandated, the organization must be able to migrate without losing historical data readability.

Designs supporting crypto agility typically include:

- Versioned metadata for ciphertexts and keys.
- Allowlist-controlled algorithm identifiers.
- Key IDs/versions decoupled from code.
- Provider abstractions and managed configurations.
- Dual-read/controlled-write workflows during migration.
- Test fixtures for legacy and new formats.
- Rewrap/re-encryption tooling with checkpointing and recoverability.

Crypto agility does not allow clients to pick arbitrary algorithms. The server must dictate approved algorithms and reject downgrades or invalid algorithm identifiers.

### 11.2.3 — Minimum 128-bit security strength

ASVS requires primitives to provide at least 128 bits of security strength based on algorithm, key size, and configuration. Do not confuse **128-bit security strength** with every key being exactly 128 bits long.

Examples noted by ASVS:

- A 256-bit ECC key provides approximately 128 bits of security strength.
- RSA requires a 3072-bit key to reach approximately 128 bits of security strength.

Actual strength depends on parameters, key generation, implementation, and the specific algorithm. Consult Appendix C of the exact ASVS edition and authoritative cryptographic standards; never infer security strength solely from the bit number in an algorithm's name.

### 11.2.4 — Constant-time cryptographic operations

At L3, cryptographic operations must avoid secret-dependent timing behavior. Comparisons, computations, or return branches should not exit early upon the first mismatched byte if execution timing could leak secrets.

A common example is comparing MACs/tags using an appropriate constant-time comparison rather than standard string comparison. However, constant-time requires more than swapping one comparison function; use vetted cryptographic implementations and evaluate the entire processing path for timing leaks.

### 11.2.5 — Fail securely

Cryptographic modules must fail securely. Errors must not create oracles or leak information enabling attackers to deduce plaintext, padding, key validity, or internal state.

Examples:

- Do not expose overly granular distinctions between padding errors and MAC errors to clients.
- Never return plaintext before the authentication tag is verified.
- Never ignore signature or MAC verification failures.
- Never fall back automatically to weak algorithms when a provider lacks support for a new algorithm.
- Never log key bytes, passwords, plaintext, or secrets upon operation failure.

With authenticated encryption such as AES-GCM, use plaintext only after tag verification succeeds. For legacy unauthenticated encryption, implement separate integrity controls and a migration plan.

## 8. V11.3 — Encryption Algorithms

V11.3 requires encryption algorithms and usage to protect both confidentiality and integrity.

### 11.3.1 — Avoid weak modes or padding

Never use insecure block modes like ECB for confidential data. ECB encrypts identical blocks into identical ciphertext blocks, leaking plaintext patterns.

ASVS also calls out weak padding such as PKCS#1 v1.5 among items to avoid. Distinguish RSA encryption padding from padding in other protocols/signatures; select modern schemes matching the use case and approved standards.

### 11.3.2 — Use only approved ciphers and modes

Use only ciphers/modes listed as approved under applicable standards. ASVS cites AES-GCM as an example of an approved mode.

Do not select an algorithm merely because a provider supports it. Succeeding on an API call does not prove the algorithm is appropriate. Check Appendix C, organizational security policy, and provider/HSM capabilities.

### 11.3.3 — Protect ciphertext against modification

Encryption does not automatically guarantee integrity. Ciphertext must be protected from unauthorized alteration, preferring authenticated encryption (AEAD) or encryption paired with an approved MAC.

AEAD such as AES-GCM provides confidentiality and integrity/authenticity for ciphertext and associated data. AAD is unencrypted yet authenticated, making it suitable for binding tenant IDs, record IDs, or format metadata when those values are standardized and verified properly.

If using separate encryption and MAC, specify the combination per requirement 11.3.5. Never invent a custom protocol to combine a cipher and a MAC.

### 11.3.4 — Nonces, IVs, and one-time values

Nonces/IVs must be generated per algorithm requirements and never improperly reused under the same key. With AES-GCM, nonce reuse under the same key can break confidentiality and integrity.

Tests must verify:

- Nonce/IV generation matches mode requirements.
- Nonces are not reused within the key and data scope.
- Counters/uniqueness or collision probabilities stay within algorithm limits.
- Key rotation does not reset nonce state in a way that causes reuse with the same key material.
- Metadata stores sufficient nonce/IV data to decrypt.

Do not treat calling `SecureRandom` per message as sufficient proof of uniqueness at every scale. Evaluate volume, nonce size, key lifetime, and state management against exact mode requirements.

### 11.3.5 — Encrypt-then-MAC

If a system combines an encryption algorithm with a separate MAC algorithm, ASVS requires encrypt-then-MAC. The MAC must authenticate the ciphertext and relevant metadata per an evaluated design before the application trusts or decrypts the data.

When using an approved AEAD, adding a separate MAC is unnecessary unless explicitly required by protocol design. Avoid ad-hoc constructions like MAC-then-encrypt or encrypt-and-MAC unless standardized.

## 9. V11.4 — Hashing and Hash-Based Functions

Hashes are used in digital signatures, HMAC, KDFs, random bit generation, and password storage. Fast hashes are not automatically suitable for password storage; passwords require dedicated KDFs with computational/memory cost.

### 11.4.1 — Approved hash functions

Use only approved hash functions for cryptographic purposes. ASVS explicitly states MD5 must not be used for any cryptographic purpose, even when code ostensibly uses it for checksums that serve as integrity or security evidence.

Distinguish cryptographic hashes from non-cryptographic checksums intended to detect transmission errors. When defending against attackers modifying data, plain checksums are insufficient.

### 11.4.2 — Costly password hashing/KDF

Passwords must be stored using an approved password hashing function/KDF configured per current guidance. The goal is making every attacker password guess resource-intensive while keeping legitimate logins performant.

Commonly considered schemes include Argon2id, scrypt, bcrypt, or PBKDF2 depending on standards, libraries, and compatibility. Store algorithm, salt, and parameters so verifiers can be validated and upgraded later.

Never use SHA-256/SHA-512 directly as a password hashing function. Salts must be unique per password record; peppers, if used, are extra secrets stored separately from the database.

### 11.4.3 — Collision resistance and output length

Hashes used in digital signatures, authentication, or integrity require adequate collision resistance. ASVS specifies:

- Where collision resistance is required, output length must be at least 256 bits.
- Where only second-preimage resistance is required, output length must be at least 128 bits.

Do not pick a smaller output length merely to save storage. Identify the threat model and required properties. For digital signatures, hash selection must align with the signature scheme and applicable standards.

### 11.4.4 — KDF and key stretching

When deriving secret keys from passwords, use an approved KDF with suitable key stretching parameters. Passwords generally have lower entropy than random keys; KDFs slow down brute-force guessing.

KDF parameters must be benchmarked in real environments, versioned, and input-bounded. Never allow attacker-controlled metadata to force the server into executing a KDF with extreme memory/time cost causing denial of service.

## 10. V11.5 — Random Values

Keys, nonces, salts, tokens, and unpredictable values require an appropriate cryptographic random source.

### 11.5.1 — CSPRNG and minimum entropy

Random values must be generated using a cryptographically secure pseudo-random number generator (CSPRNG) with at least 128 bits of entropy when unpredictability is required. ASVS notes that UUIDs do not meet this condition.

In Java, `SecureRandom` is the standard API for obtaining cryptographic randomness:

~~~java
import java.security.SecureRandom;

public final class KeyMaterialGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    public static byte[] generateAes256KeyMaterial() {
        byte[] keyMaterial = new byte[32];
        RANDOM.nextBytes(keyMaterial);
        return keyMaterial;
    }
}
~~~

This example illustrates a CSPRNG and 32 bytes of key material. In production, let the KMS/HSM generate and retain keys if architecture requires non-exportable keys; do not bring raw key bytes into application heap just to mimic the snippet.

Never use `Math.random()`, timestamps, counters, usernames, UUIDs, or homegrown values as key material sources. Likewise, never manually seed `SecureRandom` with timestamps or predictable data.

### 11.5.2 — Safe operation under high load

At L3, random generation must remain secure under heavy load. Inspect how the provider gathers entropy, how the system handles concurrency, simultaneous startups, container clones/snapshots, and entropy-source failure modes.

Never build custom PRNGs or cache random bytes for extended periods without evaluation. Use vetted providers and platforms, monitor entropy errors, and test under realistic load.

## 11. V11.6 — Public Key Cryptography

V11.6 covers key generation, digital signatures, and key exchange for non-TLS use cases. ASVS specifies that TLS requirements reside in the Secure Communication chapter.

### 11.6.1 — Key generation and digital signatures

Use only approved algorithms and modes for key generation, seeding, and creating/verifying digital signatures. Key generation must prevent weak keys vulnerable to known attacks, such as RSA keys whose prime factors lie too close together, making factorization easier.

Evidence may include:

- Algorithm, key size, and parameter profiles.
- Provider/KMS/HSM used to generate keys.
- Public key validation and key pair consistency checks.
- Signature test vectors and negative tests.
- Policies prohibiting private key export when unnecessary.
- Separation of signing permissions from verification permissions in asymmetric cryptography.

With asymmetric digital signatures, only authorized signers hold the private key; verifiers can use the public key. With HMAC, parties holding the shared secret can also generate MACs, so HMAC verification cannot serve as public verification.

### 11.6.2 — Key exchange

Key exchange such as Diffie-Hellman or ECDH requires approved algorithms and secure parameters. Verify groups/curves, key sizes, public key validation, transcript binding, and session key derivation.

The goal is preventing adversary-in-the-middle, key substitution, and key establishment flaws. Never pick weak groups or parameters solely for legacy client compatibility.

Requirement 11.6.2 in V11 applies to key exchange outside TLS; TLS protocols, cipher suites, and certificate validation are evaluated additionally under V12 Secure Communication.

## 12. V11.7 — In-Use Data Cryptography

V11.7 addresses sensitive data while held in memory or actively processed. Encryption at rest and encryption in transit do not automatically protect data after an application decrypts it for use.

### 11.7.1 — Full memory encryption

At L3, ASVS requires verifying full memory encryption protecting sensitive data in use, reducing the ability of unauthorized persons or processes to read memory contents.

Depending on the platform, this control may involve CPU/hardware memory encryption, confidential computing, or corresponding memory protection mechanisms. Verify protection scope, threat model, and technological limitations; memory encryption does not automatically stop a compromised legitimate process from reading data it is authorized to access.

### 11.7.2 — Data minimization and re-encryption after use

Bring sensitive data into memory only when needed, minimizing copies and lifespan. Re-encrypt data immediately after use or as early as possible per architecture.

Supporting controls:

- Never keep plaintext longer than processing requires.
- Restrict heap dumps, core dumps, and diagnostic snapshots.
- Never log secrets, private keys, DEKs, or plaintext.
- Zero/clear buffers appropriately within the runtime and garbage collector's practical limits.
- Isolate processes and workloads under least privilege.
- Avoid duplicating sensitive data across caches, queues, or tracing.

Clearing a `byte` array in Java reduces the lifetime of controllable copies, yet does not prove every copy in heap/provider memory was zeroized. Evaluate the entire runtime and every place key material is handled.

## 13. Mapping V11 to the Key Management Lifecycle

V11 spans diverse aspects of key management. The table below links requirements to key lifecycle activities:

| Key Management Activity | Related ASVS V11 | Typical Evidence |
|---|---|---|
| Governance and policy | 11.1.1 | Key management policy, lifecycle standard, owners, and approvals |
| Inventory and discovery | 11.1.2, 11.1.3 | Key inventory, certificate inventory, discovery scans, and owner reviews |
| Crypto agility/PQC planning | 11.1.4, 11.2.2 | Migration roadmap, algorithm registry, versioned ciphertext format |
| Key generation | 11.2.1, 11.2.3, 11.5.1, 11.5.2, 11.6.1 | Provider evidence, CSPRNG, key size/profile, and key generation tests |
| Key storage and access | 11.1.1, 11.1.2, 11.2.1 | KMS/HSM policy, IAM/grants, non-exportable settings, and access audits |
| Encryption/decryption | 11.2.1, 11.2.3, 11.3.1–11.3.5 | Cipher/mode config, AEAD tests, nonce controls, and error handling |
| Hashing, MAC, and password KDF | 11.2.4, 11.2.5, 11.4.1–11.4.4 | Algorithm allowlist, KDF parameters, constant-time compare, and negative tests |
| Signing and key exchange | 11.2.1–11.2.5, 11.6.1, 11.6.2 | Key pair profile, signature tests, key exchange parameter reviews |
| Rotation and migration | 11.1.1, 11.1.4, 11.2.2 | Rotation records, old-key decrypt tests, rewrap/re-encrypt evidence |
| Backup and recovery | 11.1.1, 11.2.2, 11.2.5 | Backup/restore tests, key recovery evidence, and fail-safe behavior |
| Retire, revoke, and destroy | 11.1.1, 11.1.2, 11.2.2 | Dependency reviews, revocation records, destruction evidence |
| Runtime protection | 11.2.4, 11.2.5, 11.7.1, 11.7.2 | Constant-time reviews, fail-secure tests, memory protection, and data minimization |

This mapping helps build an assurance program; a single ASVS requirement never proves the entire lifecycle is secure.

## 14. ASVS and NIST SP 800-57

ASVS 5.0.0 V11.1.1 requires a key management and lifecycle policy grounded in a standard like NIST SP 800-57. NIST SP 800-57 provides deeper guidance on managing keying material, covering:

- Key types and purposes.
- Key lifecycle and cryptoperiods.
- Protection, distribution, backup, and recovery.
- Compromise, revocation, archival, and destruction.
- Governance and accountability for keys.

ASVS specifies requirements to verify within applications; NIST SP 800-57 supports designing deeper key management policies and workflows. Never treat possessing a NIST document as proof of proper execution; reconcile policies against actual configurations, code, operations, and audits.

## 15. ASVS and KMS/HSM

ASVS does not force every application to adopt a specific KMS or HSM vendor. A KMS/HSM can form part of the solution to achieve objectives such as protecting key material, controlling operations, auditing, and separating privileges.

When using a KMS/HSM, verify:

- Where keys are generated and stored; whether they are exportable.
- Whether the provider/implementation is evaluated and configured properly.
- How key policies, IAM policies, and grants constrain principal/action/resource/context.
- Whether rotation preserves ability to decrypt historical data.
- Whether audit logs capture operations and policy changes completely.
- Whether backups/replicas/recovery function if the KMS/HSM or region fails.
- Whether the application falls back to software keys or weaker providers when KMS fails.

A non-exportable key does not automatically prove system security. A principal authorized to decrypt or sign can still abuse API operations if authorization and context are unconstrained.

## 16. Building Evidence for an ASVS Assessment

Every requirement needs pass/fail criteria and suitable evidence. Not every requirement can be proven solely by penetration testing; policies, inventory, and architecture typically require document reviews or source/configuration reviews.

| Evidence Type | Examples |
|---|---|
| Policy/document | Key management policy, crypto standard, owner matrix, PQC migration plan |
| Inventory | Key ID/version, algorithm, certificate, purpose, data scope, dependencies |
| Source/configuration | JCA/JCE usage, provider config, cipher transformation, algorithm allowlist |
| KMS/HSM evidence | Key attributes, policies, grants, rotation state, audit events |
| Automated tests | Known-answer tests, nonce uniqueness tests, AEAD tampering, signature tests |
| Integration tests | Old-key decryption, KMS authorization, backup restore, provider compatibility |
| Runtime evidence | Crypto discovery, operation telemetry, alerts, memory protection settings |
| Review/approval | Exceptions, change records, risk acceptances, remediation deadlines |

Evidence needs provenance, timestamps, application/provider versions, and assessment scope. A single screenshot or configuration line is insufficient unless proven active in production.

## 17. Designing a Requirement-Driven Test Plan

A test plan for V11 can be organized into groups:

1. **Inventory tests:** reconcile keys, certificates, and algorithms in inventory against discovery/runtime evidence.
2. **Implementation tests:** confirm libraries/providers are approved and still supported.
3. **Strength tests:** check algorithms, key sizes, modes, and parameters against Appendix C.
4. **Encryption tests:** positive decrypt, wrong key, tampered ciphertext, wrong AAD, and nonce policy.
5. **Hash/KDF tests:** algorithm allowlist, password hashing parameters, KDF outputs, and timing-safe comparisons.
6. **Randomness tests:** inspect CSPRNG sources, entropy assumptions, concurrency, and startup behavior.
7. **Public-key tests:** key generation, signature verification, key exchange parameters, and invalid public keys.
8. **Failure tests:** provider unavailable, key disabled, malformed ciphertext, authentication failure, and permission denied.
9. **Lifecycle tests:** rotation, old-key decryption, rewrap/re-encrypt, backup restore, and destruction guards.
10. **Runtime tests:** memory protection, data minimization, and checks for plaintext/secrets in logs or dumps.

Each test case should link versioned requirement ID, environment, preconditions, expected results, actual results, and evidence references.

## 18. Example Tests for Encryption and Fail-Secure Requirements

For a service using AES-GCM, the test suite can verify:

| Test | Input/Condition | Expected Result | Related V11 |
|---|---|---|---|
| Valid decrypt | Correct ciphertext, key, nonce, and AAD | Correct plaintext after tag verification | 11.3.2, 11.3.3 |
| Tampered ciphertext | Modify one ciphertext byte | Decrypt fails; returns no plaintext | 11.2.5, 11.3.3 |
| Wrong AAD | Supply different context | Authentication failure | 11.3.3 |
| Nonce reuse control | Generate multiple messages with same key | No nonce reuse per policy | 11.3.4 |
| Invalid key state | Key disabled/revoked | Operation rejected | 11.1.1, 11.2.5 |
| Provider unavailable | Provider/KMS unreachable | Fail closed; no out-of-policy fallback | 11.2.1, 11.2.5 |
| Legacy fixture | Pre-rotation ciphertext | Decrypts properly via old-key path | 11.1.1, 11.2.2 |

Test results must never log plaintext, raw keys, secret nonce states, or key bytes. Store only fixture ID, key ID/version, test ID, result, and correlation reference.

## 19. Evaluating Password Hashing Under V11.4

V11.4.2 and V11.4.4 are often confused with merely picking a strong hash function. For passwords, the goal is making each password guess resource-intensive.

An assessment should check:

- Is an approved password hashing/KDF used?
- Is the salt random and unique per password record?
- Are parameters benchmarked and updated per policy?
- Does the verifier store algorithm/parameter versions for future upgrades?
- Do rate limiting and MFA support online-attack defenses?
- Are additional secrets like peppers kept outside the database?
- Are plaintext passwords or raw peppers absent from logs, dumps, and source?

ASVS V11.4 does not mandate the exact same iteration count or memory cost for every application. Parameters must follow current guidance, threat model, and system capacity; never treat example numbers in reference docs as permanent baselines.

## 20. Crypto Agility and Change Control

Crypto agility must appear in both architecture and testing:

- Ciphertext envelopes record format version and algorithm identifier.
- Key inventory links keys to purpose and data class.
- Applications can read older formats during migration windows.
- Writers can switch to new algorithms/key versions per policy.
- Rewrap/re-encryption tools have checkpointing and integrity verification.
- Retirement plans exist for legacy algorithms/keys alongside backup/archive checks.
- Cross-version tests and recovery paths exist for failed migrations.

Never permit unrestricted algorithm negotiation. Crypto agility requires an allowlist and centralized policy; if an attacker can force an application to select a weak cipher, agility becomes a downgrade vulnerability.

## 21. Common Mistakes When Applying ASVS

- **Using ASVS 4.0.3 V6 IDs for ASVS 5.0.0:** V11 is the Cryptography chapter in 5.0.0.
- **Treating V11 as a complete key management standard:** V11.1.1 references key management standards such as NIST SP 800-57; detailed procedures must still be developed.
- **Equating key length with security strength:** algorithms and parameters must be evaluated, not just key bit length.
- **Assuming encryption automatically protects integrity:** AEAD or properly combined encryption + MAC is required.
- **Using fast hashes for passwords:** passwords require appropriately costly KDFs/password hashing functions.
- **Assuming UUIDs have sufficient entropy:** ASVS 11.5.1 states UUIDs do not meet CSPRNG with 128-bit entropy requirements.
- **Treating KMS/HSM as automatic compliance:** policies, principals, operations, auditing, and application integration still require review.
- **Running only black-box tests:** inventory, policies, crypto agility, and many L2/L3 items require inspecting docs, source, or configurations.
- **Lumping TLS into V11.6.2:** V11.6.2 applies to non-TLS key exchange; TLS belongs in V12.
- **Treating passing tests as sufficient proof to destroy old keys:** inventory, dependency evidence, backup/restore, and retention reviews are also required.
- **Using the master branch instead of a stable release as a baseline without stating it:** requirement IDs and wording may shift.

## 22. ASVS V11 Assessment Workflow

A practical assessment can follow this sequence:

1. Select a fixed ASVS version, documenting target level and application scope.
2. List data classifications, trust boundaries, and cryptographic use cases.
3. Gather key/certificate/algorithm inventories and discovery results.
4. Reconcile key management policies against NIST SP 800-57 or the chosen standard.
5. Review providers, algorithms, modes, key sizes, random sources, and KDF parameters.
6. Inspect KMS/HSM policies, access controls, rotation, backups, and recovery.
7. Run positive/negative tests for encryption, MACs, hashing, signatures, and key exchange.
8. Verify fail-secure behavior, constant-time properties, and error handling per target level.
9. Assess crypto agility, old-key decryption, and migration/PQC plans.
10. Record pass/fail, evidence, gaps, risk owners, and remediation deadlines per requirement.

A requirement may be marked pass only with evidence covering the exact scope and conditions. If a requirement is not applicable, document rationale and approver; never skip it simply because tests are missing.

## 23. Sample Assessment Matrix

| Requirement | Outcome | Required Evidence | Example Gap |
|---|---|---|---|
| v5.0.0-11.1.1 | Pass/Fail | Key policy, lifecycle, access scope, and reviews | No owner or missing compromise procedure |
| v5.0.0-11.1.2 | Pass/Fail | Complete inventory of keys, algorithms, certificates, and purpose | Key in batch job missing from inventory |
| v5.0.0-11.2.1 | Pass/Fail | Provider/library versions and validation evidence | Custom primitive or unmaintained library |
| v5.0.0-11.2.2 | Pass/Fail | Algorithm/key migration design and cross-version tests | Ciphertext lacks format version |
| v5.0.0-11.3.3 | Pass/Fail | AEAD/MAC design and tampering tests | Data encrypted without integrity protection |
| v5.0.0-11.5.1 | Pass/Fail | CSPRNG source, entropy design, and code/config review | Using UUID or timestamp as key material |
| v5.0.0-11.6.1 | Pass/Fail | Key generation profile and signature tests | RSA key generation outside safe profile |
| v5.0.0-11.7.2 | Pass/Fail | Data flow, memory handling, and log review | Plaintext/secrets persist long or appear in logs |

This table is a template for organizing evidence, not an evaluation of a specific application. Every requirement must be checked against exact wording and level in the chosen ASVS release.

## 24. References and Keeping Content Current

When detailed lookup is needed, use official sources and record versions in documentation:

- OWASP ASVS 5.0.0 — project site and stable release downloads: https://asvs.owasp.org/
- ASVS 5.0.0 — chapter V11 Cryptography: https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x20-V11-Cryptography.md
- ASVS 5.0.0 — usage, levels, and referencing requirements: https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x03-What-is-the-ASVS.md
- NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management: https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final
- OWASP Cryptographic Storage Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html
- OWASP Password Storage Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html

If ASVS releases a new version, reconcile requirement mappings and changes before updating checklists or reports. Never silently alter numbering in historical records, as doing so breaks traceability.

## 25. ASVS Cryptography Requirements Application Checklist

- [ ] Specify ASVS version and target verification level.
- [ ] Use versioned requirement IDs, e.g., `v5.0.0-11.1.1`.
- [ ] Maintain a key management and lifecycle policy grounded in an appropriate standard.
- [ ] Inventory keys, algorithms, certificates, purposes, owners, and dependencies.
- [ ] Perform discovery for encryption, hashing, and signing.
- [ ] Maintain crypto agility and a migration plan, including PQC readiness.
- [ ] Use vetted cryptographic implementations.
- [ ] Ensure at least 128-bit security strength per algorithm and configuration.
- [ ] Prohibit weak modes/padding; enforce cipher/mode allowlists.
- [ ] Protect ciphertext integrity and manage nonces/IVs properly.
- [ ] Ensure hashes, password KDFs, and key derivation meet requirements.
- [ ] Generate non-guessable values with a CSPRNG and adequate entropy.
- [ ] Use approved algorithms/parameters for key generation, signatures, and key exchange.
- [ ] Ensure constant-time crypto operations and fail-secure modules per level.
- [ ] Enforce in-memory data controls and data minimization during processing.
- [ ] Test old-key decryption, backup restore, rotation, and migration.
- [ ] Document audit evidence, owners, gaps, and remediation deadlines per requirement.
- [ ] Evaluate TLS and secrets management additionally under corresponding ASVS chapters.

ASVS V11 turns cryptographic principles into verifiable requirements: know and govern every cryptographic asset, use approved implementations and primitives, protect ciphertexts, generate safe randomness, manage password/key derivation, apply public-key cryptography properly, and reduce data exposure during processing. By tying each requirement to policies, inventory, configurations, tests, and audit evidence, organizations can consistently evaluate assurance and preserve the ability to rotate algorithms/keys as standards or threat landscapes evolve.
