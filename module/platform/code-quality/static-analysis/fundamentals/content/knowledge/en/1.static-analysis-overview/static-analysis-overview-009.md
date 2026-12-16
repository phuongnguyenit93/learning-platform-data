# Learning Roadmap from Small Java Examples to Evaluating Results in a Project

## 1. Destination of the Roadmap

Static analysis is the process of inspecting source code or bytecode **without running the program on concrete input scenarios**. A static analysis tool can detect familiar bug patterns, trace control flow and data flow, check coding conventions, or warn about security risks. However, tool output is a **signal requiring verification in context**, neither a verdict that every warning is a real bug nor proof that the code is safe when zero warnings appear.

Within **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, this roadmap takes learners from a few easy-to-follow Java methods to reading tool outputs, handling false positives, integrating analysis into IDE/build/CI, and measuring effectiveness across a multi-developer project. Core topics to master include source and bytecode analysis, control flow, data flow, abstract interpretation, bug-detection rules, and security risks.

After completing it, you should be able to do four things independently:

1. Explain **which path in code** makes a warning potentially true, along with evidence or verification steps.
2. Distinguish warnings about correctness, security, maintainability, and coding conventions; understand each tool's limits.
3. Fix a sample bug, evaluate an uncertain warning, and document a justified triage decision.
4. Establish a repeatable project analysis workflow: same configuration, same inputs, clear ownership, tracking new warnings and quality trends.

## 2. Learning Map: From One File to Team Workflow

| Stage | Hands-On Task | Verifiable Deliverable |
| --- | --- | --- |
| 1. Inspect by eye and run tests | Read a small Java class, predict bugs on boundary inputs | List of fault-inducing paths and test run results |
| 2. Read static analysis output | Run one or two appropriate tools, map each warning back to code | Table of warnings with location, rule, and explanation |
| 3. Understand detection mechanics | Draw control branches, track null/value states, identify untrusted data sources | Diagram or argument explaining a warning |
| 4. Fix and triage warnings | Fix real bugs; classify false positives, accepted risks, and unverified items | Fixes with tests, justified decisions |
| 5. Scale to a project | Pick rule set, capture baseline, assign triage, compare scans | Baseline report and delta report |
| 6. Integrate feedback loop | Run in IDE, build, and CI; set sensible thresholds for new code | Repeatable workflow and clear completion criteria |

You can work through one stage per practice session or combine several depending on your Java background. The key is to **scale up only after you can explain results on small examples**.

## 3. Stage 1 — Start With a Buggy Java Class

Create `StaticAnalysisLab.java`:

```java
public final class StaticAnalysisLab {
    private StaticAnalysisLab() {}

    static boolean isHighPriority(String level) {
        return level == "HIGH";
    }

    static String normalizeName(String name) {
        if (name == null) {
            return name.trim();
        }
        return name.trim();
    }

    static int average(int[] scores) {
        int total = 0;
        for (int score : scores) {
            total += score;
        }
        return total / scores.length;
    }

    public static void main(String[] args) {
        System.out.println(isHighPriority(new String("HIGH")));
        // Uncomment one line at a time to observe exceptions:
        // System.out.println(normalizeName(null));
        // System.out.println(average(new int[0]));
    }
}
```

With the JDK installed, run:

```bash
javac StaticAnalysisLab.java
java StaticAnalysisLab
```

The first output is `false`: the `==` operator compares **object identity** of two `String` instances rather than content. Creating the object with `new String("HIGH")` makes the flaw easy to observe. Uncomment and test the remaining calls individually: `normalizeName(null)` throws `NullPointerException`; `average(new int[0])` throws `ArithmeticException` due to division by 0.

| Location | Fault-Inducing Path/Condition | Issue to Evaluate | What Might a Tool Report? |
| --- | --- | --- | --- |
| `level == "HIGH"` | Distinct `String` objects with identical content | Reference comparison instead of content | Rule for comparing `String` with `==` |
| `name.trim()` inside `name == null` branch | Branch already established `name` is `null` | Dereference guaranteed to throw NPE if branch executes | Null dereference / nullness |
| `total / scores.length` | `scores.length == 0` | Division by 0; empty array unhandled | May be warned depending on tool reasoning capability |
| `total += score` | Sum exceeds `int` range | Integer overflow corrupting the average | May go undetected by enabled rules |

**Key exercise:** Before opening any tool, write down the input triggering each bug, its impact, expected priority, and rationale. When comparing against scan reports, do not assume every tool detects all four cases: each tool has different rules and analysis depth. Any missed issue also helps you recognize **false negatives** (real issues omitted).

## 4. Stage 2 — Run Tools and Know Which Kind of Output You Are Reading

In the Java ecosystem, start with a few tools that have clear roles:

| Tool | Primary Observation Focus | Appropriate Use in the Roadmap |
| --- | --- | --- |
| **Checkstyle** | Coding conventions, naming, structure, Javadoc, and syntax rules | Helps teams standardize style; do not treat style warnings as runtime bug proof |
| **PMD** | Source-level rules, error-prone patterns, complexity, maintainability; capabilities depend on enabled rules | Practice spotting redundant or hard-to-maintain code |
| **SpotBugs** | Java bytecode analysis, bug patterns, and some data-flow reasoning | Prioritize testing on the `String` and null issues in the example |
| **Error Prone** | Compile-time bug checks integrated into `javac` | Useful when wanting feedback right at compile time |
| **SonarQube/SonarCloud** | Aggregates rule issues, metrics, and project quality gates | Use when scaling to team workflows and tracking new code |

Choose the tool based on the question you want to answer. For instance, Checkstyle fits "does code follow conventions?", whereas SpotBugs fits "does bytecode contain dangerous bug patterns?". Do not compare raw warning counts between two tools to conclude which tool is "better."

In a Maven project **already configured with SpotBugs Maven Plugin**, you can run:

```bash
mvn -B -ntp compile
mvn -B -ntp spotbugs:spotbugs
mvn -B -ntp spotbugs:check
```

The first command generates bytecode for analysis. The `spotbugs` goal generates results; `check` can fail the build when defects are found per plugin configuration. If the plugin is not in the project yet, add it and **pin a plugin version compatible with the team's JDK/build** before practicing. In the IDE, you can use corresponding plugins/inspections to view issues right in code; IDE and CI results are directly comparable only when using the same versions, rule sets, and analysis scope.

When reading a warning, always locate all of the following fields (field names vary across tools):

- **Location and path:** file, class, method, line, and relevant branches.
- **Rule:** identifier/rule ID and rule description; separate the tool's message from the analyst's bug description.
- **Severity and confidence:** helps prioritize review; ratings depend on configuration and do not replace real impact assessment.
- **Trigger conditions and impact:** which inputs lead to failure, and whether failure is exposed or blocked by constraints?
- **Remediation and evidence:** how to fix, and whether a test or proof path exists.

An illustrative warning line might read: `isHighPriority: String comparison using ==`. This is only an **illustrative summary**, not verbatim output or a guarantee of a rule ID in any specific tool version.

## 5. Stage 3 — Explain Why a Tool Can Infer Bugs

### 5.1. Control Flow: Which Branches Can Execute?

A *Control-flow graph* (CFG) represents code blocks and control-transfer edges. For `normalizeName`, there are two branches after the check:

```text
          name == null?
           /       \
         True      False
          |         |
   name is null   name is non-null
          |         |
     name.trim()  name.trim()
       (NPE)      (null-safe)
```

Checking for null **does not automatically make code safe**; what matters is data state on each branch. On the true branch, calling `trim()` is a guaranteed error if reached. On the false branch, `trim()` is null-safe, though business constraints may still apply.

### 5.2. Data Flow: How Do Values Change?

*Data-flow analysis* tracks facts about variables across assignments, conditions, and function calls. A simple null analysis may use an abstract domain:

```text
NULL         : definitely null
NON_NULL     : definitely non-null
MAYBE_NULL   : may be null or non-null
```

At the entry of `normalizeName`, if parameter contracts are unknown, `name` may carry state `MAYBE_NULL`. After `if (name == null)`, the true branch narrows to `NULL`, and the false branch narrows to `NON_NULL`. This is an example of **abstract interpretation**: the tool uses a compact state model instead of trying every possible `String` value.

For `average`, the fact that `scores.length` can be 0 creates risk at division. Some analyzers lack enough context to establish this condition, while humans or boundary tests easily reproduce it. Results also depend on interprocedural analysis, library models, analysis depth, and configuration.

### 5.3. From Untrusted Data to Security Risks

Security data-flow analysis typically focuses on **source → propagation → sink**:

```text
External input (source)
           |
   Concatenation/transformation
           |
   Sensitive call (sink)
```

For example, concatenating user input directly into a SQL string and executing it is a SQL injection risk pattern. You must inspect how data actually reaches the SQL statement, whether parameterized queries are used, and whether the data source is trusted. The right fix is using `PreparedStatement` with bound parameters, rather than filtering only a few input characters. A "tainted data flow exists" warning still needs verification; meanwhile, zero tool warnings **do not prove** all paths are safe.

Cases passing through reflection, generated code, polymorphic calls, unmodeled libraries, or external business constraints are harder to reason about. That is why both **false positives** (warnings where real context has no defect) and **false negatives** occur.

## 6. Stage 4 — Fix Bugs, Verify, and Handle False Positives

After explaining the sample bugs, the Java class can be fixed as follows:

```java
import java.util.Objects;

public final class StaticAnalysisLab {
    private StaticAnalysisLab() {}

    static boolean isHighPriority(String level) {
        return "HIGH".equals(level);
    }

    static String normalizeName(String name) {
        return Objects.requireNonNull(name, "name").trim();
    }

    static int average(int[] scores) {
        Objects.requireNonNull(scores, "scores");
        if (scores.length == 0) {
            throw new IllegalArgumentException("scores must not be empty");
        }

        long total = 0L;
        for (int score : scores) {
            total += score;
        }
        return (int) (total / scores.length);
    }
}
```

Key points in the fix:

- `"HIGH".equals(level)` compares content while returning `false` if `level == null`.
- `Objects.requireNonNull` makes the **input contract explicit**: `null` is rejected immediately. If business logic wants to accept null, choose another behavior (e.g., a default value) rather than mechanically using `requireNonNull`.
- Empty arrays are rejected with a meaningful exception rather than failing accidentally at division. Using `long` for the sum avoids `int` overflow when summing many scores; the average of `int` values still fits in `int`.
- Every fix needs tests matching the **real contract**, including `null`, empty, large values, and happy paths.

To evaluate each warning, follow this process:

1. **Reproduce or prove the path:** construct a test input, read conditions, inspect callers and API contracts. Even if not yet executed, have a concrete argument.
2. **Assess impact:** wrong result, crash, data leak, attack risk, or just convention? Is it reachable from real inputs?
3. **Choose a verdict:** `true positive`, `false positive`, `accepted risk` (real risk approved via process), or `needs investigation`. Never lump "not understood yet" into false positive.
4. **Record evidence:** path, inputs, tests, fixing pull request, or specific exclusion rationale. If suppressing a rule, restrict scope and record owner/reason.
5. **Re-scan with the same configuration:** ensure the warning is properly addressed and introduces no related bugs.

Example of a **potential false positive**: a project has a custom helper `validateName(name)` guaranteed to return normally only when `name != null`; a tool that does not analyze across that helper may still flag `name.length()` for NPE risk. To conclude false positive, you must **actually read the implementation and exit branches** of `validateName`; the function name "validate" alone is not proof.

A short tracking template:

| Field | Example Entry |
| --- | --- |
| ID/location | `SA-014` — `OrderService.java:87` |
| Rule | Possible null dereference |
| Status | Needs investigation |
| Current evidence | Value checked in a helper; not all helper branches verified yet |
| Next action | Read helper and add null test; assignee: module owner |

The ID and location in the table are illustrative data, not a real warning from any project.

## 7. Stage 5 — Scaling from Examples to a Real Java Project

When moving to a real project, avoid enabling every rule and forcing the team to triage hundreds of warnings immediately. Establish a **baseline**, triage categories, priority scope, and meaningful comparisons.

### Step 1. Lock Scope and Analysis Conditions

Record the scanned commit, JDK, tool version, rule set version, whether modules, test code, and generated code are in scope, and the exact command run. For bytecode analysis like SpotBugs, the build must produce corresponding classes before scanning. If rule sets or scopes change between two measurements, note it explicitly because warning counts can rise/drop **solely due to configuration changes**.

### Step 2. Create a Baseline and Pick the First Warning Group

Scan the main branch at a fixed commit, archive the report, and summarize by **severity, rule, module, and verification status**. Start with clear-impact bugs like null dereferences with real paths, wrong comparisons, unsafe resource usage, or dangerous data flows. For security, prioritize verifying input sources, reachability to sinks, and existing defenses; do not rank solely by rule name.

### Step 3. Assign Ownership and Triage on Changes

Each priority warning needs an owner and a clear decision. When modifying a piece of code, the team also reviews related warnings in that code. Remaining legacy warnings are tracked as a prioritized backlog. This workflow prevents historical warnings from blinding the team to newly introduced issues.

### Step 4. Measure Results Using Multiple Metrics

| Metric | How to Read It | Notes |
| --- | --- | --- |
| Open warnings | Unresolved warnings under the same scope and rule set | Not synonymous with real bug count |
| New warnings | Warnings appearing relative to baseline/reference commit | Should be the focus of quality gates |
| Resolved warnings | Warnings eliminated by fixes or verified decisions | Separate bug fixes from suppressions |
| Verified true-positive rate | True positives / (true positives + false positives) in the **triaged sample** | Do not extrapolate mechanically to the whole project; exclude `needs investigation` from denominator |
| Triage/fix time | From detection to verdict or fix | Helps locate bottlenecks in workflow |
| Escaped defects | Bugs found by tests, review, or incidents missed by static analysis | Used to refine rule sets and tool combinations |

**Hypothetical** example: after a scan with the same configuration, 100 warnings are open. The team fixes or legitimately resolves 18 legacy warnings while 3 new warnings appear, leaving `100 - 18 + 3 = 85` open warnings. Among 20 investigated warnings, 13 are true positives, 5 are false positives, and 2 need clarification: the true-positive rate **across the 18 concluded cases** is `13 / (13 + 5) ≈ 72.2%`. This measures the **reviewed sample**, not absolute tool accuracy.

### Step 5. Combine Tools With Other Verification Sources

Code review clarifies business contracts; unit/integration tests observe runtime behavior; static analysis checks many paths and bug patterns consistently. For libraries with disclosed vulnerabilities, add dependency checking (Software Composition Analysis, SCA); dependency checking and application-code vulnerability scanning are two distinct scopes. Never treat a "0 warnings" scan as certification that the application is bug-free.

## 8. Stage 6 — Integrating Results Into IDE, Build, and CI

An effective feedback loop has three touchpoints:

| Touchpoint | Purpose | Desired Feedback |
| --- | --- | --- |
| **IDE** | Early detection while editing methods | Easy-to-navigate location, fix suggestions, appropriate rules |
| **Local build** | Verify before sending changes | Standardized command, reproducible like CI |
| **CI / pull request** | Protect shared branches, provide audit trail | Archived report, sufficiently severe issues on new code fail the pipeline |

For example, in a Maven project with a pinned plugin version, you can configure the `spotbugs` and `check` goals in the `verify` phase:

```xml
<plugin>
    <groupId>com.github.spotbugs</groupId>
    <artifactId>spotbugs-maven-plugin</artifactId>
    <!-- Declare this property in pom.xml using your team's chosen version. -->
    <version>${spotbugs.plugin.version}</version>
    <executions>
        <execution>
            <phase>verify</phase>
            <goals>
                <goal>spotbugs</goal>
                <goal>check</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Place this XML **inside `<build><plugins>` of `pom.xml`**, and declare property `spotbugs.plugin.version` with an actual compatible version. This is an integration structure example, not a standalone runnable configuration without filling in the property. Once the plugin is configured, the standard command for build/CI is:

```bash
mvn -B -ntp clean verify
```

The `verify` phase runs goals bound to the lifecycle. To block **only new warnings** rather than all legacy warnings, the team must add baseline/differential analysis or quality-gate mechanisms from their platform; adding `spotbugs:check` alone **does not mean by default** it checks only new code. Also specify how the pipeline stores reports, annotates locations on pull requests, and handles technical scan failures.

A progressive quality rollout can follow this order:

1. **Observation phase:** automated scanning, displaying and archiving reports; not yet blocking merges, measuring warning volume and quality.
2. **New-code gating phase:** block new warnings in categories with agreed impact and confidence; provide a documented exception request flow.
3. **Legacy-debt paydown phase:** set module-level baseline reduction targets, prioritizing verified bugs; re-verify after rule/version updates.

For warnings with high security exploitability or proven critical bugs, teams may enforce blocking earlier. Policy must state **blocking criteria, exception authority, how evidence is viewed, and owners**. Warning count must never become the sole target driving people to suppress alerts just to hit numbers.

## 9. Capstone Practice and Completion Criteria

Build a mini-project containing the Stage 1 Java class, Stage 4 fixes, and a small Java module that already has tests. Submit **a short report** covering:

1. **Pre-scan predictions:** at least three issues from the example, triggering inputs, and impacts.
2. **Tool output:** tool name/version, JDK, command run, rule set, scanned commit or code version, screenshots or exports of relevant warnings.
3. **Mechanism explanation:** at least one CFG branch and one data-flow state (such as `NULL` in the `name == null` branch).
4. **Remediation:** one bug fix with tests or before/after reproduction steps; one triaged warning with evidence. If no false positive occurs, pick a warning needing investigation rather than inventing a false positive.
5. **Project scaling:** one saved baseline, severity breakdown, comparison table of two scans using the same configuration, and proposed quality gate and owners.

Self-evaluate using this rubric:

| Criterion | Achieved When |
| --- | --- |
| Understand Java behavior | Accurately explains `==` on `String`, NPE branch, and division-by-0 condition |
| Understand tool limits | Distinguishes scan findings from verified real bugs; identifies one false-negative risk |
| Analyze warnings | Provides path, trigger condition, and impact; does not rely solely on severity |
| Verified bug fixes | Tests or experiments prove before/after behavior matches contract |
| Project evaluation | Has baseline, reproducible config, new-warning tracking, and clear triage policy |

## 10. Pitfalls to Avoid When Learning and Rolling Out

- **Trusting raw counts:** 20 style warnings do not necessarily outrank one data flow risking sensitive information exposure.
- **Treating warnings as guaranteed bugs:** verify reachable paths, method contracts, inputs, and tool assumptions.
- **Dismissing warnings just because they aren't reproduced yet:** missing passing tests do not prove the warned path is infeasible.
- **Broad suppressions:** destroy signal in future scans; when exceptions are needed, document rationale and limit scope.
- **Comparing reports across different configs:** changing tool versions, rule sets, or scan scope shifts metrics even when code has not changed.
- **Running tools only in CI:** feedback arrives too late; support IDE or local build commands as well.
- **Forgetting tests and review:** static analysis complements, rather than replaces, behavioral testing and business-context evaluation.

## 11. Self-Check Questions

1. If `name == null` is the branch entry condition, why is calling `name.trim()` inside that branch an issue provable via control flow?
2. Why is `"HIGH".equals(level)` better suited than `level == "HIGH"` when checking string content?
3. In null analysis, how does state `MAYBE_NULL` differ from `NULL`? How can merging two branches alter the state?
4. What information about source, propagation, sink, and query parameterization does a "possible SQL injection" warning require before drawing conclusions?
5. If warning counts suddenly spike after upgrading a plugin, what factors should you check before assuming code quality dropped?
6. Why are `spotbugs:check` across the whole project and a quality gate blocking only **new** warnings two different policies?

Once you can answer those questions using evidence from source code, analysis reports, and tests, you have the foundation to participate in evaluating static analysis results on a real Java project.
