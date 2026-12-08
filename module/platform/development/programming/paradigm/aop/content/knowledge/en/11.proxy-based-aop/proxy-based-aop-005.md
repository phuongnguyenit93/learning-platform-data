# Impact of Private Methods, Static Methods, and Non-Overridable Members in Proxy-Based AOP

> **Learning Objectives:** Understand why proxy-based interception in Aspect-Oriented Programming (AOP) depends on dispatch mechanisms and call boundaries; distinguish **interface-based proxies**, **subclass-based proxies**, and **direct code weaving**; identify the impact of `private`, `static`, `final` methods, `final` classes, constructors, internal calls, and non-overridable members. From there, design appropriate pointcuts, advice, and tests while avoiding false generalizations like “AOP always intercepts” or “AOP can never intercept.”

## 1. Opening Scenario: Same Method, Different Call Paths

Suppose an object executes a data-saving operation. We want to add timing advice using a **proxy**.

~~~text
Client ──> Proxy ──> Target.save(...)
            |
            +── before / after / around
~~~

If the client calls `proxy.save(...)`, the call crosses the interception boundary. But if elsewhere the client holds `target` and calls `target.save(...)` directly, the same business method can run **without proxy advice**.

The situation becomes more complex when the target method is `final`, has a `private` helper, or calls a `static` method. These three traits relate to **Java's overriding/dispatch rules**, yet their effects on AOP **differ by proxy type**.

We distinguish:

- **Interface proxy:** an intermediary implementing an interface; a handler receives interface calls from the client.
- **Subclass proxy:** an intermediary that is a subclass, intercepting primarily by overriding eligible methods.
- **Bytecode weaving:** modifying code locations permitted by the join-point model; does not necessarily depend on method overridability.

Crucial point: a `final` method **cannot be overridden by a subclass**, yet **can be called through an interface proxy**. A `private` call **is not an overridable method**, yet a suitable method-execution weaver **may be able** to observe it. Therefore you must specify the **mechanism**, **interception point**, and **execution path**.

## 2. Three Questions Before Evaluating Modifiers

In AOP, a **join point** is a potential interception point, a **pointcut** selects points, and **advice** is added behavior. A **proxy/interceptor** blocks calls at an object boundary; a **weaver** can insert behavior at code sites if the join-point kind is supported. Being able to inspect metadata via Reflection does not imply being able to intercept execution.

Before saying a `private`, `static`, or `final` method “is unsupported by AOP,” check:

1. **What point is selected?** Interface call, method execution, constructor, or field access?
2. **How is interception performed?** Interface delegation, subclass override, or bytecode weaving?
3. **Does the execution path reach it?** Does the caller use the proxy or raw target, which receiver executes, and is the class within instrumentation scope?

Answering across these three layers distinguishes **cannot override**, **not exposed by proxy**, and **not selected by weaving** — three different root causes.

## 3. Interface Proxies Operate by Interface Contract

An interface proxy is created to implement one or more **interfaces** and provide an intermediary object. For Java Dynamic Proxy, instance method calls on the interfaces implemented by the proxy can flow through `InvocationHandler`.

Model:

~~~text
interface Worker {
    void execute();
}

class WorkerImpl implements Worker {
    public void execute() { ... }
}

caller ───> (Worker) proxy ──> InvocationHandler ──> WorkerImpl.execute()
~~~

*This is a descriptive structure, not a complete Java file.*

Key conditions:

- The caller must **invoke through the provided proxy reference**.
- The method to intercept lies in the **instance method contract of an interface** implemented by the proxy, or among methods specially handled by the proxy mechanism.
- The handler can proceed to the target, short-circuit, or handle errors per contract.
- The target using a `final` class **does not stop an interface proxy from sitting in front of it**, since the proxy does not need to inherit the target class.

### 3.1. An Interface Proxy Does Not Proxy Every Method on the Target

The target may have methods not declared in the interface:

~~~java
final class WorkerImpl implements Worker {
    public void execute() { /* ... */ }
    public void maintenanceOnly() { /* ... */ }
}
~~~

This is illustrative code. A caller with a `Worker`-typed variable cannot directly call `maintenanceOnly()`; a `java.lang.reflect.Proxy` implementing `Worker` **does not carry that method either**.

A target class may contain many methods, but an interface proxy only sits over the **surface exposed by the interface and the proxy mechanism**.

## 4. Subclass Proxies Rely on Overridability

Another proxy form generates or uses a **subclass** of the target class. The subclass overrides an overridable method to add behavior and then forwards to the superclass implementation.

~~~text
TargetClass
   ^
   |
TargetProxySubclass
   |
   +── override execute() {
           before();
           result = super.execute();
           after();
           return result;
       }
~~~

This relies on **Java's overriding rules**. Consequently:

- **`private` methods** cannot be overridden by a subclass.
- **`static` methods** are not polymorphically overridden; redeclaring the same name is *method hiding*, not virtual-dispatch interception.
- **`final` methods** disallow overriding.
- **`final` classes** disallow inheritance, so a subclass of that class cannot be created in the usual way.
- Constructors are not inherited/overridden methods.

**Distinguish** a superclass method with a `final` modifier from an interface method implemented by a `final` method on the target. An interface proxy intercepts at the intermediary layer **before calling the target**; a subclass proxy must override the target method itself to intercept the corresponding dispatch path directly.

### 4.1. Why Cannot “final” Imply “AOP Is Impossible”?

`final` restricts **overriding**; it does not forbid other code from calling a method, creating a proxy object **implementing an interface**, or every form of bytecode weaving.

A tool weaving bytecode into method bodies or suitable call sites can operate by a mechanism **other than subclass overriding**, if the join-point model and runtime constraints permit.

An accurate statement must state its scope:

> “A subclass proxy cannot override a `final` instance method; an interface proxy can still intercept interface calls to a target whose method implementation is `final`.”

## 5. `private` Methods: Not Overridable and Not Part of an Interface Proxy's API

In Java, `private` members belong to the declaring class's private scope. Subclasses do not override `private` methods of a superclass. If a subclass declares a method with the same name/signature, it is an independent member by language rules, not an override of the superclass's private method.

Example:

~~~java
class Base {
    private void check() {
        System.out.println("Base private");
    }

    public void run() {
        check();
    }
}

class Child extends Base {
    public void check() {
        System.out.println("Child public");
    }
}
~~~

*Code snippet illustrating Java rules; can be placed in a full file to run.*

The call `check()` inside `Base.run()` still refers to `Base`'s private member and does not dispatch to `Child.check()`. Therefore you cannot “override check” to intercept this helper using a subclass proxy.

### 5.1. What Can Still Be Observed?

If a caller invokes `proxy.run()`, advice at the `run()` boundary can run **before and after the entire operation**, encompassing the private helper executed inside. Yet that differs from an **independent join point** at `check()`.

To have dedicated advice around `check()`, you need a model and mechanism capable of observing the appropriate **method execution/call** site, not just an interface proxy.

### 5.2. Private Methods and Reflection

Java Reflection can locate metadata for a `private` method via `getDeclaredMethod`. However:

- Finding a `Method` **does not mean** a proxy has an interception path to every call.
- Actually invoking a private member is still subject to access and module controls.
- Using reflection manually to call a helper is **a new invocation**, not a substitute for `proceed` at the current join point.

Do not treat reflection as an automatic way to break through every proxy limitation.

## 6. `static` Methods: Method Hiding Differs From Overriding

A `static` method is bound to its declaring type and invoked by a mechanism different from virtual dispatch for instance methods. `static` methods are not **polymorphically overridden**.

Illustrative example:

~~~java
class Parent {
    static String label() {
        return "Parent";
    }
}

class Child extends Parent {
    static String label() {
        return "Child";
    }
}
~~~

This is *method hiding*. Calls using the respective class names select different methods per Java resolution rules; there is no polymorphic override call to a subclass handler merely because the runtime object is a `Child`.

### 6.1. Static Methods Do Not Pass Through Java Dynamic Interface Proxies

A static method declared on an interface **is not an instance method implemented/overridden** by the proxy. For example, `Tool.version()` is called on the interface name, not through a `proxy` reference.

A static method on a target class does not pass through the handler either merely because that class has a proxy for other instance methods.

### 6.2. Yet Bytecode Weaving Can Differ

If AOP has a join-point model supporting **method call or method execution for static methods** and the weaver processes the corresponding code, observation can exist. The impossibility of **subclass overriding** is not the impossibility of **every kind of weaving**.

State clearly: “cannot intercept static via *subclass overriding*” differs from “this AOP model does not support static method join points.”

## 7. `final` Methods: A Limit Specific to Inheritance

A `final` instance method prevents subclasses from overriding it. Thus, an **override-based subclass proxy** cannot insert advice by generating an override for that method itself.

~~~java
class BaseService {
    public final String calculate() {
        return "done";
    }
}
~~~

If a subclass redeclares `calculate()` with the same signature to override it, Java rejects it at compile time. A valid subclass generator must respect the same rule.

However:

- An interface proxy intercepts **calls entering via the interface** before invoking `BaseService.calculate()`, if the method implements an interface contract.
- A code weaver may offer another join-point kind not based on overriding.
- A `final` method can still **be called normally**; the restriction lies in where interception is placed.

**Do not equate `final method` with `method that can never be observed`.**

### 7.1. `final` Says Nothing About Whether Policy Ran

Even for non-final methods, a proxy only runs when callers take the right path. Overridability is an **enabling condition** for subclass proxies, not proof that every invocation passes through the proxy.

## 8. `final` Classes and Non-Subclassable Types

A `final class` declaration blocks subclassing that class. A proxy form that subclasses the target itself cannot use that approach to wrap a `final` class via inheritance.

Other Java constructs also merit attention:

- **Record classes** are final per Java semantics; you cannot subclass a record as an arbitrary target subclass.
- **Enum classes** have a specialized inheritance model and are not ordinary target classes for subclass proxies.
- **Sealed classes** restrict permitted subclasses; a dynamically generated subclass outside the permitted list cannot be accepted.
- **Sealed interfaces** are also not freely implementable by arbitrary dynamic proxy classes; standard Java Dynamic Proxy refuses creating proxies directly for sealed interfaces.
- **Constructors** are neither inherited nor overridden.
- **Fields** are not overridable methods; field hiding is not method dispatch.

### 8.1. A Final Class Can Still Sit Behind an Interface Proxy

If `final class PaymentImpl implements Payment`, a proxy implementing interface `Payment` can still forward calls to `PaymentImpl`.

Relationship:

~~~text
Payment interface
      ^
      | implemented by
   Proxy             final PaymentImpl
      |                      ^
      +---- delegates ------+
~~~

The proxy **does not inherit `PaymentImpl`**. Hence forbidding inheritance of the target does not directly prevent creating an interface proxy object.

The condition is that the API needing interception can actually go through **an unrestricted corresponding interface** and callers use the proxy instead of the target.

## 9. Comparison Table by Mechanism

| Member / Situation | Interface Proxy | Override-Based Subclass Proxy | Bytecode Weaving With Matching Model |
|---|---|---|---|
| Public instance method declared in interface | Can intercept when caller uses proxy | Possible if override is valid | Possible if point/code is in weaving scope |
| Target `final` method implementing interface | **Can intercept at interface proxy** | Cannot override `final` method | Possible if model/weaver supports |
| `private` helper inside target | No separate interception via interface proxy | Cannot override | Possible if pointcut/weaving supports private method join points |
| `static` method | Does not go through instance interface proxy | No override; only method hiding | Possible if model/weaver supports static join points |
| Target `final class` with suitable interface | **Can** create interface proxy | Cannot subclass target | Possible depending on scope and code limits |
| Target class without suitable interface | Java Dynamic interface proxy not directly applicable | Possible if target allows inheritance/overriding | Possible per supported point types |
| Constructor call/execution | Not automatically intercepted by method proxy | Constructors are not overridden | Possible in some join-point models |
| Direct field get/set | Not automatically intercepted | Fields are not overridden | Possible when field-access join points exist |
| Internal call `this.other()` | Does not automatically return to proxy | Depends on virtual dispatch of overridable methods | Possible if execution/call site is woven |
| Direct target call from outside | Does not go through handler | Can bypass if raw target object is used | Depends on which code sites were actually woven |

**The weaving column shows conditional capability, not a promise that every AOP system supports all rows.** A tool may support only a subset of points even when using bytecode instrumentation.

## 10. Java 17 Program #1: Interface Proxy Intercepts a `final` Target

This example intentionally uses a **final target class** containing a **final method implementation**, alongside `private` and `static` helpers. The program proves an interface proxy **still intercepts interface calls to a final method**, while private/static helpers do not automatically become handler calls.

**This is standard Java Dynamic Proxy illustrating interface-based interception; it is not a general AOP weaving engine.**

Create `InterfaceProxyLimitsDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class InterfaceProxyLimitsDemo {
    interface Work {
        String execute(String id);
        String state();
    }

    static final class FinalWorker implements Work {
        private int count = 0;

        @Override
        public final String execute(String id) {
            System.out.println("[target] execute " + id);
            privateStep(id);
            count++;
            return "done-" + id;
        }

        @Override
        public String state() {
            return "count=" + count;
        }

        private void privateStep(String id) {
            System.out.println("[target] private step " + id);
        }

        static String staticStep() {
            System.out.println("[target] static step");
            return "STATIC";
        }
    }

    public static void main(String[] args) {
        FinalWorker target = new FinalWorker();

        Work proxy = (Work) Proxy.newProxyInstance(
                Work.class.getClassLoader(),
                new Class<?>[] {Work.class},
                (proxyObject, method, arguments) -> {
                    System.out.println("[proxy] " + method.getName());
                    try {
                        return method.invoke(target, arguments);
                    } catch (InvocationTargetException wrapped) {
                        throw wrapped.getCause();
                    }
                }
        );

        System.out.println("-- via interface proxy --");
        System.out.println("[caller] " + proxy.execute("A"));
        System.out.println("[caller] " + proxy.state());

        System.out.println("-- direct target --");
        System.out.println("[caller] " + target.execute("B"));

        System.out.println("-- static method --");
        System.out.println("[caller] " + FinalWorker.staticStep());
    }
}
~~~

Compile and run on JDK 17 or newer:

~~~bash
javac InterfaceProxyLimitsDemo.java
java InterfaceProxyLimitsDemo
~~~

**Stdout:**

~~~text
-- via interface proxy --
[proxy] execute
[target] execute A
[target] private step A
[caller] done-A
[proxy] state
[caller] count=1
-- direct target --
[target] execute B
[target] private step B
[caller] done-B
-- static method --
[target] static step
[caller] STATIC
~~~

### 10.1. What Was Proven?

- `FinalWorker` is a **final class**, so it cannot be subclassed.
- `execute` is a **final instance method**, so it also cannot be overridden.
- Yet `Work` is a normal interface; `proxy.execute("A")` still goes through `InvocationHandler` before the handler calls the method on the target.
- `privateStep` runs inside the target, yet **no `[proxy] privateStep` line appears**; it is not an interface method.
- `FinalWorker.staticStep()` is invoked via the class, **not through the proxy object**.
- Calling `target.execute("B")` from the caller goes straight to the target, without printing `[proxy] execute`.

Thus `final` affects **subclass proxies** and **interface proxies** very differently. If a call is missed, inspect **which reference the caller uses**, not only the method modifier.

### 10.2. Limitations of the Example

The handler uses `Method.invoke` to forward. If the target method throws an error, reflection can wrap it in `InvocationTargetException`; the handler unwraps it to preserve the original cause. Other policies such as argument mutation, retries, or timing are not implemented here.

Standard Java Dynamic Proxy provides only one specific interception style. It does not modify `FinalWorker.execute`'s body, intercept constructors, or turn private methods into public join points.

## 11. Java 17 Program #2: A Subclass Cannot Override `private`/`static`/`final`

The example below simulates the **subclass proxy** idea using a hand-written subclass. It overrides **only** the overridable method `open`.

Save `SubclassOverrideLimitsDemo.java`:

~~~java
public class SubclassOverrideLimitsDemo {
    static class Base {
        public String open(String name) {
            System.out.println("[base] open " + name);
            privateStep(name);
            return "open-" + name;
        }

        public final String fixed(String name) {
            System.out.println("[base] final " + name);
            return "fixed-" + name;
        }

        private void privateStep(String name) {
            System.out.println("[base] private " + name);
        }

        public static String utility() {
            System.out.println("[base] static");
            return "static-result";
        }
    }

    static final class InterceptingSubclass extends Base {
        @Override
        public String open(String name) {
            System.out.println("[subclass advice] before open");
            String result = super.open(name);
            System.out.println("[subclass advice] after open");
            return result;
        }
    }

    public static void main(String[] args) {
        Base proxyLike = new InterceptingSubclass();

        System.out.println("[caller] " + proxyLike.open("X"));
        System.out.println("[caller] " + proxyLike.fixed("Y"));
        System.out.println("[caller] " + Base.utility());
    }
}
~~~

Compile and run:

~~~bash
javac SubclassOverrideLimitsDemo.java
java SubclassOverrideLimitsDemo
~~~

**Stdout:**

~~~text
[subclass advice] before open
[base] open X
[base] private X
[subclass advice] after open
[caller] open-X
[base] final Y
[caller] fixed-Y
[base] static
[caller] static-result
~~~

### 11.1. Why Does Only `open` Have Advice Lines?

`InterceptingSubclass` can override `Base.open` and place “before/after” statements around `super.open`. This is a point where **virtual overriding** works.

`Base.fixed` is `final`; the subclass inherits it yet **cannot override** it to add behavior into that method itself. Hence `proxyLike.fixed("Y")` runs the inherited implementation with no `[subclass advice]` lines.

`Base`'s `privateStep` is not overridden; when `Base.open` calls that helper, it runs `Base`'s body. `Base.utility` is `static`, with no virtual dispatch into `InterceptingSubclass`.

### 11.2. Do Not Confuse a Hand-Written Subclass With an Automatic Weaver

This program merely **illustrates overriding rules** in plain Java, defining no pointcuts, generating no proxies, and containing no weaving engine. In a real AOP system, a subclass mechanism may emit wrapping code or use other strategies depending on runtime capabilities.

If `fixed` must be intercepted, a **different boundary** is required: for instance, an interface proxy sitting outside the call if the target implements a suitable interface, or a weaving model supporting the appropriate join point. You cannot overcome Java override restrictions by renaming a method and still calling that an override.

## 12. Cases Java Intentionally Refuses to Compile

The following examples are solely for understanding language rules; **do not merge them into the two runnable Java files above**.

### 12.1. Inheriting a Final Class

~~~java
final class LockedType {}

class BadSubclass extends LockedType {}
~~~

The compiler rejects this because `LockedType` cannot be inherited.

### 12.2. Overriding a Final Method

~~~java
class LockedMethod {
    public final void execute() {}
}

class BadOverride extends LockedMethod {
    @Override
    public void execute() {}
}
~~~

The compiler rejects overriding a `final` method.

### 12.3. Using `@Override` on a Static Method

~~~java
class StaticBase {
    public static void run() {}
}

class BadStatic extends StaticBase {
    @Override
    public static void run() {}
}
~~~

`static` methods are not overridden; `@Override` here is invalid. If the annotation is removed and language rules are met, declaring the same name is *method hiding* rather than instance polymorphism.

### 12.4. Attempting to Override a Private Method

~~~java
class PrivateBase {
    private void act() {}
}

class MisleadingChild extends PrivateBase {
    @Override
    public void act() {}
}
~~~

In the example, private methods are not inherited as overridable methods, so `@Override` is invalid. Even without the annotation, `act` in the subclass does not become an interceptor for the superclass's private body.

**These errors are Java compile errors**, not evidence of a bad AOP pointcut.

## 13. Self-Invocation: Same Object Calling Its Own Method

Consider:

~~~java
interface Billing {
    void checkout();
    void charge();
}

class BillingImpl implements Billing {
    public void checkout() {
        charge();
    }

    public void charge() {
        // business logic
    }
}
~~~

This is an illustrative Java snippet.

With an **interface proxy** sitting in front of `BillingImpl`, the caller invokes `proxy.checkout()`. The handler intercepts `checkout` and forwards to `target.checkout()`. Inside `target.checkout()`, the `charge()` call runs directly on the target and does not automatically pass through the proxy.

The result can be that advice for `checkout` runs while separate advice intended for `charge` **does not run on this self-invocation**.

### 13.1. Subclass Proxies Can Differ on Virtual Calls

With a subclass proxy, if the running method actually executes on an **instance of the proxy class** and calls an overridable virtual method, virtual dispatch can route to the proxy class's override. Hence you cannot assert “self-invocation always bypasses every proxy.”

However, if the call is `private`, `static`, `final`, an explicit `super.method()` call, or a call onto another target outside the proxy instance, the outcome differs.

**Analyze by bytecode/dispatch and runtime object**, not merely by the label self-invocation.

### 13.2. Interception Capability in Method-Execution Weaving

If a weaving tool modifies the body of `charge` itself to place a hook at method execution, calls inside the target class can be observed **if the method body is woven and actually runs**. There is no requirement for the call to loop back through an interface proxy.

This shows the difference between intervening **at an object boundary** and intervening **at the executing code site**.

## 14. Method Call vs. Method Execution: Weaving Location Determines Coverage

In some AOP models there are two point kinds:

- **Method call join point:** the call activity at the **caller's site**.
- **Method execution join point:** the activity when the **target method body** executes.

An interface proxy typically operates as **interception at the proxy call boundary**, and one cannot automatically assume it provides the full semantics of both join point kinds above.

Example:

~~~text
Caller A  ─┐
           ├──> Worker.run() body
Caller B  ─┘
~~~

If only one caller goes through the proxy, the handler may miss the other call. If the method body is woven with suitable method-execution advice, both paths can be observed whenever they enter the woven body.

Conversely, call-site weaving inside **Caller A** does not automatically intercept call sites in **Caller B** if Caller B has not been woven.

An interception point for “method `run`” must be further specified by **location**: at caller, at proxy, or in the method body.

## 15. Constructors Are Not Overridable Methods

Java constructors are neither inherited like methods nor overridden. When `new Target()` runs, a target instance is initialized. A proxy built **afterward** to sit in front of the target cannot turn back time to intercept statements inside a constructor that has already finished.

With subclass proxies, creating a subclass object also involves superclass constructor chaining rules; an overridden method called too early from a constructor can observe subclass state **that is not yet fully initialized**.

Notes:

- Interface proxies do not automatically provide constructor join points.
- Subclass proxies cannot “override a constructor.”
- Some weaving models may provide constructor call/execution or initialization join points, though those points have their own semantics.
- Advice during initialization must be cautious about `this` escaping, virtual dispatch, and object invariants.

Do not expect “every `new` is observed by AOP” if the actual mechanism is only a method interceptor.

## 16. Fields and Accessors: Direct Access Is Not a Method Call

Example:

~~~java
class Account {
    private int balance;

    public int getBalance() {
        return balance;
    }
}
~~~

This is an illustrative declaration snippet.

An interface/subclass proxy can intercept calls to `getBalance()` if within scope and eligible. Yet accessing field `balance` **inside the body** does not automatically become an interface method call.

If other code reads/writes a field directly according to Java access permissions, that operation does not pass through a regular proxy method either.

Some weaving models offer **field get/set** join points, though not every proxy mechanism has that capability. Moreover, bytecode-level “field read/write” does not by default cover every state change caused by reflection, native code, or external systems.

## 17. Interface Default Methods and Private Interface Methods

Since Java 8, interfaces can declare **default methods**; since Java 9, interfaces can have **private methods** to reuse logic inside the interface.

With Java Dynamic Proxy:

- A **default method** is an interface instance method, so corresponding calls **can reach `InvocationHandler`**.
- The handler must decide how to proceed: call the implementation on the target, or use the appropriate default-invocation mechanism provided by Java.
- A **private interface method** is not an API external callers can invoke through the proxy as a public interface method.
- A **static interface method** is also not an instance method call through the proxy.

Do not assume “default methods always intercept every internal call they make.” Calls to private helpers or other methods inside a default method follow their own dispatch boundaries.

### 17.1. When the Target Has an Implementation of a Default Method

If the target overrides the default method or inherits the default implementation, having the handler call `method.invoke(target, args)` via reflection leads to the corresponding implementation on **the target**, which differs from directly invoking the **proxy's** default version.

Some Java APIs support specifically calling a default method via `InvocationHandler.invokeDefault` under appropriate conditions. This is a JDK API, not a universal rule across all AOP engines; verify the desired behavior when designing the handler.

## 18. Object Methods and Special Methods

With Java Dynamic Proxy, methods like `equals(Object)`, `hashCode()`, and `toString()` have dispatch rules routing them to the handler per the proxy contract. That must be handled deliberately.

For instance, a handler calling `proxy.toString()` inside `invoke` for logging can trigger `invoke` again, causing **recursion** if careless.

Conversely, `final` methods of `Object` such as `getClass()` are not overridden by the proxy like normal interface instance methods.

### 18.1. Do Not Equate Proxy Identity With Target Identity

`proxy == target` is usually false because they are two distinct objects. Having `equals`, `hashCode`, and `toString` handled by the handler means identity, map keys, and log outputs can differ from the target.

If external code casts to the implementation class `FinalWorker`, a Java Dynamic Proxy implementing only `Work` **is not an instance of `FinalWorker`**. This is a type constraint of the API: you cannot turn an interface proxy into a subtype object of a final target class.

**Design around an appropriate interface** if you want an interface proxy boundary to substitute for the target on intended call paths.

## 19. `final` Modifiers and Java Record/Sealed Types: Case-by-Case Assessment

Needing records, sealed types, or immutable objects does not mean abandoning AOP, yet it affects proxy choice.

### 19.1. Record

A record is a final class. You cannot subclass a record, yet a record can still **implement a regular interface**. If instance method calls go through a suitable interface proxy, that mechanism can sit in front of a record.

### 19.2. Sealed Class

A sealed class enumerates/limits allowed subclasses. A dynamically generated subclass not permitted by sealed rules cannot naturally become a subclass proxy of that sealed class. This is a constraint **of the inheritance mechanism**, not a ban on weaving method bodies in all circumstances.

### 19.3. Sealed Interface

Standard Java Dynamic Proxy has a constraint: it does not create proxies directly implementing a **sealed interface**. If API design requires a sealed interface for a closed type domain, consider another interception boundary rather than assuming an interface proxy works just like with an unsealed interface.

### 19.4. Immutable Types

An immutable class can be final; if its external interface still needs observation, an interface proxy can fit. However, an observational policy generally should not mutate immutable objects or try to intercept every field access to alter class semantics.

## 20. Access Modifiers and API Visibility

Java does not only have `private` and `public`. It also has **protected** and **package-private**; overridability/validity depends on access scope, packages, class loaders, and inheritance structure.

A dynamically generated subclass proxy must generally satisfy:

- Is creating a valid subclass of the target permitted?
- Is there an accessible valid constructor to instantiate the subclass?
- Is the method to override visible to the subclass in that context?
- Are package/module access rules satisfied?
- Does the method lack modifiers forbidding overrides?
- Does the code run in the right class loader/module?

A `protected` method **can be overridden** under valid conditions; a `private` method cannot. Package-private methods also have their own package and runtime-package rules.

**Do not assume all non-public methods behave alike.** Java inheritance and access rules vary by modifier and subclass creation environment.

## 21. Modules, Class Loaders, and Class Identity

On modern JVMs, the **Java Platform Module System (JPMS)** restricts type accessibility and the ability to create/read metadata across modules.

A proxy/interceptor can run into issues such as:

- An interface lacks valid accessibility in the desired loader/module.
- A module does not open a package for required reflection.
- Target class and proxy class reside in different modules/loaders.
- A type with the same name loaded across multiple class loaders **lacks identical runtime identity**.
- Generated subclass code cannot satisfy expected package/private/protected access rules.

Do not confuse:

- **The compiler accepting source.**
- **The proxy generator creating an intermediary class.**
- **The handler validly invoking the target via reflection.**
- **The caller casting and invoking the intermediary object.**

These are separate layers that can fail at different times.

## 22. Bytecode Weaving Does Not Rely Entirely on Overriding

Some forms of weaving directly transform **method bodies**, **call sites**, or **field access points** at the bytecode level. Then whether a method is `final`, `private`, or `static` **does not automatically rule out interception**: the main constraints lie in the **join-point model, scope, valid bytecode, and tool limits**.

Yet do not draw the opposite conclusion that bytecode weaving always intercepts:

- Every constructor, especially while an object is not yet fully initialized.
- Native method bodies.
- All JVM-generated methods/lambdas identically.
- Field accesses via reflection or native code.
- Classes already loaded beforehand.
- Methods when the VM restricts retransformation/redefinition.
- Points on AOT/native platforms lacking corresponding JVM instrumentation.

A technical choice must rest on **the tool's documented join-point set**, weaving method, JVM version, and actual testing.

### 22.1. Why Not Simply Switch From Proxy to Weaver to “Solve Everything”?

Weaving can increase coverage, yet brings added risks: bytecode compatibility, class loaders, JPMS, instrumentation permissions, startup/class loading, performance, and multi-aspect coordination. Deeper intervention is not automatically better for every requirement.

When a policy only needs to observe a public API, a simple interface proxy can be easier to maintain. When fields/constructors/internal execution are needed, another model or an explicit observable boundary in business design may be required.

## 23. Easy-to-Miss Nuance: Final Methods on Interface Proxies

The following statement is **false if stated without scope**:

> “Because the method is declared final, AOP cannot intercept it.”

A `final` instance method can implement an interface method. When callers use an **interface proxy**, the handler receives the call before forwarding to the target's `final` method; thus interception still occurs on the outside.

What is true:

> “If the proxy mechanism needs to **override that final method itself** in a subclass, it cannot do so.”

Hence a design rule: when evaluating a modifier, **ask which operation the modifier affects** — overriding, dispatch, reading metadata, weaving bodies, or only caller entry paths.

## 24. When a Pointcut Is Valid Yet Advice Does Not Run

Cases commonly appearing in proxy-based AOP:

1. Caller invokes the target directly without using the proxy.
2. Pointcut targets a method **absent from the proxy interface**.
3. A subclass proxy cannot override a `final` method.
4. A `final class` target cannot be subclassed.
5. A `private` method is called inside the target, not via the proxy.
6. A `static` method is invoked directly on the class.
7. Constructor/field operations are not a join-point kind supported by the proxy.
8. An internal call does not cross the designed proxy boundary.
9. An outer advice short-circuits and does not proceed, leaving inner advice unrun.
10. A dynamic pointcut condition does not match on that call.
11. The method has an overload with a different signature, or the interface maps differently than expected.
12. The handler ran, yet the logger/sink itself dropped the event.

Not all of these are **runtime bugs** or **AOP engine bugs**. Some are correct consequences of the model and call path. What matters is checking against the **coverage contract the application promised**.

## 25. Around Advice and `proceed` When Hitting Proxy Limits

In around advice, `proceed` or an equivalent continuation normally transfers control to the rest of the chain. However:

- Not calling `proceed` can **skip the original target** per the mechanism's semantics.
- Calling it multiple times can **re-execute the inner part** if permitted.
- Calling it once at an outer layer does not guarantee the target runs exactly once if inner advice short-circuits or retries.
- `finally` advice can run on return and throw paths given proper unwinding.
- An exception thrown by the advice itself can mask the original error.

These points are **partially independent** of `private`/`static`/`final` methods. If the call **never goes through the proxy**, even advice with a properly written `proceed` is never triggered.

### 25.1. Do Not Re-Call the Method Yourself Instead of `proceed`

Advice calling the intercepted method again through the same proxy can create a loop:

~~~text
handler -> proxy.execute() -> handler -> proxy.execute() -> ...
~~~

Or if it calls the target directly, it can **bypass other advice** in the chain. Use the continuation according to the mechanism's contract instead of assuming a reflection call is equivalent to `proceed`.

## 26. Test Table for Non-Overridable Members

| Case | Expected Question |
|---|---|
| Interface proxy → final target method | Does the handler run? Does it return properly? |
| Interface proxy → final target class | Can the proxy implement the interface and run? |
| Direct call to target final method | Is the handler bypassed as the model predicts? |
| Private method called inside target | Is there separate interception or only within the outer method scope? |
| Static method on target | Is it called directly outside the instance proxy? |
| Subclass proxy → public overridable method | Can the override insert before/after? |
| Subclass proxy → final method | Is overriding forbidden or is there no advice on that method itself? |
| Subclass proxy → final class | Is subclassing prevented by Java rules? |
| Protected/package-private method | Are package/module conditions met for valid overriding? |
| Internal method call on target | Does dispatch route through proxy/subclass override or bypass? |
| Default method on interface | Under what contract do handler/target handle default methods? |
| Object `equals/hashCode/toString` | Does the handler have safe identity and recursion semantics? |
| Constructor and field access | Does the tool support the corresponding join-point kinds? |
| Bytecode-woven method execution | Does it observe internal/direct calls accurately? |

Combine positive and negative tests. A single `[proxy] execute` log does not prove **all** `execute` calls pass through the proxy.

### 26.1. Count the Target Instead of Only Counting Advice

A test case can run the handler twice while business code runs once, or vice versa. Use a **counter inside the target** and a **counter inside the interceptor** to verify execution counts match design.

In `InterfaceProxyLimitsDemo`, `execute` ran business logic twice while only passing through the proxy once.

## 27. Performance, Security, and Call Correctness

Adding interception has costs: proxy dispatch, reflection or wrapper code, pointcut evaluation, context creation, logging, serialization, and possibly state synchronization.

With `private`/`static`/`final`, the danger is not only missing logs, but **false coverage assumptions**. For instance, if a mandatory access-control policy sits only in an interface proxy while the system has a direct-target call path, a **check-bypassing path** may exist.

Therefore:

- Do not use a simple proxy as a security barrier if other trusted paths bypass it.
- Enforce mandatory business invariants at genuinely controlled boundaries or within the owning business components.
- Prove coverage via integration tests, not merely unit tests of the handler.
- Do not automatically log all arguments since they can expose tokens, account details, or sensitive data.
- Design logger/interceptor errors so observational policies do not accidentally alter business outcomes/exceptions.
- Measure overhead on high-frequency methods; do not widen pointcuts merely because a tool allows it.

### 27.1. Observation Does Not Equal Access Enforcement

Advice printing `ACCESS CHECK PASSED` on one proxy path does not ensure every call in the system passed the check. When a mandatory policy is needed, define **the entire access boundary**, not just one proxied call path.

## 28. Decision Process When Encountering Special Modifiers

A structured decision path:

1. **What is the requirement?** Logging public APIs, timing internal methods, tracking fields, or controlling constructors?
2. **Which interception tool is used?** Interface proxy, subclass proxy, bytecode weaving, instrumentation?
3. **Is the join-point kind supported?** Do not infer from the word “AOP.”
4. **Which modifiers do the method/class have?** Private, static, final, sealed, record, protected, package-private?
5. **Is there a suitable interface?** Can callers use an interface proxy instead of the implementation class?
6. **Do calls pass through the proxy?** Including self-invocation and direct references.
7. **If using a subclass, can it validly inherit and override?** Check constructors, modules, packages, and method visibility.
8. **If deeper reach is needed, does weaving support it?** Check scope, bytecode/version, and join-point semantics.
9. **Does advice preserve original behavior?** Return values, exceptions, and invocation counts?
10. **Are unintercepted paths tested too?** Avoid promising unrealistic coverage.
11. **Are there security/reliability impacts if missed?** If so, place the policy at a guaranteed boundary.
12. **Is there a simpler option?** An explicit API wrapper/decorator is sometimes easier to control than deep weaving.

The goal is **designing accurately for requirements and limits**, not using the most complex tool.

## 29. Self-Check Questions

### Question 1. Does `final` render all AOP powerless?

A `final class` implements `Service`; method `execute` in the implementation is `final`. Callers invoke `Service` via Java Dynamic Proxy. Can the handler run?

**Answer:** Yes, if the proxy is created properly and callers use the proxy. The handler intercepts the interface call; it does not override the target's final class/final method.

### Question 2. Why can't a subclass proxy override `final`?

**Answer:** Java forbids subclasses from overriding a final instance method. To observe using a subclass, choose an overridable method or another interception boundary.

### Question 3. Private helper

A public method is intercepted by a proxy and calls a private helper. Will the handler definitely receive an extra invocation for the private helper?

**Answer:** No. Interface proxies do not automatically intercept internal private helpers. The private code runs inside the target, not as an interface call through the proxy.

### Question 4. Static method

A subclass declares a static method with the same name as the superclass. Is this a polymorphic override that runs the handler?

**Answer:** No. This can be *method hiding*, not overriding. An instance interface proxy does not automatically intercept static methods.

### Question 5. Self-invocation

A client calls `checkout()` through an interface proxy; inside the target, `checkout` calls `charge()` via `this`. If the handler does not log `charge`, must we conclude `charge` did not run?

**Answer:** No. `charge` can still run directly on the target. Missing handler logs do not prove missing business execution.

### Question 6. Final classes and records

A record implements interface `Readable`. Can a subclass proxy of the record be created? Can an interface proxy be considered?

**Answer:** Records are final so they cannot be subclassed. An interface proxy can apply if the interface meets the mechanism's constraints and callers use the proxy.

### Question 7. Sealed interfaces

A tool using standard Java Dynamic Proxy wants to directly implement a sealed interface. Can it be assumed to succeed like a normal interface?

**Answer:** No. Sealed interfaces restrict implementing classes; standard Java Dynamic Proxy does not create proxies directly implementing sealed interfaces.

### Question 8. Bytecode weaving

Is a `private` method absolutely forbidden for every form of AOP?

**Answer:** No. It cannot be overridden and is not separately intercepted by a normal interface proxy; another weaving model can observe matching method executions if the tool/VM supports it.

### Question 9. Static methods and fields

A proxy intercepts `getBalance()`. Does that prove every read of field `balance` is intercepted?

**Answer:** No. Calling a getter is a method invocation, whereas field reads can be another join-point kind or outside the proxy model.

### Question 10. Subclass self-invocation

A subclass proxy overrides `open()`. Another method on the **same proxy instance** makes a virtual call to `open()`. Can it go through the override?

**Answer:** Yes, via virtual dispatch if the call is not bound to another implementation and the override is valid. Therefore do not assert that every self-invocation bypasses all proxy types.

### Question 11. Object methods

What risk arises if a handler logs `proxy.toString()` inside the handler itself?

**Answer:** `toString()` on a Java Dynamic Proxy can route through the handler; the handler calling back into the proxy can cause unintended recursion. Define Object-method handling explicitly.

### Question 12. Mandatory policies

An authorization policy runs only when callers use an interface proxy. Can you claim every call to the target is checked?

**Answer:** No, if direct target call paths or other paths outside the proxy boundary exist. Mandatory policies must be enforced where coverage is guaranteed.

## 30. Key Takeaways

- **`private`** cannot be overridden; private helpers on the target do not automatically get separate interception with interface proxies.
- **`static`** is not polymorphically overridden; method hiding differs from interception via virtual methods.
- **`final method`** blocks subclass overriding, **does not by default block interface proxies** sitting in front of calls to a final implementation.
- **`final class`** cannot be subclassed, yet can implement interfaces and sit behind an interface proxy.
- **Record/sealed types** add constraints to subclass/proxy strategies; inspect exact types.
- **Constructors and fields** cannot be treated like ordinary virtual instance methods via proxies alone.
- **Self-invocation** depends on call path: interface proxies on targets are usually bypassed, while subclass overrides can be dispatched to in valid cases.
- **Bytecode weaving** can differ from proxies in observing private/static/final, depending on join-point model, scope, and JVM limits.
- **A valid pointcut is not enough**: you must have a supported point kind, a working interception mechanism, and runtime paths passing through the right location.
- Observational/control policies need **positive/negative tests**, value/exception preservation, and avoidance of overclaiming coverage.

**Key conclusion:** When evaluating a method that is `private`, `static`, or `final`, ask **“does the tool need to override that method, intercept calls through an interface, or weave directly into the code?”** Only after answering that can you determine how the modifier actually constrains the kind of AOP being applied.
