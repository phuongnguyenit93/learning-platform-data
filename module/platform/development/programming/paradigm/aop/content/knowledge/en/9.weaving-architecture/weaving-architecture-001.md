# How a Weaver Finds Matching Points for a Pointcut in AOP Architecture

## 1. Problem Statement: From a Pointcut Rule to Where Advice Actually Runs

In **Aspect-Oriented Programming (AOP)**, a **pointcut** is a rule that selects the **join points** to which **advice** should be applied. A join point is a point in the execution model supported by the AOP mechanism, such as a method call, method execution, or field access, depending on the tool.

The **weaver** is the component that composes application code with aspect behavior. A key architectural question is: **how does the weaver know which places in a program a pointcut expression applies to?**

Consider a requirement in natural language:

> Measure the duration of payment operations, only when the amount exceeds a threshold, but do not measure diagnostic operations.

This requirement consists of two kinds of information:

- **Structural information**: method name/signature, join point kind, declaring type, code region, or metadata. Much of this can be analyzed before execution.
- **Per-execution information**: actual amount, target object, or control-flow context. This must be evaluated at the appropriate time when the join point actually occurs.

A weaver typically does not blindly "scan the entire program and run advice for everything." It must identify **candidate matching points**, represent or insert the necessary condition checks, and compose advice at the boundaries where the tool **can actually intercept**.

**Article scope:** weaving architecture and point selection mechanisms in AOP in general, from fundamentals to advanced scenarios. There is no single mandatory algorithm or API across all AOP tools. The pipelines below are **conceptual models**, while actual implementation depends on language, compiler, bytecode, class loader, runtime, and interception kind.

## 2. Concepts to Distinguish Before Finding Points

| Concept | Role | Example |
| --- | --- | --- |
| **Aspect** | Module containing the logic of a cross-cutting concern | Operation auditing |
| **Advice** | Piece of behavior composed at a selected point | Logging before/after, wrapping a call |
| **Join point** | Interceptable point/event belonging to the execution model | A single execution of `pay()` |
| **Join-point shadow** | Structural location capable of producing a join point at runtime in models using this concept | The execution body of `pay` or a call site |
| **Pointcut** | Condition selecting join points | Selecting execution of methods in the payment group |
| **Static match** | Check result derived from structural data | Signature named `pay`, matching parameter count |
| **Dynamic guard/residue** | Condition that must still be decided at runtime | `amount > 1000` |
| **Weaving** | Composing advice calls/logic with the program | Bytecode transformation, compilation, or call-interception structures |
| **Target/subject** | Code, object, or operation being intercepted | Payment processing service |

The term **shadow** is useful because a single static location can be traversed multiple times:

```java
for (int i = 1; i <= 3; i++) {
    gateway.pay(i * 100L);
}
```

This is an illustrative snippet, assuming `gateway` has already been declared. In a model supporting method-call join points, **one call site** can produce **three dynamic occurrences**. If the pointcut depends on the amount value, the three occurrences can receive three different check outcomes.

Do not equate "one matching code location" with "advice runs only once."

## 3. Conceptual Pipeline Diagram of a Weaver

The process can be envisioned as a sequence of steps:

```text
Source code / bytecode / metadata      Aspect + pointcut declarations
               |                               |
               v                               v
       Analyze the program             Parse the expression
               |                               |
               +---------------+---------------+
                               |
                               v
                   Build a model of points
                   capable of interception (shadows)
                               |
                               v
                 Match static conditions
                     /       |       \
                   NO      MAYBE     YES
                    |        |        |
                 ignore      |        |
                             v        v
                     Prepare guard /
                       runtime binding
                              |
                              v
                   Compose advice / create
                    interception path
                              |
                              v
                    Program executes
                              |
                              v
                Dynamic guard (if needed)
                   /             \
              no match          match
                  |               |
         continue normally   apply advice
```

**YES / NO / MAYBE is only an illustrative reasoning model**, not mandatory state names or interfaces in every weaver. An engine may have multiple analysis tiers, use compiler optimizations, use different internal structures, or defer part of the work to runtime.

Each step answers one question:

1. **What does the pointcut want to select?**
2. **Which code has the corresponding interception points?**
3. **Which static characteristics are enough to exclude or confirm a point?**
4. **Which remaining conditions must be evaluated per invocation?**
5. **How is advice composed into the execution path?**
6. **At runtime, does that point actually occur and satisfy the condition?**

By understanding these six questions, a learner can analyze both static weaving mechanisms and call interception via intermediary objects without confusing their scope of support.

## 4. Step 1 — Parsing and Representing the Pointcut

A pointcut is written in text, annotations, or some configuration structure. Before matching, the engine needs to understand the **meaning** of that expression.

The example below is **tool-neutral pseudocode**, not a mandatory DSL syntax:

```text
pointcut auditedOperations =
    executionOf(PaymentService.pay)
    OR executionOf(RefundService.refund)

pointcut largeAuditedOperations =
    auditedOperations
    AND runtimeAmountGreaterThan(1000)
```

Such an expression can be interpreted into an **expression tree (abstract syntax tree — AST)**:

```text
AND
├── OR
│   ├── EXECUTION(signature: PaymentService.pay)
│   └── EXECUTION(signature: RefundService.refund)
└── RUNTIME_GUARD(amount > 1000)
```

To use the AST, a weaver may need to:

- Parse tokens and parentheses/operator structure.
- Validate whether the expression is syntactically valid.
- Resolve type and member names to program entities.
- Check compatibility between designators and join point kinds.
- Identify variables bound from the join point context, if the DSL supports binding.
- Represent the expression in a form convenient for optimization and matching.

For example, a condition requiring a **target object** might not make sense at a join point kind that does not carry a corresponding object. A good checker should detect invalid combinations or handle them according to defined rules.

### 4.1. A Method Name Is Not a Complete Identifier

In Java, `pay(String)` and `pay(String,long)` are different overloads. A pattern containing the name `pay` and a parameter wildcard may select both, whereas a pattern constrained to `(String,long)` has a narrower scope.

Similarly, declaring type, package scope, modifiers, return type, and inheritance relationships can be part of the matching data. A weaver should not treat every method with the same name as the same point.

### 4.2. Heterogeneous Tool Syntaxes

Some AOP DSLs have logical operators, name/type patterns, contextual conditions, and named pointcuts. Some interception APIs only allow lists of methods or annotations. **Pointcut expressiveness depends on the tool**: you cannot take an expression from one DSL to another and assume both syntax and semantics remain identical.

What matters at the architectural level is the step of **turning point-selection declarations into an inspectable representation**.

## 5. Step 2 — Building the Catalog of Interceptable Points

After understanding the pointcut, the weaver must know **which join points the program and tool can produce**.

Depending on the timing and form of weaving, this may rely on:

- **Source AST:** the compiler sees function definitions, call expressions, fields, constructors, and handler locations.
- **Bytecode/intermediate representation:** reading instructions, method descriptors, class info, and metadata retained after compilation.
- **Reflection or runtime metadata:** an interceptor inspects the methods that an intermediary object knows how to forward.
- **Custom runtime structures:** an interpreter or AOP runtime can introduce join points into its own execution model.

Not all of these sources have the same observability.

### 5.1. Example of Two Different Kinds of Points

```java
class Checkout {
    void run(Gateway gateway) {
        gateway.charge(2000L);
    }
}

class Gateway {
    void charge(long amount) {
        System.out.println(amount);
    }
}
```

This is an illustrative snippet without `main`. There are at least two perspectives if supported by the tool:

1. **Method-call shadow:** the location of the expression `gateway.charge(2000L)` inside `Checkout.run`.
2. **Method-execution shadow:** the execution body of `Gateway.charge(long)`.

A weaver selecting `call` may have to inspect **call sites**, whereas a weaver selecting `execution` observes **method-body execution boundaries**.

If only an interface proxy is used, the tool typically intercepts only **calls passing through the proxy**. It does not automatically locate and rewrite every bytecode method-call site like a full bytecode weaver.

### 5.2. "Candidate" Does Not Mean Matched

If a program has 10,000 method executions and the pointcut only selects `PaymentService.pay`, the other 9,999 methods can be eliminated in early steps. In practice, compilers and indexes can use type/method names to narrow the set of points to examine, rather than checking every detail of every instruction in a fixed order.

The candidate set is determined by the join point model before deep pointcut checking. A tool that does not support field-read join points cannot automatically create interception for every field read merely because a pointcut expression contains the word "field."

## 6. Step 3 — Static Matching: Fast Elimination of Unsuitable Points

A large portion of a pointcut can be checked using metadata that does not depend on per-invocation data:

| Static condition | Data available for matching |
| --- | --- |
| Join point kind | Method call, method execution, constructor execution… |
| Name/signature | Name, parameter count and types, return type |
| Declaring type | Class/interface, matching inheritance relationships |
| Modifiers | `public`, `private`, `static`… if the pattern kind supports them |
| Package/code region | Namespace, declaring type, lexical location |
| Annotation/metadata | Markers present on the appropriate code structure |
| Source location | File name/line, if preserved and supported by the tool |
| Enclosing code context | Method or type containing the call site |

Semantic example of a pointcut:

```text
kind == METHOD_EXECUTION
AND declaringType belongsTo package "example.payment"
AND methodName startsWith "charge"
AND parameterTypes == [String, long]
```

This is pseudocode; for a method with signature `charge(String,long)` in the right type region, static conditions can confirm potential matching without knowing what values `String id` and `long amount` hold.

A method `healthCheck()` can be eliminated immediately by name. A method `charge(String)` can be eliminated by parameter count and types.

### 6.1. Purpose of Static Matching

To reduce runtime cost, the weaver tries to:

- **Exclude (definitely no):** locations that cannot possibly satisfy the condition.
- **Confirm via metadata alone (definitely yes):** no dynamic condition remains at that point.
- **Keep as dynamic candidate (maybe):** location matches kind/signature, but the outcome still depends on runtime data.

Some tools may use different analyses without exposing a "maybe" state. Still, the reasoning model of "definitely yes / impossible / needs runtime check" is very useful.

### 6.2. Static Matching Is Not Advice Execution

If a method belongs to the static match set but the program never calls it, there will be no corresponding advice execution. If the point runs many times, advice may run many times. If a dynamic condition remains, some invocations may be excluded.

## 7. Step 4 — Retaining Dynamic Conditions for Runtime

Consider selecting all `transfer(String,long)` method executions with an amount greater than 1000.

The signature is the static part. However, the expression `amount > 1000` can only be decided at each invocation. A weaver can represent this part as a **runtime guard** or **dynamic residue**:

```text
Static:
    method == TransferService.transfer(String,long)

Dynamic on each invocation:
    amount > 1000

When guard is true:
    run advice

When guard is false:
    skip this advice; operation continues via the execution mechanism
```

Points to emphasize:

- A runtime guard can read parameters, object types, control-flow context, or relevant state.
- A guard does not have to be a separate Java call; it can be compiled into a conditional branch or evaluated by an interceptor.
- An expression can be simplified if the weaver proves the condition is always true or always false at a specific shadow.
- If a guard contains overly expensive work, that cost may occur on **every check**, even when advice rarely runs.

### 7.1. Do Not Confuse Argument Type with Argument Value

The condition "the second parameter has type `long`" can be checked from the signature. The condition "the value of the second parameter is greater than 1000" must observe the actual amount. Parameter type wildcards cannot express value-comparison semantics.

### 7.2. Conditions Based on Runtime Type

In a polymorphic program:

```java
PaymentGateway gateway = obtainGateway();
gateway.charge(1500L);
```

This is an illustrative snippet with hypothetical variables and functions. The declared type at the call site is `PaymentGateway`, while the actual object may belong to an implementing class. If a pointcut depends on the **actual runtime type of the object**, the weaver may need to leave a runtime check.

You need to know specifically whether a designator in your tool checks the **static type**, **declaring type**, or **runtime target type**. Similarly named conditions across different tools do not necessarily carry the same meaning.

## 8. Step 5 — Composing Advice into the Execution Path

After identifying selected or potentially matching shadows, the weaver must create an execution path where advice can run.

Depending on the architecture, it can:

1. **Directly insert additional instructions** before/after a point in source code or bytecode.
2. **Generate intermediary functions/code blocks** to forward through advice.
3. **Create a proxy/interceptor** that receives the call before delegating to the target.
4. **Combine metadata and handlers** so the runtime decides to invoke advice when the event occurs.

For advice with a dynamic condition, the insertion can be conceptualized as:

```text
operation(args):
    if dynamicGuard(args):
        runAdviceAround(operation, args)
    else:
        runOriginalOperation(args)
```

This is **conceptual pseudocode**; it does not mean every weaver duplicates method bodies or directly edits calls in one single form. In practice, return values, exceptions, the stack, local variables, and language semantics must be handled.

### 8.1. Around Advice and Continuation

An around advice can use `proceed` to continue and receive a result or exception. The weaver must ensure the continuation path is wired properly to the selected point. Pseudocode example:

```text
around timing(operation):
    started = monotonicClock()
    try:
        return proceed(operation)
    finally:
        recordDuration(monotonicClock() - started)
```

If multiple advices match together, "the part being continued" may consist of **other advice** plus the original body. Weaving must preserve the effective order according to the defined precedence mechanism. You cannot assume `proceed` is always a direct call to the target.

### 8.2. What Happens If Multiple Pointcuts Match?

A single shadow can be selected by both an audit pointcut and a timing pointcut. The weaver must compose the applicable advices in the appropriate **order**. Conceptual example:

```text
AuditAround(
    TimingAround(
        BusinessOperation
    )
)
```

Changing the order can alter behavior when one advice rejects the call or throws an error. **Order should not be inferred from filename order**; you need to verify the tool's precedence semantics.

## 9. Three Places Where Point Finding and Advice Weaving Can Occur

### 9.1. Compile-Time Weaving

When a compiler or weaver receives source code/intermediate representations, it can analyze program structure, find shadows, match pointcuts, and produce code with advice composed.

Possible advantages:

- Type information, structure, and certain metadata are favorable for matching.
- More interception point kinds than a proxy that only intercepts external calls.
- Opportunities to optimize static conditions.

Trade-offs:

- The build process requires an explicit weaving step.
- The scope of code built/woven must be controlled.
- Diagnostics require tools to inspect generated code or weaving reports.

### 9.2. Load-Time Weaving

A transformer can intercept when classes/components are loaded into the runtime. It analyzes bytecode/metadata at that time and inserts the corresponding advice mechanism.

Possible advantage: no need to modify source for every weavable component. In return, you must consider class loading timing, class loaders, transformation capabilities, module boundaries, and environment limits.

**Never assume** that a class loaded before the weaver is activated will receive the same result as a class loaded afterward. That depends on retransformation capabilities and tool configuration.

### 9.3. Runtime Interception

A proxy or dispatcher can select the methods it manages and decide to run advice based on metadata and dynamic context.

Advantages: easy to demonstrate, does not necessarily modify the original bytecode. Common limitations:

- Sees only calls passing **through the intermediary**.
- A direct call to the target may not be intercepted.
- **Self-invocation** inside the target may bypass the proxy.
- Does not automatically turn every field access, constructor, or call site into a join point.

**This is a difference in implementation capability, not a universal rule that all AOP ignores internal calls.**

## 10. Java 17 Example: Simulating Static Candidate Selection and Dynamic Guard

To observe the two distinct steps, we build a **pure Java** program:

1. Scan an interface's methods using reflection.
2. Select methods by name, return type, and parameter types (**static filter**).
3. Use `Proxy` to forward calls through an interceptor.
4. Run the guard `amount >= 1000` (**dynamic condition**) before logging advice.
5. Invoke the target and handle the result/exception.

**Limitation note:** this is a simulator of the matching workflow at the interface-method level. It is **not a full AOP weaver**, does not create join-point shadows for every call site, does not transform bytecode, and selecting methods via reflection does not prove support for all join point kinds.

Create the file `WeaverMatchDemo.java`:

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashSet;
import java.util.Set;

public class WeaverMatchDemo {

    interface Operations {
        String checkout(String id, long amount);
        String refund(String id, long amount);
        String ping();
    }

    static final class DefaultOperations implements Operations {
        @Override
        public String checkout(String id, long amount) {
            System.out.println("business:checkout:" + id + ":" + amount);
            return "checkout:" + id;
        }

        @Override
        public String refund(String id, long amount) {
            System.out.println("business:refund:" + id + ":" + amount);
            if ("ERR".equals(id)) {
                throw new IllegalStateException("refund rejected");
            }
            return "refund:" + id;
        }

        @Override
        public String ping() {
            System.out.println("business:ping");
            return "pong";
        }
    }

    static boolean staticMatches(Method method) {
        if (method.getReturnType() != String.class) {
            return false;
        }

        Class<?>[] types = method.getParameterTypes();
        if (types.length != 2
                || types[0] != String.class
                || types[1] != long.class) {
            return false;
        }

        return method.getName().equals("checkout")
                || method.getName().equals("refund");
    }

    public static void main(String[] args) {
        Method[] methods = Operations.class.getDeclaredMethods();
        Arrays.sort(methods, Comparator.comparing(Method::getName));

        Set<Method> selected = new HashSet<>();
        for (Method method : methods) {
            if (staticMatches(method)) {
                selected.add(method);
                System.out.println("scan:match:" + method.getName());
            } else {
                System.out.println("scan:skip:" + method.getName());
            }
        }

        Operations target = new DefaultOperations();
        InvocationHandler handler = (proxy, method, values) -> {
            boolean staticSelected = selected.contains(method);
            boolean dynamicAllowed = staticSelected
                    && values != null
                    && (Long) values[1] >= 1000L;

            if (dynamicAllowed) {
                System.out.println("advice:before:" + method.getName());
            }

            try {
                Object result = method.invoke(target, values);
                if (dynamicAllowed) {
                    System.out.println("advice:after:" + method.getName());
                }
                return result;
            } catch (InvocationTargetException wrapped) {
                Throwable original = wrapped.getCause();
                if (dynamicAllowed) {
                    System.out.println("advice:error:" + method.getName()
                            + ":" + original.getClass().getSimpleName());
                }
                throw original;
            }
        };

        Operations proxy = (Operations) Proxy.newProxyInstance(
                Operations.class.getClassLoader(),
                new Class<?>[] { Operations.class },
                handler
        );

        System.out.println("caller:" + proxy.checkout("A", 1500));
        System.out.println("caller:" + proxy.checkout("B", 50));
        System.out.println("caller:" + proxy.refund("C", 2000));

        try {
            proxy.refund("ERR", 3000);
        } catch (IllegalStateException error) {
            System.out.println("caller:error:" + error.getMessage());
        }

        System.out.println("caller:" + proxy.ping());
    }
}
```

Run with JDK 17 or later:

```bash
javac WeaverMatchDemo.java
java WeaverMatchDemo
```

Expected output:

```text
scan:match:checkout
scan:skip:ping
scan:match:refund
advice:before:checkout
business:checkout:A:1500
advice:after:checkout
caller:checkout:A
business:checkout:B:50
caller:checkout:B
advice:before:refund
business:refund:C:2000
advice:after:refund
caller:refund:C
advice:before:refund
business:refund:ERR:3000
advice:error:refund:IllegalStateException
caller:error:refund rejected
business:ping
caller:pong
```

### 10.1. How Are the Two Matching Layers Demonstrated?

**Static layer:**

- `checkout` and `refund` have names in the list, return type `String`, and two parameters `String,long`, so they are added to `selected`.
- `ping` does not have two parameters, so it is excluded.
- The list is sorted so the `scan` output has deterministic ordering.

**Dynamic layer:**

- `checkout("A",1500)` and `refund("C",2000)` satisfy `amount >= 1000`, so they have before/after advice.
- `checkout("B",50)` matches statically, but the dynamic guard is false, so the business logic still executes without advice logging.
- `refund("ERR",3000)` satisfies both layers, but the target throws an error; the interceptor unwraps reflection's `InvocationTargetException` to log/propagate the original `IllegalStateException`.
- `ping()` does not match statically, so the handler does not access `values[1]` and avoids an index error. This is a direct consequence of using short-circuit `&&` in the **simulated Java code**, not a guarantee about evaluation order across all pointcut DSLs.

### 10.2. Where Does the Simulation Differ from a Real Weaver?

- Reflection on an interface does not scan **call sites** in application code.
- `HashSet<Method>` is just storage for filter results, not the shadow structure of an AOP compiler.
- The proxy only sees calls **passing through the proxy**; it does not intercept every execution/call in the runtime.
- The `staticMatches` rule is manual Java logic, not a pointcut language parser.
- A bytecode weaver may place guards and advice in different locations or optimize them differently.

The takeaway is the **two-phase mental model**: eliminate points that definitely do not match using metadata, and check runtime conditions only on paths that still have a chance of matching.

## 11. Key Optimizations in the Point-Finding Process

A weaver can reduce cost through several techniques:

### 11.1. Indexing by Type, Name, or Signature

If a pointcut selects methods in `example.payment`, it is unnecessary to inspect details of every method in unrelated packages. A compiler or weaver can use symbol tables, class indexes, or metadata to shrink the candidate set.

### 11.2. Constant Folding and Eliminating Impossible Shadows

If part of a pointcut contradicts a shadow's signature, the weaver can drop the shadow immediately. For example, requiring a first parameter of `String` will not match a method whose first parameter is `int` under the corresponding static signature condition.

### 11.3. Deferring Conditions Known Only at Runtime

Conditions on parameter values cannot be decided from signatures. Keeping only the **minimal necessary guard** at runtime can lower cost compared to running the entire expression or advice on every invocation.

### 11.4. Reusing Static Data

Signature and type information can be retained or reused per point instead of creating descriptor strings and reflective objects on every call, when design and APIs permit.

### 11.5. Avoiding Dynamic Conditions with Side Effects

If a dynamic expression makes network calls or mutates business data just to decide matching, optimization or re-evaluation can make the system unpredictable. Keep point-selection conditions **pure, simple, and with a clear contract**, and place necessary auxiliary behavior inside advice.

**Important:** there is no guarantee every tool uses the optimizations above. Optimizations must preserve the semantics promised by the tool; do not write pointcuts that depend on a check order not guaranteed by the language.

## 12. Cases That Make Matching Harder Than Method Names

### 12.1. Overloading

```java
void send(String message);
void send(String message, int priority);
```

Two methods share the same name but have different signatures. A pattern selecting `send(..)` (in a DSL supporting that notation) may select both; a pattern requiring exactly `(String,int)` is narrower.

### 12.2. Overriding and Dynamic Dispatch

A variable of an interface type may point to multiple implementations. Information at the **method-call site** and information about the **actual executing body** are not always identical.

A weaver must respect how the language resolves calls, inheritance, overriding, and dynamic dispatch. You cannot just look at the declared class name at the call site and know with certainty which method bodies will run.

### 12.3. Bridge and Synthetic Methods

The Java compiler can generate bridge/synthetic methods to preserve generics and polymorphism semantics. At the bytecode level, the set of methods a weaver encounters may exceed the declarations a programmer directly sees.

You must know how a tool selects or excludes these methods to avoid applying advice twice or missing an execution path. **There is no universal rule** that all tools handle them identically.

### 12.4. Annotations on Interfaces and Implementations

A method annotated on an interface, superclass, or implementation may appear differently under reflection or bytecode matching. Do not assume markers are inherited onto every override, especially with Java method annotations.

To select by metadata, clearly determine **which element annotations are read from** and test with overrides/interfaces.

### 12.5. Constructors, Fields, and Exception Handlers

If a tool supports these join point kinds, it must locate the corresponding positions/bytecode and apply matching semantics different from method execution. Some cases, such as **throwing an exception** and **entering an exception handler**, are two separate events. Do not infer that supporting handler join points means intercepting every `throw` statement.

## 13. Control-Flow Scope and Contextual Conditions

Some AOP models have pointcuts that depend on **dynamic control flow**: applying advice only when executing inside a parent operation.

```text
runBatch()
  |
  +-- stepA()
  |     |
  |     +-- save()
  |
  +-- stepB()
        |
        +-- save()

interactiveRequest() -> save()
```

If the goal is to intercept `save` only while inside the `runBatch` flow, you cannot infer from **`save`'s signature** whether an occurrence belongs to the batch or to an independent interactive call.

A weaver can prepare a mechanism to track entry/exit of the control-flow scope and leave a runtime condition for inner join points, if the tool provides that feature.

Limitations:

- Conditions based on synchronous call stacks do not automatically propagate to asynchronous worker threads.
- Nested calls and recursion require proper context depth/lifecycle management.
- Exceptions must be handled so the tracking state does not get stuck in "inside batch."
- Keeping global context without distinguishing invocations can cause wrong cross-request interference.

The cost of a control-flow guard can differ from a simple parameter comparison; measure it under representative load.

## 14. Right Name, No Advice Seen: Layer-by-Layer Analysis

When a method appears to match a pointcut but advice does not run, there are multiple independent causes:

| Layer | Possible issue |
| --- | --- |
| Parsing | Invalid expression syntax or operator precedence |
| Type resolution | Incorrect type name or method signature |
| Join point model | Tool does not support the requested point kind |
| Scan scope | Class or library is outside the weaving region |
| Static matching | Modifier, parameters, package, or metadata mismatch |
| Dynamic matching | Args, runtime type, control flow, or state not satisfied |
| Interception path | Call bypasses proxy, happening directly on target |
| Advice chain | Outer advice prevents proceeding to inner advice or body |
| Class-loading timing | Class already loaded or processed by another mechanism |
| Observability | Advice logging failed or trace excludes that path |

An effective investigation works **from top to bottom**, rather than immediately widening wildcards when logs are missing. Overly broad wildcards can create unintended side effects without solving a weaving-scope issue.

### 14.1. Static Match Set Differs from Advice Execution Count

A build might report "12 join-point shadows matched," yet in a test case only three of them execute. If a dynamic guard remains, the number of advice executions may be lower than the number of invocations at those shadows.

Report three metrics separately:

1. **Static shadows selected or potentially matching.**
2. **Traversals through candidate points.**
3. **Times the guard allows advice to actually run.**

These are three distinct quantities.

## 15. Impact on Correctness: Weaving Must Not Break the Original Contract

A weaver must preserve program semantics except for changes explicitly permitted by advice. Aspects that normally must be preserved include:

- **Evaluation order** of original expressions.
- **Arguments** and target object.
- **Return values**, including primitives, references, and `void`.
- **Exceptions**, causes, and unwinding behavior.
- **Synchronization boundaries**, monitors/locks, and `finally`.
- **Recursion** and nested calls.
- **Visibility/type validity** under compiler/runtime rules.
- **Bytecode verification state** for environments requiring bytecode verification.

A weaving bug can be a technical defect occurring before advice runs; a bug inside advice can also alter the caller's result/exception. Distinguish these two sources when diagnosing.

### 15.1. Do Not Treat "Weaving" as Copying Advice Statements Verbatim Everywhere

A tool may generate bridges, call handlers, compose closures/continuations, or insert conditional statements. The generated code form varies, but it must remain compatible with the published semantic model.

### 15.2. When Advice Is Allowed to Alter Flow

An around advice may skip calling `proceed`, return a fallback, or invoke `proceed` multiple times if the language allows it. That is an **intentional change by advice**, not to be confused with a weaver bug. For operations with side effects, this capability must be carefully governed and tested.

## 16. Performance of the Matching Process and Woven Paths

Costs can lie in two phases:

**Pre-runtime or load-time cost:**

- Parsing expressions.
- Resolving types, syntax/semantic checking.
- Traversing code and building shadows.
- Static matching, optimization, and code generation.
- Transforming or verifying bytecode.

**Per-invocation cost:**

- Passing through an interceptor or woven branch.
- Gathering runtime context.
- Evaluating the dynamic guard.
- Running advice.
- Producing log/trace data and other side effects.

Approximate model:

```text
Total operational cost =
    analysis/weaving cost amortized over lifecycle
  + invocations through candidates * check/interception cost
  + dynamically matched invocations * advice cost
  + allocation, I/O, synchronization, GC, cache effects
```

This is a mental model, not an exact benchmark formula. A tool may optimize steps into simple instructions; a network call inside advice can dwarf the entire matching overhead.

### 16.1. Should Static Conditions Eliminate as Many Points as Early as Possible?

In principle, early elimination of points that definitely cannot match reduces runtime cost. However, you should not alter pointcut **semantics** just to improve metrics. If a requirement needs runtime values, you cannot "cache matching results" solely by method name across all invocations.

### 16.2. Proper Measurement Approach

Separate variants for baseline, instrumentation present with guard false, guard true with lightweight advice, and real advice. Use representative workloads, proper warm-up, and measure throughput/latency/allocation; avoid drawing conclusions from a few `System.nanoTime()` runs or examples containing `System.out.println`.

## 17. Testing Strategy to Prove the Weaver Found the Right Points

A good test suite needs both **positive** and **negative** cases.

### 17.1. Testing Static Matching

Construct similar-looking methods:

```java
void charge(String id);
void charge(String id, long amount);
void charge(int number, long amount);
void chargePreview(String id, long amount);
```

This is an illustrative list of signatures, not a standalone Java class.

If the pointcut selects only `charge(String,long)`, verify:

- The method with the exact signature is selected.
- The single-parameter overload is not selected.
- The overload with a first parameter of `int` is not selected.
- `chargePreview` is not selected if the pattern requires an exact name.

### 17.2. Testing Dynamic Conditions

On the same method, invoke with `amount=999`, `1000`, and `1001` if the guard specifies `amount > 1000`. Verify the exact boundary (greater than vs. greater than or equal to), along with null data, runtime types, and control-flow context if applicable.

### 17.3. Testing Join Point Kinds

A method is called from two places: if the pointcut is **call**, test both call sites; if **execution**, test the executed body. Do not use results from one point kind to conclude the engine supports the other.

### 17.4. Testing Direct Paths and Internal Calls

If the system uses proxies, test calls through the proxy, directly on the target, and calls from inside the target itself. If using bytecode weaving, verify the transformed set of classes and corresponding code paths.

### 17.5. Testing Exceptions, Recursion, and Concurrency

Ensure advice runs the right number of times when methods throw errors, make nested calls, run multithreaded, or have control-flow conditions. Do not use a shared mutable variable to store matching context across all invocations.

### 17.6. Testing Multiple Aspects

When two aspects select the same shadow, test effective ordering, each aspect's guard conditions, and cases where outer advice stops before reaching inner advice.

## 18. Building a Matching Matrix to Verify Expectations

Suppose the general rule is:

> Select `transfer(String,long)` method execution with `amount > 1000` in woven classes.

| Case | Static match? | Dynamic guard? | Advice expected? |
| --- | --- | --- | --- |
| `transfer("A",2000)` right point kind | Yes | True | Yes |
| `transfer("A",500)` right point kind | Yes | False | No |
| `transfer("A",1000)` right point kind | Yes | False | No |
| `transfer("A")` | No | Not evaluated | No |
| `transfer(99,2000)` | No | Not evaluated | No |
| `ping()` | No | Not evaluated | No |
| Method exists, never called | May have shadow | No invocation occurs | No advice execution |
| Method matches signature, outside weaving | No interception on that path | Not evaluated there | No |
| Call goes directly to target, bypassing proxy | Depends on static model | Proxy does not see it | Not via proxy |
| Executed inside tracked control-flow region | Yes | Depends on flow state | Per guard and tool |

Separate **structurally matchable points** from **paths actually intercepted**. The table is an expectation matrix for building tests, not a promise that all tools behave identically.

## 19. Common Misconceptions

**"The weaver only looks for method names."** No. Join point model, signature, declaring type, modifiers, metadata, and context can all affect matching.

**"A syntactically valid pointcut guarantees advice runs."** No. There may be no matching shadows, no invocations, or no weaving path.

**"One matched shadow equals one advice execution."** No. A shadow is structural; invocations can occur many times.

**"All conditions are checked at compile time."** No. Argument values, runtime objects, and control flow may only be known at runtime.

**"Every runtime condition must be evaluated for every method."** Not necessarily. Static matching can eliminate most candidates.

**"Method call and method execution are just two similar names."** No. They describe two different point kinds with different observability scopes.

**"A proxy is a weaver that can intercept any bytecode."** No. A proxy typically intercepts only calls passing through it.

**"Selecting an interface type means selecting all implementations in every tool."** Not necessarily. You must know subtype semantics and where weaving is applied.

**"Adding an annotation makes the weaver automatically see it on every override."** Cannot be assumed; check how metadata is read.

**"Static matching conditions can cache dynamic results by signature."** Wrong when results depend on per-call data.

**"No log proves the pointcut is wrong."** The bug could be in weaving, guards, call paths, or the advice logging itself.

## 20. Exercises with Answers

**1.** A call site inside a loop runs 100 times. The weaver reports one static shadow matched. How many times does advice run?

Do not conclude from one shadow alone. There may be 100 invocations, but it still depends on dynamic conditions, whether the path is actually woven, and whether the point occurs.

**2.** A method is named `transfer`, but its signature is `transfer(String)`; the pointcut requires `transfer(String,long)`. Does `amount` need to be checked at runtime?

Not for that shadow, because parameter count/types already fail static matching.

**3.** `transfer("A",500)` and `transfer("B",5000)` have the same signature. Can the condition `amount>1000` be cached by signature?

No. One does not match, one does; the outcome depends on dynamic data.

**4.** Code in `checkout()` calls `gateway.pay()`. Where is the method-call point, and where is the method-execution point?

Call is at the call site inside `checkout`; execution is in the execution of method `pay`. Tools may support different sets of points.

**5.** A weaver only intercepts through a proxy. Why does an internal call not see advice?

Because the call may go directly on the target object without passing through the proxy. Do not infer that all AOP mechanisms share the same limitation.

**6.** If a pointcut's static part matches but its control-flow condition is false, does advice run?

It does not run under that pointcut condition on that invocation, even though the shadow can match.

**7.** An outer advice receives an error from `proceed`. Is it certain the business logic threw it?

No. An inner advice could have thrown a post-processing error; you must identify the boundary and source.

**8.** How do you verify that a list of 20 woven shadows equals complete policy coverage?

You need an independent expected set, tests for both must-match and must-not-match cases, and runtime verification on real call paths. The number 20 by itself does not prove correctness.

## 21. Checklist When Analyzing a Weaver

- [ ] Identified the model and **join point kinds** supported by the tool.
- [ ] Understood pointcut syntax, grouping logic, and type-resolution mechanism.
- [ ] Distinguished static locations (shadows) from actual invocations.
- [ ] Known whether the tool scans source, bytecode, or runtime metadata.
- [ ] Listed which conditions are resolved statically.
- [ ] Listed which guards still require runtime checks.
- [ ] Known whether weaving occurs at compile time, load time, or runtime.
- [ ] Confirmed the scope of classes/modules being intercepted.
- [ ] Tested overloads, overrides, interfaces, and metadata if relevant.
- [ ] Included call vs. execution and proxy bypass test cases.
- [ ] Included negative cases proving no over-selection.
- [ ] Verified invocation/advice counts instead of only counting shadows.
- [ ] Tested ordering of multiple advices, results, exceptions, and side effects.
- [ ] Measured reasonable overhead and avoided assuming guards are free.
- [ ] Avoided placing sensitive data in advice logging.
- [ ] Maintained traceability for weaving configuration and tool matching messages.

## 22. Summary

**A weaver finds points matching a pointcut by understanding the selection expression, identifying join-point shadows belonging to supported models, matching structurally known conditions, and preparing checks for conditions that still depend on runtime.** Then it composes advice into the appropriate execution paths according to its mechanism—at compile time, load time, or via runtime call interception.

To properly understand an AOP outcome, distinguish four questions: **what does the pointcut describe**, **which points does the weaver actually process**, **which executions satisfy the guard**, and **which advice ultimately runs**. Thinking in those layers helps explain matched or missed points, improve performance, test correctness, and prevent a cross-cutting policy from unintentionally altering business behavior.
