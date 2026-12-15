# Mobile and Server Benchmarking

**Mobile and server benchmarking** is the process of measuring execution time, CPU/RAM consumption, energy impact, and load-handling capacity of password KDF algorithms across both mobile devices and server-side authentication infrastructure. The objective is to select parameters strong enough to resist offline guessing while maintaining stable login experience and service availability. Benchmarks must measure **where the KDF actually executes**: standard password logins are verified on the server; on-device mobile KDFs only appear in specialized use cases such as unlocking a local vault or encrypting local data.

This lesson belongs to the **Benchmarking** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module teaches how to store and verify passwords securely against offline guessing attacks, distinguish one-way password hashing from reversible encryption, compare **Argon2id, bcrypt, scrypt, and PBKDF2**, apply unique salts, tune computational cost, upgrade hashes, and protect the login flow. Benchmarking bridges paper algorithm selection and an operationally viable production configuration.

> **Principle:** never weaken a password KDF just because an older phone runs slowly. For login, the client sends the password over TLS and the server verifies it using the policy-defined password KDF; mobile benchmarking evaluates UI, networking, and local KDF features if applicable. If a product genuinely requires deriving keys on mobile, that is a separate use case needing its own policy and benchmarks.

## 1. Why Benchmark Both Mobile and Server?

A system may comprise Android/iOS apps, an API gateway, an auth service, and a database. Users perceive the time from tapping Login until entering the app; operations teams must ensure servers handle many concurrent requests. These two perspectives are related yet distinct.

```mermaid
flowchart LR
    M["Mobile app"] -->|HTTPS password + request| G["API gateway"]
    G --> A["Authentication service"]
    A --> R["Read password record"]
    R --> K["Server-side KDF verify"]
    K --> S["MFA / session policy"]
    S -->|session/token| M
    M --> V["UI render / navigation"]
    subgraph Optional local use
      L["Local encrypted vault"] --> D["KDF derive key on device"]
      D --> E["Decrypt local data"]
    end
```

**Mobile benchmarking** typically examines:

- Does the app freeze while the user enters a password or opens a screen?
- Does a local KDF task prolong local vault unlock times excessively?
- Does peak RAM cause the OS to terminate the app?
- How do CPU, battery, temperature, and throttling change across repeated runs?
- Do low-end devices meet UX/SLO expectations?

**Server benchmarking** typically examines:

- How long does one verify/hash take on the actual instance/container?
- How do throughput and p95/p99 change as concurrency rises?
- Does Argon2id/scrypt exhaust RAM under many concurrent logins?
- How do CPU throttling, memory bandwidth, and DB/session dependencies affect performance?
- Can replicas scale while preserving cost efficiency and stability?

### Do Not Use One Number to Represent Both

Mobile phones differ from servers in CPU, RAM, thermal envelopes, and power management. Servers may have many cores and abundant RAM yet be constrained by cgroup/container limits or shared workloads. Mobile benchmark results cannot predict server throughput; conversely, server results do not prove an on-device KDF offers acceptable mobile UX.

## 2. Identify Where the Password KDF Runs

Before benchmarking, map out the credential flow and pinpoint where the KDF is invoked.

### Standard Login Flow

1. The user enters their password in the app;
2. The app transmits the password over TLS to the auth endpoint;
3. The server reads the password record containing scheme, salt, cost, and encoded hash;
4. The server executes the corresponding verifier;
5. The server evaluates account/MFA/risk/session policies;
6. The server issues a session/token per policy.

In this architecture, **the password KDF used for storage and verification runs on the server**. The app does not need to hash the password with Argon2id first and send that hash as a “protected password.”

### What Can KDF on Mobile Be Used For?

- Deriving an encryption key to unlock a password-encrypted local vault;
- Protecting offline data stored locally by the app;
- A specialized, formally reviewed authentication protocol (such as PAKE) where client and server cryptographic roles are explicitly specified;
- Benchmarking native KDF libraries on-device to pick parameters for local data protection.

These are distinct use cases from password verifiers stored in a database. When an app uses a KDF for a local vault, it must store the salt and required parameters alongside ciphertext/metadata, while ensuring policy changes can still unlock older data via a migration procedure.

### Do Not Invent a “Client-Side Password Hash” to Replace the Password

If the app sends `KDF(password, salt)` to the server and the server treats that value directly as the credential, the derived string becomes **password-equivalent**: anyone who steals it can replay the login if the protocol lacks proper challenge/PAKE guarantees. Hashing once on the client neither eliminates the need for server-side password hashing nor inherently prevents phishing, replay, or database compromise.

If you need authentication that avoids revealing the password to the server or resists certain replay attacks, adopt a standard, vetted protocol like PAKE within an appropriate architecture; never roll a custom protocol by chaining hashes, salts, or nonces.

## 3. Benchmark Questions to Answer

Before running measurements, write down explicit questions and decision criteria.

| Question | Where to Measure? | Required Output |
| --- | --- | --- |
| How long does local vault unlock take? | Android/iOS | p50/p95/p99, cold/warm |
| Does the app hit jank/ANR during key derivation? | Mobile UI/runtime | Frame delay, ANR, main-thread blocking |
| Does the lowest-spec device have enough RAM? | Mobile | Peak RSS, memory pressure, app termination |
| How long does server KDF verify take? | Auth service | Latency by scheme/profile |
| How many concurrent logins before p99 breaches SLO? | Server/container | Throughput, queue wait, CPU/RAM |
| Does the server OOM/throttle at peak traffic? | Container/cluster | RSS, cgroup memory, CPU throttling |
| Is the new KDF cost operationally viable? | Both server and migration flow | Capacity, rollout, legacy compatibility |
| Which KDF fits policy? | Security + performance | Threat model, cost, library support, SLO |

**Benchmarks do not decide security levels on their own.** Interpret results alongside the threat model, password population, security policy, and operational capacity.

## 4. Define the Workload and Test Environment

A reproducible benchmark must fully record:

- Algorithm, version, parameters, salt length, tag/digest length;
- Library, version, native backend, and compiler/runtime;
- Operating system, CPU model, core count/quota, RAM/VRAM;
- Device model, OS version, battery/thermal state;
- Container/cgroup limits, autoscaling, and node class;
- Input size/byte length, Unicode/text profile;
- Warm-up count, sample count, concurrency, and run duration;
- Database/cache/network dependencies if measuring end-to-end;
- Tool version, commit/config ID, and run date.

### Create Meaningfully Equivalent Fixtures

When comparing KDFs, use the same set of synthetic passwords, while ensuring each record has its own unique salt and is generated by the real library. Do not compare encoded hash outputs across algorithms or across two hashes with different salts.

Fixtures should include:

- Short and long synthetic passwords per policy;
- Accented Vietnamese Unicode in both composed and decomposed forms;
- Inputs near the byte limit of legacy bcrypt;
- New hashes plus some legacy hashes to measure migration/verify;
- Explicitly versioned cost profiles.

Never use production passwords, customer dumps, production peppers, or real tokens in benchmarks.

## 5. Metrics to Measure

### Latency

- **KDF duration:** time spent strictly inside the hash/verify function;
- **Queue wait:** time waiting for a slot/worker before KDF starts;
- **Authentication duration:** from auth service receiving the request to returning a response;
- **End-to-end login duration:** from user action until the app receives the result and renders the next screen.

Do not collapse these latencies into one number. If login is slow due to network/DB, speeding up the KDF will not fix the root cause.

### Resources and Experience

| Metric | Mobile | Server |
| --- | --- | --- |
| CPU time/utilization | CPU usage, task duration | Core utilization, throttling |
| RAM | Peak RSS, memory pressure, app kills | RSS, cgroup memory, OOM |
| Latency | Cold/warm, p50/p95/p99 | p50/p95/p99, queue wait |
| Concurrency | Concurrent local tasks, UI responsiveness | In-flight KDFs, throughput |
| Energy | Battery drain, energy impact | Instance power/cost if measurable |
| Thermals | Thermal state, throttling over iterations | CPU temperature/frequency if exposed by infra |
| Stability | Crashes, ANRs, jank, background suspension | Errors, timeouts, restarts, OOM |

### Percentiles Matter More Than Averages

Averages can hide a cohort of very slow devices or queueing bursts. Always inspect p50, p95, and p99; group mobile results by device/OS, and group server results by node class and concurrency.

## 6. Comparing Argon2id, bcrypt, scrypt, and PBKDF2

| KDF | Core Characteristic | Parameters to Benchmark | Mobile | Server |
| --- | --- | --- | --- | --- |
| **Argon2id** | Memory-hard, hybrid mode | Version, memory cost, time cost, parallelism | Measure RAM, thermals, and latency on low-end devices | Measure RAM/concurrency and memory bandwidth |
| **bcrypt** | CPU-hard, exponential cost | Prefix/variant, cost, salt, input behavior | Measure CPU/battery, check byte limits | Measure CPU throughput and p99 |
| **scrypt** | Memory-hard | N, r, p, dkLen, salt | Measure peak RAM and app memory pressure | Measure memory budget per worker |
| **PBKDF2-HMAC** | CPU-hard, iterated PRF | PRF, iterations, dkLen, salt | Measure CPU time/energy | Measure CPU saturation and throughput |

### Argon2id

Typically the preferred choice for new systems when a trustworthy library and runtime support exist. Memory cost increases RAM needed per candidate; time cost increases computation; parallelism controls processing lanes. On mobile, large memory costs can trigger memory pressure; on servers, many concurrent runs multiply total RAM.

### bcrypt

Widely used with a long-established encoded format. Higher cost increases CPU work. Benchmarks must verify library behavior on passwords longer than **72 bytes**, as many bcrypt implementations enforce this historical limit. Ensure the benchmark does not silently measure truncated strings unknowingly.

### scrypt

Memory-hard, often suitable for local key derivation or password storage under an appropriate policy. `N`/`r` govern memory/work and `p` governs parallelization. Enforce parameter bounds and max memory so arbitrary encoded records cannot force devices/servers to allocate beyond budget.

### PBKDF2

Broadly supported across platforms and standardized environments. Iterations scale CPU work; it is not memory-hard like Argon2id/scrypt. Benchmarks must record the PRF (e.g., HMAC-SHA-256), iteration count, and `dkLen`.

**Do not compare cost numbers directly across algorithms.** Argon2id `m=65536,t=3,p=1`, bcrypt `cost=12`, scrypt `N=32768,r=8,p=1`, and PBKDF2 `600000 iterations` are not equivalent levels. Compare via benchmarks in identical environments under the same threat model and policy-selected profiles.

## 7. Select Security Policy Before Optimizing Performance

Benchmarking should begin with a **security baseline**:

1. Select an accepted KDF for new systems;
2. Choose parameters based on current guidance and server benchmarks;
3. Use a unique random salt per hash via a CSPRNG;
4. Define the text encoding/normalization profile;
5. Decide whether a pepper is used and where it is managed;
6. Define an allowlist for legacy verification;
7. Define parameter ceilings to prevent DoS from malformed records;
8. Define version/policy IDs and upgrade paths.

### Security Baseline Is Not “Lowest Latency”

If a profile runs faster due to lower memory/time cost, that does not automatically make it better. Select parameters meeting the threat model and operational capacity; then adjust concurrency, worker pools, queues, autoscaling, and hardware to serve the load.

### Every Hash Creation Path Must Use the Approved Policy

Signup, password change, reset, admin reset, and rehash must all use the current creation policy. Verifiers still need to support legacy records per the allowlist. Never let a mobile app or an outdated node choose a lower cost on its own.

## 8. Benchmarking on Android

Android devices vary widely in SoC, cores, RAM, OS, thermal design, and native libraries. You cannot test a single flagship and extrapolate to all devices.

### Device Matrix Selection

| Group | Objective |
| --- | --- |
| Still-supported low-end/legacy devices | Catch memory pressure, slow CPUs, app kills |
| Popular mid-range devices | Represent majority user experience |
| Android flagships | Evaluate high-end devices and upper bounds |
| Low-RAM devices | Validate local memory-hard KDFs |
| Different SoC architectures | Validate native implementations/ABIs |
| Lowest and latest supported OS versions | Catch runtime/API differences |

Record model, SoC, ABI, Android version, RAM, app build, battery state, and thermal state. Never simply write “Android phone.”

### Android Measurement Tools

- **AndroidX Benchmark** suits microbenchmarking small code/library segments; keep fixtures and run conditions stable.
- **Jetpack Macrobenchmark** suits measuring user-facing app journeys, such as unlocking a vault or traversing a login screen.
- **Android Studio Profiler** helps inspect CPU, memory allocations, and thread activity.
- **Perfetto/system trace** helps analyze scheduling, frame timelines, CPU frequencies, and blocking segments.
- Device/OS power/energy profilers can assist energy measurement; document model/OS and measurement limitations.

Do not mix microbenchmark results with Macrobenchmark results—they measure different layers. Always record tool versions and build variants.

### Execution Conditions

- Close unrelated background workloads or record the baseline clearly;
- Ensure sufficient battery and avoid benchmarking while hot from charging if measuring thermals;
- Hold brightness/network/app state steady for end-to-end tests;
- Run cold starts and warm runs separately;
- Allow cooldown intervals so the device returns to thermal baseline;
- Repeat across different battery/thermal states if the product involves sustained usage;
- Avoid benchmarking under heavy debug/profiler attachment unless profiling is the specific goal.

### Measuring UI Properly

KDFs must never run on the main/UI thread. Measure separately:

- KDF duration on a worker/background dispatcher;
- UI responsiveness duration;
- Frame jank/ANRs;
- Network wait duration;
- Total user-perceived duration.

A 300 ms KDF running in the background with a progress/loading state can deliver better UX than a 150 ms KDF blocking the UI thread and freezing the screen.

### Kotlin Pseudocode: Running Local KDF Off the Main Thread

```kotlin
// PSEUDOCODE: replace LocalKeyDeriver with a vetted library.
class VaultKeyRepository(
    private val deriver: LocalKeyDeriver,
    private val dispatcher: CoroutineDispatcher
) {
    suspend fun deriveVaultKey(
        password: CharArray,
        salt: ByteArray,
        profile: KdfProfile
    ): ByteArray = withContext(dispatcher) {
        try {
            deriver.derive(
                password = password,
                salt = salt,
                profile = profile
            )
        } finally {
            password.fill('\u0000')
        }
    }
}
```

This is illustrative pseudocode; `LocalKeyDeriver`, `KdfProfile`, and the dispatcher must use vetted implementations. Best-effort buffer clearing does not guarantee every password copy in a managed runtime is erased. Never log passwords/salts/keys or emit them in crash reports. For normal login, the app sends the password over TLS for server verification; do not derive and send the derived output in place of the password.

## 9. Benchmarking on iOS

iPhone/iPad devices have fewer hardware variants than Android, yet still differ by chip, RAM, OS version, thermal state, and power mode.

### Device Matrix

- Oldest still-supported device;
- Common mainstream device;
- Latest-chip device;
- Both iPhone and iPad if both support local vaults;
- Lowest and latest supported iOS versions;
- Low Power Mode enabled/disabled if relevant to the use case.

### Measurement Conditions

- Use Release/TestFlight-like builds; avoid treating Debug numbers as production benchmarks;
- Use an appropriate monotonic clock to measure durations;
- Offload heavy work from the main actor;
- Measure cold/warm runs, peak memory, and thermal behavior;
- Test app backgrounding/foregrounding mid-derivation;
- Measure energy with Instruments/MetricKit where appropriate;
- Repeat enough samples and record device/OS/build.

### iOS Measurement Tools

- **XCTest performance metrics** can measure controlled benchmark segments in a test target;
- **Instruments** helps inspect Time Profiler, Allocations, VM Tracker, Energy Log, and thread behavior;
- **MetricKit** provides aggregated performance/diagnostic telemetry from real devices subject to platform conditions;
- Use production-like builds and document device, OS, power mode, and collection setup.

Do not treat an Instruments run on a simulator as representative of real hardware; simulators are handy for logic checks, whereas performance/thermals require target hardware.

### Swift Pseudocode: Isolating Work from UI

```swift
// PSEUDOCODE: LocalKdfEngine is an adapter to an approved KDF library.
actor VaultKeyService {
    private let engine: LocalKdfEngine

    init(engine: LocalKdfEngine) {
        self.engine = engine
    }

    func deriveKey(
        password: Data,
        salt: Data,
        profile: KdfProfile
    ) throws -> Data {
        try engine.derive(
            password: password,
            salt: salt,
            profile: profile
        )
    }
}
```

This snippet illustrates actor boundaries, not an Apple KDF API. Use an appropriate library, avoid retaining passwords/keys longer than necessary, and verify app-suspension semantics. Never run synchronous KDF operations directly on the main thread.

## 10. Mobile Benchmarking for Local Vaults and Offline Data

If an app uses a password to unlock a local vault, the KDF derives an encryption key; benchmarking here is part of the **key derivation policy**. Measure the entire flow:

1. Read salt and KDF profile from metadata;
2. Validate the profile before allocating;
3. Derive the key;
4. Use the key to decrypt a representative data sample;
5. Verify the authentication tag/integrity;
6. Measure total duration and peak memory;
7. Handle wrong passwords and clean up keys/buffers best-effort.

Do not measure only the KDF call while ignoring file I/O, decryption, and integrity checks. Local vaults face offline attacks if an adversary extracts ciphertext, salt, and metadata; login API rate limits do not protect local vaults.

### Cold and Warm Benchmarks

- **Cold:** app freshly launched or key absent from memory/cache.
- **Warm:** library loaded, runtime warmed, device not thermally throttled.
- **Repeated unlock:** locking/unlocking multiple times mimicking user behavior.
- **Long idle/resume:** app returning from background after an extended pause.
- **Low-memory:** device near memory pressure thresholds.

Do not cache derived keys for long durations just to make warm benchmarks look faster if production policy mandates clearing keys upon lock or session expiry. Measure according to the real security lifecycle.

### Choosing Local KDF Parameters

For local vaults, device-capacity-tiered profiles may be needed, provided every profile meets the approved security baseline. If a device is too weak to run the minimum safe profile, consider:

- Raising minimum supported device/OS requirements;
- Moving sensitive processing to a server-side vault under a vetted architecture;
- Adopting a more suitable local data protection mechanism;
- Clearly stating limits rather than silently dropping cost below baseline.

When storing profile metadata inside the vault, keep sufficient details to re-derive the key; validate metadata integrity and enforce cost bounds prior to execution so tampered ciphertext cannot force the app to allocate excessive RAM/CPU.

## 11. Server Benchmarking: Realistic Environments

Server benchmarks must run on configurations as close to production as possible:

- Identical CPU family/instance class;
- Identical container/cgroup CPU and memory limits;
- Identical OS, kernel, runtime, and native libraries;
- Identical Argon2id/bcrypt/scrypt/PBKDF2 profiles;
- Identical DB/cache/session dependencies or clearly documented mocks;
- Identical TLS/reverse proxy when measuring end-to-end;
- Identical worker pool, queue, and rate limiter;
- Identical autoscaling/replica policies when testing clusters.

### Measure Each Layer Separately

| Layer | Measurement | Objective |
| --- | --- | --- |
| KDF library | Single hash/verify | Pure computational cost |
| Auth service | Requests through handler and KDF | Admission, workers, serialization |
| Database | Read password record | Query/index/cache behavior |
| Session layer | Create/check session | Post-verify latency |
| End-to-end API | HTTPS request to response | Overall server experience |
| Cluster | Multiple replicas and peak traffic | Capacity, scaling, failure behavior |

### Container Limits Matter More Than Host Specs

A host node may have 32 cores while the container is capped at a 2-CPU quota; host-level benchmarks can appear many times more optimistic than production. Record cgroup CPU quotas, memory limits, throttling, and node contention. For memory-hard KDFs, track process/container RSS/peak memory and in-flight task counts.

## 12. Measure Hash Creation and Verify Separately

Both operations may share the same algorithm/cost yet differ in application workload:

- **Hash creation:** signup, password change, reset, rehash; generates a fresh salt and encoded record.
- **Verify:** login; uses salt/parameters from the stored record to check the candidate.

Benchmark both. One login may incur an extra hash creation if rehashing after a successful verify; total work can approach two KDF computations.

### Fixture Creation

- Create synthetic passwords with proper encoding;
- Generate unique random salts via CSPRNG;
- Call the library's hash API;
- Store encoded record and policy ID;
- Test both valid verify and invalid verify;
- Never reuse production salts or production secrets.

### Verify Does Not Generate a New Salt

During verify, the library must use the salt and cost stored in the record. Never call the hash-creation function with a new salt and compare encoded strings, because a new salt changes the output even when the password is correct.

### Measure Both Mismatch and Success

Valid and invalid verifications can differ in timing depending on API/format/implementation. Measure both to observe behavior, though a single timing benchmark never proves constant-time execution. Tag/digest comparisons must use the library's safe comparison; never replace a verifier check with a plain string comparison.

## 13. Python Example: Benchmarking Argon2id on Server

The snippet below uses `argon2-cffi` with a synthetic password. It measures hash creation and verification separately using a monotonic clock and reports percentiles. Run this example in an approved benchmark environment; never use real passwords or production data.

```python
from statistics import median
from time import perf_counter
from argon2 import PasswordHasher, Type


hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

password = "Synthetic-Lab-Password-Only-2030!"

# Warm-up to isolate library/runtime initialization cost.
for _ in range(3):
    hasher.hash(password)

hash_times = []
verify_times = []
for _ in range(100):
    start = perf_counter()
    encoded = hasher.hash(password)
    hash_times.append(perf_counter() - start)

    start = perf_counter()
    hasher.verify(encoded, password)
    verify_times.append(perf_counter() - start)


def percentile(values, fraction):
    ordered = sorted(values)
    index = round((len(ordered) - 1) * fraction)
    return ordered[index] * 1000


print({
    "samples": len(hash_times),
    "hash_p50_ms": round(median(hash_times) * 1000, 2),
    "hash_p95_ms": round(percentile(hash_times, 0.95), 2),
    "verify_p50_ms": round(median(verify_times) * 1000, 2),
    "verify_p95_ms": round(percentile(verify_times, 0.95), 2),
})
```

This example is a sequential single-op benchmark; it does **not** measure concurrency, queues, CPU throttling, peak RSS, or stable p99. To evaluate server capacity, run dedicated load tests inside containers with production-like limits and collect process/container-level resource metrics. Never print encoded hashes or passwords to logs.

## 14. Benchmarking Other KDFs

When benchmarking bcrypt, scrypt, and PBKDF2, use their official library APIs. Do not hand-roll algorithm implementations in benchmarks, lest you measure something different from production.

| KDF | Example API/Metadata to Record | Measurements |
| --- | --- | --- |
| Argon2id | PHC string, `m/t/p`, version | Hash, verify, peak memory |
| bcrypt | Encoded string, variant, cost | Hash, verify, input byte behavior |
| scrypt | `N/r/p/dkLen`, salt | Derive time, max memory, peak RSS |
| PBKDF2 | PRF, iterations, `dkLen`, salt | Derive time, CPU usage |

### Standardizing Measurements

- Use the same password fixtures and text profile;
- Use a unique salt per record;
- Use policy-selected parameters per KDF;
- Run consistent warm-ups;
- Measure hash creation and verification separately;
- Record library/native backend versions;
- Never compare cost numbers directly across algorithms;
- Run identical concurrency profiles when comparing server capacity.

### bcrypt 72-Byte Note

Many bcrypt implementations cap input at 72 bytes. Benchmarks must record byte length (not just character count), library version, and truncate/reject behavior. For legacy records with unclear semantics, do not silently rehash long candidates to a new KDF; handle them per migration policy.

## 15. Server Concurrency and RAM Budgets

A 64 MiB Argon2id memory cost does not mean the auth service only needs 64 MiB of RAM. Under concurrent requests, primary memory scales with concurrency, alongside runtime, allocator, HTTP buffers, DB pools, and other tasks.

Rough estimate:

\[
M_{\text{KDF,total}} \approx C \times M_{\text{per KDF}}
\]

Example with 6 concurrent ops at 64 MiB memory cost:

\[
6 \times 64\ \mathrm{MiB} = 384\ \mathrm{MiB}
\]

This is not yet predicted peak RSS; add overhead and measure empirically.

### Bound Concurrency by Multiple Limits

```text
C_KDF <= min(
    C_RAM,
    C_CPU,
    C_worker_pool,
    C_SLO
)
```

- `C_RAM`: limit based on available RAM after reserving headroom;
- `C_CPU`: concurrency matching CPU quota and parallelism;
- `C_worker_pool`: actual worker/executor slots;
- `C_SLO`: concurrency at which p95/p99 still satisfy service targets.

Do not size workers solely by core count or solely by RAM. With Argon2id/scrypt, RAM and memory bandwidth may constrain concurrency before CPU; with bcrypt/PBKDF2, CPU may saturate first.

### Queues Must Be Bounded

When workers are busy, queues must not grow unboundedly. Measure:

- In-flight KDFs;
- Queue depth;
- Queue wait p50/p95/p99;
- Rejections/timeouts;
- Request deadlines and cancellations;
- Peak CPU/RAM when the queue is full.

If arrival rate exceeds service rate for an extended stretch, queues grow and latency deteriorates steadily. Rejecting early with 429/503 per the API contract is better than accepting requests that cannot finish within deadline.

### Verify and Rehash Share the Same Budget

A successful login on a legacy record may run:

1. Verify password using the legacy KDF;
2. Create a new hash using the current KDF;
3. CAS-update the password record.

Load benchmarks must therefore include realistic rehash ratios. Background migrations/batch rehashes should have a separate quota and pause when interactive logins near the SLO. Never store plaintext passwords to rehash later.

## 16. Benchmarking Servers Under Mixed Load

KDF-only benchmarks are insufficient for sizing capacity. The auth service also handles DB lookups, rate limiters, TLS, MFA, session writes, auditing, and response serialization.

### Recommended Load Scenarios

| Scenario | Description | What to Observe |
| --- | --- | --- |
| Baseline | One login at a time | Pure cost and cold/warm behavior |
| Normal load | Arrival rate near typical daily load | p50/p95, throughput |
| Peak load | Projected peak traffic | p95/p99, RAM, CPU |
| Burst | Sharp short-duration traffic spike | Queueing, rejections, recovery |
| Invalid password | Mostly verify mismatches | KDF capacity and rate limits |
| Legacy cohort | Fraction of records using legacy costs | Mixed-profile latency |
| Rehash load | Fraction of logins requiring new hashes | Verify + create cost |
| Multi-tenant | Multiple tenants with varying traffic profiles | Fairness/starvation |
| Dependency degradation | Slow or unavailable DB/cache/KMS | Timeouts and fail-closed behavior |
| Rolling deployment | New and old pods coexisting | Peak slots and resource headroom |

### Measure Load by Both Concurrency and Arrival Rate

Two complementary test styles:

- **Closed-loop/concurrency test:** keeps concurrent clients fixed, measuring throughput and latency.
- **Open-loop/arrival-rate test:** sends requests at a target rate independent of response times, exposing queueing when the service falls behind.

Using closed-loop alone can hide overload because slowed clients reduce their request rate. Login services should run both styles and clearly document the test harness.

### Monitor Tail Latency

A service averaging 250 ms with a 4-second p99 can make many users think login froze and retry. Set p95/p99 thresholds per product SLO; measure queue wait, KDF duration, and dependency times separately to identify root causes.

## 17. Thermal Throttling, Battery, and Energy on Mobile

Phones can run fast initially and slow down after repeated KDF runs due to thermal throttling. This is easily missed if you only run once and record the number.

### Thermal Test

1. Record initial temperature/thermal state;
2. Run one KDF operation and record duration;
3. Repeat following a realistic user pattern;
4. Record per-run duration, CPU frequency/utilization, and thermal state if exposed by the platform;
5. Let the device cool back down;
6. Repeat to assess variance;
7. Run the same test under varying battery/Low Power Mode states if relevant.

Never intentionally overheat devices beyond safe limits. Abort tests if the OS warns or the device behaves abnormally.

### Battery/Energy

Measure energy impact with platform tooling where available. Do not infer battery drain from CPU time alone; energy also depends on SoC, memory accesses, display, networking, and background activity. For local vaults, measure a single unlock and a simulated daily lock/unlock pattern.

### Never Benchmark Debug Builds and Extrapolate to Production

Instrumentation, logging, and debuggers alter execution times. Use release-like builds, attach profilers only when explicitly analyzing bottlenecks, and document tooling overhead.

### Memory Pressure and App Lifecycle

For local Argon2id/scrypt, measure peak RSS and behavior when:

- The app is in the foreground;
- The app transitions to the background mid-derivation;
- Significant local data is open;
- The OS dispatches a memory warning;
- The device approaches low-RAM thresholds;
- The user cancels the operation.

Never release a memory slot before the native KDF has genuinely stopped. If cancellation cannot abort the library call, keep accounting active until the job finishes.

## 18. Separate KDF Latency from Network and UI Latency

End-to-end login time can be approximated as:

\[
T_{\text{login}} =
T_{\text{UI}} + T_{\text{network}} + T_{\text{gateway}}
+ T_{\text{DB}} + T_{\text{KDF}} + T_{\text{MFA/session}}
\]

Steps may overlap or run concurrently depending on architecture; this expression aids root-cause decomposition rather than acting as an exact formula for every flow.

### Three Separate Measurements

**KDF microbenchmark:** calls the library directly with fixtures, no network/DB.

**Server authentication benchmark:** requests hitting the auth service with DB/cache/session dependencies.

**Mobile end-to-end benchmark:** real app interactions over real networks or a controlled network lab, measured until UI completion.

### Network Condition Matrix

| Condition | Objective |
| --- | --- |
| Stable Wi-Fi, low latency | Baseline |
| Variable 4G/5G latency | Typical mobile networks |
| High RTT / light packet loss | Verify timeouts/retries |
| Wi-Fi to cellular handoff | Verify request lifecycle |
| Offline or server timeout | Confirm app never falls back to client-side password hashing |

Never add network delay into KDF benchmark figures. If login is slow due to networking, lowering KDF cost will not fix UX; if the server KDF is too slow, optimizing the UI will not fix capacity.

### Correlation IDs and Traces

Use trace IDs to link mobile requests with gateway/auth spans. Never record passwords, tokens, or encoded hashes in traces. Spans should separate `db_read`, `kdf_verify`, `rehash`, `mfa`, `session_issue`, and `network_wait` for analysis.

## 19. Choosing KDF Parameters from Benchmark Results

Select policy under two simultaneous constraints:

1. **Security floor:** parameters satisfy the threat model and approved security guidance;
2. **Operational ceiling:** server still meets SLO, retains RAM/CPU headroom, and handles peaks/bursts.

If these constraints conflict, seek capacity/architectural solutions before considering security policy changes. You can scale auth workers, isolate KDF pools, optimize databases, throttle background rehashing, or tune queues.

### Example Decision Table

| Benchmark Outcome | Decision to Consider |
| --- | --- |
| Good p95, ample RAM headroom, p99 meets SLO | Keep profile and proceed to peak testing |
| Good p50, p99 spikes at high concurrency | Cap concurrency/queue, add capacity, or tune worker allocation |
| Argon2id memory triggers pod OOM | Recalculate slots/pod and memory limits; do not unilaterally lower cost |
| Mobile local vault too slow on low-end devices | Revisit use case, UX, support floor, and local data architecture |
| Network dominates end-to-end time | Optimize network/request flow, do not weaken KDF |
| Rehashing spikes login peak | Defer opportunistic rehashes or cap background quota |
| A legacy scheme is too fast | Prioritize migration/reset; do not retain as current creation policy |

### Never Choose Server Cost Based on Weak Mobile Devices

If the login KDF executes on the server, phone performance is not a direct constraint on server cost. Mobile still needs good UX, but client work is primarily TLS, networking, and UI. **Do not lower server-side cost because of an older Android phone** unless the architecture genuinely runs an on-device KDF for a separate use case.

## 20. Migration and Compatibility When Upgrading Policies

Benchmarks help define the current creation profile and confirm verification capability for legacy records. Each record should carry sufficient scheme/version/parameters or encoded format so the verifier knows how to handle it.

### Upgrade Procedure

1. Select the new policy based on security baseline and benchmarks;
2. Deploy verifiers understanding both current and allowlisted legacy profiles;
3. Hash new signups/changes/resets using the new policy;
4. After successful login, check whether rehashing is needed;
5. If capacity permits, generate a new hash with a unique CSPRNG salt;
6. CAS-update keyed on the previous password record version/hash;
7. On conflict with a concurrent reset/change, discard the new output;
8. Track the remaining fraction of legacy records;
9. Set a deadline and recovery plan for cohorts that can no longer verify.

### Mobile Local Vault Migration

For local vaults, you cannot rehash a lost or absent password. You can derive a new key upon successful user unlock and re-encrypt data/key wrapping under the new policy. Design for crash safety:

- Retain old data until the new ciphertext is verified;
- Write new version/metadata atomically or with a journal;
- Do not delete old keys before confirming new data opens cleanly;
- If the app is killed mid-migration, support resume or rollback;
- Never write plaintext vault contents/passwords to logs or persistent caches.

### Never Store Plaintext for Migration

Benchmarking or migration is never a justification for storing user passwords to rehash later. Server-side rehashing runs only immediately after a candidate password is verified; local vaults derive/re-encrypt only when the user supplies the secret to unlock the vault.

## 21. Common Benchmarking Mistakes

**Measuring once on a flagship.** Fails to reflect older devices, thermal throttling, or Android fragmentation.

**Using Debug builds.** Debuggers and instrumentation alter latency/CPU; production-like builds must be measured separately.

**Measuring only averages.** p95/p99 can be poor despite a good average.

**Measuring end-to-end and blaming KDF for all of it.** Network, DB, queues, and UI may dominate total time.

**Running Argon2id on the UI thread.** Can freeze the app even when total duration is moderate.

**Omitting peak RAM.** Memory-hard KDFs can OOM under concurrent execution.

**Comparing cost numbers across KDFs.** Parameters do not share units.

**Comparing server host specs to production containers.** Different CPU quotas/memory limits skew results.

**Benchmarking only valid verifications.** Must also test mismatch verification, hash creation, rehashing, and mixed legacy profiles.

**Omitting rehashing from login capacity.** One login may run both verify and hash creation.

**Lowering cost to improve UX.** If KDF runs server-side, mobile benchmarks are no reason to cut cost; for local vaults, preserve the security floor and revisit architecture if devices cannot cope.

**Hashing passwords on the client and sending the output as a credential.** Output becomes password-equivalent and replayable.

**Ignoring Unicode/byte length.** Two runtimes can derive different outputs under inconsistent text profiles.

**Benchmarking with production data.** Risks exposing credentials and creating extra sensitive copies.

## 22. Practical Scenario: Android Is Slow While Server Has Ample Headroom

**Hypothetical scenario:** a product includes Android/iOS apps, a login API, and a local encrypted vault. Password logins verify via Argon2id on the auth server. The local vault also uses Argon2id to derive an encryption key from a passphrase. Several older Android phones unlock the vault very slowly; the product team proposes lowering cost system-wide.

### Hypothetical Benchmark Results

| Path | p50 | p95 | Peak Resource | Notes |
| --- | ---: | ---: | --- | --- |
| Old Android, local vault KDF | 1.8 s | 3.4 s | RAM near app limit | Thermal/memory pressure |
| Mid-range Android, local vault KDF | 0.8 s | 1.2 s | Stable | Acceptable UX |
| Recent iPhone, local vault KDF | 0.5 s | 0.8 s | Stable | Minimal throttling |
| Server auth KDF, single request | 0.22 s | 0.28 s | Large RAM headroom | Meets baseline |
| Server auth KDF, peak concurrency | 0.35 s | 0.62 s | High CPU, no OOM | Worker tuning room left |

**These numbers are entirely hypothetical**, illustrating analysis only.

### Diagnosis

1. Login KDF runs on the server, not on Android;
2. Local vault timing is a separate measurement;
3. The server still satisfies the security baseline and SLO;
4. Cutting cost globally weakens password verifiers without addressing the local vault root cause;
5. Local vault profiles, device support floors, and UX must be evaluated independently.

### Remediation

**Step 1:** keep the server password KDF at current policy, tuning workers/concurrency if capacity needs arise.

**Step 2:** inspect local vault memory cost, background execution, and peak RSS on older Android devices.

**Step 3:** define the lowest supported device tier and security floor for local data; never drop below the approved baseline.

**Step 4:** refine UX (loading/progress indicators, deriving only when the user opens the vault), cut redundant surrounding work, and keep off the main thread.

**Step 5:** if devices cannot meet the security floor, revisit device support or local vault architecture; never silently lower cost.

**Step 6:** retest cold/warm runs, thermals, low-memory, crash recovery, and migration.

### Discussion Questions

1. Why does a slow Android local vault not prove server password KDF cost must drop?
2. Which measurements must be isolated from end-to-end login?
3. Why must older Android devices and thermal states be benchmarked?
4. If a local vault cannot meet the security floor on older devices, what architectural options exist?
5. When can server-side rehashing substantially raise login capacity demands?
6. Which metrics prove the server still has headroom?

## 23. Benchmark Reports and Retesting

A decision-ready report should contain:

### Executive Summary

- Benchmark objectives and questions;
- Mobile/server scope and where KDFs execute;
- Conclusions on security baseline and SLO compliance;
- Key findings, risks, and proposed decisions.

### Environment

- Mobile device matrix, OS, build, battery/thermals;
- Server instance/node/container, CPU quota, RAM limit;
- Library/native backend/runtime versions;
- Network conditions, DB/cache/session dependencies;
- KDF profiles, cost, salt/tag length, text profile.

### Methodology

- Synthetic fixtures and generation method;
- Cold/warm/warm-up and sample counts;
- Concurrency/arrival rate/queue configuration;
- Hash creation/verify/rehash mix;
- Network/thermal/load scenarios;
- Tool versions and run dates.

### Results

- p50/p95/p99 for KDF, auth service, and end-to-end;
- Throughput and in-flight KDFs;
- CPU/RAM/peak RSS/CPU throttling;
- Mobile energy/thermal/memory pressure;
- Queue wait, timeouts, rejections, OOM/crashes/ANRs;
- Breakdown by device class and server node class.

### Decisions and Follow-Up

- Whether the security baseline is met;
- Whether SLO/capacity is met;
- Worker/queue/autoscaling adjustments;
- Legacy migration and rollout;
- Owner, due date, rollback, and retest criteria.

### Retesting After Changes

1. Keep a consistent fixture subset and environment for comparison;
2. Assign a new profile/version for cost or library changes;
3. Re-run the mobile device matrix and server load matrix;
4. Compare p95/p99, RAM, CPU, thermals, and energy;
5. Verify cross-version verification/migration;
6. Confirm no fallback to fast hashes or client-side pre-hashing;
7. Document hardware/OS differences if the exact environment cannot be held constant.

Never report merely “20% faster”; specify whether gains came from the algorithm, cost, hardware, queueing, or network.

## 24. Checklist and Self-Assessment Questions

### Mobile and Server Benchmark Checklist

- [ ] Confirmed whether password login KDF runs server-side or has a distinct local KDF use case?
- [ ] Not hashing passwords on mobile and sending output as a credential instead of a standard auth protocol?
- [ ] Security baseline established prior to latency optimization?
- [ ] Benchmarked Argon2id, bcrypt, scrypt, and PBKDF2 under versioned profiles and libraries?
- [ ] Not comparing cost numbers across KDFs as identical units?
- [ ] Synthetic fixtures, unique CSPRNG salts, and zero production passwords/peppers used?
- [ ] Mobile device matrix includes low-end, mainstream, flagship devices, and OS versions?
- [ ] Measured cold/warm, thermal throttling, battery/energy, and memory pressure?
- [ ] Local KDF runs off the UI/main thread with cancellation/lifecycle policies?
- [ ] Server benchmarked on production-like containers/cgroups?
- [ ] Measured hash creation, match/mismatch verify, and rehash?
- [ ] Concurrency sized by RAM, CPU, parallelism, and SLO?
- [ ] Bounded queues, pre-KDF admission control, and overload backpressure in place?
- [ ] Tested open-loop and closed-loop loads across normal/peak/burst/mixed legacy?
- [ ] Separated KDF duration, queue wait, DB, network, MFA/session, and end-to-end?
- [ ] Recorded p50/p95/p99, throughput, CPU/RAM/peak RSS, throttling, OOM/ANRs?
- [ ] Checked Unicode, byte length, and legacy 72-byte bcrypt behavior?
- [ ] Cost metadata validated prior to KDF; no fallback to fast hashes?
- [ ] Rehash/batch migration uses quotas and CAS, never stores plaintext?
- [ ] Rollout/autoscaling accounts for peak replicas and rolling deployments?
- [ ] Report documents full device/server/library/profile/environment details and limitations?
- [ ] Retests preserve equivalent fixtures/environment and confirm security baseline remains intact?

### Self-Check Questions

1. Why do mobile and server benchmarks require different criteria sets?
2. In standard login, where should the password KDF run and why?
3. What use cases exist for mobile KDFs besides account password verifiers?
4. Why can client-side pre-hashing become password-equivalent?
5. How does KDF duration differ from end-to-end login duration?
6. Why are p95/p99 more important than averages for UX and server SLOs?
7. How does Argon2id memory cost affect mobile and server RAM?
8. How should bcrypt’s 72-byte behavior be benchmarked by byte length?
9. Why should Argon2id `m/t/p` not be compared directly to bcrypt cost or PBKDF2 iterations?
10. How does thermal throttling alter mobile benchmark results?
11. Why must a mobile device matrix include low-spec hardware?
12. How do CPU quotas/cgroups make server benchmarks differ from host specs?
13. Why must hash creation, verify, and rehash be measured separately?
14. How many KDF operations can a single login execute during rehash?
15. What happens with an unbounded queue even if in-flight KDFs are capped?
16. What does an open-loop load test reveal that closed-loop may hide?
17. If an Android local vault is slow while the server has headroom, what should be adjusted?
18. When should local vault architecture be reconsidered instead of lowering cost?
19. What data must be recorded in reports to reproduce benchmarks?
20. How do you prove a new policy still satisfies both the security baseline and operational SLOs?

**Remember:** Mobile and server benchmarking helps select a password KDF configuration that is operationally viable while satisfying security goals. **Standard login password hashing runs on the server**; mobile benchmarking focuses on UI, networking, and local KDFs such as local vaults when the product includes that use case. Measure each layer properly, use synthetic fixtures, document device/server/library profiles, and compare p50/p95/p99, CPU/RAM/energy/thermals, and concurrency. Choose cost from the security baseline, then tune workers, queues, capacity, and UX; never cut server cost just because a phone is slow, never use client-side pre-hashes as credentials, and never overlook migration/legacy compatibility.
