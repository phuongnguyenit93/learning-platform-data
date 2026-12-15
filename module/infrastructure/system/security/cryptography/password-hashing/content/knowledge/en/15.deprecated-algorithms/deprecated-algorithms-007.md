# Home-Grown Hashing Chains: Why You Should Not Chain Algorithms Yourself to Store Passwords

## 1. The Problem: A Long Processing Chain Does Not Mean Well-Protected Passwords

In a legacy project, developers uncover code used to store passwords:

```text
digest = SHA256(MD5(password) || salt)
digest = SHA256(digest)
digest = SHA256(digest)
...
Store digest in database.
```

The author explains: "We combined multiple algorithms and hashed many times. Surely that's safer than using just one hash." This is a **home-grown hashing scheme**: developers manually stitch together hash calls, concatenations, encoding tweaks, or loops instead of using a widely reviewed password hashing design.

The issue is not that every step in the chain is mathematically broken. The issue is that **there is no reliable basis to conclude the chain defends well against offline password guessing**, especially when salt generation, CPU/RAM cost, input formatting, and upgrade paths are not properly designed, tested, and maintained.

In the **Deprecated Algorithms** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the "Home-Grown Hashing Chains" lesson focuses on:

1. Recognizing common ad-hoc hash/KDF chaining patterns in legacy systems.
2. Distinguishing **fast hashes**, **decryptable encryption**, and **work-factored password hashing**.
3. Analyzing why stacking hash layers, static salts, or hardcoded peppers is insufficient.
4. Choosing replacement algorithms such as **Argon2id, scrypt, bcrypt, or PBKDF2** with proper salts and costs.
5. Planning **legacy hash verification, upgrading after valid login**, and protecting users during migration.

**Core message:** do not invent custom password formulas merely because they look multi-step or obscure. Use vetted password hashing APIs, store full metadata, and measure costs on real infrastructure.

## 2. What Forms Do "Home-Grown Chains" Take?

A home-grown chain does not have to be just a single `SHA256`. It can combine multiple individually valid primitives without an end-to-end security analysis.

| Conceptual Example | What the Author Expected | Issues to Check |
| --- | --- | --- |
| `MD5(password)` or `SHA1(password)` | Hashing means it is secure | Fast hash, no password-specific work factor; MD5/SHA-1 are also deprecated for many cryptographic uses |
| `SHA256(SHA256(password))` | Hashing twice must be stronger | Two SHA-256 passes still compute very fast, no unique salt |
| `SHA256^1000(password)` | Many loops stop brute force | Cost rises, yet custom formula easily lacks salts/metadata and is not memory-hard |
| `SHA256(MD5(password) || salt)` | Combining two algorithms beats one | An inner fast hash does not produce standardized password hashing |
| `SHA256(global_salt || password)` | Having a shared secret salt is enough | Static salt is not independent per hash; no work factor |
| `Base64(SHA256(password))` | Encoding output adds another layer | Base64 is merely data representation, adding negligible cryptographic work |
| `Encrypt(password, shared_key)` compared at login | Can decrypt to resend passwords | Compromised decryption key exposes original passwords; wrong goal for password hashing |
| `SHA256(email || password || "secret")` | Binds identity and secret string against guessing | Emails are predictable, literal secrets often leak with source code; input handling may be ambiguous |
| `SHA256(salt || bcrypt(password))` | Stacking algorithms for extra certainty | Breaks compatibility, adds complexity, risks storing intermediates and bypassing intended protections |

The notation `SHA256^1000(password)` in the table denotes applying SHA-256 repeatedly 1,000 times. It is a **counterexample for analysis**, not a recommended formula. Actual security also depends on details hidden by a one-line summary, such as where salts sit, byte formats, iteration counts, and verification checks.

### A Useful Question When Reading Legacy Code

Instead of asking "how many layers did we hash?", ask:

> If the database containing salts, parameters, and hashes is copied, how many candidate passwords per second can an attacker test with their hardware?

Not every system knows an attacker's exact hardware budget. Yet this question anchors evaluation in **offline guessing cost**, rather than mistaking formula obscurity for security.

## 3. Why Adding One or More Fast Hash Layers Is Not Enough

### 3.1. General Cryptographic Hash Functions Are Designed to Run Fast

SHA-256 suits many purposes such as integrity, HMAC building blocks, and cryptographic protocols, yet **standalone SHA-256 is not designed to slow down testing human-chosen passwords**. An attacker with a hash copy can evaluate SHA-256 in bulk on their own hardware.

Computing `SHA256` a thousand times raises theoretical cost over a single call, yet:

- The design still lacks large memory requirements like **Argon2id/scrypt**.
- Parts of custom code may be heavily optimized or parallelized on specialized hardware.
- Developers must independently get iteration counts, salt placement, data encoding, and format upgrades right; mistakes here rarely surface in basic login unit tests.
- Older execution paths or "compatibility" branches with lower cost may linger and become an easier target.

This **does not mean 1,000 SHA-256 passes cost the exact same as one pass**. Cost can increase; the point is that this is not the recommended way to build a strong, maintainable, auditable password KDF.

### 3.2. Chaining MD5, SHA-1, and SHA-256 Does Not Cure the Root Weakness

If the input is a weak password like `123456`, an attacker knowing the formula can feed `123456` through the exact same computation chain and match against the target hash. They do not need a SHA-256 collision or cryptanalysis to guess a common password.

MD5 and SHA-1 also have known **collision resistance** weaknesses in certain use cases. Yet a primary reason **not to use them for direct password hashing** remains: they are fast hashes lacking standard password-hashing work factors and salts.

A system using `SHA256(MD5(password))` may obscure to maintainers what is actually protected, yet **does not turn user-chosen passwords into high-entropy random inputs**.

### 3.3. Collisions and Password Guessing Are Different Problems

- **Collision:** finding *any two distinct inputs* yielding the same hash.
- **Targeted preimage:** given a known hash, finding *an input* producing that hash.
- **Password guessing:** testing a list of candidate passwords ordered by selection probability against a target account's hash.

An attacker who stole a database does not need a random collision between two arbitrary strings. They need a password the system accepts for a specific account. Hence even a function with strong collision resistance can be **unsuitable for password storage** if it allows testing candidates too rapidly.

## 4. Salts in Home-Grown Chains: Do They Still Help?

A **salt** is random data unique to each password hash creation, typically CSPRNG-generated and stored with the hash. It helps ensure two accounts with the same password **normally** produce distinct hashes, while hindering reuse of precomputed tables across records.

Common salt mistakes:

| Implementation Pattern | Issue |
| --- | --- |
| No salt | Exposes duplicate passwords; one candidate yields the same digest across accounts |
| Single static salt across the whole service | Still leaks duplicate passwords; makes reusing work across records easy |
| Using username/email as salt | Predictable, mutable, and not an independent random string |
| Generating salts with non-cryptographic RNG | Can be predicted or collide far more often than intended |
| Salted, yet using `SHA256(salt || password)` | Defeats some precomputation, yet **every guess stays fast** |
| Concatenating salt without explicit format/length | Risks input ambiguity, encoding bugs, and untested edge cases |

**Salts are not secrets.** If the database leaks, assume the attacker also has the salts. Security must still rest on hard-to-guess passwords and a password KDF with an appropriate **work factor**.

### A Pepper Does Not Save a Home-Grown Chain via "Formula Secrecy"

A **pepper** is an optional secret key stored **outside the database** and incorporated into verifier creation/checking. It can limit damage when *only* a database copy leaks while the secret stays safe. However:

- Peppers must be managed via a secret manager/KMS/HSM with key-rotation and key-loss recovery plans.
- Hardcoding a pepper in source code or placing it in shared database backups destroys isolation.
- If the pepper leaks, the system still relies on a strong password hashing algorithm, unique salts, and hard-to-guess passwords.
- Never ad-hoc concatenate `SHA256(password || pepper)` or `SHA256(pepper || password)` and treat it as a vetted keyed MAC. When a keyed transformation is required, use a properly evaluated HMAC and password KDF design.

A good design rule is **never add a pepper to conceal the fact that a weak KDF is being used**.

## 5. Work Factor, Memory Hardness, and Why to Use Standard Algorithms

Dedicated password hashing aims to make **checking each candidate password** resource-intensive. Key differences among options:

| Algorithm | Unique Salt | Tunable Cost | Nature |
| --- | --- | --- | --- |
| **Argon2id** | Yes | `m` (RAM), `t` (passes), `p` (lanes) | *Memory-hard*, generally preferred for new systems |
| **scrypt** | Yes | `N`, `r`, `p` | *Memory-hard*, raises CPU/RAM demands |
| **bcrypt** | Yes | `cost`, work scales exponentially as powers of 2 | Common in existing systems; watch the typical 72-byte input limit |
| **PBKDF2-HMAC** | Yes | `iterations` | Standard password-based KDF raising CPU work; not memory-hard |
| **Custom looped SHA-256** | Developer-dependent | Arbitrary round count | Not recommended for new systems |
| **Standalone MD5/SHA-1 or SHA-256** | Often absent, or manual salt concatenation | No standard password-hashing work factor | Do not use directly to store passwords |

Maintained password hashing libraries provide benefits beyond the core math:

1. Properly generating **random salts**.
2. Encoding **algorithm name, version, parameters, and salt** in an easily verifiable format.
3. Supporting **verify** without requiring password decryption.
4. Detecting **when a rehash is needed** as parameters age.
5. Providing analyzed designs and clearer documented limits than home-grown chains.

Not every Argon2id/scrypt/bcrypt/PBKDF2 configuration is automatically safe. Too low a cost still creates risk; too high an unbounded cost can trigger DoS on your own login servers.

### Why Not "Roll Your Own PBKDF2"?

PBKDF2 is not merely calling `HMAC_SHA256(password, salt)` in an arbitrary `for` loop. It specifies **block structure, a PRF, iteration counting, and XORing intermediate blocks** standardized in RFC 8018. Re-implementing something roughly similar yet non-standard makes systems hard to analyze and incompatible with other security libraries.

Call `hashlib.pbkdf2_hmac()` or an appropriate library's PBKDF2 API rather than hand-coding HMAC loops. Unless a concrete constraint mandates PBKDF2, consider a memory-hard choice like Argon2id.

## 6. When Home-Grown Chains Cause Compatibility and Security Bugs

### 6.1. Ambiguous Operation Order and Data Representation

These two formulas are **not equivalent**:

```text
SHA256(salt || password)
SHA256(password || salt)
```

Similarly, concatenating character strings before UTF-8 encoding differs from concatenating normalized bytes. A legacy app might automatically `trim()`, lowercase, strip Vietnamese diacritics, or apply Unicode normalization during hash creation without applying it during verification.

Example of passwords with leading/trailing spaces:

```text
Password A = " mot-passphrase"
Password B = "mot-passphrase"
```

If one code path calls `trim()` while another does not, users may be able to log in with two distinct strings or get locked out after an application update.

**Do not silently "fix" legacy hash input rules** before putting a compatibility plan in place. During upgrade, verify strictly using the historical method that created the hash; only after the password is verified validly can a new hash be created under current policy.

### 6.2. Truncation, NUL Bytes, and Password Pre-Hashing

Specifically with **traditional bcrypt**, many implementations only process up to **72 bytes** of password input. Home-grown setups run into risks when:

- Truncating user strings before hashing without raising an error.
- Passing raw binary output of another hash into a bcrypt API whose NUL-byte handling differs across old library versions.
- Using `bcrypt(SHA256(password))` with hex- or Base64-encoded outputs without evaluating preprocessing and purpose isolation.
- Upgrading from a library that silently truncates at 72 bytes to one that rejects oversized inputs, locking out previously valid long passwords.

A notable issue with **pre-hashing passwords with a fast hash before bcrypt** is that if the intermediate hash becomes known from elsewhere, an attacker can test **that intermediate input directly** against the bcrypt verifier without knowing the original password. This risk is often discussed as *password shucking* in unkeyed pre-hashing designs.

Not every form of pre-hashing is forbidden in all architectures, yet it **must never be an improvised formula**. If you need to overcome bcrypt's input limit, prefer migrating to password hashing with native long-input support, or use a vetted keyed preprocessing design with explicit secret management.

### 6.3. Writing Custom Verifier Comparisons

Do not write a loop that exits on the first mismatched byte to compare hashes. When using KDF APIs returning raw bytes, libraries usually offer **timing-aware comparison** such as Python's `hmac.compare_digest()`. Still, safe comparison alone is insufficient if the login API leaks account existence via messages, status codes, or large latency differences.

Use the **password hashing library's verify API whenever possible**, minimize raw-digest handling, and protect the entire authentication flow.

## 7. Risk Analysis When Discovering Home-Grown Formulas in Real Systems

Before replacing legacy code, determine precisely what was deployed. Never read one function and conclude all accounts share one formula: long-lived systems often span multiple versions, platforms, encodings, and prior migrations.

### Minimum Information to Gather

| Question | Why Know It? |
| --- | --- |
| What versions of algorithms/chains were ever deployed? | Verifies historical hashes accurately, prevents locking out users |
| How were salts generated, how long, and where stored? | Identifies reuse, predictability, and missing salts |
| Are any peppers/secrets outside the DB or bundled in backups? | Assesses leak boundaries and recovery capability |
| Did iteration counts or hash formats change across app versions? | Selects compatible verifiers and cost ceilings |
| How were Unicode/encoding/truncation handled for passwords? | Prevents login outages when switching libraries |
| Were hashes leaked in past incidents? | Determines whether password resets or broader incident response is needed |
| How will long-inactive accounts be handled? | Cannot wait indefinitely for login-time rehashing |

### Prioritization Matrix

| Indicator | Typical Risk Level | Appropriate Response |
| --- | --- | --- |
| Plaintext passwords or reversible encryption for verification | Very high | Isolate, assess data exposure, switch to dedicated hashing; reset where needed |
| Unsalted `MD5(password)` / `SHA1(password)` | Very high | Prioritize migration, incident investigation, and reset planning |
| `SHA256(salt || password)` with random salt | Still concerning | Improves precomputation resistance, yet offline guessing remains fast; move to password KDF |
| Multi-round fast hash with custom parameters | Cannot rely on round count for assurance | Assess cost, keep scoped legacy verify, migrate to standard KDF |
| Standard KDF with outdated cost or non-unique salt | Depends on config and scope | Increase cost, generate fresh salts via rehash; consider reset policy |
| Argon2id/scrypt with unique salt and benchmarked cost | Stronger under DB-leak model | Maintain benchmarks, refresh config, and keep login defenses |

Do not equate "deprecated algorithm" with "every hash is guaranteed cracked." Practical assessment considers **password guessability, salt handling, parallelizability, work factor, and what information an attacker possesses**.

## 8. Migration Plan: Avoiding User Lockouts

If an application stores a home-grown chain, **you cannot convert all old verifiers into standard Argon2id verifiers of the same passwords without knowing the users' passwords**. Hashes are one-way by design; having only the old hash does not provide the input needed to compute a true new hash.

A common plan is **upgrade after valid verification**:

```mermaid
flowchart TD
    A["User enters password"] --> B["Read stored algorithm / format"]
    B --> C{"Which format?"}
    C -->|Legacy| D["Verify using audited historical formula"]
    C -->|Current Argon2id| E["Verify using Argon2id library"]
    D --> F{"Password valid?"}
    E --> F
    F -->|No| G["Generic response + rate limit"]
    F -->|Yes| H{"Hash needs upgrade?"}
    H -->|Yes| I["Create Argon2id hash from just-verified password"]
    I --> J["Fresh salt + current parameters"]
    J --> K["Update atomically if old hash unchanged"]
    H -->|No| L["Keep current hash"]
    K --> M["Proceed to MFA and session controls"]
    L --> M
```

### Implementation Sequence

1. **Inventory deployed legacy formats**; define clear identifiers and document formulas. Never guess algorithms by digest length alone when variants may share lengths.
2. **Write a compatible legacy verifier**, tightly bounding inputs, round counts, and historical encoding. Use this code **only to verify**, never to create hashes for new accounts.
3. **Select the current algorithm**: prefer Argon2id if available; scrypt is another memory-hard choice; bcrypt/PBKDF2 work when compatibility mandates them and they are properly configured.
4. **Benchmark** CPU/RAM costs and concurrent verification load. Store algorithm, version, salt, and parameters with the hash.
5. **New registrations/changes/resets use only the current algorithm**. After a successful legacy login, compute the new hash with a fresh salt and perform a conditional update to avoid overwriting concurrent changes.
6. **Track remaining legacy accounts** by version. Plan for long-inactive accounts, including password resets via verified channels when needed.
7. **Respond if hashes leaked**: rehashing afterward does not invalidate a password an attacker already learned. Evaluate resets, sessions, MFA, password reuse scope, and incident notifications.

### Do Not "Wrap" Old Hashes and Call Migration Complete

For example:

```text
new_hash = Argon2id(old_sha256_hash, new_salt, new_cost)
```

This can raise the cost of checking **old_sha256_hash** in certain models, yet **is not equivalent to `Argon2id(password)`**. If the old hash value ever leaked, an attacker can treat **the old hash as a valid input to check**; the outer algorithm does not restore secrecy to the original password. This may serve as a transitional measure only under strict threat analysis, **not as a substitute for standard migration**.

## 9. Python Example: Controlled Legacy Verification, Then Upgrade to Argon2id

This example intentionally simulates a legacy formula **that should not be used for new passwords**:

```text
legacy_digest = SHA256 iterated 1000 times, starting from salt || UTF8(password)
```

The goal is **not to teach building home-grown chains**, but to illustrate **reading an existing legacy format**, verifying it accurately once, and replacing it with Argon2id.

```python
import hashlib
import hmac

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# Recognize only one precisely inventoried legacy version.
LEGACY_ALGORITHM = "legacy_sha256_1000"
LEGACY_ROUNDS = 1000
MAX_PASSWORD_BYTES = 4096

argon2 = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: 64 MiB, illustrative only; needs benchmarking
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def verify_legacy(stored: dict[str, str], password: str) -> bool:
    """Only for checking historical hashes; never create new hashes."""
    if stored.get("algorithm") != LEGACY_ALGORITHM:
        return False

    try:
        password_bytes = password.encode("utf-8")
        if len(password_bytes) > MAX_PASSWORD_BYTES:
            return False

        salt = bytes.fromhex(stored["salt_hex"])
        expected = bytes.fromhex(stored["hash_hex"])
        if len(salt) != 16 or len(expected) != 32:
            return False

        current = salt + password_bytes
        for _ in range(LEGACY_ROUNDS):
            current = hashlib.sha256(current).digest()

        return hmac.compare_digest(current, expected)
    except (KeyError, ValueError, TypeError, UnicodeError):
        return False


def verify_and_propose_upgrade(
    stored: dict[str, str], candidate: str
) -> tuple[bool, dict[str, str] | None]:
    """Returns an upgraded hash for the database layer to apply safely."""
    algorithm = stored.get("algorithm")

    if algorithm == LEGACY_ALGORITHM:
        if not verify_legacy(stored, candidate):
            return False, None
        # Only after the legacy password verifies successfully.
        return True, {
            "algorithm": "argon2id",
            "password_hash": argon2.hash(candidate),
        }

    if algorithm == "argon2id":
        try:
            argon2.verify(stored["password_hash"], candidate)
            if argon2.check_needs_rehash(stored["password_hash"]):
                return True, {
                    "algorithm": "argon2id",
                    "password_hash": argon2.hash(candidate),
                }
            return True, None
        except (KeyError, InvalidHashError, VerificationError):
            return False, None

    # Never silently try multiple algorithms when metadata is unclear.
    return False, None
```

**Limitations of this example:**

- `verify_legacy` must **match identically** the rules emitted by the legacy system. If in reality the salt sits at the end, inputs were trimmed, passwords used UTF-16, hashes encoded hex strings rather than raw bytes, or round counts differed, this example will fail to verify. Never guess—confirm from reliable historical specifications/behavior.
- Stored data must be parsed and bounded against a trusted schema; never accept arbitrary `algorithm`, `salt`, or round counts from user requests.
- The login flow must enforce **rate limits**, concurrency caps, MFA, safe logging, and generic anti-enumeration error responses; the sample covers only verification and rehashing.
- Given `(True, upgraded_record)`, the DB layer must update **conditionally on the old version/hash** or via a transaction so it does not overwrite a concurrent password change. Never issue a session before completing all required security checks.
- For systems with multiple historical formats, each format needs a tested verifier and a clear sunset date. Never keep weak legacy logic around indefinitely without a removal roadmap.
- Even with `compare_digest`, API-wide security must consider timing differences, account-existence disclosures, and branch latency controls.

### Why Doesn't the Example "Bump" 1,000-Round SHA-256 to 10,000 Rounds?

If you change the iteration count in verification code without updating stored hashes, valid users cannot log in. If you merely wrap the old verifier or alter metadata, you fail to produce a valid new hash from the password. Changing algorithms should rely on the **user-supplied and verified password**, or a protected reset flow.

## 10. Reviewing the Full Login Flow Post-Migration

Even once all accounts run on Argon2id, the system still needs complementary controls:

| Stage | What to Do | Common Pitfalls |
| --- | --- | --- |
| Registration | Block common/breached passwords, encourage unique passwords, use current Argon2id/salt/cost | Continuing to emit legacy hashes for "compatibility" |
| Login | Verify per stored format, rate limit, generic errors, MFA, and monitoring | Letting clients choose algorithm/cost; leaking accounts via error codes |
| Upgrade | Rehash only on valid verify, generate fresh salt, update atomically | Overwriting hashes from concurrent password changes |
| Password change | Re-authenticate when appropriate, use current algorithm | Retaining old passwords in logs or message queues |
| Forgot password | Random, short-lived, single-use reset tokens over verified channels | Attempting to decrypt passwords or sending default passwords |
| Database breach | Scope weak/leaked hashes, evaluate resets, sessions, and password reuse | Upgrading hashes alone and concluding old passwords pose no risk |
| Operations | Benchmark CPU/RAM, cap concurrent KDF tasks, track legacy hashes | Overly high cost causing DoS, or auto-lowering cost under load |

### Scenario: Three-Layer Chain in a Learning Platform

A learning platform from years ago stores:

```text
stored = SHA256( SHA1(password) || salt_static )
```

Operations wants to "boost security immediately" by changing the formula to:

```text
stored_new = SHA256( SHA256(stored) )
```

Before agreeing, check:

1. Is the salt random per account, or a single static value?
2. Could the legacy hash step be guessed rapidly on a dump? Do two extra SHA-256 passes materially change testing cost on dedicated hardware?
3. If an attacker already obtained the old `stored` value, does wrapping it with extra hashes make them "lose" the captured value?
4. Why build a controlled legacy verify flow, rehash to Argon2id after valid login, and reset accounts that never log in?
5. If signs of database compromise exist, how should session/MFA handling and password-change requirements be evaluated?

**Hint:** the chain lacks unique salts and a proper KDF work factor. Wrapping with extra hashes neither fully mitigates exposure of weak passwords nor matches migrating to standard password hashing. Inventory the records, switch new hash creation to Argon2id, verify legacy records in a controlled manner, strengthen additional authentication factors, and run incident response matching real scope.

## 11. Checklist and Self-Check Questions

### Checklist When Auditing Authentication Code

- [ ] Never stitch MD5/SHA-1/SHA-256 or Base64 together into a "new password hashing algorithm."
- [ ] Never rely on hiding the formula or hardcoding a pepper as the primary barrier.
- [ ] Generate a CSPRNG salt **unique per hash**; never use a global salt or username as salt.
- [ ] Use Argon2id/scrypt/bcrypt/PBKDF2 via trusted libraries, storing algorithm and cost with the hash.
- [ ] Benchmark CPU/RAM and concurrent login load; never pick costs arbitrarily.
- [ ] Never silently truncate passwords, alter Unicode/encoding, or mishandle NUL bytes.
- [ ] Give legacy records clear identifiers; keep legacy verifiers tightly scoped with a deprecation roadmap.
- [ ] Rehash only after valid verification, using a fresh salt and conditional update.
- [ ] Never log passwords, secret peppers, reset tokens, or sensitive intermediates.
- [ ] Enforce rate limits, MFA, session protection, and secure reset tokens.

### Self-Check Questions

1. Why is `SHA256(SHA256(password))` unsuitable password hashing for new systems?
2. If you manually loop SHA-256 10,000 times, what design and operational risks remain?
3. How does a salt differ from a pepper, and why does a shared static salt fail the goal of unique salts?
4. Why does combining MD5 and SHA-256 fail to turn `123456` into a hard-to-guess secret?
5. What can go wrong if a legacy system calls `trim()` on passwords while a new library does not?
6. When can pre-hashing with a fast hash before bcrypt create a *password shucking* risk?
7. Why can't all legacy hashes be converted into proper Argon2id hashes using only stored digests?
8. In a database breach, why doesn't a stronger new hash undo the fallout of old passwords already guessed?
9. How do the roles of salt, work factor, memory hardness, rate limiting, and MFA differ?
10. How must a migration program handle accounts that remain inactive for long periods?

**Key takeaway:** chain length and the number of algorithm names do not prove password storage is secure. **Home-grown chains** commonly miss one or more critical requirements: unique random salts, appropriate CPU/RAM cost, versioned formats, input controls, and verifiable upgrades. Replace them with **dedicated password hashing**, preferring Argon2id where appropriate, keeping legacy verification during a controlled transition window, and defending the full login and recovery lifecycle.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — password storage algorithms, work factors, salts, peppers, and legacy migration.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — protecting authentication flows, brute-force resistance, and session management.
- MITRE, [CWE-916: Use of Password Hash With Insufficient Computational Effort](https://cwe.mitre.org/data/definitions/916.html) — weakness model for low-cost password hashes.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106.html) — Argon2 design and memory hardness.
- IETF, [RFC 8018 — PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018.html) — PBKDF2 and password-based key derivation parameters.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — guidance on password protection and authentication.
