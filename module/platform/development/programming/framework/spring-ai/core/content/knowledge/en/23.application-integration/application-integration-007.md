# Chaining Sequential Calls or Bounded Parallel Execution

A real-world AI feature often involves multiple steps rather than a single model call. For example, a case-processing pipeline may extract data, check consistency, classify the request, and finally generate a summary. Some steps depend on the previous step's result and must run sequentially; other independent steps can run in parallel to reduce latency.

In Spring AI, an application can compose `ChatClient` or `ChatModel` calls with Reactor (`Mono`, `Flux`) and operators such as `flatMap`, `concatMap`, `zip`, and `flatMapSequential`. However, parallel execution does not mean unbounded concurrency. Providers impose rate limits, quotas, and connection limits; the application must enforce concurrency bounds, timeouts, budgets, and error policies across the entire workflow.

This lesson explains how to design a dependency graph, run dependent steps sequentially, coordinate independent steps in bounded parallel execution, aggregate results, handle errors/cancellation, and test multi-call workflows.

## Learning Objectives

After this lesson, you will be able to:

- Break an AI workflow into steps and dependency relationships.
- Choose sequential or parallel composition based on the dependency graph.
- Use `flatMap` to chain steps that depend on earlier results.
- Use `Mono.zip` to coordinate independent calls.
- Use `concatMap`, concurrency-bounded `flatMap`, and `flatMapSequential` for lists of tasks.
- Wrap blocking `ChatClient.call()` invocations on the proper scheduler.
- Bound concurrency, request rates, token budgets, and total workflow duration.
- Handle per-branch errors, timeouts, cancellation, and partial results.
- Test workflow ordering, concurrency, errors, and cost.

## 1. Analyze the Workflow Before Writing Code

Start by identifying what input each step needs and what output it produces. Consider a ticket-processing workflow:

1. Normalize the ticket text.
2. Classify the topic.
3. Extract entities such as order IDs and dates.
4. Assess priority based on classification and extracted entities.
5. Generate a summary for the support agent.

In this example, steps 2 and 3 only need the ticket text, so they can run in parallel. Step 4 requires both results, so it must wait. Step 5 may depend on the priority assessment.

```mermaid
flowchart TD
    A[Ticket input] --> B[Normalize]
    B --> C[Classify]
    B --> D[Extract entities]
    C --> E[Assess priority]
    D --> E
    E --> F[Generate summary]
    F --> G[Validate and return]
```

### Distinguishing Dependencies from Desired Ordering

Two steps can run in parallel if:

- Neither needs the other's output.
- They do not write to the same unsynchronized mutable state.
- They are independent in terms of permissions, data, and side effects.
- Provider budgets allow concurrent calls.

Two steps must run sequentially if the second needs the first's output or if side effects must happen in a strict order. Do not parallelize steps merely because they can be written as two methods.

### Describing Each Step with a Clear Contract

For each step, specify:

| Property | Question |
|---|---|
| Input | What data does the step receive? Does it need a prior step's output? |
| Output | What type does it return? Does it have a fixed schema? |
| Model | Does it use `ChatClient`, `ChatModel`, or another abstraction? |
| Side effects | Does it write to a database, call tools, or trigger external actions? |
| Timeout | What is the maximum duration for this step? |
| Budget | What are the maximum tokens, calls, and cost? |
| Failure policy | Does a failure abort the entire workflow or only mark that branch failed? |

Typed contracts help orchestration manage data flow between steps and reduce passing unstructured strings throughout the workflow.

## 2. Chaining Dependent Calls Sequentially

When a later step needs the output of an earlier step, use `flatMap` to create the next publisher from the received result. `flatMap` does not block a thread waiting; it composes publishers asynchronously.

Example: extract facts first, then use the extracted data to produce an assessment:

```java
public Mono<CaseAssessment> assessCase(String documentText) {
    return extractCaseFacts(documentText)
        .flatMap(facts -> evaluateCase(facts));
}
```

In this example, `evaluateCase(...)` is invoked only after `extractCaseFacts(...)` emits a result. If the first step errors, the next step does not run unless explicitly handled.

### Implementing a Blocking ChatClient Step

`ChatClient.call()` is a synchronous API. When placing it inside a reactive pipeline, never run it directly on an event-loop thread. Wrap the call in `Mono.fromCallable(...)` and schedule it onto `Schedulers.boundedElastic()`:

```java
private Mono<CaseFacts> extractCaseFacts(String documentText) {
    return Mono.fromCallable(() -> chatClient.prompt()
            .system("Extract facts only; do not speculate.")
            .user(documentText)
            .call()
            .entity(CaseFacts.class))
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(Duration.ofSeconds(30));
}

private Mono<CaseAssessment> evaluateCase(CaseFacts facts) {
    return Mono.fromCallable(() -> assessmentClient.prompt()
            .user(user -> user.text("Evaluate the following case: {facts}")
                .param("facts", facts.toString()))
            .call()
            .entity(CaseAssessment.class))
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(Duration.ofSeconds(30));
}
```

`CaseFacts` and `CaseAssessment` are application-defined record types. The example uses `.entity(...)` to illustrate structured output; validate the converted object afterward. `boundedElastic` is intended for bounded blocking work; do not create a new scheduler per request.

### Chaining Multiple Steps with `flatMap`

```java
public Mono<CaseSummary> processCase(String documentText) {
    return extractCaseFacts(documentText)
        .flatMap(facts -> evaluateCase(facts)
            .map(assessment -> new CaseContext(facts, assessment)))
        .flatMap(context -> generateCaseSummary(context))
        .map(this::validateSummary);
}
```

Each step begins only after the preceding step completes. An intermediate type `CaseContext` preserves structured data without manual JSON or string concatenation.

### When to Use `concatMap`?

If you have a stream of items and each item must be processed one at a time in order, `concatMap` preserves ordering and runs only one inner publisher at a time:

```java
Flux<ProcessedDocument> processInOrder(Flux<DocumentInput> documents) {
    return documents.concatMap(document -> processDocument(document));
}
```

Use `concatMap` when ordering matters, when steps have sequential side effects, or when only one task should be active in the pipeline. If items are independent and can execute concurrently, consider `flatMap` with a concurrency cap.

## 3. Running Independent Calls in Parallel with `Mono.zip`

When multiple tasks share an input and do not depend on one another's results, create separate `Mono` instances and combine them with `Mono.zip`.

Example analyzing a ticket with two independent tasks:

```java
public Mono<TicketAnalysis> analyzeTicket(String text) {
    Mono<SentimentResult> sentiment = analyzeSentiment(text);
    Mono<EntityResult> entities = extractEntities(text);

    return Mono.zip(sentiment, entities)
        .map(tuple -> new TicketAnalysis(
            tuple.getT1(),
            tuple.getT2()
        ));
}
```

`Mono.zip` subscribes to the source publishers when the downstream subscriber subscribes to the zipped publisher. If the sources are cold publishers such as `Mono.fromCallable`, the calls start on subscription and can progress concurrently. Never call `.block()` before passing publishers to `zip`, or each call will run synchronously before composition even happens.

### Two-Branch Example Using ChatClient

```java
private Mono<SentimentResult> analyzeSentiment(String text) {
    return Mono.fromCallable(() -> sentimentClient.prompt()
            .user(text)
            .call()
            .entity(SentimentResult.class))
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(Duration.ofSeconds(20));
}

private Mono<EntityResult> extractEntities(String text) {
    return Mono.fromCallable(() -> entityClient.prompt()
            .user(text)
            .call()
            .entity(EntityResult.class))
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(Duration.ofSeconds(20));
}
```

The two branches can use different models or the same provider with different profiles. Account for combined concurrency and quota on the provider, since two independent calls still consume two requests.

### `zip` Does Not Automatically Preserve Every Error

By default, if one source in `Mono.zip` errors, the combined publisher emits an error immediately and cancels the remaining sources. This fail-fast behavior is useful when a complete result is required. If you want all branches to finish before aggregating errors, consider `Mono.zipDelayError`.

If individual branches may fail independently while the workflow still returns partial results, represent each branch's status in an explicit type rather than swallowing errors and substituting fake values.

## 4. Handling Per-Branch Errors for Partial Results

A workflow may tolerate missing part of the information. For example, ticket analysis might still return sentiment if entity extraction fails. Each branch can wrap its outcome in a type representing success or failure:

```java
public record BranchResult<T>(T value, String errorCode) {
    public boolean succeeded() {
        return errorCode == null;
    }
}

private <T> Mono<BranchResult<T>> capture(Mono<T> source) {
    return source
        .map(value -> new BranchResult<>(value, null))
        .onErrorResume(error -> Mono.just(
            new BranchResult<>(null, classifyError(error))));
}
```

Then compose them:

```java
public Mono<TicketAnalysis> analyzeWithPartialResults(String text) {
    return Mono.zip(
        capture(analyzeSentiment(text)),
        capture(extractEntities(text))
    ).map(tuple -> new TicketAnalysis(
        tuple.getT1(),
        tuple.getT2()
    ));
}
```

In this example, `TicketAnalysis` should declare fields of type `BranchResult<SentimentResult>` and `BranchResult<EntityResult>`. Never return raw exception messages to clients; `classifyError(...)` should map failures to stable error codes without secrets or sensitive data.

Not every branch should permit partial results. If an authorization check, mandatory moderation step, or data validation branch fails, the workflow may need to abort. That decision belongs to the use case's policy.

## 5. Processing Lists with Bounded Concurrency

When processing many documents, do not fire off every model call at once by building an unbounded list of active publishers. `flatMap` accepts a concurrency parameter to limit active inner publishers.

```java
public Flux<DocumentSummary> summarizeDocuments(
        Flux<DocumentInput> documents) {
    return documents.flatMap(
        document -> summarizeDocument(document),
        4
    );
}
```

Here, at most four inner publishers are subscribed to concurrently within this operator. The value `4` is just an example; tune it based on provider limits, scheduler capacity, budget, and task characteristics.

### Preserving Output Order with `flatMapSequential`

`flatMap` allows results to complete in any order. If you want concurrency while emitting results in input order, use `flatMapSequential`:

```java
public Flux<DocumentSummary> summarizeInInputOrder(
        Flux<DocumentInput> documents) {
    return documents.flatMapSequential(
        document -> summarizeDocument(document),
        4
    );
}
```

Inner publishers still run concurrently, while emissions are ordered to match the source sequence. If one document takes a long time, results from later documents wait in a buffer until earlier items are emitted. Thus, preserving order can increase buffering and observed latency.

### Choosing the Operator Based on Requirements

| Operator | Concurrency | Output Ordering | When to Use |
|---|---|---|---|
| `concatMap` | 1 inner at a time | Preserves order | Sequential dependencies or ordered side effects |
| `flatMap(mapper, n)` | Up to `n` inner | May reorder | Independent tasks prioritizing throughput |
| `flatMapSequential(mapper, n)` | Up to `n` inner | Preserves source order | Need concurrency with ordered outputs |
| `Mono.zip` | Independent sources subscribed together | Tuple in declared positions | Combining a fixed set of branches |

## 6. Concurrency Limits vs. Rate Limits

Concurrency limits the number of requests executing at the same instant. Rate limits cap the number of requests over a time window. These two limits are distinct.

For example, a concurrency of 4 can still exceed 60 requests/minute if each request finishes very quickly and the source continuously emits items. Conversely, a rate limit of 60 requests/minute does not stop four slow requests from running at the same time.

Systems commonly combine:

- **Concurrency limit**: caps active in-flight requests.
- **Rate limiter**: caps requests/second or requests/minute per provider.
- **Token budget**: caps input/output tokens per request, tenant, or day.
- **Cost budget**: caps projected and actual spend.
- **Queue bound**: caps pending tasks waiting for execution.
- **Deadline**: caps total workflow duration.

Enforce limits at the right layer. Across multiple application instances, an in-JVM semaphore only limits that instance's concurrency; cluster-wide quotas require distributed coordination or gateway/provider enforcement.

## 7. Building an Orchestrator in Spring Boot

Keep orchestration separate from controllers. The controller receives requests, authenticates, and returns the publisher; the service composes steps and applies policies.

```java
@Service
public class TicketOrchestrator {
    private final ChatClient sentimentClient;
    private final ChatClient extractionClient;
    private final ChatClient summaryClient;

    public TicketOrchestrator(
            @Qualifier("sentimentChatClient") ChatClient sentimentClient,
            @Qualifier("extractionChatClient") ChatClient extractionClient,
            @Qualifier("summaryChatClient") ChatClient summaryClient) {
        this.sentimentClient = sentimentClient;
        this.extractionClient = extractionClient;
        this.summaryClient = summaryClient;
    }

    public Mono<TicketReport> process(String ticketText) {
        Mono<SentimentResult> sentiment = callSentiment(ticketText);
        Mono<EntityResult> entities = callExtraction(ticketText);

        return Mono.zip(sentiment, entities)
            .flatMap(tuple -> callSummary(
                ticketText,
                tuple.getT1(),
                tuple.getT2()))
            .timeout(Duration.ofSeconds(60));
    }

    private Mono<SentimentResult> callSentiment(String text) {
        return Mono.fromCallable(() -> sentimentClient.prompt()
                .user(text)
                .call()
                .entity(SentimentResult.class))
            .subscribeOn(Schedulers.boundedElastic())
            .timeout(Duration.ofSeconds(20));
    }

    private Mono<EntityResult> callExtraction(String text) {
        return Mono.fromCallable(() -> extractionClient.prompt()
                .user(text)
                .call()
                .entity(EntityResult.class))
            .subscribeOn(Schedulers.boundedElastic())
            .timeout(Duration.ofSeconds(20));
    }

    private Mono<TicketReport> callSummary(
            String text,
            SentimentResult sentiment,
            EntityResult entities) {
        return Mono.fromCallable(() -> summaryClient.prompt()
                .user(user -> user.text("""
                    Ticket:
                    {text}
                    Sentiment: {sentiment}
                    Entities: {entities}
                    """)
                    .param("text", text)
                    .param("sentiment", sentiment.toString())
                    .param("entities", entities.toString()))
                .call()
                .entity(TicketReport.class))
            .subscribeOn(Schedulers.boundedElastic())
            .timeout(Duration.ofSeconds(25));
    }
}
```

This is an illustrative skeleton; declare the output records, validate each result, and replace `toString()` with controlled serialization/context formatting for complex objects. Never pass arbitrary objects into prompts without bounding size and filtering sensitive fields.

A WebFlux controller can return `Mono` directly:

```java
@PostMapping("/tickets/analyze")
public Mono<TicketReport> analyze(@RequestBody TicketRequest request) {
    return orchestrator.process(request.text());
}
```

Never call `.block()` inside a WebFlux controller. If your application uses Spring MVC, understand how the framework adapts reactive return types and avoid launching fire-and-forget subscriptions.

## 8. Using Streaming in Multi-Step Workflows

Some steps can stream, such as a final step that generates an answer incrementally. Prior analysis steps usually need complete results before deciding the next step.

Example: run two independent analysis steps, then stream the final explanation:

```java
public Flux<String> streamReport(String input) {
    Mono<SentimentResult> sentiment = callSentiment(input);
    Mono<EntityResult> entities = callExtraction(input);

    return Mono.zip(sentiment, entities)
        .flatMapMany(tuple -> summaryClient.prompt()
            .user(buildSummaryPrompt(input, tuple.getT1(), tuple.getT2()))
            .stream()
            .content());
}
```

`flatMapMany` transitions from the combined `Mono` to a streaming `Flux`. Subscriber cancellation propagates upstream and cancels the final stream; for in-flight blocking steps, stopping provider calls depends on interrupt support and the adapter/transport. Do not assume Reactor cancellation always halts remote provider generation immediately.

If the client disconnects before the two analysis branches finish, the subscriber cancels the pipeline. Ensure source publishers support cancellation and never call `subscribe()` inside the service, or the work will detach from the HTTP request lifecycle.

## 9. Per-Step Timeouts and Overall Workflow Deadlines

Per-step timeouts and overall deadlines serve different purposes:

- **Per-step timeout** bounds a single provider call.
- **Workflow deadline** bounds total time from start to final result.
- **Queue timeout** bounds time spent waiting for a concurrency slot.
- **Provider timeout** bounds connect/read operations in the HTTP client or SDK.

For example, three steps each with a 30-second timeout should not be allowed to run for 90 seconds if the SLA is 45 seconds. Set an overall deadline and propagate remaining time budgets to downstream steps if strict control is required.

```java
return firstStep(input)
    .flatMap(this::secondStep)
    .flatMap(this::thirdStep)
    .timeout(Duration.ofSeconds(45));
```

The outer timeout cancels upstream when the deadline expires. However, for blocking calls already sent to a provider, thread interruption does not guarantee remote generation stops. Configure timeouts at the HTTP client/SDK level and verify adapter cancellation behavior.

## 10. Cancellation and Subscription Ownership

In WebFlux, returning `Mono`/`Flux` lets the framework tie subscription lifecycle to the HTTP response. If the client disconnects, cancellation propagates through the pipeline.

Avoid this pattern in normal request-response flows:

```java
// Avoid: subscribing directly and detaching the workflow from the caller.
public void processInBackground(String text) {
    callSentiment(text)
        .flatMap(result -> callSummary(text, result))
        .subscribe();
}
```

If you genuinely need a background job independent of the client connection, design a proper job with an ID, state, persistence, timeouts, retries, and status/cancellation endpoints. Do not use a hidden `subscribe()` call to turn an HTTP request into an unmanaged background task.

In parallel `flatMap`, a downstream error or cancellation can cancel remaining inner publishers. This avoids wasted work, though how far the provider call stops depends on the adapter and transport. Any side effects already completed in one branch are not automatically rolled back by cancellation.

## 11. Side Effects and Cross-Step Consistency

Model calls usually produce text or structured outputs, yet workflows may also write to databases, update tickets, or invoke tools. There is no single ACID transaction spanning an AI provider and external systems.

Classify each step:

- **Pure/read-only**: classification, extraction, summarization; safe to retry if idempotency and cost are bounded.
- **Persist result**: writing results; requires idempotency keys and proper database transactions.
- **External side effect**: sending emails, issuing refunds, updating orders; requires authorization, confirmation, and duplicate-execution protection.

A safe pattern is completing analysis steps first, validating results, and only then executing side effects in a dedicated step. Never let model output trigger critical actions directly without policy checks and backend authorization.

### Sagas and Compensation

If a workflow performs multiple side effects, use a saga: record each completed step and define compensating actions for reversible steps. Not every action has clean compensation; a sent email, for example, cannot be reliably recalled. Design workflow states and manual remediation paths for non-recoverable failures.

### Idempotency

When retrying or handling client resubmissions, the same operation may trigger duplicate model calls and side effects. Use an operation ID/idempotency key to prevent duplicate writes or repeated actions. Distinguish business idempotency from caching model outputs: models can produce different outputs for identical inputs.

## 12. Limiting Concurrency by Provider and Tenant

A `flatMap(..., 4)` parameter only caps inner publishers inside that single operator. When many HTTP requests run concurrently, total calls to the provider can still grow much higher.

Manage concurrency at multiple levels:

- Per workflow: parallel branches within one task.
- Per application instance: active provider calls on one instance.
- Per provider/model: dedicated quotas and connection pools.
- Per tenant: fair-usage limits.
- Global: overall cap aligned with budget and capacity.

Use semaphores, bulkheads, rate limiters, or bounded queues. For cluster-wide limits, use distributed mechanisms or an API gateway; an in-JVM semaphore cannot coordinate across instances.

### Avoiding Unbounded Queues

If requests arrive faster than the provider can process them, queues grow and latency spikes. Configure queue bounds, maximum wait times, and rejection/backpressure policies. For batch workloads, route tasks into a durable job queue with workers instead of holding HTTP connections open indefinitely.

## 13. Managing Tokens and Costs at the Workflow Level

A multi-call workflow's total cost equals the sum of usage across every attempt, including failed branches or fallbacks if the provider processed the request. Track each call under an operation ID.

Cost-control techniques:

- Assign token budgets per step.
- Avoid resending full raw inputs when a downstream step only needs extracted facts.
- Pass typed intermediate results instead of repeating long documents.
- Cap the number of steps and iterations.
- Set a cost budget for the entire workflow.
- Trim context by relevance and cap output length.
- Fail fast when a mandatory validation step fails.

For instance, once the first step extracts `CaseFacts`, later steps only need the relevant fields instead of the full PDF text. This lowers token usage while requiring you to preserve provenance/accuracy of those facts.

## 14. Protecting Data Across Steps

When combining multiple models/providers, data may flow across multiple systems. Verify:

- Whether each provider is approved to handle that data classification.
- Whether personal data must be masked or stripped before specific steps.
- Whether fallbacks obey the same data residency and retention policies.
- Whether intermediate results contain secrets or cross-tenant data.
- Whether logs/traces capture sensitive prompts or responses.
- Whether tool calls and side effects are re-authorized by the backend.

Do not pass entire objects from earlier steps to every subsequent step by default. Create minimal DTOs, filter fields, and cap sizes. In multi-tenant systems, derive tenant scope from authenticated identity and propagate it strictly across the workflow.

## 15. Observing Multi-Call Workflows

Generate an operation ID for the workflow and individual spans for each step. Record:

- Workflow type, version, and operation ID.
- Step start/end times, status, and duration.
- Model/provider/profile selected for each step.
- Input/output token usage and cost when available.
- Current concurrency, queue wait time, and rate limits.
- Retries, fallbacks, timeouts, cancellations, and per-branch failures.
- Partial results and reasons a workflow did not complete fully.

Never use prompt text, user IDs, or operation IDs as high-cardinality metric labels. Use controlled logs/traces for detailed identifiers and keep metric labels to bounded sets such as task type, provider, outcome, and model profile.

### Distinguishing Branch Failures from Workflow Status

One branch might time out while the workflow still completes if policy allows partial results. Maintain two status levels:

- **Step status**: `SUCCEEDED`, `FAILED`, `TIMED_OUT`, `CANCELLED`, `SKIPPED`.
- **Workflow status**: `COMPLETED`, `COMPLETED_WITH_WARNINGS`, `FAILED`, `CANCELLED`, `TIMED_OUT`.

Workflow status must reflect business policy, not merely whether the Reactive publisher emitted `onComplete`.

## 16. Testing Orchestration

### Sequential Unit Tests

Use mock/fake publishers to verify the second step runs only after the first emits a value. Verify that when the first step errors under fail-fast policy, the second step is never invoked.

### Parallel Unit Tests

Use controllable publishers via `Sinks.One`, latches, or fake services to prove two independent branches are subscribed concurrently without waiting on each other. Avoid `Thread.sleep()` for ordering assertions since it causes flaky tests.

### Testing Concurrency Bounds

Feed a source with many items and have the inner publisher track maximum active concurrent tasks. Assert the peak never exceeds the configured concurrency limit. Test `flatMap`, `flatMapSequential`, and `concatMap` separately when ordering is a requirement.

### Testing Errors and Partial Results

- One branch failing in default `Mono.zip`.
- `zipDelayError` when waiting for all sources to finish.
- A branch wrapped in `BranchResult` fails while the workflow still aggregates results.
- A mandatory branch fails and causes the workflow to fail.
- Per-step timeout and overall workflow timeout.
- Cancellation terminating active branches at the publisher level.

### Integration Tests

Mock the provider or use a stub server to test serialization, options, timeouts, and HTTP errors. Do not depend on a live model for unit tests. For live-model evaluations, use synthetic data and strict cost caps.

### Testing Side Effects

Verify retries do not create duplicate records, tools do not execute twice, and compensation runs when a later step fails. Test cancellation after a side effect completes to confirm workflow status reflects reality.

## 17. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Running dependent steps in parallel | Operates on missing or out-of-order data | Chain dependencies with `flatMap` |
| Calling `block()` before `Mono.zip` | Calls run sequentially and block threads | Compose publishers and subscribe once at the boundary |
| Calling blocking `ChatClient` on the event loop | Stalls other requests | Wrap in `fromCallable` + `boundedElastic` or use a reactive API |
| Unbounded `flatMap` on large batches | Breaches rate limits/quotas and exhausts resources | Set concurrency, rate, and queue bounds |
| Using `flatMap` while assuming order is kept | Outputs may arrive out of order | Use `flatMapSequential` or `concatMap` |
| Swallowing all errors with default values | Fake values are treated as valid results | Use explicit partial-result types and statuses |
| Retrying non-idempotent side effects | Sends duplicate emails or repeats order updates | Enforce idempotency keys and workflow state |
| No overall deadline | Workflow exceeds SLA | Configure both overall deadlines and per-step timeouts |
| Calling `subscribe()` inside a service | Work detaches from caller lifecycle | Return `Mono`/`Flux` for the caller to compose |
| Tracking only final workflow errors | Hard to tell which branch failed | Trace every step and every attempt |

## 18. Workflow Design Process for Multi-Call Pipelines

When building a multi-step Spring AI feature, follow this sequence:

1. Draw the dependency graph and identify independent steps.
2. Define input/output DTOs for each step.
3. Choose models/clients matching each step's capabilities and data policies.
4. Use `flatMap` for dependent steps and `Mono.zip` for fixed independent branches.
5. Use `concatMap`, `flatMap(..., concurrency)`, or `flatMapSequential` for task lists.
6. Offload blocking calls onto an appropriate scheduler; never block the event loop.
7. Set concurrency limits, rate limits, queue bounds, token/cost budgets, and deadlines.
8. Identify mandatory vs. optional branches and how partial results are represented.
9. Isolate side effects, adding authorization, idempotency, and compensation where needed.
10. Propagate cancellation through the pipeline and manage cleanup.
11. Monitor operation/step statuses, usage, latency, retries, and errors.
12. Test dependencies, concurrency, ordering, failures, timeouts, cancellation, and side effects.

## Conclusion

Composing multiple AI calls effectively begins with a dependency graph. Use `flatMap` when a step depends on a prior result; use `Mono.zip` for a fixed group of independent calls; use `concatMap` when strict sequential ordering is required; and use bounded `flatMap`/`flatMapSequential` for task lists.

In Spring AI, pay special attention when placing synchronous `ChatClient.call()` inside a reactive pipeline: wrap it in `Mono.fromCallable` with an appropriate scheduler, or use the corresponding streaming/reactive API. Concurrency limits do not replace rate limits, quotas, or cost budgets. Finally, explicitly define per-branch errors, timeouts, cancellation, and side effects so workflows remain reliable, observable, and testable.
