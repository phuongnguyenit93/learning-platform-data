# Cyclomatic Complexity and the Scope the Metric Reflects

In the `CODE_QUALITY_FUNDAMENTALS` module, the goal is to understand the attributes that determine whether source code is **reliable, understandable, and modifiable**. In the **Complexity** chapter, a common tool for observing *control-flow* complexity is **cyclomatic complexity** (often denoted `V(G)` or `M`). This metric is useful for finding methods with many decision branches that need careful reading, testing, or modification.

However, a single number cannot represent all aspects of code quality. A method with low cyclomatic complexity can still contain a resource-intensive algorithm, hidden dependencies, concurrency bugs, or a confusing business rule. Conversely, a method with many branches that clearly expresses business rules does not necessarily need to be split immediately.

This lesson focuses on two questions: **What does the metric actually measure?** and **how should we use, interpret, and bound it to improve code quality?**

After studying this lesson, you can:

- Explain cyclomatic complexity based on a control-flow graph (CFG).
- Compute the metric on simple Java examples and recognize cases where tools calculate differently.
- Distinguish the number of independent paths from the number of input cases, execution paths, and test cases.
- Identify important characteristics that the metric does **not** reflect.
- Use the metric as a signal to prioritize reviews, test design, and contextual refactoring.

## 1. Control-Flow Complexity

Programs do not always execute straight from the first line to the last. Constructs such as `if`, `switch`, loops, short-circuit conditions, and certain exception paths create choices about the next step.

For example, the following snippet has three outcomes depending on account state:

```java
static String accessLevel(boolean active, boolean admin) {
    if (!active) {
        return "DENY";
    }
    if (admin) {
        return "ADMIN";
    }
    return "USER";
}
```

The reader must understand two decisions: whether the account is active, and if so, whether it has admin rights. When changing authorization requirements, a developer must identify these branches and check whether changes affect existing valid cases.

Cyclomatic complexity was proposed by Edsger McCabe as a structural measure of control flow. It is based on the number of **linearly independent** paths in the CFG—that is, a basis set of paths capable of representing the selection structure in the graph. In a simple count with two-way decisions, each additional decision typically increases the metric by one.

Do not confuse “independent paths” with every sequence of statements a program can execute. A loop can run 0, 1, 2, ... times, so the number of concrete execution paths can be huge or unbounded, while the method's cyclomatic score remains finite.

## 2. Calculating from a Control-Flow Graph

A **CFG** describes the steps and control transfers in a unit of code:

- A **node** represents a step, basic block, or decision point; block granularity may vary as long as it is consistent.
- An **edge** represents a possible transition from one step to another.
- Conditional branches create additional paths. In the common modeling convention, all method exit points connect to a single common exit node for calculation.

For a connected CFG corresponding to **one method**, the standard formula is:

\[
V(G) = E - N + 2
\]

where `E` is the number of edges and `N` is the number of nodes in the CFG. When multiple independent connected components are measured together, the general form is `V(G) = E - N + 2P`, where `P` is the number of components. When analyzing a single method with a standard CFG, `P = 1`.

For graphs containing only **two-way** decision points and single-exit non-decision nodes, you can count quickly:

\[
V(G) = D + 1
\]

where `D` is the number of binary decision points. When there are multi-way branches with more than two outgoing paths, calculate from actual CFG outgoing edges or tool conventions instead of mechanically applying `D + 1`.

### Verification Example Using a CFG

Simplified graph for the `accessLevel` method:

```mermaid
flowchart TD
    A(["Enter method"]) --> B{"!active?"}
    B -->|Yes| C["return DENY"]
    B -->|No| D{"admin?"}
    D -->|Yes| E["return ADMIN"]
    D -->|No| F["return USER"]
    C --> G(["Exit"])
    E --> G
    F --> G
```

The diagram has **7 nodes**, **8 edges**, and one connected component. Thus `V(G) = 8 - 7 + 2 = 3`. The quick count also yields `2` `if` conditions + `1` = **3**.

Three basis paths can be represented by the following scenarios:

| Scenario | `active` | `admin` | Result |
| --- | --- | --- | --- |
| Account disabled | `false` | any | `DENY` |
| Active account and administrator | `true` | `true` | `ADMIN` |
| Active account and regular user | `true` | `false` | `USER` |

An input variant `active=false, admin=true` follows the same first branch as `active=false, admin=false`; it does not create another independent control path. Still, sharing a control path does not mean all data values along that path are business-equivalent.

### Interpreting the Measurement Within Its Proper Scope

In this example, `V(G)=3` says the structure has three basis paths. It does **not** say the defect probability is 3%, that the method needs exactly three tests, or that all cases are protected by only three data inputs.

In structural testing, traversing a feasible set of independent paths is a basic test-design technique. You still need to check boundary values, data errors, contracts, and external interactions. A basis set may include **infeasible** paths because conditions constrain each other; the metric does not automatically guarantee inputs exist to trigger every path.

## 3. Java Constructs That Commonly Increase the Metric

A simple manual count may tally decisions where control flow diverges. However, **CFG definitions and counting rules can vary across analysis tools**. Therefore, when comparing reports from tools, you must know the version and rules in use.

| Construct | Typical effect | Points to note |
| --- | --- | --- |
| `if / else if` | Each branch condition usually adds one | `else` by itself does not add a new decision. |
| `for / while / do-while` | Loop condition usually adds one | Actual runtime iteration count does not raise the metric accordingly. |
| `switch` or `switch expression` | Choice branches increase complexity | Multi-way branches depend on outgoing paths; tools may count `case`/`default` differently. |
| Ternary operator `condition ? a : b` | Creates a two-way choice | Writing concisely on one line does not eliminate the decision. |
| Short-circuit `&&` and `||` | Can create additional control branches | Tools may add complexity per logical operator; you cannot count `if` statements alone. |
| `catch` or exception paths | Handling can create another path | Exception-path modeling and tool counting are not fully uniform. |
| Early `return`, `break`, `continue` | Changes edges and exits in the CFG | Do not blindly add 1 for every keyword; check the graph or tool rules. |
| Calling another method | Does not automatically expand the caller's CFG with the callee's internals | Complexity may reside in the called method or span multiple components. |

For example, the following code has one loop, three nested conditions inside the loop, and one input-validation condition:

```java
import java.util.List;

static int sumPositiveEven(List<Integer> numbers) {
    if (numbers == null) {
        throw new IllegalArgumentException("numbers is required");
    }

    int sum = 0;
    for (Integer value : numbers) {
        if (value != null) {
            if (value > 0) {
                if (value % 2 == 0) {
                    sum += value;
                }
            }
        }
    }
    return sum;
}
```

If each `if` and the `for` condition are modeled as binary decisions, there are **5 decision points**: `numbers == null`, the `for` loop, `value != null`, `value > 0`, and `value % 2 == 0`. That gives `V(G) = 5 + 1 = 6`. This calculation applies to the CFG model stated above; when comparing real tools, check each tool's counting rules.

Note that a list of 10,000 elements does not turn `V(G)` into 10,000. Element count affects **runtime steps and time cost**, whereas cyclomatic score reflects branch structure.

### Compound Conditions and Short-Circuiting

Consider two Java expressions:

```java
boolean eligible = active && balance > 0;
boolean flagged = expired || blocked;
```

With `&&`, Java does not evaluate the right-hand side when the left-hand side is `false`; with `||`, Java skips the right-hand side when the left-hand side is `true`. Thus, if a CFG models short-circuit decisions, it contains extra branches even when the entire expression fits on one line.

Especially with conditions containing multiple logical operators, **do not eyeball an exact number and compare it against a dashboard**; inspect the analyzer's methodology. Two tools may both report a “cyclomatic complexity” metric while counting Java expression forms differently.

## 4. What Cyclomatic Complexity Reflects

The metric is most useful when asking questions about the **control structure of a unit of code**:

1. **At how many points can control flow diverge?** Many conditions often make it harder to reason about execution.
2. **Where is the structural testing surface notable?** A method with many paths may need extra attention during regression testing or change review.
3. **Which methods should be prioritized for reading and inspection?** Combined with change frequency, historical defects, and business impact, the metric helps locate risky areas.
4. **Is a change adding or removing decisions?** Comparing consistent measurements from the same tool before and after an edit shows whether control flow grew more complex.

Within those bounds, the metric has a practical relationship with **understandability, testability, and maintainability**, yet it is a **structural signal**, not a direct verdict on quality.

Two methods both having `V(G)=6` can be very different. One expresses six clear business cases with short, easy-to-verify branches; the other nests multiple conditions, mutates global state, and calls multiple services. Equal scores do not imply equal maintenance effort or defect risk.

## 5. What the Metric Does Not Measure

It is misleading to treat `V(G)` as a universal measure for every dimension of complexity:

| Other dimension | Example | Why is `V(G)` insufficient? |
| --- | --- | --- |
| **Time complexity** | A search loop or an algorithm scaling at `n²` | The metric does not reflect how step count grows with input size. |
| **Memory and resources** | Allocating a huge list in a low-branch function | Does not reflect memory allocation or I/O volume. |
| **Cognitive difficulty** | Deeply nested conditions and hard-to-follow control jumps | Same branch count can impose different burdens depending on nesting and layout. |
| **Coupling and dependencies** | A single-branch function calling many external systems | A function's CFG does not represent the full dependency graph and contracts. |
| **Data / state complexity** | Calculations across dozens of mutually constrained fields | Many invariants and latent states can exist even with few `if` statements. |
| **Concurrency and distribution** | Two requests updating shared data and causing a race condition | Interleavings across tasks are not counted in single-function CFGs. |
| **Correctness and security** | An unparameterized SQL query on a single execution path | Few branches do not prove correct results or a secure system. |
| **Business volatility** | A simple configuration function frequently edited for new requests | The metric knows nothing about change rate, failure impact, or real testing cost. |

In particular, never confuse **cyclomatic complexity** with **algorithmic complexity** (Big-O notation). Both share the word “complexity,” yet they ask different questions:

- `V(G)`: “How many basis paths exist in control flow?”
- `O(n)`, `O(n log n)`, `O(n²)`: “How does execution cost grow as input scale increases?”

A simple algorithm with nested loops can have a small `V(G)` yet `O(n²)` cost, whereas a function evaluating 20 independent business rules has a high `V(G)` yet near-constant runtime for a fixed-size input.

**Cognitive complexity** also answers a different question, typically reflecting the cost of understanding control structures, nesting levels, and breaks in linear reading flow. Cyclomatic complexity focuses on basis-path structure; hence the two metrics can diverge on the very same code.

## 6. Using the Metric to Support Test Design

When a method has many branches, the first step is to **list its decisions and output behaviors**. Cyclomatic complexity reminds us that multiple flows need attention, while test cases should come from business contracts and potential failure modes.

Consider a shipping decision function:

```java
static String shippingDecision(
        int stock, int requested, boolean accountActive) {
    if (!accountActive) {
        return "BLOCKED";
    }
    if (requested <= 0) {
        return "INVALID_QUANTITY";
    }
    if (stock < requested) {
        return "OUT_OF_STOCK";
    }
    return "ACCEPTED";
}
```

In a simple CFG model, there are **3 `if` conditions**, so `V(G) = 4`. The four basis paths are: inactive account; invalid requested quantity; valid quantity with insufficient stock; and accepted request.

However, a business-focused test suite should also include boundary values:

| `stock` | `requested` | `accountActive` | Expected result | Purpose |
| ---: | ---: | --- | --- | --- |
| 5 | 1 | `false` | `BLOCKED` | Inactive account branch. |
| 5 | 0 | `true` | `INVALID_QUANTITY` | Zero boundary (invalid). |
| 5 | -1 | `true` | `INVALID_QUANTITY` | Negative input. |
| 0 | 1 | `true` | `OUT_OF_STOCK` | Empty stock. |
| 2 | 3 | `true` | `OUT_OF_STOCK` | Short by one unit. |
| 2 | 2 | `true` | `ACCEPTED` | Exact remaining stock. |
| 2 | 1 | `true` | `ACCEPTED` | Surplus stock. |

There are **7 illustrative cases** even though the metric is **4**. There is no contradiction: multiple cases follow the same control path while verifying different business conditions. Conversely, running four cases does not automatically prove correctness. For example, what happens when `stock < 0` is not yet defined; if the system forbids negative inventory, separate validation and tests must be added.

### Path Coverage Is Not Condition Coverage

Three concepts are often lumped together:

- **Statement coverage:** the percentage of statements executed.
- **Branch coverage:** the extent to which branch outcomes (e.g., `true` and `false`) were executed.
- **Path coverage:** the extent to which specific branch sequences were traversed; execution path counts can grow rapidly with combined conditions and loops.

Cyclomatic complexity relates to the **number of linearly independent basis paths in a CFG**, yet it is **not** statement coverage percentage, branch coverage, full path coverage, or an indicator of test adequacy.

For a compound condition like `(age >= 18 && verified) || admin`, a test suite that merely makes the overall condition `true` and `false` does not prove each constituent clause was adequately tested. In high-risk domains, decision-table testing or independent condition criteria like **MC/DC** may be considered when needed, based on project requirements; do not infer MC/DC from `V(G)`.

For loops, valuable cases typically include **0 iterations**, **1 iteration**, **many iterations**, and relevant bounds. A `for` loop typically adds only one decision to a simple count, yet testing one iteration cannot substitute for all load and data scenarios.

## 7. Same Complexity, Different Readability

Consider a content publishing rule: publish only when there are at least two reviews and it has been approved.

**Nested branch version:**

```java
static boolean mayPublish(int reviewCount, boolean approved) {
    if (reviewCount >= 2) {
        if (approved) {
            return true;
        }
    }
    return false;
}
```

**Guard clause version:**

```java
static boolean mayPublish(int reviewCount, boolean approved) {
    if (reviewCount < 2) {
        return false;
    }
    if (!approved) {
        return false;
    }
    return true;
}
```

Both have **2 `if` statements**, so under simple binary-branch counting both have `V(G) = 3`. Even though the number is unchanged, the second version lets readers spot rejection reasons immediately without tracking nested levels. This shows that **improving understandability does not necessarily lower cyclomatic complexity**.

It can also be written as:

```java
static boolean mayPublish(int reviewCount, boolean approved) {
    return reviewCount >= 2 && approved;
}
```

The expression is shorter, yet it still involves a choice due to short-circuit `&&`. Some analyzers count this operator as a decision, whereas counts based solely on `if` statements produce a different number. The business rule “at least two reviews **and** approved” does not vanish just because it is written as one expression.

In simple cases, a combined `return` line can be clearest. When each condition needs a distinct error message, rejection reason logging, or separate behavior, guard clauses can be clearer. **The selection criterion is how clearly behavior is expressed and verified, not the lowest metric score.**

### Extracting Methods: Local Score Drops, Overall Difficulty May Not

Suppose a method with many `if` statements is split into four helpers. Complexity computed **per method** can drop substantially, because each helper holds only part of the control flow. Yet all the business rules still exist, and readers may now have to jump across four extra places.

Split when there is a real responsibility boundary:

- A group of conditions forms a **well-named business rule**, such as `isEligibleForRefund`.
- The new unit has a well-defined contract, inputs, outputs, and side effects.
- The rule can be tested in isolation without setting up excessive dependencies.
- Future changes may happen independently, or extracting makes the main flow easier to read.

Do not split solely to bring each method below a numeric threshold, scattering flow and making it harder to trace. **Complexity may simply be relocated rather than eliminated.**

## 8. Reading and Comparing Reports from Analysis Tools

Cyclomatic complexity is commonly computed automatically by static analyzers or code-quality suites. To interpret it accurately, check:

1. **Measurement unit:** a method, class, file, or project aggregate? A file's total score can rise simply from adding new features even if existing methods are no more complex.
2. **Language and analyzer version:** how does the tool support and count `switch` expressions, lambdas, pattern matching, and newer Java syntax?
3. **Counting rules:** are `&&`/`||` operators, `case`, `catch`, ternaries, and loop conditions counted?
4. **Weighting and alert thresholds:** does the threshold apply to new changes or all legacy code, and are valid business exceptions allowed?
5. **Comparison scope:** do measurements use the same tool, version, configuration, and source set?

For example, a dashboard reports a method's complexity rose from 7 to 9. The useful questions are **which rule the two new decision points represent**, whether they are necessary, and whether tests reflect those two branches. Do not conclude a commit is low quality simply because the number increased: adding explicit error handling increases control flow while improving reliability.

### Warning Thresholds Are Not Laws

A team might choose a warning threshold, such as `V(G) > 10` per method, to prioritize inspection. This is an **example of an internal convention**, not a quality law valid for every project and counting method.

Factors to weigh when setting thresholds:

| Factor | Practical question |
| --- | --- |
| Business risk | Does the method touch money, authorization, or critical data? |
| Change frequency | Are rules in this code updated often? |
| Structural clarity | Are branches transparent with good domain names? |
| Test evidence | Are key outcomes, edge cases, and failures tested? |
| Incident history | Have past edits caused regressions or hard-to-diagnose issues? |
| Refactoring cost | Will structural changes actually reduce understanding and edit effort, or just add abstraction layers? |

A metric should start an evidence-based discussion. Improvement decisions must rest on what developers have to understand, the risk of change, and measurable benefits.

## 9. Workflow for Applying It in Code Review and Improvement

A sound six-step workflow:

**Step 1 — Pick the scope.** Focus on methods currently being modified, error-prone paths, or areas with real change pressure. Do not refactor every high-scoring method indiscriminately.

**Step 2 — Understand the behavior.** Record valid inputs, outputs, side effects, and invariants. Read branches to see which business scenarios they represent.

**Step 3 — Inspect metrics and CFG.** When a tool flags a high value, map it to actual decision points. Look for repeated conditions, unreachable branches, deep nesting, or combinations making results unpredictable.

**Step 4 — Build protective evidence.** Add tests at boundaries and risky conditions. If refactoring, verify current behavior first; if changing requirements, document old and new behaviors.

**Step 5 — Apply targeted improvements.** Use guard clauses, lookup tables, `switch` on enums, extracting named rule methods, or shifting responsibility boundaries. Evaluate understandability, correctness, and dependency cost together.

**Step 6 — Verify after changes.** Re-run relevant tests, check reports under the same counting rules, verify impact on callers, and assess whether the edit truly made the code easier to understand and maintain.

Useful review questions include: “Which scenario does the new branch handle? Are any branches unreachable or duplicated? Are boundary cases verified? If logic was extracted, where will a reader look for the rule?”

### Avoid Optimizing Metrics While Worsening Code

Never treat lowering `V(G)` as an end in itself. The following practices can produce nice numbers without improving the system:

- Moving conditions into generic helpers like `check1`, `check2` just to lower the **per-method** score.
- Hiding logic in complex configuration, unreadable expressions, or scattered callbacks without clear contracts.
- Removing necessary error checks to stay under a warning threshold.
- Combining branches into overly terse expressions that can no longer distinguish failure causes.
- Forcing different cases into a shared abstraction despite distinct business meanings.

If lowering a metric degrades error observability, testability, or traceability, reconsider the decision. **Good design reduces the real difficulty of understanding and changing the system.**

## 10. Practice Exercises

### Exercise 1 — Compute the Metric from Java

Consider the code:

```java
static String category(int score, boolean verified) {
    if (score < 0) {
        return "INVALID";
    }
    if (score >= 90) {
        return verified ? "EXCELLENT" : "PENDING";
    }
    if (score >= 60) {
        return "PASS";
    }
    return "RETRY";
}
```

Draw a simplified CFG and compute `V(G)` assuming each `if` and ternary operator creates one binary decision. Answer for this model: **4 decision points, `V(G)=5`**. List at least five basis paths, then add boundary values such as `score=-1, 0, 59, 60, 89, 90` to test the contract.

### Exercise 2 — Identify Limitations

Consider two methods: one has nested loops over an array of size `n`, and the other has 12 branches handling status codes. Which method has a higher `V(G)`? Which has faster-growing runtime? Is there enough information to conclude?

Hint: **not enough information** without knowing exact branch structure and algorithm details. Runtime growth and cyclomatic complexity are two separate axes.

### Exercise 3 — Reasoned Refactoring

Rewrite the two versions of `mayPublish` from Section 7 in different styles. Preserve behavior for `reviewCount=-1, 0, 1, 2` and both values of `approved`. Explain why the metric can remain unchanged while readability improves.

### Exercise 4 — Test Design

For `shippingDecision` in Section 6, list what a test suite with only four basis-path cases could miss. Propose a contract for negative stock, identify invalid-input test cases, and decide whether new handling behavior needs to be added.

### Exercise 5 — Evaluating an Alert

A tool reports method `calculateInvoice` has `V(G)=14`, is edited frequently, yet has no recently recorded bugs. Propose what information to gather before deciding to refactor: branch meanings, existing tests, coupling level, past changes, reading effort, incompatible cases, and whether it can split along business boundaries. Explain why **the number 14 alone** is inconclusive.

**Self-assessment criteria:** You can compute and explain `V(G)` from a consistent CFG; state counting rules and differences between tools; distinguish basis paths from coverage and business test cases; and make testing/refactoring decisions grounded in actual risk.

## Key Takeaways

**Cyclomatic complexity** reflects the branching structure of control flow, commonly expressed as `V(G) = E - N + 2` for a connected CFG. It is useful for spotting where attention is needed when reading code, designing structural tests, and reviewing changes. It does **not** directly measure correctness, cognitive difficulty, coupling, resource usage, algorithmic complexity, or business risk. Use the metric alongside behavioral contracts, test evidence, and maintenance context; a good improvement makes code safer to understand and change, even when the metric itself does not drop.
