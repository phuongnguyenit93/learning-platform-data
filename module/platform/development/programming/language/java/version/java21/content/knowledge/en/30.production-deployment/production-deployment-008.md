# Canary Deployment, Compatibility Testing, and Rollback

Canary deployment is the practice of exposing a new application version to a small slice of production traffic before rolling it out to all users. For Java 21 services, this catches regressions early caused by code changes, JDK patches, runtime images, native libraries, configuration, or dependencies. If operational signals degrade, the deployment team can halt the rollout and shift traffic back to the stable version.

A canary is safe only when the old and new versions can coexist during the rollout, shared data remains compatible, and clear decision criteria exist. Rolling back a binary does not automatically undo database changes, emitted messages, written files, or side effects that have already occurred. Consequently, compatibility testing and designing reversible/forward-compatible changes are central to the deployment strategy.

## 1. What Problems Does Canary Deployment Solve?

A build that passes unit tests and staging can still fail under real traffic: request distributions may differ from expectations, production data is more varied, dependencies experience real load, TLS/certificates differ from test environments, or a rare code path gets exercised for the first time.

Canarying limits initial impact:

1. Deploy the new artifact alongside the stable version.
2. Route a small percentage of traffic to the new version.
3. Compare the canary's service quality against the stable version under equivalent conditions.
4. Expand traffic incrementally if all criteria pass.
5. Halt or roll back if regressions breach agreed thresholds.

```text
                    Ingress / traffic router
                              |
                 +------------+------------+
                 |                         |
             Stable pool                Canary pool
             version A                  version B
                 |                         |
                 +------------+------------+
                              |
                   Shared dependencies
              database / cache / message broker

       Increase canary traffic when all quality gates pass
       Halt rollout and shift traffic back to stable when a gate fails
```

Canarying limits the blast radius, yet does not guarantee catching every bug. A defect triggered only by a specific tenant, data shape, or scheduled job may not appear during the canary window. Combine production traffic observation with synthetic tests, contract tests, and representative data checks.

## 2. Distinguishing Canary, Rolling, and Blue-Green Deployments

These strategies can be combined, though they manage traffic and rollback differently:

| Strategy | Deployment mechanism | Strengths | Things to watch |
|---|---|---|---|
| Rolling update | Gradually replaces old instances with new instances | No need to maintain two full fleets long-term | Multiple versions coexist during rollout; compatibility between them is required |
| Blue-green | Provisions a parallel environment and switches traffic over | Fast traffic cutover; can revert to the old environment | Consumes resources for two environments; shared data may still have been modified |
| Canary | Shifts a fraction of traffic to the new version, then ramps up | Observes real traffic behavior with a small blast radius | Requires percentage-based routing and strong telemetry to compare cohorts |

A rolling update is not automatically a canary: if every new replica receives traffic immediately upon readiness without a small traffic cap and dedicated quality gates, it is simply batch instance replacement. Blue-green can also incorporate a canary by routing 1% of traffic to green before full cutover.

## 3. Prerequisites Before Enabling a Canary

Before sending production traffic to a new release, prepare:

- **Immutable artifact:** built, scanned, and tested image/JAR; record image digest, source revision, JDK vendor/version/build, and relevant config.
- **Stable baseline for comparison:** clearly identify the currently healthy artifact and how to shift traffic back to it.
- **Traffic routing:** ingress, gateway, or service mesh capable of splitting traffic by percentage or cohort; verify health checks and sticky sessions do not skew percentages.
- **Telemetry:** per-version/revision metrics for request rate, error rate, latency histograms, saturation, and business outcomes.
- **Quality gates:** pre-agreed thresholds and observation durations for advancing, pausing, and rolling back.
- **Data compatibility:** database schemas, messages, caches, sessions, and APIs usable concurrently by old and new versions.
- **Operational authority:** on-call engineers authorized to pause rollouts, adjust traffic, and execute rollbacks; tested runbooks.
- **Capacity:** sufficient capacity to run stable and canary simultaneously, including during rollback or traffic spikes.

Never start a canary if you cannot tell which version handled a request, separate metrics between the two versions, or restore traffic cleanly.

## 4. Designing Canary Stages

A typical rollout ramps traffic through steps such as 1%, 5%, 10%, 25%, 50%, and 100%. These are examples only; adjust percentages and stage count according to RPS, system sensitivity, tenant count, risk level, and rollback speed.

| Stage | New traffic (example) | Goal |
|---|---:|---|
| Pre-production | 0% production | Verify startup, smoke tests, integration, and migrations |
| Small canary | 1% | Confirm routing, startup, health, and critical errors |
| Expanded canary | 5–10% | Collect enough requests to evaluate latency, errors, and dependencies |
| Partial rollout | 25–50% | Confirm steady behavior under substantial load |
| Completion | 100% | Shift full traffic and continue post-deployment monitoring |

Do not advance stages merely because a fixed timer elapsed. Each step needs enough requests and time to observe relevant behaviors such as peak hours, scheduled jobs, or business cycles. At low traffic, 1% may yield too few samples; consider a representative cohort/tenant or raising the initial percentage based on risk assessment.

### Maintaining cohorts and fair comparisons

When possible, keep a given user/tenant cohort on one version throughout a session. This prevents a request from writing data on version A while the next request reads it on version B with differing semantics. However, sticky routing must be bounded so it does not unbalance load.

Compare canary and stable over the same time window, region, request types, and load profile. If the canary receives all heavy requests while stable handles light ones, direct latency comparisons are meaningless. Slice comparisons by endpoint, tenant tier, request class, or dependency to control for workload differences.

## 5. Building Quality Gates from SLIs and SLOs

Quality gates should rely on user-facing indicators and resource boundaries, not solely on CPU or process liveness.

| Category | Metrics to monitor | Signals to halt rollout |
|---|---|---|
| Availability | Request success rate, HTTP 5xx, business errors | Error rate breaches threshold or SLO burn rate worsens noticeably |
| Latency | p50, p95, p99 per endpoint/operation | Tail latency rises sharply versus stable or breaches SLO |
| Saturation | CPU, heap, GC pauses, threads/virtual threads, queue depth | Resources approach limits, queues climb continuously, or OOM occurs |
| Dependency | Connection pool waits, timeouts, retries, remote latency | Canary overloads dependencies or triggers retry amplification |
| Business | Payment success, order completion, data correctness | Business conversion drops or corrupt data appears |
| Runtime | Restarts, crashes, startup failures, JFR/GC signals | Canary crash-loops, throws runtime errors, or shows abnormal regressions |

Use both absolute thresholds and relative comparisons. For instance, error rate must neither exceed the SLO ceiling nor exceed stable by more than an allowed delta. A version might show a sharp relative jump in errors while still under an absolute cap on small samples; conversely, both stable and canary might breach an SLO together due to an external dependency outage.

### Setting thresholds and sample sizes before deployment

No single percentage threshold fits every system. The service team should define:

- Current error budget and SLOs.
- Stable baseline per request class.
- Maximum tolerable regression.
- Minimum request count required for a metric to be meaningful.
- Minimum observation window to cover traffic and dependency cycles.
- Automated halt thresholds and conditions requiring on-call confirmation.

At low traffic, a handful of errors can swing error rates dramatically. Examine sample sizes and confidence intervals, not percentages alone. For rare failures like payment errors or data loss, add synthetic tests, invariant checks, and reconciliation rather than waiting for the canary to gather statistical significance.

## 6. Checking Java 21 Runtime Compatibility

When changing a JDK patch, vendor build, or runtime image, validate multiple compatibility layers:

### Java version and bytecode

- Confirm artifacts are compiled with the right target—for example, `--release 21` when targeting Java 21.
- Run tests using the exact JDK vendor, version, and patch build being deployed.
- Check dependencies that require a higher class-file version or newer Java APIs than the target runtime.
- Verify modules, service providers, reflection, native libraries, and runtime-specific features.

`--release 21` constrains APIs and bytecode at compile time; it does not guarantee differences across vendors, providers, OSes, or runtime configs will not break. If a canary changes both the JDK patch and application code at once, diagnosing a regression becomes harder. When risk is high, separate them into two releases or hold one variable constant.

### Security providers, TLS, and certificates

JDK updates can change security policies, restricted algorithms, providers, CA certificates, or TLS behavior. Before canarying, check:

- TLS handshakes with actual dependencies.
- Certificate chains, hostname verification, truststores, and private CAs.
- Active cipher suites, signature algorithms, and key sizes.
- JDBC drivers, HTTP clients, message broker clients, and outbound TLS.
- Compatibility of any custom `Provider` or FIPS configuration.

Never fix handshake failures by disabling certificate validation or broadly relaxing security properties. Identify the security change and update certificates, algorithms, or configuration per policy.

### Timezones, locales, and runtime data

JDK updates can bundle updated timezone databases or locale data. Test time-sensitive workflows such as schedules, daylight saving transitions, expiration dates, database timestamps, and date/currency formatting. Do not assume all containers share identical OS tzdata or locale packages.

### Native libraries and runtime images

If the application uses JNI, FFM, fonts, compression, image processing, or native libraries, verify binaries match the OS, libc, and CPU architecture. Test on the exact final runtime image; passing on a full JDK on a developer workstation does not prove a custom runtime or distroless image has all required libraries.

## 7. Checking Compatibility Between Old and New Versions

During a canary, two versions can concurrently read/write databases, caches, and message brokers or invoke each other's APIs. Single-version compatibility is therefore insufficient; verify *N and N-1* compatibility throughout rollout and rollback.

### Database schema: expand-contract

A safe migration typically proceeds in stages:

1. **Expand:** add new columns/tables/indexes so the old version continues working; avoid dropping or repurposing old fields immediately.
2. **Deploy compatible code:** the new version reads old data and writes in a compatible format; if needed, perform controlled dual-writes temporarily.
3. **Migrate data:** backfill data in batches with checkpoints and resumability.
4. **Verify:** confirm new data is complete and no old replicas still depend on legacy fields.
5. **Contract:** only in a subsequent release, once no old consumers remain, remove old fields, indexes, or compatibility paths.

For example, when renaming `customer_name` to `display_name`, do not drop `customer_name` in the very first canary release. The new version can read `display_name` if present, fall back to `customer_name`, and backfill data per plan. Drop the legacy column only after all versions and consumers have transitioned.

Never assume rolling back application code rolls back DDL or data migrations. Many schema changes cannot be reversed safely once new data has been written.

### Message and event schemas

If the new version emits messages that old consumers cannot parse, a canary can break processing pipelines even while HTTP APIs appear healthy. Verify:

- Added fields have defaults or are optional per the schema contract.
- Old consumers ignore unknown fields gracefully.
- New enum values do not crash parsing in old consumers.
- Serialization formats and version headers remain compatible.
- Retries, dead-letter queues, ordering, and idempotency are preserved.

During mixed-version periods, favor additive, backward-compatible changes. If an incompatible format change is unavoidable, use versioning or an ordered rollout sequence between producers and consumers.

### APIs, caches, and sessions

- Verify API consumers/providers via contract tests; avoid changing field semantics or status codes unknown to older clients.
- Cache keys and serialized values must interoperate between versions; consider namespaced or versioned keys when formats change.
- Session affinity and session serialization must allow requests to continue on the other version, or routing must keep sessions pinned within a controlled cohort.
- Feature flags and configs must have safe defaults when the older version does not recognize a new flag.
- Background jobs and schedulers must not run redundantly across both fleets if not idempotent; use leader election, distributed locks, or a single-owner mechanism.

## 8. Pre-Canary Testing

A release test suite should include:

| Test type | Objective |
|---|---|
| Unit and component tests | Verify core business logic and branches |
| Integration tests | Test real databases, brokers, caches, HTTP clients, and providers |
| Contract tests | Verify consumer/provider and message schema compatibility |
| Migration tests | Run migrations against representative data copies and verify N/N-1 compatibility |
| Runtime compatibility tests | Run on the exact JDK vendor/build, OS, modules, and native libraries |
| Security tests | Verify TLS, certificates, crypto providers, file permissions, and secret access |
| Performance/load tests | Measure throughput, p95/p99, heap, GC, queues, and dependency waits |
| Smoke/synthetic tests | Verify critical business flows once instances become ready |
| Recovery tests | Test instance stops, restarts, rollbacks, and consumer/job recovery |

Tests must run against the digest-pinned production candidate image. If using a custom `jlink` runtime, run tests on that runtime rather than a full JDK.

### Additional checks for virtual-thread applications

If the service uses virtual threads on Java 21, also measure:

- In-flight request counts and tasks waiting on dependencies.
- Pinning events (`jdk.VirtualThreadPinned`) and stack traces on JDK 21.
- Queue/connection pool wait times and timeout counts.
- Cancellation behavior when clients disconnect.
- Thread dumps and JFR capture on the deployed image.

If upgrading runtimes to JDK 24+, interpret monitor-related pinning per JEP 491; do not use a JDK 21 pinning baseline to claim a regression on newer runtimes.

## 9. Step-by-Step Canary Rollout and Monitoring

A general workflow:

1. Build and sign the artifact; record image digest, JDK vendor/build, source revision, and SBOM.
2. Deploy the canary with enough replicas/instances to serve the planned traffic share.
3. Run startup/readiness checks and synthetic smoke tests before admitting live traffic.
4. Route a small traffic slice to the canary; tag metrics and spans with the release version.
5. Monitor quality gates and compare stable versus canary over the same time window.
6. If passing, step up traffic gradually; if failing, stop ramping and roll back or investigate.
7. Once 100% of traffic has shifted, continue monitoring across a window suited to the business cycle.
8. Retire the old fleet only after the rollback window closes and no consumers, jobs, or sessions require the old version.

### Example traffic-ramping plan

| Step | Stable | Canary | Gate before next step |
|---|---:|---:|---|
| 1 | 99% | 1% | Startup, smoke tests, critical errors, accurate routing |
| 2 | 95% | 5% | Sufficient request samples; errors/latency within limits |
| 3 | 75% | 25% | Dependencies and resources stable; business KPIs steady |
| 4 | 50% | 50% | Compare both cohorts under equivalent load |
| 5 | 0% | 100% | Complete rollout; continue post-deploy monitoring |

Percentages are illustrative only. With very high traffic, start lower; with low traffic, design a large enough cohort to test effectively. Never expand solely on a single passing smoke test.

## 10. Readiness, Liveness, and Graceful Shutdown

In container/orchestrator environments, health checks must accurately reflect application state:

- **Startup probe:** gives the JVM and application enough time to boot, load classes, connect to required dependencies, and finish initialization.
- **Readiness probe:** allows traffic only when the instance can serve requests. During shutdown or draining, readiness must switch to not-ready.
- **Liveness probe:** detects stuck processes that cannot self-recover; it should not fail merely because an external dependency is temporarily slow if restarting will not fix the cause.

During rollout or rollback:

1. Remove the instance from endpoint/traffic pools via readiness.
2. Stop accepting new requests and let active connections/requests drain within the termination grace period.
3. Close executors, connection pools, message consumers, and resources according to lifecycle order.
4. Flush required data/telemetry and exit the process.

In Java, use shutdown hooks or framework lifecycle hooks to invoke `ExecutorService.close()`/shutdown and close pools. Shutdown hooks must have bounded execution time; do not let unbounded blocking tasks prevent the process from exiting before the orchestrator sends `SIGKILL`.

## 11. When to Roll Back?

Rollback should trigger when evidence shows the new version causes regressions past agreed thresholds or elevates risk of data loss or security failure. Common triggers include:

- Error rate or SLO burn rate breaches the canary threshold.
- p95/p99 rises beyond acceptable bounds while stable shows no similar shift.
- Crash loops, startup failures, OOMs, or restarts spike markedly.
- Connection pools exhaust, timeouts/retries climb, and cascading pressure hits dependencies.
- Business invariants break, corrupted data is written, or transactions fail to complete.
- TLS/security provider regressions break connectivity to critical dependencies.
- Canary metrics or telemetry vanish, making it impossible to verify safety to proceed.

You do not need every metric to turn red simultaneously. A single severe data-integrity or security bug is enough to halt a rollout immediately, even if availability and latency look fine.

### Halting a rollout vs. rolling back

- **Pause:** stop increasing traffic share to gather more data or investigate.
- **Disable canary routing:** shift new traffic back to stable while keeping canary instances alive to grab logs/dumps if safe.
- **Binary rollback:** redeploy the known-good stable artifact.
- **Roll forward:** fix the defect and ship a new artifact when rolling back is unsafe or incompatible with altered state.

Pick the action based on failure type and data state. Do not destroy canary instances immediately if diagnostic evidence is needed, yet stop sending user traffic to a version known to be harmful.

## 12. Designing Safe Rollbacks

Rollback readiness must be built before release:

### Keep stable artifacts immutable

- Record image digest, JDK vendor/version/build, SBOM, and source revision of the stable version.
- Confirm the registry still retains the image and the cluster can pull that artifact.
- Never roll back using floating tags; use the verified digest.
- Maintain a runbook for shifting traffic and restoring replica counts/capacity.

### Databases and data

- Use expand-contract so old and new versions read/write compatibly during transition.
- Do not drop old columns, tables, or fields before the rollback window closes.
- Make backfills checkpointed, idempotent, and verifiable.
- For irreversible migrations, prepare roll-forward plans and backup/restore procedures before executing.
- Track what data the new version wrote; rolling back code does not convert newly written data back to the old format.

### Messages and side effects

- Ensure old consumers can read new messages during mixed-version windows, or keep producers emitting a compatible format.
- Handle already-emitted messages with clear schemas/versioning; never purge queues to "clean up" without business review.
- Operations like payments, emails, order creation, or external API calls require idempotency keys, deduplication, or reconciliation.
- Never assume rollback recalls emails, webhooks, transactions, or messages already dispatched.

### Feature flags and configuration

If a change can be toggled by a feature flag, decouple code deployment from behavior activation. Set safe defaults, restrict who can toggle flags, and log/audit flag changes. Flags do not replace schema or side-effect compatibility testing.

## 13. Example Rollback Runbook

A runbook must clearly name decision-makers, authorized commands/tools, target artifacts, and verification steps. Example workflow:

1. Declare rollout paused and record timestamp, release ID, and canary digest.
2. For severe issues, route canary traffic back to stable via the traffic router.
3. Verify stable has capacity to handle full traffic; if not, scale stable first or apply approved load shedding.
4. Stop consumers/jobs on the new version if they could keep writing data or publishing incompatible messages.
5. Deploy the stable artifact by known-good digest and verify readiness.
6. Run smoke tests and inspect error rates, latency, dependencies, and business invariants.
7. Confirm database/schema/message state remains compatible with stable; otherwise switch to the approved roll-forward or restore plan.
8. Preserve logs, JFR, thread dumps, metrics, and events for root-cause analysis.
9. Communicate status per organizational incident procedures and open follow-up actions before attempting another rollout.

Never run automatic database downgrades as a default part of rollback. DDL and data may already have been touched by the new version or other consumers; reversals must follow a dedicated migration plan.

## 14. Rehearsing Rollbacks and Verifying Recovery

An untested rollback is only an assumption. Before broad adoption, rehearse in staging or a production-like environment:

- Halt a canary mid-rollout and shift traffic back to stable.
- Verify stable has sufficient capacity when reclaiming full traffic.
- Verify readiness, connection draining, and graceful shutdown.
- Practice rolling back after a schema expand migration.
- Confirm old consumers read messages emitted by the new version during the compatibility window.
- Verify idempotency/reconciliation for side effects.
- Measure time from rollback decision until SLIs recover.
- Confirm the stable image digest still exists and can be pulled.

Set recovery time goals matching SLOs and blast-radius impact. After every real rollback or drill, update the runbook with steps that actually took time or required extra permissions.

## 15. Canary and Rollback Checklist for Java 21

- [ ] Stable and canary have clearly recorded artifacts, digests, and versions.
- [ ] Traffic router can split percentages and revert traffic to stable.
- [ ] Canary and stable are compared on equivalent workloads and cohorts.
- [ ] SLIs/SLOs, baselines, stop thresholds, sample sizes, and observation windows are defined.
- [ ] Per-release metrics track errors, latency, saturation, dependencies, and business outcomes.
- [ ] Tested on the exact production JDK 21 vendor/build and runtime image.
- [ ] Verified TLS, providers, CAs, timezones, locales, and native dependencies.
- [ ] Database migrations follow expand-contract and maintain N/N-1 compatibility.
- [ ] APIs, messages, caches, and sessions interoperate during mixed-version operation.
- [ ] Scheduled jobs/consumers do not double-run or cause unintended side effects.
- [ ] Readiness, liveness, startup probes, and graceful shutdown work properly.
- [ ] Stable artifact is retained by digest with capacity to reclaim full traffic.
- [ ] Rollback/roll-forward plans exist for schemas, messages, and side effects.
- [ ] Rollback has been rehearsed and recovery time measured.
- [ ] On-call owners, operator permissions, and runbooks are in place throughout rollout.

## References

- [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rolling updates, rollout status, pause/resume, and revision history.
- [Kubernetes Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): startup, readiness, and liveness probes.
- [Google SRE Workbook — Canarying Releases](https://sre.google/workbook/canarying-releases/): canary design, metric selection, analysis, and rollout decisions.
- [Google SRE Book — Release Engineering](https://sre.google/sre-book/release-engineering/): release processes, testing, rollouts, and reproducible artifacts.
- [OpenTelemetry Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/): counters, gauges, and histograms for SLI tracking.
- [OpenTelemetry Traces](https://opentelemetry.io/docs/concepts/signals/traces/): tracing requests across services and dependencies.
- [Java SE 21 Runtime Environment](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): runtime options and identifying the running JVM.
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444): the virtual thread model in Java 21 and operational considerations.
- [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): monitor-related pinning differences starting in JDK 24 when upgrading beyond Java 21.
