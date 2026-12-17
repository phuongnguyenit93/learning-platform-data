# Structure of a Finding: Rule, Location, Evidence, and Recommendation

## Lesson Objectives

When running **SAST** with Semgrep or CodeQL, or **DAST** with OWASP ZAP, the output is not simply a list of “security bugs”. Each alert line is a **finding**: the tool records a code pattern, a data flow, or an application behavior that may be related to risk. The reader needs to know **what the tool detected, where, based on what evidence, and what remediation it recommends** before confirming or dismissing it.

This lesson belongs to the **Interpreting Findings** chapter in the **DEVSECOPS_SAST_DAST** module. Following the module objectives, we distinguish static security analysis on **source code** from dynamic testing on a **running application**, practice reading and verifying results, handling false positives, and integrating checks into CI/CD. The three tools used throughout this lesson are **Semgrep, CodeQL, and OWASP ZAP**; examples do not depend on a specific version.

After this lesson, you will be able to:

- Explain the four core parts of a finding: **rule**, **location**, **evidence**, and **recommendation**.
- Read accompanying fields such as **tool/version, rule ID, severity, confidence, CWE, URL, file/line, source/sink, and HTTP request/response**.
- Distinguish the **location the tool points to** from the **root cause** that needs to be fixed.
- Evaluate the strength of evidence in SAST and DAST without jumping to conclusions from a rule name or status code.
- Normalize findings from multiple tools, deduplicate them, evaluate false positives, and identify the remediation owner.
- Write an actionable ticket containing evidence, a proposed fix, regression tests, and a clear status for CI/CD.

## 1. A Finding Is Not Proof of Exploitability

A finding is a **scoped statement** made by a tool: “At a given location, my rule observed a potentially dangerous condition or signal.” That signal may be:

- A **syntactic pattern**: the code assigns data to the DOM using innerHTML.
- A **static data path**: a value from a request is passed to a notable sink.
- A **runtime response attribute**: a session cookie lacks the Secure attribute.
- A **reaction to a controlled probe**: a test input changes a response in a way that requires verification.
- A **scanner configuration or execution error**: failed login, unreachable endpoint, or false positive.

Therefore, three questions must be separated:

1. **Did the rule match or did the measurement occur?** This is the tool observation layer.
2. **Does that condition constitute a vulnerability in the real context?** This is the technical and policy verification layer.
3. **What is the risk to the product and what needs to be done?** This is the impact assessment, prioritization, and remediation layer.

A match on innerHTML may be a real issue or may only handle a hardcoded constant string; an HTTP 500 response may be an input-handling bug or an infrastructure failure; a “High” alert is not yet proof of exploitability. **Do not use a single field to make the final decision.**

### Four-Component Model

~~~mermaid
flowchart TD
    F["A security finding"] --> R["1. Rule: what is detected and why?"]
    F --> L["2. Location: which file/line or URL/endpoint?"]
    F --> E["3. Evidence: which code path or request/response?"]
    F --> C["4. Recommendation: how to fix the root cause and verify?"]
    R --> T["Triage: validate context and impact"]
    L --> T
    E --> T
    C --> T
    T --> D["Verdict + owner + priority + regression test"]
~~~

## 2. Common Data Fields in a Finding

Field names differ across Semgrep, CodeQL, ZAP, and result management systems, but their general meanings are largely similar.

| Group | Fields to Look For | Question to Answer |
| --- | --- | --- |
| Scan source | tool, tool_version, scanner_profile, scan_id | Which tool ran, and with which configuration/rule set? |
| Identification | finding_id, rule_id, fingerprint | Can this alert be distinguished and tracked across runs? |
| Rule | title, message, description, CWE, reference | What is the detected condition and the described weakness class? |
| Location | file, line, column, function, URL, HTTP method, parameter | Where does the finding attach in source code or the running application? |
| Evidence | snippet, dataflow, code path, request, response, observed value | What did the tool rely on to raise the alert? |
| Tool assessment | severity, confidence, risk, level | What level did the tool assign and how certain is the signal? |
| Remediation | recommendation, solution, fix, remediation | What control does the tool recommend? Does it match the root cause? |
| Context | repo, commit, branch, build, deployment, environment, account/role | Which version and scope do the results belong to? |
| Lifecycle | first_seen, last_seen, status, owner, exception | Who is responsible, and has it been verified, fixed, or granted an exception? |

**Not every finding has all fields.** A simple Semgrep rule may only have file/line/message; a CodeQL path query may have multiple dataflow steps; a ZAP alert may store URL, request/response, and parameter without knowing the source file. Missing fields must be treated as **evidence limitations**—never fill them in with guessed values.

### “Severity”, “Confidence”, and “Risk” Are Not Synonymous

- **Tool-assigned severity:** the estimated seriousness of the **issue type**; it may be ERROR/WARNING/INFO, High/Medium/Low, or another scale.
- **Confidence:** how confident the tool is in the reported condition or the certainty of the detection method, **not the probability of a successful attack**.
- **Triaged risk:** the level of impact in the specific product, after reviewing data, permissions, reachability, existing controls, and feasibility.
- **CVSS (if used by the organization):** a scoring methodology whose inputs must be accurately determined; **never infer a CVSS score solely from a “High” label**.
- **Priority:** the operations/engineering team's remediation order, which may also consider exposure, SLA, and asset value.

A finding with high confidence because a **header is genuinely missing** may still carry lower risk than expected if it is on a non-sensitive public endpoint. Conversely, a low-confidence SAST rule may lead to a critical issue if real data proves cross-tenant access is possible.

## 3. First Component: Rule

The **Rule** describes the detection logic. When reading a finding, first identify:

1. **Rule ID:** a stable identifier within the rule set, for example demo.javascript.html-parsing-sink.
2. **Name/title:** a summary, not a replacement for the full description.
3. **Message and description:** the conditions that cause the rule to match, its limitations, or assumptions.
4. **Evidence type:** pattern matching, taint/dataflow, configuration analysis, passive/active DAST.
5. **Metadata:** CWE/OWASP, references, tags, tool-assigned severity/confidence.
6. **Rule version/config:** version and how it was enabled; the same source code may produce different results if the rule changes.

### 3.1. An Illustrative Semgrep Rule

~~~yaml
rules:
  - id: demo.javascript.html-parsing-sink
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      String assigned to an HTML parsing sink.
      Check data source and sanitizer; if only plain text is needed,
      prefer textContent over innerHTML.
    pattern: $ELEMENT.innerHTML = $VALUE
    metadata:
      category: security
      confidence: MEDIUM
      cwe:
        - "CWE-79: Improper Neutralization of Input During Web Page Generation"
~~~

This rule looks for a **syntactic pattern**. It does not prove that $VALUE comes from a user, does not know whether any sanitizer is valid, and does not inspect all forms of HTML construction. The same rule can:

- **Match the pattern with no vulnerability:** assigning fixed HTML content constructed solely by the application.
- **Fail to match despite real risk:** data passing through a helper to insertAdjacentHTML or another DOM library.
- **Match and be a real issue:** client-controlled URL/API data flowing directly into innerHTML.

This is a **learning rule**; syntax and coverage must be tested with the Semgrep version in use before putting it into a CI gate. Do not treat CWE or confidence metadata written by a rule author as automatic proof that a finding is exploitable.

### 3.2. CodeQL Rules

CodeQL can search for AST patterns, call relationships, or multi-function data flows, depending on the query/library and language. For a dataflow query, a finding typically highlights:

- **Source** (entry point): request data, URL, file, message, or untrusted input.
- **Propagation**: assignments, argument passing, function returns, property access.
- **Sink** (endpoint): where data is interpreted in a dangerous context.
- **Barrier/sanitizer**: a control that transforms or blocks data, if modeled by the query.

**A dataflow path is a static model**, not a record that the program actually executed along that exact path in production. Certain call paths, frameworks, or sanitizers may not be modeled by the engine, so contextual verification is required.

### 3.3. ZAP Rules

OWASP ZAP categorizes **alerts** generated by passive scan or active scan/other rules. Typically you need to inspect:

- **Alert name** and rule ID/reference.
- **Risk level** and **confidence** as assigned by ZAP.
- **Description, solution, reference, CWE/WASC** if present.
- **URL, method, parameter, attack/evidence** and the linked message/request/response.
- **Passive or active**; which request was actually sent.

Capabilities and fields may vary by ZAP/add-on version; read the **actual record** and rule description instead of assuming every alert contains the exact same field set.

## 4. Second Component: Location

**Location** answers “where did the tool see the signal?” but does not yet answer “where should the fix be made?” SAST and DAST represent locations differently:

| Type | Common Location | Limitations |
| --- | --- | --- |
| Semgrep | Repository path, line, column, and code snippet | Line numbers can shift after commits; a pattern does not explain the full flow |
| CodeQL | File/line of sink, source, and path steps if the query supports them | Not every query has a path; results depend on build/database and extractor |
| ZAP | Scheme, host, port, URL, method, parameter, HTTP message | Does not automatically know which source file or controller handles it |
| IaC/config scanner | Config file, key, or resource | Runtime config may be overridden by a gateway/override |

### 4.1. File and Line Must Be Tied to a Commit

~~~text
Repository : demo-frontend
Revision   : example-commit-sha
File       : src/components/banner.js
Line       : 18
Rule ID    : demo.javascript.html-parsing-sink
~~~

When code is edited, line 18 may shift to line 25. Triage records should store **commit SHA, path, function, code snippet, or fingerprint** for relocation. Never close a finding solely because “the reported line is no longer at the old position” without determining whether **the issue was fixed or merely moved**.

### 4.2. Source and Sink May Be in Different Files

~~~mermaid
flowchart LR
    S["src/router.js: read URL parameter"] --> H["src/utils/message.js: pass string"]
    H --> K["src/components/banner.js: innerHTML"]
    K --> U["Browser parses HTML"]
~~~

If CodeQL places the primary location at the **sink**, the fixer may need to modify a helper, interface, or API contract. If a rule only shows the source, you must trace the path to the sink. **The first displayed location** is not necessarily where every defense needs to be placed.

### 4.3. URL/Method/Parameter Is the Minimum Unit for DAST

~~~text
Environment : isolated-staging
URL         : https://staging-shop.example.test/account
Method      : GET
Parameter   : q (if the finding involves q)
Test role   : customer-test
Deployment  : example-deploy-sha
~~~

Two operations **GET /api/orders** and **POST /api/orders** may execute different code and controls. One URL can carry a JSON body, path params, query, cookies, and headers; if an alert says “parameter”, you must identify the **exact parameter location**. For GraphQL or batch APIs, one HTTP URL can contain multiple logical operations; also record **operationName, field, or action** if they determine the processing path.

### 4.4. The Defect Location May Belong to an Intermediate Layer

A missing header may come from Spring, nginx, an API gateway, or a CDN; an invalid response may come from a WAF, reverse proxy, or backend. Therefore, do not automatically assign a ticket to a controller file just because the URL contains that feature name. Identify the **layer that generates the data/condition** before fixing.

## 5. Third Component: Evidence

Evidence is the most important part when deciding whether a finding is a **true issue or a false alarm**. It answers: **“What did the tool actually observe, and how much does that prove?”**

| Evidence | Usually Provided By | What It Can Prove | What It Cannot Prove Alone |
| --- | --- | --- | --- |
| Code line matching pattern | Semgrep | The code structure satisfies the pattern | Whether the source is untrusted, whether the path is reachable, and impact |
| Source → sink path | CodeQL / taint SAST | Under the static model, a data path exists | That a real payload reaches the sink in the actual deployment |
| Value/config at location | SAST/config checks | A configuration or API worth reviewing exists | That final production configuration always matches the repository |
| HTTP response header | ZAP passive | Header/cookie observed by the proxy | That the vulnerability was exploited or carries equal risk for all clients |
| Request/response pair | ZAP active / API test | Behavior observed in a specific environment, time, and principal | That every role, endpoint, or environment behaves identically |
| Final DOM in browser | Browser tests | Whether data renders as HTML or text in that flow | That all inputs can execute or all paths were tested |
| Logs/audit and test database state | Integration tests, ops | A side effect or business condition occurred | Root cause by itself if tracing is missing |

### 5.1. SAST Evidence: Source, Propagation, Sink

Simple frontend example:

~~~javascript
function readNotice() {
  return new URLSearchParams(window.location.search).get("notice") || "";
}

function showNotice() {
  const notice = readNotice();
  const target = document.querySelector("#notice");

  // SINK: data from URL enters the HTML parser.
  target.innerHTML = notice;
}
~~~

When a rule flags innerHTML, the triager needs to trace backward:

1. **Source:** location.search is influenced by the URL opened by the user.
2. **Propagation:** readNotice → notice does not convert it to safe text.
3. **Sink:** target.innerHTML places the content into an HTML parsing context.
4. **Execution conditions:** is showNotice called on a route accessible to users?
5. **Existing controls:** is there a sanitizer, Trusted Types, or code blocking input before the sink?
6. **Impact:** does the application need to render plain text or rich HTML? Can the URL be shared with others?

**A reasonable fix if only displaying a notice:** use **target.textContent = notice**. There is no need to turn a URL parameter into HTML and write custom regex tag filters. Seeing a suspicious dataflow provides a strong basis for review, but severity assessment must examine rendering and actual execution paths.

### 5.2. DAST Evidence: Request and Response

Suppose ZAP observes a session cookie in a test environment:

~~~http
GET /account HTTP/1.1
Host: staging-shop.example.test
Cookie: session=REDACTED_TEST_COOKIE
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
Set-Cookie: session=REDACTED_TEST_COOKIE; Path=/; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

The evidence is **Set-Cookie without Secure** in the observed response. That may trigger an alert about cookie attributes, but you must verify:

- Is this cookie actually a **sensitive session cookie** or does it only hold non-secret state?
- Is the header reaching the final browser identical to what ZAP observed, or does a gateway/CDN modify it?
- Is the URL served over HTTPS, or is there another HTTP route in scope?
- Is the cookie re-issued on another response with a different policy?
- Are Secure and other attributes required by the system's security contract?

Do not write “session cookie theft occurred” solely from a **missing attribute**. Write “the session cookie was observed missing Secure on response X,” then describe the potential risk and remediation.

### 5.3. “Evidence” May Only Be a Marker String

For input testing, a scanner may send a harmless test string in the request and look for it again in the response:

~~~text
<em>qa-marker-001</em> & "quoted"
~~~

A response containing the marker does not by itself prove **XSS**. You need to know whether the marker landed in an escaped text node, an attribute value, a URL, JSON, or whether the HTML parser created an em element. **Evidence of reflection** and **evidence of execution capability** are two different levels.

### 5.4. Store Evidence Under the Minimum-Data Principle

- Keep **request ID, URL, method, response status, field names, code snippet**, and the test data needed to reproduce.
- **Redact Authorization, Cookie, API keys, tokens, passwords, and real personal content** before placing them into a ticket/CI artifact.
- For sensitive data, you can record **“field present: true”**, the field name, and an appropriate synthetic hash/ID instead of copying the value.
- Record **environment, revision, test account/role, and timestamp**.
- Restrict read permissions and report retention duration according to security policy.

Do not let the security ticketing workflow become a channel for **leaking credentials or user data**.

## 6. Fourth Component: Recommendation

The recommendation is the **remediation direction** suggested by the rule/tool or triager. It must answer “**which root cause to fix, where, and what test confirms it?**” rather than simply saying “validate input.”

### 6.1. From Generic Advice to Context-Appropriate Controls

| Finding | Overly Generic Advice | Actionable Recommendation |
| --- | --- | --- |
| URL data assigned to innerHTML | “Sanitize input” | If only text is needed, replace with textContent; test that marker creates no HTML node |
| API returns passwordHash | “Hide field in UI” | Server-side DTO allowlist; response schema and test forbidding the field for all roles |
| Regular user can invoke admin action | “Add login” | Enforce server-side permission check before side effects; test user denied / admin allowed |
| MongoDB filter accepts raw object from client | “Escape special characters” | Validate schema/types; build fixed filter server-side with tenant binding |
| Session cookie lacks Secure | “Update cookie security” | Identify cookie-issuing layer, add appropriate attributes, and verify end-to-end response |
| SQL query concatenated from input | “Filter keywords” | Use parameterized queries / prepared statements; test input cannot alter query structure |

**A tool's recommendation is a starting point, not a mechanical command.** It may be too generic, unaware of the framework, omit business constraints, or suggest a defense-in-depth measure instead of fixing the root cause.

### 6.2. What Makes a Recommendation Good Enough?

A good recommendation has five parts:

1. **Root cause:** untrusted data used as HTML source, missing permission check, entity serialization, etc.
2. **Location/layer to fix:** frontend component, controller/service, serializer, gateway, or infrastructure.
3. **Primary control:** safe sink, allowlist, parameterization, server-side authorization, cookie config, etc.
4. **Additional controls if needed:** CSP, monitoring, rate limiting, audit logging, or quotas.
5. **Acceptance criteria:** which tests must PASS, which behaviors must be blocked, and which evidence must be compared.

Example:

> **Root cause:** banner passes a query parameter value into innerHTML. **Fix:** switch to textContent because the business requirement only displays plain text. **Testing:** a URL containing an HTML marker must render literally without creating new DOM nodes; re-run SAST and browser tests on the fixed deployment.

### 6.3. Avoid “Fixing the Scanner” Instead of “Fixing the Vulnerability”

Actions that are insufficient to close a finding:

- Renaming variables/files so the rule no longer matches.
- Disabling the rule across the entire repository without analysis.
- Blocking only the scanner's specific test request while the feature still lacks authorization.
- Relying on CSP or WAF without fixing the flawed sink/authorization.
- Fixing only one URL when multiple routes share the same dangerous service.
- Marking status “accepted” without an approver, conditions, and a review expiration date.

A suppression/exception can be valid when a finding is verified as not applicable or the risk is formally accepted. It requires **evidence, an owner, and a narrow scope**, and must not just be a way to make the pipeline green.

## 7. Example of Reading a Semgrep Finding

Suppose a scan on a test commit reports:

~~~text
Tool           : Semgrep
Rule ID        : demo.javascript.html-parsing-sink
Rule severity  : WARNING
File           : src/components/banner.js
Start          : line 9, column 3
Message        : String assigned to an HTML parsing sink
Code           : target.innerHTML = notice;
Repository     : demo-frontend
Revision       : example-commit-sha
Status         : Needs verification
~~~

### Four-Part Analysis

| Part | Value in Example | Needs Further Reading |
| --- | --- | --- |
| **Rule** | demo.javascript.html-parsing-sink | Pattern only or taint? What is the exact match condition? |
| **Location** | banner.js:9 | Which function calls it? Is the file included in the deployed build? |
| **Evidence** | target.innerHTML = notice | Where does notice come from? Are there controls before the sink? |
| **Recommendation** | Use textContent if displaying text | Does the feature require rich HTML? Which tests are needed? |

The triager should not write “Confirmed XSS” if they only know the single innerHTML assignment line. If the source is an uncontrolled URL and the execution path is reachable, the finding is much stronger. Explicitly separate **observed** from **unverified**.

### Semgrep Output Data

Depending on format and version, Semgrep results may include fields such as **check_id**, **path**, **start/end**, **extra.message**, **extra.severity**, **extra.metadata**, or fix content if provided by the rule. These are common names, not a fixed contract across every version/output. When normalizing, extract values from the **actual result file** and record the rule/config revision.

## 8. Example of Reading a CodeQL Finding

Suppose CodeQL reports a data path from a URL to a DOM HTML parsing sink:

~~~text
Tool       : CodeQL
Query ID   : example/js/client-input-to-html
Source     : src/router.js:14       location.search
Step       : src/utils/notice.js:7  readNotice()
Sink       : src/components/banner.js:9   target.innerHTML
Severity   : query-specific level
Revision   : example-commit-sha
Status     : Needs verification
~~~

The ID and locations here are **illustrative data**, not an official CodeQL query ID. Read the finding in order:

1. **Rule/query:** what kind of data flow is the query intended to detect? Does it model sanitizers or frameworks?
2. **Source:** can the URL be controlled by an untrusted party?
3. **Propagation:** were any transformations or checks omitted along the path?
4. **Sink:** does innerHTML actually create HTML; is the DOM protected by Trusted Types/an appropriate sanitizer?
5. **Runtime:** which page executes the code; which user/role can access it; is it the same deployment?
6. **Fix:** fix at the sink, at the API boundary, or both to prevent recurrence?

### Path Visualization Is Not a Runtime Trace

A CodeQL path can show a **possible data flow under the static analysis model**. It does not prove a request ran in production, nor does it guarantee every call target, dynamic dispatch, or framework variant was modeled. Combine code review and runtime testing when assessing severity.

## 9. Example of Reading an OWASP ZAP Alert

An illustrative alert:

~~~text
Tool          : OWASP ZAP
Alert         : Session Cookie Without Secure Flag (illustrative name)
Risk          : Medium (tool-assigned, example)
Confidence    : Medium (tool-assigned, example)
URL           : https://staging-shop.example.test/account
Method        : GET
Parameter     : session cookie
Evidence      : Set-Cookie: session=REDACTED; Path=/; HttpOnly; SameSite=Lax
Environment   : isolated-staging
Revision      : example-deploy-sha
Status        : Needs verification
~~~

### Four-Part Analysis

- **Rule:** checks attributes on issued cookies. Check whether the rule applies to all cookies or only session cookies.
- **Location:** response on GET /account in staging; do not assume this URL is where the cookie is created in code.
- **Evidence:** Set-Cookie header missing Secure at the observed proxy layer.
- **Recommendation:** identify the cookie-issuing layer, set the Secure attribute for sensitive cookies over HTTPS, and re-verify at the final client.

### When ZAP Has “Attack” or “Evidence” Fields

- **Attack** may only show the test value sent by an active rule; **it does not by itself prove successful exploitation**.
- **Evidence** may be a detected response excerpt or comparison data; read the full HTTP message and context.
- **Risk/confidence** assigned by the rule can help prioritize triage, but do not replace environment and impact verification.
- **Method/URL/parameter** are observed locations; for gateway-level issues, the root cause may lie outside the application repository.

Do not re-run active scans against environments outside authorized testing scope. For write/delete endpoints, use synthetic data, request rate limits, and clear stop conditions.

## 10. SARIF: Structured Representation of Findings

**SARIF (Static Analysis Results Interchange Format)** is a static analysis result interchange format commonly used in code scanning platforms. It supports representing the tool, rule, message, location, level, and where appropriate can include **code flows**. Some tools can export SARIF alongside their native JSON/HTML formats.

Abbreviated example for a SAST finding:

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleSAST",
          "rules": [
            {
              "id": "demo.javascript.html-parsing-sink",
              "shortDescription": { "text": "HTML parsing sink needs review" }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "demo.javascript.html-parsing-sink",
          "level": "warning",
          "message": {
            "text": "Review potentially untrusted string used in innerHTML"
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": { "uri": "src/components/banner.js" },
                "region": { "startLine": 9, "startColumn": 3 }
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

This is a **minimal example** for learning field reading, not output generated directly by Semgrep/CodeQL:

| SARIF Field | Meaning |
| --- | --- |
| version | Format version, here 2.1.0 |
| runs[].tool.driver | Tool and rule definitions |
| runs[].results[] | List of results from the analysis run |
| ruleId | Rule referenced by the result |
| level | Result level per the SARIF standard, not a triaged risk score |
| message.text | Descriptive message |
| locations[].physicalLocation | Referenced file and code region |

SARIF may also contain **codeFlows, relatedLocations, partialFingerprints, properties**, though **not every result includes them**. If codeFlows is absent, do not draw your own source→sink path and present it as engine data. When ingesting SARIF into a finding management system, preserve the link to **tool version, commit, and run metadata** from the pipeline.

## 11. Normalizing Reports Across Multiple Tools

In a DevSecOps pipeline, Semgrep, CodeQL, and ZAP may report the same root cause under different names or severity levels. To aggregate them, maintain a dedicated **normalized finding model**; do not force every tool into a single generic label and discard original evidence.

### 11.1. Sample Normalized Record

~~~yaml
finding:
  id: "internal-demo-001"
  source_tool: "Semgrep"
  source_rule_id: "demo.javascript.html-parsing-sink"
  source_run: "ci-run-example"
  repository: "demo-frontend"
  revision: "example-commit-sha"
  environment: "isolated-staging"

  category:
    title: "Client input reaches HTML parsing sink"
    cwe: ["CWE-79"]
    tool_severity: "WARNING"
    tool_confidence: "MEDIUM"

  location:
    file: "src/components/banner.js"
    line: 9
    function: "showNotice"
    observed_url: "/notices?notice=qa-marker-001"

  evidence:
    source: "location.search"
    sink: "target.innerHTML"
    code_trace_reviewed: true
    runtime_reproduced: false
    sanitized_reference: "evidence://internal-demo-001"

  triage:
    verdict: "needs-information"
    actual_risk: "not-yet-assessed"
    owner: "frontend-team"
    next_action: "Confirm runtime flow and replace HTML sink if only text"

  remediation:
    recommendation: "Use textContent for a plain-text notice"
    regression_test: "DOM contains text, not a parsed element"
    retest_status: "pending"
~~~

This is an **illustrative internal governance schema**, not a file natively understood by Semgrep, CodeQL, or ZAP. In practice, fields such as runtime_reproduced and actual_risk are only updated when evidence exists; an alert appearing from SAST **does not mean DAST has run**.

### 11.2. Do Not Erase Provenance When Normalizing

Store simultaneously:

- **Raw tool result** (with sensitive data redacted) for verification.
- **Normalized fields** for filtering, grouping, ticketing, and metrics.
- **Link to commit/build/scan run**, role, policy, and timestamp.
- **Triage history**, because rules or severities may change.

A normalized record containing only “CWE-79 / High / file:9” is usually **insufficient** to reproduce or evaluate. Do not drop requests/responses, path traces, and confidence explanations just to make a dashboard look cleaner.

## 12. When Are Two Findings Duplicates?

**Duplicate** is not determined solely by sharing the same CWE or the same URL. Two tools may both report CWE-79 yet point to **two different source–sink paths**; those require two fixes. Conversely, one root cause in a shared helper can generate alerts across multiple callers.

### Practical Deduplication Rules

| Case | Possibly Same Root Cause? | Must Verify |
| --- | --- | --- |
| Semgrep and CodeQL both report the same innerHTML in banner.js | Possibly | Same sink, source, call flow, and commit? |
| ZAP reports XSS on two URLs sharing the same component | Possibly | Do they share the same rendering logic and single fix? |
| Two CWE-79 findings in two different components | Not necessarily | Do they share the same flawed helper/sanitizer or are they independent? |
| Cookie missing Secure across multiple endpoints | Possibly | Same cookie and issuing layer? |
| One GET finding and one POST finding on the same route | Not necessarily | Same operation logic / validation path? |
| DAST reports sensitive attribute and SAST reports entity serialization | Possibly | Does the response field come from the exact serializer flagged? |

Tool-generated **fingerprints** are useful for tracking, but can change when code moves or rules update. Store matching logic based on root cause, environment, feature, and evidence as well.

### Do Not Lose Traceability of Merged Findings

The parent ticket should link to all original rules, scan runs, and locations. When fixing a shared helper, you must **retest all affected endpoints**, not just the endpoint used to demonstrate the initial defect.

## 13. Step-by-Step Triage Workflow

~~~mermaid
flowchart TD
    A["Receive finding and preserve provenance"] --> B["Check scope, commit/deploy, tool/rule version"]
    B --> C["Read rule and primary location"]
    C --> D["Inspect evidence, source/sink, or HTTP message"]
    D --> E{"Enough evidence to conclude?"}
    E -->|No| N["Needs information: gather test/trace/owner"]
    E -->|Yes| F{"Real condition violating policy?"}
    F -->|No| FP["False positive / Not applicable with rationale"]
    F -->|Yes| G["True positive: determine impact and root cause"]
    G --> H["Prioritize, assign owner, remediation plan"]
    H --> I["Fix + unit/integration/DAST retest"]
    I --> J{"Acceptance criteria met?"}
    J -->|No| H
    J -->|Yes| K["Resolved/Verified with evidence"]
~~~

### Step 1 — Confirm Scan Context

Read **repo, commit, branch, deployment, role, target, and rule version** first. If CodeQL scanned commit A while ZAP tested deployment B, do not assume both results belong to the same version. If ZAP failed to log in and only hit the login page, business-logic scanning may **not have executed at all**.

### Step 2 — Understand Rule Conditions

Determine whether it is a pattern, taint flow, passive observation, or active probe. A pattern rule may need more verification than a runtime finding with concrete response data, yet there is **no absolute hierarchy**: evidence strength depends on what condition was proven.

### Step 3 — Trace the Exact Location

For SAST: open the file/line at the exact revision, inspect callers, input validation, and output encoding/authorization. For DAST: inspect method, URL, parameter, role, request/response, and intermediate layers.

### Step 4 — Compare Against Policy and Data

A 200 response containing an email may be expected on /api/me but wrong on a public profile. An admin operation returning 403 may have been blocked due to missing CSRF rather than testing authorization. **A business contract and intentional test data are required.**

### Step 5 — Verify Safely

Prefer:

- Code review at source/sink.
- Side-effect-free unit tests.
- Integration tests with fixtures and test roles.
- DAST on **authorized staging**, only with safe endpoints and payloads, rate limits, and request budgets.
- Observing logs/test DB and post-operation state when the finding involves permissions or mutations.

**Do not replay dangerous requests against production just to “be sure”.** If safe reproduction is not possible, record **needs information**, assumptions, and an appropriate verification plan.

### Step 6 — Classify and Assess Risk

| Verdict | Working Definition | Action |
| --- | --- | --- |
| **True positive** | Security condition violates policy with adequate evidence | Fix, prioritize, retest |
| **False positive** | Rule/tool fired, but the dangerous condition does not exist in the verified context | Document rationale, improve rule/test if needed |
| **Needs information** | Insufficient data to confirm or refute | Actively gather missing evidence |
| **Not applicable** | Finding does not apply to the approved scope/execution path | Document scope and rationale |
| **Duplicate** | Same root cause as an existing finding | Link and preserve separate evidence |
| **Risk accepted** | Condition is real, but risk is formally accepted with an expiration | Owner, approval, compensating controls, and review date |

**“Low priority” is not “false positive”.** Low risk can still be a true positive; a scanner alert labeled High without sufficient evidence may also remain in needs information.

### Step 7 — Verify the Fix

A finding should only be marked **resolved/verified** when there is evidence that the **root cause has been addressed in the appropriate fix**. A rule disappearing from a dashboard can happen because the file was excluded from scanning, the rule was disabled, or source maps changed—not necessarily because the code is safe.

## 14. Turning a Finding into an Actionable Ticket

A good ticket must be **specific**, not a raw copy-paste of an alert handed to a developer to investigate from scratch.

### Suggested Ticket Template

~~~text
Title          : Potential DOM XSS in notice banner
Category       : CWE-79 (needs verification)
Source         : Semgrep; supporting CodeQL path if available
Rule / version : demo.javascript.html-parsing-sink / reviewed rule revision
Repo / commit  : demo-frontend / example-commit-sha
Location       : src/components/banner.js:9, showNotice()
Runtime scope  : staging /notices, customer-test; confirmation pending

Observed       : location.search flows toward target.innerHTML
Evidence       : sanitized code snippet and static dataflow path
Not established: No runtime exploit demonstrated
Expected       : Notice is rendered as plain text
Impact         : Browser may interpret untrusted markup if path executes

Root cause     : Plain-text notice is assigned to HTML parsing sink
Recommendation : Use textContent; avoid string-to-HTML conversion
Owner          : frontend-team
Priority       : Awaiting triage of reachability and exposure
Regression     : DOM test confirms marker remains text
Retest         : SAST + browser test on fixed commit
Verdict        : Needs information
~~~

### Fields That Should Not Be Left Blank

| Item | Why It Is Needed |
| --- | --- |
| Exact rule/tool/version | Enables reproduction and accuracy evaluation |
| File/line or URL/method | Lets the fixer locate the exact target |
| Redacted original evidence | Avoids guessing the cause from a severity label |
| Expected vs observed | States the condition considered a violation |
| Reachability / unverified parts | Prevents labeling as exploitable without sufficient proof |
| Owner and next action | Ensures someone is accountable for the finding |
| Acceptance criteria | Verifies whether the fix actually resolves the root cause |

Do not attach **real cookies/tokens or customer data** to tickets. If the security team needs to inspect sensitive evidence, use an access-controlled repository with retention and redaction policies.

## 15. How Do SAST and DAST Relate Within a Finding?

A finding can start from SAST and be verified with DAST, or vice versa.

| Direction | Example | Benefit | Limitation to Record |
| --- | --- | --- | --- |
| **SAST → DAST** | CodeQL finds URL input to innerHTML → browser test | Confirms behavior on deployed build | Cannot see pages lacking proper auth/crawl |
| **DAST → SAST** | ZAP finds cookie missing Secure → review Spring/gateway | Identifies the responsible config layer | Header may come from CDN/gateway outside code |
| **SAST + contract test** | Semgrep sees res.json(entity) → test response fields | Enforces allowed returned data | Requires data classification and fixtures |
| **DAST + authorization test** | API returns cross-tenant data → review service/repository | Proves authorization impact with test data | Only safe to test on synthetic data with permission |

**Do not conclude that two tools agreeing automatically means an issue is exploitable.** The same root cause may be seen at two layers, yet each piece of evidence still requires checks for quality, timing, and scope.

### One Finding Should Not Have Two Unexplained Contradictory Verdicts

For example, SAST matches on commit A while DAST sees no bug on staging B. Possible explanations:

- Build B already fixed it, but the SAST report has not been updated.
- DAST did not reach the handler path or did not log in with the right role.
- The SAST rule matched safe data.
- CSP/gateway configuration alters runtime behavior.
- A feature is gated behind a feature flag.

The right conclusion is to **document the cause of the discrepancy and check against the same revision**, not to “average” severities or delete one alert.

## 16. Evidence-Based Regression Testing

A reliable way to ensure a durable fix is to turn the **finding condition** into an automated test.

### 16.1. DOM Text Test

~~~javascript
function renderNotice(target, value) {
  target.textContent = value;
}

test("notice content stays text, not HTML", () => {
  const target = document.createElement("div");
  const marker = "<em>qa-marker-001</em>";

  renderNotice(target, marker);

  expect(target.textContent).toBe(marker);
  expect(target.querySelector("em")).toBeNull();
});
~~~

The test demonstrates the **expected behavior**: an HTML-looking marker remains plain text. No executable payload is needed to verify this DOM XSS rule.

### 16.2. API Response Field Test

~~~javascript
test("public profile never exposes internal fields", async () => {
  const response = await request(app)
    .get("/api/users/user-test-101/public")
    .expect(200);

  expect(Object.keys(response.body).sort()).toEqual([
    "avatarUrl",
    "displayName",
    "id"
  ]);
  expect(response.body).not.toHaveProperty("passwordHash");
  expect(response.body).not.toHaveProperty("internalNotes");
});
~~~

The test must use the project's test app/fixtures and an explicit response contract. If optional fields or API versions change, use an intentional schema/allowlist instead of loosening all properties by default.

### 16.3. Authorization Test: Check Side Effects Too

~~~text
Given : user-test lacks report:generate
When  : sending POST /api/admin/reports/jobs on sandbox fixture
Then  : denied per policy and NO job is created

Given : admin-test has report:generate
When  : sending the same valid sandbox request
Then  : allowed and creates only the approved fixture job
~~~

**HTTP 403 is not enough** if the job or permission change already occurred before the error was returned. Tests must verify side effects against the queue/database/audit log in the test environment.

### 16.4. Retests Must Match the Exact Version

Record:

- **Finding ID/rule ID** and original location.
- **Fix commit**, deployment revision, and test environment.
- Which test previously FAILED and now PASSES.
- Whether SAST/DAST ran all required rules/roles/URLs.
- Whether **scan incomplete**, tool timeout, or lost credentials occurred.

Do not close a finding simply because a run reported “0 alerts” when the scanner could not reach the target part of the application.

## 17. CI/CD: Reports Must Show Both Results and Coverage

~~~mermaid
flowchart LR
    C["Commit / pull request"] --> S["Semgrep + CodeQL"]
    S --> B["Build and unit/integration tests"]
    B --> D["Deploy staging"]
    D --> Z["Authorized ZAP / API tests"]
    Z --> N["Normalize finding + evidence + coverage"]
    N --> T["Triage: verdict, actual severity, owner"]
    T --> G{"Release policy"}
    G -->|Must fix| F["Fix + regression tests + retest"]
    F --> C
    G -->|Criteria met| R["Archive report and cleanup"]
~~~

### Status Categories to Distinguish

| Status | Meaning | Pipeline Action |
| --- | --- | --- |
| **Completed, no findings** | No findings within the executed scope/rules | Record coverage; do not certify the entire system |
| **Completed, with findings** | Alerts require triage | Create tickets; apply policy based on verification level |
| **Verified security issue** | Confirmed security policy violation | Block or prioritize per release rules |
| **Incomplete auth/coverage** | Failed to scan required roles/routes/flows | Fix configuration and re-run |
| **Tool/environment failure** | Runner, rule config, network, or staging failure | Never turn a tool error into PASS |
| **Stopped for safety** | Exceeded scope, caused side effects, or excessive load | Stop, notify owner, do not blindly auto-retry |
| **Risk accepted with expiry** | Verified risk accepted conditionally | Track owner, review deadline, and compensating controls |

### How Should Gates Be Applied?

One practical approach:

1. On PRs, run Semgrep/CodeQL with **calibrated rules**, combined with unit tests.
2. After staging deployment, verify health/auth and run ZAP within authorized scope.
3. Compare new findings against baseline, fingerprints, and triage history.
4. Block based on **priority policy, certainty level, and vulnerability class**; do not block by default on every WARNING.
5. Classify tool failures and incomplete coverage separately to avoid reporting “clean” when a job did not run.
6. Allow exceptions with an owner, rationale, scope, and expiration date.
7. Track **mean time to triage**, **mean time to remediate**, **false-positive rate**, and **coverage** with clearly defined denominators.

**Important distinction:** a drop in finding count may result from a real fix, a disabled rule, excluded files, or an unreachable API. Compare **coverage and configuration** before using trend charts as a KPI.

## 18. Finding Reading Exercise: Three Findings from One Check

Suppose the demo-shop application on staging produces these results:

~~~text
F-01 — Semgrep
Rule      : demo.javascript.html-parsing-sink
Location  : src/ui/banner.js:18
Evidence  : banner.innerHTML = notice
Context   : notice comes from an unreviewed helper
Severity  : WARNING

F-02 — CodeQL
Query     : example/js/client-input-to-html
Location  : source src/router.js:8 -> sink src/ui/banner.js:18
Evidence  : static data flow from location.search to innerHTML
Severity  : query-defined level

F-03 — ZAP
Rule      : Cookie without Secure attribute (illustrative)
Location  : GET https://staging-shop.example.test/account
Evidence  : Set-Cookie: session=REDACTED; Path=/; HttpOnly
Risk      : Medium (tool-assigned, illustrative)
~~~

### Questions

1. Are F-01 and F-02 definitely **two separate vulnerabilities**?
2. Has F-02 proven that the browser executes unintended code?
3. Should F-03 be fixed inside banner.js?
4. If F-03 only appears on staging, can it immediately be closed as “false positive”?
5. What additional information do you need before deciding priority?
6. If after fixing F-01 Semgrep stops alerting, yet the browser still uses innerHTML in another helper, can it be closed?

### Reference Answers

**1.** Not necessarily. Both findings share the same **sink** and may share the same root cause. Check source, caller, commit, path, and evidence. If they share the same cause, merge the ticket while keeping both reporting sources.

**2.** Not yet. CodeQL presents a dataflow path under its static model. You must check execution reachability, DOM context, sanitizers, and safe testing on staging.

**3.** No. F-03 belongs to a **response cookie**; find where the cookie is issued in the application, middleware, or gateway. The URL location alone does not identify the exact file to modify.

**4.** Not automatically. Verify the cookie/serving path, configuration differences across environments, and policy. If only staging is misconfigured, the finding may still be real **in staging** while impact and remediation decisions differ.

**5.** Deployment/commit, rule/tool version, source–sink or HTTP message, account/role, reachability, affected data type, existing security configuration, and test coverage.

**6.** No. Test post-fix behavior and audit other callers/sinks for the same root cause. An alert disappearing from one rule does not prove the entire data path is safe.

### Extended Exercise: Write a Ticket

Choose F-02 and document **rule, location, evidence, unverified aspects, recommendation, and regression test** following the template in Section 14. Avoid claiming “confirmed XSS” without runtime proof; describe **potential DOM XSS** and concrete verification steps.

## 19. Common Mistakes When Reading Reports

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Treating high severity as a proven vulnerability | Wrong prioritization, false positives | Inspect rule, evidence, environment, and impact |
| Reading only the title, skipping rule ID | Missing conditions or version context | Inspect rule logic and metadata |
| Looking only at file/line | Missing source/sink and callers | Trace data/call context |
| Treating a CodeQL path as a runtime trace | Overstating exploitability | Verify against the exact deployed build |
| Treating ZAP HTTP 200 as exploit success | Confusing HTTP status with security behavior | Inspect body/DOM/side effects and contract |
| Treating HTTP 403 as safe authorization | May be blocked by CSRF or still cause side effects | Check principal, logs, and data |
| Treating marker reflection as XSS | False positives | Check context and DOM |
| Treating missing cookie flag as session theft | Exaggerated impact | Verify cookie, TLS path, and actual risk |
| Copying raw tokens/PII into tickets | Causes a new leak | Redact and keep minimal evidence |
| Fixing literally from generic recommendations | Fails to address root cause | Propose context-appropriate controls and tests |
| Merging all findings with the same CWE | Loses independent bugs | Group by shared source/sink/root cause |
| Disabling rules to turn the dashboard green | Misses real vulnerabilities | Triage properly, narrow suppression with rationale |
| Closing when code lines shift | Finding still exists elsewhere | Track commit/fingerprint and retest |
| Re-running DAST out of scope to prove it | Causes unauthorized impact | Staging/fixtures, clear scope and request budget |
| Reporting “0 findings” when scanner failed login | False negatives due to missing coverage | Report incomplete auth and re-run properly |

## 20. Finding Verification Checklist Before Handoff

**1. Rule**

- [ ] Recorded exact tool, version, scan run, rule ID, and description.
- [ ] Identified whether the rule is pattern, dataflow, passive, or active scan.
- [ ] Separated tool severity/confidence from triaged risk.
- [ ] Recorded CWE/OWASP only when backed by the appropriate weakness class.

**2. Location**

- [ ] Includes repository/commit/file/line/function or URL/method/parameter.
- [ ] Verified exact build/deploy, role, and environment.
- [ ] Determined whether the scanner-highlighted location is the root cause.
- [ ] Checked other callers/endpoints sharing the related logic.

**3. Evidence**

- [ ] Includes code snippet, source–sink path, or corresponding HTTP request/response.
- [ ] Separated observed facts from assumptions.
- [ ] Reviewed input validation, sanitization, authorization, and intermediate layers.
- [ ] For write/authorization actions, verified side effects on test data.
- [ ] Stripped cookies, tokens, API keys, and sensitive data from artifacts.

**4. Recommendation and Remediation**

- [ ] Recommendation fixes the root cause rather than merely suppressing the warning.
- [ ] Assigned owner, priority, deadline, and policy-compliant exception handling.
- [ ] Includes appropriate unit/integration/DAST regression tests.
- [ ] Retested on the fixed commit/deployment; did not rely solely on the alert disappearing.
- [ ] Concluded true positive, false positive, duplicate, needs information, or accepted risk with rationale.

**5. CI/CD and Reporting**

- [ ] Includes coverage data: scanned files/languages, endpoints/roles/operations, and rules executed.
- [ ] Tool failures, incomplete auth/coverage, and safety stops are never treated as PASS.
- [ ] Evidence is linked to the rule/scan run without exposing secrets.
- [ ] Duplicate findings are linked without losing original provenance.
- [ ] Tracks triage quality metrics, remediation times, and retest outcomes.

## Key Takeaways

A useful security finding must answer four questions completely: **which rule detected it**, **at what location**, **what concrete evidence supports it**, and **what recommendation addresses the root cause**. In **SAST**, location is typically a file/line along with a pattern or source–sink path; in **DAST**, it is a URL/method, request/response, and runtime behavior. **Tool severity and confidence do not replace real-world risk assessment.** Triage with evidence, separate observed facts from unverified claims, store secret-redacted evidence, and turn recommendations into regression tests. When combining Semgrep, CodeQL, and ZAP in CI/CD, **coverage, scan status, and evidence quality** matter just as much as alert counts.
