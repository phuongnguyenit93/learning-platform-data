# Argon2 in Libraries

**Argon2** is a family of *password-based key derivation functions* (password KDFs) designed to make guessing a password consume time and, especially when properly configured, **working memory**. In authentication systems, the **Argon2id** variant is commonly selected for storing and verifying passwords because it combines properties of Argon2i and Argon2d in a balanced design.

In module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`, the lesson **"Argon2 in Libraries"** within chapter **Argon2** focuses on **practical library usage** rather than implementing cryptographic algorithms yourself: hashing with random salts, storing in the proper format, verifying via APIs, tuning costs on real infrastructure, upgrading hashes, and protecting the login flow. Learners should come away able to select a safe high-level API, distinguish password hashing from decryptable encryption, and spot integration bugs that negate Argon2id's benefits.

## 1. Why Use an Existing Argon2 Library?

Password hashing is not simply calling a general-purpose hash function. Each authentication record requires the proper algorithm, a unique salt, cost parameters, a storage format, and a consistent verification flow. Well-maintained libraries address several of these needs simultaneously:

- Generating a fresh **random salt** from a secure random source when creating a hash.
- Selecting the algorithm/version and encoding cost parameters accurately.
- Packaging the result into a storage format containing all data needed for future verification.
- Providing a `verify` operation instead of requiring applications to assemble bytes and compare strings manually.
- Supporting detection of hashes that no longer match current policy so they can be **rehashed**.
- Reducing discrepancies across development, registration, login, and password-change environments.

**Never implement Argon2 yourself with SHA-256 hashes, loops, or ad-hoc encryption.** A formula like `SHA256(password + salt)` remains a fast hash; it lacks Argon2id's memory-hard design. Symmetric encryption is also unsuitable as a default for password databases: the server only needs to **verify**, not **decrypt to recover the user's password**.

### 1.1. The Three Argon2 Variants

| Variant | High-level characteristics | Notes for password storage |
| --- | --- | --- |
| **Argon2d** | Data-dependent memory access, focused on certain time–memory trade-off resistance goals | Should not be chosen automatically for systems exposed to side-channel risks; requires clear threat model understanding |
| **Argon2i** | Password-independent memory access pattern designed to reduce certain side-channel risks | Has different properties and trade-offs from Argon2d; do not pick by name while ignoring parameters |
| **Argon2id** | Hybrid approach combining both access modes to balance objectives | Commonly appropriate choice for **password hashing** when using a trusted library and proper configuration |

No variant can recover a password from its hash. Only the password just entered by the user goes into verification. Never assume the label "Argon2id" guarantees safety if parameters are tiny or the password is easily guessed.

## 2. High-Level APIs vs. Low-Level APIs

Many libraries expose two interface tiers:

| Tier | Typically provides | When should you use it? |
| --- | --- | --- |
| **High-level** (*password hasher*) | `hash(password)`, `verify(encoded_hash, password)`, rehash checks, automatic salt and storage-string generation | **Preferred** for registration, login, and password changes in applications |
| **Low-level** (*raw hash / KDF*) | Derives raw output bytes from password, salt, parameters, and output length | Only when a protocol explicitly defines salt, parameter, encoding, verification, and key-lifecycle management; requires extra review |

A low-level API is not inherently insecure; it simply shifts more responsibility onto the caller. A common mistake is calling `hash_raw`, saving only the digest, and then being unable to verify or upgrade because salt and parameters were lost. Another mistake is using Argon2 output as an encryption key while omitting authenticated encryption, nonces, and application key management.

For **password storage**, let the high-level API manage salts and storage formats unless there is a clear, verified technical reason otherwise.

## 3. Understanding the Stored Argon2id Hash String

A library may return a **PHC string** similar to:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

This is a **structural illustration**, not a real hash value. The fields serve these roles:

- `argon2id`: algorithm/variant identifier.
- `v=19`: algorithm version encoded in standard Argon2 format.
- `m=65536`: working memory expressed in **KiB** in Argon2 formatting, i.e., 64 MiB.
- `t=3`: number of memory passes (*time cost*).
- `p=1`: parallelism parameter (*parallelism*).
- `salt-encoded`: salt generated when creating the hash; normally can be stored **publicly** alongside the hash.
- `hash-encoded`: password hashing output, used during verification.

These numbers are **explanatory only**, not a mandatory policy for every system. When creating a hash via a high-level API, save the **entire string returned by the library** rather than just the trailing segment after `$`. That enables the library during login to verify with the record's exact salt and parameters, even after default policy has been upgraded.

**Salt is not pepper.** Salt must differ across hash creations and can live beside the hash; pepper, if used, is a secret kept outside the database under an evaluated supplemental design. Salt does not add entropy to the user's password; it impedes precomputed tables and ensures identical passwords normally yield different hashes.

## 4. Python Practice with `argon2-cffi`

The `argon2-cffi` library provides the `PasswordHasher` class tailored for authentication applications. It can be installed in an appropriate Python environment via the following command (tutorial example; **do not** run in production without dependency management processes):

```bash
python -m pip install argon2-cffi
```

### 4.1. Configuring Policy and Creating Hashes

```python
from argon2 import PasswordHasher
from argon2.low_level import Type


# All parameters below are examples that must be benchmarked before deployment.
password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: 65536 KiB = 64 MiB per hash operation
    parallelism=1,
    hash_len=32,        # output bytes of hash
    salt_len=16,        # 16 random salt bytes
    type=Type.ID,       # Argon2id
)


def make_password_hash(password: str) -> str:
    # A new salt is auto-generated by the library on every call.
    # Store the entire resulting string in the DB's password_hash column.
    return password_hasher.hash(password)


# Example with a fake password; never use to create real accounts:
sample = "only-for-documentation-not-a-real-password"
first_hash = make_password_hash(sample)
second_hash = make_password_hash(sample)

assert first_hash != second_hash  # different salts across two hash calls
assert first_hash.startswith("$argon2id$")
```

Never write `salt = "company-default"` or use email/username as a salt. With the high-level API above, **do not generate salts manually**; buggy generation or salt reuse at the application layer undermines per-record isolation.

Never print `first_hash` or `second_hash` to logs in production. Even though hashes and salts are not plaintext passwords, they remain **sensitive assets**: if copied, adversaries can guess passwords offline. Database access controls, backup protection, and log controls remain necessary.

### 4.2. Verification: Use `verify`, Never Compare Two Fresh Hashes

```python
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        return bool(password_hasher.verify(stored_hash, password))
    except VerifyMismatchError:
        # Password does not match valid hash.
        return False
    except (InvalidHashError, VerificationError):
        # Corrupted/unsupported hash or other verification error.
        # Real apps should alert monitoring with an ERROR CODE, never log inputs.
        return False


assert verify_password(sample, first_hash)
assert not verify_password("different-sample", first_hash)
```

Above, `stored_hash` is the **string saved during registration**. `verify` automatically reads the salt and parameters from that string. Calling `hash(password)` again and comparing to the old hash with `==` will almost always fail because the fresh hash uses a **new salt**.

Distinguish **wrong password** from **corrupted hash or verification error** in internal monitoring to catch data issues, while withholding detailed error reasons from the user logging in. For corrupted hashes, never automatically replace them with a hash of an arbitrary password: go through a defined verification or recovery process.

### 4.3. Detecting and Upgrading Old Hashes After Successful Login

When Argon2id parameters change, stored hashes keep their old parameters and must still verify accurately with them. `check_needs_rehash` indicates whether a hash string matches the current `PasswordHasher` policy.

```python
def verify_and_prepare_rehash(
    password: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        password_hasher.verify(stored_hash, password)
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False, None

    if password_hasher.check_needs_rehash(stored_hash):
        # Generate a replacement hash only once the password is verified valid.
        # This hash() call generates a new salt and uses current policy parameters.
        new_hash = password_hasher.hash(password)
        return True, new_hash
    return True, None
```

To integrate with a database and prevent overwriting a concurrent password change, perform a conditional update. Pseudocode example (ORM-agnostic):

```text
account = repository.find_by_login(login)
if account does not exist:
    handle failure with generic response and account-enumeration mitigations
else:
    ok, new_hash = verify_and_prepare_rehash(input_password,
                                               account.password_hash)
    if not ok:
        reject login with generic response
    else:
        if new_hash is not None:
            repository.update_hash_if_unchanged(
                account.id,
                expected_old_hash=account.password_hash,
                replacement_hash=new_hash
            )
        complete MFA/risk checks and issue session per policy
```

`update_hash_if_unchanged` corresponds to a **compare-and-swap** update: replace the hash column only if the current value still matches the record that was verified. If the user changed their password in another flow earlier, a slow rehash will not overwrite the newer password.

In production, explicitly specify what happens when the hash update fails, when the database returns an error, when MFA is incomplete, and when the account is locked. A valid `verify` call does not automatically mean issuing a session immediately; other authentication checks and account policies still apply.

### 4.4. Quick Invariant Checks

```python
def self_check() -> None:
    password = "sample-strong-passphrase-for-tests-only"
    a = password_hasher.hash(password)
    b = password_hasher.hash(password)

    assert a != b                           # different salts
    assert password_hasher.verify(a, password)
    assert password_hasher.verify(b, password)
    assert not verify_password("wrong-password", a)
    assert not password_hasher.check_needs_rehash(a)


# Call self_check() only in a test environment with CPU/RAM budget.
```

These checks confirm **library usage flow**, not independent cryptographic validation or proof that parameters fit production.

## 5. Corresponding Examples in Other Ecosystems

Calling conventions and defaults vary by library, yet the principles of using `hash`, `verify`, and storing the full formatted string remain the same.

### 5.1. Node.js with the `argon2` Package

```javascript
const argon2 = require("argon2");

const policy = {
  type: argon2.argon2id,
  memoryCost: 65536, // KiB, illustrative parameter
  timeCost: 3,
  parallelism: 1,
};

async function createHash(password) {
  return await argon2.hash(password, policy);
}

async function verifyHash(encodedHash, password) {
  try {
    return await argon2.verify(encodedHash, password);
  } catch {
    // Treat corrupted hash/verification error as failed login,
    // and log an internal event code containing no secrets.
    return false;
  }
}

// Application manages DB, rate limiting, and hash upgrade flow.
```

Library versions may offer dedicated rehash-check helpers or options. When upgrading settings, **read the API docs of your deployed version**; do not manually compare hash substrings or assume `verify` uses current parameters instead of stored ones.

### 5.2. PHP with `password_hash` and `password_verify`

```php
<?php
$options = [
    'memory_cost' => 65536, // KiB, illustrative
    'time_cost'   => 3,
    'threads'     => 1,
];

// Requires PHP/build supporting PASSWORD_ARGON2ID.
function createPasswordHash(string $password, array $options): string {
    return password_hash($password, PASSWORD_ARGON2ID, $options);
}

function verifyAndPlanUpgrade(
    string $password,
    string $storedHash,
    array $options
): array {
    if (!password_verify($password, $storedHash)) {
        return [false, null];
    }

    if (password_needs_rehash($storedHash, PASSWORD_ARGON2ID, $options)) {
        return [true, password_hash($password, PASSWORD_ARGON2ID, $options)];
    }

    return [true, null];
}
```

Depending on PHP version/runtime, memory allocation or hashing failures can throw exceptions. The snippet focuses on the core API and does not replace service error handling. Just like Python, new hashes must be persisted **conditionally** to avoid overwriting concurrent changes, and rehashed only after successful verification.

### 5.3. A Note on Low-Level APIs in Go or Other Languages

Some libraries only provide functions returning **derived bytes** (such as `IDKey`) without a high-level password hasher wrapper. In that case, the application must ensure: salt generation via CSPRNG, encoding/decoding a versioned storage format, validating parameters within safe bounds, comparing outputs appropriately, and designing rehash logic. Prefer maintained, tested, and reviewed wrappers rather than writing custom parsers or formats without review.

**General rule:** a single system must not let registration, login, and reset branches use three arbitrary Argon2 policies by accident. Storage formats must support accurately verifying the policy of **existing hashes**, while new hashes follow the **current policy**.

## 6. Choosing Argon2id Parameters for Your Infrastructure

Three parameters to understand before choosing settings:

| Parameter | Unit and meaning | What to check when increasing |
| --- | --- | --- |
| `memory_cost` / `m` | KiB of working memory for **one hash operation** | Concurrent RAM, bandwidth, peak RSS, and out-of-memory risk |
| `time_cost` / `t` | Number of memory-block passes | Latency, CPU time, and verify/hash cost on real hardware |
| `parallelism` / `p` | Number of lanes/parallelism within **one hash** | Interaction with core count, resource contention, and total service throughput |
| `salt_len` | Random salt byte length | Wide enough that random collisions are negligible; do not confuse with `memory_cost` |
| `hash_len` | Output byte length | Fits format/library; increasing length does not automatically increase resistance to password guessing |

With `argon2-cffi`, `memory_cost=65536` is **65,536 KiB = 64 MiB**, **not 65,536 bytes**. In the Argon2 algorithm, memory `m` is the size of the entire hash execution, not multiplied by `p` as if each lane had its own `m`.

### 6.1. Estimating a Budget for Concurrent Verifications

Suppose a configuration uses **64 MiB** of working memory per hash. If **24 verifications run concurrently**, the ideal working memory alone already requires:

\[
24 \times 64\ \text{MiB} = 1536\ \text{MiB} = 1.5\ \text{GiB}.
\]

This is only a rough calculation: actual RAM also includes processes, runtime, garbage collector, connections, caches, buffers, fragmentation, and library overhead. Having multiple instances or containers does not mean each instance gets unlimited shared RAM. Memory-hard hashing can be abused to **stall logins or cause DoS** if unauthenticated operations are unbounded.

**Choosing a work factor is a two-sided problem:** raise guessing cost for attackers **and** preserve availability for legitimate users. Never rely on one immutable "standard" number across every product, hardware tier, and load level.

### 6.2. Single-Threaded Benchmark to Begin Evaluation

Example measuring `hash` and `verify` timing with a **fake** password, returning only timing metrics:

```python
from statistics import median
from time import perf_counter

from argon2 import PasswordHasher
from argon2.low_level import Type


def benchmark_policy(
    *,
    memory_kib: int,
    time_cost: int,
    parallelism: int,
    samples: int = 5,
) -> tuple[float, float]:
    if samples < 1:
        raise ValueError("samples must be positive")

    hasher = PasswordHasher(
        type=Type.ID,
        memory_cost=memory_kib,
        time_cost=time_cost,
        parallelism=parallelism,
        salt_len=16,
    )
    fake_password = "benchmark-only-not-a-real-secret"

    # Warm up the environment before recording measurements.
    initial = hasher.hash(fake_password)
    assert hasher.verify(initial, fake_password)

    hash_durations_ms = []
    verify_durations_ms = []
    for _ in range(samples):
        start = perf_counter()
        encoded = hasher.hash(fake_password)
        hash_durations_ms.append((perf_counter() - start) * 1000)

        start = perf_counter()
        assert hasher.verify(encoded, fake_password)
        verify_durations_ms.append((perf_counter() - start) * 1000)

    return median(hash_durations_ms), median(verify_durations_ms)


# Run in a controlled test environment:
# hash_ms, verify_ms = benchmark_policy(
#     memory_kib=65536, time_cost=3, parallelism=1
# )
```

Sequential measurements **are not enough to conclude a configuration survives production**. Also measure concurrent load, p95/p99, throughput, peak CPU/RAM, worker count, queue time, and OOM errors on hardware matching production. If benchmarks exhaust memory, stop raising parameters under the assumption that "heavier is always safer."

### 6.3. Parameters in Old Hashes Do Not Automatically Change on Library Updates

When upgrading a library version, **default values** may change depending on the library or framework configuration. Existing stored hashes still carry their old parameters for verification; upgrading a package **does not automatically regenerate old hashes**. Define policy explicitly, record versions, and rehash after successful verification.

Never manually edit `m`, `t`, or `p` inside a PHC string and expect the hash to remain valid; the digest was computed under the exact old parameters. Never feed the old digest as the password input into a new Argon2 call as a substitute for rehashing the original password.

## 7. Secure Login Flow When Using Libraries

An application using Argon2id must also control factors outside the hashing call:

```mermaid
flowchart TD
    A[Receive login request over TLS] --> B[Enforce size limits and format validation]
    B --> C[Rate limit and load control]
    C --> D[Look up account record]
    D --> E[Verify using stored hash and salt]
    E --> F{Password valid?}
    F -->|No| G[Generic failure response, log security event]
    F -->|Yes| H[Check account status and MFA]
    H --> I{Allowed by policy?}
    I -->|No| G
    I -->|Yes| J[Rehash if needed, conditional update]
    J --> K[Issue session and log non-secret event]
```

In the diagram, the exact ordering and placement of extra checks depend on the threat model; **never run unbounded heavy hashes** simply because network requests arrive. Key controls:

1. **Transport and password handling:** use TLS; never log request bodies, `Authorization`, cookies, passwords, peppers, or sensitive data in traces or crash reports. Passwords must reach the verification API without leaking to observability tools.
2. **Reasonable input bounds:** support long passwords/passphrases per policy while rejecting unbounded sizes that exhaust RAM. Distinguish input length limits from **silent truncation**: truncation alters the secret and must be avoided.
3. **Consistent Unicode:** if normalization is applied, enforce a clear policy across registration and login; never arbitrarily `strip()`, lowercase, or remove diacritics in one branch and not another.
4. **Generic authentication responses:** avoid revealing account existence via differing messages. If running a dummy verification to reduce timing skew, account for the RAM/CPU an attacker can force the system to spend.
5. **Rate limiting and concurrency limits:** throttle by account/device/source signals appropriately, bounding workers and queues before hashing. Rate limits resist **online** guessing, though they do not stop **offline** cracking if hashes leak.
6. **Verify-time parameter controls:** hashes and metadata read from the DB must have integrity protection. A tampered hash string with absurd cost parameters could cause unwanted resource exhaustion; allow only approved historical formats/algorithms and cap resources.
7. **Never verify passwords by decryption:** Argon2id is one-way; hashes contain no recoverable plaintext. For vaults that must retrieve passwords like a password manager, that is a different problem involving authenticated encryption and key management.

Note on optional **peppers**: if an organization uses a pepper, define the cryptographic order of operations, secret storage location, rotation procedures, and recovery cases; never combine a pepper into passwords using an unvetted ad-hoc formula. An Argon2 library does not solve pepper lifecycle management on its own.

## 8. Migrating from bcrypt, PBKDF2, or scrypt to Argon2id

The `PasswordHasher` in the example **is not an arbitrary multi-algorithm verifier**. A bcrypt record cannot be checked by changing its prefix to `$argon2id$`; the data and algorithm are different. When a legacy system contains multiple formats:

1. **Identify the stored hash format** through a safe mechanism and an allowlist of **temporarily permitted** legacy algorithms—never let an arbitrary request value select any algorithm.
2. **Verify under the original algorithm** using the right library, with the salt and parameters attached to that hash. Never substitute the old hash string for the user's password.
3. **Once verified successfully**, create a new Argon2id hash from the **newly entered password**, generating a new salt under current policy.
4. **Update conditionally**, track the remaining legacy hash ratio via metadata, and phase out deprecated algorithms over time.
5. **Use secure password resets** for accounts that never log in or whose hashes cannot be verified safely. Original passwords cannot be recovered from one-way hashes.

During migration, a single login may require **verifying the old hash + computing a new hash**, consuming extra CPU/RAM. Benchmark this transition phase and prevent unbounded concurrent upgrades. When an old hash leak has already occurred, rehashing protects only the newly stored copy; it **does not revoke** copies stolen earlier, so password resets or extra risk-based controls may be required.

## 9. Common Integration Mistakes and How to Fix Them

| Mistake | Consequence | Proper practice |
| --- | --- | --- |
| Calling SHA-256 repeatedly yourself instead of Argon2id | Lacks memory-hard design and upgradeable format | Use a maintained password hashing library |
| Using a static salt for all accounts | Loses hash isolation, increases precomputed table value | Let the high-level API generate a unique salt per hash |
| Rehashing the password and comparing strings | The new hash has a different salt, so even valid passwords fail equality | Call `verify(stored_hash, password)` |
| Storing only the digest without salt/parameters | Cannot reproduce verification and hard to migrate | Store the full PHC string or standard library format |
| Raising `memory_cost` without measuring concurrent load | RAM surges, risking OOM and DoS | Budget RAM, cap tasks, and load test |
| Assuming library defaults are immutable | Library upgrades may alter hashing policies | Explicitly configure/control policy and use `check_needs_rehash` |
| Rehashing even when the password is wrong | Could overwrite hashes from invalid inputs | Create a new hash only after successful verify |
| Rehashing by editing metadata or hashing the old hash | Incompatible output or fails to retire historical risk | Hash the newly verified password with a fresh salt |
| Using Argon2id to "encrypt" recoverable passwords | No inverse function exists; wrong cryptographic primitive | Use authenticated encryption and key management if recovery is truly required |
| Logging passwords, hashes, or peppers while debugging | Creates a leak path bypassing password storage defenses | Log permitted events, error codes, and operational metrics |
| Not distinguishing corrupted hashes from wrong passwords internally | Masks data corruption or broken upgrades | Return generic responses externally, monitor error codes safely server-side |
| Allowing DB hashes with unbounded cost | Tampered hashes or bad data could consume excessive RAM/CPU | Protect integrity and enforce allowed policies/formats |

## 10. Case-Study Exercises

### Scenario A: Two Hashes of the Same Password

Two calls to `PasswordHasher.hash("mat-khau-vi-du")` produce two different strings. An engineer concludes the library is unstable and proposes setting a fixed salt so results match.

**Explanation:** Different outputs are **correct** because the library generates a fresh salt on every hash creation. During verification, `verify` extracts the stored salt for that hash. Setting a fixed salt weakens resistance to precomputed tables and exposes duplicate passwords.

### Scenario B: Increasing `memory_cost` from 64 MiB to 256 MiB

An instance allows **20 concurrent hashing tasks**. Counting working memory alone, how does the budget change?

**Explanation:**

\[
20 \times 64\ \text{MiB} = 1280\ \text{MiB}
\quad\longrightarrow\quad
20 \times 256\ \text{MiB} = 5120\ \text{MiB}.
\]

It rises from about **1.25 GiB** to about **5 GiB**, excluding application overhead. You cannot pick the new settings from isolated verify latency alone; factor in concurrency, container limits, CPU, and memory bandwidth.

### Scenario C: Concurrent Upgrade and Password Change

Thread 1 reads the old hash and starts rehashing; Thread 2 changes the user's password and commits the new hash before Thread 1 writes. What happens if Thread 1 overwrites unconditionally?

**Explanation:** Thread 1 can write back a hash of the **old password**, losing the user's new password change. Use a compare-and-swap update so the upgraded hash writes only if the DB value still matches the previously verified hash.

### Scenario D: Legacy bcrypt Hashes Failing Under Argon2id

A team switches to Argon2id and keeps only `argon2.PasswordHasher.verify` for all records. Users with prior bcrypt hashes can no longer log in.

**Explanation:** Argon2id cannot verify bcrypt strings. During a controlled migration window, verify with a bcrypt library using the legacy format, then once verified valid, compute a new Argon2id hash and update safely. Accounts that cannot be migrated require a reset flow.

### Scenario E: Passwords Appearing in Logs

A system uses Argon2id with unique salts and well-benchmarked parameters, yet debug middleware logs the entire body of `POST /login` requests.

**Explanation:** Plaintext passwords can leak via logs, letting attackers bypass hash cracking altogether. Strip sensitive fields at the logging source, enforce log access/retention controls, and assess incident scope; do not simply increase `time_cost`.

## 11. Argon2id Implementation Review Checklist

- [ ] Use **Argon2id** through a reputable library with a high-level password hashing API; never roll a custom variant.
- [ ] Store the full standard hash string including algorithm, version, salt, parameters, and output.
- [ ] Generate a new random salt **every time a hash is created**; never reuse salts application-wide.
- [ ] Login uses the `verify` API of the proper algorithm, never comparing two fresh hashes.
- [ ] `memory_cost`, `time_cost`, and `parallelism` are benchmarked on real infrastructure, accounting for concurrent load and DoS risks.
- [ ] Handle corrupted hashes, wrong passwords, and non-existent accounts with generic external responses and safe monitoring.
- [ ] Password change, reset, and login flows handle Unicode, length, and size limits consistently.
- [ ] Use `check_needs_rehash` or equivalent to upgrade after verification; update DB conditionally.
- [ ] When migrating from bcrypt, scrypt, or PBKDF2, verify under allowed legacy formats first, then rehash the newly submitted password.
- [ ] Never log passwords, hashes, tokens, or peppers in logs/debug/traces; protect DB backups and access permissions.
- [ ] Periodically review configuration, library releases, and hash upgrade policies.

**Conclusion:** using Argon2id **properly in libraries** means letting a trusted API generate salts, produce self-describing storage strings, and verify passwords; choosing parameters based on real resource measurements; rehashing only when the password is valid and updating safely. Salt reduces reuse of precomputed work, while time/memory costs raise the price of every offline guess. Both must operate alongside unpredictable passwords, login controls, and a long-term upgrade policy.
