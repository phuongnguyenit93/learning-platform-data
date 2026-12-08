# Diagnosing When Calls Fail to Trigger Advice in Proxy-Based AOP

In **proxy-based AOP**, advice only has a chance to run when **a call actually crosses an appropriate proxy boundary**, the interception mechanism receives the method, selection conditions match, and control flow reaches that advice. When a program performs business logic correctly yet no `before` or `after` log appears, we **cannot immediately conclude “AOP is broken.”** Perhaps the caller holds the original target, an internal call skips the proxy, the pointcut selects the wrong signature, the interceptor is disabled, an outer around advice returns early, or the advice runs only on the success branch while the business method threw an error.

This lesson builds an **outside-in diagnostic methodology**, distinguishing causes of “advice did not trigger” and how to verify them with Java 17. Examples focus on **Aspect-Oriented Programming (AOP) in general**; Java dynamic proxies serve as a standalone runnable illustration. Support for intercepting method calls, method executions, `private`/`final`/`static` methods, precedence order, and proxy implementation details can vary by tool.

## 1. Before Fixing: Identify What Actually “Did Not Run”

The phrase “advice didn't run” easily lumps together very different phenomena:

1. **Never crossed the proxy:** the caller went straight to the target, so the handler/interceptor never had a chance to receive the call.
2. **Crossed the proxy yet unselected:** the handler received the method, yet the pointcut or method filter returned false.
3. **Crossed the proxy and matched signature yet wrong context:** arguments, target, calling object, or runtime state failed dynamic conditions.
4. **Advice exists yet never reached:** an outer layer returned, threw, or short-circuited before invoking the continuation.
5. **Merely confused timing or advice kind:** `after returning` does not run on exceptions; `after throwing` does not run on the success branch.
6. **Advice ran yet observer missed it:** log level disabled, async logger delayed, traces sampled out, wrong search window, or logger failed.
7. **Stale artifact/configuration version:** the JVM is running an older proxy/handler or class loader rather than the newly built configuration.
8. **Misplaced expectations about proxy scope:** JDK interface proxies do not automatically turn every execution point inside the target object into an interceptable join point.

Rather than tweaking pointcuts at random, verify each layer with a **temporary, data-safe diagnostic signal**, working from the external call to the advice and target.

## 2. Diagnostic Decision Tree

~~~text
Start: Was the business method called?
          |
          v
Which object is the caller invoking?
          |
          +-- original target -----> bypassed proxy -> fix reference path
          |
          +-- proxy
                 |
                 v
      Did the handler receive the invocation?
                 |
                 +-- no ----------> wrong proxy/interface/classloader/
                 |                  method kind or dispatch path
                 |
                 +-- yes
                        |
                        v
             Did pointcut / filter match?
                        |
                        +-- no ---> check name, overload, declaring
                        |           type, annotation, call/execution
                        |
                        +-- yes
                               |
                               v
                   Are runtime conditions true?
                               |
                               +-- no ---> args/target/context/flag
                               |
                               +-- yes
                                      |
                                      v
                          Was control passed to advice?
                                      |
                                      +-- no ---> precedence, short-circuit,
                                      |           error branch, interceptor order
                                      |
                                      +-- yes
                                             |
                                             v
                          Did advice emit a signal?
                                             |
                                             +-- no ---> logger, sampling,
                                             |           async exporter
                                             |
                                             +-- yes --> check sink/traces
~~~

This is a conceptual tree. Some mechanisms combine pointcuts and handlers across multiple phases; map these steps to the real pipeline rather than forcing every tool to have the exact same functions shown in the diagram.

**A crucial sign:** if the target prints `BUSINESS` while the handler never prints `PROXY received`, the bug is not inside the statements of the advice. First inspect **which object is called** and the interception scope.

## 3. Distinguishing Target, Proxy, and the Caller's Actual Reference

In the common model:

~~~text
Client -> Proxy -> Interceptor/handler -> Target
~~~

The proxy is the **intermediary object**. The target is the **business object**. Both can implement the same interface yet **have different identities**. A caller can hold a proxy reference or the raw target; only the first reliably crosses this proxy boundary.

Pseudocode example:

~~~java
Task original = new TaskImpl();
Task wrapped = createProxy(original);

wrapped.execute("A");  // Through proxy: has chance to trigger advice.
original.execute("B"); // Straight to target: bypasses proxy advice.
~~~

This is an illustrative snippet, not a standalone program; `Task`, `TaskImpl`, and `createProxy` must be declared accordingly.

### 3.1 Do Not Rely Only on Declared Variable Types

Two `Task` variables can point to different runtime objects. Inspect **the reference used at the call site**. With Java dynamic proxies, `Proxy.isProxyClass(object.getClass())` can help confirm whether an object is a JDK dynamic proxy; returning false **does not prove** the object is not a proxy from another mechanism (such as a subclass proxy).

When debugging in production, do not blindly print `object.toString()`: a proxy's `toString` may itself be intercepted and cause recursion; a target's `toString` may leak secrets. Bounded technical info such as classifying “proxy/target” and the traversed operation name is usually sufficient.

### 3.2 A Proxy May Have Been Created Yet Never Used

A common wiring mistake:

~~~text
create target
create proxy wrapping target
store target in client
discard or never use proxy
~~~

Build/config says “proxy enabled,” yet callers invoke the original object. To fix, inspect where the object is instantiated, where it is passed or assigned to other components, and **which object is actually returned** after initialization. If a mandatory policy is required, do not hand raw target references to callers that might bypass it.

## 4. Self-Invocation: Calling From the Target Into Itself

A particularly important case:

~~~java
class Handler {
    void outer() {
        inner();
    }

    void inner() {
        // Business logic
    }
}
~~~

This is an illustrative snippet. Suppose the proxy **delegates to a separate target instance**:

1. Client calls `proxy.outer()`.
2. Proxy intercepts `outer` and forwards to `target.outer()`.
3. Inside `target.outer()`, calling `inner()` is normally `this.inner()` on the **target**, bypassing `proxy`.
4. If advice is attached only at the proxy for `inner`, the internal call may **not trigger advice**.

Diagram:

~~~text
Client --outer()--> Proxy --outer()--> Target.outer()
                                       |
                                       +--this.inner()--> Target.inner()
                                                           (does not return to proxy)
~~~

This bug is often mistaken for “pointcut `inner` didn't match.” In reality, **there may be no proxy-invocation join point for `inner`** on this execution path.

**Do not absolutize self-invocation for all proxies.** A proxy created via subclassing that executes methods on the derived instance itself can have virtual dispatch to overrides, differing from delegating to a separate target. Moreover, a weaver transforming bytecode at method execution can observe points a proxy cannot see. Always verify the proxy model and `this` boundaries of the exact tool in use.

### 4.1 Architectural Fixes

- Move the responsibility needing advice into a **component invoked through its own proxy**, if layering fits the domain.
- Ensure callers go through a **managed proxy reference** instead of invoking the target directly.
- If the model allows, route internal calls through an explicit intermediary reference, while avoiding circular dependencies or leaking the raw object.
- For mandatory points that cannot cross a proxy, consider a **suitable weaving mechanism** or enforce business invariants where they do not depend on proxy advice.
- Do not force self-invocation back through the proxy via obscure hidden tricks that hurt readability, especially for security policies; prefer explicit design boundaries.

## 5. Handler Receives Call Yet Pointcut Does Not Match

Once there is evidence `InvocationHandler` received the invocation, the next step is **evaluating the exact method and matching rules**.

Common causes:

| Cause | Example | How to Verify |
| --- | --- | --- |
| Wrong method name | Selecting `save` when actual call is `store` | Compare actual method name, do not guess from endpoint |
| Different overload | `save(String)` vs. `save(Object)` | Check parameter types and descriptor |
| Wrong declaring type | Handler receives interface `Method`, filter checks implementation class | Inspect `method.getDeclaringClass()` and target runtime class separately |
| Wrong join-point kind | Pointcut describes execution while mechanism only intercepts proxy calls | Verify supported model |
| Annotation not where read | Annotation placed on implementation, code checks interface `Method` | Read metadata from the right method; do not assume method annotations inherit |
| Package/type selection too narrow | Target class outside declared group | Check structural scope |
| Regex/expression unexpected | Name pattern misses suffixes, overloads, or generated classes | Write tests for matched/unmatched point sets |
| Dynamic type differs from declared type | Interface variable holds a different implementation | Distinguish static `Method` from `target.getClass()` |
| Generic erasure/bridge | Post-compile descriptor differs from generic parameter seen in source | Verify matching rules and synthetic/bridge handling |
| Intentional exclusion | Filter excludes generated methods/infrastructure namespaces | Check documented exclusion lists |

### 5.1 Interface `Method` vs. Implementation `Method`

In **JDK dynamic proxies**, the handler typically receives the `Method` declared on the **proxy interface**; it is not automatically the `Method` declared by the implementation class. If a condition is written as:

~~~java
if (method.getDeclaringClass() == RealService.class) {
    // May fail to match when method comes from interface.
}
~~~

This is an illustrative snippet assuming `RealService` exists. For `interfaceService.run()` through a JDK proxy, `method.getDeclaringClass()` typically returns the interface declaring `run`. Direct comparison with `RealService.class` evaluates to false even when the target object is a `RealService`.

A sounder diagnostic strategy is **reading both** pieces of info:
- `method.getDeclaringClass()` tells the declaring source of `Method`.
- `target.getClass()` tells the runtime class of the target held by the handler.
- If the concrete implementation method is needed, look it up by name/parameter types on the appropriate class, accounting for overrides, visibility, bridges, and metadata.

### 5.2 Annotations Do Not Always Appear Where Expected

An annotation placed on an **interface method** does not automatically appear when inspecting an implementation `Method`, and vice versa. Java's `@Inherited` has inheritance semantics only for **class declarations**, not making method/parameter annotations inherit like class annotations.

If a pointcut depends on annotations:
1. Determine whether metadata sits on the interface, base class, implementation, or parameter.
2. Determine which `Method` the proxy handler/weaver inspects.
3. Check retention and runtime visibility.
4. Check override/bridge handling if present.
5. Add tests for both a positive match case and a non-matching case.

Do not widen a pointcut to “match everything” to hide an annotation mistake; that can trigger advice in unintended places.

## 6. Limits by Proxy Kind: Interface, Subclass, and Special Methods

**JDK dynamic proxy** is a proxy based on one or more interfaces. It receives calls to matching interface methods via `InvocationHandler`; it **does not automatically subclass an arbitrary concrete class**.

Diagnostic constraints:

- **Methods existing only on the implementation**, not exposed on the proxy interface: callers cannot call them directly through the interface reference as interface methods.
- **`private` methods:** not public instance interface methods for JDK dynamic proxy to intercept in the usual way.
- **`static` methods:** called on a class, not dispatched through a proxy object instance in that sense.
- **Constructors:** calling `new Target()` does not automatically trigger a JDK proxy handler.
- **`final` classes:** can still serve as the underlying target of a JDK interface proxy if implementing a suitable interface; `final` blocks **subclassing**, not **interface delegation** by default.
- **`final` methods:** restrict overriding in subclass proxies; yet a standalone interface proxy can still **forward** an interface call to a final implementation method if compatible.
- **Interface default methods:** dispatch and handling can depend on how the handler performs forwarding; verify separately.
- **`equals`/`hashCode`/`toString`:** these methods can be dispatched to the JDK `InvocationHandler`, yet advice filters may intentionally exclude them.

A **subclass-based** proxy faces different constraints for `final`, `private`, visibility, module boundaries, and internal dispatch. Therefore diagnosis must begin with **“what kind of proxy is this?”**, not a blanket rule that no final method can ever use AOP.

## 7. Runtime Conditions Fail Even When Signatures Match

A point can pass structural selectors yet still fail context conditions:

- Actual `args` differ from expected values.
- Target runtime type falls outside the condition's selected group.
- Filter is enabled only for a tenant/environment/feature flag currently off.
- Context data bound to a thread is missing on the executing thread.
- Control-flow pointcut does not match the actual call path.
- A validator narrows scope after the handler accepted the call.
- Condition relies on a stale config snapshot or updates improperly published across threads.

Example:

~~~text
matchesStructure = method == "submit(String)"
matchesContext   = enabled AND level == CRITICAL

selected = matchesStructure AND matchesContext
~~~

This is **pseudocode**. Even when `submit` is called through the proxy, advice not running when `enabled=false` or `level != CRITICAL` is **by-design behavior**, not a weaving bug.

### 7.1 Inspecting Values Without Leaking Data

Do not blindly print full `args` for debugging; parameters can contain tokens, passwords, addresses, or private data. Instead, emit a minimal event:

~~~text
operation=submit
via_proxy=true
structural_match=true
runtime_match=false
reason=DISABLED
~~~

Do not log raw args, responses, or unredacted stack-trace messages without classification. Logging sensitive data in advice can create a worse security incident than the original activation bug.

### 7.2 Checking Enable/Disable Flags at the Right Time

If the proxy reads a flag once **at initialization** rather than per invocation, later config updates will not take effect. Conversely, a handler reading an `AtomicBoolean` or an immutable per-invocation snapshot can alter advice behavior without recreating the proxy.

Distinguish:
- **Is the new configuration value present in the config store?**
- **Has the current proxy read the new value yet?**
- **Does the current match condition use that snapshot?**

Do not conclude “reload succeeded” merely because the config file changed.

## 8. Outer Advice Short-Circuits or Another Branch Is Taken

Multiple proxies/interceptors can be nested:

~~~text
Caller
  |
  v
CacheInterceptor
  |
  v
AuthorizationInterceptor
  |
  v
MetricsInterceptor
  |
  v
Target
~~~

If `CacheInterceptor` returns a cached result **without forwarding**, `Authorization` and `Metrics` inside **may not run**. That is not a wrong pointcut on their part; **control flow never reached them**.

Other causes:
- Outer before-advice throws an error.
- Outer around-advice skips `proceed`.
- Retry interceptor proceeds only under certain conditions.
- Circuit breaker rejects before reaching target.
- Fallback returns early after an error at an earlier layer.
- Handler creates another adapter and routes to a pipeline lacking the expected advice.

### 8.1 After-Returning Is Not Finally

Consider illustrative code:

~~~text
before()
try:
    result = proceed()
    afterReturning(result)
    return result
catch error:
    afterThrowing(error)
    throw error
finally:
    afterFinally()
~~~

This is **pseudocode showing how a wrapper can be organized**, not a universal advice-ordering definition across all tools.

If the target throws an exception:
- Before may have run.
- `afterReturning` **does not run**, because there was no normal return.
- `afterThrowing` can run per contract.
- `finally` for entered scopes still runs.

Therefore “after advice didn't run” must clarify **after-returning, after-throwing, or finally**; a log placed solely on the success branch will not appear when the target fails.

### 8.2 How Does Precedence Place Advice?

The order of adding wrappers can differ from entry order. For example:

~~~text
chain = Target
chain = Metrics(chain)
chain = Cache(chain)

effective = Cache(Metrics(Target))
~~~

`Cache` was added **later** yet sits **outside**. On a cache hit, `Metrics` is skipped. Inspect the effective chain structure rather than inferring from filenames, definition order, or initialization order if the tool does not guarantee them.

## 9. Complete Java 17 Example: One Program, Five Causes

The following program uses a **JDK dynamic proxy** with:
- `WorkImpl` as target;
- `Work` as interface;
- proxy `InvocationHandler` printing **`PROXY received`** for every interface call;
- an illustrative pointcut selecting only `submit(String)`;
- `AtomicBoolean` as a dynamic runtime toggle enabling/disabling advice;
- target having `outer()` calling `submit()` **on itself**;
- direct call to target; success and exception branches.

Create a single file named `ProxyAdviceDiagnosticsDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicBoolean;

public class ProxyAdviceDiagnosticsDemo {
    interface Work {
        String submit(String id);
        String outer(String id);
        String status();
    }

    static final class WorkImpl implements Work {
        @Override
        public String submit(String id) {
            System.out.println("BODY submit " + id);
            if ("bad".equals(id)) {
                throw new IllegalArgumentException("invalid id");
            }
            return "saved:" + id;
        }

        @Override
        public String outer(String id) {
            System.out.println("BODY outer " + id);
            // this is target WorkImpl, not the proxy.
            return "outer>" + this.submit(id);
        }

        @Override
        public String status() {
            System.out.println("BODY status");
            return "OK";
        }
    }

    static Object callTarget(
            Work target, Method method, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException ex) {
            throw ex.getCause();
        }
    }

    static Work wrap(Work target, AtomicBoolean enabled) {
        return (Work) Proxy.newProxyInstance(
                Work.class.getClassLoader(),
                new Class<?>[] { Work.class },
                (proxy, method, args) -> {
                    Object[] values =
                            args == null ? new Object[0] : args;

                    // Object methods have their own contract.
                    if (method.getDeclaringClass() == Object.class) {
                        return switch (method.getName()) {
                            case "toString" -> "WorkProxy";
                            case "hashCode" -> System.identityHashCode(proxy);
                            case "equals" -> proxy == values[0];
                            default -> throw new UnsupportedOperationException();
                        };
                    }

                    System.out.println(
                            "PROXY received " + method.getName());

                    boolean matches =
                            method.getName().equals("submit")
                            && Arrays.equals(method.getParameterTypes(),
                                    new Class<?>[] { String.class });

                    if (!matches) {
                        System.out.println("POINTCUT no match");
                        return callTarget(target, method, values);
                    }

                    if (!enabled.get()) {
                        System.out.println("ADVICE disabled");
                        return callTarget(target, method, values);
                    }

                    System.out.println("ADVICE before submit");
                    try {
                        Object result =
                                callTarget(target, method, values);
                        System.out.println("ADVICE after submit");
                        return result;
                    } catch (Throwable error) {
                        System.out.println("ADVICE error "
                                + error.getClass().getSimpleName());
                        throw error;
                    }
                });
    }

    public static void main(String[] args) {
        WorkImpl original = new WorkImpl();
        AtomicBoolean enabled = new AtomicBoolean(true);
        Work proxy = wrap(original, enabled);

        System.out.println("PROXY_CLASS "
                + Proxy.isProxyClass(proxy.getClass()));

        System.out.println("CASE through-proxy");
        System.out.println("RESULT " + proxy.submit("A"));

        System.out.println("CASE direct-target");
        System.out.println("RESULT " + original.submit("B"));

        System.out.println("CASE self-invocation");
        System.out.println("RESULT " + proxy.outer("C"));

        System.out.println("CASE nonmatching-method");
        System.out.println("RESULT " + proxy.status());

        enabled.set(false);
        System.out.println("CASE dynamic-disabled");
        System.out.println("RESULT " + proxy.submit("D"));

        enabled.set(true);
        System.out.println("CASE business-failure");
        try {
            proxy.submit("bad");
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER " + error.getMessage());
        }
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac ProxyAdviceDiagnosticsDemo.java
java ProxyAdviceDiagnosticsDemo
~~~

Stdout per program logic:

~~~text
PROXY_CLASS true
CASE through-proxy
PROXY received submit
ADVICE before submit
BODY submit A
ADVICE after submit
RESULT saved:A
CASE direct-target
BODY submit B
RESULT saved:B
CASE self-invocation
PROXY received outer
POINTCUT no match
BODY outer C
BODY submit C
RESULT outer>saved:C
CASE nonmatching-method
PROXY received status
POINTCUT no match
BODY status
RESULT OK
CASE dynamic-disabled
PROXY received submit
ADVICE disabled
BODY submit D
RESULT saved:D
CASE business-failure
PROXY received submit
ADVICE before submit
BODY submit bad
ADVICE error IllegalArgumentException
CALLER invalid id
~~~

### 9.1 Reading Output as Diagnostic Evidence

| Case | Saw `PROXY received`? | Selection condition | Advice ran? | Conclusion |
| --- | --- | --- | --- | --- |
| `through-proxy` | Yes, for submit | Matched and enabled | Yes, before/after | Normal path |
| `direct-target` | No | Never evaluated at proxy | No | Proxy bypass |
| `self-invocation` | Yes for outer; **no for inner submit** | Outer did not match | No for internal submit | Self-invocation on target |
| `nonmatching-method` | Yes, for status | Wrong name/signature | No | Pointcut/filter excluded method |
| `dynamic-disabled` | Yes, for submit | Matched yet flag false | No; only disabled marker | Runtime condition excluded advice |
| `business-failure` | Yes, for submit | Matched and enabled | Before and error; no after-success | Exception branch |

**Separate three kinds of evidence:** `PROXY received` proves the handler received the call; `POINTCUT no match` proves structural exclusion; `ADVICE disabled` proves dynamic exclusion. Missing `PROXY received` in `direct-target` indicates **the call path bypassed the proxy**, not that the pointcut failed to match.

### 9.2 What Does the Program Simulate and What Does It Not?

- **Yes:** a real working interface proxy on JDK 17, real target methods, reflection, signature matching, runtime flags, result/exception forwarding.
- **No:** a standard pointcut language across platforms or bytecode weaving into classes.
- **No:** method-execution join points across all AOP tools; this is a call passing through a JDK dynamic proxy.
- **No:** production authorization or transactions. `ADVICE` lines are test signals, not security walls.
- **No:** guaranteeing debug logs can print all arguments. Code prints fake IDs solely for illustration; with real sensitive data, never log raw args or raw error messages.
- **No:** covering every subclass proxy scenario, since final `WorkImpl` can still be wrapped by an interface proxy here.

### 9.3 Explaining Reflection Exceptions

In `callTarget`, `Method.invoke` wraps errors thrown from the method body in `InvocationTargetException`. Without unwrapping, the caller and the handler's error branch can see a **different exception type** from the business contract. The example uses `throw ex.getCause()` to propagate the original `IllegalArgumentException`. When using JDK dynamic proxies, checked exceptions not declared on the interface may also be wrapped in `UndeclaredThrowableException`; respect method contracts.

## 10. Diagnosing “Handler Received Call Yet No Advice Logs”

In some systems, calls pass through multiple handler layers:

~~~text
Proxy
  |
  v
Invocation dispatcher
  |
  v
Pointcut matcher
  |
  v
Runtime condition
  |
  v
Advice chain
  |
  v
Target
~~~

If only events from the dispatcher appear, evaluate in sequence:
1. Did the matcher receive **the right `Method`**?
2. Does the method share a name yet have a different overload?
3. Is this an interface method or implementation method? Are annotations in the right place?
4. Did target/this/args/control-flow conditions evaluate to false?
5. Was the interceptor disabled via config/sampling?
6. Did another wrapper short-circuit?
7. Is the advice **before**, **after-returning**, **after-throwing**, or **finally**?
8. Is the logger working and checked in the right place?

To pinpoint clearly, emit events with finite reason codes:

~~~text
invocation-received
selection=STRUCTURE_FALSE
selection=CONTEXT_FALSE
selection=ENABLED
proceed-called
advice-enter
advice-success
advice-error
advice-finally
~~~

These labels are **a suggested diagnostic schema**, not a universal API. Only emit labels appropriate in cost and security constraints.

### 10.1 Do Not Rely Only on Logs to Conclude Advice Did Not Run

Advice may have run while the logger level suppresses output, traces are sampled out, or events go through an async exporter. In a synchronous test environment, temporarily use **counters** or an in-memory event list to assert counts and order, separating “did not run” from “ran yet log unseen.”

Do not include private data in diagnostic traces. Remove or lower instrumentation after debugging to avoid overhead and data leaks.

## 11. After Changing Code/Config, the Bug Still Persists

**Changing advice source code does not guarantee the running proxy uses the new source.** Verify:
- Was the proxy/handler constructed **before** the configuration changed?
- Does the handler snapshot config at initialization or read dynamically per invocation?
- Are multiple instances or processes running different versions?
- Do callers use the new proxy object or retain an old reference?
- Did the runtime classpath/class loader load the wrong version of the interface or target?
- Does the system cache matchers/advice chains that were not refreshed on config change?
- Was the updated build actually deployed into the process serving the calls?

If a component only uses configuration fixed at startup, you may need to **recreate the proxy or redeploy**. If the JVM holds an old class definition, replacing a JAR on disk does not replace already-loaded classes. Conversely, if advice is already attached and reads a dynamic flag, behavior can change without creating a new proxy; `AtomicBoolean` in the demo illustrates that case.

## 12. Advanced Traps

### 12.1 Generic Erasure and Bridges

The Java compiler can emit bridge/synthetic methods to preserve generic dispatch. Scanning `Method[]` may show multiple methods, yet one cannot assume an AOP engine creates an execution join point or runs advice an extra time per bridge. If a matcher relies on declared/source types, check the active mechanism's rules for erased descriptors and bridges.

### 12.2 Default Methods, Object Methods, and Dispatch

JDK interface proxies receive `equals`, `hashCode`, and `toString` per `InvocationHandler` rules. If a pointcut selects only business methods, seeing no advice on `toString()` may be **intentional exclusion**. In the sample program, `Object` methods are handled by the handler before matching logic.

Never log `proxy.toString()` inside the `toString` handler: it can re-enter the handler and loop. Interface default methods must be forwarded with proper semantics if handling them; not every handler uses the same rules.

### 12.3 Multiple Class Loaders and Identical-Looking Objects

One loader can define its own copy of the same class/interface name; casting errors, module access issues, or proxies failing to see the right interface can occur. A runtime object created from a different class loader may not be an instance of the `Class` object the matcher uses even when printed names match. Compare **class identity**, not just class names.

### 12.4 Advice Loops and Recursion

If inside a handler you write:

~~~text
on proxy.method():
    log(proxy.toString())
    return proxy.method() // continues through the proxy itself
~~~

it will very likely re-enter the same handler. Proper forwarding usually targets the target or the **next** interceptor, not the current proxy unless reentrancy is intentionally supported. Adding breakpoints/events tracking **depth** helps spot recursion, though cap logs to avoid exhausting memory.

### 12.5 Errors Not Surfacing as Exceptions at the Expected Place

A method may return a `Future`, `CompletionStage`, or other task handle. `after-returning` advice on the handle-creating method can run **when the handle is returned**, before the async work completes. If the task fails later, the same synchronous `after-throwing` will not automatically catch the task's error unless advice is attached properly to async completion.

### 12.6 Advice Hidden by Logging Quirks

An unstable logger pattern can filter/mask lines, or an exporter can drop events under backpressure. To prove non-execution, prefer tests using **intercepted-invocation counters** rather than inferring from a single production log line.

## 13. Quick Troubleshooting Matrix

| Symptom | First Suspect | How to Verify | Remediation |
| --- | --- | --- | --- |
| Target runs yet handler stays silent | Proxy bypass | Check object reference at call site | Route calls through managed proxy |
| Proxy exists yet caller holds original | Target leak | Trace where references are allocated/assigned | Enforce standard entry path |
| Handler receives outer, misses inner | Self-invocation on target | Mark outer/inner and handler | Split boundaries or pick appropriate weaving |
| Handler receives method yet advice skips | Wrong pointcut/filter | Compare signature, declaring type, annotation | Fix selector accurately |
| Interface method misses annotation | Metadata placed on implementation | Inspect both `Method` objects | Define annotation resolution rules |
| Advice runs for overload A, misses B | Incomplete signature matching | Inspect parameter types and overloads | Add tests per overload |
| Runs when enabled=true, silent when false | Runtime condition | Measure config state at invocation | Document/design flag semantics |
| Before runs, after-success does not | Target threw error | Observe error/finally branches | Do not expect after-returning on errors |
| Inner advice skipped on cache hit | Outer short-circuit | Inspect effective interceptor chain | Place mandatory advice outside cache or equivalent protection |
| Private/static/constructor unintercepted | Beyond interface proxy capability | Classify method and proxy kinds | Choose appropriate weaving technique |
| Final method cannot be overridden | Using subclass proxy | Check `final` modifier | Switch to interface proxy or redesign if appropriate |
| Changed pointcut yet runtime unchanged | Stale handler/chain/cache | Check artifacts/config/loaders | Rebuild/recreate/redeploy per model |
| Log missing yet counter rises | Sink/level/sampling | Assert events in tests | Inspect telemetry pipeline |
| Advice runs multiple times | Nested proxies/retries/multiple join points | Count layers and invocations | Separate requests/attempts, resolve precedence |
| Fails only on async | Misplaced completion timing | Separate returned handle from completion | Hook into completion appropriately |

## 14. Practical Diagnostic Checklist

Follow in order to avoid overly broad changes:

- [ ] Note the **method to observe**, join-point kind, and expected outcome.
- [ ] Identify whether the **caller holds proxy or target** at the exact call site.
- [ ] Verify **proxy type** (interface, subclass, custom wrapper) and which methods it can intercept.
- [ ] Add safe markers confirming **the handler received the invocation**.
- [ ] If the handler did not receive it, inspect direct calls, self-invocation, factory/injection, loaders, and runtime versions.
- [ ] If the handler received it, compare exact signatures: method name, overloads, declaring class, parameter types, and annotations.
- [ ] Verify runtime conditions on args/target/context and enable/sampling flags.
- [ ] Inspect interceptor ordering and possible short-circuits/exceptions before advice.
- [ ] Distinguish before, after-success, after-error, and finally.
- [ ] Check log levels, exporters, sampling, and async queues before declaring advice unrun.
- [ ] Test proxied calls, direct calls, internal calls, overloads, nulls, exceptions, and async.
- [ ] Check security: never emit raw tokens/PII when adding diagnostic events.
- [ ] After fixing, write regression tests asserting **order**, **counts**, and **results/exceptions**.
- [ ] Verify mandatory policies (authorization/audit) do not rely solely on an easily bypassed proxy path.

## 15. Self-Check Questions

**Question 1.** Method `submit` runs business logic yet produces no handler logs. Can you conclude the pointcut is wrong?

**Answer:** Not yet. First verify the call crossed the proxy. If the target was called directly, the matcher was never evaluated.

**Question 2.** Client calls `proxy.outer()`, inside which `target.outer()` calls `this.inner()`. With a separate-delegation proxy, why might `inner`'s advice not run?

**Answer:** The internal call occurs on the target without going back through the proxy; this is a call-path issue. A subtype-based proxy can dispatch differently, so avoid mechanical generalizations.

**Question 3.** Handler receives an interface `Method`, while the pointcut checks `method.getDeclaringClass() == Impl.class`. What happens?

**Answer:** It can evaluate to false because `Method` in a JDK dynamic proxy is typically declared on the interface. Separate the declared method from the target runtime class.

**Question 4.** Handler receives `submit`, pointcut matches, yet advice stays silent when the flag is false. Is weaving broken?

**Answer:** Not necessarily; dynamic conditions suppressed the advice per configuration.

**Question 5.** Before runs yet after-returning does not when target throws `IllegalArgumentException`. True or false?

**Answer:** True under after-returning semantics: there was no normal return. Observe the error/finally branches.

**Question 6.** A `Cache` outside `Authorization` returns a hit without proceeding. What is the concern?

**Answer:** The inner `Authorization` may not run. If every read must be authorized, this is a risk; place the guard at the right boundary.

**Question 7.** With JDK dynamic proxies, does a `final` target class automatically make proxying impossible?

**Answer:** No, when the proxy relies on interfaces implemented by the target; `final` mainly constrains subclass proxies.

**Question 8.** An advice log line is missing in production. How can you verify execution with minimal reliance on the logger?

**Answer:** Write tests with counters or an ordered event list at the handler/advice; inspect telemetry levels/sampling/exporters separately.

## 16. References

- [Java SE 17 – Dynamic Proxy](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Proxy.html): proxy classes, interfaces, `Object` methods, and runtime dispatch.
- [Java SE 17 – InvocationHandler](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/InvocationHandler.html): handler contract, `Method`, `args`, exceptions, and `Object` methods.
- [Java SE 17 – Method.invoke](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Method.html#invoke(java.lang.Object,java.lang.Object...)): reflection invocation and `InvocationTargetException`.
- [Java SE 17 – AtomicBoolean](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicBoolean.html): dynamically toggled flag with cross-thread visibility.
- [Java Language Specification – Annotations](https://docs.oracle.com/javase/specs/jls/se17/html/jls-9.html#jls-9.6.4.3): semantics of `@Inherited` and annotation inheritance limits.

**Takeaway:** to diagnose **“call did not trigger advice,”** walk through **caller reference → proxy → handler → pointcut → runtime condition → advice chain → log sink**. If one layer is skipped, inner layers cannot run on their own. Proper fixes rely on **evidence of the execution path and interception scope**, not merely adding `println` inside advice that may never be called.
