# Binding Context Variables for Advice in AOP

When a pointcut selects join points, advice typically needs to know **which point is running, who the involved objects are, which arguments were passed, and what the result or error is**. For example, advice auditing a shipping operation needs the order ID and quantity from the current call; measurement advice must distinguish successful runs from thrown exceptions. **Context binding** is how facts present at a join point are connected to **named, typed parameters** that advice can use.

Main idea: **pointcuts decide the set of selected points; binding passes data from a selected point into advice**. They are closely related yet not identical. A pointcut naming only a method can select the right location without supplying needed arguments; conversely, binding types/arguments can simultaneously narrow the matching condition. Binding models and syntax depend on the AOP technology, join point kind, and weaving mechanism. Not every AOP system supports every kind of context.

This lesson focuses on general AOP thinking, with a Java 17 example simulating passing data into advice through an interface call interceptor alongside illustrative notation specific to one pointcut language.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **context data**, **bound variables**, **advice parameters**, and **pointcut filter conditions**.
2. List commonly bindable facts: arguments, currently executing object, target object, join point, metadata, return value, exceptions, annotations, or control-flow state when supported by the model.
3. Explain how variable names and types map from pointcut to advice, avoiding mistakes with ordering, overloads, and runtime types.
4. State **when** data is available: before the call, after success, upon failure, or around the operation.
5. Design read-only observational advice that preserves results/exceptions; understand risks of mutating arguments or proceeding multiple times.
6. Distinguish context binding from sharing context via static fields, `ThreadLocal`, or global state.
7. Test binding across cases including `null`, primitives/boxing, overloads, errors, multithreading, and paths bypassing the AOP mechanism.

## 2. Viewing the problem through an example

Suppose an application has a method:

```java
Receipt submit(String orderId, int quantity)
```

This is an **illustrative signature**, not standalone compilable code. An activity-recording policy needs several facts:

- **Order ID** to link the record to the business operation.
- **Quantity** to apply sampling rules or record statistical metrics, when appropriate.
- **Executing method** to distinguish `submit` from `cancel`.
- **Execution target** to know which component handles it.
- **Result or error** to classify operation status.

If advice uses a variable `orderId` holding the first argument and `quantity` holding the second, we have **bound** two join-point facts to two local advice parameters. When the next call is `submit("O-2", 3)`, values passed to advice must belong to the new call without picking up stale data from the prior call.

### 2.1. Conceptual flow

```text
Call submit("O-2", 3)
             |
             v
[Join point selected by pointcut]
             |
             +-- Method: submit(String, int)
             +-- Argument 0: "O-2"
             +-- Argument 1: 3
             +-- Target object: OrderService instance
             |
             v
[Bind context -> advice parameters]
             |
             +-- orderId  = "O-2"  (String)
             +-- quantity = 3      (int)
             +-- method   = metadata about the join point
             |
             v
[Advice uses bound values]
             |
             v
[Proceed with main operation / handle result or error]
```

The model above assumes the active mechanism **can supply** the corresponding data. An interceptor having only the method name without argument values will not naturally expose enough facts for binding.

### 2.2. Four components to keep separate

| Concept | Role | Example |
| --- | --- | --- |
| **Join point** | Point in execution flow where interception can occur | An execution of `submit(String,int)` |
| **Pointcut** | Rule selecting eligible join points | `submit` operations on the order component |
| **Binding** | Mapping facts at the selected point into named, typed variables | `orderId` receives the first argument |
| **Advice** | Behavior using the bound facts | Print metrics, record outcome |

A pointcut can use a condition “first argument must be an object of type X” both to **filter** and to **bind the value**; yet that condition must be understood according to the technology's actual semantics (static signature match vs. runtime object type check).

## 3. Common kinds of context data

AOP technologies differ in what they support. This table lists **common capabilities**, not a promise that any single weaver provides all of them.

| Fact | Meaning | Points to note |
| --- | --- | --- |
| **Arguments** | Values passed into the call/execution point | May be `null`, boxed primitives, or mutable objects |
| **Join point signature** | Name, declaring type, parameter list, join point kind | Static metadata differs from per-run argument values |
| **Current context / this** | Object associated with the join point on the current execution context side | Not necessarily the same as the target object |
| **Target** | Object receiving/performing the main operation, if the join point has a target | Not every join point has a target |
| **Return value** | Completion value on success | Absent on error paths; `void` has no useful return value |
| **Thrown exception** | Exception from a failing execution path | Absent on success paths |
| **Annotation/metadata** | Markers on classes/methods/parameters depending on model | Must know whether metadata lives on interface, implementation, or elsewhere |
| **Control-flow context** | Whether execution lies inside another point's call flow, if supported | May add cost; does not cross async boundaries automatically |
| **Execution data** | Timestamps, correlation IDs, tracing info passed externally | Not necessarily built-in pointcut facts |

Distinguish two data sources:

- **Join point context supplied by the AOP mechanism:** e.g., arguments, method, target, and results.
- **Application context supplied or looked up by the programmer:** e.g., authenticated user identity, transaction ID, trace ID. These do not naturally appear at every join point.

## 4. Argument binding

Arguments are the most common and intuitive case. For an operation:

```java
void transfer(String from, String to, long amount)
```

Advice may need `from`, `to`, and `amount`. A binding-capable mechanism maps each fact into an advice parameter variable.

### 4.1. Mapping by count, position, and type

If advice expects:

```text
audit(String source, String destination, long amount)
```

binding must clearly associate `source` with the first parameter, `destination` with the second, and `amount` with the third. You cannot rely on the **names** `source` or `destination` to infer parameter positions in the target method automatically.

One way to view it:

```text
Target:  transfer( String from, String to, long amount )
Index:             [0]          [1]         [2]
Binding:           |            |           |
Advice:  audit( String source, String dest, long amount )
```

Each pointcut system has different syntax for expressing that mapping. Some require declaring parameters on a named pointcut and forwarding them to advice; others supply an argument array for advice to read and cast. Either way, **swapping positions can introduce business bugs the compiler will not catch** when two positions share the same type.

### 4.2. Declared type vs. runtime value type

Consider two overloads:

```java
void accept(String value);
void accept(Object value);
```

The call `accept((Object) "ABC")` selects the `accept(Object)` overload even though the runtime value is `String`. A pointcut selecting **declared signature `accept(String)`** does not match this call. Conversely, a condition on **runtime argument type `String`** can match, depending on the pointcut language.

If the goal is selecting the exact overload, use an appropriate signature condition. If the goal is “any call whose first argument is a String object”, a runtime condition may be needed. These two requirements are not equivalent.

### 4.3. `null` and type checks

A runtime type check like `arg instanceof String` returns `false` when `arg == null`. Thus, binding `null` data cannot be treated as a valid runtime `String` object under `instanceof`.

On the Java side, `accept(null)` on the `String`/`Object` overload pair selects `String` as more specific; however, with two overloads `accept(String)` and `accept(Integer)`, `accept(null)` is ambiguous without a cast. Distinguishing **compiler overload selection** from **runtime binding conditions** avoids false inferences.

### 4.4. Primitives, boxing, and varargs

A method takes `int count`, yet dynamic reflection APIs like `Method.invoke` or `Object[]` arrays represent the `int` value as an `Integer` object. This **boxing** does not alter the declared signature: `run(int)` and `run(Integer)` remain two distinct overloads.

Varargs like `log(String... messages)` are declared at bytecode level as a `String[]` parameter. A source call `log("a", "b")` does not mean advice receives two separate parameters at the runtime signature level. When binding, check whether the mechanism presents arguments per the **declared method** or the **caller's call expression**.

### 4.5. Arrays, mutable objects, and snapshots

If advice receives `List<Item>` or a mutable object, it typically receives a **reference to the object**, not automatically an immutable copy. The caller or another thread may mutate the object while advice uses it.

If state must be recorded for auditing, decide which data to snapshot, how to strip sensitive info, and when to take the snapshot. Binding a variable to an object **does not guarantee the data stays unchanged** until the audit record is processed.

## 5. Binding `this`, `target`, and join point metadata

Sometimes arguments alone do not distinguish context. An aspect wants the handling component or join point name.

### 5.1. `this` and `target` are not necessarily identical

In AOP models distinguishing the two concepts:

- **`this`** attaches to the object on the currently executing context side of the join point, depending on join point kind.
- **`target`** attaches to the object receiving the main operation the join point represents, if one exists.

At a normal instance method execution inside the target object, both objects may coincide. At a **method call** point, the caller-side object and receiving object can differ. Proxy-based AOP models may define distinct semantics between proxy and target.

For example, code inside `Checkout` calling `gateway.charge(...)`:

```text
checkout.perform()
    |
    +-- calls ---> paymentGateway.charge(...)
         ^
         |
       call point has caller-side code context,
       while target is the object receiving the call
```

Do not assume `this` is always the proxy or always the target across all technologies, join point kinds, and method types. Static join points may also lack a receiver object suitable for binding.

### 5.2. Static metadata differs from per-call data

**Static** info such as method name, declaring type, parameter count, or code location is typically described by join point metadata. **Dynamic** info such as order ID, quantity value, or target instance arises per execution.

Binding a `Method`, a signature descriptor, or a `JoinPoint` object (where supported) gives advice access to metadata. However, *metadata presence* does not prove **the interception path actually ran** or that type mappings from pointcut to parameters are valid.

### 5.3. Distinguishing object state from call context

If advice needs an item category name, consider binding the **call's parameter** rather than forcing advice to invoke extra getters on the target. A getter can trigger side effects, produce new join points, or read state just modified by another thread.

Use the data supplied by the pointcut when sufficient; query extra data only when the context contract requires it and recursion, concurrency, and security have been accounted for.

## 6. Binding result and error data

Bindable data **depends on the invocation phase**. Do not assume a result exists before calling the target, or that a failing operation has a successful return value.

| Advice phase | Data typically available | Data absent/unavailable |
| --- | --- | --- |
| **Before** | Arguments, target, signature, relevant metadata | Return value of an execution that has not happened yet |
| **After returning** | Arguments and **successful completion value** | Exception from a failure path |
| **After throwing** | Arguments and **thrown exception** | Successful return value |
| **After/finally** | Certain metadata and context data, depending on tool capability | Does not by default provide both return and error at once |
| **Around** | Data before proceeding, and result/error after `proceed` if execution continues | Result does not exist if target is skipped or not yet run |

### 6.1. Binding return values

Advice running after `lookup(id)` returns may need the result's type to log status or measure size. Points to determine:

- Does advice receive the **return value under a specific static type** or a general type?
- If the result is `null`, does a runtime-type binding condition still match?
- For `void` methods, how does the mechanism represent successful completion?
- With generics, are runtime types affected by erasure?

In many technologies, successful-result binding is declared separately from argument binding. Do not treat everything in `args` as also present in `result`.

### 6.2. Binding exceptions

Advice on an error branch needs the original error object. When reflection uses `Method.invoke`, exceptions thrown by the target method are typically wrapped in `InvocationTargetException`; to inspect/rethrow the target error, unwrap `getCause()` properly.

Purely observational advice should **not swallow exceptions**, convert them into successful outcomes, or synthesize a different error purely from logging. If a policy truly requires translating errors, that is an intentional semantic change and must be tested.

### 6.3. `finally` and results

A `finally` block in Java runs whether the call succeeds or fails (barring abnormal cases like process termination). It is suitable for logging completion or cleaning up state. Yet `finally` does not mean **a return value is always present**; values computed on the success path differ from error facts on the failure path.

Also avoid throwing new errors inside `finally` that overwrite the original business exception. Aspects meant purely for observation should minimize the chance of errors during cleanup.

## 7. Binding in named pointcuts and advice calls

Many AOP languages allow declaring **parameterized pointcuts**. The pointcut author describes facts extracted from a join point and declares parameters to forward to advice for reuse.

The general model looks like this:

```text
pointcut submitOrder(orderCode, quantity):
    select execution of submit(String, int)
    AND bind argument 0 -> orderCode
    AND bind argument 1 -> quantity

before(orderCode, quantity):
    applies at submitOrder(orderCode, quantity)
    use orderCode, quantity in advice body
```

This is **conceptual pseudocode**, not Java syntax or syntax of every AOP language.

### 7.1. AspectJ notation example to recognize real syntax

AspectJ is an AOP language/tool for Java with pointcut expressions like `execution`, `args`, `this`, and `target`. The following example is an **illustrative aspect specific to that technology** and cannot be compiled directly with `javac`:

```java
public aspect SubmitAuditAspect {
    pointcut selectedSubmit(String code, int count):
        execution(* example.order.OrderService.submit(String, int))
        && args(code, count);

    before(String code, int count): selectedSubmit(code, count) {
        System.out.println("order=" + code + ", count=" + count);
    }
}
```

**Reading each part:**

1. `execution(* example.order.OrderService.submit(String, int))` selects the **execution join point kind** with the desired signature matching the pattern.
2. `args(code, count)` instructs the mechanism to bind **arguments** at the selected point into the two corresponding variables, by type and position.
3. `selectedSubmit(String code, int count)` exposes two parameters on the **named pointcut** so advice can reuse it.
4. `before(String code, int count): selectedSubmit(code, count)` declares variables in **advice scope** usable within its body.

In regular Java source, having a variable named `code` in the target method **does not automatically carry that variable name into advice**. Binding names are declarations in the pointcut/advice structure; data comes from execution context, not from looking up local variable names in bytecode.

Running a real AspectJ example requires the corresponding compiler/weaver, classpath, and artifacts; **the code above is for syntax analysis**, not a standalone Java program or output run under plain JDK.

### 7.2. Binding sources affect which points are selected

A binding expression can simultaneously **bind values** and **impose a matching condition**. For instance, a condition on an argument's type can exclude points whose runtime values fail to match, depending on how the tool checks static/dynamic types and `null`.

Therefore, if adding `args(...)` to a pointcut changes which points match, that is not necessarily a bug. Read the expression semantics carefully. Do not mix an “any arguments” wildcard with a “two arguments” binding and assume both conditions are identical.

### 7.3. Advice parameters must be type-compatible

If a pointcut binds `quantity` as `int`, advice cannot assume the value is `String`. Tools may check types at weaving/compile time, or errors may surface at runtime if the mechanism is entirely dynamic.

When binding objects via a supertype reference, downcasting requires proper guards; avoid unconditional casts hidden by swallowing exceptions. With an `Object[]` array in a custom mechanism, **you are responsible for verifying** element count and types before casting.

### 7.4. Can one binding serve multiple advices?

A named pointcut defining selected points and a parameter contract can be reused by multiple advices. However, each advice has its own **local variables and executions**. When two calls run concurrently, they must not share a mutable `orderCode` stored in an aspect instance field merely because the pointcut has the same name.

Reusing a **binding definition** differs from sharing **runtime state**.

## 8. Standalone Java 17 example: passing context into a call interceptor

This example uses a **JDK dynamic proxy** to simulate:

- A pointcut selecting exactly `ship(String, int)` by declared signature;
- Binding receiving `orderId`, `quantity`, `Method`, and target for that call;
- Advice recording the success path, error path, and completion;
- Calls outside the pointcut or bypassing the proxy not running advice.

This is a **runtime proxy demonstration**, not a weaver intercepting every join point kind. The example uses no AOP library outside the JDK.

Create file `ContextBindingDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Arrays;

public class ContextBindingDemo {
    interface ShippingPort {
        String ship(String orderId, int quantity);
        String inspect(String orderId);
    }

    static final class ShippingService implements ShippingPort {
        @Override
        public String ship(String orderId, int quantity) {
            if (quantity <= 0) {
                throw new IllegalArgumentException("Quantity must be positive");
            }
            return "SHIPPED:" + orderId + ":" + quantity;
        }

        @Override
        public String inspect(String orderId) {
            return "INSPECT:" + orderId;
        }
    }

    static Object invokeTarget(Method method, Object target, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException ex) {
            throw ex.getCause();
        }
    }

    static boolean selected(Method method) {
        return method.getName().equals("ship")
                && Arrays.equals(method.getParameterTypes(),
                        new Class<?>[] { String.class, int.class });
    }

    static ShippingPort withAdvice(ShippingPort target) {
        return (ShippingPort) Proxy.newProxyInstance(
                ShippingPort.class.getClassLoader(),
                new Class<?>[] { ShippingPort.class },
                (proxy, method, args) -> {
                    if (!selected(method)) {
                        return invokeTarget(method, target, args);
                    }

                    // Illustrative binding: assign arguments and metadata to named variables.
                    String orderId = (String) args[0];
                    int quantity = (Integer) args[1];
                    String operation = method.getName();
                    String component = target.getClass().getSimpleName();

                    System.out.println("[BEFORE] method=" + operation
                            + " order=" + orderId
                            + " qty=" + quantity
                            + " target=" + component);
                    try {
                        Object result = invokeTarget(method, target, args);
                        System.out.println("[RETURN] value=" + result);
                        return result;
                    } catch (Throwable ex) {
                        System.out.println("[THROW] type="
                                + ex.getClass().getSimpleName());
                        throw ex;
                    } finally {
                        System.out.println("[FINALLY]");
                    }
                });
    }

    public static void main(String[] args) {
        ShippingPort port = withAdvice(new ShippingService());

        System.out.println("CALLER " + port.ship("SO-7", 2));

        try {
            port.ship("SO-8", 0);
        } catch (IllegalArgumentException ex) {
            System.out.println("CALLER_ERROR " + ex.getMessage());
        }

        System.out.println("OTHER " + port.inspect("SO-7"));
        System.out.println("DIRECT "
                + new ShippingService().ship("SO-9", 1));
    }
}
```

Run from the folder containing the file, with JDK 17 or newer:

```bash
javac -encoding UTF-8 ContextBindingDemo.java
java ContextBindingDemo
```

Expected output:

```text
[BEFORE] method=ship order=SO-7 qty=2 target=ShippingService
[RETURN] value=SHIPPED:SO-7:2
[FINALLY]
CALLER SHIPPED:SO-7:2
[BEFORE] method=ship order=SO-8 qty=0 target=ShippingService
[THROW] type=IllegalArgumentException
[FINALLY]
CALLER_ERROR Quantity must be positive
OTHER INSPECT:SO-7
DIRECT SHIPPED:SO-9:1
```

### 8.1. Which variables are bound?

| Variable in handler | Data source | Meaning |
| --- | --- | --- |
| `method` | Interface call info supplied by proxy | Name and parameter type list of the called method |
| `args[0]` → `orderId` | Argument at position 0 of the current call | Order ID `String` |
| `args[1]` → `quantity` | Argument at position 1, boxed as `Integer` in `Object[]` | Quantity as `int` |
| `target` → `component` | Object the proxy forwards to | Name of the executing component |
| `result` | Return value of the target call after success | Data for after-returning |
| `ex` | Exception forwarded from the target on the error path | Data for after-throwing |

The example intentionally uses `Arrays.equals` with the **declared signature**, not filtering by `args[0] instanceof String`; when multiple overloads exist or a method takes `Object`, runtime value-type checks can match unexpectedly.

### 8.2. Why must `quantity` be converted from `Integer`?

`Method.getParameterTypes()` returns `int.class` for the declared signature. Yet the handler receives arguments in `Object[]`, which cannot hold primitives directly; the `int` value is boxed into `Integer`. Hence `(Integer) args[1]` followed by unboxing to `int` is valid in the example.

This is how Java reflection/proxies carry data. An AOP mechanism with direct binding support can let advice declare an `int` parameter without manually casting array elements as above.

### 8.3. The error path preserves the original exception

`method.invoke` wraps exceptions thrown by the target method in `InvocationTargetException`. `invokeTarget` unwraps `getCause()` and rethrows. The handler logs the error type and forwards it, so the caller still catches the exact `IllegalArgumentException`.

This is critical when advice is purely observational: **binding exceptions is for reading/recording info**, not silently turning a failed operation into a success.

### 8.4. Two paths without advice

`port.inspect("SO-7")` still passes through the proxy yet fails the `selected` filter; the handler simply forwards it. `new ShippingService().ship("SO-9", 1)` calls the target object directly, bypassing the proxy. Even though the `ship(String,int)` name and signature match, the direct path is not intercepted.

Thus **“correct binding”** and **“calls actually pass through the pointcut-enforcing mechanism”** are two independent checks.

### 8.5. Limitations of the example

- JDK dynamic proxy intercepts calls **through the proxied interface**; it does not automatically intercept constructors, field reads/writes, `private` methods, or all internal calls.
- `selected` is merely a hand-written Java filter, not a general pointcut language.
- The example logs order IDs and quantities for observability; in real systems, evaluate retention rules, masking of sensitive info, and audit reliability.
- If advice is expected to modify arguments or skip the target operation, design that explicitly and never assume business semantics remain unchanged.

## 9. Around advice and proceeding

**Around advice** can use context data before and after forwarding to the main behavior. Many AOP models call that continuation step **`proceed`**.

```text
around(context):
    validate/observe(context)
    try:
        result = proceed()
        observe(result)
        return result
    catch error:
        observe(error)
        throw error
    finally:
        cleanup()
```

This is **pseudocode**, not standalone Java/AspectJ syntax.

### 9.1. Binding does not imply permission to mutate data

Advice given `orderId` and `quantity` can use them to log or evaluate filter conditions. Yet **replacing parameter values passed to the target** is a separate capability of around/proceed mechanisms whose contract must be checked.

Some technologies permit `proceed` with a replacement argument list; others restrict types, counts, and positions. For a call that already chose a specific overload, changing values **does not automatically switch to another overload** merely because the new runtime type matches the other overload's parameter type.

### 9.2. The number of `proceed` calls alters business behavior

- Not calling `proceed`: the target may not run.
- Calling once: behavior generally forwards once, unless another interception layer alters it.
- Calling multiple times: the target may execute repeatedly, duplicating side effects.

If advice only measures duration, calling once and preserving results/errors is a sound principle. If advice intentionally retries, evaluate idempotency, uncertain state, and transaction boundaries.

### 9.3. Result binding depends on where the call sits

Returned results can differ when inner advice transforms results, caches responses without invoking the target, or other aspects alter behavior. A `result` in the outermost advice comes from the **inner chain** after proceeding, not necessarily solely the value returned directly by the business method.

Similarly, an error caught by around advice may originate from the target or from another inner advice. When classifying error sources, looking only at the exception name may be insufficient.

## 10. Scope of bound variables and concurrency safety

An essential condition: context for one invocation must belong **strictly to that invocation**, especially when multiple threads run concurrently.

### 10.1. Advice parameters are local data

Advice with an `orderId` parameter receives data per execution. Two parallel calls have two independent advice activations. Do not copy `orderId` into a shared field and assume that field always holds the “current call's” order ID.

Dangerous design example:

```java
class BadRecorder {
    String currentOrderId;

    void before(String orderId) {
        currentOrderId = orderId;
    }

    void after() {
        System.out.println(currentOrderId);
    }
}
```

This is a **problem illustration**, not a standalone runnable program. If multiple threads share one `BadRecorder`, calls A and B can overwrite each other's `currentOrderId`. Valid binding in `before` does not make a shared field thread-safe.

### 10.2. `ThreadLocal` is also not automatic binding

`ThreadLocal` can store thread-scoped state yet requires lifecycle management, context passing, and timely cleanup—especially with thread pools. When work moves to another thread or async task, data does not necessarily follow along automatically.

Advice wanting to log a trace ID must know how the trace ID is created and propagated. **Argument-binding pointcuts do not solve context propagation across threads, processes, or queues.**

### 10.3. Mutable data is not a snapshot

If advice receives an `Order` object, two advices at two moments may observe different states of the same reference. Know whether transactions, locks, or snapshots exist before claiming recorded data is “the value at start time”.

For strict auditing, you may need to capture validated data at business boundaries rather than reading objects at an arbitrary technical join point.

## 11. Dynamic conditions, accuracy, and overhead

Binding can accompany dynamic filters: for example, observing only when quantity exceeds a threshold, only for objects of a given type, or only when a correlation ID exists.

However, deciding based on runtime arguments requires noting:

- Conditions may vary on each run of the exact same signature.
- `null` or mistyped data must have explicit behavior.
- Repeated checks at hot join points can increase execution time.
- Filtering data before applying advice can create **observation blind spots** when audit policies require completeness.
- Using sensitive data to decide pointcut matching does not justify logging that data.

If you only need “every call to `submit(String,int)`”, a static signature condition may suffice. Add dynamic conditions only when genuinely required.

### 11.1. Binding and overloads

The same method name can have multiple parameter lists. If advice writes `String code = (String) args[0]` while the pointcut selects an overload `submit(int, String)`, casting fails. Therefore:

1. First select the **exact signature set** or validate argument structure as required.
2. Then bind data by appropriate positions and types.
3. Add negative tests for unselected overloads.

Never check just `method.getName().equals("submit")` and cast blindly.

### 11.2. Binding and access control

Advice receiving `accountId` does not prove that value belongs to the logged-in user. If `accountId` comes from an external request, it could be forged. A security policy must use trusted identities, verify ownership at appropriate boundaries, and cover all required access paths.

Binding is a **data-transfer mechanism**, not verification of data trustworthiness.

## 12. Testing effective binding

| Scenario | Test expectation |
| --- | --- |
| Method in pointcut, valid data | Advice receives correct positions and data types |
| Varying data on each call | Never reads stale data from the previous call |
| Method outside pointcut | Advice does not run |
| Overload with same name, different signature | No bad casts or unintended matches |
| `null` argument | Clear behavior matching conditions and contract |
| Primitive boxed through dynamic APIs | Accurate data even when represented inside `Object[]` |
| Target throws exception | Advice enters error branch and preserves original exception |
| Target returns `null` or `void` method | Does not assume an object result always exists |
| Two concurrent calls | Context of each call never mixes |
| `this` and `target` differ | Correct object bound per join point kind |
| Proxy bypassed or unwoven class | Unadvised paths are detected |
| Nested multiple aspects | Clear ordering and origin of results/errors |

### 12.1. Diagnosing when advice receives wrong values

1. **Verify the join point:** which method/execution point was actually selected?
2. **Verify the signature:** name, parameter count, and type order; are overloads or bridge methods involved?
3. **Verify supplied data:** do `Method`, `args`, target, or metadata come from the expected side?
4. **Verify runtime types:** are `null`, boxed primitives, subclasses, proxies, or generic erasure involved?
5. **Verify binding:** mapping from each source index to advice parameter—were two same-typed variables swapped?
6. **Verify execution branch:** did the call complete or throw, and did another around advice intercept or transform it?
7. **Verify concurrency:** does data stay in local parameters or leak into shared state?
8. **Verify integration path:** are artifacts/classes woven, or did callers actually go through the proxy?
9. **Test non-matching cases too:** advice must not run unintentionally out of scope.
10. **Check sensitive data:** are logs accidentally printing private info or tokens?

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `args` as method signature | Confuses runtime types with declared types | Select exact signature first, bind arguments second |
| Confusing advice variable names with target source parameter names | Assumes automatic binding by name | Declare real mappings per the technology's syntax |
| Swapping two arguments of the same type | Logs wrong data silently while still running | Test distinct values at each position |
| Reading return value in before advice | Accesses nonexistent data | Use after-returning or after `proceed` |
| Reading an exception as a success result | Corrupts state | Separate throw and return paths |
| Calling `proceed` multiple times to re-measure timing | Duplicates side effects | Forward once when merely observing |
| Storing request IDs in shared aspect fields | Mixes data across threads | Use per-call variables or proper propagation |
| Calling target getters yourself for extra data | May trigger new join points or data races | Prefer provided facts; restrict extra calls |
| Using unverified request data for authorization | May allow unauthorized access | Use verified identities and secure boundaries |
| Assuming valid binding means advice always runs | Forgets weaving/proxy scope | Verify real execution paths |
| Logging all arguments during debugging | Leaks private data | Select minimal fields and mask sensitive info |

## 14. Practice exercises

### Exercise 1 — Binding two values of the same type

Given `transfer(String from, String to, long amount)`. Advice wants to log `source` and `destination`. If index 0 is accidentally mapped to `destination` and index 1 to `source`, will the Java compiler catch it?

**Answer:** Not necessarily, because both are `String`. The code can compile and run yet log reversed info. Test with distinct values at both positions, verify positional mappings, and keep variable-name contracts clear.

### Exercise 2 — Results and exceptions

Advice wants to log “SUCCESS” with the return code or “FAILURE” with the error type. Can the same result variable be read before the target runs for both paths?

**Answer:** No. A successful return value exists only after normal completion; an exception exists only when execution throws. Use after-returning/after-throwing semantics or around advice handling both paths after forwarding.

### Exercise 3 — Proxies and types

An interface has `ship(String,int)` and `ship(Object,int)`. A caller executes `ship((Object) "SO-1", 2)`. If a pointcut selects signature `ship(String,int)`, does it match?

**Answer:** No: the chosen overload declares its first parameter as `Object`, even though the runtime object is `String`. Selecting by runtime value vs. signature are two distinct requirements.

### Exercise 4 — Concurrency safety

An aspect uses a field `currentOrderId` so before advice writes the order ID and after advice reads it. When two threads call concurrently, is the result guaranteed accurate?

**Answer:** No. Shared state can be overwritten. Keep per-call facts in advice parameters or use a context mechanism with appropriate lifecycle and concurrency safety.

### Exercise 5 — `this` and `target`

In a model with method-call join points, code in `Checkout` calls `PaymentGateway.charge()`. Why can `this` and `target` differ?

**Answer:** The context on the call-issuing side belongs to `Checkout`, whereas the object receiving the operation is `PaymentGateway`. Exact semantics depend on the join point model and AOP mechanism, so verify with the active tool.

### Exercise 6 — Around advice

Advice meant solely to measure duration calls `proceed` twice to “re-measure”. What is the risk?

**Answer:** The target may run twice, creating duplicate orders, transfers, or state updates. For purely observational advice, forward once and preserve results/exceptions.

### Exercise 7 — Trusted data

Advice binds `accountId` from `withdraw(accountId, amount)`. Can it assume the current user owns that account?

**Answer:** No. Binding merely passes the supplied argument into advice; authenticity and ownership must be verified using trusted identity and state at an appropriate business/security boundary.

## 15. Key takeaways

- **Binding** exposes facts at a join point into named/typed variables used by advice; **pointcuts** decide which points are selected.
- Common context facts include **arguments, `this`, `target`, metadata, return values, and exceptions**; not every AOP technology supports all of them.
- **Declared types, runtime types, and argument positions** differ; verify overloads, `null`, primitive boxing, and mutable objects.
- **Results/errors are available only on their respective branches**. Around advice must forward per contract to avoid altering business behavior unintentionally.
- Bound variables should tie to **each individual advice execution**, avoiding shared fields for per-request context.
- Binding does not automatically authenticate data, propagate data across async threads, or guarantee every call path is woven.
- When designing contextual pointcuts, test **correct values, correct types, correct timing, correct counts, and correct scope**.
