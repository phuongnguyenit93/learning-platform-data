# Selecting Pointcuts by Parameter Type or Value When Supported

In **Aspect-Oriented Programming (AOP)**, a **pointcut** specifies the **join points** to which an **advice** can apply. Beyond method names, declaring types, or method signatures, some AOP mechanisms also allow **selecting or constraining join points based on passed parameters**.

There are two related but fundamentally different questions:

1. **What type is the parameter?** This can refer to the **declared type** in the signature or the **actual runtime type** of the object at the time of the call.
2. **What value does the parameter hold?** For instance, an object in an allowed processing state, a string with a certain prefix, or an amount exceeding a threshold.

Conditions on declared types can typically be known from method metadata before a call occurs. Conditions on **runtime types** and especially **runtime values** require observing the arguments of *each individual invocation*. The ability to express these conditions directly in a pointcut, how parameters are bound, and when evaluation occurs are **characteristics of a specific AOP system**, not a mandatory capability of every tool.

> **Focus:** Understand the difference between **declared parameter type**, **runtime argument type**, and **argument value**; learn how to design conditional selection rules, test execution paths, and recognize the limits of dynamic AOP. Illustrative expressions below like `argumentType(0) == String` or `value(0).startsWith("VIP-")` are **conceptual notation**, not universal AOP syntax.

## 1. Background: why parameter-contextual pointcuts are needed

Suppose an application has a method:

```java
void process(Object message)
```

An audit mechanism may want different behaviors:

- Log additional information only when the **actual argument is a string**, even though the parameter is declared as `Object`.
- Attach a priority tag only when the string **starts with `VIP-`**.
- Record metrics only for requests whose **data length exceeds a threshold**.
- Rate-limit calls only when an object property indicates the request belongs to a special processing group.

A pointcut selecting only the `process(Object)` signature cannot distinguish these cases. However, using parameters to decide must be designed carefully: **selecting a join point by static metadata** differs from **evaluating a dynamic condition per invocation**.

### Key distinction

```text
When method metadata is known:
    method = process
    parameterTypes = [Object]
             |
             v
At a specific invocation:
    actualArgument = "VIP-72"
    runtimeType = String
    value = "VIP-72"
             |
             v
Dynamic rule:
    runtimeType is String?
    value starts with "VIP-"?
             |
             +-- Yes --> run advice per policy
             |
             +-- No  --> skip conditional advice
```

**A single method can be called multiple times with different values.** A dynamic pointcut can match on the first call and not match on the second even though the method signature, call site, and target remain unchanged.

## 2. Three levels of parameter information

| Information | Example | When is it known? | Characteristics |
| --- | --- | --- | --- |
| **Declared parameter type** | `process(Object)` has `Object.class` | From method metadata | Does not change per call |
| **Runtime object type** | One call receives `String`, another `Integer` | When a non-null actual argument exists | Can vary across invocations |
| **Actual value** | `"VIP-72"`, `42`, `null` | When arguments are evaluated and passed to the join point | Can vary per call, and for mutable objects can also change over time |

The **declared type** is part of the Java method signature. The **runtime type** is the class of the actual referenced object; for a `null` reference there is no object to query with `getClass()`. **Values** can be inspected via domain properties, though pointcuts do not necessarily provide built-in support for arbitrary expressions.

Example:

```java
Object first = "VIP-72";
Object second = 42;
Object third = null;
```

All three variables have **static type `Object`**, yet the object of `first` has runtime type `String`, `second` has runtime type `Integer`, and `third` points to no object. If all three are passed to `process(Object)`, the **method signature does not change**.

### Avoiding misconceptions about “parameter type”

The phrase “select only methods with a String parameter” can have two different meanings:

- Select the **declared method** `process(String)`, regardless of what content the actual value holds.
- Select **invocations** of `process(Object)` whose actual argument value is an instance of `String`.

These two conditions are **not equivalent**. When designing AOP, explicitly state whether you are filtering *method metadata* or *invocation data*.

## 3. Filtering by declared type: the static foundation

Declared parameter types allow exact overload distinction.

```java
// Illustrative declarations, not a standalone program.
class MessageHandler {
    void accept(String text) { }
    void accept(Object payload) { }
    void accept(int priority) { }
}
```

A metadata-based matcher:

```text
methodName = accept
declaredParameterTypes = [String]
```

will select `accept(String)` and not `accept(Object)` or `accept(int)`. This filter can be determined from the `Class<?>` list reflecting the method's parameters.

If a variable is declared as `Object payload = "hello"`, the call `accept(payload)` in Java chooses the `accept(Object)` overload at **compile time**; the fact that the underlying value is `String` **does not cause Java to re-select the `accept(String)` overload at runtime**. Dynamic dispatch of overridden methods is a separate matter; **overload resolution** is based on the types and expressions at the call site according to Java's rules.

Key point: **signature filtering is not runtime value filtering**.

### Primitives and wrappers

`int` in a signature and `Integer` in runtime metadata are not the same. Via reflection, `int.class` differs from `Integer.class`. Calls may undergo boxing/unboxing per Java rules, but a matcher based on declared parameter type lists will not automatically treat these two methods as the same signature.

### Arrays and varargs

`String...` is represented with the array parameter type `String[]`. Two declarations `process(String[])` and `process(String...)` **do not create two valid overloads** in the same class; in reflection both have parameter type `String[].class`, while `isVarArgs()` metadata can distinguish the declaration style. When inspecting *runtime values*, an array argument is one object of array type; each element inside the array does not automatically become a separate join-point argument.

## 4. Selecting by actual argument runtime type

**Runtime type matching** examines the type of the object passed into a single invocation. This idea is useful when APIs are declared via interfaces, superclasses, or general types.

```java
// Brief illustration, no main().
interface Command { }

final class CreateCommand implements Command { }

final class CancelCommand implements Command { }

void dispatch(Command command) {
    // ...
}
```

If the pointcut mechanism supports runtime argument type checks, we can request “apply advice when `command` is actually a `CreateCommand`” without creating separate overloads for every subtype.

**However, the matching semantics must be clarified:**

- **Exact type:** runtime class is strictly `CreateCommand`.
- **Subtype/assignability:** runtime object is `CreateCommand` or a compatible subtype.
- **Interface membership:** object implements a certain interface.
- **Declared parameter type:** the type written in `dispatch(Command)`, completely distinct from the three conditions above.

A check `instanceof CreateCommand` means **type compatibility**, not “strictly this single class”. If an exact type is needed, Java can check `obj != null && obj.getClass() == CreateCommand.class`. An AOP tool may provide its own notation, often with limitations imposed by the pointcut language and implementation.

### When does null match?

With `null`, `getClass()` cannot be called. Depending on the expression used, an `instanceof` check returns `false`. However, **do not generalize that every AOP DSL handles null like a Java `instanceof` check**; some languages have binding or type matching based on declared parameters and special rules for null.

In a custom-written matcher example, define it explicitly:

```java
static boolean isRuntimeString(Object value) {
    return value instanceof String;
}
```

This condition is `false` for `null`, integers, or other objects. It checks the **runtime** type without altering the declared signature.

### Interfaces, superclasses, and subclasses

Suppose a parameter is declared as `CharSequence` and invocations pass `StringBuilder` or `String`. A **declared-type** matcher selects the same method; a **runtime-type** matcher can distinguish them. Using `instanceof CharSequence` matches both. Using `value.getClass() == String.class` matches only `String` objects.

Choosing the right type predicate matters more than variable names or pointcut names.

## 5. Selecting by parameter value

A **value-based condition** uses the actual content/properties of an argument, for example:

```text
arg[0] instanceof String
AND arg[0] startsWith "VIP-"
```

Or:

```text
arg[0] instanceof PaymentRequest
AND arg[0].amount > 100000
```

This is **pseudocode**, not standard pointcut syntax. Some tools only allow **binding the argument** into advice and checking the value inside the advice; some tools support predicates/conditions at the match point; some tools only allow static matching and offer no value matching.

### Distinguishing “pointcut matches” from “advice checks a guard itself”

Two implementations may look similar in observation but differ in responsibility:

1. **Dynamic pointcut:** the AOP system evaluates the predicate on arguments; only when the condition is true is the corresponding advice applied.
2. **Broad pointcut + guard inside advice:** advice is invoked for many join points, then checks the condition itself and may skip performing additional behavior if false.

In approach 2, **advice is still entered**, so there can be overhead or other effects even when the main extra behavior is skipped. If the advice is `around` and falls through the guard, it must still proceed with the original call per contract; skipping the forwarding step can prevent business logic from running.

### When to select by value?

- Collecting **metrics tailored to a request group** whose data is sufficiently stable.
- Recording extra **tracing** information when a particular payload kind appears.
- Applying limits, filters, or checks at a well-defined boundary.
- Categorizing operations for auditing by a business label.

For **core business decisions** or **mandatory security**, ensure the rule is enforced at a trusted boundary with no bypass path. An AOP condition that only runs when calls pass through a proxy cannot protect all call paths if the target object can still be called directly.

## 6. Standalone Java 17+ example: one method, multiple runtime values

The example below uses a **Java Dynamic Proxy** and `InvocationHandler` to simulate a **static signature filter** combined with **runtime type** and **dynamic value conditions**. Each condition is an independent function, making clear what is known from metadata and what depends on each call.

**Important:** This is **a Java SE interception example**, not a general AOP pointcut language. A dynamic proxy only observes calls passing through the proxy for interface methods. With other AOP tools, parameter binding and supported execution points may differ.

Save file `RuntimeArgumentPointcutDemo.java` in UTF-8:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Arrays;

public class RuntimeArgumentPointcutDemo {
    interface Inbox {
        String accept(Object payload);
        String accept(String payload);
        String check(Object payload);
    }

    static final class InboxImpl implements Inbox {
        @Override
        public String accept(Object payload) {
            return "OBJECT:" + String.valueOf(payload);
        }

        @Override
        public String accept(String payload) {
            return "STRING:" + String.valueOf(payload);
        }

        @Override
        public String check(Object payload) {
            return "CHECK:" + String.valueOf(payload);
        }
    }

    // Static condition: select only the accept(Object) overload.
    static boolean matchesDeclaredMethod(Method method) {
        return method.getDeclaringClass() == Inbox.class
                && method.getName().equals("accept")
                && Arrays.equals(
                        method.getParameterTypes(),
                        new Class<?>[] { Object.class });
    }

    // Dynamic condition: actual object is a String.
    static boolean matchesRuntimeType(Object[] args) {
        return args != null
                && args.length == 1
                && args[0] instanceof String;
    }

    // Dynamic condition on String content.
    static boolean matchesValue(Object[] args) {
        return ((String) args[0]).startsWith("VIP-");
    }

    static Inbox withAdvice(Inbox target) {
        return (Inbox) Proxy.newProxyInstance(
                Inbox.class.getClassLoader(),
                new Class<?>[] { Inbox.class },
                (proxy, method, args) -> {
                    if (matchesDeclaredMethod(method)
                            && matchesRuntimeType(args)) {
                        System.out.println("[type] String");

                        // Cast is safe because matchesRuntimeType() returned true.
                        if (matchesValue(args)) {
                            System.out.println("[value] VIP");
                        }
                    }

                    try {
                        return method.invoke(target, args);
                    } catch (InvocationTargetException error) {
                        // Preserve the exception thrown by the target.
                        throw error.getCause();
                    }
                });
    }

    public static void main(String[] args) {
        Inbox target = new InboxImpl();
        Inbox proxy = withAdvice(target);

        System.out.println(proxy.accept((Object) "VIP-42"));
        System.out.println(proxy.accept((Object) "NORMAL-1"));
        System.out.println(proxy.accept((Object) 17));
        System.out.println(proxy.accept((Object) null));

        // Java selects the accept(String) overload at compile time.
        System.out.println(proxy.accept("VIP-99"));

        // Argument satisfies value condition, but method name differs.
        System.out.println(proxy.check((Object) "VIP-42"));
    }
}
```

Compile and run with Java 17 or later:

```bash
javac -encoding UTF-8 RuntimeArgumentPointcutDemo.java
java RuntimeArgumentPointcutDemo
```

**Exact standard output:**

```text
[type] String
[value] VIP
OBJECT:VIP-42
[type] String
OBJECT:NORMAL-1
OBJECT:17
OBJECT:null
STRING:VIP-99
CHECK:VIP-42
```

### Analysis of each call

| Call | Chosen overload | Payload runtime type | Value condition | Advice printed? |
| --- | --- | --- | --- | --- |
| `accept((Object) "VIP-42")` | `accept(Object)` | `String` | True | `[type]`, `[value]` |
| `accept((Object) "NORMAL-1")` | `accept(Object)` | `String` | False | Only `[type]` |
| `accept((Object) 17)` | `accept(Object)` | `Integer` (boxed) | Not evaluated | No |
| `accept((Object) null)` | `accept(Object)` | No object | Not evaluated | No |
| `accept("VIP-99")` | `accept(String)` | `String` | Not evaluated due to different method | No |
| `check((Object) "VIP-42")` | `check(Object)` | `String` | Not evaluated due to different name | No |

**Why cast `(Object)`?** In Java, overload resolution is based on the expression types at the call site. `accept("VIP-42")` selects `accept(String)`; `accept((Object) "VIP-42")` selects `accept(Object)`. Even though the runtime object in both is `String`, **the metadata of the selected method differs**. The cast intentionally forces passing a `String` through the `Object`-declared overload to illustrate the dynamic type check.

**Why no error on null?** `matchesRuntimeType` uses `instanceof String`, which returns `false` for `null`. Because of short-circuit `&&`, `matchesValue` runs only when the argument is definitely a `String`. The target method still receives `null`, and `String.valueOf(null)` returns `"null"`. If a guard is written incorrectly and casts/dereferences before checking null, the advice can throw an error before business logic runs.

**Why does `"VIP-99"` produce no advice output?** The call resolves to `accept(String)`; `matchesDeclaredMethod` allows only `accept(Object)`. Argument type/value conditions cannot alter the overload already selected by Java.

**Why does `check("VIP-42")` produce no advice output?** The static filter checks the name `accept`. Having an argument with the same type and value is not enough to match a pointcut belonging to another method.

### What is the “pointcut” in this example?

The proxy mechanism simply calls one shared `InvocationHandler`. `matchesDeclaredMethod` represents the static condition, while `matchesRuntimeType` and `matchesValue` represent two layers of dynamic conditions. Printing logs inside the handler is used to make the selection mechanism visible. In an engine with **true dynamic pointcuts**, a predicate can decide whether to invoke advice at all; the demo handler merely models a simplified setup.

## 7. Argument binding and parameter positions

Some AOP models allow **binding selected parameters** into advice variables to avoid manually reading an `Object[]` array. It is important to specify:

- **Index:** which parameter position (0, 1, ...).
- **Type:** what is declared and whether the actual argument matches the bound type.
- **Nullability:** whether null is allowed.
- **Per-call isolation:** bound values of this invocation must not mix with another invocation.
- **Matching condition:** type match only, or value match as well.

For example, a policy applying to:

```java
void transfer(String source, String destination, long amount)
```

To check a threshold on `amount`, the **third argument** (index 2) is the data to read. Mistaking index 0 or 1 can cause the advice to encounter the wrong type or inspect the wrong data.

**With a method selected by exact signature**, indices and types can usually be determined beforehand. With a wildcard like “any method with one arbitrary parameter”, you must check argument count and type before casting. A good binding mechanism can do this per the DSL's contract, though there is no universal guarantee that every system performs safe type conversions automatically.

## 8. Type matching, subtypes, and polymorphism

When a method declares an interface parameter:

```java
interface Event { }

final class CreatedEvent implements Event { }

final class DeletedEvent implements Event { }

void handle(Event event) { }
```

This is illustrative code. `handle(Event)` remains a single signature, yet each invocation can pass a different event kind.

Different matchers have distinct meanings:

```java
value instanceof CreatedEvent
value instanceof Event
value != null && value.getClass() == CreatedEvent.class
```

- `instanceof CreatedEvent` accepts objects of that type and compatible subtypes (if any).
- `instanceof Event` accepts many different implementations.
- Exact class comparison via `getClass() == ...` rejects subtypes and requires a prior null check.

If `CreatedEvent` is `final`, it has no normal subclasses; the example still clarifies the difference between **exact type** and **assignable type**.

### Generics and erasure

Suppose:

```java
void handle(java.util.List<String> messages)
```

At runtime, the generic `String` part is typically erased due to **type erasure**. An `ArrayList<String>` object does not have a distinct runtime class “ArrayList of String” that can be tested with `instanceof List<String>`; such an `instanceof` check on a parameterized generic type is illegal in Java. At runtime you can check `value instanceof java.util.List<?>`, but that **does not prove every element is a String**.

If a policy depends on element contents, data must be validated under an appropriate contract; do not perform unchecked casts and assume the JVM fully checks generic types. Iterating over elements solely for pointcut selection can also incur overhead, touch sensitive data, or encounter concurrently modified collections.

### Bridge methods and method metadata

When a generic method is overridden after erasure, the compiler may generate a **bridge method**. Bytecode/reflection-based AOP tools may see multiple methods representing one business intent. APIs such as `Method.isBridge()` and `Method.isSynthetic()` can help analyze them, but how an AOP system excludes or merges them has no universal rule. Real testing is needed to avoid duplicate or missed advice execution.

## 9. Value predicates must be especially careful with mutable state

Immutable types like `String` are relatively easy to handle. However, if an argument is a mutable object, the value used for matching **may change** before business logic uses it.

Example:

```java
// Illustrative pseudocode, not a standalone Java program.
if (request.amount > threshold) {
    runSpecialAdvice();
}
proceedWithTarget(request);
```

If another thread modifies `request.amount` between when the advice checks it and when the target processes it, the two sides can observe different values. This is the **time-of-check/time-of-use (TOCTOU)** problem.

Safer design patterns:

1. Use immutable request objects or an immutable snapshot shared between the check and execution.
2. Core business constraints must be verified at the trusted execution layer.
3. If atomicity is required, use appropriate synchronization/transactional strategies rather than relying on “already checked once in an aspect”.
4. Avoid predicates that read unexpectedly mutating data sources or create side effects.

**A value-based pointcut only describes an applicability condition at one point in time.** It does not automatically create locks, snapshots, or transactions.

## 10. Differences between method call and method execution

A **method call** pointcut can observe information at the caller location when an invocation is issued; **method execution** ties to the boundary where the target method actually begins running.

When using runtime argument conditions, you must know whether the engine permits accessing/binding arguments at that join point kind. Argument evaluation order, receiver resolution, and advice execution timing can differ by language and weaving mechanism.

Some scenarios:

- **An argument throws while being evaluated:** the target body may never be entered; target execution advice will not necessarily run.
- **Receiver is null:** there is no target instance to execute an instance method; do not assume a target execution join point occurs.
- **Reflection/callback:** the target method may execute via an indirect path without an explicit `target.method()` call site in source.
- **Proxy:** the handler sees calls through the proxy; direct calls to the target or calls from inside the target may bypass it.
- **Async:** a task-submitting method may return before the task finishes; conditions at call time do not equate to conditions when the task actually executes.

Do not treat parameter-based pointcuts as having an invariant “evaluated before everything” order. Consult your tool's semantics and test exceptions on both caller and callee sides.

## 11. Dynamic conditions and advice ordering

Suppose there are two concerns:

- `TraceAspect` applies to every execution of `handle(Event)`.
- `PriorityAspect` applies only if the argument satisfies a type or value predicate.

If the engine allows both, multiple execution sequences can exist:

```text
Trace.before
  Priority.before (if matched)
    Target.handle(...)
  Priority.after
Trace.after
```

or another order, depending on **precedence**. If `Trace` is the outer layer, trace metrics may include overhead from priority advice; reversing the order changes what is measured.

**Pointcuts decide where advice applies; precedence decides the order when multiple advices apply.** With around advice, whether original behavior executes depends on continuing per contract. Advice may skip or re-invoke an operation if supported; that decision must be managed carefully, especially for operations with side effects.

Dynamic conditions can also be evaluated **multiple times** if policies or mechanisms re-invoke a handler. Therefore, a predicate should **have no side effects**, produce predictable results for a given state, and avoid heavy I/O just to test matching.

## 12. Performance of type-based and value-based checks

Static filters by name/type/signature can be analyzed or optimized from metadata. Dynamic argument conditions require runtime information and therefore typically must be evaluated on relevant calls. There is no fixed overhead ratio across all mechanisms.

Costs can arise from:

- Runtime type checks, casts, or accessing object fields.
- Allocating intermediate objects, boxing/unboxing, reflection, or proxy dispatch.
- Predicates that parse data, traverse collections, or perform expensive computations.
- Writing logs/metrics directly inside advice, especially on high-frequency paths.
- Synchronization or fetching shared context under high concurrency.

The right optimization is to **limit how many join points undergo dynamic evaluation** using a sufficiently narrow static pointcut, then check type/value on the remaining calls. For example:

```text
method = Inbox.accept(Object)
AND runtimeArgument[0] is String
AND runtimeArgument[0] startsWith "VIP-"
```

is usually more sensible than running VIP payload parsing on **every method in the program**. Still, actual optimization order and caching capabilities depend on the engine; do not assume every engine automatically applies that filter order.

## 13. Mistakes with parameter types and values

### 13.1. Treating overload resolution as runtime value dispatch

In Java, `accept("VIP")` and `accept((Object) "VIP")` can select two different overloads. The runtime object being a `String` does not override compile-time overload selection. You must distinguish **static signature** from **runtime object type**.

### 13.2. Calling `getClass()` when a value is null

`null` has no runtime class. Calling `value.getClass()` throws `NullPointerException`. Guard before dereferencing; explicitly state null semantics in the policy rather than silently dropping it if the problem requires special null handling.

### 13.3. Assuming generic parameter types are fully enforced by the JVM

`List<String>` and `List<Integer>` can share the same runtime raw class. `instanceof List<?>` only confirms the object is a list, not the element type. Do not use unchecked casts as proof of a valid match.

### 13.4. Putting core business logic in AOP conditions without controlling bypass paths

A method can be called directly on the target, via self-invocation, or through an unwoven mechanism. If an aspect's value condition is the sole guard for a business/security invariant, those paths can slip past validation. Mandatory conditions should be enforced at comprehensive boundaries.

### 13.5. Using predicates with side effects

A predicate that writes data, sends notifications, or mutates arguments before returning a boolean causes the call to cease being purely a “selection check”. When rules or advices are re-evaluated, side effects can repeat. Keep predicates lightweight and predictable.

### 13.6. Neglecting concurrency checks

An aspect storing the “current argument” in a shared mutable instance field can mix data across threads. Per-invocation data should travel via local variables, bound parameters, or proper context propagation mechanisms. Especially with async code, do not assume caller thread data transfers to other tasks automatically.

### 13.7. Logging entire arguments

Value-based pointcuts often tempt advice authors to print entire payloads for debugging. Arguments may contain tokens, passwords, personal information, or unnecessary data. Create controlled audit/metric fields, avoid unbounded-cardinality label strings, and check data privacy policies.

### 13.8. Equating “advice logged nothing” with “pointcut did not match”

In a broad-pointcut + guard approach, advice may **have already run** and decided not to log. Concluding whether a pointcut matched solely from stdout leads to easy mistakes. Tests should separate: did the matcher/engine select the join point, did the handler enter, was the guard true, and did the extra behavior occur.

## 14. Testing conditional join points

A good test suite should cover **declared types**, **runtime types**, **values**, and **call paths**.

| Scenario | What to verify |
| --- | --- |
| `accept(Object)` receives VIP `String` | Static filter matches; type matches; value matches. |
| `accept(Object)` receives normal `String` | Type matches; value does not match. |
| `accept(Object)` receives `Integer` | Overload matches; runtime type does not match. |
| `accept(Object)` receives `null` | Does not dereference null; semantics match contract. |
| `accept(String)` receives VIP string | Distinguishes overload by declared signature. |
| `check(Object)` receives VIP string | Different method name so static filter rejects. |
| Direct call to target | May bypass proxy; do not claim policy is enforced. |
| Mutable object changes state | Do predicate and target observe the same snapshot/semantics? |
| Concurrent calls across threads | No data mixing between invocations. |
| Target throws exception | Handler does not swallow errors against contract. |
| Multiple advices match together | Order, proceed count, and context data are accurate. |
| Reflection or inherited methods | Covered under the actual weaving mechanism? |

### Separating three levels of tests

1. **Matcher unit tests:** given `Method` and argument fixtures, verify static and dynamic predicates independently.
2. **Interception/weaving integration tests:** invoke through the active AOP mechanism and confirm advice runs or does not run on key paths.
3. **Behavioral tests:** confirm return values, errors, target execution counts, and data policies remain intact.

One positive match test is insufficient; test both **false positives** (running at unwanted points) and **false negatives** (missing points that should apply).

## 15. When should you select by parameter?

**Select by runtime type** when a broad contract accepts multiple subtypes, a concern targets only one subset of subtypes, and the engine can accurately observe/bind arguments. For example, generic handlers accepting an event interface where metrics need to isolate an important event type.

**Select by value** when extra behavior is truly needed only under specific data states/groups, the condition is stable, and checking cost is reasonable. For instance, tagging tracing for priority requests while respecting privacy and cardinality limits.

**Do not force AOP to do everything** if the condition is a complex business domain rule governing primary outcomes, requires transactions/locks/snapshots, or must always be visible at the call site. In such cases, an explicit domain function, policy component, or validation at a trusted boundary is easier to control. AOP can continue handling cross-cutting observation/auditing around that logic.

### Design checklist

- **Join point:** Is call, execution, or another point supported by the engine?
- **Static filter:** Is it narrowed accurately enough by type/name/signature?
- **Runtime type:** Match exact class, subtype, or interface? How is null handled?
- **Value:** Is the condition pure, cheap, and stable over time?
- **Binding:** Are parameter index, cast type, and data lifetime accurate?
- **Semantics:** Does advice only observe or can it alter flow, result, or exceptions?
- **Coverage:** Can direct, internal, reflection, or async calls bypass advice?
- **Privacy:** Is unnecessary argument data printed or stored?
- **Tests:** Are match, non-match, error, null, and concurrency cases tested?

## 16. Practice exercises

1. In `RuntimeArgumentPointcutDemo.java`, change the value condition from `startsWith("VIP-")` to `endsWith("-42")`. Predict the exact `[value]` lines and run to verify.
2. Modify `matchesDeclaredMethod` to select `accept(String)` instead of `accept(Object)`. Why does `accept("VIP-99")` start logging while `accept((Object) "VIP-42")` does not?
3. Add an `accept(Integer)` overload. Distinguish `accept(17)` from `accept((Object) 17)` via overload resolution and runtime type.
4. Replace `instanceof String` with an exact type check using `getClass()` after checking null first. Does the output change in this example?
5. Write a matcher for `process(Number)` that records metrics only when the runtime object is `Integer` and positive. If the argument is a `Long` with the same numeric value, should it match? State the contract clearly.
6. Create a request class with a mutable `priority` field. Explain the risk if `priority` is modified between when the pointcut checks it and when the target processes it.
7. Add a test calling the target directly to demonstrate the proxy handler does not observe that call path.
8. Create a predicate with a counter recording evaluation count, run multiple calls, and explain why that counter does not necessarily equal the target execution count in every AOP system.
9. Build a table covering all three axes: declared type, runtime type, and actual value. Write at least two matching cases and four non-matching cases for a specific priority policy.
10. Propose how to measure completion time of an async task if a method returns `CompletableFuture` immediately after submitting work; state what additional point needs to be observed beyond call time.

**Self-check:** Does a runtime `String` turn `accept(Object)` into `accept(String)`? With `null`, can `getClass()` be called to match type? Does `instanceof List<?>` prove all elements are `String`? Why can a value-based matcher change results across two calls to the same method? If the target is called without going through a proxy, is the advice policy guaranteed to run?

## Conclusion

Parameter-based pointcuts extend selection capability from **static** method metadata to **per-invocation context**. You must distinguish **declared parameter type**, **runtime object type**, and **actual value**; verify that the engine supports appropriate binding or dynamic conditions; and handle overloads, null, generics, mutability, and concurrency properly. A good design typically **narrows the join point set with static conditions first**, then evaluates runtime conditions within the necessary scope, while testing real interception paths and enforcing critical invariants at trusted boundaries.
