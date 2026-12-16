# Handling Tool Errors, Incomplete Analyses, and Rule Violations Separately

> **Context:** This lesson belongs to the **Reports and CI** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module covers Java static analysis from source code and bytecode, CFGs, data flow, and abstract interpretation through bug-detection rules and security risks; and guides how to read warnings, identify false positives, and integrate tools into IDEs, builds, and CI. This lesson focuses on how to **read and handle three fundamentally different result categories properly**: tool execution errors, incomplete analyses, and rule violations.

**Core message:** A pipeline can **run a tool successfully and detect source defects**; it can **run yet analyze only partially**; or it can **fail before producing any code evidence at all**. These three situations require different actions. Never equate “no findings” with “completely analyzed and safe”.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **tool execution error**, **incomplete/unknown analysis**, **rule violation**, and **quality gate decision**.
2. Identify operational scanner failures: missing executables, invalid configs, incompatible JDKs, permission errors, malformed reports, inactive plugins, and unavailable external services.
3. Determine what was and was not scanned when dependencies/classpaths are missing, newer classfiles appear, or timeouts, OOMs, or call-graph limits occur.
4. Separate **technical results** from **organizational policies**: rule severity, baselines, suppressions, accepted risks, and pass/fail gates.
5. Triage Java examples of null dereference, multi-layer SQL injection, and resource lifecycles without confusing FPs with incomplete analysis.
6. Design CI reports storing execution status, completeness, findings, provenance, exclusions, and recovery information.
7. Build workflows for **targeted retries**, **preventing accidental fail-open**, and **accountable waivers**.
8. Write decision matrices, checklists, and integration tests ensuring CI never turns scanner failures into “0 issues”.

## 2. Three Information Categories to Distinguish First

### 2.1. Tool execution failure

A tool error occurs when a required scanning component cannot operate according to its operational contract.

Examples:

- Scanner executable or plugin not found;
- Syntax error in rule configuration;
- Incompatible JDK running the analyzer;
- Internal plugin exception;
- Unable to read inputs due to file permissions;
- Unable to reach a mandatory analysis service;
- Unable to write the report in the required format.

What **must not be concluded**: “No source code defects”. The scanner may **never have evaluated** any property at all.

### 2.2. Incomplete/unknown analysis

The scanner may start and even produce findings, yet **part of the scope or a necessary reasoning path was not analyzed sufficiently**.

Examples:

- A module skipped due to an unsupported classfile version;
- Missing dependency bytecode leaving an important call unresolved;
- Interprocedural analysis halting at max call-depth;
- Symbolic execution exhausting time/path budgets;
- Files unintentionally excluded;
- A detector returning `unknown` where a library summary is needed.

What **must not be concluded**: “All unscanned regions are safe”. Nor should findings from scanned regions be dismissed automatically: a **partial scan can still uncover real bugs**.

### 2.3. Rule finding

After a rule runs on analyzed code, it may detect:

- Dereferencing a potentially `null` value;
- An unclosed resource along an exit path;
- Untrusted data reaching a SQL sink;
- A violated style or structural rule.

A finding can be:

- **True positive:** an actual violation of the property/policy;
- **False positive:** the detector flagged an infeasible violation path or misapplied context;
- **Potential/inconclusive:** needs more information to verify.

What **must not be concluded**: “A finding means the tool is broken”. The tool may be working properly when catching a bug and returning a **FAIL** quality gate.

### 2.4. Classification diagram

```mermaid
flowchart TD
    A["Run scanner on specified artifact"] --> B{"Did scanner execute?"}
    B -->|"No"| C["Tool failure: diagnose environment, config, plugin"]
    B -->|"Yes"| D{"Was expected scope analyzed completely?"}
    D -->|"No"| E["Incomplete/unknown: identify gap and cause"]
    D -->|"Yes"| F["Complete under declared model"]
    E --> G["Preserve existing findings + declare gaps"]
    F --> H["Read findings by rule"]
    G --> H
    H --> I{"Do findings violate gate policy?"}
    I -->|"Yes"| J["Policy decision: block or approve exception"]
    I -->|"No"| K["Policy decision: pass within verified scope"]
```

This diagram illustrates the concept. A tool failure can also happen **after some modules have already been analyzed**. In that case, preserve both the **findings collected** and the “run failed/incomplete” status; do not force a run into a single mutually exclusive label.

## 3. Separating Technical Facts from CI Decisions

A well-designed report separates at least four dimensions:

| Dimension | Meaning | Example |
| --- | --- | --- |
| **Execution** | Did the scanner/collector component execute cleanly? | `success`, `failed`, `not_started` |
| **Completeness** | Were mandatory modules, rules, and paths fully processed under the model? | `complete`, `partial`, `unknown` |
| **Findings** | Which rules fired? Have they been triaged? | 2 High, 4 Medium, 1 verified FP |
| **Policy decision** | Does the organization permit merge/release or demand action? | `pass`, `block`, `manual_review` |

One variable `status = PASSED` cannot stand in for all four dimensions.

### 3.1. Same finding set, different CI outcomes

| Execution | Completeness | Findings | Reasonable possible decision |
| --- | --- | --- | --- |
| Succeeded | Complete for scope | No gate-failing findings | Conditional pass within rules/scope |
| Succeeded | Complete | Blocking High finding present | Block for fix/triage |
| Succeeded | Partial | Zero findings | Hold/manual review; do not treat as clean |
| Succeeded | Partial | High finding present | Keep High finding and report coverage gap; usually block |
| Failed | No valid results | No report | Fix tool/CI, rerun; never pass on 0 count |
| Failed late | Partial report saved | Findings present | Preserve evidence and handle failed run separately |

The final decision depends on **criticality, release policy, mandatory scope, and waivers**—there is no one-size-fits-all threshold.

### 3.2. “Complete” is always conditional

Even when a scanner reports **complete**, read the exact scope:

```text
Complete for:
  selected modules
  enabled rules
  resolved dependencies
  configured source/bytecode inputs
  analysis assumptions and budgets
```

“Complete within scope” **does not mean** the entire Java application is proven free of all vulnerabilities. The scanner might lack rules for a business requirement or fail to model runtime-generated code outside its stated scope.

## 4. Tool Errors: Classify Root Causes Instead of Counting Findings

### 4.1. Configuration errors

Hypothetical example:

```text
ERROR: Rule configuration could not be parsed
Key: ruleSet.path
Reason: missing required file
```

This is a **tool/configuration error**, not a Java source violation. Never emit a fake `0 issues` report and pass the gate.

How to handle:

1. Verify config path and schema version;
2. Check whether the file exists in the runner workspace;
3. Check plugin/rule-pack compatibility;
4. Fix config and version the change;
5. Rerun the scanner on the **same artifact** if comparing runs.

### 4.2. Incompatible JDK runtime errors

Example:

```text
Analyzer cannot start on the configured Java runtime
```

This is scanner **runtime compatibility**. It differs from “scanner launched yet failed to parse the application's target classfiles” covered below.

Separate:

- JVM running the CLI/plugin;
- Java toolchain compiling the project;
- Source language level;
- Classfile major version;
- Production JVM.

**Do not assume `java -version` in the terminal reflects every version layer**, as Maven/Gradle can pick a different toolchain and CI runs multiple steps.

### 4.3. Permission/resource access errors

Scanner cannot read the JAR or write the output report:

```text
ERROR: Access denied when reading application.jar
ERROR: Cannot write analysis report
```

This is an infrastructure or permissions failure. Never suppress a rule to make the run “pass”; fix permissions and ensure the artifact source is right.

### 4.4. Internal or external service errors

An internal exception, unavailable API server, or network timeout can halt a scanner. Some tools run locally, while others need a server; identify **service dependencies** and offline modes if available.

### 4.5. Report export/import errors

Even when the engine finds issues, a broken report creation or ingestion step can leave the dashboard blank.

Distinguish:

```text
Analysis engine completed?  YES
Report file generated?      NO / corrupted
CI consumer imported data?  NO
Policy gate evaluated?      NO
```

This is a **pipeline/reporting failure**, not “no violations”. Preserve engine logs and temporary artifacts (per security policy), then fix the export/import step.

## 5. Incomplete Analysis: What Scope Was Lost?

### 5.1. Missing classpath and dependencies

Java scanners need to know related implementations and method contracts. If `library.jar` is missing:

- The call graph may fail to resolve call targets;
- Returns/exceptions/side effects become unknown;
- Interprocedural taint paths may break;
- Some checkers act conservatively, causing false positives;
- Some checkers act optimistically, missing real defects.

No single fixed outcome applies to every engine. Read how your tool models **unresolved calls**.

### 5.2. Unsupported bytecode

A scanner reading Java sources may not support newer classfile major versions in dependencies or outputs. It might:

- Error out and abort the whole run;
- Skip unreadable classes and continue;
- Support partially while logging limitations;
- Yield invalid results if errors are silently swallowed.

If skipped classes hold security sources/sinks or domain logic, those paths cannot be considered analyzed.

### 5.3. Analysis limits

Engines can enforce limits on:

- Maximum time;
- Memory;
- Branches/paths explored;
- Call depth;
- Analysis contexts;
- Loop iterations/solver calls;
- Objects/fields/points-to relations.

When budgets expire, **unknown status** must be preserved explicitly. If the analyzer applies conservative over-approximation, it may still flag issues with extra noise; if it drops unexplored paths outright, false negatives can occur.

### 5.4. Intentional vs. unintentional exclusions

Not every excluded file is a mistake. For instance, a style rule may skip generated code. Yet if a module handling SQL sinks or authorization is excluded, the quality gate must state **which checks were lost**.

A policy-approved exclusion remains a **scope limitation**. Do not hide it from reports when signing off on releases.

### 5.5. Partial scans can still catch real bugs

Suppose:

```text
web-api: complete, 1 SQL injection finding
domain-core: complete, 0 findings
data-access: partial, 12 unresolved calls
batch-import: skipped, unsupported classfile
```

Avoid both extremes:

- “All results are worthless because the scan is partial”;
- “Only 1 finding appeared so the rest is safe”.

Correct conclusion: **An actionable finding was detected in the analyzed region; meanwhile, partial/skipped regions carry no assurance**.

## 6. Rule Violations: Do Not Confuse Them with Scanner Bugs

A **rule finding** is the analyzer's intended output while inspecting code. If the tool finishes and reports a real bug, it may be working **exactly as designed**.

### 6.1. Java example: real null dereference

```java
import java.util.Map;

final class DisplayNameService {
    static int length(Map<String, String> fields) {
        String displayName = fields.get("displayName");
        return displayName.length();
    }
}
```

Assume `fields != null`. With `fields = Map.of()`, `Map.get("displayName")` returns `null` and `length()` throws `NullPointerException`.

A nullability rule may report:

```text
Finding: POSSIBLE_NULL_DEREFERENCE
Source: Map.get("displayName")
Sink: displayName.length()
Condition: key may be absent
```

This is a **technically grounded finding example**. If business rules allow a missing displayName, add a fallback or appropriate return type. If mandatory, validate and return a clear error at the API boundary.

### 6.2. Fix to the contract, not just to silence the scanner

If the contract states “missing name displays `Guest`”:

```java
import java.util.Map;
import java.util.Objects;

final class SafeDisplayNameService {
    static String displayName(Map<String, String> fields) {
        Objects.requireNonNull(fields, "fields");
        String value = fields.get("displayName");
        if (value == null || value.isBlank()) {
            return "Guest";
        }
        return value;
    }
}
```

`String.isBlank()` requires Java 11 or higher. If the contract treats a missing name as an input error, returning `"Guest"` would be **functionally wrong**; throw or return an appropriate domain error instead.

### 6.3. A warning can still be a false positive

```java
static int safeLength(boolean enabled) {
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

Here `enabled` does not change. On every path to `length()`, `value == "ready"`. A path-insensitive analyzer can merge both branches and emit a spurious NPE.

**Classification:** This can be a **technical false positive** after confirming the exact source/bytecode and assumptions. It is neither a tool execution failure nor an incomplete scan merely because a rule over-reported.

### 6.4. Style warnings differ from runtime bugs

A rule flagging missing Javadoc on a private method may be a **genuine style violation** rather than a crash or vulnerability. If team policy does not require it, that is a **policy mismatch**. Do not treat style issues as infra failures, nor as runtime bugs.

## 7. Distinguishing True Positives, False Positives, Unknowns, and Accepted Risks

| Category | Basis of classification | Action |
| --- | --- | --- |
| **True positive** | Feasible path violates property/policy | Fix and test; prioritize by impact |
| **False positive** | Evidence shows reported path infeasible or model misapplied | Improve model, narrow suppression with rationale |
| **Potential issue** | Suspicious path lacking strong enough evidence | Triage further; check callers/guards/heap |
| **Unknown/incomplete** | Missing model, input, budget, or analysis output | Supply data/rerun or approve explicit scope limit |
| **Policy mismatch** | Detector follows rule correctly, yet rule mismatches policy | Adjust rule profile/gate |
| **Accepted risk** | Real issue conditionally tolerated by organization | Assign owner, rationale, expiry, compensating controls |
| **Tool failure** | Scan process did not execute successfully | Fix scanner, environment, output, or report import |

**Never mark an unscanned region as `false positive`**. FP is a verdict on a specific finding against a property; an unknown region lacks evidence to claim safety.

## 8. Interprocedural Java Example: Taint When a Module Is Missing

A simple system:

```text
HTTP request
  -> Controller
  -> QueryHelper.build
  -> Repository.execute
  -> JDBC Statement.executeQuery
```

Illustrative code assuming matching components:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

final class QueryHelper {
    static String build(String userName) {
        return "SELECT id FROM users WHERE name = '" + userName + "'";
    }
}

final class Repository {
    static void execute(Connection connection, String sql)
            throws SQLException {
        try (Statement statement = connection.createStatement();
             ResultSet results = statement.executeQuery(sql)) {
            while (results.next()) {
                System.out.println(results.getInt(1));
            }
        }
    }
}
```

Web layer (requires corresponding Servlet dependency):

```java
static void handle(
        jakarta.servlet.http.HttpServletRequest request,
        java.sql.Connection connection)
        throws java.sql.SQLException {
    String userName = request.getParameter("name");
    String sql = QueryHelper.build(userName);
    Repository.execute(connection, sql);
}
```

**Under SQL injection policy**, this path feeds client-controlled data into SQL syntax via concatenation. With sufficient source/sink models and classpath, the analyzer can warn.

### 8.1. When a module is missing

Suppose the scanner inspects only web and service layers and **lacks implementations of `QueryHelper` or `Repository`**.

Possible behaviors:

1. Engine logs unresolved calls, unable to confirm the sink;
2. Engine applies summaries knowing return depends on arguments and downstream sinks;
3. Engine conservatively preserves unknown status;
4. Engine drops the path silently (false negative risk).

**Check the engine's status before judging.** “No SQL injection findings” with missing modules does not prove SQL safety.

### 8.2. A negative case using a safe API

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

final class SafeRepository {
    static void search(Connection connection, String userName)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, userName);
            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getInt(1));
                }
            }
        }
    }
}
```

`userName` remains untrusted in origin, yet is bound as a **value**, not concatenated into SQL syntax. If a checker warns on SQL injection here, examine library models, sink definitions, or other wrappers—do not immediately disable the rule project-wide.

### 8.3. Two kinds of missing information differ

- **Missing source model:** unaware that `request.getParameter` is a policy-relevant source.
- **Missing propagation/callee model:** knows the source, yet cannot track data through to the sink.

Both cause false negatives, though fixes differ: configure sources/sinks vs. supply callee bytecode/summaries.

## 9. Mind Java Support Levels and Limitations

A scanner may succeed on a set of Java classes yet lack models for:

- Reflection, proxies, or runtime class loading;
- Lambdas/callbacks and dynamic dispatch;
- Native methods/JNI;
- Java modules and classpath/module path subtleties;
- Bytecode emitted by other JVM languages;
- Multi-release JARs picking classes per runtime;
- Code emitted by annotation processors or post-compile bytecode transformers;
- Concurrent access and the Java Memory Model;
- External services and unmodeled libraries.

A **successful tool run** does not imply all of the above were analyzed completely. Nor does a class directory without parser errors guarantee every call and side effect was accurately modeled.

### 9.1. Virtual call example

```java
interface NameProvider {
    String read();
}

static int length(NameProvider provider) {
    String name = provider.read();
    return name.length();
}
```

If an implementation of `NameProvider` can return `null`, an NPE can happen. If the analyzer sees only the interface without resolving implementations, the return may need to be treated as `MaybeNull/Unknown` per contract. Assuming non-null without basis misses bugs.

### 9.2. Concurrency example

```java
final class SharedState {
    static String message = "ready";

    static int length() {
        return message.length();
    }

    static void clear() {
        message = null;
    }
}
```

Two threads reading/writing an unsynchronized static field can cause `length()` to dereference null depending on execution interleaving. A single-threaded nullness checker does not prove thread safety. Read documented thread-modeling assumptions before citing “no findings” as proof.

## 10. A Single Scan Can Produce **Both Findings and Incomplete Status**

This is the critical case most frequently mishandled by pipelines:

```text
Run ID: scan-42
Execution: success at analyzer process level
Analysis completeness: partial

Modules:
  api:        complete
  core:       complete
  repository: partial (missing dependency model)
  batch:      skipped (unsupported bytecode)

Findings:
  - High: possible SQL injection in api->repository flow
  - Medium: possible NPE in core

Unknown:
  - 3 unresolved external calls in repository
  - batch module not analyzed
```

**Proper conclusions:**

- There are **two findings** requiring triage by property/rule;
- Part of `repository` and all of `batch` **were not evaluated sufficiently**;
- If the gate requires full scans of all critical modules, pass criteria are not met;
- Even if no more findings appear in checked modules, never write “0 risks remaining”.

### 10.1. Data can be lost when looking only at exit codes

A custom wrapper:

```text
if command exits with code 0:
    report "PASS"
else:
    report "FAIL"
```

is **insufficient** because each product defines exit codes differently: non-zero may signify tool error, violation threshold exceeded, config error, or policy failure. Code 0 may mean only that the CLI finished, without guaranteeing all rules ran or zero issues exist.

Never force a universal scheme `0=clean; 1=bug; 2=tool error` onto every tool. Read the exit-code contract of the **exact scanner/CLI/plugin version used**.

### 10.2. When the engine dies mid-run

If the scanner wrote a partial report with some findings before crashing:

- Keep findings as **diagnostic data**, while marking the run incomplete/failed;
- Never treat the partial report as a complete list;
- Verify whether the report is structurally valid and traceable to the artifact/version;
- Fix the crash and rerun rather than merging findings and dropping the failure flag.

## 11. A Sound Report Data Model

An internal report (**illustrative** format, not a tool's standard schema) can separate:

```json
{
  "runId": "example-run",
  "artifact": {
    "sourceRevision": "example-commit",
    "binaryDigest": "sha256:example-placeholder"
  },
  "scanner": {
    "engineVersion": "example-version",
    "rulesetVersion": "example-ruleset",
    "configDigest": "example-config-hash"
  },
  "execution": {
    "status": "success",
    "toolErrors": []
  },
  "analysis": {
    "status": "partial",
    "requiredModules": 4,
    "analyzedModules": 3,
    "skippedModules": ["batch"],
    "unknownCalls": 3
  },
  "findings": [
    {
      "ruleId": "POSSIBLE_SQL_INJECTION",
      "severity": "high",
      "reviewStatus": "needs-review"
    }
  ],
  "gate": {
    "decision": "manual-review",
    "reason": "required module was skipped"
  }
}
```

The value `sha256:example-placeholder` **is not a valid production digest**. Real pipelines must record actual byte hashes, versions, rule profiles, and scope.

### 11.1. Fields to preserve outside the UI dashboard

- **Identity:** commit, build job, artifact path/digest;
- **Tool:** engine, plugin, JDK, ruleset/config, model versions;
- **Execution:** start/end, raw exit code, vendor mapping, error logs;
- **Completeness:** required/processed/skipped modules, files/classes, unknowns, timeouts;
- **Findings:** rule, location, trace/evidence, severity/confidence, fingerprint;
- **Triage:** TP/FP/unknown/policy mismatch, owner, waiver expiry if any;
- **Gate:** applied conditions, outcome, and rationale.

**Never store only total finding counts** while discarding skipped-component records. Doing so erases the ability to explain why warning counts shift after tool upgrades.

## 12. Dashboard Notifications and Machine-Readable Reports

A system may generate:

- Console logs;
- Tool-specific JSON/XML/HTML reports;
- SARIF or CI-platform-supported formats;
- Dashboard issue lists and quality gates;
- IDE warnings or pull request annotations.

**Not all formats carry equivalent fields**, and an importer can drop tool-failure/completeness details. For instance, if one format holds findings while an external status variable records a partial scan, the pipeline must **preserve both** without losing status during format conversion.

### 12.1. When using SARIF or other standard formats

Consult **schema/version and tool release documentation**:

- Which fields store findings?
- Are tool notifications and execution metadata recorded?
- Can failed/partial runs be represented?
- Does the CI importer preserve that metadata or display findings only?
- Do source locations match the exact artifact/source revision?
- Are baseline issues distinguished from new issues using reliable fingerprints?

Never infer from successful report parsing that **the entire intended scan scope completed**.

## 13. Policy Across Three CI Event Groups

A suggested policy layout, not a rigid mandate:

| Category | Reasonable default action | Possible exceptions to consider |
| --- | --- | --- |
| **Scanner failed to run** | Block or hold steps relying on scanner for release; fix infra and rerun | Approved bypass with compensating controls and risk limits |
| **Scanner ran partially** | Keep findings; evaluate missing critical scope; hold if full scan mandatory | Time-bounded module/rule waiver with supplemental review |
| **High/critical rule finding** | Triage, fix, or block per policy and exploitability | Accepted risk with owner, justification, and expiry |
| **Non-gating style finding** | Report/backlog without necessarily blocking release | Tune rule profile if policy does not apply |
| **Proven false positive** | Narrow suppression / improve model | Never disable a rule broadly over one FP |
| **Corrupted report import** | Treat as pipeline error; keep original artifact | Re-import; never declare “0 issues” |
| **No findings, valid full scan** | Pass within rule/scope boundaries | Still require tests/reviews for unchecked properties |

### 13.1. Fail-closed vs. fail-open

- **Fail-closed:** when a required check fails to verify conditions, block the action or hold for evaluation.
- **Fail-open:** allow progression when the scanner fails/returns unknown.

In security-critical release flows, fail-closed is usually safer to govern. Organizations may still maintain **emergency release** or waiver paths after risk assessment and approval. What matters is an **explicit decision, not scripts silently swallowing exit codes**.

### 13.2. Do not use “suppress” to fix tool errors

Rule suppression **cannot fix** a plugin failing to start or an unsupported classfile parser. It can only hide findings for that rule—usually making observability worse.

When an analyzer hits an infra failure, fix **operations**; when missing models, fix **analysis/scope**; when hitting violations, address **code or policy**.

## 14. Retries: Valid Only for Specific Failures

### 14.1. Transient failures

For example, a required analysis service temporarily times out or an artifact download glitches. Bounded retries can help when:

- The operation is idempotent or safe to rerun;
- Inputs and configuration remain unchanged across attempts;
- Each new run gets a distinct ID and full logs;
- Backoff and max-retry caps prevent infinite loops.

### 14.2. Deterministic failures

These cases **do not resolve themselves** on blind retries:

- Syntax error in rule config;
- Unsupported Java classfile version;
- Path pointing to a missing workspace file;
- Missing license/edition for a mandatory rule;
- Incompatible parser model.

Fix the root cause and rerun.

### 14.3. Findings are not retryable errors

A SQL injection or NPE finding **does not legitimately vanish** by running the scanner repeatedly. If identical binaries, rules, and configs toggle a finding on and off, investigate **nondeterminism/scan completeness** rather than treating one “pass” as sufficient.

## 15. Distinguishing Scanner CLI Status from CI Stage Status

A pipeline can involve at least three status layers:

1. **Process exit code** of the scanner CLI;
2. **Build/task result** from Maven/Gradle or a wrapper;
3. **CI job/quality gate status** computed by organizational policy.

They may not be identical.

Example:

```text
Scanner engine:
  ran successfully; found 2 issues

Plugin task:
  failed because configured violation threshold reached

CI job:
  FAILED (policy gate)
```

Here the scanner **did not suffer an operational failure**.

Different situation:

```text
Scanner engine:
  crashed before analysis

Plugin task:
  failed to execute

CI job:
  FAILED (tool execution error)
```

Both turn red, yet require entirely different actions.

### 15.1. When does green mislead?

```text
Scanner:
  failed to run

Shell wrapper:
  ignores child exit code

CI job:
  SUCCESS

Findings:
  no report imported
```

This is **misreported status**, not evidence of clean code. Configure wrappers/CI to **preserve scanner failures** while recording accurate error categories.

### 15.2. Never assume universal exit codes

Some scanners exit non-zero when violations exist; others always exit zero when analysis finishes and leave gating to a server. Therefore:

- Read exit-code docs for the **exact tool/version/command used**;
- Never map all non-zero exits to “code violation”;
- Never map all zero exits to “zero issues”;
- Prefer machine-readable run status and findings alongside exit codes when available.

## 16. Sketching a Safe CI Orchestrator

This is **vendor-neutral pseudocode**, not a runnable shell/Jenkins/GitHub Actions script:

```text
artifact = build(project, pinned_toolchain, resolved_dependencies)

if build.failed:
    record(status="BUILD_FAILURE")
    stop_release()

scan = run_analyzer(
    artifact=artifact,
    rules=pinned_rule_set,
    scope=required_modules,
    report=machine_readable
)

if scan.execution_failed:
    record(status="TOOL_FAILURE", logs=scan.logs)
    stop_or_approve_waiver()

validated = validate_report(scan.report)

if not validated:
    record(status="REPORT_FAILURE")
    stop_or_approve_waiver()

record_findings(validated.findings)

if scan.incomplete_for(required_security_scope):
    record(status="INCOMPLETE", gaps=scan.skipped_or_unknown)
    stop_or_approve_waiver()

decision = evaluate_policy(
    findings=validated.findings,
    baseline=approved_baseline,
    suppressions=reviewed_suppressions,
    thresholds=release_policy
)

if decision.blocks:
    record(status="RULE_VIOLATION_GATE")
    stop_release()

verify_deploy_artifact_digest(artifact)
record(status="PASSED_WITH_DECLARED_SCOPE")
```

**Key takeaway:** Findings reports are never discarded even if the pipeline ultimately blocks as incomplete. Meanwhile, `stop_or_approve_waiver` is a policy approval gate, **not automatic permission to proceed on errors**.

### 16.1. A real pipeline can analyze across multiple stages

Example:

```text
checkout
  -> build & test
  -> source lint
  -> bytecode analyzer
  -> taint/full scan
  -> report collector
  -> policy evaluation
  -> artifact promotion
```

Each stage has its own inputs, completion criteria, and reports. **Complete source linting does not replace an incomplete taint scan**, and passing tests do not erase a SQL injection finding.

## 17. Maven/Gradle: Avoid Assuming Plugins Run Automatically

### 17.1. Maven

Reference command:

```text
mvn clean verify
```

This command **does not run every scanner by default**. Only plugin executions/goals configured in the lifecycle or invoked directly execute.

Checklist:

- Did the scanner goal actually run?
- Which plugin/engine version?
- Must it run after `compile` or directly on source?
- Is input in `target/classes`, JAR, or source?
- Does a multi-module aggregator scan child modules?
- Does the report path exist and is it non-empty?
- Was failure due to build/test, scanner error, or finding thresholds?

### 17.2. Gradle

Example:

```text
./gradlew check
```

`check` runs verification tasks **wired into the task graph**; it does not automatically invoke unconfigured plugins.

Verify:

- Whether plugins/tasks are applied;
- Whether task dependencies guarantee compiled classfiles exist;
- Whether source sets and generated code are included;
- Whether the compiling Java toolchain differs from the JVM running Gradle;
- Whether cache keys are accurate and no stale reports are reused;
- Whether `UP-TO-DATE` or `SKIPPED` tasks are valid per metadata;
- Whether outputs/errors and reports were captured.

### 17.3. When reproducing on another machine

Do not share only a screenshot of a green PR. Save **commands, tool versions, reports, dependency snapshots, and artifact hashes** so teammates can reproduce in CI or locally.

## 18. Running on the Exact Source and Bytecode

An easily confused case:

```text
Source: GreetingService.java version B (null guard added)
Bytecode: target/classes/GreetingService.class version A (missing guard)
Scanner: scans bytecode A, reports NPE
Reviewer: opens source B, sees no bug
```

This can be a **version/artifact mismatch**, not a rule false positive.

Verify:

1. Git commit/working tree;
2. Build job and binary creation timestamp;
3. Which classes/JARs the scanner actually read;
4. `javap` on the exact classfile when needed;
5. Source line mapping (`LineNumberTable`) consistency;
6. Artifact hashes between scan and deployment;
7. Whether plugins/classpaths/runtime loaders pick up another class.

### 18.1. Complete analysis of the wrong artifact still fails release assurance

A run can complete with zero findings on JAR B while deployment runs JAR A. Operationally the analyzer succeeded; for the release decision, **the evidence does not apply to the running artifact**.

Hence quality gates must bind to **artifact identity**, not merely a green badge.

## 19. Triaging a Run: Follow Order to Avoid False Inferences

You can apply a ten-step workflow across any CI platform:

1. **Identify the run:** Record run ID, commit, artifact digest, scanner version, and timestamp.
2. **Confirm scanner execution:** Inspect startup logs, plugin/CLI invocation, resource access, process exit.
3. **Check build inputs:** Correct source/bytecode, complete classpath, compatible JDK and plugins.
4. **Verify reports:** File exists, schema parses, generated in current run, no stale cache.
5. **Read completeness:** Module/file/class counts, skipped artifacts, unresolved calls, timeouts, and exclusion flags.
6. **Retain all valid findings:** Even on partial runs, do not discard detected findings.
7. **Triage rule findings:** Inspect rule, sink, source, path conditions, API contracts, runtime semantics, and guards.
8. **Apply release policy:** Baselines, severity, criticality, approved suppressions, waivers, and thresholds.
9. **Specify recovery action:** Fix tool, expand scan, fix code, fix model, or evaluate business impact.
10. **Archive evidence:** Verdict/owner, tests, tickets, tool/version/config, and post-rerun status.

### 19.1. Do not decide from a single final message

Suppose CI prints only:

```text
Job failed: static-analysis
```

You cannot yet tell whether it was:

- Scanner JVM failed to start;
- Dependencies failed to resolve;
- 2 High findings exceeded threshold;
- Output report hit write-permission errors;
- A module went unscanned, failing a mandatory gate;
- Unit tests failed before scanning.

Read **step logs and scanner/plugin contracts**, rather than lumping everything under “tool broken”.

### 19.2. When triage is hard to reproduce

If local scans pass while CI fails, compare:

```text
- Git revision and uncommitted files
- JDK runtime/toolchain, classfile target
- Scanner/plugin/rule-pack versions
- Classpath, dependency versions
- Profiles and exclusions
- Limits: timeout, memory, call-depth
- Scanned artifacts, generated code
- Cache, report paths, baseline
- Operating system/container and environment
```

Finding differences may stem from **different inputs or models**, not necessarily scanner nondeterminism.

## 20. Three Illustrative CI Scenarios

### 20.1. Scenario A — Scanner runs cleanly and catches a real bug

```text
Build: SUCCESS
Scanner execution: SUCCESS
Analysis: COMPLETE for required modules
Findings: 1 High POSSIBLE_NULL_DEREFERENCE
Gate policy: block on new High
CI decision: BLOCK
```

**Correct reading:** This is a *gate violation*, not a tool failure. Engineers must verify the NPE on the exact artifact, fix the code if TP or prove FP; no need to reinstall plugins just because the job is red.

### 20.2. Scenario B — Scanner fails before completing

```text
Build: SUCCESS
Scanner execution: FAILED
Reason: cannot load rule configuration
Analysis: NOT COMPLETED
Findings: NOT AVAILABLE
Gate: NOT EVALUATED
CI decision: HOLD
```

**Correct reading:** There is no basis to say “0 findings”. Fix the config and rerun. If the release goal requires the scan, never auto-pass without a report.

### 20.3. Scenario C — Partial yet holds a finding

```text
Build: SUCCESS
Scanner execution: SUCCESS
Analysis: PARTIAL
  core: complete
  web: complete
  payments: skipped
Findings: 1 Medium in core
Gate: REQUIRES COMPLETE PAYMENTS MODULE
CI decision: HOLD
```

**Correct reading:** The Medium finding needs triage, yet the immediate hold stems from the **mandatory `payments` region going unscanned**. Do not drop the Medium finding when fixing the partial error; nor pass simply because Medium is below threshold.

## 21. Symptom Table and Proper First Responses

| Symptom | Priority category to inspect | Initial response |
| --- | --- | --- |
| Scanner binary not found | Tool failure | Check installation/path/version |
| Plugin does not support host JDK | Tool failure | Switch runtime or upgrade plugin |
| Parser skips 10 newer classfiles | Incomplete/scope gap | Verify classfile support and rescan |
| Rule config fails to parse | Tool failure | Fix config; do not suppress findings |
| Critical dependency unresolved | Incomplete/model gap | Supply classpath/summaries |
| Taint trace reaches SQL sink | Rule finding | Verify source, propagation, sink, safe API |
| Rule flags NPE on infeasible path | Potential FP | Check path conditions, then narrow suppress |
| 0 findings with 2 modules skipped | Incomplete | Do not treat as clean; hold if critical |
| Report has findings but importer breaks | Reporting/tool failure | Keep original report, fix integration |
| Quality gate FAILS on new High | Policy violation | Fix/review finding; scanner may be working |
| Finding exists since baseline | Existing risk | Track and triage; do not auto-delete |
| Dashboard drops warnings after rule off | Scope/policy change | Assess lost TP/FN and change log |
| Scanner times out at 80% | Incomplete, plus possible tool error | Keep partial evidence; rerun with proper budget |
| Source line mismatches bytecode | Version/mapping issue | Verify commit/class/JAR/line table |
| Scanner succeeds, deployed artifact differs | Release provenance failure | Scan/deploy matching artifact |

### 21.1. Error signals can coexist

Sometimes one root issue triggers two downstream effects:

```text
Missing dependency
  -> unresolved calls (incomplete)
  -> taint rule cannot link source to sink (possible FN)
  -> 0 related findings in report
```

Here “0 related findings” is a **symptom**, not proof of safety. A good report preserves the full causal chain.

## 22. Baselines, Suppressions, and Quality Gates Need Separate Rationales

### 22.1. Baselines manage debt; they do not erase bugs

Example:

```text
Existing findings: 25
New findings: 0
Policy: block only new High/Critical
Gate: PASS
```

This can be a **valid policy decision**, yet the 25 old findings still require management. Never rephrase it as “the app no longer has 25 defects”.

Adding a new caller can make an old finding reachable even with an unchanged fingerprint; after substantial code changes, review baseline matching and critical paths.

### 22.2. Suppressions resolve only scoped findings

Example justified suppression rationale:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Location: ReportService.safeLength
Reason: both guards depend on unchanged boolean flag;
        dereference reachable only when value assigned non-null
Evidence: path analysis and regression tests
Owner: reporting-team
Review trigger: changes to either condition or variable assignments
```

If code changes, the suppression must be re-evaluated. A suppression neither fixes an artifact nor fixes a tool failure nor analyzes skipped modules.

### 22.3. Waivers and accepted risks differ from FPs

If a real bug cannot be fixed before release and the organization approves an exception, its status is **accepted risk**, not false positive.

A waiver needs at minimum:

- Scoped finding/rule and artifact;
- Verified risk and impact bounds;
- Authorized approver;
- Compensating controls;
- Expiration and review triggers;
- Remediation or recovery plan.

For **tool failures/incompleteness** in critical modules, waivers must also state *what control was missed* rather than labeling unanalyzed code “low-severity bug”.

## 23. Designing Tests for the CI Pipeline Itself

Beyond Java unit tests, **test the scan orchestrator and configuration** to ensure the pipeline handles statuses properly.

### 23.1. Operational tests to include

| Scenario injected into harness | Expected CI behavior |
| --- | --- |
| Scanner binary missing | Report tool failure, do not pass |
| Rule config syntax invalid | Tool failure, do not count 0 issues |
| Scanner runs, 1 High finding | Findings saved, gate blocks if policy requires |
| Scanner runs, only non-gating style FP | Issue stays in report, need not block |
| Critical module skipped | Incomplete/hold, even with 0 findings |
| Analyzer times out with partial report | Preserve partial findings + incomplete flag |
| Scanner succeeds yet report corrupted | Reporting failure, do not auto-pass |
| CI importer fails to read schema | Reporting failure, keep original report |
| Baseline has 5 issues, 0 new issues | Gate per policy, existing findings remain visible |
| Scanned artifact digest differs from deploy | Release provenance failure, block promotion |

### 23.2. Why test the pipeline?

A team can fix dozens of Java bugs while still shipping a hazardous workflow:

```text
scanner fails
-> wrapper ignores failure
-> no report
-> CI assumes 0 issues
-> deploy
```

This is a **control-plane defect** that application nullability unit tests never catch. Test **failure propagation** and **quality gate semantics**.

### 23.3. No need to mock fixed exit codes for every vendor

In a test harness, simulate **normalized outcomes**:

```text
runOutcome.execution = failed | success
runOutcome.completeness = complete | partial | unknown
runOutcome.findings = [...]
runOutcome.reportValid = true | false
runOutcome.policy = ...
```

Adapters reading vendor-specific outputs and mapping into the internal model are tested separately. This avoids hardcoding “exit code 1 always means High violation” across versions.

## 24. Securing Data Provenance and Access in Reports

Scan logs and reports may contain:

- Internal directory paths;
- Sensitive API names and design details;
- Source snippets and security traces;
- Endpoints, dependencies, or accidentally logged tokens/configs.

Never log secrets or real access credentials just to debug an analyzer. When sharing reports outside the team, enforce appropriate access controls and redaction.

### 24.1. Preserve evidence without over-retaining sensitive data

Recommendations:

- Record artifact digest, tool/rule/config versions, scope, and status;
- Keep enough trace for reviewers to verify;
- Redact tokens, cookies, passwords, accounts, and personal data;
- Enforce report retention and access policies;
- Do not dump all environment variables or CLI secrets into reports;
- On infra errors, record reproducible causes without exposing credentials.

## 25. Practice Exercises

### Exercise 1 — Red job from a bug or from the tool?

CI logs:

```text
Scanner started
Analysis completed
Rule POSSIBLE_NULL_DEREFERENCE: 1 High finding
Policy: new High findings block
Job: FAILED
```

Is this a tool execution failure or a rule violation? What action fits?

### Exercise 2 — Missing report

```text
Scanner process failed to start: executable not found
Analysis report: absent
Dashboard: 0 findings
```

Can you record “0 defects” and pass release? Explain.

### Exercise 3 — Failure during report import

The engine generated a report with 3 findings, yet CI failed to read it due to an incompatible format. Distinguish **analysis result** and **reporting failure**. May those 3 findings be deleted?

### Exercise 4 — Partial yet holds a finding

A scan finished on 9/10 modules; `billing` went unscanned due to unsupported classfiles. Across the 9 scanned modules, there is 1 High SQL injection. State the two independent action streams.

### Exercise 5 — Real null dereference

```java
static int length(java.util.Map<String, String> values) {
    String name = values.get("name");
    return name.length();
}
```

With an empty map, what happens? Is this a finding, tool error, or incomplete? How to fix if the contract requires `name`?

### Exercise 6 — Technical false positive

```java
static int maybe(boolean enabled) {
    String text = null;
    if (enabled) text = "ok";
    if (enabled) return text.length();
    return 0;
}
```

The analyzer reports an NPE at `length()`. Argue whether an actual path causes NPE and classify it.

### Exercise 7 — Incomplete SQL trace

An HTTP source passes through service and repository layers to a JDBC sink, yet the scanner lacks bytecode for `repository`. The report has no SQL injection findings. Can you conclude input is safe? What must be supplied?

### Exercise 8 — SQL bind parameter

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (java.sql.PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, userInput);
    try (java.sql.ResultSet rows = ps.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getInt(1));
        }
    }
}
```

Why is the input still untrusted yet different in SQL-injection semantics from direct string concatenation? Does it prove authorization is right?

### Exercise 9 — Tool runs, parser cannot understand bytecode

The scanner launches normally yet skips all newer Java target classes; the report lists 0 findings. Is this a tool error, incomplete, or clean? Explain how to record it properly.

### Exercise 10 — Green Maven `verify`

A pipeline runs `mvn verify` cleanly, yet shows no evidence of invoking a scanner goal. Can you say SAST ran? Name three things to inspect.

### Exercise 11 — Retry or fix?

Classify two situations:
- An external analysis service fails to respond on one request;
- Rule config is invalid because an option key does not exist.

Which can use controlled retries? Which must be fixed first?

### Exercise 12 — Non-universal exit codes

One scanner exits non-zero on High findings after finishing analysis. Another exits zero with findings and lets a server evaluate the gate. Why is a generic wrapper checking only `exitCode==0` insufficient?

### Exercise 13 — Disabled rule

Dashboard warnings drop from 50 to 20 after the team disables a security rule, with source and binaries unchanged. Can you count 30 bugs as fixed? What status change must be logged?

### Exercise 14 — Baselines do not clear debt

A complete scan has 18 legacy findings in the baseline, zero new findings, and a passing gate. Write one **accurate** conclusion and one **unsubstantiated** statement.

### Exercise 15 — Tool halts midway

The scanner produces 2 findings in module A and times out on module B. CI saves only the 2 findings and displays “scan completed”. Where is the bug? Why must those 2 findings still be kept?

### Exercise 16 — CI reports “FAIL”

A developer sees `CI FAILED` and immediately upgrades the scanner version without reading logs. What could go wrong? What diagnostic steps come first?

### Exercise 17 — False positive or incompleteness?

Case A: An NPE finding exists, yet path conditions prove no runtime path reaches it.

Case B: No NPE finding exists, yet a callee lacks bytecode so its return is unknown.

Classify both cases and their fixes.

### Exercise 18 — Artifact evidence

Source currently has a null guard, while the scanner scanned an older binary lacking the guard and reported NPE. The developer wants to suppress it. What do you verify before deciding?

### Exercise 19 — Policy for a critical module

A critical payment module was skipped, while all other modules scanned completely with zero High findings. Ops wants an emergency release. What data and approvals are required?

### Exercise 20 — Designing the final pipeline record

Propose at least ten fields to retain so an independent reviewer knows whether the scanner ran cleanly, what scope was missed, which findings appeared, and why release passed/blocked.

## 26. Suggested Answers and Reasoning

- **Exercise 1:** The scanner ran and finished. The job failed due to a **policy block on a rule finding**; triage the NPE, fix code if TP or prove FP, and rerun on the exact artifact.
- **Exercise 2:** No. Missing executable means the scanner never analyzed code. Dashboard 0 reflects **missing data**, not 0 defects. Fix installation/paths and rerun.
- **Exercise 3:** The analysis engine found 3 issues; the failure sits in export/import. Preserve the raw report, fix schema/integration, and re-import—never delete evidence or declare clean.
- **Exercise 4:** First, handle the detected High finding. Second, mark `billing` incomplete and fix parser/toolchain support; do not pass release if policy requires scanning billing.
- **Exercise 5:** Empty map makes `get("name")` return null, and dereferencing throws NPE. It is a potential bug/finding, not a scanner failure. If mandatory, validate input and return a clear contract error.
- **Exercise 6:** No feasible path reaches `length()` with `text==null`; `enabled` guarantees `"ok"` was assigned. Grounds for a technical FP once matching binary/semantics are verified.
- **Exercise 7:** No. Missing callees can break dataflow or yield unknowns. Provide full classpath, repository bytecode/summaries, verify source/sink models, and rerun.
- **Exercise 8:** Placeholders and `setString` bind input as a **value**, not SQL syntax. You must still verify authorization, tenant isolation, and business validation.
- **Exercise 9:** Scanner started, yet **analysis is incomplete** due to unsupported classfiles; also log parser/compatibility errors as the cause. Never treat 0 findings as clean.
- **Exercise 10:** No. `mvn verify` runs only configured goals. Check plugin executions/phases/profiles, actual logs, reports, and scanner versions/inputs.
- **Exercise 11:** Transient service errors can use bounded retries with backoff on unchanged inputs. Invalid configs require fixing keys/versions first; blind retries will not help.
- **Exercise 12:** Exit-code semantics are vendor/version-specific. Separate tool execution, analysis status, findings, and quality gate using tested, configurable adapters.
- **Exercise 13:** No. Thirty issues were merely hidden; code did not change. Log config diff, disabled rule, lost findings, increased FN risk, and approver.
- **Exercise 14:** Accurate: “No new findings failed the gate within current scope/rules; 18 existing findings remain in the baseline.” Unsubstantiated: “The project has no remaining security bugs.”
- **Exercise 15:** The CI collector equated partial/timeout with complete. Preserve the incomplete flag and timeout reason; the 2 findings remain valid to triage for module A.
- **Exercise 16:** Changing the engine or rule semantics creates mismatches without fixing the real cause. First check step logs, process exit, build inputs, completeness, findings, report import, and gate policy.
- **Exercise 17:** A is a technical FP if the error path is infeasible. B is incomplete/unknown from missing model/input—**not an FP**. Fix models or supply callee code and re-analyze.
- **Exercise 18:** Check source commit, working tree, binary path, build ID, `javap`, line mappings, and scanned vs. deployed artifact hashes. Warnings on the old binary may be true for that artifact.
- **Exercise 19:** Know which properties the payment module carries, skip reason, unverified risk, compensating controls, approver, expiry, and rollback plan. If policy requires completeness, hold or issue an authorized waiver—never auto-pass.
- **Exercise 20:** Store run ID, commit, artifact digest, JDK/toolchain, scanner/plugin/ruleset versions, config fingerprint, execution status/exit code, completeness, module counts, skipped/unknown details, finding IDs/severities, baseline, suppressions, gate decision/reason, owner, waivers, and evidence links.

## 27. Checklist for Applying in Java Projects

### A. Verifying tool execution

- [ ] Did the scanner/CLI/plugin actually run in this step?
- [ ] Were process exit, logs, and error category recorded accurately?
- [ ] Are the scanner host JDK and Java target compatible?
- [ ] Did rule/model configs parse and load cleanly?
- [ ] Were permission errors or report-import failures prevented from being masked?
- [ ] Were stale caches/reports from another run avoided?

### B. Verifying completeness and scope

- [ ] Are source/class/JAR inputs the exact target artifact?
- [ ] Are classpath, module path, and dependency bytecode complete?
- [ ] Were all required modules/classes analyzed?
- [ ] Are skipped/unsupported items and timeouts explicitly logged?
- [ ] Are unknown/unresolved calls distinguished from safe?
- [ ] Are exclusions and disabled rules disclosed?
- [ ] Were generated code and post-compile transformations considered?
- [ ] Is scanner “complete” interpreted strictly within **the exact rules/scope/models**?

### C. Verifying findings

- [ ] Are findings preserved even on partial runs?
- [ ] Are rule IDs, sources/sinks, traces, or sufficient evidence available?
- [ ] Are TP, FP, potential, and policy mismatch distinguished?
- [ ] Are severity/confidence kept distinct from exploitability and business impact?
- [ ] Were Java semantics, API contracts, and path conditions checked?
- [ ] Were broad suppressions avoided when trying to clear a red gate?
- [ ] Do accepted risks have accountable owners and expiration dates?

### D. CI and release controls

- [ ] Is exit-code mapping verified for the exact tool/version?
- [ ] Are tool failed, report failed, and incomplete scenarios tested?
- [ ] Does the quality gate evaluate findings and completeness independently?
- [ ] Does CI avoid passing when a tool emits no report?
- [ ] Are baselines, suppressions, and rule configs version-controlled?
- [ ] Does the deployed artifact digest match the scanned artifact?
- [ ] Do emergency releases carry waivers, compensating controls, and approvals?
- [ ] Are report data stored, permission-restricted, and properly redacted?
- [ ] Are rerun, triage, rollback, and post-fix verification workflows defined?

## 28. Summary

1. **Tool failure**, **incomplete analysis**, and **rule violation** are distinct axes. One run can yield real findings alongside unscanned regions.
2. **Tool errors** require fixing environment/config/plugins/reporting—never rule suppressions.
3. **Incomplete analysis** requires recording modules, sources/classes/JARs, unresolved calls, timeouts, and limits. “0 findings” in unscanned areas proves nothing about safety.
4. **Rule findings** require triage via Java semantics, sources/sinks, CFGs, path conditions, contracts, and policy. A High finding can block CI while the scanner itself operated properly.
5. **CI status must go beyond pass/fail.** Separating execution, completeness, findings, and gate decisions targets the right root cause.
6. **Exit codes are contracts specific to tool/version**; never assume every non-zero is a bug or every zero is clean.
7. **Partial scans do not invalidate existing findings**, yet do not permit concluding the remaining code is safe.
8. **Baselines, suppressions, waivers, and severity** are governance mechanisms; they neither alter runtime behavior nor supply missing bytecode.
9. **Scanning the exact artifact** is necessary: version drift among source/bytecode/JAR/deploy invalidates release evidence.
10. **Pipeline tests** must cover crashed scanners, skipped classes, timeouts, corrupted reports, violation thresholds, and mismatched artifact digests.
11. **Pass has bounded meaning**: strictly within the defined rules, scope, assumptions, and gate policy—never a guarantee that the whole program has zero risks.

**Glossary:** tool execution failure, analysis incomplete, unknown, rule violation, true positive, false positive, quality gate, pipeline failure, analyzer timeout, unresolved calls, classpath, bytecode version, SARIF, findings report, baseline, suppression, risk acceptance, fail-open, fail-closed, artifact provenance, scan completeness, CI policy.

**Next steps:** Read the documentation for your exact analyzer/plugin version covering **exit codes, report formats, skipping/timeouts, rule severities, and quality gates**. Cross-check against your project's Java contracts, data flows, and bytecode scope; test integration with cases intentionally inducing tool failures, partial analyses, and rule findings separately. Rule names, statuses, and report structures in this lesson are **illustrative examples**, not output specifications or guarantees of any specific product.
