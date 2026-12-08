# Choosing Concerns Stable Enough to Separate into an Aspect

## 1. Goal of the architectural decision

In **Aspect-Oriented Programming (AOP)**, an **aspect** centralizes a **cross-cutting concern** that appears at multiple locations across a system. Common concerns include logging at business boundaries, metrics, tracing, access control, transactions, auditing, or resource-limiting mechanisms.

However, **repeating a piece of code multiple times is not enough to turn it into an aspect**. Logic may repeat because multiple use cases share the same business rule, the same algorithm, or the same domain object. Those parts are usually better suited for a service, component, shared function, or explicit business abstraction.

Separating something into an aspect is a decision about **responsibility boundaries**: behavior is moved out of the program body while still being executed by intercepting appropriate points. Therefore, one must consider **rule stability**, **pointcut stability**, **consistency across application sites**, **error contracts**, **testability**, and **the cost of interpreting hidden behavior**.

**Core thesis:** a concern should only be chosen as an aspect when it has a sufficiently general and durable policy, has identifiable application points, depends minimally on the internal details of individual use cases, and delivers consistency benefits that outweigh the complexity of the interception mechanism.

## 2. Foundational AOP terminology

- **Concern:** a system concern or responsibility, such as security or logging.
- **Cross-cutting concern:** a concern that applies across multiple components or processing flows, causing handling code to scatter if written directly at each site.
- **Join point:** a point in program execution where the AOP mechanism can intervene, such as a method call or method execution. Supported join point kinds depend on the mechanism.
- **Pointcut:** a rule that selects a set of join points to apply shared behavior.
- **Advice:** behavior that runs before, after, after returning, after throwing, or around a join point, depending on the AOP model.
- **Aspect:** a unit encapsulating a pointcut together with advice for one or more related policies.
- **Weaving/interception:** the way advice is introduced into the execution path, either via code transformation tools or an intermediary layer such as a proxy/interceptor.
- **Proceed:** the action that allows execution to continue to the next join point/advice chain; calls around proceed can carry different meanings depending on the AOP system.

An important architectural point: **an aspect is not a place to store all shared logic**. It is a place to manage a policy or behavior applied **at selected join points**, usually outside the public business API. If the caller needs to actively choose the policy on each invocation, an explicit API call may be more appropriate.

## 3. Distinguishing three commonly confused kinds of code

| Responsibility Type | Examples | Usually Appropriate Solution |
| --- | --- | --- |
| Shared business rules | Contract discount calculation, pricing, quota validation | Domain service, policy object, business function |
| Reusable infrastructure mechanisms | Data serialization, repository querying, HTTP dispatch | Library, component, adapter |
| Policy applied at multiple boundaries | Recording business outcomes, action-based permission checks, measuring duration | Aspect if selection criteria are met |

For example, "recording the duration of every explicitly marked business operation" can be separated into an aspect because the **observation algorithm** is nearly identical. However, "VIP customer orders receive a 7% discount" is a pricing rule; even if many methods need discount calculation, it should not be hidden inside advice matching methods whose names contain "calculate".

A borderline case is **access control**: the checking and denial mechanism can be an aspect, whereas **deciding whether Alice is allowed to edit document X** must rely on actual policy and resource state, usually requiring an authorization component with an explicit contract. The aspect coordinates at the boundary rather than replacing domain logic itself.

## 4. What does stability mean here?

A sufficiently stable concern does not mean it **never changes**. It means changes are predictable and can be managed in one shared place with minimal unintended side effects.

There are at least four dimensions of stability:

1. **Semantic stability:** the meaning of the behavior does not change when use cases are refactored. For example, "one completion event per operation" is semantically more stable than "printing the name of every private method".
2. **Policy stability:** how the shared part applies is largely uniform; differences are expressed through explicit metadata or policy parameters, not countless `if` branches based on class names.
3. **Pointcut stability:** selected join points represent a meaningful contract rather than depending on package paths, helper names, or volatile internal signatures.
4. **Lifecycle stability:** the advice accurately understands the start, completion, failure, and cancellation boundaries of the work it measures or controls.

A concern can be stable in policy yet unstable in pointcut. For instance, measuring the outcome of a long-running workflow is a durable requirement, yet you cannot simply intercept a method returning a `Future` and treat that return as workflow completion. In that case, you must redesign the observation point or attach an asynchronous outcome observer rather than forcing it into synchronous around advice.

## 5. Screening questions before creating an Aspect

### 5.1. Does the concern truly cut across multiple independent areas?

If only a single use case applies it, explicit code inside the use case is usually easier to read. If multiple independent features require an equivalent policy, AOP can reduce scattering. However, do not use **duplicate line count** as the sole metric: sometimes a few repeated logging lines are reasonable, whereas an aspect with a hard-to-understand pointcut poses a major risk.

### 5.2. Can the policy be described in one short sentence without listing individual use cases?

A suitable policy: "Record exactly one outcome entry with duration for each marked operation." A suspect "policy": "When invoice type is X check A, when order type is Y modify data B, unless the class is in package Z." The latter contains many business branches and is hard to keep stable inside an aspect.

### 5.3. Is there an explicit, reliable pointcut?

Good: operations marked by explicit metadata or a reviewed contract interface. Fragile: every method whose name starts with `process`, every public method, or every method in a package prone to relocation. A good pointcut must also cover **actual call paths**; if part of the business flow bypasses the proxy, the protection/observation goal fails.

### 5.4. Can the advice preserve the behavior of the join point?

For logging or metrics, adding advice generally must not alter the result, exception, or number of business executions. For authorization, the sole intent is to reject unauthorized calls before side effects occur. For transactions or retries, the behavior is part of the contract and must be explicitly documented; never silently turn a read operation into a retry with repeated side effects.

### 5.5. Who owns the lifecycle and outcome?

If a method returns a `CompletionStage`, advice running after method return may measure only the short invocation duration, not the task itself. If the concern needs end-to-end duration, a completion observer or a different point is required. With lazy streams, publisher creation and subscription are two separate moments. If the lifecycle does not align with available join points, AOP should not mask the mismatch.

### 5.6. Can coverage and outcomes be verified?

Can you test that every protected operation is actually intercepted, each operation is measured once, original errors are not swallowed, and helpers are not unintentionally instrumented? If not, the complexity of the aspect may outweigh its benefits.

## 6. Evaluation matrix before deciding

Use the table below as a discussion tool, not a rigid scoring algorithm.

| Criterion | Favorable Signal | Risk Signal |
| --- | --- | --- |
| Needed in many places | Multiple use cases share the same need | Only one specialized caller |
| Uniform policy | One contract and one clear handling approach | Many exceptions based on business type |
| Stable pointcut | Clear boundary/annotation/contract | Package glob or volatile helper names |
| Domain coupling | Needs only minimal metadata | Must read and mutate many business objects |
| Behavior preservation | Advice does not alter result/exception unintentionally | Hidden retries or result modification |
| Lifecycle | Matches invocation or has proper lifecycle observer | Async completion treated as method return |
| Testing | Can verify call counts, errors, and exclusions | Hidden behavior, unknown coverage |
| Composition order | Clear relationship with other advice | Outcome depends on hard-to-control ordering |
| Operability | Clear owner, stable metrics/logs | Duplicate logs, double-counted counters, high overhead |
| Evolvability | Add new use case via explicit metadata | Every feature requires editing multiple `if`s in aspect |

If many cells in the risk column appear together, prefer an explicit component or API, or split the concern into **shared mechanism + separate business policy**. Do not "force enough points" just to use AOP.

## 7. Concerns that are often candidates for an Aspect

### 7.1. Logging at business boundaries

An aspect can receive a stable operation name, timestamp, duration, outcome, and correlation ID, then emit an event following a shared schema. The pointcut should be a meaningful boundary, not every helper method.

What is stable: **the log contract and logging placement**. What varies: the operation name and certain permitted metadata.

Risks: logging all arguments exposes sensitive data, logging success when a method returns an incomplete stage, multiple aspects emitting terminal events causing double counting.

### 7.2. Metrics and tracing

Counting each business operation once or creating trace spans at clear boundaries are classic examples of cross-cutting concerns. The unit must be defined: request, operation, attempt, or dependency call.

Risks: two instrumenters incrementing the same counter, creating two semantically duplicate spans, or mixing synchronous invocation duration with asynchronous completion duration in a single histogram. Having multiple spans can be valid; they must describe **different scopes**.

### 7.3. Authorization at operation boundaries

Authorization advice can obtain the authenticated context, resolve the action and resource, query a policy evaluator, and deny before proceeding. The shared mechanism is **reading context and enforcing the decision**; tenant/resource permission evaluation logic can live in a policy engine or domain boundary.

Risks: bypassing the pointcut, trusting caller-supplied context, confusing authenticated with authorized, ignoring TOCTOU and revoked permissions.

### 7.4. Transaction boundaries

An aspect can begin/end a transaction according to the use case contract. However, a transaction is not just a simple before/after hook: commit, rollback, exception semantics, nested invocations, transaction propagation, and thread affinity all have their own rules. Do not wrap every method in a transaction merely because it calls a repository.

Risks: holding a transaction across async tasks, committing earlier than business requires, or rolling back on errors that violate policy.

### 7.5. Auditing decisions or confirmed events

If many operations require an audit standard and have a reliable commit/decision point, an aspect can help attach metadata and record at the right milestone. However, **durable auditing** is not guaranteed simply by running a logger statement inside advice; storage responsibility, consistency, and failure semantics must be designed separately.

### 7.6. Resource limiting or rate limiting

An aspect can protect an operation boundary with permits/budgets according to policy, but only when the limiting key, permit lifecycle, and release mechanism are well defined. Do not hold a permit tied to a short invocation across long-running work if they belong to two different lifecycles; a long-running task needs task-scoped permit ownership.

## 8. Concerns that usually should not be hidden in an Aspect

**Pricing, tax calculation, discounts:** these are domain decisions; they frequently vary by order type and business rules and should be expressed explicitly in a domain service or policy object.

**Creating/mutating domain state:** advice that automatically changes order status after any method named `save` makes behavior hard to verify and makes transaction invariants hard to uphold.

**Domain-specific business validation:** some structural validation may be a shared mechanism, but rules like "approve order only when inventory and credit limit are satisfied" usually belong to the use case/domain. Do not equate validating every DTO with authorizing every operation.

**Routing execution flow:** if an aspect decides whether to call provider A or B, branches products by customer tier, or computes how refunds work, the business flow is hidden; a strategy/policy object is easier to review.

**Retrying everything by default:** retries can repeat side effects, causing double charges or sending duplicate notifications. Only when a policy has a clear idempotency contract, retryable error types, and attempt limits should a retry mechanism be considered for an aspect.

**Caching every getter:** cache keys, TTL, invalidation, tenant isolation, consistency, and sensitive data vary across operations. Sharing a caching mechanism is not enough to prove a uniform caching policy.

A simple test: **if the aspect is removed, does the business rule lose its meaning or only an infrastructure mechanism?** If logic determining business outcomes is lost, the concern may be in the wrong place. Security enforcement, however, is a special case: it is permitted to alter execution rights according to policy, so the better question is "is the security policy explicitly described and fully covered?"

## 9. Designing pointcuts as an architectural contract

A durable pointcut must be tied to **boundary semantics**. Viable options include:

1. **Explicit annotations:** a method or contract is marked as an operation to observe. Reviewers can see the intent.
2. **Well-scoped business interfaces:** a designated set of public operations belongs to a protected group.
3. **External contract metadata:** controlled registries/configs backed by corresponding tests.
4. **Stable module structure:** package/class pointcuts should only be used when the architecture genuinely guarantees stable naming/scoping.

Example of two hypothetical pointcuts:

~~~text
Fragile: every public method in package *service*
More stable: methods designated as BusinessOperation
~~~

In practice, an annotation placed on an interface may not be visible on the implementation to a tool if it does not look up metadata appropriately. Proxies may not intercept self-invocation; weaving on execution join points has different coverage. You must verify **runtime call paths**, not just pointcuts on paper.

Do not rely on every team remembering to add annotations out of habit. Maintain coverage tests or review checklists comparing the set of protected operations against the instrumented set. Missing a newly added protected method can be more dangerous than keeping a small amount of explicit code.

## 10. Advice must have a very clear contract

### Before

Suitable for checking preconditions, authorizing before side effects, or establishing a defined scope. However, advice must avoid unintended side effects; if it rejects a call, it must throw an exception or return a result according to the contract.

### After returning

Observes that a method returned normally; **it does not imply an asynchronous operation succeeded**. A method returning `Result.Failure` is still a normal return.

### After throwing

Observes exceptions thrown by the intercepted invocation; it may not see background task failures occurring after the method returns.

### Around

Allows measuring time, managing scope, or coordinating `proceed`. This is powerful yet risky: advice can accidentally call `proceed` twice, alter exceptions, hold locks too long, block the call, or affect the return type.

A contract should explicitly state:

~~~text
An invocation subject to advice:
  - join point selection and exclusion rules
  - required metadata
  - permitted proceed count (usually exactly one)
  - start/end boundaries being measured
  - behavior on normal return, synchronous error, async failure
  - how result/exception is preserved
  - when scope is created and closed
  - observer overhead and failure policy
~~~

If you cannot write a concise contract without depending on conditions of every new feature, re-evaluate the stability of the concern.

## 11. Java 17: illustrating separating a concern with a stable contract

This example uses a JDK dynamic proxy to demonstrate AOP independently of any specific library. We want to log **start and outcome for each marked operation**, without logging helpers or every method. The logging policy is stable and reusable across operations, while the decision of how to normalize an order ID remains inside the business implementation.

Create file **StableAspectDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public final class StableAspectDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface BusinessOperation {
        String value();
    }

    interface OrderService {
        @BusinessOperation("order.submit")
        String submit(String orderId);

        String status(String orderId);
    }

    static final class RealOrderService implements OrderService {
        @Override
        public String submit(String orderId) {
            return "SUBMITTED:" + normalize(orderId);
        }

        @Override
        public String status(String orderId) {
            return "PENDING";
        }

        private String normalize(String orderId) {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("missing order id");
            }
            return orderId.trim();
        }
    }

    static final class OperationLogAdvice implements InvocationHandler {
        private final OrderService target;

        OperationLogAdvice(OrderService target) {
            this.target = target;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            BusinessOperation mark =
                    method.getAnnotation(BusinessOperation.class);

            if (mark == null) {
                return invokeTarget(method, args);
            }

            String name = mark.value();
            System.out.println("BEGIN " + name);
            try {
                Object result = invokeTarget(method, args);
                System.out.println("END " + name + " outcome=success");
                return result;
            } catch (Throwable failure) {
                System.out.println("END " + name
                        + " outcome=failure type="
                        + failure.getClass().getSimpleName());
                throw failure;
            }
        }

        private Object invokeTarget(Method method, Object[] args)
                throws Throwable {
            try {
                return method.invoke(target, args);
            } catch (InvocationTargetException wrapper) {
                throw wrapper.getCause();
            }
        }
    }

    public static void main(String[] args) {
        OrderService service = (OrderService) Proxy.newProxyInstance(
                OrderService.class.getClassLoader(),
                new Class<?>[] { OrderService.class },
                new OperationLogAdvice(new RealOrderService()));

        System.out.println("status=" + service.status("O-9"));
        System.out.println("result=" + service.submit(" O-9 "));

        try {
            service.submit(" ");
        } catch (IllegalArgumentException error) {
            System.out.println("caller_error="
                    + error.getClass().getSimpleName());
        }
    }
}
~~~

Compile and run with Java 17 or later:

~~~bash
javac StableAspectDemo.java
java StableAspectDemo
~~~

Deterministic stdout:

~~~text
status=PENDING
BEGIN order.submit
END order.submit outcome=success
result=SUBMITTED:O-9
BEGIN order.submit
END order.submit outcome=failure type=IllegalArgumentException
caller_error=IllegalArgumentException
~~~

**Explanation:**

- The `BusinessOperation` metadata is the **join point selection marker**; only the `submit` method is instrumented according to the logging policy. The `status` method emits no log, and `normalize` performs only its domain task.
- The advice invokes the target **once** and returns the result intact; on error, it rethrows the original cause unwrapped from `InvocationTargetException` so the exception contract is preserved.
- The logging behavior does not need to know how order IDs are normalized. If the normalization algorithm changes or is split into multiple helpers, the log emission at the operation boundary remains accurate.
- The policy in this example only assumes "normal method return" equals a synchronous invocation `success` outcome. If a method returns a `Result` containing failure or an incomplete `CompletionStage`, an appropriate outcome observer must be designed; do not reuse this advice verbatim to report asynchronous business completion.
- `System.out` is used for verifiable stdout. In real production systems, use a structured logger with a stable schema, redaction, log levels, log budgets, and observer error handling.
- The proxy only intercepts calls through the interface proxy. Calling `RealOrderService` directly bypasses the advice; other weaving mechanisms have different join point sets. This is a teaching model, not a guarantee of global interception.

What makes this logging concern suitable for an aspect is not that it takes only a few lines, but that **its semantics, required inputs, pointcut, and observed outcomes all remain stable as the domain evolves**.

## 12. Comparing before and after approaches

**Before separation:** each use case writes its own start, end, duration, and error classification lines. If a team forgets a `finally` block, logs may lack an outcome; if a correlation field is added, multiple places must be edited.

**After separating a stable concern:** business methods clearly declare their boundaries, and a shared advice emits events following a schema. Adding an operation may only require declaring metadata and coverage tests. Conversely, callers must understand that advice will run; design documentation and observable runtime weaving/proxy behavior are required.

| Attribute | Written per Use Case | Aspect at Clear Boundaries |
| --- | --- | --- |
| Location of logging policy | Scattered | Centralized |
| Adding uniform metadata | Edit many places | Edit one advice/schema |
| Visibility of behavior in method | Explicit | Requires knowing pointcut |
| Risk of missing logging | Individual methods may forget | Join points may be missed |
| Preserving business results | Directly visible | Requires testing advice |
| Changing domain algorithm | Minimal impact on mechanism | No pointcut change if boundary stays stable |
| Diagnostic consistency | Depends on individual authors | Uniform schema |
| Abstraction cost | Low for few sites | Worthwhile across many suitable sites |

AOP does not eliminate all scattering. Certain specialized details such as business errors with specific codes still need to be supplied by business logic/policy. Do not turn a shared aspect into a container for per-use-case conditions just to keep all logic in one class.

## 13. When mechanism and policy need to be split in two

A durable model for concerns with multiple variants is:

~~~text
Business operation
   -> AOP advice at boundary
      -> supplies trusted context, action, resource
      -> invokes designated Policy / Strategy
      -> applies shared decision
   -> proceed or deny
~~~

For example:

- The aspect knows **when** to check authorization; the policy engine knows **who can do what on which resource**.
- The aspect knows **when** to start/stop a metric; business metadata provides the operation name/outcome code.
- The aspect knows **when** to start a transaction; the transaction policy specifies read-only, propagation, or rollback conditions.
- The aspect knows **when** to request a rate-limit permit; the rate-limit policy defines the key/quota/time window and permit lifecycle.

Splitting this way lets policies evolve without forcing the pointcut into a class-name `if/else` matrix. However, do not split at all costs: when only one operation has a highly specific need, an explicit API is simpler and less risky.

## 14. Aspect ordering and its impact on the decision

An operation may be subject to multiple concerns simultaneously:

~~~text
TracingAdvice
  -> AuthorizationAdvice
     -> RetryAdvice
        -> TransactionAdvice
           -> businessOperation
~~~

Simply changing the order can alter observed behavior:

- **Authorization outside retry:** checks permissions once before all attempts; consider whether permissions can expire between retries.
- **Authorization inside retry:** re-checks on each attempt; useful in some contexts but carries different cost and failure semantics.
- **Timer outside retry:** duration includes all attempts and waiting time between them.
- **Timer inside retry:** produces one sample per attempt, which must be named as attempt duration.
- **Transaction outside retry:** may hold the same transaction across multiple attempts and make proper rollback difficult, whereas an inner transaction has a different scope.
- **Tracing outside/in between:** parent and child spans may cover different scopes; avoid emitting semantically duplicate spans by instrumenting the same work at two layers.

**A concern that is stable in isolation may no longer be stable when combined with other concerns.** Therefore, the decision to extract an aspect must consider composition rules: ordering, nesting, exception propagation, context propagation, and idempotency.

With retries, you must verify whether the business operation tolerates repetition. Do not choose a broad retry aspect simply because "network error handling" appears in many methods; a money transfer operation cannot be arbitrarily retried based solely on exception type.

## 15. Synchronous and asynchronous lifecycles

Around advice wrapping a synchronous method can usually determine entry, return, and throw times. However, when a method merely dispatches work and returns a handle, the **invocation** ends before the **task**.

~~~text
Caller / Aspect                  Worker
--------------                   ---------------------
before proceed()
proceed() -> returns CompletionStage
after returning
caller continues                 task runs
                                 task fails/succeeds
                                 completion callback
~~~

For a logging/metric concern measuring "operation completion time", the shared mechanism must understand the async API kind. Advice running after `proceed` cannot assume the task succeeded. It may need to observe a `CompletionStage`, a `Future` per contract, a lifecycle callback, job completion, or a subscription. For lazy `Publisher`s, creating the publisher does not imply a subscription; do not subscribe yourself just to force measurement.

When attaching callbacks, follow these rules:

- Callbacks may execute on a different thread or immediately at registration time if the stage is already complete.
- Do not hold short-lived invocation locks, transactions, or scopes until long-running work finishes unless the resource contract allows it.
- Do not let an observer throw exceptions that unintentionally alter the result of dependent stages.
- Do not increment business outcome counters on both method return and completion.
- Handle timeout or cancellation does not guarantee the background task has stopped and background resources have been cleaned up.

**If a concern does not share the same lifecycle across application points, it may require multiple explicit adapters rather than one "universal aspect for every method".**

## 16. Scopes, threads, and hidden risks

Some aspects create thread-bound scopes to attach tracing context, security context, or transactions. For synchronous tasks, `try/finally` can ensure cleanup; however, thread pools and callbacks complicate scopes.

Risks include:

- `ThreadLocal` retains data after a call, causing subsequent requests on the same thread to use the wrong context.
- Nested calls remove context without restoring the parent.
- A callback on another thread attempts to close a scope that has caller thread affinity.
- Advice holds a connection or permit until async completion even though the task does not need it.
- Caller context is propagated to a task that outlives token/authorization validity.

The solution is typically to tie the scope to the proper logical operation, pass a minimal immutable snapshot to the worker, create a dedicated worker scope, and clean up on the worker itself. For security, context propagation does not automatically verify permissions; a trusted context source and appropriate reauthorization/expiry rules are needed.

A concern requiring such lifecycle complexity to operate correctly may still be worth separating, but the architectural cost must be recognized upfront.

## 17. Testability as a selection criterion

A suitable aspect should have a focused test suite to uphold its shared contract:

| Scenario | Expectation |
| --- | --- |
| Method within valid boundary | Advice runs the exact specified number of times |
| Helper method outside pointcut | Not unintentionally applied |
| Method returns normally | Result intact, event emitted per contract |
| Method throws exception | Original error propagated, proper cleanup |
| Nested aspects | No duplicate counting, explainable order |
| Retry | Operation and attempts are distinguished |
| Direct target/self-invocation | No unintended bypass |
| New method/new overload | Coverage reviewed and tested |
| Async completion | Difference between return time and completion time preserved |
| Nested scope / thread reuse | Context restored and removed |
| Observer/logger fails | Clear failure policy, does not mask business error |
| Concurrent requests | No shared mutable state mixing outcomes |
| Sensitive inputs | No raw tokens, credentials, or payloads logged |

You should test **runtime pointcut mapping** and several integration paths, not only unit-testing the advice directly. An advice unit test can pass even if the proxy is never wired into the system or a protected method is called directly.

Testing the **proceed** invocation count is especially critical for around advice. When a call is eligible, the target usually runs exactly once; when access is denied before side effects, the target must run 0 times. With an intentional retry policy, multiple executions must be recorded per attempt with idempotency guarantees.

## 18. Observability of the AOP mechanism itself

Aspects hide boilerplate code, yet they also create **behavior not visible in the method body**. Therefore, mechanisms are needed so readers can determine:

- Which aspects apply to a given operation?
- Does the pointcut select the intended join points?
- In what order do the advice layers run?
- Why was a call DENIED, RETRIED, ROLLED BACK, or recorded in a metric?
- How many sources emit the same signal?
- When an aspect fails, how do the business result/exception change?

Maintain concise documentation covering metadata, event/metric ownership, invocation chain diagrams, and effectiveness test results. Avoid logging every interception to "debug the aspect" in production: this easily causes logging loops, data leaks, and extra overhead. Use controlled diagnostic logging with bounded scope and no secrets.

## 19. Performance, coupling, and evolution costs

AOP can reduce duplicated lines, but it does not eliminate cost:

1. Proxies/interceptors/weaving introduce method invocation overhead and can allocate metadata, timers, and closures.
2. Each advice layer can emit logs, metrics, traces, and send to exporters, increasing I/O and GC pressure.
3. Broad pointcuts instrument many unnecessary helpers.
4. Reading parameters via reflection or resolving resources can cost more than a short business method itself.
5. Multiple aspect layers make stack traces and exception flows harder to follow.
6. An aspect holding a list of special cases from many domains becomes a high-coupling bottleneck: Team A edits a policy and alters Team B's behavior.

When evaluating benefits, compare total modification cost, test coverage, readability, runtime overhead, and probability of missing a policy. For small codebases, an explicit interceptor or simple wrapper function may be clearer. Across many modules sharing common boundaries, a well-governed aspect can significantly reduce scattered bugs.

Do not rely on lines of code saved to judge architectural effectiveness. A single aspect altering the behavior of 500 methods can have a far greater blast radius than 500 explicit API calls.

## 20. Signs an Aspect is bloating into a "God Aspect"

Watch out when:

- The pointcut matches nearly every method in the system and uses a long exclusion list.
- Advice contains many `switch`/`if` statements based on class name, method name, customer type, or business state.
- Adding a new use case requires modifying aspect logic instead of merely declaring a contract/metadata.
- The aspect itself reads and writes multiple aggregates/domain objects.
- A single advice simultaneously retries, caches, authorizes, logs, transforms results, and updates the database.
- Nobody can explain the execution order among aspects anymore.
- Multiple teams edit the same aspect whenever individual team business policies change.
- Renaming a helper causes unexpected failures in metrics, transactions, or authorization.
- Tests must spin up massive amounts of infrastructure just to verify one small rule.

How to improve: narrow the pointcut, split by genuine responsibility, move specialized policies into domain services/strategies, and keep advice as a shared-mechanism coordinator. If only a few join points need the policy, replacing it with an explicit API may be easier to evaluate.

## 21. Decision and implementation process

**Step 1 — State the problem in terms of desired outcome.** For example: "Every protected operation must verify permissions before side effects and record an audit decision," rather than "we want to add an aspect to the module."

**Step 2 — Inventory application sites.** How many use cases truly need the concern? Do they share the same contract? Are there business-specific exceptions?

**Step 3 — Write the policy contract.** Specify inputs, outcomes, exceptions, lifecycle, data limits, invariants, and exclusion conditions.

**Step 4 — Evaluate the four stability dimensions.** Do semantics, policy, pointcut, and lifecycle remain intact across a reasonable refactor?

**Step 5 — Compare alternatives.** Could a service, policy object, decorator, explicit interceptor, wrapper function, or middleware satisfy the need more simply? Choose the option with the least coupling and hidden risk for current needs.

**Step 6 — Design an explicit pointcut.** Prefer verifiable contracts/annotations/registries, avoiding scanning all helpers.

**Step 7 — Define composition.** When authorization, transactions, retries, caching, and tracing coexist, specify ordering and outcome/metric ownership.

**Step 8 — Test and measure overhead.** Success, error, nested, async, concurrency, bypass, double counting, and ensuring business code is not altered unexpectedly.

**Step 9 — Roll out in a narrow scope first.** Pick a few representative operations, measure clarity and accuracy, then expand if the policy is truly general enough.

**Step 10 — Maintain governance.** Whenever adding operations, changing metadata, or modifying pointcuts, require impact-scope review and re-run coverage/behavior tests.

## 22. Self-assessment questions

1. A concern applies in three different places, each with its own business conditions. Should all of it go into one aspect? **Usually no**: first separate the shared mechanism from domain policies, then assess whether a stable boundary policy remains worth instrumenting.
2. Adding a helper method triples the number of log entries. What does this indicate? **The pointcut may be too broad or coupled to code structure rather than an operation contract**.
3. Two timers measure the same method—one outside retry and one inside retry. Is this guaranteed to be double counting? **No**, if they respectively measure operation and attempts with clear names/scopes. If both emit the same business-operation sample type, there is a risk of semantic duplication.
4. An aspect measures the duration of a method returning `CompletionStage`. Is that end-to-end duration? **Not necessarily**: the method may only return a handle. An observer following the completion contract is required.
5. An aspect checks roles before a money transfer method, but the method is called directly bypassing the proxy. Is it safe? **No**: enforcement can be bypassed; call paths must be governed and invariants protected at the appropriate location.
6. A logging policy is stable, yet different use cases require redacting different fields. Should AOP be abandoned? **Not necessarily**: a shared schema and metadata allowlist can be separated; do not let the aspect serialize all arguments indiscriminately.

## 23. Design review checklist

- [ ] The concern truly cuts across multiple independent boundaries.
- [ ] There is a stable shared contract, not a collection of disconnected business rules.
- [ ] The pointcut is based on operation semantics, with coverage tests and clear exclusions.
- [ ] The advice accurately knows invocation, completion, failure, and cancellation boundaries.
- [ ] Business results and exceptions are preserved outside intentional modifications.
- [ ] Metric/log/trace ownership is defined without double counting.
- [ ] Aspect ordering with transactions, retries, authorization, and caching has been verified.
- [ ] The mechanism does not permit bypassing permissions or critical transaction invariants.
- [ ] Context/thread scopes are cleaned up properly; async flows have appropriate propagation.
- [ ] The concern has not turned into a repository of per-use-case `if/else` branches.
- [ ] Logging does not expose sensitive data; metric cardinality is controlled.
- [ ] Performance and behavior have been tested when multiple aspects operate together.
- [ ] A plan exists to review pointcuts and metadata as the program evolves.

**Conclusion:** a concern is a good candidate for an aspect when **the shared rule is more stable than the methods it applies to**, the pointcut expresses business or infrastructure meaning, and the advice has a clear enough contract to preserve correct behavior. AOP is most effective where it **centralizes shared policy** without hiding domain decisions that belong openly in the design.