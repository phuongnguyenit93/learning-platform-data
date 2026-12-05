# Request Cancellation and Time Limits per Stage

In a **SPRING_AI_RAG** application, a request may traverse multiple stages before returning an answer: query preparation, embedding generation, document retrieval, reranking, context assembly, chat model invocation, and citation verification. Each stage has its own latency profile and cancellation behavior. Placing only a single global timeout at the HTTP endpoint lets the application stop waiting for a response while downstream tasks keep running, wasting resources and incurring costs.

Two coordinated mechanisms are needed: an **overall deadline for the entire request** and **per-stage timeouts**. The overall deadline bounds total time from receiving the request until completion or cancellation. Each stage timeout caps how much time a single step may consume within that budget. When a client disconnects or a request is canceled, the cancellation signal must propagate down to running steps to stop cancelable work, release resources, and prevent subsequent stages from starting.

This lesson explains how to allocate time budgets, distinguish timeout from cancellation, apply them in synchronous and reactive Spring AI pipelines, handle streaming, retries, technical failures, and observe cancellation state.

## 1. Why Are Multi-Layer Timeouts and Cancellation Needed?

A RAG pipeline can spend time across many locations:

| Stage | Example Work | Cause of Slowness |
|---|---|---|
| Ingress and authentication | Validate token, tenant, permissions | Slow auth service or database |
| Pre-retrieval | Normalize, rewrite, or decompose question | Chat model or NLP service call |
| Query embedding | Generate vector for question | Embedding provider, network, or rate limits |
| Retrieval | Vector/keyword search | Vector store, index, filters, or system load |
| Reranking | Reorder chunks | Reranker model or external service |
| Context assembly | Select, order, and compress evidence | Text processing, tokenizer, or compression model |
| Generation | Chat model generates answer | Model latency, output length, and provider load |
| Citation/answer validation | Verify sources and output structure | Secondary model call or metadata lookup |

Without stage limits, one slow stage can consume the entire request budget. For instance, a reranker waiting 8 seconds leaves insufficient time for generation when the endpoint SLA is 10 seconds.

With timeouts only at the controller or gateway, requests return errors to clients while vector store queries or model calls continue running. This creates orphan work, consuming connections, threads, GPUs, provider quotas, and cost.

A solid design must answer:

- What is the maximum allowed duration for the request?
- How much time does each stage get?
- When a stage times out, can the underlying call be canceled?
- When the client disconnects, which running stages stop?
- Are retries allowed and how much time remains?
- How do we distinguish a canceled request from a service timeout?
- Should partial results be persisted or returned?

## 2. Distinguishing Deadline, Timeout, and Cancellation

These three concepts are often used together but carry distinct meanings.

| Concept | Meaning | Example |
|---|---|---|
| Deadline | Latest wall-clock point by which the entire request must finish | Answer within 10 seconds of receiving request |
| Timeout | Wait-time limit for a single operation or stage | Vector search must not wait beyond 800 ms |
| Cancellation | Signal requesting running work to stop | User closes page or cancels action |

**Overall deadline** is an end-to-end pipeline bound. If one stage takes longer than expected, remaining stages must work within the remaining budget instead of resetting the clock.

**Stage timeout** is a local bound. It can be shorter than the overall deadline to preserve time for later steps. When a timeout fires, the application should distinguish whether the stage budget expired or the request-wide deadline ran out.

**Cancellation** is the action of stopping work. Timeouts often trigger cancellation, though not every operation stops immediately. A synchronous HTTP call may keep running on a thread or remote server if the client library lacks cancellation support. A request already sent to a model provider may also continue executing even after the application stops waiting.

Therefore, application-level timeouts alone only guarantee the caller stops waiting on schedule. To cut ongoing work, configure HTTP client/SDK timeouts, use cancellation-aware reactive APIs, close streams or connections, and propagate cancellation signals to child tasks.

## 3. Using an Overall Deadline Across the Pipeline

Create a single deadline when the request begins. Each stage derives its remaining time from that deadline and bounds itself by the smaller value.

```text
remaining_time = overall_deadline - current_time

stage_timeout = min(stage_budget, remaining_time)
```

Illustrative budget for a request with an 8-second cap:

| Stage | Target Budget |
|---|---:|
| Authentication and query preparation | 400 ms |
| Query embedding | 500 ms |
| Retrieval | 800 ms |
| Reranking | 700 ms |
| Context assembly | 300 ms |
| Generation | 4,200 ms |
| Citation validation | 500 ms |
| Buffer and response return | 600 ms |
| **Total** | **8,000 ms** |

This table only illustrates budget allocation. Real numbers must reflect latency distributions, SLAs, models, vector stores, context sizes, and system load. Some integrations perform embedding inside the vector search operation, so those two stages cannot always be separated into two distinct calls.

### 3.1. Use a Monotonic Clock

To measure elapsed time, use a monotonic clock like `System.nanoTime()`, never a wall-clock time like `LocalDateTime.now()`. System clocks can jump due to time synchronization or configuration changes, making them unsuitable for remaining-duration math.

Example of an application-defined deadline object:

```java
public record RequestDeadline(long expiresAtNanos) {

    public static RequestDeadline after(Duration budget) {
        return new RequestDeadline(
                System.nanoTime() + budget.toNanos());
    }

    public Duration remaining() {
        long nanos = expiresAtNanos - System.nanoTime();

        if (nanos <= 0) {
            return Duration.ZERO;
        }

        return Duration.ofNanos(nanos);
    }

    public boolean isExpired() {
        return expiresAtNanos - System.nanoTime() <= 0;
    }

    public Duration limit(Duration stageBudget) {
        Duration remaining = remaining();

        if (remaining.isZero()) {
            return Duration.ZERO;
        }

        return stageBudget.compareTo(remaining) < 0
                ? stageBudget
                : remaining;
    }
}
```

This is an illustrative application type. Store the deadline in the request context or pass it explicitly across services. Never create a fresh deadline at each stage, or total execution time can breach the original SLA.

### 3.2. Subtract Elapsed Time and Reserve a Buffer

If a request has 2 seconds left while generation normally takes 3 seconds, do not start generation hoping it finishes in time. Return a deadline-exceeded status, return a verified partial result if policy permits, or switch to a smaller-budget fallback.

Always reserve time for:

- Authentication and permission checks before calling expensive services.
- Citation and output format validation.
- Minimal telemetry recording.
- Closing streams, connections, and resources.
- Serializing and sending the response.

Do not spend the entire deadline on generation. If no time remains for citation verification, the application might generate an answer yet must not return it as a verified result.

## 4. Setting Per-Stage Timeouts

Timeouts belong on the layer owning the operation and on the underlying transport whenever possible. An application timeout does not replace network connection timeouts.

### 4.1. HTTP Client or SDK Timeouts

When calling an embedding provider, chat model, reranker, or vector service over HTTP, configure:

- **Connection-pool acquisition timeout:** time waiting to borrow a connection from the pool.
- **Connect timeout:** time to establish a TCP/TLS connection.
- **Response timeout:** time waiting for a response as defined by the client.
- **Read timeout:** time waiting for the next read payload or read operation.
- **Write timeout:** time to write the request.
- **Request/call timeout:** total cap for a single call if supported by the client.

Exact semantics and configuration vary across Reactor Netty, JDK HttpClient, Apache HttpClient, and vendor SDKs. With streaming, response/read timeouts may apply to idle gaps between chunks rather than total stream duration. Read the transport documentation and verify with integration tests.

### 4.2. Stage Orchestration Timeouts

At the pipeline layer, cap each stage so steps do not overrun expected budgets. For example, retrieval may have an 800 ms budget even if the vector store client configures a longer response timeout for other use cases.

Orchestration timeouts protect the request SLA. Transport timeouts ensure network operations actually terminate or release resources earlier. Coordinate both.

### 4.3. Server and Gateway Timeouts

Multiple tiers may enforce independent timeouts:

- Browser or mobile client.
- API gateway / load balancer.
- Ingress / reverse proxy.
- Servlet container or WebFlux server.
- Application service.
- HTTP client calling providers.
- Provider or vector database.

Design so the application can finish gracefully before the gateway closes the connection. If the gateway timeout is shorter than the application deadline, clients receive gateway errors while the application keeps working. If the client timeout is shorter than the server's, the application should detect the disconnect and cancel work when possible.

## 5. Propagating Cancellation Through the Pipeline

When a request is canceled, do not merely stop sending the response. Propagate cancellation to active stages and prevent subsequent stages from starting.

Common cancellation sources:

- User clicks a cancel button.
- Client closes the tab or drops the connection.
- Gateway closes the request.
- Overall deadline expires.
- Administrator or operations system cancels the task.
- A newer request supersedes an older one in an interactive flow.
- Application shuts down or loses a required resource.

The cancellation flow can be illustrated as:

```mermaid
flowchart TD
    A["Request running"] --> B{"Cancellation or deadline?"}
    B -- "No" --> C["Continue current stage"]
    C --> B
    B -- "Yes" --> D["Mark request cancelled"]
    D --> E["Do not start new stages"]
    E --> F["Cancel publisher/future or close stream"]
    F --> G["Cancel query/HTTP call if supported"]
    G --> H["Release resources and record telemetry"]
    H --> I["Finish with appropriate status"]
```

Use a request-specific cancellation context or token. Never store this token as a global mutable variable or shared field in a singleton bean. Each request needs independent cancellation state so one user cannot accidentally cancel another's work.

### 5.1. Do Not Start Later Stages After Cancellation

Before launching an expensive operation, check the deadline and cancellation flag. For example, if retrieval timed out, do not proceed to call the reranker or chat model with an empty list just to finish the pipeline.

Cleanup must run even when canceled: stop timers, release semaphores, close response bodies, remove queued tasks if not yet started, and log terminal state. Cleanup should be fast and never wait on another external service.

### 5.2. Cancellation Is Best-Effort

Issuing a cancellation does not guarantee a remote server stopped processing. For example:

- `Future.cancel(true)` requests cancellation and can interrupt the running thread, but only works if the task and underlying library respond to interruption.
- Canceling a Reactor subscription propagates a cancel signal upstream, but the source must support cancellation to actually halt.
- Closing an HTTP response or connection stops client reads; the provider may still have received and kept processing the request.
- Canceling a query may require a database driver or service-specific cancel API.

Therefore, combine cancellation with transport timeouts, resource caps, and reconciliation mechanisms. Do not report that a provider stopped processing if you only know the application stopped waiting.

## 6. Handling Synchronous Operations and Thread Interruption

Some Spring AI or integration APIs are synchronous, such as `VectorStore.similaritySearch(...)` or `ChatClient.call()`. If such an operation blocks a thread, run it on an appropriate executor and configure timeouts on the underlying I/O client.

Blocking work can be wrapped in Reactor:

```java
Mono<List<Document>> retrieval =
        Mono.fromCallable(() ->
                    vectorStore.similaritySearch(searchRequest))
            .subscribeOn(Schedulers.boundedElastic())
            .timeout(Duration.ofMillis(800));
```

This illustrates bounding wait time in a reactive pipeline. Timing out or canceling the publisher does not guarantee an already-started blocking call stops immediately. The task may keep running if the driver or HTTP client ignores interruption/cancellation. Therefore:

- Configure connect/read/response timeouts on the real client.
- Use bounded pools; avoid unbounded thread creation.
- Never run blocking I/O on the WebFlux event loop.
- Cap concurrent blocking tasks via bulkheads/semaphores.
- Monitor tasks still running after callers timed out.
- Prefer genuinely reactive or async integration APIs when stronger cancellation is needed.

### 6.1. Never Swallow Interruption

If code catches `InterruptedException`, preserve the interrupt flag or propagate an exception upward. Example:

```java
try {
    return blockingOperation();
}
catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new CancellationException(
            "Request processing was interrupted");
}
```

Never catch the exception and proceed to later stages as if the request were still healthy. Restoring the interrupt flag lets upper layers recognize the thread was signaled to stop.

## 7. Using Reactive Cancellation with Spring AI

In WebFlux and reactive APIs, cancellation is represented via Reactive Streams signals. When a subscriber cancels its subscription, cancellation propagates upstream through the publisher chain toward the data source.

With Spring AI, chat calls can stream via `ChatClient`:

```java
Flux<String> tokenStream = chatClient.prompt()
        .user(prompt)
        .stream()
        .content();
```

When a controller returns the publisher directly to WebFlux, client disconnect triggers subscription cancellation. Avoid calling `subscribe()` inside a service just to drive the pipeline independently of the request subscription. Doing so severs natural cancellation propagation and creates orphan work.

You can apply timeouts waiting for tokens or idle gaps:

```java
Flux<String> guardedStream = tokenStream
        .timeout(Duration.ofSeconds(4))
        .doFinally(signalType -> {
            // Record COMPLETE, ERROR, or CANCEL.
            // Release request-owned resources.
        });
```

With `Flux`, an inter-signal timeout detects streams that go silent for too long; it does not cap total stream duration. Overall deadlines must be managed separately at the request level and cancel the subscription when expired. To distinguish overall timeout from client cancellation, record the cancellation cause in the request context or orchestration state.

### 7.1. Distinguishing Time-to-First-Token from Inter-Token Timeout

For streaming generation, at least three timing boundaries matter:

- **Time to first token (TTFT):** from invoking the model to receiving the first token.
- **Inter-token idle timeout:** maximum allowed gap between two consecutive tokens.
- **Total generation deadline:** cap on total generation or overall request duration.

A model might take a while before emitting the first token and then stream steadily, or emit the first token fast and stall mid-stream. A single timeout cannot capture both patterns.

Configure TTFT and idle timeouts separately while enforcing the overall deadline. When the overall deadline expires, cancel the stream even if tokens are still flowing steadily.

### 7.2. Never Treat a Canceled Stream as a Complete Answer

If the user disconnects or the deadline expires mid-generation, emitted content may be partial. Do not cache it as a complete answer, do not mark the task successful, and do not emit final citations if validation has not run.

If the product supports partial outputs, clearly mark status as `PARTIAL`, store stop-reason metadata, and never claim final checks passed.

## 8. Combining Stage Timeouts with Pipeline Deadlines

The following example shows each stage taking the minimum of its own budget and remaining deadline time. The orchestration interfaces are application-defined; the snippet focuses on organizing deadlines and timeouts.

```java
public Mono<RagAnswer> answer(
        String question,
        RequestDeadline deadline) {

    return Mono.defer(() -> {
        Duration remaining = deadline.remaining();

        if (remaining.isZero()) {
            return Mono.error(
                    new TimeoutException("Request deadline exceeded"));
        }

        return Mono.defer(() -> preprocess(question, deadline))
                .flatMap(prepared ->
                        retrieve(prepared, deadline))
                .flatMap(evidence ->
                        rerank(evidence, deadline))
                .flatMap(context ->
                        generate(context, deadline))
                .flatMap(answer ->
                        validateCitations(answer, deadline))
                .timeout(remaining);
    });
}

private Mono<PreparedQuery> preprocess(
        String question,
        RequestDeadline deadline) {

    return Mono.defer(() ->
            preprocessor.prepare(question)
                    .timeout(deadline.limit(
                            Duration.ofMillis(300))));
}

private Mono<List<Document>> retrieve(
        PreparedQuery query,
        RequestDeadline deadline) {

    return Mono.defer(() ->
            retriever.retrieve(query)
                    .timeout(deadline.limit(
                            Duration.ofMillis(800))));
}

private Mono<RankedEvidence> rerank(
        List<Document> documents,
        RequestDeadline deadline) {

    return Mono.defer(() ->
            reranker.rerank(documents)
                    .timeout(deadline.limit(
                            Duration.ofMillis(700))));
}
```

This is an architectural illustration, not fixed Spring AI API signatures. Services are assumed to return publishers. Wrap synchronous calls on an appropriate executor as shown earlier and configure real I/O timeouts.

In production code, wrap timeout errors with the failing stage name so telemetry and fallback policies can distinguish them. In addition to per-stage timeouts, create the overall deadline once at ingress and pass it throughout. When a stage times out, the pipeline must decide whether to halt, retry within remaining budget, or apply a bounded fallback.

### 8.1. Avoid Computing Timeouts Too Early

If `deadline.remaining()` is evaluated while building the pipeline but subscription starts after a long queue delay, the timeout value will be stale. Use `Mono.defer(...)` or an equivalent mechanism to compute remaining time right when the stage actually starts.

Likewise, never start a new stage after the deadline expires. A publisher may be constructed eagerly yet execute I/O only on subscription; understand each API's execution timing to prevent work starting after the request has already ended.

## 9. Retries Must Stay Within the Deadline Budget

Retries can recover from transient network errors, HTTP 429s, or recoverable service errors, but retries must never push a request past its deadline.

Before every retry attempt:

1. Check that the request has not been canceled.
2. Compute remaining time.
3. Subtract expected backoff delay and buffers for subsequent steps.
4. Retry only if enough time remains for a meaningful attempt.
5. Cap retry count and use backoff with jitter.

For example, retrieval has an 800 ms maximum budget. Attempt one takes 500 ms and times out, leaving 300 ms. If backoff takes 200 ms, the next attempt gets only 100 ms. Retrying is likely pointless because the query probably cannot finish and no time remains for generation.

Never retry when:

- The client has canceled the request.
- The overall deadline has expired.
- Authentication or authorization failed.
- The request is invalid or filters have syntax errors.
- A business error is non-recoverable via retry.
- The provider does not support safe retries and risks double billing or duplicate side effects.

### 9.1. Retries Can Increase Model Costs

A chat model call timing out does not mean the provider never processed it. Re-sending the request can trigger two inferences and double billing. For operations with side effects, use idempotency keys or state reconciliation.

For streaming generation, retrying after tokens have already reached the client can duplicate text or splice two generations together. Only retry before emitting content or use a protocol with task IDs and well-defined resume semantics.

Never use retries to mask overly aggressive timeouts or saturated pools. Analyze p95/p99 latency, error rates, and system capacity first.

## 10. Handling Timeouts According to Product Policy

Not every timeout warrants the same response. Distinguish which stage timed out and how critical that stage is.

| Stage Timeout | Potentially Suitable Action |
|---|---|
| Query rewriting | Use original question if skipping rewriting remains safe |
| Embedding | Stop retrieval or use valid cached embeddings if available |
| Retrieval | Try an approved backup source within remaining budget |
| Reranking | Use initial retrieval ranking if quality policy allows |
| Context compression | Use selected uncompressed evidence if within token budget |
| Generation | Return timeout or clearly marked partial result; never pretend completion |
| Citation validation | Do not publish answer as verified; optionally return unverified status |
| Telemetry | Use non-blocking logs/metrics; never stall requests to flush logs |

Fallbacks must preserve security filters, versions, and scope. For example, a reranker timeout may permit falling back to initial vector ranks, never dropping tenant checks or injecting unverified documents into the prompt.

Never turn a timeout into empty retrieval. If the vector store times out, the application does not know whether matching documents exist. Report a technical error status so users and telemetry do not mistake an outage for an empty knowledge base.

## 11. Releasing Resources and Preventing Orphan Work

When a request ends due to success, error, timeout, or cancellation, clean up:

- Cancel unnecessary timers and scheduled tasks.
- Dispose subscriptions or cancel futures.
- Close response bodies, streams, and connections if required by the API.
- Release borrowed semaphores/permits.
- Remove queued tasks that have not started running.
- Drop references to request contexts or large payloads after completion.
- Record which stages stopped and which remote calls remain unconfirmed as stopped.

Use `doFinally` or equivalent cleanup hooks to cover all termination paths. Ensure cleanup is idempotent so running twice does not underflow permit counts or close already-released resources.

With blocking executors, monitor tasks still running after callers timed out. If that count climbs, client libraries may ignore interruption or transport timeouts may be misconfigured. Enlarging thread pools only delays the symptoms and can worsen overload.

## 12. Observing Timeouts and Cancellation

Every request needs a correlation ID and deadline linking logs from ingress to provider. Record:

- Request ID and endpoint type.
- Overall deadline and remaining time at the start of each stage.
- Stage name, start/end timestamps, and timeout budget.
- Outcome: `success`, `error`, `stage timeout`, `deadline exceeded`, or `cancelled`.
- Cancellation cause: client disconnect, user cancel, server deadline, shutdown, or superseded.
- Provider, model, vector store, and integration versions.
- Retry count, backoff duration, and attempt details.
- Token counts, TTFT, inter-token gaps, and generation duration.
- Tasks still running after caller timeout, when measurable.
- Final outcome: `complete`, `partial`, `failed`, or `cancelled`.

Useful metrics:

| Metric | Meaning |
|---|---|
| Request deadline exceeded rate | Fraction of requests exceeding overall deadline |
| Stage timeout rate | Timeout rate broken down by stage |
| Cancellation rate | Fraction of requests canceled |
| Client disconnect rate | Fraction of connections closed prior to completion |
| Orphan task count | Tasks still running after the request ended |
| Provider timeout rate | Timeout rate per provider |
| Retry amplification | Average attempts per request |
| TTFT | Time to first token |
| Inter-token gap | Interval between emitted tokens |
| Partial response rate | Fraction of generations stopping prior to completion |
| Resource saturation | Utilization of threads, connection pools, and semaphores |

Never log API keys, sensitive prompts, or document contents just to diagnose timeouts. Use IDs, stage names, models, durations, token counts, and statuses. Separate cancellation logs from error logs so cancellations do not skew quality rates or operational alerts.

## 13. Testing Timeouts and Cancellation

Do not merely assert that an endpoint returns an error after some delay. Verify that underlying tasks halt, subsequent stages do not start, and resources are freed.

### 13.1. Unit Testing Orchestration

Use fake services with controllable completion times:

- Preprocessor returns immediately.
- Retriever deliberately exceeds its stage budget.
- Verify reranker is never called after retrieval times out.
- Verify generation cancels when overall deadline expires.
- Verify citation validator never runs if generation fails.
- Verify cleanup runs across success, error, timeout, and cancel paths.

### 13.2. Reactive Tests

For Reactor pipelines, use `StepVerifier` with virtual time to test timeouts, delays, retries, and cancellation without waiting in real time during unit tests. Add integration tests with real HTTP clients to verify connect/read/response timeouts and connection closing behavior.

Inspect terminal signals:

- `ON_COMPLETE`: pipeline completed normally.
- `ON_ERROR`: pipeline terminated with an error.
- `CANCEL`: subscriber canceled the subscription.

Do not equate `CANCEL` with `ON_ERROR`. A client disconnect can produce a cancellation without representing a business error.

### 13.3. Testing Streaming and Client Disconnects

- Client receives the first token, then closes the connection.
- Model fails to emit the first token within the TTFT budget.
- Model stalls mid-stream longer than the idle timeout.
- Stream exceeds the overall deadline even while still emitting tokens steadily.
- Deadline expires before citation validation finishes.
- Remote call continues after client cancellation and is recorded accurately.

Across these cases, verify the publisher is canceled, the response stream closes, subsequent stages do not run, and partial content is never cached as a complete answer.

### 13.4. Load and Fault Testing

Run concurrent load tests with a slow vector store or slow model provider. Watch connection pools, `boundedElastic` schedulers, semaphores, and orphan task counts. A timeout that behaves well for a single request can still exhaust pools when many requests wait concurrently without concurrency bounds.

## 14. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Each stage creates a fresh timeout unrelated to the overall deadline | Total request breaches SLA | Use one end-to-end deadline |
| Setting timeouts only at the gateway | Server-side tasks keep running | Propagate cancellation and configure transport timeouts |
| Assuming `Future.cancel(true)` stops all I/O | Threads or remote calls keep running | Verify interruption support and client cancellation |
| Wrapping blocking calls in Reactor and assuming full reactivity | Timeouts may only unblock the caller | Use proper executors and HTTP/SDK timeouts |
| Running blocking I/O on the event loop | Blocks unrelated requests | Use reactive APIs or bounded elastic/executors |
| Calling `subscribe()` to detach pipeline from request | Loses cancellation and deadline context | Return publishers to callers |
| Retrying after client disconnect | Wastes load and cost unnecessarily | Skip retries once cancellation occurs |
| Retrying generation after tokens were emitted | Duplicated or spliced answers | Retry only before streaming starts or use a resume protocol |
| Converting timeouts into empty result lists | Confuses technical failures with no-evidence | Keep a dedicated timeout status |
| Spending the whole deadline on generation | No time left to verify citations | Reserve budget for validation and response |
| Not tracking orphan tasks | Overload grows even though clients timed out | Measure lingering tasks and tune transport/pools |

## 15. Practical Implementation Sequence

Implement in this order:

1. Define end-to-end SLAs per request type, covering both streaming and non-streaming.
2. Measure p50, p95, and p99 latency per stage under realistic load.
3. Create the overall deadline once at ingress and pass it via the request context.
4. Allocate dedicated budgets for preprocessing, embedding, retrieval, reranking, generation, and validation.
5. Configure connection, pool acquisition, response/read, and request timeouts on every client/SDK.
6. Use reactive cancellation or async APIs wherever possible; isolate blocking calls on bounded executors.
7. When clients disconnect or deadlines expire, cancel active stages and block new stages from starting.
8. Bound retries by remaining time, attempt limits, and idempotency.
9. Distinguish timeout, cancellation, no-evidence, and technical failures in response statuses.
10. Monitor orphan tasks, stage timeouts, TTFT, retry amplification, and resource utilization after rollout.

## 16. Production Readiness Checklist for Timeouts

- [ ] Every request has a single overall deadline.
- [ ] Deadlines use a monotonic clock and propagate through the entire pipeline.
- [ ] Each stage has a budget bounded by remaining time.
- [ ] Buffer time is reserved for citation validation, cleanup, and response delivery.
- [ ] HTTP clients/SDKs configure appropriate connect and response timeouts.
- [ ] Blocking I/O never runs on the event loop.
- [ ] Cancellation propagates to publishers, futures, or child tasks.
- [ ] Verified whether cancellation actually halts I/O or only stops the caller.
- [ ] Client disconnects do not leave the pipeline running uselessly.
- [ ] Retries are bounded by the deadline and never execute after cancellation.
- [ ] Timeouts are never misclassified as empty retrieval.
- [ ] Interrupted streams are never marked as complete answers.
- [ ] Dedicated metrics exist for stage timeouts, cancellations, and orphan tasks.
- [ ] Unit, reactive, and integration tests cover timeouts and disconnects.

In RAG, timeouts and cancellation are core reliability design, not mere HTTP tuning. An overall deadline keeps requests within SLA; stage timeouts protect each service's budget; cancellation halts work that is no longer needed. When combined with transport limits, controlled retries, and per-stage telemetry, Spring AI applications respond on time, curb orphan work, and avoid wasted spend on calls that no longer matter.
