# Tracking Request IDs, Processing Duration, and Token Usage

When a Spring AI application invokes a model, a single request may pass through many components: authentication, moderation, document retrieval, prompt construction, provider invocation, tool handling, response validation, and result persistence. If logs contain only a single line saying "AI request failed" or measure only total duration, operations teams cannot tell which step was slow, which request caused an error, or where token costs originated.

Observability needs to correlate logs, traces, and metrics for the same request. Request IDs help locate the exact execution flow; traces reveal timing and relationships across steps; token usage supports consumption analysis and cost estimation. These telemetry signals must be recorded in structured form, with bounded cardinality, and without exposing prompts, sensitive data, or credentials.

## 1. Three Pillars of Observability Data

The three telemetry pillars complement each other:

| Pillar | Question Answered | Example |
| --- | --- | --- |
| Logs | What happened in a specific request? | Request timed out calling the chat model; provider returned HTTP 429 |
| Traces | Which steps did the request traverse, and which took time? | HTTP request → moderation → retrieval → chat model → post-processing |
| Metrics | How frequently does a phenomenon occur, and what is the trend? | p95 latency, error rate, input/output tokens, in-flight requests |

Logs capture detailed events; traces link steps through correlation/trace context; metrics aggregate into time series for dashboards and alerts. Do not use logs as a substitute for metrics, and do not place arbitrary identifier values into metric labels.

## 2. Distinguishing Request ID, Correlation ID, and Trace ID

These identifiers serve closely related but distinct purposes:

| Identifier | Scope | Purpose |
| --- | --- | --- |
| Request ID | A single request to the application or one business operation | Look up logs and error responses for that specific request |
| Correlation ID | A business workflow that may span multiple requests or services | Link steps, callbacks, or asynchronous jobs belonging to the same task |
| Trace ID | A distributed trace consisting of multiple spans | Link timing across services and dependencies |
| Span ID | A single operation inside a trace | Identify a specific step such as retrieval or a model call |
| Provider request ID | One API call to the model provider | Cross-reference failures with provider logs/support |

One HTTP request may start one trace, whereas a long-running business workflow may involve multiple requests and traces tied together by a correlation ID. A single request may also produce multiple provider request IDs when retries, tool calls, or multiple model calls occur.

Do not use these identifiers interchangeably. Record each field separately when available to avoid losing traceability.

## 3. Generating or Accepting Request IDs Safely

An application may accept `X-Request-Id` from an API gateway or generate a new ID if the request lacks one. Client-supplied values are untrusted input; validate format and length before placing them into logs or response headers.

Example using a Spring MVC `OncePerRequestFilter`:

```java
import java.io.IOException;
import java.util.UUID;
import java.util.regex.Pattern;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
class RequestIdFilter extends OncePerRequestFilter {

    private static final Pattern SAFE_ID =
            Pattern.compile("[A-Za-z0-9._-]{1,64}");

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {

        String supplied = request.getHeader("X-Request-Id");
        String requestId = supplied != null && SAFE_ID.matcher(supplied).matches()
                ? supplied
                : UUID.randomUUID().toString();

        response.setHeader("X-Request-Id", requestId);
        try (MDC.MDCCloseable ignored = MDC.putCloseable("requestId", requestId)) {
            filterChain.doFilter(request, response);
        }
    }
}
```

This filter illustrates a Spring MVC application. With WebFlux, use a `WebFilter` and Reactor context; do not rely on synchronous ThreadLocal MDC because a request can switch threads. If an API gateway already generates request IDs, standardize validation and forwarding rules across services.

Never put newline characters, tabs, or overly long strings into MDC. Never use user-chosen request IDs as metric labels, because each request could introduce a new value and cause unbounded cardinality growth.

## 4. Using Trace Context for Distributed Tracing

Trace IDs connect spans within the same trace. In the Spring Boot ecosystem, Micrometer Observation and Micrometer Tracing integrate with tracing backends such as OpenTelemetry. When configured properly, trace context propagates over HTTP via the W3C Trace Context standard (`traceparent`, and `tracestate` when present).

Common components:

- `ObservationRegistry`: registry managing observations in the application.
- Micrometer Observation: API for instrumenting operations.
- Micrometer Tracing: creates and propagates trace/span context.
- OpenTelemetry or a corresponding bridge: exports traces to a collector/backend.
- Spring Boot Actuator: provides operational observability features and endpoints per configuration.

Spring AI integrates observability for chat/model operations in supported versions. When Spring Boot and Micrometer are configured properly, Spring AI observations join the same trace alongside your application's observations. Exact observation names, tags, properties, and detail levels depend on the Spring AI and provider version; check the documentation for the release you are deploying.

Do not invent a random trace ID and attach it to logs manually if a tracing system already manages trace context. Use the active trace/span to preserve accurate parent-child relationships across operations.

## 5. Instrumenting Each Step in the AI Pipeline

A single request may involve multiple stages. Create dedicated observations or timers for operationally meaningful steps:

```mermaid
flowchart LR
    A[HTTP request] --> B[Validation / moderation]
    B --> C[Retrieval]
    C --> D[Prompt construction]
    D --> E[ChatModel / provider]
    E --> F[Tool calls if any]
    F --> G[Output validation]
    G --> H[Persist / response]
```

For each step, record duration, completion status, and attempt count. If the model is called multiple times in one request, create a separate span per call and record the actual model/provider used.

Example creating an observation for the overall pipeline:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
class AiPipelineService {

    private final ObservationRegistry observationRegistry;

    AiPipelineService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    String run(String question) {
        return Observation.createNotStarted("app.ai.pipeline", observationRegistry)
                .lowCardinalityKeyValue("ai.task", "question-answering")
                .observe(() -> executePipeline(question));
    }

    private String executePipeline(String question) {
        // Validation, retrieval, ChatClient call, and output validation.
        return "Processed result";
    }
}
```

The observation name and low-cardinality tag in the example are application-defined. You can add child observations for retrieval, moderation, and post-processing to pinpoint slow stages. Never put prompts, request IDs, user IDs, or document IDs into low-cardinality key-values.

## 6. Measuring Latency Properly

At minimum, distinguish these measurements:

| Metric | Start and End | Meaning |
| --- | --- | --- |
| Request latency | From HTTP request arrival at server to response completion | Total end-to-end user wait time |
| Queue wait | From request entering a queue to starting processing | Detects insufficient concurrency or overload |
| Retrieval latency | Time spent fetching and ranking data | Evaluates vector store, database, and reranker performance |
| Model latency | From sending provider request to receiving full response | Measures model/provider processing time |
| Time to first token/chunk | From sending streaming request to the first chunk | Measures when the user first sees output |
| Generation duration | From first chunk to final chunk | Measures time spent generating the remainder |
| Post-processing latency | Time spent parsing, validating, moderating, and persisting | Reveals post-model processing overhead |

Track p50, p95, and p99 instead of averages alone. A rising p95 can reflect long prompts, provider queuing, or retries even while p50 looks healthy. For streaming, record TTFT separately from total completion duration; never treat TTFT as a substitute for full-response SLAs.

## 7. Reading Token Usage from ChatResponse

When the provider returns usage and the integration maps metadata, `ChatResponse` can expose input tokens, output tokens, and total tokens via usage metadata.

```java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.Usage;

void recordUsage(ChatResponse response) {
    if (response == null || response.getMetadata() == null) {
        return;
    }

    Usage usage = response.getMetadata().getUsage();
    if (usage == null) {
        return;
    }

    Long promptTokens = usage.getPromptTokens();
    Long completionTokens = usage.getCompletionTokens();
    Long totalTokens = usage.getTotalTokens();

    // Record available values using metrics or structured logs.
}
```

The usage API may vary across Spring AI versions; some providers omit fields or integrations cannot map every field. Check for nulls and never infer usage from character counts when the provider omits usage data. If pre-request estimation is needed, use a tokenizer matching the model and label it clearly as an estimate.

One business request may involve multiple model calls—for instance, a classifier model followed by an answer model, or multiple tool-calling rounds. Record usage per model call and aggregate by request/correlation ID in the business layer. Do not record only the final response's usage if earlier calls also consumed tokens.

## 8. Distinguishing Input, Output, and Multimodal Tokens

Token usage is more than just the tokens visible in the user question and answer:

- Input may include system messages, conversation history, retrieved documents, tool definitions, and metadata.
- Output may include assistant text, structured output, or tool-call generation depending on provider reporting.
- Images may be billed by resolution, crops/patches, or provider-specific rules.
- Audio/video may be billed by duration, modality tokens, or provider-specific units.
- Cached input tokens or reasoning tokens may be reported separately in certain APIs.

Do not sum usage fields blindly if some are sub-fields or already included in totals. Understand the provider's usage contract and how Spring AI maps it. When comparing two models, use consistent definitions and note which token categories are included.

## 9. Estimating Cost from Usage

If a provider publishes pricing per million input/output tokens, you can compute a baseline cost estimate:

\[
C = \frac{T_{in} \times P_{in} + T_{out} \times P_{out}}{1,000,000}
\]

Where:

- `T_in`: billable input tokens.
- `T_out`: billable output tokens.
- `P_in`: price per one million input tokens.
- `P_out`: price per one million output tokens.

This is only a simplified cost model. Real pricing schedules may separate cached tokens, reasoning tokens, images, audio, video, batch tiers, processing regions, or model/deployment rates. Prices also change over time and across contracts. Version your pricing tables and reconcile against official billing statements.

In code, use `BigDecimal` for monetary calculations:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal estimateCost(
        long inputTokens,
        long outputTokens,
        BigDecimal inputPricePerMillion,
        BigDecimal outputPricePerMillion) {

    BigDecimal million = new BigDecimal("1000000");
    BigDecimal inputCost = BigDecimal.valueOf(inputTokens)
            .multiply(inputPricePerMillion)
            .divide(million, 8, RoundingMode.HALF_UP);
    BigDecimal outputCost = BigDecimal.valueOf(outputTokens)
            .multiply(outputPricePerMillion)
            .divide(million, 8, RoundingMode.HALF_UP);

    return inputCost.add(outputCost);
}
```

Supplied prices must match the exact model, currency, effective date, and token type. Never apply a single flat rate across all providers. For media or cached tokens, extend the calculation per the corresponding price table instead of lumping them into input text.

## 10. Naming Metrics and Controlling Cardinality

Metrics should use stable names and tags. Example application metrics might include:

| Metric | Type | Suitable Tags |
| --- | --- | --- |
| `app.ai.requests` | Counter | `task`, `provider`, `model_tier`, `status` |
| `app.ai.duration` | Timer | `stage`, `task`, `provider`, `status` |
| `app.ai.tokens` | Counter | `direction`, `provider`, `model_tier` |
| `app.ai.retries` | Counter | `stage`, `reason` |
| `app.ai.inflight` | Gauge | `provider`, `model_tier` |
| `app.ai.cost.estimated` | Counter or suitable distribution | `provider`, `model_tier`, `currency` |

Tags must have a finite, controlled set of values. Avoid using these values as metric tags:

- Request ID, correlation ID, trace ID, or span ID.
- User ID, email, tenant ID, or session ID.
- Prompt, response, document ID, URL, or tool arguments.
- Arbitrary request-supplied model names.

Identifiers needed for investigation belong in controlled logs and traces. If the set of supported models is finite, you can use a model tier or a normalized model name from an allowlist.

## 11. Structured Logging and MDC

Key-value logs allow querying by request ID, task, provider, and status without parsing free-form text. Example:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

class AiRequestLogger {

    private static final Logger log = LoggerFactory.getLogger(AiRequestLogger.class);

    void completed(String task, String provider, long elapsedMs, long totalTokens) {
        log.info("AI request completed task={} provider={} elapsedMs={} totalTokens={} requestId={}",
                task,
                provider,
                elapsedMs,
                totalTokens,
                MDC.get("requestId"));
    }
}
```

In environments with JSON logging, configure the encoder to emit separate fields rather than a single flat message string. Never log full prompts or responses by default. If content debugging is ever required, use a time-bounded mode with redacted data and restricted access.

MDC relies on ThreadLocal in many logging backends. With WebFlux, `CompletableFuture`, executors, or async tasks, context may not automatically propagate across threads. Use Reactor Context, Micrometer Context Propagation, or a compatible tracing setup to preserve request/trace context.

## 12. Observing Provider Errors and Retries

Record errors by stage and cause category, not just the exception class:

| Error Category | Fields to Record | Suggested Metric |
| --- | --- | --- |
| Authentication/authorization | Provider, status code, error category | 401/403 error count |
| Rate limit/quota | Provider, retry-after if present, attempt | 429 rate and retry count |
| Timeout/network | Stage, timeout type, elapsed time | Timeout rate and latency percentiles |
| Context/payload limit | Limit type, model tier, size/estimated tokens | Context overflow rate |
| Invalid request/model | Provider, model tier, normalized error code | Request rejection rate |
| Output parse/validation | Output type, validation category | Parse failure and validation failure counts |
| Moderation/policy | Input/output stage, decision | Block/review rate |

When retries occur, each attempt should emit its own span or log event while retaining the business request's correlation ID. Record the attempt number and retry reason. Never log raw provider messages containing sensitive data or URLs containing tokens.

Do not retry indefinitely. Retries increase latency and cost; dashboards should distinguish first-attempt successes from requests that succeeded only after multiple attempts.

## 13. Dashboards and Alerting

An operational dashboard for Spring AI should answer:

- How many requests are in-flight, and how many succeed/fail per task/provider?
- How are p50/p95/p99 latency and TTFT trending?
- Which pipeline stage consumes the most time?
- What are the average and total input/output tokens by model tier?
- What is the estimated cost by hour/day/authorized tenant scope?
- What are the rates of 429s, timeouts, context overflows, output validation failures, and retries?
- Which model/provider degraded in quality or availability after a version change?

Example alert conditions:

1. p95 end-to-end latency continuously exceeds the SLA over a sustained window.
2. Provider error rate or timeout rate spikes sharply.
3. Token usage or estimated cost exceeds the budget for a time window.
4. Context overflow or truncated output rates spike after a prompt change.
5. Queue depth or in-flight request count exceeds capacity thresholds.
6. A provider repeatedly rate-limits requests or trips a circuit breaker.

Base thresholds on application baselines and SLOs. Never alert on a single isolated failure; use time windows and error rates to minimize noisy alerts.

## 14. Privacy and Data That Should Never Be Logged

Observability is not an excuse to copy every piece of data into logs and traces. Prompts and responses can contain personal data, trade secrets, payment details, or proprietary internal documents.

Do not log by default:

- API keys, bearer tokens, cookies, or Authorization headers.
- Full system prompts, user prompts, conversation histories, or tool arguments.
- Image, audio, PDF contents, or full transcripts.
- Emails, phone numbers, addresses, account numbers, or sensitive identifiers.
- Signed URLs or query strings containing credentials.

Prefer logging lengths, counts, data types, reference codes, and check outcomes. If payloads must be retained for investigation, enforce a clear purpose, redaction, encryption, role-based access, retention limits, and access auditing.

## 15. Testing Observability

Do not test only that the model returns the right answer. Verify that telemetry is actually produced and correlated:

1. A request without `X-Request-Id` receives a newly generated ID.
2. A valid request ID is preserved per policy; invalid values are replaced.
3. The request ID appears in logs across synchronous steps.
4. Trace context propagates across HTTP calls or async tasks per configuration.
5. A model call emits the expected observation/span when instrumentation is enabled.
6. Token usage is recorded when returned by the provider and handled safely when absent.
7. A request calling multiple models records per-call usage and aggregates accurately.
8. Retries emit separate attempt events/spans while keeping the same business correlation ID.
9. Metric tags exclude request IDs, user IDs, prompts, and high-cardinality values.
10. Logs contain no secrets or sensitive payloads on error paths.

You can use a test observation registry or meter registry to assert observations and metrics in unit tests. Integration tests can verify trace export using a test collector or mock exporter. You never need to send real sensitive data to prove correlation works.

## 16. Self-Check

1. How do Request ID, Correlation ID, and Trace ID differ?
2. How do logs, traces, and metrics complement one another?
3. Why should retrieval, model call, and post-processing latencies be measured separately?
4. How can `ChatResponse` expose token usage via metadata?
5. Why should usage be recorded per model call when one request has multiple AI steps?
6. Why should request IDs not be used as metric labels?
7. What limitations does MDC have in WebFlux and asynchronous processing?
8. Which data should never be logged or traced by default?
9. Which dashboard metrics help detect rising cost or latency?

Effectively monitoring a Spring AI application requires tying request IDs to traces, timing every pipeline stage, and recording token usage per model call. Combining logs, traces, and low-cardinality metrics with SLO-driven dashboards and redaction policies enables operations teams to pinpoint root causes, control latency and cost, and protect user data.
