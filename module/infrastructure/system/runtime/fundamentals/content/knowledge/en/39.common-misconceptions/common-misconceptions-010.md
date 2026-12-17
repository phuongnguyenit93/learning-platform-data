# Behavior Observed in One Run Is Not a Guarantee Across All Environments

## 1. What Does One Successful Run Prove?

Suppose a program runs successfully ten times on a developer workstation. That proves the program succeeded in ten trials under those specific inputs, states, software versions, configurations, resources, and environmental conditions. It does not prove the next run will yield the same result, nor does it prove the program will behave identically on another machine, under different load, or after a system update.

**Observed behavior** is what actually occurred in one run or a set of runs. A **guarantee** is what a contract, specification, protocol, API, or policy promises within stated boundaries and conditions.

The two concepts are related yet not identical. A detail may repeat many times simply because the current implementation happens to behave that way. If the contract does not guarantee that detail, a different version, scheduler, filesystem, or timing can change it without violating the contract.

This lesson belongs to the **Common Misconceptions** chapter of the **RUNTIME_FUNDAMENTALS** module, exploring the runtime of programs and software in general, independent of any single programming language. The focus is distinguishing observation from commitment, recognizing variables that influence runtimes, and designing tests around invariants rather than accidental outcomes.

| Term | Meaning |
|---|---|
| **Observed behavior** | Actual behavior recorded during a specific run |
| **Guarantee** | Commitment defined in a contract/specification |
| **Contract** | Rules governing inputs, outputs, state, and conditions a component must obey |
| **Invariant** | Condition that must always hold within a defined scope |
| **Implementation detail** | Internal detail free to change if the contract makes no promise |
| **Nondeterminism** | Outcomes or ordering that can vary with timing, scheduling, or state |
| **Environment** | OS, runtime, hardware, configuration, dependencies, permissions, and resources at run time |
| **Reproducibility** | Ability to recreate results under a defined set of conditions and inputs |
| **Flaky test** | Test that alternates between pass and fail even when code/inputs appear unchanged |
| **Compatibility** | Degree to which a component continues operating correctly across versions or environments |

## 2. Observation, Empirical Regularity, and Guarantee Are Three Different Levels

When observing a behavior, ask which level of evidence supports the conclusion:

1. **Single observation:** it happened in one run.
2. **Empirical regularity:** the behavior repeated across observed trials and conditions.
3. **Contractual guarantee:** the behavior is promised by documentation/specification under defined conditions.

For example, a directory is always listed alphabetically by name on the current machine. That may be a regularity of the current filesystem or tool, yet if the API does not promise sorted order, the program must not depend on it.

### 2.1. Many Repetitions Do Not Turn Behavior into a Contract

A race condition may stay hidden across thousands of runs because current timing rarely produces the hazardous interleaving. Not observing a bug does not prove the bug does not exist.

### 2.2. A Single Failure Does Not Automatically Identify Root Cause

A request timeout could stem from networking, scheduler delay, queueing, a dependency, or configuration. Observing a timeout proves an outcome, not its underlying cause.

### 2.3. Test Samples Represent Only the Tested Scope

Testing on one OS, one CPU type, one input set, and one load level provides evidence only within that scope. To broaden conclusions, identify which variables can matter and test important combinations.

## 3. Locate the Contract Before Inferring Guarantees

A runtime or software system can be governed by multiple layers of contracts:

- Specifications or protocols a component must follow.
- OS or runtime service API contracts.
- Library and dependency contracts.
- Schema/configuration contracts.
- Deployment policies and resource limits.
- Application-level invariants.

### 3.1. Read the Exact Scope of Guarantees

A contract may guarantee ordering within a single queue while not guaranteeing ordering across two queues. An API may guarantee returning once data is accepted into a buffer while not guaranteeing durability on storage hardware. A service may guarantee responses upon transaction commit while not guaranteeing clients always receive the response if the connection drops.

### 3.2. Conditions and Exceptions Are Also Part of the Contract

Guarantees may hold only when:

- Inputs are valid.
- Resource limits are not exceeded.
- Dependencies remain available.
- Callers hold required permissions.
- Protocol versions are compatible.
- Operations are not cancelled or timed out.
- Durability/consistency assumptions are satisfied.

Do not quote one sentence from documentation while omitting its qualifying conditions.

### 3.3. Contracts Differ from Implementations

An implementation may use locks, caches, thread pools, polling, or a specific algorithm. Unless the contract mandates that detail, callers should treat it as internal. Implementation changes can preserve the same contract.

## 4. Layers of Guarantees in a Runtime

When evaluating a behavior, classify it by layer:

| Layer | Question | Example |
|---|---|---|
| Application contract | What does the app promise callers? | An operation returns a defined result or error |
| Runtime/API contract | What do the runtime/OS promise? | Semantics of timer, file, socket, or synchronization APIs |
| Protocol contract | What do both communicating ends agree on? | Ordering, acknowledgment, retry semantics |
| Environment policy | What does the platform constrain? | CPU quotas, memory limits, filesystem permissions |
| Implementation behavior | How does the current version execute? | Picking workers using a specific heuristic |
| Accidental observation | What happened by chance in this run? | Thread A always prints logs before Thread B on a dev machine |

Not every layer carries the same level of commitment. Identify the authoritative source and applicable version.

## 5. Schedulers Do Not Guarantee an Accidental Execution Order

In multi-threaded or multi-process programs, the scheduler decides which execution context runs and when. Ordering can shift with:

- Core counts and CPU topology.
- Machine load.
- Priorities and scheduling policies.
- CPU quotas or container throttling.
- Interrupts and kernel activity.
- Lock contention and critical section durations.
- I/O and timer timing.
- Runtime schedulers and thread pools.

### 5.1. Log Order Is Not Guaranteed Logical Order

Two workers may handle two independent jobs. On one machine, worker A's logs usually appear before B; on another, B may appear first. If business requirements demand ordering, use sequences, partition ordering, synchronization, or an appropriate protocol.

### 5.2. Priorities Do Not Automatically Create Strict Ordering

Priority can influence the scheduler, yet does not automatically guarantee one thread always runs before another. OS policies, quotas, blocking, and runtime scheduling still affect outcomes.

### 5.3. Running First Does Not Mean Running Faster

One thread may be scheduled earlier due to timing rather than faster code. Comparing performance requires controlled workloads, warm-up, resources, and measurement boundaries.

## 6. Race Conditions Can Be Masked by Current Timing

Race conditions arise when outcomes depend on the interleaving order of concurrent operations without proper synchronization.

Example:

~~~text
Thread A: read balance = 100
Thread B: read balance = 100
Thread A: write balance = 80
Thread B: write balance = 70
~~~

Without coordinating reads and writes, one update can overwrite the other. On a test machine, the scheduler might routinely finish A before running B, hiding the bug. Under different load or core counts, interleaving changes.

### 6.1. "Never Happened Before" Is Not Proof of Safety

Races can be rare and timing-sensitive. Identify shared state, invariants, synchronization boundaries, and possible interleavings.

### 6.2. Adding Logging Can Make Bugs Vanish

Logging, breakpoints, or debug modes alter timing. A race can disappear when debugging is enabled because threads slow down; this is an observer effect, not proof the bug is fixed.

### 6.3. Synchronize According to Invariants

Locks, atomic operations, message passing, or ownership models must protect actual invariants. Adding delays or sleeps to "force" ordering creates no synchronization guarantee.

## 7. Async Completion Does Not Guarantee Start Order

In asynchronous systems, two operations submitted as A then B can complete as B then A:

~~~text
submit A
submit B

complete B
complete A
~~~

This happens because dependencies, networks, queues, or workloads for A and B differ.

### 7.1. Submission Order, Execution Order, and Completion Order Differ

- **Submission order:** order in which callers submit operations.
- **Execution order:** order in which operations actually run.
- **Completion order:** order in which operations finish.

An API guaranteeing only one of these three orders cannot be extrapolated to guarantee the other two.

### 7.2. When Ordering Is Needed, Express It Explicitly

Use sequential chains, ordered queues, partition keys, sequence numbers, or dependency graphs. If operations are independent, allowing out-of-order completion can increase throughput.

### 7.3. Retries Alter Observed Order

Operation A failing and retrying may finish after B even though A was submitted first. If business logic needs ordering, retries must preserve sequence/causal relationships or pass through an appropriate coordinator.

## 8. Timing and Timeouts Depend on Environment

A 100 ms timeout may suffice locally yet fail over a network or under load. Actual elapsed time is affected by:

- Scheduler delays.
- Queue waits.
- CPU throttling.
- Garbage collection or memory pressure in managed-memory runtimes.
- I/O and network latency.
- Dependency load.
- Clock/timer resolution.
- Runtime pauses or host suspension.

### 8.1. Timeouts Are Wait Limits, Not Completion Guarantees

A 5-second timeout does not mean an operation finishes within 5 seconds. It specifies only how long the caller waits per API semantics; background work may continue unless cancellation is propagated and enforced.

### 8.2. Sleep Does Not Guarantee Waking Up at the Exact Instant

Requesting a 100 ms sleep usually means the thread will not run earlier than that interval per API semantics; it may be scheduled later. Do not use sleep as a precise cross-thread synchronization primitive.

### 8.3. Timers and Clocks Differ

Wall clocks can jump due to adjustments; monotonic clocks are suited for measuring elapsed durations. Timer resolution and scheduling can also fire callbacks past deadlines.

### 8.4. Do Not Pick Timeouts from a Single Fast Run

Base timeouts on latency distributions, SLOs, retry budgets, and end-to-end deadlines. Too short causes retry storms; too long pins resources and slows recovery.

## 9. Memory Addresses and Layouts Are Not Fixed

One run may show objects or allocations landing at consistent addresses or layouts. That gives no guarantee subsequent runs will match.

Influencing factors:

- Address space layout randomization (ASLR).
- Allocator strategies and fragmentation.
- Process start order.
- Memory pressure and allocation history.
- Runtime/JIT/GC behavior.
- Build optimizations and binary layout.
- CPU architecture and ABI.

### 9.1. Do Not Infer Identity from Addresses

A memory address is a location within one process's address space at a single moment. It is not a durable ID across processes, runs, or machines.

### 9.2. Internal Layouts Can Change

Padding, alignment, object layout, and field ordering can depend on compilers, ABIs, build flags, or runtime versions. Relying on observed internal layout is hazardous if unpromised by contract.

### 9.3. Memory Still Appearing Readable Does Not Mean Pointers Are Valid

One run might happen not to overwrite freed memory. In another environment, the allocator may reuse that region immediately. "Still readable" does not prove valid lifetime.

## 10. Caches and Warm vs. Cold Performance

Subsequent runs may run faster than the first because:

- File/page caches are warm.
- CPU caches hold data.
- DNS or connections are cached/reused.
- JIT or runtime is warmed up.
- Dependencies are already initialized.
- Database buffers/caches are warm.
- Code paths are profile-optimized.

### 10.1. Warm Runs Do Not Represent Cold Starts

Benchmarks measured only after warm-up miss startup latency, cold caches, and first-access penalties. Measure cold start and steady state separately whenever both matter.

### 10.2. Cache Hits Are Not Guaranteed

Caches face eviction, invalidation, restarts, or capacity changes. Programs must remain correct during cache misses and cold caches.

### 10.3. Caches Can Mask Dependency Failures

A service may keep functioning while cached data lasts even though a dependency is broken. Once entries expire or clear, failures surface. Test hits, misses, stale entries, and unavailable dependencies.

## 11. Filesystems and Enumeration Order

Filesystems can differ in:

- Directory listing order.
- Case sensitivity.
- Path separators and reserved names.
- Symlink and hard-link semantics.
- Permissions and ownership.
- Atomic rename and durability.
- Timestamp resolution.
- File locking.
- Mount and network filesystem behavior.

### 11.1. Do Not Rely on Directory Enumeration Order Unless Promised by Contract

If a program requires deterministic ordering, sort by a defined key or use a manifest/sequence. The order observed on one filesystem is not a business order.

### 11.2. Dev Machine Permissions Differ from Production

Developers may read/write files under broad permissions; production service accounts may be denied. Test with identities and mount policies close to deployment.

### 11.3. Atomic Operations and Durability Depend on the Filesystem

A rename may be atomic within a single filesystem under certain conditions without automatically guaranteeing durability across power loss. Check OS/filesystem and storage-stack contracts.

## 12. Networks and Dependencies Have No Fixed Latency

One 20 ms service call does not prove subsequent calls will take 20 ms. Networks and dependencies fluctuate with:

- Routing and network congestion.
- DNS cache/TTL and endpoint selection.
- TLS handshakes vs. connection reuse.
- Load balancing and service discovery.
- Remote service queueing.
- Rate limits and quotas.
- Retries and timeouts.
- Regions, zones, and geographic distance.
- Packet loss or connection resets.

### 12.1. Local Success Does Not Guarantee Remote Success

Testing on localhost can bypass DNS, TLS, firewalls, proxies, service identities, and network policies. Integration tests should cross realistic boundaries or equivalent environments.

### 12.2. Connection Reuse Does Not Always Happen

One run may hit a warm connection pool. After a restart or idle timeout, requests open new connections and pay DNS/connect/TLS costs.

### 12.3. Remote Side Effects Can Happen Despite Caller Timeouts

A caller timeout does not prove the remote operation stopped. Use operation IDs, idempotency, or status query APIs whenever retries could duplicate side effects.

## 13. Locale, Timezone, and Environment Configuration

A program can yield different results when environments change:

- Different locales format numbers/dates differently.
- Different timezones display timestamps differently.
- Different encodings parse text differently.
- Different environment variables alter endpoints or feature flags.
- Different working directories redirect relative paths.
- Different certificate stores alter TLS validation.
- Different users/groups change permissions.

### 13.1. Avoid Implicit Defaults When Data Needs Stability

Protocols and storage formats should specify encoding, timezone, and format explicitly. Do not parse `01/02/2026` without knowing the day/month convention.

### 13.2. Observe Config Alongside Outcomes

When comparing two runs, track config revisions, profiles, feature flags, dependency versions, and identities. Otherwise, environment differences get misdiagnosed as code bugs.

## 14. Resource Limits and System Load

A program may run smoothly on 16 cores, 32 GB RAM, and high file descriptor limits, yet fail inside a container with tighter quotas.

Limits that can vary:

- CPU quotas/weights.
- Memory and swap limits.
- PID/thread limits.
- File descriptor/handle limits.
- Disk quotas and ephemeral storage.
- Connection pool capacity.
- Network bandwidth and rate limits.
- Queue capacity.
- Execution deadlines.

### 14.1. Host Headroom Does Not Mean the Process Can Use It

Containers or service managers can apply isolated quotas. A process can be throttled or OOM-killed even while the host has idle resources overall.

### 14.2. Throughput Depends on Workload Mix

A benchmark using tiny payloads does not represent large payloads, complex queries, or heavy fan-out calls. Describe capacity alongside workload mix and environment limits.

### 14.3. Overload Changes Behavior

At high load, queues, timeouts, retries, eviction, and rejections kick in. Do not infer saturation behavior from low-load steady state.

## 15. Versions, Builds, and Implementation Details

Two builds from the exact same source can differ due to:

- Compiler/linker versions.
- Optimization flags.
- Feature flags.
- Dependency versions.
- Build-time configuration.
- Target architecture/ABI.
- Generated code or build metadata.

Two runtime versions can differ in scheduling, garbage collection, JIT, loaders, timers, or implementation strategies while preserving compatible contracts.

### 15.1. Implementation Details Can Change

A library using one worker thread today may use a pool tomorrow. A runtime executing callbacks in one typical order may alter its scheduler in a newer release. If callers rely on unpromised internals, upgrades expose caller bugs.

### 15.2. Pinning Versions Does Not Replace Contracts

Pinning dependencies aids reproducibility, yet does not elevate undocumented behavior into a guarantee. Rely on contracts and test assumptions properly.

### 15.3. Compatibility Does Not Mean Every Detail Stays Identical

A newer version may uphold API contracts while changing latency, memory footprint, scheduling, or internal log formats. Only contractually promised behaviors should serve as assumptions.

## 16. Startup, Shutdown, and Failure Paths

One normal run does not prove lifecycle edge paths work:

- Cold starts may lack caches or ready dependencies.
- Restarts may hit stale files or leftover state.
- Graceful shutdown differs from forced termination.
- Crashes skip cleanup.
- Retries can produce duplicate operations.
- Recovery may confront half-finished transactions or jobs.

### 16.1. Startup Order Must Not Rely on Accidental Timing

If service A needs service B, B usually starting ahead of A on a dev machine creates no startup guarantee. Implement readiness checks, bounded retry/backoff, or explicit orchestration dependencies.

### 16.2. Shutdown Races

A request can arrive right as an instance closes its admission gate. Use atomic transitions and in-flight tracking instead of unsynchronized booleans read across threads.

### 16.3. Failure Paths Must Be Designed In

Network partitions, process crashes, full disks, and timeouts are not "never-happening" edge cases. They require policies, observability, and recovery.

## 17. Nondeterminism Is Not Synonymous with Bugs

Certain behaviors are legitimately allowed to vary:

- Thread execution order.
- Callback dispatch timing.
- Memory addresses.
- Cache hits/misses.
- Request completion order.
- Replica or endpoint selection.
- When the scheduler allocates CPU.

If a contract permits multiple valid outcomes, tests must not assert one accidental order or value. Instead, verify valid outcome sets and invariants.

### 17.1. Deterministic Inputs Are Not Enough for Deterministic Execution

Identical inputs can yield different outcomes if the program depends on races, random seeds, clocks, iteration order, external state, or concurrent updates.

### 17.2. Controlling Nondeterminism When Needed

For tests or replay, you can inject clocks, seed RNGs, fake dependencies, control schedulers, or record/replay events. Remember that controlled environments validate behavior only within that model; integration tests on real runtimes remain necessary.

### 17.3. Do Not Eliminate Concurrency Just to Force One Test Order

If production requires concurrent execution, tests must validate invariants across varied interleavings. Purely sequential tests can miss concurrency-only bugs.

## 18. Reproducibility and Conditions Needed to Recreate a Run

To reproduce behavior, capture full context:

- Artifact/build IDs and dependency versions.
- OS/kernel/runtime versions.
- CPU architecture and feature baseline.
- Configuration/profiles/feature flags.
- Inputs and initial state.
- Random seeds if any.
- Clocks/timezones/locales.
- Resource limits and workload.
- External dependency versions/state.
- Scheduling/trace context for concurrency issues.

### 18.1. Reproducing Is More Than Re-Running the Same Command

The same command with different files, environment variables, network endpoints, database state, or process identities constitutes a different run environment.

### 18.2. Preserve Context Without Exposing Secrets

Store config revisions, redacted effective configs, dependency identities, and secret versions/references. Never store raw passwords/tokens merely to reproduce bugs.

### 18.3. Production Issues May Not Reproduce on Dev Machines

Differences in load, quotas, topology, permissions, timing, and data can make bugs vanish locally. Production-like staging, captured traces, and controlled replay narrow the gap.

## 19. Designing Tests Around Invariants Instead of Accidental Details

Robust tests verify what contracts require rather than asserting unpromised orders or timings.

### 19.1. Testing Invariants

Examples:

- Total balance after concurrent updates equals the valid total per transaction contracts.
- Each job creates at most one business side effect per idempotency key.
- Requests admitted before shutdown are counted as in-flight.
- No new requests are admitted once the gate closes.
- Output files are considered complete only after the manifest publishes.
- Resources release after owner exit per lifecycle contract.

### 19.2. Avoid Hard Timing Assertions Without Guarantees

Sleeping `100 ms` and asserting a callback must have run is brittle. Wait on conditions/futures/events with deadlines, or use test synchronization primitives.

### 19.3. Avoid Asserting Unpromised Ordering

For two independent jobs, assert both completed with correct outputs rather than forcing A to log before B unless the contract mandates ordering.

### 19.4. Property-Based and Stress Testing

Property-based tests generate diverse inputs to check invariants; stress/concurrency tests vary scheduling and load to expose races. They complement unit tests, though neither proves every interleaving was explored.

## 20. Environment Testing Matrix

You do not need to test every possible permutation. Choose dimensions capable of affecting contracts:

| Dimension | Variations to consider |
|---|---|
| OS/runtime | Supported versions, kernel baselines |
| CPU | Architectures and feature baselines |
| Resources | Low and high CPU/memory/PID/FD quotas |
| Load | Idle, steady, burst, saturation |
| Cache | Cold, warm, eviction |
| Network | Normal, high latency, timeouts, partitions |
| Dependencies | Healthy, slow, unavailable, version skew |
| Concurrency | Single worker, multi-worker, race/stress |
| Lifecycle | Cold start, restart, graceful stop, force kill |
| Identity | Contracted permissions, denied permissions |
| Locale/time | Different locales/timezones, clock adjustments |
| Storage | Permissions, full disk, restarts, partial writes |

### 20.1. Prioritize by Risk

Pick combinations that can affect correctness, security, durability, or availability. For instance, payment services need concurrency, idempotency, and ambiguous-commit tests; file workers need partial-write, permission, and disk-full tests.

### 20.2. Compatibility Matrices Need Explicit Support Scope

You need not claim support for every OS/CPU. State supported targets, baselines, and unsupported cases clearly. The test matrix verifies those commitments.

## 21. Flaky Tests and How to Interpret Results

Flaky tests alternate between passing and failing under seemingly identical conditions. Causes include:

- Race conditions.
- Sleep-based synchronization.
- Shared test data or ports.
- Test execution-order dependencies.
- Unstable external services.
- CI resource contention.
- Clocks/timezones or locales.
- Missing cleanup from prior tests.
- Unrecorded random seeds.

### 21.1. Retrying Tests Does Not Fix Root Causes

Re-running until green hides races or external flakiness. Retries can help measure failure frequency, yet root causes must be investigated and fixed.

### 21.2. Test Isolation

Each test should have isolated resource namespaces, explicit initial data, idempotent cleanup, and order independence. If tests share resources, serialize or coordinate explicitly.

### 21.3. Record Failure Context

Capture seeds, build IDs, runtime versions, test order, timings, resource metrics, and relevant traces. Never log secrets or sensitive data.

## 22. Observability Distinguishes Behavior from Cause

A log reading "request completed in 2 seconds" is an observation. Explaining why requires:

- Request/correlation IDs.
- Queue wait vs. service time.
- CPU time vs. wall time.
- Dependency spans.
- Retry/timeout counts.
- Runtime/OS/build/config versions.
- Resource utilization and quotas.
- Lifecycle states.

### 22.1. Correlation Is Not Causation

Two metrics rising together do not prove one caused the other. Traces, controlled experiments, and isolated changes establish causality.

### 22.2. Sampling Can Miss Rare Events

Trace/log sampling cuts cost yet can drop rare failures. For critical events, use error-triggered sampling, event counters, or appropriate durable audits.

### 22.3. One Snapshot Does Not Represent the Full Lifecycle

A snapshot during healthy operation does not prove a process never stalled; a snapshot during failure does not show full history. Combine time series, events, and traces.

## 23. Example: Accidentally Stable File Ordering

A batch processor reads a directory and processes files in the order returned by the filesystem. On a workstation, files always appear sorted by name, making outputs look deterministic. Moving to another filesystem changes the order and alters aggregated outputs.

The root issue is not necessarily a broken filesystem. The application relied on an ordering unpromised by contract.

Fixes:

1. Determine whether business ordering is truly required.
2. If required, sort by a stable key or read an ordered manifest.
3. If files are independent, design order-independent processing.
4. Test on different filesystems/OSes and with shuffled input order.

## 24. Example: Requests Always Completing in Order on Test Machines

A test submits request A then B and always observes response A before B. In production, A hits a slow database while B hits a cache, so B finishes first.

If clients require ordered responses, enforce sequences or serialize operations per contract. If not, clients must accept completion order differing from submission order.

Never insert sleeps into B to mimic test-machine ordering; that only masks a missing contract.

## 25. Example: Warm-Cache Benchmarks Creating False Expectations

A benchmark runs the same inputs repeatedly on one process. The first run reads storage; later runs hit page caches or application caches. Reports cite only later runs, leaving production cold starts much slower than expected.

Verification steps:

- Measure cold start and warm steady-state separately.
- Identify which cache layers are warm.
- Test cache misses/eviction and slow dependencies.
- Document warm-up protocols in benchmark reports.
- Compare identical workloads, resources, and measurement boundaries.

## 26. Example: One Timeout Does Not Prove the Server Stopped

A client sends a resource-creation request, waits 5 seconds, and times out. The client retries with a new request. The server may have created the resource at 5.1 seconds and processed the second request as well, creating duplicates.

A timeout shows only that the client received no response within the deadline. It does not prove the server aborted side effects.

Design safeguards:

- Use stable operation IDs/idempotency keys.
- Provide status lookup endpoints.
- Propagate deadlines/cancellation per contract.
- Make servers handle duplicates safely.
- Define ambiguous outcomes and recovery policies explicitly.

## 27. Checklist Before Turning an Observation into an Assumption

Before relying on any observed behavior, ask:

1. Which contract guarantees this behavior?
2. Which versions and environments does the guarantee cover?
3. What are the conditions and exceptions of the guarantee?
4. Could this be an implementation detail?
5. Does it depend on timing, scheduler, concurrency, or random seeds?
6. Does it depend on OS, filesystem, CPU, locale, clock, or resource limits?
7. Can dependencies or external state change?
8. Could another run yield a different result while still obeying the contract?
9. Are tests checking invariants or accidental details?
10. Is enough context recorded to reproduce failures?

If no guarantee exists, treat the behavior as unguaranteed until a contract is confirmed or the design is updated not to depend on it.

## 28. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Running successfully once means the program is correct." | It proves only one outcome under that run's conditions. |
| "Thousands of error-free runs mean no races exist." | Hazardous interleavings may be rare or unhit yet. |
| "Logs always match thread execution order." | Log order also depends on buffering, flushing, and collectors. |
| "Thread A always runs before B on test machines." | Schedulers do not necessarily guarantee that order. |
| "Submitting A before B means A finishes first." | Submission, execution, and completion orders differ. |
| "Sleeping 100 ms means the callback runs at exactly 100 ms." | Schedulers/timers can invoke callbacks later. |
| "Timeout means the remote operation stopped." | Remote side effects may still run or have already committed. |
| "Memory addresses stay constant across runs." | ASLR, allocators, and build layouts alter addresses. |
| "Directory enumeration is always ordered." | Rely on order only if promised by API/filesystem contracts. |
| "Cache hits in tests will happen in production." | Caches can be cold, evicted, or invalidated. |
| "Idle host CPU means the process can use more." | Quotas/container policies can restrict the process independently. |
| "Running on localhost equals running over the network." | DNS, TLS, routing, proxies, and remote queues create different conditions. |
| "Debug mode reproduces bugs better." | Debugging alters timing and can hide races. |
| "Pinning dependencies turns undocumented behavior into a guarantee." | Pinning only fixes versions; contracts remain the authority. |
| "Retrying tests until green is enough." | Retries hide flaky behavior and unresolved races. |
| "Identical inputs always yield identical outputs." | External state, concurrency, clocks, and nondeterminism affect outcomes. |

## 29. Mental Model for Observed Behavior vs. Guarantees

~~~text
                ONE OBSERVED RUN
                       |
             RECORD CONDITIONS
      INPUT / BUILD / OS / CONFIG / LOAD
                       |
             FIND THE GOVERNING CONTRACT
                       |
             IS BEHAVIOR GUARANTEED?
                 /             \
               YES              NO
                |                |
        CHECK CONDITIONS     TREAT AS VARIABLE
        AND VERSION           / IMPLEMENTATION DETAIL
                |                |
                +-------+--------+
                        |
              DEFINE INVARIANTS
                        |
             TEST ACROSS VARIATIONS
                        |
              OBSERVE AND REPRODUCE
~~~

Observed behavior is evidence of a single run under specific conditions. Guarantees come only from authoritative contracts and apply solely within stated conditions, versions, and boundaries. Schedulers, concurrency, timing, memory layouts, caches, filesystems, networks, locales, configuration, resource limits, and dependencies can all cause another run to behave differently.

When designing or debugging runtimes, identify **what is genuinely promised, what conditions apply, which details belong merely to the current implementation, which environment variables can shift, and which invariants must always hold**. Testing across meaningful variations, controlling nondeterminism when needed, and capturing sufficient context to reproduce failures prevent turning accidental observations into false assumptions in software runtimes in general, independent of any single programming language.
