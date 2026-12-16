# Defining Violation Conditions and Valid Near-Miss Cases

> **Context:** This lesson belongs to the **Rule Design and Testing** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module helps learners understand static analysis of Java source code and bytecode, from control flow, data flow, and abstract interpretation to bug detection and security risk rules; it also builds skills in reading warnings, identifying false positives, and integrating analyzers into IDEs, builds, and CI. This lesson focuses on the foundational step when building a rule: **precisely defining which states constitute a violation, and then verifying that the rule distinguishes them from similar-looking yet valid code**.

**Principle:** A good rule does not merely find one bad example. It must express the **violation condition**, understand the conditions that make behavior safe, and have a test suite proving that boundary. Writing a pattern that merely “looks dangerous” causes the rule to over-report. Omitting a necessary condition causes the rule to miss real bugs.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Translate security/quality requirements into a **property** checkable on Java source or bytecode.
2. Write violation conditions structured around **source, propagation, sink, guard, context, and postcondition** when appropriate.
3. Distinguish a dangerous-looking code pattern from an execution path that genuinely violates the property.
4. Design close **positive/negative** pairs to test a rule’s boundaries.
5. Identify the semantic dimensions to consider: CFG, path condition, data flow, alias/heap, exceptions, interprocedural calls, and API contracts.
6. Build test suites for null dereference, SQL injection, resource ownership, and array bounds.
7. Distinguish **true positive**, **false positive**, **false negative**, **unknown/incomplete**, and **policy mismatch**.
8. Use boundary tests, mutation tests, metamorphic tests, and regression fixtures to detect rules that are too broad or too narrow.
9. Evaluate rule quality by finding accuracy, coverage of target cases, and triage cost.
10. Write a rule specification clear enough for others to review, implement, test, and maintain.

## 2. Start from the Property, Not from a Regex

A rule is often requested as a short sentence:

- “Do not dereference a null value.”
- “Do not concatenate untrusted input into SQL.”
- “Close resources after use.”
- “Do not access an array out of bounds.”

These sentences describe goals, **not yet machine-checkable conditions**. They still lack context and valid exceptions.

For example, “do not dereference a null value” must distinguish:

- A definitely null reference;
- A possibly null reference;
- A nullable reference that has already been guarded;
- A reference checked on one branch but reassigned on another;
- A return from a method with a non-null contract;
- A return from an unmodeled external call;
- A field that could be mutated by another thread.

A rule that merely looks for `x.length()` or `x.field` syntax cannot answer those questions.

### 2.1. Turning a Requirement into a Concrete Property

A property should explicitly state:

1. **Target:** what kind of expression, call, resource, or data?
2. **Trigger condition:** when does the rule start caring?
3. **Violation condition:** what state or execution path makes the behavior wrong?
4. **Exclusion condition:** what valid cases must be ignored?
5. **Scope:** an expression, method, class, module, or interprocedural?
6. **Assumptions:** what nullness contracts, source/sink models, ownership, frameworks, or classpath?
7. **Evidence:** what location, trace, or witness can the rule provide?
8. **Limitations:** when information is missing, does the rule report unknown, skip, or warn conservatively?

### 2.2. Natural-Language Specification Example

**Property:** Do not execute dynamic SQL whose syntax is constructed from untrusted data.

**Violation conditions:**
- There is an identified untrusted data source;
- Data flows into an SQL expression;
- Data can affect statement syntax;
- The statement reaches an execution sink;
- There is no parameterization/allowlist mechanism appropriate for the data’s position.

**Similar-looking but valid cases:**
- Input is bound to a PreparedStatement placeholder as a value;
- Input is mapped to an identifier in a constant allowlist;
- The string data is only logged, not executed as SQL;
- The string comes from a trusted constant, not from a request;
- The path from source to sink is infeasible under path conditions.

This specification enables writing much clearer tests than a regex searching for plus signs in SQL strings.

## 3. Rule Model: A Predicate Over the Program

A rule can be viewed as evaluating:

\[
Violation(P, p, C, A)
\]

Where:

- `P`: the program or artifact being analyzed;
- `p`: the location/operation under consideration;
- `C`: context including paths, callers, object state, and contracts;
- `A`: assumptions/models about APIs, sources, sinks, ownership, and runtime.

Conceptual rule outcomes:

- **Proven violation:** the wrong condition is proven or has a witness;
- **Possible violation:** conservative analysis cannot rule out the bug;
- **No violation in model:** safety conditions are proven;
- **Unknown:** insufficient information or budget exceeded to conclude.

Not every product exposes all four states. However, a rule designer should distinguish them in thinking and in the test harness.

### 3.1. A Rule Can Be Decomposed into Smaller Predicates

```text
isSource(value)
flowsTo(value, sqlExpression)
affectsSqlSyntax(value, sqlExpression)
reachesExecutionSink(sqlExpression)
isProperlyParameterized(value, context)
isAllowedIdentifier(value, context)

Violation =
    isSource
    AND flowsTo
    AND affectsSqlSyntax
    AND reachesExecutionSink
    AND NOT safeForThisContext
```

This structure makes each part reviewable. If the rule reports wrongly, you can trace the fault to an overly broad source model, wrong propagation, wrong sink model, missing sanitizer/parameterization semantics, unpreserved path feasibility, or lost context across helpers.

### 3.2. Necessary vs. Sufficient Conditions

Do not confuse a symptom with a sufficient condition.

For example:
- Having a plus sign in a string is not sufficient to conclude SQL injection;
- Having a PreparedStatement is not sufficient to conclude all dynamic SQL is safe;
- Having a resource-close call is not sufficient to conclude the resource is released on all paths;
- Having `if (x != null)` is not sufficient to conclude `x` is non-null at every subsequent dereference;
- Having `index < array.length` is not sufficient to conclude the index is non-negative.

A rule must define the **minimal set of conditions** to emit a finding, and which cases must stay in an unknown state.

## 4. Writing a Rule Specification Before Implementation

A rule specification should follow a stable structure:

```text
Rule ID:
Title:
Property:
Scope:
Relevant Java operations/APIs:
Trigger:
Violation predicate:
Safe/allowed conditions:
Required source/sink/contract models:
Path/alias/exception assumptions:
Expected finding location:
Evidence/trace:
Severity rationale:
Known limitations:
Positive fixtures:
Negative fixtures:
Boundary fixtures:
Regression fixtures:
```

### 4.1. Specification Example: Nullable Dereference

```text
Rule ID: JAVA-POSSIBLE-NULL-DEREFERENCE

Property:
  A dereferenced reference must be non-null on every feasible path
  reaching the dereference.

Trigger:
  Field access, method invocation, array access, unboxing,
  monitor operation or other null-sensitive operation.

Violation:
  At least one feasible path reaches the operation with receiver
  or operand in a state that may be null.

Allowed:
  A dominating guard or contract proves non-null on all reaching paths.
  The reference is assigned a known non-null value on each such path.

Unknown:
  Required callee summary or external contract is unavailable.

Evidence:
  Dereference location, value origin, path condition and relevant assignments.
```

This specification is more concrete than “do not use null.” It also indicates which tests need to be written.

## 5. Violation Conditions Must Follow Java Semantics

A Java rule must understand relevant language/API behavior, not just source shape.

Commonly important factors:

- Expression evaluation order;
- Short-circuit evaluation of && and ||;
- Boxing/unboxing;
- Overload resolution and static types;
- Exception flow;
- Mutation and aliases;
- Dynamic dispatch;
- Method side effects;
- Lambdas/callbacks;
- Concurrency if the property depends on threads;
- API contracts and runtime versions.

### 5.1. Short-Circuiting: Guards Have Order-Dependent Meaning

```java
if (value != null && value.length() > 0) {
    use(value);
}
```

The right-hand side is only evaluated when the left-hand side is true. Therefore, at `value.length()`, `value != null` is established on that execution path.

Compare:

```java
if (value == null || value.length() == 0) {
    return;
}
use(value);
```

Reaching `use(value)` can only occur when the overall condition is false. Under the semantics of `||`, that rules out `value == null`. A rule that only looks for `value.length()` without analyzing short-circuiting may over-report.

### 5.2. Unboxing Is Also a Null-Sensitive Operation

```java
static int score(Integer value) {
    return value;
}
```

Java unboxes `Integer` to `int`; if `value == null`, unboxing throws `NullPointerException`. A rule looking only for `.method()` or `.field` will miss this case.

### 5.3. Null Checks Can Be Invalidated by Assignment

```java
if (name == null) {
    return 0;
}
name = maybeNull();
return name.length();
```

The first guard does not protect the newly assigned value. The rule needs to track definition-use and data flow, not just search for the nearest guard in source.

## 6. Valid Near-Miss Cases: Negative Tests Are Mandatory

A rule cannot be evaluated solely by the number of positive fixtures. **Negative fixtures** test whether the rule understands the conditions that make a pattern safe.

| Positive case | Similar-looking negative case | Semantic point |
| --- | --- | --- |
| Direct dereference of nullable value | Returning guard before dereference | Dominating condition |
| Guard then reassign null | Guard, no subsequent assignment | Reaching definitions |
| Unbox possibly-null Integer | Default value before unbox | Value state |
| Possibly-null field | Constructor guarantees non-null field and no mutation | Object invariant |
| Callee may return null | Verified normal-return non-null contract | Interprocedural summary |
| Two independent branches assigning values | Two correlated conditions on same boolean variable | Path sensitivity |

### 6.1. Negative Test Does Not Mean “No Warnings Means Correct”

If the analyzer did not run the rule, the parser did not understand the source, or the class was skipped, a negative test does not prove the rule is accurate.

A good test harness must verify:
- The rule was actually loaded;
- The input was parsed/analyzed;
- No related errors or skips occurred;
- Finding count/location matches expectations;
- Run status is complete for the fixture.

## 7. Complete Example: Designing a Null Dereference Rule

### 7.1. Positive: Unguarded Dereference

```java
final class NullExamples {
    static int unsafe(String name) {
        return name.length();
    }
}
```

If callers may pass null under the current contract, the rule should detect a possible NPE.

### 7.2. Negative: Returning Guard

```java
static int guarded(String name) {
    if (name == null) {
        return 0;
    }
    return name.length();
}
```

On paths reaching the dereference, `name != null`. Should not report.

### 7.3. Positive: Guard Invalidated by Reassignment

```java
static int reassigned(String name, boolean reset) {
    if (name == null) {
        return 0;
    }
    if (reset) {
        name = null;
    }
    return name.length();
}
```

With `name = "ok"` and `reset = true`, the method throws NPE. The rule must track the new assignment.

### 7.4. Negative: Optional Handling Missing Values

```java
import java.util.Optional;

static int optionalLength(String name) {
    return Optional.ofNullable(name)
            .map(String::length)
            .orElse(0);
}
```

Missing values are turned into a fallback value. A null dereference rule should not warn just because `ofNullable` or `Optional.empty` appears in the method.

### 7.5. Positive/Negative Around Method Contracts

```java
static String required(String input) {
    if (input == null) {
        throw new IllegalArgumentException("input required");
    }
    return input;
}

static int safeCaller(String input) {
    return required(input).length();
}
```

If the analyzer has an accurate summary that **every normal return** from `required` is non-null, the caller is safe. However, if an external method has no model or an incorrect annotation, the state should be unknown/possible rather than assuming the return is non-null.

### 7.6. Lesson from the Examples

The rule does not just ask “is the variable declared with type String?”. It needs to determine **the value at the exact dereference point**, along every execution path that can reach it, including relevant assignments, exceptions, and contracts.

## 8. Complete Example: Designing an SQL Injection Rule

### 8.1. Property

Untrusted data must not control the syntax of an executed SQL statement. For data values, parameter binding is usually the appropriate defense. For table/column names or keywords, an allowlist/mapping to trusted identifiers is required because placeholders do not directly replace SQL identifiers.

### 8.2. Positive: Concatenating Data into SQL

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;

static void unsafe(Connection connection, String userInput)
        throws SQLException {
    String sql =
            "SELECT id FROM users WHERE name = '" + userInput + "'";
    try (Statement statement = connection.createStatement()) {
        statement.executeQuery(sql);
    }
}
```

For this to be a positive test of a taint rule, the harness must mark `userInput` as an untrusted source (or call the method via an HTTP source model), and `executeQuery` as a sink. The variable name `userInput` alone is not enough to create a trust label in every engine.

### 8.3. Negative: Parameter Binding

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

static void safe(Connection connection, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {
        statement.setString(1, userInput);
        statement.executeQuery();
    }
}
```

`userInput` remains untrusted but is passed as a value parameter. An SQL injection rule following the value-in-SQL-syntax property should not report this path.

### 8.4. Negative: Identifier Allowlist

SQL placeholders are not a way to bind column names. If the user selects a sort field, keys can be mapped to a set of constant identifiers:

```java
static String sortColumn(String requested) {
    if ("created".equals(requested)) {
        return "created_at";
    }
    if ("total".equals(requested)) {
        return "total_amount";
    }
    throw new IllegalArgumentException("unsupported sort key");
}

static String orderQuery(String requested) {
    return "SELECT id FROM orders ORDER BY " + sortColumn(requested);
}
```

A rule that understands allowlists can exclude this path if it proves every normal return belongs to the safe identifier set. A rule without a model for the helper may report a potential finding or unknown; do not assume it understands automatically.

### 8.5. Near-Miss: String Contains Input but Never Reaches a Sink

```java
static String preview(String userInput) {
    return "Search term: " + userInput;
}
```

This is a display/log string, not an SQL execution sink. SQL injection should not be reported merely because input is concatenated into a string.

### 8.6. Near-Miss: Input Is a Trusted Constant

```java
static String query() {
    String sort = "created_at";
    return "SELECT id FROM orders ORDER BY " + sort;
}
```

The string is constructed dynamically in syntax, but the data is constant. If the rule only looks for string concatenation, it will over-report.

### 8.7. Questions to Answer Before Concluding

- Where is the source defined?
- Is it tracked through methods, fields, collections, and wrappers?
- Which sink actually executes SQL?
- Is the sanitizer/allowlist context-appropriate?
- How is parameter binding modeled?
- Are dynamic identifiers checked against an allowed set?
- Are unresolved external calls unknown or assumed safe?

## 9. Complete Example: Resource Ownership and Lifecycle

### 9.1. Positive: Method-Created Resource Not Closed

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static String unsafeRead(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    return reader.readLine();
}
```

If the method creates `reader` and retains ownership, yet neither closes it nor transfers ownership, this is a grounded resource leak case. Both return paths and exceptional exits must be considered.

### 9.2. Negative: try-with-resources

```java
static String safeRead(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

Try-with-resources guarantees releasing the resource upon leaving the block per Java semantics, even when the body throws an exception.

### 9.3. Near-Miss: Borrowed Resource

```java
static String firstLine(BufferedReader borrowed) throws IOException {
    return borrowed.readLine();
}
```

If the contract says the caller creates and owns `borrowed`, the callee must not close it. A rule that only sees “reader was not released in the method” may report a false positive. An ownership model or API contract is needed.

### 9.4. Near-Miss: Ownership-Transferred Resource

```java
static BufferedReader open(Path path) throws IOException {
    return Files.newBufferedReader(path);
}
```

Releasing the resource before returning must not be required. The rule needs to understand **ownership transfer** and may track whether the caller releases it later, depending on analysis scope.

## 10. Complete Example: Array Bounds and Boundary Conditions

### 10.1. Positive: Off-by-One

```java
static int lastWrong(int[] values) {
    return values[values.length];
}
```

An array has valid indices from 0 to `length - 1`. Accessing `values.length` is always out of bounds when the array is non-null.

### 10.2. Negative: Proper Loop

```java
static long sum(int[] values) {
    long total = 0;
    for (int i = 0; i < values.length; i++) {
        total += values[i];
    }
    return total;
}
```

The condition `i < values.length` guarantees the index does not reach `length` on each iteration, assuming `i` is not modified outside the loop header.

### 10.3. Positive: Missing Lower Bound

```java
static int unsafeAt(int[] values, int index) {
    if (index < values.length) {
        return values[index];
    }
    return 0;
}
```

The condition checks only the upper bound; `index` can still be negative. A rule that merely looks for `index < values.length` and concludes safety will miss this.

### 10.4. Negative: Both Bounds Checked

```java
static int safeAt(int[] values, int index) {
    if (values == null) {
        return 0;
    }
    if (index < 0 || index >= values.length) {
        return 0;
    }
    return values[index];
}
```

This is safe for both null and array bounds on paths reaching the access. A specialized bounds-only rule may ignore null as a separate property; tests should isolate each rule to know what is being proven.

## 11. Near-Miss Cases to Include in a Test Suite

| Property | Positive | Valid Near-Miss | Condition to Distinguish |
| --- | --- | --- | --- |
| Null dereference | Guard then null reassignment | Guard dominating dereference | Reaching definitions/path |
| SQL injection | Untrusted value concatenated into executed SQL | PreparedStatement bind | SQL syntax vs bound value |
| SQL injection | Unallowlisted dynamic identifier | Identifier from constant allowlist | Possible value set |
| Resource leak | Create stream without releasing | Try-with-resources | Lifecycle across all exits |
| Resource ownership | Callee creates resource then drops it | Borrowed resource | Who owns/releases |
| Array bounds | Negative index or equal to length | Both lower and upper checked | Inclusive/exclusive boundary |
| Division by zero | Divisor may be 0 | Guard divisor != 0 | Path condition |
| Hard-coded secret | Literal credential used in practice | Harmless test placeholder | Secret classification/context |
| Path traversal | Input concatenated into filesystem path | Appropriate canonical/allowlist validation | Path normalization and boundary |
| Authorization | Self-reported request user ID used in query | Authenticated principal and ownership check | Trust source and access policy |

A good rule suite needs more than one positive and one negative. It must represent **different ways of expressing the same semantics** in real codebases.

## 12. CFG and Path Conditions: Determining Which Paths Can Trigger a Bug

A Control Flow Graph (CFG) represents basic blocks and control edges. A path-sensitive rule uses conditions along the path to determine state at an operation.

```java
static int safe(boolean flag) {
    String value = null;
    if (flag) {
        value = "ok";
    }
    if (flag) {
        return value.length();
    }
    return 0;
}
```

The path to `value.length()` has path condition `flag == true`. On that path, the assignment `value = "ok"` has occurred.

Compare:

```java
static int unsafe(boolean flag) {
    String value = null;
    if (flag) {
        value = "ok";
    }
    return value.length();
}
```

When `flag == false`, `value` remains null. There is a bug witness.

### 12.1. Joining State Can Create False Alarms

A path-insensitive analysis may merge:

```text
value = null  on one path
value = "ok"  on another path
join -> MaybeNull
```

Without preserving the correlation between `flag` and `value`, it may report at `safe` even though the buggy path is infeasible. This is why negative fixtures must include correlated branch conditions.

### 12.2. Do Not Confuse a Guard with Dominance

A guard only protects a dereference if every path to the dereference passes through the condition ensuring the property, and no mutation invalidates the property.

A guard in another branch, or after the dereference, is not protection. The rule must understand dominance and state transitions, not just line proximity.

## 13. Data Flow, Aliases, and Heap State

Java variables can reference the same object. If a rule tracks nullness/resources/taint, aliases can determine whether an assignment or mutation affects another location.

```java
final class Box {
    String value;
}

static int aliasExample(Box first, Box second) {
    second = first;
    first.value = null;
    return second.value.length();
}
```

After `second = first`, both reference the same object. Assigning `first.value = null` also makes `second.value` null. A rule that only tracks local variable names without heap/alias tracking may miss this.

### 13.1. Field Sensitivity

If an analyzer only tracks objects as a single blob, it may merge multiple fields into one abstract state, creating false positives. If distinguishing `box.name` and `box.id` is required, the rule/model must track field-sensitive facts or accept a clearly stated limitation.

### 13.2. Array/Collection Sensitivity

Data may be written into an array/collection and read elsewhere. The rule needs to know whether element/index abstraction is required. Not every analyzer tracks individual indices; test against real project cases.

### 13.3. Mutability and External Calls

A method call can mutate an object through an alias. Without a body/summary, the analyzer may have to keep `unknown`. Assuming a helper does not modify arguments without evidence can cause false negatives.

## 14. Interprocedural Analysis and API Contracts

Rules often span multiple methods:

```text
controller
  -> service
    -> helper
      -> repository
        -> sink
```

An intraprocedural rule looking only at the current method may fail to follow source-to-sink or ownership transfer. Interprocedural analysis requires a call graph, method summaries, and contracts.

### 14.1. Caller/Callee Responsibilities

Contract examples:

- Caller must pass non-null;
- Callee checks precondition and throws specified exception;
- Callee returns non-null on every normal return;
- Returned resource belongs to caller;
- Method does not retain a reference beyond the call duration.

If a rule trusts an `@NonNull` annotation while the implementation has a path returning null, it may reach the wrong conclusion. Tests should cross-check annotations/contracts against runtime implementations.

### 14.2. Overriding and Dynamic Dispatch

An interface method can have multiple implementations with different nullness/side effects. The rule must specify:
- Are all override targets analyzed?
- Is the interface contract or implementation used?
- If an implementation is missing from the classpath, is the result unknown or assumed safe?

### 14.3. Exceptions Are Control-Flow Paths

Resource lifecycles and state mutations can differ between normal returns and exceptional exits. A method that releases a resource at the end can still throw before that statement and leak.

Rules must consider checked/unchecked exceptions, catch/finally, try-with-resources, returns inside try/finally, suppressed exceptions, and ownership transfer when a method throws.

## 15. Designing a Test Suite: From One Example to a Boundary Matrix

A rule test suite should contain multiple groups:

- **Positive fixtures:** real violations on short paths, through helpers, fields/aliases, exceptions/branches, and dependencies/models.
- **Negative fixtures:** proper guards, parameterization, allowlists, proper ownership, non-null contracts, no source-to-sink flow, unexecuted sinks, infeasible error paths.
- **Boundary fixtures:** null/non-null; empty/blank; indices -1, 0, length-1, length; 0/negative/max/overflow numbers; empty/relative/absolute/traversal paths; empty/single/multi-element collections.
- **Context fixtures:** static/instance, final/overridable, private/public, lambdas/callbacks, generated code, reflection/proxies, JDK/library versions.
- **Incomplete fixtures:** missing dependencies/models or reduced budgets to verify unknown/partial status rather than silent skipping.

Do not use incomplete fixtures as negative tests. “No finding because a class is missing” is not proof of rule accuracy.

## 16. Expected Findings Must Check Location and Trace

A test should not merely assert:

```text
expectedWarnings = 1
```

A warning at the wrong location can still yield the right count. It is better to check rule ID, file, method/symbol, line/operation, finding count, and trace.

Example:

```text
ruleId: JAVA-POSSIBLE-NULL-DEREFERENCE
file: NullExamples.java
method: reassigned
operation: value.length()
expected: exactly one finding
trace:
  parameter -> null guard -> reassignment -> dereference
```

For taint rules, the trace may need source, propagation steps, sanitizer/validator, and sink. For resource rules, the trace should indicate allocation, ownership, and unreleased exit.

### 16.1. Stable Assertions Instead of Hard-Locking Line Numbers

Refactoring to add comments or imports can shift line numbers without changing the bug. The test harness can prefer rule ID, method/symbol, sink/operation, finding fingerprint, or appropriate source spans. Locations should still be reviewable, while avoiding brittle tests that break over an unrelated line shift.

## 17. Mutation Testing: Checking Whether the Rule Detects Losing Safety Conditions

Mutation testing creates program variants with small intentional changes and checks whether the test suite/rule reacts appropriately.

Null guard:

```java
// Safe baseline
if (value == null) {
    return 0;
}
return value.length();
```

Mutation:

```java
// Guard removed
return value.length();
```

Expect baseline to have no finding and the mutant to produce a finding.

For SQL:
- Safe baseline: PreparedStatement bind;
- Mutant: concatenate input into SQL text;
- Expected: new finding.

For resources:
- Safe baseline: try-with-resources;
- Mutant: remove release mechanism and do not transfer ownership;
- Expected: resource leak finding.

### 17.1. Mutation Scores Must Be Read Carefully

A mutant that does not fail the test might be because the rule missed it, the mutant did not alter semantics, the fixture did not run, the scanner did not analyze the file, the rule was disabled, cache was stale, or the output parser/importer failed.

Therefore, verify **scan completeness and rule activation** before labeling it “rule missed bug.”

## 18. Metamorphic Testing: Changing Representation While Preserving Properties

Metamorphic tests examine transformations that, under expected semantics, **should not change the conclusion** or **must change the conclusion**.

### 18.1. Transformations That Should Preserve Safe Results

If comments are added, local variables renamed, or code reformatted without changing semantics, the rule result should be equivalent:

```java
// Before
if (name == null) return 0;
return name.length();
```

```java
// After: rename and format only
if (displayName == null) {
    return 0;
}
return displayName.length();
```

Additional warnings should not appear just because a variable name changed, unless the rule intentionally targets naming/style.

### 18.2. Transformations That Must Make Findings Appear

If a guard is removed or a non-null return is changed to null, a nullness rule should react. If PreparedStatement is changed to string concatenation, a taint rule should detect it when the source is truly untrusted.

### 18.3. Metamorphic Relations Must Be Specified in Advance

Not every refactor is semantics-preserving. For instance, replacing `if (x != null)` with a helper `isPresent(x)` is only safe if the helper contract and side effects are verified. Do not use arbitrary transformations as an oracle.

## 19. False Positives and False Negatives in Rule Design

**False positive:** the rule reports a violation, but the code does not violate the property under the contract.

Causes may include path-insensitive joins, overly broad source/sink models, lack of alias/field precision, misunderstanding guards/helpers, wrong ownership models, missing framework semantics, binary/source mismatches, or policy mismatches.

**False negative:** the code violates the property, but the rule does not report it.

Causes may include unmodeled sources/sinks, excluded dependencies/callees, unresolved call graphs, stale caches, disabled rules, unsupported syntax/bytecode, path/depth budgets cutting off paths, bogus sanitizers or wrong annotations, or unfollowed data flow through fields/collections/reflection.

**Unknown is not a verified FP or FN.** If missing dependencies make it impossible to know whether a return can be null, the accurate status may be unknown. Only when a real bug is known to exist and the rule misses it is FN confirmed; only when the warned path is proven infeasible is FP confirmed.

\[
Precision = \frac{TP}{TP+FP}
\qquad
Recall = \frac{TP}{TP+FN}
\]

A security rule may choose to warn conservatively to preserve recall, but if FP is too high, reviewers may overlook TPs as well. Good design prioritizes accurate source/sink/guard semantics, provides easily verifiable traces, reduces FPs with accurate models, and tracks FNs via benchmarks/regression tests.

## 20. Rule Tests Must Also Check Reporting and Operations

A fixture suite can run properly yet CI can still mishandle it if a report importer or gate drops findings.

Include:
1. Positive/negative rule fixtures;
2. Parser/compiler/extractor tests;
3. Report schema/import tests;
4. Cache/invalidation tests if results are cached;
5. Quality gate tests with TP/FP/baseline;
6. Incomplete/unsupported/timeout tests;
7. Source/bytecode provenance tests.

A valid test case does not merely assert a finding. It also confirms the scanner **actually analyzed the right input**.

## 21. Choosing Severity and Describing Findings

Severity is not the violation condition. A rule first defines the property and finding; policy can then assign severity based on impact.

A useful finding should state the violation condition, location, relevant values/sources, trace or path, why safe cases do not apply, contract-based remediation, and rule limitations/assumptions.

Message example:

```text
Possible null dereference:
The value returned by Map.get("displayName") may be null
when the key is absent. The next operation calls String.length().
Validate the required key or apply the documented optional-value fallback.
```

The message should not say “application definitely crashes” if the rule only proves possibility and the input path still depends on callers.

## 22. Designing Rules So Reviewers Can Verify Them

A reviewer should be able to answer:

1. Which property does the rule detect?
2. Where is the trigger?
3. What is the witness/path?
4. What conditions make the code safe?
5. Why are negative fixtures not reported?
6. What source/sink/model assumptions exist?
7. When data is missing, what is the status?
8. Is there any impact on performance or analysis depth?
9. Is there a narrow suppression mechanism if an FP is proven?
10. Do tests lock down known regressions?

If you cannot explain **why a near-miss case is not reported**, the specification is incomplete.

## 23. Rule Design and Testing Workflow

```mermaid
flowchart TD
    A["Lock property and contract"] --> B["Write violation predicate"]
    B --> C["List safe/near-miss cases"]
    C --> D["Identify Java semantics and analysis facts"]
    D --> E["Write positive/negative/boundary fixtures"]
    E --> F["Implement rule"]
    F --> G["Run fixtures + check trace/location"]
    G --> H{"TP/FP/FN/unknown match expectations?"}
    H -->|"No"| I["Fix model, predicate, or tests"]
    I --> F
    H -->|"Yes"| J["Mutation/metamorphic/regression tests"]
    J --> K["Review limitations and cost"]
    K --> L["Version rule, docs, and integrate CI"]
```

Practical order:
- Specify property;
- Define source/sink/operation;
- List safe conditions;
- Write fixtures before or alongside implementation;
- Implement with appropriate AST/CFG/dataflow;
- Check finding location and trace;
- Run negative and boundary cases;
- Try mutation/metamorphic tests;
- Measure performance, completeness, and FP/FN;
- Review, version, and integrate into CI.

Do not just implement the first pattern and use that exact pattern as the test; doing so easily tests the implementation against its own flawed assumptions.

## 24. Example Complete Test Matrix for a Rule

Suppose the rule is JAVA_SQL_DYNAMIC_QUERY:

| ID | Description | Expected Result | Reason |
| --- | --- | --- | --- |
| SQL-01 | HTTP parameter concatenated into SQL, executed via Statement | Finding | Source→syntax→sink |
| SQL-02 | HTTP parameter bound via PreparedStatement | No finding | Bound value |
| SQL-03 | User input used as sort key, via constant allowlist | No finding if model proves allowlist | Bounded identifier set |
| SQL-04 | User input concatenated into log string | No finding | No SQL sink |
| SQL-05 | Constant query concatenating constants | No finding | No untrusted source |
| SQL-06 | Input passes through helper then reaches sink | Finding | Interprocedural propagation |
| SQL-07 | Helper in dependency lacking bytecode/model | Unknown or conservative finding | Insufficient information |
| SQL-08 | Input only length-checked then concatenated into SQL | Finding | Length does not eliminate SQL syntax |
| SQL-09 | Faulty sanitizer model | Finding/unknown after fixing model | Do not trust bogus sanitization |
| SQL-10 | Source/sink rule disabled | Harness must detect rule did not run | Must not count as negative |

A good rule suite explicitly specifies **expected results for analysis status** alongside expected findings.

## 25. Anti-Patterns in Rule Design

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Regex finding plus signs in SQL | FPs on constants/previews; misses flow via helpers | Source-to-sink dataflow |
| Only searching `.length()` | Misses unboxing/array/field null-sensitive ops | Identify all dereference operations |
| Only looking for release at end of method | Misses exceptional exits and ownership | Resource lifecycle model |
| Treating all external calls as safe | FNs through libraries | Unknown or verified summaries |
| Treating all inputs as untrusted | FPs on constants/internal data | Trust source model |
| Treating all validations as sanitizers | FNs from wrong-context sanitizers | Context-sensitive model |
| Only having positive fixtures | Cannot measure FPs | Negative/near-miss tests |
| Only asserting finding count | Warnings at wrong locations still pass | Assert rule, symbol, location, trace |
| Not testing boundaries | Misses off-by-one/null/empty | Boundary fixtures |
| Not testing cache/invalidation | Stale results | Incremental/full regressions |
| Suppressing an entire package for one FP | Hides TPs | Narrow, evidence-backed suppression |
| Assigning severity before defining property | Policy mixed with semantics | Separate rule logic and gate policy |

## 26. Practice Exercises

### Exercise 1 — Writing a Predicate for Null Dereference

A rule must detect a dereference if there is at least one feasible path to the operation with a null receiver. State the minimal predicate conditions and at least four exclusion conditions.

### Exercise 2 — Guard Then Reassignment

```java
static int length(String name, boolean reset) {
    if (name == null) return 0;
    if (reset) name = null;
    return name.length();
}
```

Give a failing witness. Why might a rule that only checks for a guard at the start of the method fail?

### Exercise 3 — Two Correlated Conditions

```java
static int safe(boolean ready) {
    String value = null;
    if (ready) value = "ok";
    if (ready) return value.length();
    return 0;
}
```

Is there any input that causes an NPE at the dereference? Why might a path-insensitive analysis report it?

### Exercise 4 — SQL Value Parameter

```java
String sql = "SELECT id FROM users WHERE name = ?";
ps.setString(1, userInput);
ps.executeQuery();
```

Why is `userInput` still untrusted yet not SQL syntax? Which API models does the rule need?

### Exercise 5 — SQL Identifier

A request selects a sort column. Placeholders do not bind identifiers directly. What allowlist design can produce a safe case? What must the rule prove?

### Exercise 6 — String with Input but No Sink

```java
String message = "Searching: " + requestParameter;
logger.info(message);
```

Should SQL injection be reported? If there is another rule for sensitive data logging, what property is that?

### Exercise 7 — Borrowed Resource

```java
static String readOne(BufferedReader borrowed) throws IOException {
    return borrowed.readLine();
}
```

If the caller owns the reader, why should a resource leak rule not require the callee to release it? What ownership model is needed?

### Exercise 8 — Resource Exception Path

A method creates a stream, reads data, then releases it on the last line. If `read` throws `IOException` before that line, can it leak? What Java construct expresses the lifecycle well?

### Exercise 9 — Array Upper Bound

```java
if (index < values.length) {
    return values[index];
}
```

What condition is missing? Give positive/negative boundary values.

### Exercise 10 — Regex-Based Rule

An SQL injection rule reports every string containing `SELECT` plus a variable. State three possible false positives and three possible false negatives.

### Exercise 11 — Missing Source Model

A rule does not report input from `HttpServletRequest.getParameter`, but reports when input is passed from an `@Untrusted` annotation. What causes should be checked before concluding the engine lacks taint analysis?

### Exercise 12 — Wrong Sink Model

A rule reports SQL injection on a string sent to a logger. Why is this a sink modeling error? Which rules need to be separated?

### Exercise 13 — Annotation vs. Implementation

A method is annotated `@NonNull` but has a branch returning null. Callers dereference it and the rule does not report. Where is the bug in rule/test design? State the tests to add.

### Exercise 14 — Alias

```java
Box second = first;
first.value = null;
return second.value.length();
```

Why is a rule tracking only local variables insufficient? What alias/heap facts does the analysis need?

### Exercise 15 — Unknown External Dependency

A callee resides in a JAR without source/model. The rule does not know return nullability. Should it report safe, possible, or unknown? What conditions could change this choice?

### Exercise 16 — Failed Negative Test

A negative fixture has no findings, but logs show the file was excluded. Can the test be considered passing? What else must be checked?

### Exercise 17 — Mutation Test

For a nullness rule, propose a mutation that removes a safe guard. For an SQL rule, propose a mutation turning a bind parameter into concatenation. How should test expectations change?

### Exercise 18 — Metamorphic Test

Rename a local variable and add comments without changing semantics. How should nullness/SQL taint rules change their findings? Are there any exceptions for style rules?

### Exercise 19 — TP/FP/FN

A test suite has 10 real bugs; the analyzer detects 8 real bugs and adds 4 false alarms. Compute precision and recall. If you do not know the 10 real bugs and only review the 12 findings, can recall be computed?

### Exercise 20 — Complete Rule Spec

Pick a Java property (null dereference, SQL injection, resource leak, or array bounds). Write a specification including ID, property, trigger, violation predicate, safe conditions, required models, unknown behavior, finding evidence, positive/negative/boundary fixtures, and limitations.

## 27. Suggested Answers and Reasoning

- **Exercise 1:** The predicate requires a null-sensitive operation where the receiver/operand may be null on at least one feasible path. Exclusions: dominating guard proves non-null, non-null assignment on all reaching paths, normal-return non-null contract, path condition rules out null, or API fallback handles missing values.
- **Exercise 2:** `name="x"`, `reset=true` makes `name` null and then dereferences it. The initial guard does not protect the subsequent assignment; reaching definitions and path state are needed.
- **Exercise 3:** No. The dereference only occurs when `ready=true`, at which point `value` is `"ok"`. A path-insensitive join may merge the null state from the `ready=false` branch with the non-null state, losing the correlation.
- **Exercise 4:** Input is a value bound into a placeholder by the driver, not interpreted as syntax by the SQL parser. Models for `PreparedStatement`, `setString`, and execution semantics are needed.
- **Exercise 5:** Map fixed keys such as `created`→`created_at`, `total`→`total_amount`, rejecting other keys. The rule needs to prove every normal return is in the allowlist and the sink receives that exact string.
- **Exercise 6:** Not SQL injection because there is no SQL execution sink. Sensitive-data logging is a separate property if the data can be a secret/PII and the logger sink is covered by policy.
- **Exercise 7:** The callee does not own the resource; closing it would violate the caller’s contract. A borrowed/owned/transfer ownership model is needed.
- **Exercise 8:** It can leak if `read` throws before release. Use `try-with-resources` to close on both normal and exceptional exits.
- **Exercise 9:** Missing `index >= 0` or rejecting `index < 0`. `-1` is a failing positive; `0` and `length-1` are valid boundaries if the array is non-null; `length` is an upper-bound violation.
- **Exercise 10:** FPs: preview/log strings, constants, or bind parameters. FNs: flow through helpers/fields, source/sink in different methods, dynamic APIs/aliases, or SQL built in another module.
- **Exercise 11:** Check whether the Servlet source model is enabled, dependencies/classpath resolve, overload/version matches, the module is not excluded, and the analyzer supports that framework API.
- **Exercise 12:** A logger is not an SQL execution sink. Separate SQL injection from sensitive-data logging; each rule has its own source/sink/property.
- **Exercise 13:** Annotation/contract does not match implementation; the rule trusts a wrong annotation or lacks verification. Test all normal returns, caller dereferences, and implementation overrides.
- **Exercise 14:** `first` and `second` point to the same object. Mutation through `first` affects `second`; points-to/alias and field-sensitive heap state are needed.
- **Exercise 15:** Unknown/possible depending on engine guarantees. If a verified summary/annotation exists or bytecode dependencies are analyzed, a more accurate conclusion is possible; do not assume non-null.
- **Exercise 16:** No. The fixture was not checked by the analyzer. Tests must assert the file was included, the rule enabled, the scan complete, and no parser/skip errors occurred.
- **Exercise 17:** Removing the guard makes a positive NPE appear. An SQL mutation replacing bind with concatenation must produce a taint finding; the safe baseline reports nothing.
- **Exercise 18:** Semantic rules are unchanged so findings are equivalent; style rules may intentionally inspect names/comments/formatting, so exceptions depend on the property.
- **Exercise 19:** TP=8, FP=4, FN=2. Precision = 8/12 ≈ 66.7%; recall = 8/10 = 80%. If you only review findings without knowing FNs/ground truth, recall cannot be computed.
- **Exercise 20:** Needs a complete specification like the Section 4 template and Section 24 test matrix; must include limitations and status when models are missing.

## 28. Checklist for Reviewing a Rule Before Release

### A. Property and Conditions

- [ ] Does the property clearly describe the erroneous behavior?
- [ ] Are triggers/operations identified?
- [ ] Does the violation predicate have appropriate necessary and sufficient conditions?
- [ ] Are safe/allowed conditions enumerated?
- [ ] Are API contracts and business logic kept distinct?
- [ ] Is unknown/incomplete handled transparently?

### B. Java Semantics and Analysis Model

- [ ] Are CFG, short-circuiting, and path conditions considered?
- [ ] Are reaching definitions and reassignments considered?
- [ ] Are nullness/unboxing/array bounds semantics accurate?
- [ ] Are alias/heap/field effects considered when needed?
- [ ] Are exception flow and resource ownership considered?
- [ ] Are caller/callee, dynamic dispatch, and external summaries considered?
- [ ] Are source/sink/sanitizer models accurate for the API/version?
- [ ] Are generated code, reflection, and unsupported cases documented?

### C. Test Suite

- [ ] Are there positive fixtures?
- [ ] Are there negative/near-miss fixtures?
- [ ] Are there boundary values?
- [ ] Are there interprocedural/alias/exception cases?
- [ ] Are there incomplete/unsupported fixtures?
- [ ] Does it assert rule ID, location, trace, and analysis status?
- [ ] Are there mutation tests for safety conditions?
- [ ] Are there metamorphic tests for semantics-preserving changes?
- [ ] Are regression cases stored per rule version?
- [ ] Do tests prove files were actually analyzed, not excluded?

### D. Operations and Review

- [ ] Is severity separated from detection logic?
- [ ] Does the message explain why it violates and how to fix?
- [ ] Are limitations/assumptions documented?
- [ ] Are performance and triage cost measured?
- [ ] Are rule versions/configs pinned and reports carrying provenance?
- [ ] Are suppressions, if any, scoped and reviewed?
- [ ] Do full/incremental results not diverge unexpectedly?

## 29. Summary

- **A rule must start from a property and contract**, not a regex or API name.
- **Violation conditions must identify source, propagation, sink, path, and context** when the property demands it.
- **Valid near-miss cases are a mandatory part of design**: guards, parameter binding, allowlists, borrowed resources, and infeasible paths test whether the rule understands semantics.
- **Java semantics determine boundaries**: short-circuiting, unboxing, assignment, exceptions, aliases, dynamic dispatch, and ownership can change conclusions.
- **Positive tests measure bug-finding ability; negative tests measure not falsely reporting; boundary/incomplete tests check limits.**
- **Findings must have locations and evidence/traces**, not just the right total warning count.
- **Mutation and metamorphic testing** help verify the rule reacts properly when safety conditions are removed or code only changes form.
- **FP, FN, and unknown are distinct**: lack of evidence is not a proven FP, and no findings does not prove no bugs.
- **Rule logic, severity, and quality gates should be separated** so policy changes do not corrupt the detection predicate.
- **A regression suite must be maintained alongside rule versions, models, and supported scope** to prevent FP/FN regressions on upgrades.

**Key terms:** rule specification, property, violation predicate, trigger, source, propagation, sink, guard, path condition, control-flow graph, dataflow, reaching definitions, alias analysis, heap abstraction, method summary, ownership, positive fixture, negative fixture, boundary test, mutation testing, metamorphic testing, true positive, false positive, false negative, unknown/incomplete.

**Reference guidance:** Consult the Java Language Specification and Java API contracts for semantics of expressions, exceptions, resources, and collections; and the documentation of the analyzer in use for AST/CFG/dataflow, source/sink models, and rule test harnesses. Rule names and examples in this lesson are **teaching examples**, not commitments of a specific static analysis product.
