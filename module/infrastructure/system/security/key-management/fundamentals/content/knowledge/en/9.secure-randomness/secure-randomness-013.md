# Platform Random Sources

## 1. Why Understanding Platform Random Sources Matters

**Platform random sources** are the mechanisms provided by an **operating system, runtime, hardware, or cryptographic service** to generate random numbers/bytes. For security systems, what matters is not merely an API named `Random`, but **the path from trusted entropy to a cryptographic random number generator (CSPRNG/DRBG)**.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, platform random sources form the bedrock of the key lifecycle:

- During **key generation**, they supply unpredictability for AES DEKs/KEKs, HMAC keys, and private keys.
- During **provisioning**, systems must prevent key material leakage and distinguish where keys are created from where they are used.
- During **usage**, algorithms like AES-GCM and ECDSA impose distinct requirements on nonces and ephemeral secrets.
- During **rotation**, genuinely independent fresh key material must be created, not merely renaming an alias.
- During **revocation/destruction**, if a random source ever malfunctioned, affected keys and tokens must be identified.
- When using **KMS/HSM, envelope encryption, IAM, and auditing**, responsibility boundaries between OS, JVM, application, and key management service must be clear.

**Scenario:** Two Java instances are accidentally initialized with a custom PRNG using the same seed. They can generate identical DEKs or bearer tokens even while everything else uses AES-256 and HTTPS properly. **Strong cryptography cannot fix predictable or duplicated secrets.**

~~~text
Platform entropy sources
          |
          v
Collection / checks / conditioning
          |
          v
OS CSPRNG, runtime DRBG, or HSM RNG
          |
          v
Secure APIs: SecureRandom / KeyGenerator / KMS / HSM
          |
          v
Keys, tokens, nonces per each algorithm's rules
          |
          v
Key lifecycle + IAM + audit + incident response
~~~

## 2. Distinguishing Entropy Source, TRNG, CSPRNG, and APIs

These layers are not synonymous:

| Component | Nature | Responsibility | Examples |
|---|---|---|---|
| **Entropy source** | Environmental/hardware uncertainty source | Supplies entropy to initialize or refresh state | Hardware noise and OS-evaluated sources |
| **TRNG / hardware RNG** | Mechanism extracting random signals from physical phenomena | Produces entropy or random bits per device capabilities | RNG integrated in HSM/TPM or hardware device |
| **Conditioning mechanism** | Component processing raw entropy material | Reduces bias, mixes, and normalizes data by design | OS/device-managed entropy processor |
| **CSPRNG / DRBG** | Cryptographic pseudorandom bit generator | Expands properly seeded secret state into unpredictable bytes | Kernel RNG, provider DRBG |
| **System crypto API** | Interface for apps to obtain suitable bytes | Abstracts system internals, manages state and errors | `getrandom`, `BCryptGenRandom`, `SecRandomCopyBytes` |
| **Runtime API** | Language or library interface | Selects provider and delegates to underlying source | `java.security.SecureRandom` |
| **KMS/HSM API** | Centralized key generation/usage interface | Generates/holds key material, enforces permissions and audits | `GenerateKey`, `GenerateDataKey`, HSM `GenerateRandom` |

A **deterministic** generator is not inherently insecure: a DRBG is designed to yield unpredictable outputs from **a securely seeded secret state**. What is concerning is a low-entropy seed, non-cryptographic algorithm, state exposure, or implementation bug.

Conversely, **random-looking** data does not prove security. A counter or a PRNG with a public seed can still emit byte sequences that pass many distribution checks while remaining predictable to an adversary.

## 3. Where Does Entropy Come From?

**Entropy** measures the uncertainty of a source, not the number of printed bits. A 256-bit output built from a timestamp has only the unpredictability of **the actually unknown time window**, not automatically 256 bits of entropy.

Operating systems and cryptographic devices can gather entropy from multiple signals:

- Hardware noise or physical phenomena supported by random generators.
- Kernel-recognized and platform-managed sources.
- Signals from security hardware or dedicated devices when properly integrated.
- Additional sources collected and mixed by designed, tested, and evaluated mechanisms.

Do not assume every OS uses the exact same source list or algorithm. **Kernel configurations, hardware, and platform versions can change**, while the application-facing API contract is what software must rely on.

### 3.1. Two Important Properties of Entropy

- **Shannon entropy** describes average uncertainty of a distribution.
- **Min-entropy** depends on the probability of the single most predictable outcome and is typically helpful for conservative evaluation of secret sources.

With a space of 1,000,000 **equiprobable** seeds, ideal uncertainty is only roughly:

\[
\log_2(1,000,000) \approx 19.93\ \text{bits}.
\]

Even calling SHA-256 on each seed to produce 256 bits lets an adversary test all roughly one million candidates. **A hash function adds no independent entropy.**

### 3.2. Entropy Sources Need Verification, Not Visual Inspection

A TRNG source can suffer bias, hardware failure, or drift with temperature or environment. Devices and systems require **health tests**, error handling, and design validation per appropriate standards.

**Statistical tests alone do not certify a generator for cryptography**: a deterministic PRNG with a known seed can pass many bit-frequency checks. Proper evaluation combines entropy source properties, DRBG algorithms, seed/reseed state, implementation, and threat model.

## 4. Platform Random Sources Across Operating Systems

### 4.1. Linux: Kernel RNG, `getrandom`, and Random Devices

On Linux, applications typically use the **kernel cryptographic RNG** via OS or runtime APIs.

| Interface | Purpose / characteristics | Usage guidance |
|---|---|---|
| **`getrandom(2)`** | API drawing bytes from kernel generator; blocking and flags depend on init state/request type | Usually fits as foundation for modern crypto libraries |
| **`/dev/urandom`** | Device supplying bytes from kernel RNG; widely used for crypto apps after proper kernel RNG initialization | Generally suitable via system APIs/libraries |
| **`/dev/random`** | Historical interface with blocking/entropy semantics varying across kernel versions | Not automatically safer than `/dev/urandom` for ordinary applications |
| **`getentropy(3)`** if available | Library API returning bounded random bytes per call under platform contract | Use via supported standard libraries rather than arbitrary manual reads |

**Key point:** for applications, **safe initialization state of the kernel RNG** matters far more than believing one random device name is always stronger than another. On modern Linux, obtaining cryptographic randomness through standard OS interfaces is appropriate; never build a custom "entropy collector" out of PIDs, timestamps, or I/O timings.

Regarding **early boot**, many mechanisms wait until the kernel RNG is properly initialized. Never ignore errors or fall back to timestamps if an API reports unready.

### 4.2. Windows: CNG Cryptography

On modern Windows, native applications request cryptographic random bytes through **Cryptography Next Generation (CNG)**, such as **`BCryptGenRandom`** in appropriate configurations. The system and crypto libraries manage underlying bit generation.

Java applications should normally use **`SecureRandom` from a configured provider** rather than calling CNG via native code directly. Never assume a specific `SecureRandom` algorithm name maps identically to one Windows API across all JDK releases.

### 4.3. macOS and the Apple Ecosystem

Apple platforms provide supported random interfaces, such as **`SecRandomCopyBytes`** in the Security framework. Other system APIs may exist depending on version and environment.

Like Linux and Windows, applications should use **supported cryptographic APIs** or libraries/runtimes built on them. Never use system milliseconds, PIDs, or statistical PRNG outputs as secret substitutes.

### 4.4. Android and Mobile Environments

Android offers **`SecureRandom`** via the Java/Android runtime and suitable providers; the platform builds on OS security mechanisms and cryptographic libraries in supported versions.

Notes:

- Never use **`java.util.Random`** for keys, tokens, or secrets.
- Avoid seeding PRNGs manually from device metadata or timestamps.
- When private keys must be **hard to export from devices**, consider platform key-management APIs (e.g., Android Keystore) with device-dependent protections.
- Do not assume all Android devices share identical hardware-backed protection; check actual capabilities and attributes.

Apple keychain/secure enclave APIs and Android Keystore focus on **protecting and using keys**; this complements random sources and does not automatically mean every key lives in hardware.

### 4.5. Cross-Platform Comparison Table

| Platform | Native crypto-random interface examples | Advice for Java applications |
|---|---|---|
| **Linux** | `getrandom`, `/dev/urandom` after proper init | Use OS-supported `SecureRandom`/providers |
| **Windows** | `BCryptGenRandom` / CNG | Use approved `SecureRandom`/providers |
| **macOS/iOS** | `SecRandomCopyBytes` and supported system APIs | Use providers/runtimes evaluated for the platform |
| **Android** | `SecureRandom` and Android crypto mechanisms | Use `SecureRandom`, plus Android Keystore for key protection if needed |
| **Dedicated HSM** | PKCS#11 or vendor-specific RNG/key-gen APIs | Specify certified providers/connectors and policies when required |

The table above **is not an internal guarantee** across every JVM or OS version. The path from Java to underlying random sources depends on **JDK, provider, security configuration, and deployment environment**.

## 5. SecureRandom in Java: API, Providers, and Underlying Sources

**`java.security.SecureRandom`** is the interface for cryptographic random bytes in the **Java Cryptography Architecture (JCA)**.

~~~java
import java.security.SecureRandom;

SecureRandom rng = new SecureRandom();
byte[] secret = new byte[32];      // 256 bits in length
rng.nextBytes(secret);
~~~

What Java guarantees at the API level is that the application interacts with a `SecureRandom` object supplied by a **security provider**. Specifics like **algorithm, seeding, reseeding, entropy source, blocking, and certification requirements** depend on the provider.

### 5.1. Common Instantiation Patterns

| Call | Meaning | Caution |
|---|---|---|
| **`new SecureRandom()`** | Picks a `SecureRandom` implementation from registered/configured providers | Never assume identical provider and algorithm across all hosts |
| **`SecureRandom.getInstance("DRBG")`** | Requests `SecureRandom` service named `DRBG` if supported | May be unavailable or configured differently across JDKs |
| **`SecureRandom.getInstanceStrong()`** | Picks algorithm per Java security properties strong list | Can differ in blocking/latency; not required for every request |
| **`rng.nextBytes(bytes)`** | Generates random bytes via provider | Consider length, call frequency, and secret lifecycle |
| **`rng.generateSeed(n)`** | Requests seed bytes per provider mechanism | Not needed before every `nextBytes`; may be slow/blocking per provider |
| **`rng.setSeed(seed)`** | Supplies supplemental seed per provider semantics | Never use timestamps/fixed strings as an entropy init strategy |

**Never assume you must call `setSeed(System.currentTimeMillis())` to make `SecureRandom` better.** Seed handling belongs to the provider; predictable values add no useful entropy. Let the provider/OS manage seeding via supported mechanisms unless a policy specifies an evaluated alternative.

### 5.2. Do Not "Hard-Lock" a Provider Unnecessarily

You may see algorithms/providers like **`NativePRNG`, `DRBG`, `Windows-PRNG`** or others depending on the environment. Hardcoding an uncommon name can break applications when moving across platforms.

Distinguish two needs:

- **General cross-platform applications:** use supported `SecureRandom` APIs, inspect environments, and choose providers at deployment.
- **Compliance-bound applications** requiring vetted vendors, specific DRBG algorithms, or HSMs: configure explicit providers and policies; check at startup to fail closed if unsuitable.

Never print an algorithm name and claim the system holds **256 bits of entropy**. Provider metadata aids operations yet does not substitute for random-source design review.

## 6. Complete Java Example: Drawing Platform Randomness and Generating AES Keys

The code below shows a **Java 17+ program** using `SecureRandom` and `KeyGenerator`. It reports only provider metadata, **never printing keys or tokens**.

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.spec.ECGenParameterSpec;
import java.util.Arrays;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public final class PlatformRandomnessExample {
    private static final SecureRandom RNG = new SecureRandom();

    public static void main(String[] args) throws Exception {
        // 1. Observe provider to aid environment verification.
        //    Provider metadata does not prove a specific entropy level.
        System.out.println("RNG algorithm: " + RNG.getAlgorithm());
        System.out.println("RNG provider: " + RNG.getProvider().getName());

        // 2. Generate 32 random bytes for token/secret.
        byte[] tokenSecret = new byte[32];
        RNG.nextBytes(tokenSecret);

        // 3. Generate AES-256 key; provider executes key generation.
        KeyGenerator aesGenerator = KeyGenerator.getInstance("AES");
        aesGenerator.init(256, RNG);
        SecretKey dataEncryptionKey = aesGenerator.generateKey();

        // 4. Generate a P-256 EC key pair for ECDSA signatures.
        KeyPairGenerator ecGenerator = KeyPairGenerator.getInstance("EC");
        ecGenerator.initialize(
            new ECGenParameterSpec("secp256r1"), RNG
        );
        KeyPair signingKeys = ecGenerator.generateKeyPair();

        // 5. Generate 96-bit nonce for one AES-GCM encryption.
        //    Never reuse this nonce with the same AES key on another encryption.
        byte[] gcmNonce = new byte[12];
        RNG.nextBytes(gcmNonce);

        if (dataEncryptionKey == null ||
                signingKeys.getPrivate() == null) {
            throw new IllegalStateException("Key generation failed");
        }

        System.out.println("Generated secrets without printing them");

        // Minimize exposure of one controllable array.
        Arrays.fill(tokenSecret, (byte) 0);
    }
}
~~~

**Analysis:**

1. **`RNG.getAlgorithm()`** and **`getProvider()`** reveal which provider the runtime picked. They are not entropy certifications, yet catch deployment misconfigurations.
2. **`KeyGenerator("AES")`** creates right-sized AES keys via vendor mechanisms; never turn weak passwords into AES keys.
3. **`KeyPairGenerator("EC")`** selects an elliptic-curve generator; **`secp256r1`** chooses P-256. Private keys must not be exported or logged in production.
4. **32-byte token secret** is 256 bits long; actual unpredictability relies on properly seeded `SecureRandom`/provider and keeping the token secret.
5. **12-byte GCM nonce** is for a single encryption; random generation does not prove zero collisions. High-request systems must bound total encryptions under the same DEK and enforce uniqueness strategies.
6. **`Arrays.fill`** does not wipe every secret copy in the JVM or providers. For long-lived key material, prefer KMS/HSM or proper keystores.

### 6.1. Why Not Use `java.util.Random`?

The snippet below merely demonstrates a design defect:

~~~java
// INSECURE for generating keys, session tokens, or HMAC secrets.
java.util.Random random =
    new java.util.Random(System.currentTimeMillis());
byte[] key = new byte[32];
random.nextBytes(key);
~~~

Timestamps are predictable, and this PRNG is not designed for security. An attacker knowing approximate key-generation time can search seeds or predict the output sequence. **Hashing the key array afterward does not fix missing entropy.**

### 6.2. Avoid Spreading Secrets at the Application Layer

Also avoid:

- Printing key bytes, DRBG state, seeds, or tokens to logs for debugging.
- Returning private keys in exceptions, telemetry, or diagnostic endpoints.
- Hardcoding keys in source code, images, or unprotected config files.
- Retaining plaintext key material in RAM longer than needed.
- Using one secret across multiple purposes without separating keys per policy.

## 7. Hardware RNGs: CPU, TPM, and HSM

**Hardware RNGs** can supply entropy or random bytes via hardware mechanisms. However, multiple types exist and cannot be equated.

| Source / device | Role | Notes |
|---|---|---|
| **CPU RNG instructions** | Supplies random/seed data via CPU mechanisms | Quality, error states, and OS mixing/consumption depend on platform |
| **TPM (Trusted Platform Module)** | Can support RNG and protect certain keys/platform state measurements | Does not replace KMS/HSM design or IAM governance |
| **HSM** | Can generate keys and randomness inside a secure hardware boundary | Needs assessment of entropy, device, certifications, key policies, and audits |
| **Dedicated hardware TRNG** | Extracts entropy from physical phenomena | Requires health tests, conditioning, and error handling |
| **OS RNG** | Aggregates and serves standard CSPRNG to processes | Typically the solid default for applications |

For example, CPUs supporting **`RDRAND`/`RDSEED`** instructions can contribute to random source pipelines, yet applications **should never depend solely on one CPU instruction call** while ignoring OS/provider contracts and error handling. Not all CPUs offer identical guarantees or capabilities.

In layered designs, the OS combines multiple sources per kernel procedures; HSMs maintain their own seeding and verification mechanisms. **Counting multiple sources does not prove aggregate entropy** if sources correlate, malfunction, or share a single failure point.

## 8. KMS and Cloud Services: Who Is Responsible for Key Generation?

A cloud platform may offer **KMS**, **dedicated HSMs**, **random-byte APIs**, **key-generation APIs**, or **data-key APIs**. Exact API names vary by vendor.

| Operation | Meaning | Questions to ask |
|---|---|---|
| **`GenerateKey`** | Creates a service-managed key | Algorithm, key usage, key origin, export policy, permissions |
| **`GenerateDataKey`** | Creates a DEK and typically returns protected form plus optional plaintext for app, per API | Is plaintext DEK kept out of logs/caches and minimized? |
| **`GenerateRandom`** | Requests random bytes via supported API | Source, size limits, access controls, availability? |
| **`Sign` / `Verify`** | Performs digital signatures using appropriate key | Is private key non-exportable? Who can Sign and how is it audited? |
| **`Wrap` / `Unwrap`** | Protects/unwraps DEKs using KEK | Wrapping algorithm, key ID/version, AAD/context, permissions? |

**KMS does not automatically strengthen a weak key imported by an application.** If an app creates a DEK from a guessable password and imports it into an HSM, that key material remains guessable. Policies must distinguish **keys generated inside the trusted boundary** from **keys imported by callers**.

### 8.1. Path of a DEK in Envelope Encryption

~~~mermaid
flowchart TD
    R["OS CSPRNG or KMS/HSM RNG"] --> D["Secret DEK"]
    D --> A["AES-GCM encrypt data"]
    P["Plaintext"] --> A
    A --> C["Ciphertext + nonce + tag"]
    K["KMS holds KEK"] --> W["Wrap DEK"]
    D --> W
    W --> E["Encrypted DEK"]
    C --> S["Store ciphertext & metadata"]
    E --> S
    M["Key ID/version + AAD/context"] --> S
~~~

When KMS creates both DEK and encrypted DEK, the application must clarify **whether KMS exports plaintext DEKs to the app** and its obligation to minimize plaintext lifetimes. When the app uses the DEK locally with AES-GCM, it remains responsible for **per-DEK nonce uniqueness**.

Rotating a KEK to a new version and **rewrapping** DEKs normally avoids re-encrypting all data if the KEK was not compromised; however, **if a DEK leaks or AES-GCM nonces collide**, evaluate generating a new DEK and re-encrypting affected data.

### 8.2. Availability and Fail-Safe Behavior

Calling KMS/HSM for key creation can hit network faults, quotas, permissions, hardware errors, or timeouts. **Never create keys with `java.util.Random` merely to avoid service interruption.**

Depending on the threat model, applications can:
- Reject secret-dependent operations when no valid random source exists.
- Use an approved local CSPRNG fallback **only if the architecture allows it** and the key lifecycle stays governed.
- Queue or retry per policy without repeating nonces, key material, or logging secrets.

Fail-safe is an architectural decision requiring pre-testing, not an ad-hoc catch block during key creation errors.

## 9. Random Sources in Containers, VMs, and Kubernetes

**Being a container does not mean having a separate entropy source.** Containers typically share the host kernel's RNG mechanism or virtualized platform feeds. Yet containerized Java apps can still fail if **manually managing seeds or snapshotting generator state**.

Scenarios to analyze:

| Event | Risk |
|---|---|
| **Image cloning** | Secrets hardcoded in images stay identical across every replica |
| **Fork / preloaded process** | Custom PRNG state can be duplicated lacking safe reinit |
| **VM snapshot / restore** | DRBGs or counters can revert to earlier state depending on platform |
| **Pod autoscaling** | If each pod manually initializes from a shared fixed seed, secrets/nonces repeat |
| **Cold start / early boot** | OS RNG may be unready depending on environment |
| **DB failover / restore** | AES-GCM nonce counters can revert to spent high-water marks |
| **Node / provider change** | `SecureRandom` algorithms or FIPS policies may shift |

### 9.1. Dangerous Snapshot Example

~~~text
VM A is snapshotted while a custom PRNG holds state S
             |
          Restore
           /    \
          v      v
      VM A1      VM A2
      state S    state S
          |      |
    token T1    token T1 (duplicates without defenses)
~~~

Do not assert **every VM clone repeats tokens**. Modern OS CSPRNGs may include reseed/fork defenses; inspect exact hypervisor, kernel, JDK, and provider behavior.

For **nonce counters**, even with a secure CSPRNG, restoring a database holding an older high-water mark can still reissue spent nonces under the same AES key. That is a **nonce-state management** bug independent of the RNG.

### 9.2. Preventive Design

- Rely on approved OS CSPRNGs/providers; never seed manually from pod names, hostnames, or PIDs.
- Never bake **keys, tokens, or seeds** into cloneable images or snapshots.
- For permitted custom DRBGs, follow documented **fork/restore/reseed** hooks; never invent your own.
- When a restore invalidates nonce state trust, **stop encrypting with the affected DEK and rotate keys** per plan.
- Monitor RNG sources and govern versions/providers across node, JDK, or HSM migrations.

## 10. Nonces, Salts, Tokens, and Keys: Different Randomness Needs

A common design mistake is labeling every input "random" without checking its purpose:

| Object | Needs unpredictability? | Needs uniqueness? | Needs secrecy? |
|---|---|---|---|
| **AES DEK / KEK** | **Yes** | Independent keys per design | **Yes** |
| **Private signing key** | **Yes** | Per generation workflow and key scope | **Yes** |
| **HMAC secret** | **Yes** | Separated by purpose/context | **Yes** |
| **Bearer token** | **Yes** | Avoid ID/token collisions per design | **Yes** |
| **Password salt** | Not necessarily unpredictable once published | Should be random, normally per-record | **No** |
| **AES-GCM nonce** | Not necessarily | **Must never repeat under same key** | No |
| **ECDSA per-signature `k`** | Must be secret/unexploitable, or secure deterministic derivation | Never improperly reused across signatures | **Yes** |
| **Anti-replay request ID** | Depends on protocol and threat model | Must not repeat within domain | Not necessarily |
| **HKDF salt / info** | Depends on standard design | Per protocol; never substitutes for input entropy | Not necessarily |

**Important:** AES-GCM nonces generated from a CSPRNG achieve only **probabilistic uniqueness**. If a system encrypts huge volumes under one DEK, enforce algorithmic limits or use a provably non-colliding deterministic nonce allocator.

Using the exact same nonce under **two genuinely independent DEKs** does not inherently violate GCM; uniqueness is scoped to key material. However, two key aliases pointing to **the same key material** do not create two separate scopes.

## 11. Decision Workflow for Choosing Random Sources in Java Systems

Use the following decision matrix:

| Need | Common suitable choice | Additional controls |
|---|---|---|
| **API / session tokens** | `SecureRandom` from approved provider | Length, scope, TTL, no log/token leakage |
| **App-generated AES DEK** | `KeyGenerator` with `SecureRandom` or supported API | KMS wrapping, key versioning, minimize plaintext |
| **Shared AES KEK** | Generated and stored in KMS/HSM | IAM, rotation, auditing, non-exportable if fit |
| **ECDSA/Ed25519 signing keys** | `KeyPairGenerator`/provider or HSM | Algorithm parameters, key usage, `Sign` access controls |
| **HMAC secrets** | Approved CSPRNG/KMS | Purpose separation, rotation, verification policies |
| **Password verifiers** | CSPRNG salt; Argon2id/scrypt or proper KDF | Work factor, anti-DoS, MFA, rate limiting |
| **AES-GCM nonces** | Bounded 96-bit CSPRNG or unique counter | Non-repeating per DEK, handle restarts/multi-writers |
| **Compliance keys** | Policy-approved provider/HSM/KMS | Audit configuration, algorithms, certifications |

### 11.1. Questions to Finalize Before Release

1. **Where are keys generated?** OS/JVM or KMS/HSM?
2. **Which provider does the runtime use?** Does it shift across JDK/node upgrades?
3. **What guarantees back entropy?** Do OS/provider/hardware have evaluation docs?
4. **How are random-source failures handled?** Are insecure fallbacks blocked?
5. **Where do secrets appear?** RAM, logs, backups, images, secret stores, APIs?
6. **When rotating, does key material truly change?** Do aliases/versions match real material?
7. **Do nonces and tokens have tailored rules?** Uniqueness, unpredictability, and lifetimes enforced?
8. **Are clone/restore/restart scenarios covered?** How are RNG state, nonce counters, and older sessions handled?

## 12. Key Lifecycle Management Tied to Random Sources

~~~mermaid
flowchart LR
    A["Approved entropy source / CSPRNG"] --> B["Generate key material"]
    B --> C["Provision / store in KMS-HSM"]
    C --> D["Use key per IAM + key usage"]
    D --> E["Monitor and audit"]
    E --> F["Rotate: generate fresh material"]
    F --> D
    D --> G["Revoke / disable on risk"]
    G --> H["Migrate data/trust"]
    H --> I["Destroy after handling dependencies"]
~~~

| Stage | Random-source checks |
|---|---|
| **Generation** | Approved CSPRNG/KMS/HSM used with sufficient entropy and algorithm parameters? |
| **Provisioning** | Secrets delivered over authenticated channels without leaking into CI/logs/images? |
| **Storage** | Private keys/DEKs/KEKs and backups protected; seeds/state kept unexposed? |
| **Usage** | Tokens/nonces/algorithm `k` properly generated or derived? |
| **Rotation** | Fresh keys genuinely generated rather than renaming aliases/versions; RNG health verified? |
| **Revocation** | If RNG ever failed, affected keys and artifacts scoped? |
| **Destruction** | Keys and copies destroyed per policy without unintended loss of valid data? |

**Reseeding differs from rotation.** Reseeding refreshes generator state; it does not turn already-issued weak keys into strong keys. If an untrusted RNG window is found, evaluate replacing keys and remediating data/signatures/tokens that relied on them.

## 13. Auditing, Monitoring, and Testing Random Sources

### 13.1. What Should Be Observed?

- Configured provider/algorithm and runtime versions (operational metadata).
- Policy changes, key origin, new key creations, key imports, and rotations.
- OS RNG, HSM, or KMS API error events where reliable telemetry exists.
- Execution paths denying secret creation without an approved source.
- Clone/restore/rollback events impacting counters/secrets.
- `GenerateKey`/`GenerateDataKey` traffic, caller identity, key ID/version, and outcomes.
- Anomalies in token issuance, logins, signing, or decryption.

**Never log raw entropy, seeds, CSPRNG/DRBG state, private keys, plaintext DEKs, tokens, or HMAC secrets.** Sending those into telemetry undermines the very secrecy the random source exists to protect.

### 13.2. Recommended Test Matrix

| Scenario | Expected outcome |
|---|---|
| App-generated DEK | Approved CSPRNG/provider used, never `Random` |
| Token generation | Policy-compliant length, never leaked in logs or wrong responses |
| Provider violates policy | Application fails closed, never uses weak PRNG |
| Node/JDK upgrade | Verify actual runtime RNG provider and attributes |
| Early boot with unready OS RNG | Never issues secrets from predictable fallback |
| Unauthorized KMS call | `GenerateKey`/`GenerateDataKey` denied and audited |
| Restore/clone | Verify design does not repeat tokens/nonces from restored state |
| Multiple workers sharing one DEK | Verify nonce uniqueness across aggregate traffic |
| KMS timeout | Never silently fall back to `java.util.Random` or `hash(timestamp)` |
| Operational RNG fault | Halt new secret generation per fail-safe policy |
| Post-RNG-incident rotation | Generate fresh keys from secure source, migrate data/trust |
| Auditing | Trace key IDs and callers without key material or DRBG state |

**Do not declare an RNG strong merely because a million bytes look uniform or a thousand keys differ.** Statistical checks can catch implementation bugs, yet cryptographic security requires evidence of entropy sources, DRBGs, configuration, updates, and threat models.

## 14. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Using `java.util.Random` for secrets | Outputs can be predicted | Use `SecureRandom` or KMS/HSM |
| Seeding `SecureRandom` with timestamps thinking it boosts security | Misunderstands entropy; unverified config | Let provider/OS manage seeds per evaluated policy |
| Picking `/dev/random` thinking it is always "stronger" | Can add latency without solving the right issue | Understand OS RNG contract and pick proper API |
| Treating 256 RNG source bytes as 2048 bits of entropy | Overestimates unpredictability | Rely on source evaluation, not byte counts |
| Using `hash(password)` as an AES-256 DEK | Key guessable via password | CSPRNG for DEKs; password KDF if password-based is required |
| Baking seeds into Docker images and scaling | Replicas may repeat output streams | Never embed seeds/secrets in images or snapshots |
| Ignoring VM snapshots/forks | Custom DRBGs or counters repeat | Use supported RNGs and safe restore handling |
| Confusing entropy with uniqueness | AES-GCM nonces collide despite strong random source | Design per-key uniqueness and traffic caps |
| Thinking HSM strengthens weak imported keys | Predictable material stays predictable inside secure boundary | Generate inside trusted boundary or vet import source |
| Checking provider name alone to claim certification | Ignores config or certification scope | Verify evaluation docs and operating modes |
| Logging seeds for debugging | Exposes state and secrets | Log safe metadata only; use fake seeds in tests |
| Reseeding post-incident while keeping old weak keys | Data/signatures remain at risk | Rotate/revoke impacted keys and re-evaluate artifacts |
| Failing open on KMS/RNG errors | Issues insecure secrets | Fail-safe design and approved fallback paths |

## 15. Practical Scenario: Java Service on Kubernetes Generating DEKs

A **Document Service** stores customer records. Each record is encrypted with **AES-GCM**, and DEKs are wrapped under a KMS KEK.

### Flawed Design

~~~java
// Never use in security systems.
java.util.Random rng = new java.util.Random(
    System.currentTimeMillis()
);
byte[] dek = new byte[32];
rng.nextBytes(dek);
~~~

Multiple pods start near the same time and PRNG state is predictable. Even though **KMS wraps the DEK**, an attacker guessing the DEK can still decrypt captured ciphertexts. KMS only protects **already-weak key material**.

### Improved Design

1. **Generate random DEKs via KMS** with proper key generation, or use a vetted, policy-approved **`KeyGenerator` + `SecureRandom`**.
2. Partition DEKs per object/tenant or appropriate scope; store **key ID/version** with ciphertext.
3. For AES-GCM, manage 96-bit nonces under a **zero-reuse per DEK** strategy across pod restarts, failovers, and restores.
4. Minimize plaintext DEKs in RAM; never log; use KMS wrap/unwrap with tenant-scoped IAM and auditing.
5. Monitor `GenerateDataKey` events and all key policy changes; never treat wrap success as proof of DEK entropy if DEKs are app-imported.
6. Upon finding an RNG defect, inventory **DEKs generated by faulty code**, block them for new encryptions, create secure DEKs, and assess re-encrypting data.
7. Test snapshot rollbacks, cold starts, and node/JDK swaps; never fall back to weak PRNGs if KMS is unreachable.

### Responsibility Diagram

~~~text
Java / Kubernetes:
  authenticate workload + select right DEK, tenant, nonce
                  |
                  +--> KMS: generate / wrap / unwrap
                  |
                  +--> App-level AES-GCM (if plaintext DEK in RAM)
                  |
                  +--> Audit: caller, key version, result

KMS/HSM:
  protect KEKs and key generation per service contract

OS/JVM:
  supply SecureRandom if app generates secrets locally

Verifier / other services:
  check authorization, metadata, and data authenticity
~~~

**Lesson:** a secure random source is only one **part** of the architecture. Remaining layers include **KMS/HSM policies, key material protection, nonce uniqueness, IAM, auditing, and incident response plans**.

## 16. Self-Check Questions

**Q1. Why should `java.util.Random` not be used for AES keys?**

**Answer:** It is not designed as a CSPRNG; state and seeds can be predicted. Use `SecureRandom`, `KeyGenerator` with an approved provider, or KMS/HSM.

**Q2. How does a CSPRNG differ from an entropy source?**

**Answer:** An entropy source supplies uncertainty; a CSPRNG/DRBG uses a securely seeded secret state to produce many unpredictable bytes algorithmically.

**Q3. Does `SHA-256(timestamp)` produce a 256-bit-entropy key?**

**Answer:** No. Output length is 256 bits, yet entropy never exceeds the timestamp's true uncertainty.

**Q4. Is Linux `/dev/random` always safer than `/dev/urandom`?**

**Answer:** Do not draw that conclusion. Understand kernel RNG initialization and API behavior per Linux version; for normal applications, standard OS CSPRNG interfaces are appropriate.

**Q5. Does Java `SecureRandom` always use the same algorithm across every OS/JDK?**

**Answer:** No. Providers, configuration, and runtime determine the exact algorithm, seed source, and behavior.

**Q6. Must `getInstanceStrong` be used for every token?**

**Answer:** No. It picks algorithms from the strong configuration and can impact latency; choose based on policy/provider and app needs.

**Q7. Must an AES-GCM nonce be secret and unpredictable?**

**Answer:** Not necessarily. What is crucial is **never reusing a nonce with the same key**; properly allocated counters can suffice.

**Q8. Do private signing keys inside an HSM still carry risks?**

**Answer:** Yes. Overly broad IAM permits `Sign` abuse, or imported keys may initially have poor entropy. HSMs do not replace permission and key-origin governance.

**Q9. If KMS fails, is falling back to `java.util.Random` allowed to keep services up?**

**Answer:** No. Fail closed or use an evaluated, approved fallback path.

**Q10. Do VM clones always cause RNG output collisions?**

**Answer:** No. This depends on OS/DRBG/hypervisor design, yet must be evaluated for snapshot/restore or custom PRNGs.

**Q11. Does reseeding today cure a weak DEK created yesterday?**

**Answer:** No. Old DEKs remain guessable; scope impact, rotate/revoke, and remediate affected data.

**Q12. Why is `KeyGenerator` better than hashing a string as an AES key?**

**Answer:** `KeyGenerator` uses provider key generation matching algorithm requirements and `SecureRandom`; hashing a guessable string adds no secret entropy.

**Q13. Do password salts require secrecy like HMAC keys?**

**Answer:** No. Salts are typically public and separate password hashing outputs; HMAC keys are secrets requiring protection.

**Q14. If generated tokens are all distinct, is the random source proven secure?**

**Answer:** Not yet. A counter also emits distinct values while remaining predictable; tokens must be unpredictable and kept secret.

**Q15. Why must real key material still be checked when rotating a key alias?**

**Answer:** Changing an alias does not necessarily generate a new key. If the underlying key was weak or leaked, a new alias fixes nothing.

## 17. Operational Checklist and Takeaways

Before deploying a secret-generating service, verify:

- **Platform:** Which Linux/Windows/macOS/Android, JDK, and provider versions are running?
- **Source:** Which mechanism backs Java `SecureRandom` per approved documentation/config?
- **Initialization:** Is the OS RNG confirmed ready before generating private keys/tokens?
- **Independence:** Can clones, pods, VM restores, or forks duplicate generator state or nonces?
- **APIs:** Is `Random`, timestamps, UUIDs, PIDs, or password hashes mistakenly placed where a CSPRNG belongs?
- **Keys:** Are DEKs/KEKs/private keys generated via suitable providers/KMS/HSM with right algorithms, key usage, versions, and cryptoperiods?
- **Nonces/salts:** Are uniqueness, unpredictability, and confidentiality properly distinguished per cryptographic mechanism?
- **IAM:** Who can call `GenerateKey`, `GenerateDataKey`, `Sign`, `Decrypt`, `Wrap`/`Unwrap`, or alter policies?
- **Auditing:** Are provider metadata, key ID/version, caller, and outcomes logged without exposing seeds/secrets?
- **Incidents:** On RNG/KMS/provider faults, does the system fail safely with plans to scope and rotate/revoke impacted keys?
- **Operations:** Are evaluations revisited when upgrading JDK/OS, changing providers, swapping hardware, or migrating clouds?

**Takeaway:** **Platform random sources** form a chain of trust from **entropy source → OS/runtime CSPRNG or DRBG → key/secret generation APIs**. Java applications should use **`SecureRandom`/`KeyGenerator`** or evaluated **KMS/HSM** services while respecting platform API contracts; never manufacture "secure randomness" from timestamps, ordinary PRNGs, or single-round password hashes. Random-source governance must always pair with **DEK/KEK management, AES-GCM nonces, digital signatures, IAM, auditing, rotation, revocation, and key destruction**.
