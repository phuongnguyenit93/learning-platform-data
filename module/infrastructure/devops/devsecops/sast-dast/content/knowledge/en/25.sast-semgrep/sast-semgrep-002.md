# Running the First Scan and Reading Alert Locations

## Learning Objectives

After this lesson, you can:

- Explain where Semgrep fits in the **SAST** workflow of the **DEVSECOPS_SAST_DAST** module and distinguish its results from **DAST** testing against a running application.
- Prepare a sample Java source directory and a **local Semgrep rule**, and run the first scan within an authorized scope.
- Correctly read the **rule ID, warning level, message, file path, and start/end line and column** from terminal output, JSON, and SARIF when supported by the tool.
- Open the exact revision of the scanned file, cross-check the highlighted code region, and understand the limits of a **pattern match** before concluding a vulnerability exists.
- Distinguish **accurate pattern detection**, **confirmed vulnerability**, **false positive**, and **false negative**; never turn a zero-findings result into a guarantee that "the application is secure."
- Identify common reasons a scan returns no results: wrong path, non-matching rule, excluded files, wrong language, output failure, or incomplete scan.
- Record evidence safely, assign triage, and use the initial scan output to design feedback in pull requests/CI without blocking builds on unreviewed alerts.

## 1. What Does Semgrep Do in SAST and DAST?

In **DEVSECOPS_SAST_DAST**, the goal is to know how to **choose the right technique** to detect and verify security issues in source code or in a running application. The two groups of techniques complement each other:

| Property | SAST with Semgrep | SAST with CodeQL | DAST with OWASP ZAP |
|---|---|---|---|
| Primary target | Source code / syntactic structure, rules, and dataflow as configured | Code database and syntax/flow analysis queries | HTTP/API and runtime behavior of a running application |
| Running server required? | **No**, for standard local source scans | **No** running app needed, though building/extracting source may be required | **Yes**, or a running HTTP/API target within an authorized scope |
| Typical output | Rule, file, line, column, message, metadata | Rule/query, file/line, optionally dataflow | Endpoint, request/response, alert, and runtime evidence |
| Examples | Risky API calls, misconfigurations, data logging | Request input path reaching an SQL sink | Response missing headers, object-level authorization flaws when appropriate test cases exist |
| Limitations | A rule match does not prove exploitability; can miss complex paths | Model may not understand every framework or business rule | Does not inspect every code path; does not automatically understand all role/tenant logic |

Semgrep can be used to check specific patterns in Java/Spring, JavaScript, Python, YAML, and many other languages depending on the supported parser and rules. **A SAST result is a hypothesis with a location to review**, not an exploited vulnerability by default.

### 1.1. Why Learn with a Small Rule First?

If the first run uses a large security ruleset right away, beginners easily encounter dozens of alerts without understanding:

- Which files did Semgrep actually read?
- Which rule generated the alert?
- Which source revision do the column and line numbers in the result reference?
- Is the tool only matching syntax or tracking data from source to sink?
- Does an alert appearing multiple times mean multiple vulnerabilities?
- Does a result with no alerts mean the code is safe or that the rule did not run?

Therefore, this lab starts with **a simple pattern with predictable output**, then expands to real-world security scenarios and CI.

### 1.2. Minimal Scanning System

~~~mermaid
flowchart LR
    A[Java/YAML files in lab repo] --> C[Semgrep scan]
    B[Local YAML rule] --> C
    C --> D[Terminal findings]
    C --> E[JSON/SARIF if exported]
    D --> F[Read file, line, rule, and hypothesis]
    E --> F
    F --> G[Verify: false positive or issue to fix]
    G --> H[PR review / issue / CI gate per policy]
~~~

The first scan in this lesson works only with **sample code owned by the learner**. Do not use the scanner to scan third-party systems, repositories, or data without authorization; do not put real data, tokens, or passwords into examples.

## 2. Preparing the Environment and Scan Scope

### 2.1. Prerequisites

A learning environment should have:

1. A Bash/PowerShell terminal, read access to the sample code directory, and write access to the chosen report destination.
2. **Semgrep CLI** installed via an organization-approved method; select and record the version, and avoid auto-upgrading the tool between comparisons.
3. An editor that displays **line numbers** and can open files by path.
4. A dedicated lab directory containing no secrets or customer data; a local rule so the first run does not depend on the registry.
5. If exporting/reading JSON: you can use an editor or a tool such as `jq`; `jq` is **not required** to run Semgrep.

Check the CLI first:

~~~bash
semgrep --version
semgrep scan --help
~~~

**Version note:** CLI option names, message formatting, and report export capabilities can vary across versions. Check the help output of the pinned Semgrep version before using scripts in CI. This lesson presents **illustrative practice commands** and does not claim they were executed on the learner's machine.

If the command does not exist, check the installation, executable path, and Python/package environment according to organizational policy. There is no need to install an unverified CLI from an arbitrary source just to complete the lesson.

### 2.2. Assumed Lab Directory

Create **in your own test workspace** the following structure:

~~~text
semgrep-first-scan/
├── demo/
│   └── HelloService.java
└── rules/
    └── first-scan.yml
~~~

In this document, relative paths assume the terminal's current working directory is **semgrep-first-scan**. When running in CI, adjust paths to the actual checkout root; do not copy results from another repository and use them to draw conclusions about the current one.

### 2.3. Java File for a Predictable Finding

Contents of **demo/HelloService.java**:

~~~java
package training;

public final class HelloService {
    public void greet(String userInput) {
        String greeting = "Hello, " + userInput;
        System.out.println(greeting);
    }
}
~~~

Key points to remember:

- Line **6** contains the call **System.out.println(greeting)**.
- This is a **training fixture** with no network functionality and no secrets.
- Printing to the console **does not automatically equal a vulnerability**; an organization may forbid logging sensitive data or using console output instead of a standard logger, but the logging policy and actual data must be inspected.
- We intentionally use an easily recognizable pattern to focus on **reading locations** and **interpreting rules**, rather than debating exploitability.

### 2.4. First Semgrep Rule File

Contents of **rules/first-scan.yml**:

~~~yaml
rules:
  - id: training.java.review-console-output
    languages:
      - java
    severity: WARNING
    message: >-
      Review data written to the console;
      this pattern does not prove sensitive data leakage.
    pattern: System.out.println($VALUE);
~~~

Field explanations:

| Field | Role | Value in example |
|---|---|---|
| rules | List of one or more rules | One rule used for the first lesson |
| id | Rule identifier in results | training.java.review-console-output |
| languages | Languages the parser/rule applies to | java |
| severity | Rule alert-level label | WARNING |
| message | Prompt telling the reviewer what to check | Does not prove data leakage |
| pattern | AST/syntactic expression to match | Call to System.out.println with one argument |
| $VALUE | Metavariable matching the expression at that position | greeting in the Java fixture |

This rule is **not a production security rule**. It does not analyze what data is being written, does not check masking, and does not indicate whether the call is reachable from a request. Its sole purpose is to produce a finding with a clear location so the learner can practice reading output.

### 2.5. Two Input Types That Must Not Be Mixed Up

~~~text
Source file: demo/HelloService.java
    └─ data analyzed by Semgrep

Rule file: rules/first-scan.yml
    └─ defines pattern, ID, message, and severity
~~~

If you edit the **rule** so it no longer matches, the result can disappear even though the source code did not change. If you edit the **source** but accidentally scan the wrong folder, the result also disappears. Therefore, record both **rule version/config and code revision** when comparing scans.

## 3. Running the First Scan

### 3.1. Simplest Command with a Local Rule

At the root of the lab directory:

~~~bash
semgrep scan --config rules/first-scan.yml demo/
~~~

Explanation:

- **semgrep scan**: runs a local scan with the CLI.
- **--config rules/first-scan.yml**: specifies the rule file under test.
- **demo/**: target source scope scanned in the example.
- Semgrep analyzes the code using the Java rule above, without sending requests to any application.

With the fixture and rule exactly as documented, expect **one alert at demo/HelloService.java, line 6**. Actual terminal formatting depends on the version, colors, how the CLI renders messages, and the rule config.

### 3.2. Simplified Illustrative Terminal Output

~~~text
Scanning demo/ with rules/first-scan.yml

demo/HelloService.java
  rule: training.java.review-console-output
  line: 6
  code: System.out.println(greeting);
  severity: WARNING
  message: Review data written to the console ...

Illustrative summary: 1 finding
~~~

**This is simulated output for learning how to read results**, not verbatim stdout from a specific Semgrep version. The real way to verify is to run the command on your fixture and cross-check **rule ID, file, line, and code snippet**.

### 3.3. If the Command Does Not Produce Expected Results

Do not rush to conclude the program has no issues. Check sequentially:

1. The terminal is at the exact root of the sample workspace.
2. Both files have the exact names/extensions: **HelloService.java** and **first-scan.yml**.
3. The Semgrep CLI starts properly and the rule syntax parses cleanly.
4. The file is inside **demo/**, not in a different folder.
5. The Java line is still **System.out.println(greeting)** and has not been altered.
6. The rule specifies **languages: java** and the exact method name.
7. No exclude rule or hidden config prevents the file from being scanned.
8. The tool actually completed without timing out, crashing, or performing a partial scan.

When investigating, record the **command, version, rule path, target path, and error message** (with sensitive data redacted) rather than taking only a screenshot of the alert count.

### 3.4. Do Not Confuse Exit Codes with Finding Counts

CLI modes can return different exit codes depending on flags and versions. Some modes return technical success even when findings are found; certain options/modes cause the job to return non-zero according to alert policy. Therefore:

~~~text
Process succeeded             ≠ no findings
Process failed                ≠ vulnerability confirmed
Report contains 0 results     ≠ entire application is secure
File output exists            ≠ every source file was scanned
~~~

For the first scan, prioritize **confirming the rule ran and reading the output**. When integrating into CI, separate **scan health failure** from **security policy gate**; do not set a rule like "non-zero exit code = vulnerability detected" without verifying the CLI semantics.

## 4. Reading Alert Locations in Terminal and Editor

### 4.1. What Questions Does a Finding Answer?

When an alert appears, read it in order:

1. **Rule ID:** Which rule was applied and what hypothesis is it testing?
2. **File path:** Relative path to which source root?
3. **Start line/column:** Where does the code region matched by the rule begin?
4. **End line/column:** Where does the matched region end? It may span multiple lines.
5. **Message/severity:** The rule's explanation and label; not yet a triaged priority.
6. **Code context:** Where does the value come from, in which method does it run, and is it protected by a guard, sanitizer, or another policy?
7. **Revision/scan ID:** Is the open file the exact file that was scanned?

With the sample fixture:

~~~text
finding
  check_id: training.java.review-console-output
  path: demo/HelloService.java
  start: line 6, column at the System.out.println call position
  message: Review data written to the console...
  severity: WARNING
~~~

You open **demo/HelloService.java**, turn on line numbers, go to line **6**, and read the **greet method** and the **userInput** parameter. Looking only at a single highlighted line without reading context easily leads to wrong conclusions.

### 4.2. Diagram of the Path from Alert to Code

~~~mermaid
flowchart LR
    A[Terminal/JSON: file + start line] --> B[Scanned repository root]
    B --> C[demo/HelloService.java]
    C --> D[Line 6: System.out.println]
    D --> E[Read greeting variable and userInput source]
    E --> F[Check against logging policy and sensitivity]
    F --> G[Review / fix / justified false positive]
~~~

**A flagged line is not always the line that creates the risk.** With dataflow rules, the primary location may be at the sink while source and propagation steps live in other files. The simple Semgrep rule in this lesson has only **a single pattern match**, with no dataflow yet.

### 4.3. Columns Do Not Match Displayed Character Indices in Every Editor

When comparing columns:

- Semgrep typically emits start/end positions from the parser and output format.
- Editors can count columns differently when **tabs, Unicode characters, or transformed source** are present.
- Many report formats use start/end positions over a source region.
- A rule matching a multi-line expression will have different **start line** and **end line** values.

If the column does not align strictly due to tabs or encoding, prioritize matching **file, revision, line, and AST match**. Do not manually shift locations in SARIF or edit line numbers to "make them look right" without verification.

### 4.4. When Multiple Alerts Appear on the Same Line

A single Java line can simultaneously:

- Log data;
- Concatenate SQL strings;
- Call a risky API;
- Violate a security-related style rule.

**File + line is not a unique issue ID.** Keep the rule ID, finding semantics, context information, and source-to-sink flow when available. Do not merge two alerts into one vulnerability solely because they share a line.

### 4.5. When a File Has Changed After the Scan

~~~text
Scan revision c100: HelloService.java:6
Developer adds 12 lines: HelloService.java:18
Current PR checkout: c101
~~~

If a report from `c100` is opened against `c101` source, the alert can point to the wrong place. When triaging a PR or baseline finding, you must know the **commit SHA, tool/rule version, and source root**. Especially with SARIF reports uploaded to code review, annotations may fail to appear properly on the diff when files are renamed, lines shift, or the scan does not match the commit.

## 5. Exporting JSON to Read Structured Results

### 5.1. Export Command

At the lab root:

~~~bash
semgrep scan --config rules/first-scan.yml \
  --json --output semgrep-results.json demo/
~~~

The file **semgrep-results.json** holds machine-readable results if the scan completes and exports successfully. It may also contain metadata about scan errors, statistics, or version-dependent fields. Do not check only whether the file exists; verify the command exit status and valid content.

**PowerShell:** Multi-line examples above are written in **Bash** (backslash line continuation). On Windows PowerShell, run it on a single line:

~~~powershell
semgrep scan --config rules/first-scan.yml --json --output semgrep-results.json demo/
~~~

Forward-slash paths work in many cross-platform CLIs; if your terminal setup handles them differently, use the appropriate paths and verify the actual file. The command writes the report file only into the lab workspace; do **not** overwrite an important artifact from a previous scan while it still needs triage.

### 5.2. Simplified JSON Example

~~~json
{
  "results": [
    {
      "check_id": "training.java.review-console-output",
      "path": "demo/HelloService.java",
      "start": {
        "line": 6,
        "col": 9
      },
      "end": {
        "line": 6,
        "col": 37
      },
      "extra": {
        "message": "Review data written to the console; this pattern does not prove sensitive data leakage.",
        "severity": "WARNING"
      }
    }
  ]
}
~~~

**This is a simplified illustrative JSON**, not verbatim output from a specific Semgrep version; end columns and extra keys must be taken from real output. Do not use the example to substitute for actual scan results or claim the CLI ran on a machine.

| JSON path | Interpretation |
|---|---|
| results | Array of reported findings |
| results[].check_id | Source rule ID |
| results[].path | File path as emitted by the exporter |
| results[].start.line / .col | Start position |
| results[].end.line / .col | End position |
| results[].extra.message | Rule explanation |
| results[].extra.severity | Source notification level |

Semgrep may include additional fields such as metadata, snippets, or other information depending on scan type. Rely on the **actual file**, and do not assume every optional field is always present.

### 5.3. Quick Inspection with jq If Installed

~~~bash
# Run on the lab's own report. jq only reads and prints data.
jq -r '
  .results[]
  | [
      .check_id,
      .path,
      (.start.line | tostring),
      (.start.col | tostring),
      (.extra.severity // "UNKNOWN"),
      (.extra.message // "")
    ]
  | @tsv
' semgrep-results.json
~~~

The command above is useful for printing a **rule | file | line | col | severity | message** table. However, messages or code snippets in real reports may contain sensitive data from source; **do not print them verbatim into public CI logs** without checking permissions and data-redaction policy.

If `jq` is unavailable, open the JSON in an editor and search for **"results"**, **"check_id"**, or **"path"**. For long outputs, do not scan findings manually one by one—use a parser and preserve the original report.

### 5.4. Distinguishing Types of "No Results"

| Case | What is known | What is unknown |
|---|---|---|
| `results` is an empty array, full scan | The rule ran and did not match within the scanned scope | Other rules, other languages, and runtime behavior |
| `results` is empty because the rule did not load | No signal from the expected rule | Whether the code violates that pattern |
| JSON file was not created | Report export failed or job did not run | Actual finding count |
| Report has `errors`, partial scan | Only part of the code may have been evaluated | Parts lacking coverage |
| Scanned only `demo/` in a large repo | Scope restricted to `demo/` | Everything outside `demo/` |
| Stale report from another commit | Results belong to an older revision | Current code state |

**Do not turn an UNKNOWN result into 0.** A pipeline that lets the scanner fail while still reporting "no findings" creates a false sense of security.

## 6. Exporting SARIF and Understanding Limits of Pull Request Annotations

### 6.1. When to Use SARIF?

**SARIF 2.1.0** is an interchange format for static analysis results. It is useful when a code-scanning/CI platform can ingest the report and display findings at source locations. With Semgrep, check the help of the **pinned CLI** before exporting SARIF:

~~~bash
semgrep scan --config rules/first-scan.yml \
  --sarif --output semgrep-results.sarif demo/
~~~

**PowerShell, same command on one line:**

~~~powershell
semgrep scan --config rules/first-scan.yml --sarif --output semgrep-results.sarif demo/
~~~

Do not assume every platform automatically displays inline comments as soon as a SARIF file exists. The consumer may require **an upload that matches permissions, repository, commit, category, path mapping, and product limits**.

### 6.2. SARIF Fields Commonly Inspected

~~~text
version
runs[]
  tool.driver.name
  tool.driver.rules[]
  results[]
    ruleId
    level
    message.text
    locations[].physicalLocation.artifactLocation.uri
    locations[].physicalLocation.region.startLine
    locations[].physicalLocation.region.startColumn
    codeFlows[] when supported by producer
    fingerprints / partialFingerprints when present
~~~

Semgrep JSON and SARIF have **different schemas**. Specifically:

| Item | Semgrep JSON (typical) | SARIF 2.1.0 |
|---|---|---|
| Rule ID | results[].check_id | runs[].results[].ruleId |
| File path | results[].path | artifactLocation.uri |
| Start line | results[].start.line | region.startLine |
| Start column | results[].start.col | region.startColumn |
| Message | results[].extra.message | result.message.text or schema-allowed message form |
| Level | extra.severity | result.level or rule metadata; no universal business-severity mapping |

**Do not alter locations or severities during conversion just to make a report "look reasonable."** If the producer emits no `codeFlows`, do not fabricate a dataflow path. If the consumer cannot map files, fix the root/commit/path at the source or use a summary instead of pinning a wrong line.

### 6.3. Example of Reading a SARIF Location Region

~~~json
{
  "ruleId": "training.java.review-console-output",
  "level": "warning",
  "message": {
    "text": "Review data written to the console."
  },
  "locations": [
    {
      "physicalLocation": {
        "artifactLocation": {
          "uri": "demo/HelloService.java"
        },
        "region": {
          "startLine": 6,
          "startColumn": 9
        }
      }
    }
  ]
}
~~~

**This is only an illustrative result fragment**, not a complete SARIF file; a valid SARIF file also includes **version, runs, tool**, and schema-defined structures. The level value **warning** does not automatically equal HIGH/CRITICAL in a risk management system.

### 6.4. Is the Alert Location Inside the Diff?

In a PR, separate:

1. **Finding source location:** the code segment identified by Semgrep/CodeQL.
2. **Changed lines in the diff:** the code lines the developer just added, deleted, or modified.
3. **Business relevance:** does new code open a call path into an old sink or alter authorization checks?

A finding can be strongly relevant to a PR even when the primary location is in an **unchanged file**, especially for dataflow rules. If the platform does not allow commenting on that line, place it in a **PR summary or linked code-scanning alert**, without altering the original location.

### 6.5. Preserve Provenance to Avoid Double-Counting

A finding needs at least:

~~~text
repository + source revision + tool/version + ruleset/config
+ rule ID + file/location + scan run ID
+ triage status + owner + evidence reference if any
~~~

Do not use file + line as a unique ID across scans: adding a line at the top of a file or renaming a file changes the location. When comparing multiple scans, use compatible fingerprints/identities and a review step when the issue semantics change.

## 7. From Match Location to Triage Decision

### 7.1. Workflow for Inspecting a Finding

With a Semgrep alert, do not evaluate only a single highlighted line. Follow this workflow:

~~~mermaid
flowchart TD
    A[Semgrep reports rule + file + code region] --> B[Verify scan run, rule, and revision]
    B --> C[Read code at start/end and callers]
    C --> D{Does rule match syntax or track flow?}
    D -->|Pattern| E[Check whether pattern is truly risky in this context]
    D -->|Dataflow| F[Check source, propagation, sink, guard/sanitizer]
    E --> G[Assess reachability, data, and policy]
    F --> G
    G --> H{Is evidence sufficient for a conclusion?}
    H -->|Yes| I[Confirmed issue or justified false positive]
    H -->|Not yet| J[NEEDS_REVIEW / INCONCLUSIVE + missing questions]
    I --> K[Owner + fix/test or controlled suppression]
~~~

### 7.2. Table of What Must Be Proven

| Question | For the lab console-output rule | For a suspected real injection rule |
|---|---|---|
| What pattern does the rule detect? | Call to `System.out.println` | Input concatenated/passed into an SQL/shell sink |
| Where does the input come from? | `greet(userInput)`, then `greeting` | Request/header/body/database/env? |
| Why might the data be dangerous? | If it holds secrets/PII and logs are accessible to unauthorized roles | If input affects syntax or commands |
| Are there protective controls? | Redaction, logging policy, log access control | Parameter binding, allowlist, context-appropriate sanitizer |
| Is there an execution path? | Who can call `greet`? | Which endpoint/feature flag/guard leads to the sink? |
| What evidence is sufficient? | Logging policy + actual data types + log path | Flow review, appropriate isolated test, not just the pattern |
| Next action? | Use standard logger/policy or record why it is not a violation | Fix code, add regression test, assess impact |

**The Rule ID answers "what did the tool see?"; a confirmed issue answers "what security problem actually exists?"** Do not conflate the two questions.

### 7.3. Three Different Conclusions for the Same Alert

Rule **training.java.review-console-output** matched line 6 accurately. Yet after review:

**Case A — Risk requiring action:** A real version of `greet` is used with sensitive identifiers, and logs are sent somewhere readable by unauthorized roles. Review logging policy, data classification, access permissions, masking, and fix.

**Case B — Pattern accurate, data-leakage hypothesis false:** The code only prints a fixed public string in a demo environment with no sensitive data. The rule still detected the call accurately; if the rule's goal is "review console output," the result is a **valid review task** that may not become a security vulnerability. Record the rationale and avoid falsely blaming the tool.

**Case C — Insufficient information:** The source of `userInput`, logging rules, and log access permissions are unknown. Mark **NEEDS_REVIEW**; do not jump to HIGH or FALSE_POSITIVE.

The same situation applies when a rule finds **ProcessBuilder calls, SQL concatenation, or deserialization**: the presence of a sensitive API does not prove input comes from an unauthorized actor or is exploitable.

### 7.4. False Positives: State Specifically What Is Wrong

A finding may be judged a false positive because:

- The rule is defined too broadly relative to actual policy;
- The tool does not recognize an applied sanitizer or validation;
- Data comes from a server-controlled enum or constant, not attacker input;
- The code path is unreachable in the build/environment under evaluation;
- The inspected target belongs to a generated/test fixture properly excluded by policy.

However, distinguish carefully:

1. **Syntactic mismatch:** The rule was supposed to find method A but actually matched method B.
2. **Accurate match, false security alert:** The code has a pattern worth reviewing, but lacks the risk assumed by the message.
3. **Real vulnerability with lower risk than predicted:** Not a false positive; this is a **risk assessment**.
4. **Unable to verify:** Not a false positive; this is **INCONCLUSIVE**.

Record the evidence: **rule version, commit, call path, context-appropriate controls, reviewer, and decision scope**. Do not suppress all alerts sharing a rule ID without proving every match is equivalent.

### 7.5. False Negatives: No Match Even Though a Flaw Exists

The example rule only matches the syntax **System.out.println($VALUE)**. It may fail to report cases like:

~~~java
// Other logging forms may require different rules/policies.
logger.info("User input: {}", userInput);
System.err.println(userInput);
auditSink.write(userInput);
~~~

Zero alerts from this simple rule **do not prove** there is no risk of information exposure via logs. In real-world security, input handling may pass through helpers, facades, reflection, or frameworks that a single pattern does not cover.

**False negatives** are a reason to combine rules, tests, code review, and runtime observation when possible. Do not try to tune a single rule to detect every flaw in the entire application.

### 7.6. Tool Severity Is Not Automatically Team Priority

Suppose Semgrep reports `WARNING`. During triage, evaluate:

| Axis | Examples to assess |
|---|---|
| Certainty | Pattern only, or a reviewed source-to-sink flow? |
| Impact | PII exposure, data modification, unintended execution, or style only? |
| Reachability | Public API, auth required, admin-only, or dead code? |
| Asset | Sensitive service or internal fixture? |
| Environment | PR code, staging, or which production build? |
| Protective controls | Are validation/guards/masking/parameter binding sufficient? |
| Blast radius | Single call site or multiple services/gateways? |

A `WARNING` might be review-only and non-blocking on a PR; a confirmed high-impact issue still requires prioritization per policy even if the scanner label is low. This is why **source severity, confidence, and triage priority should be separated**.

## 8. Next Security Example: Reading a SQL-Related Alert in Spring

### 8.1. Code Containing a Data Path Worth Checking

Suppose a Java/Spring application contains:

~~~java
@RestController
class ReportController {
    private final ReportRepository repository;

    @GetMapping("/api/reports/search")
    List<Report> search(@RequestParam String title) {
        return repository.searchByTitle(title);
    }
}
~~~

And the repository:

~~~java
@Repository
class ReportRepository {
    private final JdbcTemplate jdbc;

    List<Report> searchByTitle(String title) {
        // INTENTIONALLY UNSAFE: concatenates request value into SQL.
        String sql = "SELECT id, title FROM reports WHERE title = '"
                   + title + "'";
        return jdbc.query(sql, reportMapper);
    }
}
~~~

This is **simulated code for education** and must not be deployed to production. Assuming **title comes from an untrusted request** and reaches the SQL query as shown, direct concatenation into the SQL literal creates an injection risk.

### 8.2. If Semgrep Alerts at the Sink, Read the Source Too

A finding-reading model:

~~~text
Source: ReportController.search(@RequestParam title)
  → Argument: repository.searchByTitle(title)
  → Sink: jdbc.query(sql, reportMapper)
  → SQL built from title data
~~~

However, an ordinary **pattern rule** might highlight only the string concatenation line or the `jdbc.query` line; it does not necessarily provide full dataflow proof. **Do not interpret a pattern finding as a tool-proven trace.** The source-to-sink path above is inferred from reading the **sample code**.

Answer these questions:

- **Which Rule ID?** Does it look for concatenated SQL strings or only JDBC calls?
- **Which Location?** The concatenation line or the execution point?
- **Data source?** Can `title` from `@RequestParam` be client-supplied?
- **Sanitizer?** Is there parameter binding or an allowlist before building the SQL query?
- **Guard/reachability?** Can the endpoint be invoked in the target deployment version?
- **Scope?** Are the repository and controller at the same source revision as the report?

### 8.3. A Safe Remediation Direction

~~~java
@Repository
class ReportRepository {
    private final JdbcTemplate jdbc;

    List<Report> searchByTitle(String title) {
        String sql = "SELECT id, title FROM reports WHERE title = ?";
        return jdbc.query(sql, reportMapper, title);
    }
}
~~~

The **query(..., title)** call in the example passes data as a **parameter** rather than concatenating it into SQL syntax. Ensure the JDBC overload used actually performs parameter binding and that `rowMapper` is properly declared in the application. For dynamic column names, table names, or `ORDER BY`, identifiers **cannot** simply be parameterized; a context-appropriate allowlist must be used.

The fix must also preserve **authorization/tenant filtering** if reports are private data. Avoid thinking that "fixing SQL injection" means all query security issues are solved.

### 8.4. Rescanning Must Be Combined with Testing

After changing the code:

1. Re-run **the same Semgrep rule/ruleset** on the same module and exact revision.
2. Check whether the finding is gone and whether the rule actually analyzed the code path.
3. Perform code review to confirm the query uses parameters properly.
4. Run unit/integration tests with synthetic data to verify correct search results.
5. If regression cases exist for injection or report access permissions, confirm they pass.
6. Record the fix commit, scan run, and verified scope before closing the issue.

**Zero alerts** caused by a disabled rule, excluded file, or failed build/scan **is not enough** to claim a fix. Do not test payloads that alter real data; use an isolated test environment under authorized permissions.

### 8.5. When to Use Other Tools?

- **Semgrep** excels at quickly finding patterns and language/framework rules; some rules/analyses can model taint.
- **CodeQL** is useful when complex dataflow/call-graph queries are needed over a code database with modeled sources and sinks.
- **ZAP/DAST** is useful for observing responses and API behavior against a **deployed build in scope**, not as a replacement for code review.

For example, with suspected **BOLA**: Semgrep flagging a controller path that uses an ID directly does not prove missing authorization; inspect guards in services/filters and test **MEMBER_A / MEMBER_B** actors against test objects with clear owners. Default automated ZAP runs do not guarantee understanding of sharing/tenant policies; specific test cases, valid identities, and safe evidence are required.

### 8.6. Do Not Expand Testing Scope Beyond Authorization

Learners do not need access to production APIs to understand Semgrep locations. Any runtime examples should use only:

- Authorized servers/staging environments;
- Test accounts and synthetic data;
- Permitted test methods;
- Fixture cleanup or rollback for operations with side effects.

If authorization is lacking, record **BLOCKED_SCOPE/NOT_RUN**; do not scan or send requests to out-of-scope targets.

## 9. Troubleshooting: Why Are Alerts Missing or Locations Shifted?

### 9.1. Symptom-Based Troubleshooting Table

| Symptom | Possible cause | Verification action |
|---|---|---|
| Terminal reports `semgrep` not found | CLI not installed or executable not in `PATH` | Check standard installation method and `semgrep --version` |
| Rule YAML fails to parse | Bad indentation, wrong field, invalid pattern | Open the exact rule file; compare error output and CLI version |
| No finding in `HelloService` | Wrong folder scanned, file edited, different rule, ignored | Check `cwd`, path, source line 6, and rule config |
| Rule targets Java only, target is JS | Wrong `languages` | Separate rules/languages properly |
| Only part of files scanned | Ignore/exclude, timeout, file limits | Check scan log, coverage, and config |
| JSON output has no `results` | Genuine non-match **or** incomplete scan | Check `errors`/process status, expected fixture |
| JSON file does not exist | Output path unwritable, CLI failed | Check `stderr`/exit status, write permissions, and path |
| Finding start/end differs from editor | Wrong commit, tabs, Unicode, source generation | Compare revision, open original file, inspect region |
| Same finding appears multiple times | Duplicate scan jobs, two rules, two paths, baseline | Compare rule ID/run ID and root cause before deduplicating |
| Finding disappears after rule change | Different rule semantics/coverage | Do not automatically mark `FIXED_VERIFIED` |
| SARIF imported but PR lacks annotations | Location outside diff, wrong commit/path map, consumer permissions | Check raw report, source revision, upload permissions |
| CI job passes despite scanner crash | Ignored exit status or misused optional check | Separate scan-health gate from security gate |

### 9.2. Ignore/Exclude Issues

Real repositories may contain **.gitignore**, Semgrep ignore configs, or exclude flags (depending on version/mode). They help avoid generated/vendor code and cut scan time, but easily create a **coverage gap** if real service directories are accidentally skipped.

Example:

~~~text
Expected scope: src/main/java/com/example/api/
Actual scope:   src/test/java/
Result:         no matches
Meaning:        API code has not been checked
~~~

Do not record just "0 findings"; record **expected files/modules vs actual scanned files**, rule IDs, and skipped paths. When fixing ignore configs, rescan the same code revision if you want to isolate scope differences.

### 9.3. Reading a Rule Error Differs from Reading a Finding

Metadata example:

~~~text
Rule parse failed
file: rules/first-scan.yml
reason: invalid syntax or unsupported construct
~~~

That is **FAIL_SCAN/CONFIG_ERROR**, not "Semgrep found a vulnerability in first-scan.yml." When Semgrep reports a normal finding, it must point to code according to the corresponding rule/target. Do not mix up **scanner configuration errors** and **security alerts in source**.

### 9.4. How to Check When No Finding Appears Despite an Obvious Fixture

Run sequentially in the lab directory:

~~~bash
semgrep --version
semgrep scan --config rules/first-scan.yml demo/
semgrep scan --config rules/first-scan.yml \
  --json --output semgrep-results.json demo/
~~~

Then:

1. Re-open **demo/HelloService.java** and confirm the call on line 6.
2. Open **rules/first-scan.yml** and confirm the pattern, language, and rule ID.
3. Read **stderr and scan summary** to verify the rule and target were actually executed.
4. Inspect **JSON results** instead of relying solely on sparse terminal output.
5. If it still does not match, consult **semgrep scan --help** and documentation for your exact version to identify flag/syntax differences, rather than editing the rule at random.

You do not need to scan a large repository to diagnose the lab. **A small fixture with an expected result** is the right way to verify the pipeline actually detects patterns.

### 9.5. When a Report Has Only One Finding but the Code Has Many Issues

This lesson's rule targets only **System.out.println**. Therefore it is not responsible for detecting:

- Broken access control on APIs;
- SQL injection in repositories;
- Broken CORS/CSRF configurations;
- Secrets in other files if no rule looks for them;
- Runtime tenant authorization;
- Path traversal logic lacking the exact scanned pattern.

A result of **1 finding** does not mean the source has only one risk. Choose a **ruleset aligned with your threat model and languages**, verify scope, and use review, integration tests, and CodeQL/ZAP when needed.

### 9.6. Rescanning After Fixing Code

Suppose the Java fixture is changed to:

~~~java
package training;

public final class HelloService {
    public String greet(String userInput) {
        return "Hello, " + userInput;
    }
}
~~~

Then re-run the rule. Getting no **System.out.println** match is expected because the call was removed. However:

- This only confirms **the pattern disappeared within scope**.
- It does not verify no other places still log sensitive data.
- It does not verify the user received a proper response or check other bugs.
- If another logger is used, the rule will not match, yet logging policy could still be violated.

To evaluate a security fix, test the **underlying issue hypothesis** rather than merely "reducing the alert count from one to zero."

## 10. Bringing the First Scan into Code Review and CI

### 10.1. Do Not Automatically Turn a Training Rule into a Hard Blocker

Rule **training.java.review-console-output** intentionally matches many legitimate logging calls. Enabling it as a **fail-closed gate on every PR** and treating `WARNING` as a confirmed vulnerability will continually block PRs unnecessarily.

A strategy for maturing rule quality:

1. Run in **observe/warn** mode within a controlled scope.
2. Read sample findings and identify false positives and false negatives.
3. Refine the rule or build more accurate sensitive-data/taint rules.
4. Write positive and negative test fixtures for the rule.
5. Agree on scope and severity/priority mapping.
6. Promote only sufficiently reliable controls to policy gates.

There is no rule that every alert must block builds. Decisions should weigh **risk, confidence, triage SLAs, legacy debt, and product security requirements**.

### 10.2. Platform-Neutral CI Blueprint

~~~yaml
# Academic model, NOT executable syntax for a specific CI runner.
workflow: first-sast-scan
event: pull_request
source:
  repository: example/reports-api
  revision: "<PR_HEAD_SHA>"
  expected_language: java
steps:
  - name: verify-tool
    action: "Record approved Semgrep version and ruleset hash"
  - name: scan
    action: "semgrep scan --config rules/security.yml --json ..."
  - name: validate
    action: "Check exit meaning, output schema, scan completion and coverage"
  - name: triage
    action: "Classify findings as new/backlog/needs-review/confirmed"
  - name: feedback
    action: "Show exact file/line when valid; otherwise PR summary"
  - name: policy-gate
    action: "Apply organization-specific severity, confidence and risk policy"
security:
  secrets_in_untrusted_job: false
  preserve_original_findings: true
  redact_sensitive_values: true
~~~

This is a **conceptual blueprint** and must not be dropped into GitHub Actions/GitLab CI/Jenkins as a runnable file. Translate it into platform syntax, pin tool/action versions, and test with fixtures before enabling gates.

### 10.3. A Workflow More Meaningful Than "Failing Every PR Red"

~~~mermaid
flowchart TD
    A[PR created or updated] --> B[Checkout exact SHA and trusted ruleset]
    B --> C[Semgrep scan on required scope]
    C --> D{Scanner completed and report valid?}
    D -->|No| E[FAIL_SCAN, fix config or retry]
    D -->|Yes| F[Read rule, path, line, message]
    F --> G[Compare baseline and deduplicate]
    G --> H[Review/triage, retain existing issues]
    H --> I[PR annotation or summary with provenance]
    I --> J[Policy gate by risk level]
    J --> K[Fix + test + rescan against commit]
~~~

**Two gates to keep separate:**

| Gate type | Purpose | On failure |
|---|---|---|
| Scan-health gate | Know whether the tool/rule/scope actually ran and produced readable output | `FAIL_SCAN`/`INCONCLUSIVE`; never report "0 errors" |
| Security gate | Decide which findings exceed policy thresholds after triage | `HOLD`/`FAIL_SECURITY` or approved exception |

The first scan with a training rule is not grounds to claim a repository has sufficient coverage for a secure release.

### 10.4. Correlating Against Recently Changed Code

An alert on line 6 may be:

- On a **new line** added by the PR;
- A **pre-existing finding** already in the baseline;
- In an **old sink** newly called by a new controller;
- The same issue whose line number shifted during refactoring;
- From a **new rule** detecting a pre-existing pattern.

Therefore, do not count only "alerts inside the diff" as "vulnerabilities introduced by the PR." For dataflow rules, inspect the **source-to-sink relation**; for simple patterns, review context and the baseline.

### 10.5. Caution with Pull Requests from Forks

If an untrusted contributor submits a PR:

- The scanning runner should have **least privilege** and hold no deploy credentials.
- Build or dependency-installation steps can execute code supplied by the PR.
- Critical rulesets/policies should come from trusted sources or require review for changes.
- A trusted job that uploads or posts comments must never **execute scripts from PR artifacts**.
- Do not enable a high-privilege workflow that checks out and builds fork source.
- If report upload permissions are restricted, record **BLOCKED_PUBLISH/NEEDS_REVIEW** rather than turning it into `PASS_SECURITY`.

Semgrep is a useful analysis tool, but **running a scanner does not turn PR code into trusted data**. Every other part of CI still requires privilege-boundary management.

### 10.6. Protecting Data Inside Alerts

JSON/SARIF outputs can carry code snippets, repository paths, hardcoded secret literals, or messages reflecting internal data. When used in PRs:

- Never put tokens, cookies, private keys, or customer data into sample files.
- Never print entire sensitive reports in public logs.
- Redact sensitive snippets before sharing to external systems.
- Store raw artifacts in access-controlled storage with clear retention and provenance.
- Do not send DAST requests/responses containing PII to code-review systems without proper access controls.
- Keep original/secure evidence references so authorized reviewers can verify.

**Do not mark a finding false positive just to avoid exposing sensitive data.** Handle report data safely and triage the issue separately.

## 11. Hands-On Exercises: Scanning, Locating Lines, and Making Judgments

### 11.1. Lab Objectives and Boundaries

The goal is not "as many alerts as possible," but **knowing what each alert says and does not say**. Learners work in the **semgrep-first-scan** directory with the lesson's Java code and rule. If Semgrep cannot be run locally, you can complete the JSON-reading and triage parts using the **illustrative fixtures** below, while recording **not verified at runtime/CLI**.

Activities involve only reading code and producing lab reports; do not send requests to external systems or use customer data.

### 11.2. Task A — Verifying the First Scan

Suppose you have:

~~~text
semgrep-first-scan/
  demo/HelloService.java
  rules/first-scan.yml
~~~

Complete the following:

1. Record the command to check the Semgrep version.
2. Record the command to scan only the **demo/** directory with the local rule.
3. State the expected **rule ID, severity, file, and start line**.
4. Explain which expression **$VALUE** matches in the rule.
5. State why an output of **one WARNING** does not confirm actual data leakage.

**Evidence to submit:** command, tool version, source line 6, and a 3–5 sentence explanation.

### 11.3. Task B — Reading JSON with Multiple Results

Given the fixture:

~~~json
{
  "results": [
    {
      "check_id": "training.java.review-console-output",
      "path": "demo/HelloService.java",
      "start": {"line": 6, "col": 9},
      "end": {"line": 6, "col": 37},
      "extra": {
        "message": "Review console output.",
        "severity": "WARNING"
      }
    },
    {
      "check_id": "training.java.review-console-output",
      "path": "demo/SecondService.java",
      "start": {"line": 21, "col": 5},
      "end": {"line": 21, "col": 31},
      "extra": {
        "message": "Review console output.",
        "severity": "WARNING"
      }
    }
  ]
}
~~~

Answer:

- How many **source alerts** are in the fixture?
- At which files, lines, and start columns are they located?
- Can you conclude there are **two confirmed security vulnerabilities**?
- If two findings share a rule ID across two files, can they automatically be merged into one issue?
- To inspect the locations, at **which revision** should you open the files if the report came from commit `c120`?

### 11.4. Task C — Modifying Code to Understand Coverage

Try two changes **inside the lab directory**:

1. Replace **System.out.println(greeting)** with an equivalent logger call, without changing the rule.
2. Move the `System.out.println` call into a helper method in another Java file outside **demo/**.

Predict the finding count for **training.java.review-console-output** when scanning only **demo/**, and explain:

- No match due to **syntax change** is different from no logging risk remaining.
- No match due to **file out of scope** is different from code lacking the pattern.
- Why must we maintain appropriate rules and risk models instead of merely editing code to "make the scanner clean"?

Note when editing code: keep the Java fixture syntactically valid; do not draw conclusions from a file the parser failed to read.

### 11.5. Task D — Alert on the Wrong Line After Refactoring

Suppose:

~~~text
Run c100: demo/HelloService.java:6
Commit c101: inserts 15 lines at the top of the file
Current editor: c101
Report received by reviewer: report from c100
~~~

Explain why opening the current file at line 6 can misread the code, and how **commit SHA, rule ID, source path, and scan ID** should be included. Should you edit **start.line** directly in the JSON/SARIF file to `21` and call it the original report?

### 11.6. Task E — Reading a SQL Alert in Spring

Given the code in Section 8 where the controller accepts **title** via `@RequestParam` and the repository concatenates it into SQL. Analyze:

1. What is the untrusted source?
2. Where is the query execution sink?
3. Which string concatenation segment is problematic?
4. Does a Semgrep rule flagging only the `jdbc.query` call fully prove a user-controlled flow?
5. Propose a minimal fix using parameter binding.
6. Which tests are needed to verify search functionality and owner/tenant rules?

Do not provide destructive payloads or use a real database. Base answers on **dataflow in the fixture** and security principles.

### 11.7. Task F — Triaging an Unclear Alert

Semgrep triggers rule **training.java.review-console-output** on an internal service. A developer says "this is a false positive because log masking is enabled," but the reviewer has not yet seen the logging config or what data `greeting` holds.

Do the following:

- Assign **NEEDS_REVIEW, CONFIRMED, FALSE_POSITIVE, or INCONCLUSIVE** right now.
- Ask three evidence questions that are needed.
- State the conditions under which the data-leakage hypothesis can be refuted.
- Explain why **the rule accurately matching the `println` call** and **the security issue being refuted** can both be true at the same time.
- Explain how to record the decision if suppressing, avoiding suppressing every occurrence.

### 11.8. Task G — Explaining a Scan with Zero Findings

CI produces the following outcome:

~~~text
Command expected:
  semgrep scan --config rules/security.yml src/main/java/

Run observed:
  process status: FAILED_CONFIG
  output file: empty
  findings shown in dashboard: 0
  included files: unknown
~~~

May you record **PASS_SECURITY**? State the two separate statuses:

~~~text
scan_health = ?
security_decision = ?
~~~

Propose at least four steps to restore a valid signal source: rule parsing, CLI version, target path, scan completion, expected fixtures, or other appropriate checks.

### 11.9. Task H — Choosing SAST/DAST Tools

For each objective below, choose **Semgrep, CodeQL, ZAP, integration test**, or a combination, and explain:

| Objective | What evidence do you need to inspect? |
|---|---|
| Find every `System.out.println` call in Java code | Source locations matching a rule |
| Investigate whether request input can reach a shell sink across multiple methods | Source-to-sink dataflow and guards |
| Verify the API lets `MEMBER_A` view only `A`'s reports | Actor/object/tenant policy and response |
| Check whether security headers are actually present on a staging response | HTTP response for the host and route |
| Check whether a new rule matches the expected AST | Positive/negative fixtures and pinned rule |

Remember that **any runtime testing requires an authorized scope**; Semgrep does not automatically replace business-logic authorization testing.

### 11.10. Task I — Calculating Alert Metrics

A team used Semgrep and another tool on a PR:

~~~text
Source alerts:                         48
Duplicate observations from reruns:    10
Remaining observations:                38
Candidates after correlation review:   26
Triaged candidates:                    20
Among the 20 triaged:
  Confirmed issues:                    8
  False positive:                      7
  Inconclusive:                        5
Untriaged:                              6
~~~

Calculate the false-positive rate and confirmed rate **within the triaged set**. Why can't **7/48** be used as the false-positive rate of **reviewed issues**, and why can't you say "48 source alerts = 48 vulnerabilities"?

### 11.11. Task J — Writing Actionable Feedback

Write a PR comment for the sample finding at **demo/HelloService.java:6**, at most eight lines, containing:

- Rule name and location;
- What the rule actually detected;
- What has not yet been verified;
- Next steps and suggested owner;
- Data-sharing limits (do not paste secrets).

Then add one sentence explaining what to do when a finding actually relates to an **old line outside the diff**: display it via PR summary/link rather than inventing a location on a diff hunk.

## 12. Answer Key and Self-Assessment Guide

### A — Command, Rule, and Line

~~~bash
semgrep --version
semgrep scan --config rules/first-scan.yml demo/
~~~

Expected result: one source alert for **training.java.review-console-output**, severity **WARNING**, **demo/HelloService.java**, **start line 6**. Metavariable **$VALUE** matches the expression **greeting**. Because the fixture code contains no secrets and the logging policy is unknown, this warning requires only review and does not confirm data exposure.

### B — Reading JSON

There are **two source alerts**, at **HelloService.java:6, col 9** and **SecondService.java:21, col 5**, respectively. They are not automatically two vulnerabilities; they are two code locations to review. Merge issues only when there is shared root-cause/policy evidence, never based solely on rule ID. To read the exact lines, open the source at **commit c120** used by the scan.

### C — Scope and Pattern

Switching to a logger stops matching the **System.out.println** pattern even though logging policy may still need review. Moving the call to a file outside `demo/` also excludes it from scanning when the target is only `demo/`. Thus, in both scenarios you may observe **0 matches**, which **does not prove 0 risk**. Document both rule scope and source scope clearly.

### D — Revision and Path

Report `c100` points to **line 6 in file `c100`**. At `c101` the position may be 21 or elsewhere depending on edits. Never edit the original report to pass it off as a new finding. Open the file at the exact revision or re-run the scanner on `c101`, store the new finding with its own provenance, and reconcile identity/flow.

### E — SQL

The source is **title** from `@RequestParam`; the repository passes `title` into a concatenated SQL string, and **jdbc.query** executes that SQL. A syntax-only pattern does not prove taint across the controller. Fix with a **?** placeholder and bind **title**, accompanied by an integration fixture verifying that input is treated as data and owner/tenant permissions are preserved.

### F — Alert Needing Review

The appropriate status is **NEEDS_REVIEW**: the reviewer has not inspected the data or masking. Questions to ask:

1. Can `greeting` contain secrets/PII and be logged in real environments?
2. Is masking applied at the call site, appender, or downstream, and is it tested?
3. Who can read the logs and what does policy require?

If evidence confirms the data is non-sensitive or properly protected per policy, the security-issue hypothesis can be refuted within that specific scope. The rule finding `println` **still matched accurately**. If suppressing, bind it to the exact finding/path/version, reviewer, and rationale; do not disable every rule match.

### G — Scanner Error

~~~text
scan_health = FAIL_SCAN / CONFIG_ERROR
security_decision = UNKNOWN / HOLD if Semgrep is a required control
~~~

Do not report `PASS_SECURITY`. Fix rule parsing, verify version, target path/include/exclude, run expected positive fixtures, check output and process completion. Only after obtaining a valid run should findings be evaluated against policy.

### H — Choosing Tools

| Objective | Reasonable approach |
|---|---|
| `println` calls | **Semgrep** with a simple local rule |
| Request input → shell sink across methods | **CodeQL** or Semgrep rule with suitable dataflow, plus review |
| Whether `MEMBER_A`/`MEMBER_B` can read the wrong object | **Authorization integration tests** and controlled DAST/API tests; SAST assists in finding guards |
| Staging security headers | **ZAP/HTTP inspection** within scope |
| Rule matching AST | **Semgrep** with positive/negative fixtures |

Methods are complementary; no single tool is right by default for every defect class.

### I — Correct Denominator

False-positive rate among the **20 triaged candidates** = **7/20 = 35%**. Confirmed rate = **8/20 = 40%**. And **5/20 = 25% inconclusive**. The number 48 is **source alerts**, containing duplicate observations and unreviewed items; it is neither the canonical issue count nor the count of verified vulnerabilities.

### J — Sample PR Feedback

~~~text
SAST / NEEDS_REVIEW
Rule: training.java.review-console-output
Location: demo/HelloService.java:6
Observation: System.out.println(greeting) matched the rule.
Unknown: whether greeting contains sensitive data and how logs are accessed.
Action: check data, logging policy, masking, and environment.
Owner: HelloService owning team; do not attach real data.
~~~

If a finding resides in old source outside the diff yet relates to the PR, keep the **original primary location** and use a summary/link to the report; **do not fabricate a new line** to force an inline comment.

### 12.1. Lab Completion Criteria

- Accurately identify the **CLI command, config path, target folder**, and source of results.
- Read **rule ID, path, start/end line/column, and message** from JSON or SARIF.
- Know that a `WARNING` is a source finding, **not** a confirmed vulnerability.
- Provide at least one clear explanation each for **false positive** and **false negative**.
- Avoid mistaking scanner errors, coverage gaps, or scanning the wrong commit for clean code.
- Know how to correlate locations with the exact **source revision** and diff.
- Define next actions: owner, review, fix/test, or evidence-backed suppression.
- Compute triage metrics with the right denominators.
- Propose DAST testing only against **authorized** systems, accounts, and data.

## 13. Checklist Before Concluding the First Scan Succeeded

### Environment and Commands

- [ ] Identified the exact **repository/source root** and scanned only authorized code.
- [ ] Installed Semgrep CLI from a trusted source and recorded **semgrep --version**.
- [ ] Created the local YAML rule file and Java fixture file with exact contents.
- [ ] Ran **semgrep scan --config ... demo/** in the sample workspace.
- [ ] Verified the rule parsed and **actually applied** to the Java file.
- [ ] Included no secrets, customer data, or real HTTP evidence in fixtures.

### Reading Alerts

- [ ] Have **check_id/ruleId** and understand what pattern the rule looks for.
- [ ] Matched **path** against the exact root and exact source revision.
- [ ] Opened the exact **start.line** and understood **start.col/end.line/end.col** if present.
- [ ] Read callers, input data, and surrounding policies at the location.
- [ ] Did not equate source severity with priority or a confirmed finding.
- [ ] Did not merge alerts sharing file/line into one issue without checking semantics.
- [ ] For codeflows, distinguished source, propagation, and sink; did not invent codeflow if the rule only matches syntax.

### Results and Completeness

- [ ] Terminal/report shows no parse errors, timeouts, or abnormal file skips.
- [ ] JSON (if exported) is well-formed with readable **results**, not an empty file.
- [ ] SARIF (if exported) is clearly distinguished from Semgrep JSON and compatibility-tested with the consumer.
- [ ] Recorded **tool/version, ruleset, target scope, revision, scan run**.
- [ ] Did not state "0 findings = secure" when rules or coverage were missing.
- [ ] Included at least one **positive fixture** proving the rule actually detects the pattern.
- [ ] After fixing code, rescanned and ran tests verifying the hypothesis was addressed.

### Triage and Workflow Integration

- [ ] Finding has an owner and status **NEEDS_REVIEW/CONFIRMED/FALSE_POSITIVE/INCONCLUSIVE**.
- [ ] False positives have specific rationale/evidence and narrow scope.
- [ ] Did not disable an entire rule just to reduce alert counts.
- [ ] In PRs, created inline annotations only at **valid locations**; findings outside the diff still have a summary.
- [ ] Scan-health failures and security policy violations are reported separately.
- [ ] CI runners analyzing untrusted PR code hold no unnecessary secrets or deployment privileges.
- [ ] Reports are protected so tokens/PII do not leak via logs or PR comments.
- [ ] Before moving to DAST, authorized scope, environment, and test accounts are established.

## 14. Quick Reference Table

| If you see... | Think first... | Do not rush to conclude... |
|---|---|---|
| A `WARNING` at `HelloService.java:6` | The console-output rule matched the pattern at line 6 | Sensitive data is leaking |
| `check_id` in JSON | Semgrep rule ID | Triaged security issue ID |
| `start.line` and `start.col` | Start of the highlighted code region | Start of the entire attack path |
| `extra.message` | Guidance/hypothesis provided by the rule | Confirmed runtime evidence |
| SARIF result with `location` | Interchangeable result for a consumer | The PR definitely has an inline comment |
| No result after a code change | The pattern no longer matches in the scanned scope | All vulnerabilities have been eliminated |
| Scanner process error | No reliable data source available | 0 vulnerabilities |
| Report from commit `c100` | Must open source at `c100` | Current lines at `c101` always match |
| Semgrep + CodeQL at the same sink | May be two related sources of evidence | Two independent vulnerabilities |
| ZAP on staging shows no alerts | Runtime test ran within its actual scope | Semgrep/CodeQL alert is definitely wrong |

## Summary

The lesson **"Running the First Scan and Reading Alert Locations"** starts from a small Java fixture and the rule **training.java.review-console-output** so learners verify the right questions: **which files did Semgrep read, which rule matched, at which line/column is the alert located, and what does the message mean?** When you open the right source revision and read sufficient context, a `WARNING` becomes an **actionable triage lead** rather than an unverified security conclusion.

In the **DEVSECOPS_SAST_DAST** module, Semgrep is a **SAST** tool for detecting code patterns and dataflow issues according to the rules and models used. Results can be read in the terminal, **Semgrep JSON**, or **SARIF**, each with distinct field structures. **CodeQL** helps analyze other code/flow questions within its scope; **OWASP ZAP/DAST** helps test the HTTP behavior of a running application in an authorized environment. These tools complement one another, but none confirms every vulnerability by finding count alone.

When applying this to real projects, keep **rule, file, line, commit, scan scope, and triage evidence** together; distinguish a scanner failure from a valid negative result, distinguish a pattern match from a verified vulnerability, and gate CI/CD only on **verified risk policies**. A first scan is valuable not because it generates many alerts, but because you can **explain each alert accurately, verify it, and know what to do next**.
