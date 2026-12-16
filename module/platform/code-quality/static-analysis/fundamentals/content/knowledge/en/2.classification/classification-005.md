# Intraprocedural and Interprocedural Analysis

## Lesson Objectives

A Java static analysis tool can examine each method in isolation or reason across call chains spanning multiple methods. This difference determines how much of a bug's triggering conditions, untrusted data sources, and protective constraints the tool can see.

After this lesson, you will be able to:

- Distinguish **intraprocedural analysis** from **interprocedural analysis**.
- Read control flow and data flow within a single method and explain why calling another method is an important boundary.
- Describe the role of the **call graph**, **function summaries**, and information transfer between caller and callee.
- Explain how polymorphism, object state, exceptions, recursion, and context-sensitivity choices affect warnings.
- Evaluate why a defect may be missed or a false positive may appear when configuring Java analyzers in the IDE, build, and CI.

## 1. Two Analysis Scopes

**Intraprocedural analysis** examines statements and execution paths **within a single method**, typically represented as a *control-flow graph* (CFG). It tracks how values change across assignments, conditions, loops, exceptions, and return points. When encountering a call to another method, the tool needs an external model: type signatures, annotations, library contracts, precomputed summaries, or conservative assumptions.

**Interprocedural analysis** tracks information **across call boundaries**: caller arguments become callee parameters; return values flow back to the caller; exceptions and mutations on objects can affect state after the call. A tool may inspect the callee's body, build a summary, and combine summaries along the call graph.

| Criterion | Intraprocedural | Interprocedural |
| --- | --- | --- |
| Primary unit of inspection | One method body and its branches | Multiple method bodies and the call paths connecting them |
| Data flow | Values across variables, statements, and branches within one method | Values across parameters, returns, object fields, exceptions, and side effects |
| Call handling | Relies on existing contracts/summaries/assumptions; does not necessarily enter the callee's body | Analyzes or combines information from related methods |
| Cost | Typically fast, easy to localize | Can consume more CPU, memory, and time when the call graph is large |
| Detection capability | Strong on internal defects and local invariants | Identifies defects or guard paths spanning multiple program layers |
| Typical limitations | Lacks sufficient context to conclude about call outcomes | Accuracy depends on call graph, library models, heap model, and analysis sensitivity |

Do not view these two types as mutually exclusive products. An interprocedural analyzer typically **uses intraprocedural analysis as its foundation**, then exchanges information across calls. Conversely, an intraprocedural check can use library summaries without directly analyzing library source code.

## 2. Java Example: Constraint in One Method, Division in Another

Consider two ways of parsing a string into a quantity and then dividing a budget by that quantity:

```java
public final class BudgetCalculator {
    // Normal path always returns a positive integer.
    static int parsePositive(String raw) {
        int count = Integer.parseInt(raw);
        if (count <= 0) {
            throw new IllegalArgumentException("count must be positive");
        }
        return count;
    }

    // Intentionally returns 0 on missing input to illustrate risk.
    static int parseOrZero(String raw) {
        if (raw == null || raw.trim().isEmpty()) {
            return 0;
        }
        return Integer.parseInt(raw);
    }

    static int costPerItem(String raw, int budget) {
        int count = parsePositive(raw);
        return budget / count;
    }

    static int costPerItemUnsafe(String raw, int budget) {
        int count = parseOrZero(raw);
        return budget / count;
    }
}
```

### 2.1. Inspecting Only Within Each Method

In `parsePositive`, a tool can deduce:

1. `Integer.parseInt(raw)` may throw `NumberFormatException` if the input cannot be parsed; if it completes normally, `count` is an `int`.
2. When `count <= 0`, control flow terminates with an exception.
3. Therefore, on the **normal return path**, the returned value is always greater than 0.

In `parseOrZero`, a tool immediately sees that `raw == null` or an empty string after `trim()` leads to `return 0`. In addition, `raw = "0"` also returns 0 after parsing. These are useful facts, but they live inside the helper method.

In `costPerItem` and `costPerItemUnsafe`, the division occurs right after another call. If a tool only knows the `int` return type and has no additional contract, **type `int` does not exclude zero**. A tool might flag that the divisor is not guaranteed non-zero; another tool might emit no warning depending on its rules or analysis depth. Looking solely at the caller's syntax is insufficient to prove which case is safe.

### 2.2. Inspecting Across Call Boundaries

When connecting methods, interprocedural analysis deduces:

- `costPerItem` reaches the division only if `parsePositive` returns normally; in that case `count > 0`. Thus **there is no division by zero on this normal execution path**, even though invalid inputs can throw an exception earlier.
- `costPerItemUnsafe(null, 100)` calls `parseOrZero(null)`, receives `0`, and executes `100 / 0`. This is a concrete execution path that triggers `ArithmeticException`.
- `costPerItemUnsafe("0", 100)` also divides by zero. Inputs like `"5"` can return normally; not every call fails.

```mermaid
flowchart TD
    C1["costPerItem(raw, budget)"] --> P["parsePositive(raw)"]
    P --> PCheck{"count <= 0?"}
    PCheck -- "Yes" --> PX["Throw exception"]
    PCheck -- "No" --> PR["Return count > 0"]
    PR --> CS["budget / count: positive divisor"]
    C2["costPerItemUnsafe(raw, budget)"] --> Z["parseOrZero(raw)"]
    Z --> ZCheck{"raw missing/blank or parses to 0?"}
    ZCheck -- "Yes" --> ZR["Return 0"]
    ZR --> ZE["budget / 0: ArithmeticException"]
    ZCheck -- "No" --> ZO["May return non-zero value or throw exception"]
```

The key point is that **where the division occurs and where the safety guarantee is established can be in two different methods**. Interprocedural analysis helps prove this relationship, or reconstruct the path leading to the defect.

## 3. How Do Tools Connect Methods?

### 3.1. Call Graph

A call graph represents which method **can call** which method. Each node is a method; each edge is a feasible call according to the tool's model. For the example above:

```text
costPerItem          → parsePositive → Integer.parseInt
costPerItemUnsafe    → parseOrZero   → String.trim
                                  └─→ Integer.parseInt
```

This is a simplified model; for higher precision, a tool also considers conditional branches and specific call sites. **An edge in the call graph does not mean the edge was executed**, nor does a tool always discover every feasible edge.

For static calls like `BudgetCalculator.parsePositive(...)`, the call target is relatively clear. For virtual calls via interfaces or superclasses, a single call site can have multiple targets:

```java
interface Formatter {
    String format(String value);
}

static String render(Formatter formatter, String input) {
    return formatter.format(input); // Actual target depends on the object.
}
```

Interprocedural analysis must estimate which implementing classes could be passed into `render`. Common approaches include:

- **Class Hierarchy Analysis (CHA):** uses inheritance/implementation relationships to find compatible targets; may include many targets that never appear in a concrete run.
- **Rapid Type Analysis (RTA):** combines the type hierarchy with classes instantiated in known code to narrow the target set.
- **Points-to analysis:** estimates which objects a reference variable may point to; can help select call targets and track aliases more accurately.

Reflection, dynamic proxies, dependency injection, dynamic class loading, native code, and libraries missing full bytecode make building a call graph difficult. Depending on its design, a tool may conservatively over-approximate target sets or miss actual targets.

### 3.2. Transferring Information at Call Sites

A call transfers more information than just a return value:

```text
Caller method                                  Callee method
  actual argument  ────────────────────────→  formal parameter
  receiver object  ────────────────────────→  this
  field/heap state ────────────────────────→  state read or modified
  result variable  ←────────────────────────  return value
  exceptional edge ←────────────────────────  exception
  post-call heap   ←────────────────────────  side effect
```

For example, if `update(Order order)` modifies `order.status`, the caller's conclusions after `update(order)` depend on that heap mutation even though `update` returns `void`. In Java, object references are **passed by value**; two variables can still point to the same object and both observe mutations to its fields. This is why alias/heap analysis matters.

### 3.3. Function Summaries

To avoid re-analyzing a method's entire body at every call site, a tool can store a **summary** of the method's effects. For our example:

| Method | Simple summary on normal exit path | Abnormal exit possibilities |
| --- | --- | --- |
| `parsePositive(raw)` | `return > 0` | `NumberFormatException` or `IllegalArgumentException` |
| `parseOrZero(raw)` | Return value may be 0 | `NumberFormatException` on invalid string |
| `costPerItem(raw, budget)` | Division uses a positive divisor | May propagate exceptions from `parsePositive` |
| `costPerItemUnsafe(raw, budget)` | Divisor is not guaranteed non-zero | May throw `ArithmeticException` |

These are illustrative summaries, not a specific tool's format or guarantee. Real tools may track value intervals, nullness attributes, pre/postconditions, tainted data flows, resource states, or heap effects. **The more detailed the summary, the more resources it generally costs to compute and store.**

## 4. Interprocedural Example in Security Analysis

Consider a program receiving a user value from the HTTP layer and passing it through a query-building method:

```java
// requestName is assumed to come from an untrusted HTTP parameter.
static String buildSql(String requestName) {
    return "SELECT id FROM accounts WHERE owner = '" + requestName + "'";
}

static void lookupAccount(java.sql.Connection connection, String requestName)
        throws java.sql.SQLException {
    String sql = buildSql(requestName);
    try (java.sql.Statement statement = connection.createStatement();
         java.sql.ResultSet rs = statement.executeQuery(sql)) {
        while (rs.next()) {
            System.out.println(rs.getLong("id"));
        }
    }
}
```

**Analyzing `buildSql` alone:** you can see the parameter value concatenated into SQL, but not where the SQL is executed. **Analyzing `lookupAccount` alone:** you see `executeQuery(sql)`, but without a summary you do not know how `buildSql` constructed `sql`. **Interprocedural analysis:** tracks the flow *source* (untrusted HTTP input) → parameter `requestName` → string built inside `buildSql` → return value `sql` → *sink* `executeQuery`.

A **taint analysis** rule can warn of SQL injection along this path. That is a warning about a **possible data path**, not proof that the system has been compromised. Certainty also depends on whether the analyzer knows `requestName` truly comes from an untrusted source, recognizes the JDBC API as a sink, and accurately models intermediate transformations.

A typical fix is parameterizing SQL with `PreparedStatement`:

```java
static void lookupAccountSafely(java.sql.Connection connection, String requestName)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM accounts WHERE owner = ?";
    try (java.sql.PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, requestName);
        try (java.sql.ResultSet rs = statement.executeQuery()) {
            while (rs.next()) {
                System.out.println(rs.getLong("id"));
            }
        }
    }
}
```

In terms of data flow, the input still reaches the query, but goes through a **bound parameter** instead of being concatenated into SQL syntax. An analyzer that understands JDBC semantics can treat this as safe usage with respect to the SQL injection risk above.

## 5. Sensitivity Levels: Not Synonymous with Interprocedural Scope

Scope (*intra* vs. *interprocedural*) is **one axis**. Analysis sensitivities are other axes:

| Property | What does the tool distinguish? | Practical impact |
| --- | --- | --- |
| **Flow-sensitive** | State **before and after** statements in control order | Understands `x = null; x = new Object(); x.toString();` differs from accessing immediately after assigning null. |
| **Path-sensitive** | Separate constraints for branches and paths | Reduces warnings from contradictory condition combinations; increases cost when path counts grow. |
| **Context-sensitive** | Context of different **call sites** or call chains | Avoids merging safe and unsafe call information into one overly coarse summary. |
| **Object-sensitive / heap-sensitive** | Receiver objects, heap objects, and fields that may be referenced | Important when multiple instances of the same class carry different states. |
| **Field-sensitive** | Distinct fields of an object | Reduces confusion between `user.id` and `user.role` when tracking data. |

Example of **context sensitivity**:

```java
static String identity(String value) {
    return value;
}

String trusted = identity("fixed");
String untrusted = identity(userInput);
```

If an analyzer merges all calls to `identity` into one shared context and only knows "the method result **may** contain untrusted data," it can mark `trusted` as tainted as well, causing a false positive when that value reaches a sink. Call-site-sensitive analysis can keep these two flows separate.

**Note:** "Interprocedural" by itself does not guarantee *context-sensitive* or *path-sensitive*. A tool can analyze across hundreds of methods while using a coarse context model. Conversely, an intraprocedural analysis can still be highly path-sensitive.

## 6. Java Characteristics That Make Interprocedural Analysis Harder

### Polymorphism and Dynamic Dispatch

`invokevirtual`/`invokeinterface` instructions in bytecode can point to multiple implementing methods. With interfaces, answering "which method actually runs?" requires combining dynamic types and object creation sites. An overly broad call graph can generate false positives; a call graph missing targets can miss real bugs.

### Exceptions and Resources

Control flow does not only connect `return` back to the caller. A callee can throw exceptions or close resources:

```java
static void consume(java.io.InputStream input) throws java.io.IOException {
    input.close();
}
```

After `consume(stream)`, reading from `stream` again can cause an I/O error because the resource is closed. An interprocedural analyzer checking resource state must propagate the `close()` effect from `consume`'s body back to the caller. An analysis looking only at the `void` return type will miss this effect without an appropriate contract.

### Recursion and Call Cycles

`a()` may call `b()`, and `b()` may call `a()`. The call graph then contains a cycle. Static analysis typically iterates to a **fixed point** over summaries or abstract states, sometimes needing *widening* to ensure convergence. One cannot simply "inline/unroll" every recursive call infinitely.

### Libraries, Frameworks, and Generated Code

Spring can wire components via dependency injection; reflection selects methods by name; lambdas and `invokedynamic` create call edges that source/bytecode analysis must model explicitly. When only partial dependencies or library code are present, the analyzer may have to rely on stubs/contracts, library models, or conservative assumptions. Check whether a tool analyzes **source**, **bytecode**, or both; they all count as static analysis if the application does not need to be executed.

## 7. Reading Warnings: Real Bug, Missing Context, or Coarse Approximation?

Suppose an analyzer reports `Possible division by zero` at `return budget / count`. A useful triage workflow is:

1. **Locate the warning point and its enclosing method.** This is the *sink* requiring a safety condition, e.g., a non-zero divisor.
2. **Trace the variable's origin backwards.** Does `count` come from a parameter, constant, object field, or another method's return value?
3. **Follow the relevant call edges.** For `parsePositive`, find the `count <= 0` condition and `throw`. For `parseOrZero`, find the `return 0` path.
4. **Inspect the analyzer's assumptions.** Did the tool inspect the callee's body, use a library summary, read dependencies, confuse polymorphic targets, or hit a call-depth limit?
5. **Check real feasibility.** Construct a feasible input set and a reproducing test. In our illustrative code, `costPerItemUnsafe(null, 100)` triggers division by zero; `costPerItem("0", 100)` throws `IllegalArgumentException` before dividing.
6. **Record the decision.** Fix feasible bugs, improve contract/analysis precision if needed, or suppress false positives with a clear explanation.

Two pitfalls to avoid: **zero warnings** do not prove software is bug-free; **a warning** does not automatically prove the path is feasible in production configuration. An interprocedural warning is an inference made under specific assumptions.

### Examples of Causes Behind Inaccurate Warnings

| Symptom | Possible cause | Check step |
| --- | --- | --- |
| Division-by-zero warning after `parsePositive` | Only knows return type is `int`, has not exploited the `> 0` guarantee | Inspect callee body and summary/annotations; check normal exit paths |
| Missed division by zero after `parseOrZero` | Does not propagate return values across method boundaries or hits depth limit | Check interprocedural scope, entry points, and call paths |
| SQL injection warning on constant data | Multiple callers merged into one context-insensitive summary | Inspect source → sink path and call context |
| Missed risk in a concrete implementation | Missing call target due to reflection, missing classpath, or dispatch model | Check artifacts, dependencies, and call graph target list |

## 8. Choosing the Right Analysis Level in IDE, Build, and CI

There is no single universally optimal configuration. Balance feedback time, actionable warning volume, and safety requirements:

- **IDE / while coding:** fast intraprocedural rules catch local bugs like unreachable code, within-method null dereferences, or redundant conditions. Some tools also use summaries or bounded interprocedural analysis to respond fast enough.
- **Build / pull request checks:** run a more stable rule set with required dependencies available; interprocedural analysis is valuable for data paths passing through services, helpers, repositories, or validators.
- **Scheduled CI / deep security analysis:** allocate additional resources for long source → sink flows, broad call graphs, interprocedural tracing, and rules requiring framework models.

For example, **Error Prone** runs checks during Java compilation; **SpotBugs** operates on bytecode; **CodeQL** supports querying data flow across program components according to each language's model. These represent different capabilities and integration points, **not a promise that every rule in a tool is interprocedural or context-sensitive**. Read the documentation for your exact version/rules and verify which modules, entry points, and dependencies the report covered.

When a new warning appears, record the **rule ID, sink location, sequence of data/call steps (if any), confidence level, assumptions, and artifact version**. This enables the team to reproduce and explain why a warning was accepted, fixed, or excluded.

## 9. Self-Check

**Question 1.** What property can intraprocedural analysis of `parsePositive` prove without stepping into other calls?

**Answer:** On the normal `return` path, `count > 0`. Inputs failing that condition throw an exception before the method returns.

**Question 2.** Why might `costPerItem` trigger a division-by-zero warning if the analyzer only looks at this method in isolation?

**Answer:** It only sees an `int` variable coming from `parsePositive(raw)` and a division. Without a contract or summary, the analyzer does not know the return value is always positive; this is an information boundary at the call site, not proof of a real bug.

**Question 3.** What is the feasible failure path in `costPerItemUnsafe`?

**Answer:** `raw = null` or `raw = "0"` → `parseOrZero` returns `0` → `budget / count` divides by zero and throws `ArithmeticException` (when no earlier exception occurs).

**Question 4.** Does an interprocedural tool always distinguish the two calls `identity("fixed")` and `identity(userInput)`?

**Answer:** No. That also depends on context sensitivity and how the tool represents and merges information from multiple callers.

**Question 5.** Why is it necessary to consider both heap effects and exceptions in interprocedural analysis?

**Answer:** A method can mutate object state or terminate with an exception without returning a value; those effects govern the execution path and correctness of subsequent statements in the caller.

## Key Takeaways

- **Intraprocedural:** tracks the CFG, data flow, and internal conditions; external calls require supplementary information.
- **Interprocedural:** connects calls, parameters, return values, exceptions, and object state; can locate bugs and prove guard conditions spanning multiple code layers.
- **Call graphs and function summaries** expand analysis scope, but accuracy depends on call targets, library assumptions, and approximation level.
- **Analysis scope differs from path/context/object sensitivity.** Broad scope does not automatically mean high precision.
- **In practice:** when reading a warning, trace both intraprocedural and interprocedural flows, verify a feasible execution path, and record evidence before fixing or suppressing.
