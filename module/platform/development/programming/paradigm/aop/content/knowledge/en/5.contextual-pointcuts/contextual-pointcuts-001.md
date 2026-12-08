# Selecting by Executing Object and Target Object Type in AOP

## 1. The problem: two objects at the same join point

When designing a pointcut for **Aspect-Oriented Programming (AOP)**, a method name or declaring class is not always enough to pinpoint where advice should apply. In an instance method call, at least two object roles can exist:

- **Currently executing object (often called `this` in the join point model):** the object holding the instance context of the code currently running at the join point.
- **Target object:** the object receiving the call or directly acted upon by the operation at the join point.

The two objects can **differ at a method-call join point** but typically **coincide at a method-execution join point** of an instance method. Therefore, selecting a pointcut based on object type must go hand in hand with answering: **is the join point on the caller side or inside the callee's executing code?**

Example:

~~~text
Client (executing send())
    │
    └──► Service.execute()
              │
              └──► business logic
~~~

At the **method call join point** of the call statement inside `Client.send()`, the currently executing object is the `Client` instance, while the target object is the `Service` instance. At the **method execution join point** of `Service.execute()`, the method belonging to the `Service` object itself is running; here `this` and `target` both denote the `Service` receiver according to the corresponding AOP semantics.

This is a **dynamic contextual pointcut** concept, unlike selecting points solely by method name, code location, or static signature. The `this(Type)` and `target(Type)` examples in this article use **AspectJ** as an illustrative AOP language with a clear join point model. Not every AOP tool provides these two designators or supports both call and execution. You must verify the weaving/interception mechanism of your specific tool.

## 2. Foundational concepts: join point, pointcut, and advice

| Concept | Key takeaway |
|---|---|
| **Join point** | An event or point during execution that the AOP model can recognize, such as method call, method execution, or field access. |
| **Pointcut** | A condition that selects a set of join points. It may inspect signatures, types, lexical scope, and runtime information. |
| **Advice** | Behavior executed at matching join points, such as before, after, or around. |
| **Caller** | Code performing a method call. When caller code resides in an instance method, there can be a currently executing object on the caller side. |
| **Receiver / callee** | The object receiving an instance call; this is the target at a method-call join point in the model considered here. |
| **Context binding** | The ability for advice to receive the actual object/arguments of the matched join point, rather than merely knowing that a point matched. |

It is necessary to distinguish **an object type** from **a specific instance**. A `target(Service)` condition is typically a runtime type-relationship check, similar in idea to `receiver instanceof Service`; it does not by default mean “this exact `service` instance”. If you want a specific object, there must be an identity comparison step or a contextual condition supported by the tool.

Three meanings of the word “this” must also be distinguished:

1. **`this` in Java:** a reference to the instance in currently executing Java code; it does not exist in a static context.
2. **`this(Type)` in a pointcut language:** a condition selecting join points based on the currently executing object at the join point; semantics depend on the AOP model.
3. **`this` written in the body of an aspect/advice:** may refer to the aspect instance itself in languages with Java-like syntax; **it must not be assumed to be the object being observed by the advice**.

Do not use a single word “this” in a way that blurs the boundary between these three contexts.

## 3. Distinguishing the join point kind before checking `this` and `target`

### 3.1. Method call: the call-site perspective

Suppose the Java code is:

~~~java
final class Client {
    void send(Service service) {
        service.execute();
    }
}
~~~

This is an illustrative snippet; `Service` must be defined and a caller created to form a standalone program.

At the **call join point** of the expression `service.execute()` inside `Client.send()`:

- The `this` object is the **Client instance** running `send()`.
- The `target` object is the **Service instance** to which the variable `service` points.
- The static type of the expression `service` is **Service**; the runtime type of that instance may be `Service` or a subclass.
- If advice is triggered by `call(...)`, the weaver must be able to intercept that **call site**; not every arbitrary proxy provides a call join point at this source location.

Example prediction table:

| Pointcut expression at call join point | If caller is Client, receiver is FastService extends Service |
|---|---|
| `this(Client)` | Matches |
| `this(Service)` | Does not match if Client is not a subtype of Service |
| `target(Service)` | Matches |
| `target(FastService)` | Matches |
| `this(Client) && target(FastService)` | Matches |
| `this(OtherClient) && target(FastService)` | Does not match if caller is not OtherClient |

The results describe the **runtime types of the two instances at the call join point**, not the package declaring the method or the static type of the variable. If the caller is actually a subtype of `Client`, `this(Client)` can still match due to inheritance.

### 3.2. Method execution: the running-method perspective

Now consider the method body itself:

~~~java
class Service {
    void execute() {
        // Here the Service instance is executing.
    }
}
~~~

At the **execution join point** of an instance method in the AspectJ model:

- `this` points to the instance executing the method.
- `target` is also that same instance.
- `this(Service)` and `target(Service)` therefore usually evaluate to true together or false together for the `Service` type at this join point.

If the receiver is `FastService extends Service`, both `this(Service)` and `target(Service)` can match because `FastService` is a subtype of `Service`. The condition `this(Client)` does not “remember” the `Client` caller at `Service`'s execution; execution happens inside the `Service` object, unless `Service` itself also belongs to type `Client` through another structure.

**Key takeaway:** to distinguish *who calls* and *who is called*, examine the **call join point**; simply combining `this(Client) && target(Service)` at **execution** does not mean “Client calls Service”. For `Service`'s execution, both conditions apply to the currently executing receiver, so the caller generally cannot be expressed that way.

### 3.3. Field access: the accessor and the object owning the field

In an AOP model supporting **field get/set join points**, there can be one object performing the read/write operation and another object **owning the instance field being accessed**.

~~~java
class Sensor {
    int value;
}

class Dashboard {
    int read(Sensor sensor) {
        return sensor.value;
    }
}
~~~

This is an illustrative snippet. At the read point `sensor.value` inside `Dashboard.read()`:

- `this` belongs to the **Dashboard** instance running the field-read code.
- `target` belongs to the **Sensor** instance whose `value` field is read, in an AOP model supporting field access.

A pointcut `get(int Sensor.value) && this(Dashboard) && target(Sensor)` expresses selection by both objects in a model like AspectJ. For **static** fields, there is no receiver instance for a static field; `target(Sensor)` cannot be used as if a specific `Sensor` object existed.

## 4. Visual model: `this` and `target` at three points

~~~text
[Client instance]
   │  running Client.send()
   │
   ├─ JOIN POINT A: method CALL of service.execute()
   │      this   ───► Client instance
   │      target ───► Service instance
   │
   ▼
[Service instance]
   │  starts running Service.execute()
   │
   ├─ JOIN POINT B: method EXECUTION of Service.execute()
   │      this   ───► Service instance
   │      target ───► Service instance
   │
   │ reading sensor.value
   │
   └─ JOIN POINT C: instance FIELD GET
          this   ───► Service instance
          target ───► Sensor instance
~~~

The diagram illustrates the **semantics** of hypothetical join points. A program only has those join points if the AOP tool supports them and the corresponding code lies within weaving scope. A proxy that only intercepts calls through a surrogate object will have different observability than a bytecode weaver providing method-call, method-execution, and field-access pointcuts.

## 5. Runtime-type pointcuts differ from static-signature pointcuts

This is the biggest source of confusion when using inheritance/polymorphism.

~~~java
Service service = new FastService();
service.execute();
~~~

In this example, the **static type** of the variable is `Service`, whereas the **runtime type** of the receiver is `FastService`. In the AspectJ model:

- A condition such as `call(* Service.execute(..))` examines the signature of the **call join point** and static call resolution rules.
- A condition such as `target(FastService)` examines the **actual object at runtime**.
- Both conditions can **match together** when the caller invokes through type `Service` while the actual receiver is `FastService`.
- An `execution(* FastService.execute(..))` depends on the actual method body chosen and the execution signature, not merely the runtime type of the receiving variable.

Conceptual pseudocode example:

~~~text
Select every call to execute through the Service contract
    if the runtime receiver belongs to FastService:

    call to Service.execute
    AND target instance-of FastService
~~~

The runtime condition can change across executions of the **same call site** if the caller receives different implementations. This is the strength of object-context pointcuts.

**Do not equate a subtype pattern with a runtime test.** A signature pattern `Service+` in a language supporting subtype patterns selects signatures according to that language's type set and rules. It does not automatically replace all cases needing `target(Service)`. When a subclass **inherits without overriding** a method, the executing body may still be declared in the superclass while the runtime receiver is the subclass.

## 6. Syntax of `this(Type)` and `target(Type)` in a specific AOP model

AspectJ provides well-defined examples for these two pointcut designators:

~~~text
this(Type)
target(Type)
~~~

They select join points whose currently executing object and target object have types compatible with `Type`. Expressions can be combined with logical operators:

~~~text
call(* example.Service+.execute(..))
    && this(example.Client)
    && target(example.FastService)
~~~

This is an **illustrative pointcut syntax snippet**, not a Java 17 program compiled with `javac`. The intent: select only calls to `execute` in the described signature region when the calling code runs in a `Client` instance and the actual receiver is a `FastService`. Package names, wildcards, and subtype syntax must follow the standard of the AOP language in use.

Another example:

~~~text
execution(* example.Service+.execute(..))
    && target(example.FastService)
~~~

Different intent: select **execution** of the matching method when the running object is `FastService`. It does not require the caller to be `Client`, and therefore can match calls from many other places if those execution join points are woven.

Note that some weavers can simplify conditions using static information when a type is guaranteed to be true or false; however, the final result must still follow the tool's join-point selection semantics. You should not rely on whether a tool emits an `instanceof` instruction in bytecode to decide pointcut logic.

### 6.1. AND, OR, and negation

Logical examples:

~~~text
this(Client) && target(FastService)
    → Runtime caller is Client AND runtime receiver is FastService.

this(Client) || target(FastService)
    → At least one condition matches.

target(Service) && !target(FastService)
    → Receiver is Service but not FastService.
~~~

These expressions only illustrate the logical meaning of **type matching**. Evaluation order of subconditions and optimization techniques may be decided by the weaver. Avoid placing side effects in dynamic conditions under the assumption that they are always evaluated in a specific order.

### 6.2. Interfaces and subtypes

If **FastService implements Operation**, checking `target(Operation)` can be true when the receiver is `FastService`, even when the caller holds a variable of an interface type.

If an object implements two interfaces simultaneously, pointcuts checking either interface can both match. This is not “two different targets”; it is **one instance participating in multiple type relationships**.

If a pointcut needs to select **an exact concrete runtime class, excluding subclasses**, a condition like `target(Base)` is usually insufficient because type matching follows subtype relationships. Depending on the tool, an exact runtime class check or an appropriate exclusion clause is needed. Dynamically generated proxies/subclasses must be accounted for before comparing exact classes.

## 7. Runnable Java 17 example: simulating both contexts explicitly

To observe the object types on the caller side and the target side without needing a separate weaver, this example explicitly passes both objects into a simulator that records context. **It is not a weaving tool**: observation point selection is written explicitly. It illustrates the rules an AOP engine may use when evaluating `this(Type)` and `target(Type)`.

Create file **ObjectContextDemo.java**:

~~~java
public class ObjectContextDemo {
    interface Task {
        void run();
    }

    static class BaseTask implements Task {
        @Override
        public void run() {
            Context.execution(this, () -> System.out.println("BaseTask.run"));
        }
    }

    static class FastTask extends BaseTask {
        @Override
        public void run() {
            Context.execution(this, () -> System.out.println("FastTask.run"));
        }
    }

    static class Client {
        void send(Task target) {
            Context.call(this, target, target::run);
        }
    }

    static class Scheduler {
        void send(Task target) {
            Context.call(this, target, target::run);
        }
    }

    static class Context {
        static void call(Object caller, Object target, Runnable action) {
            System.out.println("CALL this=" + caller.getClass().getSimpleName()
                    + " target=" + target.getClass().getSimpleName());
            System.out.println("match=" + (caller instanceof Client
                    && target instanceof FastTask));
            action.run();
        }

        static void execution(Object receiver, Runnable body) {
            System.out.println("EXEC this=" + receiver.getClass().getSimpleName()
                    + " target=" + receiver.getClass().getSimpleName());
            body.run();
        }
    }

    public static void main(String[] args) {
        new Client().send(new BaseTask());
        new Client().send(new FastTask());
        new Scheduler().send(new FastTask());
    }
}
~~~

Compile and run on Java 17+:

~~~bash
javac --release 17 ObjectContextDemo.java
java ObjectContextDemo
~~~

Exact stdout:

~~~text
CALL this=Client target=BaseTask
match=false
EXEC this=BaseTask target=BaseTask
BaseTask.run
CALL this=Client target=FastTask
match=true
EXEC this=FastTask target=FastTask
FastTask.run
CALL this=Scheduler target=FastTask
match=false
EXEC this=FastTask target=FastTask
FastTask.run
~~~

**Analysis:**

1. In the first call, the caller is `Client` but the target is `BaseTask`. The condition **caller is Client AND target is FastTask** is false.
2. In the second call, the caller is still `Client`; the target is now `FastTask`, so both conditions are true. `FastTask` overrides `run()`, so the `FastTask.run` body executes.
3. In the third call, the target is still `FastTask`, but the caller becomes `Scheduler`. The combined condition is false because `this(Client)` is false.
4. In the **execution** simulation, the program intentionally uses **receiver** as both `this` and `target`: the executing object is `BaseTask`/`FastTask` respectively; the call origin is no longer the value of `this` at execution.

When writing a real aspect, you do not need to manually call `Context.call`/`Context.execution` at every site: the weaver can handle that if the join point kind and scope are supported. However, this simulation helps separate **object selection logic** from **automatic interception mechanics**. The outcome of a real engine also depends on weaving technique, pointcuts, and metadata matching policies.

## 8. When `this` and `target` coincide

They typically coincide at the **method-execution join point** of an instance method: the receiver itself is executing that body. In addition, at an internal call on the same object, such as `this.otherMethod()`, both roles at the **call join point** can also refer to the same instance.

~~~java
class Worker {
    void first() {
        second();
    }

    void second() {
        // Processing logic
    }
}
~~~

This is an illustrative snippet. Inside `first()`, the call `second()` on the same object has the same **caller instance** and **receiver instance**.

This **does not erase the meaning** of the two designators: they still answer two different questions. That both are true in some situations does not allow treating `this(Type)` and `target(Type)` as equivalent across all join point kinds.

Especially when using a proxy to intercept method calls, a **self-invocation** inside the target may bypass the proxy so the proxy's advice **does not run**, even though the Java object still has both caller and target context. These are two independent issues:

- Runtime semantics of the objects present.
- Whether the AOP mechanism actually intercepts that join point.

## 9. When `this` does not exist or there is no target instance

### 9.1. Static methods

In Java, static code has no instance `this`. For a **static method execution join point**, there is also no receiver object in the sense of an instance method call; a pointcut requiring `this(SomeClass)` or `target(SomeClass)` should not be expected to match as if a corresponding object existed.

Consider the illustrative code:

~~~java
class Utility {
    static void check() {
        // There is no instance "this" here.
    }
}
~~~

If the goal is to observe `Utility.check()`, you typically must use a **static/execution signature** or an appropriate lexical condition; `target(Utility)` cannot be used as a substitute for “method belonging to class Utility”.

### 9.2. Instance calls issued from a static context

~~~java
class JobLauncher {
    static void launch(Task target) {
        target.run();
    }
}
~~~

This is an illustrative snippet, where `Task` is a known interface within the scope of the example. At the **call join point** of `target.run()` inside the static method:

- There is no `JobLauncher` `this` instance.
- There is still a target object receiving the call, for example a `FastTask`.

Therefore `target(FastTask)` can match, whereas `this(JobLauncher)` does not automatically match just because the source resides in that class. To select by **where code is declared**, a lexical condition such as `within(JobLauncher)` or `withincode(...)` is required in models that support it.

### 9.3. Some other join points

Constructor call/execution, static initialization, handler execution, and advice execution kinds have their own `this`/`target` availability rules. Do not mechanically extrapolate the method call/execution table to every join point.

If there is no target object at the chosen join point kind, `target(T)` has no instance to check. A weaver may exclude that point as unmatchable, or apply defined specialized semantics. When designing pointcuts, always consult the engine's **join point model**.

## 10. Distinguishing `this`, `target`, `args`, and lexical regions

Common pointcut designators have distinct responsibilities:

| Condition | Question it answers |
|---|---|
| **this(T)** | Does the currently executing object at the join point belong to T? |
| **target(T)** | Does the target object of the join point belong to T? |
| **args(T)** | Are the join point's arguments compatible with type T at the corresponding positions? |
| **within(T)** | Does the code containing the join point lie within the declaration of type T? |
| **withincode(...)** | Does the join point lie inside a method/constructor body with a matching signature? |
| **call(...)** | Is there a call here with a signature matching the condition? |
| **execution(...)** | Is a method body with a matching signature executing here? |

Example of three superficially similar operations with different meanings:

~~~text
this(Client)        : caller/current execution context object is Client.
target(Client)      : receiver/target object is Client.
within(Client)      : code containing the join point is lexically inside Client.
~~~

An **inherited** method from `Base` executing on a `Child` instance can cause:

- `this(Child)` and `target(Child)` to both be true at execution if the receiver is `Child`.
- `within(Child)` not necessarily to be true for a method body **declared in Base**.
- Seeing only the name `Child` at runtime is insufficient to infer the lexical scope of the body.

### 10.1. A common counterexample

Intent: “Apply advice only when Client calls Service”.

Model-wise incorrect if written as:

~~~text
execution(* Service.execute(..))
    && this(Client)
    && target(Service)
~~~

At execution of a `Service` instance method, `this` binds to `Service` itself. The condition `this(Client)` does not express the `Client` caller and typically prevents the pointcut from matching in a separated `Client`/`Service` architecture.

If the model supports method-call join points on the caller side, a more fitting idea is:

~~~text
call(* Service.execute(..))
    && this(Client)
    && target(Service)
~~~

Or if the real intent is “every Service execution whose external call originated from Client”, you need a **control-flow condition** or to pass **request context** via an appropriate mechanism, rather than equating the execution's `this` object with a caller from another stack frame. Control-flow mechanisms must also account for nested calls, overhead, and asynchronous execution.

## 11. Combining with control-flow conditions

Sometimes the desire is not “the immediate caller at the call site is T” but “currently **inside a processing chain initiated by** an operation on T”.

Some AOP languages provide the **cflow** (control flow) concept to express that the current join point lies within the dynamic flow of another point. Conceptual example:

~~~text
execution of Service.execute
AND within dynamic control flow of Client.handle
~~~

Important differences:

- `this(Client)` at `Service`'s execution **does not automatically provide** the `Client` caller.
- A control-flow condition can select `Service` execution when it happens in a dynamic context associated with `Client`.
- Control flow can contain many intermediate layers, nested calls, or recursion; you must determine whether the starting point itself is included.

**Async boundary:** a callback running on another thread or at a later time after the initial call stack has ended may no longer share the usual control flow. If tracking requests across threads is needed, use an appropriate context/trace-identity propagation mechanism; do not assume `this` or `cflow` automatically propagates to every asynchronous task.

## 12. Binding: capturing the matched object for use in advice

A pointcut can do more than return true/false; in models that support it, it can also **bind a reference** to the relevant object for the advice.

Illustrative AspectJ-style syntax example:

~~~java
// Illustrates advice syntax of an AOP language,
// not a standalone Java class compiled with javac.

before(Object current, Object receiver):
        call(* example.Service+.execute(..))
        && this(current)
        && target(receiver) {
    System.out.println(current.getClass().getSimpleName()
            + " -> " + receiver.getClass().getSimpleName());
}
~~~

The example expresses capturing the currently executing object and the receiver. In an AOP model with **formal parameters** for advice, parameter names and pointcut declarations must follow the language's binding rules. With a more specific formal type, binding can simultaneously act as a type-filtering condition.

In practice, prefer **typed binding** with clear scope when you need to access an object type's API. If you only need the class name, signature, or statistics, you can use join-point metadata rather than holding strong references to objects, reducing coupling and the risk of retaining objects longer than intended.

### 12.1. Selecting by type is not selecting by identity

~~~text
target(Service)
~~~

Can match many different instances of `Service` and its subclasses. Do not use it to express “only the instance with id 42”, unless accompanied by an appropriate contextual condition.

If advice needs to distinguish two instances with the same runtime class, use a domain identifier key or controlled reference comparison. Do not infer from `getClass()` that two objects are the same instance.

### 12.2. Runtime type altered by decorators or proxies

On an interception path using surrogate objects, the runtime type **of the reference passing through the interceptor** may not match the original implementation class:

~~~text
Caller ─► Proxy/Decorator ─► Service implementation
~~~

Some tools observe the target implementation; others observe the proxy or another object defined by the weaving mechanism. When evaluating `this(Type)` and `target(Type)` in a specific AOP language, confirm **which object is actually bound**. Do not transfer rules between two tools merely because both use the concepts of proxy/target.

This is also why `object.getClass() == Service.class` can be too narrow. When matching a type family, `instanceof Service` or a compatible-type condition in the pointcut reflects polymorphism better, if the policy needs to include valid subclasses/proxies.

## 13. Advice scope and the impact of polymorphism

If `FastService extends Service`, `target(Service)` typically matches a receiver of type `FastService` because it is a subtype. This can hold even when:

- The caller declares a `Service` reference.
- The caller declares a reference through an interface.
- The executing body is an override in `FastService`.
- The executing body is a non-overridden inherited method declared in `Service`.

However, **a matching pointcut type condition** does not guarantee **the advice will definitely run**. All of these conditions are also needed:

1. The join point kind (call/execution/field access...) is supported by the engine.
2. The join point lies within weaving scope or passes through a registered interceptor.
3. Signature, visibility, lexical, and control-flow conditions also match.
4. At runtime, the object bound as `this` or `target` is genuinely compatible with `T`.
5. No exclusion condition or advice precedence alters the observed result unexpectedly.

Replacing a `Service` instance with `FastService` can change the outcome of `target(FastService)` **at the same call site**; that is expected behavior of a dynamic pointcut. Yet if refactoring moves where a body is declared or removes instrumentation scope, signature-based pointcut matching can also change.

## 14. When `this` and `target` are two different roles with the same type

Suppose `Service` can call another `Service`:

~~~java
class Service {
    void forward(Service next) {
        next.execute();
    }

    void execute() {
        // Processing
    }
}
~~~

At the call join point inside `forward`:

- `this(Service)` is true if the caller object is `Service` or a subtype.
- `target(Service)` is also true because the receiver `next` is `Service` or a subtype.
- Yet **the two instances can be different**: caller `first`, target `second`.

The condition `this(Service) && target(Service)` only proves both belong to type `Service`; it **does not prove `this == target`**. If you need to observe communication between distinct instances, the advice or dynamic condition must distinguish identity and ensure state is not altered unintentionally.

Conversely, a self-call using the `this` reference itself can make the identities match; however, inspecting types alone cannot distinguish those two cases.

## 15. Side effects and access privileges when binding objects

Binding allows advice to inspect an object and even invoke its methods. That is powerful, but not always safe.

- **Side effects:** calling another method of the receiver inside advice can create additional join points, or even re-trigger the same aspect.
- **Reentrancy:** if a pointcut is broad and advice calls logging/helper methods that fall into the selected set, an unintended observation loop can occur.
- **Thread safety:** a target object may be used by multiple threads; advice should not assume the object has only one caller.
- **Partial initialization:** at constructor join points or during initialization, an object may not yet satisfy all invariants.
- **Sensitive data:** having a target reference does not authorize collecting every field/value of the target; traced data must comply with system policies.
- **Object retention:** if advice places an object into a long-lived static collection, the object may not be garbage-collected as expected.

When you only need to tag metrics by operation kind, prefer stable logical names and permitted metadata rather than retaining the whole object for “debugging convenience”.

## 16. Performance: dynamic conditions have real cost

A pointcut based solely on signatures can largely be optimized at weaving time. In contrast, `this(T)`/`target(T)` may require evaluating type relationships at runtime if they cannot be fully determined from static information.

This does not mean dynamic pointcuts are always slow: the JVM optimizes type checks, and in some cases the weaver can deduce the result. Total cost also includes:

- How many join points must pass through the condition.
- How many advices are applied together.
- Whether advice performs I/O or only reads metadata.
- Whether new objects/log strings are allocated on each call.
- Whether additional control-flow checks or complex bindings are performed.

If a rule applies to a very frequently called method, measure under a realistic workload. Do not abandon `target(Type)` based solely on the assumption that every `instanceof` check is expensive.

## 17. Common mistakes when selecting pointcuts by object

### Mistake 1 — Confusing `this` with `target` at a method call

An advice meant to monitor “every time Client calls FastService” is written with `this(FastService)`, causing the condition to check whether the caller is `FastService`. At a call site in `Client`, the condition is false; `target(FastService)` must be used to check the receiver, along with choosing the call point properly.

### Mistake 2 — Using `this(Client)` at execution to infer the caller

At the execution of `FastService.run()`, the currently executing object is the `FastService` instance itself. If you need to know the `Client` caller, `execution + this(Client)` cannot express the call origin. You need a method-call join point at the caller or another context mechanism.

### Mistake 3 — Equating `within(Client)` with `this(Client)`

`within` describes where code is declared; `this` is the runtime object. An inherited method declared in `Base` but running on `Child` demonstrates that the two conditions can differ.

### Mistake 4 — Relying only on the variable's static type

`Service value = new FastService()` has static type `Service` but runtime receiver `FastService`. A dynamic target pointcut can match `FastService` even when the call signature belongs to `Service`.

### Mistake 5 — Confusing subtype with exact class

`target(Service)` typically includes all compatible subtypes; if a policy applies strictly to one specific implementation, appropriate conditions must be added and proxy/subclass effects evaluated.

### Mistake 6 — Assuming static methods have a target object

There is no receiver instance for static execution. Using `target(Utility)` to select static methods in `Utility` is a flawed model; select by signature/lexical context.

### Mistake 7 — Assuming having a target implies having `this`

An instance call inside a static method still has a target receiver but no caller instance `this`. The two contexts must be evaluated independently.

### Mistake 8 — Assuming two objects of the same type are the same instance

`this(Service) && target(Service)` can be true when `Service` A calls `Service` B. If a policy applies only to self-calls, type conditions alone are insufficient.

### Mistake 9 — Imposing one engine's semantics onto all AOP tools

A proxy that intercepts only public interface methods may not support call-site or field-get join points like a bytecode weaver. The names “this”/“target” in a framework API may also refer to different objects than in AspectJ's model. Always identify actual interception boundaries.

### Mistake 10 — Testing by calling advice directly

Advice running properly when called as a plain Java method only proves its internal logic. There must be tests going through the real AOP mechanism to prove the join point is selected, objects are bound properly, and out-of-scope calls are unaffected.

## 18. Process for designing a dynamic object-type pointcut

**Step 1 — Write one sentence about the subjects.** For example: “Record when a Client instance calls a FastService instance”, or “Record every time a FastService instance executes the execute method”. Do not combine two requirements into one vague sentence.

**Step 2 — Choose the join point kind.** Choose call if the caller at the invocation site matters; choose execution if you need to observe the running body from any caller. Use only kinds supported by the engine.

**Step 3 — Assign object roles.** For call: who is the executing object (`this`), who is the target? For execution: are both the same receiver? If code is static, which role does not exist?

**Step 4 — Choose type conditions.** Pick `this(Type)` or `target(Type)` by role, adding interfaces/subtypes as needed. Do not use `within(Type)` in place of a dynamic type.

**Step 5 — Constrain signature and scope.** A standalone `target(Service)` can match many unintended join points. Combine `call`/`execution`, method patterns, package/lexical restrictions, or appropriate metadata.

**Step 6 — Test object pairs.** Try `Client`/`OtherClient` callers and `BaseService`/`FastService` targets in a matrix. Ensure the pointcut is accurate even for cases where it *must not run*.

**Step 7 — Test the real weaving mechanism.** Run through the actual proxy/weaving path, including self-calls, static contexts, overrides, and error cases as appropriate.

**Step 8 — Check advice and overhead.** Ensure advice does not alter return values/exceptions unintentionally, does not infinitely re-enter, does not retain targets long-term, and does not log sensitive data.

## 19. Recommended test matrix

Suppose the desired policy is “a **Client** calls a **FastService**”. With the **method call** observation point, consider the matrix:

| Currently executing object | Target object | Selected? |
|---|---|---|
| Client | BaseService | No |
| Client | FastService | Yes |
| Scheduler | FastService | No |
| Scheduler | BaseService | No |
| Subclass of Client | FastService | Yes, if the condition accepts Client subtypes |
| Client | Subclass of FastService | Yes, if the condition accepts FastService subtypes |
| No caller instance (static context) | FastService | No under `this(Client)` |
| Client | No target instance (static call) | No under `target(FastService)` |

To build real AOP tests:

1. Use a fixture with two different instance caller classes, one static caller, and two target classes related by inheritance.
2. Attach counting advice and bind objects if the engine supports it.
3. Trigger each caller-target pair through the same method with an appropriate signature.
4. Verify selected pairs run **exactly one** advice pass at the desired join point.
5. Verify unselected pairs run **zero** advice passes.
6. For execution, adjust expectations: the caller is no longer the execution's `this`; verify `this`/`target` are both the receiver.
7. Try calling the target directly outside the interceptor if using a proxy; explicitly assess behaviors that may bypass advice.
8. When multiple aspects match the same point, check precedence and recorded counts to avoid double counting.

You can log `thisJoinPoint` or equivalent join-point data to clearly see the point kind, signature, and object information; do not rely solely on method names since multiple callers/overloads/overrides may share a name.

## 20. Self-check and answers

**Q1.** In `Client.send()`, `Client` calls `FastService.execute()`. At the **call join point**, do `this(Client)` and `target(FastService)` both match?

**A:** Yes, if a `Client` instance is actually executing `send`, the receiver is a `FastService` instance, the weaver supports call join points, and all other conditions match.

**Q2.** For the same call, at the **execution join point** of `FastService.execute`, can `this(Client)` be used to find the `Client` caller?

**A:** Not in that way. `this` at execution represents the executing `FastService` instance; the caller must be observed at the call site or via another context mechanism.

**Q3.** A `FastService` object is held via a `Service service` variable. Can `target(FastService)` match?

**A:** Yes. Dynamic type checks are based on the actual receiver, not just the static type of the variable.

**Q4.** A `Service` A calls a `Service` B instance. Does `this(Service) && target(Service)` prove it is a self-call?

**A:** No. Both objects belong to `Service`, but they can have different identities.

**Q5.** Does `static void launch(Task task) { task.run(); }` have a `Task` target? Does it have a caller `this`?

**A:** The call `task.run()` has a `Task` receiver instance; the static method has no caller instance `this`.

**Q6.** Subclass `FastService` does not override `Service`'s `execute()`. Can `target(FastService)` be true at the execution of `Service.execute`'s body?

**A:** Yes, if the actual object is `FastService` and the `Service.execute` body's join point is woven. The method's declaring type and the target's runtime type differ.

**Q7.** Is a pointcut relying only on `within(Client)` equivalent to “runtime caller object is Client”?

**A:** No. `within` is based on the declared code region, whereas `this` checks the runtime object.

**Q8.** Why is testing advice logic alone not enough to prove AOP works?

**A:** That test does not verify whether the type condition matches, whether the join point is supported by the engine, whether weaving/interception is applied, and whether objects are bound correctly along the real execution path.

## 21. Summary diagram

~~~text
                     DATA OF A JOIN POINT
                     ┌─────────────────────┐
                     │ Kind: call/execution│
                     │ Signature           │
                     │ Lexical location    │
                     │ Runtime context     │
                     └──────────┬──────────┘
                                │
                 ┌──────────────┴──────────────┐
                 ▼                             ▼
          THIS OBJECT                    TARGET OBJECT
    currently executing object       object acted upon
                 │                             │
          this(Type)                       target(Type)
                 │                             │
                 └──────────────┬──────────────┘
                                │
                        &&, ||, !, ...
                                │
                        POINTCUT MATCHES?
                                │
                 ┌──────────────┴──────────────┐
                 No                           Yes
                 │                             │
           Do not run advice              Run advice
                 │                       at join point
                 └─────────────────────────────┘
~~~

**Remember three principles:**

1. At **method call**, `this` is the object executing the caller code and `target` is the receiver of the call.
2. At **method execution** of an instance method, `this` and `target` both bind to the object running the method; they **do not carry the prior caller's identity**.
3. Runtime-type pointcuts must be understood together with **join point kind, signature, weaving scope, and call path**. Only when all of these hold simultaneously can advice be applied as expected.

## References

- [AspectJ Programming Guide — The Dynamic Join Point Model](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html): explains method-call and method-execution join points, distinguishing `this`, `target`, `args`, and join point signatures.
- [AspectJ Programming Guide — Pointcuts](https://eclipse.dev/aspectj/doc/released/progguide/semantics-pointcuts.html): selection rules by object type, context binding, and logical combinations.
- [Java Language Specification, Java SE 17, §15.12](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.12): method invocation resolution, static types, dynamic dispatch, and Java method semantics.
