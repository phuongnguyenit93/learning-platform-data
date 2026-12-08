# Storing Passwords Using Salted, Cost-Tuned Key Derivation Functions

## 1. Why Not Store Passwords Directly?

An authentication system needs to verify whether a user knows their registered password. A server does not need to recover the original password to do so. Instead, the server stores a **password verifier** generated from the password using a dedicated key derivation function.

If the database is compromised, an attacker can obtain these verifiers and attempt offline password guessing. The goal of storage design is to make each guess consume substantial resources while making it difficult to share precomputed results across accounts.

Basic workflow:

1. Accept the password as bytes according to a consistent encoding convention.
2. Generate a unique, random salt for that credential.
3. Run a password-based key derivation function (password KDF) with the salt and cost parameters.
4. Store the algorithm, version, parameters, salt, and derived output.
5. Upon login, retrieve the stored verifier, re-run the same KDF on the user-entered password, and compare the result using an appropriate mechanism.

General model:

\[
verifier = KDF(password, salt, parameters)
\]

The salt and parameters are typically stored alongside the verifier. They do not need to be kept secret. Some systems add a **pepper**, which is a server-side secret managed separately and not stored in the account database.

## 2. Fast Hashes Are Unsuitable for Storing Passwords

### 2.1. General-Purpose Cryptographic Hashes

Functions such as MD5, SHA-1, SHA-256, or SHA-512 are designed to compute quickly over arbitrary data. High speed is beneficial for checksums and many cryptographic applications, yet detrimental when storing password verifiers: an attacker can test massive numbers of candidate passwords in a short time, especially using GPUs or specialized hardware.

Never store directly:

\[
SHA256(password)
\]

Nor should you manually concatenate a salt and hash once:

\[
SHA256(salt \parallel password)
\]

Adding a salt does not turn a fast hash into a password KDF. A salt defeats shared lookup tables and forces each account to be guessed individually, yet guessing speed remains far too high if the underlying function is merely a fast hash.

### 2.2. Intentionally Resource-Intensive Password KDFs

Password KDFs are designed so that computing each verifier incurs significant cost. Common algorithms:

- **Argon2id:** a modern choice generally preferred when supported by libraries and platforms. It can consume substantial memory and time, raising the cost of parallel attacks.
- **scrypt:** a memory-hard KDF that uses significant memory to raise the cost for specialized hardware.
- **bcrypt:** a password hashing algorithm with an adjustable cost factor that has seen widespread long-term use.
- **PBKDF2:** an HMAC-based KDF using an iteration count; useful in environments requiring compatibility or compliance with specific standards, yet lacking the memory-hard properties of Argon2id/scrypt.

Do not design your own password hashing algorithm by iterating SHA-256 or combining multiple hashes in an ad-hoc manner. Use a vetted cryptographic library providing APIs for salt generation, parameter encoding, and verification.

### 2.3. Distinguishing Hashes, Encryption, and KDFs

| Mechanism | Can Recover Original Data? | Primary Purpose | Use for Storing Password Verifiers? |
|---|---|---|---|
| Fast cryptographic hash | No | Produce digests, check integrity | Do not use directly |
| Symmetric encryption | Yes, with decryption key | Keep data confidential that may need to be read back | No |
| Password KDF | No practical inverse; must test candidate passwords | Generate verifiers/keys with tunable cost | Yes |
| Memory-hard password KDF | No practical inverse; must test candidate passwords | Raise password-guessing cost using compute and memory resources | Often the preferred choice |

Login passwords never need to be decrypted back. If an application needs to forward raw passwords to another system, revisit the authentication design and trust boundaries.

## 3. Salt: A Unique Random Value per Password

### 3.1. What Is a Salt?

A **salt** is a random byte sequence generated specifically for each password creation or change. The KDF takes both the password and the salt:

\[
verifier = KDF(password, salt, parameters)
\]

Two accounts using the same password with different salts produce different verifiers. This prevents an attacker from computing one hash for a password and using that result to test large numbers of accounts simultaneously.

A salt is not a second password and does not need to be kept secret. Salts are typically stored publicly alongside the verifier so the system can recompute on login.

### 3.2. Salts Must Be Random and Unique

Salts should be generated from the OS or cryptographic library's **cryptographically secure random number generator (CSPRNG)**. Never use:

- Usernames or email addresses as salts.
- Current timestamps or account sequence numbers.
- `rand` functions or non-cryptographic PRNGs.
- A fixed salt shared across all accounts.
- Short or predictable salts.

A common length is at least 16 random bytes per new verifier, unless the chosen standard or library specifies otherwise. Critically, use the password KDF library's built-in salt generation API when available and follow library guidelines.

### 3.3. Does a Salt Prevent Guessing Weak Passwords?

A salt does not make a weak password strong. If a user chooses a common password, an attacker can still guess that password for each account individually by running the KDF with that account's salt.

A salt helps:

- Prevent a single rainbow table from working across multiple salts.
- Prevent quick detection of accounts sharing the same password merely by comparing verifiers.
- Force an attacker to evaluate every candidate separately per salt.

A salt does not:

- Increase password entropy.
- Prevent offline guessing if the verifier database leaks.
- Replace a slow or memory-hard KDF.
- Replace MFA, login rate limiting, or sound password policies.

## 4. KDF Cost and Parameter Selection

### 4.1. Costs Must Be Tunable

Password KDFs typically expose parameters affecting required resources:

- **Memory cost:** amount of memory consumed by the algorithm.
- **Time cost / iterations:** number of rounds or passes.
- **Parallelism:** concurrency level or number of lanes/workers used.
- **Output length:** length of the derived output.
- **Salt length:** length of the salt.

Parameter semantics and interactions depend on the algorithm. For instance, Argon2id has memory cost, time cost, and parallelism; PBKDF2 primarily tunes iteration count; bcrypt uses a cost factor that scales processing time exponentially.

### 4.2. Increasing Cost Has Two Sides

Higher cost makes each offline guess more expensive, yet also makes the server consume more CPU and RAM for every legitimate login.

If configured too low, verifiers are easier to guess. If configured too high, concurrent logins can exhaust RAM, spike latency, or create denial-of-service conditions.

Therefore, selecting parameters is a trade-off among:

- Protection level against offline attacks.
- System hardware and resource constraints.
- Expected concurrent login rate.
- Latency budget per authentication attempt.
- Deployment requirements across different regions or server tiers.

### 4.3. Benchmark on the Deployment Environment

Do not copy parameters from another machine without measuring. Benchmark on hardware and configurations close to production:

1. Choose an algorithm supported by your library and suitable for deployment requirements.
2. Start from parameters recommended in current security documentation for the algorithm/library.
3. Measure actual verification time and RAM usage for a single request.
4. Test under concurrent load, not only a single isolated run.
5. Select a target latency the system can tolerate.
6. Bound concurrent KDF executions and apply rate limits.
7. Record parameters so cost can be increased in future deployments.

A single isolated benchmark is insufficient. Measure tail latency and total RAM consumption when many users log in simultaneously.

### 4.4. Example Concurrent Memory Estimation

Suppose a KDF configuration uses roughly 64 MiB per verification. If 100 verifications are allowed to run concurrently, the memory used by KDF calls alone is approximately:

\[
64 \text{ MiB} \times 100 = 6400 \text{ MiB}
\]

This figure excludes memory used by the application, runtime, caches, operating system, and other processes. Thus, parameters fine for one request may fail when the server hits a large login burst.

Operational mitigations include concurrency limits, bounded queues, rate limiting, and monitoring latency/RAM. Do not drop cost excessively merely to mask a capacity design issue.

## 5. Common Password KDF Algorithms

### 5.1. Argon2id

Argon2 is a password hashing/KDF algorithm designed to resist password guessing. Argon2id combines the memory access patterns of Argon2i and Argon2d to balance resistance against side-channel leaks with efficiency against hardware attacks.

Key parameters:

- **m:** memory cost, typically expressed in KiB in PHC strings.
- **t:** time cost, number of iterations.
- **p:** parallelism, number of parallel lanes.
- **salt:** per-verifier salt.
- **hash_len:** output length.

Argon2id is generally a strong default choice for new applications when reliable libraries and deployment environments support it. Both parameters and version must be stored in the verifier format so verification and future upgrades remain possible.

### 5.2. scrypt

scrypt is designed to consume substantial memory, making parallel guessing sweeps far costlier. Key parameters include:

- **N:** primary cost factor, typically required to be a power of 2 by APIs.
- **r:** block size.
- **p:** parallelism factor.
- Salt and output length.

Use parameters appropriate for the library and check memory limits. Invalid or excessively high parameter values can cause verification requests to fail or exhaust server resources.

### 5.3. bcrypt

bcrypt is based on Blowfish key setup and has an adjustable cost factor. Increasing cost increases computation time exponentially. bcrypt is widely supported and useful when compatibility with existing systems is required.

Be mindful of traditional bcrypt's input length limit, commonly described as 72 bytes. If an application accepts longer passwords, understand the exact library behavior and maintain a clearly designed transition strategy; never silently truncate strings or insert an arbitrary pre-hashing step.

bcrypt lacks an independently tunable memory cost like Argon2id/scrypt, so its resistance to parallel hardware differs from memory-hard KDFs.

### 5.4. PBKDF2

PBKDF2 applies a PRF, typically HMAC with SHA-256 or SHA-512, iterated over a configured count. Parameters include:

- PRF/hash function.
- Iteration count.
- Salt.
- Output length.

PBKDF2 is broadly supported and may suit environments needing a widely standardized option or specific compatibility/FIPS compliance. However, PBKDF2 mainly increases CPU cost and does not consume memory in a memory-hard manner like Argon2id/scrypt.

### 5.5. Choice Comparison

| Algorithm | How Cost Increases | Strengths | Notes |
|---|---|---|---|
| Argon2id | Memory, time, parallelism | Modern choice, memory-hard | Must benchmark RAM and concurrency |
| scrypt | N, r, p; high memory usage | Memory-hard, long track record | Parameters can cause steep RAM growth |
| bcrypt | Cost factor | Broad compatibility, adaptive | Traditional 72-byte input limit; no tunable memory cost |
| PBKDF2 | Iteration count and PRF | Broadly standardized, easy to integrate in some environments | CPU-hard, not memory-hard |

No single parameter set is optimal for every system. Prefer maintained algorithms, vetted libraries, and upgradeable parameters.

## 6. Verifier Format to Store

### 6.1. Do Not Store Only a Bare Hash String

To verify in the future, the system needs to know the algorithm, version, and parameters used. A record should contain:

- Algorithm identifier.
- Algorithm or format version.
- Cost parameters.
- Salt.
- Derived output (hash output).
- Pepper/key identifier version if used.
- Update timestamp or migration metadata if needed.

Never store the original password. Never encrypt verifiers with a key that can decrypt back to passwords; verifiers are designed to be practically irreversible.

### 6.2. PHC String Format

Many libraries support the PHC string format, encoding algorithm name, version, parameters, salt, and output in a single string.

Illustrative Argon2id format example:

`$argon2id$v=19$m=65536,t=3,p=2$<salt-base64>$<hash-base64>`

Actual strings are generated by the library; do not manually construct strings from this example. Self-describing formats tell the system which algorithm and parameters to use during verification and support checking whether a rehash is needed.

### 6.3. Schema Design

A relational schema might store:

| Field | Content | Notes |
|---|---|---|
| user_id | User key | Never use as salt |
| password_verifier | PHC string or equivalent encoding | Holds algorithm, parameters, salt, and output |
| pepper_key_id | Pepper key version if used | Never store the pepper value |
| password_changed_at | Password change timestamp | For operations and auditing |
| credential_version | Credential version | Can be used to invalidate sessions/tokens |

Algorithm/salt/parameter fields can be stored separately instead of a PHC string, provided the format is unambiguous, versioned, and strictly validated. Avoid schemas with just a column named `password` lacking encoding or algorithm definitions.

## 7. Registration and Verification Workflows

### 7.1. On Registration or Password Change

Workflow:

1. Validate password policy and input size limits.
2. Normalize encoding according to a consistent convention.
3. Call the password KDF library to generate a fresh salt and verifier.
4. Save the verifier and metadata in a transaction.
5. Never write passwords into logs, traces, analytics, or error messages.
6. After a successful update, invalidate old sessions/tokens according to policy.

Never reuse an old salt when a user sets a new password. Every new verifier must receive a fresh salt.

### 7.2. On Login

Workflow:

1. Look up the verifier by account.
2. If the account exists, read the algorithm, salt, and parameters from the verifier.
3. Validate that the verifier format is valid and parameters lie within system-allowed bounds.
4. Run the same KDF with the submitted password.
5. Compare output securely, typically handled by the library's verify function.
6. If valid, check whether a rehash is needed with updated parameters.
7. If rehashing, persist the new verifier in a transaction.
8. Issue session/tokens after authentication and additional checks succeed.

Never parse an untrusted verifier string and allow arbitrary cost parameters. If the database is tampered with, an attacker could set enormous parameters to make every login consume excessive CPU/RAM. Bound accepted algorithms/versions/costs on the server.

### 7.3. Constant-Time Comparison

After computing the output, avoid string comparisons that short-circuit at the first differing byte when the library provides a dedicated verify function. Constant-time comparison reduces timing leaks regarding differing byte positions.

In practice, use the password KDF library's verify API. This API typically decodes the verifier format, executes the KDF, and performs the comparison as designed by the library. Do not reimplement verification logic without a clear technical reason.

### 7.4. Error Messages and Account Enumeration Prevention

For clients, login responses should avoid revealing whether an account exists. For instance, use a generic message like “invalid credentials” rather than distinguishing “unknown user” from “wrong password”.

Systems also need rate limiting per account, source address, and appropriate risk signals. Online rate limits slow password guessing through the login interface; password KDFs raise offline guessing costs if verifiers are stolen. The two measures address different attack surfaces.

## 8. Python Example with Argon2id

The following example uses the `argon2-cffi` package. Illustrative parameters must be benchmarked and tuned for your actual environment's hardware, latency, and concurrency.

~~~python
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, e.g., 64 MiB
    parallelism=2,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

def create_password_verifier(password: str) -> str:
    if not isinstance(password, str):
        raise TypeError("password must be text")

    # PasswordHasher generates a random salt automatically and returns a PHC string.
    return password_hasher.hash(password)

def verify_password(password: str, stored_verifier: str):
    try:
        valid = password_hasher.verify(stored_verifier, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, None

    if not valid:
        return False, None

    upgraded_verifier = None
    if password_hasher.check_needs_rehash(stored_verifier):
        upgraded_verifier = password_hasher.hash(password)

    return True, upgraded_verifier
~~~

Applications call `create_password_verifier()` on registration or password change. On login, call `verify_password()`; if a new verifier is returned, update the database record after successful authentication.

This example omits rate limiting, database transactions, pepper, policy checks, and session management. Never log the `password` argument or PHC string. In production, pin library versions, monitor security advisories, and enforce resource limits on concurrent KDF runs.

## 9. Pepper: An Additional Secret Outside the Database

### 9.1. How Pepper Differs from Salt

A **pepper** is a server-side secret used additionally during verifier creation or verification. Unlike a salt, a pepper is not stored in the account database.

| Property | Salt | Pepper |
|---|---|---|
| Needs to be random? | Yes, unique per verifier | A system-managed secret key |
| Where is it stored? | Alongside the verifier | Secret manager, HSM, or isolated secret config |
| Needs to be kept secret? | No | Yes |
| Shared across accounts? | No | May be shared per scope/key version |
| Role | Prevents precomputation and linking verifiers across accounts | Adds a layer of protection if the database leaks alone |

### 9.2. Managing Pepper

A pepper must be managed like a secret key:

- Never commit it into source code or images.
- Never store it in the users table.
- Restrict read access via secret manager/KMS/HSM.
- Maintain a key identifier/version to support rotation.
- Never write the pepper or sensitive derived material to logs.
- Maintain backup, recovery, and key-replacement procedures.

Do not concatenate a pepper onto a password with an ad-hoc string before calling a KDF. Use a pepper mechanism supported by library documentation or a security-reviewed design. A common construction applies HMAC with an isolated pepper key over the KDF output, provided exact order, encoding, versioning, and comparison are consistent; avoid custom variants when standard library solutions exist.

### 9.3. Rotation and Losing the Pepper

If a pepper is rotated, the system must remain able to verify legacy verifiers during a transition period. Store a key identifier and keep the old key in the secret manager until accounts are rehashed on subsequent successful logins.

If a pepper is lost with no secure backup, the system may be unable to verify verifiers depending on that key. When a pepper leaks, assess impact, rotate keys per plan, and potentially force password resets. A pepper does not replace salts or password KDFs.

## 10. Rehashing When Parameters or Algorithms Change

### 10.1. Why Rehash?

Hardware grows faster over time and security guidance evolves. A verifier created years ago may use low cost or a no-longer-recommended algorithm.

If the library provides `check_needs_rehash()`, `needsRehash()`, or an equivalent API, use it to detect verifiers needing an upgrade.

### 10.2. Rehashing on Successful Login

During a valid login, the server has the user-submitted password in the form required to compute a new verifier. It can:

1. Verify using the legacy algorithm and parameters.
2. On success, generate a fresh salt and verifier using the current algorithm/cost.
3. Update the verifier in a transaction.
4. Complete login only when the credential update policy has been handled consistently.

You cannot migrate a legacy hash to Argon2id simply by feeding the old hash as input into Argon2id if your goal is verifying original passwords with proper semantics. The proper method uses the freshly verified password to build the new verifier.

### 10.3. Migrating from Fast Hashes

If a legacy system stored `SHA256(password)` or a salted fast hash, original passwords cannot be recovered for bulk migration. Options:

- Rehash the original password with the new KDF upon successful user login.
- Force password resets for accounts that can no longer be verified safely.
- Use a time-boxed transition window, track remaining legacy accounts, and retire legacy support after the deadline.

Never silently wrap legacy hashes as “new passwords” inside another verifier, because if the new database leaks, the legacy hash remains an independent secret vulnerable to fast offline guessing.

## 11. Password Encoding, Length, and Unicode

### 11.1. Defining Input Bytes

Password KDFs operate on bytes, whereas UIs typically supply Unicode strings. Applications must explicitly specify:

- Whether strings are encoded as UTF-8 or another encoding.
- Whether Unicode normalization is applied.
- Whether case and whitespace are preserved.
- Whether maximum limits count bytes or characters.
- How legacy clients are handled when rules change.

If two logins turn the same displayed string into different bytes, verifiers will not match. Never silently trim whitespace, alter casing, or normalize differently than when the verifier was created.

### 11.2. Unicode Normalization

Two Unicode strings can look identical yet use different code point sequences. If a product chooses normalization, it must apply the exact same normalization form prior to the KDF across registration, login, and password changes.

Changing normalization after accounts exist can lock users out. If rules must change, design an explicit migration/version strategy rather than changing normalization on only one code path.

### 11.3. Input Size Limits

Maximum limits prevent oversized requests from exhausting memory or time. Yet limits must be generous enough to support long passphrases and password managers. Distinguish byte limits from character limits, handle valid UTF-8, and reject overly long inputs consistently.

Never silently truncate passwords. Truncation can collapse distinct passwords into the same input and cause compatibility bugs.

## 12. Common Design Mistakes

**Using single-pass SHA-256.** Fast hashes allow testing huge numbers of passwords per second; use a dedicated password KDF.

**Using the same salt for all accounts.** Allows precomputation to be shared across accounts with identical passwords. Generate a unique random salt per verifier.

**Using the username as salt.** Usernames are typically public, mutable, and not guaranteed random. Salts must be generated via CSPRNG.

**Keeping the salt secret instead of a pepper.** Salts are designed to be stored alongside verifiers. If an extra secret is needed, manage a pepper separately.

**Setting cost too low for fast logins.** Lowers offline attack costs. Benchmark and balance latency with protection.

**Setting cost too high without measuring concurrency.** Multiple concurrent KDFs can exhaust RAM/CPU and cause DoS.

**Writing custom password hashing algorithms.** Flaws in design, encoding, or parameters can break guarantees. Use maintained, dedicated libraries.

**Comparing outputs with early-exit comparison.** Use dedicated verify APIs or appropriate constant-time comparison.

**Never upgrading old verifiers.** Store metadata and check for rehashing after successful logins.

**Logging passwords for debugging.** Logs, traces, crash reports, and analytics persist long-term and are accessed by many systems. Never log passwords, peppers, or secrets.

**Accepting arbitrary verifier parameters.** Bound accepted algorithms, versions, and costs to prevent tampered database records from triggering abnormal resource consumption.

## 13. Secure Operations for Authentication Systems

Good password storage combines multiple layers:

- Use modern password KDFs and vetted libraries.
- Generate a fresh random salt for every verifier.
- Select cost via benchmarks on the deployment environment.
- Bound concurrency and enforce rate limits to protect resources.
- Use MFA or passkeys where aligned with product requirements.
- Return generic login errors to reduce account enumeration.
- Monitor authentication failure rates, KDF latency, and RAM/CPU load.
- Gradually rehash legacy verifiers and plan retirement of obsolete algorithms.
- Protect databases, secret managers, and read permissions on verifiers.
- Never log passwords, peppers, or authentication tokens.
- Maintain password reset, session revocation, and database/pepper compromise response procedures.

Password KDFs primarily protect verifiers when stored data is stolen. They do not protect users from phishing, device malware, keyloggers, session theft, or compromised endpoints. Thus, authentication must be treated as a multi-component system.

## 14. Example Data Flow from Registration to Login

    Registration
    Password (UTF-8)
          |
          v
    Validate length / policy
          |
          v
    Password KDF + fresh random salt
          |
          v
    Encoded verifier + algorithm + cost
          |
          v
    Store in credential database

    Login
    Password (UTF-8) -----> Load stored verifier
          |                         |
          +------------+------------+
                       v
              Verify with stored
              algorithm / salt / cost
                       |
                 +-----+-----+
                 |           |
               Invalid      Valid
                 |           |
             Reject       Check rehash
                             |
                      +------+------+
                      |             |
                    Needed        Current
                      |             |
                Create new       Keep verifier
                verifier         unchanged
                      |             |
                      +------+------+
                             |
                       Continue login
                       and session policy

The diagram shows two distinct operations: creating a new verifier on registration/password change and verifying a stored verifier on login. Parameters stored with the verifier tell the server how to verify legacy records and decide whether an upgrade is needed.

## 15. Connection to Computer Systems Foundations

Storing passwords with password KDFs connects multiple system layers:

- **Data representation:** Unicode passwords need consistent byte encoding; salts and outputs require explicit storage formats.
- **CPU and memory:** Argon2id/scrypt use compute and memory resources to raise password-guessing cost.
- **Operating systems:** OS CSPRNG supplies random salts; schedulers and resource limits affect concurrent login processing.
- **Memory and storage:** verifiers reside in databases; peppers belong in isolated secret managers/HSMs.
- **Networking:** rate limiting, TLS, and anti-enumeration protect online login paths.
- **System security:** MFA, session management, password resets, auditing, and incident response complement password KDFs.
- **Software lifecycle:** algorithm and parameter metadata enable gradual rehashing as standards or hardware evolve.

When designing password storage, specify the algorithm and library, salt generation, cost parameters, input encoding, verifier format, resource limits, verification method, and rehash plan. Original passwords never need to be stored or decrypted; the system only needs a verifier strong enough to make offline guessing expensive.
