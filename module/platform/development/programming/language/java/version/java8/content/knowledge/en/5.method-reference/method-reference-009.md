# Receiver Evaluation Timing and Null-Receiver Errors in Java Method References

## 1. Core Focus: Creating a Method Reference Is Not Calling a Method

A Java method reference (`::`) lets you supply a method or constructor invocation as behavior matching a **functional interface**. For example, `Supplier<String>` has a single functional method `String get()`, so it can accept a method reference to a zero-argument instance method returning `String`.

A critical point when converting a lambda to a method reference is **when the receiver is evaluated** — the object that will receive the instance method invocation.

~~~java
Service service = new Service();
java.util.function.Supplier<String> action = service::read;
~~~

Here `service` appears **to the left of `::` as an expression referring to a concrete object**. Java evaluates the `service` expression **immediately when creating the method reference**, checks whether the result is `null`, and retains the obtained object to call `read` later. It **does not execute `read()` yet** at reference creation time.

If the receiver is `null`, **`NullPointerException` is thrown immediately upon evaluating the method reference expression**, even if the callback is never invoked.

Conversely:

~~~java
java.util.function.Supplier<String> action =
        () -> service.read();
~~~

With the lambda above, the body `service.read()` generally runs only when `action.get()` is called. If `service` is `null`, the failure occurs **when calling the callback**, not when creating the lambda. If `service` is a local variable referenced by the lambda, it must also satisfy the `final` or *effectively final* rule.

> Rule to remember: `objectExpression::instanceMethod` **evaluates the receiver upfront**; `() -> objectExpression.instanceMethod()` **defers evaluation inside the lambda body until invocation**. Do not equate the two expressions just because they return the same result for a stable, non-null receiver.

These rules have existed since Java 8 and continue to apply in modern Java.

## 2. Distinguishing the Forms of Method References

Not every expression using `::` evaluates a receiver upfront. Distinguish **bound instance references**, **unbound instance references**, **static method references**, and **constructor references**.

| Form | Example | Where is the receiver? | When is the receiver determined? |
| --- | --- | --- | --- |
| Bound instance | `service::read` | Expression `service` to the left of `::` | Immediately upon creating the reference |
| Bound instance with expression | `holder.current::read` | Result of evaluating `holder.current` | Immediately upon creating the reference; evaluated once |
| Unbound instance | `Service::read` | First argument of the functional method | When the callback is invoked |
| Static method | `Integer::parseInt` | No receiver instance | No instance receiver null-check step |
| Constructor | `Service::new` | No object yet; a new object will be created | When the callback is invoked |

**Bound instance references** typically fit `Supplier<R>`, `Runnable`, or `Consumer<A>` when the receiver is already fixed.

**Unbound instance references** such as `String::length` typically fit `Function<String,Integer>` or `ToIntFunction<String>`, because the functional method's argument itself is the `String` object on which `length()` is called.

**Static references** such as `Integer::parseInt` capture no receiving object; they merely call a static method with arguments supplied when executing the behavior. **Constructor references** such as `ArrayList::new` create an object when invoked, not when declaring the reference.

### Same Method Name, Different Timing

~~~java
// Illustrative snippets, assuming Service.read() -> String exists:
Supplier<String> a = service::read;
Supplier<String> b = () -> service.read();
Function<Service, String> c = Service::read;
~~~

- `a` evaluates `service` immediately when initializing `a`. If null, the error occurs right away.
- `b` has not evaluated the call in the lambda body yet. Referencing local variable `service` requires it to be effectively final.
- `c` does not need a `Service` object at creation. When `c.apply(someService)` is called, `someService` becomes the receiver; if null is passed, the error occurs at invocation time.

These lines are not a standalone runnable program; the two complete programs later illustrate them with deterministic results.

## 3. When Creating a Bound Reference: What Is Evaluated Immediately?

Consider:

~~~java
Supplier<String> supplier = findService()::read;
~~~

This is an illustrative snippet requiring `findService()`, `read()`, and `Supplier`.

The sequence matters:

1. Java **evaluates the expression `findService()`**, meaning `findService` can execute right on this line.
2. If the expression returns `null`, evaluating the bound method reference throws `NullPointerException` immediately. The callback is never successfully created, and `supplier.get()` is never reached.
3. If it returns a non-null object, the method reference retains **the receiver evaluated in step 1**.
4. The body of `read()` has not run yet. It only runs when something invokes the functional method, such as `supplier.get()`.
5. On subsequent calls, the exact object retained in step 3 is the receiver. `findService()` is not automatically re-run to fetch a new receiver.

This differs markedly from:

~~~java
Supplier<String> supplier = () -> findService().read();
~~~

When creating the lambda, `findService()` in the body has not run yet. Each time `supplier.get()` runs the lambda body, `findService()` is evaluated anew. Thus, if `findService()`'s return value changes over time, the callback can use different receivers on each call.

**Do not overgeneralize:** creating a bound reference does not call `read()`; it only evaluates **the receiver expression**. If the receiver expression contains a method call like `findService()`, that call runs immediately because it is used to **obtain the receiver**, not because the method reference already invoked the target method.

### Side Effects of the Receiver Expression

If `findService()` logs, increments a counter, or queries a resource, those actions occur immediately when creating `findService()::read`. With the lambda `() -> findService().read()`, they occur when calling the callback. That is an observable behavioral difference, not merely a performance difference.

Therefore, do not mechanically replace:

~~~java
() -> loadReceiver().execute()
~~~

with:

~~~java
loadReceiver()::execute
~~~

when `loadReceiver()` has side effects, might return null, or might return different objects over time.

## 4. Full Runnable Example 1: Is the Receiver Fetched Once or Per Call?

Create **`ReceiverTimingDemo.java`**:

~~~java
import java.util.function.Supplier;

public class ReceiverTimingDemo {
    static final class Service {
        private final String name;

        Service(String name) {
            this.name = name;
        }

        String read() {
            return name;
        }
    }

    static final class Holder {
        Service current;

        Holder(Service initial) {
            this.current = initial;
        }
    }

    static Service find(Holder holder) {
        System.out.println("find");
        return holder.current;
    }

    public static void main(String[] args) {
        Holder holder = new Holder(new Service("A"));

        Supplier<String> bound = find(holder)::read;
        Supplier<String> deferred = () -> find(holder).read();

        System.out.println("created");
        System.out.println("bound1=" + bound.get());
        System.out.println("deferred1=" + deferred.get());

        holder.current = new Service("B");

        System.out.println("bound2=" + bound.get());
        System.out.println("deferred2=" + deferred.get());
    }
}
~~~

Compile and run with JDK 17+; the example uses only syntax/APIs available since Java 8:

~~~bash
javac ReceiverTimingDemo.java
java ReceiverTimingDemo
~~~

**Exact stdout:**

~~~text
find
created
bound1=A
find
deferred1=A
bound2=A
find
deferred2=B
~~~

Explanation:

- `find(holder)::read` invokes `find(holder)` immediately **once** when creating the bound reference. Thus `find` is printed before `created`; `bound` retains receiver `Service("A")`.
- `() -> find(holder).read()` does not invoke `find` upon creation. Each time `deferred.get()` runs, `find` executes and prints a `find` line.
- After `holder.current = new Service("B")`, the bound reference still retains the old `A` object, so `bound2=A`; the lambda re-reads `holder.current` and returns `B`.
- The body of `read()` produces no log lines; only `find` logs. Therefore the number of `find` lines proves **receiver evaluation timing**, not the number of `read` calls.

In this program, the local variable `holder` is never reassigned, so the lambda can capture it. Mutating **the `holder.current` field** does not violate the effectively-final property of the local variable `holder`.

## 5. Null Receiver Case: Where Does the Error Occur?

With a bound reference:

~~~java
Service service = null;
Supplier<String> task = service::read;
// Throws NullPointerException on the task initialization line.
~~~

This is an illustrative snippet. A null receiver is detected **immediately when evaluating `service::read`**, not when calling `task.get()`.

With a lambda:

~~~java
Service service = null;
Supplier<String> task = () -> service.read();
// Up to here, read() has not been called and no NPE from read has been thrown.
task.get(); // Throws NullPointerException when the lambda body runs.
~~~

If `service` is a local variable that is never reassigned, both lines above satisfy capture constraints. Adding `service = ...` later makes the lambda **fail to compile** because the captured local is no longer effectively final — completely different from a **holder field** switching objects.

With an unbound reference:

~~~java
Function<Service, String> task = Service::read;
task.apply(null); // NPE when the callback is invoked with a null receiver.
~~~

`Service::read` does not evaluate a concrete `Service` object at initialization. The object arrives via the first parameter when `Function.apply` is called, so receiver-related null checking occurs at **invocation time**.

**Note:** an NPE error does not happen at `test` or `apply` if a callback is never invoked. With a bound reference, by contrast, NPE can occur even if the callback would never be used.

## 6. Full Runnable Example 2: Same Null Receiver, Three Different Timings

Create **`ReceiverNullDemo.java`**:

~~~java
import java.util.function.Function;
import java.util.function.Supplier;

public class ReceiverNullDemo {
    static final class Service {
        String read() {
            return "ready";
        }
    }

    static Service getMissingService() {
        System.out.println("receiver expression");
        return null;
    }

    public static void main(String[] args) {
        try {
            Supplier<String> bound = getMissingService()::read;
            System.out.println("unreachable: " + bound.get());
        } catch (NullPointerException ex) {
            System.out.println("bound creation: NPE");
        }

        Supplier<String> deferred =
                () -> getMissingService().read();
        System.out.println("lambda created");

        try {
            deferred.get();
        } catch (NullPointerException ex) {
            System.out.println("lambda invocation: NPE");
        }

        Function<Service, String> unbound = Service::read;
        System.out.println("unbound created");

        try {
            unbound.apply(null);
        } catch (NullPointerException ex) {
            System.out.println("unbound invocation: NPE");
        }
    }
}
~~~

Compile and run:

~~~bash
javac ReceiverNullDemo.java
java ReceiverNullDemo
~~~

**Exact stdout:**

~~~text
receiver expression
bound creation: NPE
lambda created
receiver expression
lambda invocation: NPE
unbound created
unbound invocation: NPE
~~~

Step-by-step execution trace:

1. `getMissingService()::read` must evaluate `getMissingService()` immediately. The method prints `receiver expression`, returns null, and then the method reference throws NPE. Hence `unreachable` is never printed.
2. `() -> getMissingService().read()` only constructs the lambda, so `lambda created` is printed before `getMissingService()` inside the lambda body runs.
3. At `deferred.get()`, the lambda body evaluates `getMissingService()`, prints `receiver expression`, returns null, and throws NPE; the catch block prints `lambda invocation: NPE`.
4. `Service::read` is created without needing a receiver instance. Only when `unbound.apply(null)` is called is there a null receiver and NPE is caught.
5. The `try/catch` blocks here exist solely to demonstrate error timing. In real production code, deliberately define a policy for missing receivers rather than using NPE as normal control flow.

The example does not rely on specific NPE message wording (messages can differ across environments); it catches the exact **exception type** and prints stable application-defined messages.

## 7. `object::method` Retains an Object Reference, Not a Snapshot of the Method Result

A common misconception: when `service::read` is created, Java has already "snapshotted" the result of `read()`. That is **false**. Java retains the receiver; **on each execution of the SAM**, the method reference invokes the method on that receiver.

If that object itself has mutable state, the method reference observes the object's state under standard memory-access rules:

~~~java
// Illustrative snippet inside a method:
StringBuilder builder = new StringBuilder("A");
Supplier<String> read = builder::toString;

builder.append("B");
System.out.println(read.get()); // AB

builder.append("C");
System.out.println(read.get()); // ABC
~~~

`read` retains the same `StringBuilder` object; it does not keep an immutable copy of the string. `toString()` is invoked anew on each `get()`, so the output reflects the updated content.

This distinguishes three points in time:

1. **Evaluating the receiver expression** when creating the bound reference.
2. **Invoking the target method** when the SAM is called.
3. **Reading internal object state** when the target method actually executes.

An object can be fixed in step 1 while the state read in step 3 continues changing.

### When a Local Receiver Variable Is Reassigned

A bound reference retains **the evaluated object reference value**, without re-reading the local variable on each run:

~~~java
// Illustrative snippet inside a method:
StringBuilder builder = new StringBuilder("Old");
Supplier<String> original = builder::toString;

builder = new StringBuilder("New");
System.out.println(original.get()); // Old
~~~

The snippet above is valid: reassigning local variable `builder` **does not alter the receiver already bound** into `original`. Conversely, if you wrote `Supplier<String> original = () -> builder.toString();` and then reassigned `builder`, the compiler would reject the lambda because the captured local variable is not effectively final.

This does not mean a method reference lets you violate effectively-final constraints on arbitrary variables. It merely shows that the bound reference's receiver expression is **evaluated at creation time**. If you write another lambda inside the receiver construction expression, local-variable capture rules still apply to that lambda.

## 8. Field Expressions, Replaced Objects, and Nulls Changing Over Time

Suppose a `Holder` has a `current` field pointing to a service:

~~~java
// Illustrative snippet, assuming Holder.current and Service.read exist:
Supplier<String> fixed = holder.current::read;
Supplier<String> dynamic = () -> holder.current.read();
~~~

Both have the same `String`-returning contract, yet:

- With `fixed`, **the expression `holder.current` is evaluated immediately**. If null at this moment, NPE occurs right away. If non-null, the reference retains the object read at that moment.
- With `dynamic`, **the field read `holder.current` happens inside the lambda body**. It could point to a different object or null on subsequent executions.
- If `holder.current` is swapped to a new object, `fixed` keeps using the old receiver. If the old receiver itself has its internal state mutated, `fixed` can reflect the new state of that same old object.
- If multiple threads read/write `holder.current`, seeing the latest update also depends on the **Java Memory Model**, synchronization, or `volatile`; do not rely on a lambda to create visibility guarantees automatically.

### A Lifecycle Risk

When a callback is stored in a listener, executor, or scheduler, a bound reference like `service::read` can keep `service` reachable as long as the callback is retained. If the service holds resources that require closing, holding the reference **does not mean the resource remains usable**. Manage callback and resource lifecycles explicitly rather than relying on the garbage collector to finalize business cleanup.

If an API genuinely needs to read the latest service at execution time, a lambda accessing `holder.current` expresses that clearly. If an API needs to operate on the exact service instance present at callback creation time, a bound reference fits better — provided the receiver is confirmed non-null and its lifecycle is valid.

## 9. `TypeName::instanceMethod`: The Receiver Is the First Parameter

Classic example:

~~~java
java.util.function.ToIntFunction<String> length = String::length;
System.out.println(length.applyAsInt("Java")); // 4
~~~

`String::length` has no `String` instance expression on the left of `::`. It says: "when the callback is called, take the `String` argument as the receiver and call `length()`."

You can picture it as equivalent when the receiver is non-null:

~~~java
java.util.function.ToIntFunction<String> length =
        text -> text.length();
~~~

However:

~~~java
java.util.function.ToIntFunction<String> length = String::length;
length.applyAsInt(null); // NPE when the SAM is called
~~~

There is no null receiver at the time `String::length` is *initialized*; it occurs only when `null` is passed to `applyAsInt`.

The unbound form also applies to methods with parameters. For instance:

~~~java
java.util.function.BiPredicate<String, String> startsWith =
        String::startsWith;

System.out.println(startsWith.test("Java", "Ja")); // true
~~~

In this call, **the first parameter** of `BiPredicate.test` is the receiver `"Java"`; **the second parameter** is the argument `"Ja"` passed to `String.startsWith`. If the first parameter is null, the call throws NPE; if the second parameter is null, `String.startsWith` may throw NPE per the method's own contract. Method reference syntax adds no automatic null validation.

### Static Method References Have No Instance Receiver

~~~java
java.util.function.Function<String, Integer> parse =
        Integer::parseInt;
~~~

`Integer::parseInt` calls a **static method**. There is no instance receiver to check at creation time; errors like `NumberFormatException` on invalid strings occur only when `parse.apply(text)` executes.

**Caution:** not every `TypeName::methodName` is an unbound instance reference. When the selected method is `static`, it is a static method reference. Target type and overload resolution rules determine which method is referenced.

## 10. Constructor References Do Not Create Objects Immediately Either

A constructor reference:

~~~java
java.util.function.Supplier<java.util.ArrayList<String>> factory =
        java.util.ArrayList<String>::new;
~~~

Only creates behavior that **will construct a list** when `factory.get()` is invoked:

~~~java
java.util.ArrayList<String> first = factory.get();
java.util.ArrayList<String> second = factory.get();

System.out.println(first == second); // false
~~~

Two calls produce two distinct instances. There is no receiver instance to the left of `::new` to null-check at creation time. This differs from `someList::size`, which binds to an existing list.

Similarly, `String[]::new` matches `IntFunction<String[]>`: the integer parameter specifies the array length to allocate **when the callback is called**. A negative size fails at invocation time, not when initializing the reference.

Constructor and static cases are noted here to **distinguish method reference kinds accurately**; the focus of this lesson remains instance method receivers.

## 11. Deliberate Null Handling at the Right Boundary

An API accepting a callback must decide: must the receiver exist right now, or may it be absent and supplied at runtime?

### 11.1. Receiver Must Be Present at Callback Registration Time

If `service` must be valid when constructing the callback, validate explicitly at the boundary:

~~~java
// Illustrative snippet requiring variable service and type Service:
Service validated = java.util.Objects.requireNonNull(
        service, "service must exist at registration"
);

Supplier<String> callback = validated::read;
~~~

`requireNonNull` fails intentionally with a clear message. Even though `validated::read` would also throw NPE if the receiver were null, a separate boundary check establishes the **contract**: at registration time, the service must be present. In real environments, lifecycle or state checks can also be added prior to registration.

### 11.2. Receiver May Not Exist Yet: Define an Invocation-Time Policy

If service availability is optional and changeable, do not bind a reference from the current field expecting it to update later. Decide on a fallback:

~~~java
// Illustrative snippet assuming Holder.current may be null:
Supplier<String> callback = () -> {
    Service current = holder.current;
    return current == null ? "UNAVAILABLE" : current.read();
};
~~~

On each `callback.get()`, the lambda reads `holder.current` and checks for null. This **does not** automatically solve thread safety for the field; if multiple threads update/read it, use proper synchronization or state-publication design.

### 11.3. Receiver May Be Null Now, Wanting a Fixed Fallback

If the policy is to lock the state at creation time, choose the callback during registration:

~~~java
// Illustrative snippet:
Service snapshot = holder.current;
Supplier<String> callback =
        snapshot == null ? () -> "UNAVAILABLE" : snapshot::read;
~~~

If `snapshot` is null, the `snapshot::read` branch is not evaluated. If non-null, the reference fixes receiver `snapshot`. This is an **object-level snapshot choice**, not a snapshot of the data `read()` returns.

### 11.4. Do Not Use Exceptions to Replace State Design

Avoid using the following pattern as primary business flow:

~~~java
// Illustrative snippet of an anti-pattern:
try {
    Supplier<String> action = holder.current::read;
    // register action
} catch (NullPointerException ignored) {
    // silently skip registration
}
~~~

Catching NPE too broadly easily hides programming bugs or invalid state unrelated to "service not yet present." Check for null intentionally and explicitly decide whether to **skip**, **return a fallback**, **report a business error**, or **wait for the service to become available**.

## 12. Notes on Callback Execution Timing and Threads

APIs like executors, event handlers, listeners, and streams can accept method references, yet that does not mean they execute immediately:

~~~java
// Illustrative snippet:
Runnable r = service::refresh; // bound receiver is evaluated immediately
executor.execute(r);           // executor decides when to run refresh()
~~~

If `service` is null, NPE occurs **before calling `executor.execute(r)`**. If non-null, the method reference retains `service`, while `refresh` only runs when the executor runs `Runnable.run()`.

Compare with:

~~~java
Runnable r = () -> holder.current.refresh();
executor.execute(r);
~~~

Here, the field `holder.current` is read when the task runs; if it becomes null between registration and execution, NPE can occur **on the task execution thread** instead of the registration thread. That affects where errors are logged, how exceptions propagate, and retry design.

**Two additional important constraints:**

- *Having a stable receiver does not mean the object is thread-safe.* A bound reference using the same object across multiple threads can cause data races if the method or object state is not concurrency-safe.
- *Holding a reference does not mean the resource stays alive.* A service may have closed its connection or expired its session even while the object remains referenced. Validate and coordinate lifecycles, not just nullness.

## 13. Timing and Error Comparison Table

| Expression | At creation time | At SAM invocation time | Can the receiver change after creation? |
| --- | --- | --- | --- |
| `service::read` | Evaluates `service` once, NPE if null | Calls `read` on the bound object | Does not change bound object |
| `getService()::read` | Calls `getService()` once, NPE if it returns null | Calls `read` on the retrieved object | Does not re-run `getService()` |
| `() -> getService().read()` | Only creates the lambda | Calls `getService()`, then `read`; may throw NPE | Can change across invocations |
| `Service::read` | Needs no receiver instance | First argument is receiver; may throw NPE if null | Depends on argument per invocation |
| `Integer::parseInt` | No instance receiver | Calls static method; may fail parsing | Not applicable |
| `Service::new` | Does not create an instance | Creates object when callback is called | Each call can create a new object |

Read the table literally by the term "receiver": the object receiving an instance method invocation. **A type name on the left of `::` (`Service`) does not equate to a receiver instance.**

## 14. Common Mistakes and Misconceptions

1. **"Method references are just short lambdas so they are always interchangeable."** False when receiver evaluation timing, null-checking, or receiver expression side effects differ.
2. **"`service::read` calls `read()` immediately."** False: it evaluates and checks the receiver immediately; the target method only runs when the callback is invoked.
3. **"A null receiver only fails when `get()` is called."** False for bound references: the error occurs when evaluating the creation expression.
4. **"`Service::read` has the same receiver as `service::read`."** False: `Service::read` is an unbound instance method reference when `read` is an instance method, with the receiver passed when calling the SAM.
5. **"Changing `holder.current` makes the bound reference point to the new object."** False: the reference retains the object evaluated at creation time.
6. **"A bound reference snapshots the result of `read()`."** False: it retains the object, then invokes the method when the SAM executes. Internal state can still change.
7. **"Once an object is bound, it is always thread-safe."** False: it only fixes receiver identity; it does not guarantee atomicity, visibility, or thread safety.
8. **"A lambda accessing a local variable can freely reassign it."** False: captured local variables in lambdas must be final or effectively final.
9. **"Every `Type::method` evaluates a receiver at creation."** False: static and unbound method references differ from bound receiver expressions.
10. **"Catching `NullPointerException` everywhere is how to handle missing receivers."** Poor design: define explicit null policies at appropriate boundaries and separate business errors from bugs.

## 15. Practice Exercises

**Exercise 1 — Predict the error.** Given `Service service = null;`, which expression throws NPE at initialization, and which throws only when invoked?

~~~java
Supplier<String> a = service::read;
Supplier<String> b = () -> service.read();
Function<Service, String> c = Service::read;
~~~

These three snippets **must be placed independently** so creating `a` does not prevent subsequent assignments from running. Answer: `a` throws at creation; `b` is created yet `b.get()` throws; `c` is created yet `c.apply(null)` throws.

**Exercise 2 — Count receiver evaluations.** Given `Supplier<String> bound = find(holder)::read;` and `Supplier<String> delayed = () -> find(holder).read();`, suppose `bound.get()` is called three times and `delayed.get()` is called twice. Assuming `find` is not called anywhere else, how many times does `find` run for each expression? Answer: **1 time** when creating `bound`; **2 times** when calling `delayed`.

**Exercise 3 — Changing a field.** A `Holder` has `current = Service("A")`. Create `fixed = holder.current::read` and `dynamic = () -> holder.current.read()`, then change `current = Service("B")`. Explain why `fixed.get()` still returns `A` while `dynamic.get()` returns `B`, assuming each service's `read()` returns a fixed name.

**Exercise 4 — Is converting a lambda to a method reference safe?** Analyze:

~~~java
Supplier<String> lambda = () -> provider.resolve().read();
Supplier<String> methodRef = provider.resolve()::read;
~~~

List the differences if `resolve()` can return null, logs output, or returns object A the first time and object B the next time. Do not just answer "shorter/longer."

**Exercise 5 — Retaining the object, not the output.** Create a `StringBuilder("A")`; set `Supplier<String> s = builder::toString`; call `builder.append("B")`, then `s.get()`. What is the result? Try reassigning `builder` to a new object; does `s` change its receiver? Compare with a lambda capturing a reassigned local variable.

**Exercise 6 — Designing callbacks that run later.** A task will execute in an executor after the user switches accounts or after a connection might close. Decide whether the task should use a fixed receiver or read a fresh receiver at runtime; specify null policy, lifecycle, thread safety, and where errors should be recorded.

## 16. Code Review Checklist

Before replacing a lambda with a method reference, ask:

- Is the left side of `::` an **object expression** or a **type name**?
- If it is an object expression, **how many times** and **when** is it evaluated?
- Can it return `null` or cause side effects?
- Is the requirement to keep **the same receiver** or to fetch a **fresh receiver at invocation time**?
- Do callback creation and callback invocation happen on different threads?
- Does the retained object have mutable state, a lifecycle, or resources requiring closure?
- Does the SAM signature match the chosen parameter/return types and method reference?
- Do tests cover **null receiver at creation**, **null receiver at invocation**, **replaced receiver**, **mutated state**, and **multiple callback invocations**?

## 17. Key Takeaways

- With `objectExpression::instanceMethod`, Java **evaluates the receiver expression immediately upon creating the method reference**, throws `NullPointerException` right away if the result is null, and retains the obtained receiver.
- With `() -> objectExpression.instanceMethod()`, the body evaluates the receiver expression only when the callback runs; if referencing a local variable, that variable must be effectively final.
- With `TypeName::instanceMethod`, the receiver comes from **the first argument when calling the SAM**; null in that argument fails at invocation time, not creation time.
- A bound reference **does not call the target method immediately** and **does not snapshot its output**. It fixes the object reference; the method can still read the object's mutable state on each run.
- Static references and constructor references have no instance receiver to check at creation time the way bound instance references do.
- Proper callback design requires explicitly deciding **receiver selection timing, null policy, side effects, lifecycle, and synchronization**. This remains vital knowledge in modern Java.