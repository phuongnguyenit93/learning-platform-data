# From Code Snippets to Models, Check Rules, and Diagnostics

A static analysis tool does not need to run an application to find certain problems in code. The tool reads Java source code or bytecode, builds models sufficient for reasoning, applies check rules, and returns **diagnostics/findings**. Understanding this pipeline helps developers explain why warnings occur, assess confidence, and fix root causes.

This lesson belongs to the **Overview** section of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. Its focus is how information flows from Java code to syntax models, control flow, data flow, bug-detection rules, and warnings. This forms the foundation for studying abstract interpretation, security risk detection, false positives, and integrating analysis tools into the IDE, build, and CI.

## 1. The Big Picture: What Does a Tool Actually Do?

~~~mermaid
flowchart TD
    A["Java source code (.java)"] --> B["Parse syntax, names, types"]
    X["Java bytecode (.class/.jar)"] --> Y["Read bytecode instructions and metadata"]
    B --> M["Internal representation: AST/IR, symbols, calls"]
    Y --> M
    M --> C["Control-flow model (CFG)"]
    C --> D["Data-flow analysis / abstract interpretation"]
    M --> R["Check rule set"]
    D --> R
    R --> E["Finding: location, rule, evidence, severity"]
    E --> F["IDE / build report / CI / dashboard"]
~~~

> This is a **conceptual diagram**. Each tool chooses a different set of models and rules; not every tool builds all models, and not every rule requires data-flow analysis.

| Stage | Primary Output or Information | Questions the Tool Can Answer |
| --- | --- | --- |
| Read code and parse syntax | Tokens, abstract syntax tree (AST) | What `if` statements, method calls, or assignments exist? |
| Name and type resolution | Variables, scopes, types, referenced methods | Which object's method does `name.trim()` call? |
| Control modeling | Control-flow graph (CFG), branch and termination edges | Is there a path to this call when `name == null`? |
| Value modeling | Abstract states at each point, data source–sink relationships | Can the variable be `null`? Can external data reach a SQL query? |
| Rule application | Rule conditions satisfied or at risk of violation | Could `NullPointerException` or SQL injection occur? |
| Diagnostic generation | Location, rule ID, message, severity, sometimes path and fix | Which code snippet must the developer verify and change? |

A **model** is information organized for reasoning; a **rule** defines a suspicious pattern or condition; a **diagnostic** is the concrete observation when a rule triggers at a code location. These three concepts are related but not synonymous.

## 2. A Java Example Walking Through the Entire Pipeline

Consider the following method. It appears to check for `null`, but the `null` branch only logs and continues.

~~~java
public final class GreetingService {
    public String greet(String name) {
        if (name == null) {
            System.out.println("Missing name");
        }
        return "Hello, " + name.trim();
    }
}
~~~

### Step 1: From Text to Syntactic Structure

The parser recognizes a class declaration, a method returning `String`, an `if` statement with condition `name == null`, a `println` call, and a `return` statement containing `name.trim()`. The AST lets rules access these exact components without plain string searching.

Type resolution reveals that `name` is a parameter of type `String`, `trim()` is a method on `String`, and the call's receiver is `name`. This matters because the `null` check applies to the call receiver, not merely the textual occurrence of `trim`.

### Step 2: Building Possible Execution Paths

The control-flow graph (**CFG**) represents basic blocks and transition edges between them:

~~~mermaid
flowchart TD
    A["Enter greet(name)"] --> B{"name == null?"}
    B -->|True| C["println: Missing name"]
    B -->|False| D["Skip logging"]
    C --> E["Merge branches"]
    D --> E
    E --> F["name.trim()"]
    F --> G["return"]
~~~

When `name == null`, the program **still has a path** through `println` to `name.trim()`. A check only alters behavior if that branch takes an appropriate action, such as `return` or `throw`, or assigns a safe value to the variable before use.

### Step 3: Tracking Abstract Variable States

Instead of testing every possible `String` value, a data-flow analyzer can use a small abstract domain:

- **NULL**: definitely `null` on the path under consideration.
- **NON_NULL**: definitely non-`null`.
- **MAYBE_NULL**: may be `null` or non-`null`.

This is a simplification for learning; state domains and exact semantics vary by tool.

| Program Point | State of `name` | Reason |
| --- | --- | --- |
| Method entry | MAYBE_NULL | No contract or check guarantees non-`null`. |
| `name == null` true branch | NULL | Branch condition narrowed possibilities. |
| `name == null` false branch | NON_NULL | False branch rules out `null`. |
| After the two branches merge | MAYBE_NULL | Both paths reach here without modifying `name`. |
| At call `name.trim()` | MAYBE_NULL | A path exists where the receiver is `null`. |

Combining information at a branch merge point is commonly called **join/merge**. Real analyzers also compute states across loops, exceptions, and method calls; they may use abstract interpretation to iterate until states stabilize. Analysis still has bounds on precision and computational cost.

### Step 4: Applying Check Rules

An illustrative rule, given a placeholder ID `NULL_DEREFERENCE`, can be expressed as:

~~~text
At a call receiver.method(...):
    get the null state of receiver at the call site
    if the state includes the NULL possibility:
        emit a null dereference risk warning
        with call location and related path (if computed)
~~~

This is **illustrative rule pseudocode**, not an identifier or algorithm of a specific product. This rule requires value-analysis results; by contrast, a formatting or variable-naming rule may only need the AST and syntactic details.

### Step 5: Generating Diagnostics for the Developer

Example report normalized for readability:

~~~text
GreetingService.java:6  warning  NULL_DEREFERENCE
Possible call to name.trim() when name == null.
Feasible path: name == null -> println(...) -> name.trim().
Hint: exit the null branch or ensure a non-null value before calling trim().
~~~

A finding typically includes **location** (file, line, sometimes column), **rule/warning ID**, **message**, and **severity**. Depending on the tool, output may also include a path/trace, related data, confidence level, or remediation hints. Severity names and rule IDs depend on rule sets; do not treat the example above as verbatim output from a specific tool.

Fix the root cause by ensuring execution cannot continue with `name == null`:

~~~java
public final class GreetingService {
    public String greet(String name) {
        if (name == null) {
            throw new IllegalArgumentException("name must not be null");
        }
        return "Hello, " + name.trim();
    }
}
~~~

After `throw`, the `name == null` path ends; at `name.trim()`, `name` is guaranteed non-`null` along normal control flow. This is a genuine behavioral change, not merely silencing a warning.

## 3. Each Model Type Has Its Own Strengths

### AST and Semantic Information

The AST represents expression and statement structure; symbol/type tables reveal which declaration a name refers to. Tools can thereby spot suspicious code patterns, discouraged APIs, or formatting rules. However, inspecting the AST alone cannot always determine what value a variable holds on **each path**.

### CFG and Control Flow

The CFG clarifies possible execution orders, branches, loops, `return`, `throw`, and exception edges supported by the tool. It helps detect unreachable code, missing checks before use, and conditions that trigger bugs. A CFG alone shows paths, while variable states along each path generally require data-flow analysis.

### Data Flow, Calls, and Taint

Data-flow analysis tracks properties such as `nullness`, variable initialization, constant values, or closed resources. The call graph helps track effects across methods; its quality depends on resolving dynamic dispatch and external libraries.

**Taint analysis** is a form of tracking trusted vs. untrusted data flow:

- **Source**: where data considered untrusted enters, such as an HTTP parameter.
- **Propagation**: assignments, string concatenation, and parameter passing that keep data marked `tainted`.
- **Sink**: sensitive operations like SQL execution, OS commands, or HTML construction.
- **Sanitizer/mitigation**: operations recognized by the analyzer as making the data safe for use at the sink.

For example, suppose `username` comes from an HTTP request:

~~~java
String findName(Connection conn, String username) throws SQLException {
    String sql = "SELECT name FROM users WHERE username = '" + username + "'";
    try (Statement stmt = conn.createStatement();
         ResultSet rs = stmt.executeQuery(sql)) {
        return rs.next() ? rs.getString("name") : null;
    }
}
~~~

Here, input data is concatenated directly into a SQL string and passed to `executeQuery`. If configured to recognize external data sources and corresponding sinks, the tool can produce a finding for **SQL injection risk**. Simply seeing a method parameter is not enough for every tool to conclude automatically that the parameter came from HTTP.

The appropriate fix is a parameterized query separating data from SQL syntax:

~~~java
String findName(Connection conn, String username) throws SQLException {
    String sql = "SELECT name FROM users WHERE username = ?";
    try (PreparedStatement stmt = conn.prepareStatement(sql)) {
        stmt.setString(1, username);
        try (ResultSet rs = stmt.executeQuery()) {
            return rs.next() ? rs.getString("name") : null;
        }
    }
}
~~~

When reading security warnings, trace **source → propagation → sink** and inspect the actual mitigation. Do not assume every string check is a sanitizer: safety depends on the sink, data type, and how it is processed.

### Analysis on Bytecode

Some Java tools read `.class` or `.jar` bytecode instead of analyzing `.java` files directly. Bytecode contains instructions, type info, and references needed for many analyses, so it can still detect suspicious behavior. However, certain details about source expressions, comments, local variable names, or line numbers may be missing or altered depending on compiler flags and included metadata. Consequently, a bytecode warning maps back to source code with varying precision.

## 4. From Check Rules to a Useful Finding

A practical rule usually combines the following components:

| Component | Question to Ask |
| --- | --- |
| Inspection target | Which expression, method, type, or data flow does the rule apply to? |
| Preconditions | Which data types, APIs, annotations, or context must be present? |
| Trigger condition | Which syntax pattern or analysis state is suspicious? |
| Evidence | Which lines, branches, or sources/sinks explain the conclusion? |
| Severity and message | What is the impact, and what does the reader need to understand? |
| Remediation | What change removes the root cause, and how is it re-verified? |

Rules vary in complexity:

1. **Syntax-pattern-based**: e.g., detecting a statement/API form needing review.
2. **Symbol- and type-based**: distinguishing methods with the same name belonging to different types.
3. **CFG/state-based**: e.g., dereferencing a potentially `null` reference.
4. **Interprocedural data-flow-based**: e.g., external data passing through multiple functions to a dangerous sink.

The more context a rule requires, the better it can catch complex issues, but analysis cost can also rise. Tools typically bound analysis depth, use library models, or make approximations.

## 5. Reading Warnings Properly: From Report Back to Path

Do not rely solely on `warning`, `error` labels, or severity numbers. A finding is an **evidence-backed hypothesis supplied by the tool**, requiring verification against code and execution conditions:

1. **Identify location and rule:** read the flagged line, rule ID, and full description. The flagged line may be the **sink/failure site**, while the origin lies earlier.
2. **Reconstruct the path:** trace branches, assignments, and calls that can bring the dangerous state to the reported location.
3. **Verify contracts:** is the parameter guaranteed non-null? Does the data truly come from external input? Does the tool know the annotations, frameworks, and guard functions in use?
4. **Assess impact:** a feasible NPE on a common path differs from one occurring only under very rare assumptions; priority also depends on the runtime environment.
5. **Fix and re-run:** change behavior to eliminate the error path, adding tests where appropriate; confirm the finding clears without introducing new issues.

A **false positive** occurs when the tool warns, yet in actual context no bug exists. For example, a library contract guarantees `name` is always non-`null`, but the analyzer lacks that contract and still treats `name` as potentially `null`. Conversely, a **false negative** is a real bug the tool misses, such as failing to track data flow across reflection calls or unmodeled libraries.

Reduce false positives by clarifying contracts, configuring accurate source/sink models, supplying appropriate annotations, or scoping rules when justified. Only suppress warnings after verification and with a clear rationale; blanket suppression can hide real bugs. Nor should **zero findings** be interpreted as guaranteed program safety.

## 6. Where Do Analysis Results Go in the Java Workflow?

The same finding can appear as underlines in the **IDE**, in a **build** report, or on **CI**. The development team needs to agree on how reports are emitted, which severities fail the build, how new findings are triaged, and who owns fixing them. Tools focused on syntax rules, bytecode analyzers, and security-aware analyzers can produce different sets of findings on the same project.

A practical workflow is: **write code → run local analysis → inspect evidence and fix → re-run build/CI → track remaining findings**. Integrating into the workflow ensures warnings are seen at the right time; choosing build-failure thresholds and exceptions should rest on rule reliability and system risk levels.

## 7. Self-Check Comprehension

**Scenario A.** A method has `if (value == null) { log.warn("missing"); }` and then calls `value.length()`. Has the `if` ensured safety? **Not yet**: both the logging branch and the non-logging branch reach the call; at the join point, `value` can still be `null`.

**Scenario B.** A rule flags a user string reaching `Statement.executeQuery` via concatenation. What should you inspect before deciding? **The data source**, propagation through assignments/functions, the actual sink, and any parameterization or guards in place; the final message is just a starting point to trace the evidence.

**Scenario C.** A tool reports no errors on code using reflection. Can we conclude the code is safe? **No**: analysis coverage depends on models and the ability to track dynamic calls.

**Scenario D.** A warning appears on a `.java` file even though the tool analyzes `.class` files. Is that contradictory? **No**: tools can use bytecode metadata to map results back to source locations, though granularity depends on compilation info.

**Key takeaway:** Source code/bytecode provides input data; AST, CFG, and data-flow states provide the basis for reasoning; rules define the problems to look for; findings present conclusions with evidence so developers can verify and fix them.
