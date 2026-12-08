# Regression Testing When Code Structure Changes in AOP

## 1. Why can refactoring break aspects while business logic still passes?

In Aspect-Oriented Programming (**AOP**), an **aspect** applies **advice** at **join points** selected by a **pointcut**. When code structure changes—moving classes to another package, renaming methods, adding overloads, extracting helpers, swapping interfaces, changing object instantiation, or switching to asynchronous tasks—the actual set of join points can shift even while external business behavior appears unchanged.

For instance, before refactoring, a pointcut matches all public method executions of OrderService. After extracting order logic into OrderCoordinator and another helper, advice may:

1. **Fail to run where needed:** the new operation falls outside the pointcut.
2. **Run where forbidden:** wildcards match helpers, exporters, or new methods, causing double logging or extra transactions.
3. **Change invocation counts:** one business call splits into two nested calls both matching the pointcut.
4. **Change execution order:** altered delegation or precedence nests retry, transaction, and recorders differently than before.
5. **Change completion timing:** a previously synchronous method now returns a Future, causing advice to log success prematurely.
6. **Miss new call paths:** a new entry point, callback, or directly instantiated object skips interception.
7. **Alter exceptions, side effects, or context:** advice accidentally retries a non-idempotent operation, swallows errors, or leaks prior call data.

**Aspect regression testing** catches these unintended shifts by verifying *observation and execution contracts* stay intact after refactoring. It goes beyond checking that business methods still return expected values.

This lesson covers foundational and advanced AOP principles, independent of any single application ecosystem. Java 17+ examples simulate interception with Java Dynamic Proxy; when using other weaving techniques, add integration tests on the real tool.

## 2. Aspect contracts must be documented before changing code

Effective regression testing is impossible if expectations are merely "looks like it still runs". Before refactoring, write down the **AOP contract** at these levels:

| Level | Question | Example criterion |
| --- | --- | --- |
| Business operation | What counts as one logical operation? | One order placement request counts as one operation |
| Selected join points | Method-call, method-execution, or another point? | Execution of the business entry point |
| Mandatory advice | Where must advice trigger? | Tracing around submitOrder |
| Forbidden advice | Where must advice strictly never trigger? | Never instrument the exporter itself |
| Ordering | How do advice layers wrap each other? | RecordFinal(Retry(Transaction(operation))) |
| Multiplicity | How many times do proceed() and advice run? | One final record per operation |
| Result/errors | May advice alter returns or throws? | Observer never masks original exceptions |
| Context | What scope owns correlation and principal? | Context restored upon completion |
| Side effects | Which effects may repeat or roll back? | Payment dispatch never retried twice |
| Asynchrony | When does the operation logically finish? | Task completion, not merely handle return |

Before each refactor, define what **is allowed to change**. Moving a method to another implementation class changes the class name, while the goal "one tracing event per business operation" stays constant. Tests should not freeze old class names when class names are outside the contract, yet must preserve event counts and required paths.

Conversely, if moving a method intentionally changes transaction boundaries or logging granularity, update the contract through a reviewed design decision rather than silently patching expected outputs just to make tests pass.

## 3. Two regression classes: lost coverage and excess interception

Let **R** be the set of join points aspect X must intercept, **F** the set X must never intercept, and **A** the set X actually intercepts during tests.

~~~text
Must hold:       R ⊆ A
Must never hold: F ∩ A = ∅
~~~

These are independent conditions:

- **Positive regression test:** moved or new calls still trigger mandatory advice.
- **Negative regression test:** new helpers, loggers, or APIs are not accidentally picked up by pointcuts.

Positive tests can keep passing when pointcuts widen recklessly. Negative tests can false-pass if AOP is disabled altogether. Hence every suite needs **both positive controls and negative controls** on the same build/runtime.

Example contract table for OperationTrace advice:

| Program element | Before refactor | Intended post-refactor | Expectation |
| --- | --- | --- | --- |
| Submit entry point | OrderService.submit | OrderFacade.submit | One advice activation at operation boundary |
| Fee calculation helper | OrderService.calculate | PricingEngine.calculate | Emit no extra final-operation advice |
| Trace exporter | Telemetry.publish | TelemetryWriter.publish | Not instrumented by OperationTrace itself |
| Task completion handling | Synchronous inside submit | Callback after submit returns Future | Final outcome follows completion per contract |
| New batch entry point | Did not exist | BatchHandler.submit | Still enforces access checks before sensitive effects |

Contracts must specify **method execution** vs **business operation** level: one logical operation can span multiple method executions, especially after decomposing into components.

## 4. Structural changes prone to causing AOP regressions

### 4.1. Renaming packages or moving classes

A pointcut matching package/type names can stop matching when implementations move to another module:

~~~text
Before:
  app.orders.OrderService.submit()

After:
  app.checkout.OrderCoordinator.submit()
~~~

If the expression covers only app.orders, advice vanishes from the new implementation. On the flip side, moving a utility into a wildcard-matched package can cause advice to run on that utility when it previously did not.

**Regressions to check:** new entry points remain protected, classes moved out of scope no longer receive stray advice, and excluded points remain unmatched.

### 4.2. Renaming methods, signatures, or overloads

For example:

~~~text
submit(Order)
submit(Order, Options)
submit(String)
~~~

An expression matching by name and parameter list may match one overload and miss a newly added one. Refactors changing return types or modifiers can likewise break signature patterns.

**Regressions to check:** each overload has explicit expectations; never invoke one arbitrary overload and assume all variants are covered.

### 4.3. Extracting methods into helpers

Before refactoring, one method did all the work. Afterward, it delegates:

~~~text
OrderFacade.submit()
    -> Validation.check()
    -> Pricing.calculate()
    -> Storage.save()
~~~

If a pointcut wildcards all methods under a package, all four methods become visible to the aspect. For a "one final event per operation" recorder, this causes **double counting**. For transactions, scopes may nest unexpectedly or interact with existing transactions. For retries, the risk is worse: proceed() can repeat helpers unsafe for retry.

**Regressions to check:** advice counts and kinds at each boundary, not merely total log lines.

### 4.4. Merging or consolidating methods

When distinct operations merge into one generic method taking a mode parameter, a pointcut that previously distinguished operations by method name loses granularity.

**Regressions to check:** each operation mode retains appropriate authorization, tracing, and outcome behavior without applying the same transaction/retry policy to modes with incompatible side effects.

### 4.5. Changing interfaces or object instantiation paths

Interface-based proxies intercept calls through the interface, not direct calls to the raw target. After refactoring, if code stores raw targets or calls methods on `this`, calls may no longer traverse the same interception path.

Method-execution weaving differs from proxies on self-invocation. Never copy expectations from one mechanism blindly to every AOP style.

**Regressions to check:** whether receivers are proxies or targets, which classes are woven, and which new entry points reach sensitive effects.

### 4.6. Introducing inheritance, generics, or bridge methods

Switching from concrete classes to generic interfaces or base classes can introduce overrides or compiler-generated bridge methods. Broad pointcuts may emit extra events; narrow type patterns may miss new implementations.

**Regressions to check:** signatures on real runtime classes, event counts per call, and advice order—never guess solely from class/interface names.

### 4.7. Converting synchronous APIs to asynchronous

A method that used to return a final result now returns CompletionStage/Future or Publisher. Advice observing only synchronous returns can report success before the background task fails.

**Regressions to check:** operation completion definition, transaction/resource closing timing, context propagation, and final outcomes on async failure or cancellation.

### 4.8. Adding callbacks, background jobs, or event consumers

The same business logic can be triggered from multiple entry points. Advice at a controller does not guarantee new jobs or callbacks are controlled.

**Regressions to check:** all paths to sensitive effects, including new entry points; use trusted principals and check permissions at boundaries that genuinely block effects.

## 5. Measurements more valuable than output assertions alone

A test checking only that submit() returned OK fails to prove AOP is right. Capture traces covering:

| Observation | What defects it catches |
| --- | --- |
| Join point identity and call/execution kind | Intercepting the wrong point kind |
| Advice enter/return/throw | Missing coverage or out-of-scope activation |
| proceed() invocation count | Retries or around advice calling too often/never |
| Event ordering | Shifted transaction, retry, and recorder nesting |
| Return values and exceptions | Aspects swallowing/wrapping errors or mutating values |
| Transaction begin/commit/rollback | Transaction scopes split or merged after refactoring |
| External effect counts | External actions outside transactions duplicated |
| Correlation/principal scopes | Context leaking across calls or dropped across threads |
| Async terminal signals | Recording outcomes before background work finishes |
| Latency and per-boundary overhead | Expanded instrumentation causing regressions |
| Post-exit resource state | Leaked locks, connections, or transactions |

**Regression oracle** should specify each measurement:

~~~text
given a valid submit request
when executed through the post-refactor call path
then:
    exactly one business operation completes
    operation tracing advice runs exactly once
    authorization checks occur before sensitive effects
    helpers and exporters are untouched by final recorders
    results/exceptions preserve contract
    zero extra external effects occur
    context and resources are restored
~~~

In asynchronous tests, wait for or drive terminal events. Never assert "no further events" right after receiving a future if callbacks have not yet executed.

## 6. Designing contract-driven tests without freezing valid refactoring details

Suppose a business flow previously emitted steps:

~~~text
OrderService.validate
OrderService.calculate
OrderService.save
~~~

After refactoring, they merge and move into:

~~~text
CheckoutEngine.process
~~~

If the true metric is **one operation completed**, tests hardcoded to the three old method names fail even though overall AOP behavior is intact. Separate:

- **Contract-level assertions:** business event counts, policy ordering, data safety, outcomes, and scopes.
- **Implementation-level assertions:** specific signatures, classes, or packages only when they are explicitly part of the tested pointcut.

Where pointcuts depend on package names, implementation-level checks are still needed because structural moves can break configuration. Yet business contract baselines should be managed independently.

A strong strategy builds an **expectation map**:

~~~text
OperationContract:
  name: submit-order
  requiredAdvices:
    - authorization-before-sensitive-effect
    - tracing-around-operation
  forbiddenAdvices:
    - retry-on-non-idempotent-payment
    - log-raw-secret
  cardinality:
    finalOutcomeEvents: 1
  result:
    businessStatus: explicit
  asyncCompletion:
    onlyIfOperationIsAsync: terminal-signal
~~~

This illustrative YAML conveys the concept, not a mandatory schema for any AOP tool. It highlights **what to describe**, without prescribing a fixed format.

## 7. Runnable Java 17+ example: regression checks before and after class extraction

The following example uses **Java Dynamic Proxy** to illustrate selecting methods via stable contract metadata instead of implementation class names.

Context:

- Interface Api defines operations and marks observed ones with the Observed annotation.
- LegacyApi implements business logic directly.
- RefactoredApi delegates logic to Engine while preserving the public contract.
- The interceptor wraps calls through the proxy, logging advice.before, advice.return, and advice.throw.
- Tests verify identical results, event order, and that health() stays out of scope after refactoring.
- Two mutations are injected separately: a pointcut too narrow (missing cancel()) and a pointcut too broad (accidentally matching health()). Tests must detect both.

This simulates AOP principles, **not** bytecode weaving. With real AOP, also test runtime pointcuts and actual interception scope.

Create **AspectRefactorRegressionDemo.java**:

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
import java.util.function.Function;
import java.util.function.Predicate;

public final class AspectRefactorRegressionDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Observed {}

    interface Api {
        @Observed String save(String id);
        @Observed String cancel(String id);
        String health();
    }

    static final class LegacyApi implements Api {
        private final List<String> events;

        LegacyApi(List<String> events) {
            this.events = events;
        }

        public String save(String id) {
            events.add("business.save " + id);
            if (id.equals("bad")) {
                throw new IllegalArgumentException("bad id");
            }
            return "saved-" + id;
        }

        public String cancel(String id) {
            events.add("business.cancel " + id);
            return "cancelled-" + id;
        }

        public String health() {
            events.add("business.health");
            return "UP";
        }
    }

    // After refactoring, logic moves from the implementation class into a helper.
    static final class Engine {
        private final List<String> events;

        Engine(List<String> events) {
            this.events = events;
        }

        String save(String id) {
            events.add("business.save " + id);
            if (id.equals("bad")) {
                throw new IllegalArgumentException("bad id");
            }
            return "saved-" + id;
        }

        String cancel(String id) {
            events.add("business.cancel " + id);
            return "cancelled-" + id;
        }

        String health() {
            events.add("business.health");
            return "UP";
        }
    }

    static final class RefactoredApi implements Api {
        private final Engine engine;

        RefactoredApi(List<String> events) {
            this.engine = new Engine(events);
        }

        public String save(String id) {
            return engine.save(id);
        }

        public String cancel(String id) {
            return engine.cancel(id);
        }

        public String health() {
            return engine.health();
        }
    }

    static Object invokeTarget(
            Api target, Method method, Object[] args) throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    static Api instrument(
            Api target,
            List<String> events,
            Predicate<Method> selected) {
        return (Api) Proxy.newProxyInstance(
                Api.class.getClassLoader(),
                new Class<?>[]{Api.class},
                (proxy, method, args) -> {
                    if (!selected.test(method)) {
                        return invokeTarget(target, method, args);
                    }

                    String name = method.getName();
                    events.add("advice.before " + name);
                    try {
                        Object result = invokeTarget(target, method, args);
                        events.add("advice.return " + name);
                        return result;
                    } catch (Throwable error) {
                        events.add("advice.throw " + name);
                        throw error;
                    }
                });
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void expectEvents(List<String> actual, String... expected) {
        List<String> wanted = List.of(expected);
        if (!actual.equals(wanted)) {
            throw new AssertionError(
                    "expected=" + wanted + "; actual=" + actual);
        }
    }

    static void verifyContract(
            String label,
            Function<List<String>, Api> factory) {
        List<String> events = new ArrayList<>();
        Api raw = factory.apply(events);
        Api guarded = instrument(raw, events,
                method -> method.isAnnotationPresent(Observed.class));

        require("saved-A".equals(guarded.save("A")), "save result");
        require("cancelled-B".equals(guarded.cancel("B")),
                "cancel result");
        require("UP".equals(guarded.health()), "health result");

        expectEvents(events,
                "advice.before save",
                "business.save A",
                "advice.return save",
                "advice.before cancel",
                "business.cancel B",
                "advice.return cancel",
                "business.health");
        events.clear();

        try {
            guarded.save("bad");
            throw new AssertionError("expected IllegalArgumentException");
        } catch (IllegalArgumentException failure) {
            require("bad id".equals(failure.getMessage()),
                    "error identity/message");
        }

        expectEvents(events,
                "advice.before save",
                "business.save bad",
                "advice.throw save");

        System.out.println("PASS: " + label);
    }

    static void verifyMutations() {
        List<String> events = new ArrayList<>();
        Api raw = new RefactoredApi(events);

        // Bug too narrow: selects save only, drops cancel.
        Api tooNarrow = instrument(raw, events,
                method -> method.getName().equals("save"));
        tooNarrow.cancel("C");
        boolean missingDetected = false;
        try {
            expectEvents(events,
                    "advice.before cancel",
                    "business.cancel C",
                    "advice.return cancel");
        } catch (AssertionError expected) {
            missingDetected = true;
        }
        require(missingDetected, "must detect missing advice");
        System.out.println("PASS: missing coverage detected");

        events.clear();

        // Bug too broad: health must not be selected yet gets intercepted.
        Api tooBroad = instrument(raw, events, method -> true);
        tooBroad.health();
        boolean extraDetected = false;
        try {
            expectEvents(events, "business.health");
        } catch (AssertionError expected) {
            extraDetected = true;
        }
        require(extraDetected, "must detect overbroad pointcut");
        System.out.println("PASS: overbroad selection detected");
    }

    public static void main(String[] args) {
        verifyContract("legacy implementation", LegacyApi::new);
        verifyContract("moved implementation", RefactoredApi::new);
        verifyMutations();
    }
}
~~~

Compile/run with JDK 17 or newer:

~~~bash
javac AspectRefactorRegressionDemo.java
java AspectRefactorRegressionDemo
~~~

Stdout:

~~~text
PASS: legacy implementation
PASS: moved implementation
PASS: missing coverage detected
PASS: overbroad selection detected
~~~

### Why is this program useful for learning regression testing?

**Two implementations, one contract:** LegacyApi and RefactoredApi produce identical return values/exceptions and boundary event sequences at Api. After moving logic into Engine, tests still preserve all critical aspect invariants.

**Policy anchored at the interface boundary:** Dynamic Proxy receives the Api interface Method, so Observed placed on the interface is read by the selection predicate. Never assume interface annotations automatically carry onto implementation methods in every weaving mechanism; for other tools, test annotation matching on actual declared/implemented methods.

**Exceptions observed and propagated:** invokeTarget strips reflection's InvocationTargetException, so callers still receive IllegalArgumentException per contract. Advice logs advice.throw without swallowing the error.

**Meaningful mutation checks:** too-narrow misses advice on cancel; too-broad intercepts health. A regression suite is trustworthy only if it detects both classes of drift.

**Proxy does not intercept internal calls:** the test calls only through the Api proxy. If Engine calls internal methods needing separate protection, test those real paths explicitly. Interface proxies do not turn internal calls inside Engine into proxy join points.

**Never equate with security:** while observability advice can sit on a proxy, critical security invariants must be enforced at trusted boundaries. Callers holding raw targets bypass proxies; for authorization, that constitutes a security coverage failure.

## 8. Regression by pointcut kind: keeping refactors from breaking matches

Each pointcut form requires testing under its own semantics:

### 8.1. Method execution

An execution pointcut selects the target method body. After moving logic to another class, confirm **which execution point** now represents the business operation. Pointcuts tied to old type/method names can stop firing.

If a thin façade delegates all work to a helper, execution advice at the façade still runs **once**, which may satisfy "observe operation at API boundary". Yet if the goal is timing the real computation, a façade merely returning a future or delegating can skew measurements.

### 8.2. Method call

A call pointcut selects **the call site**. Moving the call statement into a helper in another package can cause lexical call-site filters to stop matching.

Example:

~~~text
Before: Client.submit() calls RemoteApi.send()
After:  Client.submit() calls NetworkHelper.dispatch()
        NetworkHelper.dispatch() calls RemoteApi.send()
~~~

If the pointcut selects call(RemoteApi.send) **only inside Client**, the new call site inside NetworkHelper skips interception. Regressions must cover new caller paths per architectural intent, not just target methods.

### 8.3. Enclosing code region

Lexical constraints by type/package shift when code moves. If an aspect is meant only for one layer, moving a class to another layer may intentionally drop advice; if unintentional, it is a bug.

Document whether selection is based on "**current code location**" or "**business role**". Those two definitions lead to completely different pointcut updates after refactoring.

### 8.4. Annotation-based selection

Metadata often survives class extraction, as in the Java example above. Risks remain:

- Annotations get dropped when splitting methods or interfaces.
- Annotations live on interfaces while the instrumentation tool inspects implementation methods and misses them.
- Annotations get copied onto helpers unintentionally, firing advice twice.
- Annotation retention or target is incompatible with runtime selection.
- New overloads omit the annotation.

Contract and pointcut runtime tests must distinguish these failures.

### 8.5. Type hierarchies, inheritance, and bridge methods

Refactoring toward generic interfaces or subclasses can introduce overrides or compiler-generated bridge methods. Dynamic dispatch can shift execution from base declarations to overrides. Depending on mechanism, pointcuts may match more or fewer points than before.

Test on real concrete classes rather than mocking method names. Measure exact business event counts to catch accidental double instrumentation across two join points.

## 9. Regression for advice ordering and control flow

A refactor can leave the matched method set unchanged while altering **advice wrapping order**. For example, a registration change alters priority or classpath load order.

Notation:

~~~text
RecordFinal(
  Retry(
    Transaction(
      operation
    )
  )
)
~~~

Here Retry wraps Transaction, allowing each attempt an independent transaction boundary per real policy. Compare:

~~~text
Transaction(
  Retry(
    operation
  )
)
~~~

Attempts share a single transaction, which breaks if the first failure marks the transaction rollback-only.

Regressions should trace ordered events:

~~~text
retry attempt=1
transaction begin T1
business failure
transaction rollback T1
retry attempt=2
transaction begin T2
business return
transaction commit T2
operation final success
~~~

These events illustrate a **retry-around-transaction model**, not a universal mandatory sequence across all AOP. Real tests must match your transaction manager and retry policy.

Moving a recorder inside a transaction can log success **before commit**. Moving a final recorder inside retry causes one operation to emit multiple final records. Neither shift shows up if tests assert only final return values.

With fallback, fallback outside retry returns fallback only after attempts exhaust; placed inside retry, it masks errors immediately and prevents retries. Assert attempt counts, error types, and final outcomes.

## 10. Regression for access control when call paths shift

Refactoring can open a new path to a sensitive operation:

~~~text
UI request --> proxy --> resource operation
Batch job -----------------------> raw resource operation
~~~

If authorization sits only on the proxy, the job bypasses access checks. Never treat this as a passing negative test ("expected no advice"); when resource operations require protection, it is a **missing-protection defect**.

Post-refactor security tests should:

1. Identify principal, action, resource, and trust boundary.
2. Inventory all old and new entry points capable of triggering sensitive effects.
3. Exercise each path with both authorized and unauthorized principals.
4. Assert **zero sensitive side effects occur for unauthorized principals**.
5. Verify fail-closed behavior when identity or permissions are missing.
6. Never assume annotation/aspect names prove every call path is instrumented.

When moving synchronous flows into background jobs, the principal may shift to a system identity rather than an interactive user. Define scoped task permissions explicitly rather than giving all background jobs blanket privileges.

## 11. Regression when migrating to asynchronous APIs

An API change like:

~~~text
Before:
    Receipt submit(Order)          // returns final result

After:
    CompletionStage<Receipt> submit(Order)
                                   // returns handle
~~~

can make before/after-returning advice observe the wrong **completion point**. If transaction advice opens a transaction at submit and closes it upon returning the future, the worker keeps running outside the intended transaction.

Separately check:

- **Invocation start/return:** when the method is called and returns the handle.
- **Logical completion:** when the future succeeds, fails, or cancels.
- **Transaction ownership:** where resources open, run, and close, and on which threads.
- **Retry boundary:** does retry re-invoke the future-creating method or await the same stale future?
- **Context propagation:** correlation/principal captured, installed, and restored at the right moments.
- **Timeout/cancellation:** caller timing out does not guarantee tasks or side effects stopped.

Regression suites should inject normal completions, exceptional completions, cancellations, timeouts, cross-thread callbacks, and ambiguous commit outcomes. If the method returns normally yet the task fails later, final recorders must observe failure **per completion contract**, never reporting premature success.

For publisher/reactive APIs, publisher creation completes before subscription; multiple subscriptions trigger multiple executions. Measure at the right lifecycle instead of copying synchronous method tests.

## 12. Regression for errors and side effects

An aspect can alter behavior even when refactors preserve final return values:

**Retry and idempotency.** If a pointcut widens to include an email/payment call, transient errors can duplicate effects. Count effects under fault injection rather than checking only that retry eventually succeeded.

**Transactions and commits.** A method can return normally before commit fails. Tests asserting committed-success must observe after the real commit boundary and consider uncertain commit states.

**Best-effort logging/metrics.** If a recorder throws inside advice nested beneath retry, the system might re-execute already-committed business work. Inject exporter faults and assert business invocation counts do not rise against contract.

**Exception mapping.** Advice may wrap, swallow, or replace original errors. Assert callers still distinguish business errors, retryable errors, timeouts, and cancellations per contract.

**Non-transactional side effects.** Database rollbacks do not undo sent emails, HTTP requests, or emitted messages. If refactoring places an effect inside retry scope, add idempotency keys, outboxes, deduplication, or compensation.

**Context/thread-local state.** Failing to restore a scope lets subsequent requests inherit the prior request's correlation ID. Run two sequential operations on a worker and compare context before and after.

Include critical failure points in tests rather than happy paths alone.

## 13. Building a test matrix for a real refactor

Example structural change scenario:

- Rename/move OrderService to CheckoutCoordinator.
- Extract PricingEngine into another package.
- Add overload submit(Order, Flags).
- Replace direct remote client calls with NetworkHelper.
- Offload a post-processing step to an executor.

Regression table:

| Change item | Positive test | Negative test | What to measure |
| --- | --- | --- | --- |
| Moved business class | Primary advice still runs | No longer runs on deprecated class/utilities if unselected | Join point identity, advice count |
| Extracted helper | Operation still records one final event | Helper emits no extra final records | Event count, operation scope |
| Added overload | Approved overload remains guarded | Excluded overload not matched mistakenly | Signature, return/throw |
| Moved call site | Call advice updated if needed | Call sites in excluded packages stay unmatched | Call/execution distinction |
| Changed interface/proxy | Valid paths go through interception | Raw targets do not become security bypasses | Receiver, target state |
| Added async worker | Logical completion observed | Success not recorded upon handle return | Completion, context, resources |
| Changed precedence | Transaction/retry/record ordered right | No retries outside policy | Event order, transaction outcomes |
| Added exporter | Trace pipeline works | Exporter not intercepted by same tracer | Recursion, event count |
| Changed exception structure | Original errors preserved | Observers do not mask errors | Exception class/cause |
| Added cache | Cache hit/miss follows policy | Cache never bypasses authorization | Resource visibility, guard events |

After refactoring, run positive, negative, and integration tests. When pointcuts use package wildcards, include representative **new types that could accidentally match**.

## 14. Regression via baseline vs refactored pairs

An effective workflow:

1. **Capture a meaningful baseline:** expected join point sets, event order, counts, outcomes, and resource states from the prior version.
2. **Separate stable contracts:** distinguish what must stay invariant after refactoring from what is allowed to vary.
3. **Run identical scenarios** against old and new implementations when feasible.
4. **Compare stable properties:** avoid snapshotting internal helper names while preserving policies and operation boundaries.
5. **Review intentional diffs:** event name or join point changes driven by new design must be reviewed and covered by new tests.
6. **Keep as recurring CI regressions:** do not run merely once on refactor day.

You do not need to keep both implementations in production. Maintain test doubles or an independent contract test suite for the new implementation. For structurally dependent pointcuts, keep integration tests running on the real new artifact.

### Limits of snapshot testing

Snapshotting join point/event lists helps catch unexpected shifts, yet never auto-accept updated snapshots when tests fail. Check:

- Is a new event accidental over-instrumentation?
- Is a vanished event lost authorization/tracing?
- Does reordered output affect commit/retry semantics?
- Is a changed helper name harmless while the business contract holds?
- Did classloader/build changes disable runtime weaving?

Snapshots are a review signal, not automatic proof of correctness.

## 15. Mutation testing to prove the regression suite catches bugs

A green suite means little if it misses pointcut breakage. Intentionally inject **test-environment** mutations:

- Narrow a pointcut so a mandatory method drops out.
- Widen a pointcut to match helpers or exporters.
- Drop the exclusion clause for logging internals.
- Swap advice precedence so recorders run before commit.
- Change an around advice calling proceed() once to twice.
- Delete context restoration in finally.
- Swap an async completion observer with an after-returning observer.
- Replace interface matching with brittle implementation-class matching.

Corresponding tests must fail. If they stay green, tests may only check business outputs without measuring advice, or may exercise non-representative paths.

The Java example in this lesson uses two opposing mutations: **tooNarrow** dropping cancel and **tooBroad** matching health. This validates that the suite detects scope drift rather than merely passing whenever business logic still works.

Mutation does not replace real AOP mechanism tests; it evaluates test oracle quality.

## 16. Testing on the deployed AOP mechanism

Java Dynamic Proxy, subclass proxies, and bytecode weaving have distinct boundaries. After refactoring, test on the mechanism used in production:

### Proxy interception

- Do callers hold proxies or raw targets?
- Do methods still belong to the proxied interface?
- Do internal calls on `this` or target delegations bypass the proxy?
- Is the proxy built before dependencies finish initializing?
- Did refactoring alter proxy scope or lifecycle?

### Subclass interception

- Can the method be overridden?
- Are final/private methods or constructors expected to be intercepted improperly?
- Which call paths hit the instrumented subclass vs the raw class?
- Did class hierarchies or generic bridge methods change?

### Build/load-time weaving

- Are new classes/methods within weaving scope?
- Do build and runtime configurations match?
- Are modules, classloaders, dynamically loaded classes, and third-party libraries instrumented as intended?
- Are call/execution join points still matched properly after moving code?
- Does advice precedence at shared join points match design?

Never conclude "self-invocation always bypasses AOP" from one proxy's traits; under properly configured method-execution weaving, internal calls can still trigger advice. Conversely, compiling an aspect file cleanly does not prove new join points were woven in production.

### Unit tests and integration tests serve different jobs

**Unit tests** validate selection logic, policy, and return/error handling via fast fakes/spies with crisp oracles. **Integration tests** verify the real runtime interception layer picks and executes advice properly on real builds, including classloaders, method patterns, and weaving order.

Strong regression suites combine both: unit tests catch logic bugs, integration tests catch structural and configuration drift.

## 17. Avoiding false passes from disabled AOP or broken recorders

A negative test seeing **zero events** can false-pass if:

- Execution bypassed instrumented objects.
- Weaving was disabled in the test environment.
- Advice ran, yet loggers sampled/dropped events.
- Tests finished before async callbacks emitted events.
- Event lists were reset at the wrong time.
- Outer advice short-circuited and skipped inner advice.
- Spies measured the wrong instance or only a deprecated class post-refactor.

Prevent false passes by:

1. Including a **positive control** in the same runtime: a mandatory point producing advice events.
2. Actually invoking excluded paths and asserting targets/call sites executed.
3. Using direct advice probes rather than relying solely on external logs.
4. Tagging concurrent test events with operation/correlation IDs.
5. Waiting for completion or using deterministic schedulers for async.
6. Observing event counts **by advice kind and join point**, not only grand totals.
7. Verifying fixtures genuinely instantiate the expected proxies/woven classes.

For broad pointcuts, negative tests should explicitly invoke risky utilities like loggers, exporters, equals/hashCode/toString, or helpers when declared excluded for that aspect.

## 18. Concurrency and context tests after refactoring

Moving code into executors or splitting operations across tasks alters ThreadLocal and aspect state behavior.

Scenarios:

**Same thread, two sequential requests.** Request A completes; request B runs on the reused thread. If advice fails to restore/remove A's context, B's logs carry A's correlation ID.

**Two parallel tasks.** If an aspect stores per-call state in a mutable field on a shared instance, tasks overwrite each other's context. Use immutable snapshots and explicit scope propagation.

**Callback completing after caller returns.** Method-execution advice has exited when the task throws. Final recorders must bind to logical completion if contracted.

**Cancellation and timeouts.** Background work may continue after callers stop waiting. Moving message dispatch into a worker can emit messages after caller timeout. Regressions should check idempotency policies and reconciliation.

Concurrent tests require synchronization primitives or deterministic schedulers; avoid arbitrary sleeps before asserting absent events. Verify cleanup across **all** return, throw, and completion paths.

## 19. Risks when refactoring telemetry and aspect infrastructure

Aspects often call a Logger, MetricsExporter, or PolicyEvaluator. Moving those infrastructure classes into a pointcut-matched package causes advice to intercept its own infrastructure.

Example:

~~~text
before any selected method:
    MetricsExporter.publish("start")
        -> method matched by pointcut
            -> advice calls MetricsExporter.publish again
                -> ...
~~~

Consequences include recursion, log storms, or severe performance degradation. Negative regressions should confirm:

- Exporter and logger internals are never intercepted by aspects of the same kind.
- Calling infrastructure methods directly generates zero business-operation events.
- One business event never amplifies into an infinite event loop.
- When recorders fail, best-effort telemetry leaves business results intact per contract.

Pointcut exclusions form the primary barrier; scoped reentrancy guards are secondary defense requiring restoration in finally. Across thread hops, ThreadLocal guards do not follow tasks to new threads automatically.

## 20. Measuring performance as a separate regression check

Refactoring can split logic into many small methods, causing wildcard pointcuts to intercept thousands more calls. Business outputs stay unchanged while latency spikes.

Measure:

- Advice invocations per operation.
- Events/spans/logs emitted per request.
- Context creations or timing reads per request.
- CPU/memory/allocation overhead from instrumentation.
- Time-series cardinality generated by metric labels.
- Latency percentiles rather than averages alone.
- Wait time or resource usage added by transactions/retries.

Never put correlation IDs or attempt IDs into metric labels, creating near-infinite cardinality. If one operation previously created one span and post-refactor creates dozens, verify whether granular spans were approved or a wildcard widened unexpectedly.

Because performance metrics carry noise, avoid brittle single-number assertions. Set empirically grounded budgets/deltas alongside deterministic event counts to pinpoint root causes.

## 21. Checklist for pull requests with structural changes

| Question | Evidence to provide |
| --- | --- |
| Were classes/packages moved? | Inventory of type/region-dependent pointcuts and updated match tests |
| Were names/signatures/overloads changed? | Contract tests for each method to include/exclude |
| Were helpers extracted or merged? | Advice cardinality and final-operation counts |
| Were interfaces/proxies/delegations changed? | Paths via proxy and raw targets, self-call tests |
| Were generics/hierarchies changed? | Override/bridge tests and instrumentation counts |
| Were new entry points added? | Tests covering all paths to sensitive effects |
| Was sync converted to async? | Completion, cancellation, timeout, context tests |
| Was advice ordering changed? | Event order and transaction/retry semantics |
| Was observability infrastructure moved? | Negative tests against recursion/self-instrumentation |
| Were errors/returns altered? | Exception mapping, result contract checks |
| Were retried side effects changed? | Idempotency, external effect counts, in-doubt commits |
| Were weaving/classloaders/builds changed? | Integration tests on matching runtime config |
| Do negative tests have positive controls? | Guards against false passes from inactive aspects |
| Do tests catch pointcut mutations? | Both narrowing and widening caught |
| Is updating golden snapshots reviewed? | Contract changes reviewed, never auto-accepted |

## 22. Common bugs and fixes

**Bug 1 — Rerunning only business unit tests.** Business logic passes while advice stops running or runs twice. Add dedicated assertions for the AOP contract.

**Bug 2 — Hardcoding old helper names.** Valid refactors fail tests needlessly while operation contracts hold. Separate business-boundary assertions from pointcut-structure checks.

**Bug 3 — Testing only positive cases.** Pointcuts widen to capture exporters while all positive tests stay green. Add negative tests for every major exclusion group.

**Bug 4 — Testing only negative cases.** Disabled AOP makes every exclusion pass vacuously. Add positive controls on the same build.

**Bug 5 — Relying on absent logs.** Logs can be sampled or dropped; use direct probes counting advice and join points.

**Bug 6 — Overlooking self-invocation after extracting classes.** With some proxies, internal calls skip interceptors. Test real call paths without generalizing proxy quirks to all weaving.

**Bug 7 — Missing new overloads.** New signatures go unprotected due to narrow pointcuts; test every public path requiring policy.

**Bug 8 — Skipping retry/transaction ordering checks.** First-attempt failures can poison shared transactions; recorders can log success pre-commit. Check event order and transaction counts.

**Bug 9 — Recording success at method return after async migration.** Futures can still fail later. Observe terminal outcomes.

**Bug 10 — Treating timeout as guaranteed rollback.** Tasks or remote effects can proceed. Implement idempotency/reconciliation and test post-timeout state.

**Bug 11 — Ignoring non-DB side effects.** Retries can duplicate emails or charges. Assert effect counts and deduplication keys.

**Bug 12 — Updating expected outputs to match code without review.** Can silently legitimize broken pointcuts. Every contract change requires explicit justification and review.

## 23. Self-check exercises

**Exercise 1.** A pointcut selects execution of OrderService.submit(). After refactoring, logic moves to CheckoutCoordinator.execute(), and OrderService.submit() merely delegates. Must the pointcut move?

**Answer:** Not necessarily. If the contract is observing API submit() calls once, keeping the pointcut at the façade may be right. If measuring core computation or guarding effects in the new implementation, re-evaluate boundaries and update pointcuts/tests accordingly.

**Exercise 2.** An ordering method is split into four helpers; metric operation_total jumps from 1 to 5 per request. Business logic still passes. Is this an AOP regression?

**Answer:** Yes if the contract mandates one final event per operation. The pointcut likely widened onto helpers; add negative tests and separate operation metrics from child spans/attempts.

**Exercise 3.** A negative test confirms MetricsExporter.publish emits no tracing events, yet Business.submit also emits none. Does that prove exporter exclusion works?

**Answer:** Not yet. AOP may be disabled altogether. Add a positive control proving Business.submit is traced on the same runtime.

**Exercise 4.** Moving RemoteApi.send calls from Client to NetworkHelper stops call advice scoped to Client from firing. Why?

**Answer:** The new call site resides in NetworkHelper. When pointcuts constrain caller lexical scope, the matched set changes; review architectural intent and update tests/pointcuts.

**Exercise 5.** After refactoring, retry advice also matches non-idempotent sendPayment(). What can a network error cause?

**Answer:** Duplicate payments if the first attempt succeeded remotely before failing. Exclude non-idempotent operations from retry or add durable idempotency keys and state reconciliation.

**Exercise 6.** A method used to return Receipt and now returns CompletionStage<Receipt>. After-returning advice reports success immediately. What is wrong?

**Answer:** Returning a handle does not equal logical completion; the future may still fail. Add completion-boundary observation with matching transaction/context handling.

**Exercise 7.** Unit tests select methods by interface annotation and pass. Does this prove real weaving on refactored implementations will see that annotation?

**Answer:** No. Dynamic Proxies inspect interface Methods, whereas other weaving mechanisms resolve annotations on implementation methods differently. Test against the real AOP runtime and concrete runtime signatures.

**Exercise 8.** After refactoring, recorder and transaction swap order. Tests see only that the operation returns OK. What checks are missing?

**Answer:** Begin/commit/rollback ordering, recorder timing, attempt counts, and commit-failure behavior. Final return success does not prove the recorder observed an actual commit.

**Exercise 9.** Moving a class to a different classloader causes execution advice to disappear. What kind of failure is this?

**Answer:** Likely weaving/classloader scope no longer covers the class, or type patterns no longer match. Inspect build/load-time config and runtime integration tests.

**Exercise 10.** A mutation restricting selection to save() drops advice on cancel(), yet new tests still pass. What does this reveal?

**Answer:** The regression suite lacks sensitivity to lost coverage. Add assertions checking advice counts/join points for cancel() and verify the target actually ran.

## 24. Conclusion

Refactoring changes structure, and **join point sets and advice lifecycles shift with structure**. Therefore, AOP regressions must test all three layers:

1. **Selection:** required points retain advice; forbidden points stay untouched.
2. **Semantics:** ordering, proceed() counts, returns/throws, transactions, retries, authorization, and async lifecycles obey contracts.
3. **Effects:** zero duplicated side effects, zero data leaks, zero context/resource leaks, and zero stray telemetry.

A reliable regression suite keeps expected contracts independent of valid structural refactoring details, pairs positive and negative tests on the same runtime, covers exceptions and side effects, uses mutations to validate detection power, and runs integration tests on the real deployed proxy/weaving mechanism.

**What must survive every structural refactor is not old class names, but the approved behavioral and interception boundaries.**
