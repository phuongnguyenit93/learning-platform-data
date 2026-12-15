# Random Salt in Password Hashing

## 1. What Problem Does Salt Solve?

**Salt** is a randomly generated value attached individually to each creation of a password hash. Salt is fed into a *password-based key derivation function* (abbreviated **password KDF**) so that even when two users choose the same password, the system stores two different hash values with very high probability.

The **Random Salt** topic belongs to the **Salt** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module aims at storing and verifying passwords securely against offline guessing risks, distinguishing password hashing from general encryption, comparing Argon2id/bcrypt/scrypt/PBKDF2, and practicing cost tuning, hash upgrades, and protecting the login flow. Salt is a critical component in that design, yet **salt does not replace a sufficiently slow password hashing algorithm**.

After this lesson, you can:

- Explain why salt must be generated randomly and uniquely per hash record; distinguish salt from password and pepper.
- Describe how salt prevents direct comparison of identical hashes and reduces the advantage of precomputed hash tables.
- Use a cryptographic random number generator (CSPRNG) to create salts of appropriate length.
- Store and reuse the exact salt when verifying passwords, changing passwords, or upgrading algorithms.
- Recognize mistakes such as sharing a salt, using timestamps/usernames as salt, or generating a new salt during verification.

## 2. Why Do Unsalted Hashes Create Risk?

Consider two accounts with the same password `example-password`. If the system stores:

```text
stored_hash = SHA256(password)
```

then the same input always yields the same SHA-256 digest. Anyone who obtains the user table can spot accounts sharing a password without even knowing the specific password. They can also test a list of common passwords, precompute hashes, and match them across many accounts.

A salted design is represented generally as follows:

```text
salt_A  = CSPRNG(16 bytes)
hash_A  = PasswordKDF(password_A, salt_A, cost)

salt_B  = CSPRNG(16 bytes)
hash_B  = PasswordKDF(password_B, salt_B, cost)

record_A = (algorithm, cost, salt_A, hash_A)
record_B = (algorithm, cost, salt_B, hash_B)
```

If `password_A = password_B` while `salt_A` and `salt_B` differ, the two KDF outputs will typically differ. The system stores the salt alongside the hash for later verification. **Salt does not need to be a secret**: an attacker can know the salt and is still forced to run the KDF computation for each candidate password with the corresponding salt.

| Situation | Without unique salt | With unique random salt |
| --- | --- | --- |
| Two accounts use the same password | Hashes typically match if algorithm and parameters match. | Hashes typically differ because each uses a different salt. |
| Using precomputed output tables | Can match directly against many hashes of the same type. | Precomputed results for a different salt do not apply directly to a new salt. |
| Testing one candidate across many accounts | Can reuse the digest of that candidate. | Must compute the KDF with the corresponding salt for each target hash. |
| Attacking a specific account after a DB leak | Candidate passwords can still be tested. | **Can still be tested** because salt is stored with the hash; cost comes from the KDF and password unpredictability. |

The key point: **salt prevents reusing hash computations across multiple records**, yet does not increase the password's inherent entropy. An overly common password can still be found within a few tries, even when salt is properly generated.

### Relationship to Offline Guessing Attacks

```mermaid
flowchart TD
    A["Authentication table is stolen"] --> B["Adversary reads hash, salt, and KDF cost"]
    B --> C["Pick a candidate password"]
    C --> D["Compute KDF with target record's salt"]
    D --> E{"Digest matches?"}
    E -- "No" --> C
    E -- "Yes" --> F["Found a matching password candidate for that record"]
```

Because the adversary does not have to send requests to the application server, CAPTCHAs and login rate limits **do not directly slow down** these trials. Salt must be paired with Argon2id or an appropriate password KDF so each trial consumes more resources; rate limiting and MFA are still needed to protect the online login flow.

## 3. What Does "Random" Mean When Generating Salt?

Salt should be created using a **CSPRNG**: a cryptographic random number generator backed by an operating system entropy source or trusted cryptographic library. The output must be unpredictable and have an extremely low collision probability across many created hashes. When using popular password hashing libraries, prefer letting the library generate the salt rather than implementing it yourself.

For designs where the application must supply the salt itself, a practical choice is typically **at least 16 random bytes (128 bits)** per hash operation. This is the salt length, not the password length nor the KDF output size. Follow the specific limits and recommendations of the algorithm/library in use.

Python example:

```python
import secrets

salt = secrets.token_bytes(16)  # 16 bytes = 128 bits
assert len(salt) == 16

# This is binary data; can be Base64-encoded for storage/transport.
# Do not use random.random() or seed with system time.
```

Do not use `random.random()`, `randint()` from standard non-cryptographic RNGs, current timestamps, user IDs, or a hash of the username as salt. Those values can be predicted, duplicated, or recomputed from public data; they do not serve the purpose of a random salt.

### Does Salt Need to Be Much Longer?

Salt is not a secret key. Salt length mainly helps records have **unique salt values**, avoiding collisions at high volumes. If a CSPRNG draws independently and uniformly from a space of `2^b` distinct salts, the probability of **at least one colliding salt pair** in `q` generations (when the probability is small) is approximated by:

\[
P(\text{collision}) \approx \frac{q(q-1)}{2^{b+1}}.
\]

For example, with **one billion (10⁹) independent 128-bit salt generations**, the salt collision probability is approximately `1.5 × 10^-21`, which is tiny. This is a mathematical example assuming a sound random source, not proof that real-world CSPRNGs never fail. Expanding salt to thousands of bytes does not automatically make a password KDF proportionally safer, and may increase storage and input processing overhead.

**Distinctions:**

- **Unpredictable:** an adversary cannot accurately guess the salt *before it is created* by looking at time, IDs, or generation patterns. This prevents preparing results ahead of time for upcoming salts.
- **Practically unique:** hashing operations have different salts with very high probability. This limits sharing test attempts across records.
- **Does not need secrecy:** once stored, salt can be read alongside the hash without losing its primary purpose. The KDF must remain sufficiently expensive when an adversary knows both.

It is not salt's job to turn a low-entropy password into a high-entropy password. Even a public salt containing 128 random bits does not add 128 bits to the unpredictability of the **user's password** once an adversary has obtained the record.

## 4. Where Does Salt Appear in a Password Hash Record?

Modern libraries typically store the algorithm, version, cost parameters, salt, and output in **a self-describing hash string**. Example PHC structure for Argon2id:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<derived_hash_base64>
```

Where:

| Field | Meaning |
| --- | --- |
| `argon2id` | Password KDF algorithm. |
| `v=19` | Encoded Argon2 algorithm version per the format. |
| `m=65536,t=3,p=1` | Example memory cost, iterations, and parallelism; must be tuned for actual load. |
| `<salt_base64>` | Salt encoded for text storage. |
| `<derived_hash_base64>` | Encoded KDF output, **not the original password**. |

Bracketed parts are for illustration only and do not form a valid hash. When using the library's `hash` and `verify` APIs, applications usually store **the exact returned string**; there is no need to split salt into a separate column unless formats and operational workflows demand it.

With bcrypt, the salt and work factor also typically reside right inside the standard hash string. With scrypt or PBKDF2-HMAC, many libraries provide a similar format; if the API only returns derived bytes, the application must define a storage format containing **algorithm + parameters + salt + hash** consistently, with versioning and without ambiguity.

Salt can be stored publicly alongside the hash, yet **read permissions on the authentication table must still be restricted**: anyone stealing hashes can mount offline attacks and exploit account identifiers further.

## 5. Practice: Letting Argon2id Generate Salt Automatically

For new systems, Argon2id is the preferred choice when the environment supports it. The Python `argon2-cffi` library generates a new salt for each `hash` call and embeds the salt in the output string. The configuration here is illustrative only; benchmark against real resources and traffic before production use.

```python
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=64 * 1024,  # KiB, equivalent to 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,            # 16-byte random salt
)


def create_password_hash(password: str) -> str:
    # On every call, the library creates a new salt automatically.
    return hasher.hash(password)


def check_password(password: str, stored_hash: str) -> bool:
    try:
        # The library reads salt and parameters right from stored_hash.
        return hasher.verify(stored_hash, password)
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        # Log internally by error type; do not log password/hash.
        return False


sample_a = create_password_hash("demo-only-password")
sample_b = create_password_hash("demo-only-password")

assert sample_a != sample_b                   # Different salt, different hash string
assert check_password("demo-only-password", sample_a)
assert check_password("demo-only-password", sample_b)
assert not check_password("wrong-password", sample_a)
```

`demo-only-password` is illustrative data only and should not be used as a real password. Two differing hash records are **not a bug**; they are the intended outcome of generating a fresh salt.

At the login step, **do not call `create_password_hash(entered_password)` and compare the new string against the stored hash**. Doing so generates a new salt, making the two hash strings typically differ even when the password is correct. Instead, call the `verify` API with the **stored hash**, so the library reuses the salt and parameters from the existing record.

### If You Must Supply Salt to a KDF Manually

A PBKDF2-HMAC example in the Python standard library clearly shows where salt is used; in production products, prefer vetted password hashing libraries and standard storage formats. The iteration count in the example is an **illustrative value**, not a mandatory or permanent threshold.

```python
import base64
import hashlib
import hmac
import secrets

ITERATIONS = 600_000  # Cross-check current guidelines and benchmark


def b64encode(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def b64decode(data: str) -> bytes:
    return base64.b64decode(data, validate=True)


def create_pbkdf2_record(password: str) -> dict:
    salt = secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, ITERATIONS, dklen=32
    )
    return {
        "algorithm": "pbkdf2-sha256",
        "iterations": ITERATIONS,
        "salt_b64": b64encode(salt),
        "hash_b64": b64encode(derived),
    }


def verify_pbkdf2_record(password: str, record: dict) -> bool:
    # Only process formats/costs permitted by the system.
    if record["algorithm"] != "pbkdf2-sha256":
        return False
    iterations = record["iterations"]
    if type(iterations) is not int or not 1 <= iterations <= 2_000_000:
        return False
    try:
        salt = b64decode(record["salt_b64"])
        expected = b64decode(record["hash_b64"])
    except (ValueError, TypeError):
        return False
    if len(salt) != 16 or len(expected) != 32:
        return False
    actual = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iterations, dklen=32
    )
    return hmac.compare_digest(actual, expected)
```

In the example, the salt is generated **once when creating the record** and stored in Base64. During verification, the code **decodes the old salt from the record** rather than generating a new salt. Capping the algorithm, iteration count, and data lengths prevents a malformed or tampered record from forcing the system to run a KDF operation beyond its resource capacity. A real application must also handle missing fields, invalid data types, input lengths, and internal error detection; do not use this example as a complete authentication library.

## 6. Salt Lifecycle: Creation, Reuse, Renewal

Salt is tied to **a specific hash record**, not merely to a user. Therefore, when the password or the hash record itself is recreated, a fresh salt must usually be generated.

| Event | What to do with salt? | Reason |
| --- | --- | --- |
| Account registration | Generate new salt when creating the initial hash. | Each record has an independent hash context. |
| Login and verification | **Reuse the salt stored** in the hash; do not generate a salt. | Only this allows comparing the output against the stored hash. |
| Password change | Generate new salt along with the new hash. | Creates a verification record independent of the prior one. |
| Password reset via recovery flow | Generate new salt along with the new password's hash. | Must not continue relying on the old password's salt/hash. |
| KDF parameter upgrade on valid login | Verify old hash using old salt; then create new hash with **new salt**. | Enables increasing cost and changing format without retaining old dependencies. |
| Migrating from bcrypt/PBKDF2 to Argon2id | Verify properly under old algorithm, then create Argon2id hash with new salt. | Cannot convert old hashes directly into new hashes without knowing the password. |
| Restoring from backup | Keep the salt corresponding to the hash in the backup intact. | Changing only the salt prevents the current password from verifying. |

Example of a safe upgrade workflow:

```mermaid
flowchart TD
    A["User enters password"] --> B["Fetch old hash record, including old salt and cost"]
    B --> C["Verify using exact old hash data"]
    C --> D{"Password correct?"}
    D -- "No" --> E["Reject authentication"]
    D -- "Yes" --> F{"Rehash needed?"}
    F -- "No" --> G["Continue MFA/login policy steps"]
    F -- "Yes" --> H["Generate new salt and compute KDF with new cost"]
    H --> I["Conditionally update hash based on old value"]
    I --> G
```

To avoid overwriting a concurrent password change, the application can update the hash using a **compare-and-swap** operation, such as `UPDATE ... WHERE user_id = ? AND password_hash = ?` against the previously read old hash. If it no longer matches, the new data is not overwritten. The hash upgrade process must never bypass MFA or account lock status: password verification is one step in authentication, not full access authorization.

### Salt and Pepper: Two Different Roles

| Property | Salt | Pepper |
| --- | --- | --- |
| Needs to be secret? | **No**. | **Yes**; must be managed like a cryptographic secret. |
| Typical storage location | Alongside hash string or authentication record. | Outside hash database, e.g., secret manager/HSM. |
| Scope | Generated uniquely per hash record. | May be managed at service/group level depending on design. |
| Primary goal | Differentiate hashes and prevent computation reuse across records. | Increase friction if hash records leak while pepper remains secret. |
| Replaces password KDF? | No. | No. |

Pepper is not a "hidden salt." Using pepper requires choosing a security-analyzed design and an appropriate rotation/recovery plan; do not invent string concatenation or multi-pass hashing schemes. If pepper is lost, verifying old records may become impossible and a password reset workflow must be used.

## 7. Salt and Common Password KDFs

| Algorithm | Salt handling | What to watch when verifying |
| --- | --- | --- |
| **Argon2id** | Many libraries generate random salts and pack them into a PHC string. | Use `verify(encoded_hash, password)` API to read back old parameters and salt. |
| **bcrypt** | Libraries usually create a unique salt when calling `gensalt` or a high-level hash function; salt and cost reside in the output string. | Do not generate a new salt to compare hash strings; note some implementations only process the first 72 bytes of input. |
| **scrypt** | Typically accepts a byte salt and parameters `N, r, p`. | Store salt and parameters; control resources because scrypt is memory-intensive. |
| **PBKDF2-HMAC** | Accepts salt and iteration count; may require the application to store metadata itself. | Store exact PRF, iteration count, salt, and output length; use constant-time comparison. |

Salt must be used with a **KDF of appropriate cost**. `SHA256(salt || password)` remains far too fast a hash operation to store user-chosen passwords. Argon2id and scrypt have memory parameters; bcrypt and PBKDF2 increase computational cost in other ways. Cost configuration must be measured on actual servers under concurrent login load to slow offline guessing while still limiting denial-of-service risks.

For example, two users share the weak password `123456`, each using a different 128-bit salt. An adversary with the hashes and salts can still try `123456` for **each record**. If the first trial matches, salt does not make that weak password hard to guess; the password KDF only makes that trial more expensive. Therefore, checking against weak/breached passwords, supporting password managers, rate limiting, MFA, and login monitoring are necessary.

## 8. Common Mistakes

| Mistake | Consequence | Proper practice |
| --- | --- | --- |
| Using one fixed salt for the entire system | Users with the same password may still get the same hash; computations can be reused across records. | Generate a fresh independent salt per hash operation. |
| Using account name, email, birth date, or ID as salt | Salt is predictable and does not guarantee randomness/uniqueness in all cases. | Use a CSPRNG or the password hashing library's salt-generation API. |
| Using current timestamp or standard non-crypto RNG | Salt can collide or be predicted from its generation source. | Obtain random bytes from the OS-provided cryptographic source. |
| Hashing a second time with a new salt at login and comparing hash strings | Correct passwords are usually rejected because a different salt yields a different result. | Call the `verify` API on the old hash to reuse the stored salt. |
| Generating salt once per user and reusing it across password changes | Hashes across generations lack desired independence. | Generate a new salt with every new hash. |
| Keeping salt in a secret environment variable and not storing it with the hash | Complicates verification, confuses it with pepper; losing the salt makes hashes unverifiable. | Store salt publicly with the hash; if using pepper, protect and manage pepper separately. |
| Treating a 128-bit salt as "adding 128 bits of password entropy" | Misjudges how easily weak passwords can be guessed once hash and salt leak. | Evaluate the unpredictability of the **password** and individual KDF attempt cost separately. |
| Using fast SHA-256 because salt is present | Offline guessing remains cheap on parallel hardware. | Use Argon2id or an appropriate password KDF with tuned cost. |
| Inventing custom hash formats without storing version/parameters | Later hard to verify old records or migrate algorithms. | Use standard formats or fully versioned records, validating input data. |

## 9. Scenario Exercises

**Scenario A — Two accounts with the same hash.** The user table stores `SHA256(password)`. You observe two identical hashes.

*Analysis:* Under the same SHA-256 function, two accounts likely share the same password, though mathematically a hash collision is possible. If the system uses unique random salts and a password KDF, two people choosing the same password will no longer directly produce identical hash strings. Plan to upgrade to an appropriate KDF once users verify their correct password or through a reset flow.

**Scenario B — Logins failing after code change.** The development team switched from reading the salt stored in a DB column to generating a new salt on every verification request.

*Analysis:* This is a lifecycle bug: passwords must be verified with the **salt of the stored hash**. Restore reading the salt matching the old hash; do not overwrite the old hash with the user-entered password before successful verification.

**Scenario C — One billion hashes created over time.** The system chooses a 16-byte random salt for every hash.

*Analysis:* If the CSPRNG is sound and independent, the probability of a single colliding salt pair remains extremely small per the birthday bound. Ensure the library truly generates salts randomly, with no cloned RNG states or fallback default salt. There is no need to inflate salt length to compensate for an overly fast password KDF.

**Scenario D — Database breach.** Every record has proper Argon2id hashes and salts, yet many passwords are common ones.

*Analysis:* Salt raises the difficulty of testing the same candidate across many records, and Argon2id raises the cost per attempt, yet neither eliminates the risk of common passwords being found early. Assess breach scope, password change policies, MFA, session revocation, and user notifications as appropriate.

### Implementation Checklist

- [ ] Every password hash creation uses a fresh random salt from a CSPRNG or standard library API.
- [ ] Salt length fits the algorithm, typically at least 16 bytes if supplied manually by the application.
- [ ] Salt is stored alongside the hash and algorithm parameters; not confused with a secret pepper.
- [ ] At login, the verifier always uses the **stored** salt, never generating a new salt.
- [ ] On password change or rehash, generate a **new salt** alongside the new hash; perform conditional updates if concurrency conflicts are possible.
- [ ] Use Argon2id/scrypt/bcrypt/PBKDF2 per system needs; tune cost based on benchmarks and real load.
- [ ] Verification API handles malformed hash data, limits resources, and never exposes passwords/hashes via logs.
- [ ] Login flow has rate limiting, anomaly detection, and MFA where appropriate.
- [ ] Have a plan for hash upgrades and incident response if the authentication database leaks.

## 10. Key Takeaways

**Random salt is public data, unique to each hash record.** It prevents password hashes from being compared or having bulk computations reused simply as occurs without salt. To implement it properly, let a password hashing library generate salts via CSPRNG, store the salt alongside the hash, and reuse that exact salt when verifying; generate a new salt only when creating a **new hash**. Salt must be paired with a properly costed password KDF, hard-to-guess passwords, credential data protection, and login flow controls.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — principles of salt, pepper, KDFs, and hash upgrades.
- RFC 9106, [Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106) — Argon2 algorithm and usage of the salt parameter.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — storing and verifying authentication secrets.
- Python Documentation, [`secrets` — Generate secure random numbers](https://docs.python.org/3/library/secrets.html) — generating random bytes from a cryptographic source.
