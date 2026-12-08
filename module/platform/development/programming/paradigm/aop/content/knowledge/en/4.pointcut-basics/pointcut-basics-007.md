# Combining Conditions with AND, OR, and NOT in Pointcuts

## Lesson Objectives

A **pointcut** describes the **set of join points** at which cross-cutting behavior (*advice*) is applied. On a small system, a criterion such as "every execution of methods marked for observation" may suffice. In real programs, requirements are usually more detailed: "monitor write operations **or** operations with a marker, **but do not** monitor internal instrumentation code." In that case, you need to **combine conditions** using three logical operators:

- **AND:** Both conditions are true.
- **OR:** At least one of the conditions is true.
- **NOT:** The negated condition is not true.

Conceptual example:

```text
(select write operations OR select marked operations)
AND NOT select internal operations
```

This is **pseudocode** illustrating the reasoning, not pointcut syntax you can paste into every AOP tool. Tools may use `&&`, `||`, `!`, keywords `and`/`or`/`not`, predicate APIs, or other syntax. What must stay intact are **event-set selection semantics** and grouping rules via parentheses.

After this lesson, you will be able to design a compound pointcut yourself, build truth tables, apply De Morgan's laws to interpret negations, spot contradictory/overly broad conditions, understand the limits of NOT, and test a working runtime Java 17 example.

## 1. What Do Pointcut Conditions Apply To?

AOP treats a **join point** as an interceptable point or event during execution—for example, a *method execution* or a *method call*, depending on the tool's **join-point model**. A **pointcut** selects points within the scope the tool supports.

Let us denote:

- \(U\): the set of join points we are considering and that the mechanism can recognize.
- \(A\): the set of join points satisfying rule A.
- \(B\): the set of join points satisfying rule B.
- \(C\): the set of join points satisfying rule C.

For example:

- \(A\) = executions of methods belonging to the *storage* group.
- \(B\) = executions of methods marked for monitoring.
- \(C\) = executions of methods belonging to *internal instrumentation*.

Each rule corresponds to a true/false proposition evaluated at the **same join point under consideration**. A compound condition means **filtering by intersection, union, or complement** of sets inside \(U\).

Important: \(U\) **is not the set of every line of code in the project**. It includes only points of the kinds supported by the AOP model/mechanism under consideration. An interface-based dynamic proxy can observe calls passing **through the proxy**, yet does not automatically turn every method body and every call site in the program into interceptable points. Thus, `NOT A` cannot conjure join points in places the tool cannot observe in the first place.

### 1.1. One Static Expression Can Match Multiple Executions

Code snippet:

```java
for (int i = 0; i < 4; i++) {
    repository.save(i);
}
```

There is only **one call site** in source, yet there can be **four call events at runtime**. If the join point kind and interception path match, the compound pointcut will apply to occurrences that actually happen. A dynamic condition (e.g., argument `i > 1`) may be true on some iterations and false on others.

Boolean logic specifies "**which events are selected**," not "**how many times the event will occur**."

## 2. AND: Taking the Intersection

Definition per join point:

```text
A AND B = true   only when A=true and B=true
```

In set terms: \(A \land B\) selects \(A \cap B\).

| A | B | A AND B |
| --- | --- | --- |
| false | false | false |
| false | true | false |
| true | false | false |
| true | true | true |

### 2.1. Example: Both Within Scope and Marked

Suppose A is "method belongs to the data-import group," and B is "method has marker `@Observed`." With `A AND B`, only methods meeting **both** criteria simultaneously are selected.

This is stricter than either criterion alone:

- A data-import operation **without** the marker → excluded.
- A method with the marker belonging to internal metrics → excluded if it is not in the import group.
- A data-import operation with the marker → selected, if the join point kind and interception path are supported.

Pseudocode:

```text
execution(method in import group)
AND methodHasMarker("Observed")
```

Words like `execution` and `methodHasMarker` here are self-descriptive illustrative names; **they are not standard designators for all AOP languages/tools**.

### 2.2. Two Conditions Can Always Contradict

If A selects **method-call join points** and B selects **method-execution join points**, in a model treating the two event kinds as mutually exclusive, `A AND B` can never be true for the same join point. Being related to "the same method" does not make them the same kind of event.

Similarly:

```text
A AND NOT A
```

is always false for the same event if A is a consistent logical predicate. The result is a **pointcut selecting zero points**, not that the tool's advice mechanism is broken.

### 2.3. Note on Dynamic Conditions

For a requirement like "method is marked **and** argument value is valid," the marker part can be recognized from metadata, whereas the argument value is known only per runtime call. Not all AOP systems support dynamic argument matchers in the same way. AND is general logical thinking; argument accessibility and evaluation timing depend on technology.

## 3. OR: Taking the Union

Definition:

```text
A OR B = true   when A=true, B=true, or both are true
```

In set terms: \(A \lor B\) selects \(A \cup B\).

| A | B | A OR B |
| --- | --- | --- |
| false | false | false |
| false | true | true |
| true | false | true |
| true | true | true |

### 3.1. Example: Selecting by Group or Marker

Suppose:

- A = executions of methods whose names start with `create`.
- B = executions of methods marked `@Tracked`.

The expression:

```text
methodNameStartsWith("create")
OR methodHasMarker("Tracked")
```

will select **both** an unmarked `createDraft` method **and** a marked `submit` method. A `createInvoice` method that also carries the marker is merely **matched by the OR expression**; the Boolean expression itself does not say advice must run **twice**.

**Distinguish two things:**

1. **One compound pointcut** `A OR B` bound to **one advice**: if a join point matches both A and B, logically it is still one point selected by the compound pointcut.
2. **Two separate advices/aspects**, one bound to A and one bound to B: if the same join point matches both, **both advices can run**. Actual frequency and ordering also depend on the engine and configuration.

Counting "two true conditions" and concluding "two executions of a single advice" is a logical error.

### 3.2. OR Often Widens Scope Beyond Intent

The condition `A OR B` selects **at least as many points as** A or B individually. If B accidentally means "every public method," OR virtually swallows A's restriction for public methods. Always audit the widest OR branch.

An OR criterion can also pull in methods meant to be excluded: a branch added later might match internal functions, code handling sensitive data, or extremely hot paths. Therefore, in many designs, exclusions should be placed **outside the entire OR group**.

## 4. NOT: Taking the Complement in the Considered Set

Definition:

```text
NOT A = true   when A=false
```

| A | NOT A |
| --- | --- |
| false | true |
| true | false |

In set terms, NOT A is \(U \setminus A\), the complement of A **within set \(U\)**.

### 4.1. Using NOT to Exclude Internal Code

Example: log operations carrying a marker, but do not log the logging system itself.

```text
methodHasMarker("Observed")
AND NOT belongsToInternalLogging()
```

This scoping expression is useful because it avoids certain reentrant loops:

```text
advice -> logger -> internal method -> advice -> logger -> ...
```

However, a single NOT alone is not enough to guarantee avoiding all recursion. You must identify which methods the logger calls, which join point kinds the tool intercepts, and whether other auxiliary call paths still slip into the pointcut.

### 4.2. Standalone NOT Very Easily Becomes Too Broad

```text
NOT methodHasMarker("Internal")
```

can select **every join point the tool can see** that lacks the internal marker: business methods, utilities, system operations, code added later, etc. If the goal is merely selecting command-handling methods in a specific module, impose a positive boundary first:

```text
belongsToModule("command")
AND NOT methodHasMarker("Internal")
```

NOT has its highest value when used as an **explicit exclusion condition** following a sufficiently narrow positive selection set.

### 4.3. NOT Does Not Expand Interception Capability

If the tool intercepts only calls through a proxy, `NOT withinInternalModule()` does not make it intercept direct calls to the target or field accesses. If a join point kind is unsupported, negating a condition on that kind does not "bring that kind into \(U\)." Every negation must be understood relative to the **join-point model and weaving scope**.

## 5. Combining All Three Operators: Parentheses Decide the Result Set

Consider three conditions:

- **A:** Method name starts with `create`.
- **B:** Method has marker `@Tracked`.
- **C:** Method has marker `@Internal`.

Requirement: "Select methods in the creation group **or** carrying the tracking marker, **except** internal methods."

Written faithfully to intent:

```text
(A OR B) AND (NOT C)
```

Not equivalent to:

```text
A OR (B AND (NOT C))
```

In the second expression, branch A **is not subject to** the exclusion condition C: a `createInternal` method satisfying both A and C is still selected.

### 5.1. Truth Table to Catch Mistakes

| A | B | C | (A OR B) AND NOT C | A OR (B AND NOT C) |
| --- | --- | --- | --- | --- |
| false | false | false | false | false |
| false | false | true | false | false |
| false | true | false | true | true |
| false | true | true | false | false |
| true | false | false | true | true |
| true | false | true | **false** | **true** |
| true | true | false | true | true |
| true | true | true | **false** | **true** |

The two rows with `A=true`, `C=true` show the consequence: the second expression **bypasses the internal exclusion** for the entire `create` group.

### 5.2. Precedence and Parentheses

In Boolean algebra and common syntaxes with standard operator precedence, the order is usually:

1. **NOT** applies to the expression immediately following it.
2. **AND** binds two propositions.
3. **OR** joins propositions.

Thus `A OR B AND NOT C` is usually parsed as `A OR (B AND (NOT C))`, **not** `(A OR B) AND (NOT C)`. Nevertheless, do not assume every pointcut language shares Java's syntax or precedence. For pointcuts with multiple operators, **always use explicit parentheses** per the tool's documentation.

Semantically, read from the outside in: "**select (A or B), then exclude C**." Phrasing it this way usually reveals where parentheses belong.

### 5.3. Parentheses Do Not Dictate Advice Execution Order

`(A OR B) AND NOT C` is a **selection condition**; it does not mean "run A before B," "run B after C," or "AOP checks at runtime strictly left-to-right." Execution order of multiple advices is decided by **precedence/order** and the weaving mechanism.

In pure Java Boolean evaluation using `&&`/`||`, the language specifies left-to-right **short-circuit evaluation**. Do not apply that Java evaluation rule to every pointcut DSL or optimizing/weaving matcher engine. A tool may simplify static conditions, reorder internal filters, or transform into another structure as long as it preserves its documented **matching semantics**.

**Never write pointcuts intending side effects based on predicate evaluation order**, because pointcuts are selection tools, not business workflow control flow.

## 6. Useful Boolean Laws When Designing Pointcuts

The laws below hold for **pure predicate logic**, meaning conditions express consistent true/false propositions over the same join point universe. Practical results still depend on matcher/tool capabilities.

| Law | Equivalent Expression | Meaning for Pointcuts |
| --- | --- | --- |
| Commutativity of AND | `A AND B = B AND A` | Swapping two criteria does not change the selected join point set. |
| Commutativity of OR | `A OR B = B OR A` | Swapping OR branches does not change the selected set. |
| Associativity of AND | `(A AND B) AND C = A AND (B AND C)` | Required criteria can be regrouped. |
| Associativity of OR | `(A OR B) OR C = A OR (B OR C)` | Acceptable sets can be regrouped. |
| Distributivity | `A AND (B OR C) = (A AND B) OR (A AND C)` | One restriction A applies to both branches B and C. |
| Absorption | `A OR (A AND B) = A` | The `A AND B` branch is redundant when A is already present. |
| Idempotence | `A AND A = A`; `A OR A = A` | Repeating a criterion does not multiply advice executions. |
| Complement | `A AND NOT A = false`; `A OR NOT A = true` | Condition is always false or always true in the universe considered. |
| Double negation | `NOT (NOT A) = A` | Two negations cancel out. |

### 6.1. De Morgan's Two Laws

```text
NOT (A OR B) = (NOT A) AND (NOT B)
NOT (A AND B) = (NOT A) OR (NOT B)
```

Read in words:

- **Not in A or B** means **not in A and also not in B**.
- **Not in both A and B simultaneously** means **at least one of the two conditions is false**.

For example, to exclude **both groups** `Internal` and `Generated`, the accurate expression is:

```text
base
AND NOT (Internal OR Generated)
```

equivalent to:

```text
base
AND NOT Internal
AND NOT Generated
```

Common wrong expression:

```text
base
AND (NOT Internal OR NOT Generated)
```

The wrong expression excludes only when **both** `Internal` and `Generated` hold simultaneously, whereas most cases belonging to just one group remain selected.

### 6.2. Distinguish Logical Equivalence from Compilability

Two expressions may be equivalent on paper, yet an AOP tool can restrict where operators, designator types, variable constraints, or context bindings appear. For example, some matchers require consistent bindings across OR branches; a variable bound in one branch might not be available in the other. Therefore:

1. Prove both expressions yield the same matching set logically.
2. Verify **syntax, binding, and the join-point model** allow expressing them.
3. Test with points inside and outside the desired scope.

Do not rewrite a pointcut solely because "Boolean simplification is definitely equivalent" while ignoring specific binding rules.

## 7. Compound Pointcut Expressions Are Not Business Rules

A pointcut selects **when advice is triggered**. It does not replace billing rules, state-transition decisions, or business data integrity checks.

Example of a business condition:

```text
customer has permission to edit document
AND document is not locked
AND update deadline has not expired
```

This is a **domain authorization/state-mutation rule**. Even though it can be written with AND/OR/NOT, hiding it entirely inside invisible advice makes tracing difficult and creates security gaps if any call path bypasses the AOP mechanism. Use domain services/policies and enforce checks at trusted boundaries; if needed, AOP can supplement technical handling at points with proven coverage.

A more appropriate pointcut:

```text
(method in observed group OR has marker "Observed")
AND NOT internal method of instrumentation
```

This expression defines **observation collection scope**, not how to decide a business outcome.

## 8. Runnable Java 17 Example: Using OR Then AND NOT at Runtime

Standard Java does not provide a general pointcut engine out of the box. We can simulate **combining predicates** via `java.lang.reflect.Proxy`: whenever a caller invokes a method through the proxy, the handler evaluates the rule:

```text
(A OR B) AND NOT C

A = method name starts with "create"
B = interface method has @Tracked
C = interface method has @Internal
```

**The purpose of the example** is demonstrating condition composition, point selection order, and call-path limits. It **does not** provide a full pointcut language, support all join points, or represent the capabilities of other weaving mechanisms.

Create file `PointcutBooleanDemo.java`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class PointcutBooleanDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Tracked { }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Internal { }

    interface JobApi {
        @Tracked
        String submit(String id);

        String createDraft(String id);

        @Tracked
        @Internal
        String internalSync();

        @Internal
        String createInternal(String id);

        String status();
    }

    static final class JobService implements JobApi {
        @Override
        public String submit(String id) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("blank id");
            }
            System.out.println("TARGET submit " + id);
            return "ACCEPTED:" + id;
        }

        @Override
        public String createDraft(String id) {
            System.out.println("TARGET createDraft " + id);
            return "DRAFT:" + id;
        }

        @Override
        public String internalSync() {
            System.out.println("TARGET internalSync");
            return "SYNCED";
        }

        @Override
        public String createInternal(String id) {
            System.out.println("TARGET createInternal " + id);
            return "INTERNAL:" + id;
        }

        @Override
        public String status() {
            System.out.println("TARGET status");
            return "READY";
        }
    }

    static JobApi observed(JobApi target) {
        return (JobApi) Proxy.newProxyInstance(
                JobApi.class.getClassLoader(),
                new Class<?>[] { JobApi.class },
                (proxy, method, args) -> {
                    boolean a = method.getName().startsWith("create");
                    boolean b = method.isAnnotationPresent(Tracked.class);
                    boolean c = method.isAnnotationPresent(Internal.class);
                    boolean selected = (a || b) && !c;

                    System.out.println("SELECT " + method.getName()
                            + "=" + selected);
                    if (selected) {
                        System.out.println("ADVICE before " + method.getName());
                    }

                    try {
                        Object result = method.invoke(target, args);
                        if (selected) {
                            System.out.println("ADVICE returning "
                                    + method.getName());
                        }
                        return result;
                    } catch (InvocationTargetException ex) {
                        if (selected) {
                            System.out.println("ADVICE throwing "
                                    + method.getName());
                        }
                        throw ex.getCause();
                    }
                }
        );
    }

    static void show(String result) {
        System.out.println("RESULT " + result);
    }

    public static void main(String[] args) {
        JobApi target = new JobService();
        JobApi proxy = observed(target);

        show(proxy.submit("P1"));
        show(proxy.createDraft("D2"));
        show(proxy.internalSync());
        show(proxy.createInternal("D3"));
        show(proxy.status());

        try {
            proxy.submit("");
        } catch (IllegalArgumentException ex) {
            System.out.println("CALLER " + ex.getMessage());
        }

        show(target.submit("P2"));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac PointcutBooleanDemo.java
java PointcutBooleanDemo
```

Expected output:

```text
SELECT submit=true
ADVICE before submit
TARGET submit P1
ADVICE returning submit
RESULT ACCEPTED:P1
SELECT createDraft=true
ADVICE before createDraft
TARGET createDraft D2
ADVICE returning createDraft
RESULT DRAFT:D2
SELECT internalSync=false
TARGET internalSync
RESULT SYNCED
SELECT createInternal=false
TARGET createInternal D3
RESULT INTERNAL:D3
SELECT status=false
TARGET status
RESULT READY
SELECT submit=true
ADVICE before submit
ADVICE throwing submit
CALLER blank id
TARGET submit P2
RESULT ACCEPTED:P2
```

### 8.1. Evaluating Each Row of the Rule

| Method | A: name `create...` | B: `@Tracked` | C: `@Internal` | `(A OR B) AND NOT C` |
| --- | --- | --- | --- | --- |
| `submit` | false | true | false | **true** |
| `createDraft` | true | false | false | **true** |
| `internalSync` | false | true | true | **false** |
| `createInternal` | true | false | true | **false** |
| `status` | false | false | false | **false** |

- `submit` is selected via **B** even though it fails A.
- `createDraft` is selected via **A** even though it fails B.
- `internalSync` has B, yet is excluded by **NOT C**.
- `createInternal` has A, yet is still excluded by **NOT C**. This is the exact case that exposes writing `A OR (B AND NOT C)` by mistake.
- `status` satisfies neither A nor B, so it is not selected.

The handler prints `SELECT` for **every method called via the proxy** for instructional purposes. In a real application, handler cost and skipping unmatched points may differ.

### 8.2. Why Does `submit("")` Still Trigger Advice?

The compound condition inspects only method name and annotations, **not the value of `id`**. `submit("")` still satisfies B and not C, so before advice runs; the target validates `id` and throws `IllegalArgumentException`; the handler prints `ADVICE throwing` and then rethrows the original cause from `InvocationTargetException`.

This clearly separates two layers of logic:

- **Pointcut:** selects where advice runs.
- **Business validation:** decides whether `id` data is valid.

Do not turn pointcuts into a place to hide all business rules.

### 8.3. Why Does `target.submit("P2")` Not Print `SELECT`/`ADVICE`?

This call goes directly to the target, **bypassing the proxy**. Although `submit` on the interface carries the marker, the handler receives no event. This is a **limitation of the dynamic proxy approach in the example**, not a claim that all AOP tools can only observe calls through proxies.

### 8.4. Annotations on the Interface Do Not Automatically Inherit to Implementations

The `Method` received by the handler in the example is the interface proxy's method. `method.isAnnotationPresent(...)` inspects metadata there. Moving `@Tracked` or `@Internal` onto the implementation without **changing the matcher** can change results. Other weaving or matcher mechanisms may follow different metadata lookup rules. When testing marker-based pointcuts, verify **where annotations are declared and where the matcher looks**.

### 8.5. A Quick Exercise Changing Parentheses

Try changing just one line:

```java
boolean selected = a || (b && !c);
```

Now `createInternal` satisfies A and gets selected even though C=true. You will see `SELECT createInternal=true` along with before/after advice lines for that method. Keep the test inputs unchanged, compare outputs, and explain using the truth-table row A=true, B=false, C=true. This experiment demonstrates **how the matched set shifts when changing parentheses**, not a recommendation to use the wrong expression.

## 9. Combining Static Conditions and Dynamic Conditions

An AOP tool can select points based on:

- **Static information:** method signature, join point kind, package, class name, visibility, annotations recognized at build/weaving time.
- **Dynamic information:** actual receiver, arguments, runtime state, context, or `cflow` if supported by the tool.

Suppose you want to monitor marked methods **and** only invocations where `debug=true`:

```text
hasMarker("Tracked")
AND runtimeDebugFlagIsTrue
```

In a model supporting both, the method structure can be a static candidate while the debug condition must be checked **on each execution**. If there are 20 calls to the same method and debug is true on only 5 of them, advice fires per that condition on those 5 invocations, assuming all calls pass through the interception mechanism and no other conditions interfere.

### 9.1. OR Between Static and Dynamic Conditions

```text
hasMarker("Critical")
OR runtimeContext("sampled") == true
```

If the marker branch is always true for a method, logically the `sampled` branch does not affect whether that method is selected. However, you **must not assume** how many times or in what order the engine evaluates the dynamic branch, unless the tool provides a contract on that behavior.

### 9.2. Value Binding Must Stay Consistent Across Branches

Some pointcut DSLs allow "binding" arguments, targets, or annotations into variable names used by advice. When combining with OR, a value bound in only one branch might not exist in the other branch. The tool may reject the expression or require compatible bindings across all branches; merely joining Booleans is not always valid.

Dangerous conceptual example:

```text
( matchArgument(x) OR matchMarker("Tracked") )
-> advice uses x
```

If an event matches only the marker branch, where does `x` come from? This must follow specific binding rules, or split the pointcut/advice so the data contract stays clear.

## 10. Condition Types: Do Not Combine Incompatible Join Point Kinds

Points in AOP can be defined as method calls, method executions, field gets/sets, constructor executions, or other events, **depending on tool capability**. If the same event cannot simultaneously be both a "call" and an "execution" under the model in use, the expression:

```text
callOf("save") AND executionOf("save")
```

usually has an **empty intersection** even though the call and execution pertain to the same method. Having the same name does not mean two predicates are true at the same join point.

Meanwhile:

```text
executionOf("save") AND insideModule("storage")
```

can be a meaningful intersection if both matchers apply to the same kind of point.

An OR rule between two different point kinds may mean "select `call` **or** `execution` points" if the tool permits. Yet that can produce **multiple interception points for a single logical action** (one call and one execution); assess logging intent and duplicate-counting risks.

## 11. Designing Compound Pointcuts via a Verifiable Process

### Step 1: Write the Requirement in Words First

Example: "Record latency for methods with `@Observed` **or** belonging to the data-import group, **excluding** methods in the internal logging module."

Split into propositions:

```text
A = has Observed marker
B = belongs to import group
C = belongs to internal logging module

Desired result: (A OR B) AND NOT C
```

Writing it in natural language helps avoid missing **the scope of negation**.

### Step 2: Choose the Join Point Universe

State clearly whether you are selecting **method execution**, **method call**, or another event. Confirm the language/tool supports that kind. Determine whether the desired points pass through proxies, are woven, or use another interception mechanism. Otherwise, even valid Boolean logic produces no advice at runtime.

### Step 3: Specify Each Predicate

Each proposition needs a testable definition:

- What does "belongs to import group" mean: package, namespace, class, marker, or explicit list?
- Which declaration is checked for "has marker": interface, implementation, or inherited method?
- Does "internal" include generated code, logging helpers, and background tasks?
- Are runtime conditions on parameters, object types, or request context needed?

Vague definitions create vague pointcuts.

### Step 4: Use Parentheses to Express Intent

Write `(A OR B) AND (NOT C)` in full instead of `A OR B AND NOT C`. For long expressions, extract subgroups into meaningful names if the DSL or tool supports it; do not duplicate a complex condition everywhere.

### Step 5: Build a Minimal Test Case Table

A pointcut with OR and NOT typically needs at least:

| A | B | C | Expected |
| --- | --- | --- | --- |
| false | false | false | Excluded because neither positive branch holds. |
| true | false | false | Selected via A. |
| false | true | false | Selected via B. |
| true | true | false | Selected; one Boolean pointcut matched. |
| true | false | true | Excluded via C. |
| false | true | true | Excluded via C. |
| true | true | true | Excluded via C. |

The `A=true, C=true` case is especially important because it exposes missing parentheses quickly.

### Step 6: Verify on Actual Execution Paths

Run integration tests through the real AOP mechanism. Include:

- **Positive:** valid points must receive advice; verify count and order.
- **Negative:** points outside the rule must not be affected; especially exclusions.
- **Boundary:** overloaded/inherited methods, markers on interfaces vs. implementations, internal self-calls, direct targets, async.
- **Error path:** target throws an exception; advice records accurately without inadvertently changing the exception.
- **Load:** does a broad point set generate excessive logging or exceed overhead budgets?

Matching source line count does not prove runtime advice frequency; measure on realistic workloads to evaluate cost.

## 12. Common Mistakes When Using AND/OR/NOT

### 12.1. Forgetting Parentheses When Excluding

Wrong for the goal:

```text
A OR B AND NOT C
```

If semantics bind AND tighter than OR, branch A is not excluded by C. Write:

```text
(A OR B) AND NOT C
```

to exclude C from the **entire** selected set.

### 12.2. Using OR Instead of AND

Wanting "both inside the payment module **and** carrying the tracking marker" yet writing `A OR B` selects methods satisfying only one condition. This is a **scope-widening bug**, which can cause severe system impact if advice alters behavior.

### 12.3. Negating Without a Positive Bound

`NOT Internal` can select almost every available point. Establish a clear base, such as `insideApiBoundary AND NOT Internal`.

### 12.4. Negating the Wrong Grouping per De Morgan's Laws

Wanting to exclude **both** A and B yet writing `NOT A OR NOT B` is overly broad. The right form is `NOT (A OR B)`, equivalent to `NOT A AND NOT B`.

### 12.5. Confusing OR with Two Independent Advices

`A OR B` is a set-selection operation, not an instruction to run advice twice when both A and B hold. If there truly are two independent aspects/advices, analyze ordering and frequency per their separate configuration.

### 12.6. Believing NOT "Catches" Points Unsupported by the Engine

Negating a predicate does not turn field access, constructors, or self-invocation outside proxies into interceptable events. **The join-point model and interception path are prerequisites.**

### 12.7. Intentionally Creating Side Effects in Predicates

Pointcut logic should express criteria; do not rely on `A` "running" before `B` to increment counters, open resources, or make business decisions. The matcher mechanism may optimize, cache, or evaluate in its own way.

### 12.8. Too Many Special-Case Branches

Expressions like `(A OR B OR C ...) AND NOT (X OR Y OR Z ...)` become hard to understand, especially as multiple modules add rules. Name subgroups, document scope, test branches individually, and re-verify after refactors. Do not inflate pointcut complexity merely to hide business workflows.

## 13. Check Your Understanding

**Question 1.** A=true, B=false, C=true. What are the values of `(A OR B) AND NOT C` and `A OR (B AND NOT C)`?

**Answer:** The first expression is false because C excludes the whole set; the second is true because A is already true.

**Question 2.** You want every point in A or B, excluding both C and D. Which expression do you choose?

```text
(A OR B) AND NOT (C OR D)
```

That expression is equivalent to `(A OR B) AND NOT C AND NOT D` by De Morgan's laws.

**Question 3.** Why does `A OR A` not make a single advice run twice?

**Answer:** Idempotence law: `A OR A` selects the same set as A. Running multiple advices or repeating runtime events is a separate matter.

**Question 4.** Why can `NOT marker("Internal")` be dangerous?

**Answer:** It selects nearly every point in the observable universe lacking that marker; easily affects too many functions and creates overhead or inappropriate data logging.

**Question 5.** A method has the right marker but is called directly on the target while the system uses only interface proxies. Will advice definitely run?

**Answer:** No. Calls must go through the configured proxy; a Boolean match does not create an interception path on its own.

**Question 6.** A method is called ten times; dynamic condition branch A is true on only four calls, and B is false on all calls. With `A OR B`, how many times can advice run?

**Answer:** Four times if the engine supports dynamic matchers, all calls go through the interception path, and each matching call triggers advice once.

**Question 7.** Does `callOf("save") AND executionOf("save")` naturally equate to "every save"?

**Answer:** No. In models separating call and execution, both join point kinds cannot simultaneously hold on one event. Choose the point kind matching your intent.

## Conclusion

Combining pointcuts with **AND, OR, and NOT** is fundamentally a problem of taking **intersections, unions, and exclusions** within a set of join points observable by the AOP mechanism. AND narrows scope; OR widens scope; NOT removes unwanted events, though only within the universe supported by the tool. Parentheses preserve intent, especially in the `(A OR B) AND NOT C` pattern. Always verify both layers: **is the selection logic right**, and **do execution paths actually pass through the interception mechanism**. A reliable compound pointcut has a clear truth table, positive/negative cases, and verified runtime evidence.
