# Staged Rollout, Regression Monitoring, and Rollback Preparation

## 1. Why Not Upgrade the Entire System at Once?

Upgrading an application to Java 21 affects the runtime, build artifacts, dependencies, agents, garbage collectors, thread scheduling, and how the application interacts with the OS or external services. A bug may surface only on a rarely used endpoint, an overnight batch job, a specific payload shape, or under elevated traffic.

Staged rollout limits the blast radius, gathers evidence under real load, and halts deployment before issues spread. Each stage requires entry criteria, exit criteria, an owner, and a way back to a known-working version.

The objective is not merely getting a Java 21 JVM into production. You must prove the application maintains correctness, latency, throughput, stability, and operability under realistic conditions.

## 2. Pre-Deployment Preparation

Before release day, complete these items:

- Migration inventory covering all applications, jobs, dependencies, build plugins, Java agents, native libraries, and runtime images.
- Builds and tests running on the exact JDK 21 vendor/build planned for deployment.
- Baseline from the currently running version: throughput, p50/p95/p99 latency, error rate, CPU, RSS, heap, GC, queues, and downstream metrics.
- Smoke tests and integration tests covering critical business flows.
- Compatibility verified for data, database schemas, message formats, caches, and sessions between old and new versions.
- Legacy artifacts and configurations retained for rollback.
- Dashboards, alerts, logs, tracing, and permissions ready to observe individual instances/canaries.
- Rollout/rollback runbooks reviewed and operators trained to execute them.

Do not start a production rollout without knowing the exact artifact currently running, the exact artifact being deployed, and how to restore the prior version.

## 3. Isolating Variables for Easier Root-Cause Analysis

Changing the JDK, frameworks, executors, GC, dependencies, and major code structures all at once makes it hard to pinpoint which variable caused a regression. Split the migration into independently verifiable change groups.

| Change Group | Contents | Isolated Verification |
|---|---|---|
| Runtime | Running compatible artifacts on JDK 21 | Startup, integration, smoke, and runtime compatibility |
| Dependencies/plugins | Upgrading frameworks, drivers, test/build plugins | Dependency tests, integration tests, and compatibility evidence |
| Code migration | New APIs, language features, or behavior | Unit tests, contract tests, and semantic review |
| Concurrency | Executors, virtual threads, synchronization | Load tests, queue/concurrency metrics, and downstream capacity |
| Garbage collector | G1 or Generational ZGC on Java 21 | GC logs, JFR, latency, and memory benchmarks |
| Deployment | Base images, JVM flags, resource limits, startup/shutdown | Container smoke, readiness, graceful shutdown, and rollback drill |

Changes can be grouped if compatibility evidence exists and risk is low, but document every changed variable in the release. During an incident, this record narrows down the investigation scope.

## 4. Creating Immutable Artifacts and Preserving Rollback Versions

Build an artifact once and promote that exact artifact across environments. Do not rebuild source separately for staging and production when the goal is validating the same binary; supply environment configuration externally through controlled processes.

Every release should preserve at minimum:

- Git commit/tag and build number.
- Artifact checksum (e.g., SHA-256) or container image digest.
- JDK vendor, full version, and build/update number.
- JVM arguments, GC, heap, system properties, and relevant environment variables.
- Dependency lock/SBOM and list of loaded agents.
- Deployment configuration, resource requests/limits, and feature flag state.
- Artifact, image digest, and configuration of the last confirmed stable release.

Do not rely on mutable container tags such as `latest` to identify rollback targets. Keep immutable image digests or artifact versions so rollback restores the exact verified binary.

### 4.1. Bytecode Compatibility When Rolling Back the JDK

Class files compiled for Java 21 carry major version 65; Java 17 supports up to major version 61. Therefore, you cannot simply take an artifact compiled for Java 21 and point its runtime back to Java 17. The older JVM will throw `UnsupportedClassVersionError`; adding `--add-opens` or changing JVM flags does not bridge class-file version differences.

If rolling back to Java 17, redeploy the previous Java 17-compatible artifact along with its matching runtime/image. If the application must stay runnable on both runtimes during a transition window, maintain separate build targets and tests; `--release 17` also disallows Java 21-only APIs and syntax.

### 4.2. Recording Runtime Configuration Alongside Artifacts

JDK 21 can run with different configurations such as G1 or Generational ZGC, differing heap limits, different agents, or application-level virtual-thread flags. Save JVM arguments and config hashes so you can restore the exact stable configuration, not just the JAR or container.

## 5. Verifying Data Compatibility Before Rollout

Rolling back an application is safe only if the older version can still read and write data produced by the new version. This is one of the most important conditions for rolling or canary deployments because both versions coexist temporarily.

### 5.1. Database Schema: Expand-and-Contract

Prefer two-step schema migrations:

1. **Expand**: add columns, tables, or indexes in a backward-compatible manner; preserve legacy structures while both old and new versions operate.
2. Deploy the new application and gradually shift traffic; verify both old and new versions operate against the transitional schema.
3. **Contract**: drop old columns or compatibility structures only after the old version is retired and the rollback window closes.

Do not run destructive migrations before the rollout stabilizes. If the new version writes data the old version cannot parse, a binary rollback can cause the old application to fail immediately on startup or request handling.

### 5.2. Messages, Caches, and Sessions

Also verify:

- Do messages on Kafka/RabbitMQ or queues have schemas/versions understood by older consumers?
- Have cache keys, serialized values, or session formats changed?
- Could a rolling deployment cause new producers to emit payloads older consumers cannot read?
- Could old and new background jobs run concurrently and double-process a record?
- Are distributed locks, leader elections, and partition ownership safe while old and new versions coexist?

For message formats, favor backward/forward-compatible transitions—for example, updating consumers to read both old and new schemas before producers emit the new schema. For jobs with side effects, use idempotency keys, transactions, or proper claim/lease mechanisms to prevent duplicate execution.

## 6. Deployment Stages

A general rollout sequence can follow the flow below. Duration at each stage depends on traffic, business cycles, and error detection speed; no single fixed hour count fits every service.

```mermaid
flowchart TD
    A[Prepare artifact and baseline] --> B[Dev and CI on JDK 21]
    B --> C[Integration tests]
    C --> D[Staging and soak tests]
    D --> E[Small-scope canary]
    E --> F{SLOs and guardrails met?}
    F -->|Yes| G[Gradually increase traffic share]
    G --> H{Stable at 100%?}
    H -->|Yes| I[Complete rollout and monitor]
    F -->|No| R[Halt rollout and roll back]
    H -->|No| R
```

### 6.1. Stage 1 — Development and CI

Goal: catch defects early before creating a release candidate:

- Build with JDK 21 and the selected compiler target.
- Run unit tests, static analysis, formatting, packaging, and dependency checks.
- Run test workers with production-matching JVM arguments, Java agents, and module options.
- Verify startup/dynamic agents, native libraries, and annotation processors.
- Verify preview/incubator features if intentionally used by the project.
- Produce immutable artifacts, checksums/SBOMs, and record build metadata.

Exit criteria: reproducible build, mandatory tests passing, instrumentation warnings/errors explained, deployable artifact ready, and prior rollback artifact ready.

### 6.2. Stage 2 — Integration Testing

Run the Java 21 application against dependencies as close to production as possible:

- Databases/JDBC drivers, ORMs, and migration scripts.
- HTTP clients, TLS, proxies, DNS, and external services.
- Messaging producers/consumers and realistic schemas.
- Authentication, authorization, serialization, and file I/O.
- Executors, virtual threads, timeouts, cancellation, and graceful shutdown if used.
- Agents, profilers, or observability exporters enabled in production.

Test network errors, slow dependencies, retries, timeouts, pool exhaustion, and restarts. A passing build does not prove runtime integrations pass.

### 6.3. Stage 3 — Staging and Soak Testing

Staging should use the same runtime image type, JDK update, JVM flags, resource limits, and observability configuration as production. Datasets and dependencies may use test data, but load profiles and request paths should closely mirror reality.

Run smoke tests after deploy, then soak tests long enough to observe:

- Does memory/RSS grow monotonically?
- Does post-GC heap occupancy return to a stable baseline?
- Are threads/tasks, connections, or streams leaking or held too long?
- Do queue depth and pending requests grow continuously?
- Are there periodic failures such as schedulers, token refreshes, or cron jobs?
- Do shutdown/restart complete within allowed grace periods?

Exit criteria: core flows operate properly, no resource leak trends, latency/error/throughput remain within agreed bounds, and deployment/rollback runbooks have been rehearsed.

### 6.4. Stage 4 — Canary

Canary deploys the Java 21 release to a small fraction of instances or traffic while the remainder continues running the stable version. Start with a scope small enough to contain blast radius yet large enough to yield meaningful observability signals.

Illustrative traffic ramp schedule:

| Step | Traffic to Java 21 | Promotion Criteria |
|---|---:|---|
| Initial canary | 1–5% | Smoke passes, no critical errors, stable health |
| Expansion 1 | 10–25% | Error rate, p95/p99, and saturation within guardrails |
| Expansion 2 | 50% | No regressions by endpoint/tenant/instance; downstream retains headroom |
| Expansion 3 | 100% | Prior steps stable over sufficient observation window with no blockers |

Percentages are illustrative; choose based on instance count, traffic volume, routing capabilities, and risk tolerance. If a service has few instances or low traffic, percentages may not yield a meaningful canary; use a single instance, an internal tenant, or a controlled request cohort instead.

Do not inspect only aggregate metrics. Slice metrics by version, instance, zone, endpoint, and request group so errors in the canary are not masked by larger legacy traffic.

### 6.5. Stage 5 — Ramp-Up and Completion

After each traffic increase, observe long enough to span load cycles and relevant background jobs. Advance only when dashboards and alerts show no meaningful regressions.

After reaching 100%:

- Retain the old version and rollback artifact for the agreed rollback window.
- Continue monitoring through peak traffic, batch windows, scheduled jobs, and key business cycles.
- Confirm every instance is running the exact approved image digest/JDK build.
- Remove legacy compatibility paths and execute schema contract migrations only after the rollback window closes.
- Update operational docs, inventories, and ownership records.

## 7. Selecting an Appropriate Rollout Strategy

| Strategy | How It Works | Strengths | What to Control |
|---|---|---|---|
| Rolling deployment | Replaces old instances with new ones in batches | Efficient infrastructure usage | Mixed-version compatibility, remaining capacity, and connection draining |
| Blue-green | Provisions a parallel new environment then switches traffic | Fast cutover and preserves old environment | Double resources during cutover, shared schemas/data |
| Canary | Routes a slice of traffic to the new version and scales up | Limits blast radius and allows direct comparison | Routing, segmented metrics, and sufficient traffic for signal |
| Tenant/worker cohort | Migrates a specific group of tenants, partitions, or workers | Suits multi-tenant systems or background workloads | Data isolation, ownership, duplicate processing, and fairness |

You can combine rolling with canary or blue-green with traffic shifting. Choice depends on architecture, routing control, statefulness, and parallel-run cost.

### 7.1. Mixed-Version Compatibility

During rolling/canary deployments, old and new versions process requests or messages concurrently. Ensure:

- API contracts and message schemas remain compatible during the transition.
- Both versions understand database and cache state.
- Session affinity does not bounce a user between incompatible versions.
- Old and new workers do not double-process the same work item due to missing claim/idempotency logic.
- Health checks and readiness do not report healthy before initialization finishes or before traffic can be served.

If mixed-version compatibility cannot be guaranteed, use a controlled cutover strategy such as a maintenance window, full consumer drain, or blue-green with proper data synchronization steps.

## 8. Monitoring Regressions via SLOs and Guardrails

Before rolling out, define which metrics decide whether to proceed, pause, or roll back. Guardrails must align with SLOs, baselines, and business impact; avoid arbitrary thresholds unrelated to service requirements.

### 8.1. Golden Signals

| Category | Metrics to Monitor | Regression Indicators |
|---|---|---|
| Traffic | Request rate, task completion, message consumption | Throughput drops or backlog grows |
| Errors | 4xx/5xx by type, exceptions, timeouts, retries, crashes/restarts | Errors/timeouts rise vs. baseline or control |
| Latency | p50/p95/p99 by endpoint and dependency | Tail latency climbs or specific request cohorts slow abnormally |
| Saturation | CPU, throttling, RSS, heap, queues, connection pools | Resources hit limits; pending counts climb steadily |
| Correctness | Business success, duplicates, data mismatches, reconciliation | Requests return success while business output is wrong |

### 8.2. Java 21-Specific Metrics

Also monitor metrics tied to changes in the migration:

- JVM version/build, startup time, and startup failures.
- Heap occupancy, allocation rate, GC pauses, GC CPU, and allocation stalls.
- RSS/native memory, direct buffers, and file descriptors.
- Platform thread count, active virtual threads, and virtual thread pinning events if using virtual threads.
- Executor queue/wait times, semaphore waits, task rejections, and cancellations.
- Database connection acquisition times, active/pending connections, and transaction durations.
- Pending HTTP connections/requests, connect/read timeouts, and upstream status codes.
- Agent loading warnings/errors, telemetry exporter failures, and JFR events if enabled.

With Java 21 Generational ZGC, use GC logs/JFR to monitor young/old collections and heap headroom. With virtual threads, do not count threads alone; measure queued requests, in-flight tasks, and downstream resource limits.

### 8.3. Comparing Canary Against Control

Compare Java 21 instances against older-version instances during the same time window, under the same traffic mix, and in the same deployment zone whenever possible. Normalize by request type, payload, tenant, and load level. If the canary receives a markedly different traffic profile from control, aggregate numbers can mislead.

Evaluate both absolute values and relative deltas. For example, a p99 increase from 100 ms to 110 ms can be significant if the SLO is 100 ms; the same 10 ms increase means something else when baseline p99 is 2 seconds. Always evaluate against SLOs and error budgets.

## 9. Conditions to Halt Rollout and Roll Back

Rollback decisions should rely on pre-agreed triggers. Common triggers include:

- Application fails to start, crash-loops, or fails readiness across multiple instances.
- Error/timeout rates exceed SLO thresholds or error budget burn rate spikes abnormally.
- p95/p99 exceeds guardrails across a statistically reliable observation window.
- Throughput drops while request/queue backlogs grow.
- CPU throttling, RSS, heap, or GC pressure exceed operational budgets.
- Database/HTTP pools exhaust, upstreams throttle, or retry storms emerge.
- Data corruption, duplicate side effects, authorization bugs, or security issues occur.
- Agents/native libraries malfunction, telemetry drops, or required observability is lost.

Correctness, data-loss, or security incidents may require halting rollout immediately without waiting for the measurement window to finish. For performance metrics, avoid reacting to an isolated single spike without sustained impact; check persistence, blast radius, and control groups. Thresholds and confirmation windows must be defined per service.

### 9.1. Distinguishing Pause Rollout vs. Rollback

- **Pause rollout**: hold the current traffic percentage to investigate when signals are ambiguous or an external infrastructure event occurs.
- **Roll back canary**: shift traffic off the new version and restore the old artifact when a severe trigger or confirmed regression hits.
- **Roll forward**: deploy a new fix when rollback cannot resolve the root cause or data has already transitioned to a state understood only by the new version; requires deliberate decision-making and thorough testing.

Never increase traffic share simply because a timer elapsed. If metrics are missing, dashboards break, or telemetry is untrustworthy, pause the rollout until actual state is observable.

## 10. Rollback Runbook

Runbooks must be tailored to the deployment platform, but the general sequence includes:

1. **Trigger the decision**: record the trigger, timestamp, decision maker, and affected instances/tenants.
2. **Stop expansion**: lock the rollout pipeline or pause rollout so no new Java 21 instances enter service.
3. **Protect data**: pause jobs at risk of writing incompatible data; preserve messages/queues and transaction states per recovery policy.
4. **Shift traffic**: route traffic away from the canary/blue environment or replace new instances with the prior stable artifact.
5. **Restore runtime/config**: deploy the exact image digest, JDK build, JVM arguments, agents, and config of the stable release.
6. **Verify health**: check readiness/liveness, smoke tests, error rates, queues, databases, and upstreams.
7. **Verify data**: inspect schemas, messages, caches, sessions, and business invariants after cutover.
8. **Preserve evidence**: archive logs, JFRs, GC logs, thread dumps, traces, image digests, and rollback timestamps for root-cause analysis.
9. **Notify and update status**: log incident/change records and owners per internal processes.
10. **Resume migration only after root cause and remediation exist**: do not blindly re-run the failed rollout.

Rollback is complete when traffic is served by the stable release, health and business checks pass, backlogs are handled per plan, and no new incident-related errors appear.

## 11. Database Rollback and Incompatible Data

Do not equate application rollback with database schema rollback. Binaries can revert rapidly, whereas altered schemas or data may not revert safely.

Prefer:

- Designing migrations using expand-and-contract.
- Preserving legacy columns/fields throughout the rollback window.
- Supporting parallel reads or controlled dual-read/dual-write during data-format transitions.
- Ensuring message producer/consumer compatibility across both versions.
- Maintaining tested backups/restores for data recovery scenarios while understanding RPO/RTO.
- Using forward-fix or roll-forward migrations when new schemas already hold irreversible data.

Never run destructive `down` scripts solely because the application rolled back. Before modifying production schemas, know how long the old release can coexist with the new schema and what criteria permit contracting.

## 12. Draining and Graceful Shutdown

When replacing instances, stop accepting new work and let in-flight work complete within a controlled deadline:

- Mark the instance out of service (readiness false or deregister from routing).
- Wait for load balancers/service meshes to stop sending new requests.
- Drain in-flight requests within the shutdown grace period.
- Stop consuming new messages and commit/ack according to consumer semantics.
- Close HTTP clients, database pools, executors, and owned resources in the proper order.
- Once the grace period expires, handle remaining tasks via cancellation/retry/idempotency policies.

With virtual threads, do not assume every task stops merely because the process receives a shutdown signal. Enforce I/O timeouts, cooperative cancellation, and recovery for unfinished tasks. For batch jobs or consumers, ensure interrupted tasks do not leave half-completed business states.

## 13. Feature Flags and Functional Rollback

Feature flags can decouple binary deployment from enabling new behavior. For instance, an application may already run on Java 21 while a new feature or code path is enabled only for canary instances or a small tenant cohort.

Feature flags work well when:

- New behavior can be disabled safely without swapping binaries.
- Both code paths coexist and are tested.
- Each flag has an owner, default value, audit trail, and removal deadline.
- Data written by the new path remains compatible with the old path.

Feature flags cannot turn a Java 21 runtime into Java 17. If a binary uses Java 21 class files or APIs, toggling a flag will not make it run on an older JDK. Runtime rollback still requires an artifact compatible with the older JDK.

Avoid letting flags sustain two incompatible data semantics for extended periods. Once a flag stabilizes, remove the old branch in a separate release and update the inventory.

## 14. Post-Rollout Monitoring

After reaching 100%, continue observing through key load and business cycles:

- Peak traffic and rush hours.
- Batch/cron jobs, scheduled reports, and cleanup tasks.
- Token/certificate refreshes, cache expirations, and connection recycling.
- Message rebalances, retry queues, and consumer recovery.
- GC behavior as heap utilization nears peak load zones.
- Restarts, autoscaling, node drains, and subsequent deployments.

Do not close the rollback window after a canary looks green for a few minutes. Choose a duration aligned with business cycles and delayed-error detection. When the rollback window ends, record the sign-off, retain artifacts per retention policy, and only then execute contract migrations or remove transitional compatibility configs.

## 15. Release Decision Record Template

Each rollout step should have a concise record so on-call operators can decide based on evidence:

| Field | Details to Record |
|---|---|
| Release | Version, commit, artifact checksum/image digest |
| Runtime | JDK vendor/build, JVM flags, GC, and agents |
| Scope | Environment, zone, instance, tenant, or traffic percentage |
| Observation window | Start/end timestamps and traffic profile observed |
| Baseline/control | Control version and comparison time window |
| SLO/guardrail | Thresholds for latency, errors, saturation, and correctness |
| Actual metrics | Throughput, p50/p95/p99, errors, CPU, RSS, GC, queues, downstream |
| Decision | Continue / pause / rollback |
| Evidence | Dashboards, logs, traces, JFR, GC logs, and incident links |
| Approver/owner | Decision maker and executor of the next step |

Example decision (illustrative numbers): Java 21 canary receives 5% traffic for 30 minutes; p99 rises 35% vs. control, database timeouts climb, and pending connections stay pinned at the limit. The rational decision is to pause rollout, inspect pools/queries, and roll back the canary if defined guardrails were breached. Do not ramp to 25% merely because overall HTTP error rate remains low.

## 16. Pre-, During-, and Post-Rollout Checklists

### Before Rollout

- [ ] Java 21 artifact and rollback artifact are built, stored, and checksum-verified.
- [ ] JDK vendor/build, JVM arguments, image digest, and config are recorded.
- [ ] Baseline, SLOs, guardrails, and observation windows are agreed upon.
- [ ] Integration/staging/soak tests pass on the matching runtime.
- [ ] Databases, messages, caches, and sessions are mixed-version compatible.
- [ ] Dashboards, alerts, logs, tracing, and operational access are ready.
- [ ] Rollback runbook has been rehearsed and owners are assigned.

### During Rollout

- [ ] Start with a narrow scope and step up traffic incrementally.
- [ ] Compare canary against control across matching endpoints, traffic, and zones.
- [ ] Monitor throughput, p95/p99, errors, CPU, RSS, heap, GC, and downstream health.
- [ ] Verify correctness, duplicate processing, and backlogs.
- [ ] Pause if telemetry drops or guardrail breaches appear.
- [ ] Log continue/pause/rollback decisions alongside evidence.

### After Rollout

- [ ] All instances run the approved artifact and JDK.
- [ ] Monitored across peak traffic and scheduled jobs.
- [ ] Verified no memory/resource leaks or steadily growing queues.
- [ ] Rollback artifact and configuration retained until the rollback window closes.
- [ ] Schema contraction and compatibility path removal executed only after approval.
- [ ] Inventory, runbooks, and rollout lessons learned updated.

## 17. Official References

- [Java SE 21 Migration Guide](https://docs.oracle.com/en/java/javase/21/migrate/): runtime/API changes to inspect when upgrading.
- [Java SE 21 `javac` documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html): `--release` and compiling for target platforms.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): virtual thread model in Java 21 and operational considerations.
- [JEP 439 — Generational ZGC](https://openjdk.org/jeps/439): Generational ZGC in Java 21.
- [Java 21 Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/21/gctuning/): GC logging, configuration, and collector monitoring.
- [Java SE 21 `jcmd` documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): collecting runtime diagnostics and JFR data.

A safe Java 21 deployment progresses from CI and integration testing through staging/soak, then guarded canary and ramp-up. Promote immutable artifacts, monitor correctness alongside latency/throughput/resource metrics, ensure data compatibility between old and new versions, and keep legacy artifacts/runtimes ready for rollback. Rollback is complete only when health and business operations stabilize; destructive schema changes or removal of compatibility paths should occur only after the rollback window closes.
