# Salt and Argon2: Creating, Storing, and Verifying Password Hashes

## 1. The Role of Salt in Argon2

**Argon2** is a family of password-based key derivation functions designed to raise the cost of guessing passwords. In authentication systems, the **Argon2id** variant is typically preferred because it combines characteristics of Argon2i and Argon2d. Every time a password hash is generated, Argon2 takes a **salt** as an input alongside the password and algorithm parameters.

A **salt** is a random byte sequence generated freshly for **each password hash**, stored alongside the hash, and reused with that exact value during verification. Salt is not a secret. Two users choosing the exact same password will still generally produce two different Argon2id hashes because their salts are independent.

This lesson, **"Salt and Argon2,"** belongs to the **Argon2** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The overall goal is to store and verify passwords safely against offline guessing, distinguish password hashing from general-purpose encryption, compare Argon2id, bcrypt, scrypt, and PBKDF2, and practice using salts, tuning computational cost, upgrading hashes, and protecting the login flow. This lesson focuses specifically on how **Argon2 actually accepts, stores, and uses salts**.

After this lesson, you will be able to:

- Explain why Argon2id needs a unique random salt rather than a fixed salt, username, or timestamp.
- Read an Argon2id PHC hash string to identify the salt and `m`, `t`, `p` parameters.
- Use `hash` and `verify` APIs so the library manages salts properly.
- Know when to preserve the existing salt during verification and when to generate a new salt for replacement hashes.
- Recognize the limits of salting: it reduces computation reuse, but does not compensate for weak passwords or overly low Argon2id parameters.

## 2. Why Does Argon2id Need a Unique Salt for Every Hash?

A hash function is deterministic: identical inputs, algorithm, and parameters produce identical outputs. If every account were hashed with the same salt, users sharing the same password would still produce matching hashes, and an adversary could leverage the same computation to test multiple accounts at once.

Argon2id uses salts to distinguish hashing operations:

```text
User A:
  password = "demo-password"   salt = random_salt_A
  hash_A   = Argon2id(password, random_salt_A, m, t, p)

User B:
  password = "demo-password"   salt = random_salt_B
  hash_B   = Argon2id(password, random_salt_B, m, t, p)

When salt_A differs from salt_B, hash_A and hash_B normally differ.
```

These strings are illustrative only, not passwords for real use. Salting reduces the advantage of *precomputation* (precomputed lookup tables) and forces an adversary to run the corresponding Argon2id computation for each record's salt. When an authentication table is stolen, the adversary usually obtains both the salt and the hash. They can still test a candidate password by running Argon2id again with that public salt.

| Scenario | Static or shared salt | Unique random salt |
| --- | --- | --- |
| Two accounts with the same password | May produce identical hashes if parameters also match. | Generally produce different hashes. |
| One candidate tested across many accounts | Can reuse a shared KDF computation with the same salt and parameters. | Must compute separately for each target record's salt. |
| Precomputed tables for a known salt | Can be valuable for accounts sharing that salt. | Cannot be applied directly to other random salts. |
| A weak password like `123456` | Can be guessed very early. | **Can still be guessed very early**; Argon2id only raises the cost per attempt. |

**Salt does not add secret entropy to the password** once an adversary has obtained the hash record. Guessing resistance still depends on password unpredictability and the Argon2id computation cost.

## 3. Salt Is an Input to the Argon2 Algorithm Itself

Argon2 does not expect an application to manually build `salt || password` and pass it into SHA-256. Salt is a **first-class input defined in the algorithm**; an Argon2 implementation accepts the salt, password, and configuration, then processes them according to Argon2's design.

Conceptually:

```text
                  +-----------------+
Password -------->|                 |
Random salt ----->|    Argon2id     |----> Tag / derived hash
m, t, p --------->|                 |
                  +-----------------+
```

By Argon2's design, inputs such as password, salt, parameters, version, and optional inputs feed into the initialization step prior to memory computation. Argon2 also defines optional inputs for an extra secret and associated data, though **not all high-level APIs expose them**. Do not assume you can supply a pepper simply by concatenating an arbitrary string onto the salt.

Three commonly seen cost parameters:

| Symbol | Role | Illustrative example |
| --- | --- | --- |
| `m` | Total working memory budget of an Argon2 execution, usually in KiB. | `65536` KiB = 64 MiB. |
| `t` | Number of passes, also called time cost. | `3` passes. |
| `p` | Parallelism (number of lanes). | `1` lane. |
| `salt` | Unique random data for the hash operation. | 16 random bytes. |

The salt value is not a work factor: changing the salt from one random string to another **does not directly increase** the CPU or RAM of an Argon2id call with the same parameters. Conversely, increasing `m` or `t` makes each attempt costlier, though it also consumes more login-server resources.

### Argon2i, Argon2d, and Argon2id

- **Argon2d** uses data-dependent memory accesses, fitting certain hardware-resistance models, though side-channel risks must be considered when processing secret data.
- **Argon2i** uses data-independent memory access patterns, focusing on reducing certain side-channel leaks.
- **Argon2id** combines both characteristics and is typically the choice for password hashing in login applications.

All three variants use salts in the same manner. Adding a salt does not turn Argon2d into Argon2id; you must explicitly select the proper variant and library during implementation.

## 4. Generating Salts: Randomness Source and Length

Salts must be generated using a **cryptographically secure pseudorandom number generator** (CSPRNG). With `argon2-cffi`, the library automatically generates a salt each time `PasswordHasher.hash` is called; this reduces the risk of accidentally reusing an application-managed salt.

RFC 9106 allows a minimum salt length of **8 bytes**; in modern password hashing designs, using **16 random bytes (128 bits)** is a common practical choice that yields a negligible collision probability. Always adhere to the requirements and bounds of the library in use.

If demonstrating how to generate random bytes at the application layer:

```python
import secrets

salt = secrets.token_bytes(16)
assert len(salt) == 16
```

With a high-level API that generates salts automatically, **you do not need to generate salts manually like the snippet above**. Use manual salt generation only when a specific API or integration format genuinely requires it.

**Unsuitable** ways to construct a salt:

- Hardcoding a constant salt in source code or a global configuration variable shared across all accounts.
- Using email, username, user ID, or date of birth as a salt; those values are guessable, mutable, or non-unique.
- Using a timestamp, sequential counter, or `random.random()` instead of a CSPRNG.
- Generating one salt at service startup and reusing it for all registrations.
- Copying the old hash's salt when creating a new hash merely to save work.

### Does Salt Need to Be Secret?

**No.** The salt can sit directly inside the hash string stored in the database. The secret that must be protected is the **original password**, not the salt. A **pepper** can serve as an optional additional secret under a dedicated design, but it must be managed separately from the hash database and cannot replace a salt.

Because salts are public does not mean the authentication table can be exposed freely: leaking hashes and salts still enables offline guessing, particularly when users pick common passwords or the system uses low costs.

### Probability of Two Independent Salts Colliding

If `q` salts are generated independently, each consisting of `b` uniformly random bits, the probability of at least one matching pair of salts when the probability is small can be estimated as:

\[
P(\text{salt collision}) \approx \frac{q(q-1)}{2^{b+1}}.
\]

For one billion independent 128-bit salts, the estimated probability is roughly `1.47 × 10^-21`. This calculation assumes an ideal random source, **not a guarantee that an actual CSPRNG cannot malfunction**. More important is using a cryptographic random source correctly and avoiding deliberate salt reuse.

## 5. Where Does the Salt Reside in an Argon2id Hash String?

Many libraries store Argon2id hashes as self-describing **PHC strings** containing algorithm name, version, cost parameters, salt, and hash output:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_encoded>$<hash_encoded>
```

| Field | Meaning |
| --- | --- |
| `argon2id` | Argon2 variant used. |
| `v=19` | Argon2 version corresponding to version `0x13`. |
| `m=65536,t=3,p=1` | Cost parameters used when creating the hash. |
| `<salt_encoded>` | Encoded text representation of the salt, typically unpadded Base64 per the PHC format. |
| `<hash_encoded>` | Encoded derived output value; contains no decryptable original password. |

Items in `<...>` are placeholders, not usable hash strings. A 16-byte salt encoded in unpadded Base64 typically occupies **22 characters**. The length of the encoded salt string is not the raw byte length of the salt.

Be careful to distinguish:

- **16-byte salt**: random data participating in the Argon2id computation.
- **32-byte tag/hash**: configured derived output length, not salt length.
- **`m=65536` KiB**: working memory budget during hash computation, not the storage size of the hash string in the DB.

With high-level libraries, store the **entire PHC string** returned by the API, avoiding slicing or assembling malformed segments. For log analysis or metrics, you may inspect algorithm/cost metadata without placing full salts and hashes into logs.

## 6. Practicing with `argon2-cffi`: Library-Managed Salts

The example below uses `argon2-cffi` and Argon2id. The values `m=64 MiB`, `t=3`, `p=1` are **illustrative only** and must be benchmarked on a real system before production operation.

```python
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=64 * 1024,  # KiB: 64 MiB
    parallelism=1,
    hash_len=32,             # Derived hash length
    salt_len=16,             # Salt length, auto-generated by library
)


def create_password_hash(password: str) -> str:
    return hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        return hasher.verify(stored_hash, password)
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False


demo_password = "example-only-not-for-use"
first_hash = create_password_hash(demo_password)
second_hash = create_password_hash(demo_password)

# Each hash() call generates its own salt, so hash strings normally differ.
assert first_hash != second_hash
assert verify_password(demo_password, first_hash)
assert verify_password(demo_password, second_hash)
assert not verify_password("incorrect-demo", first_hash)
```

In this example:

1. `create_password_hash` does not pass a salt manually; `PasswordHasher.hash` creates a fresh random salt.
2. `stored_hash` embeds the salt alongside the algorithm and parameters used at creation.
3. `verify` reads the salt and parameters from `stored_hash`, then checks the submitted password.
4. Two hashes of the same password **normally differ** due to new salts; `verify` still recognizes the valid password for each record.

Use test passwords only in learning environments. In real applications, never record passwords, peppers, login tokens, or full hashes in logs, tracing, analytics, or error messages.

### Why Not Rehash with a New Salt and Compare Strings?

A common mistake:

```python
# WRONG: calling hash() generates a new salt, so this string normally differs from stored_hash.
wrong_result = (hasher.hash(password_from_login) == stored_hash)
```

Even when the user enters the right password, a fresh salt makes the hash strings differ. The right approach is:

```python
# RIGHT: verify() reads and uses the salt from stored_hash.
password_is_correct = hasher.verify(stored_hash, password_from_login)
```

In a real application, call `verify` inside appropriate error handling as shown earlier, because an incorrect password or malformed hash can raise an exception from the library.

Never manually decode the Base64 salt and call `hash` with a manual salt just to check a match: the `verify` API already handles that using proper structure parsing and the library's verification mechanism.

## 7. Low-Level Practice: When Must You Pass a Salt Directly?

Some specialized integrations require the low-level Argon2 API, such as working with a legacy data format or a custom key derivation protocol. This API lets you pass salt bytes directly, while placing full responsibility on you for generation, storage, parameter matching, and data handling.

Educational example with `argon2.low_level.hash_secret_raw`:

```python
import secrets
from argon2.low_level import Type, hash_secret_raw

password = b"example-only-not-for-use"
salt = secrets.token_bytes(16)

derived = hash_secret_raw(
    secret=password,
    salt=salt,
    time_cost=3,
    memory_cost=64 * 1024,
    parallelism=1,
    hash_len=32,
    type=Type.ID,
)

# Store salt, parameters, variant, version, and derived together in one record.
# derived is raw bytes only; this API does not build a PHC string containing the salt.
```

If a system stores separate fields manually and verifies later, it must re-derive using the **old salt**, exact `m/t/p`, version, and exact password encoding, then compare using a constant-time comparison function such as `hmac.compare_digest`. Building custom record formats increases the risk of losing metadata, mixing up versions, or accidentally leaking data; for ordinary login services, **prefer `PasswordHasher.hash` and `PasswordHasher.verify`**.

The `secret` parameter in the low-level API is merely the parameter name for the password bytes being derived; do not conflate it with a **pepper** or the optional secret key described in the Argon2 specification.

## 8. Salt Lifecycle with Argon2id

A salt belongs to **one instance of a password hash**, not permanently to an account. Therefore, whenever a genuine replacement hash is created, a new salt should be generated.

| Event | Salt used | Explanation |
| --- | --- | --- |
| Account creation | **New random salt** | Creates the initial hash for the chosen password. |
| Login and verification | **Old salt inside the stored hash** | Must reuse the exact salt and parameters to check. |
| Password change | **New random salt** | Creates a hash for the new password; never reuse the old salt. |
| Password reset after recovery | **New random salt** | Never reuse the hash/salt of the replaced password. |
| Raising Argon2id memory/time cost | Verify with old salt; create new hash with **new salt** | Can rehash once the newly entered password is verified. |
| Migrating from bcrypt/PBKDF2/scrypt | Verify under legacy algorithm; create Argon2id hash with **new salt** | Cannot convert directly from old hash to new hash without the original password. |
| Restoring a hash backup | **Keep the salt matching the hash** | Changing the salt alone breaks verification. |

Implementation diagram:

```mermaid
flowchart TD
    A["Receive login password over TLS"] --> B["Read stored Argon2id hash"]
    B --> C["verify using old salt and params from hash"]
    C --> D{"Password correct?"}
    D -- "No" --> E["Return generic error, throttle, and log event"]
    D -- "Yes" --> F{"Upgrade algorithm or params needed?"}
    F -- "No" --> I["Check account status and MFA"]
    F -- "Yes" --> G["hash generates new salt and uses current params"]
    G --> H["Conditional update keyed on old hash"]
    H --> I
    I --> J["Issue session only after all checks pass"]
```

When a hash is outdated, the library's `check_needs_rehash` can detect it. Creating the new hash requires the password the user **just entered and verified successfully**; you cannot derive an equivalent Argon2id hash of the original password from an old hash alone.

```python
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

current_hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=64 * 1024,
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def verify_and_prepare_rehash(password: str, old_hash: str):
    try:
        current_hasher.verify(old_hash, password)
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False, None

    if current_hasher.check_needs_rehash(old_hash):
        return True, current_hasher.hash(password)  # New salt
    return True, None
```

At the storage layer, avoid overwriting a hash just changed by another request. Use a conditional update:

```sql
UPDATE user_accounts
SET password_hash = :new_hash
WHERE user_id = :user_id
  AND password_hash = :old_hash;
```

If the query updates 0 rows, the record may have already changed; do not force `new_hash` over the user's newer password. Successful password verification is also **not sufficient** to issue a session if the account requires MFA or additional risk checks.

## 9. Salt, Work Factor, and Pepper: Three Distinct Layers

| Component | Needs to be secret? | What does it solve? | What does it NOT solve? |
| --- | --- | --- | --- |
| **Unique random salt** | No. | Limits identical hashes and shared computation across records. | Does not prevent guessing a weak password once salt and hash leak. |
| **Argon2id memory/time cost** | No. | Raises CPU/RAM and cost per password guess. | Does not make a very common password hard to guess. |
| **Separately protected pepper** | Yes. | Can add an obstacle when only the hash DB leaks while the pepper stays secret. | Does not replace salt or password KDF; losing the pepper creates recovery/rotation issues. |
| **Long, unique password** | Yes. | Lowers the chance of guessing early and reduces reuse risk. | Still needs secure hashing if data is exposed. |

Do not call a pepper a "secret salt," and do not store a pepper right next to the hash table. Some designs use a keyed HMAC under a vetted process to incorporate a secret, or use library features supporting a secret input; specific implementations must be evaluated for security and key rotation. The high-level `PasswordHasher` API in the examples does not automatically provide a full pepper mechanism.

## 10. Common Mistakes

| Mistake or misconception | Consequence | Fix |
| --- | --- | --- |
| Using the same salt for all Argon2id accounts | Exposes matching passwords and enables sharing work across records with identical parameters. | Let the library generate a unique salt on every `hash` call. |
| Deriving salt from `username` or `time()` | Predictable values that can collide or change. | Use a CSPRNG; never derive salts from identifiers. |
| Rehashing the login password and comparing two PHC strings | A new salt makes strings differ even for valid passwords. | Use `verify(stored_hash, password)`. |
| Believing salts must not be stored in the database | Losing the salt makes normal hash verification impossible. | Store the salt with the hash via a PHC string or full record. |
| Storing salt without `m,t,p` and version | Hard to verify hashes across parameter generations. | Preserve the full PHC string or versioned metadata. |
| Increasing salt from 16 to 32 bytes to "make Argon2 twice as strong" | Salt length does not equal work factor or password entropy. | Ensure sufficient randomness and choose cost via benchmarks and threat model. |
| Using Argon2id and a good salt with password `123456` | The password can still be guessed on the very first attempt. | Block weak/leaked passwords, support password managers, and enforce MFA. |
| Migrating legacy hashes to Argon2id by using the old hash as the input password | Changes verification semantics; fails to hash the original password. | Verify with the legacy algorithm, then rehash the real password on successful login. |
| Assuming raising memory cost has no system impact | Many concurrent verifications can cause RAM/CPU exhaustion or DoS. | Benchmark, cap concurrency, rate limit, and monitor resources. |

## 11. Case-Study Exercises

**Scenario A — Two different hashes for the same password.** You call `PasswordHasher.hash("example-only")` twice and get two different PHC strings.

*Explanation:* The library generates two independent salts. This is expected behavior, not a bug. Use `verify` with each hash to verify the same password.

**Scenario B — Logins always fail after a refactor.** New code generates a random salt in the endpoint and calls `hash` again to compare against the stored string.

*Explanation:* Running Argon2 with a new salt yields a new hash. You must pass the **stored** hash string into `verify`, so the library extracts the record's exact salt and cost.

**Scenario C — Raising `m` from 32 MiB to 64 MiB.** Many old accounts still have PHC strings containing `m=32768`.

*Explanation:* During login, the verifier must accept the allowed legacy configuration, verify using the old salt, and then create a new hash with `m=65536` and a new salt. Benchmark RAM impact under high concurrency and use conditional updates.

**Scenario D — Authentication database leaked.** Every record has its own salt and appropriate Argon2id cost; some users chose very common passwords.

*Explanation:* Salt forces the adversary to compute per record, and Argon2id makes each guess costlier. Yet guessable passwords can still be found early. The organization must assess breach scope, password reset procedures, session revocation, notifications, and risk-based MFA.

### Implementation Checklist

- [ ] Use Argon2id from a maintained password hashing library; do not concatenate salts into a general-purpose hash yourself.
- [ ] Generate a unique salt via a CSPRNG for **each password hash creation**, typically 16 bytes.
- [ ] Store the full PHC string or complete algorithm/version/`m,t,p`/salt/hash metadata.
- [ ] Verify using the old hash to reuse the exact stored salt; never hash with a new salt and compare strings.
- [ ] On password change, recovery, or cost upgrade, create the new hash with a **new salt**.
- [ ] Do not confuse salt length, hash length, and memory cost; cost parameters must be benchmarked.
- [ ] Perform conditional hash updates to prevent overwriting concurrent password changes.
- [ ] Cap concurrent KDFs, enforce rate limits, and handle login errors safely; never log passwords or full hashes.
- [ ] Maintain verification support for allowed legacy hashes during migration; issue sessions only after MFA/policy checks pass.
- [ ] Have a response plan if hashes and salts leak, because public salts do not prevent offline guessing.

## 12. Key Takeaways

With **Argon2id**, salt is a **random, public input unique to each hash record**. Libraries can automatically generate and encode the salt directly inside the PHC hash string. When creating a new hash, a new salt is needed; on login, the stored salt must be reused via the `verify` API. Changing costs or algorithms requires verifying the old hash first and only then rehashing the original password with a fresh salt.

Salts defend against many forms of cross-account computation sharing; **memory/time costs** raise the expense of each attempt; and long, unique passwords, MFA, and login-flow protections address the remaining risks. Together, these layers reduce damage when an authentication database is exposed.

### References

- RFC 9106, [Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106) — defines Argon2 inputs, salt requirements, and `m,t,p` parameters.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — recommendations on salts, Argon2id, pepper, and hash upgrading.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — `PasswordHasher`, `verify`, and `check_needs_rehash` APIs.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — principles for storing and verifying passwords.
