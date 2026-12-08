# Static vs. Runtime-Evaluated Conditions in AOP Pointcuts

> **Learning objective:** Distinguish join-point selection conditions decidable from program structure from those depending on data/context at **each execution**; understand how both groups collaborate in a pointcut, evaluation timing, benefits of early filtering, weaving limits, and how to test to avoid over-selection or missed join points.

## 1. Why does the same method match on one call and not another?

Suppose an AOP policy must measure processing time **only when** a payment operation has a priority customer tier and an amount reaching a threshold. The method may be called multiple times:

~~~java
pay("VIP", 120);
pay("VIP", 20);
pay("NORMAL", 150);
~~~

*These are three illustrative calls, not a standalone Java program.*

All three calls invoke the same **method selected by name and signature**. Yet the **argument value** condition holds only on the first call.

To express that policy, two kinds of information are needed:

- **Structural information:** is the `pay(String, int)` method in the intended component type executing? Does the method carry the required declarative marker?
- **Dynamic information:** on a specific call, is `tier` equal to `"VIP"` and does `amount` meet the threshold `100`?

In AOP (Aspect-Oriented Programming), a **pointcut** describes the condition selecting a set of **join points**; **advice** is the extra behavior executed at selected points. Conditions can have a part determinable from code structure and a part that must be checked while the program runs. This is the core distinction between **static matching** and **dynamic matching**.

Do not assume the word “static” here refers only to Java's `static` keyword. “Static” describes **the information needed to decide the condition**, completely distinct from the concept of a **static method**.

## 2. Join points, pointcuts, shadows, and dynamic occurrences

These concepts must be kept distinct:

| Concept | Meaning | Example |
|---|---|---|
| **Join point** | A point/event in the execution model recognizable by the AOP mechanism | An execution of `pay(...)` |
| **Join point shadow** | A location in code capable of producing join points at runtime, in models using this term | The body of `pay(String,int)` or a call site |
| **Pointcut** | A condition selecting join points where a policy applies | Select `pay` when tier is VIP and amount meets threshold |
| **Static condition** | The selection part decidable from provided structural information, needing no data from that specific run | Name, signature, join point kind |
| **Dynamic condition** | The part depending on data or context of a specific occurrence | Argument values, actual object, control flow |
| **Advice** | Behavior performed at selected join points | Record start/end |
| **Weaving** | Mechanism combining aspect behavior into the program | Integrating advice across supported points |

A method is compiled once yet executes many times. For a pointcut relying solely on **method signature**, those executions usually yield the same selection answer (assuming code structure does not change). For a pointcut relying on **actual arguments**, each execution can yield a different answer.

Terms like *shadow* or join point taxonomies belong to specific AOP models; not every tool describes or exposes the same kinds of points.

## 3. Precisely defining static conditions

A condition is **static** when its selection outcome can be determined from **information invariant across occurrences of the considered point**, within the current model and configuration.

Conceptual description example:

~~~text
S(j) =
    kind(j) = METHOD_EXECUTION
    AND declaredMethodName(j) = "pay"
    AND declaredParameterTypes(j) = (String, int)
~~~

If the mechanism knows the join point kind and declared signature upfront, it can conclude that points outside `pay(String,int)` **will never be selected by this part**.

Properties commonly used for static matching when supported by the AOP model:

- Join point kind: method execution, method call, constructor execution, field access…
- Method name, declaring class, and parameter signature.
- Type or package scope within known structure.
- Declaration modifiers like public/private/static/final when meaningful in the expression language.
- Declarative metadata read by the tool at an appropriate stage, such as annotations.
- Code location/call site in models capable of identifying them.

**Important note:** “Determinable from structural information” **does not mean** “must be evaluated at compile time”. A tool might read that information at compile time, class-load time, or when configuring an interception mechanism. **When evaluation happens** differs from **what kind of information the condition requires**.

### 3.1. When does seemingly static information turn out insufficient?

An expression “target object has runtime type `PremiumPaymentService`” depends on the receiver's actual type at run time if that type is not yet guaranteed. Even though the class name is a constant string, the nature of the check can still be **dynamic**.

Conversely, “method is declared in `PaymentService`” can be structural information determinable immediately from method metadata. Distinguishing **declared type** from **runtime type** avoids confusion.

## 4. Precisely defining runtime-evaluated conditions

A **dynamic condition** can be decided only with data/context from an **actual occurrence**. Example:

~~~text
D(event) =
    actualArg(event, 0) = "VIP"
    AND actualArg(event, 1) >= 100
~~~

Argument values change between calls, so for the exact same method, `D` can be true on one event and false on another.

Common sources of dynamic information when supported by the AOP model:

- Parameter values on that invocation.
- Runtime type or identity of the receiver/target.
- Control-flow context: whether the join point occurs inside a particular call chain.
- Runtime-available state that a valid dynamic condition is permitted to inspect.
- Thread/task context, if the tool can propagate and read it at the right join point.

**Dynamic conditions do not automatically have access to every local variable** inside a method body. Each join point model exposes only a defined set of data. For example, AOP intercepting only at method calls can read arguments passed to that interception point; it cannot automatically see all internal variables or subsequent side effects.

### 4.1. “Evaluated at runtime” does not mean “always slow”

An integer comparison at runtime can be very cheap; a complex state lookup can be expensive. Cost depends on the expression and implementation, not just the static/dynamic label. Sound optimization starts by **avoiding dynamic checks at points already guaranteed not to match structurally**.

## 5. Mathematical model: static filtering then dynamic filtering

Let:

- `J`: the set of join points the AOP tool can examine.
- `s`: a candidate structural location/point.
- `e`: a corresponding dynamic occurrence at runtime.
- `S(s)`: the static condition.
- `D(e)`: the dynamic condition.
- `P(e)`: the pointcut's selection outcome for occurrence `e`.

A simple model is:

~~~text
P(e) = S(shadow(e)) AND D(e)
~~~

where `shadow(e)` denotes the structural location associated with dynamic occurrence `e`, when the model defines that concept.

If `S` is false, all of `P` is false **regardless** of arguments, receiver, or control flow. If `S` is true, concluding `P` is true also requires evaluating `D`.

| S (static) | D (dynamic) | P = S AND D |
|---|---|---|
| False | False | False |
| False | True hypothetically | False |
| True | False | False |
| True | True | **True** |

In execution, for points already eliminated by the static part, **there is no need to evaluate D**. This is the basis of two-phase filtering.

Of course, not every pointcut decomposes cleanly into one `S` and one `D` via simple syntax; expressions with multiple OR branches, mixed join point kinds, and complex contexts may require multiple subsets or intermediate states.

## 6. Three outcomes in static analysis: always true, always false, needs runtime check

A useful optimization model analyzes a **join point shadow** and yields one of three states:

1. **NEVER / always false:** definitely never matches the pointcut; no advice logic needs insertion.
2. **ALWAYS / always true:** under the examined information and contracts, always matches; no dynamic check needed for that pointcut itself.
3. **MAYBE / runtime-dependent:** may match; must emit or attach a dynamic check.

Example:

~~~text
Pointcut: execution(pay(String,int)) AND tier == "VIP"

A site refund(String,int):
    structural match = NEVER

A site pay(String,int):
    structural match = MAYBE
    because tier of each run is not yet known
~~~

With a pointcut consisting solely of `execution(pay(String,int))`, that same `pay` site can be concluded **ALWAYS** with respect to pointcut matching, within the defined model.

The labels **ALWAYS / NEVER / MAYBE** explain analysis outcomes; they are not necessarily public enums or APIs of any tool. Also distinguish *whether a pointcut can match* from whether advice **actually runs**: code might never execute in a test case, lie outside weaving scope, or be constrained by interception paths.

## 7. Java 17 example: same method, different selection per call

The following program **simulates** separating static/dynamic conditions using `java.lang.reflect.Proxy`. Using standard Java, it shows:

- **One-time static check during preparation**: interface method has `@Observed`, is named `pay`, and has two parameters of the right types.
- **Dynamic check on each statically eligible call**: `tier` is `"VIP"`, `amount` is at least 100.
- **Interception behavior** prints before/after only for calls satisfying both conditions.

**Limitation to remember:** This is a visual illustration of selection conditions; Java Dynamic Proxy observes only calls **passing through the interface proxy**. It is not an AOP system automatically weaving every join point kind. The `after` section in the program runs only after the target call completes normally.

Save file **`StaticDynamicPointcutDemo.java`**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Map;

public class StaticDynamicPointcutDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface Observed {}

    public interface PaymentService {
        @Observed
        String pay(String tier, int amount);

        String status(String code);
    }

    public static class PaymentImpl implements PaymentService {
        @Override
        public String pay(String tier, int amount) {
            System.out.println("business pay " + tier + " " + amount);
            return "receipt-" + tier + "-" + amount;
        }

        @Override
        public String status(String code) {
            System.out.println("business status " + code);
            return "status-" + code;
        }
    }

    // Structural part: can be prepared ahead of calls.
    static boolean staticMatch(Method method) {
        return method.isAnnotationPresent(Observed.class)
                && method.getName().equals("pay")
                && method.getReturnType() == String.class
                && method.getParameterCount() == 2
                && method.getParameterTypes()[0] == String.class
                && method.getParameterTypes()[1] == int.class;
    }

    // Dynamic part: values may vary on each call.
    static boolean dynamicMatch(Object[] values) {
        return values != null
                && values.length == 2
                && "VIP".equals(values[0])
                && values[1] instanceof Integer amount
                && amount >= 100;
    }

    static Object invoke(Method method, Object target, Object[] values)
            throws Throwable {
        try {
            return method.invoke(target, values);
        } catch (InvocationTargetException e) {
            throw e.getCause();
        }
    }

    public static void main(String[] args) throws Exception {
        Method pay = PaymentService.class.getMethod(
                "pay", String.class, int.class);
        Method status = PaymentService.class.getMethod(
                "status", String.class);

        Map<Method, Boolean> staticMatches = Map.of(
                pay, staticMatch(pay),
                status, staticMatch(status)
        );

        System.out.println("static candidates: pay="
                + staticMatches.get(pay)
                + ", status=" + staticMatches.get(status));

        PaymentService target = new PaymentImpl();
        PaymentService proxy = (PaymentService) Proxy.newProxyInstance(
                PaymentService.class.getClassLoader(),
                new Class<?>[] {PaymentService.class},
                (proxyObject, method, values) -> {
                    boolean staticOk = staticMatches.getOrDefault(
                            method, false);
                    boolean dynamicOk = staticOk && dynamicMatch(values);

                    System.out.println("[pointcut] " + method.getName()
                            + " static=" + (staticOk ? "Y" : "N")
                            + " dynamic=" + (staticOk
                                    ? (dynamicOk ? "Y" : "N")
                                    : "SKIP"));

                    if (dynamicOk) {
                        System.out.println("[advice] before "
                                + method.getName());
                    }

                    Object result = invoke(method, target, values);

                    if (dynamicOk) {
                        System.out.println("[advice] after "
                                + method.getName());
                    }
                    return result;
                }
        );

        System.out.println(proxy.pay("VIP", 120));
        System.out.println(proxy.pay("VIP", 20));
        System.out.println(proxy.pay("NORMAL", 150));
        System.out.println(proxy.status("A-1"));
    }
}
~~~

Compile and run on JDK 17+:

~~~bash
javac StaticDynamicPointcutDemo.java
java StaticDynamicPointcutDemo
~~~

**Exact stdout:**

~~~text
static candidates: pay=true, status=false
[pointcut] pay static=Y dynamic=Y
[advice] before pay
business pay VIP 120
[advice] after pay
receipt-VIP-120
[pointcut] pay static=Y dynamic=N
business pay VIP 20
receipt-VIP-20
[pointcut] pay static=Y dynamic=N
business pay NORMAL 150
receipt-NORMAL-150
[pointcut] status static=N dynamic=SKIP
business status A-1
status-A-1
~~~

### 7.1. Reading the results in two phases

| Call via proxy | Static part | Dynamic part | Advice | Why? |
|---|---|---|---|---|
| `pay("VIP",120)` | True | True | **Yes** | Matches signature/annotation and values |
| `pay("VIP",20)` | True | False | No | Amount below threshold |
| `pay("NORMAL",150)` | True | False | No | Tier is not VIP |
| `status("A-1")` | False | **Not evaluated** | No | Outside selected structure |

The `status` call prints `dynamic=SKIP` to emphasize that **when the static part is definitely false, the dynamic part need not run**. Still, `status`'s business code executes normally. Pointcut conditions decide whether extra behavior attaches; they do not decide whether the business operation executes, unless an advice intentionally alters control flow.

### 7.2. Where are annotations read?

In the example, `@Observed` sits on the **interface** method, and the `Method` passed to the proxy belongs to the interface. `@Retention(RUNTIME)` allows reflection to read the annotation at runtime.

If the annotation were placed **only on the implementation class method** while still inspecting the interface `Method`, `isAnnotationPresent` could differ. Another AOP tool might look up metadata on the target class, interface, resolved method, or inheritance chain. That is a question of **structural information source**, not that annotations suddenly become argument-value conditions.

### 7.3. Static tables do not eliminate all runtime checks

`Map<Method, Boolean>` is built prior to calls to illustrate **preparing structural candidates**. The handler still looks up the candidate flag on each call through the proxy, then checks arguments for eligible calls. Real weaving mechanisms may generate different code, resolve/cache at different times, or omit interception hooks entirely at excluded sites.

Do not equate organizing a `Map` in plain Java with the mandatory algorithm of every AOP engine.

## 8. Why distinguish “dynamic condition” from “advice”?

Some people put value checks inside advice:

~~~text
Broad pointcut: select all executions of pay(...)
Advice:
    if tier = "VIP" and amount >= 100:
        record metrics
~~~

Another approach is expressing the value condition as part of the pointcut (when the AOP language/mechanism supports it) so only qualifying invocations are selected.

**Design difference:**

- **Dynamic pointcut:** expresses *when a join point qualifies for advice participation*.
- **Condition inside advice:** expresses *what behavior advice performs* once triggered by the pointcut.

Both approaches can produce the same log line in a simple example, yet they are **not inherently equivalent** regarding ordering, flow control, return values, exceptions, cost, or composition across multiple advices.

Do not push every business rule into pointcuts. If a condition ties to deep business decisions, it is better to design a clear API/business policy boundary and apply AOP at genuinely cross-cutting boundaries.

## 9. Which structural conditions are typically considered static?

### 9.1. Method names and signatures

Descriptive example:

~~~text
execution of pay(String, int)
~~~

When the mechanism supports method execution join points and knows declared signatures, selection can be decided structurally. With overloads like `pay(String)` and `pay(String,int)`, the two signatures differ; avoid overly broad wildcards that accidentally capture both.

In Java, generic type arguments undergo **type erasure**. An expression attempting to distinguish `List<String>` vs. `List<Integer>` must check actual tool metadata/capabilities; do not assume every generic specialization creates an independent runtime signature.

### 9.2. Classes, interfaces, packages, and modifiers

“Method declared in package X” is usually a structural condition; “actual receiver at runtime has type Y” may require dynamic information. A weaving mechanism may deduce some cases structurally to omit runtime checks, yet you must not conclude backwards that every type-related condition is static.

The `static` modifier in Java is method metadata; checking **whether a method is declared static** can be a static condition. This is completely different from the label “static pointcut matching”.

### 9.3. Annotations/metadata

A declarative marker can be a structural condition if the tool checks it on identified elements (class/method/field). Clarify **declaration placement**, when metadata can be retrieved, annotation inheritance policies, and weaving of related classes.

Not every annotation persists at runtime. Some exist only at source or class-file stages per Java retention; what standard reflection sees differs from bytecode analysis.

## 10. Which dynamic conditions typically need per-occurrence checks?

### 10.1. Argument values

For the same `pay(String,int)`, calls `pay("VIP",120)` and `pay("NORMAL",120)` differ only in input data. If the goal is selecting **VIP**, the pointcut must use runtime value info or another boundary explicitly representing that classification.

### 10.2. Actual target object type

An interface-typed variable can reference multiple implementation classes. If a pointcut distinguishes by **runtime receiver type**, it may need to inspect the execution's object within the scope of `this`, `target`, or equivalent concepts supported by the model.

Distinguish checking **declared method type**, **runtime object type**, and **actual parameter type**. These three need not coincide.

### 10.3. Control flow

A condition like “only when the call occurs **within the control flow of a high-level operation**” depends on context when the join point occurs. AOP models supporting such conditions may need to track context state or execution chains.

A call executing on another thread or as an async task **does not automatically remain in the same context**. Cross-thread data transfer is a separate design concern and cannot be assumed from a pointcut expression alone.

### 10.4. External state

A condition reading mutable state from configuration, an object, or an external component can be dynamic. However, embedding slow I/O or side-effecting calls inside selection conditions requires serious caution. Many pointcut languages intentionally forbid calling arbitrary code like that; where possible, cost, exceptions, and determinism must be clarified.

## 11. Static and dynamic conditions combine logically

Consider predicates:

~~~text
S1 = methodName = "pay"
S2 = declaredReturnType = String

D1 = tier = "VIP"
D2 = amount >= 100

P = (S1 AND S2) AND (D1 AND D2)
~~~

A point matches when **all** conditions hold. Adding an exclusion:

~~~text
E = isInternalCall

P = (S1 AND S2) AND D1 AND D2 AND NOT E
~~~

means even a VIP call meeting the threshold is excluded if it belongs to exception `E`.

OR can permit multiple groups:

~~~text
P = (S_pay AND D_vip) OR (S_refund AND D_highRisk)
~~~

Do not rewrite this expression as:

~~~text
P_wrong = (S_pay OR S_refund) AND (D_vip OR D_highRisk)
~~~

These two expressions **differ**: the wrong form permits cross-combinations `S_pay` with `D_highRisk` or `S_refund` with `D_vip`, even though the original policy did not intend them.

Parentheses indicate **which dynamic conditions belong to which structural group**. In pointcut languages with varying operators, check tool syntax and operator precedence.

## 12. Static matching does not necessarily happen before runtime

Three classification axes are often conflated:

1. **Information kind:** run-independent structure or dynamic context of a run?
2. **Analysis time:** compile time, bytecode processing, class loading, runtime setup, or first invocation?
3. **Execution mechanism:** code weaving, proxy subclasses, interceptors, instrumentation agents, or another mechanism?

A condition using only method name can still be checked at runtime by a simple implementation. It **remains a static condition by content**. Conversely, a condition depending on `amount` typically requires per-execution data, even if interception points were prepared earlier.

### 12.1. Compile-time weaving

An AOP system can analyze structural info and select join point shadows while building code. If dynamic matching remains, generated code can embed runtime checks.

### 12.2. Load-time weaving

Another mechanism can determine structure when classes load and insert dynamic checks at eligible points. Logical outcomes are similar; when structure is processed differs.

### 12.3. Runtime proxy/interceptor

An intermediary mechanism can inspect signatures when creating proxies or handling the first call, then cache results. When each call requires checking actual arguments, dynamic checks must still run on eligible invocations.

**Do not equate all these approaches:** a join point kind available in a code weaver is not necessarily supported by an interface proxy.

## 13. Three-state outcomes and interception optimization

Suppose a pointcut has the expression:

~~~text
(methodName = "pay") AND (tier = "VIP")
~~~

For each method, an analyzer can decide:

| Structural location | Preliminary analysis | Runtime action needed |
|---|---|---|
| `status(String)` | Definitely never matches | No need to check tier |
| `pay(String,int)` | May match | Check tier on each call |
| `pay(...)` with name-only pointcut | Structure suffices to confirm match for selection | No tier condition needed |

Optimization goes beyond reducing comparisons. In some weaving mechanisms, knowing a site **never** matches avoids emitting interception hooks there altogether; knowing it **always** matches eliminates the corresponding runtime check. When dynamic conditions exist, effort focuses on candidates genuinely capable of matching.

However, do not assume every tool performs identical optimizations. Check specifications or verify empirically if performance is critical.

## 14. Limits of dynamic matching

### 14.1. Information available at the join point

A condition requiring “final amount after full business processing” usually cannot be derived at a join point placed **before the method starts** if the amount is computed afterward. To select by **outcome** or internal developments, verify whether the model supports suitable conditions at the right timing, or adjust observation boundaries.

### 14.2. Reading mutable state

An object can change between when the selection condition is checked and when advice finishes. Thus, a dynamic pointcut matching at entry does not guarantee state remains identical throughout the call. When consistency rules are needed, design contracts with snapshots, locks, or business checks where invariants are owned.

### 14.3. Side effects during predicate evaluation

Selection conditions should be predictable. If a predicate has side effects, makes network calls, writes to a database, or throws exceptions, **deciding whether to run advice** turns into a source of state mutation and failure. Many pointcut languages intentionally restrict what can be checked. Where arbitrary predicates are permitted, keep evaluation pure, cheap, and clearly contracted.

### 14.4. `null`, boxing, and argument types

In Java, `null` values and primitive boxing affect runtime condition logic. In the Java 17 example, `amount` reaches the proxy as `Integer` due to primitive `int` in the signature, and comparison uses `instanceof Integer` pattern matching. `"VIP".equals(values[0])` handles a potentially `null` first argument safely.

A pointcut DSL may have custom type/generic matching semantics. Do not copy plain Java check syntax as universal syntax across AOP tools.

## 15. Join point model, pointcut, and weaving scope are separate layers

A completely accurate static/dynamic condition **can still fail to trigger advice**.

For example, suppose the active AOP mechanism supports only method invocations through an interface proxy. Then:

~~~text
client --> proxy --> target.pay("VIP", 120)
             |
             +-- proxy mechanism can evaluate conditions

client ------------> target.pay("VIP", 120)
                            |
                            +-- direct call to target, bypasses proxy
~~~

Both calls have identical methods and arguments. Evaluating `S AND D` alone yields true for both. Yet only the call through the proxy is intercepted by the **illustrative mechanism**.

To diagnose this phenomenon, separate:

- **Join point model:** kinds like call, execution, field access, constructor… supported by the tool.
- **Pointcut:** which points are selected within that model.
- **Weaving scope:** which code/classes/packages were processed by the tool.
- **Runtime path:** whether execution goes through the interception mechanism and triggers the corresponding point.

Fixing a dynamic predicate will not fix a call path that never passes through the proxy or lies outside weaving scope.

## 16. Common mistakes when identifying static conditions

### 16.1. Confusing “static matching” with static methods

An **instance method** can be selected purely from name and signature—meaning static matching. A **static method** can still have runtime-evaluated conditions when the model has an appropriate join point kind, such as argument data.

These two concepts are independent.

### 16.2. Confusing declared type with runtime type

“Parameter declared type = `Object`” can be checked from the signature. “Runtime argument value is a `String`” cannot be deduced solely from the `Object` signature.

### 16.3. Confusing method name with business intent

A static pointcut `name startsWith "save"` might match `saveDraft` and `saveDiagnosticData`, or miss `persistOrder`. A syntactically valid static condition does not guarantee semantically accurate policy coverage.

### 16.4. Confusing an identified point with an occurring event

Static analysis may identify a join point shadow, yet the branch containing it **might never execute** in a test run. Seeing no advice because an event never occurred is different from a static match error.

## 17. Common mistakes when writing dynamic conditions

### 17.1. Caching dynamic results too long

Mistake:

~~~text
First call pay("VIP",120) → match = true
Remember match=true for method pay
Next call pay("NORMAL",20) → reuse match=true
~~~

The **static** part may be cached per method or code site when structural info holds. The **dynamic** part depends on per-call values and must not be reused as an invariant constant simply because the method is identical.

If memoizing dynamic predicates, define keys, immutability, and data lifetimes precisely; in most cases, do not introduce such custom caching yourself.

### 17.2. Overly expensive dynamic conditions

Reading configuration over the network on every call, performing remote lookups, or running complex regexes on huge payloads can cost more than the observed business operation itself. Narrow candidates via structural conditions, use already-available context, and measure realistically.

### 17.3. Capturing context at the wrong time

If a policy requires measuring only when a task genuinely finishes, checking dynamic state when the **task-scheduling** method returns does not reflect the final outcome. Identify the true join point of the event to observe.

### 17.4. Turning dynamic pointcuts into hidden business rules

A complex condition deciding “whether to allow a transaction” probably does not belong hidden inside advice/pointcuts if it is a core business invariant. AOP fits cross-cutting concerns with clear boundaries; critical business outcomes should be expressed and tested in the component owning the policy.

## 18. Advanced case: control-flow conditions

A selection condition like “select `charge` join points only when occurring inside `checkout` processing” typically depends on **runtime control flow**. Each `charge` call might originate from `checkout` or `batchSettlement`; identical signature, different context.

Tool-independent pseudocode:

~~~text
S = execution(charge(...))
D = withinControlFlow(checkout(...))

P = S AND D
~~~

If the tool supports control-flow conditions, it may track active call scopes, execution stacks, or equivalent context mechanisms. However, not every AOP tool supports `withinControlFlow`, and the syntax above is **descriptive only**.

**Note on other threads:** When `checkout` submits a task to run later on another thread, “originated from checkout” and “currently on checkout's stack/control flow” are not automatically equivalent. Clear context-propagation definitions are needed if selecting by cross-thread causal origin.

## 19. Static/dynamic conditions and ordering multiple aspects

One join point may be selected by multiple pointcuts, including static and dynamic ones. Example:

~~~text
P_metrics = execution(pay(...))
P_audit   = execution(pay(...)) AND tier == "VIP"
~~~

A call `pay("VIP",120)` can match both; `pay("NORMAL",120)` matches only `P_metrics`.

`P_audit` being dynamically dependent **does not automatically dictate advice ordering** between metrics and audit. Advice ordering/nesting is a separate issue affecting timings, exceptions, and how many times the target runs.

Therefore, when designing, document separately:

1. **Which points does each aspect select?**
2. **Which advice runs at each point?**
3. **If multiple advices run together, what is their order and result contract?**

## 20. Properly testing both kinds of conditions

A test suite should separate **logical selection** from **runtime observability**.

### 20.1. Logical test matrix

Given `S = method pay(String,int) marked Observed`, `D = tier VIP AND amount >= 100`:

| Scenario | S | D | P |
|---|---|---|---|
| `pay("VIP",120)` | True | True | **True** |
| `pay("VIP",20)` | True | False | False |
| `pay("NORMAL",150)` | True | False | False |
| `pay(null,150)` | True | False | False |
| `status("A-1")` | False | Not evaluated | False |

Tests should verify structural conditions match the right methods/interfaces and dynamic conditions vary per invocation.

### 20.2. Interception-scope test matrix

Even when P is true, verify:

- Calls go through proxies/interceptors when required by the mechanism.
- Classes/methods lie within actual weaving scope.
- The corresponding join point kind is supported by the model.
- Dynamic conditions use data from the **current execution**.
- Advice logs accurately and does not corrupt return values/exceptions.
- Business error paths are handled properly per the chosen advice type.

**Do not conflate the two verification layers:** a unit test where `dynamicMatch` returns true does not prove the full weaving pipeline triggers advice.

## 21. Process for designing pointcuts with static and dynamic conditions

1. **State the policy goal:** “Measure execution time of `pay` for VIP tier and amounts meeting threshold”.
2. **Identify the join point:** are we selecting method **call**, method **execution**, or another kind? Does the tool support it?
3. **Specify the structural part:** which names, signatures, packages, metadata, or declarations define the candidate domain?
4. **Specify the dynamic part:** which arguments, runtime types, control flows, or contexts can vary per call?
5. **Combine logically with parentheses:** especially when mixing multiple `OR` groups and `NOT` exclusions.
6. **State context assumptions:** where arguments are read, which object/metadata, and at what time.
7. **Review performance:** eliminate definitely-false static points early; avoid expensive or side-effecting dynamic predicates.
8. **Create positive/negative test tables:** include overloads, `null`, similar names, boundary values, and consecutive calls.
9. **Verify weaving/runtime path:** invoke through the proper boundary, confirming advice activates accurately.
10. **Test business correctness:** with identical inputs, business logic returns proper results/exceptions; interception policies do not alter processing counts unless intentional.

These steps keep pointcuts readable while avoiding the bug of “same method, so same match result” in systems with dynamic data.

## 22. Self-check questions

### Question 1: Classification

Among the following conditions, which **can be static by the information used**, and which **require runtime data**?

A. Declared method name is `calculate`.

B. First argument on the current call is greater than 100.

C. Method carries a declared annotation visible to the tool.

D. Actual receiver at invocation is a specific subtype, where declared type is insufficient to confirm.

**Answer:** A and C can be decided from structure/metadata; B requires runtime data; D may require runtime type. When the tool executes structural checks still depends on implementation.

### Question 2: Same method

A pointcut selects `pay(String,int)` with VIP tier and amount at least 100. Three calls occur: `pay("VIP",120)`, `pay("VIP",30)`, `pay("NORMAL",120)`. How many match?

**Answer:** One, assuming all three reach valid join points of the same kind. The structural part matches all three; the data part matches only the first.

### Question 3: Misplaced cache

A developer caches `tier == "VIP"` keyed by `Method pay` after the first call. Why is that a bug?

**Answer:** `tier` is a **per-invocation** value, not fixed metadata of `Method`. Caching by method mixes up calls carrying different data.

### Question 4: Does static pointcut mean static method?

**Answer:** No. Static conditions refer to **how selection is decided** from structure. An instance method can still have static selection conditions; a static method can still be observed using dynamic conditions if the model supports the corresponding join point.

### Question 5: Pointcut matches, advice missing

A call `pay("VIP",120)` satisfies all conditions, yet the call goes directly to the target object in the proxy example. Is advice guaranteed to run?

**Answer:** No. The **runtime path** bypasses the proxy, so the proxy mechanism does not observe the call. This is not a bug in the dynamic condition itself.

### Question 6: Async boundary

A `submitAsync()` method returns a handle representing a task. A pointcut selects method execution and reads “running” status when the method returns. Does that measure task state at completion?

**Answer:** Not automatically. You must identify the completion join point/event and how to obtain context at that moment.

### Question 7: OR parentheses

Two policies select `pay` when VIP and `refund` when highRisk. Why can `(pay OR refund) AND (VIP OR highRisk)` be wrong?

**Answer:** The expression allows two unintended cross-combinations. Preserve matching groups: `(pay AND VIP) OR (refund AND highRisk)`.

## 23. Key takeaways

- **Static conditions** use information such as join point kind, declared name/signature, code scope, or metadata, decidable independently of per-occurrence values.
- **Dynamic conditions** use actual context: arguments, receiver, runtime type, control flow, or appropriate state; the same method may match one time and not another.
- **Static matching differs from static methods**, and “static” **does not necessarily mean** “evaluated at compile time”.
- An AOP engine can **eliminate definitely-false points early**, **accept always-true points**, or **insert dynamic checks for potentially matching points**; specific optimizations depend on the mechanism.
- Separate **correctness of the pointcut expression** from **being woven and occurring along the right runtime path**.
- Do not cache dynamic outcomes as method-level constants; verify timing, scope, `null` data, and async contexts.
- A good pointcut clearly states both the **selected structural domain** and **per-execution conditions**, backed by positive/negative tests and preserving business contracts.

The decisive question when inspecting a pointcut is: **“Which part is known before seeing execution data, which part is known only when the join point actually occurs, and does the AOP mechanism observe that occurrence?”**
