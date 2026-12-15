# PRFs in PBKDF2: Why Is HMAC the Core of Password Derivation?

**PBKDF2** (*Password-Based Key Derivation Function 2*) transforms a password and a **salt** into a derived byte sequence according to a configured iteration count. The core building block of PBKDF2 is the **PRF** (*pseudorandom function*, a keyed pseudorandom function). In common implementations, the PRF is **HMAC-SHA-256** or another HMAC variant. The PRF repeatedly processes intermediate values to make checking each candidate password much more work than hashing directly with SHA-256.

In the **PBKDF2** chapter of module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, understanding the PRF is essential for choosing proper password storage and verification configurations: passwords must be protected against **offline guessing**, hashes are not ciphertexts that can be decrypted, unique salts prevent reusing computations, and iteration counts must be benchmarked and upgraded over time. This lesson also places PBKDF2 in context alongside Argon2id, bcrypt, and scrypt, particularly regarding CPU and memory cost.

**Main idea:** PBKDF2 does not "encrypt" passwords, nor is it merely SHA-256 run in an arbitrary loop. It is a standardized construction that uses a keyed PRF to generate and combine output blocks in a deterministic order.

## 1. What Is a PRF?

A **keyed PRF** takes a secret key `K` and a message `M`, then returns a byte sequence:

\[
\operatorname{PRF}(K,M)\longrightarrow Y.
\]

For a fixed key, the same input yields the same output: a PRF is **deterministic**. Under an appropriate cryptographic model, if an adversary does not know a sufficiently strong random key, the PRF's output is expected to be indistinguishable from that of a random function of the same output size across permitted queries. That is what **pseudorandom** means: a PRF is **not** a random number generator for creating salts on its own.

Two characteristics to distinguish:

- **The PRF key** directly affects the output; changing the key changes the output even for the same message.
- **The PRF message** can be public; the output still depends on the key.

The most common PRF in PBKDF2 is **HMAC** (*Hash-based Message Authentication Code*). HMAC builds a keyed function on top of a hash function such as SHA-256 or SHA-512, using specified key-processing and padding structures. Never replace HMAC with an ad-hoc concatenation like `SHA256(key || message)` and treat them as equivalent in security.

| Component | Role in HMAC/PBKDF2 | Notes |
|---|---|---|
| Password `P` | Serves as the key passed into PBKDF2's PRF | Usually human-chosen, may have low entropy |
| Salt `S` | Input message in the first PRF round of each block | Random, unique per hash, **does not need to be secret** |
| Iteration count `c` | Number of PRF invocations to compute each output block | Increasing `c` raises work for both server and adversary |
| Chosen PRF/HMAC | Defines the keyed function type and output size `hLen` | Must be explicitly identified when storing and verifying |
| Derived key length `dkLen` | Number of PBKDF2 output bytes to produce | Not synonymous with password entropy or guessing resistance |

A subtle point: theoretical PRF security results generally assume **a strong key chosen under the proper model**. In PBKDF2, the HMAC key is a **user-chosen password**, which can be guessable. Therefore, you cannot invoke HMAC's "pseudorandomness" to claim a weak password becomes unguessable. PBKDF2 intentionally **makes each guess expensive**, rather than adding new entropy to the password.

## 2. How Does PBKDF2 Use the PRF Formula?

Basic parameters:

| Symbol | Meaning |
|---|---|
| `P` | Password converted to a byte sequence under a consistent encoding policy |
| `S` | Salt as bytes |
| `c` | Iteration count, a positive integer |
| `dkLen` | Number of derived bytes needed |
| `hLen` | Output size in bytes of the chosen PRF |
| `i` | Derived block index, starting at 1 |

PBKDF2 computes blocks `T_1`, `T_2`, ... using `F(P,S,c,i)`, concatenates them, and truncates to `dkLen` bytes:

\[
\operatorname{DK}
= \operatorname{T}_1\parallel\operatorname{T}_2\parallel\cdots\parallel\operatorname{T}_l
\quad\text{(take exactly }dkLen\text{ bytes)},
\]

with \(l=\lceil dkLen/hLen\rceil\). For the `i`-th block:

\[
U_1=\operatorname{PRF}(P,\;S\parallel\operatorname{INT}_{32,\mathrm{BE}}(i)),
\]

\[
U_j=\operatorname{PRF}(P,\;U_{j-1})\qquad(2\le j\le c),
\]

\[
T_i=U_1\oplus U_2\oplus\cdots\oplus U_c.
\]

Here:

- The symbol \(\parallel\) denotes **byte concatenation**, not numeric addition or arbitrary text concatenation.
- \(\operatorname{INT}_{32,\mathrm{BE}}(i)\) encodes the block number `i` as **4 unsigned bytes in big-endian order**. For example, the first block uses the byte suffix `00 00 00 01`.
- \(\oplus\) is **bitwise XOR** across PRF outputs of equal length.
- Each subsequent `U_j` depends on `U_{j-1}`, creating a sequential dependency chain within **each block**.

You cannot omit the XOR or replace it with concatenating the `U_j` values and still call the result PBKDF2. Nor can you simply loop `SHA256(password)` `c` times and claim PBKDF2-HMAC-SHA-256 compatibility.

### Single-Block Processing Diagram

~~~mermaid
flowchart TD
    A["P: password as bytes"] --> H1["PRF keyed by P"]
    B["S || INT32_BE(i)"] --> H1
    H1 --> U1["U1"]
    U1 --> H2["PRF keyed by P"]
    A --> H2
    H2 --> U2["U2"]
    U2 --> H3["Continue PRF up to Uc"]
    A --> H3
    H3 --> UN["Uc"]
    U1 --> X["XOR all U1...Uc"]
    U2 --> X
    UN --> X
    X --> T["Ti = F(P,S,c,i)"]
~~~

The diagram illustrates `c` rounds for **one block**. If `dkLen > hLen`, PBKDF2 computes additional blocks with indices `i = 2, 3, ...`. The output length limit imposed by the 32-bit block index is `dkLen <= (2^32 - 1) * hLen`; standard libraries should enforce this limit.

## 3. Round-by-Round Calculation Example to Understand HMAC

Suppose we use PBKDF2-HMAC-SHA-256 with:

~~~text
P      = bytes("example-password", UTF-8)
S      = bytes("example-salt", UTF-8)    # Illustrative only, not a production salt
c      = 3                              # Only to inspect the formula, NOT safe for production
dkLen  = 32 bytes
hLen   = 32 bytes                       # HMAC-SHA-256 returns 32 bytes
~~~

Because `dkLen = hLen`, only block `T_1` is needed:

~~~text
U1 = HMAC_SHA256(P, S || 00 00 00 01)
U2 = HMAC_SHA256(P, U1)
U3 = HMAC_SHA256(P, U2)

T1 = U1 XOR U2 XOR U3
DK = T1
~~~

Several observations:

1. In all three HMAC calls, **the key remains P**. The output of the previous round becomes the **message** of the next round, not a new key.
2. The salt is concatenated with the block index only in the **first** round `U_1`; subsequent rounds receive the previous `U`.
3. There is no decryption operation or inverse function on `DK` to recover `P`.
4. `c=3` here is purely to illustrate the structure. Real-world iteration counts must be **much higher**, per current security policies and benchmarks.

If `dkLen = 64` bytes is needed with HMAC-SHA-256, PBKDF2 computes **two blocks** `T_1` and `T_2` and concatenates them. With `c` iterations, the core PRF invocation count is:

\[
N_{\mathrm{PRF}}=c\cdot\lceil dkLen/hLen\rceil.
\]

For example, `dkLen=32`, `c=600000` with HMAC-SHA-256 involves **600,000 HMAC calls** per derivation; if `dkLen=64`, the core computation requires **1,200,000 calls**. This is a structural call count, **not** a guaranteed number of milliseconds on all hardware. Increasing `DK` length does not give the password more entropy: the longer output still depends on the same password and salt.

## 4. Choosing a PRF: HMAC-SHA-256, SHA-512, and Variants

PBKDF2 does not hardcode a single HMAC algorithm. Organizations must specify the chosen PRF and use **the exact same PRF** when verifying older records:

| PRF | `hLen` | Implementation notes |
|---|---|---|
| **HMAC-SHA-256** | 32 bytes | Common choice in modern applications; configure an appropriate iteration count |
| **HMAC-SHA-512** | 64 bytes | Supports longer per-block output; performance varies by CPU/implementation |
| **HMAC-SHA-1** | 20 bytes | May appear in legacy data and compatibility docs; not preferred for new systems |
| **Other standard/platform-approved HMACs** | Depends on hash function | Requires library support, metadata recording, and corresponding security evaluation |

SHA-1 has severe **collision-resistance** weaknesses for plain hashing. That does not mean a practical attack breaks HMAC-SHA-1 in every context using the same collision technique. Still, for new designs, prefer HMAC-SHA-256 or an HMAC accepted by current policy; retain HMAC-SHA-1 mainly for controlled compatibility with a migration plan.

**You cannot migrate records** from PBKDF2-HMAC-SHA-1 to HMAC-SHA-256 simply by editing the PRF name in the database. The derived outputs differ; you need the user to enter the valid password to re-hash, or use a password reset workflow.

### How Does a PRF Differ From a Direct Fast Hash?

A single call to HMAC-SHA-256 can still be computed quickly. PBKDF2 raises the cost by invoking the PRF **many times**. For each guessed password value, an adversary must execute the required iterations to compute the corresponding result.

However, PBKDF2 primarily consumes **CPU/compute cycles**, with relatively small working memory. It does not provide the **strongly tunable memory-hardness** of Argon2id or scrypt. Therefore, identical latency measured on a server CPU should not be taken as proof of **equivalent** guessing cost on GPUs or specialized hardware.

## 5. PRF, Salt, and Iteration Count Solve Three Different Problems

| Element | Role | What can it NOT do? |
|---|---|---|
| PRF (usually HMAC) | Keyed function used inside the PBKDF2 chain | Does not automatically make a weak password hard to guess |
| Salt | Unique random data per hash, fed into `U_1` | Does not need to be secret; does not stop brute-forcing a specific hash |
| Iteration count `c` | Increases work per derivation | Does not increase password entropy; does not provide large memory hardness |
| `dkLen` | Specifies number of derived bytes | Not a measure of bits of "password strength" |
| Pepper, if used | Server-side secret that can add a layer when only the DB leaks | Does not replace salt, PRF/KDF, or key rotation planning |

For password storage, generate a **new salt with a CSPRNG** for each hash—commonly at least **16 bytes** under modern policies if supported by the library/applicable standard. The salt is stored with the record and does not need to be hidden. The iteration count is kept **consistent with the policy at hash creation time** and must be stored in the record for accurate future verification.

If two accounts share the same password and iteration count but have different salts, their PBKDF2 outputs will typically differ. If the salt is fixed across all accounts, an attacker can reuse guessed results across records sharing the same parameters. **Do not use username, email, or timestamp as a salt source in place of a CSPRNG.**

### Why Not Store `HMAC(password, salt)` Directly?

A single password-keyed HMAC is still fast when the adversary knows the salt, because the adversary guesses the password key and computes the HMAC. PBKDF2's structure repeats the PRF many times to increase the cost. Dropping `HMAC(password, salt)` into a database and calling it PBKDF2 both breaks standard compatibility and omits the necessary work.

## 6. Example Storage Record and Verification Pseudocode

A PBKDF2 password hash record needs enough metadata to reproduce the computation:

~~~text
account_credential
  account_id        = UUID
  password_scheme   = "pbkdf2"
  prf               = "hmac-sha256"
  iterations        = 600000
  salt              = "<16-byte random salt, base64 encoded>"
  derived_key       = "<32-byte result, base64 encoded>"
  key_length        = 32
  schema_version    = 1
~~~

**600,000 iterations is an illustrative value**, not a mandatory default or a guarantee of meeting every latest standard. Production deployments must align with current security guidance and benchmark against hardware, load, latency, and offline guessing risk. The record does not contain the plaintext password and cannot be decrypted to recover it.

Pseudocode:

~~~text
function createPasswordHash(rawPassword):
    checkPasswordPolicy(rawPassword)
    bytes = encodeWithDocumentedPasswordPolicy(rawPassword)
    salt = secureRandomBytes(16)
    derived = PBKDF2(
        PRF = HMAC_SHA256,
        password = bytes,
        salt = salt,
        iterations = currentApprovedIterations,
        derivedKeyLength = 32
    )
    return encodeRecord(
        scheme = "pbkdf2",
        prf = "hmac-sha256",
        iterations = currentApprovedIterations,
        salt = salt,
        derivedKey = derived,
        version = 1
    )

function verifyPassword(rawPassword, storedRecord):
    requireAllowedFormatAndBoundedCost(storedRecord)
    bytes = encodeWithDocumentedPasswordPolicy(rawPassword)
    candidate = PBKDF2(
        PRF = storedRecord.prf,
        password = bytes,
        salt = storedRecord.salt,
        iterations = storedRecord.iterations,
        derivedKeyLength = storedRecord.keyLength
    )
    return constantTimeEqual(candidate, storedRecord.derivedKey)
~~~

During verification, **do not generate a new salt** and do not substitute the old iteration count with a new policy value when computing the candidate for comparison. Read the salt, PRF, `c`, and `dkLen` from a **validated** record. After verification succeeds, if the old record is no longer compliant, generate a new hash with a fresh salt and current policy, then update conditionally.

## 7. Node.js Example With the Standard PBKDF2 API

The code below demonstrates the standard `node:crypto` library without implementing the PBKDF2 loop manually in JavaScript. The asynchronous `pbkdf2` API avoids blocking the event loop, though these tasks still use the worker pool and can cause overload if concurrency is unbounded.

~~~javascript
import { pbkdf2, randomBytes, timingSafeEqual } from "node:crypto";
import { promisify } from "node:util";

const pbkdf2Async = promisify(pbkdf2);

// Benchmark illustration, NOT a default parameter for every environment.
const CURRENT_ITERATIONS = 600_000;
const SALT_BYTES = 16;
const DK_BYTES = 32;
const DIGEST = "sha256";

export async function hashPassword(password) {
  if (typeof password !== "string") throw new TypeError("Invalid password");
  const salt = randomBytes(SALT_BYTES);
  const passwordBytes = Buffer.from(password, "utf8");
  const derived = await pbkdf2Async(
    passwordBytes, salt, CURRENT_ITERATIONS, DK_BYTES, DIGEST
  );

  return {
    scheme: "pbkdf2",
    version: 1,
    prf: "hmac-sha256",
    iterations: CURRENT_ITERATIONS,
    dkLength: DK_BYTES,
    saltBase64: salt.toString("base64"),
    hashBase64: derived.toString("base64")
  };
}

export async function verifyPassword(password, record) {
  if (typeof password !== "string") return false;

  // Example accepts only one defined PBKDF2-HMAC-SHA-256 format.
  // Multi-version systems need an allowlist and cost bounds per type.
  if (record?.scheme !== "pbkdf2" || record.version !== 1 ||
      record.prf !== "hmac-sha256" ||
      !Number.isSafeInteger(record.iterations) ||
      record.iterations < 1 || record.iterations > 2_000_000 ||
      record.dkLength !== DK_BYTES ||
      typeof record.saltBase64 !== "string" ||
      typeof record.hashBase64 !== "string") return false;

  const salt = Buffer.from(record.saltBase64, "base64");
  const expected = Buffer.from(record.hashBase64, "base64");
  if (salt.length !== SALT_BYTES || expected.length !== DK_BYTES) return false;

  const actual = await pbkdf2Async(
    Buffer.from(password, "utf8"),
    salt,
    record.iterations,
    DK_BYTES,
    DIGEST
  );
  return timingSafeEqual(actual, expected); // Both buffers have the same length.
}
~~~

The example illustrates the API happy path. Production systems must also add:

- Strict validation of **canonical Base64 format**, byte lengths, record values, and algorithm allowlists before decoding and spending CPU; `Buffer.from(..., "base64")` can accept non-canonical representations and is insufficient for format validation.
- Password and request size limits, consistent Unicode rules across registration, login, and password reset; never silently trim or normalize differently per flow.
- Rate limiting, concurrent PBKDF2 task limits, bounded queues, and server protection against registration/login abuse.
- Handling nonexistent accounts with generic responses and minimizing timing differences where appropriate; never let client-controlled records alter `iterations` or the PRF.
- Never log passwords, full salt+hash strings in telemetry, peppers, or intermediate byte values. Credential records require access control and backup protection.
- When upgrading policies, use conditional updates to avoid overwriting concurrent password changes.

Standard libraries typically provide compatibility test suites; example code does not replace integration testing, load testing, or specialized security review.

## 8. Checking Compatibility With Test Vectors

Test vectors help catch bugs in byte concatenation, block indexing, XOR, and encoding. A classic test suite uses PBKDF2-HMAC-SHA-1 with ASCII password `password`, ASCII salt `salt`, and `dkLen=20`:

~~~text
P          = "password"
S          = "salt"
PRF        = HMAC-SHA-1
dkLen      = 20 bytes

c = 1:
  DK(hex) = 0c60c80f961f0e71f3a9b524af6012062fe037a6

c = 2:
  DK(hex) = ea6c014dc72d6f8ccd1ed92ace1d41f0d8de8957
~~~

These values are compatibility vectors from **RFC 6070**, using tiny iteration counts and SHA-1 to ease formula verification; they are **not secure configurations for storing production passwords**. When writing tests, use a verified library as the reference and add HMAC-SHA-256 vectors from trusted sources or independent cross-checks. Do not use these two vectors as a justification to deploy PBKDF2-HMAC-SHA-1 with `c=1` or `c=2`.

### Why Does Byte-Level Testing Matter?

If the index suffix `i=1` is mistaken for the UTF-8 character `"1"`, byte `31` is appended instead of `00 00 00 01`, yielding a non-standard output. Similarly, if two libraries encode passwords differently, or treat a Base64 salt as literal text rather than decoding it to bytes, the hashes will not interoperate.

When designing a password hash storage system, **avoid implementing PBKDF2 from scratch**. The formula is useful for verifying understanding, debugging interoperability, and evaluating cost models; production code should use verified library APIs.

## 9. Choosing Iterations and Evaluating Attack Cost

Increasing `c` normally increases PRF work nearly linearly. All else being equal:

~~~text
c = 300000  -> roughly 300000 HMAC rounds for one block
c = 600000  -> roughly 600000 HMAC rounds for one block
c = 900000  -> roughly 900000 HMAC rounds for one block
~~~

This is the **core operation count**, not hardware speed or an exact ratio of total API latency. Latency also includes runtime configuration, scheduling, I/O, memory management, and business logic steps.

### Benchmarking Goals

1. **Measure in a production-equivalent environment:** CPU quota, worker pool, instance count, and background load.
2. **Measure both hashing and verification:** identical parameters may carry similar cost, but API contexts differ; capture p50/p95/p99 and KDF throughput/sec.
3. **Measure registration and login paths together:** unauthenticated requests must not exhaust PBKDF2 compute resources and slow down legitimate logins.
4. **Cap load:** rate limiting, admission control, and concurrent compute limits, avoiding unbounded queues of plaintext passwords.
5. **Assess offline risk:** adversaries can use HMAC-optimized hardware running many guesses in parallel; do not extrapolate adversary speed from a single server hash duration.
6. **Schedule re-evaluation:** hardware changes, library updates, compliance policy changes, or threat level shifts warrant re-evaluating the iteration count.

**Do not automatically lower `c` just because CPU usage is high.** If an attacker drives heavy traffic to the registration endpoint, the system could accidentally issue weak hashes right when under attack. Instead, limit request rates, concurrent PBKDF2 operations, and queue length; only change policies through an approved process.

### Is PBKDF2 as GPU-Resistant as Argon2id?

PBKDF2-HMAC forces an adversary to perform many computations, but each derivation needs little working memory. GPUs or specialized hardware can leverage parallelism to boost throughput when testing many passwords. **Argon2id and scrypt** add substantial memory cost, creating a different resource constraint. **bcrypt** relies primarily on compute cost and has byte input limits in many implementations.

There is no simple conversion formula like "600,000 PBKDF2 rounds = some Argon2id m/t/p." A suitable configuration must be chosen based on libraries, protection goals, platform support, and standards/compliance constraints. PBKDF2 can be appropriate in systems required to use approved cryptographic components under regulation, but **choosing PBKDF2 does not automatically make an application compliant**.

## 10. Hash Lifecycle When Changing PRF or Raising Iterations

A system might start with PBKDF2-HMAC-SHA-256 at `c=300000`, and later approve `c=600000` or migrate to Argon2id. The storage format must hold enough information to know how old records should be verified.

~~~mermaid
sequenceDiagram
    actor U as User
    participant API as Login Service
    participant DB as Credential Store
    participant KDF as Password KDF Library

    U->>API: Submit password over TLS
    API->>DB: Fetch record: PRF, salt, iterations, DK
    DB-->>API: Stored record
    API->>API: Validate version and parameter bounds
    API->>KDF: Verify with record's PRF/salt/c
    KDF-->>API: Match or mismatch
    alt Match and upgrade needed
        API->>KDF: Re-hash submitted password with new policy and new salt
        KDF-->>API: New record
        API->>DB: Conditional update if credential unchanged
        API->>API: Check MFA and account status
        API-->>U: Log in after full authentication
    else Mismatch or ineligible
        API-->>U: Safe policy-compliant response
    end
~~~

Principles:

- **Do not edit the iteration count or PRF name on an old record while keeping the old DK.** PBKDF2 output depends on both.
- After verifying the password correctly, generate a new hash with a **new salt**, the current PRF/iterations, and the new schema if needed.
- Update only if the old hash was not changed by a concurrent password change/reset.
- For accounts that have not logged in for a long time, maintain a bounded legacy verification policy or require a password reset.
- **You cannot batch-convert old hashes into new hashes by "decrypting" DK.** Password hashing is one-way; you must have the valid password at upgrade time or during a password reset.

A pepper, if used, is a separately managed server secret key; **it is not a salt**. If combining a pepper with PBKDF2, choose an evaluated combination method, store the key version, and design key rotation/recovery. Do not replace the PRF with a hardcoded pepper and drop iterations.

## 11. Common Misconceptions

| Claim | Issue | Correct understanding |
|---|---|---|
| "PBKDF2 is just SHA-256 repeated c times" | Omits HMAC, block indices, and standard XOR | PBKDF2 invokes the **PRF** c times **per block** via the U/T formula |
| "HMAC produces random output so weak passwords become strong" | PRF uses password as key; adversary can test candidate keys | Passwords still need to be hard to guess; iterations raise testing cost |
| "Salt is secret and must be hidden for HMAC security" | Confuses salt with pepper | Salt is public and uniquely random; pepper is the additional secret |
| "dkLen = 64 bytes means the password has 512 bits of entropy" | Output length is not input unpredictability | Entropy depends on how the password was chosen |
| "Switching to SHA-512 is automatically stronger at the same c" | Performance/cost may differ, and PRF changes | Choose PRF and c per applicable standards and benchmarks |
| "Raising iterations alone stops all GPUs" | PBKDF2 has no large memory-hard cost | Model offline attacks and consider Argon2id/scrypt |
| "Change PRF by editing metadata" | Stored DK will not match the new calculation | Verify using the old record, rehash with the correct password |
| "We have CAPTCHA so high iterations aren't needed" | CAPTCHA does not constrain an adversary holding the hash | Protect both online and offline paths with dedicated controls |
| "Writing PBKDF2 yourself is easier than using a library" | Bugs in endianness, XOR, blocks, encoding, or parameter checks | Use verified PBKDF2 APIs and test vectors |

## 12. Scenario Exercises

### Scenario A — Swapping Key and Message Positions

Someone writes `U1 = HMAC(key=salt, message=password)`, then loops `HMAC(key=U1, message=password)`.

**Analysis:** This is **not PBKDF2**. In PBKDF2's formula, the password is the PRF key in **every round**, and the first round's message is the salt concatenated with the **big-endian block index**; subsequent rounds pass the previous `U` as the message. Custom implementations will fail interoperability with libraries and test vectors.

### Scenario B — Increasing DK Length to "Increase Security"

A system changes `dkLen` from 32 bytes to 64 bytes while keeping password, salt, PRF, and iterations unchanged.

**Analysis:** With HMAC-SHA-256, the block count grows from one to two, increasing PRF calls. However, the original password retains the exact same distribution and entropy; **longer DK does not mean 256 extra bits of guessing resistance**. For verification, a 32-byte output may already suffice if policy allows, and changing output length requires compatible formatting/versioning.

### Scenario C — Rehashing With the Old Salt

A user logs in with an old PBKDF2 hash. The system increases iterations and recomputes using the previous salt to save one CSPRNG call.

**Analysis:** Re-verification might work if algorithm/metadata are consistent, but the proper practice when **creating a new hash** is to generate a **new random salt**. A fresh salt preserves the rule that each hash gets an isolated derivation and avoids unnecessarily reusing intermediate values. There is no meaningful performance reason to reuse a salt during a rehash.

### Scenario D — Mass Registration Causing Overload

An unauthenticated endpoint runs hundreds of thousands of PBKDF2 rounds on every request without rate limits or concurrency bounds.

**Analysis:** A KDF that slows offline guessing also costs server CPU on abusive requests. You need input validation, rate limiting, worker/queue limits, and registration flow controls. **Never automatically drop iterations under load**, as that produces weaker hashes right while under attack.

### Scenario E — Testing With c = 1

A dev team sees RFC 6070 test vectors using c = 1 and c = 2, and leaves c = 2 in production because "it passed the standard test."

**Analysis:** Test vectors verify **computational correctness**, not password guessing resistance. You must configure a PRF and iteration count aligned with current policy, use fresh salts, and benchmark on real deployment infrastructure.

## 13. Acceptance Test Suite

| Test | Expected outcome |
|---|---|
| HMAC-SHA-1 test vectors c=1, c=2 | Outputs match compatibility vectors; do not use these configs in production |
| Recompute with identical P, S, PRF, c, dkLen | Produces identical DK, because PBKDF2 is deterministic |
| Change salt, keep password and config | Typically produces a different DK; each new hash generates a unique CSPRNG salt |
| Change iterations or PRF | Different DK; metadata must be recorded accurately to verify |
| dkLen larger than hLen | Correct number of blocks, concatenation, and byte truncation per formula; no endianness index bugs |
| Block indices 1, 2 | Encoded as `00 00 00 01`, `00 00 00 02` in big-endian, not string `"1"` |
| Correct/wrong password | Verified using stored parameters; no session issued on wrong password |
| Corrupted salt/hash, huge c, unknown PRF | Safely rejected before causing unbounded CPU load |
| Long passwords, Unicode, NUL bytes | Consistent encoding policy with no silent truncation; explicit resource bounds |
| High concurrent load | Rate limits, worker pool, and queues keep latency, CPU, and error rates under control |
| Upgrade iterations/PRF or migrate to Argon2id | After valid verify, create new hash with new salt and update conditionally |
| Inspect logs, backups, telemetry | No plaintext passwords, peppers, or data enabling secret recovery |

## 14. Checklist When Using PRFs in PBKDF2

- [ ] Know that the PRF is a **keyed function**, usually HMAC-SHA-256, not arbitrary concatenation followed by hashing.
- [ ] Understand `U_1 = PRF(P, S || INT32_BE(i))`, `U_j = PRF(P,U_{j-1})`, and XORing the `U` values into `T_i`.
- [ ] Distinguish the roles of password (PRF key), salt (non-secret input), iterations (cost), and dkLen (output length).
- [ ] Generate salts via CSPRNG, fresh for every hash creation, storing full metadata for verification.
- [ ] Choose PRF and iterations per current policy and benchmark against infrastructure/load and offline guessing threats.
- [ ] Do not assume HMAC gives weak passwords high entropy or gives PBKDF2 memory hardness like Argon2id/scrypt.
- [ ] Use verified libraries and test vectors; never hand-roll PBKDF2 loops in production code.
- [ ] Validate input records, PRF allowlist, iterations, and dkLen before running the KDF; compare outputs safely.
- [ ] Enforce rate limits, concurrency limits, and non-leaking error handling for registration/login.
- [ ] Store versioning to verify legacy records and rehash with a fresh salt once the user supplies a valid password.

**Conclusion:** The PRF is the **computational core** of PBKDF2. HMAC uses the password as its key, taking the salt and block index in the first round, then chains HMAC calls and XORs the results to produce a derived key. Increasing the iteration count makes **each password guess cost more CPU work**, but does not make weak passwords random and does not introduce large memory cost like Argon2id or scrypt. A proper password storage design requires an approved PRF, unique salts, benchmarked work factors, verification against stored parameters, safe hash upgrades, and protected login flows.
