# Testing Return Types, Exceptions, and Null Values in Aspects (AOP)

## 1. Testing aspects is testing contract preservation

In Aspect-Oriented Programming (AOP), pointcuts select join points; advice runs before, after, or around a join point. An aspect can measure timing, log, check permissions, cache, or retry operations. Precisely because advice sits outside business method code, reading a method's body is not enough to confirm the caller actually receives the right result.

An around advice intended only for observation, if written poorly, can cause these bugs:

- Returning null instead of the object the original method returned.
- Returning an object of the wrong type, causing a ClassCastException at the caller.
- Returning null for a method with a primitive return type, causing an unboxing error.
- Confusing a void method with a reference-returning method that returned null.
- Swallowing checked or unchecked exceptions, turning failures into "success".
- Wrapping the original exception against contract or masking it with an error thrown during metric recording.
- Calling proceed() multiple times, duplicating data updates or side effects.
- Observing only the return of a Future/CompletionStage and reporting success while the task is still running.
- Failing to apply to expected join points because pointcut/weaving configuration is mismatched.

**Lesson goal:** thoroughly test return types, return values, nullability, exception propagation, target invocation counts, and advice ordering. Separate unit tests of advice logic from integration tests on real woven/intercepted execution paths.

## 2. Static and dynamic contracts

A Java interface may look like:

~~~java
interface Operations {
    String lookup(String key);
    int count();
    void refresh();
    String load(String key) throws java.io.IOException;
}
~~~

This is an illustrative interface fragment, not a standalone program. Its methods establish two sides of a contract:

**Static contract** consists of signature, return type, checked exceptions in throws, visibility, and the interface against which callers compile.

**Dynamic contract** consists of the actual result, whether null is legal, object identity when required, exception type/cause, completion timing, invocation count, and side effects.

An **observation-only** aspect must generally preserve both. An **intentionally transforming** aspect (such as exception mapping, caching, or retry) may legitimately differ in documented ways, requiring its own contract for testing.

| Original execution path | Technical outcome observed by advice | Caller expectation when aspect is observation-only |
| --- | --- | --- |
| Returns object P | RETURN_VALUE | Receives exact object P |
| Returns allowed null | RETURN_NULL | Receives null |
| Returns int 7 | RETURN_VALUE | Receives primitive value 7 |
| Void finishes normally | RETURN_VOID | No return value; right side effects |
| Throws IOException E | THROW_IOException | Receives E per checked contract |
| Throws IllegalStateException E | THROW_IllegalStateException | Receives E, not swallowed |
| Throws AssertionError E | THROW_AssertionError | E propagates, not turned into success |
| Before advice denies access | DENY | Target is not executed |

Reference comparison with == is a strong check for **observation-only aspects**: it catches object replacement. For aspects permitted to copy immutable values, the contract may require value equality rather than identity.

## 3. Return type categories to test separately

### 3.1. Reference types

Examples include String, Product, List, arrays, or an interface subtype. Verify:

1. Value is unchanged.
2. Object identity is preserved if required by contract.
3. Runtime class or valid subtype is not cast improperly.
4. Mutable results are not altered or consumed by advice before the caller receives them.
5. Generic types and collection elements are not corrupted.

If all tests use Object and avoid calling through the real interface, you may miss a ClassCastException that surfaces only at typed call sites.

### 3.2. Primitive types

All of boolean, byte, short, char, int, long, float, and double must be forwarded accurately. When using reflection or Java dynamic proxies, primitives undergo **boxing** into Object inside handlers and **unboxing** back to the caller. A handler returning null for an int method cannot safely mean "no data"; it throws a runtime failure.

Test at least one primitive type and add domain boundary cases such as negative values, zero, boolean false, or NaN where relevant. Observation-only aspects must never round or recompute values unintentionally.

### 3.3. Void is not a nullable reference

In reflection, Method.invoke() returns null for void methods, which does not make void a "null-returning method". Using null as the sole signal to record outcomes skews logs and metrics.

~~~java
String outcome = method.getReturnType() == void.class
        ? "RETURN_VOID"
        : result == null ? "RETURN_NULL" : "RETURN_VALUE";
~~~

This snippet belongs inside an InvocationHandler with appropriate method and result variables. For void, confirm side effects occur the expected number of times rather than merely checking no exception was thrown.

### 3.4. Optional, collections, streams, and async

- Optional.empty() is **a non-null object**, distinct from returning null.
- A List or array may contain null elements even when the container itself is non-null.
- Streams, Iterators, and InputStreams may be single-use; advice consuming them to log can starve the caller of data.
- Returning a Future/CompletionStage normally yields a **task handle**. Final task status must be observed at completion, not inferred when the method returns.
- Generics and covariant returns should be tested from properly typed callers to catch incompatible casts.

## 4. Null: interpret from the contract, never guess from the value

Three distinct states matter:

1. **Nullable contract:** failing to find a record may legitimately return null. Advice must not convert null into an exception.
2. **Non-null contract:** returning null violates the method's promise. If an aspect enforces non-null validation, that is an intentional policy and its specified exception must be tested.
3. **No return value:** void is not a nullable case.

A method can return a normal value on one call and null on another. Test suites should exercise both and verify distinct recorded outcomes. Also test null arguments and nulls inside containers when within pointcut scope.

Common bug example:

~~~java
Object result = proceed();
System.out.println(result.getClass().getSimpleName());
return result;
~~~

This is Java-style pseudocode for around advice, non-compilable standalone because proceed() is undefined. If result is null, the logging logic itself throws NullPointerException even though the target succeeded. Logging must null-check first and never introduce new errors outside contract.

## 5. Exceptions: right type, cause, and identity

In Java, distinguish:

- **Checked exceptions:** e.g. IOException. Callers must declare or handle them.
- **Unchecked exceptions:** RuntimeException and subclasses like IllegalArgumentException, IllegalStateException.
- **Errors:** represent serious failures or programming errors. Observation-only advice should neither swallow them nor turn them into success.

Testing merely that "some exception was thrown" is not enough. Compare:

- Exception class.
- Reference to the exact exception instance when no translation policy exists.
- Message and cause when part of the contract.
- Whether the target executed and how many times.
- Whether the exception came from **target**, **advice**, or **interceptor mechanics**.
- That error paths are never misrecorded as success or converted to return values.

A structurally sound observation-only around advice:

~~~text
try:
    result = proceedExactlyOnce()
    recordNormalCompletionBestEffort()
    return result
catch originalThrowable:
    recordFailureBestEffort(originalThrowable)
    throw originalThrowable
~~~

This is pseudocode, not a specific AOP language. Note: if recordNormalCompletionBestEffort() can throw an exception, an outer catch block could mistake it for a target error. Separate telemetry try/catch blocks to preserve error provenance and avoid masking the original exception.

### Exceptions under reflection

Method.invoke() wraps exceptions thrown by the target method in InvocationTargetException. If a proxy rethrows this wrapper directly, callers no longer receive IOException or IllegalStateException per the original contract. Handlers should unwrap:

~~~java
try {
    return method.invoke(target, args);
} catch (java.lang.reflect.InvocationTargetException ex) {
    throw ex.getCause();
}
~~~

This snippet belongs in InvocationHandler.invoke(...) declaring throws Throwable. Under Java dynamic proxies, checked exceptions thrown from the handler must be compatible with the interface's throws clause. Throwing an undeclared checked exception gives the caller UndeclaredThrowableException. Do not treat that wrapper as proof the target threw the wrong exception; identify which layer transformed the error.

## 6. Complete runnable Java 17 example

The example uses a dynamic proxy to **simulate around advice at an interface boundary**. It does not cover the full semantics of all weaving mechanisms, yet enables standalone tests verifying exact value/exception invariants.

Items to check: Token object preserves identity; int 7; null; normal String; void side effect; exact instances of IOException, IllegalStateException, and AssertionError; exactly eight target calls; outcomes in exact order.

Create **AspectContractTest.java**:

~~~java
import java.io.IOException;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;

public class AspectContractTest {
    record Token(String id) {}

    interface Endpoint {
        Token token();
        int number();
        String nullable(boolean present);
        void touch();
        String checked() throws IOException;
        String unchecked();
        String fatal();
    }

    static final class Core implements Endpoint {
        final Token token = new Token("A");
        final IOException io = new IOException("storage");
        final IllegalStateException bad = new IllegalStateException("invalid");
        final AssertionError fatal = new AssertionError("crash");
        int calls;
        int touches;

        public Token token() { calls++; return token; }
        public int number() { calls++; return 7; }
        public String nullable(boolean present) {
            calls++;
            return present ? "ok" : null;
        }
        public void touch() { calls++; touches++; }
        public String checked() throws IOException { calls++; throw io; }
        public String unchecked() { calls++; throw bad; }
        public String fatal() { calls++; throw fatal; }
    }

    static final class Recorder implements InvocationHandler {
        final Endpoint target;
        final List<String> outcomes = new ArrayList<>();

        Recorder(Endpoint target) { this.target = target; }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            try {
                Object result = method.invoke(target, args);
                String outcome = method.getReturnType() == void.class
                        ? "RETURN_VOID"
                        : result == null ? "RETURN_NULL" : "RETURN_VALUE";
                outcomes.add(method.getName() + ":" + outcome);
                return result;
            } catch (InvocationTargetException ex) {
                Throwable cause = ex.getCause();
                outcomes.add(method.getName() + ":THROW_"
                        + cause.getClass().getSimpleName());
                throw cause;
            }
        }
    }

    static void check(String name, boolean condition) {
        if (!condition) throw new AssertionError(name);
        System.out.println("PASS " + name);
    }

    public static void main(String[] args) throws IOException {
        Core core = new Core();
        Recorder recorder = new Recorder(core);
        Endpoint endpoint = (Endpoint) Proxy.newProxyInstance(
                Endpoint.class.getClassLoader(),
                new Class<?>[] { Endpoint.class }, recorder);

        check("reference identity", endpoint.token() == core.token);
        check("primitive", endpoint.number() == 7);
        check("null", endpoint.nullable(false) == null);
        check("normal value", "ok".equals(endpoint.nullable(true)));
        endpoint.touch();
        check("void side effect", core.touches == 1);

        try {
            endpoint.checked();
            throw new AssertionError("checked exception missing");
        } catch (IOException actual) {
            check("checked identity", actual == core.io);
        }
        try {
            endpoint.unchecked();
            throw new AssertionError("runtime exception missing");
        } catch (IllegalStateException actual) {
            check("unchecked identity", actual == core.bad);
        }
        try {
            endpoint.fatal();
            throw new AssertionError("Error missing");
        } catch (AssertionError actual) {
            check("Error identity", actual == core.fatal);
        }

        check("proceed once", core.calls == 8);
        check("outcomes", recorder.outcomes.equals(List.of(
                "token:RETURN_VALUE", "number:RETURN_VALUE",
                "nullable:RETURN_NULL", "nullable:RETURN_VALUE",
                "touch:RETURN_VOID", "checked:THROW_IOException",
                "unchecked:THROW_IllegalStateException",
                "fatal:THROW_AssertionError")));
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac --release 17 AspectContractTest.java
java AspectContractTest
~~~

**Exact stdout:**

~~~text
PASS reference identity
PASS primitive
PASS null
PASS normal value
PASS void side effect
PASS checked identity
PASS unchecked identity
PASS Error identity
PASS proceed once
PASS outcomes
~~~

This program **was compiled with javac --release 17 and ran successfully** in a JDK 21 environment. All ten checks PASS. Using --release 17 enforces API and syntax checks compatible with Java 17.

### Reading the test checks

1. **Reference:** token() through the proxy returns the exact instance created by Core, proving the observation aspect does not replace the object.
2. **Primitive:** number() still returns int 7; reflection uses Integer internally yet the caller sees the right primitive int.
3. **Null:** nullable(false) legitimately returns null. The other branch nullable(true) returns String "ok", so the recorder must distinguish them.
4. **Void:** touch() returns nothing; the side effect touches increments by exactly one.
5. **Checked exception:** the original IOException is rethrown, not wrapped in InvocationTargetException or another RuntimeException.
6. **Unchecked exception:** the original IllegalStateException is not swallowed.
7. **Error:** the original AssertionError is not converted to another exception.
8. **Proceed count:** Core receives eight calls, with no accidental retries or duplicate calls from the recorder.
9. **Outcomes:** the recorder logs RETURN_VOID separately from RETURN_NULL and preserves all three failure categories by Throwable type.

The test runs sequentially, so ArrayList in Recorder is simply a lightweight assertion structure. Under concurrency, collectors need thread-safe design and resource bounds. Java dynamic proxy only intercepts calls **through the proxy interface**; never assume direct calls to Core or self-invocations are intercepted.

## 7. Testing advice logic separately from real weave points

A complete test suite should have two layers.

### 7.1. Advice mechanics unit tests

Build test doubles for proceed/target that can:

- Return a fixed object instance.
- Return primitive types.
- Return valid null.
- Return void with a side-effect counter.
- Throw exact instances of checked exceptions, unchecked exceptions, or Errors.
- Track proceed invocation counts.
- Make the telemetry collector throw errors to measure impact on the target.
- Test mutable results, arrays, Optional, generics, and streams if required by the API.

This layer confirms branching and propagation logic, though it **does not guarantee the pointcut selects the right join points**.

### 7.2. Real interception/weaving integration tests

Boot the app or test fixture with real AOP configuration to verify:

1. Pointcut selects the right method call/execution, overload, annotation, or parameter types.
2. Advice runs in the designed order.
3. Real callers observe contract-compliant return values, nulls, and checked exceptions.
4. Direct calls, self-invocations, static contexts, or non-proxied methods behave within the mechanism's scope.
5. When multiple aspects participate (cache, authorization, retry, transaction, tracing), values and exceptions remain accurate.
6. Toggling optional observation parts on/off does not alter business behavior.

In particular, testing only the core class does not prove the aspect applied: that test does not verify weaving. With code-style AspectJ, compile/weave with the right tool and execute against the genuinely woven classes; the Java dynamic proxy example here is a valuable contract check, not a substitute for AspectJ integration tests.

## 8. Testing collector failures without masking business outcomes

Consider advice recording metrics in finally:

~~~text
start = monotonicClock.now()
try:
    return proceed()
finally:
    metrics.record(elapsed)
~~~

This is pseudocode. If metrics.record(...) throws an exception, that error can **replace the original return value or exception**. When metrics are best-effort, isolate metric-recording errors to preserve the business outcome.

| Target | Collector | Expected from best-effort aspect |
| --- | --- | --- |
| Returns object P | Succeeds | Returns P |
| Returns object P | Throws error | Still returns P |
| Returns null | Throws error | Still returns null |
| Returns void | Throws error | Still completes void |
| Throws IOException E | Succeeds | Throws E |
| Throws IOException E | Throws error | Still throws exact E |
| Throws Error E | Throws error | Still propagates exact original Error |

Check error provenance and proceed counts. Never simply catch all Throwable and return null. If the feature under test is **mandatory domain audit** rather than best-effort metrics, error policy may require failing; document that separate contract explicitly.

### Zero, one, and multiple proceed calls

- Observation aspect with normal target execution: typically must call proceed once.
- Authorization denial advice: must call proceed **zero** times on the denied branch.
- Intentional retry policy: may call multiple times **only when** contract, idempotency, and retry limits permit.
- Cache hit: may skip calling target; tests must then confirm the right cached result is returned for the context.

Thus, "proceed once" is an invariant of **the aspect type in this example**, not a law for every around advice.

## 9. How exceptions from advice, target, and proxy differ

To diagnose accurately, distinguish:

1. Exceptions from before/around advice before proceed: target was never called.
2. Exceptions from target: must preserve type, cause, and identity per contract.
3. Exceptions from after-returning/after/finally: can mask the original outcome.
4. Exceptions from reflection/proxy: can be InvocationTargetException, UndeclaredThrowableException, IllegalAccessException, ClassCastException, or unboxing failures depending on implementation.

A check using only assertThrows(Exception.class) is too weak: it can PASS when the target throws IOException while the interceptor throws ClassCastException. Assert the exact exception class, message/cause, target invocation count, and exact instance when needed.

If an aspect **intentionally translates** exceptions, maintain a verified mapping table, preserve needed causes, and verify unmapped exceptions pass through unchanged.

## 10. Asynchronous cases: return is not completion

For CompletionStage<T>, a method can return a handle successfully long before the underlying task finishes.

Tests must separate:

**Return-boundary tests**
- Advice returns the right handle or an allowed wrapper per contract.
- Does not call join()/get() to block.
- Does not introduce unexpected cancellation coupling across callers.
- Does not treat returning a Future as final operation success.

**Completion-boundary tests**
- Stage completes with a non-null value.
- Stage completes normally with null.
- Stage completes exceptionally, preserving the proper root cause.
- Cancellation is recorded distinctly from success and general failure per contract.
- Observation callbacks do not fail the stage due to metric-recording errors.

With Future.get() or join(), wrapper exceptions exposed by waiting APIs can differ from internal task exceptions; check root causes. Consumption paths of streams, iterators, or publishers also need testing at consumption time, not just method-return time.

## 11. Minimum regression testing table

| Group | Case | Key invariant |
| --- | --- | --- |
| Reference | Returns object | Type, value, identity if required |
| Reference | Returns subtype | No improper cast |
| Primitive | int/boolean | Exact value/type |
| Void | Side effect | Called exact count, completes normally |
| Nullable | Returns null | Not turned into error or dummy object |
| Nullable | Returns non-null | Value unchanged |
| Checked | IOException | Original error per contract, no unintended wrap |
| Unchecked | IllegalStateException | Error not swallowed |
| Error | AssertionError | Not turned into success |
| Recorder | Metric recording fails | Does not mask return/exception if best-effort |
| Pointcut | Call through advice | Advice fires at the right boundary |
| Pointcut | Non-matching | Does not alter out-of-scope code |
| Composition | Multiple aspects | Ordering and outcomes follow policy |
| Async | Future returns before completion | Does not record final success prematurely |
| Async | Completion null/error/cancel | States distinguished |
| Concurrency | Multiple threads | Thread-safe collector, no race/miscount |

### Common mistakes

- Testing one String return and assuming compatibility with primitives/void.
- Treating result == null as always an error or always void.
- Calling result.getClass() without a null check.
- Using Method.invoke() without unwrapping InvocationTargetException.
- Swallowing RuntimeException or Error to keep dashboards "green".
- Asserting only exception messages without checking type/cause.
- Metric sink throwing in finally and masking the original IOException.
- Auto-retrying and multiplying side effects without idempotency.
- Testing core classes directly without testing woven call paths.
- Failing to test real completion of async tasks.

## 12. Project adoption checklist

1. Document all return types a pointcut can match, including primitives, void, and nullable references.
2. Define whether null is valid per method rather than guessing from generic object types.
3. Specify whether advice only observes or intentionally transforms results.
4. Test exact values, identity where appropriate, and side effects.
5. Test checked, unchecked, and Error paths; verify types and cause/identity as needed.
6. When using reflection, check unwrapping rules and interface throws compatibility.
7. Test errors thrown by advice logic itself, especially collectors inside finally.
8. Verify proceed counts on every branch.
9. Verify real pointcuts/weaving via integration tests, not unit tests alone.
10. Test async at both method-return and task-completion boundaries.
11. Add negative-path tests to CI and rerun whenever method signatures or aspect order change.
12. Use minimal diagnostic trace/logs without exposing sensitive parameters.

**Conclusion:** properly written aspects not only run at the right join points, they must also **respect the original method's contract**. References, primitives, void, legitimate nulls, checked/unchecked exceptions, Errors, and async completions each require dedicated tests. Combining advice logic tests with real weaving tests is an effective defense against subtle AOP defects.
