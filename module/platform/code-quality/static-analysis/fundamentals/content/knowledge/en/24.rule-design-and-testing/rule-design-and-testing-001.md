# Turning Quality Requirements into Specific Checkable Properties

## Learning Objectives

“Code must be safe,” “no null bugs,” “architecture must be clean,” or “do not let user data reach SQL” are important desires, but **they are not yet static analysis rules that can be executed and verified**. A tool cannot know on its own what “clean” means in a project; the designer must specify the target under inspection, the forbidden state, the scope, exceptions, evidence type, and the desired assurance level.

This lesson belongs to the **Rule Design and Testing** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The focus is the process of transforming **quality requirements → technical properties → analysis rules → test suites → warnings and CI policies**, across Java source code and bytecode. The lesson connects concepts of AST, CFG, data flow, abstract interpretation, interprocedural call paths, bug detection rules, and reading false positives.

After this lesson, you will be able to:

- Distinguish **quality goals**, **property specifications**, **detection rules**, and **warning handling policies**.
- Write a property in the form of **clear conditions with scope and counterexamples**, rather than hard-to-verify slogans.
- Identify the **target, event, path, preconditions, assumptions, exceptions, and violation criteria** of a rule.
- Choose an appropriate analysis layer: token/AST, type and symbol, bytecode, CFG, data flow, points-to, taint, or interprocedural.
- Design a test suite consisting of **violation cases, valid cases, boundary cases, noisy cases, and out-of-scope cases**.
- Explain the differences between **false positive**, **false negative**, **soundness**, **completeness**, **precision**, and **recall**.
- Evaluate rule test results in the IDE, Maven/Gradle, and CI, avoiding confusing **“no warnings”** with **“the property is proven true”**.
- Record requirements, rule IDs, versions, evidence, and exception decisions for long-term maintenance.

## 1. Four Layers from Need to Check Result

Consider a desire: “Do not let the domain depend on a specific database.”

It needs to be translated into multiple layers:

| Layer | Question | Example |
| --- | --- | --- |
| **Quality goal** | Why is a change needed? | Keep the domain independent of storage technology |
| **Checkable property** | What must hold / must not happen? | No class in `..domain..` statically depends on `..infrastructure.persistence..` |
| **Analysis rule** | Through what model does the tool check the property? | Import bytecode; detect dependencies from source class to target class |
| **Result policy** | What action does a violation lead to? | Warning in IDE, architecture test fails when a new dependency exists |

If you only say “clean domain,” the analyzer has no decision criterion. If you only turn on a rule based on **package name** without understanding the architecture, the rule may miss an adapter placed in the wrong package or falsely report a composition root class that is allowed to wire components together.

### 1.1. Traceable Transformation Chain

```mermaid
flowchart TD
    B["Business / quality goal"] --> P["Checkable property"]
    P --> S["Scope, semantics, assumptions"]
    S --> M["AST / bytecode / CFG / data flow model"]
    M --> R["Rule and finding generation conditions"]
    R --> T["Fixtures: valid, violation, boundary, noise"]
    T --> O["Rule test results and evidence"]
    O --> G["Severity, triage, IDE / build / CI"]
    G --> F["Feedback to fix spec / rule"]
    F --> P
```

The key point: **tools and thresholds are means**, not the definition of the property being protected. If the requirement changes, the rule must be revisited; if the rule changes, check whether it still implements the requirement correctly.

### 1.2. Distinguishing “Is It Correct?” from “Did the Tool Find It?”

A property can be violated even if the analyzer does not detect it: that is a **false negative** if the case is within the committed scope and has ground truth. Conversely, the analyzer can report an infeasible violation path: that may be a **false positive**.

Both situations remind us that **a property of the program** and **an analysis result** are not the same thing.

## 2. Writing Requirements So They Are Falsifiable

A checkable statement needs to specify a concrete situation which, if it occurs, makes the statement **false**.

**Too vague:**

> “The service must not have null-related bugs.”

**More specific:**

> “In production methods under `com.example.orders.service..`, there exists no feasible execution path from a considered entrypoint to a dereference where the receiver may be `null`, according to the nullness contracts of parameters, fields, and called methods.”

This statement specifies:

- **Scope:** package and production methods.
- **Target:** receiver at a dereference.
- **Property:** receiver is not null on any feasible path to the use.
- **Assumptions:** nullness contracts are trusted.
- **Counterexample evidence:** an input and path that cause the receiver to be null and then dereferenced.

It is still necessary to clarify “considered entrypoint,” exceptions, reflection, generated code, and library models. A good rule does not necessarily verify the entire strongest statement; however, **the specification must be transparent about what part the tool can handle**.

### 2.1. A Useful Sentence Template

```text
Within [SCOPE],
for every [OBJECT or PATH] satisfying [PRECONDITION],
it must not [FORBIDDEN EVENT/STATE],
except [DEFINED EXCEPTIONS],
according to [SEMANTICS AND MODEL USED].

A counterexample consisting of [WITNESS] is sufficient to confirm a violation.
```

Example for a resource:

> “For every `AutoCloseable` resource that a method creates and still owns, on every normal or exceptional exit path within the checked scope, the resource must be closed or have its ownership transferred according to the defined contract.”

This is a stronger statement than “every stream must have a `close()` call” because it considers exceptional paths and ownership.

### 2.2. Do Not Substitute a Means for the Specification

“Require using `try-with-resources`” is a **code pattern rule**. “Do not leak resources owned by the method” is a **lifecycle property**. The two are related but not equivalent:

- A method can close a resource safely using another mechanism.
- `try-with-resources` helps manage closing but does not by itself prove every `close()` succeeds.
- A method using a resource owned by the caller should not automatically close it if the contract specifies borrowing only.
- A method with `close()` at the end of its body can still leak on a path that throws an exception.

Choose the rule according to the **actual goal**, then decide whether to enforce a stricter convention to make enforcement easier.

## 3. Checkable Properties Must Have Semantics and Quantifiers

A technical specification should answer: **is it checking for the existence of a bug, or requiring all cases to be safe?**

### 3.1. Universal Property

Suppose `D` is the set of classes in domain, `I` is the set of infrastructure classes, and `Depends(c,d)` represents a modeled static dependency.

Architectural property:

\[
\forall c \in D,\ \forall d \in I:\ \neg Depends(c,d)
\]

**Counterexample:** only a single pair `(c,d)` with `c ∈ D`, `d ∈ I`, and `Depends(c,d)` is needed.

This is the type of rule suited to bytecode dependency graph checking.

### 3.2. Path-Based Property

For dereference:

\[
\forall p\in Paths(entry, deref),\
Feasible(p) \Rightarrow receiver(p)\neq null
\]

A counterexample needs at least one feasible path `p` where the receiver is null at the dereference. The analyzer can use CFG, data flow, and abstract domains to **approximate** those states.

### 3.3. A Prohibition Rule Differs from a Requirement Rule

- **Prohibition:** “No domain package may depend on an adapter.”
- **Requirement:** “Every controller performs an authorization check before sensitive operations.”
- **Existence:** “Every public API must have at least one test describing its contract.”
- **Numeric limit:** “A method must not exceed the complexity threshold defined by the team.”

These categories require different models. In particular, “must have the `@PreAuthorize` annotation” is not necessarily equivalent to “every execution path is authorized for the right object”; it is only a **proxy convention** for the security property.

### 3.4. Quantifiers Matter When Reading Warnings

If a rule selects **every class** but part of the code lies outside the import set, the `∀` statement only holds over the considered set. If a rule checks that **there exists a method** carrying an annotation while the method set is empty, the behavior must be clearly specified rather than letting the test pass green because no target was checked.

## 4. Define Scope and System Boundaries Before Writing a Detector

A rule does not exist out of context. At a minimum, determine:

| Component | Question | Example |
| --- | --- | --- |
| Module | Which repo/module is in scope? | `orders-service` |
| Source | Production or test/generated code? | `src/main/java` |
| Input type | Java source, bytecode, or both? | Compiled `.class` |
| Entry point | Where does analysis start? | REST handlers, message consumers |
| Dependency | Analyze internal classes, which JARs? | Both module code and relevant library APIs |
| Configuration | Which feature flags, profiles, DI wiring? | Production profile |
| Language | Java/JDK semantics, which annotations? | Java 17+, nullness contract |
| Exceptions | Which packages/classes are allowed? | Reviewed composition root |
| Limitations | Call depth, timeout, reflection? | Dynamically loaded plugins not tracked |
| Result | Report `potential`/`confirmed`? | Possible null dereference |

### 4.1. A Correct Rule Running on the Wrong Scope Can Still Be Useless

For example, a rule forbidding domain → infrastructure runs only on `com.example.web..`. If there are no domain classes in the input set, the rule may detect nothing.

Some rule frameworks treat an **empty selection set** as a configuration error; other tools may treat a universal quantifier as *vacuously true*. When designing a rule, **intentionally decide** the empty selection policy instead of defaulting a green build to success.

### 4.2. Scope Should Also Record What Is Excluded

Example:

```yaml
# Illustrative specification, NOT direct configuration of a tool.
scope:
  repository: orders-service
  included:
    - src/main/java
  excluded:
    - target/generated-sources
  external_libraries: modeled_by_summaries
  reflection: not_modeled
  runtime_profiles:
    - production
```

Conclusions after analysis should only speak about this scope. Having no findings in `src/main/java` does not prove a job in `src/test/java`, a deploy script, or a runtime plugin contains no issues.

## 5. From Proposition to a Counterexample “Witness”

A rule is easy to test once you know **what a minimal violation must look like**. This is a *counterexample* or *witness*.

### 5.1. Architecture Example

Requirement:

> Classes in `com.example.orders.domain..` must not depend on classes in `com.example.orders.infrastructure..`.

Sample violation:

```java
// com.example.orders.domain.PricePolicy
package com.example.orders.domain;

import com.example.orders.infrastructure.JdbcPriceRepository;

public final class PricePolicy {
    private final JdbcPriceRepository repository;

    public PricePolicy(JdbcPriceRepository repository) {
        this.repository = repository;
    }
}
```

The witness is the concrete dependency pair:

```text
Source: com.example.orders.domain.PricePolicy
Target: com.example.orders.infrastructure.JdbcPriceRepository
Relation: field/constructor parameter type dependency
```

If the rule imports bytecode and evaluates dependency types over the right scope, this witness must be reported.

### 5.2. Nullness Example

```java
static int length(String name) {
    return name.length();
}
```

If the input contract **allows null**, the witness is `name = null` and the path to `name.length()`. If the caller contract guarantees non-null and is properly enforced across all considered entrypoints, the same method body may have no error path in that scope.

Thus **valid inputs** and **caller scope** are part of the specification; looking at a single line of code is not enough.

### 5.3. An Exploit Payload Is Not Needed to Verify Every Rule

For security rules, a witness can be a **suspicious source-to-sink path** in an isolated fixture, without building a payload that damages a database. To conclude exploitability, attacker control, path feasibility, sink semantics, and defenses are also needed. Do not try to create a deployable vulnerability just to test a detector.

## 6. From “Do Not Use Console Logging” to an AST Rule

This is a simple example to show the difference between **character strings** and **syntactic structure**.

Operational requirement:

> In production code, do not log directly with `System.out.println`; use the agreed logging mechanism.

### 6.1. Wrong Version: Text String Search

A detector using `contains("System.out.println")` on source may falsely report:

```java
final class DocumentationExample {
    // Do not use System.out.println in production.
    String example = "System.out.println(\"sample\")";
}
```

Both the comment and the string literal contain the character sequence, but **there is no corresponding method call**. This is a false positive of text matching if the goal is actual calls.

### 6.2. True Violation at the Syntax Level

```java
final class ConsoleLoggerExample {
    void handle() {
        System.out.println("started");
    }
}
```

An AST rule can look for `MethodInvocation`, identify the method name, receiver, and target symbol/type. With full compiler symbol resolution, this approach is better than plain text matching.

### 6.3. Where Regex or Simple AST Can Miss Cases

```java
import java.io.PrintStream;

final class IndirectConsoleUse {
    void handle() {
        PrintStream output = System.out;
        output.println("started");
    }
}
```

If the real requirement is “do not write to stdout through any alias,” a rule that only catches **direct calls to `System.out.println`** will miss this. Checking the stronger goal requires modeling **field access, aliases, and data flow**, not just AST method invocation.

**Lesson:** choose the strength of the property before choosing the detector. If committing only to “forbid direct calls,” state the limitation explicitly; if committing to “do not write to stdout,” a different design is needed.

### 6.4. Minimal Specification

```yaml
# Specification example, not the schema of PMD, Checkstyle, or SonarJava.
rule:
  id: JAVA-CONSOLE-001
  statement: "Do not call System.out.println directly in production"
  scope: "src/main/java"
  source_model: "resolved Java method invocation"
  violation:
    target_receiver: "java.lang.System.out"
    target_method: "println"
  exclusions:
    - "approved bootstrap entry point"
  severity_policy: "review required"
  known_limitations:
    - "Does not catch all aliases of System.out"
    - "Does not check output written via native code"
```

## 7. From Architectural Boundaries to Bytecode Rules

For the requirement that domain not depend on infrastructure, **bytecode** is often a natural model because type relationships, fields, method calls, and inheritance are represented in class files.

Example with ArchUnit:

```java
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

public final class ArchitectureRuleExample {

    public static void verify() {
        JavaClasses classes = new ClassFileImporter()
                .importPackages("com.example.orders");

        ArchRule rule = noClasses()
                .that().resideInAPackage("..domain..")
                .should().dependOnClassesThat()
                .resideInAPackage("..infrastructure..")
                .because("Domain must not depend on infrastructure implementations");

        rule.check(classes);
    }
}
```

### 7.1. What Property Is Being Enforced?

The rule checks **imported and modeled static dependencies**, not proving all runtime relationships. If code looks up class names via reflection or connects modules via a message bus, those dynamic dependencies may not create corresponding static type edges.

### 7.2. Counterexamples Must Be Tested with Fixtures

To test the rule:

- **Violation:** a domain class has a field of an infrastructure type.
- **Valid:** domain uses an interface belonging to domain; infrastructure adapter implements the interface.
- **Boundary:** package `..domain.internal..` still falls within scope according to the pattern.
- **Noise:** source only contains an unused `import`; an import does not necessarily create a bytecode dependency.
- **Out of scope:** a test class may not be imported if the rule only considers production.

Without testing an intentional violation case, an architecture test may always pass green simply because the package pattern matches no classes.

### 7.3. Do Not Put the Wrong Architectural Policy into the DSL

If a service is a **composition root** allowed to know both domain and infrastructure, a blanket rule “no service may depend on infrastructure” can be too broad. Fix the scope or layer model rather than suppressing all warnings for an entire module.

## 8. From “No Null Dereference” to CFG and Data-Flow Rules

An NPE rule needs more than finding `x.method()` in the AST. It must know **the state of x at the dereference point** on feasible execution paths.

### 8.1. Dangerous-Looking Example

```java
static int safeLength(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

This is a **valid** example of a dereference after a guard. If a detector only sees the `input.length()` method call and reports null because the parameter is unannotated, that is a false positive pattern.

### 8.2. Buggy Example Due to Missing Guard Action

```java
static int brokenLength(String input) {
    if (input == null) {
        System.out.println("missing");
    }
    return input.length();
}
```

Here the guard does not `return` or throw an exception. With `input = null`, the path continues to the dereference, causing a `NullPointerException`.

### 8.3. Describing Control Flow

```mermaid
flowchart TD
    A["Entry: input may be null"] --> B{"input == null?"}
    B -->|"true"| C["Log missing"]
    B -->|"false"| D["Skip branch"]
    C --> E["input.length()"]
    D --> E
    E --> F["Require input != null"]
```

The rule must track state after branches and at the re-entry point (*join*). A simple nullness domain:

```text
Nullness = {NULL, NONNULL, MAYBE_NULL}
```

It can be treated as:

- `input == null` on the true branch ⇒ `NULL`.
- `input != null` on the false branch ⇒ `NONNULL`.
- Join of both branches if both reach the dereference ⇒ `MAYBE_NULL`.

### 8.4. Violation Conditions

A *may-error* style specification:

> Report when there exists a modeled path to a dereference where the receiver **may be null**.

A *definite-error* style specification:

> Report when every feasible state at the dereference makes the receiver null, or there is evidence of a path guaranteed to fail under specified preconditions.

The two modes can have different noise levels. Do not label a finding `definite` just because the tool has high confidence; examine how the rule defines definiteness.

### 8.5. Aliases and Calls Make the Problem Harder

```java
static int size(StringBuilder input) {
    StringBuilder alias = input;
    if (alias == null) {
        return 0;
    }
    return input.length();
}
```

The guard on `alias` also constrains `input` because the two references point to the same object at that time. An analyzer lacking alias analysis may report a false positive.

Conversely, if a field can be mutated by another thread or callback, check-before-use is not necessarily enough. A rule claiming strong guarantees must state assumptions about heap state and concurrency.

## 9. From “No SQL Injection” to Context-Aware Taint Properties

Requirement:

> Do not let untrusted data alter the structure of an executed SQL query.

Break it down into:

- **Source:** API obtaining request values, messages, files, or stored user data.
- **Propagation:** assignment, string concatenation, return, method call, field, and collection.
- **Sink:** SQL execution API receiving the query string.
- **Defense:** parameterization or context-appropriate validation/allowlist.
- **Scope:** modeled methods/modules/entrypoints and libraries.
- **Witness:** source → sink path with feasibility conditions and data affecting syntax.

### 9.1. Suspicious Example

```java
static ResultSet find(Connection connection, String username)
        throws SQLException {
    String query =
            "SELECT id FROM users WHERE name = '" + username + "'";
    return connection.createStatement().executeQuery(query);
}
```

If `username` is attacker-controlled and reaches this API, it is concatenated into SQL structure. A taint rule can report the source-to-sink path. However, this snippet is a **helper**: to conclude exploitability, one must confirm callers and data sources, deployment conditions, and relevant permissions.

### 9.2. Example Protected by Parameterization

```java
static List<Long> find(Connection connection, String username)
        throws SQLException {
    String query = "SELECT id FROM users WHERE name = ?";

    try (PreparedStatement ps = connection.prepareStatement(query)) {
        ps.setString(1, username);

        try (ResultSet rows = ps.executeQuery()) {
            List<Long> ids = new ArrayList<>();
            while (rows.next()) {
                ids.add(rows.getLong("id"));
            }
            return ids;
        }
    }
}
```

`username` is bound as a **value**, not concatenated into SQL syntax. However, identifiers such as table/column names or dynamic `ORDER BY` clauses cannot be made safe solely by `?` intended for values; they usually require a fixed allowlist.

### 9.3. Why a Single Sanitizer Is a Bad Specification

A `trim()` helper does not make data safe for SQL, HTML, JavaScript, shell, filesystem, and URLs all at once. If the analyzer model marks it as “sanitize all,” the rule may **miss real bugs**.

Design sanitizers **per sink/context**, marking them only when the method truly guarantees what needs protection. Function models also need testing when libraries are upgraded.

### 9.4. Taint Rules Do Not Automatically Prove Exploitability

A source-to-sink path may be infeasible, or the sink may use the data as a separately bound value. Reporting must distinguish:

- **Potential source-to-sink flow:** a possible path according to the model.
- **Confirmed unsafe construction:** evidence that data affects dangerous syntax.
- **Exploitable in deployment:** additional evidence of attacker control, reachability, privilege, and impact.

Rule specifications should not call every taint propagation a “confirmed exploitable vulnerability.”

## 10. Resource Leak: Resource State Is a Path-Based Property

Requirement:

> A resource created and owned by a method must be closed or have its ownership transferred on every exit path consistent with the contract.

### 10.1. Pattern Easy to Report but Insufficient

```java
static String read(Path path) throws IOException {
    InputStream in = Files.newInputStream(path);
    byte[] bytes = in.readAllBytes();
    in.close();
    return new String(bytes, StandardCharsets.UTF_8);
}
```

There is a `close()`, but if `readAllBytes()` throws `IOException`, the close statement may not run. A rule that only checks “is there a `close` in the same method” will miss the exceptional path.

### 10.2. Common Contract Handling

```java
static String read(Path path) throws IOException {
    try (InputStream in = Files.newInputStream(path)) {
        byte[] bytes = in.readAllBytes();
        return new String(bytes, StandardCharsets.UTF_8);
    }
}
```

`try-with-resources` ensures **invoking the close mechanism** per Java semantics when leaving the block normally or via exception, though it does not guarantee `close()` throws no exception or that all external effects completed.

### 10.3. Minimal Typestate Model

```text
UNACQUIRED -> OPEN -> CLOSED
                   \-> TRANSFERRED
                   \-> ESCAPED_OR_UNKNOWN
```

A rule must distinguish:

- A resource created by **callee and returned to caller**: may be a transfer, not a leak.
- A stream passed in by caller for reading: the method **borrows** it and should not necessarily close it.
- A `BufferedInputStream` wrapper: closing the wrapper usually closes the wrapped stream, but needs proper modeling.
- `close` in `finally` or `try-with-resources`: handles multiple exit paths.
- Aliases and field escapes: a resource may continue to be managed elsewhere.

The property “every `new InputStream` must have `close` in the same method” will generate false positives on valid factory APIs that transfer ownership.

## 11. Architecture, Quality, and Security Rules Have Different Assurance Levels

Some rules need only static structure; others require reasoning about state or environment:

| Property | Minimum Data Needed | Violation Witness | Notable Limitations |
| --- | --- | --- | --- |
| No wildcard imports | AST/source tokens | `import java.util.*` | Not a runtime error |
| No domain → infrastructure | Bytecode dependency graph | A violating class pair | Reflection/DI runtime |
| Method complexity ≤ threshold | CFG or syntax metrics per rule | Metric exceeding threshold | Metric does not prove bugs |
| No null dereference | CFG + nullness dataflow | Path to dereference with null receiver | Aliases, callees, exceptions |
| No resource leak | CFG + typestate + ownership | Resource OPEN on path exit | Transfer, aliases, close semantics |
| No SQL injection | Taint + source/sink/context model | Data affecting SQL syntax | Path feasibility, sanitizers, runtime |
| Comparator preserves transitivity | Value/logic model or testing triples | A counterexample triple | Wide value domain, mutable state |
| No package cycles | Dependency graph/slices | Specific cycle | Package grouping, dynamic links |

**No single simple checking algorithm fits every property.** When choosing a tool, look at the question to answer and the data the tool actually has, not just rule names that sound similar.

## 12. Choosing an Analysis Level Matched to Cost

Technical choices typically involve trade-offs:

### 12.1. Token/Regex

- Fast, easy to write for certain conventions.
- Can confuse comments/strings and does not understand symbols.
- Suited to simple text format checks rather than Java semantic checks.

### 12.2. AST and Symbol Resolution

- Distinguishes methods, types, annotations, used imports, and statement structure.
- Can detect certain error-prone API patterns.
- Does not by itself prove execution paths or heap state without dataflow.

### 12.3. Bytecode, Class Graph

- Sees type/call dependencies after compilation; suited to architecture and class-reading rules.
- May differ from source due to compiler, annotation processing, generated code.
- Reflection and dynamic configuration may lie outside the model.

### 12.4. CFG and Intraprocedural Data Flow

- Knows branches, early returns, exceptional edges, data before use sites.
- Can find dereference paths, uninitialized values, nullness.
- Lacks caller/callee information across methods.

### 12.5. Interprocedural, Points-To, and Taint

- Follows flows across calls, objects/fields, sources, and sinks.
- Detects complex security or ownership classes of issues.
- Resource-intensive, relies on call graph/summaries, approximations can cause false positives/negatives.

### 12.6. Symbolic Execution/SMT

- Uses path conditions to find counterexamples or prove a formula UNSAT.
- Needs accurate modeling of `int`/`long` overflow, heap, strings, libraries, recursion, and loops.
- `UNKNOWN`, timeouts, or bounded search must be explicitly recorded.

**Tool selection principle:** use a model **strong enough for the property**, without pretending every model can prove absolute safety.

## 13. Soundness, Completeness, and Scope: Setting Right Expectations

In static analysis, “sound” usually means **not missing a class of behaviors within the stated model**, in an appropriately conservative direction. A sound analyzer for the “no bugs” property may report many *may-error* paths because it retains states that could occur under approximation.

### 13.1. Two Different Failure Modes

- **False positive (FP):** the tool reports a violation, but in reality the property is not violated within ground truth scope.
- **False negative (FN):** a violation actually exists within the committed scope, but the tool does not report it.

When “the rule found no bugs,” check whether:

1. The rule ran on the right scope.
2. The property is modeled accurately.
3. Whether there are path categories skipped by the tool.
4. The analysis completed.
5. How strong the evidence is.

### 13.2. Soundness Is Always Tied to Assumptions

If an analyzer treats an unknown library method as “does not modify values” when in fact the method has side effects, nullness/ownership conclusions can be wrong. Without modeling reflection/callbacks, a promise of “having checked all execution paths” may be too strong.

Record:

```text
Property:
  No null receiver dereference at analyzed sites.

Assumptions:
  Library X contracts are accurate, no mutation from other threads,
  entrypoints belong to the configured set.

Coverage:
  Production classes in modules A and B;
  reflection/externally loaded plugins are not fully resolved.

Status:
  Complete within stated scope / Incomplete / Unknown.
```

### 13.3. Soundness Does Not Equal “Few False Positives”

A conservative analysis can be sound yet report many false warnings due to over-approximation. A rule with very few warnings might simply be missing most buggy paths. **Low finding counts are not by themselves a sign of a good rule.**

## 14. Precision and Recall: Measuring Rules with Labeled Samples

When designing bug-pattern detection rules, use a fixture set with **reviewed expected labels**:

- **TP (true positive):** real violation detected by the rule.
- **FP (false positive):** valid case reported by the rule.
- **FN (false negative):** real violation missed.
- **TN (true negative):** valid case not reported.

Two common metrics:

\[
Precision = \frac{TP}{TP+FP}
\]

\[
Recall = \frac{TP}{TP+FN}
\]

### 14.1. Calculation Example

Suppose an evaluation set has 20 cases **labeled by human reviewers**, of which 10 are true violations:

| Ground truth | Rule reports | Rule does not report | Total |
| --- | ---: | ---: | ---: |
| Real violation | TP = 9 | FN = 1 | 10 |
| No violation | FP = 2 | TN = 8 | 10 |
| Total | 11 | 9 | 20 |

Then:

\[
Precision = \frac{9}{9+2} \approx 81.8\%
\]

\[
Recall = \frac{9}{9+1} = 90\%
\]

These are **illustrative** numbers, not an empirical evaluation of a specific Java tool.

### 14.2. Results Depend on the Sample Set

If only simple violation cases are chosen, recall can be artificially high. If mostly cases already suspected by the analyzer are chosen, sample precision does not reflect production. Include:

- Direct violation samples.
- Violation samples via helpers, aliases, or branches.
- Safe samples closely resembling violations.
- Samples using real APIs/frameworks.
- Boundary inputs and value types.
- Regressions from previously encountered false positives/negatives.
- JDK and library versions supported by the system.

For some properties without complete labels, **precision/recall cannot be reliably computed automatically**. In such cases report ratios separately on the **reviewed set**, without generalizing to the entire codebase.

### 14.3. Missing Bugs Often Has a Different Cost Than False Warnings

A style rule with many false alarms can be annoying and erode trust. A security rule missing an important path can be far more dangerous. Choose the balance point based on purpose and **FP/FN costs**, rather than applying one universal threshold to all rules.

## 15. Thresholds and Severity Must Be Separated from Property Definitions

Example complexity rule:

> Methods with `cyclomatic complexity > 12` require review.

The threshold `12` is only meaningful once we define the **specific metric and calculation method**. Tools can differ on `switch`, logical operators, `catch`, lambdas, and branches within expressions.

### 15.1. Testing Threshold Boundaries

With policy `metric > 12`:

| Metric | Expectation |
| ---: | --- |
| 11 | No finding |
| 12 | No finding |
| 13 | Finding reported |

With `metric >= 12`, case `12` produces a finding. This is **illustrative** threshold logic; verify how the tool implements comparisons and computes the metric.

### 15.2. Severity Does Not Fix Logic

If a null dereference is reproducible, lowering a finding from `error` to `info` may only change how it is displayed or whether it blocks the build — **it does not make the code safer**.

A rule design profile should separate:

```text
DETECTION:
  Which condition produces a finding?

CLASSIFICATION:
  Which severity/confidence is assigned to the finding?

GATE:
  Which findings block a PR under policy?

SUPPRESSION:
  Which specific exceptions are permitted?
```

### 15.3. Do Not Optimize a Rule by Raising Thresholds Indefinitely

If many methods violate a complexity rule, raising the threshold until warning count drops to 0 **does not prove maintainability increased**. To tune, use codebase data, reviewed cases, FP/FN counts, and concrete goals.

## 16. Exceptions Are Part of the Specification, Not a Last-Minute Patch

Many rules have legitimate exceptions: a composition root is allowed to depend on adapters; generated code may be excluded from style rules; a legacy API has its own ownership mechanism.

However, exceptions must be narrow enough not to hide new violations.

### 16.1. Auditable Exception Template

```yaml
# Governance metadata example, NOT a generic configuration of an analyzer.
exception:
  id: RULE-EXC-042
  rule_id: ARCH-DOMAIN-001
  scope:
    class: com.example.orders.bootstrap.ApplicationWiring
  justification: "Composition root intentionally wires ports and adapters."
  evidence: "Link to architectural decision and actual code review"
  owner: "Module-owning team"
  expires_or_review_at: "Date agreed by organization"
  reopen_when: "Package structure or DI wiring changes"
```

Do not turn an exception for one class into an exclusion for `..orders..` as a whole.

### 16.2. Three Labels Not to Conflate

- **False positive:** the rule reported wrongly within proven scope.
- **Accepted risk:** a violation may be real, but an authorized person temporarily accepts it.
- **Suppression/baseline:** a mechanism preventing results from appearing or blocking per policy.

A suppressed finding **is not automatically proven safe**. An old finding sitting in a baseline does not mean it has been fixed.

### 16.3. Test Outside the Exception Region Too

When adding an exception for `ApplicationWiring`, include cases proving:

1. The dependency is allowed in the exact documented class.
2. A similar dependency in another domain class **is still reported**.
3. The rule has not lost effectiveness due to an overly broad package pattern.

## 17. Rule Test Suites Need More Than Simple Pass/Fail

A good test suite has at least the following categories:

| Fixture Type | Purpose | Example |
| --- | --- | --- |
| **Clear violation** | Verify the detector still works | Direct `System.out.println` in production |
| **Clearly valid** | Do not report on safe cases | Using standard logger |
| **Indirect violation** | Check propagation/alias | `System.out` via `PrintStream` alias |
| **Valid near-miss** | Verify FP reduction | String containing the text `System.out.println` |
| **Threshold boundary** | Verify operators/thresholds | Metric 11/12/13 |
| **Scope boundary** | Verify packages/modules | `domain.internal` and `src/test` |
| **Exceptional path** | Verify CFG exceptional edges | Stream read throws before close |
| **Library/framework** | Verify summaries/models | PreparedStatement, DI, wrappers |
| **Generated/bytecode** | Verify actual input artifacts | Records, annotation processors |
| **Incomplete** | Verify inconclusive status | Timeout or missing classpath |
| **Regression** | Prevent rule bugs from recurring | Fixed FP/FN cases |
| **Canary CI** | Confirm the rule actually blocks | A new violation in a sandbox PR |

### 17.1. Do Not Use a Single Test as Proof the Rule Is Correct

If a test has one direct-call violation case and the rule catches it, it could still happen that:

- The rule falsely flags comments.
- The rule misses aliases.
- The rule does not run on other modules.
- The rule is broadly suppressed.
- The rule does not fail CI when policy requires.

A quality rule must test both **detection accuracy** and **pipeline operation**.

### 17.2. Labels Must Be Based on the Specification

A case with `System.out` via an alias should only be labeled **FN** if the rule **commits to catching all writes to stdout**, not if the spec only forbids **direct calls**. Do not judge a tool with a “bug” label broader than the rule’s stated scope.

## 18. Designing Independent and Understandable Java Test Fixtures

Fixtures should be small, have one main cause, and keep expected metadata alongside the rule ID.

### 18.1. Simple Pair of Cases for Nullness

**Expected violation:**

```java
final class NullRulePositive {
    static int length(String value) {
        if (value == null) {
            System.out.println("missing");
        }
        return value.length();
    }
}
```

**Expected valid:**

```java
final class NullRuleNegative {
    static int length(String value) {
        if (value == null) {
            return 0;
        }
        return value.length();
    }
}
```

Condition: `value` may be null according to the test contract. If the tool defaults to treating parameters as non-null, configure/annotate the fixture appropriately. **Evidence that the rule ran properly is not just class names Positive/Negative**, but diagnostics matching expectations.

### 18.2. Pair of Cases for SQL

**Suspicious when caller passes untrusted data:**

```java
static void unsafe(Connection connection, String input)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name='" + input + "'";
    try (Statement statement = connection.createStatement()) {
        statement.executeQuery(sql);
    }
}
```

**Separating value from syntax:**

```java
static void safer(Connection connection, String input)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name=?";
    try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {
        statement.setString(1, input);
        statement.executeQuery();
    }
}
```

If the rule is **taint from HTTP request to SQL**, these two methods alone **are not sufficient** as a complete fixture because parameter `input` is not automatically marked as a source in every analyzer. Add a caller receiving a request or an appropriate source model, and state clearly whether it tests **source-sink flow** or only **SQL string concatenation pattern**.

### 18.3. Exceptions Do Not Mean “No Bug”

If exception handling in a fixture hides an error by catching broadly and continuing, the test may succeed without verifying the property. Always specify **the observable event**: finding ID, location, finding count, exit code, or genuine JUnit behavior.

## 19. Writing Tests for the Rule Itself, Not Just for the Application

Suppose there is a rule testing API:

```java
interface RuleEngine {
    List<Finding> analyze(String javaSource);
}

record Finding(String ruleId, int line, String message) {}
```

This is an **illustrative interface to describe a test harness**, not a built-in API of Checkstyle, PMD, SpotBugs, or SonarJava.

With the hypothetical test harness:

```java
@Test
void directConsoleCallIsReported() {
    String source = """
            class Example {
                void run() {
                    System.out.println("ok");
                }
            }
            """;

    List<Finding> findings = engine.analyze(source);
    assertTrue(findings.stream().anyMatch(
            f -> f.ruleId().equals("JAVA-CONSOLE-001")));
}

@Test
void textMentionDoesNotTriggerRule() {
    String source = """
            class Example {
                String doc = "System.out.println";
            }
            """;

    List<Finding> findings = engine.analyze(source);
    assertFalse(findings.stream().anyMatch(
            f -> f.ruleId().equals("JAVA-CONSOLE-001")));
}
```

In a real project, `engine` must be implemented, JUnit imports added, parse errors handled, and **diagnostic locations** checked as well, not just presence/absence of a finding. Do not copy this snippet as a runnable test suite without an implementation.

### 19.1. Assert Accurately While Avoiding Brittleness

Assert:

- Correct rule ID.
- Target line/construct reported.
- Expected finding count if the rule has a clear contract.
- No finding reported on negative cases.
- Context/trace containing decisive steps if the rule provides them.

Avoid asserting full message strings containing versions or absolute paths when those details are not part of a stable contract. A punctuation change in a message should not fail semantic tests, unless formatting itself is what is being tested.

### 19.2. Golden Tests and Snapshots

Some analyzers save JSON/SARIF/text output for fixtures and compare against a snapshot. This is a good way to catch unintended changes, but has risks:

- A snapshot approved with “approve all” after a refactor can legitimize FNs.
- Line numbers or formatting changes fail tests even when semantics did not change.
- Tool version upgrades lead to different messages/fingerprints.

When updating a snapshot, review **which findings were added, lost, or changed path**, rather than blindly overwriting expected files.

### 19.3. Rule Mutation Testing

You can verify a rule is sensitive enough by intentionally:

- Removing a null guard in a safe fixture.
- Changing `PreparedStatement` to string concatenation in a fixture.
- Adding a domain → infrastructure dependency.
- Adding a wildcard import to an in-scope file.

If a transformation that **should create a violation** still lets the analyzer pass, that is a signal the rule or pipeline lacks capability. Mutations must be performed in fixtures/sandboxes, never introducing real bugs into production code.

## 20. Metamorphic Test Cases (*Metamorphic Testing*)

When a complete oracle for every input is unavailable, certain transformations preserve or alter properties in predictable ways.

Example for the rule forbidding direct `System.out.println`:

| Transformation | Prediction if rule relies on symbol/AST | What is being tested |
| --- | --- | --- |
| Add comment containing `System.out.println` | No new finding | Not confusing comments |
| Add string literal containing similar text | No new finding | Not confusing strings |
| Rename unrelated local variable | Finding unchanged | Not relying on meaningless text |
| Move direct call into another method in same scope | Finding appears at new location | Scope and detector |
| Move source to intentionally excluded package | Per exclusion policy | Scope |
| Replace direct call with standard logger | Finding disappears | Target rule |
| Change Java whitespace/formatting | Semantic result unchanged | Anti-brittleness |

### 20.1. Do Not Use Wrong Metamorphic Relations

If the requirement is **forbid all stdout writes**, replacing `System.out.println` with `PrintStream out = System.out; out.println` must still be reported. If the rule only forbids direct calls, that may be an out-of-scope case.

Metamorphic expectations always depend on the **written specification**, not on wishes after seeing the output.

## 21. Triaging and Improving Rules Based on Counterexamples

When a rule reports wrongly, do not fix it by disabling the entire rule. Identify the category of issue:

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Flags comments/strings | Text matching too coarse | Use AST/symbols |
| Misses aliases | Missing dataflow | Expand alias model or narrow claim |
| Reports null after guard | Loss of path sensitivity | Improve transfer/join or document limit |
| Misses leak on throw | Missing exceptional CFG | Add exceptional edges and tests |
| Reports on generated code | Scope/exclusion inconsistent | Define generated policy clearly |
| Misses SQL source | Missing source/framework model | Add source and integration tests |
| Flags every `PreparedStatement` as injection | Sink/sanitizer semantics too coarse | Distinguish SQL syntax from bound values |
| Rule passes when selecting no classes | Empty selection/scope | Check imports and fail-on-empty |
| Finding disappears after upgrade | Rule/config/coverage changed | Compare same revision and golden cases |

### 21.1. Regression Cases Are a Rule Asset

Each confirmed FP/FN should yield a small fixture with:

```text
TEST_CASE_ID:
RULE_ID:
SOURCE_REVISION_OR_FIXTURE:
EXPECTED_FINDINGS:
GROUND_TRUTH_REASON:
MINIMAL_REPRODUCTION:
ANALYZER_VERSION:
LIMITATIONS:
```

Keep this test long-term to prevent regressions during rule refactors or parser/compiler model upgrades.

### 21.2. When Not to Modify the Rule

If a case lies **outside the published contract scope** (for instance, a native library the tool does not claim to analyze), immediate implementation may not be necessary. However, clearly document the limitation so users do not infer the rule covers that scenario.

If a warning is a **real bug** that the team cannot fix right away, that is a governed accepted risk/baseline, not a false positive.

## 22. Workflow for Bringing a Rule into IDE, Build, and CI

A rule can pass on fixtures yet fail to run in the real pipeline. Verify the entire operational path:

```mermaid
flowchart LR
    Q["Spec + rule ID"] --> V["Rule fixtures"]
    V --> C["Compile / import right source"]
    C --> A["Analyzer invoked"]
    A --> F["Findings + analysis status"]
    F --> E["Severity / gate policy"]
    E --> J["CI job conclusion"]
    J --> M["PR review / required check"]
```

### 22.1. IDE

- Use the right plugin/inspection profile version.
- Open a violating fixture and confirm the rule appears.
- Check that suggestions/quick fixes do not alter code meaning unexpectedly.
- If the IDE does not report, check project index/classpath, source scope, and rule configuration.

### 22.2. Maven

Example:

```bash
mvn -B clean verify
```

This command only runs analyzers **configured and bound to the lifecycle**. It does not automatically enable all of PMD, SpotBugs, Checkstyle, Error Prone, or taint scanners.

Verify:

- Plugin and version.
- Goal/phase.
- Rule profile/ruleset and properties.
- Classpath/JDK, source set.
- Logs showing the rule actually ran.
- Whether build failure is tied to findings.

### 22.3. Gradle

Similarly, verify that the analyzer task is registered and **actually in the task graph** of the CI command. Running `gradle test` does not by itself prove a custom static analysis task ran.

### 22.4. Canary: Intentionally Introduce a Small Violation

In a repo/test branch where you have permission:

1. Run on a clean version.
2. Insert a violation belonging to the rule under test.
3. Run the **exact same command**.
4. Confirm the right finding ID/location.
5. Confirm exit code/job failure if policy requires.
6. Confirm the required check blocks merge if that is the gate’s promise.
7. Revert the fixture and confirm the job is clean.

Do not use compilation errors as proof that an analyzer is working. Do not put dangerous security payloads into deployed code just to test a rule.

### 22.5. Incomplete Analysis Must Not Be Treated as Zero Defects

If the scanner times out, lacks classpath, or skips modules, the result must be recorded as **INCOMPLETE/UNKNOWN** per policy. A green job caused by a wrapper swallowing exit codes or skipping the scanner is not a conclusion that “all properties passed.”

## 23. Reusable Rule Design Document Template

```yaml
# Specification template example, NOT the schema of a specific tool.
rule:
  id: JAVA-NULL-001
  title: "Do not dereference a receiver that may be null"
  motivation: "Reduce NPEs on request handling paths"

  quality_requirement: >
    Avoid NullPointerException from dereferences where valid inputs
    or valid call paths can make the receiver null.

  property:
    subject: "Method dereference receiver"
    quantifier: "for_all_feasible_paths"
    forbidden_state: "receiver == null"

  scope:
    module: "orders-service"
    source_set: "production"
    entrypoints: "configured_and_reviewed"
    library_models: "versioned_summaries"

  analysis:
    representation:
      - "CFG"
      - "nullness dataflow"
      - "interprocedural summaries when available"
    exceptional_edges: "included"
    alias_precision: "documented"

  finding:
    trigger: "may_be_null_at_dereference"
    classification: "potential_issue"
    evidence:
      - "source_or_callsite"
      - "path_constraints"
      - "dereference_location"

  exceptions:
    require_reason: true
    require_scope: true
    require_review: true

  test_plan:
    positive: ["missing_guard", "guard_without_return"]
    negative: ["guard_then_return", "non_null_parameter_contract"]
    adversarial: ["alias_guard", "library_return", "exceptional_path"]
    incomplete: ["missing_summary", "timeout"]
```

This template connects **requirement → model → finding → test**. The YAML keys are illustrative of how to write a spec; translate them into the real analyzer’s config/API when implementing.

### 23.1. A Good Rule Spec Has Acceptance Criteria

Example:

```text
Acceptance criteria:
  AC1: Catches the missing_guard fixture.
  AC2: Does not report the guard_then_return fixture.
  AC3: Reports clear location and path summary.
  AC4: Does not PASS when import scope is empty due to misconfiguration.
  AC5: In CI, adding a new violating fixture causes the job to fail.
  AC6: If a library summary is missing, records limitations/inconclusive.
  AC7: Exceptions do not hide findings outside allowed classes.
```

These criteria can be independently reviewed and tested; much better than “the rule needs to be accurate.”

## 24. Rule Review Workflow Before Real-World Deployment

A practical design/review sequence:

1. **Identify motivation:** what is the consequence of violating the property?
2. **Write a falsifiable statement:** what state or dependency makes the requirement false?
3. **Lock scope:** module, entrypoints, Java version, test/generated code, and dependencies.
4. **Choose semantics and model:** AST, bytecode, CFG, dataflow, taint, ownership, solver.
5. **Define rule trigger:** may/must level, finding type, rule ID, required evidence.
6. **Create positive/negative fixtures:** at least one clear case per dimension.
7. **Create hard and boundary cases:** aliases, exceptions, null, overflow, reflection, wrappers.
8. **Run tests on a pinned tool version:** verify diagnostics and completion status.
9. **Measure on ground-truth samples:** precision/recall if data is sufficient; analyze concrete FPs/FNs.
10. **Review exceptions:** small scope, evidence, owner, and review date.
11. **Run an end-to-end canary:** detector → report → build → CI → gate.
12. **Version and monitor:** store config, baseline, regressions, and spec reopening conditions.

### 24.1. Do Not Wait for “Zero False Positives” Before Deploying

For many program properties, **achieving both perfect precision and recall across all general Java code is unrealistic**. You can deploy a rule in *advisory* mode first, collect feedback, and only later use it as a gate.

The key condition is being honest about **scope, limitations, and how to handle warnings**. A rule with moderate precision that helps review potential security paths is still valuable if users understand it **does not automatically confirm exploitability**.

## 25. Practice Exercises with Solutions

### Exercise 1 — Turning a Slogan into a Property

**Prompt:** “Code must be maintainable.”

**Task:** write a specific, checkable property.

**Suggested answer:** “In `src/main/java`, methods whose cognitive complexity exceeds the rule’s defined threshold must be reported for review.” Specify the metric/version, scope, and `>` vs `>=` boundary. This is a **proxy for maintainability**, not proof that a method has bugs.

### Exercise 2 — Quantifiers and Counterexamples

**Prompt:** “No domain class may depend on an infrastructure implementation.”

**Task:** write a minimal counterexample.

**Suggested answer:** a pair where `DomainPolicy` in the domain package has a field or constructor parameter of type `JdbcRepository` in infrastructure is enough to falsify `∀ c∈Domain, d∈Infrastructure: ¬Depends(c,d)`.

### Exercise 3 — AST or Dataflow?

**Prompt:** a detector reports every source file containing the text `System.out.println`, including in comments.

**Task:** explain the FP and how to improve it.

**Suggested answer:** text matching does not distinguish comments/strings from calls. Use AST and symbol resolution for a **direct-call rule**. If the goal is all output via aliases, dataflow is needed; do not claim AST direct-call covers aliases.

### Exercise 4 — Overly Coarse NPE Rule

```java
static int length(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

**Task:** should possible null dereference be reported at `length()`?

**Suggested answer:** no, according to the described execution paths: the `null` branch returns, and all remaining paths preserve `value != null`. If the tool reports it, check nullness semantics, path sensitivity, and contracts of surrounding code.

### Exercise 5 — Missing CFG Exceptional Edges

```java
InputStream in = Files.newInputStream(path);
in.readAllBytes();
in.close();
```

**Task:** why is the rule “a method containing close is safe” wrong?

**Suggested answer:** `readAllBytes` can throw an exception before `close`. Exceptional CFG, ownership, and OPEN state on exit paths must be considered. `try-with-resources` is a typical fix direction.

### Exercise 6 — False Negative Due to Missing Taint Source

**Prompt:** the analyzer only marks HTTP query parameters as sources, but untrusted data also arrives from a message queue.

**Task:** how should the spec/rule be fixed?

**Suggested answer:** identify the source in the threat model, add a queue consumer model and corresponding fixture, then run regressions. Do not use “no findings” to prove consumers are safe.

### Exercise 7 — Distinguishing Severity from Detection

**Prompt:** a rule accurately detects a SQL injection pattern, but its severity is lowered from high to info.

**Task:** does lowering the level fix the violation?

**Suggested answer:** no. It may change display and quality gates, but it does not change code semantics. Fix SQL construction or evaluate whether the warning is accurate/feasible, then record the decision.

### Exercise 8 — Evaluating Precision/Recall

**Prompt:** on a labeled set of 20 cases, a rule has TP=9, FP=2, FN=1, TN=8.

**Task:** compute precision and recall.

**Suggested answer:** precision `9/(9+2)=9/11≈81.8%`; recall `9/(9+1)=9/10=90%`. These are only numbers on the labeled set; do not generalize when the sample is unrepresentative.

### Exercise 9 — Tests with Only Positive Cases

**Prompt:** a rule catches a direct `System.out.println`, but has no negative fixtures.

**Task:** what is missing?

**Suggested answer:** add comment/string literals, standard logger, out-of-scope code, aliases (if committed to support), missing-symbol cases, and finding location tests. Catching one positive case does not prove the rule does not falsely report.

### Exercise 10 — Empty Selection Set

**Prompt:** an architecture rule selects `..domain..` but the code was refactored to `..core..`, and the tool reports nothing.

**Task:** what conclusion is reasonable?

**Suggested answer:** check imports/class selection; do not treat the architecture as compliant. Update the pattern or make the rule fail when a required class group is empty; re-test with an intentional violating dependency.

### Exercise 11 — SQL Parameterization

**Prompt:** a rule forbids any request value from reaching any `PreparedStatement`.

**Task:** why is this specification prone to FPs?

**Suggested answer:** binding request data into SQL placeholders as **values** is an important defense mechanism. The rule needs to distinguish dynamically constructed SQL strings from separately bound parameters, and understand that identifiers cannot be bound like ordinary values.

### Exercise 12 — Overly Broad Exception

**Prompt:** to ignore one composition root, a team excludes all of `..application..` from an architecture rule.

**Task:** what is the problem and how to fix it?

**Suggested answer:** overly broad exception scope can hide new bad dependencies across many classes. Scope the exception to the specific class/dependency, along with justification, owner, and review date; test that a similar violation outside the exception region is still caught.

### Exercise 13 — Canary Does Not Prove Gate

**Prompt:** a violation matching the rule is inserted, the analyzer reports a finding, yet the CI job stays green and the PR can still merge.

**Task:** what is the conclusion?

**Suggested answer:** the detector may be working, **the blocking gate has not been proven**. Check severity thresholds, `failOnViolation` or exit code mapping, step `continue-on-error`, required checks, and branch protection; re-run after fixing.

### Exercise 14 — UNKNOWN Is Not Safe

**Prompt:** a solver times out, outputs no counterexample, and the pipeline prints “0 issues.”

**Task:** what status should be recorded?

**Suggested answer:** `INCONCLUSIVE/INCOMPLETE` per taxonomy, along with timeout and scope; do not upgrade it to `PROVED SAFE`. Re-run or supplement with another verification method.

### Exercise 15 — Choosing Between Syntactic Rule and Semantic Property

**Prompt:** the team wants “every resource owned by a method is closed,” but the current rule checks “every method must contain the text `close`.”

**Task:** which concept should be fixed first?

**Suggested answer:** fix the **property specification and ownership model** first; then design typestate along CFG/exceptions/transfers. Searching for the text `close` is too coarse a proxy, causing both false positives and false negatives.

### Exercise 16 — Conclusions After Testing

**Prompt:** a rule detects 100% across 20 simple fixtures and CI passes. Someone claims “the rule is always right on any Java program.”

**Task:** critique this claim.

**Suggested answer:** unreasonable. A finite sample proves results on the sample, not all paths involving reflection, aliases, concurrency, dynamic loading, and libraries. Record tool/version, scope, limitations, unexamined areas, and add representative tests.

## 26. Checklist Before Accepting a New Rule

- [ ] Quality goal is clearly stated, not just a slogan.
- [ ] Property has **target, quantifier, conditions, and counterexamples**.
- [ ] Module/source set/entrypoint scope is defined.
- [ ] Appropriate Java semantics and library contracts are included.
- [ ] Model chosen with right strength: AST, bytecode, CFG, dataflow, taint, or symbolic.
- [ ] Limitations regarding aliases, reflection, callbacks, concurrency, and native code are stated if relevant.
- [ ] Rule ID, severity, and trigger are not confused with quality gates.
- [ ] Both **direct violation** and **direct valid** cases exist.
- [ ] **Near-miss**, threshold boundary, exceptional path, or interprocedural cases exist where appropriate.
- [ ] Cases exist verifying the rule does not accidentally pass when scope is empty.
- [ ] Regressions exist for previously encountered FPs/FNs.
- [ ] Evaluation evidence does not auto-label without reviewing ground truth.
- [ ] Precision/recall, if reported, states the sample set and selection method.
- [ ] Exceptions/suppressions have narrow scope and traceable justification.
- [ ] Incomplete/unknown analyses are not treated as “no bugs.”
- [ ] IDE, build, and CI actually run the rule on the right source/classpath.
- [ ] Canary proves finding, exit status, and gate if it is a mandatory rule.
- [ ] Owner, version, and process for updating the spec after code/tool changes exist.

## 27. Summary

1. **Quality requirements do not turn into rules on their own.** Properties must be described with scope, semantics, quantifiers, and a concrete counterexample form.
2. **Property specification differs from rule implementation.** A rule may detect only part of a violation class; document the actual coverage level.
3. **Choose models according to properties:** AST for structure, bytecode for dependencies, CFG/dataflow for state, taint for source–sink, and symbolic execution for path conditions.
4. **Correctness is tied to assumptions:** callers, libraries, nullness, aliases, exceptions, threads, reflection, and runtime configuration can alter conclusions.
5. **Rule testing must include positive, negative, boundary, near-miss, regression, and canary cases**; catching one violation does not prove a rule is perfect.
6. **Both false positives and false negatives must be measured and analyzed.** Low finding counts or ratios on a biased sample do not measure rule quality.
7. **Thresholds, severity, baselines, suppressions, and quality gates are distinct layers.** Tweaking config to eliminate warnings does not make code safe by itself.
8. **Incomplete/UNKNOWN results must preserve their undetermined status.** Having no bug reports is only meaningful within the scope where the analyzer actually ran and completed.
9. **Rules must evolve with the codebase:** version specifications, save evidence, keep exceptions narrow, maintain regression tests, and verify actual behavior in IDE/build/CI.

The most important question when designing a static analysis rule is not “what rules does the tool already have?”, but **“What property of the Java code must hold, what does a counterexample look like, what model suffices to find it, and what test cases would falsify a faulty rule implementation?”**. By answering those questions, a team can turn quality slogans into concrete, maintainable checks with clearly published boundaries.
