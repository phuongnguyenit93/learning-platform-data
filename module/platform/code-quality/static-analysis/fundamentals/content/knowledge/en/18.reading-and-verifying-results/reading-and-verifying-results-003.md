# Distinguishing Severity, Priority, Confidence, and Rank Across Tools

When a Java static analyzer detects a potential `NullPointerException`, SQL injection, or resource leak, the report may display labels such as **High**, **Warning**, **Priority 1**, **Confidence: Medium**, **Rank 4**, or a numeric score. At first glance, they all look like ways of answering “how serious is this bug?”, yet they can actually measure **different attributes**. In particular, **the same number does not mean the same thing across tools**, and **a high-impact warning does not necessarily have high-certainty evidence**.

The topic **“Distinguishing severity, priority, confidence, and rank across tools”** belongs to the **Reading and Verifying Results** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. This lesson connects static analysis of source code/bytecode, CFG, dataflow, symbolic execution, and taint analysis to practical engineering work: **reading findings, checking error paths, identifying false positives, prioritizing fixes, and using results in IDEs, builds, and CI**.

**Key principle:** Do not normalize scoring scales merely by looking at column names. Identify the **definition published by that tool version**, the **subject being scored** (rule, finding, or run result), the **scale direction**, the **analysis assumptions**, and the **team's prioritization policy**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Correctly explain **severity**, **priority**, **confidence**, and **rank**, and give examples where they appear to conflict superficially without any contradiction in meaning.
2. Distinguish **rule metadata**, **properties of a specific finding**, and **team-decided backlog priority**.
3. Carefully interpret common labeling conventions in **SpotBugs, PMD, Checkstyle, SonarQube, CodeQL, Semgrep**, and interchange formats such as **SARIF**.
4. Explain why `Priority 1` in one tool is **not** equal to `Rank 1`, `Severity: High`, or `Confidence: High` in another tool.
5. Verify a Java warning from **source → control/data path → error/sink → impact** before deciding to fix, escalate priority, suppress, or accept risk.
6. Design metadata conversion rules and CI quality gates without losing the meaning of the original data.

## 2. Four Concepts: Four Different Questions

| Concept | Core Question | Subject Addressed | Interpretive Example |
| --- | --- | --- | --- |
| **Severity** | **If the issue is real and occurs, how severe could the consequences be?** | Issue type, rule, or finding after considering context | Sensitive data exposure may have high impact |
| **Priority** | **Should the team handle this sooner or later?** | Rule under tool policy or team ticket/backlog | Fix before release because endpoint is exposed to customers |
| **Confidence** | **How strong is the evidence that the finding is a real bug?** | Detector, rule, or finding; tool-dependent | Reproducible execution path and input → high confidence |
| **Rank** | **How does the system order findings under its rules/scale?** | A tool-specific ranking system | A smaller rank may be more notable in one tool, while another tool uses the opposite direction |

This is a **conceptual framework for reading reports**, not a guarantee that every product defines them identically to the table. For example, one tool calls the **default priority of a rule** “priority”, while an organization calls **ticket handling order** “priority”. Same name, different owners and meanings.

### 2.1. Severity Is Not Probability of Occurrence

A theoretical vulnerability allowing access to personal data of all customers has **high potential impact**, even if the analyzer has not proved an exploit path. Here severity may be high while confidence is low or undetermined. There is no contradiction: one value describes **conditional consequences**, while the other describes **evidence**.

### 2.2. Priority Is Not Another Name for Severity

A medium-severity warning occurring on the main processing path, causing production failures, and having a simple fix may be handled **before** a high-severity warning whose reachability has not yet been verified. Conversely, a high-severity warning affecting a payment system or sensitive data may need urgent investigation **even when confidence is low**.

### 2.3. Confidence Is Not a Default Mathematical Guarantee

Labels like `HIGH` or `MEDIUM` are usually **tool classifications**, not automatically calibrated probabilities such as “90% of findings are true bugs”. Interpreting them as probabilities requires a published evaluation/statistical basis suitable for the project set under study.

### 2.4. Rank Is a Ranking Convention

Rank can be computed from bug patterns, internal priority, confidence, heuristics, or other properties. **There is no cross-tool rank formula.** Even if two products both use numbers 1–20, you must never map `rank = 3` from one product to the severity level of another.

## 3. A Four-Dimensional Model for a Finding

Consider a finding `F`:

```text
F = {
  rule identity,
  location and evidence,
  severity assessment,
  detector confidence / precision metadata,
  tool-specific rank or rule priority,
  team triage priority,
  analysis scope and version
}
```

A useful mental model:

```text
                    Finding F
                        |
       +----------------+-----------------+
       |                |                 |
   CONSEQUENCE       EVIDENCE        ACTION ORDER
    Severity         Confidence        Priority
       |                |                 |
       +----------------+-----------------+
                        |
               TOOL SORTING SIGNAL
                  Rank (if any)
```

The diagram above **does not** say rank is computed from the other three values; it simply emphasizes that rank is an **additional sorting signal**, not a replacement for each dimension's meaning.

### 3.1. An Illustrative Scenario Table

The labels below are **hypothetical assessments for teaching**, not outputs of a real tool:

| Finding | Severity If Real | Confidence | Suggested Handling Priority | Reason |
| --- | --- | --- | --- | --- |
| HTTP request concatenated straight into SQL executed via `Statement` | High | High when source–sink path is clear | Urgent if endpoint is externally exposed | High risk impact and strong evidence |
| Potential XSS through library renderer lacking a model | High | Low/unclear | **Investigate early** | High impact, requires verifying renderer semantics |
| Reproducible NPE in frequent user operation | Medium (impact-dependent) | High | High | Bug impacts production actively, reproducible input exists |
| Dead store in a test fixture | Low | High | Low | Easy to confirm, minimal impact |
| Secret leak in logs enabled only in an undetermined environment | Potentially high | Unclear | Needs deployment config check | Lacks info on execution path and log destination |

Key takeaway: **High confidence does not raise severity**; **high severity does not prove the finding is true**. Priority is a practical decision based on both plus operational context.

## 4. A Label May Belong to the Rule, the Finding, or the Configuration

Before comparing tools, know **which layer a value is assigned at**.

### 4.1. Rule-Level Metadata

For instance, a rule detecting dereference of a potentially null receiver is defined as:

```text
Rule ID: EXAMPLE-NULL-DEREF
Category: Correctness
Default severity: Medium
Default confidence/precision: High
Description: Detect a possible null dereference
```

These labels are **defaults or descriptions of the detector class's capability**, not statements that every finding emitted by the rule has identical consequences or evidentiary strength.

### 4.2. Finding-Level Evidence

A nullability rule may emit two different findings:

```java
static int definiteFailure() {
    String s = null;
    return s.length();
}

static int possibleFailure(String s, boolean clear) {
    if (clear) {
        s = null;
    }
    return s.length();
}
```

The first finding has an explicit null assignment on the path to the use, if the method is called. The second has an NPE path when `clear == true`, but still depends on input and whether callers reach this point. An analyzer may report **state certainty at the use site** or only show the **rule's general level**; do not convert rule-level confidence into per-finding probabilities.

### 4.3. Organization-Level Priority

An operations team may create a ticket:

```text
Issue: NPE in payment confirmation
Tool severity: Medium
Tool confidence: High
Tool rank: not available
Team priority: P0 (production impact)
Owner: payment team
Deadline: immediate mitigation
```

`P0` in the ticket is an **organization-defined notation**, not `priority=0` published by the analyzer. **Keep the two fields separate** so data is not distorted later.

### 4.4. Profiles and Versions Can Change Labels

Overridden severity, toggled rules, adjusted thresholds, or updated rule packages can all alter a report while **the code stays unchanged**. Therefore, store at least **application commit, analyzer version, rule pack, profile, scope, and whether timeouts/skips occurred**.

## 5. End-to-End Java Example: One Bug, Four Evaluation Dimensions

Suppose an application has an endpoint accepting a username and building a query:

```java
// Illustrative within a class having appropriate JDBC and HttpServletRequest imports.
static void search(HttpServletRequest request, Connection connection)
        throws SQLException {
    String name = request.getParameter("name");
    if (name == null) {
        return;
    }

    String sql =
            "SELECT id FROM customers WHERE display_name = '" + name + "'";

    try (Statement statement = connection.createStatement();
         ResultSet result = statement.executeQuery(sql)) {
        while (result.next()) {
            System.out.println(result.getLong("id"));
        }
    }
}
```

In a typical taint model:

```mermaid
flowchart TD
    A["HttpServletRequest.getParameter(name)<br/>UNTRUSTED source"] --> B["name"]
    B --> C["Concatenated into SQL text"]
    C --> D["Statement.executeQuery(sql)<br/>SQL sink"]
    D --> E["Finding candidate: SQL injection"]
```

Here there is a path **untrusted input → SQL string concatenation → SQL execution API**. From a security perspective, user data can affect SQL syntax; the SQL injection risk must be addressed. Still, the four evaluation dimensions remain distinct:

1. **Severity:** If queries can be manipulated to read/modify data, consequences can be high. Actual level depends on database permissions, data, defenses, and exploitability.
2. **Confidence:** There is a client-controlled data source, concatenation, and an explicit SQL sink; evidence is stronger than merely inferring from an API name, though path feasibility and other control layers still need examination.
3. **Priority:** If the endpoint is public and touches customer data, high priority is needed; if the snippet is an undeployed prototype, handling order may differ.
4. **Rank:** Any number appearing in the report depends on the tool and must not be inferred solely from the three assessments above.

### 5.1. Fixing to Change the Right Security Condition

```java
static void searchSafely(HttpServletRequest request, Connection connection)
        throws SQLException {
    String name = request.getParameter("name");
    if (name == null) {
        return;
    }

    String sql = "SELECT id FROM customers WHERE display_name = ?";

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

`PreparedStatement` with placeholders separates **parameter values** from **SQL syntax** in this example. The `name` data is still client-supplied, but it is no longer concatenated directly into SQL tokens at this value position.

If an analyzer still reports “user input concatenated directly into SQL text” for `searchSafely`, check the **rule/sink model** and evidence path; do not downgrade severity just to dodge a false warning. Nor should you conclude all security issues are solved: authorization, query limits, logging, and database configuration remain separate concerns.

### 5.2. Comparison with an NPE Warning

```java
static int labelLength(String label, boolean clear) {
    if (label == null) {
        return 0;
    }
    if (clear) {
        label = null;
    }
    return label.length();
}
```

With input `label = "abc", clear = true`, the dereference throws `NullPointerException`. A detector can provide the path `label != null → clear → label = null → length()`. This is **strong bug evidence**, yet the consequences usually differ from the SQL injection path. Look at the endpoint, exception handling, and business impact to choose severity/priority.

## 6. “Across Tools”: There Is No Universal Scale

**The following table is a conceptual reading guide for common conventions**, not a standard conversion table. Field names, label ranges, and UIs can change across versions and product modes. For an actual tool, verify the documentation/metadata for **the exact version running**.

| Tool/Format | Common Signals | Careful Interpretation | Must Not Equate |
| --- | --- | --- | --- |
| **SpotBugs** | Bug pattern, **priority**, **rank** | Priority/alert level classification and rank used for sorting; convention is smaller rank is more notable | Rank is not CVSS, nor true-bug probability |
| **PMD** | **Rule priority** typically on a 1–5 scale | Priority describes the **rule's** default level; smaller numbers usually indicate higher priority on this scale | Does not automatically become ticket priority or finding confidence |
| **Checkstyle** | **Severity** like `error`, `warning`, `info` (and ignore if config supports) | Primarily serves message/convention violation levels per check module | A style `error` does not equal a severe runtime vulnerability |
| **SonarQube** | Severity/impact by quality model and **version**; quality gates and issue statuses | Read the exact issue type, software quality, impact, and active profile; old/new models may differ | Displayed severity is not confidence or team priority |
| **CodeQL** | Query metadata such as severity, precision, security-severity with distinct meanings | `precision` is metadata about expected **query** accuracy; assess security impact via the appropriate attribute | `precision` is not per-alert probability; `security-severity` is not rank |
| **Semgrep** | Rule/finding severity; may include confidence in metadata depending on ruleset and product | Read rule metadata, mode, and actual evidence information | A severity label does not confirm an exploit path |
| **SARIF** | `level`, `rank`, rule metadata, and tool-specific properties | Result interchange format; fields have specific definitions and may be omitted | Do not auto-map `rank` to SpotBugs rank or PMD priority |

### 6.1. SpotBugs: Priority and Rank Must Be Read Separately

SpotBugs (inheriting from the FindBugs ecosystem) has warning categories/bug patterns and **priority** values such as high/normal/low/experimental in common representations. It also has **bug rank**, commonly on a **1–20 scale where smaller numbers are more notable**.

Illustrative example of how to read it:

```text
Bug pattern: possible null dereference
Priority label: High
Bug rank: 4
Location: Example.java:42
```

Do not claim “rank 4 means 80% confidence” or “priority High means P0 ticket”. Here rank is a **tool-logic sorting score**, not a measured true-positive rate on an enterprise dataset.

In a concrete report, verify **whether rank attaches to the bug instance or pattern**, which API/CLI displays priority, and whether rank filtering/thresholds are configured. Exporting results to another format might not retain all field names.

### 6.2. PMD: Rule Priority Is Not Per-Issue Urgency

In common PMD versions/conventions, rule priority uses a **1–5** scale, where **1 is typically highest**. For example:

```text
Rule: ExamplePoorPractice
Rule priority: 3
Finding: SomeClass.java:58
```

There is no basis to deduce that the bug in `SomeClass` **must** be fixed before every priority-4 rule; it is a default signal of the rule and how the team configured checks. Cases in test files, generated sources, or undeployed code may have different remediation priorities.

**A PMD rule with priority 1 is not equivalent to a SpotBugs bug rank 1.** They belong to different scales and algorithms.

### 6.3. Checkstyle: Severity Usually Refers to Message Level

Checkstyle typically checks **Java source conventions and structure**. Levels such as `error`, `warning`, and `info` can control message emission and integrated build behavior.

For instance, an `error` style finding due to missing braces or naming violations **does not mean** customer data can leak. Message severity must be read within the scope of the **Checkstyle rule** in question.

### 6.4. SonarQube: Watch the Issue Model Generation

SonarQube has multiple versions and models representing **severity/impact**; some documentation, integrations, or older versions use levels like **Blocker, Critical, Major, Minor, Info**, whereas newer models may categorize **impact levels by software quality** and other representations.

Therefore, do not create an immutable table like:

```text
Sonar severity = SpotBugs priority = PMD priority
```

Inspect the **tool version, issue type/quality attribute, rule profile, impact severity, and quality gate conditions**. Passing a quality gate **does not** mean “no security issues exist”; the gate only checks conditions actually configured.

### 6.5. CodeQL: Precision Differs from Severity and Security-Severity

In CodeQL, queries can publish **metadata on expected accuracy** (*precision*, e.g., `very-high`, `high`, `medium`, `low`), alongside **problem severity** and **security severity** metadata for security queries.

Distinguish between:

| Signal | Approximate Question |
| --- | --- |
| `@precision` on query | “How likely is this query in general to report accurately as assessed by its author/maintainers?” |
| `@problem.severity` | “What impact level is assigned to the kind of problem this query reports?” |
| `@security-severity` | “What is the security severity of this issue type on the tool's security scale?” |
| Path trace/result | “Which source–sink path/conditions did this finding follow?” |

A `@precision high` query does not prove **every alert from that query is a real bug**, nor does it automatically make security impact high. When putting results into the backlog, verify each critical path.

### 6.6. Semgrep: Rule Severity and Optional Confidence Metadata

Semgrep typically assigns **severity** levels such as `ERROR`, `WARNING`, `INFO` in rule definitions; rulesets or products may provide additional metadata like **confidence** or security classifications.

Not every rule has confidence, and you must not fill in “High” for a missing field. Modes such as **pattern matching**, **taint analysis**, and interprocedural capabilities differ in evidence sources, versions, and implementation scope. A rule labeled `ERROR` does not by itself state it has proved an exploit path.

### 6.7. SARIF: Interchange Format, Not a Unified Scoring Tool

SARIF is used to exchange results across tools. In SARIF 2.1.0, `result.level` is the message level (e.g., `none`, `note`, `warning`, `error`), while `result.rank` is a result priority score on a **0–100** scale, where **larger values indicate higher priority per SARIF convention**.

This has the **opposite direction from SpotBugs bug rank**. Do not copy `SpotBugs rank = 3` verbatim into `SARIF result.rank = 3` expecting downstream systems to treat it as high priority; conversion requires an **explicit, verified rule**.

`level=error` in a SARIF file is still just a **producer-assigned message level**, not proof a runtime error occurred, and `rank` may **be omitted**. Extension fields may hold tool-specific data; absence of a field does not mean the value is 0.

## 7. Numeric Conversion Traps: Scale Direction, Semantics, Granularity

Suppose an aggregation system receives three warnings:

```text
Tool A: priority = 1       (smaller number is more notable)
Tool B: rank = 3           (smaller number is more notable)
Tool C: rank = 92          (larger number is more notable)
```

Do not sort directly by number and conclude which warning is most severe. The values lack **semantic data types**: one number is a rule default, one is a finding ranking, and one may combine multiple heuristics.

### 7.1. Three Common Normalization Errors

1. **Inverting direction:** taking `max` for a scale where smaller numbers are more important.
2. **Treating labels as the same dimension:** mapping `Confidence=High` to `Severity=High`.
3. **Confusing missing with low:** missing confidence does not mean low confidence; missing rank does not mean rank 0.

### 7.2. Store Original Data Before Mapping

An **illustrative internal format** (not a standard schema of SARIF or any specific tool):

```json
{
  "findingId": "F-001",
  "sourceTool": "example-analyzer",
  "sourceVersion": "2.0",
  "sourceRuleId": "EXAMPLE-NULL",
  "originalFields": {
    "severity": "warning",
    "priority": null,
    "confidence": "medium",
    "rank": null
  },
  "normalized": {
    "impactBand": "medium",
    "evidenceBand": "medium",
    "teamPriority": "untriaged"
  },
  "normalizationVersion": "org-map-1"
}
```

Purpose of the two field groups:

- `originalFields`: preserves the tool's **verbatim values** and **provenance**.
- `normalized`: output of **organization-defined mapping rules**.
- `normalizationVersion`: enables reproducing the mapping when policies change.

If there is insufficient basis to map a tool's confidence, leave it as **unreported/unknown**—do not guess. When a tool changes its severity model or rule IDs, update the mapping rather than silently applying the old formula.

### 7.3. Why Is There No Direct Conversion Formula?

For example, a formula like:

\[
\operatorname{severityScore}=100-\operatorname{rank}
\]

has no general foundation. Rank may be non-linear, may not compute impact using the same model, and may not share the same scale. Between SpotBugs and SARIF, ranking directions already differ; in PMD, priority can be **rule metadata**.

Map only when the team explicitly publishes the **semantic basis, purpose, and uncertainty**, without turning a sorting signal into “bug probability” or “expected damage” via arbitrary arithmetic.

## 8. Confidence in Static Analysis: How Strong Is the Evidence?

Reading a confidence label requires placing it alongside the **kind of evidence**.

### 8.1. Heuristics and Pattern Matching

```java
static void execute(String userInput, Statement stmt)
        throws SQLException {
    String sql = "SELECT * FROM t WHERE name = '" + userInput + "'";
    stmt.executeQuery(sql);
}
```

A detector relying on API/string patterns can spot suspicious locations quickly. Still, you must know whether `userInput` is genuinely an external source, whether it is validated, and whether that line is reachable in real configurations.

**Rule confidence** reflects general trust in that detection style; **finding confidence**, if present, should reflect specific evidence at the reported site.

### 8.2. Dataflow and Taint Traces

A complete path:

```text
HTTP parameter [source]
 -> Controller.readName()
 -> Service.buildQuery()
 -> string concatenation
 -> Statement.executeQuery(sql) [sink]
```

is stronger than a bare “calls executeQuery” notice. However, if `Service.buildQuery` is modeled with an inaccurate summary or ignores a guard, the path may be a **conservative approximation**. An interprocedural trace is not automatically proof of a real exploit path.

### 8.3. Symbolic Execution: SAT, UNSAT, UNKNOWN

Suppose an NPE path condition is encoded as:

\[
\Phi = (input \ne null)\land(clear = true).
\]

A solver may find the model `input="x", clear=true`. If this input matches caller and environment conditions, we have a witness reproducing the NPE in the corresponding example.

| Solver/Result | Interpretation | Must Not Infer |
| --- | --- | --- |
| **SAT** | Error path formula has a solution in the model | All runs fail or the real environment can always realize the solution |
| **UNSAT** | Encoded path is infeasible in the model | All other error paths are also infeasible |
| **UNKNOWN** | Neither SAT nor UNSAT proved | Definitely buggy or definitely safe |
| **Timeout/cutoff** | Problem or path segment was not fully processed | No warning = safe |

Confidence labels displayed by a tool **do not necessarily map one-to-one to the solver outcomes above**. Read the analyzer's contract, scope, and specific trace.

### 8.4. Reasons Confidence Decreases

- Missing callee or library bytecode/source;
- Unresolved reflection, dynamic dispatch, proxies, or plugins;
- Overly coarse heap/alias merging creating spurious data paths;
- Path conditions merged early; loops using widening;
- External inputs modeled too broadly or too narrowly;
- Test/generated code inadequately modeled;
- Races/concurrency outside the model;
- Rule applying sanitizer/sink models out of context.

**Low confidence does not mean low severity.** It is usually a reason to **investigate the evidence** before choosing a fix.

## 9. Severity: Impact Assessment Must Depend on Context

A nullability finding in a utility used only in unit tests has different impact than the same bug halting production order processing. A taint path to a SQL API can have different impact depending on database permissions, accessible data, and exposure point.

### 9.1. Factors Influencing Severity

| Factor Group | Questions |
| --- | --- |
| **Failure behavior** | Crash, corrupt data, leak, integrity loss, RCE, downtime? |
| **Data/assets** | Involves PII, secrets, money, customer data, admin privileges? |
| **Blast radius** | One user, one tenant, multiple tenants, entire service? |
| **Privileges** | Admin-only or public endpoint? |
| **Mitigations** | Boundaries, validation, sandboxing, transactions, rate limits? |
| **Environment** | Test-only, staging, production, feature flag? |
| **Checked property** | Runtime bug, security, reliability, or merely style/maintainability? |

**Do not mechanically sum everything into a “probabilistic severity”.** Severity usually assesses impact and conditions, whereas exploitability, exposure, and confidence should be recorded separately if policy requires.

### 9.2. CVSS, CWE, and Warning IDs

A rule may reference a **CWE** to indicate a security weakness family, or have a security severity score from another methodology. However:

- **CWE** classifies weakness types; it is not a priority or confidence score.
- **CVSS** is a vulnerability severity scoring system using defined metrics; it does not automatically replace assessing a finding within a specific application context.
- A **rule ID** only identifies a tool's rule, not a published CVE/vulnerability identifier.

When a dashboard aggregates “security severity” from multiple sources, clearly record the scale source and avoid collapsing everything into an undefined `severity` field.

## 10. Priority: From Analysis Results to Fix Ordering

A tool may suggest a default priority; a development team needs extra context to decide **which work to do first**.

### 10.1. A Practical Decision Design

```mermaid
flowchart TD
    A["Finding from analyzer"] --> B["Determine impact / severity"]
    A --> C["Examine evidence / confidence"]
    A --> D["Check reachability and exposure"]
    B --> E["Triage and threat/business context"]
    C --> E
    D --> E
    F["Assets, release deadline, fix effort, owner"] --> E
    E --> G["Team priority + next action"]
    G --> H["Fix / investigate / accept risk / suppress with reason"]
```

**Priority** may indicate:

- Needs **immediate action** because production is impacted;
- Needs **early investigation** because potential impact is huge though evidence is weak;
- Should be fixed during refactoring because impact is low;
- Is **time-bound accepted risk** with approval from the risk owner.

Thus, priority can be high **to verify a risk**, not necessarily because a vulnerability is already confirmed.

### 10.2. Illustrative Matrix: Impact × Evidence

| | High Confidence | Low/Unclear Confidence |
| --- | --- | --- |
| **High Severity** | Prioritize prompt remediation or mitigation, with clear evidence | **Prioritize early verification**; do not assume false positive |
| **Low Severity** | Fix per policy/cost, usually backlog-eligible | Check selectively; consider excluding from gate if low-value heuristic |

This matrix is **not a standard scoring formula**. Business exposure, ease of exploitation, cascading consequences, and legal obligations can change the ordering.

### 10.3. Do Not Hide Triage Decisions Inside the Severity Field

If the organization wants to handle `payment NPE` immediately, store:

```text
source severity: Medium
source confidence: High
team priority: P0
reason: ongoing payment failure
owner: checkout team
```

instead of editing `source severity = Critical` and forgetting the original value was overwritten. That is especially important when tracking warning counts over time or upgrading analyzers.

## 11. Rank: Sorting Score Is Not Backlog Order

Some systems use rank to help filter or sort findings. However:

1. **Rank may be precomputed from rule metadata**, not recalculated from production data.
2. **Rank may be a numeric bucket**, not a 1st/2nd position in a list.
3. **Direction and scale can differ**: smaller numbers are more notable in one tool, larger numbers in another.
4. Rank may ignore **real exploitability, exposure, and ownership**, so it cannot replace team priority.

### 11.1. Example on the Same Dashboard

Suppose a dashboard shows:

```text
Finding A: SpotBugs bug rank 3
Finding B: PMD rule priority 1
Finding C: SARIF result.rank 90
Finding D: CodeQL precision very-high
```

There is no basis to enforce fix order `A → B → C → D` or treat all as “critical”. For `D`, the datum is even **precision metadata**, not rank; for `B`, it is **rule priority**, not finding level. Normalize across **distinct dimensions**, with explicit policy, preserving source data.

### 11.2. When Can Rank Be Used?

Rank is useful for **sorting findings within the same tool, version, and configuration** when the tool clearly defines direction/magnitude. Using rank to prioritize across products requires a validated mapping by issue type and context; it may be best avoided if too much meaning is lost.

## 12. A Reproducible Triage Workflow

Suppose CI generates 30 findings from multiple tools. For each significant finding, the workflow:

### Step 1. Identify Exact Source and Versions

Save:

```text
application revision
analyzer and version
rule ID and rule pack version
scan profile / enabled rules
source or bytecode targets
classpath and library models
skips / timeouts / unknown results
```

Without this information, two `High` labels from two runs may not be comparable.

### Step 2. Separate Raw Reported Fields

```text
tool severity      = ?
tool priority      = ?
tool confidence    = ?
tool rank          = ?
rule-level metadata= ?
finding evidence   = ?
team priority      = not yet assigned
```

Fields not emitted by the tool must be left as **unreported**, not auto-filled with defaults.

### Step 3. Open Source and Verify Error Path

For NPE, trace the nullable variable: initialization, guards, reassignments, heap-mutating calls, branch conditions. For taint, trace source → propagation → sanitizer/validator → sink and sink context.

**Ask two questions:** “Is the reported path actually feasible?” and “If feasible, what are the consequences?” These two questions correspond roughly to **evidence/confidence** and **impact/severity**, not a single question.

### Step 4. Check Environment and Scope

Is the code deployed? Is the call path in production or test-only? Is the endpoint public or behind authorization? Are generated/library code adequately modeled? Were there timeouts or suppressed rules?

### Step 5. Classify the Finding

| Classification | Meaning | Action Direction |
| --- | --- | --- |
| **Confirmed** | Evidence of a real error path and matching context | Fix/mitigate, add regression test |
| **Likely** | Plausible path, not yet fully reproduced | Investigate further or apply justified preventive fix |
| **False positive** | Proved no real error path exists in the examined context | Record rationale, refine model/rule, or narrowly suppress |
| **Accepted risk** | Risk may exist, accepted by authorized owner | Record owner, scope, expiration, and compensating controls |
| **Unknown** | Insufficient evidence, missing library/model, or timeout | Do not assume safe; gather further evidence |

### Step 6. Assign Team Priority and Deadline

Use impact, evidence, exposure, business requirements, fix effort, and team capacity. Never use severity alone as an SLA; if a policy blocks high severity, maintain a transparent process for handling false positives/unknowns.

### Step 7. Fix Root Cause and Re-Run

For example, SQL injection must switch to prepared bindings or a context-appropriate equivalent, not merely lowercasing a string to silence the analyzer. For NPE, establish a non-null invariant or handle null on the right path, not just suppress.

### Step 8. Record Evidence and Link Versions

Match findings by rule, code location, method, and trace; line numbers can shift during refactoring or compiler/generator updates. When rule IDs or algorithms change, baseline migration may be needed.

## 13. False Positives and False Negatives: Which Metrics Help?

### 13.1. False Positives Do Not Come Only from Low Confidence

```java
static int lengthIfEnabled(boolean enabled) {
    String s = null;
    if (enabled) {
        s = "ok";
    }
    if (enabled) {
        return s.length();
    }
    return 0;
}
```

On every path to `s.length()`, `enabled == true` and the first `if` assigned `s = "ok"`. An analyzer that merges branches too early may still keep `s=MAYBE_NULL` and warn spuriously. A finding emitted by a rule defaulting to “confidence high” **can still be a false positive** because abstraction lost correlation between branches.

To confirm, prove the **infeasibility of the error-causing path**, rather than lowering the confidence label by intuition.

### 13.2. False Negatives Lie Outside the Severity Table

```java
static int afterUpdate(Box box, ExternalUpdater updater) {
    java.util.Objects.requireNonNull(box);
    updater.clear(box);   // May set box.label = null.
    return box.label.length();
}
```

Suppose `box.label` is known initially non-null. If the analyzer lacks the code/summary of `updater.clear` and assumes the call has **no effect**, it can miss a real NPE. No finding means no **severity/priority/confidence** is displayed; that does not prove no error path exists.

**Warning metrics cannot compensate for coverage and model soundness.**

### 13.3. Distinguishing Measured Precision from Confidence Labels

To evaluate the accuracy of a rule on a verified set of findings, one can use:

\[
\operatorname{Precision}
=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}
=\frac{TP}{TP+FN}.
\]

Where:

- `TP`: true warnings according to ground truth and check conditions;
- `FP`: spurious warnings;
- `FN`: real bugs not reported.

These ratios are **meaningful only for the stated sample set, labeling methodology, and test scope**. If you only verify findings reported by the analyzer, you cannot compute recall because `FN` is unknown. A `confidence=High` label on a rule does not automatically equal `Precision = 90%` in the current project.

## 14. Ingesting Results from Multiple Tools into One Management System

### 14.1. Fields That Should Be Kept Separate

| Group | Suggested Minimum Fields | Purpose |
| --- | --- | --- |
| **Provenance** | Tool, version, rule ID, profile, revision | Reproducibility, upgrade comparison |
| **Original classification** | Verbatim severity, priority, confidence, rank | Avoid losing tool semantics |
| **Evidence** | Source location, path trace, API/model assumptions | Verify true/false defect |
| **Analysis scope** | Targets, dependency models, suppressed, timeouts | Understand limits of conclusions |
| **Normalized fields** | Impact band, evidence band, mapping version | Controlled report aggregation |
| **Workflow** | Team priority, owner, status, due date, rationale | Organize remediation |

### 14.2. Two Mapping Examples: What Not to Do vs. Better Design

**Wrong:**

```text
if sourcePriority == 1:
    normalizedSeverity = CRITICAL

if sourceConfidence == HIGH:
    ticketPriority = P0
```

Because it ignores specific tool definitions, context, and evaluation objectives.

**Better by design:**

```text
preserve raw tool metadata
resolve tool + version + field definition
map impact and evidence separately when justified
record unknown/unreported values
verify reachability and business context
assign team priority with documented policy
```

Not all findings need a single unified score. Sometimes it suffices to **group by rule/category**, then triage important security warnings individually.

### 14.3. Reading SARIF and Issue Trackers for Their Intended Purpose

SARIF transports result data and producer metadata. A platform importing SARIF may decide how to render **level**, **rank**, or its own severity. Another issue tracker may attach `P0–P4` to tickets. **Two systems do not implicitly share one definition of priority.**

When a rule changes its ID or a finding's fingerprint changes, a warning may show up as **new** even though its origin is old. That is a mapping/provenance issue, not an increase in severity or confidence.

## 15. Integrating into IDE, Build, and CI

### 15.1. In the IDE

IDEs usually prioritize **fast feedback**: showing severity icons/underlines, sometimes quick fixes or rule IDs. Readers should open the explanation and trace rather than guessing from colors.

A `warning` in an IDE is not necessarily “less important” than an `error` from another tool. Many warnings are code style, yet there are also security warnings requiring investigation. Read the **rule name, scope, and evidence**.

### 15.2. In the Build

A command like `mvn verify` or `gradlew check` **only runs plugins/tasks already configured**, not automatically all SAST tools. Ensure the scanner receives the right source/bytecode, classpath, and library models; pretty severity or rank numbers mean nothing when critical modules are skipped.

**Do not drive exit codes purely by numeric ranking** of one tool without checking meaning. For instance, `PMD priority 1` and `SpotBugs rank 1` are neither the same unit nor the same policy.

### 15.3. In CI and Quality Gates

A gate may define:

```text
Fail if:
  - scanner task failed, or
  - required scope was not scanned, or
  - any new, confirmed critical security issue exists, or
  - any other organizational policy condition is violated.
```

This is an **illustrative policy**, not syntax of a specific product. A quality gate status of `PASS` only proves **the gate conditions were satisfied**, not that the system is free of out-of-scope bugs.

Separate:

- **Mandatory blocking gate:** verified high-impact bugs or policy-mandated rules.
- **Verification queue:** high severity with insufficient confidence/evidence.
- **Tech debt:** maintainability/style findings ordered by fix value.
- **Analysis gaps:** skips, timeouts, unresolved dependencies, rules not run.

### 15.4. Upgrading Analyzers and Rule Packs

If a new version reports more findings:

1. Lock the **exact same application commit** to compare two tool versions.
2. Record finding counts by original rule, severity, priority, confidence, and rank.
3. Compare **identical targets and exclusions**, checking newly enabled rules or changed models.
4. Match findings by rule, method, location, and evidence—not just line numbers.
5. Investigate whether new findings are **newly detected old bugs**, new false positives, or ranking shifts.
6. Update mappings and baselines after review, preserving raw metadata.

Do not conclude “code quality dropped” just because rank/severity distributions shifted on the same codebase.

## 16. Practice Exercises with Answers

### Exercise 1. Classifying Four Metrics

A finding has:

```text
Severity: High
Confidence: Low
Team Priority: P1
Rank: 12
```

**Question:** Is there a contradiction? Can we automatically infer rank 12 means medium?

**Answer:** No contradiction. Potential impact if real may be high, while evidence is weak; the team may prioritize investigating due to dangerous potential. **Rank 12 cannot be interpreted** without knowing the tool, version, scale, and scoring direction.

### Exercise 2. High Severity, Low Confidence

An analyzer detects a possible customer data leak through a renderer library lacking complete body/summary info.

**Question:** Should severity be downgraded to Low because confidence is low?

**Answer:** No. The two dimensions are independent. Keep the potential impact assessment if it occurs, note insufficient evidence, and **prioritize verifying renderer behavior, entry points, and output context**. After verification, update classification according to policy.

### Exercise 3. PMD Priority

A PMD rule has priority 1, with the finding in a rarely used test fixture. A production NPE warning from another tool has team priority P0.

**Question:** Should the PMD finding be fixed first because both are number 1?

**Answer:** No. PMD priority 1 is a signal from PMD's rule convention, whereas team P0 is the organizational urgency set for a production bug. Look at impact, evidence, and context instead of comparing raw numbers.

### Exercise 4. SpotBugs Bug Rank vs. SARIF Rank

One warning has SpotBugs bug rank 3; another SARIF result has `result.rank = 90`.

**Question:** Which is more important based solely on the numbers?

**Answer:** Do not compare directly. In SpotBugs, smaller bug ranks are usually more notable; in SARIF rank, higher values indicate higher priority per format convention. You also need the same property, target, evidence, and policy. **Never map 3 directly to 3** on the SARIF scale.

### Exercise 5. CodeQL Precision

A query has `precision: very-high`, yet the finding occurs in code confirmed unreachable in the current build/runtime.

**Question:** Can the finding be treated as a definite production bug?

**Answer:** No. Precision metadata describes general expectation for the query, not reachability or executability of each alert in the current environment. Check entry points, build artifacts, guards, and path traces.

### Exercise 6. NPE Finding with Witness

```java
static int f(String s, boolean reset) {
    if (s == null) return 0;
    if (reset) s = null;
    return s.length();
}
```

**Question:** Provide an input that triggers the bug. Does that help confidence or severity?

**Answer:** `f("x", true)` triggers the NPE. The witness strengthens **evidence that an error path exists** (related to confidence); severity still depends on whether the method runs in production, request failure consequences, and how the system handles exceptions.

### Exercise 7. NPE from Lost Correlation

```java
static int g(boolean enabled) {
    String s = null;
    if (enabled) s = "ok";
    if (enabled) return s.length();
    return 0;
}
```

**Question:** Why can a `possible null dereference` finding be a false positive even if the rule is tagged confidence High?

**Answer:** On the path into `s.length()`, `enabled` is definitely true and the prior `if` assigned `"ok"`. An analysis that merges branches and loses correlation may warn spuriously. Confidence metadata does not substitute for proving the control-flow path.

### Exercise 8. Missing Confidence

A result file only has `ruleId` and `level=warning`, with no confidence field.

**Question:** Should it be ingested into the dashboard with confidence `LOW` because it is missing?

**Answer:** No. Store **unreported/unknown**. `warning` is the message level in the format/tool; it does not indicate the likelihood that the finding is a real bug.

### Exercise 9. Deciding Priority

Two findings:

- `F1`: medium-level real bug currently causing production payment failures.
- `F2`: high-impact security risk whose exploit path through a library is unclear.

**Question:** What can be done concurrently instead of forcing a linear order?

**Answer:** Prioritize **remediating/mitigating `F1` immediately** since it has real impact now, while concurrently **investigating `F2` early** due to high potential risk. Backlog decisions need owners, resources, deadlines, and risk policy—not sorting solely by severity or confidence.

### Exercise 10. Comparing Two Analyzer Versions

On the same application commit, tool version A has 14 `High` findings; version B has 23 `High` findings.

**Question:** Does this prove developers wrote 9 additional bugs?

**Answer:** No. The code did not change, so the difference may stem from changes in rule sets, algorithms, models, scope, severity mappings, suppressions, or baselines. Compare on the same commit/config/scope, match individual findings, and verify evidence.

### Exercise 11. SQL Injection and Prepared Statement

```java
String sql = "SELECT id FROM t WHERE name = ?";
try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setString(1, untrusted);
    ps.executeQuery();
}
```

**Question:** If a detector assigns severity High because `untrusted` reaches `setString`, what needs to be verified?

**Answer:** In the example, `untrusted` is bound to a placeholder of a fixed SQL string, not concatenated into SQL syntax. Check the rule/sink model: if the finding claims **SQL text injection**, it may be a false positive. Even so, do not conclude authorization or business correctness is guaranteed.

### Exercise 12. Evaluating Confidence with Metrics

A team verifies 40 reported findings, of which 30 are true and 10 are false. The team has no data on missed bugs.

**Question:** Compute precision on the inspected set; can recall be computed or can all findings in the project be concluded “75% true”?

**Answer:** Precision on the verified set is `30/(30+10)=75%`. Recall cannot be computed because `FN` is unknown. If the 40 findings were not a representative sample, 75% cannot be generalized as the true rate for all project findings; nor does each alert's confidence label equal that rate.

## 17. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| “Severity High means the analyzer is definitely right.” | Severity describes impact; confidence/evidence is a separate dimension. |
| “Confidence High means it must be fixed first.” | Priority also depends on impact, exposure, and operations. |
| “Priority 1 is always equivalent to rank 1.” | No universal conversion; scales and scored subjects differ. |
| “Larger rank numbers are always more severe.” | Tool-dependent; rank directions can even be inverted. |
| “Reading red/yellow colors in the UI is enough.” | Colors and labels are presentation; read the rule ID and trace. |
| “Missing confidence → low confidence.” | A missing field means unreported, not a low rating. |
| “A CodeQL query with precision very-high guarantees every alert is true.” | That is query metadata; individual findings still require verification. |
| “Lower rank after upgrade proves better code.” | May just be changes in algorithm, mapping, rule set, or scope. |
| “Green quality gate guarantees the whole system is safe.” | Gates only evaluate configured conditions and scope. |
| “Lowering severity is the way to fix a false positive.” | Fix the model/rule or narrowly suppress with evidence, rather than masking noise. |

## 18. Checklist Before Concluding on a Finding

1. **What rule is this?** Code, description, error type, and location?
2. **Which tool?** Analyzer, version, rule pack, profile, source/bytecode target?
3. **How is severity defined?** Finding impact, rule category, or message level?
4. **Whose priority is it?** Tool's rule priority or team's backlog priority?
5. **At what level is confidence?** Query/rule metadata, finding confidence, or reviewer estimate?
6. **What direction and scale does rank use?** Is it genuinely that tool's rank field?
7. **Is there error-path evidence?** Source → transformations/conditions → sink or error state?
8. **Is the path feasible at runtime?** Entry point, caller, input, environment, build artifact?
9. **Is analysis scope adequate?** Library models, aliasing, exceptional paths, timeouts, generated code?
10. **What is the consequence if real?** Data, system, users, frequency, and exploitability?
11. **What is the right action?** Fix, investigate, accepted risk, justified suppression, or model fix?
12. **Is provenance stored?** Raw metadata and mapping version for future comparison?

## 19. Summary

1. **Severity** primarily answers **“if real, what is the impact?”**; **confidence** answers **“how strong is the evidence?”**.
2. **Priority** can be a rule label in a tool or a **team work decision**; distinguish them clearly.
3. **Rank** is a tool-convention sorting index that can differ in direction, scale, and calculation; **never treat it as a universal unit**.
4. SpotBugs, PMD, Checkstyle, SonarQube, CodeQL, Semgrep, and SARIF use non-uniform fields and names; comparisons require **exact versions and original metadata**.
5. **Rule-level precision/confidence** is not a per-finding truth probability; traces, path feasibility, and Java semantics must still be examined.
6. **High severity + low confidence** can justify **early investigation**, neither downgrading risk nor prematurely asserting a bug.
7. A verified finding can be prioritized by **exposure, production impact, assets, and policy** differently from the analyzer's default level.
8. When consolidating reports, **preserve original fields**, separate impact/evidence/team priority, publish mappings, and never guess missing values.
9. `PASS` in CI, `0 issues`, or a low rank number **does not** replace checking scope, timeouts, models, and undetected bugs.

**Conclusion:** Reading a Java static analysis warning properly is not about glancing at a “High” label or a number. Separate **consequence level (severity)**, **evidence strength (confidence)**, **work ordering (priority)**, and **tool-specific sorting rules (rank)**, then evaluate them alongside the **error path, versions, scope, and application context**. This distinction helps engineering teams fix critical defects at the right time, verify false positives with evidence, and build trustworthy IDE/build/CI reports.
