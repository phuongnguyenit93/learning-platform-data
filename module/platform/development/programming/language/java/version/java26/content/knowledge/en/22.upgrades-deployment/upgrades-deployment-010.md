# Rollback Plan Based on Verified Data, Configuration, and Versions

> **Last updated: 28-11-2026.** A safe rollback must restore a known-compatible set of components: application artifact, JDK/runtime, configuration, data schema, and dependencies. Swapping back a container image or running an old JAR is insufficient if the database schema changed destructively, secrets rotated, or the old binary no longer runs on the current JDK.

## 1. Objectives

When upgrading an application to JDK 26, the deployment team must answer before release:

- Which application version most recently ran stably?
- Which JDK vendor, version, build, and target release built that artifact?
- Does the old artifact run on the expected post-rollback runtime?
- Is the current database schema still compatible with the old binary?
- Which configurations, JVM flags, feature flags, and secrets must be restored?
- Can data written by the new release be read and processed properly by the old release?
- If data underwent irreversible transformations, must we use backups/PITR or a compensating migration?
- What evidence proves both the old version and the rollback path were tested?

This lesson constructs a rollback plan for Java 26 upgrades, while also addressing upgrades onward to JDK 27 or rolling back to an LTS release. The focus is on verified data, configuration, and versions.

## 2. Rollback means restoring a compatible set

There is no single rollback button for an entire system. A single release can independently modify multiple layers:

1. **Application artifact:** JAR/WAR, libraries, native libraries, and dependencies.
2. **JDK runtime:** vendor, major release, update/build, architecture, and OS image.
3. **Database:** schema, indexes, constraints, stored procedures, data, and migration version.
4. **Configuration:** environment variables, JVM flags, config files, feature flags, and secret versions.
5. **External contracts:** APIs, event formats, message schemas, cache keys, file formats, and connection protocols.

The plan must specify which layers roll back, which stay intact, and the compatibility conditions between them.

For example: if a new JDK 26 runtime breaks the application via a library using deep reflection, rolling back to the verified artifact/runtime pair may be needed. If a bug exists solely in a new HTTP/3 path, disabling HTTP/3 while keeping JDK 26 may suffice. If a database migration already dropped a column the old binary reads, reverting the JAR alone will worsen the outage.

~~~mermaid
flowchart TD
    A["Failure detected after rollout"] --> B{"Which layer failed?"}
    B --> C["Application / dependencies"]
    B --> D["JDK / JVM flags"]
    B --> E["Configuration / feature flags"]
    B --> F["Schema / data"]
    C --> G["Restore verified artifact"]
    D --> H["Restore compatible runtime + JVM flags"]
    E --> I["Restore config snapshot / toggle feature off"]
    F --> J{"Is data still compatible?"}
    J -->|Yes| K["Keep expanded schema, run old binary"]
    J -->|No| L["Rehearsed PITR / backup / compensating migration"]
    G --> M["Smoke tests and SLO verification"]
    H --> M
    I --> M
    K --> M
    L --> M
~~~

A critical rule: **do not automatically roll back the database just because the application rolled back**. Databases continuously accumulate new records created while the new release served traffic. Restoring to an earlier point in time recklessly can erase valid transactions.

## 3. Choose rollback versions by support lifecycle

The previous version is not guaranteed to remain supported or receive security patches. As of 28-11-2026, Oracle's published roadmap states:

| Release | Type | Oracle Premier Support milestone | Planning implication |
|---|---|---|---|
| Java 25 | LTS | Until 09-2030 | Current LTS baseline on this roadmap. |
| Java 26 | Non-LTS | Until 09-2026 | Past Oracle Premier Support milestone. |
| Java 27 | Non-LTS | Until 03-2027 | Newer release, but with a short support window. |
| Java 29 | Planned LTS | 09-2027 | Next LTS milestone on Oracle's published schedule. |

These dates reflect Oracle's product roadmap; other JDK vendors have their own update and support policies. Always verify your exact distribution, support contract, and OS/CPU platform before locking versions. Do not assume every vendor's OpenJDK builds share identical end-of-support dates. [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html)

Oracle released JDK 27.0.1.1 on 17-11-2026 and scheduled the next CPU for 19-01-2027. Meanwhile, Oracle's consolidated release notes state JDK 26.0.2.1 is not recommended after the 20-10-2026 CPU. Consequently, as of this lesson's writing, JDK 26.0.2.1 should not be treated as a safe Oracle production rollback target. [JDK 27 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html) · [JDK 26 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html)

When Java 26 features are needed in production, verify whether your vendor still delivers appropriate JDK 26 patches. Without ongoing support/updates, consider moving forward to a supported release or confining Java 26 features to a bounded experimental branch. Never keep running an unpatched runtime beyond its update window merely because it was the previous rollout step.

## 4. Compatibility between artifacts and runtimes

A JDK rollback can fail even if the old JAR remains intact. What must be verified is the bytecode and APIs the artifact actually invokes.

### 4.1. Stable artifacts and new Java 26 APIs

A class file compiled for stable Java 26 has major version 70. A Java 25 runtime cannot load that class file. Additionally, source may call APIs introduced in Java 26.

For example:

- `UUID.ofEpochMillis(long)` was added in Java 26.
- `Cipher.getInstance("HPKE")` and `HPKEParameterSpec` are Java SE 26 HPKE APIs.
- Artifacts calling these APIs cannot be rolled back to JDK 25 simply by swapping the runtime image.

If rollback to JDK 25 must remain possible, retain a previously built and tested Java 25-compatible artifact. That artifact must use an alternative code path for JDK 26-only capabilities or avoid them altogether.

### 4.2. Preview class files are bound to their release

Preview class files carry minor version 65535 and are bound to the release that compiled them:

| Artifact | Compatible runtime | Condition |
|---|---|---|
| Java 26 stable | JDK 26 or newer | APIs and dependencies remain compatible. |
| Java 26 preview | JDK 26 | Enable preview on the matching release runtime. |
| Java 27 stable | JDK 27 or newer | Does not call APIs newer than runtime. |
| Java 27 preview | JDK 27 | Enable preview on the JDK 27 runtime. |

JDK 26 preview classes cannot run on JDK 27 or JDK 25. Likewise, JDK 27 preview classes cannot run on JDK 26. To run previews on a newer release, recompile sources using that release's compiler and retest. Application feature flags cannot strip preview dependencies already baked into class files.

### 4.3. Preview and incubator usage must be recorded in the manifest

JDK 26 includes preview features such as Primitive Types in Patterns (JEP 530), Lazy Constants (JEP 526), Structured Concurrency (JEP 525), and PEM Encodings (JEP 524); the Vector API is an incubator (JEP 529). JDK 27 carries its own previews and incubators, such as JEP 532, JEP 531, JEP 533, and JEP 537.

If the application uses any of these features, the manifest must record:

- Specific JEPs/APIs/modules.
- JDK release used for compilation.
- Compile and runtime flags such as `--enable-preview`.
- Required added modules, such as `jdk.incubator.vector`.
- Instructions to rebuild the artifact when switching releases.
- An alternate stable artifact if rolling back to an LTS release may be needed.

Do not vaguely write "uses Java 26". Record explicitly which APIs are stable, which are preview, and which modules are incubator. [JDK 26 Migration Guide](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html) · [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)

## 5. Create a release manifest before deployment

Every release should store an immutable manifest alongside the artifact. You can use YAML, JSON, or release-system metadata. Example:

~~~yaml
release:
  application: order-service
  version: "4.8.0"
  gitCommit: "7a91c2e"
  artifactSha256: "sha256:..."
  containerImage: "registry.example.com/order-service@sha256:..."
  build:
    jdkVendor: "Oracle"
    jdkVersion: "27.0.1.1+4"
    compilerRelease: 26
    previewEnabled: false
    incubatorModules: []
    buildTool: "Maven"
    dependencyLockHash: "sha256:..."
  runtime:
    jdkVendor: "Oracle"
    jdkVersion: "27.0.1.1+4"
    osImageDigest: "sha256:..."
    architecture: "linux/amd64"
    jvmFlags:
      - "-Xms2g"
      - "-Xmx2g"
      - "-XX:+UseG1GC"
    moduleOptions: []
  database:
    schemaVersion: "2026.11.28.3"
    migrationIds:
      - "V20261128_01"
    backwardCompatibleWith:
      - "4.7.x"
    backupId: "db-backup-20261128T0100Z"
    restorePoint: "2026-11-28T01:00:00Z"
  configuration:
    configVersion: "order-service-prod-184"
    configSha256: "sha256:..."
    featureFlagsVersion: "flags-72"
    secretReferences:
      - "db-credential:v19"
  verification:
    smokeTestRun: "pipeline-4821"
    integrationTestRun: "pipeline-4823"
    canaryWindow: "30m"
    rollbackArtifact: "order-service:4.7.6"
    rollbackImageDigest: "sha256:..."
~~~

Values in this example are placeholders, not real versions or secrets. Never place passwords, private keys, tokens, or secret contents inside manifests; store only non-secret names/version references and hashes.

### 5.1. Why use digests instead of tags alone?

A tag like `order-service:stable` can be repointed by a registry to a different image. A digest identifies image content by cryptographic hash and never changes when tags move. During rollback, point to the verified digest retained in the registry.

Kubernetes recommends avoiding the `latest` tag in production because it hinders tracking and rollback; image digests ensure Pods run the exact same image. [Kubernetes: Images](https://kubernetes.io/docs/concepts/containers/images/)

### 5.2. Record the actual running runtime

Do not rely solely on Dockerfiles or config files. Capture observations from the running process:

~~~bash
java -version
java -XshowSettings:properties -version
java --list-modules
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
~~~

Replace `<pid>` with the actual process ID. Protect outputs because command lines and system properties may expose sensitive values in some environments. Never attach secrets to deployment logs.

The manifest must record both vendor and full build string. Two JDKs both labeled 26 or 27 may still differ in vendor, build, security patches, OS image, and module set.

## 6. Pre-upgrade compatibility checks

Oracle describes migration as iterative: try running the application on the new JDK, update libraries, recompile where needed, and run `jdeps` to locate internal dependencies. Even once the application starts, re-run tests to catch behavioral differences. [Preparing for Migration](https://docs.oracle.com/en/java/javase/26/migrate/preparing-migration.html)

### 6.1. Trial run on the target JDK before changing the compiler

Run in staging with the exact current production artifact:

1. Launch the current production artifact on the target JDK runtime.
2. Collect startup logs, warnings, exceptions, and JVM flags.
3. Execute smoke tests and integration tests.
4. Check date, time, currency, locale, and timezone formatting.
5. Verify TLS, certificates, cryptographic algorithms, and database connectivity.
6. Check libraries, agents, frameworks, JDBC drivers, logging backends, and build plugins.

Oracle notes locale data updates can alter date and currency formatting across JDKs. Compare actual output against API contracts and business data; do not rely on legacy formatted strings unless they are part of a documented contract.

### 6.2. Scan internal APIs and APIs slated for removal

Run against the artifact before upgrading:

~~~bash
jdeps -jdkinternals application.jar
jdeprscan --release 26 --for-removal application.jar
jdeprscan --release 26 -l --for-removal
~~~

- `jdeps -jdkinternals` locates dependencies on JDK internal packages/classes.
- `jdeprscan` detects deprecated APIs; `--for-removal` narrows to APIs marked for deletion.
- Static analysis does not replace runtime testing; dynamic reflection may evade detection.

JDK 26 removed the Applet API and several other APIs, including `Thread.stop()`. JDK 26 also removed the `jrunscript` tool. If the application or dependencies rely on removed components, replace them with supported APIs before release. Never build a rollback plan assuming removed technologies can be restored inside the new runtime. [Removed APIs](https://docs.oracle.com/en/java/javase/26/migrate/removed-apis.html) · [Removed Tools and Components](https://docs.oracle.com/en/java/javase/26/migrate/removed-tools-components.html)

### 6.3. Audit JVM flags

A newer JDK may warn on or remove certain VM options. The JDK 26 migration guide calls out checking warnings for obsolete VM options and removed GC options during trial runs. Flags such as `AggressiveHeap`, `MaxRAM`, `AlwaysActAsServerClassMachine`, and `NeverActAsServerClassMachine` were marked deprecated for removal in JDK 26.

Do not copy all JVM flags blindly from the old runtime to the new runtime. For every flag:

- Verify the flag remains supported.
- Verify whether its meaning or default changed.
- Measure its impact on heap, GC, startup, and throughput.
- Remove the flag if new defaults suffice and no technical reason justifies keeping it.
- Record the exact flag set for the rollback artifact/runtime.

### 6.4. Check Java 26-related changes

| Change | Upgrade risk | Evidence to preserve |
|---|---|---|
| HTTP Client supports HTTP/3 | HTTP/3 is not chosen by default; if explicitly requested, proxies, firewalls, or networks may block QUIC/UDP. | Test results for HTTP/3, HTTP/2, timeouts, retries, and fallbacks per application config. |
| HPKE API in Java SE 26 | Older runtimes/providers lack the corresponding algorithm or API. | Ciphersuites, providers, key formats, and interoperability tests. |
| UUIDv7 via `UUID.ofEpochMillis()` | Binaries calling Java 26 APIs will not run on JDK 25. | Compiler release, artifact hash, and LTS-compatible build if needed. |
| AOT Cache | Cache mismatches current build/runtime/OS/CPU. | JDK build, application build, architecture, and matching cache artifact. |
| G1 throughput improvements | Latency/throughput profiles may differ from prior configs. | GC baseline, pauses, allocation rates, and throughput. |
| Final field integrity warnings | Dependencies using deep reflection to mutate final fields emit warnings or face future restrictions. | List of warnings, offending dependencies, and tested compatibility fixes. |
| Primitive patterns, Lazy Constants, Structured Concurrency | These are previews; classes/APIs are bound to their exact release. | JEPs, compile/runtime flags, and isolated artifacts. |
| Vector API | Incubator module, not a stable Java SE API. | Module name, CPU architecture, benchmarks, and scalar fallback artifacts. |

JDK 26 delivers improvements to HTTP/3, G1, AOT caches, and final-field mutation warnings; preview/incubator features must be tracked separately. [Significant Changes in JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html)

When advancing onward to JDK 27, also review that release's default changes: G1 becomes the default collector across all environments and Compact Object Headers are enabled by default per release notes. JDK 27 also ships its own previews/incubators. Re-measure memory, GC, startup, and latency on the live runtime instead of assuming JDK 26 tuning remains optimal. [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)

## 7. Design the database so old binaries keep running

Data is the hardest part of rollback. An old JAR can be restored in minutes, whereas it cannot read dropped schemas or incompatibly transformed data.

### 7.1. Use expand-contract

Split migrations into phases that can coexist:

1. **Expand:** add new tables/columns/indexes without breaking the old application. Add nullable columns or compatible defaults where appropriate.
2. **Deploy compatible code:** the new application reads both old and new schemas, and may dual-write during transition.
3. **Backfill:** migrate existing data in batches with checkpointing, idempotency, and resumability after failures.
4. **Cut over:** switch reads to the new structure behind a feature flag or versioned config.
5. **Validate:** compare row counts, checksums, business aggregates, foreign keys, and sample records.
6. **Contract:** drop old columns/tables only after the rollback window ends and no consumer still reads them.

~~~mermaid
flowchart LR
    A["Old schema<br/>Old app"] --> B["Expand schema<br/>Old app still runs"]
    B --> C["New app reads/writes compatibly"]
    C --> D["Backfill + reconcile"]
    D --> E["Switch reads to new structure"]
    E --> F{"Rollback window closed?"}
    F -->|No| G["Keep both old and new structures"]
    G --> E
    F -->|Yes, verified| H["Contract: drop old structure"]
~~~

Never combine expand, backfill, and column drops into an indivisible migration. If binary rollback is required, the old schema must stay intact or remain readable via a compatibility layer.

### 7.2. Dual-write requires reconciliation rules

Writing to both old and new columns keeps both versions operational, yet risks data drift if one write succeeds and the other fails.

When dual-writing:

- Write within the same transaction when both fields live in the same database and transaction boundaries allow.
- Across multiple systems, use outbox/CDC or synchronization with retries and idempotency.
- Log sync errors and provide reconciliation tooling.
- Switch primary reads only after consistency criteria are met.
- Never remove the old write path before the old binary is out of the rollback window.

AWS Prescriptive Guidance also recommends preserving backward compatibility during transitions, maintaining legacy logic under control, and using feature flags to revert to verified processing paths. [Rollback strategy for business logic](https://docs.aws.amazon.com/prescriptive-guidance/latest/database-decomposition/logic.html)

### 7.3. Backfills must be resumable and verifiable

A safe backfill must:

- Batch by stable keys or ID ranges.
- Persist progress checkpoints.
- Be re-runnable without duplicating or corrupting rows.
- Track counts of rows read, written, skipped, and errored.
- Verify checksums or business invariants.
- Throttle throughput to avoid overloading production databases.

Do not treat updated row counts as sufficient proof. Verify relationships, nullability, defaults, and business results post-conversion.

### 7.4. Backups and point-in-time recovery

Before destructive or data-transforming migrations:

- Identify the exact backup used for recovery.
- Verify backup timestamps and replication lag.
- Test restoring into an isolated environment.
- Check consistency across databases, object storage, message queues, and external systems.
- Define concrete RPO and RTO targets.
- Designate who is authorized to trigger PITR and who signs off on post-recovery data.

PITR can discard transactions committed after the restore point. If recovery is invoked, plan how to reconcile or replay valid transactions created after that timestamp. Never restore the entire database merely because a new endpoint returns errors.

## 8. Version configurations and secrets too

Rollbacks frequently fail because an old binary receives configuration written strictly for the new binary.

Each release must store:

- Config version and hash.
- JVM flags.
- Feature flag snapshot.
- Endpoint/service discovery versions if altered.
- Database connection pool settings.
- HTTP protocol, TLS, and cipher policies.
- Logging/metrics configurations.
- Secret references and secret versions.

### 8.1. Separate feature flags from deployment configs

Feature flags help turn off a capability without rebuilding or swapping runtimes. For example:

| Feature | Rollback action |
|---|---|
| HTTP/3 | Disable HTTP/3 preference or revert to tested HTTP/2 config. |
| New schema read path | Switch back to the old read path while old schema remains intact. |
| New business logic | Toggle the flag off and run the verified legacy implementation. |
| AOT cache | Disable the cache or switch to a cache verified for the exact runtime/build. |
| Vectorized processing | Fall back to the existing, benchmarked scalar implementation. |

Feature flags cannot make preview class files run on a mismatched JDK release, nor recreate APIs absent from the runtime. If a binary references Java 26 APIs, it must run on a compatible runtime.

### 8.2. Do not restore revoked secrets

If credentials rotated during rollout:

- Never restore an old secret if it was revoked or suspected compromised.
- Verify whether the old binary can read the new secret version.
- If not, prepare a compatible binary or a fresh credential rotation procedure.
- Never write secrets into manifests, tickets, or logs.
- Keep enough secret version/reference history to identify active configs while maintaining strict access controls on secret values.

### 8.3. JVM flags are part of the version

Do not treat `JAVA_OPTS` as an untracked string. Version every flag and document why it exists. When reverting to the old runtime, apply the flag set verified for that runtime; when staying on the new runtime, do not blindly carry forward old flags that are deprecated or changed in semantics.

## 9. Roll out via canary with pre-defined stop thresholds

Never send all traffic to a new JDK immediately after smoke tests pass. Roll out to a small group or a defined slice of users/instances.

Sample progression:

1. Build immutable artifacts and runtime images.
2. Test in staging against masked production-like data copies.
3. Start one canary instance receiving zero or internal-only traffic.
4. Shift a small percentage of live traffic.
5. Hold an observation window long enough to cover key workload patterns.
6. Step up traffic percentages when SLOs hold.
7. Complete rollout only after confirming both technical and business metrics.

Percentages such as 1%, 5%, 25%, 50%, 100% are illustrative and must adapt to scale, replica count, traffic-splitting granularity, and system risk.

### 9.1. Baselines and rollback thresholds

Before releasing, measure baselines from the currently running version. Set concrete thresholds for:

- HTTP 5xx rate and business errors.
- p95/p99 latency.
- Throughput and queue lag.
- CPU, heap, allocation rate, and GC pauses.
- OOMs, crashes, restarts, and thread starvation.
- Connection pool saturation and database latency.
- TLS handshake failures and HTTP protocol fallbacks.
- Successful transaction counts, data mismatches, and duplicate events.
- Request retry and timeout rates.

Illustrative threshold table:

| Metric | Example stop condition | Action |
|---|---|---|
| HTTP 5xx | Exceeds baseline by 1 percentage point for 5 minutes | Halt traffic ramp, inspect canary; roll back if release-related. |
| p99 latency | Exceeds baseline by 25% across an observation window | Halt rollout; compare traces and GC. |
| OOM/restarts | Any new OOM or repeated restarts | Halt rollout immediately; preserve logs and heap evidence safely. |
| Data invariant | Corrupt transaction or checksum mismatch | Disable offending feature, protect data, invoke data incident procedure. |
| TLS/authentication | Unusual spike in handshake or auth failures | Halt rollout; do not weaken security policies to hide errors. |

Numbers above are examples only. Production SLOs and thresholds must be defined upfront based on system baselines, load, blast radius, and detection latency.

## 10. Step-by-step rollback runbook

Runbooks must be concrete enough for an on-call engineer to follow without guesswork during an incident.

### Step 1: Confirm the release and blast radius

Record:

- Failing release ID, commit, image digest, and runtime version.
- Start time and affected traffic segments.
- Current database schema version and migration IDs.
- Config version, feature flags, and secret references.
- Relevant metrics, logs, traces, and event IDs.

Do not delete Pods, logs, or diagnostic data before preserving needed evidence.

### Step 2: Halt the rollout

- Stop increasing traffic weight.
- Pause pipelines or rollout controllers if necessary.
- Hold replica counts steady to avoid introducing churn during triage.
- If a feature flag caused the failure, toggle it off per tested procedure.
- Never run contract/drop-column migrations during incident response.

### Step 3: Check compatibility before swapping binaries

Answer three questions:

1. Can the old binary run on the current JDK?
2. Can the old binary read/write the current schema?
3. Can the old binary read current configs and secrets?

If all three hold, you can roll back the application artifact while keeping the newer JDK and schema.

If the old binary cannot run on the current JDK, restore the verified runtime and artifact together. Never swap the runtime alone when a binary calls APIs newer than the runtime.

If the old binary cannot read the new schema, do not rush a binary rollback. Switch to a compatible data path or execute the rehearsed data recovery plan.

### Step 4: Restore artifact and runtime

- Pick the exact artifact SHA-256 and image digest from the release manifest.
- Restore the verified JDK vendor/full version.
- Restore JVM flags matching that runtime.
- Verify module paths and preview flags.
- Start an old-version canary first.
- Run smoke tests and health checks before shifting full traffic.

If failure is isolated to a new feature, prefer toggling the feature flag off or switching to a compatible implementation. Do not change the JDK unless the root cause lies in the runtime.

### Step 5: Restore configuration

Apply the target release's config snapshot after reconciling with current security state:

- Restore verified protocol/feature flags.
- Restore pool sizes, timeouts, and JVM flags.
- Keep newer secrets if older secrets were revoked.
- Verify endpoints, certificates, and permissions.
- Confirm the deployed config hash.

### Step 6: Handle database and data

Choose one of three paths:

- **Schema remains compatible:** keep the expanded schema and run the old binary.
- **New data is incompatible yet convertible:** run a compensating migration or idempotent event replay.
- **Data is corrupted or migration was destructive:** restore from verified backup/PITR, then reconcile and replay post-restore transactions.

Never run an ad-hoc down-migration if it risks data loss or is irreversible. Down-migrations must be tested against synthetic data with explicit acceptance criteria.

### Step 7: Shift traffic and verify

- Shift traffic back to the old canary.
- Monitor health/readiness, errors, latency, and throughput.
- Check business transactions, message queues, outboxes, and background jobs.
- Reconcile records created during the incident window.
- Close the incident only once metrics stabilize and data reconciliation passes.

## 11. Kubernetes rollback example

Kubernetes supports inspecting rollout history and reverting a Deployment to an earlier revision:

~~~bash
kubectl rollout history deployment/order-service
kubectl rollout undo deployment/order-service --to-revision=12
kubectl rollout status deployment/order-service
kubectl get pods -l app=order-service
~~~

Replace `order-service` and revision `12` with verified real values.

**Key limitation:** `kubectl rollout undo` reverts only the Deployment's Pod template. It does not roll back databases, external ConfigMaps/Secrets, message queues, feature flag services, or downstream systems. If a ConfigMap/Secret is referenced by a mutable name, reverted Pods may still mount the new config. Therefore, version config names or pin immutable references inside the Pod template.

Retain sufficient Deployment history for rollback. Kubernetes retains 10 old ReplicaSets by default; setting `revisionHistoryLimit` to `0` eliminates ReplicaSet-history rollback. [Kubernetes Deployments: Rolling Back](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)

With `RollingUpdate`, configure `maxUnavailable`, `maxSurge`, readiness probes, and `progressDeadlineSeconds` to match real capacity. A stalled rollout does not automatically roll back the application; monitoring or operational processes must detect and act on it.

## 12. Scenario-based decision matrix

| Scenario | Appropriate rollback | Preconditions |
|---|---|---|
| New JDK fails startup due to JVM flag | Restore prior runtime/flags or remove incompatible flag | Verified image and command line exist. |
| App fails after using Java 26 APIs | Restore runtime-compatible artifact or keep Java 26 runtime | Old artifact does not call APIs missing in target runtime. |
| Preview API changed between JDK 26 and 27 | Switch to stable artifact or rebuild per exact release | Never run preview class files across releases. |
| HTTP/3 fails through proxy/firewall | Disable HTTP/3 or fall back to tested protocol | HTTP/2 or fallback protocol path works. |
| AOT cache incompatible | Disable cache or rebuild with exact runtime/build | Startup works without relying on the cache. |
| Vector API lacks compatible module/CPU | Switch to verified scalar implementation | Outputs match and performance meets thresholds. |
| Schema expanded, not yet contracted | Roll back binary, keep expanded schema | Old binary remains schema-compatible. |
| Schema dropped columns or converted destructively | Compensating migration or PITR/backup | Valid restore point and plan for interim transactions exist. |
| Secrets rotated | Keep new secret and ensure old binary reads it | Old binary supports current secret version. |
| Security/TLS regression | Halt rollout, restore verified runtime/config | Never weaken algorithms or trust policies to hide errors. |

## 13. Example upgrade plan from Java 25 to Java 26

Suppose a service runs Java 25 LTS, database schema v41, and artifact 4.7.6. The new Java 26 release uses `UUID.ofEpochMillis()` and enables an optional HTTP/3 path.

Safe plan:

1. Archive artifact 4.7.6, JDK 25 image digest, config snapshot, and schema v41.
2. Prepare the new artifact built for release 26 and a JDK/runtime 26 verified for vendor/support.
3. Keep schema v41 or expand it strictly in ways artifact 4.7.6 can still read.
4. Put HTTP/3 behind a feature flag; keep the proven protocol as the initial default.
5. Roll out a canary handling a low-risk slice of requests.
6. Measure p95/p99, connection errors, TLS, CPU, GC, and business data.
7. If HTTP/3 fails while everything else is healthy, disable the flag and keep JDK 26.
8. If the JDK 26 runtime causes a severe regression, revert to the archived artifact/JDK 25 pair. The rollback artifact must be compiled for Java 25 and never call `UUID.ofEpochMillis()` or Java 26-only APIs.
9. Retain the expanded schema and new data until confirming the old binary reads/writes accurately.
10. Drop legacy schema structures only after the rollback window closes with data owner sign-off.

If the service already runs Java 26 and plans to upgrade to Java 27, repeat the process against a JDK 27 baseline. Audit JDK 27 default runtime changes, updated previews/incubators, and dependency compatibility. Never treat JDK 26 as a safe production fallback if your vendor has ended updates for your deployed distribution.

## 14. Rollback rehearsals

A plan is valuable only after executing real recoveries. Rehearse regularly in staging or an isolated recovery environment:

- Pull and restore old artifacts and image digests from the registry.
- Boot the old artifact against an expanded schema.
- Restore a config snapshot and verify secret versions.
- Toggle a feature flag off under simulated traffic.
- Inject an incompatible JVM flag startup failure and run the runbook.
- Simulate blocked HTTP/3 to verify protocol fallback.
- Interrupt and resume a backfill job.
- Restore a backup/PITR into an isolated environment and time the recovery.
- Verify message queues, outboxes, and event replays produce no duplicates.
- Record actual RTO, actual RPO, manual steps, and runbook ambiguities.

Each drill must record detection time, decision time, traffic recovery time, data reconciliation time, and test evidence. If RTO/RPO miss targets, refine the plan before the next release.

## 15. Common rollback mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Saving only an image tag | Tags can be overwritten to point elsewhere. | Store immutable digests and retain images in the registry. |
| Reverting binary while keeping incompatible runtime | `UnsupportedClassVersionError`, `NoSuchMethodError`, or startup crash. | Store verified artifact/runtime pairs. |
| Reverting runtime while keeping binary using new APIs | Runtime lacks classes, methods, or algorithms. | Build a separate artifact for the rollback baseline. |
| Rolling back app and immediately rolling back DB | Loss of new data or breaking older binaries. | Keep expanded schemas throughout the rollback window. |
| Running untested down-migrations | Data loss or inconsistency. | Use expand-contract, compensating migrations, or rehearsed PITR. |
| Restoring entire old configs | Revoked secrets or downgraded security policies. | Diff configs and preserve active security posture. |
| Disabling preview solely via feature flag | Class files still carry preview release dependency. | Build a separate stable artifact and verify class-file versions. |
| Reusing AOT cache from another build | Startup failure or cache rejection. | Pin caches to runtime/app/OS/CPU and regenerate on changes. |
| Rolling back Deployment without pinning ConfigMap | Reverted Pods pick up new config. | Version config references in Pod templates. |
| Using an EOL JDK without security updates as fallback | Reintroduces vulnerable runtime. | Pick a vendor-supported fallback or roll forward. |
| Disabling ReplicaSet history | `rollout undo` stops working. | Set an appropriate `revisionHistoryLimit` and archive manifests independently. |
| Checking only health endpoints | Business bugs or data corruption go unnoticed. | Add synthetic transactions and data invariant checks. |

## 16. Pre-release checklist

### Versions and artifacts

- [ ] Identified JDK vendor, full version, build, OS, and architecture.
- [ ] Verified vendor support/update lifecycle.
- [ ] Recorded application artifact hash and container image digest.
- [ ] Recorded compiler release, dependency lock hash, and SBOM.
- [ ] Documented preview flags and incubator modules if any.
- [ ] Built/archived a fallback artifact compatible with the rollback runtime.
- [ ] Verified JVM flags, module options, and startup command.

### Data and configuration

- [ ] Schema migrations follow expand-contract.
- [ ] Old binary tested against the expanded schema.
- [ ] Backfill is idempotent, checkpointed, and reconciled.
- [ ] Backup/PITR tested with known RPO/RTO.
- [ ] Config has version/hash and a pre-rollout snapshot.
- [ ] Feature flags have owners and tested kill-switches.
- [ ] Secret references recorded; no rollback to revoked secrets.
- [ ] Message/event formats remain compatible with older consumers.

### Deployment and monitoring

- [ ] Canary/blue-green or staged rollout configured.
- [ ] Baseline SLOs and rollback thresholds defined.
- [ ] Alerts configured for startup, 5xx, latency, GC, OOM, restarts, and data invariants.
- [ ] Health/readiness probes and synthetic transactions verified.
- [ ] Rollback decision-maker and data owner assigned.
- [ ] Step-by-step runbook and required permissions ready.
- [ ] Recent rollback drill completed with recorded RTO/RPO.
- [ ] Deployment history and previous image digests preserved.

## 17. Practice exercises

1. Create a release manifest for a Java 25 service preparing to upgrade to Java 26; record artifact hash, JDK build, dependency lock, schema version, config hash, and secret references.
2. Build two artifacts: one Java 25-compatible and one calling Java 26 APIs. Verify which runs on each runtime.
3. Try running a Java 26 preview class on JDK 25 and JDK 27; explain why recompilation on the matching release is required.
4. Write an expand migration adding a new column while keeping the old binary operational.
5. Build a checkpointed backfill and resume it after intentionally stopping mid-run.
6. Run data reconciliation between the old and new schemas.
7. Put HTTP/3 behind a feature flag and test toggling it off without rebuilding.
8. Capture JVM flags from a live process and diff them against the previous release's configuration.
9. Run `jdeps -jdkinternals` and `jdeprscan` to audit dependencies prior to a JDK upgrade.
10. Simulate a canary rollout and trigger rollback when 5xx or p99 crosses thresholds.
11. Use Kubernetes `rollout history`/`undo` to revert a Pod template, then verify ConfigMaps/Secrets and database state match expectations.
12. Restore a backup into an isolated environment and measure time against RTO/RPO.
13. Simulate secret rotation prior to rollback and prove the old build still connects using current credentials.
14. Write a runbook distinguishing three decisions: binary rollback, runtime rollback, and data recovery.
15. Execute a drill with an on-call engineer other than the runbook author to verify clarity.

## 18. Rollback decision template

Before executing, fill in briefly:

~~~text
INCIDENT_ID=
CURRENT_RELEASE_ID=
CURRENT_ARTIFACT_DIGEST=
CURRENT_JDK_VENDOR_VERSION=
CURRENT_SCHEMA_VERSION=
CURRENT_CONFIG_VERSION=
CURRENT_FEATURE_FLAGS_VERSION=

TARGET_ARTIFACT_DIGEST=
TARGET_JDK_VENDOR_VERSION=
TARGET_SCHEMA_COMPATIBILITY=
TARGET_CONFIG_VERSION=
TARGET_FEATURE_FLAGS_VERSION=

DATABASE_ACTION=KEEP_EXPANDED_SCHEMA | COMPENSATING_MIGRATION | PITR
DATA_BACKUP_OR_RESTORE_POINT=
RPO_TARGET=
RTO_TARGET=

TRIGGER=
EVIDENCE=
ROLLBACK_OWNER=
DATA_OWNER=
SECURITY_APPROVER=
POST_ROLLBACK_CHECKS=
DECISION=ROLLBACK | ROLL_FORWARD | DATA_RECOVERY
~~~

Do not start a data rollback without confirming the restore point, potential data-loss scope, and data-owner sign-off. If toggling a feature or reverting a binary solves the issue, avoid unnecessary database restores.

## Official references

- [Oracle Java SE Support Roadmap — Updated October 20, 2026](https://www.oracle.com/java/technologies/java-se-support-roadmap.html)
- [JDK 26 Migration Guide](https://docs.oracle.com/en/java/javase/26/migrate/index.html)
- [Preparing for Migration — JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/preparing-migration.html)
- [Significant Changes in JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html)
- [Removed APIs — JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/removed-apis.html)
- [Removed Tools and Components — JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/removed-tools-components.html)
- [Consolidated JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html)
- [Consolidated JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
- [Kubernetes: Deployments and Rollback](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes: Update a Deployment Without Downtime](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/)
- [Kubernetes: Container Images and Immutable Digests](https://kubernetes.io/docs/concepts/containers/images/)
- [AWS Prescriptive Guidance: Rollback Strategy for Business Logic](https://docs.aws.amazon.com/prescriptive-guidance/latest/database-decomposition/logic.html)
