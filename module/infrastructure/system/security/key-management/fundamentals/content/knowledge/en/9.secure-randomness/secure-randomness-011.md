# Do Not Use Math.random for Security

> **Chapter:** Secure randomness  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. The Problem: "Random" Is Not Necessarily "Secure"

When writing Java, a developer may use `Math.random()` to pick an arbitrary element, generate a random color, or simulate a dice roll. However, **never use `Math.random()` to generate values whose security relies on an attacker being unable to predict them**.

Problematic example:

~~~java
// DO NOT USE FOR SECURITY:
int otp = (int) (Math.random() * 1_000_000);
String resetCode = Long.toHexString((long) (Math.random() * Long.MAX_VALUE));
~~~

Both snippets produce values that appear to change on every run, yet `Math.random()` **carries no security contract of a cryptographic random number generator (CSPRNG)**. If the generator's output or internal state is predicted in a given scenario, the generated values may no longer remain secret.

**Core rule:** 

- Use **`java.security.SecureRandom`** or **appropriate cryptographic key generation APIs** such as `KeyGenerator` and `KeyPairGenerator` to create secrets.
- Use **`Math.random()`**, `java.util.Random`, and `ThreadLocalRandom` for simulations, non-sensitive random allocation, and tasks **that do not require unpredictability**.
- Never confuse **unpredictability**, **non-repetition**, and **protocol validity**: each property has its own requirements.

This lesson places that rule in the context of key management: **key generation, storage, usage, rotation, revocation, destruction, KMS/HSM, envelope encryption, IAM, and auditing**. A poorly generated key can nullify every downstream protective layer.

## 2. What Does `Math.random()` Produce?

In Java, `Math.random()` returns a non-negative pseudorandom `double` **strictly less than 1.0**. It is handy for logic like:

~~~java
double x = Math.random();             // 0.0 <= x < 1.0
int dice = 1 + (int) (Math.random() * 6); // Dice simulation
~~~

A **PRNG (pseudorandom number generator)** produces output from internal state via deterministic rules. Many PRNGs suit simulations well yet are not designed to resist an adversary observing outputs, guessing inputs, or trying to recover state.

A **CSPRNG (cryptographically secure PRNG)** is a PRNG designed so that, under assumptions about the algorithm, seed, state, and runtime environment, an adversary has no feasible way to predict ungenerated outputs.

| Property | `Math.random()` | Properly configured `SecureRandom` |
| --- | --- | --- |
| API objective | Convenient pseudorandom numbers | Random material for cryptography |
| Direct result | `double` in `[0, 1)` | Bytes, integers, or values from a cryptographic provider |
| Unpredictability guarantee by security contract | **No** | **Has cryptographic security goal**, depending on algorithm/provider/entropy |
| Use for secret keys, bearer tokens, reset tokens | **No** | Yes, with proper size and lifecycle |
| Use for simulated dice, non-sensitive UI | Yes | Possible, though unnecessary |
| Absolute guarantee of never repeating values | **No** | **Also no**; uniqueness must be engineered separately |

The key point is **absence of cryptographic guarantees**, not "every single call to `Math.random()` is instantaneously exploitable." Exploitability depends on the implementation and how the system uses outputs; nevertheless, an API that does not commit to unpredictability **fails secret-design requirements**.

### 2.1. Why "Adding More Digits" Does Not Help

~~~java
// INSECURE: concatenating multiple Math.random() calls does not
// turn a non-cryptographic generator into a CSPRNG.
String candidate = Math.random() + "-" + Math.random()
        + "-" + System.currentTimeMillis();
~~~

Adding timestamps, PIDs, usernames, IP addresses, or concatenating multiple outputs **does not inject trustworthy secret entropy**. If those components are public or guessable, an attacker can shrink the search space. A 64-character string **does not inherently hold 256 bits of entropy**.

**Entropy** is the degree of uncertainty of the secret source. Representational length, Base64, hex, or hash functions **cannot manufacture entropy from already weak inputs**. For instance, hashing `SHA-256(Math.random() + timestamp)` yields a 256-bit output, yet 256 cannot be claimed as the secret's security strength.

## 3. What Can Happen When Using `Math.random()` for Security?

### 3.1. Predictable Tokens or Password Reset Codes

A password reset token is a **bearer secret**: anyone holding it can perform a sensitive action within the token's permission and time limits. If the token is predictable, an attacker can guess a victim's token without compromising their inbox or knowing their password.

~~~mermaid
flowchart TD
    A[Application creates reset token] --> B{Randomness source}
    B -->|Math.random / Random| C[No unpredictability guarantee]
    B -->|Suitable SecureRandom| D[Unpredictable token of adequate length]
    C --> E[Risk of attacker predicting or guessing value]
    D --> F[TTL, one-time use, account binding, rate limit]
    E --> G[Account takeover risk]
    F --> H[Reduces account takeover risk]
~~~

Even unpredictable tokens require **expiration, narrow scope, single-use semantics, owner verification, and transport protection**. A CSPRNG solves unpredictability only; it does not add authorization or replay protection.

### 3.2. Low-Entropy Encryption Keys

If an application fills 32 bytes of an "AES-256 key" using a predictable PRNG or timestamp:

- The **256-bit** byte array length does not prove the key has **256 bits of entropy**.
- An attacker can search a vastly smaller candidate key space if they know the generation method or seed.
- Data is still encrypted via valid AES-GCM math, yet **the source key's secrecy is weak**.

Storing that weak key in a secure vault afterward cannot fix its creation. **Generate a sufficiently strong key from the start**, then provision, store, use, rotate, and destroy it.

### 3.3. Short OTP Codes and Guessing Risk

A 6-digit OTP has exactly **1,000,000 possibilities**, roughly **19.93 bits** if uniformly distributed. Even when generated by a CSPRNG, such a code **cannot substitute for a 256-bit secret**.

Common bugs include using an unsuitable random source **and** forgetting attempt limits. Short codes demand tight TTLs, attempt caps, rate limiting, account/action binding, and consumed-state tracking.

### 3.4. State Replay and Environment Cloning Risks

In virtualized setups, containers, or snapshot restores, cloning random state or counters can lead to value reuse across instances. With non-cryptographic PRNGs, predictability makes the flaw even worse.

Do not view running across multiple nodes or appending `nodeId` as a universal fix for secrets. **Randomness, nonce-range allocation, state recovery, and key lifecycle** must be engineered cohesively.

## 4. Choosing Java APIs by Purpose

| Purpose | Suggested API | Reason |
| --- | --- | --- |
| Probability simulations, non-real-asset games, demo data | `Math.random()`, `Random` | No unpredictable secret needed |
| Picking test items or non-sensitive work distribution | `ThreadLocalRandom` | High-throughput logic; carries no cryptographic guarantees |
| Generating 32-byte bearer or reset tokens | `SecureRandom.nextBytes()` | Requires unpredictable tokens |
| Random 6-digit OTP code | `SecureRandom.nextInt(bound)` | Avoids non-crypto PRNGs; pair with attempt limits |
| Generating AES-256 DEK | `KeyGenerator("AES")` with suitable random source, or KMS API | Proper key length and type |
| Generating RSA/EC/Ed25519 key pairs | `KeyPairGenerator` or KMS/HSM | Algorithm compliance and key policies |
| Generating salt for Argon2id/PBKDF2 | `SecureRandom.nextBytes()` or hashing library | Distinct salt per verifier; needs no secrecy |
| AES-GCM / ChaCha20-Poly1305 nonces | Protocol/library nonce mechanism; compliant random or counter | **Per-key uniqueness** is the decisive condition |
| UUID v4 identifiers | `UUID.randomUUID()` | Structured random ID; never treat directly as a 256-bit secret |

**`java.util.Random` and `ThreadLocalRandom` are unsuitable for creating secrets.** Java's `UUID.randomUUID()` uses a cryptographic random source for UUID version 4, yet UUID v4 holds **122 random bits** because fixed bits encode version/variant. It is not an API for generating AES-256 keys or secret tokens requiring 256 bits of entropy.

## 5. Using `SecureRandom` in Java 17

`java.security.SecureRandom` abstracts a cryptographic random generator supplied by a security provider. On an updated, properly configured JDK/OS, `new SecureRandom()` is a standard starting point. Never seed manually from the system clock:

~~~java
import java.security.SecureRandom;

public final class SecureRandomBasics {
    private static final SecureRandom RNG = new SecureRandom();

    public static byte[] randomBytes(int length) {
        if (length < 1 || length > 4096) {
            throw new IllegalArgumentException("Unsupported length");
        }
        byte[] bytes = new byte[length];
        RNG.nextBytes(bytes);
        return bytes;
    }
}
~~~

**There is no single "one SecureRandom algorithm" across every Java runtime.** Providers, entropy sources, initialization, reseeding, and performance depend on the JDK, OS, and security configuration. If an environment mandates FIPS or specific policies, evaluate **approved providers/algorithms** and test operationally.

### 5.1. `getInstanceStrong()` Is Not the Default Choice for Every Request

`SecureRandom.getInstanceStrong()` pulls an implementation from the runtime's strong-algorithms list. Depending on OS/provider, initialization or output generation can incur **latency or entropy-source blocking**. It is not automatically superior in every scenario and should not be called per request without benchmarking.

Without specialized requirements, using `SecureRandom` under an approved JDK configuration is typically more sensible. **Never fall back to `Math.random()` when `SecureRandom` fails**, as that converts an infrastructure fault into a secret-generation vulnerability. Fail closed or handle errors per design.

### 5.2. Do Not Try to "Boost Entropy" with Custom Seeds

~~~java
// DO NOT use as a security source:
// rng.setSeed(System.currentTimeMillis());
// byte[] seed = (hostname + processId).getBytes(UTF_8);
// SecureRandom rng = new SecureRandom(seed);
~~~

`setSeed` may supplement state depending on provider; it **cannot replace a trusted entropy source**. Supplying seeds from timestamps/PIDs/hostnames does not prove higher security and can cause mistakes around seed quality and portability. Never use fixed-seed tricks in production to make outputs "easier to debug."

For tests needing repeatable outputs, build **test doubles or fixed data sources inside test code**, kept strictly separate from production secret-generation paths.

## 6. Java 17 Example: Tokens, OTPs, Salts, and AES Keys

The snippet below illustrates **four different needs** sharing a cryptographic randomness source. Each has distinct usage and management rules.

~~~java
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import java.util.Locale;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public final class SecurityRandomDemo {
    private static final SecureRandom RNG = new SecureRandom();

    private SecurityRandomDemo() {}

    // 32-byte bearer token = up to 256 bits of entropy,
    // given suitable RNG entropy and policy.
    public static String newBearerToken() {
        byte[] raw = new byte[32];
        RNG.nextBytes(raw);
        try {
            return Base64.getUrlEncoder()
                    .withoutPadding()
                    .encodeToString(raw);
        } finally {
            Arrays.fill(raw, (byte) 0);
        }
    }

    // Random OTP: 6 digits, NOT a 256-bit secret.
    public static String newOtp6() {
        int value = RNG.nextInt(1_000_000);
        return String.format(Locale.ROOT, "%06d", value);
    }

    // Salt needs no secrecy, yet should be independent per verifier.
    public static byte[] newPasswordSalt() {
        byte[] salt = new byte[16];
        RNG.nextBytes(salt);
        return salt;
    }

    // Prefer KeyGenerator for AES keys.
    public static SecretKey newAes256Key() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    public static void main(String[] args) throws Exception {
        String bearer = newBearerToken();
        String otp = newOtp6();
        byte[] salt = newPasswordSalt();
        SecretKey aesKey = newAes256Key();

        // Demo prints metadata only, NEVER print secret values.
        System.out.println("Bearer token characters: " + bearer.length());
        System.out.println("OTP digits: " + otp.length());
        System.out.println("Salt bytes: " + salt.length);
        System.out.println("AES key algorithm: " + aesKey.getAlgorithm());
        Arrays.fill(salt, (byte) 0);
        // Protect AES key/tokens across lifecycle; never write to logs.
    }
}
~~~

This snippet is illustrative. In production:

1. **Tokens:** display the plaintext value to the authorized recipient only when needed; store a **hash of the high-entropy token** rather than the raw token, alongside revocation state, TTL, tenant, and scope.
2. **OTPs:** store state/binding to the account or transaction; enforce attempt limits, TTL, and single-use semantics. `nextInt(bound)` avoids modulo mapping bias when using the right API.
3. **Salts:** store alongside the verifier generated by Argon2id/PBKDF2. A salt **is not a password and does not require a KMS** just for secrecy.
4. **AES keys:** protect with keystore/KMS/HSM or envelope encryption; avoid keeping raw keys in source code, configs, DBs, logs, or crash dumps.
5. **Memory:** `Arrays.fill` clears only specific byte arrays held by code. It does not guarantee every secret copy in the JVM vanishes immediately; `String` internals also cannot be reliably wiped.

### How Are Tokens Stored?

A token generated from 32 CSPRNG bytes can be stored as a **SHA-256 hash of the token** for lookup instead of storing the raw token, because the token has high entropy. When checking hashed tokens, enforce consistent byte encoding, secure comparison per policy, and verification of account, permissions, and expiration.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

public final class TokenDigest {
    private TokenDigest() {}

    public static byte[] sha256OfOpaqueToken(String token)
            throws Exception {
        return MessageDigest.getInstance("SHA-256")
                .digest(token.getBytes(StandardCharsets.US_ASCII));
    }
}
~~~

**Do not apply the same "fast SHA-256 is enough" logic to human-chosen passwords.** Passwords have low entropy and require **Argon2id, scrypt, bcrypt, or PBKDF2** with salts and policy-compliant cost parameters. A CSPRNG-generated 256-bit opaque token and a user password are **two completely different classes of secrets**.

## 7. How Does `Math.random()` Fail in Common Scenarios?

### 7.1. Session Tokens and Reset Tokens

~~~java
// INSECURE: authentication data relies on Math.random.
String resetToken = Long.toString((long) (Math.random() * Long.MAX_VALUE));

// USE INSTEAD: generated from SecureRandom with at least the required length.
String secureResetToken = SecurityRandomDemo.newBearerToken();
~~~

After generating a secure token, the system must still **bind the token to the exact account and action**, transmit over TLS, keep out of logs, enforce expiration, consume once, and defend against online guessing.

### 7.2. Initial Passwords for Users

Do not create default passwords by concatenating `Math.random()`, birthdates, usernames, and customer IDs. Better is an **activation/password-setup flow via a short-lived cryptographic random token**, forcing users to pick a password and storing a properly hashed password verifier.

If an initial secret truly must be issued, use a CSPRNG and secure handoff policies; **never issue the same static password to multiple users** or write passwords into admin logs.

### 7.3. API Keys and HMAC Signing Secrets

HMAC secret keys must consist of bytes with entropy matching the algorithm and policy. Never concatenate time with `Math.random()` and use that string as an `HmacSHA256` key. Protect API secrets in a secret store/KMS/HSM where feasible, restrict access only to required signers/verifiers, and maintain a rotation plan.

### 7.4. AEAD Nonces/IVs

For **AES-GCM** and **IETF ChaCha20-Poly1305**, the pivotal failure is **re-encrypting under the same `(key, nonce)` pair**, not merely whether the nonce is "unguessable enough."

A nonce can be **public and predictable** if the algorithm/protocol permits it and the system **guarantees per-key non-collision**. Generating nonces with `SecureRandom` is a random strategy, not absolute uniqueness proof. Never use `Math.random()` as a nonce allocator; equally, do not think switching to `SecureRandom` alone solves every nonce requirement.

### 7.5. Salts for PBKDF2/Argon2id

Salts **need no secrecy**; the goal is independence and typically randomness **per verifier**. Generating salts with `SecureRandom` or library APIs avoids repeated or weakly structured values. However, **a random salt does not replace a suitably expensive password hashing algorithm**. `SHA-256(password + salt)` remains far too fast to store login verifiers directly.

## 8. Unpredictability vs. Uniqueness and Entropy

Three terms are frequently conflated:

| Concept | Goal | Examples |
| --- | --- | --- |
| **Unpredictability** | Adversary cannot feasibly guess secrets before issuance | Bearer tokens, private keys, HMAC keys |
| **Uniqueness** | Never reuse a value within the defined scope | AEAD nonces per key; transaction IDs |
| **Entropy** | True uncertainty of the secret generation source | Seeds/DRBGs for keys and tokens |

A counter can be **unique yet predictable**; suitable for nonces where permitted by protocol, yet **unsuitable for bearer tokens**. A CSPRNG sequence can be **unpredictable yet carry collision odds**; suitable for secrets given strong length and policies, yet **not an automatic guarantee against nonce repetition** at huge scale.

### 8.1. Random Nonce Collision Probability

Assuming 96-bit nonces are generated independently and uniformly and `q` encryptions occur **under the same key**, the probability of at least one collision is approximately, when small:

\[
P(\text{collision}) \approx \frac{q(q-1)}{2^{97}}.
\]

Collision odds grow roughly with **the square of key usage count**. Therefore, security requirements must combine **a nonce strategy, per-key message limits, cryptoperiods, and rotation**, rather than merely verifying an RNG is named `SecureRandom`.

### 8.2. Counters or Namespaces in Distributed Systems

One strategy partitions nonces using a **unique namespace per node** plus a **non-repeating counter**. Requirements:

- Allocate non-overlapping namespaces under the same key.
- Prevent counter resets across restarts, failovers, rollbacks, or snapshot restores.
- Never copy **the same key + the same counter/namespace** across multiple workers.
- Guard against counter overflow and rotate keys per policy.
- Ensure nonce layout matches the cipher mode and library in use.

In TLS/SSH/IPsec, let **standard protocol libraries** manage nonces and sequence numbers; never invent custom nonce formulas outside specifications.

## 9. SecureRandom, DRBGs, Providers, and Deployment Environments

### 9.1. SecureRandom Is an API, Not Magic

A **DRBG (Deterministic Random Bit Generator)** uses an algorithm and internal state initialized from entropy to emit unpredictable bytes. `SecureRandom` can be backed by different providers with distinct seeding and reseeding mechanics.

~~~mermaid
flowchart TD
    OS[OS entropy source / trusted hardware] --> RNG[Provider CSPRNG / DRBG]
    RNG --> K[KeyGenerator / KeyPairGenerator]
    RNG --> T[Bearer token / OTP]
    RNG --> S[Salt / random nonce]
    K --> Lifecycle[Key lifecycle: usage, rotation, revocation, destruction]
    T --> Lifecycle
    S --> Lifecycle
    IAM[IAM / KMS-HSM policy] --> Lifecycle
    Audit[Auditing] --> Lifecycle
~~~

Achieving expected protection requires updated JDK/OS, trusted providers, quality entropy sources, and operational handling when the RNG is unready. If FIPS policies apply, verify **the actual cryptographic module and operating mode**, not just Java method names.

### 9.2. Snapshots, Forks, Containers, and Autoscaling

In some environments, cloning state before a CSPRNG reseeds can risk duplicate or correlated outputs depending on provider and platform. The risk sharpens when **keys and nonce counters** are cloned too.

Do not use timestamps to "differentiate" clones. Use OS/JDK versions with proper entropy handling, follow provider guidance, enforce reseeding/recovery workflows when required, and **partition nonce spaces or rotate keys** in risky recovery scenarios.

### 9.3. Testing Randomness

Statistically seeing uniformly distributed values **does not prove a CSPRNG is secure**. A PRNG can pass several statistical tests yet still allow state prediction. For secrets, rely on **evaluated algorithms/providers, entropy sources, policies, and integration testing**.

Do not write tests asserting `SecureRandom` produces strictly distinct values across 100 calls as proof of security; that is not an API guarantee. Instead, test **lengths, formats, error-handling paths, key/nonce policies, permissions, and recovery**.

## 10. Connections to KMS/HSM and the Key Lifecycle

In enterprise systems, **KMS/HSM** is commonly where high-sensitivity keys are generated or protected. Java applications do not always need to create every DEK or private key directly:

~~~mermaid
sequenceDiagram
    participant App as Java Application
    participant KMS as KMS / HSM
    participant DB as Data Store
    App->>KMS: Request DEK generation/protection per IAM policy
    KMS-->>App: Authorized DEK material + wrapped DEK
    App->>App: AEAD encrypt data with compliant nonce
    App->>DB: Store ciphertext + nonce/tag + wrapped DEK
    DB-->>App: Return encrypted payload on read
    App->>KMS: Unwrap DEK per permissions
    KMS-->>App: DEK if policy allows
    App->>App: Verify AEAD tag and decrypt
~~~

The diagram depicts **a typical envelope encryption architecture**, not a universal API contract across all KMS vendors. Some services generate DEKs and return temporary plaintext DEKs, while others require cryptographic operations inside HSM boundaries; algorithm and key-export support also vary.

| Stage | SecureRandom / Java | KMS/HSM / policy |
| --- | --- | --- |
| **Generation** | `KeyGenerator`/`KeyPairGenerator` with CSPRNG or service calls | Generate inside secure boundary when policy requires |
| **Provisioning** | Deliver keys via compliant protocol/SDK | IAM per workload, tenant, and purpose |
| **Storage** | Minimize raw keys in RAM/logs/configs | Protect KEKs/private keys, backups, and export rights |
| **Usage** | Proper Cipher/Signature/HMAC, nonces, and AAD | `Encrypt`, `Decrypt`, `Sign` permissions, auditing |
| **Rotation** | Update key ID/version and nonce scope | Cryptoperiod policy, rewrap/re-encrypt as needed |
| **Revocation/destruction** | Halt key/token usage, clear caches/sessions | Revoke permissions and destroy per retention/backup policy |
| **Auditing** | Event ID, version, verdict; never log secrets | Track key usage and policy modifications |

An AES key properly generated via `SecureRandom` **can still leak** if an application hardcodes it in configs, prints it in traces, or grants overly broad `Decrypt` permissions. Conversely, an HSM/KMS **cannot cure a weak key created with `Math.random()`**. Protection requires both strong randomness **and** full key lifecycle governance.

## 11. Practical Scenario: Password Reset Service

A platform with millions of users sends password-reset emails. The engineering team uncovers legacy code using:

~~~java
// Bad pattern for illustration; never keep in production.
String resetToken = Long.toString((long) (Math.random() * Long.MAX_VALUE));
~~~

**Improvement plan:**

1. Switch to random tokens built from **32 bytes of `SecureRandom`** encoded in Base64url.
2. Generate a fresh token **per request**, bound to `accountId`, purpose `RESET_PASSWORD`, expiration time, and request identifier.
3. Deliver tokens only to verified recovery channels; avoid leaking whether an account exists in public responses.
4. Store **digests of high-entropy tokens** and metadata, restricting read access on the token table. Never log raw tokens into logs, analytics, or uncontrolled URL histories.
5. When a user submits a token, check digest, purpose, account, TTL, **unused** state, attempt limits, and security policies; mark consumed atomically to eliminate race conditions.
6. Let the user set a new password, store an **Argon2id/PBKDF2/bcrypt/scrypt verifier** per policy with a unique salt, and consider revoking older login sessions.
7. Monitor reset request counts, outcomes, and anomalies; protect logs and email infrastructure from abuse.

**If older tokens could be predicted**, fixing the new generator alone is insufficient: check whether any older tokens remain valid, consider invalidating legacy tokens, and investigate suspicious resets. This is a **secret-lifecycle incident**, not a simple random-number formatting bug.

### Why Is "SHA-256 on Math.random()" Not a Patch?

Hashing adds no entropy. If the input state set is guessable, an attacker can simply hash the same candidates to test. **The real patch is replacing the secret source with a CSPRNG** and auditing length, verification flow, permissions, and lifetime.

## 12. Common Mistakes

| Mistake | Risk | Proper fix |
| --- | --- | --- |
| Using `Math.random()` for reset tokens / API secrets | No unpredictability guarantee | `SecureRandom.nextBytes()` with proper length and TTL/scope |
| Concatenating timestamp, PID, username then SHA-256 hashing | Creates no real entropy from predictable data | Use trusted entropy via CSPRNG |
| Using `Random` for AES-256 keys | Key bytes are long yet lack unpredictability | Suitable `KeyGenerator` / KMS / HSM |
| Assuming `SecureRandom` always outputs unique values | Nonces/tokens still carry collision odds | Design per-key uniqueness and check collisions when needed |
| Reusing AES-GCM nonces under the same key | Can break confidentiality and authenticity | Nonce allocator, per-key limits, rotation |
| Sharing one salt across all passwords | Loses verifier separation, eases precomputed tables | Distinct random salt per verifier |
| Using 6-digit OTPs with no attempt limit | Trivial online brute force | TTL, rate limits, single-use, transaction binding |
| Seeing a long Base64 string and assuming 256 bits of entropy | Confusing encoding length with security | Base entropy strictly on source and generated byte count |
| Falling back from `SecureRandom` to `Math.random` on error | Hard-to-spot security bypass | Fail closed and handle provider errors |
| Calling `getInstanceStrong()` per request unmeasured | May increase latency or block on entropy | Choose RNG per benchmarked provider and policy |
| Fixed seed in production to reproduce a bug | Produces repeated/predictable secrets | Deterministic fake RNG in test environments only |
| Cloning VMs with identical key + counter nonce | Nodes reuse the exact same `(key, nonce)` | Partition namespaces, reseed/rotate when needed, test restores |
| Logging keys, reset tokens, or plaintext | Secrets leak despite strong RNG | Minimal metadata logging, control traces/dumps |
| KMS generates strong keys while IAM grants broad `Decrypt` | Unauthorized callers still decrypt | Least privilege, separation of duties, auditing |

## 13. Checklist for Java and Security Engineers

- [ ] Have all **key, token, salt, nonce, and OTP** generation sites been audited to remove `Math.random()`, `Random`, and `ThreadLocalRandom` from secret paths?
- [ ] Are `SecureRandom`/`KeyGenerator`/`KeyPairGenerator` or KMS/HSM APIs used with proper algorithms?
- [ ] Do providers/JDK/OS maintain proper entropy, reseeding, and patching policies for the environment?
- [ ] Are timestamps, PIDs, hostnames, and fixed seeds excluded as secret sources?
- [ ] Do bearer tokens enforce adequate entropy, scoping, TTL, one-time semantics where needed, and revocation?
- [ ] Do short OTPs enforce attempt limits, expiration, account binding, and anti-replay?
- [ ] Do passwords use dedicated password-hashing algorithms with per-record salts, never raw SHA-256?
- [ ] Does AES-GCM/ChaCha20-Poly1305 enforce **zero duplicate `(key, nonce)` pairs** across all nodes/instances?
- [ ] For random nonces, have collision bounds and per-key invocation limits been evaluated?
- [ ] For counter nonces, have restarts, autoscaling, failovers, and snapshot rollbacks been tested?
- [ ] Are raw keys, tokens, passwords, peppers, DEKs, and plaintext kept out of logs, configs, and traces?
- [ ] Does KMS/HSM enforce workload/purpose least privilege, audit sensitive operations, and govern rotation/retention/destruction?
- [ ] Does encrypted data carry key ID/version metadata supporting rewrap/re-encrypt and recovery across rotations?
- [ ] Is there fail-closed handling when CSPRNG/providers malfunction, **never downgrading to a weak RNG**?
- [ ] Do tests verify format, length, error handling, and permissions rather than mistaking statistical randomness checks for sufficiency?

## 14. Self-Check Questions

**1. Why can `Math.random()` not be used for key generation even though it yields different numbers each time?**  
Because distinct values do not mean **unpredictable to an adversary**. The API offers no CSPRNG security guarantees.

**2. Does hashing `Math.random()` output with SHA-256 turn it into a secure 256-bit token?**  
No. Hashing creates no fresh entropy from predictable sources; digest length does not determine secret strength.

**3. Does `SecureRandom` always guarantee nonces never collide?**  
No. Random nonces carry collision probability. AES-GCM/ChaCha20-Poly1305 require per-key uniqueness rules.

**4. Why can a CSPRNG-generated 6-digit OTP not replace a 256-bit bearer token?**  
Because it has only one million possibilities (~20 bits). It needs TTL, attempt caps, and single-use controls; bearer tokens can carry vastly higher entropy.

**5. Is a PBKDF2 salt a secret that must be kept in an HSM?**  
No. Salts are normally stored alongside verifiers. Peppers, if used, are separate secrets needing isolated management.

**6. Is `SecureRandom.getInstanceStrong()` always the fastest and best choice?**  
No. It depends on the strong-algorithms list, provider, and entropy source; it may incur overhead or block, so evaluate on target environments.

**7. If KMS stores the key, is it fine to generate the key via `Math.random()` and import it into KMS?**  
No. KMS cannot restore missing entropy to an imported weak key. Generate keys safely via JDK/provider or let KMS/HSM generate them per policy.

**8. If older weakly generated reset tokens are still valid, is fixing only the new generator enough?**  
No. Evaluate and potentially revoke older tokens, audit logs/anomalies, and run incident response procedures.

## Takeaways

**Never use `Math.random()` for security because the API does not guarantee outputs are unpredictable to an attacker.** To create keys, session secrets, reset tokens, API keys, salts, or other cryptographic values in Java, use **properly configured `SecureRandom`/key-generation APIs or KMS/HSM**, never manually concatenated timestamps hashed afterward. Yet a CSPRNG **does not automatically solve nonce uniqueness, replay protection, authorization, storage, or revocation**. A complete design pairs strong randomness with **purpose-matched AEAD/KDFs, key lifecycles, envelope encryption, IAM, cryptoperiods, rotation, auditing, and incident response plans**.
