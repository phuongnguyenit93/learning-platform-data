# Distinguishing Rules, Detectors, Bug Patterns, and Implementation Versions

In a Java static analysis report, learners often see a warning line such as "possible `null` dereference," accompanied by a **rule ID**, **severity level**, **tool name**, and **source location**. It is very easy to treat all of those elements as one single thing: "the tool's rule." In reality, at least four concepts must be distinguished:

1. **Bug pattern** (*bug pattern*): a class of flaws or suspicious situations in a program.
2. **Rule** (*rule*): a checkable statement about a property, policy, or violation condition.
3. **Detector** (*detector*): the algorithm or component that searches for evidence of a rule violation.
4. **Implementation version** (*implementation version*): a concrete version of the detector code, engine, library models, and related rules.

These four concepts are related yet **not identical**. One bug pattern can be checked by many rules; multiple detectors can detect the same class of issue using different techniques; one detector can serve multiple rules; and a tool upgrade can change warnings **even when the application source code has not changed**.

This lesson belongs to the **Rules and Bug Patterns** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. Its goal is to help learners read Java warnings from source code or bytecode, understand limitations and false positives, and manage rules consistently when integrating tools into the **IDE, build, and CI**.

## 1. Learning Objectives

After this lesson, you can:

- Clearly define **bug pattern**, **rule**, **detector**, and **implementation version**; distinguish them from *warning instance* and *rule configuration*.
- Diagram the relationship among bug-detection policies, analysis algorithms, and warnings at a specific code site.
- Analyze the same Java bug pattern from the perspectives of AST, CFG/dataflow, symbolic execution, and interprocedural analysis.
- Explain why having the same rule ID does not guarantee that two versions share the same precision or detection scope.
- Build a warning record containing rule ID, detector/tool version, configuration, evidence, and triage status.
- Design regression tests, baselines, and quality gates that avoid confusing a "tool change" with "newly introduced defective code."

## 2. Four Core Concepts

### 2.1. Bug Pattern

A **bug pattern** is a family of situations sharing common structure or semantics, typically associated with runtime errors, incorrect behavior, security vulnerabilities, or maintenance hazards.

Examples:

| Bug pattern | General situation | Possible consequences |
| --- | --- | --- |
| Null dereference | Using a possibly `null` reference as an object | `NullPointerException` |
| Divide by zero | Divisor in an integer division may equal 0 | `ArithmeticException` |
| Resource leak | Resource is opened yet not closed on some paths | Exhaustion of handles, connections, or resources |
| Untrusted data into SQL text | Untrusted data alters SQL syntax | SQL injection |
| Inconsistent equality contract | `equals` and `hashCode` implementations are inconsistent | Erratic behavior in hash-based collections |
| Dead store | Writing a value and then overwriting it or never using it | Redundant code, sign of mistaken intent |

A bug pattern is a **conceptual problem category**, not by itself an executable algorithm. For example, "null dereference" does not specify whether to check syntactically or along control paths, whether to perform alias analysis, or whether to report only definite bugs.

In some tools, the term *bug pattern* is also used to mean **a finding type with its own identifier**. When reading tool documentation, check whether the name denotes a **conceptual bug pattern** or a **specific finding kind in that system**.

### 2.2. Rule

A **rule** states the condition to check and how to interpret the result. A rule can be:

- **Safety rule:** Do not dereference a `null` reference at a reachable site.
- **Security rule:** Do not pass untrusted data into a dangerous SQL context.
- **API contract rule:** The `equals(Object)`/`hashCode()` pair must satisfy the compatibility contract.
- **Maintainability/style rule:** Restrict an overly complex code structure.

Each rule can be described by:

```text
Rule:
    identifier       : identifying code within the tool
    intent           : property/policy being checked
    detection target : kind of code site/data path to examine
    preconditions    : conditions required before the rule applies
    violation        : condition under which a warning is emitted
    scope            : language, file types, source/bytecode, models
    metadata         : severity, category, rationale, remediation
```

A **Rule ID** is an identifier defined by a specific tool's scheme. It does not by itself prove the detection algorithm is sound, nor is it necessarily equivalent to an ID in another tool. For example, `JAVA-NULL-01` in this lesson is an **illustrative identifier**, not an actual rule ID of a specific product.

### 2.3. Detector

A **detector** is the implementation that searches for signs or evidence of a violation. A detector may:

- Traverse the **AST** to match syntactic patterns;
- Inspect **bytecode/IR** to recognize operations or calls;
- Build a **CFG** and run dataflow to compute `IN/OUT` states;
- Use **points-to and alias analysis** to track the heap;
- Use **symbolic execution + SMT** to check feasible error paths;
- Use **taint analysis** to find data flows from sources to sinks;
- Use interprocedural summaries to trace across Java calls.

For example, a nullability detector can infer that after `if (value == null) return`, `value != null` holds along the remaining path. A detector that only searches for `".length()"` in the AST lacks enough information to deduce this.

**The detector is the mechanism; the rule is the question/policy.** An algorithm should not be treated as the immutable definition of a bug pattern. One can swap the detector while preserving the rule's intent, or keep the engine while changing the condition a rule reports on.

### 2.4. Implementation Version

An **implementation version** is a concrete version of the code and components performing detection. It may include:

- The **analyzer engine** version and passes handling AST, bytecode, and CFG;
- The **detector/rule package** version;
- The version of **library models**, summaries, and annotations used by the detector;
- Algorithmic fixes, type-resolution capabilities, and Java syntax/semantics support;
- Sometimes dependency versions and packaging policies that affect behavior.

One must distinguish:

| Version kind | What does it control? |
| --- | --- |
| **Tool/analyzer version** | Engine and overall tool behavior |
| **Rule pack/detector implementation version** | Available rules and detectors or updated logic |
| **Configuration/profile version** | Enabled rules, thresholds, severity overrides, exclusions, budgets |
| **Java/JDK/language level** | Code and semantics to analyze; syntax/bytecode can change |
| **Application revision** | Actual revision of the application code being scanned |
| **Dependency/library-model version** | Call targets, API contracts, and library bytecode used |

A **rule ID can remain unchanged** when a detector's algorithm is fixed. Conversely, a tool can **rename, split, or merge rule IDs** in a new release. There is no universal guarantee that the same ID means identical behavior, or that a changed ID means a different goal.

## 3. Relationships Among These Entities

A conceptual overview:

```mermaid
flowchart TD
    A["Bug pattern<br/>conceptual problem class"] --> B["Rule<br/>check condition and intent"]
    B --> C["Detector<br/>evidence-finding algorithm"]
    D["Implementation version<br/>engine, detector, models"] --> C
    E["Configuration/profile<br/>enabled rules, scope, thresholds"] --> C
    F["Application revision<br/>source, bytecode, dependencies"] --> C
    C --> G["Finding/warning instance<br/>location, path, data, severity"]
    G --> H["Review, fix, suppression,<br/>quality gate"]
```

This is a **conceptual** diagram, not a mandatory internal architecture of every product. In practice, relationships can be **many-to-many**:

1. **One bug pattern → many rules:** Null dereference may be split into definite null dereference, possible null dereference, contract-violating null return, or dereference after a call chain.
2. **One rule → many detectors or passes:** A rule uses the AST to identify candidate sites, dataflow to infer nullability, and library summaries to understand callees.
3. **One detector → many finding types:** The same taint pass can check multiple sinks such as SQL, shell, and logging; the engine is shared while rule logic/metadata can remain separate.
4. **One bug pattern → many results:** The same class of flaw may appear at hundreds of code sites in a single scan.
5. **Same rule across versions → different warning sets:** Differences arise from algorithms, models, configuration, or analysis limits.

### 3.1. A Rule Differs from a Warning Instance

Two warning lines:

```text
Rule: JAVA-NULL-01 (illustrative)
Finding F1: UserService.java:42, user.getId()
Finding F2: OrderService.java:87, order.getTotal()
```

may belong to the **same rule** yet be **two distinct findings** with different control paths and root causes. Fixing `F1` does not automatically eliminate `F2`; suppressing one finding should not by default disable the entire rule.

### 3.2. A Rule Differs from Rule Configuration

For instance, a rule checking excessive branch count might have a threshold of `10` or `20`. The **policy intent** of the rule stays the same, while results differ due to configuration.

Similarly, a rule may be marked `HIGH` in Team A's profile and `MEDIUM` in Team B's profile. **Severity does not by itself prove the certainty of a bug path**; severity usually expresses impact/policy level, whereas confidence indicates evidence quality if the tool provides a separate field.

## 4. Running Example: The Null Dereference Bug Pattern

Consider Java:

```java
static int length(String input, boolean reset) {
    if (input == null) {
        return 0;
    }
    if (reset) {
        input = null;
    }
    return input.length();
}
```

Set:

```text
Bug pattern : Null dereference
Rule intent : Do not dereference a possibly null receiver on paths reaching a call
Target      : input.length()
```

### 4.1. Syntax-Only Detector

A simple AST detector might traverse `MethodInvocation` nodes and check for `.length()`. If it flags **every** call whose receiver is a reference variable, it will generate many false positives because it does not know the value of `input` at the call site.

Another heuristic might look for a preceding `if (input == null) return` and **skip the warning**. In this example, that heuristic would miss a real bug: after the guard, there is an assignment `input = null`.

Thus, for the **same bug pattern**, a naive detector can either over-report or miss defects.

### 4.2. Detector Using CFG and Nullability Dataflow

A flow-sensitive detector analyzes along the CFG:

```mermaid
flowchart TD
    A["Entry"] --> B{"input == null?"}
    B -->|true| C["return 0"]
    B -->|false| D{"reset?"}
    D -->|true| E["input = null"]
    D -->|false| F["Keep input != null"]
    E --> G["input.length()"]
    F --> G
```

The bug-triggering path is:

```text
initial input != null
AND reset == true
=> assigns input = null
=> input.length() dereferences null
```

For example, `length("hello", true)` throws `NullPointerException`. If the detector models assignments and branches properly, it can detect the real bug.

### 4.3. Symbolic Execution Detector

With symbolic inputs `I` and `R`, the path condition reaching the error state is:

\[
\Phi_{\text{error}}=(I\ne null)\land(R=true).
\]

A solver can find the witness `I = "a", R = true`. This is an **algorithmically different** approach yet still targets the **same null dereference bug pattern**.

A symbolic engine may have to bound depth or prune paths when code grows complex; therefore one cannot conclude that every analyzer of this kind is always more accurate than every dataflow detector.

### 4.4. What Should the Warning Message Say?

A helpful finding may include:

```text
Rule ID       : JAVA-NULL-01   (illustrative ID)
Bug pattern   : Null dereference
Location      : input.length()
Evidence      : reset=true -> input=null -> dereference
Impact        : NullPointerException on error path
Confidence    : aligned with analyzer's assurance level
Fix hint      : avoid dereferencing when reset sets input=null
```

This is not a promise that any particular tool will display all of these fields. Avoid writing absolute messages like "method always throws NPE": only the `reset == true` path with a non-null initial input causes the error in this example.

### 4.5. Fix According to Contract, Not Just to "Silence the Rule"

If the business requirement is to return 0 when `reset` is true:

```java
static int lengthSafely(String input, boolean reset) {
    if (reset || input == null) {
        return 0;
    }
    return input.length();
}
```

However, if `reset` must perform another side effect, one must fix according to the actual contract rather than just swapping a return to clear the warning. A rule detects a hazardous condition; it **does not decide the right business policy on its own**.

## 5. One Bug Pattern Can Be Expressed by Multiple Rules

The null dereference bug pattern can be partitioned into **evidence levels**:

| Illustrative rule | Desired condition | Coverage / trade-off |
| --- | --- | --- |
| `NULL-DEFINITE` | Prove receiver is definitely null at a reachable site | Fewer warnings, may miss cases occurring only on one branch |
| `NULL-POSSIBLE` | Receiver may be null on at least one path in the approximation | Broader coverage, may include spurious paths / false positives |
| `NULL-CONTRACT` | Caller passes null to an API requiring non-null or callee violates non-null postcondition | Depends on contracts and interprocedural precision |
| `NULL-RESOURCE` | Null receiver used in a resource-related operation | Specialized for a specific API/target group |

The codes above are **for explanation only**; they are not real rule IDs of a scanner. A tool may group all of them into a single rule or split them differently.

More importantly, "possible" and "definite" are **two different claims**. "Possible" under a conservative model is not proof of a real runtime path; "definite" at a reachable point requires verifying feasibility and modeling.

## 6. One Detector Can Support Multiple Rules

Consider a **taint engine** tracking an `UNTRUSTED` label across functions:

```java
static String readUserInput(HttpServletRequest request) {
    return request.getParameter("q");
}

static String buildSql(String value) {
    return "SELECT * FROM items WHERE name = '" + value + "'";
}
```

When analyzing data paths, the same engine can detect multiple **source → propagation → sink** patterns:

| Illustrative rule | Source | Sink | Property to check |
| --- | --- | --- | --- |
| `TAINT-SQL` | Request parameter | `Statement.executeQuery(String)` | Untrusted data must not alter SQL syntax |
| `TAINT-SHELL` | Request parameter | Shell-command execution API taking a command string | Untrusted data must not alter shell syntax |
| `TAINT-LOG` | Secret/token | Log sink | Do not expose secrets in logs per policy |

The **engine** provides label propagation and call resolution. The **rule** supplies the source/sink/sanitizer sets, violation condition, severity, and remediation guidance. A shared detector framework can be used, yet the rules require **different context models**.

### 6.1. SQL Injection Example: Recognizing the Pattern in Context

A dangerous usage if `name` comes from a request:

```java
static void lookupBad(Connection connection, String name)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = '" + name + "'";
    try (Statement statement = connection.createStatement();
         ResultSet result = statement.executeQuery(sql)) {
        while (result.next()) {
            System.out.println(result.getLong("id"));
        }
    }
}
```

A more suitable version for **value** parameters:

```java
static void lookupBound(Connection connection, String name)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);
        try (ResultSet result = statement.executeQuery()) {
            while (result.next()) {
                System.out.println(result.getLong("id"));
            }
        }
    }
}
```

To distinguish the two cases, the detector must understand **how the SQL query is constructed and how values are bound**. A regex looking merely for `executeQuery` is insufficient. Nor does this rule prove that the whole application enforces authorization properly; that is **a different property**.

> The snippets are illustrative methods inside a Java class, assuming appropriate imports such as `java.sql.*` or `jakarta.servlet.http.HttpServletRequest`, along with a data source that the taint model marks as untrusted.

### 6.2. Sanitizers Are Not Arbitrarily Interchangeable

An HTML escaping function may fit **HTML text**, yet does not prove input safe when interpolated into **SQL** or **shell** commands. Thus, when declaring a security rule, one must specify the sink and **interpretation context**. A taint detector that accurately tracks data flow can still reach wrong conclusions if the rule uses the wrong sanitizer model.

## 7. How Can Implementation Versions Change Results?

Suppose:

```text
Application commit: C123
Rule intent       : Do not dereference a possibly null receiver
Rule ID           : JAVA-NULL-01 (illustrative)
```

In **version A**, the detector analyzes only intraprocedurally; in **version B**, it adds a summary for `Objects.requireNonNull`; in **version C**, it handles aliasing or exception edges better.

On the exact same application code, results can differ:

| Version change | Possible impact |
| --- | --- |
| Bug fix in a transfer function | Removes false positives or finds previously missed bugs |
| Added Java API models | Better understanding of nullability/resource/taint behavior |
| Expanded Java syntax/bytecode support | Scans constructs previously skipped |
| Changed join/widening algorithm | Increases or decreases precision on some CFGs |
| Changed context/path sensitivity | Distinguishes more callers/paths or costs more |
| Changed thresholds, severity, default rule enablement | Changes which warnings appear in reports |
| Changed finding-location attribution | Line numbers/fingerprints may shift even for old bugs |
| Changed timeout/budget mechanisms | Alters number of paths scanned or "unknown" rate |

**An increase in warnings** after an upgrade does not by itself prove "the code just got worse." The new detector may be surfacing pre-existing bugs. **A decrease in warnings** likewise does not prove the code became safer: a rule may have been disabled, scan scope narrowed, or timeouts hit.

### 7.1. A Rule ID Is Not a Version

Consider two reports:

```text
Run A:
  rule.id = JAVA-NULL-01
  analyzer.version = 1.0
  findings = 12

Run B:
  rule.id = JAVA-NULL-01
  analyzer.version = 2.0
  findings = 8
```

**One must not infer** that 4 bugs were fixed from counts alone. One must compare code revisions, detector versions, configurations, models, scanned paths/units, and individual findings by their evidence paths.

The IDs and versions above are **hypothetical data**, not the release history of any specific product.

### 7.2. Rule Names or IDs Can Change

A development team might rename `OLD-NULL` to `NULL-POSSIBLE` for clarity, or split an old rule into "definite" and "possible." When migrating:

```text
old rule -> new rule mapping
old finding -> new finding correspondence
severity migration
suppression migration
baseline migration
```

If CI simply compares two sets of **rule IDs** without a mapping table and evidence-based matching, it can misclassify old bugs as "new" or overlook real issues.

### 7.3. An Implementation Consists of Many Components

Do not record just a string `tool=latest`. Results can depend on:

```text
application revision
build artifact / bytecode / source set
JDK/language target
analyzer engine version
rule package/plugin version
rule configuration/profile
library summaries/models
classpath/dependency versions
runtime/analysis options and budget
```

When reproducing a warning, these fields separate **application changes** from **inspection changes**.

## 8. Writing Rule Specifications So Detectors Can Be Swapped

A rule can be written in a structure independent of the algorithm:

```yaml
# This is a descriptive example, not the standard format of a specific tool.
id: JAVA-NULL-01
title: Potential null dereference
category: correctness
property: "Receiver at a dereference must be non-null on reachable executions"
target: "Java instance method invocation or field access"
evidence: "A reachable path or sound over-approximation allowing null"
scope: "Supported Java semantics and modeled dependencies"
limitations:
  - "Unknown calls may require conservative heap effects"
  - "Unmodeled concurrency is outside the stated scope"
remediation: "Establish a non-null invariant before dereference"
```

**There is no universal mandatory YAML format** for all analyzers; this is a way of thinking about a specification. Fields should avoid conflating:

- **Rule intent:** what property must hold;
- **Finding condition:** what evidence suffices to report;
- **Evidence kind:** heuristic, feasible path, sound over-approximation, or definite proof;
- **Model constraints:** supported Java constructs, libraries, exceptions, aliasing, and concurrency;
- **Remediation guidance:** how to restore the invariant or contract, not unconditional suggestions.

### 8.1. A Simple Detector Pseudocode

Example CFG-level nullability detector in pseudocode:

```text
for each method:
    cfg = buildControlFlowGraph(method)
    states = runNullabilityDataflow(cfg)

    for each reachable dereference site d:
        receiver = d.receiver
        abstractValue = states.IN[d].valueOf(receiver)

        if abstractValue mayContain NULL:
            emit(ruleId="JAVA-NULL-01",
                 location=d,
                 evidence=pathOrStateExplanation(d))
```

This is **one implementation**, not a claim that every nullability detector executes these exact steps. A symbolic engine may replace `states.IN` with path conditions and SMT queries. An annotation checker may verify contracts at call sites without running an equivalent dataflow pass.

### 8.2. What Belongs to the Detector, and What Belongs to the Rule?

| Component | Belongs to rule intent | Belongs to detector/engine |
| --- | --- | --- |
| "Do not dereference null" | Yes | Not necessarily |
| Choosing to check `field access` and `method invocation` | Rule scope | Detector recognizes concrete sites |
| Building the CFG | Does not decide intent | Yes |
| Nullability transfer functions | Part of detection semantics | Executed by engine/detector |
| Using `@NonNull` and library models | Rule contract to declare | Applied by decoder/model/engine |
| Default severity level | Metadata/policy | Tool may assign/override |
| Generating path explanations | Finding quality requirement | Implemented by detector/reporting |

The actual boundary may vary by product: sometimes a single detector class encodes both policy and algorithm. **Conceptual separation** still aids safe review and modification.

## 9. From Rule to Finding: Data That Should Accompany a Warning

When an analysis pass detects an issue, the finding needs enough information for a reviewer to know **what was detected**, **how**, and **in which version**.

| Useful field | Meaning |
| --- | --- |
| `ruleId`, `ruleTitle` | Condition/policy being applied |
| `category`, `severity` | Issue group and impact/policy level |
| `confidence` or evidence type (if available) | Heuristic, may-reach, confirmed path, etc. |
| `location` | File, method, class, line, or bytecode/IR site |
| `sourceTrace`/`pathTrace` | Data path or condition chain leading to the bug |
| `message`, `remediation` | Issue description and resolution guidance |
| `toolVersion`, `rulePackVersion` | Version implementing the check |
| `config/profile`, `exclusions` | Effective rule scope and thresholds |
| `revision` and `classpath` | Actual code units inspected |
| `fingerprint`/`baselineId` | Links findings across runs |
| `reviewStatus` | New, confirmed, false positive, accepted risk, fixed |

A report format may omit many fields; this is a **checklist of information to preserve when traceability is required**.

### 9.1. A Finding Is Not "A Guaranteed Bug"

A finding may describe:

- **A reproducible bug:** concrete inputs trigger an NPE.
- **A possible bug under the model:** a `MAYBE_NULL` branch exists without enough proof of a real path.
- **A review-worthy pattern:** a dangerous API or structural heuristic.
- **A policy violation:** complexity, naming, documentation, etc.

One must read the assurance level of **rule + detector + implementation version** before interpreting a finding. `severity=HIGH` does not automatically turn a heuristic warning into a formal proof.

### 9.2. Finding Locations Can Shift Across Builds

With bytecode analysis, a finding may anchor to an **instruction offset** or method, then map back to source lines via debug metadata. When the compiler, optimizations, generated code, or mapping changes, reported line numbers can shift even when the bug pattern is unchanged. Matching by **method signature, rule, code snippet, and trace** is usually more reliable than comparing raw line numbers.

## 10. Rule Configuration and Quality in the IDE, Build, and CI

### 10.1. IDE: Fast Feedback and Short Evidence

In the IDE, developers need early detection of new issues, sometimes on incompletely compiled code. Detectors may run with file/method-level limits, caches, or incremental analysis.

If there are no warnings in the IDE, the accurate conclusion is that **the IDE has not observed violations under its currently enabled rules and scope**; it does not prove CI or runtime will be bug-free.

### 10.2. Build: Reproducible Checks

A Java build may run analyzers on **source**, **bytecode**, or both. Consistent reporting requires:

1. Pinning or recording analyzer and rule-pack versions.
2. Recording Java target/JDK, classpath, and dependencies.
3. Recording rule profile, exclusions, and suppressions.
4. Checking task ordering: bytecode tools need suitably compiled classes.
5. Logging timeouts, analysis errors, and skipped code.

Commands like `mvn verify` or `gradlew check` **do not automatically run every analyzer**, only the plugins/tasks configured.

### 10.3. CI: "New Warnings" vs. "Existing Warnings"

Quality gates often focus on new warnings, high severity, or security categories. However, when upgrading a detector:

```text
Before upgrade:
    10 findings (profile A)

After upgrade:
    16 findings (profile B)
```

To know how many **new bugs were introduced by code**, one should:

- Compare the **same application commit** across the two analyzer versions if needed;
- Use a baseline scan with the same rule profile as reference;
- Distinguish newly enabled rules, an improved detector spotting old bugs, renamed rule IDs, and severity changes;
- Match by location/method/evidence rather than line numbers alone;
- Review migrated suppressions to verify their scope remains valid.

If CI enforces only "no new findings" against an old baseline, that is a **process policy**; it does not prove the rest of the project is bug-free.

## 11. Designing Tests for Detectors and for Rules

To keep a rule trustworthy across versions, maintain a **small, fixed suite of examples with clear expectations**.

### 11.1. Positive Test: Case That Must Be Detected

```java
static int definitelyThrows(String text) {
    text = null;
    return text.length(); // NPE if called and reaches this line.
}
```

This is a simple test for a null-dereference rule. It verifies that the detector recognizes the latest assignment and call.

### 11.2. Negative Test: Case That Should Not Be Flagged

```java
static int guarded(String text) {
    if (text == null) {
        return 0;
    }
    return text.length(); // Safe regarding null receiver.
}
```

A properly modeled dataflow detector should not report a null path at this `length()`.

### 11.3. Branch Test: Must Preserve Correlation

```java
static int correlated(boolean flag) {
    String text = null;
    if (flag) {
        text = "ok";
    }
    if (flag) {
        return text.length(); // No NPE due to null.
    }
    return 0;
}
```

A detector using only three-valued nullability and branch joins may over-report; if a new version is designed to preserve the `flag ↔ text` correlation, this serves as a precision regression test.

### 11.4. Real Bug Test Across Calls

```java
static String choose(boolean clear) {
    return clear ? null : "ok";
}

static int lengthThroughCall(boolean clear) {
    return choose(clear).length();
}
```

When `clear == true`, an NPE occurs. A detector analyzing `lengthThroughCall` intraprocedurally without a summary for `choose` may lack enough information; this tests interprocedural capability.

### 11.5. Version-Aware Precision Expectations

A test matrix should separate:

| Test | Kind | Minimum expectation | Condition |
| --- | --- | --- | --- |
| `definitelyThrows` | Positive | Null dereference finding | Code is scanned |
| `guarded` | Negative | No null dereference finding at `length()` | Guard modeled properly |
| `correlated` | Precision | No finding when rule commits to correlation handling | Corresponding analysis mode enabled |
| `lengthThroughCall` | Interprocedural | Finding if callee and null-return path are modeled | Call graph/summary complete |

**Do not force every detector at every abstraction level to meet the same "zero false positives" expectation.** Expectations must match the **implementation version's contract** and stated capabilities. When fixing algorithmic bugs, update tests to verify both **recall** (not missing known patterns) and **precision** (not flagging proven-safe cases).

## 12. When Is a Warning a False Positive, and When Is It a Rule Bug?

A false positive can originate from multiple layers:

| Source | Example | Where to address it? |
| --- | --- | --- |
| **Rule target too broad** | Rule flags every string concatenation as injection | Adjust rule/source/sink conditions |
| **Detector ignores CFG** | Reports NPE despite `if (x == null) return` | Upgrade branch-handling algorithm |
| **Join loses correlation** | Splits two branches then merges `MAYBE_NULL` | Path sensitivity / relational domain if worthwhile |
| **Overly coarse heap/alias** | Taint of another object merged at the same site | Improve heap precision or prove freshness |
| **Wrong library summary** | Assumes API may return null despite non-null contract | Fix library model and tests |
| **Context-mismatched rule config** | An HTML sanitizer configured for SQL | Fix sanitizer config and re-audit risk |
| **Unrealistic path due to missing assumption** | Ignores a reliable environment contract | Document and verify the assumption |

The same holds for false negatives: the algorithm may drop an exception edge, the call graph may miss targets, or a model version may mistakenly mark unchecked data as `SAFE`.

### 12.1. Do Not Alter Correct Code Just to Silence a Warning

When encountering a false positive, first verify:

1. Is there a **valid execution path** under the contract leading to the error situation?
2. Is there an assignment, call, or alias overlooked by the detector?
3. Is a model/API annotation wrong, or does config differ from expectations?
4. In which **implementation version** did the warning first appear?
5. Is there a test proving the invariant? Can the rule, summary, or configuration be improved?

Only with solid justification should you suppress narrowly, attaching a reason and owner. **Suppression is a process decision**, not proof that the engine verified safety.

### 12.2. When to Fix the Rule Instead of the Detector?

If a rule says "every untrusted input entering a SQL string is a bug" yet treats `PreparedStatement#setString` as a dangerous sink just like `Statement.executeQuery(String)`, the **detection condition / sink model itself** needs revision. If the rule is right yet the detector **fails to recognize** the path from request to SQL due to a missing helper summary, the issue lies in **rule execution capability**.

The boundary is not absolute inside a product's codebase, yet diagnosing the right layer tells maintainers whether to change **policy**, **algorithm**, **model**, or **configuration**.

## 13. Comparing Two Tools or Two Versions of a Tool

Do not compare naively—"Tool A has 100 rules, Tool B has 1,000 rules, so Tool B is better." Rule sets can be partitioned at different granularities: one broad rule in A may correspond to many narrow rules in B.

A verifiable comparison process:

1. Select a **set of bug patterns/properties** valuable to the project, e.g., NPE, resource leak, SQL injection.
2. Build a **mapping table** from each tool's rule IDs to those targets; note rules that look similar yet are not fully equivalent.
3. Pin the same **application revision, Java target, dependencies, and test corpus**.
4. Enable the closest equivalent scope/rules and record remaining differences.
5. Compare individual findings by **evidence path, location, and cause**, not raw counts.
6. Sample to verify **true positives/false positives** and, if available, measure missed known bugs.
7. Compare **runtime, memory, timeouts, and coverage**.
8. Record **implementation versions** to reproduce discrepancies.

### 13.1. Example of a *Hypothetical* Comparison Table

| Bug pattern | Tool A rule (illustrative) | Tool B rule (illustrative) | What to check |
| --- | --- | --- | --- |
| Null dereference | `A-NULL` | `B-NULL-POSSIBLE` / `B-NULL-DEFINITE` | Does "possible" share the same semantics as "definite"? |
| Resource leak | `A-RESOURCE` | `B-CLOSE-PATH` | Are exceptions and `finally` considered? |
| SQL injection | `A-SQL-TAINT` | `B-SQL-QUERY` | Are source/sink/sanitizer/JDBC models alike? |
| Dead store | `A-DEAD` | `B-UNUSED-ASSIGN` | Are writes with side effects considered? |

All IDs in the table are **illustrative placeholders**, not real IDs. When comparing actual products, use the exact metadata/IDs of the versions run.

## 14. Assurance Boundary: A Passing Rule Does Not Mean a Safe System

Suppose CI enables SQL injection rules and every finding has been resolved. The appropriate conclusion is:

> "Within the code, libraries, and data paths inspected by this analyzer version, no warnings remain from the enabled SQL injection rules under the gate policy."

One must not extrapolate that into:

> "The application definitely has no security vulnerabilities."

Out-of-scope properties can still be broken: authorization/IDOR, secrets leaked in logs, race conditions, environment misconfigurations, vulnerable library versions, etc. Even a well-implemented rule checks only **specific properties**.

### 14.1. If the Detector Is Heuristic

A detector that relies only on syntactic matching without soundness guarantees cannot support "nothing found → no bugs" across all Java code. State instead: "no defined patterns detected within the scanned scope."

### 14.2. If the Detector Is Sound with Respect to a Model

If a tool proves that a bug **cannot occur in a conservative over-approximation** for fully modeled paths, the claim "no bugs of this kind at this location within the model" has stronger footing. Still, assumptions about libraries, exceptions, heap, concurrency, and environment must be stated.

### 14.3. If the Engine Reports `UNKNOWN` or Times Out

Never fold `UNKNOWN` into `PASS` as though it were a proof of safety. Maintain a distinct status such as "insufficiently analyzed," or fall back conservatively when policy requires coverage.

## 15. An Effective Rule Governance Workflow

When a Java team manages many rules, multiple analyzer versions, and a CI pipeline, govern them as **versioned inspection interfaces**:

### Step 1. Identify the Target

Document the bug pattern, runtime error or risk to prevent, and cases explicitly **out** of scope.

### Step 2. Record Rule Metadata and Contract

Store rule ID, rule pack, language target, severity, evidence model, exceptions, and remediation guidance.

### Step 3. Connect Rule to Detector

Document which algorithm or pass implements the check, what AST/IR/CFG/heap/call-graph/summary inputs it needs, and where heuristics are used.

### Step 4. Pin and Test Versions

Record analyzer/rule package/JDK target/profile. Maintain positive, negative, branch, alias, exception, and interprocedural tests aligned with committed capabilities.

### Step 5. Run and Record Provenance

Attach application revision, classpath, timestamp, run configuration, skips/timeouts, and logs needed to reproduce.

### Step 6. Classify and Handle Findings

Verify evidence paths, fix bugs, accept risk, or suppress narrowly. Retain resolution rationale, reviewer, and lifecycle status.

### Step 7. Upgrade with Comparison

Test the new version on the same commit, compare rule ID mappings, finding counts, false positives, coverage, and cost; update baselines/suppressions under review.

```mermaid
flowchart LR
    A["Bug pattern"] --> B["Rule specification"]
    B --> C["Detector implementation"]
    C --> D["Versioned regression tests"]
    D --> E["IDE / Build / CI scan"]
    E --> F["Finding triage"]
    F --> G["Fix / tune / suppress"]
    G --> H["Upgrade comparison"]
    H --> D
```

## 16. Practice Exercises with Answers

### Exercise 1. Classifying the Four Concepts

Which category does each description belong to?

1. "A null reference may be dereferenced."
2. "Do not allow dereferencing a possibly null receiver on paths to a call."
3. "Run nullability dataflow on the CFG and emit a finding when state contains `NULL`."
4. "Analyzer release 2.4 changed how `Objects.requireNonNull` is handled."

**Answer:** (1) **Bug pattern**; (2) **Rule**; (3) **Detector/algorithm**; (4) **Implementation version / version change**. A report entry about a specific `user.getId()` line would be a **finding instance**, distinct from these four descriptions.

### Exercise 2. Same Rule, Different Detectors

A null-dereference rule is first implemented with a regex searching for `".length()"`, and later with dataflow tracking assignments and branches.

**Question:** Must the rule be renamed? How can warning quality change?

**Answer:** Not necessarily. The rule's intent remains avoiding null dereferences; the detector changed technique. Dataflow can eliminate many false positives after guards and catch reassignments to null that regex misses. Still, testing and model verification are needed before claiming improvement across all programs.

### Exercise 3. Is a Rule ID the Identifier of a Single Bug?

Two findings in two different methods share `ruleId=JAVA-NULL-01`.

**Question:** Are these definitely one bug requiring a single fix?

**Answer:** No. A Rule ID identifies the rule kind, while each finding has its own location and evidence path. They may share a root cause in some cases, but that cannot be inferred from the ID alone.

### Exercise 4. Warnings Change on Upgrade

On the same commit, analyzer version A reports 5 resource-leak warnings, while version B reports 9.

**Question:** Can we say B found "4 new bugs written by developers"?

**Answer:** No. The code did not change, so B may have expanded exception/library modeling, enabled different rules, or changed severities/IDs. One must inspect individual findings, configuration, versions, scope, and tests before determining whether the difference reflects newly surfaced old bugs, false positives, or policy changes.

### Exercise 5. Finding True and False Positives in Nullability

```java
static int first(String s, boolean clear) {
    if (s == null) return 0;
    if (clear) s = null;
    return s.length();
}

static int second(String s) {
    if (s == null) return 0;
    return s.length();
}
```

**Question:** What should be detected at each `length()` call?

**Answer:** In `first`, the path `s != null ∧ clear == true` can NPE after `s = null`, so there is a real bug. In `second`, paths reaching `length()` guarantee `s != null`, so reporting a null dereference there would be a false positive under the Java model of this snippet.

### Exercise 6. Same Taint Engine, Multiple Rules

An engine tracks `UNTRUSTED` from HTTP requests to `Statement.executeQuery` and to a shell-command execution API.

**Question:** Why should SQL injection and shell injection not be treated as one completely identical rule?

**Answer:** They can share the **taint-propagation mechanism**, yet sinks, syntax, sanitizers, and remediations differ. HTML escaping or JDBC value binding does not prove safety for a shell command. Define distinct rules and context models accordingly.

### Exercise 7. Finding Is Not Equal to Severity

One `HIGH` finding comes from a syntactic heuristic and one `MEDIUM` finding has a concrete input reproducing the bug.

**Question:** From severity alone, can one conclude the `HIGH` finding is more likely to occur?

**Answer:** No. Severity primarily reflects impact/policy. **Confidence and evidence paths** form another dimension. Examine feasibility, actual impact, and environment before prioritizing fixes.

### Exercise 8. Baselines When Rule IDs Change

A new release splits `OLD-NULL` into `NULL-POSSIBLE` and `NULL-DEFINITE`. CI treats every finding with a new ID as "new."

**Question:** What problem occurs and what should be done?

**Answer:** Old warnings may be misclassified as new issues. Build an old–new ID mapping, match findings by location/trace, and migrate suppressions/baselines under review, rather than blindly dismissing all or blocking all indiscriminately.

### Exercise 9. Overly Broad Rule Specification

A security rule warns on **every** call to `PreparedStatement.setString`, claiming an untrusted string is present.

**Question:** Where does the mistake lie?

**Answer:** The rule/sink model fails to distinguish bound parameter values from SQL strings constructing syntax. With JDBC `PreparedStatement` using placeholders properly for value positions, binding separates values from SQL syntax. Fix the detection condition and tests rather than merely lowering severity or suppressing everything.

### Exercise 10. Writing a Reproducible Report

Someone writes: "Clean scan with rule `JAVA-NULL-01`, using the latest tool."

**Question:** What is missing for others to understand and reproduce the result?

**Answer:** At minimum: application revision, exact analyzer version, rule-pack/detector version, rule config, Java target/JDK, source/bytecode scope, classpath/dependencies, exclusions/suppressions, timeouts/skips, and what "clean" means (zero findings vs. property proven). `latest` is not a reproducible version.

## 17. Checklist for Reading Any Warning

Before putting a finding into the backlog or calling it a false positive, ask:

1. **Bug pattern:** What class of hazard is mentioned? Is it a runtime bug, security vulnerability, or policy?
2. **Rule:** What are the exact rule ID and detection condition? Are there thresholds, severity overrides, or exclusions?
3. **Detector:** Does it require AST, bytecode, dataflow, symbolic execution, taint, heap/aliasing, or library models?
4. **Evidence:** Is there a data path, path condition, value, receiver, or call target sufficient to verify?
5. **Version:** Which analyzer, rule pack, models, Java target, and application revision produced the finding?
6. **Scope:** Which components/call graph were scanned; what was skipped or timed out?
7. **Classification:** Real bug, proven false positive, accepted risk, or still unverified?
8. **Change history:** Did the warning appear due to code changes, a detector upgrade, profile changes, or rule ID migration?
9. **Action:** Fix the invariant and root cause, improve the detector/rule, or suppress narrowly with a reason?

## 18. Summary

1. **Bug pattern** describes a **problem family**; it is a concept prior to detection code.
2. **Rule** specifies the **property/condition to check**, ID, and policy metadata.
3. **Detector** is the **algorithm or component executing** evidence collection and emitting findings.
4. **Implementation version** specifies the **concrete code and models** of the detector/engine; the same rule ID can yield different results across versions.
5. **Finding instance** is a specific warning at a code site or data path; many findings can belong to one rule.
6. **Configuration/profile** affects enabled rules, thresholds, severity, exclusions, and budgets; it must be tracked separately from implementation version.
7. Evaluating quality requires **positive/negative regression tests**, error-path evidence, measuring false positives/negatives, and comparing on the same code revision during upgrades.
8. A `PASS`ing rule holds meaning only within **its model and policy scope**; it does not guarantee a bug-free system.

**Conclusion:** To understand and govern Java static analysis, do not collapse "bug pattern," "rule," "detector," "warning," and "implementation version" into one label. **The bug pattern tells what can go wrong; the rule defines what to check; the detector decides how to find evidence; the implementation version determines the concrete behavior of the check at a point in time.** Keeping these layers distinct enables objective warning review, justified false-positive handling, and consistent results across IDE, build, and CI.
