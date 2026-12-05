# Adding Actuator, Micrometer, and Compatible Tracing Components

> **Chapter:** Project Setup
>
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluating Spring AI application quality by relevance, fact checking, RAG, and tool calling; while measuring metrics, traces, token usage, cost, and latency to identify root causes of quality regressions across prompt, model, and pipeline versions.
>
> **Reference versions:** Java 21, Spring Boot 4.2.0, Spring AI 2.1.0 (written November 27, 2026). Starter choices and export properties in this lesson apply to the **Spring Boot 4.2 line**; when using Boot 3.x/AI 1.x, check the guide for that exact release line.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Spring Boot Actuator**, **Micrometer Metrics**, **Micrometer Observation**, **Micrometer Tracing**, **OpenTelemetry**, and telemetry storage/visualization backends.
2. Add the right dependencies to export **health/metrics/Prometheus** and **OTLP traces** in a Spring AI application.
3. Enable safe observability settings, choose sampling rates, and verify data reaches the backend.
4. Track the steps **ChatClient → advisor/retriever → ChatModel → tool → evaluator**, including latency and token usage when returned by the provider.
5. Create custom observations/metrics at the evaluation layer to separate `PASS`, `FAIL`, `EVALUATION_ERROR`, and per-stage latency.
6. Analyze results using the Metrics API/PromQL/traces, avoiding the fallacy that an HTTP 200 response means the AI answer is correct.

### An Illustrative Incident

A document assistant performed well on version A; after changing the prompt and raising top-k from 5 to 15 in version B, the team saw **slower p95** and **lower fact checking**. Looking only at final logs makes it hard to tell whether the issue came from slow retrieval, overly long context, extra generation tokens, tool retries, or an unstable evaluator model.

With Actuator + Micrometer + tracing, you measure **where operations ran and how long they took**. With datasets and evaluators, you measure **whether answers still meet quality criteria**. Both signal groups complement each other and are tied to the prompt/model/pipeline version.

## 2. Relationship Between Actuator, Micrometer, and Tracing

| Component | Role in Spring Boot/Spring AI | Typical Output |
|---|---|---|
| **Spring Boot Actuator** | Exposes health, info, metrics, Prometheus endpoints and auto-configures management infrastructure | `/actuator/health`, `/actuator/metrics`, `/actuator/prometheus` |
| **Micrometer Metrics** | `MeterRegistry`, `Timer`, `Counter`, `Gauge`, `DistributionSummary` APIs; adapters for monitoring systems | Request counts, error counts, token counters, durations |
| **Micrometer Observation** | An abstraction recording operations with low/high cardinality keys; can produce metrics and tracing | `ObservationRegistry`, observations for ChatClient/ChatModel/tools |
| **Micrometer Tracing** | Abstraction for traces/spans, span context, sampling, and propagation | Trace ID, span ID, parent/child relationships |
| **OpenTelemetry SDK/exporter** | Tracing implementation and span export over the OTLP protocol | OTLP/HTTP sent to collector/backend |
| **Prometheus** | Periodically **scrapes metrics** from apps, stores time series, and serves queries | Time series, PromQL, alerts |
| **Collector + Jaeger/Tempo/OTel backend** | Receives, processes, stores, or forwards spans; trace analysis UI depending on product | One trace comprising multiple spans per request |
| **Application-written Evaluation runner** | Runs datasets, compares expected/actual, invokes relevance/fact-checking evaluators | PASS/FAIL/ERROR, retrieval recall, quality report |

**Observation** is the bridge: with the proper registry and handlers, a completed observation produces a duration metric; with a proper tracer, it can also create a span. **Actuator alone is not a trace storage system**. Adding the OpenTelemetry starter does not mean traces appear without a collector/backend, endpoint, sampling, and actual requests.

### Signal Flow

~~~mermaid
flowchart LR
  A["Spring AI / Evaluation Runner"] --> B["Micrometer ObservationRegistry"]
  B --> C["MeterRegistry"]
  B --> D["Micrometer Tracing"]
  C --> E["Actuator /actuator/prometheus"]
  E --> F["Prometheus / dashboards / alerts"]
  D --> G["OpenTelemetry OTLP exporter"]
  G --> H["OTel Collector / Tempo / Jaeger"]
  A --> I["Evaluation results and run manifest"]
  I --> J["Quality/regression report"]
  F --> J
  H --> J
~~~

Results such as `relevancePass` or `factCheckPass` are **computed by the evaluation runner itself** based on the rubric/dataset, not auto-generated metrics from merely adding starters.

## 3. Choosing Compatible Dependencies

The main example uses **Spring Boot 4.2.0 + Spring AI 2.1.0 + Java 21**. On other release lines, starter names and exporter properties may differ.

| Dependency | Why It Is Needed | What Happens If Omitted? |
|---|---|---|
| `spring-boot-starter-actuator` | Auto-configures health, metrics, ObservationRegistry, and actuator endpoints | Missing most of Boot's management/observability infrastructure |
| `micrometer-registry-prometheus` | Exposes metrics format for Prometheus scraping | No Prometheus registry/endpoint as configured in the sample |
| `spring-boot-starter-opentelemetry` | Micrometer Tracing + OpenTelemetry + OTLP exporter on Boot 4.2 | Metrics may still exist, but no OTLP tracing pipeline as shown |
| `spring-ai-starter-model-openai` | Provides the model adapter so there are AI calls to observe | No auto-configured OpenAI ChatModel from this starter |
| `spring-boot-starter-webmvc` | Exposes HTTP endpoint for smoke tests | No Spring MVC REST handler for the example |
| `spring-boot-starter-test` | Spring/JUnit testing | No Boot test support in the example project |

**Do not blindly add multiple tracer stacks at once.** Spring Boot supports two common paths: **OpenTelemetry + OTLP** via `spring-boot-starter-opentelemetry`, or **Brave + Zipkin** via `spring-boot-starter-zipkin`. This lesson picks **OpenTelemetry/OTLP** because it connects easily to many backends and collectors; do not add Brave/Zipkin alongside it just to get tracing.

### Complete Maven Example

`pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>ai-observability-lab</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <properties>
        <java.version>21</java.version>
        <spring-ai.version>2.1.0</spring-ai.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.ai</groupId>
                <artifactId>spring-ai-bom</artifactId>
                <version>${spring-ai.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-webmvc</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-starter-model-openai</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>

        <dependency>
            <groupId>io.micrometer</groupId>
            <artifactId>micrometer-registry-prometheus</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-opentelemetry</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Key points to understand:

1. **Spring Boot parent/BOM** manages versions of infrastructure components including Actuator, Micrometer, and the OpenTelemetry starter.
2. **Spring AI BOM** manages Spring AI modules; it does not upgrade Boot or the JDK.
3. No `<version>` needs to be written on individual starters once managed.
4. A model starter only grants the **ability to call the provider**; an API key, authorized model, and real requests are needed to emit AI metrics.
5. These libraries let you **observe** requests; they do not create datasets or score relevance/factuality automatically.

### Equivalent Gradle Configuration

`build.gradle` using Gradle native platforms:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:4.2.0')
    implementation platform('org.springframework.ai:spring-ai-bom:2.1.0')

    implementation 'org.springframework.boot:spring-boot-starter-webmvc'
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'org.springframework.boot:spring-boot-starter-opentelemetry'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

Gradle projects can choose the `io.spring.dependency-management` plugin instead of native platforms, but must understand BOM import order and inspect `dependencyInsight`. Use a Gradle Wrapper compatible with the Boot line; do not mix Boot 3/AI 1 sample APIs with Boot 4/AI 2 starters.

## 4. Configuring application.yml for the Lab Environment

Official properties are read automatically by Spring Boot and Spring AI, whereas `app.*` fields (if added later) are configuration **handled by code your application writes**.

`src/main/resources/application.yml`:

~~~yaml
spring:
  application:
    name: ai-observability-lab
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
    tools:
      observations:
        include-content: false
    vectorstore:
      observations:
        log-query-response: false

management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus"
  tracing:
    sampling:
      probability: 1.0          # Low-traffic lab; do not apply blindly to production
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: ${OTLP_TRACES_ENDPOINT:http://localhost:4318/v1/traces}
~~~

**Explanation of each block:**

- `spring.application.name` identifies the service on dashboards/traces. In production, separate services via resource attributes or per-deployment service names matching your telemetry organization.
- `spring.ai.openai.api-key` comes from environment variables/secrets manager. **Never** replace the placeholder with a real key in committed files.
- `spring.ai.openai.chat.model` is the **Spring AI 2.1** property form; older guides use `spring.ai.openai.chat.options.model` from before API properties changed. Cross-check release notes before upgrading.
- `log-prompt`, `log-completion`, `include-content`, and `log-query-response` disable proactively exporting sensitive prompt/answer/tool/vector contents.
- `management.endpoints.web.exposure.include` is only suitable for labs or protected monitoring networks. Production should restrict endpoints and enforce access/network controls.
- `management.tracing.sampling.probability: 1.0` makes it easy to inspect **every trace in a lab**. Boot defaults to sampling around **10%**; production sampling must balance investigation needs and cost.
- `management.opentelemetry.tracing.export.otlp.endpoint` is the **full trace-specific URL** for OTLP/HTTP. For example, `localhost:4318/v1/traces` only works if a collector is running on a host reachable from the application.

**Important note on OTLP endpoints:**

| Configuration Method | Sample Value | Behavior |
|---|---|---|
| Common endpoint `management.opentelemetry.otlp.endpoint` | `http://collector:4318` | Spring Boot appends `/v1/traces` when used as HTTP fallback |
| Trace-specific `management.opentelemetry.tracing.export.otlp.endpoint` | `http://collector:4318/v1/traces` | Uses URL as-is; does **not** append path again |
| Environment `OTEL_EXPORTER_OTLP_ENDPOINT` | `http://collector:4318` | Mapped to common property if enabled; path per signal |
| Environment `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | `http://collector:4318/v1/traces` | Mapped to trace-specific property; uses URL as-is |

Pick **one clear endpoint convention** and verify it when deploying on Docker/Kubernetes: `localhost` inside a container refers to **that container itself**, not a collector in another container.

### Environment-Specific Configuration

In staging and production, separate endpoints, project/provider credentials, and collector tenants. Condensed config example:

~~~yaml
# application-prod.yml - reference sample only
management:
  endpoints:
    web:
      exposure:
        include: "health,info"
  tracing:
    sampling:
      probability: 0.10
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: ${PROD_TRACES_ENDPOINT}
spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
~~~

In production, Prometheus can still scrape over a controlled management port or private ingress without exposing `/actuator/prometheus` publicly on the user-facing API. Protecting metrics also matters because labels and counts can reveal system topology, models in use, errors, or operational load.

## 5. Making an AI Call to Emit Metrics and Traces

Merely adding dependencies and starting Spring Boot produces some JVM/HTTP metrics, but **does not emit ChatModel/tool/vector metrics** until code traverses those components.

Minimal Spring MVC example:

~~~java
package com.example.observabilitylab;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class AiObservabilityLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(AiObservabilityLabApplication.class, args);
    }
}

record QuestionRequest(String question) {}
record AnswerResponse(String answer) {}

@RestController
@RequestMapping("/api")
class AskController {
    private final ChatClient chatClient;

    AskController(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    @PostMapping("/ask")
    AnswerResponse ask(@RequestBody QuestionRequest request) {
        if (request == null || request.question() == null ||
                request.question().isBlank()) {
            throw new IllegalArgumentException("Question must not be blank");
        }

        String answer = chatClient.prompt()
                .user(request.question())
                .call()
                .content();
        return new AnswerResponse(answer);
    }
}
~~~

This snippet assumes **one suitable ChatModel**, a configured provider, and valid network/API key. With multiple ChatModel beans, explicitly select the desired model and builder before injecting.

**Using the `ChatClient.Builder` auto-configured by Spring Boot/Spring AI** preserves customizers and observation configuration. Calling `ChatClient.builder(model)` manually with a fresh builder can bypass `ChatClientBuilderCustomizer` beans and part of the configured observability.

Real environments also need input validation, timeouts, error handlers, and request size limits. This sample focuses on illustrating traces from a model call; it is not yet a RAG or scoring system.

### Command-Line Smoke Test

~~~bash
java -version
./mvnw -version
./mvnw clean verify
./mvnw spring-boot:run
~~~

In a second terminal:

~~~bash
curl http://localhost:8080/actuator/health

curl -X POST http://localhost:8080/api/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"Explain RAG in one sentence."}'

curl http://localhost:8080/actuator/metrics
curl http://localhost:8080/actuator/prometheus
~~~

On Windows you can use `mvnw.cmd` and `Invoke-RestMethod` or `curl.exe` instead of Unix commands. If `/api/ask` returns **401/403 from the provider**, separate credential/quota issues from metrics/tracing issues. If it returns 200 yet no trace appears in the trace backend, inspect exporter/collector/sampling before blaming Spring AI.

## 6. Which Metrics Does Spring AI Emit?

Spring AI 2.1 uses Micrometer to record several operations. The relationship between **logical observation/metric names** and **Prometheus time series names** must be understood clearly:

| Component | Observation or Logical Metric | Useful Data |
|---|---|---|
| ChatClient | `spring.ai.chat.client` | Duration of full `call()`/`stream()`, potentially including advisor overhead |
| Advisor | `spring.ai.advisor` | Time/execution path of advisors when actually invoked |
| Supported ChatModel and EmbeddingModel | `gen_ai.client.operation` | Model call latency; provider, operation, and model labels |
| Token usage | `gen_ai.client.token.usage` | Input/output/total tokens when reported by the provider |
| Tool calling | `spring.ai.tool` | Tool name, execution duration, result/error |
| VectorStore | `db.vector.client.operation` | `query/add/upsert/delete`, DB, duration |
| HTTP Server (Boot) | `http.server.requests` | HTTP response time, status, route, and errors |
| Custom evaluation | `app.ai.evaluation.case` (custom) | Execution duration of one case/rubric and outcome type |

**A metric will not appear if the corresponding component has not run.** A plain chat question will not emit any VectorStore or tool observations.

### Example Prometheus Names

~~~text
gen_ai_client_operation_seconds_count
gen_ai_client_operation_seconds_sum
gen_ai_client_token_usage_total
db_vector_client_operation_seconds_count
db_vector_client_operation_seconds_sum
gen_ai_chat_client_operation_seconds_count
~~~

Actual names depend on meter names, versions, and exporter naming conventions. `/actuator/metrics` uses **logical names** (such as `gen_ai.client.operation`), whereas `/actuator/prometheus` exports names normalized with underscores, counter/timer suffixes, and labels.

### Avoid Double-Counting Tokens

Spring AI has the logical metric `gen_ai.client.token.usage`, exported as counter `gen_ai_client_token_usage_total`. Series typically carry a `gen_ai_token_type` label with `input`, `output`, or `total`.

When computing total tokens, choose either:

- `input + output` **or**
- `total` only,

never sum all three types, as that double-counts the same tokens.

For models/providers that omit usage, **the counter may stay unchanged**. Missing token samples do not mean a request used 0 tokens; record `USAGE_MISSING` in reports or compute an estimate from a documented source.

## 7. From Prometheus Metrics to Latency, Throughput, and Errors

### Mean Latency of Model Calls

Illustrative PromQL:

~~~promql
sum(rate(gen_ai_client_operation_seconds_sum[5m]))
/
sum(rate(gen_ai_client_operation_seconds_count[5m]))
~~~

The result is average latency in **seconds**, not p95. Filter by `gen_ai_system`, `gen_ai_request_model`, or `gen_ai_operation_name` when multiple providers/models share the same app.

### Model Calls per Second

~~~promql
sum by (gen_ai_request_model) (
  rate(gen_ai_client_operation_seconds_count[5m])
)
~~~

This measures **completed operations** within the time window, not unique user requests. One HTTP request can invoke models multiple times due to tool loops, retries, generator, and judge.

### Input/Output Tokens by Model

~~~promql
sum by (gen_ai_request_model, gen_ai_token_type) (
  rate(gen_ai_client_token_usage_total{
    gen_ai_token_type!="total"
  }[5m])
) * 60
~~~

This gives **tokens/minute** from input/output series, not multiplied by price. Calculating cost requires knowing per-model pricing, token/cache type, and effective dates.

### p95 Requires Histograms

A **timer** typically exports `_seconds_count`, `_seconds_sum`, and `_seconds_max`. Those are **not enough** to compute accurate cluster-wide p95.

In `application.properties` for the measurement environment:

~~~properties
management.metrics.distribution.percentiles-histogram.gen_ai.client.operation=true
~~~

After enabling histograms and collecting enough samples, Prometheus receives `_seconds_bucket` series for querying:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, gen_ai_request_model) (
    rate(gen_ai_client_operation_seconds_bucket[5m])
  )
)
~~~

Some setups only need percentiles/timers with SLO buckets; consult Micrometer/Boot docs and bucket counts to control **cardinality and storage cost**. Never infer p95 from `max` or the mean; p95 over a handful of requests is also unreliable for declaring a regression.

### AI Errors Are Not Equivalent to HTTP Errors

A request returning HTTP 200 can still:

- Fail fact checking.
- Call the wrong tool or pass bad arguments that get caught and handled.
- Retrieve the wrong documents and produce a fluent hallucination.
- Time out on the judge while still returning an answer to the user.

Thus, HTTP/model/tool metrics only describe **operations**; **quality outcomes** must come from evaluation datasets, deterministic assertions, and calibrated judges.

## 8. Creating Custom Observations for the Evaluation Runner

The framework does not know whether a case is scoring `relevance`, `fact_check`, `tool`, or `rag`, nor your project's PASS/FAIL rules. Add an observation in the evaluation runner layer.

Example using Boot-configured `ObservationRegistry`:

~~~java
package com.example.observabilitylab;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.Locale;
import java.util.function.Supplier;
import org.springframework.stereotype.Component;

@Component
public class EvaluationObservation {

    private final ObservationRegistry registry;

    public EvaluationObservation(ObservationRegistry registry) {
        this.registry = registry;
    }

    public <T> T recordCase(String scenario, Supplier<T> operation) {
        String safeScenario = switch (scenario) {
            case "rag", "tool", "no_context" -> scenario;
            default -> "other";
        };

        return Observation.createNotStarted(
                "app.ai.evaluation.case", registry)
            .lowCardinalityKeyValue("scenario", safeScenario)
            .observe(operation::get);
    }
}
~~~

`recordCase(...)` creates an observation wrapping **whatever work is inside the Supplier**. If the Supplier only invokes the evaluator, the metric measures **judge latency**, not the whole pipeline. To measure end-to-end, wrap retrieval, generation, judging, and report writing.

### Evaluation Outcomes as a Dedicated Metric

For runner results, use a counter with bounded labels:

~~~java
package com.example.observabilitylab;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class EvaluationOutcomeMetrics {
    private final MeterRegistry registry;

    public EvaluationOutcomeMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(String scenario, String outcome) {
        // Caller must pass values only from an enum/allowlist;
        // never pass questions, case IDs, or free-form error messages.
        Counter.builder("app.ai.evaluation.outcome")
            .tag("scenario", scenario)
            .tag("outcome", outcome)
            .register(registry)
            .increment();
    }
}
~~~

At the caller layer, restrict `scenario` to `rag/tool/no_context` and `outcome` to `pass/fail/evaluation_error/generation_error/skipped`. Convert `record(String, String)` to enums or validate against an allowlist before calling to avoid creating millions of time series.

One case can have **multiple distinct states**: retrieval PASS, fact checking FAIL, and tool assertion NOT_APPLICABLE. Define per-check/per-rubric metrics or a final outcome governed by a versioned policy to avoid blindly lumping error groups together.

### Why Low Cardinality and High Cardinality Differ

| Attribute | Metric Label? | Trace Attribute or Report? |
|---|---|---|
| `environment=staging` | Yes | Yes |
| `scenario=rag` | Yes | Yes |
| `role=generator/judge` | Yes | Yes |
| `outcome=pass/fail/error` | Yes | Yes |
| `gen_ai.request.model` | Yes if model set is controlled | Yes |
| `run_id`, `case_id` | **No** | Store only in authorized systems with retention |
| Unique User ID / order ID / request ID | **No** | Minimize strictly; consider redaction/pseudonymization |
| Full prompt, raw documents, tool arguments | **No** | Off by default; only in policy-protected systems |
| API key / password / token | **No** | **Never** record in telemetry |

Micrometer uses **low-cardinality key-values** in metrics and traces; **high-cardinality** keys exist only on traces. Calling a field high-cardinality **does not mean it is safe to hold sensitive data**.

## 9. Distributed Tracing: Observing RAG and Tool Calling Flows

A **trace** is a collection of **spans** connected by parent/child or link relationships, typically sharing a trace ID. Each span records operation name, start time, duration, status, and safe attributes.

Expected flow for a RAG application:

~~~text
HTTP POST /api/ask
└─ ChatClient call
   ├─ Advisor A
   │  └─ VectorStore query
   │     └─ EmbeddingModel call (if embedding the question during the request)
   ├─ ChatModel call (generator)
   │  └─ Tool execution (if the model actually requests it)
   └─ ChatClient completion
~~~

An evaluation job can add:

~~~text
Evaluation case (custom Observation)
├─ Retrieval / generator workflow
├─ Relevance judge (ChatModel call)
├─ Fact-check judge (ChatModel call)
└─ Report write
~~~

**This is a logical diagram.** The actual span tree depends on advisors, where observations are created, sync/streaming execution, context propagation, and the provider. Do not assume all steps appear under one parent span if async tasks or queues lack trace context propagation.

### Which Steps Does Spring AI Instrument?

- `spring.ai.chat.client`: when calling `ChatClient.call()` or `stream()`.
- `spring.ai.advisor`: when an advisor actually executes.
- `gen_ai.client.operation`: when invoking a supported ChatModel or EmbeddingModel.
- `spring.ai.tool`: when tool calling executes during a model call.
- `db.vector.client.operation`: when actually interacting with a VectorStore (`query/add/upsert/delete`).

If a question is answered by the LLM **without RAG retrieval**, seeing no vector span is expected behavior. If the model decides not to use a tool, seeing no tool span is not an exporter failure.

### Tracing Across Services and HTTP Clients

If a tool service is called over HTTP, use `RestClient.Builder` or `WebClient.Builder` **auto-configured by Spring Boot** to receive instrumentation and trace propagation. Building an HTTP client manually from an unconfigured builder can drop `traceparent` and prevent the backend from linking spans across services.

In applications using `@Async`, thread pools, Reactor, queues, or custom executors, verify observation/trace context propagation across async boundaries. Disconnected spans do not mean the AI model split itself into separate runs.

**Spring AI 2.1 specific limitation:** on certain OpenAI streaming paths using the async SDK, HTTP spans may **no longer appear as children** of the ChatModel span due to thread switching inside the SDK; official documentation notes this difference. Do not rely solely on HTTP span parent/child nesting to conclude your code is broken if you hit this exact case.

## 10. Viewing Traces via Collector/Jaeger/Tempo

Traces travel along the path:

`Spring Boot → OTLP exporter → Collector/Backend → UI query by service/trace ID`.

At a minimum you need:

1. App includes `spring-boot-starter-opentelemetry`.
2. OTLP/HTTP or OTLP/gRPC endpoint matching the collector and configured protocol.
3. Collector/backend reachable, accepting credentials and TLS if required.
4. Sampling rate high enough to capture test requests.
5. A request that **has actually executed**.

### Minimal Collector for a Local Lab

This illustrative OpenTelemetry Collector config is only for **local verification**. The debug exporter writes span details to collector logs; use only synthetic/mock data.

~~~yaml
# otel-collector-config.yml (create in a separate lab project)
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

**Do not use the debug exporter to log full prompts, answers, or source contents in production.** To view traces in a UI, replace/wire the exporter to Jaeger, Tempo, or an OpenTelemetry platform in an authorized environment. Each Collector release can change exporter syntax; check version docs and startup logs.

In Kubernetes, use the Collector's service DNS instead of `localhost`, e.g., `http://otel-collector.monitoring.svc:4318/v1/traces` when internal infra is configured accordingly; this is only an **illustrative address**, not an existing live service.

### Reading a Trace to Find Bottlenecks

Consider a synthetic example:

| Span | Duration | Investigation Hint |
|---|---:|---|
| HTTP `/api/ask` | 3.8 s | User-facing latency |
| Vector query | 0.9 s | Index, DB connection, filters/top-k |
| ChatModel generator | 2.5 s | Input tokens, model, network/provider |
| Tool call | 0.2 s | External API or retries if present |

These are **synthetic numbers**. Do not sum all durations to get end-to-end time when spans are nested: a parent span's duration **already includes** its child spans. When hunting root causes, inspect the **critical path**, parent-child nesting, and concurrency overlap.

## 11. Sampling, Volume, and Metric Reliability

By default, Spring Boot samples a fraction of requests (around 10%) for tracing. In a lab:

~~~properties
management.tracing.sampling.probability=1.0
~~~

In high-traffic environments:

~~~properties
management.tracing.sampling.probability=0.10
~~~

Some systems use **head-based sampling**, which can drop error traces. To capture rare errors or slow requests, evaluate sampling policies at the SDK/collector/backend—potentially tail sampling depending on infra—while measuring cost and trace drop rates.

Distinguish clearly:

- **Metrics:** generally aggregate every instrumented call and update meters **regardless of whether the trace was sampled**.
- **Traces:** only a subset of requests are stored when sampling is below 1.0.
- **Logs:** depend on logging levels and pipelines, not automatically tied to trace sampling.
- **Evaluation data:** dataset/case reports can record every case even when only a fraction of traces are kept.

**Never infer absolute error/quality rates from a biased sampled trace set**. Compute quality rates over datasets or un-sampled aggregated counters, and use traces to inspect specific execution paths.

### Histograms Have Cost Too

Every combination of `model × scenario × environment × outcome` and every histogram bucket creates additional time series. Keep label sets small, enable histograms only on key timers, and bound model ID values/lengths. Exporting full request IDs or `case_id` to Prometheus can cause monitoring costs to explode rapidly.

## 12. Separating Quality, Latency, and Cost

Spring AI Evaluation & Observability requires at least two measurement groups.

**Dataset quality:**

- `answer_relevance_pass_rate`: share of answers relevant per rubric.
- `fact_check_pass_rate`: share of claims supported by context.
- `retrieval_recall@k`: share of relevant documents found in top-k, when ground truth IDs exist.
- `tool_argument_success_rate`: share of invocations with right tool and arguments.
- `evaluation_coverage`: share of cases validly scored; excludes `EVALUATION_ERROR`.

**Operations from metrics and traces:**

- `p50/p95/p99` latency for HTTP, retrieval, generator, judge, and tools.
- Input/output tokens, retries, timeouts, and 429/5xx responses.
- Concurrency, queue/wait time, tool invocation counts.
- Estimated cost by provider/model, rate card, and timestamp.

| Scenario | Quality | Observability | Interpretation |
|---|---|---|---|
| Answer accurate but p95 rises | Passing | Degrading | Investigate bottleneck before tweaking prompt/index |
| Latency drops but fact check drops | Degrading | Improving | Never trade correctness away without policy approval |
| Traces normal but relevance low | Degrading | Normal | Inspect prompt, model, context, dataset/rubric |
| Many `EVALUATION_ERROR`s | Inconclusive | Judge/quota/timeout trouble | Fix scoring infra before blaming generator quality |
| Tokens grow with top-k | Unclear | Cost rising | Compare context snapshots, chunking, and quality gain |

### Cost Cannot Be Inferred from One Token Metric Alone

With pricing per **one million tokens**:

\[
C_{\text{model call}}
= \frac{T_{\text{input}}}{10^6}P_{\text{input}}
+ \frac{T_{\text{output}}}{10^6}P_{\text{output}}
\]

For a case with a generator and two judges:

\[
C_{\text{case}}
= C_{\text{generator}}
+ C_{\text{judge,relevance}}
+ C_{\text{judge,fact}}
+ C_{\text{embedding/retrieval/tools}}
\]

Rates for cached tokens, reasoning tokens, batch mode, or providers change over time. Usage data may be missing or split by category. Keep **model ID, applied rate card, date, token type, retries**, and a `usage_status` field in reports; never fill in 0 cost when the provider omits usage.

### Avoid Double-Counting Time and Tokens

- `ChatClient` duration can include advisors and ChatModel calls; do not add parent and child durations together.
- Generator, relevance judge, and fact-check judge can be **three separate model calls**; keep judge costs separate from user-facing generator costs.
- When token metrics report `input`, `output`, and `total`, use one summing convention so you do not double-count.
- Tool/API/database costs are billed separately and do not appear in `gen_ai.client.token.usage`.

## 13. Investigating Regressions Across Prompt/Model/Pipeline Versions

You cannot compare runs accurately by looking at latency charts without knowing what configuration produced them. Each benchmark/evaluation run should record a **run manifest**:

~~~yaml
run_id: "eval-staging-2026-11-27-001"
environment: "staging"
git_commit: "example-commit"
java_version: "21"
spring_boot_version: "4.2.0"
spring_ai_version: "2.1.0"
generator_model: "generator-model-id"
judge_model: "judge-model-id"
prompt_revision: "prompt-v3"
judge_rubric_revision: "rubric-v2"
dataset_revision: "qa-cases-v5"
corpus_revision: "documents-v7"
index_revision: "vector-index-v7"
retrieval:
  top_k: 5
observability:
  collector: "staging-collector"
  tracing_sampling_probability: 1.0
  metric_schema_revision: "metrics-v1"
~~~

This is **synthetic metadata**. Never store secrets, full prompts, private documents, or user identifiers in manifests; keep raw source contents in an appropriately permissioned store if reproduction is needed.

### Two-Run Comparison

| Variable | Baseline A | Candidate B |
|---|---|---|
| Dataset / rubric | `qa-v5` / `rubric-v2` | Unchanged |
| Generator model | Model X | Unchanged |
| Retrieval top-k | 5 | 15 |
| Prompt revision | `prompt-v3` | Unchanged |
| Observation/trace config | 100% sampling in lab | Unchanged |
| Measurements | Recall@k, factuality, tokens, p95 | Same methodology |

Here only top-k changed. If retrieval latency and input tokens increase while factuality does not improve, you have grounds to reduce top-k or improve reranking; still verify sample counts and real traces before concluding.

### Investigation Direction by Symptom

| Symptom | Check First |
|---|---|
| `db.vector.client.operation` slow | Database/index, filters/top-k, connection pooling, embeddings |
| `gen_ai.client.operation` slow, input tokens rise | Prompt/context length, model, provider, rate limits |
| `spring.ai.tool` frequent or failing | Tool selection, arguments, downstream APIs, retries/timeouts |
| Fact checking drops while metrics look steady | Evidence snapshot, answer, model, rubric, judge calibration |
| Scoring error rate rises | Judge endpoint, quotas, timeouts, output parsing |
| Missing traces while metrics stay intact | Sampling/collector/OTLP endpoint/context propagation |
| Missing token counter while model answers | Provider usage semantics, streaming response, instrumentation version |

## 14. Configuring Observability Data Protection

Traces and logs can be as sensitive as AI answers, especially in RAG apps using internal documents. By default, Spring AI **does not proactively export full** prompt/completion/tool arguments or vector responses; keep these disabled unless explicitly needed and authorized.

~~~yaml
spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
        include-error-logging: false
    tools:
      observations:
        include-content: false
    vectorstore:
      observations:
        log-query-response: false
~~~

Additional controls:

1. **Secrets** (provider keys, OTLP bearer tokens, DB passwords) stay in env/secrets managers; never log headers or dump all Spring properties.
2. **Prompt injection** from RAG/tool responses can cause models to emit or log policy-violating content; treat retrieved data as untrusted input.
3. **Metric tags** use bounded allowlists; never attach `case_id`, `user_id`, prompts, or raw documents.
4. **Trace backends** enforce RBAC, encryption in transit, retention limits, and per-environment tenant isolation.
5. **Actuator endpoints** are exposed only to authorized monitoring infra; never broadly expose `env`, `configprops`, or `heapdump`.
6. **Judge data** sends only authorized documents/questions to the evaluator provider; do not assume all production data is cleared for offline evaluation.

**High cardinality is purely a technical classification.** A `highCardinalityKeyValue("userId", "...")` may avoid becoming a Prometheus label, yet still reach the tracing backend; to preserve privacy, either **do not send it** or apply redaction and strict access controls.

## 15. Layer-by-Layer Verification

Ordered verification pinpoints exactly which layer is broken.

| Step | Check | Passing Criteria |
|---|---|---|
| 1. Dependencies | Maven dependency tree/Gradle dependencyInsight | Boot 4.2 + AI 2.1 aligned; tracing/registry on runtime classpath |
| 2. Startup | Spring context and health | App boots cleanly; health reports appropriate status |
| 3. Base metrics | `/actuator/metrics`, `/actuator/prometheus` | JVM/HTTP or actuator metrics present; Prometheus registry active |
| 4. Model call | `POST /api/ask` using test provider | ChatClient/ChatModel operations appear after request |
| 5. Trace export | Collector logs/backend UI | Trace received; trace ID and operations match |
| 6. RAG/tool | A case with real vector query/tool | Matching spans/metrics appear when branch executes |
| 7. Evaluation | Runner executes labeled dataset | PASS/FAIL/ERROR, timings, coverage, and versions recorded |
| 8. Regression | Lock dataset/rubric and vary one parameter | Report links quality with metrics/traces for the exact run |

**Note:** the author of this knowledge module only creates Markdown/YAML instructional material. Commands in this lesson are guides for learners to run in a **hands-on project with appropriate dependencies and providers**, not build outputs executed here.

### Smoke Testing with Fake Models vs. Real Integration

In unit tests, use fakes/mocks for `ChatModel` and automatically verify evaluator logic, tool assertions, and dataset loading. A separate integration test authorized to use test provider credentials should execute **a small number of real calls** to confirm instrumentation and environment policies. Never force every pull request to call paid models just to inspect a meter.

## 16. Common Pitfalls When Adding Actuator and Tracing

| Symptom | Common Cause | Fix |
|---|---|---|
| `/actuator/health` 404 | Actuator not added, wrong base path, or web endpoint disabled | Check runtime dependencies and endpoint mapping |
| `/actuator/prometheus` 404 | Missing registry or `prometheus` not exposed | Add `micrometer-registry-prometheus`, check `management.endpoints.web.exposure.include` |
| Metrics exist but no traces | Missing tracing starter, low sampling, or OTLP disconnected | Check `spring-boot-starter-opentelemetry`, exporter endpoint, and collector logs |
| OTLP exporter returns 404 | Trace-specific URL missing/wrong `/v1/traces` or wrong protocol | Distinguish common vs. trace-specific endpoint; check HTTP/gRPC |
| Model calls work but no token usage | Provider/streaming omits usage | Inspect model response metadata; do not default to 0 tokens |
| No vector/tool span | Did not pass through instrumented VectorStore/tool | Run a real RAG/tool case, verify branch execution |
| Disconnected traces | Manually created HTTP client, async executor, or queue drops context | Use auto-configured builders and context propagation mechanisms |
| Prometheus lacks `_bucket` | Histogram not enabled for timer | Enable distribution histogram; send enough requests afterward |
| Unstable p95 | Too few samples, fragmented labels, many cold starts | Use sufficient workload, sensible label grouping, and matching windows |
| Dashboard cost rises without quality gain | Longer top-k/context or increased retries | Compare input/output tokens, model/corpus/index, and run manifest |
| Lost observations after Spring AI upgrade | Observation/label names changed or different builder API | Read release notes, inspect live metrics, update dashboards |
| Traces contain sensitive data | Prompt/tool/vector content export or SDK logs enabled | Disable content logging; audit all export pipelines and retention |
| Metric series explode | Put case ID/user ID/prompt into low-cardinality keys | Standardize enum labels, bound model IDs, and review meter tags |

### Distinguishing "Missing Metric" from "Zero Metric"

With Micrometer, many meters are only registered **after the first operation runs**. Calling `/actuator/metrics` before any AI call may not show `gen_ai.client.operation` yet. If a provider omits token usage, token counters may also remain absent. Execute a qualifying request first, then check again.

## 17. Guided Hands-On Lab

### Exercise A — Verify Observability Infrastructure

1. Add Actuator, Prometheus registry, and the Spring Boot OpenTelemetry starter via Maven/Gradle.
2. Start the app with **test provider credentials**, sampling 1.0, and a local OTLP collector.
3. Call `/actuator/health`, `/actuator/metrics`, and `/actuator/prometheus`.
4. Send a valid `POST /api/ask`; verify ChatModel metrics appear and a trace reaches the collector.
5. Stop the collector and call again: observe exporter warnings and verify whether the app still answers per policy (never make trace export a hard failure condition for user requests).

**Details to record:** service name, JDK/Boot/AI versions, model ID, exporter URL **without secrets**, test trace ID, and list of observed metric names.

### Exercise B — Measure Per-Component Latency

Build a simulated RAG flow in the test environment:

1. Retriever returns synthetic documents with IDs.
2. Generator receives the exact context.
3. Judge scores relevance and fact checking using a test model, or a mock if testing metrics only.
4. Add custom observations per case and outcome metrics.
5. Inspect span durations: retrieval, ChatModel generator, and judge.

**Details to record:** sample count, p50/p95 (if enough samples), input/output tokens if available, quality PASS/FAIL, and separate `EVALUATION_ERROR`. Never store individual questions in time series metrics.

### Exercise C — Enable Histograms and Write a PromQL Query

1. Enable histograms for `gen_ai.client.operation` in the lab environment.
2. Send enough requests to build a non-empty latency distribution.
3. Verify Prometheus has `gen_ai_client_operation_seconds_bucket`.
4. Compute p95 with `histogram_quantile`, then compare it with `mean` derived from sum/count.
5. Explain why p95 and mean diverge when a few abnormally slow requests occur.

### Exercise D — Detect a Simulated Regression

Keep dataset, judge/rubric, model, and prompt constant; raise top-k from 5 to 15 in staging:

- Compare quality (`retrieval_recall@k`, relevance, fact checking) and coverage.
- Compare `db.vector.client.operation`, `gen_ai.client.operation`, input tokens, and p95.
- Inspect the trace of the slowest case; pinpoint with evidence where extra time went.
- Write one paragraph explaining the change and conclusion limits; if the judge has error margins, add human review or repeat runs.

**Goal:** demonstrate root-cause tracing using **quality + observability data** instead of merely saying "AI got slower."

### Self-Check Questions

1. Is adding `spring-boot-starter-actuator` enough to generate and store distributed traces? Why or why not?
2. What conditions are needed for `/actuator/prometheus` to appear?
3. Why does **spring.ai.chat.client** duration differ from **gen_ai.client.operation** duration?
4. If a chat request invokes no tools, should a `spring.ai.tool` metric appear?
5. When is `gen_ai.client.token.usage` missing? Why should you not record 0?
6. Is `_seconds_sum / _seconds_count` the p95 latency?
7. Why are histogram buckets required before computing p95 with `histogram_quantile`?
8. Where should `run_id` and `case_id` live to link reports with traces without inflating metric cardinality?
9. Why should dev and prod environments use separate OTLP tenants and retention?
10. A judge upgrade lowered pass rates while generator and inputs stayed the same. What should you investigate?

**Hints:** (1) needs tracing starter, SDK/exporter, collector, sampling; (2) Actuator, Prometheus registry, and web exposure; (3) ChatClient includes advisor overhead; (4) no, if no tool executed; (5) provider omits usage; (6) that is only the mean; (7) percentiles require a bucket distribution; (8) authorized report store/trace attributes, not metric labels; (9) access and data isolation; (10) judge/rubric drift and calibration against human labels.

## 18. Pre-Completion Setup Checklist

- [ ] Selected compatible Java, Spring Boot, and Spring AI versions.
- [ ] Included `spring-boot-starter-actuator` and Prometheus registry if using Prometheus.
- [ ] Included **one** appropriate tracing stack, e.g., `spring-boot-starter-opentelemetry` for OTLP.
- [ ] Configured OTLP endpoint with matching signal/protocol/path; collector/backend is actually running.
- [ ] Actuator endpoints are intentionally exposed and secured per environment.
- [ ] Verified `health`, `metrics`, and `prometheus` after at least one real AI request.
- [ ] Confirmed ChatClient/ChatModel metrics, token usage when reported, and VectorStore/tool metrics when branches run.
- [ ] Verified end-to-end traces with proper context propagation; understand streaming/async caveats.
- [ ] Sampling is appropriate—never 100% in production purely for debugging.
- [ ] Metric labels have low cardinality and contain zero PII, secrets, or raw prompts.
- [ ] Custom observations exist for the evaluation runner with separated error states.
- [ ] Histograms enabled if dashboards truly require aggregated percentiles.
- [ ] Manifest saved: dataset, rubric, prompt, model, index, framework, and telemetry versions.
- [ ] Reports always present quality **alongside** latency, tokens, cost, and coverage.

## 19. Official References

1. [Spring Boot 4.2 — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): health, exposure, Prometheus endpoint conditions, and access controls.
2. [Spring Boot 4.2 — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer registries, Prometheus, meter names, and histogram distribution properties.
3. [Spring Boot 4.2 — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): OpenTelemetry/OTLP starter, Zipkin alternative, sampling, and trace propagation.
4. [Spring Boot 4.2 — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): `ObservationRegistry`, resource attributes, and common/signal-specific OTLP configuration.
5. [Spring AI 2.1 — Observability](https://docs.spring.io/spring-ai/reference/observability/): ChatClient, Advisor, ChatModel, EmbeddingModel, tools, VectorStore, token metrics, and sensitive-content policies.
6. [Spring AI 2.1 — Metrics Reference](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/observability/metrics.html): Prometheus time series, token types, and PromQL examples.
7. [Spring AI 2.x — Upgrade Notes](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html): configuration property and observability changes in the 2.x line.
8. [Micrometer — Observation Concepts](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): low/high cardinality, observation lifecycle, and handlers.
9. [OpenTelemetry — Collector Configuration](https://opentelemetry.io/docs/collector/configuration/): OTLP receivers, processors, and exporters.
10. [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): computing percentiles from histograms and limits of mean/max.

> **Remember:** **Actuator** opens management endpoints, **Micrometer** collects metrics/observations, and **tracing + OTLP** stitches processing steps into traces. To catch Spring AI quality regressions, link those operational signals with **datasets, relevance/fact checking, tool assertions, and prompt/model/pipeline versions**; no single starter set replaces evaluating answers.
