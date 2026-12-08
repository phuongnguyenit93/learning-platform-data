# Inheritance, Method Overriding, and the Impact of Polymorphism on AOP Pointcuts

## 1. Why Do Pointcuts Become Harder to Predict with Inheritance?

In **Aspect-Oriented Programming (AOP)**, a pointcut is a rule that selects the **join points** where advice will intercept. For a standalone class, learners usually start with examples selecting method executions by name, parameter types, or class. Yet in object-oriented systems, a caller may know an **interface** or **superclass**, while the real object is a **subclass**. A subclass can inherit a method intact, override it, or add overloads.

From there arise questions that a method name alone cannot answer:

- Caller writes **Base ref = new Child()**, then calls **ref.work()**: should the pointcut expression evaluate **Base**, **Child**, or both?
- **Child** does not override **work()**: which method body executes, and on which class is the method declared?
- **Child** overrides **work()**: which join point in the program changed, and did the call site on the caller side change?
- Is a pointcut selecting **call** equivalent to a pointcut selecting **execution** in all polymorphic situations?
- Does an annotation on a superclass method automatically apply to the overriding method in a subclass?
- If the system uses a **proxy**, do all calls through the interface and internal self-calls go through the interceptor?

This article uses **Java 17+ rules** to determine what actually happens at runtime, and from there design pointcuts and verify advice. Different AOP models support different kinds of join points; a tool's pointcut syntax is simply a concrete way of expressing those shared concepts.

**Central principle:** distinguish *static type and call site*, *actual runtime type of the object*, *actual method chosen to run*, and *where the AOP mechanism intercepts*. These four pieces of information are related, but not always identical.

## 2. Java Concepts You Must Understand Before Writing Pointcuts

### 2.1. Inheritance

A subclass can receive inheritable instance methods from a superclass. For example:

~~~java
class Base {
    void inherited() {
        System.out.println("Base.inherited");
    }
}

class Child extends Base {
    // Does not redeclare inherited()
}
~~~

This is an **illustrative snippet**, not a standalone program. When a **Child** calls **inherited()**, the body declared in **Base** executes. Having an object of type **Child** does not automatically generate a separate copy of that method body inside **Child**.

This matters for pointcuts: if selecting by the **class containing the method declaration/body**, the condition may match **Base**; if selecting by the **runtime type of the receiver**, the condition may match **Child**. Those are two different selections.

### 2.2. Overriding

An instance method in a subclass can **override** a corresponding instance method inherited from a superclass if it meets Java's rules.

~~~java
class Base {
    void process() {
        System.out.println("Base.process");
    }
}

class Child extends Base {
    @Override
    void process() {
        System.out.println("Child.process");
    }
}
~~~

When called normally through a reference of type **Base** whose actual object is **Child**, the JVM uses **dynamic dispatch** to choose the appropriate override, **Child.process()**.

### 2.3. Polymorphism

The **type of a variable** at compile time and the **type of the actual object** at runtime can differ:

~~~java
Base service = new Child();
service.process();  // Executes Child.process()
~~~

When resolving a call, Java uses static information to determine a valid method and invocation form; for appropriate virtual/interface calls, Java uses the object's actual class at runtime to pick the implementation.

Hence, **static type affects call compilation**, while **runtime type affects which overridden method executes**.

### 2.4. Overriding Differs from Overloading

**Overriding** replaces how the same instance contract is implemented in a subclass. **Overloading** adds a method with the same name but a different parameter list; overload selection is primarily determined by types at compile time.

For example, **Base.select(Object)** and **Child.select(String)** are two distinct overloads, not Child overriding Base.select(Object). With a variable of type **Base**, calling **select("hello")** can still pick **Base.select(Object)** because the compiler only sees overloads accessible through **Base**.

### 2.5. Method Hiding Differs from Overriding

A **static** method in a subclass with the same signature as a static method in a superclass is **method hiding**, not dynamic overriding.

~~~java
class Base {
    static void kind() {
        System.out.println("Base");
    }
}

class Child extends Base {
    static void kind() {
        System.out.println("Child");
    }
}
~~~

**Base.kind()** runs Base's code; **Child.kind()** runs Child's code. Calling a static method via an instance variable, though permitted by Java in certain contexts, is confusing; call through the class name instead. **Pointcuts on static calls must not rely on dynamic dispatch assumptions.**

## 3. Four Perspectives on a Method Call

Consider the information observable at an instance call:

| Perspective | Example | Role in Pointcut Selection |
|---|---|---|
| **Static type at call site** | Variable declared as **Base** | Affects how the compiler resolves the call expression and signature at the call join point |
| **Target object at runtime** | Actual instance is **Child** | Can be filtered by runtime type conditions such as `target` in supporting models |
| **Executing declaration/body** | **Child.process()** or **Base.inherited()** | Determines the execution join point of the method body actually running |
| **Location and type of code containing the join point** | Call sits inside **Controller**, body sits inside **Service** | Lexical rules like `within`/`withincode` can match differently |

Diagram:

~~~text
Caller has reference of type Base
             │
             │ calls ref.process()
             ▼
        CALL join point
        (signature/call site)
             │
             ▼
      Java dynamic dispatch
             │
             └──► actual object: Child
                         │
                         ▼
                 Child.process()
                 EXECUTION join point
                         │
                         ▼
                  Advice (if matched)
~~~

The diagram illustrates **a dynamically dispatched instance call** and distinguishes the observable entities. Not all AOP tools expose both call and execution join points; some tools only intercept calls passing through a proxy object.

## 4. Call Pointcuts and Execution Pointcuts Are Not Synonymous

A rich AOP model, such as AspectJ, distinguishes two kinds:

- **Method call join point:** the point where a method call is issued. Signature information there relates to the **static type used to access the method**.
- **Method execution join point:** the point where a method body actually begins and executes. Signature information there relates to the **declaring type of the method being run**.

Illustrative **AspectJ syntax** examples, with shortened type names:

~~~text
call(* Base.process(..))
execution(* Base.process(..))
~~~

These two expressions **cannot be treated as equivalent** in all polymorphic situations.

Given:

~~~java
Base ref = new Child();
ref.process();
~~~

The caller sees the **Base.process()** contract at the call expression, but Java dispatches to the override **Child.process()**. A **call** pointcut referencing the Base signature on the caller side can match the call site, whereas an **execution** pointcut targeting specifically the **Base.process()** body will not mean "every call to method `process` via a `Base` reference," because the override in `Child` may be the body that actually runs.

**Note on syntax and matching:** a selector containing type patterns, subtype notation, and inherited-method matching rules can make the matched set broader than an exact class-name comparison. Conclusions about an actual pointcut must be based on the semantics of that specific weaver and on verifying the matched points; do not infer solely from Java-like syntax.

### 4.1. The Same Execution Can Be Called from Multiple Callers

When multiple callers with different reference types all dispatch to **Child.process()**, they can produce **several different call join points** while triggering the **execution join point** of `Child.process` on each run.

If the goal is "every time `Child.process` code runs," intercepting at the execution boundary may fit. If the goal is "every call issued from class `ClientX`," selecting at the call site and lexically scoping to `ClientX` may fit better.

### 4.2. The Same Call Site Can Dispatch to Different Executions

One line:

~~~java
void invoke(Base service) {
    service.process();
}
~~~

Can be called with an instance of `Base`, `Child`, or another subclass. The call site inside **invoke** does not change, yet the executing body changes with the runtime receiver. That is precisely why **selecting a call site** differs from **selecting the executing implementation**.

### 4.3. `super` Calls Have Special Semantics

When subclass code writes **super.process()**, Java invokes the appropriate superclass implementation under super-invocation rules rather than normal virtual dispatch from the subclass down to its own override.

In the **specific AspectJ model**, method-call join points do not include **super** calls to instance methods in the same way as ordinary call join points. However, the execution join point of the superclass method can still be observed if it actually runs. Do not impose that trait as a universal limitation for all AOP runtimes, though it shows why knowing the join point kind is mandatory.

## 5. Static Type vs. Runtime Type: Select by Signature Pattern or Object Condition?

A pointcut can usually express one of two ideas:

1. **Select by static signature/type pattern:** e.g., a method named `process`, declared in a defined family of types.
2. **Select by runtime type of the object:** e.g., only when the target is actually **Child** or one of its subtypes.

In some AOP languages, both kinds of conditions can be combined.

Tool-neutral pseudocode:

~~~text
pointcut interesting =
    method-execution named "process"
    AND runtime-target is-a Child

before interesting:
    log("a Child object runs process")
~~~

In this form, **runtime-target is-a Child** can be true even when a `Child` object runs a method inherited unchanged from `Base`, provided the join point kind supports that condition and the base method is instrumented.

That is the difference between:

- "**A method body declared in `Child`** executes."
- "**A `Child` object** performs an operation."

Two descriptions that sound close in conversation yet lead to different pointcuts.

### 5.1. `this` and `target` in an AOP Model That Has Them

Consider the pointcut designators **this(Type)** and **target(Type)**:

- At a **call join point**, **this** is normally the object executing code on the **caller** side, while **target** is the object receiving the call.
- At an **execution join point** of an instance method, **this** and **target** are both normally bound to the object whose method is executing.
- In a `static` context, there is no suitable target instance for these conditions.

Pseudocode illustrating the idea:

~~~text
call to Base.process
AND target instance-of Child
AND this instance-of CommandHandler
~~~

The condition above targets "**`CommandHandler` calls a method whose runtime receiver is `Child`**," rather than simply "`Child` is running a method."

**Caution:** the exact meaning of `this`/`target`, object availability at a join point, and composition syntax must be read from the specific AOP language. In particular, never automatically equate **this** with the proxy, target, or caller across all interception mechanisms.

### 5.2. Subtype Conditions with the `+` Notation in AspectJ

In AspectJ type patterns, the **+** suffix denotes the specified type together with its subtypes. An example signature pattern:

~~~text
execution(* example.Base+.process(..))
~~~

It conveys the intent to select executions of **process** within the scope of type **Base and its subtypes** under AspectJ matching rules.

Do not confuse **Base+** with a runtime type check on every object. The pattern in **execution** evaluates signatures and join point scope per language rules; when a method is **inherited without override**, the execution's declaring type can still be `Base`. If the requirement truly depends on the runtime receiver, express or test that condition separately instead of inferring from `+` that the tool inspects every instance type at runtime.

Similarly, **Base+** does not by itself resolve whether the observed class is included in weaving scope or whether calls pass through an interceptor.

## 6. Inheriting a Method Without Overriding It

Consider:

~~~java
class Base {
    void inherited() {
        System.out.println("Base.inherited");
    }
}

class Child extends Base {
    // Does not override inherited()
}
~~~

If you call **new Child().inherited()**, the JVM can execute the **Base.inherited() body**. No new **Child.inherited()** body is created simply because the object belongs to `Child`.

When a pointcut restricts by the class containing the executing code—e.g., "inside code declared directly in `Child`"—the inherited method may fall outside the selected set even though the runtime object is `Child`.

There are at least three different policies:

| Requirement | How to Think About Point Selection |
|---|---|
| Observe every execution of **Base.inherited()** body | Select execution of the method declared in `Base` |
| Observe the `inherited` operation when receiver is **Child** | Select appropriate execution plus runtime target condition belonging to `Child` if supported |
| Observe callers in a module calling **inherited** | Select call join points by caller site, optionally adding a target condition |

**Important note on static weaving:** if the body of **Base.inherited()** is not in the set of woven classes, a pointcut checking runtime target will not make advice appear out of thin air. You must verify the bytecode or call path the weaver actually controls.

### 6.1. Overriding Changes Execution Pointcuts

When `Child` declares:

~~~java
@Override
void inherited() {
    System.out.println("Child.inherited");
}
~~~

The new body belongs to `Child`. A pointcut previously attached only to `Base`'s body may no longer observe calls dispatched to the override. This is a form of **coverage shift after refactoring** even though callers did not change their calls at all.

When a policy must apply consistently to an entire class family, explicitly declare subtype scope or an interface contract, and test both overriding subclasses and subclasses that merely inherit.

## 7. Complete Java 17 Example: Polymorphism, Overriding, Overloading, and Proxies

The following example isolates phenomena that can make pointcuts misfire:

- **Base ref = new Child()** invokes the override at runtime.
- **Base.outer()** calls **inner()**; when the object is `Child`, the internal call still dispatches to **Child.inner()**.
- **inherited()** and **final fixed()** run bodies inherited from `Base`.
- **select(Object)** and **select(String)** are overloads; selection depends on reference type/call visibility at compile time.
- **kind()** is static method hiding.
- A **JDK dynamic proxy** intercepts calls through interface **Action**. Inside **outer()**, the internal call to **inner()** does not pass back through the proxy in this example, even though the JVM dispatches properly to `Child.inner`.

Create file **PolymorphismPointcutDemo.java**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class PolymorphismPointcutDemo {
    interface Action {
        void outer();
        void inner();
    }

    static class Base implements Action {
        @Override
        public void outer() {
            System.out.println("Base.outer");
            inner();
        }

        @Override
        public void inner() {
            System.out.println("Base.inner");
        }

        public void inherited() {
            System.out.println("Base.inherited");
        }

        public final void fixed() {
            System.out.println("Base.fixed");
        }

        public static void kind() {
            System.out.println("Base.kind");
        }

        public void select(Object value) {
            System.out.println("Base.select(Object)");
        }
    }

    static class Child extends Base {
        @Override
        public void inner() {
            System.out.println("Child.inner");
        }

        public static void kind() {
            System.out.println("Child.kind");
        }

        public void select(String value) {
            System.out.println("Child.select(String)");
        }
    }

    static Action proxy(Action target) {
        return (Action) Proxy.newProxyInstance(
                Action.class.getClassLoader(),
                new Class<?>[]{Action.class},
                (proxy, method, args) -> {
                    System.out.println("intercept: " + method.getName());
                    try {
                        return method.invoke(target, args);
                    } catch (InvocationTargetException e) {
                        throw e.getCause();
                    }
                });
    }

    public static void main(String[] args) {
        Base value = new Child();
        System.out.println("direct:");
        value.outer();
        value.inherited();
        value.fixed();
        value.select("text");
        ((Child) value).select("text");
        value.kind();
        Child.kind();

        System.out.println("proxy:");
        Action observed = proxy(value);
        observed.outer();
        observed.inner();
    }
}
~~~

Compile and run on JDK 17 or later:

~~~bash
javac --release 17 PolymorphismPointcutDemo.java
java PolymorphismPointcutDemo
~~~

Exact stdout:

~~~text
direct:
Base.outer
Child.inner
Base.inherited
Base.fixed
Base.select(Object)
Child.select(String)
Base.kind
Child.kind
proxy:
intercept: outer
Base.outer
Child.inner
intercept: inner
Child.inner
~~~

**Line-by-line analysis:**

1. **value.outer()** runs the body of **Base.outer()**, because `Child` does not override `outer`. Inside `outer`, **inner()** is an instance method overridden by `Child`, so Java dispatches to **Child.inner()**.
2. **value.inherited()** and **value.fixed()** use `Base`'s bodies. **fixed** is `final`, so `Child` cannot override it; that does not prevent a bytecode-weaving mechanism supporting execution of `final` methods from observing that body.
3. **value.select("text")** picks **Base.select(Object)** because `value`'s declared type is `Base` and the compiler does not see the **Child.select(String)** overload through `Base`.
4. Casting **(Child) value** makes the **select(String)** overload visible, so `Child`'s version is called.
5. **value.kind()** is a static call via a variable, so it still picks **Base.kind()** by static type; **Child.kind()** calls `Child`'s version. In real code, write **Base.kind()** to avoid misunderstanding.
6. **observed.outer()** goes through the proxy so **intercept: outer** prints. After the handler delegates to `Base.outer` on the `Child` object, the internal **inner()** call runs directly and dispatches to `Child.inner` without producing another **intercept: inner** line.
7. **observed.inner()** is a separate call through the proxy, so **intercept: inner** prints before **Child.inner**.

**Boundary of the example:** this is plain Java with a JDK dynamic proxy, **not a bytecode weaver**, and it does not claim every AOP tool can only observe the two methods on `Action`. The example primarily verifies Java dispatch and the dependence of interception on actual execution paths.

## 8. Interface Inheritance and Implementation

An interface can define a contract implemented by many classes:

~~~java
interface Payment {
    void pay();
}

class CardPayment implements Payment {
    @Override
    public void pay() {
        // Perform card payment
    }
}

class BankPayment implements Payment {
    @Override
    public void pay() {
        // Perform bank payment
    }
}
~~~

This is an illustrative snippet; the method bodies do not currently perform payment logic. When a caller declares **Payment payment**, runtime can dispatch to **CardPayment.pay** or **BankPayment.pay**.

There can be three ways to set a policy:

- **By contract:** every implementation of `Payment` must be recorded.
- **By implementation group:** only `CardPayment` or only classes in a specific package.
- **By runtime context:** only objects/arguments meeting conditions on a specific call.

If using an **execution pointcut** matching only one implementation, adding another implementing class might not be covered automatically. If using a **call pointcut** at call sites through the interface, you can observe calls coming from woven callers, though other callers or internal paths still must be evaluated separately.

**Point to verify:** some tools recognize pointcuts on interface methods via metadata and infer implementations; some rely on bytecode/method bodies; some proxy mechanisms only see methods declared on the interface. Do not assume that defining a pointcut using an interface name automatically covers every implementation across every engine.

## 9. When a Subclass Overrides: How Far Are Annotations Inherited?

A common pitfall is placing a policy marker annotation on a method in `Base`, after which a subclass overrides it without copying the annotation.

In Java, **method annotations are not automatically inherited like class annotations marked with `@Inherited`**. **`@Inherited`** has a mechanism for annotations on classes (per Java rules); it does not automatically cause an overriding method to receive the parent method's annotation.

Runnable Java 17 example:

Create file **OverrideAnnotationDemo.java**:

~~~java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.ElementType;

public class OverrideAnnotationDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Observed {}

    static class Base {
        @Observed
        public void process() {}
    }

    static class Child extends Base {
        @Override
        public void process() {}
    }

    static class Inheriting extends Base {}

    public static void main(String[] args) throws NoSuchMethodException {
        var baseMethod = Base.class.getDeclaredMethod("process");
        var childMethod = Child.class.getDeclaredMethod("process");
        var inheritedMethod = Inheriting.class.getMethod("process");

        System.out.println("base declared annotated=" +
                baseMethod.isAnnotationPresent(Observed.class));
        System.out.println("child declared annotated=" +
                childMethod.isAnnotationPresent(Observed.class));
        System.out.println("inherited method owner=" +
                inheritedMethod.getDeclaringClass().getSimpleName());
        System.out.println("inherited method annotated=" +
                inheritedMethod.isAnnotationPresent(Observed.class));
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 OverrideAnnotationDemo.java
java OverrideAnnotationDemo
~~~

Exact stdout:

~~~text
base declared annotated=true
child declared annotated=false
inherited method owner=Base
inherited method annotated=true
~~~

**Implications for pointcuts:**

- If a pointcut relies on **annotations directly on the executing method**, the override **Child.process()** may not match when `Child` lacks the annotation.
- If a framework/tool actively walks up interfaces/superclasses to look up policy metadata, the outcome can differ. That is **tool-specific behavior**, not Java automatically attaching method annotations to overrides.
- **Inheriting** does not override; calling **getMethod("process")** finds the method declared in **Base**, and the annotation remains present on that very method.

When a policy relies on annotations, specify whether it applies **to the declaration**, **the interface contract**, **the implementation**, or **the entire override chain**. Avoid saying "annotation inheritance" without specifying the metadata lookup mechanism.

## 10. Selecting by Declaration Location, Execution Location, or Where the Caller Calls?

In expressive pointcut models like AspectJ, several lexical selectors are typically interpreted as follows:

- **within(TypePattern):** selects join points whose code lies **inside a matching type**.
- **withincode(MethodPattern):** selects join points inside the **body of the containing method/constructor**, according to specific semantics.
- **execution(MethodPattern):** selects join points where a matching method body executes.
- **call(MethodPattern):** selects join points at sites making a call matching the pattern.

Conceptual example:

~~~text
call(* *.process(..)) && within(example.client..*)
~~~

This kind of expression selects calls to `process` in the caller region belonging to **example.client** (under that language's wildcard rules). It **does not** imply that the body of **process()** must be declared inside `example.client`.

Conversely:

~~~text
execution(* example.impl..*.process(..))
~~~

aims to select method executions in the implementation region described by the signature. When `Child` merely inherits `Base`'s body, a lexical condition requiring the code body to reside in `Child` is not automatically true.

### 10.1. Be Careful Combining `call` and `within`

A method call into **Child.process()** can be issued from a method inside **BaseCaller**, **ChildCaller**, or anywhere else. The set of callers is completely independent of whether the target method is overridden.

When you need to intercept "all callers of an API within scope X," applying at the call site is usually clear. When you need to intercept "every execution of a business body regardless of caller," `execution` usually expresses the intent better if the mechanism supports it.

### 10.2. A Method Can Match a Type Pattern Yet Not Match `within`

For instance, the runtime receiver is `Child`, yet the running code is **Base.inherited()**. A **target(Child)** condition can be true at `inherited`'s execution in models supporting runtime targets; a **within(Child)** condition is not automatically true, because the method body resides in `Base`.

Combining too many AND conditions before understanding each individual one can accidentally make a pointcut empty. Testing each condition separately and composing gradually is easier to verify.

## 11. `final`, `private`, `static`, and `super` Cases

Inheritance and polymorphism in Java have limits where "overriding" does not apply to every method:

| Method / Call Kind | Java Semantics | Consequence for Pointcuts |
|---|---|---|
| **Overridable instance method** | Dynamic dispatch to the proper implementation by runtime type | Execution may be in subclass; call site may only know superclass/interface |
| **Final instance method** | Cannot be overridden by subclasses | Still has a method body to execute; bytecode weaving can observe if tool supports it, whereas subclassing proxies cannot override `final` methods |
| **Private method** | Not overridden as inherited virtual methods | Does not rely on dynamic overriding; interface proxies cannot intercept private methods on their own |
| **Static method** | Method hiding, no dynamic overriding | Select by static signature; do not assume a runtime target instance |
| **`super.method()` call** | Uses special super-invocation rules | Call join point may differ or not be supported like virtual calls; execution of parent body can still be observed |
| **Constructor** | Not inherited/overridden like instance methods | Requires separate constructor join points when intercepting initialization |

**`final` does not universally mean "no AOP can apply."** Application limits differ between generating a subclass proxy and bytecode weaving capable of intercepting at execution. Likewise, private methods do not appear on proxy interfaces, yet a capable bytecode weaver can support execution join points there.

Statements like "AOP skips all `final` methods" or "pointcuts always catch `private` methods" are overgeneralizations. State the **mechanism** and **join point kind** explicitly.

## 12. Java Generics, Bridge Methods, and Surprising Signatures

Generics in Java are compiled primarily via **type erasure**. When overriding methods with generic types or covariant returns, the compiler may generate a **synthetic bridge method** to preserve dispatch and bytecode signature compatibility.

Conceptual example:

~~~java
interface Reader<T> {
    T read();
}

final class StringReader implements Reader<String> {
    @Override
    public String read() {
        return "value";
    }
}
~~~

This is an illustrative snippet without `main`. In bytecode, the compiler may add a bridge to satisfy the erased contract. A low-level bytecode-observing tool can see an extra synthetic method, while a higher-level AOP tool may interpret the bridge and original method under its own rules.

Three checks follow from this:

1. Does the pointcut select by **Java source** signature, post-erasure signature, or tool-provided join point metadata?
2. Is advice applied once per business call, or can it appear on multiple method/bridge layers when permitted by the tool?
3. After changing a generic type or covariant return type, does the selected join point set change?

Do not assume every method shown in an IDE corresponds one-to-one with a single physical method in bytecode and a single advice event across every engine.

## 13. Runtime Proxies with Polymorphism: Boundaries of the Path

A proxy acts as an intermediary receiving calls, optionally running advice, and then delegating to the target. That is **one form of interception**; it is not all of AOP and does not share the same capabilities as every kind of weaving.

In the Java 17 example in Section 7, a proxy was created for **Action**:

~~~text
Caller
  │
  ▼
Action proxy
  │
  ├─ interceptor receives outer()
  │
  ▼
Child object (target)
  │
  ▼
Base.outer()            ← inherited body
  │
  └─ internal call inner()
         │
         ▼
      Child.inner()     ← dynamic dispatch
      (does not pass back through Action proxy)
~~~

This illustrates two independent rules:

- **Java polymorphism still works** inside the target: `Child.inner` is selected.
- **Proxy interception triggers only on calls through the proxy**: the internal `inner()` call does not re-enter the handler in the example.

If a bytecode weaver inserts advice directly at **Child.inner() execution**, the internal `inner` call can still be observed, because the path does not necessarily depend on the proxy. Still, you must confirm the method is actually woven and the pointcut matches.

### 13.1. Interface Methods and Implementation Methods Look Different

In a JDK dynamic proxy, the `Method` passed to the handler can represent the method on the interface implemented by the proxy; the target instance can still be a concrete subclass. Therefore, reflection info in the proxy handler does not by itself indicate bytecode execution sits in the class declaring the interface method.

A policy selecting methods by interface annotation and a policy selecting annotations on the implementation can yield different results if the tool does not automatically merge metadata. Inspect the `Method` object, interface declarations, overrides, and the actual interceptor's lookup rules.

### 13.2. A Call Path Bypassing the Proxy Produces No Interceptor Event

If code holds both a **proxy** reference and a **target** reference, callers invoking the target directly bypass the handler. That does not alter dynamic dispatch: subclass overrides still run normally.

When coverage must be guaranteed, determine **which reference callers are allowed to hold**, whether any direct access path exists, and whether the pointcut is enforced by proxy or weaving. Merely defining an interface or an aspect does not guarantee all paths flow through the interceptor.

## 14. Effects of Adding a Subclass to the System

Suppose initially there is only **BaseService.process()** and a pointcut observes `Base`'s body. Later, **VipService extends BaseService** overrides `process`, adding custom checks.

What can happen:

1. **Callers still compile as before:** they call via `BaseService`.
2. **Runtime dispatch changes:** `VipService` objects cause **VipService.process()** body to run.
3. **Execution join points need review:** a rule matching only `Base`'s exact body may fail to observe the new behavior.
4. **Call join points at some callers remain unchanged:** if a rule selects call sites by `Base` type, already-woven callers may still match; new callers/call patterns need verification.
5. **Annotations may differ:** the `VipService` override does not implicitly receive method annotations from `Base`.
6. **Precedence between advices may shift:** a general policy and a specific policy matching together may stack.

Thus, adding a subclass is **a change that can affect AOP scope**, even when the public API has not changed. This is why **coverage tests** should be tied to key subclasses rather than testing only `Base` code.

## 15. Designing Pointcuts Resilient to Inheritance and Overriding

Before choosing a pointcut expression, state the concern in one precise sentence:

- "Every **execution** of payment behavior, regardless of implementation."
- "Every call to the payment API **from a group of callers**."
- "Monitor only methods declared directly inside **PremiumPayment**."
- "Monitor only when the **runtime receiver** belongs to a specific subtype."
- "Monitor only when the **method declaration** carries a designated annotation."

These statements are **not equivalent**, even though all might be summarized casually as "monitor Payment."

### 15.1. Choosing Classification Axes

Conditions can be organized across these axes:

| Axis | Example | Verification Question |
|---|---|---|
| **Join point kind** | call, execution | Intercept at the call site or at execution? |
| **Type contract** | interface, base type, subtree | Will newly added classes be covered as intended? |
| **Name/signature** | `process`, `pay`, parameters | Do overloads or bridges cause duplicates or misses? |
| **Runtime type** | target is `VipService` | For objects inheriting methods, does the condition still hold? |
| **Lexical location** | caller in package A | Would a new class in another package be missed? |
| **Annotation/metadata** | `@Observed` | Does the override have a direct annotation; where does the engine search annotations? |
| **Actual interception path** | proxy, weaving | Are there bypassed call paths or unwoven classes? |

### 15.2. Prefer Stable Contracts When the Concern Is General

If a policy applies to every implementation of an interface, express the **type-family intent** clearly through API design, type patterns/contracts, or tool metadata. If a policy applies only to a special subclass, the expression should name that subclass explicitly and why it was chosen.

Overly broad package name patterns can catch unintended code. Patterns overly specific to one implementation can miss new subtypes. There is no single "best" pointcut for every case; clarity of the **business/technical policy** dictates the kind of pointcut.

### 15.3. Negative Conditions Can Be Trickier Than Positive Conditions

Conceptual example:

~~~text
all payment executions
AND NOT methods declared in Base
~~~

If a subclass inherits a `Base` method, the "declared in Base" condition can still apply even when the runtime receiver is the subclass. If the real intent is "any instance of the subclass, including inherited methods," negating by declaring type can be wrong.

When excluding classes or methods, test these cases: `Base` directly, overriding subclass, inheriting subclass, interface implementation, and calls via proxy.

## 16. Weaving Scope Is Independent of Pointcut Conditions

A well-formed pointcut can still fail to fire if the relevant code **is outside the scope processed by the AOP tool**.

With compile-time or load-time weaving, verify:

- Are classes in `Base` and `Child` included in weaving scope?
- Is an implementation loaded by another class loader instrumented?
- Does the aspect select **execution** where the method code actually runs, or are only call sites woven?
- Are there compiler-generated methods (bridge/synthetic) that the policy has not accounted for?

With runtime proxies, verify:

- On which interface/class is the proxy created?
- Does the caller receive the proxy or the raw target?
- Are **self-invocation** calls or calls to methods not exposed on the proxy intercepted?
- Does the tool have limitations for `final`/`private`/`static` methods?

**There is no "guaranteed application" merely because a subclass extends the right superclass.** Guarantees only hold when you know the join point is supported, the pattern matches, the weaving mechanism controls the right code/call paths, and tests prove the behavior.

## 17. Distinguishing Multiple Advice Executions from Multiple Business Executions

One instance call can produce multiple nested join points:

~~~text
Caller calls Child.process()
    ├─ method-call join point
    ├─ method-execution Child.process()
    │     └─ Child.process() calls super.process()
    │             └─ execution Base.process()
    └─ caller receives result
~~~

In a weaver supporting both call and execution, if a pointcut selects broadly across multiple point kinds, **one business invocation** can trigger advice at multiple stages.

If a metric goal is "one payment transaction," counting the call to `Child`, execution of `Child`, execution of `Base`, and helper calls will inflate the count above one. Advice firing multiple times is not necessarily a weaver bug; the rule may have matched multiple distinct join points as designed.

### 17.1. Controlling Overlap Between Aspects

Suppose there is a general policy for `Base` and a specific policy for `Child`. When `Child` is created and overrides `process`:

- The general rule may match by subtype scope, interface metadata, or runtime target.
- The specific rule may match `Child` explicitly.
- Both advices may run on the same join point, producing duplicate logs or ordering interactions.

Clarify which policy owns responsibility: general policy, additive specific policy, or overriding specific policy. Declare precedence if the tool supports it, and use invocation-count tests to catch unexpected duplication.

### 17.2. Around Advice Can Alter Dispatch by Changing the Target Call

An **around advice** can orchestrate running the original behavior, even swapping targets or returning a different result if the mechanism permits. Do not assume every around advice always calls the exact implementation Java would dispatch without aspects.

When advice changes execution paths, review preservation of results, exceptions, invariants, and re-invoking override/`super`. Retrying without idempotency or issuing an extra `super` call can cause repeated side effects.

## 18. Testing the Matched Point Set and Execution Order

The most important rule is **testing the actual properties of the pointcut**, not just testing advice logic via manual calls.

Build a fixture with at least:

~~~text
Interface Contract
       ▲
       │
Base implements Contract
       ▲
       ├── InheritingChild      (no override)
       ├── OverridingChild      (override)
       └── SpecializedChild     (override + overload)
~~~

With the same caller, test each runtime target in turn. Then change callers to test call sites: via interface, via base reference, via child reference, and via proxy if the application uses proxies.

### 18.1. Recommended Test Matrix

| Scenario | Question to Confirm |
|---|---|
| `Base` called directly | Does advice match `Base`'s body/method as intended? |
| `Child` inheriting without override | Does the pointcut check `Base`'s declaring type or `Child`'s runtime type? |
| `Child` override | Does execution advice follow the new body? |
| Caller via interface | Which call signature and implementation are selected? |
| Caller via `Base` reference | Is runtime dispatch to `Child` properly observed by AOP? |
| Caller via `Child` reference | Does the compile-time overload set change? |
| `static`/`final`/`private` methods | Does the AOP mechanism support the kind of point you want to intercept? |
| `Child` calling `super.method` | Does advice fire on superclass execution? |
| Method annotation only on `Base` | Does the engine treat the override as annotated? |
| `Child` calling another method on itself | Is there self-invocation bypassing a proxy? |
| Two pointcuts matching together | Do advices run redundantly or with wrong precedence? |
| Compiler generates a bridge | Does the advice invocation count stay as expected? |

### 18.2. Verifying Counts and Ordering

When testing, log at least:

- Join point kind: **call** or **execution**.
- Method signature reported by the AOP model.
- Declaring type, plus runtime target type if available.
- Call site or enclosing method if provided by the tool.
- An invocation id to distinguish nested invocations.
- Order of **before**, **around/proceed**, **after returning/throwing**.

Do not print only the method name: with overriding and overloading, multiple methods can share the same name yet have different signatures or declaring types.

### 18.3. Testing Non-Matching Cases as Well

If a pointcut is only allowed to observe `Child`, prove that plain `Base` does not trigger advice. If it is only allowed to observe calls from an external API package, prove internal calls do not slip into the set.

"Must not run" tests typically catch overly broad pointcuts; "must run" tests catch pointcuts missing subtypes or skipping overrides.

## 19. Common Mistakes

**Mistake 1 — "A variable of type `Base` always runs `Base.method`."** For overridable virtual/interface methods, Java dispatches by runtime receiver, so `Child`'s body can run.

**Mistake 2 — "On a `Child` object, every method execution is declared in `Child`."** Inherited methods without overrides can execute bodies declared in `Base`.

**Mistake 3 — "Overloading is overriding."** The compiler resolves overloads by types and available methods at compile time; overriding is runtime body selection.

**Mistake 4 — "`call` and `execution` capture the exact same set of join points."** `call` sits at the call site, `execution` at the execution site; polymorphism makes the two sides associate with different declaring types.

**Mistake 5 — "A pointcut checking target `Child` is equivalent to `within(Child)`."** One condition relies on the runtime receiver, the other on lexical location in code. Inherited methods reveal this difference.

**Mistake 6 — "Method annotations always propagate to overrides."** Java does not automatically inherit method annotations upon overriding; tools may inspect superclasses under their own rules, which must be verified.

**Mistake 7 — "`final`/`private` methods cannot be intercepted by any AOP."** Capability depends on mechanism. Standard proxies have different limits from bytecode weavers that support those join points.

**Mistake 8 — "Pointcut `Base+` means every `Base`/`Child` object is guaranteed to be observed."** Patterns still depend on join points, weaving scope, and call paths.

**Mistake 9 — "Once a call passes through a proxy, every internal call inside the target also goes through the proxy."** In the JDK dynamic proxy example, internal calls still follow Java dispatch properly but do not re-trigger the handler.

**Mistake 10 — "Duplicate logs mean the runtime called business logic twice."** One invocation can produce multiple join points and multiple advices; separate observation events from actual business-body execution count.

**Mistake 11 — "Inheritance refactoring does not affect AOP because method names didn't change."** Adding an override can change declaring/execution methods, annotation lookup, target types, and matching advice counts.

## 20. How to Make Decisions for a Polymorphic Pointcut

Answer in sequence:

1. **Policy by call site or by executing body?** This decides between `call`/`execution` or available interception paths.
2. **Policy belongs to an interface contract, superclass, or a single implementation?** This determines the type family and metadata scope.
3. **Policy depends on static type or runtime type?** Do not mix both ideas into one ambiguous condition.
4. **Can methods be inherited without override, overridden, overloaded, or generate bridges?** Each case affects the signature set and execution points.
5. **Must one business invocation emit exactly one event?** Check overlapping `call`/`execution`, `super` invocations, nested methods, and other aspects.
6. **Does the AOP mechanism actually intercept that join point?** Evaluate bytecode weaving/proxies, class loaders, instrumentation scope, and call paths.
7. **Have both matching and non-matching cases been tested?** Use fixtures containing `Base`, overriding `Child`, inheriting `Child`, and interface callers.

## 21. Self-Check

**Question 1.** **Base ref = new Child()** and `Child` overrides **process()**. Why might an execution pointcut selecting specifically `Base.process`'s body fail to observe this call?

**Answer:** Java dispatches to `Child.process`'s body; selecting specifically `Base`'s body differs from selecting every call through a `Base`-typed reference.

**Question 2.** **Child extends Base** without overriding **inherited()**. Are a condition on runtime target `Child` and a condition on declaring type `Child` the same?

**Answer:** No. The object has runtime type `Child`, yet the body is declared in `Base`.

**Question 3.** Given **Base value = new Child()**, `Base` has **select(Object)** and `Child` adds **select(String)**. Why does **value.select("x")** not necessarily call the `String` overload?

**Answer:** The compiler resolves overloads via static type `Base`; an overload declared only on `Child` is not in the candidate set visible through `Base`.

**Question 4.** A `Child` overrides a method having **@Observed** on `Base` without copying the annotation. Using Java reflection to check the annotation directly on `Child`'s method—will you reliably see `@Observed`?

**Answer:** No; method annotations are not implicitly inherited across overriding. An engine may have custom lookup logic, which must be verified.

**Question 5.** A proxy intercepts **outer()**, while `target.outer` directly calls **inner()**. Java still picks `Child.inner`, but does the handler intercept `inner` as well?

**Answer:** Not in the example's dynamic proxy model; `inner` is called inside the target and bypasses the proxy. A tool directly weaving `inner`'s execution can behave differently.

**Question 6.** A test only confirms business output is correct after adding a subclass. Is that enough to prove the pointcut covers the subclass?

**Answer:** Not yet. You must verify advice runs at the intended join points, runs the right number of times, on the right implementations, including non-matching and nested-call cases.

**Question 7.** Two advices both log when a caller invokes `Child.process`. Can you conclude business logic ran twice?

**Answer:** No. Perhaps two advices matched one join point, or one advice selected `call` and another selected `execution`. Log the join point kind and count business-body executions separately.

## 22. Mental Model

~~~text
              CALL IN SOURCE CODE
              reference type / call site
                         │
                         ▼
                Compile-time resolution
                (signature, overload, callability)
                         │
                         ▼
                CALL JOIN POINT (if supported)
                         │
                         ▼
               RUNTIME RECEIVER OBJECT
               Base? Child? Another subclass?
                         │
                         ▼
                 Dynamic method lookup
                         │
             ┌───────────┴───────────┐
             ▼                       ▼
       Body in Base             Override in Child
       (inherited)              (overridden)
             │                       │
             └───────────┬───────────┘
                         ▼
              EXECUTION JOIN POINT
              of the body actually running
                         │
                         ▼
                  Advice if matched
                         │
                         ▼
                       Return
~~~

**Two conclusions to hold simultaneously:** Java decides which method executes by static resolution and dynamic dispatch rules; AOP decides whether to attach advice by **join point kind, signature, runtime context, and weaving/interception mechanism**. Inheritance, overriding, and polymorphism are not rare edge cases—they are everyday conditions when writing pointcuts for object-oriented applications.

## References

- [Java Language Specification, Java SE 17, §15.12 — Method Invocation Expressions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.12): method invocation resolution, overload selection, and dynamic method lookup.
- [Java Language Specification, Java SE 17, §8.4.8 — Inheritance, Overriding, and Hiding](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.4.8): method declaration relationships, overriding, and method hiding.
- [AspectJ Programming Guide — Language Semantics / Join Points](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html): AOP model examples distinguishing `call`/`execution`, static/declaring signatures, and `this`/`target`. AspectJ syntax is used solely as an example of one concrete AOP language.
