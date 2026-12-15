# Preimage Resistance: Resistance to Inverting a Hash Function

## 1. Definition and Meaning

**Preimage resistance** is a security property of a cryptographic hash function: given only a target hash value **y**, an attacker must find it computationally infeasible to discover **any** message **x** satisfying:

\[
H(x)=y
\]

Here **H** is the hash function and **x** is a *preimage* of **y**. "Hard" refers to **computational cost** under a specific attack model, rather than claiming no such input exists or no one can succeed by guessing.

A cryptographic hash function transforms a variable-length message into a fixed-length bit string. For example, SHA-256 outputs **256 bits**. Computing forward from input to hash is efficient; there is no reverse decryption operation for a hash comparable to decrypting AES data with a key.

~~~text
Input x  -- hash function H -->  Hash value y
Knowing x: computing H(x) is easy.
Knowing only y: finding any x such that H(x) = y is hard.
~~~

**Inability to decrypt directly** differs from **inability to guess the input**. If an attacker suspects the input is a common password, they can try that string, hash it, and compare. This is the link between preimage resistance and password storage in the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module.

> **Learning objective:** Distinguish a hash function's preimage resistance from password protection against offline guessing, thereby understanding why salts, cost parameters, and dedicated password hashing algorithms such as Argon2id are necessary.

## 2. Why Do Hash Functions Lack a General Inverse?

A hash function with a fixed **n-bit** output has at most \(2^n\) possible output values, whereas there are infinitely many arbitrary-length input messages. By the pigeonhole principle, multiple messages must share the same hash output. Consequently, no unique, exact inverse operation can be constructed for all inputs.

However, **lacking a unique inverse does not automatically imply cryptographic security**. A function can be non-invertible yet trivial to find a preimage for. For example, a hypothetical function returning only the first byte of a message loses information, yet constructing a matching input is trivial.

For an ideal hash function with an n-bit output, given only a random digest and no exploitable structure, a generic preimage attack has a reference complexity of **order \(2^n\)** trials for a significant probability of success. This is an ideal-model assessment; actual time depends on the function, resources, and input conditions.

For SHA-256, the reference level for a *generic preimage attack* is around \(2^{256}\), an immense computational space. Yet you must not conclude that finding someone's **password** from a SHA-256 hash always requires that much work: human passwords typically belong to a small candidate set with a highly uneven distribution.

## 3. Preimage, Second-Preimage, and Collision Resistance

These three security properties have different starting points and objectives:

| Property | What the Attacker Has | Objective | Reference Generic Work Level |
| --- | --- | --- | --- |
| **Preimage resistance** | A target hash **y** | Find **x** such that \(H(x)=y\) | Order \(2^n\) |
| **Second-preimage resistance** | A specific message **x** | Find **x' distinct from x** with \(H(x')=H(x)\) | Typically order \(2^n\) in the ideal model |
| **Collision resistance** | Only knowledge of algorithm H | Find **any pair** **x distinct from x'** with the same hash | Order \(2^{n/2}\) via the birthday bound |

Here **n** is the output length in bits. For second-preimage resistance, specialized analyses apply to long messages or specific hash constructions, so the figures in the table are general estimates rather than guarantees for every scenario.

~~~text
Preimage:
  Given y                 -> Find x such that H(x) = y.

Second preimage:
  Given x                 -> Find x' != x such that H(x') = H(x).

Collision:
  Choose both x and x'    -> Find x != x' where H(x) = H(x').
~~~

Because collision attacks allow choosing **both** messages, the problem is fundamentally easier than finding a preimage for a fixed target hash. **Finding a collision does not automatically mean preimages can be found for arbitrary digests.**

~~~mermaid
flowchart TD
    A["Which property to evaluate?"] --> B{"What does the attacker know?"}
    B -->|"Only digest y"| C["Preimage: find x where H(x) = y"]
    B -->|"Known message x"| D["Second-preimage: find x' distinct from x"]
    B -->|"Chooses both messages"| E["Collision: find pair x and x'"]
~~~

### Is the Avalanche Effect Enough?

When flipping one input bit causes many output bits to change, the hash exhibits the *avalanche effect*. This is a useful property, yet **not sufficient proof of preimage resistance**. A hash looking random does not prove the input password is hard to guess.

## 4. Why Is SHA-256 Unsuitable for Storing Passwords Directly?

Suppose a system stores:

~~~text
password_hash = SHA256(password)
~~~

An attacker steals the database and knows the algorithm. They do not need to invert SHA-256. Instead, they test common passwords:

~~~text
Target hash = SHA256("123456")

Candidate     Compared to target hash
"password"    Mismatch
"qwerty"      Mismatch
"123456"      Match
~~~

SHA-256 is not "broken" here. The weakness is that **123456** is easily guessable, and SHA-256 is designed to compute **fast**, making bulk candidate testing inexpensive.

Three concepts must be separated:

- **Digest length:** SHA-256 returns 256 bits; SHA-512 returns 512 bits.
- **Password entropy:** unpredictability of the password given the attacker's knowledge and guessing strategy.
- **Cost to test one candidate:** CPU, memory, and time needed to check a guessed password.

If a secret is chosen uniformly from one million possibilities, its theoretical entropy is only about:

\[
H_{\mathrm{pw}}=\log_2(10^6)\approx19.9\text{ bits}.
\]

Hashing with SHA-256 **does not turn roughly 19.9 bits of entropy into 256 bits**. For human-chosen passwords, even the uniform random assumption fails: family names, keyboard patterns, common words, birth years, and previously breached passwords appear at high frequency.

**Technical conclusion:** SHA-256's preimage resistance for unpredictable inputs remains cryptographically sound; however, it does not satisfy **offline password guessing resistance** when applied directly to human-chosen passwords.

## 5. The Offline Attack Model

A critical scenario in protecting authentication data:

1. The attacker obtains a copy of the users table containing password hashes, possibly along with salts and parameters.
2. They know or deduce the hashing algorithm; secure design must never depend on hiding the algorithm name.
3. They generate a candidate password list from popular lists, dictionaries, patterns, and prior data breaches.
4. They compute the corresponding verification value for each candidate and compare against the stolen records.
5. Upon finding a match, they can attempt to log into the system or other services where the user reused the password.

~~~mermaid
flowchart LR
    A["Leaked hash record"] --> B["Read hash, salt, cost"]
    C["Password candidate"] --> D["Compute with matching function / KDF"]
    B --> D
    D --> E{"Result matches?"}
    E -->|"No"| F["Try another candidate"]
    F --> D
    E -->|"Yes"| G["Accepted password candidate"]
~~~

This is **offline password cracking**: every trial runs on the attacker's resources. Rate limiting, CAPTCHAs, and temporary account lockouts protect **online logins**, but cannot restrict the number of hashes computed offline after data has leaked.

In theory, a hash value can have multiple preimages. For a password verifier, if an alternate candidate is accepted by the verification function, it may suffice to spoof credentials. Still, with weak passwords and modern long-output hashes, the practical outcome is almost always **recovering the exact password the user chose**, rather than mounting an arbitrary collision attack.

## 6. What Does a Salt Help With—and What Does It Not?

A **salt** is a random value unique to each password hash creation. Records are created according to the model:

\[
\text{verifier}=\operatorname{PasswordKDF}(\text{password},\text{salt},\text{cost}).
\]

~~~text
An:   KDF("same-password", salt_A, cost) -> verifier_A
Binh: KDF("same-password", salt_B, cost) -> verifier_B

salt_A != salt_B  =>  verifier_A generally differs from verifier_B
~~~

Salts prevent reusing the same precomputed table across multiple accounts. Without salts, an attacker can build a hash list or **rainbow table** and reuse it across many databases using the same formula. When each record has a sufficiently long random salt, a table built for one salt cannot directly look up records with another salt.

However:

- Salts are **not secret**; they are normally stored alongside the hash.
- Salts **do not increase password entropy** and do not prevent guessing against an individual record once the attacker knows its salt.
- Salts **do not turn SHA-256 into a slow algorithm** or establish an appropriate cost level.
- Salts do not alter the definition of preimage resistance for SHA-256 itself.

Let the password hashing library generate an independent random salt per hash, typically at least around 128 bits per library design. Never substitute timestamps, usernames, sequence numbers, or a global constant for a salt. On password change or reset, generate a new salt; during verification, reuse the **stored salt**.

## 7. What Does a Password KDF Add Over a General Hash?

A **Key Derivation Function** (KDF) derives keys. **Password-based KDFs** process low-entropy inputs such as passwords with a salt and cost parameters to raise the effort required per guess.

| Algorithm | Role in Password Storage | Operational Notes |
| --- | --- | --- |
| **Direct SHA-256 / SHA-3** | Cryptographic hash targeting preimage resistance, but fast execution makes it unsuitable for checking bulk password guesses | **Do not use directly** as a password hash |
| **Argon2id** | Memory- and time-consuming password KDF allowing per-trial resource tuning | Typically preferred for new systems; benchmark memory, passes, and parallelism |
| **scrypt** | Memory-intensive KDF reducing parallel candidate-testing advantages | Configure appropriate cost parameters |
| **bcrypt** | Password hashing with a cost parameter scaling computational work | Common in legacy systems; note the ~72-**byte** input limit in many implementations |
| **PBKDF2** | KDF using many HMAC/PRF iterations to increase CPU cost | Useful for compatibility or compliance requirements; keep iteration counts updated |

Do not say "SHA-256 lacks preimage resistance, whereas Argon2id has it." SHA-256 has a very strong preimage-resistant design for appropriate inputs. **The difference for password storage** lies in per-candidate testing cost, forced resource consumption, and structured handling of salts and parameters.

When selecting **cost**, balance:

- Increasing offline guessing cost for attackers.
- Reasonable latency for legitimate users logging in.
- Peak RAM/CPU usage under high load, avoiding self-inflicted resource exhaustion against bursts of login requests.
- Ability to upgrade settings over time and verify legacy hashes with older parameters.

There is no single optimal cost across all systems; benchmark on real infrastructure, enforce appropriate resource limits, and use security-reviewed libraries.

## 8. Python Example: Why Weak Passwords Are Easy to Guess

This snippet only illustrates a fixed set of four candidates. It shows how **direct SHA-256** computations can verify a common password without needing a "hash decryption" operation. This is a lesson about **guessable inputs**, not secure password storage.

~~~python
import hashlib

weak_password = "123456"  # Simulated example; never use as a real secret.
target_hash = hashlib.sha256(weak_password.encode("utf-8")).hexdigest()

for candidate in ["qwerty", "password", "123456", "hello"]:
    candidate_hash = hashlib.sha256(candidate.encode("utf-8")).hexdigest()
    if candidate_hash == target_hash:
        print("Matching candidate:", candidate)
        break
~~~

Output:

~~~text
Matching candidate: 123456
~~~

The snippet neither measures cracking speed nor demonstrates a preimage flaw in SHA-256. It merely confirms a basic property: **when an attacker guesses the secret, they can verify the candidate immediately**. Storing with SHA-256 imposes no dedicated password hashing cost.

## 9. Example: Storing and Verifying with Argon2id

Python can use the **argon2-cffi** library, where `hash()` generates a salt and stores the algorithm, parameters, salt, and result in a single string. `verify()` parses the stored string and verifies the user-submitted password.

~~~python
# Install: pip install argon2-cffi
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher()  # Choose specific settings after benchmarking.


def create_password_record(password: str) -> str:
    # Store only the returned hash string, never the original password.
    return hasher.hash(password)


def verify_password(
    submitted_password: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        hasher.verify(stored_hash, submitted_password)
    except (InvalidHashError, VerificationError):
        return False, None

    # After successful verification, upgrade hash if settings changed.
    upgraded = (
        hasher.hash(submitted_password)
        if hasher.check_needs_rehash(stored_hash)
        else None
    )
    return True, upgraded
~~~

A real application flow will:

1. **Register or change password:** call `create_password_record()` and save the resulting string. The library creates a new random salt.
2. **Log in:** fetch the active hash and call `verify_password()`. On mismatch, return a generic error and do not issue a session.
3. **Upgrade settings:** if a new hash is returned, update the record with a version/concurrency check to avoid overwriting a simultaneous password change.
4. **Protect the login flow:** enforce TLS, rate limiting, MFA where suitable, anomaly detection, and never write passwords to logs.

`check_needs_rehash()` compares only against the library object's **current** settings; it does not know what is "strongest." Manage configuration intentionally and benchmark deliberately, avoiding accidental cost shifts when upgrading library versions.

## 10. Concepts Easily Confused with Preimage Resistance

| Concept | Role | What Must Not Be Inferred |
| --- | --- | --- |
| **Preimage resistance** | Hard to find an input from a given digest | Does not guarantee common passwords will not be guessed |
| **Collision resistance** | Hard to find any two inputs with the same hash | A collision does not imply inverting arbitrary digests |
| **Avalanche effect** | Small input changes usually flip many output bits | Does not by itself prove preimage difficulty |
| **Salt** | Curbs reuse of precomputed data across records | Does not need hiding; does not raise password entropy |
| **Pepper** | Additional secret managed separately from the database | Does not replace salts, cost, or strong passwords |
| **Symmetric encryption** | Allows key holders to decrypt data | Not the default mechanism for storing password verifiers |
| **Password hashing / KDF** | Verifies passwords by making each guess resource-intensive | Does not turn an easily guessable password into a strong secret |

A pepper can reduce damage if only the hash data leaks while the system-level secret stays safe. Yet peppers require dedicated key management, rotation, and recovery; do not assemble a custom scheme without vetted design review.

### Scenario Analysis

| System | Assessment |
| --- | --- |
| Stores `SHA256(password)` requiring only 8 characters | Vulnerable to dictionary attacks; 256-bit output cannot fix low entropy |
| Stores `SHA256(salt + password)` with unique salts | Better resistance to shared precomputed tables, but trials remain too fast |
| Uses Argon2id and unique salts while allowing `123456` | Cost raises trial expense, yet common candidates still have high match probability |
| Rehashes an already-compromised password at higher cost | Does not invalidate the leaked password; must change or revoke the secret |
| Long randomly generated password + suitably costed Argon2id | Combines input unpredictability with computational verification cost |

## 11. Pre-Deployment Checklist

- [ ] Distinguish preimage, second-preimage, and collision resistance when reading cryptographic documentation.
- [ ] Never assume "a password has 256 bits of entropy" merely because SHA-256 outputs a 256-bit digest.
- [ ] Never use SHA-256, SHA-3, MD5, or SHA-1 directly to store passwords.
- [ ] Prefer a vetted password KDF such as Argon2id; evaluate scrypt, bcrypt, and PBKDF2 based on concrete constraints.
- [ ] Let the library generate a unique random salt per hash and store full metadata for future verification.
- [ ] Benchmark computational cost and RAM/CPU usage under expected login load; maintain a plan to increase cost over time.
- [ ] Support long passwords/passphrases, reject breached or common passwords, and avoid relying solely on rigid character-composition rules.
- [ ] Verify hashes with the library API and handle errors safely without generating a fresh salt on each verification.
- [ ] Protect online logins with rate limiting, TLS, and MFA where appropriate.
- [ ] Prepare workflows for password changes, hash upgrades, and incident response if hash data is stolen.

## 12. Knowledge Self-Check

1. **What does preimage resistance require?** Given only a target digest, it must be computationally hard to find any input that produces that digest.
2. **How does preimage differ from second-preimage resistance?** Second-preimage starts with a specific message and seeks another message with the same hash; preimage starts only with the digest.
3. **Why does collision resistance generally scale at \(2^{n/2}\)?** Because the adversary chooses both messages and exploits the birthday effect.
4. **Why is `SHA256("123456")` still easy to crack?** The password is predictable from common lists and SHA-256 computes quickly.
5. **Does a salt add entropy to a password?** No; it makes each record's output distinct, preventing easy reuse of precomputed tables.
6. **What does Argon2id add for password storage over SHA-256?** A password KDF mechanism with salts and tunable time/memory cost.
7. **If an attacker already knows a password, is raising cost and rehashing enough?** No; that password must be changed or revoked and affected sessions addressed.

**Key takeaway:** Preimage resistance is an essential property of **cryptographic hash functions**, yet **resistance to password guessing** also depends on secret unpredictability and per-trial cost. Salts diminish precomputation advantages; Argon2id and other password KDFs make trials resource-intensive; login controls and password lifecycle management complete the defense layers.
