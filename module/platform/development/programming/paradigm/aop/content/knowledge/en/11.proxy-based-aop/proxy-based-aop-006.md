# Objects Created Outside the Proxy Management Mechanism in AOP

In **Aspect-Oriented Programming (AOP)**, a common implementation places a **proxy (intermediary object)** in front of a business object. The proxy receives calls, applies matching advice, and forwards to the target. This adds logging, auditing, tracing, timing, or other cross-cutting behaviors **without editing the business method's body**.

However, a major limitation arises when the program **creates the target object itself outside the proxy creation, registration, or provisioning mechanism**, for example:

```java
DocumentService service = new DocumentService();
service.save("DOC-17");
```

If `service` here is a **raw target** and no other interception exists, the call goes **straight into the target**, bypassing any proxy. Even a pointcut accurately describing `save(String)` **cannot make advice appear on that call path**.

**Core idea:** Proxy AOP controls **call paths going through the proxy**, not automatically all instances of a class. What decides is **which reference the caller actually uses**, **who creates and distributes that reference**, and **whether calls traverse an interceptor** — not merely class names or annotations on methods.

> This lesson covers **AOP in general**, from foundational to advanced concepts. Terms like “managed”, “unmanaged”, “factory”, “registry”, and “proxy provider” are used in a general architectural sense, **not tied to any specific framework**. The limitation discussed here belongs to **proxy-based interception**; an AOP system weaving bytecode at compile time or load time can have different coverage if corresponding join points were actually woven.

## 1. Nature of Proxy-Based AOP

A proxy can implement the same interface as the target and delegate calls after running advice:

```text
                  Intercepted Path

Caller --> Proxy --> Before advice --> Target.method(...)
              ^                            |
              |                            v
              +---- After / around <--- Result / Exception
              |
         Caller receives outcome
```

If the caller holds a direct reference:

```text
                  Path Bypassing Proxy

Caller -----------------------> Target.method(...)
                                        |
                                        v
                                Result / Exception
```

This **does not mean the method lacks an annotation** or **the pointcut is invalid**. Usually, the difference lies in **which object is called**: whether the caller calls `proxy.method(...)` or `rawTarget.method(...)`.

### Separating Three Independent Conditions

For proxy-model advice to run, all three are needed simultaneously:

1. **An interception boundary exists:** a proxy/interceptor actually exists with a valid forwarding mechanism.
2. **The caller crosses the boundary:** the reference receiving the call is the proxy or an equivalent adapter/hook.
3. **Advice is selected:** type, method, signature, annotation, context, or dynamic predicate rules match per interceptor semantics.

A method matching a pointcut yet invoked directly can skip advice. Conversely, a caller going through a proxy for a method not matching the pointcut will still have the proxy forward **without applying that concern**. Diagnose these two cases separately.

## 2. What Does “Managed Object” Mean?

Within this topic, a **proxy management mechanism** can be:

- A factory dedicated to creating **targets and wrapping them in proxies**.
- A registry/service locator publishing **only proxy references** to clients.
- A component building an object graph and injecting **proxies** into dependency points.
- An interceptor pipeline allowing target/handler registration.
- An official wrapper API for callers to request intercepted objects.

No container or framework is required. A very simple example:

```java
// Snippet illustrating the idea, not a standalone program.
Operations service = ProxyFactory.create();
service.process("A");
```

If `create()` returns a proxy, the caller invokes through the proxy. However:

```java
Operations service = new OperationsImpl();
service.process("A");
```

gives the caller the target directly, **unless target or call-site bytecode is instrumented by another mechanism**.

**Do not define “managed” merely as “an object stored in a map.”** A registry holding raw targets still provides bypass paths. The value of management is that it **guarantees references needed by consumers traverse the interception boundary** under a clear contract.

### Simply Creating a Proxy Is Not Enough

```text
factory:
    target = new Service()
    proxy = wrap(target)
    return proxy
```

If other code can still receive `target`, or knows how to call `new Service()` directly and use it, proxy coverage is incomplete. Architecture must manage both **target ownership** and **reference distribution**.

## 3. Object-Creation Paths That Easily Bypass the Proxy Mechanism

| Creation / Retrieval Path | Example | Risk to Proxy AOP |
| --- | --- | --- |
| Direct instantiation | `new Service()` | Caller receives raw instance |
| Unwrapped static factory | `Service.createDefault()` | Factory returns raw instance |
| Client-written factory | `() -> new Service()` | Bypasses proxy-providing factory |
| Reflection | `constructor.newInstance(...)` | Creates raw instance unless wrapped |
| Deserialization | Object reconstructed from data | Instance may bypass proxy provider |
| Clone/copy | `clone()`, copy constructor | Raw-different instance or lost metadata/interception |
| Self-created callback/plugin | Plugin creates instance and registers it | Provider does not control initial reference |
| Test fixture creation | `new Service()` in unit test | Test may skip advice when integration needs verification |
| Library creating dependencies internally | Library uses internal constructor/factory | External interception boundary may not see it |
| Native/runtime-generated objects | Special instantiation path | Must verify actual integration |

This table is a **risk checklist**, not a claim that all these paths always bypass **every** AOP model. If execution bytecode of the class was woven, a new instance can still enter advice at the corresponding execution. **The limitation analyzed here belongs to AOP based on proxy references**.

### `new` Is Not an “Error Indicator” by Itself

Calling `new` is completely valid in Java. It only causes missing advice **if that object was supposed to be accessed through a proxy yet was used directly as a target**. A pure data object needing no advice can be instantiated with `new` without any problem.

## 4. Separating Object Identity From Business Type

Suppose there are two references:

```java
Operations raw = new OperationsImpl();
Operations wrapped = ProxyFactory.wrap(raw);
```

They can represent the **same business service** at the API level, yet **are not necessarily the same Java object**:

- `raw` points to the implementation object.
- `wrapped` points to a different proxy object that holds or accesses `raw`.
- Both can implement `Operations`.
- `raw == wrapped` is usually `false` for wrapper-style dynamic proxies.
- Calling through `raw` and calling through `wrapped` can trigger different advice even though the ultimate target method is identical.

**Same business target does not imply same interception path.** The simultaneous existence of both references creates the risk of bypassing the proxy.

### Reference Leak Diagram

```text
               Factory creating service
                      |
                 +----+----+
                 |         |
                raw       proxy ----> raw
                 |         |
             Caller B   Caller A
                 |         |
             no advice  advice
```

A well-designed factory can return **only the proxy via its public API**, keeping the raw reference internal so callers do not use it by mistake. However, `raw` can still escape through a secondary API, callback, or getter if designed carelessly.

## 5. Runnable Java 17+ Example: Same Target, Two Call Paths

The example below uses **Java Dynamic Proxy** from Java SE with no external AOP library. The proxy applies before/after/error advice to calls passing through it. The program also deliberately creates objects outside the factory via `new` and reflection to show those objects do not automatically carry the interceptor.

One special case is illustrated: `proxy.outer(...)` **went through the proxy**, yet inside the target, `this.process(...)` still **does not** return to the proxy. This is the self-invocation limitation tied to a proxy sitting outside the target.

### File `UnmanagedProxyDemo.java`

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class UnmanagedProxyDemo {

    interface Operations {
        String process(String value);
        String outer(String value);
    }

    static final class Service implements Operations {
        private final String id;

        Service(String id) {
            this.id = id;
            System.out.println("create " + id);
        }

        @Override
        public String process(String value) {
            System.out.println("target[" + id + "].process " + value);
            if ("fail".equals(value)) {
                throw new IllegalArgumentException("invalid");
            }
            return "OK:" + value;
        }

        @Override
        public String outer(String value) {
            System.out.println("target[" + id + "].outer " + value);
            // Internal call goes to this, not back to the proxy.
            return this.process(value + "-inner");
        }
    }

    static final class ProxyFactory {
        private ProxyFactory() { }

        static Operations wrap(Operations target) {
            return (Operations) Proxy.newProxyInstance(
                    Operations.class.getClassLoader(),
                    new Class<?>[] { Operations.class },
                    (proxy, method, arguments) -> {
                        System.out.println(
                                "advice.before " + method.getName());
                        try {
                            Object result = invoke(method, target, arguments);
                            System.out.println(
                                    "advice.after " + method.getName());
                            return result;
                        } catch (Throwable error) {
                            System.out.println(
                                    "advice.error "
                                    + method.getName() + " "
                                    + error.getClass().getSimpleName());
                            throw error;
                        }
                    });
        }

        static Operations create(String id) {
            return wrap(new Service(id));
        }
    }

    static Object invoke(
            Method method, Operations target, Object[] arguments)
            throws Throwable {
        try {
            return method.invoke(target, arguments);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    public static void main(String[] args) throws Exception {

        // Managed path: factory returns proxy.
        Operations managed = ProxyFactory.create("managed");
        System.out.println("isProxy "
                + Proxy.isProxyClass(managed.getClass()));
        System.out.println("caller "
                + managed.process("A"));

        // Unmanaged path: new returns raw object.
        Operations raw = new Service("raw");
        System.out.println("caller "
                + raw.process("B"));

        // Outer call goes through proxy, yet internal call does not.
        System.out.println("caller "
                + managed.outer("C"));

        // An instance created outside factory via reflection.
        Operations reflective = Service.class
                .getDeclaredConstructor(String.class)
                .newInstance("reflective");
        System.out.println("caller "
                + reflective.process("D"));

        // A raw target can also be wrapped after creation.
        Operations wrappedRaw = ProxyFactory.wrap(raw);
        System.out.println("caller "
                + wrappedRaw.process("E"));

        // The original reference remains a bypass path even after wrapping.
        System.out.println("caller "
                + raw.process("F"));

        // Compare error path through proxy vs. direct path.
        try {
            managed.process("fail");
        } catch (IllegalArgumentException error) {
            System.out.println("caller managed error "
                    + error.getMessage());
        }

        try {
            raw.process("fail");
        } catch (IllegalArgumentException error) {
            System.out.println("caller raw error "
                    + error.getMessage());
        }
    }
}
```

Run with JDK 17 or newer:

```bash
javac -encoding UTF-8 UnmanagedProxyDemo.java
java UnmanagedProxyDemo
```

**Standard output:**

```text
create managed
isProxy true
advice.before process
target[managed].process A
advice.after process
caller OK:A
create raw
target[raw].process B
caller OK:B
advice.before outer
target[managed].outer C
target[managed].process C-inner
advice.after outer
caller OK:C-inner
create reflective
target[reflective].process D
caller OK:D
advice.before process
target[raw].process E
advice.after process
caller OK:E
target[raw].process F
caller OK:F
advice.before process
target[managed].process fail
advice.error process IllegalArgumentException
caller managed error invalid
target[raw].process fail
caller raw error invalid
```

### 5.1. Why Does `managed.process("A")` Have Advice?

`ProxyFactory.create("managed")` creates `Service` and **returns the proxy**, not the original `Service` reference. The caller uses the proxy, so the handler prints `advice.before`, forwards via reflection to the target, and upon success prints `advice.after`.

The `process` method on the target **does not need to know about advice**. The sufficient condition in this example is that the call is sent to the proxy and the handler is designed to run logic for the matching method.

### 5.2. Why Does `raw.process("B")` Have No Advice?

`new Service("raw")` returns the real `Service` object. The caller uses that reference directly; no interception mechanism sits between caller and method. Hence only `target[raw].process B` and the caller result appear.

This is a **missing proxy path**, not a missing `process` method or an unproxiable interface.

### 5.3. Why Does `managed.outer("C")` Have Only One Pair of Advice?

The caller invokes `outer` through the proxy, producing `advice.before outer` and `advice.after outer`. Yet inside `Service.outer`'s body, `this.process("C-inner")` uses **`this` as the target object**, not the proxy. Thus there is no `advice.before process` / `advice.after process` pair for the internal call.

A target calling a method within the same class **differs** from a client constructing a new target, yet both illustrate a proxy's observation limit: **the call path bypasses the boundary**.

### 5.4. Why Can Reflection Also Create a Raw Instance?

`Service.class.getDeclaredConstructor(String.class).newInstance("reflective")` invokes the constructor to create `Service`. The result is a raw object, **not automatically wrapped** just because it was created via reflection.

Reflection also has its own visibility/module-access rules and exceptions. The demo keeps the constructor accessible within the same compilation unit to focus on proxy semantics.

### 5.5. Does Wrapping After Object Creation Solve It?

`ProxyFactory.wrap(raw)` creates a proxy **pointing to the already-existing raw target**, so `wrappedRaw.process("E")` has advice. Yet `raw` does not transform into a proxy and can still be used directly. `raw.process("F")` has no advice.

**Successful wrapping only creates an additional intercepted path**, without deleting existing direct call paths to the original instance.

### 5.6. What About When the Target Throws an Exception?

When the caller invokes `managed.process("fail")` through the proxy, the handler sees the exception, prints `advice.error`, and propagates the original error from `InvocationTargetException.getCause()`. Meanwhile `raw.process("fail")` throws directly with no advice lines.

Both callers catch `IllegalArgumentException("invalid")`: **identical business outcomes do not prove advice ran**. Test advice counts or audit/metric events directly, not only return/exception values.

### 5.7. Limitations of the Demo

- Dynamic proxies only intercept **methods of the interfaces exposed by the proxy**.
- It does not weave `Service` bytecode.
- Method names/types in the handler are used illustratively, with no general pointcut DSL.
- There is no mechanism to auto-discover/register every `Service` instance.
- This behavior cannot be generalized to all subclass proxies or bytecode weaving engines.
- `advice.after` in the demo runs only on the success branch; the error branch uses `advice.error`, not after/finally.
- The proxy holds a reference to the target yet **does not control other raw references**.
- In real applications, durable auditing should not be replaced by `System.out.println`.

## 6. Is Creating Inside a Factory Necessarily “Managed”?

No. A **factory method** is simply a function that creates/provides objects. If the factory returns a raw target, callers still skip interception. For example:

```java
// Illustrative:
static Operations createService() {
    return new Service("raw");
}
```

Conversely, a factory returning `ProxyFactory.wrap(new Service(...))` establishes an intercepted path.

**Do not classify solely by where the `new` keyword appears.** A factory can use `new` **internally** while returning a proxy externally. What matters is the **reference supplied to consumers**, not avoiding the `new` keyword everywhere.

### Two Different Kinds of Factories

```text
Factory NOT guaranteeing a proxy:
  create() -> new Target()
                  |
               raw target

Factory guaranteeing a proxy:
  create() -> new Target() -> wrap(Target)
                                    |
                                   proxy
```

APIs should reflect the contract: `createProxiedService`, `openInterceptedSession`, or clear naming/documentation fitting the project. More important than naming is **testing that every usage path within policy scope receives a reference across the interception boundary**.

## 7. Reference Escape: The Raw Object Leaks Out

One common cause of lost advice is **raw target escape**. For example:

```java
// Design pseudocode, not a complete Java program.
class ServiceProvider {
    private final Operations raw = new OperationsImpl();
    private final Operations proxy = wrap(raw);

    Operations getService() {
        return proxy;
    }

    Operations getRawForDiagnostics() {
        return raw;  // Opens a bypass path for any caller obtaining it.
    }
}
```

If a client is given both proxy and raw, it can intentionally or accidentally pick the path without advice.

**Good design:** restrict access to the raw target and publish only the intercepted contract for operations within AOP scope. However, do not make the raw target “unusable” by breaking type design or embedding strange checks in every method; solve it at **object ownership and wiring**.

### Raw Reference Saved Before Wrapping

```text
t0: target = new Service()
t1: Client A receives target
t2: proxy = wrap(target)
t3: Client B receives proxy

A still holds the raw target from t1.
B holds the proxy from t3.
```

Wrapping at `t2` does not automatically update the reference inside `Client A`. Normal Java references are not handles that “auto-upgrade into proxies” when someone creates a new wrapper.

If bypass paths must not exist, solve this **at dependency distribution time**, or replace distributed references within controllable scope.

## 8. Why Do Annotations on a Class Not Automatically Create a Proxy?

Suppose a method is marked:

```java
// Illustrative declaration:
@Audited
void transfer(String accountId);
```

An annotation can supply metadata to a pointcut or advice. Yet an annotation **is not an object instantiation mechanism, does not create a proxy, and does not weave bytecode** merely by appearing in source code.

For advice to run under a proxy model, an active component must actually:

1. Read/recognize corresponding metadata when appropriate.
2. Create or supply a proxy with an interceptor.
3. Ensure callers use the proxy.
4. Select and apply advice when the method is called.

When code still calls `new TransferService().transfer(...)` directly, having an annotation in the class alone is not enough to “intervene remotely.”

### Metadata May Live on Interface or Implementation

If an interface method bears the annotation while the implementation method does not, a resolver reading annotations solely on the implementation can miss it. That is a **metadata lookup issue**, distinct from **call paths bypassing the proxy**.

When debugging, verify layer by layer: **right reference? right method metadata? right pointcut? right advice?** Do not blame every missing-log symptom on a single cause.

## 9. Organizing Dependencies So Callers Always Use the Proxy

A simple architecture:

```text
                   Object composition root
                            |
                    Create raw target
                            |
                      Wrap into proxy
                            |
             +--------------+--------------+
             |                             |
         Consumer A                    Consumer B
             |                             |
             +---------- Proxy ------------+
                            |
                          Target
```

The **composition root** is where the program centralizes creation and wiring of important objects. This concept requires no framework. It can be `main`, a module factory, bootstrap code, or a dedicated component.

Principles:

- Consumers declare dependencies via **interfaces/contracts** when convenient for proxies.
- Centralize where objects are created/wrapped.
- Do not let consumers arbitrarily `new` services that policy requires to pass through a proxy.
- Do not expose public getters returning raw targets unless it is a controlled architectural decision.
- If multiple scopes/lifetimes are needed, factories must create appropriate proxies per scope.
- Public tests must invoke the **API providing intercepted references**, not instantiate raw ones and claim advice failed.

### Hand-Written Dependency Injection Can Also Be Correct

```java
// Illustrative, not a standalone program.
final class Consumer {
    private final Operations service;

    Consumer(Operations service) {
        this.service = service;
    }

    void run() {
        service.process("job");
    }
}
```

If the composition root passes the **proxy**, `Consumer` calls through the proxy. If it passes the raw target, the same `Consumer` class runs without advice. Hence dependency injection is a **way of supplying references**, and does not guarantee interception by itself unless the object graph is configured and verified properly.

## 10. Can One Instance Be Wrapped Multiple Times?

Yes:

```text
target
  ^
  |
proxy A (audit)
  ^
  |
proxy B (tracing)
  ^
  |
caller
```

Here the caller invokes through proxy B, proxy B forwards to proxy A, and proxy A forwards to target. Two proxies can create two interceptor layers with distinct ordering.

Yet risks also arise:

- **Double wrapping** the same concern causes duplicate logs/audits.
- Two proxies holding state without unified lifetimes.
- `equals`, `hashCode`, and `toString` forwarded differently, making identity semantics confusing.
- Casts to concrete implementations become invalid with interface proxies.
- Clients accidentally mix references from two different proxy versions.

**“The object already has a proxy” does not automatically mean “the object is protected exactly once.”** Maintain a clear ownership policy on who wraps, concern ordering, and how to prevent accidental duplicate interception.

## 11. Object Identity, `equals`, and `getClass`

A Java dynamic proxy is a runtime-generated object; it can implement the same interface as the target, yet its actual class differs. Thus:

```java
// Conceptual code:
raw.getClass() == proxy.getClass()  // usually false
raw == proxy                       // false with separate-instance wrapper proxy
```

Do not assume two references are the same object just because they lead to the same business behavior.

Consequences:

- A client attempting to cast to the concrete class cannot cast an interface proxy.
- Logic relying on `getClass()` or reflection may see the proxy class instead of the implementation.
- `equals`/`hashCode` need clear semantics if proxy and raw target serve as map/set keys.
- Identity-based caches may treat raw and proxy as two distinct keys.
- Annotations directly on the proxy class do not necessarily include metadata declared on the target.

**Do not “fix” this by forcing proxies to always equal raw objects:** if equality is designed inconsistently, hash-based collections and bidirectional comparisons break. With AOP proxies, let clients depend on **business contracts**, avoiding class identity as core logic.

## 12. Choosing a Proxy Style Does Not Fix Object Creation Paths

An **interface proxy** implements an interface contract and usually holds a separate target; callers can bypass the wrapper if they retain a raw reference. A **subclass proxy** has a subtype relationship with the implementation, yet only intercepts methods according to inheritance, overriding, and specific dispatch rules. `final` classes/methods, `private`/`static` methods, constructors, and module access each impose different limits.

In the problem of **objects created outside the management mechanism**, regardless of style chosen, you must still ask: who creates the object, who holds the original object, which reference the caller receives, and does a new instance go through the proxy provider? Switching from interface proxy to subclass proxy **does not automatically update already-distributed references**.

If consumers depend directly on a concrete implementation class, a JDK interface proxy cannot be passed in its place. Designing around interfaces or facades helps manage boundaries, though boundaries should arise from application contracts rather than solely for proxy convenience.

## 13. Self-Invocation Differs From Unmanaged Instances, Yet Both Lead to Bypass

Two situations must be distinguished:

**A. Unmanaged instance:**

```text
caller -> new Service() -> raw.method()
```

There is no proxy on the call path from the start.

**B. Self-invocation through target:**

```text
caller -> proxy.outer() -> target.outer()
                             |
                             +--> this.inner()
```

The **outer** call went through the proxy; the **inner** call uses the target's `this`. A **wrapper-style** proxy usually sees `outer` and misses `inner`.

They share a similar symptom (“advice for `inner` didn't run”), yet require different fixes:

- Unmanaged instance: fix **instantiation paths, wiring, and reference distribution**.
- Self-invocation: consider **splitting components, crossing an explicit boundary, or using execution weaving if supported by the tool**.
- Do not inject “look up my own global proxy” into every target method if it creates circular dependencies and obscures logic.

## 14. Reflection, Third-Party Factories, and Plugins

A program can instantiate objects via reflection:

```java
// Illustrative:
Class<?> type = Class.forName("com.example.Service");
Object instance = type.getDeclaredConstructor().newInstance();
```

This is a regular object instantiation path. Without a component wrapping the result, `instance` remains a raw target object. Resolving a class name correctly does not mean the runtime automatically registers it with a proxy provider.

For plugins or libraries:

- A plugin can create its own objects and pass them to the application host.
- The host can wrap at the plugin API boundary if the contract permits.
- The plugin may retain private raw references and call them internally.
- The host must not conclude the entire plugin is intercepted merely because host-initiated calls cross an adapter.
- When plugins reload, old objects/proxies may survive and point to a previous-generation class loader.

**The host can control references it uses itself, yet does not by default control every call originating inside a plugin.** If broader coverage is required, use weaving/instrumentation or hooks designed at the right boundary.

### Reflection on Proxy vs. Reflection on Raw

If `Method.invoke` is called with a **proxy** receiver for an eligible interface method, the invocation can go through the proxy's handler. If the receiver is the **raw target**, Reflection invokes the target method directly.

Reflection **is not a universal exception** that always bypasses AOP or always triggers it. What matters is the receiver object, the invoked method, and how the engine defines interception points.

## 15. Serialization, Deserialization, Copy, and Clone

An object reconstructed from data or copied may not go through the original factory. Therefore:

- Do not assume deserialization of a target class returns a wrapped object.
- Do not assume serialization of a proxy preserves its handler, target reference, context, and version compatibility.
- Do not assume `clone`/copy constructors preserve proxy structure.
- Java serialization, custom serializers, record constructors, and mapping libraries have **different instantiation rules**; do not assert all invoke constructors identically.

**Safer strategy:** separate **data** needing storage/transmission from **aspect-bearing service objects**, and let services be created/supplied via the standard provider. For example, persist `OrderData` rather than trying to serialize an entire graph of proxies, runtime handlers, and resources.

If the domain genuinely needs to clone a service object, clarify whether the copy needs interception, who wraps it, and whether raw references still exist.

## 16. Executors, Callbacks, and Asynchronous Tasks

Unmanaged objects do not appear only on the main thread. A callback or task can create a service itself:

```java
// Illustrative code, not a standalone program.
executor.submit(() -> {
    Operations local = new OperationsImpl();
    local.process("async");
});
```

Here the task creates a new raw target. If the system uses proxy interception outside this object, the method can bypass advice **even though the task runs in the same JVM**.

Another approach:

```java
// Idea: sharedService is supplied by a proxy provider.
executor.submit(() -> sharedService.process("async"));
```

If `sharedService` points to a proxy, calls can still go through the proxy on the worker thread. However, **caller `ThreadLocal` context does not automatically propagate to the worker**. Separate two questions:

1. **Proxy coverage:** does the task call via a proxy or a raw instance?
2. **Context propagation:** does advice on the worker see the trace ID, authorization context, or required deadline?

Having a proxy without context can still make advice apply the wrong policy; having the right context while calling a raw target still leaves proxy advice unrun.

## 17. Scope and Lifetime of Target/Proxy

A proxy provider can manage objects across different lifetimes:

- **One shared instance** across multiple callers.
- **One instance per request session**.
- **One instance per task/transaction**.
- **One instance per factory call**.
- **One instance per plugin/module layer**.

For each scope, define the relationship:

```text
scope -> proxy instance -> target instance -> owned resources
```

If a target is created outside the scope and plugged into a proxy, it may retain state from another request. If a proxy is shared while a mutable target is not thread-safe, interception does not make the target thread-safe. If a target is disposed while the proxy retains its reference, later calls may hit closed resources.

**Proxy management and lifetime management are related yet distinct responsibilities.** A registry providing proxies needs proper target creation/cleanup policies rather than wrapping once and treating all objects as eternal.

### Proxies and Constructor Side Effects

Wrapping a raw target **does not rewind constructors** and does not undo side effects that happened during construction. If critical logic lives only in method-execution advice, it does not automatically cover constructor behavior prior to wrapping.

If the application needs to intercept object construction, use a join point/hook supported by the engine, or design a factory with controlled initialization steps.

## 18. Intercepting Methods Does Not Mean Intercepting the Entire Object

Even a managed proxy typically intercepts only **a subset of methods/join points**. For example:

- An interface proxy sees methods on the interfaces implemented by the proxy.
- Implementation-specific methods absent from the interface cannot be invoked through the interface proxy.
- Static calls are not dispatched to an instance proxy.
- Private methods are not called externally as public proxy methods.
- Direct field accesses do not automatically become proxy method invocations.
- Constructors/initialization occur **before** the proxy is created.
- `final` methods face limits under subclass-override interception.

Hence **“managed object” does not mean “every activity inside the object receives advice.”** Policy design must specify the required join-point set and verify whether the proxy mechanism actually observes them.

### Call Join Points vs. Execution Join Points

A **method call** is the site issuing a call; a **method execution** is the boundary where the method body starts executing. A proxy sitting outside a target is usually **a specific invocation boundary**, not necessarily implying the tool can observe every call site or execution body in the JVM.

If an engine weaves **execution** into target bytecode, creating a new target outside a factory may not make advice disappear: the newly created method body can still contain woven code if the class was instrumented. That is why **this limitation belongs to proxy-based AOP**, rather than misgeneralizing to all AOP.

## 19. Proxy Bypass and Security: Distinguishing Mandatory Requirements From Observation

If a concern is optional informational logging, a bypass path may merely drop observational data. If the concern is **access control** or **transaction invariants**, a bypass path can be far more dangerous.

For example, a system relying solely on a proxy to check permissions before `transfer(...)`. If callers are permitted to instantiate raw `TransferService` and call it directly, the check can be skipped.

**Mandatory protection policies must have a trusted boundary that cannot be bypassed by supported operational paths.** AOP can enforce policies when coverage is guaranteed and thoroughly tested, yet “created a proxy somewhere” must not be treated as proof that all entry points are safe.

Useful architectural measures:

- Do not expose raw implementations as freely instantiable public APIs when policies require interception.
- Place critical invariants at unbypassable layers/operations within the trusted boundary.
- Design modules/APIs to minimize unintended direct call paths.
- Test entry points from batches, CLIs, plugins, tests, workers, and callbacks.
- Define behavior when the proxy provider/instrumentation is unavailable.
- Do not log full sensitive arguments merely to check whether advice ran.

**Do not treat this limitation as a way to “allow security bypasses” in test/production.** When bypassing for measurement or debugging, understand the impact and enforce access controls.

## 20. What Does “Enforcing Proxy Usage” Mean Architecturally?

There is no general Java statement turning every instance of a class into a proxy. You can establish **API and wiring contracts**:

1. Consumers depend only on interfaces, or constructor access is restricted where appropriate.
2. All official objects are issued through a controlled provider.
3. The provider returns intercepted references without casually leaking raw targets.
4. Other dependencies pass that proxy reference to downstream consumers.
5. Auxiliary factories do not create “identical” raw instances for business operations requiring aspects.
6. Integration tests detect when a call path skips the interceptor.

These measures **reduce accidental bypass risk**. Still, they do not necessarily stop a sufficiently privileged component from instantiating or calling the implementation directly. When a security boundary against untrusted actors is required, **internal type/proxy architecture must not replace real security-boundary authorization checks**.

### Restricting Constructor Visibility

Making constructors package-private or private can force normal Java callers to use factories. However:

- Not every API allows restricting constructors that way.
- Reflection and module access have their own rules; do not treat “private” as an absolute guarantee against privileged actors.
- Some serializers or runtime infrastructure require other object-construction mechanisms.
- Restricting construction does not create advice by itself; the factory must still return the right proxy reference.

Use visibility to reinforce API contracts, not as the entirety of coverage assurance.

## 21. Checking Whether a Reference Is a Proxy

For Java Dynamic Proxy, you can check:

```java
boolean dynamicProxy =
        java.lang.reflect.Proxy.isProxyClass(value.getClass());
```

Yet this only checks **whether the object's class was generated by the Java Dynamic Proxy mechanism**. It **does not prove**:

- The handler applies the desired advice.
- Pointcuts select specific methods.
- The proxy wraps the right target/version.
- Every business call uses that object.
- Subclass proxy or bytecode weaving mechanisms are covered.
- The proxy satisfies security or auditing policies.

**Do not verify AOP solely with `Proxy.isProxyClass`.** A stronger check is **testing advice behavior on real call paths**, comparing target execution counts against recorded concern counts.

### Unwrapping for Debugging Can Create New Bypasses

Some providers allow retrieving the raw target for diagnostics. That feature is useful yet must be controlled. If a caller extracts the target and stores it in a field, later calls can bypass the proxy even when the provider is configured properly.

When debugging, prefer inspecting metadata/handler diagnostics **without broadly exposing raw references**.

## 22. Exception Handling and Return Values Across Both Paths

For the same target method, a proxy can:

- Log before forwarding.
- Measure elapsed time.
- Transform arguments at the `proceed` boundary if the API supports it.
- Observe results and exceptions.
- Return a fallback or retry if around advice permits.

A raw target called directly **lacks those transformation layers**.

Thus, bypassing is not merely missing logs. It can cause **callers to receive different values**, **errors to propagate differently**, or **targets to run different numbers of times**.

For instance, if a proxy retries twice while the raw method does not retry, the same transient failure can yield different outcomes. Remember that retries have side effects and require idempotency. Therefore:

**Do not “fix” a missing proxy by inconsistently adding manual advice calls inside the target.** Either design an abstraction with a clear contract, or move to another weaving/instrumentation mechanism when broader execution coverage is genuinely needed.

## 23. Transactions, Resource Scopes, and Unmanaged Objects

Some AOP concerns manage a scope around an invocation, such as opening a unit of work, creating context, or cleaning up resources. If an unmanaged target is called directly:

- Before advice does not run to open the scope.
- Around advice does not wrap the method.
- After/finally advice does not run to clean up.
- Callers may observe different behavior, including uninitialized resources.

Still, **transactions do not exist solely because of a proxy**. Real APIs/resources must have independent contracts and management. A method managing its own resources properly can still run validly without a proxy if designed that way.

What matters is **avoiding hidden expectations** that every execution traverses a proxy when the system permits creating raw instances outside management.

## 24. How Tests Commonly Mask Unmanaged Instance Bugs

A unit test might be written as:

```java
// Conceptual test snippet.
Operations service = new Service("test");
assertEquals("OK:A", service.process("A"));
```

This test verifies **business logic of the raw target**, yet **does not verify proxy advice**. If auditing is required, a separate integration test must obtain the service through the official provider and assert audit events.

Conversely, if tests only use mocks/proxies without checking target behavior, bugs in the implementation can be missed.

### Three Testing Layers

**Raw-target unit tests:** verify method logic independently, deliberately not treating this as proof advice works.

**Proxy integration tests:** obtain the service via the real provider/entry point, asserting interceptor counts, target counts, and exact results/exceptions.

**Architecture/coverage tests:** verify key consumers **do not construct raw targets outside the composition root**, factories do not leak targets, and plugins/batches/async paths are wired properly. Combine code review, structural rules, and runtime tests.

### Call-Path Matrix

| Call Path | Can a wrapper proxy observe it? | What to Test |
| --- | --- | --- |
| Consumer calls reference returned by provider | Yes, if provider returned the proxy | Advice and target run per contract |
| Consumer instantiates target with `new` | No, unless another hook exists | Detect bypass |
| Consumer calls raw obtained from getter | No | Check reference leakage |
| Consumer calls proxy wrapping an existing raw | Yes on the **proxy path** | Old raw reference still bypasses |
| Target calls `this.inner()` | Usually bypasses wrapper proxy | Does `inner` require coverage? |
| Callback holds proxy | Yes on callback invocations using proxy | Context propagation and lifecycle |
| Callback instantiates raw itself | No | Task factory wiring |
| Reflection invokes method on proxy | Yes if method/invocation matches | Separate proxy vs. target receivers |
| Reflection invokes method on raw | No | Do not confuse reflection with AOP |
| Plugin creates target separately | Possibly no | Host–plugin boundary |
| Bytecode execution is woven | Possibly yes, even on raw instances | Distinguish from proxy mechanism |

The table intentionally uses “possibly” for engine-dependent cases. For production conclusions, run tests against the real implementation.

## 25. Diagnosing When Advice Does Not Run

Check in order to avoid misdirected fixes:

### Step 1 — Is It the Right Instance?

Which reference does the caller hold? `System.identityHashCode` can help track identity during debugging, though do not turn it into a persistent ID or security proof. Print runtime class names or inspect wrappers on the specific path when needed.

### Step 2 — Did That Reference Come Through a Proxy?

Inspect how the object was created: `new`, static factory, registry, reflection, deserialization, or callback? Does any code fetch the raw target from elsewhere?

### Step 3 — Did the Provider Actually Wrap It?

A configuration may fall back to returning raw when conditions are unmet. Do not assume a factory named `createManaged` always returns a proxy; check its contract and runtime tests.

### Step 4 — Is the Method Within the Supported Interceptor Set?

Interface proxies only see methods of the proxied interfaces. With subclass proxies, `final`/`private`/`static` impose different limits. Do not generalize one conclusion across all mechanisms.

### Step 5 — Does the Pointcut Match?

Type, method name, signature, overload, annotations on interface vs. implementation, context, and dynamic arguments can all affect matching.

### Step 6 — Is There Self-Invocation or Direct Calling?

The client may enter through the proxy, yet inside the target is there a `this.otherMethod()` or retrieval of another raw reference?

### Step 7 — Did Advice Run Without Producing Logs?

A guard inside advice, configuration flags, sampling, or a failing sink can suppress stdout. Distinguish **advice entered**, **predicate true**, and **event exported**.

### Step 8 — Are There Multiple Proxies or Multiple Targets?

References across caches, singleton/per-request instances, and class loaders/plugin generations can mix old and new objects. Inspect ownership/lifecycle, not just method names.

### Step 9 — Is There an Async or Module Boundary?

Do workers use the right proxy? Is trace context propagated? Do callers/targets in different modules/processes share an interception boundary?

### Step 10 — Is Bytecode Weaving Active in Parallel?

If execution is already woven, raw calls may still run method-body advice. Diagnose based on the **actual mechanism** rather than attributing every missing log to proxies.

## 26. Choosing a Solution Aligned With Coverage Goals

**Solution 1 — Centralize proxy creation and distribution.** Suitable when all consumers lie within trusted scope and wiring can be controlled. Usually simple, explicit, with minimal reliance on bytecode manipulation.

**Solution 2 — Design API boundaries consumers cannot bypass.** Expose facades/service interfaces through public modules while keeping implementation internals non-public. Useful for managing object lifecycles and reducing reference leaks.

**Solution 3 — Place hooks/interceptors at mandatory boundaries.** For example, a command-processing pipeline every task must traverse. Fits when a true choke point exists.

**Solution 4 — Weave execution bytecode when required scope exceeds proxies.** Suitable when needing to observe instances created by multiple parties, self-invocation, or private executions (if tool-supported). Requires verifying weaving scope, class loading, module access, and artifact deployment.

No option fits every situation. **Choose according to required join-point coverage**, language/runtime constraints, and actual audit/security requirements.

## 27. Comparing Proxies With Bytecode Weaving for Unmanaged Objects

| Question | Proxy Outside Target | Bytecode Weaving Into Target Execution |
| --- | --- | --- |
| Caller runs `new Target()` and calls method | Usually bypasses | Advice can still run if class is woven and pointcut matches |
| Caller uses proxy-returning provider | Advice can run | Advice can run at execution, alongside interceptor if both exist |
| `this.inner()` inside target | Wrapper proxy usually does not observe | Can apply at inner execution if supported |
| Does target class need bytecode transformation? | Not necessarily | Yes |
| Does coverage depend on reference caller uses? | Heavily | Potentially less for woven executions |
| Supports every private/static/final method? | No | Depends on join-point kinds and weaver |
| Requires managing class loading/artifacts? | Mainly proxy/lifetime management | Yes, depending on compile/load/post-compile weaving |
| Automatically carries `ThreadLocal` across async? | No | Also no |
| Automatically guarantees every mandatory policy path? | No | Also no if weaving scope is incomplete |

**Do not equate “woven inside the class” with “everything is intercepted.”** Bytecode weaving still requires accurate pointcuts, in-scope classes, loadable helpers, and the runtime executing the woven artifact.

## 28. Common Mistakes

1. **“Because the method has an annotation, every `new` gets advice.”** Annotations do not create proxies.
2. **“Once a proxy is created, the raw target becomes a proxy too.”** The proxy is a distinct reference/object.
3. **“Factories always return proxies.”** Only when the factory actually wraps.
4. **“Registering an object in a map makes it AOP-managed.”** A registry can store raw instances.
5. **“Replacing every `new` with a static factory is enough.”** Unwrapped factories still bypass.
6. **“Having an interface gives the caller a proxy automatically.”** Interfaces are contracts; the runtime object can be raw.
7. **“`Proxy.isProxyClass` proves advice runs.”** It does not confirm pointcut/handler behavior.
8. **“Once an external call passes through a proxy, internal calls do too.”** Wrapper proxies do not automatically receive self-invocations.
9. **“No logs means the instance is unmanaged.”** A pointcut may not match or the sink may be disabled.
10. **“Reflection always bypasses AOP.”** Methods invoked on a proxy receiver can still pass through the handler.
11. **“Serialization always preserves proxies.”** Depends on mechanism and contract; do not assume.
12. **“Wrapping an instance invalidates old raw references.”** Those can still call directly.
13. **“One shared proxy makes a mutable target thread-safe.”** Provides no automatic synchronization guarantee.
14. **“A proxy covers every method of an object.”** Covered methods depend on interface/subclass/hooks.
15. **“Subclass proxies share identical self-invocation semantics with interface wrapper proxies.”** Still depends on implementation.
16. **“Bytecode weaving must also manage individual proxy instances.”** Execution weaving can apply at the class-bytes level.
17. **“Unit tests on raw business logic suffice to prove auditing.”** Integration/coverage tests are needed.
18. **“Having advice makes security invariants automatically safe.”** All mandatory paths must be verified under control.
19. **“A raw instance inside a task automatically inherits caller context.”** Both proxy references and context must be addressed separately.
20. **“Having an aspect module means every module receives advice.”** Call paths and weaving scope decide.

## 29. Practice Exercises

1. Run `UnmanagedProxyDemo.java`. Count occurrences of `advice.before` and `target[...].process`; explain why they differ.
2. Remove `ProxyFactory.wrap(raw)` while keeping calls to `raw`; which output disappears and why?
3. Change `managed.outer("C")` to `raw.outer("C")`. Compare advice on `outer` and the inner `process`.
4. Create a factory `createRaw` returning `new Service(...)`, then call through it. Why does calling something a “factory” not guarantee a proxy?
5. Change `ProxyFactory.create(...)` to return the raw reference instead of the proxy. Write a test that catches this contract break.
6. Create a `Consumer` accepting `Operations` via constructor. Pass a proxy in one test and raw in another; compare logs.
7. Chain two proxies over the same raw target. Compare before/after order of both handlers and target invocation counts.
8. Try casting an interface proxy to concrete `Service`. Why can `ClassCastException` occur even though `Service` implements `Operations`?
9. Add a method existing only on the implementation, not on the interface. Does Java dynamic proxy allow calling it via `Operations`?
10. Add an `ExecutorService` and submit two tasks: the first holds the proxy, the second calls `new` on raw. Compare advice counts and explain the separate `ThreadLocal` issue.
11. Use Reflection to invoke an interface method on `proxy` and then on `raw`. How do different receivers affect interception?
12. Add an `outer` call invoking `this.process("fail")`, then compare `advice.error` lines for `outer` and `process`.
13. Design a composition root that only hands out proxies. List every API that could accidentally leak the raw target.
14. Create a test class `AuditRecorder` counting advice. Test `new`, factory, reflection, wrapping, self-invocation, and callback paths.
15. Compare with diagrams: interface proxy vs. execution bytecode weaving when clients instantiate target objects themselves.
16. Propose how to protect a mandatory invariant when an application has entry points via CLI, HTTP handlers, background jobs, and plugins.
17. Classify three “advice didn't run” scenarios into **unmanaged instance**, **pointcut mismatch**, and **advice ran with logging disabled**; propose runtime evidence for each.

**Self-check:** Why is `raw == proxy` usually false? If a factory wraps an already-created target, do old raw references automatically pass through the proxy? Does `this.inner()` return to the wrapper proxy? Does an annotation on a method auto-register instances with a provider? Under bytecode execution weaving, does creating objects with `new` always make advice disappear? Does a unit test directly on the target prove an auditing concern is applied?

## Conclusion

In **proxy-based AOP**, objects created outside the proxy management mechanism may **not receive advice**, not because the interception point is wrong, but because **the caller holds and invokes a raw target reference**. Creating a proxy afterward does not convert already-distributed references; self-invocation inside the target can also bypass the wrapper. To apply AOP consistently, manage the **composition root, factories, registries, object lifetimes, and reference distribution**, checking `new`, reflection, plugins, callbacks, serialization, and internal calls, and testing against the real interception mechanism. When requirements exceed proxy scope, consider supported bytecode weaving or another boundary, while still verifying **join points, weaving scope, and execution paths** rather than assuming every object in the system is protected.
