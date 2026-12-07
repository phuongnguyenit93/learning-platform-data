# Parallel Branches, Merging Results, and Link Relationships

## Learning objectives

After completing this lesson, you will be able to:

- Design traces for an operation split into multiple parallel branches on the JVM.
- Preserve the orchestrating operation's `Context` when submitting work to an executor or `CompletableFuture`.
- Structure parent spans, branch spans, and merge spans to reflect actual execution relationships.
- Distinguish parent-child relationships from span links when work has multiple sources or runs asynchronously in a detached manner.
- Use `SpanBuilder.addLink` to connect related trace contexts.
- Handle timeouts, retries, task cancellation, and partial failures without distorting trace outcomes.
- Verify traces when multiple branches complete in different orders in a Java/Spring Boot application.

## 1. The fan-out and fan-in problem

A single business request often needs data from multiple sources. For example, when rendering an order details page, `order-service` might concurrently fetch inventory, pricing, promotions, and delivery history. Each call may run on its own thread, after which the application merges the results to build the response.

Two common phases occur:

- **Fan-out:** an orchestrating operation creates multiple independent work branches and dispatches them to run in parallel.
- **Fan-in:** the orchestrating operation waits for branches to complete, gathers results, and merges them into a combined outcome.

~~~text
                         order.request
                               |
                       order.enrich
                               |
              +----------------+----------------+
              |                |                |
              v                v                v
        inventory.fetch   pricing.quote   delivery.lookup
              |                |                |
              +----------------+----------------+
                               |
                         order.merge
                               |
                         HTTP response
~~~

This diagram illustrates three independent branches serving a single request. Overall completion time typically depends on the slowest branch if the application requires all results. If only partial data is needed, a merge policy may allow completing once enough branches finish.

In tracing, the goal is to represent:

- Which branches were spawned by which orchestrating operation.
- How long each branch took and how it ended.
- Which branches failed, timed out, or were cancelled.
- When merging began and what the final outcome was.
- Relationships to other traces if a branch was triggered by multiple independent sources.

## 2. Choosing a span model for parallel branches

If branches are created directly to serve an active orchestrating operation, the right model is usually one parent span with multiple child spans. Each child span describes one branch. They may run concurrently across multiple threads while belonging to the same trace.

Example:

~~~text
Trace T
  |
  +-- order.enrich                 (orchestrating span)
        |
        +-- inventory.fetch        (branch A)
        |
        +-- pricing.quote          (branch B)
        |
        +-- delivery.lookup        (branch C)
        |
        +-- order.merge            (merge)
~~~

The parent span must live long enough to encompass the lifecycle of the branches it orchestrates. If the parent span ends before branches finish, the trace can misrepresent overall duration and branches may continue executing after the originating business context has ended.

Do not create extra spans for every tiny helper call. Create spans for operationally meaningful units of work, such as dependency calls, significant computation, or a merge stage. Name spans after stable operations rather than embedding order IDs or per-request values into span names.

### 2.1. When to use parent-child relationships?

Use parent-child when:

- Branches are launched as part of the same orchestrating operation.
- A clear single parent `Context` exists at branch creation time.
- Branch lifecycles fall within the business scope of the parent operation.
- You want to view the branches in the same trace and compare execution timings.

Each child span has exactly one parent. If a branch has multiple independent triggering sources, parent-child alone cannot express every relationship. In such cases, consider span links.

## 3. Preserving Context when dispatching branches to an executor

In OpenTelemetry Java, the active `Context` is typically thread-bound. When work enters a thread pool, `Context` does not follow every `Executor` or callback automatically. Without capturing `Context` on the orchestrating thread, a branch span may become a root span or attach mistakenly to whatever `Context` happens to be on the worker thread.

Capture timing is critical:

1. Activate the orchestrating span.
2. Read the current `Context` within the orchestrating span's scope.
3. Pass that `Context` to each branch upon submission.
4. On the worker thread, create the branch span with the captured parent `Context`.
5. Activate the branch span's `Context` while executing the work.
6. Close the `Scope` and end the branch span in all cases.

~~~text
Request thread                         Worker pool

order.enrich span
      |
      | capture parent Context
      |
      +---- submit branch A ----------> inventory.fetch span
      |
      +---- submit branch B ----------> pricing.quote span
      |
      +---- submit branch C ----------> delivery.lookup span
      |
      | wait / merge
      v
order.merge span
~~~

The captured `Context` must belong to the current request. Never store a request `Context` in a static variable or share it across multiple requests.

## 4. Spawning parallel branches with CompletableFuture

The following example shows three parallel branches. Each branch receives the same parent `Context`, creates its own span, activates a `Context` holding that span, and ends its span in `finally`.

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.function.Supplier;

public class OrderEnrichment {
    private final Tracer tracer;
    private final Executor executor;
    private final InventoryClient inventoryClient;
    private final PricingClient pricingClient;
    private final DeliveryClient deliveryClient;

    public OrderEnrichment(
            Tracer tracer,
            Executor executor,
            InventoryClient inventoryClient,
            PricingClient pricingClient,
            DeliveryClient deliveryClient) {
        this.tracer = tracer;
        this.executor = executor;
        this.inventoryClient = inventoryClient;
        this.pricingClient = pricingClient;
        this.deliveryClient = deliveryClient;
    }

    public OrderView enrich(String orderId) {
        Span parent = tracer.spanBuilder("order.enrich").startSpan();

        try (Scope parentScope = parent.makeCurrent()) {
            Context parentContext = Context.current();

            CompletableFuture<Inventory> inventory =
                branch(parentContext, "inventory.fetch",
                    () -> inventoryClient.fetch(orderId));

            CompletableFuture<Price> price =
                branch(parentContext, "pricing.quote",
                    () -> pricingClient.quote(orderId));

            CompletableFuture<Delivery> delivery =
                branch(parentContext, "delivery.lookup",
                    () -> deliveryClient.lookup(orderId));

            try {
                CompletableFuture.allOf(inventory, price, delivery).join();

                Span merge = tracer.spanBuilder("order.merge").startSpan();
                try (Scope mergeScope = merge.makeCurrent()) {
                    return combine(
                        inventory.join(),
                        price.join(),
                        delivery.join()
                    );
                } catch (RuntimeException exception) {
                    merge.recordException(exception);
                    merge.setAttribute("error.type", exception.getClass().getName());
                    merge.setStatus(StatusCode.ERROR);
                    throw exception;
                } finally {
                    merge.end();
                }
            } catch (RuntimeException exception) {
                Throwable cause = exception instanceof CompletionException
                    && exception.getCause() != null
                    ? exception.getCause()
                    : exception;
                parent.recordException(cause);
                parent.setAttribute("error.type", cause.getClass().getName());
                parent.setStatus(StatusCode.ERROR);
                throw exception;
            }
        } finally {
            parent.end();
        }
    }

    private <T> CompletableFuture<T> branch(
            Context parentContext,
            String spanName,
            Supplier<T> operation) {
        return CompletableFuture.supplyAsync(() -> {
            Span span = tracer.spanBuilder(spanName)
                .setParent(parentContext)
                .startSpan();
            Context branchContext = parentContext.with(span);

            try (Scope scope = branchContext.makeCurrent()) {
                return operation.get();
            } catch (RuntimeException exception) {
                span.recordException(exception);
                span.setAttribute("error.type", exception.getClass().getName());
                span.setStatus(StatusCode.ERROR);
                throw exception;
            } finally {
                span.end();
            }
        }, executor);
    }

    private OrderView combine(
            Inventory inventory,
            Price price,
            Delivery delivery) {
        return new OrderView(inventory, price, delivery);
    }
}
~~~

`InventoryClient`, `PricingClient`, `DeliveryClient`, `Inventory`, `Price`, `Delivery`, and `OrderView` are illustrative application types. The code focuses on preserving trace relationships and is not a standalone compilable class without adding those types.

In this example:

- The `order.enrich` span is activated before submitting branches.
- `parentContext` is captured once and passed explicitly to each branch.
- Each branch span calls `setParent(parentContext)` to specify its parent explicitly.
- `branchContext = parentContext.with(span)` preserves both the parent context and the branch span during processing.
- `allOf(...).join()` waits for all branches to finish before the parent span ends.
- `order.merge` is created under the orchestrating span's `Context` to represent the merge stage.
- Branch errors are recorded on the branch span; errors failing the overall operation are also recorded on the parent span.

In production applications, configure the executor with bounded threads and queue limits. Never use an unbounded executor for bursty branches, as queued work and memory can grow out of control.

## 5. Why does each branch need its own Context?

Branches share the parent `Context`, not a single mutable child `Context`. OpenTelemetry `Context` is immutable: calling `with(span)` produces a new `Context`. Each branch creates its own `Context` containing that branch's span.

~~~text
parentContext
   |
   +-- parentContext.with(spanA) --> branch A
   |
   +-- parentContext.with(spanB) --> branch B
   |
   +-- parentContext.with(spanC) --> branch C
~~~

Sharing a single `Context` that already contains branch A's span with branch B or C corrupts the trace structure. Always derive each branch from the captured parent `Context` and attach only that branch's own span.

Do not hold a `Scope` open on the orchestrating thread expecting worker threads to inherit `Context` automatically. `Scope` activates `Context` only on the thread where it was opened. Propagating `Context` to workers must be done explicitly or via an appropriate wrapper/instrumentation.

## 6. Merging results and creating a merge span

Fan-in can follow various policies:

- Wait for all branches to finish and then merge.
- Wait for required branches while treating others as optional.
- Complete once a threshold number of responses arrive.
- Use the first valid result.
- Return partial results when one or more dependencies are unavailable.

A merge span separates branch wait time from result-processing time. It can hold summary attributes such as succeeded branch count, failed branch count, or merge strategy. Do not put individual request or message IDs into span names.

Example:

~~~text
order.enrich
  |
  +-- inventory.fetch      45 ms
  +-- pricing.quote        80 ms
  +-- delivery.lookup     120 ms
  |
  +-- order.merge          8 ms
~~~

If the application waits for all branches, the parent span duration is roughly the slowest branch duration plus orchestration and merge overhead. Because child spans run in parallel, the sum of their durations can exceed the parent span's duration; this is normal.

### 6.1. Partial results

If an optional branch fails yet the response remains valid, the parent span should not necessarily be `ERROR`. Follow the business contract:

- If a failed branch prevents completing the request, the parent span should reflect `ERROR`.
- If the branch is optional and the application returns a valid partial response per contract, the parent span can remain `UNSET`, while the failed branch span keeps `ERROR`.
- If the system explicitly validates a successful outcome, `OK` can be considered once all completion criteria are verified.

You can record a low-cardinality attribute such as `order.enrichment.result = partial` to distinguish partial business outcomes. Do not stuff a full list of failed branches into the status description.

## 7. Parent-child vs. span links

A span link expresses a relationship between the current span and another `SpanContext`. A link does not turn the linked span into a parent, does not change the current span's trace ID, and does not add a parent-child edge in the span tree.

| Relationship | Parent-child | Span link |
|---|---|---|
| Number of parents | One parent | Can link multiple `SpanContext`s |
| Trace structure | Belongs to the same trace tree | Can connect independent traces |
| Semantics | Child operation runs within parent operation's scope | Causal or related relationship, not necessarily a direct child |
| Best suited for | Branches directly orchestrated by one operation | Batches, fan-in, detached work, or multiple triggers |
| Effect on trace ID | Child span uses parent's trace ID | Link does not alter the current span's trace ID |

For three branches launched directly by `order.enrich`, parent-child is usually the clearest model. Span links are useful when a new operation relates to multiple distinct traces or when work executes independently after a delay.

Do not use a link instead of a parent solely because a task runs on another thread. Another thread does not imply a new trace; `Context` can be propagated so the branch span stays a child of the orchestrating span.

## 8. Creating a new span and linking multiple sources with SpanBuilder

When a task aggregates data from multiple traces, you can start an independent span and add links to the source `SpanContext`s. Links must be added before calling `startSpan()`.

Example:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanBuilder;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

import java.util.List;

public class BatchAggregator {
    private final Tracer tracer;

    public void aggregate(List<Context> sourceContexts) {
        SpanBuilder builder = tracer.spanBuilder("orders.aggregate")
            .setSpanKind(SpanKind.INTERNAL)
            .setNoParent();

        for (Context sourceContext : sourceContexts) {
            SpanContext source = Span.fromContext(sourceContext)
                .getSpanContext();

            if (source.isValid()) {
                builder.addLink(source);
            }
        }

        Span aggregateSpan = builder.startSpan();
        try (Scope scope = aggregateSpan.makeCurrent()) {
            performAggregation();
        } finally {
            aggregateSpan.end();
        }
    }

    private void performAggregation() {
        // Aggregate data from multiple sources.
    }
}
~~~

This example creates an independent, parentless span and adds links to the source contexts. In practice, `sourceContexts` are typically produced by extracting context from each message's headers. Add links only for valid `SpanContext`s.

### 8.1. Why add links before startSpan()?

`SpanBuilder` collects links before the span starts. Samplers can inspect link information to decide whether to record the span. Adding links after a span has started means the initial sampling decision could not factor in those links.

Therefore, gather and validate source `SpanContext`s first, add links to the builder, and only then invoke `startSpan()`.

### 8.2. Limits and link quality

Do not attach thousands of links to a single span just because a batch holds thousands of items. Large link counts inflate trace size and backend costs. Pick an intentional cap, rely on SDK link limits if configured, and record the total number of linked sources using a metric or summary attribute when needed.

Links must preserve genuine sources and semantics. Never fabricate links by generating synthetic trace IDs or span IDs. Use `SpanContext`s extracted via propagation or obtained from real in-process spans.

## 9. Message batches and long-lived asynchronous work

A consumer may receive multiple messages from different producers and process them together in a batch. When creating a consumer span for the batch, do not pick an arbitrary message as the parent for the entire batch, as that leaves the other messages disconnected.

A common pattern:

~~~text
Trace A: producer A ----+
                       |
Trace B: producer B ----+---- links ----> batch.process
                       |
Trace C: producer C ----+
~~~

The batch span can be a new root span with links to each producer context. Each message still retains its own trace context in its headers. If processing individual messages warrants separate spans, each message's `Context` can act as a parent or link per messaging instrumentation semantic conventions.

For asynchronous tasks running long after the initial request finishes, decide whether they remain child steps of the request or independent work triggered by the request. If the business process is a detached workflow, start a new trace and link to the originating `Context` via span link. That lets the new trace have its own lifecycle while remaining traceable back to its trigger.

## 10. Timeouts, cancellation, and retries

Multiple parallel branches need clear policies when a branch is slow or fails.

### 10.1. Timeout

Timeouts can apply to individual dependencies or the overall orchestration. On timeout:

- Record an error on the branch span if the dependency call actually terminated due to timeout.
- Stop or cancel remaining work if policy permits.
- End the parent span only after handling branch states per policy.
- Distinguish whole-request timeouts from optional-branch timeouts.

Do not let the parent span end while branches keep running outside the request lifecycle unless the architecture intentionally supports detached work. If a branch is allowed to continue, model it as a separate workflow and use a link when tying it back to the initiating request.

### 10.2. Cancellation

Task cancellation can be normal orchestration behavior when another branch already supplied enough data or the client cancelled the request. Not every cancellation is a technical error.

Record the cancellation reason in context. If cancellation is an expected result of a fan-in policy, do not automatically mark `ERROR`. If the operation was cancelled due to a failure that prevented completing the request, status can reflect that failure.

### 10.3. Retry

Retries can be represented as separate spans per attempt or via attributes/events on the overall operation span. When per-attempt timing and error analysis matter, dedicated child spans make each attempt clear:

~~~text
inventory.fetch
  |
  +-- inventory.attempt 1   ERROR
  |
  +-- inventory.attempt 2   UNSET
~~~

The overall span can stay `UNSET` if a retry succeeds and the operation completes. If every attempt fails and the operation cannot finish, the overall span should reflect `ERROR`.

Do not embed attempt numbers or request IDs into span names. You can use bounded attributes such as `retry.attempt` or `retry.reason` if allowed by your semantic conventions and cardinality policy.

## 11. Handling errors during merge

Errors can arise in a branch, in the merge step, or in both.

| Scenario | Branch span | Merge span | Orchestrating span |
|---|---|---|---|
| All branches succeed | `UNSET` | `UNSET` | `UNSET` |
| Required branch fails | `ERROR` on that branch | May not be created | `ERROR` if overall operation fails |
| Optional branch fails, partial response valid | `ERROR` on that branch | `UNSET` if merge succeeds | `UNSET` if request completes per contract |
| Branches succeed but merge logic fails | `UNSET` | `ERROR` | `ERROR` if response cannot complete |
| One attempt fails, retry succeeds | `ERROR` on failed attempt | Reflects final outcome | `UNSET` if operation succeeds |
| Client cancels request and app stops cleanly | Per branch semantics | May not be created | Not automatically treated as error |

Do not blindly propagate `ERROR` status from every child span up to every parent span. Each span reflects the outcome of the operation it describes. The orchestrating span should be `ERROR` only when its own overall result fails.

## 12. Instrumentation in Spring Boot

In Spring Boot, fan-out/fan-in is commonly built with `CompletableFuture`, `Executor`, `@Async`, Reactor, or other concurrency libraries.

### 12.1. CompletableFuture

With `CompletableFuture`, capture `Context` before calling `supplyAsync`. Activate `Context` inside callbacks using `Scope` or a branch-span helper like the earlier example.

Callbacks such as `thenApplyAsync`, `thenCombineAsync`, or `handleAsync` may run on another executor. If a callback creates spans or calls instrumented dependencies, ensure the right `Context` is active inside that callback. Never assume `Context` propagates across all stages automatically.

### 12.2. @Async and Spring executors

With `@Async`, configure a shared executor with bounded threads and queue capacity. Use `TaskDecorator` or a compatible context propagation mechanism to capture `Context` at submission time and activate it when the task executes.

Before adding manual wrappers, verify whether the Java agent or Spring integration already instruments the executor. Layering propagation wrappers unnecessarily obscures `Context` ordering and raises the risk of mis-timed activation.

### 12.3. Reactor

Reactor has its own subscription-bound `Context`. Pipelines can switch schedulers, so OpenTelemetry's `ThreadLocal` `Context` cannot be assumed present in every operator. Use instrumentation and context propagation bridges compatible with your Reactor and Spring Boot versions.

When fanning out via operators like `zip` or `merge`, determine which `Context` each branch needs and where spans are started. When fanning in, create the aggregation span in the orchestrating `Context`, or use links if branches come from independent traces.

## 13. Cardinality and telemetry cost

Fan-out can generate many spans per request. If one request spawns hundreds or thousands of branches, span volume and export costs can climb rapidly.

Consider:

- Creating spans only for branches with diagnostic value.
- Using stable operation-based span names rather than dynamic IDs.
- Avoiding placing lists of all branch IDs into attributes.
- Limiting link counts on batch spans.
- Tracking branch counts, failed branch counts, and merge latency via cardinality-controlled metrics.
- Evaluating sampling to retain useful traces while managing cost.
- Avoiding per-item spans when a batch span or aggregate metric suffices.

Never put trace IDs, order IDs, or message IDs into metric labels. Those high-cardinality identifiers belong in traces or logs for targeted investigation.

## 14. Testing traces of parallel branches

A test should verify both relationships and timing:

1. Start an orchestrating operation and activate the parent span.
2. Submit at least two branches to different executors.
3. Verify each branch has its own span and shares the parent span's trace ID when using parent-child.
4. Verify each branch's parent span ID equals the orchestrating span.
5. Have branches finish in varying orders and confirm span durations reflect actual timing.
6. Force one branch to fail; check the branch span's `ERROR` status and the parent span's status policy.
7. Verify the merge span starts only after the required fan-in condition is met.
8. Test partial results and confirm status is not overly flagged as error.
9. Build a batch from multiple traces and verify the independent span carries links to source `SpanContext`s.
10. Verify worker thread `Context` is restored after `Scope` closes, preventing leaks to subsequent tasks.

### 14.1. Common symptoms and causes

| Symptom | Possible cause | Where to check |
|---|---|---|
| Branches become root spans | Parent `Context` not captured or passed | Check `Context` at submission time |
| Branches attach to another request | Worker thread's ambient `Context` picked up | Pass parent `Context` explicitly |
| Parent span ends before branches | Not waiting or mismanaging task lifecycle | Check `allOf`, cancellation, and timeouts |
| Parent duration shorter than a branch | Branch may run after parent already ended | Check lifecycle and detached work |
| One failed branch marks all spans `ERROR` | Status propagated too broadly | Evaluate each operation's outcome independently |
| Batch links only one source | One parent chosen for multiple messages | Add links for all valid `SpanContext`s |
| Link missing from trace | Link added after `startSpan` or source `Context` invalid | Add links to `SpanBuilder` before starting |
| Trace too large | Excessive fan-out or too many links | Bound instrumentation and batch sizes |

## 15. Design principles

For branches spawned directly by a single request, use one orchestrating span and multiple child spans. Capture `Context` while the orchestrating span is current, pass it to each branch, and derive a separate child `Context` for each branch span. Wait for branches per your fan-in policy before ending the parent span.

Create a merge span when the merge step has distinct operational significance. Record errors on the span representing the actual failed operation; do not propagate `ERROR` mechanically. If partial results remain valid per business contract, express that with appropriate attributes and keep status aligned with semantics.

Use span links when work relates to multiple source contexts, runs independently, or does not fit a direct parent-child tree. Add links to `SpanBuilder` before `startSpan`, validate `SpanContext`s, and bound link counts to control cost.

In Java/Spring Boot, check propagation across `CompletableFuture`, executors, `@Async`, and Reactor according to your active integrations. `Context` must be captured and activated at each execution boundary; never let a thread pool mix context between requests.

## References

- [OpenTelemetry Java API — SpanBuilder](https://javadoc.io/doc/io.opentelemetry/opentelemetry-api/latest/io/opentelemetry/api/trace/SpanBuilder.html)
- [OpenTelemetry Java API — Context](https://javadoc.io/doc/io.opentelemetry/opentelemetry-context/latest/io/opentelemetry/context/Context.html)
- [OpenTelemetry Tracing API — Links](https://opentelemetry.io/docs/specs/otel/trace/api/#link)
- [OpenTelemetry Java instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/)

## Conclusion

Fan-out/fan-in requires a trace model that accurately reflects the orchestrating operation, parallel branches, and merge phase. When branches belong to the same operation, use child spans and pass parent `Context` explicitly to executors. When work has multiple sources or an independent lifecycle, use span links to preserve relationships without forcing them into a parent-child tree. Properly handling timeouts, retries, cancellation, partial failures, and parent span lifecycles ensures traces accurately reflect asynchronous behavior in Java/Spring Boot.
