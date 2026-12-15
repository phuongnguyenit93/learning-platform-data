# One-Way Functions: One-Wayness in Hash Functions and Password KDFs

A **one-way function** is a function whose **output can be computed feasibly from its input**, whereas inferring a matching input solely from the output is expected to be **computationally hard** under a defined model. This is a foundational concept in cryptography, but its limits must be understood accurately when applied to passwords.

For example, from a password string and a hash configuration, a server computes a value used for verification. On login, the server recomputes or verifies against the password the user just entered. It never needs to reverse a hash string to recover the original password. However, **hard to invert does not mean impossible to guess**: if a user chooses a common password, an attacker can try candidates, compute the corresponding hashes, and find a match.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, this distinction explains why we need **dedicated password hashing** to defend against offline guessing, beyond the general principle of one-way functions. Secure password storage and verification depend on unique salts, tuned computational costs, upgradeable formats, and login-flow protection. This lesson sits in the **Hash Functions and KDFs** chapter and focuses on the security meaning of *one-way* before selecting Argon2id, bcrypt, scrypt, or PBKDF2.

## 1. From Ordinary Functions to One-Way Functions

Consider a function f taking input x and returning y:

~~~text
               Forward computation
       x  ------------------------------>  y = f(x)

               Finding x given y
       ?  <------------------------------  y
                     Inversion problem
~~~

Forward computation only requires running algorithm f. The inversion problem asks to find **an** input x such that f(x) = y, where there may be vast numbers of candidates to check.

In cryptography, a one-way function family is typically described by two conditions:

1. **Efficiently computable:** there exists an algorithm that computes f(x) in feasible time relative to input size.
2. **Hard to invert on average:** for x sampled from the specified distribution and security parameter, a resource-bounded adversary cannot frequently find x' such that f(x') = f(x) given only f(x).

Here, **x' does not necessarily match x byte-for-byte**, because a function may map multiple inputs to the same output. The hardness-to-invert condition is stated with respect to an **input model and distribution**, not as a claim that no easily guessable input exists or that inversion is impossible in every case.

An arbitrary function that merely looks "complicated" is not automatically a cryptographically sound one-way function. For example, squaring an integer is easy to compute, yet under standard representations checking square roots is also easy, making it unsuitable for protecting passwords. Cryptographic primitives are selected through design analysis, public research, and known attack bounds.

> **Key takeaway:** One-wayness is an assumption about the **computational difficulty of the inversion problem**, not a property proven merely because the output looks random.

## 2. Why a One-Way Hash Is Not Encryption

Both mechanisms can turn plaintext into unreadable data, but their goals and usage differ:

| Criterion | General Encryption | Cryptographic Hash | Password Hashing / Password KDF |
|---|---|---|---|
| Goal | Hide content while allowing a key holder to decrypt | Produce a fixed-length digest with algorithm-dependent security properties | Produce a derived value to verify passwords while making guessing resource-intensive |
| Additional inputs | Key, nonce/IV, and algorithm parameters | Typically only the input message | Salt, cost parameters; optionally a server secret by design |
| Can original content be recovered with a key? | **Yes**, with the correct key and decryption mechanism | **No** corresponding decryption operation | **No** corresponding decryption operation |
| Processing cost | Usually optimized for efficient encryption/decryption | Usually optimized for fast hashing | Intentionally requires substantial time, CPU, or memory |
| Suitable for storing user passwords? | Unsuitable as a primary mechanism | Fast hashes used directly are insufficient | **Suitable when using the right algorithm, salt, and parameters** |

For instance, AES-GCM is an authenticated encryption mechanism: anyone holding the right key can decrypt the ciphertext. SHA-256 is a cryptographic hash function: it produces a 256-bit digest from a message but offers no key or "decrypt digest" operation. Argon2id is a password derivation mechanism that deliberately makes each candidate check consume CPU and memory.

With a fixed-length hash output, the number of possible input strings exceeds the number of possible outputs, so **collisions** are mathematically unavoidable. A digest does not necessarily uniquely determine a single input. Yet that fact does not guarantee input secrecy either: if the input comes from a small set, an adversary can exhaust that small set.

A properly designed "forgot password" flow must **allow setting a new password** after verifying recovery authority. If an application can email back the current password in readable form, investigate whether the system is storing plaintext or decryptable ciphertext, violating the goal of password hashing.

## 3. Distinguishing Hash Security Properties

A cryptographic hash is typically discussed in terms of three distinct properties. They are related, yet **not synonymous**:

| Property | What Does the Adversary Know and Seek? | Intuition |
|---|---|---|
| **Preimage resistance** | Given y, find an x such that H(x) = y | Hard to infer a matching input from a digest |
| **Second-preimage resistance** | Given x, find x' distinct from x such that H(x') = H(x) | Hard to find another message matching a known message's digest |
| **Collision resistance** | Freely choose any two inputs x distinct from x' such that H(x) = H(x') | Hard to find *any pair* of messages with identical digests |

For an ideal n-bit hash with suitably diverse inputs, finding a preimage or second preimage typically takes on the order of 2^n trials, while finding **any** collision typically takes around 2^(n/2) trials due to the *birthday bound*. This is an idealized model, **not an absolute guarantee for every algorithm, message length, and usage context**.

Example with SHA-256:

~~~text
Digest output:                        256 bits
Ideal preimage work:                  approx. 2^256
Ideal collision-finding work:         approx. 2^128
~~~

Yet if the actual input is a six-digit PIN, an adversary has at most **1,000,000 candidates** to test, regardless of the 256-bit digest length. Never interpret "SHA-256 has 256-bit preimage security" as "a six-digit PIN hashed with SHA-256 has 256 bits of guessing resistance."

**Implications for password verification:** if an adversary finds *any candidate accepted by the system*, that candidate can allow login. Thus, the practical concern is how many **high-probability passwords can be tested**, not merely how hard it is to find a collision between two arbitrary messages.

## 4. The Deceptively "Safe" Case: Direct SHA-256 on Passwords

Suppose a developer stores:

~~~text
stored = SHA256(UTF8(password))

login:
    candidate = SHA256(UTF8(submittedPassword))
    accept if candidate == stored
~~~

This design neither stores plaintext nor "decrypts" SHA-256. Still, it **fails password hashing requirements** because SHA-256 is built for speed. If the digest table is copied, an adversary can test huge batches of common passwords on their own hardware without touching the login API.

### Quantitative Example

A user has a PIN sampled uniformly from exactly six decimal digits. The choice space consists of:

~~~text
N = 10^6 = 1,000,000 possible PINs
Entropy of uniformly generated PIN = log2(N) ~ 19.93 bits
~~~

Knowing SHA-256(PIN), an attacker can hash sequentially through **at most one million** candidates to find a valid PIN under the six-digit format assumption. A 256-bit hash does not enlarge the PIN space. If users pick common PINs such as repeated digits or counting sequences, the adversary can find them even faster by ordering guesses appropriately.

This is why we must distinguish:

- **Inverting a hash in the general preimage problem:** finding a matching input from a digest without any "human password" assumption.
- **Password guessing via candidate testing:** enumerating passwords users are likely to pick, computing corresponding values, and comparing.

You do not need to "break SHA-256" to succeed at the second problem. One-wayness remains cryptographically meaningful, but **a weak password distribution can make guessing cheap**.

## 5. What Do Salts and Password KDFs Add?

### 5.1. Salt: Separating Hash Computations to Prevent Reuse

A **salt** is a unique random value generated for each password hash creation. The salt is usually stored publicly alongside the result, for example:

~~~text
account A:
  password = (not stored)
  salt     = random_salt_A
  hash     = PasswordKDF(password, random_salt_A, params)

account B:
  password = (not stored)
  salt     = random_salt_B
  hash     = PasswordKDF(password, random_salt_B, params)
~~~

Even if A and B use the same password, the derived outputs generally differ because their salts differ. An adversary cannot take a digest precomputed for one salt and directly match it across other salts. Salts help defeat precomputed lookup tables and work reuse across accounts.

A salt **is not a secret key**, adds no entropy to the original password, and does not stop an adversary from guessing against a specific hash once they know its salt. Never reuse a single static salt across the whole database, derive salts from usernames, or rely on predictable timestamps. Let a trusted password hashing API generate a sufficiently long random salt using a CSPRNG; a common choice is at least **16 bytes (128 bits)** where supported by the library and applicable standards.

Prepending a salt to SHA-256 with a homegrown formula like SHA256(salt || password) provides a salt, yet **does not solve SHA-256's excessive speed**. One-wayness plus a salt is still not enough for guessable passwords.

### 5.2. Password KDF: Raising the Cost per Guess

A **password-based key derivation function (password KDF)** takes a password and salt, applies a tunable-cost computation, and returns a derived result. For password storage, every candidate verification must pay that cost, making offline guessing more expensive:

~~~mermaid
flowchart LR
    A["User password"] --> D["Password KDF"]
    B["Unique random salt"] --> D
    C["Cost parameters"] --> D
    D --> E["Stored password hash"]
    E --> F["Verify candidate on login"]
~~~

A system can use an Argon2id library to emit a PHC-formatted string containing algorithm, version, parameters, salt, and derived result:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<hash_base64>
~~~

The line above is a **format template**, not a valid hash to put into a database. Illustrative parameters like m=65536 KiB, t=3, p=1 specify configured memory limits, pass counts, and parallelism. Do not copy these values as a universal standard for every system: benchmark on real hardware and load, and maintain a review/upgrade policy.

### 5.3. Choosing the Right KDF Family

| Tool | Key Design Trait | Suitable for Password Storage? |
|---|---|---|
| **Argon2id** | Tunable time, memory, and parallelism; resists multiple acceleration techniques | Typically preferred for new systems when supported by libraries/platforms |
| **scrypt** | Memory-intensive KDF with N/r/p cost parameters | Yes, when configured with appropriate resource bounds |
| **bcrypt** | Password hashing with tunable cost factor | Yes, especially for legacy systems; handle the **72-byte** input limit present in many implementations |
| **PBKDF2-HMAC** | Iterates an HMAC-based PRF many times; cost is mainly computational | Yes, especially under library constraints or specific compliance requirements |
| **Direct SHA-256/SHA-512** | Fast hash, fixed output | **Should not** be used directly to store passwords |
| **HKDF** | Derives keys from keying material with adequate entropy; does not intentionally slow password guessing | **Does not** replace a password KDF when the input is a human password |

The distinction between HKDF and PBKDF2 is crucial: both carry the name **KDF**, yet not every KDF is designed for low-entropy inputs subjected to bulk guessing. Password KDFs must impose suitable costs; KDFs deriving keys from strong secrets have a different engineering goal.

For bcrypt, some implementations **only process the first 72 bytes of input**. Unicode passwords can hit 72 bytes well before 72 characters. Never silently truncate passwords or add an ad-hoc pre-hash step before bcrypt without clear design and compatibility analysis.

### 5.4. Pepper vs. Salt

A **pepper** is a server-side secret, if an organization chooses to adopt one as an additional defense layer. A pepper must not be stored in the same hash table and must be managed through a secret management system with access controls, backup plans, and rotation procedures. Losing the pepper can break verification of existing accounts; leaking both the database and the pepper diminishes the benefit of this layer.

A pepper **does not turn a weak password into a strong one** and does not replace unique salts or a password KDF. Applying a pepper must follow a vetted cryptographic construction; do not invent ad-hoc cryptographic formulas in application code.

## 6. Illustrating Verification Without Reversing Hashes

The proper verification flow feeds the newly submitted password into the library's API alongside the stored hash string. The API parses the stored salt, version, and approved parameters to verify:

~~~mermaid
sequenceDiagram
    actor U as User
    participant App as Login server
    participant DB as Database
    participant KDF as Password hash library

    U->>App: Send password over TLS connection
    App->>DB: Look up stored hash by account
    DB-->>App: Hash string with salt and parameters
    App->>KDF: verify(submitted password, stored hash)
    KDF->>KDF: Apply KDF using parameters from valid hash
    KDF-->>App: True or false
    App-->>U: Proceed to MFA/login or deny
~~~

**There is no `decrypt(hash)` step.** The system checks the **user-supplied candidate** and produces a boolean decision. The pseudocode below uses neutral API names; in real deployments, select a vetted password hashing library:

~~~text
POLICY = {
    algorithm: "argon2id",
    memoryCost: "approved after benchmarking",
    timeCost: "approved after benchmarking",
    parallelism: "approved after benchmarking"
}

function setPassword(accountId, newPassword):
    enforcePasswordPolicy(newPassword)
    passwordBytes = encodeWithDocumentedUnicodePolicy(newPassword)
    encodedHash = passwordHasher.hash(passwordBytes, POLICY)
      # Library generates a fresh random salt for each hash.
    savePasswordHash(accountId, encodedHash)

function verifyLogin(accountId, submittedPassword):
    enforceRateLimits(accountId)
    account = loadAccount(accountId)
    passwordBytes = encodeWithDocumentedUnicodePolicy(submittedPassword)

    valid = passwordHasher.verify(
        account.passwordHash if account exists else approvedDummyHash,
        passwordBytes
    )

    if account does not exist or not valid:
        return genericAuthenticationFailure()

    if passwordHasher.needsRehash(account.passwordHash, POLICY):
        newHash = passwordHasher.hash(passwordBytes, POLICY)
        updateHashOnlyIfUnchanged(accountId, account.passwordHash, newHash)

    requireAccountChecksAndMFA(account)
    return issueAuthorizedSession()
~~~

In production implementations, malformed stored hashes must be handled **fail-closed**, without unhandled crashes or being tricked into running extreme parameters. Missing accounts can follow a verification path with an appropriately costed dummy hash to reduce timing discrepancies; still inspect the entire response to prevent account enumeration. Enforce input length limits and concurrency caps on KDF operations to avoid CPU/RAM abuse.

Never write your own byte-comparison logic on derived values if the library provides a verify API. Proper comparisons must avoid timing leaks on sensitive data; standard APIs typically handle this detail. Rate limiting, MFA, and monitoring protect the **online login flow**, while salts and KDF costs primarily reduce the effectiveness of **offline guessing after hashes are leaked**.

## 7. One-Wayness Depends on the Input Source and Adversary Model

Guessing difficulty stems not only from the algorithm, but also from the **password distribution**:

- **Passwords generated randomly with a CSPRNG:** if a user generates 16 independent, uniformly chosen characters from a 62-character alphabet, theoretical entropy is roughly 16 × log2(62) ≈ **95.3 bits**. An adversary faces a vast search space absent other information.
- **Human-chosen passwords:** patterns such as a familiar word + year + symbol are tested very early, even if the string mixes character classes.
- **Passwords leaked from other services:** adversaries can immediately try known passwords in *credential stuffing*; password hashing does not stop password reuse.
- **PINs or short codes:** have a tiny candidate space and are suitable only for protocols with strict attempt limits and appropriate controls; hashing does not add entropy to a code.

When an adversary holds only the hash and knows the algorithm, salt, and parameters, they can try:

~~~text
for candidate in guesses_ordered_by_likelihood:
    if PasswordKDF.verify(candidate, storedHash):
        report "candidate accepted by verifier"
        stop
~~~

This is a **risk analysis model** for offline guessing, not an implementation guide for login. The adversary does not decrypt the hash; they test high-probability candidates. Having a password KDF intentionally consume resources cuts down how many candidates an adversary can check within a given budget.

You can never declare a configuration "uncrackable" solely from hash length or server execution time. Guessing speed depends on hardware, target count, parallelization, and settings. For example, a hash taking 100 ms on a server **does not imply** each adversarial guess takes 100 ms on different hardware.

## 8. One-Wayness Does Not Protect Every Facet of Authentication

Even with well-hashed passwords, a system can still be compromised through other paths:

| Scenario | Why One-Wayness Alone Is Insufficient | Complementary Controls |
|---|---|---|
| Adversary tries many passwords via the API | Each attempt is evaluated by the server without needing a DB leak | Rate limiting, risk detection, MFA, generic error messages |
| Users reuse leaked passwords | Adversary may already possess plaintext from another system | Encourage unique passwords, check against breached passwords, enforce MFA |
| Application logs passwords | Database hashes do not protect plaintext written to logs | Redact sensitive data, manage logs, audit telemetry |
| Database holds legacy MD5/SHA-1 hashes | Fast hashes make offline guessing cheap | Controlled legacy hash verification and rehash on successful login |
| Forgot-password flow sends back plaintext | Violates the requirement not to store recoverable passwords | Use single-use, time-limited reset tokens and create a fresh hash |
| Server runs out of RAM during verification | Argon2id/scrypt can be abused to trigger excessive load | Benchmark, limit concurrency, enforce timeouts and monitoring |
| Both hashes and pepper are leaked | The extra secret no longer provides separation | Secret management, access control, incident response, forced password changes |

Specifically, **a password hash is not proof that a user has been authenticated**. The system must validate the correct password through the login flow, enforce MFA policies and account status checks, and issue a valid session only after all required steps succeed.

## 9. Hash Upgrades Still Respect One-Wayness

Because password hashes have no inverse operation, an application **cannot recover the original password** from a legacy record to convert bcrypt into Argon2id. The standard migration pattern is:

1. Read the legacy hash record and identify the allowed verification algorithm and parameters.
2. When the user supplies a password during login, verify it with the corresponding library.
3. **Only upon successful verification**, compute a new hash from the newly submitted password using current settings and a fresh salt.
4. Update conditionally to avoid overwriting a concurrent password change; handle sessions and security events per policy.
5. For accounts inactive for extended periods, establish a policy for legacy hashes or require a password reset when appropriate.

Do not "upgrade" by hashing the old hash string as if it were the original password. That approach complicates compatibility and versioning while **failing to protect** weak hashes already exposed in past leaks. Password change or reset flows must always hash the new password provided by the user.

Self-describing hashes carrying algorithm, salt, and cost allow systems to detect records needing upgrades. However, parameters parsed from stored data must be bounds-checked to prevent malformed or tampered records from overloading verification.

## 10. Case Studies and Self-Check Questions

### Scenario A: "There is no decryption API, so isn't it safe?"

A team stores SHA-256(password) and claims it is safe because SHA-256 has no decryption operation. During testing, passwords like "MatKhau2026!" produce unrecognizable hashes.

**Analysis:** The team confused the *general* inversion difficulty of SHA-256 with the guessability of user passwords. Adversaries can use dictionaries, character patterns, and breach datasets to compute SHA-256 for candidates. Use a dedicated password KDF with unique salts, block common/breached passwords, throttle online attempts, and apply risk-based MFA.

### Scenario B: "Does adding a 128-bit salt make the password 128 bits stronger?"

An account has a weak password, but its hash includes a 128-bit random salt. A developer claims total security is now at least 128 bits.

**Analysis:** Salts are public and known when hashes leak; they prevent easy reuse of precomputed work across salts, **not increase password entropy**. Knowing the salt, an attacker can still test candidates. Keep salts unique and raise KDF costs while encouraging unpredictable passwords.

### Scenario C: "Can legacy SHA-256 be converted to Argon2id without user involvement?"

A database contains SHA-256(password). A team plans to run Argon2id over each existing SHA-256 digest and delete the old column.

**Analysis:** The old hash is not the original password. Wrapping an old digest requires corresponding verification branches and does not guarantee safe migration if the design overlooks that nuance. If an adversary already stole the SHA-256 hashes prior to migration, that copy **receives no extra protection**. Verify the submitted password on valid login and compute Argon2id directly from it; dormant accounts need a reset policy.

### Scenario D: "Is the user as safe as the digest is long?"

An application uses a KDF to produce a 32-byte output from a six-digit PIN. An administrator assumes the PIN has 256-bit difficulty because the stored hash is 256 bits long.

**Analysis:** A six-digit PIN space has at most 1,000,000 values. A dedicated KDF makes each guess expensive, but does not turn 1,000,000 into 2^256 candidates. For PINs, prioritize online models with strict attempt limits and avoid using short PINs like long-term passwords exposed to offline guessing.

### Self-Check

1. Why is a function that is one-way for high-entropy inputs still insufficient against guessing human-chosen passwords?
2. How do **preimage resistance**, **second-preimage resistance**, and **collision resistance** differ?
3. What types of attacks do unique salts defend against? Why do salts not need to be kept secret?
4. Why can HKDF not replace Argon2id, scrypt, bcrypt, or PBKDF2 for password storage?
5. When changing password KDF settings, why can you not directly transform all legacy hashes into new hashes without user-supplied passwords?

## 11. Design Checklist

- [ ] Accurately state that a one-way function is **easy to compute and hard to invert under the stated model**, not absolutely "impossible to invert."
- [ ] Distinguish preimage, second-preimage, and collision resistance; never confuse digest length with password entropy.
- [ ] Analyze guessing budgets and the differences between random passwords, common passwords, and leaked passwords.
- [ ] Never use MD5, SHA-1, SHA-256, or other fast hashes directly as password storage mechanisms.
- [ ] Use Argon2id/scrypt/bcrypt/PBKDF2 appropriately, with unique salts, validated cost parameters, and trusted libraries.
- [ ] Verify with the library's verify API, handle errors safely, and never attempt to decrypt hashes.
- [ ] Enforce rate limiting, MFA, log protection, and CPU/RAM caps on the login flow.
- [ ] Support identifying algorithms/parameters in storage, rehashing after valid verification, and managing legacy hashes.
- [ ] Password reset flows must generate a new hash from a new password rather than sending or recovering old plaintext passwords.

**Conclusion:** One-way functions explain why a system can **verify a secret without storing a decryptable copy of it**. However, hash one-wayness does not by itself stop attackers from testing common passwords. To reduce offline guessing risk, password storage designs must combine a **cost-configured password KDF**, **unique salts**, and **unpredictable passwords**; to protect login flows, add online attempt controls, MFA, and safe hash-upgrade capabilities over time.
