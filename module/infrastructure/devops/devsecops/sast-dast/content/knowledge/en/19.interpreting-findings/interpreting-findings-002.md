# Reading SAST Reports by File, Code Line, and Data Trace

## Lesson Objectives

A **SAST (Static Application Security Testing)** report may point to a single suspicious line of code, or provide an entire chain of steps showing how data travels from an **untrusted source** through multiple functions to a **sensitive sink**. Beginners often make two mistakes: treating a file/line location as conclusive proof of a vulnerability, or reading only the alert message without inspecting the data path. Both lead to mis-triage, missed bugs, or fixing the wrong cause.

This lesson belongs to the **Interpreting Findings** chapter of the **DEVSECOPS_SAST_DAST** module. The module's goal is to distinguish static security analysis (**SAST**) from dynamic testing (**DAST**), verify results, handle false positives, and integrate checks using **Semgrep, CodeQL, and OWASP ZAP** into CI/CD. In this lesson, we focus specifically on **locating findings by file, line, and column and interpreting the data traces provided by SAST**; DAST is used complementarily when behavior must be cross-checked against the running application.

After this lesson, you will be able to:

- Accurately read **file paths, start/end lines, columns, code snippets, and commits** in SAST results.
- Distinguish **syntactic pattern matches**, **dataflow/taint alerts**, and **configuration alerts**.
- Explain the **source → propagation → sink** path and understand the roles of type checking, input validation, sanitizers, and authorization checks.
- Trace call paths across **controllers, services, repositories, helpers, or libraries** without mistaking static traces for actual runtime execution traces.
- Read example **Semgrep JSON** and **CodeQL SARIF/codeFlows** outputs at a practical level.
- Record **what the tool has proven**, unverified assumptions, and likely causes of false positives/false negatives.
- Turn a finding into a ticket with an owner, fix direction, and regression tests in CI/CD.

## 1. What Does SAST Actually Observe?

SAST reads source code, intermediate representations, or program models built from a repository/build to find potentially security-relevant conditions. Results depend on the **language**, framework, analyzer version, rule set, scan configuration, included files, and the tool's ability to construct a program model.

There are three common classes of evidence:

| Analysis Type | Example | What Can Be Concluded | What Cannot Yet Be Concluded |
| --- | --- | --- | --- |
| **Pattern / structural matching** | A line assigning data to innerHTML | The code structure matches the rule's pattern | Whether the data is truly untrusted or reaches the sink at runtime |
| **Dataflow / taint analysis** | A request parameter passes through functions to a query API | Under the static model, a path reaches a sensitive location | Whether this execution path occurs in the deployed build, role, and data context |
| **Configuration / API misuse** | Security setting disabled, risky API used | Code or configuration worth reviewing exists | Whether final runtime config matches that file or causes actual impact |

SAST differs from DAST in its underlying evidence:

- **Semgrep/CodeQL** typically report **files, lines, code structures, and data flows**.
- **ZAP** typically reports **URLs, HTTP methods, parameters, requests/responses, and runtime behavior**.
- SAST can see branches never exercised by tests; DAST can inspect gateway/browser configurations not visible in application source code.
- Neither **proves on its own that the entire application was tested or is vulnerability-free**.

**Reading principle:** every finding is a bounded hypothesis or observation. Understand the evidence class before assessing severity.

## 2. Layout of a SAST Finding by File and Trace

A finding typically contains:

~~~text
Tool / version       : Semgrep or CodeQL / recorded version
Rule / query ID      : rule identifier
Severity / precision : tool or rule rating
Repository / commit  : exact analyzed code revision
Primary location     : file, line, column, and code snippet
Related locations    : source, sink, or intermediate steps if present
Evidence             : code snippet, dataflow path, configuration
Recommendation       : remediation guidance, CWE reference
Triage status        : needs verification / true positive / false positive / ...
~~~

**Primary location** is where the tool chooses to anchor the result. It is **not by default the source, the sink, or the only place requiring a fix**. One rule may attach an alert to a function call, another to a variable declaration; a path query may display multiple related locations.

### Questions to Answer When Looking at a Finding

1. Does the rule define the **exact vulnerability class** under review?
2. At **which commit** do the file and line apply? Is this code built/deployed?
3. Is the highlighted line a **data source, intermediate step, sink, or just a rule match point**?
4. Is the reported dataflow **intra-procedural**, inter-procedural, or pattern-only?
5. Are there controls **outside the trace** or unmodeled by the rule?
6. What is the security impact given the **business context, permissions, and data classification**?

## 3. Reading File Paths Accurately

A hypothetical result:

~~~text
path          : services/customer-api/src/main/java/demo/repo/CustomerRepository.java
start.line    : 37
start.column  : 17
end.line      : 37
end.column    : 42
rule_id       : example/java/dynamic-sql
revision      : example-commit-sha
~~~

Reading correctly takes three steps: **locate the right repository**, **check out the exact commit**, and **inspect the region around line 37 along with surrounding lines/functions**. In a monorepo, a short filename may exist in multiple modules; relative paths must be resolved against the corresponding scan root.

### 3.1. Common Path Formats

| Format | Example | Note |
| --- | --- | --- |
| Relative path from repository | src/main/java/.../CustomerRepository.java | Must know working directory or scan root |
| Relative path in monorepo | services/customer-api/src/... | Do not confuse with a same-named file in another service |
| Absolute path from runner | /workspace/project/src/... | May not exist on a developer's machine; remap to repo root |
| Artifact URI in SARIF | services/customer-api/src/... | May depend on the run's base URI |
| Generated code | build/generated/... or dist/... | Find the originating template/source before editing |
| Libraries/dependencies | node_modules, vendor, binary/extracted code | Check code ownership, library version, and upgrade path |

**Do not edit a generated file directly and consider it fixed**: the next build may overwrite it. For code generated from OpenAPI, protobuf, annotation processors, or frontend bundlers, locate the **generation source** and where real controls must be enforced.

### 3.2. Lines and Columns Are Not Permanent Identifiers

- A new commit can insert 20 lines above the old location.
- Formatting changes, CRLF/LF, tabs, or encoding differences can shift displayed columns.
- Line numbers in another build may not match the source file the reader currently has open.
- In some reports, **end column** follows tool/format-specific character range conventions; do not infer character counts without checking the specification.
- In SARIF, line numbers are typically **1-based**; other APIs/editors may use 0-based offsets. Do not subtract 1 blindly without knowing the format.

Therefore, store **commit SHA + path + function + rule ID + snippet/fingerprint**, rather than relying solely on line numbers. A “disappeared” finding may simply mean the code shifted or the fingerprint changed.

### 3.3. Seek Context, Not Just a Single Line

Suppose the scanner flags:

~~~java
jdbcTemplate.query(sql, rowMapper);
~~~

Looking at this call alone is **not enough** to conclude SQL injection. You need to know:

- Where is the variable `sql` **constructed**?
- Does it concatenate request data into **query syntax**?
- Are placeholders and **parameter binding** used via the proper API?
- Are any helpers/validators/allowlists called beforehand?
- Can this query be invoked from an unauthenticated endpoint or only from a trusted job?
- Which arguments does the driver/JdbcTemplate actually receive?

Read the **entire function and related callers/callees**, not just the few highlighted characters.

## 4. Rules, Locations, and Evidence Serve Different Roles

| Field | Meaning | Common Mistake |
| --- | --- | --- |
| rule ID / query ID | Which logic generated the alert | Treating the ID as proof of a vulnerability |
| primary file/line | Point chosen by the rule for display | Assuming the root cause is always on this line |
| source location | Where data is considered untrusted | Failing to verify the real trust boundary |
| propagation steps | Modeled data transfer steps | Treating them as a runtime execution log |
| sink location | Where data is used in a dangerous context | Ignoring how the API is used and parameter types |
| sanitizer / barrier | Blocking or transforming condition recognized by the model | Assuming every “escape” fits the target context |
| rule severity / confidence | Estimate from the rule | Equating with triaged risk |
| message/recommendation | Summary and fix idea | Fixing mechanically without verifying the cause |

**CWE** is a weakness classification label, such as CWE-89 for SQL injection or CWE-79 for XSS; it is not an impact assessment for a specific endpoint. **CVSS**, if scored, must be evaluated from actual facts rather than computed automatically from the presence of a CWE.

## 5. Data Trace: Source → Propagation → Sink

A dataflow path can be represented as:

~~~mermaid
flowchart TD
    HTTP["HTTP request: untrusted q"] --> CT["Controller: receives q"]
    CT --> SV["Service: forwards q"]
    SV --> RP["Repository: concatenates q into SQL text"]
    RP --> SINK["Sink: JDBC query executes SQL"]
    SINK --> DB["Database"]
    V["Checkpoints: type, authorization, parameterization"] -.-> CT
    V -.-> RP
~~~

### 5.1. Source Is the Entry Point of Data Under the Model

A **source** can be:

- HTTP parameters: @RequestParam, @RequestBody, servlet request, req.query/req.body.
- Headers, cookies, URL fragments, or browser messages.
- Data from queues, webhooks, file uploads, or third-party systems.
- Data previously stored in a database and read back (**second-order flow**).
- Environment/config or external command output, depending on rule type and trust model.

**Not every source containing the word request is dangerous.** A controller might only accept values from internal accounts or behind a gateway, though you still need to check actual callers, permissions, schema validation, and trust boundaries. Conversely, data read from a database does not automatically become trusted just because it was stored.

### 5.2. Propagation Is How Data Moves or Transforms

Common steps include:

- Variable assignments or argument passing.
- Function returns, across service/repository methods.
- String concatenation, formatting, or interpolation.
- Object property access, destructuring, collection mapping.
- Writing and reading through a field/object when modeled by the tool.
- Passing through framework or library wrappers.

A dataflow step **does not necessarily represent a security-meaningful change**: sometimes it is just forwarding a variable. You must identify **where data crosses from a value into syntax/query/code**, as that is usually the dangerous boundary.

### 5.3. Sink Is Where the Processing Context Creates Risk

| Risk Type | Illustrative Sink | Typically Appropriate Control |
| --- | --- | --- |
| SQL injection | Query built via string concatenation passed to driver | Prepared statements / parameter binding |
| DOM XSS | innerHTML, insertAdjacentHTML with untrusted data | textContent for text; sanitizer when rich HTML is genuinely required |
| OS command injection | Invoking a shell with request data | Avoid shell; dedicated APIs, allowlists, and separate argv |
| NoSQL operator injection | Client-supplied filter/pipeline object passed to database | Strict schema, server-controlled query structure |
| Path traversal | Client-supplied path used for file read/write | Canonicalization, directory confinement, and file permissions |
| SSRF | Client-supplied URL used by server to make requests | Target allowlist, DNS/IP/redirect and network controls |
| Unsafe deserialization | Deserializer accepting untrusted data in unsafe configuration | Safe formats/types, disable unintended execution mechanisms |

**There is no single universal sanitizer for every sink.** HTML escaping does not cure SQL injection; URL encoding does not automatically prevent SSRF; string-type validation alone does not enforce authorization.

## 6. Three-File Java/Spring Example: Tracing from Request to JDBC

Suppose a customer search service in **isolated staging** has the following illustrative code. These snippets are intentionally abbreviated to teach path reading, not a complete production application.

### 6.1. File 1: Controller — Input Source

~~~java
// services/customer-api/src/main/java/demo/web/CustomerController.java
@RestController
class CustomerController {
    private final CustomerService service;

    CustomerController(CustomerService service) {
        this.service = service;
    }

    @GetMapping("/api/customers/search")
    List<CustomerDto> search(@RequestParam String q) {
        return service.search(q);
    }
}
~~~

**The source may be** the value `q` from the HTTP query parameter. The controller merely passes `q` to the service; declaring `@RequestParam` itself is not a vulnerability.

### 6.2. File 2: Service — Propagation

~~~java
// services/customer-api/src/main/java/demo/service/CustomerService.java
@Service
class CustomerService {
    private final CustomerRepository repository;

    CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    List<CustomerDto> search(String q) {
        String normalized = q.trim();
        return repository.searchByName(normalized);
    }
}
~~~

Calling `trim()` only removes leading/trailing whitespace; it **does not make a value safe for SQL syntax**. If SAST continues tracking `normalized`, that may be correct taint-model behavior. Do not treat cosmetic cleanup as a **security sanitizer** if it does not protect the target sink.

### 6.3. File 3: Repository — Sink

~~~java
// services/customer-api/src/main/java/demo/repo/CustomerRepository.java
@Repository
class CustomerRepository {
    private final JdbcTemplate jdbcTemplate;
    private final RowMapper<CustomerDto> rowMapper;

    CustomerRepository(JdbcTemplate jdbcTemplate,
                       RowMapper<CustomerDto> rowMapper) {
        this.jdbcTemplate = jdbcTemplate;
        this.rowMapper = rowMapper;
    }

    List<CustomerDto> searchByName(String q) {
        // INTENTIONALLY UNSAFE: input becomes part of SQL text.
        String sql = "SELECT id, name FROM customers WHERE name = '" + q + "'";
        return jdbcTemplate.query(sql, rowMapper);
    }
}
~~~

Here, `q` is concatenated into the **SQL string** and passed to the `query` method. This is the point where SQL injection risk must be examined. Actual impact also depends on reachability, database privileges, data, and execution path; but by design, concatenating input into SQL must be replaced.

### 6.4. Path SAST May Display

~~~text
Step  Role          File:line (illustrative)           Data
----  ------------  ----------------------------------  ---------------------
 1    SOURCE        CustomerController.java:12           @RequestParam q
 2    PROPAGATION   CustomerController.java:13           service.search(q)
 3    PROPAGATION   CustomerService.java:11              normalized = q.trim()
 4    PROPAGATION   CustomerService.java:12              searchByName(normalized)
 5    CONSTRUCTION  CustomerRepository.java:17           SQL text + q
 6    SINK          CustomerRepository.java:18           jdbcTemplate.query(sql, ...)
~~~

**Line numbers are illustrative**, and must not be taken as real file addresses. A tool may display fewer steps, anchor the finding at the string concatenation, or highlight only the JDBC call. **The absence of an intermediate step in the UI does not prove the data was blocked**; it may simply reflect trace compaction.

### 6.5. Fixing via Proper Parameterization at the Sink

~~~java
List<CustomerDto> searchByName(String q) {
    String sql = "SELECT id, name FROM customers WHERE name = ?";
    return jdbcTemplate.query(sql, rowMapper, q);
}
~~~

The value `q` is passed via **parameter binding** rather than concatenated into SQL syntax. The example uses the `JdbcTemplate` overload taking `RowMapper` and varargs arguments; in a real project, confirm the API/driver version and mapping behavior. **Parameterization is the primary control against SQL injection for values**, yet you still need:

- **Authorization:** which customers and which tenant is the caller allowed to search?
- **Input policy:** length, type, and character limits appropriate for business logic and query cost.
- **Output policy:** avoid returning unnecessary private fields.
- **Database permissions:** least privilege for the application account.
- **Resource controls:** timeouts, pagination, indexing, rate limits.

Do not attempt to solve injection merely by stripping quote characters from input; that easily breaks valid data and does not replace parameterization.

## 7. Reading Traces Without Confusing Source, Sink, and Root Cause

When inspecting inter-procedural findings, make **two passes**:

**Forward pass (source → sink):** starting from the request, follow each assignment/call to see where the value changes type, structure, or trust level. **Backward pass (sink → source):** starting from execution, inspect all callers that can reach the sink and any prior controls.

### Trace-Following Checklist

| Question | What to Inspect | What If Unclear? |
| --- | --- | --- |
| Where does input originate? | request/queue/DB and associated principal | Mark source unconfirmed |
| Is the value transformed? | trim, parse, cast, encode, map, concat | Do not call every transform a sanitizer |
| Is there type/schema validation? | Accepts only string/enum/ID? | Check that validation applies to the exact branch |
| Is parameterization/escaping right for the sink? | Placeholders and binding; context-specific output encoding | Evaluate how data enters actual syntax |
| Is there authorization? | role, scope, tenant, object ownership | A separate authorization bug may exist |
| Is the sink reachable? | route, feature flag, build, caller, framework | Separate modeled possibility from runtime |
| Are there other paths to the sink? | overloaded methods, wrappers, callbacks | Do not fix only one caller of a shared helper |
| What steps did the tool omit? | compacted path, external libraries, missing models | Record analysis limits and review manually |

### Pay Special Attention to “Broken” Dataflow Paths

A trace may stop at a custom helper such as `executeQuery(...)` without entering the database driver. That **does not automatically prove safety**: the query may simply not model the wrapper. Conversely, if the engine treats every `executeQuery(...)` call as a sink, a false positive can occur when the helper actually takes a fixed SQL template and binds parameters safely.

**Read the implementation or contract of the wrapper**, rather than guessing from its function name.

## 8. Distinguishing Taint Tracking from Call Graphs

A **call graph** shows that function A can call B, and B calls C. It **does not prove** that data from variable `q` enters the dangerous argument of C. **Dataflow/taint tracking** follows values and data propagation paths; it is generally more meaningful when assessing injection.

Example:

~~~java
void handle(String userInput) {
    auditService.record("search invoked");
    repository.searchByName(userInput);
}
~~~

A call graph may include both `auditService.record` and `repository.searchByName`. Yet `userInput` **does not enter** the `auditService.record` argument in this example. Do not label both calls as sinks of the same dataflow path.

### Technical Factors Affecting Accuracy

- **Aliasing:** two variables reference the same object; mutating a field in one place affects the other.
- **Interprocedural flow:** data passes across parameters/return values between functions.
- **Implicit flow:** data controls a branch without being copied directly; many taint analyses do not fully track this.
- **Dynamic dispatch/reflection:** calls resolved at runtime, hard to model statically.
- **Async callbacks/events:** data flows across promises, handlers, queues, or framework state.
- **Serialization/deserialization:** source is an object/JSON, sink may consume nested fields.
- **Custom libraries/frameworks:** queries may require extra models for sources, sinks, or sanitizers.

In reports, distinguish **static analysis limitations** from **confirmed program behavior**. Do not lower the priority of a strong signal solely because a trace omits steps; nor escalate to “confirmed exploit” just because a path is long.

## 9. Semgrep: Reading Reports by File and Match Span

**Semgrep** finds structural code patterns and, with appropriate rule types/features, performs dataflow analysis. A result typically includes **check_id, path, start/end, and extra**; exact fields depend on rule type, engine, version, and output format.

### 9.1. Abbreviated JSON Example

~~~json
{
  "results": [
    {
      "check_id": "demo.javascript.dom-html-sink",
      "path": "src/ui/notice.js",
      "start": { "line": 14, "col": 3 },
      "end": { "line": 14, "col": 35 },
      "extra": {
        "message": "Review untrusted data assigned to innerHTML",
        "severity": "WARNING",
        "metadata": {
          "category": "security",
          "cwe": ["CWE-79"]
        }
      }
    }
  ],
  "errors": []
}
~~~

This is **illustrative output**, not a real scan capture. Certain versions/results may add fingerprints, metavars, fixes, traces, and other fields. Do not hard-code an assumption that every report includes dataflow.

### How to Read Each Field

| Field | Interpretation | Additional Check |
| --- | --- | --- |
| results[] | Findings returned for the run | Were any rules/files skipped? |
| check_id | Rule ID | Does the rule actually use pattern or taint? |
| path | File containing match | Is it part of the built/deployed source? |
| start.line / start.col | Start of code span | Which revision do the line numbers match? |
| end.line / end.col | End of highlighted span | Do not infer exact character counts across encodings/tools |
| extra.message | Short explanation | Open the rule docs and full code context? |
| extra.severity | Rule severity rating | Does not replace triage verdict |
| extra.metadata | Tags, CWE, extended metadata | Only rule/tool-provided metadata |
| errors[] | Scan errors if any | Parse/scan errors can cause missing coverage |

### 9.2. A Pattern Match Does Not Imply Source–Sink Flow

Example:

~~~javascript
const notice = new URLSearchParams(window.location.search)
  .get("notice") || "";

document.querySelector("#notice").innerHTML = notice;
~~~

If the rule is merely:

~~~yaml
rules:
  - id: demo.javascript.dom-html-sink
    languages: [javascript, typescript]
    severity: WARNING
    message: "Review an HTML parsing sink"
    pattern: $EL.innerHTML = $DATA
~~~

It may highlight the **innerHTML assignment line**, even when `$DATA` is a safely constructed string. To establish XSS, trace the source of `notice`, controls/sanitizers, and runtime rendering. If the rule uses **taint mode**, results may include a trace as supported by the engine, but inspect the **rule's source/sink definitions** instead of assuming everything is modeled.

### 9.3. Comparing Two Scans

A new rule or changed file include/exclude settings can increase or decrease findings even when code has not changed. Record:

- Semgrep version and ruleset version.
- Scanned targets (directories, languages, include/exclude).
- Commit SHA and scan mode.
- Parse errors, timeouts, or skipped files.
- Fingerprints/matches when available, though not as a substitute for root-cause identity.

**Do not conclude “fixed” simply because a finding disappeared** after moving a file, disabling a rule, or changing scan scope.

## 10. CodeQL: Reading Locations and `codeFlows` in SARIF

**CodeQL** typically outputs results in **SARIF** for code scanning integrations, or other formats depending on tooling. For queries with path visualization, SARIF stores the primary location in **results[].locations** and data flows in **results[].codeFlows**.

### 10.1. Illustrative SARIF Data

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "CodeQL",
          "rules": [
            { "id": "example/java/dynamic-sql" }
          ]
        }
      },
      "results": [
        {
          "ruleId": "example/java/dynamic-sql",
          "level": "error",
          "message": {
            "text": "Untrusted input may reach dynamic SQL"
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "services/customer-api/src/main/java/demo/repo/CustomerRepository.java"
                },
                "region": { "startLine": 18 }
              }
            }
          ],
          "codeFlows": [
            {
              "threadFlows": [
                {
                  "locations": [
                    {
                      "location": {
                        "physicalLocation": {
                          "artifactLocation": {
                            "uri": "services/customer-api/src/main/java/demo/web/CustomerController.java"
                          },
                          "region": { "startLine": 12 }
                        }
                      }
                    },
                    {
                      "location": {
                        "physicalLocation": {
                          "artifactLocation": {
                            "uri": "services/customer-api/src/main/java/demo/repo/CustomerRepository.java"
                          },
                          "region": { "startLine": 18 }
                        }
                      }
                    }
                  ]
                }
              ]
            }
          ]
        }
      ]
    }
  ]
}
~~~

**Note:** this is an abbreviated learning example with synthetic query IDs and line numbers; **not an official CodeQL output**. Real CodeQL paths can include multiple related locations, step descriptions, intermediate nodes, and metadata. Not every CodeQL query produces **codeFlows**.

### 10.2. Reading SARIF Structure

| Field | Practical Meaning |
| --- | --- |
| runs[].tool.driver | Tool name, rule definitions, and metadata |
| results[].ruleId | Query/rule that generated the finding |
| results[].level | SARIF result level; not a runtime verdict |
| results[].message | Alert text |
| results[].locations | Primary location chosen for display by the tool |
| results[].codeFlows | One or more code flows if the query reports paths |
| threadFlows[].locations[] | Trace steps; check order and per-step descriptions |
| artifactLocation.uri | Associated file/artifact, usually a relative URI |
| region.startLine/startColumn | Highlighted region span |
| partialFingerprints | Can help track findings across runs when present |

When SARIF uses relative URIs, determine the **repo/build root** or base URI declared by the producer; do not treat a relative URI directly as an absolute local machine path.

### 10.3. The Final Location Is Not Always the Only Place to Fix

CodeQL may place the **primary location at the sink**, while the root cause lies where **query text is built** or where a helper passes untrusted data. For example, fixing only one controller by banning a few characters does not protect other call paths into a shared repository. A more durable fix is usually **parameterization where the query is constructed** plus unit/integration tests covering all callers.

### 10.4. CodeQL Database, Build, and Coverage

Results depend on how the CodeQL database was built and whether the extractor analyzed the code. When findings or paths are missing:

- Check the exact language, build mode, and CodeQL/query versions.
- Check which source/generated files were extracted.
- Check whether dependencies, framework models, or API wrappers are modeled.
- Check whether the query is a **path query** or reports only a single location.
- Document limitations rather than assuming all branches are safe.

A query result from an old commit does not prove the state of a new deployment; reconcile **commit/build/deploy**.

## 11. Interpreting Sanitizers and Barriers in Traces

The word **sanitizer** is frequently misused. It means an operation that **addresses the exact risk at a specific sink**, not simply “the input passed through a transform function.”

| Transform / Control | Protects Which Sink? | Limitations |
| --- | --- | --- |
| trim(), lowercase() | Business text normalization | Does not prevent SQL injection, XSS, or OS command injection |
| String / enum type checking | Restricts input shape | Does not automatically enforce object authorization or output encoding |
| Prepared statement with parameter binding | Prevents data from becoming SQL syntax in value positions | Does not replace read permissions or table/column allowlists |
| textContent | Inserts data into DOM as text | Unsuitable if rich HTML rendering is genuinely required |
| HTML escaping | Protects HTML text/attributes in the matching context | Not automatically valid for JS code, URL schemes, or CSS |
| URLSearchParams | Encodes query components | Does not replace URL destination validation or SSRF controls |
| MongoDB filter schema/allowlist | Prevents clients from controlling query structure | Still requires server-side tenant authorization |
| Authorization middleware | Restricts operations by principal | Does not prevent injection within authorized logic |

### Handling Cases Where SAST Still Alerts After a Control Is Added

Suppose CodeQL still reports source → sink even after a developer added a wrapper:

~~~java
String normalized = inputSanitizer.clean(q);
return repository.searchByName(normalized);
~~~

**Do not assume the finding is a false positive** because of the name `inputSanitizer.clean`. Read the implementation: does it genuinely keep data out of SQL syntax or only strip whitespace? If it HTML-encodes, it still does not protect a SQL sink. If the repository uses parameter binding underneath, the rule may lack a wrapper model and require an added model or an evidence-backed suppression.

A **barrier in a CodeQL/Semgrep taint model** means the **tool modeled** that data is blocked; that must still be verified against actual implementation. Conversely, the absence of a barrier in the report does not by itself prove the application lacks protection.

## 12. Identifying False Positives, False Negatives, and Insufficient Evidence

### 12.1. When Do False Positives Commonly Occur?

- A pattern only sees `innerHTML`, while the value is fixed HTML constructed by the program.
- A query wrapper uses parameterization internally, but the rule treats it as a dangerous sink.
- The taint model fails to recognize a context-appropriate sanitizer or validation branch.
- The flagged file is sample/test/generated code that is never deployed, yet the rule scans the whole repository.
- A deprecated callback or route remains in source code.
- A dataflow path is constructed across branches that cannot co-occur at runtime (requires control-flow/branch verification).

**False positives must be proven**, not based on a gut feeling that “this looks safe.” Document the code/test justification and rule version.

### 12.2. Where Do False Negatives Come From?

- Modules/languages/frameworks unsupported by the rules.
- Excluded files, failed builds, CodeQL extractor missing code, or scan timeouts.
- Data flowing through unmodeled libraries, reflection, IPC, message queues, or generated code.
- Multiple sink/alias variants where the rule only looks for one pattern.
- Overly broad sanitizer modeling that cuts off valid data paths.
- Runtime permissions or configurations creating vulnerabilities invisible to a source scanner.

**“No findings” does not mean all data is safe**; check ruleset coverage and applicability.

### 12.3. Distinguishing Verdicts

| Verdict | Meaning | Example |
| --- | --- | --- |
| **True positive** | Real security condition violating policy with matching evidence | HTTP input concatenated into SQL reaching a database query |
| **False positive** | Rule matched, but verified context does not create the described risk | Query helper uses proper parameter binding and source is a value only |
| **Needs information** | Insufficient data about wrappers, callers, build, or policy | Implementation not visible within review scope |
| **Not applicable** | Path is not part of the deployed build/evaluated scope | Example file never built, backed by evidence |
| **Duplicate** | Same root cause as an already recorded finding | Semgrep and CodeQL both report the same dynamic SQL sink |
| **Risk accepted** | Real finding accepted with authority, scope, and expiration | Never equate with false positive |

Tool severity, rule confidence, and actual priority are distinct concepts. A **low-severity true positive** is still a true positive; an unverified **High** alert may belong in needs information.

## 13. Triage Workflow Starting from a Code Line

~~~mermaid
flowchart TD
    A["Receive SAST finding"] --> B["Correct commit/repo/module/rule?"]
    B --> C["Read primary file/line and function"]
    C --> D{"Source-sink trace present?"}
    D -->|Yes| E["Follow source → propagation → sink and back"]
    D -->|No| F["Review pattern, callers/callees, and data"]
    E --> G["Check validators, sanitizers, binding, auth"]
    F --> G
    G --> H{"Enough evidence and context?"}
    H -->|No| I["Needs information + concrete next action"]
    H -->|Yes| J{"Dangerous condition real?"}
    J -->|No| K["False positive / Not applicable with rationale"]
    J -->|Yes| L["True positive: root cause and impact"]
    L --> M["Fix + test + retest on new commit"]
~~~

### Step 1 — Pin the Revision

Record:

- Repository/service/module.
- Commit SHA, branch or tag, build/deployment revision if available.
- Rule ID and ruleset/query pack version, tool version.
- Scan scope, exclusions, parse/build errors.

If an alert comes from a PR branch while DAST is running in staging against an older `main` build, **do not stitch them together as a runtime-verified path**.

### Step 2 — Open the File and Read Surrounding Code

Read the function containing the flagged line, upstream data construction, and related callers/callees. Avoid fixing based on a few-line screenshot missing imports or middleware. In a monorepo, locate the exact module and package.

### Step 3 — Walk Each Trace Step

Ask at each segment:

1. Does this variable actually hold a value from the source?
2. What type is the data converted into at this step?
3. Is there any cleanup/validation, and does it match the sink?
4. Are there alternative call paths or permission branches?
5. Did the tool skip a wrapper/framework that changes the conclusion?

### Step 4 — Verify Impact on Test Data When Needed

SAST alone can be sufficient to recommend fixing an unsafe code structure. If runtime verification is required, use only **authorized staging**, synthetic accounts and data, low-impact endpoints, and limits on requests/concurrency/duration. For SQL injection, you can often prove the fix through **unit/integration tests of the query builder and parameter binding** without sending exploit payloads.

### Step 5 — Record Verdict and Action

Do not write “false positive” merely because reproduction failed. If evidence is incomplete, record **needs information**, who will check what, and closure criteria. If confirmed, separate **root cause**, blast radius, and concrete fix plan.

## 14. Translating a Code Line into a Layer-Appropriate Fix Recommendation

| SAST Finding | Flagged Line | Root Cause to Investigate | Fix Direction and Test |
| --- | --- | --- | --- |
| SQL injection | jdbcTemplate.query(sql, ...) | Variable `sql` concatenates input into syntax | Parameter binding in repository; query integration test |
| DOM XSS | element.innerHTML = value | `value` comes from uncontrolled URL/API | `textContent` if text only; DOM regression test |
| OS command | ProcessBuilder("sh","-c",command) | Input enters command string passed to shell | Drop shell, structured argv/API, allowlist and test |
| NoSQL operator injection | collection.find(req.body.filter) | Client controls query document | Strict schema, server-side filter and authz |
| Sensitive data exposure | res.json(entity) | Serializer includes internal fields in response | DTO allowlist / response contract and key assertions |
| Path traversal | Files.readString(base.resolve(input)) | Path not confined to target directory | Canonical path confinement, file permissions, fixture test |

Do not **patch only the single line flagged by the scanner** if the root cause lives in a shared helper. For instance, if multiple controllers call a repository that concatenates SQL, blocking input in one controller **leaves all remaining call paths vulnerable**. Fix at the **trust boundary** and verify all callers.

### Pitfall: “Adding a Well-Named Sanitizer” Just to Silence an Alert

If a rule treats any function named `sanitize` as protective, adding an empty wrapper or calling only `trim` may silence the scanner without changing security semantics. **Tests must verify how data reaches the sink**: SQL uses placeholders and bound values; HTML renders as text; APIs omit sensitive fields; unauthorized operations produce no side effects.

## 15. Regression Testing for the Java/Spring Example

You do not need to fire dangerous payloads into production to verify a **parameterized query**. With integration tests against a test database, you can verify that input containing special characters is still treated as a value, search results are accurate, and tenants remain isolated per business rules.

### 15.1. Unit Test for the Repository Adapter

One structural check mocks `JdbcTemplate`:

~~~java
// Illustrative JUnit + Mockito example, assuming repository and rowMapper exist.
@Test
void searchUsesBoundParameter() {
    String searchedName = "Demo O'Reilly";
    repository.searchByName(searchedName);

    verify(jdbcTemplate).query(
        eq("SELECT id, name FROM customers WHERE name = ?"),
        same(rowMapper),
        eq(searchedName)
    );
}
~~~

**Limitation:** this illustrative test checks the bound query invocation; it does not prove database policy, object authorization, or every SQL variant in the application. Real projects require full imports, mock/fixture setup, and matching overload resolution.

### 15.2. Integration Test Against a Test Database

1. Seed two synthetic records, including names with special characters, without using real user data.
2. Call the repository through the service using the test string.
3. Verify the result returns **only the expected business match**, without altering SQL query structure.
4. If the API is multi-tenant, test tenants A/B with separate permissions to ensure no data leakage.
5. Verify query timeouts/limits and that logs do not record credentials.
6. Re-run SAST on the fix commit to inspect related rules/paths.

### 15.3. Recording Retest Evidence

~~~text
Finding ID       : SAST-DEMO-014
Original commit  : example-before-sha
Original sink    : CustomerRepository.searchByName()
Fix commit       : example-after-sha
Fix strategy     : Prepared SQL with bound parameter
Unit test        : searchUsesBoundParameter — PASS
Integration test : search with synthetic data — PASS
SAST rerun       : completed, rule coverage recorded
Verdict          : resolved / verified in fixed build
~~~

A SAST rule no longer appearing **only means that within that scan scope the finding was not emitted**. A verified conclusion is far stronger when backed by code diff, tests, and confirmation on the deployed build.

## 16. Automating Finding Reading in CI/CD

~~~mermaid
flowchart LR
    PR["Pull request / commit"] --> SCAN["Semgrep + CodeQL"]
    SCAN --> OUT["JSON/SARIF + tool/config metadata"]
    OUT --> N["Normalize file/line/rule/source/sink"]
    N --> C["Compare baseline / deduplicate"]
    C --> T["Triage, owner, impact, root cause"]
    T --> G{"Policy gate"}
    G -->|Fix| FIX["Code change + regression tests"]
    FIX --> PR
    G -->|Approved| D["Deploy staging + DAST when appropriate"]
    D --> R["Retest / report / cleanup"]
~~~

### 16.1. Normalizing Without Losing Traces

An internal governance record can store:

~~~yaml
sast_finding:
  id: "demo-sast-014"
  tool: "CodeQL"
  query_id: "example/java/dynamic-sql"
  repository: "demo-monorepo"
  service: "customer-api"
  revision: "example-commit-sha"

  primary_location:
    path: "services/customer-api/src/main/java/demo/repo/CustomerRepository.java"
    line: 18
    function: "searchByName"

  flow:
    source: "CustomerController.search(q)"
    propagation:
      - "CustomerService.search(q)"
      - "CustomerRepository.searchByName(q)"
    sink: "jdbcTemplate.query(sql, rowMapper)"
    runtime_confirmed: false

  assessment:
    tool_severity: "error"
    verdict: "needs-information"
    business_impact: "not-assessed"
    owner: "customer-api-team"

  remediation:
    plan: "Use SQL parameter binding and add regression tests"
    retest_status: "pending"
~~~

This is **illustrative internal YAML**, not a format read directly by CodeQL/Semgrep. Example fields represent triage interpretation, not an implication that the engine automatically supplies every step or business impact. Keep both **secure raw SARIF/JSON** and a reference to the scan run to avoid losing evidence.

### 16.2. Fingerprints, Baselines, and Duplicates

- Two scanners flagging the same sink may be **two observations of one root cause**, but source/commit/call path must be verified.
- Two findings with the same CWE in two different functions **are not necessarily duplicates**.
- Fingerprints can change when code is formatted, files move, or rulesets update.
- When comparing on a PR diff, ensure rules actually scan the necessary locations; “new findings only” does not prove older code is safe.
- When remediating a shared helper, retest **all related callers and endpoints**.

### 16.3. Gates Must Distinguish Real Bugs from Tool Execution Failures

| Status | Meaning | Handling |
| --- | --- | --- |
| **COMPLETED_NO_FINDINGS** | No findings under the executed ruleset and scope | Record coverage; do not certify the entire system safe |
| **COMPLETED_WITH_FINDINGS** | SAST alerts requiring triage | Decide based on verified risk/confidence |
| **INCOMPLETE_PARSE/BUILD** | Files were not fully parsed/extracted | Fix build/config; never treat as PASS |
| **INCOMPLETE_COVERAGE** | Missing language, directory, or critical rules | Expand scope; do not hide inside total counts |
| **TOOL_FAILURE** | Runner/scan error or timeout | Separate from security verdict |
| **RISK_ACCEPTED** | Real issue with time-bound approved exception | Store owner, scope, expiry, and compensating controls |
| **VERIFIED_FIXED** | Code fix + valid test/retest | Close ticket with evidence and revision |

**Useful metrics:** time to triage, time to remediate, verified false-positive rate, new dataflow paths by risk, scanned files/languages, and complementary DAST endpoint/role coverage. Never use **decreasing finding count** as the sole KPI: it could stem from ruleset or scan coverage changes.

## 17. Exercise 1 — Reading a Semgrep Finding

Record:

~~~text
Tool      : Semgrep
Rule      : demo.javascript.dom-html-sink
Path      : src/ui/notice.js
Start     : line 14, column 3
Severity  : WARNING
Code      : noticeElement.innerHTML = message
Message   : Review an HTML parsing sink
Commit    : example-commit-a
~~~

### Questions

1. What do you know for certain from this record?
2. Can you conclude that `message` is uncontrolled user data?
3. Which lines of code must you open to verify?
4. If `message` is constructed from a hardcoded developer-written object, what could the verdict be?
5. If `message` comes from a URL query and only plain text needs to be displayed, what is a reasonable fix?

### Answers

1. You know the rule matched in **src/ui/notice.js**, line 14, on an assignment to **innerHTML** in commit A. Severity is rule-assigned.
2. **No.** This is only a structural match; there is no source/trace yet.
3. Read the function containing line 14, where `message` is initialized, callers, sanitizers/validation, rendering path, and related helpers.
4. If the HTML is completely constant, cannot be influenced by external data, and context is proven, it can be a **false positive for XSS risk** even though the pattern still matches.
5. Use **textContent** and add a DOM test verifying that an HTML marker renders only as text.

## 18. Exercise 2 — Reading a CodeQL Path Across Three Files

~~~text
Tool      : CodeQL (simulated output)
Query     : example/java/dynamic-sql
Source    : CustomerController.java:12 @RequestParam q
Step 1    : CustomerService.java:11 q.trim()
Step 2    : CustomerRepository.java:17 SQL text + q
Sink      : CustomerRepository.java:18 jdbcTemplate.query(sql, ...)
Commit    : example-commit-b
~~~

### Questions

1. Why is `q.trim()` not necessarily a SQL sanitizer?
2. Can the primary location be at the sink even if the issue starts at the source?
3. If the repository method switches to SQL with placeholders and bound values, how should it be evaluated?
4. If the scanner misses a `QueryService` wrapper, can you conclude it is safe?
5. After fixing, what evidence should be saved in the ticket?

### Answers

1. `trim()` only normalizes whitespace; SQL injection is about data becoming **SQL syntax**, not presence or absence of leading/trailing spaces.
2. **Yes.** The primary location is often attached where risk manifests. The source and propagation steps may live in other files.
3. **Proper parameterization** is the primary fix for SQL values; verify API/binding, regression tests, and separate data/permission controls. If the rule still fires, check modeling before treating it as a real bug.
4. **No.** Missing wrapper models can cause false negatives; read the implementation and test it.
5. Record the original rule/path, before/after commits, code fix, unit/integration test results, SAST rerun, and scope/coverage.

## 19. Exercise 3 — When Two Reports Disagree

Suppose:

- **Semgrep** flags a helper call in `src/api/CustomerApi.java` by pattern.
- **CodeQL** reports a path source → helper → repository sink.
- **ZAP** in staging returns HTTP 400 for a mistyped request and emits no findings.

**Can you conclude “CodeQL is wrong because ZAP found no bug”?** No. Several possibilities exist:

- DAST failed to drive input into the vulnerable execution path.
- ZAP is testing a **different revision** than SAST.
- Validation on one branch blocked the test request, while another path remains untested.
- The SAST rule did not model the helper's sanitizer/binding.
- Staging genuinely already has the fix while static analysis ran on an older commit.

**How to handle:** align commit/deployment, inspect the rule and trace, trace the code using source–sink analysis, add unit/integration tests at the right boundary, and run controlled DAST on fixtures when needed. Do not vote by how many tools alerted.

## 20. Common Mistakes

| Mistake | Consequence | How to Handle |
| --- | --- | --- |
| Reading only severity | Wrong prioritization and false positives | Read rule, path, evidence, and business impact |
| Fixing by line number without locking commit | Editing the wrong code | Identify repository/commit/function |
| Treating primary location as sole root cause | Missing related helpers/callers | Walk dataflow forward and backward |
| Confusing call graph with dataflow | Wrong claims about data reaching sinks | Track specific variables/arguments and fields |
| Treating trim, lowercase, or HTML escaping as universal sanitizers | Context-mismatched fixes | Identify the sink, then choose the right control |
| Treating a CodeQL path as a runtime trace | Unproven exploit claims | Treat path as a static model; test when needed |
| Treating a Semgrep structural match as taint proof | Overstated XSS/injection conclusions | Check rule type and trace source |
| Treating missing codeFlows as no dangerous flow | False negatives | Check query type and framework coverage |
| Editing dist/generated files | Overwritten on next build | Fix the originating source/template |
| Closing a finding because the rule stopped alerting | Issue may have moved or scope changed | Test the fix and compare coverage/ruleset |
| Merging all findings with the same CWE | Loses independent bugs | Group by root cause and location/flow |
| Copying tokens, PII, or secrets into tickets | Causes a new leak | Redact and keep minimal evidence |
| Dismissing SAST finding because DAST was silent | Misses unexecuted paths | Reconcile revision, role, and request coverage |
| Build fails in pipeline yet reports 0 findings | Severe blind spot | Separate gate for incomplete/tool failures |

## 21. SAST Finding Handoff Checklist

**Location**

- [ ] Confirmed tool/version/ruleset and rule/query ID.
- [ ] Recorded repo/service/module, commit SHA, path, line/column, and function.
- [ ] Opened surrounding code; did not rely solely on a highlighted screenshot.
- [ ] If the file is generated, located the true source generator.
- [ ] Checked which files/languages were excluded or had parse/build errors.

**Data Trace**

- [ ] Identified whether the finding is pattern, dataflow/taint, or configuration.
- [ ] Located source, propagation, and sink; noted any missing steps.
- [ ] Distinguished call graph from specific value flow.
- [ ] Checked type/schema, sanitizers, parameter binding, and authorization in context.
- [ ] Audited helpers, wrappers, callbacks, and other callers of the sink.
- [ ] Distinguished static paths from runtime execution proof.

**Verdict and Remediation**

- [ ] Clearly recorded what the tool observed and what still needs verification.
- [ ] Verdict has rationale: true positive, false positive, needs information, or other status.
- [ ] Fix targets the root cause rather than merely suppressing the rule.
- [ ] Includes owner, policy-based priority, fix commit, and acceptance criteria.
- [ ] Unit/integration regression tests verify behavior, not just alert disappearance.
- [ ] If DAST is needed, restricted to staging, test roles, synthetic data, RPS, and request budgets.

**CI/CD and Reporting**

- [ ] Stored raw JSON/SARIF securely and linked normalized finding to the scan run.
- [ ] Prevented exposure of cookies/tokens/API keys and personal data in artifacts.
- [ ] When comparing two scans, checked ruleset and coverage differences.
- [ ] Tool failures or incomplete parses/builds are never marked PASS.
- [ ] Retest records exact commit/deployment and still checks related callers/operations.

## Key Takeaways

Reading a SAST report effectively means **following evidence from file and line locations to the meaning of the data flow**, rather than reading only bug names or severity ratings. **Semgrep** can show structural matches and, with appropriate rules, taint traces; **CodeQL** can present paths in SARIF/codeFlows when queries support it. Identify the **source, each propagation step, the sink, context-appropriate controls, and the analyzed commit**. A static trace does not by itself prove runtime exploitation, nor can it be dismissed merely because a DAST probe did not detect a bug. Reliable conclusions require **code review, regression testing, coverage verification, and a root-cause fix**, documented clearly in your DevSecOps/CI/CD workflow.
