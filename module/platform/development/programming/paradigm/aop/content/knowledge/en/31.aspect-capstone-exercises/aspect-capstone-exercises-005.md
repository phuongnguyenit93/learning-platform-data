# Capstone Exercise: Comparing Proxy-Based Interception with Code Transformation in AOP

## 1. Exercise objectives

AOP (Aspect-Oriented Programming) helps separate cross-cutting behaviors such as logging, access checks, timing, or error tracking from business code. However, **“having an aspect” does not mean every method is intercepted in the same way**. Two commonly compared mechanisms are:

1. **Proxy-based call interception:** the caller invokes an intermediary object. The proxy receives the call, executes additional logic, and forwards to the target object or another proxy layer.
2. **Weaving / code transformation interception:** a weaver selects join points and inserts or transforms bytecode at corresponding locations. When woven code runs, advice executes right at the integrated site, without requiring every caller to hold a reference to a proxy wrapper.

This exercise asks you to **predict results, run two configurations on the same business code, explain the differences, and pick a solution based on requirements**. Java 17 and JDK dynamic proxies serve for the proxy branch; AspectJ code-style serves for the bytecode-weaving branch. This is a concrete example for learning **general AOP mechanics**, not an example of a specific dependency-injection framework or application container.

After this lesson, learners should be able to:

- Trace both the **caller → proxy → handler → target** path and the **caller → woven code → advice/original body** path.
- Distinguish JDK interface proxies from subclass-creating proxies; distinguish runtime proxies from compile-time/binary/load-time weaving.
- Explain accurately why **direct target calls** bypass a JDK proxy, and why **self-invocation (`this.inner()`)** on a target may not re-enter a delegating proxy.
- Understand the difference between AspectJ `call` and `execution` join points; know that weaving the **caller** vs. the **callee** yields different results.
- Observe advice, exceptions, `around`/`proceed`, and interception scope without guessing from technology labels.
- Measure overhead fairly and weigh limitations, maintainability, and operational safety.

## 2. Concepts: where does advice execute?

### 2.1. Proxy-based interception

A proxy is an object that receives calls on behalf of a target object. With **`java.lang.reflect.Proxy`**, the JVM creates an object implementing specified interfaces. Every method call through an interface on the proxy is routed to `InvocationHandler.invoke(proxy, method, args)`; the handler decides whether to call the target. It can run before/after logic, handle exceptions, alter arguments, or return a different value.

```text
Client
  |
  | Work.outer() via proxy reference
  v
JDK Proxy implements Work
  |
  v
InvocationHandler.invoke(...)
  |
  | Method.invoke(target, args) if forwarding
  v
Target.outer()
  |
  v
Target.inner()  // self-invocation on target
```

The key point is that **extra behavior sits on the call path passing through the proxy**. If a client holds a direct reference to the target and calls it, the handler knows nothing about that call. If a target method calls another method via `this`, the internal call runs on the target itself and does not route back through the delegating proxy wrapper.

JDK dynamic proxies require a matching **interface**; they do not automatically subclass arbitrary Java classes. An AOP library can also create **class-based proxies** via subclassing/interception. With class-based proxies, whether self-invocation is intercepted **depends on the design**: if internal calls run on the subclass instance itself using virtual dispatch to an override, they can be intercepted; if the proxy delegates to a separate target instance, target self-invocation bypasses the proxy. Never claim that “every proxy skips every self-invocation”.

### 2.2. Bytecode weaving

With weaving-based AOP, a tool analyzes aspects and **join point shadows** in the supplied bytecode or source and integrates the advice. In AspectJ, `execution(...)` selects where **a method body executes**, while `call(...)` selects **a method call site**. Beyond methods, the AspectJ model supports other join points such as constructors, field access/set, and exception handlers within defined limits.

```text
Client ----> Target.outer() [woven code]
                           |
                      advice outer
                           |
                      outer body
                           |
                      Target.inner() [woven code]
                           |
                      advice inner
                           |
                      inner body
```

When both `Target.outer` and `Target.inner` are woven with `execution` advice, internal calls inside the target still enter the transformed `inner` body. No detour from `this` back out to a wrapper is needed.

**Not “all bytecode on the classpath is automatically woven”.** Results depend on which classes are passed into compilation/binary weaving, include/exclude scopes, load-time weaver configuration, class loaders, join point support, and class-loading order. An unwoven class has no guarantee of receiving advice merely because an aspect exists in the project.

### 2.3. Timing of interception

| Mechanism | When does the interception effect take shape? | Must calls pass through an intermediary object? |
| --- | --- | --- |
| JDK dynamic proxy | Proxy class generated/cached at runtime; handler runs on each proxy call | Yes, for interface dispatch through the proxy |
| Class-based proxy | Proxy subclass/wrapper created or configured at runtime per library | Calls must reach an interceptable dispatch path |
| Compile-time weaving (CTW) | Advice inserted during source compilation | No, if method is woven at execution join point |
| Post-compile / binary weaving | Transforms already-compiled `.class`/JAR files | No, for execution join points in woven classes |
| Load-time weaving (LTW) | Transforms bytecode as class loaders load classes | No, once classes are properly woven |

A real implementation may combine multiple layers; using proxies does not preclude weaving. Analyzing **the exact interception point** matters more than knowing technology names.

## 3. Experiment A: pure Java 17 JDK dynamic proxy

Create a `src/demo` directory. The example defines a `Work` interface, a `Target` class, and a proxy using `InvocationHandler`. `outer` calls `inner` as a regular instance method on the same target. Finally, the program calls `outer` once **through the proxy** and once **directly on the target**.

**File `src/demo/Main.java`:**

```java
package demo;

import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class Main {
    public static void main(String[] args) {
        Work target = new Target();

        Work proxied = (Work) Proxy.newProxyInstance(
                Work.class.getClassLoader(),
                new Class<?>[] { Work.class },
                (proxy, method, methodArgs) -> {
                    System.out.println("proxy enter " + method.getName());
                    try {
                        return method.invoke(target, methodArgs);
                    } catch (InvocationTargetException e) {
                        throw e.getCause();
                    } finally {
                        System.out.println("proxy exit " + method.getName());
                    }
                });

        System.out.println("-- via proxy --");
        proxied.outer();

        System.out.println("-- direct target --");
        target.outer();
    }
}

interface Work {
    void outer();
    void inner();
}

class Target implements Work {
    @Override
    public void outer() {
        System.out.println("target outer");
        inner();
    }

    @Override
    public void inner() {
        System.out.println("target inner");
    }
}
```

**Compile and run with JDK 17+:**

```bash
javac -d out-java src/demo/Main.java
java -cp out-java demo.Main
```

**Exact stdout:**

```text
-- via proxy --
proxy enter outer
target outer
target inner
proxy exit outer
-- direct target --
target outer
target inner
```

### 3.1. Event-by-event analysis

1. `proxied.outer()` is a call through the proxy's interface. The JVM dispatches to `InvocationHandler.invoke` with `method.getName()` equal to `outer`.
2. The handler prints `proxy enter outer` and invokes `method.invoke(target, methodArgs)`. `Target` runs `outer`, prints `target outer`, and invokes `inner()` on itself.
3. The call to `inner()` does **not** enter the handler because the proxy only forwarded once to `target`, and `target` does not use the proxy when calling itself.
4. When `Target.outer` returns, the handler executes `finally` and prints `proxy exit outer`.
5. `target.outer()` calls the target directly; this time not even `outer` goes through the proxy, so neither `proxy enter` nor `proxy exit` appears.

**Exception note:** `Method.invoke` wraps exceptions thrown by the target method in `InvocationTargetException`. The handler uses `throw e.getCause()` to rethrow the real business failure. For checked exceptions, the interface `throws` contract and dynamic proxy `UndeclaredThrowableException` rules still apply. `finally` runs even when the target throws.

### 3.2. Test variants

- Replace `proxied.outer()` with `proxied.inner()`: the handler prints `proxy enter inner` and `proxy exit inner` because the call goes **directly through the proxy**.
- Replace `target.outer()` with `target.inner()`: no handler lines print.
- Add logging/timing inside the handler: it measures calls through the wrapper, not internal calls inside the target automatically.
- Add `proxied.equals(...)` or `proxied.toString()`: `equals`, `hashCode`, and `toString` also dispatch through the handler per JDK proxy rules; production handlers must define semantics for them rather than assuming every method is a business operation.
- Never call `method.invoke(proxy, ...)` inside the handler to “forward”: that re-enters the handler itself and causes infinite recursion. In the example, forwarding to **`target`** is intentional.

## 4. Experiment B: weaving advice directly into Target's bytecode

Keep **`src/demo/Main.java` unchanged**. Add an AspectJ-syntax aspect:

**File `src/demo/TraceAspect.aj`:**

```aspectj
package demo;

public aspect TraceAspect {
    before(): execution(void demo.Target.outer()) {
        System.out.println("weave execution outer");
    }

    before(): execution(void demo.Target.inner()) {
        System.out.println("weave execution inner");
    }
}
```

Both pointcuts select the **execution join point of the exact methods in `demo.Target`**. They do not select `InvocationHandler.invoke`, nor `Work` interface methods, nor do they attach a new handler to the proxy. The woven target class itself carries the effect.

You need the **AspectJ compiler `ajc` supporting Java 17** and runtime `aspectjrt.jar`. Assume `ajc` is on PATH and `aspectjrt.jar` is in the project directory. **Do not pass the unwoven Java output directory as an implicit input to this build**; build cleanly from source into a separate `out-woven` directory:

**Windows PowerShell:**

```powershell
ajc -17 -showWeaveInfo -d out-woven -classpath "aspectjrt.jar" src/demo/Main.java src/demo/TraceAspect.aj
java -cp "out-woven;aspectjrt.jar" demo.Main
```

**Linux/macOS:**

```bash
ajc -17 -showWeaveInfo -d out-woven -classpath aspectjrt.jar src/demo/Main.java src/demo/TraceAspect.aj
java -cp "out-woven:aspectjrt.jar" demo.Main
```

**Stdout of `demo.Main` when running the woven build** (omitting compiler `-showWeaveInfo` notices):

```text
-- via proxy --
proxy enter outer
weave execution outer
target outer
weave execution inner
target inner
proxy exit outer
-- direct target --
weave execution outer
target outer
weave execution inner
target inner
```

### 4.1. Why do these lines appear?

- The **via proxy** path still prints `proxy enter/exit outer` because `proxied.outer()` traverses the JDK dynamic proxy's `InvocationHandler`.
- When the handler forwards via `method.invoke(target, ...)`, executing the woven **`Target.outer`** triggers the `before` advice and prints `weave execution outer`.
- Inside `Target.outer`, calling `inner()` executes the woven **`Target.inner`**, printing `weave execution inner` even without passing through the handler.
- The **direct `target.outer()`** path still triggers both bytecode-woven execution advice, with no `proxy enter/exit` lines because no proxy path was used.

This demonstrates differing **interception paths**, not a claim that weaving is always better than proxies. In this example, both mechanisms are **active simultaneously** when calling `proxied`, making each interception layer visible.

### 4.2. Can we weave the caller instead of the callee?

Yes. AspectJ offers `call(...)` pointcuts, which identify **call sites inside woven code**. To intercept a call to `inner` via `call`, the class **containing the call** must be within weaving scope. `execution` targets the callee's method body; once the callee is woven, both direct callers and proxy-routed callers can trigger the advice.

Do not conflate `call` and `execution`:

| Aspect | `call` | `execution` |
| --- | --- | --- |
| Join point shadow | Located at the **call site** | Located at the **executed method body** |
| Weaving prerequisite | Caller bytecode must be in weaving scope | Callee bytecode must be in weaving scope |
| When caller is unwoven | No interception at that call site | Still intercepts if callee is woven |
| Internal calls | Can match where `outer` calls `inner` if caller code is woven and pointcut matches | Matches `inner` executing if its body is woven |
| Semantic difference | Tied to call site, static reference type, and method call rules | Tied to method body and executed class/override |

Depending on pointcut, weaving mode, input bytecode, and engine limits, some call sites (especially specific `super` calls) do not behave like ordinary virtual calls. Therefore, never swap `call` and `execution` without testing semantics.

## 5. Systematic comparison table

| Criterion | Proxy-based call interception | Bytecode weaving / transformation |
| --- | --- | --- |
| Extension point | Intermediary object and handler/interceptor | Join point shadows inside woven classes/call sites |
| Caller requirement | Must call through an appropriate proxy for interceptor to run | Must execute woven code or call into transformed join points |
| JDK dynamic proxy | Primarily interface methods selected | Not based on JDK interface wrappers |
| Class-based proxy | Can subclass/intercept virtual methods depending on library | Can select method execution/call or other join points per weaver |
| Direct reference to target | Bypasses delegating proxy | Still applies at woven method body |
| Self-invocation | Delegating JDK proxy typically misses internal target calls | Execution advice on woven inner body still runs |
| Non-public methods | JDK interface proxy cannot intercept arbitrary private methods; class proxies have override limits | Can intercept matching method executions, including non-public ones if engine can weave class |
| `final` / `private` / `static` | Cannot override via ordinary subclass interception; interface proxies do not cover arbitrary methods | Bytecode weaving can select executions of many such methods when join points are valid and class is woven |
| Constructor / field access | JDK dynamic proxy does not wrap constructors or field reads/writes | Weavers support constructor/field pointcuts per model, except when limited/inlined |
| Runtime activation | Handler runs on every call via proxy | Woven code runs at selected sites |
| Scope control | Via object handed to callers, interfaces, and proxy factories | Via weaving scope, pointcuts, join point kinds, and loaders |
| Debugging | Adds proxy/handler frames | May include woven bytecode helpers/source mappings |
| Deployment | Create and distribute proxies in the right places; need not modify target `.class` | Requires build/weaver/agent and artifact/classloader management |
| Configuration risks | Exposing raw target, missing proxy, self-invocation, interceptor chains | Missing weave inputs, late agent startup, overmatching pointcuts, overlapping advice |
| Cost | Proxy dispatch, handler, reflection/delegation if used | Weaving-time cost and guard/advice cost when woven code executes |
| Observability | Centralized inside handler/proxy | Can weave at join points unreachable by wrapper proxies |

**Note:** `final` and `private` behave differently across proxy types, and weaving does not guarantee intercepting *every* bytecode pattern. For instance, Java allows inlining compile-time constant `static final` fields, so a `get` field-read pointcut cannot observe a read that no longer has a field-access instruction in bytecode.

## 6. Applied exercise: predict before running

Using `Main.java` from section 3 and `TraceAspect.aj` from section 4, fill out the prediction table before running:

| Action | Enters JDK handler? | Runs `execution outer` advice? | Runs `execution inner` advice? |
| --- | --- | --- | --- |
| `proxied.outer()` with `javac` only | Yes, for `outer` | No | No |
| `target.outer()` with `javac` only | No | No | No |
| `proxied.inner()` with `javac` only | Yes, for `inner` | No | No |
| `proxied.outer()` on woven classes | Yes, for `outer` | Yes | Yes |
| `target.outer()` on woven classes | No | Yes | Yes |
| `proxied.inner()` on woven classes | Yes, for `inner` | No | Yes |

**Explanation:** on `proxied.inner()`, `outer` is never called, so advice for `outer` execution does not run. The call traverses the handler for `inner`, and the woven `Target.inner` body triggers its corresponding advice.

Extended practice:

1. **Add `target.inner()` after the direct call:** predict no proxy log; in the woven build `weave execution inner` appears.
2. **Move the `inner()` call to the caller:** e.g., `proxied.outer(); proxied.inner();`. Now the proxy intercepts two separate interface calls; contrast with the target's internal call inside `outer`.
3. **Add `around` for `Target.inner`:** run `proceed()` once, then try short-circuiting. Observe whether target `inner` executes when `around` skips proceeding.
4. **Modify arguments/return in advice:** identify which layer alters data, outcomes, and ordering when combining proxies with weaving.
5. **Add a method absent from `Work`:** this JDK dynamic proxy does not expose that method through `Work`; call it directly on the target, then weave a matching execution pointcut.
6. **Create a subclass-based proxy with an appropriate library** (separate experiment): verify exact self-invocation behavior under subclassing vs. delegation. Never assume it matches JDK dynamic proxy behavior.

## 7. `around` / `proceed` vs. handler forwarding

In a proxy, `InvocationHandler` can **forward** via `method.invoke(target, args)`, return a result directly, or throw an error; forwarding is just logic coded inside the handler. In AspectJ-style bytecode weaving, `around advice` can call `proceed(...)` to continue the join point's computation, including other advice if present. The two concepts look similar in intent yet are **not the same API**.

AspectJ illustrative snippet (replaces the corresponding advice; do not keep both if selecting the same join point and expecting section 4 output):

```aspectj
void around(): execution(void demo.Target.inner()) {
    System.out.println("around before inner");
    try {
        proceed();
    } finally {
        System.out.println("around after inner");
    }
}
```

When `inner` runs normally, the around path prints `around before inner`, `target inner`, `around after inner`. If `around` skips `proceed`, the wrapped `Target.inner` body does not run. If `proceed` is called multiple times, the inner computation executes multiple times—be careful with I/O, transactions, and non-idempotent operations.

At weaving time, generated code also depends on advice precedence; if multiple `around` advice match, `proceed` may enter another advice layer before reaching the method body. Proxy chains also have ordering, managed via wrapper composition or interceptor ordering rather than bytecode weaver precedence. Always inspect **the actual call path**, not just class names.

### 7.1. Exceptions across both mechanisms

- JDK dynamic proxy: target throws → `Method.invoke` wraps in `InvocationTargetException` → handler unwraps → caller sees exception per interface contract. An undeclared checked exception on an interface method can become `UndeclaredThrowableException`.
- Weaving: `before` advice can throw before the original body; `around` can catch/wrap/throw; `after throwing` and `after` reflect failure paths per join point semantics. On woven code, exceptions do not pass through `InvocationTargetException` unless real reflection is involved.
- When **both proxy and weaving** are active together, errors can traverse **both**: woven code throws first, handler reflection catches and wraps, and the handler unwraps before returning to the caller. Observed order and exception types must be verified experimentally.

## 8. Scenarios for choosing an AOP mechanism

### 8.1. Only public API calls need interception

A system uses interfaces for public services and every caller receives proxy references. If the goal is merely logging, metrics, or policy at this API boundary, proxies may suffice and be easy to toggle via configuration. Still, prevent callers from unexpectedly holding raw targets and document which handlers apply to which methods.

### 8.2. Need to intercept internal methods or non-API join points

If requirements apply inside classes, to supported private executions, constructors, or field access, ordinary interface proxies fall short. Weaving places advice at those join points **when supported by the weaver and within weaving scope**. The cost is managing the toolchain, build/reweaving, bytecode compatibility, and class loader setup.

### 8.3. Need logic updates without rebuilding target classes

A proxy can swap behavior through configuration, factories, and new object graphs without modifying target `.class` files. However, updating callers holding old target references typically still requires replacing references or managing instantiation sites. LTW can also transform classes at load time, yet **never assume it automatically affects classes already loaded earlier**; agent/instrumentation and retransformation support dictate that capability.

### 8.4. Security-related requirements

Never treat proxies or weaving as **the sole security boundary** if code can be invoked another way: bypassing proxies, running unwoven bytecode, swapping class loaders, or omitting the weaver changes where advice runs. Critical security policies require trusted enforcement boundaries; tests must prove every real access path is checked, not just the demo happy path.

## 9. Performance: comparing what actually matters

Never conclude that **proxies are always slower than weaving** or vice versa. Costs depend on implementation, pointcuts, dynamic guards, advice work, reflection, JIT, inlining, boxing, allocations, interceptor depth, and call frequency.

### 9.1. Simple cost model

```text
T_proxy_call ≈ T_dispatch_proxy
             + T_handler
             + T_delegation_or_reflection
             + T_target
             + T_advice_work

T_woven_call ≈ T_woven_dispatch_or_guard
             + T_target
             + T_advice_work

T_total_weaving ≈ T_build_or_load_weaving
               + sum(T_runtime_woven_calls)
```

This is a qualitative model. JIT optimizers can inline parts of proxy handlers/delegation or woven advice; dynamic matching and join point metadata can add runtime work. Build-time weaving shifts some cost into the build; LTW can affect class-loading/startup time. **The actual work inside advice** (I/O, logging, locking) typically outweighs dispatch overhead.

### 9.2. Designing a fair benchmark

1. Use the exact same business task, JDK/JVM flags, machine, and data.
2. Measure at least three variants: **direct target**, **target via proxy**, **target with woven advice**. When evaluating combined usage, add **proxy + woven**.
3. Keep advice content identical. If the proxy variant prints to console while the woven variant does not, the benchmark does not compare interception overhead.
4. Never print to console inside the measured loop; use JMH or a proper harness with warmup, multiple iterations/forks, and dead-code elimination prevention.
5. Measure creation/class-load/build overhead separately from steady-state call latency/throughput; track allocations, GC, and tail latency where relevant.
6. Test proxy calls, direct target calls, self-invocation, dynamic condition true/false, method count, and realistic concurrency.
7. Read profiler output and bytecode when differences appear; do not extrapolate from one microbenchmark number to every system.

The `System.out.println` lines in the two experiments serve solely as **semantic traces**, not benchmark code. One trace printing more lines does not prove its mechanism has higher pure dispatch cost.

## 10. Deployment and debugging

### 10.1. Signs a proxy is not being invoked

- The object passed to the caller is the **raw target**, not the proxy.
- A method is called internally via `this` inside a proxy architecture delegating to a separate target.
- The method is not exposed on the JDK dynamic proxy's interface, or the interceptor restricts methods.
- A proxy subclass cannot override the method (e.g., `final`/`private`), or calls bypass the override.
- The handler intercepted the call yet a branch or config chose **not to run** advice.

Inspect the actual runtime object type at the caller, `Proxy.isProxyClass(...)` for JDK proxies, `Proxy.getInvocationHandler(...)` where applicable, and set breakpoints in `InvocationHandler.invoke`. For class-based proxies, use the inspection utilities of the proxy library in use.

### 10.2. Signs weaving did not apply

- Target class was excluded from weaver inputs/`-inpath`/include scope.
- Pointcut mismatched signature, package, overload, or `call` vs. `execution`.
- Running classes from an **unwoven** output directory or stale JAR on the classpath.
- LTW agent did not initialize in time or the class loaded via an unconfigured loader.
- Advice has a dynamic condition evaluating to false on the current run.
- Incompatible JDK, bytecode, and weaver versions; compilation/weaving emitted warnings or errors.

With AspectJ, enable `-showWeaveInfo` and inspect bytecode:

```bash
javap -classpath out-java -c -p demo.Target
javap -classpath out-woven -c -p demo.Target
```

Use a debugger with breakpoints in the handler, inside `TraceAspect.aj` advice, and inside `Target.outer/inner`. Stepping into synthetic helpers reflects post-weaving structure; source breakpoints and trace logs help reconstruct the execution path.

## 11. Common misconceptions

**“Every AOP mechanism intercepts self-invocation identically.”** False. A delegating JDK proxy does not automatically catch internal calls on the target; subclass proxies and bytecode weaving have distinct mechanics that must be analyzed along the dispatch path.

**“Using a proxy modifies the target method's bytecode.”** Not necessarily. A JDK dynamic proxy generates a proxy class at runtime and invokes a handler while leaving the target class untouched in the example.

**“Weaving is just creating a hidden proxy.”** Technically inaccurate: CTW/Binary/LTW can modify bytecode directly at join point shadows, including execution bodies or field accesses that interface wrappers cannot provide.

**“Direct target calls are always intercepted by advice.”** Only when the target is actually woven at a matching join point. Having an aspect on the classpath is not enough.

**“`call` and `execution` are equivalent.”** No. `call` sits at the caller; `execution` sits at the callee; weaving scope and selection rules differ.

**“All subclass proxies skip self-invocation.”** Cannot be generalized; inspect which instance runs the code, override mechanics, and whether the proxy delegates to a separate target.

**“Final/private methods can never use AOP.”** False across AOP as a whole: subclass overrides and bytecode weaving have different capabilities and constraints.

**“If two interceptors exist, surely only one runs.”** When both proxy and weaving intercept an action, both can run; multiple advice also introduce ordering and cumulative side effects.

**“Performance bugs show up in stdout counts.”** Console output only helps analyze calls, not measure overhead; use a proper benchmark.

**“Replacing target with a proxy at one factory site covers every call.”** Not guaranteed: other target references, callbacks, reflection, internal calls, or unproxied instantiation paths may remain.

## 12. Capstone completion criteria

Verify that you can explain and demonstrate:

- **Diagrams:** proxy handler sits at the caller boundary, `execution` weaving sits in the method body; explain call site vs. execution site.
- **Java 17 experiment:** run `Main.java` with `javac` to reproduce section 3 stdout and the self-invocation behavior.
- **Weaving experiment:** use `ajc` to weave `TraceAspect.aj` and reproduce section 4 stdout, including direct target calls.
- **Prediction table:** explain all six scenarios in section 6 rather than memorizing log lines.
- **Exceptions:** know that reflection handlers unwrap `InvocationTargetException`, while `around` uses `proceed` to control return/throw paths.
- **Limitations:** distinguish JDK interface proxies, subclass proxies, CTW/binary/LTW, and class loaders.
- **Operations:** know how to inspect woven class artifacts, weave info, breakpoints, and avoid unintended double interception.
- **Selection:** choose a mechanism based on required join point coverage, caller control, toolchain, semantics, tests, and measured overhead.

**Conclusion:** proxies intercept calls **passing through an intermediary object**; weaving embeds advice at **selected and transformed code locations**. These two paths explain differences in direct calls, self-invocation, join point types, and applicability scope. The surest understanding comes from running the same program under both configurations and verifying execution paths via stdout, debugger, and bytecode—rather than treating proxies and weaving as interchangeable names.

## References

- Java SE 17: `java.lang.reflect.Proxy` — https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Proxy.html
- Java SE 17: `java.lang.reflect.InvocationHandler` — https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/InvocationHandler.html
- Java SE 17: `java.lang.reflect.Method.invoke` — https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Method.html
- AspectJ Programming Guide — join points, `call`, and `execution`: https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html
- AspectJ Development Guide — `ajc` and weaving modes: https://eclipse.dev/aspectj/doc/latest/devguide/ajc.html
- AspectJ Load-Time Weaving — https://eclipse.dev/aspectj/doc/latest/devguide/ltw.html