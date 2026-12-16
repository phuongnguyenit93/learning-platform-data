# Reading the Same Code Snippet with Two Tools That Have Different Inputs or Goals

> **Context:** This lesson belongs to the **Comprehensive Practice** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module helps understand static analysis of Java source code and bytecode, from control flow, data flow, and abstract interpretation to bug detection rules and security risks, while developing skills in reading warnings, identifying false positives, and integrating analyzers into builds, IDEs, and CI. This lesson guides hands-on practice when passing **the same Java code snippet** through two tools where each tool may take different inputs or answer a different quality question.

**Core Principle:** Two tools reading the same code does not mean they are analyzing the same representation or searching for the same kind of bug. One tool may read source/AST to find patterns and local issues; another may read bytecode together with a dependency graph to trace interprocedural data flow. One tool may focus on bug patterns, while the other focuses on security taint. Determine **input, goal, scope, evidence, and unit of comparison** before interpreting results.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why two static analyzers produce different results on the same source file.
2. Distinguish source/AST analysis from bytecode analysis and understand what information each input retains or loses.
3. Distinguish tools with different goals such as bug-pattern analysis, nullness analysis, and security taint analysis.
4. Prepare sources, build artifacts, classpath, and provenance so two runs can be compared.
5. Read a Java snippet from two perspectives: syntactic/source-level and behavioral at the bytecode/dataflow level.
6. Match findings by rule ID, property, method, operation, trace, and source mapping rather than relying solely on counts.
7. Classify findings as true positive, false positive, false negative, duplicate, unknown, or out of scope.
8. Determine when direct comparison is valid and when tools must be evaluated separately per goal.
9. Design practice cases with positive, negative, and boundary cases for both tools.
10. Write result reports with clear limitations and propose how to integrate both tools into IDEs, builds, and CI.

## 2. Why Can the Same Code Produce Different Results?

An analysis run can be modeled as:

\[
R = Analyze(I, G, T, C, S)
\]

Where:

- `I` — Input: source, AST, bytecode, JAR, generated code, or artifact;
- `G` — Goal: property/risk the tool aims to check;
- `T` — Tool: engine, parser, compiler front-end, and rule implementation;
- `C` — Context: classpath, API models, sources/sinks, method summaries, and configuration;
- `S` — Scope: file, method, module, call graph, dependencies, or whole program.

Changing just one component can change the output without either tool being broken.

For example:
- Tool A reads source and detects SQL strings built with the `+` operator.
- Tool B reads bytecode and traces data from an HTTP parameter through a helper to a JDBC execution sink.
- Tool C reads source yet only checks null dereferences within the current method.
- Tool D reads bytecode yet its ruleset only detects API misuse and has no SQL taint rule.

If A emits a warning and B emits a trace, you cannot conclude B "found an extra bug" without checking whether both warnings target the same property and the same root cause.

### 2.1. Two Axes That Must Be Separated

| Axis | Possibilities | Question to answer |
| --- | --- | --- |
| **Input** | Source/AST, bytecode/classfile, JAR, source + bytecode | What data does the tool actually read? |
| **Goal** | Style, bug pattern, nullness, taint/security, resource, API contract | What is the tool trying to prove? |

One tool may read source yet perform interprocedural taint analysis. Another may read bytecode yet look only for local bug patterns. Do not infer the goal solely from the input type.

### 2.2. Example Matrix

| Hypothetical tool | Input | Goal | Typical evidence |
| --- | --- | --- | --- |
| Tool A | Java source/AST | Pattern/API misuse | AST node, method call, source location |
| Tool B | Bytecode + classpath | Dataflow/security taint | Source → propagation → sink |
| Tool C | Java source + type model | Nullness | Abstract value, guard, dereference |
| Tool D | Bytecode/JAR | Bytecode bug patterns | Opcode, control flow, call target |

Names Tool A/B/C/D are purely placeholders used in this lesson and do not represent specific products.

## 3. Define the Question Before Running Tools

Do not start with "which tool reports more?". Start with verifiable questions.

For example:

- Does the source contain dangerous string concatenation when constructing SQL?
- Can request data influence the syntax of an executed SQL statement?
- Is there a path dereferencing a possibly null reference?
- Is a resource created in a method closed on all exit paths?
- Does bytecode invoke APIs in an invalid sequence?
- Can a finding from a classfile be traced back to the exact method/source line?

Each question corresponds to a different property and different evidence.

### 3.1. Explicitly Record Each Tool's Goal

Before running, create a table:

| Attribute | Tool A | Tool B |
| --- | --- | --- |
| Input | Source/AST | Bytecode/JAR |
| Goal | Detect SQL concatenation pattern | Taint flow to JDBC sink |
| Scope | Single module | Multiple modules/callers |
| Rule/model | SQL concatenation rule | HTTP source + JDBC sink |
| Expected evidence | Concatenation expression location | Source-to-sink trace |
| Known limitation | Does not prove exploitability | Needs classpath and framework models |

Fill with actual configuration. If an attribute is unverified, record `unknown` instead of assuming.

## 4. The Java Snippet Used Throughout the Practice

We use a small example containing two distinct kinds of issues: request data concatenated into SQL and a nullable value unboxed.

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import org.springframework.web.bind.annotation.RequestParam;

final class AccountSearch {
    static int search(
            Connection connection,
            @RequestParam("name") String name,
            Integer maxRows) throws SQLException {

        int limit = maxRows;

        String sql =
                "SELECT id FROM accounts WHERE name = '" + name + "'";

        try (Statement statement = connection.createStatement()) {
            statement.setMaxRows(limit);
            statement.executeQuery(sql);
        }

        return limit;
    }
}
```

The code illustrates two properties:

1. **SQL injection:** if `name` comes from a request, it is concatenated directly into SQL text and sent to an execution sink.
2. **Null unboxing:** if `maxRows` is null, assigning it to `int` can throw `NullPointerException`.

These two properties are independent. A tool with only SQL taint rules may catch the first issue and remain silent on the second. A nullness tool may catch the risky unboxing without knowing about SQL injection.

### 4.1. SQL Fix via Parameter Binding

```java
static void safeSearch(Connection connection, String name)
        throws SQLException {
    String sql = "SELECT id FROM accounts WHERE name = ?";

    try (var statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);
        statement.executeQuery();
    }
}
```

The input may still be untrusted. The difference is that it is bound as a SQL value rather than interpreted as part of statement syntax.

### 4.2. Null Unboxing Fix

```java
static int safeLimit(Integer maxRows) {
    if (maxRows == null) {
        return 100;
    }
    return maxRows;
}
```

Or use a default with a clear contract. What matters is that every path reaching unboxing must prove the value is non-null.

## 5. What Will Tool A Reading Source/AST See?

Suppose Tool A takes Java source and builds an Abstract Syntax Tree (AST).

It can see:
- Parameter `name`;
- Annotation `@RequestParam`;
- String concatenation expression with `+`;
- Literal containing SQL;
- Method call `executeQuery`;
- Unboxing expression from `Integer` to `int`;
- Line/column positions tied directly to source.

If Tool A's rule only checks string concatenation patterns inside SQL statements, it can warn at the expression creating `sql`. If A also has a nullness rule, it can warn at the unboxing site too.

### 5.1. Strengths of Source/AST

- Retains syntactic structure, variable names, annotations, and source locations;
- Easy for developers to interpret;
- Can detect style/API patterns before compilation;
- Can check source constructs that bytecode does not preserve as-is;
- Can run quickly on individual files or small modules.

### 5.2. Common Limitations

- May lack a fully resolved call graph;
- May not know implementations of external methods;
- May not track data across modules/JARs without models;
- Local pattern rules may report too broadly;
- Uncompiled source or an incomplete project model can degrade type resolution.

### 5.3. Hypothetical Finding from Tool A

```text
Rule: SQL-STRING-CONCATENATION
Location: AccountSearch.java, expression creating sql
Evidence:
  SQL-like literal is concatenated with variable "name"
Interpretation:
  Dynamic SQL construction pattern detected.
Limit:
  This rule may not prove that "name" is untrusted
  or that the resulting string reaches an execution sink.
```

This finding is useful, yet must be read accurately: it detected a string concatenation pattern. If the rule does not track sources/sinks, do not restate it as "SQL injection proven".

## 6. What Will Tool B Reading Bytecode See?

Suppose Tool B takes compiled classfiles and the application's classpath.

Bytecode represents JVM operations such as:
- Load/store local variables;
- Invoke methods;
- Construct objects;
- String concatenation operations;
- Branches/jumps;
- Boxing/unboxing-related calls;
- Exception handlers;
- Field accesses;
- Returns.

Tool B can build a CFG from instructions and use dataflow to track abstract values across methods.

It can:
- Resolve `executeQuery` to a JDBC sink;
- Use framework models to recognize request parameter sources;
- Trace `name` through string concatenation;
- Trace the string to the SQL execution call;
- Detect unboxing or conversion calls that can throw NPE;
- Analyze caller/callee chains given dependencies and a call graph.

### 6.1. Strengths of Bytecode Analysis

- Analyzes the compiled artifact;
- Can inspect JARs without source;
- Can follow method calls after compilation;
- Sees classfile control flow and exception tables;
- Avoids some variations in source syntax that the compiler lowers.

### 6.2. Common Limitations

- Variable names and source structure may be lost;
- Source mapping depends on debug metadata;
- Generics usually undergo type erasure;
- Lambdas, bridge methods, and synthetic methods complicate the call graph;
- Reflection, dynamic loading, and native methods may stay unresolved;
- Results depend on actual classpath, compiler, and artifacts.

### 6.3. Hypothetical Finding from Tool B

```text
Rule: TAINT-SQL-EXECUTION
Source:
  AccountSearch.search parameter "name"
Propagation:
  String construction -> local "sql"
Sink:
  java.sql.Statement.executeQuery
Evidence:
  Untrusted value can influence executed SQL text
Status:
  Potential injection path
```

If Tool B has a source model for `@RequestParam`, taint propagation, and a JDBC sink model, the finding can offer a stronger trace than a concatenation pattern. If the source model is not loaded, Tool B may emit no trace even though concatenation is still present.

## 7. Comparing Both Tools on the Same Example

An illustrative result:

| Location / property | Tool A: source/AST pattern | Tool B: bytecode taint |
| --- | --- | --- |
| Concatenating `name` into SQL | Reports concatenation pattern | Traces source → sink if models complete |
| `executeQuery` | May recognize call syntax | Can resolve JDBC sink |
| `@RequestParam` | Sees annotation directly | Needs framework/source model or parameter metadata |
| Null unboxing `maxRows` | May report from source/types | May report from bytecode/value state |
| Caller in another module | Depends on project model | Depends on classpath/call graph |
| Source location | Usually direct | Requires line/debug mapping |

### 7.1. What Can Be Concluded?

If A reports concatenation and B reports a taint path:
- There are two complementary pieces of evidence;
- A shows the source has a string concatenation pattern;
- B shows data can flow from an untrusted source to an execution sink;
- Traces and contracts must be checked to confirm the property.

Do not count these two warnings as two independent vulnerabilities if they share the same root cause in the same SQL statement.

### 7.2. What Cannot Be Concluded Yet?

You cannot conclude yet that:
- Tool B is better solely because it has a trace;
- Tool A missed a bug if A's rule was not designed for taint;
- One tool staying silent on nullness means the code is definitely non-null;
- More findings automatically equal higher quality;
- Two results are equivalent just because they point to the same method.

## 8. When Two Tools Have Different Goals

Not every difference stems from source versus bytecode. Two tools can read the same source yet check two different properties.

Example:

| Tool | Goal | Question |
| --- | --- | --- |
| Tool A | Bug-pattern/API misuse | Is an API called in a dangerous pattern? |
| Tool B | Security taint | Does untrusted data reach a sensitive sink? |

A resource leak finding and a SQL injection finding are not competing answers. They are two different kinds of findings.

### 8.1. Group by Property Before Comparing

Group by:
- Correctness/bug patterns;
- Nullness and type contracts;
- Security taint;
- Resource lifecycle;
- Concurrency;
- API misuse;
- Maintainability/style.

Then compare tools only on matching properties or matching test objectives.

### 8.2. Complementary Coverage

Tools can complement one another:
- Tool A detects local bugs;
- Tool B detects interprocedural flows;
- Tool C detects dependency vulnerabilities;
- Tool D checks bytecode/API misuse.

The overall toolset should be evaluated by coverage of the risks you need to manage, rather than a single overall ranking.

## 9. Preparing Inputs for a Fair Comparison

Before running, record a manifest for each tool.

```text
project_revision:
working_tree_state:
source_digest:
generated_source_digest:
artifact_digest:
jdk_runtime:
compiler_toolchain:
java_release:
build_tool_and_wrapper:
resolved_dependencies:
classpath_or_module_path:
analyzer_name_and_version:
rule_pack_version:
enabled_rule_ids:
custom_models:
configuration_digest:
analysis_scope:
analysis_mode:
cache_state:
report_schema:
scan_status:
skipped_or_unresolved:
```

### 9.1. Locking Sources and Artifacts

- Use the exact same commit;
- Record working tree clean/dirty;
- Build the artifact once if both tools can consume the shared artifact;
- If each tool requires its own build, keep the same compiler/toolchain/options;
- Record digests of JAR/class directories;
- Save generated sources and dependency manifests.

### 9.2. A Source Analyzer and a Bytecode Analyzer Do Not Share Literal Bytes

Tool A may read the source tree; Tool B reads the class directory/JAR. What must stay equivalent is:
- Same source revision;
- Same build configuration;
- Same generated inputs;
- Same dependency versions;
- Same Java target;
- Artifact built from that exact source revision.

Do not call this "identical input bytes". Call it **same source-of-truth revision and build provenance**.

### 9.3. Bytecode Must Match the Artifact

Check:
- Classfile version;
- Compiler release;
- Debug/source attributes if line mapping is needed;
- Shading/obfuscation;
- Instrumentation/weaving;
- Generated/processed classes;
- JAR contents;
- Dependency classpath.

If Tool B reads a stale JAR while Tool A reads newer source, results cannot be compared directly.

## 10. Source-to-Bytecode Mapping

A bytecode finding needs to be mapped back to source locations for developer verification.

### 10.1. Useful Metadata

A classfile may contain:
- `LineNumberTable`;
- `SourceFile`;
- `LocalVariableTable`;
- Method descriptors;
- Exception tables;
- Debug attributes depending on compiler options.

This metadata can be missing or stripped in production builds.

### 10.2. Mapping Has Limits

- One source expression can produce many instructions;
- The compiler can inline/transform certain constructs;
- Synthetic/bridge methods lack direct source lines;
- Lambda bodies may be lowered into synthetic methods;
- Generated code may point to generated files;
- Shading/obfuscation renames classes/methods.

Thus, a line number is a clue, not the whole identity of a finding.

### 10.3. Matching by Symbol and Trace

When line numbers differ, compare:
- Class/method descriptor;
- Operation or sink;
- Rule/property;
- Source value/field;
- Call path;
- Bytecode/source artifact digest;
- Relevant code snippet;
- Source mapping confidence.

If exact mapping fails, record `source location unresolved`. Do not assign the nearest line and treat it as certain.

## 11. Practice Reading Findings in a Structured Way

Each finding should be read with a fixed template.

| Component | Question |
| --- | --- |
| Rule/property | Which bug/property is the tool checking? |
| Input evidence | Which source or bytecode did it read? |
| Trigger | Which operation triggered the rule? |
| Source | Where does the data or state originate? |
| Propagation | Which assignments/calls/fields did it cross? |
| Sink/operation | Where does the dangerous behavior occur? |
| Guard/sanitizer | Was any safety condition proven? |
| Path/context | Is the path feasible? |
| Confidence/status | Confirmed, possible, unknown, or partial? |
| Location | Does it map back to the exact source revision? |

### 11.1. Reading Tool A

For pattern rules, ask:
- Does the pattern match the syntax accurately?
- Does the rule resolve types/APIs?
- Does it analyze callers or only the current method?
- Does it know whether the source is untrusted?
- Does it know whether the string reaches a sink?
- Are near-miss negative cases excluded?

### 11.2. Reading Tool B

For taint/dataflow rules, ask:
- Does the source model match the framework/API?
- Is propagation preserved across helpers, fields, and collections?
- Does the sink actually execute the data?
- Are sanitizers/parameter bindings modeled accurately?
- Does the call graph have unresolved targets?
- Are the path condition and source location of the trace trustworthy?

## 12. Normalizing Findings Without Erasing Differences

When two tools report the same root cause, you can group them into one composite issue while retaining provenance for each finding.

### 12.1. Normalized Fields

| Field | Purpose |
| --- | --- |
| Canonical issue key | Group shared root cause |
| Tool/run ID | Trace origin |
| Rule ID | Preserve original semantics |
| Property/category | Compare the right risk category |
| Source revision/artifact | Identify inputs |
| Class/method/operation | Compare logical location |
| Source/sink/trace | Compare evidence |
| Location | Navigate during review |
| Status/confidence | Preserve uncertainty |
| Suppression/baseline | Explain presentation |

### 12.2. Do Not Merge Merely Because File or Line Matches

Two findings in the same method can be two independent bugs:
- One taint path to a SQL sink;
- One null unboxing;
- One resource leak on an exceptional exit.

Conversely, two findings at two call sites can stem from one bug in a helper. Merging must rely on root cause/property, not location alone.

### 12.3. Keep Both Raw and Normalized Views

Reports should retain:
- Tool A's raw findings;
- Tool B's raw findings;
- Normalized issues;
- Duplicate mappings;
- Unmatched findings;
- Unknown/unresolved cases.

Do not delete original findings when creating composite groups.

## 13. Classifying Results: TP, FP, FN, Duplicate, and Unknown

### 13.1. True Positive

A finding pointing to a violation of the right property within scope, supported by verifiable evidence.

### 13.2. False Positive

A finding reporting a violation where safety conditions or semantics prove the code does not violate the defined property.

For example: a SQL concatenation pattern flags a constant string that never receives untrusted data. If the rule's goal is purely pattern detection, that may be an expected pattern warning rather than necessarily a bug. The label depends on the agreed property.

### 13.3. False Negative

A violation verified by ground truth that the tool failed to report within its declared scope, rules, and run conditions.

Do not call a case an FN if the tool was not designed to check that property or the input fell out of scope.

### 13.4. Duplicate / Correlated Finding

Two tools may report the same root cause under two different rule IDs. This is a duplicate at the issue level yet still two separate pieces of tool-level evidence.

### 13.5. Unknown / Incomplete

Missing classpath, source models, generated code, call targets, or line mappings can leave results insufficient to classify. Keep as unknown instead of forcing into TN/FP/FN.

## 14. Do Not Compare Precision/Recall If Goals and Samples Differ

Precision/recall are meaningful only when:
- The property is defined;
- The unit of analysis is consistent;
- Ground truth is independent;
- Scope and method samples are clear;
- Positive/negative cases are handled consistently.

If Tool A checks code style while Tool B checks SQL taint, there is no valid shared confusion matrix.

If Tool A analyzes source and Tool B analyzes bytecode for the same SQL property, they can be compared on a shared benchmark when:
- Source revision is identical;
- Artifacts are built from that revision;
- Ground truth of flows is verified;
- Both tools are configured to check the same property;
- Coverage/unknowns are recorded separately.

### 14.1. Metric Example on a Dedicated SQL Benchmark

Suppose a benchmark has 10 verified positive flows and 12 negative flows:

| Metric | Tool A | Tool B |
| --- | ---: | ---: |
| TP | 7 | 9 |
| FN | 3 | 1 |
| FP | 4 | 2 |
| TN | 8 | 10 |
| Precision | 7/11 = 63.6% | 9/11 = 81.8% |
| Recall | 7/10 = 70% | 9/10 = 90% |
| FPR | 4/12 = 33.3% | 2/12 = 16.7% |

These numbers are illustrative calculations, not results of real products. If Tool A has no SQL taint rule, do not score it as FN across all flows; it may be out of scope for this property.

### 14.2. Report Both Counts and Ratios

Writing `9/11 TP/FP review` is clearer than writing only `81.8% precision`. For small samples, raw counts, sampling method, and confidence matter.

## 15. Controlled Practice Exercise

### Step 1 — Prepare Repository and Revision

Choose a Java module with:
- An entry point;
- A helper;
- A relevant sink/API;
- A test or fixture;
- Resolvable dependencies.

Record the commit SHA and verify working tree state.

### Step 2 — Choose Two Tools with Clear Roles

For example:
- Tool A: source/AST analyzer, rules for SQL concatenation pattern and nullness;
- Tool B: bytecode analyzer, taint rule HTTP source → JDBC sink.

The two tools do not need the same architecture. You need to understand which question each tool answers.

### Step 3 — Lock Toolchain and Build

Record:
- Build JDK;
- Compiler toolchain;
- Java release/target;
- Build wrapper;
- Dependencies/classpath;
- Generated sources;
- Analyzer/rule/model versions.

Build the artifact at the exact revision for the bytecode analyzer.

### Step 4 — Run Tool A on Source

Save:
- Source revision;
- AST/parser status;
- Rule IDs;
- Findings and source locations;
- Exclusions;
- Runtime and scan status.

### Step 5 — Run Tool B on Bytecode

Save:
- Artifact digest;
- Classfile version;
- Classpath;
- Rule/model IDs;
- Source/sink traces;
- Unresolved calls;
- Source mapping;
- Completeness.

### Step 6 — Match Each Finding

Create one row per original finding. Attach:
- Property;
- Root cause;
- Evidence;
- Status;
- Source location;
- Tool/run provenance.

### Step 7 — Run Negative Fixtures

Use:
- `PreparedStatement` binding;
- Constant SQL;
- Log-only string;
- Null guard dominating dereference;
- Default value before unboxing.

The goal is to test whether the tools distinguish risky patterns from valid cases.

### Step 8 — Run Positive Mutations

Change one factor:
- `PreparedStatement` to `Statement` + concatenation;
- Add null reassignment after guard;
- Remove resource close;
- Remove lower-bound check.

Confirm the right rule reacts to its corresponding mutation.

### Step 9 — Write Conclusions by Property

Do not write "Tool B is better" in general. Write:
- Which tool provides stronger evidence for SQL taint;
- Which tool provides stronger evidence for nullness/API patterns;
- What each tool misses or does not support;
- Which cases are unknown;
- Cost/runtime and integration feasibility.

## 16. Practice Result Recording Table

Use the table below to summarize:

| Case | Property | Expected | Tool A | Tool B | Evidence/notes |
| --- | --- | --- | --- | --- | --- |
| P-01 | SQL taint | Finding |  |  | Request value → SQL execution |
| N-01 | SQL taint | No finding |  |  | PreparedStatement bind |
| N-02 | SQL taint | No finding |  |  | Log-only string |
| P-02 | Nullness | Finding |  |  | Nullable Integer unboxing |
| N-03 | Nullness | No finding |  |  | Guard before unboxing |
| P-03 | Resource | Finding |  |  | Owned resource not closed |
| N-04 | Resource | No finding |  |  | Try-with-resources |
| P-04 | Array bounds | Finding |  |  | Index equals length |
| N-05 | Array bounds | No finding |  |  | Both bounds checked |

Tool A/Tool B cells must be filled from actual results. If a tool has no matching rule, write `Not supported/out of scope`; if a tool cannot analyze due to missing inputs, write `Unknown/incomplete`.

## 17. Evaluating Quality and Trade-offs

### 17.1. Detection Quality

- Accurately detects positive cases?
- Falsely flags negative cases?
- Provides traces sufficient for verification?
- Misses issues due to missing sources/sinks/models?
- Understands the APIs/frameworks in use?

### 17.2. Input Coverage

- Which source set was read?
- Which bytecode/JARs were read?
- Were generated classes included?
- Which dependencies/call targets resolved?
- Any unsupported classfiles or syntax?

### 17.3. Developer Usability

- Do findings point to the right method/line?
- Do traces explain the root cause?
- Is IDE feedback fast enough?
- Are reports tied to commits/artifacts?
- Can reviewers distinguish possible from confirmed?

### 17.4. Operational Cost

- Cold/warm runtime;
- Memory;
- Build/CI budget;
- Model maintenance;
- Rule tuning;
- Duplicate triage;
- Report storage;
- Licensing/hosting;
- Upgrade compatibility.

### 17.5. Conclusions by Role

A reasonable conclusion might be:
- Tool A fits fast source-level developer feedback;
- Tool B fits deep taint analysis on bytecode/build artifacts;
- Both tools complement each other;
- Only one tool gates a property for which it has sufficient evidence;
- Certain rules must be evaluated separately due to differing scopes.

This is a role-based decision, not a single generic leaderboard.

## 18. Integrating into IDE, Build, and CI

### 18.1. IDE

A source analyzer can give quick feedback while typing:
- Syntax/API misuse;
- Local nullness;
- Style/maintainability;
- Selected source-level security rules.

Synchronize rule profiles or explicitly document IDE-only rules.

### 18.2. Build

The build can:
- Compile sources;
- Produce generated code;
- Run source-based checks;
- Run bytecode analysis post-compile;
- Emit reports with revision/artifact digests.

Ensure proper task ordering: generated code and classfiles must exist before the analyzer needs to read them.

### 18.3. CI

A pipeline may consist of:

```mermaid
flowchart TD
    A["Checkout revision"] --> B["Resolve dependencies"]
    B --> C["Generate sources"]
    C --> D["Compile Java"]
    D --> E["Source/AST analysis"]
    D --> F["Bytecode analysis"]
    E --> G["Normalize and retain raw reports"]
    F --> G
    G --> H["Review findings and completeness"]
    H --> I["Apply property-specific quality gates"]
```

Do not lump all findings into a single gate if rule semantics, confidence, and severity differ. The gate must know whether scans were complete or partial.

### 18.4. Saving Provenance for Both

Every report should record:
- Tool/version;
- Rule/model version;
- Source revision;
- Artifact digest if applicable;
- Analysis scope/mode;
- Skipped/unresolved/timeouts;
- Report schema;
- Gate policy.

## 19. Common Comparison Mistakes

| Mistake | Why it is wrong | Right approach |
| --- | --- | --- |
| Comparing total finding counts | Goals and granularity differ | Compare by property and root cause |
| Treating source and bytecode as identical input | Representations differ | Record source revision + artifact provenance |
| Assuming tool silence is TN | Rule may be unsupported or scan incomplete | Record unsupported/unknown |
| Merging two warnings on the same line | May target two different properties | Compare rule/property/trace |
| Calling every concatenation SQL injection | Untrusted source and sink unproven | Trace source-to-sink |
| Ignoring compiler flags | Bytecode can differ | Lock toolchain and build options |
| Comparing line numbers directly | Mappings can shift | Compare method, operation, trace, digest |
| Judging a tool by one rule | Does not represent overall capability | Pilot by risk/property |
| Running only positive cases | Does not measure false positives | Add negative/near-miss cases |
| Using dashboard reports instead of raw reports | Baselines/importers can hide findings | Keep raw and normalized views |

## 20. Practice Exercises

### Exercise 1 — Classify Two Tools

Tool A reads Java source and finds SQL strings concatenated with `+`. Tool B reads bytecode and traces an HTTP parameter to a JDBC sink. State input, goal, scope, and evidence for each tool.

### Exercise 2 — Is the Same Source Revision Enough?

Tool A reads source at commit X. Tool B reads a JAR built from commit X, yet a dependency snapshot changed. Can these be called identical analysis conditions? Why?

### Exercise 3 — Reading Tool A's Finding

Tool A reports `SQL-STRING-CONCATENATION` at a concatenation expression, without a source/sink trace. Write an accurate conclusion and state what cannot yet be asserted.

### Exercise 4 — Reading Tool B's Finding

Tool B provides a trace HTTP request parameter → helper → SQL string → `Statement.executeQuery`. Which evidence must be verified before concluding SQL injection?

### Exercise 5 — Different Goals

Tool A reports a resource leak; Tool B reports SQL injection in the same method. Is this a disagreement between the two tools? State how to classify them.

### Exercise 6 — Null Unboxing

In `int limit = maxRows;`, what condition can cause an NPE? How might a source analyzer and a bytecode analyzer represent the operation differently?

### Exercise 7 — Negative SQL Case

Input is concatenated into a log string and does not reach SQL execution. Why might a concatenation rule warn while a taint-to-SQL rule stays silent?

### Exercise 8 — Parameter Binding

Explain why `PreparedStatement` with placeholders protects value parameters, yet placeholders cannot directly replace table/column names.

### Exercise 9 — Bytecode Mapping

Tool B warns in a lambda synthetic method without a source line. List the metadata and symbols/paths needed to locate the corresponding source expression.

### Exercise 10 — Missing Classpath

A bytecode analyzer cannot resolve a helper's implementation. How should the absence of a taint finding be labeled? What inputs need to be supplied?

### Exercise 11 — Tool Does Not Support Property

Tool A has only style/API rules and no SQL taint rule. Is an unreported positive SQL flow a false negative? Explain in terms of scope.

### Exercise 12 — Duplicate or Two Issues?

Tool A reports string concatenation; Tool B reports taint flow to a JDBC sink. When should they be grouped under one root cause, and what evidence must stay separate?

### Exercise 13 — Precision/Recall

On a SQL benchmark with 10 positive and 12 negative cases, Tool B gets TP=9, FN=1, FP=2, TN=10. Compute precision, recall, and FPR.

### Exercise 14 — Invalid Comparison

Tool A checks 20 style cases; Tool B checks 20 SQL taint cases. Can a single combined precision be computed? How should the benchmarks be separated?

### Exercise 15 — Divergent Source and Bytecode

Tool A reads the latest source; Tool B reads a stale JAR. List the manifests/digests to inspect to diagnose the mismatch.

### Exercise 16 — Generated Code

A source analyzer skips a generated mapper while a bytecode analyzer reads the generated class. If findings differ, which tasks/metadata need verification?

### Exercise 17 — Findings on Different Lines

Two tools report on the same method at different line numbers. List ways to match them without relying solely on line numbers.

### Exercise 18 — Creating a Positive Mutation

Starting from the safe `PreparedStatement` version, what minimal change creates a SQL injection path? Which rules do each tool's expected results depend on?

### Exercise 19 — Creating a Negative Mutation

Starting from SQL concatenation, propose a fix using binding. State the conditions for the test to be valid and to confirm the analyzer actually ran.

### Exercise 20 — Comprehensive Result Report

Write a brief report for the scenario: Tool A (source analyzer) warns on concatenation pattern; Tool B (bytecode taint analyzer) confirms source-to-sink; Tool B fails to resolve a helper in another module; both point to the same query. State conclusions, unknowns, and next steps.

## 21. Suggested Answers and Reasoning

- **Exercise 1:** A: input=source/AST, goal=string concatenation pattern, evidence=AST expression/location. B: input=bytecode + classpath, goal=taint source-to-sink, evidence=trace across methods to JDBC sink.
- **Exercise 2:** No. Same source revision with a different dependency snapshot can alter implementations/call graphs/API models. Dependency coordinates/digests and build provenance are needed.
- **Exercise 3:** "There is string concatenation in a SQL-like expression at location X." You cannot claim untrusted data, query execution, or exploitability if the rule does not prove source/sink.
- **Exercise 4:** Verify request source model, helper propagation, exact sink API, query execution path, sanitizer/parameter binding, feasible path, and classpath completeness.
- **Exercise 5:** No. The two findings check two distinct properties. Classify separately under resource lifecycle and SQL injection.
- **Exercise 6:** When `maxRows` is null, Java unboxes `Integer` to `int` and throws NPE. A source analyzer sees the assignment/unboxing via types; a bytecode analyzer sees the corresponding instruction/call sequence and abstract null state.
- **Exercise 7:** A pattern rule may warn because it sees concatenation; a taint-to-SQL rule stays silent because there is no execution sink. This is a difference in goal, not automatically a conflict.
- **Exercise 8:** Placeholders bind data values separately from SQL syntax. Identifiers such as table/column names are part of query structure; use allowlists/constant mappings rather than concatenating arbitrary input directly.
- **Exercise 9:** Check `SourceFile`/`LineNumberTable` if present, enclosing class/method descriptors, `invokedynamic`/lambda synthetic mappings, bytecode call graph, and source revision. If mapping is missing, keep location unresolved.
- **Exercise 10:** Unknown/incomplete. JAR/classfiles, dependency manifests, method summaries, or models are required, followed by a rerun with full classpath.
- **Exercise 11:** Out of scope/not supported, not an FN for the declared goal. Assessing Tool A's SQL taint capability is not applicable.
- **Exercise 12:** If both describe the same query and same root cause, group into one issue; still retain separate raw rule IDs, traces, locations, and run provenance.
- **Exercise 13:** Precision = 9/(9+2) = 81.8%; recall = 9/(9+1) = 90%; FPR = 2/(2+10) = 16.7%. Applies only to the labeled SQL benchmark.
- **Exercise 14:** No. The two benchmarks measure two different properties. Compute metrics separately and report each tool's coverage/role.
- **Exercise 15:** Source SHA/commit, working tree, JAR SHA-256, build tool, JDK/compiler release, dependency manifest, generated outputs, and timestamps.
- **Exercise 16:** Generation task, processor version/options, generated source/class digests, task ordering, analyzer scope, source roots, and classpath.
- **Exercise 17:** Rule ID/property, class/method descriptor, operation/sink, source trace, fingerprint, source revision, artifact digest, and mapping confidence.
- **Exercise 18:** Change the query to a placeholder and pass input via `setString` (for negative) or revert binding to concatenation on `Statement` (for positive); source model and JDBC sink model must be enabled. A pattern rule may silence when understanding binding; a taint rule must recognize binding semantics.
- **Exercise 19:** Keep source/caller/sink, replace concatenation with placeholder binding; confirm the scanner parses/compiles completely, enables the right rule, has no exclusions, and reports complete status.
- **Exercise 20:** Record that A detected the syntax pattern and B confirmed source-to-sink taint on the query; because both share the same root cause, group into one issue while keeping separate evidence. The unresolved helper leaves a gap, so do not claim full flow coverage; supply the missing dependency/model, rerun, and review the trace before gating.

## 22. Practice Checklist

### A. Defining Objectives

- [ ] Recorded each tool's input?
- [ ] Recorded each tool's property/goal?
- [ ] Distinguished source/AST from bytecode/JAR?
- [ ] Identified scope, rule IDs, and models?
- [ ] Documented unsupported/out-of-scope cases?

### B. Locking Inputs

- [ ] Same source revision and working tree state?
- [ ] Artifact built from that exact revision?
- [ ] JDK/compiler/release/build profile recorded?
- [ ] Dependencies/classpath/module path locked?
- [ ] Generated sources and post-processing recorded?
- [ ] Artifact/source digests saved?

### C. Reading and Matching Findings

- [ ] Property and rule semantics verified?
- [ ] Source/propagation/sink/guard read?
- [ ] Finding location has reliable mapping?
- [ ] Duplicates grouped by root cause?
- [ ] Raw findings and normalized issues retained?
- [ ] Unknown/incomplete separated from TN/FP/FN?

### D. Evaluation

- [ ] Positive/negative/boundary cases executed?
- [ ] Independent ground truth with evidence?
- [ ] Metrics compared only on matching property/unit/scope?
- [ ] Coverage/completeness reported?
- [ ] Runtime/triage/integration costs recorded?
- [ ] Conclusions state clearly what was and was not proved?

## 23. Summary

- **The same source file does not mean the same analysis**: source, AST, bytecode, and JAR are different representations.
- **Input and goal are two independent axes**. You must know what the tool reads and which property it checks.
- **Source/AST typically preserves syntax and source locations well**, while bytecode analysis can trace instructions, call graphs, and compiled artifacts; each has its own limitations.
- **A pattern finding does not by itself prove a security flow**. Source, propagation, sink, and feasible paths are needed to conclude a taint issue.
- **Two tools with different goals can complement each other**, rather than necessarily competing.
- **Normalize findings by property/root cause while retaining raw provenance**, traces, and rule IDs from each tool.
- **Compare precision/recall only when properties, benchmarks, units, and ground truth are compatible**.
- **Unknown, unsupported, and incomplete are not TNs**; missing dependencies or source mappings must be explicitly documented.
- **Build provenance is a prerequisite for bytecode comparison**: revision, compiler, dependencies, generated outputs, and artifact digests.
- **A good conclusion describes each tool's role**, evidence, gaps, and next steps, rather than ranking by raw finding counts.

**Glossary:** source analysis, AST, bytecode analysis, classfile, JAR, source mapping, LineNumberTable, method descriptor, synthetic method, source, propagation, sink, taint analysis, bug-pattern analysis, property, root cause, ground truth, precision, recall, false positive, false negative, unknown, out of scope, artifact provenance, analysis completeness.

**Reference Guidance:** Consult compiler/build tool and analyzer documentation for the exact version in use to understand source/bytecode inputs, classfile support, debug metadata, source/sink models, call graphs, and report semantics. Use the Java Language Specification and JVM Specification when verifying source-to-bytecode behavior. Tool A/Tool B names and numbers in this lesson are teaching examples, not benchmarks or commitments for specific products.
