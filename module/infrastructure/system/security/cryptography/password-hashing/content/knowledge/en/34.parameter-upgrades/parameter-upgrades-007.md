# Load Limiting When Upgrading Password Hashing Parameters

## 1. Why Can Raising KDF Parameters Overload a System?

In the **Parameter upgrade** chapter, the lesson **"Load limiting during upgrades"** addresses an operational paradox: **stronger password hashing configurations make offline guessing harder for adversaries, yet also require more CPU, RAM, or time on the server for every password creation or verification**.

A system may currently use low-cost bcrypt, older PBKDF2 iterations, or Argon2id with small memory/time costs. When raising costs to improve defense, the engineering team must answer:

- How much CPU/RAM does a single verification consume on deployed hardware?
- When **100–1,000 login requests arrive simultaneously**, how many KDFs can run concurrently?
- Does a login needing **old hash verification plus new profile rehashing** cause a load spike?
- When the KDF queue is full, is it ever permissible to skip hashing, dynamically lower cost, or grant a session anyway?
- How do you limit load **without opening extra password-guessing avenues**, locking out too many legitimate users, or breaking recovery?

This lesson belongs to the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, where learners master storing/verifying passwords safely against offline guessing, distinguishing password hashing from encryption, comparing **Argon2id, bcrypt, scrypt, and PBKDF2**, salting, choosing work factors, upgrading hashes, and protecting the login flow.

**Short definition:** *load limiting during upgrades* means enforcing a **measurable budget** on CPU, RAM, concurrent KDF operations, wait times, and credential migration rates so security parameters rise safely while preserving availability.

### Learning Objectives

After this lesson, you can:

1. Distinguish the **cost of a single KDF** from the **total cost of many running in parallel**.
2. Identify how parameters of Argon2id, scrypt, bcrypt, and PBKDF2 impact CPU/RAM.
3. Compute a **rough upper bound on concurrent KDF tasks** from RAM budgets and practical CPU limits.
4. Distinguish **verify**, **create hash**, **rehash-on-login**, **password reset**, and **dummy verify** in the load model.
5. Design **bounded concurrency, bounded queues, timeouts, backpressure, rate limiting**, and priority policies.
6. Prevent attackers from abusing login/recovery endpoints to cause **KDF denial-of-service**.
7. Explain what to do when verification succeeds yet **resources are insufficient to rehash immediately**.
8. Avoid dangerous mistakes such as **dynamic downgrades**, storing plaintext in message brokers for later rehashing, or skipping password checks on errors.
9. Plan canary/rollout/rollback phases, measuring p95/p99, OOMs, throughput, and account-level upgrade progress.
10. Write pseudocode and test criteria for a safe cost-upgrade flow across multi-node environments.

## 2. Reminder: Parameter Upgrade Differs From Algorithm Migration

**Algorithm migration** changes how password verifiers are derived, such as moving from an old fast hash to Argon2id. A **parameter upgrade** can keep the same algorithm while elevating its profile:

| Algorithm | Key parameters | Upgrade example | Resources to watch |
|---|---|---|---|
| **Argon2id** | Memory cost `m`, time cost `t`, parallelism `p`, version | Raise `m` or `t` per benchmark | RAM, memory bandwidth, CPU, worker threads |
| **scrypt** | `N`, `r`, `p`, API maxmem cap | Adjust memory/CPU per policy | RAM per op, CPU, native allocator |
| **bcrypt** | Cost and variant/format | Raise cost per roadmap | CPU and compute time, input limits |
| **PBKDF2-HMAC** | PRF/HMAC, iterations, output length | Raise round count or profile per policy | CPU, latency, compatibility |

Never equate `Argon2id m=65536 KiB`, `bcrypt cost=12`, and `PBKDF2 600000 iterations` by numeric magnitude. They measure **different kinds of cost** and must be benchmarked on actual libraries and hardware.

Numbers appearing in this lesson are **hypothetical calculation aids**, not fixed recommendations for every system. Production configurations must come from approved policies, library guidance, and load measurements.

### 2.1. Parameter Upgrade Is Not Password Change

When **rehashing** a verified password, the original password can **stay the same**, while the stored hash is regenerated with a **fresh salt and new parameters**. This is a verifier upgrade, not evidence the user chose a different password.

During **password change/reset**, the new password must pass policy checks, breached-password screening where appropriate, and be hashed with the current salt/cost. That operation normally carries a different session-revocation policy than a transparent rehash.

### 2.2. Old Parameters Are Still Needed for Verification

A self-describing hash can record scheme, version, salt, cost, and digest. For instance, an Argon2id PHC string or bcrypt format holds the details needed to verify. The server must verify candidate passwords **using the exact parameters that created that record**, then decide whether to rehash under the new profile.

**Never use current parameters to verify an old hash**, as the derivation will mismatch. Never edit just the `cost` field inside a hash string and treat the verifier as stronger.

## 3. Load Sources: Not All KDFs Come From Successful Logins

An accurate capacity plan classifies **every entry point that can trigger a password KDF**:

| Flow | KDF work | How can it be abused? |
|---|---|---|
| Login with right password | Verify; possibly extra rehash if cost is old | Login spikes; many accounts migrating concurrently |
| Login with wrong password | Verify against existing hash | Brute force, credential stuffing |
| Login with nonexistent account | Possibly dummy/decoy KDF to curb enumeration | Bots submitting floods of random usernames |
| Account signup | Create new hash after input/policy checks | Mass account creation |
| Password change | Verify current password + hash new password | Account/session abuse or request floods |
| Post-recovery reset | Hash new password when token is valid | Abuse of recovery endpoints and issuance |
| Profile switch at login | Verify old scheme + create new scheme hash | Load peak upon enabling rollout |
| Migration on account reactivation | Verify/rehash or require reset | Campaign spikes or post-incident waves |
| Password reauth/step-up | Extra verification | Repeated sensitive actions |
| Health checks or synthetic tests | KDF on synthetic credentials | Over-frequent runs self-inflict load |

**Do not design queues solely for rehashing** while forgetting that waves of wrong verifications also consume CPU/RAM. If a single login request can launch 2 KDF calls, counting "in-flight requests" no longer equals "concurrent KDF operations".

### 3.1. Verification and Rehashing Have Different Priorities

Password verification is **mandatory** to decide whether authentication may continue. Opportunistic rehashing is a **security upgrade when convenient** and may be deferred temporarily if policy still permits legacy verifiers.

Sharing one queue lets heavy rehashing starve resources and delay or time out new logins. Many systems therefore **protect verification capacity first, allocating remaining headroom to rehashing**.

However, if a legacy scheme is too weak or past its deprecation deadline, deferral cannot continue indefinitely. When upgrade capacity is short, **throttle rollout, scale resources, restrict legacy logins, or require secure recovery**—never permit out-of-policy logins.

### 3.2. Never Use Stored Hashes as "Candidate Passwords"

Even when upgrading parameters, the server cannot produce `Argon2id_new(password)` from `bcrypt_old(password)` without the original password. Hashing the stored hash into another layer does not equal a true verifier upgrade and can retain legacy semantics.

Rehash-on-login occurs when the server just received the **candidate password over TLS** and verified it. Never place candidate passwords into durable queues, logs, or cron jobs running hours later to perform migration.

## 4. Cost of One KDF vs Cost of Many Concurrent KDFs

### 4.1. Cost by Library and Profile

A benchmark must measure at least:

- **KDF execution time**: p50/p95/p99 while idle and under contention.
- **Incremental memory** per run: not just `m`, but also native buffers, stack, and runtime.
- **Threads/CPU actually used** per op, especially with parallelism settings.
- **Memory bandwidth** and cache pressure.
- **Verify vs hash differences**: verification cost may match or differ depending on library, format, and extra steps.
- **Queue wait latency**: how long requests wait for a slot.
- **Cancellation behavior**: client disconnects do not necessarily abort already-running native work.

If one op on an idle host takes 150 ms, never assume 20 concurrent ops also finish in 150 ms. CPU, RAM, and memory-bandwidth contention can drive p99 sharply higher.

### 4.2. Estimating RAM Budgets

For a pod/instance, define:

```text
M_limit       = total pod/instance memory limit
M_baseline    = application RAM with zero KDFs running
M_reserve     = headroom for GC, spikes, libraries, OS, and buffers
M_per_KDF     = estimated incremental memory per KDF at target profile

C_memory = floor(
    (M_limit - M_baseline - M_reserve) / M_per_KDF
)
```

This is a **rough memory-based upper bound**, not a guarantee that `C_memory` concurrent ops will run smoothly. Finding the right slot count still requires benchmarking CPU, bandwidth, request latency, and allocator/GC behavior.

Suppose a pod has a **2 GiB = 2048 MiB** limit, **640 MiB** baseline, **384 MiB** headroom, and each Argon2id verification consumes roughly **80 MiB incremental** (including estimated overhead):

```text
M_available = 2048 - 640 - 384 = 1024 MiB

C_memory = floor(1024 / 80) = 12 concurrent ops
```

Yet if the pod only has **2 vCPUs** and benchmarks show p95 latency only meets SLO at **3 concurrent KDFs**, then **3 slots** is a far safer starting point than 12. Actual values must be measured—never apply `min(12, vCPU)` as a rigid law, as KDF types and schedulers vary.

### 4.3. From Pod Limits to Cluster-Wide Budgets

If 10 pods each permit 3 concurrent KDFs, up to **30 KDF operations** may run at once. Yet pods may share a physical node, contend for CPU/memory bandwidth, or hit a namespace CPU quota.

Measure across:

- **Per process:** concurrent native/worker threads.
- **Per pod:** memory/CPU limits and RSS.
- **Per node:** multiple pods competing for CPU/bandwidth.
- **Per region:** traffic routed by load balancers.
- **Whole system:** combined login, reset, rehash, and attack traffic.

A semaphore inside **one process** is not a cluster-wide limit. If policy demands regional quotas, engineer admission/load shedding and controlled replica counts; distributed coordination must be resilient against network faults.

## 5. Queueing: Why Adding Workers Alone Does Not Fix Overload

### 5.1. Queueing Principles

Suppose each KDF slot handles `μ` ops/sec on average across `C` slots. Nominal capacity is roughly `C × μ` ignoring contention; real throughput is often lower.

If incoming demand `λ` exceeds serving capacity for a sustained window, **queues grow continuously**, and "waiting a bit longer" cannot reduce latency. Long queues also hold request contexts (potentially containing plaintext passwords), increasing RAM pressure and secret exposure in memory.

A useful steady-state relationship is **Little's Law**:

```text
L ≈ λ × W

L = average items in the system
λ = average throughput of completed jobs/sec
W = average time a job spends in the system
```

This is a property of queueing systems, **not proof** that enlarging a queue preserves SLOs. Near saturation, tail latency spikes rapidly and simple steady-state estimates break down.

### 5.2. Bounded Queues and Backpressure

A practical design requires at minimum:

- **Finite KDF slots** sized by benchmarks.
- **Finite waiting jobs**, preventing unbounded accumulation of requests and passwords.
- **Slot-wait deadlines**, followed by policy-defined overload handling.
- **Consistent request timeouts** across gateway, app, KDF worker, and DB.
- **Ingress rate limits** to reduce expensive requests early.
- **Telemetry** separating queue wait, KDF runtime, DB wait, and session issuance.

```mermaid
flowchart TD
    A["Login / change / reset request"]
    B["Validate input, auth state, anti-abuse"]
    C{"KDF slot available within budget?"}
    D["Run verify or hash in bounded worker"]
    E["Continue MFA/account/session policy"]
    F["Small queue with deadline"]
    G{"Deadline expired without slot?"}
    H["Safe overload response, no session"]
    A --> B --> C
    C -- "Yes" --> D --> E
    C -- "No" --> F --> G
    G -- "Got slot" --> D
    G -- "Expired" --> H
```

For requests exceeding limits, the system can return **429 or 503** (and `Retry-After` where appropriate) without revealing account state. Choose codes and retry semantics per API/rate-limit design, never treating a status code alone as proof of security.

### 5.3. Admission Before Allocating Large RAM

Do not wait until the KDF starts allocating 64–256 MiB to check for "overload". **Acquire a slot/admission before invoking the KDF library**. If no slot is acquired before the deadline, treat the request as overloaded.

Note when running KDFs in a thread pool: cancelling a `Future`/promise in application code **does not necessarily stop running native work**. Thus, release slots only when the real native work finishes, preventing new jobs from starting while old ones still hold RAM.

## 6. Two-Budget Design: Mandatory Verify vs Deferrable Rehash

An effective structure during parameter upgrades is **separating login serving budgets from upgrade budgets**.

| Work type | Goal | Execution condition | When slots are full |
|---|---|---|---|
| **Verify password** | Confirm candidate matches credential | After input/policy checks and admission | Wait briefly or return overload; **never skip verify** |
| **Create hash for signup/change/reset** | Store new credential under current profile | After required flow proof and policy | Wait briefly or fail safely; **never use weak cost** |
| **Opportunistic rehash** | Upgrade credential after valid verify | Record needs upgrade and remains eligible | May **skip this opportunity** if policy allows legacy temporarily |
| **Deadline-mandatory rehash** | Block continued legacy use past policy | Legacy account eligible and able to upgrade | Throttle/step-up/reset/retry per policy; **no bypass** |
| **Synthetic/dummy verify** | Curb user-enumeration timing differences | Per threat model and budget | Never create bypasses; bound abuse and timing side channels |

**Rehashing should have a smaller quota or lower priority than verification** under high load, preventing a new profile rollout from blocking legitimate logins.

### 6.1. Slot-Partitioning Example

Suppose a pod safely benchmarks at **4 concurrent KDF operations**. A policy might reserve:

- **3 slots** for mandatory verification and password creation.
- **1 slot** for opportunistic rehashing.
- Hard total cap of **4**, even under concurrent load.

This is **one illustrative option**, not a fixed slot prescription. If no rehashes are waiting, verification may borrow idle capacity under a suitable scheduler. With priority queues, ensure rehash work is not starved indefinitely.

### 6.2. Protecting Fairness

A bot can flood wrong username/password guesses; if verify jobs consume 100% of capacity, legitimate users' rehashes stall. Conversely, if rehashes consume every slot, valid logins time out.

Combined controls:

- Rate limiting by IP, account, device/risk signals, and tenant.
- Weighted fair queuing across job classes if needed.
- Dedicated rehash quota under a hard aggregate cap.
- Prioritizing high-risk or near-deadline legacy credentials.
- Monitoring both **login success** and **rehash throughput**.

Never rate limit **per user only**: attackers can submit millions of distinct usernames to trigger dummy KDFs, exhausting shared capacity.

## 7. How Cost Upgrades Alter Latency

### 7.1. Latency Breakdown

A login request can traverse multiple stages:

```text
T_login =
  T_gateway_admission
+ T_DB_lookup
+ T_queue_wait_legacy_verify
+ T_legacy_verify
+ T_queue_wait_new_hash            (only when rehashing)
+ T_current_hash                   (only when rehashing)
+ T_credential_CAS                 (only when rehashing)
+ T_MFA_or_risk
+ T_session_issuance
+ T_network
```

Not every step runs sequentially in all architectures, yet this provides a useful frame to **measure components individually**. When p99 spikes, the culprit may be **queue wait**, DB saturation, or memory contention—not merely that the new KDF itself is slow.

### 7.2. Never Compare Full Login Latency Against a Single KDF Benchmark

An isolated Argon2id benchmark on an idle machine might take 100–200 ms. Yet with rehashing active on 50% of logins, the endpoint can run an extra KDF; adding queue wait and DB CAS can push total latency past SLO.

Benchmarks must include multiple profiles:

1. Verify **old** hash without rehash.
2. Verify **new** hash post-upgrade.
3. Verify old **plus** rehash and CAS update.
4. Password change: verify old + hash new password.
5. Registration/reset: hash new.
6. Mismatch traffic and nonexistent accounts under anti-enumeration policy.

**Never let averages hide p99 and legacy cohorts.** If most traffic already uses new hashes, a healthy average can mask the minority still incurring verify + rehash.

### 7.3. Timeouts Are Part of Security Policy

Gateway, app, worker, and DB timeouts must be coordinated. If the gateway times out while native KDF keeps running, client retries can **pile new jobs onto unfinished jobs**, collapsing the pool.

Check:

- Per-request deadlines, never unbounded retries.
- Whether cancellation actually stops work or merely stops waiting on results.
- Whether rehash/CAS commits after a response timeout, and whether that impacts session state.
- Whether clients retry with policy-compliant backoff/jitter rather than creating retry storms.
- Whether slots release on **actual work completion**, not merely HTTP disconnects.

**Principle:** congestion must produce **bounded rejections or controlled handling**, never unverified session issuance or ad-hoc cost downgrades.

## 8. Benchmark-Driven Parameter Tuning Roadmap

### 8.1. Selecting Target and Active Profiles

A cost-upgrade plan requires **stable versioned identifiers**:

```yaml
# CONCEPTUAL configuration example — NOT recommended production values.
password_kdf:
  scheme: argon2id
  current_profile: argon2id-v3
  profiles:
    argon2id-v2:
      memory_kib: 32768
      time_cost: 2
      parallelism: 1
      verify_only: true
    argon2id-v3:
      memory_kib: 65536
      time_cost: 3
      parallelism: 1
      verify_only: false
  migration:
    opportunistic_rehash_enabled: true
    rehash_max_concurrent_per_pod: 1
    global_kdf_max_concurrent_per_pod: 4
    max_wait_ms: 100
```

Each number only illustrates **how to version configuration**. Another pod with different CPU/RAM, runtime, or login demand may pick completely different profiles. Never copy this configuration directly without measuring.

Key invariants:

- Every **new** hash is created using the approved **current profile**.
- Verifiers still recognize **old** hash parameters for valid verification during the permitted window.
- The upgrade path creates a **fresh random salt** and new encoded hash.
- Hash computation is bounded by a resource-aware scheduler.
- Policy can **disable opportunistic rehashing** to relieve load without **lowering the cost of new credentials**.
- Never let clients pick lower profiles or costs.

### 8.2. Reliable Benchmark Process

1. **Specify hardware:** CPU model, RAM, memory limit, CPU quota, replica count, library/runtime versions.
2. **Measure baseline:** idle and loaded CPU/RSS without KDFs, plus DB/API throughput.
3. **Benchmark individual profiles:** Argon2id/scrypt/bcrypt/PBKDF2 with synthetic salts and test passwords.
4. **Step up concurrency:** 1, 2, 4, 8 slots or machine-appropriate steps.
5. **Measure verify + rehash:** not isolated hashing alone.
6. **Measure tail latency:** p95/p99/p99.9 given enough traffic, queue wait, and timeouts.
7. **Test resource contention:** multiple pods per node, CPU throttling, and GC.
8. **Test under attack traffic:** wrong passwords, fake identifiers, retry bursts.
9. **Budget headroom:** handle variance, node replacements, deploy spikes, and failovers.
10. **Lock budget + SLO + rollback criteria** prior to rollout.

**Note:** developer-laptop benchmarks suit only functional tests and rough exploration. Never extrapolate production costs from machines with vastly different CPUs, memory bandwidth, and CPU quotas.

### 8.3. Protection Level While Two Profiles Coexist

During an upgrade, credentials still on the **old profile** remain susceptible to offline guessing at the old profile's cost if the DB leaks. Raising cost for new hashes does not retroactively protect older records.

Therefore, a sound rollout measures:

- **Account-level upgraded credential share**.
- **Legacy credentials still actively logging in**.
- **Rate of newly created legacy hashes** (must hit zero after cutover).
- **Retention deadline for legacy verifiers** per threat model.

If migration rate cannot climb due to load, make an explicit **tradeoff decision between risk exposure and availability**, rather than silently leaving legacy records forever.

## 9. Admission Control: Stopping Overload Before KDF Allocation

### 9.1. A Simple Semaphore Is Insufficient for Production

A semaphore bounding active jobs is foundational, yet real systems also need:

- Bounded **queue depth and wait deadlines**.
- Distinct quotas for rehashing, verification, and credential mutations.
- Separation between pre-job **reservation** and worker-pool **execution**.
- Guaranteeing slots release only when native work completes.
- Coordination across processes/pods, not just one in-memory object.
- Graceful handling of process restarts, KDF timeouts, and DB errors.
- Observability of active slots, rejected jobs, and wait times.

In asynchronous API frameworks, never execute CPU-heavy KDFs directly on the **event loop**. An `asyncio` semaphore or Promise does not make a synchronous native function nonblocking.

### 9.2. Python Example: Bounding Concurrency With a Worker Pool

The code below illustrates **admission before submission** and holding the slot until actual work completes. It uses a synthetic stub, **not a production KDF/password verifier**.

```python
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from threading import BoundedSemaphore
import time

class KdfOverloaded(Exception):
    pass

class KdfPool:
    def __init__(self, max_running: int):
        if max_running < 1:
            raise ValueError("max_running must be positive")
        self.slots = BoundedSemaphore(max_running)
        self.executor = ThreadPoolExecutor(max_workers=max_running)

    def run(self, fn, *args, wait_for_slot=0.05, result_timeout=2.0):
        # Admit before creating a Future: avoid unbounded executor queues
        # holding endless secrets in args.
        if not self.slots.acquire(timeout=wait_for_slot):
            raise KdfOverloaded("KDF capacity exhausted")

        def guarded():
            try:
                return fn(*args)
            finally:
                # Release slot when REAL job finishes, not when
                # the HTTP client stops waiting for the response.
                self.slots.release()

        try:
            future = self.executor.submit(guarded)
        except BaseException:
            self.slots.release()
            raise

        try:
            return future.result(timeout=result_timeout)
        except TimeoutError as exc:
            # Worker may STILL BE RUNNING after timeout.
            # Do not release the slot again here.
            raise KdfOverloaded("KDF result deadline exceeded") from exc

    def shutdown(self):
        self.executor.shutdown(wait=True)

def fake_kdf_for_test(value: str) -> str:
    time.sleep(0.01)
    return "test-result"

pool = KdfPool(max_running=2)
try:
    assert pool.run(fake_kdf_for_test, "SYNTHETIC-ONLY") == "test-result"
finally:
    pool.shutdown()
```

**Limitations of the example:**

- `fake_kdf_for_test` does not derive real password hashes.
- Whether a thread pool fits depends on the native KDF library, GIL release behavior, and resource isolation; many systems use dedicated worker processes.
- `result_timeout` only limits **how long the caller waits**, not terminating the native KDF. Futures may continue executing in the pool; forced cancellation requires worker/process isolation at the right layer.
- Lacks per-IP/account quotas, retry policies, separate queue deadlines, MFA, DB, or sessions.
- Does not separate rehash and verify; production needs a scheduler/quota so rehashing cannot starve verification.
- When a Future is submitted and not yet started, it still holds a reservation; with `max_workers=max_running` and one slot per job, internal queues stay bounded through this code path. However, **all callers sharing the executor** must respect the same contract.
- Never capture passwords, args, or full tracebacks/locals in error telemetry.

### 9.3. Why Never Call `semaphore.release()` on HTTP Timeout?

Imagine 4 native KDFs running and the first client times out. If the API releases that slot right away, a new request grabs the "free" slot and starts a 5th KDF while the 1st still consumes RAM/CPU. Repeated client disconnects **nullify the cap of 4**.

Return slots only when work genuinely stops or completes. Killing native jobs requires worker isolation, cleanup, timeouts, and careful credential state verification.

## 10. Rehash-on-Login With Separate Quotas and Safe Deferral

### 10.1. Correct Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Auth service
    participant S as KDF scheduler
    participant V as KDF worker
    participant DB as Credential DB
    C->>A: Candidate password over TLS
    A->>DB: Read hash + cost/version
    DB-->>A: Old credential version
    A->>S: Reserve verify slot
    S->>V: Verify with stored salt/cost
    V-->>S: MATCH/MISMATCH
    S-->>A: Verify outcome
    alt Mismatch
        A-->>C: Authentication failed
    else Match, account/MFA policy satisfied
        A->>A: Check needs_rehash
        alt Rehash quota available
            A->>S: Reserve rehash slot
            S->>V: Hash candidate with new cost + fresh salt
            V-->>S: New encoded hash
            S-->>A: Result
            A->>DB: CAS update using credential_version
            DB-->>A: Updated or conflict
        else Insufficient quota, policy permits deferral
            A->>A: Emit secret-free MIGRATION_DEFERRED metric
        end
        A-->>C: Session only when auth policy passes
    end
```

The diagram shows a **fully authenticated decision**. In real products, design MFA, account status, auth epoch, transactions, and session issuance carefully before permitting login. **Rehashing does not replace verifying all mandatory factors**.

### 10.2. Scheduler Pseudocode for Upgrades

```text
function try_rehash_after_successful_verify(record, plaintext_candidate):
    require password_verified_against(record)
    require account_auth_policy_satisfied()

    if not needs_rehash(record):
        return ALREADY_CURRENT

    if not migration_policy.allows_temporary_legacy(record):
        return UPGRADE_MANDATORY_OR_RESET_REQUIRED

    reservation = kdf_scheduler.try_reserve(
        job_type=REHASH,
        profile=current_profile,
        max_wait=short_deadline
    )
    if reservation == NO_CAPACITY:
        increment_metric("REHASH_DEFERRED_CAPACITY")
        return DEFERRED

    try:
        new_hash = KDF.hash(plaintext_candidate, fresh_random_salt,
                            current_profile)
        outcome = credential_store.compare_and_swap(
            user_id=record.user_id,
            expected_credential_version=record.version,
            new_hash=new_hash,
            new_profile=current_profile
        )
        if outcome == CONFLICT:
            reload_account_and_credential_state()
            # Do not overwrite concurrently changed password.
        return outcome
    finally:
        reservation.release_only_after_real_job_finished()
```

This pseudocode expresses **principles**, not a runnable cryptographic API: types, transactions, and resource budgets must be concretely implemented. During **mandatory upgrades**, missing quota must not blindly return `DEFERRED` and grant an out-of-policy login; enforce controlled retries/step-up/resets.

### 10.3. Why Not Let Background Workers Rehash After the User Leaves?

If the password only exists during the login request, sending plaintext into a message broker or database for later worker processing creates a **new leak path**. Durable queues involve backups, logs, retries, DLQs, read permissions, and retention; secrets get copied repeatedly.

Safer approaches:

1. Rehash **in-request with a reservation** and CAS commit.
2. If quota is unavailable, **defer to the next valid verification** when policy allows.
3. For overly weak or incident-affected records, transition to **RESET_REQUIRED** and a verified recovery flow.
4. If genuinely crossing process boundaries, data must travel over protected short-lived channels with minimal lifetime and resource scheduling; **never turn raw passwords into durable data**.

### 10.4. Successful Rehash Does Not Imply a Strong Password

A common leaked password can still be rehashed with high-cost Argon2id. The KDF raises offline guessing costs, yet cannot stop someone who already knows the plaintext from logging in. On signals of password exposure, require **password change/step-up/MFA/passkeys**, rather than treating `rehash_success` as full remediation.

## 11. Race Conditions Between Upgrades and Password Changes

### 11.1. Example: Overwriting a New Password

Suppose an account is at credential version `v5`:

1. Request A verifies the old password and starts rehashing at the new cost.
2. Request B changes the password and updates the new hash to `v6`.
3. Request A finishes later and runs `UPDATE ... WHERE user_id=...`.
4. The old password is **written back**, invalidating the new password.

Because rehashing can take longer than verification, raising costs can **widen the race window** if DB writes lack concurrency checks.

### 11.2. Compare-and-Swap (CAS)

```sql
-- Illustrative SQL. :... values are parameterized bindings.
UPDATE account_credentials
SET encoded_hash = :new_hash,
    scheme = :new_scheme,
    profile_version = :new_profile_version,
    credential_version = credential_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND credential_version = :expected_credential_version
  AND credential_state = 'ACTIVE';
```

**Inspect the updated row count**. If 0, the account may have changed passwords, locked, switched to passkey-only, or been rehashed by another request. Never re-run an unconditional `UPDATE` just to "ensure success".

CAS guards against lost updates. Systems spanning multiple stores may need transactions/locking and a separate auth epoch; never assume a single SQL query guarantees every authentication invariant.

### 11.3. Credential Version vs Auth Epoch

- **Credential version** distinguishes whether the record changed between verification, rehashing, or password changes.
- **Auth epoch/session version** governs token/session validity if policy demands revocation after password changes, recovery, or incidents.

Same-password rehashing **does not automatically** require logging out all sessions. If every upgrade unconditionally increments auth epoch, users face mass logouts during rollouts. Conversely, password changes require policy-driven revocation and must never be skipped merely because CAS succeeded.

### 11.4. CAS Conflicts May Require Re-Checking Before Issuing a Session

If a record changed **due to a password change or account deactivation** mid-login, session issuance cannot safely rely on the verification result against the old credential. The backend must reload account/credential state and evaluate version/epoch and login policy.

Distinguish conflicts between **two same-password rehashes** (potentially safe to proceed after checks) and **password change/recovery/revocation** (which may require re-authentication).

## 12. Preventing KDF Denial-of-Service During Upgrades

### 12.1. Attacks Requiring No Valid Password

Adversaries do not need right passwords to burn Auth service CPU:

- Sending floods of wrong passwords to accounts with expensive KDF verifiers.
- Trying nonexistent usernames if the server runs a dummy KDF for every miss.
- Flooding registration or reset endpoints to force new KDF computations.
- Creating many old-profile accounts and triggering rehashes via valid logins if they control accounts.
- Abusing retries/client reconnects to spawn overlapping KDF calls.

Consequently, **rate limiting only after failed verify** is too late for many requests. Enforce admission/anti-abuse **before expensive work**, while avoiding turning account-existence checks into a user-enumeration channel.

### 12.2. Multi-Layered Defense Strategy

1. **Edge/gateway limits** per source using IP reputation and appropriate signals.
2. **Per-account/identifier throttling** without letting attackers easily lock out victim accounts en masse.
3. **Global KDF budget** per pod and infrastructure capacity.
4. **Bounded wait/queues** so requests/secrets do not pile up indefinitely.
5. **Risk-based challenges/step-up** upon signs of abuse.
6. **Account eligibility** checks prior to issuing sessions; never skip MFA.
7. **Dummy verification** designed under an anti-enumeration threat model, sharing the same budget so it cannot become a DoS lever.
8. **Observability** across request rates, overloads, cost profiles, queue depth, and p99.
9. **Recovery/rate-limit reset** for false-positive lockouts, without creating password bypasses.

### 12.3. The "Dummy Hash to Equalize Timing" Trap

An anti-enumeration design might run a dummy password KDF for nonexistent accounts. While reducing some timing deltas, it lets attackers submit arbitrary usernames to burn compute.

Combine **rate limiting, admission, error classification, non-revealing responses, and timing tests**, rather than running an ultra-expensive dummy Argon2id on every nonexistent lookup.

### 12.4. Malformed Hashes Can Trigger Out-of-Budget Allocations

If stored hashes or metadata hold oversized `m`, `t`, `iterations`, or `N`, an unbounded verifier can allocate past RAM limits or stall indefinitely. **Whitelist scheme, version, cost bounds, salt/digest lengths, and format** before calling KDF.

Never "repair" corrupt records by trimming cost before verification, as the result will no longer match the stored verifier. Fail safely on invalid records, log secret-free technical errors, and trigger repair/recovery flows if necessary.

## 13. Degraded Mode: What Can Be Turned Off and What Cannot?

When a new-profile rollout encounters overload, the system needs pre-designed **operational switches**:

| Overload action | Permitted? | Conditions |
|---|---|---|
| Temporarily **disable opportunistic rehashing** | Permitted | Policy still allows legacy verify temporarily, bounded and monitored |
| Reduce upgrade cohort percentage | Permitted | Emit no weak hashes for new credentials |
| Scale replicas/KDF workers or tune admission | Permitted | Measure node CPU/RAM and shared host impact |
| Return 429/503 with bounded retries | Permitted | Do not cause enumeration or issue unverified sessions |
| Move overly weak legacy accounts to RESET_REQUIRED | Permitted | Strong recovery and clear communication ready |
| Use a **weaker KDF profile** for new passwords when CPU is high | **No** | Dynamic downgrade producing weak credentials |
| Skip password verification when queues are long | **No** | Permits unauthorized access |
| Treat KDF timeout as password match | **No** | Critical fail-open flaw |
| Save plaintext passwords to DB/broker to rehash later | **No** | Creates an exposed secret repository |
| Grow queues indefinitely to "never reject anyone" | **No** | Inflates latency, RAM, and outage risk |
| Edit cost on stored DB hashes without rehashing | **No** | Verifiers no longer match passwords |

### 13.1. Fail Closed and Availability

For authentication, "fail closed" means **never granting access without sufficient verification**. It does not mean disabling all recovery or showing unhelpful errors forever. Good designs offer retry options, queue deadlines, incident notices, and protected support channels.

For **opportunistic rehashing**, deferring cost upgrades under load can be reasonable **when legacy hashes remain policy-permitted**. Yet record `DEFERRED`, set resolution deadlines, and prevent "temporary" exceptions from becoming permanent.

### 13.2. Never Roll Back by Downgrading Upgraded Credentials

During infrastructure incidents, software rollbacks must still **verify new hashes**; never rewrite password hashes to low cost for compatibility. In multi-version applications, ensure older nodes' parsers/verifiers already support the new profile **before rolling out hash upgrades**.

If compatibility cannot be assured, delay upgrades or deploy forward-compatible reader support; never use plaintext passwords or old stored hashes as a shortcut.

## 14. Algorithm-Specific Considerations for Load Limiting

### 14.1. Argon2id

- `m` usually represents memory in KiB in many APIs, but verify library docs; real RSS includes overhead.
- `t` adjusts pass count, affecting runtime/CPU and bandwidth.
- `p` can change lane/thread usage depending on implementation; benchmark both CPU and memory.
- Parallelism multiplied by per-op memory can trigger OOMs.
- Never dynamically alter `m/t/p` by system load for new hashes; profiles must remain stable and versioned.

### 14.2. scrypt

- `N` is a cost parameter, while `r` and `p` affect work and memory per algorithm design.
- Memory generally relates to `N` and `r`; standard estimates exclude implementation specifics and overhead, not solely `p`.
- APIs can enforce `maxmem` per op, yet **do not replace global concurrency limits**.
- Sudden `N` jumps can push latency and RAM past pod ceilings.

### 14.3. bcrypt

- Cost represents logarithmic work; **raising cost by one roughly doubles core work** in standard bcrypt.
- Primary bottleneck is CPU and time; lacks Argon2id/scrypt memory-hardness.
- Check legacy input limits—typically ~**72 bytes**—avoiding silent truncation during library upgrades.
- Measure contention between bcrypt jobs and other tasks.

### 14.4. PBKDF2

- Iteration counts scale PRF/HMAC work roughly linearly, while total latency still varies with implementation and hardware.
- PBKDF2 is primarily CPU-bound, making concurrency caps and CPU quotas critical.
- Explicitly store PRF, iteration count, salt, digest length, and profile/version.
- Under strict policy/compliance mandates, benchmark approved profiles rather than substituting unsupported algorithms.

### 14.5. No Single Load-Limit Policy Fits All KDFs

A migrating system might run **bcrypt verify plus Argon2id rehash** in one request, while running only **Argon2id verify** for another account. Because costs vary across cohorts, monitor **profile-specific concurrency/memory demand** and whole-machine load, not merely HTTP request counts.

Especially when supporting very costly or malformed legacy profiles, **bound parameters read from stored hashes** so one anomalous record cannot tie up the entire worker pool.

## 15. Load Testing: Simulate Both Legitimate and Attack Traffic

### 15.1. Do Not Load Test Only With Valid Passwords

A benchmark of "100 successful logins/sec" misses:

- Wrong passwords and nonexistent identifiers.
- MFA flows or locked accounts.
- Logins needing rehash from old profiles.
- Registrations, resets, and password changes.
- Retry storms during gateway timeouts.
- Time-of-day spikes or client rollouts.
- Node/region failures shifting traffic elsewhere.

Build a **workload mix** grounded in internally observable ratios, using **synthetic** credentials in authorized environments.

### 15.2. Test Scenario Table

| Scenario | What to verify |
|---|---|
| Verify current profile under steady load | p95/p99 and CPU/RAM within SLO |
| 30–50% of logins needing rehash (assumed) | Rehash quota does not starve verification |
| Spike in mismatches/nonexistent usernames | Anti-abuse and dummy-KDF budgets avoid OOM |
| Concurrent signup/reset alongside login | New hashes follow current profile with admission |
| Full KDF queue | Safe 429/503 rejection; no session bypasses |
| Client disconnect/timeout | Native jobs stay accounted until truly complete |
| Pod death / region failover | Surviving pods stay within resource headroom |
| Password change vs login rehash race | CAS blocks old password from overwriting new |
| Credential record with excessive cost | Parser rejects before KDF allocation |
| Old node during rolling deploy | Still reads new hash profile |
| Rehash paused due to overload | Valid logins operate per policy; `DEFERRED` metrics rise accurately |
| Rehash backlog stalled too long | Deadlines and legacy resolution plans apply |
| Reset flow during KDF overload | No cost downgrades and no invalid credentials issued |
| APM/crash reporters | No passwords, tokens, full hashes, or stack locals |

### 15.3. SLOs and Guardrails

An organization can define measurable guardrails for:

- Valid login completion rate.
- End-to-end and KDF-queue-wait p95/p99.
- KDF job rejects/timeouts by job class.
- Memory RSS/working set and OOM count.
- CPU saturation/steal time, plus memory bandwidth if measurable.
- Rehash throughput and remaining legacy credentials.
- CSRF/rate-limiting/anti-enumeration accuracy and false positives.
- Zero secrets in logs/APM/crash reports.

Avoid universal percentage or millisecond thresholds across all apps. Guardrails must match approved workload, assurance level, UX requirements, and infrastructure capacity.

## 16. Rolling Out Parameter Upgrades: Gradual Cost Scaling Without Simultaneous Spikes

```mermaid
flowchart TD
    A["Inventory old profiles and KDF traffic"]
    B["Benchmark target profile"]
    C["Lock slots/queue/deadline/SLO/rollback"]
    D["Deploy verifier reading new profile to all nodes"]
    E["Enable new hash creation under target profile"]
    F["Canary rehash-on-login with small quota"]
    G["Measure RAM/CPU, p99, login success, upgrades"]
    H{"Guardrails met?"}
    I["Reduce/disable opportunistic rehash; investigate"]
    J["Expand cohort under control"]
    K["Handle dormant accounts and legacy deadlines"]
    L["Retire old profile after confirming state"]
    A --> B --> C --> D --> E --> F --> G --> H
    H -- "Not yet" --> I --> C
    H -- "Met" --> J --> K --> L
```

### 16.1. Preparation Phase

Before rollout, engineering must:

1. Inventory credential shares by **scheme, profile, cost, and version** without exporting full hashes.
2. Separate normal logins, rehash-eligible logins, signup/reset/change, and dummy verifications.
3. Lock a target profile matching policy and capacity plans.
4. Test reading new hashes across **all deployed server versions**.
5. Deploy schedulers, rate limits, and bounded queues into production **before** enabling costlier profiles.
6. Verify account enumeration resistance, KDF error paths, and outage handling introduce no bypasses.
7. Build dashboards for security, SRE, and product teams.
8. Establish a rollback policy that never requires downgrading upgraded hashes.

### 16.2. Cohort Canaries Rather Than "Migrate Everything at Midnight"

If a server enables rehashing across the board all at once, large numbers of old-profile accounts logging in right after deployment create extra KDF load atop deployment churn.

A good canary:

- Enables rehashing for a small, stable, well-understood subset of accounts/tenants.
- **Keeps rehash quotas** separate from mandatory verification resources.
- Observes several representative load cycles rather than a few quiet minutes.
- Tracks retries, login timeouts, and errors on legacy accounts.
- Expands when guardrails hold; shrinks quotas if limits are breached.

Account cohorts carry differing risks. You may prioritize weak legacy credentials or sensitive accounts, yet never place most privileged accounts into an insufficiently validated experiment.

### 16.3. Multi-Region Deployments and Rolling Upgrades

If old servers **do not know the new profile**, logins with upgraded hashes can fail after load balancing to an older node. Safe ordering is therefore:

1. Deploy code capable of **verifying the new profile** to every node.
2. Confirm compatibility using synthetic credentials.
3. Only then enable **creating new-profile hashes** and rehash-on-login.
4. Retain compatible parsers/verifiers throughout the rollback window.
5. Verify feature flags and policies across every region.

Assess failover capacity: when one region goes down, redirected logins can push KDF job counts past budget in surviving regions even when each region passed solo benchmarks.

### 16.4. Defining Safe Fallback Paths

When p99/OOM breaches guardrails, rollback actions include:

- Pausing rehash-on-login while continuing to verify stored accepted profiles.
- Reducing rollout percentage or rehash quota.
- Scaling capacity in a controlled manner if benchmarks and budgets permit.
- Fixing parsers, worker schedulers, queues, or frameworks.
- Requiring high-risk legacy users to go through recovery if old verifiers are disallowed.

**Rollback does not mean:** rewriting new hashes to low-cost bcrypt or letting KDF timeouts return true. Already-created new hashes must continue verifying under their stored parameters even when part of a rollout pauses.

## 17. System Observability: Separating Security KPIs From Operational KPIs

### 17.1. Required Metrics

| Metric | Source | How to use |
|---|---|---|
| `kdf_running` by profile and job type | Worker scheduler | Check slot and resource adherence |
| `kdf_queue_depth` | Bounded queue | Spot backlogs and attack spikes |
| `kdf_wait_seconds` p95/p99 | Scheduler | Measure slot wait time separately from KDF runtime |
| `kdf_runtime_seconds` p50/p95/p99 | KDF worker | Benchmark real concurrency performance |
| `rehash_deferred_total` | Migration service | Track cost-upgrade backlog and reasons |
| `rehash_cas_conflict_total` | Credential DB | Spot races between rehash, password changes, and sessions |
| `login_result_total` | Auth service | Distinguish mismatches, overloads, internal errors, policy/step-up |
| `resource_rss_bytes` / CPU throttling | Pod/node | Measure real memory/CPU beyond `m` |
| `oom_events_total` | Runtime/container | Any OOM is critical and risks core dumps |
| `legacy_credential_remaining` | Aggregate credential metadata | Track upgrade progress by real accounts |
| `new_hash_profile_total` | Credential create path | Prove weak profiles are no longer generated |
| `token_revocation_checks` | Resource server | Confirm revocation policies work on change/recovery |

**Never store candidate passwords, full encoded hashes, salts/digests, tokens, OTPs, or peppers in metric tags.** High-cardinality sensitive data wastes resources and opens leak channels.

### 17.2. Denominators for Upgrade Rates

If you only measure:

```text
rehash_success_rate =
  successful credential CAS updates
  --------------------------------------
  valid rehash opportunities with slot
```

that ratio hides opportunities skipped for lack of quota. Also measure:

```text
rehash_admission_rate =
  rehash opportunities admitted to scheduler
  ------------------------------------------
  total valid rehash opportunities
```

and:

```text
current_profile_coverage =
  accounts with current credential profile
  ------------------------------------------
  total accounts allowed password login
```

Different denominators answer **different questions**. One account can log in thousands of times; never use new-profile login counts as the share of upgraded accounts.

### 17.3. Separating Queue Wait, Runtime, and Full Request

Suppose login p99 jumps from 500 ms to 1,800 ms. Causes could include:

- More expensive KDF profile.
- Longer queue waits for slots.
- Slower DB CAS or credential reads.
- CPU throttling after scaling down.
- Added MFA/risk checks.
- Client retry bursts.
- Runtime GC or native contention.

Never conclude "Argon2id doesn't fit" from end-to-end latency alone. Measure components separately and pinpoint the bottleneck before altering profiles or capacity.

### 17.4. Dashboards Must Distinguish Security Incidents From Availability Issues

Driving down legacy hashes must never obscure:

- Valid login completion rates.
- False-positive throttling/lockouts.
- Recovery availability when accounts cannot migrate.
- MFA/step-up outcomes.
- Login/recovery abuse.
- OOMs or crashes, especially because core dumps can contain secrets.

If a rollout upgrades 90% of hashes while blocking 20% of legitimate users from logging in, the rollout is **operationally unsuccessful**.

## 18. Policy for Low-Activity Accounts and Long-Lived Legacy Hashes

Rehash-on-login only gets a chance when users **provide real passwords and verify successfully**. Accounts idle for months can retain old-cost hashes indefinitely if the system only waits for logins.

### 18.1. Three Handling Directions

1. **Keep legacy temporarily with a deadline:** permit verifying old profiles within an approved window using rehash-on-login quotas. Monitor risk and remaining counts.
2. **Transition to `RESET_REQUIRED`:** when a scheme is too weak, high-risk, or past deadline, stop allowing logins with the old verifier; enforce strong recovery to set a new password.
3. **Disable password authentication** for accounts moved to passkeys/SSO where policy and recovery ensure password fallbacks are unneeded.

Never run a batch job hashing **old stored hashes** and call that a full upgrade. Password KDFs are one-way; the backend cannot extract original passwords from proper hashes.

### 18.2. When Evidence Shows the DB Was Leaked

If an adversary already holds a **pre-upgrade** hash snapshot, rehashing the current record does not erase the adversary's copy. They can still guess the old password offline and try logging in if that password remains active.

In incidents, enforce **forced password changes, MFA/passkeys, session revocation, and notifications** per threat model—not merely parameter upgrades. Opening too many KDF slots right after an incident to migrate quickly can OOM the service; combine account protection plans with capacity management.

### 18.3. Legacy Deadlines Must Consider UX

Dormant accounts can belong to legitimate infrequent users. A rule saying "everyone must reset tomorrow" can overwhelm recovery email/helpdesk capacity and create social-engineering avenues if support handles resets too loosely.

Segment by risk, give reasonable notice, test recovery channels, and size support demand—yet never let support worries keep a banned verifier alive forever.

## 19. Case Study: Raising Argon2id Cost Triggers OOM During Rehash Waves

A hypothetical application has:

- 800,000 accounts, mostly using an older Argon2id profile.
- Auth service runs **6 pods**, each capped at **2 GiB RAM**.
- Baseline is ~**700 MiB/pod** with no KDFs running.
- New profile uses more memory and takes longer to compute.
- Each pod defaults to **20 KDF workers** with no separate rehash quota.
- `needs_rehash` enabled for all accounts immediately after deploy.
- Clients routinely retry logins when waiting too long; gateway timeout is shorter than rehash duration.
- Crash collector automatically captures heap/core dumps for OOM debugging.

### 19.1. Why Did the Outage Happen?

At peak logins, one request can run **verify old profile + hash new profile**. If 20 workers run the new profile concurrently, total KDF RAM exceeds remaining capacity after baseline and overhead.

As CPU/memory bandwidth saturates, each KDF slows down. Gateway timeouts trigger client retries while running native jobs do not stop. This creates a **positive feedback loop: load rises → timeouts → retries → more load**.

Simultaneously, heap snapshots or core dumps from the Auth service may contain raw passwords, tokens, or key material. Protecting DB passwords with Argon2id **does not protect secrets sitting in RAM**.

### 19.2. Remediation Plan

1. **Pause opportunistic rehashing** if policy still permits legacy temporarily; never lower new-credential costs.
2. Measure real RAM limits, baseline, native memory, and overhead.
3. Benchmark safe concurrent Argon2id counts starting small; do not leave the 20-worker default.
4. Put **scheduler admission** before KDF, with small queues and clear deadlines.
5. Separate rehash quotas from verification to protect valid login availability.
6. Align gateway/client retries to avoid storms; account for native-job cancellation behavior.
7. Cap attack traffic and dummy KDFs under the same budget.
8. Disable/restrict **automatic raw memory dumps** on Auth services or gate them behind controlled exception workflows.
9. Re-enable rollout by cohort, monitoring p95/p99 queue wait, KDF runtime, OOMs, and rehash throughput.
10. Handle dormant/high-risk accounts per deadlines with recovery plans.
11. Verify CAS prevents rehashes from overwriting changed passwords.
12. Prove newly stored hashes verify on all nodes and across rollbacks.

### 19.3. The Right Conclusion

Do not conclude "Argon2id is too slow, switch back to SHA-256" or "just adding RAM solves everything". This incident primarily exposed poor **concurrency settings, headroom, timeouts, and rollout controls**.

The lesson is that **strong KDFs require equally strong load controls**. A cryptographically sound profile can fail on availability if paired with the wrong scheduler.

## 20. Common Misconceptions

| Misconception | Fact |
|---|---|
| "Raising work factor only affects adversaries" | Servers pay the cost during verify/hash too |
| "One Argon2id uses 64 MiB so a 2 GiB pod runs 32 KDFs" | Baseline, headroom, native buffers, CPU/bandwidth, and quotas also matter |
| "Adding more workers makes processing faster" | Can increase contention, RSS, OOMs, and p99 |
| "Semaphores don't need queues/deadlines" | Unbounded queues hold requests/secrets and inflate latency |
| "HTTP timeouts stop native KDFs" | Jobs can keep running; slots release only when real work ends |
| "Rehashing and verification share the same priority" | Verification is mandatory; opportunistic rehashing is best-effort |
| "When out of quota, skip password checks" | Severe authentication fail-open |
| "Under high load, temporarily lower KDF cost for new hashes" | Dynamic downgrade creating weak credentials |
| "If rehash fails, store plaintext to run later" | Creates a leak-prone credential store |
| "Every login runs only one KDF" | Verify + rehash can run two KDFs plus CAS |
| "Dummy hashes for nonexistent accounts cost nothing" | Can be abused for KDF DoS |
| "IP-based rate limits are enough" | Shared IPs/NATs, botnets, and multi-account sprays need layered defenses |
| "Stored hashes dictate arbitrary costs" | Parse and bound schemes/costs to block resource abuse |
| "Raising cost in DB without rehashing works" | Verifier stops matching the password |
| "Rehashes can overwrite newer records" | Requires CAS/versioning and conflict handling |
| "Rehashing means password change so log everyone out" | Session policy must separate verifier upgrades from secret changes |
| "Rollback means reverting to old cost" | Never downgrade existing hashes; continue verifying the new profile |
| "Many new logins mean many upgraded accounts" | Track account-level coverage, not request counts |
| "Using passkeys eliminates KDF load" | Password fallbacks/recovery or legacy verifiers may still exist |
| "Zero OOMs in a 1-KDF test means production is safe" | Test concurrency, failover, retries, and attack traffic |

## 21. Deployment Checklist for Load Limiting During Upgrades

### 21.1. Preparation

- [ ] Target Argon2id/scrypt/bcrypt/PBKDF2 profile and security rationale defined.
- [ ] CPU/RAM/p95/p99 benchmarked on production-like hardware and concurrency.
- [ ] Baseline RSS, memory limit, reserve, and actual per-KDF memory known.
- [ ] Budgets defined at process, pod, node, and region scopes.
- [ ] Verify, create hash, rehash, reset, dummy KDF, and step-up flows classified.
- [ ] Version/scheme/cost stored in hashes with a whitelisting parser.
- [ ] Every node can verify the new profile before new hashes are created.
- [ ] Dedicated rehash quota prevents starving verification.
- [ ] Bounded queues, deadlines, retry policies, and pre-allocation admission active.
- [ ] Rate limits and anti-enumeration avoid creating dummy-KDF DoS.
- [ ] Test vectors validate legacy hash semantics, especially bcrypt byte limits/Unicode.
- [ ] CAS/transactions stop rehashes from overwriting password changes.

### 21.2. Execution

- [ ] New hashes always use fresh salts and current profile; no dynamic downgrades under load.
- [ ] Rehash only verified passwords; never put plaintext into durable queues.
- [ ] KDF slots release only when native jobs actually finish.
- [ ] Synchronous KDFs never block async server event loops.
- [ ] Out-of-quota conditions fail safely; no sessions issued without verified auth.
- [ ] Where legacy hashes are allowed, `DEFERRED` metrics and explicit deadlines exist—no infinite deferral.
- [ ] Where legacy is disallowed, strong reset/recovery or equivalent protection exists.
- [ ] Login, MFA, account policies, and session issuance remain fully enforced.
- [ ] Monitoring separates queue wait, KDF runtime, DB wait, and total request time.
- [ ] Load tests include bursts, retry storms, pod failures, mismatches, resets, and concurrent password changes.
- [ ] Crash reports/APM contain no passwords, full hashes, tokens, or server secrets.
- [ ] Cohort canaries include a rehash kill switch and p99/OOM guardrails.
- [ ] Rollbacks never render old verifiers unable to read upgraded hashes.

### 21.3. Completion Verification

- [ ] No code paths generate weak-profile hashes during signup/reset/change.
- [ ] Shares of current-profile accounts, usable legacy accounts, and `RESET_REQUIRED` accounts known.
- [ ] Plan active for dormant/high-risk accounts.
- [ ] KDF queues remain bounded under traffic spikes.
- [ ] Memory/CPU headroom meets requirements at realistic replica counts and failover states.
- [ ] Runbooks exist for overload, malformed hashes, migration CAS conflicts, and KDF errors.
- [ ] Recovery and session revocation operate per policy without bypassing MFA.
- [ ] Schedule set for re-benchmarking when hardware, runtime, or threat models change.

## 22. Self-Check Questions

1. Why can raising Argon2id cost slow offline guessing while raising Auth server OOM risk?
2. How does a parameter upgrade differ from algorithm migration and password change?
3. Why must verifying old hashes use the stored salt and cost instead of current policy?
4. Which flows besides successful login can execute KDFs?
5. If a pod has 2048 MiB RAM, 640 MiB baseline, 384 MiB headroom, and 80 MiB per KDF, what is the rough RAM-based concurrency upper bound?
6. Why is the RAM-based upper bound not necessarily the KDF slot count to use in practice?
7. Why can adding workers decrease rather than increase throughput?
8. How do bounded queues differ from unbounded queues in protecting RAM and secrets?
9. What does Little's Law `L≈λ×W` tell us about waiting requests?
10. Why doesn't an HTTP timeout guarantee a native KDF stopped?
11. Under high load, should capacity prioritize verify or opportunistic rehash? Why?
12. When rehashing lacks a slot, what conditions allow deferring until the next login?
13. Why must plaintext passwords never be stored in a message broker for background cost upgrades?
14. How can dummy KDFs for nonexistent usernames turn into a DoS vector?
15. What issues can malformed cost parameters cause prior to signature or password checking?
16. How can a login needing verify + rehash affect p99?
17. What race bug does CAS prevent when password changes and rehashes run concurrently?
18. Why should credential version and auth epoch be distinguished?
19. In multi-region rollouts, why must old nodes understand new hash profiles before new hashes are created?
20. If SLOs are breached, can opportunistic rehashing be disabled? Can new-hash cost be lowered?
21. Why can't `rehash_success_rate` replace `current_profile_coverage`?
22. How should dormant accounts still holding low-cost hashes be handled when legacy support expires?
23. If an old database snapshot leaked, does raising cost on current hashes remove offline cracking risk on old passwords?
24. How can an Auth service crash collector become a password-leak vector?
25. Which metrics prove a parameter upgrade both raised security and preserved availability?

**Key takeaway:** **Raising the work factor is not just tuning a cryptographic number—it is a load-management engineering problem.** Benchmark Argon2id, scrypt, bcrypt, or PBKDF2 on real infrastructure; calculate RAM/CPU headroom; bound concurrency and queues before calling KDFs; separate mandatory verification from opportunistic rehashing; defend against abuse, timeouts, and retry storms; rehash only verified passwords with fresh salts; and commit via CAS. Under overload, throttle cohorts or defer upgrades if policy permits; **never downgrade new hashes, never skip verification, and never persist plaintext for later**. Track p99, OOMs, login success, and remaining legacy credentials to demonstrate the parameter upgrade is both secure and operable.
