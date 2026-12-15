# Benchmark Review

Benchmark review is the practice of re-evaluating password hashing performance and configuration across the operational lifecycle. A configuration that worked well when a system had few users can become too slow as login traffic grows. Conversely, newer servers or optimized libraries may allow increasing computational cost to slow down offline guessing. Therefore, benchmarking should not be a one-time deployment task; results must be revisited as hardware, software, traffic, and security requirements evolve.

The goal of a benchmark review is to find a configuration with high enough cost to protect passwords while still meeting the system's response-time and resource budgets. Reviews must measure both hash generation and hash verification on production-like hardware under single-request and concurrent load. Results must be tied to library versions, algorithm parameters, machine types, resource limits, and traffic characteristics so they can be compared in subsequent reviews.

In the password hashing module, algorithms such as Argon2id, scrypt, bcrypt, and PBKDF2 have different cost parameters. You cannot pick a configuration based solely on a single latency number or a developer-laptop benchmark. You must understand how each parameter consumes CPU, memory, and parallelism, and then examine the impact on the entire authentication service when many requests arrive simultaneously.

After this lesson, learners will be able to:

- Identify when password hashing benchmarks and configurations need to be reviewed.
- Establish a baseline comparable across measurement cycles.
- Measure latency, throughput, CPU, memory, and behavior under concurrent load.
- Evaluate parameters for Argon2id, scrypt, bcrypt, and PBKDF2 by cost and risk.
- Decide to retain, increase, or change configurations based on security and operational evidence.
- Roll out changes safely, monitor outcomes, and archive review records.

## 1. Why Review Benchmarks Throughout the Lifecycle?

Password hashing intentionally consumes resources so each password guess carries a cost. When a database is stolen, attackers can use hashes to guess passwords offline. The higher the computational and memory cost within what the system can stably operate, the lower the guessing rate typically becomes.

However, that same cost applies when legitimate users log in. If the configuration is too heavy, verification time rises, CPU or memory saturates, and the service can become unresponsive during concurrent logins. If too light, the UX may be fast, but hashes become cheaper for attackers.

Benchmark reviews balance these two demands against current real-world conditions. They also uncover silent shifts: a new library version can alter performance; containers may receive tighter CPU limits; servers may move to another architecture; or a legacy auth branch may still use lower parameters than the standard configuration.

### Events that should trigger a review

| Event | Why re-measurement is needed |
| --- | --- |
| Change in CPU type, core count, or machine architecture | Processing speed and parallelism capacity can change |
| Change in RAM, container limits, or Kubernetes configuration | Memory-hard algorithms can be significantly impacted |
| Runtime, OS, or KDF library upgrades | Optimizations, memory allocation, and implementation behavior may change |
| Growth in users or login traffic | Concurrent load can cause CPU and memory contention |
| Changes in deployment model or autoscaling | Instance counts, resource limits, and load distribution shift |
| Changes in SLOs or UX requirements | Latency budget for the verification step may differ |
| Detection of credential stuffing, brute force, or database leaks | Protection levels and auth flow resilience need reassessment |
| Changes to target algorithm or parameters | Performance and compatibility must be measured before rollout |
| Refactoring of login flow, MFA, or identity verification | Number of KDF calls and where they run in the flow may change |
| Periodic schedule per internal policy | Helps catch outdated configs even without obvious changes |

Organizations should set review cadences based on system sensitivity and infrastructure churn. Critical authentication systems may need more frequent reviews than static internal services. Any major change in hardware, runtime, or traffic should trigger an out-of-band review.

## 2. Establishing a Baseline Before Benchmarking

A measurement is only meaningful when you know what it is being compared against. A baseline is a verified dataset describing the configuration and measurement conditions, serving as a reference point for future reviews.

A useful baseline should record:

- Algorithm and hash format used.
- Full algorithm parameters, including version or variant if applicable.
- Library name, version, build configuration, and runtime.
- OS, CPU architecture, core count, RAM, and container or VM resource limits.
- Concurrency, worker, and queue settings, plus max concurrent verification limits.
- Hash generation and verification times under single-request load.
- Latency percentiles such as p50, p95, and p99 under representative load.
- Throughput, CPU utilization, memory usage, and error or timeout rates.
- Test data generation method, iteration counts, warm-up time, and aggregation method.
- Measurement date, operator, environment, and application version ID.

Do not record only an average value. Averages hide slow requests in the tail of the distribution. Users often notice high-latency requests, making p95 and p99 useful for evaluating UX. Also record variance or spread across runs to spot unstable results.

Baselines should be stored alongside measured configs and benchmark code. Never record real passwords, real hashes, real salts, or production tokens in benchmark datasets. Use synthetic data; if testing integrated auth flows, create test accounts and manage data lifecycles securely.

## 3. Defining Questions and Criteria Before Measuring

Before running a benchmark, define the decision the results must support. Examples:

- Can the current configuration still meet SLOs if traffic doubles?
- Can Argon2id memory cost be increased while keeping p95 within budget?
- Does the new library version improve throughput or reduce memory allocation?
- How many concurrent verifications can one container handle before p99 crosses the threshold?
- Does changing config increase out-of-memory risk or impact co-located services?

Set acceptance criteria before measuring to avoid cherry-picking results. Criteria typically include:

| Criterion group | Example specification |
| --- | --- |
| Security | Approved algorithm; parameters not below internal floor; unique salt per password |
| User experience | p95/p99 of the login flow within latency budget |
| Capacity | Throughput meets expected and peak load with headroom |
| Resources | CPU and RAM stay within safe limits; no OOMs or sustained throttling |
| Stability | Timeout, error, and retry rates within acceptable bounds |
| Resilience | System keeps serving if one instance is lost or one region spikes |
| Operations | Observable, rollback-capable, and supports planned legacy hash upgrades |

Do not set a latency threshold for the KDF in isolation while ignoring the entire login flow. Users experience total time from form submission to response, including network, database queries, password verification, MFA, and session creation. KDF benchmarks isolate algorithm cost, while integration tests confirm impact on real SLOs.

## 4. Designing Repeatable Measurements

### Distinguishing hash generation and verification

When creating an account or changing a password, the system generates a new hash with a salt and configured parameters. At login, the system reads the stored hash format and runs verification using its corresponding algorithm and parameters. Both operations must be measured separately because execution paths and frequencies differ.

If the system supports multiple legacy hash formats, benchmark each format group. A login flow might encounter accounts on Argon2id, older accounts on bcrypt, and a legacy cohort on PBKDF2. Measuring only the new configuration will not reflect total actual load during migration.

### Preparing the environment

The benchmark environment should match production in CPU, RAM, container limits, runtime, libraries, and deployment topology. If an exact match is impossible, document the differences and avoid extrapolating results beyond the evidence.

Before measuring:

1. Lock application version, libraries, and algorithm configuration.
2. Record machine type, CPU/RAM limits, and co-located workloads.
3. Choose synthetic data representative of existing hash types and parameters.
4. Define warm-up iterations, measurement iterations, and duration per run.
5. Synchronize clocks and enable required metric collection.
6. Dry-run to ensure the load generator itself is not a bottleneck.
7. Repeat measurements to detect variance from background load or machine state.

Do not run heavy benchmarks directly on production during peak hours without a control plan. If measuring in a production-like or canary environment, cap concurrency, monitor resources, and define clear stop conditions.

### Measuring at multiple load levels

A single verification answers what one request's latency is on an idle machine. It does not reveal how the system behaves when hundreds of requests arrive together. Measure at least:

- **Single-request load:** hash creation and verification time with negligible contention.
- **Sustained concurrent load:** multiple simultaneous requests over enough duration to observe CPU and RAM.
- **Expected peak load:** login traffic during peak hours or after a spike event causing many users to log in.
- **Ramping load:** step up concurrency incrementally to find where p95/p99 breaches SLOs or resources near limits.
- **Recovery load:** observe the system as traffic subsides after a spike, ensuring queues and memory drain properly.

If the service uses autoscaling, also measure instance startup time and time needed for the system to scale out. Do not assume autoscaling instantly absorbs a load spike; the KDF consumes CPU and RAM while new instances are still initializing.

### Controlling noise factors

CPU throttling, garbage collection, caches, NUMA, memory contention, background jobs, CPU thermals, and storage speed can skew results. Record relevant factors. Use identical warm-up and conditions for compared configurations. If the environment changes between two runs, document it so readers do not attribute differences to KDF parameters.

## 5. Selecting Metrics to Track

No single metric captures password hashing performance completely.

| Metric | Meaning | Usage |
| --- | --- | --- |
| Latency p50 | Median request time | Track typical experience |
| Latency p95/p99 | Duration of slower tail requests | Detect latency tails and contention under load |
| Throughput | Completed hashes/verifies per unit time | Evaluate processing capacity |
| CPU utilization | Process and node CPU usage | Detect saturation or throttling |
| Memory usage | Actual and peak allocated memory | Critical for Argon2id and scrypt |
| Queue depth | Requests waiting to process | Detect KDF becoming a bottleneck |
| Timeout/error rate | Share of requests failing to finish on time | Assess stability and UX |
| OOM/restarts | Out-of-memory events or process restarts | Spot operationally risky configurations |
| CPU throttling | Time spent CPU-throttled | Explain latency spikes in containers |
| Cost per verification | Resources or infra cost per verify | Assess long-term operational viability |

For memory-hard algorithms, memory is part of the protective cost. Measuring only CPU and latency risks missing how a burst of concurrent requests can exhaust RAM. Measure peak memory per instance and estimate safe concurrent verifications.

For instance, if each verification requires substantial memory, concurrency limits cannot rely solely on core counts. Account for application memory, caches, sidecars, OS, and safety headroom. Do not allow concurrent verifications to grow unbounded just because the request queue still has room.

## 6. Reviewing Parameters by Algorithm

Benchmarks must align with each algorithm's parameter semantics. Identically named parameters do not necessarily have identical impacts.

### Argon2id

Argon2id has key parameters:

- **Memory cost:** memory consumed for a single hash computation. Increasing memory cost increases RAM needs and makes parallel guessing attempts more expensive.
- **Time cost:** number of passes over memory. Increasing this usually increases computation time.
- **Parallelism:** configured parallelism for the algorithm. Must be considered alongside real cores allocatable to the process and concurrent load.

During review, do not measure just a single verify; observe multiple concurrent requests. High memory cost might yield acceptable single-request latency while causing RAM pressure under many concurrent logins. High parallelism also does not guarantee faster execution if CPU is constrained or multiple requests compete for resources.

Record complete format version, memory cost, time cost, and parallelism in the dossier. When libraries supply encoded hashes containing parameters, still validate parsers and parameter bounds so a modified record cannot request unbounded memory or time.

### scrypt

scrypt uses parameters such as:

- **N:** CPU and memory cost tied to work size.
- **r:** block size, affecting memory.
- **p:** work parallelization level.
- **dkLen:** derived output length.

When changing N, r, or p, recalculate both memory and time for the specific implementation. Do not compare two configurations on a single parameter alone; a single change can simultaneously impact CPU, RAM, and parallelism.

### bcrypt

bcrypt has a cost factor controlling work rounds exponentially. Raising cost usually increases compute time markedly. Reviews must measure on real hardware and record library version, hash format, and input handling.

Some bcrypt implementations enforce an input length limit, commonly described in bytes. Check the library's docs, especially for Unicode or long passwords generated by password managers. Never silently truncate passwords past the limit because two distinct strings could be treated as equal. If behavior must change, build a compatibility plan and test existing accounts.

### PBKDF2

PBKDF2 parameters include iteration count, PRF, and output length. Higher iteration counts usually increase compute time. Reviews must specify PRF, iteration count, library version, and metadata storage.

PBKDF2 primarily consumes CPU and has different characteristics from memory-hard KDFs like Argon2id and scrypt. When comparing, do not treat equal latency as equivalent attack resistance. Consider security requirements, current guidance, adversary hardware, and deployment targets.

### Do not compare configurations with different goals

Benchmarks can answer "which config fits the latency budget better," but cannot prove two configs offer equivalent protection. When comparing algorithms, state security objectives, parameters, memory characteristics, and compatibility constraints. Prioritize configs meeting security requirements first, then optimize within that compliant set.

## 7. Interpreting Results and Making Decisions

Benchmark results must be assessed across security, UX, and capacity. The lowest-latency config is rarely right if it drops offline guessing resistance below approved levels. Likewise, the highest-cost config is unsuitable if it causes timeouts or service outages during peak hours.

Outcomes can be categorized as follows:

| Result | Decision direction |
| --- | --- |
| Config meets security, latency, and stable resource targets | Keep config; save new baseline and next review date |
| Headroom remains in latency/RAM and config is below target | Evaluate raising KDF cost, re-benchmark, and test rollout |
| p95/p99 latency breaches SLO or resources near saturation | Investigate root cause, concurrency, and capacity; do not rush to lower security cost |
| Parameters no longer meet security policy | Plan upgrade, hash migration, and inactive account handling |
| Results fluctuate widely or are non-reproducible | Fix measurement environment and methodology before deciding |
| Library or algorithm no longer acceptable | Pick target format, test compatibility, and plan migration |

If operational constraints force lowering parameters, this must be a risk-assessed exception with an approver and expiration date. First explore optimizing instance counts, concurrency, queues, rate limits, non-sensitive caches, and resource limits. Never lower parameters merely to mask an uninvestigated capacity issue.

## 8. Sample Analysis of a Review

A login service currently uses Argon2id. The previous benchmark ran on an 8-core, 16 GB RAM machine. New infrastructure moved to containers limited to 2 cores and 4 GB RAM, while peak login traffic tripled. Post-deployment, login endpoint p99 rose and some instances logged memory pressure.

The operations team should not immediately conclude that memory cost must be reduced. They should:

1. Confirm current Argon2id parameters and library version match the baseline.
2. Separately measure verification time, database query time, and total endpoint latency.
3. Record CPU throttling, peak memory, queue depth, concurrency, and instance count.
4. Run benchmarks in containers matching production resource limits.
5. Measure single-request, sustained, and representative peak load.
6. Test configurations within the approved security floor and compare p95/p99 alongside peak memory.
7. Review max concurrent verification limits and autoscaling behavior.

Suppose results show individual verifications still meet latency in isolation, but under high concurrency RAM approaches limits and queues grow. The team can retain KDF parameters, cap concurrent verifications per instance, scale instance counts, and re-verify capacity. If benchmarks still show the configuration cannot meet SLOs, the team evaluates policy-compliant alternatives, documents risk, and approves a time-bounded exception if parameters must change.

After tuning, re-run the same benchmark suite and compare against the baseline. Do not declare success merely because p99 dropped; confirm peak memory, error rate, timeouts, throughput, and protection levels still meet criteria.

## 9. Deploying Benchmark-Driven Changes Safely

When a review leads to changing parameters or libraries, a rollout and compatibility plan for stored hashes is required.

### Preparation

- Choose target hash format and benchmarked parameters.
- Verify the library can verify legacy formats needing support.
- Store algorithm and parameter metadata in a versioned hash format.
- Bound parameters read from hashes so tampered records cannot trigger abnormal resource usage.
- Define latency, CPU, RAM, error rate thresholds, and rollback conditions.
- Prepare dashboards, alerts, and on-call guidance.

### Phased rollout

1. Update account creation and password change to use the new configuration.
2. Deploy verification capable of reading both old and new formats.
3. On successful login, check if the hash needs upgrading; if so, generate a fresh salt and save in the new format.
4. Roll out to a small cohort or traffic slice first.
5. Monitor latency, throughput, CPU, memory, queues, timeouts, and verify errors.
6. Expand gradually while metrics stay within approved bounds.
7. Set a deadline for old formats; monitor un-migrated account counts and remediation plans.

Hashes cannot be upgraded automatically unless users supply a valid password. For inactive accounts, the organization can keep supporting old formats for a controlled period, require password resets, or apply another evaluated workflow. If hashes were exposed in an incident, rehashing with the old password does not eliminate the risk of the password having been cracked; enforce password resets based on impact scope.

### Rollback and compatibility

Rolling back an application does not necessarily revert all upgraded hashes. Verification design must support both old and new formats during transition. If an older app version does not understand the new format, rollout issues could lock users out. Therefore, deploy in compatibility order: introduce the ability to read the new format first, then start writing the new format.

If parameters must be rolled back due to performance bugs, determine how to handle hashes already created with the new parameters. Do not tighten parser bounds so much that valid newly written hashes become unverifiable. Rollback plans must cover application, hash format, configuration, and data—not just reverting a binary version.

## 10. Protecting the System Against Abnormal Verification Load

Resource-intensive KDFs can become resource-exhaustion targets if login endpoints accept high request volumes. Benchmark reviews must examine abuse resistance across the whole flow.

Measures to combine:

- Rate limiting by account, source, and risk signals; avoid IP-only limits since many users share networks.
- Concurrency limits for verifications and bounded queues.
- Timeouts and controlled rejection mechanisms under overload.
- Tracking in-flight verifications, queued requests, and peak memory.
- Login error messages that do not reveal account existence.
- Monitoring for credential stuffing and brute force while avoiding account lockouts easily abused for denial of service.
- Checking input size limits and library behavior with very long passwords.
- Bounding KDF parameters read from stored data so tampered records cannot trigger arbitrary cost.

Online rate limits do not protect hashes stolen for offline guessing. Conversely, high-cost KDFs do not replace rate limits because the verification endpoint can be abused to exhaust resources. Both control layers address different surfaces and must be evaluated together.

## 11. Records and Evidence of a Review

An auditable review must preserve decisions and the conditions behind them. Minimum dossier contents:

| Component | Content |
| --- | --- |
| Review objective | Trigger event, questions to answer, and system scope |
| Baseline | Algorithm, parameters, library, runtime, hardware, and prior results |
| Methodology | Test data, warm-up, iterations, concurrency, duration, and tooling |
| Results | p50/p95/p99, throughput, CPU, RAM, queue, timeouts, errors, and OOMs |
| Security evaluation | Minimum floor, KDF characteristics, hash format, and config risks |
| Decision | Keep, increase, change, migrate, or time-bounded exception |
| Approval | Service owner, security, operations, and exception approver |
| Rollout plan | Phases, canary, monitoring, stop conditions, and rollback |
| Verification | Post-deployment results, delta from baseline, and next review date |

Do not store real passwords or user hashes in benchmark reports. Results may expose internal infrastructure or security configurations, so enforce access control, retention periods, and integrity checks. If attaching logs, strip tokens, secrets, and unnecessary identifiers.

### Review conclusion template

~~~text
Review ID:
Date and operator:
Trigger event:
Scope and environment:
Algorithm / library version:
Current parameters:
Proposed parameters:
Hardware and resource limits:
Latency p50 / p95 / p99:
Throughput:
CPU / memory peak:
Queue / timeout / error rate:
Security criteria:
Performance criteria:
Decision:
Residual risk:
Approver:
Rollout / rollback plan:
Verification results:
Next review date:
~~~

## 12. Common Mistakes in Benchmark Reviews

- **Measuring only on developer machines.** Results fail to reflect production CPU/RAM limits and load.
- **Measuring only a single request.** Ignores resource contention during concurrent logins.
- **Recording only average times.** Misses p95/p99, timeouts, or latency spikes.
- **Comparing configs of differing security levels as equivalent.** Lower latency does not prove equivalent guessing resistance.
- **Raising parameters without accounting for concurrency.** Memory-hard KDFs can exhaust RAM when many verifies run concurrently.
- **Lowering parameters immediately when an endpoint is slow.** Can mask database, CPU throttling, queue, or autoscaling issues.
- **Ignoring legacy hashes.** Production load may still include varied formats and parameters.
- **Upgrading libraries without compatibility tests.** Old hashes or new formats may fail verification.
- **Failing to bound parameters read from hashes.** A tampered record can trigger excessive memory allocation or compute time.
- **Not saving measurement conditions.** Future reviews cannot compare results or pinpoint variance causes.
- **Treating rollback as merely reverting a binary.** Hashes written in the new format may still exist in storage.

## 13. Applied Exercise

An authentication service runs Argon2id with a configuration benchmarked a year ago. The system has now moved to containers with lower RAM limits, peak login traffic doubled, and login endpoint p99 has begun breaching SLOs. Dashboards show CPU throttling and memory pressure, though no separate data exists for verification duration.

Plan the benchmark review:

1. Which baseline details must be re-collected before running measurements?
2. Which operations and load levels must be measured separately?
3. Why might merely lowering memory cost be the wrong decision?
4. Which metrics distinguish a slow KDF from a slow database or CPU throttling?
5. If a parameter change is proposed, what must be rolled out and verified?

**Suggested answer:** Collect algorithm, parameters, library version, runtime, CPU/RAM, container limits, concurrency, and baseline p50/p95/p99. Measure hash generation, single verify, sustained concurrent load, peak load, and ramping load. Track verify time separately from database queries, CPU throttling, memory peak, queue depth, throughput, timeouts, and errors. Lowering memory cost can reduce offline guessing resistance; evaluate options within the approved security floor and examine concurrency, capacity, and instance counts first. Roll out via canary, support verifying old/new hashes, monitor metrics, set stop conditions, and verify outcomes before expanding.

## 14. Review Completion Checklist

- [ ] Rationale and review scope are clearly defined.
- [ ] Baseline records algorithm, parameters, library, runtime, and hardware.
- [ ] Measurement environment represents production or explicitly documents differences.
- [ ] Hash generation and verification are measured separately.
- [ ] Single-request, concurrent, and expected peak loads are measured.
- [ ] p50, p95, p99, throughput, CPU, RAM, and queues are recorded.
- [ ] Timeouts, error rates, throttling, and OOMs are checked.
- [ ] Parameter characteristics are evaluated per algorithm.
- [ ] Proposed configuration meets security requirements before optimizing performance.
- [ ] Concurrency, rate limiting, and abnormal load resilience are reviewed.
- [ ] Compatibility of legacy hashes and new formats is verified.
- [ ] Rollout, canary, stop conditions, and rollback plans exist.
- [ ] Approver, residual risk, and next review date are recorded.
- [ ] Evidence contains no passwords, user hashes, or real secrets.

Benchmark review is part of safely operating password hashing. When measurement conditions are recorded, concurrent load is tested, and decisions weigh both security requirements and SLOs, organizations can maintain appropriate KDF costs over time. Review outcomes should yield an operable, observable configuration with a clear upgrade plan for existing hashes—not just a timing number on a benchmark box.
