# Property Testing, Suppression, and Language Versions

A Java static analysis rule may run cleanly on a sample file yet still fail when encountering a different overload, complex conditional branches, generated code, or a newer Java version. An SQL injection rule may accurately catch dangerous string concatenation while falsely flagging values bound with `PreparedStatement`. A nullability rule may falsely report when losing correlation between two branches; a suppression added to silence one false positive may accidentally hide other real bugs. When a project upgrades its source level from Java 11 to Java 17 or Java 21, parsers and AST/bytecode semantics change as well.

Therefore, **rule testing** is not just writing a warning-producing example and confirming the analyzer returns a finding. It requires testing programs that **must be detected**, programs that **must not be reported**, semantics-preserving transformations, how suppressions bound scope, and behavior when the analyzer reads multiple language versions.

The lesson **“Property Testing, Suppression, and Language Versions”** belongs to the **Rule Design and Testing** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. It connects rule design with AST, CFG, data flow, abstract interpretation, bytecode, and bug/security patterns; and shows how to protect rule quality across IDE, build, and CI.

> **Core principle:** Test a rule by **what must be detected**, **what must not be detected**, **transformations that must preserve results**, and **input versions the rule claims to support**. Suppressions must be tested as part of policy semantics, not as a mute button for warnings.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **positive/negative**, property-based, metamorphic, differential, regression, and mutation testing for analyzers.
2. Design independent oracles to tell whether a finding is right or wrong, rather than only checking whether output matches a prior run.
3. Create Java fixtures for AST patterns, nullability, resource lifecycles, SQL taint, overloads, and interprocedural flow.
4. Write property tests for invariants such as **alpha-renaming**, adding comments, whitespace changes, file ordering, and incremental/full runs.
5. Explain why property-based testing for static analyzers must generate **valid programs or ASTs**, not just runtime input values.
6. Test suppressions by **rule, location, scope, reason, expiration, and version**, avoiding hiding unrelated findings.
7. Distinguish **Java source level**, JDK compiler version, target bytecode, runtime version, and preview features.
8. Build a compatibility matrix for Java 8, 11, 17, 21, or whichever releases the project genuinely supports.
9. Design regression suites and CI gates to catch changes in false positives, false negatives, parser support, and suppression behavior.
10. Evaluate rule trustworthiness before enabling blocking mode in IDE/build/CI.

## 2. Which Parts of a Rule Need Testing?

A practical rule typically has these layers:

| Layer | Responsibility | Possible Bugs |
| --- | --- | --- |
| **Input/parser** | Read source, bytecode, and language config | Fails to parse valid syntax, mis-parses preview syntax |
| **Semantic resolution** | Resolve types, overloads, symbols, inheritance, and APIs | Wrong overload, missing classpath, wrong method resolution |
| **Matcher/analysis** | AST patterns, CFG, dataflow, taint, abstract states | Missed branches, wrong aliases, wrong sanitizers |
| **Finding construction** | Select rule ID, message, location, and evidence | Wrong line, wrong rule, missing source/sink trace |
| **Suppression handling** | Process annotations, comments, configs, and exceptions | Overly broad suppression, expired suppression still active |
| **Reporting/integration** | Emit SARIF/JSON, IDE markers, build status | Wrong path, duplicates, stale results, wrong exit code |

A test suite checking only the matcher function can miss parser, type resolution, or suppression engine bugs. Conversely, a whole-repository integration test can make pinpointing which layer failed difficult. Have **multiple test levels**, each with a clear target.

### 2.1. Workflow from Requirement to Test Oracle

Before writing tests, express the rule as a verifiable statement:

```text
Rule: SQL_CONCAT_UNTRUSTED

Property:
    If data derived from a configured untrusted source is concatenated
    into SQL syntax and reaches a configured SQL execution sink
    without a context-appropriate safe construction,
    report a finding.

Non-property:
    Binding an untrusted value to a parameter placeholder in a fixed
    prepared statement is not SQL syntax concatenation.
```

From there, create positive/negative fixtures. If the description is merely “detect dangerous SQL,” you cannot tell what any test actually proves.

### 2.2. Oracles Must Be Independent of Implementation

If a test only checks:

```text
expected = output captured from current analyzer
actual = run analyzer again
assert expected == actual
```

then the test only proves **repeatability**, not rule correctness. A rule that always reports on every line would still pass if the snapshot was captured from that exact bug.

Oracles should rest on:

- Property specifications and threat models;
- Reviewed minimal examples;
- Java/compiler/API semantics;
- Independent verification results or grounded manual review;
- Program pairs differing solely in the condition that changes the conclusion.

## 3. Positive Tests and Negative Tests

### 3.1. Positive Test: The Program Must Be Detected

NPE example:

```java
final class NullCase {
    static int length(String value) {
        return value.length();
    }
}
```

If the caller contract allows `value` to be null, this dereference can cause NPE. Tests should confirm the finding:

- Has the right **rule ID**;
- Is located at expression `value.length()`;
- Has an appropriate message/impact;
- Can explain nullability state along the path to use.

### 3.2. Negative Test: The Program Must Not Be Reported

```java
final class GuardedNullCase {
    static int length(String value) {
        if (value == null) {
            return 0;
        }
        return value.length();
    }
}
```

If the analyzer has sufficient branch condition info, it should not report NPE at `value.length()`. Negative tests are essential because a rule evaluated solely on positive-case count can be **oversensitive and produce many false positives**.

### 3.3. Positives and Negatives Must Go in Pairs

| Goal | Positive Fixture | Negative Fixture |
| --- | --- | --- |
| Null dereference | Receiver may be null at use | Guard returns before dereferencing |
| SQL injection | Untrusted input concatenated into SQL text | Input bound to fixed placeholder |
| Resource leak | Stream unclosed on normal/exceptional path | `try-with-resources` manages lifecycle |
| Command injection | Untrusted input builds command string to sink | Safe API per configured contract/model |
| Unsafe path | Input controls path without adequate checks | Path confined within root by proven mechanism |
| API misuse | Wrong overload/API contract used | Right overload for the goal |
| Taint propagation | Source passes through helpers/mappers to sink | Data excluded from dangerous path by context-right sanitizer |

Do not create a negative merely by deleting all code. Negative cases should **keep most structure identical to the positive** and change only the condition that makes the rule inapplicable.

### 3.4. Boundary Tests and Exception-Path Tests

For a resource rule, test:

```java
import java.io.InputStream;

final class ResourceCases {
    static int read(InputStream in) throws Exception {
        return in.read();
    }
}
```

Here ownership of `in` is unclear: the caller may own the stream and close it later; the method cannot be automatically assumed to require closing it. The rule needs an ownership contract. Another positive test can open a resource inside the method without closing it:

```java
import java.io.FileInputStream;

final class LeakingResource {
    static int firstByte(String path) throws Exception {
        FileInputStream in = new FileInputStream(path);
        return in.read();
    }
}
```

Tests should include exception-throwing paths. A rule that only detects missing closes on normal paths while ignoring exception paths misses leaks; a rule forcing every stream parameter to close over-reports.

## 4. Testing Each Layer: Unit, Fixture, and Integration

| Test Type | Scope | Used to Verify |
| --- | --- | --- |
| **Helper unit test** | Matcher functions, abstract domains, fingerprints | Local operations and small invariants |
| **Rule fixture test** | One or a few Java/bytecode files | Positives/negatives, messages, locations |
| **Semantic integration test** | Multiple classes, dependencies, and generated code | Overloads, inheritance, call graphs, source–sink |
| **Build integration test** | Maven/Gradle/compiler plugins | Source levels, classpath, task ordering, exit codes |
| **IDE/report integration test** | Markers, SARIF, source mapping | Positioning, suppressions, revisions, and rendering |
| **End-to-end CI test** | Sample repositories/commits | Scan completeness, baselines, gates, and artifact provenance |

### 4.1. Unit Tests Do Not Replace Fixture Tests

An abstract domain function can be tested:

```text
join(NON_NULL, NULL) == MAYBE_NULL
join(NON_NULL, NON_NULL) == NON_NULL
join(MAYBE_NULL, x) == MAYBE_NULL
```

Yet unit testing `join` does not prove the analyzer updates state properly on the CFG, preserves branch correlation, or handles heap aliases. Java fixtures are needed to test **real paths through the whole engine**.

### 4.2. Verify Both Location and Finding Content

A rule test should not only assert `findings.size() == 1`. Also check:

1. Finding belongs to the right rule;
2. Primary location is the expression to warn on;
3. Related locations/source–sink traces match if supported by the rule;
4. No unexpected duplicate findings;
5. Message contains no absolute paths or sensitive data;
6. Suppressions/metadata are applied properly.

### 4.3. Fixtures Must Be Small Yet Have Sufficient Context

Minimal fixtures aid understanding, yet missing classpath or API stubs can prevent testing overloads/contracts. For interprocedural rules, add minimal classes to reproduce the call chain instead of creating one huge file hard to diagnose.

## 5. Fixture Examples for SQL Injection and Parameter Binding

### 5.1. Positive: Untrusted String Concatenation

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;

final class UnsafeSql {
    static void find(Connection connection, String userInput)
            throws SQLException {
        String sql =
                "SELECT id FROM users WHERE name = '" + userInput + "'";
        try (Statement statement = connection.createStatement()) {
            statement.executeQuery(sql);
        }
    }
}
```

Suppose the test harness configures parameter `userInput` as an untrusted source and `Statement.executeQuery(String)` as an SQL sink. The rule must report the concatenation path to the sink.

### 5.2. Negative: Proper Value Binding

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

final class BoundSql {
    static void find(Connection connection, String userInput)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (PreparedStatement statement =
                connection.prepareStatement(sql)) {
            statement.setString(1, userInput);
            statement.executeQuery();
        }
    }
}
```

The value remains untrusted, yet is bound at a parameter position. With an accurate JDBC model, an SQL injection rule **must not treat value binding as SQL syntax concatenation**.

### 5.3. Do Not Create Overly Simplistic Negatives

If a negative test merely uses the literal `"alice"` instead of input, it fails to test sanitizer/sink models. A rule could pass the negative test while still falsely reporting every `PreparedStatement.setString`. Keep the untrusted source and change **how data enters the statement**.

### 5.4. Overloads and Sink Semantics

APIs with the same name can carry different semantics. For example:

```java
statement.executeQuery(sqlText);
preparedStatement.setString(1, userInput);
preparedStatement.executeQuery();
```

`executeQuery(String)` takes SQL text; `PreparedStatement.executeQuery()` executes an already prepared statement. Rules must resolve **declaring types and overload descriptors**, not just match the name `executeQuery`.

## 6. Testing Nullability and Control-Flow Correlation

### 6.1. Positive: Assigning Null Before Use

```java
static int unsafeLength(String value, boolean clear) {
    if (clear) {
        value = null;
    }
    return value.length();
}
```

### 6.2. Negative: Guard Eliminating the Null Path

```java
static int guardedLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

### 6.3. Property Sensitive to Branch Correlation

```java
static int correlated(boolean enabled) {
    String value = null;
    if (enabled) {
        value = "ready";
    }
    if (enabled) {
        return value.length();
    }
    return 0;
}
```

Upon reaching `value.length()`, `enabled` is definitely true; the earlier branch assigned a non-null literal. An analyzer losing correlation between the two checks on `enabled` may report a false positive. This is a key fixture for **path sensitivity**.

### 6.4. Testing Overloads and Nullness Contracts

```java
static int defaulted(String input) {
    String value =
            java.util.Objects.requireNonNullElse(input, "guest");
    return value.length();
}
```

If the analyzer lacks an accurate model for `Objects.requireNonNullElse`, it may over-report. Tests should verify:

- The API resolves accurately under the Java/JDK under test;
- The return value is understood as non-null per contract;
- The fallback argument is also accounted for accurately;
- An overload or similar API with a different contract does not receive the wrong model.

### 6.5. Negative Tests Must Not Hide Another Bug

A method guarding `value` while dereferencing an unchecked `other` must still emit the corresponding finding. Tests should not assert “the file has zero findings” when testing only one specific rule/use site; assert by **rule ID and location**.

## 7. Property-Based Testing: Generating Many Programs, Checking Invariants

### 7.1. Property-Based Differs from Testing a List of Examples

Traditional fixtures pick representative inputs/programs. Property-based testing creates many variants from a generator and checks a **universal invariant**.

For static analyzers, generated artifacts are typically:

- Small Java ASTs or programs;
- Variable names, method names, and class structures;
- Expression trees, branch conditions, overloads;
- Call graphs and propagation chains;
- Resource lifecycle structures;
- Suppression configurations or language levels.

Generating only runtime values and calling a normal Java method does not test parsers or source-analysis rules, unless the rule’s property genuinely depends on runtime data.

### 7.2. Properties Must State Assumptions Clearly

Example:

```text
Property:
    Renaming a local variable consistently must not change
    whether a null-dereference rule reports the same operation.

Preconditions:
    The rename does not collide with another symbol.
    It does not change a public API, reflection string, or serialization name.
    The program is valid at the selected Java language level.

Oracle:
    Compare normalized findings by semantic operation,
    not raw line number or generated variable name.
```

Without stating preconditions, a generator might rename a field used via reflection or framework binding, changing semantics and causing the test to draw false conclusions.

### 7.3. Property Example: Alpha-Renaming

Conceptual harness:

```java
record AnalysisFinding(
        String ruleId,
        String enclosingMethod,
        String operationKind) {}

interface RuleTestHarness {
    java.util.Set<AnalysisFinding> analyze(String javaSource);
}

final class AlphaRenameProperty {
    static void check(
            RuleTestHarness harness,
            String source,
            String renamedSource) {
        var before = harness.analyze(source);
        var after = harness.analyze(renamedSource);
        if (!before.equals(after)) {
            throw new AssertionError(
                    "Consistent local rename changed semantic findings");
        }
    }
}
```

This is a **test harness model**, not the API of a specific analyzer. `renamedSource` must be produced by an AST-aware transformation preserving symbol bindings. In practice, normalize methods/locations/fingerprints according to test semantics instead of comparing raw `AnalysisFinding` records as in the simplified example.

### 7.4. Valuable Properties for Analyzers

| Property | Transformation | Expected Result |
| --- | --- | --- |
| **Alpha-renaming** | Consistent local rename, no collision | Finding semantics preserved |
| **Whitespace/comment invariance** | Add comments/reformat | Semantic rules keep findings; locations may shift |
| **File-order invariance** | Reorder input files | Finding set unchanged if project model identical |
| **Deterministic rerun** | Re-run same snapshot/config | Result set stable per tool guarantees |
| **Shard invariance** | Change supported partitioning | No lost findings/coverage |
| **Incremental/full equivalence** | Compare incremental vs. full scan on same revision | Findings equivalent per matching policy |
| **Suppression locality** | Add suppression for one occurrence | Only findings within specified scope are affected |
| **Version feature gating** | Switch source level | Parser/rules react per supported features |

Not every property is an absolute invariant. For instance, incremental/full equivalence holds only when the cache/incremental engine commits to equivalence and invalidates dependencies completely. Explicitly state **guarantee scope**.

## 8. Metamorphic Testing: Checking Relationships Between Two Programs

Many static analysis problems lack complete oracles for arbitrary programs. Metamorphic testing partially solves this by transforming a program and predicting **the relationship between before/after results**.

### 8.1. Semantics-Preserving Transformations

```java
// Before
static int length(String value) {
    return value.length();
}

// After: only whitespace and a comment were added
static int length ( String value ) {
    // Return the same operation.
    return value.length ( );
}
```

If a rule finds null dereferences based on semantics, the finding set must be equivalent even when line/column shifts. A style rule may yield different results because formatting is what it inspects; do not apply one metamorphic expectation to all rules.

### 8.2. Controlled Semantics-Changing Transformations

```java
// Safe
if (value == null) {
    return 0;
}
return value.length();

// Mutated: guard was removed
return value.length();
```

Under the same nullable input contract, removing the guard must **increase the likelihood of an NPE finding**. This test verifies the rule reacts to expected semantic changes.

### 8.3. Metamorphic Relations Must Fit Each Rule Type

| Transformation | Nullability Rule | Style Rule | SQL Taint Rule |
| --- | --- | --- | --- |
| Add comment | Usually unchanged | May change if comment style targeted | Usually unchanged |
| Consistent local rename | Usually unchanged | May change if naming conventions apply | Usually unchanged |
| Add valid null guard | May remove finding | Not necessarily changed | Not necessarily changed |
| Switch SQL concat to bind placeholder | Not directly relevant | Not directly relevant | Must change result under accurate model |
| Change API overload | May change contract | May stay unchanged | May change sink semantics |

### 8.4. Testing Locations Separately from Semantics

Adding a comment before a method shifts finding line numbers. Metamorphic tests should compare **rule + method/symbol + operation + path evidence**, while checking that the new location genuinely points to the target node/region in the transformed source.

Merely stripping line numbers from comparison can miss real positioning bugs. Hence two assertions are needed:

1. **Semantic equivalence:** same issue per property;
2. **Location validity:** new finding points to the right node/region in new source.

## 9. Property-Based Generators for Java Programs

### 9.1. Generating ASTs Is Usually Safer Than Arbitrary Strings

Generating a random string like:

```text
if (a { return .b(;
```

usually only creates syntax errors without testing rules. A good generator builds ASTs by grammar:

```text
Method
  -> Parameter declarations
  -> Local assignments
  -> Conditional branches
  -> Calls / returns
```

Then pretty-print to source, parse/compile at the target language level, and run the analyzer. Syntax-invalid cases still have value when testing parsers, yet must be separated into **parser robustness tests**, not counted as semantic rule tests.

### 9.2. Bounded Generators

For nullness, generate:

- Several parameter/local variables;
- Abstract values: null, non-null literal, unknown;
- Guards `== null`, `!= null`, `Objects.requireNonNull`;
- Reassignments before/after branches;
- Bounded `return`, `throw`, `break`, and loops;
- Dereferences on selected receivers.

Oracles can be built using a **simple reference model** for small programs, or by tagging provable generated forms. Never assume a simple model is a perfect oracle for all of Java.

### 9.3. Generators for Taint

Generate source → transformations → sink graphs:

```text
Source: request parameter
Propagation: local assignment / helper return / field copy
Transformation: trim / strip / concatenation / encoder
Sink: SQL text / shell command / HTML output
```

Every transformation must have **context-specific semantics**. `strip()` is not an SQL sanitizer; HTML escaping for one context is not automatically safe for JavaScript or URL contexts. Generators must distinguish:

- Data remains tainted;
- Data was encoded for the right context;
- Data is bound as an SQL parameter;
- Validation only checks format without clearing taint;
- Unmodeled APIs requiring unknown/review status.

### 9.4. Shrinking: Minimizing Failing Tests

When a property fails on a 200-statement program, shrinking can find a smaller example:

```text
200 statements
    -> 35 statements
    -> 8 statements
    -> 3 statements
```

The goal is retaining **the failing condition** while stripping unrelated code. A minimized reproducer reveals whether the rule failed due to aliases, overloads, branch correlation, suppressions, or the parser.

Not every shrinker preserves program validity or semantics. After each shrinking step, re-compile/validate and confirm the property still fails.

## 10. JUnit-Style Example for Rule Fixtures

Test-kit APIs vary across analyzers; the snippet below uses a **conceptual adapter** to illustrate clear test authoring. `analyzeFixture`, `findingAt`, and `ruleId` are hypothetical test harness helpers, not standard APIs of PMD/SpotBugs/CodeQL.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;

final class NullRuleFixtureTest {
    private final RuleTestHarness harness = createHarness();

    @Test
    void reportsDereferenceWithoutGuard() {
        String source = """
                final class Example {
                    int length(String value) {
                        return value.length();
                    }
                }
                """;

        var result = harness.analyzeFixture(source, 17);

        assertEquals(1, result.findings().size());
        assertEquals(
                "EXAMPLE.NULL_DEREFERENCE",
                result.findings().get(0).ruleId());
        assertTrue(result.findings().get(0).message()
                .contains("may be null"));
    }

    @Test
    void doesNotReportAfterNullGuard() {
        String source = """
                final class Example {
                    int length(String value) {
                        if (value == null) {
                            return 0;
                        }
                        return value.length();
                    }
                }
                """;

        var result = harness.analyzeFixture(source, 17);

        assertTrue(result.findings().stream()
                .noneMatch(f -> f.ruleId().equals(
                        "EXAMPLE.NULL_DEREFERENCE")));
    }

    // Test harness contract is intentionally abstract.
    private static RuleTestHarness createHarness() {
        throw new UnsupportedOperationException(
                "Bind this to the analyzer under test");
    }

    interface RuleTestHarness {
        AnalysisResult analyzeFixture(String source, int sourceLevel);
    }

    record Finding(String ruleId, String message) {}
    record AnalysisResult(List<Finding> findings) {}
}
```

### 10.1. Adapting the Example to a Production Test Kit

In a real test kit, determine:

- Does the analyzer compile fixtures or only parse source?
- Are dependency stubs, annotation processors, or classpaths needed?
- What compiler/parser configuration does `sourceLevel=17` translate to?
- Does the harness report diagnostics when compilation fails?
- By what line/column are finding locations verified?
- Does the test distinguish rule findings from parser/build errors?

If a fixture fails to compile due to misconfiguration while the test checks only an empty finding list, a negative test can **falsely pass**.

## 11. Testing Suppression: Part of the Rule Contract

Suppression allows ignoring a specific finding through the analyzer’s or organization’s mechanism. It can be declared via annotations, comments, configuration files, baselines, or review workflows. **Supported syntax and scope vary across tools**; there is no single universal annotation/comment understood by every Java analyzer.

### 11.1. Suppression Questions That Must Be Answered

1. **Who** is authorized to create a suppression?
2. **Which rule ID** does the suppression apply to?
3. Is scope an expression, line, method, class, package, file, or entire project?
4. Does it hide findings from other rules at the same location?
5. Are a **reason** and ticket/reference mandatory?
6. Are there an **owner**, review date, or expiration?
7. Does the suppression remain valid when source/rule/model versions change?
8. Are **unused/invalid suppressions** warned about?
9. Are suppressions preserved in raw reports and audit logs?

### 11.2. Suppression Does Not Equal Fixing the Bug

Example:

```java
static int unsafe(String value) {
    // A hypothetical analyzer-specific suppression could be placed here.
    return value.length();
}
```

If the analyzer omits the finding due to suppression, the code can still throw NPE. Statuses to distinguish:

| Status | Meaning |
| --- | --- |
| **Fixed** | Code/contract changed to eliminate root cause |
| **Suppressed** | Finding hidden/excluded via configured mechanism |
| **False positive confirmed** | Evidence shows finding does not apply |
| **Accepted risk** | Real risk remains yet temporarily approved |
| **Not analyzed** | Rule/scope did not run or scan incomplete |

Do not use one generic “resolved” label that erases these distinctions.

### 11.3. Suppressions Should Have the Narrowest Possible Scope

Suppose an FP finding occurs in one method because a framework guarantees a non-null parameter. If suppression is placed on the **package** or entire rule, other methods may contain real NPEs that get hidden.

Order of preference:

1. Fix models/contracts so the analyzer understands accurately;
2. Refactor code to make the invariant explicit when appropriate;
3. Suppress the exact finding/method with justification when warranted;
4. Use file/package/project-wide exclusions only with reviewed broad justification.

Do not widen suppressions merely to turn dashboards green.

## 12. Testing Suppression by Scope and Rule

### 12.1. One Suppression Must Not Silence Other Rules

Suppose the same method contains:

- Rule A: possible null dereference;
- Rule B: hard-coded secret;
- Rule C: SQL injection.

Suppressing Rule A must not make B and C vanish, unless tool configuration explicitly specifies wider scope and policy accepts that.

### 12.2. Suppression Test Matrix

| Test | Condition | Expectation |
| --- | --- | --- |
| No suppression | Valid finding | Finding appears |
| Right rule suppression | Suppress matching rule/location | Corresponding finding suppressed |
| Different rule at same line | Another rule at same position | Other rule’s finding still appears |
| Outside scope | Suppression on method A, finding in method B | B is unaffected |
| Expired suppression | Past review/expiry date under policy | Reports expiration or gate demands review |
| Missing reason | Missing mandatory rationale | Policy violation reported |
| Unused suppression | Rule no longer emits finding | Warns suppression is no longer needed |
| Stale fingerprint | Code path changed significantly | Does not auto-suppress a different new finding |
| Invalid syntax/key | Suppression unrecognized by tool | Clear diagnostic, not silently ignored |
| Nested scope | Class + method suppressions coexist | Result follows defined precedence |

### 12.3. Neutral Suppression Registry Example

This is a **data model**, not a native analyzer config file:

```yaml
suppression:
  id: "SUP-2026-021"
  tool: "ExampleAnalyzer"
  ruleId: "EXAMPLE.NULL_DEREFERENCE"
  repository: "orders-service"
  module: "orders-api"
  method: "OrderService.loadLabel(String)"
  findingFingerprint: "<fingerprint>"
  kind: "false-positive"
  reason: "Framework contract guarantees a non-null argument here."
  owner: "orders-team"
  reviewBy: "2027-03-31"
  reference: "QUALITY-482"
```

Values above are illustrative. If this is a real risk to accept, `kind` must reflect **accepted-risk/waiver**, never false positive. An organization may require independent approvers and mitigations for security risks.

### 12.4. Expired Suppressions and Source Changes

If a finding was suppressed at one fingerprint yet code is refactored into another method, do not automatically carry the old suppression over to new occurrences. Use controlled matching and test:

- Does the finding still share the same root cause?
- Are method/owner still accurate?
- Did rule semantics change?
- Has expiration passed?
- Did source path/symbol move?
- Is there a different new finding of the same rule nearby?

**Suppressions must be able to expire or require re-review**, rather than becoming permanent exceptions forgotten over time.

## 13. Java Language Versions: Multiple Dimensions, Not One Number

When someone says “the tool supports Java 17,” ask specifically whether they mean **analyzer runtime, source syntax, compiler semantics, bytecode, or runtime libraries**.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Analyzer runtime JDK** | JDK running the tool itself | Analyzer runs on JDK 21 |
| **Source language level** | Accepted source syntax/semantics | `--release 11` |
| **Compiler version** | Which `javac` compiles | JDK 21 compiler |
| **Target bytecode level** | Generated class file target | `--release 17` produces output matching platform release 17 APIs |
| **Application runtime JDK** | Artifact execution environment | Application runs on JDK 17 |
| **Preview features** | Release-dependent preview features and flags | `--enable-preview` matching the release |
| **Library/API version** | APIs actually on classpath | `String.strip()` exists since Java 11 |

`javac`’s `--release` coordinates source language rules, target class version, and permitted platform APIs for that release. Separate `-source`/`-target` have different semantics and do not automatically guarantee API compatibility. Pick exact configs matching the real compiler/build.

### 13.1. Syntax Differences Across Source Levels

Java 8:

```java
List<String> names = new ArrayList<>();
```

Java 10 and later introduces local variable type inference:

```java
var names = new ArrayList<String>();
```

Records became a standard feature in Java 16:

```java
record CustomerId(long value) {}
```

Sealed classes became a standard feature in Java 17:

```java
sealed interface Result permits Success, Failure {}
final class Success implements Result {}
final class Failure implements Result {}
```

Pattern matching for `switch` became a standard feature in Java 21:

```java
static String describe(Object value) {
    return switch (value) {
        case String text -> text;
        case Integer number -> "number=" + number;
        default -> "other";
    };
}
```

Examples only illustrate feature milestones; **a specific analyzer may or may not support each construct yet**. Tests must run with declared source levels and preview flags, never guessing parser support from the JDK installed on a developer’s laptop.

### 13.2. Analyzer Runtime JDK Does Not Equal Source Level

An analyzer running on JDK 21 can still be configured to analyze Java 8 source. Conversely, an analyzer running on JDK 17 may fail to support newer class files or syntax, depending on the tool.

Record separately:

```text
analyzerRuntimeJdk = 21
compilerJdk = 21
sourceRelease = 17
targetRuntime = 17
previewEnabled = false
```

This example can be a sensible configuration if supported by the tool; it does not mean every tool infers `sourceRelease` from `analyzerRuntimeJdk` by default.

## 14. Testing Parser, Compiler, and Bytecode Compatibility

### 14.1. Source Parser Tests

For each supported source level:

- Valid programs at that level must parse;
- Syntax unsupported at that level must report proper diagnostics rather than building a corrupted AST and still running rules;
- Preview features are accepted only with matching release/preview flags;
- Comments, text blocks, Unicode identifiers, and generic syntax are handled per contract;
- Parser errors are distinguished from rule findings.

### 14.2. Semantic Resolution Tests

A parser understanding syntax is not enough. Test:

- Overload resolution;
- Generic type substitution;
- Inheritance and method overrides;
- Interface/default methods;
- Annotations and nullness contracts;
- APIs introduced in newer releases;
- Module system and classpath/module path when relevant;
- Generated classes and annotation processors.

### 14.3. Bytecode Tests

Bytecode analyzers should have fixtures compiled from different source releases, verifying:

- Supported class file versions;
- Bridge/synthetic methods;
- Lambdas/`invokedynamic`;
- Exception tables and control-flow edges;
- Presence/absence of debug line tables;
- Annotation retention;
- Whether compiler-generated patterns affect rules.

Never map a bytecode offset to a fabricated source line when `LineNumberTable` is missing or insufficient. Tests should verify the analyzer reports **location unavailable** or appropriate method/offset rather than inventing positions.

### 14.4. Different Compilers Can Emit Different Bytecode

The same source compiled by different compilers or flags can yield different bytecode shapes/metadata. A bytecode rule needs testing across the compiler/target versions the project commits to supporting; otherwise false positives may arise from synthetic structures.

## 15. Compatibility Matrix for Rules

An example matrix:

| Test Dimension | Java 8 | Java 11 | Java 17 | Java 21 |
| --- | --- | --- | --- | --- |
| Basic source parser | Required if supported | Required | Required | Required |
| Local `var` | Invalid | Valid | Valid | Valid |
| `String.strip()` | API absent in Java 8 | Present | Present | Present |
| Text blocks | Not standard | Not standard | Standard | Standard |
| Records | Unsupported | Unsupported | Standard | Standard |
| Sealed classes | Unsupported | Unsupported | Standard | Standard |
| Pattern switch | Unsupported | Unsupported | Preview in some earlier releases/configs | Standard |
| Bytecode parsing | Per tool’s class version | Per tool’s class version | Per tool’s class version | Per tool’s class version |

This is an **illustrative language matrix**, not a support commitment of any analyzer. Organizations must determine which releases genuinely need support and check corresponding compiler/parser/tool versions.

### 15.1. Do Not Confuse “Unsupported” with “No Findings”

If an analyzer cannot parse Java 21 pattern switch yet CI still returns an empty report, that does not prove clean code. Results must contain diagnostic/coverage status; policy can:

- Block when the source level is within required scope yet unsupported by the analyzer;
- Switch to a supporting analyzer/version;
- Allow report-only only during a bounded pilot;
- Explicitly document unanalyzed modules/constructs.

Never silently skip files containing new syntax and report `0 findings`.

### 15.2. Feature-Gated Rule Behavior

A rule recognizing an API introduced in Java 11 must verify:

1. Source level 8: code calling that API cannot compile against the Java 8 platform without an alternate library; tests must separate compile errors from rule findings.
2. Source level 11+: the method exists on the JDK platform; semantic resolution must verify exact declaring type/descriptor.
3. Dependency defining a same-named method: must not be mistaken for the JDK API when owner/type differs.
4. Bytecode target: analyzer reads descriptors/class references properly even when source is absent.

Rules should not toggle merely by **method name** while ignoring owning type and version.

## 16. Property Tests for Language-Version Invariants

### 16.1. Same Semantics, Multiple Ways to Write

A null check can be written:

```java
if (value == null) {
    return 0;
}
return value.length();
```

or:

```java
return value == null ? 0 : value.length();
```

In source levels supporting both under the same contract, a nullability rule should yield equivalent conclusions regarding **null dereference possibility**. Locations and syntax trees differ, so they need not be byte-for-byte identical.

### 16.2. New Syntax Must Preserve Properties When Supported by the Analyzer

A nullness rule should understand the same semantics when code is expressed via supported newer Java constructs. For instance, pattern matching can introduce branches where a variable is bound/checked by flow scoping. Tests must verify:

- The parser accepts syntax at the right source level;
- Flow scoping of pattern variables is understood;
- The rule only analyzes regions where the variable is in scope;
- Old AST shapes are not assumed to keep variables alive outside scope.

### 16.3. Do Not Force Identical Outcomes Across Source Levels When Semantics Differ

A method using an API available only in Java 11 cannot be directly compared against a Java 8 version without an equivalent implementation/backport. Property tests must **define semantic mappings** or compare only genuinely equivalent fixtures.

### 16.4. Preview Features Are a Separate Test Dimension

Preview features can require corresponding compiler options and runtime flags. Test matrices should include:

```text
release N, preview disabled  -> syntax rejected as expected
release N, preview enabled  -> syntax accepted if tool supports it
release N+1                 -> feature may have changed/finalized
```

Do not mix preview mode into standard language-level results. Once a feature finalizes, parser/AST shapes may change; rules need dedicated regressions.

## 17. Testing Suppressions Across Java Versions

Suppressions can use Java annotations, comments, or external configs. When source language levels change:

- Annotations may resolve differently if packages/classpath change;
- Compilers may emit different warnings;
- Generated code may copy or drop annotations;
- Bytecode retention may not keep annotations where the analyzer expects them;
- Tools may change parsers or how suppressions attach to ASTs;
- Rule ID renames may stop old suppressions from matching.

### 17.1. Suppression Matrix

| Dimension | Test |
| --- | --- |
| **Rule ID** | Exact rule suppressed, other rules still appear |
| **Location** | Only specified expression/line/method |
| **Nesting** | Method suppression vs. class suppression has clear precedence |
| **Java source level** | Annotation/comment parsed properly across all supported levels |
| **Bytecode retention** | Annotation-based suppressions remain visible per retention/engine contract |
| **Rule migration** | Renamed rule IDs handle legacy suppressions per migration policy |
| **Expiry** | Expired suppressions are not silently treated as valid |
| **Unused suppression** | Warns when underlying cause disappears |
| **Generated source** | Suppressions in generated files do not create unintended exclusions |

### 17.2. `@SuppressWarnings` Is Not a Universal Protocol

Java has `@SuppressWarnings`, yet **which tool recognizes which keys, at what scope, and suppressing which rules is tool-dependent**. An annotation valid for `javac` may not suppress PMD, SpotBugs, or another analyzer. Conversely, analyzers may have their own annotations/comment directives.

Therefore:

1. Use official suppression keys of the running tool/version;
2. Write tests confirming the tool actually honors the directive;
3. Verify other rules at the same site are not hidden;
4. Do not let generic annotations replace risk waivers;
5. Record reasons and review dates per organizational policy.

### 17.3. Suppression and Source/Bytecode Mapping

If a suppression is placed in source while the analyzer operates on bytecode, know the mapping mechanism: is the annotation retained? Does source location map to the exact method? Do generated bridge/synthetic methods inherit the suppression? Test these cases explicitly; never assume source suppressions automatically govern every bytecode finding.

## 18. Differential Testing and Comparing Analyzer Versions

When upgrading an analyzer from v1 to v2, run the same fixture/repository set to spot:

- Newly appearing findings;
- Disappearing findings;
- Changed rule IDs or semantics;
- Shifted locations;
- New parser/compiler diagnostics;
- Suppressions starting/stopping taking effect;
- Changes in runtime/RAM and coverage.

### 18.1. Differential Testing Alone Does Not Tell Which Version Is Right

If v1 and v2 differ, you cannot conclude v2 is better because “it finds more,” nor v1 is better because “it has fewer false positives.” Independent oracles and per-change classification are needed.

### 18.2. Version Upgrade Workflow

1. Pin a fixed commit and representative compatibility matrix;
2. Run v1/v2 with equivalent inputs, rules, and scope;
3. Normalize findings using reviewed mapping rules;
4. Compare TP/FP regression fixtures;
5. Check parser support, diagnostics, suppressions, and source mapping;
6. Compare runtime, peak memory, timeouts, and scan completeness;
7. Approve baseline/suppression migrations before enabling gates.

### 18.3. Semantic Versioning of Rule Packs

If the team develops custom rules, versions can be governed by policy:

| Change Type | Impact | Management Hint |
| --- | --- | --- |
| **Patch** | Internal bug fix, intended behavior unchanged | Full regression suite |
| **Minor** | New rule added or compatible coverage expanded | Release notes, baseline review |
| **Major** | Semantics, severity mapping, suppression behavior changed, or rule removed | Migration guide, controlled re-baselining |

This is a **suggested convention**, not a mandatory standard for every tool. What matters is recording **rule ID, version, and semantic changes**, never hiding altered behavior behind the same version number.

## 19. Mutation Testing: Checking Whether the Test Suite Catches Faulty Rules

Mutation testing introduces intentional changes into the rule implementation or fixture program to verify tests catch them.

### 19.1. Mutations for a Nullness Rule

Example mutations:

- Remove `value == null` condition;
- Invert `==` to `!=`;
- Drop transfer function for assignment `value = null`;
- Treat every method call as heap-unchanging;
- Fail to enqueue successors when abstract state changes;
- Suppress all findings of the rule.

A good test suite must fail on mutations that break the rule. If dropping a transfer function still leaves all tests passing, fixtures fail to cover assignment/flow behavior.

### 19.2. Mutations for an SQL Taint Rule

- Drop propagation through return values;
- Delete model for `Statement.executeQuery(String)`;
- Treat `String.strip()` as an SQL sanitizer;
- Treat `PreparedStatement.setString` as an SQL syntax sink;
- Fail to track aliases when strings pass through intermediate variables;
- Analyze only controllers or repositories, dropping callers/callees.

If the test suite misses these mutations, add positive/negative and interprocedural fixtures.

### 19.3. Interpret Mutation Scores Cautiously

\[
\operatorname{MutationScore}
=
\frac{\text{killed non-equivalent mutants}}
{\text{total non-equivalent mutants}}.
\]

Semantically equivalent mutants may not alter right outputs, so they should not count as test suite failures. A high mutation score does not prove the rule is completely sound; it only shows the test suite caught the generated mutants.

## 20. Testing Rule Performance and Stability

A rule can be accurate yet slow CI from 3 minutes to 40 minutes due to path explosion or cache misses. Test:

- **Runtime** on small, medium, and large codebases;
- **Peak memory** per method/module;
- **Path/solver counts**, loop iterations, or summary sizes if exposed by the engine;
- **Timeout behavior** and unknown outcomes;
- **Parallel vs. sequential** finding equivalence per guarantee;
- **Incremental vs. full scan** on the same revision;
- **Determinism** of IDs, sorting, locations, and suppressions.

### 20.1. Do Not Treat Timeouts as Negative Tests

If a property test generates a large program and the analyzer times out, the test cannot conclude “no findings.” The result must be **incomplete/timeout**. A CI gate requiring that rule must react per policy, never turning timeouts into passes.

### 20.2. Performance Regressions

Budgets can be set per fixture group:

```text
small AST fixture:          < 1 second
interprocedural fixture:    < 5 seconds
large synthetic project:    < 30 seconds
memory ceiling:             measured per runner class
```

These thresholds are **illustrative examples**; measure on real CI and set per SLA. Never apply one absolute number across all runners, JDKs, and cache states.

## 21. Organizing a Regression Corpus

A good corpus stores:

```text
fixtures/
  nullness/
    positive/
    negative/
    path-correlation/
    overloads/
  taint/
    sql-concatenation/
    prepared-statement/
    helper-propagation/
    generated-mapper/
  resources/
    normal-close/
    exceptional-close/
    ownership-contract/
  suppression/
    local/
    class-scope/
    expired/
  language/
    java-8/
    java-11/
    java-17/
    java-21/
    preview/
```

### 21.1. Minimal Metadata Needed per Fixture

- Test name and purpose;
- Expected rule IDs;
- Positive/negative classification;
- Source language level and preview flags;
- Compiler/JDK or bytecode target;
- Required dependencies/stubs;
- Expected locations or semantic operations;
- Reason if suppressed;
- Known limitation status if intentionally exceeding supported capability.

### 21.2. Fixtures Must Have Owners and Reasons to Exist

An ever-growing corpus can accumulate duplicates or obsolete tests. For each fixture, record which regression it guards, when it can be merged or retired, and who understands its semantics. Never delete a fixture merely because a new run stops reporting a finding; the rule might have been disabled or a model altered.

### 21.3. Do Not Use Snapshot Reports as the Sole Oracle

Snapshots are useful for checking formats/report schemas, yet semantic correctness should assert **rule/location/evidence** against independent expectations. When line numbers shift validly, large snapshots create noise; when a rule breaks and someone updates the snapshot to match new output, the test accepts the bug.

## 22. Bringing Rule Testing into CI

A rule development pipeline may include:

```mermaid
flowchart TD
    A["Rule source + specification"] --> B["Unit tests for helper/domain"]
    B --> C["Positive and negative Java fixtures"]
    C --> D["Property / metamorphic tests"]
    D --> E["Suppression and language matrix"]
    E --> F["Performance + mutation regression"]
    F --> G["Build integration and report validation"]
    G --> H{"All required checks pass?"}
    H -->|"No"| I["Reject rule-pack change"]
    H -->|"Yes"| J["Version and publish rule pack"]
```

### 22.1. Rule-Pack Pull Requests

When a developer modifies a rule:

1. Require at least one **positive fixture** demonstrating the target bug/security issue;
2. Require a matching negative fixture to guard against false positives;
3. If changing flow/path/suppression, add property/metamorphic tests;
4. Run the compatibility matrix for supported source levels;
5. Verify report schemas, rule IDs, locations, and suppressions;
6. Run the performance/regression suite;
7. Review security semantics if changing source/sink/sanitizer models.

### 22.2. Running Fast Tests vs. Deep Tests

```text
Fast PR:
    unit + focused fixtures + core negative tests

Full rule validation:
    property-based + metamorphic + language matrix
    mutation + large corpus + performance

Release:
    complete compatibility suite + report/gate integration
```

Do not defer a **mandatory security regression** to nightly and release a rule pack before nightly finishes. Tests can be tiered by cost, yet release policy must specify gating conditions clearly.

### 22.3. CI Output Must Separate Test Failures from Unsupported Cases

Example:

| Status | Interpretation |
| --- | --- |
| Assertion fail | Rule failed expected behavior |
| Unexpected parser/compiler fail | Compatibility regression or fixture/build error |
| Intentionally unsupported language level | Expected outcome yet must be recorded |
| Timeout | Incomplete, not a test pass |
| Flaky property seed | Save seed/reproducer and investigate |
| Suppression policy fail | Exception mechanism fails requirements |

If a property-based generator finds a failing seed, save the **seed and minimized reproducer** so the failure can be reproduced later.

## 23. Practice Exercises with Answers

### Exercise 1. Positive Without Negative

An SQL injection rule has 30 positive tests using string concatenation and zero negative tests.

**Question:** What is the biggest risk? Which test should be added first?

**Answer:** The rule may falsely flag all untrusted inputs, including safely bound values. Add negatives using `PreparedStatement` with fixed placeholders while retaining the untrusted source, and also test the parameterless `executeQuery()` overload.

### Exercise 2. Test Checking Only Count

A test asserts `findings.size() == 1`, yet the finding sits on an import line instead of the dereference.

**Question:** Is the test sufficient?

**Answer:** No. Check rule ID, primary location, symbol/operation, and evidence. A finding at the wrong location can still yield the right count.

### Exercise 3. Alpha-Renaming Property

A local variable `value` is uniformly renamed to `candidate`; a nullness rule stops reporting.

**Question:** Can we conclude the rule is buggy?

**Answer:** If the transformation preserves symbol bindings and semantics, the finding should remain. Inspect parsers, name-based heuristics, suppression keys, or fingerprints. If the name is used by framework/reflection/serialization, the transformation is no longer equivalent and the property must exclude that case.

### Exercise 4. Adding Comments Shifts Lines

After adding comments, a nullness finding moves from line 20 to 24.

**Question:** What should the metamorphic test compare?

**Answer:** Compare semantic findings by rule, method/operation, and trace; also confirm the new location points to the right node on line 24. Do not require line numbers to stay fixed.

### Exercise 5. Negative Fixture Has Compile Errors

A test expects no SQL findings, yet the fixture lacks a dependency so the compiler cannot resolve `PreparedStatement`.

**Question:** Can an empty result count as passing?

**Answer:** No. Tests must separate compilation/resolution failures from an analyzer completing cleanly with no findings. The fixture did not provide a valid input for the property under test.

### Exercise 6. Null Guards and Branch Correlation

A rule reports possible NPE in `if (enabled) { value = "x"; } if (enabled) { value.length(); }`.

**Question:** What kind of test helps pinpoint the bug?

**Answer:** Path-correlation fixtures and property tests preserving two equivalent conditions. Inspect CFG, abstract-state joins, and path sensitivity; add a positive mutation dropping the assignment or flipping a condition to prove the rule still catches real null paths.

### Exercise 7. Overly Broad Suppression

A method has a false positive NPE and a hard-coded secret on the same line. A developer adds a class-level suppression.

**Question:** What needs to be tested?

**Answer:** Suppression locality: the specific NPE rule is suppressed; the secret rule still reports; findings in other methods still appear. Verify whether class-level scope violates policy.

### Exercise 8. `@SuppressWarnings` Has No Effect

A developer adds a valid Java compiler annotation, yet the analyzer finding still appears.

**Question:** Is the analyzer broken?

**Answer:** Not necessarily. The analyzer may not support that key or may use its own suppression mechanism. Check tool/version docs and write fixtures for actually supported directives; never assume every `@SuppressWarnings` applies to every analyzer.

### Exercise 9. Expired Suppression

A suppression was set for review by March 31, yet CI still skips the finding in May.

**Question:** Is this a rule bug or a policy bug?

**Answer:** Likely a suppression/policy integration bug. Test expiry enforcement, timezone/date sources, expired status, and gate behavior. Never let old suppressions remain valid indefinitely.

### Exercise 10. Java 21 Syntax on a Java 17 Parser

A fixture uses standard Java 21 pattern switch, yet the test harness configures source level 17.

**Question:** Does the analyzer failing to parse prove the rule is broken?

**Answer:** Not yet. The input is invalid for the selected source level. Run Java 21 compatibility tests with a supporting tool/parser, and also test that Java 17 mode properly reports unsupported syntax rather than returning a fake clean result.

### Exercise 11. Analyzer Runtime vs. Source Level

The analyzer runs on JDK 21 while the project compiles with `--release 11`.

**Question:** Can the analyzer assume source level 21 automatically?

**Answer:** No. The analyzer’s runtime JDK and the project’s source release are distinct settings. Pass exact source level/classpath/platform APIs so parsing and semantic resolution match the build.

### Exercise 12. `String.strip()` API

A rule treats `String.strip()` as a safe SQL transformation because it removes whitespace.

**Question:** Which test exposes the model flaw?

**Answer:** Positive taint test: untrusted input passing through `strip()` into SQL concatenation must still be reported. `strip()` does not encode SQL syntax and is not an SQL sanitizer. Add a Java 8 test to distinguish an API absent in that platform release from Java 11+ tests.

### Exercise 13. Renamed Rule ID

Rule v1 `NULL-01` is renamed to `NULL-RECEIVER-02` in v2; old suppressions stop working.

**Question:** How should this be managed?

**Answer:** Maintain a reviewed rule migration mapping, test legacy suppression compatibility, or require re-review. Never guess new IDs from titles; record whether semantics changed or rules were split/merged.

### Exercise 14. Property Generator Producing Garbage Syntax

A generator creates 10,000 arbitrary Java strings; 9,900 fail to parse.

**Question:** Does this test rule semantics well?

**Answer:** No. It mostly tests parser robustness. For semantic rules, generate valid ASTs/programs by grammar, compile at the target language level, and separate syntax-fuzz tests from rule property tests.

### Exercise 15. Mutation Removes Propagation

Upon deleting propagation through return values, the entire test suite still passes.

**Question:** What is missing from the corpus?

**Answer:** Missing interprocedural taint fixtures with source in caller, return through helper, and sink in another caller/callee. Add positive/negative cases and a mutation regression to verify summary/return propagation.

### Exercise 16. Differential Analyzer Versions

Analyzer v2 detects more findings than v1 on the same commit.

**Question:** Can we conclude v2 is better?

**Answer:** Not from count alone. Classify new/removed/moved findings, check rule/model/scope changes, verify TP/FP on the corpus, and measure performance/coverage. Higher counts can mean better coverage or more FPs.

### Exercise 17. Incremental vs. Full Scan Differ

A full scan detects SQL taint, while an incremental scan misses it on the same revision.

**Question:** How should this be handled?

**Answer:** Inspect dependency invalidation, changed files, call graph/summary caches, and source/sink contexts. If the engine commits to equivalence, this is a regression; if incremental mode has limits, document them and never use it as the sole gate for that property.

### Exercise 18. Preview Features

A preview syntax fixture passes on release N with preview enabled, yet fails on release N+1 when the feature changed/finalized.

**Question:** Should the old expected output be kept?

**Answer:** Do not keep it blindly. Update the fixture to the official grammar/semantics of the new release, checking parser AST and rule behavior. Preview and finalized features are two potentially different modes.

### Exercise 19. Suppression on Generated Source

An annotation processor generates a class with a suppression annotation, yet a bytecode analyzer does not see it due to retention/placement.

**Question:** What needs checking?

**Answer:** Verify retention policy, generated sources, compiled bytecode, and the analyzer’s suppression mechanism. If unsupported by the tool, use another audited policy mechanism; never assume source annotations always carry through to bytecode findings.

### Exercise 20. Performance Regression

A new rule passes all fixtures yet multiplies CI duration by 8x and times out on large modules.

**Question:** Should the rule be released immediately?

**Answer:** Not yet. Profile root causes, test complexity, memory/solver budgets, timeout semantics, and work reduction. If timeouts drop coverage, reports must say incomplete; never ship with a fake green gate merely because small positive/negative fixtures passed.

## 24. Checklist for Reviewing a Rule Change

1. **Specification:** Does the rule state a clear property with scope and assumptions?
2. **Positive cases:** Are there fixtures for every major failing path, overload, and key API?
3. **Negative cases:** Are there near-miss safe pairs to guard against false positives?
4. **Boundary paths:** Are branches, loops, exceptions, aliases, and return/field propagation covered where relevant?
5. **Semantic resolution:** Are classpath, inheritance, overloads, and library contracts tested?
6. **Property tests:** Are suitable invariants checked, such as alpha-renaming, whitespace, or file-order invariance?
7. **Metamorphic tests:** Do semantics-preserving and semantics-changing transformations have clear expected relations?
8. **Generators:** Are valid, bounded, reproducible programs generated, with seeds and minimized reproducers saved?
9. **Oracle:** Is expected behavior independently reviewed, not just snapshotted old output?
10. **Suppression:** Are keys, scope, locality, expiry, reasons, and interaction with other rules tested?
11. **Language matrix:** Are source levels, preview, JDK/compiler, target bytecode, and runtime APIs separated?
12. **Bytecode:** Are synthetic methods, line mapping, class versions, and metadata verified?
13. **Regression:** Does the corpus retain past FPs/FNs and production bugs?
14. **Mutation:** Does the test suite catch critical rule mutations?
15. **Differential:** Do rule/tool upgrades have ID mappings, semantic reviews, and baseline migrations?
16. **Performance:** Are runtime/RSS/path budgets and timeout behavior within thresholds?
17. **Output:** Are rule IDs, messages, locations, fingerprints, and SARIF/report schemas accurate?
18. **CI:** Are fast/deep tests and release validation cleanly tiered without dropping mandatory tests?
19. **Compatibility:** Are unsupported syntax or incomplete scans prevented from reporting as clean results?
20. **Documentation:** Are rule help, limitations, suppression instructions, and version support updated?

## 25. Summary

1. **Rule testing needs both positive and negative cases**; checking only that a finding appears fails to control false positives.
2. **Test oracles must be independent of implementation** and verify rule IDs, locations, and evidence rather than finding counts alone.
3. **Property-based testing** for static analyzers should generate valid Java ASTs/programs and test invariants with explicit preconditions.
4. **Metamorphic testing** checks before/after relationships under transformations like alpha-renaming, comments/formatting, guards, or parameter binding; semantics and source locations must be checked separately.
5. **Suppression is part of the rule contract**: it must match the right rule, right scope, carry reason/owner/review, and never hide unrelated findings.
6. **False positive suppression differs from accepted-risk waivers**; suppressions do not fix bugs, and expiration/unused states must be tested.
7. **Java versions have multiple dimensions**: analyzer runtime JDK, source level, compiler, target bytecode, runtime, and preview flags; they cannot be collapsed into one number.
8. **Compatibility matrices** must check parsers, semantic resolution, bytecode, generated code, and API models across the releases a project supports.
9. **Differential and mutation testing** catch regressions when changing rules/models/tools, yet every change still requires independent oracles and semantic review.
10. **Trustworthy CI** preserves regression corpora, seeds/reproducers, and performance budgets, distinguishing failures, unsupported syntax, and timeouts from clean results.

**Conclusion:** A static analysis rule is only trustworthy when its test suite proves **it catches the right bug patterns, stays silent on safe cases, preserves results across equivalent transformations, respects suppressions within permitted scopes, and handles the exact Java versions used by the project**. Property testing, suppression testing, and language compatibility help teams upgrade analyzers/rules under control, safeguard finding quality, and deploy rules into IDE, build, and CI without turning noisy warnings or hidden bugs into fake green builds.
