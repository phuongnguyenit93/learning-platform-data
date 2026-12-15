# Salt and Rainbow Tables

**Salt** is a random value generated uniquely when a system hashes a password. Salt is combined with the password inside a **dedicated password hashing function** so that hashing the same password twice usually produces two different outputs. The main goals are to defeat reusing precomputed hash results—including **rainbow tables**—and to limit the ability to tell which users chose the same password simply by comparing hashes in the database.

In the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module, this material belongs to the **Salt** chapter and relates directly to securely storing and verifying passwords against **offline guessing** risks. Salt is an essential component of password storage, yet **does not replace** a slow hashing algorithm like Argon2id, scrypt, bcrypt, or PBKDF2; nor does it replace hard-to-guess passwords, login controls, or hash upgrades.

## 1. The Problem with Unsalted Password Hashes

Suppose a system stores passwords insecurely:

```text
user_A: SHA256("abc123") -> H1
user_B: SHA256("abc123") -> H1
user_C: SHA256("mot-mat-khau-khac") -> H2
```

SHA-256 is a **deterministic** hash function: identical inputs always yield identical outputs. If the database leaks, an attacker does not even need to know the original password to immediately see that `user_A` and `user_B` share the same password. They can also look up the hashes in precomputed hash sets for common passwords.

The problem has two distinct parts:

1. **Record linkage:** two users with the same password produce the same hash, allowing accounts to be grouped by hash value. A single correctly guessed password can reveal the password of multiple records sharing that hash.
2. **Computation reuse:** an attacker can pre-hash millions of candidate passwords once, then use the results for lookups across many databases or accounts using the same unsalted hashing scheme.

Even when using a fast hashing algorithm with salt in a custom formula, such as `SHA256(salt || password)`, hashing speed remains very high for attackers equipped with GPUs or specialized hardware. Therefore **adding salt to a fast hash does not turn it into a sufficiently strong password storage solution**.

### Online vs. Offline Guessing

| Attack type | What does the attacker do? | Role of salt |
| --- | --- | --- |
| **Online guessing** | Sends trial passwords to the login API, subject to rate limiting and monitoring | Salt does not directly stop trials; rate limiting, abuse detection, MFA, or passkeys are needed |
| **Offline guessing** | Has a copy of the hashes, computes candidates themselves, and checks locally | Salt forces per-salt computation, reducing precomputed table reuse efficiency |
| **Precomputed hash lookup** | Compares leaked hashes against a previously prepared list or search structure | Sufficiently random and unique salts render shared precomputed tables far less useful |
| **Identifying duplicate passwords** | Compares hash values inside the accounts table | Unique salts cause identical passwords to yield different hashes with very high probability |

Key point: **server rate limits do not throttle offline guessing speed** once the hash table has been copied. This is why protection must start right at the stored data representation.

## 2. What Is a Rainbow Table?

A **rainbow table** is a data structure used to recover candidate hash inputs by trading off **precomputation time** against **storage capacity** (*time–memory trade-off*). It is neither a way to "decrypt" a hash nor merely a plain list of passwords.

A simple lookup list might store `(candidate password, hash)` pairs for every password. A rainbow table goes further: during preparation, it builds **chains** alternating between the hash operation and a **function transforming a hash output into a new candidate** (*reduction function*). Rather than storing all intermediate elements, it can store only the start and end points of chains. When looking up a hash, the algorithm attempts to reconstruct chains likely containing that value.

```text
Precomputation (illustrative, not an inverse encryption):

candidate P0 --hash--> H0 --reduce_1--> P1
candidate P1 --hash--> H1 --reduce_2--> P2
candidate P2 --hash--> H2 --reduce_3--> P3

       store chain start P0 and chain end P3
       instead of storing every intermediate pair

Lookup:
target hash to check -> try reconstructing appropriate paths
                     -> find candidate chain
                     -> verify candidate with the original hash function
```

The `reduce` function **cannot invert a hash**; it merely maps a hash value to a new input candidate. Rainbow tables typically use different reduction functions by position in the chain to reduce collisions/chain merges, trading off partial chain recomputation cost during lookup.

### Why Are Precomputed Tables Dangerous Without Salt?

If many accounts and many systems share the exact formula `H = SHA256(password)`, a table prepared once can be reused across all corresponding hashes. The cost of building a large table can be amortized across huge numbers of targets. Any password within the covered set can be found without starting from scratch for each individual.

Rainbow tables have limits: password scope, candidate distribution, hash function, table size, and success probability all affect effectiveness. Passwords outside the covered space cannot be recovered directly from the table. Modern attacks also frequently rely on **dictionary guessing, mangling rules, and prioritized cracking**; the term "rainbow table" does not encompass every form of offline password cracking.

## 3. How Does Salt Change the Problem?

With unique salt, the password hashing function's input includes both the password and a random value:

\[
\text{storedHash}_i = \operatorname{PasswordKDF}
(\text{password}_i,\ \text{salt}_i,\ \text{params}_i)
\]

Where:

- `password_i`: the secret chosen by the user or generated by a password generator.
- `salt_i`: random value dedicated to **the i-th hash creation**.
- `params_i`: cost parameters such as memory level, iteration count, and parallelism, depending on the algorithm.
- `PasswordKDF`: a function specialized for passwords, such as Argon2id.

Two people with the same password can still have different salts:

```text
user_A:
  password = "vi-du-khong-dung-that"
  salt     = S_A (random)
  hash     = Argon2id(password, S_A, params) -> H_A

user_B:
  password = "vi-du-khong-dung-that"
  salt     = S_B (random, S_B != S_A)
  hash     = Argon2id(password, S_B, params) -> H_B

Typical outcome: H_A differs from H_B.
```

Attackers can no longer take one precomputed unsalted hash record and match it directly across all accounts. Knowing each user's salt, they **can still guess passwords** by re-running `PasswordKDF` for each candidate with the corresponding salt. Yet computational cost must account for each salt individually rather than reusing a single table for everyone.

### Why Cannot a Shared Rainbow Table Be Prepared?

Suppose a lookup table targets only `SHA256(password)`. Once the system switches to `PasswordKDF(password, salt)` with unique salts, the old table no longer maps directly to the new hashes. To precompute a table for specific salt values, the attacker must incorporate the salt into the preparation phase. With a sufficiently large salt space, precomputing for **every possible salt** is practically infeasible.

Illustrative example of workload amplification, ignoring optimizations and table-building cost:

| Assumption | Unsalted | Different salt on every record |
| --- | --- | --- |
| 1,000,000 password candidates, 10,000 accounts | Can precompute 1,000,000 hash values once to look up across many accounts | To test all candidates across all accounts, in principle requires per-salt KDF calls, up to roughly 10,000 × 1,000,000 trials |
| Two accounts with the same password | Equal hash values under identical algorithm/parameters | Different hashes with very high probability |
| One hash guessed correctly | Can immediately spot other records with matching hashes | Cannot tell directly from hash comparison whether other accounts share that password |

This model explains **computation reuse cost**, not a guarantee that an attacker will be forced to test all 10 billion candidates sequentially. They can target a single account, prioritize common passwords, or stop upon finding a match. With a fast hash, even per-salt trials can remain very cheap; hence salt must be paired with a slow hashing algorithm.

## 4. What Properties Should Salt Have?

### 4.1. Random and Virtually Non-Colliding

Salt should be generated by a *cryptographically secure random number generator* (CSPRNG). In common designs, a **128-bit (16-byte)** salt or an appropriate length supported by the password hashing library is a practical choice. When drawn independently from a 128-bit space, the probability of accidental salt collision across typical account counts is negligible.

"Unique" here means a **goal achieved with very high probability via a sufficiently wide random space**, not a requirement to manually assign sequential numbers per account. A fresh salt is generated at registration or password change; **the same user changing their password also needs a new salt**. Reputable libraries usually generate salts automatically when calling the hash creation API.

The following values should not be used as the default salt generation mechanism:

- A static string for the entire application or all users, e.g., `companySalt2026`.
- Email, username, or account ID used directly as salt.
- Timestamp, hostname, incrementing counter, or output from an insecure pseudorandom generator.
- A salt stored in configuration and reused on every hash operation.

In particular, while a **system-wide shared salt** breaks rainbow tables prepared for unsalted hashes, once that shared salt is known, attackers can simply prepare **one new table reusable across all accounts**. This forfeits the isolation benefit of unique salts.

### 4.2. Salt Is Public, Not a "Second Password"

**Salt does not need to be kept secret.** It is typically stored right alongside the hash, sometimes inside the same formatted string used by the library. At verification, the system retrieves the stored salt to compute against the user-entered password.

Salt does not need to be encrypted for hashing to be secure, and salt must not be equated with **pepper**:

| Property | Salt | Pepper |
| --- | --- | --- |
| Purpose | Isolates each hash operation, impedes precomputed table reuse | Adds a secret outside the database under a vetted design |
| Secret? | **No** | **Yes** |
| Typical scope | Each hash creation, almost always different | May be shared per group of hashes depending on design |
| Storage location | With the hash, in DB or standard formatted string | Secret vault / key management device, separate from DB |
| Replaces salt? | Not applicable | **No**, unique salts are still required |
| Solves weak passwords? | No | Not guaranteed; depends on secret protection and design |

Pepper can reduce risk in a **DB-only leak** scenario, yet it introduces complexity around key rotation and account recovery. Do not casually concatenate pepper into inputs and treat it as a standard KDF; use reviewed designs and libraries.

### 4.3. Store Exact Parameters to Enable Verification

An Argon2id string typically uses a format close to a PHC string, e.g., **illustrative diagram**:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

The segments denote algorithm, version, cost parameters, salt, and hash output. This string is **not an encrypted password** to be decrypted back. The salt and parameters are preserved so that at login the exact computation can be reproduced when checking a candidate.

With bcrypt, scrypt, and PBKDF2, libraries and frameworks may use different formats, yet the principle remains **storing salt, parameters, and algorithm identifier** alongside the output. When policies change, the system recognizes legacy hashes to verify or upgrade them.

## 5. Practice with Argon2id: Library Manages Salt Automatically

A Python example using the `argon2-cffi` package shows how to create two hashes for the same password and how to verify them. Install the library in an appropriate environment with `pip install argon2-cffi`. Parameters are for **illustration** only; real systems must benchmark CPU/RAM and concurrency before choosing values.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError


hasher = PasswordHasher(
    time_cost=3,        # number of iterations
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    salt_len=16,        # 16 bytes = 128 bits
)


def store_new_password(password: str) -> str:
    # On every hash() call, the library generates a fresh random salt.
    # Store the resulting string; never store password.
    return hasher.hash(password)


def verify_and_upgrade(
    password: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        hasher.verify(stored_hash, password)
    except (VerificationError, InvalidHashError):
        return False, None

    if hasher.check_needs_rehash(stored_hash):
        return True, hasher.hash(password)
    return True, None


# Example solely to verify the principle; do not use real passwords:
sample_password = "chi-la-vi-du-khong-dung-cho-tai-khoan"
first = store_new_password(sample_password)
second = store_new_password(sample_password)

assert first != second  # due to different salts
assert hasher.verify(first, sample_password)
assert hasher.verify(second, sample_password)
```

Although `first` and `second` differ, both verify the same example password successfully. That is the **correct and expected** behavior. During verification, `hasher.verify` reads the salt and parameters from the stored string and executes the corresponding check; developers should not generate a new salt at the verification step.

In a real service, the result of `verify_and_upgrade` must integrate with the database and proper error handling:

1. **Registration / password change:** take a valid password, call `store_new_password`, and store the standard formatted hash string. Do not log passwords, full salts/hashes, or sensitive request bodies.
2. **Login:** look up the required record, call `verify_and_upgrade` with the entered password and stored hash; only issue a session when verification succeeds. For nonexistent accounts, design error handling and latency appropriately to minimize account enumeration.
3. **Hash upgrade:** if `new_hash` is returned, replace the hash via a conditional update, e.g., updating only if the hash in the DB still equals the value just read. That prevents overwriting a concurrent password change.
4. **Wrong password or malformed hash:** do not issue a session, do not update the hash; user-facing responses must be generic enough to avoid account enumeration. The system may log technical error codes, yet must never log secret inputs.

Simply calling `hash(password)` at login and comparing two hash strings for equality will **fail**, because a new salt changes the output string. Always use the library's verification API.

### What If You Do Not Use Argon2id?

| Algorithm | Salt and verification | Rainbow-table-related notes |
| --- | --- | --- |
| **Argon2id** | Library creates unique salt, stores time/memory/parallelism parameters, verifies with built-in API | Salt impedes precomputed lookups; memory-hard design makes each trial costlier |
| **scrypt** | Generates independent salt, stores `N`, `r`, `p` with output; verifies via trusted library | Salt impedes precomputed table reuse; configure appropriate CPU/RAM cost |
| **bcrypt** | Library typically generates salt automatically and encodes cost into the hash string | Unique salt impedes table reuse; many implementations have an input limit around 72 bytes, check how long passwords are handled |
| **PBKDF2-HMAC** | Generates salt via CSPRNG, stores PRF algorithm and iteration count, compares outputs securely | Salt is still required, though PBKDF2 is primarily CPU-bound, so select and update iteration counts appropriately |

Do not use a raw iteration number across algorithms to conclude which algorithm is stronger. Each algorithm has different parameters, resource profiles, and hardware support characteristics.

## 6. Limitations of Salt and Common Misconceptions

**Misconception 1: "Salt hides the password because attackers don't know the salt."** False. Salt is usually stored publicly inside the hash; its benefit comes from **each record having a different salt**, making precomputed data hard to reuse.

**Misconception 2: "Since it's salted, using SHA-256 directly is fine."** False. Plain SHA-256 is a very fast function, not designed to slow down password guessing; a dedicated password hashing function with configurable cost is required.

**Misconception 3: "A long salt gives the password 128 extra bits of entropy."** False. The user's password retains its inherent unpredictability. Salt keeps hashes independent and defeats precomputed tables; it **does not add 128 bits to the user's secret**.

**Misconception 4: "Two different hashes prove two different passwords."** False. With random salts, two different hashes can still correspond to the **exact same password**. Therefore, never compare hash strings across users to check whether they share the same password.

**Misconception 5: "Generating a new salt at login increases security."** False. Salt at verification must be the **salt used to create the stored hash**. A new salt is only generated when creating a new hash, such as changing a password or rehashing after successful verification.

**Misconception 6: "Salt prevents all forms of cracking and credential stuffing."** False. Knowing the salt, an attacker can still test each candidate. Salt does not stop users from choosing overly common passwords, does not protect plaintext passwords written to logs, and does not block testing credentials leaked on other websites.

**Misconception 7: "A salted hash protects passwords like encryption."** False. Password hashing does not provide decryption. Systems that need verification store hashes; systems that need secret recovery, like a password manager vault, require an appropriate encryption and key management model.

## 7. Upgrading from Unsalted or Shared-Salt Hashes

A legacy system may be storing `MD5(password)`, `SHA256(password)`, or hashes with a single shared salt. Do not try to "add salt" by hashing the old hash once and claiming the data is as safe as Argon2id over the original password. **Already-exposed legacy hashes can still be exploited**, and an outer hashing wrapper does not erase historical risk.

A feasible migration path depends on the existing data type:

1. Identify the format and algorithm of legacy hashes in the database. Prepare compatible verification logic **only for formats still permitted temporarily**, with rate controls and proper error handling.
2. When a user logs in, use the legacy path to **verify the password just entered**. If successful, the system briefly holds the original password to create a **new hash using Argon2id/scrypt/... with a new salt**.
3. Write the new hash with metadata in a standard format, using a conditional update to avoid overwriting concurrent changes.
4. For accounts that never log in or whose legacy hashes carry excessive risk, require a secure password reset. Original passwords cannot be recovered from hashes to convert cleanly on their own without the user supplying them again.
5. Schedule deprecation of the weak format, audit backups/logs that held old hashes, and track the migration completion rate.

When new vulnerability disclosures emerge or hardware capabilities shift, systems can raise cost parameters. **Rehashing** after successful verification reuses the **just-entered password**, while generating a **new salt** per current policy and library. Never feed an old hash as the "password" input to a new function and consider migration finished.

## 8. Placing Salt Within the Full Login Defense System

Salt only addresses part of the threat model. A complete design must combine:

| Protective layer | Mitigated risk | What role does salt play? |
| --- | --- | --- |
| Long random passwords / hard-to-guess passphrases | Common passwords guessed early | Salt does not replace secret entropy |
| Argon2id, scrypt, bcrypt, or PBKDF2 with appropriate cost | Testing many candidates offline at high speed | Salt impedes sharing computation across records; KDF raises cost per trial |
| Rate limiting, monitoring, and anti-abuse | **Online** guessing via API | Salt does not directly throttle requests |
| MFA and passkeys | Account takeover via known password, phishing depending on mechanism | Salt does not provide a second authentication factor |
| No logging of passwords/hashes/tokens | Plaintext or hash copies leaking via telemetry/debug | Salt does not protect passwords logged verbatim |
| DB access control, backup protection, secret management | Theft of hashes/pepper/keys | Reduces opportunities for attackers to obtain data for offline guessing |
| Rehashing and upgrade policy | Algorithms/parameters becoming outdated | Generates new salt when creating hashes under new policies |

When tuning cost, do not assume "slower is always better." Argon2id and scrypt can consume substantial RAM per task. Systems must load-test latency under valid login traffic, concurrency levels, and flood scenarios. Use rate limiting and proper resource controls to avoid turning a costly hashing function into a denial-of-service vector.

## 9. Applied Exercises and Evaluation Criteria

### Scenario: Three Ways to Store Hashes

A service has 10,000 accounts, and many users accidentally choose the same password. The engineering team considers three options:

- **A:** `SHA256(password)`, no salt.
- **B:** `SHA256(globalSalt || password)`, one shared salt for the entire system.
- **C:** `Argon2id(password, randomSaltPerHash, params)`, generating a fresh salt per hash.

Compare them:

| Question | A | B | C |
| --- | --- | --- | --- |
| Do hashes of two users with the same password match? | Yes | Yes, if sharing the global salt | Typically no |
| Can a precomputed table for unsalted SHA-256 be used directly? | Possible | Not directly, yet a new table can be computed for the global salt | Not directly; must account for unique salts |
| Can computation be reused across many accounts? | Very easy | Still easy once the global salt is known | Harder because each salt differs |
| Does each trial incur a password hashing cost mechanism? | No | No | Yes, per Argon2id parameters |
| Suitable for modern password storage? | No | No | Suitable, if properly configured and operated |

**Scenario conclusion:** C solves both salt isolation and making trials more resource-intensive. Yet if users choose predictable passwords or the application leaks passwords via logs, C still does not guarantee absolute safety.

### Self-Check Questions

**Question 1.** Two accounts use the same password, yet their stored hashes differ. Can you conclude which account uses a stronger password?

**Explanation:** No. Different salts can produce different hashes for the same password. Hashes provide no direct measure of the original password's strength.

**Question 2.** Why does storing salt right alongside the hash not destroy salt's benefit?

**Explanation:** Salt is not a secret. It makes each hash depend on a unique value, breaking reuse of precomputed tables. Attackers who know the salt still must compute against that salt for each candidate.

**Question 3.** If all accounts use the same 128-bit random salt generated once at system setup, what weakness remains?

**Explanation:** The randomness of a shared salt does not isolate accounts. Once this salt is known, attackers can still reuse precomputed hashes across many accounts and spot identical passwords.

**Question 4.** Should a new salt be generated every time a user enters their password to log in?

**Explanation:** No. Verification needs the salt stored with the hash. Only generate a new salt when **creating a new hash**, such as registration, password change, or rehashing after verification.

**Question 5.** Is adding salt to SHA-256 enough to resist offline password guessing with powerful hardware?

**Explanation:** No. Salt defeats shared precomputed tables, yet SHA-256 remains too fast. A dedicated password hashing function with properly tuned cost, hard-to-guess passwords, and login flow protections are needed.

### Design Review Checklist

- [ ] Generate a new salt using a CSPRNG for **every hash creation**, not shared system-wide.
- [ ] A trusted password hashing library handles generating, storing, and parsing salts; the application does not invent custom concatenation formulas.
- [ ] The stored string contains algorithm/version, cost parameters, salt, and hash to support verification/upgrades.
- [ ] Tests demonstrate that hashing the same password twice creates different strings and both verify successfully.
- [ ] Never use plain fast hashes or fast hashes merely concatenated with salt as a password storage mechanism.
- [ ] Compute and benchmark hashing cost on real infrastructure, including concurrency and resource limits.
- [ ] Passwords, hashes, and tokens are never written to logs, traces, or poorly protected data copies.
- [ ] Have a migration path for weak hashes, rehashing, and secure password resets when needed.

**Salt makes password hashing outputs depend on each hash creation, making rainbow tables and precomputed hash tables hard to reuse across many accounts.** It does not inherently make passwords stronger and does not prevent testing a candidate against a known salt. Secure password storage requires combining unique random salts, a dedicated algorithm with appropriate cost, a hash upgrade process, and end-to-end login flow protection.
