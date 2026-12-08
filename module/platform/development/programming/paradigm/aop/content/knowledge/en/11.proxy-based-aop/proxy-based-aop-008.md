# Differences in Interception Scope Between Proxies and Code Transformation

## 1. The Problem: Advice Is Declared Yet Does Not Run Everywhere

In **Aspect-Oriented Programming (AOP)**, a **pointcut** selects the *join points* where the system can intervene; **advice** is the behavior executed at the selected points. However, between “the pointcut matches a method” and “that execution actually runs advice” stands an essential condition: **the AOP mechanism must be able to see and intercept that execution path**.

Two common implementation families have different scopes:

- **Proxy/interceptor:** the caller invokes an **intermediary object**. Only calls going through that intermediary, belonging to the methods it supports, are handled.
- **Code transformation (code/bytecode weaving/instrumentation):** a tool injects logic into selected points in source or bytecode. Once a method execution has actually been transformed, calls into that method can trigger advice **even if the caller does not go through an external proxy**.

Therefore, the same intent “audit every execution of `process()`” can produce different results:

~~~text
Boundary proxy:
  caller -> proxy.process() -> target.process() -> audit runs
  caller -> target.process()                 -> proxy audit DOES NOT run
  target -> this.process()                   -> proxy audit DOES NOT run

Assuming execution process is properly woven:
  caller -> process()                        -> execution advice runs
  target -> this.process()                   -> execution advice runs
~~~

The “woven” lines hold **only if that join-point kind is supported by the engine and the class/method actually lies within transformation scope**. You must not infer that every weaving tool sees every Java operation.

**Goal of this lesson:** identify coverage by call path, distinguish `call` and `execution`, understand self-invocation, `private`/`final`/`static` methods, constructors/fields, classloader/agent limits, and design tests so **“declaring a pointcut”** is never confused with **“actually being instrumented.”**

## 2. Clearly Distinguishing Proxies, Weaving, and Instrumentation

| Component | Responsibility | Condition for Interception |
| --- | --- | --- |
| **JDK interface proxy** | Implements an interface, routing each call on the proxy through `InvocationHandler` | Caller uses proxy; method belongs to an interface exposed by proxy |
| **Subclass proxy** | Uses a subclass overriding overridable methods | Call enters subclass instance and uses eligible dispatch |
| **Compile-time weaving** | Combines advice during compilation | Source/classes and join points are woven into the built artifact |
| **Post-compile/binary weaving** | Modifies already-compiled classes/JARs | Right artifact and bytecode are processed by the weaver |
| **Load-time weaving** | Transforms classes when JVM loads/defines them | Transformer/weaver is present in time and class is selected |
| **Runtime retransformation** | Re-transforms already-defined classes if JVM/agent supports it | Must satisfy JVM capabilities and class-modification limits |
| **Interceptor chain** | Set of handlers wrapping a call crossing a boundary | Call path passes through the configured interceptor chain |

**A proxy can implement AOP behavior without modifying the target's bytecode.** Hence “proxy-based AOP” should not loosely be called “bytecode-woven into the class.” Conversely, a class with transformed bytecode can still be called directly with method-execution advice running properly, without requiring a proxy as a mandatory entry point.

**Binding time** and **pointcut scope** are two independent axes: weaving at build time does not automatically allow intercepting every join point; using runtime proxies does not automatically restrict advice to `before` only — a proxy can wrap results and exceptions of calls it sees.

## 3. Core Unit: Call Through Proxy or Actual Method Execution?

Suppose:

~~~java
interface Service {
    void save();
}

class ServiceCore implements Service {
    public void save() { /* business logic */ }
}
~~~

This is merely an illustrative declaration snippet, not a standalone Java program.

If `Service proxy = makeProxy(new ServiceCore())`, then:

- `proxy.save()` goes through the proxy layer and can trigger the handler.
- `new ServiceCore().save()` goes directly to another target; the proxy never sees it.
- `core.save()` using a reference holding the inner target directly also skips the handler.
- If `ServiceCore` calls `this.save()` from another method, the internal call path usually does not go through the outer proxy.

Conversely, if an **execution join point of `ServiceCore.save()` has been woven into bytecode**, then every time the JVM enters the `save()` body, the injected code can trigger—even when the caller uses a direct reference or calls `this.save()`.

**Do not equate:** “a proxy intercepts calls to an interface method” with “an AOP language selects every `method call join point`.” JDK `InvocationHandler` sits at **the boundary of calls passing through the proxy**, whereas a bytecode weaver can express `call` at individual call sites or `execution` in the callee's body, depending on the tool's model.

## 4. Coverage Comparison Table

| Situation | Typical Interface Proxy | Typical Subclass Proxy | Bytecode Weaving When Supporting That Point |
| --- | --- | --- | --- |
| Call public method via proxy | Can intercept | Can intercept if method override is valid | Possible, if callee/call site is woven |
| Call target directly bypassing proxy | Does not go through proxy handler | Does not go through subclass proxy instance | Possible at woven execution |
| `this.otherMethod()` inside target | Usually bypasses outer proxy | Can differ by subclass design and dispatch; do not overgeneralize | Possible at woven execution/call |
| Private method | Not a public interface method for JDK proxy to intercept directly | Cannot override private method | Possible if pointcut/weaver supports |
| Final instance method | **Can intercept** calls via interface proxy | Cannot override final method | Can instrument body/call site if engine supports |
| Static method | No instance dispatch via interface proxy | Cannot override static method | Possible with engine supporting static execution/call |
| Constructor execution | Not a method call through an existing proxy | Not equivalent to a method override | Possible with engine supporting constructor join points |
| Direct field get/set | Does not automatically intercept field access | Does not automatically intercept field opcodes | Possible when field join points are supported |
| A `throw` or `catch` statement inside method body | Handler can observe exceptions escaping the method, not every inner `catch` | Similar at override boundary | Depends on engine having matching join-point kinds |
| Method returning `CompletableFuture` | Can observe the Future object returned through proxy | Possible on overridden methods | Can observe method return; does not automatically capture task completion |
| Code in JDK/native or external libraries | Only API/paths exposed by proxy | Depends on subclassing/access | Depends on transformation rights, scope, and JVM/tool limits |

The table shows **possibilities**, not a promise that every AOP engine provides all of them. With bytecode weaving, verify **join-point model, class scope, classloaders, modules, tool permissions, and transformation timing**. With proxies, know whether the caller actually uses the proxy.

### 4.1. Is “Proxies Cannot Intercept Final Methods” Always True?

No. A **subclass proxy** needs to override the target method, so `final` blocks overriding. Yet a **JDK interface proxy** sits in front of interface calls: the handler can still run and then invoke an implementation whose method is `final`. Both techniques are called proxies, yet their restrictions differ.

### 4.2. Is “Private Methods Cannot Have Advice” Always True?

No. JDK interface proxies do not directly intercept private methods because they are not part of the public interface exposed by the proxy. However, a **weaver supporting bytecode execution join points** can inject logic into private methods. Whether injection actually happens also depends on the class and tool.

### 4.3. Do Constructors Have Return Values?

A constructor is a distinct kind of point tied to object initialization lifecycle, not simply an instance method returning an object through an interface proxy. A weaving model may define constructor call/execution or initialization; **do not infer** from a proxy intercepting `run()` that it also intercepts every `new Target()`.

## 5. Self-Invocation: The Most Common Cause of “Disappearing Advice”

Illustrative example:

~~~java
class InvoiceService {
    void submit() {
        validate();
        persist();
    }

    void validate() { /* logic */ }
    void persist() { /* logic */ }
}
~~~

This is non-standalone illustrative code. If the caller calls `proxy.submit()`, the outer proxy can intercept `submit`. Yet `submit()` invokes `validate()` and `persist()` on **the target's `this`**. In an external-wrapper model, those two calls do not cross the proxy, so interceptors attached only to proxy-invoked methods may not run.

Conversely, if the bytecode of `validate()` and `persist()` was genuinely woven at **execution join points**, internal calls can still traverse the injected code.

### Solutions With Proxies

- Place policy at a **public API boundary** that actually goes through the proxy, if policy permits.
- Reorganize operations needing interception into another service/object contract and invoke through a **managed proxy**, not a raw target reference.
- Avoid opaque self-reference/proxy injection just to “force” advice to run; it easily introduces circular dependencies and testing pain.
- If a mandatory security or consistency policy must never be bypassed, enforce that invariant directly within the domain boundary or use an interception mechanism with verified coverage.

What not to do is assume **all internal calls are always bypassed in every proxy technique**: subclass dispatch and specialized proxy mechanisms can behave differently. Describe the **exact wrapper, target instance, and dispatch path** being used.

## 6. How Do Method Call and Method Execution Differ?

In AOP models distinguishing these two join-point kinds:

- **Call join point:** a point **calling** a method, tied to the caller's call site.
- **Execution join point:** an **execution of the body** of a method, tied to the callee.

A method `Service.process()` can be invoked from two different callers:

~~~text
ControllerA ---- call site A ----+
                                  |
                                  v
                         execute Service.process()
                                  `
                                  |
ControllerB ---- call site B ----+
~~~

If a pointcut selects **call sites**, weaving may need to apply to the respective caller code; if it selects **execution**, it must sit at the actual implementation body.

Consequences:

1. You may control callee code yet not every caller. Execution weaving at the callee can give better coverage when supported by the engine.
2. You may only want to intercept calls from a subset of callers; a call join-point model can express caller context differently than wrapping every execution.
3. If one path contains both a call join point and an execution join point, two distinct advice blocks can **legitimately** run together. Do not assume double weaving solely because two events appear.
4. Interface declarations, implementations, and overloads can make symbol/method matchers differ; verify exact signatures rather than names alone.

**The JDK dynamic proxy in the next example is not an implementation of a full call/execution pointcut language.** It only intercepts calls to the proxy object via its interface, so do not use it to extrapolate every feature of bytecode-based AOP.

## 7. Runnable Java 17 Example: Seeing Proxy Boundaries

The program uses Java Reflection and `java.lang.reflect.Proxy`:

- Interface `Service` has `work()` and `internally()`.
- `Target.work()` is declared **`final`** yet can still be observed by the JDK proxy when callers invoke through the interface proxy.
- `Target.internally()` uses `this.work()`, skipping the proxy handler on **the internal `work` call**.
- `Target.helper()` is `private` and `Target.utility()` is `static`, with no corresponding methods exposed on the interface proxy.
- The constructor prints `BODY constructor`; it happens before the proxy is created.
- Direct call `target.work()` does not go through the proxy.
- The branch where the target throws an exception unwraps `InvocationTargetException` so the caller sees the exact original error.

**Simulation boundary:** the `BODY ...` lines are **hand-written `println` statements in target code** indicating where execution occurs. They are **not the output of bytecode weaving**. If an actual bytecode weaver inserts advice at supported bodies/call sites, it can perform similar observations at the woven points.

Create `AopCoverageDemo.java`:

~~~java
import java.lang.reflect.*;

public class AopCoverageDemo {
    interface Service { String work(String s); String internally(String s); }

    static final class Target implements Service {
        Target() {
            System.out.println("BODY constructor");
        }

        public final String work(String s) {
            System.out.println("BODY work");
            if (s.equals("bad")) {
                throw new IllegalArgumentException("invalid code");
            }
            return helper(s);
        }

        private String helper(String s) {
            System.out.println("BODY private");
            return "ok:" + s;
        }

        public String internally(String s) {
            System.out.println("BODY internally");
            return this.work(s);
        }

        static void utility() {
            System.out.println("BODY static");
        }
    }

    static Object dispatch(Service target, Method m, Object[] args)
            throws Throwable {
        try {
            return m.invoke(target, args);
        } catch (InvocationTargetException ex) {
            throw ex.getCause();
        }
    }

    static Service wrap(Service target) {
        return (Service) Proxy.newProxyInstance(
                Service.class.getClassLoader(),
                new Class<?>[]{Service.class},
                (p, m, args) -> {
                    if (!m.getName().equals("work")) {
                        return dispatch(target, m, args);
                    }

                    System.out.println("PROXY before");
                    try {
                        Object result = dispatch(target, m, args);
                        System.out.println("PROXY after");
                        return result;
                    } catch (Throwable error) {
                        System.out.println("PROXY throwing "
                                + error.getClass().getSimpleName());
                        throw error;
                    }
                });
    }

    public static void main(String[] args) {
        Target target = new Target();
        Service proxy = wrap(target);

        System.out.println("CALLER " + proxy.work("A"));
        System.out.println("CALLER " + proxy.internally("B"));
        System.out.println("CALLER " + target.work("C"));
        Target.utility();

        try {
            proxy.work("bad");
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER " + error.getMessage());
        }
    }
}
~~~

Compile targeting Java 17 and run on JDK 17 or newer:

~~~bash
javac --release 17 -encoding UTF-8 AopCoverageDemo.java
java AopCoverageDemo
~~~

Output verified with the Java compiler using `--release 17` and executed:

~~~text
BODY constructor
PROXY before
BODY work
BODY private
PROXY after
CALLER ok:A
BODY internally
BODY work
BODY private
CALLER ok:B
BODY work
BODY private
CALLER ok:C
BODY static
PROXY before
BODY work
PROXY throwing IllegalArgumentException
CALLER invalid code
~~~

### 7.1. Call `proxy.work("A")`

The call enters `InvocationHandler`. The handler prints `PROXY before`, forwards to `Target.work`, the target prints `BODY work` and `BODY private`, the handler prints `PROXY after`, and finally the caller receives `ok:A`.

Even though `work`'s implementation is **`final`**, the JDK interface proxy still intercepts because the proxy receives **the call through the interface**, rather than subclass-overriding `Target`'s `final` method.

### 7.2. Call `proxy.internally("B")`

The handler does receive the `internally` call, yet the example's filter only logs `PROXY` for the name `work`. After forwarding to `Target.internally`, the target invokes `this.work("B")` **directly on the target itself**. Thus `BODY internally`, `BODY work`, and `BODY private` appear, without `PROXY before/after` for `work`.

This is **self-invocation bypass** at the outer proxy. If `Target.work` had been woven at execution, body instrumentation could run for this call (depending on the tool's model).

### 7.3. Call `target.work("C")`

The caller holds the real `target` reference. Even though `proxy` exists, **creating a proxy does not alter the target**. `target.work("C")` goes straight into `Target.work`, producing `BODY` lines with no `PROXY` lines.

### 7.4. `Target.utility()` and Constructor

`Target`'s constructor runs when `new Target()` is called, before `wrap(target)` returns the proxy. Static method `utility()` is called via the class, not the interface proxy; the program prints only the hand-written `BODY static` marker.

A weaver supporting constructor/static join points **could** add behavior at those points. Yet this example does not prove every weaver can do so, nor can an interface method handler substitute for constructor/field join-point support.

### 7.5. `proxy.work("bad")` and Exceptions

The handler prints `PROXY before`, the target prints `BODY work` and throws `IllegalArgumentException`. Reflection wraps the exception in `InvocationTargetException`; `dispatch` unwraps `getCause()` and rethrows. The handler prints `PROXY throwing IllegalArgumentException`, and the caller catches the original business exception.

Observation happens only when **the call goes through the proxy**. Normal after-returning advice should not run on this branch; an around wrapper can observe the exceptional exit. Never alter the original error merely because Reflection wrapped the target.

## 8. What Can Real Weaving Do Beyond Proxies?

A bytecode weaver can transform the **class defining a method** or **call sites** per the join-point model:

~~~text
Source / class bytes
       |
       v
Weaver matches selected join points
       |
       v
Woven class bytes:
  before original operation -> advice logic
  original operation
  on normal/exceptional exit -> advice logic
       |
       v
JVM executes woven code
~~~

This is a **conceptual diagram**, not a mandatory bytecode sequence. An engine may use helper methods, jumps, injected dispatch, synthetic members, or other techniques to implement advice.

If `Target.work()` is woven at its execution join point, every entry into the **woven** class's body can trigger advice: via proxy, via direct call, or via `this.work()`. Coverage therefore does not depend solely on a proxy object.

Yet that capability is bounded by:

1. **Does the engine define that join-point kind?** An engine supporting only method execution does not automatically provide field access or constructor calls.
2. **Is the class within weaving scope?** External libraries, dynamically generated classes, or separate modules may go unprocessed.
3. **Can the tool produce valid bytecode?** Bytecode verifier, classfile version, stack maps, and JVM constraints all matter.
4. **Does weaving run at the right time?** With load-time weaving, classes loaded before the transformer may miss transformation.
5. **Are there module/classloader constraints?** Classes from another loader may escape agent policies.
6. **Are there native method or runtime-internal limits?** You cannot transform the body of a method lacking Java bytecode.
7. **Are multiple instrumentation layers stacked?** Weaving plus proxies can emit duplicate events without clear policy ownership.

Replace “weaving is stronger than proxies” with a precise statement: **weaving can see join-point kinds/call paths that external proxies miss, if the tool and environment genuinely support them**. The trade-off is build/deployment/compatibility cost and different testing needs.

## 9. Using Modifiers to Identify *Where* Interception Happens

A `final` method forbids **subclass overriding**, yet an interface proxy can still intercept calls **before** forwarding to the final implementation; bytecode weaving can handle the corresponding execution/call if supported by the engine.

`private` methods cannot be subclass-overridden and are not part of a JDK interface proxy's API, yet an execution hook woven inside a private method can still run. `static` methods do not use virtual instance dispatch to pass through a proxy, though call-site or execution weaving may offer separate capabilities.

This is not a tool ranking. When advice is missing, trace **modifier → join-point kind → proxy boundary or woven class bytes → actual call path**; knowing a single modifier alone never proves whether advice will run.

## 10. Constructors, Fields, Exception Handlers: Very Different From Method Wrappers

Example:

~~~java
class Counter {
    int value;

    Counter() { value = 0; }

    void increment() { value++; }
}
~~~

This is illustrative code without `main`. Three distinct kinds of operations appear:

- `new Counter()` and constructor initialization.
- `Counter.increment()` is method execution.
- `value++` involves field read/write at bytecode level, absent special optimization/transformation.

A JDK interface proxy for a `CounterService` can observe `increment()` **if callers use the proxy**, yet does not automatically see individual opcodes reading/writing `value`. A weaver supporting field get/set join points can reach deeper if the class/call sites are in scope.

Similarly, a proxy handler can observe an exception **thrown out of the wrapped call**, yet does not know every `throw` or `catch` occurring deep inside the target body. An exception thrown and caught **inside the target** can appear as a normal return from the proxy's viewpoint. A weaving model with exception-handler points can provide different visibility, if supported.

Do not use method interception to claim policy enforcement on **every field mutation**. If that is a mandatory business requirement, build a trusted enforcement point or verify full instrumentation capability.

## 11. Proxy Identity, Object Graphs, and Real Scope

Not only method modifiers affect coverage, but also **which reference is handed to callers**:

~~~text
Factory creates:
  Target raw = new Target()
  Service proxy = wrap(raw)

Caller A holds proxy -> intercepted
Caller B holds raw   -> not intercepted by that proxy
~~~

Situations to verify:

- **Dependency wiring:** do classes requiring advice receive the proxy or the target?
- **Object creation outside the factory:** does other code call `new Target()` and retain raw references?
- **Callbacks and lambdas:** does a callback capture target `this` or the proxy?
- **Serialization/deserialization:** does a restored object still carry the wrapper?
- **`equals`/`hashCode`/`toString`:** does the proxy have an explicit forwarding contract?
- **Dynamic dispatch:** is casting to a concrete implementation valid with an interface proxy? Usually **no**, because the proxy only implements interfaces.
- **Subclass proxies:** are there constructor / final-class / final-method restrictions?
- **Multiple proxies:** is the same policy accidentally wrapped twice, running advice twice?

For **purely observational advice**, a good criterion is that return values, exception types, and target execution counts remain unchanged aside from recorded events. By contrast, a proxy for authorization/retry/caching can intentionally alter control flow; declare this explicitly for testing.

## 12. Weaving and Class-Loading Timing

**Compile-time or binary weaving** processes classes before runtime, allowing inspection of the final artifact in the pipeline. **Load-time weaving** transforms classes as the JVM defines them and requires the agent/weaver/config to be active in time.

With LTW:

~~~text
raw class bytes
       |
ClassLoader begins defining class
       |
Transformer / Weaver chooses class + join points
       |
transformed bytes (if applicable)
       |
JVM defines class
       |
future method executions may carry advice
~~~

Common pitfalls:

- Agent starts too late: classes were already defined before the transformer appeared.
- Wrong classloader: same binary name, yet runtime object belongs to another loader.
- Syntactically valid pointcut, yet class falls outside include/exclude policy.
- Bytecode version, module access, or JVM verifier rejects the transformation.
- Only certain methods were transformed, while tests assume the entire class was instrumented.
- Another transformer injects equivalent logic, causing double instrumentation.

**Retransformation/redefinition** is a specific capability of JVM instrumentation. Do not infer that calling retransform multiple times always stacks another advice layer, or that detaching an agent immediately reverts loaded classes. Follow engine/JVM contracts and test the actual bytes and behavior.

## 13. Method Call vs. Execution: Another Perspective by Artifact

A `call` point resides at the **call site**; an `execution` point resides at the **callee**. This affects where weaving applies when code spans multiple artifacts:

- If you are only allowed to weave the **callee module**, an execution join point can be easier to control than call sites in unmodifiable caller modules.
- If the goal is only intercepting calls from a specific group of callers, an engine supporting call join points can express caller-scoped policies.
- With proxies, callers do not need bytecode weaving, yet must invoke through **the right proxy reference**.
- Two versions of a library loaded by two classloaders can result in only one callee version being woven.
- Method overloads and bridge/synthetic methods can make pointcuts match differently than a reader looking only at source code expects.

**The right choice is driven by which join points must be covered**, not by picking a method because the word “weaving” sounds broader.

## 14. Generic Bridge and Synthetic Methods

The Java compiler can emit **bridge methods** due to type erasure and covariant returns. A call path may traverse a bridge and then forward to the implementation.

Example:

~~~java
class Parent<T> {
    T value() { return null; }
}

class Child extends Parent<String> {
    @Override
    String value() { return "ok"; }
}
~~~

This is an illustrative snippet, not a standalone program. The compiler may emit a bridge method in `Child` to preserve polymorphism at the bytecode level. If a weaver matches **method executions** on both the bridge and the implementation, one logical API call can trigger advice at two distinct join points, even with no double weaving.

Reflection can check `Method.isBridge()` and `Method.isSynthetic()` where appropriate. Yet do not blindly exclude all synthetic methods: understand how the engine maps source pointcuts to bytecode and which paths callers actually traverse.

A proxy handler receives the `Method` representing the interface call; this metadata does not necessarily match the underlying implementation method in all override/bridge scenarios. Test contracts rather than matching names alone.

## 15. Exceptions, Return Values, and Advice Kinds

A proxy can attach `before`, `after returning`, `after throwing`, or `around` behavior **at the call boundary it sees**. Bytecode weaving can likewise support those advice kinds across a larger set of join points.

Yet coverage must not be judged solely by seeing a `before` log:

- **Normal return:** a target returning `null`, `false`, or `Result.failure(...)` is still a normal completion; after-returning can run if the pointcut matches.
- **Exceptional exit:** when the target throws an exception out of the boundary, throwing/around advice can observe it.
- **Target catches errors internally:** the proxy boundary may see only a normal return, with no visibility into the internal exception.
- **Advice itself throws:** the caller may see the advice's error instead of the target's; clear fail-open/fail-closed policies are needed.
- **Around retry:** calling `proceed` multiple times executes the target multiple times; separate advice entry counts from business invocation counts.
- **Async return:** a method returning `CompletableFuture` normally does not prove the inner task finished; both proxies and method-execution weaving may only see the handle.

To observe completion of async work, hook into the task/Future lifecycle or another appropriate point, rather than assuming method after-returning sees the final outcome.

## 16. Security: Coverage Is Not a Secondary Feature

Suppose advice is responsible for checking access rights. If the policy runs solely through a proxy, any path using a **raw target** can bypass that check. Even if normal caller code uses the proxy, another factory, test, extension, or callback can accidentally retain a raw reference.

Consider:

1. **Trust boundary:** can untrusted callers instantiate or hold the target themselves?
2. **Mandatory policy vs. mere observation:** missing some calls in metrics may be an observability gap; bypassing permission checks can be a security vulnerability.
3. **Internal call paths:** self-invocation can skip proxies; does auditing/enforcement need to see it?
4. **Methods not exposed by the proxy:** can data mutations happen in `private`, `static`, constructors, or field accesses?
5. **Fail-open/fail-closed:** how does the system behave when the engine or policy fails to apply?
6. **Version/config drift:** does production genuinely instrument the expected classes and call paths?

Do not make AOP the sole safeguard for critical business invariants if full coverage cannot be proved. Combine checks right inside domain/service boundaries, database constraints, and trusted API authorization mechanisms depending on the problem.

Deeper weaving can increase coverage yet also requires diagnosing **which classes/points failed to weave**; no tool provides an automatic “100% coverage guarantee.”

## 17. Performance and Observability

Performance comparisons depend on more than “proxy vs. bytecode”:

| Cost Component | Proxy | Bytecode Weaving |
| --- | --- | --- |
| Startup | Creating proxies, handlers, metadata | Build-time transform or load-time transform |
| Per invocation | Wrapper dispatch, pointcut checks, Reflection depending on implementation | Injected code, dispatch/helpers, and advice |
| Memory | Proxy instances, handler chains, cached metadata | Transformed class bytes, metadata, helper/instrumentation state |
| JIT | Inlining depends on shape and dispatch depth | JIT can optimize, yet instrumentation code also carries cost |
| I/O | Logging/metrics/network can dominate cost | Same |
| Coverage | Limited to proxy call paths | Limited to classes/join points actually woven |

If pointcuts are overly broad, both approaches can slow down hot paths. Measure overhead on realistic workloads with warm-up, measuring advice execution counts and concurrency. Do not declare one model “always faster” than the other without matching benchmarks.

**Duplicate instrumentation** is a risk when combining proxies and weavers: a single operation can emit two audits/metrics. Unify policy ownership and measure target execution counts independently from advice counts.

## 18. Reliable Coverage Testing Procedure

A test calling `adviceMethod()` directly verifies the advice's logic, yet **does not prove the AOP system actually applies it**. Write integration tests crossing the real boundary.

### 18.1. Test Matrix

| Test Case | Expectation With Illustrative Interface Proxy | What to Verify With Weaving |
| --- | --- | --- |
| `proxy.work("A")` | `work` handler runs once | Same invocation may also run woven advice if class is woven |
| `proxy.internally("B")` | No `work` handler on `this.work()` | Woven `work` execution may run |
| `target.work("C")` | No proxy handler | Woven execution may run |
| `final` method via interface proxy | Handler still sees interface invocation | Bytecode method execution depends on engine |
| Private helper | Proxy does not intercept directly | Private execution weaving if supported |
| Static method | Instance proxy does not intercept directly | Static join-point weaving if supported |
| Constructor | Proxy does not see earlier target construction | Constructor join-point weaving if supported |
| Field access | Proxy does not see directly | Field get/set weaving if supported |
| Target throws exception | Handler sees exceptional exit of selected call | Throwing advice at matching join point may run |
| Internal caught exception | Outer handler may see only normal return | Inner exception points if engine supports |
| Proxy bypassed | No proxy advice | Weaving coverage independent of proxy if callee is woven |
| Two pointcuts match | Depends on wired handler chain | Multiple valid advice blocks may apply; count them |
| Pending Future returned | Sees only returned handle | Method weaving does not prove task completion either |

### 18.2. Essential Assertions

- **Matching:** selected and unselected join points behave properly.
- **Interception:** did the real method actually pass through the proxy or woven bytecode?
- **Behavior preservation:** return values, original exceptions, and business side effects remain unchanged for observational advice.
- **Call count:** advice entries and target execution counts measured **separately**.
- **Ordering:** two advice blocks selecting the same point follow the engine's precedence contract.
- **Class identity:** runtime target class matches the expected loader, version, and instrumented artifact.
- **Lifecycle:** with LTW, classloading/transformation actually runs at the expected time.
- **Negative coverage:** non-proxied calls must not be misrecorded as intercepted; out-of-scope methods must not be assumed protected.

### 18.3. Controlled Experiments

A test harness can compare states:

~~~text
Case A: raw target, no bytecode weaving
Case B: proxy(raw target)
Case C: woven target, direct call
Case D: proxy(woven target)

Count separately:
- business execution count
- proxy handler entry count
- woven advice entry count
- caller result
- exception type
~~~

This is a hypothetical test design, **not four built-in modes** of the Java example. In `Case D`, installing the same policy in both proxy and woven code can produce duplicate events; if their purposes differ, distinguish event semantics.

## 19. Architecture Selection Checklist by Coverage

Before choosing an AOP mechanism, ask:

1. **Which join-point kinds need observation?** Public API calls or also private/static/constructor/field/exception handlers?
2. **Where do call paths go?** Can every caller be forced to use a trusted proxy?
3. **Is there self-invocation?** Do internal methods need advice?
4. **Do you need to intercept classes whose source you don't own?** Do you have rights/capability to transform bytecode?
5. **Do you need call sites or method execution?** Restrict by caller or cover every callee run?
6. **Do modifiers matter?** Are `final`/`private`/`static`/constructors in scope?
7. **Are there multiple classloaders/modules?** Can the same class name be loaded in multiple copies?
8. **When does instrumentation run?** Build time, classload time, or runtime proxy?
9. **Are hot updates required?** Runtime policy flags differ from retransforming loaded classes.
10. **Do advice blocks alter control flow?** Retries/caching/authorization require different contracts and tests than logging.
11. **Are there mandatory security/audit requirements?** Have all bypass paths been eliminated?
12. **How will coverage be proven?** Integration tests + negative tests + production observability.
13. **What if weaving fails?** Fail-open/fail-closed per policy.
14. **Could layers overlap?** Are proxies and woven code applying the same logical event twice?
15. **What operational costs are acceptable?** Build complexity, agent compatibility, debugging, or per-call overhead?

Choose proxies only when **a controlled API boundary** satisfies requirements; choose code transformation when deeper points are needed and scope can be verified. Both models can also be combined, provided there is an instrumentation map and rules preventing duplicate policies.

## 20. Common Misconceptions

1. **“Once a pointcut matches the method name, advice definitely runs.”** False: a proxy path or actually woven class/join point is still required.
2. **“With a proxy, every target method is intercepted.”** False: interfaces/overrides/scope and call paths limit coverage.
3. **“Self-invocation always goes through the proxy.”** False for an outer wrapper as shown.
4. **“Final methods can never be intercepted.”** False: an interface proxy can still receive calls to a `final` implementation.
5. **“Bytecode weaving cannot apply to private methods.”** No general rule; depends on engine/pointcut.
6. **“Proxies automatically see constructors/field accesses.”** No: ordinary method proxies do not intercept those opcodes.
7. **“Weaving definitely instruments every constructor and field.”** False: verify the join-point model and actual scope.
8. **“Method call and execution are the same point.”** False: caller and callee locations differ.
9. **“Just adding `-javaagent` weaves every class.”** False: timing, filters, classloaders, and capabilities all matter.
10. **“Removing an agent automatically strips advice from loaded classes.”** Not by default; depends on redefinition/restart.
11. **“A proxy transforms target bytecode on every call.”** Not required for proxies; JDK `Proxy` can simply be a wrapper.
12. **“Seeing two logs proves double weaving.”** No: could be two join points, two proxies, retries, or sink redelivery.
13. **“Every internal exception is seen by a proxy's after-throwing.”** False if the target caught it before escaping.
14. **“Returning a Future means the task finished.”** False: completion must be observed separately.
15. **“A unit test of advice proves coverage.”** No: test real interception paths.
16. **“Weaving is always faster than proxies.”** No blanket conclusion without benchmarks.
17. **“Security can rest entirely on an easily bypassed proxy.”** Dangerous if callers can hold raw targets.
18. **“Method name alone uniquely identifies a join point.”** No: overloads, bridge/synthetic methods, declaring types, and kinds all matter.

## 21. Self-Check Questions

**Question 1.** A JDK proxy wraps `Service`; the caller calls `target.work()` directly. Does the handler run?  
**Answer:** Not through that proxy's handler. The caller bypassed the intermediary object.

**Question 2.** `Target.work()` is declared `final`, yet implements a `Service` method. Can an interface proxy observe `proxy.work()` calls?  
**Answer:** Yes. It receives the interface invocation before calling the target; no subclass override of the final method is needed.

**Question 3.** `proxy.internally()` forwards to the target, and the target calls `this.work()`. Why is there no proxy event for `work`?  
**Answer:** It is a self-invocation on the target, not passing through the proxy reference on the internal call.

**Question 4.** A class is woven at `execution(work)`. Can `this.work()` trigger advice?  
**Answer:** Yes, if `work`'s execution bytecode was properly transformed and the engine supports that point.

**Question 5.** Does bytecode weaving always see constructors, private methods, and field writes?  
**Answer:** No. Check the join-point model, class scope, transformer, and JVM/tool constraints.

**Question 6.** Why does a proxy miss an exception already caught by the target itself?  
**Answer:** Because the external call can complete normally; the exception does not escape the boundary observed by the handler.

**Question 7.** When both `call` and `execution` advice run, is that definitely duplicate weaving?  
**Answer:** No. They are two distinct join-point kinds; both can be legitimately matched.

**Question 8.** If a Java agent attaches after the target class is already loaded, will ordinary LTW definitely apply?  
**Answer:** No; dedicated retransformation capability may be required, still subject to JVM/tool limits.

**Question 9.** Two audit layers both fire when a proxy wraps an already-woven target. What should you do?  
**Answer:** Clarify policy ownership, layers, and event units; eliminate unintended duplication while preserving advice with distinct purposes.

**Question 10.** What proves safety for a critical policy: testing the advice function or integration-testing call paths?  
**Answer:** Integration tests through the real instrumentation paths, including bypass/non-matching paths and critical join-point kinds; advice unit tests are necessary yet insufficient.

## 22. Summary

**The fundamental difference between proxy-based AOP and code transformation is where interception sits.** A proxy sees **calls passing through an intermediary object**; weaving/instrumentation can place logic at **call sites, method executions, or deeper join points** if supported by the tool and the class is actually transformed. Consequently, self-invocation, direct target calls, `private`, `final`, `static`, constructors, and field accesses can have different coverage.

No model automatically guarantees “covering every operation.” To choose rightly, identify required join points, real call paths, modifiers, classloaders/lifecycles, error policies, and security requirements. **Integration testing across both matched and bypassed paths** is the most vital evidence; also evaluate performance, double instrumentation, and runtime compatibility so advice operates as intended without altering results, exceptions, or business execution counts beyond contract.
