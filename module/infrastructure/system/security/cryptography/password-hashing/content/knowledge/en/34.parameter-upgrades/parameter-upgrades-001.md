# Increasing Work Factor: Raising Password Hashing Cost Without Overloading the System

**Chapter:** Parameter upgrade  
**Topic:** Increasing work factor  
**Module scope:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — understand how to store and verify passwords securely against offline guessing threats, distinguish password hashing from general encryption; compare Argon2id, bcrypt, scrypt, and PBKDF2; practice salting, tuning computational cost, upgrading hashes, and protecting the login flow.

## Learning Objectives

After this lesson, learners can:

1. Explain what a **work factor** is and why it must be gradually increased according to hardware capabilities, threat models, and account lifecycles.
2. Distinguish how to tune **Argon2id (memory/time/parallelism)**, **bcrypt (cost)**, **scrypt (N/r/p)**, and **PBKDF2-HMAC (iterations/PRF)** without treating all parameters as equivalent.
3. Measure and select a password KDF configuration based on **actual latency, p95/p99, RAM/CPU usage, throughput, and concurrent request volume**, rather than copying numbers from examples.
4. Establish a policy to **hash new passwords with the current configuration**, while still **verifying legacy hashes in a controlled manner** during the transition period.
5. Apply **verify → assess needs-rehash → generate new salt/hash → CAS update**, without manually editing parameters in encoded hashes and without overwriting recently changed passwords.
6. Understand that increasing the work factor only increases the cost of **offline password guessing**, and does not replace hard-to-guess passwords, MFA/passkeys, rate limiting, or database protection.
7. Design a multi-version rollout process, monitor KDF capacity, check for anomalous metadata, and test race, downgrade, and denial-of-service cases.

## 1. What Is a Work Factor?

A **work factor** is the set of parameters that determines the computational cost of a password-based key derivation function (**password KDF**) when the system creates or verifies a password verifier.

When a user creates a password:

~~~text
password + random salt + KDF parameters
                 ↓
        Argon2id / scrypt / bcrypt / PBKDF2
                 ↓
        encoded password verifier
~~~

Upon login, the server must use the **exact algorithm and parameters stored with the verifier** to check the candidate password. An attacker with a copy of the verifier database also needs to perform the same computation on each candidate. Therefore, an appropriately priced KDF increases the cost of **each offline password guessing attempt**.

### What Work Factor Does and Does Not Do

| Purpose | Does work factor help? | Notes |
| --- | --- | --- |
| Slow down dictionary attacks on a leaked hash DB | **Yes** | This is the core goal |
| Consume RAM on specialized hardware | **Yes, with memory-hard KDFs** | Argon2id/scrypt are designed with memory requirements |
| Make two accounts with the same password produce different hashes | **Not by itself** | Primary role of a **unique salt** |
| Turn a common password into a high-entropy secret | **No** | The password is still likely in dictionaries |
| Prevent an adversary from trying many times via the login endpoint | **Not enough** | Requires rate limiting and session controls |
| Prevent credential stuffing with leaked passwords | **Not enough** | The password may already be correct; MFA/passkeys help |
| Protect plaintext passwords in logs/RAM | **No** | Requires data minimization, log and memory protection |
| Replace general-purpose data encryption | **No** | A password verifier is not decryptable ciphertext |

### Why Does It Need to Increase Over Time?

Attackers' computational capabilities and password-cracking methods can change. A configuration chosen when an application launches may no longer meet new security policies. Increasing the work factor is **a routine security maintenance task**, like upgrading library versions or rotating secrets; it is not a set-and-forget operation.

However, **the server must also compute the KDF when users log in**. Increasing cost without bounds can slow down your own service or cause denial of service. The goal is to **raise attack costs within a reasonable serving budget**.

## 2. Work Factor Differs from Algorithm and Password Length

An example:

~~~text
Same password "passphrase-example" but:

Hash A: bcrypt cost=10
Hash B: bcrypt cost=12

Hash B is more expensive per bcrypt parameter,
but both still verify the same input secret.

If that secret is already known to the attacker,
increasing cost does not make the attacker "forget" the password.
~~~

Four factors must be separated:

1. **Password quality:** a random or hard-to-guess passphrase yields fewer viable candidates than a common password.
2. **Unique salt:** makes each verifier distinct and prevents reuse of precomputed hash tables.
3. **KDF scheme:** Argon2id, scrypt, bcrypt, or PBKDF2 have different cost models and resistance properties against specialized hardware.
4. **Work factor:** parameters within a scheme that determine the cost of each attempt.

A strong policy needs to combine all four. Using single-round SHA-256 with a long salt **is not equivalent** to properly configured Argon2id. Conversely, setting Argon2id with a very high memory cost will not fix users reusing passwords leaked elsewhere.

### Work Factor Is Not a Universal "Hash Rounds" Across All KDFs

Different KDFs have different parameter names:

| KDF | Primary parameters | Characteristics |
| --- | --- | --- |
| **Argon2id** | m, t, p | Memory-hard; m is memory, t is number of passes, p is parallelism |
| **scrypt** | N, r, p | Memory-hard; N/r/p affect memory and amount of work |
| **bcrypt** | cost/log rounds | Work increases roughly exponentially with cost |
| **PBKDF2-HMAC** | iterations, PRF | CPU-bound based on iteration count and chosen HMAC |

You cannot claim "Argon2id t=3 is equivalent to 3 rounds of PBKDF2", or "bcrypt cost=12 is equivalent to scrypt N=4096" based solely on those numbers. You must evaluate **the entire configuration and the attack environment**.

## 3. How Does Increasing the Work Factor Protect Against Offline Guessing?

Suppose the password verifier database is leaked. An attacker can obtain:

~~~text
account_id
salt
algorithm
work-factor parameters
encoded password hash
~~~

This data is usually sufficient to test a password candidate **outside the application**. The attacker does not need to call the login API, so the server's rate limits and MFA challenges **do not run on the attacker's hardware**.

### Cost Illustration

If an algorithm requires roughly twice the work per candidate, under the same execution system and conditions, the password-guessing budget can drop proportionally. However:

- Attackers can optimize code or use many GPUs/ASICs.
- Memory-hard KDFs create a RAM/memory-bandwidth barrier, but do not completely eliminate hardware advantages.
- Cost does not scale strictly proportionally across all implementations and core counts.
- A very common password can still be guessed among the first few candidates.

Therefore, **increasing the work factor makes attacks more expensive, not impossible**.

### Why Does Increasing Cost Also Impact the Defender?

For each format-valid password login attempt, the server usually must run one KDF verification. If the cost per operation increases, CPU/RAM/latency and concurrent request capacity also change.

~~~text
Offline attack:
  attacker pays the price per candidate → increasing KDF cost is beneficial

Online login:
  server pays the price per verification → must have a capacity budget
~~~

This leads to an important rule: **every work factor increase requires benchmarking and an operational plan**.

## 4. Argon2id: Increase m, t, or p?

**Argon2id** combines properties of Argon2i and Argon2d; it is usually the preferred choice for new password hashing when libraries and capacity are suitable.

An encoded hash may look like:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>
~~~

Values are for illustration only:

- **argon2id:** variant.
- **v=19:** algorithm version in the PHC string.
- **m=65536:** memory cost in **KiB** per common format/Argon2 API, equivalent to about **64 MiB**.
- **t=3:** time cost, number of passes as defined by the algorithm.
- **p=1:** parallelism/lanes.
- **salt/hash:** encoded values; placeholders in the example are not verifiable hashes.

### Role of Each Parameter

| Parameter | What usually happens if increased? | Risks |
| --- | --- | --- |
| **m — memory** | Raises memory and memory-bandwidth demands per attempt | RAM exhaustion when many KDFs run concurrently |
| **t — time** | Increases work over the same memory; usually increases verify time | Higher latency and CPU usage |
| **p — parallelism** | Changes how work is split across lanes/threads | Does not directly mean "p times more secure"; increases scheduler pressure |
| **hash length** | Changes output length | Not the primary knob for resisting guessing |
| **salt length** | Changes salt size | Does not replace m/t; salt must be sufficiently random and unique |
| **version** | Selects algorithm version | Not a parameter to increment arbitrarily |

**Do not blindly increase p to make a hash "stronger".** Parallelism affects execution layout and core utilization. If configured poorly for the machine, it can lower system throughput or cause resource contention.

### Cost Level Example

~~~text
Old configuration:
  Argon2id m=32768 KiB, t=2, p=1

Illustrative new configuration:
  Argon2id m=65536 KiB, t=3, p=1
~~~

Here memory cost increases from about 32 MiB to 64 MiB and passes increase from 2 to 3. That **does not allow claiming the total cost increases by exactly 3×** on every CPU; it must be measured.

### Should m or t Be Increased First?

There is no universal order for every system. Consult current recommendations from authoritative sources, choose a configuration that fits the threat model, and measure on real infrastructure.

One evaluation approach:

1. Determine the RAM budget per worker and concurrent KDF count.
2. Determine latency and throughput targets under high load.
3. Propose a small set of approved **m/t/p tuples**, rather than letting clients or DB records pick arbitrary ones.
4. Benchmark all tuples with the exact target library and hardware.
5. Choose a configuration with high attacker cost that fits within the defender's SLO.
6. Record the full tuple in the verifier and policy version.

Do not rely on a single benchmark on a personal laptop and apply the numbers directly to containers sharing CPU/memory on a server.

## 5. Bcrypt: Cost Increases Exponentially

With **bcrypt**, the cost field is typically encoded in the prefix:

~~~text
$2b$12$<encoded-salt-and-hash>
     └─ cost=12
~~~

Each increment of cost by 1 typically **roughly doubles** the core work of bcrypt within the same implementation. This is not a guarantee of exact double latency on every machine due to overhead, scheduling, and concurrency.

Example:

| Cost | Relative work compared to cost 10 |
| --- | ---: |
| 10 | 1× |
| 11 | About 2× |
| 12 | About 4× |
| 13 | About 8× |
| 14 | About 16× |

The ratios only illustrate parameter scaling; do not turn this table into millisecond guarantees.

### Why Can Increasing Cost Strongly Impact Login?

If in a measured environment a cost=12 verification has a certain latency, increasing to 13 can require nearly double the work per attempt on the server. Under high login volume, queuing and p99 latency can grow steeper than that ratio due to CPU contention.

### Special Note: 72 Bytes

Many historical bcrypt implementations only use the **first 72 bytes** of a password. Some modern libraries may reject longer passwords instead of silently truncating them.

**Higher cost does not fix truncation.** If a legacy hash only verified a 72-byte prefix, and a user enters a 100-byte candidate and bcrypt reports a match, the suffix may never have been checked. Do not rehash the full 100 bytes into Argon2id as if the suffix had been verified; handle legacy cases via step-up or setting a new password safely.

For new systems, prefer a password KDF suited for long passphrases, especially Argon2id or scrypt when feasible.

## 6. Scrypt: Tuning N, r, p

**scrypt** is a memory-hard password KDF, typically taking parameters:

- **N:** CPU/memory cost parameter, usually must be a power of 2 greater than 1.
- **r:** block-size parameter.
- **p:** parallelization parameter.
- **salt:** unique random value.
- **dkLen:** derived key length.

A common approximation for core working memory is:

~~~text
Memory ≈ 128 × N × r bytes
~~~

This is an **approximation**, excluding overhead, buffers, and implementation differences. **p** affects total work and parallelization capability, but you should not assume increasing p increases peak memory linearly across all libraries.

### Example

~~~text
Configuration A:
  N = 2^14
  r = 8
  p = 1
  Core memory ≈ 128 × 16384 × 8 = 16 MiB

Configuration B:
  N = 2^15
  r = 8
  p = 1
  Core memory ≈ 32 MiB
~~~

Increasing N can raise memory and work cost, but actual latency must be measured on the exact provider/API.

### Things to Check

1. Are **N/r/p valid** per the library and specification?
2. Does the library have a **maxmem or memory limit**, and how is that limit calculated?
3. Is there enough RAM when many requests run scrypt concurrently?
4. Do CPU/memory levels differ across environments?
5. Does the record clearly store **N/r/p, salt, dkLen, and scheme version**?
6. Are costs bounded **before calling scrypt** to prevent a malformed record from forcing huge allocations?
7. If changing N/r/p, is there a plan to verify legacy records and rehash?

**Do not directly compare scrypt's N with Argon2id's memory_cost.** The algorithms have different structures; benchmarking and policy must be grounded in the threat model.

## 7. PBKDF2-HMAC: Increasing Iterations and Choosing PRF

**PBKDF2-HMAC** derives a key by iterating a pseudorandom function (typically HMAC) many times:

~~~text
PBKDF2-HMAC(
  password_bytes,
  salt,
  iterations,
  dkLen,
  PRF
) → derived key
~~~

The primary adjustment is usually **iterations**. With the same HMAC/output length and environment, increasing iterations typically scales work roughly proportionally; actual latency still depends on provider, CPU, concurrency, and overhead.

**PRF** is part of the scheme. PBKDF2-HMAC-SHA256 and PBKDF2-HMAC-SHA512 **are not the same verifier** and cannot be converted by changing the PRF name in the DB.

### Example

~~~text
Legacy:
  PBKDF2-HMAC-SHA256
  iterations = 200000

Illustrative target:
  PBKDF2-HMAC-SHA256
  iterations = 600000

Fresh salt + KDF re-run after password is verified.
~~~

Numbers are illustrative examples only; do not claim these as current minimums. For environments with compliance requirements, verify the **provider, mode, version, and configuration** actually approved, rather than assuming certification solely from the name "PBKDF2".

### PBKDF2 Is Not Like Memory-Hard KDFs

Increasing iterations raises CPU work, but PBKDF2 lacks the memory requirements of Argon2id/scrypt. When algorithm selection is possible, weigh this in the GPU/ASIC threat model. If environmental constraints prevent using Argon2id/scrypt, PBKDF2-HMAC still needs appropriate iterations, salting, and defense-in-depth.

## 8. Work Factor Cannot Be Converted via a Single Common Number

Comparison table:

| Requirement | Argon2id | bcrypt | scrypt | PBKDF2-HMAC |
| --- | --- | --- | --- | --- |
| Raise CPU cost | Increase t and/or overall config | Increase cost | Tune N/r/p | Increase iterations |
| Raise memory difficulty | Controlled increase of m | Not memory-hard like Argon2id | Appropriately increase N/r | No equivalent memory-hard knob |
| Requires version/scheme | Variant + v + m/t/p | Prefix + cost | Scheme + N/r/p | PRF + iterations |
| Legacy verification | Read old metadata | Approved legacy prefix/cost | Approved legacy parameters | Legacy PRF/iterations |
| Resource DoS on anomalous metadata | RAM/CPU can spike sharply | High CPU | High RAM/CPU | High CPU |
| Can only edit parameter in DB? | **No** | **No** | **No** | **No** |

**Increasing the work factor** does not necessarily mean incrementing a single field. A policy can simultaneously change both **scheme** and **parameters**: for example, legacy bcrypt → current Argon2id. That is a controlled migration, not an in-place edit of an encoded hash.

## 9. Choose Targets by Benchmarking, Not Intuition

Before raising the work factor, the engineering team needs to determine:

- **Threat model:** could an attacker get a DB dump? Use GPUs/ASICs? Credential stuffing or password spraying?
- **Legitimate volume:** peak logins/s, signups/s, password resets, password changes, and migrations.
- **SLO/UX:** acceptable login latency; pay attention to p95/p99, not just averages.
- **Hardware capacity:** CPU cores, RAM per container, CPU throttling, shared hosts.
- **Concurrency:** how many KDF verify/create operations run simultaneously and which requests must be queued?
- **Operational cost:** adding workers, machine count, KMS/secret manager limits, headroom.
- **Compliance constraints:** approved algorithms/providers and parameter policies.
- **Accessibility:** users on weak networks or slow devices may experience additional latency if KDF runs client-side or network round trips increase.

### Minimum Measurements

| Metric | Reason |
| --- | --- |
| **p50 verify latency** | Typical user experience |
| **p95/p99 verify latency** | Distribution tail under high load |
| **p95/p99 full login latency** | KDF is not the only step |
| **Peak RSS/working set** | Argon2id/scrypt can consume significant RAM |
| **KDF in-flight / queue depth** | Detect bottlenecks before running out of RAM |
| **CPU saturation / throttling** | Higher cost can slow the service nonlinearly |
| **Verify throughput/s** | Capacity to serve login traffic |
| **Timeout/error rate** | Availability loss when cost rises |
| **Instance-level variation** | Different hardware nodes yield different results |
| **Rate-limit outcome** | Online guessing campaigns can alter KDF load |

A **single-thread** benchmark does not accurately reflect a system with many concurrent users. Multiple configurations must be tested under **production-like load conditions**, safely and with clear bounds.

## 10. Example RAM and Concurrency Budgeting

Suppose an application tests an Argon2id configuration with a memory cost of **64 MiB** per verification. A rough calculation:

~~~text
Concurrent KDF = 12
Memory cost per KDF = 64 MiB

Rough working memory:
  12 × 64 MiB = 768 MiB
~~~

**768 MiB is not total process RAM.** There is also:

- Python/JVM/Node runtime.
- HTTP request/response buffers.
- DB client/cache.
- Stack, thread, native-library overhead.
- Memory fragmentation.
- Logging, monitoring, and other tasks.
- Safety margin before OOM kill.

If a container only has 1 GiB RAM, running 12 concurrent Argon2id verifications can be **too close to the limit**. Do not infer "1 GiB / 64 MiB = 16 safe requests" and immediately allow 16 concurrent requests.

### An Approximate Formula

~~~text
KDF memory budget ≈
  total container memory
  − baseline application memory
  − other workload memory
  − safety margin

max_inflight_by_memory ≲
  floor(KDF memory budget / memory_per_KDF_with_overhead)
~~~

The formula is only a planning guide. Actual concurrency is also constrained by **CPU cores, latency, and throughput**, so do not choose based on RAM alone.

### Increased Latency Increases Queue Depth

If incoming request volume rises or KDF service time lengthens, the number of waiting requests can grow. This can severely degrade p99 even before RAM is exhausted.

Needed:

1. **Semaphore/pool** for concurrent KDFs.
2. **Bounded** queue with explicit timeouts.
3. Reject/backpressure on overload, without waiting indefinitely.
4. Source/account/global rate limits **before** computing KDF.
5. Monitor pressure to adjust cost or capacity through a controlled process.

**Do not resolve overload by dynamically lowering the work factor for new password hashes during an attack.** Doing so makes security posture depend on load state and can create hard-to-detect downgrade windows.

## 11. Phased Process for Increasing Work Factor

A safe process can be divided into:

### Phase A — Inventory Current State

- Count stored schemes: Argon2id, bcrypt, scrypt, PBKDF2.
- Collect **cost distributions** and record counts by profile, without reading plaintext passwords.
- Identify Unicode input profiles, pepper versions, and relevant library/provider versions.
- Identify malformed hashes, unknown prefixes, out-of-bounds parameters, or special legacy records.
- Classify active accounts versus long-dormant accounts.

### Phase B — Define the Target

- Choose the creation algorithm per policy.
- Determine the work factor tuple benchmarked on real hardware.
- Define a versioned **policy ID**, e.g. password-kdf-policy-v3.
- Distinguish **allowed for verify** from **allowed for create**.
- Specify cases where **automatic downgrade is forbidden**.
- Define timelines and mechanisms for handling legacy hashes.

### Phase C — Testing and Rollout

- Benchmark p50/p95/p99 across multiple concurrency levels.
- Bound KDF concurrency, queues, and resource limits.
- Roll out **verification capability for the new format/cost across all required nodes**.
- Only then enable **creating new hashes** for signup/change/reset.
- Enable **rehash on successful authentication** in batches/canary.
- Monitor authentication failures, RAM, CPU, CAS conflicts, and rehash loops.

### Phase D — Complete Migration

- Continue verifying legacy hashes under a time-bounded allowlist.
- Support long-dormant accounts via protected reset/recovery.
- Track declining legacy ratios and plan legacy scheme retirement.
- Do not delete legacy verify code until data and support branches are handled.
- Update runbooks, monitoring, dependencies, and support team knowledge.

Each step does not need a fixed number of days. Each organization picks a suitable cadence; **the objective is to avoid creating hashes that older nodes cannot read** and avoid locking out legitimate users.

## 12. Two Policies: Verify Legacy and Create Current

A clear expression:

~~~text
CREATE POLICY:
  Argon2id with current m/t/p
  fresh CSPRNG salt
  current input profile

VERIFY ALLOWLIST:
  Allowed Argon2id versions with cost within vetted range
  Allowed legacy bcrypt prefix/cost
  Allowed legacy scrypt N/r/p
  Allowed legacy PBKDF2 PRF/iterations
~~~

**Do not choose the algorithm from a client-supplied field.** The server reads scheme/version/parameters from the stored record, checks it against the allowlist, and routes to the right verifier.

### Why Does Verifying Legacy Not Mean Continuing to Create Legacy?

An old bcrypt hash may need to be kept for users who have not logged in for months. However, when a user registers or changes a password, the system should generate hashes under the **current policy**. The legacy verify path is **conditional compatibility**, not an option for creating new data.

### When Must Legacy Be Rejected?

- Scheme is not on the allowlist.
- Record is corrupt or has conflicting metadata.
- Cost requires resources exceeding acceptable bounds.
- Input profile or pepper scheme is no longer available under policy.
- Credential/account is revoked.
- Account requires reset/step-up because verifier history is untrustworthy.

Do not fall back to single-round MD5/SHA-256 when Argon2id verification errors. Infrastructure failures must never signal an **algorithm downgrade**.

## 13. Rehash on Login: Upgrading Cost Gradually Without Knowing Passwords Ahead of Time

A one-way password hash cannot be transformed into a hash with a higher work factor solely by operating on the old hash.

~~~text
STORED:
  bcrypt(password, salt_old, cost=10)

IMPOSSIBLE:
  edit cost=10 → cost=12 and treat verifier as valid
  or derive password from old hash to run Argon2id

POSSIBLE:
  When the user enters their password and verification succeeds,
  create a new verifier from that candidate password,
  with a fresh salt and target KDF policy.
~~~

This flow is called **rehash on login** or **opportunistic upgrade**.

### Safe Order of Operations

1. Validate request size and apply source/global/account rate limits.
2. Look up the account and fetch stored verifier/credential version.
3. Validate scheme/version/format/cost **before KDF**.
4. Apply the stored Unicode input profile and corresponding pepper scheme.
5. Call **verify with the correct provider/algorithm**.
6. If password is wrong: reject; **do not rehash**.
7. If correct: proceed with MFA and appropriate account/risk/session checks.
8. Evaluate whether the verifier needs a cost/scheme upgrade per **approved policy**.
9. If needed and safe, hash the **verified candidate password** with a fresh salt and target params.
10. Write atomically using **compare-and-swap**, without overwriting concurrent resets/changes.
11. Record **rehash** audit/metrics, distinct from password-change events.
12. Complete session issuance only if credential/account state still satisfies policy.

**Do not send passwords to a background queue to rehash hours later.** Once the candidate password is discarded and only the old hash remains, an equivalent verifier cannot be regenerated without the user supplying the secret again.

## 14. Python Example: Raising Argon2id Cost via Library

The following example illustrates **argon2-cffi PasswordHasher** with an old policy and a new policy. Both are synthetic configurations for learning; do not use these exact numbers in production without benchmarking.

~~~python
# python -m pip install argon2-cffi
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

# Configuration used in an older deployment (fixture).
legacy_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=32768,  # KiB, ~32 MiB
    time_cost=2,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

# Current creation policy (illustrative).
current_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB, ~64 MiB
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

fixture_password = "test-only-long-passphrase"

# A verifier created with older parameters.
old_encoded_hash = legacy_hasher.hash(fixture_password)

# PasswordHasher.verify() uses stored Argon2 metadata.
assert current_hasher.verify(old_encoded_hash, fixture_password)

# Check against the current creation policy.
assert current_hasher.check_needs_rehash(old_encoded_hash)

# After successful verify and policy checks, create a new hash.
new_encoded_hash = current_hasher.hash(fixture_password)

assert current_hasher.verify(new_encoded_hash, fixture_password)
assert not current_hasher.check_needs_rehash(new_encoded_hash)

# Fresh salts mean these are different encoded verifiers.
assert old_encoded_hash != new_encoded_hash
~~~

**Do not confuse this:** `check_needs_rehash()` only evaluates the **encoded Argon2 hash parameters against the PasswordHasher configuration**; it does not verify the password. In the example, the password was verified before rehashing.

### Notes for Production Use

- **Parse/validate variant and cost bounds** before the library verifies potentially anomalous data.
- Do not rely on library defaults that change silently; use an **explicit, benchmarked target policy**.
- If the encoded hash has **different but higher** parameters than the target, `check_needs_rehash` may return true; do not automatically lower cost.
- If a legacy hash used a different **Unicode profile**, verify using the old profile first.
- If using a **pepper**, verify using the exact old key/scheme and create the new verifier under the current pepper policy.
- This snippet only runs KDF; it **lacks DB transactions, login rate limits, MFA, and CAS**.
- Never log passwords, encoded hashes, or peppers in real endpoints.
- If the Argon2 backend fails, **fail closed**; do not fall back to SHA-256.

### Application Verify Function Needs Proper Error Handling

~~~python
def verified_argon2_password(encoded_hash: str, candidate: str) -> bool:
    # Production: verify format/cost bound already passed via adapter.
    try:
        return current_hasher.verify(encoded_hash, candidate)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError) as exc:
        # Record/backend error is distinct from wrong password.
        raise RuntimeError("Invalid/unavailable password verifier") from exc
~~~

Do not catch all exceptions and return true or invoke another verifier. A KDF execution error may indicate an **infrastructure incident** requiring alerting.

## 15. The check_needs_rehash API: Useful but Insufficient for Policy

Some libraries or frameworks provide functions such as:

- argon2-cffi: **PasswordHasher.check_needs_rehash()**.
- PHP: **password_needs_rehash()**.
- Spring Security PasswordEncoder: **upgradeEncoding()** with implementation-dependent semantics.
- Other frameworks: corresponding **needs_update / must_update / needs_rehash** mechanisms.

These APIs compare algorithm/options or format against the current configuration. However, **true does not mean "the old hash is weaker" in every case**.

### Example: Avoiding Downgrade

~~~text
Stored:
  Argon2id m=131072 KiB, t=3, p=1

Target on an older node:
  Argon2id m=65536 KiB, t=3, p=1

The API may report "parameters differ".
DO NOT rehash to a lower m simply because configurations differ.
~~~

Records with a higher cost than the target must be evaluated against comprehensive policy and capacity; if too RAM-intensive to verify, a controlled recovery solution may be needed rather than running arbitrary KDFs.

### Not Every Tuple Has a Simple Strong/Weak Ordering

In Argon2id, increasing m while decreasing t or changing p lacks a universal comparison based solely on individual numbers. In scrypt, N/r/p must also be evaluated as a full configuration. Therefore, policy should evaluate **approved configurations**, rather than using a generic `cost_a > cost_b` expression across all KDFs.

### Why Avoid Rehash Loops?

If node A uses a different target from node B, they can repeatedly rehash the same account on every login:

~~~text
Node A creates hash with cost A
Node B sees difference from target B → rehashes to B
Node A sees difference from target A → rehashes to A
...
~~~

Solution: **a single shared target policy version**, verify-before-create rollout, and preventing old nodes from writing under outdated policies. Monitor for unusual spikes in rehash rates.

## 16. Compare-and-Swap: Avoiding Overwriting Newly Changed Passwords

Increasing the work factor means updating credential records. Under concurrent requests, writing a new hash can collide with **password change/reset**.

~~~text
T0 Login A reads old hash, credential_version=11
T1 Reset B sets new password, writes credential_version=12
T2 Login A verifies old password successfully (against snapshot)
T3 A computes new-cost hash from old password
T4 If A runs blind UPDATE → new password gets overwritten
~~~

A **CAS update** requires both version and old verifier conditions:

~~~sql
-- Illustrative SQL supporting conditional updates.
UPDATE account_credentials
SET password_verifier = :new_encoded_hash,
    password_scheme = :new_scheme,
    password_input_profile = :new_profile,
    verifier_revision = verifier_revision + 1
WHERE account_id = :account_id
  AND verifier_revision = :observed_revision
  AND password_verifier = :observed_hash;
~~~

If **0 rows** are affected, do not overwrite with the old password. Keep the new record and defer rehashing. Before issuing a session, check credential/account state per policy so revoked evidence is not accepted.

### Should verifier_revision or credential_version Be Used?

Some applications use `credential_version` to invalidate sessions when a password **actually changes**. If every cost increase/rehash also bumps that `credential_version`, the application might inadvertently log out all users.

You can separate:

- **verifier_revision:** changes to the stored hash record, including rehashing the same password.
- **password_secret_version:** changes only when the user's secret is changed/reset.
- **session/authenticator version:** used for policy-driven revocation.

If not separated, understand the side effects and enforce a consistent rule. Crucially, **still use CAS** against concurrent password changes.

## 17. Hashes Cannot Be Upgraded Without a Verified Plaintext

A practical question: "We have 2 million old bcrypt hashes; can we run a batch job tonight to upgrade all of them to Argon2id?"

**No**, if the system only stores one-way verifiers and does not have plaintext passwords. You cannot take a bcrypt hash and turn it into an Argon2id verifier **for the same original password** in the normal way.

### Safe Options

| Situation | Approach |
| --- | --- |
| Regularly logging-in users | **Rehash on login** after verify and policy checks |
| Users changing/resetting passwords | Create new verifier under target policy |
| Long-dormant accounts | Retain legacy verify per policy or require reset upon return |
| Weak legacy hashes at breach risk | Evaluate forced reset, notification, MFA, and incident response |
| Algorithm no longer permitted to verify | Authenticated recovery/reset path; do not open fast-hash fallback |
| Migrating to another KDF | Verify password then create new hash; do not hash old hash as password |

### Why Not Use Argon2id(bcrypt_hash)?

~~~text
WRONG:
  new_hash = Argon2id(old_bcrypt_hash)

When the user enters their real password:
  Argon2id(password) != Argon2id(old_bcrypt_hash)
~~~

A system can build a custom **nested/stacked hashing** mechanism if thoroughly designed and vetted, but it is **not a normal rehash** and carries significant compatibility, format, cost, and migration risks. Do not invent hash-nesting schemes merely to avoid obtaining the password from the user.

## 18. Work Factor and Pepper/Unicode Migrations Must Be Distinguished

Work factor increases can coincide with other changes:

~~~text
Stored:
  bcrypt, cost=11
  input_profile=utf8-raw-v0
  pepper_scheme=pepper-v1

Target:
  Argon2id, current m/t/p
  input_profile=utf8-nfc-v1
  pepper_scheme=pepper-v2
~~~

These are **multiple distinct migrations** and must be handled as an explicit, policy-governed credential upgrade.

### Unicode Input Profile

Password KDFs operate on bytes. Unicode representations can look identical yet have different bytes:

~~~text
é (U+00E9)       → UTF-8 C3 A9
e + U+0301        → UTF-8 65 CC 81
~~~

If old records used raw UTF-8 and target uses NFC, **verify under the old profile**, then use the verified candidate to create the new hash under the new profile. Do not try raw/NFC/NFKC/lowercase sequentially until one branch succeeds.

### Pepper Key Version

A pepper is typically a secret managed outside the DB in a secret manager/KMS/HSM. When rotating keys:

- Verify using the exact pepper scheme and key version of the old record.
- Create the new verifier under the new scheme/key **after successful verification**.
- Persist the new key version metadata via CAS.
- If KMS fails or the old key is unavailable, fail closed per policy.
- Do not allow a client-supplied field to choose the pepper key or algorithm.

A KDF's **check_needs_rehash** typically has no awareness of Unicode profiles or pepper policies stored outside the encoded hash. The application must evaluate those fields separately.

### Legacy 72-Byte Truncated Bcrypt

If an old verifier only evaluated a 72-byte prefix, verifying a longer candidate does not prove the suffix. Do not rehash the full long candidate password to Argon2id as if it were the original secret. Use **step-up or protected password replacement** when needed.

## 19. Guardrail: Record Costs Must Not Cause KDF DoS

When password verifiers store parameters, a corrupt or tampered record can demand unreasonable resources:

~~~text
Argon2id:
  m=999999999 KiB, t=999

scrypt:
  N/r/p exceeding allowed caps

bcrypt:
  very large cost

PBKDF2:
  extremely high iterations
~~~

Never assume "because the record is in the DB, the data must be valid." Migration bugs, corruption, admin mistakes, or integrity incidents can still happen.

### Before Every Verification

1. Bound record and input sizes.
2. Parse the format with a reviewed library/adapter.
3. Verify **algorithm/version/prefix/input profile** are in the allowlist.
4. Check parameters fall within an **approved range or approved tuple**.
5. Limit KDF concurrency and total resources.
6. Only then invoke the KDF verifier.
7. If the record is anomalous: fail closed, record error-code telemetry, and provide safe recovery.

**Do not "fix" cost parameters in an encoded hash and then run verify.** The digest was computed with the original parameters; editing metadata text causes format inconsistency or verifier mismatch.

### Both Too-Low and Too-High Hash Costs Require Policy

- **Too low, but on legacy allowlist:** can verify and upgrade upon success.
- **Outside policy:** reject or route to migration/recovery per procedure.
- **Too high:** may be unverifiable within safe RAM/CPU budgets; do not silently downgrade to a new hash without a valid password.

A policy should not accept any parameters merely because the library parses them successfully.

## 20. Combining Rate Limiting to Avoid Self-Inflicted Overload

Increasing the work factor makes **each request entering KDF more expensive**, so online protection layers must be adjusted accordingly.

~~~mermaid
flowchart TD
    A["POST login"] --> B["Validate input size / TLS / source"]
    B --> C["Source/global admission"]
    C --> D["Resolve account alias + lookup"]
    D --> E["Atomic account attempt budget before KDF"]
    E --> F{"Quota remaining?"}
    F -->|No| X["Throttling / generic rejection"]
    F -->|Yes| G["Validate KDF scheme/format/cost"]
    G --> H["Acquire KDF concurrency slot"]
    H --> I["Verify with Argon2id/bcrypt/scrypt/PBKDF2"]
    I --> J{"Password correct?"}
    J -->|No| Y["Generic failure + risk telemetry"]
    J -->|Yes| K["MFA + account/session policy"]
    K --> L["Assess rehash against target policy"]
    L --> M["CAS update if needed"]
    M --> N["Grant access per policy"]
~~~

Only incrementing counters after failed verification can allow **many concurrent requests to execute KDF before being blocked**. Therefore, an **atomic admission budget before KDF** must combine source/global limits with a KDF concurrency cap.

### Do Not Hard-Lock Victims Because Cost Increased

If you raise the work factor and then set a threshold like "3 wrong tries locks the account all day", attackers can intentionally lock out legitimate users. Rate limiting must balance **online guessing** against **account lockout denial of service**; use throttling, step-up challenges, and verified recovery paths.

### Password Spraying Remains an Issue

Per-account limits alone do not stop a campaign trying one password across thousands of accounts. Source/global/tenant budgets, bot detection, and MFA/passkeys are required. A high work factor **does not replace** those layers, especially when passwords are already leaked.

## 21. Tracking Work Factor Upgrade Progress

A rehash campaign needs operational metrics without **collecting passwords or full verifiers**.

| Metric/event | Question answered |
| --- | --- |
| **password_scheme_distribution** | How many accounts still have legacy bcrypt/PBKDF2? |
| **password_cost_profile_distribution** | How many records belong to approved cost groups? |
| **password_rehash_attempt_total** | How many rehash attempts occurred? |
| **password_rehash_success_total** | How many CAS updates succeeded? |
| **password_rehash_conflict_total** | Are there races with password change/reset? |
| **password_rehash_deferred_total** | How many were deferred due to policy/resources? |
| **password_kdf_verify_duration_seconds** | p50/p95/p99 by scheme/cost band |
| **password_kdf_inflight** | How many KDFs are running concurrently? |
| **password_kdf_queue_depth** | Is there queuing due to the new work factor? |
| **password_kdf_memory_pressure** | Approaching memory budget/OOM? |
| **password_limiter_denied_total** | How many requests are quotas blocking? |
| **password_policy_drift_total** | Are any nodes using a different target policy? |
| **password_verifier_invalid_total** | Are there corrupt records/unknown schemes? |

Metric labels should be **bounded sets** like `scheme`, `policy_version`, `region`, `outcome`, `cost_bucket`. Never put passwords, plaintexts, peppers, raw emails, or encoded hashes into wide-access metrics/log labels.

### Warning Signals

- Sharp jump in p99 login latency right after enabling the new cost.
- KDF pool saturation or Redis limiter failures.
- Increasing timeout/login failure rates in an infrastructure region.
- An account being repeatedly rehashed across instances.
- Legacy hash share not dropping across logins.
- Unusual CAS conflicts, possibly from races or version-check bugs.
- Anomalous cost metadata, possibly from migration bugs or tampering.
- KMS pepper timeouts causing authentication failures.

**Number of rehashed hashes is not the sole metric of success.** The system must remain stable, preserve compatibility, avoid leaking data, and never issue sessions violating policy.

## 22. Multi-Version Safe Rollout Plan

An environment may have auth instances running different library versions and policies. Separate **read capability** from **write capability**:

### Phase 1 — Verify First

- All necessary instances support verifying the new formats/costs.
- Record parser and cost bounds are updated.
- KDF concurrency/resource budgets are ready.
- Unit/integration tests with legacy and target hashes have passed.
- Metrics tracking p95/p99 and memory pressure are enabled.
- New nodes do not yet generate formats that old nodes cannot verify.

### Phase 2 — Enable New Creation

- Signup, password change, and reset create hashes under the target policy.
- Rehash on login is enabled for a subset of accounts/canary.
- Only instances at the current policy version **write** new verifiers.
- Monitor rehash rates, login errors, CAS conflicts, and capacity.
- Pause rollout if latency/availability exceeds budget.

### Phase 3 — Sunset Legacy

- Maintain allowed legacy verification during the transition window.
- Define policy for long-inactive accounts.
- Arrange authenticated reset/recovery if old schemes can no longer be retained.
- Remove legacy code once supported by data and approvals.
- Update operational docs and security incident runbooks.

### Rollback Traps

If the new system begins creating a hash that older deployments do not support, a simple rollback to old code can break user logins. **Test backward compatibility** before enabling new-format writes; keep new verification capability in the rollback path instead of reverting to old binaries as-is.

Never change prefixes or lower encoded hash costs to force an older provider to accept them.

## 23. An Applicable Benchmark Playbook

To select a new work factor, proceed in order:

### Step 1: Pick Candidate Configurations

Synthetic examples:

~~~text
Argon2id Candidate A:
  m=32768 KiB, t=3, p=1

Argon2id Candidate B:
  m=65536 KiB, t=3, p=1

Argon2id Candidate C:
  m=65536 KiB, t=4, p=1
~~~

Do not treat these three as an official recommendation list. They are a **test set to compare capacity**; security targets must align with authoritative guidance.

### Step 2: Check the Real Environment

- Use CPU, RAM, container limits, and OS matching production.
- Record worker counts, cores, governor/cgroup settings, and resource contention.
- Warm up and test both sequential and concurrent requests.
- Measure new hashes, old hash verifications, and target hash verifications separately.

### Step 3: Measure

- Latency distribution of each candidate.
- Throughput per instance and KDF in-flight count.
- Peak RSS and memory overhead beyond `m`.
- Full login p95/p99 alongside database, MFA, and monitoring.
- Impact on signup, password reset, and password change.

### Step 4: Test Abnormal Load

- Many accounts logging in concurrently.
- One account targeted from multiple sources, testing rate limits.
- Many fake accounts, testing source/global limits before dummy KDFs.
- Full KDF queue, testing rejection/backpressure.
- Slow Redis/KMS/DB, testing fail-safe behavior.
- Records with excessive parameters, testing rejection **before allocating RAM**.

### Step 5: Select and Version the Policy

- Choose an approved tuple that fits capacity.
- Write it into configuration under an explicit **policy ID/version**.
- Deploy verify-before-create and rehash-on-login with CAS.
- Monitor with canary, then expand.

**Do not run load tests in production with real user passwords or generate disruptive attacks.** Use synthetic data and authorized environments; every benchmark figure must record its source and test conditions.

## 24. Testing Work Factor Upgrades and Migrations

### Test Matrix

| Test case | Expected result |
| --- | --- |
| Newly created current hash | Has target scheme/cost/salt |
| Same password hashed twice | Different encoded hashes due to fresh salts |
| Verify old hash with right password | Succeeds if on legacy allowlist |
| Verify old hash with wrong password | Fails, **no** rehash |
| Old Argon2id with low m/t | Identified as needing upgrade if policy allows |
| Argon2id cost higher than target | Does not auto-downgrade even if API flags mismatch |
| Invalid or oversized Argon2id m/t/p | Blocked before KDF, fails closed |
| Legacy bcrypt old cost | Verifies with policy-compliant variant/provider |
| Legacy bcrypt input > 72 bytes | Does not rehash unverified suffix |
| Legacy scrypt N/r/p | Verifies with stored parameters |
| Anomalous scrypt cost | Does not allocate unbounded memory |
| Legacy PBKDF2 PRF/iterations | Verifies metadata accurately; creates new hash per target |
| Record algorithm not in allowlist | Does not try MD5/SHA-256 fallback |
| Corrupt hash format or encoding | Distinct internal error, not treated as password mismatch |
| Different raw/NFC input profiles | Verifies per record profile, does not guess all forms |
| Old/corrupt pepper key version | Correct key used or fails closed |
| KMS/pepper outage | Does not omit pepper or arbitrarily issue sessions |
| Concurrent login and password reset | CAS rehash does not overwrite new password |
| Concurrent password change and rehash | Only changes matching current version commit |
| Rehash with incomplete MFA | Does not grant full session |
| Two nodes with different targets | Policy drift detected, rehash loop prevented |
| Old node receives new hash format | Compatible before enabling target writes |
| Rollback after new hashes saved | Verification path or retention strategy exists |
| Login p95/p99 under peak load | Within approved SLO |
| RAM and CPU during concurrent KDFs | Within limits; queue/backpressure work |
| Source/account/global limits | Blocks guessing and KDF DoS before verify |
| Dormant legacy account | Valid verify or reset workflow exists |
| Rehash audit event | Not disguised as password changed |
| Logs/traces/metrics | No plaintext password, full hash, or pepper |
| Simulated leaked verifier DB | Threat model relies on KDF/salt/entropy, not offline rate limits |
| Credential stuffing with right password | MFA/risk policy still enforced |

### Scenario-Based Race Testing

~~~text
Request A:
  read hash + verifier_revision=7
  verify old password → true
  start Argon2id rehash

Request B:
  reset password → commit verifier_revision=8

Request A:
  CAS WHERE verifier_revision=7 → affected rows=0
  DOES NOT overwrite B's password
~~~

### Downgrade Testing

~~~text
Node A new target policy → higher cost hash
Node B old target policy → needs-rehash returns true because params differ

Required outcome:
  B does not write lower cost
  policy drift alert triggered
~~~

Tests must use **synthetic passwords, salts, and verifier fixtures**, never copying real production authentication data.

## 25. Common Design Mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Increasing cost arbitrarily without benchmarking | Slow logins, CPU/RAM saturation | Choose within latency/resource budget |
| Measuring only single-request verification | Misses p99/queueing under high load | Concurrent load testing |
| Treating m=65536 as 65536 bytes | Unit confusion, misconfiguration | Read API docs; typically KiB for Argon2 |
| Assuming increasing Argon2id p multiplies security by p | Misunderstands parallelism parameter | Benchmark m/t/p tuples |
| Comparing Argon2 t directly to bcrypt cost | Different meanings | Evaluate per algorithm |
| Raising bcrypt cost while ignoring 72-byte legacy | Suffix may still go unchecked | Legacy policy and reset/step-up |
| Raising PBKDF2 iterations by editing DB text | Hash mismatch | Compute new verifier from verified password |
| Changing scrypt N/r/p in record before verifying | Digest mismatch | Rehash with fresh salt |
| Reusing a fixed salt for migration convenience | Weakens password storage | Fresh CSPRNG salt per hash |
| Rehashing before password is verified | Can turn attacker input into credential | Verify before creating new hash |
| Updating rehash without CAS | Overwrites password change/reset | Version/old-hash conditional update |
| Hashing old verifier with new KDF to "migrate" | Not equivalent to original password | Rehash on login/reset |
| Returning true from check-needs-rehash as verify | Auth bypass | Separate check vs verify |
| Lowering cost simply because check API returns true | Unintended downgrade | Policy governs upgrade direction |
| Running different defaults across instances | Rehash loop/policy drift | Unified target version |
| Creating new hashes before old nodes can read them | Intermittent login failures | Verify-first rollout |
| Unbounded KDF concurrency | Memory-hard KDF causes DoS | Semaphore, queue, rate limits |
| Rate limiting only per account | Broad password spraying slips through | Source/global protection |
| Incrementing counters only after failed verify | Concurrent KDF bursts | Atomic admission before KDF |
| Storing plaintext encoded hashes in metrics | Credential data leak | Restricted aggregated metrics |
| Dropping pepper when KMS fails | Authentication downgrade | Fail closed |
| Changing Unicode profile without versioning | Old passwords fail login | Verify under old profile, controlled migration |
| Keeping legacy verify indefinitely without plan | Prolonged security debt | Deadlines, monitoring, recovery |
| Treating KDF cost as everything | Phishing and credential reuse remain | MFA/passkeys and defense-in-depth |

## 26. Case Study Exercise

An application has **500,000 accounts**. The database holds three verifier groups:

- **A:** bcrypt cost=10, 40% of accounts.
- **B:** Argon2id m=32768 KiB, t=2, p=1, 45%.
- **C:** Argon2id m=65536 KiB, t=3, p=1, 15%.

The security team wants new hashes created with Argon2id m=65536 KiB, t=3, p=1. The auth service has multiple instances, including older versions unfamiliar with the new format, and some accounts have not logged in for months.

### Question 1. Can the work factor for all 500,000 accounts be raised immediately in the DB with an UPDATE?

**Hint:** No. Without original passwords, you cannot change KDF parameters on old hashes. Use rehash on login or authenticated password reset.

### Question 2. By what flow can A and B be upgraded?

**Hint:** Verify the password using the allowed legacy scheme/cost; if valid and policy permits, create the target Argon2id verifier with a fresh salt and CAS update.

### Question 3. Does C need rehashing?

**Hint:** If C already satisfies all target metadata/input profile/pepper policies, there is no need to rehash solely because the hash is old.

### Question 4. Why must verify capability be upgraded before enabling new hash creation?

**Hint:** If an old instance cannot parse the new hash, users may log in successfully on new nodes yet fail on old nodes.

### Question 5. If login p99 jumps sharply after enabling the new target, what should be checked?

**Hint:** CPU throttling, KDF in-flight count, queue depth, RSS, admission rate, verify/rehash costs, traffic sources, and policy distribution across instances. Do not dynamically lower cost for all logins under attack.

### Question 6. If dormant accounts never log in, how is the migration completed?

**Hint:** Rehashing is impossible without the password. Keep time-limited legacy verification or require password reset/step-up when the user returns.

### Question 7. If a user changes their password while a login request is rehashing, what protects the new record?

**Hint:** CAS on `verifier_revision`/`credential_version`, plus re-checking state before issuing a session.

### Question 8. Should bcrypt cost simply be raised from 10 to 14 instead of migrating to Argon2id?

**Hint:** Depends on constraints and migration roadmap, but compare tradeoffs: CPU-only bcrypt, 72-byte legacy truncation, roughly exponential cost scaling, and compatibility. There is no universal answer without threat model/capacity data.

### Question 9. If an Argon2id m=131072 KiB record is flagged `needs-rehash` by an older app targeting m=65536 KiB, should it be rewritten?

**Hint:** Do not auto-downgrade solely because parameters differ. Perform policy review and check safe verification budgets.

### Question 10. If most users have leaked passwords, will increasing cost stop credential stuffing?

**Hint:** Not enough. Work factor resists offline guessing, whereas credential stuffing may use valid passwords. MFA/passkeys, abuse detection, login throttling, and incident-driven resets/notifications are needed.

## 27. Self-Check Questions

**1. What is a work factor?**  
The parameters that determine the computational/memory cost of a password KDF during hashing and verification.

**2. Why does increasing cost not solely benefit the server?**  
The server also runs the KDF on every login; higher cost impacts latency, RAM/CPU, and throughput.

**3. What are Argon2id's primary work parameters?**  
m (memory), t (time/passes), p (parallelism).

**4. What does raising bcrypt cost from 12 to 13 mean?**  
Typically roughly doubling the core work, not increasing time or security by exactly 1 unit.

**5. What is scrypt's core memory estimate based on?**  
Roughly 128 × N × r bytes, excluding overhead and implementation details.

**6. How does PBKDF2 increase cost?**  
Primarily by increasing iterations, while requiring knowledge of the verifier's PRF and dkLen.

**7. Can m/t/p parameters in a PHC string be edited to raise the work factor?**  
No. A new verifier must be computed from the verified password with the new parameters.

**8. What does rehash on login do?**  
After a valid verify, generates a new hash with a fresh salt and target policy, then conditionally updates the DB.

**9. Why is CAS needed when rehashing?**  
To avoid overwriting a password just changed or reset by another request.

**10. Does increasing cost completely prevent offline guessing?**  
No. It raises the cost per attempt, but does not increase password entropy or eliminate attacker hardware.

**11. Should Argon2id verify run on metadata with an extremely large memory_cost?**  
No. Validate format/cost/resource limits before calling the KDF.

**12. What does a KDF concurrency limit help prevent?**  
Prevents hundreds of concurrent memory-hard verifications from exhausting RAM/CPU, even if individual accounts still have quota.

**13. When can legacy bcrypt support be removed?**  
When migration/recovery plans have handled remaining records and been approved; not merely because new hashes use Argon2id.

**14. Does check-needs-rehash returning true automatically mean the hash is weaker?**  
No. It may simply differ from the target parameters; policy must prevent downgrades.

**15. Why measure p95/p99 instead of only averages?**  
Because CPU/RAM contention and queuing can cause very high latency for a subset of users even when averages look fine.

## Key Takeaways

**Increasing the work factor means raising the cost of each offline password guess by tuning password KDF parameters, yet the server must also pay that cost during verification.** For Argon2id, evaluate m/t/p; for bcrypt, understand roughly exponential cost scaling; for scrypt, consider N/r/p and RAM; for PBKDF2-HMAC, consider iterations/PRF. Choose a **configuration benchmarked on real infrastructure**, paired with rate limits and a KDF concurrency budget. Maintain **verify legacy + create current**, rehash only from a **verified password**, generate a fresh salt, and use **CAS** to prevent overwrites. Never edit cost metadata in place, never auto-downgrade, never let application versions trigger rehash loops, and never assume higher cost solves credential stuffing or plaintext leaks. Combine salting, hard-to-guess passwords, MFA/passkeys, login throttling, and session management to protect the entire password lifecycle.

## References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — choosing Argon2id/scrypt/bcrypt/PBKDF2, work factors, and hash upgrades.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — rate limiting, MFA, and preventing account enumeration.
- [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html) — differences between password guessing, spraying, and credential stuffing.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2 versions, memory/time/parallelism, and memory-hard properties.
- [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt model and N/r/p parameters.
- [RFC 8018 — PKCS #5 Password-Based Cryptography](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2-HMAC, salts, and iteration counts.
- [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html) — hash, verify, and check_needs_rehash.
- [PHP password_needs_rehash](https://www.php.net/manual/en/function.password-needs_rehash.php) — evaluating algorithm/options against target policy.
- [Spring Security Password Storage](https://docs.spring.io/spring-security/reference/features/authentication/password-storage.html) — password encoder migration and encoded formats.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secrets and verifier protection requirements.
