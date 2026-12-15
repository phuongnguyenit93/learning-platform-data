# Changing Parallelism: Safely Upgrading the Parallel Parameter of a Password KDF

## 1. Why Does Changing Parallelism Require Its Own Plan?

**Parallelism** is the ability to execute portions of work concurrently. In password hashing, this term typically appears as the `p` parameter of **Argon2id** or **scrypt**, though the two algorithms give it **different meanings**. Changing `p` can affect **hash output, execution layout, latency, CPU, and memory bandwidth**. It is not a "turn up security" dial that can be cranked up without measurement.

Example: a service currently generates Argon2id hashes with `m=65536 KiB, t=3, p=1`. The operations team wants to move to `p=2` because new servers have more CPU cores. They need to answer three questions:

1. For **new passwords**, how will outputs and stored parameters change?
2. For **old hashes**, will verifiers still verify properly using the stored `p=1`?
3. When many users log in simultaneously, will `p=2` make **CPU, RAM, memory bandwidth, latency, and throughput** better or worse?

The lesson **"Changing parallelism"** belongs to the **Parameter upgrade** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module's goal is storing and verifying passwords safely against offline guessing threats, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning computational cost, upgrading hashes, and protecting login flows. This lesson focuses on **upgrading the `p` parameter accurately and operationally**, rather than defaulting to "higher `p` is better".

### Learning Outcomes

After this lesson, you can:

- Explain **Argon2id `p` as the lane count**, not simply concurrent requests.
- Distinguish Argon2id's `p`, scrypt's `p`, OS runtime threads, and the application's concurrent KDF job limit.
- Understand why **Argon2id's `m` is the total memory cost of one KDF operation**, not `m × p` per profile definition.
- Evaluate changing `p` alongside `m,t`, throughput, latency, and the offline guessing threat model.
- Configure a new writer while **verifying old hashes using stored parameters**, rehashing upon valid login.
- Enforce resource bounds, reader-first rollouts, CAS updates, and safe rollbacks.
- Build a test matrix without using real user passwords.

## 2. Four Easily Confused Kinds of "Parallelism"

| Term | Unit/level | What it controls | Stored in hash record? |
| --- | --- | --- | --- |
| **Argon2id `p`** | Number of **lanes** in a single Argon2id computation. | Work/memory division structure and KDF output. | **Yes**, e.g., `p=2` in PHC. |
| **scrypt `p`** | **Parallelization** parameter of scrypt. | Number of independent ROMix computations per scrypt design; affects computational cost. | **Must be stored or recoverable** in app's scrypt format. |
| **OS/runtime threads** | Threads actually created/scheduled. | How the library executes work on physical CPUs. | Usually **not** a generic hash record field; implementation-dependent. |
| **Request/KDF concurrency** | Simultaneous verify/hash ops in an instance. | Total load, queuing, RAM/CPU, and DoS risk. | **No**; an operational limit of the service. |

**Do not write:** "Argon2id `p=4` means the API can verify 4 passwords simultaneously." One Argon2id call with `p=4` is **one** password computation using four lanes, while the application may concurrently be handling 10, 100, or 0 other requests.

```text
Authentication application
  |-- KDF request #1 : Argon2id(m=64 MiB, t=3, p=2)
  |                     |-- lane 0
  |                     +-- lane 1
  |
  |-- KDF request #2 : Argon2id(m=64 MiB, t=3, p=2)
  |                     |-- lane 0
  |                     +-- lane 1
  |
  +-- KDF request #3 : waiting due to concurrency limit

p=2: two lanes per running request.
KDF concurrency=2: at most TWO KDF requests executing.
```

Some implementations cap runtime thread concurrency independently of the algorithm's lane count. **The lane count recorded in the hash and OS threads used at runtime do not always match**. When benchmarking, verify the exact library/version in use rather than guessing solely from `p`.

## 3. Meaning of Argon2id's `p` Parameter

Argon2id is a password KDF with **memory, time, and parallelism** costs. Common parameters:

| Parameter | Common name | Meaning |
| --- | --- | --- |
| `m` | `memory_cost` | Total working memory requested, typically expressed in **KiB** in common APIs/PHC. |
| `t` | `time_cost` | Number of memory *passes* per algorithm rules. |
| `p` | `parallelism` | Number of **lanes** in Argon2's computation structure. |
| Version/type | `v=19`, `argon2id` | Argon2 version and variant, governing record interpretation. |
| Salt/tag length | Byte count | Salt input and KDF output length; must be stored/preserved accurately. |

By Argon2's design, memory is organized into **lanes**; lane count determines how memory blocks are partitioned and processed. Total target memory remains `m`—**do not multiply `m` by `p`** when calculating the basic memory budget for one Argon2id operation.

Example with `m=65536 KiB`:

| Profile | Nominal total memory cost of **one** KDF op | Processing split |
| --- | --- | --- |
| `m=65536,t=3,p=1` | **64 MiB** | One lane. |
| `m=65536,t=3,p=2` | **64 MiB** | Two lanes. |
| `m=65536,t=3,p=4` | **64 MiB** | Four lanes. |

**Note:** this is the **algorithmic memory cost**, not total process peak RSS. Every library has its own stack, allocator, buffer, thread, and overhead; real memory under load may differ. When multiple KDFs run concurrently, **the memory costs of those operations** still sum up.

### `p` Affects the Hash Output

Argon2id incorporates `p` into its computation. Holding password, salt, `m,t` constant while changing `p` from 1 to 2 means **the KDF output is no longer the same profile**, and the record must specify the `p` used.

Illustrative PHC strings:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<tag_base64>
$argon2id$v=19$m=65536,t=3,p=2$<salt_base64>$<tag_base64>
```

`<...>` segments are placeholders, not real hashes. These two profiles **cannot be treated as two spellings of the same result**. When verifying an old record, the library must read **`p=1` from the record**, not apply the new writer's `p=2` to an existing hash.

### Validity Conditions on `m` and `p`

Argon2 parameters have algorithmic constraints. Per RFC 9106, memory `m` must be sufficient for lane count `p` (specifically `m ≥ 8p` in KiB units per specification); rounding and exact memory layout depend on algorithm and library constraints.

Therefore, when raising `p`, do not merely check `p > 0`. **Validators must check the full `m,t,p` tuple along with library limits and approved profiles.** Do not pass `p=4096` into an `m=64 MiB` configuration expecting better results.

## 4. Does Changing `p` Make a Hash Stronger?

**There is no simple rule that "larger `p` = harder to crack".** Offline attack difficulty depends on password strength, the overall KDF configuration, algorithm, time-memory tradeoffs, hardware, and the adversary's parallelization capabilities.

In Argon2id:

- `m` sets the nominal working memory requirement; `t` governs pass count.
- `p` dictates how work splits into lanes and affects parallel execution.
- Raising `p` while **holding `m,t` constant** can reduce **latency on a multi-core machine**, yet can also raise **instantaneous CPU use, threads, and memory bandwidth**.
- Attackers also have parallel resources, so faster hashing on your machine cannot be taken as proof of higher cracking cost.
- If changing `p` alongside `m` or `t`, evaluate **the whole profile**, rather than attributing every difference to one parameter.

### Two Often-Conflicting Goals

**Goal A — offline cost:** make each password attempt consume significant adversary resources. **Goal B — online availability:** let thousands of legitimate users log in within acceptable CPU/RAM limits and latency.

Raising `p` to cut **latency** on a multi-core host can sometimes reduce **aggregate throughput** when many requests contend for CPU and memory bandwidth. Raising `p` also does not replace **strong password policies, breached-password blocklists, salts, rate limits, or MFA**.

**Rule of practice:** when tuning `p`, state explicitly whether you are optimizing for **p95/p99 latency, throughput, resource bounds, or compatibility**, then benchmark and review security across all of `m,t,p`. Do not pick `p=4` just because the host has four cores.

## 5. `p` in scrypt Differs From Argon2id's `p`

scrypt also has a `p` parameter, but its algorithmic meaning differs from Argon2 lanes.

| Algorithm | What `p` represents | Related parameter set | Operational remarks |
| --- | --- | --- | --- |
| **Argon2id** | Number of lanes filling/processing the memory matrix. | `m,t,p`. | `m` is total memory cost; raising `p` changes lane partitioning and output. |
| **scrypt** | Parallelization parameter; per design, multiple independent ROMix jobs. | `N,r,p`. | Computational cost scales with `p`; peak memory depends on how the library schedules/reuses buffers. |
| **bcrypt** | **No `p` in standard hash records.** | Work factor `cost`. | Concurrent request parallelism is app config, not changing bcrypt `p`. |
| **PBKDF2-HMAC** | **No common password-hash `p` equivalent.** | PRF, iterations, salt, dkLen. | Can run multiple verifications/requests concurrently; no Argon2-style `p` field to upgrade. |

### scrypt: Two Cost Aspects

In scrypt, dominant memory of a single ROMix operation is commonly estimated as:

\[
\text{Dominant RAM} \approx 128\,N\,r\ \text{bytes}
\]

while total work scales with `N,r,p`. This is an **algorithmic component estimate**, not an RSS formula across all implementations. When `p` increases, a library may run ROMix instances in parallel or sequentially, needing auxiliary buffers and respecting API `maxmem` limits. Thus, **never blindly apply Argon2id's `m × p` logic or assume scrypt `p` equals OS threads**.

In scrypt, increasing `p` usually increases total computations; this **does not guarantee** raising guessing resistance in the same way as raising memory-hardness `N`. Consult the scrypt specification and benchmark the exact implementation.

### What Should bcrypt/PBKDF2 Do When More Parallelism Is Needed?

- **bcrypt:** keep `cost` per policy; adjust **KDF concurrency** in the worker pool instead of inventing a fake `p` parameter in records.
- **PBKDF2:** govern `iterations`, PRF, salt, and output length; pool concurrency is an application/infrastructure concern.
- Switching **algorithms** from scrypt/bcrypt/PBKDF2 to Argon2id is an algorithm migration, not just changing parallelism. Legacy readers must still verify old records accurately.

## 6. Three Resource Budget Tiers When Raising `p`

A profile choice must examine simultaneously:

1. **Single KDF operation:** duration, peak RAM, thread count, and real memory bandwidth.
2. **Single instance:** concurrent KDF count, total RAM, CPU quota, thread pool, queues.
3. **Whole system:** peak traffic, autoscaling, database latency, IdP, circuit breakers, and attack resilience.

### Basic Budget Calculation Example

Suppose an instance allows at most **4 concurrent Argon2id operations**, each configured with `m=65536 KiB`:

\[
4 \times 64\ \mathrm{MiB} = 256\ \mathrm{MiB}.
\]

This is **256 MiB of nominal memory cost across four KDFs**, **not `4 × 64 × p` MiB** when `p=2` or `p=4`. However, peak RSS also includes overhead, runtime, and other data. If an implementation spawns up to `p` threads per KDF, **4 requests × 4 lanes can create significant scheduling pressure** on low-core nodes, depending on the library.

| Hypothetical change | Argon2id memory cost/KDF | Operational risk to measure |
| --- | --- | --- |
| `p:1 → 2`, keep `m,t` | Nominal unchanged. | Extra parallel activity, CPU contention, and memory bandwidth. |
| `p:1 → 4`, keep `m,t` | Nominal unchanged. | Thread oversubscription, throughput drop under load. |
| `m:64 → 128 MiB`, keep `t,p` | Doubles nominally/KDF. | Peak RSS/OOM and latency. |
| `t:3 → 4`, keep `m,p` | Nominal memory cost unchanged. | Higher CPU and latency, hardware-dependent. |
| `max_kdf_jobs:4 → 8` | Total KDF job memory cost scales accordingly. | Total instance RAM/CPU and queuing. |

**Do not treat the table above as benchmark results:** these are configuration relationships. Actual timing, RSS, and throughput must be measured on target hardware and runtime.

## 7. How to Benchmark to Know Whether Raising `p` Helps

### Controlled A/B Experiment

Before changing, establish a baseline `(m,t,p_0)` and a candidate `(m,t,p_1)`. **Hold everything else constant** in the initial pass to isolate the effect of `p`.

| Item | What must be fixed or recorded |
| --- | --- |
| Hardware | CPU model/cores, SMT, RAM, NUMA, container CPU quota and RAM limit. |
| Software | Argon2id library version, runtime, native bindings, OS, and build flags. |
| Profile | Identical `m,t`, type=Argon2id, salt/tag lengths; only `p` varies in primary comparison. |
| Traffic | Right/wrong passwords, accounts with old/new hashes, rehash ratio, request rate and bursts. |
| Concurrency | Active KDF jobs, queue length, workers, thread pool, and autoscaling policy. |
| Data source | Test accounts, synthetic passwords, properly generated hash profiles per scenario. |
| Metrics | p50/p95/p99 latency, request throughput, CPU, peak RSS, OOMs, timeouts, queue wait. |

### Test at Least Three Load Levels

- **Single KDF:** check hash/verify latency without contention.
- **Normal load:** multiple concurrent logins reflecting real users.
- **Burst or rate-limit boundary:** observe behavior during sudden spikes, including many wrong passwords.

Notice the same `p` value can yield **better single-request latency** yet **lower throughput** under load; never conclude from single-request results alone. Measure **new hash creation, verifying old records, and rehash on login**, as these paths have distinct workloads.

### Results Table Template (Fill From Real Runs)

| Profile | p95 verify | p99 verify | Peak RSS/instance | CPU/throttle | Requests/s | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| `m=65536,t=3,p=1` | *To measure* | *To measure* | *To measure* | *To measure* | *To measure* | Baseline. |
| `m=65536,t=3,p=2` | *To measure* | *To measure* | *To measure* | *To measure* | *To measure* | Candidate. |
| `m=65536,t=3,p=4` | *To measure* | *To measure* | *To measure* | *To measure* | *To measure* | Use only if testing warrants. |

Never fabricate numbers like "p=2 is 40% faster" without benchmarking. Acceptance criteria must come from **system SLOs, infrastructure budgets, and security review**.

## 8. PHC and Verifying Old Hashes After Changing `p`

When the writer switches from `p=1` to `p=2`, **already-stored records do not transform automatically**. That is vital for preserving logins:

```mermaid
flowchart TD
    A["Account has Argon2id record p=1"] --> B["User submits password over TLS"]
    B --> C["Rate limit and validate input/record"]
    C --> D["Verifier reads stored m,t,p=1 with salt/tag"]
    D --> E{"Password matches?"}
    E -- "No" --> F["Generic auth failure"]
    E -- "Yes" --> G{"Profile differs from writer p=2?"}
    G -- "No" --> H["Proceed with MFA/session policy"]
    G -- "Yes" --> I["Create new hash with p=2, fresh random salt"]
    I --> J["CAS against old record and password_version"]
    J --> K{"CAS succeeded?"}
    K -- "Yes" --> L["Record secret-free rehash metric"]
    K -- "No" --> M["Do not overwrite; check new state"]
    L --> H
    M --> H
    H --> N["Issue session only after all factors pass"]
```

In most PHC-aware Argon2 libraries, **the verify function reads parameters encoded inside the hash string**. A `Hasher` object configured with `p=2` for **new hashes** can still verify `p=1` records when the format is supported. This must be verified via **real version compatibility tests**, not merely inferred.

### Why Not Edit `p=1` to `p=2` Directly in PHC?

Because the digest was computed by the algorithm using the old parameters. Editing record text does not re-run the KDF, causing the right password to **no longer match**. There is no safe operation to "convert an Argon2id p=1 digest to a p=2 digest" without the original password or a specially analyzed scheme.

To upgrade, you must:

1. Verify the candidate password using the **old parameters in the record**.
2. Decide whether the profile **needs an upgrade** per current policy.
3. Rehash the **just-verified original password** with the new `p` and a **fresh salt**.
4. Persist the record via **CAS** so concurrent changes are not overwritten.
5. Proceed with MFA/reauthentication and authorization checks per policy.

## 9. Python: Illustrating Changing `parallelism` With argon2-cffi

The example below uses a **synthetic test-only password** and two `PasswordHasher` instances with identical `m,t` but different `parallelism`. Do not use it to print/log passwords or benchmark; `argon2-cffi` must be installed.

```python
from argon2 import PasswordHasher
from argon2.low_level import Type

OLD = PasswordHasher(
    type=Type.ID,
    memory_cost=64 * 1024,  # KiB = 64 MiB.
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

TARGET = PasswordHasher(
    type=Type.ID,
    memory_cost=64 * 1024,
    time_cost=3,
    parallelism=2,
    salt_len=16,
    hash_len=32,
)

demo_password = "DEMO-ONLY-never-use-as-a-real-password"

# Simulate record created before changing p.
stored_old_record = OLD.hash(demo_password)
assert ",p=1$" in stored_old_record

# Verifier uses m,t,p parameters embedded in the old record.
assert TARGET.verify(stored_old_record, demo_password)

# check_needs_rehash only compares profiles, does NOT verify password.
assert TARGET.check_needs_rehash(stored_old_record)

# Rehash only once password has been verified correct.
new_record = TARGET.hash(demo_password)
assert ",p=2$" in new_record
assert TARGET.verify(new_record, demo_password)
assert not TARGET.check_needs_rehash(new_record)

# In a real app: CAS old record -> new record;
# never print records/passwords or keep them in logs.
```

### Takeaways

- `TARGET.verify(stored_old_record, demo_password)` **does not use `p=2` to recompute the `p=1` record's digest**; it reads parameters stored in the record.
- `check_needs_rehash` compares the current configuration against the record and returns a **policy signal**, not proof the user entered the right password.
- `TARGET.hash` produces a new record with `p=2` and a **fresh random salt** per library API.
- `new_record` must not be saved if a password change/reset occurred before the write. Transaction/CAS is required.
- Even when only changing `p`, **rehashing actually recomputes the KDF**, consuming resources. Do not attempt across all accounts without plaintext.

**Example limitations:** this is a small API-illustration snippet lacking input guards, resource limiters, account lookup, MFA, secret manager, logging policy, race prevention, and DB operations. `m=64 MiB,t=3,p=1/2` is an example profile, **not a mandatory default** for every environment.

## 10. Startup Validation: Never Allow Arbitrary `p` Into Production

A common mistake is reading `ARGON2_PARALLELISM` straight from environment variables, checking only that it is an integer, and accepting any value. When one instance has `p=1` and another has an out-of-policy `p=8`:

- Newly created hashes differ in profile by region.
- Workload and latency become uneven, risking unintended profile upgrades/downgrades.
- If each instance treats its own profile as the target, records can **bounce back and forth via rehashes** as users hit different instances.

Release an **approved policy version and `m,t,p` tuple**, validated before accepting traffic.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Argon2WriterPolicy:
    memory_cost_kib: int
    time_cost: int
    parallelism: int
    policy_version: str

    def validate(self) -> None:
        if self.policy_version != "argon2id-prod-v2":
            raise ValueError("unapproved_policy_version")
        if (
            self.memory_cost_kib,
            self.time_cost,
            self.parallelism,
        ) != (65536, 3, 2):
            raise ValueError("unapproved_argon2_profile")
        if self.memory_cost_kib < 8 * self.parallelism:
            raise ValueError("invalid_argon2_memory_lanes")


# Real policies must come from reviewed configuration changes.
policy = Argon2WriterPolicy(
    memory_cost_kib=65536,
    time_cost=3,
    parallelism=2,
    policy_version="argon2id-prod-v2",
)
policy.validate()
```

**Additional checks needed in production:** RAM/CPU quota checks, library limits, salt/tag lengths, concurrent jobs, secret sources, config drift, and ensuring test profiles are disabled. Profile IDs should hold **non-secret** configuration identifiers; never expose peppers/passwords/records in health endpoints.

### Do Not Confuse "Allowed to Read Old Hash" With "Allowed to Write Old Hash"

The verifier can continue supporting `p=1` so legacy users can log in, while the writer **only creates `p=2`**. If `p=2` has not rolled out to all readers yet, perform a **reader-first rollout** before enabling the new writer.

## 11. CAS on Rehash to Prevent Overwriting Password Changes

A race scenario:

```text
Request A: Old password matches, prepares to rehash p=1 -> p=2.
Request B: User resets password; saves hash of NEW password.
Request A: UPDATE without WHERE version; overwrites NEW record.
```

Without CAS, a parameter upgrade can unintentionally **restore an old secret**. Use optimistic locking:

```sql
-- Illustrative code; :... values must be bound parameters.
UPDATE account_credentials
SET password_scheme = 'argon2id',
    password_hash_record = :new_hash,
    password_version = password_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND password_scheme = :expected_scheme
  AND password_hash_record = :expected_old_hash
  AND password_version = :expected_password_version;

-- 1 row: rehash succeeded.
-- 0 rows: state changed; DO NOT retry unconditionally.
```

**Compute the new Argon2id outside a long row-locking transaction** where possible, then perform a short CAS. If CAS fails:

1. Never retry with an unconditional UPDATE or force the new record back to the old profile.
2. Distinguish another request rehashing the same password from the user **changing/resetting** their password or locking the account.
3. Re-evaluate whether to issue a session; do not rely on old password state when an account has been revoked.
4. Record a safe metric such as `rehash_cas_conflict` and re-check as needed, **without logging full passwords/hashes**.

**Session design note:** a **same-password rehash** may bump a storage version without being a **login secret change**. If the system uses `password_version` to revoke sessions, cleanly distinguish **hash-record version** from **credential-reset/authentication epoch** so users are not logged out needlessly. Still guard against races with real changes/resets.

## 12. Where Does Rehashing Belong in an MFA Login Flow?

If MFA is required, a **correct password does not complete login**.

```text
password verified
   |
   +--> optional rehash to new profile + CAS
   |     (does not imply privilege escalation)
   |
   v
pending MFA / risk policy
   |
   v
fully authenticated session
```

**Option A — rehash immediately after password verify**: the plaintext password is still in-request, allowing immediate hashing and clearing buffers before waiting on MFA. This avoids storing plaintext in session state, though a caller with a valid password who has not passed MFA can trigger hash-upgrade work. Rate limits, KDF budget controls, and policy approval for that behavior are required.

**Option B — rehash only after full MFA**: higher assurance before mutating credentials. To avoid holding plaintext during pending MFA, **prompt the user to re-enter their password** in an authenticated session or upgrade only during password changes. Adds user friction and slows migration.

**What not to do:** store plaintext passwords in Redis/pending sessions or pass them through queues while waiting for OTPs. Clearing memory later does not undo copies already written to caches/logs/snapshots.

### Does Verification Change After Increasing `p`?

The **online login** path must still:

- Limit password attempts prior to KDF to block online guessing and credential stuffing.
- Read `m,t,p` from old records only after validating profile/size to protect resources.
- Complete sessions only after MFA/reauthentication and account state checks.
- Handle DB/KMS/pepper/Argon2 errors distinctly from **password mismatch**; never fail open.
- Keep peppers/passwords/full PHC strings out of logs, analytics, and request traces.

## 13. Rollout, Canary, and Rollback When Changing `p`

Changing `p` in production should never be just editing an environment variable and restarting all nodes:

```mermaid
flowchart TD
    A["Review goal, baseline m,t,p"] --> B["Check library and profile allowlist"]
    B --> C["Benchmark & load test in production-like env"]
    C --> D{"SLO/resources met?"}
    D -- "No" --> E["Keep old profile, re-evaluate"]
    D -- "Yes" --> F["Deploy reader compatible with old + new p"]
    F --> G["Verify all instances, regions, workers"]
    G --> H["Enable new p writer / canary rehash"]
    H --> I["Monitor latency, CPU, RSS, CAS, login/MFA"]
    I --> J{"Canary meets criteria?"}
    J -- "No" --> K["Disable new writer/rehash, keep compatible reader"]
    J -- "Yes" --> L["Expand gradually, track accounts still on old p"]
```

### Why Reader-First?

New hashes embed `p` in the record. An older library version or custom verifier may fail to parse a new profile. Even when both `p` values are spec-valid, **older runtime support must be verified by testing**.

Suggested roadmap:

1. Inventory records at `p=1`, `p=2`, other algorithms, and legacy profiles.
2. Deploy readers capable of reading **every valid existing or upcoming profile** across all instances.
3. Switch writer profile on a canary slice, rehashing only after valid password verification.
4. Test mixed-version clusters, auditing older instances and config drift.
5. Roll out broadly if service quality holds and security review approves.
6. Schedule handling for remaining old-`p` records, especially dormant accounts.

### Rollback Must Preserve Reading New Hashes

If the canary already wrote `p=2` records, rolling back to a build that only reads `p=1` can break logins. **Never edit text `p=2` to `p=1`** to fake a rollback. The safe method is normally **turning off new writes/rehashes to the new profile**, while **retaining readers that verify already-created records**.

Do not roll back the database to an older snapshot if doing so loses valid password changes/resets. If algorithm version or schema changed alongside `p`, maintain a dedicated compatibility matrix and recovery strategy.

## 14. What Data Needs Monitoring When Changing `p`?

| Metric | Purpose | Never include |
| --- | --- | --- |
| `kdf_hash_latency_p95_p99` | Measure new hash/rehash creation time per profile. | Passwords, secrets, or full PHC strings. |
| `kdf_verify_latency_p95_p99` | Measure verification performance for old/new `p` records. | Plaintext or raw request bodies. |
| `kdf_jobs_inflight`, `queue_wait` | Monitor KDF concurrency and queue bottlenecks. | Unnecessary PII. |
| `process_peak_rss`, `oom_count` | Detect RAM growth and crashes. | Heap dumps containing passwords. |
| `cpu_usage`, `cpu_throttled_time` | Detect thread oversubscription/CPU quota limits. | Password data. |
| `credential_count_by_profile` | Track transition of `p=1` records to `p=2`. | Full hash strings or emails as metric labels. |
| `rehash_attempted/committed/conflict` | Measure migration speed and reliability. | Old/new hash strings, account-linked salts. |
| `login_error_rate`, `mfa_completion_rate` | Catch auth regressions when changing KDF profile. | OTPs, recovery tokens, cookies. |
| `runtime_writer_policy_version` | Alert on drift across nodes/regions. | Environment dumps containing keys/peppers. |

**Do not infer security strength solely from low latency.** A higher `p` yielding shorter runtime does not prove the password is harder to guess. Reports should compare **active parameters, measured performance, and risk assessment**.

## 15. Common Pitfalls Table

| Mistake | Why is it wrong? | Fix |
| --- | --- | --- |
| "Raising Argon2id `p` from 1 to 4 guarantees 4× strength." | `p` is not a strength multiplier; affects lane/perf structure. | Evaluate full `m,t,p` profile and threat model. |
| "`m=64 MiB,p=4` means one KDF uses 256 MiB." | Argon2id `m` is total nominal memory cost. | Budget RAM as `m × KDF_concurrency`, plus measured overhead. |
| "`p=4` means the service only handles 4 concurrent requests." | Lanes differ from KDF concurrency. | Put separate limiters/queues on total KDF jobs. |
| Treating scrypt `p` like Argon2id lane counts. | Different algorithm/cost structures. | Evaluate scrypt `N,r,p` and benchmark implementation. |
| Editing `p` in existing PHC strings without rehashing. | Digest was not computed with new parameters. | Verify old then create new record with fresh salt. |
| Always rehashing even when profile already matches. | Wastes CPU/RAM/DB writes and adds latency. | Use policy/`check_needs_rehash` after valid verify. |
| Letting client requests pass `parallelism` to select verifier. | Opens cost control/downgrade/DoS risks. | Select from stored hash record and server-side allowlist. |
| Letting records declare huge `p` and allocate unboundedly. | Can exhaust resources or crash library. | Validate profile/format before KDF. |
| Different regions running different writer `p`. | Drift, bounce rehashing, unstable latency. | Single policy version, startup checks, and alerting. |
| Measuring single-request latency and claiming higher throughput. | Ignores contention, CPU quota, and memory bandwidth. | Benchmark across load levels; measure p95/p99, RSS, throughput. |
| Raising `p` while dropping rate limits because "hash is strong". | Wrong passwords still burn CPU/RAM; online guessing unblocked. | Keep pre-KDF limiters and anti-bot/MFA. |
| Storing password in pending MFA to rehash later. | Creates long-lived secret copies. | Rehash within verified scope or re-auth after MFA. |
| Rehash UPDATE without CAS. | Can overwrite passwords just reset by users. | CAS on old record/version, handle conflicts. |
| Rolling back to a binary unable to read new profile. | Upgraded accounts fail to log in. | Reader-first rollout and rollback keeping compatible verifiers. |
| Logging full hashes and passwords to compare profiles. | Creates new sensitive data stores. | Emit profile ID, status, and aggregate duration metrics. |
| Assuming raising `p` replaces raising `m` or `t`. | Parameters provide different protections and costs. | Pick full profile from KDF and resource evaluation. |

## 16. Practical Scenarios

**Scenario A — New 16-core machines; app bumps `p=1` to `p=16`.** Engineering sees single-hash time drop, yet peak-hour logins get slower.

*Analysis:* Concurrent KDFs contend for CPU and memory bandwidth; more lanes does not equal higher throughput. Compare `p=1,2,4` under load, cap KDF concurrency properly, and pick profiles based on SLO/security review rather than nominal core counts.

**Scenario B — Service budgets RAM via `m × p × concurrency`.** Argon2id `m=64 MiB,p=4` is budgeted at 256 MiB per KDF.

*Analysis:* Argon2id defines `m` as **total memory cost** per computation. Fix the budget model to sum `m` across concurrent KDF jobs plus benchmarked overhead; still monitor threads/CPU/bandwidth.

**Scenario C — Editing PHC field from `p=1` to `p=2`.** Team wants a "quick upgrade" of the whole DB without waiting for users to log in.

*Analysis:* That is not rehashing; old digests are invalid under the new profile. Verify valid passwords and rehash with writer `p=2` and fresh salts, or run reset/recovery when plaintext is absent.

**Scenario D — New reader has `p=2`, old record has `p=1`.** Developer worries `TARGET.verify(old_record, password)` will apply the new parameter and break login.

*Analysis:* In supported PHC-aware libraries, the verifier reads `p` from the old record. Run real compatibility tests against old hashes/library versions; never force writer config onto legacy verification.

**Scenario E — One instance runs `p=2`, another still runs `p=1`.** Both rehash because records don't match local writer profiles.

*Analysis:* Creates a rehash ping-pong loop, wasting resources and hammering DB writes. Enforce a unified policy version, startup validation, and reader-first rollout before enabling the new writer.

**Scenario F — Password is reset mid-rehash.** An older login verified and is computing Argon2id `p=2`; a reset updates the record first.

*Analysis:* CAS against old hash/version prevents the stale rehash from overwriting the new password. Re-read account state before deciding session issuance; never retry unconditional UPDATEs.

**Scenario G — Changing `p` in an MFA-enabled system.** Team decides to cache plaintext passwords in Redis awaiting OTP so rehashing waits until both factors pass.

*Analysis:* Caching plaintext in pending MFA expands the leak surface. Either rehash right after password verification **without granting access**, or ask the user to re-enter their password post-MFA if policy demands full auth prior to credential updates.

**Scenario H — Testing `p=4` only on idle staging.** Looks fast, but production has CPU quotas and many concurrent bad guesses.

*Analysis:* Idle staging benchmarks fail to predict production. Measure under accurate quotas, concurrency, rate limits, p95/p99, throughput, RSS, CPU throttling, timeouts, and rehash load.

**Scenario I — Changing scrypt `p=1` to `p=4` thinking memory-hardness quadruples.** Monitoring tracks RAM only and ignores CPU.

*Analysis:* scrypt `p` adds ROMix work per spec and impacts CPU/implementation behavior; never treat it as a simple memory multiplier or thread count. Measure `N,r,p`, memory overhead, and throughput on the exact library.

**Scenario J — Profile upgraded, yet many inactive accounts remain.** Months later, 20% of records are still at `p=1`.

*Analysis:* Rehash-on-login only migrates users who actively log in. Establish dormant-account policy, notices, secure resets/recovery, legacy support deadlines, and risk reviews rather than keeping legacy verifiers forever.

## 17. Test Matrix Before Increasing Parallelism

| Test case | Expected result |
| --- | --- |
| Argon2id writer `p=2` creates new record | PHC contains `p=2`, fresh salt, verifies accurately. |
| Verifier configured with writer `p=2` reads `p=1` record | Verifies right password and rejects wrong password. |
| `check_needs_rehash` on `p=1` record | Returns true when target profile differs, **never** treated as verify. |
| Record already on `p=2` and current profile | Does not rehash repeatedly on every login. |
| PHC `p` text altered with old digest | Fails verify; never edit records manually. |
| Malformed PHC, `m,t,p` outside allowlist | Safely rejected before KDF on dangerous profiles. |
| Wrong password on old record | No rehash, no session issued, rate limits applied. |
| Env `p` is 0, negative, bad string, or out-of-policy | Blocked at startup/release gate. |
| Two instances with different writer policies | Drift detected; rehash ping-pong prevented. |
| Load with `p=1,2,4` and fixed `m,t` | Latency, throughput, CPU, RSS, memory bandwidth/queue measured. |
| CPU quota below runnable KDF lanes | Throttling monitored, no uncontrolled OOM/timeouts. |
| 4, 8, 16 concurrent KDF requests | Global KDF limiter holds resources within bounds. |
| Concurrent rehash and password change/reset | CAS prevents overwriting new password. |
| Right password but MFA incomplete | No full session issued, no plaintext held in pending state. |
| Writer KDF fails after password verify succeeds | Classify rehash failure per policy; never bypass auth. |
| KMS/pepper/reader failure | Fail closed when unable to verify; never fall back without pepper. |
| Canary `p=2` then code rollback | Reader still verifies written `p=2` records. |
| Old accounts inactive past deadline | Reset/recovery plan ready; no promise of automatic full rehash. |
| Logs, traces, APM, metrics | No passwords, full PHCs, peppers, cookies, or OTPs. |

### Pseudocode Checking Rehash + CAS

```python
# Application pseudocode: account_store, auth_policy, limiter,
# and logger interfaces are assumed; NOT standalone runnable.
def login_password_stage(account_id: str, candidate_password: str):
    limiter.require_capacity(account_id)  # Before expensive KDF.
    record = account_store.fetch_credentials(account_id)
    auth_policy.validate_record_profile(record)

    if not auth_policy.verify_password(record, candidate_password):
        return {"status": "rejected"}

    if auth_policy.needs_rehash(record):
        # Use only the just-verified password and keep scope short.
        candidate_new_record = auth_policy.hash_current(candidate_password)
        changed = account_store.cas_rehash(
            account_id=account_id,
            old_hash=record.password_hash,
            old_version=record.version,
            new_hash=candidate_new_record,
        )
        if not changed:
            auth_policy.reconcile_changed_credential(account_id)

    # Valid password does NOT yet grant session when MFA is required.
    return auth_policy.create_pending_mfa(account_id)
```

This snippet illustrates **exact functional boundaries**, not a complete secure login implementation. Real code needs `finally`/scoped secret handling, anti-enumeration, CSRF/session handling, DB transactions, distributed rate limits, MFA replay protection, error handling, account-state checks for mid-KDF changes, and safe logging. Do not use it in place of vetted libraries/password services.

## 18. Deployment Checklist for Changing `parallelism`

- [ ] Identify whether changing `p` for **Argon2id or scrypt**, never confusing it with thread pools/concurrency.
- [ ] Document real goal: latency, throughput, CPU/RAM, offline cracking cost, or compatibility.
- [ ] Correctly model Argon2id `m,t,p`; **`m` is total memory cost/KDF**, never multiplied by `p`.
- [ ] Do not assume higher `p` scales security linearly; obtain security review for the whole profile.
- [ ] Benchmark old and new `p` **holding `m,t` constant** in initial comparisons.
- [ ] Measure p50/p95/p99, throughput, peak RSS, CPU throttling, and queue wait across load levels.
- [ ] Cap concurrent KDF jobs, avoiding oversubscription and OOM; account for memory bandwidth.
- [ ] New writer profile has allowlist, version, and startup validation; never let clients pick cost.
- [ ] Reader verifies **stored record's m,t,p**, bounding profiles before calling KDF.
- [ ] Never edit `p` on old hash strings; rehash only after valid password verification.
- [ ] Rehash from verified plaintext with **fresh salt**, using CAS against old record/version.
- [ ] Enforce clear password handling in MFA scope; never cache passwords awaiting MFA.
- [ ] Never grant full sessions before MFA and account policy checks pass.
- [ ] Reader-first rollout across all instances/regions; canary and rollback retain ability to read new records.
- [ ] Track records on old profiles, handle dormant accounts and legacy support deadlines.
- [ ] For scrypt, measure `N,r,p` and `maxmem` accurately; never apply Argon2id formulas to scrypt.
- [ ] Keep salts, password hash records, peppers, reset tokens, and logs properly classified.
- [ ] Maintain a test matrix covering right/wrong passwords, unknown profiles, KDF errors, concurrency, CAS, and rollback.
- [ ] Reports present **measured data**, risk-acceptance decisions, and accountable owners.

## 19. Takeaways

**Changing parallelism is not changing concurrent request capacity and does not guarantee a stronger password hash simply by raising one number.** For Argon2id, `p` is the lane count embedded in hash creation parameters; `m` is the nominal total memory cost of a single computation. For scrypt, `p` carries distinct algorithmic semantics; bcrypt and PBKDF2 have no equivalent `p` parameter in password hash records.

To upgrade safely, **select an approved writer profile, benchmark under production-like load, deploy compatible readers first, verify old records with stored parameters, and then rehash from the verified password with a fresh salt**. Persist via CAS, govern MFA/sessions, and monitor resources; when rolling back, keep the ability to read newly written hashes. This tightly binds **resilience against offline guessing** with **availability and correctness** in real-world login systems.

### References

- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — lanes `p`, memory `m`, passes `t`, parameter constraints, and format.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — `N,r,p` parameters and scrypt structure.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, work factors, salts, and migration.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — `PasswordHasher`, `verify`, and `check_needs_rehash`.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — protecting and verifying memorized secrets.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — login protections, rate limits, and reauthentication.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA and authentication flow boundaries.
