# Public Salt

## 1. Does Publicly Stored Salt Still Protect Passwords?

**Yes. Password hashing salts are designed to be public.** Salt is random data, unique to each hash creation, fed into a *password-based key derivation function* (KDF). When verifying a login, the server needs to reuse the exact salt created alongside the hash; therefore, the salt is usually **stored directly inside the hash string** in the database.

This is a commonly misunderstood point in the **Salt** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module aims to store and verify passwords securely against **offline guessing**, distinguish password hashing from general encryption, compare Argon2id, bcrypt, scrypt, and PBKDF2, and practice choosing salts, tuning computational cost, upgrading hashes, and protecting the login flow. Within that picture:

- **Password** is the secret known by the user; it must not be stored in plaintext.
- **Salt** is a random value that **does not need to be kept secret**; its main purpose is to make each hash unique and prevent computation reuse across accounts.
- **Password hash** is verification data that must be protected against leaks, because attackers can use it to test guessed passwords.
- **Pepper** (if present) is an additional secret that **must be kept outside the database** and requires its own management policy.

After this lesson, you will be able to explain why salt remains useful when an attacker already knows the salt, design proper salt generation and storage, analyze what happens when a hash database is leaked, and verify correctness through an Argon2id example.

> **Core message:** Salt does not rely on secrecy to protect passwords. Salt's protective value comes from **uniqueness, negligible collision probability, and pairing with a dedicated KDF**.

## 2. How Does Salt Participate in Hashing and Verification?

Suppose a user chooses password `P`, the system generates salt `S` using a cryptographically secure pseudorandom number generator (CSPRNG), and selects an algorithm and cost parameters `C`. The conceptual model is:

```text
H = PasswordKDF(password=P, salt=S, cost=C)
Store: algorithm + parameters + S + H
```

At login, the server reads the stored salt and parameters, runs the verification operation provided by the library against the password the user just entered, and decides whether they match. The system **does not need to decrypt** anything to recover `P`, nor does the salt need to be secret.

```mermaid
flowchart TD
    A["Registration: receive password over TLS"] --> B["CSPRNG generates new salt"]
    B --> C["Dedicated KDF with salt and cost"]
    C --> D["Store hash string with algorithm, parameters, salt, output"]
    E["Login: receive user-entered password"] --> F["Retrieve stored hash string"]
    D -. "Stored data" .-> F
    F --> G["Library reads salt and parameters"]
    G --> H["Library verifies password"]
    H --> I{"Match?"}
    I -- "No" --> J["Reject and log security event"]
    I -- "Yes" --> K["Check other factors, issue session per policy"]
```

**Storage format example:** Argon2 libraries typically produce a string following the **PHC string** encoding standard, illustrated by a simplified structure:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

In this string, the `argon2id` identifier, version, parameter set `m`, `t`, `p`, salt, and hash output can all be read or format-decoded. The goal is not to hide these components: **guessing cost must remain high even when the attacker knows the entire format, salt, and cost**. This is cryptographic design that can be independently audited.

Do not manually split, modify, or concatenate components using an ad-hoc formula when the library already provides `hash` and `verify` APIs. The hash record must preserve sufficient algorithm and parameter details to verify accounts still using older configurations.

## 3. Why Does Public Salt Still Work?

### 3.1. Two People with the Same Password Do Not Share the Same Hash

Omitting salt or using the **same fixed salt** can cause two people choosing the same `P` to produce identical verification outputs under the same algorithm and parameters:

```text
KDF(P, fixed_salt, C) == KDF(P, fixed_salt, C)
```

If two different random salts `S1` and `S2` are generated, typically:

```text
KDF(P, S1, C) != KDF(P, S2, C)  (when S1 != S2)
```

| Account | Example password (not stored) | Salt | Hash value |
| --- | --- | --- | --- |
| A | `ViDu-DungChung!` | Random `S_A` | `H_A = KDF(P, S_A, C)` |
| B | `ViDu-DungChung!` | Random `S_B` | `H_B = KDF(P, S_B, C)` |
| C | `MatKhauKhac!` | Random `S_C` | `H_C = KDF(P_C, S_C, C)` |

The result is typically `H_A != H_B`, even though A and B have the same password. Someone merely inspecting the hash table cannot simply compare for equality to identify accounts sharing a password. This is **per-hash uniqueness**, not an absolute guarantee of hiding weak passwords.

### 3.2. Reduces the Value of Precomputed Tables and Rainbow Tables

If millions of accounts use the same fast **unsalted** hash function, an attacker can precompute `Hash(candidate)` for a password list and compare results against many records. One set of computations can be widely reused.

When each account has its own random salt, computing for a `candidate` must incorporate the corresponding salt:

```text
HashCandidateForA = KDF(candidate, S_A, C)
HashCandidateForB = KDF(candidate, S_B, C)
```

A result computed with `S_A` cannot be directly compared as if it were computed with `S_B`. Because there are so many possible salts, precomputing a table covering every salt becomes impractical. Random salts limit the usefulness of **rainbow tables** and shared precomputed hash tables.

**Note:** Salt **does not** stop an attacker from testing a very common password individually for each account whose hash leaked. The attacker still knows `S_A` and `S_B` and can try `123456` for both A and B. Salt only makes **reusing the same computation** and precomputation harder; it does not magically make a weak password hard to guess.

### 3.3. Cost Illustration When Targeting Many Accounts

Suppose there are `U` accounts and a list of `D` candidate passwords. If all use the same function and salt, an attacker can compute the hash for each candidate once and compare against many accounts. If each account has a different salt, to **check every candidate against every account**, conceptually up to roughly `U × D` separate KDF computations must be executed:

```text
Shared salt:          D KDF computations for candidate set, then compare against many hashes
Unique salt per hash: U × D KDF computations to test all candidates across U hashes
```

This is a model illustrating **full-table coverage** cost, not an exact performance ratio guarantee. Real-world attackers can test fewer candidates, prioritize high-value accounts, parallelize on GPUs/CPUs, or stop early upon guessing right. **An individual hash** can still be attacked offline via dictionary attacks even with a proper salt.

Salt works best when combined with a **KDF intentionally designed to be resource-intensive** and users choosing hard-to-guess passwords.

## 4. If Salt Is Public, Why Must It Be Randomly Generated?

Randomness and secrecy are **two different properties**. Salt does not need to be secret, yet it needs to avoid accounts or password changes sharing the same value, and avoid making it easy to prepare computations in advance for predictable salts.

A proper salt should have these traits:

1. **Generated by a CSPRNG** on the server or a trusted cryptographic library; do not use general-purpose pseudorandom generators for security data.
2. **Fresh for every hash:** account registration, password change, password reset, and rehashing when parameters change should all generate a new salt.
3. **Long enough to keep collision probability negligible:** 16 random bytes (**128 bits**) is a common practical benchmark. Libraries may have other secure defaults; prefer official APIs and verify the active configuration.
4. **Can be stored publicly alongside the hash** in a standard format; the existing salt must be preserved intact when verifying an existing hash.
5. **Not derived from user information:** avoid using username, email, current timestamp, sequential ID, or a fixed string as salt.

### 4.1. Randomness Helps Prevent Salt Collisions

With `b` uniformly and independently drawn random salt bits, the number of possible salt values is `2^b`. With `n` salt generations, when collision probability is small, the probability of at least one colliding pair is approximately:

```text
P(salt_collision) ≈ n × (n - 1) / (2 × 2^b)
```

For a hypothetical example generating one billion independent 128-bit salts, the probability of a colliding salt pair is roughly `1.5 × 10^-21`. Therefore, a 128-bit random salt is practically sufficient to avoid collisions even at large scale; each value still **does not need to be kept secret**.

**Do not confuse:** 128 random bits of salt **do not add 128 bits of secret entropy to the password**. When the hash leaks, the salt is known too. If a user picks a uniformly random six-digit PIN, the entropy of the **PIN** remains roughly `log2(10^6) ≈ 19.93 bits`.

### 4.2. Why Not Use Email, User ID, or Timestamp?

An ID may differ between users, yet it is often predictable, prone to collision in some contexts, long-lived, and does not automatically change during a rehash. A low-resolution timestamp can also be shared across multiple records. Public identifiers **do not fully satisfy the goals of a unique random salt per hash creation**.

If you want to store an account identifier, store it separately for identification purposes. Salt should be generated by the password hashing library itself; there is no need to "invent" salts from business data.

## 5. Distinguishing Public Salt from Secret Pepper

| Property | Salt | Pepper |
| --- | --- | --- |
| Needs to be kept secret? | **No** | **Yes** |
| Typical scope | Unique random per hash | Secret managed per system / key version |
| Where stored? | In the hash string, typically in DB | Secret vault, HSM, or key management environment **separate from DB** |
| Goal | Separate hashes, limit precomputed tables / computation reuse | Add friction when the hash DB leaks while the pepper vault remains safe |
| On password change / rehash | Generate new salt | Handle according to pepper version / rotation policy |
| If known | Does not render salt "useless"; protection still depends on password and KDF | Loses the extra secret layer, requires evaluating rotation/response |
| Mandatory for every system? | **Having proper salt** is foundational for modern password hashing | Depends on architecture and secret management capability |

Pepper **does not replace salt**. Using a shared secret pepper while omitting unique salts still allows accounts with the same password to produce identical verification values in some designs, and complicates key handling.

Pepper should also not be combined arbitrarily via tricks like string concatenation followed by manual SHA-256 hashing. If deploying a pepper layer, use an analyzed scheme—such as an HMAC step with a separately managed secret key per library or applicable standard guidance—and plan for rotation, key loss, rollback, and account recovery. Losing a pepper can make existing hashes unverifiable; leaking a pepper must be treated as a key compromise incident.

**Scenario:** An attacker steals a database backup containing Argon2id hashes and salts. This remains a serious incident because they have the data to test passwords offline. If the system also has a secure pepper outside the DB, that layer *can* raise attack cost while the pepper remains uncompromised. However, with salt alone, the attacker already knows it directly from the record; that matches the design model, not a "secret salt leak".

## 6. Argon2id Practice: Automatically Generated Salt Embedded in the Hash String

Python example using **`argon2-cffi`** to illustrate the workflow. This is the core hash creation and verification logic, **not yet** including a full production login API.

```bash
pip install argon2-cffi
```

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

# Parameters for illustration; must be benchmarked on the deployment environment.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def hash_for_storage(password: str) -> str:
    # hash() automatically creates a new random salt on every call.
    # The returned string already contains the salt, algorithm, and parameters.
    return hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        # verify() reads the salt and cost from stored_hash.
        return bool(hasher.verify(stored_hash, password))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def upgrade_after_successful_login(password: str, stored_hash: str):
    if not verify_password(password, stored_hash):
        return False, None

    if hasher.check_needs_rehash(stored_hash):
        # This is a new hash, with a new salt.
        return True, hasher.hash(password)
    return True, None
```

In a real flow, after successful verification and when an upgrade is needed, the new hash must be saved using a **conditional update** (comparing against the currently stored hash) so a concurrent password change is not overwritten. Verification operations require rate limiting, CPU/RAM load caps, and account policy checks. Never log passwords, full hashes, or tokens.

### 6.1. Key Test: Same Password, Two Salts

```python
password = "mat-khau-vi-du-khong-dung-that"

hash_a = hash_for_storage(password)
hash_b = hash_for_storage(password)

assert hash_a != hash_b
assert verify_password(password, hash_a)
assert verify_password(password, hash_b)
assert not verify_password("mat-khau-sai", hash_a)
```

Because the library generates a random salt on each call, the two hashes usually differ, yet both verify successfully against the same password. This is the right way to test salt's effect; **do not print the two hashes to the console or logs**.

Note that accidental collision probability is not strictly zero; the test should not be interpreted as an absolute mathematical proof. Under secure salt generation conditions, the collision probability across two calls is tiny.

### 6.2. Why Not Pass a Fixed Salt Manually?

The following pseudocode is an **anti-pattern**:

```text
GLOBAL_SALT = "myapp-salt-2026"  # WRONG: fixed for all accounts

function register(password):
    return PasswordKDF(password, GLOBAL_SALT, cost)
```

When all accounts share one salt, identical passwords yield identical outputs and test computations can be shared. Changing the fixed string from `"myapp-salt-2026"` to a "harder-to-guess" string still does not fix the **shared salt** problem. A fresh random salt must be generated for each hash.

Similarly, do not treat Base64/hex encoding of the salt as a "hiding mechanism": Base64 and hex are solely **representational encodings**, not security or keyed encryption.

## 7. When a Hash Database Leaks: What Is Exposed and What Is Not?

Suppose the `users` table contains `user_id` and `password_hash` with salted Argon2id strings. If the table is copied, an attacker can see:

- The algorithm format and potentially infer part of an account's hash upgrade history.
- Each record's salt, cost parameters, and hash output.
- Sufficient data to test candidate passwords offline against existing hashes, unless another secret layer such as a separately managed pepper is present.

However, the attacker **does not obtain plaintext passwords by decrypting the hashes**, because password hashing is not encryption reversible with a key. They must test candidates, prioritizing common/leaked passwords from other datasets, and compute the KDF using the record's salt/cost.

### Impact of Safeguards

| Protective component | When the hash DB leaks |
| --- | --- |
| Unique random salt | Prevents hash reuse across different salts and degrades precomputed tables |
| Argon2id or appropriate dedicated KDF | Makes each attempt consume CPU, memory, and/or substantial computation |
| Hard-to-guess, unique passwords | Reduces the chance an attacker's top candidates match the real password |
| Pepper kept in a separate secret manager | Can add a barrier if the attacker does not obtain the pepper |
| Rate limiting on APIs | Primarily reduces **online** guessing, **does not** limit trial loops against copied hashes |
| MFA/passkeys | Reduces risk of login using a known password, depending on the authentication model |

**Thus, "public salt" does not mean "hashes can be safely exposed publicly."** Salt is designed to be cryptographically public, while the hash table must still be protected via access controls, data export restrictions, backup protection, anomalous access detection, and incident response procedures.

If only the **salt** is seen without the hash or other secret data, the salt itself generally does not allow verifying or guessing a password. Conversely, when **both salt and hash leak together**, it must be treated as a credential exposure incident, with impact assessment and action per the security plan.

## 8. Designing Storage and Upgrades for Salted Hashes

### 8.1. Storage Structure

Minimal accounts table example:

```sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    login_id VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
```

A complete PHC string typically contains **algorithm, version, cost, salt, and hash**, so a separate `salt` column is unnecessary in this case. For libraries storing in other formats, ensure the storage layout retains all data needed for verification and version upgrades. Never store `password_plaintext`, and never keep decryptable passwords for "reset support".

### 8.2. Registration, Password Change, Password Reset, and Rehash

| Event | How salt is handled |
| --- | --- |
| New registration | KDF creates a **new salt**, stored with hash and parameters |
| Login verification | Uses the **exact stored salt**, no new salt generated for matching |
| User changes password | Hash the new password using a **new salt** |
| Password reset | After verifying the reset flow, hash the new password using a **new salt** |
| Cost upgrade after successful login | Create a new hash from the just-verified password and a **new salt**, save via conditional update |
| Checking legacy hash after new release deploy | Use algorithm, parameters, and salt recorded in the old hash; do not interpret using current default cost |

Specifically, **you cannot take an old bcrypt hash and directly convert it into an Argon2id hash of the original password** without knowing that password. You must verify when the user logs in, then hash the password just provided using Argon2id and a new salt; if the user cannot log in, use a secure password reset workflow.

**Implementation boundary:** Do not blindly trust formats/costs extracted from an invalid or tampered record. Malformed or unsupported hash strings must be safely rejected. Configurations and parsers should prevent abnormal cost values from causing resource exhaustion during processing. These details depend on the library and require dedicated testing.

## 9. Misconceptions About Public Salt

| Misconception | Correct understanding |
| --- | --- |
| "If salt leaks, all protection is lost." | Salt is designed to be public. It still prevents reusing precomputed results across different salts. |
| "Salt must be encrypted before storing in DB." | Not required to achieve salt's purpose; encrypting salt does not replace random salts and a proper KDF. |
| "A 128-bit salt adds 128 bits of strength to the password." | No; public salt does not increase the password's secret entropy. |
| "Using one long fixed salt for the application is enough." | No; every hash record needs its own unique salt. |
| "User ID is unique so it can replace salt." | Not recommended; proper salt should be random and freshly generated for each hash creation. |
| "With salt, we can hash directly with SHA-256." | No; SHA-256 is still too fast for password storage, even with salt. |
| "Salt stops brute force on the API." | Salt mainly helps protect when hashes leak; APIs still need guess rate controls, MFA, and session management. |
| "With salt, there is no need to benchmark Argon2id." | No; salt does not make the KDF inherently resource-intensive enough; cost still must be chosen appropriately. |
| "To verify a login, generate a new salt." | Wrong; must use the stored salt to check an existing hash. A new salt is for **creating a new hash**. |
| "Salt and pepper are different names for the same concept." | Salt is public and unique per hash record; pepper is secret and requires a separate key management lifecycle. |

## 10. Guided Practice Exercises

### Exercise 1 — Two Users with the Same Password

**Prompt:** A and B both choose the password `MộtVíDụ!`. The system uses the same Argon2id version and same cost, but generates independent random `S_A` and `S_B`. Predict whether the two hashes will be equal; which salt must be used to verify A?

**Suggested answer:** The two hashes will almost certainly differ if the two salts differ. To verify A, `S_A` stored inside A's hash must be used; do not use B's salt and do not generate a new salt when matching.

### Exercise 2 — Salt Read Alongside Hash

**Prompt:** An administrator discovers a copy of the `users` table (containing PHC strings) was downloaded without authorization. Because salt is inside the string, has a "salt key been compromised"?

**Suggested answer:** Salt is not a secret key; there is no "salt key revocation" operation in the sense of pepper. However, the hashes have leaked and can be attacked offline. You must trigger incident response, identify affected accounts and hashes/costs, consider password resets or other protective measures, monitor for abuse, and address the root cause of the data leak.

### Exercise 3 — Choosing Salt Using a Timestamp

**Prompt:** Someone proposes using `salt = user.created_at` because that value "differs per user" and is already stored. Evaluate the proposal.

**Suggested answer:** Timestamps can collide, are predictable, and do not automatically change when a user updates their hash. They are not equivalent to a fresh random salt for each hash creation. Use a CSPRNG or the library's `hash` API to generate a unique salt.

### Exercise 4 — Upgrading from bcrypt to Argon2id

**Prompt:** An application stores properly salted bcrypt hashes and is now migrating to Argon2id. Should it preserve the bcrypt salt when creating the new Argon2id hash?

**Suggested answer:** Once the password has been verified successfully, let the Argon2id library **generate a new salt** matching its own format and requirements; store the full new hash string. Keep the bcrypt verification path for unmigrated hashes during the transition period. There is no secure bulk conversion from a bcrypt hash to an Argon2id hash of the original password without knowing the password.

### Exercise 5 — Why Doesn't Salt Replace Cost?

**Prompt:** A system uses a 128-bit random salt but hashes with `SHA256(password || salt)`. Can it be considered safe against GPUs because it has salt?

**Suggested answer:** No. Salt prevents sharing precomputed results across salts, yet each SHA-256 trial remains very fast on powerful hardware. A dedicated KDF such as Argon2id, scrypt, bcrypt, or PBKDF2-HMAC per technical constraints, benchmarked cost, and hard-to-guess passwords are required.

## 11. Implementation and Self-Assessment Checklist

- [ ] Salt is generated using a CSPRNG, unique per hash record, typically around 16 bytes when configurable.
- [ ] Salt is stored completely enough to verify the hash, ideally in the library's standard hash string format.
- [ ] System-wide static salt, email, sequential ID, or timestamp are not used as salt.
- [ ] At verification time, the old salt is taken from the hash record; a new salt is generated only when creating a new hash.
- [ ] Salt is not confused with pepper, nor are salt bits counted as secret password entropy.
- [ ] A dedicated KDF and appropriate cost parameters are used; not replaced by salted direct SHA-256.
- [ ] Hash, salt, and parameters are handled in a versioned format supporting verification and upgrades of legacy hashes.
- [ ] Hash tables and backups are protected from unauthorized access; passwords or full hashes are not written to logs.
- [ ] Login API has attempt limits, KDF load controls, MFA where appropriate, and secure session management.
- [ ] Tested that the same password generates two different hashes, verify still succeeds, wrong passwords are rejected, and rehash gets a new salt.

**Completion criteria:** You can explain why salt is **public yet still useful**, distinguish it from pepper, demonstrate its effect against duplicate hashes and precomputation, practice proper hashing/verification with Argon2id, and evaluate salt's limitations when passwords are weak or the hash database leaks.

### References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): how to use salt, pepper, KDF selection, and hash upgrades.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2 structure, salt, parameters, and related format.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): guidance on authentication, password handling, and authenticator secret storage.
- Documentation for the **exact version** of the KDF library in use: verify automatic salt generation behavior, hash format support, parameter limits, and legacy verification mechanisms.
