# Adding Regressions, Measuring Cost, and Documenting Rule Assumptions

## Learning Objectives

After this lesson, you will be able to:

- Write a **static analysis rule contract**: target property, scope, warning conditions, evidence type, limitations, and non-goals.
- Build a regression test suite containing **positive fixtures** with real violations, safe **negative fixtures**, and close boundary cases.
- Verify results by **rule ID, location, symbol, and evidence path**, rather than comparing total warning counts alone.
- Use unit tests, integration fixtures, mutation testing, and metamorphic testing to catch disabled rules, lost sources/sinks, missed interprocedural paths, or over-reporting.
- Measure rule cost by **wall time, CPU, memory, database/IR size, analyzed states/paths, caches, and stability**.
- Design benchmarks with representative datasets, pinned environments, cold/warm runs, median/P95, and meaningful regression thresholds.
- Balance **precision, detection power, cost, and explainability**; know when to bound scope or optimize queries.
- Document assumptions on sources, sinks, sanitizers, frameworks, dependencies, entry points, aliases, dynamic dispatch, concurrency, and environment.
- Integrate rules into build/CI with **COMPLETE/INCOMPLETE** status, reproducible reports, and review mechanisms for semantic or performance changes.

This lesson belongs to the **Rule Design and Testing** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module teaches static analysis of Java source code and bytecode through control flow, data flow, abstract interpretation, bug detection rules, and security risk rules; along with reading warnings, identifying false positives, and integrating tools into IDE, build, and CI.

> **Principle:** A good rule needs three things together: **regression evidence for correctness**, **comparable cost measurements**, and **documentation stating what the rule assumes**. Having rule code without fixtures, benchmarks, and documented limits makes it very hard for maintainers to tell whether a change improved analysis or merely ran faster by skipping important paths.

## 1. A Rule Does Not End at an If-Statement

A static analysis rule can look very short in pseudocode:

```text
if (untrustedValue reaches dynamicSqlSink)
    report(SQL_INJECTION)
```

Yet for the rule to be useful in a real Java project, it must answer:

1. **Which property is being checked?** Does untrusted data participate in SQL syntax, or enter only a bound parameter?
2. **What are sources?** HTTP requests, message queues, files, databases, command lines, or config data?
3. **What are sinks?** Specific JDBC calls, internal wrappers, or other APIs?
4. **Through what paths does it flow?** Assignments, string concatenation, parameter passing, returns, fields, builders, method summaries, callbacks, or dynamic dispatch?
5. **What conditions make a path safe?** Parameter binding, context-appropriate encoding, validation, guards, or trust boundaries?
6. **What scope is supported?** Java source, bytecode, specific frameworks, library versions, or entry point kinds?
7. **When should a warning fire?** Every potential path, only witness-backed paths, or a syntactic pattern?
8. **What is the maximum acceptable cost?** Time, memory, module count, and interprocedural depth?
9. **What evidence does the reader need?** Source, sink, call chain, path conditions, rule ID, and remediation?

Thus, a rule has at least these accompanying artifacts:

| Component | Goal | Verification Question |
|---|---|---|
| **Rule implementation** | Compute and emit findings | Does it detect the right property? |
| **Regression suite** | Preserve behavior across changes | Do real bugs still report and safe code stay silent? |
| **Rule specification** | Record goals and assumptions | Do others understand how far the rule covers? |
| **Benchmark** | Track cost and scalability | Does the rule slow build/CI abnormally? |

A change counts as an improvement only when **evidence is accurate**, **cost is appropriate**, and **limits are explained**.

## 2. Write the Rule Contract Before Writing the Query/Checker

A rule specification should describe the **property**, not just a bug name.

Example contract for an SQL injection rule:

```text
Rule ID: JAVA.SQL.DYNAMIC_QUERY
Title: Untrusted input reaches dynamic SQL syntax

Property:
  Data controlled by an untrusted source can influence SQL syntax
  passed to a JDBC execution sink.

Sources:
  Configured request parameters and message payloads.

Sinks:
  SQL text passed to Statement.executeQuery(String),
  Statement.executeUpdate(String), or configured wrappers.

Safe handling:
  Values bound to placeholders in PreparedStatement are not
  considered SQL syntax for this rule.

Scope:
  Java code captured by the configured extractor and libraries
  represented by the current source/sink model.

Finding:
  Report rule ID, source, sink and an explainable flow path.

Non-goals:
  Does not prove exploitability in production.
  Does not assess authorization or tenant isolation.
```

This is a **sample contract defined by this lesson**, not a specification of a concrete product. When using real rules, sources, sinks, and APIs must be verified against the actual framework/JDBC setup.

### Distinguishing “Must” and “May”

- **May-flow rule:** warns if a potential data path exists under the model.
- **Must-flow rule:** warns only if every path in scope satisfies a condition; such rules typically need stronger proof.
- **Pattern rule:** warns on a syntactic construct or API regardless of concrete runtime paths.

Do not write “exploitable” in messages when the rule only detects a syntax pattern. Nor describe a may-flow as a runtime-confirmed bug.

## 3. Lock Down Sources, Propagation, Sanitizers, and Sinks

In taint analysis, four components are typically defined:

| Component | Role | Java Example |
|---|---|---|
| **Source** | Origin of untrusted data | `request.getParameter("id")` |
| **Propagation** | Moves/transforms data while preserving influence | Assignment, string concatenation, parameter passing, return |
| **Sanitizer/barrier** | Blocks dangerous property in a specific context | Binding values via `PreparedStatement` |
| **Sink** | Place where data can cause dangerous impact | SQL text passed to `Statement.executeQuery` |

A transformation step is not automatically a sanitizer:

```java
String raw = request.getParameter("id");
String normalized = raw == null ? "" : raw.trim();
String sql = "SELECT name FROM users WHERE id = '" + normalized + "'";
statement.executeQuery(sql);
```

`trim()` only strips leading and trailing whitespace. It **does not separate data from SQL syntax**, so taint flow remains meaningful.

In contrast:

```java
String sql = "SELECT name FROM users WHERE id = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, raw);
statement.executeQuery();
```

the value `raw` is bound into a placeholder. For the rule under consideration, it does not participate in constructing SQL syntax via concatenation. This does not by itself prove the query checks authorization properly.

### Documenting Sanitizer Context

A sanitizer is valid only when:

- It matches the right **sink context** (SQL, HTML, shell, path, LDAP...).
- It sits at the right position in the processing chain.
- No subsequent operation invalidates the protection.
- The API is accurately modeled for the library version in use.

For instance, HTML escaping is not an SQL sanitizer; `trim()` is not a path traversal sanitizer. A function named `sanitize` does not by itself prove effectiveness.

## 4. Designing Fixture Suites: Positive, Negative, and Boundary

A regression suite should contain at least three groups:

1. **Positive fixtures:** code violating the contract, expecting the rule to emit a finding.
2. **Negative fixtures:** code safe within defined scope, expecting silence from the rule.
3. **Boundary fixtures:** edge cases near the line to test assumptions and avoid overfitting.

Example for an SQL rule:

```java
final class SqlRuleFixtures {
    void unsafe(String input, java.sql.Statement statement)
            throws java.sql.SQLException {
        String sql = "SELECT * FROM users WHERE id = '" + input + "'";
        statement.executeQuery(sql); // EXPECT-WARN
    }

    void safe(String input, java.sql.Connection connection)
            throws java.sql.SQLException {
        String sql = "SELECT * FROM users WHERE id = ?";
        try (var statement = connection.prepareStatement(sql)) {
            statement.setString(1, input);
            statement.executeQuery(); // EXPECT-NO-WARN
        }
    }
}
```

`EXPECT-WARN`/`EXPECT-NO-WARN` comments are **conventions of a hypothetical test harness**, not annotations every analyzer understands automatically.

### Important Boundary Fixtures

- Input passing through `trim()` or concatenation before the sink.
- Input passing through a wrapper method before reaching the sink.
- Input assigned to a field and read in another method.
- Same-named source belonging to a class outside trust boundaries.
- Constant SQL query independent of input.
- Data entering placeholder `?` rather than SQL text.
- One helper shared by both safe and unsafe callers.
- Source/sink residing in different modules.
- Method overrides or callbacks present.
- Dependency wrappers with/without summaries.

**A close positive/negative pair** usually uncovers logic bugs better than a suite of easy examples alone.

## 5. Interprocedural Example: One Source, Two Paths to Sink

```java
package demo;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;

interface RequestData {
    // Fixture contract: value comes from external request.
    String parameter(String key);
}

final class SqlRepository {
    private final Connection connection;

    SqlRepository(Connection connection) {
        this.connection = connection;
    }

    void unsafeLookup(String id) throws SQLException {
        String sql = "SELECT name FROM users WHERE id = '" + id + "'";
        try (Statement statement = connection.createStatement()) {
            statement.executeQuery(sql).close();
        }
    }

    void safeLookup(String id) throws SQLException {
        String sql = "SELECT name FROM users WHERE id = ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, id);
            statement.executeQuery().close();
        }
    }
}

final class UserService {
    private final SqlRepository repository;

    UserService(SqlRepository repository) {
        this.repository = repository;
    }

    void searchUnsafe(String value) throws SQLException {
        repository.unsafeLookup(value);
    }

    void searchSafe(String value) throws SQLException {
        repository.safeLookup(value);
    }
}

final class SqlController {
    void handle(RequestData request, UserService service)
            throws SQLException {
        String id = request.parameter("id");
        service.searchUnsafe(id);
    }

    void handleSafely(RequestData request, UserService service)
            throws SQLException {
        String id = request.parameter("id");
        service.searchSafe(id);
    }
}
```

This is a **conceptual fixture**: `RequestData.parameter` represents an untrusted source and is declared as an interface to avoid hard-coding a return value. A real taint harness must still mark the source via **model/test config**; analyzers do not automatically know every method named `parameter` is a source.

Positive path:

```text
RequestData.parameter("id")       [SOURCE]
          |
          v
SqlController.handle
          |
          v
UserService.searchUnsafe
          |
          v
SqlRepository.unsafeLookup
          |
          v
String concatenation
          |
          v
Statement.executeQuery(sql)       [SINK]
```

The negative path shares the same source yet uses `PreparedStatement` and parameter binding at the sink. The rule must understand **differences at the sink**, not warn merely because an untrusted `String` enters the repository.

## 6. Writing Oracles: Which Findings Must Exist and Which Must Not?

An **oracle** is the rule defining expected fixture outcomes.

A weak oracle:

```text
expected_findings = 1
```

A better oracle:

```text
rule_id: JAVA.SQL.DYNAMIC_QUERY
cases:
  - method: SqlRepository.unsafeLookup
    expected: PRESENT
    sink: Statement.executeQuery(String)
    source: RequestData.parameter

  - method: SqlRepository.safeLookup
    expected: ABSENT
    reason: PreparedStatement parameter binding
```

Do not check total finding count alone: one missed bug and one false alarm can cancel each other out in count.

### Matching Findings on Multiple Fields

Prefer matching:

- Rule ID or rule family.
- Repository-relative path.
- Method/symbol.
- Sink/receiver or relevant expression.
- Source and flow path when supported by the rule.
- Suppression/baseline state if applicable.

Line numbers can shift when adding comments or refactoring. When using markers/fingerprints, understand their stability and mapping across source changes.

### Test Statuses Must Be Distinguished

| Status | Interpretation |
|---|---|
| **PASS** | Analyzer completed and findings match oracle |
| **FAIL** | Findings missing, extra, or wrong location/rule |
| **INCOMPLETE** | Missing files, timeout, missing dependencies, or insufficient capture |
| **SKIPPED** | Not run due to policy/test selection |
| **UNKNOWN** | Could not determine result with certainty |

Never treat `INCOMPLETE`, `SKIPPED`, or `UNKNOWN` as PASS for expected-absent fixtures.

## 7. Three Testing Layers for a Rule

A rule should have multiple test layers because each checks a different class of bugs.

| Layer | Checks | Example |
|---|---|---|
| **Query/checker unit test** | Local predicates or transfer functions | Source matcher matches exact method |
| **Integration fixture test** | Rule runs on real Java code and finds flows | Request → service → repository → JDBC |
| **End-to-end test** | Capture, build, config, reporting, and gates work | CI runs right profile, complete artifacts |

### Unit Tests Do Not Prove Global Flow

A source-matcher unit test can prove:

```text
RequestData.parameter matches configured source.
```

Yet it does not prove taint propagates across:

```text
controller -> service -> repository -> SQL sink.
```

Integration fixtures need **multiple methods and multiple classes** to test genuine interprocedural paths.

### End-to-End Tests Must Verify the Scanner Ran

If a rule is disabled, a suite with only expected-absent fixtures still PASSES. Therefore include expected-present positive controls checking:

- Rule is enabled.
- Fixture is inside scan scope.
- Build/capture completed.
- Report generated and parsed cleanly.
- No suppression/baseline hides the test finding.

## 8. False Positive and False Negative Regressions

Both error directions must be tested together:

| Ground Truth | Analyzer | Classification | Regression Expectation |
|---|---|---|---|
| Real violation | Finding | True positive | **Keep finding** |
| Safe | Finding | False positive | **Eliminate finding** |
| Real violation | No finding | False negative | **Must emit finding** |
| Safe | No finding | True negative | **Keep no finding** |

SQL pair example:

- `unsafeLookup`: positive fixture, must emit `JAVA.SQL.DYNAMIC_QUERY`.
- `safeLookup`: negative fixture, must emit no finding for that rule.

Fixing an FP by turning off the rule fails the positive fixture. Fixing an FN by flagging all JDBC calls fails the negative fixture.

### Do Not Label FP Just Because a Test Did Not Crash

A source-to-sink path can violate the rule even without a runtime exploit payload. Conversely, an abstract path can be spurious due to lost correlations. Ground truth must rest on **rule definition, Java semantics, inputs, and models**, not just trial run crashes.

## 9. Mutation Testing: Proving the Test Suite Catches Broken Rules

**Mutation testing** intentionally introduces small changes to verify the regression suite detects degradation.

For an SQL taint rule, mutants can be:

| Mutation | Consequence to Test | Test Must Catch |
|---|---|---|
| Drop source matcher | No more request sources | Positive fixture FAILS |
| Drop sink matcher | No more JDBC sinks | Positive fixture FAILS |
| Block propagation across calls | Loses interprocedural paths | Positive multi-method fixture FAILS |
| Mark every `String` tainted | Overly broad warnings | Negative fixture FAILS |
| Treat `trim()` as sanitizer | Dangerous path dropped | Positive fixture after `trim()` FAILS |
| Drop bind-parameter understanding | Reports on safe `PreparedStatement` | Negative fixture FAILS |
| Disable rule | Zero findings anywhere | Positive control FAILS |

These are **logic mutants**, never instructions to insert bugs directly into production products.

### Mutation Score Has Limits

\[
Mutation\ Score =
\frac{\text{mutants caught by tests}}
{\text{valid mutants executed}}
\times 100\%.
\]

Count only valid executed mutants; uncompilable mutants or behavior-preserving ones must be classified separately. A high mutation score **does not prove a rule is sound/complete**, yet shows the test suite catches common failure modes.

## 10. Metamorphic Testing: Changing Code Yet Predicting Results

When it is hard to write an oracle for every program, **metamorphic testing** checks relationships across runs on meaningful variants.

Examples:

| Transformation | Expectation for SQL Taint Rule | Condition |
|---|---|---|
| Rename local variable | Finding preserved | No name-based reflection used |
| Add comments/formatting | Finding preserved | Sources/semantics unchanged |
| Extract string concat into helper | Finding still found via helper | Global flow enabled and helper analyzed |
| Replace `Statement` with `PreparedStatement` + bind | SQL syntax finding vanishes | Placeholder and binding accurate |
| Add `trim()` before SQL concat | Finding remains | `trim()` is not an SQL sanitizer |
| Replace request source with trusted constant | Taint path vanishes | Constant truly independent of input |

### Metamorphic Example via Helper

Before:

```java
String sql = "SELECT * FROM users WHERE id = '" + input + "'";
statement.executeQuery(sql);
```

After:

```java
String sql = buildQuery(input);
statement.executeQuery(sql);

static String buildQuery(String input) {
    return "SELECT * FROM users WHERE id = '" + input + "'";
}
```

A rule checking only concatenation inside one method misses the second variant. If the contract requires interprocedural detection, **the finding must survive** the refactor.

### Avoid Wrong Metamorphic Relations

Not every refactor preserves semantics:

- Reordering calls with side effects.
- Swapping `StringBuilder`/builder APIs not equivalent in all cases.
- Adding validation that does not constrain the right context.
- Altering dynamic dispatch or visibility.
- Moving sources to fields with concurrency.

Every transformation must be independently proven or verified to **preserve the measured property**.

## 11. Benchmark Design: Which Costs to Measure?

Rule cost is not merely “how many seconds did the command take?”.

| Metric | Meaning | Why Needed |
|---|---|---|
| **Wall-clock time** | End-to-end elapsed time | Directly impacts developer/CI latency |
| **CPU time/utilization** | CPU consumption | Separates compute-bound from I/O/waits |
| **Peak memory/RSS** | Peak memory footprint | OOM risk or runner impact |
| **Database/IR size** | Intermediate data volume | Capture/extraction cost |
| **Number of procedures/files** | Volume analyzed | Cross-checks coverage across runs |
| **State/path/edge counts** | Analysis space scale if exposed by tool | Spots state explosion |
| **Finding count** | Raw result count | Tracks drift; not a direct cost proxy |
| **Cache hit/miss** | Reuse rate | Separates cold vs. warm runs |
| **Timeout/incomplete rate** | Unfinished analysis fraction | Prevents hiding cost via partial results |

A rule can run faster by **skipping a module**, so benchmarks must record **processed volume and completion status**.

## 12. Separating Build/Capture, Analysis, and Reporting Costs

A typical run spans stages:

```text
Checkout + dependency resolution
              |
              v
         Java build
              |
              v
      Extract/capture database
              |
              v
        Rule/query analysis
              |
              v
     Report formatting/export
              |
              v
         CI gate evaluation
```

Measuring only total elapsed time obscures where bottlenecks sit.

### Measuring by Stage

| Stage | Dominant Variables | Comparison Strategy |
|---|---|---|
| Dependency/build | Network, caches, compilers, annotation processors | Pin dependencies and separate clean/incremental |
| Capture/extraction | File count, AST/bytecode, generated code | Same commit, JDK, and build mode |
| Rule/query | Query complexity, call graph, global flow | Same database, change only rule revision |
| Report/export | Finding counts, trace lengths, formats | Same result set |
| Gate | Baselines, suppressions, exception registries | Usually small, measure if policies are complex |

**Never attribute whole build time to a single rule** without separating capture/build time from query/checker time.

## 13. Creating Representative Benchmark Datasets

Good benchmarks cover multiple scales and program shapes.

| Dataset | Purpose |
|---|---|
| **Micro fixtures** | Quickly measure a single source/sink or small pattern |
| **Interprocedural fixture** | Measure paths spanning multiple methods/modules |
| **Framework-heavy sample** | Test models for Spring/JDBC/ORM or target frameworks |
| **Large module** | Measure scaling with file/class/procedure count |
| **Legacy code** | Test robustness on older patterns |
| **Generated code sample** | Measure include/exclude impacts and volume |
| **Negative-heavy sample** | Measure cost when many candidates yield few real findings |
| **Positive-heavy sample** | Test report/path generation with high finding counts |

### Datasets Must Be Pinned

Record:

- Commit SHA and dirty state.
- JDK/compiler flags.
- Dependency locks and resolved classpaths.
- Generated sources/artifacts.
- Tool/engine/rule revisions.
- Scope, exclusions, entry points.
- Counts of files/procedures/classes actually processed.

Do not compare a warm-cache benchmark on machine A against a clean build on runner B and conclude a rule got faster.

## 14. Cold Runs, Warm Runs, and Caches

**Cold runs** measure when caches must be built or no reusable state exists. **Warm runs** measure when caches are populated.

Both serve distinct purposes:

| Run Type | Evaluates | Risks |
|---|---|---|
| Cold/clean | Full startup cost, ephemeral CI | Variance from dependencies/network |
| Warm/incremental | Frequent re-run experience | Stale cache or faulty invalidation |

### Reference Measurement Procedure

1. Use the same runner/image, CPU/memory quota, and dataset.
2. Run a warm-up pass if needed to remove runtime startup bias.
3. Measure **multiple iterations**, never relying on a single run.
4. Record median and P95 when sample count suffices; save min/max to spot outliers.
5. Run cold and warm separately; never mix them into one distribution.
6. Confirm procedure/file/finding counts and completion status did not shift unexpectedly.
7. Store raw measurements and revisions producing the benchmark.

On shared runners, noise can be high. When differences are small, **repeat under controlled conditions** before declaring a regression.

## 15. Estimating Complexity and Drivers of Cost Growth

Assigning one simple Big-O to an entire analyzer is rarely possible. Still, cost drivers are identifiable:

- **CFG node/edge counts** grow with program size.
- **Call edge counts** grow when call graphs widen.
- **Context sensitivity** multiplies states per method.
- **Path sensitivity** tracks separate branches and can grow combinatorially.
- **Alias/heap precision** multiplies object relations tracked.
- **Global data flow** spans many procedures and libraries.
- **Path explanation** can add substantial cost reconstructing traces after finding matches.
- **Solver queries** can spike under complex constraints.

### Path Explosion Example

A method with multiple independent branches:

```java
static int choose(
        boolean a, boolean b, boolean c, boolean d) {
    int value = 0;
    if (a) value += 1;
    if (b) value += 2;
    if (c) value += 4;
    if (d) value += 8;
    return value;
}
```

With four booleans, up to `2^4=16` input combinations exist. With many nested branches and loops, path counts explode rapidly. Analyzers typically use abstraction, joins, widening, context limits, or solver budgets to bound cost.

**Cutting cost by pruning paths** can affect detection power. Hence every depth/state/timeout limit must be documented in results and rule docs.

## 16. Benchmarking a Single Rule’s Cost, Not Just the Whole Product

To measure one rule’s incremental cost, hold everything else fixed:

```text
Run A: baseline rule set without R
Run B: same tool/database/config plus rule R

Compare:
  wall time
  CPU time
  peak memory
  query/checker time (if available)
  files/procedures processed
  raw findings and path count
  completion status
```

This comparison gives an **estimated marginal cost of R**, with caveats:

- The engine may share caches or indices across rules.
- Query order can affect caches and memory.
- The rule may trigger additional trace/reporting work.
- Other rules may interact or share models.

If the tool supports **per-query/per-checker timing**, prefer that measurement. Otherwise, use repeated A/B runs and explicitly label it a **marginal estimate**, not exact standalone time.

### Multi-Rule Benchmarking

For rules `R1`, `R2`, `R3`, measure:

| Run | Rule Set | Goal |
|---|---|---|
| A | R1 | Estimated individual cost of R1 |
| B | R2 | Estimated individual cost of R2 |
| C | R1 + R2 | Cache/interaction effects between both rules |
| D | R1 + R2 + R3 | Near-production profile cost |

Do not mechanically add `time(R1)+time(R2)` to predict `time(R1+R2)`: engines share work or interact.

## 17. Performance Regression Thresholds

A benchmark should use thresholds sensitive enough to catch issues without failing constantly on noise.

Internal policy example:

```text
Benchmark profile: java-security-core
Runner: pinned CI image, 4 CPU, 8 GB memory
Dataset: commit D1, dependency lock L1

Compare median of 5 cold runs:
  wall time regression > 15% -> investigate
  peak RSS increase > 20% -> investigate
  completion changed to INCOMPLETE -> fail
  positive fixture lost -> fail
  negative fixture gained unexpected finding -> fail/review
```

**The 15% and 20% thresholds are examples only**, not universal standards. Organizations must set them based on baselines, runner variance, and CI budgets.

### How to Choose Thresholds

- Measure natural runner variance.
- Use median/P95 instead of single runs.
- Separate **performance warnings** from **correctness blockers**.
- Hard-fail on new timeouts/incomplete runs or lost positive fixtures.
- Investigate steady upward memory trends across revisions.
- Record reasons whenever benchmark thresholds change.

Never allow a rule that is “50% faster” to merge if it achieved that speedup by **skipping large modules** or losing source/sink models.

## 18. Balancing Precision, Recall, Cost, and Explainability

A rule has four key axes:

| Axis | What Increases | Cost / Risk |
|---|---|---|
| **Precision** | Fewer spurious warnings | May require complex models/contexts |
| **Recall** | Catches more real violations | May raise FPs or cost |
| **Performance** | Fast feedback, CI-friendly | Bounding scope/depth can miss bugs |
| **Explainability** | Developers understand and fix faster | Reconstructing paths/traces takes resources |

There is no single optimal point for all rules. A release-blocking rule for security-critical flows can justify higher cost than a simple style rule. An IDE rule needing instant feedback may use **local analysis** while clearly stating it does not cover whole programs.

### Avoid Optimizing the Wrong Target

- Lowering precision by flagging every string causes developers to ignore warnings.
- Lowering recall by dropping wrappers or setting call depth too shallow misses bugs.
- Lowering explainability by printing only sink locations leaves users without sources/paths.
- Inflating cost by analyzing the whole repository on every IDE keystroke hurts usability.

Record every trade-off in **rule profiles and assumptions**.

## 19. Documenting Assumptions: What Is Taken as True?

A rule is only meaningful within a **specific program and environment model**. Documentation must state assumptions so readers know when to trust results and when extra verification is needed.

Assumption categories:

1. **Trust boundary:** which data is treated as untrusted/trusted?
2. **API model:** which sources, sinks, sanitizers, resource factories/closers are recognized?
3. **Library model:** which library versions, JDKs, and method summaries apply?
4. **Call graph:** are entry points, dynamic dispatch, reflection, and dependency injection covered?
5. **Heap/alias:** at what precision are fields, collections, arrays, and object identities modeled?
6. **Control flow:** how far are exceptions, `finally`, callbacks, lambdas, async, and threads supported?
7. **Language/bytecode:** Java versions, compilers, generated code, unsupported syntax?
8. **Environment:** are feature flags, configs, database schemas, and deployment variables known?
9. **Scope:** modules, source roots, test code, generated code, exclusions?
10. **Budget:** timeouts, memory, context/path depth, solver limits?

### Assumption Docs Are Not Generic Disclaimers

A line like “the tool may miss some bugs” does not help developers. Specify **exactly which kinds**:

```text
Assumption:
  Only configured HTTP request APIs are treated as sources.

Consequence:
  Data from a custom message consumer is not tainted unless
  that consumer is modeled.

Validation:
  A positive fixture covers the custom consumer model.

Limit:
  Reflection-based source registration is not included.
```

This is an actionable description: users know exactly when to add models and fixtures.

## 20. Rule Card: Example of Complete Documentation

A rule card for SQL flow might look like:

```markdown
# JAVA.SQL.DYNAMIC_QUERY

**Purpose**
Detect untrusted data that can influence SQL syntax at configured JDBC sinks.

**Sources**
- Configured servlet request parameters.
- Configured message payload accessors.

**Propagation**
- Local assignments and string concatenation.
- Method arguments and return values.
- Configured builder/wrapper methods.

**Sinks**
- Statement.executeQuery(String).
- Statement.executeUpdate(String).
- Explicitly modeled repository wrappers.

**Safe handling**
- Parameter values bound to PreparedStatement placeholders.
- Only for the modeled parameter position and supported driver/API.

**Expected positives**
- Raw request input concatenated into SQL syntax.
- Input passed through a helper before concatenation.

**Expected negatives**
- Constant SQL.
- Input bound to a placeholder without later string concatenation.

**Assumptions**
- Configured source APIs represent untrusted input.
- JDBC methods and wrappers match the resolved dependency.
- Reflection-generated query paths may be outside the model.

**Known limitations**
- Does not assess authorization or tenant isolation.
- Does not prove exploitability in a deployed environment.
- Custom ORM/native query APIs require additional models.

**Performance**
- Benchmark dataset and revision: recorded separately.
- Expected runtime/RSS budget: defined by CI profile.

**Ownership**
- Rule owner, review date, query revision and test suite revision.
```

This is a **documentation template**, not a coverage commitment of any built-in rule. Actual APIs/sources/sinks must be confirmed against the specific product and framework.

## 21. Java Example: Assumptions on Wrappers and Trust Boundaries

An internal wrapper:

```java
final class InputGateway {
    String readExternalId(java.util.Map<String, String> values) {
        return values.get("externalId");
    }
}

final class QueryBuilder {
    static String build(String id) {
        return "SELECT * FROM users WHERE id = '" + id + "'";
    }
}

final class GatewayService {
    void search(
            java.util.Map<String, String> values,
            java.sql.Statement statement)
            throws java.sql.SQLException {
        String id = new InputGateway().readExternalId(values);
        String sql = QueryBuilder.build(id);
        statement.executeQuery(sql);
    }
}
```

A rule can miss this if:

- `InputGateway.readExternalId` is not declared as a source.
- `QueryBuilder.build` is not tracked interprocedurally.
- `Statement.executeQuery` is not in the sink model.
- The module holding the wrapper is excluded.

Rule docs should state **which wrappers are modeled** and tests must keep this positive path. Do not infer “every method returning `String` from a `Map` is an HTTP source”; a map may hold trusted internal data.

## 22. Testing Assumptions with Positive/Negative Fixtures

For the wrapper in Section 21, build a pair:

```java
final class WrapperFixtures {
    void positive(
            java.util.Map<String, String> values,
            java.sql.Statement statement)
            throws java.sql.SQLException {
        String id = new InputGateway().readExternalId(values);
        statement.executeQuery(QueryBuilder.build(id));
        // EXPECT-WARN if values is configured as an untrusted source.
    }

    void negative(
            java.sql.Statement statement)
            throws java.sql.SQLException {
        String id = "fixed";
        statement.executeQuery(QueryBuilder.build(id));
        // EXPECT-NO-WARN: constant does not depend on an untrusted source.
    }
}
```

**Be careful:** `Map` alone here does not prove data came from HTTP. The positive fixture only has ground truth when the harness/caller/model specifies `values` contains untrusted data. Otherwise, expected-present is a flawed assumption.

### Assumption Test Matrix

| Assumption | Positive Control | Negative Control |
|---|---|---|
| Request accessor is source | Request input to sink | Constant to sink |
| Return wrapper preserves taint | Input through `readExternalId` | Fixed value |
| Builder concatenates into SQL | `QueryBuilder.build(input)` | SQL constant |
| JDBC method is sink | `Statement.executeQuery(sql)` | No SQL execution |
| PreparedStatement binding is safe | Raw concat into Statement | Bind value to placeholder |

Whenever adding a model, add **at least one fixture proving the model works** and one preventing the model from becoming overly broad.

## 23. Measuring Cost When Adding a Source/Sink Model

A new model can let a rule catch more bugs yet also multiply analyzed paths.

Example adding a custom message consumer source:

```text
Before:
  sources = servlet request only
  flow paths = 120
  analysis time = 34 s

After:
  sources = servlet request + message consumer
  flow paths = 940
  analysis time = 61 s
```

These numbers are **illustrative only**. Path growth from 120 to 940 might mean:

- Discovering many genuine new flows.
- Overly broad source model tainting trusted data.
- Extra intermediate paths needing solver/path reconstruction.
- Expanding module or dependency coverage at the same time.

Never conclude a source model is “too broad” solely from increased cost; inspect positive/negative fixtures and triage sample findings.

### How to Evaluate

1. Run before/after on the **exact same database/source snapshot** if possible.
2. Change only the model under review, keeping query engine and scope fixed.
3. Record source nodes, path candidates, and final findings if exposed by the tool.
4. Measure wall time, CPU, RSS, timeouts, and completion.
5. Triage a sample of new findings to separate coverage from noise.
6. Save revisions and benchmarks for future comparison.

## 24. Optimizing Rules Without Losing Meaning

Some optimization directions:

- Narrow sources/sinks by **qualified type and signature** instead of generic method names.
- Use local flow first to prune irrelevant candidates.
- Avoid redundant joins over the same relations in QL/checkers.
- Leverage indices/caches and method summaries when semantics remain intact.
- Avoid creating excessive unnecessary contexts.
- Reconstruct full path explanations only for selected findings if supported by tool modes.
- Exclude generated/test code per documented scope, never silently excluding production source.
- Split benchmarks by module to identify hotspots.

### Every Optimization Must Guard Against Lost Detection

| Optimization | Mandatory Regression |
|---|---|
| Narrow source matcher | Valid sources still match; out-of-scope sources do not |
| Shorten call depth | Positive fixtures at supported depth still report |
| Add caching | Changing callee/dependency triggers proper invalidation |
| Exclude generated code | Relevant handwritten sources remain scanned |
| Simplify path query | Exact source and sink still connect |
| Reduce context sensitivity | Key alias/dispatch fixtures still classify accurately |

**Optimizations must never mask timeouts by skipping hard parts while still reporting COMPLETE.**

## 25. Recording Costs in Benchmark Reports

An internal benchmark report can use a template:

```text
Rule: JAVA.SQL.DYNAMIC_QUERY
Rule revision: EXAMPLE_RULE_COMMIT
Analyzer: EXAMPLE_ENGINE_VERSION
Query/model pack: EXAMPLE_PACK_REVISION
Dataset: EXAMPLE_DATASET_COMMIT
JDK: EXAMPLE_JDK_BUILD
Runner: EXAMPLE_IMAGE, 4 CPU, 8 GB RAM

Run mode: cold
Iterations: 5
Median wall time: 42.1 s
P95 wall time: 45.8 s
Peak RSS: 1.4 GB
Files analyzed: 820
Procedures analyzed: 12,400
Raw findings: 16
Incomplete: no

Correctness:
  positive fixtures: 8/8 detected
  negative fixtures: 10/10 clean
```

All figures are **synthetic examples**. In real benchmarks, record measurement methods, iteration counts, cache state, resource quotas, and traceable artifacts/reports.

### Why Record P95?

Median reflects a typical run; P95 shows slow tail latency under measurement conditions. With too few samples, P95 is unstable; record **iteration count** and avoid presenting false statistical precision.

## 26. Integrating Regressions and Benchmarks into CI

An illustrative pipeline:

```text
              Pull request
                   |
                   v
          Validate rule spec
                   |
                   v
        Run positive/negative fixtures
                   |
                   v
          Verify scan COMPLETE
                   |
                   v
          Run cost benchmark
                   |
         +---------+----------+
         |                    |
         v                    v
    Correctness PASS      Cost within budget?
         |                    |
         +---------+----------+
                   |
                   v
       Publish report + assumptions
                   |
                   v
       Review / merge / rollback
```

Not every PR needs a full heavy benchmark. You can tier:

- **Every PR:** fast correctness fixtures and micro-benchmarks.
- **Nightly:** large datasets, cold/warm runs, deep profiling.
- **Release:** full benchmarks, verifying policies/assumptions and report versions.

### Illustrative Command Example

```bash
# Task names are project-configured examples only.
./gradlew --no-daemon ruleFixtures ruleBenchmark
```

There are no built-in standard Gradle tasks named `ruleFixtures` or `ruleBenchmark`. Integrate using the exact runner/query pack/CLI of the product in use. The command merely illustrates separating correctness suites from benchmark tasks.

### Gate Conditions

- Expected-present fixtures must not lose findings.
- Expected-absent fixtures must not gain unexpected findings.
- Scans must not degrade to INCOMPLETE while still PASSING.
- Cost must stay within agreed budgets or carry a reviewed exception.
- Assumption/schema changes must update docs and pass review.
- Reports store rule revisions, datasets, environments, and raw measurements.

## 27. Documenting Limitations and Support Status

No rule supports every Java pattern. Documentation should categorize:

| Status | Meaning | How to Communicate |
|---|---|---|
| **SUPPORTED** | Has tests and models for the scenario | State supported versions/frameworks |
| **PARTIALLY_SUPPORTED** | Has specific limits | State uncovered patterns |
| **UNMODELED** | Lacks source/sink/summary/model | Do not interpret absence as safety |
| **INCOMPLETE** | Scan did not finish | Re-run/investigate |
| **OUT_OF_SCOPE** | Intentionally unchecked per policy | State reason and scope clearly |

Example:

```text
Framework support:
  Servlet request parameters: SUPPORTED
  Custom message consumer: PARTIALLY_SUPPORTED
  Reflection-loaded plugin sources: UNMODELED

Language/runtime:
  Java 17 source/bytecode: tested
  Generated bytecode from custom compiler: not validated

Concurrency:
  Basic synchronized blocks: modeled by selected checker
  Complex asynchronous callback graph: partial
```

This is an **illustrative documentation sample**, not a real support claim for CodeQL, Infer, or any tool. Verify against specific versions/packs/checkers.

### Do Not Turn Limitations into Negative Claims

If reflection-loaded plugins are unmodeled, write “this source path is unsupported” rather than “no taint path exists.” If a checker times out, write INCOMPLETE rather than “the rule found no bugs.”

## 28. Versioning and Reviewing Rule Changes

A rule change should track at least:

- Rule ID and revision.
- Property/source/sink descriptions.
- Query/checker implementation.
- Positive/negative/boundary fixture revisions.
- Benchmark datasets and results.
- Assumptions/known limitations.
- Tool/engine/query pack compatibility.
- Owner and review date.

### Changes Requiring Meaningful Revision Bumps

| Change | Why Version/Change Note Is Needed |
|---|---|
| Adding a source or sink | Finding set can expand |
| Changing a sanitizer model | FP/FN can change |
| Changing call depth/context | Coverage and cost change |
| Changing severity/message | Gate behavior and developer interpretation change |
| Changing scope/exclusions | Some code stops being checked |
| Optimizing query/summary | Can change both results and performance |
| Changing Java/JDK support | Semantics and capture change |

Not every comment tweak needs a major version bump, yet **any semantic change must leave a trace** so historical reports remain explainable.

## 29. Self-Check Exercises

For each scenario, specify the **regression fixture**, **metrics to collect**, and **assumptions to document**. If facts are insufficient, state what needs verification.

### Exercise A — Only Positive Fixtures

An SQL rule has 10 string-concatenation injection fixtures, all reported. Is this enough to conclude the rule is good?

### Exercise B — Disabled Rule Still PASSES

A regression suite contains only expected-absent safe cases. A PR disables the entire rule and the suite passes green. What test is missing?

### Exercise C — `trim()` Treated as Sanitizer

After adding `input.trim()`, the SQL taint finding disappears. Is this a valid improvement? Specify which fixture to keep.

### Exercise D — Path Through Helpers

Input passes through `Controller -> Service -> QueryBuilder -> Statement.executeQuery`. Source matcher unit tests PASS, yet the integration fixture does not report. What must be inspected?

### Exercise E — PreparedStatement

A rule warns on both `Statement.executeQuery(sql)` with concatenation and `PreparedStatement.setString(1, input)` with a placeholder. Which negative fixture proves the false positive?

### Exercise F — Cost Increases After Adding a Source

Adding a new source increases runtime by 70%. Can the source be immediately removed? Which metrics are needed to decide?

### Exercise G — Single Benchmark Run

A rule takes 25 seconds on the first run and 8 seconds on the next run. Can rule cost be reported as 8 seconds? What must be separated?

### Exercise H — Measuring Only Total Build Time

A PR adds 40 seconds to CI. How do you determine whether it came from the compiler, extraction, query, or reporting?

### Exercise I — Optimizing Call Depth

Reducing max call depth makes the rule faster yet drops a finding spanning 8 methods. Is this a valid performance improvement?

### Exercise J — Mutation Testing

Removing the sink matcher still leaves all regression tests PASSING. What does that say about the test suite?

### Exercise K — Metamorphic Testing

Extracting string concatenation into a helper preserves semantics. What behavior should a global-flow rule preserve?

### Exercise L — Source Assumption

Docs state every `Map.get()` is an untrusted source. Why can this assumption generate many FPs?

### Exercise M — Reflection

A source is only registered via reflection not yet in the model. The report shows no flow. Which status should be described?

### Exercise N — Benchmark Dataset

Two runs use the same source commit yet different dependencies/JDKs. Can they directly prove a rule performance regression?

### Exercise O — P95 with Few Samples

Only two runs exist yet P95 is reported to two decimal places. Should this be treated as a stable statistical threshold?

### Exercise P — Finding Count Jumps

Adding a source model raises findings from 12 to 50. What must be checked before calling that an FP increase?

### Exercise Q — Rule Card

List at least six items needed in rule documentation so users understand scope and limits.

### Exercise R — CI Timeout

The benchmark task times out, yet the job wrapper still exits with code 0. Should the regression suite PASS?

### Exercise S — Precision/Recall

A rule reduces FPs by reporting only when every path violates. What happens to bugs appearing on only one branch?

### Exercise T — Versioning

A PR modifies a source model while keeping the rule revision unchanged and skipping fixture updates. What is the risk when reading historical reports?

### Answers and Explanations

| Exercise | Answer |
|---|---|
| **A** | **Insufficient.** Lacks negative/boundary fixtures; the rule might flag every string and generate FPs. |
| **B** | Add expected-present positive controls; verify rule enabled, scope, and scan COMPLETE. |
| **C** | **No.** `trim()` does not secure SQL syntax. Keep fixture input → `trim()` → concatenation → sink, expecting a finding. |
| **D** | Inspect interprocedural propagation, actual/formal arguments, returns, builder summaries, call graph, source/sink models, and module scope. |
| **E** | Query fixture with placeholder `?`, bind input via `setString`, call `executeQuery()` without SQL text; expect absent for the SQL syntax rule. |
| **F** | Do not decide by percentage alone. Measure source/path counts, raw findings, sample FPs, wall/CPU/RSS, new coverage, and budget; weigh benefit against cost. |
| **G** | **No.** That may be cold vs. warm/cache. Measure cold and warm separately over multiple runs, recording median/P95 and cache state. |
| **H** | Separate timings for build, extraction/capture, query/checker, reporting, and gates; use per-stage/per-query timing if available. |
| **I** | **Not automatically.** Losing findings is a correctness regression; document the limit or optimize differently without reporting identical COMPLETE coverage if coverage shrank. |
| **J** | The suite does not protect sink detection; add positive fixtures and ensure a mutation dropping the sink matcher FAILS. |
| **K** | The finding must still appear across the helper if the contract promises global/interprocedural flow. |
| **L** | `Map` can hold trusted internal data; tainting all values spreads labels too widely and raises FPs. Model sources only at concrete trust boundaries. |
| **M** | **UNMODELED/PARTIALLY_SUPPORTED**, never interpret absence as proof of safety; add models/fixtures if in scope. |
| **N** | **Should not compare directly.** Pin JDK/dependencies or run a separate matrix to isolate environment changes from rule changes. |
| **O** | **No.** Two samples are too few and P95 is unstable; run more iterations and document methodology. |
| **P** | Check whether the source model is too wide, scope expanded, raw flow paths, and positive/negative fixtures; triage a sample of new findings. |
| **Q** | Property/intent, rule ID, sources, sinks, propagation/sanitizers, scope, positive/negative examples, assumptions, limitations, cost, owner/version. |
| **R** | **No.** Timeout is INCOMPLETE/FAIL; wrappers must propagate exit status and verify completion. |
| **S** | Rules firing only when all paths violate can miss bugs occurring on a single branch; recall can drop. |
| **T** | Historical reports cannot identify which model semantics were used; hard to explain why findings appeared/disappeared. Track revisions/digests and change notes. |

## 30. Checklist Before Merging a Rule Change

### Correctness

1. Does the rule have a clear property and scope?
2. Are sources/sinks/sanitizers accurate for the API and context?
3. Are there positive, negative, and boundary fixtures?
4. Are interprocedural, alias, or dynamic dispatch fixtures included when needed?
5. Do oracles compare rule/method/path rather than total counts alone?
6. Do mutation tests catch disabling the rule or dropping sources/sinks?
7. Are incomplete scans distinguished from PASS?

### Performance

8. Are benchmark datasets and environments pinned?
9. Were wall time, CPU, RSS, and separate stages measured?
10. Were cold/warm runs separated?
11. Are there multiple iterations and appropriate statistics?
12. Are processed file/procedure/path counts comparable across runs?
13. Are regression thresholds grounded in noise and CI budgets?
14. Did optimizations accidentally drop findings or shrink scope?

### Assumptions and Operations

15. Are trust boundaries, sources/sinks, and library models explicitly documented?
16. Are limitations on reflection, frameworks, generated code, concurrency, and Java versions noted?
17. Are method summaries/dependencies and entry points pinned?
18. Are rule revisions, query/checker revisions, and benchmark revisions linked?
19. Do reports accurately convey “may,” “confirmed,” and “incomplete”?
20. Are documentation owner and review date specified?

**Key takeaway:** Designing a rule is not just writing a detection condition. Maintain **positive fixtures to prove the rule still catches real bugs, negative fixtures to protect safe code, benchmarks to catch cost growth, and rule cards to state assumptions/limitations clearly**. Whenever changing sources/sinks, summaries, call depth, or algorithms, evaluate **accuracy, performance, and coverage** together. A trustworthy rule is one that others can **re-test, re-measure, and understand exactly what it promises**.
