# Coordinating Tools to Complement Coverage and Reduce Duplicate Diagnostics

## 1. When Three Tools Warn on the Same Line of Code

A Java team enables extra static analysis in IDEs, builds, and CI. After running, the same `getUserName` method gets three warnings:

```java
static String getUserName(java.util.Map<String, String> users,
                          String id) {
    return users.get(id).trim();
}
```

Three different tools or three different rules **may** all notice that `Map.get(id)` can return `null`. One warns about nullable dereference, one about return contracts, and another thinks `id` needs checking. They may land on the same line yet **are not necessarily the exact same bug**.

If the team treats every alert as independent, dashboards overflow and fixing one bug requires closing multiple tickets. If the team merges everything simply because "same file/same line", a security defect or another contract violation may be hidden. Both extremes erode static analysis value.

**The right problem** has two parts:

1. **Coordinating tools so each complements an observation area and reasoning style.**
2. **Correlating findings to group manifestations of the same root cause**, while preserving genuinely distinct issues.

This lesson, **"Coordinating Tools to Complement Coverage and Reduce Duplicate Diagnostics"**, belongs to the **Java Tools** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module explores source and bytecode static analysis, CFG, dataflow, abstract interpretation, defect/security rules, false positives, and IDE, build, and CI integration. This lesson connects those principles to running **multiple analyzers on the same Java project**.

### Learning Outcomes

Learners can:

- Compare typical capabilities of `javac`, Error Prone, NullAway/Checker Framework, PMD, SpotBugs, Checkstyle, Sonar Java, and security query tools like CodeQL within specific support scopes.
- Build a **coverage matrix** across source/AST, compiler/types, bytecode, interprocedural, security, style, and tested runtime results.
- Distinguish **two identical duplicate alerts**, **two manifestations of one root cause**, **two independent bugs on the same line**, and **one alert that is a consequence of another**.
- Design finding normalization while keeping tool/rule IDs, traces, classpath, versions, confidence, and scan status intact.
- Avoid coarse filtering by line numbers, severities, or differing rule names across analyzers.
- Organize tools across IDE, compile, build, and CI reproducibly, preventing diagnostic overload without sacrificing coverage.
- Verify results using Java examples, unit tests, MREs, and post-fix re-scans.

## 2. No Single Tool Covers Every Issue

Static analysis is a family of techniques. A compiler-focused tool knows types and language constraints right during compilation. A bytecode analyzer sees JVM instructions and compiled library calls. A taint tool can trace HTTP sources to SQL sinks when sufficient framework models exist. A style tool catches source conventions a nullness checker ignores.

```text
                A Java project
                      |
       +--------------+--------------+
       |              |              |
       v              v              v
  Source/AST     Compiler/type     Bytecode/JVM
  & rules        & annotations     patterns
       |              |              |
       +--------------+--------------+
                      |
             Security/taint models
                      |
                      v
            Reports / diagnostics
                      |
                      v
       Normalize -> Triage -> Link findings
                      |
                      v
          Fix + Tests + Re-scan
```

This diagram **does not** claim every tool runs every step, nor that every analyzer supports interprocedural taint. Real scope depends on version, rule set, source/JDK level, classpath, generated code, framework models, and configuration.

**Principle:** select tools to **fill specific coverage gaps**, not merely on the belief that more tools yield more guarantees.

## 3. Pragmatic Division of Roles Across Java Tools

| Tool / Group | Typical Inputs | Common Strengths | Limits to Verify |
| --- | --- | --- | --- |
| **`javac` + `-Xlint`** | Source and compiler info | Compile errors, warnings like unchecked/deprecation | Not a checker for all bugs or security taint |
| **Error Prone** | Compiler integration and typed source | Bug patterns caught right at compile time | Requires proper plugins/checkers; does not support every rule by default |
| **NullAway** | Compile-time nullness checking (often integrated with Error Prone) | Nullable/non-null contracts within configured region | Depends on annotated packages, contracts, and analysis bounds |
| **Checker Framework** | Java compiler with pluggable type checkers | Checks type/dataflow properties per active checker | Requires configuring annotations, checkers, and policies |
| **PMD** | Java source/AST and supporting info per version | Source rules, common bugs, maintainability | Symbol/type resolution and call-flow depth vary by rule |
| **SpotBugs** | Java `.class`/`.jar` bytecode | Bytecode bug patterns, selected JVM dataflow | Does not see all source intent/framework models automatically |
| **Checkstyle** | Java source | Style conventions, layout, naming, maintainability policy | Not primarily aimed at proving security or nullness |
| **Sonar Java / SonarQube** | Project analysis via analyzer, source, and supplied semantic info | Quality/security rules, centralized issues and quality gates | Does not automatically subsume other tools; depends on quality profiles |
| **CodeQL for Java** | Code database and appropriate queries | Structural queries, dataflow/taint, and security when modeled | Coverage depends on query suites, extraction, and models |

**This table describes usage tendencies, not fixed feature promises for all releases.** Tools add/migrate rules across versions. When choosing tools, verify the **actual rules present in the deployed version**.

### Why Does Checkstyle Still Have a Place?

Checkstyle does not replace SpotBugs for bytecode bugs, yet it handles **automatable coding conventions**. When style is handled separately, teams can focus semantic/security triage on higher-impact findings. Never equate "no style issues left" with "no runtime bugs left".

## 4. Which Axes Should a Coverage Matrix Have?

Do not merely put a `✓` in a "supports nullness?" column and call it done. A strong matrix needs **scope and assumptions**:

| Axis | Questions to Answer | Evidence |
| --- | --- | --- |
| Source/AST | Do rules see full Java syntax and generated sources? | File/source-set inventory |
| Compiler types | Does it resolve overloads, generics, annotations, overrides? | Compile/checker invocation |
| Bytecode | Does it analyze the right classfile version and deployed artifact? | Scanned `.class`/JAR/JDK |
| Intra-procedural | Does it inspect CFG and branches within a method? | Rule-specific MRE |
| Interprocedural | Does it follow caller→callee across modules and libraries? | Method trace/call graph |
| Heap/alias | Does it know two references point to the same object, or fields/collections mutate? | Specific tests/models |
| Security taint | Does it recognize HTTP sources, SQL/OS sinks, context-appropriate sanitizers? | Source→sink trace |
| Framework | Does it model DI, routes, reflection, callbacks? | Tool models and integration tests |
| Build scope | Does it scan required modules/source sets? | Logs, classpath, exclusions |
| Operational | Runtime cost, caching, fail policy, review noise? | CI measurements, issue history |

Each cell should read like `RuleSet/Version + Context + Supported/Unknown/Not In Scope`, rather than blanket claims like "tool X catches all NPEs".

### Example of Reading Coverage Properly

A SpotBugs run with zero SQL injection findings **does not** prove SQL safety if the version/ruleset/scope lacks full HTTP source–SQL sink models. Similarly, a compile-time nullness checker may ignore packages outside its annotated scope.

**Coverage cannot be inferred from warning counts.** Low finding counts can reflect clean code, or **incomplete analysis coverage**.

## 5. Three Stages to Coordinate: Pre-Compile, Compile, Post-Compile

```text
Edit source
   |
   +--> IDE quick inspections (near-line feedback)
   |
   v
Compile Java
   +--> javac type checks / -Xlint
   +--> Compiler-integrated checkers
   +--> Annotation processors/generation
   |
   v
Compiled classes + resolved dependencies
   +--> Bytecode analyzers (if configured)
   |
   v
Source/security/project analyzers (per each tool's build lifecycle)
   |
   v
Normalize + review + dedup + evidence
   |
   v
Tests / quality gate / release decision
```

This sequence is a reference model. A source scanner may run **before or after compilation** depending on type-info requirements. A scanner needing generated files and dependency graphs must run after producing those inputs. A centralized quality platform is not necessarily where all analyzers **execute**.

### Coordination Differs from Replacement

- `javac` must compile validly; Error Prone does not replace fixing compilation errors.
- NullAway/Checker Framework add nullness/type properties; SpotBugs catches other bytecode patterns.
- PMD/Checkstyle enforce conventions and appropriate source rules.
- A central scanner can manage issues without automatically ingesting/understanding all reports from external tools.

If a pipeline runs multiple tools, document **who owns which rules** and **where a finding becomes a tracked work item**.

## 6. Four Relationships Commonly Mislabeled "Duplicates"

### 6.1. The Exact Same Finding Imported Twice

For example, a SpotBugs report is imported into a dashboard while SpotBugs's own report is also counted. Two records share the same source, rule, location, and trace; this is usually a **duplicate from double ingestion**. Fix ingestion/identity configuration, not Java code.

### 6.2. Two Rules Describing the Same Root Cause

A compile-time checker and a bytecode analyzer both warn about possible NPE on `Map.get(id).trim()`. If both tie to the **same error path and same fix**, group them under **one fix task** while retaining both original findings.

### 6.3. Two Manifestations of One Root Cause at Different Locations

A method returning null in violation of its contract causes NPEs at several callers. Warnings at `return null` and at dereference sites are **causally linked**, not always exact duplicates. You can file one root issue and link symptoms. Fixing the API contract/body can resolve multiple findings.

### 6.4. Two Independent Bugs on the Same Line

```java
// Example: a single statement can hold both a null dereference
// and untrusted data building SQL.
statement.executeQuery(prefix + userInput.trim());
```

Here **NPE when `userInput == null`** and **SQL injection when concatenating input into query text** are two separate properties. Never discard one finding merely because they share a line, method, or severity.

### Classification Table

| Relationship | Group into One Work Item? | Delete Original Findings? |
| --- | --- | --- |
| Exact duplicate import record | Usually yes, after checking provenance | Can remove **technical duplicate**, keep source |
| Two tools report same bug along same path | Yes, if evidence suffices | **Do not** delete raw traces/alerts |
| Multiple symptoms of one root cause | Link under one primary issue | Keep symptoms and test linkage |
| Two independent bugs on the same line | **No** | No |
| Two findings with similar descriptions yet distinct inputs/paths | Investigate first | Do not auto-merge |

## 7. Why Should You Not Deduplicate by File and Line Alone?

Line numbers are **unstable location attributes**:

- Adding a comment above shifts line numbers without changing the bug.
- A long statement can hold multiple expressions and distinct rules.
- Overloaded methods in the same file can produce nearby findings.
- One tool warns at the caller while another warns at the callee.
- The Java compiler can generate synthetic/bridge methods or map bytecode line numbers differently from source.
- An interprocedural finding spans a long trace not bound to a single line.

Example:

```java
return repository.query(request.getParameter("id")).trim();
```

On this one line, there may be:

1. Risk if `repository.query(...)` returns null and `.trim()` dereferences it.
2. Security risk if `repository.query` builds unsafe SQL from the HTTP parameter.
3. API contract violation if `query` can return null while the method promises non-null.

They **may relate**, yet differ in rules and remedies. Grouping by `(file, line)` hides what needs fixing; treating one vendor's fingerprint as a **universal cross-tool ID** easily breaks too.

## 8. Normalizing Reports While Preserving Source Metadata

To compare findings, you can design an **internal schema**. Illustrative example, **not an official schema of SARIF/Sonar/SpotBugs**:

```json
{
  "tool": "Analyzer-A",
  "toolVersion": "example-version",
  "ruleId": "EXAMPLE_RULE",
  "artifact": "src/main/java/demo/Service.java",
  "className": "demo.Service",
  "methodSignature": "load(java.lang.String)",
  "primaryLocation": {
    "line": 42,
    "symbol": "value.length()"
  },
  "category": "null-dereference",
  "origin": "return-of-lookup",
  "sink": "dereference",
  "trace": ["lookup(id)", "value.length()"],
  "status": "needs-triage",
  "analysisScope": "main-source",
  "rawResultLink": "placeholder-reference"
}
```

Strings `Analyzer-A`, `EXAMPLE_RULE`, line numbers, and `placeholder-reference` illustrate structure only; **not an executed scan result**.

### Fields to Always Preserve

- **Tool identity:** full name, version, plugins, and actual rule ID.
- **Source identity:** artifact/commit, module, source set, compiler target, and analysis scope.
- **Location:** file, class, method, expression; keep both logical and physical locations if available.
- **Evidence:** message, trace, source/sink, path conditions, optional code flow.
- **Disposition:** verified vs. under investigation, suppression/baseline state.
- **Provenance:** link to original output, CI task, report file, and scan timestamp.

Never **store only deduplicated records** and discard raw outputs; if grouping logic misfires, you lose the source needed to split issues.

## 9. SARIF Helps Interoperability Without Solving Duplication Automatically

**SARIF** is a standardized JSON format for static analysis results. Across tool ecosystems, several tools export SARIF natively or via adapters/converters. Yet:

- Not all tools/versions support SARIF identically.
- Distinct rule IDs **do not automatically map** to the same concept.
- Code flows, severities, and fingerprints may be present or missing.
- Converters can strip traces, annotations, or module metadata.
- Two results in the same format can still represent **two distinct defects**.

```text
Tool A report ----\
Tool B report -----+--> Normalization (where supported)
Tool C report ----/           |
                              v
                       Common schema/SARIF
                              |
                              v
                     Semantic correlation
                              |
                              v
                    Triage + linked findings
```

**A shared format is only step one.** Concluding duplication requires checking **rule semantics and hazard paths**, not merely comparing JSON fields.

### Severity Is a Scale, Not an Identifier

A "High" issue from tool A does not always equal "High" from tool B. One analyzer may reflect confidence/prioritization while another uses severity or policy gates. When normalizing, record the **mapping** and keep original severities so reviewers can trace back.

## 10. Finding-Grouping Algorithms Should Be Conservative

The goal is **reducing duplicate work**, not erasing independent defects. A safe workflow:

```text
1. Collect raw reports
2. Record source commit + tool/config + scan completion
3. Normalize paths, classes, methods, rule categories
4. Find candidate pairs by module + code region
5. Compare:
   - Same violated property class?
   - Same root cause, source/sink, execution path?
   - Will one proper fix eliminate both?
   - Do permissions, data, threads, or exception paths differ?
6. If certain -> group for joint triage, retain child findings
7. If merely similar -> mark "related", do not force-merge
8. If independent -> keep two issues
9. After fix -> re-run each analyzer and cross-check
```

**No need to write complex auto-dedup logic before establishing verification criteria.** For small projects, manual review over candidate finding groups is usually safer than a "same line = one issue" rule.

### Three Suggested Relationship Tiers

| Relationship | Management Action |
| --- | --- |
| **EXACT_DUPLICATE** | Drop duplicate import, link to same source record |
| **SAME_ROOT_CAUSE** | Create shared fix issue, keep all child findings/reports |
| **RELATED_BUT_DISTINCT** | Cross-reference links, keep separate issues |

If code flow, classpath, or contracts are missing, mark `NEEDS_REVIEW` rather than forcing `SAME_ROOT_CAUSE`.

## 11. Stable Identifiers Across Refactors: No Magic Key

Issue trackers need to recognize "the same bug after adding a few lines of code". Consider:

- Module/repository ID and scanned **commit**.
- Class FQN and method signature (including overloads).
- Sensitive operation kind: dereference, SQL execute, resource close...
- AST/bytecode structure around the sink (if supplied by tool).
- Source/sink pairs or call traces.
- Rule ID and **tool-native fingerprint**.

Yet every attribute has limits:

- Refactoring moves methods and changes FQNs.
- Compilers may generate different bridge/lambda names.
- A partial fix shortens a trace while the root cause persists elsewhere.
- Generated-code line mappings can shift across builds.
- Text hashes change on formatting edits with unchanged semantics.

Thus **identifying keys only yield candidate matches**, whereas merging or closing findings requires scan and review evidence. In particular, never use **source-line SHA** alone to decide which issue was fixed.

## 12. Example Cross-Checking Two Tools Reporting the Same NPE

```java
static int size(java.util.Map<String, String> labels, String id) {
    String value = labels.get(id);
    return value.length();
}
```

A source-level checker may model `Map.get` as returning nullable. A bytecode analyzer may rely on patterns dereferencing a potentially null value. Suppose **both genuinely emit findings** in the same build:

| Attribute | Finding A | Finding B |
| --- | --- | --- |
| Tool | Compile-time checker | Bytecode analyzer |
| Rule | Nullable dereference | Possible null dereference |
| Method | `size(Map,String)` | `size(Map,String)` |
| Value | Result of `labels.get(id)` | Result of `labels.get(id)` |
| Dangerous operation | `value.length()` | `value.length()` |
| Counterexample | Map lacks key `id` | Map lacks key `id` |
| Contract-driven fix | Handle nullable result | Same |

**If** real data confirms all key rows match, group under **one root cause**. No need for two tickets fixing `size` twice; yet retain Finding A/B to verify both rules after fixing.

### One Possible Fix

```java
static int sizeOrZero(java.util.Map<String, String> labels,
                      String id) {
    String value = labels.get(id);
    return value == null ? 0 : value.length();
}
```

This fix applies **only if business contract specifies "missing value → 0"**. If missing keys must be errors, throw a clear exception or change the return type. Do not insert `0` mechanically just to silence warnings.

### Post-Fix Verification

Re-run both the compile-time checker **and** bytecode analyzer on the same scope. If one tool still warns, investigate whether another caller triggers it, the analyzer lost precision, or reports read stale bytecode. **Do not auto-close everything** merely because one tool went quiet.

## 13. Example of Two Distinct Bugs on the Same Line

```java
// Illustrates only the shape of a line carrying two risks; to compile,
// provide request, statement, and appropriate JDBC configuration.
statement.executeQuery("SELECT id FROM users WHERE name = '" +
    request.getParameter("name").trim() + "'");
```

Independent breakdown:

1. If `getParameter("name")` can return null without an appropriate guard, calling `trim()` can throw NPE.
2. If the HTTP value is concatenated into SQL text passed to `executeQuery`, there is **SQL injection** risk.

Lumping both into one "untrusted input problem" bucket is **too coarse**. Fixing NPE with `Objects.requireNonNull` does not stop injection; fixing SQL with `PreparedStatement` does not automatically enforce null contracts on parameters.

**Therefore:** two findings may share the **same HTTP source** while differing in sinks/properties and needing independent tests. When grouping by root cause, prove **one fix action genuinely resolves both**, rather than patching one symptom.

## 14. Example of Callee Contract Warning and Caller NPE

```java
// @NonNull illustrates an annotation supported by a checker.
@NonNull
static String findName(boolean exists) {
    return exists ? "Alice" : null;
}

static int consume(boolean exists) {
    return findName(exists).length();
}
```

In this snippet, the annotation must be defined/imported from the proper nullness library to compile. Suppose the checker understands the **non-null return** contract:

- **Finding A:** `findName` violates its postcondition when `exists=false`.
- **Finding B:** `consume` can hit NPE if the actual return is null.

The two findings are **causally linked**, yet are not the exact same event. You can either **fix `findName` to uphold the contract** or **revise the contract and caller accordingly**. Closing Finding B solely on the wrong annotation is hazardous: a tool trusting the contract may miss the NPE.

### Linking Issue Relationships

```text
Root: contract/body mismatch in findName
  |
  +--> Finding A: contract violation in callee
  |
  +--> Finding B: NPE risk in caller
```

Keep both to test postconditions and call paths. This is **root-cause linking**, not deleting raw data.

## 15. False Positives Are Not Confirmed by Majority Vote

Suppose three tools report possible NPE and one tool stays silent. Possible reasons:

- Real NPE; the fourth tool lacks an appropriate rule.
- Three tools share an overly conservative library model.
- One tool retained the path condition and saw a guard ruling out the NPE.
- IDE/CI scanned three different source sets.

**"Three tools agree" is not a formal proof.** Tools may share compiler front-ends, annotations, or library assumptions. Likewise, "one tool stays silent" does not refute two other findings.

### Proper Verification Method

1. Take **one specific finding**; identify value/sink/conditions.
2. Build minimal CFG and path conditions.
3. Inspect contracts, aliases, and exception edges.
4. Reproduce with an input/test if the defect is observable.
5. Verify **scope and model sets** of each analyzer.
6. Only with evidence classify as true positive, false positive, or unknown.

**Silence** is not proof of safety either: a tool may have lacked classpath, timed out, or excluded the module.

## 16. Coordination Without Losing Specialized Analysis Paths

Some rules depend on:

- **Intraprocedural CFG:** a dereference after a null condition.
- **Interprocedural call graph:** caller passing data into helpers/libraries.
- **Heap and aliasing:** one method mutating an object read at another call site.
- **Exception flow:** stream opened before a throwing statement.
- **Taint analysis:** HTTP source to SQL/OS sink across layers.
- **Concurrency:** threads accessing shared state unsynchronized.

If one tool lacks an interprocedural framework model, having extra analyzers installed elsewhere does not magically fill its gap. **Effective coordination identifies which paths each tool sees**, preserving unique findings rather than merging for cosmetic neatness.

### Resource Leak and Exception Example

```java
static byte[] read(java.nio.file.Path path)
        throws java.io.IOException {
    java.io.InputStream in =
        java.nio.file.Files.newInputStream(path);
    return in.readAllBytes(); // Stream is not closed.
}
```

One tool may warn "resource leak"; another may warn "resource not closed on exceptional path". Both alerts may relate to **one ownership/lifecycle problem** yet describe two paths. Fixes with `try-with-resources` should be verified on **both normal and exception paths**.

## 17. Adding Checkers Can Increase Precision or Increase Noise

Coordinating multiple tools brings both benefits and costs:

| Benefit | Risk |
| --- | --- |
| Catches additional bug classes | Multiple issues for the same root cause |
| Source rules complement bytecode rules | False positives due to differing models |
| Bugs caught early in IDE | IDE and CI configs drift apart |
| Clear quality gates | Broad suppressions to force green gates |
| Extended framework/security coverage | Heavy scans, timeouts, incomplete reports |
| Independent signals verifying findings | Both tools sharing the same flawed assumption |

**Optimization is not just "minimizing warning count".** The goal is **lower cost to detect and fix real defects**, while raising coverage and reproducibility.

### How to Evaluate an Additional Tool

Instead of turning on all rules and counting issues, curate a **conclusive fixture/bug suite**:

- Real bug cases paired closely with safe cases.
- Cases matching the project's actual Java/JDK/frameworks.
- Cases distinguishing nullness, collections, streams, taint, or concurrency.
- Cases using realistic dependencies/generics/annotations.

Compare whether the new tool finds **issues uncovered by existing tools** or mostly duplicates alerts, and whether CI runtime stays acceptable.

## 18. A Standalone Java Lab to Test Multi-Tool Outputs

Create `JavaToolsCollaborationLab.java`. This file **compiles with a standard JDK**, intentionally includes an unsafe method with fixed counterparts, and needs no external libraries:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class JavaToolsCollaborationLab {
    private JavaToolsCollaborationLab() {}

    // Buggy path: Map.get can return null if id is absent.
    static int unsafeLength(Map<String, String> labels, String id) {
        return labels.get(id).length();
    }

    // Sample contract: missing id treated as empty string.
    static int safeLength(Map<String, String> labels, String id) {
        String value = labels.get(id);
        return value == null ? 0 : value.length();
    }

    // Alternate contract: missing id fails at boundary.
    static int strictLength(Map<String, String> labels, String id) {
        String value = Objects.requireNonNull(
            labels.get(id), "Missing label");
        return value.length();
    }

    static void demo() {
        Map<String, String> labels = new HashMap<>();
        labels.put("ok", "ready");

        System.out.println(safeLength(labels, "ok"));
        System.out.println(safeLength(labels, "missing"));
        System.out.println(strictLength(labels, "ok"));

        try {
            unsafeLength(labels, "missing");
        } catch (NullPointerException ex) {
            System.out.println("unsafe NPE reproduced");
        }

        try {
            strictLength(labels, "missing");
        } catch (NullPointerException ex) {
            System.out.println("strict boundary rejected missing label");
        }
    }

    public static void main(String[] args) {
        demo();
    }
}
```

Compile and run:

```bash
javac JavaToolsCollaborationLab.java
java JavaToolsCollaborationLab
```

Expected output:

```text
5
0
5
unsafe NPE reproduced
strict boundary rejected missing label
```

**Explanation:**

1. `unsafeLength` genuinely has an NPE-triggering input: a map lacking key `"missing"`.
2. `safeLength` has a postcondition avoiding NPE from a **null `Map.get` result** given valid map/arguments per assumptions; it can still throw NPE if `labels == null`, so contracts must state preconditions clearly.
3. `strictLength` deliberately throws NPE at the boundary when a key is absent. That is **fail-fast behavior**, not a claim that "all inputs are accepted".
4. Two checkers warning on `unsafeLength` may be grouped after verifying source/sink/counterexample; **do not assume every tool definitely reports it**.

This sample does not imply the program was scanned with SpotBugs/PMD/NullAway. To test a real tool, configure plugins and rulesets matching your project version.

## 19. Writing Tests Protecting Both Fixes and Finding Classification

With JUnit Jupiter (requiring appropriate dependency/test runner), create tests using lab methods. Place tests in the same package if methods remain package-private:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.Map;

final class JavaToolsCollaborationLabTest {
    @Test
    void normalKeyWorks() {
        assertEquals(5, JavaToolsCollaborationLab.safeLength(
            Map.of("ok", "ready"), "ok"));
    }

    @Test
    void missingKeyUsesZeroFallback() {
        assertEquals(0, JavaToolsCollaborationLab.safeLength(
            Map.of("ok", "ready"), "missing"));
    }

    @Test
    void unsafeVersionHasCounterexample() {
        assertThrows(NullPointerException.class,
            () -> JavaToolsCollaborationLab.unsafeLength(
                Map.of("ok", "ready"), "missing"));
    }

    @Test
    void strictVersionRejectsMissingKey() {
        assertThrows(NullPointerException.class,
            () -> JavaToolsCollaborationLab.strictLength(
                Map.of("ok", "ready"), "missing"));
    }
}
```

If the goal is **replacing `unsafeLength` with a fix** and removing the buggy method, the NPE-expecting test serves only as a **pre-fix MRE**, not a regression contract on the fixed method. Update tests to the **new contract expectations**, then re-scan with relevant analyzers.

### Testing Dedup Needs More Than Java Runtime Tests

A suite testing the report-normalization system also needs sample inputs covering:

- Two identical records (exact duplicate).
- Two tools with different rules pointing to the exact same NPE and counterexample.
- An NPE and a SQL injection on the same line.
- Two NPEs along two independent call paths.
- A finding shifted in line number yet sharing the same root cause.

Expectation: only cases with identical evidence are grouped; all child findings must **remain traceable**.

## 20. Coordinating Analyzers with Testing: Two Evidence Channels

Static analyzers flag paths **potentially buggy** without needing real input execution. Unit/integration tests verify **chosen execution states**. They complement each other:

| Evidence | Example | What Can Be Concluded |
| --- | --- | --- |
| Compiler diagnostic | Unchecked cast at a statement | Cast is not fully checked by the type system |
| Nullness checker finding | Dereference of maybe-null value | A risky path exists within the checker's model |
| Bytecode analyzer finding | Risky pattern in class file | Bytecode matches pattern per rule/model |
| Runtime unit test | `unsafeLength` throws NPE on missing key | Concrete counterexample exists |
| Integration test | Controller→service→repository handles input | Behavior of the exercised execution path |
| Formal/path proof | Dangerous path condition is UNSAT | Specific path is infeasible **under model and assumptions** |

Never substitute "multiple tools agree" for a **concrete counterexample or path proof** when deciding truth. Conversely, never treat a passing unit test as refuting an analyzer warning on an untested path.

## 21. Designing a Shared Finding Triage Board

A triage board can manage **one fix issue** linking multiple analyzer findings:

| Field | Purpose |
| --- | --- |
| Root cause key | Team-managed issue group identifier |
| Category | Nullness, resource, taint, type safety, concurrency... |
| Affected artifact | Module, class, method, and commit |
| Primary mechanism | E.g., nullable `Map.get` → dereference |
| Child findings | Tools, rule IDs, original locations, and reports |
| Evidence | CFG/traces, MREs, runtime tests, contracts |
| Verdict | True positive, false positive, unknown, accepted risk |
| Fix owner | Who is responsible for remediation |
| Fix/mitigation | Code edit, model update, test, exception record |
| Verification | Tool A/B re-scans and tests |
| State | Open, fixing, verified, reopened, etc. |

State labels are **workflow suggestions**, not built-in configuration of one specific tool. An issue tracker can store one parent issue with linked findings without building a new triage platform.

### Link Instead of Delete

```text
Work item: Java null dereference in Service.size
  |
  +--> Source analyzer finding (rule A)
  +--> Bytecode analyzer finding (rule B)
  +--> Regression test (missing key)
  +--> Fix commit
  +--> Re-scan results from both analyzers
```

Reviewers see **the root cause** and **evidence from each tool**. If one analyzer re-emits the finding in a later build, the issue can reopen with clear context.

## 22. Quality Gates: Avoid Double-Counting Without Missing Bugs

A pipeline may enforce:

1. **Compile/test must pass:** compile errors and failing unit tests are not treated as ordinary warnings.
2. **Security policy:** high-severity findings require rule-specific triage; never merge to dilute risk.
3. **Unique root cause tracking:** use for estimating fix workload, not replacing raw finding coverage.
4. **New issue policy:** block new issues per ruleset, with legacy baselines where permitted.
5. **Scan completion:** if a scanner crashes, times out, or lacks artifacts, never treat "0 findings" as pass.

### Pick Metrics Fitting the Goal

| Metric | Use For | Do Not Use For |
| --- | --- | --- |
| Raw findings per tool | Monitoring output/coverage per analyzer | Counting exact independent bugs |
| Unique root-cause work items | Planning fixes, avoiding double-counting | Proving zero vulnerabilities remain |
| Verified true positives | Assessing rule value | Claiming zero false negatives |
| False-positive rate on triaged sample | Tuning rules/configs | Extrapolating codebase-wide if sample is biased |
| Scan coverage/completion | Checking scope and report trustworthiness | Proving all execution paths modeled |
| Median time to triage/fix | Measuring workflow efficiency | Replacing severity/risk assessment |

A good dashboard **displays side by side** raw findings and grouped issues, with drill-down to source traces. Showing a single "total bugs" number after dedup often misleads.

## 23. Rule Ownership Policy: Which Tool Is the Primary Channel?

When the same rule class exists in two tools, teams can pick a **primary reporting channel** for an issue group—only after evaluating coverage.

Example principles:

- **Compiler correctness:** `javac` is a mandatory gate; never treat compile errors as optional.
- **Specific type/nullness contracts:** a fully deployed compile-time checker acts as early feedback.
- **Bytecode-specific patterns:** SpotBugs adds patterns uncovered by compiler checkers.
- **Source maintainability:** PMD/Checkstyle on selected rules, avoiding two identical style checks.
- **Security source-to-sink:** choose rules/models with sufficient framework/dependency coverage; keep independent findings.
- **Central dashboard:** aggregates status and links without automatically replacing specialized scanners.

These are **role-allocation suggestions**, not claims one tool always outperforms another. For specific rules, two tools complement each other sharply; dropping one tool merely over a few overlapping warnings can lose other regions.

### Do Not Suppress One Tool Just to Achieve a "Single Source of Truth"

If a compiler checker and SpotBugs both warn on an NPE, it is far better to **link results on the triage board**. Bulk-suppressing SpotBugs to leave only NullAway can drop NPEs from code **outside NullAway's scope**. A "single source of truth" should be the **issue management database**, not necessarily **only one tool allowed to warn**.

## 24. Common Pitfalls When Combining Source and Bytecode Reports

### Source Lines and Bytecode Lines Mismatch

The compiler generates bytecode line number tables mapping source→bytecode, and one statement can emit multiple instructions. Lambdas, default/bridge methods, synthetic helpers, and generated code can prevent 1-to-1 location matches.

### Unrecompiled Source

Source tools scan the new commit while bytecode scanners read cached artifacts from an older commit. Both reports look like the same PR yet examine **different programs**.

### Different Release Settings

`javac --release`, JDK toolchains, and bytecode versions can change APIs/class files; an analyzer unfamiliar with new features may skip code or hit parse errors.

### Missing Dependencies

One tool has a full classpath while the other cannot resolve base classes/annotations. Divergent results may stem from **unknown method targets**, not from the bug vanishing.

**Before deduplicating**, confirm both reports reference **the same commit, module/artifact, and corresponding compiler output**.

## 25. Maven Builds: Coordinating via Lifecycle Instead of Assumptions

In Maven, many tools integrate via **plugin goals** bound to appropriate lifecycle phases. Conceptual layout:

```text
validate
   -> configured source/style checks

compile
   -> javac, annotation processors, Error Prone/checkers if integrated

test
   -> unit tests / test classes

verify
   -> required configured analyzers and quality checks
```

Common command:

```bash
mvn verify
```

**Important:** `mvn verify` only runs goals/checkers **actually declared and bound** in the project's POM/profiles. It **does not run PMD, SpotBugs, NullAway, Error Prone, or Sonar by default**.

To verify, check:

- Plugin/version and execution phases.
- Effective POM, active profiles, and dependency scopes.
- Compiler plugin/toolchain and source/target/`--release`.
- Do tasks run on main sources, test sources, or both?
- Do scans receive exact output JARs, test data, generated sources, and annotation processor artifacts?

Never put unverified example version/plugin configs into production and claim checkers are active.

## 26. Gradle Builds: A DAG with Explicit Input Dependencies

Gradle provides a task graph enabling coordination:

```text
compileJava
    |
    +--> classes (compiled artifacts)
              |
              +--> bytecode analysis task (if plugin enabled)

source analysis task (if plugin enabled)
              |
              v
             check

test --------------------/
```

Exact tasks depend on **plugin/Gradle version**. `check` in a normal Java project usually depends on `test` and verification tasks registered by plugins; it **does not automatically run every tool mentioned in this lesson**.

Common diagnostic commands when a project has the Gradle wrapper:

```bash
./gradlew tasks
./gradlew check
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
```

On Windows, use `gradlew.bat` per environment/shell. With multi-project builds, you may need `:module:tasks` or `:module:check`. Dependency configuration names are not universal across all plugins/source sets.

### Avoiding Artifact Races in CI

A bytecode analyzer **must receive class files matching** the commit's compile. A source analyzer needing generated sources may need to wait for generation tasks. Wire proper task dependencies instead of running uncontrolled parallel tasks over incomplete outputs.

## 27. Coordinating IDE and CI: Ensuring Both Inspect the Same Code

IDEs help with early feedback; CI helps with controlled, auditable configuration. Their rule sets **do not always match**.

| Question | In IDE | In CI |
| --- | --- | --- |
| Which JDK? | Project SDK / language level | Runner JDK/toolchain |
| Which classpath? | Project import, module dependencies | Resolved build configuration |
| Which rules? | Enabled inspections and plugins | Repo-pinned analyzer versions/configs |
| Which sources? | Open files/IDE indexing | Main/test/generated/excluded paths |
| Where are reports? | Inline warnings | Artifacts/quality gates |
| Which suppressions work? | IDE-specific directives may apply | CLI/bytecode analyzers may ignore them |

### An Operational Rule

**Never treat an IDE-only warning as proof CI checked that rule.** And never treat an empty CI run as proving the IDE wrong; both may scan different scopes. When findings mismatch, collect tool versions, flags, classpaths, and artifact origins before merging or suppressing.

## 28. A Tiered CI Pipeline to Reduce Slow Feedback

You do not have to run every heavy analyzer on every keystroke:

```text
Developer local / IDE:
  - Syntax/compiler-type diagnostics
  - Selected fast source rules

Pull request CI:
  - Full compilation and tests
  - Compiler-integrated checkers
  - Source/bytecode analyzers on relevant modules
  - Triage/dedup report with original links

Main branch / scheduled full scan:
  - Broader dependency/framework/security analysis
  - Historical/baseline comparison
  - Review false positives and coverage gaps
```

This is a **sample strategy**, adaptable to each tool's cost and incremental capability. For high-security projects, security gates may need to run **on PRs** instead of waiting for schedules. Never use a fast pipeline to drop critical rules without compensating controls.

### "Scan Pass" Conditions Are More Than Zero Count

```text
scanPass =
    scanStarted
    && scanCompleted
    && expectedModulesAnalyzed
    && requiredRulesEnabled
    && gateCriteriaSatisfied
```

This is **simulated policy logic**, not deployed build script code. If an analyzer times out or misses outputs, status must be **INCOMPLETE/FAILED**, never replaced with 0 findings.

## 29. Complementing Scope Instead of Duplicating Style Rules

Valuable complementary areas typically include:

1. **Nullness/contracts:** dedicated checkers on packages using team-adopted standard annotations.
2. **Bytecode patterns:** detectors on compiled artifacts, including code generated from selected sources.
3. **Resources/exceptions:** open/close and exceptional exits, where rules/models support them.
4. **Security taint:** HTTP/untrusted sources → SQL/process/file/network sinks across layers and matching framework models.
5. **API misuse:** library misuse patterns covered by dedicated rules.
6. **Style/maintainability:** naming, complexity, duplication under explicit policy.
7. **Build/JDK compatibility:** compiler/classfile/linkage issues that simple source rules cannot replace.

### Removing Pointless Overlap Requires Conditions

If PMD and Checkstyle check the same simple formatting rule over equivalent scope, a team may pick one primary channel to **cut noise**. Before disabling a rule:

- Verify semantics and exceptions of both rules truly match.
- Compare positive/negative cases.
- Verify main/test/generated scopes.
- Check whether suppressions and quality gates are affected.
- Record the decision to prevent re-enabling overlap during upgrades.

**For security/correctness**, the evidence bar for disabling a rule should be higher than for dropping duplicate formatting checks.

## 30. Generated Code and Dependencies: A Frequent Source of False Duplicates

Tools may inspect:

- Developer-written source.
- Annotation-processor-generated source.
- Compiled bytecode including generated classes.
- Parts of dependency JARs.

A finding inside a generated mapper may report on the generated file while another warns at the method calling the mapper. They may relate, yet should not auto-dedup merely due to different files.

Questions to answer:

1. Is generated code within the scope the team is permitted to edit?
2. Should rules apply to generated code or only hand-written source? Policy must be transparent.
3. If generated code is excluded, will tools **lose taint/heap paths** needed to spot bugs in main source?
4. Do source and bytecode use **the same generator/annotation processor version**?
5. Does an issue originate in the generator template or caller usage?

Never assume "all generated code is safe" or "all generated code should be skipped". Custom models and finding-type ownership strategies may be needed.

## 31. Avoid Suppressing to Reduce Duplicates When Linking Works

Suppression is a mechanism to **hide diagnostics**, not a tool for **merging tickets**. When two analyzers report the same bug:

- Keep findings to verify each rule and detect regressions.
- Create one shared work item linking the findings.
- Fix the code/root cause and re-run both tools.
- If one finding is a false positive, record separate evidence for that tool/rule.

**Do not:** sprinkle `@SuppressWarnings("all")` or broad comments to shrink issue counts. Notably, a compiler suppression may not affect bytecode tools, or worse, mask other compiler diagnostics added later.

### Suppress Only Under an Explicit Exception Process

A sound suppression requires:

1. Exact tool/rule ID for the version.
2. Evidence the finding is a false positive or approved exception.
3. Narrowest scope supported by the tool.
4. Comment/issue stating the invariant and owner.
5. Tests and re-scans showing other findings remain visible.
6. Review conditions upon code/dependency/analyzer changes.

**Deduplicating in a triage board** and **suppressing in code** are two completely different activities.

## 32. Security Scenario: One SQL Bug Can Have Multiple Traces

Suppose:

```java
// Illustrative code vulnerable to SQL injection; do not use in practice.
static java.sql.ResultSet lookup(
        java.sql.Statement statement, String userName)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = '"
        + userName + "'";
    return statement.executeQuery(sql);
}
```

One taint analyzer may report HTTP sources from two different endpoints flowing into `lookup`, while a second analyzer reports only the single SQL sink. There are at least two perspectives:

- **One sink/root cause:** `lookup` concatenates untrusted input into SQL syntax.
- **Two attack paths:** two HTTP entry points may expose risk under different permissions/contexts.

One work item can fix the sink with `PreparedStatement`, yet still **preserve both traces** to verify both entry points and authorization after fixing. Never collapse paths away simply because "same SQL query".

### API-Based Fix

```java
static void lookupSafely(
        java.sql.Connection connection, String userName)
        throws java.sql.SQLException {
    try (java.sql.PreparedStatement ps =
             connection.prepareStatement(
                 "SELECT id FROM users WHERE name = ?")) {
        ps.setString(1, userName);
        try (java.sql.ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                System.out.println(rs.getLong(1));
            }
        }
    }
}
```

This measure protects **bound SQL data values**; it does not prove data access permissions, schema safety, or all other queries. After fixing, re-run SQL-sink-detecting tools and test linked entry points.

## 33. Nullness and Generics Scenario: Same Method Is Not Same Bug

```java
@SuppressWarnings("unchecked")
static java.util.List<String> castAndUse(
        Object raw, String name) {
    java.util.List<String> values =
        (java.util.List<String>) raw;
    values.add(name.trim());
    return values;
}
```

In this example:

- **Unchecked cast:** not guaranteed all collection elements have type `String`. Risk of wrong-typed data appearing when reading the list.
- **Nullness:** if `name == null`, `name.trim()` throws NPE.
- **Mutability:** if `raw` is unmodifiable, `add` can throw `UnsupportedOperationException` (implementation-dependent).

All three properties coexist. A `@SuppressWarnings("unchecked")` annotation affects only warnings tied to that key per tool; it neither makes `name` non-null nor ensures list mutability. **Never merge findings by method while discarding violation type information.**

### Fix Direction

API design should accept types with clear contracts, separate validation from mutation, and avoid forcing an arbitrary `Object` into `List<String>` when generic typed APIs work. If legacy interop is unavoidable, constrain unchecked casts, validate data appropriately, and record evidence.

## 34. Documenting Tool Coordination Decisions

Every project should maintain a realistic configuration table:

| Field | Information to Record |
| --- | --- |
| Tool/version | Exact plugin/analyzer name and pinned version |
| Primary purpose | Compiler, nullness, bytecode bugs, source rules, security... |
| Modules/source sets | Main/test/generated and exclusions |
| Inputs | JDK, classpath, module path, bytecode artifacts |
| Rules/profile | Rule IDs/checker selections, severities, and disabled rules |
| Output | Report format, SARIF support/adapter, artifact location |
| CI task | Goal/task actually invoking the analyzer |
| Gate behavior | Fail/warn/incomplete semantics |
| Suppression policy | Valid syntax and review requirements |
| Dedup policy | How root causes are linked while retaining raw findings |
| Ownership | Which team triages/fixes and SLA |

If version or tool command details are unavailable, **record unknown**; never invent task/rule names. Most importantly: this table must reflect the **actually executed build**, not merely intentions.

## 35. Triage Workflow for a Group of Alerts

### Step 1 — Collect Valid Reports

Ingest findings only from **completed** scans. Attach commit, module, JDK, classpath, ruleset, and tool version.

### Step 2 — Classify Rules by Property

Group nullness, type safety, resource, security taint, concurrency, API misuse, and maintainability into **conceptual buckets**. Never use generic category names for automatic dedup.

### Step 3 — Select Candidate Pairs

Find findings near the same class/method/source–sink or same object/field. Never conclude duplicate solely from sharing a line.

### Step 4 — Inspect Root Causes

Check CFGs, path conditions, method summaries, alias/heap, and assumptions. Create MREs and tests if needed.

### Step 5 — Record Relationships

Label exact duplicate, same root cause, related but distinct, or unknown. Retain original reports and assignees.

### Step 6 — Fix and Add Regressions

Prefer fixing code/contracts. For security bugs, verify mechanisms at both sinks and entry points. For nullness, verify caller/callee contracts.

### Step 7 — Re-Scan Each Tool

A work item is resolved only with suitable evidence: tests and all related findings addressed or explained. If a scanner did not run, status is incomplete, not "pass".

### Step 8 — Track New Issues vs. Legacy Debt

Baseline if required by policy while keeping issue ownership. Any finding re-emerging after a dependency upgrade must be re-investigated instead of auto-suppressed under old labels.

## 36. Practice Exercises

### Exercise A — Design a Coverage Matrix

Suppose a Java project has issue groups: unchecked casts, null dereferences, resource leaks, SQL injection, style/naming, and framework callbacks. Using tables from sections 3/4:

1. Propose the primary analyzer group for each need.
2. List **limits** of each group.
3. Name one area where two tools complement each other.
4. Name one area where two style rules truly overlap and one channel can be chosen.

**Requirement:** do not claim specific rules are supported in every version; if data is missing, state what must be verified.

### Exercise B — Truly a Duplicate?

Two findings:

```text
A: possible NPE at value.length()
B: nullable dereference at value.length()
```

Both occur on the same `Map.get(id)`. List evidence required to group under one root cause, and a case where two similar-looking findings demand two different fixes.

### Exercise C — Two Rules on One Line

With `statement.executeQuery(prefix + input.trim())`, distinguish NPE from SQL injection. Why does `(file,line)` dedup lose information? Write two appropriate tests or evidence forms.

### Exercise D — Callee and Caller

A method carries a false `@NonNull` annotation; a caller trusts the contract and dereferences. Do:

1. Diagram the relationship between contract violation and runtime NPE.
2. Pick the root cause per business contract.
3. Describe whether one or two work items should be opened.
4. State why both child findings must be retained even if managed under one issue.

### Exercise E — Report Normalization

Propose a schema to ingest findings from a source analyzer and a bytecode analyzer. Require tool/version, rule ID, module, class/method, location, trace, scope, and original report link. State one scenario where two same-format reports **must not be merged**.

### Exercise F — Java Lab and Test Suite

With `JavaToolsCollaborationLab`:

1. Predict outputs before running.
2. Explain why `unsafeLength` throws NPE on missing keys.
3. Compare contracts of `safeLength` and `strictLength`.
4. Write tests for present key, missing key, and `labels == null`.
5. If an analyzer reports no NPE, list rule/scope questions to verify before concluding.

### Exercise G — Designing CI

Given a Maven or Gradle project:

1. Specify which artifacts compiler, tests, source rules, and bytecode analyzers should receive.
2. State conditions for **incomplete** analysis.
3. Design two tiers—fast PR vs. periodic full scan—without dropping security requirements.
4. Explain how to keep tool/versions and reports so findings remain traceable after refactors.

### Exercise H — Avoiding Suppression for Duplicates

A developer proposes turning off all SpotBugs nullness rules because another checker is enabled. Counter using **annotation scope**, **bytecode dependencies**, **source-set configs**, and **possible false negatives**. Design an issue-grouping solution instead of bulk suppression.

### Exercise I — Measuring Effectiveness

A project has 120 raw findings triaged into 75 root-cause groups; 15 groups are verified false positives, 10 groups are unknown.

1. Is the raw finding total the number of real bugs? Why?
2. Can we claim 60 real bugs from `75−15`?
3. Name another verdict or evidence needed before calculating true-positive rate.
4. Propose two metrics that both reduce noise and protect coverage.

**Hint:** because 10 groups remain unknown and others may still be untriaged, you cannot deduce true positives by simple subtraction. These numbers are **hypothetical exercise data**, not results from a real project.

### Completion Criteria

| Competency | Completed When |
| --- | --- |
| Tool role assignment | Clearly matches source/compile/bytecode/security/style to needs |
| Accurate scope reading | Never confuses modules/JDK/classpath with finding counts |
| Duplicate classification | Separates same-line, same-root-cause, and independent bugs |
| Preserving evidence | Every child finding retains provenance and trace |
| Fix verification | Includes tests + re-scans across relevant analyzers |
| Suppression governance | No broad suppressions just to shrink issue counts |
| CI design | Tracks completed/incomplete scans and matching artifacts |
| Reporting | Separates raw findings, unique work items, and uncertainty |

## 37. Pitfalls to Avoid

1. **"Installing more analyzers automatically makes code safer."** Only adds value when tools run on right scope and findings are addressed.
2. **"One tool catches all Java bug classes."** Scopes and models differ.
3. **"Same file/same line means duplicate."** Multiple independent properties can coexist.
4. **"Different lines mean different bugs."** Caller/callee can share one root cause.
5. **"Same severity means same rule."** Severity is priority, not identity.
6. **"Same SARIF format automatically dedups accurately."** Format does not resolve semantics.
7. **"Two tools warning guarantees true positive."** Both can share a flawed model.
8. **"One tool silent means the other is false positive."** Scopes/rules may not be equivalent.
9. **"Fixing one method closes all findings in the class."** Re-scan and verify.
10. **"Disabling a tool with overlapping rules loses nothing."** The tool may cover other cases.
11. **"Compile-time checkers automatically inspect uncompiled code."** Requires right integration and annotated scope.
12. **"SpotBugs automatically traces all HTTP paths through Spring."** Depends on rules/models and classpath.
13. **"Clean Checkstyle means NPEs cannot happen."** Style does not prove runtime safety.
14. **"Scanner didn't run and showed 0 issues, so gate is green."** Incomplete must be a distinct status.
15. **"Importing a report twice means two distinct bugs."** Provenance is needed to remove duplicate ingestion.
16. **"Generic source line numbers are durable identifiers."** Refactors and compilers shift lines.
17. **"Suppression is a good way to remove duplicates."** Link findings in issue management instead.
18. **"Skipping generated code is always safe."** Important methods and dataflow paths may be lost.
19. **"Compile classpath equals runtime dependency graph."** The two sets can differ.
20. **"Counting unique issues alone measures security."** Keep coverage, severity, paths, and uncertainty.
21. **"One passing test refutes every warning."** Tests only exercise executed inputs.
22. **"Tool upgrades never affect dedup."** Rule IDs, models, and fingerprints can change.
23. **"Green quality gate proves no issues remain."** Gates are policies over specific rules in defined scope.

## 38. End-of-Lesson Self-Check Questions

1. Why does combining multiple tools not yield exponentially stronger assurance?
2. What kinds of information do `javac`, Error Prone, NullAway, PMD, SpotBugs, and Checkstyle typically work on?
3. Why can a source tool and a bytecode tool observe different phenomena?
4. Which fields belong in a coverage matrix beyond "supports rule"?
5. How do the four finding relationships in section 6 differ?
6. Why is `(file,line)` not a reliable dedup key?
7. A SARIF field can help identify findings; what does SARIF not guarantee by itself?
8. What original-finding metadata must be preserved during normalization?
9. When should one work item with two child findings be created?
10. When must two findings on the same line remain two independent tasks?
11. If two tools report possible NPE, what evidence confirms a true positive?
12. Why does a warning disappearing after fixing classpath not prove the root cause was fixed?
13. How can missing annotated packages or generated code cause false negatives?
14. Why must raw findings and unique work items be displayed separately?
15. How should a security taint finding from two HTTP entry points to one SQL sink be grouped without losing traces?
16. Does `mvn verify` run all Java analyzers by default? Explain.
17. What does `./gradlew check` mean, and why inspect the actual task graph?
18. Why must source analyzer and bytecode scanner outputs come from matching commits/artifacts?
19. When is disabling an overlapping style rule more reasonable than disabling an overlapping security rule?
20. Why should suppression never be the first step of deduplication?
21. How must a quality gate separate scan completion conditions from finding counts?
22. If an added tool produces 40 extra findings yet only 2 new root causes, how do you weigh benefit vs. cost?
23. After fixing a root cause, if one analyzer still warns, what possibilities should you investigate?
24. How do you design a test suite for **dedup logic itself**, not merely Java code?

**Takeaway:** **Coordinating Java tools** pays off when each tool contributes a verified perspective—compiler/types, source/AST, bytecode/JVM, nullness contracts, taint/security, style, and CI governance. **Reducing duplicate diagnostics** must happen at the **root-cause and data-path** level, not by deleting same-line findings, disabling rules en masse, or hiding bugs with suppressions. Preserve original reports, map evidence, link shared root-cause findings under one fix task, keep independent bugs separate, and **fix code + test + re-scan each analyzer**. Every conclusion must state scope, JDK, classpath, versions, and scan status—because a dashboard with fewer warnings only matters when **observation coverage and evidence quality have not been narrowed**.
