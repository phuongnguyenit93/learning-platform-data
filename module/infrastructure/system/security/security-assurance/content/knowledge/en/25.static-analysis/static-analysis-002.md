# Static Analysis Rules

A Java service allows users to search documents by identifier. While adding a feature, a developer concatenates an HTTP parameter directly into a SQL statement. Functional tests with normal data still pass, and code review misses the flaw. A **static analysis rule** configured in the pipeline detects a JDBC call executing a SQL statement built via string concatenation and flags the location for inspection. However, the rule might also warn on a SQL snippet that only concatenates harmless constants, while missing a case where an untrusted value is constructed across multiple functions. Scan output is a **signal for analysis and verification**, not an automatic verdict that every alert is a vulnerability or that every unflagged snippet is safe.

A **static analysis rule** is a **rule used to inspect source code or a static representation of a program without executing the application through full business flows**. The rule specifies what kind of construct, operation, data path, or condition to identify; the analyzer returns findings, source locations, and explanatory details within the scope observable by the rule.

In the **SECURITY_SECURITY_ASSURANCE** module, rules are part of a *security assurance* program: turning security objectives, requirements, and security controls into repeatable checks; retaining inspection evidence, classifying findings, remediating, and re-verifying. **A good rule must answer “what is being checked, by what method, with what limitations, and what evidence permits drawing a conclusion?”**

## 1. What Is a Static Analysis Rule?

A **static analysis** tool can analyze source code, parsed syntax, intermediate representations, control flow, data flow, or relationships between functions to detect patterns of interest.

A **rule** is the unit of policy or detection logic, for example:

- Do not concatenate untrusted input directly into SQL statements.
- Do not use cryptographic algorithms or configuration parameters prohibited by policy.
- Do not place plaintext secrets in source code.
- Do not disable TLS certificate validation in HTTP clients.
- Do not write access tokens, passwords, or sensitive data into logs.
- Inspect certain HTTP call sites with user-controlled URLs to assess SSRF risk.
- Identify sensitive resource-handling paths requiring authorization review.

A rule may serve **code quality**, **memory safety**, **correctness**, **maintainability**, **compliance**, or **security**. Not every static analysis warning is a vulnerability. Teams must distinguish which objective a rule serves and what consequence follows if its condition is violated.

### 1.1. Rule, Scanner, Finding, and Policy Are Not the Same Concept

| Concept | Role | Example |
| --- | --- | --- |
| **Rule** | Describes a pattern or property to inspect | Detect SQL arguments built via string concatenation |
| **Rule pack / ruleset** | Set of rules and accompanying configuration | Security rule pack for Java services |
| **Scanner / analyzer** | Tool executing rules on code or static representations | Analyzes a repository at a specific commit |
| **Finding** | Detection result at a specific location and context | `FIND-SAST-021`, location, rule ID, and message |
| **Risk assessment** | Evaluates whether a finding represents real risk in the application environment | SQL receives HTTP input and reaches DB |
| **Release policy / gate** | Defines when results are accepted, blocked, or require review | Do not deploy if unresolved critical injection flaws exist |
| **Evidence** | Traceable artifacts of scan, review, and retest | Commit, rule version, scan run, artifact, decision |

A scanner completing successfully only proves the tool finished its work within the **configured scope**. It does not by itself prove all security requirements are met.

### 1.2. Why Do Organizations Need Custom Rules?

Default rule packs are useful to start with, but real applications have **specific frameworks, patterns, data models, and business requirements**. For example, a multi-tenant SaaS system must restrict cross-tenant access across APIs, workers, caches, and databases. A generic SQL injection rule does not adequately evaluate tenant authorization logic.

Organizations can build supplemental rules to:

1. Detect internal APIs that must not be called directly;
2. Flag query construction lacking tenant constraints in known modules;
3. Locate secret access from unapproved configuration sources;
4. Prevent a security-filter disabling pattern that previously caused an incident;
5. Enforce cryptography, logging, or permission conventions in a specific framework.

Custom rules must have a **threat model, applicability scope, and test suite**; if overly broad or mismatched with how the architecture actually works, they only create noise and erode developer trust in the tool.

## 2. How Rules Analyze Programs

Not all rules inspect code at the same depth.

| Method | Typical capability | Limitations to recognize |
| --- | --- | --- |
| **Text / regex matching** | Find strings, keywords, simple patterns | Does not understand syntax, aliases, or data flow; prone to false positives |
| **AST pattern matching** | Recognize syntax nodes, function calls, annotations, operators | May miss data passing across multiple variables/functions |
| **Semantic/type-aware matching** | Check types, symbols, bindings, framework APIs | Depends on ability to parse and resolve the project |
| **Control-flow analysis** | Inspect branches, loops, conditions, and feasible execution paths | Accuracy depends on models, dynamic paths, and complexity |
| **Dataflow / taint analysis** | Track data from source to sink, accounting for transformations | May be overly broad or miss sources/sinks/sanitizers |
| **Interprocedural analysis** | Track flows or relationships across multiple functions | Resource-intensive, depends on library models and dynamic behavior |
| **Symbolic / abstract interpretation** | Infer properties across many program states | May require approximations, producing infeasible alerts |
| **Custom organizational rule** | Check internal architecture and conventions | Effective only when the organization defines patterns accurately and verifies regularly |

Some engines combine multiple methods. When selecting a rule, verify **whether the engine truly supports the type of analysis the rule claims**; finding a method name resembling a “sink” does not mean a dangerous data flow to it has been proven.

### 2.1. How Is AST Better Than Regex?

Consider this Java snippet:

```java
logger.info("login rejected");  // Static log content.
logger.info(request.getParameter("token")); // Client data requiring review.
```

A regex searching for `logger.info` will warn on both calls. A syntax-aware rule can recognize that the argument is a `request.getParameter` call and focus more narrowly. Yet if the token is stored in a variable and passed through a helper before logging, a rule based only on single-line syntax may still miss it.

### 2.2. Taint Analysis: Source, Propagation, Sanitizer, and Sink

**Taint analysis** models data of untrusted or sensitive origin and tracks whether it reaches a dangerous action.

- **Source:** point where data enters, such as an HTTP request, header, webhook, queue, or untrusted file.
- **Propagation:** values assigned, concatenated, passed to functions, or transformed.
- **Sink:** operation that can be dangerous when receiving uncontrolled data, such as SQL execution, command execution, file path, HTTP request, or HTML output.
- **Sanitizer / validator:** step proven sufficient to eliminate the dangerous condition **in the specific context**.
- **Barrier / trusted boundary:** condition under which an engine considers data blocked/constrained; must be modeled carefully.

```mermaid
flowchart LR
    S["Source: HTTP request"] --> P["Propagation: variable / helper"]
    P --> X{"Validated, safely transformed?"}
    X -->|"No"| K["Sink: SQL / shell / HTTP / output"]
    X -->|"Yes, context-appropriate"| C["Controlled path"]
    K --> F["Finding requiring triage"]
```

A validator that “limits string length” does not make data safe for every sink. SQL should be parameterized; data written to HTML needs context-aware encoding; filesystem operations need path control; outbound URLs need destination policies. **Do not build a generic sanitizer to declare all data safe.**

### 2.3. Limitations of Static Models

Analysis can err when:

- Reflection, dynamic class loading, or dependency injection obscures calls;
- Interfaces or polymorphism make call targets hard to determine;
- Code generation, macros, or preprocessors alter executable code;
- Authentication/authorization frameworks use special interceptors or annotations;
- Third-party libraries lack source or summaries;
- Native code, runtime plugins, or remote APIs are not covered by the engine;
- Production config and runtime permissions differ from the analysis environment;
- Data or deployment conditions appear only at runtime.

**Absence of findings** may mean no matching pattern exists within the rule's scope—not that no risk exists.

## 3. Structure of a Governable Security Rule

A rule useful for security assurance needs more than a pattern.

| Field | Role | Example |
| --- | --- | --- |
| **rule_id** | Stable identifier, independent of filename | `JAVA-SQL-001` |
| **title / message** | States risk pattern and inspection guidance | “SQL concatenated via string addition before executeQuery” |
| **objective / requirement** | Why the rule exists | `SR-INJ-01`: do not pass untrusted input into SQL as code |
| **language / framework** | Applicability conditions | Java, JDBC |
| **pattern / dataflow model** | Detection logic | String concatenation at executeQuery argument |
| **scope** | Repo, module, directories, and exclusions | Application code only, excluded from generated code per policy |
| **severity** | Technical seriousness of the pattern | ERROR/WARNING per engine |
| **confidence** | Confidence that the result accurately describes a risk | MEDIUM |
| **owner** | Maintainer and false-positive handler | AppSec team |
| **remediation** | Safe fix guidance | PreparedStatement and bind parameters |
| **references** | CWE, internal docs, rule design | CWE-89 or requirement ID |
| **test cases** | Positive/negative code proving rule behaves as intended | Unsafe, safe, edge-case samples |
| **version / changelog** | Trace rule logic changes | Rule pack commit or version |
| **suppression policy** | Reviewed mechanism to dismiss false alerts | Owner, reason, review expiry |

Fields such as `confidence`, `owner`, or `requirements` may reside in metadata or a separate governance system rather than being automatically supported by the scanner. **What matters is having a canonical source and traceability**, not stuffing arbitrary fields into every format.

### 3.1. Severity, Confidence, and Risk Are Not Identical

- Rule **severity** describes the potential impact of the pattern.
- **Confidence** describes the certainty of the analysis result.
- **Business risk** depends on exposure, data, permissions, and actual controls.

A rule with `severity=ERROR` and `confidence=LOW` needs thorough investigation rather than automatically concluding the finding is a vulnerability. Conversely, a high-confidence finding in code running with sensitive privileges may carry priority risk even if default severity is low.

### 3.2. Rule IDs and Versions Must Be Stable

Changing a title, message, or file path should not automatically generate a brand-new rule ID if semantics remain the same. When logic changes significantly, versioning and a changelog are needed; if detection scope or security rationale changes, impact on old findings and the baseline must be evaluated.

A rule that “catches more” after an update can generate numerous findings on old code without any code changes. Dashboards must distinguish **newly introduced code issues** from **newly discovered issues due to rule evolution**.

## 4. Java Example: Rule Detecting Concatenated SQL

This is a good example for understanding the difference between a **pattern-based finding** and **actual risk assessment**.

### 4.1. Code Under Inspection

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.Statement;
import java.sql.SQLException;

class DocumentLookup {
    ResultSet unsafeLookup(Connection connection, String userInput)
            throws SQLException {
        Statement stmt = connection.createStatement();
        String query = "SELECT id, tenant_id FROM documents WHERE id = '"
                + userInput + "'";
        return stmt.executeQuery(query);
    }
}
```

This snippet is problematic because untrusted data is assembled into the SQL statement structure. An attacker could control the value to alter query syntax depending on SQL context and database privileges. The example also has a **JDBC resource management** issue by returning `ResultSet` without properly managing Statement/Connection lifecycle; that is a separate correctness topic.

An AST rule that only inspects string concatenation directly inside the `executeQuery(...)` argument may **miss this example** because the query is concatenated earlier into a variable. A dataflow rule is better suited when tracking data across assignments is required.

### 4.2. Fix Using Parameters and Tenant Scope

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;

class DocumentRepository {
    DocumentView findAccessible(Connection connection,
                                UUID documentId,
                                UUID tenantId) throws SQLException {
        String sql = """
            SELECT id, tenant_id, title
            FROM documents
            WHERE id = ? AND tenant_id = ?
            """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setObject(1, documentId);
            ps.setObject(2, tenantId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return null;
                }
                return new DocumentView(
                    rs.getObject("id", UUID.class),
                    rs.getString("title")
                );
            }
        }
    }
}
```

This is a Java/JDBC example assuming the database driver supports UUID operations as used and `DocumentView` is defined separately in the application. **`tenantId` must come from an authenticated principal or trusted control**, not directly from an arbitrary client header. Object-level permission checks and other sharing rules may still be needed.

A parameterized query prevents data from becoming SQL structure, but **does not by itself prove tenant authorization**. These are two different requirements and two different sets of checks.

## 5. Writing a Simple Rule with Semgrep: Syntax Pattern Detection

The following example uses **illustrative Semgrep rule syntax** for Java: detecting `executeQuery` or `executeUpdate` calls when the argument contains a direct string concatenation.

```yaml
rules:
  - id: java.jdbc.inline-concat-query
    languages: [java]
    severity: WARNING
    message: >-
      JDBC query is built using inline string concatenation at the call site.
      Verify the data source and switch to a parameterized query
      if untrusted input is present.
    pattern-either:
      - pattern: $STMT.executeQuery($LEFT + $RIGHT)
      - pattern: $STMT.executeUpdate($LEFT + $RIGHT)
    metadata:
      category: security
      technology: [jdbc]
      confidence: LOW
      cwe: ["CWE-89"]
      requirement_id: "SR-INJ-01"
```

**This rule is intentionally very narrow:** it only warns on inline string concatenation directly at call sites recognized by the engine. It can warn on concatenating two constants, does not prove data comes from a user, does not detect queries built in variables like `unsafeLookup`, and does not check every API/JDBC wrapper. Its purpose is to illustrate the **strengths and limitations of pattern rules**, not to serve as a complete SQL injection protection rule.

If using another tool version/configuration, verify schema, AST scope, and actual behavior with a rule test suite before enabling a gate. Do not copy examples into production and treat them as comprehensive assurance.

### 5.1. Test Fixture for the Syntax Rule

```java
// ruleid: java.jdbc.inline-concat-query
stmt.executeQuery("SELECT * FROM documents WHERE id=" + input);

// ruleid: java.jdbc.inline-concat-query
stmt.executeUpdate("UPDATE documents SET status=" + rawStatus);

// ok: java.jdbc.inline-concat-query
stmt.executeQuery("SELECT id FROM documents");

// ok: java.jdbc.inline-concat-query
preparedStatement.executeQuery();

// A simple pattern may miss this case.
String sql = "SELECT * FROM documents WHERE id=" + input;
stmt.executeQuery(sql);
```

In the Semgrep ecosystem, `ruleid:` and `ok:` comments are commonly used in test fixtures to mark lines expected to alert or not alert. This is a **test fixture template**, not proof that tests have run on the current project. If a rule misses queries built in variables, change the detection model or add another rule instead of modifying tests to hide the gap.

### 5.2. When to Use a Taint Rule?

If the question is “Does an HTTP request parameter flow to SQL execution?”, a source–sink model may be more appropriate:

```text
SOURCE:
  servletRequest.getParameter(...)
  or untrusted data from request body/queue

PROPAGATION:
  assignment, concatenation, helper methods

SINK:
  Statement.executeQuery(query)
  Statement.executeUpdate(query)

SAFE MECHANISM:
  Parameterize SQL using PreparedStatement / appropriate binding;
  do not treat arbitrary String.replace or length limits as sanitizers.

REPORT:
  State source, data path (if supported by engine),
  sink, and model limitations.
```

This is a **logical description**, not a directly runnable Semgrep config. A real taint rule needs exact source/sink APIs, framework modeling, exclusion conditions, and a test suite covering direct flows, multi-step flows, and safe cases. A rule should not treat a custom-named `sanitize()` function as safe without semantic justification.

## 6. Second Example: Authorization Rule in a Multi-Tenant System

In a SaaS platform, a security requirement might be:

> **SR-AUTH-017:** All document read, download, and export operations must verify the authenticated principal's authorization for both the document and tenant before returning sensitive data.

Some developers write:

```java
// Illustrative only: this query does not constrain tenant by itself.
return documentRepository.findById(documentId);
```

An internal rule could flag `findById` calls in sensitive services to **require review**. However, it must not conclude with certainty that the code lacks authorization:

- Authorization might already be enforced in another service or via a policy layer.
- It could be an administrative operation permitted under separate conditions.
- The method might query only public data.
- Conversely, calling `findByIdAndTenantId` does not prove `tenantId` comes from a trusted identity.

### 6.1. Scoped Architecture Review Rule

A reasonable rule design might look like:

```yaml
rule_design:
  id: "JAVA-TENANT-REVIEW-01"
  description: >-
    Identify document read queries without visible tenant context
    in modules handling sensitive data to require review.
  applies_to:
    modules: ["document-api", "document-export-worker"]
    components: ["service", "repository-adapter"]
  candidate_patterns:
    - "documentRepository.findById(...)"
    - "documentRepository.findAll(...)"
  exclusions_require_review: true
  evidence_required:
    - "authorization-design-review"
    - "negative-cross-tenant-integration-test"
  intended_decision: "NEEDS_REVIEW"
  limitation: >-
    Method name is insufficient to prove authorization correctness/flaws.
    Must inspect identity source, service-account permissions, and code paths.
```

This is an **illustrative design schema**, not a runnable Semgrep/CodeQL rule verbatim. The rule only highlights spots needing review; **negative tests** for user B requesting tenant A's document, export workers, caches, and download URLs provide behavioral evidence.

### 6.2. When Is a Custom Rule Worth Investing In?

Typically worthwhile when:

1. A dangerous pattern has caused an incident or recurs across multiple modules.
2. An important control has stable enough APIs/architecture to write a rule.
3. Matching conditions and exceptions can be clearly specified.
4. A representative set of positive/negative fixtures exists.
5. Findings return concrete fix guidance to developers.
6. Someone owns maintenance as frameworks and architecture evolve.

If it is a one-off edge case or authorization logic depends heavily on runtime data, a review checklist and integration tests may be more effective than an overly complex rule.

## 7. Rule Quality: Precision, Recall, False Positives, and False Negatives

A rule is a detection instrument, subject to both missed detections and false alarms.

| Term | Meaning | Consequence |
| --- | --- | --- |
| **True positive (TP)** | Rule accurately flags pattern/risk within target scope | Needs triage and appropriate handling |
| **False positive (FP)** | Rule alerts, but dangerous condition does not apply | Creates noise, increases review cost |
| **False negative (FN)** | Issue exists in target scope, but rule does not alert | Risk goes undetected |
| **True negative (TN)** | No issue in an evaluated case and rule does not alert | Difficult to measure comprehensively in real code |

**Precision** measures how many alerts generated by the rule are correct:

\[
\text{Precision}=\frac{TP}{TP+FP}
\]

**Recall** measures how many actual issues within the examined scope the rule detects:

\[
\text{Recall}=\frac{TP}{TP+FN}
\]

In practice, it is usually hard to determine `FN` completely because not all real vulnerabilities are known. Thus, evaluating recall typically relies on **ground-truth test suites, labeled code samples, or sampled reviews**, rather than inferring directly from production scanner results.

### 7.1. Trade-Off Example

A rule matching every `Statement.executeQuery(...)` call finds many sites but creates huge noise. Narrowing to `executeQuery("..." + input)` reduces alerts but misses SQL constructed from variables/functions. Taint analysis can find more paths but requires accurate source/sink models and can be resource-intensive.

**No rule simultaneously optimizes precision, recall, and execution cost.** Choose configurations based on assets, risk level, pipeline latency, and triage capacity.

### 7.2. Coverage Is More Than “The Scanner Ran”

Verify:

- Which languages, frameworks, and versions are supported?
- Which modules and paths are scanned?
- How are generated code, test code, vendored libraries, or IaC handled?
- Which vulnerability classes have suitable rules?
- Did analysis run with sufficient dependencies/types to resolve symbols?
- Which rule packs are enabled/disabled, and why?
- Were there parse errors, timeouts, partial scans, or oversized files skipped?
- Were rules tested against actual safe and unsafe patterns of the codebase?

A report of “0 critical findings” says **nothing** about defect classes without rules, unscanned modules, or skipped jobs.

## 8. Designing a Test Suite for Rules

**Rules are also code** and must be tested like other critical control components. Rule tests must accompany the rule version and run whenever logic or the engine changes.

### 8.1. Recommended Test Categories

| Test category | Example | What does it verify? |
| --- | --- | --- |
| **Positive direct** | Concatenate input directly into SQL execution | Rule detects clear case |
| **Positive indirect** | Input through variable/helper before sink | Does dataflow rule catch target case? |
| **Negative safe** | Parameterized SQL | Does not alert if rule targets injection |
| **Negative irrelevant** | String concatenation for normal logging | Does not apply SQL alert to unrelated code |
| **Framework-specific** | Spring MVC, repository, reactive code | Rule understands APIs and conventions in use |
| **Edge syntax** | Method chain, lambda, multi-line, generic, overload | Rule stays stable across coding styles |
| **Cross-file** | Source and sink in different files | Tests interprocedural limits |
| **Rule suppression** | Valid / invalid exceptions | Policy cannot be bypassed |
| **Engine compatibility** | Analyzer version upgrade | Results do not drift unexpectedly |
| **Performance** | Monorepo and large modules | Scan finishes within budget |

Keep test fixtures **small enough to understand**, supplemented with sanitized samples from real bugs. When a rule misses a vulnerability, add a regression test for the rule before adjusting its logic.

### 8.2. Illustrative Expected-Result Table

| Case | Expectation for JDBC inline-concat rule | Reason |
| --- | --- | --- |
| `stmt.executeQuery("..." + userInput)` | Finding | Direct concatenation present |
| `stmt.executeUpdate(prefix + suffix)` | Finding | Syntax matches rule condition, does not prove injection |
| `stmt.executeQuery("SELECT 1")` | No finding | No string concatenation |
| `preparedStatement.executeQuery()` | No finding | Call carries no SQL string in argument |
| `String sql = prefix + input; stmt.executeQuery(sql)` | May be missed | Needs dataflow rule or supplemental review |
| `dbWrapper.execute(sql)` | Not guaranteed | Wrapper is not in the example rule's sink |

If a test case is “expected not to find” only because the rule is not strong enough yet, document it as a **known limitation**, not as “safe.” This principle prevents self-deception when calculating accuracy.

## 9. Finding Triage: From Alert to Substantiated Decision

A static analysis finding must go through evaluation before becoming a confirmed vulnerability or release decision.

### 9.1. Useful Statuses

- `NEW`: newly detected by tool, not yet evaluated.
- `CONFIRMED`: substantiated that the pattern/risk applies.
- `FALSE_POSITIVE`: rule matched erroneously or condition does not apply with evidence.
- `NEEDS_INVESTIGATION`: lacks information about flow or runtime.
- `MITIGATED`: compensating control verified, root cause may remain.
- `FIX_IN_PROGRESS`: remediation underway.
- `VERIFIED_FIXED`: fix tested and matches requirement scope.
- `ACCEPTED_RISK`: risk approved with conditions/time limit per policy.
- `REOPENED`: previous assumption no longer holds or flaw reappeared.

A tool may use different status names, but **unambiguous meaning** must be preserved. “Dismissed” has assurance value only with a reason, decision-maker, and evidence.

### 9.2. Verifying Whether a Finding Has Impact

Triagers should check:

1. Does the rule match the right language/API?
2. Is the data truly untrusted or sensitive?
3. Is there a data path to the sink in the operating build/config?
4. Is there verified authorization, validator, or other control?
5. Is the code packaged and executed in the target environment?
6. Which assets does the vulnerability affect?
7. Is there a safe reproduction or supplemental verification?
8. If fixed, what test proves behavior changed properly?
9. If unfixed, what decision/exception is valid?

Do not conclude false positive solely because a developer says “this code never runs.” Evidence of call paths, config, tests, or deployment scope is required.

### 9.3. False Positives Still Help Improve Rules

A verified false positive may reflect overly broad scope, missing type constraints, or an unmodeled safe helper. Collecting these into test fixtures improves precision without dropping true positives.

Do not delete original findings from history when auditability is needed; use explicit statuses and reasons while preserving traceability to the reporting rule version.

## 10. Suppression, Exceptions, and Baselines

**Suppression** is hiding or not blocking a finding under an approved rule. It does not make the code safe.

### 10.1. Types of Suppression

| Type | Example | Risk |
| --- | --- | --- |
| **Inline suppression** | Directive at a line or code block | Easily abused and forgotten when code changes |
| **File/path exclusion** | Omit a directory from scanning | May hide many real flaws |
| **Rule disable** | Turn off rule in repository | Loses entire coverage for that vulnerability class |
| **Finding waiver** | Approve a specific finding with time bound | Must track owner, expiry, and conditions |
| **Baseline** | Record old backlog to focus on new findings | Backlog easily becomes “invisible” without tracking and SLA |

### 10.2. Good Suppression Rules

An exception should bind:

- Finding fingerprint or rule ID and code location;
- Applicable source/commit/release context;
- Technical rationale and risk assessment;
- Requester and authorized approver;
- Evidence that it is a false positive or compensating control is effective;
- Expiration date or review triggers;
- Remediation ticket if risk remains;
- Narrow scope so unrelated findings are not hidden.

Illustrative record example:

```yaml
suppression:
  id: "SAST-EXC-<id>"
  rule_id: "JAVA-SQL-001"
  finding_fingerprint: "<stable-fingerprint>"
  repository: "<repo>"
  affected_component: "<module>"
  reason: "<technical-analysis>"
  risk_status: "<false-positive|accepted-risk|mitigated>"
  compensating_control_evidence: "<ref-if-any>"
  requested_by: "<owner>"
  approved_by: "<authorized-reviewer>"
  approved_at: "<timestamp>"
  expires_at: "<timestamp>"
  review_triggers:
    - "code-change"
    - "rule-version-change"
    - "environment-exposure-change"
```

This is an **illustrative governance schema**, not a scanner's default suppression format. When an exception expires, reporting/gates must return the finding to review. For high-risk findings, code authors should not self-approve suppressions if policy requires independent review.

### 10.3. Baseline Does Not Mean the Backlog Is Resolved

A policy of “block new findings, manage legacy findings in backlog” can prevent thousands of alerts from halting all delivery. However:

- Known actively exploited vulnerabilities should not be ignored just because they are legacy.
- The backlog needs owners, priorities, SLAs, and a remediation schedule.
- The baseline must bind to commit/rule version and a sound fingerprinting mechanism.
- When rules change, “newly discovered” findings in old code must be reviewed.
- Dashboards must display both **new findings** and **open legacy risk**.

## 11. Integrating Rules into Secure SDLC and CI/CD

A well-governed rule program runs early, repeatedly, and enforces proportionally to risk.

```mermaid
flowchart TD
    A["Threat / requirement / incident"] --> B["Design and test rule"]
    B --> C["Versioned + reviewed rulepack"]
    C --> D["PR / commit scan"]
    D --> E["Findings + coverage metadata"]
    E --> F["Triage / fix / exception"]
    F --> G{"Security gate"}
    G -->|"Pass"| H["Build/release approved"]
    G -->|"Fail or missing evidence"| I["Block or authorized review"]
    I --> D
    H --> J["Monitor findings / rule drift / incidents"]
    J --> A
```

### 11.1. Where to Run?

- **IDE/pre-commit:** early developer feedback, can run fast rules.
- **Pull request:** detects issues introduced in changes and requires fixes before merge.
- **Protected branch:** broader scan with snapshots for audit.
- **Release build:** saves evidence on the exact commit/artifact, confirms policy enforcement.
- **Scheduled rescan:** checks new rules and old code when policy, threat model, or analyzer updates.
- **Incident follow-up:** adds regression rules or tests after identifying systemic flaw patterns.

Scanning repeatedly means little if the same ruleset, scope, and evidence are untraceable or results are ignored. Design where detection adds value and where decisions are enforced.

### 11.2. Illustrative Pipeline

```yaml
# Pseudocode describing logic, not a specific CI execution config.
pipeline:
  - step: "checkout-approved-source"
    output: ["source_commit"]

  - step: "load-reviewed-ruleset"
    output: ["rulepack_version", "rulepack_digest"]

  - step: "static-analysis"
    inputs: ["source_commit", "rulepack_digest"]
    output:
      - "scanner_version"
      - "scan_scope"
      - "findings"
      - "parse_and_execution_errors"

  - step: "risk-triage-and-baseline"
    inputs: ["findings", "approved_suppressions", "risk_policy"]
    output: ["accepted_findings", "blocking_findings", "unknowns"]

  - step: "security-gate"
    requirements:
      - "required_rules_executed_successfully"
      - "coverage_matches_release_scope"
      - "no_unaccepted_blocking_findings"
      - "exceptions_authorized_and_current"

  - step: "archive-assurance-evidence"
    output: ["scan_run_id", "gate_decision", "evidence_manifest"]
```

**Never treat a job that did not run, a parse error, or a timeout as “0 findings.”** Some scanners return non-zero exit codes when finding issues, others on errors or misconfiguration. The pipeline must distinguish **rule findings** from **engine failures**, handling each per policy.

### 11.3. Controls Protecting the Pipeline

1. Rule packs reside in version control with reviews and clear edit permissions.
2. Do not let an untrusted PR simultaneously edit code, rules, and gates to drop checks.
3. CI runners and tokens have least privilege; avoid putting production secrets in scanner jobs if unneeded.
4. Analyzer dependencies and binaries come from permitted sources with controlled versions.
5. Scan reports and audit records cannot be tampered with or swapped with another commit's results.
6. Rule/version/scope are recorded with the release; deployed artifacts match scanned commits.
7. An emergency workflow exists when the scanner fails, rather than an arbitrary `skip-security=true` flag.

Strong rules with weak enforcement can still be bypassed via direct deployment paths.

## 12. From Findings to Release Gate Decisions

Not every finding must block a release. Decisions should reflect **risk, certainty, and policy**.

| Condition | Illustrative action |
| --- | --- |
| Required static analysis did not run or failed | `BLOCK` or `NEEDS_REVIEW`, do not mark `PASS` |
| Clear injection finding with untrusted data path and high impact | `BLOCK` for production per risk policy |
| Finding requiring reachability / applicability investigation | `NEEDS_REVIEW` with owner and deadline |
| Finding verified as false positive with evidence | Record disposition, do not treat as real vulnerability |
| Existing finding with valid, unexpired risk acceptance | `CONDITIONAL_APPROVAL` if policy permits |
| No blocking findings and valid scan coverage | May `PASS` for **SAST criteria**, not implying whole product is secure |
| Artifact, commit, or rulepack mismatches evidence | Re-evaluate, do not apply old results automatically |

### 12.1. Separate Technical Rule Evaluation from Risk Decisions

Scanners generally know which pattern code matches. They may not know if real environment data is sensitive, endpoint exposure, cloud workload privileges, or response capability. Security gates can combine scanner output with asset inventory, threat model, risk triage, and exception decisions.

Do not change rule `severity` to “low” just to turn a pipeline green if risk remains high. To triage as false positive or accepted risk, record separate evaluation fields and corresponding evidence.

### 12.2. New Findings vs Reappearing Findings

When fingerprints change due to refactoring, an old finding may appear as “new.” Conversely, overly broad suppression can hide new code. Correlate rule ID, code path, symbols, data, and reviews to decide if an issue is old or new. Closing and reopening another ticket must not be used to reset remediation SLAs.

## 13. Governing and Maintaining the Rule Set

Static analysis rules are a **security control that must be maintained** alongside the application.

### 13.1. Rule Lifecycle

1. **Proposal:** driven by threat model, security requirement, incident, audit, or policy.
2. **Specification:** define dangerous behavior, source/sink or structure to check, scope.
3. **Design:** select engine, matching technique, severity/confidence, and fix guidance.
4. **Testing:** positive/negative fixtures, framework variants, performance, and known limitations.
5. **Review:** security engineer and framework owner confirm logic/risk.
6. **Pilot/advisory mode:** measure noise, developer acceptance, and coverage.
7. **Enforcement:** enable gate policy by risk tier when confidence is sufficient.
8. **Monitoring:** FP/FN, incident escapes, broken rules, and scan duration.
9. **Update:** versioning, baseline migration, rule change notifications.
10. **Retire:** when APIs are gone, rules are replaced, or semantics no longer fit, retain history.

### 13.2. Behavior When Tool/Engine Versions Change

A new analyzer may alter ASTs, symbol resolution, or taint algorithms, causing finding counts to shift even without code changes. Run rule test suites on the new version, compare baselines, and document detection coverage shifts; do not automatically treat all new findings as code regressions.

### 13.3. Permissions to Modify Rules and Exceptions

If one person can modify source, disable rules, self-approve exceptions, and deploy to production, the gate lacks independence. Establish branch protection, appropriate reviews, access controls, and risk-based audits. Not every rule requires enterprise-wide approval, but rules protecting sensitive data or production privileges should be governed proportionally to impact.

## 14. Security Assurance: What Can Be Proven Using Rules?

A SAST report saying “scan passed” is **one piece of evidence**, not a complete assurance case.

### 14.1. Claim – Argument – Evidence

**Illustrative claim:**

> **CLM-SAST-01:** For the evaluated `document-api` release, dangerous code patterns within the scope of the mandatory security rulepack were analyzed across the corresponding source code and build configuration; findings exceeding policy thresholds were remediated or have valid risk decisions.

This claim **does not assert** the system has no vulnerabilities or that security requirements without rules are satisfied.

**Argument:**

- The rulepack is versioned, reviewed by an authorized party, and tested.
- Scan scope matches the repository/module/commit used to build the release.
- The scanner ran completely, without significant parse errors or missing mandatory rules.
- Results are classified by rule ID, semantics, and risk assessment.
- Findings have owners, remediation status, retests, or exceptions.
- The release decision binds to evidence from the exact source/artifact.
- Risk categories outside SAST scope are addressed via other tests, reviews, or controls.

**Evidence:**

| Evidence ID | Artifact | Supports conclusion | Limitations |
| --- | --- | --- | --- |
| `EV-SAST-01` | Rulepack ID, commit/digest, review | Ruleset is governed | Does not prove rules miss nothing |
| `EV-SAST-02` | Rule fixtures + test run | Rules work on designed cases | Test set may not represent production |
| `EV-SAST-03` | Scanner version, config, source commit, scope | Scan ran on defined inputs | Does not show runtime behavior |
| `EV-SAST-04` | Findings and parse/coverage report | Code patterns detected | Subject to FP/FN and out-of-scope areas |
| `EV-SAST-05` | Triage, review, and finding disposition | Risks were evaluated | Unverified assumptions may remain |
| `EV-SAST-06` | PR fix, rescan, security regression tests | Fix and re-verification performed | Deployment still needs verification |
| `EV-SAST-07` | Release manifest, artifact digest, gate decision | Evidence bound to release | Source scan does not prove artifact matches source |
| `EV-SAST-08` | DAST/pentest/authorization tests | Actual behavior on tested paths | Does not replace all usage scenarios |

### 14.2. Single Scan Record Template

```yaml
static_analysis_assurance_record:
  claim_id: "CLM-SAST-01"
  service: "document-api"
  release_id: "<release-id>"
  source_commit: "<commit-sha>"
  source_scope:
    modules: ["document-api", "document-export-worker"]
    included_paths: ["<path-glob>"]
    excluded_paths: ["<documented-exclusion>"]
    languages: ["java"]
  rulepack:
    id: "JAVA-SECURITY"
    version: "<version>"
    digest: "sha256:<rulepack-digest>"
    reviewed_by: "<rulepack-reviewer>"
    rule_test_run: "<test-run-id>"
  analyzer:
    name: "<tool-name>"
    version: "<tool-version>"
    configuration: "<config-ref>"
    scan_run_id: "<scan-run-id>"
    completed_at: "<timestamp>"
    execution_status: "<complete|partial|failed>"
    parse_errors: ["<errors-if-any>"]
  findings:
    total: "<count>"
    blocking_open: "<count>"
    triage_register: "<finding-records>"
    approved_exceptions: ["<exception-id-if-any>"]
  remediation_evidence:
    pull_requests: ["<change-ref>"]
    rescan_reports: ["<rescan-ref>"]
    runtime_tests: ["<security-test-ref>"]
  artifact:
    digest: "sha256:<artifact-digest>"
    build_run: "<build-run-id>"
  assessment:
    outcome: "<pass|block|needs-review|conditional>"
    limitations: ["<uncovered-risks-or-paths>"]
    reviewer: "<authorized-reviewer>"
    decided_at: "<timestamp>"
```

Values in angle brackets are **placeholders**, not verified data. In particular, `execution_status=complete` is meaningful only when the engine and pipeline truly finished all mandatory checks; a “job success” notice is insufficient if files failed to parse.

### 14.3. Requirement → Rule → Evidence Traceability Matrix

| Security requirement | Rule / check | Expected evidence | What remains unproven |
| --- | --- | --- | --- |
| `SR-INJ-01`: input does not alter SQL structure | JDBC AST/taint rules; code review | Scan + triage + regression SQL test | Unmodeled wrappers and dynamic paths |
| `SR-AUTH-017`: documents not read cross-tenant | Rule reviewing query points + security tests | Permission logic review, negative integration tests | Syntax rules alone do not prove authorization |
| `SR-LOG-03`: secrets not written to logs | Logging source-to-sink rules + tests | Scan + log verification | Library logging behavior and runtime config |
| `SR-CRYPTO-02`: prohibited algorithms not used | Banned API/config rules + review | Scan + config check | Key management and operational config |
| `SR-CI-01`: release controls not bypassed | Workflow/IaC rules + gate enforcement | Policy review, protected branch, audit | Does not prove each app code path is safe |

For critical security requirements, employ **multiple complementary verification methods**. Static analysis excels on definable code patterns, while behavioral testing and design reviews work better for dynamic or business conditions.

## 15. Metrics for Evaluating Rule Program Quality

Simply counting “warnings decreased” is inadequate: alert counts can drop due to fixes, but also because the scanner was disabled, rulesets changed, or code was excluded from scope.

| Metric | What does it ask? | Limitations |
| --- | --- | --- |
| **Rule coverage** | Do critical requirement groups have suitable rules or other methods? | Having a rule does not prove it is accurate |
| **Scan completion / coverage** | Were repos/modules/languages requiring scans scanned successfully? | Must record parse errors and exclusions |
| **Precision on reviewed sample** | Among reviewed alerts, how many are true positives? | Reviewed sample may be biased |
| **Known-case recall** | How many labeled positive test cases did the rule catch? | Cannot measure all real-world flaws |
| **False positive rate** | Does noise slow developers down? | Needs clear denominator and triage status |
| **Time to triage** | How long from finding to initial verdict? | Not equivalent to time to fix |
| **Time to verified fix** | How long from detection to verified fix? | Do not stop at PR merge |
| **Suppression debt** | How many exceptions are active or expired? | May contain significant risks |
| **Rule regression incidents** | How often did a rule miss or false-alert after updates? | Depends on review detection rate |
| **Security escape rate** | Which production bugs should have fallen within rule scope? | Must investigate root cause, not just blame rules |
| **Scan latency** | Is feedback fast enough for devs to use? | Fast does not mean complete |

Stratify by rule ID, severity, confidence, risk level, and service. A low-precision rule can still be valuable if it catches high-impact bugs that are hard to find; route it to a **review queue** rather than hard-gating every match.

## 16. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using simple regex to conclude a vulnerability exists | Many FPs and lack of context | Appropriate AST/dataflow, finding review |
| Treating no findings as no vulnerabilities | Misses ruleless defect classes, config, and runtime | Disclose coverage and combine other checks |
| Conflating severity, confidence, and business risk | Wrong triage and gating | Separate rule metadata from risk assessment |
| Relying only on default rules | Misses custom controls/architecture | Custom rules with threat model and tests |
| Overly broad rules without negative tests | Noise drives developers to turn off scanner | Add safe cases, scope, and review |
| Testing only detectable samples | Misses FPs and known FNs | Use positive/negative/edge fixtures |
| Treating any `sanitize` method as safe for all sinks | Can lead to dangerous false negatives | Verify context-specific semantics |
| Not recording rulepack version | Scan results cannot be reproduced | Version/digest and changelog |
| Changing rules without evaluating baseline | “New findings” misread as code regressions | Compare code/rule/engine versions |
| Turning off rules to lower warning counts | Loss of coverage and hidden risks | Scoped suppressions with owner and expiry |
| Failed scan yet green pipeline | Unverified code gets released | Distinguish scan failure from clean result |
| Using SAST to conclude authorization logic is sound | Business flaws remain | Threat model + negative integration tests |
| Closing findings at PR merge | Deployed build may lack the fix | Rescan, regression tests, verify deployment |
| Letting developers self-approve gate bypasses | Easy to disable security controls | Protected rules/gates and separation of duties |
| Scanning customer code/secrets without protecting reports | Adds exposure risk | Scanner/report permissions, redaction, retention |

## 17. Process for Deploying Static Analysis Rules in an Organization

### Step 1: Select High-Value Security Objectives

Use the risk register, incident history, threat model, and security requirements to pick detection targets—for example: injection, prohibited crypto APIs, secret exposure, sensitive logging, and authorization convention violations in fixed modules.

### Step 2: Choose the Right Analyzer and Method

Identify languages/frameworks, AST/taint capabilities, expected accuracy, scan time, monorepo handling, and evidence formats. Do not select a rule merely for a high severity score if the tool cannot analyze the codebase.

### Step 3: Write Specifications and Test Suites Before Enforcement

Each rule needs a purpose, pattern, scope, false-positive conditions, remediation guidance, positive/negative fixtures, and an owner. Document known limitations.

### Step 4: Pilot and Sample Findings

Use advisory mode for a bounded period to measure quality. Review a sample including both alerts and risky paths the rule might miss. Tune logic where justified.

### Step 5: Integrate into PR and Release Pipelines

Scan before merge, use a governed baseline to focus on new flaws while continuing to work down high-risk backlogs. Once rules reach sufficient quality, enforce gates per policy and risk level.

### Step 6: Build Triage and Exception Workflows

Every finding needs an owner, verdict, evidence, action, and deadline when risk exists. Suppressions need review, scope, and expiry. Avoid unlogged manual decisions.

### Step 7: Link to Assurance and Operations

Tie scans to commits/builds/releases; combine regression tests, DAST/pentesting, configuration/IaC checks, and incident outcomes. When bugs escape to production, ask whether rules/models need fixes or supplemental verification methods are required.

### Step 8: Re-evaluate Periodically and Upon Changes

Upgrading analyzers, frameworks, dependencies, or architectures can make rulesets obsolete. Periodically run rule regression tests, analyze noise and coverage, and update policies as threat models or obligations evolve.

## 18. Static Analysis Rule Assessment Checklist

- [ ] Rule has a stable ID, owner, and managed versioning.
- [ ] Every security rule traces clearly to a risk/threat/requirement or policy.
- [ ] Rule specifies match conditions, language/framework scope, and limitations.
- [ ] Distinguishes syntactic matching, taint/dataflow, and actual risk assessment.
- [ ] Provides specific remediation guidance rather than generic messages.
- [ ] Severity and confidence are not conflated with risk decisions.
- [ ] Has positive, negative, edge-case tests, and documented known limitations.
- [ ] Rules are reviewed when upgrading scanners/engines or changing frameworks.
- [ ] Parse errors, scan exclusions, and rule execution failures are measured.
- [ ] Scan results link to the exact repository, commit, rulepack, and analyzer version.
- [ ] Triage, review, remediation, and retest workflows exist for findings.
- [ ] Suppressions have rationale, owner, reviewer, scope, and expiry.
- [ ] Baselines do not hide high-risk or actively exploited legacy findings.
- [ ] CI/CD gates do not treat scan timeouts/skips as clean results.
- [ ] Permissions control edits to rulesets, workflows, exceptions, and deployments.
- [ ] Rules are not used as a substitute for authorization tests or dynamic verification where needed.
- [ ] Release evidence clearly states both what was checked and what remains uncovered.
- [ ] Rules that missed incidents are updated along with regression fixtures.
- [ ] Scanners and report stores have access controls protecting secrets and sensitive data.
- [ ] Security assurance conclusions state scope, point in time, and residual risk clearly.

## 19. Applied Scenario Questions

### Scenario A: Semgrep Rule Does Not Report SQL Injection

Code builds SQL via string concatenation in a variable, then passes the variable into `executeQuery(query)`. A rule matching only `executeQuery($LEFT + $RIGHT)` reports nothing. Can we conclude the code is safe?

**No.** This is a limitation of syntactic rules. Look to dataflow/taint rules or supplemental code review and testing. Do not classify this test as a “safe negative” merely because the pattern did not match.

### Scenario B: Rule Flags Every `findById` Call

One service reads public data and another reads sensitive documents, both calling `findById`. The rule marks both as ERROR. Is there a way to make the rule more useful?

**Yes.** Scope by module/resource, distinguish purposes, and inspect types and actual controls. Where data is insufficient to conclude, alerts should route to **NEEDS_REVIEW**, paired with negative authorization tests rather than auto-blocking every call.

### Scenario C: PR Disables a Rule Instead of Fixing the Bug

A developer edits the workflow to drop a blocking SAST rule and requests release approval because “the scanner is too noisy.” Is this a valid resolution?

**No, not without proper review and policy.** Triage false positives, tune the rule, or create a scoped, time-bound exception. Changes to rules/gates must be protected by dedicated reviews and permissions, not arbitrary workarounds.

### Scenario D: Rule Pack Changes, Code Does Not

After upgrading the analyzer, finding counts rise. Can all of them be reported as new vulnerabilities introduced by developers?

**No.** Separate code changes from detection changes. Inspect engine/ruleset deltas, run regression tests, triage, and update the baseline under control.

### Scenario E: Green Pipeline Due to Skipped Scan

The SAST job was skipped due to a misconfigured variable. The system still allows deployment because there are zero findings. Is the gate result valid?

**No.** There is no evidence of a completed scan. Separate `NOT_RUN` or `ERROR` from `PASS`, handle per policy, and document any valid fallback decision.

### Scenario F: Rule Detects Logging That Could Leak a Token

A rule flags `logger.info(request.getHeader("Authorization"))`. The developer claims the header is always empty because the gateway strips it beforehand. Can it be dismissed immediately?

**Not sufficient.** Verify gateway architecture, bypass paths, staging/production configs, and potential policy changes. If tokens truly cannot appear in scope, record rationale and evidence; consider changing the code to avoid logging sensitive headers even if gateway assumptions change.

### Scenario G: SAST Has Zero Findings at Release

The security team claims the product meets all security objectives because SAST reports 0. Is this claim accurate?

**No.** SAST checks a set of patterns within configured scope. It does not automatically prove authorization logic, runtime config, incident response, third-party data, or unmodeled flaws. Claims must bind to requirements, coverage, tests, and supplemental evidence.

### Scenario H: Finding Fixed, Yet Production Still Runs Old Artifact

A developer fixes the pattern and rescanning the new commit shows zero findings. A production cluster still runs an image built from an old commit. Can the finding be closed across production?

**No.** Verify artifacts and deployments in scope; source rescan evidence applies only to the scanned version and does not confirm old images were replaced.

## 20. Conclusion

**Static analysis rules** convert dangerous code patterns and modelable security requirements into automated, repeatable, and traceable checks. Effectiveness depends on **accurately defining the target behavior, choosing appropriate AST/dataflow techniques, testing the rules themselves, scan scope, exception governance, and finding handling**.

In **security assurance**, rules are not the end goal. They are part of the chain: **security objective → risk → requirement/control → rules and verification methods → finding → remediation/risk assessment → evidence → release decision**. Trustworthy results require recording the exact commit, rule version, scan scope, tool errors, triage outcomes, and claim limitations; properties static analysis cannot observe must be verified through complementary methods.

**A rule is valuable not because it generates massive alerts or keeps a dashboard green, but because it detects meaningful issues, explains the basis and limits of its results, helps teams fix the right risks, and produces auditable evidence.**
