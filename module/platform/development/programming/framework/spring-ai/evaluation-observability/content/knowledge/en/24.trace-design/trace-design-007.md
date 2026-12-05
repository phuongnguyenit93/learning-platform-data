# Analyzing Retries, Waits, and Execution Branches

A Spring AI request may look like a single operation at the API boundary, yet inside it performs multiple model calls, HTTP retries, backoffs, connection pool waits, queue waits, fan-outs to multiple retrievers or tools, and joins results before answering. If the trace only contains a single multi-second outer span, we know the request was slow without knowing **where time went, which attempt failed, which branch dictated final latency, or whether an operation ran repeatedly unexpectedly**.

This lesson belongs to the **Trace Design** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module. The module teaches evaluating Spring AI application quality via datasets, relevance, fact checking, and RAG/tool-calling tests, while tracking metrics, traces, cost, and latency across prompt, model, and pipeline versions. Accordingly, instrumenting retries, waits, and execution branches must explain both operational reliability and shifts in quality or cost.

After this lesson, you will be able to:

- Distinguish logical operations, attempts, retry backoff, and dependency wait time.
- Design span trees for retries, queue waits, fan-out/fan-in, and tool loops.
- Compute wall-clock and critical-path latency while avoiding double-counting parallel branches.
- Set sensible timeouts/deadlines, retry budgets, exponential backoff, and jitter.
- Identify retry amplification across SDKs, HTTP clients, services, and job runners.
- Track cancellations, fallbacks, idempotency, and final outcomes.
- Use Micrometer Observation/OpenTelemetry to build actionable traces in Spring AI.

## 1. One logical operation can have multiple attempts

A **logical operation** is the business work the system aims to complete, such as "answer question", "retrieve sources for query", or "evaluate a case". An **attempt** is one concrete execution of the operation or a dependency call. One logical operation can span one or more attempts.

For example, the model provider times out on attempt 1, returns HTTP 503 on attempt 2, and succeeds on attempt 3:

```text
app.ai.answer                         [logical operation]
└── app.ai.model.generate             [logical model operation]
    ├── HTTP CLIENT attempt=1         ERROR: timeout
    ├── retry.backoff                 200 ms
    ├── HTTP CLIENT attempt=2         ERROR: HTTP 503
    ├── retry.backoff                 430 ms
    └── HTTP CLIENT attempt=3         success
```

Here:

- `app.ai.answer` measures the entire answer-generation flow.
- `app.ai.model.generate` measures the logical model call including its retry policy.
- HTTP client spans reflect real outbound requests to the provider.
- Backoff is the wait between attempts; it can be an event or a span if long/significant enough.

If HTTP instrumentation already emits spans per request, do not add manual spans duplicating each HTTP attempt identically. The logical operation span can wrap the retry policy and carry total attempt count and final outcome.

### 1.1. Do not collapse everything into one "retry" span

A single span named `retry` running from start to finish hides:

- How many real requests were sent.
- Which attempt timed out vs. returned 429/503.
- Dependency processing time vs. backoff time.
- Whether retries occurred at the SDK layer or application layer.
- Whether the final attempt succeeded or failed.

Keep boundaries for operations, attempts, and waits aligned with investigation needs.

### 1.2. Do not emit spans for trivial loops

Not every internal loop needs a span. If a loop checks a variable in a few microseconds, an attribute/event or counter suffices. Create spans when an operation has meaningful duration, I/O, retries, side effects, or an investigable boundary.

## 2. Timeline model: duration, wait, and attempt

A long operation can contain multiple kinds of elapsed time:

| Component | Meaning | Example |
|---|---|---|
| Queue wait | Waiting for a consumer to pick up a message | 1,200 ms |
| Executor wait | Waiting for a thread/pool slot | 80 ms |
| Connection pool wait | Waiting for a connection | 45 ms |
| Dependency duration | Actual HTTP/DB/model call execution time | 600 ms |
| Backoff | Waiting before the next attempt | 200 ms |
| Serialization/mapping | Preparing requests or parsing responses | 12 ms |
| Join wait | Waiting for slower parallel branches | 350 ms |

An outer span can cover multiple components. To analyze accurately, know which components have dedicated spans, which are pure waits, and which overlap in time with sibling branches.

### 2.1. Wall-clock duration

Wall-clock duration is the real elapsed time from start to end of an operation:

\[
T_{\text{wall}} = t_{\text{end}} - t_{\text{start}}
\]

This is the time the user or caller waits when the operation sits on the response path.

### 2.2. Self-time and child durations

A parent span can contain child spans. Self-time is the portion of parent execution outside intervals attributed to child spans as displayed by the backend. Depending on the tool, self-time may be approximated and does not necessarily equal simple subtraction when children run concurrently or do not cover all parent work.

Never sum all child span durations to derive wall-clock time. When two children run in parallel, their summed durations can exceed the parent's duration.

### 2.3. A timeline with retries

```text
Time (ms)  0       300  500       950  1100
           |--------|----|----------|----|
model op   [-----------------------------]
attempt 1  [------]
backoff           [----]
attempt 2              [---------]
backoff                           [--]
attempt 3                              [---]
```

Suppose:

- Attempt 1 takes 300 ms.
- Backoff 1 takes 200 ms.
- Attempt 2 takes 450 ms.
- Backoff 2 takes 150 ms.
- Attempt 3 takes 150 ms.

The logical operation takes 1,250 ms. Total dependency time is 900 ms; total backoff is 350 ms. Looking only at a 1,250 ms model span hides that 28% of the time was spent waiting to retry.

## 3. Designing spans for retries

### 3.1. Logical operation span and attempt spans

A common layout:

```text
app.ai.model.generate
  attributes:
    retry.max_attempts = 3
    retry.attempt_count = 3
    retry.final_outcome = success
  ├── gen_ai.client.request / HTTP attempt 1   ERROR
  ├── retry.backoff                            event/span
  ├── gen_ai.client.request / HTTP attempt 2   ERROR
  ├── retry.backoff                            event/span
  └── gen_ai.client.request / HTTP attempt 3   OK
```

Exact HTTP/GenAI span names depend on instrumentation; never assume fixed names across all Spring AI versions. If the provider client instruments retries itself, inspect real traces before adding manual attempt spans.

### 3.2. Attributes needed for retries

| Suggested key | Type | Example | Meaning |
|---|---|---|---|
| `app.retry.policy` | string | `model-transient-v2` | Applied policy |
| `app.retry.max_attempts` | integer | `3` | Attempt limit |
| `app.retry.attempt` | integer | `2` | Current attempt |
| `app.retry.reason` | string enum | `timeout` | Categorized reason |
| `app.retry.delay_ms` | integer | `400` | Chosen backoff |
| `app.retry.final_outcome` | string enum | `success` | Final outcome |
| `app.retry.exhausted` | boolean | `false` | Whether budget was exhausted |

Keep attribute values in finite sets whenever possible. Never use exception messages, raw URLs, or request payloads as retry reasons.

### 3.3. Event or span for backoff?

Choose based on length and significance:

- Short 10–30 ms backoffs can be attributes/events on the logical operation.
- Backoffs lasting hundreds of milliseconds or seconds often merit an `app.retry.backoff` span so wait time stands out clearly.
- If a scheduler/queue already emits a wait or delay span, avoid creating a duplicate.
- A `retry_scheduled` event can record next attempt, delay, and reason; a backoff span measures actual elapsed wait if needed.

### 3.4. Error status on attempts vs. logical operations

When an attempt fails yet the logical operation ultimately succeeds:

- The attempt span can be marked ERROR for that failed request.
- The logical operation need not be marked ERROR since retries recovered.
- Attributes `app.retry.attempt_count` and `app.retry.recovered` explain what happened.
- Metrics must still count dependency failures/attempts, not only logical failures.

If all attempts fail, mark the logical operation ERROR with `app.retry.exhausted=true`. Never erase earlier attempt errors just because a later attempt succeeded; that history explains latency and cost.

## 4. Multi-layer retries and retry amplification

A Spring AI application may have retries at:

1. The model provider SDK.
2. The HTTP client/transport.
3. Spring Retry or Resilience4j.
4. Service orchestration.
5. Message broker redelivery.
6. The evaluation runner/scheduler.

If every layer allows multiple attempts, actual requests can greatly exceed expectations.

### 4.1. Example of retry amplification

Suppose:

- Application service tries up to 3 times.
- HTTP client retries up to 2 times per call.
- Provider SDK retries up to 3 times per HTTP request.

In the worst case, provider requests can reach:

\[
3 \times 2 \times 3 = 18
\]

This multiplication illustrates independent retry layers each firing their maximum attempts. Some libraries share retry budgets or skip retrying certain errors, so always measure real request counts via transport/stub/provider metrics.

### 4.2. Designate one owner for retry policy

For each dependency, define clearly:

- Which layer owns the primary retry policy.
- Whether lower layers retry at all.
- Which errors are retryable.
- Total attempts and total deadline.
- How `Retry-After`, backoff, and jitter are computed.
- How attempt counts and final outcomes are recorded.

If the provider SDK already retries transient failures, the application should not wrap another broad retry layer without understanding that behavior. Configure a single retry owner or tightly cap per-layer retries.

### 4.3. Distinguish retries from fallbacks

Retries repeat the same operation after a transient failure. Fallbacks switch to a different strategy:

- Retry vector search after a timeout.
- Fall back from semantic retrieval to keyword retrieval when the semantic backend is unavailable.
- Retry a model call after HTTP 429.
- Fall back to a cached answer or another model per policy.

Traces must distinguish fallbacks explicitly via dedicated spans/events/attributes. Never label a fallback as a retry—their semantics, latency, quality, and cost differ.

## 5. Backoff, jitter, and Retry-After

Retries need delays to avoid hammering an overloaded dependency. A basic exponential backoff formula:

\[
d_n = \min(d_{\max}, d_0 \times 2^{n-1})
\]

where \(d_0\) is the initial delay, \(n\) is the next attempt index, and \(d_{\max}\) is the delay cap.

Example with \(d_0=200\) ms, \(d_{\max}=2{,}000\) ms:

| Next attempt | Delay before jitter |
|---:|---:|
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1,600 ms |
| 6 | 2,000 ms (cap) |

### 5.1. Jitter prevents synchronized retry storms

If thousands of clients fail simultaneously and all retry after exactly 1 second, the system faces another synchronized wave of requests. Jitter adds randomness to spread load.

A full jitter variant:

\[
d_n^{\text{actual}} \sim U(0, d_n)
\]

where \(U(0,d_n)\) is a uniform distribution from 0 to the attempt's delay cap. Other strategies include equal jitter or decorrelated jitter; pick one consistent algorithm and record the policy version.

### 5.2. Retry-After

HTTP 429 or 503 responses may return a `Retry-After` header. When the provider sends a valid value:

- Honor the server hint within deadline and policy limits.
- Never retry earlier than the server requested simply because local backoff is smaller.
- If `Retry-After` exceeds the request deadline, fail fast with timeout/deadline exceeded instead of waiting uselessly.
- Record the delay source such as `server_hint` or `client_backoff`, never the raw response body.

### 5.3. Do not retry every error

Typically only transient failures—timeouts, connection resets, 429s, or certain 5xx codes—are retryable. Do not retry by default on:

- Validation errors from malformed requests.
- Authentication/authorization failures.
- Tool policy denials.
- Valid FAIL verdicts from a judge.
- Business 4xx errors not classified as transient.
- Non-idempotent side-effecting operations without deduplication.

The exact retryable list must match the provider API, transport, and business contract; never use a blanket "retry all exceptions" rule.

### 5.4. Retry budgets and deadlines

Bound retries by all of:

- Maximum attempts.
- Total operation elapsed time.
- Total provider requests.
- Total token/cost budget if calling models.
- Remaining caller/job deadline.

Start a new attempt only if enough time remains for the attempt and response handling. Retries must never silently stretch an operation past the caller's deadline.

## 6. Timeouts, deadlines, and cancellation

Three frequently confused concepts:

- **Timeout:** time limit for one specific operation, wait, or call.
- **Deadline:** absolute point in time by which the entire logical operation must complete.
- **Cancellation:** signal stopping work because the caller no longer needs the result or the deadline expired.

For instance, an HTTP request has a 3-second deadline. The model call has a 2-second timeout, yet the request already spent 1.5 seconds on retrieval and tools. You cannot start a new model attempt with a 2-second timeout when only 1.5 seconds remain.

### 6.1. Propagate the remaining deadline

Each downstream call should receive a timeout less than or equal to the remaining deadline:

\[
T_{\text{remaining}} =
\max(0, T_{\text{deadline}} - T_{\text{now}})
\]

When \(T_{\text{remaining}}=0\), start no new attempts. Over HTTP/gRPC, propagate timeouts/deadlines using mechanisms supported by your transport/framework rather than putting timeouts only in the UI or outer controller.

### 6.2. Spans for timeouts and cancellations

Record clearly why an operation ended:

- `timeout`: dependency failed to respond within limit.
- `deadline_exceeded`: logical operation exhausted overall budget.
- `cancelled_by_caller`: caller closed the request or cancelled the future.
- `cancelled_by_parent`: parent operation was cancelled.
- `shutdown`: service is shutting down and cancelled the task.

These are suggested error/outcome categories. Never log raw cancellation messages if they might contain sensitive info.

A cancelled span must close cleanly and not leave child spans running indefinitely. If a task cannot abort immediately (e.g., blocking JDBC), record when cancellation was requested and when execution truly ended; never assume cancelling a future means the dependency actually stopped.

### 6.3. Never retry past the deadline

Pseudo-flow:

```text
while attempts remain:
  remaining = deadline - now
  if remaining <= 0:
      finish(DEADLINE_EXCEEDED)

  attemptTimeout = min(configuredAttemptTimeout, remaining)
  result = invokeDependency(attemptTimeout)

  if success:
      finish(SUCCESS)

  if error is not retryable:
      finish(ERROR)

  delay = backoff(attempt)
  if delay >= remaining:
      finish(DEADLINE_EXCEEDED)

  wait(delay)
```

Real implementations must add cancellation checks, `Retry-After`, and dependency-specific idempotency policies. This illustrates logic, not complete production code.

## 7. Analyzing wait times

A long trace duration does not automatically mean the dependency itself ran slowly. An operation may spend most of its time **waiting to execute**.

### 7.1. Queue wait

With message-driven evaluation:

```text
TRACE T1: answer request
  app.ai.answer
    └── evaluation.event.publish

QUEUE
  message produced at t0
  consumer starts at t1
  queue wait = t1 - t0

TRACE T2: evaluation worker
  app.ai.evaluation.process
    ├── judge.model.generate
    └── evaluation.result.persist
```

Queue wait is not necessarily a child span duration because producer and consumer can belong to separate traces/lifecycles. Capture timestamps/metrics from the broker or messaging instrumentation:

- Message publish time.
- Consumer start time.
- Normalized queue/partition/consumer group.
- Delivery count.
- Queue/lag/wait duration.

Never use raw message bodies or user IDs as attributes. When the consumer runs in a separate trace, link to the producer span per messaging design while keeping business correlation IDs in the event/result store.

### 7.2. Executor wait and pool saturation

If a task is submitted to an executor yet only starts executing 500 ms later, those 500 ms are executor queueing delay. Spans started **inside the task body** miss this wait.

To measure it:

- Record submit timestamp and task start timestamp.
- Monitor executor metrics: active threads, queue size, completed tasks, rejected tasks.
- Optionally wrap a job span from submission through completion when lifecycle/context fits.
- Emit an event or `queue_wait_ms` attribute on the job span.

Do not blindly enlarge thread pools without finding the bottleneck; extra threads can worsen contention, DB connection pressure, and model provider rate limits.

### 7.3. Connection pool wait

A DB span may measure only query time after acquiring a connection, missing time spent waiting for a pool slot beforehand. Track:

- Connection acquire latency.
- Active/idle/pending connections.
- Pool timeouts/rejections.
- SQL duration separately.

If backend instrumentation lacks a span for acquire wait, use pool metrics or a custom observation at the acquire boundary. Never confuse pool wait with database query duration.

### 7.4. Lock contention and rate limiter wait

Operations can also wait on:

- Semaphores/concurrency limiters.
- Rate limiter tokens.
- Distributed locks.
- Circuit breaker half-open permits.
- Application-level queues.

When wait time impacts latency, record duration/metrics at that boundary. Use clear span/event names like `app.ai.rate_limit.wait` or `app.ai.semaphore.acquire`, never a vague name like `wait`.

## 8. Circuit breakers, bulkheads, and retries

Retries help ride out transient glitches, yet if a dependency is down, retries amplify load. Circuit breakers and bulkheads contain cascading failures.

### 8.1. Circuit breakers

Common circuit breaker states:

- **CLOSED:** permits calls; tracks failure rates.
- **OPEN:** fails fast during reset cooldown without calling the dependency.
- **HALF_OPEN:** lets a few probe calls through to check recovery.

Traces should show:

- Short-circuited operations that skipped calling the real dependency.
- Normalized circuit state and outcome.
- Probe attempts in `HALF_OPEN`.
- Any triggered fallback.

Never emit a fake HTTP client span for a call blocked by a circuit breaker before transport. Emit a `circuit_breaker.rejected` span/event with `dependency.name` instead.

### 8.2. Bulkheads

Bulkheads limit concurrency or isolate resource pools. When a permit is unavailable:

- Record `rejected` or `bulkhead_full`.
- Measure permit wait time if queueing is enabled.
- Never conflate bulkhead rejection with dependency timeouts.
- Monitor active permits, queue depth, and rejection counters.

### 8.3. A circuit breaker is not a retry

Retries re-attempt operations; circuit breakers decide whether calls are allowed through. When a circuit is `OPEN`, hammering retries is pointless. Only retry when breaker policy permits and the dependency can recover.

### 8.4. Trace model for resilience

```text
app.ai.tool.execute
  ├── bulkhead.acquire
  ├── circuit_breaker.check
  ├── HTTP CLIENT attempt=1  ERROR: 503
  ├── retry.backoff
  ├── circuit_breaker.check
  └── fallback.cache.read    SUCCESS
```

This is illustrative; implementations may wrap the circuit breaker around the entire logical operation or per attempt. Your span hierarchy must match the actual decorator/aspect ordering.

## 9. Fan-out and fan-in: multiple execution branches in one operation

Hybrid RAG commonly runs semantic search and keyword search in parallel. Tool orchestration can also invoke multiple independent tools and combine results. This is **fan-out/fan-in**:

- Fan-out: one parent operation launches multiple branches.
- Fan-in: parent awaits or merges results across branches.

### 9.1. Span tree for two parallel retrievers

```text
app.rag.hybrid.retrieve
  ├── app.rag.semantic.search
  │     └── DB/HTTP client
  └── app.rag.keyword.search
        └── DB/HTTP client
```

Both child spans share the same parent and can overlap in time. When the parent waits for both, parent latency is governed by the slowest branch plus pre/post fan-out overhead.

### 9.2. Wall-clock and critical path

Suppose:

- Semantic search takes 420 ms.
- Keyword search takes 260 ms.
- Both branches start nearly simultaneously.
- Merge takes 40 ms.

Approximate retrieval latency:

\[
T_{\text{retrieve}} \approx
\max(420,260)+40 = 460\text{ ms}
\]

Not \(420+260+40=720\) ms, because both branches run concurrently. With 80 ms setup before fan-out and 30 ms post-merge overhead, total wall-clock time is roughly 570 ms. Inspect actual timelines instead of summing all child durations.

### 9.3. One slow branch can dominate the entire operation

If semantic search takes 420 ms and keyword search takes 1,800 ms, a parent waiting for both takes roughly 1,840 ms or longer. Examine:

- Do we truly need to wait for both?
- Can we use an early-result/first-success strategy?
- Does the slow branch have its own timeout?
- When one branch fails, can we fall back to the remaining branch?
- Is merge blocked on a hung future due to missing cancellation?

If business logic requires both sources, define explicit timeout/cancellation policies—never silently drop a branch while claiming full evidence.

### 9.4. Multi-tool fan-out

An agent may call an inventory tool and a policy tool in parallel:

```text
app.ai.answer
  └── app.ai.tool.dispatch
        ├── app.ai.tool.execute inventory.lookup
        └── app.ai.tool.execute policy.lookup
  └── app.ai.model.generate
```

When the model requests two tools in one turn and the app runs them concurrently, the two execution spans are siblings. The subsequent model turn starts only after results are gathered, per protocol/orchestration rules.

## 10. Timeouts and partial results in parallel branches

Fan-out typically needs one of three policies:

1. **All required:** wait for every branch; any failure fails the operation or triggers an explicit fallback.
2. **First successful/quorum:** complete once one or enough branches succeed; cancel unneeded branches.
3. **Best effort:** wait until deadline, use completed branches, and clearly record missing sources.

### 10.1. Recording partial results accurately

A response may be built from one of two retrievers because the other timed out. The trace must show:

```text
app.rag.hybrid.retrieve
  attributes:
    app.rag.branch.expected = 2
    app.rag.branch.completed = 1
    app.rag.partial_result = true
  ├── semantic.search   SUCCESS
  └── keyword.search    TIMEOUT / CANCELLED
```

`partial_result=true` is an operational outcome, not automatically a retrieval quality FAIL. Evaluation must inspect the actual sources used and grade relevance/groundedness by the rubric.

### 10.2. Propagate cancellation down to branches

Once the parent reaches quorum or deadline:

- Cancel remaining futures/Reactive subscriptions if the operation allows.
- Propagate cancellation to HTTP clients/drivers if supported.
- Close child spans with accurate outcomes.
- Measure elapsed time from cancellation request to actual task termination.
- Never mark a cancelled child as succeeded.

Cancelling a future at the caller does not guarantee the underlying socket/DB query stopped. If the dependency keeps running, traces and metrics should expose it so resource leaks are caught.

### 10.3. Branch identifiers

If individual branches must be identified, use bounded-value attributes:

| Key | Example |
|---|---|
| `app.ai.branch.name` | `semantic` / `keyword` |
| `app.ai.branch.strategy` | `hybrid` |
| `app.ai.branch.required` | `true` |
| `app.ai.branch.outcome` | `success` / `timeout` / `cancelled` |

Never embed queries, document IDs, or customer IDs in span names. For per-source provenance, store source IDs in result artifacts per policy.

## 11. Parallel execution, executors, and Reactor

A branch running on another thread can remain a child span of its parent if context is captured/propagated properly and the work belongs to the same logical operation.

### 11.1. Executor context propagation

In Spring Framework 6.1+, configure executors with `ContextPropagatingTaskDecorator`:

```java
import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class AiExecutorConfiguration {
    @Bean("ragExecutor")
    Executor ragExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(12);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("rag-");
        executor.setTaskDecorator(
                new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

The task decorator captures/restores supported contexts across submission and execution. Configure context propagation compatible with your Micrometer/Tracing bridge; this class neither instruments every operation automatically nor decides retry/branch policies. On older Spring Framework versions, pick a version-compatible mechanism.

### 11.2. Running two branches and joining results

Illustrative `CompletableFuture` example:

```java
CompletableFuture<List<Document>> semanticFuture =
        CompletableFuture.supplyAsync(
                () -> semanticRetriever.search(query),
                ragExecutor);

CompletableFuture<List<Document>> keywordFuture =
        CompletableFuture.supplyAsync(
                () -> keywordRetriever.search(query),
                ragExecutor);

CompletableFuture<List<Document>> mergedFuture =
        semanticFuture.thenCombine(
                keywordFuture,
                this::mergeAndDeduplicate);

List<Document> documents = mergedFuture.join();
```

This illustrates orchestration; retrievers should instrument internal operations or rely on existing framework instrumentation. Do not add extra spans wrapping each future if observations already exist at the retriever/service layer.

### 11.3. Reactor context

In Reactor pipelines, threads switch across scheduler operators. Never rely on plain `ThreadLocal` to hold trace context. Use Micrometer Context Propagation/Reactor integration matching your Spring Boot version, and verify:

- Spans before and after `publishOn`/`subscribeOn` share the proper parent.
- Context restores when signals run on different threads.
- Cancellation signals terminate child spans.
- Retry operators emit attempt spans or events per policy.
- No active spans remain leaked open after `onError`/`cancel`.

### 11.4. Avoid uncontrolled use of the common pool

`ForkJoinPool.commonPool()` is shared across unrelated workloads. When model/RAG tasks block on network I/O, the common pool can suffer starvation. Use bounded executors with explicit queue capacities, rejection policies, and metrics; monitor queue wait and active threads.

## 12. Java example: instrumenting logical calls, attempts, and backoff

The example below demonstrates an application-level retry owner using Micrometer Observation. It does not replace provider SDK retry mechanisms; disable or cap retries at other layers first to prevent amplification.

### 12.1. Retry executor with dedicated observations

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.time.Duration;
import java.util.concurrent.Callable;

final class ObservedRetryExecutor {
    private final ObservationRegistry observations;

    ObservedRetryExecutor(ObservationRegistry observations) {
        this.observations = observations;
    }

    <T> T execute(
            String dependency,
            int maxAttempts,
            Callable<T> operation) {

        if (maxAttempts < 1) {
            throw new IllegalArgumentException(
                    "maxAttempts must be at least 1");
        }

        Observation logical = Observation.createNotStarted(
                        "app.dependency.call", observations)
                .lowCardinalityKeyValue(
                        "app.dependency.name", dependency)
                .lowCardinalityKeyValue(
                        "app.retry.max_attempts",
                        Integer.toString(maxAttempts));

        return logical.observe(() -> {
            for (int attempt = 1; attempt <= maxAttempts; attempt++) {
                try {
                    return Observation.createNotStarted(
                                    "app.dependency.attempt", observations)
                            .lowCardinalityKeyValue(
                                    "app.dependency.name", dependency)
                            .lowCardinalityKeyValue(
                                    "app.retry.attempt",
                                    Integer.toString(attempt))
                            .observe(() -> invoke(operation));
                } catch (AttemptFailure failure) {
                    if (!isRetryable(failure.getCause())
                            || attempt == maxAttempts) {
                        throw failure;
                    }

                    Duration delay = backoff(attempt);
                    Observation.createNotStarted(
                                    "app.retry.backoff", observations)
                            .lowCardinalityKeyValue(
                                    "app.retry.reason",
                                    classify(failure.getCause()))
                            .observe(() -> sleep(delay));
                }
            }
            throw new IllegalStateException("Unreachable retry state");
        });
    }

    private <T> T invoke(Callable<T> operation) {
        try {
            return operation.call();
        } catch (Exception error) {
            throw new AttemptFailure(error);
        }
    }

    private boolean isRetryable(Throwable error) {
        return error instanceof java.net.SocketTimeoutException
                || error instanceof java.io.IOException;
    }

    private String classify(Throwable error) {
        return error instanceof java.net.SocketTimeoutException
                ? "timeout" : "io_error";
    }

    private Duration backoff(int failedAttempt) {
        int exponent = Math.min(failedAttempt - 1, 4);
        long delayMs = Math.min(2_000L, 200L * (1L << exponent));
        return Duration.ofMillis(delayMs);
    }

    private void sleep(Duration delay) {
        try {
            Thread.sleep(delay.toMillis());
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new AttemptFailure(interrupted);
        }
    }

    private static final class AttemptFailure extends RuntimeException {
        AttemptFailure(Throwable cause) {
            super(cause);
        }
    }
}
```

This is a simplified educational example without jitter, `Retry-After`, deadline propagation, cancellation tokens, or a total retry budget. Retryable exceptions must follow your dependency contract; `IOException` here does not mean every I/O failure is safe to retry. Production requires time bounds and idempotency.

### 12.2. Calling ChatClient through the retry owner

If the application genuinely owns the retry policy for model calls:

```java
String answer = retryExecutor.execute(
        "chat-model",
        3,
        () -> chatClient.prompt()
                .user(question)
                .call()
                .content());
```

Before applying this, verify whether `ChatModel`/provider SDK/HTTP client already retries. If so, observe client-emitted attempts or configure a single retry layer. Never add extra retry wrappers just to produce spans.

### 12.3. Notes on Observation lifecycle

- The logical observation wraps all attempts and backoffs.
- Each attempt observation wraps one dependency call.
- Each backoff observation wraps only the actual sleep interval.
- When an attempt throws, its observation terminates with the exception so handlers mark the error.
- When retries recover, the logical operation ends cleanly; metrics still count attempt failures.

To attach the final `attempt_count` onto the logical span, use the context/observation update API supported by your version before the observation stops. Never assume every key-value can be mutated after start.

## 13. Queue waits, redelivery, and job retries

For evaluation workers, distinguish:

- **Queue wait:** time a message sits in the broker before a consumer starts.
- **Processing duration:** time one consumer invocation takes to process the message.
- **Retry backoff:** time the worker waits before retrying a dependency.
- **Redelivery delay:** time the broker waits before redelivering after a failure/nack/visibility timeout.
- **Scheduled retry:** job runner scheduling a fresh invocation after a delay.

### 13.1. A message retried inside the worker

```text
app.ai.evaluation.process
  ├── judge.attempt 1      ERROR: timeout
  ├── retry.backoff        500 ms
  ├── judge.attempt 2      ERROR: 429
  ├── retry.backoff        1.000 ms
  ├── judge.attempt 3      SUCCESS
  └── evaluation.persist  SUCCESS
```

Attempts are children of the same worker invocation because they share one message-handling pass and deadline/budget. Record `delivery_count` separately if supplied by the broker; never confuse internal attempts with broker redelivery counts.

### 13.2. Broker redelivery starts a new invocation

If a worker crashes before acking or exceeds visibility timeout, the broker may redeliver the message. The new handling may start a fresh trace or continue producer context per messaging conventions, yet must preserve:

- Stable event/message ID.
- Broker delivery count/attempt metadata.
- Run/case/variant/rubric versions.
- Each invocation's trace ID.
- Final result/idempotency key.

A new trace does not mean a new evaluation case. One case can have multiple processing attempts while keeping a single valid final result per the run contract.

### 13.3. Queue delay and end-to-end job latency

Measure separately:

\[
T_{\text{job}} =
T_{\text{queue wait}} +
T_{\text{processing}}
\]

With scheduled retries/redeliveries:

\[
T_{\text{job total}} =
\sum T_{\text{queue wait},i} +
\sum T_{\text{processing},i} +
\sum T_{\text{scheduled delay},i}
\]

This sums sequential timeline stages. If a job runs parallel branches, compute wall-clock/critical-path duration instead of summing all branch durations.

### 13.4. Dead-letter queues

Once delivery/retry limits are exceeded, messages may move to a DLQ. Traces/events must record:

- Categorized DLQ reason.
- Final delivery count.
- Final error type.
- Opaque event/case ID to look up results.
- Next action: manual review, replay, or mark ERROR.

Never log full payloads into DLQ logs/traces. DLQ does not mean evaluation FAIL; it is usually ERROR because grading never completed.

## 14. Idempotency and side effects on retries

Retries are safe for certain read-only operations, yet dangerous for side-effecting operations:

- Tools placing orders or issuing refunds.
- Sending emails/notifications.
- Writing records or advancing workflow state.
- Creating duplicate evaluation results or billing model usage twice.

If a client times out after the server already executed the side effect and the response was lost, a retry can execute the side effect a second time.

### 14.1. Idempotency keys

A tool execution can use a stable business key:

```text
tool_operation_key =
  (conversation_id, tool_call_id)

payment_key =
  (tenant_scope, business_operation_id)

evaluation_result_key =
  (run_id, case_id, variant, rubric_version)
```

These are examples; real keys must match the business contract. Tracing IDs are not idempotency keys. A retry may have a new attempt span ID while keeping the same idempotency key for the same logical side effect.

### 14.2. Tracing to distinguish duplicates from retries

Suggested attributes:

| Key | Example | Meaning |
|---|---|---|
| `app.operation.idempotency_supported` | `true` | Operation supports deduplication |
| `app.operation.idempotency_result` | `created` / `replayed` | Key resolution outcome |
| `app.operation.duplicate_detected` | `true` | Duplicate request detected |
| `app.retry.attempt` | `2` | Current attempt |
| `app.operation.logical_id` | Opaque ID | Look up logical operation |

Never log idempotency keys containing raw customer/order data directly into telemetry if they could expose sensitive data. Use opaque hashes/pseudonymous identifiers per policy.

### 14.3. Tool calling in Spring AI

A model may emit the same tool call again after a timeout or conversation replay. The application must determine:

- Whether the tool is read-only or side-effecting.
- Whether `tool_call_id` stays stable across retries.
- Whether the downstream server honors an idempotency key.
- How already-executed results are recovered when responses were lost.
- Whether retries keep identical arguments/intent or re-prompt the model to generate a new tool call.

Do not assume two tool calls with the same tool name are the same operation. Distinguish them by tool call ID/business operation ID.

## 15. Reading a trace to find bottlenecks

Analyze timelines in order:

1. Identify the root operation and user-visible deadline.
2. Locate wait intervals before dependencies begin.
3. Count actual attempts and identify retry layers.
4. Inspect backoff, `Retry-After`, and retry budgets.
5. For parallel branches, find the branch on the critical path.
6. Check cancellations/fallbacks and the final outcome.
7. Cross-check token/cost usage and evaluation results.

### 15.1. Case A: model call slowed by retries

```text
app.ai.answer                              2.450 ms
└── app.ai.model.generate                  2.180 ms
    ├── HTTP attempt 1                     620 ms  TIMEOUT
    ├── retry.backoff                      300 ms
    ├── HTTP attempt 2                     810 ms  503
    ├── retry.backoff                      250 ms
    └── HTTP attempt 3                     200 ms  SUCCESS
```

Findings:

- Dependency time is 1,630 ms.
- Backoff time is 550 ms.
- Logical model operation took 2,180 ms.
- Attempt 3 recovered, yet the first two failures remain operationally significant.
- Investigate retry policies, provider health, rate limits, and total tokens/cost.

### 15.2. Case B: RAG slowed by one fan-out branch

```text
app.rag.hybrid.retrieve                  1.920 ms
  ├── semantic.search                      390 ms
  └── keyword.search                     1.870 ms
app.rag.results.merge                      50 ms
```

Both branches start nearly together and the parent awaits both. Keyword search sits on the critical path. Summing both child durations to 2,260 ms is wrong since they ran concurrently; the ~1,920 ms wall-clock time reflects actual parent wait.

Inspect the keyword index, query plan, pool waits, filters, and timeouts. If product semantics allow, consider an early-result/quorum strategy; otherwise, optimize the slow branch.

### 15.3. Case C: evaluation worker delayed by queue wait

```text
answer-api
  app.ai.answer                           1.100 ms
  evaluation.event.publish                   8 ms

message queue wait                      8.500 ms

evaluation-worker
  app.ai.evaluation.process              2.400 ms
    ├── judge.model.generate              2.050 ms
    └── evaluation.result.persist           90 ms
```

The judge took roughly 2 seconds, yet time from publish to job completion was nearly 11 seconds. A dashboard showing only worker processing duration misses queue lag entirely. Track queue wait and worker throughput separately.

### 15.4. Case D: retry amplification

A logical tool operation shows only 3 attempts on the application span, while HTTP access logs show 9 outbound requests. That happens when each application attempt is retried 2 more times by the HTTP client. Check:

- SDK retry configuration.
- HTTP client retry interceptors.
- Resilience4j/Spring Retry aspects.
- Broker redelivery or job runners.
- Actual request counts in stub/provider metrics.

Never infer outbound request counts solely from outer span attempt counts.

## 16. Attributes and metrics for retries, waits, and branches

### 16.1. Suggested span attributes

| Group | Suggested key | Purpose |
|---|---|---|
| Retry | `app.retry.attempt` | Attempt index |
| Retry | `app.retry.max_attempts` | Attempt limit |
| Retry | `app.retry.reason` | Failure category |
| Retry | `app.retry.delay_ms` | Actual/selected delay |
| Retry | `app.retry.recovered` | Whether retries recovered |
| Wait | `app.wait.kind` | queue/executor/pool/lock |
| Wait | `app.wait.duration_ms` | Wait duration |
| Branch | `app.ai.branch.name` | Branch name |
| Branch | `app.ai.branch.outcome` | success/timeout/cancelled |
| Branch | `app.ai.branch.required` | Required vs. optional branch |
| Operation | `app.operation.deadline_ms` | Total budget |
| Operation | `app.operation.remaining_ms` | Remaining budget at attempt start |

These custom keys are examples; use semantic convention keys when standard definitions exist. Do not duplicate span duration in an attribute when span duration already covers it, unless recording queue wait or a sub-interval lacking its own span.

### 16.2. Recommended metrics

| Metric | Type | Bounded dimensions |
|---|---|---|
| `app.retry.attempts` | Counter | dependency, outcome, operation |
| `app.retry.recovered` | Counter | dependency, policy |
| `app.retry.exhausted` | Counter | dependency, error type |
| `app.retry.backoff` | Histogram | dependency, policy |
| `app.queue.wait` | Histogram | queue, consumer group |
| `app.executor.queue.wait` | Histogram | executor name |
| `app.pool.acquire.wait` | Histogram | pool name |
| `app.ai.branch.duration` | Histogram | operation, branch |
| `app.ai.branch.outcome` | Counter | operation, branch, outcome |
| `app.operation.deadline.exceeded` | Counter | operation |

Never add trace IDs, message IDs, case IDs, or customer IDs to metric labels. Use traces/result stores to look up individual executions.

### 16.3. Do not count attempts as logical requests

If 1,000 logical model calls result in 1,200 HTTP attempts:

- Logical call counter = 1,000.
- Dependency attempt counter = 1,200.
- Retry count = 200 attempts beyond the initial try (if defined that way).
- Logical success/failure is counted by final outcome.

Collapsing everything into one "model requests" counter misleads dashboards into thinking the provider received 1,000 calls when it actually received 1,200 outbound requests.

## 17. Testing traces for retries, waits, and execution branches

You do not need real models to test most retry/tracing semantics. Use fake dependencies, controllable clocks/sleepers, test executors, and in-memory exporters/Observation handlers.

### 17.1. Test matrix

| ID | Scenario | Expectation |
|---|---|---|
| `TRACE-EXEC-01` | First attempt succeeds | One logical span, one attempt span |
| `TRACE-EXEC-02` | Timeout then retry succeeds | Failed attempt preserved, logical operation succeeds |
| `TRACE-EXEC-03` | All attempts fail | Logical span ERROR, exhausted=true |
| `TRACE-EXEC-04` | Non-retryable error | Single attempt only, no backoff |
| `TRACE-EXEC-05` | `Retry-After` exceeds deadline | No new attempt started |
| `TRACE-EXEC-06` | Caller cancels during backoff | No subsequent dependency call |
| `TRACE-EXEC-07` | SDK and app retries both enabled | Test counts real outbound requests to detect amplification |
| `TRACE-EXEC-08` | Queue redelivery | New invocation, same event ID preserved |
| `TRACE-EXEC-09` | Executor queue saturated | Queue wait measured separately from task duration |
| `TRACE-EXEC-10` | Connection pool exhausted | Acquire wait distinct from SQL duration |
| `TRACE-EXEC-11` | Two retrievers run concurrently | Sibling spans sharing the same parent |
| `TRACE-EXEC-12` | One branch times out | Partial/failed result matches policy |
| `TRACE-EXEC-13` | Parent hits quorum and cancels remaining branch | Child records cancellation, not fake success |
| `TRACE-EXEC-14` | Side-effecting tool with retries | Idempotency prevents duplicate action |
| `TRACE-EXEC-15` | Metrics with 1,000 logical calls/1,200 attempts | Logical counts and attempt counts stay separate |

### 17.2. Assertions for retry spans

With a test exporter/handler, check:

```text
logical span:
  name = app.dependency.call
  retry.max_attempts = 3
  retry.final_outcome = success

attempt spans:
  count = 3
  attempt 1 outcome = error
  attempt 2 outcome = error
  attempt 3 outcome = success

backoff spans:
  count = 2
```

Actual names and attributes must match your application naming convention. Do not hardcode span names emitted by provider SDKs unless instrumentation versions are pinned.

### 17.3. Assertions for fan-out/fan-in

```text
semantic.parentSpanId == hybridRetrieve.spanId
keyword.parentSpanId == hybridRetrieve.spanId
semantic.traceId == keyword.traceId
hybridRetrieve.duration >= max(semantic.duration, keyword.duration)
```

Duration checks may allow slight tolerance for setup/merge and timestamp granularity. Never assert parent duration equals the sum of child durations. If queue/executor waits precede child start, measure them separately.

### 17.4. Using fake clocks and sleepers

Backoff and deadline tests should not sleep for real seconds. Inject `Clock` and `Sleeper`/scheduler abstractions to advance simulated time and verify:

- Backoff grows per policy.
- Jitter stays within allowed bounds.
- `Retry-After` is respected.
- Deadlines block subsequent attempts.
- Cancellation interrupts waits.

No specific test framework is assumed here; the goal is making time and retries deterministic in unit tests.

## 18. Common pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| One single span for multiple attempts | Cannot tell which attempt failed | Logical span + attempt spans |
| Recording only final attempt count | Loses per-attempt latency and errors | Keep child spans/events |
| Folding backoff into dependency duration | Blames provider unfairly | Measure wait/backoff separately |
| Unbounded retries at every layer | Retry amplification | Single retry owner, overall budget/deadline |
| Retrying every exception | Repeats permanent errors or side effects | Classify retryable errors |
| Ignoring `Retry-After` | Hammers overloaded provider | Honor server hints within deadline |
| Missing jitter | Retry storms | Exponential backoff + jitter |
| Retrying past deadline | Caller timed out while dependency still gets called | Propagate remaining deadline |
| Cancelling future without cancelling dependency | Background call keeps running, leaking resources | Verify transport/driver cancellation |
| Summing parallel branch durations | Reports inflated latency | Use wall-clock/critical path |
| Skipping queue/executor wait measurement | Confuses scheduling delay with dependency latency | Separate queue wait from execution |
| Calling fallbacks retries | Skewed strategy/cost analysis | Record fallbacks separately |
| Retrying non-idempotent tool side effects | Duplicate transactions/actions | Idempotency keys and deduplication |
| Confusing broker redeliveries with internal attempts | Wrong execution counts | Track delivery count and attempts separately |
| Counting only logical calls | Underestimates outbound requests | Track logical calls and dependency attempts separately |
| Adding manual spans duplicating auto-instrumentation | Bloated traces and double counting | Inspect built-in spans first |

## 19. Hands-on exercise: investigating a slow Spring AI request

**Context:** A policy-answering API uses hybrid RAG (semantic + keyword), calls `ChatClient`, and may invoke tools. The model provider has retries; an evaluation worker grades fact checking asynchronously via a queue. Users report some answers taking 8–12 seconds.

### Part A — Instrument logical operations

1. Create an `app.ai.answer` span wrapping the request.
2. Create logical spans for `app.rag.hybrid.retrieve` and `app.ai.model.generate`.
3. Identify HTTP/model spans already emitted by auto-instrumentation.
4. Add attempt spans per outbound request if the client does not instrument them automatically.
5. Record backoff, retry reason, final outcome, and remaining deadline.

### Part B — Analyze parallel branches

1. Run semantic and keyword retrieval on a bounded executor.
2. Propagate tracing context across the executor.
3. Verify both spans are siblings sharing the same parent.
4. Simulate the keyword branch being slower than the semantic branch.
5. Identify the critical path and choose all-required, first-success, or best-effort.
6. Simulate cancellation and verify child spans terminate cleanly.

### Part C — Retries and queues

1. Simulate provider timeout, then 503, then success.
2. Verify actual outbound request counts, not just application attempt counts.
3. Simulate HTTP 429 with `Retry-After`.
4. Simulate worker redelivery and distinguish delivery count from judge retry count.
5. Measure queue wait separately from worker processing.
6. Add idempotency keys for tool side effects and evaluation results.

### Part D — Cross-check quality and cost

1. Compare source IDs and selected chunks in the RAG result.
2. Record token usage per model turn and judge call.
3. Compare prompt/model/index/pipeline/rubric versions.
4. Cross-check fact checking/relevance verdicts in the result store.
5. Never treat retry recovery as quality PASS, nor judge timeout as answer FAIL.
6. Compute latency/cost by logical operation and dependency attempts.

### Self-check questions

**1. A model operation has three HTTP attempts: two errors and one success. Which spans should be ERROR?**  
The two failed attempt spans can be ERROR. The logical model operation and answer operation can succeed if retries recovered within the deadline. Metrics still count both dependency failures.

**2. Should a 500 ms backoff be included inside an HTTP client span's duration?**  
No. Backoff is waiting between requests; measure it separately via events or spans to separate dependency latency from retry delay.

**3. Two retrievers run in parallel taking 400 ms and 900 ms. How long does a parent waiting for both typically take?**  
Roughly 900 ms plus setup/merge overhead, not 1,300 ms. The 900 ms branch lies on the critical path.

**4. A queue worker job takes 2 seconds to process, yet the message waited 10 seconds. What is end-to-end latency?**  
Roughly 12 seconds from publish to completion, assuming a single delivery with no other scheduled delays. Track queue wait and processing duration separately.

**5. Why can retrying the same tool call cause duplicate side effects?**  
The server may have executed the action before the response was lost. Retries need idempotency keys/deduplication so the server returns the prior result instead of repeating the action.

**6. If both the SDK and application retry three times, what is the maximum number of provider requests?**  
Up to nine if both layers operate independently, with each application attempt triggering three SDK attempts. Measure real requests and enforce a bounded retry budget.

## 20. Key takeaways

- **Logical operations and attempts are distinct levels**: operations measure business work; attempts measure individual dependency executions.
- **Retry traces must preserve every attempt and backoff** to separate provider latency, client wait, and final outcome.
- **Retry amplification** occurs when SDKs, HTTP clients, services, and runners all retry; assign one retry owner, budget, and overall deadline.
- **Exponential backoff, jitter, and `Retry-After`** curb retry storms; never retry permanent errors or non-idempotent side effects.
- **Timeouts, deadlines, and cancellation** must propagate downstream; never start a new attempt once budget is exhausted.
- **Queue wait, executor wait, connection pool wait, and dependency duration** are separate components requiring separate measurement.
- **Fan-out/fan-in** yields sibling spans; parent latency follows the critical path/slowest branch, not summed child durations.
- **Partial results, fallbacks, and cancellations** must be explicitly recorded so no one assumes every branch or piece of evidence completed.
- **Broker redelivery** starts a new invocation; internal retries are attempts within one invocation. Keep event IDs and idempotency keys to deduplicate.
- **Logical call metrics and dependency attempt metrics** must stay separate; traces diagnose individual executions.
- **Tool side effects require idempotency**; a trace ID is not an idempotency key.
- **Trace success is not quality PASS**: relevance, groundedness, fact checking, and tool accuracy still require dedicated evaluation results.

Properly analyzing retries, waits, and execution branches transforms a trace from an opaque total elapsed time into an accountable timeline per operation. When attempts, backoff, queue waits, pool waits, fan-out branches, cancellations, and fallbacks are represented accurately, Spring AI engineering teams can locate bottlenecks, curb retry amplification, control cost, and explain precisely why latency or quality shifted across prompt, model, and pipeline versions.
