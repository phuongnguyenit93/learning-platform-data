# Memory hardness

## 1. What is memory hardness?

**Memory hardness** is a property of a cryptographic computation requiring a substantial amount of **memory**, where reducing memory usage inevitably forces an unavoidable increase in computational work or runtime by design. In password protection, it is a core property of modern **password-based key derivation functions (password KDFs)** and **password hashing functions**.

When storing passwords, systems normally **never store plaintext passwords**. Instead, they compute a verification value from the password, salt, and derivation parameters; at login, they recompute and compare. If the database is stolen, attackers can test candidate passwords on their own hardware **without sending login requests**. A KDF demanding significant memory *per guess* makes testing millions or billions of candidates on GPUs/ASICs substantially costlier.

In the **KDFs and Passwords** chapter of module `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS`, memory hardness bridges three concerns:

- **Cryptography:** choosing Argon2id/scrypt or appropriate options to protect low-entropy secrets like passwords.
- **Operations:** tuning CPU cost, memory, latency, parallelism, and request limits.
- **Key management:** separating password hashes from symmetric DEKs/KEKs, secret peppers, KMS/HSM, key rotation, access permissions, auditing, and recovery plans.

**Key takeaway:** memory-hard **does not mean "impossible to brute force"** or "just throw RAM at it to be safe." Weak passwords can still be guessed, GPUs can still attack, and overly memory-hungry settings can cause **denial of service** against your own system.

After this lesson, you can:

1. Explain why passwords require **slow, memory-intensive derivation functions** instead of general hashes or HKDF.
2. Distinguish **memory cost**, **time cost**, **parallelism**, salt, pepper, and output length.
3. Compare Argon2id, Argon2i, Argon2d, scrypt, PBKDF2, and HKDF by threat model.
4. Estimate memory pressure under **concurrent verifications** and design resource caps.
5. Describe safe flows for storing, verifying, and upgrading password hashes with metadata/versioning.
6. Apply memory-hard KDFs when deriving encryption keys from passwords without confusing them with envelope encryption.
7. Understand a Java example calling an **Argon2id library outside the JDK** and the controls needed before production.

## 2. Why does password hashing need memory hardness?

User-chosen passwords typically carry far **lower entropy** than a CSPRNG-generated 256-bit AES key. Even if both span 32 characters/bytes, a password like `MyCompany2026!MyCompany2026!` may fall to dictionary attacks, whereas a random 32-byte key spans a vastly larger search space.

If a system stores:

```text
password_hash = SHA-256(password)
```

an attacker stealing the user table can evaluate SHA-256 across huge candidate sets at high speed on specialized hardware. SHA-256 is designed to be **fast** and consume minimal memory—ideal for integrity checks, yet a liability when used directly for password hashes.

A password-protecting KDF intentionally makes **each trial resource-intensive**:

\[
H = \operatorname{PasswordKDF}(P,\;S,\;\text{parameters})
\]

Where `P` is the password, `S` is a per-record random salt, and `parameters` govern compute/memory costs. A server verifying a valid password pays this cost once per login, while an attacker testing vast candidate lists pays it **repeatedly for every candidate**.

### 2.1. Two distinct attack models

| Model | What does the attacker do? | Key defenses |
| --- | --- | --- |
| **Online guessing** | Sends repeated login attempts to the live system | Rate limiting, behavioral controls, MFA/passkeys, alerting, carefully designed lockout policies. |
| **Offline cracking** | Obtains hash/salt/parameters and tests passwords on their own machines | Modern password KDF, memory hardness, unique salts, strong passwords, pepper where appropriate. |

Memory hardness primarily raises the cost of **offline attacks**; it **does not replace** rate limiting and multi-factor authentication on online channels.

In an online environment, setting memory cost very high without bounding concurrent requests can exhaust RAM and block legitimate logins. Thus, secure systems must **balance attacker cost against legitimate service availability**.

### 2.2. Relationship between time, memory capacity, and memory bandwidth

Suppose two algorithms take the same runtime on a developer's laptop:

- Algorithm A uses tiny RAM while executing many sequential hashes.
- Algorithm B continually reads and writes a large memory region with data dependencies.

With A, multi-core hardware can test many passwords concurrently using minimal RAM per attempt. With B, concurrent attempts contend over both **memory capacity** and **memory bandwidth**. GPUs/ASICs can still accelerate attacks, yet parallelism scale and hardware cost are constrained by memory-hard designs.

**Memory-hard does not mean GPU-proof.** The goal is raising hardware cost or curbing specialized hardware's scaling edge, not guaranteeing GPUs are always slower than CPUs.

## 3. Conceptual properties of memory-hardness

A function can allocate lots of memory yet **still have poor memory hardness**. For example, if a program allocates a huge array but ignores most elements when computing the result, an attacker can skip allocating that unused memory.

Memory-hard KDFs aim to structure computation so that:

1. Steps depend on intermediate values stored across working memory.
2. Dropping intermediate values forces the evaluator to **recompute** many steps.
3. Scaling parallel specialized hardware incurs added memory capacity and/or bandwidth cost.
4. Memory access patterns and safety bounds are analyzed within the algorithm's design.

```mermaid
flowchart LR
    P["Password + salt"] --> I["Initialize state"]
    I --> M["Intermediate data blocks in RAM"]
    M --> R["Multiple dependent reads/writes"]
    R --> M
    R --> O["Tag / derived key"]
    A["Attempt to shrink memory"] -.-> C["Must recompute extensive data"]
    C -.-> R
```

This is a **conceptual diagram**, not a low-level specification of an Argon2id implementation. Exact *time–memory trade-off* proofs depend on the algorithm, version, configuration, and attack model.

### 3.1. Memory cost, time cost, and parallelism

Three parameters common in **Argon2**:

| Symbol | Name | Practical meaning |
| --- | --- | --- |
| `m` | **Memory cost** | Memory footprint required by the algorithm, typically expressed in **KiB** in Argon2 APIs and PHC strings. |
| `t` | **Time cost** | Number of processing passes (*passes/iterations*) over the memory region as defined by Argon2; **not** direct milliseconds. |
| `p` | **Parallelism** | Number of parallel *lanes* permitted by the configuration, affecting multi-thread execution and CPU usage. |
| `salt` | Salt | Unique value per password hash creation; does not need to be secret. |
| `tag length` | Output length | Length of the output result, usually a tag long enough for a verifier. |

`m=65536, t=3, p=1` in Argon2 syntax corresponds to **64 MiB memory cost, 3 passes, 1 lane** (assuming `m` is in KiB). It does not mean "at most 64 MiB RAM for the whole process," since the runtime, library, and concurrent requests incur additional overhead.

**Increasing `p` does not automatically multiply strength or memory by `p`.** In Argon2, `m` specifies total memory per the parameter definition and is partitioned across lanes; `p` controls lane parallelism. Always measure real load using the exact target library and platform.

### 3.2. Memory capacity and bandwidth are two distinct limits

When a computation needs a large memory buffer, how many evaluations fit simultaneously in RAM/VRAM is bounded by **capacity**. When computations constantly read and write data, throughput is also bounded by **bandwidth** and memory access patterns.

A memory-heavy check may still run fast if hardware has ample bandwidth; conversely, under many concurrent logins, memory bandwidth and CPU may bottleneck before RAM capacity fills up. Benchmark under realistic concurrency rather than extrapolating purely from `m`.

## 4. Comparing related algorithms and KDFs

| Algorithm / function | Significant memory hardness? | Typical purpose | Notes |
| --- | --- | --- | --- |
| **Argon2id** | **Yes** | Password hashing and password-based key derivation | Common modern choice; requires configuring `m,t,p`, salt, and resource caps. |
| **Argon2i** | Yes | Argon2 variant with memory access patterns less dependent on secret data | Evaluate side-channel model and design assumptions. |
| **Argon2d** | Yes | Variant with data-dependent memory accesses | Carries side-channel considerations; not default for typical password hashing. |
| **scrypt** | **Yes** | Password hashing / password-based KDF | Uses `N,r,p`; configuration and resource behavior differ from Argon2. |
| **PBKDF2-HMAC** | Not memory-hard in the modern sense | Iterated-HMAC password KDF; may be needed for compatibility/policy | Primarily scales **compute cost**; should not be labeled memory-hard on par with Argon2id. |
| **bcrypt** | Lacks strong memory-hardness of Argon2id/scrypt | Password hashing for existing systems | Mind input byte-length limits in common implementations and plan upgrades. |
| **HKDF** | **No** | Deriving multiple keys from adequately high-entropy input material | **Never use directly to deter weak-password guessing**. |
| **Raw SHA-256** | No | Data hashing, protocol building block | **Never use alone** for password storage. |

**Argon2id** combines features of Argon2i and Argon2d by design to balance hardware attack resistance against side-channel exposure. For new password hashing applications, Argon2id is typically preferred when libraries, platforms, and compliance permit. If an environment mandates another option, consult applicable standards and apply compensating controls.

### 4.1. Why doesn't HKDF replace password hashing?

**HKDF** splits and expands a high-entropy input secret into keys for distinct purposes. It excels with cryptographic secrets such as key-agreement outputs or high-entropy master keys.

User passwords normally **do not** satisfy that entropy assumption. Storing `HKDF(password)` lets attackers test huge numbers of candidate passwords relatively cheaply. A sound design uses a **costly password KDF**, then applies domain-separated derivation if further child keys are needed via an evaluated mechanism.

### 4.2. Argon2id and scrypt do not share the same parameter model

Example:

```text
Argon2id: memoryKiB=m, iterations=t, parallelism=p
scrypt:   CPU/memory parameter N, blockSize r, parallelization p
PBKDF2:   iteration count + PRF/hash, no equivalent memory cost
```

You cannot plug Argon2id's `m=65536` into scrypt's `N` and claim identical memory footprint or security level. Each algorithm defines its own parameters, constraints, and tuning methodology.

## 5. Argon2id: memory hardness in password hash design

Argon2 is standardized in **RFC 9106**. Argon2id is typically invoked as:

\[
\text{tag} = \operatorname{Argon2id}(password,\ salt,\ m,\ t,\ p,\ \text{tagLen})
\]

Conceptually, Argon2id populates intermediate blocks across a memory region and processes them over multiple passes per specification. Variants differ in how intermediate blocks are addressed to balance attack resistance against side channels.

Applications should never hand-roll block/lane loops. Use a **vetted cryptographic library**, explicit algorithm version, and the library's official storage encoding.

### 5.1. Salt and memory hardness complement each other

**Salt** is a unique random value per password hash creation. Salt can be stored **alongside** the hash.

Two users with the same password but different salts yield different outputs:

```text
userA:
  password = "weak-password"   salt = random-16-bytes-A
  hash = Argon2id(password, salt-A, parameters)

userB:
  password = "weak-password"   salt = random-16-bytes-B
  hash = Argon2id(password, salt-B, parameters)
```

Salt stops **direct reuse** of shared precomputed tables and hampers multi-record attacks. Salt **does not turn a weak password into a strong one**, nor replace the memory-hard cost of every trial.

Generate salts via **CSPRNG**; 16 random bytes is a common illustrative choice for Argon2id. Never substitute user ID, email, timestamps, or predictable strings for **random salts**. When a library safely generates salts natively, prefer its built-in mechanism to avoid implementation mistakes.

### 5.2. How does pepper differ from salt?

**Pepper** is an extra secret managed **outside** the password hash database (e.g., in a secrets manager or KMS/HSM). Its purpose is raising a barrier if only the **database** is stolen without exposing the separate secret.

| Property | Salt | Pepper |
| --- | --- | --- |
| Secret? | **No** | **Yes** |
| Scope | Usually unique per password hash | May be shared per group/app or partitioned by policy |
| Where stored? | Inside hash record / PHC string | Outside hash DB, under access control and auditing |
| Rotation | Usually rotated when creating a new hash | Requires replacement/recovery plan; may need rehashing or resets |
| Offline guessing defense | Stops shared precomputation; does not make individual trials costlier | Hinders guessing when DB leaks alone; never replaces Argon2id |

Never treat pepper as a "secret salt" you can shove into a standard salt field and expect compatibility or safety. When adding pepper, use an **evaluated and supported scheme**—such as a properly placed keyed MAC per internal standards—manage pepper versions, and plan for KMS/secrets-manager unavailability.

**Losing pepper** can break verification of legacy passwords if the design depends on it unconditionally. **Pepper compromise** may require secret rotation plus transitional login rehashing or forced password resets. Both scenarios need explicit runbooks.

### 5.3. Output length does not replace `m/t` cost

Argon2id can output various lengths per API. Longer outputs **do not automatically make guessing costlier** if memory and time costs remain unchanged. For password verifiers, pick a sufficiently long library-standard output; `m, t, p` are what govern per-evaluation resources.

## 6. Tuning `m, t, p` in real systems

No single parameter tuple suits every workload. An internal portal for dozens of staff, a consumer auth service serving millions, and an offline mobile app have vastly different **RAM, CPU, concurrency, and latency budgets**.

### 6.1. An illustrative parameter set

Suppose a test environment uses:

```yaml
algorithm: argon2id
argon2_version: 19
memory_kib: 65536       # 64 MiB
iterations: 3
parallelism: 1
salt_bytes: 16
tag_bytes: 32
policy_id: password-kdf-policy-v1
```

These values **solely illustrate reading parameters and calculating resources**, not a universal recommendation or sufficient baseline for all apps. When deploying, consult current organizational security guidelines and standards like RFC 9106, then **benchmark on real hardware**.

Common pitfalls to avoid:

- `memory_kib: 65536` means **65,536 KiB**, equal to **64 MiB**.
- `iterations: 3` means 3 Argon2 passes, **not 3 milliseconds**.
- `parallelism: 1` is the lane count for one hash, **not concurrent logins**.
- `tag_bytes: 32` is output length, **not intermediate working memory**.

### 6.2. Concurrent requests can exhaust RAM

Suppose each password check uses **64 MiB memory cost**. If 20 checks execute concurrently, **algorithm working memory alone** approaches:

\[
20 \times 64\ \text{MiB} = 1280\ \text{MiB} \approx 1.25\ \text{GiB}
\]

Total process memory also includes heap, thread stacks, network buffers, framework overhead, library structures, caches, logs, and unrelated requests.

| Concurrent verifications | Approx. Argon2id working memory at 64 MiB each |
| ---: | ---: |
| 1 | 64 MiB |
| 5 | 320 MiB |
| 10 | 640 MiB |
| 20 | 1.25 GiB |
| 40 | 2.5 GiB |

This approximation is **not** a hard RAM ceiling; actual usage depends on library internals, `p`, and scheduling. It clearly highlights an operational risk: **capping concurrent password KDF executions** is vital, especially inside memory-limited containers.

### 6.3. Benchmarking and parameter-selection methodology

A practical cycle:

1. **Define goals:** offline cracking resistance, acceptable login latency, per-request RAM budget, and traffic model.
2. **Select algorithm:** Argon2id if supported by policy and platform; specify exact version and library.
3. **Start from approved reference settings:** never rely on outdated or overly weak defaults out of convenience.
4. **Measure with test payloads:** warm up appropriately, capture median and p95/p99 latency; watch CPU, RSS/native memory, and JVM GC.
5. **Measure under concurrency:** simulate login bursts, autoscaling, container memory caps, wrong-password paths, and timeouts.
6. **Tune `m, t, p`:** prioritize sensible RAM budgets and guided resistance; weigh operational costs of adding passes or parallelism.
7. **Bound queues and concurrency:** never let unauthenticated requests spawn unbounded memory-heavy tasks.
8. **Version policies:** store parameters alongside hashes; establish upgrade criteria, post-deploy monitoring, and safe rollback plans.
9. **Re-evaluate periodically:** re-benchmark whenever hardware, traffic, threat models, or standards change.

Never test a single hash on a developer workstation and ship those parameters straight to production. P95/P99 latency under load alongside **headroom memory** reveals true operational risk.

### 6.4. Mitigating denial-of-service risk

Memory-hard KDFs intentionally burn memory and CPU; a public login endpoint can be abused to trigger expensive work.

Coordinated defenses:

- **Rate limit** across multiple dimensions (IP, account, device, tenant), avoiding single-key limits trivially bypassed or abused.
- Use a **semaphore, worker pool, or bounded queue** to cap concurrent KDF jobs against actual RAM.
- Set request timeouts and payload caps while preserving reasonable login UX.
- When parsing untrusted hash strings, **enforce bounds on `m, t, p` and field lengths before allocating RAM**; never let attackers pass huge `m` values.
- Handle non-existent accounts carefully to curb **user enumeration** while bounding cost to avoid DoS.
- Monitor **native memory/RSS**, not just Java heap; many crypto libraries allocate off-heap memory.
- Isolate capacity, alert on queue/latency spikes, and run controlled load tests.

Slashing parameters just to stop timeouts creates long-term security exposure. When resources run tight, re-evaluate sizing, architecture, and operational budget rather than quietly weakening password hashing across all accounts.

## 7. Storing and verifying password hashes with Argon2id

A complete password hash record generally contains **algorithm, version, parameters, salt, and output**, while **never containing plaintext passwords**.

Example **PHC string** format:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<tag-base64>
```

The string above is **merely a syntax template**; bracketed sections `<...>` are placeholders, not real generated values. The `$` delimiters, Base64 rules, and parameters follow the library's PHC contract.

Fields:

| Field | Explanation |
| --- | --- |
| `argon2id` | Algorithm and variant |
| `v=19` | Argon2 algorithm version corresponding to version 1.3 in PHC encoding |
| `m=65536` | Memory cost in **KiB** |
| `t=3` | Time cost / passes |
| `p=1` | Parallelism |
| Salt | Record-specific random value |
| Tag | Output computed from password + salt + configuration |

**Salts and parameters can be stored publicly in the DB.** Security relies not on hiding `m, t, p` or salt, but on password secrecy, algorithm strength, per-guess cost, and protecting optional secrets like pepper.

### 7.1. Hash creation flow at registration or password setting

```mermaid
sequenceDiagram
    participant U as User
    participant A as Authentication service
    participant C as CSPRNG
    participant K as Argon2id library
    participant D as User database
    U->>A: Submit password over protected channel
    A->>A: Validate password policy and input limits
    A->>C: Generate fresh salt
    C-->>A: Random salt
    A->>K: Hash(password, salt, m, t, p)
    K-->>A: Tag
    A->>D: Save PHC string / hash metadata
    A->>A: Minimize password lifetime in memory
```

Note: **every password change or reset requires a fresh salt**. If applying pepper or KMS/HSM post-processing, follow approved policy and preserve version markers rather than mixing secrets into the format incompatibly.

### 7.2. Verification flow at login

```mermaid
flowchart TD
    A["Receive password over secure channel"] --> B["Load account hash/metadata"]
    B --> C["Validate syntax, algorithm, and m/t/p caps"]
    C --> D["Extract stored salt and parameters"]
    D --> E["Recompute Argon2id / verify via library"]
    E --> F{"Tag matches?"}
    F -- No --> G["Reject, record metadata per policy"]
    F -- Yes --> H["Check MFA, account state, and policy"]
    H --> I{"Hash needs upgrade?"}
    I -- Yes --> J["Create new hash with fresh salt and current policy"]
    J --> K["Persist safely, track version"]
    I -- No --> L["Login succeeds"]
    K --> L
```

**Do not:** try to decrypt a password hash to recover a password, because password hashing is one-way; do not turn a `PHC string` into an AES key; do not skip policy checks after a password match.

For missing accounts, apply consistent error responses and load bounds to limit both **user enumeration** and DoS. External responses should remain generic while internal logs record minimal diagnostic metadata.

### 7.3. Rehashing during parameter upgrades

Suppose an account was created years ago with `m=32768,t=2`, whereas current policy requires higher evaluated settings. When the user logs in **successfully**, the system briefly holds the password and can compute a new hash using a **fresh salt** and current parameters.

The workflow should:

1. Verify the old hash using the exact algorithm/params recorded in the entry, **within safe processing limits**.
2. After verification and policy checks succeed, generate a new hash under current policy.
3. Persist the update using concurrency-safe writes against concurrent logins (e.g., matching the old hash/version).
4. Never retain plaintext passwords beyond the request lifecycle; handle migration errors without breaking valid login.
5. Track the share of accounts still on legacy hashes and plan handling for long-dormant accounts.

**You cannot rehash an entire DB with new parameters without the passwords or an equivalent secret.** Upgrading users who rarely log in may require forcing a password reset through a protected account recovery flow.

## 8. Java example: implementing memory-hard password hashing

**Java SE/JDK does not include a built-in standardized Argon2id API akin to `MessageDigest.getInstance("SHA-256")`.** Java applications typically use a vetted, actively patched Argon2id library or a service exposing a suitable API.

The example below illustrates the **Bouncy Castle Lightweight API** via `Argon2Parameters` and `Argon2BytesGenerator`. These are external library APIs, **not built into the JDK**. Pick a Bouncy Castle release supporting Argon2id, manage dependencies, apply patches, and test behavior in your runtime environment.

The snippet takes a password **already converted to UTF-8 bytes** at the input layer, avoiding claiming it can wipe every `String` or runtime copy. Production code needs a consistent Unicode/encoding policy and sensitive-data lifecycle.

```java
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;

import org.bouncycastle.crypto.generators.Argon2BytesGenerator;
import org.bouncycastle.crypto.params.Argon2Parameters;

public final class MemoryHardPasswordDemo {
    private static final SecureRandom RNG = new SecureRandom();

    // ILLUSTRATIVE ONLY: benchmark before applying to production systems.
    private static final int MEMORY_KIB = 64 * 1024;
    private static final int ITERATIONS = 3;
    private static final int PARALLELISM = 1;
    private static final int SALT_BYTES = 16;
    private static final int TAG_BYTES = 32;

    // Illustrative internal record: production uses standard encodings like PHC.
    // byte[] fields in records remain mutable; apply defensive copies.
    record StoredHash(
        int memoryKiB,
        int iterations,
        int parallelism,
        byte[] salt,
        byte[] tag
    ) {}

    static byte[] derive(
        byte[] passwordUtf8,
        byte[] salt,
        int memoryKiB,
        int iterations,
        int parallelism
    ) {
        Argon2Parameters params = new Argon2Parameters.Builder(
                Argon2Parameters.ARGON2_id)
            .withVersion(Argon2Parameters.ARGON2_VERSION_13)
            .withSalt(salt)
            .withMemoryAsKB(memoryKiB)
            .withIterations(iterations)
            .withParallelism(parallelism)
            .build();

        Argon2BytesGenerator generator = new Argon2BytesGenerator();
        generator.init(params);

        byte[] output = new byte[TAG_BYTES];
        generator.generateBytes(passwordUtf8, output);
        return output;
    }

    static StoredHash hashNewPassword(byte[] passwordUtf8) {
        byte[] salt = new byte[SALT_BYTES];
        RNG.nextBytes(salt);

        byte[] tag = derive(
            passwordUtf8, salt, MEMORY_KIB, ITERATIONS, PARALLELISM
        );
        return new StoredHash(
            MEMORY_KIB, ITERATIONS, PARALLELISM,
            salt.clone(), tag
        );
    }

    static boolean verify(
        byte[] passwordUtf8,
        StoredHash stored
    ) {
        if (stored == null || stored.salt() == null
                || stored.tag() == null
                || stored.salt().length != SALT_BYTES
                || stored.tag().length != TAG_BYTES) {
            return false;
        }

        // Demo resource cap. Real systems need parsers and policy enforcement.
        if (stored.memoryKiB() != MEMORY_KIB
                || stored.iterations() != ITERATIONS
                || stored.parallelism() != PARALLELISM) {
            return false;
        }

        byte[] candidate = derive(
            passwordUtf8,
            stored.salt(),
            stored.memoryKiB(),
            stored.iterations(),
            stored.parallelism()
        );
        try {
            return MessageDigest.isEqual(candidate, stored.tag());
        } finally {
            Arrays.fill(candidate, (byte) 0);
        }
    }

    public static void main(String[] args) {
        byte[] password = "demo-password-only"
                .getBytes(java.nio.charset.StandardCharsets.UTF_8);
        byte[] wrong = "not-the-password"
                .getBytes(java.nio.charset.StandardCharsets.UTF_8);

        try {
            StoredHash stored = hashNewPassword(password);
            System.out.println("Correct: " + verify(password, stored));
            System.out.println("Wrong: " + verify(wrong, stored));
        } finally {
            Arrays.fill(password, (byte) 0);
            Arrays.fill(wrong, (byte) 0);
        }
    }
}
```

**What the code demonstrates:**

- `Argon2Parameters.ARGON2_id` selects Argon2id; `ARGON2_VERSION_13` selects the corresponding algorithm version in this API.
- `withMemoryAsKB`, `withIterations`, `withParallelism` configure `m, t, p` in the library's units.
- Every new password hash receives its own **random salt**.
- **No plaintext password** is stored in the record; parameters, salt, and tag are persisted for verification.
- `MessageDigest.isEqual` compares binary tags appropriately; this **does not guarantee the entire login endpoint runs in constant time**.
- The demo verifies only **one fixed policy** without legacy policy migration. Supporting historical hashes requires allowing **approved parameter combinations** while keeping DoS caps.

### 8.1. Additional steps required before production

- **Library and format:** use an up-to-date Argon2id release, monitor CVEs, and use a tested PHC encoder/parser rather than fragile string splitting.
- **Input validation:** bound oversized passwords, record syntax, salt/tag lengths, `m, t, p`, and concurrent verification counts.
- **Password lifecycle:** minimize copies, never log passwords; wipe application-owned arrays where possible while **never claiming total RAM erasure across the JVM/libraries**.
- **Password policy:** check breached/common dictionaries, support passphrases, and require MFA or passkeys where appropriate.
- **Hash upgrades:** maintain policy/version metadata, rehash on login, and provide reset flows for dormant accounts.
- **Endpoint hardening:** TLS, rate limiting, anomalous login detection, replay/session-hijack protections, and account recovery controls.
- **Pepper if used:** manage in KMS/HSM/secrets manager with rotation, versioning, and outage/compromise playbooks.
- **Load testing:** measure latency, off-heap RAM, and queue behavior in real containers; feed metrics into SLOs and alerts.

### 8.2. Memory-hard is not equivalent to "constant-time"

The two concepts address **two different problems**:

- **Memory hardness:** raises resources needed per candidate check, especially against large-scale offline attacks.
- **Constant-time / side-channel resistance:** reduces secret information leakage through execution timing or resource access patterns within an applicable threat model.

Argon2id includes side-channel considerations in its design, which does not mean **every code path in a Java application** (record parsing, DB lookup, errors, logging, thread scheduling) takes constant time. Always evaluate your threat model and choose appropriate libraries.

## 9. Deriving encryption keys from passwords: must differ from password verifiers

Two easily confused requirements:

1. **Password verification:** storing a value to **check if a password is right or wrong**, with no need to recover the password.
2. **Password-based encryption (PBE):** deriving an **encryption/wrapping key** from a password to protect data that must later be **decrypted**.

Both can employ a memory-hard password KDF, yet **outputs, metadata, permissions, and lifecycles** differ.

### 9.1. Key derivation and AEAD encryption

A simple conceptual PBE flow:

```mermaid
flowchart TB
    P["Password"] --> K["Argon2id: KDF with salt and m/t/p"]
    S["Salt + KDF parameters"] --> K
    K --> E["Derived key for AEAD"]
    E --> C["AES-GCM / AEAD encrypt-decrypt"]
    N["Proper nonce + AAD"] --> C
    C --> D["Ciphertext + authentication tag"]
```

For AES-256-GCM, a suitable KDF output may be **32 bytes** as keying material in the designed scheme. Beyond salt and KDF parameters, the system must persist or resolve **nonce, authentication tag, algorithm, format version, and context-binding metadata** to decrypt properly.

Never casually reuse **the exact same Argon2id output** as both a password verifier and an AES key. **Separate purposes** via independent secrets or an evaluated domain-separated derivation flow, such as dedicated salts/contexts per design.

### 9.2. Combining with envelope encryption

In general key management systems:

- **DEK**: randomly generated data key encrypting data via AES-GCM.
- **KEK**: key wrapping the DEK, often managed by KMS/HSM.
- **Password-derived key**: key derived via password KDF, usable as a wrapping layer for data/DEKs in a dedicated PBE design.

When a password protects a DEK:

```text
Password + salt + Argon2id  ->  password-derived wrapping key
Random DEK                  ->  encrypt data with AEAD
Password-derived key        ->  wrap/protect DEK using approved scheme
Stored: ciphertext, wrapped DEK, nonce(s), salt, KDF params, versions
```

**Changing the password** does not necessarily require re-encrypting all data if you can **unwrap the DEK with the old password-derived key and rewrap it with a key derived from the new password** using an approved authenticated wrapping scheme. If the **DEK was compromised**, rewrapping does not restore DEK confidentiality; rotate the DEK and re-encrypt.

**Forgetting the password** can cause permanent loss of decryption capability if no secret recovery mechanism was designed. Never equate a "database password reset" with recovering a DEK: resetting a login verifier requires **no knowledge of the old password**, whereas decrypting PBE data may be **impossible** without a pre-designed recovery key or backup.

### 9.3. Passwords do not replace KMS/HSM for high-entropy machine keys

Machine keys such as KEKs, DEKs, and signing keys should be generated and governed via appropriate cryptographic sources. If an application already has a CSPRNG and KMS/HSM, **never force operators to enter a password and run a KDF to create AES keys** under the misconception it makes keys "stronger." For high-entropy secrets, HKDF or another approved KDF is suited for deriving keys; memory-hard password KDFs solve **low-entropy secret inputs**.

KMS/HSM can protect peppers or perform key wrapping, yet **not every KMS/HSM exposes Argon2id**. Many architectures run password KDFs inside resource-bounded authentication services while reserving KMS/HSM for secrets and keys in other roles.

## 10. Lifecycle management, rotation, and auditing

Memory hardness is a property of the algorithm and parameters; real-world safety also requires managing **passwords, salts, peppers, policy versions, and related encryption keys**.

| Lifecycle stage | Password hash / password KDF | Pepper / related keys |
| --- | --- | --- |
| **Creation** | CSPRNG creates salt, choose policy Argon2id and `m/t/p` | Create pepper/KEK secrets via secure mechanism if design requires. |
| **Registration** | Store PHC string or metadata/alg/version/salt/tag | Store secret in KMS/HSM/secrets manager, isolate permissions. |
| **Authorization** | Only auth service may check/update hashes | Only authorized identities access pepper or invoke APIs. |
| **Usage** | Verify via library, cap concurrency, rate limit | Audit usage permissions and sensitive operations. |
| **Upgrade** | Rehash on login or require reset per migration policy | Pepper may require multi-versioning/approved transition flows. |
| **Incident response** | On DB hash leak: assess offline cracking risk, harden accounts, reset as needed | On pepper/KEK leak: additionally address secret scope and affected data. |
| **Retention/destruction** | Delete hashes per account lifecycle and data rules | Destroy secrets once no dependent verifiers/data remain; verify restores. |

### 10.1. Password hash "rotation" differs from KEK rotation

With a **KEK** in KMS, organizations can proactively generate new key material, switch new encrypt/wrap calls, and rewrap DEKs on schedule.

With **password hashes**, the system **does not know plaintext passwords**; thus it cannot simply raise `t` and "rotate" every stored record to a new algorithm equivalently without the input. The standard mechanism is **rehashing when users authenticate successfully** or using a protected **password reset flow**.

Some designs add a post-processing pepper/HMAC layer allowing rotation of **a keyed wrapper** without knowing passwords, yet doing so **does not** increase the password KDF's memory cost or migrate to Argon2id. Keep clear which layer was actually upgraded.

### 10.2. Responding to a leaked password hash database

If attackers obtain the list of hashes, salts, and parameters:

1. Assess current algorithms/params, account count, and any other exposed data.
2. Identify accounts on legacy/weak hashes or likely guessed; define reset and session-revocation rules.
3. Strengthen online defenses: credential-stuffing monitoring, MFA/passkeys, anomaly detection.
4. Upgrade KDF policy and migrate on successful authentication; handle dormant accounts.
5. If pepper exists, verify whether it leaked with the database; handle and rotate per runbook.
6. Issue incident notifications per obligations and policies; preserve logs and forensic evidence.
7. Audit apps, backups, CI, and IAM to locate the unauthorized DB access vector.

Simply raising `Argon2id m=32768` to `m=65536` in config **does not strengthen hashes already copied earlier**. Attackers keep cracking the stolen hashes offline; account governance and migration must account for prior exposure.

### 10.3. Auditing and access control

Logs and metrics can record:

- Algorithm and **policy version** used when creating or rehashing entries.
- Percentage of accounts still on legacy configs; migration progress.
- Verification counts, p50/p95/p99 latency, RAM usage, queue depth, and rate-limit rejections.
- Permission changes on the hash table, export/backup events, pepper/KMS access.
- Anomalous login events and investigations at appropriate metadata granularity per account/issuer.

**Never log plaintext passwords, peppers, key material, raw KDF inputs, or full PHC strings unnecessarily.** Even though password hashes are not plaintext, leaking hashes into telemetry expands the offline attack surface.

## 11. Common mistakes

| Mistake | Why it is dangerous | Mitigation |
| --- | --- | --- |
| Using `SHA-256(password)` as password verifier | Fast computation favors offline cracking | Use approved password hashing/KDF such as Argon2id. |
| Increasing PBKDF2 rounds and calling it memory-hard | PBKDF2 scales CPU primarily without equivalent RAM cost | Understand mechanism limits; use compliant standards when forced. |
| Allocating lots of RAM that the algorithm never actually depends on | Does not raise true attacker cost | Use properly analyzed memory-hard algorithms. |
| Letting every request launch unbounded Argon2id | Exhausts RAM/CPU, causes DoS | Rate limits, concurrency caps, queues, input bounds, and param caps. |
| Reading `m=65536` as 65,536 bytes | Misconfigures memory by over a thousand-fold | Check exact API units (**KiB**). |
| Blindly multiplying `p` times `m` for per-hash RAM | Misestimates resource usage | Understand parameter definitions and benchmark the real library. |
| Using a fixed system-wide salt | Aids precomputed/shared guessing across records | Generate a unique random salt per hash. |
| Treating salt as a secret | Unnecessary assumption; hiding salt never fixes weak passwords | Store salt with hash; protect DB via proper access controls. |
| Putting pepper in the same DB as hashes | Loses separation if DB leaks | Manage pepper separately with IAM/auditing/rotation. |
| Using `HKDF(password)` instead of a password KDF | Fails to make weak-password guessing costly | Use Argon2id/scrypt or suitable alternatives. |
| Expanding output tag from 32 to 64 bytes thinking it raises memory hardness | Not equivalent to raising `m/t` | Tune actual cost parameters. |
| Trusting arbitrary `m, t, p` from requests or hash strings | Attackers force excessive RAM allocation | Validate policy bounds/allowlists before running verify. |
| Sharing one derived key for password verification and AES | Conflates roles; widens compromise impact | Separate keys/outputs per purpose with domain separation. |
| Changing passwords without considering DEKs wrapped under old keys | Can break data decryption | Design unwrap/rewrap/recovery before making changes. |
| Assuming config upgrades protect previously stolen hashes | Leaked hashes remain vulnerable offline | Rehash/reset and manage incident risk by exposure scope. |
| Assuming memory-hard means GPU/ASIC-immune | Complacency around weak passwords or threat models | Pair with password policies, MFA, rate limits, and monitoring. |

## 12. Case study: Java login service under heavy load

Suppose service `identity-prod` runs in a container with 2 GiB RAM. The team wants Argon2id with `m=65536 KiB`, `t=3`, `p=1`, and unique salts per user. Each verification requires roughly **64 MiB** of algorithm memory alone, excluding everything else.

During peak hours, the service sees many concurrent login requests. If 30 Argon2id evaluations run simultaneously, **nominal** working memory nears:

\[
30 \times 64\ \text{MiB} = 1920\ \text{MiB}
\]

This approaches 2 GiB before JVM heap and native overhead, risking OOM or container runtime termination. Arbitrarily slashing parameters would lower offline cracking resistance; the engineering team must address **load architecture**.

### 12.1. Remediation strategy

1. **Cap concurrency:** allow only a bounded number of concurrent Argon2id runs based on measured RAM budgets, queueing excess briefly or shedding load cleanly.
2. **Throttle requests:** apply multi-signal rate limiting and bot/credential-stuffing defenses; never let attackers trigger unbounded costly hashing.
3. **Isolate resources:** consider dedicated identity workers and size instance counts for real load.
4. **Production-like benchmarks:** monitor RSS/native RAM, CPU, p95/p99 latency, queue depth, and timeout rates.
5. **Configuration governance:** tag records with `password-kdf-policy-v2` and approved settings; never quietly alter stored hash metadata.
6. **Gradual upgrades:** safely verify legacy hashes and rehash under the new policy; handle race conditions cleanly on write.
7. **Chaos/incident testing:** simulate login bursts, DB leaks, pepper/KMS outages (if used), and backup restores.

### 12.2. Lesson from the scenario

A system succeeds when it **achieves approved offline cracking resistance** while **meeting real-world latency and availability**. A cryptographically sound memory-hard config that repeatedly OOMs the service is not good security engineering.

## 13. Required test matrix

| Test group | Scenario | Expected outcome |
| --- | --- | --- |
| **Valid password** | Password matches record's salt/params/tag | Verification succeeds. |
| **Wrong password** | Input differs by one character | Verification fails. |
| **Unique salt** | Two accounts with same password but different salts | Hashes/tags differ with overwhelming probability. |
| **Invalid params** | Record declares unsupported version/algorithm | Rejected safely; never falls back to weak hashing. |
| **Param bounds** | Hash metadata carries huge `m` or invalid `t` | Blocked before memory allocation. |
| **Format** | Malformed PHC string, corrupted salt/tag | Rejected safely with error metadata logged. |
| **Concurrency** | Many concurrent requests inside RAM-capped container | No OOM; queueing/rate limiting holds. |
| **P95/P99** | Load test at expected login volume | Meets approved SLOs. |
| **Version migration** | Account with legacy policy hash and valid password | Verified under legacy params then rehashed to current policy. |
| **Concurrent rehash** | Two logins trigger hash upgrade simultaneously | No lost updates; optimistic/conditional write protection. |
| **Pepper rotation** | Hash referencing old pepper version | Transition/recovery flow tested, never fails open. |
| **No secret logs** | Verify failures, exceptions, or tracing enabled | No passwords, peppers, or secret inputs leaked. |
| **Unicode** | Passwords with Vietnamese diacritics, emojis, combining chars | Consistent encoding/normalization tested end to end. |
| **Account recovery** | Forgotten password when data uses password-derived key | Does not falsely assume verifier reset decrypts legacy DEKs. |
| **Offline breach** | Hash DB copied | Risk assessment, notifications, and reset/rehash workflows ready. |

## 14. Checklist before deploying memory-hard KDFs

Verify each question:

- **Threat model:** is the system protecting password verifiers against offline attacks or deriving data encryption keys? Have weak passwords, credential stuffing, and DB breaches been evaluated?
- **Algorithm:** is Argon2id/scrypt or a mandated alternative approved? Are exact version and library vetted?
- **Parameters:** were `m, t, p` or equivalents chosen from standards and benchmarks rather than copied blindly?
- **Salt:** randomly generated via CSPRNG and unique per hash/record?
- **Secret handling:** is pepper (if used) stored outside DB with IAM/KMS, auditing, and rotation/recovery plans?
- **Resource safety:** did you budget RAM for concurrent logins, cap worker pools/queues, enforce rate limits, and cap parameters?
- **Persistence:** are algorithm, version, salt, output, and parameters saved in a long-term compatible format?
- **Migration:** can legacy hashes verify and rehash cleanly, with a plan for dormant accounts?
- **Separation:** are password verifiers, password-derived encryption keys, KEKs/DEKs, and signing keys kept distinct?
- **Recovery:** if passwords are forgotten, pepper is lost, or KMS is unavailable, is there a recovery plan without unexpected data loss?
- **Monitoring:** are latency, RSS/native memory, verification errors, queues, rate limits, legacy hash ratios, and DB/pepper access tracked?
- **Testing:** did you test wrong passwords, distinct salts, bad formats, malicious params, burst traffic, migrations, Unicode, and DB breach drills?

**Takeaway:** **Memory hardness** forces attackers to pay **substantial memory cost per guess**, hindering scalable offline password attacks. It must be paired with **unique salts, appropriate algorithms and parameters, resource controls, secret protection, layered authentication, and lifecycle upgrades**. In key management systems, keep password KDFs strictly separate from HKDF for high-entropy secrets, DEKs/KEKs in envelope encryption, and private signing keys—each carries its own rules for generation, storage, usage, rotation, revocation, and auditing.
