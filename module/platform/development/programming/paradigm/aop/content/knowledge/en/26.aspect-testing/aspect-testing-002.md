# Testing That Pointcuts Match the Intended Cases in AOP

## 1. Why must pointcuts be tested?

In **Aspect-Oriented Programming (AOP)**, a pointcut determines **which join points will have advice applied**. A faulty pointcut can cause advice to **miss** where it should run (*false negative*) or **intrude** where it must not run (*false positive*).

This is not merely a logging bug:

- Missing an authorization check on a critical method can create a security vulnerability.
- Applying a transaction to an unrelated method can alter cost, locking, and semantics.
- Applying retry to a non-idempotent write operation can duplicate side effects.
- An overly broad observation aspect can record sensitive data or cause recursion.
- An overly narrow name-based pointcut can silently break during refactoring, overloading, or adding new implementations.

**The goal of pointcut testing** is to prove that the selected set of join points **matches the intended set per contract**, including both cases that **must match** and those that **must not match**. Testing only that a sample method "printed a log" is insufficient: you must verify **selection accuracy, join point kind, advice ordering, and actual runtime behavior after weaving/interception**.

This lesson covers **general AOP**, from pointcut analysis to advanced testing. Examples use AspectJ syntax and the `ajc` compiler as one concrete AOP implementation with weaving. Proxy, decorator, and weaving mechanisms support different sets of join points; when porting tests between tools, expectations must be adjusted to match the actual mechanism.

## 2. Concepts to establish first

| Concept | Role in testing | Questions |
| --- | --- | --- |
| **Join point** | A valid execution/call point in the AOP model | What kinds exist: execution, call, constructor, field? |
| **Pointcut** | Expression selecting a set of join points | Does this expression select the exact defined set? |
| **Advice** | Behavior at the selected join point | How many times does it run, when, and does it preserve return/throw? |
| **Weaving / interception** | Mechanism connecting advice into the program | Which classes/call sites are actually processed? |
| **Shadow** | Location that can become a join point at runtime in static/bytecode AOP | Does the weaver see and process that location? |
| **Positive case** | A join point that must match | Is there exactly one corresponding advice event? |
| **Negative case** | A join point that must not match | Does advice stay inactive at this location? |
| **Boundary case** | Case near the edge of the expression | How are overloads, subclasses, generics, visibility, or other packages handled? |

**A pointcut is a predicate over join points, not just a method name filter.** For instance, `execution(public void TaskService.save(String))` describes **executing** a method with that signature, whereas `call(void TaskService.save(String))` selects the corresponding **call site**. Where weaving must occur and match counts can differ.

In AOP, two contracts need separate testing:

1. **Selection contract:** which join points are included or excluded.
2. **Advice behavior contract:** once selected, whether the advice preserves business semantics and enforces the policy properly.

A test might prove "the advice prints one line" without proving the target method was called once, exceptions were not altered, or cleanup ran. Therefore, both contracts must be measured independently and then integration tested.

## 3. Specifying the match set before writing the expression

Before writing `execution(...)` or choosing an annotation, build a **decision table** from requirements.

Suppose the policy is: **observe every public execution of `TaskService.save(String)`**, including when called from within the same object; do not observe the overload taking `int`, `cancel()`, `selfCall()`, or a same-named method in another class.

| Scenario | Expectation | Reason |
| --- | --- | --- |
| `new TaskService().save("A")` | **MATCH** | Right class, name, parameter type, and method execution |
| `new TaskService().save(7)` | **NO MATCH** | Overload with different parameter type |
| `new TaskService().cancel()` | **NO MATCH** | Different method |
| `new TaskService().selfCall()` | **NO MATCH** at execution of `selfCall` | It is not `save(String)` |
| `selfCall()` internally calls `save("self")` | **MATCH** at execution of `save(String)` | Weaving at method execution, independent of caller |
| `new OtherService().save("A")` | **NO MATCH** | Different class despite identical name/signature |
| A join point outside woven classes | Depends on weaving scope | Advice cannot be expected if the target location is never processed |

This table is the **source of truth for the tests**. Do not derive expected results from the pointcut you are writing: if the pointcut is wrong and the test copies the same assumption, both can be wrong while tests still pass.

### 3.1. Splitting testing into three layers

- **Selection test:** use a tiny, deterministic probe aspect recording each hit to compare against the expected table.
- **Advice contract test:** test advice against a fake target: invocation count, results, errors, ordering, and cleanup.
- **Integration/weaving test:** run the real artifact after weaving/interception, proving join points fire in the right classes, class loaders, and call paths.

When modifying a security pointcut, treat it as a change in **protection scope**. A unit test of the permission-checking function alone does not prove the pointcut covers every entry path.

## 4. Recognizing false positives and false negatives

### 4.1. False negative: missing a place where advice should run

Suppose policy requires measuring all write operations, but the pointcut only matches `save(String)`; later someone adds `save(Request)` or `persist(Request)` without updating the scope. Old method tests remain green while new operations go unmeasured.

Common causes:

- Signatures or parameter types change.
- Pointcut specifies a concrete class while new implementations reside in another class.
- Weaving scope omits a library, package, or module.
- Calls travel through an internal path that bypasses proxy interception even though the author assumed otherwise.
- Using `call(...)` while caller code is not woven.
- Annotations are absent or not visible at the expected location.
- Method returns an asynchronous handle; advice runs at return without observing completion.

### 4.2. False positive: matching an unintended location outside policy

For example, `execution(* *.save(..))` may select several `save` methods with different meanings: saving public documents, writing internal config, updating tokens, or telemetry sink methods. Logging full arguments there could leak data.

Causes:

- Return type, package, or parameter wildcards are too broad.
- Selecting all subclasses of a base type when some subclasses have different business semantics.
- Using `within(...)`/`withincode(...)` without understanding lexical scope.
- Multiple aspects sharing pointcuts cause double counting or nested advice.
- Applying `cflow(...)` without distinguishing direct calls, nested calls, and recursive calls.
- Annotation placed on a different method than the one actually woven.

**Negative tests are just as important as positive tests.** They guard against a subtle regression: the program keeps running successfully while advice silently affects unintended locations.

## 5. Testing across a matrix of signatures and join point kinds

### 5.1. Signature matching

Test across these dimensions:

| Dimension | Cases to include | Risk |
| --- | --- | --- |
| Method name | `save`, `saveAll`, `persist` | Wildcard matches unintended names |
| Parameter types | `save(String)`, `save(int)`, `save(Object)` | `(..)` too broad; wrong overloads selected |
| Parameter count | 0, 1, varargs | `*` and `..` rules misunderstood |
| Return type | `void`, `String`, `CompletionStage<?>` | Changing return type breaks pointcut match |
| Visibility | public/protected/package/private | Pointcut and interception mechanism have different scopes |
| Static/instance | static methods and instance methods | Some proxy mechanisms do not apply to static |
| Interface/class | Interface methods, concrete methods | Interface signature differs from implementation execution |
| Inheritance/override | Superclass, subclass, override | Executed target method differs from static type name |
| Generic/bridge | Generic method after type erasure, bridge method | Synthetic bytecode may appear; inspect weave info |
| Annotation | On interface, class, method, or override | Do not assume annotations are inherited everywhere |
| Package | Class in right module, same-named class in another package | Pattern too broad or too narrow |

Not every project needs the Cartesian product of all dimensions. Pick **boundaries likely to shift policy scope**, and lock them down with contract tests when adding methods or upgrading compilers.

### 5.2. Distinguishing `execution`, `call`, and `within`

In the AspectJ model:

- `execution(...)` describes **method execution**. When method code is woven, a self-call to that method still enters the execution join point.
- `call(...)` describes the **call site**. Code containing the call must be woven; weaving only the target class is insufficient.
- `within(TypePattern)` restricts by the **lexical location** of code containing the join point; it does not automatically select every call invoked by that class.
- `withincode(SignaturePattern)` selects join points **inside the body** of matching methods/constructors; it does not mean selecting execution of that method itself.
- `this(...)` and `target(...)` have different semantics across join point kinds; check static contexts or join points lacking a target.
- `args(...)` observes runtime argument types/values per pointcut semantics, unlike signature patterns that check only static declarations.

Illustrative examples in a woven environment:

~~~java
// Pointcut syntax pseudocode: classes must exist in the project.
// execution: method being executed.
execution(void TaskService.save(String))

// call: method call site.
call(void TaskService.save(String))

// Select executions within a specific package.
execution(public * sample.app..*(..))
~~~

These are **illustrative expressions**, not standalone runnable Java files. `execution` and `call` cannot be mechanically swapped in every scenario.

### 5.3. Dynamic pointcuts

Some pointcuts include conditions evaluated only at runtime: `args(...)` with runtime types, `this(...)`, `target(...)`, `cflow(...)`, or `if(...)`. For these, tests must vary **runtime values, object types, and control-flow paths**, not just list method names.

If policy depends on `actorId` or order state, separate **the pointcut selecting where advice runs** from **the business predicate deciding allow/deny**. That a method matched does not prove the actor is permitted to execute the operation. Split into two tests: selection test and policy test.

## 6. Java 17+ and AspectJ example: testing both matches and exclusions

The four files below form a self-checking program asserting event order. The pointcut selects `execution(public void TaskService.save(String))` exactly; the test records events instead of relying on manual log inspection.

Use an AspectJ `ajc` compiler compatible with Java 17 and the matching `aspectjrt.jar`. This is a **general AOP weaving example**, using no web framework or application container.

### 6.1. Business code `TaskService.java`

~~~java
public class TaskService {
    public void save(String id) {
        PointcutContractTest.record("business:save(String):" + id);
    }

    public void save(int id) {
        PointcutContractTest.record("business:save(int):" + id);
    }

    public void cancel() {
        PointcutContractTest.record("business:cancel");
    }

    public void selfCall() {
        PointcutContractTest.record("business:selfCall");
        save("self");
    }
}
~~~

`TaskService` is unaware of the aspect. It has two overloads to test signature matching, and `selfCall()` to prove the execution join point of `save(String)` is still woven when invoked from within the same object.

### 6.2. Out-of-scope class `OtherService.java`

~~~java
public class OtherService {
    public void save(String id) {
        PointcutContractTest.record("other:save(String):" + id);
    }
}
~~~

Despite having the same `save` name and parameter type, another class must **not match** the pointcut defined for `TaskService`.

### 6.3. Aspect `TaskPointcut.aj`

~~~java
public aspect TaskPointcut {
    pointcut selectedSave():
        execution(public void TaskService.save(String));

    before(): selectedSave() {
        PointcutContractTest.record("advice:before");
    }

    after() returning: selectedSave() {
        PointcutContractTest.record("advice:after");
    }
}
~~~

The aspect observes two points only: before the method runs and after it **returns normally**. If the method throws an exception, `after() returning` will not run. When testing error paths, add appropriate tests/advice rather than "fixing" it by swallowing business errors.

### 6.4. Test suite `PointcutContractTest.java`

~~~java
import java.util.ArrayList;
import java.util.List;

public class PointcutContractTest {
    private static final List<String> EVENTS = new ArrayList<>();

    public static void record(String event) {
        EVENTS.add(event);
    }

    public static void main(String[] args) {
        TaskService task = new TaskService();
        OtherService other = new OtherService();

        task.save("A");       // MATCH.
        task.save(7);         // NO MATCH: overload.
        task.cancel();        // NO MATCH: different method.
        task.selfCall();      // selfCall does NOT match,
                              // but internal save("self") DOES match.
        other.save("A");      // NO MATCH: different class.

        List<String> expected = List.of(
            "advice:before",
            "business:save(String):A",
            "advice:after",
            "business:save(int):7",
            "business:cancel",
            "business:selfCall",
            "advice:before",
            "business:save(String):self",
            "advice:after",
            "other:save(String):A"
        );

        if (!EVENTS.equals(expected)) {
            throw new AssertionError(
                "Pointcut mismatch: expected=" + expected
                + " actual=" + EVENTS
            );
        }
        System.out.println("PASS: 2 matches; 4 other executions not advised");
    }
}
~~~

This is a **fail-fast** test: missing advice on self-call, accidentally matching the overload, or matching the other class all cause the list comparison to fail. `List.of(...)` is from Java 9+ and works in Java 17.

### 6.5. Building and running with `ajc`

Place all 4 files in the same directory. Prepare two artifacts from the same AspectJ version: `aspectjtools.jar` (compiler) and `aspectjrt.jar` (runtime). The commands below **use short JAR names**; replace the paths with your actual file locations.

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force woven | Out-Null
java -cp "lib\aspectjtools.jar" org.aspectj.tools.ajc.Main -17 -classpath "lib\aspectjrt.jar" -d woven TaskService.java OtherService.java PointcutContractTest.java TaskPointcut.aj
java -cp "woven;lib\aspectjrt.jar" PointcutContractTest
~~~

On macOS/Linux:

~~~bash
mkdir -p woven
java -cp "lib/aspectjtools.jar" org.aspectj.tools.ajc.Main -17 -classpath "lib/aspectjrt.jar" -d woven TaskService.java OtherService.java PointcutContractTest.java TaskPointcut.aj
java -cp "woven:lib/aspectjrt.jar" PointcutContractTest
~~~

**Test stdout when all matches and exclusions are correct:**

~~~text
PASS: 2 matches; 4 other executions not advised
~~~

Seeing the `PASS` line means **every element in the event list matched position-for-position**; it does not merely count two advice invocations. Running unwoven classes compiled with `javac` and `java` will fail because `advice:before`/`advice:after` events are absent. That is expected behavior: the test also catches **missing weaving configuration**.

### 6.6. What the example proved and did not prove

Proved:

1. Both executions of `TaskService.save(String)` match, including the self-call.
2. `TaskService.save(int)` does not match.
3. `TaskService.cancel()` and `TaskService.selfCall()` are not intercepted by this advice on their own executions.
4. `OtherService.save(String)` does not match despite having the same name and parameter type.
5. `before`/`after returning` run in the right order on the success path.
6. Weaving is genuinely active in the running program.

Not proved: behavior of inherited methods, interface methods, abstract classes, overloads with generic bridges, dynamic pointcuts, annotations, different class loaders, exceptions thrown by `save(String)`, concurrency, async, or multiple advice with precedence. These require dedicated tests in projects containing those constructs.

Because `EVENTS` is a non-thread-safe static list, the demo intentionally **runs sequentially**; in multithreaded tests, use a concurrency-safe collector and coordinate ordering without relying on arbitrary scheduling.

## 7. Comparing the contract against received events

A common testing mistake is writing checks like:

~~~java
// ILLUSTRATIVE: weak assertion pattern, not a standalone program.
if (events.contains("advice:before")) {
    // Assumes the pointcut is already correct.
}
~~~

This check only proves advice ran **at least once**. It fails to detect:

- An unintended method also matched.
- Double matching from two overlapping aspects.
- Missing match on self-call.
- Advice running on the right method at the wrong time or missing cleanup.
- Runtime loading unwoven classes on another branch.

A stronger verification builds an **expected set** or **expected event sequence** beforehand, including values that **must not appear**. Items to verify:

- **Membership:** expected join points are selected; excluded ones are absent.
- **Multiplicity:** each join point triggers the expected number of advice executions.
- **Ordering:** `before -> target -> after`, or around layers in declared order.
- **Preservation:** the method is still invoked the right number of times, returns the same value, and propagates the right exceptions.
- **Scope:** only artifacts/class loaders/call paths within the weaving scope receive instrumentation.
- **Stability:** during refactoring, tests reveal selection changes instead of remaining silent.

When event order varies due to concurrency, do not compare a global linear sequence if the contract does not require global ordering. Use per-invocation correlation IDs, multisets, partial orders, or synchronization barriers to confirm **meaningful ordering relationships**.

## 8. How should positive, negative, and boundary tests be written?

### 8.1. Positive tests

Every operation covered by policy should have clear tests for:

- Successful execution.
- Execution throwing an exception if the policy covers errors.
- Direct calls, calls via other methods, or via interfaces if required by contract.
- Applicable concrete class/implementation types.
- Newly added API operations that should be selected.
- When runtime conditions exist, valid runtime values that cause the pointcut to match.

However, do not treat "every method matches" as good coverage. A safe pointcut matches **the exact right list**, not the longest list.

### 8.2. Negative tests

Exclusions should be treated as part of the **non-interference contract**:

- Methods with similar names or different overloads.
- Support/telemetry sink packages, to prevent recursion.
- Internal helpers outside policy.
- Entity getters or methods used on the measurement path.
- Transaction/operation types where retry/cache/audit must not apply.
- Methods in same-named classes in other modules/packages.
- Join points outside the intended control flow (for `cflow`).
- Cases where an annotation is absent or placed in the wrong scope.

A particularly critical negative test for security and data privacy: **no logging of sensitive arguments** on methods outside the policy.

### 8.3. Boundary tests

Select boundaries genuinely relevant to the expression:

- `save(String)` vs `save(CharSequence)` vs `save(Object)`.
- `process()` vs `process(int)` vs `process(int...)`.
- Superclass-defined method vs subclass override.
- Interface method vs implementation, annotation on interface vs on implementation method.
- Package `foo.app` vs subpackage `foo.app.internal`.
- Public vs package-private/private, static vs instance.
- Runtime `null`, subclass instances, proxy objects, or asynchronous arguments.
- A method invoked multiple times in recursion/nested calls.

Do not assume how these cases match without checking the **designators**, **pointcut language**, and **interception mechanism** in use.

## 9. Annotation pointcuts: declaration location and retention

Annotation-based pointcuts often express contracts more clearly than method-naming rules, such as marking operations requiring audit. However, annotations can appear in many places:

- Annotation on an interface method.
- Annotation on an implementation method.
- Annotation on a class/base class.
- Annotation on an overridden method in a subclass.
- Annotation retained in class files without runtime retention.
- Annotation placed only on parameters/type uses rather than methods.

An illustrative AspectJ syntax example:

~~~java
// Requires defining the Audited annotation in the real project.
// This is an illustrative pointcut expression, not a standalone program.
pointcut marked():
    execution(@Audited * *(..));
~~~

The exact meaning of the pattern and where annotations are matched must be confirmed against your AOP language's documentation. Do not assume an interface annotation automatically carries over to overriding methods or that method annotations are inherited like class annotations across every mechanism.

**Testing strategy:** build a fixture with a properly annotated method, an unannotated method, an overridden method, and an interface implementation; specify each expected match explicitly. If retention or annotation placement changes, the tests must catch it.

## 10. Inheritance, overrides, interfaces, and generic bridges

### 10.1. Inheritance and overrides

A pointcut using a base type may or may not select a method executing in a subclass, depending on the **type pattern**, chosen signature, and AOP mechanism. With `execution`, watch **which method body actually runs** and where it is woven; with `call`, watch the target/type at the call site.

Suggested tests:

1. Call an inherited method without override.
2. Call an overridden method on a subclass.
3. Call through a variable typed as the interface or superclass.
4. Call `super.method()` inside an implementation.
5. Call via self-call inside a subclass.
6. Call a same-named method outside the target hierarchy.

Do not inspect only one method via reflection to infer all dispatch paths.

### 10.2. Generics and synthetic bridge methods

Java uses **type erasure**. The compiler may generate a **bridge method** to preserve polymorphism when overriding generic methods. For AOP/weaving operating on bytecode, synthetic/bridge methods can affect how many join points are actually seen or which signatures are reported.

Do not assume "one method in source always corresponds to a single execution shadow in every compiler". Use real tests, inspect weave info reports, and verify advice hit counts per invocation when the policy requires executing exactly once.

When upgrading compilers/JDKs or refactoring generic hierarchies, rerun pointcut regression tests. If the project uses code generation or annotation processing, test against the **final artifact** rather than only simple source fixtures.

## 11. Pointcuts with runtime conditions and control flow

A dynamic selection expression can evaluate differently even for identical static signatures.

For example, suppose policy requires intercepting calls within the **control flow** of a critical operation. Here `cflow(...)` can help express scope, but tests need both paths:

~~~text
entryImportant()
  -> helper()
      -> work()      => inside desired cflow

entryOrdinary()
  -> helper()
      -> work()      => outside desired cflow
~~~

Tests must not call `work()` alone: they must trigger **both call trees**. With recursion, determine whether policy wants advice once per depth or once per logical operation; these differ and require an explicit contract.

With `args(SomeSubtype)`, test subclass instances, non-matching object types, `null`, and generic/reflection calls likely to occur in production. Dynamic matching can incur runtime evaluation overhead; measure hot-path impact if the pointcut is broad.

For pointcuts with conditions depending on external state, tests must control state, clock, and policy version to avoid flakiness. Better yet, keep the pointcut describing **where policy runs**, and delegate actor/resource checks to a separately unit-tested policy evaluator.

## 12. Weaving and proxy scope as part of testing

### 12.1. An inactive aspect does not necessarily mean a wrong expression

If a pointcut correctly specifies `execution(...)` yet the target class bytecode is unwoven, advice still will not run. Likewise, with `call(...)`, if the caller is outside the weaving scope, call join points receive no advice. With proxies, calls bypassing the proxy skip interception.

Thus tests need two layers:

1. **Pointcut/selection checks** using fixtures guaranteed to be within the tool's scope.
2. **Pipeline/build/runtime checks** proving real classes are intercepted at runtime.

Tests running in an IDE with a different classpath than the packaged artifact can yield different results. Test execution must validate classpath, aspect versions, woven outputs, and class-loading environment.

### 12.2. Compile-time, binary, and load-time weaving

- **Compile-time weaving (CTW):** compiler/weaver weaves aspect code during source compilation. Tests run on woven bytecode.
- **Post-compile / binary weaving:** weaves existing `.class`/JAR files; tests must load the **output artifact**, not just raw compiled classes.
- **Load-time weaving (LTW):** weaver transforms classes as they are defined; startup tests require proper agent/config and ensuring target classes are not loaded too early.

In LTW, **class loader delegation** can determine which classes the weaver sees. Unit testing with a compiler in an isolated module does not prove an application server loads classes along the same path.

Enabling tool weaving diagnostics (such as `-showWeaveInfo` in `ajc`) helps identify woven join points, yet **weave-info does not replace behavior assertions**. A join point can be woven while advice still runs the wrong number of times or breaks semantics.

### 12.3. Self-invocation has no single universal rule across tools

Do not assert "self-calls are always intercepted" or "self-calls always bypass" without naming the mechanism:

- **Execution-based weaving:** if the target method body is woven, self-calls entering that execution still trigger advice.
- **Call-based weaving:** the call site inside the caller must be woven.
- **Proxy/decorator:** direct calls via `this` inside the target can bypass the outer wrapper/proxy.

A good test specifies **join point kind and mechanism**, rather than generalizing one tool's behavior to all AOP.

## 13. Testing advice independently of match points

Even when the pointcut matches accurately, advice can still be buggy. Design fake targets to verify:

| Property | What to verify |
| --- | --- |
| `proceed` | Called exactly once unless the published contract allows retry/skip |
| Args | Original inputs are not mutated if policy is observation-only |
| Return | Exact value returned by target when no valid transformation applies |
| Exception | Original exception propagated or mapped per contract |
| Cleanup | `finally`/after advice runs properly on required paths |
| Side effects | Not duplicated by faulty around advice |
| Metrics | Hit/advice count not confused with logical operation count |
| Thread safety | Advice state does not leak across concurrent invocations |
| Async | Terminal outcome measured at completion, not merely when returning a future |
| Recursion | Advice does not infinitely trigger its own join point |

In particular, `after returning` does not run when a method throws an exception. To record errors, test `after throwing`; for cleanup, consider `after` or around `finally`. Testing only the happy path creates false confidence on error paths.

## 14. Testing ordering across multiple aspects

A single join point may match tracing, authorization, and metrics simultaneously. Even when each pointcut is independently right, ordering can yield different semantics:

~~~text
Metrics -> Authorization -> Domain
         deny: metrics still counts rejected requests

Authorization -> Metrics -> Domain
         deny: inner metrics does not run
~~~

With caching:

~~~text
Authorization -> Cache -> Domain
         cache hit still goes through authorization

Cache -> Authorization -> Domain
         cache hit can bypass authorization
~~~

With retry:

~~~text
Retry -> Transaction -> Domain
         each attempt can have its own transaction

Transaction -> Retry -> Domain
         multiple attempts may share one transaction
~~~

**Composition testing** using an event collector can verify the before/after chain, target execution count, exceptions, and side effects. When aspect ordering/precedence is configured, test against the real configuration. Never assume class declaration order, file names, or load order determines desired advice order.

A pointcut selection test can lock down the exact match set, yet **cannot prove the system is secure if an outer cache returns early before authorization**. That is why full-pipeline integration tests are needed.

## 15. Mutation testing for pointcuts

One way to measure test suite strength is **intentionally breaking the pointcut**:

- Change `save(String)` to `save(..)`; negative overload tests must fail.
- Change `TaskService.save` to `*Service.save` or a broader pattern; other-class tests must fail if matched.
- Change `execution` to `call` in a fixture with self-calls or unwoven callers; corresponding tests must detect the difference.
- Mistakenly exclude a package; positive tests must fail.
- Disable weaving; integration tests must fail.
- Change `after returning` to another advice type; success/error tests must catch the change.
- Increase `proceed()` calls from one to two; side-effect tests must fail.

These are **intentional test-environment mutations**, not production edits. If removing or altering a pointcut leaves all tests green, the expected set may be too sparse or tests may be testing advice code rather than selection.

Pointcut mutation testing is especially valuable for wildcard-driven broad policies: craft diverse mutations to catch both overmatching and undermatching.

## 16. Avoiding flaky tests and unreliable test data

### 16.1. Concurrency and asynchrony

When multiple threads are intercepted, events from different invocations can interleave. Asserting `List.of(beforeA, afterA, beforeB, afterB)` can fail when a valid concurrent execution interleaves:

~~~text
before A
before B
after B
after A
~~~

Use per-invocation correlation IDs and assert required **happens-before** relations instead of demanding a global linear order absent from the contract. For async callbacks, `after returning` on a method returning `CompletionStage` does not prove business completion. Tests must wait for completion deterministically, distinguish terminal events from handle-return events, and ensure no double close occurs.

### 16.2. Recorders and fakes

In sequential fixtures, an `ArrayList` suffices to verify event sequences. In parallel tests, the collector must be thread-safe or properly synchronized. Do not use external logs with sampling, async batching, or rate limiters as the sole oracle for pointcut hit counts; they can intentionally drop data.

Provide a **simple, unsampled/unfiltered probe** called by advice in test environments and assert against the probe. Keep the recorder itself excluded from the pointcut to prevent instrumentation recursion.

### 16.3. Controlling classpath and shared state

- Run against real woven artifacts without mixing raw classes of the same name on the classpath.
- Reset/initialize event collectors before each test; prevent static state from earlier cases leaking into later ones.
- Verify compiler/JDK, class loader, and AOP tool versions used in CI.
- Avoid depending on framework test execution order.
- Do not rely on `Thread.sleep` hoping a callback finishes in time.
- For aspects with per-target/per-flow state, check cleanup to prevent cross-test interference.

## 17. CI workflow for validating pointcuts

A solid assurance pipeline includes:

1. **Compile code + aspects** or configure runtime weaving exactly as production uses.
2. **Enable weaving diagnostics** in suitable CI steps; archive join point lists/weaver warnings to compare across build changes.
3. **Run positive/negative/boundary selection tests** on woven classes.
4. **Run advice behavior tests** verifying proceed, return, throw, cleanup, and invocation counts.
5. **Run composition tests** with cache, security, retry, transaction, and tracing where applicable.
6. **Run bypass tests** across self-calls, direct access, proxy boundaries, async, and other trusted call paths.
7. **Run regression tests** when packages, signatures, annotations, compilers, or dependencies change.
8. **Benchmark overhead** when a new pointcut matches significantly more methods; watch logging/metrics impact on hot paths.
9. **Review coverage diffs:** are newly matched join points approved? Are previously matched join points allowed to disappear?
10. **Test the final packaged/deployed artifact** rather than only test-specific class directories.

If startup weaving is used, running compile-time `ajc` tests alone does not prove production agents/class loaders work. Include at least one integration test matching the startup model.

### 17.1. A simple inventory table

Each major pointcut can be accompanied by a table like:

| ID | Expected scope | Exclusions | Test type |
| --- | --- | --- | --- |
| PC-1 | Public execution of policy-covered methods | Uncovered overloads, helpers | Selection test |
| PC-2 | Methods with audit annotation at right location | Unannotated methods, incompatible overrides | Annotation fixture |
| PC-3 | Join points inside operation's control flow | Same methods outside flow | Dynamic/cflow fixture |
| PC-4 | Authorization checks at API boundaries | Bypass via cache/proxy/self-call | Integration/security test |
| PC-5 | Span measuring async operation completion | Handle return without terminal success | Completion lifecycle test |

An inventory table does not replace tests; it guides review of **expected scope** before writing a broad, hard-to-interpret expression.

## 18. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Testing only one method with the right name | Fails to catch wrong overload/subclass matches | Explicit match and no-match matrix |
| Asserting only advice ran `>=1` time | Misses extra or missing advice runs | Assert exact set and multiplicity |
| Testing pointcuts on unwoven code | False failures or mistaking advice as broken | Verify artifact/classpath/weaving |
| Using `call` while weaving only target method | Fails to intercept caller call sites | Weave callers or use `execution` per contract |
| Assuming self-calls behave identically in all AOP | Tests assume wrong interception model | Specify join point + proxy/weaving mechanism |
| Overly broad package wildcards | Intercepts helpers, telemetry, sensitive methods | Contracted scope/exclusions + negative tests |
| Testing only the success path | Unknown whether after throwing/finally work | Test errors, returns, and cleanup |
| Copying pointcut logic into expected calculation | Test and implementation share the same bug | Build matrix independently from requirements |
| Ignoring static/bridge/generic edge cases | Unexplained double hits or misses | Test final artifact and weave diagnostics |
| Relying on sampled logs | Inaccurate advice hit counts | Test probe without drops |
| Comparing global event order across threads | Flaky due to scheduler | Correlation IDs, partial order |
| Unit testing only policy without testing scope | Policy is right yet entry paths remain unprotected | Selection + integration/bypass tests |
| Skipping tests after signature/package refactors | Silent pointcut breakage | Regression tests in CI |

## 19. Practical checklist

Before declaring a pointcut "correct", verify:

1. **Requirements:** are lists of join points that *must match* and *must not match* defined independently of the expression?
2. **Join point kind:** method `execution`, `call`, constructor, field, or another event? Did you choose the right kind?
3. **Signatures:** return type, parameter types/counts, visibility, static/instance, and overloads accounted for?
4. **Hierarchy:** do interfaces/overrides/inheritance/generics/bridges change the outcome?
5. **Annotations:** where are annotations placed and retained? Are they matched according to real rules?
6. **Dynamic conditions:** do `args`, `this`, `target`, `cflow`, and runtime values have both positive and negative paths?
7. **Weaving:** are real classes or call sites woven? Does loader/startup config cover them?
8. **Execution counts:** does advice run with the right multiplicity, in the right order, without double counting?
9. **Behavior:** how many times is the target called, and are args/returns/exceptions/cleanup modified unexpectedly?
10. **Composition:** do cache hits, authorization denials, retries, transactions, fallbacks, and async completions skip advice improperly?
11. **CI:** do signature changes, new methods, compiler upgrades, or pointcut edits trigger reliable regression tests?
12. **Security/performance:** no unintended matching of sensitive methods, no recursion, no hot-path overhead explosion?

**Conclusion:** true pointcut testing means testing **the join point set and exclusion paths** on real artifacts. AOP's strength is that one expression can enforce a policy consistently across many places; its risk is that exact same power. Therefore, do not merely prove advice **ran** — prove it **runs in the right places, stays out of the wrong places, runs the right number of times, and leaves business contracts intact**.
