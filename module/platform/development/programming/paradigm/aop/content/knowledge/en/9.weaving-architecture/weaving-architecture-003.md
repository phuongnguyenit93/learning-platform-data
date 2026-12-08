# Distinguishing Static Weaving from Dynamic Runtime Interception

## 1. Goal: Understanding When AOP Behavior Is Attached to a Program

In **Aspect-Oriented Programming (AOP)**, cross-cutting concerns such as auditing, metrics, tracing, and access control can be separated into **aspects**. An aspect typically pairs a **pointcut** (selecting join points) with **advice** (behavior running at selected points). However, writing pointcuts/advice alone is not enough: a **composition mechanism** is required so actual calls pass through the additional behavior.

**Weaving** is the process of combining aspect definitions with a target program to produce a system with the desired behavior. Some technologies do this while compiling source, some transform compiled bytecode, some weave when classes are loaded; there is also **dynamic interception through proxies/interceptors while the program runs** without directly weaving into target bytecode.

Core question:

> **Is the cross-cutting behavior inserted into the code/program before execution, transformed when the class is loaded, or routed through an intermediary layer at runtime?**

From this follow many very practical differences: which join points are visible, impact on private/self-invocation, per-call cost, when configuration errors are detected, update scope, toggleability, testing, and operations.

Two points deserve special attention:

1. **"Static weaving" does not mean advice only runs at compile time.** Only **the composition** occurs before runtime; advice still runs when matching join points occur in the running program.
2. **"Dynamic runtime interception" is not automatically synonymous with load-time weaving.** Class transformation at load time and calls routed through a runtime proxy are distinct mechanisms, even though both occur later than the build phase.

## 2. Foundational Concepts

| Term | Meaning |
| --- | --- |
| **Join point** | An execution location/event recognized by the AOP model, such as method call or method execution |
| **Pointcut** | A rule selecting a set of join points |
| **Advice** | Behavior executed before/after/around selected points |
| **Aspect** | Unit organizing pointcuts, advice, and related policies |
| **Target** | Program, class, or object whose behavior is intercepted |
| **Weaver** | Component combining aspects into the program, potentially by modifying source/bytecode |
| **Woven artifact** | Code or class artifact produced by weaving |
| **Proxy / interceptor** | Intermediary layer receiving calls and deciding whether to forward/run extra behavior |
| **Instrumentation** | Mechanism for observing or transforming code at the JVM/bytecode level, usually with specific scope and permissions |

A frequent confusion is mixing up **weaver** and **advice**. The weaver is responsible for *placing behavior at the right points*; advice is simply *the behavior to run*. A `before` advice can still be triggered at runtime even if it was woven at build time.

A pointcut describing methods `public int price(int)` may make semantic sense, yet a proxy that only catches calls passing through it cannot see direct calls to the target. Conversely, a bytecode-level weaver can see deeper points **if** the join point model and woven code scope support them.

## 3. Which Phases Does "Static Weaving" Include?

### 3.1. Compile-Time Weaving: Combining During Compilation

**Compile-time weaving (CTW)**: aspect definitions are combined with the program during build/compilation. The compiler or weaving pipeline produces artifacts with AOP behavior already integrated.

Diagram:

~~~text
Business source + aspect definitions
                |
                v
      Build / Compiler / Weaver
                |
                v
  Woven artifact (class / executable)
                |
                v
         Run on runtime
                |
                v
     Join point -> advice runs
~~~

Conceptual example: a user calls `price(2)` on a class that has been compiled and woven. When the method executes, the inserted/composed advice code runs in the order defined by the tool. Advice execution **still occurs at runtime**, without needing to figure out how to attach the aspect to the target on every single call.

**Possible advantages:**

- Detects certain point-matching, syntax, or compatibility problems at build time instead of discovering them in production.
- Produces an artifact with clear instrumentation scope, easy to test and release as a unit.
- With true class/bytecode weaving, can observe join points independent of proxy boundaries, depending on tool capability.
- Does not require routing **every** call through an extra proxy object just for interception.

**Trade-offs:**

- Changing weaving definitions usually requires rebuilding and re-releasing affected artifacts.
- Requires controlling build step order, bytecode kinds, library compatibility, and reproducible builds.
- Debugging sometimes reveals transformed code differing from original source; suitable symbol/source mapping is needed.
- A woven artifact does not guarantee intercepting every class: only classes and join points actually included in the weaving scope.

### 3.2. Post-Compile / Binary Weaving: Weaving onto Compiled Output

Also belongs to **pre-runtime** preparation, though it does not necessarily occur inside the source compilation step itself:

~~~text
Source -> javac -> .class / JAR files
                           |
Aspect definitions --------+
                           |
                           v
                Binary / post-compile weaver
                           |
                           v
                 Woven class / JAR
                           |
                           v
                          Run
~~~

The goal is applying transformations to existing bytecode, which is useful when part of the code is generated by another tool or when a build pipeline separates compilation and weaving. However, whether weaving third-party libraries succeeds or is permitted depends on technology, scope, licenses, modules, and bytecode compatibility.

**Compile-time weaving and binary weaving are both early-artifact preparation approaches**, yet pipelines, inputs, debuggability, and manipulation scope can differ. Do not equate "static weaving" with "only one special compiler."

## 4. Load-Time Weaving: Weaving When Classes Are Loaded

**Load-time weaving (LTW)** usually refers to applying transformations while a class is being loaded/defined by the JVM. On the **weaving timing** axis, it sits between build time and subsequent invocations.

~~~text
Unwoven artifact
        |
        v
Classloader / class definition process
        |
        +--> ClassFileTransformer / weaver (if configured)
        |
        v
Class defined with woven bytecode
        |
        v
Methods of the class execute
~~~

LTW **is not necessarily a proxy**:

- Class bytecode can be transformed **before the JVM defines that class**.
- Once the class is defined, calls to its methods can execute behavior inserted into bytecode without passing through an application-created wrapper object.
- A runtime proxy typically **does not modify the target's bytecode**; it merely receives calls through a wrapper reference and forwards to the target.
- Classes already defined before the transformer is set up may not be processed by standard LTW; intercepting them may require separate **retransformation/redefinition** capabilities of the instrumentation mechanism, with specific limitations.

Therefore, do not label every "dynamic" AOP engine as LTW, nor label every runtime interceptor as a bytecode weaving tool.

**When checking LTW**, verify classloaders, class-loading order, class filter conditions, JDK modules, JVM/bytecode compatibility, module-opening capabilities, and whether the agent/weaver initializes early enough. A valid pointcut configuration where the transformer arrives after a class is loaded may fail to produce the desired join points.

## 5. Dynamic Interception via Runtime Proxies/Interceptors

A very common model is **routing calls through a proxy**. The caller holds a reference to an intermediary object. The proxy decides to execute before/after/around behavior and forwards the call to the target.

~~~text
Caller
  |
  v
Proxy / Interceptor
  |
  +--> pointcut/condition match?
  |      |
  |      +-- yes: before/around advice
  |      +-- no:  forward directly
  |
  v
Target method
  |
  v
Proxy receives result or error
  |
  +--> after advice / handle per contract
  |
  v
Caller
~~~

**Key point:** interception is a **property of the call path**. If the caller holds the real target and calls `target.price()` directly instead of `proxy.price()`, the proxy does not see that event. Likewise, in a simple proxy model, `this.otherMethod()` from inside the target does not go through the proxy reference either.

Specific capabilities depend on the proxy technique:

- **Interface-based proxy:** can intercept methods accessed through the proxy interface; requires compatible target/contract.
- **Subclass-based proxy:** can override eligible methods, but is constrained by `final`, `private`, and Java access/override rules.
- **Interceptor chain:** can wrap multiple advices around a call and control ordering, yet cannot automatically create join points at every constructor, field access, or catch handler.

### 5.1. "Dynamic" Can Mean Policy Changes, Not Re-Weaving

A proxy may be created once at application startup, while conditions inside it are toggled via runtime configuration. For instance, an `enabled` variable decides whether calls to `price()` go through audit code.

That demonstrates **interception behavior flexible at runtime**, not that the program **rewrote bytecode** while running. Policy control mechanisms and mechanisms that place join points into call paths are two separate concerns.

Do not promise every proxy type can be toggled without a restart: if configuration is read once at initialization, changing an external config file may not take effect. Hot-update capability depends on the real architecture/configuration.

### 5.2. JDK Proxy and Reflection

In Java, `java.lang.reflect.Proxy` creates a proxy implementation for interfaces; `InvocationHandler` receives calls, `Method` metadata, and arguments. The handler can invoke the target via Reflection, though if the target throws an error, `Method.invoke()` wraps the cause in `InvocationTargetException`. The adapter must unwrap `getCause()` appropriately to preserve the exception type the caller expects.

`Proxy` itself does not define a general pointcut language. Matching conditions (method name, annotations, signatures, etc.) are logic implemented by the interceptor or library built on top of the proxy.

## 6. Architectural Comparison Table

| Criterion | Static CTW / binary weaving | Load-time weaving | Runtime proxy / interceptor |
| --- | --- | --- | --- |
| **When composed into program** | Before runtime, during or after build | When class is loaded/defined | When caller goes through wrapper at runtime |
| **Released artifact** | Usually contains woven classes | Can be original classes + weaver/agent/config | Can keep original target classes, create proxies in app |
| **Modifies target bytecode** | Possibly, depending on weaving mechanism | Usually transforms at load time | Does not need to modify target bytecode |
| **Scope** | Woven classes/join points | Classes/join points actually passing through weaver at load | Calls passing through proxy and methods proxy supports |
| **Direct self-invocation** | Observable if join point is woven appropriately | Observable if class is woven | Usually bypasses proxy when using `this.method()` |
| **Private/final methods** | Depends on join point kind/weaver, not identical to proxy override rules | Depends on bytecode/engine/modules | Strongly restricted by mechanisms needing interfaces or overrides |
| **Runtime cost** | Has advice code and weaving-induced overhead | May incur transform cost at class load; advice still has runtime overhead | Proxy/handler dispatch, runtime pointcut, advice, and Reflection depending on implementation |
| **Changing aspects** | Usually requires rebuilding/redeploying affected parts | Needs reconfiguration and reloading/transforming appropriate classes | Can swap handlers/configs if architecture allows |
| **Early error detection** | Possible at build time | Many errors appear at load/deploy time | Many routing/matching errors may appear at runtime |
| **Debugging** | Needs understanding of woven artifacts and symbols | Needs observing class loading + transformation | Needs understanding wrapper chains, advice order, and bypass paths |
| **Hot-change capability** | Not available by default | Not available by default; reload/retransform has limits | Policies can change at runtime, but cannot auto-expand call paths |
| **Operational trade-offs** | Build artifact control | Must control classloader/agent lifecycle | Must manage proxy ownership, object identity, and registration |

**There is no universal conclusion that "approach A is always faster than approach B."** Join point counts, engine optimization levels, Reflection, advice layers, class load behavior, memory, and call frequency can yield very different results. Fair comparison requires benchmarking on a representative workload.

## 7. Standalone Java 17 Example: Pre-Prepared Code and Toggleable Proxy

The example below illustrates **two easily observable ways to structure call flows**:

1. `PreparedDecorator` is a wrapper with measurement/logging behavior fixed in source and compilable into a class before running. **This is a pedagogical analogy for a prepared code artifact, NOT a compiler/bytecode weaver.**
2. `runtimeProxy(...)` uses a JDK dynamic proxy, choosing whether to run advice based on `AtomicBoolean enabled` and the call's `Method` info. It demonstrates **real runtime interception**, though only on calls passing through the proxy.

Both implement the same `Pricing` interface. In the code, we observe `price` succeeding, `price` throwing an error, `status` skipped by the pointcut, `batch` calling internally via `this.price()`, and toggling the proxy's advice after proxy creation.

Create file `WeavingModesDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.atomic.AtomicBoolean;

public final class WeavingModesDemo {
    interface Pricing {
        int price(int units);
        int batch(int units);
        String status();
    }

    static final class Core implements Pricing {
        @Override
        public int price(int units) {
            if (units <= 0) {
                throw new IllegalArgumentException("units must be positive");
            }
            System.out.println("BUSINESS price " + units);
            return units * 100;
        }

        @Override
        public int batch(int units) {
            System.out.println("BUSINESS batch");
            return this.price(units); // direct internal call; does not use proxy
        }

        @Override
        public String status() {
            return "READY";
        }
    }

    // A build-fixed wrapper, only an analogy for a prepared code artifact;
    // this is not a bytecode weaver.
    static final class PreparedDecorator implements Pricing {
        private final Pricing target;

        PreparedDecorator(Pricing target) {
            this.target = target;
        }

        @Override
        public int price(int units) {
            System.out.println("PREPARED before price");
            try {
                int result = target.price(units);
                System.out.println("PREPARED after price");
                return result;
            } catch (RuntimeException error) {
                System.out.println("PREPARED throwing "
                        + error.getClass().getSimpleName());
                throw error;
            }
        }

        @Override
        public int batch(int units) {
            return target.batch(units);
        }

        @Override
        public String status() {
            return target.status();
        }
    }

    static Object invokeTarget(Pricing target, Method method, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    static Pricing runtimeProxy(Pricing target, AtomicBoolean enabled) {
        return (Pricing) Proxy.newProxyInstance(
                Pricing.class.getClassLoader(),
                new Class<?>[]{Pricing.class},
                (proxy, method, args) -> {
                    if (!enabled.get() || !method.getName().equals("price")) {
                        return invokeTarget(target, method, args);
                    }
                    System.out.println("RUNTIME before price");
                    try {
                        Object result = invokeTarget(target, method, args);
                        System.out.println("RUNTIME after price");
                        return result;
                    } catch (Throwable error) {
                        System.out.println("RUNTIME throwing "
                                + error.getClass().getSimpleName());
                        throw error;
                    }
                });
    }

    public static void main(String[] args) {
        Pricing prepared = new PreparedDecorator(new Core());
        System.out.println("PREPARED result=" + prepared.price(2));

        AtomicBoolean enabled = new AtomicBoolean(false);
        Pricing dynamic = runtimeProxy(new Core(), enabled);
        System.out.println("DYNAMIC OFF result=" + dynamic.price(3));

        enabled.set(true);
        System.out.println("DYNAMIC ON result=" + dynamic.price(3));
        try {
            dynamic.price(0);
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER " + error.getMessage());
        }

        System.out.println("DYNAMIC batch=" + dynamic.batch(1));
        System.out.println("DYNAMIC status=" + dynamic.status());
        enabled.set(false);
        System.out.println("DYNAMIC OFF AGAIN result=" + dynamic.price(1));
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 WeavingModesDemo.java
java WeavingModesDemo
~~~

Output verified by real compilation and execution:

~~~text
PREPARED before price
BUSINESS price 2
PREPARED after price
PREPARED result=200
BUSINESS price 3
DYNAMIC OFF result=300
RUNTIME before price
BUSINESS price 3
RUNTIME after price
DYNAMIC ON result=300
RUNTIME before price
RUNTIME throwing IllegalArgumentException
CALLER units must be positive
BUSINESS batch
BUSINESS price 1
DYNAMIC batch=100
DYNAMIC status=READY
BUSINESS price 1
DYNAMIC OFF AGAIN result=100
~~~

### 7.1. Reading the Output of the Pre-Prepared Wrapper

Calling `prepared.price(2)` through `PreparedDecorator` always prints `PREPARED before`, calls the target, and then prints `PREPARED after`. The wrapper is written explicitly in source and compiled before running; there is no runtime switch in the example to change this wrapper's selector.

**This is an example of *prepared composition*, not true CTW**: class `Core` is untouched, and if a caller holds `Core` and invokes it directly, the decorator does not intercept. A true weaving tool can alter bytecode or artifacts to intercept more deeply. Stating this distinction prevents wrongly concluding that every decorator class is equivalent to static weaving.

### 7.2. Runtime Proxy Toggling Behavior

The first `dynamic.price(3)` call has `enabled=false`: the proxy forwards straight through and only `BUSINESS price 3` is seen.

When `enabled.set(true)`, **that same proxy object** begins logging `RUNTIME before/after` for `price`. `AtomicBoolean` allows threads to observe the toggle state with proper concurrency semantics, yet **does not weave additional bytecode into `Core`**. It only alters policy once a call passes through the proxy.

After `enabled=false` again, the extra behavior stops along this path. This flexibility comes from the pre-designed proxy code, not a hot-reload capability for every aspect across all technologies.

### 7.3. Internal Call Illustrates Proxy Boundaries

`dynamic.batch(1)` enters the proxy, but the handler only selects the name `price`. `Core.batch()` performs `this.price(units)` **directly on the target**, thus not going through the `dynamic` proxy. We see `BUSINESS batch` and `BUSINESS price 1`, without `RUNTIME before price`.

If a weaver can inject advice at the **execution join point** of `Core.price`, internal calls may still be observed when the method runs—but only if that class and join point kind are actually woven. Do not automatically infer that simply because a tool is labeled "AOP."

### 7.4. Preserving Target Exceptions

`dynamic.price(0)` throws `IllegalArgumentException`. The handler invokes the target via Reflection, receives an `InvocationTargetException` wrapper, and unwraps the cause via `getCause()`. Thus the caller sees the exact `IllegalArgumentException: units must be positive`, rather than an arbitrary wrapper exception.

Preserving the error is an example of an **observation-only advice contract**. If advice intentionally translates exceptions or provides fallbacks, that is a different policy requiring documentation and testing.

## 8. Runtime Instrumentation Is Not Only Proxies

Beyond proxies, the JVM platform has **instrumentation** that can interact with class loading and class transformation. Some mechanisms use a Java agent to register a `ClassFileTransformer`; given appropriate capabilities and configuration, the agent can participate in class definition or perform **retransformation/redefinition** of already-loaded classes.

Distinguish three questions:

1. **Is there a hook receiving bytecode?** The transformer may be called on load or on retransform requests, depending on lifecycle and granted permissions.
2. **Does it actually transform bytecode?** Merely logging class loads in a transformer does not equate to weaving advice into methods.
3. **Is changing structures/code as desired permitted?** Redefinition/retransformation APIs impose restrictions on class changes, JVM implementations, capabilities, modules, and timing.

A **hot instrumentation agent** can be another form of dynamic interception besides proxies, yet you cannot claim it always modifies every method or can strip advice to restore complete prior state with zero impact. When designing, verify JDK version, agent options, loaded classes, bytecode version, classloaders, permissions, and tool limitations.

### 8.1. Why Not Confuse LTW with Retransformation?

- **Load-time weaving:** usually acts **before or during class definition**, and the transformed class's methods execute afterward.
- **Retransformation/redefinition:** attempts to transform **already-defined classes**, within limits allowed by the runtime and agent.
- **Proxy:** does not require modifying the target class; callers must go through the wrapper.

All three can happen while the JVM is running, yet their action points and limits differ. For a production tracing problem, choosing among them involves runtime operability and safety rather than simply "if you want dynamic, use load-time."

## 9. Which Join Points Can Be Intercepted?

Interception capability depends on the **join point model** and **weaving/forwarding technique**, not just timing.

| Point kind | Typical method-call proxy | Class/bytecode weaving when supported |
| --- | --- | --- |
| Method call through interface proxy | Possible | Possible if point is selected and woven appropriately |
| Internal `this.method()` on target | Usually bypasses proxy | Can observe woven method execution |
| Private method | Not a public interface method for that proxy type to intercept | Possible if engine supports it and class is in scope |
| Final method | Can be called through an interface proxy, though subclass proxies face override limits | Possible per bytecode mechanism and join point model |
| Static method | Not an instance method on a standard Java interface proxy | Possible if engine supports that execution/call kind |
| Constructor | Not equivalent to an instance method call through an already-created proxy | Depends on join point model and weaving scope |
| Field get/set | Not automatically visible via method proxy unless access goes through API methods | Possible if engine defines field join points |
| Exception handler/throw | Proxy sees method exceptional exit, not automatically every inner `catch` | Depends on engine support for corresponding join points |
| Method returning Future | Proxy can see Future returned immediately | Weaving the method alone does not automatically measure Future completion |

An absolute claim like "proxies can never intercept final methods" can also be wrong if the proxy sits on an **external interface** forwarding to a final implementation; **override** limits differ from standing in front of an interface call. Always check whether the proxy is interface-based or subclass-based.

## 10. When Should You Choose Static Weaving?

Static weaving fits better when you need:

- Clear control over the woven artifact along with code and aspect versions.
- Catching certain issues at build time and running tests on **the exact artifact to be released**.
- Deep interception at join points invisible to call-path proxies, when supported by the technology.
- Avoiding requiring the application to hold and pass proxy references across every call path to be observed.
- Stable CI/CD with consistent rebuild and release capability whenever aspect config changes.

However, static weaving may be less suitable if:

- You do not control the build pipeline or classes to intercept.
- You must change scope per environment after artifacts are released without creating another build.
- Bytecode weaving causes issues with generated code, modules, debuggers, or packaging rules.
- You have no way to guarantee classes are woven accurately and not woven multiple times.

**Tip:** record weaving configuration and versions as part of build artifacts; have integration tests checking real behavior on the post-weave artifact instead of testing only pre-weave source.

## 11. When Should You Choose Dynamic Interception via Proxy?

Proxy/interceptor approaches are suitable when:

- Policies apply at **clear API boundaries or interface contracts**, such as service calls.
- You can ensure callers use the **proxy object** rather than holding the raw target where advice is needed.
- You want to toggle runtime conditions on certain behaviors via clear, observable configuration.
- You need to swap interceptor chains, use dependency injection/factories, or attach controlled middleware.
- You do not want to run a bytecode weaver or class-transforming agent.

But watch out for:

- **Bypass:** callers invoking the target directly or internal `this.method()`.
- **Identity/lifecycle:** `proxy != target`; `equals`/`hashCode`, serialization, type checks, and method reflection may behave unexpectedly.
- **API types:** an interface proxy is not a subtype of the implementation class; casts to the implementation can fail.
- **Overloads:** pointcuts matching only method names easily select unintended signatures.
- **Performance:** interceptor layer count, Reflection, logging, and runtime checks add overhead; measure in practice.
- **Security:** if advice is the sole protection layer, paths bypassing the proxy may be an architectural vulnerability.

Do not pick proxies just because they are "faster" or weaving because it is "more powerful" without checking required join points and system call paths.

## 12. Load-Time Weaving in Real Operations

If choosing load-time weaving, establish a technical checklist:

1. **Which classes are allowed to be woven?** Define clear package/class sets, excluding the agent's own infrastructure classes if needed.
2. **Is the transformer registered before target classes are defined?** Verify startup initialization order.
3. **Who loads the classes?** An application may have multiple classloaders; same-named classes in different loaders are not necessarily the same runtime class.
4. **Is the bytecode valid?** Transformations must preserve valid stack map frames, method descriptors, and JVM verifier rules.
5. **Are module boundaries handled properly?** Classes may not permit reflective access or instrumentation as expected if modules are closed.
6. **What happens on class load errors?** Define fail-open/fail-closed behavior and diagnostic info.
7. **Are any classes already pre-loaded?** If so, standard LTW may miss them; evaluate separate retransformation capability.
8. **Are third-party libraries involved?** Verify compatibility, packaging rights, and bytecode compatibility.
9. **Is it debuggable?** Configure controlled transformation logging, stack traces, and appropriate symbol sources.
10. **Control configuration across releases:** agent/weaver changes must be tested in production-like environments.

Do not treat "the agent started" as proof every pointcut matched. Verify with a **real invocation test** through the target join point and match outcomes against expected behavior.

## 13. Common Classification Mistakes

### 13.1. "Static Weaving Means Behavior Cannot Be Decided Dynamically"

Incorrect. A woven artifact can contain advice checking argument values, runtime state, or toggle policies. **When the interception point is installed** differs from **when conditions inside advice are evaluated**. Conditions can still be runtime.

### 13.2. "Load-Time Weaving Is Also a Dynamic Proxy"

Incorrect. LTW usually transforms bytecode before the class is defined; a proxy can stand in front of calls without editing target bytecode.

### 13.3. "A Runtime Proxy Definitely Intercepts All Calls"

Incorrect. Bypass paths, self-invocation, private methods, and direct calls to targets generally fall outside an ordinary proxy's visibility.

### 13.4. "Without Bytecode Modification, It Is Not AOP"

Incorrect. A system applying pointcuts and advice via proxies/interceptors can still fulfill AOP goals, provided application boundaries are properly understood. However, calling it **bytecode weaving** is inaccurate.

### 13.5. "Dynamic Always Means Changeable Without Restart"

Incorrect. Configuration may be locked at startup; agents may not support modifying live classes; proxies may lack reload mechanisms. **Hot update** is a capability that must be specifically designed and tested.

### 13.6. "Build-Time Weaving Definitely Has Zero Runtime Overhead"

Incorrect. Advice, logging, tracing, and extra logic still consume CPU/memory/I/O at runtime. Static weaving only changes **how behavior is placed into the program**, it does not make behavior free.

### 13.7. "Load-Time Weaving Is Identical to Already-Running Instrumentation"

Incorrect. If a class loaded before the transformer registered, you cannot assume it will be woven by a mechanism that only intercepts at load time.

### 13.8. "Selecting the Right Pointcut Guarantees Calls Are Intercepted"

Incorrect. You must separately verify **matching**, **weaving/proxy scope**, **actual call paths**, and **advice ordering**. Pointcut tests in mocked setups do not replace integration tests.

## 14. Testing by Architecture

When implementing AOP, build a test suite covering three clear areas: matching, interception, and preservation.

| Test case | Static weaving | Load-time weaving | Runtime proxy |
| --- | --- | --- | --- |
| Public method call at boundary needing advice | Test post-build artifact | Test class defined via weaver | Call through proxy |
| Direct call to target | Test whether advice runs at woven method execution | Test whether class is woven and point supported | Usually bypasses |
| `this.method()` call | Test exact woven join point | Similar, depends on scope | Usually bypasses |
| Private/final/static | Verify pointcut model | Verify engine/modules | Verify proxy type and limits |
| Normal return | Preserve return value when observing only | Similar | Similar |
| Throw exception | Preserve original error when observing only | Similar | If Reflection, unwrap wrapper properly |
| Two matching advices | Check precedence | Check precedence and load order | Check interceptor order |
| Aspect change | Rebuild/redeploy per workflow | Reconfigure/reload per capability | Swap handler/policy if design permits |
| Third-party class/library | Check if woven | Check loader, agent, modules | Only APIs routed through proxy |
| Runtime toggle | Check if woven behavior has guard | Check real configuration | Check handler state and concurrent calls |

A minimal integration test should prove: **right points are selected**, **wrong points are not selected**, **returns/exceptions are preserved**, **target execution count does not change unintentionally**, and **bypass paths are accurately recognized**.

### 14.1. Metadata Inspection Is Not Enough

Discovering a `Method` via Reflection or scanning annotations does not prove advice runs. With proxies, callers must use the proxy; with weaving, the class must actually be processed, and the pointcut must select the occurring join point.

### 14.2. Testing Across Multiple Classloaders/Modules

A plugin or container application can load multiple classes with the same name from different classloaders. Weaving config by class name alone may not cover every loader. When module boundaries exist, test with production-like runtime configurations to catch access or class-definition issues early.

### 14.3. Testing Concurrency and Dynamic Config Changes

If there is a runtime toggle flag, test while multiple calls are active: a call started under the old policy and a new call under the new policy can follow different paths. **Do not assume toggling immediately cancels a partially running advice**, unless the implementation guarantees it. `AtomicBoolean` in the example guarantees visibility for reading the flag, not rewriting an in-flight invocation's past.

## 15. Performance: Do Not Guess Instead of Benchmarking

A fair measurement must distinguish:

- **Startup/load cost:** transformer loading classes, verifying bytecode, creating proxies, and registering interceptors.
- **Steady-state per-call cost:** indirection, handler dispatch, dynamic pointcut checks, advice logic, and sink I/O.
- **Memory pressure:** proxy objects, metadata, transformed bytecode, classloader state, per-call allocations.
- **Optimization effects:** JIT inlining, deoptimization, class redefinition, and megamorphic call sites can behave differently.
- **Operational cost:** build time, debugging, compatibility, and reconfiguration downtime.

In both models, **advice logic** such as network logging can dominate cost, masking differences between proxy dispatch and woven calls. Benchmarks must use identical workloads, identical advice, appropriate warm-up, and non-intrusive metric collection.

Do not use a simple loop with `System.nanoTime()` to declare which architecture is always faster: results can be skewed by JIT optimizations, hardware differences, wrapper depth, or GC.

## 16. Situational Selection Guide

| Situation | Option worth considering | Reason |
| --- | --- | --- |
| Audit every method execution including self-invocation, tool-supported | Bytecode weaving within controlled scope | Outer proxies cannot reliably see internal calls |
| Tracing APIs across clear interfaces | Proxy/interceptor | Simple boundary, easy to select and test |
| Want weaving errors surfaced in CI | Compile-time or binary weaving | Woven artifact can be verified from build |
| Do not want to alter original artifacts, able to configure agent upfront | Load-time weaving | Composes when classes are loaded |
| Need hot instrumentation on already-loaded classes | Runtime retransformation if platform supports | Distinct from normal LTW, has own limits |
| Want to toggle metrics on already-created proxies | Handler with runtime-updated flag/policy | No bytecode changes needed if all calls pass through proxy |
| Code calls target directly without reliable wrapper boundary | Weaving or call-path refactoring | Standalone proxies are easily bypassed |
| Mandatory security required on every path | Design enforcement at trusted boundaries, not merely "attaching advice" | Must prove all paths are covered |

**You do not have to use only one model across an entire application.** You can use instrumentation at the infrastructure layer for tracing, proxies at service boundaries for technical policies, and explicit business code for domain invariants. Yet when combining multiple models, the risk of **double-instrumentation** or confusing precedence increases. Maintain a map of instrumented points and test advice execution counts.

## 17. Design Checklist Before Choosing a Technology

1. **What are the points to intercept?** Method call, execution, field access, constructor, exception handler, or task completion?
2. **Who owns the code?** Source you compile or pre-packaged libraries?
3. **Are there proxy bypass paths?** Direct target calls, `this.method()`, callbacks, reflection?
4. **When do changes need to occur?** Build time, class load time, or in an already-loaded runtime?
5. **Is true hot-update needed?** If so, to what extent does the engine support policy changes or retransformation?
6. **Are there environment constraints?** Java version, modules, classloaders, packaging, agent permissions?
7. **Is the pointcut scope stable?** Based on API contracts/annotations or volatile package names?
8. **What is the guarantee level?** Best-effort observation or mandatory enforcement/auditing?
9. **Who handles advice errors?** Fail-open/fail-closed and preserving original exceptions?
10. **What performance aspects need optimizing?** Startup, throughput, latency, memory, or diagnosability?
11. **Which artifact is tested?** Pre-weave source is insufficient; test final builds or real proxy paths.
12. **Are all branches observed?** Normal, throwing, recursion, async, self-invocation, and concurrent reconfiguration.

## 18. Self-Check Questions

**Question 1.** Compile-time weaving completes before the application starts. Does advice run at runtime?  
**Answer:** Yes. **Attachment/composition** happens during build, while advice behavior still executes when join points occur at runtime.

**Question 2.** Does a runtime proxy with an `AtomicBoolean` toggling logs modify target bytecode?  
**Answer:** No. It only changes execution conditions inside the handler on calls **passing through the proxy**.

**Question 3.** How does load-time weaving differ from proxies?  
**Answer:** LTW typically transforms class bytecode when the class is defined; proxies usually stand in front of calls without editing the target class.

**Question 4.** If the target calls `this.price()` inside `batch()`, does the outer proxy intercept `price()`?  
**Answer:** In the example's JDK proxy model: no, because it is a direct internal call on the target. Execution weaving can observe it if supported by the tool and the class is woven.

**Question 5.** Is static weaving always faster than dynamic proxies?  
**Answer:** There is no universal conclusion. You must measure advice cost, JIT optimization, dispatch, pointcuts, I/O, load, and specific workloads.

**Question 6.** If a transformer initializes after a class has loaded, is that class guaranteed to be woven via LTW?  
**Answer:** No. Separate retransformation/redefinition capabilities may be needed, still subject to JVM/tool limits.

**Question 7.** Can a hand-written static decorator be used to prove real bytecode weaving occurred?  
**Answer:** No. A decorator only demonstrates pre-prepared wrapper behavior; bytecode weaving must be verified on real artifacts or transformation mechanisms.

**Question 8.** Why is seeing a matching pointcut alone insufficient to confirm AOP is working?  
**Answer:** A real join point must occur on a call path observed by the weaver/proxy, advice must be attached within scope, and ordering/result contracts must hold.

## 19. Summary

**Static weaving** composes aspects into artifacts before the program runs—at compile time or post-compile—while **load-time weaving** transforms classes as they are loaded/defined. **Dynamic interception via proxies/interceptors** routes calls through an intermediary layer at runtime and can evaluate applicability conditions per call **without transforming target bytecode**. Runtime instrumentation/retransformation of already-loaded classes is yet another branch with its own capabilities and limitations.

Choosing wisely is not merely comparing "static vs. dynamic": identify **join point kinds to observe, controllable class/call-path scope, mutability needs, costs, runtime compatibility, and guarantee levels**. Use integration tests to prove both selected and excluded points, preserve returns/exceptions, and detect bypass paths. Understanding **composition timing** separately from **advice execution timing** enables designing clearer, more predictable, and more operable AOP.
