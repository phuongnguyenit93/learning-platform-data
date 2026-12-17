# Pre-Upgrade Functional, Performance, and Resource Regression Testing

## 1. Why Run Regression Testing Before an Upgrade?

Upgrading a JDK, JVM, framework, native library, or runtime image can alter application behavior even when source code is unchanged. An upgrade might patch security vulnerabilities or improve GC while simultaneously changing APIs, default algorithms, TLS providers, serialization, class loading, JIT compilation, thread scheduling, or resource consumption.

Pre-upgrade regression testing must prove three things:

1. **Functionality:** the application continues to fulfill its API and business contracts accurately.
2. **Performance:** latency, throughput, and error rates continue to meet SLOs under the same load.
3. **Resources:** heap, native memory, CPU, threads, file descriptors, and container footprint remain within budget.

Testing must compare a stably running baseline against the planned candidate under repeatable conditions. Results require raw evidence, timestamps, runtime configurations, and pre-defined go/no-go criteria.

You cannot conclude an upgrade is safe solely because unit tests pass or the application starts successfully. Many issues surface only under high load, post-warmup, during redeployments, when TLS connections are recycled, or across repeated resource lifecycles.

## 2. Defining Upgrade Scope and Compatibility Matrix

### 2.1. Record Every Changing Component

Before testing, record:
- JDK vendor, version, build, and JVM implementation.
- Java release source/target or toolchain used to compile the application.
- GC collector and JVM flags.
- Frameworks, application servers, and agents.
- JDBC/HTTP clients, serialization libraries, and logging frameworks.
- JNI/native libraries, drivers, and compression/crypto providers.
- OS, kernel, architecture, and container base image.
- CPU quota, memory limit, PID limit, and file descriptor limit.
- Application revision, dependency lockfile, and image digest.

Distinguish the runtime used to build from the runtime used to execute. An application compiled with a newer JDK yet still running on an older JRE has a different compatibility matrix from one both built and run on the newer JDK.

### 2.2. Build a Baseline/Candidate Matrix

Example:

| Component | Baseline | Candidate |
|---|---|---|
| JDK | Current production JDK | Target upgrade JDK |
| JVM flags | Current configuration | Reviewed configuration |
| Collector | Current collector | Preserved or intentionally changed collector |
| Framework | Current version | New compatible version |
| Native library | Current build | ABI-compatible build |
| OS/image | Production image | Candidate image |
| Resource limit | Current CPU/memory | Identical limit or explicitly recorded change |

If you change the JDK, framework, collector, and native libraries simultaneously, regressions become hard to attribute. Prefer splitting into test rounds: first swap the runtime, then update related dependencies or configurations.

### 2.3. Platform Matrix to Support

If the application supports multiple environments, test high-risk combinations:

| Compatibility Axis | Example Combinations to Verify |
|---|---|
| JDK | Vendor A/B, current LTS and target LTS |
| OS | Linux distributions, Windows Server if supported |
| Architecture | x86_64, AArch64 if deployed |
| Runtime packaging | VMs, containers, serverless if applicable |
| Native ABI | glibc/musl, corresponding compilers/runtimes |
| TLS/crypto | Actual providers and truststores |
| Dependencies | Framework, agent, JDBC, and JNI versions |

You do not need to test every Cartesian combination if the matrix is huge. Select combinations based on production footprint, vendor support matrices, and sensitive code paths.

## 3. Establishing a Reliable Baseline

### 3.1. The Baseline Must Represent Production

Run the baseline using the exact deployed build or a verified equivalent artifact. Record:
- Image digest and application revision.
- JDK version/build and command line.
- JVM flags, environment, and system properties.
- OS/kernel, CPU model, memory, and container limits.
- Dependency versions and external service configurations.
- Dataset, cache state, and migration state.

Do not take a baseline from a developer laptop and compare it against a candidate in a production container. Differences in CPU, memory, storage, DNS, TLS, kernel, and cgroups can outweigh the upgrade's impact.

### 3.2. Run Separate Processes

Run the baseline and candidate in separate processes/containers. Restart between versions to eliminate leftover class metadata, JIT code, caches, connection pools, and allocator state from the prior run.

Within each version, keep the process alive across workload cycles when testing for cumulative leaks or resource lifecycles. Separate cold-start tests from steady-state tests.

### 3.3. Capture Multiple Baseline Runs

A single measurement can be skewed by noisy neighbors, GC timing, or downstream latency. Run multiple independent iterations under the same protocol. Record medians, percentiles, and variance; never cherry-pick the single best run.

If the baseline itself is unstable or violates SLOs, it cannot serve as a benchmark proving the candidate is healthy. First diagnose the source of baseline variance.

## 4. Standardizing Workloads and Measurements

### 4.1. Parameterize the Workload

Record:
- Request mix and per-endpoint ratios.
- Payload sizes and data distributions.
- Dataset, seed, and database state.
- Offered arrival rate or concurrency.
- Ramp-up, warmup, and measurement duration.
- Think time, retry policy, and timeouts.
- Batch sizes, queue depths, and worker counts.
- Dependency latencies and connection pool sizes.

Labels like "medium load" or "stress test" are insufficient for reproduction. Someone else must be able to replay the exact workload from saved parameters.

### 4.2. Distinguish Offered Load from Achieved Throughput

Offered load is the request rate the load generator attempts to send. Achieved throughput is the request rate the application completes. When a candidate slows down, achieved throughput can drop even though offered load is unchanged.

Record both alongside p50/p95/p99 latency, error/timeout rates, and queue depth. Use a load generator with arrival-rate control when avoiding coordinated omission; if a generator only sends a new request after the previous one completes, latency can be underestimated under saturation.

### 4.3. Fix the Measurement Window

Keep identical:
- Warmup duration.
- Steady-load duration.
- Sampling interval.
- Number of repetitions.
- Drain and quiescence periods.
- Dashboard queries and percentile calculation methods.

Synchronize timestamps across load generators, APM, application logs, GC logs, JFR, and OS metrics. Tag every artifact with the same experiment ID.

## 5. Functional Regression Testing

### 5.1. Unit and Integration Tests

Run unit and integration suites on the candidate JDK. Cover runtime-sensitive areas:
- Date/time, locale, and timezone.
- Charset, Unicode, and file encoding.
- Reflection, annotations, and dynamic proxies.
- Class loading, resource lookup, and service providers.
- Concurrency, executors, and interruption.
- File, socket, and process APIs.
- Serialization and deserialization.
- JDBC, HTTP clients, and TLS.

Do not check only test pass counts. Retain assertions on outputs, side effects, exception types, ordering, and resource cleanup.

### 5.2. Contract/API Tests

Verify:
- HTTP statuses, headers, and response schemas.
- JSON/XML serialization and field compatibility.
- Null/default handling and enum mapping.
- Error responses and exception mapping.
- Pagination, ordering, and idempotency.
- Timeout, retry, and cancellation semantics.
- Backward compatibility with older clients.

A runtime upgrade can alter iteration order, exception messages, or library behaviors. Treat output as a contract only when applications or clients genuinely depend on it; avoid locking tests to unguaranteed implementation details.

### 5.3. Golden Data and Deterministic Tests

For critical parsers, serializers, or calculations, maintain reviewed input/output fixtures. Run identical fixtures on baseline and candidate and compare meaningful outputs.

If outputs include timestamps, random IDs, or unguaranteed ordering, normalize nondeterministic fields before diffing. Never ignore discrepancies that could affect business logic, such as rounding, timezone, or encoding.

### 5.4. Database and Persistence Compatibility

Verify JDBC drivers, transactions, isolation levels, connection pools, generated keys, batch updates, and timeouts. For long-lived serialized data, verify data written by the baseline can be read by the candidate and vice versa if rollback requires it.

A runtime upgrade does not automatically guarantee schema or migration compatibility. Separate runtime testing from migration testing and document deployment/rollback ordering.

## 6. Checking APIs, Modules, and Class Loading After JDK Upgrades

### 6.1. Removed or Changed APIs

Newer JDKs can remove long-deprecated APIs, alter module access, or tighten internal API restrictions. Inspect compile warnings, runtime warnings, and libraries reflecting into JDK internals.

You can use `jdeps`:

~~~bash
jdeps --jdk-internals app.jar
~~~

This command detects dependencies on JDK internal APIs. Triage results by library, code path, and whether the path actually executes.

You can use `jdeprscan` to scan for deprecated APIs:

~~~bash
jdeprscan --release 21 app.jar
~~~

Replace `21` with the target release. Check `--help` for your specific JDK because options and scanning coverage depend on version.

### 6.2. Module Encapsulation and Reflection

Inspect libraries calling `setAccessible`, reflecting on JDK packages, or using instrumentation mechanisms. Some accesses emit warnings on older runtimes and become blocked on newer runtimes.

Prefer upgrading libraries or adopting supported APIs. Module-opening options such as `--add-opens` can serve as transitional bridges, but record the package, module, rationale, and removal deadline.

### 6.3. `ServiceLoader` and Classpath/Module Path

Verify service providers are discovered properly, resource paths remain intact, class loaders do not load wrong versions, and the application works when launched from the actual executable JAR or container image.

Check for duplicate classes, split packages, and differences between classpath and module path if the application uses JPMS.

## 7. Security Regression Testing

### 7.1. TLS, Certificates, and Crypto Providers

Upgrading a JDK can alter default TLS protocols, cipher suites, disabled algorithms, certificate validation, or provider ordering.

Verify:
- TLS handshakes against production peers.
- Certificate chains, hostname verification, and truststores.
- Expired/revoked certificate behavior per policy.
- Mutual TLS if used.
- Permitted and rejected ciphers/protocols.
- Crypto providers and algorithms used by the application.
- Connections to proxies, databases, and message brokers.

Never fix handshake failures by disabling hostname verification or trusting all certificates. Diagnose the root cause in trust chains, protocols, ciphers, or providers before adjusting.

### 7.2. Serialization and Deserialization

If the application accepts serialized data from untrusted sources, check filters, class allowlists, and size/depth limits. Upgrading the JDK or libraries can alter default filters or behavior.

Test both valid data and payloads that must be rejected. Ensure the candidate does not expand the set of deserializable classes unexpectedly.

### 7.3. Security Manager and Permission Models

The Security Manager was deprecated in newer JDKs and removed/disabled in later releases. Applications still relying on policy files or SecurityManager APIs need a migration plan using process/container isolation, OS permissions, and modern security controls.

Do not assume legacy policies still protect the application merely because the JVM starts. Verify actual behavior on the target runtime.

### 7.4. Dependency and Native Library Security

Scan dependencies per organizational policy, checking CVEs, licenses, and provenance. Verify native libraries load from the intended path at the expected version and are not shadowed by identically named files in untrusted directories.

Retain SBOMs or dependency manifests for both baseline and candidate if required by release processes.

## 8. Performance Testing

### 8.1. Metrics to Compare

| Group | Metric | Question |
|---|---|---|
| Latency | p50, p95, p99 | Did request tail latency degrade? |
| Throughput | Completed requests/s | How much work does the app complete? |
| Errors | Error/timeout rate | Are there functional or timeout regressions? |
| CPU | Process CPU, CPU/request | Does the new runtime burn more CPU? |
| Allocation | Allocation rate, bytes/request | Are more objects being allocated? |
| GC | Pauses, frequency, concurrent duration | Did collector behavior shift? |
| Queue | Queue depth, wait time | Are workers or dependencies bottlenecking? |
| Threads | Live/peak thread count | Are extra threads spawned or starved? |
| I/O | Socket/file latency | Did I/O behavior change? |

Never rely on a single metric. A candidate might raise throughput while worsening p99, or lower CPU by queuing more requests.

### 8.2. Normalize by Work Done

If the candidate completes a different number of requests than the baseline, also compare CPU/request, allocation/request, and bytes/batch. Record both offered load and achieved throughput to spot when the candidate rejects or queues requests.

Ensure payloads and request mixes match. If data changes, memory footprints and cache hit rates can skew substantially.

### 8.3. Warmup and JIT

JIT compilation, class loading, and profile-guided optimization make initial phases differ from steady state. Measure cold starts separately, then warm up using a fixed protocol before measuring steady state.

Do not skip cold-start measurement if the upgrade targets startup latency or serverless cold starts. In that case, startup is a primary metric requiring dedicated testing.

### 8.4. Inspecting GC and Safepoints

Keep GC logging configurations consistent between baseline and candidate. On JDK 9 and later, unified logging can be used:

~~~bash
-Xlog:gc*,gc+heap=debug,safepoint=info:file=gc.log:time,uptime,level,tags
~~~

Compare heap before/after GC, pause durations, concurrent cycles, promotion, old-gen occupancy, and safepoints. Examine both GC pause times and CPU consumed by concurrent GC work.

If the candidate changes the collector or default GC, note that as a changed variable. Do not attribute the entire performance delta to the JDK alone when the collector also changed.

### 8.5. Java Flight Recorder

JFR helps explain CPU, allocations, lock contention, thread parking, GC, and I/O. Example capturing a time-bounded recording:

~~~bash
jcmd <pid> JFR.start name=upgrade settings=profile duration=120s filename=upgrade.jfr
jfr summary upgrade.jfr
~~~

Use matching JDK-compatible settings and durations across baseline and candidate. `profile` settings carry JDK-dependent overhead and event coverage; record the exact recording configuration.

## 9. Memory Budget Testing

### 9.1. Java Heap

Record:
- Heap used, committed, and max.
- After-GC / live-set occupancy.
- Allocation rate and promotion.
- GC pauses and frequency.
- Retained sizes of suspected object groups if needed.

A candidate with larger committed heap does not necessarily have a leak; the JVM can size commitments differently per collector. Examine after-GC used heap, max, GC behavior, and process/container headroom.

### 9.2. Metaspace and Code Cache

Record `MemoryPoolMXBean` metrics for Metaspace, Compressed Class Space, and Code Cache where provided by the runtime. Track classes loaded/unloaded, class loader counts, and compilation activity.

Initial growth during warmup can be normal. Steady growth across equivalent cycles can indicate class loader retention or unbounded generated code.

### 9.3. Direct Buffers and Native Memory

Use `BufferPoolMXBean` for direct/mapped buffer counts, total capacity, and memory used. If NMT is enabled, capture a baseline and diff:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory summary.diff
~~~

NMT does not cover every native allocation made by third-party libraries. Cross-check RSS/PSS and native library behavior when heap is flat while process memory climbs.

### 9.4. Threads, Stacks, and File Descriptors

Record `ThreadMXBean` live/peak thread counts, OS thread counts, thread dumps, open file descriptors/handles, and connection pools. A candidate may alter thread scheduling or executor behavior.

Linux:

~~~bash
ps -p <pid> -o pid,nlwp,rss,vsz,%cpu
cat /proc/<pid>/limits
ls /proc/<pid>/fd | wc -l
~~~

On Windows, use Process Explorer or Performance Monitor to capture handle/thread counts and private bytes. Do not compare Windows and Linux metrics directly where definitions differ.

### 9.5. Container Memory and CPU

With cgroup v2, capture:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

Paths may lie inside a subdirectory of the cgroup mount. Record OOM events, CPU throttling, and PID headroom. Container memory is not synonymous with Java heap; it includes native memory, page cache, and kernel charges.

## 10. Resource Lifecycle and Endurance Testing

Beyond short benchmarks, run soak tests long enough to expose:
- Heap/live-set growth across cycles.
- Unreleased direct buffers or mapped memory.
- Continuously growing threads, executors, or schedulers.
- Unclosed file descriptors or sockets.
- Connection pools failing to return connections.
- Metaspace growth across redeployments or dynamic class loading.
- Queue growth when downstreams slow down.
- GC pause or latency drift over time.

Design multiple cycles of load, drain, and quiescence. Keep the process running across cycles when checking for accumulation. Record metrics at identical lifecycle milestones and compute growth slopes over time or request counts.

Do not conclude a leak exists solely because RSS fails to drop after load; allocators can retain memory for reuse. Gather ownership evidence and verify whether usage keeps climbing or reaches a plateau.

## 11. Startup, Shutdown, and Deployment Lifecycle Testing

Runtime upgrades can alter startup time, class loading, JIT warmup, shutdown hooks, or how the process responds to `SIGTERM`.

Verify:
- Cold-start time and readiness time.
- Health checks before and after receiving traffic.
- Shutdown grace period.
- Closing of connection pools, executors, and native resources.
- Log/metric flushing and draining in-flight requests.
- Rolling deployments, restarts, and rollbacks.
- Repeated redeployments to catch class loader or thread leaks.

Verify the application handles `SIGTERM` cleanly without regularly requiring `SIGKILL`. Container orchestrators grant only a finite termination grace period; configure termination grace periods appropriately.

## 12. Pre-Upgrade Testing Workflow

### 12.1. Phase 1: Inventory and Static Checks

1. Record baseline build, JDK, flags, dependencies, and native libraries.
2. Build the supported platform matrix.
3. Scan for deprecated and internal JDK APIs.
4. Review vendor release notes and compatibility notes.
5. Define functional, security, performance, and resource test cases.
6. Set acceptance thresholds and stop conditions before running.

### 12.2. Phase 2: Functional and Security

1. Build using the target toolchain.
2. Run unit, integration, and contract tests.
3. Run persistence and serialization compatibility tests.
4. Verify TLS, certificates, providers, and security configurations.
5. Verify native library load paths and ABIs.
6. Save test reports and baseline/candidate discrepancies.

Do not waive failing tests simply because the application starts. Triage failures as blockers, expected changes, or tests needing justified updates.

### 12.3. Phase 3: Performance and Resources

1. Provision baseline and candidate in equivalent environments.
2. Warm up under identical protocols.
3. Apply identical offered loads and request mixes.
4. Capture APM, GC logs, JFR, and OS/container metrics.
5. Execute multiple independent runs.
6. Run soak and repeated-cycle tests.
7. Compare latency, throughput, CPU/request, memory growth, and resource headroom.

### 12.4. Phase 4: Canary and Rollout

After staging tests pass, deploy the candidate to a small share of traffic or instances. Monitor:
- Error and timeout rates.
- p95/p99 latency.
- CPU, memory, and throttling.
- GC pauses and OOM events.
- Threads, queues, and connection pools.
- TLS/connection failures and security alerts.

Ramp traffic in stages while guardrails hold. Never roll out globally based solely on a post-startup smoke test.

## 13. Go/No-Go Criteria and Rollback

### 13.1. Defining Acceptance Thresholds

Set thresholds tied to real SLOs and budgets. Illustrative examples:
- No unaccepted functional or contract regressions.
- No critical/high security test failures without approved exceptions.
- p99 remains within SLO and within allowed regression bounds.
- Throughput meets targets at the same offered load.
- Error/timeout rates do not increase significantly.
- Heap/native/container memory retains safe headroom.
- No upward drift in threads, file descriptors, or direct memory during soak tests.
- Startup, readiness, and shutdown fit within deployment budgets.

Do not treat illustrative numbers as default policies. Teams must record concrete thresholds before testing begins.

### 13.2. No-Go Conditions

Halt the upgrade if:
- Functional contracts or data compatibility fail.
- TLS/certificate validation or security controls weaken.
- p99, throughput, or error rates breach guardrails.
- OOMs, container restarts, or resource exhaustion occur.
- Native crashes or unresolved fatal warnings appear.
- Soak tests show memory/threads/FDs rising without plateauing.
- Rollback feasibility has not been proven.

### 13.3. Actionable Rollback

Before rollout, preserve:
- Baseline artifacts and image digests.
- Previous JVM flags and runtime configurations.
- Dependency lockfiles and native library versions.
- Database migration compatibility plans.
- Deployment manifests and traffic routing state.
- Rollback procedures and assigned owners.

After rollback, verify processes run the previous JDK/build, health checks pass, traffic recovers, and no candidate instances remain. If database schemas changed in backward-incompatible ways, rolling back code alone may be insufficient; maintain a dedicated migration plan.

## 14. Example: Upgrading the JDK While Keeping the Application Unchanged

Suppose a service upgrades from the current LTS JDK to the next LTS JDK without changing source code or frameworks.

Protocol:
1. Build the same artifact or separate builds with a documented toolchain.
2. Run baseline and candidate in equivalent images, changing only the JDK.
3. Keep the same GC collector when isolating JDK impact; if the default collector changed, pin the same collector explicitly in the first round.
4. Run unit, integration, and contract tests.
5. Verify TLS handshakes, certificate chains, and crypto providers.
6. Run a 30-minute workload post-warmup at the same offered rate.
7. Record p99, throughput, CPU/request, allocations, GC pauses, RSS, threads, and cgroups.
8. Run a multi-hour soak test plus repeated redeploy/shutdown cycles.
9. If passing, run a small-traffic canary and compare against the same guardrails.

If the candidate is faster yet consumes 25% more native memory, base the decision on container headroom and capacity budgets. You cannot declare a pass solely because latency improved.

## 15. Sample Upgrade Report

~~~text
Upgrade experiment ID:
Application / service:
Baseline revision / image digest:
Candidate revision / image digest:

Baseline JDK vendor/version/build:
Candidate JDK vendor/version/build:
OS / kernel / architecture:
Collector and JVM flags:
Framework / dependency versions:
Native libraries / ABI:
Container CPU / memory / PID limits:

Functional tests:
  Unit:
  Integration:
  API contract:
  Serialization/persistence:
  Startup/shutdown:

Security tests:
  TLS/protocol/cipher:
  Certificate/truststore:
  Crypto provider:
  Serialization filter:
  Dependency/native library scan:

Workload:
  Request mix / payload:
  Offered load / concurrency:
  Warmup:
  Measurement duration:
  Repeated runs / soak duration:

Performance:
  p50 / p95 / p99:
  Achieved throughput:
  Error/timeout rate:
  CPU/request:
  GC pause / allocation:

Resources:
  Heap after-GC:
  Metaspace / Code Cache:
  Direct/mapped buffer:
  Thread / file descriptor:
  NMT categories:
  RSS/PSS:
  Cgroup memory / CPU throttling:

Acceptance thresholds:
Observed regressions:
Raw artifacts / timestamps / checksums:
Canary result:
Rollback readiness:
Decision: GO / NO-GO / INCONCLUSIVE
Approver / date:
~~~

The report must distinguish observed measurements from target thresholds. Retain raw data, test reports, JFR recordings, GC logs, and artifact manifests per access policy.

## 16. Common Mistakes

| Mistake | Consequence | Better Practice |
|---|---|---|
| Running only unit tests | Misses TLS, performance, and resource regressions | Combine integration, load, soak, and security tests |
| Comparing across dissimilar environments | Noise masks or fabricates regressions | Standardize OS, CPU, limits, and dependencies |
| Upgrading JDK and frameworks simultaneously | Cannot isolate root causes | Separate variables into distinct rounds |
| Comparing only CPU or heap | Misses native memory, threads, FDs, and containers | Measure the full-process resource budget |
| Treating achieved throughput as offered load | Hides request rejections or queuing | Record both alongside queues and timeouts |
| Skipping warmup | JIT/class loading skews metrics | Separate cold start and steady state |
| Running only short benchmarks | Slow leaks and lifecycle bugs stay hidden | Add soak and repeated-cycle tests |
| Disabling TLS validation to make tests pass | Introduces security vulnerabilities | Fix trust chains, protocols, or providers properly |
| Keeping `--add-opens` indefinitely | Retains internal API coupling | Document scope, rationale, and removal plans |
| Never testing rollback | Cannot recover safely under pressure | Rehearse rollback prior to rollout |
| Saving only dashboard screenshots | Cannot re-analyze data later | Archive raw data and timestamped artifacts |
| Accepting regressions without an owner | Risks get forgotten post-release | Record exceptions, approvers, and expiration dates |

## 17. Checklist Before Approving an Upgrade

- [ ] Record baseline/candidate JDK, build, flags, and dependencies.
- [ ] Identify OS, architecture, native ABI, and container limits.
- [ ] Build the matrix of supported platform combinations.
- [ ] Check deprecated/internal APIs and module access.
- [ ] Run unit, integration, contract, and persistence tests.
- [ ] Verify TLS, certificates, providers, and serialization security.
- [ ] Verify native library paths, versions, and ABIs.
- [ ] Fix workload, offered load, warmup, and sampling intervals.
- [ ] Compare p95/p99, throughput, errors, and CPU/request.
- [ ] Compare heap, GC, Metaspace, code cache, direct buffers, and threads.
- [ ] Measure RSS/PSS, file descriptors, and cgroup headroom.
- [ ] Run soak/repeated-cycle and startup/shutdown tests.
- [ ] Archive GC logs, JFR, test reports, raw metrics, and checksums.
- [ ] Define go/no-go criteria, stop conditions, and rollback.
- [ ] Run a canary and monitor guardrails before full rollout.

## 18. Key Takeaways

A JVM/runtime upgrade should only be approved when functionality, security, performance, and resources are verified in a representative environment. Begin with an inventory and compatibility matrix; establish a reliable baseline; run the candidate with identical workloads, measurement windows, and resource limits.

Verify contracts/APIs, serialization, modules/reflection, TLS/providers/certificates, JNI/native ABIs, and lifecycles. Measure p95/p99, offered load, achieved throughput, error rates, CPU/request, GC, heap/native memory, threads, file descriptors, and cgroups. Use JFR and GC logs to explain differences, and add soak tests to detect drift and slow leaks.

Establish acceptance thresholds and stop conditions before testing. Retain artifacts, timestamps, raw data, and configurations for reproducibility. Roll out via canary only when guardrails hold; prepare rollbacks covering code, runtime, dependencies, and database compatibility. If environments are not equivalent or evidence is incomplete, conclude `INCONCLUSIVE` rather than approving on intuition.
