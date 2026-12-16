# PMD and Structural and Semantic Rules by Individual Rule Capability

In a Java project, a `pmd check` command may point out an empty `catch` block, an unused local variable, a high-complexity method, or an error-prone API call. Because these warnings all come from **PMD**, learners easily assume they are all proven by the exact same dataflow analysis algorithm. In reality, that is not the case.

**PMD is a static analysis platform with many different rules.** Some rules only walk the **abstract syntax tree (AST)**; some need **symbols, types, or name resolution**; some compute **structural metrics**; and others leverage additional semantic information provided by the framework. The capability of a **specific rule** determines what a warning proves, not merely the "PMD" label.

This lesson belongs to the **Java Tools** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. Its goal is to situate PMD within the broader picture of Java source/bytecode static analysis, from program representations, rule precision, and reading false positives to IDE, Maven, Gradle, and CI configuration.

> **Core principle:** PMD can check many kinds of rules, yet **you must not infer that every PMD rule analyzes control flow, interprocedural dataflow, taint, or all execution paths**. Read the exact definition, premises, and limits of each rule.

## Learning Objectives

After this lesson, you can:

1. Explain that PMD analyzes Java primarily from **source**, using a parser/AST and supplementary information depending on the rule.
2. Distinguish **syntactic/structural**, **symbol/type-aware**, **heuristic/metric**, and deeper semantic reasoning rules.
3. Read rule ID, description, priority, message, code location, and applicability conditions to understand what a warning means.
4. Write and configure a small ruleset for a Java project without assuming every rule shares the same coverage.
5. Understand PMD's limitations regarding **nullness, taint, aliasing, exception flow, and interprocedural analysis** compared with specialized tools.
6. Analyze false positives, false negatives, scan-scope errors, and how to verify a rule with **violating / non-violating** examples.
7. Build a PMD check workflow across IDE, build, and CI with reporting, quality gates, and execution evidence.

## 1. What Is PMD and What Kinds of Problems Does It Solve?

**PMD** is a rule-based source inspection ecosystem. For Java, it reads code, analyzes structure, and produces findings according to enabled rules. Depending on version, PMD supports multiple languages as well as capabilities like copy-paste detection via a separate component, **CPD (Copy/Paste Detector)**.

Java PMD is commonly used to detect:

- **Suspicious code patterns**: empty `catch` blocks, careless exception handling, risky API usage.
- **Unnecessary code**: declarations or code segments unused under rule conditions.
- **Maintainability/design rules**: overly complex methods, high branch counts, poor responsibility splits.
- **Style/best practices**: patterns that hurt readability or violate project conventions.
- **Some security- or multithreading-related patterns** when corresponding rules exist.

It must be emphasized: these are **purpose categories**, not a claim that every rule in a category acts as a safety prover for all executions.

### 1.1. Identifying PMD Output

A PMD finding typically carries these attributes:

| Field | Meaning | Reading Note |
|---|---|---|
| **Rule ID / rule name** | Identifies the exact detection rule | More important than category name |
| **Message** | Describes the condition the rule deems a violation | Not always proof of a runtime bug |
| **Location** | File, line/column, or AST span | Where the rule attaches the warning, not necessarily the bug origin |
| **Priority** | Priority level defined by the rule/configuration | Does not default to bug probability or CVSS |
| **Rule description** | Premises and patterns the rule looks for | Must be read before calling a false positive |
| **Configuration/properties** | Thresholds, exceptions, or rule options | Different configurations can produce different results |

A program can have 0 PMD findings and still contain NPEs, SQL injection, or deadlocks that **the actual ruleset and models do not detect**.

## 2. How Does PMD Differ from the Java Compiler?

The `javac` compiler transforms valid Java code into bytecode and catches language/type errors required by compilation. PMD reads code to check additional **quality rules or bug patterns** not necessarily forbidden by Java.

Example:

```java
final class OrderService {
    void notifyAdmin() {
        try {
            sendNotification();
        } catch (RuntimeException ignored) {
            // No logging, no handling, no rethrow.
        }
    }

    private void sendNotification() {
        throw new IllegalStateException("simulated failure");
    }
}
```

The code **compiles**, even though the empty `catch` block swallows the failure. A rule such as **`EmptyCatchBlock`** (if enabled and matching the version's conditions) can warn here.

However, "empty catch block" does not always imply a **business bug**. Sometimes a program is designed to ignore a specific exception; in such cases, explain and verify the contract rather than merely editing code to silence the warning.

### 2.1. PMD Does Not Execute Code

When PMD traverses source, it does not invoke `notifyAdmin()` or trigger a real exception. It analyzes a **representation of the program**. Therefore:

- It can detect suspicious patterns in rarely executed code.
- It needs no specific test inputs per statement.
- It can produce **false positives** when a rule uses general heuristics yet the project has valid exceptions.
- It can miss bugs needing runtime/heap/call-graph models unsupported by the rule.

Static analysis and dynamic testing should **complement each other**; do not use one result to replace every other layer of evidence.

## 3. Conceptual Pipeline When PMD Analyzes Java

Simplified processing flow:

```text
        [Repository / Java source files]
                       |
              include / exclude
                       v
                [Java parser]
                       |
                       v
        [AST + symbol/type information
            if needed and available]
                       |
                       v
           [Configured rules]
             /        |       \
        AST rule   symbol   metric/API
             \        |       /
                       v
                 [Violations]
                       |
             suppressions/filters
                       v
             [Report: XML/text/...]
                       |
                [Build / CI gate]
```

These steps are a **conceptual model**, not a promise that PMD always constructs full CFGs, call graphs, or dataflow states for every rule.

### 3.1. Why Is the AST Well Suited to Many Rules?

An AST represents structure like:

```text
MethodDeclaration
  └── Block
      └── TryStatement
          ├── TryBlock
          └── CatchClause
              └── Block
                  └── (no statements)
```

A rule checking empty `catch` blocks can locate `CatchClause` nodes and inspect the block content. It **does not need to run the program** or map every heap object to recognize that structure.

Similarly, a complexity rule can count control constructs using a defined metric. This offers **speed and explainability**, without turning the metric into certain proof of a bug.

### 3.2. What Do Types and Symbols Add?

Consider:

```java
void add(java.util.Set<String> names, String name) {
    names.add(name);
}
```

Looking only at the name `add` is insufficient to know whether this is an operation on `Set`, an overload in a custom class, or another API. Type and symbol information help a rule distinguish:

- Which class/interface does the receiver belong to?
- Which method can be called under **static resolution**?
- Which variables are locals, parameters, or fields?
- Do two identifiers with the same name refer to the same symbol?
- What annotations or contracts appear in source/classpath?

Yet having types/symbols **does not automatically allow** inferring how sensitive data propagates across 10 methods or every runtime side effect.

## 4. Four Levels of Rule Capability: Do Not Equate Them

Capability can be viewed along a spectrum, not a rigid ladder:

| Information Level | Question the Rule Can Answer | Example Rule Type | What Remains Unproven |
|---|---|---|---|
| **AST structure** | Is a syntactic node/structure present? | Empty catch block | Whether the branch is feasible or a bug occurs |
| **Symbol / type-aware** | Which symbol, type, or API is referenced? | Unused local, API usage check | All interprocedural execution paths |
| **Metric / heuristic** | Does structure exceed a threshold or look suspicious? | Cyclomatic complexity, duplicate literals | That the program is definitely broken |
| **Deep semantic analysis** | What invariants hold for state/dataflow at use sites? | Nullness/taint/typestate rules if the tool models them | Any behavior outside the model and tool scope |

**Each PMD rule has different premises.** A rule may combine AST, type information, or other data. Never assume it performs **full path-sensitive, context-sensitive, interprocedural analysis** unless documentation/implementation says so.

### 4.1. Two Meanings of "Semantics"

- **Understanding API/type semantics**: recognizing which API is called and knowing the receiver's type.
- **Proving execution semantics**: on every path to a sink, whether a variable can be null, whether a resource was closed, or whether input was properly sanitized.

A rule of the first kind can report more accurately than keyword matching, yet does not automatically reach the second level.

## 5. Example 1 — `EmptyCatchBlock`: Detect Structure First, Check Contract Second

Pattern:

```java
static void saveQuietly(DataStore store, String key) {
    try {
        store.save(key);
    } catch (IllegalStateException ignored) {
        // Empty: a rule may treat this as swallowing an error.
    }
}
```

In this example, `DataStore` is an assumed application interface:

```java
interface DataStore {
    void save(String key);
}
```

If the rule is enabled and the `catch` block meets its criteria, PMD can report a warning at `catch`.

**What can be inferred:** structurally, the catch block has no normal executable statements handling the error.

**What cannot yet be inferred:** every call to `saveQuietly` encounters an exception; ignoring the exception definitely violates business requirements; or the failure causes transaction loss.

### 5.1. Analyzing per Contract

- If `store.save` throwing `IllegalStateException` is an error that must reach the caller, **rethrow it**, wrap it with cause, or handle it per designed policy.
- If the failure is an expected ignorable case, **document why**, test that behavior, and see how the rule/config supports expressing this.
- If code merely adds `System.out.println` to satisfy the rule without handling the error properly, the warning may vanish yet **business quality does not improve**.

Illustrative fix matching a contract that forbids swallowing errors:

```java
static void save(DataStore store, String key) {
    try {
        store.save(key);
    } catch (IllegalStateException failure) {
        throw new IllegalStateException("Cannot save key: " + key, failure);
    }
}
```

This option corresponds to the assumed contract. In systems handling sensitive data, avoid writing secrets or customer data into messages/logs.

## 6. Example 2 — `UnusedLocalVariable`: Using Symbols, Not Just Names

```java
static int total(int price, int count) {
    int subtotal = price * count;
    int temporary = subtotal + 1;
    return subtotal;
}
```

`temporary` is declared and assigned yet has **no subsequent read** in the example. A rule like **`UnusedLocalVariable`** can flag the unused variable even though the code compiles.

### 6.1. Why Searching Variable Name Strings Is Insufficient

```java
final class Names {
    private int value;

    int method(int value) {
        int copy = value;
        {
            int other = copy;
            return other;
        }
    }
}
```

`value` in `this.value` is a field, whereas `value` in the parameter is a different symbol. Locals in blocks also have distinct **scopes**. A rule must rely on parsed representation and valid symbol references, rather than counting string occurrences in source.

### 6.2. "Unused" Does Not Mean Deleting the Line Is Safe

```java
static int compute(Counter counter) {
    int unused = counter.incrementAndGet();
    return 42;
}
```

The variable `unused` may not be read, yet the **call** `incrementAndGet()` has a side effect. Deleting the entire line can alter behavior. If only the effect is needed, keep:

```java
static int compute(Counter counter) {
    counter.incrementAndGet();
    return 42;
}
```

Depending on the rule and configuration, the unused-local warning disappears; yet the reviewer must still confirm **the side effect is desired**. This is an important example: rules help spot signs of redundancy without proving every refactor following a suggestion preserves semantics.

## 7. Example 3 — Complexity Is a Design Signal, Not a Runtime Bug

```java
static int shippingFee(int zone, boolean express, boolean fragile) {
    int fee = 10;

    if (zone > 3) {
        fee += 20;
    }
    if (express) {
        fee += 15;
    }
    if (fragile) {
        fee += 5;
    }

    return fee;
}
```

A **Cyclomatic Complexity** rule computes a metric from decision points as defined by the tool, checking whether a method has too many branches relative to a threshold.

### 7.1. Metrics Can Vary Across Tools and Versions

Cyclomatic complexity is commonly related to:

\[
V(G)=E-N+2P,
\]

in a CFG model with `E` edges, `N` vertices, and `P` connected components under corresponding assumptions. However, **tool rules often compute from program structure using specific conventions**, which can differ in how they count `switch`, short-circuit boolean logic, `catch`, lambdas, or pattern matching.

Therefore, **do not hand-calculate and assert an exact PMD score** without checking the rule documentation and version in use.

### 7.2. Proper Meaning of the Finding

- A method with many decisions can be **hard to understand, test, or maintain**.
- A short method with low complexity **can still have SQL injection**.
- A high-complexity method may contain necessary state logic, be well tested, and be under review.
- Lowering the metric by carelessly splitting methods can introduce coupling or break business coherence.

Thus, complexity rules are **heuristic measures** requiring code review, not a conclusion that "this method is wrong".

## 8. Example 4 — API and Type Usage Can Help Rules, Yet Has Limits

```java
static void addName(java.util.Set<String> names, String name) {
    names.add(name);
}
```

`Set.add` returns a `boolean` indicating whether the set changed. Ignoring the return value **can be valid** if you only want to ensure the element is present. If a rule forbids ignoring **all non-void returns**, it will generate many false positives.

Conversely:

```java
static String normalize(String raw) {
    raw.trim();             // String is immutable; the new value is discarded.
    return raw;
}
```

When `raw != null`, `trim()` does not mutate the original `String` object; if the goal is normalization, this example method **does not do what was intended**. If `raw == null`, it can also throw an NPE.

A rule specialized in **return values of immutable APIs** needs knowledge of `String.trim()`'s contract; it cannot infer this merely from the `String` return type or the name `trim`.

**Important:** these examples illustrate the kinds of information static analysis rules **can** use. Never claim an arbitrary PMD ruleset **will definitely report both cases** without verifying the specific rules.

## 9. Why Does PMD Not Automatically Equal an Interprocedural Taint Analyzer?

Consider the dataflow:

```java
static String fromRequest(String requestValue) {
    return requestValue;
}

static String makeSql(String owner) {
    return "SELECT * FROM users WHERE owner = '" + owner + "'";
}

static java.sql.ResultSet query(
        java.sql.Statement statement, String external)
        throws java.sql.SQLException {
    String value = fromRequest(external);
    String sql = makeSql(value);
    return statement.executeQuery(sql);
}
```

Suppose `external` receives untrusted HTTP input. To prove a SQL injection path under a taint model, the analyzer must understand:

1. `external` is a **source**.
2. `fromRequest` returns the input without sanitizing it.
3. `makeSql` concatenates the value into **SQL structure**.
4. `executeQuery` is a **sink** and the string is used as a SQL statement.
5. Those callees, paths, and runtime conditions are feasible in scope.

This is **interprocedural, dataflow, and sink-context analysis**, fundamentally different from an XPath rule that merely sees `String` concatenation near `executeQuery`.

### 9.1. Are There Security-Related PMD Rules?

PMD may offer **rules checking certain security or error-prone patterns** depending on ruleset/version. However, **a category named "security" is not enough to conclude the tool performs full taint analysis**. To know whether it detects a specific vulnerability, read the **rule documentation, rule code, test cases, and scanned scope**.

When the requirement is broad source-to-sink analysis, you may need specialized tools such as **CodeQL, Semgrep with an appropriate taint mode, or another interprocedural security analyzer**, and still verify their configuration, call graph, and sanitizer handling.

### 9.2. Semantic Fix Rather Than Disabling Rules

With JDBC, a proper approach is using `PreparedStatement` and binding **values**:

```java
static int countByOwner(
        java.sql.Connection connection, String externalOwner)
        throws java.sql.SQLException {

    String queryText = "SELECT id FROM users WHERE owner = ?";
    int count = 0;

    try (java.sql.PreparedStatement statement =
            connection.prepareStatement(queryText)) {
        statement.setString(1, externalOwner);
        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                count++;
            }
        }
    }

    return count;
}
```

This snippet illustrates a measure **preventing input from becoming SQL syntax**. It does not prove every dynamic query part is safe (for instance, input-controlled table/column names still require separate controls).

## 10. Nullness: Local Rules Can Warn, Yet Guards/Paths Decide

Look at two methods:

```java
static int unsafe(String value) {
    return value.length();
}

static int safe(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

If `value` can be null, `unsafe(null)` has an NPE path. `safe` eliminates the null path before dereferencing. A rule that only inspects `value.length()` syntactically cannot distinguish the two cases.

### 10.1. What Information Does a Dataflow Model Need?

A stronger nullness analysis may track:

```text
NULL, NON_NULL, MAYBE_NULL, UNREACHABLE

x = null            -> NULL
x = new Object()    -> NON_NULL if allocation completes
x = y               -> transfer state from y
if (x == null)      -> refine true/false edges
x = call()          -> apply return contract/summary
x.method()          -> check state at program point
```

At the same time, it must check:

- Is `x` a local or a mutable field?
- Does the guard **dominate** the dereference?
- Is there a call mutating the field through an alias?
- Are there exceptional edges, dynamic dispatch, or missing classpath?
- Are infeasible branches retained in the abstraction?

Do not assume every PMD NPE rule implements all mechanisms above. **A rule's capability must be verified individually.**

## 11. Resource Leaks: Having `close()` in the Method Is Not Enough

```java
static int firstByte(java.nio.file.Path path)
        throws java.io.IOException {
    java.io.InputStream in = java.nio.file.Files.newInputStream(path);
    int result = in.read();
    in.close();
    return result;
}
```

If `read()` throws `IOException` after opening the stream, `in.close()` does not run. A rule detecting resource leaks on all paths must inspect **exception edges** and ownership.

Fix pattern when the method owns the resource:

```java
static int safeFirstByte(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.InputStream in =
            java.nio.file.Files.newInputStream(path)) {
        return in.read();
    }
}
```

### 11.1. Do Not Confuse Assurance Levels

- Simple structural rules may find locally created resources lacking a `close()` call in a source region.
- Type-aware rules may recognize specific resource types and close methods.
- Exception/ownership-sensitive rules can analyze exit paths and ownership transfer.
- Alias-aware rules can know `a` and `b` refer to the same resource.

That PMD has **a resource-related rule** does not prove that rule implements all four levels. Check the **rule definition, configuration properties, and test examples**.

### 11.2. Ownership Transfer Is an Important Semantic Exception

```java
static java.io.InputStream openForCaller(java.nio.file.Path path)
        throws java.io.IOException {
    return java.nio.file.Files.newInputStream(path);
}
```

If the contract states the caller receives ownership, not closing the stream in this method **can be completely right**. A rule that does not model ownership transfer may report a false positive. Before suppressing, confirm callers actually close the resource and document the API contract clearly.

## 12. AST-Based Rules Have Their Own Strengths

Some issues fit syntactic rules very well:

- Disallowing empty `catch` blocks per project policy.
- Disallowing forbidden constructs in production packages.
- Requiring specific naming/annotations/conventions.
- Flagging signs of redundant code or excessive branching.
- Checking a clearly risky API pattern when scope is specific enough.

Their advantages:

1. **Easy to explain**: the rule points to the syntactic node/construct triggering the warning.
2. **Relatively fast** compared with whole-program analysis.
3. **Little runtime-state dependency** for purely structural rules.
4. **Suitable for reviewing new code** when team requirements are stated as clear conditions.
5. **Useful in IDE/build** to stop hard-to-maintain patterns early.

Limitations:

1. Syntactic patterns may not correspond to runtime defects.
2. Alternate syntax can evade the rule while keeping the same risk.
3. Missing types/callees/aliases can cause false positives or false negatives.
4. Overbroad prohibition rules can misfire on generated code or APIs with special contracts.
5. An easy-to-read warning **does not by itself prove security impact**.

## 13. Rulesets: Selecting Rules Intentionally

PMD lets you select rules via a **ruleset**. For Java, rules are organized by category; category and rule names can change across major versions, so check the **documentation of your actual PMD version**.

A minimal XML ruleset illustrating how known PMD-ecosystem rules are referenced:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ruleset name="TeamJavaQuality"
         xmlns="http://pmd.sourceforge.net/ruleset/2.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
    <description>
        Selected Java ruleset for reviewing production code.
    </description>

    <rule ref="category/java/errorprone.xml/EmptyCatchBlock"/>
    <rule ref="category/java/bestpractices.xml/UnusedLocalVariable"/>
</ruleset>
```

**Note:** This example illustrates format and how rules are specified. Verify **schema, category/rule names, Java support level, and exact configuration of your installed version** before using. Never assume this syntax is valid across all old/new PMD releases.

### 13.1. Why Enable Only Needed Rules?

Enabling too many rules at once without understanding their meaning can cause:

- Developers flooded with low-relevance style warnings.
- Rules enforcing conditions contrary to real architecture or coding conventions.
- Long-standing findings blocking control over **new violations**.
- Overlapping thresholds or multiple rules reporting the same issue under different names.
- Teams suppressing broadly, accidentally hiding new bugs.

A good policy selects rules by **risk**, **fit with the codebase**, **explainability**, and **actionability**.

### 13.2. Priority Differs from Severity and Confidence

A rule with a higher `priority` as defined by PMD **is not automatically a definite bug**. It is a priority/ranking level configured by the rule or team. Vulnerability severity and conclusion certainty are separate dimensions.

For example, high method complexity may be prioritized for refactoring due to maintainability yet execute properly. A lower-priority NPE may still be a real risk on a rare path.

## 14. Configuring Rule Properties Must Follow Metric Meaning

Some rules have **properties** to adjust thresholds or checking behavior. For complexity, a team may only want warnings when a method exceeds a decision-count cutoff.

Hypothetical XML snippet illustrating the idea:

```xml
<!-- CONCEPTUAL ILLUSTRATION: properties and rules must be verified against PMD version. -->
<rule ref="category/java/design.xml/CyclomaticComplexity">
    <properties>
        <property name="methodReportLevel" value="12"/>
    </properties>
</rule>
```

Verify exact property names, valid values, and metric calculations against your version; do not treat the snippet above as a verified production configuration.

### 14.1. Proper Process for Changing Thresholds

1. Define the **goal**: reduce noise of one rule or reflect an updated architectural standard?
2. Gather a **labeled sample set**: real violations, useful cases, and false positives.
3. Test old/new thresholds on the **same source/ruleset/version**.
4. Inspect which findings disappear, especially real bugs under remediation.
5. Check impact on critical modules rather than counting totals only.
6. Set separate gates for sensitive rules if needed.
7. Monitor after changes and have a rollback plan if misses are discovered.

Changing a threshold does not modify Java code. It only changes the rule's **detection or reporting policy**.

## 15. Running PMD via CLI: Knowing Exact Inputs

In PMD versions with a `pmd check` command interface, an illustrative command:

```bash
pmd check \
  -d src/main/java \
  -R config/pmd/ruleset.xml \
  -f text
```

The `\` line continuation suits POSIX-style shells; in Windows PowerShell/cmd, use your shell's line continuation or write a single line. Older versions can have **significantly different** CLI syntax; do not copy commands without checking your installed version's help.

Configuration meaning:

- `-d` specifies the input source to scan in the CLI example.
- `-R` specifies the ruleset.
- `-f` specifies the report format.
- Options for encoding, auxiliary classpath, caching, error recovery, or output path must be checked for the **installed version**.

### 15.1. "Succeeded" Does Not Mean Scope Is Complete

A CLI command may run with the right ruleset while `src/main/java` is only a small module. If critical code lives in `gateway/src/main/java`, `0 violations` proves nothing about gateway safety.

Record:

```text
tool/version       : PMD version in use
language           : Java
source directories : module A, module B, ...
ruleset            : exact file/hash
included units     : expected Java source files
excluded units     : approved exceptions
analysis errors    : parse/type-resolution errors
report             : path + commit/build ID
```

Do not use **finding count** as the sole signal of completeness.

## 16. PMD in Gradle: Tasks and Source Sets

A common integration uses Gradle's PMD plugin:

```kotlin
plugins {
    java
    pmd
}

pmd {
    ruleSetFiles = files("config/pmd/ruleset.xml")
    ruleSets = emptyList()
}
```

This is a **Gradle Kotlin DSL example** illustrating custom ruleset configuration. Properties, declarations, and `toolVersion` compatibility must be checked against the **actual Gradle/plugin versions**. Do not assume Gradle/PMD are pre-installed or that custom source sets are scanned automatically.

Commonly seen commands:

```bash
./gradlew pmdMain
./gradlew check
```

In multi-project builds, subproject tasks can be invoked correspondingly:

```bash
./gradlew :gateway:pmdMain
```

These commands are **examples only**, not executed in this lesson. To use them, confirm the plugin is applied, tasks exist, inputs are right, and `check` is wired to the desired tasks.

### 16.1. Task Statuses to Distinguish

| Status | Possible Meaning | Verification Needed |
|---|---|---|
| `SUCCESS` | Task finished per Gradle/plugin conventions | Right files/rules/report? |
| `NO-SOURCE` | Task had no inputs per configuration | Should Java sources have been present? |
| `SKIPPED` | Task did not run due to build conditions | Is there an `onlyIf`, disable flag, or profile? |
| `UP-TO-DATE` | Inputs/outputs considered unchanged | Is the input fingerprint trustworthy? |
| `FROM-CACHE` | Reused cached output | Does the cache key cover ruleset/tool/version/classpath? |
| `FAILED` | Task errored or finding gate triggered | Separate policy violations from tool errors |

**Zero warnings** combined with `NO-SOURCE` on a mandatory module is **INCOMPLETE**, not clean.

## 17. PMD in Maven: Plugins and Lifecycle

Maven can run PMD through **`maven-pmd-plugin`**. Conceptual configuration:

```xml
<!-- Illustrative configuration snippet in pom.xml. -->
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-pmd-plugin</artifactId>
            <!-- Pin plugin version per project build policy. -->
            <configuration>
                <rulesets>
                    <ruleset>config/pmd/ruleset.xml</ruleset>
                </rulesets>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Command usable in projects declaring the plugin:

```bash
mvn -B -ntp pmd:check
```

Depending on Maven plugin/version/configuration, inspect report vs. check goals, how executions bind to `verify`, and classpath requirements. **`mvn verify` does not automatically prove PMD ran** if the plugin/goal is not bound to the lifecycle of desired modules.

### 17.1. Multi-Module Maven

A reactor may look like:

```text
root-pom/
  api/
  domain/
  persistence/
  gateway/
```

If the PMD plugin is configured in only one module, or a CI profile excludes `gateway`, `0 violations` in `api` says nothing about `gateway` code.

Verify:

- Effective POM and active profiles of each module.
- Which plugin goals ran and where reports were written.
- `main`, `test`, and generated code scopes.
- Which modules were skipped or lacked sources.
- Whether rulesets and suppressions match CI policy.

## 18. Source-Level PMD and Bytecode-Level SpotBugs Play Complementary Roles

The two tools do not share the same primary input unit:

| Criterion | PMD Java | SpotBugs |
|---|---|---|
| **Primary input** | Java source/AST | JVM `.class`/`.jar` bytecode |
| **Where is it strong?** | Structural rules, code quality, best practices, and rule-dependent API patterns | Bytecode-based bug patterns, flow/stack/semantics per detector |
| **Common drawbacks** | Semantic depth varies by rule; depends on AST/type support | Does not see all source intent directly; bytecode/version/classpath matter |
| **What does a finding prove?** | Condition of a **specific PMD rule** | Condition of a **specific SpotBugs detector** |
| **When does it miss?** | File out of scope, parser error, rule disabled, missing type info | Uncompiled classes, stale artifacts, missing classpath, unsupported detector |

**Never assert** that SpotBugs is always more accurate than PMD or that PMD cannot find any bug SpotBugs finds. Both tools have **different rules and trade-offs**. Real accuracy must be evaluated via **test samples, versions, rule configs, and scope**.

### 18.1. PMD Also Differs from Checkstyle and Error Prone

- **Checkstyle**: typically focuses on coding conventions, style, and structural checks.
- **Error Prone**: Java compiler plugin checking bug patterns during compilation using compiler/type information.
- **SpotBugs**: analyzes bytecode.
- **PMD**: broad source-rule ecosystem with AST, symbol/type utilities, and diverse rules.
- **Specialized taint tools**: may need call graphs, source/sink/sanitizer modeling, and flow tracking.

This classification reflects **prominent approaches**, not an absolute limitation across all versions or rules. Tools can extend capabilities through plugins, new rules, or integrated components.

## 19. A Syntactic Bug Rule Does Not Automatically Prove a Runtime Path

Consider:

```java
static int readLength(String text, boolean fallback) {
    String chosen = text;

    if (fallback) {
        chosen = "available";
    }

    if (chosen == null) {
        return 0;
    }

    return chosen.length();
}
```

A rule that only knows `chosen` once received `text` might suspect "may be null". Yet the `chosen == null` guard with `return` guarantees **every path to the dereference** has `chosen != null` (with no reassignment).

Accurate NPE analysis must examine the **CFG**:

```text
chosen = text
      |
fallback?
 /        \
true      false
 |           |
chosen="available"
 \           /
    join
      |
 chosen == null?
 /           \
true         false
 |             |
return 0    chosen.length()
```

If a tool reports an NPE on the last statement without preserving the guard, it is a false-positive candidate. Do not conclude solely from whether `null` appears in the method.

### 19.1. Fields and Callbacks Are Harder Than Locals

```java
final class Holder {
    String value;

    int length(Runnable callback) {
        if (value == null) {
            return 0;
        }

        callback.run();
        return value.length();
    }
}
```

`callback` can modify the field through an alias; another thread could even change the field without proper synchronization. You must not carry "a local guard suffices" over to mutable fields.

A static analyzer aiming to decide this case may need **heap effect, alias, context, and concurrency assumptions**. Do not demand an AST-only rule prove properties beyond its design scope.

## 20. Writing Custom Rules: AST Visitor vs. XPath Rules

PMD allows developing custom rules; common approaches are **writing rules via PMD's API** or using **AST-based XPath** when the condition fits.

### 20.1. When Is XPath Suitable?

Suppose team policy says: "Do not leave `catch` without statements in production code". You can envision an XPath rule matching `CatchClause` nodes with empty blocks.

Conceptual pseudocode:

```text
select AST CatchClause nodes
where block contains no executable statements
for each match: emit policy violation
```

Note: **this is pseudocode**, not runnable XPath; node names, attributes, and XPath versions depend on the PMD/Java AST in use. When writing real rules, inspect the AST dump of your exact PMD version and test both positive and negative cases.

An XPath rule typically fits when:

- The condition resides in a **local AST region**.
- Little state needs to be modeled across branches or calls.
- It can be expressed clearly via selectors and predicates.
- Accuracy is verified with **fixtures**.

### 20.2. When Do You Need a Java-Based Rule?

When you need to:

- Accumulate substantial data across traversals.
- Cross-check symbols/types or multi-node context.
- Evaluate complex relationships inconvenient in XPath.
- Access specialized analysis APIs supported by the PMD framework.

Java-written rules remain bound by the **API, language level, metadata, and models** of the PMD version. Creating a Java rule does not automatically grant an interprocedural taint engine.

### 20.3. Write a Rule Specification Before Implementation

A specification should include:

```text
Rule name: TeamEmptyCatchPolicy
Purpose: Do not swallow exceptions outside approved cases.
Scope: Production Java source, excluded generated sources per policy.
Positive example: empty catch block, not explicitly approved.
Negative example: catch rethrows with cause, or approved documented handling.
Assumptions: Rule does not prove exception definitely occurs.
Message: "Do not leave catch empty; handle the error or document the exception".
Severity/priority: Per team review process.
Tests: Parse modern Java syntax, nested catch, multi-catch, lambda, comments.
False-positive procedure: Review contract then narrow exception.
```

**Rule tests must not only check pattern-matching code**, they must also confirm **valid code is not flagged** and risky syntactic variants are still caught within capability.

## 21. Why Can a PMD Rule Have False Positives?

### 21.1. Heuristics Do Not Equal Business Contracts

Complexity or naming rules may find code non-conforming while the team has a valid reason. If accurate under the rule's definition, that finding is a **configured policy violation**; calling it a false positive is only fair if the rule **misclassified the condition** or policy was applied to the wrong scope.

Distinguish:

- **True violation, accepted exception**: rule violation exists and is approved.
- **Rule false positive**: code does not violate the actual condition the rule intends to check.
- **Policy mismatch**: the rule behaves as written yet does not fit approved standards.
- **Unknown**: insufficient evidence on code, types, models, or paths.

### 21.2. Missing Type or API Information

A rule matching method name `close()` might mistake calling `close` on two different objects for closing the intended resource. A rule matching `validate` might treat it as a sanitizer even if its implementation only returns a boolean.

Inspect **API semantics and data**, not just method names.

### 21.3. Out-of-Scope Context

A rule may only read the current source file without knowing callees or implementations in another dependency. If it assumes callees have broad side effects or nullable returns, warnings can be false positives. If it assumes too optimistically, real bugs can be missed.

**Never edit code just to appease a rule** if the edit breaks a business contract. Verify the warning first.

## 22. Why Can PMD Miss Real Bugs?

False negatives stem not just from "a weak tool" but from rule/scope design:

1. **Rule not enabled** in the ruleset.
2. **Source file omitted** due to include/exclude or missing task.
3. **Parser lacks syntax support** or hits parse errors.
4. **Missing symbol/type/classpath** prevents resolving APIs.
5. **Bug pattern doesn't match the heuristic** despite dangerous behavior.
6. **Interprocedural, alias, or exceptional-path bugs** exceed the specific rule's capability.
7. **Suppression/baseline/filter** hides new findings.
8. **Task was `SKIPPED`/`NO-SOURCE`** or report came from stale cache/artifacts.
9. **Rule wasn't designed for that bug class**, even if the category sounds relevant.

### 22.1. Example "Zero Findings" Yet Broken Code

```java
final class PermissionCheck {
    static boolean allowed(String role) {
        return "ADMIN".equals(role);
    }

    static void dangerous(String role) {
        boolean checked = allowed(role);
        System.out.println(checked);
        performSensitiveAction();
    }

    static void performSensitiveAction() {
        // Assumed risky operation.
    }
}
```

A "do not ignore return value" rule may stay silent because `checked` was used to print a log. Yet **the check result does not block** the sensitive action.

This illustrates a boundary: checking **return value used** and checking **authorization properly enforced** are two different properties. Even a fully executed static analysis can only conclude about **properties its rules actually model**.

## 23. Distinguishing Pattern Rules, Dataflow Analyzers, and CPD

PMD is also associated with **CPD**, a *code clone detection* tool. This is a distinct problem class:

| Component / Check Type | Question | Data and Limits |
|---|---|---|
| **PMD Java rule** | Is there a rule violation in source? | AST, symbol/type, and rule-specific semantics |
| **Specialized dataflow/taint rule** | Does dangerous data reach a sink on feasible paths? | CFG/call graph/summaries; alias/path/context limits |
| **CPD** | Are two source regions similar by tokens/threshold? | Similarity proves neither bugs nor identical behavior |
| **Architecture rule** | Do classes/packages/modules depend across forbidden layers? | Dependency graph and declared policy |
| **Build dependency analysis** | Which artifact pulls in which artifact? | Manifests/resolution, not CFG |

Because CPD detects clones, **two identical methods** do not automatically mean either causes runtime errors. Conversely, two textually different methods both containing NPEs might not be grouped by CPD.

A dashboard may display PMD and CPD side by side; when reading a finding, always **check the tool/rule type**.

## 24. Evidence-Based PMD Finding Triage

When seeing a finding, avoid two extremes: **fixing immediately without checking contracts** or **suppressing immediately assuming PMD is mere style**.

Recommended workflow:

1. **Identify rule:** name, category, priority, properties, and version.
2. **Read description:** is the rule checking structure, heuristic, or semantics?
3. **Inspect location:** which symbol/method/block is flagged; which module/ruleset?
4. **Examine surrounding code:** branches, side effects, exceptions, API contracts, aliases.
5. **Separate fact from inference:** "empty catch" may be structurally true, while "definite data loss" requires further evidence.
6. **Verify positive:** construct an input/test or prove rule conditions match.
7. **Verify negative:** would a safe variant be falsely flagged?
8. **Decide:** fix code, adjust rule-specific policy, add tests, or narrow justified exception.
9. **Re-run:** compile, test, and run PMD on exact scope; check old and new findings.
10. **Check completeness:** parse failures, skipped modules, stale reports, disabled rules.

### 24.1. Illustrative Triage Table

| Rule/Group | Questions When Reviewing Finding | Good Handling Form |
|---|---|---|
| `EmptyCatchBlock` | Was ignoring the exception intentional? Consequences? | Handle or document clearly; do not hide entire class |
| `UnusedLocalVariable` | Will deleting the local lose side effects? | Behavior-preserving refactor |
| Complexity | Does threshold reflect maintainability goals? | Split responsibilities with tests, or justified waiver |
| API usage | Did the rule resolve the right API and contract? | Use proper API, update rule/model when needed |
| Resource-related | Ownership, exceptional exit, try-with-resources? | Fix real leaks; false positives require evidence |
| Security-related | Does rule have source/sink/taint semantics or syntax only? | Add suitable analysis/tests and review risk |

## 25. Suppressions and Baselines: Avoiding Hiding New Bugs

Suppose `InvoiceService.java` has a reviewed and approved complexity warning. If, to resolve it, the team excludes the whole `billing/**` directory from PMD, all new PMD warnings there may be ignored.

A sound exception decision requires:

- Specific **Rule ID**.
- Narrowest **location/logical finding** supported by the tool.
- Evidence-based **reason**, not just "noisy tool".
- **Owner**, approver, review deadline.
- **Impact on other rules** and production code.
- **Sentinel regression** check so new warnings in the same file/module stay visible.
- **Re-evaluation capability** when code, tools, or rulesets change.

### 25.1. Do Not Treat Suppression as Bug Fixing

```text
Before:
    Rule X reports one warning at Method A.

After:
    @SuppressWarnings (...) covers entire Class A.
    Dashboard shows zero warnings.
```

This outcome **does not prove** Method A is more correct, and can also mask Method B added later. An overly broad exception **reduces visibility**, rather than increasing safety.

### 25.2. Baselines Need Narrow Enough Issue Identifiers

If a baseline keys solely on `(rule, file)`, two distinct warnings in the same file may be conflated. Use logical findings or sufficiently strong fingerprints, classify ambiguous matches, and require review on significant code changes.

## 26. CI Quality Gates: Verify Scope Before Finding Counts

A simple gate:

```text
[Right module built/compiled?]
             |
             v
[PMD task actually executed?]
        /          \
       no          yes
        |           |
  INCOMPLETE   [Right scope/ruleset?]
                  /        \
                 no        yes
                  |         |
             INCOMPLETE  [Parse/rules completed?]
                           /       \
                          no       yes
                           |        |
                      INCOMPLETE  [Raw findings]
                                     |
                             [Approved exceptions]
                                     |
                         Policy violations left?
                               /       \
                             yes       no
                              |         |
                             FAIL      PASS
```

This is a **design model**, not a built-in PMD command. How CI handles exit codes depends on tools, plugins, and policies.

### 26.1. Practical Signals to Check

| Signal | What If Missing? |
|---|---|
| Commit + artifact provenance | Could be reading a report from stale code |
| Source inventory per module | Could miss critical code outside include paths |
| Ruleset/rule IDs | Could see 0 findings because rules are off |
| Parser/type resolution errors | Some rules lack info to run properly |
| Suppression/baseline diff | New findings could be hidden |
| File/class counts, task status | `NO-SOURCE` or `SKIPPED` might be treated as green |
| Quality gate policy | Report shows violations yet wrapper still exits 0 |
| Regression test for fix | Does not prove code behavior was fixed properly |

Do not assume **0 findings = PASS**. Only declare **PASS for the declared scope/rules** after confirming all required units completed and exceptions are valid.

### 26.2. PMD and Tests Should Support Each Other

- PMD reports empty catch → test simulating exception to verify proper handling.
- PMD reports unused variable → test side effects before/after refactoring.
- PMD reports complexity → review and test key business branches.
- PMD reports no NPE → test null inputs and use appropriate nullness analyzer if risk demands.
- PMD reports no SQL injection → verify JDBC parameter binding and run suitable security/taint analysis.

This is using PMD **within its true scope**, avoiding expecting it to replace every verification method.

## 27. Synthesis Scenario: Same "0 PMD Violations" Report, Different Meanings

Suppose a project consists of:

```text
shop/
  api/          50 Java production files
  gateway/      35 Java production files
  billing/      45 Java production files
  total/       130 Java production files
```

Policy requires mandatory PMD rules across all 130 files. Three hypothetical runs:

### 27.1. Run A — Complete Scan

```text
Expected files:               130
Successfully parsed/analyzed: 130
Required rules completed:     yes
New unaccepted findings:        0
Result:                       PASS
```

Accurate statement: 130 files were analyzed under the configured ruleset with zero new policy-violating findings. It does not mean code is free of NPEs or SQL injection outside the ruleset's capability.

### 27.2. Run B — Gateway Module Did Not Run

```text
Expected files:               130
Analyzed:                      95
Skipped gateway:               35
Reported violations:            0
Result:                 INCOMPLETE
```

Cannot declare clean because mandatory files lack results.

### 27.3. Run C — Rule Disabled

```text
Expected files:               130
Analyzed with current rules:   130
Required rule EmptyCatchBlock: DISABLED
Other findings:                 0
Result:                 INCOMPLETE for required policy
```

Files may have been fully parsed yet a **mandatory rule did not execute**. The unit of coverage should be **(file/class, rule)** when verifying specific rules.

### 27.4. Lesson from the Scenario

All three runs can display `0 violations`; only Run A meets **policy-complete** conditions. Run B lacks **file scope**; Run C lacks **rule scope**. Do not solve them by adjusting priorities or adding suppressions.

## 28. Self-Check Exercises

### Exercise 1 — Locating Rule Capability

An AST rule finds empty `catch` blocks. Does it prove every exception at that block is thrown in production? Why?

### Exercise 2 — Compiler and PMD

Code has a local variable assigned and unused, yet Java compiles successfully. Is this contradictory? What kind of PMD rule could flag it?

### Exercise 3 — Side Effects When Deleting Code

```java
int unused = counter.incrementAndGet();
return 5;
```

If PMD reports an unused local, can you safely delete the entire first statement while definitely preserving behavior? What refactor is appropriate if the side effect is required?

### Exercise 4 — Complexity

A method has high complexity. Can you conclude the method has a runtime bug? Give a case where the warning is still valuable for maintainability.

### Exercise 5 — Nullness Across a Guard

```java
if (name == null) return 0;
return name.length();
```

Assume `name` is an un-reassigned local reference. What reasoning should inspect a rule reporting possible NPE on the last line?

### Exercise 6 — Taint

A `Statement.executeQuery(sql)` call uses a string built from external input across three helper methods. Why might a rule scanning `executeQuery` syntax inside one method miss the risk or report falsely? What info is needed?

### Exercise 7 — Resource Leak

```java
InputStream in = Files.newInputStream(path);
int result = in.read();
in.close();
return result;
```

Which condition leads to an unclosed resource? Which API construct fixes it when the method owns the stream?

### Exercise 8 — Rulesets

A team enables `EmptyCatchBlock` and `UnusedLocalVariable`. Can they say the project has been thoroughly checked for SQL injection and concurrency safety? Why?

### Exercise 9 — Source vs. Bytecode

PMD source scan passes on `gateway`, yet SpotBugs only has `api` classes. Can we conclude every module has bytecode bug analysis results? What must be checked?

### Exercise 10 — Threshold Property

A team raises the complexity threshold to reduce warnings. Does program behavior change? What evidence is needed before applying project-wide?

### Exercise 11 — Custom Rule

You want to forbid a simple AST pattern in production code. When can XPath suffice? Name cases needing a Java rule or a more specialized semantic tool.

### Exercise 12 — Annotation Suppression

A developer adds `@SuppressWarnings("all")` to a class with one style warning. Why shouldn't this be accepted immediately? Does PMD understand that key by default?

### Exercise 13 — CI Scope

PMD reports 0 violations, yet `gateway:pmdMain` reports `NO-SOURCE` while that module has 35 required Java files. What is the right gate status?

### Exercise 14 — Triage

PMD reports an unfamiliar rule. Describe at least five verification steps before deciding to fix or suppress.

### Exercise 15 — Four Finding Groups

Distinguish: `EmptyCatchBlock`, `CyclomaticComplexity`, source-to-SQL taint, and CPD duplicate block. What evidence does each need, and do they equate to runtime bugs?

### Suggested Answers

- **Exercise 1:** No. The AST shows an empty `catch` structure, not that an exception definitely occurs at runtime or that ignoring it violates business requirements.
- **Exercise 2:** No contradiction. Java permits many valid constructs that breach coding guidelines. A rule like `UnusedLocalVariable` can detect this.
- **Exercise 3:** No, because `incrementAndGet()` has a side effect. If incrementing the counter is needed, keep `counter.incrementAndGet();` and remove the unused local.
- **Exercise 4:** No. Complexity signals branch count/maintenance difficulty; useful when a method is long, branch-heavy, and hard to test-cover, without proving a runtime bug.
- **Exercise 5:** Reaching `length()` requires `name != null`, and the local does not change, so the receiver is non-null. Verify CFG, symbols, and absence of reassignment.
- **Exercise 6:** Needs source, propagation through helpers/returns, string construction, sink, sanitization/parameter binding, call graph, and feasible paths.
- **Exercise 7:** `read()` throwing `IOException` after opening the stream skips `close()`. If owned by the method, use `try (InputStream owned = Files.newInputStream(path)) { return owned.read(); }`.
- **Exercise 8:** No. Those two rules check specific properties and do not cover general SQL taint or concurrency safety.
- **Exercise 9:** No. Source and bytecode inputs differ, and SpotBugs lacks `gateway` classes; check build outputs, tasks, classpath, and module scope.
- **Exercise 10:** No; thresholds only alter rule reporting. Needs sample corpus, risk levels, list of hidden findings, priority rules, and testing on the same version/scope.
- **Exercise 11:** XPath suits local AST conditions. Complex symbols/types may need Java rules; flow-sensitive/interprocedural taint may need a specialized engine.
- **Exercise 12:** Overly broad scope can hide new warnings. Semantics of `"all"` depend on compiler/analyzer and version; do not assume PMD handles it identically to every tool.
- **Exercise 13:** `INCOMPLETE`: a required module was not analyzed despite an empty report. Check task wiring, source sets, and inventory.
- **Exercise 14:** Identify rule/version, read description/properties, inspect code and contracts, verify positive path/AST, test negative false-positive cases, check scope, then fix/suppress.
- **Exercise 15:** `EmptyCatchBlock` is structural; `CyclomaticComplexity` is a metric; taint needs source–propagation–sink; CPD detects similarity. None of these groups proves all runtime bugs from its name alone.

## 29. Checklist for Applying PMD Properly

- [ ] Understand **PMD primarily reads Java source**, not confusing it with a bytecode analyzer.
- [ ] Know the exact **rule ID, category, priority, properties, and version**.
- [ ] Distinguish **AST patterns, symbol/type information, metric heuristics, and semantic analysis**.
- [ ] Do not assume every rule has **CFG, path sensitivity, alias analysis, or interprocedural taint**.
- [ ] Rulesets include only rules **matched to project standards and risks**.
- [ ] Have **positive and negative** examples to verify rules/thresholds.
- [ ] When fixing unused locals, check **side effects** of initializers.
- [ ] When fixing empty catch blocks, check the **error-handling contract**.
- [ ] When handling complexity, treat it as a **maintainability signal**, not a definite bug.
- [ ] When seeing security/resource warnings, assess **source/sink, ownership, exceptional paths, scope, and actual rule capability**.
- [ ] Verify PMD CLI or Maven/Gradle plugins run on the **right source sets, modules, and rules**.
- [ ] Never treat unexpected `NO-SOURCE`, `SKIPPED`, or parser errors as "clean".
- [ ] Tie reports to the right **commit, ruleset, Java/PMD version, and classpath**.
- [ ] Suppressions/baselines are **narrow**, owned, and do not hide new findings.
- [ ] PMD is combined with **compilers, tests, SpotBugs/taint/architecture analysis** when risk requires.
- [ ] CI quality gates distinguish **PASS/FAIL/INCOMPLETE**, not merely counting violations.

## 30. Summary

**PMD is a collection of static analysis tools and rules; its strength and precision must be evaluated per rule.** For Java, many rules rely on the **AST** to recognize code structures, some need symbol/type information, and some apply metrics/heuristics. Never infer that because a warning comes from PMD the tool proved all execution paths, modeled the full heap, or tracked data across multiple calls.

When reading a PMD finding, identify **the property the rule actually checks**, code evidence, Java context, and tool scope. For properties requiring deep data/state analysis such as taint, aliasing, interprocedural NPEs, or resource ownership on exceptional paths, verify that the corresponding rule has sufficient capability while using **testing or specialized tools** when appropriate.

In IDEs, Maven, Gradle, and CI, PMD is only useful when configured with the right **ruleset, source sets, modules, versions, reports, and completion status**. A 0-warning report does not prove safety if rules are disabled, inputs are excluded, or tasks did not run. The destination is **well-understood warnings, root-cause fixes, and complete verification of committed scope**, not merely making dashboards show fewer alerts.
