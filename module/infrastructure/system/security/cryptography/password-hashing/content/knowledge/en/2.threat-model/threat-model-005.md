# Rainbow Tables: A Threat to Hashed Passwords

## 1. What Is a Rainbow Table?

A **rainbow table** is a **precomputation** technique used to find an input capable of producing a given hash value. In the context of passwords, an attacker prepares data in advance from many candidate passwords, then leverages that data to crack password hashes obtained from a compromised system.

Rainbow tables are especially relevant when a system uses a **fast, unsalted hash function**, such as storing `MD5(password)` or `SHA256(password)` directly. The same password always produces the same hash value; the precomputed work can be reused to attack many accounts, multiple databases, and multiple breaches.

"Recovering a password from a hash" should not be misunderstood as **decrypting a hash**. Cryptographic hash functions have no decryption operation like AES. A rainbow table finds **a candidate input** whose hash matches the target value by exploiting precomputed effort. For sufficiently weak passwords, the input found is usually the user's actual password.

> **Key message:** A random, unique salt per record prevents bulk reuse of precomputed tables. A dedicated password hashing algorithm such as Argon2id makes each password guess more resource-intensive. Both must work together.

## 2. Where Do Rainbow Tables Fit in the Threat Model?

Suppose an application has a users table containing usernames and password verification data. An attacker obtains a copy of this table from an exposed backup, a compromised database account, or an application vulnerability.

| Component | Assumption in the scenario |
| --- | --- |
| Assets to protect | User passwords, login accounts, and other services potentially impacted by password reuse |
| Attacker entry point | A copy of data containing password hashes; may also know algorithm, parameters, and salt if present |
| Attacker capabilities | Computing hashes, preparing tables before obtaining target data, looking up tables, and checking candidate passwords **offline** |
| Objective | Find a password matching the hash, take over the account, or try that password on other services |
| Conditions making rainbow tables useful | Unsalted hashes or fixed/widely reused salts; fast algorithm; passwords within a guessable space |
| Defensive boundary | Database data is already exposed; request limits on the login screen cannot control offline hash checks |

This is a form of **offline password cracking**. The attacker executes computations on their own hardware, so the system neither sees individual attempts nor can block them by locking accounts after a few failed logins.

Rainbow tables are typically advantageous when an attacker intends to crack **many hash values computed with the exact same hash operation**. If the target is a single hash, direct dictionary or brute-force guessing is sometimes more economical than building a table. Which technique is chosen depends on password weakness, hash computation cost, storage capacity, and already-prepared data.

## 3. How Does a Rainbow Table Work?

### 3.1. The Time–Memory Tradeoff Idea

A "full lookup table" could store every `password -> hash` pair within a chosen scope. That makes lookups fast, but consumes enormous storage.

A rainbow table uses a **time–memory tradeoff** technique. Instead of storing every pair, it constructs many **chains** by repeatedly:

1. Taking a candidate password `p`.
2. Computing `H(p)`, where `H` is the target hash function.
3. Using a **reduction function** (denoted `Rᵢ`) to map the hash into a new candidate password within the search domain.
4. Repeating until the end of the chain; typically storing only the **starting point** and **ending point** along with chain configuration metadata.

Symbolic example of a three-step chain:

```text
p0 --H--> h0 --R1--> p1 --H--> h1 --R2--> p2 --H--> h2 --R3--> p3

Stored in table: (p0, p3)
```

Here `R1`, `R2`, `R3` are not inverse functions of `H`. They simply map a hash output back into the candidate password domain, such as six-digit strings. **No step reverses a hash into a password.**

Unlike earlier hash-chain techniques that used the same reduction at every step, a rainbow table uses **different reduction functions per column**. This structure reduces the harm of multiple chains merging together, covering more candidates than repeating the same reduction function.

```mermaid
flowchart LR
    A["p0: start password"] -->|"H"| B["h0"]
    B -->|"R1"| C["p1"]
    C -->|"H"| D["h1"]
    D -->|"R2"| E["p2"]
    E -->|"H"| F["h2"]
    F -->|"R3"| G["p3: end password"]
```

The diagram illustrates only one chain. An actual table contains many chains with distinct starting points; starting and ending points are indexed for search. Because chains can collide or overlap, effective coverage is not simply the number of chains multiplied by chain length.

### 3.2. Looking Up an Exposed Hash

Suppose the attacker holds a target hash `h*`. Because they do not know which position in a chain that hash corresponds to, they test **possible positions**: applying the corresponding reduction functions from the assumed position to the end of the chain, and checking whether the resulting endpoint appears in the stored table.

When a matching endpoint is found, the attacker reconstructs the chain from the stored starting point and checks each candidate via `H(candidate) == h*`. If no candidate matches, it is a false-alarm endpoint match with **no password recovered**. If a candidate matches, cracking succeeds.

```mermaid
flowchart TD
    A["Exposed target hash h*"] --> B["Assume h* is at each chain position"]
    B --> C["Compute remaining R and H steps to endpoint"]
    C --> D{"Endpoint in table?"}
    D -->|"No"| E["Try another position or fail"]
    D -->|"Yes"| F["Reconstruct chain from stored start point"]
    F --> G{"Candidate with H(p) = h*?"}
    G -->|"Yes"| H["Candidate password found"]
    G -->|"No"| E
```

This technique saves storage compared to keeping all password–hash pairs, at the cost of extra computation during lookup. It **does not guarantee** finding any given password: a table covers only a subset of the candidate space and may contain merging chains.

## 4. Why Are Unsalted Hashes Dangerous?

Consider a service storing `SHA256(password)` for each account. If An and Binh use the same password, both records have the same hash. An attacker can:

- Spot accounts sharing passwords via matching hashes.
- Prepare tables or guessing data before stealing the database.
- Reuse computed results across many records, and even across multiple services using the same algorithm and password handling.

Illustrative example:

| Account | Hash creation | Observed result |
| --- | --- | --- |
| An | `SHA256("weak-password")` | `H` |
| Binh | `SHA256("weak-password")` | `H` — matches An |
| Chi | `SHA256("other-password")` | `H2` — different |

`H` and `H2` are symbols, not literal SHA-256 values. Under this model, if a precomputed table has already found `"weak-password"` for `H`, it can be leveraged for both An and Binh.

A closely related flaw is using a **fixed salt across all users**, such as `SHA256("system-wide-salt" + password)`. That changes the hash compared to an unsalted formula, yet every account still shares one transformation; a precomputed table can be built specifically for that shared salt. Salts predictable from user IDs or usernames also fail the requirement for **practically unique, random salts**.

## 5. How Do Salts Defeat Rainbow Tables?

A **salt** is a random value generated independently each time a password hash is created. A record stores both the salt and the hash; the salt **does not need to be secret**.

Conceptually:

```text
An:   HashPassword("weak-password", salt_A, cost) -> verifier_A
Binh: HashPassword("weak-password", salt_B, cost) -> verifier_B

salt_A != salt_B  =>  verifier_A usually differs from verifier_B
```

With per-record salts, precomputed results for `salt_A` cannot be applied directly to crack `verifier_B` with `salt_B`. To precompute reusable tables across a large set of random salts, an attacker would have to cover a vast range of possible salts; this cost becomes impractical when the salt is long enough and generated properly.

**What salts cannot do:** If an attacker steals a record containing both salt and hash, they can still test candidate passwords one by one against the **known salt**. Salts eliminate the advantage of reusing precomputed tables across many records; they **do not make the password itself harder to guess** and do not stop dictionary guessing against a specific account.

An application should let the password hashing library generate salts from a cryptographic random source, typically at least 128 bits per library configuration; whenever a user changes or resets their password, generate a new salt. Never use timestamps, usernames, sequential numbers, or a single constant across all accounts as a salt.

## 6. Why Is Simply Adding a Salt to SHA-256 Still Not Enough?

Salts address **precomputation and result reuse**. However, SHA-256, SHA-3, and many general-purpose hash functions are optimized to run fast. Once an attacker has the database and salts, they can still test vast numbers of candidate passwords at low cost, especially on specialized hardware.

Therefore, storing `SHA256(salt + password)` is an improvement over `SHA256(password)` against rainbow tables, **but is not an acceptable password storage mechanism**. The right approach is to use a dedicated password hashing algorithm:

| Algorithm | Role against offline attacks | Notes |
| --- | --- | --- |
| **Argon2id** | Allows tuning time, memory, and parallelism; large memory raises the cost of computing many candidates concurrently | Typically the preferred choice for new systems when supported by the environment |
| **scrypt** | Uses substantial memory, increasing parallel guessing cost | Needs parameters tuned to load and resources |
| **bcrypt** | Has a `cost` parameter to increase work per guess | Watch the ~72-byte input limit in common implementations and verify library behavior |
| **PBKDF2** | Raises CPU cost via iteration count; lacks memory-hardness comparable to Argon2id | Suitable when compatibility or standards constraints apply; iteration count must be kept current |

These algorithms still use **per-record salts**. Cost parameters must be calibrated by measuring on real infrastructure, accounting for login load and resilience against resource-exhaustion attacks. There is no immutable optimal configuration for every system.

Why the two-layer approach matters:

- **Per-record salt:** breaks the ability to reuse a single shared rainbow table across many hashes.
- **Slow / memory-hard hash:** makes even testing candidates for **a single record with a known salt** much more expensive.
- **Hard-to-guess passwords:** lowers the likelihood of a guess succeeding. No algorithm turns a password like `123456` into a strong secret.

## 7. Distinguishing Rainbow Tables from Other Guessing Methods

| Technique | How it works | Uses precomputation? | Does a per-record salt stop it completely? |
| --- | --- | --- | --- |
| **Rainbow table** | Builds and stores start/end points of hash–reduction chains, then looks up target hashes | Yes, that is its core advantage | Breaks broad table reuse, but does not stop testing individual candidates |
| **Full lookup table** | Directly stores many `password -> hash` pairs | Yes, but uses much more storage | Data must be built for each specific salt to retain lookup advantage |
| **Dictionary attack** | Tests lists of common passwords, variations, and high-probability combinations | May use prepared dictionaries; hashes are typically computed during attack | No; can still test candidates one by one with the record's salt |
| **Brute force** | Enumerates candidates across a defined space | Not necessarily | No; salts do not add entropy to the password |
| **Online password guessing** | Sends each candidate through the login API | Needs no leaked hashes | Salts do not directly control request volume; requires rate limiting, MFA, and anomaly detection |

When assessing a leak of salted password hashes, the question should not stop at "do rainbow tables still work?" A weak password can still be found quickly via dictionary or targeted guessing. Defenses against rainbow tables are therefore only one part of the defensive model.

## 8. Safe Example: Same Password, Two Different Hashes

The following Python snippet uses `argon2-cffi` to observe how salts behave in a real system. The library generates the salt and packages the algorithm, parameters, salt, and output into the stored string. There is no need to concatenate salts manually or write custom hash wrappers.

```python
# Install library: pip install argon2-cffi
from argon2 import PasswordHasher

hasher = PasswordHasher()  # Choose real parameters after benchmarking.
password = "example-password-do-not-use-for-real"

# Create two independent records for the same password.
record_a = hasher.hash(password)
record_b = hasher.hash(password)

assert record_a != record_b            # Different random salts.
assert hasher.verify(record_a, password)
assert hasher.verify(record_b, password)

print("Two records are different:", record_a != record_b)
```

Expected output is `Two records are different: True`. In the application, store only `record_a` or `record_b` for the respective account. The password in the snippet is illustrative data only; never record real passwords in source code, logs, or backups.

An Argon2id string typically looks like `$argon2id$...$salt$hash`. Storing the salt publicly alongside the hash is **normal design**: during verification, the library uses the exact stored salt and parameters; generating a new salt at verification time would cause verification to fail.

## 9. Defenses and Legacy System Remediation

### When Designing a New System

1. Use a maintained password hashing library; prefer Argon2id when suitable, or scrypt, bcrypt, or PBKDF2 under specific constraints.
2. Let the library generate a random, independent salt per hash and store it alongside the algorithm, version, and cost parameters.
3. Measure latency, memory, and CPU under concurrent authentication requests; tune cost and resource limits to avoid overload.
4. Enforce sensible password policies, blocking passwords known to be common or breached; encourage password managers and MFA.
5. Protect login traffic with TLS; enforce rate limits, monitor anomalies, and never expose passwords in logs or error messages.

### When a System Stores Fast or Unsalted Hashes

A `SHA256(password)` record cannot be automatically converted into a proper Argon2id hash **without knowing the original password**. The practical upgrade path is:

1. Support verifying legacy records during a controlled transition period.
2. Once a user logs in successfully with the password they just entered, create a new hash using a strong algorithm, random salt, and current configuration.
3. Update the record conditionally so you do not accidentally overwrite a concurrent password change; disable the legacy verification path for upgraded accounts.
4. For accounts that do not return to log in, use a secure password reset flow; set a policy deadline to retire legacy hash support.

If password hashes are suspected to have been exposed, evaluate impact by algorithm, salt, cost, and data age; revoke sessions where appropriate, require password resets for affected accounts, and proactively address password reuse risk. **Never treat adding salts to the database after an incident as invalidating hashes an attacker has already taken.**

Some systems add a **pepper**—a shared secret managed outside the database. A pepper can increase resistance to guessing in a database-only breach, but adds complexity to deployment and rotation; it does not replace salts and dedicated password hashing algorithms.

## 10. Common Misconceptions

**"A rainbow table is a list of every password and its corresponding hash."** Not quite. That describes a full lookup table. A rainbow table uses chains with column-specific reduction functions and stores only partial endpoints to save memory.

**"The reduction function inverts SHA-256."** False. Reduction merely turns a hash value into a candidate according to a defined rule. A match is only confirmed by re-hashing the candidate.

**"With a salt, passwords can no longer be guessed."** False. A public salt prevents precomputation and result reuse; an attacker can still guess offline using that account's salt.

**"Using bcrypt, Argon2id, or PBKDF2 by name alone is enough."** False. Cost configuration, library quality, salts, and upgrade processes all affect protection.

**"Limiting failed logins to five attempts stops rainbow tables."** False when the database has already been copied. Login limits only control online guessing.

## 11. Self-Check Questions

1. **Why do unsalted hashes favor rainbow tables?** Because the same password and algorithm yield the same hash, allowing precomputed data to be reused across many accounts.
2. **What does a rainbow table store to reduce storage?** Primarily the starting and ending points of hash–reduction chains, rather than keeping every password–hash pair.
3. **If the salt sits next to the hash record, is it useless?** No. Salts do not need to be secret; their job is to give records distinct transformations and block precomputed table reuse.
4. **Is a system using SHA-256 with a 128-bit salt safe against all forms of offline guessing?** No. Rainbow tables are hard to reuse, but SHA-256 remains fast, so per-salt dictionary guessing can still be effective.
5. **Why do we need both salt and Argon2id?** Salt diminishes precomputation advantages across many records; Argon2id increases the cost of guessing each password and can consume substantial memory.
6. **If legacy hashes are exposed, is simply upgrading hashes in the database enough?** Not yet. The copy held by the attacker can still be guessed; the incident must be assessed and password resets may be required.

**Remember:** Rainbow tables illustrate the cost of storing **fast, unsalted, or shared-salt password hashes**. Proper defense combines independent random salts, an appropriately costly password hashing algorithm, hard-to-guess passwords, and sound operational practices—especially when authentication data is breached.
