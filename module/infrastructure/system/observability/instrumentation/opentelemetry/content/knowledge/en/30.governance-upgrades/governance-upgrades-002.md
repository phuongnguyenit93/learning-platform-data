# Distinguishing Specification Versions from Library or Distribution Versions

When upgrading OpenTelemetry in a Java/Spring Boot application, a single version number does not describe the entire state of the system. The OpenTelemetry specification, Java API/SDK, Java Agent, instrumentation libraries, semantic conventions, OTLP protocol, Collector distribution, and backend are released on independent cadences. They have compatibility relationships, but they do not share a single version number and do not upgrade together automatically.

For example, an application might use a new Java Agent version while the Collector remains on an older release; the API/SDK is managed via a BOM, but the Java Agent is not inside that BOM; Collector contrib includes components absent from Collector core; semantic conventions have renamed an attribute while instrumentation still emits the old schema. Looking only at a version number or a `latest` tag makes it easy for operations teams to mistakenly conclude the entire stack is synchronized.

This article distinguishes these version layers, explains the meaning of the specification version and schema URL, covers managing Java dependencies via BOM, pinning the Java Agent and Collector distribution, evaluating compatibility, and following a controlled upgrade workflow for Java/Spring Boot applications and telemetry pipelines.

## Independent Version Layers

An OpenTelemetry deployment typically involves multiple coexisting layers:

| Layer | What the version describes | Example components |
|---|---|---|
| OpenTelemetry specification | Standard rules and contracts for API, SDK, data model, and protocol | Traces, Metrics, Logs, Context, OTLP |
| Language API/SDK | API and SDK implementation in a language | OpenTelemetry Java API, SDK |
| Instrumentation | How a framework, library, or application is instrumented | Spring, servlet, JDBC, Kafka instrumentation |
| Java Agent distribution | Bundled agent, SDK/autoconfigure, and packaged instrumentation set | OpenTelemetry Java Agent |
| Semantic conventions | Standard attribute names and structure for operations/resources | HTTP, database, messaging conventions |
| Schema version / schema URL | Schema version describing how to interpret telemetry attributes | Schema URL on Resource or Instrumentation Scope |
| OTLP protocol | OTLP data transport contract over gRPC or HTTP/protobuf | OTLP receiver/exporter |
| Collector distribution | Binary/container version and bundled component set | Core, contrib, Kubernetes Collector |
| Backend | Capability to ingest, store, query, and display telemetry | Trace, metrics, and logs backend |
| Runtime/framework | Execution platform for the application and instrumentation | JDK, Spring Boot, servlet container |

~~~mermaid
flowchart TD
    A["OpenTelemetry specification"] --> B["Java API / SDK"]
    A --> C["OTLP protocol"]
    A --> D["Semantic conventions"]
    B --> E["Java Agent / instrumentation"]
    D --> E
    E --> F["Spring Boot application"]
    E --> G["OTLP exporter"]
    C --> G
    G --> H["Collector distribution + components"]
    C --> H
    H --> I["Backend"]
    D --> I
~~~

Layers can be compatible even with different version numbers. Conversely, two components with similar version numbers can still be incompatible if one uses a component, schema, or feature the other does not yet support.

## OpenTelemetry Specification Version

The OpenTelemetry specification is a standard document describing the behavior implementations must follow. It is not a Maven dependency, a Java Agent JAR, or a Collector image. The specification version identifies a published milestone of the standard rules; the Java SDK version identifies a specific implementation release of those APIs/SDKs.

The specification covers multiple areas:

- Traces, Metrics, and Logs data models/APIs.
- Context propagation and shared concepts such as Resource.
- SDK behavior, sampling, aggregation, and export.
- OTLP protocol and transport requirements.
- Stability, compatibility, and data interpretation requirements.

Do not assume every implementation matches the specification version number. When evaluating a feature, check whether the implementation version supports that part of the spec and check the stability level of the corresponding API/component.

For example, a specification may define Logs API behavior, yet the Java SDK or instrumentation version used by an application might not yet provide all required capabilities. The spec serves as the reference standard; implementation release notes and documentation tell you which version implements a given feature.

## Java API, SDK, and BOM

OpenTelemetry Java comprises multiple Maven artifacts. The API is the contract instrumentation calls to produce telemetry; the SDK provides implementations, processors, samplers, readers, and exporters. These artifacts are version-linked and should be managed consistently.

Example using the OpenTelemetry BOM in Maven:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry</groupId>
      <artifactId>opentelemetry-bom</artifactId>
      <version>1.x.y</version>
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
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
  </dependency>
</dependencies>
~~~

`1.x.y` is a placeholder that must be replaced with a selected and tested BOM version. The BOM aligns artifacts belonging to that Java release train; it does not prove that the Java Agent, Collector, semantic conventions, or backend share the same version.

Key principles:

- Use the BOM to manage API, SDK, and exporter artifacts on the same release train when the project manages its own SDK.
- Avoid declaring individual artifact versions that unintentionally skew API/SDK/exporter versions.
- Inspect the dependency tree to detect whether a framework starter pulls in a different version.
- When using a Spring Boot starter or Micrometer bridge, verify that the Spring Boot BOM and OpenTelemetry dependency management do not conflict or override each other.
- Do not initialize an additional SDK/provider if the Java Agent or auto-configuration already owns the provider.

Gradle also needs a centralized version source, such as a platform/BOM. Whether using Maven or Gradle, the goal is to trace accurately which artifacts resolve at runtime and during testing.

## Instrumentation Libraries and the Java Agent Have Their Own Lifecycle

An instrumentation library is not synonymous with the API/SDK. It knows how to create spans/metrics for a specific framework or library. Instrumentation can be consumed as a standalone dependency, integrated into a starter, or packaged inside the Java Agent.

The Java Agent is a distribution: it typically bundles the SDK/autoconfigure along with many instrumentation modules. Therefore:

- The Java Agent version is the version of the agent bundle being deployed.
- You cannot deduce the application's independent Java API/SDK version solely from the agent version without checking artifact contents/release notes.
- Instrumentation modules inside the agent are updated with the agent release; they generally cannot be upgraded independently.
- If using standalone instrumentation libraries, manage their versions via the project's compatibility matrix and dependency management.
- Do not enable both the Java Agent and manual/starter instrumentation for the same integration if doing so creates duplicate spans or duplicate metrics.

When upgrading the Java Agent, verify JDK compatibility, Spring Boot/framework versions, enabled instrumentation modules, exporter configuration, semantic convention migrations, and custom extensions. A successfully loaded agent JAR only confirms the JVM can load the agent; it does not prove every instrumentation works properly.

## Semantic Conventions Are Another Version

Semantic conventions define attribute names, data types, values, and operation naming for domains such as HTTP, database, messaging, RPC, and Resource. They evolve independently of Java SDK and Collector releases.

A new instrumentation release may migrate from old attributes to new attributes. For example, HTTP attributes may transition from `http.method` to `http.request.method`, or from `http.status_code` to `http.response.status_code`. Renames cause existing dashboards, alerts, queries, and processor rules to stop matching until updated.

When reviewing semantic conventions, check:

- Which convention applies to which signal and instrumentation.
- Whether attributes are stable, development, or deprecated.
- Whether key names, data types, or value sets have changed.
- Whether instrumentation emits both old and new keys concurrently during a migration window.
- Whether dashboards, Collector transforms/filters, or backend mappings rely on old keys.

Do not infer the semantic convention version from the Java SDK version. Two Java Agent releases can change conventions even with a minor API/SDK version bump; conversely, a newer SDK can run with instrumentation that still emits older conventions.

### Schema URL Is Not the SDK Version

Resource and Instrumentation Scope can carry a `schema_url` indicating the schema used to interpret attributes. Schema URL helps consumers identify which schema the data follows and can assist schema translation where supported.

Schema URL:

- Is not the Java SDK version.
- Is not the Collector distribution version.
- Is not the OTLP protocol version.
- Does not automatically guarantee that every backend or Collector will convert old attributes to new ones.

When a schema changes, check whether instrumentation attaches the appropriate schema URL, whether the Collector/backend supports translation, and under which schema data is stored. If a pipeline merely forwards raw attributes, adding a schema URL will not fix key names in dashboards automatically.

## OTLP Protocol Version and Transport

OTLP is the protocol for transmitting traces, metrics, and logs. It supports transports such as gRPC and HTTP/protobuf. Protocol version and transport are not the Java Agent or Collector image version.

Combinations to verify include:

| Sender | Receiver | Questions |
|---|---|---|
| Java OTLP exporter | Collector OTLP receiver | Does the receiver support the desired protocol/transport and signals? |
| Collector OTLP exporter | Backend OTLP endpoint | Does the backend support the encoding, signal, and response semantics? |
| Prometheus scrape exporter/endpoint | Prometheus-compatible backend | Are the metric exposition format and label mappings compatible? |
| Collector receiver | Gateway/proxy | Are HTTP/2, gRPC, TLS, paths, and timeouts forwarded properly? |

Do not assume switching from `grpc` to `http/protobuf` is just a port change. Endpoints, paths, TLS, proxy behavior, and server capabilities can differ. Test the exact protocol configured in the Java Agent/SDK and the exact Collector receiver.

When the protocol changes, consult OTLP release notes/specs to verify wire-format and feature compatibility. A newer client may still send basic data to an older server while missing newer capabilities; a successful connection does not mean all semantics are compatible.

## Collector Version and Collector Distribution

The Collector is a separate project with its own release cadence and packaging. Distinguish between:

- **Core distribution:** packages the core set of components.
- **Contrib distribution:** adds many community-maintained receivers, processors, exporters, and extensions.
- **Kubernetes distribution or vendor distribution:** selects components and patches tailored to a specific environment.

Two distributions can share the same version number yet contain different components. A configuration using a receiver or processor present only in contrib will fail to run if switched to the corresponding core image. Component maturity also varies: stable, beta, or alpha components have different compatibility guarantees and change rates.

When upgrading the Collector:

- Pin a specific image tag; never use `latest` in production.
- Record the distribution, version, and component inventory.
- Check release notes and component deprecations/removals.
- Validate configs using the exact binary/image to be deployed.
- Verify schemas for `service.telemetry`, receivers, processors, exporters, and extensions.
- Verify queue/storage behavior, memory limiter, tail sampling, and exporter retries.
- Run a canary before rolling out across the entire gateway/agent pool.

A configuration valid for Collector contrib is not necessarily valid for core. Similarly, a component present in an older release may be renamed, change maturity, or be removed in a newer release.

## The Backend Is Also Part of Compatibility

A backend may support some OTLP signals or semantic conventions while lacking support for other features. Common differences include:

- Accepting traces and metrics, while not yet accepting logs via the configured OTLP path.
- Supporting OTLP HTTP while not supporting gRPC at a given endpoint.
- Enforcing limits on attributes, events, links, histograms, or temporality.
- Mapping Resource attributes into labels using custom rules.
- Varying levels of support for exemplars or schema translation.
- Enforcing cardinality, payload size, rate, and retention limits.

Do not conclude the backend is compatible solely because the Collector exporter reports success. Check backend ingest/rejected counters, query sample data, and verify semantic attributes after storage.

## Compatibility Matrix

Before upgrading, build a table for the active stack:

| Component | Current version | Target version | Evidence required |
|---|---|---|---|
| OpenTelemetry specification | Referenced release/tag | Target spec release | Feature requirements and stability |
| Java API/SDK | Actual dependency tree | Target BOM | API/SDK compatibility and JDK |
| Java Agent | Current agent JAR/image | Target agent release | Release notes, framework matrix |
| Instrumentation | Agent modules/starter/libs | Target module versions | Framework/driver support |
| Semantic conventions | Current attributes/schema | Target convention | Attribute migration and dashboard impact |
| OTLP protocol | gRPC or HTTP/protobuf | Target protocol/feature | Exporter/receiver/backend support |
| Collector | Distribution and version | Target distribution/version | Component inventory and config validation |
| Backend | Product/version/endpoint | Target backend capability | Signal, protocol, limits, and query test |
| JDK/Spring Boot | Current runtime/framework | Target runtime/framework | Supported versions and regression tests |

Do not fill the evidence column with a generic checkmark. Record the exact release documentation, connectivity test, payload test, or canary results confirming compatibility.

## Reading Version Numbers Correctly

Version numbers may follow SemVer or repository/distribution-specific conventions. Do not mechanically apply major/minor/patch assumptions to every component.

- For SemVer-compliant artifacts, major generally signals breaking changes within the committed API surface; minor/patch carry meanings defined by the project policy.
- For `0.x` projects, or alpha/beta components, never assume a minor update is always safe.
- Collector distributions can follow their own schedules; an alpha component may change configuration even when the Collector version increments by one step.
- Semantic conventions have their own lifecycle; deprecated attributes may persist for some time before removal.
- Backends can change support along product releases independently of OpenTelemetry.

Always read the versioning policy and release notes of the component itself. Identical version numbers across two repositories do not imply synchronization.

## Managing Deprecation and Migration

Deprecation signals that an API, attribute, or component is no longer recommended and may be removed in the future. It does not mean it has already been deleted in the current release.

When encountering a deprecated item:

1. Identify its scope: Java API, instrumentation, semantic attribute, Collector component, or config field.
2. Record the recommended replacement and the version where deprecation began.
3. Check the support/removal timeline per component policy.
4. Locate all usages: code, YAML, dashboards, alerts, runbooks, and backend queries.
5. Create an observable migration window, such as dual-read or dual-write if supported by instrumentation.
6. Verify new and old data are not double-counted.
7. Remove legacy keys/configs once consumers have migrated.

Example of changing HTTP attribute keys:

~~~text
Before: http.method
After:  http.request.method

Before: http.status_code
After:  http.response.status_code
~~~

Do not change keys in dashboards before verifying that actual instrumentation is emitting the new keys. During the transition, queries may need to support both keys; only after old data retention expires and all producers are upgraded should you drop the legacy branch.

## Version Pinning Strategy Example

An application can manage layers independently in its deployment manifest:

~~~yaml
observability:
  java:
    bom: "1.x.y"
    agent: "2.x.y"
    instrumentation:
      mode: "java-agent"
  collector:
    distribution: "contrib"
    image: "otel/opentelemetry-collector-contrib:0.x.y"
    protocol: "http/protobuf"
  semantic-conventions:
    migration-policy: "review-before-upgrade"
  backend:
    endpoint-profile: "staging-otlp"
~~~

This is an illustrative structure, not a verified compatible version set. Replace placeholders with chosen versions; store image digests or artifact checksums according to your organization's supply-chain process. Record the endpoint profile and protocol so it is clear which tests were executed.

Do not use a single `OTEL_VERSION` variable for the BOM, agent, Collector, and semantic conventions. If a release manifest is needed, give each layer its own dedicated field.

## Controlled Upgrade Process

~~~mermaid
flowchart TD
    A["Inventory versions and components"] --> B["Read release notes and deprecations"]
    B --> C["Build compatibility matrix"]
    C --> D["Pin target versions"]
    D --> E["Validate config and dependencies"]
    E --> F["Run unit and integration tests"]
    F --> G["Canary one service / Collector pool"]
    G --> H{"Telemetry semantics and delivery pass?"}
    H -- "No" --> I["Rollback and investigate"]
    H -- "Yes" --> J["Progressive rollout"]
    J --> K["Remove legacy config after migration window"]
~~~

Execution steps:

1. **Inventory:** capture current dependency trees, Java Agent JAR/version, Collector image/digest, component list, protocol, and backend capabilities.
2. **Select target:** identify the required feature or security fix; avoid upgrading unrelated layers in a single change if isolating regressions becomes hard.
3. **Read release notes:** review breaking changes, deprecations, default changes, schema migrations, and runtime requirements.
4. **Build compatibility matrix:** verify JDK/Spring Boot, Java API/SDK, Agent, instrumentation, Collector, and backend.
5. **Pin versions:** lock the BOM, agent artifact, Collector image, and config revision.
6. **Validate configuration:** resolve dependencies; validate Collector config using the exact target distribution/version.
7. **Test:** unit tests for span/metric/log semantics; integration tests for OTLP protocol, propagation, retries, queues, and backend ingest.
8. **Canary:** upgrade one service or a small Collector pool and compare telemetry before/after.
9. **Rollout:** expand in cohorts after verifying errors, volume, latency, cardinality, and backend acceptance.
10. **Cleanup:** remove old configs/keys once the migration window closes and no consumers depend on them.

## Canary and Rollback Criteria

Do not only verify whether the application starts after an upgrade. Compare before/after metrics and telemetry data:

| Criterion | Passing indicator |
|---|---|
| Application startup | Java Agent/SDK initializes with no new errors |
| Span semantics | Name, kind, parent, status, and attributes match the contract |
| Metrics | Instrument names, temporality, dimensions, and series count are reasonable |
| Logs | Severity, trace context, and redaction remain accurate |
| OTLP delivery | Receiver accepted, exporter sent, and backend ingest are stable |
| Collector runtime | No abnormal spikes in memory, CPU, queue, or restarts |
| Backend | No increase in rejected records, duplicates, or query failures |
| Cost | Ingest volume, active series, and storage remain within budget |

Define rollback triggers in advance—such as sustained increases in exporter failures, non-draining queues, broken span parents, missing metric attributes, increased duplicates, or backend payload rejections. Rollback must cover both the agent/config and Collector image if the two changes depend on each other. Keep the prior version manifest to restore accurately.

## Common Version Governance Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Treating spec version as SDK version | Selecting wrong dependencies or expecting unimplemented features | Consult implementation release notes |
| Assuming BOM manages the Java Agent | Agent stays on an old version or upgrades out of control | Pin the agent JAR separately |
| Using the same version number for Collector core and contrib | Missing receiver/processor/exporter in the binary | Record distribution and component inventory |
| Upgrading Collector while keeping old config | Fields/components renamed or removed | Validate config with the exact binary |
| Treating schema URL as a migration command | Old attributes still flow into the backend | Check schema translation and actual payloads |
| Upgrading only SDK without checking instrumentation | Span names/attributes change unexpectedly | Test agent/modules and semantic conventions |
| Using the `latest` tag | Deployments are non-reproducible | Pin versions and digests |
| Upgrading all components at once | Hard to isolate the source of regressions | Stage in waves and use canaries |
| Ignoring backend capability | Export succeeds while queries/semantics fail | Test actual ingest and queries |
| Assuming minor updates are always safe | May hit changes in alpha/beta/configs | Read stability and versioning policies |

## Governance Checklist

- Record separate versions for specification, Java API/SDK, Agent, instrumentation, semantic conventions, OTLP, Collector, and backend.
- Use a BOM to align Java artifacts, while pinning the Java Agent independently.
- Record the Collector distribution and component inventory.
- Track schema URL and semantic convention migrations separately from the SDK version.
- Verify OTLP transport, signal support, and backend capabilities.
- Cross-check JDK/Spring Boot/framework compatibility.
- Read release notes, deprecations, removals, and default changes.
- Validate Collector config with the exact target binary/version.
- Pin image tags/digests and artifact checksums.
- Test span/metric/log semantics alongside end-to-end delivery.
- Canary before rollout and monitor volume, cardinality, queues, failures, and backend rejections.
- Maintain the prior version manifest and clear rollback conditions.
- Remove legacy attributes/configs only after consumers have migrated.

OpenTelemetry upgrade governance requires treating each layer according to its own lifecycle. The specification defines the standard contract; Java API/SDK, Agent, and instrumentation are implementations/distributions; semantic conventions and schema URLs describe how data is interpreted; OTLP defines the transport; the Collector distribution determines actual components and configs; and the backend determines ingest/query capabilities. By building a compatibility matrix, pinning each layer, testing both semantics and delivery, and rolling out via canaries, operations teams can perform reproducible upgrades without mistaking a new version on one component for full-stack compatibility.

## References

- OpenTelemetry specification: https://opentelemetry.io/docs/specs/otel/
- OpenTelemetry Java: https://opentelemetry.io/docs/languages/java/
- OpenTelemetry semantic conventions: https://opentelemetry.io/docs/specs/semconv/
- OpenTelemetry Collector distributions: https://opentelemetry.io/docs/collector/
- OpenTelemetry Protocol: https://opentelemetry.io/docs/specs/otlp/
