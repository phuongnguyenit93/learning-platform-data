# Work factor – Computational cost in KDFs and password protection

**Work factor** (cost factor or cost parameter) describes the amount of resources an algorithm must consume to **derive a key from a password** or **compute/verify a password hash**. Depending on the algorithm, cost may be tuned via **iteration count, computation time, memory usage, and parallelism**. A higher work factor typically makes each password guess more expensive, while also consuming more CPU/RAM on the system serving legitimate users.

This is a foundational concept of the **KDFs and Passwords** chapter in the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module. Properly managing work factors reduces offline password-guessing risk and supports key lifecycle design across **generation, provisioning, storage, usage, rotation, revocation, and destruction**. It ties directly into symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing—especially when passwords protect keying material.

> **Key point:** There is no single optimal work factor for every system. It must be costly enough to slow attackers without making legitimate logins sluggish or exhausting system resources under load. Measure empirically on deployment infrastructure and review periodically.

## 1. Why is a work factor necessary?

Human-chosen passwords usually have far lower entropy than randomly generated cryptographic keys. When login records leak, attackers can perform **offline password guessing**: testing vast numbers of candidate passwords locally without sending requests to the server.

Compare two ways of storing passwords:

- **Fast general-purpose hashing**, such as `SHA-256(password)`, lets specialized CPUs/GPUs test enormous numbers of candidates. SHA-256 is an excellent cryptographic hash for appropriate tasks, yet **is not a safe way to store passwords directly**.
- **Cost-tunable password hashing / password-based KDFs**, such as Argon2id, scrypt, bcrypt, or PBKDF2, make every candidate password check consume substantially more work.

~~~mermaid
flowchart TD
    A["Leaked password record"] --> G["Attacker picks candidate password"]
    G --> FAST["Fast hash: low cost per attempt"]
    G --> SLOW["Password KDF: configured CPU and/or RAM cost"]
    FAST --> F["Can test far more candidates within same budget"]
    SLOW --> L["Fewer guesses within same budget"]
    L --> NEXT["Still requires strong passwords and other controls"]
~~~

**Work factors do not turn weak passwords into unbreakable secrets.** If a user picks a password from an extremely common list, attackers can still guess it. Pair work factors with weak/breached-password checks, credential storage protections, MFA where appropriate, and session governance.

### 1.1. Distinguishing offline and online attacks

| Model | What does the attacker do? | How does work factor help? | Additional controls |
| --- | --- | --- | --- |
| **Offline** | Has salt, parameters, and hash from the DB; tests candidates elsewhere. | Forces every guess to spend CPU/RAM; increases guessing cost. | Strong passwords, unique salts, pepper where fit, storage protection. |
| **Online** | Sends repeated login requests through the live API. | Makes each verification costlier, yet **also increases server load**. | Rate limiting, abuse prevention, MFA, monitoring, policy-based lockouts. |
| **Key or pepper leak** | Captures an auxiliary secret used in authentication. | Work factor remains a defensive layer, though it cannot offset losing the secret. | KMS/HSM, separation of duties, key rotation, and incident response. |

Never conflate **rate limiting** with **work factor**: rate limiting only throttles calls to the service you control; it cannot stop offline guessing against stolen copies of stored data.

## 2. Which parameters make up the work factor?

Different algorithm families express cost in different ways.

| Algorithm | Core parameters | Resource scaled | Notes |
| --- | --- | --- | --- |
| **Argon2id** | **m** (memory cost), **t** (time cost), **p** (parallelism) | Memory and compute time; `p` governs parallel lanes/threads per library. | Memory-hard design; typically a strong choice for new password hashing where supported. |
| **scrypt** | **N** (CPU/memory cost), **r** (block size), **p** (parallelization) | CPU, memory, and parallel work. | `N` has implementation constraints, typically a power of 2; tune N, r, and p together. |
| **bcrypt** | **cost** or log rounds | Operations scale roughly as **2^cost**. | Note typical **72-byte** input limits in many bcrypt implementations; never silently truncate passwords. |
| **PBKDF2-HMAC-SHA-256** | **iteration count** | Primarily scales CPU work by loop iterations. | Useful under compatibility or policy/provider constraints; lacks Argon2id/scrypt memory-hardness. |

**You cannot compare numbers across algorithm families directly.** For example, Argon2id `t=3` is not equivalent to bcrypt `cost=12` or PBKDF2 `300,000` iterations. Compare execution time, RAM footprint, defensive properties, and attacker cost on relevant hardware.

### 2.1. Time cost and memory cost

**Time cost** increases computational work. Raising iterations on a CPU-bound KDF slows guessing speed on identical hardware—yet also requires more server CPU per login check.

**Memory cost** requires substantial RAM per computation. The **memory-hard** property of Argon2id and scrypt is intended to make massively parallel candidate evaluation on specialized hardware more expensive. Actual resistance still depends on the algorithm, parameters, and attacker hardware.

Illustrative example: if an Argon2id profile uses roughly **64 MiB per verification**, 20 concurrent checks may demand around **1,280 MiB (1.25 GiB)** for KDF working memory alone, before counting JVM, database, and other services. That is why **concurrency limits**, not just single-request latency, matter.

**Parallelism** is not simply "higher is safer." Argon2id's `p` sets the lane count, while actual threading depends on the implementation. Raising `p` can utilize multiple cores for a single hash, yet also increases resource contention across hundreds of concurrent logins.

### 2.2. Understanding bcrypt cost accurately

In many bcrypt implementations, raising cost from 10 to 11 roughly doubles processing rounds; from 10 to 12 roughly quadruples work under similar conditions. However, **absolute wall-clock time** still depends on CPU, library, and system load.

Traditional bcrypt limits password inputs by **bytes**, commonly 72 bytes. A password with multi-byte Unicode characters can hit that byte limit sooner than expected. Applications need a clear library and input-handling policy; never silently truncate passwords. Never tack on an ad-hoc pre-hash before bcrypt without a verified format and migration design.

### 2.3. Why does PBKDF2 still have a place?

PBKDF2 iterates a **PRF**, typically HMAC, to derive output from password and salt. Systems facing specific compliance standards or interoperability constraints may rely on PBKDF2 with an approved provider.

While raising iterations resists guessing far better than fast hashes, PBKDF2 **is not designed to be memory-hard**. For new systems, evaluate Argon2id if supported; when constrained by libraries, hardware, or regulations, tune PBKDF2 realistically and plan future upgrades.

## 3. How do salt, pepper, and work factor differ?

These three mechanisms reinforce password protection while addressing distinct risks:

| Component | What is it? | Kept secret? | Effect |
| --- | --- | --- | --- |
| **Salt** | Unique random value per password/record. | **No.** Usually stored with password hash. | Ensures identical passwords give different outputs; blocks precomputed tables and cross-record work sharing. |
| **Work factor** | Time, memory, iteration, or parallelism parameters. | **No.** Must be stored to verify and upgrade. | Makes every candidate guess cost more resources. |
| **Pepper** | Additional secret used in a well-defined password protection scheme. | **Yes.** Must be stored separately from the hash database. | Adds an out-of-DB secret; hinders guessing when only the DB leaks. |

**Salt must be sufficiently random and independent** per record, generated via CSPRNG. Salt **does not need encryption**, and storing it alongside the password hash is standard. A system-wide constant salt eliminates much of the benefit.

**Pepper does not replace salt or work factor.** Pepper must be protected in a secrets store or KMS/HSM with access control and auditing. When pepper leaks or needs rotation, updating it is complex because systems normally **cannot reverse existing password hashes back into raw passwords**. You need a strategy to rehash on next login or reset unmigrated accounts.

Never glue `password + pepper` together via ad-hoc string concatenation and assume it is secure. Use a structured pepper design, such as an evaluated **HMAC step at the proper stage**, alongside pepper key ID/version management.

## 4. What data must be stored for verification and upgrades?

A password hash record must hold enough information for the verifier to know **which algorithm and work factor were used**.

For Argon2id, many libraries use a **PHC string** encoding, illustrated structurally as:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<base64-salt>$<base64-hash>
~~~

Meaning:

- **argon2id:** algorithm identifier.
- **v=19:** Argon2 algorithm version in standard representation.
- **m=65536:** memory cost (KiB), equal to 64 MiB in this example.
- **t=3:** time cost.
- **p=1:** parallelism.
- **salt/hash:** binary values encoded per library convention.

**This illustrates how parameters are persisted, not a mandatory minimum security threshold for every system.** Appropriate settings come from benchmarking and up-to-date policies. Never use placeholder strings as real user records.

With bcrypt, stored strings typically carry variant/version and cost; with PBKDF2, systems must store **PRF, iterations, salt, and output length** with the hash. Never store a bare digest column that hides the algorithm and parameters, as later upgrades become unsafe or impossible.

### 4.1. Protecting record-supplied metadata

Hash records come from a database, yet **must never trigger unbounded resource allocation from unchecked parameters**. Verifiers should check:

- Whether the algorithm is on an approved allowlist.
- Whether version and parameters fall within supported bounds, safety caps, and resource budgets.
- Whether salt/hash lengths match format and policy expectations.
- Whether the record belongs to the target account/tenant; DB access must be authorized.
- Whether reading a legacy record triggers a valid upgrade path rather than silently lowering difficulty for new records.

For example, if a tampered record specifies Argon2id with an enormous memory cost, the verifier must never blindly allocate that RAM. Parser and resource bounds are part of DoS defense.

## 5. Tuning work factors on the deployment environment

Never pick a work factor purely from an article online and apply it uniformly to all workloads. **Measure and iterate** on representative infrastructure covering CPU, memory, container limits, JDK/provider, scaling behavior, and realistic traffic.

Recommended process:

1. **Define threat model and UX targets:** user count, login peaks, p95/p99 verification latency, allocated RAM/CPU, and security requirements.
2. **Select approved algorithms:** favor password hashing suited to libraries and policy, such as Argon2id; document rationale if choosing scrypt, bcrypt, or PBKDF2.
3. **Measure a single verification across configurations:** record runtime, peak memory, CPU usage, and GC/runtime impact.
4. **Measure under concurrent load:** simulate realistic login bursts alongside normal app traffic. Watch total RAM closely when Argon2id/scrypt run concurrently.
5. **Enforce resource bounds:** bounded concurrency, policy-driven queues/timeouts, rate limiting, and monitoring. Avoid accidentally enabling DoS via login floods.
6. **Pick a configuration with headroom:** reserve capacity for traffic spikes, failover, weakest hardware nodes, and background tasks.
7. **Persist policy version in records:** record algorithm and work factor so future logins can verify and upgrade cleanly.
8. **Review periodically:** re-benchmark and adjust as CPUs, libraries, attack speeds, or traffic profiles evolve.

### 5.1. Example tuning table

The numbers below **strictly illustrate how to record benchmark runs**; they do not represent a specific CPU or production recommendation:

| Test configuration | Single verification time (illustrative) | KDF memory (illustrative) | Observations |
| --- | ---: | ---: | --- |
| Argon2id: m=32 MiB, t=2, p=1 | 45 ms | ~32 MiB | May leave budget headroom under light load. |
| Argon2id: m=64 MiB, t=3, p=1 | 120 ms | ~64 MiB | Must check RAM under concurrent requests. |
| Argon2id: m=128 MiB, t=3, p=1 | 220 ms | ~128 MiB | Per-request memory cost rises noticeably. |
| PBKDF2-HMAC-SHA-256: 300,000 rounds | 100 ms | Much lower | Lacks Argon2id's memory-hardness. |

For instance, if one login takes ~120 ms and the node must handle hundreds of concurrent checks, total CPU/RAM demand can exceed single-node capacity. Never treat **1 / 0.12 s ≈ 8 checks/sec** as absolute system capacity—threads, CPU cores, memory bandwidth, schedulers, and competing requests all shape throughput.

**Measuring under realistic load is mandatory before finalizing operational parameters.**

## 6. Java 17 example: PBKDF2-HMAC-SHA-256 work factor

Java 17 provides **SecretKeyFactory** and **PBEKeySpec** for PBKDF2 via the Java Cryptography Architecture (JCA). This example illustrates **persisting iterations + salt + derived hash**, verifying by re-deriving, and comparing bytes.

> **Demo scope:** PBKDF2 demonstrates work factors using built-in JDK APIs. Using Argon2id in Java 17 typically requires a compatible external library/provider and separate security review. `300_000` iterations below is **illustrative only** and must be tuned to your infrastructure and policy before real deployment.

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

public class PasswordWorkFactorDemo {
    private static final String ALGORITHM = "PBKDF2WithHmacSHA256";
    private static final int ITERATIONS = 300_000;  // Example; must benchmark
    private static final int KEY_BITS = 256;
    private static final int SALT_BYTES = 16;
    private static final SecureRandom RNG = new SecureRandom();

    record PasswordRecord(String algorithm, int iterations,
                          byte[] salt, byte[] derivedHash) {}

    private static byte[] derive(char[] password, byte[] salt, int iterations)
            throws GeneralSecurityException {
        PBEKeySpec spec = new PBEKeySpec(password, salt, iterations, KEY_BITS);
        try {
            return SecretKeyFactory.getInstance(ALGORITHM)
                    .generateSecret(spec).getEncoded();
        } finally {
            spec.clearPassword();
        }
    }

    static PasswordRecord register(char[] password)
            throws GeneralSecurityException {
        byte[] salt = new byte[SALT_BYTES];
        RNG.nextBytes(salt); // Fresh salt per record.
        byte[] hash = derive(password, salt, ITERATIONS);
        return new PasswordRecord(ALGORITHM, ITERATIONS, salt, hash);
    }

    static boolean verify(char[] candidate, PasswordRecord record)
            throws GeneralSecurityException {
        // Bound format and work factor before processing.
        if (record == null || !ALGORITHM.equals(record.algorithm())
                || record.iterations() < 100_000
                || record.iterations() > 1_000_000
                || record.salt() == null || record.salt().length != SALT_BYTES
                || record.derivedHash() == null
                || record.derivedHash().length != KEY_BITS / 8) {
            return false;
        }

        byte[] candidateHash = derive(
                candidate, record.salt(), record.iterations());
        try {
            return MessageDigest.isEqual(candidateHash, record.derivedHash());
        } finally {
            Arrays.fill(candidateHash, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        // Dummy passwords for lesson; never hard-code in real apps.
        char[] password = "DemoOnly-LongPassphrase-123!".toCharArray();
        char[] wrongPassword = "WrongPassphrase!".toCharArray();
        try {
            PasswordRecord record = register(password);

            System.out.println("Work factor: " + record.iterations());
            System.out.println("Correct password: "
                    + verify(password, record));     // true
            System.out.println("Wrong password: "
                    + verify(wrongPassword, record)); // false
        } finally {
            Arrays.fill(password, '\0');
            Arrays.fill(wrongPassword, '\0');
        }
    }
}
~~~

Explanation:

- **SecureRandom** generates a random salt; storing salt alongside the derived hash is normal.
- **iterations** sets the PBKDF2 round count, which is the record's work factor. Store it for verification and policy comparisons.
- **PBEKeySpec** accepts the password as a `char[]`; call `clearPassword()` to clear its internal copy.
- **MessageDigest.isEqual** compares bytes, preferable to a custom loop stopping at the first mismatch. Validate length and metadata beforehand as shown.
- **Arrays.fill** clears only the specified arrays. Java Strings and other copies of passwords or derived keys may persist in the JVM; in production, minimize secret retention and avoid sensitive logs or dumps.
- **PasswordRecord** is an in-memory demo type; real persistence needs versioned formats, proper byte encoding, parser limits, tenant/identity binding, and an upgrade path.
- **The snippet does not implement pepper**, rate limiting, MFA, account handling, sessions, abuse controls, or algorithm migration. Never deploy it verbatim as a production auth system.

### 6.1. When Argon2id is needed in Java

Java 17 does not guarantee native Argon2id in standard providers. When using an Argon2id library, decouple policy in the API design:

~~~text
policy = {
    algorithm: "Argon2id",
    memoryKiB: 65536,
    timeCost: 3,
    parallelism: 1
}

registration:
    salt = secureRandomBytes()
    encodedHash = argon2id.hash(password, salt, policy)
    store(encodedHash)  // Includes algorithm, version, and parameters.

verification:
    record = readPasswordRecord(accountId)
    validateSupportedAlgorithmAndParameterBounds(record)
    valid = argon2id.verify(record, candidatePassword)
    if valid and parametersAreOutdated(record):
        newHash = argon2id.hash(candidatePassword, freshSalt(), currentPolicy)
        updatePasswordRecordAtomically(accountId, record.version, newHash)
~~~

This is **library-independent pseudocode**, not real Java APIs; substitute a vetted library using parameters and formats per its documentation. **Rehashing** must handle concurrent password changes so newer updates are never overwritten.

## 7. Safely upgrading work factors and migrating algorithms

Work factors are not set once forever. As hardware improves or policies evolve, you may need higher iterations, higher memory cost, or a switch from a legacy algorithm to a modern one.

### 7.1. Rehashing upon successful login

This is the standard approach:

1. Fetch the hash record along with its stored algorithm and work factor.
2. Validate format and parameter bounds; verify the password using the **exact configuration of the stored record**.
3. If valid, compare against the **current password-hash policy**.
4. If the stored configuration is outdated, generate a **fresh salt** and rehash the **newly verified password** under the new algorithm/parameters.
5. Update the record using **compare-and-swap / version checking** to prevent overwriting concurrent password changes.
6. Audit the policy upgrade (never log passwords, imagined "secret salts," or secrets) and continue normal login.

You cannot simply bump `iterations` in the database from 100,000 to 300,000 and keep the existing hash: outputs will **no longer match**. You need the original password at login or a dedicated password-change flow to re-derive from scratch.

### 7.2. Users who have not logged in for a long time

If a legacy account never completes a new login, the system has no plaintext password to rehash. You can either force a password reset when the account eventually returns, or allow legacy verifiers during a bounded, monitored transition window.

**Never keep weak legacy algorithms indefinitely just to avoid inconveniencing users.** At the same time, never overwrite records with unverifiable values that lock everyone out without a recovery path.

### 7.3. Rotating pepper and algorithms has distinct consequences

- **Increasing work factor:** rehash upon valid password entry using new parameters.
- **Changing algorithm:** support multi-version verifiers during migration, then retire legacy support on schedule.
- **Rotating pepper:** requires a dedicated workflow because secret pepper cannot be swapped via ordinary metadata edits. If retaining multiple pepper versions, control acceptance windows, key IDs, and access to old secrets.
- **On suspected DB/pepper compromise:** assess scope, revoke sessions, force password resets where appropriate, tighten permissions, and monitor anomalies; rehashing alone does not undo passwords already guessed or reused elsewhere.

## 8. Work factors in multi-node and multi-tenant systems

Applications serve multiple identity types: interactive users, administrators, internal services, API clients, and multiple tenants. Do not force human-password mechanisms onto every identity type:

- **Interactive users:** salted password hashing with work factor, plus risk-based rate limiting and MFA.
- **Internal services:** favor workload identities, asymmetric keys, certificates, short-lived tokens, or high-entropy random secrets; avoid slow password KDFs when no human password exists.
- **High-entropy random API keys:** require tailored lookup-friendly storage and revocation models; do not treat them identically to user-chosen passwords.
- **AES-encrypted data:** use randomly generated symmetric keys managed with DEKs/KEKs, never reusing password hashes as AES keys.

If each Argon2id login uses ~64 MiB, **100 concurrent checks** create massive RAM demand on a single node. Prevent DoS with concurrency caps on KDF jobs, bounded queues with timeouts, rate limits, and load-tested autoscaling. Never let queues grow unbounded and stall requests indefinitely.

In multi-tenant environments, store approved versioned policies rather than letting tenants pass arbitrary work factors in request inputs. Never let untrusted requests directly specify server memory cost, iterations, or thread counts.

## 9. How password KDFs differ from HKDF and session key derivation

**Password-based KDFs** deliberately spend resources to offset a password's low predictability. **HKDF** extracts and expands keying material from an already suitable input secret, such as an ECDH secret, using **salt and info** to bind context. HKDF **is not designed to slow down weak-password guessing** like Argon2id/scrypt/PBKDF2.

| Input source | Purpose | Design-appropriate mechanism |
| --- | --- | --- |
| **User password** | Store info to verify login. | Dedicated password hashing with salt and work factor. |
| **Password / passphrase to unlock a vault** | Derive data-protection key with password-bounded risk. | Appropriate password-based KDF with salt, work factor, and authenticated encryption. |
| **ECDH / X25519 handshake secret** | Produce session keys for symmetric encryption. | Protocol-standard KDF, usually HKDF or equivalent. |
| **System random root key** | Derive purpose-specific child keys. | Standard KDF with domain separation and access control. |

Never store a **password verifier** and use those exact hash bytes as an application DEK. If one password must serve both authentication and unlocking data, design **independent derivation paths**, domain separation, and clear recovery/password-change flows. When a password is forgotten, data encrypted solely under keys derived from that password may be unrecoverable if no valid recovery path exists.

### 9.1. Connection to envelope encryption

In **envelope encryption**, a **DEK** is typically generated randomly to encrypt data via AES-GCM, then wrapped by a **KEK** managed in KMS/HSM. A password KDF's work factor **does not replace** DEK wrapping.

In a passphrase-protected vault, a password-based KDF may produce a key protecting the DEK under a dedicated protocol. Evaluate offline password guessing, salt/work-factor storage, parameter upgrades, and **re-encryption or rewrapping** upon passphrase changes. Never conflate the password layer's work factor with the KMS KEK's lifecycle and access permissions.

## 10. Lifecycle, authorization, and auditing

In cryptographic key management, work factors cannot be separated from the secret lifecycle:

| Stage | Activities for password KDF / related keys | Risks |
| --- | --- | --- |
| **Generation** | Pick benchmarked algorithm and work factor; generate CSPRNG salt; if using pepper, create secret via trusted source. | Parameters too low, repeated salts, or weak secrets. |
| **Provisioning** | Attach algorithm ID, policy version, parameters, account/tenant, and record access rights. | Wrong policy applied or unauthorized hash access. |
| **Storage** | Store hash, salt, and work factor with ACLs; protect pepper separately in KMS/HSM/secret store if used. | DB leak or combined DB + pepper leak eases cracking. |
| **Usage** | Verifier bounds parameters before running, caps concurrency, compares safely, and verifies account state. | CPU/RAM DoS, timing leaks, mismatched record acceptance. |
| **Rotation/upgrade** | Raise work factor or change algorithm via rehash on login, tracking versions. | Legacy hashes linger too long or migration locks out accounts. |
| **Revocation** | Revoke sessions/tokens, reset passwords, or disable auth methods on incident detection. | Attackers retain access using compromised credentials. |
| **Destruction** | Delete records/secrets/copies per retention, retire old peppers and derived keys if applicable. | Sensitive remnants in backups or breaking decryption of dependent data. |

**KMS/HSM** can protect peppers or keys in supported authentication flows, yet permissions to call HMAC or unwrap secrets must remain tightly restricted. Never assume every KMS natively supports Argon2id or stores password hashes as a managed service.

A sound audit trail should record **policy version, algorithm type, hash upgrades, config changes, verification counts, and resource errors**, alongside actor identity and outcomes where appropriate. **Never log plaintext passwords, pepper values, secret keys, or complete credential records.** Latency/CPU/RAM metrics should be aggregated without creating user-data leakage channels.

## 11. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing `SHA-256(password)` without a password KDF | Offline attacks test candidates extremely rapidly. | Use suitable Argon2id/scrypt/bcrypt/PBKDF2 with tuned work factors. |
| One fixed salt shared across all accounts | Identical passwords correlate easily; weakens precomputation defense. | Generate unique random salts per record. |
| Keeping pepper right next to password hashes in DB | Loses secret separation if DB leaks. | Isolate pepper in dedicated store with ACL/KMS/HSM and rotation policy. |
| Low work factor to keep logins fast | Offline guessing cost is lower than necessary. | Benchmark to raise work safely within resource budgets. |
| Excessive work factor ignoring peak traffic | Slow logins, RAM/CPU exhaustion, DoS exposure. | Cap concurrency, measure p95/p99, maintain headroom. |
| Letting clients supply Argon2 `m/t/p` | Can force excessive RAM/CPU allocation. | Validate algorithm/params and enforce server-side policy. |
| Directly equating bcrypt cost with PBKDF2 iterations | Misconfigured parameters due to incomparable scales. | Compare benchmarks and algorithm properties. |
| Unaware of bcrypt input byte limits | Long passwords may be truncated or interpreted unexpectedly. | Check library behavior and define byte/encoding policy. |
| Editing only the `iterations` column in DB | Legacy hashes fail subsequent verifications. | Rehash valid passwords and persist new salt/hash. |
| Failed rehash overwriting the existing record | Users lose login capability. | Atomic updates, version checks, and clean rollback handling. |
| Using plain HKDF to hash weak passwords | Lacks anti-offline-guessing work factor of password KDFs. | Use algorithms built specifically for password hashing. |
| Using password hashes as long-term AES keys | Conflates purposes; complicates password changes and recovery. | Separate verifiers from DEKs/KEKs and use dedicated derivation designs. |
| Raising parameters while ignoring password leaks | Already-known passwords can still be replayed elsewhere. | Incident response, password resets, session revocation, account protection. |

## 12. Self-check questions

1. How does a work factor differ from **salt** and **pepper**?
2. Why is raw SHA-256 unsuitable for storing user passwords?
3. What resources do Argon2id's **m, t, p** parameters represent?
4. Raising bcrypt cost from 11 to 12 tends to change computational work by roughly how much?
5. Why might a KDF configuration that feels fast for one user fail dangerously at peak traffic?
6. Is PBKDF2 memory-hard like Argon2id or scrypt?
7. To raise iterations on legacy PBKDF2 records, can you just update the metadata column?
8. Why must work factors loaded from the database be bounds-checked before running verification?
9. When rotating pepper, why do many systems wait for users to log in again or require password resets?
10. Can a password work factor replace rate limiting or MFA?
11. Why shouldn't a single password hash serve both login verification and data encryption?
12. If a system uses Argon2id with high memory cost, how do you stop 100 concurrent logins from exhausting RAM?

**Takeaway:** A work factor turns **every password guess** into time- and/or memory-intensive work, slowing offline cracking within a given attack budget. Real-world protection requires **an appropriate password KDF, unique salts, infrastructure-benchmarked work factors, login resource controls, versioned records, rehash flows, and monitoring**. When peppers or derived encryption keys are involved, combine **KMS/HSM, authorization, auditing, and full key lifecycle management** to prevent leaks or data loss.
