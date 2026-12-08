# Negative Testing to Detect Out-of-Scope Interception in AOP

## 1. Goal and properly understanding "negative testing"

In Aspect-Oriented Programming (**AOP**), pointcuts select the **join points** where advice will execute. Testing often focuses on the positive path: when a method lies within the selected scope, does the advice execute? Yet an aspect design is only correct when it **does not intercept points outside its scope**.

**Negative testing in this lesson** means actively exercising call paths where an aspect **must not apply**, and confirming no corresponding interception trace occurs. For example, a business-measurement advice must not run when a metric-recording method is called; a retry advice must not automatically repeat a non-idempotent payment submission; a parameter-logging advice must not read secret payloads from methods on an exclusion list.

Key distinctions:

- **Point requiring interception where advice does not run:** **missing coverage bug**, caught by positive testing.
- **Excluded point where advice still runs:** **out-of-scope interception bug**, caught by negative testing.
- **Excluded point where advice does not run because AOP is disabled completely:** insufficient evidence; a positive control must prove the aspect is actually active at permitted points.
- **Advice runs without emitting logs because the logger is disabled:** must not count as proof that advice did not run. Directly observe advice invocations or their characteristic effects using a reliable probe.

Negative testing does not mean merely checking that return values look normal. Unintended advice can run and preserve the return value while inflating cost, leaking data in logs, calling external APIs, altering transaction context, or generating spurious telemetry.

After this lesson, you will be able to list included and excluded points, build test oracles, test proxy/weaving layers under real AOP semantics, use reliable probes and assertions, test multi-aspect interactions, and design regression tests against unintended pointcut widening.

## 2. Defining the two sets of points before writing tests

Let:

- **J** be the set of join points that can appear within the scope of the AOP tool under test.
- **R** be the **required** set: join points that must receive a specific advice.
- **F** be the **forbidden** set: join points that must not have that advice applied.
- **A** be the actual set of join points where the advice applied during the test run.

Two invariants to verify:

~~~text
Required coverage:     R ⊆ A
Forbidden exclusion:   F ∩ A = ∅
~~~

The first condition is positive testing; the second is **negative testing**. Any system seeking confidence in its scope must verify **both**.

Example for an aspect recording business-layer timing metrics:

| Join point or call path | Expected scope | Why? |
| --- | --- | --- |
| Execution of submitOrder | REQUIRED | Business boundary to measure |
| Execution of healthCheck | FORBIDDEN | Not part of measured operations |
| Execution of MetricsExporter.publish | FORBIDDEN | Advice may call exporter itself, causing recursion |
| Execution of passwordFormatter or logSecret | FORBIDDEN | Risk of reading or logging sensitive data |
| Execution of a new component's method | REVIEW | Not yet decided whether to include or exclude |
| Calling submitOrder from a new callback | REVIEW/REQUIRED depending on mechanism | Must verify join point is actually woven |

**R and F are always tied to a specific advice.** One call may belong to R for logging yet belong to F for retry. Do not create a system-wide "forbid all AOP" list without accounting for each aspect's purpose.

Details to lock down for every test case:

1. Join point kind: method execution, method call, or another kind.
2. Signature/type and code location containing the join point.
3. Actual receiver of the call: proxy, target, woven object, or other object.
4. Which aspect/advice is under test, and advice ordering if multiple apply.
5. Test signal used to determine whether advice ran or not.
6. Side effects the forbidden advice could cause if triggered.
7. Build/runtime scope with instrumentation enabled and representative of production.

## 3. Common forms of out-of-scope interception to detect

### 3.1. Overly broad pointcut

For example, an expression selecting "all public methods in the module" may match utilities, health endpoints, loggers, exporters, or new classes added after the pointcut was written.

~~~text
Intended:
  OrderService.placeOrder -> advice
  OrderService.health     -> no advice

After widening pointcut:
  OrderService.placeOrder -> advice
  OrderService.health     -> unintended advice
~~~

A negative test calling health() and asserting advice did not run catches this drift, even when health() still returns normally.

### 3.2. Missing exclusion clauses

A pointcut that both selects business operations and excludes infrastructure can be modeled as:

~~~text
selected = businessOperations AND NOT telemetryInternals
~~~

If the NOT clause is dropped during a refactor, the same logging advice may intercept the exporter method itself. The usual outcome is a log storm or infinite nested recursion.

Negative testing should include dedicated cases for each critical exclusion group rather than testing just one arbitrary case.

### 3.3. Wrong lexical location or join point kind

In AOP models distinguishing method-call from method-execution:

- Advice at a **call site** may run because the calling code matched, even if the called method belongs to another module.
- Advice at **method execution** follows execution of the instrumented method body.
- Scoping clauses like **within** typically restrict the code region containing the join point per the tool's semantics.

A pointcut meant to restrict calling code to module A that also matches call sites in module B is an out-of-scope bug. Conversely, an execution point in a callee does not necessarily share the lexical region of the caller.

Therefore, test cases must specify expecting **no advice at a specific call site** or **no advice at a specific execution**. Asserting only final output makes it hard to tell which point kind was mismatched.

### 3.4. Nested calls triggering advice twice

Suppose an outer business call invokes a child method matching the same pointcut. If policy intends to record **one final outcome per operation**, outcome-recording advice firing on both parent and child emits two events.

~~~text
processOrder  -> RecordFinal?
    reserveInventory -> RecordFinal? (unwanted if merely a sub-step)
~~~

Negative tests should assert **no final event at the child join point**, rather than merely checking that total logs exceed 0. A child trace/span may still be valid if emitted by a different permitted aspect.

### 3.5. Retry applied to non-repeatable operations

A method sending email, creating a payment, or publishing a message may fall outside retry advice scope if it lacks idempotency. If advice runs unintentionally, a transient error can invoke proceed() multiple times.

Negative tests must inject errors and confirm **the number of effect executions** is not multiplied. Do not look only at whether the caller eventually receives an exception.

### 3.6. Recorder, transaction, or context advice touching the wrong lifecycle

An aspect may accidentally open a transaction on a read-only function, hold a connection across a callback, or attach correlation context to a thread pool without restoring it. These bugs can happen even when return values match.

For out-of-scope join points, test cases should assert no transaction begin occurred, context remained unchanged, no resources were opened/closed, and no metrics reserved for selected operations were recorded.

## 4. Test oracle: how do we prove "no advice ran"?

An **oracle** is the condition a test uses to decide pass/fail. Proving something did not happen is harder than observing an event that happened. Hence direct evidence must be engineered.

### 4.1. Use a probe recording advice entry/exit counts

Create an independent probe recording:

~~~text
ADVICE_ENTER: operation-name
ADVICE_RETURN: operation-name
ADVICE_THROW: operation-name
~~~

For points in F, corresponding advice event counts must **equal 0**. For points in R, event counts must match the contract—usually at least one or exactly one in simple checks.

If advice only writes to a logger in production, tests can use an observable recorder/fake. This recorder must **not itself be intercepted by the pointcut under test**.

### 4.2. Combine with target behavior verification

A good test does not only assert advice count equals 0; it also confirms the call path **actually executed**:

~~~text
invoke excludedOperation()
assert targetInvocations == 1
assert adviceInvocations == 0
assert returnValue == expected
~~~

If targetInvocations is also 0, the test may have missed the real call path, rendering adviceInvocations == 0 meaningless.

For side-effect-free operations, use a spy/counting stub to prove the target ran once. For sensitive effects, inspect real resource state and message/charge counts via an appropriate stub or sandbox.

### 4.3. Do not rely on "no log seen"

Absent logs can result from:

- Advice did not run.
- Advice ran, but log level suppressed output.
- Sampling dropped the event.
- Exporter lost the event.
- Async logging had not flushed yet.
- Logger error was swallowed.
- Logger was instrumented itself, causing recursion or deadlock.

Therefore, measuring advice hits directly with a test probe/spy is far more trustworthy. Logs can serve as supporting evidence, never the sole oracle.

### 4.4. Positive control against vacuous tests

Always include at least one case from R on **the exact same configuration and runtime build** to ensure advice is active. For example:

~~~text
Case positive: approvedOperation()
    targetInvocations = 1
    adviceInvocations = 1

Case negative: health()
    targetInvocations = 1
    adviceInvocations = 0
~~~

If both cases yield adviceInvocations = 0, the negative test does not count as valid proof of exclusion; the aspect is likely unregistered or weaving is off.

## 5. Self-contained Java 17+ example: negative testing and positive control

The following program uses **Java Dynamic Proxy** to illustrate interface-based interception. It does not replace general AOP or bytecode weaving. An annotation named Observed represents a test-defined allowlist. The proxy records events when a selected method is intercepted; unselected methods call the target directly.

Cases included:

1. transfer() is in scope: must receive advice.
2. health() is excluded: must receive no advice.
3. emitMetric() is observation infrastructure: must not be instrumented by the same advice.
4. batch() is unselected; it calls transfer() on the target itself. The test demonstrates that internal calls bypass the proxy in this model.
5. Calling raw target.transfer() also bypasses the proxy.
6. A proxy **intentionally matching every method** serves as a mutation: the negative test must detect that health() was intercepted out of scope.

Create **AspectNegativeTestDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

public final class AspectNegativeTestDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Observed {}

    interface Gateway {
        @Observed
        void transfer();
        void health();
        void emitMetric();
        void batch();
    }

    static final class RealGateway implements Gateway {
        private final List<String> events;

        RealGateway(List<String> events) {
            this.events = events;
        }

        public void transfer() {
            events.add("business.transfer");
        }

        public void health() {
            events.add("business.health");
        }

        public void emitMetric() {
            events.add("infrastructure.metric");
        }

        public void batch() {
            events.add("business.batch");
            transfer(); // Direct call on target, bypassing proxy.
        }
    }

    static Object invokeTarget(
            Gateway target, Method method, Object[] args) throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    static Gateway instrument(
            Gateway target,
            Predicate<Method> selected,
            List<String> events) {
        return (Gateway) Proxy.newProxyInstance(
                Gateway.class.getClassLoader(),
                new Class<?>[]{Gateway.class},
                (proxy, method, args) -> {
                    if (!selected.test(method)) {
                        return invokeTarget(target, method, args);
                    }

                    events.add("advice.before " + method.getName());
                    try {
                        Object result = invokeTarget(target, method, args);
                        events.add("advice.after " + method.getName());
                        return result;
                    } catch (Throwable failure) {
                        events.add("advice.throw " + method.getName());
                        throw failure;
                    }
                });
    }

    static void expectSequence(List<String> actual, String... expected) {
        if (!actual.equals(List.of(expected))) {
            throw new AssertionError(
                    "expected=" + List.of(expected) + ", actual=" + actual);
        }
    }

    static void expectNoAdvice(List<String> events) {
        boolean intercepted = events.stream()
                .anyMatch(event -> event.startsWith("advice."));
        if (intercepted) {
            throw new AssertionError("Unexpected advice: " + events);
        }
    }

    public static void main(String[] args) {
        List<String> events = new ArrayList<>();
        RealGateway raw = new RealGateway(events);

        Gateway scoped = instrument(
                raw,
                method -> method.isAnnotationPresent(Observed.class),
                events);

        scoped.transfer();
        expectSequence(events,
                "advice.before transfer",
                "business.transfer",
                "advice.after transfer");
        System.out.println("PASS: selected method intercepted");
        events.clear();

        scoped.health();
        expectSequence(events, "business.health");
        expectNoAdvice(events);
        System.out.println("PASS: health excluded");
        events.clear();

        scoped.emitMetric();
        expectSequence(events, "infrastructure.metric");
        expectNoAdvice(events);
        System.out.println("PASS: metric exporter excluded");
        events.clear();

        scoped.batch();
        expectSequence(events, "business.batch", "business.transfer");
        expectNoAdvice(events);
        System.out.println("PASS: internal target call not intercepted");
        events.clear();

        raw.transfer();
        expectSequence(events, "business.transfer");
        expectNoAdvice(events);
        System.out.println("PASS: raw target bypass observed");
        events.clear();

        // Mutation: erroneously widen pointcut to "every method".
        Gateway tooBroad = instrument(raw, method -> true, events);
        tooBroad.health();
        boolean detected = false;
        try {
            expectNoAdvice(events);
        } catch (AssertionError expected) {
            detected = true;
        }
        if (!detected) {
            throw new AssertionError("Negative test failed to detect mutation");
        }
        System.out.println("PASS: broadened pointcut detected");
    }
}
~~~

Run with JDK 17 or newer:

~~~bash
javac AspectNegativeTestDemo.java
java AspectNegativeTestDemo
~~~

Stdout:

~~~text
PASS: selected method intercepted
PASS: health excluded
PASS: metric exporter excluded
PASS: internal target call not intercepted
PASS: raw target bypass observed
PASS: broadened pointcut detected
~~~

### 5.1. Interpreting the tests accurately

**Selected method intercepted:** calling scoped.transfer(), the interface Method object carries Observed, so the interceptor runs. The test verifies the exact sequence advice-before, business, advice-after.

**health excluded:** called through the same proxy, yet Predicate does not select health(). This proves the predicate exclusion is effective—not that the test bypassed the proxy.

**metric exporter excluded:** recording telemetry does not trigger the same advice. This is an important negative test preventing recursion and event amplification.

**Internal target call not intercepted:** scoped.batch() dispatches to target.batch(), which calls transfer() on itself. Because the target does not call the proxy, advice for transfer() does not appear. This is behavior of the **illustrative proxy model**, not a rule for all weaving mechanisms.

**Raw target bypass observed:** calling raw.transfer() directly produces no advice. The test demonstrates a proxy limitation; **this is not a desirable security outcome if transfer() requires mandatory access control**. Distinguish negative tests for an observation aspect allowed to skip raw paths from positive/security tests requiring every path to sensitive effects to be protected.

**Broadened pointcut detected:** when predicate becomes true for all methods, health() is mistakenly selected by advice. expectNoAdvice throws AssertionError as expected; the test harness catches it to prove the oracle flags widened pointcuts.

### 5.2. Limitations of the example

- This is a pure Java program **simulating join point selection via proxy**, not an integration test for an AspectJ weaving pipeline.
- Dynamic Proxy receives calls through the interface; methods called directly on the target do not enter InvocationHandler. With method-execution weaving, conclusions on self-invocation can differ.
- Real tests should not select solely by annotation; you can use pointcut expressions in your AOP tool's syntax, while still keeping an independent expected matches table.
- The demo uses List and synchronous operations; with multiple threads, the recorder must be thread-safe and ensure ordering/correlation. Never use random or time-dependent output as a brittle oracle.
- Do not intentionally widen pointcuts in production. The mutation here is a simulated test-only change.

## 6. Negative testing matrix by aspect kind

No single test suite covers every policy. Each aspect needs negative tests matched to its specific risks.

| Aspect/policy | Out-of-scope join points to test | Minimum negative oracle | Risk if wrong |
| --- | --- | --- | --- |
| Logging | Functions holding secrets, formatters, logger internals | No advice capture, no payload/secret logged | Data leak or recursion |
| Metrics | Exporters, health(), tiny utilities | No measurement advice / no counter increment | Skewed metrics, high overhead |
| Tracing | Tracer bootstrap, exporter, excluded regions | No span/scope created at forbidden points | Recursion, corrupted traces |
| Retry | Non-idempotent payments/emails; deterministic validation errors | No repeated proceed(), no retry backoff | Duplicate effects, broken semantics |
| Transaction | Excluded utilities/read-only funcs; callbacks outside transaction | No begin/commit outside scope, no held resources | Unnecessary locks, wrong commits |
| Authorization | Utilities allowed to skip guards, **not** sensitive effects | No guard on utilities; meanwhile sensitive effects must be protected by positive tests | Overhead or security bypass |
| Cache | Methods with mandatory side effects | No short-circuit/cache hit outside scope | Skipped business effects |
| Fallback | Permission errors or business invariant violations | No fallback success outside policy | Masked errors and bypassed checks |
| Correlation context | Formatters/exporters or out-of-scope workers | No context leak, no unexpected new scopes | Wrong log IDs or context leaks |
| Audit | Operations outside mandatory audit scope | No mandatory/duplicate audit records emitted | Skewed evidence, cost, and data sensitivity |

**Security:** never interpret "authorization advice did not run on sensitive method" as passing if that sensitive method actually needs authorization. For sensitive operations, bypass paths must fail a separate coverage test; negative tests here apply only to **approved exclusions**.

## 7. Negative testing at join point, advice, and consequence layers

Three complementary oracle layers exist.

### 7.1. Join point selection layer

Verify whether the pointcut selects forbidden points. Testing tools can use a probe recording static join point signatures, type names, method names, and join point kinds.

Example oracle table:

~~~text
method execution Business.placeOrder   expected=selected
method execution Business.health       expected=excluded
method call from Telemetry.export      expected=excluded
method execution PolicyEngine.evaluate expected=excluded
~~~

Signature mismatch assertions should fail before reasoning about business effects.

### 7.2. Advice execution layer

A point selected by a pointcut where advice has an internal guard deciding to skip the operation **still executes the advice**. If the requirement is "strictly never run advice at that point", checking that no final metric appeared is insufficient.

Distinguish:

- **Pointcut does not match:** advice is never entered.
- **Pointcut matches, but advice early-returns/no-ops:** advice was entered, even without producing the primary effect.
- **Advice runs and logger/sampling drops the trace:** cannot conclude absence from logs.

If policy only requires "no side effect X", early-return may be acceptable. If it requires "no interception", advice invocation count must be 0.

### 7.3. Behavior and side-effect layer

Even when advice runs without changing return values, it may:

- Open unnecessary transactions/connections.
- Read sensitive data to format logs.
- Block threads when an exporter is slow.
- Emit duplicate metrics.
- Trigger retries on an effect not designed for idempotency.
- Set or improperly restore ThreadLocals.
- Swallow an exception the caller needed to see.

Thus, critical negative tests should also assert open connection counts, emitted event counts, effect counts, before/after context state, and contract-preserving exception types.

## 8. Proving negative tests do not "false-pass"

A negative test is only valuable if it can genuinely **detect advice applied to a forbidden point**. If the whole weaver failed to load, the handler wasn't registered, or the test accidentally called the raw target, checking `adviceCount == 0` can turn "green" while protection is broken. Therefore, build a **test with positive evidence in the same runtime** rather than writing negative assertions alone.

### 8.1. Three-checkpoint procedure

| Checkpoint | Observation required | What to do when it fails? |
| --- | --- | --- |
| **Target activation** | Out-of-scope point actually executed and produced expected effect | Report fixture or call-path error; do not conclude exclusion works |
| **Instrumentation canary** | A permitted point in the same artifact/runtime still receives advice properly | Report weaving, proxy wiring, or recorder error; reject the negative test |
| **Forbidden match assertion** | Forbidden point has advice invocations **equal to 0** for that aspect and join point kind | Report overly broad pointcut, missing exclusion, or wrong join point kind |

Example check using a separate event recorder:

~~~text
setup:
    reset deterministic recorder
    verify selectedJoinPoint and forbiddenJoinPoint share test runtime

positive control:
    call requiredOperation
    assert targetCount(requiredOperation) == 1
    assert adviceCount(TracingAspect, requiredOperation) == 1

negative control:
    call excludedOperation
    assert targetCount(excludedOperation) == 1
    assert adviceCount(TracingAspect, excludedOperation) == 0

assert recorder is not disabled, sampled away or intercepted recursively
~~~

This is *pseudocode*, not a universal API across AOP tools. Aspect names should be attached to events because a join point might be excluded from **TracingAspect** yet valid for **AuthorizationAspect**. Comparing only total events across all aspects can mislead.

### 8.2. Checking detection power with purposeful mutation

To prove negative tests are genuinely sensitive to bugs, in a test environment you can:

1. Remove the exclusion clause of the aspect under test or widen its predicate to match a forbidden point.
2. Rerun the **same negative case**; verify it fails with "forbidden advice observed".
3. Restore the right configuration; rerun both positive canary and negative tests; both must pass.
4. Repeat across high-risk exclusion groups such as loggers, serializers, health checks, and non-retryable operations.

Mutations belong in test/experimental builds and must not affect production. If tests still pass after widening the pointcut, either the forbidden path wasn't called, the recorder doesn't see the advice, or the observed join point kind doesn't match the rule's join point kind.

### 8.3. Do not confuse exclusions with security bypass paths

In a proxy-based test, calling the target directly bypasses the proxy and triggers no advice. But if the point **must** pass through authorization, that is a *coverage failure*, not a successful negative test. The "forbidden" label must come from **each concern's contract**, not from the system accidentally failing to intercept.

The following sections apply negative testing to specific join points: `call` and `execution`, self-invocation, overloads, error behavior, context, and resources. Each group must confirm the **call path exercised**, **advice type inspected**, and **effects prohibited**.

## 9. Negative testing for `call`, `execution`, and enclosing code regions

Some AOP systems distinguish join points at the **call site** from **method execution**. Depending on mechanism, the case:

~~~text
A.run() --> B.work()
~~~

may involve:

~~~text
call(B.work)      inside A.run code
execution(B.work) inside B.work body
~~~

If configuration must instrument B's execution and **not** the call site in A, negative tests must assert **no call-advice**, while positive tests confirm **execution-advice exists**.

If a pointcut restricts by lexical region, test call sites both inside permitted regions and outside them:

~~~text
CallerAllowed.invoke  -> call B.work  expected advice at call
CallerExcluded.invoke -> call B.work  expected no call advice
B.work execution      -> treated as a separate expectation
~~~

Do not lump all events for the same method into one counter. A single invocation can have both call and execution join points; double-counting cannot distinguish them if events record only the method name.

For methods called from multiple packages/modules, test across caller groups and **variations of where the call is written**. Moving a statement from CallerA to Helper can alter lexical conditions even while business behavior stays identical; negative tests must reflect the true intended rule.

## 10. Self-invocation and raw target: negative tests must not hide a vulnerability

In proxy-based interception:

~~~text
caller -> proxy.operation()
            -> target.operation()
                  -> this.helper()
~~~

The call this.helper() may skip the proxy. If helper is **approved to have no telemetry advice**, the absence of helper telemetry is expected. But if helper **requires authorization**, the exact same phenomenon is a critical bug.

With bytecode weaving at method-execution join points, self-calls do not necessarily skip advice. Therefore tests should use the actual runtime deployed, without copying expectations from proxies to weaving or vice versa.

Include cases for:

1. Calling the method through the proxy/instrumented object.
2. Calling the same method from another method on the target.
3. Calling the target directly if that path exists in the architecture.
4. Calling from callbacks, workers, jobs, or another entry point.
5. Testing **expected no-advice** separately from **required guards** for sensitive behavior.

**Never use absent advice on a bypass path as justification to claim a security policy is safe.**

## 11. Testing when multiple aspects can match one point

When multiple advice exist, checking total invocation count is insufficient. A method may be permitted for tracing yet forbidden for retry. Seeing "one advice ran" does not prove the right kind ran.

Example:

~~~text
Allowed:
    Tracing(BusinessOperation)

Forbidden:
    Retry(NonIdempotentPayment)
    LoggingRawPayload(SecretFormatter)
~~~

In tests, maintain separate counters:

~~~text
traceAdviceEnter
retryAdviceEnter
logPayloadAdviceEnter
transactionAdviceEnter
~~~

Expectations must attach to each join point and **each concern**, not just a single "intercepted" flag.

Moreover, advice ordering can prevent an inner advice from running even when its pointcut actually matches. For instance, an outer Cache returning from cache without calling proceed() causes a negative test seeing Authorization did not run without proving Authorization was excluded by pointcut. To verify selection, use a path where outer advice proceeds or inspect the match set directly, and separately test short-circuit paths to ensure overall system policy holds.

## 12. Fault variants to include in negative tests

### 12.1. Overloaded methods

A pointcut meant only for **save(String)** must not automatically apply to **save(byte[])** if byte[] is on the forbidden list. Call both overloads in tests and assert exact signature matching.

### 12.2. Inheritance or interface types

A subclass may override a method or generate a bridge method for generics. Proxy and weaving interception scopes differ. Do not guess from class names; verify actual objects, signatures, and join points.

### 12.3. Final/private/static methods

Interception capability depends on the AOP mechanism. Subclass proxies cannot normally override final methods, whereas weaving can apply different techniques. Negative tests must run on the real implementation, without turning a tool limitation into a universal rule.

### 12.4. Reflection, method handles, and callbacks

Reflection on a proxy can route through the handler; reflection on the target may not. Method handles also depend on receiver and instrumentation mechanism. Callbacks may run on different threads and miss the original entry point. Such tests must state receiver, thread, timing, and processing boundaries explicitly.

### 12.5. Utility methods called by advice itself

Log formatters may call toString(), equals(), hashCode(), or serializers. An overly broad pointcut could intercept these calls, causing recursion or heavy overhead. Call these utilities directly in tests and assert no forbidden advice triggers.

### 12.6. Constructors and object initialization

If policy targets only method execution, verify it does not accidentally apply to constructor/initialization join points when the AOP runtime supports those point kinds. Do not use an invalid constructor pattern and treat the negative result as proof.

## 13. Negative testing for error and return-value scenarios

An out-of-scope aspect can alter how errors are observed.

For instance, an excluded method throws a specific business exception. Test:

~~~text
Given excludedOperation throws DomainException("invalid")
When call excludedOperation
Then target invoked exactly once
And forbidden advice invoked zero times
And caller receives DomainException with preserved meaning
And no retry, no fallback, no transaction side effect occurred
~~~

For a method returning a valid result carrying status BUSINESS_REJECTED, it also must not be turned into another success via fallback when policy does not apply.

For retry:

~~~text
Given nonIdempotentAction sends one external message then fails
When invoke through configured AOP boundary
Then forbidden retry advice invocations = 0
And action invocations = 1
And external sends = 1
And original failure is propagated
~~~

Do not hit real payment or email services in unit tests; use stubs/in-memory recorders or sandboxes. Tests for retry safety should be paired with integration/fault-injection tests where real effects are produced.

## 14. Negative testing for context and resources

Aspects managing correlation context, transaction context, or tracing scopes can leak state without changing return values.

An out-of-scope test case should observe:

~~~text
before:
    currentContext = previousContext
    activeTransactions = 0

invoke excludedOperation()

after:
    currentContext == previousContext
    activeTransactions == 0
    unexpectedSpanCount == 0
    unexpectedAdviceCount == 0
~~~

If the method runs in a thread pool, run a **subsequent task on the same worker** to check for leftover context. Distinguish valid caller-attached context from new context created by a forbidden aspect.

For asynchronous APIs, completion boundaries matter: a method may return a future immediately while work keeps running. Never conclude advice/effects were absent just because no event appeared before callbacks executed. Wait for completion or use a controllable scheduler so results do not rely on luck.

For Publishers supporting multiple subscriptions, asserting at publisher-creation time does not prove no advice runs on subscribe/terminal signals. Design tests around the lifecycle to which the policy actually applies.

## 15. Flaky negative tests and how to make results reliable

### 15.1. Do not use arbitrary sleep to wait for events

Tests relying on Thread.sleep(100) can pass or fail depending on CPU load. Use synchronization primitives or test-controlled future/scheduler completion, plus reasonable deadlines.

### 15.2. Isolate events between tests

Reset counters and event lists before every case. With global recorders, events from an earlier test case can fail a later one. In concurrent environments, tag events with call ID or test ID and assert only events belonging to the current scope.

### 15.3. Do not record events via the aspect under test

If the probe lies within the pointcut's scope, results can recurse or distort. Keep recorders outside interception scope or verify independent exclusions.

### 15.4. Cross-check both outcome and absence

A solid negative test typically asserts:

- The right method/call path ran.
- Return values and exceptions stayed intact per contract.
- Forbidden advice count equals 0.
- Extra side effects from forbidden advice equal 0.
- No resource/context leaks after completion.

Not every test needs all assertions; pick by risk. Yet absence of a log line alone is never enough.

### 15.5. Use positive controls in the same runtime

If negative tests run with weaving disabled while positive tests use another runtime, exclusions in production remain unproven. Instrumentation configuration must match in equivalent environments, or have an integration suite verifying the real build/artifact.

## 16. Mutation testing: intentionally widening pointcuts to test oracle quality

A negative test is trustworthy only if it **fails when the forbidden zone is intercepted**. You can test this via mutations:

1. Remove an exclusion clause from the pointcut in test configuration.
2. Replace an allowlist predicate with a broader one.
3. Expand a restricted package pattern to the whole module.
4. Alter the exclusion condition for telemetry internals.
5. Move an out-of-scope method into the matched group and see if tests catch it.

Expected: test cases covering the forbidden zone must fail. If they still pass, tests might be:

- Not calling the right method.
- Measuring the wrong advice type.
- Reading logs from a disabled observer.
- Checking final output while ignoring that advice executed.
- Failing to trigger the condition that makes the new pointcut match.
- Running in a runtime without instrumentation.

In the Java example earlier, the tooBroad proxy was an intentional mutation; expectNoAdvice caught health() being matched wrongly. That validates oracle quality, not a request to put mutations in production.

Do not use mutation testing to replace integration testing with the real AOP mechanism. It verifies that the suite detects **one simulated class of error**.

## 17. Integration testing on the real AOP runtime

The self-contained Java Dynamic Proxy example proves the principle, yet projects using bytecode weaving or another interception mechanism must test their actual tool directly.

### 17.1. Configuration to pin down

- Build artifact and set of instrumented classes.
- Weaving/interception type: pre-compile, post-compile, load-time, or proxy.
- Classloader/modules and applied scope.
- Advice ordering/precedence when multiple aspects match.
- Feature flags or environment conditions controlling instrumentation.
- Compatible Java and compiler versions.

A test suite can pass because tests ran on unwoven classes while production enables broader weaving. Conversely, tests can fail from double-instrumenting a class. Verify matching real configurations.

### 17.2. Two complementary test styles

**Policy-selection unit tests:** use fake join points or a method-classifying adapter to test ALLOW/DENY rules quickly and clearly.

**Interception integration tests:** execute through the real AOP mechanism and verify which advice ran, counts, order, exceptions, and side effects. This provides key evidence that "out-of-scope points truly remain untouched".

A string-based pointcut can match by very different rules than a simple unit-test predicate. Hence **predicate unit tests do not automatically prove real pointcut expressions apply properly**.

### 17.3. Testing newly added classes

When adding classes to a package/module, wildcard pointcuts may suddenly capture methods that never existed before. Do:

- Review newly introduced method categories.
- Add negative cases for excluded categories.
- Inspect signature patterns at runtime.
- Rerun a fixed regression suite to detect expanded interception.

This is why negative testing must never be write-once-and-forget.

## 18. Testing strategy along security boundaries

A design can separate two kinds of requirements:

1. **Advice X must not apply to operation Y**, because it causes unintended impact.
2. **Security policy Z must be enforced on every path reaching sensitive effects**, even paths bypassing another advice's interception.

For instance, we do not want the tracing aspect reading sensitive data inside secretFormatter(), so negative tests expect "tracing advice count = 0" on the formatter. Yet protecting secretFormatter() from unauthorized callers is a separate requirement. "No tracing" must never imply "no authorization check".

To prevent architectural drift:

- Map each security condition to principal, action, resource, and a trusted enforcement point.
- Test all call paths to sensitive effects, including non-proxy paths or callbacks.
- For points excluded from an observation aspect, still allow valid access-control layers to run.
- Never let one advice's forbidden point become a security blind spot for the whole application.

If negative testing discovers authorization advice missing on a path requiring protection, classify it as a **security coverage failure**, never as "excluded as expected".

## 19. Common mistakes when writing negative tests

**Mistake 1 — Writing only positive tests.** Pointcuts can widen and capture health(), exporters, or sensitive data while all positive tests keep passing. Add tests for each forbidden group.

**Mistake 2 — Checking only log absence.** Loggers may be off, sampling, or dropping. Use direct probes counting advice invocations, paired with side-effect assertions.

**Mistake 3 — Not verifying the target actually ran.** A test failing to hit the right path produces advice count = 0 and false-passes. Assert target invocations/return values.

**Mistake 4 — Disabling all AOP during tests.** All negative cases false-pass. Require a positive control on the same runtime.

**Mistake 5 — Merging all advice into one intercepted boolean.** One aspect may be allowed while another is forbidden. Count separately per concern and join point.

**Mistake 6 — Not distinguishing call and execution.** An execution event can be mistaken for call advice; record point kind and origin.

**Mistake 7 — Claiming self-calls always skip AOP.** True for some proxies, false as a general law across weaving. Test with the deployed mechanism.

**Mistake 8 — Equating no advice with no side effects.** The target itself or another advice can produce effects. State expectations specifically for forbidden advice and forbidden side effects.

**Mistake 9 — Skipping exception paths.** Buggy advice may trigger retry, rollback, or fallback only when the target throws. Inject errors to test these branches.

**Mistake 10 — Testing async with short sleeps.** Events arriving after assertions yield false passes. Wait for completion per contract or use a controllable scheduler.

**Mistake 11 — Treating pointcut expansion as harmless if outputs match.** Over-broad instrumentation still risks data loss, secret leaks, overhead, held locks, or recursion.

**Mistake 12 — Forgetting to update forbidden groups during refactors.** New helpers can be caught by wildcards. Review and update regression suites whenever modules, types, or entry points change.

## 20. Checklist before approving an aspect

| Question | Passing criterion |
| --- | --- |
| Does the pointcut have clear scope? | Explicit required and forbidden lists per concern |
| Does every negative case trigger the join point? | Verified target or call site actually executed |
| Is there a positive control? | Advice runs at required points on the same runtime |
| Is there a direct oracle? | Advice count, join point identity, and side effects measured clearly |
| Were telemetry internals checked? | No recursion; exporters/loggers not intercepted by observation aspects |
| Were exceptions and retries checked? | No unauthorized proceed repeats; errors preserved |
| Was sensitive data checked? | Forbidden fields not captured/logged |
| Were resources/context checked? | No transactions/spans/context spawned or leaked outside scope |
| Were call/execution checked? | Join point kind and enclosing code location distinguished |
| Were self-calls, raw targets, and callbacks checked? | Expectations match the real interception model |
| Were coexisting aspects considered? | No forbidden advice fires even when other advice are allowed |
| Was mutation tested? | Removing exclusions/widening pointcuts fails negative tests |
| Was it tested on a real woven build? | Test runtime/config provides representative evidence |
| Were async results measured at the right point? | No asserting before relevant work finishes |
| Are there regression tests when adding classes? | Checks wildcards and newly excluded groups |

## 21. Self-check exercises

### Scenario 1

A logging aspect is designed to run only around business methods. A test calls health(), gets UP, and sees no "advice" log line. Has it proven health() is excluded from the pointcut?

**Answer:** Not enough. Logging may be disabled. You must confirm health() ran through the instrumented object, the advice probe recorded zero events, and a positive control proved the aspect still fires on selected operations.

### Scenario 2

A negative test suite calls the raw target directly instead of the proxy and observes advice count equals 0. It concludes the pointcut excludes the method correctly. What is wrong?

**Answer:** If interception happens only at the proxy, calling the raw target cannot prove proxy exclusion rules. Call through the proxy to test exclusions, or if testing security bypass, treat the raw path as a separate negative-coverage failure case.

### Scenario 3

A pointcut covers two join point kinds: call and execution for the same method. A test records two events and assumes the aspect ran an extra time erroneously. Is that conclusion definitely right?

**Answer:** No. One fully instrumented call can produce one call join point and one execution join point. Specify the desired unit of measurement and allowed advice kinds; if metrics mean to count one operation, selecting both causes duplication.

### Scenario 4

A retry aspect is excluded from sendEmail(), yet tests run only the success path. Is this enough to detect out-of-scope retry?

**Answer:** Unlikely. Without exceptions, even an out-of-scope retry advice may invoke proceed() only once, hiding repetition. Inject a retryable failure and count invocations/effects or count the retry advice itself.

### Scenario 5

A negative test shows tracing advice does not run on secretFormatter(). Can we conclude secrets are protected from all access paths?

**Answer:** No. Negative tests only prove a specific aspect does not intercept that point. Access control and data protection require separate tests at trusted boundaries.

### Scenario 6

After removing NOT telemetryInternals from the pointcut, the negative suite still passes. What possibilities should you investigate?

**Answer:** The test may not call the exporter, may not measure advice directly, may have instrumentation disabled, or its unit-test predicate may differ from the real expression. Mutations must fail tests when the rule is tested properly.

### Scenario 7

A method creates a CompletableFuture and returns the handle immediately; forbidden advice only runs on a completion callback seconds later. Is asserting "no events" right after method return enough?

**Answer:** No. Wait for completion or control the scheduler to observe the full lifecycle, then assert no forbidden advice ran across the entire defined scope.

### Scenario 8

A team wants to exclude the metric exporter from timing advice, yet fears losing exporter error visibility. Is there a contradiction?

**Answer:** No. The exporter can be monitored via a separate mechanism that avoids recursion, rather than reusing the timing advice inside which the exporter is called. Negative tests should prove **the forbidden advice** does not run on the exporter; exporter observability belongs at an independent boundary.

## 22. Conclusion

**Negative testing to detect out-of-scope interception** verifies pointcut boundary accuracy from the opposite side: not only "where advice is needed, advice runs", but also "where advice is forbidden, no advice runs". You must exercise excluded paths, observe advice invocations and side effects directly, and maintain positive controls against false passes from disabled instrumentation.

A strong test suite includes:

- Separate required/forbidden matrices per aspect.
- Assertions on real join points, advice counts, outcomes, and side effects.
- Proxy/weaving, call/execution, internal call, callback, and exception scenarios.
- Mutation tests intentionally widening pointcuts to validate oracle sensitivity.
- Integration/regression tests running on real builds, classloaders, and interception configurations.

Finally, an advice **staying off an excluded spot** must never be equated with **a path to sensitive resources being protected**. Both requirements must be verified independently so AOP neither over-intercepts nor leaves security gaps.
