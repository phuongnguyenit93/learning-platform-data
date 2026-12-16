# Creating Positive, Negative, and Boundary Test Cases

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, learners study static analysis of Java source code and bytecode, from control-flow graphs (CFGs), data flow, and abstract interpretation to bug detection and security risk rules. When bringing tools into IDEs, builds, and CI, a rule is only useful if we can **test that it raises warnings when necessary and stays silent when the program genuinely does not violate the property**.

This lesson belongs to the **Rule Design and Testing** chapter, titled **“Creating Positive, Negative, and Boundary Test Cases”**. We will learn how to design small, verifiable Java *test fixtures* with **clear expected outcomes**; how to test data paths, branching conditions, interprocedural calls, and libraries; and how to interpret discrepancies between actual results and the *test oracle*.

A static rule can work on a simple example yet fail when encountering a guard, an overwrite assignment, an overload, an exception path, or an external API. Therefore, the goal of testing is not to collect as many code snippets as possible, but to build a **fixture suite that separates scenarios prone to true positives, false positives, and false negatives** with intentional coverage.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **positive fixtures**, **negative fixtures**, and **boundary fixtures** from TP, FP, FN, and TN outcomes.
2. Define a *test oracle* for a rule: rule ID, location, finding count, data path, and applicability conditions.
3. Design Java sample pairs differing in **only one key characteristic**, helping determine whether a rule understands semantics accurately.
4. Create fixtures for null dereference, division by zero, SQL injection, resource leaks, and interprocedural taint.
5. Test **flow sensitivity**, **path sensitivity**, **call context**, **heap aliases**, **exceptional exits**, and library summaries.
6. Select boundary cases by data domain, CFG, Java operators, language version, and analysis scope.
7. Distinguish *no finding* due to safe code from *no finding* because the scanner was disabled, skipped, timed out, or lacked classpath.
8. Build a test harness reading scanner output and comparing against expectations using appropriate matching rules.
9. Use mutation, metamorphic testing, and regression fixtures to detect drift after modifying rules.
10. Integrate rule tests into build/CI without lowering coverage or turning exceptions into a way to hide bugs.

## 2. What Are Positive, Negative, and Boundary Fixtures?

A **positive fixture** is a program snippet known to **violate the property the rule is designed to detect**, within the scope the rule is required to support. Its *oracle* requires the rule to produce a finding.

A **negative fixture** is a program snippet known **not to violate that property** under stated assumptions. The oracle requires the rule **not to produce a finding for the rule under test** at the tested site.

A **boundary fixture** tests the edge between the two: data at limits, a slightly altered guard, a last assignment, an exception, an alias, or an API with a special contract. **Boundary fixtures are not positive or negative by default**; each boundary fixture still requires its own oracle.

| Fixture Type | Verified Ground Truth | Expectation for the Rule |
| --- | --- | --- |
| **Positive** | Real violating path exists in scope | Report matching finding |
| **Negative** | No violation of the tested kind exists | Do not report matching finding |
| **Boundary-positive** | Boundary condition makes the bug possible | Report finding |
| **Boundary-negative** | Boundary condition blocks the buggy path | Do not report finding |
| **Unresolved/unknown** | Insufficient evidence or outside target capability | Do not force positive/negative label; handle separately |

### 2.1. Positive Does Not Mean “Test Runs Successfully”

In ordinary testing, “positive test” sometimes means valid input and successful execution. In **bug-detection rule testing**, a positive fixture typically contains **an intentional bug**.

For example, a positive fixture for NPE may contain a `null` dereference call. If the rule detects it accurately, **the rule test passes**, even though running that program on the JVM would throw an exception.

### 2.2. Positive Differs from True Positive

- **Positive fixture:** a label **assigned upfront by the test suite designer** according to ground truth.
- **Positive prediction:** the scanner actually emits a finding.
- **True positive (TP):** a positive prediction matching a real violation.
- **False negative (FN):** a real violation exists but the scanner fails to find it.
- **False positive (FP):** the scanner reports on a case verified to have no violation.
- **True negative (TN):** the scanner stays silent on a case verified to have no violation.

Test labels must rely on **program semantics and contracts**, never inferred backward from the output of the scanner under test.

## 3. Write the Rule Specification Before Writing Fixtures

Suppose we are designing a conceptual rule named `possible-null-dereference`. A minimal specification should answer:

| Question | Example Answer |
| --- | --- |
| **Property** | Do not dereference an expression that may be `null` |
| **Targets** | Local variables, parameters, returns, field accesses? |
| **Information sources** | `null` assignment, nullable contracts, flow from callers? |
| **Reporting location** | The dereference expression, e.g., `name.length()` |
| **Java version scope** | Source/bytecode levels supported by the tool |
| **Required sensitivity** | Flow-sensitive, possibly path-sensitive |
| **Interprocedural context** | Track arguments/returns across methods? |
| **Exclusions** | Respect guards, `requireNonNull`, summaries? |
| **Expected certainty** | Definite finding or “may occur”? |
| **Out of scope** | E.g., multi-threaded data races not yet supported |

Without a specification, it is hard to tell whether an “unexpected” warning is an **implementation FP** or **the rule behaving correctly under a different policy**.

### 3.1. Difference Between a Rule Bug and Out-of-Scope Behavior

A scanner performing only *intraprocedural* nullness may not know which caller passes `null`. If a fixture requires reasoning across three methods while the specification does not support it, the rule not reporting **is not necessarily an implementation bug within its stated scope**.

Still, if the pipeline’s goal is finding interprocedural NPEs, that remains a **detection capability gap** to document. Do not change ground truth to “safe” just because the rule lacks support.

### 3.2. When Must Caller Assumptions Be Declared?

A Java method may have preconditions:

~~~java
static int length(String input) {
    return input.length();
}
~~~

If the contract requires `input != null` and all callers obey it, the dereference may conform to the contract. Without such a contract, a call `length(null)` causes an NPE.

Therefore, the fixture must state clearly whether it tests an **implementation under valid callers**, an **API contract**, or **the possibility of any caller passing arbitrary data**.

## 4. Test Oracle: What to Check Besides “Warning Present”?

A good oracle typically records:

~~~text
Fixture ID: NULL-001
Rule ID: possible-null-dereference
Expected: 1 finding
Primary location: expression "name.length()"
Source semantics: name assigned null immediately before use
Required scope: Java source/main or equivalent bytecode
Expected flow: null assignment -> dereference
Configuration: rule enabled, no suppression
~~~

This is a **conceptual data template**, not mandatory syntax of a specific scanner.

### 4.1. Levels of Result Matching

| Assertion Level | Checks | Risk If Used Alone |
| --- | --- | --- |
| **At least one finding** | Did the rule emit a warning? | May report wrong location/rule |
| **Right rule ID** | Property being tested | May still report wrong line |
| **Right primary location** | Expression actually violating | Line drift when adding code |
| **Right finding count** | No duplicate/extra warnings | Tools may merge or split per contract |
| **Right source/sink trace** | Required data-flow path | Trace format changes across engines |
| **Right severity/confidence** | Policy metadata | Brittle when changing profiles/versions |
| **No other findings for rule** | Checks precision within fixture | Requires clear rule scope |

**Do not always lock down full message text.** If a tool rewords phrasing while rule/location/logical path remain right, exact string matching can break even though analysis did not change. Choose assertion strictness according to testing goals.

### 4.2. Do Not Use Line Numbers as the Sole Identifier

Adding imports or running a formatter shifts lines; an oracle relying purely on `file:line` is very fragile. Use **location markers**, method signatures, rule IDs, or fingerprints and map markers to lines when running tests.

Only use markers if your fixture framework and scanner **actually preserve** them; do not assume every tool automatically understands expectation comments.

### 4.3. Positive Tests Must Detect the Right Bug

A fixture containing an NPE plus missing braces may cause a multi-rule scanner to emit a Checkstyle warning, passing an “at least one warning” test even though the **nullness rule never ran**.

Thus, oracles must check the exact **rule/category** and minimize violations outside the target of the sample.

## 5. Three Principles for Building Trustworthy Fixtures

### 5.1. Compilable Under the Selected Java Version

If the target is nullness or taint, a fixture that fails to compile due to missing imports or syntax errors is not a useful test for the data-flow engine, unless **intentionally testing parser errors**.

Example to avoid:

~~~java
// Invalid if UnknownType declaration is missing.
static void test(UnknownType value) {
    value.method();
}
~~~

Because `UnknownType` is missing, the scanner may stop at a resolution error. To test behavior with opaque libraries, supply **appropriate stubs/contracts** in fixtures or metadata as supported by the tool.

### 5.2. One Primary Change per Pair

Positive and negative fixtures should differ in only one key detail, such as adding a guard, changing `Statement` to `PreparedStatement`, or adding `try-with-resources`.

If you simultaneously rename methods, swap frameworks, delete modules, and add annotations, you will not know why the finding disappeared.

### 5.3. Verify Ground Truth Independently of the Scanner

You can use:

- CFG/path condition reasoning.
- Version-verified API contracts.
- Unit tests reproducing exceptions in isolation.
- Compiler/type checker for syntactic constraints.
- Code review and evidence-backed data-flow walkthroughs.

**Running a test without crashes does not prove no bugs exist** across all inputs; negative fixtures should have arguments covering all paths within the considered scope, not just one execution.

## 6. Basic Positive Fixture: Direct Null Dereference

A minimal Java positive fixture:

~~~java
final class NullPositiveDirect {
    static int run() {
        String name = null;
        return name.length(); // EXPECT: possible-null-dereference
    }
}
~~~

At the last statement, `name` definitely has the value `null`. The JVM will throw `NullPointerException` if executed.

Oracle:

~~~text
Rule: possible-null-dereference
Positive site: NullPositiveDirect.run, name.length()
Expected finding count for this site: 1
Ground truth: name == null at dereference
~~~

A rule claiming local nullness support that misses this sample may have an implementation bug, misconfiguration, or not have run. Investigate before labeling the result an engine FN.

### 6.1. Case Where Null Only Arrives from Caller

~~~java
final class NullPositiveCall {
    static int lengthOf(String value) {
        return value.length();
    }

    static int trigger() {
        return lengthOf(null);
    }
}
~~~

Real failing path:

~~~text
trigger()
  -> lengthOf(null)
  -> value == null
  -> value.length()
  -> NullPointerException
~~~

This fixture is suitable for **interprocedural argument propagation**. A local checker that does not track callers may not report it. Therefore, mark **requires interprocedural analysis** in the sample’s metadata.

### 6.2. Avoid Stacking Multiple Unnecessary Dereferences

If the goal is **one** NPE at `name.length()`, keep only one dangerous site. Adding `name.trim()` beforehand throws an exception at `trim()`, making `length()` unreachable and invalidating the oracle at the second site.

## 7. Negative Fixture: Guard Eliminating the Null Path

Place a negative fixture next to the positive one:

~~~java
final class NullNegativeGuard {
    static int run(String name) {
        if (name == null) {
            return 0;
        }

        return name.length(); // EXPECT: no null-dereference finding
    }
}
~~~

Proof:

1. If `name == null`, the program returns 0 before dereferencing.
2. Reaching `name.length()` rules out the `name == null` branch.
3. Within the scope of an unreassigned local parameter in this example, `name != null` at the dereference.

An appropriately flow/path-sensitive rule should not report NPE here.

### 7.1. Guard After Dereference Has No Effect

~~~java
final class NullBoundaryLateGuard {
    static int run(String name) {
        int n = name.length(); // EXPECT: possible NPE
        if (name == null) {
            return 0;
        }
        return n;
    }
}
~~~

Moving the guard **after** the use changes ground truth. This is a very useful **boundary-positive** fixture: the rule must not simply detect `if (name == null)` anywhere in the method and conclude safety.

### 7.2. Guards via Logical Operators

~~~java
final class NullBoundaryShortCircuit {
    static boolean safe(String name) {
        return name != null && name.length() > 0;
    }

    static boolean safeViaOr(String name) {
        return name == null || name.length() > 0;
    }
}
~~~

Both expressions are safe with respect to `name.length()` thanks to **short-circuit evaluation**:

- For `&&`: if `name == null`, the left side is false, and the right side is not evaluated.
- For `||`: if `name == null`, the left side is true, and the right side is not evaluated.

A positive sample for operator order:

~~~java
static boolean unsafeOrder(String name) {
    return name.length() > 0 && name != null; // EXPECT: possible NPE
}
~~~

**Do not mistakenly label `name == null || name.length() > 0` positive**: that is a common classification error when searching only for the string `name.length()` while ignoring control conditions.

## 8. Nullness Boundary Fixtures: Overwrites and Flow Sensitivity

A **flow-sensitive** analyzer must consider **values at exact program points**, rather than just checking whether a variable could ever be null anywhere in the method.

### 8.1. Positive: Overwritten with Null Right Before Use

~~~java
final class NullFlowPositive {
    static int run(String name) {
        name = "safe";
        name = null;
        return name.length(); // EXPECT: NPE finding
    }
}
~~~

### 8.2. Negative: Dangerous Value Overwritten with Non-Null

~~~java
final class NullFlowNegative {
    static int run(String name) {
        name = null;
        name = "safe";
        return name.length(); // EXPECT: no NPE finding
    }
}
~~~

The difference is the **last reaching definition**. A flow-insensitive rule might merge all assignments and report an FP on the negative fixture; a rule looking only at declarations might miss the positive fixture.

### 8.3. Boundary Case of Exception-Based Guards

~~~java
import java.util.Objects;

final class NullRequireNonNull {
    static int run(String name) {
        Objects.requireNonNull(name, "name");
        return name.length(); // EXPECT: no NPE at this line
    }
}
~~~

If `name` is null, `requireNonNull` **intentionally throws an exception before the dereference**. A checker with an accurate model for `Objects.requireNonNull` can conclude there is no null dereference at `length()`, even though the method can still throw NPE **at the precondition check**. Oracles must distinguish **violation location** from **policy accepting intentional precondition exceptions**.

### 8.4. Empty Value Boundary Case

~~~java
static int length(String value) {
    return value.length();
}
~~~

`""` is a non-null `String`; calling `length()` returns 0. Do not treat an empty string as null. To test NPE, oracles must check **reference nullness**, not string contents.

## 9. SQL Injection Fixtures: Source, Propagation, and Sink

In taint analysis, a rule typically models:

~~~text
Untrusted source
  -> propagation (assign, return, field, call)
  -> optional sanitizer/validator
  -> dangerous sink
~~~

A fixture must clarify **who controls the input data**. Merely naming a parameter `input` does not ensure the scanner knows it is an untrusted source; source annotations, framework models, or entry points defined in the test harness may be needed.

### 9.1. Positive: Untrusted Data Concatenated into SQL

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlPositive {
    static void find(Statement statement, String requestName)
            throws SQLException {

        String sql =
                "SELECT id FROM users WHERE name = '" + requestName + "'";

        statement.executeQuery(sql); // EXPECT: SQL-injection finding
    }
}
~~~

**Explicit assumption:** `requestName` comes from an HTTP request or untrusted source marked by the harness/model. The program has a data path from source to executed SQL text.

If the scanner has no taint-source model for this method, it might not report even though **the risk condition under the assumption is still true**. In that case, check fixture metadata and capabilities rather than altering the oracle to match output.

### 9.2. Negative: Parameterizing Values with PreparedStatement

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

final class SqlNegative {
    static void find(Connection connection, String requestName)
            throws SQLException {

        String sql = "SELECT id FROM users WHERE name = ?";

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, requestName);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    // Read data.
                }
            }
        }
    }
}
~~~

For queries using **parameter binding for values**, `requestName` is not concatenated into SQL syntax at the sink. A taint rule for **SQL string concatenation** should not report an injection path for this value.

**Limitation:** `PreparedStatement` does not automatically solve authorization, query logic, or cases constructing dynamic clauses from identifiers. The oracle only asserts safety for **the bound-value injection property** in this example.

### 9.3. Boundary-Positive: trim Is Not an SQL Sanitizer

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlTrimPositive {
    static void find(Statement statement, String requestName)
            throws SQLException {

        String normalized = requestName.trim();
        String sql =
                "SELECT id FROM users WHERE name = '" + normalized + "'";

        statement.executeQuery(sql); // EXPECT: injection finding
    }
}
~~~

`trim()` only handles whitespace; it does not separate data from SQL syntax. A model labeling `trim()` as an unconditional safe sanitizer can create **false negatives**.

### 9.4. Boundary-Negative: Taint Overwritten

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlOverwriteNegative {
    static void find(Statement statement, String requestName)
            throws SQLException {

        String sql = requestName;
        sql = "SELECT id FROM public_items";

        statement.executeQuery(sql); // EXPECT: no source-to-sink injection
    }
}
~~~

At the sink, `sql` holds a reassigned SQL constant. A flow-insensitive rule may falsely report just because `requestName` was once assigned to `sql`, ignoring that the subsequent assignment killed the taint flow.

## 10. Boundary: Blocking Values Does Not Mean Blocking Identifiers

Some parts of SQL **cannot be replaced with value placeholders** in normal `PreparedStatement` usage, such as dynamic table names or column names.

### 10.1. Positive: Raw Identifier Injection

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlIdentifierPositive {
    static void order(Statement statement, String orderByColumn)
            throws SQLException {

        String sql = "SELECT id, name FROM users ORDER BY " + orderByColumn;
        statement.executeQuery(sql); // EXPECT: risky dynamic SQL identifier
    }
}
~~~

If `orderByColumn` is user-controlled, direct concatenation into SQL is risky. Do not suggest passing a column name as a value parameter and expecting it to alter `ORDER BY` syntax.

### 10.2. Negative: Finite Allowlist, Input Cannot Pick Arbitrary Syntax

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlIdentifierNegative {
    static void order(Statement statement, String userChoice)
            throws SQLException {

        final String column;
        if ("name".equals(userChoice)) {
            column = "name";
        } else if ("id".equals(userChoice)) {
            column = "id";
        } else {
            throw new IllegalArgumentException("Unsupported sort column");
        }

        String sql = "SELECT id, name FROM users ORDER BY " + column;
        statement.executeQuery(sql); // EXPECT: no identifier injection
    }
}
~~~

Safety argument: `column` can only be the **source constants** `"name"` or `"id"` on paths reaching the sink; other inputs are rejected. A rule that fails to track the relationship between guards and assignments may report an FP.

**Note:** The oracle is “no **SQL identifier injection**” in this example, not “all SQL queries are safe against every kind of bug.”

## 11. Testing Flow Across Methods, Callers, and Returns

An interprocedural taint rule must track how data moves through arguments, returns, and method summaries.

### 11.1. Positive: Helper Only Changes Representation, Does Not Remove Taint

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlInterproceduralPositive {
    static String normalize(String value) {
        return value.trim();
    }

    static String queryFor(String requestName) {
        return "SELECT id FROM users WHERE name = '" +
                normalize(requestName) + "'";
    }

    static void run(Statement statement, String requestName)
            throws SQLException {

        statement.executeQuery(queryFor(requestName));
        // EXPECT: source-to-sink injection through helper calls
    }
}
~~~

Assuming `requestName` is a configured source, if the rule promises interprocedural propagation support, this positive fixture tests the path:

~~~text
requestName
  -> normalize(parameter)
  -> normalize(return)
  -> queryFor(return)
  -> Statement.executeQuery
~~~

### 11.2. Negative: Helper Returns a Fixed Value

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlInterproceduralNegative {
    static String queryFor(String requestName) {
        return "SELECT id FROM public_items";
    }

    static void run(Statement statement, String requestName)
            throws SQLException {

        statement.executeQuery(queryFor(requestName));
        // EXPECT: no injection flow from requestName
    }
}
~~~

Despite having the same signature, the return value does not depend on `requestName`. A simplistic summary like “any argument can taint any return” would produce an FP here.

### 11.3. Context Sensitivity: Same Helper, Two Calls

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlContextCases {
    static String identity(String value) {
        return value;
    }

    static void run(Statement statement, String requestName)
            throws SQLException {

        String fixed =
                identity("SELECT id FROM public_items");

        String risky =
                identity("SELECT id FROM users WHERE name = '" +
                        requestName + "'");

        statement.executeQuery(fixed); // EXPECT: no taint finding here
        statement.executeQuery(risky); // EXPECT: taint finding here
    }
}
~~~

**Two separate assertions:** one negative on the constant query, one positive on the source-containing query. If the analyzer merges both call contexts of `identity`, it may report an FP on `fixed`, or due to a wrong summary miss an FN on `risky`.

### 11.4. Avoid Multiple Sinks Making Oracles Ambiguous

Do not just write “one warning in file” if the file has two call sites. Bind expected diagnostics **to each sink**; this is an important test of location quality and data-flow traces.

## 12. Testing Aliases and Heap Flow

Java data paths can pass through fields and object aliases:

~~~java
final class Box {
    String value;
}
~~~

### 12.1. Positive: Same Object Written and Read

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class HeapPositive {
    static void run(Statement statement, String requestSql)
            throws SQLException {

        Box first = new Box();
        Box alias = first;

        alias.value = requestSql;
        statement.executeQuery(first.value);
        // EXPECT: taint finding if requestSql is untrusted SQL text
    }
}
~~~

`first` and `alias` reference the **same object**, so writing through `alias.value` affects reading through `first.value`. An analyzer that does not track heap flow may miss the real path.

### 12.2. Negative: Two Independent Objects

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class HeapNegative {
    static void run(Statement statement, String requestSql)
            throws SQLException {

        Box first = new Box();
        Box second = new Box();

        second.value = requestSql;
        first.value = "SELECT id FROM public_items";

        statement.executeQuery(first.value);
        // EXPECT: no taint finding from requestSql at this sink
    }
}
~~~

The taint path reaches only `second.value`, while the sink reads `first.value`. An abstraction that merges both allocation sites can generate an FP on the negative fixture.

This is a **test of object sensitivity/points-to precision**, not a guarantee that every analyzer supports this level of distinction.

### 12.3. Boundary: Field Mutation via Callee

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class HeapCallPositive {
    static void store(Box box, String input) {
        box.value = input;
    }

    static void run(Statement statement, String requestSql)
            throws SQLException {

        Box box = new Box();
        store(box, requestSql);
        statement.executeQuery(box.value);
        // EXPECT: taint through callee heap effect
    }
}
~~~

A summary recording only the **return value** of `store` (which returns `void`) while ignoring side effects breaks the real data path. This fixture tests modeling of **heap mutation**, not just argument-return flow.

## 13. Resource Leak: Resource Ownership and Exception Paths

A resource leak rule must understand **where the resource is opened, who owns it, and whether it is closed on all required paths**.

### 13.1. Positive: Opening InputStream Without Closing

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class ResourcePositive {
    static int firstByte(Path path) throws IOException {
        InputStream stream = Files.newInputStream(path);
        return stream.read(); // EXPECT: possible resource leak
    }
}
~~~

If `newInputStream` opens the resource successfully, the method is obliged to close it yet fails to do so. This fixture is positive for rules tracking stream ownership.

Do not claim *every* engine reports it; outcomes depend on the rule and model of `Files.newInputStream`, yet ground truth for the missing close is clear.

### 13.2. Negative: try-with-resources

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class ResourceNegative {
    static int firstByte(Path path) throws IOException {
        try (InputStream stream = Files.newInputStream(path)) {
            return stream.read(); // EXPECT: no resource-leak finding
        }
    }
}
~~~

`try-with-resources` guarantees calling `close()` upon leaving the block after successful resource creation, even when `read()` throws an exception.

A checker that does not model try-with-resources/exceptional control flow may report an FP.

### 13.3. Boundary-Positive: Close After a Throwing Operation

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class ResourceExceptionPositive {
    static int firstByte(Path path) throws IOException {
        InputStream stream = Files.newInputStream(path);
        int value = stream.read(); // May throw IOException.
        stream.close();
        return value; // EXPECT: leak on exceptional path
    }
}
~~~

On the normal path, `close()` exists. However, if `read()` throws `IOException`, `close()` is skipped. This fixture catches rules that merely check for the word `close` without building an exceptional CFG.

### 13.4. Boundary: Ownership Transfer

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class ResourceOwnershipTransfer {
    static InputStream openForCaller(Path path) throws IOException {
        return Files.newInputStream(path);
    }
}
~~~

The method returns the stream to the caller. A checker with the contract **caller owns returned resource** may **not treat this as a leak in the current method**. Yet if the caller fails to close it afterward, a bug still exists at a wider scope.

**Do not automatically label every resource-returning method negative**: verify the ownership policy, how the tool represents the contract, and how callers actually use it. This is a *boundary fixture* needing clear metadata.

## 14. Arithmetic Fixtures: Division by Zero and Guard Conditions

### 14.1. Definite Positive

~~~java
final class DivisionPositive {
    static int run() {
        int denominator = 0;
        return 100 / denominator; // EXPECT: division-by-zero
    }
}
~~~

### 14.2. Negative with Well-Placed Guard

~~~java
final class DivisionNegative {
    static int run(int denominator) {
        if (denominator == 0) {
            throw new IllegalArgumentException("zero denominator");
        }

        return 100 / denominator; // EXPECT: no division-by-zero
    }
}
~~~

If execution reaches division, `denominator != 0`. The exception is thrown **intentionally** to enforce a precondition, not as a division-by-zero error at the division.

### 14.3. Boundary-Positive: Checking the Wrong Value

~~~java
static int wrongGuard(int denominator) {
    if (denominator < 0) {
        throw new IllegalArgumentException("negative");
    }

    return 100 / denominator; // EXPECT: possible division by zero
}
~~~

The guard excludes negative numbers yet **fails to exclude 0**. This boundary fixture is more valuable than repeating a constant 0 positive because it forces the rule to understand branch conditions accurately.

### 14.4. Boundary-Negative: Divide Only When Denominator Is Positive

~~~java
static int guardedPositive(int denominator) {
    if (denominator <= 0) {
        return 0;
    }

    return 100 / denominator; // EXPECT: no division-by-zero
}
~~~

If execution reaches division, `denominator > 0`. This is a negative for the division-by-zero property; it does **not** by itself prove the business result is right for every input.

### 14.5. Boundary with Java Integer Overflow

~~~java
static boolean overflowCase(int value) {
    return value > 0 && value + 1 < 0;
}
~~~

With `value = Integer.MAX_VALUE`, `value + 1` overflows to `Integer.MIN_VALUE`. An analyzer using unbounded mathematical integers and ignoring overflow may conclude the `value + 1 < 0` branch is infeasible, causing errors in rules depending on this path.

Arithmetic fixtures should specify **bit width and Java semantics**. Do not substitute mathematical unbounded integers for Java `int` semantics.

## 15. Path Sensitivity: Correlation Between Two Variables

Some false positives come from **branch merging** losing relationships between values.

### 15.1. Negative: Each Branch Produces a Non-Zero Sum

~~~java
final class CorrelationNegative {
    static int run(boolean chooseLeft) {
        int x;
        int y;

        if (chooseLeft) {
            x = 1;
            y = 0;
        } else {
            x = 0;
            y = 1;
        }

        return 100 / (x + y); // EXPECT: no division-by-zero
    }
}
~~~

Actual pairs: `(1,0)` and `(0,1)`; the sum is always 1.

A non-relational analysis may infer `x∈{0,1}` and `y∈{0,1}` separately, then imagine pair `(0,0)` is possible. Then the division-by-zero finding is an **FP** under program semantics.

### 15.2. Positive: Changing Exactly One Branch

~~~java
final class CorrelationPositive {
    static int run(boolean chooseLeft) {
        int x;
        int y;

        if (chooseLeft) {
            x = 1;
            y = 0;
        } else {
            x = 0;
            y = 0; // Changed from y=1 to y=0.
        }

        return 100 / (x + y); // EXPECT: possible division-by-zero
    }
}
~~~

When `chooseLeft == false`, the denominator is 0. Both fixtures share identical structure and differ in only one value; this is a **high-discriminating test pair**.

### 15.3. Minimizing Path Conditions

If a failing test is huge with 20 branches, try shrinking it down to two branches that still reproduce. That pinpoints whether the fault lies in **join, guard refinement, or transfer function**, without noise from unrelated logic.

## 16. Library Models and Annotations: Contract-Dependent Fixtures

A warning can appear or vanish due to dependency models, not just the source under inspection.

### 16.1. When Return May Be Null

~~~java
interface ExternalDirectory {
    String lookup(long id);
}

final class LibraryNullPositive {
    static int run(ExternalDirectory directory, long id) {
        String result = directory.lookup(id);
        return result.length(); // EXPECT: possible NPE if nullable contract
    }
}
~~~

From the interface alone, Java type `String` **does not guarantee non-null at runtime**. To turn the example into a positive fixture **with ground truth**, add an implementation/caller returning `null` or a **verified contract** stating `lookup` can return null.

Without that evidence, this is only a **candidate for testing unknown-model handling**, not a confirmed bug in a real system.

### 16.2. A Positive with a Witness Implementation

~~~java
final class DirectoryReturningNull implements ExternalDirectory {
    @Override
    public String lookup(long id) {
        return null;
    }
}

final class LibraryNullWitness {
    static int run() {
        ExternalDirectory directory = new DirectoryReturningNull();
        return directory.lookup(42).length(); // EXPECT: NPE finding
    }
}
~~~

If the caller runs, null dereference occurs. This fixture also tests possible targets of **interface dispatch**.

### 16.3. Negative from a Verified Non-Null Contract

If a library version has a contract guaranteeing `lookup` returns non-null or throws before returning, a negative fixture can be built **with that contract/model**. Do not slap on an arbitrary annotation just to silence the scanner and call it ground truth.

**Annotations are contract metadata; by themselves they do not turn a buggy implementation into safe code.** A good test suite should include both **accurate contract** cases and **contract-violating implementation** cases to verify assumptions trusted by the analyzer.

### 16.4. Boundary: Overload and Version

A library model may match the wrong overload:

~~~java
interface Resolver {
    String find(String key);
    String find(String key, String fallback);
}
~~~

Two overloads can have different nullness contracts. Models must match **class, method, parameter types, return, and version**; tests should include near-match overloads to avoid applying the wrong contract.

A dependency upgrade can change API contracts. Regression tests must re-run with the right classpath instead of using stale cached models.

## 17. Boundary Case Matrix Across Analysis Dimensions

Do not rely solely on “null input” and “non-null input.” Boundary fixtures also live in **control flow, timing, libraries, heap, and scope boundaries**.

| Dimension | Boundary-Positive | Boundary-Negative |
| --- | --- | --- |
| **Nullness** | Guard after dereference | Guard before dereference |
| **Flow sensitivity** | Last assignment `null` | Last assignment non-null |
| **Boolean short-circuit** | Dereference before check | `x != null && x.length() > 0` |
| **SQL propagation** | `trim()` then concatenate SQL | Bind value via `PreparedStatement` |
| **Identifier injection** | Concatenate column name from input | Allowlist selecting code constant |
| **Interprocedural** | Return depends on dangerous input | Return constant independent of input |
| **Context** | Caller passes untrusted data | Caller passes known SQL constant |
| **Heap alias** | Two variables point to same object | Two separate allocation sites |
| **Resource** | `close` after a throwing read | `try-with-resources` |
| **Arithmetic** | Guard `denominator < 0` misses 0 | Guard `denominator == 0` |
| **Path correlation** | One branch produces `x+y=0` | Every branch produces `x+y=1` |
| **Loop** | Bug only appears after multiple iterations | Invariant prevents bug on every iteration |
| **Call graph** | Interface implementation can return null | Invoked target guarantees non-null |
| **Scope** | File meant to be scanned yet excluded | File scanned and rule executed |
| **Java version** | New construct parser must support | Semantically equivalent older construct |

Each row is a **pair-generation strategy**, not a guarantee that every scanner detects it. Attach capability requirements to each test.

### 17.1. Choosing Boundaries of an Input Domain

For example, with array index and array length `n`:

~~~text
index = -1           -> out of bounds
index = 0            -> valid if n > 0
index = n - 1        -> valid if n > 0
index = n            -> out of bounds
index = n + 1        -> out of bounds
n = 0                -> no valid array index
~~~

The pair `n-1` and `n` is a great boundary because they differ by one unit yet flip from valid to invalid. In Java, also account for overflow when `n` or `index` is computed from complex expressions.

### 17.2. Scope and Configuration Are Test Inputs

A fixture outside targets or with a disabled rule must not count as a passing negative. The harness must confirm **sample files were actually processed by the parser/engine** and the rule was enabled before comparing results.

## 18. Tests via Transformation: Mutation and Metamorphic Testing

Not every program has an easy automated oracle. Two useful techniques are **mutation** and **metamorphic testing**, provided the transformation’s semantics are well understood.

### 18.1. Mutation Changes Exactly One Relevant Property

Start from negative:

~~~java
static int divide(int denominator) {
    if (denominator == 0) {
        return 0;
    }
    return 100 / denominator;
}
~~~

Mutation removing the guard:

~~~java
static int divide(int denominator) {
    return 100 / denominator;
}
~~~

The latter fixture is positive for the `denominator == 0` path. If the tool keeps identical output after this mutation, investigate whether the rule failed to run, missed the scan, or transfer/CFG misunderstood the guard.

### 18.2. Metamorphic Testing: Property-Preserving Transformations

For example, renaming a local variable without altering data flow:

~~~java
static int run() {
    String name = null;
    return name.length();
}
~~~

to:

~~~java
static int run() {
    String displayName = null;
    return displayName.length();
}
~~~

For an NPE rule, the expected finding remains positive at the dereference. Changing a variable name **must not turn a null bug into safe code**.

Other transformations to try:

- Adding comments or changing whitespace.
- Extracting an expression into an equivalent local assignment.
- Moving code into a helper with an accurate summary.
- Renaming methods/classes while updating call sites and structure accordingly.
- Reordering two statements **only when proven independent**.

### 18.3. Do Not Call a Transformation Equivalent Without Proof

Reordering heap assignments, exception handling, or mutable state updates can alter behavior. A metamorphic test with wrong assumptions can mislabel a genuinely buggy program as negative.

Likewise, turning an `if` into a conditional expression can change evaluation timing if side effects exist. Restrict transformations to **proven semantic contracts**.

## 19. Structuring a Maintainable Fixture Suite

A test suite can clearly separate **Java sources**, **expected metadata**, and the **runner**. Conceptual layout example:

~~~text
rule-fixtures/
  nullness/
    direct-positive/
      NullPositiveDirect.java
      expected.yml
    guard-negative/
      NullNegativeGuard.java
      expected.yml
    short-circuit-boundary/
      NullBoundaryShortCircuit.java
      expected.yml
  taint-sql/
    concatenate-positive/
    prepared-statement-negative/
    trim-boundary/
  resources/
    leak-positive/
    try-with-resources-negative/
    exception-boundary/
  regression/
    issue-1234/
~~~

**This is a layout illustration**, not a mandatory structure or folders to be created in the current project.

### 19.1. Conceptual Oracle Metadata

~~~yaml
# Sample data, not a standard scanner schema.
fixture_id: NULL-DIRECT-001
language: Java
java_source_level: 17
category: nullness
rule_id: possible-null-dereference
expected:
  kind: positive
  findings:
    - symbol: NullPositiveDirect.run
      expression: name.length()
      count: 1
requirements:
  analysis_scope: local
  compile: true
  rule_enabled: true
notes: "name is assigned null before dereference"
~~~

For negatives, `expected.findings` may be an empty list **for the rule under test**. Do not infer “no bugs from any other rule” from a single targeted negative test.

### 19.2. Fixture IDs Must Be Stable

Assign IDs describing the rule and scenario, e.g.:

~~~text
NULL-DIRECT-001
NULL-GUARD-002
NULL-OVERWRITE-003
SQL-PREPARED-001
SQL-TRIM-002
RES-EXCEPTION-001
DIV-CORRELATION-001
~~~

IDs help trace regressions when shifting lines, renaming files, or updating output formats.

### 19.3. Single File or Multiple Files?

- **Standalone single file:** suited to syntax checks or local data flow.
- **Multiple classes:** needed for inheritance, interface dispatch, package visibility, and call graphs.
- **Multiple modules:** needed for cross-module analysis or Gradle/Maven source-set coverage.
- **Stubs/libraries:** needed for external API contracts.

Do not use multiple modules when a small method suffices to reproduce: fixture complexity should be the **minimum sufficient to test the property**.

## 20. Test Harness Pipeline for Static Analysis Rules

~~~mermaid
flowchart TD
    A["Load fixture + expected oracle"] --> B["Validate source level and dependencies"]
    B --> C{"Compile/parse requirement satisfied?"}
    C -->|No| X["INVALID FIXTURE / SETUP ERROR"]
    C -->|Yes| D["Run scanner with pinned config and rule"]
    D --> E{"Scanner completed and fixture in scope?"}
    E -->|No| Y["INCOMPLETE / RUNNER ERROR"]
    E -->|Yes| F["Normalize rule IDs, locations, flows"]
    F --> G["Match results with expected diagnostics"]
    G --> H{"All assertions satisfied?"}
    H -->|Yes| P["TEST PASS"]
    H -->|No| Q["TEST FAIL: unexpected or missing findings"]
    Q --> R["Minimize, investigate and add regression"]
~~~

**Compile/parse requirement** depends on the test: samples intentionally testing parser errors have different oracles than NPE/taint samples. Still, for Java semantic fixtures in this lesson, **valid compilation** is a key condition to avoid false positives/negatives from setup issues.

### 20.1. Three Statuses Must Be Distinguished

| Runner Outcome | Meaning |
| --- | --- |
| **TEST PASS** | Scanner ran completely and diagnostics match oracle |
| **TEST FAIL** | Scanner ran completely yet reported too few, too many, or wrong rule/location |
| **TEST INCOMPLETE** | Scanner did not run over right scope, parse failure, timeout, missing dependency... |

Never turn `scanner crashed` into “0 findings” and pass a negative fixture.

### 20.2. Pseudocode Checking by Rule/Location

~~~text
for each fixture:
    confirm expected Java toolchain and dependencies
    parse/compile if required
    run scanner with pinned rule profile
    assert scanner completed and file included

    actual = normalize(scanner findings)
    expected = load fixture oracle

    compare:
        rule ID
        expected source expression/symbol/location
        expected positive or negative finding count
        source-to-sink flow when part of contract

    record PASS / FAIL / INCOMPLETE with evidence
~~~

This is a **descriptive workflow**, not a runnable script. A real runner must define schemas, matchers, process exit codes, and tool-specific report storage.

## 21. Matching Diagnostics: Avoid Both Weak and Brittle Tests

A test searching only for `"warning"` in console output is too weak; a test locking every whitespace character in a message is too brittle.

### 21.1. Intentional Matching Granularity

| Component | When to Assert? | Risk |
| --- | --- | --- |
| **Rule ID** | Almost every rule test | Rule ID renames across versions need migration |
| **Primary location** | When the rule promises a specific location | Line drift from formatters |
| **Symbol/method** | Testing semantics/locations | Overloads need sufficiently clear signatures |
| **Finding count** | When detecting duplicate/spurious findings | Engines may merge issues per policy |
| **Source/sink nodes** | Taint/data-flow tests | Paths can have multiple valid representations |
| **Severity** | Testing policy mapping/gates | Can change independently of detection |
| **Message text** | Testing rendering/message quality | Version and locale dependent |
| **Fingerprint** | Regression/baseline matching | Not an absolute immutable identifier |

### 21.2. A Warning with Right Rule at Wrong Sink Must Not Pass

Suppose a fixture has two sinks:

~~~java
statement.executeQuery(fixed);
statement.executeQuery(risky);
~~~

If the rule only expects “one warning in method,” an FP at `fixed` can mask an FN at `risky` and the test still passes. Match **each site**, especially when the same rule has both negative and positive assertions in one method.

### 21.3. Evaluating Data-Flow Traces Need Not Lock Every Node

An analyzer might report trace:

~~~text
HTTP input -> service argument -> repository sink
~~~

Another tool might display extra return/field steps or omit helpers. If the contract only requires proving **source A can reach sink B**, the oracle can check source/sink and key invariants without necessarily locking every intermediate step. Only assert every node when that is **an explicit test target**.

## 22. Reading TP, FP, FN, TN in Ground-Truth Suites

Suppose the test suite labels **each rule-site** as violating or non-violating, and the runner has explicit matching rules.

| Ground truth at site | Scanner reports | Scanner does not report |
| --- | --- | --- |
| Violating | **TP** | **FN** |
| Non-violating | **FP** | **TN** |

An unreported positive fixture is an **FN within benchmark scope**. A reported negative fixture is an **FP**.

Be careful, however:

- If a fixture **was not read by the scanner**, that is first a **setup/coverage failure** of the test, not a TN.
- If the rule was disabled, an unreported positive may be a configuration/unrun-rule error.
- If a fixture lacks ground truth, do not force TP/FP labels.
- If one root cause appears at three sinks, define the **evaluation unit** to avoid mixing finding-level and issue-level counts.

### 22.1. Use Precision and Recall Only on Proper Evaluation Sets

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
~~~

A handful of synthetic positive/negative fixtures helps **regression testing**, yet does not estimate real-world detection power. If a suite contains overly simple examples, recall on that suite may be high while the rule misses complex bugs in real codebases.

To evaluate real-world quality, add representative benchmarks, audited real code, variations, realistic framework models, and independent bug sources.

### 22.2. Do Not Optimize Mechanically Just to Pass the Test Suite

A rule can be hard-coded to report on `name.length()` without understanding other dereferences, or suppress a warning by special-casing a fixture ID.

That is **overfitting the test suite**, not improving the rule. Add metamorphic variants, holdout fixtures, and tests from new reports to reduce this risk.

## 23. Differential Testing and Independent Ground-Truth Sources

Running the same program through two analyzers can reveal differences:

~~~text
Scanner A: reports possible NPE at site X
Scanner B: no report at site X
~~~

Yet **a difference does not prove A is wrong or B is wrong**. Tools may use different scopes, rules, library models, and soundness levels.

Proper process:

1. Verify both run on **the same source/bytecode and JDK**.
2. Compare genuinely equivalent properties/rules.
3. Check classpath, entry points, annotations, and suppressions.
4. Use program logic or an independent witness to classify.
5. Create a minimal fixture from the verified discrepancy.

**Both tools staying silent** does not prove code is safe either: both may miss the same class of paths.

## 24. Regression Tests After Fixing a Rule

Every fix for a confirmed false positive/false negative should leave behind a protective fixture.

### 24.1. When Fixing a False Positive

For example, the rule reported NPE at:

~~~java
static int guarded(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
~~~

After fixing guard refinement, add:

- **Negative regression:** the valid guarded case is not reported.
- **Positive control:** a variant with the guard removed is still reported.
- **Boundary control:** a guard placed after the dereference is still reported.

If you only check the negative, a developer could accidentally change the rule to “never report NPE again” and the test would still pass.

### 24.2. When Fixing a False Negative

For example, an old model treated `trim()` as an SQL sanitizer. After fixing, add:

- **Positive:** taint passing through `trim()` into SQL concatenation must report.
- **Negative:** value binding with `PreparedStatement` does not report injection.
- **Boundary:** allowlist for dynamic identifiers does not report if the contract is clear.
- **Scope check:** source and sink models are properly loaded.

If you only check the positive, a rule that “reports every JDBC call” would pass the test while generating floods of FPs.

### 24.3. Managing Expected Output Across Tool Upgrades

When upgrading parsers/scanners:

- Read changes to rule IDs and severities.
- Verify actual code semantics did not change.
- Separate detection improvements from message or primary location changes.
- Update oracles **with review**; never auto-accept all new output.
- Record tool version and reason for expectation changes.

## 25. Testing Across Java Source, Bytecode, IDE, and CI

In the Java ecosystem, the same fixture can be analyzed at different layers.

| Layer | What to Verify | Example Impact |
| --- | --- | --- |
| **Source parser** | Java source level, imports, syntax | Older parser fails on new records/switches |
| **Bytecode analysis** | `.class` matching revision, JDK target | Compiler emits specific control flow |
| **Classpath** | Library JARs, annotations, overloads | Missing method targets |
| **Interprocedural model** | Entry points, callbacks, framework sources/sinks | HTTP/queue sources unrecognized |
| **IDE integration** | Rule profile and project scope | IDE reports differently from CI |
| **Build integration** | Task/goal invoked and sources selected | Main scanned, test not scanned |
| **CI gate** | Completeness, result comparison, exit status | Scanner skipped yet job green |

### 25.1. Do Not Assume One Gradle/Maven Task Scans Everything

A project might run `checkstyleMain` to check style, yet that does not execute nullness/taint rules without a dedicated scanner.

Likewise, `mvn verify` only runs goals actually configured/bound to the lifecycle; do not infer from a successful build that all fixtures were tested with the required rules.

### 25.2. The Test Harness Should Run in a Pinned Environment

Record:

~~~text
Scanner + version:
Rule profile and custom rules:
JDK / Java source level:
Build tool version:
Fixture classpath:
Included files/source sets:
Library models and annotation dialect:
Suppression/baseline configuration:
Timeout/memory budget:
Expected diagnostic schema version:
~~~

If the scanner times out or misses targets, the runner returns **INCOMPLETE** rather than comparing against empty expectations and passing a negative test.

### 25.3. Build Failures and Rule Failures Must Have Different Messages

A Java fixture failing to compile due to a wrong signature is a **fixture preparation error**; it provides no evidence that the nullness rule is weak.

A fixture that compiles and runs the rule fully yet fails to emit a positive finding is a **detection/regression failure against the oracle**, requiring re-analysis.

A fixture that compiles yet the scanner’s parser does not understand newer Java syntax is a **parser compatibility failure**, requiring environment fixes or scope disclosure.

## 26. Common Fixture Design Mistakes

| Mistake | Harm | Fix |
| --- | --- | --- |
| Labeling positive because scanner reports it | Self-referential oracle, no ground truth | Prove property independently |
| Labeling negative because one run did not crash | Does not cover all paths | Check CFG, contracts, boundaries |
| Fixture mixes multiple bugs | Wrong rule emits other warning and passes test | One clear property/assertion group |
| Only asserting warning count > 0 | Wrong rule or wrong sink still passes | Assert rule ID and location |
| Forbidding all warnings in overly broad negative | Noisy interference from unrelated rules | Filter by rule under test |
| Using uncompilable code for data-flow tests | Scanner fails at setup | Compile first, except parser-error tests |
| Not configuring untrusted sources | Taint positive has no source | Use proper framework model/entry point |
| Treating `trim()` as SQL sanitizer | Can create FNs | Use parameter binding for values |
| Testing only normal paths | Misses leaks on exceptional exits | Add try/catch/finally fixtures |
| Not testing interface dispatch | Misses possible callees | Add implementations and witnesses |
| Ignoring alias/heap effects | Misses propagation through fields | Add paired alias/nonalias fixtures |
| Locking exact message text | Tests brittle across versions | Match semantic identifiers |
| Testing only the newly fixed FP | Rule could have been disabled entirely | Keep positive controls |
| Ignoring scanner status | Fake `0 findings` when task skipped | Verify completeness before oracle |
| Copying tool output automatically as expected | Legitimizes bugs/regressions | Review oracle changes |
| Running only on test files, never real modules | Lacks interprocedural/classpath | Add realistic integration fixtures |

## 27. Practice Exercises with Answers

### Exercise A — Positive or Negative?

~~~java
static int run() {
    String text = null;
    return text.length();
}
~~~

**Question:** What kind of fixture is this for a null dereference rule?

**Answer:** **Positive**. Null at the dereference is directly established; expect the rule to detect at `text.length()`.

### Exercise B — Guard and Ordering

~~~java
static int run(String text) {
    if (text == null) {
        return -1;
    }
    return text.length();
}
~~~

**Question:** What is expected at the dereference?

**Answer:** **Negative** for NPE at `length()`; the null path returned. A warning there would be an FP given matching source, scope, and rule.

### Exercise C — Guard After Use

~~~java
static int run(String text) {
    int count = text.length();
    return text == null ? -1 : count;
}
~~~

**Answer:** **Positive**. If `text` is null, the first statement already throws; the later check cannot protect the dereference.

### Exercise D — Short Circuit

~~~java
static boolean run(String text) {
    return text == null || text.length() > 0;
}
~~~

**Question:** Is there an NPE at `length()` due to null?

**Answer:** **No**, because for null, `||` stops after the true left-hand side. This is negative for that property.

### Exercise E — Taint and trim

~~~java
String sql = "SELECT id FROM users WHERE name = '" +
        requestName.trim() + "'";
statement.executeQuery(sql);
~~~

**Answer:** With `requestName` as an untrusted source, this is **positive** SQL injection; `trim()` does not separate data from SQL syntax.

### Exercise F — PreparedStatement

~~~java
PreparedStatement ps =
        connection.prepareStatement(
                "SELECT id FROM users WHERE name = ?");
ps.setString(1, requestName);
ps.executeQuery();
~~~

**Answer:** **Negative** for SQL injection via the `requestName` value in a placeholder, under standard JDBC API assumptions and contracts. A complete test should close resources and compile with proper imports/caller.

### Exercise G — Last Assignment

~~~java
String sql = requestSql;
sql = "SELECT id FROM public_items";
statement.executeQuery(sql);
~~~

**Answer:** **Negative** for source-to-sink taint from `requestSql` at this call. If the scanner reports, check flow sensitivity.

### Exercise H — Exception Path

~~~java
InputStream in = Files.newInputStream(path);
int value = in.read();
in.close();
return value;
~~~

**Answer:** **Boundary-positive** for resource leak because `read()` can throw before `close()`. Having a close call on the normal path does not mean every path closes.

### Exercise I — Two Objects

~~~java
Box first = new Box();
Box second = new Box();
second.value = input;
first.value = "SELECT id FROM public_items";
statement.executeQuery(first.value);
~~~

**Answer:** **Negative** for taint from `input` to this sink. Two allocation sites are independent; if a scanner merges the heap too broadly, it can generate an FP.

### Exercise J — Arithmetic Boundary

~~~java
static int run(int divisor) {
    if (divisor < 0) {
        return 0;
    }
    return 10 / divisor;
}
~~~

**Answer:** **Positive** for possible division by zero because `divisor == 0` is not excluded by the guard.

### Exercise K — Scanner Skipped

A negative fixture has no findings, yet scanner logs record `SKIPPED` and `analyzed_files=0`.

**Answer:** **INCOMPLETE**, not TN/test pass. The rule has not actually been tested.

### Exercise L — Asserting Only Warning Count

A fixture has two sinks: a constant query and an untrusted-input query. The tool emits **one** finding at the constant query and none at the dangerous query. The test only asserts `warnings == 1`.

**Answer:** The test **fails semantically** despite matching counts: there is one FP and one FN by site. Assert each location and data path.

### Exercise M — Annotation Lacking Contract

A fixture calls `directory.lookup(id).length()` with an interface returning `String`, no implementation, and no nullness contract.

**Answer:** **Insufficient ground truth** to grade positive/negative for runtime bugs. Supply a verified nullable contract or an implementation with a null-returning path, or change the test goal to handling of unknown calls.

### Exercise N — Mutation Testing a Guard

A rule used to emit NPE even when guarded by `if (value == null) return;`. After fixing the rule, the warning disappears.

**Question:** What fixtures should be added?

**Answer:** Keep the guarded negative, a **guard-removed positive**, and a boundary-positive with guard after dereference to ensure the rule was not disabled or stripped of real detection capability.

### Exercise O — Precision and Recall

A rule-site evaluation set has `TP=18`, `FP=6`, `FN=3`.

**Answer:** Precision = `18/(18+6)=75%`. Recall = `18/(18+3)≈85.7%`. Metrics reflect only the **ground-truth set** and matching rules; do not extrapolate them as representative of all projects.

### Exercise P — Self-Designed Fixture Pair

**Task:** Write a positive/negative pair for SQL identifier injection via `ORDER BY`, changing only how the column name is chosen.

**Suggested answer:** Positive directly concatenates `requestSort` into `ORDER BY`; negative picks a constant `"name"` or `"id"` via an explicit allowlist, rejecting other values. Both use the same SQL sink, rule, source model, and source set. Expect positive to yield a finding, and negative to yield no finding for the identifier injection rule.

## 28. Checklist Before Accepting a Rule Test

1. **What property is being tested?** Not just a rule name, but violation conditions and contracts.
2. **Does the fixture compile cleanly under the specified Java version and dependencies?**
3. **Is ground truth verified independently** of scanner output?
4. **Do positive and negative differ by exactly one key factor** when used for comparison?
5. **Is there a clear primary site?** If multiple sites exist, does each site have its own assertion?
6. **Are sources/sinks/entry points** recognized by the tool under configuration?
7. **Could guards, overwrites, aliases, exceptions, or call contexts** alter the conclusion?
8. **Do boundary cases** cover null/empty, edge values, branch order, loops, and overflow?
9. **Does the runner check scan completeness** and rule enabled status before comparing findings?
10. **Does the oracle match rule ID/location/flow strongly enough** without being overly brittle to minor message/line drift?
11. **Are there positive controls when fixing FPs and negative controls when fixing FNs?**
12. **Are fixture IDs, scanner versions, rule profiles, and Java toolchains tracked** for reproducibility?
13. **Are regressions added after every witnessed rule bug?**
14. **When baselines/oracles change, are reasons reviewed** rather than auto-accepting new outputs?
15. **Does CI report PASS, FAIL, and INCOMPLETE separately**, never calling scanner errors negative passes?

## 29. Key Takeaways

- **Positive fixtures** contain a verified violation and expect the rule to report; **negative fixtures** have no violation of that kind and expect silence; **boundary fixtures** test edges yet still require positive or negative oracles.
- **Positive/negative is test design; TP/FP/FN/TN is the outcome of comparing the scanner against ground truth.** Never use scanner output to define its own oracle.
- **Each pair of samples should differ by one key factor:** guard before/after dereference, overwritten taint, `trim()` vs. `PreparedStatement`, same/different object alias, `close` on normal/exceptional paths.
- **Interprocedural properties and library models** require explicit source/sink contracts, possible callees, classpath, and versions; missing them may be a setup error or capability gap.
- **Rule tests must verify the right rule, location, and data path**, not just warning count. One FP at sink A cannot compensate for an FN at sink B.
- **Re-check scanner status and scope:** skipped, timeout, missing files, or parse failures must be **INCOMPLETE**, not negative passes.
- **Mutation and metamorphic tests** guard against overfitting; every FP fix must keep positive controls, and every FN fix must keep negative controls.
- In **IDE, build, and CI**, a rule test suite is valuable when it is **reproducible, ground-truthed, boundary-covered, and fully executed over the right source/bytecode**, not merely when it produces a quiet report.
