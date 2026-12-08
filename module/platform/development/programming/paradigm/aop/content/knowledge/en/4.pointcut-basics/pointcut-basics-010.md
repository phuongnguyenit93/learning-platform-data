# Selecting Overloaded Methods and Avoiding Unintended Matches with AOP Pointcuts

**Method overloading** allows multiple methods to share the same name while differing in parameter lists. This is a common Java mechanism for offering multiple ways to call a feature. However, in Aspect-Oriented Programming (**AOP**), selecting a pointcut solely by **method name** easily intercepts multiple overloads that have different purposes, data, constraints, and side effects.

For example, a payment-handling class has both `pay(String orderId)` and `pay(String orderId, boolean retry)`. If an auditing aspect is required to apply **only to the single-parameter operation**, a pointcut like "every method named `pay`" is too broad: it can match the two-parameter version too. Misapplying a retry, rate-limiting, security, or result-transformation policy can even break business contracts.

This article covers how to **select the right overload by signature**, recognize tricky scenarios such as `null`, primitives, varargs, generics, inheritance, bridge methods, and differences between **call site** and **execution site**. Pointcut syntax is illustrated with an AOP model supporting method-selection conditions; traits outside standard Java will be noted explicitly. A standalone Java 17 example verifies actual runtime behavior.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain what overloading is in Java and distinguish it from overriding.
2. Determine the set of methods a pointcut is expected to select, based on **name + parameter count + order + types**, instead of looking only at the name.
3. Distinguish a **method's declared signature** from the **actual runtime type of passed values**, especially when an argument is `null` or a polymorphic object.
4. Understand why **method call** and **method execution** points may require different conditions in an AOP model.
5. Identify risks when using wildcards, varargs, generic erasure, bridge methods, method inheritance, or proxies.
6. Write explicit signature filters and test both methods that **must match** and those that **must not match**.
7. Preserve return values, exceptions, and side effects of overloads when advice is purely observational.

## 2. Understanding Overloading Correctly in Java

Consider an information formatter:

```java
class Formatter {
    String format(String text) { return "text=" + text; }
    String format(Object value) { return "object=" + value; }
    String format(String text, int times) { return "batch=" + text + ":" + times; }
}
```

This is an **illustrative snippet**, not a standalone program. Three methods share the name `format` yet differ in **parameter lists**:

| Illustrative Signature | Parameter Count | Types in Order |
| --- | ---: | --- |
| `format(String)` | 1 | `String` |
| `format(Object)` | 1 | `Object` |
| `format(String, int)` | 2 | `String`, `int` |

In Java, identifying overloads depends on **parameter types and their order**. Parameter names do not distinguish overloads. Changing only the **return type** also does not produce a valid overload when name and parameter list match.

The following is invalid if both declarations sit in the same class:

```java
int count(String item) { return 1; }
long count(String item) { return 1L; } // Compile error: duplicate signature.
```

Both have `count(String)`. Return type matters when verifying contracts or attaching advice, yet it is **not the key distinguishing overloads** between these two declarations.

### 2.1. Overloading and Overriding Differ

- **Overloading:** same name, different parameter lists; Java selects the right version primarily at **compile time** based on expression types and overload-resolution rules.
- **Overriding:** a subclass supplies an implementation for a method with an overriding relationship to a superclass/interface method; for dynamically dispatched instance methods, **which implementation runs** is decided at runtime by the receiving object.

Example:

```java
class Parent {
    String use(Object value) { return "parent-object"; }
    String use(String value) { return "parent-string"; }
}
class Child extends Parent {
    @Override
    String use(Object value) { return "child-object"; }
}
```

With `Parent item = new Child()`, calling `item.use((Object) "x")` selects the `use(Object)` signature and then executes the overriding version in `Child`. Meanwhile `item.use("x")` selects `use(String)` and uses the implementation inherited from `Parent`. When writing a pointcut, you must ask **which signature**, **which join point kind**, and **which code actually runs**.

## 3. Why Do Name-Only Pointcuts Easily Mismatch?

Suppose a service has:

```java
void submit(String orderId);
void submit(String orderId, int copies);
void submit(Object payload);
```

A pointcut with the idea "every method named `submit`" will not distinguish three behaviors:

- `submit(String)` may be the path for processing a verified single order;
- `submit(String, int)` may be an operation creating multiple copies or running a batch;
- `submit(Object)` may be a generic intake port requiring different input type checks.

Misapplying **technical logging** can cause redundant logs. Misapplying **mandatory auditing**, **retry**, **access control**, or **rate limiting** can be much more serious: missing events, duplicating side effects, or blocking valid operations.

The issue does not lie in Java's overloading feature; it lies in the **pointcut expressing insufficient selection conditions** relative to the policy requirement.

### 3.1. Three Sets to Keep Separate

When evaluating a pointcut, distinguish three sets:

1. **Desired set:** business operations the policy is designed to apply to.
2. **Expression-matched set:** join points actually selected by the pointcut syntax in the AOP model.
3. **Runtime-effective set:** join points that both match and fall within weaving scope or actually pass through proxies/interceptors.

An expression with the right signature applied on a path bypassing a proxy still will not run advice. Conversely, a working weaving mechanism can still hit the wrong methods when the pointcut uses overly broad parameter patterns. You must verify **both the filter and the execution mechanism**.

## 4. How to Select an Overload by Exact Signature

A basic condition can consist of:

```text
join point kind
    AND type/class/package scope
    AND method name
    AND parameter count
    AND type of each parameter in exact order
    AND additional conditions (if needed)
```

For a requirement "measure only handling a single `String` order code," the ideal condition should specify `submit(String)`. Do not widen it to `submit(Object)` even if at runtime the argument might also be a `String`.

### 4.1. AspectJ-Specific Pointcut Syntax Examples

In an AOP model with an `execution` designator like AspectJ, these two illustrative expressions mean different things:

```text
execution(* example.orders.OrderService.submit(java.lang.String))
execution(* example.orders.OrderService.submit(..))
```

- The **first** expression selects execution points having **one parameter declared as `String`** on the specified type and name pattern.
- The **second** uses `..` to accept **any parameter list**, so it can select overloads `submit()`, `submit(String)`, `submit(Object)`, and `submit(String, int)` if those executions belong to the matching type set.

The notation above is **not plain Java**, cannot run with `javac`, and is not a guarantee that every AOP technology uses that syntax. When using a concrete tool, verify how it interprets types, scope, wildcards, and inherited methods.

A condition matching strictly two parameters can be expressed as:

```text
execution(* example.orders.OrderService.submit(java.lang.String, int))
```

Swapping parameter order or changing `int` to `java.lang.Integer` creates a **different signature**. Similarity in business meaning does not make them equivalent when filtering by declared types.

### 4.2. Selecting the Right Class or Role

A method-name expression can match the same name across different classes. Thus, beyond the parameter list, you usually must specify **declaring class**, **target type**, **business interface**, **package**, or **component role**.

For example, both `OrderService` and `ReportService` have `submit(String)`, yet only `OrderService` requires order auditing. An expression using a wildcard for any type having `submit(String)` will be too broad.

Distinguish between a type name **written in the expression** and the technology's matching behavior for inherited types, runtime types, or proxies. Do not assume from expression text alone that every call on an object with that name is intercepted.

### 4.3. Selecting by Contract Instead of Coincidental Name Match

If multiple classes implement an `AuditedCommand` interface with `execute(Command)`, scoping by **interface role and signature** can be clearer than selecting the name `execute` system-wide.

Still, an object may simultaneously implement multiple interfaces or own multiple `execute` overloads. When using type/interface as a condition, you must still decide **call site vs. execution site**, **which signature**, and **which paths the AOP mechanism supports**.

## 5. Compiler Overload Selection Does Not Depend Entirely on Runtime Type

A common misconception is that a variable holding a `String` object **automatically** routes calls on that variable to the `String` overload.

Consider:

```java
void accept(String value);
void accept(Object value);
```

The following calls express different selections:

```java
accept("A");             // Selects accept(String).
accept((Object) "A");    // Selects accept(Object).
Object value = "A";
accept(value);           // Selects accept(Object).
accept(null);            // Selects accept(String): more specific than Object.
```

This is **illustrative code** inside a context declaring those methods. Overload selection in Java relies on **compile-time expression types**, applicability of candidates, and most-specific method rules. Once the signature is chosen, dynamic dispatch can pick the appropriate **overriding implementation** at runtime.

### 5.1. `null` Can Pick an Overload or Make a Call Ambiguous

With `accept(String)` and `accept(Object)`, `accept(null)` is valid and selects `String` because `String` is more specific than `Object`.

Yet if two overloads have no more-specific relationship:

```java
void check(String value);
void check(Integer value);

// check(null);  // Compile error: both check(String) and check(Integer) are applicable.
check((String) null);    // Selects check(String).
check((Integer) null);   // Selects check(Integer).
```

These declarations and calls are **illustrative**, and must sit in a valid Java context. An explicit cast resolves ambiguity at the **call site**. A pointcut selecting the `check(String)` signature does not need to guess what type a `null` value has: it selects by **declared method**.

### 5.2. `int`, `Integer`, Widening, and Boxing

These signatures are distinct:

```java
void record(int code);
void record(Integer code);
void record(long code);
```

Java has overload-applicability rules involving type conversions, primitive widening, and boxing/unboxing. Do not guess from `record(1)` alone that every integer-related overload gets called. With these exact three declarations, `record(1)` selects `record(int)` because it is a direct match.

Meanwhile `Integer boxed = 1; record(boxed)` selects `record(Integer)` in this context. If a pointcut specifies only `int`, it is **not synonymous** with selecting the `Integer` version too.

Analyzing **which overload is chosen** must follow language rules and the specific candidate set. Analyzing **which join point is selected** next depends on pointcut syntax and interception point kind.

### 5.3. Parameter Order Is an Important Part of the Pattern

`send(String destination, int priority)` and `send(int priority, String destination)` are two distinct overloads. A pattern checking only "contains `String` and `int`" while ignoring order fails to express the full signature.

Variable names `destination` or `priority` play no role in resolving overloads; you must check **types in exact positions**.

## 6. Runnable Java 17 Example: Logging Only for `submit(String)`

To observe the consequences of broad vs. narrow pointcuts without external libraries, this example uses a **JDK dynamic proxy** as an interface call interceptor. The filter here uses reflection to select **exact method signatures**; it illustrates pointcut thinking, though it is not a weaver intercepting every execution point in the JVM.

Create file `OverloadPointcutDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Arrays;

public class OverloadPointcutDemo {
    interface SubmissionPort {
        String submit(String code);
        String submit(Object payload);
        String submit(String code, int copies);
    }

    static final class SubmissionService implements SubmissionPort {
        @Override
        public String submit(String code) {
            return "text:" + code;
        }

        @Override
        public String submit(Object payload) {
            return "object:" + payload;
        }

        @Override
        public String submit(String code, int copies) {
            return "batch:" + code + ":" + copies;
        }
    }

    static boolean selected(Method method) {
        return method.getName().equals("submit")
                && Arrays.equals(
                        method.getParameterTypes(),
                        new Class<?>[] { String.class });
    }

    static SubmissionPort observe(SubmissionPort target) {
        return (SubmissionPort) Proxy.newProxyInstance(
                SubmissionPort.class.getClassLoader(),
                new Class<?>[] { SubmissionPort.class },
                (proxy, method, args) -> {
                    if (selected(method)) {
                        System.out.println("[AUDIT] submit(String)");
                    }

                    try {
                        return method.invoke(target, args);
                    } catch (InvocationTargetException ex) {
                        throw ex.getCause();
                    }
                });
    }

    public static void main(String[] args) {
        SubmissionPort port = observe(new SubmissionService());

        System.out.println(port.submit("A"));
        System.out.println(port.submit((Object) "A"));
        System.out.println(port.submit("B", 2));
        System.out.println(port.submit(null));
        System.out.println(new SubmissionService().submit("C"));
    }
}
```

Compile and run from the directory containing the file:

```bash
javac -encoding UTF-8 OverloadPointcutDemo.java
java OverloadPointcutDemo
```

Exact output:

```text
[AUDIT] submit(String)
text:A
object:A
batch:B:2
[AUDIT] submit(String)
text:null
text:C
```

**Line-by-line analysis:**

1. `port.submit("A")` selects `submit(String)`: the filter matches, prints `[AUDIT]`, and the program returns `text:A`.
2. `port.submit((Object) "A")` selects `submit(Object)` even though the actual object is `String`: the **declared parameter** filter does not match, so it prints only `object:A`.
3. `port.submit("B", 2)` selects the two-parameter overload; `Arrays.equals` returns `false` because the parameter list is not strictly one `String`.
4. `port.submit(null)` selects `submit(String)` because `String` is more specific than `Object`; the filter matches. String concatenation produces `text:null`.
5. `new SubmissionService().submit("C")` calls the target object **directly**, bypassing the proxy so `[AUDIT]` is not printed, even though the signature is `submit(String)`.

**Key takeaway:** `method.getParameterTypes()` returns the **parameter types declared in the signature**, not the types of values inside the `args` array. That is why a policy observing one overload should not decide via `args[0] instanceof String`. For `submit(Object)` passed `"A"`, checking runtime value type misses the intended target.

Checking with `Arrays.equals` fits this reflection example. A real pointcut language has its own syntax and matching rules; learn **its specification** rather than treating this Java snippet as a universal pointcut parser.

### 6.1. What Happens If Only Name Is Checked?

If `selected` is replaced with:

```java
return method.getName().equals("submit");
```

then all three overloads are selected when called through the proxy. In this example, two extra `[AUDIT]` lines appear corresponding to `submit(Object)` and `submit(String, int)`. However, the direct call `new SubmissionService().submit("C")` still **bypasses the proxy**. Two independent issues are:

- **Overly broad pointcut:** matches unintended overloads.
- **Uncovered interception path:** calls bypass the proxy.

Each problem must be solved at its root cause; narrowing the pointcut does not fix bypassed paths, and routing every caller through a proxy does not make a loose pointcut accurate.

### 6.2. Preserving Contracts When Advice Only Observes

The example prints only one line before forwarding the call and returning the result. When reflection wraps a target error inside `InvocationTargetException`, the handler rethrows `getCause()` to preserve the original exception.

In real systems, monitoring advice should avoid:

- Calling `method.invoke` multiple times without a safe retry design.
- Swapping return results across overloads with differing contracts.
- Turning exceptions into success or swallowing errors.
- Logging sensitive arguments in full.
- Misapplying a retry policy onto an overload whose side effects differ from the intended overload.

## 7. Multiple Matching Styles: Declared Type, Runtime Value, and Context

"A method accepting `String`" can be interpreted in several non-equivalent ways:

| Interpretation | Condition to Check | Case `submit(Object)` Passed `"A"` |
| --- | --- | --- |
| **Declared signature** | First parameter declared as `String` | No match |
| **Runtime argument** | Value actually passed is a `String` | May match under runtime condition |
| **Target object type** | Receiving object belongs to a certain kind or role | Depends on object, not specific overload |
| **Lexical location** | Call site / method resides in specified code area | Depends on where join point sits |
| **Method name** | Name is `submit` | Matches if no parameter condition added |

Many AOP models distinguish conditions based on **static signature** from conditions on **runtime arguments**. In a concrete pointcut language, syntax for binding/matching arguments may differ from syntax for selecting method signatures. If the lesson goal is "select the `submit(String)` overload," rely on the signature; using runtime value types as the criterion will mistakenly select `submit(Object)` whenever a caller passes a string.

### 7.1. Declared Parameter Types vs. Return Type

Not all method patterns care only about parameter lists. A pointcut can add conditions on return type, visibility, annotations, declaring type, and other properties depending on the tool.

Keep two distinct facts in mind:

- **Java distinguishes valid overloads by parameter list**; you cannot declare another overload solely by changing the return type.
- **A pointcut expression can still use return type as an extra filter** if supported by the AOP model.

Do not conclude that return types are meaningless to every pointcut merely because they do not distinguish Java overloads.

### 7.2. Parameters Declared on Interface vs. Implementation Class

In the proxy example, the `Method` passed to the handler normally describes the called interface method. When working with weaving at target execution sites, the join point may attach to a method declared or implemented in another class.

If a tool selects by `declaring type`, `target type`, superclass, or runtime object type, the point set varies across subclasses, interfaces, multi-level inheritance, and proxies. Test actual implementing classes and document **which type is being matched**.

## 8. Method Call and Method Execution: Where Is the Overload Selected?

Suppose:

```java
class Receiver {
    void process(String text) { }
    void process(Object value) { }
}
```

Caller-side code performs:

```java
Receiver receiver = new Receiver();
Object input = "A";
receiver.process(input); // Selects process(Object) signature.
```

This is an **illustrative snippet**.

In an AOP model supporting both:

- **Method call join point:** the call point on the caller's code side. Can filter by call origin, chosen signature, and other conditions.
- **Method execution join point:** the method execution point on the target side. Can filter by executing type/member and target code scope.

In the example, the call carries signature `process(Object)`, regardless of `input` holding a `String` object. If a subclass overrides `process(Object)`, dynamic dispatch can route to the subclass implementation. Pointcut conditions on the call side and execution side are therefore **not necessarily equivalent**, especially when considering call origin, declaration site, inheritance, and multiple implementations.

A proxy-based mechanism may observe only calls passing through the proxy. A mechanism weaving directly into class bytecode may support other join point kinds. Do not assume all advice styles install in the same way.

### 8.1. Avoid Misunderstanding Internal Self-Calls

When a method of the same object calls `this.process("A")`, the compiler still chooses the overload based on expression types. Yet with a proxy wrapping the outside of the object, this internal path usually **does not route back through the proxy**; it may skip advice even though the `process(String)` signature matches completely.

The issue here is **effective scope**, not overload resolution. If internal calls must be intercepted, pick a mechanism with suitable join points or place the policy at a clear boundary that all paths traverse.

## 9. Varargs: A Source of Overly Broad Matches

Java allows variable-length parameters:

```java
void send(String... messages) { }
```

At the JVM/reflection declaration level, varargs is represented as an **array parameter** (`String[]` in this case) accompanied by varargs metadata. A call like `send("A", "B")` is compiler sugar at the call site; it does not mean runtime has a two-parameter `String, String` overload.

If `send(String)` also exists, an ordinary call `send("A")` will prefer the fixed-arity overload during overload resolution, while `send("A", "B")` uses varargs.

For pointcuts:

- **A varargs signature** appears as an array parameter at the method-descriptor level.
- **The argument count written at a call site** can differ from the method's declared parameter count.
- A wildcard for parameter lists can match both `send(String)` and `send(String...)` even when the two APIs have different meanings.

When precision is needed, check whether the tool uses source-level varargs semantics or bytecode descriptors, and test how expressions match the corresponding methods.

## 10. Generics, Type Erasure, and Bridge Methods

Java performs **type erasure** during compilation for most generic type information. For example:

```java
interface Handler<T> {
    T handle(T value);
}

class TextHandler implements Handler<String> {
    @Override
    public String handle(String value) {
        return value.trim();
    }
}
```

This is an illustrative snippet. At the bytecode level, compatibility between the interface's generic method and the implementing class's specialized method can cause the compiler to generate a synthetic **bridge method** to preserve polymorphic semantics after erasure.

Consequences for AOP:

1. In source code you see `handle(String)`, yet reflection or a bytecode weaver may see **an additional synthetic/bridge method** associated with `handle(Object)`, depending on implementation and observation point.
2. A pointcut filtering solely by name `handle` or too broadly by parameter types may record an inaccurate count if the mechanism selects both bridge and implementation paths.
3. Some tools handle bridge/synthetic methods specially; some expose them as separate execution points. **There is no universal rule that a single call always triggers advice twice.**

When inspecting with reflection, `Method.isBridge()` and `Method.isSynthetic()` help identify certain compiler-generated methods. Still, deciding whether to exclude them from a pointcut depends on the semantics to monitor and the capabilities of the mechanism in use.

### 10.1. Cannot Overload Generic Types Whose Erased Parameter Types Match

Two declarations like:

```java
void inspect(java.util.List<String> values) { }
void inspect(java.util.List<Integer> values) { } // Invalid: same erasure.
```

cannot coexist as two overloads in a single Java class. Both erase to parameter lists equivalent to `List` at the JVM level. A pointcut likewise cannot rely on an overload that cannot exist in a valid program.

When a program truly has overloads with different bytecode parameter lists, select the right signature after accounting for compilation and compiler-generated methods.

## 11. Inheritance, Overriding, and Multiple Receiver Types

A method can be inherited without redeclaration. For example, a subclass inherits `process(String)` from its superclass while overriding `process(Object)` itself. A reader inspecting only the subclass can miss inherited overloads.

Furthermore, if an interface declares `submit(String)` and an implementing class provides the same signature, pointcuts scoped by **interface**, **implementing class type**, or **lexical code location** can match differently depending on join point kind.

When evaluating:

- Identify the set of methods Java treats as accessible on the **compile-time type of the receiver variable**.
- Identify the signature selected for each call.
- Identify the actual target method dispatched.
- Identify which join point kinds the technology supports and where code is woven.
- Confirm calls pass through the necessary AOP mechanism.

Applications with many subclasses, decorators, or proxies need these path checks even more. **Method name + visible class name** is not enough to prove advice matches the right overload.

## 12. Overloads and Annotations

Some systems organize policies using annotations placed on methods. This is a way of expressing intent to apply a policy:

```java
import java.lang.annotation.*;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Observed { }

class TransferPort {
    @Observed
    void transfer(String account) { }

    void transfer(String account, int retries) { }
}
```

This is an **illustrative** snippet, not a full weaving example. The `@Observed` annotation sits only on `transfer(String)`; the two-parameter overload does not automatically inherit that annotation.

If a pointcut selects by method annotation, check **whether annotations are read from interface declarations, implementing classes, or another lookup rule**. You cannot assume an annotation on one overload, interface, or superclass automatically applies to another overload.

Annotations can make scope easier to read, yet you still must verify the execution mechanism and call paths that bypass proxies or remain unwoven.

## 13. Building a Safe Pointcut Step by Step

### Step 1 — State the Requirement at the Business Level

Example: "Record an audit event when executing `approve(String id)` on the approval port; do not record `approve(String id, boolean force)` and do not record same-named methods in reporting."

This is more specific than "log all calls to `approve`."

### Step 2 — List Relevant Overloads

Sample table:

| Method | Apply? | Reason |
| --- | --- | --- |
| `ApprovalPort.approve(String)` | Yes | Exact core operation needing audit |
| `ApprovalPort.approve(String, boolean)` | No | Special operation path, different policy |
| `ApprovalPort.approve(Object)` | No | Generic port with different contract |
| `ReportPort.approve(String)` | No | Same name, different component |
| `ApprovalPort.approve(Integer)` | No | Different declared type |

If the true requirement is "every approval operation must be audited," the list **must be expanded intentionally**, not narrowed arbitrarily to cut down logs.

### Step 3 — Choose the Join Point Kind

Do you need to observe **method execution** or **call site**? If the technology intercepts only via proxies, can you ensure all callers use the proxy? If you want to intercept call join points in a caller package, does the tool support that point kind?

This is a mechanism choice that wildcards cannot solve on their own.

### Step 4 — Choose a Narrow Filter

Combine join point kind, type scope, name, parameter count, and parameter types in order. Use wildcards only along dimensions permitted to widen. Even when filtering by annotation or interface, still verify overloads and runtime types.

### Step 5 — Add Reasoned Exclusions

Exclude the aspect's own code, internal monitors, or auxiliary components outside the policy. Avoid starting from "everything" and adding endless exclusions; a small, clear inclusion condition is usually easier to audit.

### Step 6 — Test Matching and Non-Matching Cases

Do not test only that `approve("A")` gets advice. Prove that `approve("A", true)`, `approve((Object) "A")`, same-named methods on other classes, and bypass paths **are not mistakenly intercepted**, unless design requires otherwise.

### Step 7 — Check Return Values and Side Effects

Even a sound filter can break behavior if advice blocks calls, modifies arguments, or runs tasks multiple times. For purely observational policies, forwarding original return values and errors is usually appropriate. For security or transactional policies, verify every mandatory access path is covered.

## 14. Very Common Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Filtering only by method name | Every overload sharing the name can be selected | Filter full parameter type list and type scope |
| Using `..` wildcard unconditionally | Matches any parameter count and types in models with that syntax | Use only when intentionally including all overloads |
| Relying on `args[0] instanceof String` to pick `submit(String)` | `submit(Object)` can still receive a `String` object | Select by declared signature |
| Treating `null` as a distinct overload | `null` carries no independent method type | Analyze compiler rules and cast explicitly when needed |
| Treating `int` and `Integer` as one signature | They are two distinct types | Verify primitive/boxed types and parameter order |
| Treating varargs as arbitrary parameter counts in method descriptors | Varargs are represented as arrays | Check real signature and how the tool handles varargs |
| Ignoring generic erasure and bridge methods | Bytecode may contain synthetic methods | Inspect actual methods and tool semantics |
| Confusing overloading with overriding | Signature selection and implementation selection are two stages | Check caller expression types, runtime type, and join point |
| Testing only the selected overload | Unintended matches go undetected | Write negative tests for remaining overloads |
| Believing a pointcut match guarantees advice runs | Proxies/bytecode weaving have their own scope | Test real calls and woven artifacts |
| Applying a shared retry policy across all overloads | May retry operations with unsafe side effects | Classify contracts and idempotency separately |

## 15. Testing Pointcuts: Positive and Negative Assertion Matrix

A useful test suite verifies both that **the policy applies in the right places** and **does not apply outside them**.

| Case | Expected If Selecting Only `submit(String)` |
| --- | --- |
| `submit("A")` | Advice runs |
| `submit((Object) "A")` | No advice |
| `submit("A", 2)` | No advice |
| `submit(null)` when only `String` and `Object` overloads exist | Advice runs because `String` is chosen |
| `submit((Object) null)` | No advice |
| `ReportService.submit(String)` outside type scope | No advice |
| Direct call to raw target under a proxy mechanism | No proxy advice; document limitation |
| `this.submit("A")` call inside target with only an outer proxy | Usually bypasses proxy; verify |
| Subclass overriding `submit(String)` | Check join point semantics and implementation mechanism |
| Dynamic aspect conditions or reloaded classes | Verify pointcut and interception path remain accurate |

Some test cases must also verify **return values, exceptions**, and target invocation counts, because "advice ran" does not prove the policy introduces no side effects.

### 15.1. If Logs Appear on an Out-of-Scope Overload

Diagnose in order:

1. Capture the actual method signature called by inspecting name, parameter types, and declaring type; do not look only at runtime data types.
2. Check wildcards in the pointcut: did it select an arbitrary parameter list?
3. Check whether `args`, target type, or annotation filters widened the matched set beyond intent.
4. Check the difference between overloading and overriding, including inherited methods.
5. Check whether multiple aspects or two proxy layers intercept together.
6. Check bridge/synthetic methods and call forwarding if relevant to the technology.
7. Fix the rule, then test **methods that must not be selected** as well.

### 15.2. If Logs Are Missing on the Right Signature Overload

Do not immediately add a wildcard. Check first:

- Did the call actually select the expected signature at compile time?
- Is the requested join point kind supported by the technology?
- Was the method called via proxy or directly on the raw target?
- Is the class containing the execution point inside weaving scope?
- Does the method belong to the type/package/annotation the filter actually inspects?
- Are internal self-calls, reflection paths, or another class being used?
- Did an earlier advice short-circuit the chain, alter execution flow, or throw an error?

Widening the pointcut can mask why interception failed and introduce unintended matches.

## 16. Advanced Scenario: When API Changes Alter Pointcut Meaning

Suppose initially there is only `save(String id)`. A later version adds `save(String id, boolean overwrite)`. If the old pointcut was "all `save(..)`," the policy immediately starts applying to the new method without anyone deliberately editing the pointcut. This is a **scope shift caused by API evolution**, even though the aspect itself did not change.

Conversely, if the pointcut selected `save(String)` strictly, the new version is not audited automatically. If every data-write operation must be audited, re-evaluate requirements, update the policy intentionally, and add tests.

Therefore, when adding an overload, ask:

- Does the new overload share the same contract for security, metrics, auditing, timeouts, and retries?
- Does it have the same success/failure boundaries and repeatability?
- Does the existing pointcut expand automatically or require updating? Does that expansion match policy?
- Are there tests guarding the list of methods that must/must not be intercepted?

A **narrow pointcut** reduces accidental matches, yet does not automatically keep policy complete as the system evolves. Manage AOP scope as part of the API contract.

## 17. Practice Exercises

### Exercise 1 — Predict Java Overload Resolution

Given:

```java
void print(String value);
void print(Object value);
```

Analyze `print("x")`, `print((Object) "x")`, `print(null)`, and `Object x = "x"; print(x)`. Which method is selected?

**Answer:** `print(String)`, `print(Object)`, `print(String)`, and `print(Object)` respectively. Compile-time expression type matters more than the runtime type of the object held in an `Object` variable.

### Exercise 2 — Check an Overly Broad Pointcut

A class has `charge(String)`, `charge(String, int)`, and `charge(Object)`. A pointcut selects every method named `charge` with any parameter list. The requirement is to log only the single `String` version. What is wrong and how should it be fixed?

**Answer:** The pointcut is too broad because it selects both unwanted overloads. Add conditions matching exact declared types, parameter count and order, type/class bounds, and negative tests for the other two overloads.

### Exercise 3 — Misleading Runtime Type

A filter checks `args[0] instanceof String`. A caller executes `send((Object) "A")`. If the class has both `send(String)` and `send(Object)`, does the filter guarantee selecting only `send(String)`?

**Answer:** No. The call resolves to `send(Object)`, yet the runtime argument is a `String`, so `instanceof` can evaluate to true. Select by declared signature if the goal is the `String` overload.

### Exercise 4 — `null` and Ambiguity

A class has `verify(String)` and `verify(Integer)`. Why does `verify(null)` fail to compile? How do you select a definite overload?

**Answer:** Neither type is more specific than the other, making the call ambiguous. Casting `(String) null` or `(Integer) null` at the call site selects a specific signature.

### Exercise 5 — Inheritance and Bridges

A class implements `Handler<String>` and overrides `handle(String)`. A bytecode-level probe detects two methods named `handle`, one of them a bridge method. Should you immediately conclude advice fires twice per call?

**Answer:** No. Inspect which method is bridge/synthetic, the join point kind, weaving mechanism, and actual call path. Mechanisms handle/exclude bridges differently; there is no universal conclusion solely from reflection method counts.

### Exercise 6 — Preserving Contracts

An advice is mistakenly applied to `transfer(Account, int)` and automatically retries on timeout, when the policy was meant only for `transfer(String requestId)`. Why is this bug more dangerous than extra logs?

**Answer:** The `Account, int` overload may perform a money transfer; retrying is unsafe if side effects of the prior attempt already occurred. Fix pointcut scope, establish idempotency conditions, and handle errors at appropriate business boundaries.

## 18. Takeaways

- **Overloads differ by parameter type list; sharing a name does not mean sharing a contract.**
- Safe overload-selecting pointcuts must inspect **join point kind + type scope + name + parameter count/order/types**; wildcards must have a clear purpose.
- **Declared parameter type is not runtime argument type.** Signature `submit(Object)` can receive a `String` object, yet remains the `Object` overload.
- Selecting an overload at compile time differs from selecting an overriding implementation at runtime; method call and method execution are also distinct interception points.
- `null`, primitive/boxed types, varargs, type erasure, bridge methods, and inheritance can make point selection subtler than expected.
- **Pointcut matching** and **advice actually running** are two separate checks; proxies, weaving, and call paths bound actual effect.
- Always include **positive and negative cases** to avoid unintended matches; an observational policy must preserve return values, original errors, and business execution counts.
