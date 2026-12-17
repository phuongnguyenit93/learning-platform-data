# Sources, Sinks, and Sanitizers in Taint Analysis

## 1. Role of Taint Analysis in SAST

In the **DEVSECOPS_SAST_DAST** module, SAST (Static Application Security Testing) helps uncover security weaknesses in source code before deployment; DAST (Dynamic Application Security Testing) verifies running application behavior. A key SAST mechanism is **taint analysis**: tracking data from where it enters the system, through assignments or transformations, to an operation that can introduce risk.

This lesson belongs to the **SAST Mechanisms** chapter. After studying it, readers can:

1. Distinguish **source** (untrusted data origin), **sink** (sensitive consumption point), **sanitizer** (step rendering data safe for a specific context), and **propagator** (step propagating tainted state).
2. Trace data paths from HTTP requests, messages, or files to SQL, HTML, OS commands, URLs, or the filesystem.
3. Explain when *validation*, *encoding*, *parameterization*, and *authorization* address a risk, and why they do not substitute for one another.
4. Read, verify, and classify alerts from tools such as **Semgrep** and **CodeQL**, including **false positives** and analysis limits.
5. Connect SAST results with DAST verification via **OWASP ZAP** in authorized environments and design appropriate CI/CD checks.

**Taint does not mean data definitely contains malicious code.** In a security taint model, “tainted” typically means *there is not yet enough evidence to trust that the value is safe when entering the evaluated operation*. A taint-flow report is an **evidence-backed hypothesis** requiring reconciliation with code, context, and execution feasibility.

## 2. Four Components to Identify First

| Component | Inspection question | Illustrative example |
|---|---|---|
| **Source** | Where does the data come from, and who controls it? | `request.args.get("name")`, JSON body, WebSocket message, uploaded file content |
| **Propagator** | How is the data copied or transformed? | Variable assignment, string concatenation, function calls, insertion into lists, passing across layers |
| **Sanitizer / barrier** | Which step guarantees data meets safety requirements at the sink? | Parameterized queries, context-appropriate HTML escaping, validated ID format paired with access control |
| **Sink** | Which operation can interpret data as executable syntax, paths, URLs, or dangerous content? | SQL execution, shell, HTML output, file access, sending HTTP to a client-chosen host |

Simple path example:

~~~mermaid
flowchart LR
    A["HTTP query: name"] --> B["Source: request.args"]
    B --> C["Propagator: string concatenation"]
    C --> D{"Handled for exact context?"}
    D -->|No| E["Sink: SQL execute"]
    D -->|Yes| F["Parameterized query"]
~~~

Two paths can lead to the same `execute` call; **how the query is built** determines whether SQL injection risk exists. Therefore, rules matching only the presence of `execute` often generate noise. Taint analysis looks for the relationship between a data source and the **sensitive argument** of an operation.

### 2.1. Sources Depend on the Trust Model

Sources commonly marked *untrusted*:

- **HTTP:** path parameters, query strings, form data, JSON bodies, headers, cookies.
- **Other APIs:** GraphQL arguments/variables; WebSocket messages; gRPC request fields/metadata.
- **Files and streams:** file uploads, imported file contents, data read from pipes, queues, or message brokers.
- **Other services:** webhooks, third-party responses, and database records previously written from user sources.
- **Mutable configuration:** environment variables, config files, data-store values when lower-privileged actors can modify them.

Not every value from a database or environment variable is automatically trustworthy. **Sources depend on trust boundaries**: who can write the value, what checks validated it, and whether it is re-checked before use.

In some specialized models such as **privacy taint**, “source” instead means **sensitive data** (tokens, personal info) that must be prevented from flowing into logs, telemetry, or unauthorized services. The goal there is **preventing secret leaks**, differing from untrusted data flowing to injection. Always read rule descriptions to know which kind of taint is being tracked.

### 2.2. Sinks Depend on Usage Context

An input value may be safe when printed as plain text yet dangerous if inserted into a SQL statement, shell command line, or HTML without appropriate safeguards:

| Sink / context | Typical risk | What to inspect |
|---|---|---|
| **SQL execution** | SQL injection | Does the query concatenate input into SQL syntax? Are prepared statements/parameterized queries used properly? |
| **Shell/OS command** | Command injection, argument/option injection | Is it invoked via a shell? Can data become options or executable names? |
| **HTML/DOM output** | Cross-site scripting (XSS) | Is data emitted in a text node, attribute, URL, JavaScript string, or raw HTML? |
| **File operation** | Path traversal, reading/writing wrong resources | Does data dictate the path; are canonicalization, directory confinement, and symlinks checked? |
| **HTTP client / URL fetch** | Server-side request forgery (SSRF) | Does the client control scheme, host, redirects, DNS, or target IP address? |
| **Template/deserialization** | Template injection, unexpected execution | Is a string parsed as template syntax or unsafe object graphs? |
| **Log** | Log forging, secret exposure | Can values spoof log entries or contain tokens/PII requiring redaction? |
| **Business operation** | Authorization bypass, logic abuse | Is an identifier used to access objects outside the caller's permissions? |

**A sink is not synonymous with a vulnerability.** For instance, `cursor.execute` is normally a legitimate API; risk arises when the **query argument** is constructed from untrusted data in a way that turns it into SQL syntax. For BOLA/IDOR, the source is an object ID, yet the needed safeguard is **checking the principal's permission on that object**, not just character escaping.

## 3. How Does Data Flow Propagate?

Consider simple Python code:

~~~python
from flask import request

raw_name = request.args.get("name", "")  # SOURCE
name = raw_name.strip()                  # value remains client-controlled
search_term = "%" + name + "%"         # propagates taint via string concatenation
sql = "SELECT * FROM items WHERE name LIKE '" + search_term + "'"
cursor.execute(sql)                     # SINK: SQL query argument
~~~

Path:

~~~text
request.args["name"]
    -> raw_name
    -> name = raw_name.strip()
    -> search_term = "%" + name + "%"
    -> sql = ... + search_term + ...
    -> cursor.execute(sql)
~~~

**`strip()` is not a sanitizer for SQL injection**: it only removes leading/trailing whitespace characters. `lower()`, `replace()`, or changing encoding also do not inherently eliminate risk. A transformation may reduce exposure to certain payloads yet does not establish safety across all syntax a sink might interpret.

### 3.1. Common Forms of Propagation

| Situation | Example | Challenge for the analysis engine |
|---|---|---|
| Variable assignment | `b = a` | Taint transfers from `a` to `b` |
| String concatenation/formatting | `q = "..." + a` | Even one untrusted part can taint the resulting string |
| Intermediate function | `q = build_query(a)` | Needs to know how data flows through function inputs/outputs |
| Objects / collections | `payload["name"] = a` | Needs to track fields/elements rather than only the root variable |
| Returns and callbacks | `return a`, async handlers | Must track flows across execution scopes |
| Serialization | JSON encode/decode | Untrustworthiness typically persists across serialization and parsing |
| Database | Write to DB then read back | Can become **second-order injection** in another flow |
| Cross-service transfer | Queues, RPC, internal HTTP | May require cross-service tracing that local rules cannot perform alone |

A tool may track within one function, across functions, within a file, or across an entire program depending on **engine, language, configuration, and library models**. Do not assume taint analysis automatically crosses databases, networks, or every third-party library.

### 3.2. Taint on One Value Does Not Always Infect an Entire Object

~~~python
user = {
    "id": request.args.get("id"),  # untrusted
    "role": "viewer"                # server-controlled constant
}
~~~

A *field-sensitive* analyzer can distinguish `user["id"]` from `user["role"]`; a less granular analyzer may mark all of `user`. This is a common reason reports differ.

Similarly, *path-sensitive* analysis can recognize branches that only occur under specific conditions, while less path-sensitive analysis may merge branches, flagging a flow that is not actually feasible. Support levels vary between Semgrep, CodeQL, and individual query types.

## 4. Sanitize, Validate, Encode, and Parameterize: Choosing the Right Control

The term **sanitizer** in SAST tools names an analysis-model concept: an operation treated by a rule as clearing taintedness **for a defined sink or risk type**. In application code, there are several control categories:

| Control | Purpose | Context-appropriate example | Limits |
|---|---|---|---|
| **Validation** | Reject data failing schema/constraints | ID must be a standard UUID, page is a bounded positive integer | A valid UUID can still belong to someone else; validation does not replace authorization |
| **Output encoding/escaping** | Prevent data from becoming syntax at output destination | HTML-escape for text nodes, URL-component-encode in exact slot | HTML escaping cannot make JavaScript/SQL/shell syntax safe |
| **Parameterization** | Separate data from command syntax | SQL query using placeholders and bound parameters | Placeholders usually do not apply to table/column names; identifiers need allowlists |
| **Allowlist** | Accept only valid choices | Sort column name belongs to a fixed list | Allowlist selection must follow the API contract, not just strip characters |
| **Canonicalization + containment** | Keep file operations inside an allowed area | Normalize path and check it resides within root directory | Must consider symlinks, double-decoding, and TOCTOU races |
| **Authorization** | Ensure principal has permission for resource/action | Verify user can read `orderId` | Encoding input data does not replace access control |
| **Isolation / egress control** | Limit runtime impact | Block outbound HTTP to internal networks in a URL-fetch feature | Defense-in-depth layer; does not replace URL validation logic |

### 4.1. The Same String “Safe” in One Context May Be Unsafe in Another

Suppose a user enters:

~~~text
Alice's <b>note</b>
~~~

If passed to SQL, use **bind parameters**. If displayed as text in HTML, use **HTML text escaping** or a DOM text-assignment API. If placed into a URL value, use **URL component encoding** and verify scheme/host if the URL is a request target. If passed to a system command, prefer invoking the program with an **argument array without a shell** and control options/arguments.

You cannot write a single generic `sanitizeAll()` function to make any input safe for every sink. Encodings for HTML, SQL, JavaScript, URLs, and shells have distinct grammars. Even HTML escaping has distinct sub-contexts: text nodes, HTML attributes, URL attributes, and inline JavaScript.

### 4.2. Why “Removing Dangerous Characters” Is Usually Insufficient

~~~python
def pseudo_sanitize(value):
    return value.replace("'", "")
~~~

The function above is not a general solution for SQL injection: query syntax, data types, encodings, and driver/database escaping rules can vary; blacklist filtering easily misses edge cases. A SAST rule treating this function as an absolute sanitizer can create **false negatives**.

A sound model must identify the **protected sink**, **input conditions**, **framework/driver variants**, and **evidence** that the transformation satisfies the specific context.

## 5. End-to-End Example: From Request to SQL Injection

### 5.1. Vulnerable Version

The Flask and SQLite app below illustrates an unsafe data flow:

~~~python
import sqlite3
from flask import Flask, jsonify, request

app = Flask(__name__)

@app.get("/users")
def users():
    name = request.args.get("name", "")  # SOURCE
    with sqlite3.connect("lab.db") as conn:
        statement = (
            "SELECT id, name FROM users WHERE name = '" + name + "'"
        )
        rows = conn.execute(statement).fetchall()  # SINK
    return jsonify(rows)
~~~

Here the **HTTP query parameter `name`** goes through string concatenation and becomes **part of SQL syntax**. The question SAST must answer is not just “is `sqlite3.execute` present?”, but “is there a path from request data to the SQL query argument, and how is the SQL constructed?”.

Interpreted path:

~~~text
Source: request.args.get("name")
   -> value: name
   -> propagation: string concatenation
   -> value: statement
   -> sink: conn.execute(statement)
   -> risk: SQL injection
~~~

When a tool displays a trace like this, open the code at every step to verify where data enters query syntax. SAST results **do not automatically prove** the app is exploitable in a specific environment; check route reachability, configuration, permissions, and runtime behavior.

### 5.2. Root-Cause Fix Using Parameterization

~~~python
import sqlite3
from flask import Flask, jsonify, request

app = Flask(__name__)

@app.get("/users")
def users():
    name = request.args.get("name", "")
    if len(name) > 100:
        return jsonify({"error": "name too long"}), 400

    with sqlite3.connect("lab.db") as conn:
        rows = conn.execute(
            "SELECT id, name FROM users WHERE name = ?",
            (name,)
        ).fetchall()
    return jsonify(rows)
~~~

The value `name` is still client-controlled, yet the driver receives it as **data in a bound parameter**, rather than a piece of SQL syntax. Length checking supports business rules and resource limits, while **parameterization** addresses the SQL injection root cause in this statement.

A taint tool may treat `conn.execute` as a sink, yet must model the difference between the **SQL statement argument** and the **bound-data argument**. If a rule flags all arguments of `execute` as dangerous sinks, it may false-alert on the fixed code.

### 5.3. Identifiers That Cannot Be Passed via Bound Parameters

For example, an API lets users pick a sort column via query string. Many SQL drivers **do not support bind parameters for column names or table names**. For this requirement, use a map of valid options:

~~~python
SORT_COLUMNS = {
    "name": "name",
    "created": "created_at",
}

requested_sort = request.args.get("sort", "name")
sort_column = SORT_COLUMNS.get(requested_sort)
if sort_column is None:
    return jsonify({"error": "invalid sort"}), 400

query = f"SELECT id, name FROM users ORDER BY {sort_column}"
rows = conn.execute(query).fetchall()
~~~

The value placed into SQL syntax is **an application-controlled fixed constant** chosen from an allowlist; not an arbitrary string from the request. Other fields and data-access permissions still require checking. This is a form of *validation/selection* distinct from bind parameters.

## 6. Two More Examples: XSS and OS Command Execution

### 6.1. XSS: Sink Varies by Output Placement

Suppose a frontend fetches a message from an API and inserts it into the page:

~~~javascript
const message = apiResponse.message;  // potentially user-controlled
document.querySelector("#message").innerHTML = message;
~~~

`innerHTML` interprets the string as **HTML markup**; with untrusted data, this can be DOM XSS. If the requirement is only to display text, use:

~~~javascript
document.querySelector("#message").textContent = message;
~~~

`textContent` sets text content, so it does not parse markup as HTML. If business logic requires rendering **user-supplied HTML**, apply an HTML sanitizer suited to the allowed structure and test the context, rather than treating `textContent` as a solution when HTML formatting must be kept.

An XSS trace can start from **location.search**, API responses, or data stored in a database. With stored XSS, the initial source may appear when writing data, while the sink occurs in another request. Analysis limited to one function or file easily misses such **two-stage flows**.

### 6.2. OS Commands: Beyond Looking Only for `;`

The following Node.js code builds a shell command string from client data:

~~~javascript
const { exec } = require("node:child_process");
const { URL } = require("node:url");

function queryHost(host) {
  exec("nslookup " + host, (error, stdout) => {
    if (error) return;
    console.log(stdout);
  });
}
~~~

Untrusted input enters a **shell command string**. A common improvement is separating the executable name and arguments, **without running through a shell**:

~~~javascript
const { execFile } = require("node:child_process");

function queryHost(host) {
  if (!/^[a-z0-9.-]{1,253}$/i.test(host)) {
    throw new Error("invalid hostname");
  }
  execFile("nslookup", [host], { shell: false }, (error, stdout) => {
    if (error) return;
    console.log(stdout);
  });
}
~~~

This example illustrates **not passing data into a shell command string**. In production, add hostname structure validation, block values that could be parsed as **options** (such as strings starting with `-` if the target binary interprets flags), enforce timeouts/output limits, and apply purpose-appropriate network restrictions. Invoking via an argument array reduces shell injection risk yet **does not automatically solve option injection, SSRF, or resource abuse**.

## 7. Sources and Sinks Across Application Interfaces

| Interface | Specific sources | Sinks to monitor | Manual verification points |
|---|---|---|---|
| REST API | Route params, query, JSON/form body | SQL, file paths, HTTP clients, HTML responses | Which inputs actually reach sinks? Are object permissions checked? |
| GraphQL | Arguments/variables in resolvers | Database calls, templates, fetch URLs, mutations | Do rules understand `context`, nested resolvers, and field permissions? |
| WebSocket | Handshake, message type, payload | Command handlers, publish/event routes, DB | Does taint cross parsers, state machines, and async callbacks? |
| gRPC | Protobuf request fields, metadata | Repository/service calls, OS APIs | Does analysis track request objects, interceptors, and stream messages? |
| Background jobs | Queue payloads, event data | Mail, payments, webhooks, files/DB | Did payload originate from a client even across multiple services? |

In taint analysis, an **untrusted input source does not necessarily lead to injection**. For instance, `orderId` from REST parsed as a UUID and used in a parameterized query may avoid SQL injection, yet without authorization checks, user B can still read user A's order. That is an **authorization flaw**, requiring different models/tests. Do not equate “taint handled for SQL” with “overall application safety”.

## 8. Mechanisms a Taint Analysis Engine Must Model

A taint analysis conceptually executes these steps:

~~~mermaid
flowchart TD
    A["Parse source code into analysis representation"] --> B["Identify sources / sinks / sanitizers"]
    B --> C["Track assignments, function calls, data transforms"]
    C --> D{"Flow from source to sink?"}
    D -->|Not found| E["No finding within model scope"]
    D -->|Yes| F{"Valid sanitizer along flow?"}
    F -->|Yes| G["Do not alert under rule, or record handled path"]
    F -->|No| H["Finding + trace + code location"]
    H --> I["Manual triage, appropriate testing"]
~~~

Depending on tool and rule type, the engine may rely on **AST**, **control-flow**, **data-flow**, call graphs, type information, framework models, and intraprocedural or interprocedural analysis. Do not assume every tool builds all of those models for every language.

Several terms help read report limitations:

| Term | Practical meaning |
|---|---|
| **Intraprocedural** | Analysis within a single function; may miss paths across other functions |
| **Interprocedural** | Tracks data across functions/calls; depends on call graph precision and library models |
| **Context-sensitive** | Distinguishes function calling contexts, reducing accidental flow merging |
| **Flow-sensitive** | Distinguishes variable states before and after assignments |
| **Path-sensitive** | Considers branch conditions when determining if a path is feasible |
| **Field-sensitive** | Distinguishes fields of an object/record rather than marking all fields alike |
| **Taint summary / model** | Describes how a library API propagates data, returns values, or handles safety |
| **Over-tainting** | Propagates taint too broadly, potentially producing false positives |
| **Under-tainting** | Fails to track enough sources/propagation steps, potentially creating false negatives |

**A reported path may be a modeled path**, not necessarily a call chain executable under all runtime conditions. When reading CodeQL paths or Semgrep traces, cross-check against real code and app configuration.

## 9. Practice with Semgrep: Taint-Mode Rules

Semgrep can use **taint mode** with modeling elements like `pattern-sources`, `pattern-sinks`, `pattern-sanitizers`, and, when needed, propagation rules. Example **learning-only** configuration for the Flask/SQLite code above:

~~~yaml
rules:
  - id: training.flask.request-to-sql-query
    languages: [python]
    mode: taint
    severity: ERROR
    message: "Request input reaches the SQL query argument"
    pattern-sources:
      - pattern: request.args.get(...)
    pattern-sinks:
      - patterns:
          - pattern: $CONN.execute($QUERY, ...)
          - focus-metavariable: $QUERY
~~~

The rule defines the source as the result of `request.args.get(...)` and the sink as the **query argument** sent to `execute`. It has narrow scope and is **not a complete SQL injection ruleset**: code using `request.form`, JSON bodies, import aliases, other database wrappers, or ORMs may go unrecognized. Some interprocedural paths require analysis features or configurations matching the engine version.

If Semgrep CLI is installed in your machine/lab, save the sample rule in a lab file and run it in a test repository:

~~~bash
semgrep scan --config semgrep-taint.yml .
semgrep scan --config semgrep-taint.yml --json --output semgrep-results.json .
~~~

The name `semgrep-taint.yml` in the command is **a rule file you create in the lab**, not a metadata YAML file of this lesson. In operations, test rules against **vulnerable** and **fixed** samples to confirm conditions, and pin the CLI/ruleset version used in CI. Depending on version and feature tier, analysis depth across files or modules can vary.

### 9.1. Reading Results in Proper Order

1. **Rule ID:** which rule triggered, and how does it define sources/sinks/sanitizers?
2. **Source:** which input caused the value to be marked, and who controls it?
3. **Propagation:** through which variables, operations, or functions? Are any paths missed?
4. **Sink:** which specific parameter of the dangerous API is tainted?
5. **Sanitizer:** is there a mitigation valid for **this sink**? Does the rule recognize it?
6. **Reachability:** can the route and code branch execute in the evaluated build/config?
7. **Fix:** is there a root-cause fix? Are there regression tests and rescan results?

**Common pitfall:** if all user data passes through `validateNonEmpty`, do not blindly add that function to `pattern-sanitizers` for SQL, HTML, shell, and SSRF. Verify the **function contract** and the associated sink.

## 10. Practice with CodeQL: Tracing Data-Flow Paths

CodeQL analyzes code into a database and queries structure/data flow. Many security queries produce **path-problem** results with source, sink, and intermediate step locations. Learners should start by **reading and verifying paths** before writing custom queries.

Conceptual workflow:

1. Create a CodeQL database matching the project's language, build, and source root.
2. Run security queries matching the language/framework.
3. Review findings in a SARIF viewer or code scanning platform.
4. Open the source → intermediate steps → sink trace and check each step in code.
5. Check whether wrappers/libraries alter the meaning of sources, sinks, or sanitizers.
6. After fixing, rebuild the database from the updated code (if required by workflow) and rescan.

General CLI example for a Python project with CodeQL CLI and corresponding query pack installed:

~~~bash
codeql database create codeql-db --language=python --source-root=.
codeql database analyze codeql-db codeql/python-queries \
  --format=sarif-latest --output=codeql-results.sarif
~~~

Run in a lab environment with compatible CodeQL/query pack versions; configuration syntax or query packaging mechanisms can change across versions. Reading SARIF output does not replace inspecting code and runtime conditions.

**Operational difference:** a Semgrep rule can describe sources/sinks using code patterns; CodeQL typically uses queries and data-flow/taint-tracking libraries alongside models of supported APIs. Both can be useful, yet results depend on **framework models and rules**; do not compare “which tool produces more alerts” to claim one tool is always better.

## 11. Verifying True Positives, False Positives, and False Negatives

### 11.1. Classification Matrix When Reading a Trace

| Observation | Tentative conclusion | Verification step |
|---|---|---|
| Input enters SQL via concatenation, route reachable | Likely **true positive** | Cross-check code, driver, real call path, verify safely in lab |
| Input only enters data argument of prepared statement | Likely **false positive** if rule flagged wrong argument | Check driver API and placeholder/bind position |
| Trace passes through a `sanitize` function of unclear behavior | **Needs investigation** | Read implementation, test edge cases, determine sink context |
| Branch containing sink does not run in current config | **Needs reachability check** | Check feature flags, routes, deployments, other environments |
| No alert even though code concatenates user input into SQL | Possible **false negative** | Check if source is in rules, file was scanned, engine tracks flow |
| Engine reports “tainted” data with no feasible execution path | Likely **false positive** | Verify branch conditions and type info |

**True positive** means a finding verified as a real issue in the evaluated context. **False positive** requires evidence showing the model alerted erroneously. **False negative** is a real issue missed by the check; this can happen from unrecognized sources, sinks, propagators, or misconfigured sanitizers.

Do not conclude false positive just because you failed to reproduce a bug in one try. Distinguish **insufficient privileges, wrong test data, or missing state** from a path that genuinely cannot exist or is harmless.

### 11.2. Examples of Two Flawed Sanitizer Models

**Too broad:** a rule treats `strip()` or `validateNonEmpty()` as a sanitizer for all sinks → misses real SQL injection or XSS (**false negative**).

**Too narrow:** a rule does not know a query uses placeholders with bound parameters → still flags request values as part of the SQL statement even though they appear only in the parameter list (**false positive**).

Rule tuning should rely on **rule tests** containing at least one vulnerable sample and one safe sample. Adding a suppression must have a concrete technical justification, narrow scope, an owner, and a review deadline; do not disable an entire rule group just to pass the pipeline.

### 11.3. Why Cross-Check with DAST?

SAST sees data paths in source yet may lack runtime/configuration context; DAST interacts with the running app yet depends on discovered endpoints, session state, accounts, and test payloads. For a SQL injection finding:

- **SAST:** pinpoints query string source, concatenation, `execute`, and the code needing a fix.
- **DAST in an authorized lab/staging:** checks whether the route runs and how the endpoint reacts to **authorized test data**, observing logs and actual results.
- **Post-fix:** verify regression tests, updated SAST results, and app behavior to confirm the root cause is removed.

**OWASP ZAP** can help observe HTTP requests/responses or run appropriate checks. Do not run active scans or impactful payloads against production outside authorized scope. A DAST scan finding zero errors **does not refute** a suspicious source-to-sink path if the scanner never reached the endpoint or lacked required permissions/conditions.

## 12. Prioritizing and Managing Findings in CI/CD

A useful SAST workflow turns alerts into verifiable engineering work, not merely generated report files.

~~~mermaid
flowchart LR
    A["Commit / Pull request"] --> B["Semgrep / CodeQL"]
    B --> C["Aggregate rules, sources, sinks, traces"]
    C --> D{"New alert needing action?"}
    D -->|Yes| E["Triage + verify"]
    E --> F["Root-cause fix + regression test"]
    F --> A
    D -->|No / handled| G["Record baseline + evidence"]
    G --> H["Build, test, and staging checks"]
~~~

### 12.1. Minimum Information for a Finding

| Field | Information to record |
|---|---|
| Tool + rule ID | Semgrep/CodeQL, rule/query name, and version |
| Code scope | Repository, commit, file, line, build |
| Source | Input name, account, or trust boundary |
| Propagation | Key transformation steps / intermediate functions |
| Sink | API and sensitive argument, risk category |
| Sanitizer / guard | Existing controls, why sufficient or insufficient |
| Reachability | Conditions for route/function to run in evaluated environment |
| Severity / priority | Tool-reported level and priority after context evaluation |
| Disposition | Confirmed, false positive, needs verification, risk accepted per policy |
| Closure evidence | Fix commit, regression test, scan result, and verifier |

### 12.2. Staged Gate Policies

| Stage | Suggested policy | Goal |
|---|---|---|
| **Observe** | Scan, collect results, validate rules against project | Understand noise and coverage |
| **Owned triage** | Classify new alerts, record reasons and priority | Avoid unowned alerts |
| **Selective blocking** | Block new findings per agreed rules/risk, with valid exceptions | Prevent recurring vulnerabilities |
| **Periodic review** | Review baseline, suppressions, rule/version changes, and coverage | Prevent detection quality decay |

Do not use **total alert count** as a standalone safety metric: counts can drop because tools failed to scan files, lost source models, or had too many rules disabled. Also track code coverage percentage, verified findings count, time to fix, and upcoming exception expirations.

Example command for a lab with a tested Semgrep rule:

~~~bash
semgrep scan --config semgrep-taint.yml --json --output sast.json .
~~~

In real CI, pin tool and ruleset versions, check scanner failures separately from findings, restrict runner privileges, sanitize logs, and store reports per policy. If a scan fails and fails to emit complete results, **do not mark it as “no vulnerabilities”**. CodeQL/SARIF or other report formats can be integrated with code scanning platforms when properly configured.

## 13. Practice Exercise: Build a Trace and Prove the Fix

Pick a **lab-controlled Flask/Python repository** with a **GET /users?name=...** endpoint and a synthetic-data database. Do not send destructive payloads or test against real systems.

1. **Identify source:** explicitly write down `request.args.get("name")` and who can control the input.
2. **Draw flow:** trace `name` through `strip()`, string concatenation, and `cursor.execute`.
3. **Name sink:** explain why the **SQL query argument**, rather than every `execute` call, is the location to inspect.
4. **Run SAST:** use the Semgrep taint rule from section 9 or a suitable CodeQL query; record rule ID, file, line, source, sink, trace.
5. **Fix the flaw:** replace concatenated SQL with bound parameters; add length validation matching business rules.
6. **Write regression test:** with synthetic data, verify input containing quotes is treated as search data without altering query syntax.
7. **Rescan:** confirm the rule no longer reports the same dangerous path; if it still alerts, verify whether the rule models sinks/sanitizers accurately.
8. **Runtime check:** if DAST is available, use staging/lab and test accounts to verify endpoint behavior within authorized scope.

Report template:

| Question | Entry |
|---|---|
| Source? | `request.args.get("name")` |
| Where does data go? | `name` → `statement` → `execute` |
| Sink? | SQL query argument in `execute` |
| Root cause? | Concatenating input string into SQL syntax |
| Appropriate sanitizer? | `strip()` is unsuitable; parameterization solves the issue |
| Fix? | `?` placeholder and `(name,)` tuple |
| Closure evidence? | Code diff, regression test, and rescan |

**Completion criteria:** the learner can explain **every edge in the source-to-sink path**, why a transform is or is not a context-appropriate sanitizer, and evidence that the fix alters sink execution structure. Simply screenshotting a tool alert is not enough.

## 14. Misconceptions and Self-Check Questions

| Misconception | Accurate understanding |
|---|---|
| “Tainted means malicious payload.” | Tainted merely means untrusted under the model; it could be a normal string. |
| “Validated UUID format means guaranteed safe.” | A valid UUID can still reference an unauthorized resource; authorization is needed. |
| “A function named sanitize always cleans all risks.” | Inspect implementation and sink context; no single sanitizer fits all flaws. |
| “Prepared statements can replace SQL column names with placeholders.” | Typically bind parameters apply to data values; column/table names require selection from a trusted allowlist. |
| “Having a trace means guaranteed exploitable.” | A trace is a modeled relationship; reachability, runtime, and context still need verification. |
| “Zero findings means zero vulnerabilities in code.” | Rules, source/sink models, paths, or test cases may be missing. |
| “DAST couldn't verify it, so SAST must be a false positive.” | DAST may not have reached the endpoint/branch; inspect trace and execution conditions. |

**Question 1.** Data from `request.args` passes through `strip()` into a SQL string. Why is `strip()` not automatically a sanitizer for SQL injection?

**Question 2.** Why are bound parameters generally safe for comparison **values** in SQL yet not directly applicable to user-selected **column names**?

**Question 3.** An API receives `orderId` and queries using parameterized SQL. Can object-level authorization checks be skipped?

**Question 4.** When a tool reports a taint path from source to sink through a library lacking source code in the repository, what should be verified before calling it a true positive?

**Question 5.** If a SAST pipeline fails to scan due to missing dependencies, should the result be recorded as pass or scan failure?

**Answer hints:**

1. `strip()` only removes whitespace; data is still concatenated into SQL syntax. Separate data from the query using parameterization.
2. Placeholders are used by the driver to bind data, not replace SQL structural components like identifiers; map column names from a trusted constant set.
3. No. Parameterization prevents SQL injection but does not guarantee the user is authorized to access `orderId`.
4. Check the API contract, the tool's propagation model, wrapper code, runtime path, and safeguards that may reside inside the library.
5. Record **scan failure**, resolve the cause, and rescan; never treat an incomplete scan as zero bugs.

**Key takeaway:** taint analysis asks **“Where does data come from → where does it pass through → which operation does it touch → was it handled for the exact context?”**. Sources, sinks, and sanitizers only have meaning when tied to the threat model, actual libraries, and data paths. Use Semgrep/CodeQL to formulate code-backed hypotheses, combine with appropriate runtime testing for verification, and promote well-understood cases into CI/CD.
