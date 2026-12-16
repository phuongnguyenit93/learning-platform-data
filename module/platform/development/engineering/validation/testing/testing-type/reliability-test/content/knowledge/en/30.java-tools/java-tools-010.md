# Storing Configurations and Tool Versions for Reproducibility

A reliability test provides valid comparisons only when the team knows the exact environment and tooling that produced the results. The exact same test can yield different latencies, GC pauses, thread behavior, or recovery times when changing the JDK patch, JVM flags, GC algorithm, load generator, fault injector, dependency versions, or container configuration. Saving only `PASS`/`FAIL` outcomes without storing configurations and versions makes it difficult to determine whether a regression stems from the application or from the toolchain.

Reproducibility does not mean every run must produce byte-identical telemetry. In distributed systems, thread scheduling, network delays, and fault timing exhibit natural variance. The goal is preserving enough provenance to reconstruct test conditions, understand intentional differences, and compare results under a consistent measurement contract.

This lesson belongs to module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` and focuses on saving configurations and tool versions for reproducibility. It connects the Java toolchain to SLIs/SLOs, soak runs, fault injection, failover, and RTO/RPO recovery evidence.

## 1. Why Store Configurations and Tool Versions

Measured outcomes are shaped by multiple layers:

- **Application:** commit, build artifact, dependencies, and runtime configuration.
- **Java runtime:** vendor, JDK/JRE version, build number, JVM flags, GC, and JIT.
- **Diagnostic tools:** `jcmd`, JFR, `jfr`, `jstack`, `jstat`, profilers, and exporters.
- **Load-generating tools:** load generator version, workload model, request mix, concurrency, and seeds.
- **Fault injection tools:** injector version, targets, fault parameters, duration, and activation schedule.
- **Platform:** container images, CPU architecture, kernel, memory/CPU limits, runtime, and orchestration config.
- **Dependencies:** databases, brokers, caches, mock services, DNS, proxies, and network policies.
- **Data:** fixtures, dataset versions, data generation seeds, and initial state.
- **Measurement:** metric definitions, sampling intervals, histogram buckets, trace sampling, and clock sources.

If one run uses a different JDK or load generator, p99 latency may shift even when application code is unchanged. If a fault injector changes semantics, the same scenario name can induce a different error rate. If GC logging or a profiler is enabled on one run and disabled on another, observation overhead also differs.

A complete run manifest answers: which code ran, on which runtime, with which flags, using which tools, on what data, under what fault, with what workload, and measured under which definitions.

## 2. Distinguishing Configuration, Versions, and Results

Three categories of data must be managed separately yet linked by the same `test_run_id`:

| Category | Examples | Role |
|---|---|---|
| Configuration | JVM flags, heap size, GC, timeouts, retry policy, fault duration | Describes test execution conditions |
| Version/provenance | JDK build, tool versions, container digests, app commit, dependency lockfiles | Identifies exact components used |
| Result/evidence | p99, GC pauses, thread dumps, fault timeline, RTO/RPO, final status | Describes what happened |

Never record configuration post-run by guessing from current defaults. Snapshot the actual values passed into the process and verify the effective runtime values applied. Declared config can differ from effective config due to environment variables, command-line overrides, config servers, or framework defaults.

Store all of:

- Declared configuration.
- Effective configuration resolved after applying environment variables and overrides.
- Runtime facts captured from the process or platform.
- Values that could not be retrieved and the reason they are missing.

## 3. Recording Exact JDK/JRE Details

Recording only "Java 17" or "Java 21" is insufficient. Builds, vendors, and patch releases can differ in GC fixes, JIT behavior, TLS, container awareness, or diagnostic commands.

Java details to capture:

- Java vendor/distribution.
- Full runtime version and build number.
- JDK version used to compile and JDK/JRE used at runtime.
- `java.home`, executable path, and architecture.
- JVM implementation, VM name/version, and supported feature set.
- Effective JVM flags, including heap, GC, JIT, thread stack, and diagnostic options.
- Container awareness and resource limits visible to the JVM.
- Loaded modules/agents and their versions.

Example version capture:

```bash
java -version
javac -version
```

These two commands reveal the Java executable and compiler resolved on `PATH`. In CI, also save the executable path or image/toolchain reference to avoid cases where `java` and `javac` come from two different installations.

For a running process, use `jcmd` from a compatible JDK with appropriate attach permissions:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
```

These commands verify the actual runtime version, flags, and command line. Outputs may contain sensitive paths or arguments; filter/redact before archiving into artifacts. Never dump all system properties automatically without checking for secret exposure.

## 4. Saving JVM Flags and Effective Runtime Configuration

Flags can directly alter reliability test outcomes:

- `-Xms`, `-Xmx`: initial and maximum heap.
- `-Xss`: thread stack size.
- GC selection and GC tuning flags.
- `-XX:MaxRAMPercentage` or container-related limits.
- JFR recording settings and retention duration.
- GC logging, log rotation, and safepoint logging.
- JIT/compiler flags.
- `-D` system properties and framework configuration.
- Agents/profilers, Java native agents, and instrumentation.
- Timeout, retry, connection pool, worker pool, and queue limits.

Save the redacted command line and effective flag list from the JVM. For unrecognized, deprecated, or ignored flags, record startup warnings if emitted. A flag appearing in a launch script does not guarantee the JVM applied it.

Do not save only `JAVA_OPTS` files or deployment manifests. Values can be injected or overridden by wrappers, entrypoints, or platforms. Combine declared config with `jcmd VM.flags` and runtime facts to detect drift.

## 5. Versions and Configurations of Java Tools

Reliability testing uses multiple Java tools. Save versions, installation sources, checksums or image digests, and compatibility with the target JDK.

| Tool | Information to Save | Reproducibility Notes |
|---|---|---|
| `jcmd` | JDK build, executable path, command used | Use a tool compatible with the attached JVM |
| Java Flight Recorder | JDK/JFR version, recording profile, event settings, max age/size | Different recording profiles alter overhead and captured data |
| `jfr` CLI | JDK build, export/print options | Same recording may render differently across tool versions/options |
| `jstack` | JDK build, flags, and snapshot timestamp | Thread dumps are point-in-time snapshots; timing matters |
| `jstat` | JDK build, sampling interval, and options | Do not compare directly if interval/counter semantics differ |
| Async-profiler or other profilers | Tool version, native library, event mode, sampling rate | Can change CPU/memory overhead and sampling behavior |
| GC log parser | Parser version, format support, and command options | Older parsers may miss tags or misread new formats |
| Load generator | Version, plugins/modules, runtime, and workload file | Throughput/latency depend on generator and scheduling model |

If a tool ships with the JDK, record the JDK build and binary path. If installed standalone, save its own version. Never assume tool version equals app version.

## 6. Build Tool and Dependency Versions

Build tools and dependencies affect the artifact under test. Record:

- Maven/Gradle version and wrapper version.
- Plugin versions, compiler plugin, and test framework versions.
- Dependency lockfile or resolved dependency tree.
- Repository/mirror references and checksums of key artifacts.
- Build profile, compiler options, annotation processors, and generated-code versions.
- Build JDK and target bytecode version.
- Application artifact checksum or container image digest.

Use Maven Wrapper or Gradle Wrapper to pin build tools. For dependencies, enable lock/verification mechanisms and archive lock/checksum files. Avoid dynamic versions like `latest`, version ranges, or unpinned plugins when reproducible comparison is the goal.

Example capturing build tool versions:

```bash
./mvnw --version
./gradlew --version
```

Run only the command matching your project. Wrapper files and distribution URLs should live under source control; if distributions are downloaded, verify checksums per organizational policy.

## 7. Containers, Hosts, and Resource Limits

JVMs behave differently across CPU architectures, kernels, container runtimes, and resource limits. Save at minimum:

- OS distribution/version, kernel version, and architecture.
- Container runtime/orchestrator version.
- Container image digest, not only mutable tags.
- CPU requests/limits, memory requests/limits, and quotas.
- CPU throttling, NUMA/CPU sets if impactful.
- Filesystem/storage class, disk throughput, and ephemeral capacity.
- Network mode, DNS configuration, proxies, and network policies.
- Pod/node placement, zone/region, and failure domain.
- JVM container support flags or runtime detection.

When running in Kubernetes or similar platforms, save the resolved manifest and pod/node details at test time. A Pod spec in the repository is insufficient if admission controllers, autoscalers, or platforms inject different values.

Do not expose node names, IPs, or sensitive internal metadata outside authorized artifact scopes. Replace them with approved stable identifiers as long as run topology remains linkable.

## 8. Pinning Dependency Versions and Topology

Dependencies must be identified precisely, not merely by service name:

- Database engine/version, configuration profile, and replication topology.
- Broker version, protocol, partition count, and consumer configuration.
- Cache engine/version, cluster/shard topology, and eviction policy.
- Mock/stub service versions and response profiles.
- Proxy, service mesh, DNS resolver, and network emulator versions.
- TLS/library versions and certificate profiles without private keys.
- Schema versions, migration revisions, and event contract versions.

Record both versions and settings that govern failure modes: timeouts, retries, pool sizes, replication modes, persistence, durability, quorum, partition assignment, and retention.

If a dependency is a managed service that hides exact builds, save provider/service tier, region, API version, published maintenance windows, and an observed configuration snapshot. Mark unknown fields explicitly; never guess.

## 9. Saving Workloads, Seeds, and Input Data

A run cannot be reproduced without knowing how load was generated. Save:

- Workload definition and checksum.
- Open-loop/closed-loop model.
- Offered arrival rate, concurrency, ramp-up, steady-state, and ramp-down.
- Request mix, payload sizes, key distribution, and tenant distribution.
- Think times, pacing, timeouts, and retry policies.
- Test data fixture version, dataset size, and schema revision.
- Random seeds for data, request order, or fault scheduling if supported by tooling.
- Generator host/resource limits and worker counts.
- Achieved throughput, scheduling delay, and generator saturation.

Seeds reproduce pseudo-random choice sequences, but do not guarantee the entire distributed system replays in identical order. Thread scheduling, network timing, and external dependencies can still vary. Save both seeds and observed event timelines.

Never save sensitive production data as fixtures without approval and controls. Use synthetic or sanitized datasets with representative schemas and distributions. Save checksums/versions to detect dataset changes between runs.

## 10. Saving Fault Injection Plans and Actual Results

To reproduce failure modes, the manifest must describe both the plan and the faults that actually occurred:

- Fault type: process kill, network delay/loss, dependency error, CPU/memory pressure, or failover.
- Target identity/scope: service, instance, zone, dependency, or test namespace.
- Injector name/version and configuration checksum.
- Start condition, trigger, duration, intensity, and stop condition.
- Random seed if applicable.
- Actual start/end timestamps and event IDs.
- Fault verification results: observed packet loss, process exits, dependency status, or leader changes.
- Recovery actions and timestamp when the fault was removed.

Do not save merely `fault=network partition`. Save partition severity and scope, blocked paths, affected traffic directions, and verification method. An injector reporting success does not by itself prove the target experienced the fault.

If faults are adjusted mid-run, log changes with timestamps and the human/automation actor. Never overwrite the original config; keep both planned configs and the runtime mutation event log.

## 11. Defining a Stable Measurement Contract

When comparing multiple runs, use identical SLI/SLO definitions or explicitly record when definition versions changed.

A measurement contract should specify:

- Metric names, types, units, and label sets.
- Histogram buckets or percentile calculation methods.
- Sampling intervals and scrape/export intervals.
- Request population, denominators, and exclusion rules.
- Error classification and timeout semantics.
- Latency boundaries: client-side, server-side, or end-to-end.
- Clock sources, timestamp precision, and clock skew tolerance.
- Trace sampling rates and log filtering policies.
- SLO windows, targets, and burn-rate calculations if applicable.
- RTO/RPO start/end predicates and data reconciliation rules.

If a newer load generator uses different HDR histogram precision or alters percentile calculation, p99 across two runs may not be directly comparable. Record measurement tools and algorithms to prevent false regression conclusions.

## 12. Creating an Immutable Run Manifest

Each run should generate a manifest right before the workload starts. The manifest contains run ID, timestamps, app revision, toolchain, effective configuration, dependency topology, workload, fault plan, and measurement contract.

Once testing begins, never mutate the original manifest. Record runtime changes as separate events/overrides with timestamps, sources, and reasons. On completion, add a reference to final status and the artifact index, or create a closing manifest linked by hash to the initial manifest.

Suggested artifact structure:

```text
reliability-run-20261210-0042/
  manifest.json
  effective-config.json
  tool-versions.json
  dependency-topology.json
  workload/
    profile.yaml
    dataset-manifest.json
  faults/
    planned-faults.yaml
    fault-events.jsonl
  measurements/
    measurement-contract.yaml
    slo-summary.json
    raw-metrics.ndjson
  evidence/
    jfr/
    gc/
    thread-dumps/
    logs/
  final-status.json
  artifact-index.json
  checksums.sha256
```

Names and formats can adapt to your CI/provider. What matters is that all files point to the same `test_run_id` and the manifest specifies which files are required for the scenario.

## 13. Hashes, Checksums, and Provenance

Hashes verify whether an artifact/configuration changed between storage and handoff. Generate checksums for:

- Application binary/container image references.
- Tool binaries or container images.
- Workload/fault configurations.
- Dataset manifests or sanitized fixtures.
- Dependency lockfiles and measurement contracts.
- Raw evidence bundles and final manifests.

Example:

```bash
sha256sum workload/profile.yaml
sha256sum faults/planned-faults.yaml
sha256sum checksums.sha256
```

Exact hash commands depend on OS; on Windows you can use `Get-FileHash`. Store the algorithm and checksums in the artifact index. Checksums detect byte modifications, but do not prove who created the file. For stronger provenance, use manifest signatures, CI identity/attestation, or versioned/immutable storage per policy.

Never compute the checksum of a manifest file that embeds its own checksum in a circular loop. Separate the manifest payload from the signature/checksum envelope, or exclude the self-referential field.

## 14. Distinguishing Exact Reproducibility from Semantic Reproducibility

In pure Java unit tests or fixed-input benchmarks, exact inputs and configs can be reproduced tightly. In distributed systems, timing outcomes vary naturally due to schedulers, networks, garbage collection, host contention, and dependencies.

Define reproducibility tiers:

| Tier | Goal | Example |
|---|---|---|
| Exact input | Same binary, config, data fixture, and seed | Reconstruct identical test inputs |
| Environment pinned | Same JDK/tool/dependency/container digests and resource limits | Compare runs on a pinned toolchain |
| Scenario reproducible | Same workload/fault semantics and acceptance criteria | Repeat network delay within identical scope |
| Statistical reproducibility | Outcome distributions align across multiple runs | Compare p95/p99 and error rates across samples |

Never promise identical timestamps on a distributed run. Instead, define tolerances, repetition counts, confidence/quantiles, and sufficiently equivalent environment conditions.

## 15. Detecting Configuration Drift Between Runs

Before comparing two runs, generate a structured diff between their manifests:

- JDK vendor/build and JVM flags.
- App commit/image digest and dependency lockfile.
- Tool versions and profiler/collector settings.
- Container CPU/memory limits and host class.
- Dependency versions/topology/configurations.
- Workload rate, request mix, data size, and random seeds.
- Fault target, intensity, duration, and injector version.
- Metric definitions, sampling intervals, and histogram buckets.

Classify differences:

- **Expected change:** the experiment's independent variable, such as an intentionally tested JVM flag.
- **Controlled environment change:** planned JDK or database upgrade; requires a new baseline or separate analysis.
- **Unintended drift:** runner picked a different JDK, container tag shifted to a new image, or a dependency updated implicitly.
- **Unknown:** metadata is insufficient to determine differences.

Never merge runs with significant drift into a single trend without annotation. If a JDK patch or GC config changed, a shift in GC pauses may not be an application code regression.

## 16. CI/CD Integration

Pipelines should generate provenance automatically to reduce reliance on manual note-taking:

1. Resolve source commit, build artifact digest, and dependency lockfile.
2. Resolve JDK/toolchain and print versions to logs.
3. Snapshot redacted declared/effective configurations.
4. Record container image digests, resource limits, and dependency topology.
5. Snapshot workload, data fixtures, and fault plan.
6. Generate `test_run_id` and initial manifest before running.
7. Execute baseline, fault, and recovery per scenario.
8. Collect JFR/GC/thread/log/metric data per policy.
9. Record runtime overrides and fault events along a timeline.
10. Generate final status, artifact index, and checksums.
11. Upload bundle to durable storage and verify readback.

Build tools should be pinned via wrappers; containers should reference digests; dependencies should be locked; test scripts should be version-controlled. If the pipeline uses frequently changing runner images, record the runner image/build identity in the manifest.

Example pipeline pseudocode:

```yaml
steps:
  - name: Capture toolchain
    run: capture-java-tool-versions
  - name: Resolve effective config
    run: export-redacted-runtime-config
  - name: Create run manifest
    run: create-manifest-with-run-id
  - name: Run reliability experiment
    run: execute-workload-and-fault-plan
  - name: Collect evidence
    run: export-jfr-gc-logs-metrics-and-status
    when: always
  - name: Verify artifact bundle
    run: validate-index-and-checksums
    when: always
  - name: Upload evidence
    run: upload-immutable-run-bundle
    when: always
```

This is CI-provider-neutral pseudocode, not an immediately runnable config file. Map `when: always` and upload semantics to your actual platform, and verify cancellation/crash behavior.

## 17. Securing Configurations and Artifacts

Configuration snapshots can contain secrets: database passwords, API tokens, private endpoints, certificate paths, or environment-injected credentials. Never dump all environment variables verbatim.

Safe practices:

- Use an allowlist of needed variables instead of dumping the full environment.
- Redact secrets/tokens/passwords/cookies/private keys before writing artifacts.
- Preserve variable names and needed metadata while replacing sensitive values with a stable marker.
- Avoid putting credentials on command lines where process listings/logs can leak them; use secret managers or platform-safe files/descriptors.
- Restrict read access to manifests and raw diagnostics by project/role.
- Encrypt in transit and at rest per policy.
- Enforce retention limits on raw configs and evidence; delete on approved schedules.
- Audit downloads/sharing of sensitive artifacts.

Redaction must not break comparability. For example, replace secrets with `REDACTED` and record a non-sensitive secret version/reference so you know whether two runs used the same secret revision, if policy permits.

## 18. Practical Example: Comparing GC Behavior After a JDK Upgrade

A Java service runs a reliability soak test before and after a JDK patch upgrade. The team wants to check whether p99 latency and GC pauses changed.

**Before running:** store app commit/image digest, JDK vendor/build, heap/GC flags, container limits, workload profile, dataset seed, JFR settings, GC logging flags, load generator version, and measurement contract. Record dependency versions/topology.

**Baseline:** run the same workload with sufficient warm-up and steady-state duration. Collect JFR, GC logs, CPU/heap, p95/p99, throughput, error rate, and generator scheduling delay. Save the manifest with checksums.

**Post-upgrade run:** change only the targeted JDK build. Keep workload, app binary, flags, dependencies, resource limits, and tool versions identical if compatible. If a new JDK forces flag or profiler changes, document that as an additional variable.

**Comparison:** diff manifests before reading results. Compare GC pause distributions, allocation rates, CPU, p99, throughput, and error budgets. Repeat multiple times if variance is high; never draw conclusions from a single run.

If the load generator version differs or histogram buckets changed, two p99 values cannot be compared directly without normalizing measurement. If container CPU limits differ, throughput and GC scheduling can shift independently of the JDK.

## 19. Sample Run Manifest

```yaml
reliability_run:
  test_run_id: reliability-run-20261210-0042
  source:
    commit: approved_commit_sha
    application_image_digest: sha256:approved_digest
    dependency_lockfile_sha256: approved_checksum
  java:
    vendor: approved_distribution
    runtime_version: full_runtime_build
    compiler_version: full_compiler_build
    executable_reference: pinned_toolchain_path_or_image
    jvm_flags_sha256: approved_checksum
    gc_configuration: approved_gc_profile
  tools:
    jcmd_version: same_jdk_build_or_recorded_version
    jfr_settings: approved_recording_profile
    profiler_version: pinned_version_or_not_used
    load_generator_version: pinned_version
    fault_injector_version: pinned_version
  platform:
    os_kernel: recorded_kernel
    architecture: recorded_architecture
    container_image_digest: sha256:approved_digest
    cpu_limit: approved_cpu_limit
    memory_limit: approved_memory_limit
  dependencies:
    database_version: recorded_version
    broker_version: recorded_version
    cache_version: recorded_version
    topology_revision: approved_revision
  workload:
    profile_sha256: approved_checksum
    dataset_revision: approved_fixture_revision
    random_seed: recorded_seed
    offered_rate: approved_rate
  fault:
    plan_sha256: approved_checksum
    injector_profile: approved_profile
    actual_fault_events: artifact_reference
  measurement:
    contract_version: approved_version
    histogram_definition: approved_definition
    sampling_interval: approved_interval
  evidence:
    artifact_index: artifact-index.json
    checksums: checksums.sha256
```

`approved_*` placeholders mark where real values belong, not defaults. Never store secrets in manifests. If a field is unavailable, record `unknown` or `not_exposed` with a reason rather than guessing.

## 20. PASS, FAIL, and INCONCLUSIVE

**PASS** when:

- Manifest is created pre-run and linked to the exact `test_run_id`.
- JDK, toolchain, app artifacts, dependencies, and platform are sufficiently identified per scenario requirements.
- Effective config and runtime facts are snapshotted and properly redacted.
- Workload, data fixtures, seeds, fault plan, and measurement contract have versions/checksums.
- Fault events and runtime overrides are logged along a timeline.
- Artifact index/checksums are valid and bundles can be read back.
- Differences between runs are detected and classified prior to comparison.

**FAIL** when evidence shows test requirements were violated—for instance, out-of-policy tool version drift, effective config differing from approved config, fault intensity differing from target, or reliability outcomes breaching SLOs. If the test's goal is verifying provenance, missing mandatory manifests or checksums also constitute `FAIL`.

**INCONCLUSIVE** when actual toolchain/runtime cannot be determined, independent data sources are missing, collectors failed, or the environment changed uncontrollably, invalidating comparison—with no other violation verified.

Do not declare `PASS` solely because a manifest file exists. Verify manifest values match actual runtime facts and referenced artifacts are retrievable.

## 21. Common Mistakes

- **Recording only major JDK version.** Misses vendor, patch, build, and compiler/runtime mismatches.
- **Using mutable container tags.** Same tag pointing to a different image digest.
- **Not pinning build tools/plugins/dependencies.** Builds may resolve different artifacts on later runs.
- **Saving scripts instead of effective config.** Runtimes may receive platform or environment overrides.
- **Not recording tool versions.** JFR/parsers/load generators alter collection or metric calculations.
- **Not saving workloads and seeds.** Request mixes or fault schedules cannot be reproduced.
- **Not verifying actual faults.** Injector reports success while target never experienced the fault.
- **Not saving the measurement contract.** p99, error rates, or SLOs across runs may use different definitions.
- **Dumping the entire environment.** Artifacts accidentally leak secrets.
- **Editing manifests after running.** Destroys original runtime mutation history and provenance.
- **Expecting byte-identical distributed runs.** Ignores inherent variance; compare statistically and semantically instead.
- **Comparing drifted runs without notation.** Draws wrong conclusions about regressions or improvements.

Storing configurations and tool versions for reproducibility turns reliability test outputs into explainable, comparable evidence. Pinning JDKs/toolchains/dependencies, snapshotting effective configurations, versioning workloads/fault plans, defining measurement contracts, and checksumming artifacts enable teams to separate application changes from environment changes. For distributed systems, sound reproducibility also requires recording timelines and accounting for controlled variance; what matters is sharing the same test contract, data sources, and provenance sufficient to re-verify SLIs/SLOs, failover, and recovery conclusions.
