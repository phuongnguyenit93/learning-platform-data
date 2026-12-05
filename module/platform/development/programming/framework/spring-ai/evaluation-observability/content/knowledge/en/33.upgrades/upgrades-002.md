# Checking Metric Name, Span Name, and Semantic Convention Attribute Changes

After upgrading Spring AI, the application still runs and the `/actuator/prometheus` endpoint still returns data, yet the tool latency dashboard suddenly drops to zero. Another query can no longer find the `tool_call lookup_order` span. The cause may be that instrumentation changed `gen_ai.operation.name` from `framework` to `execute_tool`, changed the contextual span name, added new tags, or Spring Boot changed how long-task timers are exported.

This lesson guides you through **checking metric name, span name, and semantic convention attribute changes when upgrading Spring AI**. We will distinguish observation names, span names, metric names, and tags; build a change matrix from Spring AI 1.x to 2.x; update Prometheus/Grafana; inspect OpenTelemetry conventions; and carry out a controlled migration without losing operational signals.

This lesson belongs to the **Upgrades** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module covers evaluating Spring AI application quality using datasets, relevancy, fact checking, and testing RAG/tool workflows; while measuring metrics, traces, cost, and latency to pinpoint regressions across prompt, model, and pipeline versions. Upgrading observability must preserve visibility into those flows across releases.

> **Rule:** do not treat observation names, span names, backend metric names, and attributes as the same thing. Verify each layer against the exact versions of Spring AI, Spring Boot, Micrometer, and exporter currently running.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish observation names, contextual span names, metric names, and attributes/tags.
2. Compare observability conventions between Spring AI 1.0.x/1.1.x and 2.0.x/2.1.x.
3. Identify the tool span change from `tool_call` to `execute_tool`.
4. Update `gen_ai.operation.name` values and new tool attributes.
5. Recognize ChatClient/Advisor attributes that were deprecated, replaced, or changed in cardinality.
6. Understand why Prometheus may change active metric suffixes even when the observation name is unchanged.
7. Distinguish Spring AI-specific conventions from OpenTelemetry GenAI semantic conventions.
8. Update PromQL, Grafana dashboards, alerts, and recording rules.
9. Verify live telemetry data via Actuator, Prometheus, and the trace backend.
10. Build a migration checklist and compatibility tests for each upgrade.

## 2. Four Naming Layers to Distinguish

A single operation can carry four different name forms across instrumentation and export layers.

| Layer | Example | Where Is It Used? |
|---|---|---|
| **Observation name** | `spring.ai.tool` | Micrometer Observation; base meter name |
| **Contextual span name** | `tool_call lookup_order` or `execute_tool lookup_order` | Span displayed in the trace backend |
| **Prometheus metric name** | `spring_ai_tool_seconds_count` | Time series after Micrometer normalizes the name |
| **Attribute/tag** | `gen_ai.operation.name=execute_tool` | Span classification and metric dimension |

The observation name can remain unchanged while the span name or tag value changes. Similarly, the Prometheus metric name can change due to the Spring Boot/Micrometer version even though Spring AI emits the same observation.

### 2.1. Observation Name

An observation is the unit of instrumentation in the Spring ecosystem. Spring AI creates observations around operations such as ChatClient, advisor, model, tool, and vector store.

Examples:

- `spring.ai.chat.client`
- `spring.ai.advisor`
- `gen_ai.client.operation`
- `spring.ai.tool`
- `db.vector.client.operation`

The observation name is typically used as the base meter name. It is not necessarily the span name displayed in traces.

### 2.2. Contextual Span Name

Micrometer Observation can generate a span name based on convention and context. The tool observation has the base name `spring.ai.tool`, while its contextual name contains the action and tool name. This is where Spring AI changed `tool_call` to `execute_tool` during the migration to 2.0.

Do not build dashboards or trace searches solely on a span name string when instrumentation produces contextual names. Also keep stable attributes for filtering operations.

### 2.3. Metric Names and Tags

A Micrometer `Timer` can be exported as multiple series:

- `_seconds_count`: number of completed operations;
- `_seconds_sum`: total duration;
- `_seconds_max`: maximum duration within the measurement window;
- active long-task timer: count/duration of in-flight operations.

Micrometer tags are exported as labels. For example, `gen_ai.operation.name` becomes `gen_ai_operation_name` in Prometheus.

Therefore, dashboards can break when a **tag value** changes even if the metric name still exists. Inspect both series names and label sets.

## 3. Matrix of Key Changes by Version

This table summarizes changes confirmed from the Spring AI 1.0.9 reference, 1.1.x Javadocs, 2.0 migration notes, and 2.1.0 reference. Some differences stem from the Spring Boot/Micrometer exporter rather than Spring AI itself.

| Component | Spring AI 1.0.x/1.1.x | Spring AI 2.0.x/2.1.x | Impact |
|---|---|---|---|
| Tool observation name | `spring.ai.tool` | `spring.ai.tool` | Base meter remains the tool observation |
| Tool span contextual name | `tool_call <tool-name>` | `execute_tool <tool-name>` | Trace search/grouping by span name must be updated |
| Tool `gen_ai.operation.name` | `framework` | `execute_tool` | Prometheus label/filter changes |
| Tool `spring.ai.kind` | `tool_call` | `tool_call` | Still describes the Spring AI API kind |
| Tool `spring.ai.tool.definition.name` | Present | Present | Continues to support grouping by tool |
| Tool `spring.ai.tool.type` | Not in older verified conventions | Newly added, defaults to `function` | Adds a new label/dimension |
| Tool `spring.ai.tool.call.id` | Not in older verified conventions | Added as a span attribute | Links proposal/callback; do not use as a metric tag |
| Advisor name | High-cardinality | Low-cardinality | Can change the number of metric series |
| Advisor `spring.ai.advisor.type` | Deprecated | Removed from current convention tables | Do not use as a new dimension |
| Active timer in Prometheus | `*_active_count` in Spring Boot 3/Spring AI 1.0 docs | `*_active_seconds_count/sum/max` in 2.1.1-SNAPSHOT metrics reference | Update queries per Spring Boot/Micrometer |
| GenAI provider key | Spring AI uses `gen_ai.system` | Spring AI 2.1 still documents `gen_ai.system` | Do not blindly rename to OTel `gen_ai.provider.name` without changing instrumentation |

### 3.1. Most Important Migration Point: Tool Calling

The Spring AI 2.0 upgrade notes explicitly list four changes:

1. Span name: `tool_call <tool-name>` changed to `execute_tool <tool-name>`;
2. `gen_ai.operation.name`: `framework` changed to `execute_tool`;
3. Added `spring.ai.tool.type`, e.g., `function`;
4. Added `spring.ai.tool.call.id` to the span to hold the tool call ID identified by the chat model.

This is a change that can cause dashboards and trace queries to return empty results without failing application startup. Any query filtering `gen_ai_operation_name="framework"` for tool calls will stop matching after migration.

### 3.2. Do Not Confuse `spring.ai.kind` with `gen_ai.operation.name`

In the current tool observation:

- `gen_ai.operation.name=execute_tool`: describes the operation;
- `gen_ai.system=spring_ai`: framework/provider emitting the observation;
- `spring.ai.kind=tool_call`: framework API kind;
- `spring.ai.tool.definition.name`: canonical tool name;
- `spring.ai.tool.type=function`: tool type.

The first two attributes have different semantics from `spring.ai.kind`. Do not replace every `framework` filter with `execute_tool` if that filter targets ChatClient or Advisor. For those framework-level observations, `framework` remains the value documented by Spring AI 2.1.

## 4. Comparing ChatClient and Advisor Attributes

Beyond tool calling, several ChatClient/Advisor attributes were deprecated or changed cardinality.

### 4.1. ChatClient

The Spring AI 1.0.9 reference lists legacy high-cardinality attributes:

| Legacy Attribute | Status/Meaning in 1.0.9 | Documented Replacement |
|---|---|---|
| `spring.ai.chat.client.advisor.params` | Deprecated | Conversation ID moved to `spring.ai.chat.client.conversation.id` |
| `spring.ai.chat.client.system.params` | Deprecated | `gen_ai.prompt` |
| `spring.ai.chat.client.system.text` | Deprecated | `gen_ai.prompt` |
| `spring.ai.chat.client.user.params` | Deprecated | `gen_ai.prompt` |
| `spring.ai.chat.client.user.text` | Deprecated | `gen_ai.prompt` |
| `spring.ai.chat.client.tool.function.names` | Deprecated | `spring.ai.chat.client.tool.names` |
| `spring.ai.chat.client.tool.function.callbacks` | Deprecated | `spring.ai.chat.client.tool.names` |

In the Spring AI 2.1 reference, the current list of ChatClient high-cardinality keys includes:

- `spring.ai.chat.client.advisors`;
- `spring.ai.chat.client.conversation.id`;
- `spring.ai.chat.client.tool.names`.

The current page no longer lists the deprecated fields above. When upgrading, migrate dashboards to the currently supported fields and inspect live traces before completely dropping compatibility with historical data.

### 4.2. Advisor

| Attribute | Spring AI 1.0.x | Spring AI 2.1 |
|---|---|---|
| `gen_ai.operation.name` | Low-cardinality, `framework` | Low-cardinality, `framework` |
| `gen_ai.system` | Low-cardinality, `spring_ai` | Low-cardinality, `spring_ai` |
| `spring.ai.advisor.type` | Low-cardinality, deprecated | Removed from current convention table |
| `spring.ai.advisor.name` | High-cardinality | Low-cardinality |
| `spring.ai.advisor.order` | High-cardinality | High-cardinality |

Moving `spring.ai.advisor.name` from high-cardinality to low-cardinality can cause this dimension to appear on metrics. Keep advisor names as a finite, stable set; do not generate dynamic advisor names per user, request, or session.

### 4.3. Prompt and Completion Logging

Properties to distinguish from span attributes:

- `spring.ai.chat.client.observations.log-prompt`;
- `spring.ai.chat.client.observations.log-completion`;
- `spring.ai.chat.observations.log-prompt`;
- `spring.ai.chat.observations.log-completion`.

These properties control logging prompt/completion content for debugging. They are neither metric names nor span names. All default to `false`; enabling them can expose sensitive data in logs/traces.

## 5. Comparing Metric Names Across Micrometer and Prometheus

Spring AI registers meters in Micrometer using lowercase dot notation. Registries/exporters convert names into target formats.

Examples:

| Observation/Meter Name | Basic Prometheus Series |
|---|---|
| `spring.ai.chat.client` | Stable 2.1.0 reference lists `gen_ai_chat_client_operation_seconds_count`; 2.1.1-SNAPSHOT metrics reference uses prefix `spring_ai_chat_client` |
| `spring.ai.advisor` | `spring_ai_advisor_seconds_count`, `_sum`, `_max` |
| `gen_ai.client.operation` | `gen_ai_client_operation_seconds_count`, `_sum`, `_max` |
| `gen_ai.client.token.usage` | `gen_ai_client_token_usage_total` |
| `spring.ai.tool` | `spring_ai_tool_seconds_count`, `_sum`, `_max` |
| `db.vector.client.operation` | `db_vector_client_operation_seconds_count`, `_sum`, `_max` |

The `...` in suffix tables means the prefix stays intact and the suffix varies by meter type. Do not append a fixed suffix string to the base name assuming every registry exports the exact same format.

### 5.1. Meter Name and Prometheus Name Are Not Identical

With Micrometer:

~~~java
registry.timer("spring.ai.tool");
~~~

In Prometheus, the timer name may be normalized to `spring_ai_tool_seconds_count`, `spring_ai_tool_seconds_sum`, and `spring_ai_tool_seconds_max`.

Meanwhile, Actuator `/actuator/metrics` queries by the original dot-separated meter name:

~~~text
/actuator/metrics/spring.ai.tool
~~~

Do not use `spring_ai_tool_seconds_count` as the selector for the Actuator metrics endpoint. That is the name after normalization by the Prometheus registry.

### 5.2. Differences Between Stable and Snapshot Metrics References

The stable 2.1.0 observability documentation lists ChatClient series as `gen_ai_chat_client_operation_seconds_*`. Meanwhile, the 2.1.1-SNAPSHOT metrics reference describes the timer prefix `spring_ai_chat_client`, exported as `spring_ai_chat_client_seconds_*`. This is a discrepancy between the two documentation/version lines; do not pick one name and assume it applies to every 2.1.x release.

When upgrading, verify the exact Spring AI and Spring Boot/Micrometer artifacts resolved, then scrape `/actuator/prometheus` to confirm the actual prefix. Document the metrics schema version in the dashboard repository and avoid treating SNAPSHOT pages as a contract for stable releases.

### 5.3. Active Timers Vary with Spring Boot

Spring AI 1.0 documentation and the stable 2.1.0 observability reference still list long-task timers with the `active_count` suffix. The 2.1.1-SNAPSHOT metrics reference illustrates active series as:

- `gen_ai_client_operation_active_seconds_count`;
- `gen_ai_client_operation_active_seconds_sum`;
- `gen_ai_client_operation_active_seconds_max`.

This is a difference between the stable and snapshot docs at the Spring Boot/Micrometer long-task timer export layer. Do not conclude Spring AI changed the observation name merely because active series carry a new suffix. Check the Spring Boot and Micrometer versions in the dependency tree, then verify via a live scrape before updating queries.

## 6. OpenTelemetry Semantic Convention Changes

Spring AI uses Micrometer Observation and attributes prefixed with `gen_ai.*`. These names relate to OpenTelemetry GenAI semantic conventions, but you should not assume every value and operation maps 1:1.

### 6.1. `gen_ai.system` vs. `gen_ai.provider.name`

The OpenTelemetry semantic convention registry currently marks `gen_ai.system` as deprecated and introduces `gen_ai.provider.name`. New GenAI convention docs have moved to a dedicated repository `open-telemetry/semantic-conventions-genai`; the client inference page currently lists conventions as Development status, so schema versioning is needed when ingesting/transforming.

Meanwhile, the Spring AI 2.1 reference still documents `gen_ai.system`:

- `spring_ai` for framework observations such as ChatClient, Advisor, and Tool;
- Provider name, e.g., `openai`, for model operations.

This means `gen_ai.system=spring_ai` on a framework span does not mean Spring AI is an inference provider. It identifies the instrumentation system of the framework-level observation.

**Do not apply a global transform** `gen_ai.system` -> `gen_ai.provider.name`. On model inference spans, you can map the provider if semantics match and rules are explicit. On ChatClient/Advisor/Tool framework observations, preserve the framework meaning or use a separate namespace.

### 6.2. `gen_ai.operation.name`

OpenTelemetry GenAI conventions currently define operations such as `chat`, `generate_content`, `embeddings`, `execute_tool`, and several others. Spring AI has framework-level observations using `framework`, such as ChatClient and Advisor.

Examples:

| Observation | `gen_ai.operation.name` in Spring AI 2.1 |
|---|---|
| ChatClient call/stream | `framework` |
| Advisor execution | `framework` |
| Chat model operation | `chat` |
| Embedding model operation | `embeddings`/corresponding operation |
| Tool execution | `execute_tool` |
| Decision model | `decision` |

Do not replace every `framework` value with `chat`. A ChatClient operation can encompass advisors, model calls, retrieval, and tool calls; it is a framework-layer operation, not a single inference call.

### 6.3. OTel Metric/Span Names Are Not Spring AI Meter Names

Recent GenAI semantic conventions describe the inference span `gen_ai.client.inference` and metric `gen_ai.client.inference.duration`, alongside separate token metrics. Spring AI currently uses the Micrometer observation `gen_ai.client.operation` and Prometheus series such as `gen_ai_client_operation_seconds_count`.

These two naming sets cannot be swapped simply by replacing dots with underscores. They can measure different boundaries:

- The Spring AI model observation measures the `ChatModel.call()`/`stream()` method duration per instrumentation;
- The OTel client inference span defines a logical client call to a GenAI service;
- An HTTP client span measures each individual HTTP request, which may include retries.

If your organization wants to standardize all telemetry on OTel GenAI conventions, establish boundaries, attribute mappings, versions, and ownership first; avoid emitting two metrics with the same meaning simultaneously and double-counting them.

## 7. Prometheus Query Examples Before and After Upgrading

Suppose an existing dashboard counts tool calls by tool name. The metric prefix `spring_ai_tool` may stay the same, while the `gen_ai_operation_name` label changes.

### 7.1. Legacy Query — Spring AI 1.x

~~~promql
sum by (spring_ai_tool_definition_name) (
  rate(spring_ai_tool_seconds_count{
    gen_ai_operation_name="framework"
  }[5m])
)
~~~

### 7.2. New Query — Spring AI 2.x

~~~promql
sum by (spring_ai_tool_definition_name) (
  rate(spring_ai_tool_seconds_count{
    gen_ai_operation_name="execute_tool"
  }[5m])
)
~~~

### 7.3. Compatible Query During Dual-Release Rollout

During a rolling deployment, both 1.x and 2.x pods may emit metrics simultaneously. You can accept both operation values:

~~~promql
sum by (spring_ai_tool_definition_name) (
  rate(spring_ai_tool_seconds_count{
    gen_ai_operation_name=~"framework|execute_tool"
  }[5m])
)
~~~

This is a temporary recording rule for the migration window. Once all instances are upgraded and old data passes retention, narrow the selector back to `execute_tool` so any stray legacy instance returning is detected.

### 7.4. Tool Call Error Rate

Current metrics reference docs use the `error` tag with the exception class on failure and `none` on success. Example:

~~~promql
sum by (spring_ai_tool_definition_name) (
  rate(spring_ai_tool_seconds_count{
    gen_ai_operation_name="execute_tool",
    error!="none"
  }[5m])
)
/
sum by (spring_ai_tool_definition_name) (
  rate(spring_ai_tool_seconds_count{
    gen_ai_operation_name="execute_tool"
  }[5m])
)
~~~

If division by zero is possible when there are no calls, wrap the query with `clamp_min` or display it only when the denominator is greater than zero. Do not aggregate exception classes into a tag with unbounded cardinality.

### 7.5. Token Usage

Spring AI exports the token usage counter `gen_ai_client_token_usage_total` with label `gen_ai_token_type` having values `input`, `output`, and `total`.

Example summing input and output tokens by model:

~~~promql
sum by (gen_ai_request_model, gen_ai_token_type) (
  rate(gen_ai_client_token_usage_total{
    gen_ai_token_type!="total"
  }[5m])
) * 60
~~~

Do not sum `input`, `output`, and `total` together, because `total` already equals the sum of the other two. Doing so double-counts tokens.

## 8. Span Names and Trace Searches Before/After

A trace backend typically allows filtering by span name and attributes.

### 8.1. Before Upgrade

Example tool span trace in Spring AI 1.x:

~~~text
Span name: tool_call lookup_order

Attributes:
  gen_ai.operation.name = framework
  gen_ai.system = spring_ai
  spring.ai.kind = tool_call
  spring.ai.tool.definition.name = lookup_order
~~~

### 8.2. After Upgrade

In Spring AI 2.0+:

~~~text
Span name: execute_tool lookup_order

Attributes:
  gen_ai.operation.name = execute_tool
  gen_ai.system = spring_ai
  spring.ai.kind = tool_call
  spring.ai.tool.definition.name = lookup_order
  spring.ai.tool.type = function
  spring.ai.tool.call.id = call_abc123
~~~

`spring.ai.tool.call.id` links the tool span to the proposal from the chat model. This is a high-cardinality span attribute, useful for trace correlation; do not turn it into a Prometheus label.

### 8.3. Updating Trace Queries

| Legacy Query | New Query |
|---|---|
| Span name starts with `tool_call ` | Span name starts with `execute_tool ` |
| `gen_ai.operation.name = framework` on tool spans | `gen_ai.operation.name = execute_tool` |
| Group by `spring.ai.tool.definition.name` | Keep grouping by tool name |
| No `spring.ai.tool.type` | Can filter/group by tool type |
| No `spring.ai.tool.call.id` | Can correlate proposal/result by call ID |

During the migration window, trace queries can accept both span names. Do not rely on span name as the sole contract for application logic; trace adapters should identify tool spans using a combination of operation attribute, kind, and tool name.

## 9. Cardinality: Which Tags Are Used for Metrics?

Spring AI distinguishes low-cardinality and high-cardinality key values:

- Low-cardinality values are added to both metrics and traces;
- High-cardinality values are added only to traces.

| Attribute | Used for Metrics? | Used for Traces? | Reason |
|---|---:|---:|---|
| `gen_ai.operation.name` | Yes | Yes | Finite set of operations |
| `gen_ai.system` | Yes | Yes | Finite framework/provider set |
| `gen_ai.request.model` | Yes | Yes | Model names usually form a finite deployment set |
| `spring.ai.tool.definition.name` | Yes | Yes | Tool registry has a finite set of names |
| `spring.ai.tool.type` | Yes | Yes | Tool types have a small value set |
| `spring.ai.advisor.name` (2.1) | Yes | Yes | Safe only if advisor names are stable |
| `spring.ai.advisor.order` | No | Yes | Values/order can vary by configuration |
| `spring.ai.tool.call.id` | No | Yes | Each call gets a unique ID |
| `spring.ai.chat.client.conversation.id` | No | Yes | Per-conversation ID |
| `spring.ai.tool.call.arguments` | No | Only when opt-in and protected | May contain PII/secrets |
| `spring.ai.tool.call.result` | No | Only when opt-in and protected | May contain sensitive business data |

Presence of a key on a span does not mean it should become a metric label. Putting conversation IDs or tool call IDs into metrics causes time series counts to grow with traffic and strains Prometheus.

### 9.1. Advisor Name Moved from High to Low Cardinality

In the Spring AI 1.0 reference, `spring.ai.advisor.name` is listed in the high-cardinality table. In Spring AI 2.1, it is listed in the low-cardinality keys of the Advisor observation. This causes it to appear on meter tags under the new convention.

Before relying on the new dimension, verify that advisor names are finite and stable. Avoid constructing advisor names by appending user IDs, request IDs, or tenant IDs.

## 10. Dashboard and Alert Migration Workflow

Do not bulk-edit queries immediately upon reading release notes. Verify the actual telemetry emitted by each version.

### 10.1. Pre-Upgrade Inventory

Record for every dashboard/alert:

- Metric name or observation name;
- Labels/tags used for filtering;
- Span names and span attributes;
- Backend/exporter and version;
- Query owner, thresholds, and data retention window;
- Measurement purpose: ChatClient latency, model latency, tool count, tool failure, token usage, or vector-store latency.

Example inventory:

| Dashboard Panel | Current Data | Change to Verify |
|---|---|---|
| Tool calls/min | `spring_ai_tool_seconds_count`, `gen_ai_operation_name=framework` | Value becomes `execute_tool` |
| Tool latency | `spring_ai_tool_seconds_sum/count` | Metric prefix and label set |
| Tool error rate | `error!="none"` | Keep error tag, update operation filter |
| Tool type breakdown | Not yet present | Add `spring_ai_tool_type` after upgrade |
| Trace search | Span `tool_call *` | Span `execute_tool *`, new call ID |
| Advisor latency | `spring_ai_advisor` | Advisor name is now low-cardinality |
| Model in-flight | `*_active_count` | Check `*_active_seconds_count` per Boot version |

### 10.2. Running Old and New Queries During the Migration Window

During a rolling deployment, Prometheus can scrape series from both old and new versions. Use a temporary compatible selector:

~~~promql
sum by (spring_ai_tool_definition_name) (
  rate(spring_ai_tool_seconds_count{
    gen_ai_operation_name=~"framework|execute_tool"
  }[5m])
)
~~~

Document the migration start and end timestamps. After all instances have upgraded and retention has aged out old data, remove `framework` from the selector to detect if an old instance returns.

### 10.3. Recording Rules to Stabilize Dashboards

If you maintain multiple dashboards, create a shared recording rule:

~~~yaml
groups:
  - name: spring-ai-observability-compat
    interval: 30s
    rules:
      - record: spring_ai:tool_calls_per_second:rate5m
        expr: |
          sum by (spring_ai_tool_definition_name) (
            rate(spring_ai_tool_seconds_count{
              gen_ai_operation_name=~"framework|execute_tool"
            }[5m])
          )
~~~

Dashboards reference the recording rule instead of duplicating version-specific filters. Once migration completes, you only need to update the rule once.

### 10.4. Do Not Combine Active and Completed Durations

Active long-task timers represent in-flight operations. Completed timers represent finished operations. Do not add `active_seconds_sum` to `seconds_sum` to compute total latency; the two series have different lifecycles and meanings.

## 11. Verifying Live Telemetry in the Application

Documentation tells you the expected conventions. Your application's registry tells you what is actually emitted with your resolved dependencies and configuration.

### 11.1. Inspecting Base Meters via Actuator

If the metrics endpoint is exposed, check the base meter names:

~~~text
GET /actuator/metrics/spring.ai.tool
GET /actuator/metrics/gen_ai.client.operation
GET /actuator/metrics/spring.ai.advisor
~~~

Use the dot-separated names from the Micrometer registry, not the underscore-normalized Prometheus names.

### 11.2. Inspecting Series via the Prometheus Endpoint

~~~text
GET /actuator/prometheus
~~~

Look for these series:

~~~text
spring_ai_tool_seconds_count
spring_ai_tool_seconds_sum
spring_ai_tool_seconds_max
gen_ai_client_operation_seconds_count
gen_ai_client_token_usage_total
~~~

Check both label names and values:

- `gen_ai_operation_name`;
- `gen_ai_system`;
- `spring_ai_kind`;
- `spring_ai_tool_definition_name`;
- `spring_ai_tool_type`;
- `error`.

If the meter exists but the series does not, check the registry/exporter, meter filters, metrics enablement, and whether the operation has completed.

### 11.3. Checking the Trace Backend

Execute at least one request with a succeeding tool call and one with a failing tool call. Confirm:

- The tool span has the contextual name matching the version;
- Parent/child relationships remain intact in the trace;
- `gen_ai.operation.name` has the expected value;
- `spring.ai.tool.definition.name` carries the canonical tool name;
- `spring.ai.tool.type` and `spring.ai.tool.call.id` appear on newer versions;
- Error spans carry appropriate status/error attributes;
- Arguments/results are not exported when content logging is not enabled.

Spring AI does not export tool arguments/results by default. The property `spring.ai.tools.observations.include-content` defaults to `false`; enable it only after establishing redaction policies and access controls.

### 11.4. Checking the Dependency Tree

Maven:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.ai,org.springframework.boot,io.micrometer
~~~

Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Do not infer active metric suffixes from the Spring AI version alone. Spring Boot and Micrometer versions affect how timers are exported.

## 12. Compatibility Testing for Metrics and Spans

Create integration fixtures for each release line. Use tool callback stubs and model provider test doubles where appropriate; there is no need to call production systems.

| Test | Scenario | Expected Outcome |
|---|---|---|
| **TC01 — ChatClient observation** | Call `ChatClient.call()` | Observation `spring.ai.chat.client` recorded |
| **TC02 — ChatClient streaming** | Call `ChatClient.stream()` | Observation recorded with proper stream tag |
| **TC03 — Model operation** | Call ChatModel | `gen_ai.client.operation` recorded |
| **TC04 — Token usage** | Provider returns usage metadata | Token counter includes input/output/total |
| **TC05 — Tool observation name** | Execute a tool | Base observation `spring.ai.tool` |
| **TC06 — 1.x tool operation** | Run fixture on Spring AI 1.0.x/1.1.x | `gen_ai.operation.name=framework` |
| **TC07 — 1.x tool span name** | Trace tool call on 1.x | Contextual name `tool_call <tool-name>` |
| **TC08 — 2.x tool operation** | Run fixture on Spring AI 2.x | `gen_ai.operation.name=execute_tool` |
| **TC09 — 2.x tool span name** | Trace tool call on 2.x | Contextual name `execute_tool <tool-name>` |
| **TC10 — Tool type** | Function tool executed | `spring.ai.tool.type=function` present |
| **TC11 — Tool call ID** | Model returns tool call ID | Span includes `spring.ai.tool.call.id` |
| **TC12 — Tool name** | Multiple distinct tools | `spring.ai.tool.definition.name` recorded |
| **TC13 — Error tag** | Tool callback throws exception | `error` differs from `none` |
| **TC14 — Tool content off** | `include-content` disabled | No raw arguments/result exported |
| **TC15 — Tool content on** | Enabled in redacted fixture | Content matches test redaction policy |
| **TC16 — Advisor name cardinality** | Run advisor with fixed name | Tag behavior matches version |
| **TC17 — Advisor type** | Using 2.1 conventions | Does not depend on `spring.ai.advisor.type` |
| **TC18 — Conversation ID** | Chat memory enabled | ID appears only on traces/high-cardinality |
| **TC19 — Prometheus timer** | Scrape after operation completes | count/sum/max exported |
| **TC20 — Active timer** | Hold operation open during scrape | Active series match Spring Boot version |
| **TC21 — Mixed release labels** | Scrape 1.x and 2.x pods concurrently | Compatibility query counts both operation values |
| **TC22 — OTel provider mapping** | Export spans via OTLP | Does not globally rewrite `gen_ai.system` incorrectly |
| **TC23 — No duplicate accounting** | Export same operation across pipelines | Dashboards do not double-count series |
| **TC24 — Regression dashboards** | Replay sample traffic post-migration | Panels/alerts do not go unexpectedly empty |

### 12.1. Assertions to Include in CI

- Verify observation names and tag values on each version line;
- Verify contextual span names and parent-child relationships;
- Verify Prometheus series follow naming conventions;
- Verify active long-task timers per Spring Boot version;
- Verify high-cardinality values do not become metric tags;
- Verify token usage does not double-count input/output/total;
- Verify recording rules handle both 1.x and 2.x data during rolling deployments;
- Verify trace content logging is not unintentionally enabled.

## 13. Observability Upgrade Workflow in CI/CD

1. **Lock the baseline:** record Spring AI BOM, Spring Boot, Micrometer, tracing bridge, and exporter versions.
2. **Inventory dashboards:** export existing PromQL queries, labels, trace filters, alert rules, and recording rules.
3. **Review release notes:** identify breaking changes in span names, attribute values, cardinality, and metric exports.
4. **Create fixtures:** a ChatClient call, model call, advisor, vector query, tool success, and tool failure.
5. **Run on old version:** capture metric expositions, trace snapshots, and label sets.
6. **Upgrade dependencies together:** use the BOM and keep modules on the same release line.
7. **Run on new version:** capture the same fixtures with the same exporter/backend.
8. **Diff telemetry:** compare observation names, span names, attributes, metric names, units, and cardinality.
9. **Update queries:** change operation filters, span searches, and active timer suffixes.
10. **Verify rolling deployment:** confirm temporary queries read data from both versions.
11. **Review cardinality/security:** ensure no IDs or raw content leaked into metric labels.
12. **Release:** keep compatible recording rules active while legacy data remains within retention.

### Pre-Merge Checklist

- [ ] Distinguished observation names, span names, metric names, and attributes.
- [ ] Updated tool span `tool_call` -> `execute_tool`.
- [ ] Updated `gen_ai.operation.name` for tool spans.
- [ ] Verified `spring.ai.tool.type` and `spring.ai.tool.call.id`.
- [ ] Audited deprecated ChatClient/Advisor attributes.
- [ ] Checked advisor name cardinality.
- [ ] Verified active timer suffixes per Spring Boot/Micrometer.
- [ ] Checked `/actuator/metrics` and `/actuator/prometheus`.
- [ ] Verified trace backend with tool success/error fixtures.
- [ ] Updated PromQL, Grafana panels, alerts, and recording rules.
- [ ] Confirmed no high-cardinality metric labels exist.
- [ ] Avoided globally transforming `gen_ai.system` into `gen_ai.provider.name`.
- [ ] Tested dashboard regressions during rolling deployment.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Updating only metric name, not tag value | Query still returns empty | Check label `gen_ai_operation_name` |
| Assuming `spring.ai.tool` is the span name | Trace search misses spans | Separate observation name and contextual span name |
| Replacing `framework` on all observations | ChatClient/Advisor metrics get filtered out | Only change tool filter to `execute_tool` |
| Treating `spring.ai.kind` and `gen_ai.operation.name` as identical | Misclassifies operations | Keep the two semantics separate |
| Treating Prometheus series name as meter name | Actuator metrics endpoint returns not found | Query Actuator using dot notation |
| Attributing active timer suffix to Spring AI | Misdiagnoses version change | Check Spring Boot/Micrometer |
| Putting tool call ID in a metric label | Cardinality explosion | Keep ID on spans only |
| Grouping by dynamic advisor names | Metrics consume excessive memory | Use finite advisor names |
| Summing `input`, `output`, and `total` tokens | Double-counts tokens | Sum only input+output or query `total` alone |
| Globally renaming `gen_ai.system` to `gen_ai.provider.name` | Loses framework-level meaning | Map per observation type |
| Enabling tool content logging in production debug | Exposes inputs/results | Redact and enforce access controls first |
| Skipping rolling deployment checks | Empty dashboards while two versions run | Use time-bounded compatibility queries |

## 15. Practice Exercises

### Exercise 1 — Tool Span No Longer Appears

After upgrading Spring AI 1.1 to 2.0, trace search `tool_call lookup_order` returns no results. State the new span name and attributes to check.

### Exercise 2 — Metric Exists but Dashboard Drops to Zero

The series `spring_ai_tool_seconds_count` still appears, yet a panel filtering `gen_ai_operation_name="framework"` returns zero. Which condition must be updated?

### Exercise 3 — Tool Type Missing on Dashboard

Spring AI 2.x includes `spring.ai.tool.type`, yet the dashboard still cannot group by tool type. Which layers should you inspect: observation, meter tag, Prometheus label, or exporter?

### Exercise 4 — Active Metric Renamed

An application upgrades from Spring Boot 3 to Spring Boot 4 and the query `gen_ai_client_operation_active_count` has no data. Which series name should you inspect and why?

### Exercise 5 — Advisor Name Appears in Metrics

After an upgrade, series count grows with `spring_ai_advisor_name`. Which convention change should you check and how do you bound cardinality?

### Exercise 6 — OpenTelemetry Provider Key

A collector rule converts every `gen_ai.system` into `gen_ai.provider.name`. Why can this be wrong for Spring AI ChatClient spans?

### Exercise 7 — Token Usage

A token dashboard sums the three labels `input`, `output`, and `total`. Why is the total higher than actual? Write the correct query.

### Exercise 8 — Tool Call ID

Operations wants to filter metrics by individual `spring.ai.tool.call.id`. Should this ID be added as a Prometheus label? Propose how to trace it instead.

### Exercise 9 — Mixed Deployment

Half of the pods run Spring AI 1.x and the other half run 2.x. Write a temporary selector to count tool calls from both groups.

### Exercise 10 — Migration Checklist

List the minimum fixtures that must run before merging Spring AI observability changes.

### Suggested Answers

1. The new span name is `execute_tool lookup_order`; check `gen_ai.operation.name=execute_tool`, `spring.ai.tool.definition.name`, and `spring.ai.tool.call.id`.
2. Update the tool filter to `gen_ai_operation_name="execute_tool"`; apply this only to tool observations, not ChatClient/Advisor.
3. Check whether the low-cardinality key is created, the meter is registered, the Prometheus exposition includes the `spring_ai_tool_type` label, and the exporter does not drop labels.
4. Check `gen_ai_client_operation_active_seconds_count`; this is a Spring Boot/Micrometer long-task timer export difference, not necessarily an observation rename.
5. `spring.ai.advisor.name` changed from high to low cardinality. Ensure advisor names are finite and stable, without embedding user/request IDs.
6. `gen_ai.system=spring_ai` on ChatClient denotes framework instrumentation. You cannot treat `spring_ai` as an inference provider and rename it to `gen_ai.provider.name` without defining the semantics.
7. Do not sum all three. Use `gen_ai_token_type!="total"` to sum input and output, or filter specifically for `gen_ai_token_type="total"`.
8. No. It is a high-cardinality ID. Use span attributes and trace search to open the specific tool call.
9. `gen_ai_operation_name=~"framework|execute_tool"` during the migration window; remove `framework` once old data expires.
10. ChatClient call/stream, model call, advisor, vector query, tool success, tool error, Prometheus scrape, active timer, and trace correlation.

## References

- [Spring AI 1.0 — Observability](https://docs.spring.io/spring-ai/reference/1.0/observability/index.html): observations, low/high-cardinality keys, tool calling, and Prometheus metrics on 1.0.x.
- [Spring AI 2.1 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): current conventions for ChatClient, Advisor, model, tool, and vector store.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): tool span name, `gen_ai.operation.name`, `spring.ai.tool.type`, and `spring.ai.tool.call.id` changes when upgrading to 2.0.
- [Spring AI 2.1-SNAPSHOT — Metrics Reference](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/observability/metrics.html): how observations convert to Prometheus series, active timers, token usage, and example queries; this is snapshot documentation and must be verified against your resolved Spring Boot version.
- [Spring AI 1.1.1 — DefaultToolCallingObservationConvention Javadocs](https://docs.spring.io/spring-ai/docs/1.1.1/api/org/springframework/ai/tool/observation/DefaultToolCallingObservationConvention.html): convention and default observation name `spring.ai.tool`.
- [Spring AI 1.1.1 — Constant Field Values](https://docs.spring.io/spring-ai/docs/1.1.1/api/constant-values.html): confirms `DefaultToolCallingObservationConvention.DEFAULT_NAME`.
- [Micrometer — Naming Meters](https://docs.micrometer.io/micrometer/reference/concepts/naming.html): dot notation, backend naming conventions, and tag naming.
- [Spring Boot 3.5 — Metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html): Actuator/Micrometer metrics and endpoints.
- [Spring Boot 4.1 — Metrics](https://docs.spring.io/spring-boot/4.1/reference/actuator/metrics.html): metrics endpoint, registry, and long-task timers on Boot 4.x.
- [OpenTelemetry — GenAI Attribute Registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/gen-ai/): deprecated status of `gen_ai.system` and replacement `gen_ai.provider.name`.
- [OpenTelemetry GenAI — Client Inference](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/client-inference.md): inference span, span name, and metric `gen_ai.client.inference.duration`.
- [OpenTelemetry GenAI — Execute Tool](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/execute-tool.md): conventions for tool execution spans and `gen_ai.tool.name`.

**Conclusion:** Upgrading observability requires checking observation names, contextual span names, metric series, and attributes separately. Spring AI 2.0 replaces the `tool_call` tool span with `execute_tool`, changes `gen_ai.operation.name` from `framework` to `execute_tool`, and adds tool type and tool call ID. Advisor name and several ChatClient attributes also changed in usage/cardinality; Spring Boot/Micrometer can alter active timer suffixes independently of Spring AI. Inspect live telemetry, update queries per version, keep high-cardinality IDs in traces, and standardize on OpenTelemetry conventions only when semantics are clearly mapped. Doing so ensures dashboards, alerts, and trace searches continue to accurately reflect RAG/tool workflow quality across upgrades.
