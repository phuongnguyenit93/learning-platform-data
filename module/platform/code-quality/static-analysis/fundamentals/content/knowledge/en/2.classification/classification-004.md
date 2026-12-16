# Local Rules and Multi-Location Reasoning Rules

In **static analysis of source code and bytecode**, not all warnings are produced the same way. Some rules only need to inspect a single expression, call, or syntactic structure. Others must trace values across multiple statements, control-flow branches, methods, or classes to determine whether a behavior can occur.

This is a **classification of static analysis rules by the scope of evidence required**. It helps learners understand why some warnings appear almost instantaneously in the IDE, some require analyzing the entire project, and why two tools can produce different results on the same Java snippet.

After this lesson, you will be able to:

- Distinguish a *local rule* from a *non-local/multi-location rule*.
- Recognize when a syntactic pattern suffices and when control flow, data flow, and call information are required.
- Read path-based warnings and verify evidence regarding `null`, resources, API contracts, or untrusted data.
- Anticipate performance, false-positive, and false-negative trade-offs when deploying Java tools in the IDE, build, and CI.

## 1. Classification by Scope of Evidence

A **rule** is a check defined by the tool. A **report location** is where the tool displays the warning. These two concepts are not synonymous: a rule can attach a warning to a single line while relying on evidence from dozens of lines and multiple other methods.

| Rule category | Evidence typically required | Examples | Common mechanisms |
| --- | --- | --- | --- |
| **Syntactically local** | One expression, statement, AST node, or small code region | Empty `catch`; comparing `String` contents with `==` | AST traversal, pattern matching, occasionally type checking |
| **Multi-location within one method** | Statements and branches at different points | Checking `null` yet still dereferencing; opening a resource then exiting early | Control-flow graph (CFG), data-flow analysis |
| **Across multiple methods or classes** | Values or contracts flowing through calls, fields, APIs | Request data passing through helper methods to an SQL statement | Call graph, function summaries, interprocedural analysis, taint analysis |
| **Project-wide** | Relationships across multiple packages, modules, dependencies, or configs | Cyclic dependencies between modules; architectural layering rules | Dependency graphs, symbol or architectural analysis |

The boundary is **not simply line count**. Two adjacent expressions can still require path reasoning; a single method call can involve a contract defined in another library. Moreover, this classification is **distinct** from classification by purpose (bug, security, style, maintainability) or by analysis target (source code, bytecode). A severe security flaw can originate from a local pattern; a simple maintainability issue may require inspecting the whole project.

## 2. Local Rules: Inspecting Structure or Expressions

Local rules typically impose conditions on a single syntax-tree node or a tight cluster of adjacent nodes. The tool reads an expression, statement shape, object type, or call signature and checks a known pattern. Some rules need type or symbol-table information; that alone does not turn them into data-flow analysis rules.

### Example 1: Comparing `String` by Reference

```java
static boolean isReady(String status) {
    return status == "READY"; // Compares object identity, not content.
}
```

In Java, `==` on two references checks whether they point to the **same object**. If business logic intends to compare string content, that comparison can return the wrong result for `new String("READY")`. This rule can be detected from the `==` operator and its `String`-typed operands, without necessarily tracing how `status` was created.

```java
static boolean isReady(String status) {
    return "READY".equals(status); // Also safe when status == null.
}
```

**Limitation:** `==` is not wrong in every context. It is appropriate when the intent is identity comparison, such as checking whether two variables refer to the same object; for `enum` values, `==` is standard. Therefore, a rule must consider types and intended usage rather than concluding solely from the `==` characters.

### Example 2: Empty `catch` Block

```java
try {
    Files.delete(path);
} catch (IOException ignored) {
}
```

A rule looking for a `catch` block with no statements can warn that an exception is being swallowed. This detection does not require proving all execution paths. However, with some APIs, a "not found" error is intentionally ignored per business rules; in that case, the developer should express intent clearly—typically by catching a narrower exception type or using a more appropriate API—rather than disabling the warning project-wide.

**Strengths of local rules:** small scan scope, low cost, usually fast feedback in the IDE, messages easily tied to a line, and relatively clear fixes. **Limitations:** a suspicious-looking pattern may not lead to an actual defect; rules blind to information elsewhere can produce false positives or miss complex transformations.

## 3. Rules Across Multiple Locations Within One Method

For these rules, a single line of code does not provide sufficient evidence. The tool must know what values a variable can hold at the point of use and **which execution paths can reach it**.

### Example 3: Checking `null` Without Exiting the Branch

```java
static int lengthOfTitle(String title) {
    if (title == null) {
        System.err.println("Missing title");
    }
    return title.trim().length();
}
```

The NPE warning appears at `title.trim()`, yet the evidence spans the `title == null` check, the fact that the branch **does not `return` or `throw`**, and the `trim()` call after the two branches merge.

```mermaid
flowchart TD
    A[Receive title] --> B{title == null?}
    B -- Yes --> C[Log error]
    B -- No --> D[Call title.trim]
    C --> D
    D --> E[Possible NPE if title is null]
```

The tool uses a **control-flow graph (CFG)** to find paths and **nullability** information to determine that `title` may be null at the call. If business requirements treat `null` as an empty title:

```java
static int lengthOfTitle(String title) {
    if (title == null) {
        return 0;
    }
    return title.trim().length();
}
```

After branching, the path reaching `trim()` only retains cases where `title != null` (assuming no other complex mutations to the value). The fix must follow the business contract: some systems need to throw `IllegalArgumentException` instead of returning `0`.

### Example 4: Early Exit Leaking a Resource

```java
static int firstByte(Path path, boolean skip) throws IOException {
    InputStream input = Files.newInputStream(path);
    if (skip) {
        return -1; // Exit path that does not close input.
    }
    int result = input.read();
    input.close();
    return result;
}
```

Even when `skip == false`, `input.read()` can throw `IOException` and bypass `close()`. To detect this completely, the rule must link open, use, and close locations as well as exception edges in the CFG. Merely searching for `input.close()` is not enough to prove all paths close the resource.

```java
static int firstByte(Path path, boolean skip) throws IOException {
    try (InputStream input = Files.newInputStream(path)) {
        if (skip) {
            return -1;
        }
        return input.read();
    }
}
```

`try-with-resources` expresses resource lifetimes much more clearly. Resource rules must also understand **ownership transfer**: if a method returns a stream to a caller under a contract that the caller closes it, not closing it inside the creator method may be intentional and correct.

### Example 5: Values Assigned Across Multiple Branches

```java
static int average(int total, boolean emptyMode) {
    int count = 10;
    if (emptyMode) {
        count = 0;
    }
    return total / count; // Path exists with division by zero.
}
```

A rule with **reaching definitions** or **constant propagation** analysis can see that `count` receives `10` or `0` depending on the branch, and `0` still reaches the division. The `return` line does not by itself show the value can be `0`; assignment sites and use sites must be linked.

One way to handle this is to clarify the contract for `emptyMode`:

```java
static int average(int total, boolean emptyMode) {
    if (emptyMode) {
        throw new IllegalStateException("Cannot compute average with no elements");
    }
    return total / 10;
}
```

In real programs, division-by-zero patterns can flow through multiple calculations, arrays, fields, or method call results. That is why data-flow analysis is essential for many correctness rules.

## 4. Rules Across Multiple Methods: Tracing Data and Contracts

When a data source and its point of use live in two different methods, the tool must understand propagation **across calls** (*interprocedural analysis*). Some analyzers build a *call graph*, use *function summaries*, library models, and interprocedural data-flow analysis.

### Example 6: Data from an HTTP Request Reaching SQL

```java
// Assume HttpServletRequest and JDBC classes are imported.
static void handle(HttpServletRequest request, Connection connection)
        throws SQLException {
    String email = request.getParameter("email"); // Untrusted source.
    findByEmail(connection, email);             // Passed to another method.
}

static void findByEmail(Connection connection, String email)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE email = '" + email + "'";
    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        while (rows.next()) {
            System.out.println(rows.getLong("id"));
        }
    }
}
```

An SQL injection warning is substantiated by an evidence chain spanning multiple locations:

```mermaid
flowchart LR
    A[request.getParameter: source] --> B[Variable email in handle]
    B --> C[Argument to findByEmail]
    C --> D[Parameter email in callee]
    D --> E[SQL string concatenation]
    E --> F[executeQuery: sink]
```

This is an example of **taint analysis**: a *source* supplies untrusted data; the data is passed/transformed (*propagation*); the sensitive point of use is the *sink*. A rule inspecting only `executeQuery(sql)` cannot tell whether `sql` was built from a request. A rule searching only for SQL string concatenation can flag a suspicious pattern, but cannot prove the data source in that specific code.

The appropriate fix is parameterizing the value:

```java
static void findByEmail(Connection connection, String email)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE email = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, email);
        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

A tool with an accurate JDBC model can treat binding values via `PreparedStatement.setString` as a safe usage path for **parameter values**. This does not allow arbitrarily concatenating table or column names: dynamic SQL identifiers still need restriction via an allowlist. The tool must accurately recognize APIs and how data flows through libraries for results to be reliable.

### Example 7: Return Contracts Across Calls

```java
static String findNickname(Map<String, String> users, String id) {
    return users.get(id); // Map.get may return null if the key is absent.
}

static int nicknameLength(Map<String, String> users, String id) {
    return findNickname(users, id).length(); // Possible NPE.
}
```

The latent bug lies at `.length()`, while the triggering condition originates from `Map.get` in another method. An analyzer can detect this by stepping into `findNickname`'s body, using a "result may be null" summary, or reading a declared nullability contract. **It is not strictly necessary to analyze the entire callee body** if a sufficiently strong and reliable contract is available.

Example fix when a missing key must return `0`:

```java
static int nicknameLength(Map<String, String> users, String id) {
    String nickname = findNickname(users, id);
    return nickname == null ? 0 : nickname.length();
}
```

In large projects, `findNickname` might reside in a library without source code. In that case, annotations, bytecode, contract stubs, and API models help the tool reason; lacking them can cause warnings to disappear or become less accurate. Annotations like `@Nullable` are only helpful if the checker in use **actually understands** and enforces their conventions.

## 5. Techniques Enabling Multi-Location Reasoning

How "local" a rule is relates to how much information the analyzer must construct. The following table helps when reading tool documentation and understanding why one rule takes longer than another.

| Technique | What information does it provide? | Which rules does it suit? |
| --- | --- | --- |
| AST and syntactic patterns | Shape of expressions, statements, calls | Empty `catch`, wrong comparison patterns, hard-to-maintain structures |
| Type/symbol resolution | Actual type of expressions, referenced declarations | Distinguishing `String ==` from `enum ==`, API checks |
| CFG | Branches, loops, exception edges, reachability of a statement | Branch-dependent null dereference, unreachable code, resource leaks |
| Dataflow | Value states at program points | Possibly null values, possibly `0`, closed vs. open resources |
| *Abstract interpretation* | Structured approximation of possible state sets | Nullability domains, numeric intervals, resource states |
| Call graph and interprocedural analysis | Caller/callee relationships, values passed across methods | Return contracts, cross-method taint, cross-class bugs |
| Taint analysis | Data sources, propagation, sensitive sinks | SQL injection, some forms of XSS, command injection |

### Illustrating Abstract Interpretation with Null States

Since analyzing every concrete input string is impractical, an analyzer can represent variable states using abstract values:

| Abstract value | Meaning |
| --- | --- |
| `NULL` | Value is known to be null on the path under consideration |
| `NON_NULL` | Value is known to be non-null |
| `MAYBE_NULL` | Both a null path and a non-null path exist, or information is insufficient |

When merging two paths, the **join** operation combines information: `NULL ⊔ NON_NULL = MAYBE_NULL`. This is a minimal illustrative model; each engine has its own state domain and transfer rules.

```java
static int normalizedLength(String text) {
    if (text == null) {
        text = "";
    }
    return text.length();
}
```

Before the `if`, `text` may be in the `MAYBE_NULL` state. In the `text == null` branch, after assigning `text = ""`, the state becomes `NON_NULL`; in the other branch, `text` is also `NON_NULL`. After the two branches merge, a tool capable of flow tracking will conclude the `length()` call is null-safe.

By contrast, in the `lengthOfTitle` example, the null branch only logs a message, so at the merge point `MAYBE_NULL` still has to be considered.

### Sensitivities Change the Outcome

- **Path-sensitive:** distinguishes conditions along different paths; reduces false alarms when one branch already checked a value. Path-insensitive analyses may merge states earlier.
- **Context-sensitive:** distinguishes calling contexts for the same method; helps handle cases where one caller passes a safe value while another passes untrusted data.
- **Field-sensitive:** distinguishes individual object fields rather than collapsing all fields into one state; useful when one field is initialized while another is not.
- **Alias-aware:** tracks multiple variables/references pointing to the same object; important for state mutations through helpers, collections, and mutable structures.

These choices create trade-offs between **precision, runtime, and memory**. Not every tool enables all of them, and even within a single tool, different rules may use different engines. Even having a CFG or call graph does not guarantee full modeling of reflection, native code, dynamic dispatch, concurrency, or external libraries.

## 6. When Is a Warning Trustworthy? False Positives and False Negatives

When reading messages, separate the **matched pattern** from the **evidence for a real defect**.

### Scenario A: A Local Warning May Be Intentional

```java
if (current == cached) {
    // Goal is to know whether two references point to the exact same object.
}
```

A rule banning `==` on all objects will produce false positives. A good rule should constrain by type or intent; reviewers must check the contract rather than mechanically applying a suggested fix.

### Scenario B: Protection Lives in Another Method

```java
static String requirePresent(String input) {
    return Objects.requireNonNull(input);
}

static int length(String input) {
    String checked = requirePresent(input);
    return checked.length();
}
```

If the engine does not understand `Objects.requireNonNull`'s contract or does not propagate that information through `requirePresent`, it may emit a **false positive** claiming `checked` can be null. A checker with an accurate contract model understands that if `requirePresent` returns normally, its result is non-null.

### Scenario C: The Bug Lies Outside Modeling Scope

If HTTP data passes through reflection, an external library, or a callback that the tool does not track before reaching `executeQuery`, a scanner limited to individual methods may **miss** (false negative) the dangerous flow. Zero warnings do not mean safety, and a warning is only the starting point for verifying actual conditions.

When triaging a finding, ask: (1) what is the initial source or condition, (2) is there an execution path to the reported location, (3) where is the data transformed or validated, (4) does the API contract confirm the tool's assumption, and (5) can you prove the fix eliminates the risk?

## 7. Reading Reports and Integrating Rule Groups into a Java Workflow

For local rules, warnings typically point directly to the offending expression or statement. For multi-location rules, a quality report can display **source → propagation → sink**, the branch leading to a dereference, or the open → use → exit sequence without closing a resource. Some tools only show the final location and a description; in that case, trace variables/calls manually or use IDE navigation.

A handling process applicable to both groups:

1. **Read the rule ID and description:** distinguish style, maintainability, bug, or security checks; severity and confidence are two separate dimensions.
2. **Determine the scope of evidence:** is it just a structure on one line, multiple lines inside a method, or a cross-method call chain? Do not read only the underlined line.
3. **Verify against contracts and inputs:** check nullability, data sources, types, ownership, exception branches; construct a concrete reproducible scenario when appropriate.
4. **Fix the root cause:** fix the comparison, add an early exit, use `try-with-resources`, constrain inputs, or parameterize SQL as appropriate.
5. **Re-run and keep a record:** use tests to verify behavior, re-analyze with the same configuration; suppress locally only with evidence of a false positive and document the reason clearly.

| Execution stage | Local rules | Multi-location reasoning rules |
| --- | --- | --- |
| **IDE** | Usually suitable for continuous execution, giving feedback per keystroke/edit | Can use intraprocedural analysis or run on demand; large interprocedural scans may be slow |
| **Build** | Centralized checking with shared configuration | Collects bytecode, dependency info, contracts, or broader analysis when supported by the tool |
| **CI / pull request** | Catches new defects and code conventions | Runs scans with full project context, prioritizing severe issues and sensitive data paths |

For instance, `mvn -B verify` or `./gradlew check` **only runs the analyzers configured and bound to the lifecycle/task graph**. You cannot assume a default build command automatically runs Checkstyle, PMD, SpotBugs, Error Prone, NullAway, or a taint analysis system. Each tool has a different analysis scope; check documentation and verify the project's actual configuration.

For legacy code with many existing warnings, a team can establish a baseline, block **new issues** that are high-confidence and high-impact, and address the backlog systematically. Do not adopt a blanket "every warning blocks merge" policy without considering false positives, runtime cost, and actionability. In particular, a "zero warnings" result does not replace testing, code review, or security assessment.

## 8. Exercises on Identifying Reasoning Scope

For each scenario, identify the minimum information required to reach a well-grounded conclusion.

**Exercise 1.** A method has `catch (Exception e) {}`. A tool warns about an empty `catch`. What type of rule is this? Can you always conclude the program is wrong?

**Exercise 2.** Inside a method, `int denominator = 1;`, then one branch assigns `denominator = 0;`, and at the end there is `result / denominator`. What analysis is needed?

**Exercise 3.** `request.getParameter("name")` is in a controller, passed through two services, and finally concatenated into an SQL string. What analysis is needed to determine this path?

**Exercise 4.** A method calls a helper that checks for null and always throws if null; the next line dereferences the value. The tool still reports a null bug. What information might be missing?

**Exercise 5.** A warning is displayed on a single line `executeQuery(sql)`. Does that prove it is a local rule?

### Suggested Answers

1. **Local rule:** detectable on the AST of `catch`. You cannot assume it is definitely a bug; check the intent for ignoring the exception and the business contract.
2. **Multi-location within-method rule:** needs to track assignments and paths to the division, typically via a CFG combined with dataflow/constant propagation.
3. **Interprocedural rule:** needs to connect the source, arguments/parameters across calls, SQL concatenation, and the sink; taint analysis with accurate API models is one approach.
4. **Contract information and interprocedural reasoning:** the checker may not know that the helper always returns a non-null value upon normal completion.
5. **No:** the reported location may be the final sink of a data path spanning many methods. You must inspect the evidence and the rule's algorithm.

## 9. Takeaways When Evaluating a Static Analysis Rule

- Classify by **scope of evidence**, not by the number of underlined lines or severity.
- Local rules mainly recognize structure; multi-location rules require models of control flow, data flow, contracts, or calls.
- Intraprocedural and interprocedural analysis are two different extension levels; never assume a tool supports both for every rule.
- When branches, exceptions, aliases, libraries, or frameworks are involved, check the analysis model's assumptions and limitations.
- Use warnings to locate verifiable root causes, fix behavior, and re-run the tool; avoid silencing warnings via changes that break contracts.

**Conclusion:** Local rules provide fast feedback and are easy to explain; multi-location reasoning rules can uncover harder-to-see risks, but require more information and involve more trade-offs. Understanding the path from **evidence → conclusion → warning location** helps you use Java static analysis tools effectively in the IDE, build, and CI.
