# Verifying Whether a Data Source Is Truly User-Controlled

## Learning Objectives

After this lesson, you can:

- Distinguish **data sources**, **sensitive sinks**, data propagation paths, and **trust boundaries** when reading a SAST alert.
- Provide a well-founded answer to: **who can alter this value, in what way, and under what privilege conditions?**
- Verify direct sources via HTTP and indirect sources via databases, queues, files, and other services; identify values actually controlled by the server.
- Cross-check Semgrep/CodeQL findings with source code and authorized test behavior using OWASP ZAP; classify false positives with evidence.
- Document verification records, explicitly note unverified assumptions, and integrate this activity into CI/CD.

## 1. Why Verify Data Sources?

In the **DEVSECOPS_SAST_DAST** module, SAST (Static Application Security Testing) helps detect places where untrusted data can enter dangerous operations. Semgrep can match syntactic patterns or perform taint analysis; CodeQL can query data flow and code relationships according to supported models. DAST (Dynamic Application Security Testing), such as OWASP ZAP, observes the running application over HTTP(S).

The message **“User-controlled input reaches a sensitive operation”** typically contains two assumptions: a user has the ability to choose the value, and that value propagates to a sensitive operation. If the source assumption is wrong, the finding may not be the described attack path. Conversely, when user-provided data is stored in a database and used later, tools might miss the untrusted source.

Consider two Java examples:

~~~java
String fixedSql = "SELECT id FROM products WHERE active = true";
jdbcTemplate.queryForList(fixedSql);

String tag = request.getParameter("tag");
jdbcTemplate.queryForList(
    "SELECT id FROM products WHERE tag = '" + tag + "'");
~~~

Both call the same database API, but the second line concatenates a request value into the SQL structure. That is a **signal requiring SQL injection verification**, not enough to conclude the final impact without checking execution flow, other protective layers, and database privileges. The first line is a constant in the illustrative snippet and does not share the same input source.

**Principle:** User controllability of data is a property of **the path and actor**, not an inherent property of a variable name. A variable named trusted, config, safeValue, or validated can still hold client-chosen data. Conversely, a call to Files.readString or JdbcTemplate.queryForList does not by itself prove user input is present.

### 1.1. “User-Controlled” Has Multiple Levels

| Actor | Controllable Example | Condition to Verify |
|---|---|---|
| Unauthenticated guest | Query string on a public route | Does the endpoint actually accept the request? |
| Authenticated user | Uploaded filename, JSON field, document ID | Does the backend restrict the choice or only the UI? |
| User of another tenant | Profile data stored in DB | Can the value be used in another tenant's processing flow? |
| External service/partner | Webhook, HTTP response, message | Who controls the payload, and how are signatures and permissions checked? |
| Admin/staff | Configuration forms and imported data | Which accounts have edit rights, and is there separation of duties? |
| Deployment system | Constants, pipeline-managed configs | Is there an API or DB allowing runtime user overrides? |

**User-controlled** does not mean anyone can change any value. A field may only be editable after login or when belonging to a specific tenant. The assessment must state precisely **the capability required to alter the data**, avoiding lumping every case together as an “unauthenticated attacker.”

## 2. Locating Source, Propagation, Guard, and Sink

| Component | Key Question | Example |
|---|---|---|
| **Source** | Who creates or writes this data? | @RequestParam, file upload, a DB column updated by users |
| **Propagation** | Where does the value go and is it modified? | DTO, mapper, service, string concatenation, database write-then-read |
| **Guard** | What is checked, when, and for which sink? | Allowlist, query parameter binding, canonical path, tenant authorization |
| **Sink** | In what sensitive operation is the value used? | SQL query text, shell command, file open, outbound URL, HTML |

~~~mermaid
flowchart LR
    U[Client or less-trusted system] --> I[HTTP / message / file]
    I --> S[Source]
    S --> P[Data propagation across layers]
    P --> G{Checks and transformations}
    G --> K[Sink]
    K --> O[Actual behavior]
~~~

Not every propagation path shown by a tool exists at runtime. A tool may lack a framework model, miss branches, overlook a check at the gateway, or conversely miss propagation through a cache or database. Verification must record the **confidence level of each edge**.

## 3. Direct Client Sources in Java/Spring

### 3.1. Common Categories

| Source | Spring/Java Example | Client Modifiability | Limitation to Remember |
|---|---|---|---|
| Query parameter | @RequestParam String sort | Client chooses value or omits parameter | A default value does not make client-sent values trustworthy |
| Path variable | @PathVariable Long documentId | Client chooses ID in the URL | Long type constrains syntax, does not check ownership |
| JSON body | @RequestBody SearchRequest payload | Client decides submitted fields | @Valid checks declared constraints, does not replace authorization |
| Form parameter | HttpServletRequest.getParameter | Client chooses form data | Hidden/readonly UI inputs are not backend controls |
| Custom header | request.getHeader("X-Report-Path") | Client can usually set it directly | A name like X-Internal does not prove a gateway issued the header |
| Cookie | request.getCookies() | Client can alter/send cookie values | Trust session data only after server-side verification |
| Upload | MultipartFile.getOriginalFilename | Client controls filename and file content | Do not concatenate the original filename directly into storage paths |
| Host/proxy headers | Host, Forwarded, X-Forwarded-Host | Can be spoofed by the client | Check trust boundary and how proxies overwrite/strip headers |

**Do not trust frontend restrictions.** A dropdown allowing only sort=recent or sort=amount does not stop a user from sending a direct HTTP request with another sort value. Constraint checks must live on the backend or a trusted component that genuinely blocks all alternate access paths.

### 3.2. Do Data Types and Validation Eliminate Controllability?

~~~java
@GetMapping("/api/reports/{id}")
public Report getReport(@PathVariable long id) {
    return reportService.findById(id);
}

@GetMapping("/api/items")
public List<Item> listItems(
        @RequestParam(defaultValue = "recent") String sort) {
    return itemService.sortBy(sort);
}
~~~

In the first method, the client can pick the **numeric value** id. Without per-record authorization checks, the risk can be BOLA/IDOR; id being a long does not prove ownership. In the second method, defaultValue is used when the parameter is missing (or per binding rules for empty values); when the client sends a value, sort is still chosen by them.

Checks like isBlank, @Size, regex, enum conversion, UUID parsing, or stripping special characters can **narrow the set of valid values**. However, that differs from claiming “the data is no longer user-controlled.” Safety depends on the **sink**: a filename regex does not replace filesystem checks; HTML escaping does not protect SQL; parsing numbers does not replace authorization checks.

## 4. Indirect Sources: Databases, Queues, Files, APIs, and Configuration

### 4.1. Data Read by the Server from a Database Can Still Originate from Users

~~~java
// In the upload flow:
record.setDisplayName(file.getOriginalFilename());
documentRepository.save(record);

// In an export task running later:
String displayName = documentRepository.findById(recordId)
        .orElseThrow().getDisplayName();
Path output = exportRoot.resolve(displayName);
Files.writeString(output, reportData);
~~~

On the file-write line, data is read from the **database**, yet the name was originally provided by the client. This is an **indirect/second-order input source**: untrusted data is stored for use at another time. A tool analyzing only paths inside the worker might not link back to the upload request.

To verify:

1. Find all paths that **write to displayName**, not just read paths.
2. Identify who is permitted to call each write path: user, admin, import job, or another service.
3. Check how the value is transformed during writing and reading.
4. Look for other producers, e.g., CSV, webhooks, migrations, admin configurations.
5. Verify whether someone able to alter the data can trigger or influence the file export task.

Do not conclude **“DB = trusted”** or **“all DB data is tainted.”** You must inspect the specific column, write sources, authorization conditions, and storage mechanism.

### 4.2. Internal Messages Do Not Automatically Prove a Trusted Source

~~~text
User sends POST /api/import
   -> JSON data { filename: ... }
   -> producer creates message
   -> internal queue
   -> worker receives filename
   -> Files.readString(root.resolve(filename))
~~~

The queue may be managed internally, yet the payload can carry user data forwarded by the producer. **The identity of the sending service** and **per-field control** are two separate issues. You must trace the producer path, message contract, signature/auth checks, and transformations before the worker uses the value.

Conversely, a storageKey field might be a UUID generated by a trusted service, not selectable by the client. That reduces traversal possibilities via that field, though authorization and file access permissions still require checking.

### 4.3. Constants and Deployment Configuration

~~~java
String reportName = "daily-summary.csv";
Path reportRoot = Path.of(System.getenv("REPORT_STORAGE_ROOT"));
Path output = reportRoot.resolve(reportName);
~~~

Assuming **REPORT_STORAGE_ROOT is managed solely by a trusted deployment process** with no API for clients to change it, reportName is a constant; reportRoot also does not originate from routine HTTP requests. A “user-controlled path” finding here might not satisfy the source condition.

Nevertheless, verify who can alter environment variables, whether per-tenant settings or admin APIs override them, and whether the system reloads config from the DB at runtime. “Config” is **where a value is held**, not proof of a trust boundary.

### 4.4. External APIs and File Imports

A response from a partner API may be signed and sender-authenticated, yet the partner might still include data entered by their own customers. A CSV file imported by staff might contain data aggregated from customers. Trustworthiness must be evaluated based on **the actor able to create the ultimate content**, not merely the transporter or import tool.

## 5. Authentication Differs from Data Control

### 5.1. Authenticated Users Still Control Input

Authentication answers **who is calling**; authorization answers **what actions they are allowed to perform on which resources**; validation answers **whether the value meets input criteria**; user controllability answers **which values they can select**.

For example:

~~~java
String verifiedSubject = authentication.getName();
String requestedOwner = request.getParameter("owner");
~~~

When Spring Security is properly configured, verifiedSubject is the identity verified via the security context. requestedOwner remains client-sent data, even when the user is logged in. Do not allow requestedOwner to determine record access without verifying identity and permissions.

### 5.2. Signed JWTs Do Not Make Every Claim Safe Data

A JWT with verified signature, issuer, audience, expiration, and token issuance policy ensures the integrity of claims **after the token was issued**. However, there are system-generated claims (user ID) and claims users can influence (display name, nickname). A validly signed claim may contain a value previously entered by a user.

Therefore, separate:

- **Authenticity of token origin:** is the token valid?
- **Origin of each claim:** who chose the initial value?
- **Permission to use the value:** can that claim be used as a filename, SQL, HTML, or resource ID?

For identity headers injected by a gateway, the backend can only trust them if the proxy strips/overwrites client-supplied headers and blocks routes bypassing the gateway. A header named X-Authenticated-User does not prove this by itself.

## 6. Seven-Step Process to Verify a SAST Finding

### Step 1 — Read Exactly What the Rule Asserts

Record the rule ID, file/line, language, commit, data flow trace, severity, and message text. Distinguish:

- **Syntax pattern:** highlights a call form or code structure.
- **Taint/data flow:** describes a propagation path from source to sink per the tool's model.
- **Semantic query:** checks specific code conditions defined by the library and query.

A pattern looking only for Runtime.exec does not know whether the command originated from a request. A taint trace does not automatically prove every branch is reachable in production.

### Step 2 — Locate the Sink and the Truly Sensitive Argument

Ask whether the value affects **SQL structure, SQL parameters, command arguments, file paths, target URLs, or HTML content**. Both lines call queryForList, yet pass data differently:

~~~java
// Places input into SQL syntax: requires injection check.
String sql = "SELECT id FROM users WHERE name = '" + name + "'";
jdbcTemplate.queryForList(sql);

// Uses placeholder, keeping input in the query's data section:
jdbcTemplate.queryForList(
        "SELECT id FROM users WHERE name = ?", name);
~~~

In both cases, name may be chosen by the client. The second example reduces SQL injection risk by using parameterization; **it does not turn name into a trusted constant** and does not resolve other authorization issues.

### Step 3 — Trace Backward Through Assignments to Where the Value Is Created or Written

Follow variables, fields, method returns, DTOs, mappers, and API results. If the trace stops at a database or queue, find the producer/write path for the relevant field. Check transformations across layers, including caches, background jobs, and data imports.

If the producer code is outside the scanned scope, record **“origin unverified”**; do not assume it is trusted by default.

### Step 4 — Describe Who Controls the Value and the Conditions to Alter It

A concrete statement:

> An authenticated user with the MEMBER role can choose sort in the query of GET /api/reports. That value is concatenated directly into SQL ORDER BY in ReportService, and no allowlist was observed on the reviewed execution path.

An unsubstantiated statement:

> The sort variable is marked tainted, so there is a vulnerability.

If only an admin or partner system can change the value, state that exact privilege and the conditions required for an attacker to act.

### Step 5 — Inspect Guards in the Exact Context

Ask:

- Does the guard run before the sink on **all relevant paths** or only one branch?
- Which value is checked: before or after decoding, normalization, parsing, or mapping?
- Is the control appropriate for the sink: parameter binding for SQL, column allowlist, canonical path for files, context-aware HTML encoding, URL/host checks for SSRF?
- Is there any transformation or concatenation **after the guard** that alters the risk?
- Where are user/tenant permissions checked if the sink accesses resources?

Do not treat a function named validate() or sanitize() as sufficient proof. Read its implementation and verify suitability for the final operation.

### Step 6 — Cross-Check Reachability and Runtime Conditions

Determine the actually registered routes, permitted roles, feature flags, branch conditions, environment, and process privileges. A source may be user-selectable yet **never reach the sink on the current execution path**; a worker running with system privileges can yield a vastly different impact than a web API.

If execution branches or configurations remain unverified, set the status to **needs more information** rather than prematurely dismissing the alert.

### Step 7 — Perform Safe Dynamic Verification and Record Conclusions

When appropriate, use test accounts, synthetic data, and an **authorized** staging endpoint. Send two valid values to observe the server receiving and using the parameter. Cross-reference responses with server-side logs or tests if available. Conclusions must rely on both code paths and actual evidence, clearly stating limitations.

~~~mermaid
flowchart TD
    A[SAST Finding] --> B[Read rule and sink]
    B --> C[Trace source to creation or write point]
    C --> D{Can actor alter it?}
    D -->|Yes| E[Check guards and execution path]
    D -->|No, with proof| F[Evaluate FP per rule goal]
    D -->|Unclear| G[Investigate producer and permissions]
    E --> H[Verify via code and scoped tests]
    H --> I[Classify and record evidence]
~~~

## 7. End-to-End Example: Report Sorting in Spring

Suppose the frontend only displays two sort values, while the backend executes:

~~~java
@RestController
class ReportController {
    private final JdbcTemplate jdbcTemplate;

    ReportController(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @GetMapping("/api/reports")
    List<Map<String, Object>> listReports(@RequestParam String sort) {
        String sql = "SELECT id, total FROM reports ORDER BY " + sort;
        return jdbcTemplate.queryForList(sql);
    }
}
~~~

Analysis:

1. **Source:** sort comes from an HTTP query. The client can pick values even if the dropdown only offers two choices.
2. **Propagation:** sort is concatenated into sql without controls in the snippet.
3. **Sink:** queryForList executes an SQL statement whose ORDER BY clause is directly influenced by the request string.
4. **Executability:** Need to check route access permissions, other branches, and the database account.
5. **Conclusion:** There is a path where user-controlled input enters SQL syntax, making it an injection candidate requiring remediation; specific impact and severity still need evaluation.

For column names in ORDER BY, regular SQL placeholders cannot be used to substitute arbitrary SQL identifiers. Client selections must be mapped to fixed server-defined column names:

~~~java
private static final Map<String, String> SORT_COLUMNS = Map.of(
        "recent", "created_at",
        "amount", "total"
);

@GetMapping("/api/reports")
List<Map<String, Object>> listReports(@RequestParam String sort) {
    String column = SORT_COLUMNS.get(sort);
    if (column == null) {
        throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Unsupported sort value");
    }

    String sql = "SELECT id, total FROM reports ORDER BY " + column;
    return jdbcTemplate.queryForList(sql);
}
~~~

**sort remains client-controlled**, yet column entering SQL syntax is drawn solely from two server literals. Provided there are no bypass branches, this allowlist blocks arbitrary input at the identifier position. Report access permissions, query logic, and other call paths still require verification.

Conversely, if sql is concatenated strictly from server constants with no runtime path modifying it, a rule that only searches for string concatenation might generate an alert broader than “SQL injection from user input.”

## 8. How Semgrep and CodeQL Model Data Sources

### 8.1. Syntactic Patterns Do Not Prove a User Source

~~~yaml
rules:
  - id: java-jdbc-call-review
    languages: [java]
    severity: INFO
    message: "Review SQL string construction and data source."
    pattern: $JDBC.queryForList($SQL)
~~~

This rule searches for a specific one-argument call, without determining where $SQL comes from and without covering all overloads or database APIs. A finding is a **location to review**, not yet a vulnerability.

### 8.2. Illustrating a Taint Rule with HttpServletRequest

~~~yaml
rules:
  - id: java-http-param-to-query-review
    languages: [java]
    mode: taint
    severity: WARNING
    message: >-
      Data from an HTTP parameter may flow into an SQL argument.
      Verify SQL construction context and parameterization.
    pattern-sources:
      - pattern: $REQ.getParameter(...)
    pattern-sinks:
      - pattern: $JDBC.queryForList($QUERY)
        focus-metavariable: $QUERY
~~~

This is a **scope-limited teaching example**, not a complete SQL injection ruleset:

- The source only describes getParameter calls; it does not automatically cover @RequestParam, @RequestBody, DB, queues, or other binding layers.
- The sink only describes one form of queryForList; other JDBC, JPA, repository, and query builder APIs need separate models.
- The engine may miss propagation across functions, objects, or frameworks; fixtures must be created and verified against the Semgrep version in use.
- Taint can serve as a signal that a value reaches a sink; you must check **whether the value sits in SQL text or in a bound parameter**, rather than relying solely on the source-to-sink arrow.
- Sanitizer/barrier rules must be proven suitable for SQL; do not assume a method named sanitize() is safe.

### 8.3. CodeQL and Data Flow Models

CodeQL can describe **sources, sinks, propagation paths, and barriers** via query libraries for supported languages. When inspecting a finding, read:

- Which node was selected as the source; why the tool considers that node untrusted.
- Each propagation step through variables, fields, methods, mappers, frameworks, or collections.
- The exact argument at the sink and how the API uses it.
- Which sanitizer/barrier conditions were modeled or omitted.
- Whether relevant modules, languages, frameworks, or async paths fall within the analysis scope.

A CodeQL query can detect paths that simple patterns miss; it may also fail to track data across multiple requests, databases, or queues. **Do not infer that a data flow trace is business-complete just because the tool displays many steps.**

### 8.4. Why Tools Can Produce Different Results

| Cause | Consequence |
|---|---|
| Pattern matches calls, taint rules trace propagation | Two results have different objectives |
| Rule lacks @RequestBody source | Misses client data sent via JSON |
| Queue producer is outside scanned code | Worker appears to receive only internal sources |
| Marking all database reads as user-controlled | Can increase FPs on server-only columns |
| Treating every validate() as a sanitizer | Can produce FNs if validation lacks right context |
| Source revision differs from staging build | Code conclusions cannot be tied to corresponding runtime behavior |

## 9. Practical Verification with API Tests and ZAP

To check whether a client controls a parameter, you can test **two valid values** on an in-scope staging endpoint:

~~~http
GET /api/reports?sort=recent HTTP/1.1
Host: app-staging.example.test
Authorization: Bearer <REDACTED_TEST_TOKEN>
~~~

~~~http
GET /api/reports?sort=amount HTTP/1.1
Host: app-staging.example.test
Authorization: Bearer <REDACTED_TEST_TOKEN>
~~~

If the sort order changes, that is evidence the endpoint received and applied sort. **It does not by itself prove SQL injection.** You can try an out-of-allowlist value like sort=unsupported-test to verify controlled rejection, without using data-altering payloads. Combine this with source review to see how the value is used at the sink.

ZAP helps inspect **Request/Response** pairs, methods, queries, bodies, headers, statuses, and redirect chains. Before concluding, rule out these situations:

- **Redirect:** the tool follows a 302 to login, then sees a 200 from the login page.
- **Proxy/WAF:** the request never reached the controller because the gateway blocked it.
- **Cache:** identical responses do not mean the server ignored the parameter.
- **Fallback:** the client sends a value, the server replaces it with a default; client input capability still exists, yet its impact on the sink is restricted.
- **Asynchronous task:** a 202 status does not prove the worker used the value.
- **Authorization:** the test role cannot access the route; another role might have permission.

Do not attempt exploitation against real data or unauthorized endpoints to prove user control. Unit/integration tests with synthetic fixtures, secret-redacted logs, and code review usually provide more accurate evidence for paths residing purely inside workers or databases.

## 10. Triage: When Is an Alert True, False, or Insufficient Evidence?

| Observed Evidence | Appropriate Conclusion | Next Step |
|---|---|---|
| Value is only a server constant, no confirmed untrusted write path | Likely FP if rule requires a user-controlled source | Record evidence and configuration write-access assumptions |
| Client-chosen data does not reach sink on reviewed path | Risk path unproven in that context | Check branches, roles, versions, and other call paths |
| Client-chosen data reaches sink with an appropriate guard | Untrusted source; specific risk may be controlled | Verify guard and write regression tests |
| Client-chosen data reaches sink without controls | Substantiated risk candidate | Assess impact, prioritize fix, verify safety |
| Immediate source is DB/queue, write path unknown | Cannot conclude trusted vs. user-controlled yet | Investigate producer, schema, write permissions |
| Tool only says “tainted” with no trace/test | Insufficient exploitation evidence | Review rule, propagation path, code, and tests |

**False positive** depends on the rule's goal. A rule “find all shell=True” can accurately flag a fixed command; a rule “command injection from user data” on the same code might not meet the source condition. **Do not use “could not reproduce” as the sole reason to close a false positive** when privileges, configurations, or test environments are lacking.

### 10.1. Illustrative Finding Record

~~~yaml
finding_id: SAST-2026-042
tool: Semgrep-or-CodeQL
rule_id: java-http-input-to-sql
source_revision: "<COMMIT_SHA>"
environment: staging
entry_point: "GET /api/reports"
actor: "Authenticated MEMBER"
source:
  location: "ReportController.sort"
  origin: "HTTP query parameter"
  control: "Client chooses a string value"
  evidence: "Controller signature and benign staging requests"
sink:
  operation: "JdbcTemplate.queryForList"
  argument: "SQL text assembled with sort"
guards:
  reviewed: "No allowlist in the reviewed code path"
  pending: "Verify other wrappers and gateway conditions"
runtime:
  observation: "Two allowed sort values produced different ordering"
  limitation: "No exploit payload used"
triage:
  status: "Needs security review"
  owner: "Team reports"
  recommendation: "Map sort to server-owned column allowlist"
~~~

This is **illustrative data**, not a real finding. Actual records must specify environment, timestamp, commit, role, code evidence, limitations, and responsible owner; redact bearer tokens, cookies, PII, and secrets.

## 11. Integrating Source Verification into CI/CD

| Stage | Activity | Evidence to Retain |
|---|---|---|
| Pull request | Semgrep/CodeQL SAST rules and review of source/sink changes | Commit, tool/rule version, file, and data flow |
| Rule development | Positive/negative fixtures for real input, constants, and guards | Expectations, actual findings, FP/FN explanation |
| Unit/integration | Verify backend input constraints, permissions, and sink calls | Test cases, assertions, logs with sensitive data redacted |
| Staging DAST | Observe in-scope endpoints/roles | Request/response, deployment revision, and coverage |
| Triage | Substantiated verification/remediation/suppression | Owner, decision, reproduction path, and review date |

### 11.1. Fixture Example Distinguishing Sources and Guards

~~~java
// A: HTTP input goes directly into SQL syntax.
String chosen = request.getParameter("sort");
String sqlA = "SELECT id FROM reports ORDER BY " + chosen;
jdbcTemplate.queryForList(sqlA);

// B: Server-fixed SQL.
String sqlB = "SELECT id FROM reports ORDER BY created_at";
jdbcTemplate.queryForList(sqlB);

// C: HTTP input mapped to a server-allowed literal.
String requested = request.getParameter("sort");
String column = "amount".equals(requested) ? "total" : "created_at";
String sqlC = "SELECT id FROM reports ORDER BY " + column;
jdbcTemplate.queryForList(sqlC);
~~~

For a syntactic rule “flag all queryForList”, A/B/C are all valid matches. For a rule targeting “HTTP input unsafely entering SQL”, fixtures are needed to prove its ability to catch A, exclude B based on source conditions, and analyze C according to modeled allowlist policies. Silence on C alone does not prove the engine understands every sanitizer.

In CI, **0 findings does not prove there is no dangerous user input**. Rules may miss JSON sources, databases, messages, wrappers, or unscanned modules. It is mandatory to record repo, commit, source paths, languages, rules, analysis gaps, and the corresponding environment.

## 12. Exercise: Who Truly Controls the Value?

For each scenario below, identify the **direct source, ultimate origin, actor able to modify it, sink, existing controls, additional evidence needed, and provisional triage**.

### Scenario A — Self-Proclaimed Internal Header

~~~java
String path = request.getHeader("X-Export-Path");
Files.writeString(exportRoot.resolve(path), reportData);
~~~

**Question:** Does the name X-Export-Path turn the header into trusted data? If the backend runs behind a reverse proxy, what must be verified?

### Scenario B — Server Constant

~~~java
String name = "summary.csv";
Files.writeString(exportRoot.resolve(name), reportData);
~~~

**Question:** Is there any evidence that the client can change name? If the scanner only searches for resolve + writeString, what does the finding mean?

### Scenario C — Value Read from Database

~~~java
String stored = documentRepository.findNameById(documentId);
Files.writeString(exportRoot.resolve(stored), reportData);
~~~

**Question:** Does documentId from @PathVariable by itself prove stored was chosen by the user? Which write paths must be traced?

### Scenario D — Input with Allowlist Mapping

~~~java
String requested = request.getParameter("sort");
String column = "amount".equals(requested) ? "total" : "created_at";
String sql = "SELECT id FROM reports ORDER BY " + column;
jdbcTemplate.queryForList(sql);
~~~

**Question:** Is requested still user-controlled? Which data actually participates in SQL syntax? Why does the risk differ from directly concatenating requested?

### Suggested Answers

1. **A:** Client headers can usually be set arbitrarily. Need to verify whether the proxy strips/overwrites client headers, no path bypasses the proxy, Path restriction mechanisms, and write permissions. The name “internal” is not authentication.
2. **B:** Per the snippet, name is a constant. If no other path alters the value, there is no evidence of a user-controlled source. A rule looking for the call may still be accurate under its broad goal, yet it does not prove path traversal from input.
3. **C:** A client-chosen ID does not mean the filename was client-chosen. Need to inspect name write sources: upload, admin, migration, message producer, server UUID generation; also check ID/tenant authorization.
4. **D:** requested is still client-supplied, yet column receives one of two server literals. If no branch bypasses the check, this is an appropriate control for SQL identifiers; report read permissions and other logic still need inspection.

**Completion criteria:** Each conclusion must explicitly state **who controls it, via what path, how data reaches the sink, which guards are proven, and what conditions remain unclear**. Design at least one safe positive and one safe negative test for the hypothesis.

## 13. Checklist Before Closing a Finding

- [ ] Read the rule correctly: syntactic pattern or data flow/taint trace?
- [ ] Identified the sink and the **specific sensitive argument**.
- [ ] Traced the source through controllers, services, DB, queues, files, or APIs to where it was initially created/written.
- [ ] Described the actor, privileges, and conditions required for them to alter the value.
- [ ] Distinguished verified identity, user-chosen data, and resource access permissions.
- [ ] Inspected guards/allowlists/sanitization against the exact sink, order, and execution branches.
- [ ] Verified endpoint reachability, feature flags, and relevant runtime configurations.
- [ ] Matched the analyzed commit with the deployed build if using DAST.
- [ ] Saved source-to-sink evidence, safe tests, limitations, and unverified items.
- [ ] Recorded decision as confirmed, false positive, accepted risk, or unresolved with owner and rationale.
- [ ] Maintained fixtures and rule/tool version metadata to prevent regressions in CI/CD.

## Summary

SAST validation must go beyond a “tainted” label or the name of a sensitive API. Data must be traced back to where it is created or written, determining **which actor can decide the value**, their privileges, the path to the sink, and enforced controls. In Java/Spring, direct HTTP input is relatively easy to spot; data flowing through databases, queues, files, tokens, and configurations requires deeper trust boundary inspection. Semgrep, CodeQL, code review, and ZAP provide complementary forms of evidence; combining them within proper scope helps verify real risks, dismiss false positives on solid grounds, and raise inspection quality in CI/CD.
