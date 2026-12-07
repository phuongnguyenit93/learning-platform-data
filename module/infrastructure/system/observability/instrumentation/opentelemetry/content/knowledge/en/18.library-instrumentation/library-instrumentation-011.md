# Reducing Dependency on Unstable Semantic Constants

## Learning Objectives

After this lesson, learners can:

- Explain Semantic Conventions and their role in standardizing spans, metrics, logs, Resource, and attributes.
- Distinguish stable conventions from developing, experimental, or deprecated conventions.
- Identify risks when a library directly depends on constants or data types from unstable semantic conventions.
- Decouple convention dependencies from business APIs using narrowly scoped adapters or compatibility layers.
- Prefer stable constants and schemas while isolating unstable conventions behind a single integration point.
- Manage semantic convention versions, instrumentation, and schema URLs in Java/Spring Boot.
- Plan convention migrations, control dual emission, and update dashboards/alerts.
- Write contract tests to detect changes in names, data types, units, cardinality, and semantics.

## Context

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context. When multiple services and libraries emit telemetry, Semantic Conventions let systems share attribute names, metric names, event names, and data structures to query, compare, and correlate data.

However, not every convention is stable yet. Developing or experimental conventions may rename attributes, change data types, adjust enum values, alter metric instruments or units, or restructure spans as the community finalizes the specification. If a library exposes unstable constants in its own API, consumers get dragged into convention changes even when business logic stays intact.

The goal of this lesson is designing sensible dependency boundaries: use stable conventions as the shared contract, isolate unstable portions in replaceable adapters, and write tests so upgrades do not unexpectedly alter observability data.

## 1. What Are Semantic Conventions?

Semantic Conventions (semconv) are standardized conventions for naming and interpreting observability data. They define things like:

- Attribute keys and value types, such as `http.request.method`, `http.response.status_code`, or `service.name`.
- Allowed values or representations for specific concepts, such as protocol, operation, or error type.
- Span names, SpanKind, and attributes for HTTP, RPC, databases, messaging, and runtimes.
- Metric names, instrument types, units, and aggregation semantics.
- Log attributes, event names, and correlation with trace context.
- Resource attributes describing services, processes, hosts, containers, and deployments.

Semconv lets backends understand data without requiring every application to invent its own schema. For example, if multiple HTTP servers emit `http.request.method` and `http.response.status_code` with identical semantics, dashboards can group data across services consistently.

### 1.1. API/SDK and Semantic Conventions Are Two Different Layers

The OpenTelemetry API/SDK provides the mechanisms to create spans, record measurements, emit LogRecords, manage Context, and export telemetry. Semantic Conventions define the meaning of the names, types, and structures attached to those signals.

An application can create valid spans via the OpenTelemetry API while using custom attribute names outside semconv. Conversely, using the right semconv constant does not guarantee the SDK/exporter is configured properly. Verify API lifecycle, convention contracts, and export pipelines separately.

### 1.2. Constants Are Only Code Representations

Java semconv libraries typically supply generated constants or `AttributeKey` definitions to reduce typos and type errors. Constants make code easier to read and align with the catalog, yet a constant's stability depends on the convention it represents and the artifact version.

Never infer that a constant is stable merely because it lives in a JAR or has a convenient class name. Always check stability metadata, convention documentation, and the artifact's release status.

## 2. Stability Levels of Semantic Conventions

Semconv evolves through maturity stages. Exact status names and metadata depend on the convention family and version, yet when evaluating any convention you should distinguish at least these groups:

| Status | Meaning | How to Use |
|---|---|---|
| Development | Still being designed; structure and semantics may change significantly. | Do not use as a public contract for shared libraries. |
| Experimental | Proposed/implemented for experimentation without full stability guarantees. | Use only in a controlled, isolated way with explicit versioning. |
| Stable | Reached stability under semconv policy; breaking changes are tightly governed. | Prefer for broad instrumentation and long-term schemas. |
| Deprecated | Older convention recommended for replacement or discouraged in new work. | Plan migration; do not expand new dependencies on it. |

Deprecated does not necessarily mean immediate removal. It signals users to migrate to the replacement convention along a published timeline. Read migration notes to learn retention windows, compatibility modes, and transition steps.

### 2.1. Stable Does Not Mean Every Detail Is Immutable Forever

Stable conventions carry compatibility commitments under project policy, yet a convention can still be superseded in the future by a newer convention through a published deprecation and migration process. Applications must therefore continue managing versions, schemas, and release changes.

### 2.2. Classify per Attribute, Not per Entire Package

A single package or artifact can hold conventions at varying maturity levels. Never label an entire dependency "stable" simply because some constants inside it are stable.

Before using a constant, determine:

- Which convention family owns that key?
- What status does that specific attribute/metric/event have?
- Does documentation list any migration or deprecation notes?
- Which semconv version generated the Java constant?
- Do instrumentation agents/libraries emit the same key per that version?

## 3. Risks of Depending Directly on Unstable Constants

Suppose a Java library manually instruments an HTTP client using a constant from an experimental convention. When the convention renames the key or changes its type, the library faces several risks:

- **Compile-time coupling:** upgrading the semconv version renames, moves, or deletes the constant; source code fails to compile.
- **Runtime schema drift:** code compiles, yet emits keys/values different from what dashboards, queries, or backends expect.
- **Type mismatch:** an attribute switches from string to integer or enum values change; backends receive inconsistent schemas.
- **Semantic mismatch:** the name stays the same while its meaning shifts—for instance, representing a route template instead of a full URL.
- **Metric contract change:** metric name, instrument type, unit, or aggregation changes, causing dashboards/alerts to miscalculate.
- **Public API leakage:** library consumers must import incubating packages or align semconv versions due to an internal detail.
- **Upgrade pressure:** a minor convention change forces multiple services to upgrade simultaneously.

Risks go beyond compile errors. A system may run normally while observability data splits into two incompatible schemas, making comparisons over time inaccurate.

## 4. Principles for Reducing Coupling

### 4.1. Prefer Stable Conventions

When a stable convention exists for the quantity being measured, use it instead of custom keys or experimental keys. Use generated constants from the stable artifact when provided by your library version and dependency setup.

Do not invent custom names like `my.http.method` when a standard convention already exists. Reserve custom names for application-specific data lacking a standard convention, using clear namespaces like `app.*` or an organizational domain prefix.

### 4.2. Do Not Let Experimental Constants Leak into Public APIs

If you must try an unstable convention:

- Keep constants and mappings inside an internal package.
- Never require library callers to pass experimental `AttributeKey` instances into public constructors.
- Never expose types generated from incubating packages in public method signatures.
- Place a small adapter/facade so the implementation can be swapped when the convention changes.
- Document the version and rationale for using that convention.

### 4.3. Separate the Domain Model from the Telemetry Schema

Business logic should not depend on OpenTelemetry attribute names. For instance, a service knows a request has `method`, `route`, and `status`; the instrumentation layer maps those to semconv. If a key changes, only the mapping layer needs updating.

### 4.4. Do Not Copy the Entire Catalog into Custom Code

Redefining hundreds of constants manually creates an unmaintainable duplicate catalog. Use generated stable constants where appropriate; build adapters only for unstable pieces or where parallel schemas must be supported.

## 5. Organizing Dependencies in Java

Java semconv is published as separate artifacts containing stable and developing/incubating parts depending on the release. Artifact names, packages, and classes can change across versions. Use the exact release published in the official OpenTelemetry Java semconv documentation rather than assuming packages from older examples still exist.

Illustrative Maven dependency for stable semconv:

```xml
<properties>
  <otel.semconv.version>YOUR_VERIFIED_SEMCONV_VERSION</otel.semconv.version>
</properties>

<dependencies>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-semconv</artifactId>
    <version>${otel.semconv.version}</version>
  </dependency>
</dependencies>
```

Replace `YOUR_VERIFIED_SEMCONV_VERSION` with a version verified on the official repository/documentation. Do not blindly copy a fixed version from an article into every project. The OpenTelemetry BOM may manage API/SDK/exporters within its scope; inspect your actual dependency management and pin the semconv artifact if the BOM does not manage it.

If an unstable convention is strictly required, add the corresponding incubating artifact only to the instrumentation module needing it. Keep that dependency out of domain modules or the library's shared API.

### 5.1. Distinguishing API/SDK Version and Semconv Version

OpenTelemetry API/SDK and Semantic Conventions have related release lifecycles, yet are not the same version concept. API versions specify API/SDK contracts; semconv versions specify the packaged convention catalog. When upgrading, check compatibility for both rather than assuming identical version numbers imply identical schemas.

### 5.2. Avoid Shading or Copying Constants from Dependencies

Do not copy generated classes from semconv artifacts into your library just to avoid a dependency. That creates hard-to-track copies, can retain deprecated conventions, and erases provenance/version metadata. If a compatibility layer is needed, define only the genuinely required internal keys and document the mapping.

## 6. Using Adapters to Isolate Unstable Conventions

An adapter translates domain data into telemetry attributes. Business code calls the adapter by domain meaning without depending on specific constants.

### 6.1. Example of a Stable Mapping Layer

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.trace.Span;

public final class HttpTelemetryAttributes {
    static final AttributeKey<String> REQUEST_METHOD =
        AttributeKey.stringKey("http.request.method");
    static final AttributeKey<String> ROUTE =
        AttributeKey.stringKey("http.route");
    static final AttributeKey<Long> RESPONSE_STATUS_CODE =
        AttributeKey.longKey("http.response.status_code");

    private HttpTelemetryAttributes() {}

    public static void record(
        Span span, String method, String route, int statusCode) {
        span.setAttribute(REQUEST_METHOD, method);
        span.setAttribute(ROUTE, route);
        span.setAttribute(RESPONSE_STATUS_CODE, (long) statusCode);
    }
}
```

This example illustrates an adapter using stable HTTP keys. In real projects, prefer generated constants from the stable semconv artifact when your version supplies the right keys and types. The adapter frees callers from importing semconv constants; contract tests safeguard key names and types.

### 6.2. Isolating Experimental Keys

If an experimental convention must be tested, place the mapping in a separate implementation:

```java
import io.opentelemetry.api.common.Attributes;

interface HttpAttributeMapper {
    Attributes map(HttpRequestData request);
}

final class StableHttpAttributeMapper implements HttpAttributeMapper {
    @Override
    public Attributes map(HttpRequestData request) {
        return Attributes.builder()
            .put(HttpTelemetryAttributes.REQUEST_METHOD, request.method())
            .put(HttpTelemetryAttributes.ROUTE, request.routeTemplate())
            .build();
    }
}

final class ExperimentalHttpAttributeMapper implements HttpAttributeMapper {
    // Experimental keys and value conversion stay inside this class.
}
```

This structure is illustrative; in real code, choose `public`/package-private visibility to fit the module. Do not make an experimental mapper the default simply because it was published more recently.

### 6.3. Adapters Do Not Hide Broken Semantics

An adapter only narrows the blast radius of changes. It does not make an experimental key stable, nor does it migrate historical data in the backend. Document the schema version, mappings, and plan for retiring the adapter once the convention stabilizes.

## 7. When Should You Use Custom Attributes?

If no suitable semconv exists, the application can emit custom attributes under its own namespace. Ensure:

- Names accurately convey meaning and do not collide with standard keys.
- Data types remain consistent across services.
- Values contain no sensitive data.
- Cardinality is bounded.
- Descriptions and units are documented in instrumentation docs.
- An owner and replacement plan exist if a matching stable semconv emerges later.

Do not use custom keys to bypass an existing standard convention. Doing so breaks interoperability across dashboards, backends, and third-party library instrumentation.

### 7.1. Avoid Putting Dynamic Data into Attributes

Do not use user IDs, emails, request IDs, session IDs, or full URLs with query/path IDs as attribute dimensions without clear justification. High cardinality increases storage cost and risks exposing personal data.

Prefer route templates like `/orders/{orderId}` over `/orders/84729`. Stable attributes are both easier to query and keep time series counts low.

## 8. Semantic Convention Migration

Conventions can evolve toward stability, replace older conventions, or standardize names/types. Migration requires examining all telemetry producers and consumers.

### 8.1. Example: Renaming HTTP Attributes

During HTTP convention stabilization, older keys like `http.method`, `http.status_code`, or `http.url` were replaced by newer keys like `http.request.method`, `http.response.status_code`, and more granular URL attributes. This illustrates a migration pattern; consult the exact migration table for your semconv/instrumentation version before making changes.

Do not just swap constant strings. Check:

- Did the attribute's data type change?
- Are values normalized differently than before?
- Is `route` a route template rather than a full URL?
- Did span names or SpanKind change?
- Did metric names, instrument types, or units change?
- Do dashboards, alerts, and backend queries still rely on old keys?

### 8.2. Using Opt-In Migration When Supported by Instrumentation

Some instrumentation/Java agents offer opt-in configuration to select a semantic convention family or compatibility mode. For example, you may encounter `OTEL_SEMCONV_STABILITY_OPT_IN` with options to emit newer conventions or emit both old and new conventions during transition.

For certain HTTP instrumentation versions, values like `http` select the new HTTP conventions, while `http/dup` instructs emitting both old and new conventions during migration. This is only an example for supporting families/versions; do not apply it blindly to every signal or every Java agent release.

Do not treat this variable as a universal flag working identically across all libraries. Valid values, supported signals/families, and default behavior depend on the instrumentation version. Read the migration guide for your exact agent/library release and inspect real output.

### 8.3. Dual Emission Is Only a Temporary Bridge

Emitting both old and new keys helps dashboards transition gradually, yet carries risks:

- Logs/spans accumulate duplicate near-identical attributes.
- Metrics can emit two series, doubling cardinality and cost.
- Dashboards may sum both series and double-count.
- Backend queries may pick the wrong old or new key.

When using dual emission, set start/end dates, define where new keys are read, prevent double-counting, and set criteria to drop old keys. Never maintain two schemas indefinitely.

## 9. Schema URL and Data Versioning

OpenTelemetry supports schema URLs to identify the convention schema attached to a Resource or instrumentation scope where supported. A schema URL tells downstream consumers which schema version the data follows and can aid translation when pipeline components support it.

A schema URL does not fix attributes itself, automatically upgrade data, or guarantee every backend translates schemas. If a producer emits new keys while the schema URL is missing or wrong, downstream consumers may misinterpret data.

When upgrading semconv:

1. Identify the matching schema URL/semconv version if supported by instrumentation.
2. Check whether Collector processors/translators support that schema transition.
3. Verify the backend preserves Resource, scope, and attribute mappings.
4. Never stamp a new schema URL onto data still formatted under an old schema.
5. Verify traces/metrics/logs across every pipeline boundary.

## 10. Avoiding Coupling with Java Agent and Auto Instrumentation

The Java agent can create spans and attributes following the semconv it supports. When the application also creates manual spans, avoid overwriting the same attributes or creating duplicate server/client spans.

Principles:

- Let the agent own instrumentation for frameworks it supports well.
- Add manual attributes for business context not automatically available.
- Use stable semconv when adding manual spans/metrics.
- If an experimental convention is required, isolate it in an adapter and pin versions.
- Read agent release notes before upgrading, as convention output can change across releases.

Do not overwrite agent-generated values with semantically incompatible values. When adding supplementary info, use namespaced custom attributes or defined convention extensions.

## 11. Contract Tests for Semantic Conventions

Contract tests protect what consumers depend on: key names, types, units, span kind, metric instruments, and semantics.

### 11.1. Verifying Attribute Keys and Types

For application adapters, write tests confirming exact emitted keys and types:

```java
@Test
void recordsStableHttpAttributes() {
    Span span = spanExporterTestHelper.startSpan();

    HttpTelemetryAttributes.record(
        span, "GET", "/orders/{orderId}", 200);
    span.end();

    SpanData data = spanExporterTestHelper.finishedSpan();
    Attributes attributes = data.getAttributes();

    assertThat(attributes.get(AttributeKey.stringKey("http.request.method")))
        .isEqualTo("GET");
    assertThat(attributes.get(AttributeKey.stringKey("http.route")))
        .isEqualTo("/orders/{orderId}");
    assertThat(attributes.get(AttributeKey.longKey("http.response.status_code")))
        .isEqualTo(200L);
}
```

This illustrates testing an adapter's contract; `spanExporterTestHelper` represents a test helper backed by `SdkTracerProvider` and an in-memory span exporter. In real code, you can read `SpanData` directly from the exporter. Tests should verify both type and value, not merely key presence.

### 11.2. Verifying Metric Semantics

For metric conventions, verify:

- Metric name and unit.
- Instrument type: Counter, UpDownCounter, Histogram, or Gauge.
- Temporality/aggregation matching the reader and exporter.
- Attribute dimensions and cardinality.
- Meaning of the measurement, not just numeric values.

Changing a metric from a Counter to a Gauge while keeping the same name can break dashboards and alerts silently even though code compiles cleanly.

### 11.3. Compatibility Tests Across Versions

When upgrading a semconv artifact or Java agent:

- Run adapter contract tests.
- Diff before/after output using fixtures or an OTLP test receiver.
- Verify dashboards/alert queries targeting the new schema.
- Check Resource and instrumentation scope.
- Confirm no duplicates from dual emission or overlapping auto/manual instrumentation.

Do not tie tests to implementation details like generated class names when the goal is safeguarding the telemetry contract. Testing emitted names/types/values is more durable than testing dependency internal classes.

## 12. Version and Release Management

An instrumentation library should clearly publish:

- Compatible OpenTelemetry API/SDK versions.
- Tested semconv artifact version.
- Convention families used and their stability status.
- Any enabled experimental conventions and why.
- Schema URL/migration paths if applicable.
- Upgrade instructions that avoid breaking dashboards or queries.

### 12.1. Pin Versions Intentionally

Never use dynamic versions like `LATEST` or wide ranges for semconv in release builds. Pin an exact version so identical commits produce identical schemas. Use project dependency locks/dependency management and verify dependency convergence.

### 12.2. Upgrade in a Controlled Manner

When upgrading a semconv version, review release notes, migration guides, and generated API changes. Run compilation, contract tests, and integration tests. If output schemas change, release the change with clear notes rather than silently altering schemas in a library patch release.

### 12.3. Keep Semconv Versions Out of Public APIs When Unnecessary

If a library only needs to emit a small set of stable attributes, do not require callers to import or configure the same semconv artifact version. Keep mappings inside the implementation and expose only domain-level methods such as `recordHttpRequest(...)` or `recordDatabaseCall(...)`.

## 13. Common Pitfalls

| Symptom | Possible Cause | Fix |
|---|---|---|
| Semconv upgrade breaks compilation | Code imported experimental constants/packages that changed. | Isolate dependency behind an adapter; use stable constants where available. |
| Dashboards lose data after agent upgrade | Attribute key or value schema changed. | Consult migration guide, update queries, and inspect output. |
| Two attribute columns share the same meaning | Dual emission or custom keys coexist with new semconv. | Pick one target schema and set a deadline to drop old keys. |
| Metric values double | Dashboards sum both old and new metrics during dual emission. | Update queries and verify instrument/series identity. |
| Backend ignores schema URL | Schema URL missing, wrong, or unsupported by translator. | Check Resource/scope schema metadata and pipeline compatibility. |
| Library forces callers to upgrade semconv constantly | Experimental constants leaked into public API. | Hide constants inside implementation and expose a stable facade. |
| Attribute has right name but wrong type | Mapping mismatches convention version or tests only check key name. | Contract test key, type, value, and semantics. |
| Custom attributes have high cardinality | IDs or dynamic values used as dimensions. | Use route templates and bounded value sets. |
| Agent and manual spans emit duplicates | Two instrumentation owners measure the same boundary. | Pick one owner and supplement only missing context. |

## 14. Adoption Workflow in Java/Spring Boot Libraries

1. **Inventory current telemetry.** List Resource, span attributes, metric names, units, log fields, and their emitting sources.
2. **Classify stability.** Cross-check each convention against documentation and your semconv version.
3. **Prefer stable schemas.** Replace custom or experimental keys with stable conventions where equivalents exist.
4. **Create adapter boundaries.** Confine unstable constants to a small implementation package.
5. **Keep public APIs domain-focused.** Do not expose generated experimental types/constants to consumers.
6. **Pin dependency versions.** Manage API/SDK, instrumentation, and semconv versions explicitly.
7. **Write contract tests.** Assert names, types, values, units, instrument semantics, and cardinality.
8. **Plan migrations.** If dual emission is needed, identify consumers, deadlines, and ways to prevent double-counting.
9. **Update schema metadata.** Stamp schema URLs only when emitted data actually conforms.
10. **Test end-to-end.** Confirm the Collector/backend receives expected schemas and dashboards work.
11. **Publish migration notes.** Document changed conventions, compatible versions, and required user actions.

## 15. Common Misconceptions

- **A constant being in an artifact means it is stable.** Check stability of the specific convention.
- **Stable conventions will never be replaced.** Stability carries compatibility policies; conventions can still be deprecated with a migration path.
- **Updating imports completes a migration.** You must also verify types, values, metric semantics, dashboards, and backends.
- **Adapters make experimental conventions stable.** Adapters only limit coupling; the convention's stability status does not change.
- **Dual emission is always safe.** It can duplicate attributes/series and double-count queries.
- **Schema URLs automatically transform data.** They describe schemas; transformation requires supporting pipeline components.
- **Custom attributes are always safer than semconv.** Custom keys reduce interoperability when a standard convention exists.
- **The BOM always manages semconv versions.** Inspect dependency management; semconv artifacts may need separate pinning.
- **The Java agent and manual instrumentation can both create spans for one boundary.** Pick one instrumentation owner to avoid duplicates.

## 16. Self-Assessment Checklist

- [ ] I can explain the role of Semantic Conventions.
- [ ] I distinguish API/SDK from convention schemas.
- [ ] I check stability per convention, not just per artifact.
- [ ] I prefer generated constants from stable semconv artifacts.
- [ ] I isolate experimental/deprecated conventions inside internal adapters.
- [ ] I do not expose incubating constants in the library's public API.
- [ ] I pin semconv versions and check compatibility with API/SDK/instrumentation.
- [ ] I check schema URLs and migration guides when upgrading versions.
- [ ] I control dual emission and prevent metric/attribute duplication.
- [ ] I write contract tests for keys, types, values, units, and semantics.
- [ ] I verify cardinality, Resource, and sensitive data handling.
- [ ] I update dashboards, alerts, and release notes when schemas change.

## Conclusion

Semantic Conventions provide a shared contract so spans, metrics, logs, and Resources are understood consistently across services. Generated semconv constants reduce naming mistakes, yet do not by themselves guarantee a convention is stable. Libraries should prefer stable conventions, inspect stability per key/metric, and isolate experimental pieces inside internal adapters rather than letting them leak into public APIs. When upgrading versions, validate schemas, timestamps/attributes, metric types/units, schema URLs, and Collector/backend consumers. Contract tests paired with time-bounded migration plans keep library business APIs stable while keeping pace with OpenTelemetry Semantic Conventions.
