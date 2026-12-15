# Do not decrypt hashes: verifying passwords properly

## 1. Password verification is not password recovery

A user signs in with password `p`. In the database, the system stores only a **password hash** created at registration or password change. To tell whether the user entered the right password, the application **does not decrypt the hash back into the old password** and compare two strings. Instead, the application uses the **newly entered password as a candidate** and performs the verification operation matching the stored algorithm, salt, and cost.

Example:

```text
Registration:
  password = "a-sufficiently-long-passphrase"
  stored   = Argon2id.hash(password)  # Library generates salt automatically
  DATABASE STORES stored, NOT password.

Login:
  candidate = password just entered by user
  result    = Argon2id.verify(stored, candidate)
  If true:  proceed to MFA and create session per policy.
  If false: reject with a generic message.
```

The topic **"Do not decrypt hashes"** belongs to the **Password Verification** chapter, module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. This lesson helps distinguish password hashing from general encryption, understand candidate checking mechanics, handle salts/work factors, use verify APIs safely, and design login, change/reset, and hash upgrade flows resilient against offline guessing.

**Key takeaway:** password hashes are designed to **check a candidate**, not to **recover a secret**. If a product has a "resend current password" feature, review its storage design: a system properly storing only password hashes **cannot know the plaintext password to send back**.

## 2. Distinguishing hashing, encryption, and authentication codes

All of these concepts rely on cryptography, yet serve different purposes.

| Mechanism | Secret key to reverse data? | Password-related usage |
| --- | --- | --- |
| **Symmetric encryption** | Has a decryption key; holders of the right key can recover plaintext | Useful for data that must be read back; **should not be used to store passwords for login verification** |
| **Fast cryptographic hash functions (SHA-256, SHA-512)** | No corresponding decryption operation | Useful for integrity and other cryptographic constructions; **too fast when used directly for password storage** |
| **Password hashing (Argon2id, bcrypt, scrypt)** | No decryption operation; verified via candidate and stored hash | Includes salt and cost parameters to raise the price of every offline guess |
| **PBKDF2-HMAC** | A KDF deriving output from password, salt, iterations, and PRF; no password decryption | Can verify passwords if stored as a verifier with unique salt and appropriate iterations |
| **Keyed HMAC** | A MAC mechanism verifying messages with a secret key; not decryptable encryption | May appear inside PBKDF2 or a vetted pepper design; **does not replace a password KDF by itself** |

Saying a hash is "one-way" **does not mean** no matching input can ever be found from a hash. If the password is `123456`, an attacker can try `123456`, compute the corresponding hash, and observe a match. They **did not decrypt** the algorithm; they **guessed and checked**.

For a target hash, multiple input strings could in principle verify identically due to finite output space or implementation input handling. This does not change the workflow: to log in, an attacker only needs **a string accepted by the system**, not necessarily the exact original string.

### Why not use encryption to hold passwords?

Suppose a database contains `Encrypt(password, app_key)`. If an attacker obtains both the data and the decryption key, they immediately recover plaintext passwords without paying per-candidate guessing costs. With properly configured password hashing, a database leak remains a severe incident, yet an attacker generally must **test candidate passwords one by one**.

Encryption remains appropriate for application data that must be **recovered for use**; login passwords have no such requirement. When users forget a password, they must **reset** it, never **decrypt** it.

## 3. What does a verify algorithm do?

A standard password hash typically holds enough metadata to check a password previously generated under a specific configuration: algorithm name, version, cost, salt, and verification output.

Illustrative example of an Argon2id PHC-formatted string:

```text
$argon2id$v=19$m=65536,t=3,p=1$[salt-base64]$[digest-base64]
```

**This is a structural template, not a valid hash.** Where:

- `argon2id`: password hashing algorithm.
- `v=19`: corresponding Argon2 version.
- `m=65536`: memory cost in KiB, roughly 64 MiB for the entire hash operation.
- `t=3`: number of passes.
- `p=1`: number of parallel lanes for the hash operation.
- Salt section: random data from hash creation; **does not need to be secret**.
- Digest section: stored output for comparison.

When a user submits a candidate password, the library's verify API reads **the parameters inside the stored hash** to check it. This differs from taking the password, hashing it with the **latest configuration**, and comparing two full hash strings: different random salts cause two hash operations on the same password **to usually produce different strings**.

### Registration and login diagram

```mermaid
flowchart TD
    A["Registration: user sets password"] --> B["Check new password policy"]
    B --> C["Library generates salt + password hash with current cost"]
    C --> D[("Database stores hash and metadata")]
    E["Login: candidate password entered"] --> F["Fetch record by account"]
    D --> F
    F --> G["Verify API uses stored algorithm, salt, and cost"]
    G --> H{"Password valid?"}
    H -->|No| I["Generic rejection, safe logging, attempt limits"]
    H -->|Yes| J{"Hash needs upgrade?"}
    J -->|Yes| K["Create new hash from verified password and fresh salt"]
    K --> L["Update safely if old hash unchanged"]
    J -->|No| M["Continue MFA/session policy"]
    L --> M
```

### Right and wrong pseudocode

**Do not do this:**

```python
# Anti-pattern code: never run in a real system.
original = decrypt(stored_password_hash)  # There is no decrypt for Argon2id
if original == candidate:
    grant_session()

# Also wrong for algorithms using a new salt on every hash:
if argon2.hash(candidate) == stored_password_hash:
    grant_session()
```

**Right pattern:**

```python
if argon2.verify(stored_password_hash, candidate):
    continue_to_mfa_and_session_policy()
else:
    reject_authentication()
```

The code above illustrates the conceptual flow; malformed-hash error handling, attempt limits, and anti-leakage controls must be fully implemented for production.

## 4. Why are salt and work factor needed even without decryption?

An application using a fast cryptographic hash still "does not decrypt," yet that is **not enough** to protect passwords. You must account for an attacker who obtained a database copy and can test passwords **offline** on their own hardware.

| Defense layer | Role in the verification problem | What it cannot do |
| --- | --- | --- |
| **Per-hash random salt** | Separates records, prevents matching duplicate passwords and reusing precomputed tables | Does not turn raw SHA-256 into slow password hashing |
| **Work factor** | Increases CPU, rounds, and/or RAM per candidate guess | Does not make a common password hard to guess |
| **Strong, non-reused passwords** | Reduces likelihood that candidates appear early in guessing lists | Does not replace proper storage and verification |
| **Off-database pepper (optional)** | Adds an extra secret layer when only hashes leak and pepper remains safe | Does not replace salt/work factor; introduces key management and loss risks |
| **MFA, rate limits, session protection** | Limits account takeover through the online login flow | Does not directly stop an attacker from testing hashes against a stolen dump |

Example for two accounts choosing the same password:

```text
stored_A = Argon2id(password, salt_A, m, t, p)
stored_B = Argon2id(password, salt_B, m, t, p)

salt_A differs from salt_B
=> stored_A usually differs from stored_B
=> verify(candidate, stored_A) still must read salt_A
```

Thus, you **cannot** take a new hash with a new salt and compare it directly against the stored string to conclude the password is wrong. Use the `verify()` API, or for PBKDF2 with a carefully validated self-managed format, re-derive with the **old salt and iterations** and compare outputs via a safe comparison function.

### Algorithm selection comparison

| Algorithm | Verification approach | Characteristics and notes |
| --- | --- | --- |
| **Argon2id** | Verify API reading salt and `m,t,p` from hash | Memory-hard; generally preferred for new systems when available |
| **scrypt** | Re-derive using stored salt and `N,r,p`; compare verifier safely | Memory-hard; requires bounding RAM and input limits |
| **bcrypt** | `checkpw()` API reading salt/cost from hash | Common in legacy systems; many implementations enforce a **72-byte** input limit |
| **PBKDF2-HMAC-SHA256** | Recompute with historical salt, PRF, and iterations; `compare_digest` | Raises CPU cost but lacks memory hardness like Argon2id/scrypt |
| **Direct SHA-256** | Can be computed and compared, but **should never store passwords** | Far too fast against offline guessing even when salted |

No single work factor applies across all algorithms. Each configuration must be chosen based on actively maintained security guidance, **benchmarked against target hardware and concurrent load**, and stored with its parameters so older hashes remain verifiable.

## 5. Python practice: verify with Argon2id, never decrypt

In the example below, `argon2-cffi` is a dedicated library. It generates random salts during hashing and reads historical metadata during verification. Parameters are illustrative only; production services must benchmark before deployment.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: 64 MiB; benchmark before deployment
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def register_password(new_password: str) -> str:
    # Must enforce password policy beforehand: length, blocklist,
    # weak/breached passwords. Never log the password.
    return hasher.hash(new_password)


def verify_and_propose_upgrade(
    stored_hash: str, candidate_password: str
) -> tuple[bool, str | None]:
    try:
        # No decryption. Library reads salt and parameters from stored_hash.
        hasher.verify(stored_hash, candidate_password)
    except (VerificationError, InvalidHashError):
        return False, None

    # Runs only after successful verification.
    if hasher.check_needs_rehash(stored_hash):
        # Creates a new hash with a random salt and current cost.
        return True, hasher.hash(candidate_password)

    return True, None
```

Usage example:

```python
stored = register_password("Unique-Passphrase-For-Example!")

ok, new_hash = verify_and_propose_upgrade(
    stored, "Unique-Passphrase-For-Example!"
)
assert ok

wrong, _ = verify_and_propose_upgrade(stored, "wrong-password")
assert not wrong

stored_again = register_password("Unique-Passphrase-For-Example!")
assert stored != stored_again  # Usually differs due to random salt.
assert verify_and_propose_upgrade(stored_again, "Unique-Passphrase-For-Example!")[0]
```

**Why does a new hash differ from the old hash even for the same password?** Each hash generation uses its own random salt. Verification **does not directly compare two full hash strings**, instead using the data inside the old hash to check the candidate input accurately.

### Applying the result in a real system

- When returning `(False, None)`: do not issue a session; show a generic login error, log an appropriate security event, and enforce attempt limits.
- When returning `(True, None)`: the password is valid; still check MFA, account status, session risk, and other policies.
- When returning `(True, new_hash)`: the password is valid; the backend saves the new hash **via a conditional update** (ensuring the stored hash has not changed since it was read) or an appropriate transaction. Then proceed to additional authentication steps.
- If the stored hash is corrupted or uses an unsupported algorithm, do not brute-force arbitrary configurations. Handle via a verified support/reset channel.

The illustrative function omits database calls, concurrency controls, rate limits, MFA, and session management. Some application layers should distinguish **infrastructure errors** from **wrong passwords** for internal monitoring, while keeping external responses from leaking account details.

## 6. When you must derive manually to check: PBKDF2 example

A dedicated password hashing API usually integrates verification. When using **PBKDF2-HMAC-SHA256**, an application can store metadata and recompute the derived key from the candidate for comparison.

```python
import hashlib
import hmac
import secrets

ITERATIONS = 600_000  # Illustrative only; choose per guidance and benchmarks
DERIVED_BYTES = 32


def create_pbkdf2_record(password: str) -> dict[str, object]:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        ITERATIONS,
        dklen=DERIVED_BYTES,
    )
    return {
        "algorithm": "pbkdf2_hmac_sha256",
        "iterations": ITERATIONS,
        "salt": salt.hex(),
        "digest": digest.hex(),
    }


def verify_pbkdf2_record(
    candidate: str, record: dict[str, object]
) -> bool:
    try:
        if record["algorithm"] != "pbkdf2_hmac_sha256":
            return False
        iterations = int(record["iterations"])
        # Real systems need a list of supported legacy configs
        # and explicit resource limits; never trust client input.
        if not (100_000 <= iterations <= 2_000_000):
            return False

        salt = bytes.fromhex(str(record["salt"]))
        expected = bytes.fromhex(str(record["digest"]))
        if len(salt) != 16 or len(expected) != DERIVED_BYTES:
            return False

        actual = hashlib.pbkdf2_hmac(
            "sha256",
            candidate.encode("utf-8"),
            salt,
            iterations,
            dklen=DERIVED_BYTES,
        )
        return hmac.compare_digest(actual, expected)
    except (KeyError, TypeError, ValueError, UnicodeError):
        return False
```

`hmac.compare_digest()` avoids manual byte-by-byte comparison that exits at the first differing position; it **does not** turn PBKDF2 into encryption or eliminate other timing leak channels across the entire API.

This illustration focuses on the **verification workflow**. The hex encoding, iteration thresholds, and record representation are not a complete production configuration. Use trusted password hashing libraries/formats, strictly validate metadata, and preserve the ability to verify previously issued configurations.

## 7. Misconceptions and implementation mistakes

| Statement or handling pattern | Why is it wrong or incomplete? | Right approach |
| --- | --- | --- |
| "Decrypt the Argon2id hash to get the password and compare." | Password hashes have no corresponding decryption operation | `verify(stored_hash, candidate)` |
| "Re-hash the candidate with a new salt and compare both hash strings." | A new salt changes the hash string even when the password is right | Verify with the **stored** salt and parameters |
| "Hashing a password twice makes it reversible if you know the algorithm." | No; hash operations do not become reversible encryption | Distinguish **guessing** from **decryption** |
| "Since salts live in the database, leaking salts destroys all security." | Salts are designed to be non-secret | Protect via well-tuned KDF costs and hard-to-guess passwords |
| "SHA-256 isn't decryptable, so it's secure enough to store passwords." | A fast hash allows testing huge numbers of candidates offline | Properly configured Argon2id/scrypt/bcrypt/PBKDF2 |
| "If verify succeeds, issue a session immediately." | MFA, account status, session policy, and risk controls still apply | Separate password verification from **completing authentication** |
| "If the verify library returns an error, reset all accounts immediately." | Could just be a wrong password or single bad hash; do not break accounts over one error | Classify errors internally, return generic messages, and reset via verified channels when needed |
| "To raise cost, edit `t`/`iterations` directly inside old hashes." | A new hash must be computed from a known password; editing metadata breaks verification | Rehash **after valid login** or after reset |
| "MFA and rate limits stop attackers with a dump from guessing passwords offline." | Attackers do not need to call the API to test a stolen dump | Use strong KDFs, per-record salts, hard-to-guess passwords, **and** online defenses |

### Never turn verification into a recovery system

Some legacy products email "Your current password is..." or allow administrators to view original passwords. To do so, those products usually kept a readable copy of the password, **fundamentally altering the risk model**. A proper feature creates a **password reset** flow using a random, short-lived, single-use token over a verified channel. Do not reveal whether an email exists in the system solely through the reset response.

## 8. Handling legacy accounts, Unicode inputs, and hash upgrades

Not every record uses the current algorithm or cost. A long-running application may hold legacy bcrypt costs, PBKDF2-HMAC-SHA256 with low iterations, scrypt with older parameters, or custom SHA-256. To upgrade without locking users out:

1. **Identify trusted formats** from metadata or historical hash prefixes issued by the system. Never let the client choose the algorithm.
2. **Verify the candidate using the exact historical algorithm, salt, work factor, and input rules**. Do not reject old passwords against new password creation policies before verification.
3. **Only after verification succeeds**, re-hash the just-entered password with the current algorithm/cost and a fresh salt.
4. **Update atomically or conditionally** against the old hash value, avoiding overwriting a concurrent password change.
5. For accounts dormant for long periods, apply a **verified password reset** plan if legacy algorithms must be retired.

```mermaid
flowchart TD
    A["Receive login password"] --> B["Read hash type and historical metadata"]
    B --> C{"Legacy or current algorithm?"}
    C -->|Legacy| D["Verify with controlled legacy verifier"]
    C -->|Current| E["Verify with current library"]
    D --> F{"Password correct?"}
    E --> F
    F -->|No| G["Generic rejection, log event, and rate limit"]
    F -->|Yes| H{"Needs hash upgrade?"}
    H -->|Yes| I["Create new hash using verified password"]
    I --> J["Fresh salt, current cost/algorithm"]
    J --> K["Save via conditional update"]
    H -->|No| L["Keep hash unchanged"]
    K --> M["MFA and complete login policy"]
    L --> M
```

### Why can't old hashes be upgraded without the password?

Suppose the database only holds an old `bcrypt_hash`. To create a proper Argon2id hash of the **original password**, the application needs that exact password as input. It **cannot** take `bcrypt_hash` and "translate" it into `Argon2id(password)`. Computing `Argon2id(bcrypt_hash)` creates a verifier for the bcrypt hash string, **different from** a verifier of the original password; if the old hash leaked, an attacker could use it as an intermediate input.

### Compatibility cases to watch

- **Unicode:** UTF-8 representation, normalization (if any), whitespace, and combining characters must be handled consistently. Never silently `trim()`, lowercase, or strip accents from passwords.
- **Traditional bcrypt:** many libraries impose a 72-**byte** limit, not 72 characters; some versions silently truncate inputs while others raise errors. Legacy verification must respect the exact behavior at hash creation time.
- **Pepper:** if legacy verifiers used an external server-side secret pepper, verify with the exact key version; never fall back to dropping the pepper when the secret store fails. Rotation requires planning since old hashes cannot be re-keyed without the password.
- **Abnormal metadata:** never accept excessively large iterations/cost values not issued by the system, preventing malformed data from exhausting resources. Do not brute-force unbounded variations searching for some verification to return True.

## 9. Designing a secure login flow

Successful password verification is a **necessary**, not **sufficient**, condition for issuing a session.

### 9.1. Essential steps

```text
Receive login request over TLS
  -> enforce input size limits and anti-abuse controls
  -> look up account by identifier, avoiding existence leakage
  -> check password with corresponding verifier/metadata
  -> enforce attempt limits, analyze risk signals
  -> if valid: evaluate rehash + account status
  -> complete MFA / step-up requirements
  -> create secure session, protected cookies, timeout controls
  -> record audit event without password/hash/pepper
```

### 9.2. Error messages and timing

Do not return distinct messages like "email does not exist" vs "incorrect password" if they help attackers enumerate accounts. Use a generic response like "Invalid login credentials" while keeping infrastructure issues distinguished in internal logs.

When an account does not exist, the system may consider verifying against a **valid dummy hash** to narrow obvious timing gaps, but this must be **measured and resource-bounded**: never create a path allowing bots to force unbounded KDF work. Perfect uniform timing across every case is rarely realistic; the priority is reducing information leakage across the whole flow.

The verify API must handle malformed inputs and library failures safely; never return stack traces, full hashes, candidate passwords, or secrets in HTTP errors or logs.

### 9.3. Rate limiting, MFA, and DoS defense

For **online attacks**, multi-signal rate limiting, anomalous login monitoring, progressive delays, or step-up authentication curb bulk guessing. For **offline attacks**, direct protection comes from appropriately costed password hashing, per-record salts, and hard-to-guess passwords.

Argon2id/scrypt can consume substantial RAM per verification. Therefore, bound concurrent KDF executions, benchmark latency and memory under peak load, and never dynamically drop cost just because the server is busy. MFA—especially phishing-resistant methods where appropriate—reduces unauthorized access risk even if a password leaks.

## 10. Testing checklist and exercises

### Minimum test cases

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| V-01 | Register twice with the same password | Two hashes usually differ due to unique salts; both verify true |
| V-02 | Login with right password | Verification succeeds, yet **does not auto-issue session if MFA remains** |
| V-03 | Login with wrong password | Verification fails; no session issued, no hash or account info leaked |
| V-04 | Change password | New hash with fresh salt; old password no longer accepted after update |
| V-05 | Hash with legacy cost | Verifies using legacy cost; proposes rehash only after match |
| V-06 | Malformed hash/unknown algorithm | Safely rejected without unbounded work or internal error leakage |
| V-07 | Unicode password, spaces | Consistent encoding; no silent trim/truncation causing mismatches |
| V-08 | Legacy bcrypt with >72-byte input | Compatibility behavior tested; users not silently locked out |
| V-09 | Concurrent change/reset and rehash requests | Stale rehash never overwrites the new hash |
| V-10 | Bot sends repeated wrong logins | Rate limit/KDF quota takes effect; no CPU/RAM exhaustion |
| V-11 | User forgets password | Reset workflow, never resending or "decrypting" old password |
| V-12 | Pepper/KMS temporarily unavailable | Pepper not skipped, no session issued when verification is incomplete |

### Scenario exercise

A development team is migrating from `SHA256(salt || password)` to Argon2id. They propose three options:

**A.** "Since hashes aren't decryptable, salted SHA-256 as currently used is enough."

**B.** "At login, call `Argon2id.hash(candidate)` and compare the resulting string with `stored_hash`; if they differ, it's wrong."

**C.** "For old records, verify using historical algorithm and salt; if valid, create an Argon2id hash with a fresh salt, conditionally update, and continue to MFA."

Identify which proposal is sound and explain:

1. Why does A fail to protect well against offline guessing?
2. Why will B normally fail even when the user enters the correct password?
3. Why must C retain a temporary legacy verifier, and when can support be retired?
4. If old hashes already leaked and the password was guessed, does rehashing make that password secret again?
5. Why is a passing verify call only one part of completing authentication?

**Hint:** option **C** is the right migration path. Salted SHA-256 remains far too fast, while calling `hash()` normally generates a new salt so strings cannot be compared directly to stored hashes. Only successful verification allows creating a new hash from the real password, while MFA/rate limits/sessions defend other attack vectors. If a password was compromised, evaluate password reset/change and incident response; rehashing alone does not restore confidentiality to a leaked secret.

### Self-check questions

1. At login, what pieces of information does the system use from a stored Argon2id hash string?
2. Why does "a hash cannot be decrypted" not mean "an attacker cannot guess the password"?
3. Why does a random salt cause two `hash(password)` calls to normally return different strings?
4. How does Argon2id `verify()` differ at the API level from manual PBKDF2 derivation plus `compare_digest()`?
5. Can you simply edit `iterations` or `m,t,p` in metadata and call it a hash upgrade?
6. Why shouldn't "forgot password" be implemented as "view old password"?
7. When verification succeeds but MFA is incomplete, may the application issue a full session right away?
8. Which threat does rate limiting protect against, and when is CPU/RAM work from a password KDF required?

**Key points to remember:** **never decrypt hashes to verify passwords**. The system must evaluate the candidate password with the **stored algorithm, salt, and parameters**, check via a verify API or safe verifier comparison, and continue the authentication flow. Strong defense against offline guessing requires dedicated password hashing, unique salts, benchmarked costs, hard-to-guess passwords, and controlled hash upgrades; login systems also require MFA, rate limits, safe recovery, and session management.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — password hashing, salt, work factor, pepper, and algorithm upgrades.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — credential verification, error messages, abuse prevention, and MFA.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106.html) — Argon2 mechanisms and configuration parameters.
- IETF, [RFC 8018 — PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018.html) — PBKDF2 structure and derived output verification.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — authentication and password storage requirements.
