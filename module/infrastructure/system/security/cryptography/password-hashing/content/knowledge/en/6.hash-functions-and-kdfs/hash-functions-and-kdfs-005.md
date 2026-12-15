# Collision Resistance Is Not the Primary Goal in Password Protection

## 1. Asking the Right Security Question

When discussing hash functions, learners often hear the requirement for **collision resistance** (resisting attempts to find two distinct inputs producing the same output). That property is vital in cryptography, yet when building a system to **store and verify passwords**, the more practical question is:

> If an attacker obtains a database of password hashes, how quickly can they guess **a password accepted by the system for a target account**?

This is primarily a problem of **offline password guessing**, rather than simply finding an arbitrary collision.

This lesson belongs to the **Hash Functions and KDFs** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. Its goal is to accurately distinguish collision, preimage, and second-preimage properties, and connect them to choosing Argon2id, scrypt, bcrypt, or PBKDF2, salting, tuning computational cost, and upgrading hashes in login systems.

### A Concrete Scenario

An application has an accounts table:

```text
account_id: 1057
password_hash: $argon2id$v=19$m=65536,t=3,p=1$[salt]$[digest]
```

This is merely a **format illustration string**, not a verifiable hash. An attacker has read this table; they know the algorithm, parameters, salt, and digest. They do **not** know the original password.

The attacker's objective is to find **any input string** accepted by password verification for account 1057. They will try candidates such as common passwords, breached data, predictable variants, and weak passphrases. Finding two *unrelated* strings that share a hash somewhere in the input space does not let them log into account 1057.

## 2. Three Frequently Confused Properties

Suppose `H(x)` is a cryptographic hash function with an `n`-bit output. The definitions below describe three distinct attack problems.

| Property | What Is the Attacker Given? | What Must They Find? | Relevance to Password Verification |
| --- | --- | --- | --- |
| **Preimage resistance** | A target hash value `y` | Some `x` such that `H(x) = y` | Closely matches finding an accepted input given an account's hash |
| **Second-preimage resistance** | A specific input `x` | `x' ≠ x` such that `H(x') = H(x)` | Relevant if the attacker already knows the original input; does not describe having only the hash |
| **Collision resistance** | No fixed target input required | Any `x ≠ x'` such that `H(x) = H(x')` | An arbitrary colliding pair does not necessarily match the target account's hash |

For an ideal hash with an `n`-bit output and randomly distributed inputs, general computational work typically scales as:

- **Preimage of a fixed output:** roughly `2^n` trials in the ideal model.
- **Second preimage of a fixed input:** roughly `2^n` trials under simple ideal-model assumptions.
- **Any collision:** roughly `2^(n/2)` trials via a *birthday attack*.

For example, with a 256-bit output, the ideal figure for an arbitrary collision is around `2^128`, much smaller than `2^256` for a target preimage. However, **never cite these numbers to claim a user's password has 128-bit or 256-bit security**: human-chosen passwords have skewed distributions and typically much lower entropy.

### Toy Hash Function Illustration

Suppose an insecure hash function only outputs integers from 0 to 255:

```text
H("nang") = 42
H("mua")  = 42    <- collision between two arbitrary inputs
H("sao")  = 173   <- stored hash of the target account
```

Knowing that `"nang"` and `"mua"` collide at value 42 **does not help verify** an account storing hash 173.

To log into this account, the attacker must find `p` such that `H(p) = 173`. If `p = "sao"` or another string also produces 173, verification may accept it. Thus, recovering the *exact original password* is not strictly required; the attacker needs **a preimage matching the target hash**.

This 8-bit example is for learning only. Never use short, simulated, or homegrown hash functions to store real passwords.

## 3. Why Password Guessing Differs from Breaking Collision Resistance

With salted, parameterized password hashing, hash generation works conceptually as:

```text
stored_hash = PasswordHash(password, salt, cost_parameters)

verify(candidate, stored_hash):
    read stored algorithm, salt, and cost_parameters
    compute/check PasswordHash(candidate, salt, cost_parameters)
    return match or mismatch
```

Once holding a copy of the database, an attacker can repeat the verification step on their own machine:

```mermaid
flowchart TD
    A["Obtain target account's hash"] --> B["Read salt, parameters, and algorithm"]
    B --> C["Pick a password candidate"]
    C --> D["Run the exact password hashing with that salt"]
    D --> E{"Matches target hash?"}
    E -->|No| F["Try next candidate"]
    F --> C
    E -->|Yes| G["Found an accepted password"]
```

**Key takeaway:** this is a process of checking *candidates against a target output*, so how collision-resistant an algorithm is does not tell the full story about its resistance to password guessing.

Attackers do not need to invent a general preimage-breaking algorithm. They can leverage high-probability candidate sets shaped by password habits:

- Very common passwords, keyboard patterns, dates, and proper names.
- Passwords leaked in prior breaches, or variants appending digits/symbols.
- Phrases, song lyrics, or self-invented passphrases following predictable syntax.
- Reused passwords or variants easily inferred from the service name.

A password like `Password123!` has uppercase, lowercase, digits, and a symbol, yet still sits near the top of guess lists. A long passphrase is only strong if word selection is unpredictable; length or special-character counts alone do not guarantee it.

### Cost per Guess Is the Decisive Point

A simple model:

```text
guessing time ≈ number of candidates to check / candidate check rate
```

This is not an exact predictive formula: attackers prioritize likely candidates; hardware, number of leaked hashes, algorithm, and configuration all affect speed. In practice, **weak passwords can be guessed early**, even when the space of all typeable strings is huge.

Dedicated password hashing algorithms make **each trial** consume CPU and, for Argon2id/scrypt, memory as well. Systems should raise costs as infrastructure allows without causing overload under concurrent login requests.

## 4. Role of Salt When the Database Is Compromised

A **salt** is random data unique to each hash creation, generated via a cryptographically secure pseudorandom number generator (CSPRNG). Trusted password hashing libraries typically generate the salt automatically and store it alongside the algorithm, parameters, and digest.

Suppose two users both set the password `mauXanh123!`:

```text
User A: Argon2id("mauXanh123!", salt_A, params) -> digest_A
User B: Argon2id("mauXanh123!", salt_B, params) -> digest_B

salt_A != salt_B
digest_A generally != digest_B
```

Distinct salts ensure two accounts with the same password **normally** produce different hashes, preventing attackers from reusing a single precomputed table across all accounts. Salts also diminish the effectiveness of precomputed/rainbow lookup tables.

However:

- **Salts are not secret.** Attackers who dump the database generally obtain the salts too.
- **Salts do not make the password itself harder to guess.** If the password is `123456`, an attacker can still test `123456` with each account's salt.
- **Salts do not replace computational cost.** `SHA256(salt || password)` remains a fast calculation, unsuitable for storing user passwords.
- **Salts must be sufficiently random and unique.** A system-wide static salt or one derived from the username fails the goal of independent random salts.

In short, salts curb *reusing guessing work across records*; properly configured cost parameters curb *the speed of checking each candidate*.

## 5. General Cryptographic Hashes vs. Password KDFs

Another common point of confusion: SHA-256 has strong collision resistance for general applications, yet remains **unsuitable when used alone to store passwords**.

| Method | Primary Characteristic | Protection When Password Hashes Leak |
| --- | --- | --- |
| **SHA-256 / SHA-512** | Fast cryptographic hash, useful for integrity and suitable cryptographic constructions | Far too fast to resist offline password guessing when used directly |
| **MD5 / SHA-1** | Legacy hash algorithms; known collision weaknesses | Do not use for password storage; besides collision flaws, high speed is a major liability |
| **PBKDF2-HMAC** | Password-based KDF raising cost via many iterations | Can fit systems needing compatibility/FIPS when iteration counts follow current guidance |
| **bcrypt** | Password hashing with a cost parameter | Suitable in many existing systems; watch the typical 72-byte input limit in traditional implementations |
| **scrypt** | Memory-hard KDF with parameters `N`, `r`, `p` | Increases CPU/memory requirements for guessing |
| **Argon2id** | Memory-hard password hashing with parameters `m`, `t`, `p` | Often preferred for new designs when supported by infrastructure and libraries |

**KDF (Key Derivation Function)** names a category of key derivation functions, not an assurance that every KDF is good for passwords. For example, HKDF is primarily designed to derive keys from keying material that already has adequate entropy; **do not** use standalone HKDF in place of Argon2id/PBKDF2 to slow down guessing weak passwords.

Conversely, Argon2id, scrypt, and PBKDF2 can be used in contexts that derive keys **from passwords**. When the goal is login verification, use a trusted library's password hashing API, store the full format containing algorithm/salt/parameters, and call the verify API; do not assemble custom hash loops or unvetted string comparisons.

### Password Hashing Differs from Encryption

Keyed encryption enables **decryption** with the right key. Password hashing enables **verifying** whether a newly submitted password matches a stored hash without recovering the original password.

Consequently:

- Never store plaintext or decryptable encrypted passwords merely to support a "forgot password" feature.
- Forgotten passwords must be handled via **password resets** using random, time-limited, single-use tokens over verified recovery channels.
- A new password must be hashed with a fresh salt; you cannot convert an old hash into a new algorithm's hash without the original password.

## 6. Python Example: Creating and Verifying Password Hashes Properly

Using the `argon2-cffi` library instead of a direct fast hash:

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: 64 MiB; illustrative parameters only
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def register_password(password: str) -> str:
    # The library generates a random salt and embeds salt/cost in the hash.
    # Store only the returned string; never log passwords.
    return hasher.hash(password)


def verify_password(stored_hash: str, candidate: str) -> bool:
    try:
        return hasher.verify(stored_hash, candidate)
    except (VerificationError, InvalidHashError):
        return False


def maybe_upgrade_hash(stored_hash: str, verified_password: str) -> str | None:
    # Call only after verify_password() returns True for the same
    # account and password; generates a fresh salt if settings changed.
    if hasher.check_needs_rehash(stored_hash):
        return hasher.hash(verified_password)
    return None
```

Usage example:

```python
saved = register_password("an illustrative passphrase")

assert verify_password(saved, "an illustrative passphrase")
assert not verify_password(saved, "a different passphrase")

upgraded = maybe_upgrade_hash(saved, "an illustrative passphrase")
# If upgraded is not None, update the record in a transaction or
# conditional check comparing the old hash to avoid overwriting concurrent changes.
```

This is an **API illustration**, not a complete authentication system. Cost parameters must be benchmarked against real infrastructure CPU/RAM, concurrency, and latency requirements. You also need rate limiting, session controls, MFA, password policies, reset handling, secure logging, and DoS protection.

**Why doesn't the code compute `SHA256(candidate)` and compare digests itself?** Because doing so creates a fast-hash mechanism for passwords while easily missing salts, cost tuning, format upgrades, and exception handling. We care about per-guess cost and proper storage policies rather than a bare hash match.

## 7. When Does Collision Resistance Actually Matter?

Saying **"collision is not the primary goal"** does not mean collisions are unimportant, nor does it mean any collision-weak function is safe for passwords.

### 7.1. In Digital Signatures, Documents, and Cryptographic Protocols

An application signing document hashes faces risk if an attacker deliberately crafts two different documents with the same hash, tricks a signer into approving a benign document, and then transfers the signature to a malicious one. Here, **collision resistance has direct significance**.

In password hashing, the target is already fixed as the **target account's hash**. The attacker needs an input accepted for that specific hash. Being able to collide *any two arbitrary inputs* does not solve that problem.

### 7.2. If Outputs Are Truncated or Implemented Incorrectly

If an application truncates a digest to too few bits, the chance of finding a candidate matching the target hash rises. For instance, keeping only **16 bits** of digest means matching a random output has roughly `1 / 2^16` probability per trial (under an ideal hash model)—unusable for password storage. This is a risk of **target matching due to overly short output**, not merely finding an arbitrary collision pair.

Similarly, if an application arbitrarily strips whitespace, changes case, truncates strings, or mishandles encodings, **multiple input strings can collapse into the same effective input before hashing**. In that case, the flaw lies in password normalization and verification logic rather than hash algorithm collisions.

Specifically with **traditional bcrypt**, many implementations process at most 72 **bytes** of input; two passwords sharing the first 72 bytes and differing afterward may be treated as equivalent. Check your library version, Unicode encoding rules, length support, and upgrade strategy. Never silently truncate user passwords.

### 7.3. Strong Collision Resistance Cannot Save Weak Passwords

Suppose you use SHA-256 with the full 256-bit digest and strong general collision resistance. If the original password is `123456`, an attacker simply tries the top candidates from a common dictionary and compares hashes to the target. They **do not break SHA-256** and do not need to find a collision.

This is why `SHA256(password)` must not be used, even though SHA-256 has no practical collision attack comparable to MD5. Human passwords have far lower entropy than 256-bit random inputs, while SHA-256 is built to compute very fast.

## 8. A Focused Security Review Process

When reviewing a password storage system, you can use the table below:

| Review Question | What to Look For | If Missing / Failing |
| --- | --- | --- |
| Are plaintext or decryptable passwords stored? | Only dedicated password hashes stored | Risk of exposing all passwords if data/keys are compromised |
| Which algorithm is used? | Argon2id, scrypt, bcrypt, or PBKDF2 with proper settings | Fast hashes make offline attacks inexpensive |
| Is the salt random and per-record? | CSPRNG; salt/metadata stored with the hash | Reveals duplicate passwords, enables precomputed work reuse |
| How were costs chosen? | Benchmarked latency, RAM, and concurrency; floor and upgrade path defined | Low settings are easy to guess; overly high settings can cause DoS |
| Does password policy block weak values? | Reasonable length, blocklists, passphrase/password manager support | Common candidates can be guessed very early |
| Are legacy hashes and upgrades supported? | Verify via legacy metadata, rehash after valid verification | Unable to safely raise the cost of legacy hashes |
| Are login and reset flows protected? | Rate limiting, MFA, generic errors, single-use reset tokens | Strong hashes do not stop credential stuffing/phishing/session hijacking |
| Are there truncation or normalization bugs? | Consistent byte/Unicode handling, no silent truncation | Distinct passwords may be treated identically by the system |

When improving a configuration, **do not simply lengthen the digest** or switch from SHA-256 to SHA-512 and assume the problem is solved. What matters is an algorithm with appropriate per-trial cost, unique salts, and hard-to-guess passwords.

### Distinguishing Online and Offline Defenses

- **Online:** attacks via the login API; the system can restrict attempts via rate limits, MFA, risk scoring, temporary lockouts, or appropriate controls.
- **Offline:** the attacker has a database copy and tests candidates locally; API rate-limit policies **do not directly** slow down guessing on leaked hashes.
- **Additional layer:** a pepper kept outside the database can add resilience when only the database leaks, but requires careful secret management and does not replace password hashing algorithms or salts.

## 9. Analysis Exercise

A system with 20,000 users stores `SHA256(salt || password)` with a unique 16-byte random salt per account. A manager says: "SHA-256 resists collisions well, and it has a salt, so even if the database leaks it will be hard to guess passwords."

Answer the following:

1. Which part of that statement is accurate, and what is missing?
2. Once an attacker knows a target `salt` and `digest`, do they need to find an arbitrary collision or a candidate matching the target's digest?
3. Why does the salt not make each SHA-256 computation expensive?
4. If two users both pick `123456`, what does a unique salt help with? What remains unsolved?
5. Why does replacing all SHA-256 hashes with Argon2id require the original password at user verification or reset time?

**Suggested answer:** Salts curb reuse of precomputed hash tables and hide when accounts share passwords, yet **SHA-256 still computes very quickly**; an attacker can run a dedicated dictionary attack using the leaked salt. They need a preimage for a target hash, not an arbitrary collision. The system should migrate to Argon2id or a suitable dedicated option, benchmark costs, and upgrade hashes when users verify their password or reset it.

### Quick Self-Check Questions

- Why is birthday-attack complexity `2^(n/2)` not a direct measure for evaluating safely stored passwords?
- If a password **different from the original** still verifies against the target hash, how will the system treat it?
- Why can a hash with a unique salt still be guessed offline?
- Can standalone HKDF replace Argon2id for password hashing? Why or why not?
- When does collision resistance become a central concern in another cryptographic protocol?

**Key point to remember:** Collision resistance is an important property of cryptographic hashes, yet **the direct objective when attacking leaked password hashes is finding an accepted candidate for the target account's hash**. Defending against offline guessing requires unpredictable passwords, unique salts, cost-configured password hashing, and hash-upgrade workflows—while protecting logins, recovery, and sessions with complementary security layers.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — principles for using password hashing, salts, peppers, and tuning cost.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106.html) — Argon2 specification and memory-hard design.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — requirements for passwords and authenticators.
- NIST, [FIPS 180-4 — Secure Hash Standard](https://csrc.nist.gov/pubs/fips/180-4/upd1/final) — foundations of SHA-2 cryptographic hash functions.
