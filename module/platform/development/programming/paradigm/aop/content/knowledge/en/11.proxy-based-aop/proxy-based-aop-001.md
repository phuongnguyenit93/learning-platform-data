# The Intermediary Object Model for Receiving and Forwarding Calls in Proxy-Based AOP

A **proxy** is an intermediary object sitting between the **caller/client** and the **target/real subject**. The caller makes a call through the proxy; the proxy has the opportunity to observe, inspect, measure, change how dispatch happens, or decide whether to **forward the call** to the target. This is one way to organize cross-cutting behavior in **Aspect-Oriented Programming (AOP)** without forcing business methods to directly contain logging, authorization, or timing code.

Core idea:

~~~text
Caller
  |
  | call through an interface/contract
  v
Proxy (intermediary object)
  |-- before: record/check/measure start time
  |-- choose to proceed or short-circuit
  |
  +---- if proceeding ----> Target (business object)
  |                             |
  |<--- result or exception ----+
  |
  |-- after-success / after-error / finally
  v
Caller receives result or exception
~~~

**A proxy does not necessarily have the same object identity as the target.** Both sides can implement the same interface while having different runtime classes/identities. On the other hand, **the fact that a method is called through a proxy** does not automatically guarantee that every join point inside the target body is intercepted: the exact scope depends on the proxy model, which methods can be intercepted, and the actual call path.

This article focuses on AOP in general: the call-receiving and forwarding model, the relationship between proxy and target, lifecycle, advice, pointcuts, cases without forwarding, and contract-preservation principles. The Java 17 example uses **JDK dynamic proxy** for standalone execution, while making clear that this is only **an illustrative implementation**, not the syntax or default capability of every AOP system.

## 1. Roles in the Proxy Model

A common proxy architecture has four roles:

| Role | Responsibility | What to watch out for |
| --- | --- | --- |
| **Caller/client** | Holds a reference to a callable object | May not know whether that reference points to a proxy |
| **Contract/interface** | Specifies methods, parameter/return types, and obligations | The proxy must satisfy the observable contract |
| **Proxy** | Receives calls, executes interception logic, forwards or handles alternatively | May have state, policies, caches, interceptor ordering |
| **Target/real subject** | Executes the actual business logic | May be pre-created, lazily created, pooled, or swapped by configuration |

A proxy is usually **substitutable** for the target from the perspective of methods belonging to the published interface contract. However, that does not mean every behavior such as `getClass()`, `==`, identity hash code, serialization, or methods outside the interface is identical.

**Forwarding (delegation/forwarding)** is the act of the proxy calling the target or a subsequent handler/interceptor. A proxy can have before/after logic, but it can also return cached data, reject with an exception, or dispatch to another target if the contract permits.

### 1.1 Proxy Sits at the Call Boundary, Not Selected by Name

If the caller has an interface-typed variable:

~~~java
Catalog catalog = obtainCatalog();
int price = catalog.price(10);
~~~

This is an **illustrative code snippet**; `obtainCatalog` is assumed to exist. `catalog` may reference a `CatalogImpl` directly or a proxy that also implements `Catalog`. In both cases, caller-side code uses the same `price(10)` call, but the proxy case also passes through the interception layer.

Conversely, if the caller still holds a reference to the original target and calls the target directly, that call can **bypass the proxy**. Controlling reference paths and where objects are provided to clients is therefore just as important as the handler logic itself.

## 2. End-to-End Flow of a Call

Suppose `service.execute("A")` is called through a proxy and the advice only records status.

**Step 1 — the caller initiates the call.** The JVM dispatches the call to the proxy object according to the interface or proxy type.

**Step 2 — the proxy receives information.** Depending on the mechanism, the proxy may know the `Method`, the `args` array, the proxy object itself, the target, metadata, and other context. This is not necessarily all the information a weaver at a method-execution join point could receive.

**Step 3 — select interception logic.** The proxy may match the method, policy configuration, or an interceptor/advice chain. If the mechanism has pointcuts, only matching points/call types receive the corresponding advice.

**Step 4 — pre-processing.** For example, recording start metrics, validating inputs, or checking permissions before side effects.

**Step 5 — forward or do not forward.** If forwarding, the proxy calls the target or the next interceptor. If short-circuiting, the target does not run through this path.

**Step 6 — receive result/error.** Forwarding returns a result or throws an exception; the proxy may observe, transform according to contract, or leave it unchanged.

**Step 7 — finish and return to the caller.** The proxy must preserve the return type, exception contract, result, side effects, and appropriate cleanup.

~~~text
Invocation
   |
   v
Proxy handler
   |
   +--> Method/args/context
   |
   +--> Before advice
   |
   +--> Decision?
            |
        +---+---+
        |       |
      proceed  skip
        |       |
        v       v
      Target    cached result / policy exception
        |       |
        +---+---+
            |
            v
      After/error/finally
            |
            v
      Return or throw
~~~

That is a **semantic diagram**; a proxy mechanism may forward via reflection, direct calls, method handles, or generated code, without being forced to use the same specific functions.

### 2.1 Points That Must Be Preserved

“Receiving a call and forwarding it” is not just calling a method with the same name. The proxy must account for:

- **Correct method and overload**: name, declared parameter types, call variant, and dispatch path.
- **Correct parameter order/values**: `Object[]`, null, boxing/unboxing, varargs.
- **Correct target object**: the instance appropriate for the operation and current state.
- **Correct result**: return type, nullability, generic contract, business meaning.
- **Correct exception**: original error propagated or converted by policy, not silently swallowed.
- **Side effects**: do not skip data writes, event emissions, or mandatory authorization.
- **Resources**: cleanup and transaction state must not leak.
- **Traceability**: record request/attempt counts, cache hits, and errors to the right unit.

## 3. How Does a Proxy Relate to AOP?

In AOP, a **join point** is a point in a program where interception can occur; a **pointcut** is a set of conditions selecting points; **advice** is cross-cutting behavior. A proxy is **one technique for applying part of those ideas** across a **call boundary**.

Intent example:

~~~text
Pointcut concept:
  calls through proxy to Catalog.price(int)

Before:
  emit bounded event "price.query"

Proceed:
  forward to underlying Catalog

After-success:
  record completion

After-error:
  record error category; preserve original exception
~~~

This is **pseudocode**, not universal syntax. A Java dynamic proxy does not inherently understand a pointcut language; the programmer must write method selection logic or integrate a matcher from a separate AOP tool.

### 3.1 Call Join Points and Execution Join Points Differ

In some AOP systems, a **method call** is the point where the call is issued on the caller side, whereas a **method execution** is when the method body itself is running. A proxy sitting at a call boundary **does not automatically become a global method-execution weaver**.

If the target is called directly, the method body still executes, yet the proxy handler may **have no knowledge of that call**. A system that transforms bytecode directly at execution points can observe different paths than a system using only proxies.

Do not say “proxy-based AOP weaves into every method execution.” In proxy-based AOP, you must identify **which paths go through the proxy**, which methods can be intercepted, and exceptions such as self-invocation.

### 3.2 Static Structural Matching vs. Runtime Checks

If a pointcut needs to select the `price(int)` method, the proxy can check `Method.getName()` along with `getParameterTypes()`; name alone is insufficient when overloads exist. After structural matching, `args` or the runtime target can be used as dynamic conditions.

~~~text
selected(invocation) =
   matchingSignature
   AND matchingProxyBoundary
   AND optionalRuntimeCondition
~~~

**Binding** a parameter for advice does not mean that parameter was used to **filter** the pointcut. Reading `args[0]` and deciding `args[0] > 0` are two separate operations.

## 4. Proxy Types and Forwarding Strategies

### 4.1 Interface-Based Proxy

Caller and proxy work through an interface. In Java, a **JDK dynamic proxy** generates a runtime class implementing the specified interfaces and dispatches calls through an `InvocationHandler`.

Advantages:
- Uses standard JDK APIs.
- Does not require modifying the target's class file.
- Easy to attach interceptors to methods present on the interface.
- Can choose the target at runtime or swap handlers by design.

Limitations:
- Only creates a proxy for the provided **interfaces**, not a subclass of an arbitrary concrete class.
- Methods not in the proxy interface do not automatically become callable through the proxy.
- Proxy identity/class differs from the target.
- `equals`, `hashCode`, `toString`, checked exceptions, and parameters/results must be handled carefully.

### 4.2 Subclass-Based Proxy

Some mechanisms generate a **subclass or derived class** of the target type to override eligible methods and forward through an interceptor. This can support calls not described by an interface, but is constrained by language/runtime rules: **final classes/methods, private/static methods, constructors, visibility, module access**, and code-generation capabilities.

One cannot assume a subclass proxy intercepts every internal call or every method: you must know how dispatch works and how the proxy holds/delegates to the target, especially if there are **two separate objects** or only one derived instance.

### 4.3 Static Proxy vs. Dynamic Proxy

**Static proxy:** wrapper code written or generated at build time, knowing specific interfaces/operations, forwarding via compiled calls.

**Dynamic proxy:** runtime generates a class or handler based on interfaces/types and configuration policies. Creation at runtime does not automatically mean the handler can change every pointcut instantaneously; the handler and interceptor chain may be fixed when the proxy is created.

### 4.4 Lazy, Remote, and Virtual Proxies

The intermediary model can also be used for:
- **Lazy initialization:** defer creating the target until first actually needed.
- **Remote proxy:** represents an object in another process/machine; forwarding may be a network request rather than a local method call.
- **Protection proxy:** checks permissions before calling the target.
- **Caching proxy:** returns results from cache when the contract allows.
- **Observability proxy:** metrics, tracing, data-bounded auditing.
- **Retry/fallback proxy:** coordinates multiple attempts, potentially skipping calls or calling multiple times; side effects must be controlled.

These proxy styles can be combined with AOP, but **not every Proxy Pattern is an AOP framework**. AOP emphasizes applying concerns to sets of join points according to rules; a proxy is an implementation mechanism that can serve that purpose.

## 5. Complete Java 17 Example: Receiving, Forwarding, and Preserving Errors

This example uses Java `Proxy` and `InvocationHandler`. It includes:
- A `Service` interface with `process` and `status`.
- A `ServiceImpl` target executing business logic.
- A proxy printing `ADVICE before`, forwarding the call, printing `ADVICE after` on success or `ADVICE error` when the target throws.
- A **direct** call to the target to compare with calling through the proxy.
- Handling of the three `Object` methods to avoid confusing proxy identity with target identity or causing recursion when logging.

Save everything as `ProxyForwardingDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class ProxyForwardingDemo {
    interface Service {
        String process(String id, int quantity);
        String status();
    }

    static final class ServiceImpl implements Service {
        @Override
        public String process(String id, int quantity) {
            System.out.println("TARGET process id=" + id
                    + " qty=" + quantity);
            if (quantity < 0) {
                throw new IllegalArgumentException("negative quantity");
            }
            return "ok:" + id + ":" + quantity;
        }

        @Override
        public String status() {
            System.out.println("TARGET status");
            return "READY";
        }
    }

    static Object invokeTarget(
            Service target, Method method, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    static Service wrap(Service target) {
        return (Service) Proxy.newProxyInstance(
                Service.class.getClassLoader(),
                new Class<?>[] { Service.class },
                (proxy, method, args) -> {
                    Object[] values =
                            args == null ? new Object[0] : args;

                    // Illustrative identity policy specific to the proxy.
                    if (method.getDeclaringClass() == Object.class) {
                        return switch (method.getName()) {
                            case "toString" -> "ServiceProxy";
                            case "hashCode" -> System.identityHashCode(proxy);
                            case "equals" -> proxy == values[0];
                            default -> throw new UnsupportedOperationException();
                        };
                    }

                    String operation = method.getName();
                    System.out.println("ADVICE before " + operation);

                    try {
                        Object result = invokeTarget(target, method, values);
                        System.out.println("ADVICE after " + operation
                                + " result=" + result);
                        return result;
                    } catch (Throwable error) {
                        System.out.println("ADVICE error " + operation
                                + " " + error.getClass().getSimpleName());
                        throw error;
                    }
                });
    }

    public static void main(String[] args) {
        ServiceImpl original = new ServiceImpl();
        Service proxy = wrap(original);

        System.out.println("META proxyClass="
                + Proxy.isProxyClass(proxy.getClass()));
        System.out.println("META sameTarget=" + (proxy == original));
        System.out.println("META toString=" + proxy);
        System.out.println("META equalsSelf=" + proxy.equals(proxy));
        System.out.println("META equalsTarget=" + proxy.equals(original));

        System.out.println("RESULT " + proxy.process("A", 2));

        try {
            proxy.process("B", -1);
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER " + error.getMessage());
        }

        System.out.println("DIRECT");
        System.out.println("RESULT " + original.process("C", 1));
        System.out.println("STATUS " + proxy.status());
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac ProxyForwardingDemo.java
java ProxyForwardingDemo
~~~

Deterministic stdout:

~~~text
META proxyClass=true
META sameTarget=false
META toString=ServiceProxy
META equalsSelf=true
META equalsTarget=false
ADVICE before process
TARGET process id=A qty=2
ADVICE after process result=ok:A:2
RESULT ok:A:2
ADVICE before process
TARGET process id=B qty=-1
ADVICE error process IllegalArgumentException
CALLER negative quantity
DIRECT
TARGET process id=C qty=1
RESULT ok:C:1
ADVICE before status
TARGET status
ADVICE after status result=READY
STATUS READY
~~~

### 5.1 Reading the Output Correctly

**`Proxy.isProxyClass(proxy.getClass())` returns true:** the intermediary object is a dynamic proxy class generated by the JVM for the selected interface; it is **not** the same object as `ServiceImpl`.

**`proxy == original` is false:** caller and target can see different runtime identities. The proxy needs a consistent policy for `equals`, `hashCode`, and `toString` if those methods are used in data structures, caching, or logs. The example deliberately uses **proxy identity** and a fixed `toString` name. A production proxy may choose another policy, but must preserve `equals`/`hashCode` invariants.

**`ADVICE before process` appears before `TARGET...`:** the call enters the handler, runs pre-logic, and then `invokeTarget` calls the target.

**When `quantity=-1`:** the target was called, printed one line, then threw `IllegalArgumentException`. `Method.invoke` wraps the business exception in `InvocationTargetException`; the code unwraps it to propagate the exact original error. The handler prints `ADVICE error` and does not print `ADVICE after` on success.

**`DIRECT` branch:** calling `original.process("C",1)` directly does not go through the proxy; only target logs appear, with no `ADVICE`.

**`status()`:** also resides on the proxy interface, so it is also intercepted by the handler. The demo sets no pointcut filter on method names, so every matching interface method enters the advice logic.

### 5.2 Limitations of the Program

- This is a **simulation of advice via dynamic proxy**, not bytecode weaving into the target, nor an implementation of a universal pointcut language.
- The handler **is called because the call goes through the proxy**; it does not automatically observe every execution join point in the JVM.
- The example does not verify user identity; `ADVICE` lines must not be turned into a real authorization mechanism.
- The code prints results to the console for illustration; in practice, **do not log raw args/results** if sensitive information is present.
- The handler rethrows the original exception via `throw error`. For **checked exceptions not declared by the interface**, Java dynamic proxy may wrap them in `UndeclaredThrowableException`; an appropriate exception contract must be designed.
- If primitive arguments or results are represented via `Object` in the proxy, valid boxing/unboxing must be ensured; `null` for a primitive type can cause a `NullPointerException` upon unboxing.
- The code does not handle caching, retries, or transactions; those concerns require separate contracts and testing.

## 6. Why Do Object Methods Need a Clear Policy?

Java's dynamic proxy can forward calls to `equals(Object)`, `hashCode()`, and `toString()` to the invocation handler, even if the business interface does not declare them. Thus:

~~~text
proxy.toString()  -> handler
proxy.hashCode()  -> handler
proxy.equals(x)   -> handler
~~~

If a handler naively uses `System.out.println(proxy)` on every call, printing may call `proxy.toString()`, causing the handler to re-enter itself and risking infinite recursion.

Decisions that must be clear:

- **Identity-based equality:** the proxy equals only itself.
- **Target-based equality:** if delegating `equals` to the target, check whether `target.equals(proxy)` produces the same result as `proxy.equals(target)`; symmetry and `hashCode` can break.
- **Stable hash code:** if using the proxy as a map key, hash code and equality must not change arbitrarily after adding/removing interceptors.
- **Safe toString:** avoid printing the target or args if secrets exist; a fixed string or redacted information is usually safer.

Java `==` always compares reference identity for objects, so rewriting `equals` cannot make `proxy == target` true.

## 7. Forwarding Calls Must Respect Dispatch and Types

### 7.1 Method and Overload

Checking `method.getName()` alone is not enough to distinguish:

~~~java
void send(String message);
void send(String message, int priority);
~~~

This is a **declaration snippet**, not a standalone program. If a policy wants to select the second overload, it must examine `method.getParameterTypes()` or an appropriate signature representation, rather than matching every method named `send`.

A dynamic proxy receives the `Method` associated with the interface, not necessarily the `Method` of the final implementation class. When annotations must be read, you must determine whether metadata is declared **on the interface or the target implementation**; method/parameter annotations are not automatically inherited the way class inheritance works.

### 7.2 Varargs, Null, and Generics

- A method `send(String... values)` represents varargs with an array parameter in its signature; `args` does not by default flatten each vararg element into a separate entry.
- A zero-parameter method may supply `args == null` in JDK dynamic proxy; the example normalized it to an empty array.
- Elements of `args` can be `null`, so you cannot always call `getClass()` on them.
- Primitives are boxed into `Object[]` when passing through `InvocationHandler`.
- Java generics undergo type erasure; some runtime generic checks do not appear as a distinct `Class<List<String>>`.
- The compiler may generate bridge methods to preserve overrides; do not equate the number of methods seen by Reflection with the number of join points or advice invocations.

### 7.3 Exceptions

Reflection `Method.invoke` wraps exceptions from the target method in `InvocationTargetException`. Forwarding that raw wrapper does not necessarily satisfy the contract the caller expects.

Options:
1. Unwrap and rethrow the **original cause** if the contract allows.
2. Deliberately map to an appropriate API/domain error type, preserving `cause`.
3. Record the error with a safe code/category; do not accidentally swallow the error and return a false success.

For checked exceptions, you must also inspect the `throws` declarations on the interface. A handler can throw `Throwable`, but a proxy must not force a caller to accept a new checked exception outside the contract.

## 8. Call-Path Limits: A Proxy Does Not Observe Every Execution

A proxy only receives invocations that actually cross the boundary it controls. Three cases must be distinguished:

| Call path | Does the wrapper proxy handler receive it? | Reason |
| --- | --- | --- |
| `caller → proxy.process()` | Yes, if the method is exposed and the handler matches | The proxy is the receiver of the external call. |
| `caller → target.process()` | No | The caller holds the original reference. |
| `caller → proxy.outer() → target.outer() → this.inner()` | Only receives `outer` under the delegating proxy pattern | The `inner` call originates on the target, not returning to the wrapper. |

In the subclass proxy pattern that **runs the method body on the subclass receiver itself**, a `this.inner()` call has virtual dispatch to the corresponding override; the result can differ. Bytecode weaving into method execution can also intercept an internal call if the class has actually been woven. Therefore, do not turn the limitations of a wrapper proxy into a conclusion about all AOP.

Constructors, static, private, and final methods also face different limits depending on the interception mechanism. If business rules require an unbypassable policy, you must identify **all permitted call paths**, not merely verify that one sample call through a proxy succeeds.

## 9. Multiple Proxy Layers and Advice Ordering

Multiple interceptors can be composed:

~~~text
Caller
  |
  v
AuthorizationProxy
  |
  v
TransactionProxy
  |
  v
MetricsProxy
  |
  v
Target
~~~

In a nested-wrapper model, the **inbound** path is typically:

~~~text
Authorization.before
Transaction.before
Metrics.before
Business
~~~

The **outbound** path on success typically reverses:

~~~text
Metrics.after
Transaction.after
Authorization.after
~~~

However, if an advice **does not forward** (cache hit or rejection), any layers **inside the short-circuit point** may not run at all, while outer layers already entered may still execute their after/finally parts by design.

### 9.1 Wrapping Order and Construction Order

If code builds a chain as:

~~~text
chain = Target
chain = Metrics(chain)
chain = Transaction(chain)
chain = Authorization(chain)
~~~

then `Authorization` is **outermost**, even though it was added **last**. The order of adding wrappers is not necessarily the runtime BEFORE order. An AOP system may define its own precedence; do not treat file/aspect order or initialization order as a guarantee without a contract.

### 9.2 The Problem When Cache Sits Outside Authorization

~~~text
Cache(Authorization(Target))
~~~

A cache hit can return early without calling `Authorization`. If data must always be protected, that design can cause a leak.

~~~text
Authorization(Cache(Target))
~~~

In this structure, permissions are checked before the cache returns a result on the normal call path. You still must prove that every entry path is protected and identity/resource checks use trusted sources. **A proxy does not by itself turn an untrusted runtime condition into an authorization policy.**

### 9.3 Retry, Transactions, and Side Effects

~~~text
Retry(Transaction(Target))
Transaction(Retry(Target))
~~~

The ordering can change transaction boundaries and how many times the target runs. A retry proxy must not automatically repeat operations with side effects without an idempotency policy. A transaction proxy must finish/roll back properly when the target or inner advice throws an exception, even if an outer layer catches it and returns a fallback.

## 10. A Proxy Does Not Always Have to Forward

A proxy can implement logic like:

~~~text
proxy.handle(invocation):
    if forbidden:
        throw policyError
    if validCacheHit:
        return cachedValue
    return target.handle(invocation)
~~~

This is **pseudocode**, not universal AOP syntax. The first two branches are **short-circuits**: they do not call the target. This can be right for a rejected request or a **read-only query with a valid cache hit**.

But if the original method must **debit money, emit an event, save an order, or perform mandatory auditing**, the proxy must not arbitrarily return a fake success value without fulfilling postconditions. Returning a value of the right type is not enough.

A useful question before any short-circuit: **what expectations is the caller entitled to assume still hold even when the target does not run?**

### 10.1 Cache and Consistency

If cached data depends on user, tenant, version, permissions, or time, the cache key must reflect the relevant factors. Returning another user's cached data or stale data can violate both contract and security.

### 10.2 Lazy Target

A proxy can initialize the target only on the first call, but it must ensure thread safety, safe object publication, initialization-failure handling, and resource lifecycle. If two threads call simultaneously, unsynchronized lazy initialization can create multiple targets unintentionally.

### 10.3 Remote Forwarding

With a remote proxy, the target lives in another process. Network errors, timeouts, retries, serialization, protocol versioning, and idempotency then become part of the contract. Calls over a network cannot be treated as completely equivalent to local method calls, especially regarding latency and failures.

## 11. Context: Proxy, Target, This, and Args Are Not Synonymous

A common point of confusion in AOP is the terms **target** and **this**.

- **Proxy object:** the object receiving the call at the proxy boundary.
- **Underlying target:** the business object the handler forwards to.
- **`this` inside a target instance method body:** the object executing the body, normally that target.
- **Caller-side `this`:** the object executing the method that issued the call at a method-call join point, if the AOP model exposes it.
- **Arguments:** the actual values passed for that invocation.

In JDK `InvocationHandler.invoke(proxy, method, args)`, the `proxy` parameter is **the proxy itself**, not the caller-side `this` object. The target is only available if the handler holds or resolves it; the API does not automatically pass it as a separate parameter.

At **body execution** when using another weaving style, `this`/`target` may be modeled differently than in an invocation handler. Therefore, do not use the parameter name `proxy` to infer the meaning of `this` or `target` in every pointcut language.

## 12. Performance, Scalability, and Lifecycle

Each proxy layer can introduce overhead:
- Extra dispatch and sometimes boxing/unboxing via `Object[]`.
- Pointcut checks or runtime conditions.
- Additional logging, tracing, and metrics operations.
- State synchronization, caching, or configuration lookups.
- Reflection or metadata lookups when not properly cached.
- Nesting multiple wrappers and allocating additional objects.

Actual overhead depends on the JVM/JIT, proxy type, method hotness, and advice logic; one cannot assert “proxies are always slow” or “zero overhead” without measuring.

### 12.1 Measuring the Right Boundary

If `MetricsProxy` sits **outside** the Authorization and Cache layers, it can measure both rejected branches and cache hits. If it sits **inside Cache**, cache hits do not pass through it. You must define **overall call latency** and **target latency** separately.

### 12.2 State and Thread Safety

A proxy shared across callers may run concurrently on multiple threads. If the handler keeps counters, configuration, connections, sessions, or mutable caches, synchronization rules or thread-safe data structures are required.

If the proxy reads a dynamically changeable policy, use an **immutable per-invocation snapshot** to avoid using the old policy for the first half and the new policy for the second half. However, changing configuration does not automatically add a join point that the proxy does not cover.

### 12.3 Data Leakage When Logging Args/Result

A proxy can see the `args` array, results, and exceptions; that is highly sensitive data. Do not assume `Arrays.toString(args)`, `target.toString()`, or `error.getMessage()` is safe. Prefer an allowlisted event schema and log only approved fields, avoiding secrets/tokens/PII and restricting retention and access permissions.

### 12.4 Recursion from Self-Calling the Proxy

If a handler uses `proxy.process(...)` to “forward” instead of calling the target, it can re-enter itself and loop infinitely. A handler can also recurse if it calls `proxy.toString()` during a logging step. You must clearly determine **the object receiving the continuation** and the reentrancy safeguards for each advice.

## 13. Testing the Intermediary Model Properly

A test suite should prove both **proper interception** and **no unintended contract changes**.

| Case | What to verify |
| --- | --- |
| Caller calls through proxy | Before runs, target receives exact args, after runs on success |
| Target throws exception | Error branch runs and caller receives appropriate error; no after-success output |
| Caller calls target directly | No unexpected proxy advice |
| Proxy `equals`/`hashCode`/`toString` | No recursion, consistent with identity policy |
| Overload/varargs/null | Handler receives right method, args, and handles null values |
| Interface/proxy runtime type | Do not confuse declaring type, proxy class, and target class |
| Self-invocation | Only assert advice runs if internal path actually crosses the proxy |
| Multiple proxies | Entry/exit order and short-circuit branches are correct |
| Cache hit | Target not called if contract allows; data protection still holds |
| Authorization reject | Target has no side effects; mandatory audit is not skipped |
| Checked exception | Preserves contract error type, not miswrapped or swallowed |
| Concurrent callers | No races/lost updates in handler/cache |
| Async/remote | Distinguish returning a completion handle from actual completion |
| Direct/execution weaving comparison | Do not equate proxy scope with bytecode weaving scope |

### 13.1 Verifying Order via Traces

Instead of looking only at two lines BEFORE/AFTER, tests can collect events:

~~~text
expected:
  proxy.before
  target.enter
  target.return
  proxy.after
  caller.receive
~~~

For the error branch:

~~~text
expected:
  proxy.before
  target.enter
  target.throw
  proxy.error
  caller.catch
~~~

That is the **expected sequence of the defined wrapper**. Another AOP mechanism may have more advice/join point types; traces used for testing must be based on the actual contract.

### 13.2 Security Contracts Matter More Than Advice Counts

If a proxy enforces access control, a test only seeing `ADVICE before` is insufficient. You must verify that every protected entry path goes through the check, identity is verified from a trusted source, permissions match the resource, and no outer short-circuit path bypasses the policy.

## 14. Common Misconceptions

1. **“Proxy and target are always one object.”** False: dynamic proxies are usually separate objects.
2. **“A proxy intercepts every call in the application.”** False: only paths crossing the proxy's scope.
3. **“A proxy handler is the method-execution join point on the target.”** This cannot be assumed from JDK dynamic proxies.
4. **“Matching method name alone forwards the right overload.”** Signatures and dispatch must be considered.
5. **“Object methods are unrelated to AOP.”** `equals`, `hashCode`, and `toString` can go through the handler and need a policy.
6. **“Reflection has `throws Throwable`, so any checked exception is valid.”** Java proxies have contract exception rules.
7. **“Calling target and calling proxy have the same `getClass()`.”** Not necessarily; the proxy class can differ.
8. **“Self-calling `this.other()` always goes back through the proxy.”** Not for every mechanism, especially delegation via the original object.
9. **“A caching proxy may return success for any data write.”** Violates postconditions if side effects are skipped.
10. **“Putting Authorization inside Cache still protects every cache hit.”** An outer cache may not forward further.
11. **“Adding an interceptor to a list always makes it run first.”** Depends on wrapper nesting / precedence algorithms.
12. **“A proxy must use Reflection.”** No; it can use direct calls, generated code, or method handles.
13. **“Proxies are always better than bytecode weaving.”** The two techniques have different capabilities and limitations.
14. **“Logging just arguments is harmless.”** Args can contain passwords, tokens, and personal data.
15. **“Running successfully through a proxy proves concurrency tests aren't needed.”** Shared handler state still carries race risks.

## 15. Practice Exercises

**Exercise 1.** Given `Client → Proxy → Target`. Before advice prints a line, calls the target, and after advice prints a line. If the target returns a value normally, what order is expected?

**Answer:** before → target → after, then the caller receives the result. That is the order of **this handler chain**, not a universal rule for all independent advice across all AOP engines.

**Exercise 2.** A caller holds the original `Target` and calls it directly. Can the proxy reliably observe that call?

**Answer:** No. The caller bypasses the proxy. If a policy must apply to all entry paths, reference distribution must be controlled or another trusted boundary added.

**Exercise 3.** A `CacheProxy` wraps an `AuthorizationProxy`. A cache hit does not forward. Does the inner permission check run?

**Answer:** Not on that branch. This can be a vulnerability if every read requires authentication/authorization before returning data.

**Exercise 4.** Why can calling `proxy.toString()` from logging inside an `InvocationHandler` be dangerous?

**Answer:** Calling `toString()` can re-enter the same handler, creating recursion. `Object` methods must be handled explicitly or safe metadata logged without calling back into the proxy.

**Exercise 5.** A handler uses `Method.invoke(target, args)`; the target throws `IllegalArgumentException`. What must be handled?

**Answer:** `Method.invoke` wraps the target exception in `InvocationTargetException`. The handler usually needs to unwrap and propagate the original error per contract, rather than accidentally reporting the wrapper error as a business error.

**Exercise 6.** Can an interface-based proxy intercept a private method that only exists in the implementation?

**Answer:** Not by default. JDK dynamic proxies intercept calls through the provided interfaces; a target's private method is not a public interface call to the proxy.

**Exercise 7.** A remote proxy retries a money transfer after a timeout. Why is this dangerous?

**Answer:** A timeout does not prove the first operation had no side effects; retrying can transfer money twice without idempotency and a reliable outcome-reconciliation protocol.

## 16. Key Takeaways

The proxy model in AOP can be summarized in four questions:

1. **Who receives the call first?** The proxy or the original target?
2. **What information does the proxy have?** Method, args, the proxy itself, the target, and relevant context.
3. **What does the proxy do before forwarding?** Advice, checks, metrics, caching, short-circuiting?
4. **Does the proxy actually forward and preserve the contract?** If not, what consequences affect the target, inner advice, and the caller?

**Conclusion:** a proxy is an **intermediary object that receives and dispatches calls**. It enables AOP to separate cross-cutting concerns from business code, but only affects **call paths that cross its boundary**. Good design distinguishes proxy from target, preserves parameters–results–exceptions, configures advice ordering deliberately, and tests bypass paths along with short-circuit branches. Do not treat a proxy as a tool that weaves every join point in a program.
