# Logging at Business Boundaries Instead of Every Method in AOP

## 1. Core Idea

In **Aspect-Oriented Programming (AOP)**, logging is a **cross-cutting concern**: many business operations need to be observed in a consistent way without inserting the same logging block everywhere.

However, **AOP does not mean automatically logging every method**. When an "order placement" task calls dozens of functions to validate data, calculate prices, check inventory, persist state, and send notifications, logging every method entry/exit easily produces hundreds of technical lines while still failing to answer the critical question: *was the order request accepted, rejected, or failed?*

The principle of this lesson:

> Place default observation at **meaningful business boundaries** — where a user action, command, job, or event enters and produces an outcome — and add logs at internal steps only when they genuinely help diagnostics or satisfy operational requirements.

"Boundary" here refers to the **semantic boundary of the operation**, not necessarily the outermost layer of the program or every public method. A message processing execution, a scheduled job run, a transactional use case, or a service operation can be an appropriate boundary. Choosing the cut point depends on the architecture and the question that needs to be observed.

### Distinguishing Easily Confused Concepts

- **Business operation / use case:** an action meaningful to system users or the business, such as "confirm order", "approve expense", or "complete warehouse dispatch".
- **Business boundary:** the entry/exit point with a contract and outcome for that operation, stable enough for aggregation and diagnostics.
- **Join point:** a point in the program where an AOP mechanism can intervene, such as calling or executing a method. Not every business point is automatically a join point supported by an AOP tool.
- **Pointcut:** a rule that selects the join points to intercept.
- **Advice:** behavior applied at the selected point (before, after, when throwing an error, or around).
- **Aspect:** an organized collection of pointcuts and advice serving a cross-cutting concern.

**The purpose of a pointcut here is to select the right operation; the purpose of advice is to record something useful.** Broad coverage is not a logging quality metric.

## 2. Why Does Logging Every Method Usually Backfire?

Consider a simple call path:

~~~text
placeOrder()
    validateCustomer()
    normalizeAddress()
    calculatePrice()
        calculateDiscount()
        calculateTax()
    reserveInventory()
    persistOrder()
    sendConfirmation()
~~~

If advice logs "ENTER/EXIT" for all methods, a single request already generates at least 18 lines (not counting underlying operations). In a real program, recursion, libraries, helpers, and callbacks can make the line count explode. Readers still have to deduce backward which operation is running and whether it ultimately succeeded.

Typical problems:

1. **Signal noise:** low-value events obscure important successes/failures.
2. **Cost:** string formatting, object allocation, I/O writes, indexing, and storage grow with the number of calls, not with the number of business operations.
3. **Hard to correlate:** logging "enter calculateTax()" does not reveal which order request it belongs to without a correlation ID.
4. **Data exposure:** mechanically logging parameters and return values can record passwords, tokens, payment details, or personal data.
5. **Coupling to implementation details:** splitting a method into three helpers changes log volume even though business behavior has not changed.
6. **Duplication or self-invocation:** advice may observe nested calls, and sometimes the log emitter itself matches the pointcut and causes recursion.
7. **Misinterpreting outcomes:** an internal method returning normally does not mean the entire use case succeeded; a helper that fails and is retried successfully does not necessarily mean a failed operation.

Logging every method may only be appropriate for a controlled diagnostic session, a small set of methods, or specialized tracing tools with explicit sampling and budgets. It is not a default business logging policy.

## 3. Where to Choose Business Boundaries?

A good boundary typically has one or more of the following characteristics:

- Has a **stable operation name** reflecting its intent, such as `order.place` or `invoice.approve`.
- Has inputs and results clear enough to classify **success, rejected, failed, cancelled**.
- Can identify who/what initiated it, the correlation ID, and the start time.
- Is close to where the code executes the **use case** or where the task is orchestrated; allows full observation of internal steps.
- Does not change merely because helpers, package structures, or algorithms are refactored.

Suggested mapping table:

| Scope | Where to log? | Events of interest | Level |
| --- | --- | --- | --- |
| User action | Start/end point of use case | "Order accepted" or "rejected" | Default |
| Scheduled job | Single job run, with run ID | "Started, completed, failed, how long it took" | Default |
| Message consumer | Single message/command processing | "Processed, retried, sent to dead-letter queue" | Default |
| External service communication | Important dependency call point | "Timeout, dependency error, retry" | Selective addition |
| Repository, mapper, getter, small validator | Usually not a business boundary | Log only on unusual errors worth diagnosing | Restricted |
| Pure computation steps | Inside an operation | Usually replaced by tests, metrics, or traces when needed | Not default |

For example: an HTTP handler that merely forwards parameters to a use case may be a **protocol** boundary, while the `approvePayment` use case is the **business** boundary. If both are logged, assign clear roles: one record for the transport request, one record for the business outcome, sharing the same trace/correlation ID but with different operations and meanings. Do not emit two equivalent lines just because there are two layers.

For an operation consisting of multiple valid commands, the boundary is not necessarily "a single method". A workflow identifier and dedicated business events may be needed to capture steps spanning multiple processes.

## 4. What to Log at the Boundary?

A valuable record usually expresses **"what happened to an operation?"**, rather than "what function name just ran?".

### Recommended Fields

| Field | Meaning | Example |
| --- | --- | --- |
| `timestamp` | Time the event occurred, with timezone or UTC | `2026-10-20T02:00:00Z` |
| `level` | Log level, separate from outcome | `INFO`, `WARN`, `ERROR` |
| `event` | Stable event type | `business_operation_finished` |
| `operation` | Low-cardinality operation name | `order.place` |
| `outcome` | Contract-defined outcome | `success`, `rejected`, `failed` |
| `duration_ms` | Measured duration, consistent start/end markers | `87.4` |
| `correlation_id` / `trace_id` | Links records from the same processing flow | Context-based ID |
| `error_code` | Stable, sanitized error cause group | `INVENTORY_UNAVAILABLE` |
| `attempt` | Attempt number, if retried | `2` |

Add other fields only when there is a clear purpose and permission to store them: properly sanitized tenant ID, task type, batch size, dependency name, schema version. Do not automatically log entire request/response objects or stack traces for every success.

**Structured logging** (for example, one JSON event per line) enables more accurate querying by operation/outcome/duration than arbitrary string concatenation. Choose stable field names and schemas so dashboards, alerts, and aggregation systems remain usable over the long term.

Illustrative example of a completion record (timestamp, ID, and latency values are for illustration only):

~~~json
{
  "timestamp": "2026-10-20T02:00:00Z",
  "level": "INFO",
  "event": "business_operation_finished",
  "operation": "order.place",
  "outcome": "success",
  "duration_ms": 87.4,
  "correlation_id": "req-7e23"
}
~~~

This is an **example data format**, not the fixed stdout of the Java code later in the lesson. In a real system, you must determine which side emits timestamps, how clocks are handled, how IDs are generated, and the ordering between logging and delivering results to the caller.

## 5. Choosing an Event Strategy: Start and End, or Completion Only?

Three common approaches:

**A. One record when the operation finishes** — usually an effective starting point.

- Includes operation name, outcome, and duration.
- Low log volume, suitable for high-traffic systems.
- Drawback: if the process dies before finishing, there is no completion record; detecting hung operations requires mechanisms outside completion logs, such as active-operation metrics or a watchdog.

**B. One start record + one end record** — suitable for critical or long-running operations.

- The start record helps identify work currently in flight.
- The end record measures the outcome; requires an ID/attempt to pair them.
- Can increase log volume; a missing end line does not by itself prove a specific cause.

**C. Completion record + selective business milestones** — suitable for multi-step workflows.

- Semantic milestones such as `inventory_reserved` and `payment_authorized` are useful if confirmed by the business logic itself.
- Avoid turning every helper call into a "milestone".
- Milestones must distinguish between intended state and state confirmed by the system.

Choose a consistent convention; avoid having one Aspect log success after `proceed()` and another Aspect also log success when the asynchronous result completes, causing every successful operation to be counted twice.

## 6. Pointcuts: Select by Meaning, Not by Method Count

Ways to identify boundaries:

1. **Explicit marking via annotation or metadata** on the method representing the use case. Easy to review and audit scope; avoid marking helpers arbitrarily.
2. **An interface/contract of the business orchestration layer:** every public operation in a designated contract is a boundary, rather than an entire package.
3. **Controlled configuration list of operations:** useful when source code cannot be modified or instrumentation needs configuration.
4. **Package/class conventions:** usable if the architectural structure is truly stable, but should include explicit exclusions for helpers/internal methods.

Overly broad selectors such as "every public method", "every method starting with get", or "every method in all application packages" do not describe business semantics. When implemented via proxies, compile-time weaving, load-time weaving, or another interceptor, the set of join points may differ; verify the **actual instrumented call path**. An internal call on the same object may bypass a proxy-based interceptor; other weaving mechanisms have different characteristics. Do not assume an annotation alone makes advice run: an annotation is metadata, while the AOP mechanism performs interception.

If using annotations, define them strictly:

- `operation` is a stable identifier, such as `order.place`, not a UUID or order ID.
- Apply to specific methods representing use cases; avoid "marking just to cover everything".
- Clarify annotation lookup on interface methods, implementation methods, or inheritance rules; metadata on a method is not always inherited by overriding methods automatically.
- When renaming a method without changing the business operation, try to keep the operation name stable so historical charts do not break.

## 7. Around Advice with Proper Responsibilities

In a synchronous call, typical around advice might do:

~~~text
around(business operation):
    operation = stableBusinessName()
    context = safeCorrelationContext()
    start = monotonicClock()
    try:
        result = proceedExactlyOnce()
        recordFinished(operation, "success", elapsed(start), context)
        return result
    catch KnownBusinessRejection:
        recordFinished(operation, "rejected", elapsed(start), context)
        rethrow
    catch error:
        recordFinished(operation, "failed", elapsed(start), context)
        rethrow
~~~

This is **pseudocode** illustrating where responsibilities sit; function names and error types are not yet defined.

Things to preserve:

- **Do not alter the business result** if the Aspect's role is purely observational.
- **Do not swallow exceptions** and do not turn an error into a successful result.
- **Do not call proceed() twice**, unless retry is genuinely a separate policy with idempotency specifications.
- **Use a monotonic clock** to measure durations (in Java: `System.nanoTime()`), not the difference between wall-clock timestamps that can be adjusted.
- **Keep logging decoupled from business logic:** if the logging system fails, try not to fail the operation unintentionally. The logger error-handling strategy is an architectural decision; errors must not be silently ignored when logging is part of a mandatory audit guarantee.
- **Classify exceptions according to contract:** a validation rejection may be an expected outcome rather than a system failure; do not infer that every `IllegalArgumentException` is a business rejection.

A special point: **normal method return does not always equal business success**. A method might return `Result.Failure`, a "pending" status, or an incomplete `CompletionStage`. Advice must understand the operation's contract to assign the outcome accurately.

## 8. Java 17 Example: Dynamic Proxy Logging Only Methods Marked as Boundaries

The standalone example below uses a **JDK dynamic proxy** as a minimal interception mechanism to illustrate general AOP. Only the `placeOrder` method is marked as a boundary; `findStatus` and internal helpers do not emit business events. This is a learning model, not a full AOP library.

Create the file **BusinessBoundaryLoggingDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.atomic.LongAdder;

public final class BusinessBoundaryLoggingDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface BusinessBoundary {
        String operation();
    }

    interface OrderService {
        @BusinessBoundary(operation = "order.place")
        String placeOrder(String orderId);

        String findStatus(String orderId);
    }

    static final class DefaultOrderService implements OrderService {
        @Override
        public String placeOrder(String orderId) {
            validate(orderId);
            return "ACCEPTED";
        }

        @Override
        public String findStatus(String orderId) {
            return "ACTIVE";
        }

        private void validate(String orderId) {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("orderId is missing");
            }
        }
    }

    static final class BoundaryAdvice implements InvocationHandler {
        private final Object target;
        private final LongAdder totalDurationNanos = new LongAdder();

        BoundaryAdvice(Object target) {
            this.target = target;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {

            BusinessBoundary boundary =
                    method.getAnnotation(BusinessBoundary.class);

            if (boundary == null) {
                return callTarget(method, args);
            }

            String operation = boundary.operation();
            long start = System.nanoTime();
            System.out.println("event=started operation=" + operation);

            try {
                Object result = callTarget(method, args);
                System.out.println("event=finished operation=" + operation
                        + " outcome=success");
                return result;
            } catch (Throwable error) {
                System.out.println("event=finished operation=" + operation
                        + " outcome=failure error_type="
                        + error.getClass().getSimpleName());
                throw error;
            } finally {
                totalDurationNanos.add(System.nanoTime() - start);
            }
        }

        private Object callTarget(Method method, Object[] args)
                throws Throwable {
            try {
                return method.invoke(target, args);
            } catch (InvocationTargetException wrapper) {
                // Propagate the original business error without exposing the reflection wrapper.
                throw wrapper.getCause();
            }
        }
    }

    public static void main(String[] args) {
        OrderService service = (OrderService) Proxy.newProxyInstance(
                OrderService.class.getClassLoader(),
                new Class<?>[] { OrderService.class },
                new BoundaryAdvice(new DefaultOrderService())
        );

        // Unmarked method: emits no business log.
        System.out.println("status=" + service.findStatus("O-100"));

        System.out.println("result=" + service.placeOrder("O-100"));

        try {
            service.placeOrder(" ");
        } catch (IllegalArgumentException error) {
            System.out.println("caller_error="
                    + error.getClass().getSimpleName());
        }
    }
}
~~~

Run with Java 17 or higher:

~~~bash
javac BusinessBoundaryLoggingDemo.java
java BusinessBoundaryLoggingDemo
~~~

Exact output:

~~~text
status=ACTIVE
event=started operation=order.place
event=finished operation=order.place outcome=success
result=ACCEPTED
event=started operation=order.place
event=finished operation=order.place outcome=failure error_type=IllegalArgumentException
caller_error=IllegalArgumentException
~~~

### Key Takeaways from the Example

- The `placeOrder` method carries `@BusinessBoundary` metadata; `findStatus` and `validate` are not logged under the boundary policy.
- The proxy only intercepts calls through the `OrderService` interface; the `validate` helper is called directly inside the implementation. Other mechanisms may provide a different set of join points.
- `Method.invoke` wraps exceptions thrown by the target in `InvocationTargetException`; `callTarget` unwraps it so the caller still sees `IllegalArgumentException`.
- The return value `ACCEPTED` is returned intact; logging does not alter business behavior.
- `LongAdder` shows where duration is recorded using a monotonic clock. The example does not print duration because the value depends on the machine; in a real system it should be fed into a metrics system with clear units and labels.
- `outcome=failure` in the example only means the call threw an exception; it does not yet classify `rejected` per a business contract. In a real program, defined result/error types are needed to distinguish intentional rejections from infrastructure failures.
- `System.out.println` is used solely to produce easily verifiable output. Real logging should use a structured logging API, level thresholds, backpressure protection, and sensitive-data handling policies.
- This is synchronous instrumentation; with asynchronous APIs, returning a handle from a method is not when the operation completes.

## 9. Before and After Observation Points: Enough Events, Avoid Duplication

It should be clear **who is responsible for emitting the primary event of an operation**. If Aspects wrap each other, they may produce different records for the same operation:

~~~text
TracingAdvice -> BoundaryLoggingAdvice -> RetryAdvice -> businessOperation
~~~

In this illustration, a single business call may contain multiple attempts due to retries. If logging sits outside retry, it typically records one outcome for the overall operation; if it sits inside retry, it may record the outcome of each attempt. Execution order and pointcut scope determine the meaning of the results and cannot be guessed from Aspect names alone.

Conventions worth distinguishing:

- **Operation:** a single user or system request to perform work.
- **Attempt:** a single try of an operation, of which there can be multiple during retries.
- **Step:** a meaningful business or infrastructure milestone inside.
- **Dependency call:** a single call to an external service, possibly more than one within an attempt.

For example, an operation that ultimately succeeds after two retries should not by default produce two "order.place failed" events at the operation level. If attempt visibility is needed, emit records named `attempt_failed` and `attempt_succeeded` along with the attempt number and the operation's ID. This ensures alerts reflect real failures rather than discrepancies caused by retry mechanisms.

## 10. Measuring Duration at the Right Level

AOP logging often adds duration, so measurement boundaries must be clearly defined:

| Duration Type | Start | End | When to Use |
| --- | --- | --- | --- |
| Invocation duration | Before `proceed()` | When `proceed()` returns or throws | Measuring synchronous calls |
| End-to-end async duration | When operation is accepted | When final operation outcome is confirmed | Measuring user experience / total workflow time |
| Queue waiting time | When task is submitted | When task starts executing | Analyzing queue congestion |
| Task processing time | When task actually starts | When task actually stops | Analyzing processing workload |
| Attempt duration | Start of attempt | End of attempt | Analyzing retries |

A `CompletionStage` may return within microseconds while the work runs for several seconds. If advice logs success right after `proceed()`, the log may only confirm **successful submission**, not **successful operation**. The appropriate approach is to observe the contract's completion signal or place instrumentation where execution happens; do not call `join()`/`get()` inside advice just to wait for the result, as that breaks asynchronicity.

When a stage times out or is cancelled, distinguish between **handle completed** and **actual task stopped and cleanup finished**. Whichever completion milestone is recorded must be described accurately. With callbacks and lazy publishers, you must also understand the callback or subscription lifecycle before attaching logging; do not subscribe yourself just to trigger logs, as that may cause extra work to run.

## 11. Propagating Correlation Context and Tracking Requests Across Threads

An outcome record may be accurate yet still hard to find if it is not linked to records from other steps. Use a **correlation ID** or **trace ID** across the processing path:

~~~text
request received: correlation_id = C42
  -> order.place: C42
      -> inventory.reserve: C42
      -> payment.authorize: C42
  -> order.place finished: C42, outcome = success
~~~

This is an illustrative diagram. In real implementations:

- Generate or validate the ID at the ingress boundary; do not accept arbitrary client-supplied values without checking length, characters, and trust policy.
- Propagate the ID explicitly across calls; do not use a customer ID as the default correlation ID.
- With thread pools or callbacks, do not assume `ThreadLocal` automatically follows tasks. Capture **immutable context data** and attach/detach the scope on the executing thread using `try`/`finally`.
- Clarify the relationship between logs, distributed tracing spans, and metrics. Logs provide detailed events; traces link operations over time; metrics show error rates and latency distributions. They complement one another rather than replacing one another.
- Do not open a scope bound to the calling thread and keep it alive until background work completes if the scope is not designed for that lifecycle.

Having a trace ID does not mean logs contain enough business information. The `operation`, `outcome`, and `error_code` fields remain essential for business-level queries.

## 12. Data Safety and Cardinality

Boundary logging policies must protect data by design:

**Do not automatically log:** passwords, tokens, authorization headers, session secrets, private keys, payment card details, sensitive document contents, full request/response objects, or stack traces containing personal values. Even an object's `toString()` can leak data.

**Prefer:** fixed operation names, standardized error codes, latency, status, attempt, and policy-compliant correlation IDs. For business identifiers needed for lookup, consider surrogate IDs, governed hashing, and access controls; hashing does not automatically guarantee anonymity.

**Cardinality:** using `orderId`, `userId`, URLs containing IDs, or exception messages as **metric labels** can cause the metrics system to explode in time-series count. Operation names and error codes should belong to a finite set; IDs may appear in logs when permitted, but should not be common statistical labels.

**Log level classification:**

- `INFO`: important completion events, volume-bounded.
- `WARN`: rejections or retries worth noting, though potentially part of expected behavior.
- `ERROR`: abnormal errors or failures affecting operational goals.

Level is not identical to outcome: a `rejected` outcome from a business rule may only be INFO/WARN; an operation that ultimately succeeds after retries may have WARN entries for each attempt. Policy should be based on the nature of the failure and operational goals.

**Log injection:** untrusted user content can contain newlines and forged structure. Use encoders/structured loggers and size limits instead of concatenating raw input into log lines.

## 13. Sampling, Volume, and Operability

Boundary logging can still emit huge volumes of logs. Designs need a **logging budget**:

1. Always retain critical failures under retention policies; high-volume successes may be sampled, provided the sampling rate is known.
2. Use metric counters for successful/failed operation counts and histograms for latency; avoid computing error rates solely from sampled logs.
3. Decide where to handle backpressure: logger queues, buffer limits, drop/fallback policies. A blocking logger can increase operation latency.
4. Configure retention and access permissions by data type; combine timely deletion mechanisms with viewer access controls.
5. Use stable operation names so dashboards do not fluctuate with refactoring. Version event schemas when field changes affect downstream consumers.
6. Base alerts on error rate, latency, throughput, and appropriate business signals; do not alert every time a helper throws an exception that is then handled successfully.

**AOP logging reduces code duplication**, but does not eliminate serialization, storage, or operational costs. Log thresholds and sampling should be designed before scaling up instrumentation.

## 14. Boundary Between Operational Observation Logs and Business Audits

**Operational logs** answer "what happened, why did it fail, how long did it take?". They usually go into observability systems and can be sampled, rotated, and retained with a TTL.

**Business audits** answer "who changed which state, from where, at what time, under what authority?" and may have requirements for completeness, consistency, tamper resistance, and legal traceability.

Do not treat a `logger.info("approved")` call from around advice as definitive proof that an approval transaction has committed successfully. If the operation rolls back after the method returns, or the event is emitted before durable commit, the message may not reflect persisted state.

When guaranteed auditing is required, attach audit recording to confirmed business state boundaries and clearly define transactional/durable event guarantees. AOP can assist by adding metadata, correlation IDs, or common rules, but interception itself does not create atomicity or transactional guarantees.

## 15. Common Failure Cases and Fixes

### Case A: Logging Every Getter, Setter, and Mapper

**Symptom:** log volume spikes when internal algorithms change; no use-case outcome information.

**Fix:** choose pointcuts around operationally meaningful business operations. Place low-level debug/trace logs only where needed for diagnostics, with bounded scope and duration.

### Case B: Wrapping a Method with Retries

**Symptom:** a single request that eventually succeeds causes dashboards to count multiple business failures.

**Fix:** separate operation from attempt; record event names, levels, and advice placement consistent with the tracked outcome. Log attempts separately when needed.

### Case C: After-Returning Logging Success for a Future

**Symptom:** success logs appear before the task has run or when it later fails.

**Fix:** log `submitted` at return time, and `completed`/`failed` at the appropriate result lifecycle hook if a suitable signal exists.

### Case D: Advice Logging All Arguments

**Symptom:** personal data, tokens, or large payloads appear in logs.

**Fix:** schema with allowlisted fields, remove default dumping of all args/return values; apply appropriate redaction/encoding, size limits, and tests for sensitive data.

### Case E: Advice Altering Business Behavior

**Symptom:** logger or serializer throws an exception that masks the original error; observer callbacks mutate returned state.

**Fix:** decouple instrumentation from the business data path; specify explicit reactions when log emission fails. If mandatory audit compliance is required, design the guarantee model explicitly rather than silently swallowing errors.

### Case F: Multiple Aspects with Overlapping Pointcuts

**Symptom:** duplicate logs, unclear ordering, success counts do not match request counts.

**Fix:** designate a single owner responsible for operation-level events; other Aspects add traces/metrics or events at distinct levels with clear names. Test actual wrapping order.

### Case G: Dynamic Operation Names

**Symptom:** every order generates a different operation name; queries and metrics are hard to aggregate.

**Fix:** keep `operation="order.place"` stable; resource IDs go into a separate field with appropriate security rules.

## 16. Testing AOP Logging by Behavior, Not Arbitrary Line Counts

Test meaningful properties:

| Test | Expected Outcome |
| --- | --- |
| Call use case successfully | One operation-level `success` outcome per chosen policy |
| Helper or getter called | No unintended business-operation-level event emitted |
| Use case throws error | One appropriately classified outcome; error still reaches caller |
| Multiple nested calls | Do not double-count one operation; independent operations are distinguished |
| Retry twice then succeed | One final operation-level outcome; attempts counted separately if needed |
| Failure-object return value | Do not log success merely because the method returned normally |
| CompletionStage fails after return | Completion logged as failure if observer is designed for that lifecycle |
| Executor thread reused | Correlation context does not leak from prior task to next task |
| Input contains newlines/tokens/PII | Sensitive data is not written; values do not inject fake log lines |
| Observer/logger throws error | Business result follows defined failure policy |
| Helper refactored | Business event count stays stable if use-case contract is unchanged |

Verify **schema, operation name, outcome, errors, and correlation**. Avoid coupling tests to formatting quirks of an arbitrary logger if the architecture might swap libraries. When testing timing, use controllable clocks or reasonable range assertions; do not rely on exact nanosecond values.

## 17. Project Adoption Process

**Step 1 — List important operations.** Record names, actors/triggers, return contracts, success/failure states, and whether they are asynchronous.

**Step 2 — Choose join points closest to the appropriate boundary.** Ensure actual calls pass through the AOP mechanism; use annotations/contracts if they help control scope.

**Step 3 — Define the event schema.** Choose fixed operation names, outcomes, duration, correlation ID, error code, level, and safe data; also define operation/attempt/step boundaries.

**Step 4 — Write advice that preserves contracts.** Call `proceed()` exactly once; return the result or rethrow the error; measure time according to the true lifecycle; never blindly log args/returns via reflection.

**Step 5 — Add targeted observation.** Add milestones at critical dependencies, retries, or business states only when there is an operational question to answer.

**Step 6 — Test and measure overhead.** Verify no duplication, no data leaks, and no altered results; monitor throughput, latency, log volume, sampling rate, and impact when the logger backs up.

**Step 7 — Maintain policy as the system evolves.** Review annotations/pointcuts during code reviews; protect event schemas and dashboards from accidental method renames.

## 18. Key Takeaways

High-quality AOP logging focuses on **the meaning of an operation**:

- **Right place:** observe at boundaries with a business contract; do not default to every method.
- **Right data:** operation, outcome, duration, correlation, standardized cause, and permitted information.
- **Right lifecycle:** synchronous calls, async tasks, retry attempts, and committed state have different milestones.
- **Right effect:** diagnosable and aggregatable, without duplicating logs, leaking data, hiding errors, or distorting business behavior.

A single `order.place failed` event with a correlation ID, clear error code, and duration is far more useful than hundreds of `enter/exit` lines that fail to show what actually happened.