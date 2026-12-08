# Separating Interception Mechanisms from Shared Processing Services in AOP

> **Learning objective:** Design an aspect so the mechanism that **selects interception points, acquires control, and forwards calls** is decoupled from **shared processing logic**. Learners will understand the roles of pointcuts, advice, join-point adapters, normalized context data, and shared services; how to reuse a handler across multiple interception points without depending on weaving syntax; and how to preserve return values/exceptions, handle concurrency, scope state, manage reentrancy, handle async, and test effectively. Content covers general basic and advanced AOP; Java 17 APIs illustrate principles via standalone runnable programs without assuming a specific AOP engine or pointcut language.

## 1. The problem: one processing flow, multiple interception boundaries

Suppose an application needs to record technical events whenever an important operation starts, returns a result, or fails. Operations can appear in many places:

- A method executing a data query.
- A method completing a business computation.
- A callback executed after an asynchronous task.
- A command-handling boundary defined by the application itself.

If every advice formats logs, classifies errors, generates correlation IDs, checks logging policies, and calls an event sink on its own, identical logic is duplicated. Whenever event-processing requirements change, authors must edit multiple aspects.

Conversely, passing a tool's raw join-point object directly into a shared processing service couples that service to the AOP API, join-point kinds, and weaving mechanism. The author has merely **relocated the dependency**, not separated it.

Goal of this article:

~~~text
Multiple interception boundaries
        |
        v
Thin advice / adapters
        |
        v
Normalized context data
        |
        v
Shared Processing Service
        |
        v
Policy / formatter / event sink / metrics backend
~~~

**The dependency arrow must run from the interception mechanism to the shared processing contract**, rather than forcing the shared service to know which pointcut engine called it.

## 2. Distinguishing pointcuts, advice, and shared services

| Component | Responsibility | What it should not take on |
|---|---|---|
| **Join point** | Runtime point/event supported for interception by the AOP model | Not itself a general business-processing record |
| **Pointcut** | Selects matching join points | Does not replace event-processing algorithms |
| **Weaver/interceptor** | Integrates advice into execution paths | Should not become a dumping ground for arbitrary policies |
| **Advice/adapter** | Intercepts invocation, extracts metadata, invokes handler, forwards call | Does not duplicate all shared processing logic |
| **Shared service/handler** | Applies normalization, classification, event emission, or shared tasks | Need not know join-point objects or pointcut syntax |
| **Sink/port** | Receives processed output via a contract | Need not know which weaving type produced the call |

The word **“service”** here refers to a software component with a clear API, not necessarily a network service or external container.

### 2.1. Advice is not a new default business layer

Advice is an **attachment point to the execution flow**. It can wrap, block, alter parameters, alter results, or handle errors if supported by the mechanism. However, having that power **does not mean** all processing policy should be written directly inside advice.

Purely observational advice usually needs a thin body, while classification, normalization, and event dispatch logic can reside in shared components for independent testing.

## 3. Three logical layers: selection, adaptation, processing

**Layer 1 — Selection/interception mechanism:** holds definitions of selected points and advice kind specifications; depends on the AOP system's capabilities.

**Layer 2 — Adapter:** translates join-point facts into a stable contract such as operation name, phase, outcome, and correlation key. The adapter owns the call's return/throw boundary.

**Layer 3 — Shared processor:** operates on engine-independent DTOs/value objects. It can be invoked by adapter A, adapter B, unit tests, or ordinary application components.

~~~text
AOP selector ──> MethodAdviceAdapter ─┐
                                      │
Callback wrapper ──> CallbackAdapter ─┼─> ObservationProcessor
                                      │           |
Manual invocation ────────────────────┘           v
                                                EventSink
~~~

Not every system needs three physical classes. This is a **separation of responsibilities**, implementable as a few small classes or multiple modules depending on scale.

## 4. Why not pass `JoinPoint` directly to the handler?

A tightly coupled design:

~~~text
SharedHandler.process(rawJoinPoint)
~~~

The handler must know:

- How the engine represents signatures.
- How to obtain targets and argument arrays.
- Permitted call/execution/constructor join-point kinds.
- The `proceed` API and interception state.
- Class loading, proxy, or weaving rules.
- Engine-specific wrapped exception types.
- Access to raw arguments, which may contain sensitive data.

A more stable API:

~~~text
SharedHandler.handle(
    Event(
        operation = "Catalog.load",
        phase = "FAILURE",
        failureType = "IOException",
        correlationId = "R-42"
    )
)
~~~

`Event` is **normalized data**. The handler can run without any weaving environment, allowing unit tests simply to construct an `Event`.

### 4.1. Copy only necessary metadata

Do not pass the whole target object, raw arguments, or full `Throwable` to every handler if it only needs operation name, phase, and error class. Narrowing the DTO reduces coupling, memory retention, cardinality, and data-leak risks.

An advanced design may pass error info via a sanitized error record while keeping the original `Throwable` at the error-owning boundary. Do not automatically store `Throwable` instances in a long-lived queue solely for metrics.

## 5. Dependency direction: from adapter to shared contract

Desired architecture:

~~~text
AOP-specific advice adapter
         depends on
     SharedService port
         implemented by
  ConcreteSharedProcessor
         depends on
       Sink interfaces
~~~

Undesirable architecture:

~~~text
SharedProcessor
     imports a weaver's raw JoinPoint class
     casts advice-specific subclasses
     calls proceed()
     decides weaving precedence
~~~

Calling `proceed`, deciding whether to short-circuit, and preserving invocation results belong to the **interception contract**. `SharedProcessor` handles **stable messages/processing objects**; if business orchestration is needed, extract an explicit policy instead of hiding control flow in an undocumented `handleEvent` method.

### 5.1. A stable contract need not be minimalist to an extreme

A DTO containing just a single `String message` may be too weak: handlers have to parse text to guess phase or failure type. A good contract has **meaningful fields** free of engine-specific APIs.

Example:

~~~text
Observation {
    eventKind
    operation
    stage
    outcome
    correlation
    errorCategory?
    elapsedNanos?
}
~~~

Unnecessary fields should not be invented just for show. Structure depends on the observation or policy goal being implemented.

## 6. One shared concern can have multiple adapters

The same `EventProcessor` can receive:

- `MethodStarted` and `MethodFinished` from method-execution advice.
- `CallbackStarted` and `CallbackCompleted` from a wrapper around callback execution.
- `OperationSubmitted` from an interceptor around a scheduling API.
- `JobCompleted` from an application component emitting events explicitly.

This variety demonstrates **reusability**: each adapter knows how to extract data from **its boundary**, while the processor does not need to know which join point produced the event.

**Not every boundary above is supported as a join point by every AOP tool.** Manual wrappers can be used where the model lacks a suitable join point; the separation principle still holds.

## 7. Do not tie the processing service to pointcut syntax

Flawed design-level example:

~~~text
Service.recordFailure(pointcutExpression, rawJoinPoint, proceedHandle)
~~~

The handler both has to understand point selection and participate in control flow. Changing engines, join-point kinds, or matching rules risks breaking the handler.

More stable example:

~~~text
Advice:
  when invoked at a matching point:
    event = mapJoinPointToEvent(...)
    sharedProcessor.accept(event)
    continue per advice contract
~~~

The difference: the pointcut determines **when to invoke**, the adapter determines **what information is sent**, and the processor determines **how that information is processed**.

## 8. Extending processing without editing every advice

Benefits of layering:

- Switch event sink from console to another collector: update the processor/sink implementation.
- Add redaction rules: update the responsible normalizer or processor.
- Change how operation names are extracted for one join-point kind: update only that kind's adapter.
- Broaden or narrow matched methods: update the selection mechanism.
- Add a callback adapter: reuse the existing processor.

The prerequisite is that **the `Event`/`Processor` contract remains semantically stable**. Stuffing unrelated data into a single `String` field will still cause changes to ripple.

### 8.1. Separating responsibilities does not require excessive interfaces

In a small app, one `Event` record, one `EventProcessor` interface, one implementation, and one adapter may suffice. Do not build a multi-tier event bus unless real requirements demand it.

The goal is **reducing coupling and clarifying ownership**, not maximizing class count.

## 9. Deciding whether mechanism or service performs a task

| Decision | Better home |
|---|---|
| Select method execution by signature | Pointcut/selection |
| Extract operation name from signature | Adapter |
| Count how many times handler ran | Handler/metrics processing |
| Call continuation or short-circuit? | Advice or dedicated explicit control policy |
| Translate exceptions into safe metadata | Boundary adapter/error mapper |
| Redact sensitive fields? | Normalizer/processor per contract |
| Use one sink or multiple sinks | Processor/composition |
| Who owns transaction rollback? | Dedicated business/transaction contract |
| Handle sink errors fail-open or fail-closed? | Explicit policy at adapter–processor boundary |
| Propagate context to workers? | Adapter at async boundary / context scope owner |

This table describes one **reasonable** allocation of responsibilities, not a rigid rule forcing every app into the same layering.

## 10. Java 17 example #1: thin advice and shared processor

This complete program simulates around advice accepting an operation name and a continuation. The adapter only:

1. Sends a `BEGIN` event to the processor.
2. Invokes the core operation exactly once.
3. Reports `RETURN` or `THROW` according to the outcome.
4. Returns the exact value or rethrows the exact exception.

The processor receives normalized `Event`s and prints output. The same processor can be called directly outside advice, proving it **does not depend on join-point APIs**.

**Note:** This is plain Java simulating advice. There is no pointcut parser, bytecode weaving, or automatic AOP engine.

Save file **InterceptionSeparationDemo.java**:

~~~java
import java.io.IOException;

public class InterceptionSeparationDemo {
    record Event(String phase, String operation, String detail) {}

    interface EventProcessor {
        void handle(Event event);
    }

    static final class ConsoleProcessor implements EventProcessor {
        @Override
        public void handle(Event event) {
            System.out.println("[processor] "
                    + event.phase() + " "
                    + event.operation() + " "
                    + event.detail());
        }
    }

    @FunctionalInterface
    interface Work {
        String run() throws IOException;
    }

    static final class AdviceAdapter {
        private final EventProcessor processor;

        AdviceAdapter(EventProcessor processor) {
            this.processor = processor;
        }

        String around(String operation, Work work) throws IOException {
            processor.handle(new Event("BEGIN", operation, "-"));
            try {
                String result = work.run();
                processor.handle(
                        new Event("RETURN", operation, result));
                return result;
            } catch (IOException | RuntimeException error) {
                processor.handle(new Event(
                        "THROW", operation,
                        error.getClass().getSimpleName()
                                + ": " + error.getMessage()));
                throw error;
            }
        }
    }

    static String load(String key) throws IOException {
        System.out.println("[core] load " + key);
        if (key.equals("missing")) {
            throw new IOException("not found");
        }
        return "data-" + key;
    }

    public static void main(String[] args) {
        EventProcessor processor = new ConsoleProcessor();
        AdviceAdapter adapter = new AdviceAdapter(processor);

        try {
            String value = adapter.around(
                    "Catalog.load", () -> load("ok"));
            System.out.println("[caller] " + value);
        } catch (IOException error) {
            System.out.println("[caller] " + error.getMessage());
        }

        try {
            adapter.around(
                    "Catalog.load", () -> load("missing"));
        } catch (IOException error) {
            System.out.println("[caller] "
                    + error.getClass().getSimpleName()
                    + ": " + error.getMessage());
        }

        processor.handle(
                new Event("MANUAL", "Maintenance", "ready"));
    }
}
~~~

Compile and run with JDK 17:

~~~bash
javac InterceptionSeparationDemo.java
java InterceptionSeparationDemo
~~~

**Exact stdout:**

~~~text
[processor] BEGIN Catalog.load -
[core] load ok
[processor] RETURN Catalog.load data-ok
[caller] data-ok
[processor] BEGIN Catalog.load -
[core] load missing
[processor] THROW Catalog.load IOException: not found
[caller] IOException: not found
[processor] MANUAL Maintenance ready
~~~

### 10.1. Why doesn't the processor need to know join points?

`ConsoleProcessor` processes only `Event`. It uses no method-signature APIs, targets, proxies, continuations, or weavers. Unit tests can call `processor.handle(new Event(...))` without spinning up an AOP environment.

This is **reusability by processing contract**, not merely multiple advices copy-pasting a log statement.

### 10.2. Why should the adapter keep the forwarding responsibility?

`AdviceAdapter` owns invoking `work.run` and preserving the return/throw contract. If the handler called `work.run` itself, the handler would depend on continuation mechanisms and have to understand every interception point kind.

For **pure observers**, keeping `proceed` control out of the handler prevents accidentally calling the original twice or skipping it.

### 10.3. The processor can be called outside AOP

The line `MANUAL Maintenance ready` is emitted directly from `main` via the same `EventProcessor`. That is concrete proof that processing logic is **reusable at a non-AOP boundary**.

In real apps, manual events should carry a distinct classification to avoid mixing with method-execution events, e.g., an explicit `eventKind`.

### 10.4. Limitation regarding processor errors

`ConsoleProcessor` in the example does not intentionally throw. If `processor.handle` throws a `RuntimeException` on the `RETURN` branch, the adapter's `catch` would treat the **processor error** as if it came from `work`, and call `processor` again to emit `THROW`. If the processor fails again, the second exception can mask the first.

This shows: **separating classes is not enough; you must design the observer's failure boundary separately from the business call**. A later section develops an explicit best-effort policy to prevent false failures or unexpected masking.

## 11. Do not confuse “API independence” with “failure independence”

A handler that never imports `JoinPoint` can still:

- Throw `RuntimeException` from its sink.
- Block on I/O.
- Deadlock if a callback invokes an advised point.
- Use unsafe shared mutable state.
- Read inappropriate sensitive data.
- Slow down every observed method.

Thus you also need boundaries around **failure policy, latency policy, and state ownership**, alongside data-type boundaries.

## 12. A processor can specialize in policy, yet must not arbitrarily alter business outcomes

A shared service can:

- Classify events.
- Normalize operation naming.
- Sanitize metadata.
- Record metrics.
- Handle valid/invalid events.
- Route to one or more event sinks.
- Manage batching or buffering when designed to do so.

If it must **decide whether a business operation may proceed**, it is no longer a pure observational event processor. A clearer approach defines a **`PolicyDecision`** returned by a policy service, letting the advice interpret the decision and call or skip continuation per the interception contract.

Conceptual example:

~~~text
Advice:
    input = normalize(joinPointContext)
    decision = policy.evaluate(input)
    if decision is REJECT:
        return or throw according to API contract
    else:
        proceed exactly once
~~~

Preserve the distinction between a **side-effect observation handler** and a **control policy service**. Both can be shared, yet never hide execution-flow-altering authority behind an ambiguous `handle` name.

## 13. Event contracts need clear semantics

Commonly useful fields:

| Field | Meaning | Appropriate source |
|---|---|---|
| `eventKind` | Invocation, callback, submission... | Adapter |
| `operation` | Stable name describing the work performed | Adapter/normalizer |
| `phase` | BEGIN, RETURN, THROW, COMPLETE... | Advice boundary |
| `outcome` | SUCCESS, FAILURE, RECOVERED... per contract | Outcome owner |
| `correlationId` | Correlation across multiple events | Context scope |
| `errorCategory` | Normalized error group | Error mapper |
| `elapsedNanos` | Duration at a defined measurement boundary | Timer owner |
| `attempt` | Retry attempt number if applicable | Retry owner |

Not every event needs every field. Define a **schema version** or distinct event types when semantics diverge significantly, rather than forcing everything into one giant record full of undocumented nulls.

A processor is reusable because it receives a **semantically stable contract**, not because it takes `Object` and guesses via `instanceof`.

## 14. One shared service can serve multiple adapter types

A method-execution adapter knows how to invoke a method continuation. A callback-execution adapter knows how to run a callback. They may differ in method signatures and exception models, yet emit the same `Observation` for one shared handler.

~~~text
MethodAdapter:
  before target.run()
  after target.run()

CallbackAdapter:
  before callback.run()
  after callback.run()

Both:
  SharedProcessor.handle(Observation)
~~~

Do not merge both into one giant advice checking “if callback do A, if method do B” when return/throw boundaries differ. Keep **small adapters** feeding one **shared processor**.

## 15. Java 17 example #2: one service, two adapter types

The following program contains:

- One **`SharedObservationService`** recording structured events.
- One **`MethodAdapter`** calling a `Supplier` and emitting BEGIN/RETURN/THROW.
- One **`CallbackAdapter`** running a `Runnable` and emitting BEGIN/RETURN/THROW.
- An event buffer printed at the end, proving all events flow through the same service.

Callbacks in the example are **invoked synchronously on purpose** for deterministic stdout; this illustrates the **callback execution boundary**, not an async scheduler.

Save file **SharedHandlerReuseDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

public class SharedHandlerReuseDemo {
    record Observation(String source, String operation, String phase) {}

    interface ObservationService {
        void accept(Observation event);
    }

    static final class SharedObservationService
            implements ObservationService {
        private final List<Observation> events = new ArrayList<>();

        @Override
        public void accept(Observation event) {
            events.add(event);
        }

        void printSnapshot() {
            for (Observation event : List.copyOf(events)) {
                System.out.println("[event] "
                        + event.source() + " "
                        + event.operation() + " "
                        + event.phase());
            }
        }
    }

    static final class MethodAdapter {
        private final ObservationService service;

        MethodAdapter(ObservationService service) {
            this.service = service;
        }

        String invoke(String name, Supplier<String> operation) {
            service.accept(new Observation("METHOD", name, "BEGIN"));
            try {
                String result = operation.get();
                service.accept(
                        new Observation("METHOD", name, "RETURN"));
                return result;
            } catch (RuntimeException error) {
                service.accept(new Observation(
                        "METHOD", name,
                        "THROW:" + error.getClass().getSimpleName()));
                throw error;
            }
        }
    }

    static final class CallbackAdapter {
        private final ObservationService service;

        CallbackAdapter(ObservationService service) {
            this.service = service;
        }

        void invoke(String name, Runnable callback) {
            service.accept(new Observation("CALLBACK", name, "BEGIN"));
            try {
                callback.run();
                service.accept(
                        new Observation("CALLBACK", name, "RETURN"));
            } catch (RuntimeException error) {
                service.accept(new Observation(
                        "CALLBACK", name,
                        "THROW:" + error.getClass().getSimpleName()));
                throw error;
            }
        }
    }

    public static void main(String[] args) {
        SharedObservationService service =
                new SharedObservationService();
        MethodAdapter methods = new MethodAdapter(service);
        CallbackAdapter callbacks = new CallbackAdapter(service);

        String value = methods.invoke("Catalog.find", () -> {
            System.out.println("[target] find");
            return "item-1";
        });

        callbacks.invoke("onComplete", () ->
                System.out.println("[callback] got " + value));

        try {
            callbacks.invoke("onError", () -> {
                throw new IllegalStateException("callback failed");
            });
        } catch (IllegalStateException error) {
            System.out.println("[caller] " + error.getMessage());
        }

        service.printSnapshot();
    }
}
~~~

Compile and run:

~~~bash
javac SharedHandlerReuseDemo.java
java SharedHandlerReuseDemo
~~~

**Exact stdout:**

~~~text
[target] find
[callback] got item-1
[caller] callback failed
[event] METHOD Catalog.find BEGIN
[event] METHOD Catalog.find RETURN
[event] CALLBACK onComplete BEGIN
[event] CALLBACK onComplete RETURN
[event] CALLBACK onError BEGIN
[event] CALLBACK onError THROW:IllegalStateException
~~~

### 15.1. One service does not need to know how original calls work

`ObservationService` only has `accept(Observation)`. It neither invokes `Supplier.get` or `Runnable.run` nor depends on any `JoinPoint` object. Each adapter owns **continuing its operation per its own contract**.

### 15.2. Same service maintains a unified event stream

Both `MethodAdapter` and `CallbackAdapter` use the **same instance** of `SharedObservationService`. Hence `printSnapshot` prints both `METHOD` and `CALLBACK` events in invocation order in the demo.

In concurrent environments, `ArrayList` is not thread-safe. Use a handler implementation with an appropriate concurrency model or serialize access if multiple threads call `accept`.

### 15.3. Callback registration and callback execution must remain distinct

In the example, `callbacks.invoke` actually runs `Runnable.run`, so `CALLBACK BEGIN/RETURN` reflects **when the callback executes**. Advice seeing only a **callback registration** method does not share the same semantics.

If callbacks run on an executor, the adapter/handler must sit at the callback execution boundary while managing context and cancellation accordingly.

### 15.4. Do not let the handler decide whether to invoke continuation

If `SharedObservationService` accepted `Runnable` and called `run` itself, it would become an orchestration layer, blurring who holds retry or short-circuit authority. In the illustration, **adapters retain invocation ownership** and the handler **processes `Observation`s only**.

If policy orchestration is truly needed, create a separate interface such as `ExecutionPolicy` or `RetryCoordinator` with a clear contract.

## 16. Watch out for service errors on the success path

Both demo programs use benign handlers, so a naive pattern looks like:

~~~text
try:
    result = proceed()
    processor.handle(RETURN)
    return result
catch:
    processor.handle(THROW)
    rethrow
~~~

However, if `processor.handle(RETURN)` throws an error, `catch` mistakes it for an error from `proceed` and emits a spurious `THROW`. An **observer failure** is then recorded as a business operation failure.

One fix is **scoping `try/catch` strictly around the Original call**:

~~~text
try:
    result = proceed()
catch businessError:
    safelyObserve(THROW, businessError)
    throw businessError

safelyObserve(RETURN, null)
return result
~~~

Separating the two failure sources prevents metrics from reporting “business operation failed” simply because a sink errored.

### 16.1. Do not choose fail-open automatically for every concern

If a service merely sends best-effort metrics, ignoring sink failures (after logging diagnostics via an appropriate channel) may be acceptable. If it enforces safety checks or mandatory audits, a fail-closed policy may be required.

Thus failure isolation is an **explicit contract**, never blind `catch(RuntimeException)` swallowing. Distinguish **observation-system errors** from **business errors** in logs, metrics, and caller results.

## 17. Preserving exceptions and return values

Purely observational advice should preserve:

1. **Number of Original invocations**: exactly once when no other control policy applies.
2. **Return value**: exact same data, never substituted with a fallback.
3. **Exception type and identity** per contract.
4. **Cause and suppressed exceptions** if translation or cleanup occurs.
5. **Original side effects**: never duplicated by accidental advice retries.

A handler wanting exception details can receive a normalized `ErrorSummary`, while the adapter rethrows the original error. Never catch all `Exception`s and return `null` just to spare the handler from error paths.

### 17.1. Errors are also control paths to consider

An observer may use `finally` to clean up or record duration, yet must not catch `Throwable` and turn VM errors into success. Under resource exhaustion, the logger itself may fail. There is no guarantee an observation event succeeds after every kind of error.

## 18. One adapter should not own both fallback and metrics policies

If a single advice:

- Validates inputs.
- Retries.
- Converts exceptions into fallbacks.
- Measures latency.
- Redacts arguments.
- Sends events.
- Opens transactions.

then extracting `ObservationService` alone will not make the design clean. Split **concerns** into contracts with clear ownership:

~~~text
Guard decision
Retry policy
Transaction boundary
Observation
Error mapping
~~~

Each part should have clear responsibility; precedence among aspects should reflect semantics, not alphabetical class names. Shared processors must not gradually become dumping grounds for unrelated policies.

## 19. Separating shared processing from business services

A common misunderstanding: “Separating interception mechanisms from shared processing services” **does not mean moving business algorithms into aspects**.

Business services should still express business logic:

~~~text
CatalogService.load
PaymentService.pay
InventoryService.reserve
~~~

A shared `ObservationProcessor` handles **observation**, not deciding payment amounts or inventory quantities, unless a specialized policy API explicitly calls for it.

An aspect should not turn all business code into callbacks fed into an unreadable “universal service”. AOP fits cross-cutting functions with clear selection boundaries.

## 20. Shared services need not be singletons

Multiple adapters reusing one interface does not force every invocation to share **the same instance**.

Possible scopes:

| Processor scope | When appropriate | Risk |
|---|---|---|
| Stateless singleton | Pure processing or forwarding to thread-safe sinks | Must guarantee thread safety |
| Per-request | Accumulator within one logical request | Needs propagation and cleanup |
| Per-invocation | Temporary state per call | High allocation on hot paths |
| Per-target | State tied to target object | Not equivalent to per-request |
| Per-thread | Worker-thread state | Thread pool reuse and async boundaries |
| External shared store | Events stored out-of-process | Backpressure, idempotency, failure semantics |

**Reusing an interface/implementation does not mean unconditionally sharing mutable state.**

A stateless processor can be shared across adapters without request mixing. A processor accumulating `List<Event>` like the second example must constrain concurrency and lifetime.

## 21. Concurrency and state ownership

If multiple threads invoke a shared handler concurrently, identify every mutable object:

- Event counters.
- Queues.
- Metadata caches.
- Sampling filters.
- Formatters with internal buffers.
- Correlation maps.
- Batch accumulators.
- Connections/sessions to sinks.

A handler using non-thread-safe `HashMap` or `ArrayList` in a sequential demo does not magically become thread-safe when invoked from multi-threaded server advice.

Design options:

- Stateless processors with immutable events.
- Thread-safe queues or appropriate collections.
- Serial executors with bounded capacity.
- Scoped locks.
- Per-invocation buffers when genuinely needed.
- Backpressure or sampling under high volume.

Do not paper over risks with `synchronized` around the entire handler if I/O is slow or may re-enter advised points: that causes contention or deadlocks.

## 22. Context propagation does not belong arbitrarily inside the processor

The adapter at the interception boundary knows:

- Which point is being invoked.
- The current thread/scope.
- Whether a continuation exists.
- When a method returns or yields a `Future`.

A shared handler generally should not read an undeclared `ThreadLocal` to guess `requestId`; hidden dependencies break unit tests and lose correlation across async callbacks.

Instead, let the adapter or context extractor create a **sanitized immutable context snapshot** and attach it to `Event`.

~~~text
Advice extracts ContextSnapshot
        |
        v
Observation(Event, ContextSnapshot)
        |
        v
SharedProcessor
~~~

For async, a method returning a `Future` does not mean work is done. Scheduling adapters and completion adapters sit at different boundaries; the processor simply receives events clearly tagged by kind.

## 23. Nested calls and reentrancy

Suppose a processor records events by calling a method that the pointcut also selects:

~~~text
Advice for businessMethod
   -> SharedProcessor.handle
      -> EventSink.write
         -> Advice for EventSink.write
            -> SharedProcessor.handle
               -> ...
~~~

This can trigger unwanted infinite recursion.

Solutions:

- Exclude processor/sink infrastructure methods from the pointcut where supported.
- Avoid having the handler invoke the same intercepted operation directly.
- Use a reentrancy guard scoped to execution when needed.
- Ensure guards reset in `finally`, including on error paths.
- Test nested invocations and multi-threaded calls.

A global static boolean like `isLogging` can accidentally block events on **other threads**, so never use it as an undesigned per-invocation guard.

## 24. Do not confuse callback registration with callback execution

When an API registers a callback, advice around **registration** knows only that the callback was submitted. It does not know whether the callback:

- Started running.
- Completed.
- Threw an error.
- Was cancelled before running.
- Ran on which thread.
- Passed through another wrapper.

If a shared processor serves both `METHOD` and `CALLBACK`, adapters must set `eventKind` and `phase` accurately. Never label a `REGISTRATION` event as `CALLBACK_SUCCESS`.

A callback wrapper can emit execution-time events, yet never promise every AOP tool intercepts lambdas/async callbacks automatically without a supporting join-point model.

## 25. Timing services and boundary differences

A `DurationProcessor` computes latency accurately only when adapters supply matching timestamps:

~~~text
Method execution:
   enter method -> return/throw method

Async task:
   task starts -> task completes

Logical request:
   request accepted -> final completion
~~~

If a method returns `CompletableFuture`, handle-return time differs from future-completion time. A shared service can process `DurationEvent`s from all three, provided **adapters record the exact kind and interval**.

Prefer monotonic time sources for in-process durations; avoid arbitrary wall-clock timestamp differences treated as reliable latency.

Handlers must not sample `System.nanoTime` during batch processing assuming it marks actual task completion. If events are buffered, handler receipt lags behind the real event boundary.

## 26. Per-request state and context lifecycle

When correlation IDs are needed, processors can receive them via `Event`. Avoid storing `currentRequestId` in a singleton processor field because concurrent requests overlap.

`ThreadLocal` can fit synchronous call stacks, provided:

- Removed/restored when scope ends.
- Account for thread-pool reuse.
- Async work may run on different threads.
- Nested scopes restore prior values.
- Cancellation and failure paths clean up properly.

**A shared processing service is not automatically the context owner.** Receiving `Event`s with explicit correlation IDs keeps code and tests far easier to verify.

## 27. Adapters normalize technical data; processors normalize policy

Two types of normalization should stay distinct:

**Technical normalization (adapter):**

- Method names into operation codes.
- Signatures into neutral metadata formats.
- Runtime errors into error categories/summaries.
- Method executions into `eventKind = METHOD`.
- Callback executions into `eventKind = CALLBACK`.

**Policy normalization (processor):**

- Filtering out unstored events.
- Computing technical priority levels.
- Redacting per data classification.
- Applying sampling.
- Routing events by type.
- Aggregating metrics or dispatching to appropriate sinks.

Exact placement depends on the system; the rule of thumb is **adapters know the mechanism, processors know shared processing policies**.

## 28. Fail-open and fail-closed must be intentional choices

An observation processor recording failure metrics may choose fail-open: if the metrics sink fails, do not break business operations. Mandatory audits may choose fail-closed, requiring an **explicit contract** and dedicated tests.

Risks of shared processors:

- Throwing after business success causes callers to see a new failure.
- Throwing inside `catch`/`finally` masks the original error.
- Blocking too long slows down every intercepted call.
- Unlimited sink retry policies stall business calls.
- Swallowing all `Throwable`s hides severe incidents.

A sound architecture often includes an **`ObserverFailurePolicy`** or equivalent to separate handler errors from continuation errors. No single policy suits both best-effort logging and mandatory security/auditing.

## 29. For async processing, avoid queueing raw `JoinPoint`s

Advice might push events onto a queue for later processing. Pushing **raw join-point objects**, targets, or mutable argument arrays means:

- Data may be mutated before the handler processes it.
- Raw arguments may hold tokens or private data.
- Targets may be retained longer than needed.
- Downstream processing couples to engine APIs.
- If a join point is valid only within an execution scope, delayed access violates contracts.

Create an **immutable snapshot** right at the interception boundary containing only meaningful, redacted, thread-safe fields.

If the event sink is asynchronous, define which events require durable delivery and what overflow/backpressure policies apply. `accept()` returning normally does not prove an event is durably persisted.

## 30. Versioning the contract between adapters and processors

As adapters multiply, the `Event` contract becomes a shared interface. Adding a `CANCELLED` phase or `callbackId` field requires:

- Defining semantics and defaults for new fields.
- Ensuring old handlers do not mistake `CANCELLED` for `FAILURE`.
- Distinguishing unknown values from empty values.
- Keeping consistent mappings across adapters.
- Testing schema compatibility.
- Versioning if events cross the network or require long-term storage.

Do not simply change a `String phase` in one advice and make processors parse it with vague conditionals. Documented enums or event types catch mistakes earlier; if events need multi-version compatibility, design explicit serialization/schemas.

## 31. Separating service tests from adapter tests

A major benefit is **two independent test tiers**.

**Testing `SharedProcessor`:**

- Given `BEGIN`/`RETURN`/`THROW` events, produces exact expected outputs.
- Redaction policy works properly.
- Out-of-allowlist events are excluded.
- Concurrent calls behave correctly.
- Handler failures obey fail-open/fail-closed contracts.
- No join-point engine setup required.

**Testing Adapters:**

- Pointcuts/join points match properly.
- Operation metadata is extracted accurately.
- Correct phases are produced.
- Continuation is called the exact right number of times.
- Original returns/throws are preserved.
- Context snapshots are passed properly.
- Scopes do not leak on exceptional paths.
- Callback completion is not emitted when observing only callback registration.

**Integration tests:** activate real aspects/engines to verify end-to-end wiring, selection, ordering, and proxy/weaving coverage.

## 32. Mocking handlers to verify advice accuracy

When adapters depend only on an `EventProcessor` interface, tests can supply a spy storing `Event`s in a `List` or incrementing counters.

A test can assert:

~~~text
originalCount == 1

observedEvents:
  BEGIN
  RETURN

returnedValue == originalValue
~~~

On the exceptional path:

~~~text
original throws E
observedEvents:
  BEGIN
  THROW
caller receives same E
~~~

This is assertion pseudocode, not a runnable Java snippet.

Also check whether **the service is called out of order** or emits duplicate events due to retries, nested advice, reflection wrappers, or double proxies.

## 33. Testing processors without AOP

A processor accepting `Event` can be tested directly:

~~~text
given:
  Event(kind="METHOD", operation="Catalog.load", phase="THROW")

when:
  processor.handle(event)

then:
  sink stores expected safe classification
~~~

This lets learners test processing algorithms, error classification, or schemas without running bytecode weaving.

This does not negate integration tests; it simply makes unit tests **faster and less coupled**. Pointcut scope limits and callback paths still need verification when classes are wired together for real.

## 34. Testing multiple adapters sharing one handler

Verify:

1. Adapter A (`METHOD`) and Adapter B (`CALLBACK`) invoke the same processor.
2. `Event.source`/`eventKind` tags are set accurately.
3. Task completion is never confused with registration.
4. Handler requires no AOP-engine-specific data types.
5. Events from two adapters do not collide unexpectedly on keys.
6. If the service holds shared state, concurrency introduces no races.
7. If the processor filters events, both adapters follow the same schema.
8. If an adapter short-circuits, the handler never fabricates an event claiming Original ran.
9. If an adapter retries, event counts distinguish request vs. attempt.
10. If a callback is cancelled, a proper event is emitted rather than faking `SUCCESS`.

A handler is truly reusable not merely when **code compiles**, but when **semantics remain consistent** across event sources.

## 35. Performance: adapter and processor overhead

Layering improves maintainability, yet does not guarantee speed automatically. Costs can include:

- Dynamic pointcut matching.
- Interceptor dispatch.
- DTO/immutable snapshot allocation.
- Reflection signature inspection.
- String formatting.
- Queue writes and locks.
- Event serialization.
- Sink I/O.
- GC pressure.
- Retries/backpressure.

A hot-path method called millions of times may be unsuitable for rich metadata events on every invocation.

Reasonable optimizations:

- Narrow selection points sufficiently.
- Cache static metadata with proper lifecycles.
- Skip string building when events are dropped by sampling.
- Use minimal snapshots.
- Enforce bounded queues/backpressure.
- Avoid logging raw arguments.
- Measure overhead with all aspects enabled.
- Separate business-path latency from background processing time.

Do not blame all overhead on “AOP” when the main bottleneck is a handler performing synchronous I/O.

## 36. When is AOP unnecessary?

If only one business call needs the handler, invoking the shared service directly can be simpler:

~~~text
BusinessService:
  eventProcessor.handle(...)
  doWork()
~~~

Yet when the same concern spans many boundaries and you want to avoid repetitive glue code, advice can be the right choice.

Do not use AOP solely to invoke a shared service where the application already has an explicit, controllable API. The deciding factor is **whether a selection/interception layer provides real value**.

## 37. Important anti-patterns

**Anti-pattern 1 — Processor receives raw join points.** Not truly independent from the AOP engine; switching engines forces processor rewrites.

**Anti-pattern 2 — One-line advice where all logic sits in a `ThreadLocal`-bound static utility.** Still carries hidden dependencies, hard to test and prone to context leaks.

**Anti-pattern 3 — Handler calls `proceed` itself.** The handler now owns control flow; hard to reuse for callbacks with different contracts.

**Anti-pattern 4 — Processor holds a mutable singleton `currentUser` field.** Concurrent requests mix data.

**Anti-pattern 5 — Splitting classes while catching all exceptions and returning `null`.** Business contracts remain broken.

**Anti-pattern 6 — Processor logs the same event type for callback registration and execution.** Metrics lose meaning.

**Anti-pattern 7 — Shared service reads all raw arguments unconditionally.** Increases coupling and security exposure.

**Anti-pattern 8 — AOP pointcut on `submit` treated as measuring async task completion.** Wrong boundary.

**Anti-pattern 9 — Two adapters both hiding retry policies.** Original may execute far more times than intended.

**Anti-pattern 10 — Handler stores events in an `ArrayList` accessed across multiple workers.** Lacks thread safety despite a clean interface.

**Anti-pattern 11 — Sink exception after `work.run` gets logged as a business `THROW`.** Corrupts telemetry and may mask the original result.

**Anti-pattern 12 — Overly broad pointcut matches `processor.handle` itself.** Triggers reentrancy/recursion.

**Anti-pattern 13 — DTO is a single `String`.** Processor must parse unstructured text, brittle under reuse.

**Anti-pattern 14 — `EventProcessor` used for authorization placed in a post-execution observation hook.** Mandatory policies require the right boundary, not just a shared interface.

**Anti-pattern 15 — Benchmarking the handler alone and assuming weaving overhead matches it.** Must measure actual interception points and event volumes.

## 38. Architecture selection table by need

| Need | Approach to consider |
|---|---|
| Simply add logging across many methods | Thin advice + shared observation handler |
| Process an event from both advice and normal app code | AOP-independent shared `EventProcessor` |
| Multiple join-point types with differing metadata | Dedicated adapters + normalized `Event` DTO |
| Block calls by policy | Policy service + explicit coordinating advice |
| Business-conditioned retry | Retry coordinator with idempotency contract |
| Async callback instrumentation | Wrapper/adapter at callback execution boundary |
| Context propagation | Snapshot + scope owner per thread/boundary |
| Hot-path performance | Sampling, bounded queues, minimal DTOs, real benchmarks |
| Mandatory audit logging | Explicit failure/consistency policy |
| Single call site using handler | Direct service call may be simpler |

This table guides decisions without prescribing a specific engine or syntax.

## 39. Complete test matrix

| Case | What to verify |
|---|---|
| Method matches pointcut | Adapter enters at the right boundary |
| Method does not match | Handler receives no unintended events |
| Original returns normally | Value is preserved unchanged |
| Original throws checked exception | Caller receives error signal per contract |
| Original throws `RuntimeException` | Never swallowed |
| Shared processor fails on `RETURN` | Not misclassified as a business failure |
| Shared processor fails on `THROW` | Does not mask primary error outside policy |
| Pointcut matches `EventSink` | No infinite advice loop |
| Two adapters share processor | Schema remains consistent |
| Callback registered but not yet run | No fake `CALLBACK_RETURN` emitted |
| Async task fails after method return | Completion observed at appropriate boundary |
| Multi-attempt retry | Event counts distinguish request vs. attempt |
| Nested scope | Parent context restored |
| Thread pool reuse | No stale context |
| Stateless singleton handler | Concurrent calls behave properly |
| Handler with mutable cache | Thread safety and lifecycle match needs |
| Full queue | Explicit backpressure/failure policy |
| Sensitive data | Redaction/allowlist enforced |
| Varying woven/proxy paths | Adapter coverage proven |
| Original called via unadvised path | Never claimed to always be observed |

## 40. Checklist for building a shared handling service

- [ ] Clearly defined as an **observation**, **policy**, or **orchestration** service.
- [ ] Does not force handlers to import raw join-point types unnecessarily.
- [ ] Advice preserves continuation/`proceed` invocation per contract.
- [ ] DTO has stable semantics, not a single ambiguous `String`.
- [ ] Clear `eventKind`/`phase` for distinct boundaries.
- [ ] Handler is reused across multiple adapters without duplicating code.
- [ ] Does not retain raw targets/arguments/`Throwable`s unnecessarily.
- [ ] Preserves Original return values and exceptions when acting as an observer.
- [ ] Explicit failure policy for handler/sink.
- [ ] Never logs handler failures as business failures.
- [ ] Policy exists for processor latency, queues, and backpressure.
- [ ] No unsafe singleton mutable request state.
- [ ] Context propagation and cleanup exist for async paths.
- [ ] Pointcuts exclude infrastructure code that causes recursion when needed.
- [ ] Processor unit tests run independently of AOP.
- [ ] Adapter tests cover both normal and exceptional paths.
- [ ] Integration tests cover real proxy/weaving/scheduling paths.
- [ ] Clear metrics and audit semantics: request, attempt, task, or callback.

## 41. Self-check exercises

### Q1 — Where does `proceed` belong?

`SharedObservationService` wants to process `Event`s. Should it call `proceed` directly?

**Answer:** If the service only observes, no. The advice/adapter handles continuation and sends `Event`s to the processor. If orchestration is needed, define a separate policy/orchestrator interface with its own contract.

### Q2 — Same logic across two interception points

Both a method-execution advice and a callback adapter need to normalize `Event`s. Should you copy/paste all processing into each adapter?

**Answer:** No. Each adapter maps its specific metadata into a normalized DTO and calls the shared processor.

### Q3 — Raw join points in handlers

Why can `SharedProcessor.handle(rawJoinPoint)` reduce reusability?

**Answer:** The processor becomes coupled to tool APIs, point kinds, and join-point lifecycles. A normalized DTO keeps the processor independent.

### Q4 — Proxies and targets

An adapter runs only when callers go through a proxy. Can you claim every direct call to the target is observed?

**Answer:** No. Verify actual interception scope.

### Q5 — Processor errors

Original returns normally, yet the processor recording `RETURN` throws `RuntimeException`. Should a business `THROW` be logged?

**Answer:** No if it is merely an observer error. Separate error sources and apply the defined failure policy.

### Q6 — Async completion

A method returns a `Future` normally, then the task fails later. Is `METHOD_RETURN` a task success?

**Answer:** No. Task completion needs its own event at the proper boundary.

### Q7 — Singleton services

A singleton `EventProcessor` stores `currentRequestId` in a mutable field. What is the risk?

**Answer:** Concurrent requests/threads share state and mix data; pass context via `Event` or appropriate scopes.

### Q8 — `ArrayList` in handlers

A `SharedObservationService` uses `ArrayList` to store events while multiple threads call `accept` concurrently. Is this safe?

**Answer:** No. `ArrayList` is not safe for concurrent writes; design thread-safe state/collections instead.

### Q9 — Policy handling

A policy service returns `REJECT`. Who is responsible for skipping continuation?

**Answer:** The advice or an orchestration layer with an explicit contract with the pointcut/interception boundary; never hide it inside an observation handler.

### Q10 — Reentrancy

A processor emits events by calling a method matched by the same pointcut. What can happen?

**Answer:** An infinite advice/processor loop. Use scope exclusions or appropriate reentrancy guards.

### Q11 — Event data

A handler only needs `phase` and `operation`. Should you pass the full unsanitized `args` array?

**Answer:** No. Use minimal snapshots with sensitive data filtered out.

### Q12 — Unit tests

Can you test `Event` classification without running weaving?

**Answer:** Yes, if the processor accepts a stable DTO/interface. Still run integration tests for actual interception points and ordering.

### Q13 — Request vs. attempt

A retry runs Original three times. The handler receives three `FAILURE` events and one `REQUEST_COMPLETE` event. Are the event counts necessarily wrong?

**Answer:** No; if event types distinguish attempts from requests, that can be accurate. Ensure clear names and definitions.

### Q14 — When is advice unnecessary?

Only one method uses `SharedProcessor`, with no automatic point selection needed. Must you use AOP?

**Answer:** No. Calling the service directly is usually simpler.

## 42. Summary

**Separating interception mechanisms from shared processing services** structures AOP so pointcuts/weavers decide **when and where advice enters**, advice/adapters decide **how to translate data and uphold invocation contracts**, and shared processors decide **how to handle normalized data**.

Key principles:

- **Selecting points differs from processing events.** Pointcuts and processors should not be tangled in one large class.
- **Thin yet responsible advice.** It must preserve returns/throws and invoke Original the exact right number of times.
- **Prefer neutral DTOs over raw `JoinPoint`s** whenever processing does not genuinely require engine APIs.
- **One shared service can serve multiple adapters**, including direct non-AOP calls.
- **Reusability does not guarantee thread safety.** State, lifecycle, and concurrency require explicit contracts.
- **An observation service failure is not a business failure.** Choose fail-open vs. fail-closed intentionally.
- **Async registration, execution, and completion are separate boundaries.** Use matching `eventKind`/`phase` values.
- **Pointcuts should avoid intercepting event-processing infrastructure itself** if it causes recursion.
- **Layered testing**: independent processor tests, contract-level adapter tests, then integration in the real runtime.
- **Do not apply AOP everywhere reflexively**: when calling a service directly is clearer, that is often the better choice.

**Self-assessment design question:** *If tomorrow we switch interception tools or add a new join-point kind, can I keep the shared processing service untouched and simply edit or add one thin adapter?*
