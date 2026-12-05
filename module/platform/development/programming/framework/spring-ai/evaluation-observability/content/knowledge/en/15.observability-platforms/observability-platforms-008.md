# Reading Semantic Conventions by Library Version

After upgrading Spring Boot, Spring AI, or Micrometer, a dashboard may suddenly stop showing certain old metrics or spans. Sometimes an operation name changes, an attribute is renamed, duration units shift, or an instrumentation begins emitting additional spans. If you merely see "data is still there" without checking semantics, the team can accidentally compare two different quantities on the same chart.

A **Semantic convention** is a standard naming and meaning specification for telemetry: what activity a span/operation represents, what an attribute describes, what type and unit its values carry, and what quantity a metric measures. Conventions allow multiple libraries and services to emit understandable, comparable data. However, conventions also evolve across versions. Therefore, reading semantic conventions must tie directly to the **library version, convention version, and stability status of each field**.

This lesson belongs to the **Observability Platforms** chapter in the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI applications using datasets, relevance, fact checking, and RAG/tool-calling tests, while measuring metrics, traces, cost, and latency to pinpoint causes of regressions across prompt, model, and pipeline versions. This content focuses on reading and applying conventions so observability data is never misinterpreted after upgrades.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain semantic conventions and distinguish conventions from arbitrary application metric/span names.
2. Identify whether a convention originates from OpenTelemetry, Micrometer, Spring Boot, Spring AI, or provider instrumentation.
3. Read convention versions, schema URLs, stability levels, and migration notes.
4. Distinguish stable, experimental/development, deprecated, and removed attributes according to versioned docs.
5. Check span names, attributes, metric names, units, types, and temporality before building dashboards.
6. Avoid reusing one metric name for two different meanings after library upgrades.
7. Design adapters, mapping layers, and compatibility tests for convention changes.
8. Compare quality, latency, token usage, and cost across Spring AI/provider versions using semantically equivalent data.

## 2. What Is a Semantic Convention?

A **Semantic convention** defines how to describe a telemetry concept with consistent names and structures. For instance, an HTTP client span must express that it is an HTTP call, which method, which route/server, what status, and how long it took. If every library invented arbitrary names, observability systems would struggle to group and query data.

A convention may specify:

- **Span/operation names:** activity names, such as an HTTP client request or model invocation.
- **Attribute keys:** field names such as HTTP request method, server address, network protocol, or model identifier per the corresponding convention set.
- **Attribute value types:** string, integer, boolean, array, or specified structures.
- **Metric names and units:** quantity name, unit, and measurement type.
- **Event/status semantics:** how errors, completion, retries, or related events are represented.
- **Relationships/context:** how parent-child links, span links, resource attributes, and scopes are interpreted.

A convention is not merely a dictionary of field names. **Identical names with different types, units, or meanings remain incompatible data.**

### 2.1. Conventions Differ from Custom Application Names

| Type | Example | Who is responsible |
|---|---|---|
| Library/standard conventions | HTTP or database attributes per OpenTelemetry semantic conventions. | Standards and instrumentation maintainers. |
| Framework conventions | Observation names/keys emitted by Spring Boot or Spring AI by version. | Respective framework/integration. |
| Provider conventions | Model/usage/finish reason metadata per vendor API. | Provider and adapter. |
| Internal conventions | `app.ai.rag.retrieval`, `app.ai.quality.verdicts`. | Application development team. |

Do not give an internal name the same identifier as a standard key and assign it a different meaning. If you need a custom attribute, use a clear application namespace and document it.

### 2.2. A Convention Does Not Guarantee Instrumentation Exists

An OpenTelemetry spec may define attributes for an operation type. That **does not mean every Spring AI version emits those attributes**. Check:

1. Does the component have instrumentation?
2. Which library/agent provides the instrumentation?
3. Does that version implement the convention?
4. Is the attribute still emitted after sampling/filtering?
5. Do the exporter and backend retain and display the field?

## 3. Convention Layers in a Spring AI Application

A Spring AI trace can contain data from multiple layers. Identify the **owning source** before applying version rules.

| Layer | Example data | Documentation to check |
|---|---|---|
| **OpenTelemetry API/SDK** | Span context, status, events, resources, propagation. | OTel specification and SDK version. |
| **OpenTelemetry semantic conventions** | HTTP, database, messaging, RPC, GenAI conventions when supported. | Convention/schema version and migration notes. |
| **Micrometer Observation** | Observation names, low/high-cardinality key-values, handlers/conventions. | Micrometer Observation reference/version. |
| **Micrometer Tracing** | Tracer, bridge, propagation, span lifecycle. | Micrometer Tracing reference/version. |
| **Spring Boot Actuator** | Auto-configuration, meters, HTTP server/client observations, tracing properties. | Exact Spring Boot major/minor reference. |
| **Spring AI** | ChatClient, ChatModel, embedding/vector store/tool observations and metadata. | Exact Spring AI release reference. |
| **Provider SDK/API** | Model ID, token usage, finish reason, rate limits, request references. | API/SDK docs for the exact endpoint and model. |
| **Application** | Workflow, evaluation verdicts, source validity, business outcomes. | Internal attribute catalog and schema. |

### 3.1. Do Not Confuse OpenTelemetry API with Semantic Conventions

The OpenTelemetry API/SDK defines mechanisms to create spans, attributes, events, metrics, and exports. Semantic conventions define **standardized names/meanings for a domain**. You can still create a valid span with the OTel API using custom attribute names, yet for compatibility with shared dashboards and tooling, prefer matching conventions when available.

### 3.2. Do Not Confuse Micrometer Observation with an OpenTelemetry Span

Micrometer Observation provides an abstraction for the observation lifecycle and handlers. With a compatible tracing handler and bridge, an Observation can become a span. However:

- Not every Observation has a span.
- An Observation may produce metrics only.
- Micrometer-level convention/keys may differ from OTel attribute names at the exporter layer.
- Another instrumentation agent may emit spans alongside Micrometer.

Therefore, know whether a field is observed at the **emission layer** or the **export layer** before concluding it is missing.

## 4. Reading Conventions by Version and Schema

Conventions evolve over time. When consulting documentation, record at minimum:

- **Library version:** e.g., Spring Boot, Spring AI, Micrometer, OTel instrumentation.
- **Convention version:** the schema/version the instrumentation claims to implement, if stated.
- **Schema URL:** schema reference describing how to interpret telemetry when emitted by the SDK/instrumentation.
- **Stability level:** stability state of the convention/field per docs.
- **Migration notes:** old name, new name, type/unit/semantic changes, and transition period.

### 4.1. Library Version Does Not Equal Convention Version

An app may run Spring Boot 3.x, a different Spring AI release, and OTel instrumentation at its own version. You cannot treat the Spring Boot version as the semantic convention version for the whole trace. An HTTP span might come from the OTel Java agent; a ChatModel span from Spring AI/Micrometer; provider metadata from the vendor's SDK.

Record them separately:

```yaml
runtime:
  springBoot: "3.x.y"
  springAi: "release-pinned-version"
  micrometer: "managed-version"
  otelSdk: "managed-version"
instrumentation:
  http: "agent-or-library-and-version"
  springAi: "integration-and-version"
conventions:
  httpSchema: "schema-url-if-present"
  genAiSchema: "schema-url-if-present"
```

This is an **internal manifest template**, not a standard `application.yml`. Replace illustrative placeholders with real versions from your dependency tree/runtime and exporter metadata. Never guess versions from dashboard titles.

### 4.2. What Role Does Schema URL Play?

In OpenTelemetry, a schema URL can be attached to a Resource or Instrumentation Scope to identify the schema used to interpret telemetry. When conventions rename keys or alter structure, schema URLs inform downstream consumers which schema emitted the data and assist migration.

Still:

- Not every instrumentation emits a schema URL.
- Not every backend displays or auto-translates schemas.
- Schema URLs do not replace reading migration notes and checking actual emitted data.
- If an exporter/processor strips this metadata, be aware that schema context may be lost.

**Never fabricate a fake schema URL** for internal data. If your application has its own schema, version it via an application-managed mechanism.

## 5. Stability Levels: Stable, Development, and Deprecated

Convention sets classify maturity status. Exact labels and rules vary by spec/version, yet when reading docs you typically need to recognize:

| Status | Practical meaning | How to use |
|---|---|---|
| **Stable** | Declared stable under the convention set's policy. | Safe foundation for long-lived dashboards, while still watching major migrations. |
| **Development/Experimental** | Still evolving; may change without compatibility guarantees. | Use with controls, versioning, and migration readiness. |
| **Deprecated** | Recommended to migrate away from; may remain active temporarily. | Plan replacement and removal timeline. |
| **Removed** | No longer emitted/defined in newer versions. | Must use replacement fields or compatibility adapters. |

Never assume a field is stable just because it has existed in a backend for years. **Read stability status in the docs for the exact convention package/version**, rather than guessing from the field name.

### 5.1. Stable Does Not Mean Immutable Forever

Stable sets higher compatibility expectations; nonetheless, libraries can change across major versions, convention schemas can advance, and instrumentation implementations can adjust how they apply conventions. Always read release notes, migration guides, and test before upgrading.

### 5.2. Deprecated Does Not Mean Delete Immediately

A convention may retain an old field during a transition period. If dashboards still query the old field, verify:

- Is the new field already emitted?
- Are both old and new fields emitted concurrently?
- Do both fields share identical semantics?
- When will the old field be removed?
- Have all dashboards and alerts migrated yet?

Do not delete an old field internally just upon seeing a deprecation warning if consumers still depend on it without a safe migration path.

## 6. How to Read a Semantic Convention Entry

When reading convention docs for an attribute or metric, check in order:

1. **Identifier/name:** exact spelling, casing, namespace.
2. **Brief/description:** does it describe request, server, model, operation, or resource?
3. **Type:** string, int, boolean, array, or another type?
4. **Requirement level:** required, recommended, opt-in, or conditionally required per docs.
5. **Allowed values:** is there a standard enum or taxonomy?
6. **Stability:** stable/development/deprecated.
7. **Unit:** seconds, bytes, tokens, or dimensionless?
8. **Cardinality/privacy:** could it contain private IDs, raw input, or sensitive details?
9. **Version/schema:** which version introduced it and which changed it?
10. **Migration:** new name/semantics, migration steps, and compatibility window.

### 6.1. Example of Reading a Hypothetical Attribute

```yaml
attribute:
  name: gen_ai.request.model
  type: string
  description: Model requested for this operation
  requirement: recommended
  stability: verify-in-selected-convention-version
  source: instrumentation/provider adapter
  metricLabel: only-if-bounded-and-reviewed
  privacyReview: required
```

This is an **illustrative convention-note example**, not a verbatim spec quote or a claim about the key's current status in every release. When applying it, consult the GenAI semantic conventions docs for your exact version. Distinguish the configured requested model from the actual model returned by the provider; the two can differ.

### 6.2. Required/Recommended/Opt-In Is Not Stability Status

An attribute can be recommended yet still in development, or optional yet stable. These are two orthogonal dimensions:

- **Requirement:** under what circumstances instrumentation should/may emit the field.
- **Stability:** the convention's change commitment.

Never infer "recommended = stable" or "optional = experimental".

## 7. HTTP Conventions: Method, Route, Status, and Duration

HTTP instrumentation clearly illustrates convention evolution. Depending on OTel semantic convention version and instrumentation version, key names or route normalization may change.

### 7.1. What Must Stay Consistent

- HTTP method must be normalized per the active convention.
- Route should be a route template, never a URL carrying user IDs.
- Server address/port and protocol carry distinct semantics.
- Status code must use the right data type.
- Duration metrics must carry explicit units and never become labels.
- Client and server spans must preserve proper context links.

### 7.2. Conceptual Migration Example

An older convention version may use a legacy key for HTTP method; a newer version may introduce a standardized key and define compatibility behavior. Never guess old/new field names from memory; pull the exact migration table from the chosen OTel convention docs.

An internal mapping table might look like:

| Internal data field | Legacy source | Current source | Internal type/unit |
|---|---|---|---|
| `http.method.normalized` | Legacy key from old version | Current key per chosen schema | Normalized string enum. |
| `http.route.template` | Old route | Current route template | String, containing no real IDs. |
| `http.status_code` | Old status | Current status | Integer. |
| `http.client.duration` | Old timer | New metric per convention | Seconds in normalized model. |

The left-hand column names are a **proposed internal schema**. Fill legacy/current columns from actual docs and instrumentation versions; never use this illustrative table as an official mapping.

### 7.3. Never Compare Durations with Different Units

A metric may change from milliseconds to seconds or from one histogram representation to another. A dashboard may still render numbers yet be off by a factor of 1,000 if unit conversion is missing.

Internal normalization should adopt a fixed unit—commonly **seconds for duration under current conventions** when compatible—while documenting sources and conversions. Never change units simply by editing a display label.

## 8. GenAI Conventions: Model, Operation, Usage, and Finish

OpenTelemetry has GenAI semantic conventions evolving across versions. Fields can describe:

- Operation name/type.
- Provider or system.
- Requested model and response model.
- Input/output token usage.
- Finish reason or response details.
- Tool calls and related attributes.

**Not every Spring AI/provider adapter version implements all GenAI conventions.** Some instrumentations emit framework-specific conventions or custom metadata; verify your exact version.

### 8.1. Distinguish Requested Model from Response Model

For example, the app configures alias `support-current` while the provider reports revision `chat-family-x-2026-10`. Store:

```text
configured.model = support-current
reported.model  = chat-family-x-2026-10
model.family    = chat-family-x
```

These names are an illustrative internal schema. If official conventions provide matching keys, mapping must follow the active version. Never use dynamic model IDs as metric labels if cardinality is uncontrolled.

### 8.2. Token Usage Is Numeric Data, Not a Label

Do not do this:

```text
gen_ai.usage.input_tokens = "1820" as metric tag
```

Right approach:

- Use an appropriate counter/distribution/histogram for token counts per metrics design.
- Use numeric span attributes if supported by convention/instrumentation and permitted by policy.
- Store per-invocation usage in an evaluation/cost ledger when reconciliation is needed.
- Record status as `reported`, `missing`, `unsupported`, or `incomplete`.

Never turn missing usage into 0; never double-count cached/reasoning tokens if they are a subset under the provider's contract.

### 8.3. Finish Reason Must Preserve Semantics

Providers emit varying raw finish values. An internal normalized taxonomy may include `stop`, `length_limit`, `tool_call`, `refusal`, `other`, and `unknown`. This is an **internal mapping**, not a universal OTel enum. Keep the permitted raw value in detailed records so investigative power is not lost when conventions change.

## 9. Spring AI, Micrometer, and OpenTelemetry Conventions May Differ

An application may observe three naming layers:

```text
Application Observation:
  app.ai.rag.request

Spring AI instrumentation:
  observation/span per the Spring AI release convention

HTTP instrumentation:
  spans/attributes per OTel HTTP semantic conventions
```

Names at each layer can have separate versioning. A span created by the OTel Java agent does not necessarily share the namespace of a span created by Spring AI/Micrometer. Do not force all names into one uniform format if doing so breaks standard semantic conventions.

### 9.1. Identifying Who Emitted a Span

To identify what created a span, inspect:

- **Instrumentation scope name/version** if retained by the exporter/backend.
- Resource attributes such as service name, service version, deployment environment.
- Span name, kind, parent ID, and attributes.
- Dependency/agent versions at runtime.
- Micrometer/OTel settings and actual client builders.

Do not rely solely on span name because two different instrumentations can emit similar names.

### 9.2. Resource Attributes vs. Span Attributes

| Type | Attached to | Example |
|---|---|---|
| **Resource attributes** | Process/service/deployment or telemetry resource. | Service name, service version, deployment environment. |
| **Instrumentation scope** | Library/module emitting telemetry. | Instrumentation name and version. |
| **Span attributes** | A specific operation. | Operation type, HTTP method, model identifier. |
| **Metric attributes** | A measurement series. | Feature, outcome, model family. |

Do not attach per-request prompt versions as resource attributes if one process serves multiple prompt versions. Resource describes the telemetry producer at process/service scope; prompt version usually belongs to operation/case or deployment config depending on architecture.

## 10. Version Drift: What Can Change?

When upgrading libraries, changes can include:

1. Span/observation names restandardized.
2. Attribute keys renamed or moved across namespaces.
3. Attribute types changed from string to integer/boolean.
4. Enum values modified or expanded.
5. Attributes promoted from recommended to stable or marked deprecated.
6. Metric names or units changed.
7. Histogram boundaries, aggregation, or temporality changed.
8. Instrumentation starts emitting extra spans or stops emitting old ones.
9. Scope/propagation behavior changes across HTTP/reactive clients.
10. Provider adapters alter usage/finish reason/error mappings.

### 10.1. Field Renames Are Not the Only Change

Suppose a dashboard queries `model.duration.ms`. A new version emits `model.duration` in seconds. Renaming the query without converting units skews p95 by a huge factor. If the new version measures from SDK call start to stream terminal while the old version only measured up to response headers, the two metrics no longer share semantics even though both are "duration".

### 10.2. Treat Semantic Changes as Contract Changes

A migration mapping should record:

```yaml
migration:
  oldLibraryVersion: "previous-pinned-version"
  newLibraryVersion: "target-pinned-version"
  oldConvention: "legacy-schema"
  newConvention: "current-schema"
  changes:
    - field: "duration"
      kind: "unit-and-boundary"
      action: "convert-and-split-dashboard"
    - field: "model.id"
      kind: "attribute-rename"
      action: "dual-read-during-transition"
  compatibilityWindow: "one-release"
```

This is an **internal migration record template**, not a real release note. Populate it with verified changes from dependencies/release notes. Do not invent a migration window for an external library; the window is an application rollout decision.

## 11. Building a Mapping Layer and Preserving History

A long-lived dashboard should not have to understand every raw name from every library. You can build an internal mapping layer:

```mermaid
flowchart TD
    RAW["Raw telemetry from libraries/providers"] --> DETECT["Detect source + version + schema"]
    DETECT --> MAP["Version-aware mapping"]
    MAP --> NORM["Normalized internal schema"]
    NORM --> MET["Metrics dashboards"]
    NORM --> TRACE["Trace queries"]
    NORM --> EVAL["Evaluation/cost records"]
```

The mapping layer should:

- Identify the instrumentation source and version.
- Read schema URLs when available.
- Map old/new keys without mixing incompatible types.
- Normalize units and enums.
- Preserve permitted raw provenance.
- Record unknown/unmapped states to spot unfamiliar fields.
- Avoid emitting two equivalent series concurrently without flagging migration.

### 11.1. Do Not Discard Raw Data When Normalizing

The normalized schema serves general queries. Raw provider metadata may be needed for support/debugging, yet store only permitted fields with appropriate retention and access controls. You do not need to store full raw responses, prompts, or tool arguments to keep provenance.

### 11.2. Never Map Unknown Values to Success Values

Examples:

- Unknown finish reason → `unknown`, never default to `stop`.
- Missing usage → `missing`, never default to 0.
- Unreadable business status → `unknown`, never default to `succeeded`.
- Unmapped attribute → `unmapped`/quarantine, never silently drop if important.

## 12. Java Example: Version-Aware Metadata Normalization

The example below illustrates an internal adapter accepting raw metadata across versions and normalizing it into an application schema. `RawModelMetadata` and `NormalizedModelMetadata` are **custom-defined records**, not built-in Spring AI/OTel types.

```java
import java.util.Map;
import java.util.Objects;

public final class ModelMetadataNormalizer {

    public record RawModelMetadata(
        String configuredModel,
        String reportedModel,
        Long inputTokens,
        Long outputTokens,
        String rawFinishReason,
        String instrumentationVersion,
        String conventionVersion,
        Map<String, Object> rawAttributes
    ) {}

    public record NormalizedModelMetadata(
        String configuredModel,
        String reportedModel,
        Long inputTokens,
        Long outputTokens,
        String usageStatus,
        String finishReason,
        String instrumentationVersion,
        String conventionVersion
    ) {}

    public NormalizedModelMetadata normalize(RawModelMetadata raw) {
        Objects.requireNonNull(raw, "raw metadata is required");

        Long input = nonNegative(raw.inputTokens());
        Long output = nonNegative(raw.outputTokens());
        String usageStatus = input == null || output == null
            ? "incomplete" : "reported";

        return new NormalizedModelMetadata(
            raw.configuredModel(),
            raw.reportedModel(),
            input,
            output,
            usageStatus,
            mapFinishReason(raw.rawFinishReason()),
            raw.instrumentationVersion(),
            raw.conventionVersion()
        );
    }

    private Long nonNegative(Long value) {
        return value == null || value < 0 ? null : value;
    }

    private String mapFinishReason(String raw) {
        if (raw == null) return "unknown";
        return switch (raw.toLowerCase()) {
            case "stop", "end_turn" -> "stop";
            case "length", "max_tokens" -> "length_limit";
            case "tool_calls", "function_call" -> "tool_call";
            case "content_filter", "refusal" -> "refusal";
            default -> "other";
        };
    }
}
```

**Important caveat:** the raw finish values above are merely examples. Real mappings must follow docs for the specific provider and endpoint; do not apply this switch blindly across every vendor. If two raw values carry different semantics, do not merge them just to simplify the schema. `rawAttributes` may contain sensitive data; never dump the entire map into logs/traces unfiltered.

### 12.1. Why Keep `conventionVersion` in Normalized Records?

When a chart shifts after an upgrade, the team can investigate:

- Which instrumentation version emitted the record?
- Which convention version was declared?
- Were raw fields mapped properly?
- Were old and new data merged into one dashboard?

You do not necessarily need to make convention version a metric tag if its value set grows unbounded; it often fits better in resource/scope metadata, logs, or a migration registry.

## 13. Safe Dashboard Migration

A migration may follow these steps:

1. **Inventory:** list current metrics/spans, names, types, units, tags/attributes, and emitters.
2. **Pin:** record exact dependency versions and instrumentation agents.
3. **Diff:** compare old and new semantic convention docs/release notes.
4. **Classify:** separate renames, type changes, unit changes, semantic changes, deprecations, and removals.
5. **Map:** build the new mapping and test against raw fixtures from both versions.
6. **Bounded dual-read/dual-write:** if needed, use an explicit transition window—never maintain permanently.
7. **Dashboard:** build new queries, verify units/denominators, update alerts.
8. **Canary:** roll out partially, compare real telemetry, and inspect for missing or duplicated spans/metrics.
9. **Switch:** point dashboards/alerts to the new convention.
10. **Retire:** remove legacy queries/adapters once no consumers remain.

### 13.1. Do Not Merge Old and New Series If Semantics Differ

If the old metric measured *time to response headers* and the new metric measures *time to stream completion*, the two cannot be merged into a single p95. Instead:

- Give distinct names/labels according to semantics.
- Display boundary shifts explicitly.
- Run in parallel during a comparison window if needed.
- Switch dashboards once equivalence is verified or the definition change is accepted.

### 13.2. Preserving Historical Comparisons

When a metric name changes, a dashboard may lose a continuous historical series. You can use query migration/mapping or backfilling if supported by your platform and semantics match. **Never backfill old data by assigning it new semantics** if measurement boundaries changed.

## 14. Testing Semantic Conventions by Version

Tests should verify more than "a span exists". Check:

| Test group | Contents | Expectations |
|---|---|---|
| **Name contract** | Span/metric names for pinned versions. | Matches convention or internal catalog. |
| **Attribute contract** | Keys, types, allowed values, requirements. | No silent type/semantic changes. |
| **Unit contract** | Duration, bytes, tokens, counts. | Right units and conversions. |
| **Schema/version contract** | Instrumentation scope/schema URL when present. | Version metadata preserved or absence explicitly noted. |
| **Stability contract** | Experimental/deprecated fields. | Migration policy exists; no unchecked reliance. |
| **HTTP convention** | Method, route, status, client/server links. | Proper route templates and propagation. |
| **GenAI convention** | Operation, model, usage, finish reason. | Accurate mapping per provider/model/version. |
| **Cardinality contract** | Metric labels have bounded value sets. | No request/trace/user IDs in labels. |
| **Error contract** | Timeouts, rate limits, refusals, business rejections. | Separates technical outcome, quality verdict, business outcome. |
| **Compatibility test** | Run identical fixtures on old/new dependencies. | Catches renames, unit shifts, missing or duplicate telemetry. |

### 14.1. Example Mapping Test with JUnit

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;
import org.junit.jupiter.api.Test;

class FinishReasonMappingTest {

    private final ModelMetadataNormalizer normalizer =
        new ModelMetadataNormalizer();

    @Test
    void mapsKnownValuesAndPreservesUnknownState() {
        assertEquals("stop", normalize("stop"));
        assertEquals("length_limit",
            normalize("max_tokens"));
        assertEquals("tool_call",
            normalize("tool_calls"));
        assertEquals("other",
            normalize("new_vendor_value"));
        assertEquals("unknown",
            normalize(null));
    }

    private String normalize(String rawFinishReason) {
        var raw = new ModelMetadataNormalizer.RawModelMetadata(
            "configured-alias",
            "reported-model",
            10L,
            2L,
            rawFinishReason,
            "adapter-version",
            "schema-version",
            Map.of()
        );
        return normalizer.normalize(raw).finishReason();
    }
}
```

This is a **conceptual test template**. To compile, expose the mapping via an appropriate API or test through public `normalize(...)` with an input record; do not turn private methods public just for testing. Raw values must come from real provider fixtures, not just examples.

### 14.2. Testing Old/New Telemetry Under the Same Workload

Run a set of request fixtures against both dependency sets:

- Identical mock model/provider and response fixtures.
- Identical prompt/pipeline/route.
- Record raw spans/metrics from each version.
- Normalize via respective mappings.
- Compare operation counts, attribute presence, types, units, parent-child links, and usage completeness.
- Flag deprecated/unmapped fields and duplicated spans.

You do not need to call a live provider to verify most schema mappings; use mock servers/fixtures. Reserve integration sandboxes for capabilities that cannot be realistically mocked with fixtures.

## 15. Reading Semantic Conventions in the Spring AI Evaluation Workflow

When comparing prompts/models/pipelines, instrumentation version is itself an experimental variable. If baseline uses an old convention and candidate uses a new one, numbers can shift due to **measurement changes** rather than the model.

### 15.1. Metadata of an Evaluation Run

```yaml
evaluationRun:
  datasetVersion: rag-regression-v5
  corpusVersion: policy-corpus-2026-11
  rubricVersion: groundedness-v3
  promptVersion: support-v4
  pipelineVersion: rag-v3
  model:
    provider: provider-a
    configuredId: support-current
    reportedId: chat-family-x-2026-10
  observability:
    springBootVersion: pinned-version
    springAiVersion: pinned-version
    micrometerVersion: pinned-version
    otelInstrumentationVersion: pinned-version
    semanticConventionSchema: schema-url-or-unknown
```

This is an **illustrative record**, not framework configuration. Do not put all these fields into metric tags. Evaluation record/log metadata is the right place to keep detailed versions and link them to traces/cases.

### 15.2. Only Compare Metrics with Matching Semantics

Before comparing p95:

- Identical start/end boundaries?
- Identical units?
- Identical histogram/aggregation?
- Identical sample population and sampling policy?
- Identical handling of retries and streaming/cancellation?
- Same scope—model invocation or workflow request?

Before comparing usage/cost:

- Identical token definitions?
- Identical coverage?
- Identical rate card/currency?
- Identical accounting for retries, cache, embeddings, evaluators?

Before comparing quality:

- Identical dataset/corpus/gold facts?
- Identical rubric/judge version?
- Accurate recording of finish reasons and incomplete outputs?
- Cross-checked against verified tool outcomes?

### 15.3. Hypothetical Regression Example

| Metric | Baseline | Candidate | What to check |
|---|---:|---:|---|
| p95 model latency | 1.2 s | 1.8 s | Same span boundary/unit? |
| p95 end-to-end | 2.0 s | 2.4 s | Did workflow semantics change? |
| Average input tokens | 2,000 | 4,800 | Did prompt/context grow longer? |
| Groundedness pass | 94% | 86% | Which claims/evidence failed? |
| Usage coverage | 100% | 78% | Did the new adapter/convention drop fields? |
| Tool false-success | 0 | 2 | Did backend status mapping change? |

Candidate may genuinely be worse, yet lower usage coverage can distort cost and leave telemetry incomplete. Before blaming the prompt/model, inspect convention mappings, provider adapters, streaming terminal metadata, and evaluator execution.

## 16. Cardinality and Privacy When Applying Conventions

A standardized convention attribute is not automatically fit for a metric label. Distinguish:

- **Low-cardinality attributes:** feature, operation, outcome, criterion, managed model family.
- **High-cardinality attributes:** request ID, trace ID, user ID, evaluation case ID, provider request ID.
- **Sensitive attributes:** prompts, tool arguments, raw document contents, auth headers, email/order details.

High-cardinality and sensitivity are two distinct concepts: a field can be low-cardinality yet sensitive, or high-cardinality yet non-sensitive. Both require policies.

Never put request/trace/user IDs into metric labels. Never put secrets, raw prompts, or RAG documents into span attributes/baggage without explicit authorization, redaction, and retention controls.

## 17. Common Mistakes When Reading Conventions

1. **Treating Spring Boot version as the convention version of the entire trace.** Instrumentations can come from multiple libraries/agents.
2. **Looking only at span names.** Check scope/version/resource and attributes too.
3. **Assuming a schema URL is always present.** Some instrumentations omit schema metadata.
4. **Assuming stable means never changing.** Still watch major upgrades and migration notes.
5. **Equating recommended with stable.** Requirement and stability are two separate dimensions.
6. **Renaming keys without checking type/unit changes.** Dashboards can break silently even when queries run.
7. **Mapping unknown finish reason to stop.** Hides truncated outputs or new values.
8. **Mapping missing usage to 0.** Understates cost.
9. **Mixing model invocation with workflow duration.** Denominators and boundaries differ.
10. **Treating Spring AI metric names as permanent contracts.** Verify each specific release.
11. **Using raw provider fields as labels.** Cardinality and privacy can explode.
12. **Merging technical success, quality PASS, and business success.** Corrupts dashboard meaning.
13. **Failing to test agent and library instrumentation together.** Can drop or duplicate spans.
14. **Backfilling old data under new semantics.** Makes historical baselines dishonest.
15. **Dropping experimental fields without a migration plan.** Can break active diagnostic workflows.

## 18. Practice Exercise

An application upgrades Spring Boot, Spring AI, and OTel Java instrumentation simultaneously. After deployment, dashboards show:

```text
1. Old HTTP metric no longer appears.
2. New metric has a different unit.
3. Model span still exists yet finish reason is missing.
4. Token usage dropped by nearly 30%.
5. HTTP span count nearly doubled.
6. Groundedness pass dropped from 94% to 86%.
7. Tool backend returns PENDING yet assistant says SUCCEEDED.
```

### Questions

1. Why can you not conclude model quality degraded solely from the dashboard?
2. Which versions must be recorded to identify convention sources?
3. How does a Schema URL help and what are its limits?
4. Distinguish missing, unsupported, and not-collected fields.
5. Why can a unit change distort p95?
6. Name two causes for HTTP spans doubling.
7. How can dropping token usage stem from the provider, streaming, or adapter?
8. How must a `PENDING` business status be handled in the final answer?
9. Design four contract tests before the next version upgrade.
10. Which data should stay in evaluation records instead of metric labels?

### Suggested Answers

**1.** Semantic conventions, units, duplicate instrumentation, usage mappings, or the evaluator may have changed. Verify telemetry first before concluding model quality dropped.

**2.** Spring Boot, Spring AI, Micrometer, OTel SDK/Java agent, HTTP client/SDK, provider adapter, and convention/schema version if available.

**3.** A Schema URL indicates the schema used to interpret telemetry on a scope/resource when emitted; not every instrumentation/backend preserves it, and it never replaces migration notes or real data tests.

**4.** Unsupported: endpoint lacks the capability; missing/not reported: that response omitted the field; not collected: provider returned it, yet adapter/processor failed to extract or export it.

**5.** If old values were milliseconds and new ones are seconds, skipping conversion creates a 1,000x skew; boundary shifts also make numbers incomparable even when units match.

**6.** OTel agent and Micrometer/HTTP instrumentation both measuring the same client call, or actual retries increasing. Inspect instrumentation scope, parent-child links, request attempts, and retry counts.

**7.** Provider may omit usage at stream end; client may cancel before terminal chunk; adapter may fail to map the field; convention/response schema changed; code defaulted null to 0.

**8.** Do not confirm completion. The assistant must say pending/unconfirmed per contract; only the authoritative backend transitions the task to SUCCEEDED.

**9.** Examples: HTTP attribute/type/unit migration; GenAI streaming final-chunk usage; span duplication/propagation; finish reason + unknown mapping; evaluator/tool outcome contracts.

**10.** Case ID, trace ID, used source IDs, claim-level evidence, raw finish reason, detailed provider request references, and detailed rubric/corpus/prompt versions belong in access-controlled traces/logs/evaluation stores, never metric labels.

## 19. Key Takeaways

**Semantic conventions define telemetry meaning, names, types, units, and usage; library versions and convention versions do not necessarily match.** In a Spring AI application, HTTP spans, model observations, Micrometer handlers, provider metadata, and custom evaluations can originate from multiple sources. When upgrading, read stability/migration notes, inspect schema URLs if present, compare names/types/units/semantics, and verify what instrumentation actually emits. Use a version-aware mapping layer, keep missing distinct from zero, avoid merging metrics across different boundaries, test old/new fixtures, and compare quality/latency/cost only when data is semantically equivalent. Traces reveal technical flow; evaluation records and authoritative business backends determine whether answers are accurate and tasks actually completed.

### References

- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): attribute, metric, and span conventions by domain.
- [OpenTelemetry — Semantic Convention Stability](https://opentelemetry.io/docs/specs/semconv/general/semantic-conventions/): stability principles and convention evolution.
- [OpenTelemetry — Schemas](https://opentelemetry.io/docs/specs/otel/schemas/): schema URLs and schema transformations.
- [OpenTelemetry — Instrumentation Scope](https://opentelemetry.io/docs/specs/otel/common/instrumentation-scope/): instrumentation scope name/version.
- [OpenTelemetry — Resources](https://opentelemetry.io/docs/specs/otel/resource/): resource attributes and service identity.
- [OpenTelemetry — GenAI Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/gen-ai/): GenAI conventions—check stability per release.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/): HTTP client/server conventions.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): Observation API, handlers, and conventions.
- [Micrometer Tracing](https://docs.micrometer.io/tracing/reference/index.html): tracing bridges, spans, and propagation.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): observability integration by Spring Boot version.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): Spring AI observability by release.
