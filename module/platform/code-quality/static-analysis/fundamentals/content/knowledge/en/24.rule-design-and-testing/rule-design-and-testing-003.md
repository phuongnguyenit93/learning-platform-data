# Choosing Between Text, AST, Types, CFG, or Data Flow for Checking

## 1. A Good Rule Starts with the Right Question

When building a static analysis rule for Java, the first choice is not writing a regex, traversing an AST, or running a solver. You need to determine **what must be detected**, **what evidence suffices to conclude**, and **which cases must not be falsely reported**. A rule checking forbidden API calls might only need method name resolution; a rule detecting `null` dereferences needs control flow and data state; a rule finding SQL injection usually needs to track data from source to sink across multiple methods.

Choosing too weak a representation layer can produce **false positives** and **false negatives**. Choosing too heavy a layer increases cost, implementation complexity, and the risk of hard-to-maintain rules. The goal is **the simplest layer still sufficient to prove the property the rule commits to**, with assumptions and limitations clearly stated.

The lesson **Choosing Between Text, AST, Types, CFG, or Data Flow for Checking** belongs to the **Rule Design and Testing** chapter in the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. It connects Java source/bytecode representations with **lexical analysis, AST, symbol/type resolution, control-flow graph (CFG), data flow, taint analysis, abstract interpretation, and interprocedural analysis**; it also shows how to design tests so rules are trustworthy when running in the IDE, build, and CI.

After this lesson, you will be able to:

- State a rule as a **checking contract** with scope, conditions, outcomes, and assumptions.
- Choose appropriately among **text/tokens, AST, symbols/types, CFG, intraprocedural data flow, and interprocedural data flow**.
- Explain why matching method names is not enough to identify an API, why a syntactic branch does not mean it can execute, and why a source does not necessarily reach a sink.
- Construct Java examples showing the costs and benefits of moving up representation layers.
- Design positive/negative/boundary tests, evaluate FP/FN, and control rule performance.

> **Design principle:** there is no single best representation layer for every rule. Only pick a layer sufficient for the property to be checked; if assumptions or approximate models must be used, make that explicit in diagnostics and tests.

## 2. Before Choosing a Technique, Define the Property to Check

A rule should have a concise, verifiable description rather than a vague idea like “find dangerous code.” Answer these questions:

| Component | Question | SQL Injection Rule Example |
| --- | --- | --- |
| **Property** | What is considered a violation? | Untrusted data affects SQL syntax at an execution API. |
| **Scope** | What units are inspected? | Methods, modules, projects, configured entry points. |
| **Trigger** | What initial evidence activates the rule? | A JDBC call receiving SQL text. |
| **Context** | What must be understood to conclude? | Source, propagation, sanitizer, path, and sink. |
| **Exclusions** | Which cases are outside the rule? | Values entering only a `PreparedStatement` placeholder. |
| **Diagnostic** | What does the reader need to know? | Source, flow path, sink, assumptions, and remediation. |
| **Limitations** | Which cases are not modeled? | Unresolved reflection targets, native code, out-of-scope plugins. |

### 2.1. Defining a Rule with a Conditional Statement

Example:

> Report when a value from a source considered untrusted can flow to the SQL-text parameter of a sink on a feasible path without context-appropriate SQL parameterization/validation.

This sentence specifies **source, propagation, sink, path feasibility, and sanitizer semantics**. It cannot be properly implemented by searching for the string `executeQuery` alone, because the method may receive constant SQL, parameterized data, or unreachable code.

A simpler rule example:

> Report when application code calls `Thread.sleep(long)` inside a method marked as a synchronous request handler, per project policy.

This rule may only need **type/symbol resolution** to confirm the method is genuinely the `java.lang.Thread.sleep(long)` API; it does not need whole-program data flow if the policy only checks for the presence of the call in methods with an identified annotation/entry point.

### 2.2. Distinguishing Pattern Rules from Property-Proving Rules

- **Pattern rule:** detects notable structures, e.g., calling a deprecated API or using `==` to compare two `String`s.
- **Property rule:** reasons about a property that can be violated, e.g., receiver may be `null` at a dereference or taint can reach an SQL sink.
- **Policy rule:** checks rules set by the organization, e.g., new packages must not depend on forbidden internal modules.

A pattern rule can be accurate by definition even if it is not a bug in every context. Clearly state whether the rule reports a **pattern needing review**, a **contract violation**, or a **runtime risk**. Severity and fix guidance should match the conclusion type.

## 3. Map of Representation Layers

```mermaid
flowchart TD
    A["Source text / classfile"] --> B["Text and lexical tokens"]
    B --> C["AST: syntactic structure"]
    C --> D["Symbols and types: binding, overload, API"]
    D --> E["CFG: branches, loops, exceptional edges"]
    E --> F["Data flow / abstract states"]
    F --> G["Interprocedural flow / call graph / summaries"]
    G --> H["Rule conclusion + diagnostic + confidence"]
    B -. "simple token rule" .-> H
    C -. "structural rule" .-> H
    D -. "API/type rule" .-> H
    E -. "reachability/path rule" .-> H
    F -. "nullness/taint rule" .-> H
```

These layers are not a rigid pipeline forcing every rule from top to bottom. A text rule may finish at the token layer; an AST rule may not need a CFG; a bytecode rule may use call graphs and summaries without source ASTs.

| Layer | Information Available | Suitable Example Questions |
| --- | --- | --- |
| **Text** | Characters, lines, positions, patterns. | Does it contain a forbidden directive or marker? |
| **Tokens** | Keywords, identifiers, literals, operators. | Is there an `==` token in an expression? |
| **AST** | Expression, statement, declaration structure. | Under what condition is `==` comparing two expressions? |
| **Symbols/types** | Binding, overloads, static types, subtypes, APIs. | Is the call really `Thread.sleep` or a custom method? |
| **CFG** | Control edges, branches, loops, exceptions. | Is the statement reachable? Does a guard protect the dereference? |
| **Data flow** | Values/taint/nullness propagating across statements. | Which data can reach this call? |
| **Interprocedural analysis** | Caller/callee relations, heap, and summaries. | Does input from a controller reach a sink in a repository? |
| **Semantic/constraint reasoning** | Path conditions, invariants, solver facts. | Do two conditions contradict? Is there a failing witness? |

### 3.1. Higher Layers Do Not Automatically Mean More Accurate Conclusions

ASTs understand structure but do not know overloads without a symbol solver. CFGs build branches but do not know input values. Data flow tracks taint but can use a wrong sanitizer model. Interprocedural analysis can add spurious targets if the call graph is overly broad. **Accuracy depends on model quality and assumptions**, not just representation layer complexity.

### 3.2. A Rule Can Combine Multiple Layers

A rule detecting `String` comparison via `==` typically needs:

1. AST to recognize the binary equality expression.
2. Symbol/type resolution to determine whether both operands have reference type `String` (or subtypes/compatible types per policy).
3. Optionally data-flow/constant reasoning to distinguish special cases or support safe autofixes.

A full call graph is unnecessary just to detect that pattern. Conversely, a taint rule can use AST/types to identify JDBC sinks, and then CFG/data flow to prove the propagation path.

## 4. Text and Token Layers: Fast, but Only Suitable for Narrow Patterns

### 4.1. When Is Text Search Sufficient?

If a policy checks for a **text marker** in configuration files or forbids a directive specified as an exact string, text search may suffice. For example, finding `TODO(SECURITY):` in source to produce a checklist of items to address. This is not Java semantic reasoning; the primary goal is string matching.

```java
// TODO(SECURITY): confirm policy before release.
static void load() { }
```

A marker-finding rule does not need ASTs, types, or CFGs. However, if the goal is finding **dangerous API calls**, regex on source easily misfires because names can appear in comments, string literals, import aliases, or custom-defined methods.

### 4.2. False Positives of API Regexes

```java
class Example {
    // No Thread.sleep call here.
    String note = "Thread.sleep(1000)";

    void sleep() {
        my.package.Thread.sleep(1000);
    }
}
```

A regex looking for `Thread.sleep(` can flag comments/strings or calls to a custom class. If the rule commits to detecting the **real JDK API**, text matching is insufficient.

### 4.3. Tokens Are Better Than Text but Still Lack Binding

A lexer skips whitespace/comments according to language rules and distinguishes keywords, identifiers, literals, and operators. This avoids matching text inside comments/strings. Still, the tokens `sleep`, a dot, and parentheses do not tell **which class defines the method**; `Thread.sleep` might not be `java.lang.Thread.sleep` without symbol resolution.

### 4.4. Costs and Limitations

| Strengths | Limitations |
| --- | --- |
| Very fast, simple to implement. | Does not understand binding, types, control flow, or taint. |
| Works across many text and config files. | Easily flags comments/strings or misses equivalent forms. |
| Useful for policy markers and migration checklists. | Should not claim to detect runtime bugs from raw strings alone. |

**Decision:** choose text/tokens when the rule is properly defined by the presence of a pattern. If it must answer “is this that API method?” or “does this execute?”, move up to AST/types/CFG accordingly.

## 5. AST: Choose When Syntactic Structure Matters

An **Abstract Syntax Tree (AST)** represents source as nodes following language structure: classes, methods, calls, assignments, conditionals, loops, lambdas, annotations, expressions. The AST lets a rule distinguish **an actual method call** from character sequences inside comments/strings; it also shows which return, condition, assignment, or argument contains an expression.

### 5.1. Example: Finding `System.exit` Calls

```java
class Shutdown {
    void stopProcess() {
        System.exit(1);
    }

    String documentation() {
        return "Do not call System.exit in a library";
    }
}
```

An AST rule can search for a **method invocation expression** rather than the string `System.exit`. That eliminates false positives from string literals. Still, if the AST only compares qualifier and method names (`System.exit`), it might still not know whether it is `java.lang.System.exit(int)` or a custom `System` class in the current package.

### 5.2. AST Nodes Need Sufficient Context

When a rule looks for `==` on `String`, it should not just match `BinaryExpression(==)`. It must read both operands, parent context, expression types, whether `==` compares primitives after unboxing, and node position. ASTs can help distinguish:

```java
String a = "x";
String b = new String("x");
boolean same = a == b;       // Identity comparison, usually not content comparison.

int left = 1;
int right = 1;
boolean equal = left == right; // Primitive value comparison.
```

Both expressions share the `==` token, yet a rule must warn **only on `String` reference cases**, not every equality operator.

### 5.3. AST Does Not Understand Runtime Semantics on Its Own

The AST can see `if (x != null)`, but knowing whether a dereference on a later line is protected requires **control paths and the state of `x`**. The AST can see `repository.save(x)`, but knowing whether `x` reaches an SQL sink requires tracking data flow. AST is a good foundation for identifying **structure**, not a replacement for CFG/data-flow.

### 5.4. Which Rules Suit AST?

- Forbidding syntactic constructs, e.g., `synchronized` in a certain class category.
- Finding overly broad `catch (Exception)` or empty catch blocks.
- Finding `new String(...)` for style/performance goals.
- Finding `==`/`!=` on expressions of specific reference types (when type info is available).
- Checking annotations or modifiers on methods/classes.
- Identifying API calls inside specific annotation/statement/argument structures.

### 5.5. Syntax Versions and Parser Errors

If a project uses a newer language level than the parser, the AST may fail to build cleanly for `record`, pattern matching, switch expressions, text blocks, or new constructs. A rule reporting **0 findings** after the parser skips a file is not a safe result. Preserve `parse error`/`unsupported syntax` status and test positive fixtures at the right source level.

## 6. Symbol and Type Resolution: When Names Alone Do Not Identify an API

Many rules that seem to need only AST actually require **symbol resolution**: determining which declaration an identifier/method/field refers to; and **type resolution**: knowing static types of receivers, arguments, and returns. This step distinguishes same-named calls from a specific API.

### 6.1. Two Methods with the Same Name but Different Owners

```java
class AppThread {
    static void sleep(long millis) {
        System.out.println("application sleep: " + millis);
    }
}

class Worker {
    void pause() throws InterruptedException {
        AppThread.sleep(100);
        Thread.sleep(100);
    }
}
```

A rule forbidding `java.lang.Thread.sleep(long)` must not report `AppThread.sleep(100)`. The AST confirms there is a method invocation, but **resolved owner + descriptor** is needed to tell the two apart. Matching only the name `sleep` easily causes false positives.

### 6.2. Overload Resolution Changes Meaning

```java
class Converter {
    String convert(Object value) { return "object"; }
    String convert(String value) { return "text"; }
}

static String run(Converter converter, String value) {
    return converter.convert(value);
}
```

With static type `String`, Java selects overload `convert(String)`. A rule needing to detect calls to `convert(Object)` cannot rely on method name; it must know the **compile-time binding** after overload resolution. Generics, type erasure, bridge methods, varargs, autoboxing, and inheritance can complicate binding further.

### 6.3. Type-Based Policies and Subtypes

If policy forbids `java.sql.Statement.executeQuery(String)`, decide whether the rule includes:

- The method declared directly on `Statement`.
- Implementation classes implementing that interface.
- Wrappers/proxies with a different API that forward down to `Statement`.
- A method with the same name/descriptor on a custom interface.

This is a decision about **API identity and semantic sink models**. A simple rule may match exact symbol `Statement.executeQuery(String)`; a security rule needs to follow **propagation through wrappers/proxies** to catch indirect calls.

### 6.4. Static Types and Runtime Types Are Not the Same

```java
interface Source { String read(); }

class SafeSource implements Source {
    public String read() { return "ok"; }
}

class NullableSource implements Source {
    public String read() { return null; }
}

static int size(Source source) {
    return source.read().length();
}
```

At the call site, the static type is `Source`; the runtime object could be one of several implementations. Type resolution tells which interface method is invoked, but concluding nullness requires knowing the **target set and return contracts** of implementations that can execute. Do not treat `Source.read()` as NonNull merely because one implementation returns a string constant.

### 6.5. When Is Type Resolution Enough?

| Rule | Type/symbol enough? | Why |
| --- | --- | --- |
| Forbid `System.exit(int)` calls | Usually enough to identify the API; may need scope/entry points for policy. | Property is a specific API call. |
| Forbid `==` on two `String`s | Usually enough for pattern/type rule. | No need to infer method-wide data flow. |
| Detect methods returning `null` that may be dereferenced | Not enough. | Needs return summaries and caller/data flow. |
| Detect HTTP input reaching JDBC sink | Not enough. | Needs source/propagation/path/sink. |
| Forbid dependency from module A to B | May need module/dependency graph more than single AST. | Relationship spans compilation units. |

## 7. CFG: Choose When Reachability and Control Branches Decide the Conclusion

A **Control-Flow Graph (CFG)** represents basic blocks and control transfer edges. A CFG is necessary when the rule must know whether a statement **can execute**, whether a guard protects an operation, or whether a path condition can occur.

### 7.1. Syntactic Presence Does Not Mean a Path Is Feasible

```java
static void unreachable() {
    if (false) {
        dangerousOperation();
    }
}
```

The AST will certainly find the call expression `dangerousOperation()`. However, if the rule only wants to report **executable calls**, CFG/constant propagation can prove the branch unreachable. A rule checking “this API name is forbidden in source” might still report even if unreachable — because its policy is **forbidding presence**, not runtime reachability. Define the property before choosing CFG.

### 7.2. Null Guards Are Path Relationships

```java
static int safeLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}

static int unsafeLength(String value) {
    if (value == null) {
        System.out.println("missing");
    }
    return value.length();
}
```

Both methods have `if (value == null)`, yet the second method **does not exit the null path**. A rule relying on “there is a null guard in the method” would be wrong. The CFG shows `safeLength` reaches the dereference only through the `value != null` branch, whereas `unsafeLength` has a path from the null branch to the dereference.

### 7.3. Path Conditions and Feasibility

```java
static int impossible(int x) {
    if (x > 0) {
        if (x < 0) {
            return 1 / x;
        }
    }
    return 0;
}
```

The path to division has condition `x > 0 ∧ x < 0`, contradictory for the same unreassigned `int` variable. The CFG shows a structural path exists, but **path feasibility** needs condition/constant domain reasoning to conclude that the path is `UNSAT`.

### 7.4. Exceptional Control Flow Is Also Part of the CFG

```java
static String load(String key) {
    try {
        return key.trim();
    } catch (RuntimeException ex) {
        return "fallback";
    }
}
```

If `key == null`, `trim()` throws NPE; the `catch` branch handles it and the method returns `"fallback"`. A rule checking “does an NPE occur” differs from one checking “does an NPE escape the API and fail the caller.” A CFG with only normal edges that drops exceptional edges can misanalyze the contract. **Exception-catching conditions and exit paths** must match the property.

### 7.5. Loops and Fixed Points

```java
static int firstPositive(int[] values) {
    for (int value : values) {
        if (value > 0) return value;
    }
    return 0;
}
```

The CFG contains a back edge for the loop. A rule analyzing assigned/initialized variables or taint across iterations needs **fixed-point iteration** or an appropriate approximation. Visiting each statement exactly once is insufficient to infer state across iterations.

### 7.6. When CFG Suffices vs. When Data Flow Is Needed

A CFG can suffice for rules about **unreachable statements**, empty branches, non-terminating paths, or exception structure. Yet to know whether `value` can be null at a node, **abstract states/data-flow facts** must be attached to the CFG. The CFG describes **where execution can go**; data flow describes **what data/state can travel along it**.

## 8. Intraprocedural Data Flow: Choose When Value State Decides the Bug

**Data-flow analysis** attaches information about values/abstract states to CFG points. In Java, common domains include **nullness**, constants, numeric ranges, taint, resource state (open/closed), locks, ownership, or variable initialization.

### 8.1. Nullness: Tracking State Across Assignments and Branches

```java
static int size(String input, boolean useFallback) {
    String value = input;
    if (value == null && useFallback) {
        value = "";
    }
    return value.length();
}
```

At the dereference point, the rule must combine two branches:

- If `input == null && useFallback`, `value` is assigned the empty string.
- If the condition fails, either `input != null` or `useFallback == false`; the latter case with `input == null` still leaves `value == null`.

Thus `value.length()` can throw NPE when `input == null` and `useFallback == false`. Looking only for an assignment `value = ""` or a null check in the method is not enough; **per-path state propagation** is needed.

### 8.2. Constant Propagation and Range Analysis

```java
static int at(int[] values, int index) {
    if (values == null) return 0;
    if (index < 0 || index >= values.length) return 0;
    return values[index];
}
```

An array-index safety rule must track:

- `values != null` at the `values.length` dereference.
- The range of `index` on paths to `values[index]`.
- Whether `values` or `index` is mutated between guard and access.

The CFG supplies paths; the data-flow/range domain supplies `0 <= index < values.length`. An AST rule seeing only an array access cannot prove the access is guarded.

### 8.3. Taint: Where Does Data Come From and Go To?

A taint rule typically models:

| Concept | Role | Java/Web Example |
| --- | --- | --- |
| **Source** | Point where untrusted/sensitive data enters. | HTTP parameter, message payload, file upload. |
| **Propagator** | Method/expression passing or transforming data. | Assignment, string concatenation, builder, DTO mapper. |
| **Sanitizer/validator** | Transformation with a safety contract in a specific context. | Allowlist for column name; parameter binding for SQL values. |
| **Sink** | Point where data is used in a sensitive operation. | SQL execution, command execution, HTML output, path access. |
| **Path condition** | Condition for the source-to-sink path to occur. | Feature flag, branch, authorization guard. |

### 8.4. An Intraprocedural Source → Propagation → Sink Example

```java
static void search(java.sql.Statement statement, String requestName)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = '" + requestName + "'";
    statement.executeQuery(sql);
}
```

If the threat model marks `requestName` as an untrusted source, the analyzer can track assignment/concatenation to the `executeQuery` argument. This is **intraprocedural taint flow**; an interprocedural call graph is not yet required if both source and sink reside in the same method.

### 8.5. Taint Does Not Mean Every String Is Dangerous

```java
static void search(java.sql.PreparedStatement statement, String requestName)
        throws java.sql.SQLException {
    statement.setString(1, requestName);
    statement.executeQuery();
}
```

If `statement` was prepared with an SQL template having fixed placeholders, `requestName` enters as a **parameter value**, not concatenated into SQL syntax. The rule must understand **JDBC API semantics**, not just find a source and any SQL call in the same method. Calling `setString` alone is not enough to prove the statement was properly prepared; the model needs to track the statement object and template if the rule commits to accurate conclusions.

### 8.6. Data-Flow Domains Must Fit the Property

| Property | Domain/Info Usually Needed | Insufficient If Using Only |
| --- | --- | --- |
| May be null | Nullness + CFG + alias/assignment | Text search `if (x == null)`. |
| Possible division by zero | Constant/range + CFG | AST finding `/`. |
| SQL injection | Taint + SQL context + JDBC models | AST finding `executeQuery`. |
| Resource leak | Resource state + exceptional flow + ownership | Text finding `close()`. |
| Sensitive data logged | Taint/classification + logging sinks | Tokens finding `logger`. |

## 9. Interprocedural Analysis: When Source, Propagator, and Sink Span Methods

A data-flow rule often needs **call graph, method summaries, and context** when data crosses method boundaries. State clearly which modules/projects are analyzed and how unknown calls are handled.

### 9.1. From Controller to Repository

```java
class SearchController {
    void handle(String httpName, SearchService service) {
        service.search(httpName);
    }
}

class SearchService {
    void search(String name) {
        SearchRepository.query(name);
    }
}

class SearchRepository {
    static void query(String value) {
        String sql = "SELECT id FROM users WHERE name = '" + value + "'";
        execute(sql);
    }

    static void execute(String sql) {
        // Suppose the JDBC execution call is here.
    }
}
```

To report source-to-sink, the analyzer must connect:

```text
HTTP source: SearchController.handle(httpName)
  -> call: SearchService.search(name)
  -> call: SearchRepository.query(value)
  -> concat: SQL text
  -> call: SearchRepository.execute(sql)
  -> JDBC sink (if modeled)
```

If `execute` is a wrapper around JDBC, the rule needs a **summary/model** of the wrapper to know it actually invokes a sink. If the wrapper merely logs the string or sends it through a different API, the conclusion differs. The method name `execute` alone is not enough to assert SQL execution.

### 9.2. Method Summaries Avoid Re-Opening Full Method Bodies

A summary can describe properties needed by the rule:

```text
SearchRepository.query(value):
  SQL sink argument depends on value
  value flows into SQL text without parameter binding
  may throw SQLException
```

A nullness summary can describe the return as `NonNull` on normal paths; a taint summary can describe returns/fields that may depend on a source; a resource summary can describe whether a resource is closed or transferred. **Summaries must be versioned by code, classpath, rule/model, and assumptions**; stale summaries cannot be unconditionally reused after the callee changes.

### 9.3. Context Sensitivity and Precision

```java
static String fromTrustedConfig() {
    return "active";
}

static String fromRequest(String request) {
    return request;
}

static void logValue(String value) {
    System.out.println(value);
}

static void run(String request) {
    logValue(fromTrustedConfig());
    logValue(fromRequest(request));
}
```

A context-insensitive analyzer may merge both calls to `logValue` into a combined state. Depending on domain and rule, it may treat `value` as tainted at all calls or lose correlation between callers. Context-sensitive analysis keeps caller/argument information more separate, reducing false positives at the cost of more contexts, memory, and time.

### 9.4. Points-To and Dynamic Dispatch

When a receiver has an interface or superclass type, the analyzer must estimate which objects can be referenced at the call site. If the target set is too wide, spurious paths are added; if too narrow, real implementations are missed. Rules should choose a policy aligned with:

- Deployment classpath/module path.
- Dependency injection, service providers, and plugins.
- Reflection, method handles, proxies, and generated code.
- Native methods/callbacks without Java bodies in scope.

If targets are unresolved, results should retain `UNKNOWN`/incomplete per tool capabilities; do not silently treat unknown as a no-op or clean without stating assumptions.

### 9.5. When Is Interprocedural Necessary?

| Situation | Can local suffice? | When is interprocedural needed? |
| --- | --- | --- |
| Forbid `System.exit` by symbol | Usually enough inside method. | If policy applies only to specific entry points/modules. |
| Null dereference right after guard | Usually enough if aliases/state simple. | Return nullness from callees or relevant heap effects. |
| HTTP input to SQL sink | No if source/sink in different methods. | Needed to follow source, propagation, summaries, and JDBC sink. |
| Resource opened in method, returned to caller | Uncertain. | Needs caller/callee ownership/transfer contracts. |
| Authorization check in interceptor | Usually not enough reading method alone. | Needs framework entry points, proxies/advice, and bypass paths. |

## 10. Abstract Interpretation and Symbolic Execution: How Far to Go?

### 10.1. Abstract Interpretation for Finite/Approximate State Domains

A simple nullness domain may consist of:

```text
NULL
NON_NULL
MAYBE_NULL
UNREACHABLE
```

At `if (x == null)`, the analyzer refines `x` to `NULL` on the true branch and `NON_NULL` on the false branch. When the two paths join, `NULL ⊔ NON_NULL = MAYBE_NULL`. This illustrates an **abstract lattice**; tools may use richer domains with aliases, field paths, annotations, and path partitions.

For a nullness rule to work, a general solver is not required if a finite domain with transfer functions suffices for the policy. Conversely, if the rule must prove arithmetic conditions or complex multi-variable correlations, a simple domain may cause false positives.

### 10.2. Symbolic Execution When Path Conditions Matter

```java
static int divide(int numerator, int denominator) {
    if (denominator == 0) {
        throw new IllegalArgumentException("zero");
    }
    return numerator / denominator;
}
```

A division-by-zero rule needs to know the path to division has `denominator != 0`. CFG provides branches; data flow/abstract interpretation can refine ranges; symbolic execution/SMT can check concrete path conditions. Not every rule needs a solver: with direct guards, lightweight path-sensitive analysis may suffice.

### 10.3. Solver `UNKNOWN` Is Not `UNSAT`

If the solver exhausts its budget or does not support an operation, the result may be `UNKNOWN`. Do not interpret it as “path is infeasible.” Rules must distinguish:

- `SAT`: a model/input witness exists under assumptions.
- `UNSAT`: no solution exists in the encoded model.
- `UNKNOWN`: unproven within solver limits.

### 10.4. Move Up a Layer Only When Tests Prove the Lower Layer Insufficient

A rule checking forbidden API calls does not need symbolic execution. A rule finding SQL taint across three methods cannot use regex alone. A rule checking NPE after a guard may need CFG + nullness; only when aliases, callbacks, or heap mutations are complex should it expand to heap/interprocedural analysis. **Choose layers based on concrete counterexamples the current layer cannot handle**, rather than lifting every rule to the most expensive level.

## 11. Rule Design Process: From Requirement to Minimum Analysis Layer

A reliable rule should be built via a **reviewable decision sequence**, not by adding conditions to checker code until warning counts look reasonable.

### 11.1. Step 1 — Write the Property and Threat/Usage Model

Example rule forbidding `Runtime.exec` with user-controlled data. Identify:

- Which APIs are **sinks** (owner, method, overload/descriptor).
- Which sources are considered untrusted (HTTP parameters, messages, files).
- Which transformations are merely propagation, and which validations are truly safe.
- Whether scope is one module, whole project, or deployment.
- Whether the rule detects **all API calls** or only calls with data flow from a source.

These two goals differ. If policy forbids all `Runtime.exec` calls, AST + type resolution may suffice; if the goal is detecting command injection, data flow and command context are needed.

### 11.2. Step 2 — Choose the Lowest Layer That Satisfies the Oracle

| Rule Question | Typical Minimum Suitable Layer | When to Move Up |
| --- | --- | --- |
| Does the file have a required marker? | Text | If the marker is only meaningful inside a specific syntax node. |
| Is there a specific construct/call expression? | AST | If owner/overload must be identified. |
| Does it call the exact API/type? | AST + symbols/types | If call reachability or argument taint is needed. |
| Is the statement reachable? | CFG + constant/path facts | If conditions depend on data/heap/callers. |
| Can the receiver be null? | CFG + nullness data flow | If aliases/callers/heap effects interfere. |
| Can data from source reach sink? | Taint + CFG | If crossing multiple methods/libraries requires interprocedural summaries. |
| Is the path satisfiable? | Path-sensitive analysis/solver when needed | If solver UNKNOWN, clear fallback/limits needed. |

### 11.3. Step 3 — State Assumptions and Limitations Explicitly

A rule may assume:
- Classpath/module path reflects the target build.
- Framework entry points are configured.
- Native methods are treated as unknown effect or have dedicated models.
- Reflection targets only include declared plugins.
- A sanitizer model holds for a specific library version.

If assumptions are unverified, diagnostics should say **“target could not be resolved”** or results must carry an incomplete status; never turn unknown into clean.

### 11.4. Step 4 — Build Positive, Negative, and Boundary Fixtures Before Optimizing

Example SQL injection rule:

| Test Type | Fixture | Expected |
| --- | --- | --- |
| Positive | HTTP source concatenated into SQL string to `Statement.executeQuery`. | Finding reported. |
| Negative | Fixed SQL template, input passed via `PreparedStatement.setString`. | No finding for SQL value injection. |
| Boundary | Dynamic column name concatenated into SQL before `prepareStatement`. | Finding reported or allowlist required. |
| Boundary | Sanitizer only HTML-escapes, yet data goes to SQL sink. | SQL finding still reported. |
| Incomplete | Source goes through unresolved reflection target. | UNKNOWN/incomplete, not declared clean. |

### 11.5. Step 5 — Write Evidence-Based Diagnostics

Good diagnostics state:
- **Location:** specific node/sink.
- **Reason:** violated property.
- **Path:** source → propagators → sink if data flow.
- **Assumptions:** source trust level, target set, model version, path feasibility.
- **Recommendation:** context-specific fix, not a generic tip.
- **Confidence/uncertainty:** what has not been proven.

Example message better than “Possible injection”:

> Value `request.name` from HTTP is concatenated into SQL text and passed to `Statement.executeQuery` along `SearchController → SearchService → SearchRepository`. Use placeholders for SQL values; if constructing dynamic column names, map via an allowlist.

### 11.6. Step 6 — Measure Cost and Expand Only When Needed

Record time, memory, node/call edge counts, unresolved targets, finding counts, and regression tests. If an AST rule suffices for a pattern, do not build a whole-project call graph. If a counterexample proves a local rule misses callers/sinks, expand to interprocedural data flow or require an explicit model/contract.

## 12. Designing Tests for Rules According to Representation Layer

A rule cannot be verified with just a single “buggy” fixture. Check **conditions that must report, conditions that must not report, and boundary cases**.

### 12.1. Positive Test: The Rule Must Detect

Example for null dereference:

```java
static int unsafe(String value) {
    return value.length();
}
```

The oracle must state why `value` may be null: public method accepts arbitrary input, or a specific caller passes null. Do not just write “this is bad code” without specifying **entry assumptions**.

### 12.2. Negative Test: Code Safe Under the Property

```java
static int safe(String value) {
    if (value == null) return 0;
    return value.length();
}
```

Expect no warning at the dereference if the analyzer understands CFG/nullness. If the rule were “every public method must have a NonNull annotation,” the oracle would differ; tests must match the **exact property**.

### 12.3. Boundary Test: Similar-Looking Yet Still Buggy

```java
static int stillUnsafe(String value) {
    if (value == null) {
        System.out.println("missing");
    }
    return value.length();
}
```

A pattern rule merely looking for `if (value == null)` may miss this; CFG/data flow must recognize the null path continues to the dereference. Boundary fixtures are very useful to prove a checker is not just matching literal text shapes.

### 12.4. Test for Type Resolution

```java
class FakeSystem {
    static void exit(int code) { }
}

class Example {
    void run() {
        FakeSystem.exit(1);
        System.exit(1);
    }
}
```

If the rule forbids `java.lang.System.exit(int)`, expected behavior is reporting the second call by exact symbol/owner, not reporting `FakeSystem.exit`. A test with only the real call fails to catch false positives caused by name-only matching.

### 12.5. Test for CFG and Exceptional Flow

```java
static int divide(int x, int y) {
    if (y == 0) return 0;
    return x / y;
}

static int divideWrong(int x, int y) {
    if (y == 0) {
        System.out.println("zero");
    }
    return x / y;
}
```

A division-by-zero rule must report in `divideWrong` and not in `divide` under the considered input conditions. If the rule cares about exceptions escaping the method, add a try/catch fixture to clearly separate **ArithmeticException occurring internally** from **whether the exception escapes outside**.

### 12.6. Test for Taint Source/Sink and Sanitizers

| Fixture | Property | Expectation |
| --- | --- | --- |
| HTTP string → concatenation → `Statement.executeQuery` | SQL injection | Report. |
| HTTP string → placeholder + `setString` | SQL value injection | Do not report for this value path. |
| HTTP string → `StringBuilder` → `Statement.executeQuery` | SQL injection | Report if model supports builder. |
| HTML escape → SQL sink | Wrong sanitizer context | Still report SQL injection. |
| Constant allowlist for column name | SQL structure | Do not report if allowlist/model is proven. |

### 12.7. Testing Across Method Boundaries

Positive fixtures should have the source in method A, propagation through B, and sink in C. The corresponding negative fixture should have a genuine sanitizer/contract in B. This checks whether the analyzer supports **interprocedural flow** or only intraprocedural scanning. If the tool declares only intraprocedural support, do not expect it to detect cross-method fixtures automatically; instead, diagnostics/scope must explicitly state the limitation.

### 12.8. Tests Must Not Depend on the Current Implementation Itself

Oracles should be grounded in Java semantics and policy, not merely copied from tool output. If expected test findings are generated by the very rule logic under test, the same bug can live in both checker and test. Rely on independent review, concrete examples, runtime/witness tests where applicable, and property documentation.

## 13. False Positives, False Negatives, and Completeness by Layer

| Layer/Missing Info | Common False Positives | Common False Negatives |
| --- | --- | --- |
| Text/regex | Matches comments, strings, fake API names. | Misses import aliases, whitespace/formatting, alternate forms. |
| Tokens | Matches token names with different binding. | Misses semantic patterns with different syntax. |
| AST | Matches unreachable nodes or lacks context. | Parser skips new syntax or generated sources. |
| Types/symbols | Wrong/stale classpath resolution; misunderstood overloads. | Missing JAR/module leaves call target unresolved. |
| CFG | Keeps infeasible branches due to missing path sensitivity. | Drops exceptional edges, callbacks, or branches due to incomplete CFG. |
| Data flow | Overly broad joins, lost correlation, weak sanitizer models. | Missed aliases/heap mutations or transfer functions. |
| Interprocedural | Overly broad call graph, merged contexts. | Missing reflection/native/plugin targets. |
| Solver | `UNKNOWN` interpreted too conservatively as finding. | Timeouts/unsupported constraints treated as `UNSAT`. |

### 13.1. Do Not Call Every Unwanted Warning a False Positive

If a rule is defined as “detect all `System.exit` calls in source,” a finding in an `if (false)` branch can be **right according to policy**, even if it never runs. If the rule is “detect executable calls,” CFG is required. Similarly, a taint rule might report `MaybeTainted` due to an unknown library call; that may be a conservative warning rather than a syntax matching bug.

### 13.2. Do Not Call Every Absence a False Negative

A Type 4 semantic clone not reported by token-based CPD is not a bug if the tool does not commit to detecting semantic clones. A taint flow through an unsupported native plugin must also be recorded as **out of scope/unknown**, rather than labeling it a false negative against a promise the tool never made.

### 13.3. Completeness Is Part of the Result

An analysis run should distinguish:
- COMPLETE: every unit within scope/rule was processed as committed.
- PARTIAL: some parts were skipped or unresolved.
- UNKNOWN: could not conclude a path/constraint within budget/model.
- FAILED: parser/analyzer/build failed to run.

Having no findings when PARTIAL is not equivalent to COMPLETE_NO_FINDINGS. Rule designers must preserve diagnostics for environment errors and coverage; otherwise, a pipeline can turn green by **not checking**.

## 14. Performance and Complexity: Richer Representations Have a Price

### 14.1. Main Sources of Cost

- **Parsing/type resolution:** reading source, classpath, module graph, generic bindings.
- **CFG construction:** creating blocks/edges, exceptional flow, and loop structures.
- **Data-flow iteration:** transfer functions, joins, widening, and convergence.
- **Interprocedural graph:** call graph, points-to, contexts, and summaries.
- **Path sensitivity/solver:** number of path partitions, constraints, SMT queries.
- **Reporting:** collecting findings, deduplication, fingerprinting, baselines, and serialization.

No single performance formula applies to all tools. A simple AST rule on a large project may be cheap; a solver rule on one complex method can be very expensive.

### 14.2. Ways to Reduce Cost Without Changing Property Meaning

1. **Syntax/type pre-filtering:** only run the taint rule at call sites that could be identified sinks.
2. **Reuse symbol/classpath index:** avoid re-resolving the same type repeatedly.
3. **Method summaries:** summarize callee effects with versioning/invalidation.
4. **SCC/worklist:** update dependent methods to a fixed point rather than scanning aimlessly repeatedly.
5. **Context selection:** keep enough contexts to distinguish for the rule without cloning every caller.
6. **Clear budgets:** on timeout, report incomplete rather than treating unexamined paths as safe.
7. **Goal-aligned scope:** local in IDE, broader in CI/release; publish guarantee differences openly.

### 14.3. Do Not Use Shortcuts That Alter Rule Meaning

For example, skipping all methods longer than 500 lines from taint scanning may speed things up, but if such a method contains a sink, the rule has changed its **detection scope**. Similarly, dropping all cross-module calls without summaries can cut off source→sink paths. Valid optimizations must **preserve the property and conclusion conditions**, or publicly disclose that it is a fast check with limited coverage.

### 14.4. Measure Alongside Coverage and Quality

| Metric | What to Record |
| --- | --- |
| Runtime | Parse, resolution, rule execution, solver, and reporting times. |
| Memory | Peak heap, caches, node/edge/context counts. |
| Scope | Files/methods/classes/entry points examined; skipped files. |
| Precision signal | Findings reviewed as FP/TP on fixtures or triage. |
| Detection signal | Required positive controls still appearing. |
| Completeness | Unresolved calls, parser errors, timeouts, unknown summaries. |
| Reproducibility | JDK, analyzer/rule version, classpath, config, and source revision. |

A rule that runs faster yet no longer catches positive fixtures is not an optimization; it is a **change in detection behavior**.

## 15. Complete Rule Design Example: Forbidding String Identity Equality

Suppose policy wants to warn when code compares the contents of two strings with `==` or `!=`, because applications usually intend content comparison via `equals`. This is a suitable example showing why AST + type resolution usually suffices, while whole-program CFG/data flow is unnecessary for the basic rule.

### 15.1. Rule Contract

```text
Rule ID: STRING_IDENTITY_COMPARISON
Trigger:
  Binary equality/inequality expression using == or !=
  where both operands have reference type java.lang.String
Scope:
  Java source parsed and type-resolved in the configured modules
Report:
  Location of the operator/expression
Exclude:
  Primitive equality; unresolved expressions are not guessed as String
Limit:
  Does not prove whether the programmer intentionally compares identity
```

### 15.2. Positive Fixture

```java
static boolean sameContent(String left, String right) {
    return left == right;
}
```

Per policy, this expression must be reported because both operands are String references and the operator is `==`.

### 15.3. Negative Fixtures

```java
static boolean samePrimitive(int left, int right) {
    return left == right;
}

static boolean sameByValue(String left, String right) {
    return left.equals(right);
}
```

Do not report these two cases: primitive `==` is value comparison; `String.equals` compares content per String’s contract.

### 15.4. Boundary Fixture: Overload/Boxing

```java
static boolean compare(Integer left, Integer right) {
    return left == right;
}
```

This is reference equality on `Integer`, but the current rule **commits only to String**. Not reporting does not mean comparing `Integer` with `==` is always right; if the organization wants to catch that case, design a separate rule with clear contracts on boxing/caching and identity semantics.

### 15.5. Why CFG/Data Flow Is Not Needed for This Rule

The rule is defined by **operator structure and the static types of both operands**, not by whether a branch is reachable or whether two strings have equal runtime contents. Thus AST + type resolution suffices for the contract. If one wanted to report only when two variables definitely point to distinct objects with identical text, that would be a different property requiring deeper analysis; do not expand the rule silently.

### 15.6. Diagnostics and Remediation

The message should clearly say: “Use `String.equals` to compare content; `==` checks reference identity.” For null possibilities, suggestions must be careful: `left.equals(right)` throws NPE if `left == null`; `Objects.equals(left, right)` has null-safe semantics. **Autofix** is only safe when the rule knows null contracts and project requirements clearly; do not blindly replace every `==` with `equals` while ignoring null.

### 15.7. Test Matrix

| Case | Expected | Reason |
| --- | --- | --- |
| `String a; String b; a == b` | Finding | Both operands String references. |
| `int a; int b; a == b` | No finding | Primitive equality. |
| `a.equals(b)` | No finding | Content equality. |
| `Integer a; Integer b; a == b` | No finding for this rule | Outside String contract. |
| Unresolved String type | Unknown/skip diagnostic per tool | Do not guess types. |
| `==` in comment/string literal | No finding | Not an AST binary expression. |

## 16. Checklist for Choosing Representation Layers Before Implementation

Use this checklist in rule design reviews:

- [ ] The rule states a checkable property, not just a “bad code” label.
- [ ] Decided whether the rule checks a pattern, API identity, runtime reachability, or data-flow property.
- [ ] Selected the **minimum sufficient layer** and documented why higher layers are unnecessary.
- [ ] If API identity is needed, symbol/type resolution and classpath/module assumptions are in place.
- [ ] If reachability is needed, CFG, exceptional edges, and path feasibility are appropriately modeled.
- [ ] If value state is needed, data-flow domain and transfer functions are chosen.
- [ ] If cross-method is needed, entry points, call graphs, summaries, dynamic dispatch, and unknown calls are defined.
- [ ] Sanitizers/validators are defined per **context**, not treating all transformations as clean.
- [ ] Positive, negative, and boundary fixtures exist, including unresolved/incomplete cases.
- [ ] Diagnostics state location, reason, data path, and limitations.
- [ ] Performance is measured alongside scope, completeness, and positive-control detection.
- [ ] Optimizations or suppressions do not drop findings required by policy.

## 17. Self-Check Exercises: Choosing the Right Layer

For each scenario, answer three things: **what is the rule’s property**, **minimum sufficient representation layer**, and **one case that could produce FP/FN if the wrong layer is chosen**. The code snippets are abbreviated fixtures; when running, place them in appropriate classes/imports.

### Exercise 1 — Finding a Marker or a Real Call?

Policy requires finding text markers `TODO(SECURITY)` in source. Should text search, AST, or data flow be used? Name a situation where text search may be inappropriate.

### Exercise 2 — Forbidding a Specific JDK API

A rule forbids calling `java.lang.System.exit(int)`, without forbidding custom methods named `exit`. Is a string regex sufficient? What extra information is needed?

### Exercise 3 — Comparing Strings with `==`

A rule only warns when both operands have type `String` and use `==`/`!=`. Which layer should be chosen? Why is CFG unnecessary for the basic contract?

### Exercise 4 — A Null Guard That Does Not Protect the Dereference

```java
if (value == null) {
    logMissing();
}
return value.length();
```

AST can recognize both `if` and the dereference. What additional CFG/data flow is needed to conclude? Why is a rule only finding an `if-null` token insufficient?

### Exercise 5 — A Truly Protective Guard

```java
if (value == null) return 0;
return value.length();
```

What should an NPE rule conclude at the dereference? What assumptions could alter the conclusion (e.g., fields/aliases/concurrency)?

### Exercise 6 — Impossible Branch

```java
if (x > 10) {
    if (x < 0) {
        dangerous();
    }
}
```

AST sees the call; CFG sees a structural path. What kind of reasoning is needed to conclude the path is infeasible? If policy forbids the mere presence of the API, does the conclusion differ?

### Exercise 7 — Overloads and Symbol Resolution

A class has two methods `convert(Object)` and `convert(String)`. The caller passes a variable of static type `String`. To detect calls to the `Object` overload, can a rule just match the name `convert`? What information must it rely on?

### Exercise 8 — Primitives and Wrappers

```java
int a = 1;
Integer b = 1;
boolean x = a == b;
```

To determine the semantics of `==`, what must be known about types and unboxing? Should a rule forbidding String identity comparison report this case?

### Exercise 9 — Nullness via Callee Return

```java
static String find() { return null; }
static int use() { return find().length(); }
```

What can an intraprocedural rule analyzing only `use` do without a summary? What additional evidence is needed to conclude accurately?

### Exercise 10 — Taint Within the Same Method

An HTTP parameter is concatenated into an SQL string and passed directly to `Statement.executeQuery` in the same method. What is the typical minimum layer required? Is a full call graph needed?

### Exercise 11 — Taint Across Three Methods

Source in controller, propagator in service, sink in repository. Why are AST/types alone insufficient? Which interprocedural components are necessary?

### Exercise 12 — Wrong-Context Sanitizer

An HTML-escaping method is called before data goes to an SQL sink. Should an SQL injection rule treat the data as clean? What must be modeled?

### Exercise 13 — SQL Placeholders

User data is passed via `PreparedStatement.setString` after a fixed query template was prepared. Why might a rule seeing only the source and `executeQuery` report an FP? Which API/statement state must be understood?

### Exercise 14 — Unknown Reflection Target

A source passes through `Method.invoke`, but the target class is not on the analyzer’s classpath. Can we conclude there is no SQL sink? What is the appropriate status?

### Exercise 15 — Caught Exception

A method dereferences null inside a `try` block yet catches `NullPointerException` and returns a fallback. If the property is “an NPE can escape the method,” which edges must the rule examine? What if the property is “there is an operation that may throw NPE”?

### Exercise 16 — Resource Leak

A method opens an `InputStream` and passes it to a callee, which might close it or take ownership. Why is text-searching `close()` in the caller insufficient? What kind of contract/analysis is required?

### Exercise 17 — Parser Does Not Support Source Level

A project uses new syntax that the rule’s parser does not support and skips some files. What does reporting 0 findings mean? What status should be reported?

### Exercise 18 — Rule Optimization

A taint rule runs interprocedurally on all methods, yet only a small set of call sites can be JDBC sinks. How can cost be reduced while preserving the property? Name an unsafe shortcut.

### Exercise 19 — Choosing Layer for a Dependency Policy Rule

Policy forbids module `payment` from directly depending on module `internal-storage`. Should the rule read a single AST expression or a module/dependency graph? Why?

### Exercise 20 — Writing a Contract for Your Own Rule

Choose a rule (NPE, SQL injection, deprecated API, resource leak, or forbidden dependency). Briefly write: property, scope, representation layer, assumptions, positive fixture, negative fixture, and one limitation that must be reported.

<details>
<summary>Answers and Explanations</summary>

1. **Text search** usually suffices because the property is the presence of a marker. If the marker only counts inside specific annotation/comment syntax, or strings/comments must be skipped, an appropriate lexer/AST is needed.
2. No. Regex can match comments, strings, or custom classes. AST is needed to find method invocations and **symbol/type resolution** to identify the actual owner, signature, and overload.
3. **AST + type resolution**. AST identifies the binary operator; type resolution confirms both operands are String references. CFG is unnecessary if the rule only checks operator/type patterns without caring about path feasibility.
4. **CFG + nullness data flow** is needed to see the null branch still leads to the dereference; an `if-null` marker does not prove a `return`/`throw`/`else` guard exists.
5. Do not report NPE at the dereference on normal paths because the null branch returns early. If `value` is a field mutable by another thread, or aliases/side effects change state, appropriate heap/concurrency assumptions are needed; for an unreassigned local parameter in the example, the guard suffices.
6. **Path feasibility/constant reasoning** is needed to prove `x > 10` and `x < 0` cannot both be true. If policy forbids the mere presence of the API in source, the rule may still report the call expression even if unreachable; different properties yield different oracles.
7. No. Resolved **method binding/descriptor** after overload resolution is required, along with static types of receiver/arguments.
8. Must know primitive `int` and wrapper `Integer`; Java can unbox `Integer` for numeric comparison. A rule only forbidding String identity comparison does not report this because it is outside the contract.
9. A local analyzer may mark `find`’s return as unknown/maybe-null and report conservatively, or miss it if the default summary is wrong. A callee summary or inspecting body/call graph is needed to know it returns null.
10. **AST/types + intraprocedural CFG/data flow**: recognize exact source/sink APIs, track concatenation, and feasible paths. No full call graph needed if the entire source/progression/sink lies within the method.
11. Call graph/target resolution, source/propagator/sink models, method summaries, and data-flow propagation across call boundaries are needed; types alone do not track values.
12. No. HTML escaping is not SQL parameterization. Sanitizers must be modeled by **target context**; the SQL rule must continue treating the data as dangerous for SQL unless properly protected.
13. Because data enters a **parameter value**, not SQL syntax. Models of the `PreparedStatement` object/template, setters, and execution on the same statement are required; seeing only source and `executeQuery` is insufficient.
14. No. Record unresolved/UNKNOWN/incomplete per tool capability; do not treat unknown targets as no-ops or clean.
15. If checking escaping exceptions, examine **exceptional CFG** and catch handlers to see whether NPE is caught. If checking operations that may throw NPE, the finding may still hold even when caught.
16. **Resource-state/ownership analysis** is needed, tracking streams across calls, close/transfer contracts, and exceptional paths. Text-searching `close()` does not know about closes in callees or ownership transfers.
17. 0 findings only states there were no findings in the portion the analyzer processed. Report **PARTIAL/FAILED/unsupported syntax** and do not declare clean.
18. Pre-filter via AST/types to identify JDBC sink candidates, then run taint/data flow for relevant sources using summaries/caches. Unsafe shortcut: skipping all methods outside a diff or treating unknown calls as clean without checking dependencies.
19. **Module/dependency graph** or build metadata is needed to check inter-module dependencies; a single AST expression does not describe dependencies across compilation units.
20. Answers vary by rule. A good contract explicitly states **property + scope + evidence + assumptions + limitations**, with at least one case that must report, one that must not report, and one unknown/boundary case. Answers stating only “use AST” without explaining what AST suffices to prove are unacceptable.

</details>

## 18. Summary: Choosing a Layer Sufficient to Prove What the Rule Promises

**Text/tokens** suit markers and narrow patterns. **AST** suits cases where expression/statement/declaration structure matters. **Symbol/type resolution** is essential when identifying APIs, overloads, and operand types. **CFG** is required when reachability, branches, loops, and exceptions determine conclusions. **Data flow** tracks nullness, ranges, resource state, or taint; when source, propagation, and sink span methods, call graphs, summaries, and proper dynamic dispatch modeling are required. Abstract interpretation and symbolic execution should be used only to the degree needed to handle states/path conditions that simpler layers cannot prove.

A right rule is not the rule with the most layers; it is the rule that **defines the right property, chooses the right evidence, and discloses what remains unknown**. Regexes do not prove API calls; ASTs do not prove a branch is reachable; CFGs do not by themselves know which data is null; type resolution does not prove taint; and interprocedural analysis is still wrong if classpath, reflection models, or sanitizer contracts are wrong.

When designing and testing Java rules, include positive/negative/boundary fixtures, preserve parser error/unknown/incomplete statuses, write diagnostics with paths and assumptions, and measure performance alongside coverage. **The minimum sufficient analysis layer** keeps rules maintainable and fast to give feedback; **property-based testing** ensures simplification does not turn into missing bugs the rule committed to detecting.
