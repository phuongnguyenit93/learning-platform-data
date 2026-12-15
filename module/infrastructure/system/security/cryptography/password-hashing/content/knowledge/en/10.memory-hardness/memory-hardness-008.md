# CPU vs. memory trade-offs in password hashing

When choosing a password storage algorithm, we generally want to raise the cost an attacker pays for **each offline guessing attempt**. One approach is forcing the algorithm to repeat many CPU computations. Another is forcing it to require a **large amount of memory with interdependent data accesses**, making it harder for an adversary to raise throughput by running thousands of guesses in parallel on memory-constrained hardware. The second mechanism is called **memory hardness**.

The practical challenge lies in the **CPU vs. memory trade-off** (*time–memory trade-off*): if an adversary supplies less RAM than the algorithm was designed to use, they may have to recompute many intermediate states, increasing time or work per attempt. Yet on the registration and login server side, increasing RAM per hash also lowers how many requests can be processed concurrently. Consequently, parameter selection must consider **attack cost and service availability** within a single design.

Within the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the ultimate goal is storing and verifying passwords securely against guessing of leaked hashes, without storing decryptable encrypted passwords; understanding the role of salts, comparing Argon2id, bcrypt, scrypt, and PBKDF2, tuning work factors, and supporting hash upgrades. This lesson belongs to the **Memory hardness** chapter and focuses on the mechanics and decision-making behind trading computation time against memory.

## 1. Three types of resources to distinguish

In a password hashing computation, at least three quantities must be measured:

| Quantity | Meaning | Why it affects guessing cost |
|---|---|---|
| **Computation time** | Duration for one run to finish, including CPU time and memory waits | Governs single-guess latency, though it does not directly state throughput across multiple devices |
| **Memory capacity** | Amount of RAM/VRAM needed to hold working state during one run | Reduces how many guesses can run concurrently when total memory is bounded |
| **Memory bandwidth and access latency** | Speed and wait time for reading/writing data regions in the working state | Can create a bottleneck even when sufficient RAM/VRAM capacity remains |

Do not collapse these quantities into a single number. An algorithm using lots of RAM does not automatically require a proportionally faster CPU. Likewise, adding iterations can slow a hash down without increasing the amount of state that must be retained.

**Memory-hard** does not simply mean "allocate a big array." A memory-hard design must feature a data-dependency structure where discarding state to save memory incurs substantial extra cost. Simply allocating an array and never using it will not hinder memory-optimizing adversaries.

### How do CPU-bound and memory-bound differ?

- A **CPU-bound** computation is limited primarily by operation execution speed. Adversaries with many cores or specialized hardware can increase throughput if per-task memory is tiny.
- A **memory-capacity-bound** computation needs substantial dedicated memory per candidate; concurrent tasks are capped by available capacity.
- A **memory-bandwidth/latency-bound** computation continuously accesses state in RAM or VRAM; adding compute cores fails to scale throughput proportionally once data buses saturate.

These conditions can occur simultaneously. When tuning a password KDF, measure on real hardware to identify where the bottleneck lies.

## 2. Threat model: why think about memory?

Suppose an adversary has obtained an account table with password hashes and salts. If the app uses SHA-256 directly, each candidate check is very fast. If it uses PBKDF2-HMAC with many iterations, each attempt costs additional compute work. With well-configured Argon2id or scrypt, each attempt must also process a substantial memory region.

~~~mermaid
flowchart LR
    A["Candidate password"] --> B["Password KDF"]
    S["Salt from record"] --> B
    P["Cost: time and memory"] --> B
    B --> C{"Matches stored hash?"}
    C -->|No| D["Try next candidate"]
    C -->|Yes| E["Acceptable value found"]
~~~

Adversaries do not need to "decrypt the hash." They try high-probability passwords, compute verification outputs, and check for matches. **Unique random salts per hash** prevent records from easily sharing precomputed work, yet salts are stored publicly and add no intrinsic entropy to the password.

Distinguish two paths:

| Attack path | What does the adversary have? | Primary effective defenses |
|---|---|---|
| **Online** | Can only submit candidate passwords via the login API | Rate limiting, bot controls, MFA, generic error messages, and KDF load caps |
| **Offline** | Already holds hashes, salts, and parameters; tests on private infrastructure | Hard-to-guess passwords, unique salts, properly tuned password KDF, pepper governance if used |

API rate limiting **does not restrict** offline guesses on a hash dump. Conversely, raising memory cost does not by itself stop bots from sending floods of login requests that force the server to allocate RAM repeatedly.

## 3. What is a time–memory trade-off?

Suppose an algorithm must compute a chain of intermediate states and repeatedly access previously computed states. Two general implementation strategies exist:

1. **Keep many states in memory:** uses more RAM but avoids recomputing them, running the hash per its standard design.
2. **Keep only partial states:** reduces allocated memory, yet whenever discarded data is needed, the algorithm must recompute it or retrieve it through another slower path.

~~~text
Full-memory approach:
  Compute states A, B, C, D, E ...
  Keep needed states in RAM
  Access again as needed
  -> Higher RAM, less recomputation

Reduced-memory approach:
  Compute states A, B, C ...
  Keep only a subset
  When a discarded state is needed -> recompute from retained states
  -> Less RAM, extra computation and auxiliary accesses
~~~

This is a **time–memory trade-off** (TMTO). How hard it is to save RAM depends on the algorithm's structure, data-access schedule, and adversary strategy. One cannot naively conclude "halving RAM always doubles CPU work."

With a memory-hard password KDF, designers want an adversary's memory-saving strategies **not to yield an overly large overall cost advantage**. In deeper analysis, concepts such as computational cost, memory capacity/bandwidth, *cumulative memory cost*, or hardware area–time metrics may be used. These do not replace standard benchmarking; rather, they explain why **single-task** latency fails to reflect the full cost of **many** concurrent tasks.

### Memory hardness is not an absolute barrier

- Adversaries can still buy more RAM/VRAM or deploy multiple machines.
- Certain optimizations may lower memory at an acceptable recomputation cost, depending on algorithm and parameters.
- Outcomes depend on hardware: GPUs offer high bandwidth with limited VRAM capacity; CPUs usually have larger system memory and different access behavior.
- If a password is very common or leaked elsewhere, an adversary needs few candidates; even when each attempt is costly, the password can still be guessed.
- There is no basis to say "using 128 MiB ⇒ 128-bit security." MiB measures memory capacity, whereas bits of entropy describe the unpredictability of the generated password.

## 4. Why is increasing CPU not equivalent to increasing memory?

Suppose two configurations are measured on the same machine and both yield a single-hash latency of 250 ms:

- **Configuration A:** a KDF that mainly increases CPU iterations, with relatively small per-attempt memory.
- **Configuration B:** a memory-hard KDF with a large state region, heavy memory accesses, plus CPU cost.

An adversary can deploy hardware accelerators to run vast numbers of attempts under Configuration A. Under B, they must also factor in **concurrent memory regions**, allocation capacity, bandwidth, and recomputation penalties if shrinking memory. Thus, **identical 250 ms duration on one machine does not prove identical offline guessing resistance**.

There is no general formula converting "64 MiB of memory" into "how many CPU iterations" offer equivalent security. To compare, you need:

1. The same adversary model and hardware budget.
2. Specific parameters and library versions.
3. Measured or well-grounded candidate-guessing throughput on relevant hardware.
4. Multi-target behavior when an adversary targets many differently salted hashes.
5. Legitimate operating costs on the server side.

In design documents, explicitly state **what was measured versus what is merely assumed**, and never extrapolate a single latency number into a guaranteed "years to crack."

## 5. Where do the algorithms place their cost?

| Algorithm | Typical tuning | Memory traits | Meaning for CPU/memory trade-offs |
|---|---|---|---|
| **Argon2id** | Memory m, passes t, parallelism p | Configurable memory with dependent block-processing schedule | Enables balancing memory, time, and parallelism costs |
| **scrypt** | N, r, p | Uses large memory for the algorithm's processing structure | Memory-reduction penalty depends on scrypt's structure and recomputation strategy |
| **bcrypt** | Cost factor | Uses relatively small state compared to multi-MiB Argon2id/scrypt configs | Primarily increases computational work; lacks an analogously large tunable memory cost |
| **PBKDF2-HMAC** | Iteration count and HMAC function | Relatively small working memory | Primarily increases operation count; adversaries can exploit parallelism on suitable hardware |

This describes differences in **resource profiles**, not an absolute security ranking. Which algorithm fits best also depends on deployment feasibility, standards/compliance requirements, libraries, and concrete parameters. An overly weak Argon2id configuration is not automatically safer than every approved configuration of another algorithm.

### 5.1. Argon2id

Argon2id is typically preferred for new systems when platforms and libraries support it. The algorithm blends traits of Argon2i and Argon2d, using a hybrid data-access schedule to balance security goals. Therefore, never modify memory addressing or create custom Argon2 variants yourself.

Three parameters to understand accurately:

- **m — memory cost:** configured total working memory, usually expressed in KiB. E.g., m = 65536 KiB equals 64 MiB.
- **t — time cost:** number of passes over the memory structure per the specification; increasing t usually increases work and duration, though actual scaling must be measured.
- **p — parallelism:** algorithmic lane count / parallel capability. Raising p alters execution schedule and CPU load; **it does not automatically multiply total memory cost m by p**. Libraries may spawn multiple threads or handle lanes in their own ways.

In many high-level APIs, m is the **total** working memory of one Argon2id call, split across lanes appropriately—not "m MiB per lane." Nonetheless, total process memory still includes library overhead and buffers. You must also respect validity constraints among m, t, and p imposed by the implementation; never accept arbitrary parameters from tampered data.

Example illustrative configuration:

~~~text
algorithm    = argon2id
memory_cost  = 65536 KiB  # 64 MiB for the entire hash call
time_cost    = 3
parallelism  = 1
salt_length  = 16 bytes
hash_length  = 32 bytes
~~~

**This is not a mandatory parameter set.** Real choices must rely on appropriate security guidance, benchmarks on the organization's infrastructure, and concurrent load capacity.

A self-describing PHC-style hash string may look like:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<hash_base64>
~~~

Segments in angle brackets are placeholders, not a real hash. The library generates a fresh salt for each hash and stores the parameters needed for verification; any pepper used is managed as a separate secret.

### 5.2. scrypt

scrypt has parameters N (cost factor, typically a power of 2 in common APIs), r (block size), and p (parallelism factor). A memory estimate for **one scrypt computation block** commonly takes the form:

~~~text
memory_core_bytes ~= 128 * N * r
~~~

This is only an approximate core size; an implementation may allocate extra buffers, and peak memory depends on how p and real parallelism are handled. **Do not mechanically multiply the number above by p and call that mandatory RSS**, nor ignore p when computing throughput or work.

Changing N, r, or p can simultaneously affect compute cost, memory capacity, and parallelism. Parameters must be measured, bounded, and stored in a format enabling future verification.

### 5.3. bcrypt and PBKDF2

bcrypt controls work primarily via a cost factor; incrementing cost by one roughly doubles core work. Some implementations process only **the first 72 bytes of the password**: byte limits differ from Unicode character counts, so applications must never silently truncate passwords or add preprocessing steps without a compatibility policy.

PBKDF2-HMAC tunes via iteration count and PRF/HMAC choice. Raising iterations makes each attempt more CPU-expensive, without creating a large memory-hard working set like Argon2id or scrypt configurations. In environments with standards or library constraints, PBKDF2-HMAC can still be suitable if parameters follow approved policy.

**Never replace any password KDF with direct MD5, SHA-1, or SHA-256**, even with a salt concatenated. Fast hashes are not designed to impose high costs on individual password attempts.

## 6. Configured memory differs from total application RAM

For Argon2id with m = 65536 KiB, we often say each hash "uses 64 MiB." That figure states only the **algorithmic memory cost**. Total actual resources are also shaped by:

- Input/output buffers, temporary memory, and library metadata.
- Runtime memory, garbage collector, thread stacks, TLS, and base libraries.
- Number of hashes running concurrently, not merely open requests.
- Other application tasks: APIs, database clients, caches, queues, logging.
- Container CPU/RAM limits, NUMA, and whether swap or memory pressure is present.
- How the library implements p lanes and how the OS schedules them.

A RAM-heavy hash can be pushed into swap by the OS when RAM runs low, causing processing times to spike sharply. Never treat swap as a safe capacity-expansion tool; high latency, resource exhaustion, and leaving traces of sensitive data in external storage create additional operational risks.

### Estimating concurrent RAM

If **C** hashes run concurrently and each is configured for **M MiB**, the minimum estimate for working sets is:

~~~text
RAM_KDF_configured ~= C * M
RAM_total          > RAM_KDF_configured
~~~

Example:

| Concurrent Argon2id calls | m per call | Total configured working memory |
|---:|---:|---:|
| 4 | 64 MiB | 256 MiB |
| 8 | 64 MiB | 512 MiB |
| 16 | 64 MiB | 1,024 MiB = 1 GiB |
| 8 | 128 MiB | 1,024 MiB = 1 GiB |
| 16 | 128 MiB | 2,048 MiB = 2 GiB |

This is **multiplying configured resources**, not measuring RSS, peak RAM, or actual capacity. If each hash runs longer due to CPU/memory contention, queued requests and latency climb; the system needs **dedicated concurrent KDF limits** rather than allocating for every arriving request.

### Relating request rate and concurrency

In steady state, Little's Law allows estimating:

~~~text
L = lambda * W

L      = average concurrent KDF tasks running
lambda = steady-state task arrival/completion rate, tasks/second
W      = average time spent in KDF execution phase, seconds
~~~

Suppose **40 hashes/second** are measured, each spending an average of **0.2 seconds** in the KDF phase:

~~~text
L             = 40 * 0.2 = 8 tasks running on average
M             = 128 MiB
RAM_configured ~= 8 * 128 = 1024 MiB = 1 GiB
~~~

This result is not a peak bound: bursts can drive active tasks higher and W rises as resources saturate. CPU must also be sufficient to sustain 40 calls/second; having 1 GiB of RAM for KDFs **does not guarantee** achieving that throughput.

## 7. How do adversaries trade CPU for memory?

Adversaries do not necessarily implement KDFs in the latency-optimized manner of an application. They may optimize for **cost per guess** or **guesses within a timeframe**:

- **Invest in large memory:** run many tasks, each with ample RAM/VRAM, avoiding state recomputation.
- **Save memory per task:** retain less data and recompute as needed; viable if RAM/VRAM costs more than extra CPU work, though net gain/loss depends on the algorithm.
- **Switch hardware class:** GPUs/ASICs, high-RAM CPUs, or differently networked clusters offer distinct CPU/memory/bandwidth ratios.
- **Change guessing strategy:** focus on common passwords, a targeted user subset, or many leaked hashes; this changes total required budget.

### Capacity bound example

Suppose an attack device has **8 GiB of available memory dedicated to KDF tasks**, and each task needs **128 MiB** of configured working memory:

~~~text
8 GiB / 128 MiB = 64 concurrent tasks (theoretical capacity ceiling)
~~~

The figure **64** omits software, other state, bandwidth, CPU processing, and memory-saving recomputation choices. It is **not** 64 cracks per second or a guarantee the algorithm stops every GPU. If the adversary uses memory-saving techniques, feasible concurrency can change while compute cost rises, which must be analyzed or measured for that specific strategy.

### Why can't a RAM ratio substitute for "bits of security"?

Dropping from 128 MiB to 64 MiB does not prove an attacker "loses 1 bit" or "must run twice as long." Benefit depends on how data is accessed, pass counts, parallelism, bandwidth, and optimization tools. Nor does doubling m always double security.

Where TMTO analyses exist for an algorithm, apply them strictly under the matching parameter and hardware model. For application design, conclusions must be further verified via benchmarking, capacity planning, and an acceptable risk model.

## 8. How to tune m, t, and p?

With Argon2id, the three parameters **m, t, p** interact. Changing one can simultaneously shift latency, throughput, and CPU/RAM usage.

### Increase m where appropriate

Raising memory cost forces each calculation to hold and process more state. It can reduce how many parallel tasks an adversary runs on memory-constrained hardware. On the application side, however, it also lowers RAM-based KDF slots, and memory/bandwidth may bottleneck before CPU.

### Increase t where appropriate

Raising time cost makes the algorithm traverse memory for extra passes. This usually increases duration and work per hash, yet does not always substitute for raising m: the two changes stress different resources and have distinct TMTO impacts.

### Change p deliberately

Parameter p controls algorithmic parallelism, not concurrent user hashes. Raising p lets the library use more CPU cores **for a single hash**, shortening single-run completion time on multi-core hosts, yet CPU contention can lower aggregate throughput under load. Total m does not automatically multiply by p. Do not raise p merely because a server has many cores while skipping whole-system benchmarks.

### Reference benchmark matrix

Configurations in this table are **for testing only**; without measured results, no configuration can be declared best:

| Test config | m | t | p | Comparison purpose |
|---|---:|---:|---:|---|
| A | 64 MiB | 3 | 1 | Baseline |
| B | 128 MiB | 3 | 1 | Impact of raising memory, holding t and p |
| C | 64 MiB | 4 | 1 | Impact of raising passes, holding m and p |
| D | 64 MiB | 3 | 2 | Impact of raising parallel lanes |
| E | 128 MiB | 2 | 1 | Observing an alternative trade-off between m and t |

At minimum, record for each configuration: p50/p95/p99 latency, tasks/second throughput, peak RSS, CPU utilization, concurrent KDF slots, errors/timeouts, and behavior under mixed registration–login–reset load. Equal single-hash times do not imply equivalent offline security across configurations.

## 9. Repeatable benchmarking workflow

### Step 1 — State security goals and service budgets clearly

Define the database-leak threat model; allowed algorithms; account scope; deployment hardware; p95/p99 targets for login and registration; RAM and CPU limits per instance; and resources reserved for other requests. Never pick costs by "bigger is always better."

### Step 2 — Measure one KDF call in a production-like environment

Use the **real library/version**, CPU quota, container memory, and runtime configuration matching deployment. Run enough samples to measure variance, separating KDF compute time from total API duration (network, DB, rate limits, and MFA). Never rely solely on one laptop trial.

### Step 3 — Measure across concurrency levels

Test from 1 KDF slot up through 2, 4, 8... within safe budgets. Observe throughput, CPU, peak RSS, memory bandwidth, queues, allocation failures, and swap/throttling events. Test **login** and **registration** requests together so an open anonymous endpoint cannot starve legitimate user verifications.

### Step 4 — Measure overload conditions

When request volume exceeds capacity, the system must reject or throttle per policy **before** unbounded allocation occurs. Enforce active execution caps and finite queues. Never lower m/t/cost per request when CPU is high, as you could inadvertently create weaker hashes right when under attack.

### Step 5 — Select policy, store parameters, schedule upgrades

Pick a configuration meeting approved protection levels and operational budgets; document algorithm, version, m/t/p, salt, output length, library source, benchmark infrastructure, and next review date. When raising parameters, new registrations and password resets use the current policy; legacy hashes verify via their recorded parameters and can **rehash after successful user authentication**.

### Result recording template

~~~text
policy_id            = "argon2id-policy-v3"
algorithm/version    = ...
m/t/p                = ...
library/version      = ...
CPU quota / RAM      = ...
instance count       = ...
single hash p50/p95  = ...
mixed load p95/p99   = ...
throughput           = ... KDF/s
peak RSS             = ... MiB
max concurrent KDF   = ...
max queue length     = ...
timeout/error rate   = ...
approval date        = ...
rebenchmark trigger  = changes in hardware/load/security standards
~~~

Ellipses mark placeholders to fill with **measured results**, not pre-validated defaults.

## 10. Integrating memory-hard KDFs into registration and login

An expensive memory-hard configuration is useless if the application lets unauthenticated requests trigger unbounded KDF calls. Resource protection must happen **before** or alongside hash protection.

~~~mermaid
flowchart TD
    A["Registration or login request"] --> B["Validate input and rate limits"]
    B --> C{"Allowed to proceed?"}
    C -->|No| D["Safe response, no KDF slot taken"]
    C -->|Yes| E["Request bounded KDF slot"]
    E --> F{"Slot free within wait limit?"}
    F -->|No| D
    F -->|Yes| G["Password KDF with fixed policy memory and cost"]
    G --> H{"Task type"}
    H -->|Register / change password| I["Store hash with fresh salt"]
    H -->|Login| J["Verify stored hash"]
    J --> K["Check MFA, status, and upgrade hash if needed"]
~~~

The following pseudocode illustrates resource controls, not a specific framework's API:

~~~text
function register(account, rawPassword, requestContext):
    validateRequestAndPasswordPolicy(rawPassword)
    enforceRegistrationRateLimit(requestContext)

    withLimitedKdfPermit(maxConcurrent, maxQueueWait):
        hash = passwordHasher.hash(
            encodePasswordByPolicy(rawPassword),
            currentArgon2idPolicy
        )  # Fresh salt securely generated by library.

    saveAccountAndHashAtomically(account, hash)

function login(account, rawPassword, requestContext):
    enforceLoginRateLimit(account, requestContext)
    validateStoredHashFormatAndCostBounds(account.passwordHash)

    withLimitedKdfPermit(maxConcurrent, maxQueueWait):
        verified = passwordHasher.verify(
            account.passwordHash,
            encodePasswordByPolicy(rawPassword)
        )

    if not verified:
        return genericAuthenticationFailure()

    if passwordHasher.needsRehash(account.passwordHash, currentArgon2idPolicy):
        withLimitedKdfPermit(maxConcurrent, maxQueueWait):
            newHash = passwordHasher.hash(
                encodePasswordByPolicy(rawPassword),
                currentArgon2idPolicy
            )
        replaceHashIfCredentialUnchanged(account, newHash)

    requireAccountChecksAndMFA(account)
    return issueAuthorizedSession()
~~~

One successful login can trigger **two** KDF calls: one to verify the old hash and one to create a new hash if an upgrade is needed. Hence benchmarking only normal logins underestimates resources needed during a migration wave. Spread upgrade timing under control without weakening security checks.

In real deployments:

- Enforce explicit request and password size bounds to avoid needless allocation; handle Unicode consistently without silently truncating password bytes.
- Use vetted library **hash/verify** APIs; never hand-roll Argon2id, scrypt, or digest comparisons.
- Validate algorithms and bounds on m/t/p or parameters from stored records so tampered records cannot force the verifier to allocate huge RAM.
- For non-existent accounts, mitigate response/timing leaks via appropriate design; if using a dummy hash, include it in the KDF budget too.
- Constrain updates so rehashing never overwrites a concurrent password change.
- Never log plaintext passwords, peppers, authentication tokens, or sensitive derived values; govern read access to hash tables and backups.
- Concurrency caps can be shared or prioritized by business criticality so unauthenticated registrations cannot starve logins and account recovery.

Once hashed, a password **cannot be decrypted** to recover plaintext. To upgrade parameters for accounts that have not logged in, maintain temporary compatibility or a secure password reset flow; existing hashes cannot all be converted to a new configuration solely from stored data.

## 11. Trade-off analysis scenarios

### Scenario A — Can 128 MiB be replaced with more passes?

Team A proposes Argon2id m = 128 MiB, t = 2. Team B proposes m = 32 MiB, t = 8 because "the product m × t is the same."

**Analysis:** The product m × t **is not an interchangeable unit of security**. Lowering m can let an adversary run more parallel tasks on their hardware; raising t adds compute work without forcing them to hold 128 MiB per task. The two setups can differ sharply in throughput and TMTO resistance. Rely on algorithmic analysis and benchmarks, not simple products.

### Scenario B — Raising p from 1 to 4 to "spend four times the RAM"

An app uses Argon2id m = 64 MiB, p = 1, then switches to p = 4 thinking each lane adds another 64 MiB.

**Analysis:** m is the total configured memory cost per the Argon2 specification. p does not turn 64 MiB into 256 MiB. It affects work partitioning and parallel execution; in low-CPU containers, raising p can even worsen resource contention. Measure and stay within library limits.

### Scenario C — Server has 2 GiB RAM, picks m = 256 MiB for every request

The app divides 2 GiB by 256 MiB and decides to run 8 concurrent hashes.

**Analysis:** 8 × 256 MiB = 2 GiB equals **the entire physical RAM**, leaving zero room for runtime, OS, requests, database clients, and KDF overhead. This risks OOM. Identify **RAM dedicated solely to KDFs**, keep safety margins, measure RSS, and account for CPU and peak requests. Pick fewer slots, add instances, or tune parameters per approved policy.

### Scenario D — One hash takes 200 ms, concluding 5 hashes/sec

A team measures an average of 200 ms for one Argon2id call on a single thread and claims the whole cluster serves exactly 5 hashes/second.

**Analysis:** 5 hashes/second is merely the reciprocal of one call's time **under serial execution**. A multi-instance cluster can run in parallel, yet real throughput is bounded by CPU, RAM, bandwidth, queues, and other workloads. Benchmark throughput across concurrency levels instead of deducing cluster capacity from one division.

### Scenario E — "We have memory hardness, so rate limiting isn't needed"

A login API permits unlimited wrong-password requests, each running Argon2id m = 128 MiB.

**Analysis:** Precisely because the KDF consumes substantial RAM, the endpoint is easy to overload without online protections. Rate limiting, bounded queues, KDF budgeting, and operational observability are required. Memory hardness mainly raises **offline** guessing costs, while access limits protect **online**.

### Scenario F — "The hash is 32 bytes long, so the password has 256-bit security"

A user sets an easily guessed password while Argon2id produces a 32-byte hash using 64 MiB RAM.

**Analysis:** Digest length does not reflect password entropy. Salts and memory make each guess costlier, yet an adversary can test common candidates very early. Policy must block leaked passwords, encourage unique/random strings, and enforce MFA against online risk.

## 12. Acceptance testing

| Test | Expected result |
|---|---|
| Hash the same password twice | Fresh salt, normally different hash strings; both verify correctly |
| Vary m, hold t and p | Measure changes in RSS, p50/p95, throughput, and resources; do not infer solely from theory |
| Vary t, hold m and p | Measure added cost and latency impact; report exact test conditions |
| Vary p, hold m and t | Total m does not multiply by p; record threads/CPU and real impact |
| Wrong password, non-existent account, corrupted hash record | No session issued; safe failure without unbounded allocation |
| m/t/p parameters tampered to extreme values | Rejected or handled per policy before excessive allocation |
| 4, 8, 16... concurrent KDF requests | Peak RAM, CPU, p95/p99, and queues remain controlled; no unexpected OOM or swap |
| Unauthenticated registration burst | Rate limits/admission control trigger; work factor never lowered under overload |
| Concurrent registration, login, and reset | Resources apportioned by policy; legitimate logins remain serviceable |
| Successful login with legacy hash | Verifies with stored parameters; creates new hash if needed, conditional update |
| Unicode and very long passwords | Consistent encoding, explicit byte limits; no silent truncation and no plaintext logs |
| Hardware, library version, or instance count change | Benchmarks re-run; parameters and KDF limits reviewed |

During testing, record parameters and metrics with **explicit units**: KiB differs from KB, MiB differs from MB; milliseconds differ from seconds; configured memory cost differs from peak RSS. Missing units cause configuration bugs and wrong capacity conclusions.

## 13. CPU–memory design review checklist

- [ ] Understand memory hardness as a structure forcing state retention or recomputation penalties, not merely allocating a large array.
- [ ] Distinguish an **offline** adversary's trade-offs from an **online** server's request-handling resources.
- [ ] Account for memory capacity, bandwidth/latency, and CPU rather than a single millisecond count for one hash.
- [ ] Justify algorithm selection; explain differences in memory cost between Argon2id/scrypt and bcrypt/PBKDF2.
- [ ] For Argon2id, understand m/t/p properly; never multiply m by p or treat m × t as a universal security metric.
- [ ] Benchmark parameters under load with production-like CPU/RAM caps, capturing p50/p95/p99 and peak RSS.
- [ ] Enforce concurrent KDF caps, bounded queues, overload handling, and protection across registration/login flows.
- [ ] Never silently lower work factors during peaks; new hashes always follow approved policy.
- [ ] Unique salts are generated by a secure library; never infer password entropy from RAM size or digest length.
- [ ] Can verify legacy hashes per stored parameters, validate bounds before verify, rehash safely, and handle inactive hashes.
- [ ] Tested under mixed load, volume spikes, malformed data, Unicode, MFA, and sensitive-info leakage.

**Conclusion:** CPU vs. memory trade-offs are a major reason Argon2id and scrypt are valuable for protecting password hashes against offline guessing. Forcing each attempt to retain and access substantial data can shrink parallel advantages on memory-limited hardware; reducing memory normally incurs recomputation work, though exact trade-offs depend on the algorithm and adversary. A sound configuration must simultaneously **raise attack cost** and **keep registration/login within measured CPU, RAM, and latency budgets**, backed by per-record salts, load limits, and a clear hash-upgrade plan.
