# Upgrades and Deployment

## Phased Rollout, Observability, and Rollback Readiness

Upgrading the JDK in production is an operational change, not merely changing a Java installation path. A new JDK release can alter library behavior, TLS/providers, locales, GC, JIT, container sizing, logging, and how monitoring agents observe the JVM. The safe rollout strategy is **measure a baseline, change one dimension at a time, roll out in small cohorts, observe with a consistent signal set, and keep previous artifacts ready to roll back**.

Within JDK 27, use current built-in tools such as Java Flight Recorder (JFR), `jcmd`, JVM Unified Logging (`-Xlog`), `jdeps`, and the Migration Guide. JFR and `jcmd` are diagnostic tools integrated into the JDK; Unified Logging is the current JVM logging mechanism. Do not rely on legacy GC/logging flags superseded by `-Xlog`.

### 1. Principles for Deploying a JDK Upgrade

A solid rollout answers four questions before sending traffic to the new build:

1. **What exact dimension is changing?** JDK runtime, compiler/toolchain, libraries, GC flags, container base image, OS, or application code?
2. **How do we know the new version is healthy?** Business metrics, latency, errors, JVM resources, GC, threads, and logs with a comparable baseline.
3. **When do we pause or roll back?** Quantitative thresholds, designated decision owners, and a rehearsed rollback procedure.
4. **Which exact artifact is running?** Digest, source commit, JDK build, dependencies, build configuration, and provenance identifying the deployed binary.

Principles to apply:

- Keep a single built artifact and promote that exact artifact through staging, canary, and production; do not rebuild a separate binary per environment.
- When isolating runtime impact, run the exact same artifact on the old JDK and the new JDK. Changing JDK, source code, dependencies, and GC flags simultaneously makes root-cause analysis hard if a regression occurs.
- Do not tune GC merely because the new JDK has a different collector or default. Measure first under representative workload, then adjust one small flag group backed by a clear hypothesis.
- Slice rollouts by instance, zone, region, or traffic percentage. Always retain an old-JDK baseline control group running concurrently.
- Expand only after the canary has processed sufficient representative traffic and crossed critical cycles such as peak hours, batch jobs, or scheduled tasks.
- Prepare rollback for both binary/runtime image, configuration, and routing; verify backward data compatibility before starting.

### 2. Do Not Change Multiple Dimensions Simultaneously

An upgrade often involves multiple components that can change independently. Document each dimension and planned sequence:

| Change Dimension | Example | How to Isolate Impact |
|---|---|---|
| JDK runtime | JDK 23 to JDK 27, or changing vendor/build | Run the same artifact on the new runtime; keep app config, GC flags, and container base image unchanged if possible. |
| Compiler/toolchain | Switching compiler JDK or `--release` | Execute as a separate change; compare bytecode, tests, and artifact digests. |
| Dependencies/frameworks | Upgrading frameworks, JDBC drivers, agents, logging libraries | Upgrade separately by dependency group; consult vendor compatibility matrices. |
| GC/heap flags | Changing collector, `-Xms`, `-Xmx`, pause goals | Keep runtime/app fixed; measure allocation, pauses, throughput, and RSS before/after. |
| Container/OS | Base image, libc, architecture, cgroup limits | Keep JDK and application artifact fixed when validating image/OS changes. |
| Application code/config | Refactors, feature flags, timeouts, pool sizes | Do not bundle with JDK migration unless mandatory; if coupled, isolate rollout via feature flags or a separate release. |

Example two-step plan:

1. **Step A – runtime-only:** keep the JAR/application container layer, dependencies, GC flags, and business configuration unchanged; change only the JDK runtime. Compare against the old cohort.
2. **Step B – build/toolchain:** once runtime-only stabilizes, switch compiler/build tools or upgrade required dependencies; produce a new artifact and run a separate rollout.

If the new JDK strictly requires a new dependency to start, record that dependency as a prerequisite and make it an independently testable change. Do not bundle unrelated changes into the same rollout window.

### 3. Establishing a Pre-Upgrade Baseline

The baseline is data from the current version under representative load. Collect at least:

| Category | Signals to Record | How to Compare |
|---|---|---|
| Business | Requests/s, job throughput, successful transactions, queue lag, batch completion time | Normalize by traffic volume or records processed. |
| Reliability | HTTP 5xx, exceptions, timeouts, retries, failed jobs, restarts/OOMs | Compare rates across identical request types and time windows. |
| Latency | p50, p95, p99, maximum; latency per endpoint or job type | Compare percentiles, not averages alone. |
| CPU | Process/container CPU, throttling, run queue | Normalize by requests/s and CPU limits. |
| Memory | Heap used/committed/max, RSS/container memory, direct/native memory, allocation rate | Track trends and headroom, not just instantaneous snapshots. |
| GC | Pause count/duration, pause percentiles, allocation pressure, Full GCs, concurrent cycles | Compare per workload and active collector. |
| Threads/concurrency | Live/daemon/virtual thread counts, blocked threads, pool queues, rejected tasks | Check saturation and concurrency behavior shifts. |
| JVM/startup | Startup time, class loading, JIT warmup, warnings, agent initialization | Compare cold start and steady state separately. |

Record timestamps, build versions, JDK vendor/version/build, OS/architecture, CPU/memory limits, container image digests, flags, dependency sets, and traffic profiles for the baseline. Without recording these factors, an environmental shift may be misattributed to the JDK.

The baseline should cover both normal and peak periods. For services with nightly batches, periodic jobs, reports, or queue consumers, measure those cycles before declaring a rollout successful.

### 4. Pre-Canary Compatibility Checks

The JDK 27 Migration Guide recommends running the application on the new JDK first before recompiling, updating third-party libraries, recompiling where needed, and running `jdeps` to locate internal API dependencies. This is an iterative process: merely starting does not mean all behavior matches the older release.

Compatibility checklist:

- **Application and bytecode:** run unit, integration, contract, serialization/deserialization, reflection, module access, and class-loading tests.
- **Third-party libraries:** verify versions supporting the target JDK; pay attention to frameworks, ORMs, JDBC drivers, HTTP clients, logging, metrics, tracing, bytecode enhancers, agents, and application servers.
- **JDK internals/deprecations:** run `jdeps -jdkinternals` on relevant JARs/classes; address internal APIs and deprecated/for-removal warnings.
- **JVM options:** review GC, JIT, module access, security, logging flags, and obsolete/removed options. Do not keep legacy flags simply because previous JVMs ignored warnings.
- **Security/network:** test TLS handshakes, ciphers/protocols, truststores/keystores, certificate chains, providers, proxies, and DNS.
- **Locale/time:** check date formatting, currencies, timezones, charsets, collation, and i18n data; results may shift with updated JDK locale data.
- **Native integration:** check JNI/JNA, native libraries, profilers/monitoring agents, architecture, and image libc.
- **Containers:** verify the JVM sees accurate CPU/memory limits; monitor RSS and native memory rather than heap alone.
- **Build and deployment:** verify toolchains, runtimes, test runners, startup scripts, health probes, and image entrypoints use the intended JDK.

Example scanning for JDK internal API dependencies:

```bash
jdeps -jdkinternals build/libs/application.jar
```

Do not treat `--add-exports` or `--add-opens` as permanent default solutions. When needed temporarily, document the module/package, rationale, owner, and removal deadline; prefer supported public APIs.

### 5. Preparing JVM Observability on JDK 27

Use a unified signal set across old and new builds. JFR records time-series JVM events including thread samples, lock profiles, and GC details. `jcmd` sends diagnostic commands to a running JVM. Unified Logging provides a common logging framework for GC and JVM subsystems.

#### 5.1 JVM Unified Logging and GC

On modern JDKs, use `-Xlog` to configure GC logs. Example configuration with rotation:

```bash
java \
  -Xlog:gc*=info:file=/var/log/app/gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar application.jar
```

When investigating G1 details, temporarily raise log verbosity within a controlled window:

```bash
-Xlog:gc*=debug
```

Do not enable high-verbosity logging indefinitely without assessing log volume and overhead. Legacy flags such as `-XX:+PrintGCDetails` and `-XX:+PrintGC` were replaced by Unified Logging; do not put them into new configs.

GC signals to compare:

- Pause time and pause distribution (p50/p95/p99 if tooling aggregates them).
- Total stop-the-world time and pause count per fixed request volume.
- Allocation rate, promotion/old-generation occupancy, and heap growth rate.
- Whether concurrent cycles keep up with allocation.
- Full GCs, evacuation failures, humongous allocations, and signs of insufficient heap headroom.
- RSS/container memory vs. committed heap; native memory can grow even if heap stays constant.

Do not conclude GC improved solely from fewer collections. One collector may perform more shorter collections while improving latency; another may yield higher throughput with longer pauses. Evaluate against SLOs and real workloads.

#### 5.2 Using `jcmd` to Inspect Processes

`jcmd` is the diagnostic tool recommended by Oracle in place of older utilities like `jstack`, `jinfo`, and `jmap` in many situations. Run it on the same host and under the same effective user/group that launched the JVM.

```bash
# Identify Java processes
jcmd -l

# Inspect JVM version, command line, and flags
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags

# Inspect heap and threads
jcmd <pid> GC.heap_info
jcmd <pid> Thread.print
```

Do not continuously trigger heap dumps or class histograms on canaries just to gather baselines. These diagnostic actions can consume significant resources and capture sensitive data; invoke them only with a clear investigation goal, authorization, and adequate storage.

#### 5.3 Recording JFR

JFR is built into the JVM. The `default.jfc` template collects core data at low overhead; `profile.jfc` captures finer detail with potentially higher overhead. Start with default for routine observation; use profile in short diagnostic windows when deep analysis is required.

Example two-minute profile recording:

```bash
jcmd <pid> JFR.start name=JdkCanary settings=profile duration=2m filename=/var/log/app/jdk-canary.jfr
```

Check active recordings:

```bash
jcmd <pid> JFR.check
```

Files can be inspected with JDK Mission Control (JMC) or printed using the `jfr` command-line tool. JMC is a separate tool not included in standard JDK installations. Control access permissions, retention, and sharing of JFR files because recordings may contain sensitive operational data.

### 6. Defining Health Signals and Decision Thresholds

Do not apply a single generic latency, CPU, or GC threshold to every service. Thresholds must come from SLOs, error budgets, baselines, and verified capacity. Before starting canary, write down **GO**, **HOLD**, and **ROLLBACK** criteria.

| Signal | GO – Proceed | HOLD – Pause Expansion | ROLLBACK – Revert to Old |
|---|---|---|---|
| Error rate / 5xx | Within SLO and no worse than baseline beyond allowed margin | Unusual increase not yet breaching rollback threshold; analyze | Breaches pre-defined threshold or rapidly burns error budget. |
| Latency p95/p99 | Stable under load and within SLO | Persistent increase on an endpoint/request group | Breaches SLO or triggers timeouts/cascading failures. |
| Throughput | Handles load equivalent to old build | Slight drop or insufficient traffic sample | Fails expected load; backlog climbs continuously. |
| CPU / memory | Adequate headroom without abnormal upward trend | Throttling/RSS/heap rise needs verification | OOM, restart loop, saturation, or breaches safety ceiling. |
| GC / JFR | Pauses, allocation, and Full GCs match baseline/SLO | Elevated GC pressure or lock contention needs investigation | Pauses/Full GCs disrupt service or breach error thresholds. |
| Business correctness | Metrics, records, and business outcomes match | Unscoped discrepancy detected | Data corruption, duplicate/lost transactions, or severe calculation errors. |
| Compatibility | No new TLS, provider, class-loading, or agent errors | Minor warnings/errors requiring impact triage | Startup failure, linkage/security regression, or loss of critical integration. |

Every threshold requires a measurement window and minimum sample size. For example, a low-traffic endpoint should not trigger rollback from a single slow request; conversely, severe data or security defects do not wait for statistical windows before halting rollout.

Separate canary issues from system-wide issues using the control group. If both old and new cohorts degrade together, a shared dependency, traffic spike, or infrastructure issue is likely; if only the new cohort degrades, suspicion on the JDK/runtime change rises.

### 7. Phased Rollout

A sample rollout may use the following stages. Traffic percentages are illustrative; choose based on isolation boundaries, system scale, and request volume needed for statistical confidence.

| Stage | Scope | Actions | Promotion Gate |
|---|---|---|---|
| 0. Preparation | No production traffic | Lock baseline, compatibility matrix, artifact digest, provenance, rollback package, and runbook. | Tests and artifact checks pass; rollback rehearsed. |
| 1. Lab/staging | Isolated environment | Run smoke, integration, load, soak, batch, and security tests on the exact planned JDK/image. | No blockers; metrics within thresholds. |
| 2. Shadow/dark launch | One instance or mirrored non-mutating traffic | Compare responses/metrics; avoid duplicate side effects when replaying requests. | No unexplained business discrepancies. |
| 3. Small canary | One instance/zone or ~1% traffic | Keep old cohort as control; watch startup, errors, latency, GC, JFR, and logs. | Sufficient samples, within thresholds, passed representative load window. |
| 4. Expansion | E.g., 5% → 25% → 50% | Increase one step at a time; hold observation intervals and compare against control group. | Each tier meets GO criteria before advancing. |
| 5. Completion | 100% traffic | Monitor post-rollout, confirm batch/scheduled jobs, remove canary controls per change plan. | Zero dirty alerts; stability proven across peak cycles. |

Where possible, deploy canaries by zone or instance so traffic shifts back rapidly to the old cohort. Do not delete the old cohort or old artifacts immediately upon reaching 100%; keep them throughout the agreed rollback window.

### 8. Shadow Traffic and Correctness Verification

Shadow traffic helps compare behavior without returning the new build's responses to users. However, never blindly dispatch mutating requests to both versions.

- For read-only requests, compare status codes, response shapes, business outputs, and latency.
- For mutating requests, use cloned data, sandboxes, or side-effect suppression; never duplicate transactions, emails, payments, or messages.
- Strip or mask sensitive data before storing request/response pairs for comparison.
- Predefine which fields are allowed to differ, such as timestamps, generated IDs, or non-deterministic ordering.
- Verify both output payloads and side effects such as emitted events, message queues, cache invalidations, and audit logs.

For applications handling money, quantities, time, or critical records, correctness gates rollout independently of latency. A faster new build producing incorrect data must be stopped.

### 9. Preparing Rollback Before Deployment

Rollback is viable only if old artifacts, configurations, and routing paths remain ready. Before canary, prepare:

1. **Immutable old artifacts:** store images/JARs by digest; never overwrite released tags or versions.
2. **Ready old runtime:** keep the old JDK image and a known-working launch path.
3. **Versioned configuration:** store flags, environment variables, secret references, JVM options, pool sizes, and feature flags per release.
4. **Routing:** ability to drain traffic off the canary or revert the deployment to the previous revision.
5. **Database compatibility:** schema changes must follow expand/contract; the old application version must still read/write the schema throughout the rollback window.
6. **Data recovery:** backups/restores, replay, or compensating actions if incompatible data migrations occur.
7. **Decision owners:** designate incident commander, rollback operator, post-rollback health verifier, and communication channels.
8. **Rehearsal:** practice rollback in staging, measure recovery time, and verify the old version actually serves traffic.

Never assume reverting the container image's JDK is sufficient. If the rollout ran breaking database migrations, wrote data in a new format, or emitted incompatible messages, the old binary may fail. Avoid destructive schema migrations within the same JDK upgrade window; use expand/contract across independent releases.

### 10. Rollback Criteria and Execution

Roll back immediately upon predefined critical failures, such as:

- Data corruption, lost transactions, duplicate side effects, or security breaches.
- Startup/readiness failures on the new cohort or restart/OOM loops.
- Error rates, latency, or throughput breaching approved rollback thresholds.
- GC pauses/Full GCs, RSS, or CPU saturation causing SLO failure.
- Dependency/agent/TLS/provider incompatibilities breaking essential capabilities.
- Inability to identify running artifacts/configurations or loss of observability needed for decisions.

Rollback runbook:

1. Stop increasing traffic and lock further promotion steps.
2. Record timestamp, release ID, artifact digest, JDK build, config version, and relevant metrics/logs.
3. Shift traffic off the canary; if failures spread, halt the entire new deployment.
4. Redeploy the known-good artifact/image with its matching configuration version.
5. Verify actual runtime, readiness, error rates, latency, queue lag, and business correctness.
6. Inspect data/side effects produced during the canary; execute reconciliation or compensating actions if required.
7. Retain logs, JFR, GC logs, deployment events, and provenance for post-incident investigation.
8. Do not retry rollout until root cause, remediation, and a fresh verification plan exist.

If signals are ambiguous, use HOLD: freeze current traffic share, gather additional evidence, and halt promotion. Never turn HOLD into continuing rollout merely because no red alert fired.

### 11. Artifact Provenance: Knowing Exactly Where a Binary Was Built

Every deployed artifact should be linked to build origin evidence. Provenance verifies which source, dependencies, and builder produced an artifact, aiding reproducibility and incident response.

At minimum, record:

| Field | Example Information |
|---|---|
| Source identity | Repository URI, commit SHA, tag/release, and working tree status. |
| Artifact identity | SHA-256 of JAR/image, registry/repository, immutable version or digest. |
| Builder identity | CI system, runner image, workflow/pipeline revision, build invocation ID. |
| JDK build | Vendor, `java -version`, `javac -version`, build number, architecture. |
| Build configuration | Maven/Gradle version, wrapper checksum, compiler `--release`, JVM/build flags, environment. |
| Dependencies | Lockfile, resolved dependency coordinates and checksums; SBOM if generated by pipeline. |
| Output | Artifact digest, container image digest, generated SBOM/attestation. |
| Deployment | Environment, rollout revision, config digest, timestamp, and deployer/approver. |

Do not record only mutable tags like `app:latest` or `jdk:27`. Tags can be repointed to other images; use immutable digests to identify the exact running image. When promoting from staging to production, promote the exact same tested artifact digest.

SLSA Build Provenance/in-toto attestations can standardize build metadata. In this model, `subject` identifies output artifacts; `buildDefinition` describes build type and parameters; `resolvedDependencies` records resolved dependencies; `runDetails.builder` identifies the builder and run metadata. Attestations should be signed and verified against a trusted builder identity before deployment.

Example internal deployment manifest (abbreviated; does not replace signed attestations):

```yaml
release: orders-api-2026.11.29.3
source:
  repository: https://git.example.invalid/platform/orders-api
  commit: 7f2c9a4d...
artifact:
  image: registry.example.invalid/orders-api@sha256:abc123...
  jarSha256: 9d8e7f...
builder:
  pipeline: java27-production-build
  invocationId: build-184291
  jdkVendor: Example JDK Distribution
  jdkVersion: 27.0.1+4
  buildTool: Gradle 9.x
  compilerRelease: 27
dependencies:
  lockfileSha256: 51b0...
  sbom: artifacts/orders-api.cdx.json
runtime:
  jdkImage: registry.example.invalid/jdk-runtime@sha256:def456...
  jvmOptionsDigest: 12ac...
deployment:
  configRevision: orders-api-prod-142
  rollout: canary
```

These values illustrate structure only; substitute your system's real URIs, digests, and versions. Never store secrets, tokens, or credentials in manifests/provenance. Keep attestations alongside artifacts and verify digests before rollout.

### 12. Tracking Actual JDK and Runtime on Every Instance

A rollout can accidentally mix multiple JDK builds if nodes, containers, or launchers diverge. At instance startup, log/emit non-sensitive metadata:

- `Runtime.version()` or `java -version` output.
- Vendor/build/runtime image digest.
- Artifact version and commit SHA.
- Allowed non-sensitive JVM input arguments and GC/heap configuration.
- Host/architecture/container resource limits.

Use `jcmd <pid> VM.version`, `VM.command_line`, and `VM.flags` to inspect live processes. Do not log secrets accidentally passed in JVM arguments or environment variables. Dashboards must segment by JDK build and artifact digest so canary metrics are never blended with baseline metrics.

### 13. Do Not Guess-Tune GC When Changing JDKs

A new JDK can change collector implementations, ergonomics, or defaults. If using G1, JDK 27 docs recommend starting with default settings and adjusting pause-time goals or heap sizes only when measurements demonstrate a need. When switching collectors, remove legacy collector-specific flags first and re-measure.

Investigation workflow:

1. Collect GC logs and JFR from baseline and canary under matching workloads.
2. Inspect allocation rate, heap occupancy, pause distribution, Full GCs, and RSS.
3. Distinguish application allocation pressure from heap/collector configuration.
4. Formulate a specific hypothesis, such as insufficient heap headroom or elevated allocation.
5. Adjust one small flag group in a separate canary; compare with baseline.
6. Keep the change only if it improves SLOs without harming throughput, memory headroom, or cost.

Do not simultaneously alter `-Xms`, `-Xmx`, pause goals, young generation size, and collector in one pass. If metrics worsen, you will not know which parameter caused it.

### 14. Archiving Evidence After Each Stage

Each rollout stage transition should produce a record containing:

- Release ID, artifact digest, JDK build, and configuration revision.
- Traffic/instance scope, start-end timestamps, and observed request/job counts.
- Baseline/canary dashboard snapshots, SLO/error budget status, and GO/HOLD/ROLLBACK decision.
- Application/JVM logs, GC logs, JFR recordings if captured, deployment events, and incident tickets.
- Decision maker, operator, and notes on environmental differences.

Retain data per retention policy and protect JFR/log files from unauthorized access. Store just enough to investigate, respect data policies, and never place payloads/secrets into metric labels.

### 15. Example JDK 27 Runtime Upgrade Runbook

Condensed runbook for a service running stably on an older JDK:

**Before rollout day**

1. Lock baseline over at least one representative load cycle.
2. Run compatibility checks, `jdeps -jdkinternals`, tests, and load/soak tests on JDK 27.
3. Build artifact once; store digest, SBOM, and provenance; verify image/runtime JDK.
4. Prepare old deployment revision, old config, rollback route, and confirm backward-compatible schemas.
5. Rehearse rollback and verify dashboards/alerts function.

**During rollout**

1. Route one instance/zone into canary; keep old cohort as control.
2. Check startup metadata, readiness, 5xx, latency, throughput, CPU, RSS, heap, GC, and queue lag.
3. Use JFR/JMC on abnormal latency or contention; do not leave profile recordings running longer than needed.
4. Wait for sufficient requests and batch cycles; make GO/HOLD/ROLLBACK decisions against signed-off thresholds.
5. Expand traffic step by step; archive evidence and artifact/config revisions at each step.

**After rollout**

1. Monitor after reaching 100% and across scheduled jobs/peak cycles.
2. Confirm zero drift in JDK build, image digest, or config across instances.
3. Retain old artifacts and rollback path through the full rollback window.
4. Summarize metrics, warnings, GC/JFR findings, and follow-up tuning as separate changes.

### 16. Operational Checklist

- [ ] Quantitative baseline exists for matching workloads and a control group.
- [ ] Checked internal APIs, deprecated/removed APIs, dependencies, agents, TLS, locales, native integration, and containers.
- [ ] Separated runtime upgrade from compiler, dependency, GC tuning, and application changes.
- [ ] Artifact is built once, immutable, and identified by digest.
- [ ] SBOM/provenance or manifest can trace source, builder, JDK, and dependencies.
- [ ] Unified Logging, JFR strategy, `jcmd` access, and dashboards are in place.
- [ ] GO/HOLD/ROLLBACK defined per SLO, baseline, sample window, and owner.
- [ ] Canary receives representative traffic with an active control group and sufficient observation time.
- [ ] Database/schema/message compatibility allows rollback.
- [ ] Old artifacts/runtime/config remain ready; rollback was rehearsed.
- [ ] Every expansion step records artifact digest, JDK build, metrics, and decision.
- [ ] Rollout closes only after passing peak/batch cycles with zero unexplained regressions.

### Official References

- [Oracle JDK Migration Guide, Release 27](https://docs.oracle.com/en/java/javase/27/migrate/index.html)
- [Preparing for Migration — Oracle JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html)
- [Diagnostic Tools — Oracle JDK 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [The java Command and Unified Logging — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Garbage-First Garbage Collector Tuning — Java SE 27](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html)
- [SLSA Build Provenance v1.2](https://slsa.dev/spec/v1.2/build-provenance)
- [SLSA Verifying Artifacts v1.2](https://slsa.dev/spec/v1.2/verifying-artifacts)
