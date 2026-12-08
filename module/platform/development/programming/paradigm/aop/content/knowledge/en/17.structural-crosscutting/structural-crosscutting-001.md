# Distinguishing Behavioral Crosscutting from Structural Crosscutting

## 1. The problem: an aspect can affect **how code runs** or **the shape of a type**

**Aspect-Oriented Programming (AOP)** organizes cross-cutting concerns separately from the main business code. When learning AOP, many people only picture an aspect that logs before and after a method. That is **behavioral crosscutting**: adding work that happens **during execution**. However, some AOP models also allow **structural crosscutting**: expressing or adding type relationships, interfaces, members, declarative constraints, or metadata of a program.

The two concepts differ in **what is changed**:

- **Behavioral crosscutting:** intervenes *when a join point occurs* — executing before/after/around, observing exceptions, deciding whether to proceed, transforming results, or enforcing policies on a call.
- **Structural crosscutting:** intervenes in *what a type/module exposes* — for example, a type gains an interface, a member contract is introduced, or a declarative relationship is applied to multiple classes without manually editing each class.

Conceptual example:

~~~text
                      AOP crosscutting
                       /             \
                      /               \
          BEHAVIORAL                     STRUCTURAL
         "When run() runs?"             "What can this type have?"
           |                                  |
   before / after / around           interface / method / field
   logging, timing, policy           type relationship / declaration
           |                                  |
   Alters execution flow             Alters structure or contract
   of selected join points           that the tool allows adding
~~~

**There is no guarantee that every AOP engine supports both forms.** An implementation that uses only dynamic proxies can intercept calls going through the proxy and create a wrapper implementing additional interfaces, but **does not alter the structure of the original target class**. Conversely, a weaving system that supports *inter-type declarations* can add member behaviors or type relationships at the woven-class level; the details depend on weaving time, tool capabilities, and JVM constraints.

This lesson covers **general Aspect/AOP**: how to distinguish them, use cases, technology limitations, a Java 17 example, testing, compatibility risks, and maintainable design.

## 2. Foundation: join point, pointcut, and advice are on the behavioral side

A **join point** is a program point/event supported by the AOP model, such as method call or method execution. A **pointcut** is a rule for selecting join points. **Advice** is the behavior executed at those selected points.

Example of behavioral intent:

~~~text
When execution of AccountService.transfer(...) occurs:
  BEFORE: start trace
  AROUND: measure duration, invoke original operation
  AFTER RETURNING: record success outcome
  AFTER THROWING: record appropriate error information
  FINALLY: release context
~~~

These behaviors can alter **runtime semantics**: how many times the target executes, the order of side effects, results, and exceptions. A caching around advice might not invoke the target; a retry around advice might invoke the target multiple times. Therefore, "behavioral crosscutting" is not merely "adding logging" — it can control the entire **execution flow**.

However, even if an advice transforms the result `"ok"` into `"[ok]"`, that change **does not prove the target's class gained a new public method or interface**. It is still an intervention in the behavior of the invocation.

### 2.1. Why is the concept of "join point" insufficient to describe structure?

A method might **never be called** during a run while the class still has a declared interface or field. Structural properties are examined at the level of type definition, compilation, class loading, or reflection. They do not exist solely during the span of an active invocation.

Therefore, do not describe an introduction as "a before advice that runs when an object is created," unless a specific mechanism has such a lifecycle. **Extending a type contract** and **running code when a constructor executes** are two different issues.

## 3. Direct comparison of the two forms of crosscutting

| Criterion | Behavioral crosscutting | Structural crosscutting |
| --- | --- | --- |
| Central question | When a join point occurs, what do we do? | What members or relationships does a type/module have? |
| Subject of change | Execution, call, event, outcome | Type shape, interface membership, declarations |
| Typical concepts | Pointcut, before/after/around advice | Introduction, inter-type declaration, type relationship |
| When it takes effect | When the call/event is intercepted | Tool-dependent: build/weave/load/proxy creation |
| Does the target need to execute to observe it? | Usually requires a join point to actually occur | Not necessarily: reflection/type checking can see it once the class/proxy exists |
| Example | Measure duration for every `pay()` | Make a group of types satisfy the `Auditable` interface |
| Adds a method to the original class? | Not the defining goal | Possible if the engine truly supports structural weaving |
| Can it change return values? | Yes, especially around advice if the API allows | An introduced method also has its own body, but the main point is adding a contract |
| Does the compiler see the new API? | Usually there is no new API to see | Depends on weaving time, compiler/plugin, and static reference type |
| Does reflection on the original target change? | Usually not from a plain interceptor | Depends on structural weaving; a proxy wrapper does not change the original target |
| Main risks | Advice ordering, side effects, exceptions, performance | Collisions, binary compatibility, type identity, initialization, tooling |

**A solution can combine both.** For example, an introduction adds the `Auditable` type with the `auditId()` method, and then a behavioral advice records an audit entry whenever the `save()` method is called. The introduction defines **a new capability of the type**; the advice defines **when that capability is used**.

## 4. Behavioral crosscutting: strengths and scope

Concerns typically suited for behavioral advice:

- Logging, latency measurement, tracing, per-invocation auditing.
- Permission or quota checks at method boundaries.
- Controlled retry or fallback for idempotent operations.
- Caching when results depend on input and policy.
- Input validation, normalizing results according to a contract.
- Observing exceptions or closing scopes.
- Opening or closing resources per invocation, when ownership is clear.

General pseudo-API example:

~~~java
// Pseudocode: Proceed and Metrics are provided by the system.
Object around(Proceed next, Metrics metrics) throws Throwable {
    long started = System.nanoTime();
    try {
        return next.proceed();
    } finally {
        metrics.observe(System.nanoTime() - started);
    }
}
~~~

This is an **non-standalone illustration**, not a universal API across all engines. It shows that "behavioral crosscutting" revolves around a `proceed()` call at a join point.

### 4.1. Behavioral does not mean stateless

A behavioral aspect can use fields, counters, context objects, and even external resources. It can **modify runtime state** or business side effects. What distinguishes it from structural crosscutting is not "whether it has state," but **whether it adds members/contracts to a type or merely handles invocations under an existing contract**.

An internal field on a handler used to count invocations **does not automatically become a new field of the target class**. If reflection on the original target still does not show that field, do not call it a "structural introduction into the target."

### 4.2. Behavior can still break the contract

Advice can throw an exception after the target has already committed, retry can cause duplicate side effects, or advice can alter the result. You need to test:

- The value seen by the caller.
- The original exception and causal chain.
- The number of times the target executes.
- The order and count of side effects.
- Join points that were not selected.
- Concurrent requests/async completion.

**Do not assume program correctness is invariant just because "only advice was added."**

## 5. Structural crosscutting: introduction and inter-type declaration

In AOP models that support **structural crosscutting**, an aspect can declare that existing types gain additional capabilities or declarations at the structural level.

Features commonly called **introductions** or **inter-type declarations**:

1. **Introducing an interface/type relationship:** a set of classes is declared to satisfy a new contract.
2. **Introducing a method:** adding a member method with a defined signature/implementation.
3. **Introducing a field/property:** adding state with appropriate lifecycle and visibility.
4. **Introducing a constructor or other member:** depending on the exact capabilities of the tool and language.
5. **Changing a parent type or declarative relationship:** may be supported by tools, but is usually subject to strict type hierarchy limits.
6. **Applying declarative/checking rules:** e.g., error/warning rules for invalid design relationships; this is a declarative feature that can accompany an AOP model.

**This is a list of model-level capabilities, not a claim that every tool can add every kind of member.** In Java, type hierarchy, final classes, interface compatibility, access rules, visibility, classloaders, and the verifier all affect feasibility.

### 5.1. Conceptual example of an introduction

A codebase has several domain objects:

~~~text
Order
Invoice
Shipment
~~~

The application wants them to provide the same contract:

~~~java
interface Trackable {
    String trackingId();
}
~~~

This is just a **Java declaration** to illustrate the contract.

A structural weaving tool might allow expressing at the aspect level:

~~~text
INTRODUCE: Order, Invoice, Shipment IMPLEMENT Trackable
INTRODUCE METHOD trackingId(): return a type-specific identifier
~~~

The two lines above are **AOP pseudocode**, not valid Java syntax or guaranteed syntax of any specific engine. If the tool supports it and weaves properly, the woven types can satisfy the new contract.

**A behavioral advice measuring `trackingId()` when it is called is a different matter.** It does not by itself give the three classes an extra method.

### 5.2. An introduction can have a body and still be structural

When an introduction adds a `trackingId()` method with an implementation, that method naturally has behavior when called. However, the feature of **introducing a method into a type's contract** is classified as structural crosscutting, whereas running advice before/after the execution of that method belongs to behavioral crosscutting.

The two axes can intersect without being identical.

## 6. A simple contrasting example

Suppose before intervention:

~~~java
interface Operation {
    String process(String input);
}
~~~

There are two requirements:

**Requirement A — behavioral:** every `process()` invocation through an interception path must log `before` and `after`, while the caller still uses `Operation`.

**Requirement B — structural:** an observed object needs an additional `Tagged` contract with a `tag()` method.

~~~java
interface Tagged {
    String tag();
}
~~~

Possible outcomes:

~~~text
BEHAVIORAL WRAPPER:
  Operation proxy -> intercept process(input)
  -> CoreOperation still only implements Operation

STRUCTURAL-LIKE WRAPPER INTRODUCTION:
  Proxy object implements Operation + Tagged
  -> caller can cast proxy to Tagged
  -> original CoreOperation STILL does NOT implement Tagged

TRUE TARGET-CLASS INTRODUCTION (only if the engine supports it):
  Woven CoreOperation implements Operation + Tagged
  -> woven class structure can change
  -> requires weaving conditions, type-checking, and binary compatibility
~~~

**Critical pitfall:** a proxy implementing an additional interface **does not prove the target class gained that interface**. It changes the **type of the wrapper**, not the type of the object being wrapped.

## 7. Runnable Java 17: comparing behavioral advice and an interface on a wrapper

The following program uses **JDK dynamic proxy**. Its purpose is to verify:

- An `Operation` proxy logs before/after `process` but **does not add the `Tagged` contract**.
- Another proxy implements **two interfaces `Operation` and `Tagged`**, allowing `tag()` to be called on the proxy.
- The original `CoreOperation` type still **does not implement `Tagged`** before and after creating both proxies.
- Two calls to `process` reach the same core and increment `calls` exactly twice.
- Reflection/runtime type checks distinguish members on the wrapper from members on the target.

**Limitation:** the example does not use a structural weaver and does not introduce methods into `CoreOperation`'s bytecode. This is a simulation via **adapter/proxy**, sufficient to learn the difference between **behavior at the invocation boundary** and **a new interface contract exposed by another object**. A real inter-type declaration engine has its own semantics that must be verified via integration tests on the woven class.

Create the file `AspectStructureDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public final class AspectStructureDemo {
    interface Operation { String process(String input); }
    interface Tagged { String tag(); }

    static final class CoreOperation implements Operation {
        int calls;
        public String process(String input) {
            calls++;
            System.out.println("CORE process " + input);
            return "ok:" + input;
        }
    }

    static Object invoke(Object target, Method method, Object[] args) throws Throwable {
        try { return method.invoke(target, args); }
        catch (InvocationTargetException error) { throw error.getCause(); }
    }

    static Operation addBehavior(Operation target) {
        return (Operation) Proxy.newProxyInstance(
                Operation.class.getClassLoader(), new Class<?>[]{Operation.class},
                (proxy, method, args) -> {
                    if (method.getDeclaringClass() == Object.class)
                        return invoke(target, method, args);
                    System.out.println("BEHAVIOR before " + args[0]);
                    Object value = invoke(target, method, args);
                    System.out.println("BEHAVIOR after " + value);
                    return value;
                });
    }

    static Object addProxyInterface(Operation target, String assignedTag) {
        return Proxy.newProxyInstance(
                Operation.class.getClassLoader(),
                new Class<?>[]{Operation.class, Tagged.class},
                (proxy, method, args) -> {
                    if (method.getDeclaringClass() == Tagged.class)
                        return assignedTag;
                    if (method.getDeclaringClass() == Object.class)
                        return invoke(target, method, args);
                    System.out.println("INTRO_PROXY before " + args[0]);
                    Object value = invoke(target, method, args);
                    System.out.println("INTRO_PROXY after " + value);
                    return value;
                });
    }

    static void check(boolean condition) {
        if (!condition) throw new AssertionError("assertion failed");
    }

    public static void main(String[] args) {
        CoreOperation core = new CoreOperation();
        Operation behavior = addBehavior(core);
        check(core instanceof Operation);
        check(!Tagged.class.isInstance(core));
        check(!(behavior instanceof Tagged));
        System.out.println("CORE Operation=true Tagged=false");
        System.out.println("BEHAVIOR proxy Tagged=false");
        System.out.println("RESULT behavior=" + behavior.process("A"));

        Object introduced = addProxyInterface(core, "region:eu");
        check(introduced instanceof Operation);
        check(introduced instanceof Tagged);
        check(!Tagged.class.isAssignableFrom(CoreOperation.class));
        System.out.println("INTRO_PROXY Tagged=true");
        System.out.println("INTRO tag=" + ((Tagged) introduced).tag());
        System.out.println("RESULT introduced="
                + ((Operation) introduced).process("B"));

        check(!Tagged.class.isInstance(core));
        check(core.calls == 2);
        System.out.println("CORE after Tagged=false");
        System.out.println("CORE calls=" + core.calls);
        System.out.println("ALL ASSERTIONS PASSED");
    }
}
~~~

Compile and run (JDK 17 or higher):

~~~bash
javac --release 17 -encoding UTF-8 AspectStructureDemo.java
java AspectStructureDemo
~~~

Output **verified by actual compilation/execution**:

~~~text
CORE Operation=true Tagged=false
BEHAVIOR proxy Tagged=false
BEHAVIOR before A
CORE process A
BEHAVIOR after ok:A
RESULT behavior=ok:A
INTRO_PROXY Tagged=true
INTRO tag=region:eu
INTRO_PROXY before B
CORE process B
INTRO_PROXY after ok:B
RESULT introduced=ok:B
CORE after Tagged=false
CORE calls=2
ALL ASSERTIONS PASSED
~~~

### 7.1. Why is `behavior instanceof Tagged` false?

`addBehavior()` creates a proxy with only `new Class<?>[]{Operation.class}`. The invocation handler knows how to add before/after for `process`, but no new interface is registered. The caller can use it as an `Operation`; it cannot use it as a `Tagged`.

**Before/after logic is behavioral crosscutting at the proxy boundary**, not a structural modification of the target.

### 7.2. Why is `introduced instanceof Tagged` true?

`addProxyInterface()` creates a proxy with **two interfaces**: `Operation` and `Tagged`. The JVM creates a proxy object implementing both, and the handler supplies the result when the `tag` method is called.

Therefore, the cast `(Tagged)introduced` is valid. This is a **contract extension of the proxy object**. However, the original `CoreOperation` never implements `Tagged`, so `Tagged.class.isAssignableFrom(CoreOperation.class)` remains false.

### 7.3. Why must proxy and target be checked separately?

Two objects can implement two different contracts:

~~~text
introduced: proxy class implements Operation, Tagged
core:       CoreOperation implements Operation only
~~~

A test that only checks `introduced instanceof Tagged` can create the **illusion that the original class was woven**. We must check `CoreOperation.class` separately to know precisely where the structural boundary lies.

### 7.4. Do two `process` calls change the class?

No. `CoreOperation.calls` equaling 2 only proves two target executions; the invocation handler logging before/after does not cause `CoreOperation` to gain a public method or interface. That is a **behavioral change on the proxy call path**.

### 7.5. Why use `Tagged.class.isInstance(core)` instead of `core instanceof Tagged`?

`CoreOperation` in the example is a **`final`** class known with certainty not to implement `Tagged`. With that concrete compile-time type `CoreOperation`, the expression `core instanceof Tagged` is rejected by the Java compiler because there is no possible type conversion. `Tagged.class.isInstance(core)` is a runtime reflective check returning false, convenient for demonstrating this condition while the program still compiles.

This point also shows that **type compatibility is a compile-time contract**, not merely a runtime log string.

### 7.6. Other technical limitations of JDK dynamic proxy

- It is created to implement **interfaces**, not to modify the `CoreOperation` classfile.
- Calls through the **raw target** bypass the proxy's behavior.
- It does not automatically intercept field access, private methods, constructors, or all self-invocation.
- A caller holding a variable of static type `Operation` cannot call `tag()` directly without casting to `Tagged` or using an API returning the right type.
- Proxy method dispatch, `Object` methods, checked exceptions, and method name collisions must be handled according to contract in a full implementation.
- The handler in the demo only serves `process`, `tag`, and forwarded `Object` methods; it is not a general interception framework.

## 8. How does a true class-level introduction differ from an adapter wrapper?

### 8.1. Adapter/composition (wrapper)

~~~text
Caller -> Wrapper implements NewInterface
             |
             +-> delegates to OriginalTarget
OriginalTarget class unchanged
~~~

The caller only sees the new contract **when holding the wrapper instance of the right type**. If a component holds the original target reference, it does not see the added interface. Two references can point to two different objects, affecting identity, `equals`, serialization, and lifecycle.

### 8.2. Structural weaving into a class

~~~text
Source definition: OriginalTarget
          |
          +-- Weaving / transformation (if engine supports it)
          |
Woven class: OriginalTarget + introduced relationship/member
          |
New instances / type reflection on woven artifact
~~~

If weaving adds an interface/member to the bytecode of the **class itself being loaded**, instances of the **woven class** can implement the new contract without needing a separate wrapper. However, that capability depends on the bytecode verifier, classloader, load order, and transformation timing.

Do not claim that every structural introduction appears as a normal public Java method under every form of inspection. Some models build a proxy contract, some modify the class, and some only add declarations in the compiler. You must specify **which technology** and **which observation point** you are talking about.

### 8.3. Behavior can be added via code weaving without being a structural introduction

A weaver can insert before/after instructions into the body of an existing method **without adding a new public interface**. This is still a change to the method's runtime behavior, even though the class bytes are physically modified.

Therefore:

> **"Modified bytecode" does not automatically mean "structural crosscutting."**

The criterion is **the observable contract/type shape and kind of transformation**, not merely whether bytes were patched.

## 9. Compile-time type checking and ability to call new members

If an introduction gives a class a new `tag()` method, can other source code call `obj.tag()`? The answer depends not only on the JVM runtime but also on **whether the compiler saw the added type at compile time**.

Three cases:

1. **Source compiled with structural information:** the compiler/extension can know about the introduction and allow compiling calls against the new contract.
2. **Source compiled before introduction:** a standard Java compiler only sees the type declaration before weaving and may reject `obj.tag()`.
3. **Proxy object with a new interface:** if an API returns `Tagged` or the caller casts at runtime to `Tagged`, source compiles against that interface's contract; the original `CoreOperation` still lacks the method.

A build workflow using weaving may require **appropriate compiler/IDE support**, generated sources/stubs, or dependency ordering. Do not write code and expect `javac` to magically understand a method scheduled to be added by a post-`javac` processing step.

### 9.1. An invalid compile-time example to recognize

~~~java
final class Core {}

// Cannot assume:
Core core = new Core();
// core.tag(); // javac does not know tag() if the class does not declare it.
~~~

This is an **illustrative snippet**, not a complete standalone demo. In ordinary Java code, `Core` has no `tag()` member. If an external transformation tool later adds the method, a caller compiled earlier still needs an **explicit compile-time contract** or must invoke via reflection/an appropriate dynamic interface.

### 9.2. Binary compatibility

Changing the type hierarchy or adding an interface can affect:

- Method resolution and overload selection.
- Serialization metadata and reflective frameworks.
- Casting, `instanceof`, generic bounds.
- Conflicting default methods from interfaces.
- Return type/throws contract of the introduced method.
- Libraries already compiled against the old class shape.
- Access control across packages/modules/classloaders.
- Incremental builds or cached woven artifacts.

An introduction cannot be treated as merely "adding a small method": it can become a **public API change** across many types.

## 10. Weaving timing and the state of a class being loaded

Structural transformation must fit the class lifecycle in the JVM:

~~~text
Source files / binaries
       |
       +-> Compile-time / post-compile weaving
       |
       +-> Load-time transformation (before class definition)
       |
       v
JVM defines class + verifier checks
       |
       v
Runtime type identity and instances
~~~

**Weaving before the JVM defines the class** generally has a broader structural transformation space than hot replacement of an already-defined class. In standard Java, **class redefinition/retransformation via the JVM Instrumentation API is restricted regarding schema changes**, and cannot by default freely add/remove fields/methods or change signatures or inheritance after a class is loaded. Extended tool capabilities or special JVM mechanisms, if any, must be examined separately rather than inferred from general AOP terminology.

### 10.1. Class loading and class initialization are different

- **Class definition/loading:** the JVM receives and defines the type.
- **Class initialization:** runs initialization logic per JVM rules at appropriate points of use.
- **Aspect instantiation:** creates the object holding advice/state if the model requires it.
- **Advice invocation:** executes behavior at a join point.

Structural crosscutting at load time **does not necessarily** invoke the aspect's constructor, nor does it mean advice has already been triggered. Do not conflate these four milestones.

### 10.2. Multiple classloaders

Class identity in the JVM is distinguished by binary name and defining classloader. A weaving tool that only applies within one loader can cause two versions "with the same name" to have different class shapes across loaders.

In plugin/module runtimes, verifying the right loader is essential. A `ClassCastException` between two types with the same name may stem from a classloader mismatch, not necessarily from a wrongly written introduction.

## 11. Structural introduction capabilities and Java limitations

An engine may support some changes but not all. Consider:

### 11.1. `final` class or `final` method

A `final` Java class cannot have a standard Java subclass. That affects subclass proxies and certain mixin mechanisms. However, do not automatically conclude that "a final class cannot be bytecode-transformed by any mechanism": actual feasibility depends on the kind of change, the verifier, and the tool.

A `final` method cannot be overridden under Java rules, but a weaver may insert instructions inside an existing method body if the engine and runtime allow it. **Overriding** differs from **bytecode weaving**.

### 11.2. Private members

A JDK interface proxy does not add private methods to the target. A structural weaver may have its own rules for introduced private members, but it must not be assumed that every new member has the same access as a public method. Module/access checks remain in effect.

### 11.3. Interface method conflicts

Suppose a class already has a `tag()` method with an incompatible signature/return type, or two interfaces provide conflicting default methods. An introduction cannot ignore Java language contracts and JVM verification. Precedence, conflict resolution, or rejecting the transformation must be defined.

### 11.4. Field names and state

Introducing a field into multiple objects raises questions:

- Is the field **per-instance** or static scoped?
- What are the default value, initialization, and visibility?
- How does initialization order relate to constructors and weaving?
- What about thread safety if advice accesses the new state from multiple threads?
- How do serialization/copy/deserialization handle the new field?
- Will reflection or an ORM understand that field?

A field on a **wrapper** is not a field on the **target**, even if both objects share a reference.

### 11.5. Visibility and module boundaries

With Java modules, package access, exported/open packages, reflection, and classloaders can restrict manipulation. Do not blindly "just add an interface" while ignoring access requirements and legal type relationships.

## 12. Distinguishing structural AOP from familiar OOP techniques

Not every action of "adding shared behavior" is structural AOP.

| Technique | How it works | Property to distinguish |
| --- | --- | --- |
| **Interface + `implements` in source** | Author edits the type directly | Structure changes, but does not necessarily use an aspect |
| **Inheritance** | Subclass inherits/overrides members | Changes class hierarchy via ordinary OOP |
| **Decorator / adapter** | Wrapper delegates to another object | Wrapper has a different contract from the target |
| **Dynamic proxy** | Proxy object implements interfaces and dispatches invocations | Intercepts calls through proxy; does not modify target class |
| **Mixin/trait composition** | Composes behaviors/contracts per language/tool | Can be static composition, not automatically AOP |
| **Bytecode advice weaving** | Adds behavior at certain join points | Might not add any new API |
| **Structural introduction/weaving** | Adds declarations/type relationships per engine capability | Changes type contract of the woven artifact |
| **Source generator** | Generates code/classes/interfaces before compile | Can create new structure without using AOP |
| **Reflection/dynamic dispatch** | Invokes existing members or dispatches at runtime | Does not create new members in the original class |

**Structural crosscutting is about modularizing structural changes by concern**, not merely generating code or creating an adapter.

### 12.1. When is an adapter sufficient instead of an introduction?

If only one subsystem needs `Tagged` on a service instance, a wrapper/adapter can be simpler, more explicit, and easier to test than altering the real class. If many types across the codebase need a shared contract at both compile time and via reflection, structural introduction can reduce duplication — **if the toolchain can reliably handle woven contracts**.

### 12.2. Do not confuse "mixin" with arbitrary subclassing

A mixin can be implemented via delegation, generated subclasses, or structural weaving. Each option has its own type identity and lifecycle. To explain accurately, state **which object** gains the interface and **which object** holds the state.

## 13. Combining behavioral and structural crosscutting properly

A coordinated scenario:

~~~text
STRUCTURAL CONCERN:
  Group of domain objects satisfy Auditable
  Provides contract auditId(): String

BEHAVIORAL CONCERN:
  Each time operation save() succeeds
  record an event using the object's auditId()
~~~

Advantages:

- The `Auditable` contract states **what capability a type can provide**.
- The advice states **when auditing must occur**.
- No need to stuff audit logic into every business method.

Yet you still need to check:

1. Has `Auditable` been introduced onto the **right types**?
2. Does the advice intercept the right `save` join point?
3. If an object lacks the contract at runtime, will the advice's cast fail?
4. When `save()` fails after a partial commit, what status must the event carry?
5. If a cache/short-circuit skips the target, should auditing track the request or target execution?
6. If two aspects introduce the same method name, how are precedence/collisions handled?
7. Is the introduced member's state thread-safe with a proper lifecycle?

**Do not use "Auditable was added" as proof that every save operation is audited.** The contract and runtime interception are two independent tests.

## 14. Pointcut matching is not a structural declaration

A pointcut based on method signature, annotation, or enclosing type can identify many join points, but **selecting join points does not add members to a class**.

Conceptual example:

~~~text
SELECT Q = execution of all service methods matching a signature
RUN advice before Q
~~~

This is behavioral selection. Even if Q matches thousands of methods and modularizes a concern well, type shapes have not been altered by rule Q itself.

Conversely:

~~~text
DECLARE all matching classes implement Trackable
INTRODUCE trackingId() implementation
~~~

This is structural intent. It does not require a method execution to have occurred in order to describe the contract.

### 14.1. "Structural pointcut" is a phrase prone to confusion

A pointcut can match based on **static structure** (method/annotation/type), yet its effect is still **behavioral advice**. "Static matching criterion" does not equal "structural crosscutting."

Ask clearly:

> Is the rule **selecting execution points to run advice**, or **changing declarations/type relationships**?

This is the most useful distinction.

## 15. Does structural crosscutting affect runtime behavior?

Yes. An introduced interface can:

- Change `instanceof` conditions and dispatch paths.
- Cause reflection to see a new method/member.
- Open a different overload/adapter path.
- Create new state requiring initialization and concurrency protection.
- Be detected by another library and trigger a new workflow.

Therefore, "structural" does not mean "has no effect on behavior." It means **the intended point of impact is the contract/type shape**, after which runtime behavior may change as a consequence.

Conversely, behavioral advice can be woven by inserting instructions into bytecode — the physical bytes of the class change — without necessarily adding a public API. **Classify by semantics, not by tool operations on class-file bytes.**

## 16. Interface introduction: design the API carefully

If adding an interface to many types, avoid making the contract too large. For instance, an `Auditable` with 15 methods spanning security, logging, lifecycle, and database concerns forces many objects to satisfy heterogeneous responsibilities.

Good guidelines:

- Only introduce a contract with a **clear domain meaning**.
- Prefer small interfaces that do not force targets to expose internals.
- Do not introduce mutators if the concern only needs read-only identity.
- Define type-safe return values and failure semantics.
- Determine whether there is per-instance state and who owns it.
- Avoid member names prone to collision with existing target members.
- Preserve the interface contract across all selected types.
- Do not expose sensitive data through new methods or reflective access.
- Document type visibility: visible from compiler, reflection, wrapper, or woven class?

If the introduction has long-term public significance, it needs a versioning and compatibility strategy like a normal API.

## 17. Risks when applying a structural aspect broadly

An advice matching many methods can create runtime overhead; a structural introduction matching many classes can affect **compile/runtime compatibility broadly**, even for types that do not directly call the new method.

Some consequences:

- **Name collision:** multiple types have a method with the same signature but different semantics.
- **Conflicting implementations:** two introductions supply the same method.
- **Type ambiguity:** a different overload is chosen after recompilation.
- **Serialization change:** the object graph changes when state is added.
- **Reflective behavior:** tools discovering methods/annotations may pick up extra members.
- **ORM mapping:** an ORM may read a new field/property by convention, causing unintended mapping.
- **Classloader identity:** woven and raw versions share the same name but come from different loaders.
- **Incremental build drift:** one module sees the intro while another uses a raw dependency.
- **Security surface:** a new interface opens capabilities on an object that previously exposed a narrow API.
- **Rollback difficulty:** reverting to old code may not handle persisted data/schema created by the new contract.

**Do not use structural introduction merely to avoid editing a one-line interface declaration**, if the tooling and compatibility costs outweigh the modularization benefit.

## 18. Runtime reflection: observe the right object

To verify a new contract exists, distinguish:

1. **Original target's type** (`CoreOperation.class`).
2. **Proxy/wrapper's class** (`proxy.getClass()`).
3. **Woven class's type** after transformation.
4. **Static type** against which caller code was compiled.

Check results can differ.

Reading table for the Java example:

| Object/type | `Operation`? | `Tagged`? | Meaning |
| --- | --- | --- | --- |
| Raw `CoreOperation` | Yes | No | Original source class |
| `behavior` proxy | Yes | No | Behavioral invocation interceptor |
| `introduced` proxy | Yes | Yes | Wrapper implementing an extra interface |
| `CoreOperation.class` after proxy creation | Yes | No | Creating a wrapper does not modify the target class |

An `instanceof` check on a proxy is not enough to conclude the original class was transformed. A `getDeclaredMethods()` check on the original class is also not enough to say the wrapper lacks a capability, because they are **two different objects/types**.

### 18.1. Check new methods via `getMethods()` or `getDeclaredMethods()`?

- `getMethods()` typically returns public methods accessible per reflection rules, including inherited public methods.
- `getDeclaredMethods()` only returns methods declared directly by that class, regardless of visibility, excluding inherited ones.

If a method comes from an interface or was introduced by a special technique, the observation point may differ. Before asserting, know the specific reflection contract of the weaving/proxy product.

## 19. Tests should be split into two groups plus a coordination group

### 19.1. Behavior tests

| Test | Expectation |
| --- | --- |
| Join point match | Advice runs at the right call/execution |
| Join point non-match | No advice event occurs |
| Normal return | Result is preserved or transformed per contract |
| Target throws | Original error is rethrown or intentionally converted |
| Around short-circuit | Target does not run if policy permits |
| Retry | Target execution count is exact |
| Concurrency | Per-invocation state is not overwritten |
| Proxy bypass | Test raw target call path and self-invocation |
| Async completion | Do not confuse method return with task completion |
| Performance | Latency/overhead fits the workload |

### 19.2. Structural tests

| Test | Expectation |
| --- | --- |
| Introduced target has right type | Type actually has the required interface/member |
| Unselected target | No unintended interface/member added |
| Member signature | Name, parameters, return type, access are correct |
| Conflict detection | Collisions are rejected or resolved per clear policy |
| State initialization | Introduced fields/behavior have proper lifecycle |
| Reflection | Reflection sees the contract per engine capabilities |
| Compile-time use | Downstream sources compile against the exposed API |
| Binary compatibility | Client binaries are compatible per contract |
| Serialization | Schema/serialVersion and backward compatibility considered |
| Multiple classloaders | Correct defining classloader and woven artifact |
| Incremental build | No accidental mixing of raw/woven outputs |
| Unweave/redeploy | No leaked state/metadata/cached class assumptions |

### 19.3. Composition/integration tests

When structural `Auditable` and behavioral audit advice work together:

1. Instantiate the object via the **real artifact** (proper proxy/weaver).
2. Assert the object provides `auditId()` through the required contract.
3. Call the selected business method and assert the advice runs the exact number of times.
4. Verify the advice reads the right `auditId()` and records the right event.
5. Call an unselected method and assert it is not mistakenly audited.
6. Force the target to throw to check the exception/audit policy.
7. Check short-circuit, retry, async if applicable.
8. Check raw target/direct calls when using proxies.
9. Verify no unwanted types were added.
10. Test on the exact classloader/build artifact to be released.

A **unit test directly calling the handler function** is insufficient to prove that actual weaving or introduction took effect.

## 20. When to choose behavioral, structural, or another model?

### Choose behavioral advice when

- The goal is to observe/alter **execution time**.
- No new type contract is needed.
- The caller API should remain unchanged.
- The concern involves logging, metrics, or authorization at clear boundaries.
- It can be solved with an interceptor/proxy or code weaving within a controllable scope.

### Consider structural introduction when

- Multiple independent types need the same clearly meaningful **interface/member contract**.
- An engine supporting the right kind of introduction is available, with good build/compiler integration.
- The contract needs to appear at the **type level**, not just on a separate wrapper.
- There is a plan to handle collisions, versioning, reflection, serialization, and classloaders.
- The structural modularization goal brings enough benefit relative to tooling costs.

### Consider an adapter, decorator, or editing source directly when

- Only a few types need extending.
- The new contract is only needed at one API boundary.
- Structural weaving tooling makes type checking unpredictable.
- Explicit type behavior, easy IDE navigation, and debugging are needed.
- A module has a stable public API that should not be implicitly altered.
- A per-instance wrapper is needed without rewriting the original class.

**There is no rule that "structural AOP is always more modern."** Its value depends on the need and the ability to operate safely.

## 21. Common misconceptions

1. **"Every aspect only has advice."** Not necessarily; some models support introductions.
2. **"Adding logging is structural because bytecode changes."** Classify by contract: logging is behavioral.
3. **"Behavioral advice has no state."** It can have state/counters; that does not make it a structural introduction.
4. **"If the new proxy implements `Tagged`, `CoreOperation` also implements `Tagged`."** False: the two objects have different types.
5. **"`instanceof` on a wrapper proves the target was woven."** No.
6. **"Introducing a method means just inserting before advice."** No: adding declarations/members differs from interception.
7. **"A class-based pointcut condition is structural crosscutting."** No: that can be static matching for behavioral advice.
8. **"A structural introduction automatically runs whenever a method is called."** A type contract is not an advice invocation.
9. **"If the runtime classloader sees the new method, every module's compiler automatically knows it."** Not if compilation lacks the intro information.
10. **"Hot reload can always add new fields/interfaces."** Java redefinition usually has schema limits.
11. **"A `final` method can never have woven behavior."** Overriding and bytecode instrumentation are two different mechanisms.
12. **"An intro interface has no breaking changes."** It can affect overloads, reflection, serialization.
13. **"Structural weaving and adapters are always equivalent."** No: object identity/type contract and coverage differ.
14. **"Aspect instantiation occurs at weave time."** There is no universal rule.
15. **"A class name uniquely identifies a type in the JVM."** There is also the defining classloader.
16. **"A method added on a wrapper also belongs to the original class's reflection."** No.
17. **"Introducing a field does not affect concurrency."** Introduced state still requires thread safety if shared.
18. **"Every bytecode weaving tool supports inter-type declarations."** No.
19. **"Behavioral and structural cannot be combined."** They can complement each other.
20. **"Having the `Auditable` contract means every save is audited."** Separate behavioral interception is needed.
21. **"Testing advice alone proves structural members exist."** No; type/reflective/build tests are needed.
22. **"Only testing the proxy is enough, no need to test the raw target."** When distinguishing introduction, both are crucial.
23. **"Every structural declaration is visible like a Java source member."** Depends on engine/build/classloader.
24. **"Adding an interface is automatically safe."** A contract can open capabilities against policy.
25. **"Every class loader sees the same woven class."** Not if instrumentation scope differs.
26. **"Structural introduction also alters the database schema."** Not automatically; this is type/program structure, not data migration.
27. **"A `tag()` method being called means an aspect is active."** It might just be a normal method on the proxy/target; distinguish carefully.
28. **"Changing a type contract needs no versioning."** Especially dangerous for public APIs.

## 22. Self-check questions

**Question 1.** Is an advice logging `before/after` for `process()` structural crosscutting?  
**Answer:** No; that is behavioral crosscutting at a join point.

**Question 2.** Which category does an introduction causing multiple classes to implement `Trackable` belong to?  
**Answer:** Structural crosscutting, if it truly changes the type contract of the selected classes.

**Question 3.** If an `Operation` proxy also implements `Tagged`, does the original `CoreOperation` automatically implement `Tagged`?  
**Answer:** No. Proxy and core have separate runtime classes.

**Question 4.** Bytecode instrumented before/after alters the class file; is that automatically structural AOP?  
**Answer:** No. Modifying instructions to intervene in behavior does not necessarily add members/type relationships.

**Question 5.** Can method signature names alone be used to decide when advice runs; is that a structural pointcut or behavioral?  
**Answer:** Matching can rely on static properties, but if the result only selects join points to run advice, the effect is behavioral.

**Question 6.** Why might the compiler reject `core.tag()` even though a tool is expected to weave `tag()` later?  
**Answer:** The compiler lacks the method contract at compile time; tooling/type information or calls through a known interface/API are needed.

**Question 7.** Why does `Tagged.class.isInstance(core)` return false in the example?  
**Answer:** The original `CoreOperation` class does not implement `Tagged`; proxy introduction does not modify the target.

**Question 8.** If a structural introduction creates a mutable per-object field, must thread safety be considered?  
**Answer:** Yes; if multiple threads access the same instance/state, races still occur just like with normal fields.

**Question 9.** Can a `final` class have a normal subclass proxy?  
**Answer:** No; however, that limitation does not describe all types of bytecode weaving.

**Question 10.** Can a structural introduction affect overload resolution?  
**Answer:** Yes, if the compile-time type/member set changes; compilation compatibility must be checked.

**Question 11.** Does only testing `getMethods()` on a proxy prove the woven target type changed?  
**Answer:** No. You must test the woven target class or the specific artifact being introduced into.

**Question 12.** When might a wrapper/adapter be more suitable than an introduction?  
**Answer:** When a new interface is only needed at an object boundary and you want to avoid changing the original type/complex toolchain.

**Question 13.** An aspect introduces `Auditable` and an advice performs auditing when `save()` succeeds. How many test groups are needed?  
**Answer:** Test the structural contract, behavioral join points, and integration tests for their coordination.

**Question 14.** Does load-time transformation mean every aspect instance is already created at class load?  
**Answer:** No. Class transformation, class initialization, aspect instantiation, and advice invocation are distinct milestones.

## 23. Design and QA checklist

### Before choosing a mechanism

- [ ] Is the goal to intercept **invocations** or add a **type contract**?
- [ ] Is adding an interface to a **wrapper** sufficient, or must it be added to the **woven target class**?
- [ ] At what point do source/compiler/callers need to see the new API?
- [ ] Which exact kinds of introduction does the actual engine support?
- [ ] Is the matching point narrow enough not to expand changes unintentionally?
- [ ] Is a real type change needed, or is an explicit decorator/composition enough?

### During implementation

- [ ] Identify the actual runtime types and classloaders of target and proxy.
- [ ] Avoid name/signature collisions and conflicting interface defaults.
- [ ] Handle member visibility, module access, and method dispatch.
- [ ] Define state initialization, lifecycle, and thread safety of introduced members.
- [ ] Define pointcut/advice precedence separately for behavioral logic.
- [ ] Test raw target paths and self-invocation if using proxies.
- [ ] Document the public API/versioning of the new contract.
- [ ] Do not assume an already-defined class can freely hot-redefine its schema.

### During testing/release

- [ ] Unit test before/after/around behavior and exception paths.
- [ ] Test interface membership on the exact **object/type**.
- [ ] Test member signatures and reflective visibility.
- [ ] Test that unselected classes do not receive added members.
- [ ] Test building/compiling consumers before and after introduction per contract.
- [ ] Test the right woven artifact or proxy factory in the release environment.
- [ ] Verify type identity across multiple classloaders when the application has plugins.
- [ ] Verify serialization/ORM discovery if reflection-based.
- [ ] Test structural + behavioral relationships via end-to-end workflows.
- [ ] Observe runtime performance and compatibility impact of structural changes.

## 24. Summary

**Behavioral crosscutting** describes **what happens when a join point executes**: before, after, around, tracing, policy, retry, caching, result, and exception handling. **Structural crosscutting** describes **what additional declarations or relationships a type/module can carry**: interfaces, members, or other forms of introduction that the engine genuinely supports.

The distinction does not lie in whether bytecode is modified, because a behavioral weaver can also modify a classfile to insert instructions. It lies in **the intended impact on execution flow versus type contract**. A proxy can provide an additional interface for a **wrapper**, but that does not turn the original target class into a new woven type. True structural weaving requires checking timing, compiler visibility, classloaders, API compatibility, access rules, and reflective shape.

In practice, **identify the exact object receiving the capability, the interception boundary, and the technology in use**, then write separate tests for behavior, separate tests for structure, and integration tests when both kinds of crosscutting work together. This is the foundation for using AOP as an intentional modularization tool rather than confusing "calling extra code" with "changing the shape of the program."