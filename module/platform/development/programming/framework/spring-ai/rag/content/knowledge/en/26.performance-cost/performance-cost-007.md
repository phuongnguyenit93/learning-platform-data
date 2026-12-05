# End-to-End Deadlines and Retries for Transient Failures

In a **SPRING_AI_RAG** application, a single request typically passes through many steps: authentication, query rewriting, query embedding, vector retrieval, metadata filtering, reranking, context assembly, chat model invocation, optional tool calls, and response generation. Each component may have its own timeout, yet total elapsed time can still exceed what users or API gateways tolerate. Worse, if every layer retries independently, a transient hiccup can multiply requests, drive up model costs, and overload systems right when a provider is struggling.

The solution coordinates two mechanisms. An **end-to-end deadline** caps remaining time across all steps of one request. **Conditional retries** repeat an operation only when the failure is transient, sufficient deadline budget remains, and retrying will not cause duplicate side effects. The deadline is the hard outer bound; per-step timeouts and retries must fit inside it.

## 1. Why Per-Step Timeouts Are Not Enough

Suppose every component has a 10-second timeout. A RAG request might spend 8 seconds in embedding, 8 seconds in vector search, 8 seconds in reranking, and 8 seconds in chat completion. No single step exceeded its own timeout, yet the user waited over 30 seconds.

Another failure happens when a step errors and retries on its own. If the chat model retries 3 times, the vector store retries 3 times, and the API layer also retries the whole request twice, one incoming request can fan out into many downstream service calls. A gateway timeout does not automatically abort backend work either; if threads or HTTP calls keep running, resources and tokens continue burning.

Distinguish these limits:

| Limit | Scope | Example |
| --- | --- | --- |
| Connect timeout | Establishing connection to a service | Time to open TCP/TLS connection |
| Response/read timeout | Waiting for response data from a service | Time waiting for provider response |
| Per-attempt timeout | One specific invocation | One embedding or chat completion call capped at 4 seconds |
| Stage timeout | An entire stage, possibly spanning multiple operations | Retrieval stage capped at 1.5 seconds |
| Idle timeout | Gap with no new data arriving | Streaming emits no tokens for 5 seconds |
| End-to-end deadline | From request arrival until response completion | Entire RAG request capped at 12 seconds |
| Queue deadline | Wait time before a worker begins processing | Ingestion job cannot wait in queue over 2 minutes |

Low-level timeouts free hung connections. End-to-end deadlines stop individual timeouts from stacking past the request budget. Configure both.

## 2. Defining Deadlines and Allocating Time Budgets

Create the deadline at the request ingress, right after basic authentication and before starting resource-intensive pipeline work. Each step draws remaining time from that deadline instead of starting a fresh independent clock.

Example 12-second budget for a RAG question:

| Stage | Reference budget |
| --- | ---: |
| Authentication, scope check, and request prep | 300 ms |
| Query rewrite (if enabled) | 800 ms |
| Query embedding | 1,200 ms |
| Vector retrieval and metadata filtering | 1,000 ms |
| Reranking and context selection | 1,500 ms |
| Chat completion | 6,000 ms |
| Citation assembly, serialization, and response | 500 ms |
| Buffer for retries or variance | 700 ms |
| **Total** | **12,000 ms** |

This is an example starting point for measurement, not a universal default. Actual budgets depend on p95/p99 latency, SLAs, model choice, context length, and vector store performance. When the chat model consumes most of the latency, reserve enough budget for generation and tighten earlier stages.

Allocation principles:

- Never grant a stage more time than remains on the deadline.
- Keep a small reserve for response mapping, essential logging, and network egress.
- If the request exhausts its budget before generation, return a controlled error or defined fallback; never start a model call that cannot finish in time.
- Skip optional stages like query expansion, secondary reranking, or supplemental tool calls when insufficient budget remains.
- For long ingestion workloads, use asynchronous jobs with job deadlines rather than holding HTTP requests open for minutes.

```mermaid
flowchart TD
    A[Receive request] --> B[Create end-to-end deadline]
    B --> C[Authenticate and prepare]
    C --> D[Query rewrite / embedding]
    D --> E[Vector retrieval]
    E --> F[Rerank and context assembly]
    F --> G{Sufficient budget remaining?}
    G -->|No| X[Controlled fallback or timeout]
    G -->|Yes| H[Chat model]
    H --> I{Tool call?}
    I -->|Yes, budget left| J[Tool timeout + permission check]
    J --> H
    I -->|No| K[Validate, citations, serialize]
    K --> L[Respond before deadline]
```

## 3. Using a Monotonic Clock for Remaining Time

Do not use `LocalDateTime.now()` or `Instant.now()` to measure elapsed durations within a process because wall clocks can jump due to NTP sync or manual adjustments. `System.nanoTime()` is suited for monotonic duration tracking inside a JVM.

A small deadline class can hold expiration time on a monotonic clock:

```java
import java.time.Duration;

public final class RequestDeadline {

    private final long deadlineNanos;

    private RequestDeadline(long deadlineNanos) {
        this.deadlineNanos = deadlineNanos;
    }

    public static RequestDeadline after(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        return new RequestDeadline(System.nanoTime() + budget.toNanos());
    }

    public Duration remaining() {
        long nanos = this.deadlineNanos - System.nanoTime();
        if (nanos <= 0) {
            throw new RequestDeadlineExceededException();
        }
        return Duration.ofNanos(nanos);
    }

    public Duration cap(Duration stageLimit) {
        Duration left = remaining();
        return left.compareTo(stageLimit) < 0 ? left : stageLimit;
    }

    public boolean canWait(Duration backoff, Duration minimumNextAttempt) {
        Duration required = backoff.plus(minimumNextAttempt);
        return remaining().compareTo(required) > 0;
    }
}
```

`RequestDeadlineExceededException` is an application exception representing deadline expiration. `cap()` bounds a stage timeout to the smaller of the stage limit and remaining request time. `canWait()` helps retry logic decide whether enough time remains after backoff for another attempt.

Never pass raw `System.nanoTime()` values across processes. When calling downstream services over HTTP or a message broker, propagate an agreed absolute deadline or remaining budget in milliseconds; the receiving service must subtract elapsed transit time, enforce its own upper bound, and reject already-expired requests. Never trust arbitrary client-supplied deadlines to let requests run longer than server policy allows.

## 4. Deadlines Must Flow Through the Entire RAG Pipeline

Every stage receives the same `RequestDeadline` or equivalent abstraction. A stage must never reset a brand-new deadline, as doing so erases time spent in earlier steps.

Orchestration service example:

```java
import java.time.Duration;

public class RagOrchestrator {

    private final QueryEmbedder queryEmbedder;
    private final EvidenceRetriever evidenceRetriever;
    private final ContextReranker contextReranker;
    private final AnswerGenerator answerGenerator;

    public RagOrchestrator(
            QueryEmbedder queryEmbedder,
            EvidenceRetriever evidenceRetriever,
            ContextReranker contextReranker,
            AnswerGenerator answerGenerator) {
        this.queryEmbedder = queryEmbedder;
        this.evidenceRetriever = evidenceRetriever;
        this.contextReranker = contextReranker;
        this.answerGenerator = answerGenerator;
    }

    public String answer(String question) {
        RequestDeadline deadline = RequestDeadline.after(Duration.ofSeconds(12));

        var queryVector = this.queryEmbedder.embed(
                question, deadline.cap(Duration.ofSeconds(2)));

        var documents = this.evidenceRetriever.retrieve(
                queryVector, deadline.cap(Duration.ofSeconds(2)));

        var context = this.contextReranker.rerank(
                question, documents, deadline.cap(Duration.ofSeconds(2)));

        Duration generationBudget = deadline.cap(Duration.ofSeconds(7));
        return this.answerGenerator.generate(question, context, generationBudget);
    }
}
```

`QueryEmbedder`, `EvidenceRetriever`, `ContextReranker`, and `AnswerGenerator` represent application adapters. Each implementation must actually apply the passed timeout to its HTTP client, vector database, or model provider. Merely passing a `Duration` down method calls without configuring I/O-layer timeouts creates no real bound.

Before every optional step, check `deadline.remaining()`. For example, if query rewrite takes 1.5 seconds and only 500 ms remain on the deadline, skip rewrite if policy allows and fall back to the original query; never launch a step whose timeout exceeds remaining time.

## 5. Timeouts in Model Providers and Spring AI

Spring AI provides a unified API for chat and embeddings, but timeout and retry configuration depends on the underlying model integration and SDK. Never assume one property works identically across all providers.

For example, for the OpenAI integration in Spring AI 2.1.0, the documentation lists:

| Property | Meaning | Documented default |
| --- | --- | ---: |
| `spring.ai.openai.timeout` | Request timeout of the OpenAI client | 60 seconds |
| `spring.ai.openai.max-retries` | Retry count of the OpenAI SDK | 3 |

A RAG API with a 12-second deadline should not let provider requests hang for 60 seconds. Configure a lower timeout suited to your SLA:

```yaml
spring:
  ai:
    openai:
      timeout: 5s
      max-retries: 1
```

Five seconds and 1 retry are examples only. Here `timeout` bounds a single OpenAI client request; it does not automatically cap the entire RAG request or cumulative time across retries. Measure real latency and leave room for embedding, retrieval, context assembly, and response handling. Provider SDK settings may also have model-specific overrides, so inspect properties for your exact model starter.

Spring AI also provides the `spring.ai.retry` property group for integrations using Spring AI's retry support. The retry documentation distinguishes integrations using `RetryTemplate` from those relying on native SDK retries, such as the OpenAI Java SDK, Anthropic SDK, or AWS SDK. The `spring.ai.retry.*` properties do not automatically control every provider. For the Google SDK, exception translation can also prevent `RetryTemplate` from recognizing transient errors. Always consult the documentation for your exact provider and version before configuring retries. [Spring AI OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html) · [Spring AI Retry](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/resilience/retry.html)

## 6. Timeouts in HTTP Clients and Vector Stores

Model provider timeouts do not govern vector databases or internal services. Every adapter needs transport-level timeouts:

- **Connect timeout**: avoids holding requests when an endpoint is unreachable.
- **Response/read timeout**: caps how long to wait for a response or next bytes.
- **Connection-pool acquisition timeout**: caps wait time to borrow a connection from the pool.
- **Database statement/query timeout**: caps vector or metadata queries.
- **Request timeout**: caps total HTTP call duration as supported by the client.

Spring Framework supports `RestClient` for synchronous calls and `WebClient` for reactive/non-blocking flows. Actual timeouts are enforced by the underlying HTTP client/request factory; with `WebClient`, configure connector and response timeouts explicitly. An adapter's `blockTimeout` only limits how long blocking waits, not network-layer timeouts. [Spring Framework REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html)

Do not place timeouts only at the controller or API gateway. When a gateway returns 504 while embedding or chat calls keep running, the system continues burning connections, threads, and tokens. Verify cancellation propagation and client timeouts across every dependency.

## 7. Classifying Errors Before Retrying

Retries help only when an error is likely to clear after a brief wait. Retrying invalid requests, permission denials, or bad configurations simply repeats the same failure and inflates latency.

| Error group | Examples | Recommended behavior |
| --- | --- | --- |
| Transient network error | Connection reset, brief connection refused, DNS/network glitch | Limited retries if operation is safe and deadline remains |
| Transient timeout | Read timeout, unresponsive provider | May retry once if budget permits; check whether request may already have run |
| Rate limit | HTTP 429 or quota throttling | Honor `Retry-After`; retry when budget and quota policy allow |
| Provider/service unavailable | HTTP 500, 502, 503, 504 | Retry with backoff and caps |
| Client/request error | HTTP 400, bad schema, input over limit | Do not retry; fix request |
| Authentication/authorization | HTTP 401, 403, expired credentials, missing permissions | Do not retry blindly; fix credentials/policy |
| Missing resource | HTTP 404 or invalid ID | Normally do not retry |
| Business/domain error | Unauthorized tenant, deleted document, invalid state | Do not retry |
| Deadline exceeded | Request budget exhausted | Stop; do not start another attempt |
| User cancellation | Client disconnect or cancellation signal | Cancel cancellable work; do not retry |

Classify status codes based on the provider contract. Some providers return 4xx codes for rate limits or quotas; never enable retries blindly for all 4xx errors. Spring AI retry support defines `TransientAiException` and `NonTransientAiException` on integrations using `ResponseErrorHandler`; `ResourceAccessException` can also represent I/O errors such as connection or read timeouts. Native provider SDKs define their own exception types and retry policies.

## 8. Exponential Backoff, Jitter, and Retry-After

Never retry immediately in tight loops after failure. If many instances hit 503 and retry at the exact same instant, they send a fresh wave of load into a recovering service. Exponential backoff increases wait intervals with attempt count; jitter adds random dispersion to spread requests apart.

An illustrative formula:

\[
delay_n = min(maxDelay, baseDelay \times 2^{n-1}) + jitter
\]

Where `n` is the retry number after the initial attempt. Keep jitter bounded—for example, between 0 and a fraction of the computed backoff. Never let delay exceed `maxDelay` or the remaining request time.

For HTTP 429 or 503, if the server sends `Retry-After`, honor the server-requested delay within application policy bounds. The header may contain delay seconds or an HTTP date. If the requested wait exceeds remaining deadline, fail or fall back instead of ignoring the header and retrying early.

Example retry schedule with base 200 ms, multiplier 2, and max 1,600 ms before jitter:

| Attempt | Wait after failure |
| ---: | ---: |
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |

Backoff is not an excuse for unbounded retries. Total time across every attempt plus all wait intervals must fit inside the deadline.

## 9. Spring AI Retry Configuration and Provider Scope

For integrations using Spring AI retry support, the `spring.ai.retry` properties control attempt counts and backoff:

```yaml
spring:
  ai:
    retry:
      max-attempts: 3
      backoff:
        initial-interval: 200ms
        multiplier: 2
        max-interval: 1s
      on-client-errors: false
```

This snippet applies only to integrations actually wired to Spring AI `RetryTemplate`; do not treat it as universal across all SDKs. Even the meaning of `max-attempts` must be verified against the implementation contract: some retry APIs count the initial attempt, while Spring AI documentation describes `max-attempts` as retries after the initial attempt in the corresponding template. Confirm actual maximum calls via integration tests or logs.

For OpenAI integrations, configure the provider SDK via `spring.ai.openai.timeout` and `spring.ai.openai.max-retries` as shown earlier. Never layer an orchestrator retry on top without accounting for SDK retries; if the SDK retries three times, two outer retries can multiply total provider calls significantly.

## 10. Retry Only the Failed Stage, Not the Entire RAG Pipeline

Suppose query embedding and retrieval succeeded, and then the chat model returns 503. Retrying the whole `answer()` method from scratch re-computes embeddings, re-queries the vector store, and re-runs reranking even though those intermediate results are still valid. That wastes both latency and cost.

Wrap retries tightly around the failing call:

| Stage | Retryable? | Conditions |
| --- | --- | --- |
| Query embedding | Yes | Transient network/429/5xx error; identical query and model config |
| Vector similarity search | Yes | Read query, identical filters and index snapshot |
| Metadata lookup | Yes | Read-only and consistent with target revision |
| Reranker inference | Yes | Safe model call, deadline remaining |
| Chat completion | Limited | Stream has not started emitting; account for potential billing if request reached provider |
| Read-only tool call | Limited | Tool is idempotent and permissions remain valid |
| Write/delete/send tool call | Never blindly | Requires idempotency key, operation state, and pre-retry status check |
| Promote revision or publish | Never blindly | Use state machine, compare-and-set, and idempotency |

Never retry `RequestDeadlineExceededException`, validation errors, authorization errors, or cancellations. If an earlier stage succeeded and a downstream stage fails, keep valid intermediate results within request scope where safe rather than restarting earlier stages.

## 11. A Deadline-Aware Retry Executor

The following example illustrates a synchronous application-level retry helper. `FailureClassifier` and `BackoffPolicy` are application-defined abstractions that map provider exceptions to transient/permanent categories and compute delays. Separating them avoids coupling to a single model SDK exception hierarchy.

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public class DeadlineAwareRetryExecutor {

    private final int maxAttempts; // includes the initial attempt
    private final Duration maxAttemptTimeout;
    private final Duration minimumAttemptBudget;
    private final FailureClassifier failureClassifier;
    private final BackoffPolicy backoffPolicy;

    public DeadlineAwareRetryExecutor(
            int maxAttempts,
            Duration maxAttemptTimeout,
            Duration minimumAttemptBudget,
            FailureClassifier failureClassifier,
            BackoffPolicy backoffPolicy) {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must include at least the initial attempt");
        }
        this.maxAttempts = maxAttempts;
        this.maxAttemptTimeout = maxAttemptTimeout;
        this.minimumAttemptBudget = minimumAttemptBudget;
        this.failureClassifier = failureClassifier;
        this.backoffPolicy = backoffPolicy;
    }

    public <T> T execute(
            RequestDeadline deadline,
            TimedOperation<T> operation) {

        for (int attempt = 1; attempt <= this.maxAttempts; attempt++) {
            Duration attemptTimeout = deadline.cap(this.maxAttemptTimeout);
            try {
                T result = operation.call(attemptTimeout);
                deadline.remaining(); // reject a late result if the operation ignored its timeout
                return result;
            }
            catch (Exception failure) {
                if (failure instanceof InterruptedException) {
                    Thread.currentThread().interrupt();
                    throw new StageCallFailedException("Attempt interrupted", failure);
                }
                if (failure instanceof RequestDeadlineExceededException
                        || attempt == this.maxAttempts
                        || !this.failureClassifier.isTransient(failure)) {
                    throw new StageCallFailedException("Stage call failed", failure);
                }

                Duration delay = this.backoffPolicy.delayAfter(attempt, failure);
                if (!deadline.canWait(delay, this.minimumAttemptBudget)) {
                    throw new StageCallFailedException(
                            "Insufficient deadline budget for another attempt", failure);
                }

                try {
                    TimeUnit.NANOSECONDS.sleep(delay.toNanos());
                }
                catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new StageCallFailedException(
                            "Retry interrupted", interrupted);
                }
            }
        }

        throw new IllegalStateException("Unreachable retry state");
    }
}
```

Application contracts can be declared as:

```java
import java.time.Duration;

@FunctionalInterface
interface TimedOperation<T> {
    T call(Duration timeout) throws Exception;
}

interface FailureClassifier {
    boolean isTransient(Throwable failure);
}

interface BackoffPolicy {
    Duration delayAfter(int failedAttempt, Throwable failure);
}
```

`maxAttempts = 3` in this executor means at most three calls total, including the initial call. Every `TimedOperation` must enforce `timeout` at the HTTP client, database driver, or model client; the executor cannot abort an I/O call whose implementation ignores the parameter. In reactive pipelines, use publisher and transport timeouts/cancellations instead of `Thread.sleep`.

`RequestDeadlineExceededException` and `StageCallFailedException` in the snippet are custom application exceptions; minimal definitions look like:

```java
final class RequestDeadlineExceededException extends RuntimeException {
    RequestDeadlineExceededException() {
        super("The request deadline has expired");
    }
}

final class StageCallFailedException extends RuntimeException {
    StageCallFailedException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

## 12. Avoiding Cross-Layer Retry Amplification

Nested retries multiply total calls across layers. If an API gateway retries twice, an orchestrator retries 3 times, and a provider SDK retries 3 times, a single operation can trigger up to 18 provider calls in the worst case (depending on how each layer counts attempts).

```mermaid
flowchart TD
    A[API request] --> B[Orchestrator: 2 attempts]
    B --> C[Spring AI / provider SDK: 3 attempts]
    C --> D[Model provider]
    D -->|429 / 503| C
    C -->|still failing| B
    B -->|still failing| A
```

To prevent amplification:

- Designate one retry owner per dependency.
- When an SDK handles retries, outer layers should only handle final failures after SDK attempts exhaust rather than retrying multiple times again.
- Enforce per-request or per-dependency retry budgets, such as at most 2 model retries and 1 vector store retry.
- Do not retry whole RAG requests at the gateway if internal services already retry dependencies.
- Use circuit breakers to stop new requests from piling onto a failing dependency.
- Use bulkheads and concurrency caps to limit requests waiting on a provider.
- Never retry when remaining deadline is too short for another attempt to succeed.

## 13. Combining Circuit Breakers, Bulkheads, and Rate Limits with Retries

Retries handle brief glitches; circuit breakers protect against sustained outages; bulkheads isolate concurrent resource usage; rate limiters enforce quotas. They solve different failure modes.

| Mechanism | Goal | When triggered |
| --- | --- | --- |
| Timeout/deadline | Prevent unbounded waiting | An attempt or overall request exceeds time budget |
| Retry | Ride out transient glitches | Error classified as retryable and budget remains |
| Circuit breaker | Stop calling a failing dependency | Error rate or slow-call rate crosses threshold |
| Bulkhead | Isolate resources | Concurrent calls or thread/connection pools hit limits |
| Rate limiter | Respect quotas | Request rate exceeds allowed pace |
| Fallback | Return controlled degraded output | Dependency cannot recover within deadline |

RAG fallbacks might include returning un-reranked retrieval results, serving a still-valid cached answer, or informing the user that generation is temporarily unavailable. Never serve expired caches or bypass ACLs just to produce a response. If no safe fallback exists, return a clear error.

## 14. Retry Handling per RAG Component

### Query Embedding

Query embedding is generally a side-effect-free read/compute operation. You can retry network glitches or 429/5xx errors a small number of times. Keep query text, embedding model, task type, and dimensions identical across attempts. If a provider times out after processing the request, a retry may incur additional charges; track request IDs and usage when provided.

### Vector Retrieval

Similarity search is a read operation and is typically safe to retry. Keep `topK`, tenant/ACL filters, index generation, and snapshot revision fixed. Never relax filters or expand `topK` arbitrarily on retries. If the vector store is overloaded, circuit breakers and bulkheads help more than aggressive retries.

### Reranking

Reranker inference can be retried under the model provider's policy. However, if the deadline is nearly exhausted, you can skip reranking and fall back to initial retrieval order when quality permits. Tag fallbacks in telemetry so reranked and un-reranked results stay distinguishable.

### Chat Completion

Chat requests can time out after the provider already received and processed the prompt. Retrying can generate extra inference work and cost. Retry only clearly transient errors, cap attempts, and consider provider request-ID/idempotency support. Never retry automatically once partial streamed content has been sent to the client.

### Tool-Calling Loop

Each tool call gets its own timeout, while the entire loop shares the request deadline. Cap model-tool iterations, per-callback timeouts, and tool output sizes. Never retry the entire `ChatClient` loop after a side-effecting tool has already run; handle errors inside the callback and require idempotency keys for repeatable actions.

### Ingestion and Indexing

Run ingestion asynchronously per job or batch. Retry per document or batch with saved checkpoints and idempotency keys. For vector stores, verify adapter `add`/`upsert` semantics before retrying; never assume repeating `add` with the same ID replaces cleanly. Track partially succeeded batches and reconcile to avoid duplicates or missing chunks.

## 15. Streaming: First-Token Timeout, Idle Timeout, and Total Deadline

Streaming introduces multiple time boundaries on a single request:

- **Time to first token (TTFT)**: elapsed time from sending the prompt until the first token arrives.
- **Inter-token idle timeout**: maximum gap allowed without a new token.
- **Total stream deadline**: overall limit from request start until stream completion.

A stream may emit its first token quickly and then stall, or trickle tokens steadily past the SLA. Enforce all three bounds. Per-HTTP-response timeouts do not automatically equal a total stream deadline.

Before any bytes reach the client, retrying a transient failure may be considered. Once the first token has been sent, transparent retries duplicate text or contradict already displayed output. At that point, terminate the stream with a structured error or ask the client to initiate a fresh request with a new correlation ID. Never splice text from two independent generations into one stream.

If the client disconnects, cancel cancellable stages, close the stream, and do not retry. Verify whether your SDK and HTTP connector propagate cancellation down to the provider; closing a subscription does not always abort an already running blocking call.

## 16. Timeouts and Retries for Side-Effecting Tools

A tool can time out after the target system completed the action but the response was lost. For instance, a `createTicket` tool sends a POST successfully, then hits a read timeout. Retrying immediately creates a duplicate ticket.

For write, send, publish, or permission-granting operations:

1. Generate an operation ID or idempotency key from the business request.
2. Send that key to the target system if supported by the API.
3. Persist state: `PENDING`, `SUCCEEDED`, `FAILED`, or `UNKNOWN`.
4. After an ambiguous timeout, query status by operation ID before retrying.
5. Re-execute only when the target confirms the action never occurred or the endpoint guarantees idempotency.
6. Emit audit logs to detect duplicates and support reconciliation.

Never assume HTTP POST is always non-idempotent or always idempotent; read the endpoint contract. Read-only tools are usually straightforward to retry. For side-effecting tools, idempotency and operation state tracking matter far more than extra retry counts.

## 17. Deadlines Across Service-to-Service Calls and Queues

In multi-service architectures, deadlines must cross service boundaries:

```text
API Gateway
  -> RAG API
      -> Embedding Service
      -> Vector Database
      -> Reranker Service
      -> Chat Provider
      -> Tool Service
```

Each service receives the remaining budget, enforces an internal limit less than or equal to that budget, and forwards the remaining budget downstream. If a service receives a request with 300 ms left when its internal policy requires at least 500 ms to run, it can fail fast instead of queueing doomed work.

For message queues:

- Track and bound queue wait time separately.
- Start job deadlines from enqueue time or worker pickup consistently with published SLAs.
- Retry messages with attempt count, next-attempt timestamp, and backoff.
- After max retries, route to a Dead Letter Queue (DLQ) for investigation.
- Use idempotency keys per job/document/revision so redeliveries never duplicate data.
- Expired jobs must not call models or update indexes; mark them expired and handle per policy.

Never use an HTTP request timeout as the deadline for a long ingestion job. Returning a job ID and exposing progress status is the right pattern.

## 18. Observing Deadlines and Retries

Do not record only a single total metric like `rag_request_duration`. Measure stage durations and retries to pinpoint where latency is consumed.

Suggested metrics:

| Metric | Meaning |
| --- | --- |
| `rag.request.duration` | Total time from receiving to completing a request |
| `rag.request.deadline.remaining` | Remaining budget at each stage |
| `rag.stage.duration` | Embedding/retrieval/rerank/generation/tool duration |
| `rag.stage.timeout` | Stage timeouts by dependency |
| `rag.retry.attempts` | Attempt counts by dependency and operation |
| `rag.retry.delay` | Actual backoff sleep time |
| `rag.retry.exhausted` | Operations exhausting retry budget |
| `rag.request.deadline.exceeded` | Requests exceeding end-to-end deadline |
| `rag.request.cancelled` | Requests cancelled by client or upstream |
| `rag.provider.rate_limited` | Rate-limit responses received |
| `rag.provider.circuit_open` | Calls rejected by open circuit breakers |
| `rag.stream.ttft` | Time to first token |
| `rag.stream.idle_timeout` | Streams terminated by idle timeout |

In traces, emit spans per stage and per attempt, tagging `attempt`, `dependency`, `timeout_ms`, `remaining_budget_ms`, `retry_reason`, and `outcome`. Never put prompts, full documents, API keys, or personal data into metric labels. Keep high-cardinality values like raw queries, document IDs, or request IDs out of metrics; keep them in access-controlled traces and logs.

Spring AI emits observations for model and vector store operations per its instrumentation support; combine those with application Micrometer/Observation spans to track stage orchestration, timeouts, and retries. Do not assume a single Spring AI metric captures the entire RAG deadline automatically.

## 19. Testing Deadlines and Retries

Tests should verify outputs, exact call counts, and elapsed time. Use mock providers, WireMock, or Testcontainers with simulated faults to reproduce 429s, 503s, timeouts, and slow responses.

| Test case | Fault injection | Expected outcome |
| --- | --- | --- |
| Fast successful request | All stages respond within budget | Response completes with zero retries |
| Single embedding 503 | First fails, second succeeds | Retries expected count without rerunning earlier stages |
| Embedding 400 | Invalid request | No retries |
| Provider returns 429 + `Retry-After` | Server asks to wait | Honors delay if budget allows; otherwise fails/falls back |
| Chat read timeout | Provider responds too slowly | Retries per policy and budget without exceeding deadline |
| Slow vector search | Stage exceeds cap | Cancels/times out search without continuing to rerank |
| Multiple slow stages | Each under local timeout, sum exceeds | End-to-end deadline halts the request |
| Backoff exceeds remaining budget | Retry delay + minimum attempt exceeds remaining time | Does not sleep or start another attempt |
| Retry amplification | Both SDK and orchestrator configure retries | Test verifies max total provider calls obey policy |
| Circuit open | Dependency fails continuously | Fails fast or falls back without retrying |
| Client cancellation | Client disconnects | No retries; cancels cancellable work |
| Stream fails after first token | Provider stream drops mid-response | Does not splice a second generation into the old stream |
| Side-effecting tool POST timeout after commit | Target committed, response lost | Checks operation state / idempotency key; no duplicate record |
| Partial ingestion batch failure | Worker crashes after one batch | Resumes/reconciles from checkpoint without duplicate chunks |
| Expired queue job | Worker picks up job past deadline | Skips model calls and indexing; marks expired / moves to DLQ |

### Testing Total Elapsed Time

For example, give a request a 2-second deadline where embedding takes 700 ms, retrieval takes 700 ms, and the chat model would take 1 second. No individual stage hits its own timeout, yet their sum exceeds 2 seconds. Tests must assert that the end-to-end deadline blocks generation or aborts the request before overflowing the budget, rather than only asserting per-stage timeouts.

### Testing Call Counts

Count actual provider invocations on the mock server. When configuring `maxAttempts = 3` at one layer, assert total calls including the first attempt equal 3. When an SDK has built-in retries, end-to-end tests must count actual HTTP requests to catch accidental stacked retries.

## 20. Failure Modes and Remedies

| Symptom | Cause | Remedy |
| --- | --- | --- |
| API returns 504 yet model keeps running | Gateway timeout does not abort provider call | Configure SDK/transport timeouts and propagate cancellation/deadlines |
| Total request exceeds SLA despite no stage timeouts | Independent timeouts stack up | Share an end-to-end deadline and per-stage budgets |
| Continuous retries on bad requests | Retrying all exceptions or all 4xx | Classify transient vs. permanent errors and retry only allowed errors |
| 429s keep escalating | Immediate retries ignoring `Retry-After` | Honor header, apply backoff + jitter, and rate-limit |
| Model costs surge when provider slows | Retries stacked across layers | Pick one retry owner, cap retry budgets, and count HTTP calls |
| Chat model triggers full RAG rerun | Retrying entire orchestrator | Retry only the failing stage |
| Data-writing tool runs twice | Timeout after side effect committed | Use idempotency keys and check operation state |
| Stream emits duplicated text | Retried after first token went out | Retry only before first token; terminate cleanly afterward |
| Thread pool exhaustion | Blocking calls lack timeouts or release | Enforce transport timeouts, bulkheads, and bounded executors |
| Ingestion jobs stuck in queue | Missing queue deadlines or max retries | Enforce job expiry, attempt budgets, and DLQs |
| Attempt starts after deadline expired | Backoff ignores remaining budget | Check `canWait` before sleeping and cap attempt timeout by deadline |

## 21. Recommended Implementation Workflow

1. Measure p50/p95/p99 latency per stage under realistic data and load.
2. Define end-to-end SLAs for Q&A APIs and separate deadlines for ingestion jobs.
3. Initialize deadlines at ingress using a monotonic clock and propagate remaining budget across stages.
4. Configure connect/read/request timeouts on HTTP clients, database drivers, and model SDKs.
5. Classify transient vs. permanent failures per provider contract; never retry validation, authorization, or cancellations.
6. Assign a single retry owner per dependency; set max attempts, exponential backoff, jitter, `Retry-After` handling, and retry budgets.
7. Before every retry, verify remaining deadline and minimum budget for the next attempt.
8. Retry only the failing stage; avoid re-running the whole RAG pipeline unnecessarily.
9. Enforce idempotency for side-effecting tools and ingestion mutations; never retry writes blindly.
10. Combine circuit breakers, bulkheads, rate limiters, and safe fallbacks.
11. For streaming, enforce TTFT, idle timeout, and total deadline; never retry after emitting content.
12. Record stage/attempt traces and metrics; test with fault injection, call-count assertions, and overall deadlines.

End-to-end deadlines paired with conditional retries keep RAG responsive when dependencies slow down or fail transiently. Deadlines stop stage latencies from piling up unboundedly; backed-off retries ride out brief glitches without amplifying load; idempotency protects side-effecting operations. When designed together, these three controls let the system stop on time, retry only the right failures, and keep costs within expected bounds.

## References

- [Spring AI 2.1.0 — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): `spring.ai.openai.timeout`, `spring.ai.openai.max-retries`, and provider settings.
- [Spring AI — Retry](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/resilience/retry.html): differences between Spring AI `RetryTemplate` and native provider SDK retries; transient/non-transient exceptions and backoff.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, `WebClient`, HTTP client adapters, and underlying client timeouts.
- [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry): max attempts, exception/result predicates, ignored exceptions, and interval/backoff policies.
- [Resilience4j — TimeLimiter](https://resilience4j.readme.io/docs/timeout): execution time limits for `Future`/`CompletionStage`; must be paired with transport timeouts to genuinely abort I/O.
