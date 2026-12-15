# Salt Does Not Replace Work Factor

## 1. A Common Misconception When Storing Passwords

Suppose a service stores passwords using the formula:

```text
salt = 16 random bytes, generated uniquely per account
password_hash = SHA256(salt || password)
```

A developer remarks: "We already used a random salt. Even if the database leaks, attackers won't be able to guess passwords quickly."

**That remark is wrong.** Salt protects against identifying identical passwords and reusing certain precomputed results, yet **does not make SHA-256 a slow algorithm**. After obtaining a copy of the database, attackers usually read the salt too. They can test candidate passwords against the target account's salt and compare hashes using hardware they control.

In the **Salt** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, this lesson explains two separate responsibilities:

1. **Unique, random salt** makes it difficult for different records to share guessing work or expose password reuse.
2. **Work factor** (computational cost) makes each check of a candidate resource-intensive, helping reduce offline guessing speed.

To truly protect passwords, a system needs **both**, together with hard-to-guess passwords, strong authentication methods, and a secure login workflow.

## 2. Threat Model: The Attacker Already Has a Database Copy

Consider a `users` table containing `user_id`, `salt`, and `password_hash`. An attacker acquires all data via a public backup, compromised database account, or data-read vulnerability. In this situation, they can test passwords **offline** without calling the login API.

```mermaid
flowchart TD
    A["Database leaked: hash, salt, parameters"] --> B["Select target account"]
    B --> C["Take a candidate password from list"]
    C --> D["Compute hash with account's salt and parameters"]
    D --> E{"Candidate matches hash?"}
    E -->|No| F["Pick next candidate"]
    F --> C
    E -->|Yes| G["Found an accepted password"]
```

Key points to understand:

- **Salt does not need to be kept secret.** A standard password hash format usually stores salt, algorithm, and parameters together in the same hash string.
- **API rate limits do not directly apply** to a program testing hashes inside a copied database. Trial speed depends on algorithm, parameters, hardware, and number of target accounts.
- **MFA remains important** to prevent account access when a password is guessed, yet MFA does not make trials against already-leaked hashes slower.
- **Password hashing is not decryptable encryption.** Attackers do not "decrypt" a hash; they guess inputs and check outputs. A service should also never store recoverable passwords to support forgotten-password features.

If the attacker simultaneously compromises the application, reads a pepper, or intercepts passwords during login, that is a broader scenario. This lesson first analyzes the scenario where **only stored data is read**.

## 3. What Problem Does Salt Solve?

### 3.1. Two Accounts Using the Same Password Should Not Share the Same Hash

If a deterministic hash function is used **without salt**:

```text
H("MatKhauChung")  -> digest_X
H("MatKhauChung")  -> digest_X
```

An attacker comparing digests immediately knows two accounts share the **same input**; moreover, having computed `H("MatKhauChung")` once, they can match the result across vast numbers of records.

If each record has an independent salt:

```text
PasswordHash("MatKhauChung", salt_A, cost) -> digest_A
PasswordHash("MatKhauChung", salt_B, cost) -> digest_B
salt_A != salt_B
digest_A typically != digest_B
```

From two differing digests, an attacker cannot simply conclude the passwords are identical. To test the same candidate for each record, they must use its **corresponding salt** and run a separate computation.

Note: random salt does not mathematically guarantee every generation differs, yet with a sufficiently long salt, accidental collision probability across typical record volumes is negligible. Common practice is **at least 16 random bytes (128 bits) from a CSPRNG**, or letting a trusted password hashing library pick the salt per configuration.

### 3.2. Limiting Precomputed Hash Tables and Work Reuse

With **unsalted** data, attackers can build a table mapping common passwords to hashes before ever seeing the database. When many records use the same algorithm, that table can be reused repeatedly.

Random salts ensure a precomputed table for one salt usually does not apply to another salt. An attacker wanting to test candidate `"123456"` across many accounts with different salts must recompute for each salt; they cannot easily compare a single digest against all accounts.

**Important limitation:** salt **does not prevent** an attacker from testing `"123456"` for each account individually once they have the salt. Salt is not an additional secret and does not replace a mechanism that slows down each trial.

### 3.3. Salt Must Be Random, Not a Naming Convention

| Salt choice | Assessment | Explanation |
| --- | --- | --- |
| CSPRNG generating a new salt per hash | **Right direction** | Hard to predict in advance, low collision probability |
| Argon2id/scrypt/bcrypt library auto-generating standard salt | **Preferred** | Reduces risk of format mistakes or missing salt |
| One fixed salt for the entire database | **Wrong** | Identical passwords still yield identical outputs; computation can be reused across all accounts |
| `user_id` or email as salt | **Unsuitable** | Predictable and repeatable; fails independent randomness requirement |
| Timestamp or counter | **Unsuitable** | Predictable and no substitute for a CSPRNG |
| Longer salt but direct SHA-256 | **Still lacks work factor** | SHA-256 remains too fast to resist offline password guessing |

Normally **salt can be stored alongside the hash**. Do not design a system assuming "hiding the salt makes the hash safe." Any value protected elsewhere, if used, is **pepper**, which has different properties from salt.

## 4. What Is Work Factor?

**Work factor** is a parameter or set of parameters controlling the amount of resources needed to compute/verify a password hash. The goal is to make every password guess sufficiently expensive for an attacker while keeping the system responsive for legitimate users.

For example, conceptually:

```text
stored_hash = PasswordHash(
    password,
    salt,
    algorithm_parameters  # work factor: time, memory, parallelism...
)
```

A legitimate verification must also pay that same cost. Work factor is therefore a **trade-off between attack resistance and operational resources**, not a number where higher is unconditionally better in every context.

### 4.1. Salt and Work Factor Act Along Two Different Axes

| Question | Salt | Work factor |
| --- | --- | --- |
| Causes two accounts with the same password to typically yield different hashes? | Yes, if salts are independent | Not its primary function |
| Makes precomputed hash tables hard to reuse across records? | Yes | Can make table building costlier, yet salt is needed to separate records |
| Increases the cost of **a single trial** given a known salt? | Negligible by design | **Yes**, this is its direct goal |
| Needs to be kept secret? | No | No; parameters should be stored with the hash |
| Can replace hard-to-guess passwords? | No | No |
| Needs tuning based on system hardware? | Usually only needs adequate entropy and salt length | **Yes**, based on benchmarks and concurrent load |

To see the difference clearly, examine four configurations:

| Configuration | Protection against duplicate hashes / precomputed tables | Offline password guessing cost |
| --- | --- | --- |
| `SHA256(password)` | Weak | Very low |
| `SHA256(random_salt || password)` | Improved thanks to salt | **Still very low** |
| Slow password hashing but sharing one fixed salt | Higher cost per computation | Increases cost per guess, yet exposes matching passwords and allows work sharing across records |
| **Argon2id with unique salt and appropriate work factor** | Better protection against duplicates and precomputation | Every trial requires deliberate resources |

Do not draw conclusions by looking at the digest bit length. SHA-256 produces a 256-bit digest yet **remains a fast hash function**; digest length says nothing about how long each guess takes.

### 4.2. Quantitative Example Solely to Illustrate the Principle

Suppose an attacker needs to test 10 million candidates against **one** target hash. In a simplified hypothetical model:

- With a fast hash allowing 1 million candidates/second: takes about **10 seconds**.
- With an algorithm and parameters limiting that hardware to 100 candidates/second: takes about **100,000 seconds, or nearly 28 hours**.

These two speeds are **purely hypothetical**, not benchmarks of SHA-256, Argon2id, or real hardware. Attackers can use multiple devices and optimize candidate sets; common passwords can be found in the very first tries. The example merely illustrates that **cost per trial** is what changes guessing time against a target hash.

## 5. Algorithms and Cost-Tuning Parameters

Not every hash function provides a work factor suited for human-chosen passwords.

| Method | Salt and parameters | Nature of cost | Notes |
| --- | --- | --- | --- |
| **Argon2id** | Unique salt; `m` (memory), `t` (iterations), `p` (parallelism) | *Memory-hard*, consumes CPU and RAM | Widely preferred choice for new systems when supported by libraries and infrastructure |
| **scrypt** | Unique salt; `N`, `r`, `p` | *Memory-hard*, tunes CPU/RAM | Good alternative when Argon2id is unavailable |
| **bcrypt** | Unique salt; `cost` or `log_rounds` | Computational cost scales with cost parameter; not memory-hard like Argon2id | Watch out for common **72-byte** input limit and library differences |
| **PBKDF2-HMAC** | Unique salt; `iterations`, chosen PRF/HMAC | Runs HMAC for many iterations to raise CPU cost | Used when environment/standards require it, e.g., FIPS constraints; not memory-hard |
| **Standalone SHA-256 / SHA-512** | Can concatenate salt manually, no work factor designed for password hashing | Computes very fast | Never use directly to store passwords |

Argon2id and scrypt can require substantial memory per trial, making massive parallelization on specialized hardware harder. Still, good configuration also depends on **memory bandwidth, core count, parallelism capabilities, and the server's own resources**.

An Argon2id configuration to *illustrate parameter format*:

```text
algorithm    = Argon2id
memory_cost  = 65536 KiB  # 64 MiB
time_cost    = 3          # iterations
parallelism  = 1          # lanes
salt_len     = 16 bytes   # random
hash_len     = 32 bytes
```

These are **not mandatory values** for every service. When choosing parameters, rely on current security recommendations and benchmarks on real infrastructure, including peak load.

### 5.1. Why Not Manually Loop SHA-256?

Some systems write `SHA256(SHA256(...SHA256(salt || password)))` with a large loop and treat it as a KDF. This is prone to errors in format handling, input representation, parameter updates, and security analysis; it also lacks memory-hard properties like Argon2id/scrypt.

Instead of inventing a custom loop, use **standardized PBKDF2-HMAC** when an iteration-based password KDF is needed, or Argon2id/scrypt where appropriate. Do not use standalone HKDF to slow down weak password guessing: HKDF is intended for deriving keys from suitable key material, not expensive password hashing.

### 5.2. Excessively High Work Factors Also Create Risk

Every valid or invalid login attempt usually requires the server to compute a hash. If a single verification consumes high RAM or CPU, excessive concurrent requests can increase latency or cause **denial of service (DoS)**.

Therefore, enforce concurrency limits, apply rate limiting, use resource controls, and monitor real load. Never set maximum cost based on a single isolated trial while ignoring what happens when hundreds of users log in simultaneously.

## 6. Practice: Let the Library Manage Salt, Configure Work Factor Explicitly

Python example using `argon2-cffi`, a dedicated API for **creating and verifying password hashes**. The library generates salts from an appropriate random source; developers do not need to manually concatenate salt with the password string.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB; e.g., 64 MiB, must benchmark
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def create_password_hash(password: str) -> str:
    # Each call creates a new random salt.
    # Store only the returned string; never store/log plaintext password.
    return password_hasher.hash(password)


def verify_and_maybe_rehash(
    stored_hash: str, candidate_password: str
) -> tuple[bool, str | None]:
    try:
        password_hasher.verify(stored_hash, candidate_password)
    except (VerificationError, InvalidHashError):
        return False, None

    # After valid verification, generate a hash with new config if needed.
    # The new hash also receives a new random salt.
    updated_hash = (
        password_hasher.hash(candidate_password)
        if password_hasher.check_needs_rehash(stored_hash)
        else None
    )
    return True, updated_hash
```

To illustrate that salt is generated fresh on each hash:

```python
password = "ViDu!MotMatKhauDuDaiVaRieng"
first = create_password_hash(password)
second = create_password_hash(password)

assert first != second
assert verify_and_maybe_rehash(first, password)[0]
assert verify_and_maybe_rehash(second, password)[0]
assert not verify_and_maybe_rehash(first, "khong-phai-mat-khau")[0]
```

Two differing hash strings **do not mean** the password changed; they typically differ because of the salt. When verifying, the library reads the salt and parameters from the **stored hash itself** and checks the input. Both salt and cost can be public.

### 6.1. Hash Format Example

```text
$argon2id$v=19$m=65536,t=3,p=1$[salt-base64]$[hash-base64]
```

This is solely a PHC structural template, **not a valid hash** for real use. In this structure:

- `argon2id` identifies the algorithm.
- `v=19` indicates the corresponding format/algorithm version.
- `m=65536,t=3,p=1` records the cost parameters.
- The salt part holds random data; the hash part holds the verification digest.

Use the library to create and parse formats rather than slicing strings manually, computing formulas yourself, or comparing digests manually.

### 6.2. Notes When Integrating Code into Login Flows

The example above only illustrates hashing. A real service also needs to:

1. Enforce password policies at registration/change/reset, block common or breached passwords, and allow passphrases and password managers.
2. Normalize/encode inputs consistently per chosen policy; avoid arbitrarily truncating or calling `trim()` on passwords. Handle historical encodings of legacy hashes.
3. Verify against the exact stored hash and parameters at login; never apply new-password creation rules to reject existing users **before verification**.
4. If generating an upgraded hash, update the record conditioned on the old hash still matching the just-verified value, preventing overwriting a concurrent password change.
5. Handle MFA, rate limiting, generic login failure messages, sessions, and secure logging; never put passwords or sensitive tokens into telemetry.

Especially with **bcrypt**, the 72-**byte** limit—not 72 characters—can cause unintended equivalence if the library truncates input. Verify library/version behavior and design an upgrade path before accepting long or Unicode passwords.

## 7. Measuring and Upgrading Work Factor

A proper Argon2id setup is not just "having a salt and three parameters." Cost must be measured under production-like conditions.

### 7.1. Benchmarking Steps

1. **Choose a vetted algorithm** (prefer Argon2id when available) and pick a starting point from maintained security recommendations.
2. **Measure hash creation and verification time** on target hardware; run enough iterations to inspect variance, latency percentiles, and high-load behavior.
3. **Measure RAM/CPU under many concurrent requests**. With Argon2id, memory allocated across concurrent verifications adds up; cap concurrent jobs.
4. **Load-test and simulate abuse** with failed logins, ensuring rate limits, timeouts, and resource controls operate properly.
5. **Store algorithm, parameters, and version alongside the hash** so the server can verify old hashes, track upgrade completion rates, and enforce migration policies.
6. **Re-evaluate periodically** as hardware, traffic, threat models, or expert recommendations evolve.

There is no single millisecond target right for every system. If verification time climbs too high or concurrent memory allocations exceed limits, the service can suffer impact long before offline attackers are meaningfully slowed.

### 7.2. Rehashing After Successful Login

Suppose a system previously stored:

```text
$argon2id$v=19$m=19456,t=2,p=1$[old-salt]$[old-hash]
```

And now requires a stronger configuration, such as `m=65536,t=3,p=1`. The application must:

1. **Verify** the password the user just entered using the **old** parameters and salt in the stored hash.
2. If verification succeeds and the hash needs an upgrade, run Argon2id with the new parameters and a **new salt**.
3. Save the new hash safely, avoiding overwriting a concurrent password update.

You cannot take an old hash, "wrap another salt around it," or run a few more Argon2id iterations to turn it into a new hash equivalent to hashing the **original password**. A proper upgrade requires having the user-supplied, verified password, or running a password reset flow.

For legacy systems using salted SHA-256, low-cost bcrypt, or low-cost PBKDF2, apply a verifier compatible with historical hashes **only when needed**, then upgrade upon valid login. If the old setup is too weak and there is evidence passwords leaked, password resets and incident response measures may be needed; merely rehashing afterward does not change the fact that an attacker already knows a compromised password.

## 8. Salt, Pepper, and Encryption: Do Not Conflate Them

Three terms often conflated during security reviews:

| Component | Secret? | Where placed? | Role |
| --- | --- | --- | --- |
| **Salt** | No | With hash record or inside hash string | Separates records, limits duplicate hash matching and precomputation |
| **Work factor** | No | Parameters in hash string / config | Raises CPU, RAM, or iteration cost per guess |
| **Pepper (optional)** | **Yes** | Secret manager/HSM separate from database | Adds a barrier when attackers only steal the database, depending on design |

Pepper is an extra secret requiring proper key management, access control, and rotation mechanisms. If pepper also leaks when the application is compromised, its benefit for that scenario drops. Pepper **does not replace** salt, work factor, or users choosing hard-to-guess passwords.

Encryption at rest can protect backup files/disks when keys are kept separate, yet does not fully address cases where data is read through database query permissions. Dedicated password hashing remains necessary.

## 9. Scenario Analysis and Comprehension Check

A service has 40,000 accounts, each with a 16-byte random salt. The developer chose:

```text
password_hash = SHA256(salt || password)
```

After an incident, a database copy containing salts and hashes is exfiltrated. The operations team concludes: "The salt is long enough that every password will take a very long time to crack."

### Analysis

- Operations is right that **unique random salts** make hashes of accounts sharing a password typically differ and reduce the effectiveness of shared precomputed tables.
- However, because **each SHA-256 computation remains very fast**, common passwords are easy to test. Salt length does not turn SHA-256 into a memory-hard KDF.
- The distinction between salt and work factor is sharpest when an attacker targets **one specific account**: knowing that account's salt, they can test many candidates sequentially using the fast hash.
- The fix is migrating to dedicated password hashing with unique salts and benchmarked cost, while evaluating weak passwords, MFA, login flows, and incident response.
- You cannot "directly convert" `SHA256(salt || password)` into a standard Argon2id hash of the same password without the plaintext password; it must be verified at the next login or reset.

### Self-Check Questions

1. When a database leaks both hashes and salts, why is salt still useful yet unable to stop testing a common password?
2. How will hash outputs behave for the same password with two independent salts? Why is that useful?
3. Why is `SHA256(salt || password)` not a secure password storage design, even though SHA-256 is a cryptographic hash function?
4. Which resource types do Argon2id's `m`, `t`, and `p` parameters control?
5. What operational problem can a system hit if it multiplies the work factor many times over without testing concurrent load?
6. Why must a pepper mechanism stored outside the database still not be used instead of salt and work factor?
7. When can an old hash be replaced by a new hash with a stronger cost without breaking the user's ability to log in?
8. Where do login rate limiting and MFA help, and why do they not directly slow down hash testing on an attacker's machine?

**Key takeaway:** independent random salt per password hash **prevents direct sharing of hash results across accounts and degrades precomputed tables**. The work factor of Argon2id, scrypt, bcrypt, or PBKDF2 is what **makes each trial expensive**. A system needs both, plus hard-to-guess passwords, benchmarked parameters, safe hash upgrades, and login flow protections.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salt, pepper, work factor, and algorithm selection.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106.html) — Argon2id foundations and cost tuning.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — guidance on passwords, verification, and storage.
