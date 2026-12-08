# Combining Contextual Conditions with Structural Scope in AOP

A **contextual pointcut** can answer the question “with what object, parameters, or execution circumstances does this call occur?”. Meanwhile, a **structural scope** condition typically answers “what kind of join point is this, in which class/package/component does it reside, and what method signature does it carry?”. Combining both groups lets AOP select **the right place, at the right execution**, rather than applying cross-cutting behavior to every method sharing a name or every call matching a data value.

For example, suppose you want to measure only **high-priority** order-processing runs with large quantities at a specific business method:

- Structural condition: this is an execution of the order-processing operation within the selected component scope.
- Contextual condition: the actual object belongs to the business type being measured, the priority parameter is “critical”, and the quantity is greater than or equal to a threshold.
- Advice: record metrics only for executions **simultaneously satisfying both groups of conditions**.

The goal of this lesson is to understand how to design, combine, evaluate, and test these conditions in **Aspect-Oriented Programming (AOP) in general**. Expression syntax and supported join point sets may vary across mechanisms; the pseudocode snippets below illustrate **semantics**, not universal syntax across all tools.

## 1. Reviewing the participating components

- **Join point:** a point during program execution where the AOP mechanism can attach behavior, such as a method call or method execution if supported.
- **Pointcut:** a rule defining the set of join points to which behavior applies.
- **Advice:** additional behavior running at selected points, such as logging, timing, or policy checking.
- **Context binding / exposure:** how execution information—such as target object, parameters, caller object, or call-flow context—is exposed to pointcuts/advice.
- **Weaving:** how advice is combined with selected points, whether via code/bytecode transformation, proxies, or other techniques.

A pointcut can contain conditions based on **static structure**, **runtime context**, or **a combination of both**. “Static” here refers to data derivable from structure/signatures, not that every AOP system must compute them at compile time. Likewise, a “contextual” condition need not inspect only parameters: it may inspect target type, caller, control flow, or other data exposed by the join point model.

## 2. Where do the two groups of conditions differ?

| Criterion | Structural scope condition | Contextual condition |
| --- | --- | --- |
| Primary question | *Where does the join point live, and what kind is it?* | *With what data and under what circumstances does this execution run?* |
| Commonly used data | Call/execution kind, package, class, signature, declared parameter names/types, lexical scope | Runtime target/caller, actual arguments, dynamic type relationships, calling context, runtime-evaluated conditions |
| Frequency of change | Typically stable per code location/signature | Can differ on every invocation |
| Example | “Executions of the execute method in the transaction-processing group” | “Target is OrderTask and argument level is critical” |
| Typical mistakes | Overly broad scope, wrong call/execution choice, missed overloads | Wrong object, null, missing/untrusted input data, conditions mutating over time |
| Role when combined | Bounds the set of candidate points | Selects which events *within* the candidate set to handle |

For example, a method `process(String category, int count)` may run thousands of times. Structurally, all those executions share the same location. Contextually, each run differs: one has `category="critical"`, another `category="normal"`, another has a different target implementation. A combined pointcut can match just a few executions among them.

### 2.1 “Type” can be structural or contextual

Do not assume every type check is static. **Declared type in a signature** is structural info; **runtime type of a target or argument** is dynamic info.

Suppose a call is compiled against an interface-typed variable while the actual object is of class `OrderTask`. An interface-based signature condition matches multiple implementations; `target instanceof OrderTask` matches only one runtime group of objects. They complement each other and are not equivalent.

## 3. Mathematical model: intersection of two point sets

Let:

- `J`: the set of join points the AOP mechanism supports examining.
- `S(j)`: the structural condition holds for point `j`.
- `C(j, ctx)`: the contextual condition holds for point `j` under context `ctx` of the **current run**.

A point is selected when:

~~~text
selected(j, ctx) = S(j) AND C(j, ctx)
~~~

The set of **potentially** selectable points is first bounded by `S`; within that set, `C` decides whether each individual execution actually matches.

~~~text
All supported join points (J)
                  |
                  v
     [Check structural scope S]
          |                  |
        false               true
          |                  |
     Do not apply            v
                  [Capture/bind context]
                            |
                            v
                  [Check condition C]
                     |              |
                   false           true
                     |              |
                 Skip advice        v
                                Run advice
~~~

The diagram illustrates logic; it does not prescribe the physical order in which a machine executes every check. A compiler/weaver can optimize expressions while preserving observable semantics. Distinguish **the point-set specification** from **the physical execution order** of instrumented code.

### 3.1 Why take the intersection S AND C?

Using only `S` can make the policy affect normal requests that do not need measurement. Using only `C` can let “level=critical” match methods in unrelated components where the same parameter means something else. **Intersecting both conditions** constrains both location and situation.

Example:

~~~text
S = execution(order-processing methods)
C = target belongs to OrderTask AND level == "critical"

P = S AND C
~~~

The expression names above are **pseudocode**, not universal AOP syntax.

## 4. When to use AND, OR, and NOT?

Rich pointcut expressions may allow **conjunction (AND)**, **disjunction (OR)**, and **negation (NOT)**, as well as grouping with parentheses.

### 4.1 AND: both hold true

~~~text
P = StructureScope AND RuntimeCondition
~~~

Use when a policy is needed in a specific scope *and* a specific circumstance. For instance, measuring duration of payment operations belonging to transaction processing when using a slow payment method requiring monitoring.

### 4.2 OR: union of branches

~~~text
P = (OrderStructure AND OrderContext)
    OR
    (ReportStructure AND ReportContext)
~~~

Two business groups may share one advice yet have distinct criteria. **Parentheses are mandatory for clarity**, especially when combining multiple operators.

### 4.3 NOT: intentional exclusion

~~~text
P = BusinessStructure
    AND RuntimeCondition
    AND NOT InfrastructureHelperStructure
~~~

Used to prevent broad pointcuts from accidentally touching logging helpers, adapters, or utility code. However, negations must be tested carefully: excluding a group of methods purely by class name might omit legitimate business cases.

### 4.4 Two similar expressions that select differently

~~~text
P1 = (S1 OR S2) AND C

P2 = S1 OR (S2 AND C)
~~~

With `P1`, **every point** in `S1` or `S2` must satisfy `C`. With `P2`, all of `S1` is selected **even when `C` is false**.

Suppose `S1` is payment transactions, `S2` is refunds, and `C` is “critical” priority. If the requirement is to affect only critical transactions, `P2` is too broad: it selects normal payments too. That is why you should write **explicit parentheses matching intent**, even if a pointcut language documents operator precedence rules.

Condensed truth table:

| S1 | S2 | C | (S1 OR S2) AND C | S1 OR (S2 AND C) |
| --- | --- | --- | --- | --- |
| true | false | false | false | **true** |
| true | false | true | true | true |
| false | true | false | false | false |
| false | true | true | true | true |
| false | false | true | false | false |

When building pointcuts for multiple features, a small truth table often catches scope bugs better than skimming long expressions.

## 5. Which context to choose? Not all data is alike

Contextual conditions can rely on different components:

| Component | Common meaning | Note |
| --- | --- | --- |
| **Target** | Object receiving or performing the observed operation | Differs from proxy/caller; runtime class depends on inspected object |
| **This / caller context** | Object executing code at an applicable point | At call join points can differ from target; static contexts may lack an instance |
| **Arguments** | Actual arguments of the invocation | Handle null, boxing, declared vs. runtime types, and security policies |
| **Control-flow context** | Does this point occur within the control flow of a selected operation? | Depends on model support; can incur overhead |
| **Annotation/metadata** | Declarative markers on methods/classes or object metadata | Static annotations do not equate to runtime conditions |
| **Custom state/context** | Correlation ID, identity, operational flags supplied properly | Must account for trustworthiness, lifecycle, and async propagation |

A **parameter type in a signature** is structural information; an argument's value on a call is context. A **declarative annotation** can be a structural selector; reading an annotation instance at runtime, if supported, has different representation/evaluation rules. Therefore name the **data** and **timing** used in each condition accurately.

### 5.1 Control flow is execution context

Some AOP models allow a condition “match only when this point occurs inside the control flow of operation X”. For example, for the same `repository.save()`, log a certain trace only when called during data import.

Unlike class/package bounds, this condition depends on the **active call chain**. However, do not assume control flow propagates across async tasks, new threads, or disconnected pipelines: “being inside cflow” must be defined according to the actual model and execution boundaries.

### 5.2 Is context used to *filter* or to *pass to advice*?

Two distinct tasks:

- **Context condition** decides `true/false` to select the point.
- **Context binding** places data like `target`, `args`, or an ID into scope for advice to use.

A pointcut can structurally select all order operations and bind `amount` for advice to measure or log, without necessarily filtering by `amount`. Conversely, if you want only operations exceeding a threshold, a contextual condition can check `amount >= threshold`.

Avoid confusing **“advice receives the parameter”** with **“that parameter was checked in the pointcut”**.

## 6. Staticness, dynamism, and evaluation semantics

Suppose there are 100 classes, yet only 4 classes lie in the selected structure. The AOP mechanism can exclude many irrelevant locations during code analysis, evaluating contextual conditions only for the remaining points. This is a sound optimization direction, though specific execution capability depends on the tool.

Three decision levels may appear:

1. **Determined from structure:** join point kind, signature, type scope, and certain metadata.
2. **Determined from runtime objects:** which instance receives the call, which runtime type, what actual arguments.
3. **Determined from other dynamic state:** control-flow relationships, transaction context, or explicitly supplied state.

Arbitrary condition expressions should not be allowed to cause **side effects**. If a pointcut calls a function that writes data, acquires locks, or mutates state, optimizations or evaluation reordering can make the system unpredictable. Prefer pure, short conditions with clear meaning.

When combining with AND, a language may guarantee **short-circuiting** or allow implementations to reorder pure checks for optimization. Never rely on pointcut check ordering to drive business behavior. If behavior must happen in a specific order, structure it inside advice or a mechanism with an explicit ordering contract.

## 7. Standalone Java 17 example: combining S AND C in a wrapper

The example below uses a **Java dynamic proxy** to illustrate selecting with two condition layers. This is a standalone runnable program, **not standard pointcut syntax of an AOP suite**, and intercepts only calls passing through the proxy.

We have a `Task` interface and two implementations, `OrderTask` and `ReportTask`. Structural condition `S` selects the interface's `execute(String,int)` method. Contextual condition `C` requires **target is OrderTask**, `level="critical"`, and `items >= 3`. Only when **S AND C** holds does advice print before/after/error events.

Save as `ContextAndStructureDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Arrays;

public class ContextAndStructureDemo {
    public interface Task {
        String execute(String level, int items);
        String status();
    }

    public static final class OrderTask implements Task {
        @Override
        public String execute(String level, int items) {
            System.out.println("BUSINESS order level=" + level
                    + " items=" + items);
            if (items == 9) {
                throw new IllegalArgumentException("demo rejection");
            }
            return "order:" + items;
        }

        @Override
        public String status() {
            System.out.println("BUSINESS status");
            return "OK";
        }
    }

    public static final class ReportTask implements Task {
        @Override
        public String execute(String level, int items) {
            System.out.println("BUSINESS report level=" + level
                    + " items=" + items);
            return "report:" + items;
        }

        @Override
        public String status() {
            return "OK";
        }
    }

    // S: select structural scope/signature.
    static boolean matchesStructure(Method method) {
        return method.getDeclaringClass() == Task.class
                && method.getName().equals("execute")
                && Arrays.equals(method.getParameterTypes(),
                        new Class<?>[] { String.class, int.class });
    }

    // C: check context of the current call.
    static boolean matchesContext(Task target, Object[] args) {
        return target instanceof OrderTask
                && args.length == 2
                && "critical".equals(args[0])
                && args[1] instanceof Integer count
                && count >= 3;
    }

    static Object invokeOriginal(Method method, Task target, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException ex) {
            throw ex.getCause();
        }
    }

    static Task wrap(Task target) {
        return (Task) Proxy.newProxyInstance(
                Task.class.getClassLoader(),
                new Class<?>[] { Task.class },
                (proxy, method, args) -> {
                    Object[] actualArgs =
                            args == null ? new Object[0] : args.clone();

                    // Trigger advice only when S AND C holds.
                    if (!matchesStructure(method)
                            || !matchesContext(target, actualArgs)) {
                        return invokeOriginal(method, target, actualArgs);
                    }

                    System.out.println("ADVICE before execute");
                    try {
                        Object result =
                                invokeOriginal(method, target, actualArgs);
                        System.out.println("ADVICE after " + result);
                        return result;
                    } catch (Throwable error) {
                        System.out.println("ADVICE error "
                                + error.getClass().getSimpleName());
                        throw error;
                    }
                });
    }

    public static void main(String[] args) {
        Task order = wrap(new OrderTask());
        Task report = wrap(new ReportTask());

        System.out.println("RETURN " + order.execute("critical", 3));
        System.out.println("RETURN " + order.execute("normal", 5));
        System.out.println("RETURN " + order.execute("critical", 2));
        System.out.println("RETURN " + report.execute("critical", 4));
        System.out.println("RETURN " + order.status());

        try {
            order.execute("critical", 9);
        } catch (IllegalArgumentException ex) {
            System.out.println("CALLER " + ex.getMessage());
        }
    }
}
~~~

Compile and run on Java 17+:

~~~bash
javac ContextAndStructureDemo.java
java ContextAndStructureDemo
~~~

Stdout:

~~~text
ADVICE before execute
BUSINESS order level=critical items=3
ADVICE after order:3
RETURN order:3
BUSINESS order level=normal items=5
RETURN order:5
BUSINESS order level=critical items=2
RETURN order:2
BUSINESS report level=critical items=4
RETURN report:4
BUSINESS status
RETURN OK
ADVICE before execute
BUSINESS order level=critical items=9
ADVICE error IllegalArgumentException
CALLER demo rejection
~~~

### 7.1 Why does each call yield a different result?

| Call | S: `execute(String,int)` | C: OrderTask, critical, items ≥ 3 | Advice runs? |
| --- | --- | --- | --- |
| `order.execute("critical", 3)` | true | true | Yes, before and after success |
| `order.execute("normal", 5)` | true | false (level) | No |
| `order.execute("critical", 2)` | true | false (items) | No |
| `report.execute("critical", 4)` | true | false (target) | No |
| `order.status()` | false | Not evaluated | No |
| `order.execute("critical", 9)` | true | true | Yes, before and on error |

In the example, `matchesStructure` inspects the `Method` supplied by the proxy: a signature on the `Task` interface. `matchesContext` receives the **actual target** and `args` of each call. Conditions and advice live in illustrative Java methods to show responsibility boundaries clearly.

When unmatched, the program **still invokes business logic** via `invokeOriginal`, skipping only observational advice. When business logic throws `IllegalArgumentException`, reflection wraps it in `InvocationTargetException`; the forwarding helper unwraps it with `getCause()`, and advice logs the `error` branch before rethrowing the original error.

### 7.2 Limitations of the example

- Dynamic proxies intercept only calls **passing through the proxy** and the provided interface. Calling `new OrderTask().execute(...)` directly does not trigger this proxy's advice.
- Selectors in the example are plain Java functions, **not** a universal pointcut language.
- `matchesStructure` inspects the `Method` signature at the proxy, which **does not prove** all AOP method-call or method-execution models share the same declaring class.
- `args.clone()` creates a shallow copy of the argument array; cloning does not make arguments immutable or trustworthy.
- The example observes simply by `level` and `items`; do not use them for security decisions. For real authorization, derive principals from trusted authentication, check permissions on specific resources, and cover every entry path requiring protection.

## 8. Designing composite expressions at an advanced level

### 8.1 Grouping by intent with clear names

Suppose there are three scopes:

~~~text
paymentOperations = structure of payment operations
refundOperations  = structure of refund operations
sensitiveContext  = high-risk context

highRiskOperations =
    (paymentOperations OR refundOperations)
    AND sensitiveContext
~~~

Naming components produces rules easier to audit than one long expression full of repeated conditions. When structural conditions share common parts, reuse those parts to avoid inconsistent edits.

However, **a pointcut's name does not replace its contract**. Expanding a scope from “payment” to a broader “transaction” requires checking whether newly included points truly belong under that advice.

### 8.2 Same structure, multiple contexts

~~~text
P1 = ServiceExecution AND CriticalRequest
P2 = ServiceExecution AND SlowTenantContext
~~~

One structural join point can serve multiple contextual policies. Yet `CriticalRequest` and `SlowTenantContext` mean different things: one relates to business requests, the other to operational configuration/traits. Avoid merging both into an ambiguous “important context” when behaviors vary independently.

### 8.3 Multiple structures, one shared context

~~~text
P = (CreateOrderExecution OR CancelOrderExecution)
    AND ObservedEnvironment
~~~

When `ObservedEnvironment` must apply to **both groups**, place it outside the parentheses wrapping both structural conditions. Writing `CreateOrderExecution OR (CancelOrderExecution AND ObservedEnvironment)` applies advice to every order creation regardless of environment. This is a very common bug when adding `OR` to an existing `AND` pointcut.

### 8.4 Excluding infrastructure calls or generated code

Sometimes name/type selectors catch wrappers, helpers, adapters, or compiler/runtime-generated methods. Understand the join point model and apply suitable exclusions:

~~~text
P = BusinessScope
    AND RelevantRuntimeContext
    AND NOT InternalInstrumentationScope
~~~

The goal is preventing advice from calling a helper that matches the pointcut and re-triggers advice. However, excluding by overly broad class names can miss real business logic. Inspect *specific points* rather than relying merely on names that look like infrastructure.

## 9. Major pitfall: confusing observational pointcuts with security barriers

Combining `S AND C` works well when advice **only needs to run in certain situations**, such as extra logging for high-priority requests or sampled metrics. Be careful, however, when advice acts as a **mandatory check**.

**Dangerous design:** put `C = user has permission` inside the pointcut and run permission-checking advice only when `C` is true. Calls lacking permission will fail to match the pointcut and **skip the advice**, letting business logic execute if no other barrier exists.

**Intent to express:** select **all points needing protection** with a trusted scope; inside the advice (or appropriate guard boundary), check the authenticated principal's permissions and **allow or block** before side effects occur. Narrow enforcement scope with contextual conditions only after proving excluded cases genuinely need no protection.

Also avoid mistaking a parameter named `role` or `userId` for an authenticated identity. **Binding supplies data; the trustworthiness and meaning of that data must be ensured separately.**

## 10. Null, runtime types, overloads, and edge cases

### 10.1 Null and parameter checks

A `null` value has no runtime class: calling `getClass()` on it throws `NullPointerException`. When comparing strings, placing the constant on the left like `"critical".equals(level)` handles null safely.

If a pointcut selects by **declared parameter type**, signature information remains complete even when the actual argument is null. Yet if selecting by **runtime argument type**, define rules for null and verify which checks the AOP model supports.

### 10.2 Overloads and declared types

`process(String)` and `process(Object)` are two distinct overloads. Selecting solely by name may hit both; selecting exact signatures requires checking the parameter type list. The compiler picks overloads by the static types of argument expressions and language rules, not simply by the value's runtime class.

### 10.3 Call, execution, and actual call paths

Structural scope can select **method call sites** or **method body executions** where supported by the platform. The two point kinds can have different signatures, context objects, and observation scopes.

When calling via an interface, a call-site signature pointcut can carry a different static type than the executing body in a subclass. With proxies, internal `this` calls or direct calls to the target object can bypass the wrapper. Thus “S and C both evaluate to true” **is not enough** if the point does not belong to the interceptable join point set.

### 10.4 Generics, bridge, and synthetic methods

Java's type erasure can produce bytecode signatures differing from generic source declarations. The compiler sometimes emits bridge/synthetic methods to preserve polymorphism. A reflection scanner seeing two methods does not imply the AOP system has two execution join points or definitely runs advice twice.

When writing signature-based structural conditions, know whether the tool matches source signatures, erased descriptors, or a normalized join point set. Never write an erroneous AND condition by mistaking a bridge signature for a business signature.

### 10.5 Async contexts

Context present in a synchronous call may not persist intact when work moves to another thread, executor, queue, or callback step. If conditions require a correlation ID or identity, ensure proper propagation and restoration while preventing data leaks across reused pool threads.

When timing a function that merely **initiates** an async task and returns, around advice on that function measures initiation time; it does not automatically measure time until task completion.

## 11. Performance and condition stability

Frequently executed points can make pointcut/advice overhead substantial. Practical guidelines:

- Keep structural scope crisp to reduce how many points must be evaluated.
- Prefer pure, fast contextual conditions without side effects, avoiding I/O or extra locking.
- Be cautious with checks doing network/database lookups per call: they can alter both performance and business behavior.
- Avoid reading sensitive data in conditions or logs unnecessarily.
- Do not rely on mutable global state without synchronization policies; match outcomes across calls can become erratic.
- When sampling, design clear sampling conditions and verify metrics are not skewed unintentionally.

Do not describe a dynamic pointcut as “always optimized after structural filtering”. That depends on implementation. Certain static checks can be optimized, yet actual order and savings must be verified in the tool in use.

## 12. Testing with a structure-and-context matrix

A solid test suite should separate at least four outcome groups:

| Group | S | C | Required outcome |
| --- | --- | --- | --- |
| Both match | true | true | Advice runs once per policy |
| Structure matches only | true | false | Business logic runs; conditional advice does not run |
| Structure does not match | false | Not evaluated | Advice does not run |
| Point unobserved by platform | Conceptually true | Data matches | Must not assume advice definitely runs |

In the Java example above, `order.execute("normal",5)` and `report.execute("critical",4)` isolate two distinct reasons `C` is false. `order.status()` verifies `S` is false. `order.execute("critical",9)` tests a matching call that throws an exception; advice must log the error, must not log success, and must not swallow the exception.

Additional checks for real programs:

1. **Every AND/OR/NOT branch:** build truth tables, testing both intersections and exclusions.
2. **Types and signatures:** interfaces, subclasses, overrides, overloads, generics, null values, mistyped data.
3. **Context:** target, caller, args, control flow, metadata, and when data is bound.
4. **Weaving scope:** calls via proxy, direct calls, internal calls, background tasks, and alternate entry points.
5. **Exceptions:** after-success does not run on errors; after-error and finally follow contract, preserving business results/errors.
6. **Multiple matching advices:** interception ordering, reentrancy, and side effects must be verified.
7. **Security:** protected operations must still be checked on all entry paths, even when an observational advice's contextual condition is false.

## 13. Analysis exercise

A project wants to trace **every high-priority order creation or cancellation**, while skipping getters and infrastructure methods.

Someone proposes:

~~~text
P = CreateOrder OR (CancelOrder AND HighPriority)
~~~

**Problem:** the expression selects all `CreateOrder` operations, including non-high-priority ones. It requires `HighPriority` only for `CancelOrder`.

The expression matching the requirement is:

~~~text
P = (CreateOrder OR CancelOrder)
    AND HighPriority
    AND NOT InfrastructureHelper
~~~

Here `CreateOrder`, `CancelOrder`, and `InfrastructureHelper` are structural conditions; `HighPriority` depends on per-run context. If “high priority” depends on a parameter, bind the right parameter and handle null/invalid values. If it comes from business state computed inside the call, ensure the interception point can observe the data when the condition is evaluated.

**Question:** If order creation is called directly on the underlying object while the system attaches advice only at a proxy, does a correct pointcut expression guarantee trace logging?

**Answer:** No. Logical match conditions do not substitute for actual interception capability. Every call path the policy must cover needs verification.

**Question:** If tracing is required only for high priority, may the same condition skip permission checks for normal priority?

**Answer:** You must not conclude that. Tracing may be conditional observation; access control is a mandatory policy over action scope and must be designed independently.

## 14. Key takeaways

You can review a composite pointcut with four questions:

1. **Structure:** which join points are selected by point kind, signature, class/package, or lexical scope?
2. **Context:** what runtime data must hold in that specific run? Do we need to distinguish target/caller/arguments/control flow?
3. **Logic:** should the condition be `S AND C`, `(S1 OR S2) AND C`, or include `NOT` exclusions? Do parentheses preserve requirements?
4. **Execution:** does the AOP mechanism observe this point, is binding accurate, and does advice preserve results/exceptions?

**Conclusion:** structural scope answers **“where can it apply?”**, while contextual conditions answer **“on which execution does it actually apply?”**. A well-crafted pointcut accurately expresses **intersections or unions of point sets**, is tested against non-matching cases, and respects platform join point boundaries. Advice then determines behavior once a point is selected.
