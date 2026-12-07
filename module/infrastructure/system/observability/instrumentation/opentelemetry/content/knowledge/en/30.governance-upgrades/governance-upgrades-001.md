# Compatibility Matrix Across JDK, SDK, Agent, Starter, and Collector

A Java application may compile and start successfully while telemetry still fails when observability components are incompatible with one another. For example: the Java agent does not support the running JDK runtime; a Spring Boot starter pulls in a different SDK than the dependency declared by the application; automatic instrumentation and manual instrumentation create duplicate spans; or the Collector binary does not include an exporter/processor declared in YAML. Therefore, compatibility must be managed as a matrix with clear versions, support scope, and test evidence.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications combine the JDK, OpenTelemetry API/SDK, Java agent or starter, instrumentation libraries, OTLP exporter, and Collector to collect traces, metrics, and logs. This article covers how to build a compatibility matrix, select and pin versions, inspect the dependency graph, verify Collector components, test protocols/schemas, and upgrade layer by layer with rollback capability.

## 1. Compatibility Is a Multi-Component Relationship

No single version number determines whether the entire system is compatible. At least the following layers must be checked:

| Layer | Components to record | Compatibility questions |
|---|---|---|
| Runtime | JDK vendor, major/minor, JVM flags, container base image | Is the runtime within the support baseline of the agent, SDK, and framework? |
| Framework | Spring Boot, Spring Framework, servlet container, HTTP/RPC libraries | Does instrumentation recognize the framework/APIs in use? |
| API/SDK | OpenTelemetry API, SDK, autoconfigure, exporters | Are the artifacts on the same release line and binary/API-compatible? |
| Instrumentation | Java agent, instrumentation libraries, manual instrumentation | Does instrumentation support the JDK/framework/library versions? Does it create duplicate spans? |
| Starter/bridge | Spring Boot starter, Micrometer bridge, logging appender | Does auto-configuration match the Boot line and avoid creating duplicate providers? |
| Transport | OTLP/gRPC, OTLP/HTTP, TLS, auth, proxy | Do the client and receiver share the same protocol, endpoint, and security settings? |
| Collector | Core/Contrib/custom distribution, component versions | Does the binary contain the exact receivers/processors/exporters/extensions and config schema? |
| Backend | Trace/metrics/logs ingest, OTLP support, semantic conventions | Does the backend accept the signals, attributes, temporality, and exemplars as sent by the application? |

Compatibility must be verified across the entire path: the application creates telemetry, the exporter sends it, the Collector receives and processes it, the backend stores it, and dashboards query it. The fact that two dependencies compile together does not prove the entire telemetry path works.

## 2. Building a Service Compatibility Matrix

The matrix should be an operational document updated with every upgrade. Record exact versions—do not just write "Java 17", "latest OpenTelemetry", or "Collector stable".

Sample template:

| Component | Tested version | Role | Evidence to retain |
|---|---|---|---|
| JDK vendor/distribution | `17.x`, specific vendor and build | Application runtime | `java -version`, image digest |
| Spring Boot | `3.x.y` | Application framework | Build file and startup log |
| Spring Framework | Version managed by Boot | Web/context lifecycle | Resolved dependency tree |
| OpenTelemetry Java agent | `2.x.y` | Auto-instrumentation | JAR checksum, startup args, agent logs |
| OpenTelemetry API/SDK | `1.x.y` or BOM-managed version | Manual instrumentation and SDK | Dependency lock/tree |
| OTLP exporter | Version from the same SDK release line | Export metrics/traces/logs | Runtime dependency tree and export test |
| Spring Boot starter/bridge | Specific artifact/version | Auto-configuration | Dependency graph and condition report |
| OpenTelemetry Collector | Distribution, version, image digest | Receive/process/export | Image digest, `components`/startup logs, config validation |
| Backend | Product/version/tenant | Ingest and query | Ingest test, trace/metric/log query |

Do not enter a version into the matrix merely because it is available on Maven Central or a container registry. "Supported" status must be backed by vendor release notes/support matrices and test results on the actual workload.

### 2.1. Compatibility Statuses Should Be Standardized

| Status | Meaning | Operational decision |
|---|---|---|
| Supported | Within the support range and has required test coverage | May be used per release policy |
| Tested | Internally tested, not yet confirmed officially supported | Conditional use, with documented limits |
| Compatible by protocol | Communicates via protocol, but component behavior not fully tested | Acceptable only at verified boundaries |
| Deprecated | Still works, but upstream recommends migrating away | Plan an upgrade |
| Unsupported | Outside the support range or missing required component/API | Do not select for new production deployments |
| Unknown | No evidence yet | Do not assume supported |

Separate "works in practice" from "officially supported upstream". A combination may pass a smoke test while still falling outside the support policy and posing risks during future upgrades.

## 3. JDK and Java Runtime Baseline

The JDK is the execution foundation for Spring Boot, the Java agent, the SDK, and instrumentation libraries. Each component release may set a different Java baseline, which can change across major releases.

When evaluating the JDK, record:

- JDK vendor and distribution, such as Eclipse Temurin, Amazon Corretto, or Oracle JDK.
- Major version and specific build.
- JVM implementation and flags.
- Runtime image/digest in the container.
- Classloader/module settings, security manager if still used, and native library dependencies.
- Architecture/OS if the agent or exporter has platform-dependent components.

### 3.1. Distinguishing Compile JDK and Runtime JDK

An application can be compiled with a newer JDK yet run inside a container with an older JRE/JDK. Inspect the actual runtime inside the process, not just the build toolchain.

For example:

```bash
java -version
javac -version
```

`javac -version` reflects the compiler invoked in the check environment; `java -version` inside the running container reveals what the runtime process actually uses. For containers, run the command inside the exact image/pod or record build metadata and the image digest.

### 3.2. Checking Class File and Bytecode Baseline

Instrumentation libraries may be built with a higher bytecode level than the application's runtime JDK. When that happens, `UnsupportedClassVersionError` may occur before instrumentation even runs.

Check:

- The application's bytecode target.
- The bytecode baseline of agent extensions or additional instrumentation libraries.
- The minimum Java runtime listed in release notes.
- Whether transitive dependencies raise the Java baseline.

Do not infer runtime support solely from the application compiling cleanly. The agent can be loaded before Spring Boot starts and fail during JVM startup.

### 3.3. JDK Vendor and JVM Differences

JDK distributions that conform to the Java specification can still differ in builds, flags, container awareness, TLS providers, or native runtime behavior. When changing vendors or base images, re-run smoke tests for:

- JVM startup with `-javaagent`.
- HTTP/gRPC instrumentation.
- TLS handshake to the Collector.
- JVM/runtime metrics.
- Shutdown and exporter flush.
- Memory/CPU overhead in the container.

## 4. Spring Boot and Spring Framework Compatibility

Spring Boot manages many dependencies through dependency management. Observability starters or bridges must be compatible with the Boot line, Spring Framework, servlet stack, Micrometer, and logging implementation.

Items to verify:

- Resolved Spring Boot version and Spring Framework version.
- Spring MVC vs. WebFlux; servlet container vs. reactive runtime.
- Micrometer Observation/Metrics versions managed by Boot.
- Logging backend: Logback, Log4j2, or JUL bridge.
- HTTP client/server libraries and their versions.
- Auto-configuration conditions and bean lifecycle.

### 4.1. A Spring Boot Starter Is Not the Java Agent

A starter typically integrates with the Spring application context and auto-configuration. The Java agent is loaded at the JVM level and instruments supported libraries without requiring substantial application code changes.

| Integration approach | Strengths | Risks to control |
|---|---|---|
| Java agent | Broad instrumentation for supported frameworks/client libraries; deployed via JVM args | May instrument the same boundary as starter/manual code; requires checking agent and library compatibility |
| Spring Boot starter | Configured via Spring context, convenient for SDK injection and bean management | Depends on Boot line, auto-configuration, and dependency management |
| Manual SDK/API | Full control over instrumentation and semantics | Must manually manage provider, reader, exporter, lifecycle, and propagation |
| Agent + manual API | Uses agent for auto-instrumentation, API for domain spans/metrics | Must clearly divide ownership; avoid creating duplicate providers/exporters or duplicate spans |

Do not assume installing both the agent and a starter simultaneously is better. If both are used, clarify which component owns server/client span creation, logging correlation, metrics readers, and exporters. Run integration tests to detect duplicate spans or two export paths for the same signal.

### 4.2. Spring Boot Major Upgrades

A Spring Boot major upgrade can change the Java baseline, Spring Framework, servlet APIs, Micrometer, logging, and auto-configuration behavior. When upgrading Boot, upgrade/test the corresponding starter and verify agent instrumentation against the new framework version.

Specifically check:

- `javax.*` and `jakarta.*` namespace transitions in relevant stacks.
- Servlet container and web framework instrumentation.
- WebFlux/Reactor Context propagation.
- Micrometer bridge and Observation conventions.
- Logging appender/bridge, especially when changing the logging backend.
- Auto-configuration ordering and conditional beans.

Never bump only the Boot version while leaving all starters/bridges unchanged without inspecting the dependency tree and startup condition report.

## 5. OpenTelemetry Java API and SDK Version Alignment

The OpenTelemetry Java API is the contract called by instrumentation code. The SDK provides implementations such as tracer/meter providers, samplers, processors, readers, and exporters. Related artifacts should be managed along a single compatible release line.

Common artifacts:

- `opentelemetry-api`
- `opentelemetry-context`
- `opentelemetry-sdk`
- `opentelemetry-sdk-trace`
- `opentelemetry-sdk-metrics`
- `opentelemetry-sdk-logs` if using the corresponding logs SDK
- `opentelemetry-exporter-otlp`
- Instrumentation libraries and semantic conventions artifacts

Do not declare arbitrary versions on individual artifacts. Use the OpenTelemetry BOM or project-approved dependency management to keep artifacts in the same release family.

### 5.1. Maven BOM

Illustrative dependency management example:

```xml
<properties>
    <otel.version>1.x.y</otel.version>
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

<dependencies>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-api</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-sdk</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

`1.x.y` is a placeholder, not a version to copy verbatim into production. Pick a tested BOM release; add exporter and instrumentation artifacts as needed. Check whether a starter brings its own BOM or dependency constraints so two BOMs do not override one another.

### 5.2. Gradle Platform

Example:

```kotlin
dependencies {
    implementation(platform("io.opentelemetry:opentelemetry-bom:1.x.y"))
    implementation("io.opentelemetry:opentelemetry-api")
    runtimeOnly("io.opentelemetry:opentelemetry-sdk")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
```

If a Spring Boot plugin or starter imports another dependency platform, inspect dependency constraints and resolved versions. Do not use forced resolution to pin a single artifact to a desired version without verifying whether the other artifacts are compatible.

### 5.3. API/SDK Version Skew

Version skew between the API and SDK can cause linkage errors or unexpected behavior, especially when code uses a newer API against an older runtime SDK. Symptoms may include:

- `NoSuchMethodError` or `NoClassDefFoundError`.
- `ClassCastException` due to classloader/version conflicts.
- Instruments being created while the provider/reader fails to operate.
- The exporter not supporting the data model or configuration expected by code.

Inspect the resolved dependency tree, avoid duplicate versions, and use a BOM for alignment. When starters pull dependencies transitively, verify the final resolved versions after Maven/Gradle resolution completes.

## 6. Java Agent Version Is Independent of the Application's SDK BOM

The Java agent is usually distributed as a standalone JAR loaded via `-javaagent`. The agent version is not automatically managed by the Maven BOM used for application dependencies.

Record:

- Agent release/version and checksum.
- Java runtime baseline of the agent.
- Enabled/disabled instrumentation modules.
- Compatibility of each instrumentation with framework/library versions.
- OTLP exporter behavior and defaults of that agent release.
- Additional extension JARs and their compatibility with the agent API.

JVM startup example:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=orders-api \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -jar app.jar
```

The paths and properties are examples. In production, pin the image/JAR digest and manage configuration through the deployment system. Never download the "latest" agent at process startup, because the same image could exhibit different behavior across deployments.

### 6.1. Agent Classloader and Application Dependencies

The Java agent uses its own classloader/instrumentation mechanism. Do not assume an SDK dependency on the application classpath will always replace the SDK used by the agent or vice versa.

If the application uses the agent for auto-instrumentation and the OpenTelemetry API for custom spans:

- Use an API compatible with the agent instrumentation contract.
- Obtain the global `OpenTelemetry` instance in the manner supported by the agent/autoconfigure if sharing the provider.
- Do not instantiate a second SDK provider unless there is an explicit isolation goal.
- Do not bundle another instrumentation runtime just to add a manual span.
- Test classloader boundaries and shutdown behavior.

## 7. Spring Boot Starter, Micrometer, and Logging Bridges

A starter can configure the SDK/provider, exporter, resource attributes, and instrumentation bridges via Spring auto-configuration. The starter version must be compatible with the Boot/Spring line and the OpenTelemetry artifacts it pulls in.

When using Micrometer alongside OpenTelemetry, clarify:

- Which Micrometer registry metrics are being recorded to.
- Whether there is an OpenTelemetry MeterProvider or a bridge/registry exporting metrics.
- Whether Observation instrumentation produces spans or only metrics.
- Whether two exporters are exporting the same metric.
- Whether metric names/attributes change due to conventions or bridge versions.

For logs, identify which logging appender/bridge produces OTLP logs and how trace context is attached to log records. Do not add multiple appenders sending the same event to the same backend without a deduplication strategy.

### 7.1. Inspecting Auto-Configuration

When a starter does not initialize as expected:

1. Enable the condition evaluation report in a test environment.
2. Confirm that the auto-configuration class is discovered.
3. Check whether a bean backed off because the application declared a bean of the same type.
4. Confirm that the exporter/reader is created and registered on the provider.
5. Check bean shutdown lifecycle.
6. Verify the effective environment/property configuration.

An application may start normally while the starter backed off due to a custom bean, leaving no reader/exporter that developers assumed the starter would create.

## 8. Collector Distribution and Component Compatibility

The OpenTelemetry Collector can be packaged into multiple distributions. Not every binary contains the same receivers, processors, exporters, or extensions.

| Distribution type | Characteristics | Questions to verify |
|---|---|---|
| Core/minimal | Contains only the core component set built into the distribution | Does YAML reference components absent from the binary? |
| Contrib | Includes many additional community components | Is the component still supported and does the config schema match the version? |
| Custom distribution | Built with a custom manifest/component set | Does the build manifest pin the exact modules and versions? |
| Vendor distribution | Includes vendor-specific components and extensions | Does it change behavior, support windows, or config fields? |

A syntactically valid YAML file can still fail if the binary lacks the corresponding component factory. When selecting an image, record the distribution, version, image digest, and component inventory.

### 8.1. Component IDs and Pipeline Wiring

Example YAML declaring an exporter:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
```

The component ID `otlp/backend` must match exactly between the top-level declaration and the pipeline. If you change the exporter type or component ID, update every referencing pipeline. A receiver/processor/exporter declared at top level but not referenced in `service.pipelines` will not automatically run in that pipeline.

### 8.2. Validating Configuration with the Exact Binary

Validate configuration using the same distribution/version as the image to be deployed. Common command example:

```bash
otelcol-contrib validate --config=collector.yaml
```

The binary name may be `otelcol`, `otelcol-contrib`, or a custom binary; check the CLI of the exact image. Validation catches missing components, wrong fields, or invalid configuration; it does not prove the backend endpoint is reachable or that real payloads are processed properly.

## 9. OTLP Protocol Compatibility Between SDK/Agent and Collector

The application and Collector must agree on protocol, endpoint, TLS, and authentication.

| Protocol | Common port convention | Endpoint |
|---|---:|---|
| OTLP/gRPC | 4317 | gRPC receiver host/port |
| OTLP/HTTP protobuf | 4318 | HTTP endpoint with signal paths such as `/v1/traces`, `/v1/metrics`, `/v1/logs` |

Ports are conventions; configurations may use different ports. Do not append HTTP signal paths to a gRPC endpoint. When using a shared endpoint vs. per-signal endpoints, verify the URL rules of your SDK/agent version.

Transport compatibility checks:

- Does the SDK/agent support the chosen protocol?
- Has the Collector receiver enabled that protocol?
- Does the load balancer/proxy support gRPC/HTTP2 if needed?
- Do TLS CA/SAN/client certificates match?
- Are authentication headers/tenant metadata forwarded?
- Are timeout, retry, and compression supported by both sides?
- Does the proxy/ingress preserve HTTP paths and content types?

Protocol compatibility at the wire-format level does not guarantee identical SDK/Collector feature parity. For example, an exporter may send spans successfully, while metrics temporality, logs body mapping, or exemplar support require separate verification.

## 10. Per-Signal Compatibility

Traces, metrics, and logs have different lifecycles and maturity levels. Evaluate each signal separately instead of concluding "OTLP works" after a trace smoke test.

| Signal | Application requirements | Collector requirements | Evidence |
|---|---|---|---|
| Traces | TracerProvider, sampler, span processor, exporter | OTLP receiver traces pipeline and trace exporter | Trace has correct root/child spans, resource, and status |
| Metrics | MeterProvider, MetricReader, aggregation, exporter or scrape endpoint | OTLP/prometheus receiver and metrics pipeline | Counter/histogram/gauge have datapoints and correct temporality |
| Logs | Logging bridge/appender or logs SDK/exporter | OTLP/filelog receiver and logs pipeline | Correct body, severity, timestamp, Resource, and trace context |

An agent version may have stable support for traces and metrics while logs integration has a different support level. Check release notes and feature status for the exact version before enabling all signals.

## 11. Semantic Conventions and Schema Evolution

Semantic conventions define attribute names and their meanings—such as HTTP method, route, server address, database operation, and messaging attributes. When conventions change, backend queries or dashboards may stop matching even though telemetry is still exported.

Factors to manage:

- Java agent/instrumentation versions may rename or add attributes.
- Manual instrumentation must align with active conventions.
- Spring/Micrometer bridges may map metric names differently than the pure OTel SDK.
- Collector transforms may rename/drop attributes.
- Backends may apply custom mapping or normalization.
- `schema_url`/schema version may indicate the convention schema attached to a Resource or instrumentation scope.

Before upgrading instrumentation versions, compare before/after payloads for an HTTP request, DB call, RPC, and message. Inspect service identity, route, status, exception, messaging attributes, metric names, and units. Update dashboards/alerts if schema changes are intentional.

Do not use raw URLs, user IDs, or request IDs as semantic attributes just because they are easy to query; conventions do not replace cardinality and privacy policies.

## 12. Version Skew and Common Failures

| Symptom | Possible cause | How to verify |
|---|---|---|
| `UnsupportedClassVersionError` | Agent/library bytecode requires a newer JDK than runtime | Check Java baseline and class file level |
| `NoSuchMethodError` | API/SDK/exporter versions are misaligned | Inspect resolved dependency tree and BOM |
| `NoClassDefFoundError` | Missing artifact or classloader conflict | Check runtime classpath/agent logs |
| App starts but emits no metrics | Reader not registered or starter auto-config backed off | Check MeterProvider/reader beans and SDK config |
| Duplicate spans | Agent, starter, and manual instrumentation all instrument one boundary | Compare span names/kinds and disable one owner |
| Collector reports unknown component | Binary lacks component or ID/type is wrong | Check distribution/component inventory |
| Collector config parse fails after upgrade | Field changed/deprecated or new schema | Validate with new binary and read migration notes |
| HTTP works while gRPC fails | Proxy/HTTP2/TLS or protocol mismatch | Test from the exact network namespace and inspect transport |
| Traces present but metrics/logs missing | Different signal readers/exporters/pipelines | Check each signal separately |
| Dashboards blank after agent upgrade | Semantic convention or Resource attribute changed | Compare payloads and query filters |
| Tail sampling drops or misses traces | Routing or state/policy incompatible with topology | Check trace-aware routing and sampling metrics |
| Shutdown loses data | SDK/Collector shutdown or queue semantics differ from expectations | Test force flush, retry, and persistent queue |

## 13. Minimum Testing Matrix

You do not need to test every JDK × Boot × agent × SDK × Collector combination if the space is too large. Select supported combinations, combinations currently running in production, and high-risk combinations.

| Test | Goal | Artifacts to retain |
|---|---|---|
| JVM startup | Agent/SDK loads on actual JDK | Startup logs, `java -version`, process args |
| Framework smoke test | HTTP, DB, RPC, and messaging instrumentation | Spans with proper kind/attributes and no duplicates |
| Manual API test | API/SDK version compatibility | Exported custom span/counter/histogram |
| Spring auto-config test | Starter creates expected beans and reader/exporter | Condition report, bean graph, metrics/logs output |
| OTLP gRPC test | App ↔ Collector gRPC | Receiver accepted and exporter/backend receives data |
| OTLP HTTP test | App ↔ Collector HTTP/protobuf | Correct signal paths, status codes, and payloads |
| Signal completeness | Traces, metrics, and logs operate independently | Smoke marker per signal |
| Collector config validation | Component/schema present in distribution | Validation output and startup logs |
| Semantic convention diff | Upgrade introduces no unexpected schema changes | Payload snapshots and query checks |
| Load test | Overhead, throughput, and queue capacity | CPU/RAM/latency/queue/error metrics |
| Shutdown test | Flush/retry/queue behavior | Final data, exit logs, and queue state |
| Rollback test | Revert to previous version/config pair | App and Collector start and resume ingesting |

## 14. Selecting Risk-Based Test Combinations

A practical strategy includes:

1. **Baseline:** the combination currently running in production, used as the comparison benchmark.
2. **Target:** the planned JDK/framework/agent/SDK/Collector upgrade combination.
3. **Boundary:** the lowest and highest JDKs within the application's support range.
4. **Integration:** actual Spring Boot major line, HTTP client/server, gRPC, and broker versions.
5. **Distribution:** the exact Collector core/contrib/custom production image.
6. **Failure:** backend unavailable, TLS/auth failure, queue full, and Collector restart.
7. **Rollback:** reverting to the prior version/config without corrupting persistent queues or schemas.

If multiple layers change at once, run dedicated tests on the final combination and preserve baseline artifacts/configs for comparison. In large systems, maintain a compatibility lane for upcoming releases alongside the current production lane.

## 15. Layer-by-Layer Upgrade Procedure

Upgrading sequentially helps pinpoint which change caused a regression:

### Step 1: Lock the Baseline

- Record JDK, Spring Boot, agent, SDK, starter, Collector, and backend versions.
- Save image/JAR digests and the resolved dependency tree.
- Record effective configuration, pipelines, and smoke-test output.
- Define SLOs for telemetry loss, delay, overhead, and cardinality.

### Step 2: Check Release Notes and Support Ranges

- Review JDK baseline and framework compatibility.
- Check API/SDK/exporter release alignment.
- Review agent instrumentation support and breaking changes.
- Check starter/Boot compatibility.
- Verify Collector component availability and config migrations.
- Verify backend OTLP/signal support.

### Step 3: Upgrade One Layer in Staging

For example, if upgrading the Java agent, keep the JDK, Spring Boot, SDK dependencies, and Collector at the current baseline. Run startup, HTTP/RPC/messaging smoke tests, metrics/logs tests, load tests, and shutdown tests.

### Step 4: Upgrade Collector Separately

- Pin the image digest.
- Validate config with the target binary.
- Check component inventory and storage compatibility.
- Canary a single instance.
- Verify traces, metrics, and logs.

### Step 5: Upgrade SDK/Starter or Spring Boot

- Use BOM/dependency constraints.
- Inspect the resolved dependency graph.
- Check auto-configuration and duplicate instrumentation.
- Re-run framework integration tests.

### Step 6: Canary and Rollout

- Route a portion of traffic or a subset of workloads through the new version.
- Compare accepted/refused/exported data, span structure, metric names, log fields, and resource attributes.
- Monitor CPU, memory, GC, queues, latency, and backend ingest.
- Increase rollout only when criteria are met.

### Step 7: Rollback if Necessary

- Restore the verified JAR/image and config pair.
- Verify compatibility of persistent queue/checkpoint state.
- Restore dashboards/queries if semantic conventions changed.
- Confirm there is no duplicate ingest or prolonged gap.

## 16. Version Pinning and Supply Chain Management

Do not use `latest`, open version ranges, or unverified artifact downloads in production. Pin:

- JDK container image by immutable tag or digest.
- Java agent JAR by release and checksum.
- Maven/Gradle dependency versions via BOM/lockfile.
- Spring Boot plugin/starter versions.
- Collector image by distribution, version, and digest.
- Custom Collector build manifest and component versions.

Supply chain processes should include source checksum/signature verification, dependency scanning, and change control. If an agent extension or custom Collector component is added, record its source, version, license, and support owner.

Do not automatically upgrade telemetry components alongside application dependencies without compatibility tests. An observability change can impact every request even when business code is unchanged.

## 17. Configuration Governance and Ownership

A matrix is only valuable if it is clear who is responsible for updating it:

| Item | Suggested owner | Maintenance duties |
|---|---|---|
| JDK/base image | Runtime/platform team | Support window, security patches, and runtime tests |
| Spring Boot/starter | Application platform team | BOM, auto-configuration, and framework compatibility |
| OTel API/SDK/agent | Observability platform team | Version policy, instrumentation tests, and release notes |
| Collector distribution/config | Observability operations | Component inventory, config validation, rollout/rollback |
| Backend/dashboards | Observability operations | Signal ingest, schema, retention, and query compatibility |
| Service instrumentation | Service team | Custom spans/metrics, attributes, privacy, and test coverage |

Every change should record an owner, review date, before/after versions, upgrade rationale, test evidence, and rollback path. Never allow a service to pull an out-of-policy agent/starter version without documentation.

## 18. Sample Compatibility Decision Record

```yaml
runtime:
  jdk_vendor: "Eclipse Temurin"
  jdk_version: "17.x.y"
  image_digest: "sha256:<approved-digest>"
framework:
  spring_boot: "3.x.y"
opentelemetry:
  java_agent:
    version: "2.x.y"
    checksum: "<verified-checksum>"
  api_sdk_bom: "1.x.y"
  starter: "<artifact-and-version-or-none>"
collector:
  distribution: "contrib"
  version: "0.x.y"
  image_digest: "sha256:<approved-digest>"
  components:
    - otlp
    - batch
    - memory_limiter
    - otlp_exporter
compatibility:
  status: "tested"
  test_run: "<pipeline-run-or-report-id>"
  checked_at: "<YYYY-MM-DD>"
  owner: "observability-platform"
```

This is a reference format, not a mandatory schema. Placeholders must be replaced with verified values; never store credentials or tokens in compatibility files.

## 19. Key Takeaways

- Compatibility is a relationship across the JDK, Spring Boot/framework, API/SDK, agent, starter, Collector, and backend.
- Record exact versions, vendors, image/JAR digests, and dependency trees; do not use "latest" as a version policy.
- Compile JDK and runtime JDK can differ; check the baseline and bytecode of the agent and dependencies.
- The Java agent is a separate artifact and is not automatically managed by the Maven BOM.
- Use BOM/dependency management to keep OpenTelemetry API/SDK/exporter artifacts on the same release line.
- A starter must be compatible with the Spring Boot line, auto-configuration, Micrometer, and logging stack.
- Combining an agent, starter, and manual instrumentation requires clear ownership to avoid duplicate spans/providers/exporters.
- Collector core, contrib, custom, and vendor distributions ship different component sets.
- Validate configs with the exact target Collector binary/version; valid syntax does not prove backend connectivity.
- Test OTLP/gRPC and OTLP/HTTP separately; ports 4317/4318 are merely common conventions.
- Evaluate traces, metrics, and logs independently because reader/exporter/component support can differ.
- Semantic convention changes can break existing dashboards/queries even while telemetry continues to export.
- Upgrade one layer at a time, canary, measure overhead, and keep a verified rollback version/config pair.
- The matrix must include supported/tested/unknown status and an owner responsible for updates.
