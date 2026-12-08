# Interface Delegation vs. Subclass Intermediation in Proxy-Based AOP

## 1. The Problem: Both Are Proxies, Yet Rely on Two Different Mechanisms

In **Aspect-Oriented Programming (AOP)**, an **aspect** groups cross-cutting concerns such as timing, auditing, logging, access control, or exception translation. A **pointcut** identifies which **join points** need **advice** applied. When choosing to implement AOP via a **proxy**, the program does not necessarily modify the business object's bytecode; instead, the caller works with an intermediary object that can run advice and forward the operation.

Two common proxy-building approaches:

1. **Interface-based delegation proxy**: the proxy implements one or more interfaces, receives calls through those interfaces, and delegates to a **separate target**.
2. **Subclass-based proxy**: the proxy is a **subclass of the target type**, overriding overridable methods to run logic before/after and calling the superclass implementation or delegating according to the design strategy.

These two approaches differ profoundly in **type relationships**, **executing object**, **internal calls**, **constructors**, **final/private methods**, **state**, **access rights**, **testing**, and **interception scope limits**.

This article focuses on **general AOP**. Java 17 is used as the illustrative platform; JDK dynamic proxy is a specific Java API, while a manually overridden subclass only illustrates the subclass proxy mechanism rather than an automatic subclass-generation engine.

## 2. Minimal Vocabulary for Comparing the Two Proxy Types

The **caller** holds the reference used to invoke. The **proxy** is the intermediary object; the **target** executes the business logic. An **interface** specifies the API implemented by an interface proxy; a **subclass** is a type that inherits a class and can override eligible methods. An **interceptor** handles a call before/after forwarding, and an **advice chain** represents nested behavioral layers.

In AOP, a **join point** is a supported interception point, a **pointcut** selects that point, **advice** adds behavior, and **weaving/interception** integrates behavior into the execution flow. For this chapter, the main question is not memorizing terminology, but **which object the caller is invoking, whether the call is forwarded via delegation or override, and whether that method can be intercepted at that point**.

## 3. Visualizing the Two Structures

### 3.1. Interface-Based Delegation

```text
              implements Interface
 Caller -----------------------> InterfaceProxy
                                      |
                                      | interceptor/advice
                                      v
                                Target implements Interface
                                      |
                                      v
                               Business operation
```

Here **the proxy and target are two separate objects**. The proxy usually holds a reference to the target and forwards calls:

```text
proxy.operation(args):
    beforeAdvice()
    result = target.operation(args)
    afterAdvice()
    return result
```

This is **pseudocode**; error and finally handling depend on the specific advice.

### 3.2. Subclass Intermediation

```text
                  extends BaseService
 Caller ------------------------------> GeneratedSubclass
                                           |
                                     override operation()
                                           |
                                     beforeAdvice()
                                           |
                                     super.operation()
                                           |
                                     afterAdvice()
```

In the subclass model that **calls `super` on the proxy receiver itself**, the superclass body executes with `this` being the subclass object. When that body calls another overridable method, Java can dispatch to the override in the subclass.

Some solutions create a subclass that **delegates to a separate target** instead of calling `super` on the receiver. In that case, self-invocation behavior can differ. One must not infer that “subclass proxy” automatically guarantees all internal calls go through advice.

## 4. Defining “Delegation” and “Inheritance” Precisely

In object-oriented design, **delegation** is when one object hands over responsibility for performing work to another object. **Inheritance** is the subtype relationship between a subclass and a superclass.

An **interface proxy** typically does both:

- Is type-compatible with the interface.
- Holds a target and **delegates** operations to the target.

A **subclass proxy** can:

- Be type-compatible with the target class, because it inherits the class.
- Override methods and use `super.method(...)`.
- Or combine inheritance with another target to **delegate**, depending on the engine.

**Key distinction:** “interface-based” and “subclass-based” primarily describe **type relationships and interception mechanics**, whereas “delegation” describes **how execution is handed off**. These two dimensions are not always mutually exclusive.

## 5. Quick Comparison

| Criterion | Interface-Based Proxy | Subclass-Based Proxy |
| --- | --- | --- |
| Type seen by caller | Compatible with interfaces the proxy implements | Compatible with the inherited superclass/target type |
| Requires an interface? | Requires an interface for the proxy to implement; may be application-defined | Does not necessarily require an interface |
| Requires subclassing target? | No | Yes |
| Can target be a `final class`? | Possible, given an appropriate interface and calls through the proxy | Cannot directly inherit a final class |
| Intercept `final` target method? | Can intercept at the interface call if that method implements the contract | Cannot override a final method in a subclass |
| Intercept `private` method? | Does not automatically intercept private calls inside the target | Cannot override private methods |
| Constructor | Proxy has its own constructor; does not intercept target constructor via interface dispatch | Subclass creation goes through superclass constructor; cannot override constructors |
| Internal calls on target | Usually bypasses the proxy if target calls `this.method()` | Can dispatch to override when actual receiver is subclass proxy and method is overridable |
| Identity of proxy and target | Two distinct objects in the delegation pattern | Can be the same proxy/subclass object in the `super` pattern |
| Methods outside interface | Not callable through the interface type unless proxy has another interface/adapter | Can expose public/protected methods of the class, though interception depends on overrides |
| Reflection/JVM | JDK `Proxy` provides interface proxies | Requires manual subclass or class/bytecode generation tools |
| Class loader/module compatibility | Interface and handler must be visible/permitted | Class must be inheritable/instantiable/definable in the corresponding context |
| Debugging | Shows handler, reflection, generated interface proxy | Shows generated subclass, bridge/callback, super calls |

The table describes **typical principles**, without promising that every AOP runtime behaves identically. Making a practical choice requires knowing which interception mechanism the engine uses and whether the call path passes through it.

## 6. How Does an Interface-Based JDK Dynamic Proxy Work?

Java SE 17 provides `java.lang.reflect.Proxy` and `InvocationHandler`. A proxy instance is created with:

```java
Service proxied = (Service) java.lang.reflect.Proxy.newProxyInstance(
        Service.class.getClassLoader(),
        new Class<?>[] { Service.class },
        handler
);
```

This snippet is only illustrative code; `Service` and `handler` must be declared.

The generated proxy itself:

- **Implements** the specified interfaces.
- Uses `InvocationHandler.invoke(proxy, method, args)` to handle calls to those interfaces.
- Is a dynamically generated class, **not a subclass of the target class**.
- Can wrap a target object whose class is `final`, provided interaction goes through a suitable interface.
- Is used through the interface type, not cast to an unrelated target class.

From a call-flow perspective:

```text
caller.method(args)
   |
   v
generated interface proxy
   |
   v
InvocationHandler.invoke(proxy, Method, args)
   |
   +-- select advice
   +-- method.invoke(target,args)
   +-- handle result / exception
```

`Method.invoke` is only one way a handler forwards; a handler can use another adapter instead of reflection. The fact that JDK proxies use a handler does not mean every handler must use reflection to call the target.

### 6.1. Which Interfaces Are Included in the Proxy?

The list of interfaces passed when creating a proxy must be valid under API and class loader rules. For example, if a class implements an additional interface not included in the proxy list, the caller cannot naturally cast the proxy to that interface.

In Java 17, JDK proxies require **valid interfaces**, not classes. Sealed interfaces cannot be used as proxy interfaces under Java 17 `Proxy.newProxyInstance` restrictions; interface types must be visible to the loader and compatible with module/access rules.

### 6.2. Handling `equals`, `hashCode`, and `toString`

JDK dynamic proxies also route calls to these three `Object` methods through `InvocationHandler` per API rules. If a handler only handles business methods and blindly reflects everything to the target, proxy identity semantics may not match expectations.

Decide clearly:

- What should `proxy.equals(target)` or `proxy.equals(anotherProxy)` mean?
- Is `hashCode` consistent with `equals`?
- Does `toString` expose data that should not be disclosed or trigger an advice loop?
- Should comparison be by proxy identity, target identity, or business key?

There is no universal AOP rule forcing every proxy to use the same equality policy.

### 6.3. Interface Default Methods

A Java interface can have default methods. With a dynamic proxy, calls to default methods still go through the invocation handler; Java 17 provides mechanisms like `InvocationHandler.invokeDefault` to invoke the default implementation when appropriate. One should not assume a handler's `method.invoke(target, args)` has the same semantics as invoking a default method on the proxy in every design.

## 7. How Does an Override-Based Subclass Proxy Work?

Java uses dynamic dispatch for overridable instance method calls:

```java
class Worker {
    public String execute(String id) {
        return "done:" + id;
    }
}

class InterceptingWorker extends Worker {
    @Override
    public String execute(String id) {
        System.out.println("before");
        String result = super.execute(id);
        System.out.println("after");
        return result;
    }
}
```

This is an illustrative Java class snippet. `InterceptingWorker` is used by callers as a `Worker` because it **extends Worker**.

An automatic subclass proxy can generate similar overrides using a dispatcher, method interceptor, or dynamic callback. Depending on the tool, the override may call `super` or delegate to a target.

### 7.1. Why Does `super.execute` Matter?

Inside an override, calling `this.execute(id)` continues dispatching to the current override and can cause infinite recursion. Calling `super.execute(id)` requests running the superclass implementation according to Java syntax, avoiding a direct loop at that override itself.

However, if the body of `Worker.execute` calls another **virtual method**, that call can still dispatch to the override in the subclass. This is a source of differences during internal calls as well as the risk of advice running multiple times.

### 7.2. Is a Subclass Proxy the Real Target?

In the pattern that **uses the subclass instance as the receiver**, the proxy object itself is an instance of a subtype of the target class; inherited state resides on that object.

In the pattern where **the subclass holds a separate delegate target**, there are two objects: the subclass proxy and the target. When calling into the delegate, internal calls inside the delegate still use the delegate's receiver and do not automatically dispatch to the subclass proxy.

Therefore, you must check which pattern your proxy-generation engine actually uses before reasoning about self-invocation or state.

## 8. Runnable Java 17 Example: Same Business Logic, Two Proxy Types, Different Results

The example below has two ways of implementing interception:

1. **JDK interface proxy**: the handler holds a separate `Worker target` and calls `Method.invoke` on the target.
2. **Subclass proxy**: `WorkerSubclassProxy extends Worker`, overrides `execute`, and calls `super.execute`.

This snippet intentionally makes `Worker.batch` call `this.execute(id)`. When called through the **interface proxy**, the handler only receives the external `batch` call; the target calls `execute` on the real target itself. When called through the **subclass proxy with the subclass as receiver**, the inherited `Worker.batch` calls `this.execute` and enters the override.

This is a **standalone Java 17 program** illustrating object-oriented and proxy mechanics. It is not an automatic weaver driven by a pointcut DSL.

Create `ProxyMechanismsDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class ProxyMechanismsDemo {

    interface Port {
        String execute(String id);
        String batch(String id);
    }

    static class Worker implements Port {

        @Override
        public String execute(String id) {
            System.out.println("business:execute:" + id);
            if ("ERR".equals(id)) {
                throw new IllegalStateException("business rejected");
            }
            return "done:" + id;
        }

        @Override
        public String batch(String id) {
            System.out.println("business:batch:" + id);
            return this.execute(id);
        }

        public final String version() {
            System.out.println("business:version");
            return "v1";
        }
    }

    static class WorkerSubclassProxy extends Worker {

        @Override
        public String execute(String id) {
            System.out.println("subclass:before:execute");

            try {
                String result = super.execute(id);
                System.out.println("subclass:after:execute");
                return result;
            } catch (RuntimeException error) {
                System.out.println("subclass:error:"
                        + error.getClass().getSimpleName());
                throw error;
            }
        }

        // batch() is inherited from Worker, not overridden.
        // version() is final so it cannot be overridden.
    }

    public static void main(String[] args) {
        Worker target = new Worker();

        Port interfaceProxy = (Port) Proxy.newProxyInstance(
                Port.class.getClassLoader(),
                new Class<?>[] { Port.class },
                (proxy, method, values) -> {
                    String methodName = method.getName();
                    System.out.println("interface:before:" + methodName);

                    try {
                        Object result = method.invoke(target, values);
                        System.out.println("interface:after:" + methodName);
                        return result;
                    } catch (InvocationTargetException wrapper) {
                        Throwable original = wrapper.getCause();
                        System.out.println("interface:error:"
                                + original.getClass().getSimpleName());
                        throw original;
                    }
                }
        );

        Worker subclassProxy = new WorkerSubclassProxy();

        System.out.println("case:interface-single");
        System.out.println("caller:" + interfaceProxy.execute("A"));

        System.out.println("case:interface-batch");
        System.out.println("caller:" + interfaceProxy.batch("B"));

        System.out.println("case:subclass-single");
        System.out.println("caller:" + subclassProxy.execute("C"));

        System.out.println("case:subclass-batch");
        System.out.println("caller:" + subclassProxy.batch("D"));

        System.out.println("case:subclass-final");
        System.out.println("caller:" + subclassProxy.version());

        System.out.println("case:direct");
        System.out.println("caller:" + target.batch("E"));

        System.out.println("case:interface-error");
        try {
            interfaceProxy.execute("ERR");
        } catch (IllegalStateException error) {
            System.out.println("caller:error:" + error.getMessage());
        }

        System.out.println("case:subclass-error");
        try {
            subclassProxy.execute("ERR");
        } catch (IllegalStateException error) {
            System.out.println("caller:error:" + error.getMessage());
        }
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac ProxyMechanismsDemo.java
java ProxyMechanismsDemo
```

**Expected stdout:**

```text
case:interface-single
interface:before:execute
business:execute:A
interface:after:execute
caller:done:A
case:interface-batch
interface:before:batch
business:batch:B
business:execute:B
interface:after:batch
caller:done:B
case:subclass-single
subclass:before:execute
business:execute:C
subclass:after:execute
caller:done:C
case:subclass-batch
business:batch:D
subclass:before:execute
business:execute:D
subclass:after:execute
caller:done:D
case:subclass-final
business:version
caller:v1
case:direct
business:batch:E
business:execute:E
caller:done:E
case:interface-error
interface:before:execute
business:execute:ERR
interface:error:IllegalStateException
caller:error:business rejected
case:subclass-error
subclass:before:execute
business:execute:ERR
subclass:error:IllegalStateException
caller:error:business rejected
```

### 8.1. Case: Interface Proxy Calling `execute`

The caller holds `Port interfaceProxy`, so the `execute("A")` call is dispatched to the handler. The handler prints `interface:before`, invokes the real target via reflection, then prints `interface:after` and returns `"done:A"`.

**The proxy is not an instance of class `Worker`** in this approach. It is only generated to implement `Port`.

### 8.2. Case: Interface Proxy Calling `batch`

The handler only receives the external `batch("B")`:

```text
interfaceProxy.batch(B)
  -> handler (method=batch)
  -> target.batch(B)
     -> target.this.execute(B)   // inside target
  -> handler returns
```

Because `execute` inside is called on `target`, it does not go back through the proxy handler. We **do not see** `interface:before:execute` for that internal call.

This is a classic manifestation of **self-invocation bypass** with a structure that delegates to a separate target.

### 8.3. Case: Subclass Proxy Calling `batch`

The caller invokes `subclassProxy.batch("D")`, where `batch` is a method **inherited from `Worker`**. Because the actual receiver is `WorkerSubclassProxy`, inside `Worker.batch`:

```java
return this.execute(id);
```

is a virtual call to the override in the subclass. Hence `subclass:before:execute` and `subclass:after:execute` appear for the internal call.

**Scope of conclusion:** this phenomenon holds for the **subclass receiver + super call pattern** in the example and Java dispatch. It is not a guarantee that every tool advertising “subclass proxy” intercepts self-invocation; if a tool invokes a separate delegate, behavior can differ.

### 8.4. Case: `version()` Is Final

`version` belongs to `Worker` and is declared `final`. `WorkerSubclassProxy` inherits it but **cannot override** it to insert advice via overriding. A caller invoking `subclassProxy.version()` only sees `business:version`.

This does not mean `final` makes all AOP techniques impossible. **Direct bytecode weaving** or an **appropriate interface wrapper** can intercept at another boundary without overriding a final method.

### 8.5. Exceptions Through Both Proxies

The `ERR` case shows both approaches can pass the exact `IllegalStateException` back to the caller:

- The interface handler calls the target via `Method.invoke`. When the target throws, reflection temporarily wraps it in `InvocationTargetException`; the handler retrieves `getCause()` and rethrows.
- The subclass override calls `super.execute` directly; it catches `RuntimeException` and rethrows, with no reflection wrapper in this branch.

If a handler throws a **checked exception not declared by the interface**, a JDK proxy may wrap it in `UndeclaredThrowableException` per the `Proxy` contract. One must not assume every exception passes through untouched.

## 9. Proxy Type Affects the Caller's API

With an interface proxy:

```java
Port service = interfaceProxy;
```

That statement is valid in the example. However:

```java
Worker worker = (Worker) interfaceProxy;
```

will fail at runtime because a JDK dynamic proxy does not inherit `Worker`; it only implements `Port`.

Conversely:

```java
Worker worker = new WorkerSubclassProxy();
```

is valid because the subclass proxy **is a subtype of `Worker`**.

This is a significant consideration:

- If existing APIs accept/return **interfaces**, interface proxies are convenient.
- If APIs require a **concrete class**, an interface proxy cannot substitute without changing the API boundary.
- A subclass proxy can be used where a base class is needed, but only when the class can be validly inherited and instantiated.
- An application holding concrete target references and calling them directly will not automatically start using a proxy.

### 9.1. Small Interfaces Reduce Coupling

When designing from scratch, defining a **port/interface** for important operations can support decorators, test fakes, and proxies. However, do not create interfaces merely to paper over a temporary barrier without a clear contract.

If a library does not provide an interface, the application can define an interface it owns and write an **adapter** delegating to the library. Then the proxy only wraps calls passing through the adapter, rather than becoming a subclass or intercepting every vendor method.

## 10. Constraints of `final`, `private`, `static`, and Constructors

### 10.1. `final class`

Java does not allow directly creating a subclass from a final class. A subclass-based proxy needing to inherit the target class cannot be applied through normal inheritance.

A JDK interface proxy **can** wrap interface calls to a final target object, because the proxy does not need to inherit the target.

### 10.2. `final method`

A subclass cannot override a final method, so it cannot insert advice **by overriding that method itself**.

An interface proxy can intercept before calling the final implementation if the call goes through the corresponding method on the interface. The interface proxy intercepts the **proxy call boundary**, not by modifying the final method inside the target.

### 10.3. `private method`

Private methods cannot be overridden. A subclass proxy does not turn a private call in a superclass into virtual dispatch through an override.

If private methods need monitoring, you must consider public boundary points or a weaving tool with an appropriate pointcut model/deep transformation capability.

### 10.4. `static method`

Static methods belong to a class and are not overridden in the sense of instance polymorphism. A JDK interface proxy cannot intercept a static call on a target class via normal interface dispatch.

A static call can be observed via **call-site weaving** if the tool supports it; that is a different mechanism from interface/subclass proxies.

### 10.5. Constructors

Constructors are neither inherited nor overridden like instance methods. A subclass constructor calls a superclass constructor per Java rules.

A subclass proxy must have a valid initialization path. If the base class only has inaccessible constructors or requires parameters, a subclass generator must satisfy those constraints; some tools use special instantiation strategies, but these cannot be assumed safe for every class.

**Avoid calling overridable methods inside a base class constructor.** When a base constructor calls a virtual method, the subclass override can run before the subclass's own state is fully initialized. With subclass proxies, this is a very hard design bug to diagnose.

## 11. Self-Invocation: What Actually Determines Whether Advice Runs?

The statement “self-invocation always bypasses AOP” is **too broad**. You need to ask:

1. Is the receiver of the internal call the **target** or the **proxy**?
2. Is the called method eligible for **override/virtual dispatch**?
3. Is interception installed at **proxy entry**, **subclass override**, or **method body weaving**?
4. Does any outer advice block `proceed`?
5. Does a woven method use a proxy chain internally or not?

Model:

| Situation | Where does the internal call go? | Possibility of advice |
| --- | --- | --- |
| Delegate target calls `this.execute()` | Target → target | Bypasses the outer interface proxy |
| Base method runs on subclass proxy, calls virtual `this.execute()` | Dispatches to subclass override | Can intercept the override |
| Base method calls `super.execute()` in subclass | Calls superclass implementation | Does not go through the override at that same point |
| Base method calls private/final method | Cannot be overridden by subclass | No subclass-override interception |
| Method body has been bytecode-woven | Internal path enters woven body | Advice may run per pointcut/weaving |
| Caller still holds original target, calls directly | Does not pass through proxy | No proxy-entry advice |

Thus, **interception scope is a property of the actual call path**, not just the word “proxy.”

## 12. Subclass Proxies and Object State

When a subclass proxy **is the business object itself**, state in inherited fields belongs to the proxy:

```text
WorkerSubclassProxy instance
  +-- fields inherited from Worker
  +-- subclass-specific fields
  +-- overrides
```

When an interface proxy holds **a separate target**, business state belongs to the target:

```text
InterfaceProxy instance            Worker target instance
  +-- handler                       +-- business fields
  +-- reference to target --------> +-- methods
```

If the application already created a stateful `Worker` beforehand and then creates a **new** subclass proxy, you cannot assume the new object carries all state, identity, or locks of the old target.

Engine choices (separate delegate, using real target, creating a new object, copying state...) can affect:

- Identity (`==`) and equality.
- Lifecycle/constructor side effects.
- Immutable fields, `final` fields, or resource handles.
- Synchronization and monitor locks.
- Caches keyed by identity/object reference.
- State already initialized outside the proxy.
- Serialization and reflection frameworks relying on exact classes.

**Do not blindly “copy fields”** to turn a live object into a subclass proxy without understanding consistency and lifecycle. Many resources and invariants cannot be safely copied.

## 13. Identity and `equals`/`hashCode`

In interface delegation, the proxy and target are two distinct objects:

```text
proxy != target
```

This remains true even if the handler forwards almost all calls to the target.

Situations requiring design decisions:

- Does a map/set store targets or proxies as keys?
- How should equality behave between two proxies wrapping the same target?
- Does `hashCode` remain consistent when the target changes state?
- How should the handler handle `toString` so it neither leaks data nor calls back into the proxy?

A subclass proxy is usually a subtype of the target class, yet **there is no guarantee of identical equality with the old target** if a new object exists or `equals`/`hashCode` relies on exact class or fields.

### 13.1. `getClass()` and Class-Based Logic

When using a proxy, `object.getClass()` can return the **generated proxy class**, not the concrete target class. That affects code using exact class comparisons:

```java
if (value.getClass() == Worker.class) {
    // ...
}
```

This is an illustrative snippet. It may not behave as expected with subclass proxies or JDK proxies. Prefer interface contracts, appropriate `instanceof` checks, and explicitly designed API metadata instead of treating exact runtime class as always being the business type.

## 14. Interception and Exceptions: Preserving the Contract

A proxy can observe/transform exceptions at the **outer boundary**. Distinguish between:

- Errors thrown by the target.
- Errors from a handler/interceptor before `proceed`.
- Errors from after-advice once the target has completed.
- Errors of the proxy framework or reflection.
- Errors thrown by another advice in the chain.

### 14.1. Interface Handlers and `InvocationTargetException`

If a handler uses `Method.invoke`, the checked wrapper `InvocationTargetException` encloses errors thrown by the target. The handler can extract `getCause()` to propagate the exact error type.

Do not throw an undeclared `InvocationTargetException` through the proxy interface and expect the caller to see the same business error as when calling the target. Interface signatures and JDK Proxy checked exception rules can result in `UndeclaredThrowableException`.

### 14.2. Subclass Overrides and `super`

An override calling `super.method()` directly does not go through `Method.invoke`, so target/super errors can be observed with ordinary Java `try/catch`. However, a subclass engine using a dispatcher and reflection can still have its own technical wrappers; **do not equate every subclass proxy with a simple manual override**.

### 14.3. After-Return Advice Can Turn “Success” Into “Error”

If the original method completes and a subsequent interceptor throws an error, the caller may receive an exception even though side effects already occurred. With retries, you must check whether the operation is idempotent. This is a risk of **advice semantics**, not unique to interfaces or subclasses.

## 15. Generated Classes, Visibility, Modules, and Class Loaders

A runtime-generated proxy must satisfy Java environment rules:

- Interfaces must be visible to the loader used to create a JDK proxy.
- Non-public interfaces carry package/module restrictions.
- Certain combinations of interfaces with matching signatures but incompatible return types may fail proxy creation.
- Named modules and `exports`/`opens` affect deep reflection and class definition/access.
- A subclass proxy must be defined in a context allowing target inheritance and access to appropriate constructors/methods.
- Package-private members and protected access depend on package/runtime package, inheritance relationships, and modules.
- A class may be visible through one loader while a helper/interceptor is not visible through another.

### 15.1. Do Not Confuse Public API With Full Reflection Rights

Using public interfaces via JDK proxy can avoid needing to read private target fields. Conversely, a dynamically generated subclass proxy may need broader class-creation/definition capabilities.

`setAccessible(true)` is not a skeleton key bypassing every module boundary. Java module system rules and permitted configurations must be respected.

### 15.2. Sealed Classes/Interfaces

Java 17 supports sealed types restricting which subtypes may exist. A dynamically generated subclass not in the permitted subtype set cannot validly inherit a sealed class.

Java 17 JDK dynamic proxies also restrict using sealed interfaces as proxy interfaces. Thus one cannot assume “having an interface” is enough; you must verify whether the interface **is supported by the proxy API**.

### 15.3. Class Loader Identity

In the JVM, class identity depends on binary name and defining loader. A proxy generated in another loader or unable to see interface/helper classes can fail during definition, casting, or method invocation.

In plugin/container systems, test with the real production loader/runtime layout, not only in a simple single-module project.

## 16. Default Methods and Method Resolution

Java interfaces can contain default methods. With JDK dynamic proxies, calls on an interface may route to the handler and require a clear strategy if the default implementation should run.

With subclasses, method dispatch relies on Java's rules for inheritance, overriding, super calls, and interface default method resolution.

Special cases:

- An interface proxy implements multiple interfaces with **colliding method signatures**. The handler may receive the `Method` associated with the interface listed first under `Proxy` rules, not necessarily matching the reference type at the call site.
- Default methods may require `InvocationHandler.invokeDefault` to call the default implementation on the proxy.
- Covariant return types and compiler-generated bridge methods can affect reflection/method interception.
- `equals`/`hashCode`/`toString` methods need a clear strategy.
- Having a method on an interface does not mean the target automatically maintains the contract if the handler delegates incorrectly.

Do not conclude from a simple `execute(String)` example that every multi-inheritance interface combination has a single unambiguous forwarding path.

## 17. Constructors, Lifecycle, and Dependencies

A proxy is often used as a component with a lifecycle:

```text
Construct target
  -> configure target
  -> create proxy/wrapper
  -> give proxy reference to callers
  -> invoke methods through proxy
  -> close/cleanup according to ownership
```

With interface delegation, you must decide **who owns the target's lifecycle**. For example, if the proxy closes while the target is still used elsewhere, what happens?

With subclass proxies, instantiating the subclass passes through the constructor chain and may trigger side effects. If a class requires a custom factory, internal invariants, native resources, or identity checks, a subclass proxy may not be appropriate.

### 17.1. Proxy Wrapping Must Happen Before Target Leakage

If code creates a target and passes the real target reference out before wrapping it, callers holding the target can keep bypassing advice. This is especially dangerous for permission-check policies relying solely on proxies.

Include a **managed object-creation boundary** in the design when all calls are required to pass through interception.

### 17.2. Proxies Do Not Automatically Manage All Lifecycle Methods

Constructors, finalizers, static initializers, and behaviors outside interface/subclass overrides are not automatically intercepted. If a policy must cover the entire object lifecycle, use appropriate lifecycle/factory APIs or a weaving mechanism capable of observing that boundary.

## 18. Performance: Do Not Choose Based on the Bias That “Reflection Is Always Slow”

Interface proxies use handlers; subclass proxies can use overrides and dispatchers. However, you cannot conclude one mechanism is always faster in every environment:

- Proxy creation cost usually differs from per-invocation cost.
- Handlers can use `Method.invoke`, method handles, or optimized adapters depending on implementation.
- Subclass proxies can dispatch through complex callbacks, not necessarily a simple `super` call.
- The JVM JIT can optimize many common call paths depending on profiles.
- Pointcut match rate, advice count, and advice body determine total overhead.
- Logging I/O or audit policies can cost orders of magnitude more than the interceptor itself.
- Class generation/verification and startup/memory footprint can be significant when creating many proxy types.

To decide on performance, measure with a representative workload: no-proxy baseline, interface proxy, subclass proxy, same advice, and same invocation count. Check throughput, p50/p95/p99 latency, allocation, GC, and warm-up. Avoid benchmarking with `System.out.println` inside a hot loop and inferring dispatch cost from that.

## 19. When Multiple Proxies/Advice Are Nested

A target can be wrapped by multiple layers:

```text
Caller
   |
   v
Tracing Proxy
   |
   v
Security Proxy
   |
   v
Business Target
```

In that case:

- Advice ordering affects exceptions, return values, and whether the target is called.
- An outer advice can reject before the inner layer receives the call.
- A layer can transform an exception so outer layers see the transformed error.
- If each proxy layer holds a different target, identity and runtime types may differ from expectations.
- Double interception can occur when accidentally wrapping the same component multiple times.
- A JDK proxy can hold a subclass proxy as its target if type constraints match; mechanisms can combine rather than exclude each other.

Example:

```text
AuditAround(MetricsAround(BusinessOperation))
```

An error thrown by `MetricsAround` after business logic succeeds can be misinterpreted by `AuditAround` as a business failure. Testing multiple advice layers must examine **error source and actual ordering**, not only final logs.

## 20. Designing Pointcuts When Only Proxy Entry Exists

A broad pointcut on method names may select many operations outside the requirement. Yet a signature-accurate pointcut still does not guarantee advice runs if the call path **bypasses the proxy**.

Two dimensions must be tested separately:

1. **Matching:** is the right method selected?
2. **Reachability:** does the invocation pass through the proxy object and interceptor?

Example policy “audit every data-mutating operation”:

- A method-name pattern might miss a new method not following convention.
- An internal call on a delegate might not pass through the interface proxy.
- A final method might not be overridden by a subclass.
- A caller holding the real target might skip the entire chain.
- An outer advice might not proceed to the target.

**Lesson:** an interception mechanism chosen to enforce an important policy must be evaluated alongside the call-flow architecture, not just pointcut syntax.

## 21. When to Choose an Interface Proxy?

An interface proxy is often worth considering when:

- The program already uses **clear interfaces** to describe ports or service contracts.
- You want to wrap an object whose class is final yet implements a proxiable interface.
- You do not need to intercept internal private/helper/constructor calls inside the target.
- You want easily testable decorators with swappable implementations.
- You can control how callers obtain references so all critical paths use the proxy.
- You want to reduce coupling to the inheritance structure and constructors of vendor classes.

Risks to evaluate:

- Callers require a concrete class rather than an interface.
- Some methods are not on the interface.
- Direct calls / self-invocation on the target bypass the handler.
- The handler mishandles default methods, `equals`/`hashCode`, and checked exceptions.
- Interfaces/modules/class loaders do not meet proxy creation rules.

## 22. When to Choose a Subclass Proxy?

A subclass proxy can fit when:

- Callers require an object compatible with a **concrete base class**.
- The target class is **not final** and has suitable constructors/visibility.
- The points to intercept are **overridable** methods.
- The design can accept dynamically generated subclasses and their associated lifecycle.
- The engine handles state, constructors, module access, and return/exception semantics properly.
- Inherited virtual dispatch behavior is required and verified.

Risks to evaluate:

- Final or sealed classes, or classes disallowing valid subclassing.
- Final/private/static methods cannot be overridden.
- Constructors are hard to invoke or call virtual methods too early.
- Business code uses exact class checks, equality, or serialization sensitive to subtypes.
- The subclass proxy delegates to a separate target, making self-invocation behave differently than imagined.
- Generated classes and helpers cannot link across loaders/modules.

## 23. When Neither Option Is Enough

Not every AOP problem should be forced into a proxy style. Other options include:

- **Application-owned facade/adapter:** centralizes call sites, giving contract control without modifying vendor classes.
- **Official hooks/callbacks:** if the library provides an appropriate extension API.
- **Compile-time or load-time weaving:** if you need to intercept method executions/internal calls invisible to proxy entry, and have the required capability/permissions.
- **Controlled bytecode instrumentation:** can fit deep tracing or third-party libraries, but requires compatibility testing and tight scoping.
- **Redesigning business boundaries:** instead of intercepting every private helper, place the policy at a meaningful operation boundary.
- **Client/network interceptors:** when the observed object is an out-of-process service.

Do not downgrade mandatory security or auditing requirements to “the proxy seemed to work in a demo” if unhandled bypass paths still exist.

## 24. Mandatory Test Matrix

| Case | Interface Proxy Delegation | Subclass Proxy Override |
| --- | --- | --- |
| Call method via proxy | Handler must receive | Override must receive if method is intercepted |
| Call target directly | Does not go through handler | Does not go through subclass instance if separate target |
| Target calls `this.virtualMethod()` | Usually bypasses outer handler | Can enter override if receiver is subclass |
| Final method | Can intercept at interface boundary | Cannot override |
| Private method | Does not see internal private calls | Cannot override |
| Final class | Possible given suitable interface | Cannot subclass |
| Interface lacks method to call | Cannot intercept via JDK proxy of that interface | Can intercept concrete method if overridable |
| Method throws exception | Handler must preserve cause/contract | Override preserves exception semantics |
| Checked exception | Matches interface `throws`, avoid unexpected wrapping | Follows Java override and `throws` rules |
| Advice throws after return | Caller may receive error after side effect | Similar |
| `equals/hashCode/toString` | Handler controls per proxy API | Inherited/overridden per method |
| Constructor with side effects | Target and proxy have separate lifecycles | Subclass constructor chain runs |
| Multiple proxies/advice | Right order, no double-wrapping | Right order, no double-interception |
| Loader/module config | Interface visible and proxy creatable | Subclass/helper definable |
| Multithreading/recursion | Do not store per-invocation shared state unsafely | Do not store per-invocation shared state unsafely |
| Method returning Future | Distinguish method return from task completion | Similar |
| Hot-path performance | Measure under realistic load | Measure under realistic load |

### 24.1. Building a Test Suite to Verify Self-Invocation

To test a specific proxy engine, create a class with:

- Method `outer()` calling `this.inner()`.
- Both `outer` and `inner` eligible in the pointcut.
- An advice counter incremented by method name.
- A test calling `outer` through the proxy and checking the counter for `inner`.
- A test calling `inner` directly through the proxy.
- A test calling the target without the proxy if code permits.

**Do not assume the outcome before running on the real engine.** The Java examples in Section 8 are two explicitly defined structures, not representatives of every engine.

## 25. Common Misconceptions

**“If there is an interface, every call to the target goes through the handler.”** False. Callers must use the proxy, and internal calls on a separate target usually bypass it.

**“A subclass proxy definitely intercepts self-invocation.”** Incomplete. You must know the receiver is the subclass proxy and the method is overridable; a subclass proxy delegating to a separate target can bypass.

**“JDK dynamic proxy inherits the target class.”** False. It implements specified interfaces and uses an invocation handler.

**“A subclass proxy is always compatible with every final method.”** It can inherit final methods, but cannot override them to intercept via inheritance.

**“Final class means AOP cannot be used.”** False. Interface proxies or bytecode weaving can be used at appropriate boundaries.

**“Private methods can be subclass-overridden via reflection.”** False. Private methods are not overridden under Java inheritance; reflection and weaving are different mechanisms.

**“Just switching the class to a subclass preserves the state of an existing target.”** No. Two objects have different identities/lifecycles; field copying should not be assumed safe.

**“Proxies are slow because Java reflection is always slow.”** No blanket conclusion is possible. Cost depends on the handler, JIT, advice, hot paths, and workload.

**“A correct return value proves the proxy is right.”** Insufficient. You must check exceptions, advice order, side effects, self-invocation, identity, and bypass paths.

**“One proxy style is best for every program.”** No. The choice depends on type contracts, call-path control, and the points needing interception.

## 26. Conceptual Exercises

**Exercise 1 — Interface proxy and final class.** Class `FinalGateway` is final yet implements `GatewayPort`. The application only calls through `GatewayPort`. Can a JDK dynamic proxy be used?

**Hint:** Yes, if `GatewayPort` is a valid interface for `Proxy` and loader/module rules are met; the proxy implements the interface without needing to subclass `FinalGateway`.

**Exercise 2 — Concrete API.** A library requires a parameter of exact type `Worker`, not accepting `Port`. Can you pass a JDK dynamic proxy of `Port`?

**Hint:** An interface proxy cannot be cast to `Worker` if the proxy does not inherit `Worker`. You need an API change, an adapter at another boundary, a valid subclass proxy, or an equivalent solution.

**Exercise 3 — Self-invocation.** `Worker.batch` calls `this.execute`; the running object is `WorkerSubclassProxy` and `execute` has an override. Which call runs?

**Hint:** Virtual dispatch can invoke the override in the subclass. This differs from an interface handler delegating to a separate `Worker target`.

**Exercise 4 — Final method.** A subclass inherits `public final version()`. Why can't advice be printed by overriding it?

**Hint:** Java forbids overriding final methods. To observe calls, interception must be placed at another supported boundary.

**Exercise 5 — Constructor.** A base constructor calls an overridable method; the subclass proxy has not initialized its own state yet. What is the risk?

**Hint:** The override can run with uninitialized state; avoid calling overridable methods in constructors and check proxy generation constraints.

**Exercise 6 — Exception.** A handler calls `Method.invoke` and the target throws `IllegalArgumentException`. What does the handler receive?

**Hint:** Reflection usually delivers `InvocationTargetException`; the handler can extract its cause to rethrow the original error. Undeclared checked exceptions require watching for `UndeclaredThrowableException`.

**Exercise 7 — Multithreading.** A handler stores a shared `currentRequest` variable for logging. Two requests run concurrently. What can go wrong?

**Hint:** Events can be attributed to the wrong request; keep state per invocation and pass context across the right boundaries.

**Exercise 8 — Future return value.** After-returning advice prints “succeeded” when a method returns `CompletableFuture`. Is the task guaranteed to have finished?

**Hint:** No. Method return and future completion are different boundaries; observe completion if the policy requires it.

## 27. Checklist for Choosing a Proxy Style in Real Systems

- [ ] Clearly identify the interception point as **calls through the proxy**, not just method signatures.
- [ ] List the contracts callers need: interface or concrete class.
- [ ] Know whether the target is final/sealed or has final/private/static methods needing observation.
- [ ] Know which constructors a subclass needs and whether it can be validly defined.
- [ ] Check class loaders/modules and which interfaces are allowed to be proxied.
- [ ] Determine whether the subclass is the **actual receiver** or delegates to another target.
- [ ] Test self-invocation and direct target calls.
- [ ] Check `equals`, `hashCode`, `toString`, and identity.
- [ ] Ensure state already created on a target is not lost when switching to another proxy.
- [ ] Do not store per-invocation context in unprotected shared mutable fields.
- [ ] Test return values, checked/unchecked exceptions, causes, and side effects.
- [ ] Define the order of multiple advice/proxies.
- [ ] Include negative tests proving out-of-policy methods are not intercepted.
- [ ] Distinguish method return from asynchronous completion.
- [ ] Measure startup, class generation, throughput, tail latency, and allocation.
- [ ] Do not log tokens, passwords, or sensitive data in handler logging.
- [ ] Have an upgrade, debugging, and fallback plan if proxies do not fit.
- [ ] If a mandatory policy must never be bypassed, the architecture must close all protected paths.

## 28. Java 17 Reference Documentation

The following references verify the limits of the **specific Java APIs** used as examples; they do not define all of AOP:

- [Java SE 17 — Proxy](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Proxy.html): creating interface-implementing proxies and interface/class loader/module constraints.
- [Java SE 17 — InvocationHandler](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/InvocationHandler.html): dispatch rules and default method handling.
- [Java SE 17 — Method](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Method.html): reflective invocation and `InvocationTargetException`.
- [Java Language Specification — Overriding](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.4.8): overriding, final methods, and inheritance rules.

When bringing proxy-based AOP into production, consult the official documentation of **the tool generating the proxies**: join point selection, delegate vs. super invocation mechanics, precedence, lifecycle, and operational limits.

## 29. Conclusion

An **interface proxy** is a suitable choice when an application communicates via an interface contract and can control call paths so calls pass through a handler **delegating to a separate target**. A **subclass proxy** fits when a subtype relationship with a concrete class is needed and the class/methods permit inheritance and overriding. However, subclass proxies do not solve everything automatically: final/private/static/constructors, state, lifecycle, and internal delegation style all affect the result.

The key point is **never choose a proxy based solely on the name of the technique**. Identify who the receiver is, which objects calls traverse, whether methods use virtual dispatch, where the target might be used directly, and how return/exception contracts must be preserved.

A reliable proxy-based AOP design has **clear boundaries, testable coverage, no bypasses for mandatory policies, and no distortion of business behavior**.
