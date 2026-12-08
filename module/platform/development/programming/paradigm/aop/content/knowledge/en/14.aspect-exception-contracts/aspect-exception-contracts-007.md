# Object Substitutability After Applying Aspects

## 1. Core Problem: Can an "Aspect-Applied" Object Still Replace the Original?

In **Aspect-Oriented Programming (AOP)**, an aspect can be combined with code via **weaving** or applied via a **proxy/decorator/interceptor**. Common goals include adding logging, tracing, metrics, resource management, authorization, retries, or caching without altering core logic.

However, applying an aspect can affect **return values**, **exceptions**, **execution timing**, **side-effect counts**, **object identity**, **runtime type**, **castability**, **concurrency**, **observation ordering**, and **lifecycle**. Consequently, you cannot simply observe "the code still compiles" or "the proxy implements the same interface" and conclude the aspect-applied object **fully substitutes** for the original object.

Central question:

> **For clients relying strictly on the published contract, does replacing an original object with an aspect-applied object/mechanism still preserve all observable behaviors the client is entitled to expect?**

This is the problem of **substitutability**, connected to the **Liskov Substitution Principle (LSP)**, Design by Contract, advice transparency, and abstraction boundaries. AOP can improve system quality, yet it can also break assumptions that held before the aspect was applied.

### What Will You Learn?

1. Distinguish **type assignability** from **behavioral substitutability**.
2. Analyze **preconditions**, **postconditions**, **invariants**, results, exceptions, side effects, and timing constraints.
3. Understand differences among **proxies**, **decorators**, and **direct weaving** regarding classes, types, and identity.
4. Evaluate `equals`, `hashCode`, `toString`, `getClass`, reflection, serialization, and concrete type checks.
5. Know when observational advice can be designed to be **transparent**, and when retry/cache/fallback/authorization intentionally alter the contract.
6. Distinguish **type-correct results** from **semantically valid results**, especially for `null`, `Optional`, primitives, checked exceptions, futures, and streams.
7. Identify limitations of **self-invocation** or proxy-bypassing call paths against promises that "every invocation is intercepted".
8. Design integration tests applying the same **contract test suite** to both the raw target and the wrapped object.
9. Run a **Java 17** example demonstrating a proxy that preserves interface behavior yet **differs in identity and runtime class**, alongside a buggy proxy that preserves types while breaking semantics.

**Scope:** This lesson covers general basic and advanced AOP. It does not assume every AOP engine uses one proxy mechanism or identical weaving rules.

## 2. Three Very Different Levels of "Substitutable"

### 2.1. Level 1 — Assignable to a Variable/Interface

Example:

~~~java
interface Store {
    String load(String key);
}
~~~

If an object `wrapped` implements `Store`, the caller can write:

~~~java
Store store = wrapped;
~~~

This is **compatibility at the type boundary**. It proves only that the object can be assigned to `Store`; it does not prove `load` returns the contracted contents, exceptions, or side effects.

A proxy can implement the same interface while returning an empty string for every key, swallowing storage errors, or overwriting data. The code still compiles, yet fails substitutability.

### 2.2. Level 2 — Preserving the Abstraction's Behavioral Contract

Suppose `Store.load("A")` promises:
- Return corresponding data if present.
- Throw `NotFound` when the key is valid yet absent.
- Throw `Unavailable` when storage fails, rather than turning it into `NotFound`.
- Do not mutate data on its own.
- Do not leak secret keys in logs.

A logging advice **can** preserve the contract if it observes strictly within limits, proceeds once, returns the intact result, or rethrows errors per contract. Conversely, a fallback "return empty string on all exceptions" breaks the distinction between *nonexistent*, *unreachable storage*, and *valid empty value*.

### 2.3. Level 3 — Indistinguishable Under Every Possible Observation

This is a much stronger level. An interface proxy may behave identically to the target on `Store`'s methods, yet:
- `wrapped == target` is `false`.
- `wrapped.getClass()` returns the proxy class, not the concrete target.
- Casting `(ConcreteStore) wrapped` can fail.
- `equals`, `hashCode`, and `toString` may differ.
- Reflection/serialization annotations or serialized formats may differ.
- Stack traces and timing/logging may differ due to added interceptors.

Therefore, "substitutable" must be stated **from the perspective of the client and the observations permitted by the contract**. Never promise a proxy is indistinguishable from the target under every Java observation.

## 3. LSP and Design by Contract with Aspects

The **Liskov Substitution Principle** is understood here as requiring that a new implementation or wrapped object can be used in place of the current abstraction **without making contract-abiding clients fail**.

Aspects typically needing verification:

| Contract Part | Original Object | What Advice/Proxy Must Consider |
| --- | --- | --- |
| **Precondition** | Condition caller must satisfy before invocation. | Does it unexpectedly require a stronger condition? |
| **Postcondition** | Condition guaranteed when the method completes successfully. | Are return, state, and side effects still right? |
| **Invariant** | Property that must hold across valid operations. | Do retry/cache/fallback cause inconsistent state? |
| **Failure contract** | Exceptions, error codes, exceptional completion. | Does it swallow, replace, wrap, or introduce unintended errors? |
| **Temporal contract** | When results and side effects are considered complete. | Does it block, promise early success, or alter async lifecycle? |
| **Ownership** | Who owns a resource or result. | Does advice close early, hold references too long, or return shared resources wrongly? |
| **Concurrency** | Thread safety, linearizability, reentrancy conditions. | Does advice state introduce data races, locks, or deadlocks? |
| **Identity/representation** | May callers rely on interface or concrete class? | Does the proxy break published assumptions? |

### 3.1. Do Not Unintentionally Strengthen Preconditions

A `read(key)` method accepts any non-null key. If a new aspect allows only keys starting with `"admin/"`, we have **narrowed the domain of valid inputs**. That may be an intentionally added security policy, yet it is no longer a transparent replacement for clients promised access to other keys.

If the API already advertised read permissions dependent on caller authorization, an authorization advice may accurately enforce the existing contract. Substitutability depends on the **published contract**, not an impression that "adding security is good".

### 3.2. Do Not Weaken Postconditions

If `deposit(5)` must increase `balance` by 5 and return the new balance, an advice returning `999` without invoking the target violates the postcondition even though the return type remains `int`.

A caching advice returning a stale balance can violate freshness/invariants; a retry advice depositing twice can violate a "credit exactly once" rule.

### 3.3. Preserve Observable State, Not Just Results

A method `void publish(Event e)` has no return value, yet has the contract "publish the event once on success". An advice returning normally while skipping `proceed()` cannot be deemed substitutable merely because the method returns `void`.

Likewise, if a method updates a DB and returns `true`, callers can observe the external DB; right return value with wrong side effect is still a violation.

### 3.4. Contracts Can Allow Different Implementations

LSP does not require implementations to have identical algorithms, CPU timings, or logging. If an interface only promises `get(id)` returns accurate data without promising object identity, a cache may alter latency or data source while still meeting the contract. If the interface promises "read directly from authoritative source, always fresh", stale caching may not be substitutable.

## 4. Target, Proxy, and Aspect: What Is Actually Being Replaced?

AOP techniques leave very different **runtime footprints**.

### 4.1. Delegating Interface Proxy

A proxy implements an interface and delegates to a target:

~~~text
Caller -> InterfaceProxy -> InvocationHandler/advice -> Target
~~~

**Substitutability:** callers relying on the interface can use the proxy if operations, exceptions, and state semantics are preserved. Still, the proxy is usually **not an instance** of the concrete target class and does not share its identity.

### 4.2. Decorator

A decorator implements the same abstraction and forwards to a target:

~~~text
Caller -> ObservedStore implements Store -> RealStore
~~~

Although decorators are hand-written and may avoid runtime code generation, issues of identity, ownership, nested calls, and result transformation still apply. Calling something a "decorator" does not automatically guarantee substitutability.

### 4.3. Class-Based Proxy

Some tools generate a subclass or generated class. The proxy may be assignable to the target base class, yet interception capability remains constrained by `final`, visibility, constructors, method dispatch, and engine specifics. A subclass relationship does not automatically guarantee target `equals`/`hashCode`, state initialization, or invariants.

**Do not state blanket rules** like "class proxies always substitute for concrete classes" or "self-invocation in every class proxy always bypasses". Such details must be verified on the actual implementation.

### 4.4. Source/Bytecode Weaving

An engine can **weave logic into method executions/call sites** instead of creating a new wrapper object. The target's class identity may remain that exact class, while code and behavior change.

This does not guarantee absolute substitutability: weaving can alter exceptions, results, lock contention, timing, stack traces, thread contexts, or side effects. Even when object identity is unchanged, the **behavioral contract** can still be broken.

### 4.5. Runtime Instrumentation / Load-Time Weaving

Classes can be transformed during loading or at runtime if the tool supports it. Timing and scope of transformation affect classloaders, modules, and existing instances, and observable contracts must still be verified. Do not treat "bytecode was transformed" as proof that behavior was preserved.

## 5. Interface Compatibility Does Not Mean Concrete Compatibility

Suppose:

~~~java
interface CounterPort {
    int add(int step);
}

final class CounterImpl implements CounterPort {
    @Override
    public int add(int step) { /* implementation */ return 0; }
}
~~~

If a JDK dynamic proxy implements `CounterPort`, a caller knowing only `CounterPort` can invoke `add`. However:

~~~java
CounterPort wrapped = createProxySomehow(); // illustrative code
CounterImpl concrete = (CounterImpl) wrapped; // may fail cast at runtime
~~~

This is an **illustrative snippet**, not a complete runnable program. The cast is not guaranteed because a JDK proxy is a distinct object that does not extend `CounterImpl`.

### 5.1. How Far Does "Programming to an Interface" Help?

If all legitimate clients use `CounterPort` exclusively without demanding the concrete class, proxies have a favorable compatibility boundary. In real projects, however, there may be:
- Reflection reading annotations on the implementation.
- Serialization requiring the concrete type.
- Frameworks or native libraries expecting the exact class.
- Code relying on identity or class names.
- Overload resolution or APIs taking the concrete type.
- Methods absent from the interface.
- Contracts around finalizers, constructors, or resource ownership.

When substituting an interface proxy, **audit those requirements** instead of just fixing compiler errors.

### 5.2. An Interface May Be Too Narrow for Callers' Needs

If a client needs a `close()` method that exists only on the concrete target, an interface proxy will not expose it unless the interface/wrapper declares it. When designing a proxy boundary, ensure the interface includes **all contracted operations**, including lifecycle operations.

### 5.3. Runtime Types and Generic Types Differ

A `List<Store>` can hold targets or proxies of the same interface. When a caller retrieves an element and casts to `ConcreteStore`, it can still fail. Generics guarantee only what the compiler knows about declared types; they do not automatically make a proxy a concrete subtype.

## 6. Identity, `equals`, `hashCode`, `toString`, and `Object` Methods

In Java, clients do more than call business methods. They can:
- Use objects as keys in `HashMap`/`HashSet`.
- Compare with `==` or `equals()`.
- Log `toString()`.
- Take `System.identityHashCode()`.
- Call `getClass()` or reflection to inspect annotations.
- Synchronize on the object's monitor.
- Use object identity as a token or correlation key.

Applying a proxy can alter these behaviors.

### 6.1. `==` Cannot Be Faked Between Two Distinct Objects

If `proxy` and `target` are two different objects, then:

~~~text
proxy == target  -> false
~~~

A custom `equals()` method can deem two objects equivalent by value, yet **it cannot make the `==` operator treat them as the same reference**. If a client contract depends on target identity, a separate delegating proxy cannot achieve complete transparency for that observation.

### 6.2. `equals()` Must Preserve Symmetry, Transitivity, and Consistency

If a proxy returns `true` when compared with the target, yet `target.equals(proxy)` returns `false`, the pair violates **symmetry** in `Object.equals`. This causes bugs in collections and caches.

Do not "fix" it naively with "make `proxy.equals(target)` always true". Design an equality strategy for the entire abstraction, considering symmetry, transitivity, consistency, and the fact that other code might still hold the raw target.

### 6.3. `hashCode()` Must Be Consistent with `equals()`

If two objects are equal, their hash codes must be equal under the Java contract. If a proxy uses a new hash code while `equals` links it to the target, map/set behavior breaks.

One strategy is **proxy identity semantics**: the proxy equals only itself, and `hashCode` uses the proxy's identity. This is valid in Java, yet **differs** from clients comparing targets by value or original identity. Choose according to the contract.

### 6.4. `toString()` Is Also Observable

If callers expect a target debug string, returning `"Proxy@..."` can change logs or snapshots. If the target's `toString` has side effects or reads sensitive data, blindly delegating it in the proxy may also be unsafe.

### 6.5. How Do JDK Proxies Handle `Object` Methods?

A JDK dynamic proxy `InvocationHandler` can receive invocations for `equals`, `hashCode`, and `toString`. The handler must adopt a clear policy for those methods rather than blindly delegating every `Method` to the target.

In particular, `getClass()` is a `final` method on `Object` and reflects the **actual runtime class of the receiver**. It does not turn a proxy into the target class. Other `Object` methods with monitor/lifecycle semantics should not be conflated with business interception.

### 6.6. Equality of Proxy and Target: One Answer May Not Fit Every Client

If one client group expects the proxy to have its own identity as a distinct lifecycle component, another expects proxy and target to be `equals`, and a third uses `==`, those requirements conflict. Design the **abstraction boundary** explicitly rather than promising "every comparison behaves identically".

## 7. Runtime State, Ownership, and Referential Transparency

A delegating proxy typically holds a **strong reference** to its target. If the proxy lives for the application's lifetime, the target may also live longer than intended. That is a lifecycle difference observable by resource-sensitive clients.

### 7.1. Who Owns the Target?

Questions to clarify:
- May callers retain and invoke the target directly?
- Is the proxy the sole owner of the target?
- When the proxy is closed, must the target also be closed?
- If one target is wrapped in multiple proxies, which proxy has authority to close the resource?
- If the target is a shared singleton, is closing one decorator allowed to close the target?

Do not automatically close a resource owned by someone else merely because the wrapper implements `AutoCloseable`.

### 7.2. Aspects Should Not Retain Results/Requests Indefinitely

A shared aspect storing `lastArguments`, `lastResult`, `lastException`, or `lastTarget` can pin large object graphs. Substitutability also has a performance/resource dimension: a target previously collected promptly now suffers unbounded memory retention when wrapped by an aspect.

Observers should retain minimal data, bound cache cardinality, clean up `ThreadLocal`, and unsubscribe listeners/callbacks when scopes end.

### 7.3. A Wrapper Can Affect Classloader Reclamation

In plugin systems, a host registry holding proxy/aspect metadata from an old module can keep the old classloader reachable. Do not assume unloading a plugin means every object has been GC'd. Inspect retained paths and ensure explicit lifecycle removal.

### 7.4. Referential Transparency Is Not Required for Every Method

A pure function can guarantee same input -> same result and no side effects; a state-mutating command cannot. Do not apply pure-function rules to every method when evaluating substitutability.

What must be preserved is **what the client is entitled to rely on**: for pure methods, altering results or adding side effects breaks the contract; for commands, performing the right side effects is part of the contract.

## 8. Preserving Return Values and Exception Contracts

### 8.1. Primitives and Sentinels

A method returning `int` may use `0`, `-1`, or a specific range per contract. An advice returning `0` on failure to "guarantee an int" turns failures into successes. With a JDK interface proxy, a handler returning `null` for a primitive can also cause unboxing failure.

### 8.2. `Optional.empty()` Differs from an Exception

`Optional.empty()` can mean **not found**, whereas an exception means **unable to query**. A fallback advice replacing a storage failure with empty can mislead callers into taking wrong actions.

### 8.3. `void` Still Has Postconditions

`void commit()` returns no value, yet must preserve commit state, execution count, and error handling. An advice skipping the target and returning normally can severely violate the contract.

### 8.4. Exception Type, Cause, and Timing

If the target throws `IllegalArgumentException` for invalid input, a purely observational proxy should propagate the exact error type per contract. If an around advice wraps all errors in `RuntimeException`, callers catching `IllegalArgumentException` break.

In JDK reflection, `Method.invoke` wraps exceptions thrown by the target in `InvocationTargetException`; an observational handler typically needs to unwrap `getCause()` and rethrow. For checked exceptions through a proxy, types invalid under the interface method signature can be wrapped in `UndeclaredThrowableException`. Do not rely on "accidental" runtime error types without a clear contract.

### 8.5. Return Identity and Mutability

An advice creating a copy of the result can break a "returns same instance" contract; an advice returning the same mutable instance to multiple callers can break a "defensive copy" contract. Even when `equals` returns true, identity and ownership can differ.

### 8.6. Generic Erasure

An interceptor returning `List<Integer>` for a `List<String>` API via raw cast can cross the `Object` boundary and throw `ClassCastException` when the caller reads an element. Substitutability requires preserving **inner element types**, not just the runtime container type.

### 8.7. Result Transformations Must Be Published

Normalization, masking, caching, or fallback advice can legitimately alter returns if **that is the new published contract**. Tests must then verify the new contract rather than calling the advice "completely transparent".

## 9. Runnable Java 17: Interface Compatibility vs. Concrete Class Compatibility

The following example uses a **JDK dynamic proxy** around `BalancePort`. The `audited` proxy preserves business behavior when callers use the interface: it invokes the target **once**, returns the intact result, and rethrows original errors. The handler defines `equals/hashCode/toString` using **the proxy's own identity**.

Next, a `broken` proxy intentionally returns `999` for `deposit(5)` without calling the target. The result has the right `int` type, yet fails to perform the balance-updating side effect and violates the postcondition.

Create the file **`AopSubstitutabilityDemo.java`**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.Optional;

public class AopSubstitutabilityDemo {
    interface BalancePort {
        int deposit(int amount);
        int balance();
        Optional<String> owner();
        void reset();
    }

    static final class Ledger implements BalancePort {
        private int cents = 10;

        @Override
        public int deposit(int amount) {
            System.out.println("TARGET deposit " + amount);
            if (amount < 0) {
                throw new IllegalArgumentException("negative amount");
            }
            cents += amount;
            return cents;
        }

        @Override
        public int balance() {
            System.out.println("TARGET balance");
            return cents;
        }

        @Override
        public Optional<String> owner() {
            System.out.println("TARGET owner");
            return Optional.of("A");
        }

        @Override
        public void reset() {
            System.out.println("TARGET reset");
            cents = 0;
        }
    }

    static BalancePort audited(BalancePort target) {
        return (BalancePort) Proxy.newProxyInstance(
                BalancePort.class.getClassLoader(),
                new Class<?>[] { BalancePort.class },
                (proxy, method, args) -> {
                    if (method.getDeclaringClass() == Object.class) {
                        return switch (method.getName()) {
                            case "equals" -> proxy == args[0];
                            case "hashCode" -> System.identityHashCode(proxy);
                            case "toString" -> "AuditedBalanceProxy";
                            default -> throw new UnsupportedOperationException(
                                    method.getName());
                        };
                    }

                    System.out.println("ADVICE before " + method.getName());
                    try {
                        Object result = method.invoke(target, args);
                        System.out.println("ADVICE return " + method.getName());
                        return result;
                    } catch (InvocationTargetException wrapped) {
                        Throwable cause = wrapped.getCause();
                        System.out.println("ADVICE throw " + method.getName()
                                + " " + cause.getClass().getSimpleName());
                        throw cause;
                    }
                }
        );
    }

    static BalancePort broken(BalancePort target) {
        return (BalancePort) Proxy.newProxyInstance(
                BalancePort.class.getClassLoader(),
                new Class<?>[] { BalancePort.class },
                (proxy, method, args) -> {
                    if ("deposit".equals(method.getName())) {
                        System.out.println("BROKEN skip deposit");
                        return 999;
                    }
                    return method.invoke(target, args);
                }
        );
    }

    static void runClient(BalancePort port) {
        System.out.println("CLIENT deposit=" + port.deposit(5));
        System.out.println("CLIENT balance=" + port.balance());
    }

    public static void main(String[] args) {
        Ledger target = new Ledger();
        BalancePort proxy = audited(target);

        System.out.println("TYPE interface=" + (proxy instanceof BalancePort));
        System.out.println("TYPE concrete=" + (proxy instanceof Ledger));
        System.out.println("IDENTITY same=" + (proxy == target));
        System.out.println("EQUALS reflexive=" + proxy.equals(proxy));
        System.out.println("EQUALS target=" + proxy.equals(target));
        System.out.println("STRING " + proxy);

        System.out.println("CLIENT owner=" + proxy.owner());
        runClient(proxy);

        try {
            proxy.deposit(-2);
        } catch (IllegalArgumentException error) {
            System.out.println("CLIENT rejected=" + error.getMessage());
        }

        proxy.reset();
        System.out.println("CLIENT resetState=" + proxy.balance());

        BalancePort invalid = broken(target);
        System.out.println("BROKEN returned=" + invalid.deposit(5));
        System.out.println("TARGET actualBalance=" + target.balance());

        try {
            Ledger concrete = (Ledger) proxy;
            System.out.println(concrete);
        } catch (ClassCastException error) {
            System.out.println("CAST to Ledger failed");
        }
    }
}
~~~

Compile and run:

~~~bash
javac AopSubstitutabilityDemo.java
java AopSubstitutabilityDemo
~~~

**Expected stdout, in exact order:**

~~~text
TYPE interface=true
TYPE concrete=false
IDENTITY same=false
EQUALS reflexive=true
EQUALS target=false
STRING AuditedBalanceProxy
ADVICE before owner
TARGET owner
ADVICE return owner
CLIENT owner=Optional[A]
ADVICE before deposit
TARGET deposit 5
ADVICE return deposit
CLIENT deposit=15
ADVICE before balance
TARGET balance
ADVICE return balance
CLIENT balance=15
ADVICE before deposit
TARGET deposit -2
ADVICE throw deposit IllegalArgumentException
CLIENT rejected=negative amount
ADVICE before reset
TARGET reset
ADVICE return reset
ADVICE before balance
TARGET balance
ADVICE return balance
CLIENT resetState=0
BROKEN skip deposit
BROKEN returned=999
TARGET balance
TARGET actualBalance=0
CAST to Ledger failed
~~~

### 9.1. `"TYPE interface=true"` Yet `"TYPE concrete=false"`

`proxy` is a JDK-generated proxy object implementing `BalancePort`, so it can be passed to `runClient(BalancePort)`. It is **not an instance** of `Ledger`. Casting `(Ledger) proxy` fails with `ClassCastException`.

This illustrates two compatibility scopes:
- **Interface-only clients:** can use the proxy when behavior is preserved.
- **Clients requiring concrete class:** a JDK interface proxy cannot be that concrete subtype.

A subclass-proxy engine has different assignability rules, yet behavior must still be tested rather than just casting.

### 9.2. The Proxy Differs from the Target in Identity

`proxy == target` is false. The `equals` handler returns `true` when compared with itself and `false` when compared with the target. `hashCode` follows proxy identity; `toString` uses a custom label.

This strategy is **intentional** and consistent for proxy identity semantics, yet **does not make the proxy completely equivalent to the target** if earlier clients depended on target identity or representation. That is why the abstraction's documentation must state what callers may rely on.

### 9.3. Owner and Primitive Results Are Preserved

`proxy.owner()` returns `Optional.of("A")` from the target. The handler does not replace it with `null` or `Optional.empty()`. For `deposit(5)`, the target increments balance from 10 to 15 and returns `int 15`, and the handler forwards the result intact. The client receives `15`, and `balance()` returns `15`—both result and state postconditions agree.

Asserting only the `int` return type of `deposit` would miss a proxy returning `999`. **Post-operation state** must also be asserted.

### 9.4. Negative Amount Errors Are Preserved

The target prints `TARGET deposit -2` and throws `IllegalArgumentException("negative amount")`. `Method.invoke` wraps it in `InvocationTargetException`; the handler extracts the cause, logs the error type, and rethrows it. The caller catches the exact published type.

The handler does not replace the error with `0`, `false`, or a generic error; observational advice preserves the error contract.

### 9.5. `void reset()` Still Preserves Side Effects

`reset()` returns no value, yet the target resets balance to `0`. The handler runs before/after, and the caller calling `balance()` sees `0`. This shows that **command substitutability** cannot be judged solely by return types.

### 9.6. Intentionally Broken Proxy: Right Type, Wrong Contract

When `broken` intercepts `deposit`, it prints `BROKEN skip deposit` and returns `int 999` **without calling the target**. Same interface, same primitive type, no exception, yet:
- Target balance did not increase by 5.
- The result is not the new balance.
- The client may assume the mutation succeeded.
- Both postcondition and side-effect contracts are violated.

Stdout proves `BROKEN returned=999` while `TARGET actualBalance=0`. This is a **behaviorally invalid replacement**.

### 9.7. What the Example Does Not Prove

- It is not a source/bytecode-weaving AOP engine.
- There is no pointcut DSL or annotation matching.
- It does not prove every class-based proxy shares JDK dynamic proxy cast behavior.
- There is no concurrency; `cents` is unprotected for multithreaded access.
- It does not exercise checked exceptions on interfaces.
- It does not prove all `Object` methods, reflection, or serialization behave identically to the target.
- `broken` exists solely to teach semantic contract violations; it is not a production advice pattern.
- There are no real transactions or remote effects; stdout output is a controlled sequential model.

## 10. Substitutability When Advice Can Short-Circuit

An around advice can skip the target:

~~~text
around load(key):
    if cache.hasValidEntry(key):
        return cache.value(key)
    return proceed()
~~~

This is **not inherently wrong**. If the interface contract only requires returning valid data, a cache can satisfy it. Still, verify these conditions:

- Is stale data permitted?
- Does it vary by user/tenant permissions?
- Is there an event the target must emit on every call?
- Does a cache hit bypass mandatory authorization or auditing?
- Does the value belong to the caller, or is it a shared mutable instance?
- Does the cache key include all argument types and principal context?
- When the target fails, does it distinguish exceptions from "not found" values?
- If the method returns a stream/future/resource, is caching the **handle** valid?

### 10.1. Caching a Future Differs from Caching a Value

A `CompletionStage<T>` is not merely a value container. It represents an activity with a lifecycle: pending, success, exceptional completion, cancellation. Returning the same cached future may intentionally share a computation across callers, yet differs from running a fresh target attempt per request.

If callers are promised a fresh task/attempt, caching a future can violate the contract even though the generic type matches.

### 10.2. Negative Caching and Failure Semantics

A method returning `Optional<Item>` can return empty for absent and throw when the DB is unavailable. If a cache saves empty on a DB failure, all subsequent callers may believe the item does not exist. That is a semantic change requiring its own policy, not a transparent optimization.

### 10.3. Cache Outside the Security Boundary

If Cache sits outside Authorization in the advice chain, a cache hit can return without running inner authorization. If policy mandates per-request permission checks, this is a bug. Do not rely on advice ordering as the sole security measure; a trusted boundary that every entry path must traverse is needed.

## 11. Retries: Same Final Result, Different Execution History

A retry advice can turn a two-attempt sequence `FAIL, OK` into a single logical success. If the method is an **idempotent read**, this can match the contract. If the method **mutates state** or produces external side effects, retry can execute twice while the caller sees only one return.

For example, a transfer commits yet its response times out. An advice retrying automatically can issue a duplicate payment if the API lacks an idempotency key or outcome-checking mechanism.

Thus substitutability also asks:
- Is running the target multiple times permitted?
- Which attempts produce side effects?
- Are there an overall timeout/deadline and retry budget?
- Which exceptions are permitted to trigger retries?
- Can the caller distinguish "committed but response lost" from "not committed"?
- Do backoff or circuit breakers change timing SLAs?
- Does the final error keep its contracted type/cause?

### 11.1. Retry Does Not "Preserve Behavior" for Free

A retry proxy returning the right `Receipt` type may return a valid receipt while having shipped goods twice. If the API promises "exactly one operation", that is a failure. If the API advertises at-least-once behavior, clients carry corresponding idempotency duties. Judge by the signed contract, not intuition.

### 11.2. Multiple Aspects Change the Unit of Observation

With `Metrics(Retry(Target))`, the outer metric counts one logical call. With `Retry(Metrics(Target))`, the inner metric counts individual attempts. Neither is automatically wrong, yet changing order alters the statistics operations consumers expect.

## 12. Fallbacks: Masking Errors Can Break Substitutability

An advice:

~~~text
try:
    return proceed()
catch anyError:
    return defaultValue
~~~

easily creates **false success**. For `int count()`, default `0` matches the type, yet "no records" differs from "unable to query". For `boolean authorized()`, default `false` is a denial that may fit a **fail-closed policy**, yet may not fit a contract distinguishing service outages.

A fallback may be acceptable when:
1. The API explicitly publishes degraded/fallback states.
2. Fallback applies only to permitted error types.
3. It neither breaks invariants nor masks ambiguous side-effect outcomes.
4. Degraded mode emits metrics/alerts per policy.
5. Returned values honor nullability, identity, and freshness promises.
6. Callers have a way to interpret success/failure consistent with the result type.

Never catch every `Throwable` to return defaults. `Throwable` includes `Error`s whose suppression can leave the system in a dangerous state.

## 13. Altering Timing Constraints Breaks Contracts When Timing Matters

A tracing advice adds minor CPU cost; that need not break the contract if the API does not specify tight latency bounds. However:
- A synchronous API turned into an asynchronous API.
- An async API blocked until completion.
- A method with a deadline blocked by advice I/O.
- A callback switched to another thread violating thread-affinity promises.
- A lazy iterator eagerly consumed by advice.
- A resource closed before the caller has a chance to use it.

These changes can break the contract even when **the final value** is identical.

### 13.1. `CompletionStage`: Method Return Differs from Task Completion

With `CompletionStage<Receipt> submitAsync(...)`, the method returns a handle before the task finishes. An around advice that only times or try/catches `proceed()` does not observe exceptional completion occurring later.

A transparent observer can attach a completion callback for measurement, yet must consider:
- Return the **original stage** or a dependent stage?
- Could the callback throw into the dependent stage?
- Does cancellation propagation change?
- Might callers compare identity or invoke specific APIs on the original stage?
- Is context retained too long via completion callbacks?

### 13.2. `whenComplete` Is Also a Transformation If the Handle Changes

`stage.whenComplete(...)` creates a dependent stage. If the callback throws, the dependent stage can have a different outcome from the original. An advice intending only to log that returns the dependent stage must prove compatible semantics, not merely that both have type `CompletionStage<T>`.

### 13.3. Do Not Declare Async Success Upon Receiving a Future

`submitAsync` returns a handle successfully yet the future fails later. If an advice logs "transaction success" upon receiving the handle, it alters the contracted meaning of the success signal. To audit completion, hook the actual completion event.

## 14. Streams, Iterators, and Returned Resources

A `Stream<Row>`, `Iterator<T>`, cursor, or publisher exhibits behavior **after the method returns**.

A logging advice calling `stream.count()` to log the element count and then returning the original stream has already consumed the stream. The caller fails on its subsequent terminal operation. An advice converting a stream to a list alters lazy/eager semantics, memory footprint, ordering, exception timing, and resource cleanup.

### 14.1. Ownership Dictates Closing

If a method returns a stream that the caller is responsible for `close()`ing, an advice must not close it in `finally` right after `proceed()` returns. The advice finished the invocation, not the caller's consumption of the result.

### 14.2. Publishers Have Their Own Protocol

For reactive/streaming publishers, contracts may include:
- When does subscribing actually trigger work?
- Permitted number of subscriptions.
- Backpressure/demand.
- Ordering and terminal events.
- Error/cancellation propagation.

A proxy keeping "same publisher return type" does not prove it preserves all protocol events, especially if the advice wraps the publisher and subscribes itself.

## 15. Concurrency, Locks, and Reentrancy

A shared aspect may hold mutable fields like `lastStartNanos`, `lastResult`, or `currentUser`. Concurrent invocations can overwrite them, corrupting results/logging while retaining unintended references.

### 15.1. Shared Advice State and Data Races

A timer aspect storing start times in a shared field can miscalculate durations when thread B overwrites thread A's value. Use per-invocation local state or appropriate context/synchronization mechanisms instead of mixing requests.

### 15.2. Per-Target Does Not Mean Thread-Safe

A singleton target can serve multiple threads. Per-target aspect state is likewise shared across threads. `int count++` is not atomic; use `AtomicInteger`, `LongAdder`, or synchronized invariants as required.

### 15.3. Locking Behavior Can Differ Between Proxy and Target

`synchronized(proxy)` and `synchronized(target)` are two distinct monitors if they are separate objects. If clients previously coordinated threads via the target monitor, substituting the proxy can break synchronization assumptions.

Similarly, a `synchronized` method on the target locks only the **target monitor** during the body; the handler may execute before/after outside that lock. Do not claim a proxy preserves atomicity across advice + method without a synchronization contract.

### 15.4. Reentrancy and Self-Invocation

A target method can call `this.otherMethod()`. With a delegating proxy, internal calls do not necessarily pass through the handler, so policies such as metrics, security, or retries on the inner method may not run.

Conversely, advice invoking methods matched by the pointcut can cause instrumentation recursion. Substitutability requires verifying the **actual call paths**, not just whether a matcher matches method names.

### 15.5. `ThreadLocal` and Async Context

An advice storing principal/trace context in `ThreadLocal` that forgets to restore/remove can cause the next request on the same pooled thread to see stale data. An async callback on another thread does not automatically inherit context. This affects behavior and privacy even if return values appear right.

## 16. Type Visibility, Reflection, Annotations, and Serialization

### 16.1. Exact Class Checks

Code like:

~~~java
if (object.getClass() == Ledger.class) {
    // a branch running only for the exact concrete class
}
~~~

will not enter that branch for a JDK interface proxy, even if the proxy implements the same interface. This is a contract boundary: if clients are allowed to require the exact class, a proxy may not be substitutable.

### 16.2. `instanceof` Also Depends on the Proxy Mechanism

A JDK proxy implements declared interfaces; it can be `instanceof Interface` yet not `instanceof ConcreteTarget`. Class-based proxies may be compatible subclasses when permitted; binary weaving can preserve type identity. Inspect the **specific artifact and engine**.

### 16.3. Reflection Looking for Annotations

Annotations may sit on the interface, implementation method, class, or inheritance hierarchy. A JDK proxy handler typically receives a `Method` tied to the interface invocation; reflecting on the proxy class sees different metadata from the implementation. Reading an annotation from the wrong place can alter policy behavior even when the method returns the right result.

### 16.4. Serialization

If callers serialize objects by concrete class schema or record mapping, substituting a proxy can:
- Change the runtime type in the payload.
- Pull handler/interceptor references into the object graph.
- Fail `Serializable` requirements.
- Bring in different code versions and classloaders.
- Alter equality/identity after deserialization.

Do not assume "same interface" means JSON/object serialization is equivalent. Test round-trips and schemas at the consumer boundary.

### 16.5. Native/AOT and Runtime Code Generation

In AOT/native environments, runtime code generation or reflection may be restricted. A JDK proxy or agent working in a standard JVM is not automatically compatible with every closed runtime. This is a deployment constraint to verify rather than the essence of substitutability.

## 17. Intentional Advice Transformations and Acceptance Criteria

Changing results or behavior does not automatically "violate LSP" if the abstraction **was defined** to permit that policy. The question is **what contract sits at the boundary**.

| Advice Kind | What It May Change | What to Publish / Verify |
| --- | --- | --- |
| **Logging/tracing** | Timing, telemetry I/O, context. | Does not mask business errors, no data leaks, bounded overhead. |
| **Metrics** | Shared counters, sampling, callbacks. | Does not mutate results, thread-safe, accurate units. |
| **Authorization** | Reject certain inputs/callers. | Permission rules are part of the contract, no bypasses. |
| **Cache** | Skip target, return stored value. | Freshness, identity, tenant isolation, side effects. |
| **Retry** | Multiple target attempts, delays. | Idempotency, attempt limits, timeout, retryable errors. |
| **Fallback** | Exceptions into values. | Domain meaning, degraded mode, no false success. |
| **Normalization** | Re-shaped results/arguments. | Postconditions, types, ordering, nullability. |
| **Transaction boundary** | Commit/rollback behavior. | Resource scope, propagation, failure semantics. |
| **Audit** | External writes/notifications. | Success timing, durability, privacy. |
| **Resource management** | Open/close/release. | Ownership, async/lazy result lifecycle. |

### 17.1. Separate API Contracts from Instrumentation Policies

One interface may publish that all operations are audited; in that case audit is not an "invisible" detail. Another interface promises only business results and treats telemetry as an implementation detail. Document guaranteed effects to avoid vague substitutability promises.

### 17.2. Security Is a Trust Boundary Problem

If authorization relies on a proxy while callers can hold the raw target or invoke internally bypassing the handler, enforcement may have coverage gaps. Protect critical invariants at an appropriate trusted boundary, then use aspects for consistency and observability. Never claim all calls are protected simply because a pointcut is named `secure*`.

### 17.3. Advice Ordering Is Part of the Observable Contract

`Auth(Cache(Target))` and `Cache(Auth(Target))` are not necessarily equivalent when `Cache` short-circuits. `Retry(Metrics(Target))` and `Metrics(Retry(Target))` also count different units. Declare precedence explicitly and test return/throw/skip paths.

## 18. Matrix of Contract Tests for Raw vs. Aspect-Applied Objects

To verify substitutability, write **one contract test suite** runnable against multiple implementations: raw target, decorator, proxy, or woven variant (within technical bounds).

### 18.1. Type and Method Result Tests

| Test | What to Verify |
| --- | --- |
| Interface compatibility | Can interface-only clients call the full API? |
| Primitives `0`, `false`, `-1` | Does advice preserve valid sentinels? |
| `null` for references | Does the nullability contract hold? |
| `Optional.empty()` | Is it converted to null or fake success? |
| Collections/generics | Are element types, order, and mutability right? |
| Identity | Does the contract permit `==` to differ? |
| Concrete cast | Do clients require the concrete type? |
| Equality/hashing | Reflexive/symmetric/transitive and consistent `hashCode`? |
| `toString`/reflection | Are promised observations preserved? |
| `void` | Are side effects and error contracts preserved? |

### 18.2. Exception and Failure Tests

- Target throws expected type; advice propagates original error or published mapping.
- Exception retains required cause/diagnostic metadata.
- Checked exceptions through proxy are not unexpectedly wrapped.
- Target failing before side effects vs. after side effects is classified properly.
- Timeouts/cancellations in async APIs are not turned into "success".
- Logger/metrics errors do not mask business logic when policy is best-effort.

### 18.3. State and Side-Effect Tests

- A single deposit increases by the exact amount and the result equals post-mutation state.
- Retries do not multiply side effects against contract.
- Cache hits do not skip guaranteed side effects.
- Caching mutable results does not expose caller A's mutations to caller B.
- Concurrent increments/updates satisfy published thread-safety contracts.
- Resource owners close at the right time; advice does not retain targets/streams too long.

### 18.4. Call-Path Tests

- Caller invokes via proxy.
- Caller holds target directly.
- Target invokes `this.inner()`.
- Callbacks/method references capture proxy vs. target.
- Classloader/module/pointcut include/exclude coverage.
- Multiple aspects apply to the same join point in defined order.

When a policy is **mandatory**, tests must prove bypass paths cannot violate the invariant—not merely that one happy path through the proxy passes.

### 18.5. Async and Lazy Result Tests

- Method returns a pending stage without blocking.
- Success/exception/cancellation after method return.
- Original vs. dependent stage identity if published.
- Streaming iterators are not consumed prior to the caller.
- Resource closure follows ownership, not around-advice return timing.
- Failing completion callbacks do not break outcomes when purely observational.

### 18.6. Bounded Comparison of Raw vs. Proxied Snapshots

One approach is initializing two equivalent targets, running the same command sequence on raw and proxied, and comparing **contracted observations**.

However, do not compare results directly when methods use time, randomness, network, or non-repeatable side effects: use test doubles, fixed clocks, deterministic schedulers, and stable fixtures. If the proxy intentionally adds retry/cache/fallback, encode **permitted differences** in the test oracle instead of expecting byte-for-byte identical outputs.

## 19. Criteria for Concluding "Substitutable" at Each Boundary

Practical approval checklist:

1. **Client abstraction:** do clients hold an interface/base class or concrete implementation?
2. **Methods available:** does the proxy/decorator expose all permitted operations?
3. **Type contract:** are primitive/ref/null/generics compatible?
4. **Semantic return:** do values carry the same meaning, including sentinels and absence?
5. **Side effects:** are execution counts and state-change ordering accurate?
6. **Exception contract:** are types, causes, and timing preserved?
7. **Identity/equality:** do clients rely on `==`, `equals`, `hashCode`, or `getClass`?
8. **Lifecycle:** have resource ownership, close/dispose, or GC retention changed?
9. **Concurrency:** are thread-safety, synchronized/monitors, reentrancy, and `ThreadLocal` handled properly?
10. **Async:** are future identity, completion, cancellation, and thread context right?
11. **Lazy results:** do streams/publishers/iterators preserve their protocols?
12. **Proxy coverage:** do all callers requiring the policy go through the interceptor?
13. **Weaving coverage:** were classes and join points actually woven properly?
14. **Ordering:** what semantics result from nested retry/cache/auth/metrics/transaction?
15. **Security:** where are trusted boundaries and mandatory invariants enforced?
16. **Performance budget:** have startup/latency/CPU/memory limits been measured?
17. **Compatibility:** JDK, classloader, serialization, build/runtime toolchain?
18. **Tests:** do happy path, empty, failure, direct-call, concurrent, and async tests all PASS?
19. **Rollback:** if an aspect breaks a contract, can the artifact be safely disabled or rolled back?
20. **Documentation:** are intentional differences from the raw target published clearly?

### 19.1. Do Not Demand "Identical" When the Contract Does Not

A proxy emitting a few log lines can still be a valid substitute if logging does not break latency/privacy policies and callers are not entitled to depend on specific stack traces or identity. The goal is not eliminating all physical differences, but preserving **the set of properties promised to clients**.

### 19.2. A Non-"Transparent" Aspect Can Still Be Valuable

A retry or authorization aspect may intentionally behave differently from the raw target. In that case, treat it as a **variant with an explicit contract**, rather than advertising it as an unobservable drop-in replacement. Clients must know which outcomes and boundaries are guaranteed.

## 20. Common Conceptual Pitfalls

**"Proxy implements the same interface, so it is completely substitutable."** False. Types do not prove semantics, identity, or side effects.

**"`instanceof Interface` is true, so `instanceof ConcreteTarget` is also true."** Not for JDK interface proxies.

**"`equals` and `hashCode` don't matter because they are just `Object` methods."** False when objects serve as collection keys or identity tokens.

**"Making `proxy.equals(target)` return true is definitely better."** Not if `target.equals(proxy)` is false or hash codes differ.

**"Preserving the return value guarantees preserving behavior."** Not if the advice mutated the result or ran the target multiple times.

**"A result of the same type preserves the contract."** False when `0`, empty, null, exceptions, and futures represent distinct outcomes.

**"`void` has no return contract, so skipping the target is harmless."** False: side effects and exceptions remain part of the contract.

**"Retry eventually succeeding means the entire operation succeeded cleanly."** Not if external side effects were repeated.

**"A cache hit can harmlessly skip all inner advices."** Not if it skips guaranteed authorization/auditing or returns stale data violating the contract.

**"Proxy and target synchronize on the same monitor."** Not if they are two separate objects.

**"An async method returning a stage means the task succeeded."** No; completion can fail later.

**"Serialization of target and proxy is always equivalent."** No; runtime types and object graphs differ.

**"Bytecode weaving creates no proxy, so it definitely won't break substitutability."** False; woven code can still alter errors, returns, ordering, and timing.

**"Testing the proxy happy path is enough."** No; violations typically hide in negative paths, async, identity, retries, concurrency, or resource lifetimes.

**"Just swap priority to fix direct calls to the target."** No; ordering cannot fix paths that bypass interception.

## 21. Self-Assessment Exercises with Answers

### Question 1 — Interface and Concrete Class

A `Ledger` is wrapped by a JDK proxy implementing `BalancePort`. Callers using `BalancePort` work fine, yet a caller casting to `Ledger` fails. Is there a contradiction?

**Answer:** No. The proxy is substitutable at the **interface boundary** when behavior is preserved, not as a concrete subtype of the target.

### Question 2 — Same Type, Wrong State

`deposit(5)` returns `int 999`, while balance does not change. The method signature matches—is it substitutable?

**Answer:** No. Postconditions that balance increases by 5 and returns the new balance were violated.

### Question 3 — Asymmetric Equality

`proxy.equals(target)` is true yet `target.equals(proxy)` is false. Which contract broke?

**Answer:** Symmetry of `Object.equals`; if hash codes do not match, `hashCode` contracts also break.

### Question 4 — `Optional.empty()` and Storage Error

An advice catches a DB error and returns an empty `Optional`. Why can this be wrong?

**Answer:** Empty means no data exists, whereas a DB error means unknown. Callers may take wrong actions based on false absence.

### Question 5 — Side Effects During Retry

An external `charge()` call times out on response after committing; the advice retries a second time and returns OK. Is having the right type enough?

**Answer:** No; duplicate charges can break exactly-once expectations, requiring idempotency or reconciliation.

### Question 6 — Monitors

A caller previously used `synchronized(target)`; it now uses `synchronized(proxy)` while another worker still locks `target`. Are they guaranteed to share a lock?

**Answer:** No, if target and proxy are distinct objects. A clear synchronization boundary is needed.

### Question 7 — Async Identity

An advice returns `stage.whenComplete(callback)` instead of the original stage. Both are `CompletionStage<T>`, so is the contract guaranteed identical?

**Answer:** No. The dependent stage has different identity and potentially different error/cancellation behavior if callbacks or policies affect completion.

### Question 8 — Self-Invocation

A pointcut matches `inner`, yet `target.outer` calls `this.inner()` without going through the proxy. Is the pointcut necessarily wrong?

**Answer:** Not necessarily. Under a delegating proxy model, the handler does not receive internal calls; that is a coverage/call-path difference.

### Question 9 — Stream Measured with `count`

An advice receives a stream, calls `count()` to log, and returns the same stream. Why might it not be substitutable?

**Answer:** A terminal operation consumes the stream, so the caller can no longer use it per the lazy stream contract.

### Question 10 — Authorization

An aspect blocks unauthorized callers, making behavior differ from the raw target. Can it still be used?

**Answer:** Yes, if authorization is **part of the API/security contract** and enforced at a trusted boundary; just do not claim it is completely transparent for all inputs.

### Question 11 — Concrete Annotations

A tool reads annotations on the implementation class; replacing the target with a JDK proxy causes reflection on `proxy.getClass()` to miss the annotation. What is the lesson?

**Answer:** The proxy's runtime class differs from the implementation; metadata lookup must follow where annotations are actually declared and the tool's contract.

### Question 12 — Contract Tests

A proxy returns all happy-path values accurately, yet when the target throws an error the handler swallows it and returns `0`. What tests should be added?

**Answer:** Negative tests checking exception types/causes and distinguishing exceptions from the sentinel `0`, combined with state/side-effect assertions.

## Conclusion

**Object substitutability after applying aspects** must be judged at the **contract boundary the client actually uses**. An interface proxy can substitute well for a target on interface operations, yet will not automatically share concrete class, identity, equality, reflection, or lifecycle. A direct-weaving engine can preserve object identity while still breaking results, exceptions, side effects, or completion timing.

For observational aspects, prioritize **preserving results/errors, continuation counts, business state, and resource ownership**, while preventing data/context leaks. For actively intervening aspects such as caching, retry, fallback, and authorization, **publish permitted differences explicitly** and verify all preconditions, postconditions, invariants, temporal behavior, and failure contracts. Good AOP design does not merely let callers **invoke** the wrapped object; it ensures callers can continue to **trust everything the abstraction promised**.
