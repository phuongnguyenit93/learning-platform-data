# Simulating Null Analysis with a Simple Abstract Domain

In this practice lesson, we will manually simulate a small analyzer to answer the question: **at a given point in a Java program, is a reference variable definitely null, definitely non-null, or possibly either?** From that answer, we decide whether to warn when the program calls a method or accesses a field on the variable.

This lesson belongs to the **Comprehensive Practice** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The content integrates control flow, dataflow, abstract domains, state joins, branch refinement, and fixed points. We will use a small nullness domain to analyze Java code, record states at each node, predict warnings, and examine cases that can cause false positives or false negatives.

**Practice Scope:** the analyzer tracks only the nullness of initialized local variables. It does not fully model the heap, reflection, concurrency, method contracts, or complex aliasing. These limitations are stated explicitly so the simulation results are not mistaken for a complete SAST engine.

## 1. Objectives and Practice Deliverables

After this lesson, you will be able to:

1. Define a nullness abstract domain consisting of `NULL`, `NONNULL`, `MAYBE_NULL`, and `BOTTOM`.
2. Describe the join operation when two control branches reconverge.
3. Compute abstract states after assignments, method calls, and null checks.
4. Draw a CFG for a small Java method.
5. Track states across nodes and identify risky dereference sites.
6. Understand why loops require iterating the analysis to a fixed point.
7. Write positive and negative test cases for a checker.
8. Distinguish results of a simple model from limitations caused by heap, aliasing, method contracts, and side effects.

The final deliverable is a **simulation table** for a branching method, **warning conclusions** at each dereference, and a short test suite confirming the rule.

## 2. Java Problem to Analyze

Consider the method:

~~~java
static int lengthOrZero(boolean missing) {
    String name;

    if (missing) {
        name = null;
    } else {
        name = "ready";
    }

    return name.length();
}
~~~

The compiler accepts this code because `name` is assigned on both branches. However, when `missing == true`, `name` is null and calling `length()` causes a `NullPointerException`.

A checker that looks only at `name.length()` without considering control flow may lack enough information. A data-flow checker needs to know **which abstract values can reach that location**.

We will not execute the program for every value of `missing`. Instead, we represent multiple runtime states with a single abstract state.

## 3. The Nullness Abstract Domain

Use four values:

| Symbol | Name | Meaning |
| --- | --- | --- |
| `BOTTOM` (⊥) | No reachable state | Execution cannot reach this point |
| `NULL` | Definitely null | Every concrete state represented has the value null |
| `NONNULL` | Definitely non-null | Every concrete state represented has a non-null reference |
| `MAYBE_NULL` (⊤) | Possibly null or non-null | The analyzer cannot rule out either possibility |

We can visualize the lattice:

~~~mermaid
flowchart BT
    B["BOTTOM (⊥)"] --> N["NULL"]
    B --> NN["NONNULL"]
    N --> M["MAYBE_NULL (⊤)"]
    NN --> M
~~~

`NULL` and `NONNULL` are incomparable states in the lattice. `MAYBE_NULL` is the general top element covering both.

The abstraction order means moving up the lattice **loses precision** because the state represents more concrete possibilities:

- `NULL` represents only the null case.
- `NONNULL` represents only the non-null case.
- `MAYBE_NULL` represents the union of both cases.
- `BOTTOM` represents no execution reaching the point under consideration.

### Why Do We Need `BOTTOM`?

Suppose the analyzer evaluates the branch `if (name == null)` while the current state is already `NONNULL`. The true branch cannot occur. The state of the true branch is `BOTTOM`, and this branch must not be used to emit a warning or alter the state at a merge point.

## 4. The Join Operation When Merging Two Paths

When two CFG branches merge, the analyzer must merge their abstract states.

| join(a, b) | BOTTOM | NULL | NONNULL | MAYBE_NULL |
| --- | --- | --- | --- | --- |
| BOTTOM | BOTTOM | NULL | NONNULL | MAYBE_NULL |
| NULL | NULL | NULL | MAYBE_NULL | MAYBE_NULL |
| NONNULL | NONNULL | MAYBE_NULL | NONNULL | MAYBE_NULL |
| MAYBE_NULL | MAYBE_NULL | MAYBE_NULL | MAYBE_NULL | MAYBE_NULL |

Key examples:

~~~text
join(NULL, NONNULL) = MAYBE_NULL
join(NONNULL, NONNULL) = NONNULL
join(NULL, NULL) = NULL
join(BOTTOM, NONNULL) = NONNULL
~~~

`join(NULL, NONNULL)` does not mean a variable is "sometimes null in the same execution". It means **the set of executions reaching the merge point includes both possibilities**.

### Joining a State with Multiple Variables

Suppose a state maps variable names to abstract values:

~~~text
S = {
  name: NONNULL,
  alias: MAYBE_NULL
}
~~~

When merging two reachable states, join variable by variable:

~~~text
joinState(S1, S2)[x] = join(S1[x], S2[x])
~~~

In this lesson, variables are declared and definitely assigned according to Java rules. A full analyzer must also model uninitialized states, fields, heap, and scopes; we do not add those dimensions to the core exercise.

## 5. Basic Transfer Functions

A transfer function describes how a statement transforms the abstract state.

| Statement / expression | Abstract value after processing |
| --- | --- |
| `x = null;` | `x := NULL` |
| `x = "hello";` | `x := NONNULL` |
| `x = new Object();` | `x := NONNULL` |
| `x = y;` | `x := state(y)` |
| `x = readValue();` | `x := MAYBE_NULL` if no contract |
| Dereference `x.length()` | Detected according to `x`'s state |

To make the exercise deterministic, we use the conventions:
- String literals and `new` return `NONNULL`.
- `null` is `NULL`.
- A method call without a nullness contract is treated as `MAYBE_NULL`.
- Assignment `x = y` copies the abstract value at the moment of assignment.
- Dereferencing `NULL` produces a definite warning.
- Dereferencing `MAYBE_NULL` produces a possible warning.
- Dereferencing `NONNULL` produces no nullness warning.
- `BOTTOM` means no execution to check.

This is a **practice model**, not a mandatory rule for all analyzers. Real tools may use annotations, inferred summaries, external models, or interprocedural analysis to know a method call is non-null.

## 6. Refinement on Null-Check Conditions

The condition `x == null` splits one state into two states along the true/false edges.

If the input is `MAYBE_NULL`:

~~~text
condition: x == null

true edge:  x := NULL
false edge: x := NONNULL
~~~

If the input is already `NULL`:

~~~text
true edge:  NULL
false edge: BOTTOM
~~~

If the input is already `NONNULL`:

~~~text
true edge:  BOTTOM
false edge: NONNULL
~~~

For the condition `x != null`, the two edges are reversed.

**Refinement** lets the analyzer learn information from the branch taken. Without refinement, a checker could warn even inside the body of `if (x != null)` although the dereference there is safe.

## 7. Dereference Detection Rules

At the expression:

~~~java
value.length();
~~~

the checker reads the abstract value of `value`:

| State | Model conclusion |
| --- | --- |
| `NULL` | Definite null dereference |
| `MAYBE_NULL` | Possible null dereference |
| `NONNULL` | No nullness warning |
| `BOTTOM` | Unreachable; skipped |

We must distinguish:
- **Definite warning:** every modeled execution at that point has a null receiver.
- **Possible warning:** at least one modeled execution has a null receiver.
- **No warning:** the model proves the receiver is non-null on executions reaching that point.

"No warning" is only a conclusion within **the checker's scope and assumptions**. It does not prove every kind of runtime failure is impossible.

## 8. Simulating the Two-Branch Problem

Returning to:

~~~java
static int lengthOrZero(boolean missing) {
    String name;

    if (missing) {
        name = null;
    } else {
        name = "ready";
    }

    return name.length();
}
~~~

Construct a conceptual CFG:

~~~mermaid
flowchart TD
    A["Entry"] --> B{"missing?"}
    B -->|true| C["name = null"]
    B -->|false| D["name = 'ready'"]
    C --> E["Merge"]
    D --> E
    E --> F["name.length()"]
    F --> G["Exit"]
~~~

Analyze edge by edge:

| Point | State of `name` |
| --- | --- |
| Entry | Unused; no value yet |
| `missing == true` branch after assignment | `NULL` |
| `missing == false` branch after assignment | `NONNULL` |
| Merge | `join(NULL, NONNULL) = MAYBE_NULL` |
| Before `name.length()` | `MAYBE_NULL` |
| Conclusion | Possible null dereference |

**Expected warning:** `name.length()` may throw `NullPointerException`.

The key point is that the bug does not sit in any single assignment statement. It appears at **the use site after the merge**, where two data flows converge.

## 9. Fixing the Code and Re-simulating

One way to fix this is to handle the null branch before dereferencing:

~~~java
static int lengthOrZero(boolean missing) {
    String name;

    if (missing) {
        name = null;
    } else {
        name = "ready";
    }

    if (name == null) {
        return 0;
    }

    return name.length();
}
~~~

After the first merge, `name` is still `MAYBE_NULL`. However, the condition `name == null` produces two edges:

| Edge | State |
| --- | --- |
| True | `name = NULL`, then `return 0` and exits the method |
| False | `name = NONNULL`, proceeds to `name.length()` |

At the dereference, only the false edge remains reachable and `name` has been refined to `NONNULL`.

**Conclusion:** No nullness warning at `name.length()` under this model.

Another option is fail-fast:

~~~java
static int lengthRequired(String name) {
    if (name == null) {
        throw new IllegalArgumentException("name is required");
    }
    return name.length();
}
~~~

The true edge terminates via exception; the false edge is refined to `NONNULL`.

## 10. Practice 1 — Compute States Yourself Before Viewing the Answer

Analyze the following method:

~~~java
static int readLength(String input) {
    String value = input;
    if (value != null) {
        return value.length();
    }
    return -1;
}
~~~

Assume parameter `input` has no annotation/contract and may be null.

**Tasks:**

1. Record the abstract value of `input` at entry.
2. Record the abstract value of `value` after assignment.
3. Split the state at condition `value != null`.
4. Determine states on the true and false edges.
5. Draw a conclusion at `value.length()`.

Fill in yourself:

| Point | State of `input` | State of `value` |
| --- | --- | --- |
| Entry | ... | Unassigned |
| After `value = input` | ... | ... |
| True edge | ... | ... |
| False edge | ... | ... |
| Dereference | ... | ... |

### Answer

- Entry: `input = MAYBE_NULL`.
- After assignment: `value = MAYBE_NULL`.
- True edge of `value != null`: `value = NONNULL`.
- False edge: `value = NULL`.
- `value.length()` lies only on the true edge, so the receiver is `NONNULL`.

**No possible null dereference** at this location. The false branch returns `-1` without dereferencing.

## 11. Practice 2 — Warning After a Non-Terminating Branch

~~~java
static int readLength(String input) {
    if (input == null) {
        System.out.println("missing");
    }
    return input.length();
}
~~~

**Task:** Can we use refinement from `input == null` to conclude the final line is non-null?

### Answer

No. Both the true and false branches continue to `return input.length()`.

- True edge: `input = NULL`.
- False edge: `input = NONNULL`.
- The two edges merge before the dereference.
- Join: `MAYBE_NULL`.

Therefore, `input.length()` has a possible null dereference. Checking null without returning, throwing, or transferring control out of the null branch **does not make the receiver non-null in subsequent code**.

## 12. Practice 3 — Assignments on Both Branches

~~~java
static int length(boolean useFallback) {
    String value;

    if (useFallback) {
        value = "fallback";
    } else {
        value = null;
    }

    return value.length();
}
~~~

**Task:** Draw the CFG, compute the join, and identify the warning type.

### Answer

- True branch: `value = NONNULL`.
- False branch: `value = NULL`.
- Merge: `join(NONNULL, NULL) = MAYBE_NULL`.
- Dereference: possible null dereference.

Swapping the order of the two branches does not change the join result. Join does not depend on which branch is written first.

## 13. Practice 4 — Value Overwritten Inside a Branch

~~~java
static int length(String input, boolean reset) {
    String value = input;

    if (reset) {
        value = null;
    }

    return value.length();
}
~~~

**Task:** Compute the state after `value = input`, after the `reset` branch, and at the dereference.

### Answer

- `input` has no contract: `MAYBE_NULL`.
- After `value = input`: `value = MAYBE_NULL`.
- `reset == true` branch: assignment sets `value = NULL`.
- `reset == false` branch: `value` keeps `MAYBE_NULL`.
- Merge: `join(NULL, MAYBE_NULL) = MAYBE_NULL`.
- Dereference: possible null dereference.

Even without the reset branch, the initial `input` can still be null. If `input` had a `NONNULL` contract, the outcome would still be: reset branch yields `NULL`, remaining branch yields `NONNULL`, merge yields `MAYBE_NULL`.

## 14. Practice 5 — Copying a Reference Then Reassigning Another Variable

~~~java
static int length(String input) {
    String first = input;
    String second = first;

    first = null;

    return second.length();
}
~~~

**Task:** When `first` is assigned null, does `second` automatically become null under this model?

### Answer

No. `second = first` copies the abstract value at the time of assignment. Reassigning the local variable `first` does not alter the value already stored in local variable `second`.

Because `input` was initially `MAYBE_NULL`, `second` remains `MAYBE_NULL`, so `second.length()` has a possible null dereference.

This is not a general alias analysis. With mutable objects and fields/arrays, mutating the heap through one alias can affect the value read through another alias. The practice model only tracks nullness of **local variables and simple reference assignments**.

## 15. Practice 6 — Method Call Without a Contract

~~~java
static String loadName() {
    return null;
}

static int length() {
    String name = loadName();
    return name.length();
}
~~~

Under the lesson's convention, a method call without a contract is assigned `MAYBE_NULL`, even though the current body returns null.

**Task:** Why does this model emit a possible rather than a definite null dereference warning?

### Answer

The checker analyzes the caller without inlining or inferring a summary from the body of `loadName`. It only knows the method call has no contract, so the result may be null or non-null.

If an analyzer has interprocedural summaries and can analyze the method body, it can conclude the return is `NULL` and escalate the warning to definite. If there is a valid `@NonNull` annotation, the state can be `NONNULL`; if the contract is violated, the analyzer can report where the producer returns null.

**Takeaway:** Precision depends on method summaries and contracts, not just the statement at the call site.

## 16. Practice 7 — Loops and Fixed Points

~~~java
static int length(boolean repeat, boolean reset) {
    String value = "ready";

    while (repeat) {
        if (reset) {
            value = null;
        }
        repeat = false;
    }

    return value.length();
}
~~~

We need to consider:
- The loop might not execute.
- If the loop executes, `reset` may be true or false.
- After the loop, `value` may remain `"ready"` or become null.

### Conceptual Analysis

**First entry to the loop header:**

`value = NONNULL`.

**Analyzing the body:**
- If `reset` is true: `value = NULL`.
- If `reset` is false: `value = NONNULL`.

Merge at the end of the body: `MAYBE_NULL`.

**Back edge to the loop header:**
- The header receives state from entry (`NONNULL`) and the back edge (`MAYBE_NULL`).
- Join: `MAYBE_NULL`.

**Exit edge:**
- The loop may not run, or may finish after the body.
- The state at exit is the join of the exit paths and can be `MAYBE_NULL`.

Therefore, `value.length()` has a possible null dereference.

### Why Is a Fixed Point Needed?

A loop has a back edge. The state at the loop header depends on the state from the body, while the body depends on the state at the header. The analyzer iterates transfer and join until the state stops changing.

~~~text
header_in_0 = NONNULL
body_out_0 = MAYBE_NULL
header_in_1 = join(NONNULL, MAYBE_NULL)
            = MAYBE_NULL
body_out_1 = MAYBE_NULL
header_in_2 = join(NONNULL, MAYBE_NULL)
            = MAYBE_NULL
~~~

When the next update produces no state change, we reach a fixed point. With a finite domain and monotone transfer/join, a worklist analysis of this kind will converge.

## 17. Worklist Algorithm at a Conceptual Level

A data-flow analyzer typically maintains:
- CFG nodes.
- Abstract state entering each node.
- Transfer function for each node.
- Refinement on conditional edges.
- A worklist containing nodes to re-analyze.

Pseudocode:

~~~text
in[entry] = initialState
worklist = {entry}

while worklist is not empty:
    node = removeOne(worklist)
    out = transfer(node, in[node])

    for each edge from node:
        edgeState = refine(out, edge.condition)
        successor = edge.target
        merged = join(in[successor], edgeState)

        if merged != in[successor]:
            in[successor] = merged
            add successor to worklist
~~~

This is a simulation algorithm. A real analyzer must handle exception edges, `return`, `break`/`continue`, `switch`, `finally`, lambdas, method calls, and many other node types.

### Key Conditions

- Entry state must be initialized.
- A node is processed only when it has a reachable state.
- Join must be the least upper bound in the lattice.
- Transfer functions must preserve the abstract relation.
- Refinement must match the semantics of the condition.
- Loops continue until no state changes.
- A widening/limit strategy is needed if the domain or call graph is infinite.

## 18. Simulating in Java: Representing the Nullness Domain

The code below implements only the lattice and join operation, not a complete Java analyzer:

~~~java
enum Nullness {
    BOTTOM,
    NULL,
    NONNULL,
    MAYBE_NULL;

    static Nullness join(Nullness left, Nullness right) {
        if (left == BOTTOM) {
            return right;
        }
        if (right == BOTTOM) {
            return left;
        }
        if (left == right) {
            return left;
        }
        return MAYBE_NULL;
    }
}
~~~

Testing the cases:

~~~java
System.out.println(Nullness.join(
    Nullness.NULL, Nullness.NONNULL));
// MAYBE_NULL

System.out.println(Nullness.join(
    Nullness.NONNULL, Nullness.NONNULL));
// NONNULL

System.out.println(Nullness.join(
    Nullness.BOTTOM, Nullness.NULL));
// NULL
~~~

`BOTTOM` here is the abstract value of an unreachable path. When writing a state engine, unreachability is usually represented at the whole-state level to avoid confusing a variable without a value with an uninitialized Java variable.

## 19. Simulating Refinement

A conceptual function can refine the state on the edges of the condition `x == null`:

~~~java
enum Branch {
    TRUE,
    FALSE
}

static Nullness refineEqualsNull(
        Nullness current, Branch branch) {
    if (current == Nullness.BOTTOM) {
        return Nullness.BOTTOM;
    }

    if (branch == Branch.TRUE) {
        if (current == Nullness.NULL) {
            return Nullness.NULL;
        }
        if (current == Nullness.NONNULL) {
            return Nullness.BOTTOM;
        }
        return Nullness.NULL;
    }

    if (current == Nullness.NONNULL) {
        return Nullness.NONNULL;
    }
    if (current == Nullness.NULL) {
        return Nullness.BOTTOM;
    }
    return Nullness.NONNULL;
}
~~~

Examples:

~~~java
refineEqualsNull(MAYBE_NULL, TRUE)  == NULL
refineEqualsNull(MAYBE_NULL, FALSE) == NONNULL
refineEqualsNull(NONNULL, TRUE)     == BOTTOM
~~~

This function handles only direct conditions on a single local variable. It does not yet handle:
- `obj.getName() == null`.
- `x == y`.
- Nested boolean expressions.
- Pattern matching.
- Side effects in conditions.
- Method contracts or aliasing.

## 20. Test Table for a Nullness Checker

A rule needs both positive and negative cases.

| Fixture | Input state | Expected result |
| --- | --- | --- |
| Dereference variable assigned null | `NULL` | Definite warning |
| Dereference parameter without contract | `MAYBE_NULL` | Possible warning |
| Dereference inside true branch of `if (x != null)` | `NONNULL` | No warning |
| Dereference after `if (x == null) return` | `NONNULL` | No warning |
| Merge `NULL` and `NONNULL` | `MAYBE_NULL` | Possible warning |
| Merge two `NONNULL` branches | `NONNULL` | No warning |
| Dereference on `BOTTOM` edge | `BOTTOM` | Unreachable |
| Method call without model | `MAYBE_NULL` | Possible warning |
| Method call with non-null contract | `NONNULL` | No warning if contract is reliable |
| Loop that can assign null | `MAYBE_NULL` after fixed point | Possible warning |

Do not assert only the total warning count. Check the rule ID, dereference location, and warning type.

## 21. Designing Positive/Negative Tests in Code

### Positive: Definitely Null Dereference

~~~java
final class DefiniteNullCase {
    int run() {
        String value = null;
        return value.length();
    }
}
~~~

Expected: definite null dereference at `value.length()`.

### Positive: Possibly Null Dereference

~~~java
final class PossibleNullCase {
    int run(String value) {
        return value.length();
    }
}
~~~

Expected: possible null dereference if the parameter has no non-null contract.

### Negative: Early-Return Guard

~~~java
final class GuardedCase {
    int run(String value) {
        if (value == null) {
            return 0;
        }
        return value.length();
    }
}
~~~

Expected: no nullness warning at `value.length()`.

### Negative: Guard Enclosing Dereference

~~~java
final class GuardedBlockCase {
    int run(String value) {
        if (value != null) {
            return value.length();
        }
        return -1;
    }
}
~~~

Expected: no nullness warning in the true branch.

## 22. False Positives and Model Limitations

A simple analyzer may emit a warning even when a runtime invariant guarantees non-nullness. For example:

~~~java
final class User {
    private String name;

    User(String name) {
        this.name = java.util.Objects.requireNonNull(name);
    }

    String name() {
        return name;
    }
}
~~~

If the analyzer does not track constructor invariants and fields, it may treat `user.name()` as `MAYBE_NULL`. This can be a false positive due to a **missing model**, not necessarily a bug in the source.

Conversely, an analyzer that checks only local variables can miss bugs through fields/aliases. That is a coverage limitation, not proof that the code is safe.

Sources of reduced precision:
- Fields mutable through other methods.
- Reference aliases and heap mutation.
- Reflection or dependency injection.
- Native methods.
- Concurrency and data races.
- Callbacks/framework lifecycles.
- Missing or wrong method contracts/annotations.
- Unmodeled exception paths.
- Parser recovery or unresolved types.

When reading a warning, examine the evidence and assumptions instead of looking only at the `possible null` label.

## 23. Common Modeling Mistakes When Writing a Checker

| Mistake | Consequence |
| --- | --- |
| No `BOTTOM` | Unreachable branches can generate spurious warnings |
| Joining `NULL` with `NONNULL` to `NONNULL` | Misses null dereference |
| Not refining the `x != null` branch | False positive inside guard |
| Refining both branches to `NONNULL` | False negative |
| Not copying state when forking branches | One branch pollutes the other branch's state |
| Using post-merge state for all branches | Loses path sensitivity |
| Not handling back edges | Loops may be under-analyzed |
| Treating every method call as `NONNULL` | Misses bugs from null-returning APIs |
| Treating every method call as `NULL` | Too many warnings |
| Using a summary from the wrong version | Analysis relies on stale contracts |
| Checking only report count | Fails to catch wrong locations or warning types |

A good practice solution should explain **why** the result is `NULL`, `NONNULL`, or `MAYBE_NULL`, rather than just printing a label.

## 24. Extension Exercise — Simple Equality Abstract Domain

If you want to practice another domain, you can track integers relative to the constant `0`. This is a **simple equality domain**, not general symbolic execution.

Use four values:

| Value | Meaning |
| --- | --- |
| `BOTTOM` | No execution |
| `ZERO` | Variable definitely equals `0` |
| `NONZERO` | Variable definitely differs from `0` |
| `UNKNOWN` | May be `0` or non-zero |

Join:
- `join(ZERO, ZERO) = ZERO`
- `join(NONZERO, NONZERO) = NONZERO`
- `join(ZERO, NONZERO) = UNKNOWN`
- `join(BOTTOM, x) = x`

Transfer:
- `x = 0` → `ZERO`
- `x = 7` → `NONZERO`
- `x = readInt()` → `UNKNOWN` if no contract/range.
- Condition `x == 0`: true edge `ZERO`, false edge `NONZERO` when input is `UNKNOWN`.

Example:

~~~java
static int ratio(int divisor) {
    if (divisor == 0) {
        return 0;
    }
    return 100 / divisor;
}
~~~

If `divisor` starts as `UNKNOWN`, the true edge is `ZERO` and the false edge is `NONZERO`. The division lies on the false edge, so there is no division-by-zero warning under this domain.

If the code is:

~~~java
static int ratio(int divisor) {
    if (divisor == 0) {
        System.out.println("zero");
    }
    return 100 / divisor;
}
~~~

Both branches continue; join is `UNKNOWN`, so there is a possible division-by-zero warning.

### Limitations of the Equality Domain

This domain knows only zero/nonzero for a single variable. It does not know:
- `x == y`.
- `x == 10`.
- Relationships among multiple variables.
- Concrete values of complex expressions.
- Ranges like `1 <= x <= 100`.

Representing those requires richer domains such as constant propagation, intervals, relational domains, or symbolic constraints.

## 25. Comprehensive Exercises to Do Yourself

Do not look at the answers immediately. For each snippet:
1. Determine the abstract state at entry.
2. Compute states after each assignment.
3. Split states at branches.
4. Compute joins at merges.
5. Determine warnings at dereferences or divisions.
6. Note assumptions about method contracts.

### Exercise A — Two Variables and Two Guards

~~~java
static int sumLengths(String left, String right) {
    if (left == null) {
        return 0;
    }

    if (right == null) {
        return left.length();
    }

    return left.length() + right.length();
}
~~~

Questions:
- What state does `left` have at the first dereference?
- What state does `right` have at the second dereference?
- Are there any warnings under the nullness domain?

### Exercise B — Checking Without Exiting the Branch

~~~java
static int size(String value, boolean log) {
    if (value == null && log) {
        System.out.println("missing");
    }
    return value.length();
}
~~~

Questions:
- Is there any path bringing `NULL` to the dereference?
- Why is a two-operand condition insufficient to prove non-null?

### Exercise C — Loop with Reset

~~~java
static int size(boolean reset) {
    String value = "ok";
    while (reset) {
        value = null;
        reset = false;
    }
    return value.length();
}
~~~

Questions:
- Can the loop not execute?
- What state does the back edge carry?
- What is the state at exit?

### Exercise D — Equality with Zero

~~~java
static int inverse(int divisor) {
    if (divisor != 0) {
        return 100 / divisor;
    }
    return 0;
}
~~~

Questions:
- Using the `ZERO/NONZERO/UNKNOWN` domain, what is the state at the division?
- Is there a division-by-zero warning?

## 26. Answers to Comprehensive Exercises

### Exercise A

- `left` starts as `MAYBE_NULL`.
- After `if (left == null) return 0`, the continuing path refines `left = NONNULL`.
- If `right == null`, `left.length()` is still safe.
- On the remaining branch, `right = NONNULL`, and `left` is also non-null.
- No nullness warnings at the dereferences under the model.

### Exercise B

- `value` starts as `MAYBE_NULL`.
- For `value == null && log`, the body branch is entered only when both conditions are true.
- However, if the condition is false, that may be because `value != null` or `log == false`.
- The code does not return/throw in the body, so all paths still reach the dereference.
- There is a `value == null` path reaching `value.length()`, so a possible warning is emitted.

### Exercise C

- If the loop does not run: `value = NONNULL`.
- If the loop runs: the body assigns `value = NULL`, then exits.
- Join at exit: `MAYBE_NULL`.
- Possible null dereference.

### Exercise D

- Entry: `divisor = UNKNOWN`.
- True edge of `divisor != 0` refines to `NONZERO`.
- The division lies only on the true edge, so there is no division-by-zero warning under this domain.
- False edge is `ZERO` and returns `0`.

## 27. How to Evaluate Simulation Results

A good practice result should cover:

| Item | Passing criterion |
| --- | --- |
| Domain | Accurately states meaning and ordering of elements |
| Transfer | Assigns literals, copies, and method calls per conventions |
| Branch refinement | Correctly separates true/false |
| Join | Merges states without losing null possibilities |
| CFG | Has clear merge nodes and edges |
| Dereference | Distinguishes definite/possible/no warning |
| Loop | Has back edges and iterates to fixed point |
| Tests | Has positive and negative fixtures |
| Limitations | Clearly notes unsupported heap, alias, contract, and scope |

If two people have different state tables, compare each transfer and edge before arguing over the final warning. One discrepancy in branch refinement can skew the entire post-merge state.

## 28. Key Takeaways

A small nullness abstract domain is enough to simulate an essential principle of static analysis: **compute abstract information along the CFG, refine by conditions, and join where paths converge**. `NULL` and `NONNULL` when merged produce `MAYBE_NULL`; a guard eliminates the null path only if control flow genuinely prevents that path from reaching the dereference. Loops require iterating transfer/join to a fixed point to compute stable states.

Practice also shows precision depends on assumptions. If a method call has no contract, the analyzer may have to fall back to `MAYBE_NULL`; if fields, aliases, or frameworks are not modeled, warnings may lack accuracy. Therefore, when reading a Java warning, trace **the state entering the use site, which branch led there, which join produced the current state, and which model limitations apply**.
