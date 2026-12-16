# What Is Static Analysis and the Problem of Reasoning About a Program Without Running the Target Program

> **Context:** This lesson belongs to the **Overview** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The focus is on understanding why a tool can warn about bugs, security risks, or suspicious behavior solely from Java source code or bytecode, before the target program is run. Concepts of control flow, data flow, abstract interpretation, and tool integration will be introduced at a foundational level.

## Learning Objectives

After this lesson, learners can:

1. Explain **static analysis** and distinguish it from testing, debugging, or runtime monitoring.
2. Describe how tools construct execution possibilities from program structure, rather than needing a specific input dataset.
3. Read a warning as a **grounded hypothesis about program paths and states**, and know how to verify whether a warning is true or false.
4. Understand why static analysis must approximate, leading to **false positives**, **false negatives**, and trade-offs in time, resources, and precision.
5. Identify the categories of bugs/risks that can be detected and where Java analysis tools fit in the IDE, build, and CI.

## 1. What Is Static Analysis?

**Static source code analysis** is the inspection of a representation of a program—such as source code, an abstract syntax tree (AST), bytecode, or a control-flow graph—**without executing the target program with test inputs** to observe the outcome. The analysis tool itself is still a running program: it reads, decodes, builds models, and reasons over another program.

For example, before running the Java method below, we can already see the risk of accessing a `null` object:

```java
static int getLength(String text) {
    return text.length();
}
```

To make this observation, the tool does not need to call `getLength(null)`. It only needs to know that the `text` parameter can be `null` and that `text.length()` requires a non-`null` object. Without a contract or information at call sites proving that `text` is always non-`null`, the tool has grounds to report a **potential** `NullPointerException`.

Key point: a static analysis result usually speaks about a **set of possible behaviors**, not a single run that has already happened. "May fail" and "was observed to fail" are two different statements.

### Static Analysis, Testing, and Runtime Monitoring

| Approach | Primary Inputs | Evidence Obtained | Typical Limitations |
| --- | --- | --- | --- |
| **Static analysis** | Source code, AST, bytecode, type info, rule configuration | Paths or states that *could* lead to a defect; rule violations; sometimes proof that a defect cannot occur within a defined scope | Must approximate behavior; depends on models and assumptions |
| **Automated testing** | Executable program, test cases, input data, and environment | Actual outcomes of *selected runs* | May miss untested paths |
| **Debugging** | A specific run, breakpoints, runtime state | Observed values and event sequences | Usually explains only the reproduced scenario |
| **Runtime monitoring** | Running application, logs, metrics, traces | Actual system behavior in the operating environment | Sees only what actually happened and was recorded |

These techniques complement one another. A test shows that a defect appeared on a specific input; static analysis can uncover additional risky paths that the current test suite has not triggered.

## 2. What Does "Reasoning About a Program" Actually Mean?

Think of a program as a set of state-transition rules. State can include variable values, objects on the heap, references, open files, input data, exceptions, and the next instruction location. Depending on conditions, one state can lead to multiple next states.

Given a program `P`, what we want to know might be:

- Does there exist any input that causes `P` to dereference `null`, divide by 0, or go out of array bounds?
- Is there any path from untrusted input to a dangerous SQL statement?
- Is an opened resource closed on **every** path?
- Is there any unreachable statement, or any variable whose value is guaranteed to equal a constant?

These are questions about **possible behaviors and paths**. If a method has 10 conditional branches, we do not just inspect 10 separate `if` lines: we must consider which combinations of conditions can hold together, and how each combination changes state. Loops, method calls, polymorphism, and interconnected objects cause the number of possibilities to grow rapidly.

### An Example of Path Reasoning

```java
static int lengthOrZero(String text, boolean bypass) {
    if (text == null && !bypass) {
        return 0;
    }
    return text.length();
}
```

If we only see the call `text.length()` and know `text` can be `null`, we might raise a generic warning. However, more precise analysis must examine the condition in the preceding branch:

| `text` | `bypass` | Path | Outcome |
| --- | --- | --- | --- |
| `null` | `false` | `if` condition is true → `return 0` | Safe |
| `null` | `true` | Skips `return` → `text.length()` | **Throws `NullPointerException`** |
| Non-`null` | `false` or `true` | Reaches `text.length()` | No `null` error at this statement |

Thus, the input `(null, true)` is **evidence of a fault-inducing path**, even without executing the method. A fix aligned with the goal of returning 0 when text is missing is:

```java
static int lengthOrZero(String text, boolean bypass) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
```

In the fixed version, the `bypass` parameter no longer affects the outcome and can be removed from the signature if not needed for API compatibility. What matters is that we created a **guard condition applied across all paths** before the access.

### Reading Paths as a Graph

```mermaid
flowchart TD
    A["Start: text, bypass"] --> B{"text == null && !bypass?"}
    B -->|"True"| C["return 0"]
    B -->|"False"| D["Call text.length()"]
    D --> E{"Is text null?"}
    E -->|"Yes"| F["NullPointerException"]
    E -->|"No"| G["Return length"]
```

The diagram illustrates **control flow**: which basic blocks the program can move between. To decide whether a branch can be taken, the tool also needs to know what possible values data holds at each point; that is **data flow**.

## 3. What Does a Static Analysis Tool See?

Tools do not necessarily work the same way. A style checker may simply traverse the AST; a more sophisticated bug finder may perform interprocedural analysis, simulate abstract values, or track data across multiple functions.

A typical pipeline:

1. **Collect inputs:** `.java` files, dependent libraries, classpath, compiler configuration, or `.class`/JAR files.
2. **Build representations:** parse into an **AST** or decode JVM bytecode, resolving types, variables, calls, and relationships between methods.
3. **Create a control model:** construct a **CFG** (control-flow graph) containing branches, loops, `return`, `throw`, and exception edges when needed.
4. **Compute state information:** propagate facts such as "this variable may be `null`", "this value comes from the user", or "the resource may still be open" along CFG edges.
5. **Apply rules:** check at sensitive points (dereference, array access, API usage, SQL execution, etc.), emitting warnings with location and rationale.
6. **Display and triage:** deliver results to the IDE, build report, or CI, enabling developers to verify and fix them.

| Representation | What Does It Capture? | Suitable For |
| --- | --- | --- |
| **Source code/AST** | Declaration structure, expressions, types, and syntax | Syntax rules, API conventions, code pattern checks |
| **JVM bytecode** | Compiled JVM instructions, even without library source code | Detecting bug patterns in compiled code, dependency analysis |
| **CFG** | Code blocks and possible control-transfer edges | Reachability, error paths, per-branch variable analysis |
| **Data-flow info** | Properties of values at program points | Nullability, constant propagation, taint, resources |
| **Call graph** | Possible method-call relationships | Cross-method analysis, data source → sink |

**Source code and bytecode are two different entry points**, not two different definitions of static analysis. For example, a tool built on the Java compiler knows AST types and locations; a bytecode-based tool can find bugs in compiled classes. With virtual calls, reflection, or dynamic class loading, the call graph may lack information, forcing the tool to make conservative assumptions.

### Example of Data Flow Across Branches

```java
static void printName(String input, boolean shouldPrint) {
    String name = null;

    if (shouldPrint) {
        name = input;
    }

    System.out.println(name.length());
}
```

Right before `name.length()`, we can reason:

- Along the `shouldPrint == false` branch: `name` is definitely `null`.
- Along the `shouldPrint == true` branch: `name` equals `input`, which **may** also be `null`.
- When merging the two paths, the safest fact is that `name` **may be `null`**.

There is no need to pick a concrete value for `input` and run the program to draw this conclusion. **Merging information from branches** is a key operation in many static analysis methods.

## 4. Why Must Static Analysis Approximate?

For general-purpose programs, no algorithm exists that always decides every non-trivial behavioral property accurately and completely while always terminating on every input. The halting problem is a classic barrier: an arbitrary analysis program cannot always determine whether another program halts. Questions like "can an error occur on some path?" face similar limits in the general case.

Therefore, practical tools limit scope or **approximate the set of reachable states**. Instead of storing every value and every object, a tool may track only the required properties.

For instance, for nullability, a simple abstract domain is:

| Abstract Value | Meaning |
| --- | --- |
| `Unreachable` | No valid path reaches this location |
| `Null` | Definitely `null` |
| `NonNull` | Definitely non-`null` |
| `MaybeNull` | May be `null` or non-`null` |

When two branches meet, `Null` and `NonNull` merge into `MaybeNull`. When passing through `if (x != null)`, a tool capable of branch tracking can narrow `x` to `NonNull` on the true branch. For loops, state updates are repeated until a **fixpoint** is reached, sometimes using widening techniques to guarantee termination.

This is the introductory idea of **abstract interpretation**: computing over a finite or structured domain of facts instead of all concrete states. When an upper approximation covers all real behaviors under the assumed model, it is called an *over-approximation*:

```text
Set of real possible behaviors  ⊆  Set of behaviors the analysis considers possible
```

As a consequence, the tool may treat a path that is **infeasible in practice** as feasible and emit extra warnings.

### False Positives and False Negatives

- **True positive:** a warning indicates a real issue under the conditions/scope under consideration.
- **False positive:** a warning appears, but the fault-inducing path or condition cannot occur in practice given true system premises.
- **False negative:** a real issue exists, but the tool fails to detect it.
- **True negative:** no issue exists and the tool emits no warning.

In **safety-proving** analysis, an approximation that covers all possible behaviors helps assert "no bugs of the modeled kind exist" when the analysis finds no error path. In return, it may produce false positives. Many pragmatic bug-finding tools choose heuristics, depth/time limits, or library models to reduce noise and speed up execution; therefore, **one cannot assume that no warnings means no bugs**.

> The terms *sound* and *complete* can be defined with different goals between verification systems and bug detectors. When reading tool documentation, check clearly: does the tool promise not to miss any behavior, not to emit false alarms, or only to report high-confidence findings within a specific rule scope?

### How Can a Warning Be a False Positive?

```java
static int safeLength(String input) {
    String value = null;
    boolean ready = false;

    if (input != null) {
        value = input;
        ready = true;
    }

    if (ready) {
        return value.length();
    }
    return 0;
}
```

Here, if `ready` is `true`, then the branch assigning `value = input` ran when `input != null`; therefore `value.length()` is safe. An analysis that **does not track relationships between variables** may merge `value` to `MaybeNull` and warn. A path-sensitive analysis or one tracking the relation `ready ⇒ value != null` can eliminate this warning.

However, do not assume every warning on code that "looks safe" is a false positive. You must verify preconditions, branches, exceptions, call side effects, and where data can actually originate.

## 5. From Simple Rules to Tracing Security Risks

Not every warning requires complex reasoning. Rules can range from syntactic pattern matching to interprocedural flow analysis.

| Rule Category | Question the Tool Asks | Example Findings |
| --- | --- | --- |
| Syntax/convention | Does the code violate a convention or banned API? | Unused import, calling a deprecated/banned API |
| Control | Is there a path to this statement, or a branch that never runs? | Dead code, always-false condition |
| Data/value | At this statement, what dangerous values can a variable hold? | Null dereference, division by 0 |
| Resource | Is there an exit path where a resource remains unclosed? | Unclosed stream/connection |
| Security/taint | Does untrusted data reach a sensitive operation without proper handling? | SQL injection, command injection |
| Interprocedural | Which calls do values or effects flow through? | Source from controller reaching DAO query |

### Example: From HTTP Input to SQL Injection

```java
static boolean userExists(HttpServletRequest request, Connection connection)
        throws SQLException {
    String name = request.getParameter("name");
    String sql = "SELECT 1 FROM users WHERE name = '" + name + "'";

    try (Statement statement = connection.createStatement();
         ResultSet results = statement.executeQuery(sql)) {
        return results.next();
    }
}
```

A basic **taint** analysis tracks three elements:

1. **Source:** `request.getParameter("name")` obtains untrusted external data.
2. **Propagation:** string concatenation propagates this data into `sql`.
3. **Sink:** `executeQuery(sql)` executes a SQL statement whose structure is influenced by input data.

With an input like `' OR '1'='1`, the user value can alter the meaning of the query. The tool can point out the dangerous data-flow path even without sending an HTTP request or connecting to a database.

A proper fix is to **parameterize the query**:

```java
static boolean userExists(HttpServletRequest request, Connection connection)
        throws SQLException {
    String sql = "SELECT 1 FROM users WHERE name = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, request.getParameter("name"));

        try (ResultSet results = statement.executeQuery()) {
            return results.next();
        }
    }
}
```

Input data is now passed via a bound parameter rather than concatenated directly into SQL syntax. Input validation may still be needed for business logic; manual string escaping alone usually does not replace a prepared statement.

Understand that taint detection depends on models of **sources**, **sinks**, propagators, and safe handlers (**sanitizers**). If flow passes through unmodeled libraries, reflection, dynamically built queries, or custom logic, the tool may under-report or over-report. A security warning must be evaluated in the context of its specific propagation path.

## 6. How to Read a Static Warning

A warning should be read as a testable question: **"Is there any valid path leading to this behavior, and under what assumptions?"** For example:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Location: UserService.java:42
Message: "user" may be null when calling getName()
Trace (if available):
  repository.findById(...)  →  user
  missing-value branch      →  user may be null
  user.getName()            →  potential dereference
```

This sample is illustrative, not a standard format across all tools.

When triaging, follow this order:

1. **Locate the flagged point:** file, line, operation, and rule. Read both the expression and surrounding code.
2. **Check reachability conditions:** where does the variable get its value, through which branches and calls; is there a case that makes the flagged condition true?
3. **Check contracts and assumptions:** `@NonNull`, nullable types, input validation, library models, framework configuration, and assumptions the tool knows or does not know.
4. **Try to construct a counterexample:** for null dereference, identify the specific input and condition causing the dereference; for SQL injection, identify the source, propagation steps, and sink.
5. **Choose an action:** fix the real bug, improve contracts/types so the tool understands, adjust rules/models when the warning is wrong, or suppress with a clear rationale if no better option exists.

Do not rely solely on **severity**. Severity usually reflects impact or policy classification; **confidence** reflects the certainty of the finding, and both also depend on tool configuration and models. A "high" warning still needs contextual verification; a "low" warning on a sensitive data path may still warrant priority.

A suppression does not make a bug disappear. If suppression is necessary, attach it to the narrowest scope, document the reason and safety condition, and revisit it when code or environment changes.

## 7. Limitations to Keep in Mind

**Precision and cost:** Path-sensitive, context-sensitive, object-sensitive, and flow-sensitive analyses uncover more relationships, but typically consume more CPU/memory. Fast IDE analysis may accept less detail than deep CI analysis.

**Dependence on representation:** Source checking generally understands syntactic structure and comments better; bytecode analysis sees post-compilation behavior but may lose some source details. Generated code, annotation processors, and external libraries can affect results. Although the build process may run tools or compiler plugins, that differs from executing the target program's business logic to test it.

**Dynamism of Java:** Reflection, dynamic proxies, class loading, dependency injection, and interface dispatch make call targets hard to determine precisely. Native code, external resources, and runtime configuration may also fall outside the model.

**Exceptions and concurrency:** `throw`/`catch`/`finally` edges, resource leaks on exception paths, multiple threads, race conditions, and event ordering expand the state space. Not every analyzer models them completely.

**Context-dependent security risk:** Seeing input reach a function is not enough to conclude exploitability. Permissions, control layers, data shapes, and specific APIs affect the likelihood and severity of a vulnerability.

Therefore, static analysis helps write and review safer code, but **does not replace testing, code review, configuration checks, and runtime observability**.

## 8. Where Does Static Analysis Fit in the Java Development Workflow?

In Java, analysis tools can operate at multiple stages. Inputs and cost determine the right placement.

| Stage | How It Is Used | Primary Benefit |
| --- | --- | --- |
| **IDE** | Runs lightweight rules while editing, displaying underlines/warnings in the editor | Fast feedback before committing |
| **Local build** | Runs source analysis or bytecode analysis via Maven/Gradle | Reproducible results in the build environment |
| **Pull request / CI** | Runs a unified rule set, reporting findings on the diff or entire project | Quality gate before merging |
| **Scheduled analysis** | Runs deep rules, multi-module analysis, and model updates | Detects resource-intensive issues |

Example conceptual pipeline:

```text
Code change
    ↓
Source rule checks / Java compilation
    ↓
Compiled code analysis (if the tool requires bytecode)
    ↓
Automated tests and other checks
    ↓
Report findings, prioritize fixes, merge decision
```

Common tools illustrate the range:

- **Checkstyle:** focuses on Java code conventions and structure.
- **PMD:** checks suspicious code patterns and source design/quality rules.
- **SpotBugs:** analyzes Java bytecode to find potential bug patterns.
- **Error Prone:** catches bug patterns during Java compilation.
- **SAST/data-flow tools:** analyze data propagation paths and security risks according to each tool's model.

These are illustrative capability categories; specific rule sets, Java version support, and integration details must be checked against your project's actual configuration.

A practical rollout approach is to start with high-signal rules, measure existing warnings, fix high-impact bugs, and set standards for **new code**. Immediately turning every historical warning into a build error easily floods the team with noise and causes critical alerts to be ignored. Once the rule set stabilizes, CI can fail on agreed thresholds or rule groups.

## 9. Self-Check Exercises

**Exercise 1 – Distinguishing static and dynamic.** Without calling a Java method, a tool indicates that `array[index]` may be accessed when `index < 0`. What kind of evidence is this? If a unit test calls the method with `index = -1` and gets `ArrayIndexOutOfBoundsException`, how does the new evidence differ?

**Exercise 2 – Finding a fault-inducing path.** Analyze the method:

```java
static int divide(int value, boolean useDefault) {
    if (value == 0 && useDefault) {
        return 1;
    }
    return 100 / value;
}
```

Identify an input pair leading to `ArithmeticException`. Then fix the condition so the division always avoids a zero denominator.

**Exercise 3 – Potential false positive.** In the `safeLength` example in section 4, why might an analysis that only merges per-variable state warn on `value.length()`, whereas an analysis tracking the relationship between `ready` and `value` can conclude it is safe?

**Exercise 4 – Data tracing.** In the SQL example in section 5, identify the source, propagation step, sink, and why `PreparedStatement` changes the SQL injection conclusion.

### Answer Key

- **Exercise 1:** The static warning is reasoning about a *possible* path; the unit test result is direct observation on a specific input.
- **Exercise 2:** `value = 0` and `useDefault = false` cause the program to execute `100 / 0`. Check `if (value == 0) return 1;` before the division if business policy permits that default value.
- **Exercise 3:** When `ready == true`, `value` has been assigned from `input != null`. An analysis that does not preserve correlations may view `value` as `MaybeNull` even though the error branch is infeasible.
- **Exercise 4:** The source is the HTTP parameter; propagation is string concatenation; the sink is `executeQuery`. A prepared statement separates parameter data from SQL syntax.

## 10. Key Takeaways Before Going Deeper

- **Static analysis** reasons from program representations without running the target program on concrete inputs; the analyzer tool itself still executes.
- Its essence is reasoning about **possible paths** and **states**. A CFG describes control paths, and data flow describes properties of data along those paths.
- Because the state space is huge and theoretical limits exist, analysis uses **approximations**. Warnings can be false positives, and zero warnings do not prove a system is completely safe.
- A good warning is read alongside its **evidence trace**, assumptions, data sources, sensitive usage points, and the scope the tool actually analyzed.
- In Java projects, running analysis in the IDE and build/CI surfaces issues early; testing, review, and operational checks remain necessary to complete software quality evidence.

**Key terms to remember:** static analysis, AST, bytecode, CFG, data flow, abstract interpretation, fixpoint, soundness, false positive, false negative, source, sink, taint, path sensitivity.
