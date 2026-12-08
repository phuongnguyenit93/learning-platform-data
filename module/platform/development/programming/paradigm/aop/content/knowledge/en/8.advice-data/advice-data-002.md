# Receiving Arguments, Target Objects, and Executing Objects in AOP Advice

In **Aspect-Oriented Programming (AOP)**, advice often needs to know **which execution is taking place** and **what data is associated with that execution**. Logging, authorization checks, timing, distributed tracing, or auditing may all require reading the call's arguments, the object receiving the call, and the object executing the code at the intercepted location.

The three most easily confused sources of context are:

1. **Arguments / `args` – actual arguments:** the values passed into an invocation, in their corresponding positions and types.
2. **Target – target object:** the object toward which the operation is directed or on which it is invoked, if that join point kind has a target.
3. **This / executing object:** the object of the `this` context at the currently running program location; at a **method call join point**, this can be the object on the calling side rather than the target.

**These are not three names for the same object.** Specifically, at the call site `a.call(b)`, object `a` can be the *receiver/target* of the `call` method, while `b` is merely an **argument**; meanwhile, `this` inside the code issuing the call may be a third object. At a **method execution** point inside an instance method of the target, `this` normally refers to the object receiving the execution itself.

This lesson explains how to receive and bind these three kinds of data in advice, clarifies how they differ by **join point kind**, shows how they are used when selecting pointcuts, and outlines the limitations of AOP mechanisms. Specific expression names such as `this`, `target`, and `args` are used in the conceptual sense common to AOP models capable of exposing context; **not every tool supports the same syntax or the same set of join points**.

## 1. Join Point Context: Why Does Advice Need Data?

A **join point** is a defined point in the execution flow where an AOP model can intercept. A **pointcut** determines which points are selected. An **advice** is the behavior executed at the selected points. **Context binding/exposure** supplies the data of a join point occurrence to the advice.

Business example:

~~~java
receiptService.create("ORDER-7", 3);
~~~

This is **a call snippet**, assuming a `receiptService` object and a `create` method already exist. If an advice records receipt creation, it may need:

- **Signature/description:** method name `create`, declared parameter types.
- **Args values:** `"ORDER-7"` and `3` for this specific call.
- **Target:** the object actually receiving the receipt-creation operation.
- **Executing object / `this`:** the object to which the code executing at the join point belongs, **if that point has a `this` context**.
- **Post-execution data:** return value or exception, available only at appropriate advice timing/kinds.
- **Additional data:** correlation ID, authenticated identity, or transaction context if supplied by the program through a valid source.

An advice should not automatically treat an argument named `userId` as an authenticated identity. **Binding passes data; it does not automatically verify the trustworthiness of that data.**

## 2. Comparison Table: `args`, `target`, and `this`

| Component | Question to Answer | Example at a Method Call | Notes |
| --- | --- | --- | --- |
| **Arguments** | What values are passed this time? | `"ORDER-7"`, `3` | Can be empty, null, or boxed primitives |
| **Target** | Which object is the target receiving the call? | `receiptService` | May not exist at static points, constructors, or other join point kinds |
| **This / executing object** | Which object is executing the code at the join point? | `this` of the caller method issuing `receiptService.create(...)` | Can differ from target; in static context there is no `this` instance |

If the code is:

~~~java
class OrderController {
    private ReceiptService receiptService;

    void confirm() {
        receiptService.create("ORDER-7", 3);
    }
}
~~~

This is an **illustrative snippet within a class context**. At the **method call join point** of `receiptService.create` issued inside `confirm()`:

- **`this`** of the calling code can be the `OrderController` instance.
- **`target`** is the instance receiving the `ReceiptService.create` call.
- **`args`** are order code `"ORDER-7"` and quantity `3`.

However, at the **method execution join point** in the body of `ReceiptService.create`, if it is a normal instance method, **`this`** running the method body is normally that service object itself; that is, it can coincide with the execution's target object. The distinction must be tied to the **join point kind**, not just the method name.

### 2.1. This Is Runtime Data, Not Only a Static Signature

The declared types in the method may be:

~~~java
void create(CharSequence orderId, int copies);
~~~

Two calls `create("A", 1)` and `create("B", 5)` have the **same static signature** but different `args` values. If `ReceiptService` is an interface, a variable declared with the interface type can point to different runtime implementations.

Therefore, distinguish between:

- **Declared parameter types:** `CharSequence`, `int`.
- **Actual argument values:** `"A"`, `1` or `"B"`, `5`.
- **Actual argument runtime classes:** for example, the string argument may be `String`; a null argument has no runtime class.
- **Declared target type:** the type used in the signature or at the call site.
- **Target runtime type:** the actual object class at execution time, if there is a target.

A pointcut selecting by signature does not equal a pointcut selecting by runtime value or runtime object type.

## 3. Receiving Arguments in Advice

### 3.1. Conceptual Approaches

An AOP system may allow advice to receive:

1. **The entire argument list** as an array/sequence.
2. **Specific arguments bound by position, name, or type**, depending on the mechanism.
3. **Signature information** such as method name and declared types.
4. **Result/exception context** in appropriate post-execution advice kinds.

Pseudocode not tied to a specific AOP language:

~~~text
pointcut: execution of ReceiptService.create(...)
bind:     orderId = args[0]
          copies  = args[1]

before advice:
    record("create", orderId, copies)
~~~

The selector here describes where the advice runs. Binding `args[0]` and `args[1]` lets the advice know the **values of the current invocation**, not fixed values from when the pointcut was declared.

If an AOP model supports dynamic type patterns on parameters, the pointcut can also use **runtime types of `args`** to decide whether to match. That differs from binding data for advice: **reading an argument does not automatically mean filtering by that argument**.

### 3.2. Do Not Assume `args` Always Has the Expected Length and Order

If a broad pointcut selects different overloads:

~~~java
void process(String id);
void process(String id, int priority);
~~~

These are declarative snippets. For the first overload, `args[1]` does not exist. An advice reading index 1 without checking the signature or length can throw an error. You must select the exact signature or inspect arguments safely.

In addition:

- Zero-parameter methods have an empty `args` list.
- Reference-type parameters can be `null`.
- Primitive parameters may appear in wrapper form (`int` as `Integer`) in reflection/proxy APIs.
- With Java varargs, `String...` is typically **a single array parameter** in the bytecode signature; do not assume each vararg element corresponds to an independent slot in the advice's `args` array.
- Generics undergoing **type erasure** can make descriptor types differ from source-level generic types.
- Some mechanisms pass a copy of the argument array; whether mutating that array propagates to the real call **depends on the continuation/binding contract**.

### 3.3. Reading Differs from Modifying Arguments

An observation-only advice should generally read `args` without modifying them. To replace parameters before continuing, you need **around advice + proceed with replacement arguments** if supported by the model, and you must preserve contracts for types, order, validity, and side effects.

Pseudocode:

~~~text
around(context, proceed):
    original = context.args
    if allowedToNormalize(original):
        transformed = normalize(original)
        return proceed(transformed)
    return proceed(original)
~~~

**Do not assume** modifying an `Object[]` inside a handler or context causes the real call to receive the modified arguments. Nor should you assume every AOP runtime allows replacing arguments or calling `proceed` multiple times. These are capabilities that must be verified.

### 3.4. Avoid Data Leakage

Passing `args` to logging advice introduces a new data boundary. Do not blindly print all parameters or call `toString()` on objects:

- Passwords, tokens, secrets, payment details, and personal data can be exposed.
- `toString()` may have side effects, throw exceptions, or inadvertently traverse large/cyclic structures.
- Mutable objects may change between the time advice records them and when asynchronous processing runs.
- If retaining references to `args` longer than the call's lifetime, consider ownership, snapshots, and cleanup to avoid data leaks.

A safer approach is to **pick only the fields needed for observation, redact sensitive data, and log correlation IDs and statuses**, rather than logging the entire payload.

## 4. Target: Who Is the Target Object?

The **target** of an instance method-call join point is typically the object toward which the call is directed. However, a program can involve multiple objects:

~~~java
controller.submit(service, order);
~~~

At the `submit` call:

- The target of **`submit`** is `controller`.
- `service` and `order` are **arguments** of the `submit` call, not the target of `submit`.
- If `submit` internally invokes `service.save(order)`, then at the **`save`** call the target is `service`, and `args` contains `order`.

An object appearing in the parameter list does **not** make it the target of that same join point.

### 4.1. Static Target Type vs. Actual Type

~~~java
Service service = new SpecialService();
service.execute("A");
~~~

If `Service` is an interface and `SpecialService` is an implementation, the **declared type** of the `service` variable is `Service`, while the **runtime class** of the target is `SpecialService`.

A pointcut based on the signature's declared type may match differently from a pointcut checking the runtime target. If you want to select all implementations of an interface, a subtype/instance relation pattern (when supported) has a different meaning from an **exact class equality** condition.

### 4.2. Proxies and Decorators: "Which Object Is the Target?"

In a system with **proxies**, the caller may hold a proxy that forwards to the original business object. At that point, distinguish between:

- **Proxy/receiver at the boundary:** the object the caller actually invokes.
- **Underlying target:** the business object to which the wrapper forwards.
- **Method signature received by the handler:** may be declared by an interface.
- **Object executing the business method body:** the concrete instance of the implementation class.

In a **proxy invocation handler**, the `proxy` parameter is not necessarily the original `target`. If advice wants to inspect annotations or the class of the business implementation, reading `proxy.getClass()` can yield a different result from `target.getClass()`.

More importantly, **there is no universal rule** forcing every AOP tool to assign the word "target" to the same object when multiple wrappers exist. You must read the context definition for the specific join point kind and weaving technique in use.

### 4.3. Target Does Not Always Exist

A join point may not be tied to a specific instance object:

- `static` methods: there is no receiver instance in the instance-call sense.
- Certain object initialization points: the object might not yet exist in phases prior to creation.
- Certain exception-handling events or static accesses: target context depends on the model.
- Some weaving techniques expose only signatures and parameters, with no target object available.

Never call `target.getClass()` when `target` could be `null`. How `null` is interpreted in pointcut expressions also depends on the specific AOP language.

## 5. `this`: The Executing Object and the Difference Between `call` and `execution`

In Java, the `this` keyword inside an **instance method** body refers to the object executing that method. However, when using `this` in an AOP pointcut, you must ask **whether the join point is `call` or `execution`**.

### 5.1. At a Method-Call Join Point

Example:

~~~java
class Controller {
    private final Service service;

    Controller(Service service) {
        this.service = service;
    }

    void submit() {
        service.execute("A");
    }
}
~~~

This is illustrative code, assuming `Service` is declared elsewhere.

At the call site `service.execute("A")` **inside** `Controller.submit()`:

- **`this` of the code executing at the call site** is the `Controller` instance.
- **`target` of the `execute` call** is the instance referenced by `service`.
- **`args`** contains `"A"`.

If an AOP model exposes both `this` and `target` at a method-call join point, those two values are often **two different objects**. That is why the term "executing object" must not be automatically equated with the "called" object.

### 5.2. At a Method-Execution Join Point

When the body of `ServiceImpl.execute` runs:

~~~java
class ServiceImpl implements Service {
    @Override
    public void execute(String id) {
        System.out.println(this.getClass().getSimpleName());
    }
}
~~~

This is illustrative code, assuming the `Service` interface exists.

At the **execution of an instance method**, `this` of the method body is the `ServiceImpl` object currently executing. The execution's target, if the model supports that concept, is normally also the object running the method body. When invoked through a proxy or code-generation tool, how `this` and `target` are modeled must be checked against the specific contract; do not extrapolate from a `proxy` variable in a handler to all execution join points.

### 5.3. At Static Methods and Static Contexts

~~~java
static void refreshAll() {
    // There is no instance `this` in a static method body.
}
~~~

Because there is no instance `this`, a pointcut condition requiring an executing-`this` object may fail to match or be invalid for this point, depending on the model. Do not substitute a `Class` object in place of an instance target without an explicit definition.

### 5.4. Comparison Table

| Point Kind | `this` / Executing Object | Target | Args |
| --- | --- | --- | --- |
| Calling an instance method from another instance method body | Caller instance at the site issuing the call | Instance receiving the call | Arguments passed to the call |
| Executing an instance method body | Instance running the method body | Normally the same instance, if exposed | Parameters of the execution |
| Calling an instance method from a static context | No caller-instance `this` | Instance receiving the call | Arguments |
| Calling a static method | No receiver instance in the instance-target sense | Model-dependent, usually no instance target | Arguments of the static method |
| Proxy invocation handler | Do not mechanically infer from `proxy` | Business object held by the handler may differ from the proxy | Arguments received by the handler |

The table describes **conceptual semantics**. Not every platform defines every row as a join point kind that can have advice woven onto it.

## 6. Context Binding into Advice and Its Relationship to Pointcuts

There are two independent responsibilities:

1. **Pointcut selection:** deciding **which point/call** matches.
2. **Context binding:** deciding **which values** are passed into the advice after matching.

Some pointcut models can both filter by runtime type and bind data. Pseudocode:

~~~text
structuralCondition = method execution of process(...)
runtimeCondition    = target is instance of SpecialService
argumentCondition   = amount > 0

pointcut = structuralCondition
           AND runtimeCondition
           AND argumentCondition

advice receives (target, amount, invocationInfo)
~~~

This is not a specific library syntax; the selection part determines the affected set of points, while the binding part supplies concrete information for each execution.

For example, a timing advice **does not need to filter by value**, yet can still bind the method name to name a metric. Conversely, a pointcut that only matches arguments of a particular runtime type needs to evaluate a dynamic condition without forcing the advice to log the contents of that argument.

### 6.1. When Should You Select by `target`, `this`, or `args`?

- To observe **all operations on a group of target classes**: think of `target` and the corresponding structural scope.
- To observe **points originating from a group of callers**: consider `this` at an appropriate **`call`** kind; verify which call join points are actually supported.
- To measure or audit **by request data**: use `args` or bound context, while filtering/transforming safely.
- To apply behavior at a **declared method** on a specific interface or class: prefer signature/declaring-type concepts; do not replace them with runtime types when the requirement is static.
- For **authorization checks**: select all points needing protection, then check the authenticated identity and resource in policy; do not match only calls that are already authorized, which would let unauthorized calls skip the check.

## 7. Standalone Java 17 Example: Proxy, Target, Caller, and Args

To make boundaries clear, the example below uses a **Java dynamic proxy**. It shows how an interception layer **via an interface** receives `Method`, target, and args. This **is not a general AOP system**: the proxy layer does not automatically expose the caller's `this`, and caller observation lines are printed directly inside the caller method to clarify the executing object at the call site.

Save the file `AdviceContextDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class AdviceContextDemo {
    interface Task {
        String run(String id, int attempts);
    }

    static final class TaskImpl implements Task {
        @Override
        public String run(String id, int attempts) {
            System.out.println("BODY this="
                    + getClass().getSimpleName()
                    + " id=" + id + " attempts=" + attempts);
            return id + ":" + attempts;
        }
    }

    static final class Caller {
        private final Task task;

        Caller(Task task) {
            this.task = task;
        }

        String invoke(String id, int attempts) {
            System.out.println("CALLER this="
                    + getClass().getSimpleName());
            return task.run(id, attempts);
        }
    }

    static Object invokeTarget(Task target, Method method, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException ex) {
            throw ex.getCause();
        }
    }

    static Task weave(Task target) {
        return (Task) Proxy.newProxyInstance(
                Task.class.getClassLoader(),
                new Class<?>[] { Task.class },
                (proxy, method, args) -> {
                    Object[] actualArgs =
                            args == null ? new Object[0] : args.clone();

                    System.out.println("ADVICE methodDeclared="
                            + method.getDeclaringClass().getSimpleName());
                    System.out.println("ADVICE target="
                            + target.getClass().getSimpleName()
                            + " proxyIsTarget=" + (proxy == target));
                    System.out.println("ADVICE args="
                            + actualArgs[0] + "," + actualArgs[1]);

                    return invokeTarget(target, method, actualArgs);
                });
    }

    public static void main(String[] args) {
        TaskImpl original = new TaskImpl();
        Task task = weave(original);
        Caller caller = new Caller(task);

        System.out.println("RESULT " + caller.invoke("alpha", 2));
        System.out.println("DIRECT");
        System.out.println("RESULT " + original.run("beta", 1));
    }
}
~~~

Run on JDK 17+:

~~~bash
javac AdviceContextDemo.java
java AdviceContextDemo
~~~

Deterministic stdout of the program:

~~~text
CALLER this=Caller
ADVICE methodDeclared=Task
ADVICE target=TaskImpl proxyIsTarget=false
ADVICE args=alpha,2
BODY this=TaskImpl id=alpha attempts=2
RESULT alpha:2
DIRECT
BODY this=TaskImpl id=beta attempts=1
RESULT beta:1
~~~

### 7.1. Reading Line by Line

**`CALLER this=Caller`**: inside the body of `Caller.invoke`, `this` is the `Caller` instance. This is how the Java program **explicitly prints `this` at the call site**; a dynamic proxy does not automatically receive the `Caller` object via a `this` parameter of the handler.

**`ADVICE methodDeclared=Task`**: the handler receives the `Method` declared on the `Task` interface. `Method.getDeclaringClass()` only tells you about the declaration of `Method`, not the runtime class of the target.

**`ADVICE target=TaskImpl proxyIsTarget=false`**: the handler holds the business object `TaskImpl`; the `proxy` variable is a different representative object. In this example, `target` is identified **explicitly by the handler's closure**, not inferred from the proxy class name.

**`ADVICE args=alpha,2`**: the exact arguments of the proxy call consist of the string `"alpha"` and integer `2`. Because Reflection/Proxy represents primitives via wrappers inside `Object[]`, the value 2 corresponds to an `Integer` here.

**`BODY this=TaskImpl...`**: when `TaskImpl.run` executes, `this` of the method body is the `TaskImpl` object itself.

**`DIRECT` branch**: the direct call `original.run` does not pass through the proxy, so there are no `ADVICE` lines; that illustrates the **coverage of the interception mechanism**, not that direct calls lack arguments or a target.

This example does not define syntax for `this`/`target`/`args` pointcuts across all AOP models. It simply illustrates the three forms of information using a runnable Java program.

### 7.2. What Changes When There Are Multiple Proxies?

If one proxy wraps another proxy, the "object receiving the call" at each boundary can be a different proxy. An outer advice may see the runtime type of the next proxy; an advice closer to the business logic may see the original target. **There is no single universal target object independent of interception position.**

Therefore, when testing, specify clearly:

- Which call point was instrumented?
- Which code block does `this` belong to?
- Which boundary's receiver does `target` refer to in the tool's contract?
- Are `args` the parameters before or after an outer advice transformed them?
- When forwarding, are return values and exceptions preserved according to contract?

## 8. Receiving Context in Before, After, and Around Advice

Not all data can be read at every moment.

| Advice Form | Data That May Be Needed | Data/Capabilities to Watch Out For |
| --- | --- | --- |
| Before | Method signature, `target`/`this`, `args` before execution | Return result of the execution does not exist yet |
| After returning | Join point data and success result if exposed by the mechanism | Does not run on the error branch in the after-success sense |
| After throwing | Join point data and exception if exposed | No success result; must propagate the error when required |
| After / finally | Common data and appropriate completion status | Can run on both success and failure; cleanup must be safe |
| Around | Context, `args`, `proceed` continuation, result or exception | May block, transform, or re-invoke multiple times if supported |

**Around advice** generally has stronger influence: it can choose **not to proceed** and return a cached value or throw an error. In that case, an inner advice may never execute, and the returned result might not originate from the business body. Conversely, calling `proceed()` may trigger additional inner advice before reaching the real target method.

When analyzing context, remember that **a target object provided by an API does not prove the original method body actually ran**; another around advice may have short-circuited.

## 9. Tricky Edge Cases

### 9.1. `this` Inside Advice Is Not Automatically `this` at the Join Point

Inside **the code of an aspect/advice**, the Java language `this` (if the advice is an instance method on an aspect object) may point to the **aspect instance**. It does not naturally become `this` of the business class.

If a pointcut language has an expression exposing **`this` of the join point**, that is a **bound context value** per the AOP contract, distinct from the syntactic `this` keyword inside the advice's Java body.

### 9.2. Static Methods and Having No Receiver

With `Math.abs(-3)` or a custom static method, there is no receiver instance as a target like an instance call. Even if there is a `Class` object describing the class containing the method, it **is not automatically a target object of the static call** in the same sense.

### 9.3. Constructors and Object Initialization

For constructors, the question "when does the target object exist?" depends on the phase: **before creation, during initialization, after initialization**. Some AOP models have separate constructor call/execution/initialization join points. Do not mechanically apply normal instance method-execution rules to every initialization phase.

### 9.4. Generics, Overloads, Bridge Methods, and Synthetic Methods

A pointcut based on the signature `process(String)` can differ from a pointcut selecting `process(Object)`. With Java generics, the compiler may generate a **bridge method** after type erasure. Reflection can see both the bridge and the specialized method, but **you cannot assume** an AOP engine will expose two execution join points or always run advice twice.

Runtime `args` for `String` remain actual string values; generic type information like `List<String>` typically does not create a distinct runtime class for matching. Distinguish between **types in the signature**, **runtime classes of arguments**, and **the platform's join point catalog**.

### 9.5. Self-Invocation and Call Paths Bypassing Proxies

If a business method calls another method on `this` inside the original object, that call **may not pass through the outer proxy**. Advice installed on the proxy may therefore miss the internal call. With bytecode weaving techniques, however, the corresponding execution point may still be observed.

This emphasizes that **correct context does not replace correct interception scope**. You may know the right target yet still see no advice run because the call path did not pass through an instrumented location.

### 9.6. Control Flow, Threads, and Asynchronous Tasks

An advice at a synchronous point can read `target` and `args` while the call is live. If work continues on another thread or task, do not assume thread-bound context values propagate there automatically. You must define how correlation IDs, identity, and permitted data are carried across asynchronous boundaries.

Retaining a reference to `target` or `args` in a logging queue can extend object lifetimes and leak data. For tracing systems, convert data into a minimal, immutable, and properly scoped event structure.

## 10. Security and Correctness When Using Context

### 10.1. Having the Right Target Does Not Prove Authorization

Checking `target instanceof SensitiveService` only identifies the object kind. It **does not authenticate the user**, does not determine whether they have permission to access a specific resource, and does not block call paths outside the advice scope.

For mandatory policies, you must select all points needing protection, verify the authenticated principal and actual resource, block before side effects occur, and verify all entry paths. Do not place "user already has permission" inside the pointcut condition and accidentally allow unauthorized calls to **bypass the checking advice**.

### 10.2. Arguments Can Be Mutated During Processing

If a mutable parameter object is passed across layers, one advice may read its state before business logic mutates it, or after another advice has changed it. To log state as it arrived with the request, determine when to take a snapshot and choose an appropriate copying strategy.

`args.clone()` creates only a **shallow copy of the array**. It does not clone objects inside, does not protect against mutating data, and does not solve access control.

### 10.3. Choosing Safe Data Fields

Log records should prefer:

- Required operation name or signature.
- Non-sensitive, properly managed correlation ID / trace ID.
- Success/error status classification codes.
- Parameters that have been allowlisted, normalized, or masked for sensitive values.
- Only authenticated identities from trusted sources, with an appropriate retention scope.

Do not let advice blindly call `toString()` on every `target`/`args`. Sometimes this behavior is expensive, recursive, or causes side effects.

## 11. Testing Bindings and Pointcut Scope

A good test matrix must verify both **selected points** and **bound values**.

| Case | Args | Target | `this` / Executing Object | What to Verify |
| --- | --- | --- | --- | --- |
| Calling instance method from another instance | Exact order and values | Object receiving the call | Caller object at call point | Do not equate caller with receiver |
| Execution of instance method | Parameters of the run | Executing object per model definition | Usually same object inside instance method body | Distinguish call/execution |
| Calling from static context | Still has args | Target instance if instance method | No caller `this` | Do not assume `this` is non-null |
| Static method | Args per signature | No normal instance target | No executing instance | Do not call `getClass()` on null |
| Call via proxy | Args received by handler | Proxy or original target depending on boundary | Caller does not automatically appear in handler | Distinguish `proxy` and `target` |
| Direct call on original object | Has args and target | Real object | Depends on call site | Proxy advice may not run |
| Args containing null | One null element | Target unchanged | Unrelated | Do not try to get runtime class of null |
| Overload/generic | Signature may differ | Depends on call | Depends on point | Bind correct `args` array and types |
| Multiple advice | May already be transformed before inner layer | Each layer sees its boundary | Depends on call/execution | Do not assume all see identical context |
| Handoff to another task | May need explicit passing | May pass only ID instead of object | Thread context may change | No data leaks or prolonged references |

When using an actual AOP framework/tool, test specifically:

1. Does it support **call join points**, **execution join points**, or only one kind?
2. How does it define `this`, `target`, and `args` for each kind?
3. Is the bound signature taken from the interface, declaring class, or executing method?
4. Can it bind **argument values**, or only read signature metadata?
5. Can it **replace `args`** on `proceed`, and if so, how is the mapping handled?
6. Are there points with no `target` or no `this`?
7. Do proxies, self-invocation, bridge methods, and async change the scope?
8. Does advice preserve results, exceptions, and business invariants?

## 12. Common Misconceptions

**Mistake 1: Treating `args` as declared parameter types.** `args` are the actual values of an execution; the method signature describes the static parameter types. Two calls to the same method can have different `args`.

**Mistake 2: Treating `target` as an arbitrary parameter.** An object may be passed in as a `service` parameter while the target of the current call is `controller`. `target` is determined solely by the **join point under consideration**.

**Mistake 3: Assuming `this` and `target` are always identical.** At a method call from another instance, `this` may be the caller and `target` the receiver. At normal method execution, they may coincide. You must know the point kind.

**Mistake 4: Treating `this` in the advice body as the business `this`.** The Java keyword inside advice code may refer to the aspect instance. The join point's `this` context must be exposed/bound explicitly.

**Mistake 5: Treating the proxy as the business object itself.** The proxy's runtime class may differ from the target. The `Method` supplied by the proxy may also belong to the interface.

**Mistake 6: Assuming matching `args` automatically matches the pointcut.** Binding does not equal selection. A pointcut needs explicit selection conditions, and the weaving mechanism must actually observe the point.

**Mistake 7: Assuming a static method has a target object like an instance method.** A static call has no receiver instance in the usual sense.

**Mistake 8: Assuming modifying the `args` array modifies the real invocation.** That capability must be defined by the platform; mutating a copied array does not automatically change data at the target.

**Mistake 9: Printing all of `target` and `args` for debugging.** This can cause information leaks, oversized logs, `toString()` side effects, and object lifetime leaks.

**Mistake 10: Seeing advice run through a proxy and assuming all other call paths also receive advice.** Direct calls and self-invocations can bypass the proxy.

## 13. Practice Scenarios

Suppose we have:

~~~java
class Controller {
    private final Service service;

    Controller(Service service) {
        this.service = service;
    }

    void submit(String id) {
        service.save(id);
    }
}
~~~

This is an **illustrative snippet**, assuming `Service` has an instance method `save(String)`.

**Question 1.** At the **call** point of `service.save(id)`, what is `this`?

**Answer:** if this is an instance method call join point where the model exposes `this`, it is the `Controller` object running `submit`.

**Question 2.** At the **call** point, what is `target`?

**Answer:** the object receiving the `save` call, i.e., the object referenced by `service` (which may be a proxy at the caller boundary).

**Question 3.** What does `args` contain?

**Answer:** the current value of variable `id` passed to `save`, matching the call's signature.

**Question 4.** At the **execution** of the body of `ServiceImpl.save`, what is `this`?

**Answer:** the `ServiceImpl` object executing the instance method body, if the mechanism exposes that point.

**Question 5.** If `id == null`, can we call `id.getClass()` to match the runtime type?

**Answer:** no; `null` has no runtime class. You may still have the declared type information `String` in the signature.

**Question 6.** If `service` points to a proxy and the handler holds `ServiceImpl`, is `proxy.getClass()` guaranteed to be `ServiceImpl.class`?

**Answer:** no. Those are two distinct objects in a typical proxy setup.

**Question 7.** If `ServiceImpl.save` calls `this.audit(id)` in its method body, is advice present only on the proxy guaranteed to see this `audit` call?

**Answer:** no. Internal self-calls may not pass through the proxy. You must inspect the actual interception mechanism.

## 14. Summary

To receive the right data in advice, always answer **four questions**:

1. **Which join point kind am I at?** `call`, `execution`, or another kind supported by the model?
2. **Which invocation do the `args` belong to?** The actual values, order, nullability, and data types of this specific execution?
3. **Which object is `target`?** The receiver at which boundary—proxy or original business target?
4. **Which object is `this`?** The object executing the code at the join point—potentially the caller at a call join point or the business object at an execution join point?

**Conclusion:** `args` answers **"what was passed?"**; `target` answers **"which object is the operation directed toward?"**; `this` answers **"whose code is executing at this point?"**. When an advice distinguishes these three context sources, logging, tracing, pointcut selection, and behavioral control become accurate, without confusing interfaces, proxies, target objects, and callers.
