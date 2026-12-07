# Distinguishing stable, experimental, and incubating components

The OpenTelemetry ecosystem for Java consists of the API, SDK, Java agent, instrumentation libraries, exporters, semantic conventions, and extension components. These components are not necessarily at the same level of maturity. An API may already be stable while instrumentation for a new framework remains experimental; an exporter may be stable while a new configuration option on it is still evolving.

Therefore, when choosing libraries for a Java/Spring Boot application, identify the stability level of the exact surface you use and the exact release version. Labels such as stable, experimental, or incubating help estimate change risk, plan upgrades, and decide what is permitted on production execution paths.

## Which components do stability levels apply to?

OpenTelemetry is an ecosystem spanning multiple projects and release groups. A single application may simultaneously use:

- the Java API and SDK to create and process telemetry;
- the Java agent or instrumentation libraries to automatically observe Spring, HTTP, JDBC, and messaging;
- exporters to send traces, metrics, and logs;
- semantic conventions to standardize attribute names and data meaning;
- the Collector with receivers, processors, and exporters to ingest and route telemetry.

Each layer can follow its own release schedule and stability policy. Do not conclude all of OpenTelemetry Java is stable just because `opentelemetry-api` has a stable surface; nor conclude every instrumentation is experimental just because one module in the same repository carries an alpha label.

Stability levels should be read along at least four dimensions:

1. **Component:** API, SDK, instrumentation, exporter, semantic convention, or Collector component.
2. **Public surface:** Java types, methods, configuration, attribute names, data schemas, or protocols.
3. **Version:** labels can change between releases.
4. **Usage scope:** one stable part of a module does not automatically make every feature in that module stable.

## Three maturity levels to distinguish

### Stable

Stable is the maturity level for public surfaces with explicit compatibility commitments. Users can build applications on that contract and expect compatibility changes to be governed by the project's versioning, deprecation, and migration policies.

In practice, a stable component typically exhibits these traits:

- documented public APIs or configuration;
- breaking compatibility changes must follow the project's versioning policy, usually requiring a deprecation process or appropriate major version bump;
- upgrade guides and release notes are provided;
- suitable as a foundation for core dependencies in production applications, after operational and quality evaluation.

Stable does not mean never changing, bug-free, or covering every requirement. New features may still be added; attribute names can be deprecated through a process; implementation bugs can still be fixed. The stable commitment primarily makes the impact of changes predictable for API or configuration consumers.

### Experimental

Experimental denotes a feature or public surface still undergoing evaluation. Designs, names, data types, configuration, or behavior can change as the project gathers feedback and refines the model.

An experimental component can work well and be useful in test environments or a controlled production scope. However, users must accept the likelihood of updating code, configuration, dashboards, or pipelines during upgrades. Avoid building widespread dependencies on an experimental API without a replacement and testing plan.

Experimental does not mean buggy code or unusable. It refers to the compatibility commitment, not an absolute judgment on execution quality. Read the specific documentation to know which parts are experimental and what limitations are published.

### Incubating

Incubating usually indicates an extension or development direction still in an incubation stage: maintainers are prototyping designs, gathering implementation experience, or evaluating whether the feature should become a long-term supported component.

An incubating component may reside in a separate module, package, repository, or distribution to keep it apart from stable surfaces. Naming and organization vary across projects; not every OpenTelemetry project uses the exact word `incubating` as an official release label. Read the policy of the repository in use rather than translating the label into a universal compatibility guarantee.

When using an incubating component, assume its API, configuration, packaging, or direction may change substantially. Introduce it into applications only with a clear evaluation goal, small blast radius, clear owner, and an option to remove or replace it.

## Comparing impact on Java applications

| Aspect | Stable | Experimental | Incubating |
|---|---|---|---|
| Goal | Provide a mature contract | Validate and refine a feature | Incubate a new direction or extension |
| Compatibility commitment | Published compatibility policy | Limited or no commitment for experimental surfaces | Usually very limited; may change or be discontinued |
| Upgrade risk | Predictable and managed under release policy | Higher; requires checking specific changes | High; may require redesign or replacement |
| Appropriate usage | Core application foundation | Controlled trials with a migration plan | Prototypes, bounded integrations, or capability evaluation |
| Governance requirement | Track deprecations and versions | Pin versions, regression test, limit scope | Isolate dependencies, assign owner and exit plan |

The words stable, experimental, and incubating are not always three parallel release labels within the same project. A repository may use `alpha`, `beta`, `stable`, or document stability per module. Treat labels in the documentation for your exact component and version as authoritative.

## Stability levels across OpenTelemetry Java layers

### API and SDK

The API is the contract application and library code call; the SDK supplies the implementation processing telemetry. When designing a Java library, depend on the published stable API surface whenever it meets your needs. Installing the SDK, samplers, processors, and exporters should be controlled at the application layer.

Do not infer the stability level of the entire API from one package or signal. Tracing, metrics, logs, context, propagation, and extension APIs can mature at different rates in a given release. In particular, packages named `incubator`, `experimental`, or annotations marking experimental status should be checked in the corresponding version documentation.

### Java agent and instrumentation libraries

The Java agent can instrument many frameworks without modifying application code. However, support status is usually published per instrumentation or module. Instrumentation for a servlet server may be stable while instrumentation for a newer library remains alpha or experimental.

For Spring Boot applications, check the exact framework and version running rather than looking only at the Java agent's overall label. Review the support table and status of the specific instrumentation, including framework version constraints, span creation behavior, and emitted attributes.

Manual instrumentation libraries also need individual evaluation. A library may expose a stable instrumentation API for integrators while adding experimental features. Do not expand usage scope merely because the artifact downloads cleanly or the application compiles.

### Exporters and protocols

An exporter sends telemetry from the SDK to a destination. The stability of the exporter, its configuration options, and the transport protocol are related yet distinct questions. For instance, the OTLP protocol has its own specification; a specific Java exporter supporting that protocol does not automatically mean every feature of that exporter shares the same stability level.

When selecting an exporter, check artifact status, protocol, authentication, TLS, retries, timeouts, and compatibility with the backend or Collector. For production applications, prefer exporters with appropriate support status and clear operational guidance.

### Semantic conventions

Semantic conventions define attribute names and meanings used in traces, metrics, and logs. Convention stability directly affects queries, dashboards, alerts, and historical data.

Stable conventions let services share attribute names and reduce the risk of dashboards breaking on upgrades. Experimental conventions may change names, data types, or meanings during refinement. When using experimental conventions, follow migration guides and avoid tying too many dashboards or external data contracts to unstable attribute names.

### Collector and extension components

The Collector has multiple distributions and sets of components. A receiver, processor, or exporter in Collector core may have a different status from components only available in Contrib or a custom distribution. You cannot assume all of Collector Contrib shares the same stability level.

Check each component's status in release documentation: is it recommended for production, is configuration changing, and are there performance or security limitations? Also pin the Collector version and test pipeline configurations before deployment.

## How to check status before adding a dependency

Before adding an OpenTelemetry component to a Java application, follow these steps:

1. Identify the exact artifact, module, or Collector component needed.
2. Open the documentation for the exact repository and release version.
3. Find the maturity/stability label and the scope it applies to: API, configuration, instrumentation, or semantic conventions.
4. Read release notes, deprecation notices, migration guides, and framework compatibility matrices.
5. Inspect transitive dependencies to spot mismatched API/SDK versions.
6. Document the risk acceptance decision and how upgrades will be tested.

Do not use the artifact name alone as proof. A suffix such as `alpha` is a helpful hint when a project uses that convention, but naming does not replace an official stability statement. Likewise, an artifact without an `alpha` suffix does not automatically guarantee all its packages and features are stable.

## Managing versions in a Maven project

For Java artifacts belonging to the same OpenTelemetry release train, a BOM can manage consistent versions for dependencies covered by the BOM. The following example illustrates declaring the API and SDK; replace `${otel.version}` with the version selected and verified by the project:

```xml
<properties>
    <otel.version>YOUR_APPROVED_VERSION</otel.version>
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

A BOM only manages artifacts within its scope. The Java agent, instrumentation modules, contrib artifacts, or the Collector may have separate release and version-management mechanisms. Do not assume one BOM covers every component simply because they belong to the OpenTelemetry ecosystem.

In real projects:

- Pin the Java agent version independently if distributed as a file or JVM argument.
- Use the corresponding BOM for artifact groups managed by that BOM; avoid mixing incompatible API/SDK versions.
- Explicitly note which artifacts are experimental or incubating during dependency reviews.
- Inspect the dependency tree to detect coexisting versions or libraries pulling in older APIs.
- Upgrade in small change batches to make root-causing instrumentation or schema changes easier.

## Isolating experimental components in application code

If an experimental feature needs evaluation, place it behind an internal interface so business code does not depend directly on an API subject to change. For example, business services call only `RequestTelemetry`, while the OpenTelemetry implementation resides in a separate adapter:

```java
public interface RequestTelemetry {
    void recordEnrichment(String source, long elapsedMillis);
}
```

```java
public final class OpenTelemetryRequestTelemetry
        implements RequestTelemetry {

    @Override
    public void recordEnrichment(String source, long elapsedMillis) {
        // OpenTelemetry calls are placed inside this adapter.
        // The implementation can be replaced if experimental APIs change.
    }
}
```

This example illustrates only the dependency boundary; the adapter implementation must be completed for the actual API and version. Organizing code this way makes it possible to replace an instrumentation or exporter without forcing all business logic to change.

For incubating parts, isolate even more tightly: place them in a separate module, limit call sites, and avoid exposing experimental types in the product's public API. If the feature changes direction or stops being developed, the team can remove that module without modifying many components.

## Safe upgrade workflow

When upgrading OpenTelemetry Java, do not test only whether compilation succeeds. Verify telemetry behavior and operational readiness:

1. Read release notes and migration guides for the API, SDK, agent, and relevant instrumentation.
2. Check whether experimental/incubating APIs or settings changed status, were renamed, or were removed.
3. Run instrumentation tests to verify span names, parent-child relationships, attributes, events, and status.
4. Inspect metric instruments, units, aggregations, and cardinality to catch time series changes.
5. Verify log correlation, trace context propagation, and headers across service boundaries.
6. Validate that the Collector pipeline receives complete traces, metrics, and logs; inspect exporters and backends after upgrading.
7. Deploy to canary or staging before broad rollout, then monitor telemetry export errors and data cost.

Even stable components need regression testing because framework behavior, configuration, or other dependencies can shift. Experimental or incubating components need extra tests for migration paths, fallbacks, and feature toggles.

## Example selection decisions for a Spring Boot service

Suppose a team builds `checkout-api` needing HTTP/JDBC traces, latency metrics, and new instrumentation for a pricing library:

| Requirement | Choice | Rationale and controls |
|---|---|---|
| Create manual spans for business logic | Tracing API already stable in the selected version | Core contract; use span names and attributes following conventions. |
| Automatically instrument Spring MVC and JDBC | Java agent/instrumentation with support status matching exact framework versions | Verify compatibility matrix; confirm real spans in staging. |
| Use a new convention for a pricing attribute | If the convention is still experimental, wrap behind an adapter and limit dependent dashboards | Track renames and migrations before system-wide standardization. |
| Trial an incubating extension | Separate module, toggleable via configuration | Canary deployment only, with owner, evaluation criteria, and removal plan. |
| Send data through Collector | Exporter and Collector components with clear support status | Pin versions, test OTLP and pipelines for all three signals. |

This decision does not rest on a single blanket product label. It rests on the status of the exact API, instrumentation, convention, or component brought into the application.

## Maturity evaluation checklist

- [ ] Identified the exact artifact, module, or component to be used.
- [ ] Read the stable/experimental/incubating status for the exact version.
- [ ] Identified whether the label applies to API, configuration, schema, or instrumentation.
- [ ] Checked release notes, deprecations, and migration guides.
- [ ] Managed API, SDK, exporter, and instrumentation dependencies consistently.
- [ ] Pinned versions, isolated, and regression-tested experimental components.
- [ ] Assigned an owner, bounded scope, and exit plan for incubating components.
- [ ] Evaluated semantic conventions and Collector components separately.
- [ ] Verified traces, metrics, logs, propagation, and backend in the upgrade process.

Selecting components by maturity level helps teams balance access to new capabilities against future change costs. Stable fits long-term foundations; experimental is useful when there is a clear evaluation need and changes are controlled; incubating should remain within a replaceable trial scope. Most importantly, check the commitment of each component at its exact version rather than assigning one label to the entire Java ecosystem.
