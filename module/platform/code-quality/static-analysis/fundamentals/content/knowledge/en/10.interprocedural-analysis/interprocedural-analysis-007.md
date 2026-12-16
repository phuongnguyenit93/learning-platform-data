# Recursion and Fixed-Point Computation on Call Cycles

## Learning Objectives

Static analysis of a single Java method is rarely enough to tell whether data can be `null`, whether an exception can propagate to a caller, or whether untrusted input reaches a dangerous API. Values and effects can travel across **multiple methods**. In particular, when a method calls itself or two methods call each other mutually, their analysis results **depend cyclically on one another**: you cannot finish analyzing one method before the other in a single linear pass.

This lesson explains how to handle that situation using **call graphs**, **strongly connected components (SCCs)**, **method summaries**, and **fixed-point iteration**.

After this lesson, you can:

- Distinguish **intraprocedural** from **interprocedural** analysis.
- Recognize direct recursion, indirect recursion, and **cycles** in a call graph.
- Hand-compute the result of a cyclically dependent summary system by iterating from `⊥` until stabilization.
- Explain why SCCs organize the analysis order and why **worklists**, **joins**, and sometimes **widening** are needed.
- Evaluate the impact of **call context**, arguments, virtual dispatch, heap/aliasing, and libraries on results.
- Read Java warnings involving recursive call paths without confusing **analysis convergence** with **execution termination** or absence of runtime failures.

This lesson belongs to the **Interprocedural Analysis** chapter of the Java source and bytecode static analysis module. It focuses on **computing analysis results when methods form call cycles**, with applications to nullness, data flow, security, IDE, build, and CI.

## 1. Why Must We Analyze Across Method Boundaries?

Consider a Java snippet:

```java
final class NameService {
    static String getName(String input) {
        return normalize(input);
    }

    private static String normalize(String input) {
        return input == null ? "guest" : input.trim();
    }
}
```

Inspecting only the body of `getName`, we see its return value comes from calling `normalize`. Determining whether the result can be `null` requires understanding **the return behavior of the called method**.

Intraprocedural analysis might conservatively treat the call as an opaque operation producing `MAYBE_NULL`. Interprocedural analysis can use a contract or analyze `normalize`'s body to see that it returns a non-null string on all normal paths under standard Java semantics.

Similarly, when checking for SQL injection, a controller method may call a service, which calls a repository, which executes SQL. The **source → sink** data path spans multiple calls, so single-method analysis easily misses critical links.

### 1.1. Two Analysis Scopes

| Criterion | Intraprocedural | Interprocedural |
| --- | --- | --- |
| Scope | One method and its CFG | Multiple methods with call/return relationships |
| Arguments | May be treated as unknown values or constrained by preconditions | Can propagate state from callers into parameters |
| Return values | May rely on contracts or default assumptions | Can use summaries or analyze callee bodies |
| Side effects | Usually hard to infer from unmodeled calls | Can track field writes, exceptions, taint, and effects |
| Cost | Typically lower | Must handle call graphs, multiple contexts, and recursion |
| Risks | Missing information or false warnings | Context/path explosion, dependence on dispatch models |

Interprocedural analysis **does not mean** infinitely descending into every function. Practical tools use call graphs, summaries, context bounds, or library models to keep costs controlled.

## 2. Call Graph: Modeling Who Can Call Whom

A **call graph** is a directed graph:

- **Nodes** represent methods or method versions paired with an analysis context.
- **An edge `A → B`** means method `A` has a call site that **may invoke** `B` under the tool's model.

In an ordinary case:

```java
static int start(int x) {
    return calculate(x);
}

static int calculate(int x) {
    return adjust(x) + 1;
}

static int adjust(int x) {
    return x * 2;
}
```

The call graph is `start → calculate → adjust`. With no cycles and known callees, we can analyze `adjust` first, summarize its result, use that in `calculate`, and finally analyze `start`.

### 2.1. Direct and Indirect Recursion

**Direct recursion**: a method calls itself.

```java
static int countdown(int n) {
    if (n <= 0) {
        return 0;
    }
    return 1 + countdown(n - 1);
}
```

The call graph has an edge `countdown → countdown` (**self-loop**).

**Indirect recursion**: methods call one another cyclically.

```java
static boolean isEven(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }
    if (n == 0) {
        return true;
    }
    return isOdd(n - 1);
}

static boolean isOdd(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }
    if (n == 0) {
        return false;
    }
    return isEven(n - 1);
}
```

The call graph contains `isEven → isOdd` and `isOdd → isEven`. This is a **two-node cycle**. The example has a base case `n == 0`; for non-negative inputs, the parameter mathematically decreases to 0. However, for very large `n`, the JVM can still exhaust its call stack and throw `StackOverflowError`. Proving a decreasing step does not automatically guarantee runtime resource safety.

### 2.2. A Call Graph Is a Model, Not an Execution Log

Java has polymorphism and dynamic dispatch:

```java
interface Decoder {
    String decode(String raw);
}

static String read(Decoder decoder, String raw) {
    return decoder.decode(raw);
}
```

The target of `decoder.decode(raw)` depends on the runtime object's class. A **conservative** call graph may include edges to multiple `decode` implementations, only one of which runs in a given execution. Reflection, dependency injection, proxies, dynamic class loading, and native code further complicate edge resolution.

Consequently:

- **Extra edges** force the analyzer along infeasible call paths → may increase *false positives*.
- **Missing edges** skip actually invoked methods → may cause *false negatives*.
- A cycle in a conservative call graph does not necessarily execute repeatedly in every run.

## 3. Strongly Connected Components (SCCs) Find Cycles

In a directed graph, an **SCC** is a maximal set of nodes such that every node in the set can reach every other node in the set.

An SCC with two or more methods forms a mutually recursive region. A single-method SCC is also **recursive** if the node has a **self-loop**. A lone node without a self-loop is a trivial SCC, not a recursive cycle.

Example call graph:

```mermaid
flowchart TD
    API["Controller.handle"] --> A["Parser.parse"]
    A --> B["Parser.parseNode"]
    B --> A
    B --> H["Tokenizer.next"]
    API --> L["Logger.record"]
```

The SCCs are:

- `{Parser.parse, Parser.parseNode}`: a recursive SCC because the two methods call each other.
- `{Controller.handle}`, `{Tokenizer.next}`, and `{Logger.record}`: single-node SCCs, assuming no other self-loops.

### 3.1. The SCC Condensation Graph

Replacing each SCC with a single node while keeping edges between distinct SCCs produces a **directed acyclic graph (DAG)**:

```mermaid
flowchart LR
    API["Controller.handle"] --> P["SCC: parse + parseNode"]
    P --> T["Tokenizer.next"]
    API --> L["Logger.record"]
```

This organizes analysis:

1. Construct the call graph at the chosen scope and precision.
2. Find SCCs using a graph algorithm such as Tarjan's or Kosaraju's.
3. For bottom-up summary problems depending on callees, compute callee SCCs before using their summaries in caller SCCs above.
4. **Inside a recursive SCC**, summaries depend on each other and must be solved **jointly via fixed-point iteration**.
5. If summaries change or the call graph expands, re-evaluate affected SCCs/callers.

One cannot order `parse` "before" `parseNode` so that both already have final results before analyzing the other. That is the essential difference between a call DAG and a cycle.

## 4. Running Example: Two Mutually Recursive Methods

To illustrate result computation, consider Java methods returning 1 for even and 0 for odd:

```java
final class Parity {
    static int even(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n");
        }
        if (n == 0) {
            return 1;
        }
        return odd(n - 1);
    }

    static int odd(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n");
        }
        if (n == 0) {
            return 0;
        }
        return even(n - 1);
    }
}
```

Choose the **property to analyze**:

> For non-negative inputs, considering only calls that **terminate normally**, which set of values can each method return?

We intentionally use a simple domain—**sets of possible return values**—without keeping the exact relation between `n` and parity. This is a **may-analysis** over `{0,1}`.

### 4.1. Method Summaries

A summary is a compact behavioral description that callers can reuse without re-analyzing the entire body every time. Here we use:

```text
R_even = set of int values that may be returned normally by even(n)
R_odd  = set of int values that may be returned normally by odd(n)
         (n ranges over non-negative ints)
```

Note:

- This summary **drops specific info about `n`**; it merges all valid inputs together.
- The values are **possible outcomes**, not the value of one specific call.
- To focus on normal return paths, we **omit** `IllegalArgumentException` and `StackOverflowError` from this result domain. An analyzer tracking exceptions or resources needs richer summaries.

### 4.2. Writing the Summary Equation System

In `even`:

- Branch `n == 0` returns 1.
- Branch `n > 0` calls `odd(n-1)`, thus receiving whatever `odd` can return.

In `odd`:

- Branch `n == 0` returns 0.
- Branch `n > 0` calls `even(n-1)`.

Dropping parameter relations as defined, we get the system:

```text
R_even = {1} ∪ R_odd
R_odd  = {0} ∪ R_even
```

Both summary variables appear on both sides. Without knowing `R_odd`, `R_even` cannot be finalized; yet `R_odd` also depends on `R_even`.

### 4.3. Iterating from Bottom Until Stabilization

The domain is subsets of `{0,1}`, ordered by subset inclusion `⊆`, with least element `⊥ = ∅` and join as set union `∪`.

Initialize:

```text
R_even(0) = ∅
R_odd(0)  = ∅
```

Then update simultaneously via the equations:

| Iteration | `R_even` | `R_odd` | Explanation |
| --- | --- | --- | --- |
| 0 | `∅` | `∅` | No facts propagated yet |
| 1 | `{1}` | `{0}` | Results gathered from the two base cases |
| 2 | `{0, 1}` | `{0, 1}` | Callee results flow back across the two calls |
| 3 | `{0, 1}` | `{0, 1}` | Unchanged → **fixed point** |

Result:

```text
R_even = {0, 1}
R_odd  = {0, 1}
```

This is the least solution to the equation system in the chosen domain.

### 4.4. Why Is This Result Meaningful?

Each method really can return both 0 and 1 **across all non-negative inputs**:

| Call | Typical call chain | Result |
| --- | --- | --- |
| `even(0)` | Base case | 1 |
| `even(1)` | `even(1) → odd(0)` | 0 |
| `even(2)` | `even(2) → odd(1) → even(0)` | 1 |
| `odd(0)` | Base case | 0 |
| `odd(1)` | `odd(1) → even(0)` | 1 |
| `odd(2)` | `odd(2) → even(1) → odd(0)` | 0 |

The solution `{0,1}` accurately answers "**which values can be returned across all valid inputs?**", though it is too coarse for "**what does `even(10)` return?**". Answering precisely at a call site requires tracking parameter facts such as the parity of `n`.

## 5. Fixed Points on Call Cycles

Let the vector of summaries in an SCC be:

```text
S = (S_A, S_B, ..., S_k)
```

Analyzing each method body uses current summaries of called methods and yields updated summaries. The whole SCC is modeled by an operator:

```text
F(S) = (analyze(A, S), analyze(B, S), ..., analyze(k, S))
```

A **fixed point** satisfies:

```text
F(S) = S
```

In *may* analysis over a finite domain, we typically initialize at `⊥` and iterate **monotone** transfer functions until reaching the **least fixed point (LFP)**. For analyses intended to over-approximate all behaviors, soundness also depends on the CFG, call graph, Java semantics, and transfer functions—not solely on algorithmic convergence.

### 5.1. Distinguishing Three Important Concepts

| Concept | Meaning | Common mistake |
| --- | --- | --- |
| **Call graph cycle** | Path from a method back to itself via call edges | Assuming every runtime run loops infinitely |
| **Analysis fixed point** | Summaries stop changing when re-solving the equations | Assuming the program has terminated execution |
| **Recursion termination condition** | Runtime rule enabling a concrete call chain to stop | Assuming a base case guarantees safety for all inputs and stack limits |

The `Parity` example has base cases and a decreasing parameter on `n >= 0`, yet `even(Integer.MAX_VALUE)` is impractical to run on a finite Java call stack. Conversely, the `{0,1}` return-set analyzer converges in just a few iterations even when a concrete run requires huge recursion depth.

### 5.2. When Is Widening Needed?

In the example, the return-set domain has only four elements: `∅`, `{0}`, `{1}`, `{0,1}`. Ascending chains are finite, so widening is unnecessary.

If summaries track **mathematical integer intervals**, heap sizes, or iteration counts, iteration can produce an ascending chain:

```text
[0,0] → [0,1] → [0,2] → ...
```

An analyzer can apply **widening** to force fast convergence via a broader approximation, sometimes followed by **narrowing** to regain precision. In sound analysis, the result can be a sufficiently covering **post-fixpoint** (`F#(S) ⊑ S`), not necessarily the exact LFP.

Java integers must be modeled with bit-width semantics, overflow, and relevant exceptions; approximations in mathematical integers do not automatically guarantee soundness for all `int`/`long` expressions.

## 6. Worklist Algorithm for Processing SCCs

Conceptual implementation outline:

1. Build the call graph and identify SCCs.
2. Construct the SCC condensation DAG.
3. Process callee SCCs before caller SCCs when summaries depend on callee outcomes and the solver strategy permits.
4. Within each recursive SCC, initialize summaries to the boundary/bottom element suited to the problem.
5. Add the SCC's methods to a **worklist**.
6. Whenever a method's summary changes, re-enqueue SCC methods **that depend on that summary**.
7. Repeat until the worklist is empty or a justified stopping condition (such as a sound post-fixpoint) is met.
8. Once the SCC stabilizes, expose its summaries to caller SCCs; if the call graph or assumptions change, re-evaluate affected parts.

### 6.1. Illustrative Pseudocode

```text
callGraph = buildPossibleCallGraph(program)
components = stronglyConnectedComponents(callGraph)

for component in calleeBeforeCallerOrder(components):
    for method in component:
        summary[method] = initialSummary(method)

    worklist = allMethods(component)

    while worklist is not empty:
        method = pop(worklist)

        inferred = analyzeBodyUsingCurrentSummaries(
            method, summary, callGraph
        )

        updated = join(summary[method], inferred)

        if updated != summary[method]:
            summary[method] = updated

            for caller in callersInsideComponent(method):
                enqueueIfAbsent(worklist, caller)
```

This is **illustrative pseudocode for a monotone ascending may-analysis**. Do not copy it verbatim for every analysis kind:

- Initialization in a *must analysis* differs from an empty-set `⊥`.
- Some summaries are **functions from input state to output state**, not simple value sets.
- Changes in **virtual call** target sets can alter the call graph and require recomputing SCCs.
- Widening may be necessary if the domain lacks finite height.
- Exceptions, heap state, and side effects may demand multi-part summaries and different iteration order.

### 6.2. Example Propagating Updates in a Two-Node SCC

For `even ↔ odd`:

```text
Start: even = ∅, odd = ∅
Analyze even: finds {1} → updates even, re-enqueues odd
Analyze odd: finds {0} ∪ {1} = {0,1} → updates odd, re-enqueues even
Analyze even again: {1} ∪ {0,1} = {0,1} → updates even
Analyze odd again: unchanged
=> SCC stabilized
```

This schedule is **asynchronous**, whereas the table in Section 4 used **synchronous round-based** updates. Step counts can differ, yet with a finite domain, monotone transfer functions, and fair scheduling, both converge to the same LFP.

## 7. What Information Should a Method Summary Keep?

No single summary shape suits every goal. We may need:

| Property | What a summary can record | How callers use it |
| --- | --- | --- |
| **Return value** | Constants, intervals, value sets, nullness | Know what `return` can be |
| **Pre/postconditions** | Input constraints and output guarantees | Verify guards or API contracts |
| **Exceptions** | Exception types that can escape the method | Assess failure paths and unhandled calls |
| **Taint** | Flows from parameters/sources to return, fields, or sinks | Find untrusted data paths across layers |
| **Heap effects** | Fields, array elements, or objects potentially read/written | Alias analysis, shared state, and optimization |
| **Resources** | File/connection opens/closes; post-call state | Find resource leaks across methods |
| **Termination** | Decreasing invariants, call bounds, or unproved status | Detect potential non-terminating recursion |

Richer summaries enable more accurate conclusions, at higher creation, storage, and combination costs.

### 7.1. Overly Coarse Summaries Lose Parameter Relations

For `even`, the summary "may return 0 or 1" cannot prove `even(10) == 1`. A **parameter-sensitive** summary could state:

```text
For non-negative n:
even(n) = 1 if n is even, 0 if n is odd
odd(n)  = 0 if n is even, 1 if n is odd
```

This is a mathematical relation for normally terminating calls; accurately modeling the JVM at huge `n` still requires accounting for `StackOverflowError` and execution resources. An analysis can track parity of `n` rather than collapsing all inputs.

### 7.2. Context-Insensitive vs. Context-Sensitive

**Context-insensitive analysis** typically builds one merged summary for all callers of a method. It saves resources, yet can conflate states from unrelated call sites.

**Context-sensitive analysis** distinguishes certain contexts, for example:

- **Call strings**: retains the `k` most recent call sites.
- **Object sensitivity**: uses receiver object info to distinguish contexts.
- **Value/parameter sensitivity**: splits by input properties such as nullness or numeric intervals.
- **Relational input–output summaries**: retains conditional forms like "if input satisfies P, output satisfies Q."

With recursion, call chains can grow arbitrarily long. Keeping the entire call stack without a bound or convergence technique causes context explosion. Thus context-sensitive analysis requires **bounds, merging, or recursive summarization**.

## 8. Example: Nullness Warning Across a Recursive Call

Consider:

```java
final class TextOps {
    static String normalize(String text, int remaining) {
        if (remaining <= 0) {
            return text;
        }

        String next = text == null ? "" : text.trim();
        return normalize(next, remaining - 1);
    }

    static int normalizedLength(String text) {
        return normalize(text, 1).length();
    }
}
```

At a **parameter-insensitive** summary level, `normalize` can return `null`: calling `normalize(null, 0)` hits the base case and returns `null`. A conservative analyzer using the coarse summary `MAYBE_NULL` may warn at `normalize(text, 1).length()`.

Yet for the call **with exact `remaining = 1`** in `normalizedLength`:

1. The check `remaining <= 0` is **false**.
2. Variable `next` is always non-null: if `text` is null, `next = ""`; otherwise `text.trim()` returns a non-null string.
3. The recursive call is `normalize(next, 0)`, which hits the base case and returns `next` itself.
4. Hence the result at this call site is non-null on normal completion.

### 8.1. Comparison Table of Two Precision Levels

| Question | Analysis merging all contexts | Analysis tracking parameter/path relations |
| --- | --- | --- |
| Does `normalize` **ever** return `null`? | Possibly | Yes, e.g., `normalize(null, 0)` |
| Does `normalize(text, 1)` return `null` on normal paths? | May warn `MAYBE_NULL` | Can prove `NON_NULL` |
| Does `normalizedLength` have an NPE **due to `normalize` returning null**? | May emit false warning | Can prune this warning at the verified call site |

Never infer that `normalize` is completely safe for all inputs: for very large `remaining`, recursion depth can still exceed stack limits. **Eliminating NPE at one point** does not eliminate all exceptions or resource issues.

### 8.2. Why Adding Context Reduces False Positives

A coarse summary knows only "there exists at least one null-returning case" and applies that possibility to every call. A parameter-sensitive summary knows the null-returning case requires a condition that is false at this specific call site.

Still, higher precision requires tracking argument–return relations across **cycles calling the method itself**, which can demand more resources.

## 9. Tracking Untrusted Data Across Recursive Calls

Suppose a web service receives a user-supplied string and calls a recursive whitespace-trimming helper:

```java
static String trimRepeatedly(String value, int remaining) {
    if (remaining <= 0 || value == null) {
        return value;
    }
    return trimRepeatedly(value.trim(), remaining - 1);
}
```

If `value` comes from `request.getParameter("name")`, calling `trim()` is **not a SQL sanitizer**. The return value can still contain untrusted data; accurate taint analysis must preserve that fact across recursive calls.

Unsafe usage example:

```java
String userInput = request.getParameter("name");
String normalized = trimRepeatedly(userInput, 2);

String sql =
        "SELECT id FROM users WHERE name = '" + normalized + "'";

try (Statement statement = connection.createStatement();
     ResultSet rows = statement.executeQuery(sql)) {
    // Process data.
}
```

Possible data path:

```text
HTTP parameter (source)
    → trimRepeatedly(value, 2)
    → trimRepeatedly(value.trim(), 1)
    → trimRepeatedly(value.trim(), 0)
    → returned string
    → SQL string concatenation
    → Statement.executeQuery(sql) (sink)
```

Across the call cycle, the summary of `trimRepeatedly` can capture **taint propagating from parameter to return value**. Iteratively computing recursive summaries avoids dropping effects merely because a method calls itself.

### 9.1. The Fix Is Separating Data from SQL Structure

```java
String userInput = request.getParameter("name");
String normalized = trimRepeatedly(userInput, 2);

String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, normalized);

    try (ResultSet rows = ps.executeQuery()) {
        // Process data.
    }
}
```

Parameterization passes the value as **data**, not concatenated into SQL syntax. Never treat trimming whitespace, checking `null`, or bounding recursion depth as substitutes for parameterization.

**Modeling note:** an analyzer understanding only `String` and two calls may not suffice; it needs sources, sinks, and propagation rules across libraries, calls, and returns. Missing models can lead to "no findings" even when a risky path exists.

## 10. Recursion, Termination, and Resource Safety Are Separate Problems

Example:

```java
static int sumTo(int n) {
    if (n <= 0) {
        return 0;
    }
    return n + sumTo(n - 1);
}
```

The call graph has only a self-loop. There is a base case; for `n > 0`, the argument decreases toward 0. Yet two independent issues remain:

1. **`int` overflow:** `sumTo(65_536)` sums past `Integer.MAX_VALUE`, so the return value no longer equals the mathematical sum in `int`.
2. **Stack depth:** each recursive call can require a stack frame; for large enough `n`, the JVM can throw `StackOverflowError` before reaching the base case.

A summary like "returns an `int`" is too coarse to prove the formula holds. Even mathematically proving a recursive chain has a base case does not ensure runtime has enough stack.

### 10.1. Distinguish These Questions

| Question | Property to analyze |
| --- | --- |
| Is there a cycle in the call graph? | Call structure |
| How many recursive levels can a call traverse? | Depth, decreasing invariants, input bounds |
| Do all valid inputs terminate? | *Termination* in the model |
| Can `StackOverflowError` occur? | Runtime resources, stack depth |
| Can `int`/`long` overflow occur? | Arithmetic semantics and value ranges |
| Does the return value match business specs? | Specification and postconditions |

A **summary fixed point** ensures only that **the analysis state has stabilized** for the equation system. It does not automatically answer every question in the table.

### 10.2. Recursion Through Libraries and Callbacks

Recursion does not occur only when source code has `method()` calling itself. For instance, a framework calls a callback, the callback calls a service, and the service triggers the framework again. If the call graph omits that callback, the real cycle is missed.

For Java applications using reflection, proxies, dependency injection, listeners, or event buses, inspect how the analyzer builds the call graph and which framework models are enabled. When info is missing, **having no SCC** in a tool's call graph is not proof of **no call cycle** at runtime.

## 11. Sources of Precision Loss to Recognize

| Issue | Effect in interprocedural analysis | How to investigate |
| --- | --- | --- |
| **Shared summary across call sites** | Mixes unrelated inputs; warns `MAYBE_NULL` even where a call site guarantees non-null | Check preconditions, context sensitivity, annotations |
| **Overly broad virtual dispatch** | Adds impossible callees; spurious SCCs and taint paths | Verify concrete object classes / DI configuration |
| **Missing call targets** | Skips buggy methods or security sinks | Check reflection, proxies, dynamic loading, call graph |
| **Imprecise heap/aliasing** | Unknown whether two references point to same object; conflates effects | Inspect points-to, field sensitivity, escape assumptions |
| **Truncated recursive contexts** | Drops parameter–result relations after several calls | Check call-string limits, recursive summaries |
| **Premature widening** | Intervals/taint overly broad, increasing false positives | Inspect abstract domain and narrowing steps |
| **Timeout or budget exhaustion** | Incomplete SCC or unexplored paths | Report *incomplete* status; never treat as proof of safety |
| **Missing library models** | API effects or exceptions omitted | Add contracts, stubs, or appropriate rules |

When reading a report, separate four questions:

1. **Can the call path actually happen?**
2. **Are facts propagated accurately across calls and returns?**
3. **Did the cycle converge to a trustworthy stable state?**
4. **Does the checked property match business/security requirements?**

A false warning can stem from step 1 or 2 even when fixed-point iteration in step 3 is completely exact.

## 12. Applications in IDE, Build, CI, and Java Code Review

### 12.1. IDE: Follow the Call Chain, Not Just the Warning Line

If the IDE reports `Possible null dereference` or `Untrusted input reaches SQL query`:

- Open the **warning location** and check which method supplied the value.
- Trace callers/callees and the data path (if displayed by the tool).
- Inspect guards, preconditions, and return values at the **exact call site**.
- For recursion, identify base cases and how arguments change across calls.

Never silence a warning simply because "there is a `null` check here": the check must lie on **all relevant paths** and guard the exact value being used.

### 12.2. Build: Source and Bytecode Analysis Have Different Views

Tools such as PMD or SonarJava can leverage ASTs and source-level semantic analysis; SpotBugs analyzes compiled bytecode. **Not every rule is interprocedural**, and not every tool models recursion, callbacks, or dynamic dispatch with equal precision.

In a Maven project, the command:

```bash
mvn -B clean verify
```

runs only plugins/goals configured or bound to the build lifecycle. This command **does not automatically enable** all static analysis tools or interprocedural checking modes; bytecode analyzers require compiled `.class` files beforehand.

### 12.3. CI: Be Transparent About Limits

For high-severity rules, such as untrusted input reaching a SQL sink:

1. Record **rule ID, tool version, configuration**, and analysis scope.
2. Inspect the **caller/callee chain**, parameters, return values, and sink site.
3. Classify as a reproducible bug, evidenced false positive, or **undetermined** due to limits.
4. Add suitable regression tests and verify the fix.
5. Suppress only with a specific explanation, avoiding hiding similar warnings elsewhere.

With large SCCs or complex recursion, an analyzer may enforce depth limits or timeouts. If analysis is **incomplete**, CI should surface that status separately rather than turning it into "proved clean."

### 12.4. Code Review: Confirm Intent Beyond the Model

Reviewers should check: is recursion necessary, which inputs do base cases cover, which state mutates, do outputs preserve contracts, and is an *iterative* approach or safer data structure better when depth can grow large?

For example, with user-supplied tree data, a structure called a "tree" can contain reference cycles if unvalidated. A recursive traversal without visited-object tracking can run infinitely over the structure or overflow the stack; that is a data/heap property, not solely a call graph shape issue.

## 13. Practical Exercises

### Exercise 1 — Finding SCCs in a Call Graph

Given the edges:

```text
A → B
B → C
C → B
C → D
D → E
E → E
```

**Task:** list the SCCs, identify which SCCs are recursive, and state a valid processing order when caller summaries depend on callees.

**Solution hint:** the SCCs are `{A}`, `{B,C}`, `{D}`, and `{E}`. `{B,C}` has indirect recursion; `{E}` has a self-loop so it has direct recursion. With callee-before-caller dependency, process `{E}` before `{D}`, then `{B,C}`, and finally `{A}`. Within `{B,C}`, iterate until stabilization.

### Exercise 2 — Solving a Set-Based Summary System

Given:

```text
S_A = {ok} ∪ S_B
S_B = {warn} ∪ S_A
```

The domain is subsets of `{ok,warn}`, both initialized to `∅`.

**Task:** compute two iterations and the stabilized solution.

**Solution hint:** iteration 1: `S_A={ok}`, `S_B={warn}`. Iteration 2: both are `{ok,warn}`. Iteration 3 unchanged. This is the LFP under subset ordering on a finite set domain.

### Exercise 3 — Distinguishing Coarse Summaries from Parameter-Sensitive Summaries

```java
static String normalize(String text, int n) {
    if (n <= 0) return text;
    return normalize(text == null ? "" : text, n - 1);
}
```

**Question:** why can a context-insensitive summary report `MAYBE_NULL` even though `normalize(null, 1)` returns a non-null string on normal execution?

**Solution hint:** `normalize(null, 0)` returns `null`, so a shared summary retains that case. Yet `normalize(null, 1)` takes the recursive branch with an empty string and `n=0`; the result is non-null. Argument–path relations are needed to prune the false warning at that call site.

### Exercise 4 — Is Recursion with a Base Case Safe Enough?

```java
static int sumTo(int n) {
    if (n <= 0) return 0;
    return n + sumTo(n - 1);
}
```

**Question:** for `n > 0`, can we assume the result always matches the mathematical sum and never throws an error?

**Solution hint:** no. For large enough `n`, the sum exceeds `int` range and overflows; recursion depth can throw `StackOverflowError`. Mathematical termination, arithmetic correctness, and resource safety are separate questions.

### Exercise 5 — Virtual Dispatch and False Positives

A call site invokes `decoder.decode(raw)` via an interface. The analyzer thinks two implementations can be called; one returns `null`, whereas runtime configuration registers only the implementation that always returns non-null.

**Question:** why does a `MAYBE_NULL` warning appear? Can we delete the call graph edge immediately?

**Solution hint:** a conservative polymorphic model includes the null-returning implementation. Proving a false positive requires solid evidence about object types, DI/configuration, and runtime environment. Never drop edges arbitrarily merely because they did not appear in one test.

### Exercise 6 — Taint Across a Recursive Helper

A recursive function only calls `trim()` on an HTTP string and returns it; the caller concatenates the result into SQL.

**Question:** is the data safe to concatenate into SQL? Which summary must be tracked?

**Solution hint:** no. `trim()` is not a SQL sanitizer. The summary must represent the propagation path `tainted input → tainted return`, connecting to the SQL sink. Fix with parameterized queries.

### Exercise 7 — Convergence Does Not Mean Program Termination

An analyzer computes summaries `R_even=R_odd={0,1}` after three rounds, while calling `even` with a very large argument can overflow the JVM stack.

**Question:** is there a contradiction?

**Solution hint:** no. A fixed point is stabilization of the **abstract summary**; runtime execution can still need many stack frames, hit resource limits, or throw exceptions. A return-value-set summary describes only **normal returns**, not all effects.

### Exercise 8 — Incomplete Results

An analyzer stops while processing an SCC due to timeout and reports no taint path to a sink.

**Question:** can we conclude there is no SQL injection inside that SCC?

**Solution hint:** no. Failing to reach a stabilized analysis state or explore enough paths can hide bugs. Record *incomplete* status, increase budget or refine models, and combine with tests and review. "No warnings found" does not mean "proved bug-free."

## 14. Key Takeaways

1. **Interprocedural analysis** links data and effects across callers/callees. An intraprocedural CFG does not automatically know the full behavior of calls.
2. **Call graphs** model possible call targets. Direct recursion creates self-loops; indirect recursion creates cycles across methods.
3. **SCCs** group mutually calling methods. The SCC condensation graph is a DAG, allowing callees to be processed before callers; inside a recursive SCC, cyclic dependencies must be solved jointly.
4. **Method summaries** describe outcomes or effects for the checked property. Summaries can hold nullness, taint, value ranges, exceptions, or parameter–result relations.
5. **Fixed points** are summary states unchanged upon re-evaluating the equations. With finite domains, monotone transfer functions, and proper worklists, the least solution can be computed from appropriate initialization.
6. **Context sensitivity** avoids conflating results across call sites, yet adds contexts that are particularly expensive inside recursive cycles.
7. **Analysis convergence does not prove program termination or stack safety.** Arithmetic, resources, heap, aliasing, and exceptions still need dedicated modeling.
8. **Warning reliability** depends on call graph coverage, summary precision, library models, and analysis bounds. An SCC stabilized on a graph missing edges can still miss real bugs.

When analyzing a warning spanning multiple Java methods, ask in order: **Which methods can the real call reach? Do they form an SCC? Which facts must cross parameters, return values, and the heap? Under what assumptions did summaries converge? Is the warned path feasible at runtime for the checked property?** Answering these questions is the foundation for understanding recursion and handling interprocedural analysis results on solid evidence.
