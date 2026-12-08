# How Proxy and Target Objects Have Different Identities in Proxy-Based AOP

## 1. Who Are the Proxy and the Target?

In Aspect-Oriented Programming (**AOP**), one technique for implementing cross-cutting concerns is creating a **proxy** as an intermediary between the caller (**caller**) and the object performing business logic (**target**). The caller holds a reference to the proxy and sends invocations through it; an interceptor can run advice before/after/around the original behavior, then delegate to the target if policy allows.

~~~text
Caller ---> Proxy P ---> Interceptor/advice ---> Target T
               |                                |
       intermediary object               business object
~~~

**With a wrapper-style proxy having a separate target instance, P and T are two different objects in Java.** They may implement the same interface, represent the same service, or work with the same business data, yet their **reference identities differ**.

You must distinguish:

1. **Reference identity:** do two references point to the exact same Java object?
2. **Logical identity:** do two objects represent the same entity/service/resource?
3. **Equality:** how are P.equals(T) and T.equals(P) defined?
4. **Runtime type:** is P's actual class the same as T's class?
5. **Call path:** does the call pass through the proxy to trigger advice?
6. **State and lifecycle:** in what scope do state, locks, cache keys, handlers, and targets exist?
7. **AOP this/target:** are the roles at a join point literally P and T?

**Do not conclude that every AOP mechanism has two instances P and T.** A subclass-based proxy may use the generated subclass instance itself to handle logic; a binary weaver may insert code directly into method bodies without needing a separate proxy. You must identify the specific runtime strategy.

## 2. Same Interface Does Not Mean Same Reference

Consider an illustrative declaration:

~~~java
interface Service {
    int compute(int value);
}
~~~

A factory can create target Core and wrapper P both implementing Service:

~~~text
reference core: Service  --------> Core T
reference observed: Service -----> Proxy P -----> Core T
~~~

When the caller executes observed.compute(3), the call goes through the handler. If it executes core.compute(3), the call goes directly to the target. Both may return the same result, yet only one triggers P's interceptor.

The declared type **Service** only states that the object is API-compatible; it does not prove the object is Core, a proxy, or any specific implementation. That is why APIs should be designed around stable interfaces, while AOP coverage tests must verify the actual reference handed to the caller.

## 3. Reference Identity: The `==` Operator

For object references in Java, **==** returns true when two references point to the same object (or both are null), rather than comparing business data.

In the wrapper model:

~~~text
P == T    --> false
P == P    --> true

Create P1 and P2 as two new wrappers both delegating to T:
P1 == P2  --> false
P1 == T   --> false
P2 == T   --> false
~~~

Two proxies over the same target can observe the same business state and return values. They remain distinct objects if created by two separate instance allocations.

**Logical identity** is a different question. A service may represent a capability; an entity may have a fixed ID. Two objects representing the same entity might need to be treated as equivalent under the domain contract, but that **does not change the result of `==`**.

A proxy recreated after a configuration change will have a new object identity even though the old target still exists. This affects reference-keyed caches, monitor synchronization, instance-attached metrics, and lifecycle.

## 4. `equals` Is Not the Same as `==`

Object's default **equals** has identity semantics when a class does not override it, whereas a business class may compare IDs or value fields. A proxy can forward `equals` to its InvocationHandler, and the handler deliberately chooses a policy.

| Question | Mechanism | Note |
|---|---|---|
| Are P and T the same object? | P == T | False if wrapper/target are separate |
| Does P consider T equal? | P.equals(T) | Depends on implementation |
| Does T consider P equal? | T.equals(P) | May differ if written incorrectly |
| Do P and T have the same class? | P.getClass() == T.getClass() | Usually false for JDK interface proxies |
| Does P implement Service? | P instanceof Service | Can be true |
| Is P a Core object? | P instanceof Core | False in the JDK proxy example |

### 4.1. The Equality Contract

Java requires `equals` to have these properties:

- **Reflexive:** x.equals(x) is true.
- **Symmetric:** x.equals(y) and y.equals(x) agree.
- **Transitive:** if x equals y and y equals z, then x equals z.
- **Consistent:** does not change arbitrarily if compared data has not changed.
- **Non-null:** x.equals(null) is false.
- If x.equals(y), then x.hashCode() must equal y.hashCode().

### 4.2. Danger of Forwarding `equals` Down to Target

A handler might be written with the idea:

~~~text
P.equals(X) := T.equals(X)
~~~

With T using default identity equality:

~~~text
P.equals(T) = T.equals(T) = true
T.equals(P) = false
~~~

This **breaks symmetry**. Therefore, you must not mechanically forward all methods, including Object.equals.

Reasonable strategies:

1. **Wrapper identity:** the proxy equals only itself, with identity-based hashCode.
2. **Logical equality by domain key:** ensure all participating classes share a symmetric/transitive contract.
3. **Separate domain key:** use an independent ID/value object for caching and business logic, keeping wrapper identity separate.

For many services lacking entity keys, option 1 is easiest to control; when logical identity is needed, option 3 is usually clearer. There is no universal solution for every domain.

## 5. `hashCode` and `IdentityHashMap`

**P.hashCode()** may be handled by InvocationHandler; it does not necessarily equal **System.identityHashCode(P)**. Identity hash is a numeric value from identity hashing rules, **not an absolute unique identifier** because collisions can occur.

**HashMap** and **HashSet** rely on equals/hashCode. **IdentityHashMap** distinguishes keys by reference equality. In the wrapper model, P and T are two distinct keys in IdentityHashMap, even if an equality policy treats them as equal.

Conceptual example:

~~~text
map.put(P, "tracked")
map.get(P) --> "tracked"
map.get(T) --> may miss if equality differs
~~~

If a cache should group multiple proxies for the same logical entity/service, use an **immutable business key** and document its meaning, rather than relying on class names or proxy identityHashCode.

### 5.1. `toString` Does Not Represent Identity

A handler may return **TrackedProxy** for toString; two different proxies can return the same name. Do not use toString as a unique ID, database key, correlation key, or proof that P == T.

## 6. Runtime Class and Type Compatibility

A **JDK dynamic proxy** implements the interfaces requested from the factory. It does not become an instance of the concrete target class merely because it delegates to the target.

A typical situation:

~~~text
                 Service interface
                  /            \
          Core target T        JDK proxy P
          implements           implements
~~~

Consequences in the sample program:

- P instanceof Service is true.
- T instanceof Service is true.
- P instanceof Core is false.
- P.getClass() == T.getClass() is false.
- P == T is false.

Do not attempt to cast a JDK interface proxy to Core to invoke methods not in the interface. Likewise, do not use the generated proxy class name as a source of truth about implementation; that name can vary across platforms and versions.

### 6.1. Subclass Proxies Differ

A class-based proxy can be a subclass of the concrete implementation, making **P instanceof Core** potentially true if the engine/type allows. Yet `instanceof` still does not prove **P == T**. Some engines use the subclass proxy as the main receiver; some keep a separate delegate target.

### 6.2. Bytecode Weaving Differs From Proxies

A bytecode weaver can directly instrument the **execution join point** of Core.method. In that case, no separate P is needed for advice. If code calls an internal method inside the woven class, execution advice may still run depending on the engine/pointcut. Do not apply JDK proxy limitations to all AOP.

## 7. Object Methods and `InvocationHandler`

A JDK dynamic proxy **InvocationHandler** can receive calls to **equals, hashCode, and toString**. It also receives methods invoked through the Service interface, including runtime Object[] args.

The handler must decide clearly:

~~~text
if method == equals:
    return proxy == other
if method == hashCode:
    return identityHashCode(proxy)
if method == toString:
    return "TrackedProxy"
otherwise:
    run advice
    invoke target method
~~~

This is pseudocode, not standalone Java.

A call to proxy.toString() does not necessarily go through default Object.toString code; the handler can return a custom string. A call to proxy.equals(target) must not be assumed to delegate directly to target.equals(target).

Object methods such as getClass, wait, and notify have their own platform semantics; do not equate all Object methods with the methods forwarded to the handler by a JDK dynamic proxy.

## 8. Runnable Java 17 Example: P and T Have Different Identities

The following program uses **JDK dynamic proxy** to directly observe:

- P and T have different references/classes.
- P implements Service but is not Core.
- P handles equals/hashCode/toString according to an identity policy.
- Target returns **this**, which can leak reference T.
- T's self-invocation does not return to handler P.
- Interception count differs from target body execution count.

Create **`ProxyIdentityDemo.java`**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.concurrent.atomic.AtomicInteger;

public class ProxyIdentityDemo {
    interface Service {
        int run(int value);
        void internal();
        Service self();
    }

    static final class Core implements Service {
        private int runs;
        private int internals;

        @Override
        public int run(int value) {
            runs++;
            System.out.println("core: run " + value);
            internal();
            return value * 2;
        }

        @Override
        public void internal() {
            internals++;
            System.out.println("core: internal");
        }

        @Override
        public Service self() {
            return this;
        }
    }

    static Service observe(Service target, AtomicInteger observedCalls) {
        return (Service) Proxy.newProxyInstance(
            Service.class.getClassLoader(),
            new Class<?>[] {Service.class},
            (proxy, method, args) -> {
                if (method.getDeclaringClass() == Object.class) {
                    return switch (method.getName()) {
                        case "equals" -> proxy == args[0];
                        case "hashCode" -> System.identityHashCode(proxy);
                        case "toString" -> "TrackedProxy";
                        default -> throw new UnsupportedOperationException();
                    };
                }

                observedCalls.incrementAndGet();
                System.out.println("advice: " + method.getName());
                try {
                    return method.invoke(target, args);
                } catch (InvocationTargetException e) {
                    throw e.getCause();
                }
            });
    }

    public static void main(String[] args) {
        Core core = new Core();
        AtomicInteger calls = new AtomicInteger();
        Service observed = observe(core, calls);

        System.out.println("proxy == target: " + (observed == core));
        System.out.println("proxy instanceof Service: " + (observed instanceof Service));
        System.out.println("proxy instanceof Core: " + (observed instanceof Core));
        System.out.println("target instanceof Service: " + (core instanceof Service));
        System.out.println("same runtime class: " + (observed.getClass() == core.getClass()));
        System.out.println("proxy.equals(proxy): " + observed.equals(observed));
        System.out.println("proxy.equals(target): " + observed.equals(core));
        System.out.println("target.equals(proxy): " + core.equals(observed));
        System.out.println("hashCode uses proxy identity: "
            + (observed.hashCode() == System.identityHashCode(observed)));
        System.out.println("proxy.toString(): " + observed);

        System.out.println("proxy.self() == target: " + (observed.self() == core));
        System.out.println("proxy.self() == proxy: " + (observed.self() == observed));

        System.out.println("through proxy:");
        System.out.println("result=" + observed.run(3));

        System.out.println("through returned target:");
        System.out.println("result=" + observed.self().run(4));

        System.out.println("direct target:");
        System.out.println("result=" + core.run(5));

        System.out.println("direct proxy internal:");
        observed.internal();

        System.out.println("core runs=" + core.runs);
        System.out.println("core internals=" + core.internals);
        System.out.println("intercepted calls=" + calls.get());
    }
}
~~~

Compile and run on Java 17:

~~~bash
javac --release 17 ProxyIdentityDemo.java
java ProxyIdentityDemo
~~~

**Exact stdout:**

~~~text
proxy == target: false
proxy instanceof Service: true
proxy instanceof Core: false
target instanceof Service: true
same runtime class: false
proxy.equals(proxy): true
proxy.equals(target): false
target.equals(proxy): false
hashCode uses proxy identity: true
proxy.toString(): TrackedProxy
advice: self
proxy.self() == target: true
advice: self
proxy.self() == proxy: false
through proxy:
advice: run
core: run 3
core: internal
result=6
through returned target:
advice: self
core: run 4
core: internal
result=8
direct target:
core: run 5
core: internal
result=10
direct proxy internal:
advice: internal
core: internal
core runs=3
core internals=4
intercepted calls=5
~~~

### 8.1. P == T Is False Yet Both Share Service

**observed** is a dynamic proxy object; **core** is a Core instance. Both implement Service, so callers can invoke run/internal/self through the interface. Yet the JVM recognizes them as two distinct objects and two distinct runtime classes.

### 8.2. Proxy Equality Is Defined in the Handler

The handler deliberately defines P.equals(P) as true, P.equals(T) as false, and P.hashCode() using identityHashCode(P). Core does not override equals, so T.equals(P) is false. This is a **demo policy**, not an invariant answer for all proxies.

### 8.3. Returning `this` Exposes the Target

Core.self returns **Core's `this`** reference, not P. The handler passes the result through untouched. Therefore:

~~~text
observed.self() -> handler -> core.self() -> Core T
~~~

Subsequently, observed.self().run(4) calls directly on T, so **advice: self** appears, but **advice: run** does not appear for that call.

Some engines may choose to return the proxy when a target method returns `this`, depending on the engine's contract and capabilities; this **must not be assumed**.

### 8.4. Self-Invocation Bypasses JDK Proxy

Core.run calls internal() on Core itself. The handler does not receive that internal call. However, observed.internal() invoked by the caller through the proxy is observed by the handler.

Consequently:

- **core runs=3**: the `run` body ran 3 times.
- **core internals=4**: three self-calls from `run` and one call through the proxy.
- **intercepted calls=5**: three `self` calls, one `run`, one `internal` through the proxy.

**Advice invocation count does not equal method execution count** in this model.

### 8.5. Exception Propagation

Method.invoke can wrap target-thrown exceptions in InvocationTargetException. The handler unwraps the cause to propagate the business error properly, avoiding altering the exception contract merely due to an interceptor.

## 9. How Can a Target Reference Escape the Proxy?

Not only via `self()`:

1. A factory supplies both target T and proxy P to two different components.
2. A target method returns `this`, and the handler returns the raw T object.
3. The target registers `this` into a registry, listener, or event bus.
4. A callback/lambda/method reference captures receiver T before P is created.
5. A component instantiates Core directly with `new`, bypassing the proxy-providing factory.
6. An API exposes the target object via reflection/introspection when code has permission.
7. A caller kept reference T during system wiring, even though another caller received P.

Each case can bypass concerns attached only to P. If AOP enforces mandatory security or auditing policies, you must control every path that can invoke T, or use a mechanism with appropriate, verified coverage.

### 9.1. Fluent APIs

A builder method often returns `this`:

~~~java
Service configure(int level) {
    this.level = level;
    return this;
}
~~~

This is an incomplete illustrative snippet. If P delegates `configure` to T and returns the raw reference T, the chain:

~~~text
P.configure(3).execute()
~~~

may intercept only `configure`, while `execute` runs directly on T. Some proxy engines have specific policies for `return this`; test explicitly rather than guessing.

### 9.2. Callbacks and Method References

If a callback closes over T, future invocations may still go straight to T without passing through P. For advice to run, callbacks must be structured to hold the appropriate proxy, or execution must be instrumented at points the engine supports.

## 10. `this`/`target` in Pointcuts Are Not Automatically P/T

An AOP language may have **this** and **target** pointcut designators. However, their meanings are tied to the **join point kind**, not variable names inside InvocationHandler.

In a model such as AspectJ:

- At a method-call join point, **this** is usually the object executing caller-side code; **target** is the receiver being called, if any.
- At a method-execution join point of an instance method, **this** and **target** are usually the object executing the method.
- In a static context, some points have no instance `this`/`target`.

~~~text
Caller C calls object T.work()

Call join point:
    this ≈ C, target ≈ T

Execution join point:
    this ≈ T, target ≈ T
~~~

This diagram is a conceptual description in a model with call/execution join points, not the universal semantics of every AOP tool.

With a JDK dynamic proxy, InvocationHandler's **proxy** parameter is object P passed to the handler by the JDK, while the **target** variable is usually reference T held by the handler. **Do not map those two variables to the `this`/`target` designators of every pointcut language**.

### 10.1. Per-This and Per-Target

Some AOP models support instantiating aspects per `this` or per `target` at join points. For instance, at a call join point, **per-this** might distinguish callers C1/C2, while **per-target** attaches state to T.

If multiple wrappers P1/P2 delegate to T, you must clearly decide whether state/metrics belong to the wrapper, target, caller, or logical entity; do not deduce a mapping solely from the names `per-this`/`per-target`.

## 11. Proxy Identity and `synchronized`

Java uses the **receiver object's monitor** with `synchronized`:

~~~java
synchronized (proxy) {
    // lock P
}

synchronized (target) {
    // lock T
}
~~~

The illustrative snippet requires `proxy` and `target` variables to be defined. If P and T are two objects, **they are two different monitors**, even when P.equals(T) is customized to return true.

A caller holding P's monitor does not automatically protect mutable fields in T from other code doing `synchronized(T)`. Choose a single stable lock shared across all paths, or place synchronization where the invariant is actually owned.

Object.wait/notify operations are also tied to an object's monitor, not `equals`. You cannot wait on P and notify on T while treating them as the same monitor.

### 11.1. Concurrency and Interceptor State

P may hold counters, caches, or a mutable handler. If multiple threads call through P, the handler must be designed to be thread-safe per contract. A target T delegated to by multiple proxies P1/P2 can still have races on business fields if T is not thread-safe.

A proxy does not automatically synchronize every method merely by existing.

## 12. State, Lifetime, and Garbage Collection

A wrapper usually creates an object graph:

~~~text
Caller -> Proxy P -> Handler H -> Target T
~~~

If Caller holds P and H holds T via a strong reference, T remains reachable. Yet T can also stay alive via another reference after P is no longer used.

Questions to answer:

- Is the proxy created per request or reused?
- Does the target hold per-request, session, or application state?
- Do multiple proxies share the same target?
- Does the handler hold a strong reference to the target, or retrieve it from another provider?
- Does a callback keep an old P reference or old T reference?
- Does a cache use P's identity as a key or a stable business key?
- Does any classloader/cache retain generated proxy classes longer than expected?

A WeakHashMap keyed by P does not automatically share T's lifecycle; values can indirectly retain keys or handlers can hold other strong references. Analyze object-graph reachability rather than guessing from the proxy's name.

## 13. Multiple Proxy Layers Complicate Identity and Advice Counts

~~~text
Caller -> P2 (tracing) -> P1 (authorization) -> T (business)
~~~

In the wrapper model, P2, P1, and T can all be three distinct object references. A caller using P2 goes through tracing and authorization; a caller holding P1 lacks P2's tracing; a caller holding T skips both interceptors.

If P2 short-circuits, P1/T may not run. If P2 retries, P1/T may run multiple times for a single caller invocation. Thus you must distinguish:

- Entries into the outer proxy.
- Entries into the inner proxy.
- Target executions.
- Self-calls not going through the proxy.
- Observed results/exceptions.

Do not sum all counters together and call that the request count.

### 13.1. Equality Across Multiple Proxies

If P2 forwards `equals` to P1, and P1 forwards to T, discrepancies can arise between P2.equals(T), T.equals(P2), and hashCode. Maintain a consistent policy and use a separate domain key for business-identity comparisons.

## 14. Caching, Reflection, and Serialization

### 14.1. Object-Keyed Caches

A HashMap keyed by proxy may miss when queried with the target; an IdentityHashMap definitely separates P and T in the separate-wrapper model. If the intent is the same entity, use an immutable entity ID.

### 14.2. Reflection

An annotation resolver reading P.getClass() may receive the generated proxy class instead of Core. A JDK proxy InvocationHandler may receive the `Method` from the interface, while the annotation sits on the implementation method. The metadata source must be identified accurately: interface contract, implementation, or join point description.

### 14.3. Serialization

Serializing/deserializing a proxy does not mean preserving reference identity. Serializability also depends on the handler/target and technology contract; the result is typically a new object if serialization is supported. Test equality, state, caches, and wiring after deserialization rather than expecting P == old P.

### 14.4. Classloaders

Java class identity involves binary name and defining ClassLoader. Two interfaces/classes with the same name from different loaders may be type-incompatible. A proxy factory must use a loader that can see the requested interfaces, while binding/matching must respect classloader context.

## 15. Applying This to AOP Concerns

| Concern | Identity/coverage question to ask |
|---|---|
| Tracing | Which calls skip the proxy and lose events? |
| Metrics | Do counters measure proxy invocations or target executions? |
| Authorization | Can an escaped target reference bypass the policy? |
| Cache | Is caching keyed by wrapper identity or business key? |
| Retry | How many times does one caller call execute the target? |
| Logging | Does P's `toString`/`getClass` mislead about the implementation? |
| Audit | Are there internal/direct paths missing mandatory events? |
| Concurrency | Locked on P or T; do both paths share the same monitor? |
| Lifecycle | Does a newly created P retain an old T or old handler? |

For a mandatory concern, verifying coverage across real call paths matters more than advice code running in a single happy-path test.

## 16. Verification Procedure for an AOP Proxy

1. **Identify the strategy**: JDK interface proxy, decorator, subclass proxy, or bytecode weaving.
2. **Draw the object graph**: who holds P, who holds T, where the handler delegates.
3. **Check reference identity**: P == T in the specific model.
4. **Check runtime type**: `instanceof` interface/class, `getClass`.
5. **Check equality/hashCode**: reflexive/symmetric/transitive, hash consistency.
6. **Check direct vs. proxied calls**: exact interceptor and target counts.
7. **Check self-invocation and `return this`**: which reference is returned and whether chaining bypasses.
8. **Check callbacks and multiple proxies**: whether callers receive the right boundary.
9. **Check concurrency**: which lock protects which state.
10. **Check exceptions**: reflection wrappers and advice failures.
11. **Check lifecycle/cache**: replacing proxy, replacing target, serialization if applicable.
12. **Write integration tests** for positive and negative join point coverage.

To avoid breaking equality, write dedicated tests using HashMap, IdentityHashMap, two proxies wrapping the same target, and proxy/target on both sides of `equals`.

## 17. Suggested Test Matrix

| Scenario | Expectation to verify |
|---|---|
| P and T as separate wrappers | P == T is false |
| Two proxies over same target | P1 == P2 is false if two objects created |
| JDK proxy | P instanceof interface is true |
| JDK interface proxy vs Core | P instanceof Core is false |
| Equals/hashCode | Follows Java contract and chosen policy |
| ToString | Do not treat text as identity |
| Return this | Returns raw T or mapped back to P? |
| Fluent chain | Does the next step still go through the handler? |
| Target self-call | Is the handler bypassed? |
| Direct target call | Does it miss a mandatory policy? |
| Multiple proxy layers | Correct advice counts and ordering |
| Target exception | Does handler unwrap/propagate appropriately? |
| synchronized(P)/synchronized(T) | Do not confuse the two monitors |
| Cache/Map keyed by P | Can it be looked up by T according to policy? |
| Recreate proxy | How do reference identity and cache keys change? |
| Reflection annotation | Reading interface or implementation? |
| Different classloader | Is the generated proxy type compatible? |

## 18. Common Mistakes

**Mistake 1:** Treating proxy and target as one object because they share an interface.

**Mistake 2:** Treating the proxy as a full clone of the target when it may only delegate.

**Mistake 3:** Treating `equals` as always equivalent to `==` or vice versa.

**Mistake 4:** Forwarding `equals` one-way, breaking symmetry.

**Mistake 5:** Treating `identityHashCode` as a unique ID.

**Mistake 6:** Casting a JDK interface proxy to an implementation class.

**Mistake 7:** Using `proxy.getClass` to look up annotations present only on the target class.

**Mistake 8:** Target returning `this` causing target leakage, making subsequent calls bypass advice.

**Mistake 9:** Treating target self-invocation as a proxy invocation.

**Mistake 10:** Synchronizing on P and assuming it protects T.

**Mistake 11:** Treating `perthis`/`pertarget` as other names for proxy/target regardless of join point.

**Mistake 12:** Using proxy reference as a domain ID for caching.

**Mistake 13:** Multiple proxies delegating to T while counters are assumed unified.

**Mistake 14:** Assuming every class-based proxy has two separate objects.

**Mistake 15:** Testing only return values without testing advice invocation counts.

**Mistake 16:** Letting raw targets escape when mandatory interceptors are required.

## 19. Review Questions and Answers

**Q1.** Two variables both have compile-time type Service. Are they guaranteed to be `==`?

**A:** No; they can hold different P and T.

**Q2.** P != T yet both return the same `getBalance` result. Is that contradictory?

**A:** No; P may delegate directly to T.

**Q3.** P.equals(T) is true, T.equals(P) is false — what is wrong?

**A:** Violates the symmetry of `equals`.

**Q4.** Does IdentityHashMap merge P and T when `equals` returns true?

**A:** No; it uses reference identity.

**Q5.** Why does `observed.self().run(4)` in the demo have no `advice: run`?

**A:** `self` returns target T, so `run` is invoked directly on T.

**Q6.** Why doesn't the handler receive another event when Core.run calls `internal`?

**A:** Self-invocation on T does not pass through proxy reference P.

**Q7.** If P instanceof Service is true, must P instanceof Core be true?

**A:** No; a JDK dynamic proxy is not a Core instance.

**Q8.** Do `synchronized(P)` and `synchronized(T)` share the same monitor if P.equals(T) is true?

**A:** No; monitors depend on reference identity.

**Q9.** Does pointcut `this()` at a method-call join point always denote P?

**A:** No; it may denote the caller object per the AOP language's semantics.

**Q10.** Does a subclass proxy with `instanceof Core` true prove it has the same reference as T?

**A:** No; type relationship differs from object identity.

**Q11.** What should multiple proxies over T use for a shared cache by entity ID?

**A:** A stable domain key, not proxy references by default.

**Q12.** Can a proxy enforce mandatory permission checks while still letting callers hold the raw T?

**A:** Very risky; call paths to T can bypass checks. Appropriate boundaries and coverage design are needed.

## 20. Summary Diagram

~~~text
                    Caller
                       |
                Service reference
                       |
                       v
                   Proxy P
               P's identity
               P's class
               P's equals/hashCode
                       |
                       v
                 Interceptor
                       |
                       v
                   Target T
               T's identity
               T's class
               T's business state
                       |
                       v
                  Method body
                       |
                       +-- return value
                       +-- throw exception
                       +-- return this (may return raw T)
                                   |
                                   v
                           Caller may bypass P
~~~

**Conclusion:** with a wrapper proxy and a separate target, **P != T by reference identity**, even though both can share the Service interface, business logic, and data. Equality is not automatically unified; runtime class, monitors, and lifecycle can differ; `return this`, direct references, and self-invocation can bypass the proxy. When using AOP, verify **the exact object receiving the call, the join point kind, the equality contract, and the limits of the interception mechanism**.

## References

- [Java SE 17 — Proxy](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Proxy.html): JDK dynamic proxies and Object methods.
- [Java SE 17 — InvocationHandler](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/InvocationHandler.html): proxy/Method/args parameters and exception contract.
- [Java SE 17 — Object](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Object.html): equals, hashCode, getClass, and monitors.
- [Java SE 17 — IdentityHashMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/IdentityHashMap.html): reference-based equality.
- [Java Language Specification, Java SE 17 — Expressions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html): reference comparison and dynamic method dispatch.
- [AspectJ Programming Guide](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html): this/target join point semantics and aspect instantiation models.
