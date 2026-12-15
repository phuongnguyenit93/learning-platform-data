# What Is PBKDF2?

**Chapter:** PBKDF2  
**Topic:** What Is PBKDF2  
**Module scope:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — securely storing and verifying passwords against offline guessing threats, distinguishing password hashing from conventional encryption, comparing Argon2id/bcrypt/scrypt/PBKDF2, using salts, tuning cost, upgrading hashes, and protecting login flows.

## Learning Objectives

After this lesson, learners can:

1. Explain how **PBKDF2 (Password-Based Key Derivation Function 2)** works and why it differs from a single SHA-256 computation.
2. Distinguish **password, salt, HMAC pseudorandom function, iteration count, derived key length**, and the verifier string used for storage.
3. Analyze PBKDF2's limitations against **offline guessing**, especially how it differs from **memory-hard** KDFs such as Argon2id and scrypt.
4. Use standard libraries to create and verify PBKDF2-HMAC-SHA256 passwords with unique random salts, compare results safely, and bound input data.
5. Build a plan to measure performance, tune `iterations`, upgrade legacy verifiers, and protect login endpoints from abuse.

## 1. Definition of PBKDF2

**PBKDF2** is a password-based key derivation algorithm specified in **PKCS #5 / RFC 8018**. The algorithm takes a password, a salt, an iteration count, and a desired output length, then produces a derived byte sequence that can serve as a key or as part of a **password verifier**.

When used for **password storage**, the application does not store the plaintext password. The application stores a format containing information about the algorithm, salt, iteration count, and derived result. When a user logs in, the server runs PBKDF2 again with the candidate password and the stored parameters, then compares the result safely.

```text
On registration:
  password + random salt + iterations + HMAC-SHA256
              |
              v
      PBKDF2-HMAC-SHA256
              |
              v
  store {algorithm, iterations, salt, derived_key}

On login:
  candidate password + stored salt/iterations
              |
              v
      PBKDF2-HMAC-SHA256
              |
              v
   compare with stored derived_key -> match / mismatch
```

**Key takeaway:** PBKDF2 does not make a password "unguessable." It **increases the cost of checking each candidate password**. A common password such as `12345678` can still be among the first candidates an attacker tries, even if the KDF uses many iterations.

### PBKDF2 Is Not Password Encryption

Conventional encryption allows **recovering the plaintext when the decryption key is available**. PBKDF2 is a one-way derivation function for this purpose; there is no decryption operation to recover the original password from the verifier. When a user forgets their password, the system needs a **password reset flow** rather than "decrypting the hash."

PBKDF2 is also **not an encryption algorithm itself**. When PBKDF2 is used to derive an encryption key, a separate encryption algorithm (for example, a properly chosen authenticated encryption mode) performs the actual data encryption/decryption.

## 2. Why Not Just Use SHA-256?

SHA-256 is designed to compute hashes quickly; that is great for checking file integrity or serving as a building block in cryptographic protocols. However, high speed becomes a disadvantage when an adversary obtains a copy of the password table.

Suppose a database contains:

```text
user_id: 42
password_hash: SHA256(password)
```

An attacker can prepare a list of common passwords, compute SHA-256 in bulk on their own infrastructure, and compare against the leaked hashes. **Rate limiting at the login API has no effect** on this offline guessing attack.

Instead of hashing once quickly, PBKDF2 repeats a **pseudorandom function (PRF)** such as HMAC-SHA256 many times for each output block. Increasing the iteration count forces both the server and the guesser to pay more computational cost per candidate.

| Solution | Dedicated salt/work factor? | Implication against offline guessing |
| --- | --- | --- |
| `SHA256(password)` | No | Too fast to use alone as a password verifier |
| `SHA256(salt || password)` | Can have salt, **no** suitable work factor | Salt reduces precomputation, but each attempt is still very fast |
| `PBKDF2-HMAC-SHA256(password, salt, iterations)` | Yes | Increases CPU cost with the iteration count |
| Argon2id/scrypt | Yes, plus memory parameters | Increases CPU and memory cost, limiting the advantage of parallel hardware in many scenarios |

**Salt and iteration count are two distinct layers of protection.** A unique random salt per record limits result reuse and the detection of identical passwords. The iteration count makes testing a candidate more expensive. Missing a salt or using too few iterations both weaken the resilience of the password storage mechanism.

## 3. Components and Parameters of PBKDF2

PBKDF2 is commonly notated as:

```text
DK = PBKDF2(PRF, P, S, c, dkLen)
```

Where:

| Parameter | Meaning | Appropriate practice |
| --- | --- | --- |
| `PRF` | Pseudorandom function, usually HMAC with SHA-256 or SHA-512 | Specify the algorithm name explicitly; do not rely on ambiguous defaults |
| `P` | Input password as bytes | Define a UTF-8/Unicode policy; do not silently truncate or trim |
| `S` | Salt for the derivation | Generated with a CSPRNG, **unique per password**, typically at least 16 bytes |
| `c` | Iteration count, a positive integer | Choose from current guidance and benchmarks; store alongside the output |
| `dkLen` | Number of output bytes to derive | Use a length suited to the purpose; for the SHA-256 verifier example, choose 32 bytes |

Some systems call `c` `iterations` or `iteration_count`. It is the **work factor** of PBKDF2. Unlike Argon2id, PBKDF2 has no working memory budget parameter like `memory_cost` to create a memory-hard effect.

### Salt Must Be Random and Unique Per Hash

When creating a password verifier, each password-setting operation should generate a salt using a **cryptographically secure pseudorandom number generator** (CSPRNG). Do not use a username, email, timestamp, fixed string, or `Math.random()` as a salt. Salts generally **do not need to be kept secret**; they can be stored right alongside the PBKDF2 output.

If the same password is hashed twice with different salts, the two derived outputs are expected to differ. This does not prove the password is strong, but it reduces the benefit of precomputation or directly comparing hashes across users.

### Iterations Are Not Password Length

Increasing `iterations` does **not** lengthen the password and does not add entropy to the password the user chose. It only increases the work required to test a single candidate. One should not claim that "an 8-character password becomes a 16-character password" after raising the PBKDF2 iteration count.

### dkLen Differs From Iteration Count

`dkLen` is the output length. If PBKDF2-HMAC-SHA256 outputs 32 bytes, the hex string may contain 64 characters, but that is not 64 password characters. Increasing `dkLen` does not inherently provide brute-force resistance equivalent to increasing iterations or switching to a memory-hard KDF.

## 4. How Does PBKDF2 Work Internally?

PBKDF2 splits the derived output into one or more **output blocks**, each computed by an iterated PRF chain followed by XORing the intermediate values. Below is a condensed formula to understand the idea, not a guide to implementing it yourself:

```text
For block i:
  U_1 = PRF(P, S || INT_32_BE(i))
  U_2 = PRF(P, U_1)
  U_3 = PRF(P, U_2)
  ...
  U_c = PRF(P, U_(c-1))

  T_i = U_1 XOR U_2 XOR ... XOR U_c

Output:
  DK = concatenated blocks T_1 || T_2 || ...,
       then truncated to exactly dkLen bytes.
```

Here `INT_32_BE(i)` is the block index encoded as **4 bytes in big-endian order**; `||` is byte concatenation; `XOR` is bitwise XOR.

If PRF is HMAC-SHA256, each `U_j` value is an HMAC output using the password as the PRF key. To produce one output block, PBKDF2 must execute `c` consecutive PRF calls. The number of blocks needed depends on `dkLen` and the PRF's output length.

```mermaid
flowchart TD
    A["Password P + salt S + c rounds + PRF"] --> B["Compute U1 = PRF(P, S || block_index)"]
    B --> C["Iterate U2 ... Uc, each using the previous result"]
    C --> D["XOR U1 ... Uc to form output block Ti"]
    D --> E{"Enough dkLen bytes?"}
    E -->|No| F["Increment block_index and compute next block"]
    F --> B
    E -->|Yes| G["Concatenate/truncate output to dkLen bytes"]
```

Note in the formula: for each block, the PRF chain depends on the previous step's result, so **all rounds of the same block** cannot simply run completely independently. However, **different password candidates** can still be tested in parallel on GPUs/ASICs. This is one reason PBKDF2 does not share the memory-hard advantage of Argon2id and scrypt.

**Do not write your own PBKDF2 with an HMAC loop in production applications.** Standard libraries handle output lengths, byte representations, iteration counts, and protocol details far more reliably.

## 5. What Needs to Be Stored in the Database?

A PBKDF2 record for password verification needs to store **enough parameters to re-verify later**:

```text
account_id          = 42
password_scheme     = pbkdf2_hmac_sha256
scheme_version      = 1
iterations          = <value used>
salt                = <random bytes, safely encoded>
derived_key         = <PBKDF2 output bytes, safely encoded>
```

Example of an illustrative format:

```text
pbkdf2_sha256$600000$<salt-base64url>$<derived-key-base64url>
```

The number `600000` here is **only an example of representing a work factor**, not a claim that it is a mandatory level or suitable for all hardware at all times. `<salt-base64url>` and `<derived-key-base64url>` are placeholders, not real credential data.

**Do not store** plaintext passwords, "encrypted passwords to decrypt when forgotten," or intermediate values `U_1`...`U_c`. If a pepper is used, that secret must be kept **outside the database**, with a dedicated design and access controls.

### Hash Formats Should Be Versioned

A system's configuration changes over time. If only the 32-byte result string is stored without the salt, PRF, and iterations, the system will find it difficult or impossible to verify correctly once the default parameters are upgraded.

Metadata is **public information about the algorithm**, not a secret to hide. Security comes from hard-to-guess passwords, unique salts, a sufficiently costly KDF, and access controls over the data.

## 6. Threat Model: What Does PBKDF2 Protect Against?

### 6.1. When the Hash Database Leaks

Suppose an adversary has the full `salt`, `derived_key`, PRF, and iteration count. They still have to try candidate passwords, recompute PBKDF2, and compare. They no longer need to call the login API.

At this point, the cost per candidate depends on the PRF, the iteration count, and the attacker's optimized hardware. PBKDF2 can slow attempts down significantly compared to single-round SHA-256, but it **does not stop** overly common candidates from being tried successfully.

### 6.2. When an Attacker Tries Online

An adversary sends login requests and may attempt to trigger a large number of PBKDF2 computations on server infrastructure. You need **rate limiting**, automation monitoring, MFA/passkeys, concurrency limits on KDF operations, and session protection. An excessively high work factor without load limits can become a **denial-of-service** vector.

### 6.3. When the Original Password Is Already Compromised

If the exact password was breached on another service and the user reused it, PBKDF2 does not block logging in with the correct password. MFA/passkeys, credential-stuffing detection, and forcing password changes where appropriate serve as critical defensive layers.

| Attack type | Role of PBKDF2 | Additional protective layers |
| --- | --- | --- |
| Offline guessing after hash leak | Makes each candidate CPU-expensive | Unique salt, strong password, DB protection, pepper if properly designed |
| Online brute force | Makes each verification take time, **insufficient** against automation | Rate limit, MFA, monitoring, concurrent KDF control |
| Credential stuffing | Does not prevent a leaked correct password | MFA/passkeys, unique password per service |
| Source code leak | Algorithm does not rely on hiding the formula | Secret management, library updates, access control |
| Session token theft | Does not address session security | Session management, rotation/revocation, TLS |

## 7. PBKDF2 vs. Argon2id, bcrypt, and scrypt

PBKDF2 is a long-standing, standardized option with broad support across many platforms. However, for new password hashing, security guidance generally prefers **Argon2id** when libraries and environments support it.

| Algorithm | How cost is created | Notable advantages | Limitations to consider |
| --- | --- | --- | --- |
| **Argon2id** | CPU + memory, parameters `m/t/p` | Memory-hard, balances memory-access patterns | Requires benchmarking RAM under concurrent requests |
| **scrypt** | CPU + memory, parameters `N/r/p` | Memory-hard, library support across many platforms | Parameters and resource consumption must be configured carefully |
| **bcrypt** | CPU, cost typically on a ~`2^cost` scale | Mature ecosystem, suitable for supporting legacy hashes | Many implementations cap input at 72 bytes; not memory-hard like Argon2id |
| **PBKDF2-HMAC** | CPU, `iterations` PRF rounds | Long-standardized, easy compatibility, fits certain platform/compliance constraints | Not memory-hard; can be heavily optimized on GPUs/ASICs |
| **Direct SHA-256** | Fast computation | Suitable for general-purpose hashing | Unsuitable on its own for password storage |

**Do not compare parameter numbers directly:** `iterations=600000` in PBKDF2 does not mean "stronger than" Argon2id with `time_cost=3`. The algorithms have different mechanisms and units.

### When Does PBKDF2 Still Have a Role?

PBKDF2 may be considered when:

- A system **already stores PBKDF2 hashes** and needs to continue verifying and upgrading iteration counts/algorithms without locking out accounts.
- The platform has solid PBKDF2 support in its standard library but lacks a reliable Argon2id/scrypt implementation.
- The environment has **compatibility or compliance assessment requirements** tied to a specific algorithm and cryptographic module. You must verify the **exact** requirements and the implementation's validation status rather than assuming every PBKDF2 call is certified.
- The system needs **password-based key derivation** for a purpose-built use case, such as deriving a data-protection key, with an evaluated threat model and parameters.

You should not choose PBKDF2 **solely because** "HMAC-SHA256 is common and fast enough" when the threat model focuses on DB leaks and adversaries with strong parallel hardware.

## 8. Work Factor: How to Choose the Iteration Count?

There is no single `iterations` value suitable for every server, point in time, and compliance standard. Choosing parameters must be based on **current guidance**, organizational requirements, and **benchmarks on production-representative hardware**.

### Selection Process

1. **Lock in the PRF and format** — for example `PBKDF2-HMAC-SHA256`; do not use a vague default like "PBKDF2" without specifying the HMAC function.
2. **Pick a starting iteration count** from maintained guidance or compliance requirements, then measure rather than treating examples in articles as mandatory configuration.
3. Measure hashing and verification **separately**, sampling p50, p95, and p99 on real machines/containers.
4. Test when many login, registration, password-change, and reset requests share CPU capacity.
5. **Limit concurrent KDF operations** and queue depth. Do not use an extreme iteration count as a substitute for rate limiting.
6. Store `iterations` per record so configuration can increase for new accounts and legacy hashes can be rehashed after successful verification.
7. Monitor the legacy hash ratio, verification latency, timeout errors, and throttled requests over time.

### Capacity Example Under Load

Suppose a server benchmark shows **one verification takes 0.15 seconds** on average with a specific configuration. If there are **20 verifications/second** on average, Little's Law for a stable system gives an estimate:

```text
Average concurrent verifications ≈ rate × duration
                                 ≈ 20/sec × 0.15 sec
                                 ≈ 3 operations
```

This is only an **average** illustration; it does not prove peak concurrency is 3 or that the CPU can always sustain 20 verifications/second. Verification latency also increases under resource contention. You must load test at peak rather than calculating solely from averages.

**Note:** PBKDF2 mainly consumes CPU without forcing each operation to use large amounts of RAM like Argon2id/scrypt. Attackers with GPUs/ASICs can run many candidates in parallel on their own infrastructure, so milliseconds measured on a server do not translate directly to attacker capability.

## 9. Python Example: Storing and Verifying PBKDF2-HMAC-SHA256

Python provides `hashlib.pbkdf2_hmac`, `secrets.token_bytes`, and `hmac.compare_digest`. The following example implements an **illustrative versioned format** for a password verifier record, using a random salt, rejecting oversized inputs, and bounding the iteration count read from the record.

```python
import base64
import binascii
import hashlib
import hmac
import secrets

SCHEME = "pbkdf2_sha256_v1"
ITERATIONS = 600_000       # Illustrative; determine via recommendations + benchmark
MIN_ACCEPTED_ITERATIONS = 100_000   # Example policy only for legacy data
MAX_ACCEPTED_ITERATIONS = 2_000_000 # Blocks metadata causing out-of-budget load
SALT_BYTES = 16
DERIVED_BYTES = 32
MAX_PASSWORD_BYTES = 1_024

def _password_bytes(password: str) -> bytes:
    if not isinstance(password, str):
        raise ValueError("Invalid password")
    # Example keeps Unicode input as-is, without trimming/lowercasing.
    # If the product uses NFC, apply the same rule during verification.
    raw = password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Password exceeds size limit")
    return raw

def _encode_b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii")

def _decode_b64(text: str) -> bytes:
    # This helper is only for system-managed strings;
    # format/length validation is still required outside.
    return base64.urlsafe_b64decode(text.encode("ascii"))

def create_password_verifier(password: str) -> str:
    raw = _password_bytes(password)
    salt = secrets.token_bytes(SALT_BYTES)
    derived = hashlib.pbkdf2_hmac(
        "sha256", raw, salt, ITERATIONS, dklen=DERIVED_BYTES
    )
    return "$".join([
        SCHEME,
        str(ITERATIONS),
        _encode_b64(salt),
        _encode_b64(derived),
    ])

def verify_password(password: str, stored: str) -> bool:
    try:
        if not isinstance(stored, str) or len(stored) > 512:
            return False

        scheme, iterations_text, salt_text, digest_text = stored.split("$")
        if scheme != SCHEME or not iterations_text.isdecimal():
            return False

        iterations = int(iterations_text)
        if not (MIN_ACCEPTED_ITERATIONS <= iterations <= MAX_ACCEPTED_ITERATIONS):
            return False

        salt = _decode_b64(salt_text)
        expected = _decode_b64(digest_text)
        if len(salt) != SALT_BYTES or len(expected) != DERIVED_BYTES:
            return False

        raw = _password_bytes(password)
        actual = hashlib.pbkdf2_hmac(
            "sha256", raw, salt, iterations, dklen=DERIVED_BYTES
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError, UnicodeError, binascii.Error):
        return False

def needs_rehash(stored: str) -> bool:
    # Call only after successful verification.
    scheme, iterations_text, _, _ = stored.split("$")
    return scheme != SCHEME or int(iterations_text) != ITERATIONS
```

**Limitations of the example:** this is an educational sample, not a complete production library. Real systems must enforce a password policy, breached password lists, appropriate Unicode normalization/versioning, rate limiting, MFA, access controls, error handling, and monitoring. Hashes generated by other frameworks may use different formats, algorithms, or encoding rules and require corresponding verifiers.

### Testing With a Dummy Password

```python
test_password = "passphrase-gia-lap-khong-dung-that"
stored = create_password_verifier(test_password)

assert verify_password(test_password, stored)
assert not verify_password("mat-khau-sai", stored)
assert not needs_rehash(stored)

# Unique salt per hash:
stored_again = create_password_verifier(test_password)
assert stored != stored_again
assert verify_password(test_password, stored_again)
```

Never place real user passwords or verifiers in documentation, logs, test reports, or shared test systems.

### Why Use `compare_digest`?

`hmac.compare_digest` is designed for comparing secret data with more consistent timing behavior than manual string comparison. This is a **local safeguard** and does not guarantee the entire endpoint is free of timing differences (DB lookups, nonexistent users, input sizes, and network errors can still differ).

### Why Bound `iterations` When Reading From the DB?

If data or metadata in a record is altered to an enormous number, a single verify call could consume CPU for too long. Use **policy bounds and legacy data classification** to prevent uncontrolled cost without rejecting valid older accounts just because the default changed. The min/max thresholds in the code are **illustrative only** and must be designed around real data.

**Compatibility note:** if upgrading the PRF from SHA-1 to SHA-256, changing salt length, changing Unicode normalization, or changing the format, version the scheme so legacy hashes verify accurately. Do not silently "interpret" every record under the new policy.

## 10. How to Upgrade Iteration Counts or Algorithms?

Suppose an application previously used `PBKDF2-HMAC-SHA256` with a low iteration count. The engineering team decides to raise the iteration count or migrate to Argon2id.

**You cannot "raise the iteration count" on an existing hash just by changing a numeric field in the DB.** The hash was derived using the **old parameters**. Changing `iterations` without recomputing from the original password causes verification to fail.

Safe workflow:

1. Read the old hash format: scheme, PRF, iterations, salt, derived key, and any prior preprocessing rules.
2. Verify the candidate password using the **exact stored parameters and algorithm**.
3. Only when verification succeeds, evaluate whether the hash needs an upgrade.
4. Generate a new hash from the **just-verified password**, using a new salt and current parameters/algorithm.
5. Update the record using **compare-and-swap** or a transaction that checks the hash is still the old value, avoiding overwriting a concurrent password change/reset.
6. Track the legacy record percentage and provide a secure password reset flow for accounts that rarely log in.

```mermaid
flowchart TD
    A["User logs in"] --> B["Identify old hash format and policy"]
    B --> C["Verify candidate password with old salt/PRF/iterations"]
    C --> D{"Verification succeeded?"}
    D -->|No| E["Generic rejection and throttle attempts"]
    D -->|Yes| F{"Upgrade needed?"}
    F -->|No| G["MFA / risk check and issue session"]
    F -->|Yes| H["Create hash with new salt and current work factor/Argon2id"]
    H --> I["Compare-and-swap; avoid overwriting concurrent changes"]
    I --> G
```

During a **valid password reset**, you can directly compute a new hash from the **new password** using the current configuration; there is no need to decrypt the old hash. When migrating from PBKDF2 to Argon2id, accounts still holding PBKDF2 hashes must continue to be verified by a controlled legacy branch until converted or reset according to policy.

## 11. How Does Deriving an Encryption Key With PBKDF2 Differ From Storing Password Hashes?

PBKDF2 is fundamentally a **password-based KDF**, so it can derive a key used by another cryptosystem. The two purposes have different requirements:

| Used as a password verifier | Used to derive a data-protection key |
| --- | --- |
| Store salt, parameters, and derived output for login comparison | Store salt, parameters, and encryption metadata; derived key is used with a proper encryption algorithm |
| No password decryption operation | Encrypted data can be decrypted given the right password and required metadata |
| An account can reset its password by replacing the verifier | Changing a data-encryption password may require decrypting/re-encrypting the data key or using a key-wrapping mechanism |
| If the hash leaks, an adversary tries passwords offline | If the ciphertext and metadata leak, an adversary can also try passwords offline to test decryption |

Using PBKDF2 to derive an encryption key requires additional attention to **key management, authentication tags, IVs/nonces, data framing, and recovery**. You cannot conclude "we used PBKDF2 so the data is encrypted securely" if the encryption algorithm or nonce handling is flawed.

In a password storage system, you normally **do not store passwords in a decryptable form**. When a reset is requested, use a credential reset flow rather than retaining an encryption key to "look up the user's password."

## 12. PBKDF2, Pepper, and Compliance

### A Pepper Is Not a Salt

A **pepper** is a system secret managed outside the DB, potentially shared across many accounts. If an organization adds a pepper, it must design the combination and verification steps clearly, manage it in a secret manager/KMS/HSM, version it, and plan for rotation. Do not simply store a pepper next to the PBKDF2 salt and call it a new protection layer.

If choosing an HMAC keyed outside the DB for a pre-/post-processing scheme, make sure **not to store a pepperless verifier** that an attacker could use to bypass the secret layer upon a DB leak. A pepper scheme can also alter migration workflows and recovery if the key is lost.

### On Standards and FIPS

PBKDF2 is specified in PKCS #5/RFC 8018 and covered by NIST guidance. Some environments require algorithms and **evaluated cryptographic modules** where PBKDF2-HMAC can satisfy specific constraints.

However, **calling PBKDF2-HMAC-SHA256 does not automatically make an entire application FIPS validated/compliant**. You must inspect the exact regulations, module, library version, operating mode, and certification scope in the deployment environment. In all cases, meeting a compliance requirement does not replace benchmarking, brute-force defense, password management, and incident response.

## 13. Deploying PBKDF2 While Protecting the Login Flow

A work factor is an essential **offline** guessing defense, but the login endpoint still needs **online** protection. If every bad attempt runs hundreds of thousands of HMAC rounds, an attacker can turn the server's own CPU into a DoS target.

You should combine:

- **Multi-dimensional rate limiting:** by account, source, device, and automation signals; avoid permanent lockouts after a few failed attempts.
- **Input bounds:** allow sufficiently long passphrases, but enforce reasonable byte/character limits, HTTP body size limits, and pre-KDF parsing/normalization time limits.
- **Concurrency limits:** cap the total number of concurrent password KDF operations across login, registration, change, and reset; use bounded queues.
- **Generic error messages:** avoid leaking whether an email/account exists; any mitigation for timing differences must consider load budgets and DoS risk.
- **MFA/passkeys:** reduce account takeover risk when a password is guessed, leaked, or reused.
- **TLS and session/token security:** protect data in transit, login sessions, refresh tokens, and revocation flows after password change/reset.
- **Operational monitoring:** p95/p99 verify latency, CPU, timeout errors, queue depth, rate-limit hits, failed login rates, and anomalies.
- **Never log secrets:** prohibit plaintext passwords, peppers, reset tokens, preprocessed passwords, and sensitive outputs in traces/debug logs.

For nonexistent accounts, you can apply policies to limit enumeration and timing differences, but **do not** run heavy PBKDF2 unconditionally on unbounded inputs just to "equalize timing." Design abuse protection first and verify performance.

## 14. Common Implementation Mistakes

| Mistake | Why it is dangerous or wrong | How to fix |
| --- | --- | --- |
| Hashing passwords with single-round SHA-256 | Offline guessing is very fast | Use a password KDF with a work factor |
| Using the same salt for every account | Reduces resistance to precomputation and exposes duplicate passwords | Generate a unique random salt for each verifier |
| Storing only the derived key, dropping salt/iterations/PRF | Cannot verify or migrate consistently | Store full versioned metadata |
| Using an ambiguous default PRF (SHA-1 vs. SHA-256) | Different libraries may produce different outputs | Explicitly specify `PBKDF2-HMAC-SHA256` or a concrete scheme |
| Assuming SHA-1 in HMAC equals direct SHA-1 hashing | Confuses PRF role with standalone hash function | Distinguish HMAC inside PBKDF2, prefer a modern PRF, and plan upgrades |
| Picking low iterations for fast login | Speeds up offline guessing | Benchmark and follow appropriate work-factor guidance |
| Picking extremely high iterations with no concurrency limits | Increases CPU overload/DoS risk | Bound queues, KDF concurrency, and requests |
| Comparing digests with custom code or `==` | Increases timing leak risk if compared improperly | Use a verify API or `hmac.compare_digest` |
| Updating iterations in the DB without rehashing | Old passwords fail verification | Rehash after successful verification |
| Automatically `trim()`-ing or changing password case | Alters the user's secret without their knowledge | Preserve as-is or apply a versioned normalization policy |
| Assuming PBKDF2 is memory-hard like Argon2id | Misunderstands the resource and attack-cost model | Evaluate algorithms according to their actual architecture |
| Storing decryptable passwords "to support resets" | Creates a potential plaintext store | Store one-way verifiers; reset via secure tokens |

## 15. PBKDF2 Testing Checklist

| Test scenario | Expected result |
| --- | --- |
| Create a verifier twice for the same password | Different salts, different outputs, both verify true |
| Correct/wrong password | Only the correct password verifies |
| Change one byte of salt or derived key | Verification fails |
| Change `iterations` in metadata without rehashing | Verification fails |
| Malformed record format | Safely rejected, no session issued |
| Negative, zero, or overly high iteration count | Does not execute unbounded cost; handled per policy |
| Unusual derived key length | Format rejected or handled per versioned scheme |
| Unicode passwords / strings with spaces | Handled consistently between creation and verification, no silent truncation |
| Password exceeding published byte limit | Explicitly rejected before KDF |
| Raising system `iterations` | Old hashes still verify using old metadata; rehashed after successful verification |
| Migrating PBKDF2 to Argon2id | Old accounts are not locked out; valid passwords convert safely |
| Two concurrent logins/password changes | Rehash does not overwrite the new password |
| Many fake requests simultaneously | CPU/concurrency, queues, and rate limits stay within budget |
| Nonexistent vs. existing accounts | Responses do not easily leak enumeration |
| Logs and error reports | Contain no passwords, arbitrary salt+hash, peppers, or recovery tokens |

Tests should use dummy data. Never use real passwords for timing measurements or place production hashes in broadly accessible fixtures.

## 16. Scenario Exercises

An application currently stores records:

```text
scheme      = pbkdf2_hmac_sha256
iterations  = 120000       # Illustrative legacy config
salt        = unique per account
derived_key = 32 bytes
```

The engineering team wants to raise the work factor while considering a migration to Argon2id. The login service is also experiencing automated guessing waves causing CPU spikes.

**Question 1.** Can all records in the DB be updated to `iterations = 600000` without knowing the original passwords?

**Suggested answer:** No. Old PBKDF2 outputs were computed with 120,000 iterations; changing the numeric field will cause verification mismatches. Verify the old hash first, then rehash from the correct password or from a new password during a valid reset.

**Question 2.** Why should the engineering team consider Argon2id instead of just raising PBKDF2 iterations?

**Suggested answer:** PBKDF2 primarily increases CPU cost and is not memory-hard; Argon2id uses both time and memory to make running many parallel candidates more resource-intensive in many models. Benchmarks and compatibility checks are still required.

**Question 3.** Users A and B share the same password but have different salts. Will their hashes match?

**Suggested answer:** Normally no. Different salts produce different PBKDF2 outputs, reducing direct comparison or reuse of precomputed tables.

**Question 4.** If an adversary has already copied the DB, why doesn't a CAPTCHA on the login page stop them from testing candidates?

**Suggested answer:** Because they compute PBKDF2 on their own machines without calling the API. CAPTCHA/rate limiting only affect the online flow; a password KDF combined with strong passwords protects the offline case.

**Question 5.** Why is 20 login requests/second insufficient to conclude the server only needs exactly 20 processing threads?

**Suggested answer:** Active concurrent tasks depend on processing duration and peak load bursts. You must measure latency, concurrency, and real throughput; bounded queues/concurrency limits protect against traffic spikes.

**Question 6.** Should `PBKDF2-HMAC-SHA256` be used to store a 32-byte CSPRNG-generated reset token the same way as a user password?

**Suggested answer:** Not necessary. High-entropy tokens can be stored using an appropriate fast digest paired with a TTL and single-use enforcement; human passwords need a password KDF because their candidate space is far more guessable. Do not apply this conclusion to short, low-entropy OTPs.

## 17. Self-Check Questions

**1. What does PBKDF2 stand for?**  
*Password-Based Key Derivation Function 2*, a password-based key derivation algorithm using a salt, a PRF, and an iteration count.

**2. Which PRF is commonly used with PBKDF2?**  
HMAC, such as HMAC-SHA256. The PRF type must be stored or clearly identified in the verifier format.

**3. Why must the salt be unique per password?**  
To prevent two identical passwords from producing identical verifiers and to reduce the advantage of precomputation across multiple accounts.

**4. Does increasing PBKDF2 iterations turn a weak password into a strong random secret?**  
No. It only raises the cost of testing each candidate; secret quality is determined by how the password is chosen.

**5. Is PBKDF2 memory-hard like Argon2id/scrypt?**  
No. PBKDF2 mainly consumes CPU across PRF rounds and lacks a comparable large-memory parameter.

**6. When should an old PBKDF2 hash be rehashed?**  
After the password is verified successfully and current policy requires a different work factor or algorithm; or when the user sets a new password through a valid reset flow.

**7. Can a PBKDF2 hash be decrypted to recover the original password?**  
No. A password verifier is a one-way derived output, not two-way encrypted data.

**8. If PBKDF2 is configured properly, can rate limiting and MFA be omitted?**  
No. PBKDF2 primarily defends the per-candidate guessing cost, while the online flow still needs defenses against brute force, stuffing, and session hijacking.

## Key Takeaways

**PBKDF2 is a password-based KDF that iterates a PRF such as HMAC-SHA256 for many rounds with a unique salt to create a verifier or derive a key.** It is far better than a single fast hash for storing passwords, but it is not memory-hard like Argon2id/scrypt, and it cannot replace unguessable passwords, rate limiting, MFA, or session management. Use standard libraries, store full scheme/salt/iterations metadata, benchmark CPU under load, bound concurrent KDF operations, and upgrade hashes upon successful verification. For new systems without special constraints, Argon2id is typically the first choice to evaluate.

## References

- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018) — formal definition of PBKDF2, PRF, salt, iteration count, and derived key.
- [NIST SP 800-132 — Recommendation for Password-Based Key Derivation](https://csrc.nist.gov/pubs/sp/800/132/final) — guidance on password-based key derivation and related requirements.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — choosing and configuring password hashing, Argon2id, scrypt, bcrypt, PBKDF2, salt/pepper, and upgrades.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — defending against online password guessing and protecting login flows.
- [Python hashlib — pbkdf2_hmac](https://docs.python.org/3/library/hashlib.html#hashlib.pbkdf2_hmac) — standard library API for using PBKDF2-HMAC.
