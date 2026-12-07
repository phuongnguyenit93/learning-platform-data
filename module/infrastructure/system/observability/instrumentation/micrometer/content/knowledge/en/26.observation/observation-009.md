# Parent-Child Relationships Between Nested Observations

An operation in an application often invokes multiple smaller operations. When processing an order, a service may check inventory, call a payment gateway, persist the order, and send a notification. If each step is observed independently without preserving the context of the outer operation, traces will struggle to show which steps belonged to which order execution.

Micrometer Observation allows nesting Observations along the execution scope. When a parent Observation has an open scope, child Observations created and run inside that scope can inherit the current context. With a configured tracing handler, the corresponding spans can form a parent-child tree. This helps operators see the overall picture of an operation and the duration of each step inside.

The hierarchical relationship of tracing must be distinguished from metrics. Metrics usually aggregate many executions into flat time series by name and tags; they do not store the parent-child tree of individual calls. Observation provides a shared context for handlers to produce appropriate signals, while how relationships are represented depends on the handlers and context propagation mechanism.

## 1. A Large Operation Contains Multiple Smaller Operations

Suppose an order processing request performs these steps:

1. Check and reserve inventory.
2. Authorize payment.
3. Persist order state.
4. Send notification.

The operations team needs to know total order processing time, and also wants to identify which step is slow or failing. You can describe the large operation with a parent Observation and each key step with a child Observation.

```mermaid
flowchart TD
    A["business.order.process<br/>Parent Observation"]
    B["business.inventory.reserve<br/>Child Observation"]
    C["business.payment.authorize<br/>Child Observation"]
    D["business.order.persist<br/>Child Observation"]
    E["business.notification.send<br/>Child Observation"]

    A --> B
    A --> C
    A --> D
    A --> E
```

Each order processing execution creates a separate Observation tree. Many executions sharing the same name and tags can be aggregated into metrics; a tracing backend can store each tree as a trace with related spans.

## 2. Current Scope Creates Context for Child Observations

When a parent Observation starts and opens a scope, it becomes the current Observation in the execution context. A child Observation created while the parent scope is still open can use the current context to link a parent-child relationship via a tracing handler.

The `observe(...)` method manages the lifecycle and scope for the passed code block. Therefore, the simplest way to create nested Observations is to call the child's `observe(...)` inside the parent's `observe(...)`.

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.stereotype.Service;

@Service
public class OrderWorkflow {

    private final ObservationRegistry registry;
    private final InventoryService inventory;
    private final PaymentService payment;
    private final OrderRepository orders;

    public OrderWorkflow(
            ObservationRegistry registry,
            InventoryService inventory,
            PaymentService payment,
            OrderRepository orders
    ) {
        this.registry = registry;
        this.inventory = inventory;
        this.payment = payment;
        this.orders = orders;
    }

    public OrderResult process(Order order) {
        return Observation.createNotStarted(
                "business.order.process",
                registry
            )
            .contextualName("process-order")
            .lowCardinalityKeyValue("channel", order.channel())
            .observe(() -> {
                Reservation reservation = Observation.createNotStarted(
                        "business.inventory.reserve",
                        registry
                    )
                    .contextualName("reserve-inventory")
                    .lowCardinalityKeyValue("warehouse", order.warehouse())
                    .observe(() -> inventory.reserve(order));

                PaymentResult paymentResult = Observation.createNotStarted(
                        "business.payment.authorize",
                        registry
                    )
                    .contextualName("authorize-payment")
                    .lowCardinalityKeyValue("provider", order.paymentProvider())
                    .observe(() -> payment.authorize(order));

                return Observation.createNotStarted(
                        "business.order.persist",
                        registry
                    )
                    .contextualName("persist-order")
                    .observe(() -> orders.save(order, reservation, paymentResult));
            });
    }
}
```

In the example, the parent Observation wraps the entire workflow. Child Observations execute while the parent's scope is still open. If a tracing handler is configured, child spans can be created under the corresponding parent span.

The services and repository in the example are illustrative business components. The key point is that child calls happen inside the parent's `observe(...)` block so the current observation is maintained throughout the synchronous execution.

## 3. How Does a Trace Represent the Parent-Child Tree?

With a tracing handler and corresponding exporter, a single execution can appear as follows:

```text
Trace: process-order
└── business.order.process             420 ms
    ├── business.inventory.reserve      65 ms
    ├── business.payment.authorize     210 ms
    └── business.order.persist          80 ms
```

The parent span represents the overall duration of the workflow. Child spans show when each step started and finished. Durations can include waiting time or internal processing of that step.

In the example above, you should not add the parent span's 420 ms to the child spans' 65 + 210 + 80 ms to calculate total time. The parent span already includes the time of the child steps and other processing intervals. Summing nested intervals double-counts time.

The trace tree helps answer "which steps did this execution go through and which step took time?". Metrics help answer "over the past 5 minutes, what was the p95 of payment authorization?". The two signals complement each other.

## 4. Parent and Child Observations Have Separate Lifecycles

Each Observation has its own lifecycle. When using `observe(...)`, Micrometer manages starting, opening scope, recording errors, and stopping for each Observation.

In a synchronous flow, the usual sequence is:

1. Parent starts and opens scope.
2. First child starts, opens scope, executes, and stops.
3. Child scope closes; parent scope becomes current observation again.
4. Next child runs in the same way.
5. Parent finishes after the entire workflow completes.

```mermaid
sequenceDiagram
    participant App as OrderWorkflow
    participant Parent as Parent Observation
    participant Child as Child Observation
    participant Handler as ObservationHandler

    App->>Parent: observe(workflow)
    Parent->>Handler: onStart
    Parent->>Parent: openScope
    App->>Child: observe(step)
    Child->>Handler: onStart
    Child->>Child: openScope
    App->>Child: execute step
    Child->>Handler: onStop
    Child-->>Parent: close child scope
    App->>Parent: continue workflow
    Parent->>Handler: onStop
```

Scopes operate in nested order. The child scope must close before the parent scope ends. Using `observe(...)` usually avoids forgetting to close a scope or stop an Observation.

## 5. Parent-Child Relationship Does Not Mean All Attributes Are Inherited Automatically

When a child observation runs inside a parent's scope, a tracing handler can use the current span to determine the parent span. However, do not assume every low-cardinality key-value or high-cardinality key-value of the parent is automatically copied to the child.

For example, the parent has `channel=web`, while the child measures payment authorization. If you want payment metrics grouped by `channel`, put `channel` into the child Observation's context or use an appropriate convention to add this dimension consistently.

```java
Observation.createNotStarted("business.payment.authorize", registry)
    .lowCardinalityKeyValue("provider", provider)
    .lowCardinalityKeyValue("channel", channel)
    .observe(() -> payment.authorize(order));
```

Attaching tags to each Observation should be intentional. Only add dimensions that have a finite set of values and are truly needed for dashboards. Do not copy entire request payloads or business objects into every child Observation.

## 6. Metrics from Observations Remain Aggregated Data

When a meter handler is present, an Observation can produce a Timer or corresponding meter. Multiple runs of the same operation type are aggregated into time series based on name and low-cardinality tags.

Example:

| Observation | Metric that can be aggregated | Question |
|---|---|---|
| `business.order.process` | Workflow Timer | Total order processing time |
| `business.inventory.reserve` | Inventory reservation step Timer | How slow is the inventory step? |
| `business.payment.authorize` | Payment step Timer | What is the p95 of calling the payment provider? |
| `business.order.persist` | Order persistence step Timer | Is order write time increasing? |

Metrics do not retain per-execution links between parent and child. They can tell how long payment authorization typically takes, yet to know which trace a specific payment belongs to, you need tracing context and a trace ID.

Do not put order IDs or trace IDs into low-cardinality key-values. If you need to identify a specific execution, use tracing or logs. Metrics should use tags such as `channel`, `provider`, `operation` with bounded value sets.

## 7. Errors in Child Observations and Their Effect on the Parent

If a child Observation throws an exception, the child's lifecycle ends with error status when using `observe(...)`. The exception continues propagating to the calling block. If uncaught, the parent Observation also sees its operation fail and is marked errored when the parent's `observe(...)` ends.

Example:

```java
return Observation.createNotStarted("business.order.process", registry)
    .observe(() -> {
        return Observation.createNotStarted(
                "business.payment.authorize",
                registry
            )
            .observe(() -> payment.authorize(order));
    });
```

If `payment.authorize(...)` throws an exception, the child records the error and propagates the exception outward. The parent also ends with an error because the exception escapes the workflow block.

There are business cases where you want to catch the child's error and continue with a fallback option. In that case, the child can still be recorded as failed, while the parent completes successfully if the fallback succeeds:

```java
return Observation.createNotStarted("business.order.process", registry)
    .observe(() -> {
        try {
            return Observation.createNotStarted(
                    "business.payment.authorize",
                    registry
                )
                .observe(() -> payment.authorize(order));
        } catch (PaymentUnavailableException error) {
            return payment.useAlternativeProvider(order);
        }
    });
```

Here, the parent's status reflects the final outcome of the workflow. The child reflects that the specific provider call failed. This interpretation is helpful when dashboards need to distinguish "one dependency failed yet the workflow fell back successfully" from "the entire workflow failed".

If the application catches an exception and does not rethrow it, the parent does not automatically know the child failed. If you want the parent to also be marked errored per business rules, explicitly record the error or corresponding status on the parent.

## 8. Using Explicit Lifecycle When Manual Scope Opening Is Needed

In cases where explicit control over when scopes open and close is required, you can call `start()`, `openScope()`, and `stop()`. The child scope must close before the parent scope closes.

```java
Observation parent = Observation.createNotStarted(
    "business.order.process",
    registry
);

parent.start();

try (Observation.Scope parentScope = parent.openScope()) {
    Observation child = Observation.createNotStarted(
        "business.inventory.reserve",
        registry
    );

    child.start();

    try (Observation.Scope childScope = child.openScope()) {
        inventory.reserve(order);
    } catch (RuntimeException | Error error) {
        child.error(error);
        throw error;
    } finally {
        child.stop();
    }
} catch (RuntimeException | Error error) {
    parent.error(error);
    throw error;
} finally {
    parent.stop();
}
```

The code clearly demonstrates scope ordering. In real code, variables `registry`, `inventory`, and `order` need to be declared according to service dependencies. For typical synchronous workflows, nesting `observe(...)` calls is usually shorter and carries less risk of lifecycle mistakes.

Do not close the parent scope while the child is still running. If the child runs asynchronously, do not hold the parent scope open on the current thread throughout the wait time; use propagation mechanisms and manage lifecycles according to actual completion time.

## 9. Nested Observations Across Service Layers

A parent Observation does not have to be created in the same class as its child Observations. For example, a controller or application service can create an Observation for the use case, while an inventory adapter and a payment adapter instrument their own calls.

The requirement for a tracing handler to build a sensible tree is that child Observations execute within the proper parent context. In synchronous flows, this is normally achieved when the parent opens a scope around child service calls.

A layered design might look like this:

```text
OrderController
  └── Observation: http.server.request (framework)
       └── OrderApplicationService
            └── Observation: business.order.process
                 ├── InventoryAdapter
                 │    └── Observation: business.inventory.reserve
                 └── PaymentAdapter
                      └── Observation: business.payment.authorize
```

If Spring Boot or an HTTP library already creates an Observation for the request automatically, do not create an additional Observation with the same name and boundary just to get a trace. Create business Observations at the use-case boundary, then let adapter instrumentations add the underlying steps.

## 10. Nested Observations and Async Boundaries

Parent-child relationships are easy to maintain in a synchronous call because the parent scope remains open on the current thread while the child runs. With `CompletableFuture`, executors, callbacks, or reactive pipelines, work can continue on a different thread.

Do not assume scope automatically propagates across every thread switch. If a child starts on another thread without context propagation, the tracing handler may not receive the parent context and the span may become a root span or attach an incorrect relationship.

A common mistake is using `observe(...)` around future creation:

```java
CompletableFuture<PaymentResult> future =
    Observation.createNotStarted("business.payment.authorize", registry)
        .observe(() -> payment.authorizeAsync(order));
```

If `authorizeAsync` returns a future immediately, the Observation above only measures the time to create and return the future, not the full wait until payment completes. When you need to measure the entire async operation, the lifecycle must end when the future completes and context must be passed to the appropriate callback.

Example illustrating stopping time management:

```java
Observation observation = Observation.createNotStarted(
    "business.payment.authorize",
    registry
);

observation.start();

CompletableFuture<PaymentResult> future;

try {
    future = payment.authorizeAsync(order);
} catch (RuntimeException | Error error) {
    observation.error(error);
    observation.stop();
    throw error;
}

return future.whenComplete((result, error) -> {
    if (error != null) {
        observation.error(error);
    }
    observation.stop();
});
```

This example illustrates stopping the Observation when the future completes. To keep parent-child traces across callbacks, you also need a context propagation mechanism suited to your executor or reactive stack. Do not open a scope on the initiating thread and leave that scope alive until the callback runs on another thread.

## 11. Context Propagation for Executors and Reactor

Micrometer Context Propagation provides mechanisms to capture and restore context values across execution boundaries. Spring Boot and integration libraries may support certain propagation cases, though exact behavior depends on versions and configuration.

When using custom executors:

- Use an executor configured to propagate context or wrap tasks with context propagation mechanisms.
- Verify the current Observation is restored inside child tasks.
- Ensure scopes are closed on the thread executing the task.
- Test parent-child traces in an environment with a real executor.

With Reactor, context is normally propagated through Reactor Context rather than relying directly on `ThreadLocal`. Enable and configure the integration mechanism matching your Reactor, Micrometer, and Spring Boot versions. Do not assume switching from one operator to another scheduler preserves the current observation if propagation has not been enabled.

When async work outlives the parent request, clearly decide the desired tracing relationship. You can create a new span/observation with context captured from the request, but do not keep the parent scope open on the request thread after the request has already finished.

## 12. Avoiding Overly Deep or Overly Granular Observation Trees

Nesting Observations at meaningful boundaries makes traces readable. If you create a child for every utility function or every line of code, traces will have too many short spans and make identifying slow steps harder.

Create children for activities with independent investigative value:

- Calling an external service.
- Important database queries or updates.
- Sending or processing messages.
- Reserving inventory or authorizing payments.
- Executing a batch step with significant duration.

There is no need to create Observations for every null check, DTO mapping, or tiny internal method call. Choose boundaries based on the questions you need to answer during an incident.

Observation names should be stable and descriptive of the operation. Do not put order IDs, customer codes, or URLs with dynamic IDs into the name. Such values can be added as high-cardinality attributes for tracing if data policies permit.

## 13. Inspecting Trace Trees in Practice

To verify parent-child relationships:

1. Configure an appropriate tracing handler and exporter.
2. Send a representative request triggering a workflow with multiple Observations.
3. Find the corresponding trace in the tracing backend.
4. Check that the parent span encompasses the duration of the child spans.
5. Check that child spans have the right parent span and stable names.
6. Introduce a controlled error in a child step to see how child and parent are marked.
7. Test an async operation to verify context propagation.
8. Cross-check per-operation metrics against durations in the trace.

If only a metrics handler is configured without a tracing handler, you may see aggregated Timers without any span tree. This is not a parent-child relationship bug; the tracing backend is not configured or the tracing handler is not attached.

## 14. Testing Parent-Child Observation Lifecycles

You can use a standalone registry and a test handler to record callback ordering. When testing tracing integration, use an in-memory exporter or the test support of the tracing bridge in use to verify parent span IDs.

Scenarios to test:

| Scenario | Expected outcome |
|---|---|
| Child runs successfully inside parent scope | Child finishes before parent; tracing handler creates parent-child relationship |
| Child throws exception and exception escapes | Both child and parent are marked errored |
| Child fails yet parent uses fallback | Child fails; parent can succeed if fallback completes |
| Multiple children run sequentially | Children are sibling spans under the same parent, not parents of each other |
| Child runs across an executor | Context propagation preserves the right parent if configured |
| Async child completes after method returns future | Observation stops when task actually completes |
| No tracing handler | No span tree, even though Observation lifecycle still runs |

For metrics, verify counts and durations of parent/child as separate meters. Do not sum parent and child durations because they overlap.

## 15. Common Mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Creating child after parent scope closed | Child loses current parent context | Execute child inside parent scope or propagate context |
| Only creating Observation without start/observe | Handlers do not receive full lifecycle | Use `observe(...)` or manage start/stop explicitly |
| Forgetting to close child scope | Current observation may be wrong for subsequent code | Use try-with-resources or `observe` |
| Stopping parent before child | Trace may end before child finishes | Ensure child finishes before parent in synchronous workflows |
| Thinking all parent tags copy automatically to child | Metrics lack desired analysis dimensions | Attach needed low-cardinality keys to child or convention |
| Summing parent and child durations | Double-counting nested time | Analyze spans individually or use each operation's metric |
| Catching child error and treating whole workflow as failed | Parent status does not reflect successful fallback | Clearly define error semantics at each level |
| Using `observe()` around a call returning a future | Only measures future creation time | Stop Observation in completion callback |
| Assuming `ThreadLocal` crosses executors automatically | Child loses parent context | Use Context Propagation and test it |
| Creating spans for every small function | Trace becomes too deep and hard to read | Choose operationally meaningful boundaries |
| Using dynamic IDs as observation names/tags | High cardinality and hard-to-group traces | Use stable names, IDs in traces/logs |

## 16. Parent-Child Design Checklist

- [ ] Identify a parent Observation for a meaningful overall operation.
- [ ] Select child Observations for independent steps needing investigation.
- [ ] Create and run children while the parent scope is still open.
- [ ] Use `observe(...)` for synchronous flows to manage lifecycle.
- [ ] Ensure children finish before the parent during synchronous processing.
- [ ] Record errors at the right level; define when child failure causes parent failure.
- [ ] Do not assume low/high-cardinality key-values are inherited automatically.
- [ ] Keep Observation names stable and tags bounded in value set.
- [ ] Do not sum parent span and child span durations as independent intervals.
- [ ] Use Context Propagation when switching threads or crossing reactive boundaries.
- [ ] For async, stop the Observation when work actually finishes.
- [ ] Verify parent span IDs and trace trees using the tracing backend.
- [ ] Verify separate metrics for each operation type.
- [ ] Avoid nesting too deeply or instrumenting functions with no investigative value.

Nested Observations help represent a workflow as operations with parent-child relationships. The parent's scope creates context for children in synchronous flows; tracing handlers can turn that context into a span tree. Metrics still aggregate each operation type into separate time series. When lifecycles, errors, tags, and context propagation are managed properly, operations teams can both monitor overall trends and trace down to the specific step causing latency or failure.

## References

- [Micrometer Observation Concepts](https://docs.micrometer.io/micrometer/reference/observation.html) — Observation, scope, registry, and handler.
- [Micrometer Observation Instrumentation](https://docs.micrometer.io/micrometer/reference/observation/instrumenting.html) — creating Observations and managing lifecycles.
- [Micrometer Context Propagation](https://docs.micrometer.io/context-propagation/reference/) — propagating context across executors, threads, and reactive boundaries.
- [Spring Boot Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — integrating metrics and tracing in Spring Boot.
