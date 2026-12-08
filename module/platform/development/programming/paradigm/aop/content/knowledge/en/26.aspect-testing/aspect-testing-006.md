# Testing Self-Invocation, Direct Calls, and Unwoven Code in AOP

## 1. Goal: verifying advice is genuinely present on the execution path

In **Aspect-Oriented Programming (AOP)**, a *pointcut* selects a set of *join points* while *advice* implements cross-cutting behavior such as logging, tracing, metrics, access control, or transactions. However, **a declared pointcut does not guarantee advice runs**: actual call paths may bypass proxies, bytecode containing join points may not be woven, or pointcut conditions may fail to match.

This lesson focuses on three easily overlooked paths:

1. **Self-invocation:** one method on a target calls another method on itself, e.g., `this.inner()`.
2. **Direct calls:** a caller holds a reference to the raw target and calls it without going through the expected proxy/wrapper.
3. **Unwoven code:** classfiles or call sites were never transformed via compile-time, post-compile, or load-time weaving.

**Three independent questions** must be answered before declaring tests green:

- **Does the pointcut select the right join points?** Check `call` vs `execution`, signatures, overloads, annotations, package scope, and dynamic conditions.
- **Does the advice-attachment mechanism apply there?** With proxies, do actual calls pass through the proxy? With bytecode weaving, are the required method bodies or call sites woven?
- **Is runtime behavior right?** Does advice run 0, 1, or multiple times; how many times is the original method called; are returns, exceptions, side effects, and contexts preserved?

This covers general foundational and advanced AOP. Examples below use **JDK dynamic proxy** and **code-style AspectJ** to contrast two mechanisms, without treating one mechanism's rules as universal across all AOP.

## 2. Three concepts: pointcut match, interception, and runtime contract

A call can be modeled as:

~~~text
caller
  -> call path / call site
  -> (proxy or woven bytecode if present)
  -> selected advice
  -> business operation
~~~

**Pointcut match** states whether a join point satisfies selection criteria. **Interception** states whether the AOP mechanism actually sits on the execution path. **Advice contract** states how advice may observe, short-circuit, retry, transform errors, or manage resources.

Suppose a pointcut selects all methods named `charge`, yet a background job calls the implementation directly instead of via proxy. Charge logic still runs, yet audit/authorization advice attached to the proxy **never runs**. Conversely, a class may be woven yet outside the pointcut, so advice still does not run. Likewise, advice may run yet return early before invoking business logic; checking only a log saying "advice entered" is insufficient.

For mandatory policies like access control or audit, **missing advice can be a security vulnerability**, not merely lost telemetry. Tests must prove every entry point to sensitive resources has proper enforcement, potentially including checks at data/resource boundaries.

## 3. Proxies and self-invocation

### 3.1 Which calls does a proxy intercept?

A proxy acts as an intermediary object:

~~~text
Client -> ServiceProxy -> advice -> ServiceTarget.outer()
~~~

Suppose `ServiceTarget.outer()` calls:

~~~java
String outer(String value) {
    return "outer(" + inner(value) + ")";
}
~~~

With a **JDK dynamic proxy** delegating interface methods to a target, `inner(value)` called on `this` invokes the target itself, **without looping back through the proxy's invocation handler**.

~~~text
Client
  -> Proxy.outer()       [advice: outer]
       -> Target.outer()
            -> this.inner()  [calls Target.inner directly]
~~~

Calling `Proxy.inner()` from an external caller is intercepted by advice, whereas `Target.outer() -> this.inner()` does not trigger another proxy interception. This is a property of reference indirection, not the method name `inner`.

### 3.2 When direct calls bypass the proxy

If a caller holds both references:

~~~java
Service proxy = createProxy(target);
proxy.operation();    // may pass through advice
target.operation();   // bypasses proxy
~~~

This is illustrative, non-standalone code. Likewise, `new ServiceImpl()` creates an unwrapped instance; calls on it skip proxy advice. That a class *can* be proxied does not mean every instance and every call path is proxied.

**Boundary note:** Other proxy or weaving techniques support different interception surfaces. Never state "all self-invocation bypasses AOP"; the accurate statement here is **internal calls on the target bypass JDK dynamic proxy handlers**.

## 4. Standalone Java 17+ example: three call paths

The following example builds a JDK dynamic proxy, logs methods **that actually pass through the handler**, and compares against direct calls. No dependencies beyond the JDK are needed.

**File `ProxyPathTest.java`:**

~~~java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;

public class ProxyPathTest {
    public interface Service {
        String outer(String value);
        String inner(String value);
    }

    public static final class ServiceImpl implements Service {
        @Override
        public String outer(String value) {
            return "outer(" + inner(value) + ")";
        }

        @Override
        public String inner(String value) {
            return "inner(" + value + ")";
        }
    }

    public static final class CountingAdvice implements InvocationHandler {
        private final Service target;
        private final List<String> calls;

        CountingAdvice(Service target, List<String> calls) {
            this.target = target;
            this.calls = calls;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            if (method.getDeclaringClass() == Object.class) {
                try {
                    return method.invoke(target, args);
                } catch (InvocationTargetException error) {
                    throw error.getCause();
                }
            }

            calls.add(method.getName());
            try {
                return method.invoke(target, args);
            } catch (InvocationTargetException error) {
                throw error.getCause();
            }
        }
    }

    static Service wrapped(Service target, List<String> calls) {
        return (Service) Proxy.newProxyInstance(
            Service.class.getClassLoader(),
            new Class<?>[] { Service.class },
            new CountingAdvice(target, calls)
        );
    }

    public static void main(String[] args) {
        ServiceImpl target = new ServiceImpl();
        List<String> calls = new ArrayList<>();
        Service proxy = wrapped(target, calls);

        System.out.println("through-proxy=" + proxy.outer("A"));
        System.out.println("observed=" + calls);

        System.out.println("explicit-proxy=" + proxy.inner("B"));
        System.out.println("observed=" + calls);

        System.out.println("direct-target=" + target.inner("C"));
        System.out.println("observed=" + calls);

        Service unwrapped = new ServiceImpl();
        System.out.println("unwrapped=" + unwrapped.outer("D"));
        System.out.println("observed=" + calls);

        if (!calls.equals(List.of("outer", "inner"))) {
            throw new AssertionError("Incorrect proxy interception");
        }
    }
}
~~~

Compile and run:

~~~bash
javac ProxyPathTest.java
java ProxyPathTest
~~~

**Deterministic stdout:**

~~~text
through-proxy=outer(inner(A))
observed=[outer]
explicit-proxy=inner(B)
observed=[outer, inner]
direct-target=inner(C)
observed=[outer, inner]
unwrapped=outer(inner(D))
observed=[outer, inner]
~~~

**Line-by-line explanation:**

- `proxy.outer("A")` passes through the handler and records `outer`. `ServiceImpl.outer()` calls `this.inner()` directly on the target, so the handler **does not** record `inner` for the internal call.
- `proxy.inner("B")` is invoked by the caller directly **on the proxy**, so it adds `inner`.
- `target.inner("C")` calls the raw object without changing the recorded interception list.
- `unwrapped.outer("D")` never passes through a proxy; neither `outer` nor `inner` is recorded by the handler above.
- Checking `List.of("outer", "inner")` proves **expected advice count and order**, not just business return values.

The code uses an `ArrayList` in a sequential test. If multiple threads call the proxy concurrently, the recorder needs thread-safe synchronization and must wait for all runs to finish before reading results.

## 5. Bytecode weaving differs from proxies: `call` vs `execution`

In AspectJ, weaving transforms bytecode at matching join points. Two key kinds:

- **`execution(void Worker.inner())`:** selects entry into the *method body* of `Worker.inner()`. For execution advice to run, the classfile containing `Worker.inner` must be properly woven.
- **`call(void Worker.inner())`:** selects the *call site* `worker.inner()`. For call advice to run, bytecode containing the **call site** must be woven.

This distinction is decisive when testing unwoven code.

| Scenario | Target's `execution` advice | Caller's `call` advice |
| --- | --- | --- |
| Caller woven, target woven, pointcut matches | May run | May run |
| Caller **unwoven**, target woven | Can still run | Does not run at unwoven call site |
| Caller woven, target **unwoven** | Does not run on unwoven method execution | Can still run at woven call site |
| Both caller and target unwoven | No advice from weaving at either location | No advice at call site |
| Pointcut does not match | Does not run even if target woven | Does not run even if caller woven |

"May" depends on dynamic pointcut/runtime conditions and weaving scope. **An unwoven target does not mean all `call` advice disappears**, and **an unwoven caller does not mean `execution` advice on a woven target is skipped**.

### Self-invocation with woven execution

If `outer()` calls `this.inner()`, and `inner()`'s body is woven with an `execution` advice, then when the JVM executes `inner()`, the advice **can still run** despite being an internal call. Never transfer pure proxy conclusions blindly to AspectJ weaving.

### Self-invocation with woven call

A `this.inner()` statement inside `outer()` also has a call site. If bytecode containing that call site is woven and the pointcut matches, `call` advice can run; if the call site is unwoven, it will not. What matters is the **location of the call instruction**, not just the implementation's location.

## 6. AspectJ example: self-invocation still triggers execution advice

This example consists of one Java file and one code-style AspectJ file. `outer` calls `inner` on the same object; the aspect selects **method execution** of `inner`.

**File `WovenSelfCallDemo.java`:**

~~~java
public class WovenSelfCallDemo {
    public static void main(String[] args) {
        Worker worker = new Worker();
        worker.outer();
    }
}

class Worker {
    void outer() {
        inner();
    }

    void inner() {
        System.out.println("body inner");
    }
}
~~~

**File `WovenSelfCallAspect.aj`:**

~~~java
public aspect WovenSelfCallAspect {
    before(): execution(void Worker.inner()) {
        System.out.println("advice inner");
    }
}
~~~

Use JDK 17 and a Java 17-compatible AspectJ `ajc` compiler with `aspectjrt.jar`. Place both files in the same directory:

~~~bash
mkdir -p out
ajc -17 -d out WovenSelfCallDemo.java WovenSelfCallAspect.aj
java -cp "out:aspectjrt.jar" WovenSelfCallDemo
~~~

If your environment does not include runtime on the compile classpath automatically, add `-classpath aspectjrt.jar` to `ajc` per your toolchain. On Windows, use `;` instead of `:` as the classpath separator.

**Stdout when weaving succeeds:**

~~~text
advice inner
body inner
~~~

`worker.outer()` enters `inner()` via self-invocation, yet because **`Worker.inner`'s body was woven**, the advice prints before the business message.

### Control experiment with unwoven classfiles

Compile **only the plain Java file** into a separate directory:

~~~bash
mkdir -p plain
javac -d plain WovenSelfCallDemo.java
java -cp plain WovenSelfCallDemo
~~~

**Plain build stdout:**

~~~text
body inner
~~~

Business output is identical while advice is absent. Separate build directories prevent stale classfile confusion: never compile with `javac` into the same woven output folder and treat it as a valid control check.

**Tooling distinction:** `.aj` files using `aspect` syntax do not compile with plain `javac`. The Java 17 example in section 4 runs with the JDK alone, whereas this example requires **the AspectJ compiler and runtime**. If builds fail or classpaths are wrong, never assume the program is woven.

## 7. Planning tests in three layers

### Layer 1: pointcut coverage

Inventory operations:

| Operation / entrypoint | Mandatory advice? | Join point to verify | What to exclude |
| --- | --- | --- | --- |
| Data write command | Authorization and audit | Method execution at protected boundary | Pure helpers |
| Sensitive data read | Authorization | Boundary/resource access | Declared public endpoints |
| External resource call | Metrics/circuit breaker by design | Specific call site or execution | Out-of-scope internal clients |
| Data-mutating background job | Mandatory policy | Job entry and data paths | Must not slip through by skipping API |
| Metrics/exporter code | Usually excluded | Prevent recursive self-instrumentation | Avoid recursion |

From this inventory compute:
- **False negative:** point *requiring* advice that fails to match/intercept.
- **False positive:** point *forbidding* advice that gets intercepted, adding overhead or altering semantics.

Never use method name prefixes as proof of permission. Access rules must rely on authenticated principals, actions, resources, and real context; pointcuts are merely the attachment vehicle.

### Layer 2: wiring and weaving

For proxies, verify:

- Do entry points receive **proxy or target**? Is anything instantiated directly with `new`?
- Does the handler intercept the right interface methods/signatures?
- Do self-invocations, callbacks, or jobs hold raw target references?
- Do nested proxies cause advice to run multiple times?

For bytecode weaving, verify:

- Which classfiles are actually woven; classes with call sites or method executions?
- Does the build use compile-time, binary/post-compile, or load-time weaving?
- Are package/module/jar includes/excludes and runtime conditions right?
- Does runtime bytecode come from the woven build output, or do build caches/classpaths serve plain classes?
- Does the load-time transformer activate **before** target classes are defined?
- Are classloaders, module access, compiler, and runtime compatible?

### Layer 3: runtime behavior

In each test, verify:

- Advice runs **the exact expected number of times** (0/1/n per contract).
- Original method runs the exact number of times without duplicated side effects.
- Original return values and exceptions are preserved if advice is observation-only.
- When access-control advice denies, business methods execute zero times.
- On errors, timeouts, and cancellations, resources are released properly per lifecycle.
- Multi-aspect ordering matches contract: authorization, transaction, retry, audit, and metrics behave differently if reordered.

Having right metadata or the right proxy class type is **not enough** if tests do not observe actual runtime behavior.

## 8. Test matrix for self-invocation and direct calls

| Case | How it is called | Expectation in illustrative JDK proxy |
| --- | --- | --- |
| Through proxy | `proxy.inner("X")` | Handler records `inner` |
| Proxy to outer | `proxy.outer("X")` | Handler records `outer` |
| Self-invocation | `outer -> this.inner` on target | No **extra** `inner` interception in handler |
| Direct target | `target.inner("X")` | No interception |
| Unwrapped object | `new ServiceImpl().inner("X")` | No interception |
| Non-interface method | Caller calls method present only on target | JDK proxy does not expose that method |
| Reflection on proxy | `Method.invoke(proxy, ...)` for matching interface method | Can pass through handler |
| Reflection on target | `Method.invoke(target, ...)` | Bypasses proxy handler |
| Target throws exception | Proxy calls target | Handler forwards exact original error |
| Multiple threads | Multiple callers sharing proxy | Accurate counts and thread-safe state if needed |
| Callback holding target | Task holds raw target | Not intercepted by proxy handler |
| Callback holding proxy | Task holds proxy | Can be intercepted when calling interface methods |

**Reflection does not automatically mean bypass.** What decides is the actual receiver of the call and the join point/mechanism used. With woven execution advice, reflection calling a woven target can still trigger execution advice.

When a test verifies "direct calls have no advice", that describes the proxy boundary. **Never use that test as proof that direct calls are safe** if policy requires every sensitive write to be guarded; the architecture must close bypass paths or enforce checks deeper.

## 9. Testing unwoven code and diagnosing builds

### 9.1 Compile-time, binary, and load-time weaving

- **Compile-time weaving:** compiler processes source/aspects and emits bytecode already containing advice.
- **Binary/post-compile weaving:** already-compiled code is woven in a subsequent build step.
- **Load-time weaving:** bytecode is transformed at class-load time per loader/agent configuration.

A class written in the same project as an aspect **is not proof of weaving**. Verify the actual bytecode loaded by the JVM.

### 9.2 Common causes of missing weaving

1. A module compiled with `javac` enters runtime without passing through the weaver.
2. Dependency JAR falls outside includes, `inpath`, or target classloaders.
3. Refactoring renames packages, methods, or annotations so pointcuts stop matching.
4. Load-time weaver initializes **after** target classes were already loaded.
5. Another classloader does not participate in the same transformation setup.
6. Build cache serves stale classfiles; classpath prioritizes plain classes ahead of woven classes.
7. Incompatible bytecode version/JDK/compiler/runtime.
8. Aspect omitted from the build or improperly registered at runtime.

### 9.3 Evidence to collect

- Lists of woven/matched join points from the compiler/weaver when supported.
- Classpath entries, JDK/compiler/weaver versions, and checksums of executed artifacts.
- An advice probe at mandatory join points proving execution in **real integration**.
- A negative test at excluded points proving advice stays off.
- Diffs of join point counts before/after refactoring.
- Control comparisons between separate woven and plain output directories as shown earlier.

Never mix two builds in one directory, and never look solely at `.aj` files or source annotations to conclude bytecode contains advice.

## 10. Async, callbacks, threads, and event sources

A method may return `CompletionStage` or `Future` quickly and run work on an executor. Around advice wrapping the **stage-creating call** can finish before actual work runs. Tests must distinguish:

- Does advice run when the method returns the stage?
- Does the background task call methods on proxy or raw target?
- Are contexts like authenticated identity, trace ID, and deadline propagated safely across threads?
- When measuring **completion**, is the callback attached once to the terminal outcome?
- Does cancelling the future mean background work stopped? Never assume so.

For event publishers, creating a publisher rarely creates subscriptions or emits items yet. A publisher can have multiple subscribers, multiple `onNext` calls, and `onError`, `onComplete`, or `cancel` signals. Clarify whether tests check publisher creation, each subscription, or stream lifecycle. Observing/logging advice must never add extra subscriptions, alter `request(n)`, or buffer unboundedly and break backpressure.

When a callback runs after the outer method returned, the original call stack and control-flow pointcut context may no longer exist. Never rely on `ThreadLocal` propagating automatically across executors.

## 11. Checking advice that runs in wrong order or duplicates

A test checking only for a `before` log line still does not prove advice is correct. Example:

~~~text
Metrics(Retry(Transaction(Operation)))
~~~

With metrics outside retry, one logical request is measured once across all attempts. With metrics inside retry:

~~~text
Retry(Metrics(Transaction(Operation)))
~~~

it counts each attempt separately. Similarly when audit sits inside or outside cache/authorization: a short-circuit branch can prevent inner advice from executing.

Tests must verify **outer → inner**, original call counts, advice counts, and success/deny/error behavior. Exclude infrastructure code from pointcuts so advice calling a logger doesn't intercept the logger itself, causing recursion or double telemetry.

If a request travels API → service → repository, all three join points may be instrumented; that is three interceptions, **not** three user requests. Name metrics according to the true measurement unit.

## 12. Negative testing patterns and key invariants

**Positive test:** a mandatory operation enters through the production entry point; advice is recorded the expected number of times with proper side effects.

**Negative test:** an out-of-scope operation enters through the same entry point; zero advice is recorded.

**Bypass test:** attempt direct target/internal calls; if the mechanism allows bypassing mandatory policy, the test must flag an architectural gap rather than treating bypass as a safe exclusion.

**Unwoven test:** run plain artifact against woven control; observe the expected difference.

Solid invariants:

1. On authorization deny, business method execution count is **0**, not just "an exception occurred".
2. On allow with pure observation advice, the original method executes **exactly once** and callers receive exact original values/errors.
3. Each selected join point triggers the contracted advice count without missing or unintended duplication.
4. When renaming/moving packages/overloading, mandatory operation lists remain verified.
5. On exceptions, advice still records accurate outcomes without masking business errors.
6. On async completion, resources/contexts clean up and events record once.
7. When unwoven or bypassing proxies, tests diagnose that condition instead of reporting false passes.

## 13. How to investigate when advice does not appear

A short sequence isolates the root cause:

1. **Check the join point:** is the real event call or execution? Do names, signatures, annotations, modifiers, and dynamic predicates match?
2. **Check receiver and call path:** proxy or target? Self-invocation? Which object does the callback hold?
3. **Check wiring:** was the proxy constructed at the right place? Do jobs/message consumers pass through it?
4. **Check weaving:** is the class containing the call site or execution body inside the woven build/loader?
5. **Check the artifact:** which classfiles is the JVM running—right output directory, classpath, classloader, version?
6. **Check advice semantics:** was advice filtered out by a dynamic condition, short-circuited by outer advice, or throwing before the recorder ran?
7. **Check test instrumentation:** was the recorder reset, sampled, buffered async, or losing events to a race?

If pointcut metadata looks right yet nothing runs at runtime, suspect **interception/wiring/weaving**. If advice runs yet the business method behaves unexpectedly, suspect **contract/order**. If business runs while mandatory policy stays silent, treat it as a **bypass path**.

## 14. Notes on method kinds and annotations

JDK dynamic proxies operate on declared **interface methods**. They do not directly intercept constructors, private methods, static methods, or implementation-only methods merely because they exist on the target.

Bytecode weaving can support additional join point kinds, though you must verify capabilities and includes/excludes of your specific tool. `final`, generic bridge methods, overloads, and default methods also affect how matchers resolve signatures or metadata.

Annotations on interface methods do not necessarily appear via reflection on implementation methods identically, and vice versa. Tests must check **the actual Method seen by the handler/weaver**, rather than assuming annotations are "inherited" by guesswork.

A `toString()` method invoked by an interceptor or logger may expose sensitive data; never accidentally instrument all Object methods without an explicit policy.

## 15. Testing strategies that preserve reliability

For fast, trustworthy tests:

- Use **fake advice recorders** or counters instead of real network logs. Reinitialize recorders between tests.
- Under concurrency, coordinate with `CountDownLatch`, `Future`, or barriers; never rely purely on `Thread.sleep()`.
- Read counters only after relevant tasks finish, or take synchronized snapshots when needed.
- Keep business unit tests separate from **integration tests traversing the real AOP mechanism**.
- Keep separate classfile output directories for woven and plain builds, tracking compiler/weaver/runtime versions.
- Write tests for both **non-matching** and **matching** cases.
- For mandatory security/audit aspects, assert coverage over an operation inventory rather than smoke-testing one method.
- Run regressions after changing pointcuts, package names, signatures, instantiation paths, advice ordering, or async hops.
- Measure probe/instrumentation overhead on hot paths when necessary; heavy recorders can skew p95/p99 latencies and race conditions.

Never use log counts from sampled observability pipelines to assert exact advice invocation counts. For logic testing, deterministic controllable recorders are far more reliable.

## 16. Checklist before finalizing an AOP test suite

- [ ] Mechanism identified: proxy or weaving, compile-time/post-compile/load-time.
- [ ] Join point kind identified: call site or execution body.
- [ ] Tests cover calls through proxy, self-invocation, and direct target.
- [ ] Tests cover unwrapped objects or instances newly constructed with `new`.
- [ ] Tests compare woven vs plain artifacts without mixing output directories.
- [ ] Mandatory advice operations inventoried to detect missing coverage.
- [ ] Non-intercepted join points also tested.
- [ ] Both advice invocation counts and real original method execution counts asserted.
- [ ] Return values, exceptions, side effects, advice ordering, and short-circuiting checked.
- [ ] Callbacks, thread pools, and async completion/cancellation tested where applicable.
- [ ] Reflection checked with accurate proxy vs target receivers.
- [ ] Classloaders, build caches, includes/excludes, overloads, and metadata verified.
- [ ] Optional telemetry loss distinguished from missing mandatory enforcement.
- [ ] Regressions run across refactors and toolchain/wiring updates.
- [ ] Supported bypass paths and compensating safeguards documented.

## 17. Conclusion

**The call path determines whether advice runs.** With JDK dynamic proxies, internal target calls, direct target calls, and unwrapped instances bypass the invocation handler. With bytecode weaving, internal calls can still trigger `execution` advice if the method body is woven; `call` advice depends on woven call sites. Therefore, testing must separate **pointcut match**, **advice-attachment mechanism**, and **runtime behavior**, comparing woven/plain and proxy/direct builds while verifying real invocation counts and side effects. For mandatory audit, authorization, or transactions, **missing advice must be flagged as a coverage failure**, never dismissed as harmless simply because the business method returned the expected value.
