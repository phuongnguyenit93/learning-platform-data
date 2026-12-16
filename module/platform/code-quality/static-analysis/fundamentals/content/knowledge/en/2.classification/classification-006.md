# Bug-Pattern Detection, Property Checking, and Compiler Optimization Support

## Learning Objectives

In static analysis of Java source code and bytecode, the same analysis pass can be used to **find defect risks**, **check a program property**, or **support code transformations for more efficient execution**. After this lesson, you will be able to:

- Classify static analysis tasks into these three purposes instead of calling every tool a "linter."
- Understand the difference between **pattern-based warnings**, **conclusions about a property across execution paths**, and **information supporting optimization**.
- Read a Java example from each group's perspective, including reasoning on CFGs, data flow, and abstract values.
- Evaluate guarantee levels, false negatives, and false positives; know how to use results in the IDE, build, CI, and during code review.

This is a **classification by intended purpose**. They are not three mutually exclusive algorithm families: the same control-flow graph (CFG), data-flow model, or abstract interpretation technique can serve multiple purposes.

## 1. Map of the Three Purpose Groups

| Group | Core question | Desired output | Java examples | Typical guarantee level |
| --- | --- | --- | --- | --- |
| **Bug-pattern detection** | Does the code look like a known defect pattern? | Warning tied to location, rule ID, priority, and suggested fix | Comparing `String` contents with `==`, ignoring a call's return value, closing resources improperly | Usually a **signal to investigate**; does not prove every warning is a bug |
| **Property checking / verification** | Does a property hold on all execution paths within the examined scope? | Property proven in the model, counterexample/violating path, or unknown result | No division by zero, no `null` dereference, untrusted input never reaches an SQL sink | Depends on assumptions, scope, and method rigor |
| **Compiler optimization analysis** | Which values are constant, which computations are unnecessary, which data is still live? | Information to transform code or bytecode **while preserving observable semantics** | Constant propagation, dead store elimination, liveness analysis, escape analysis | A valid transformation must preserve behavior per language semantics and valid assumptions |

Inputs can be source **AST**, CFG, intermediate representation (IR), or `.class` bytecode. One system may read Java source to detect patterns; another reads bytecode after `javac` compilation. Compilers and JVMs also perform many internal static analyses, even though their primary goal may be generating or optimizing machine code.

```mermaid
flowchart TD
    A[Java source code or bytecode] --> B[AST, CFG, intermediate representation]
    B --> C[Control-flow and data-flow analysis]
    C --> D[Bug-pattern detection rules]
    C --> E[Property checking]
    C --> F[Analysis supporting optimization]
    D --> G[Warning requiring investigation]
    E --> H[Conditional proof, counterexample, or unknown]
    F --> I[Information for behavior-preserving transformations]
```

What they share is **reasoning about a program without needing to run every real-world scenario**. What differs is the question asked and how results are interpreted: a suspicious warning is not a proof; a proven property does not mean the program satisfies all business requirements; a valid optimization does not mean the system is bug-free.

## 2. Group A — Bug-Pattern Detection

### 2.1. How It Works

A **bug pattern** is a syntactic or semantic characteristic frequently associated with a mistake. A detector can:

1. Traverse the AST for suspicious syntax, such as comparing two `String`s with `==`.
2. Inspect API calls, data types, annotations, modifiers, and bytecode instruction sequences.
3. Combine CFG or data flow to reduce unhelpful noise, e.g., only reporting a missing `null` check when the value can actually be `null`.
4. Return a rule ID, location, and details helping the developer self-verify.

Rule complexity varies. A style rule may only match AST nodes; a rule finding leaked resources often has to examine multiple branches and object lifetimes. **Not every rule is capable of interprocedural analysis or proving path feasibility.**

### 2.2. Example: Using `==` to Compare String Contents

```java
class StateChecker {
    static boolean isActive(String state) {
        return state == "ACTIVE"; // Reference comparison, not content comparison
    }

    public static void main(String[] args) {
        String state = new String("ACTIVE");
        System.out.println(isActive(state)); // false, even though content is ACTIVE
    }
}
```

This snippet is valid according to `javac`. However, two `String` objects can have identical content while holding different references. A bug-pattern rule can flag the comparison and recommend:

```java
static boolean isActive(String state) {
    return "ACTIVE".equals(state); // null-safe, content comparison
}
```

This fix makes sense because the method's contract here is comparing **values**. Yet we should not turn this warning into "every `==` is wrong": `==` is appropriate for comparing `enum`s, checking if a reference is `null`, or testing whether two variables point to **the exact same object**.

A purely pattern-based detector may not know the author's intent. Thus, the first question when triaging a warning is: **is this comparison meant to check value or object identity?**

### 2.3. Other Patterns and Reasoning Depths

| Pattern to check | Input signal | Why can it be risky? | What must be confirmed |
| --- | --- | --- | --- |
| Ignoring return value of an immutable object | Calling `text.trim()` without using the result | `String` is not mutated in place; the operation may have no intended effect | Did the author really intend to keep the processed string? |
| Assigning a value then overwriting before use | `x = 1; x = 2;` | The first assignment may be redundant or indicate missing logic | Does the right-hand side have side effects? Was a business requirement dropped? |
| Using `Statement` with SQL concatenated from HTTP parameters | String with untrusted source entering an SQL execution API | Query structure may be controlled by input | Is the data properly parameterized? |
| Accessing a variable on a potentially `null` branch | Per the CFG, the variable can still be `null` before the call | May raise `NullPointerException` | Is the path feasible under real contracts? |

Note that the last two rows can be implemented as **security rules or property checks** rather than simple pattern matching. Categorization mainly reflects **the user's goal for the result**, rather than forcing a tool into only one group.

### 2.4. Common Tools

- **PMD**, **SonarJava**: include many source-code rules—some purely structural, others requiring semantic analysis.
- **SpotBugs**: reads bytecode to detect bug patterns; suitable once a project compiles successfully.
- **FindSecBugs**: a plugin extending SpotBugs with many security patterns.
- **Checkstyle**: primarily checks Java conventions and code structure; style warnings do not equate to runtime bug detection.

Rule sets, analytical depth, and integration depend on versions, plugins, and configurations. Do not label every warning from a tool as "security" purely based on the tool's name.

## 3. Group B — Property Checking

### 3.1. A Property Is a Testable Proposition

Whereas bug-pattern detection starts from "what signs look suspicious?", property checking starts from **a proposition that must hold**:

- "Every division executed has a non-zero divisor."
- "No execution path dereferences an object with a `null` value."
- "Resources opened in this method are always closed on all modeled exit paths."
- "Untrusted data never reaches an SQL query execution point via string concatenation."

To avoid misinterpretation, a verification check must specify the **scope of code examined**, **assumptions about inputs and libraries**, **exception/concurrency models**, and **the exact property being checked**. No general tool can decide every non-trivial property completely accurately for every Java program.

Conclusions usually take three forms:

1. **Proven in the model**: all modeled paths satisfy the proposition under stated assumptions.
2. **Counterexample or suspicious path found**: the tool found a condition that could violate the proposition; verify whether that path is genuinely feasible.
3. **Unknown / inconclusive**: analysis budget, model precision, or input information was insufficient to decide.

Do not coerce "unknown" into "safe."

### 3.2. Example: Checking a Guard Before Division

```java
static int average(int total, int count) {
    if (count < 0) {
        throw new IllegalArgumentException("count must be non-negative");
    }
    return total / count; // count == 0 can still happen
}
```

The compiler accepts this snippet. A pattern rule might flag the division suspecting an insufficient guard. A property analyzer can reason more precisely by tracking an **abstract value domain** for `count`:

| Point in program | Value domain of `count` | Conclusion |
| --- | --- | --- |
| Method entry | Any `int` value | Cannot rule out 0 |
| Inside `count < 0` branch | Negative values | Branch throws an exception, does not reach division |
| After check (fall-through path) | From 0 to `Integer.MAX_VALUE` | **0 still exists** |
| At division | From 0 to `Integer.MAX_VALUE` | Cannot prove "divisor is non-zero" property |

```mermaid
flowchart TD
    A[Receive total and count] --> B{count < 0?}
    B -->|Yes| C[Throw IllegalArgumentException]
    B -->|No| D[count can be 0]
    D --> E[total / count]
    E --> F[Risk of ArithmeticException]
```

If the requirement is "item count must be positive," fix the condition to:

```java
static int average(int total, int count) {
    if (count <= 0) {
        throw new IllegalArgumentException("count must be positive");
    }
    return total / count;
}
```

On the path reaching `total / count`, *interval analysis* can deduce `count >= 1`. Consequently, the "no division by zero" property is proven **for this method and the assumptions in this model**. That does **not** prove the computed average is business-correct (e.g., integer division truncates toward zero) or solve all other issues in the method.

### 3.3. Why Are CFG, Data Flow, and Abstract Interpretation Needed?

- **CFG** breaks the program into blocks and branch edges. With a CFG, the analyzer distinguishes paths passing through a check from paths bypassing it.
- **Data flow** propagates state from block to block, such as "this variable may be 0," "this value is untrusted," or "this resource is still open."
- **Abstract interpretation** represents huge sets of concrete values with compact states like integer intervals, `NULL / NON_NULL / MAYBE_NULL`, or tainted value sets.
- **Fixed points** allow analyzing loops: information is iteratively updated until it stabilizes in the abstract domain, sometimes requiring coarsening to guarantee convergence.

For example, if two branches merge at one line and one produces `count = 0` while the other produces `count = 2`, an interval domain can join them into `[0, 2]`. The model preserves the possibility of division by zero, though it may include the value 1 which never actually happens. This is an **approximation**: useful for reasoning over many paths, though not always exact with respect to real states.

### 3.4. Guarantees, False Positives, and False Negatives

An analyzer that is **sound with respect to the modeled defect class** over-approximates *all* possible states. If it concludes **no violating state exists**, we have strong evidence for the property within the stated assumptions; on the flip side, the model may generate warnings on infeasible paths (**false positives**).

Pragmatic bug-finding tools sometimes use heuristics, prune paths, or limit interprocedural analysis to run fast. They can then miss defects (**false negatives**) and **must not automatically be treated as safety provers**. Conversely, a counterexample generated from an abstract model is not guaranteed to be reproducible at runtime.

Other approaches such as *bounded model checking* explore a bounded state space, or deductive verification uses specifications and pre/postconditions to discharge proof obligations. Reading results must always anchor on **the stated limits**, not just a "pass" message.

### 3.5. Security Is a Class of Data-Flow Properties

For *taint analysis* checks, a model can categorize:

| Concept | Examples | Role |
| --- | --- | --- |
| **Source** | HTTP parameters, file contents, external system data | Untrusted origin |
| **Propagation** | Variable assignment, string concatenation, parameter passing across methods | Path carrying untrusted state |
| **Sanitizer / validation** | Checks or safe transformations **tailored to each sink type** | Can alter trust level according to a modeled contract |
| **Sink** | SQL execution APIs, system command builders, HTML output | Location where data can cause dangerous effects |

For SQL, **parameterized queries with `PreparedStatement`** are the appropriate risk-reduction approach, not concatenating strings manually and hoping enough special characters were filtered. A "no source → sink path" conclusion is only as strong as the tool's knowledge of sources, sinks, sanitizers, and inter-method relationships. Reflection, callbacks, or unmodeled libraries can all affect results.

## 4. Group C — Analysis Supporting Compiler Optimization

### 4.1. A Different Question: Which Transformations Preserve Behavior?

An optimizer does not need to emit warnings to the developer. It needs to answer: "How can code be rewritten to reduce computation, memory, or data access **without altering observable behavior**?"

For instance:

```java
static int totalPrice(int units) {
    int base = 20;
    int extra = 5;
    int unitPrice = base + extra;
    return units * unitPrice;
}
```

**Constant propagation** can deduce `base + extra = 25`. **Constant folding** can replace the addition with `25`; thus the final expression is equivalent to:

```java
static int totalPrice(int units) {
    return units * 25;
}
```

This illustrates a **possible transformation**, not a claim that a specific `javac` or JVM version emits this exact representation under every configuration. `javac` may fold some constants at compile time, while the JVM JIT can optimize code further while the application runs.

### 4.2. Data-Flow Questions Serving Optimization

| Technique | Question answered | Optimization opportunity |
| --- | --- | --- |
| **Reaching definitions** | Which assignments can supply the value for this read? | Enables constant propagation, expression simplification, or finding overwritten values |
| **Constant propagation** | Does the variable at this point always hold the same value? | Constant folding and branch simplification |
| **Liveness analysis** | Is a variable's value still used on any path before being reassigned? | Eliminates unnecessary stores; supports register allocation |
| **Dead code / dead store analysis** | Is any computation incapable of affecting observable output? | Reduces redundant code and work |
| **Alias / points-to analysis** | Can two references point to the same memory location? | Determines safe access reordering, coalescing, or elimination |
| **Escape analysis** | Can an object be accessed outside the current scope? | Some JVMs can eliminate allocations or locks when proven safe |

These analyses share the same CFG and data-flow foundation as bug checkers. The difference lies in using results to **alter execution**, rather than merely emitting a warning.

### 4.3. "Value Unused" Is Not Enough to Delete Every Statement

Consider:

```java
static int compute() {
    int value = 3;
    value = 7; // Assignment of 3 no longer affects the result
    return value;
}
```

Here, removing the first assignment is safe with respect to observable behavior.

But if the right-hand side has side effects:

```java
static int computeWithAudit() {
    int value = sendAuditEvent(); // May write logs, perform I/O, throw exceptions...
    value = 7;
    return value;
}
```

The return value of `sendAuditEvent()` is unused, **yet the call cannot simply be removed** unless proven to have no observable side effects. Likewise, an optimization cannot arbitrarily alter exceptions, memory ordering required by the Java Memory Model, `volatile` accesses, or concurrency constraints.

That is why compilers must perform effect analysis, alias analysis, exception analysis, and soundness checks before transforming code.

### 4.4. Where Do `javac`, Bytecode, and the JIT Fit In?

Common execution path:

```text
Java source (.java)
      │
      ▼
javac: language checks, bytecode generation, and some compile-time processing
      │
      ▼
Bytecode (.class)
      │
      ├── SpotBugs / bytecode analyzers (warnings for developers)
      │
      ▼
JVM: interpreter, profiling, optional JIT at runtime
      │
      ▼
Optimized machine code where applicable
```

**Static analysis in a compiler** and **bytecode analysis in a quality tool** differ in purpose. A compiler may use data-flow facts to optimize, whereas SpotBugs uses bytecode to warn about bug risks. The JVM JIT can also combine runtime profiling data and *deoptimization* if optimization assumptions cease to hold. Therefore, "static analysis" is a **component** of JIT optimization, rather than the entire JIT process being static.

Regarding performance, a seemingly logical transformation does not guarantee the actual program runs faster. When performance conclusions matter, measure with a reliable benchmark such as JMH for Java, controlling warm-up and execution conditions.

## 5. One Method, Three Ways of Asking Questions

Consider a hypothetical business example:

```java
static int calculateUnitCost(int total, int quantity) {
    final int serviceFee = 10;

    if (quantity < 0) {
        throw new IllegalArgumentException("quantity");
    }

    int unitCost = total / quantity;
    int fee = serviceFee + 0;
    return unitCost + fee;
}
```

| Perspective | Question | Reasonable outcome |
| --- | --- | --- |
| **Bug-pattern detection** | Is there a division whose divisor guard appears to miss the zero case? | Emits a warning on the guard or division depending on the rule; asks the author to verify |
| **Property checking** | Can `quantity != 0` be proven on every path reaching the division? | No: the fall-through branch allows `quantity == 0`, yielding a concrete counterexample |
| **Optimization support** | Can `serviceFee + 0` be simplified while preserving behavior? | Can be simplified to `10`; this simplification **does not fix** the division-by-zero bug |

If business rules require `quantity > 0`, the right fix is changing the guard to `quantity <= 0` and adding a test for `quantity == 0`, not changing optimizations. If policy allows `quantity == 0` with a special meaning, the developer must define that behavior before fixing.

This table shows that **the same data-flow information can support three different decisions**. Never judge an optimizer by the number of warnings it emits, or judge a bug analyzer by how fast the program runs after analysis.

## 6. Classification by Technique and by Purpose Are Two Different Axes

Besides the three purposes in this lesson, technical literature frequently uses the following pairs of terms:

| Axis | One direction | Other direction | Connection to the three purposes |
| --- | --- | --- | --- |
| **Input** | Source/AST analysis | Bytecode/IR analysis | Both can find bugs or check properties; IR also serves optimization |
| **Context** | Intraprocedural | Interprocedural | Tracing data flows across multiple methods typically requires interprocedural analysis |
| **Control flow** | Path-insensitive | Path-sensitive | Path sensitivity reduces some false alarms but can be costly |
| **Value mutation** | Flow-insensitive | Flow-sensitive | Tracking assignment order matters when proving nullness or liveness |
| **Conclusion style** | Heuristic, prioritizing useful signals | Verification with explicit models and assumptions | A suspicious warning differs from proving absence of defects within specified bounds |

"Security analysis," "linters," "rule-based analysis," or "dataflow analysis" are not sole substitutes for the three goals either. For example, *taint analysis* is a **data-tracking technique**; it can serve a security rule or a property disallowing untrusted inputs from reaching a sink.

## 7. Using Each Group in IDE, Build, and CI

Integrating tools into the workflow should be driven by **what outcome developers need to act on**:

1. **IDE:** enable fast bug-pattern rules to catch mistakes while typing; show locations and fixes when available. For property checks requiring annotations, agree on contracts across the team.
2. **Build:** run explicitly configured analyzers. For bytecode tools, compilation must complete before analysis. Results should include tool and rule-set versions.
3. **Pull request / CI:** prioritize new warnings, defects with clear reproduction paths, and critical properties such as nullness or untrusted data. Do not turn every style warning into a release blocker.
4. **Review:** for *pattern alerts*, reviewers judge code intent; for *property results*, check assumptions and paths; for *optimization* suggestions, weigh observability and benchmark when needed.
5. **Maintenance:** manage legacy warning baselines, document suppression rationales, update rules, and revisit library assumptions when upgrading versions.

For example, in a Maven project:

```bash
mvn -B clean verify
```

This command only executes goals declared or bound in the Maven lifecycle. **It does not automatically enable PMD, SpotBugs, or a property verifier.** Maintainers must configure plugins, goals, execution order, and failure thresholds appropriately. Compiler (`javac`) or JVM JIT optimizations are not a "quality gate" equivalent to static warnings either.

### Reading Tool Messages Properly

| Displayed result | Cautious interpretation | Next action |
| --- | --- | --- |
| "Suspicious use of `==` on strings" | Error-prone **pattern** present; author intent unknown | Check if identity comparison was intended; if value comparison is needed, fix and test |
| "Possible division by zero" | A **modeled path** exists where the divisor may be 0 | Locate the triggering condition; fix the guard and test boundary cases |
| "Nullness check passed" | Nullness property checked **within the checker's scope and assumptions** | Inspect annotations, libraries, and unanalyzed code |
| "Constant propagated / dead store eliminated" | Compiler/JIT may change execution while preserving required semantics | Do not infer "zero bugs"; benchmark if performance matters |
| "No issues found" | Configured rule set produced no findings | Do not infer the entire program is proven safe |

## 8. Practice Exercises

### Scenario A: Classifying Findings

You see the following three messages in a Java project:

- "`String` compared by reference at line 24."
- "Cannot prove divisor non-zero on every feasible path."
- "Local `rate` is constant; multiplication can use folded value."

**Question:** which purpose does each message correspond to? Does any message by itself prove the application is business-correct?

**Suggested solution:** respectively bug-pattern detection, property checking (unproven), and optimization support. None of the messages confirms complete business correctness.

### Scenario B: Checking a Divisor Condition

```java
static int share(int total, int members) {
    if (members != 0) {
        return total / members;
    }
    return 0;
}
```

**Question:** does the "no division by zero" property hold in this snippet? Does that mean returning 0 when there are no members is business-correct?

**Suggested solution:** the guard ensures division only happens when `members != 0`, so the property holds under the code's semantics. Returning 0 is a **separate business decision** that must be verified against requirements or tests.

### Scenario C: Redundant Assignment

```java
int result = 10;
result = expensiveCall();
return result;
```

**Question:** can `result = 10` be removed? Can `expensiveCall()` be removed just because it is "expensive"?

**Suggested solution:** the first assignment can be eliminated because its value is overwritten before being read; `expensiveCall()`, however, produces the return value and may have side effects/exceptions, so it cannot be removed merely because of its name or high cost.

### Scenario D: Reviewing Security Coverage

A tool finds no data path from requests to an SQL sink. The project uses reflection to invoke a query-building library that the analyzer has not modeled.

**Question:** can you conclude there is no SQL injection?

**Suggested solution:** no. The result only reflects what is visible within the analyzer's scope. Inspect how the library handles parameters, use parameterized queries, and add appropriate integration tests.

## 9. Key Takeaways

- **Bug-pattern detection** excels at spotting recurring symptoms, but a warning is a hypothesis that must be confirmed in code context.
- **Property checking** yields stronger conclusions when propositions, assumptions, and scope are well defined; "unknown" must not be equated with "safe."
- **Optimization analysis** uses similar data to find behavior-preserving transformations and is not responsible for fixing all logic or security bugs.
- **CFG, data flow, and abstract interpretation** form the shared foundation of all three, while AST/bytecode/IR determine how the program is approached.
- In a Java workflow, link **warning → path confirmation → fix and test → review → CI**, while letting the compiler/JVM handle semantically valid optimizations.

Understanding the difference between a **suspicious symptom**, a **property proven within a model**, and a **semantically equivalent transformation** will help you pick the right tools, set realistic expectations, and explain static analysis results responsibly.
