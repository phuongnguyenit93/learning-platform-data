# Memory Cost at Login: Managing RAM and Scalability of Password KDFs

## 1. Why Does Memory Cost Directly Impact Scalability?

**Memory cost** is the amount of memory a password hashing / key derivation function (KDF) operation is configured to use. With Argon2id and scrypt, memory cost is a key part of anti-offline-guessing design: each password attempt must allocate and process a substantial memory region. When a hash database is stolen, this makes brute-forcing large numbers of candidate passwords more resource-expensive.

However, the server must also execute the KDF whenever a user logs in, signs up, changes a password, resets a password, or rehashes an old credential. If each Argon2id operation requires tens of MiB and hundreds of requests run simultaneously, **total RAM can climb to multiple GiB**. When memory exceeds the container/VM limit, the operating system may OOM-kill the process, causing widespread login failures.

Therefore, **memory cost at login** is a balancing problem between:

- The memory cost of **a single KDF operation**.
- The number of KDF operations that can run **concurrently**.
- The actual RAM allocated to the process/container.
- CPU, memory bandwidth, threads, and wait time.
- Replica count and overall system traffic.
- The ability to block requests before they generate KDF load.

The lesson **"Memory Cost at Login"** belongs to the **Scalability** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module covers storing and verifying passwords securely against offline guessing threats, distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salts, tuning costs, upgrading hashes, and protecting the login flow. This lesson focuses on **RAM budgets and maintaining service availability as login volume grows**.

### Learning Outcomes

After this lesson, you can:

- Explain the memory cost of Argon2id and scrypt, distinguishing it from CPU cost and concurrent request counts.
- Calculate RAM estimates for a single KDF, an instance, and an entire fleet.
- Understand why Argon2id m is the total memory cost of one KDF operation and is not multiplied by p.
- Design semaphores, bounded queues, rate limits, and pre-KDF admission control.
- Measure peak RSS, cgroup memory, CPU throttling, latency, and throughput under load.
- Handle legacy records using their stored KDF parameters without forcing a new writer profile onto old hashes.
- Roll out cost changes safely via benchmarking, canarying, rollback, and monitoring.

## 2. Memory Cost Across Password Hashing Algorithms

Not all algorithms express memory cost the same way. Never take an Argon2id number and apply it verbatim to scrypt, bcrypt, or PBKDF2.

| Algorithm | Relevant Parameters | Memory Behavior | Scaling Considerations |
| --- | --- | --- | --- |
| **Argon2id** | m, t, p, version, salt/tag length. | m is the nominal total memory cost for one KDF operation, typically in KiB. | Total RAM scales with concurrent KDF jobs; p is the number of lanes, not request count. |
| **scrypt** | N, r, p, salt, output length, library memory limit. | Memory-hard; dominant region typically relates to 128 × N × r bytes for one ROMix; multi-work scheduling depends on implementation. | Must account for p, buffers, and maxmem; do not assume peak RSS equals the theoretical formula. |
| **bcrypt** | Cost, variant/prefix, salt. | No configurable memory-hard cost like Argon2id/scrypt; primarily CPU-bound. | Scales with CPU and concurrent verify operations; verify library input limits. |
| **PBKDF2-HMAC** | PRF, iterations, salt, derived-key length. | Primarily CPU, not a memory-hard KDF. | Increasing iterations increases CPU/time; concurrency can still cause CPU exhaustion. |

**Argon2id is usually the preferred choice for new password storage when libraries and environments support it**, provided the profile is benchmarked and approved. scrypt is also memory-hard; bcrypt and PBKDF2 may still be required for verifying legacy records or due to compatibility/compliance constraints.

### Argon2id: m, t, and p

- m (memory cost) is the total memory an Argon2id operation is instructed to use, usually expressed in KiB in common libraries and PHC strings.
- t (time cost) is the number of passes; affects processing time.
- p (parallelism) is the number of lanes in the algorithm; it is not an HTTP request limit.

Illustrative profile example:

~~~text
scheme = argon2id
version = 19
memory_cost = 65536 KiB
time_cost = 3
parallelism = 1
salt_length = 16 bytes
tag_length = 32 bytes
~~~

65536 KiB equals **64 MiB** of nominal memory cost for one KDF operation. It does not mean the whole process uses only 64 MiB: there are also the Python/Java/Node runtime, heap, native allocator, TLS, DB pool, thread stacks, caches, and other tasks.

### scrypt: N, r, p

scrypt has a different memory-hard model. A common estimate for the dominant memory region of one ROMix is:

\[
\text{Memory}_{\text{ROMix}} \approx 128 \times N \times r \text{ bytes}
\]

Where N is the cost parameter, r is the block size parameter, and p is the parallelization parameter. This is **not a peak RSS formula for every library**. Implementations may run ROMix instances sequentially or in parallel, allocate extra buffers, and enforce maxmem. Read your library's documentation and benchmark on real hardware.

### bcrypt and PBKDF2

bcrypt and PBKDF2 typically do not allocate large RAM regions like Argon2id/scrypt. However, that **does not mean unlimited concurrent runs are safe**. A large number of concurrent bcrypt/PBKDF2 operations will still exhaust CPU, thread pools, and request workers, increasing latency across the entire application.

## 3. Three Tiers of Memory Budgeting

For production design, budget three tiers separately:

1. **Single KDF job:** memory cost and overhead when one hash/verify runs.
2. **Single instance/container:** total concurrent KDF jobs plus the rest of the application's memory footprint.
3. **Entire fleet:** replica count multiplied by jobs/instance, plus other services sharing nodes or the cluster.

### Initial Estimation Formulas

For Argon2id:

\[
M_{\text{KDF, instance}} \approx J \times m
\]

Where J is the number of KDF jobs running concurrently on one instance and m is the memory cost of one KDF operation, converted to the same unit.

For a fleet of R identical replicas:

\[
M_{\text{KDF, fleet}} \approx R \times J \times m
\]

This is the **nominal memory cost**, not actual total RSS. You must add headroom and other memory components measured on the real runtime.

### Example 1: Single Instance

Suppose:

- Argon2id m=65536 KiB = 64 MiB.
- At most 4 KDF jobs run concurrently.
- The application has 350 MiB baseline RSS when not running KDFs.
- KDF/native allocator overhead measured in staging is 12 MiB/job.

Estimate:

\[
M_{\text{KDF}} = 4 \times 64 = 256\ \text{MiB}
\]

\[
M_{\text{total}} \approx 350 + 256 + 4 \times 12
=654\ \text{MiB}
\]

If the container limit is 768 MiB, nominal remaining headroom is only about 114 MiB. This may be too low during traffic bursts, GC, caching, or background tasks. Measure peak RSS and cgroup memory under real load.

### Example 2: Entire Fleet

With 20 replicas, each running at most 4 KDF jobs:

\[
20 \times 4 \times 64\ \text{MiB}
=5120\ \text{MiB}
=5\ \text{GiB}
\]

This is the nominal memory cost for 80 running Argon2id operations. It **does not mean provisioning exactly 5 GiB of total RAM for the fleet**: each replica has its own baseline, overhead, and limits; the scheduler may colocate multiple pods on one node; and a node may host other workloads. Capacity planning is needed at both the pod/container and node levels.

### Quick Reference Table: Memory Cost and Concurrency

| Memory cost/KDF | Concurrent Jobs | Nominal Memory Cost |
| ---: | ---: | ---: |
| 32 MiB | 2 | 64 MiB |
| 64 MiB | 2 | 128 MiB |
| 64 MiB | 4 | 256 MiB |
| 64 MiB | 8 | 512 MiB |
| 128 MiB | 4 | 512 MiB |
| 128 MiB | 8 | 1 GiB |

This table only multiplies m × jobs; it excludes baseline/overhead and does not apply directly to scrypt, bcrypt, or PBKDF2.

## 4. Do Not Multiply Argon2id Memory Cost by Parallelism

A common mistake is seeing Argon2id m=64 MiB, p=4 and calculating 256 MiB per KDF operation. By Argon2 parameter definition, m is the total memory cost; p is the number of lanes.

| Profile | Nominal Memory Cost / One KDF | Lanes |
| --- | ---: | ---: |
| m=65536,t=3,p=1 | 64 MiB | 1 |
| m=65536,t=3,p=2 | 64 MiB | 2 |
| m=65536,t=3,p=4 | 64 MiB | 4 |

However, p still affects how the algorithm partitions work, thread scheduling, CPU, and memory bandwidth. If a library uses threads for lanes, increasing p can increase scheduling pressure. **Do not multiply m × p to estimate base memory cost, but do not ignore implementation overhead/behavior either.**

For scrypt, p has a different meaning, and memory behavior depends on how the library executes ROMix tasks. Do not use the Argon2id rule to extrapolate scrypt.

## 5. Why Raising Memory Cost Alone Can Cause Service Outages

Password KDFs are designed to be intentionally resource-expensive. Changing a profile from 32 MiB to 128 MiB can quadruple nominal memory cost per verification. If concurrency remains unchanged, total memory demand increases accordingly.

Possible symptoms:

- Containers get OOM-killed or enter restart loops.
- Nodes experience memory pressure, pod eviction, or swapping.
- GC pauses increase as heap and native memory compete.
- Request workers are held longer, stalling even non-KDF endpoints.
- p95/p99 login latency spikes.
- The autoscaler spawns more replicas, but each receives part of the burst, raising total KDF jobs.
- Database connection pools are held longer while requests wait for KDF.
- Unbounded request queues accumulate password payloads in RAM.

**Memory-hardness helps resist offline guessing, but it does not automatically protect online availability.** Rate limits, concurrency admission, and capacity planning are needed alongside KDF selection.

## 6. Admission Control: Bounding Before Running KDF

A foundational architecture:

~~~mermaid
flowchart TD
    A["Login request"] --> B["TLS, body limit, input validation"]
    B --> C["Edge/source and account rate limits"]
    C --> D{"Allowed?"}
    D -- "No" --> E["Throttled response"]
    D -- "Yes" --> F["Local KDF semaphore"]
    F --> G{"Slot available?"}
    G -- "No" --> H["Bounded queue or load shedding"]
    G -- "Yes" --> I["Validate credential record/cost"]
    I --> J["Verify password with stored profile"]
    J --> K{"Matched?"}
    K -- "No" --> L["Record safe failure event"]
    K -- "Yes" --> M["Optional rehash within budget"]
    M --> N["MFA and account-state checks"]
    N --> O["Issue session only after policy passes"]
~~~

The exact order may vary by system, but core principles must hold:

- Check body size and rate limits before running KDF.
- Never accept cost parameters from the client.
- Parse/validate the hash record and bound the profile before allocating RAM.
- Admit a request to KDF only if a slot or bounded queue space is available.
- Never let requests wait indefinitely in memory.
- Do not treat password mismatch, KDF backend error, and limiter unavailability as the same state.
- Issue a session only after password, MFA, and account policy checks complete.

### Semaphore vs. Rate Limit

| Mechanism | What Does It Limit? | Example |
| --- | --- | --- |
| Rate limit | Number of attempts over a time window. | An account/source is limited to a set number of attempts per policy. |
| Semaphore | Number of KDF jobs running simultaneously. | At most 4 Argon2id operations per instance. |
| Bounded queue | Number of requests allowed to wait. | At most 8 waiting jobs; reject or advise retry when full. |
| Global quota | Shared budget across multiple replicas. | Caps total fleet-wide KDF workload. |
| Timeout/deadline | Maximum wait duration. | Avoids holding workers indefinitely when the KDF pool is saturated. |

Rate limits do not replace semaphores: each account might send few requests, yet thousands of accounts can send them simultaneously. Semaphores do not replace rate limits: fast processing of single requests would still allow continuous password guessing over time.

## 7. Python Example: Bounded KDF Concurrency

The example below illustrates limiting concurrent Argon2id tasks using threading.BoundedSemaphore. It uses argon2-cffi; profile values are illustrative only and must be benchmarked/approved for a real system.

~~~python
from threading import BoundedSemaphore
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

# Illustrative profile; not a universal default for every production setup.
hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=64 * 1024,  # KiB = 64 MiB per KDF operation.
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

MAX_KDF_JOBS = 4
MAX_WAITING_SECONDS = 0.05
kdf_slots = BoundedSemaphore(MAX_KDF_JOBS)


class KdfCapacityExceeded(Exception):
    pass


def verify_password_with_capacity(stored_phc, candidate_password):
    # In a real app, validate input length and PHC/cost allowlist
    # before acquiring a KDF slot.
    acquired = kdf_slots.acquire(timeout=MAX_WAITING_SECONDS)
    if not acquired:
        raise KdfCapacityExceeded("kdf_capacity_exceeded")

    try:
        return hasher.verify(stored_phc, candidate_password)
    except exceptions.VerifyMismatchError:
        return False
    except (exceptions.InvalidHashError, exceptions.VerificationError):
        # Record/backend errors must not be treated as a valid password.
        raise
    finally:
        kdf_slots.release()
~~~

### Limitations of the Example

- This is a **single-process semaphore**, not a fleet-wide limiter. With 10 replicas, total jobs can reach 40.
- The semaphore does not bound requests waiting at the web server. Bounded admission/queueing is needed before calling this function.
- Never log stored_phc or candidate_password.
- Libraries may raise different exceptions depending on version/API; production code must clearly separate mismatch, malformed record, backend error, and resource error.
- Test timeout/slot release, cancellation, and process restart; ensure slots are never leaked on error.
- KDF memory cost is not the entire memory footprint. Monitor RSS/cgroup rather than relying solely on formulas.
- For bcrypt/PBKDF2, a semaphore remains useful for bounding CPU/workers despite lower memory cost.
- For scrypt, bound memory via N, r, p, and the library's maxmem rather than Argon2id memory_cost.

### A Very Dangerous Mistake

~~~python
# WRONG: an unbounded queue can accumulate request/password payloads.
executor.submit(verify_password_with_capacity, stored_phc, password)

# BETTER: admission control upfront, bounded queue, reject when full.
~~~

Not only active KDFs consume RAM; waiting requests also hold bodies, objects, session context, and references to data. **Queues must be bounded**, and plaintext passwords must never be stored in distributed queues.

## 8. Containers and cgroups: Which Limit Is the Real Limit?

In production, KDF memory cost runs inside a process, while the OS typically enforces limits via containers/cgroups or job schedulers. Do not look only at the node's physical RAM.

Check:

- **Container memory limit:** total cgroup memory the container is allowed to use.
- **Process RSS:** current resident memory of the process.
- **Peak RSS:** highest resident memory observed during the measurement window.
- **Memory working set:** platform-reported metric; calculation may vary.
- **OOM events/restarts:** container killed by kernel/runtime for exceeding limits.
- **CPU quota/throttling:** throttled CPU can slow KDFs down, causing requests to linger and increasing concurrency.
- **Native memory:** Argon2/scrypt libraries may allocate outside the managed heap; heap metrics do not capture everything.
- **Swap:** do not rely on swap to "cover" memory-hard KDFs without evaluating latency, secret handling, and policy.

### Headroom Illustration

Suppose a container has a 1 GiB memory limit:

| Component | Illustrative Budget |
| --- | ---: |
| Runtime, framework, TLS, DB pool, and cache baseline | 400 MiB |
| Native/runtime overhead and variance | 120 MiB |
| Reserve for bursts/GC/side work | 100 MiB |
| Remaining for KDF memory cost | 404 MiB |

If each KDF has m=64 MiB, the concurrent KDF budget by raw division is:

\[
\left\lfloor \frac{404}{64} \right\rfloor = 6
\]

Do not blindly choose 6 just because division gives 6. Benchmark peak memory, safe headroom, and CPU. A cap of 4 may be more appropriate to keep room when workload shifts.

### Measure Peak, Not Just Average

Memory cost is allocated per KDF operation. If you observe an average of 2 jobs but bursts hit 8 jobs, the peak determines OOM risk. Record:

- In-flight KDF jobs and queue depth.
- Peak RSS/cgroup memory per instance.
- OOM/restarts/evictions.
- CPU throttled time and KDF duration.
- Number of requests rejected by admission.
- Differences between login verify, new hash, and rehash.

## 9. Autoscaling Does Not Automatically Solve Memory Pressure

When logins slow down, an autoscaler may add replicas. This adds total capacity if nodes have resources, but it can also increase total KDF concurrency.

Example:

- 5 replicas × 4 KDF jobs = 20 jobs.
- Autoscale to 25 replicas × 4 jobs = 100 jobs.

At 64 MiB/job, nominal memory cost jumps from 1.25 GiB to 6.25 GiB across the fleet. If the node pool does not scale proportionally, pods may contend for RAM, get evicted, or cause node pressure.

### Coordinating Three Controllers

1. **Autoscaler:** replica count based on requests/CPU/queue/SLO.
2. **KDF admission:** per-instance job limits and, if needed, fleet-wide limits.
3. **Capacity manager:** node count, RAM/CPU quotas, and pod placement.

If scaling solely on CPU, memory-hard KDFs can exhaust RAM before CPU crosses threshold. If scaling solely on memory, replicas may keep multiplying and increasing total KDF jobs without a system-wide cap.

### Is a Fleet Quota Really Necessary?

A local semaphore suffices in many architectures when each pod has clear memory limits and the cluster has a capacity plan. However, if the fleet has an absolute KDF budget or a shared database/KMS is constrained, **global admission/quota** may be needed.

Distributed semaphores/leases carry trade-offs:

- Coordinator failures can cause requests to be rejected.
- Lease expiration while a KDF job is still running can exceed physical hard caps.
- The coordinator becomes a hotspot or single point of failure if poorly designed.
- Autoscaling and retries can cause many workers to contend for slots.
- Requires owner tokens, conditional renew/release, and fencing when touching downstream resources.

Even with a global quota, a **local semaphore is still required** to protect each container's memory limit. You cannot rely on a fleet-wide coordinator to stop a single pod from running too many KDFs.

## 10. Preserve Stored Memory Cost When Verifying Old Hashes

A hash record stores the memory cost parameters used. Example Argon2id PHC string:

~~~text
$argon2id$v=19$m=32768,t=3,p=1$<salt_base64>$<tag_base64>
~~~

This illustrative record has m=32768 KiB. If the current writer uses m=65536 KiB, the verifier must still verify the old record using its **stored parameters**. Never overwrite m in the string or apply the new profile during verification.

Correct flow:

1. Receive candidate password over TLS and enforce input limits.
2. Read the record from the credential store.
3. Validate format, version, salt/tag lengths, and KDF parameters against an allowlist/bounds.
4. Run the verifier using the **old record's parameters**.
5. If the password is wrong, do not rehash.
6. If right and the profile needs upgrading, hash the candidate with the current writer profile and a fresh random salt.
7. Write using CAS/optimistic locking so concurrent password changes/resets are not overwritten.
8. Continue MFA and account-state checks before issuing a session.

### Do Not Trust Unbounded KDF Parameters From the Database

The verifier must use the parameters stored in the record to reproduce the KDF, yet a record could be tampered with, corrupted, or contain an extreme cost. Before allocating:

- Accept only permitted schemes/versions.
- Check m, t, p or N, r, p against a historical profile allowlist.
- Bound record, salt, tag, and encoding lengths.
- Reject parameters exceeding the service's safety thresholds.
- Never fall back to SHA-256/MD5 or a cheaper KDF on verification error.
- Log a safe error code; never log the full PHC string.

## 11. Benchmarking Profiles and Concurrency

There is no single memory cost suitable for every server. Benchmark on **the exact runtime, container limits, CPU quota, and production-like workload**.

### A/B Testing

Hold other variables constant when comparing profiles:

| Item | What to Record |
| --- | --- |
| CPU | Model, core count, SMT, CPU quota, and throttling. |
| RAM | Container limit, baseline RSS, peak RSS, native overhead. |
| KDF | Algorithm, version, m, t, p or N, r, p, library and build. |
| Concurrency | Number of concurrent KDF jobs, worker pool, queue depth. |
| Workload | Right/wrong logins, legacy records, rehash, password change/reset. |
| Latency | p50, p95, p99 for verify and new hash. |
| Throughput | Requests/s and KDF ops/s under load. |
| Stability | OOMs, restarts, timeouts, queue rejections, and DB pool pressure. |

### Three Load Levels to Test

- **Single job:** baseline latency and single-operation memory footprint.
- **Normal load:** concurrent right/wrong logins at expected concurrency.
- **Burst:** sudden request spikes, including bots sending many usernames and wrong passwords.

Measure **old verify + new rehash** as well. A login can run two KDF operations if the record needs upgrading; verify-only benchmarks do not reflect migration phases.

### Sample Results Table

| Profile | KDF Concurrency | p95 Verify | p99 Verify | Peak RSS | OOM | Throughput |
| --- | ---: | --- | --- | --- | --- | --- |
| Argon2id m=32768,t=3,p=1 | 2 | To be measured | To be measured | To be measured | To be measured | To be measured |
| Argon2id m=65536,t=3,p=1 | 2 | To be measured | To be measured | To be measured | To be measured | To be measured |
| Argon2id m=65536,t=3,p=1 | 4 | To be measured | To be measured | To be measured | To be measured | To be measured |
| Argon2id m=65536,t=3,p=2 | 4 | To be measured | To be measured | To be measured | To be measured | To be measured |

Do not fill in estimated numbers and treat them as benchmarks. Profiles are illustrative candidates that must undergo security review and real-system measurement.

## 12. Rate Limiting, Dummy Verification, and DoS Risk

Logins require rate limiting **before KDF**. If bad requests are allowed to run Argon2id without limit, an attacker can exhaust RAM even without guessing a password.

Some systems run **dummy verification** for non-existent usernames to reduce timing account enumeration. However, dummy KDFs also consume RAM/CPU. Without source/global budget limits, an attacker can send floods of random usernames and trigger dummy KDFs continuously.

The design needs:

- Source/global admission at the edge before KDF.
- Account/identifier throttling to counter distributed attempts against one account.
- KDF semaphore and bounded queue.
- Dummy verifier only when warranted by the threat model, sharing the same managed budget and profile.
- Generic public responses, with internal metrics distinguishing failure classes.
- Fail closed when password verification or MFA checks cannot complete; never grant access because a limiter/backend failed.

**Rate limits and KDF concurrency are two distinct layers.** Rate limits bound attempts over time; semaphores bound simultaneously executing work. A request may pass rate limits yet still wait or be rejected because the KDF pool is full.

## 13. Rehash on Login and Doubled Memory Cost

When upgrading memory cost from an old profile to a new profile, a successful login may require:

1. Verify password with the old KDF.
2. Hash the verified password with the new KDF.
3. CAS update the credential record.

During that span, one request may require **two sequential KDF operations**, though not necessarily simultaneously. If the application accidentally runs verify and rehash concurrently or holds both memory regions for long, peak memory can exceed expectations.

### Rehash Controls

- Place rehash within the same KDF admission budget or a separate budget summed into the total.
- Never batch-rehash from old password hashes; without plaintext, a new verifier cannot normally be derived.
- Do not rehash on every login if the profile is already current.
- Rehash only after password verification succeeds.
- Use a fresh salt and the approved writer profile.
- Use CAS so password changes/resets are not overwritten.
- Never retain plaintext across pending MFA, sessions, or waiting queues.
- Never issue a full session just because rehash committed; MFA and account policies must still complete.

### When Verify Succeeds but Rehash Lacks Capacity

Policy may allow **deferring migration** if the failure relates only to capacity for the upgrade operation and password/MFA verification still completes per policy. Flag the old profile for retry on a future login. However, if the KDF verifier, KMS/pepper, or data source cannot properly verify, **never treat it as a successful login**.

Distinguish:
- PASSWORD_MISMATCH: candidate did not match.
- VERIFIER_ERROR: record/backend could not verify.
- KDF_CAPACITY_EXCEEDED: lacked resources to start or finish.
- REHASH_DEFERRED: password verified, but migration deferred per policy.
- REHASH_COMMITTED: new record updated successfully.

## 14. Production Configuration: Writer Profile and Resource Budget

The YAML example below illustrates linking the writer profile to runtime budgets:

~~~yaml
password_hash:
  writer:
    scheme: argon2id
    version: 19
    memory_cost_kib: 65536
    time_cost: 3
    parallelism: 1
    salt_length_bytes: 16
    tag_length_bytes: 32

  verifier:
    accepted_profiles:
      - argon2id_current
      - argon2id_legacy
      - bcrypt_legacy
      - scrypt_legacy
      - pbkdf2_legacy

kdf_runtime:
  max_inflight_per_instance: 4
  max_waiting_per_instance: 8
  queue_wait_timeout_ms: 50
  reject_when_saturated: true
  reserve_memory_mib: 320

observability:
  record_profile_id: true
  record_full_hash: false
  record_password_input: false
~~~

The numbers 65536, 3, 1, 4, 8, 50, and 320 are **illustrative values only**. Do not copy them straight to production without measuring baseline, peak RSS, native overhead, CPU quota, and traffic.

### Startup Validation

The application should fail startup/deploy if:

- The writer scheme is not on the allowlist.
- m, t, p, or salt/tag lengths do not match an approved profile.
- max_inflight or queue limit is invalid.
- Total memory budget lacks headroom per capacity policy.
- A legacy profile lacks a verifier or is no longer allowed.
- Production enables test bypasses, fast hashing, or request body logging.
- Regions run differing writer policies outside an intentional rollout.

Never automatically fall back to a lower cost when an environment variable is missing. **Missing security configuration must be surfaced**, not masked by weak defaults.

## 15. Scale-Out and Multi-Tenant Warnings

A multi-tenant service may share a KDF pool. Prevent one tenant from consuming the budget of other tenants:

- Rate limit by tenant/account/source.
- Global KDF concurrency cap.
- Fair queueing or weighted admission if prioritization is required.
- Bounded per-tenant quotas, preventing new tenants from creating unlimited keys.
- Limit registration/reset/recovery to curb non-login KDF workloads.
- Track workload by profile and tenant tier at an aggregate level; never log passwords or full hashes.

If one tenant is granted a higher KDF budget, include it in the **total memory budget** and avoid arbitrary per-tenant m values. Clients must never choose memory cost or time cost for their requests.

## 16. Failover, Restarts, and Cancellation

A KDF job may be in flight when:

- The client disconnects.
- The request times out.
- The process shuts down.
- The container restarts.
- The autoscaler scales in.
- KMS/DB fails after verification.
- The queue worker is cancelled.

Clearly define where jobs can stop and when semaphore slots are released. If a slot is released as soon as the HTTP response finishes while the native KDF keeps running after client disconnect, physical jobs can exceed the limit the application believes it enforces.

Controls:

- KDF execution must be tied to a trackable worker lifecycle.
- HTTP-layer timeouts do not guarantee a native KDF has stopped.
- Never release a slot early while work is still executing.
- Shutdown has a drain period, then stops workers as supported by the runtime.
- Process restarts must free memory and prevent infinite job retries.
- Never unconditionally retry expensive KDFs after a timeout.
- Emit metrics kdf_cancel_requested, kdf_completed, and kdf_worker_terminated reflecting actual states.

## 17. Metrics and Alerts

| Metric | Meaning | Alert When |
| --- | --- | --- |
| kdf_jobs_inflight | Running KDF operations. | Frequently hitting limit or violating invariant. |
| kdf_queue_depth | Waiting tasks. | Growing continuously, failing to drain after peak. |
| kdf_queue_wait_seconds | Time waiting for a slot. | p95/p99 exceeds SLO. |
| kdf_verify_duration_seconds | Verify duration by profile. | Spikes following deploy/CPU quota change. |
| kdf_hash_duration_seconds | New hash/rehash duration. | Rehash causes latency spikes. |
| process_resident_memory_bytes | Process RSS. | Approaching container limit. |
| container_memory_working_set_bytes | Platform memory working set. | Approaching limit or rising unexplained. |
| container_oom_events_total | OOM count. | Any OOM event involving the auth service. |
| cpu_throttled_seconds_total | CPU throttled time. | Rising alongside KDF latency. |
| kdf_admission_rejected_total | Requests rejected due to exhausted capacity. | Anomalous or prolonged increase. |
| auth_rate_limited_total | Requests blocked by online policy. | Bot/credential stuffing spike. |
| rehash_deferred_total | Migrations deferred due to capacity. | Large backlog of legacy records accumulating. |

Metrics must not attach emails, usernames, passwords, PHC strings, salts, peppers, or session tokens as labels. Use low-cardinality profile IDs, regions, instance classes, and outcome enums.

## 18. Practical Scenarios

**Scenario A — Increasing memory cost while keeping old concurrency.** A service raises Argon2id from 32 MiB to 128 MiB while still allowing 8 concurrent jobs.

*Analysis:* Nominal memory cost rises from 256 MiB to 1 GiB for 8 jobs. If the container only has 1 GiB total, baseline/overhead makes OOM very likely. Benchmark, lower concurrency to fit budget, or scale capacity safely; do not unilaterally lower writer cost outside policy.

**Scenario B — Autoscaling increases total KDF jobs.** 10 pods with 4 slots each scale to 40 pods.

*Analysis:* The local cap remains 4, but fleet capacity quadruples. Plan node/RAM capacity and add global admission if needed; local semaphores still protect individual pods.

**Scenario C — Miscomputing m × p.** Operations calculates Argon2id m=64 MiB,p=4 as 256 MiB/job.

*Analysis:* m is total nominal memory cost, p is lanes. Calculate using m × KDF jobs plus measured overhead; still check threads and memory bandwidth per implementation.

**Scenario D — Rate limits only.** Each account gets 5 attempts/minute, but a bot uses millions of distinct accounts to trigger KDF.

*Analysis:* Account limits do not protect global CPU/RAM. Add source/global admission and a KDF semaphore; bound dummy verifies and queues.

**Scenario E — Semaphore only.** At most 4 KDFs run at once, yet an unbounded queue holds thousands of requests with password bodies.

*Analysis:* KDF concurrency is bounded, yet the queue still consumes memory and workers. Add a bounded queue, timeouts, pre-KDF rate limits, and load shedding.

**Scenario F — Legacy hash has low memory cost.** The current writer uses 64 MiB, while the database has Argon2id records with m=32768.

*Analysis:* Verify using stored m=32768; only after password match rehash with the writer profile and a fresh salt. Validate profile before KDF and use CAS on update.

**Scenario G — Record altered with extreme cost.** An attacker modifies a database record to specify m in the hundreds of GiB.

*Analysis:* Never allocate based on arbitrary records. Validate scheme, parameters, and record length against an allowlist/limits before calling KDF; fail closed and alert internally.

**Scenario H — Client disconnects while native KDF keeps running.** The HTTP handler releases the semaphore on request cancellation, but the KDF library has not stopped.

*Analysis:* The logical slot is freed early, allowing physical KDFs to exceed the cap. Tie slots to the actual worker; verify library/runtime cancellation semantics and track job lifecycle metrics.

**Scenario I — Rehash doubles login latency.** An old record needs verification, followed by generating a new Argon2id hash.

*Analysis:* One login can perform two sequential KDF operations. Include verify + rehash in workload benchmarks, set budgets, and optionally defer rehash per policy under insufficient capacity while still completing authentication safely.

**Scenario J — Dummy KDF for anti-enumeration is abused.** A bot sends floods of random usernames.

*Analysis:* Dummy KDFs are also memory/CPU expensive. Bound at edge/source/global, semaphore, and queue; keep public responses uniform without permitting unbounded dummy work.

**Scenario K — New KDF profile spikes p99.** Container CPU quota is lower than staging, throttling threads.

*Analysis:* Laptop/staging numbers do not predict production. Benchmark under exact CPU quota/RAM limits, measure p95/p99, RSS, and throttling; canary rollouts and keep rollbacks reader-compatible.

**Scenario L — Dropping limiters for non-memory-hard bcrypt/PBKDF2.** A team assumes no semaphore is needed because each operation uses little RAM.

*Analysis:* CPU and workers are still finite; high verify volume can still saturate the service. Keep appropriate concurrency/rate limits and benchmark CPU rather than RAM alone.

## 19. Scalability Test Matrix

| Test Case | Expected Result |
| --- | --- |
| Single Argon2id verify at target profile | Measure actual latency, peak RSS, and CPU. |
| Increase KDF concurrency from 1 to 2/4/8 | Determine throughput, p95/p99, and memory scaling. |
| Container at production RAM limit | No OOM under approved load; headroom remains. |
| Low CPU quota | Throttling detected; KDF latency within policy or admission rejects. |
| Burst of wrong logins | Pre-KDF rate limit and bounded queue activate. |
| Many distinct accounts sending one request each | Global/source budgets prevent KDF capacity exhaustion. |
| Legacy Argon2id hash record | Verified using stored memory/time/parallelism. |
| Hash record with out-of-allowlist cost | Rejected before allocating large memory. |
| Rehash after password verify | New hash matches current profile, fresh salt, CAS succeeds. |
| Concurrent rehash and password reset | CAS conflict does not overwrite the new password. |
| Client disconnects during KDF | Slot released only when job actually ends or worker stops. |
| Worker restart/scale-in | No infinite retries; slots/queues cleaned up properly. |
| Autoscale replica increase | Capacity plan accounts for total KDF jobs and node memory. |
| Redis/rate limiter unavailable | Outage policy enforced; no unbounded fail-open. |
| KDF semaphore full | Bounded queue or load shedding; never exceeds cap. |
| Dummy verification | Has source/global limits and workload budget. |
| Legacy bcrypt verify | CPU concurrency bounded; input compatibility tested. |
| Legacy PBKDF2 verify | Iteration profile allowlisted and CPU budget measured. |
| scrypt verify | N, r, p, maxmem checked per library and peak RSS measured. |
| Logging/metrics | Contains no passwords, full hashes, account-linked salts, peppers, or tokens. |

## 20. Production Deployment Checklist

- [ ] Select KDF and writer profile per current policy; prefer Argon2id where appropriate.
- [ ] Specify memory cost per KDF operation in exact units; never confuse KiB with bytes or MiB.
- [ ] Distinguish Argon2id m, t, p from scrypt N, r, p and bcrypt/PBKDF2 cost/iterations.
- [ ] Calculate nominal RAM as KDF jobs × memory cost, plus measured baseline/native overhead/headroom.
- [ ] Verify container/cgroup limits, process RSS, peak RSS, native memory, and OOM events.
- [ ] Enforce local semaphore, bounded queue, timeouts, and load shedding.
- [ ] Enforce pre-KDF rate limits by account/source/global; do not rely solely on semaphores.
- [ ] Include login, registration, change/reset, password history, and rehash in total KDF workload.
- [ ] Never let clients or untrusted records control unbounded costs.
- [ ] Reader verifies stored profile; writer creates current profile with a fresh salt.
- [ ] Rehash only after successful verification, using CAS, never holding plaintext in pending MFA/queues.
- [ ] Define policy when verify succeeds but rehash lacks capacity; never confuse with verifier error.
- [ ] Benchmark under exact CPU/RAM quotas, runtime, and concurrency; measure p50/p95/p99, throughput, RSS, OOM.
- [ ] Test autoscaling, node placement, multi-tenant fairness, and total fleet KDF budget.
- [ ] Test cancellation/timeouts: never release slots before native KDF truly stops.
- [ ] Fail closed when password/pepper/MFA cannot verify; never downgrade KDF to relieve load.
- [ ] Logs/metrics contain only profile IDs, outcomes, and resource metrics; no secrets or full hashes.
- [ ] Canary new profiles, monitor, and roll back only with readers supporting generated hashes.
- [ ] Maintain runbooks for OOM, queue saturation, KMS outage, DB latency, and login p99 spikes.
- [ ] Ensure backups/restores preserve compatible credential records, KDF metadata, and key versions.

## 21. Key Takeaways

**Memory cost is only the cost of a single KDF operation; scalability depends on total concurrent KDF operations and the system's actual memory.** For Argon2id, m is total nominal memory cost per operation and p is lanes; do not multiply m × p to estimate baseline RAM. For scrypt, understand N, r, p and implementation limits. bcrypt/PBKDF2 primarily stress CPU but still require concurrency control.

A production system should choose profiles based on security guidance and benchmarks, budget at job/instance/fleet tiers, bound KDF via semaphores and bounded queues, rate limit before KDF, monitor RSS/CPU/latency, and roll out changes via canaries. During upgrades, the verifier reads the exact cost in old records; only after password verification succeeds does it rehash with the new profile and a fresh salt. **Neither silently lower security to handle overload nor allow unbounded KDFs to take down login across the entire system.**

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — choosing Argon2id/scrypt/bcrypt/PBKDF2, salts, work factors, and migration.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — m, t, p parameters and memory organization.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — N, r, p parameters and memory cost.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — hash, verify, and check_needs_rehash APIs.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — protecting memorized secrets and verification.
- OWASP, [Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html) — resource limits and protecting availability.
- Kubernetes, [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — memory/CPU requests, limits, and container behavior.
- Linux Kernel, [Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html) — memory controller and resource limits.
