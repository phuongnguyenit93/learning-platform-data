# Reading Alert Locations, Data Traces, and Call Contexts

## Lesson Objectives

A SAST tool may report that a line of code contains a risk of SQL injection, command injection, or unsafe file access. However, **a highlighted line is not enough to conclude that a vulnerability is exploitable**. The verifier must know which version the code belongs to, where the input comes from, which functions the data passed through, which conditions govern the execution path, and how the sensitive call actually uses the data.

In the **DEVSECOPS_SAST_DAST** module, this lesson belongs to the **SAST Validation** chapter and focuses on reading results from **Semgrep** and **CodeQL**. Dynamic testing with **OWASP ZAP** can supplement behavioral evidence on a running application, but it does not replace source code context analysis.

After this lesson, you can:

- Correctly read the **rule ID, file/line/column location, commit, message, and severity** in a finding.
- Distinguish the location highlighted by the scanner from the **data source**, **propagation** steps, and **sensitive sink**.
- Trace data flow across controllers, services, repositories, helpers, and inter-procedural calls.
- Analyze call paths, branching conditions, access constraints, and data sanitization measures.
- Verify a true alert, false positive, or finding with insufficient evidence without guessing from the severity label.
- Record triage evidence and re-verify on the exact fixed revision.

## 1. Start from the Finding, Not from the High Label

A SAST finding usually contains more information than a highlighted snippet of code. Before examining details, determine **whether the tool checked the right source code and the right scope**.

| Field | Meaning | Questions When Reading |
| --- | --- | --- |
| Tool and version | Semgrep, CodeQL, engine, and ruleset | Under what configuration can the result be reproduced? |
| Rule ID / rule name | Triggered detection logic | Does the rule look for a risky API or a data path from source to sink? |
| Severity / precision / confidence | Initial assessment per rule | Is this a rule attribute or a verified risk level? |
| Repository, commit, and branch | State of the inspected code | Is the reported line still in the current deployment? |
| File path, start line/end line, column | Location the scanner wants the reader to inspect | Is this the source, sink, intermediate call, or just a marker? |
| Message and metadata | Description of condition, CWE, remediation guidance | Which conditions were proven by the tool, and which are merely assumptions? |
| Dataflow trace / related locations | Steps leading from source to sink, if supported by the rule and engine | Is there a feasible data propagation path across functions? |
| Scan status and coverage | Scanned files/languages, parse errors, builds, and timeouts | Is the absence of findings due to that code section not being analyzed? |

**Conceptual record example** (hypothetical data, not the actual output of a scan run):

~~~yaml
finding:
  tool: CodeQL
  rule_id: java/sql-injection-example
  repository: team/customer-service
  commit: abc1234
  location:
    file: src/main/java/example/UserRepository.java
    line: 23
  message: "Untrusted data may influence the SQL query"
  severity_from_rule: high
  trace:
    source: "UserController.lookup(email)"
    via: "UserService.lookup(email)"
    sink: "Statement.executeQuery(sql)"
  triage_status: needs-review
~~~

The identifiers and line numbers in the example illustrate how to read a report. **Do not take line 23 from an old report and open it directly on the current main branch**: code may have been inserted, deleted, or moved. Check out the exact commit or use your source control tool's revision-based code view.

## 2. Reading Alert Locations Correctly

### 2.1. File Paths Must Be Tied to the Revision and Build Unit

A project may contain multiple files with the same name, such as UserRepository.java, across different modules. Therefore, you must read:

1. The path **relative to the repository root** or the analyzed artifact.
2. The commit SHA, branch, and scan timestamp.
3. The module or package containing the code: runtime application, test suite, shared library, generated code, or sample code.
4. The relevant build/deploy path: is the code snippet packaged into the actual service?
5. Whether the scanned file has the same contents as the file under review or was altered by a formatter or code generation.

Relative paths in a SARIF artifact may need to be resolved according to the runner configuration and source root. A path name appearing in a report is not necessarily the path on the reader's machine.

### 2.2. The Highlighted Line/Column May Be the Sink Location

In SAST queries that check data flow, the scanner typically places the **primary location** at the sensitive API where untrusted input is used. For example:

~~~java
String sql = "SELECT id FROM users WHERE email = '" + email + "'";
Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);  // Finding location may be here
~~~

However, the risk begins where the email variable receives data, not solely at executeQuery. A different scanner or rule might highlight the string concatenation, the entire expression, or the Statement creation call. **The primary location is the starting point for reading, not necessarily the root cause.**

Additional notes:

- **startLine/endLine** represents the reported region; the issue may span multiple lines.
- **startColumn/endColumn** is useful when a single line has multiple calls; do not assume all indices follow the same convention across different reporting sources.
- **Snippets** help locate code, but they may be truncated; you must open the entire function and its callers.
- **Related locations** may contain sources, propagation steps, or reference locations; check the meaning of each label.
- **Generated code** or transpiled files must be cross-referenced with the original source code before choosing where to fix.

### 2.3. Distinguishing New, Old, and Duplicate Findings

Two tools may report the same sink using different rule IDs. A single rule can also report multiple different data paths to the same sink. Therefore:

- Compare by **root cause, data path, and code location**, rather than grouping solely by CWE.
- Verify the fix, commit, and baseline before concluding that a finding is new.
- If the report provides a fingerprint, use it as a supporting signal for matching; a fingerprint is not proof that two findings always represent the same bug.
- When merging Semgrep and CodeQL alerts into the same ticket, keep both evidence sources so they can be re-verified.

## 3. Three Concepts That Form a Data Trace

A **source** is where data may be untrusted; **propagation** consists of the steps that pass/transform the data; a **sink** is the sensitive operation that the data can affect.

~~~mermaid
flowchart LR
  S["Source: HTTP parameter"] --> C["Controller"]
  C --> V["Service: propagation/transformation"]
  V --> R["Repository: query string concatenation"]
  R --> K["Sink: SQL execution"]
  K --> F["Finding to verify"]
~~~

| Component | Application Example | Questions to Ask |
| --- | --- | --- |
| Source | @RequestParam, @RequestBody, header, queue event, file import data | Who can control the value? Are there valid trust measures before use? |
| Propagation | Variable assignment, parameter passing, return value, StringBuilder, DTO, mapper | Does the data remain intact or get transformed? Are there other paths calling the function? |
| Sink | Statement.executeQuery, ProcessBuilder shell, file path write, HTML output | In what context does the API interpret the data as a command, query, or content? |
| Sanitizer / barrier | Parameterized PreparedStatement, context-aware output encoding, business-accurate allowlist | Does the measure protect the **right sink** and apply before the sink? |

**A data trace generated by SAST is an analysis model**, not a log showing that an actual request executed every line in production. There may be execution paths dependent on configuration, business conditions, or access controls that the model is unaware of.

### 3.1. Sources Are Not Limited to Controllers

In Spring systems, sources are often HTTP parameters via @RequestParam, @PathVariable, @RequestBody, or the Servlet API. However, untrusted data can also originate from:

- Webhook payloads or events from a message queue.
- Uploaded files, object storage, or imported documents.
- Databases containing data previously written by users (*second-order injection*).
- Environment variables or configuration files modifiable by external processes.
- Headers forwarded by a proxy without an appropriate trust boundary configured.

A rule that only models request.getParameter may miss @RequestBody or queues. When a source is missing in a report, check whether the rule lacks support, the data is considered trusted, or the path is genuinely unreachable.

### 3.2. Data Transformation Does Not Equal Risk Neutralization

Operations like trim, toLowerCase, URL decode, Base64 decode, string concatenation, or type casting **are not automatically sanitizers**. Even a format-checking regex must be evaluated against the specific sink.

For example:

- **HTML escaping** helps prevent some cases of HTML injection/XSS; it does not protect SQL.
- **SQL parameterization** separates data from query structure; it is usually the appropriate measure for SQL values.
- **Argument lists with ProcessBuilder without invoking a shell** eliminate shell interpretation, yet option injection on the target program still needs consideration.
- **Allowlists for columns, tables, or command names** must be decided by the server if the user is allowed to choose part of a command/query structure that a prepared statement cannot parameterize.

### 3.3. Distinguishing Dataflow from Control Flow

- **Dataflow** answers: through which transfers can data from A reach B?
- **Control flow** answers: when is a statement or program branch executed?
- **Call graph** represents which function/method calls can occur.

These three models are related but **are not the same**. Static analysis may find a data propagation path even when branch conditions cannot simultaneously be true in an actual configuration. Conversely, a call appearing in the call graph does not prove that untrusted input reaches the sink.

## 4. Inter-Procedural Example in Java/Spring

Suppose an application looks up users by email. The snippet below intentionally uses an unsafe SQL construction method to illustrate how to read a finding and **should not be used in a real system**:

~~~java
// UserController.java
@RestController
class UserController {
    private final UserService service;

    UserController(UserService service) {
        this.service = service;
    }

    @GetMapping("/users/lookup")
    List<String> lookup(@RequestParam String email) throws SQLException {
        // SOURCE: client can control the email value
        return service.lookupByEmail(email);
    }
}

// UserService.java
@Service
class UserService {
    private final UserRepository repository;

    UserService(UserRepository repository) {
        this.repository = repository;
    }

    List<String> lookupByEmail(String email) throws SQLException {
        // PROPAGATION: passes email to repository
        return repository.findByEmail(email);
    }
}

// UserRepository.java
@Repository
class UserRepository {
    private final DataSource dataSource;

    UserRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    List<String> findByEmail(String email) throws SQLException {
        // PROPAGATION: concatenates input into SQL structure
        String sql = "SELECT id FROM users WHERE email = '" + email + "'";
        List<String> ids = new ArrayList<>();
        try (Connection con = dataSource.getConnection();
             Statement stmt = con.createStatement();
             ResultSet rs = stmt.executeQuery(sql)) { // SINK
            while (rs.next()) {
                ids.add(rs.getString("id"));
            }
        }
        return ids;
    }
}
~~~

The example intentionally omits imports and application configuration components to focus on the data trace. Depending on source code configuration and framework version, a SAST engine may display a different number of intermediate steps.

### 4.1. Reading the Trace from Source to Sink

| Step | Location in Example | Why It Matters |
| --- | --- | --- |
| 1 | UserController.lookup(@RequestParam String email) | HTTP data source potentially controlled by the client |
| 2 | service.lookupByEmail(email) | Controller passes the value to the service |
| 3 | repository.findByEmail(email) | Service continues passing the same value |
| 4 | String sql = "...'" + email + "'" | The value becomes part of the SQL structure |
| 5 | stmt.executeQuery(sql) | Database executes the constructed SQL statement |

If the scanner highlights the **executeQuery** line, you should not merely look for a way to replace that call to silence the alert. **The root cause is concatenating input into SQL**. The fix must prevent data from affecting the query structure.

### 4.2. Checking the Call Context

Read backward and forward from the finding:

1. **Who calls this function?** Find callers of findByEmail, including controllers, scheduled jobs, message handlers, and tests.
2. **Which parameters are passed in?** Are there other email variables coming from internal configs or untrusted parameters?
3. **Does the path go through interfaces/proxies?** Spring can invoke via interfaces, dependency injection, AOP, or beans; find the actual implementation.
4. **Under what conditions is the function called?** Are there feature flags, environments, roles, authorization checks, or business branches?
5. **Is the data transformed?** Inspect helpers/mappers/validators before reaching SQL.
6. **What does the sink actually do?** Does the API actually execute raw SQL, or does the framework use parameterization underneath?
7. **Are there other call paths bypassing checks?** One path having authorization does not mean every caller is protected.

**Call context** is especially important when a scanner only displays a partial path. A helper might be called from three sources: public REST, an internal job, and a test fixture. You cannot take the characteristics of one caller as representative of all.

### 4.3. Fix for Path Comparison

~~~java
List<String> findByEmail(String email) throws SQLException {
    String sql = "SELECT id FROM users WHERE email = ?";
    List<String> ids = new ArrayList<>();
    try (Connection con = dataSource.getConnection();
         PreparedStatement stmt = con.prepareStatement(sql)) {
        stmt.setString(1, email);
        try (ResultSet rs = stmt.executeQuery()) {
            while (rs.next()) {
                ids.add(rs.getString("id"));
            }
        }
    }
    return ids;
}
~~~

In the fix, the query structure is predetermined and the email value is bound using **PreparedStatement.setString**. The data is treated as a parameter and does not become SQL syntax. Normal results, invalid values, and related call paths need to be tested.

**Note:** merely switching Statement to PreparedStatement while still concatenating email into the SQL string before preparing **does not solve the root cause**.

## 5. Traces in Semgrep and CodeQL

### 5.1. Semgrep: Simple Pattern Matches vs. Taint Results

A pattern-based Semgrep rule might look for:

~~~java
stmt.executeQuery(sql);
~~~

This type of rule identifies an API or syntax worth reviewing; it can match both fixed queries and dangerous queries. **Do not read a pattern-based finding as if it already proves client data reaches the sink**.

With appropriately configured **taint** rules, Semgrep can track sources and sinks; how the trace is displayed depends on the language, engine, version, rule type, and report format. The reader needs to verify:

- Which sources and sinks does the rule declare?
- Is propagation supported across the functions/classes under review?
- Are any sanitizers/barriers modeled?
- Which data propagation lines does the finding output? Are steps missing due to analysis limitations?
- Is the call in a file that the scanner actually analyzed?

A match at a sink accompanied by a metavariable string **does not automatically mean Semgrep has proven the entire data path**. You must examine the rule type and the actual trace details.

### 5.2. CodeQL: Path from Source to Sink

With **path-problem** queries designed to track data flow, CodeQL can report a sink location along with the steps leading from source to sink in the code. Display formats may vary between the GitHub Code Scanning UI, SARIF, and the CLI.

When reading the path, check:

1. How is the **source** defined by the query (HTTP parameter, file, queue...)?
2. What operation does the query treat as the **sink**, and is the actual API in the right context?
3. Do the steps pass through any variables, fields, method returns, callbacks, or helpers?
4. Are there execution branches, authorization conditions, or sanitizers that have not been modeled?
5. Does the query provide a **potential path** or runtime evidence? Most SAST reports are static analysis results.
6. Were the source/sink files fully built/extracted into the CodeQL database?

CodeQL cannot by default know every custom framework, dynamic bean, reflection-based code, or runtime configuration logic. Therefore, direct inspection of the code and environment is necessary.

### 5.3. SARIF: Finding Information in Standardized Reports

Many tools and CI/CD platforms exchange SAST results using **SARIF (Static Analysis Results Interchange Format)**. In SARIF 2.1.0, commonly useful fields include:

| Location in Report | Purpose |
| --- | --- |
| runs[].tool.driver | Tool name, version, and rules |
| runs[].results[].ruleId | Rule that generated the finding |
| runs[].results[].level | Result level in the report format (e.g., warning, error) |
| runs[].results[].message.text | Displayed message |
| runs[].results[].locations[] | Primary location of the finding |
| physicalLocation.artifactLocation.uri | URI/file containing the code snippet |
| physicalLocation.region.startLine | Starting line |
| runs[].results[].codeFlows[] | Flow traces, **if emitted by the tool** |
| threadFlows[].locations[] | Step-by-step locations along a flow, **if present** |
| fingerprints, partialFingerprints, baselineState | Signals for matching findings across scans, when provided |

A result **without codeFlows** does not necessarily indicate a faulty scan. It may be because the rule only searches for patterns, the query does not output paths, or the reporting feature/format does not include traces.

A **truncated and hypothetical** SARIF example:

~~~json
{
  "version": "2.1.0",
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "runs": [
    {
      "tool": {"driver": {"name": "ExampleSAST"}},
      "results": [
        {
          "ruleId": "demo/java/sql-concatenation",
          "level": "warning",
          "message": {"text": "Review SQL built from untrusted input"},
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/UserRepository.java"
                },
                "region": {"startLine": 23}
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

This example illustrates **how to read fields**, without claiming that an actual scanner outputs this exact content or proves SQL injection. Tools that output data flows may add codeFlows, though not every finding includes that section.

## 6. Reading Call Context Following a Consistent Process

When opening a finding, read **three rings of context** instead of just three lines around the alert.

### Ring 1 — Local Context at the Reported Location

Identify the class name, method, parameters, used variables, expression construction, and API on the reported line. Read the full enclosing try/catch, if, for, callback, or lambda blocks.

Useful questions:

- Can this line actually execute, or is it in an eliminated branch?
- Can the variable be null/empty or have changed type?
- Is the method name overloaded, overridden, or dispatched to another implementation?
- Is there any data conversion, encoding, or validation right before the sink?
- Are there ORM/query builder constraints making the syntax behave differently than it looks from the string?

### Ring 2 — Inter-Procedural Context

Follow callers and callees:

- **Caller:** who passes data into the function?
- **Callee:** what does the next called function do?
- **Return value:** can data flow back up to the caller or into another helper?
- **Field/state:** is data stored in an object, cache, or shared variable?
- **Exception/fallback:** when validation fails, does the flow abort or continue to the sink via another branch?
- **Interface/DI:** which implementation does the program invoke in the deployed configuration?

A call trace may omit intermediate steps due to model optimization. When you see an edge going directly from service to repository, inspect the actual methods if sanitizers or branching conditions lie in between.

### Ring 3 — System and Deployment Context

After understanding the code path, check reachability:

- Is the endpoint published through a gateway?
- Does it require authentication, **authorization**, or tenant isolation?
- Is the function invoked by a user request, webhook, or batch job?
- In which artifact and environment does the code exist?
- Is the feature only enabled by a feature flag or specific configuration?
- What data does the system process, and what privileges does the execution account have?
- Are there defenses in another layer? Has the reliability of those measures been verified?

These controls help assess **exploitability and priority**. Do not treat the fact that an endpoint requires authentication as the sole proof to close an injection alert, because low-privileged or compromised accounts can still send untrusted data.

## 7. Evaluating Whether a Trace Is Actually Plausible

SAST can generate potential paths statically. Use the following matrix to identify what needs verification:

| Trace Assumption | Scenario to Check | Action |
| --- | --- | --- |
| Input data is externally controlled | The value actually comes only from a server-decided enum | Check all callers and value assignment points |
| Data reaches the sink unchanged | There is a context-appropriate normalization/restriction step | Read the sanitizer's implementation and tests |
| Function is called at runtime | Only resides in test fixtures or unpackaged code | Inspect build artifacts and deployment paths |
| Two branches can connect | Conditions are mutually exclusive in the actual configuration | Read conditions, feature flags, and affecting states |
| Same method always uses the same implementation | Spring DI selects different beans by profile | Determine the actual bean and profile |
| Sink executes the concatenated statement | Framework may parameterize or escape at an underlying layer | Verify the actual API and SQL, do not infer from method names |
| Input through a wrapper can affect the sink | Wrapper might check an allowlist or replace the value | Check wrapper code, tests, and the full call path |

### False Positive Does Not Mean Low Risk

- **False positive:** the rule asserts a dangerous condition exists, but evidence shows that condition does not hold within the evaluated scope and version.
- **True positive, low risk:** the rule accurately detects the behavior; the risk is real but limited by scope, privileges, or low-sensitivity assets.
- **Needs information:** insufficient data to prove or disprove the condition.
- **Duplicate:** two results refer to the same root cause; keep the trace from each tool.
- **Risk accepted:** the vulnerability is confirmed, yet an authorized risk owner accepts it under defined conditions and a time limit.

For example, a rule solely aimed at **detecting Statement usage** can accurately match code using Statement with fixed SQL. There is no confirmed SQL injection, yet the finding **is not a false positive in the sense of a rule that just searches for the API**. Avoid confusing "accurate rule match" with "confirmed vulnerability."

## 8. Triage Workflow from Report to Conclusion

~~~mermaid
flowchart TD
  A["Receive SAST finding"] --> B["Verify tool, rule, commit, scope, and location"]
  B --> C["Open code and confirm source / sink"]
  C --> D["Follow dataflow and calling functions"]
  D --> E["Verify conditions, sanitizer, privileges, and runtime"]
  E --> F{"Sufficient evidence?"}
  F -->|No| G["Needs information: record items to clarify"]
  G --> D
  F -->|Yes| H{"Bug condition exists?"}
  H -->|No| I["False positive: store evidence"]
  H -->|Yes| J["Assess risk and assign owner to fix"]
  J --> K["Fix root cause, run regression tests"]
  K --> L["Re-run SAST and verify"]
  L -->|Not passed| K
  L -->|Passed| M["Close with commit and evidence"]
~~~

A workable workflow:

1. **Inspect the report:** tool/rule version, commit, module, and scan status.
2. **Locate:** open the exact file/line, note the code region and method containing the sink.
3. **Find the source:** trace backward to the request or source defined by the rule.
4. **Follow the data:** read transformations, wrappers, helpers, returns, and executable branches.
5. **Assess context:** framework constraints, access privileges, build/deploy, and safe handling measures.
6. **Draw a substantiated conclusion:** true positive, false positive, duplicate, or needs information.
7. **Prioritize and assign:** consider exploitability, impact, and assets; record owner and due date.
8. **Verify the fix:** check the root cause, regression tests, and re-run the rule on the fixed commit.
9. **Close with traceability:** save the result, rationale, any exceptions, and coverage status.

### Verification Ticket Template

~~~yaml
finding_id: SAST-EXAMPLE-051
status: confirmed
tool: CodeQL
rule: "query-id-from-report"
source_revision: "abc1234"
affected_component: customer-service
primary_location: "UserRepository.java:23"
source: "UserController.lookup(@RequestParam email)"
path:
  - "Controller.lookup -> Service.lookupByEmail"
  - "Service.lookupByEmail -> Repository.findByEmail"
sink: "Statement.executeQuery(sql)"
context:
  reachable: "requires confirmation from routing and authz review"
  sanitizer: "none observed before SQL concatenation"
  runtime: "confirm affected build and deployment"
decision: "Confirmed unsafe SQL construction in reviewed path"
owner: customer-service-team
fix: "Use PreparedStatement and setString"
retest: "Run SAST and integration tests on the fixed commit"
evidence: "Link to access-controlled report; no secrets"
~~~

This is a **documentation template**, not a verified status for a real system. If reachability conditions have not yet been checked, record the corresponding risk and confidence level, avoiding claims that every user can exploit it.

## 9. Combining Static and Dynamic Testing When Needed

Semgrep and CodeQL find evidence in **source code**. DAST tools like OWASP ZAP test the **behavior of the running application** through HTTP entry points. For the same finding, they serve different roles:

| Purpose | SAST Semgrep/CodeQL | DAST ZAP / Integration Testing |
| --- | --- | --- |
| Identify where code builds unsafe SQL | Can find syntax/data flow | Cannot directly observe SQL statements in source |
| Trace controller → service → repository | May have traces depending on rule and engine | Sees endpoints and responses, does not automatically have internal call graphs |
| Confirm endpoint runs in staging | Inferred from build and configuration | Observable in an authorized environment |
| Verify the fix | Re-scan the exact code and rule | Test behavior at appropriate runtime |
| Conclude the system is completely secure | No | No |

**There is no need to send impactful payloads to prove every finding.** For SQL injection, combined evidence from the source, data path, unit tests, and integration test results of a parameterized query can suffice for many engineering decisions. If DAST is required, test only in an authorized environment with synthetic data, test accounts, and appropriate rate/concurrency limits; avoid accessing or modifying real data.

## 10. Common Mistakes When Reading Findings

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Opening lines from an old report on a new branch | Analyzing the wrong location or already-fixed code | Open the exact commit/revision |
| Reading only the sink line | Missing source, sanitizers, and other callers | Open the full dataflow path and inter-procedural region |
| Confusing call graph with dataflow | Wrongly concluding input reached the sink | Verify the actual variable/value passed |
| Treating every trace as an actual runtime path | Overstating exploitability | Check conditions, runtime, framework, and privileges |
| Treating any validation regex as a sanitizer | Overlooking that data still controls syntax | Evaluate sanitizer against the sink |
| Treating authn as sufficient to exclude | Ignoring risks from low-privileged accounts | Check authz, tenant, exposure, and impact |
| Marking false positive because "hard to exploit" | Confusing rule accuracy with risk level | Distinguish confirmed, risk rating, accepted risk |
| Concluding harmless if scan lacks a trace | Lacking evidence on source/sink | Check rule type and analysis limitations |
| Fixing just so the rule stops matching | Vulnerability persists in variants or wrappers | Fix root cause, test behavior, and re-scan |
| Putting payloads/secrets into tickets | Leaking data in CI and reports | Mask secrets, restrict access, and store secure links |

## 11. Exercise: Reading and Verifying an Alert

Suppose a Semgrep report detects the call:

~~~java
class ReportController {
    private final ExportService service;

    @GetMapping("/reports/export")
    String export(@RequestParam String name) {
        return service.export(name);
    }
}

class ExportService {
    String export(String name) {
        String safeName = name.trim();
        return buildPath(safeName);
    }

    String buildPath(String name) {
        return "/reports/" + name;
    }
}
~~~

The rule reports that string concatenation in buildPath may create **path traversal**, but the report does not indicate where the path is used next.

**Answer the following:**

1. Is the alert location a source, propagation, or actual sink?
2. Where do the trace steps need to be expanded?
3. Is trim() sufficient to eliminate path traversal risk?
4. What information is needed before confirming this as an exploitable vulnerability?
5. If buildPath only generates a string for display and is not used for file access, how should this be concluded?

**Suggested solution:**

| Question | Analysis |
| --- | --- |
| 1 | @RequestParam is the source; trim and string concatenation are propagation. **No file access sink is seen** in the snippet |
| 2 | Follow callers of ExportService.export and consumers of the buildPath return value; look for Files, FileInputStream, sendFile, or equivalent read/write APIs |
| 3 | No. trim only removes leading/trailing whitespace per Java rules and does not constrain the path within an allowed directory |
| 4 | Check whether the path is decoded/canonicalized, used to read/write files, authorization checks, and directory traversal prevention mechanisms |
| 5 | If there is evidence of no related sink, it may be a false positive for a rule claiming path traversal; if the rule only looks for path strings, it matched accurately but does not confirm a vulnerability |

**Takeaway from the scenario:** seeing user data enter a string alone does not prove path traversal. You must check **downstream call context and the actual sink**.

## 12. Checklist Before Closing a SAST Finding

- [ ] Verified tool, rule ID, version, commit, branch, and module.
- [ ] Opened the exact file and code region, not using lines from another revision.
- [ ] Distinguished the primary reported location from source, propagation, and sink.
- [ ] Traced callers/callees and data passed via parameters, returns, and fields where relevant.
- [ ] Checked branches, configuration, dependency injection, access controls, and the actual running artifact.
- [ ] Verified sanitizers or controls are **context-appropriate** across all necessary call paths.
- [ ] Distinguished a rule match from a confirmed vulnerability and risk rating.
- [ ] If evidence is missing, kept the status as needs information instead of closing prematurely.
- [ ] If fixed, ran regression tests and re-ran the exact rule on the new commit.
- [ ] Stored evidence, owner, conclusion, and scan scope; no secrets disclosed in reports.

## Key Takeaways

When validating SAST, read in the order: **exact version → location → data source → propagation path → sink → call context → conclusion**. Semgrep and CodeQL can provide varying levels of evidence depending on the rule and analysis capability; traces are pointers to verify, not runtime logs. Close a finding only once you understand the detection condition and root cause, have clear evidence of a fix or exclusion rationale, and know precisely which code was scanned.
