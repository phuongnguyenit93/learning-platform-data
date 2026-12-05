# Avoiding Overlapping Retries Between Libraries and Applications

When a Spring AI call fails, the request may be retried across multiple layers: the provider SDK, HTTP client, Spring AI adapter, Reactor operators, or the application's resilience layer. If each layer sets its own retry policy unaware of retries at other layers, a single user action can send far more requests to the provider than intended. The result is higher costs, extended latency, triggered rate limits, and amplified load while the provider is already experiencing issues.

To prevent this, the application must clearly designate which layer owns retries for each call type. Lower layers may perform very narrow transport recovery if well understood, whereas business-level request retries should have an intentional policy: error classification, attempt caps, backoff, deadlines, idempotency, and per-attempt observability.

This lesson examines overlapping retries in Spring AI, coordinating provider SDK/HTTP client/Reactor/application layers, which errors should and should not be retried, and how to handle streaming, tool calling, timeouts, and testing.

## Learning Objectives

After this lesson, you will be able to:

- Identify the layers that can independently retry during a Spring AI call.
- Explain why nested retries multiply the number of requests.
- Select a single layer to own request-level retries and configure the remaining layers appropriately.
- Classify transient errors, configuration errors, and errors unrecoverable by retrying.
- Design exponential backoff, jitter, attempt limits, and `Retry-After` handling.
- Distinguish per-attempt timeouts from whole-request deadlines.
- Protect non-idempotent operations from repeated execution.
- Prevent duplicate chunks on streaming retries and repeated tool side effects.
- Combine retries with circuit breakers, bulkheads, and fallbacks.
- Test actual call counts, wait durations, and incurred costs.

## 1. Retries Can Occur at Multiple Layers

A request through Spring AI can traverse multiple layers:

```mermaid
flowchart TD
    A[Use case / Application service] --> B[Resilience policy]
    B --> C[Spring AI ChatClient / ChatModel]
    C --> D[Provider adapter / SDK]
    D --> E[HTTP client / transport]
    E --> F[Provider API]
    F --> G[Model execution]
```

Depending on the provider starter and configuration, one or more layers may retry:

- **Application**: Reactor `Retry`, Resilience4j Retry, Spring Retry, or custom code.
- **Spring AI/provider adapter**: the adapter may use an SDK or its own recovery mechanism; exact behavior depends on version and provider.
- **Provider SDK**: some SDKs retry network failures, rate limits, or server errors.
- **HTTP client**: the transport/proxy may retry certain requests or connection operations.
- **Gateway/service mesh**: infrastructure may apply retries outside the application process.

Never assume Spring AI always retries or never retries. Inspect the actual configuration of your starter, SDK, HTTP client, and running infrastructure. The `ChatClient` class name alone does not reveal the final attempt count.

### Why Are Nested Retries Dangerous?

Suppose the application allows up to 3 attempts and the SDK also allows up to 3 attempts per SDK call. When every attempt fails, a single logical operation from the application can send up to 9 requests to the provider. If the HTTP layer also retries, total request counts continue to multiply.

When layers have attempt limits `a_1`, `a_2`, ..., `a_n`, the worst-case maximum requests can approach:

\[
N_{requests} = \prod_{i=1}^{n} a_i
\]

This is the worst-case model when each layer actually retries the entire operation of the layer below it. Real-world behavior depends on the error type, how the SDK/transport classifies requests, and whether an attempt ever reached the provider.

Example with two layers, each permitting 3 total attempts:

| Layer | Max Attempts |
|---|---:|
| Application | 3 |
| SDK per application attempt | 3 |
| Total requests to SDK/provider in worst case | 9 |

If a configuration specifies "3 retries" instead of "3 attempts," remember that one initial call plus three retries equals 4 attempts. Read parameter semantics carefully in the library you use.

## 2. Selecting the Layer That Owns Retries

For business-request-level retries, the application service usually holds enough context to decide:

- Can this task be retried?
- Is the current error likely transient?
- How much time remains before the deadline?
- Is there remaining budget and quota?
- Must we keep the same provider/model, or is fallback permitted?
- Might the prior request have already caused side effects?

Therefore, an easily controlled design picks one layer to own request-level retries, typically the application resilience policy or a shared gateway layer. Disable or narrow request-level retries in other layers if configurable and unnecessary.

### Responsibilities Should Be Partitioned

| Layer | Appropriate Responsibility | What to Avoid |
|---|---|---|
| Application policy | Decide retries based on task, deadline, budget, and idempotency | Unbounded retries or retrying every exception |
| Spring AI/provider adapter | Translate requests/responses and handle adapter protocols | Hidden retry behavior while the application also retries |
| Provider SDK | Narrow transport recovery when explicitly configured | SDK retries stacking uncontrollably with application retries |
| HTTP client | Connections, pooling, timeouts, and transport errors | Retrying sent POSTs without understanding semantics/idempotency |
| Gateway/service mesh | Centrally governed infrastructure policies | Retrying the same request again without the app knowing |

You do not always need to disable every low-level retry. For instance, an HTTP client may recover a connection error before any request is sent. However, distinguish that recovery from resending a request the provider might already have processed.

### Map Out Retries Before Enabling a Policy

Before adding `retryWhen`, `@Retryable`, or Resilience4j Retry, document:

1. Which layers currently retry?
2. Which exceptions/statuses are retried?
3. Does the parameter specify total attempts or additional retries?
4. What are the backoff, jitter, and maximum wait limits?
5. Is `Retry-After` honored?
6. Could a retry resend a request that already reached the provider?
7. What are the overall deadline and maximum requests for one operation?

If you cannot answer these questions yet, do not add another retry layer to production.

## 3. Classifying Errors Before Retrying

Retries only help when the error can resolve on its own and the request can be resent safely. Avoid a blanket rule like "retry any exception."

### Errors Often Conditionally Retryable

- Certain temporary connection errors or network resets.
- Certain timeouts when no complete response was received.
- HTTP 429 when the provider asks to slow down and may supply a wait interval.
- Certain HTTP 5xx such as 500, 502, 503, or 504 depending on provider contract.
- Temporarily unavailable or overloaded provider.

Even for these errors, verify deadline, quota, idempotency, and prior attempt counts. A timeout does not prove the provider never processed the request; the model may have finished while the response was lost in transit.

### Errors Usually Not Suitable for Retrying As-Is

| Error | Why You Should Not Retry As-Is |
|---|---|
| HTTP 400 / invalid request | Invalid input or options; sending identical payload fails again |
| HTTP 401 / 403 | Invalid credentials or permissions; retrying cannot fix them |
| Non-existent model/deployment | Requires fixing configuration or model ID |
| Input exceeds context/token limit | Requires trimming input or switching to a model with sufficient context |
| Structured output parse/validation error | Requires fixing prompt, output handling, or using a separate repair policy |
| Moderation/policy refusal | Not an infrastructure error to bypass via retries |
| Business or invalid data error | Requires fixing data or workflow |

Some providers have proprietary status codes or reuse one status for multiple cases. Classify by provider error codes and documentation, not solely by generic status codes.

### Creating an Error Taxonomy

Group provider errors into stable application categories:

```java
public enum ProviderFailureKind {
    TRANSIENT_NETWORK,
    RATE_LIMITED,
    TEMPORARY_SERVER_ERROR,
    TIMEOUT,
    INVALID_REQUEST,
    AUTHENTICATION,
    PERMISSION,
    MODEL_CONFIGURATION,
    CONTEXT_LIMIT,
    CONTENT_REFUSAL,
    UNKNOWN
}
```

The application adapter maps exceptions/provider responses into this enum. The retry policy handles only permitted categories. Do not have every service parse exception message strings, because messages can change and are not a stable contract.

## 4. Exponential Backoff and Jitter

Immediate continuous retries can push an overloaded provider deeper into overload. Exponential backoff progressively increases wait durations between attempts:

\[
d_n = \min(d_{max}, d_0 \times 2^n)
\]

Where:

- `d_0`: initial wait duration.
- `n`: number of retries performed so far, starting at 0.
- `d_max`: maximum wait duration.

### Jitter

If multiple instances retry after a widespread error, they may call the provider in unison at the exact same instant. Jitter injects randomness into wait times to spread out requests.

A common full jitter formulation:

\[
d_{actual} \sim U(0, d_n)
\]

Where `U` is a uniform distribution. Several jitter variants exist; pick one matching your current library and policy.

### Mandatory Bounds

A retry policy needs:

- Maximum attempts.
- Initial backoff and ceiling.
- Jitter.
- Maximum total time allocated for retries.
- Whole-request deadline.
- Filter of retryable error kinds.
- Stop condition when the request is canceled.

Do not use backoff to mask configuration errors or prolonged provider outages. During persistent failures, circuit breakers and operational alerts are more appropriate.

## 5. Respecting `Retry-After` and Rate Limits

When a provider returns HTTP 429 or another rate-limit response, the `Retry-After` header may indicate the earliest time to retry. The value can be an integer number of seconds or an HTTP date per the HTTP protocol.

The policy should:

1. Read `Retry-After` if exposed by the SDK/adapter.
2. Convert the value into a valid duration.
3. Verify the duration does not exceed the remaining deadline.
4. If the header is absent, fall back to the application's backoff + jitter.
5. Never retry sooner than requested by the provider.

If `Retry-After` exceeds the remaining request time, return a rate limit error or move the task to a queue/job instead of keeping an HTTP request open indefinitely.

Not every SDK exposes headers directly on exceptions. If you need header access, inspect how your adapter surfaces response metadata; avoid fragile text message parsing.

## 6. Application-Layer Retry Example with Reactor

When calling the synchronous `ChatClient.call()` API inside a reactive pipeline, wrap it with `Mono.fromCallable` and offload to an appropriate scheduler. Use `Mono.defer` so every resubscription triggers a fresh call:

```java
private Mono<Answer> callProvider(String question) {
    return Mono.fromCallable(() -> chatClient.prompt()
            .user(question)
            .call()
            .entity(Answer.class))
        .subscribeOn(Schedulers.boundedElastic());
}

public Mono<Answer> answer(String question) {
    Retry retryPolicy = Retry.backoff(2, Duration.ofMillis(300))
        .maxBackoff(Duration.ofSeconds(3))
        .jitter(0.5)
        .filter(this::isRetryableFailure)
        .doBeforeRetry(signal -> log.warn(
            "Retrying AI request, retryIndex={}, failureType={}",
            signal.totalRetries() + 1,
            classifyFailure(signal.failure())
        ));

    return Mono.defer(() -> callProvider(question))
        .timeout(Duration.ofSeconds(15))
        .retryWhen(retryPolicy)
        .timeout(Duration.ofSeconds(35));
}
```

In this example:

- `Retry.backoff(2, ...)` permits at most two additional retries after the first call, meaning up to three attempts at this layer.
- `.timeout(15s)` bounds a single attempt.
- `.timeout(35s)` bounds total caller-side duration, including retries and backoff intervals.
- `isRetryableFailure(...)` must check classified failure types rather than returning `true` for every exception.
- `callProvider(...)` must be configured not to add uncontrolled request-level retries at the SDK/HTTP layer.

This snippet is a Reactor example; exact imports and API overloads must match the Reactor version in your project. Reactor timeouts cancel the subscription, though they do not guarantee the provider stops generation if the transport does not support cancellation.

### Operator Order Matters

In the example, the first timeout sits before `retryWhen`, giving each attempt its own limit. The second timeout sits after `retryWhen`, capping the whole pipeline. Setting only per-attempt timeouts without an outer deadline allows multiple retries to stretch a request beyond its SLA.

If `retryWhen` is placed on a publisher that has already emitted data, resubscribing may replay data. With a `Mono` emitting a single result upon completion, duplicate output risk downstream is easier to control; `Flux` streaming requires a dedicated policy.

## 7. Retries and Synchronous Calls

For imperative code without Reactor, place retries in an application service or resilience decorator. What matters is configuring attempt counts, backoff, and error filters in one observable location.

Pseudocode example:

```java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
        return invokeChatClient();
    } catch (RuntimeException error) {
        if (!isRetryableFailure(error) || attempt == maxAttempts) {
            throw error;
        }

        sleep(backoffWithJitter(attempt));
    }
}
```

This merely illustrates the algorithm; do not hand-write `sleep` loops on production request threads when a resilience library is available. In Spring MVC/servlet applications, sleeping during backoff ties up request worker threads; consider async execution or job queues for long tasks.

When using Resilience4j Retry, Spring Retry, or annotations like `@Retryable`, verify proxy boundaries and application order relative to circuit breakers and time limiters. Avoid wrapping the same method in both retry annotations and `retryWhen` unless intentionally designed.

## 8. Timeouts, Retries, and Overall Deadlines

Keep three concepts distinct:

- **Connection timeout**: maximum time to establish a connection.
- **Per-attempt timeout**: maximum time for a single provider call.
- **Overall deadline**: maximum total time for the entire operation, including queue wait, retries, and backoff.

For instance, with three attempts of 15 seconds each plus two backoffs totaling 3 seconds, elapsed time can exceed 48 seconds before counting queue waits. If the SLA is only 30 seconds, the policy must stop earlier or reduce attempts.

Before each retry, check:

1. Does the request still have time before the deadline?
2. Is there sufficient budget for another call?
3. Is the error genuinely retryable?
4. Can the request be resent safely?
5. Is the client still waiting, or has it canceled?

Do not hold synchronous requests open for long backoffs when the task can be moved to a job queue returning a processing status.

## 9. Idempotency and the Risk of Double Execution

Retries can resend a request even if the provider received and processed the first request before the response was lost. For model generation, a second call can yield different output and incur extra cost. Never assume generation is deterministic or that the provider automatically deduplicates repeated requests.

### Idempotency Keys

If the provider supports idempotency keys for the target endpoint, reuse the same key across attempts of a single logical operation strictly per the provider's contract. Never invent custom headers assuming the provider will honor them.

If the provider does not support idempotency:

- Generate an application-level operation ID.
- Persist request and attempt state.
- Prevent parallel execution of multiple attempts for the same operation.
- Commit the outcome only once after selecting the winning attempt.
- Allow users to check status if a timeout leaves the outcome ambiguous.

### Retrying Model Generation Is Not Like Retrying Data Reads

A GET reading a resource typically has very different semantics from a POST generating completions. When retrying generation:

- Extra cost may be incurred.
- Different content may be generated.
- Additional quota may be consumed.
- Tool calls or side effects may repeat if the workflow is not isolated.

Treat each attempt as a potentially billable invocation until the provider guarantees idempotent semantics.

## 10. Retries in Tool Calling and Multi-Step Workflows

Tool calling can span multiple rounds:

1. Call the model to request a tool.
2. Backend validates the tool name and arguments.
3. Backend executes the tool.
4. Send the tool result back to the model.
5. Model produces the final answer.

Do not retry the entire workflow merely because a late step failed if doing so would re-execute tool side effects. For example, an order-creation tool may have succeeded while the response was lost; retrying the whole workflow could create a duplicate order.

Proper design:

- Separate model calls and tool executions into stateful steps.
- Use idempotency keys for tools with side effects.
- Record tool call IDs/operation IDs and execution results.
- Retry only retryable steps; never re-run already committed steps.
- Validate backend permissions on every execution.
- Provide compensation or manual resolution workflows when recovery fails.

Similarly, in multi-model workflows, do not retry an entire chain if only one independent branch fails. Retry that branch if inputs and side effects allow, then aggregate per workflow state.

## 11. Retries in Streaming

Retrying a `Flux` carries particular risk. If the stream emitted several chunks before failing, `retryWhen` may resubscribe to the source and initiate a fresh generation. Clients could receive initial chunks twice or see output blended from two different generations.

Example scenario:

```text
Attempt 1: "Spring AI" -> " provides" -> ERROR
Attempt 2: "Spring AI" -> " supports ..." -> COMPLETE

If retried transparently, the client might see:
"Spring AI providesSpring AI supports ..."
```

Options:

1. **Retry only before the first chunk**: if nothing has been sent downstream yet, retry per policy. Track an emitted flag and allow retries only when nothing has been emitted.
2. **Do not retry after streaming starts**: emit a clear error state and let the client decide to initiate a new request.
3. **Design a resume protocol**: use generation IDs, sequence numbers, and cursors if the backend/provider supports resuming the exact same generation. Never assume chat streaming APIs support resume.
4. **Buffer everything before returning**: allows retries prior to emission, at the cost of losing streaming benefits and increasing memory/latency.

For SSE streams, define error/termination events in the application contract. Never stitch two generations into one answer without marking a boundary.

## 12. Retries, Circuit Breakers, and Bulkheads

Three mechanisms with distinct purposes:

| Mechanism | Purpose | When Triggered |
|---|---|---|
| Retry | Re-attempt transient errors | A single attempt fails but may recover |
| Circuit breaker | Stop calling a consistently failing route | Error rate/latency exceeds threshold in measurement window |
| Bulkhead | Cap resources dedicated to one route | Concurrent requests hit limit |

A circuit breaker does not replace retries. When a breaker is open, requests normally fail fast instead of continuing to retry the provider. A bulkhead prevents one slow provider from exhausting system threads/connections.

### Application Order

Decorator order determines error accounting and how many attempts the circuit breaker observes. Wrapping retries inside a circuit breaker can count the entire logical operation as one failure; placing retries outside can count each attempt individually. Choose the ordering matching your observability goals and check your resilience library's documentation.

Never let retries keep calling a provider once its circuit breaker is open. Nor should you fall back endlessly across providers; fallbacks must use a finite list with equivalent capabilities and permitted data policies.

## 13. Retries and Fallbacks Are Not the Same Thing

Retries re-attempt the same route/model after a transient failure. Fallbacks switch to a different route/model when policy permits. Both operations carry distinct costs and risks.

Before falling back, verify:

- The backup model has required capabilities.
- The output contract can be handled identically.
- Context limits are sufficient.
- The provider/region is authorized to receive the data.
- Remaining budget covers the new attempt.
- Side effects from the previous attempt are not duplicated.

Do not fall back from a moderation refusal or policy error to another provider merely to hunt for an accepted answer. Do not fall back from an invalid input error without fixing the input.

## 14. Observing Retries and Costs

Distinguish logical requests from provider attempts. One logical request can involve multiple attempts and multiple providers.

Track:

- Logical operation ID and attempt number.
- Provider, model, and adapter version.
- Normalized failure kind and HTTP status/error code.
- Duration of each attempt and total duration.
- Backoff duration and retry count.
- Whether `Retry-After` was applied.
- Token usage/cost per attempt if reported by the provider.
- Fallback usage, circuit breaker state, and bulkhead rejections.
- Final outcome: success, exhausted, cancelled, or deadline exceeded.

Do not log API keys, Authorization headers, raw prompts, or signed URLs. Avoid high-cardinality metric labels such as operation IDs, user IDs, or prompts; keep those in controlled logs/traces.

### Accurate Cost Accounting

If the first attempt was processed by the provider before the response timed out, a retry can incur additional usage. Calculating cost solely from the final response undercounts actual spend. When the provider exposes per-attempt usage, record every attempt. If usage is unavailable, mark it unavailable and reconcile against billing/provider dashboards; never infer actual usage from character counts.

## 15. Testing to Detect Overlapping Retries

### Testing Call Counts

Mock the provider client or use a stub HTTP server to count actual requests. For a retryable error, assert the request count matches the configured policy. For a non-retryable error, assert only one attempt occurs at the application layer.

Crucially, assert request counts at the provider/HTTP client boundary rather than merely counting service method invocations. An SDK might retry internally during a single method call.

### Testing Backoff and Deadlines

- Verify wait intervals grow per policy and jitter stays within bounds.
- Verify `Retry-After` takes precedence when the provider returns the header.
- Verify no new attempt starts if insufficient deadline remains.
- Verify total duration does not exceed the deadline within scheduler/test tolerances.
- Use Reactor virtual time when testing `retryWhen` to avoid real-time waits.

### Testing Error Classification

Write tests for timeouts, network errors, 429, 5xx, 400, 401/403, model not found, context limits, and content refusals. Verify only permitted categories trigger retries.

### Testing Idempotency and Side Effects

- Same operation ID does not create duplicate records or orders.
- Successful tool calls do not re-execute when a subsequent model step fails.
- Retried generations do not overwrite an already-selected attempt outcome.
- Cancellation does not trigger a new retry.

### Testing Streaming

Simulate a stream emitting chunks and then erroring. Verify the application does not silently replay chunks from the start or that a protocol marks a new generation. Test retries before the first chunk separately from failures after data emission.

## 16. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Application and SDK both retry unchecked | Requests multiply, costs surge | Pick one request-level owner and bound low-level retries |
| Confusing retries with attempts | More calls made than intended | Verify whether the initial call counts toward the parameter |
| Retrying every exception | Repeats configuration and input errors | Classify errors by provider codes and semantics |
| Retrying 429 immediately | Overloads the provider further | Honor `Retry-After`, backoff, and jitter |
| Per-attempt timeout only | Total request exceeds SLA | Enforce an overall deadline |
| Retrying POST generations without idempotency checks | Duplicate outputs, multiple charges | Track operations and use idempotency when provider supports it |
| Retrying whole workflow with tool side effects | Executes actions twice | Retry individual steps and enforce tool idempotency |
| Retrying Flux after emitting chunks | Client receives duplicate/mixed generations | Retry only before emission or implement explicit resume |
| Falling back to unapproved providers | Violates data policy | Enforce provider allowlists and data residency |
| Not measuring individual attempts | Hidden costs and failures go unseen | Record logical request alongside every attempt |

## 17. Retry Design Process for Spring AI

When implementing retries for a Spring AI feature, follow this sequence:

1. Trace the request path from application to provider and inventory every layer that retries.
2. Designate the single owner of request-level retries.
3. Disable or bound duplicate retries in SDK/HTTP/gateway layers where configurable.
4. Normalize provider errors into retryable/non-retryable groups.
5. Configure max attempts, backoff, jitter, and `Retry-After` handling.
6. Set per-attempt timeouts and an overall deadline.
7. Define idempotency semantics for generation and every tool/side effect.
8. Design separate retry behavior for `Mono`/request-response and `Flux`/streaming.
9. Coordinate retries with circuit breakers, bulkheads, and bounded fallbacks.
10. Observe per-attempt metrics, usage, latency, backoff, and final outcomes.
11. Test request counts at the provider boundary, non-retryable errors, deadlines, idempotency, and partial stream outputs.

## Conclusion

Overlapping retries happen when multiple layers independently resend a request without sharing limits or ownership. In Spring AI, inventory the behavior of your application, provider adapter, SDK, HTTP client, and infrastructure before adding a retry policy. Designate one layer to own request-level retries, classify errors, cap attempts and time, apply backoff + jitter, honor `Retry-After`, and set an overall deadline.

In particular, model generation can incur cost and produce different output per attempt; tool calling can repeat side effects; streaming can emit duplicate chunks on resubscription. Therefore, retries must pair with idempotency, operation state tracking, circuit breakers, observability, and real request-count tests. The goal is recovering from transient errors within predictable bounds—not turning a minor glitch into a request storm.
