# Rollback Procedures for SDK, Agent, or Collector

Observability rollback is the process of restoring a telemetry component to a known-good version and configuration when an upgrade causes failures. The component requiring rollback may be the OpenTelemetry Java SDK/exporter inside the application, the Java agent attached to the JVM, or the OpenTelemetry Collector at the agent/gateway layer. Each component has its own lifecycle, release mechanism, and persistent state; therefore, rollback must respect those boundaries while preserving evidence to determine root cause.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications send traces, metrics, and logs over OTLP to the Collector and then to backends. This article establishes a rollback runbook for the SDK, Java agent, and Collector: defining triggers, preparing artifacts/configs, restoring dependencies or images, handling queues/checkpoint state, canarying/rolling out, checking schemas, and verifying telemetry post-rollback.

## 1. When Is Rollback Needed?

Rollback decisions should rely on measurable indicators and system impact. An observability change can impact request latency, CPU, memory, application startup, or telemetry reliability even while business logic keeps running.

Common triggers include:

- Application fails to start after upgrading SDK, starter, or Java agent.
- Linkage errors occur such as `NoSuchMethodError`, `NoClassDefFoundError`, or `UnsupportedClassVersionError`.
- Request latency, CPU, allocation rate, or GC pauses exceed agreed thresholds.
- Spans are duplicated, lose parent context, or have wrong span kinds after agent/instrumentation changes.
- Metric readers/callbacks stop running, or metric names/temporality change unexpectedly.
- Logs stop exporting, get duplicated, or lose trace correlation.
- Collector fails to load config, lacks components, or enters a restart loop.
- Receiver refused counts, exporter failures, queue saturation, or telemetry loss rise continuously.
- Backend ingest/queries fail due to OTLP payload, schema, or semantic convention changes.
- TLS/authentication or protocol mismatches cause prolonged exporter retries.

Do not roll back merely because one dashboard looks empty without checking tenant, time range, queries, and ingest delay first. Identify the last working boundary before selecting which component to roll back.

### 1.1. Defining Decision Gates Before Rollout

Document stop thresholds before every upgrade. Illustrative examples:

| Signal | Example rollout stop condition |
|---|---|
| Application startup | Pods fail Readiness or restart loops increase over baseline |
| Request latency | p95/p99 exceeds agreed regression threshold |
| JVM overhead | CPU, heap, allocation, or GC exceeds budget |
| Trace export | Export failures/refused rise continuously or spans duplicate |
| Metrics | Reader/callback stops collecting or datapoints drop on a signal |
| Logs | OTLP/filelog pipeline stops ingesting or creates duplicates |
| Collector | Invalid config, missing components, OOM, or exporter queue grows without draining |
| Backend | Ingest rejections, schema errors, or operationally impactful query regressions |

Exact thresholds must be grounded in service baselines and internal SLOs. Never apply one fixed threshold across all applications.

## 2. Identifying the Exact Component to Roll Back

Before rolling back, separate the three zones:

| Component | Where changes live | Artifacts to restore | Primary risks |
|---|---|---|---|
| Java SDK/exporter/starter | Application dependency graph and code/config | BOM, lockfile, JARs, application image | API/SDK mismatch or code calling new APIs |
| Java agent | JVM startup args, container image, or mounted agent JAR | Agent JAR, checksum, JVM args/config | Instrumentation behavior and classloaders |
| Collector | Agent/gateway deployment | Collector image/digest, config, extensions | Component/schema incompatibility and persistent state |

If only one service loses metrics after an SDK upgrade while other services still export normally, start at the application SDK/reader. If multiple services lose telemetry after a Collector rollout, investigate the Collector first. If duplicate traces appear right after adding the agent, check agent vs. manual/starter instrumentation ownership.

Never roll back all three layers at once unless an emergency incident requires it and a verified version/config set exists. Reverting one layer at a time preserves root-cause visibility.

## 3. Preparing Rollback Before Upgrading

Fast rollback is only feasible when prior artifacts and configurations are stored, retrievable, and tested.

Before rollout, archive:

- JDK vendor/version and application image digest.
- Spring Boot version and resolved dependency tree.
- OpenTelemetry BOM, SDK, exporter, starter, and instrumentation library versions.
- Java agent JAR version, checksum, and JVM startup arguments.
- Collector distribution, version, image digest, and component inventory.
- Rendered Collector config after applying Helm/Kustomize/templating.
- Environment variables, OTLP endpoint/protocol, TLS/auth references, and resource attributes.
- Persistent volume identities, queue/checkpoint state, and retention.
- Smoke-test outputs for traces, metrics, and logs.
- Dashboard/query versions if semantic conventions or metric names changed.

Maintain at least two explicit artifact sets:

1. **Current stable:** the version/config set running steadily before the upgrade.
2. **Candidate:** the version/config set being evaluated.

Never use mutable container tags like `latest` as rollback references. Use immutable version tags and image digests; for agent JARs, store checksums to verify the exact file restored.

## 4. Capturing a Baseline Before Deployment

Baselines tell whether a regression stems from the upgrade or shifting system load.

Capture:

- Application startup success, readiness, and restart counts.
- Request rate, error rate, and p50/p95/p99 latency.
- JVM CPU, heap, non-heap, allocation, GC count/time, and thread count.
- SDK export failures and queue/drop signals, if available.
- Collector receiver accepted/refused, processor drops, and exporter sent/failed.
- Exporter queue size/capacity, retry rate, and send latency.
- Backend ingest rate, rejected records, and indexing delay.
- Trace structure, service/resource attributes, and propagation.
- Metric names, units, temporality, and cardinality.
- Log body, severity, timestamp, and trace/span correlation fields.

Keep a synthetic marker per signal for before/after comparisons. Never use trace ID or request ID as a metric label.

## 5. Rolling Back Java SDK, Exporter, or Starter

SDK rollback generally follows the application's dependency management. If code already calls new APIs introduced in the upgraded version, revert that code or retain a compatibility layer; downgrading the SDK JAR alone can trigger linkage errors.

### 5.1. Restoring BOM/Dependency Versions

With Maven, revert the BOM to the stable version recorded in the baseline:

```xml
<properties>
    <otel.version>1.x.y-stable</otel.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-bom</artifactId>
            <version>${otel.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

`1.x.y-stable` is merely a placeholder for the pinned version in the service repository. Never guess a version. If a starter or bridge imports another BOM, verify precedence and the resolved dependency tree after building.

With Gradle, restore the platform/constraints and lockfile:

```kotlin
dependencies {
    implementation(platform("io.opentelemetry:opentelemetry-bom:1.x.y-stable"))
    implementation("io.opentelemetry:opentelemetry-api")
    runtimeOnly("io.opentelemetry:opentelemetry-sdk")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
```

This example uses placeholders. Restore exact baseline versions and regenerate lock state per project build policy. Never force a single artifact back to an old version while API, SDK, exporter, and instrumentation libraries remain on a newer release line.

### 5.2. Restoring Starters and Bridges

If failures appear after upgrading a Spring Boot starter or Micrometer/OpenTelemetry bridge:

1. Restore the starter version verified with the active Spring Boot line.
2. Restore the BOM/constraints per the compatibility matrix.
3. Inspect the auto-configuration condition report.
4. Confirm `MeterProvider`, `TracerProvider`, `MetricReader`, and exporter beans are created only per intended architecture.
5. Verify two registries/exporters are no longer exporting the same metric.
6. Re-run HTTP, messaging, metrics, and logs smoke tests.

Do not keep the new starter while arbitrarily overriding one transitive dependency downward without testing compatibility. The starter may depend on APIs or bean contracts from the newer version.

### 5.3. Rebuilding the Application Image

After restoring the dependency graph:

- Build the artifact from the identified source/commit.
- Verify the resolved dependency tree contains no unexpected versions.
- Run unit/integration tests.
- Produce a new application image with an immutable digest.
- Record build provenance and SBOM if part of your project workflow.
- Deploy a canary before broader rollout.

Never swap JARs inside a running container manually. Use the build/deploy pipeline so images and dependency graphs stay reproducible.

### 5.4. Checking SDK Shutdown and Export

After rollback, confirm readers/exporters initialize and shut down cleanly per lifecycle. Check:

- `PeriodicMetricReader` uses the expected collection/export interval.
- `BatchSpanProcessor` exports spans after completion.
- Logs appender/bridge is active.
- `forceFlush()` is used only in tests/controlled shutdown, never invoked per request.
- `SdkMeterProvider`/`SdkTracerProvider` are not duplicated or shut down prematurely.

SDK rollback does not recover telemetry already dropped earlier. It restores behavior from the moment processes restart with the reverted artifact.

## 6. Rolling Back the Java Agent

The Java agent loads alongside the JVM via `-javaagent`; its version is independent of the Maven/Gradle BOM for application dependencies. Rolling back the agent requires restoring both the exact JAR and startup configuration.

### 6.1. Restoring the JAR and Checksum

Stage the stable JAR in the artifact repository or pinned image. Verify the file checksum before deploying. Never fetch the agent from an unpinned URL or use `latest`.

Example JVM args:

```bash
java \
  -javaagent:/opt/otel/agent-stable.jar \
  -Dotel.service.name=orders-api \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -jar app.jar
```

Paths, versions, and endpoints are examples. Restore JVM args alongside the agent JAR, including extension JARs, system properties, environment variables, and instrumentation include/exclude settings modified during the upgrade.

### 6.2. Checking Custom Extensions

If the new agent was deployed alongside extensions:

- Identify which extensions are needed on the stable agent version.
- Verify extension API compatibility.
- Restore pinned extension versions.
- Remove extensions intended exclusively for the newer agent if incompatible.
- Inspect classloaders and startup logs.

An incompatible extension can prevent the agent from starting even after rolling back the agent JAR.

### 6.3. Detecting Duplicate Instrumentation

After rollback, verify the agent no longer creates duplicate spans alongside starter/manual instrumentation. Inspect an HTTP request and a DB/RPC call:

- One server span for the inbound request.
- One client span for the corresponding outbound call.
- Valid parent/child IDs.
- Span names/kinds/attributes matching baseline.
- No two independent exporters emitting the same signal unintentionally.

If ownership between the agent and manual instrumentation changed before the rollback, restore the corresponding module enable/disable settings as well.

### 6.4. Canarying the Agent Rollback

Deploy one instance or a small workload group with the stable agent:

1. Verify JVM startup and readiness.
2. Send reproducible requests.
3. Inspect trace structure, metrics, and logs.
4. Compare latency/CPU/GC against baseline.
5. Check exporter failures and Collector accepted counts.
6. Expand rollout once canary passes decision gates.

The agent loads at JVM startup; changing the JAR/args generally requires restarting the process/pod. Do not expect replacing a mounted agent file on disk to update instrumentation in an already-running JVM.

## 7. Rolling Back the OpenTelemetry Collector

Collector rollback requires restoring both the binary/distribution and a compatible configuration. A newer config may reference fields or components absent in the older Collector.

### 7.1. Restoring Image Digests

Record beforehand:

- Distribution (core, contrib, custom, or vendor).
- Version and image digest.
- Component inventory/build manifest.
- Config validated against that image.
- Extensions and storage paths.

When rolling back, deploy the verified stable image digest. Do not change only a YAML tag if that tag could point to a different image.

### 7.2. Restoring Config Alongside Version

Restore the config snapshot matching the stable Collector:

- Receiver protocols/endpoints.
- Processor ordering and processor fields.
- Exporter endpoints, retry, and queue settings.
- Extensions and storage paths.
- Signal pipelines.
- TLS/auth references and environment substitutions.

Never run a newer config against an older binary if the config contains newer fields/components. Conversely, an older config may omit processors or fields required by a newer binary. Manage image and config as a coupled release pair.

Minimal illustrative configuration:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1400
    spike_limit_mib: 300
  batch:
    timeout: 5s

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

This is solely a pipeline example, not a universal rollback config. Use your environment's actual stable config and validate it with the exact binary before deploying.

### 7.3. Validating Before Rollout

Run validation with the exact Collector distribution/version being restored. Binary names vary across core, contrib, and custom builds.

Validation should confirm:

- Component IDs exist in the binary.
- Fields/schemas are supported by that version.
- Receivers, processors, and exporters are wired into proper pipelines.
- Extensions are declared and enabled properly.
- Config substitutions/TLS references resolve.

After validation, start a Collector canary and check startup logs, health extension, receiver accepted counts, exporter sent counts, and backend ingest. Config validation does not prove backend endpoints are reachable.

## 8. Queues, Checkpoints, and State During Collector Rollback

This is the area requiring the most care during Collector rollback. Not every telemetry state is compatible across versions.

| State | Storage location | Impact during rollback |
|---|---|---|
| In-memory exporter sending queue | Process memory | Lost when process stops/restarts |
| Persistent exporter queue | Storage extension/volume | Must verify format and cross-version compatibility |
| Filelog checkpoint | Storage extension/volume | Must verify checkpoint schema and file identity |
| Tail-sampling state | Usually Collector instance RAM | Lost on restart; in-flight traces awaiting decisions may drop |
| Batch processor buffer | RAM | Lost when process stops |
| Backend data | Backend storage | Usually unaffected by Collector rollback, though schemas/queries may differ |

### 8.1. Persistent Queue Compatibility

Never assume an older Collector version can read queue state written by a newer version. Before rolling back:

1. Check release notes and storage extension/component docs for backward compatibility.
2. If possible, let exporters drain queues before swapping images.
3. Record queue size, backlog, failed exports, and storage volume.
4. Preserve volumes and snapshots per storage policy if investigation is needed.
5. Do not delete or reformat queue directories just to make the older Collector start.
6. If the state format is incompatible, follow the vendor/component-supported recovery path; clearly document which batches may be lost.

If compatibility cannot be confirmed, do not blindly mount newer state into an older binary. Keep a safe copy and use a supported recovery method.

### 8.2. Filelog Checkpoints and Source Files

Filelog checkpoints track read offsets, but do not store source log files. When rolling back:

- Keep storage/checkpoint volumes if formats are compatible.
- Verify current and rotated files remain present per retention policy.
- Verify read permissions, inode/file identity, and rotation behavior.
- Confirm the receiver does not re-read entire files (causing duplicates) or skip unread tails.
- Compare log markers before and after rollback.

Do not delete checkpoints to "start fresh" without assessing consequences. Doing so can cause duplicates or dropped logs depending on `start_at`, file rotation, and operator settings.

### 8.3. Tail-Sampling State

Tail samplers buffer spans in memory until decision criteria are met or `decision_wait` expires. Restarting/rolling back can lose traces awaiting decisions. With trace-aware routing, confirm post-rollback topology still routes the same Trace ID to the same tail-sampling instance.

Do not expect an older Collector to recover in-memory sampling state from a stopped newer process. Document the affected time window and verify trace completeness once the system stabilizes.

## 9. Rolling Back the Collector in Kubernetes

Collectors may run as Deployment gateways, DaemonSet agents, or sidecars. Rollout/rollback mechanics differ by topology.

### 9.1. Deployment Gateway

For a Deployment, roll back both image and config to a known revision:

- Use immutable image digests.
- Restore matching ConfigMap/Secret references and config versions.
- Inspect rollout history before undoing.
- Canary one replica or use a dedicated gateway pool if architecture supports it.
- Check Service endpoints, readiness, and exporter queues after rollout.

Commands like `kubectl rollout undo deployment/<name>` or `helm rollback <release> <revision>` may fit your deployment workflow. Verify the target revision and config/secret references before running them; an undo command reverts the deployment revision without automatically guaranteeing persistent state compatibility.

### 9.2. DaemonSet Agent

DaemonSets typically run per node. Rollbacks must monitor node-by-node progression and avoid ingest gaps:

- Restore verified image/config versions.
- Watch updated/ready/available pods per node.
- Verify host mounts, filelog paths, and permissions.
- Check checkpoint volume lifecycle.
- Confirm every node resumes shipping logs/host metrics.

If the DaemonSet agent tails log files, altering volumes/checkpoints or file identity can affect catch-up reading and duplicates.

### 9.3. Sidecar Collector

Sidecars typically upgrade alongside application pods. Rolling back a sidecar image/config may trigger an application rollout. Check:

- App and sidecar share the exact same OTLP endpoint/port.
- Readiness/startup probes do not trigger restart loops.
- Pod termination grace period suffices for policy-compliant shutdown.
- App SDK does not keep sending to a changed sidecar port.
- Sidecar exporter queue and backend connectivity after app pods restart.

Do not assume a sidecar can roll back independently if deployment templates couple its version to the application release.

## 10. Canary, Rolling Rollback, and Blue-Green

Canaries limit blast radius while validating a rollback. For gateway Collectors, shift a fraction of workloads to a stable pool; for Java agent/SDK, deploy a small batch of application instances first.

```mermaid
flowchart TD
    A[Detect regression] --> B[Freeze further rollout]
    B --> C[Identify failing component]
    C --> D[Restore pinned stable artifact + config]
    D --> E[Deploy canary]
    E --> F{Decision gates pass?}
    F -->|No| G[Stop rollout and investigate]
    F -->|Yes| H[Expand rollout gradually]
    H --> I[Verify signals and backend]
    I --> J[Close rollback incident]
```

During the canary:

- Use the same synthetic markers for both stable and candidate.
- Compare accepted/refused/exported counts.
- Compare span structure, metric names/units, and log fields.
- Monitor request latency, CPU, memory, GC, and queues.
- Confirm backend queries match expected service versions and Resource attributes.

Where available, blue-green Collector pools enable faster traffic shift back to the stable pool. Account for potential duplicate ingest if apps send to both pools simultaneously and remember tail-sampling state is not shared across pools.

## 11. Rollback Priority by Incident Type

| Observed incident | Priority investigation/rollback order |
|---|---|
| Only one app fails after SDK dependency upgrade | Application dependency graph/code → app image → canary |
| JVM fails startup right after agent upgrade | Agent JAR/extensions/JVM args → app restart → canary |
| Multiple services lose data after Collector rollout | Collector config/image → receiver/pipeline/exporter → canary gateway |
| Only metrics missing after starter upgrade | Starter/registry/MetricReader → dependency alignment → metrics smoke test |
| Duplicate traces after agent rollout | Agent instrumentation modules and manual/starter ownership |
| Collector queue stops draining after upgrade | Backend endpoint/auth/compatibility first; assess queue state before restarting |
| Filelog drops/duplicates after Collector rollback | Checkpoints, file identity, rotation, and source retention |
| Backend queries break after semantic convention change | Instrumentation/schema/query compatibility; Collector rollback not always needed |

This prioritization helps isolate boundaries. When multiple components changed together, use deployment timelines and telemetry evidence to pinpoint the relevant change.

## 12. Backends and Semantic Conventions Post-Rollback

Rolling back producers/Collectors does not erase data already ingested by the backend from the newer version. For a period, the backend may hold two schemas/attribute sets:

- Different metric names or units before vs. after upgrade.
- Different Resource attributes or service versions.
- Changed HTTP/database/messaging semantic attributes.
- Changed log body/severity mappings.
- Different trace span names or instrumentation scopes.

Therefore:

1. Keep queries/dashboards compatible with both schemas if rollouts overlap.
2. Segregate data by service version or stable Resource attributes.
3. Never delete backend data simply to make dashboards match the baseline.
4. Check retention and indexing delays before declaring old/new data lost.
5. Document the time window containing mixed-version schemas.

If an SDK/agent rollback alters metric names or semantic conventions, revert queries to the stable schema or maintain dual-compatible queries during the transition.

## 13. Post-Rollback Verification

Do not close a rollback merely because deployments report Ready. Verify telemetry end-to-end:

### 13.1. Application

- JVM starts on stable JDK and agent/dependencies.
- Spring context starts with expected auto-configuration.
- No linkage errors or severe instrumentation warnings remain.
- HTTP/RPC/messaging spans are generated properly with unbroken propagation.
- Metric instruments/readers/callbacks are active.
- Logging appender/bridge emits exactly once.
- Request latency and JVM overhead return within acceptable baseline bounds.

### 13.2. Collector

- Binary/distribution and config match the stable pair.
- Receivers bind to the expected protocols/ports.
- Each signal pipeline has the right receivers, processors, and exporters.
- Receiver accepted/refused and processor drops stabilize.
- Exporter send failures/retries show no abnormal growth.
- Queue backlog drains rather than growing continuously.
- Persistent queue/checkpoint state is read in a supported manner.
- Pod readiness, restart counts, and CPU/memory remain stable.

### 13.3. Backend

- Fresh traces appear for synthetic requests.
- Metrics show fresh datapoints and query cleanly with expected temporality/names.
- Logs show fresh markers with accurate timestamps/severity/resources.
- Trace/log correlation works if enabled.
- No unexpected duplicate ingestion.
- Dashboards/alerts query the stable schema accurately.

## 14. General Rollback Runbook

Execute in order:

1. Log the incident, start time, affected signals, and affected services.
2. Halt candidate rollout to prevent expanding blast radius.
3. Identify the most recent change: SDK/starter, Java agent, or Collector.
4. Compare evidence across app → OTLP → Collector → backend to pick the boundary.
5. Retrieve the stable artifact/config/digest archived before rollout.
6. Verify compatibility across stable code, JDK, agent, SDK, Collector, and backend.
7. Inspect queue/checkpoint/storage state before restarting the Collector.
8. Restore one exact component and its paired configuration.
9. Deploy a canary and send synthetic markers for traces, metrics, and logs.
10. Check latency, JVM overhead, receiver/exporter metrics, and backend ingest.
11. If decision gates pass, expand rollback per rollout strategy.
12. If gates fail, halt expansion, preserve evidence, and investigate the next boundary.
13. Document any telemetry gaps/duplicates, queue loss, and schema overlap.
14. Update the compatibility matrix, artifact pinning, and rollback procedure post-incident.

## 15. Common Rollback Failures

| Symptom | Possible cause | Resolution |
|---|---|---|
| Downgraded SDK but app fails to start | Code still calls new APIs or API/SDK version skew | Restore matching code and aligned BOM |
| Downgraded agent but duplicate spans persist | Starter/manual instrumentation still creates overlapping spans | Clarify boundary owners and restore toggle configs |
| Stable agent fails to load | JVM args or extension JAR still belong to new version | Restore agent, extensions, and startup config together |
| Stable Collector fails config parse | Config uses fields/components from new version | Restore config snapshot paired with stable binary |
| Old Collector fails reading queue | Persistent state format is incompatible | Follow supported recovery path; keep volume snapshots |
| Filelog re-reads or skips logs | Checkpoint/file identity/rotation shifted | Inspect checkpoints and source retention |
| Tail sampling misses traces post-restart | In-memory decision state lost or routing shifted | Note affected sampling window and verify trace affinity |
| Backend queries remain empty | Tenant/time range/schema/query mismatch | Verify ingest and Resource attributes |
| Duplicate data during rollback | Stable/candidate pools export or scrape twice | Identify fan-out and separate ingest paths |
| Pod rolled back but app still hits wrong endpoint | Environment/ConfigMap/Secret not reverted with image | Revert config references alongside release |
| Queues keep growing | Backend or network issue still unresolved | Fix downstream bottleneck before expanding rollout |

## 16. Evidence to Preserve After an Incident

Record:

- Trigger and breached decision gates.
- Stable and candidate versions/digests.
- Before and after commit/config revisions.
- Start/end timestamps for rollout and rollback.
- Affected signals/services/instances.
- Queue/checkpoint state and estimated telemetry loss.
- Impact on request latency, CPU, memory, and GC.
- Before/after synthetic marker results.
- Backend schema/query changes.
- Root cause, preventive actions, and owner updating the compatibility matrix.

Never include credentials, tokens, or raw PII in incident records. Use versions, digests, metric snapshots, and permitted trace IDs to link evidence.

## 17. Key Takeaways

- Rollbacks must rely on measurable triggers and pinpoint the exact regressing component.
- Archive stable artifacts, configs, dependency trees, image digests, and smoke-test evidence before upgrading.
- SDK rollback requires aligning API/SDK/exporter/starter dependencies and any code using new APIs.
- Java agent rollback requires restoring the JAR, checksum, JVM args, extensions, and instrumentation settings.
- Collector rollback requires restoring the image and config as a compatible versioned pair.
- Never assume persistent queue/checkpoint state written by a newer Collector can be read by an older version.
- RAM queues, batch buffers, and tail-sampling state can be lost on restart; filelog checkpoints do not preserve source files.
- Use canary/rolling/blue-green per topology and avoid duplicate ingest during transitions.
- Backends may retain data from two semantic schemas; queries/dashboards must handle overlap.
- Post-rollback, verify application, Collector, and backend across traces, metrics, and logs.
- Never wipe queues/checkpoints or blindly restart repeatedly without understanding data state.
- Update the compatibility matrix and rollback runbook with evidence from the resolved incident.
