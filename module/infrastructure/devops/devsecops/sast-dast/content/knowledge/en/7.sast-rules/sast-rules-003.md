# Designing Taint Rules from Data Sources to Dangerous Sinks

In Static Application Security Testing (SAST), a call to a sensitive API alone is not enough to conclude a vulnerability exists. **The more important question is where untrusted data can originate, what transformations it passes through, and which dangerous point it ultimately reaches without appropriate controls.** That is the goal of **taint analysis**, also known as tracking the propagation of untrusted data.

This lesson belongs to the **SAST Rules** chapter of the **DEVSECOPS_SAST_DAST** module. The module helps distinguish SAST from DAST, choose appropriate techniques to detect risks in code and running applications, read and verify alerts, handle false positives, and integrate Semgrep, CodeQL, and OWASP ZAP into CI/CD. This lesson specifically focuses on how to **design, test, and refine a taint rule**: from risk modeling to sources, sinks, propagation, sanitizers, regression tests, and rollout criteria.

After this lesson, you will be able to:

- Identify **source**, **sink**, **taint propagation**, **sanitizer/barrier**, and execution conditions of a data flow.
- Distinguish syntax-pattern rules from **data-tracking (taint tracking)** rules.
- Build a Semgrep taint rule for SQL queries concatenated from request input, with positive and negative tests.
- Explain how source–sink flows are modeled in CodeQL, along with the meaning of a **path query**.
- Classify false positives, false negatives, and coverage gaps; refine rules without missing real risks.
- Establish rule management and appropriate quality gate processes in CI/CD.

## 1. Why Is Taint Analysis Needed?

Consider a Python endpoint using Flask and DB-API:

~~~python
from flask import request

def search_users(cursor):
    name = request.args.get("name", "")
    sql = "SELECT id, name FROM users WHERE name = '" + name + "'"
    cursor.execute(sql)
    return cursor.fetchall()
~~~

Here, **name** comes from an HTTP request query parameter. The program concatenates it into SQL and passes the entire string to **cursor.execute**. This structure warrants inspection because external data can alter query syntax if parameterization is not used properly.

A scan looking only for the pattern **cursor.execute(...)** will also flag the safe version:

~~~python
from flask import request

def search_users_safe(cursor):
    name = request.args.get("name", "")
    cursor.execute(
        "SELECT id, name FROM users WHERE name = %s",
        (name,)
    )
    return cursor.fetchall()
~~~

With a **driver using the %s placeholder** per the interface above, parameters are passed separately from the SQL statement. Placeholder syntax varies across drivers; you must use the proper API of the deployed driver. The query's structure is fixed, so the presence of request input in the parameter tuple cannot be treated as evidence of SQL injection.

Differences between the two versions:

| Question | String Concatenation into SQL | Parameterized Query |
|---|---|---|
| Is there data from the request? | Yes | Yes |
| Is the data used to construct **SQL query syntax**? | Yes | No, with proper placeholder and driver usage |
| What does the sink actually receive? | SQL string containing input | Constant SQL string + separate data parameters |
| Appropriate signal for this rule | Should emit an alert | Should not alert merely because a parameter is user-supplied |
| Evidence during review | Source → SQL variable → execute | Verify driver, placeholder, and parameter binding mechanism |

A **taint rule** can trace data from **request.args.get(...)**, through assignments and string concatenation, to the **argument containing the SQL statement** in **cursor.execute(...)**. A good rule must know **which argument** is dangerous at the sink to avoid false alerts on safely bound parameter tuples.

## 2. Five Components of the Source–Sink Model

### 2.1. Source: Where Data Is Considered Untrusted

A **source** is a location where untrusted or externally controllable data enters. It can be HTTP input, a message broker, file contents, data from a partner API, or values stored in a database table of untrusted origin.

| Data Source | Common Examples | Note |
|---|---|---|
| HTTP query/path | req.query.name, request.args.get("name") | Never assume data is valid just because it appears in the URL |
| HTTP body/form | request.form, req.body, JSON | Must examine parser, types, schema, and authorization |
| Header/cookie | User-Agent, Cookie, X-Forwarded-* | Some headers can be modified by the client |
| File upload | Filename, metadata, content | Can affect paths, parsers, templates |
| Message queue/WebSocket | Message payload | Do not trust blindly just because it comes from an internal service |
| Database or cache | Fields previously written by users | Can cause **second-order injection** |
| Hardcoded literals in code | Developer-written literals | Usually not a source for request-input rules |

**A source is a model for a specific risk type.** Not every value in a program should be marked tainted; setting sources too broad increases false positives. Conversely, modeling only HTTP query while ignoring body, message queues, or custom wrappers can cause the rule to miss dangerous paths.

### 2.2. Propagation: How Does Data Spread?

**Propagation** (taint propagation) consists of transformation or transfer steps through which the source's influence persists.

~~~python
from flask import request

def search_users(cursor):
    raw = request.args.get("name", "")      # Source
    normalized = raw.strip()                # Does not remove SQL risk
    statement = "SELECT * FROM users WHERE name = '" + normalized + "'"
    cursor.execute(statement)               # Sink
~~~

Data flow:

~~~mermaid
flowchart LR
    S["Source: request.args.get"] --> A["raw"]
    A --> B["raw.strip()"]
    B --> C["normalized"]
    C --> D["Concatenated into statement"]
    D --> E["Sink: cursor.execute(statement)"]
~~~

Operations such as **strip**, case conversion, string concatenation, formatting, or object copying typically **do not make data safe for SQL**. Taint tracking must follow them to the sink if the input's influence remains.

Common propagation mechanisms involve:

- Assignments and string concatenation/formatting operators.
- Function arguments and return values.
- Object fields, collection elements, and mutations through aliases.
- Internal wrapper functions, serializers, and external libraries.
- Steps meaningful only within a specific framework or language.

SAST engines automatically model many common steps; flows through custom libraries or special data structures sometimes require a **custom propagator**, summary, or tailored model.

### 2.3. Sink: Dangerous Usage Point Requiring Control

A **sink** is where data reaches an operation that can cause risk if input lacks control.

| Risk Type | Example Sink | Typical Safeguard |
|---|---|---|
| SQL injection | Query string passed to SQL execution API | Parameterized query, proper driver data binding |
| OS command injection | Building shell command from input string | API passing separate arguments, avoiding shell when possible |
| XSS | Writing unescaped HTML to DOM or response | Context-appropriate output encoding, text sink, proper sanitization |
| Path traversal | File path determined by input | Root directory confinement, canonical path check, valid identifier list |
| SSRF | HTTP client calling user-determined URL | Destination allowlist, scheme/host/IP checks, redirect and egress controls |
| Unsafe deserialization | Deserializing untrusted data with dangerous API | Safe data format, type restrictions, disabling arbitrary execution |
| Open redirect | Redirecting to uncontrolled URL | Destination restrictions, post-parse URL validation |

**Not all arguments of a call are equal sinks.** In DB-API, the first argument holding the query structure differs from the tuple holding bound values. In an HTML-writing API, the rendered HTML content is the sensitive position, not an unrelated timeout or encoding option.

### 2.4. Sanitizer/Barrier: What Truly Breaks a Dangerous Flow?

A **sanitizer** in a taint rule is a processing step that the rule author **has verified grounds to confirm** renders data no longer dangerous **for the specific sink being checked**.

Examples:

- Proper API parameterization prevents bound data from altering SQL syntax.
- **textContent** renders text in the DOM without the browser interpreting the string as HTML.
- Proper HTML escaping for **HTML text context** handles output in that specific context.
- For SQL table/column names (which cannot be directly replaced by parameter placeholders in many drivers), use a **strict identifier allowlist** mapped to validated constants.

Do not treat the following as general sanitizers:

- **trim/strip**, **lower/upper**, **Base64**, **URL encode**, **JSON stringify**.
- Checking **length** or **string type** without enforcing sink safety policies.
- HTML escaping when data is subsequently concatenated into a SQL query.
- A function named **sanitizeInput** whose implementation or context is unknown.

In taint engines, an overly broad sanitizer declaration **can suppress alerts for real vulnerabilities**. Tests must prove the sanitizer works properly along the relevant path and context.

### 2.5. Guards and Branch Conditions

A **guard** is a condition affecting whether a branch can execute, such as checking a role, checking a type, checking an allowlist field, and returning early. A guard can make a flow feasible or infeasible, but **does not necessarily** render the data safe.

~~~python
def example(cursor, raw_name):
    if len(raw_name) > 20:
        return
    sql = "SELECT * FROM users WHERE name = '" + raw_name + "'"
    cursor.execute(sql)
~~~

A 20-character limit is not SQL parameterization. Path analysis can observe **len(raw_name) <= 20**, yet the rule **should not** suppress the alert merely because a length check exists.

## 3. Distinguishing Syntax-Pattern Rules from Taint Rules

### 3.1. Search-Mode Pattern: Finding Code Structures

Example rule finding any query API call:

~~~yaml
rules:
  - id: python-db-execute-audit
    languages: [python]
    severity: INFO
    message: "Review how this SQL statement is constructed."
    pattern: $CURSOR.execute(...)
~~~

This is an **inventory/review rule**; it does not determine injection on its own. It finds calls syntactically regardless of where data originates. On large codebases, this approach can emit many non-vulnerable findings.

### 3.2. Taint-Mode Rule: Following Flow from Source to Sink

A taint rule looks for a data connection between a designated source and sink. If the source cannot reach the sink under the current model, the rule should not alert merely because both appear in the same file.

~~~mermaid
flowchart LR
    I["Source: HTTP request"] --> J["Assignment and transformation"]
    J --> K{"Appropriate sanitizer?"}
    K -- "Yes, properly modeled" --> S["Risk flow blocked"]
    K -- "No" --> N["Sink: SQL query/HTML/command"]
    N --> A["Finding requiring verification"]
~~~

A taint rule can still produce false positives due to merged branches, aliases, or call sites; or false negatives if the model misses sources, sinks, propagation steps, or misclassifies sanitizers. **Taint analysis approximates behavior; it is not proof of exploitability.**

## 4. Designing a Semgrep Taint Rule: From Goal to YAML

Running example: **detect when Flask HTTP request data becomes a SQL query string passed to cursor.execute**. This is a narrow pedagogical rule; before production use, verify frameworks, drivers, wrappers, and Semgrep version.

### 4.1. Defining the Rule Specification Before Writing

| Component | Design Decision |
|---|---|
| Risk | SQL injection via manual query string assembly |
| Language | Python |
| Source | request.args.get(...), request.args[...] |
| Sink | Argument containing the **SQL statement** in **$CURSOR.execute($SQL, ...)** |
| Propagation | Variable assignments, string concatenation, formatting, and common calls supported by engine |
| Sanitizer | Undeclared; avoid assuming any helper is safe |
| Cases to alert | Query input entering SQL statement then passed to execute |
| Cases not to alert | Constant query string, input only inside bound parameter tuple |
| Exclusions/limits | Other API wrappers, body sources, other drivers and ORMs not covered by this rule |
| Evidence | Source line, query construction line, sink argument, and rule test runs |

Starting **narrow and verifiable** is more useful than a rule accepting every source and API only to flood teams with hundreds of unactionable alerts.

### 4.2. Complete Illustrative Rule

Suppose the rule is saved as **tainted-sql-query.yml** (illustrative content for this lesson):

~~~yaml
rules:
  - id: python-flask-request-to-raw-sql
    languages:
      - python
    severity: WARNING
    message: >
      Untrusted Flask request input may reach a SQL statement.
      Use driver-supported parameter binding.
    mode: taint
    pattern-sources:
      - pattern: request.args.get(...)
        exact: true
      - pattern: request.args[...]
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: $CURSOR.execute($SQL, ...)
          - focus-metavariable: $SQL
~~~

Reading each section:

1. **id** is the stable identifier linking alerts, tests, and CI policies.
2. **languages** selects the language parser; here Python.
3. **severity** and **message** help handlers understand the purpose and remediation.
4. **mode: taint** switches the rule to data flow analysis.
5. **pattern-sources** defines where data is deemed untrusted; **exact: true** prevents over-tainting by avoiding treating every sub-expression inside the pattern as a source.
6. **pattern-sinks** designates only **$SQL** as the sink via **focus-metavariable**; trailing bound parameters are not treated as SQL statements merely for containing input.
7. **pattern-sanitizers** is omitted in this initial version because safe cases are recognized structurally via **SQL being a fixed literal**, not by a generic sanitizer function name.

**Important:** Metavariables like **$CURSOR** and **$SQL** are Semgrep pattern symbols. Rule correctness must be verified with **semgrep --validate** and **semgrep --test** on the actual version/engine used. This illustrative rule is not a comprehensive detector for all SQL injection: it does not automatically track all body sources, other query APIs, ORM raw queries, or multi-module flows where the engine lacks support.

### 4.3. Why Focus on the SQL Argument?

Compare two calls:

~~~python
cursor.execute(
    "SELECT id FROM users WHERE name = '" + name + "'"
)

cursor.execute(
    "SELECT id FROM users WHERE name = %s",
    (name,)
)
~~~

In the first call, the SQL argument **depends on name** and warrants alerting. In the second, SQL is constant and name is supplied as bound data, so this rule should not fire.

If a rule inadvertently marks **the entire execute call** as a sink such that even the bound tuple is flagged as risky, it causes major false positives. Using **focus-metavariable: $SQL** narrows evaluation to the exact expression at risk.

**Driver caveat:** some libraries use **?**, **:name**, or other placeholders. Rule design must reflect actual binding APIs and ORM layers; never assume every query containing **%s** is safe. If a developer substitutes **%s** via string formatting before calling execute, injection remains possible.

## 5. Testing Rules with Positive and Negative Examples

A reliable rule must have **at least one test that genuinely alerts** and **one test that genuinely does not alert**, then expand to important variants.

### 5.1. Illustrative Target Cases

Suppose the rule ID is **python-flask-request-to-raw-sql**. A Python test file sharing the rule's base filename can contain:

~~~python
from flask import request

def raw_sql_direct(cursor):
    name = request.args.get("name", "")
    sql = "SELECT id FROM users WHERE name = '" + name + "'"
    # ruleid: python-flask-request-to-raw-sql
    cursor.execute(sql)

def raw_sql_index(cursor):
    name = request.args["name"]
    statement = "SELECT id FROM users WHERE name = '" + name + "'"
    # ruleid: python-flask-request-to-raw-sql
    cursor.execute(statement)

def safe_parameterized_query(cursor):
    name = request.args.get("name", "")
    # ok: python-flask-request-to-raw-sql
    cursor.execute(
        "SELECT id FROM users WHERE name = %s",
        (name,)
    )

def safe_literal_query(cursor):
    # ok: python-flask-request-to-raw-sql
    cursor.execute("SELECT id FROM users")
~~~

Semgrep supports **ruleid: id** annotations immediately before expected alert locations and **ok: id** before non-alerting locations. On some multi-line constructs, the flagged alert line may land on a different expression line than the test author guessed; inspect the line marked by the tool and adjust tests accurately rather than altering expected outcomes just to pass.

### 5.2. Running Commands and Reading Results

In a team's dedicated practice directory containing these files:

~~~text
rules/
  tainted-sql-query.yml
  tainted-sql-query.py
~~~

Configuration validation command:

~~~bash
semgrep --validate --config rules/tainted-sql-query.yml
~~~

Rule test command:

~~~bash
semgrep --test rules/
~~~

Scan test content and export JSON:

~~~bash
semgrep scan --config rules/tainted-sql-query.yml \
  --json --output semgrep-results.json .
~~~

**Do not interpret an empty JSON scan result as "no SQL injection exists."** It only indicates no findings matched that specific rule, engine, files, and scanned scope. If rule tests fail, do not use the rule as a strict quality gate.

### 5.3. Test Matrix to Expand

| Case | Expected | What It Proves |
|---|---|---|
| request.args.get concatenated into SQL | **Alert** | Source reaches the SQL argument |
| request.args[...] concatenated into SQL | **Alert** | Index syntax is not missed |
| Data passes through intermediate variable | **Alert** | Propagation through assignment |
| Data passes through strip/lower then SQL concat | **Alert** if modeled by engine | Transformation is not equivalent to a sanitizer |
| Literal query, input in bound tuple | **No alert** | Eliminates a common false positive |
| Entire query is a literal | **No alert** | Sink exists without a source |
| Source in request.form.get | **Not yet covered by rule** | Identifies a source coverage gap |
| SQL via custom wrapper function | **Depends on model/engine** | Needs additional sink/flow modeling |
| Data in table/column name | **Depends on query construction** | Standard parameterization does not work for all identifiers |
| Special parser/library construct | **Needs dedicated test** | Avoids overstating engine capabilities |

Never write only happy-path tests. Negative cases representing valid code are a vital guardrail against a "conceptually right" rule drowning developers in alerts.

## 6. When Should You Add a Sanitizer to a Rule?

**A sanitizer only makes sense when the safeguard truly matches the risk under inspection.** For SQL injection, many queries are safe thanks to parameter binding APIs, meaning input never becomes part of the SQL string before execution. Therefore, targeting the **statement argument** at the sink is usually better than declaring "every value passing through clean() is safe."

For another rule such as **XSS in HTML text**, you might model a project-verified HTML escaping function, for example:

~~~yaml
pattern-sanitizers:
  - pattern: escape_html_text(...)
    exact: true
~~~

This is **only an illustrative configuration snippet for a separate XSS rule**, not a recommendation to copy verbatim into the SQL rule above. The **escape_html_text** function should only be recognized if its implementation is reviewed and tests prove it escapes properly for **HTML text context**. It is not necessarily safe for HTML attributes, URLs, script blocks, CSS, shells, or SQL.

**Why does exact matter?** If a sanitizer pattern matches a larger expression and implicitly treats sub-expressions as cleaned, it can suppress alerts inside an unsafe operation. **exact: true** restricts the sanitizer match range, though functional semantics must still be verified.

### 6.1. Never Declare a Sanitizer Just Because of a "Nice" Function Name

~~~python
def sanitize_input(value):
    return value.strip()
~~~

If an XSS or SQL injection rule marks **sanitize_input(...)** as a sanitizer, it can create false negatives because **strip** does not remove dangerous semantics. Function names are not proof.

### 6.2. When Must Data State Be Tracked?

Some processing removes only **one risk property**. For instance, a path value may have **../** stripped while remaining an absolute path; or a string may be HTML-text escaped yet unsafe in a JavaScript string context.

In CodeQL, **flow state** can model multiple data states/properties and corresponding barriers. Coarse binary "clean/dirty" tainting can miss context-specific risks. In Semgrep, split rules by sink/context and use verified narrow sanitizers instead of merging all sinks under one sanitizer.

## 7. Custom Propagators: When Normal Assignment Is Not Enough

Taint engines handle common steps like assignments, operators, and modeled calls. However, with containers, mutating operations, or custom wrappers, tainted data can reach a sink through paths not recognized by default.

Python example:

~~~python
from flask import request

def do_work(cursor):
    pending = []
    pending.append(request.args.get("name", ""))
    name = pending.pop()
    sql = "SELECT id FROM users WHERE name = '" + name + "'"
    cursor.execute(sql)
~~~

Here, the source is appended to a list and retrieved via **pop**. If the engine does not track **append** side effects, the flow breaks and the rule stays silent.

In Semgrep, a **custom taint propagator** can be described syntactically from the data-holding metavariable to the container:

~~~yaml
pattern-propagators:
  - pattern: $LIST.append($VALUE)
    from: $VALUE
    to: $LIST
~~~

**Version/feature caveat:** current Semgrep documentation describes custom propagators and interprocedural/interfile analysis at **Semgrep Pro** feature tiers; support varies across engines, editions, languages, and versions. Do not assume adding a propagator config works in every Community CLI run. In some cases, models must also account for how data is extracted from containers to complete the path.

A propagator specifies **where taint spreads from and to**; it does not define sinks and does not sanitize data.

### 7.1. When to Add a Propagator?

Add one only when test cases show **a real path is missed** by the current engine and you understand how data flows through that specific API. Modeling too broadly—such as propagating taint from any collection operation to all elements—can raise false positives.

### 7.2. Interprocedural and Interfile Analysis

A request may flow through controller → service → repository → SQL execution in another file. Tracking across these boundaries depends on **interprocedural/interfile** capabilities and engine library models. Never conclude a rule protects the whole system merely because it detects intra-function samples.

For large applications, test these scenarios:

- Source and sink in the **same function**.
- Source passing through a **helper in the same file**.
- Source passing through a **helper in another file**.
- Data written to an **object field** and read via another alias.
- Data flowing through DB/ORM libraries or internal wrappers.
- Data inside callbacks, async operations, or containers.

No single taint rule guarantees tracking every path across every library without proper modeling.

## 8. Designing the Same Idea in CodeQL

CodeQL models **DataFlow::Node** and data relationships; query authors specify **source**, **sink**, and optionally **isBarrier** or **isAdditionalFlowStep**. For taint tracking, libraries also permit value-transforming propagation steps.

A path query shows **under the analysis model** which sources can reach which sinks, with an explanatory path. This helps reviewers inspect intermediate variables and cross-function calls.

### 8.1. Illustrative QL Skeleton

The following is a **conceptual skeleton**; TODO sections must be replaced with predicates/call models matching the real language and APIs before running. Do not treat this as a complete tested QL query:

~~~ql
/**
 * @name Demo untrusted input to a dangerous sink
 * @description Illustrative taint query; implement framework-specific predicates.
 * @kind path-problem
 */
import javascript

module MyConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    // TODO: match expressions that read untrusted request values.
  }

  predicate isSink(DataFlow::Node sink) {
    // TODO: match the argument that forms an unsafe query/HTML/command.
  }

  predicate isBarrier(DataFlow::Node node) {
    // TODO: only recognize a verified, context-appropriate barrier.
  }
}

module MyFlow = TaintTracking::Global<MyConfig>;
import MyFlow::PathGraph

from MyFlow::PathNode source, MyFlow::PathNode sink
where MyFlow::flowPath(source, sink)
select sink.getNode(), source, sink,
  "Potential flow from untrusted input to a sensitive operation."
~~~

**Components to remember:**

- **@kind path-problem:** marks the result type as requiring a path graph.
- **isSource:** defines nodes receiving untrusted data.
- **isSink:** defines nodes to inspect (should be the **dangerous argument**).
- **isBarrier:** blocks flow when technically justified, not just by helper name.
- **TaintTracking::Global<MyConfig>:** global taint model with non-value-preserving propagation steps; differs from pure data flow when tracking influence across transformations.
- **PathGraph** and **flowPath:** enables displaying source-to-sink paths in alerts.
- **select:** selects sink location and path nodes for reporting.

In modern CodeQL documentation, the **modular data flow** API replaces legacy patterns. Specific classes/predicates for Flask, Express, SQL drivers, HTML sinks, or libraries vary by language; consult the corresponding standard library docs and run query tests.

### 8.2. How Do Semgrep and CodeQL Compare?

| Aspect | Semgrep Taint Rule | CodeQL Taint Query |
|---|---|---|
| Specification | YAML, pattern-sources/sinks/sanitizers/propagators | QL, isSource/isSink/isBarrier/flow steps config |
| Strength | Fast start from project-specific code patterns | Structural and flow querying with rich language libraries |
| Path display | Alert taint trace, depending on rule and engine | Path query with PathGraph/flowPath |
| Extensibility | Write patterns, custom propagators, choose engine | Predicates, library models, flow state, and custom steps |
| Limitations | Depends on rule and engine/edition/language capabilities | Depends on database, language models, query, and resources |
| Practical use case | Detecting team-specific SQL wrapper patterns | Building deep multi-flow investigative queries per language |

Neither tool should be judged solely by **alert count**. Evaluate recall on known bugs, precision on safe code, explainability of evidence, and rule maintenance cost.

### 8.3. A Path Query Does Not Prove Exploitability

A source→sink path shown in a CodeQL/Semgrep report **does not prove all branch conditions are simultaneously feasible**. You still need to verify guards, branches, call sites, fields, aliases, framework flows, and business policies.

Conversely, a query returning zero results may mean **sources/sinks are unmodeled**, propagation steps are missing, or a file/library was not analyzed.

## 9. Tuning to Reduce False Positives and False Negatives

### 9.1. False Positives: Alerts Not Reflecting Real Risk

Common causes:

- **Sink too broad:** treating every argument of cursor.execute as a SQL statement, including bound tuples.
- **Source too broad:** tainting the entire request object or every string in a file.
- **Unrecognized sanitizer:** context-appropriate protection exists, but the rule has not modeled it.
- **Infeasible branch:** source is only assigned in branch A while sink only runs in a mutually exclusive branch.
- **Call-site or field conflation:** tainted data from a different call/field is merged with the output actually used.
- **Unreachable at runtime:** API/handler cannot receive data along the path assumed by static analysis.

Remediation: preserve the **trace**, provide concrete evidence showing which point is infeasible, add matching negative cases to regression tests, and narrow patterns/sanitizers carefully.

### 9.2. False Negatives: Real Vulnerabilities Where the Rule Stays Silent

Causes:

- Missing inputs from **request.form**, JSON body, message queues, or files.
- Missing sinks such as **ORM raw queries**, custom helpers, shell wrappers, or alternative HTML sinks.
- Failing to track **collection mutations**, aliases, callbacks, or interfile flows.
- Overly broad sanitizer/barrier models falsely marking data safe.
- File/language filters, rule configs, or scan scope excluding relevant code.
- Engine hitting timeout/memory limits, database build failures, or partial analysis.

Remediation: create a **minimal reproducible positive test**, locate where the flow breaks, update source, sink, or model, re-run the test suite, and measure false-positive impact.

### 9.3. Never Treat an Empty Report as an Absolute PASS

A report with zero findings is only meaningful when you know:

- Which rules were enabled and at what version.
- Which code, branch, and commit were scanned.
- Whether the engine supports the target language and flows.
- Whether any parse errors, timeouts, skips, or database build failures occurred.
- Whether the rule's positive/negative tests pass.
- Which vulnerability classes lie **outside the rule's scope**.

If the tool failed to run cleanly or coverage is insufficient, the proper status is **INCOMPLETE**, not **SECURE**.

## 10. Triage Workflow When Receiving a Taint Finding

A Semgrep or CodeQL alert should be treated as a **statically evidenced hypothesis**:

1. **Identify:** record rule/query ID, commit, file, line, engine, language, and severity.
2. **Verify source:** does data truly come from an external or untrusted actor under the threat model?
3. **Read propagation:** trace assignments, transforms, helpers, fields, and call sites; spot conflated or missing steps.
4. **Verify sink:** pinpoint the exact **argument/context** posing risk; does the library API behave as modeled?
5. **Check sanitizers/barriers:** inspect implementation, context match, and position along the path.
6. **Check reachability:** branch conditions, permissions, application state, feature flags, and preconditions.
7. **Controlled reproduction:** use unit/integration tests or authorized staging with dummy data; stay in scope.
8. **Classify and remediate:** true positive, false positive, needs investigation, not applicable, or justified accepted risk.
9. **Add regression test:** ensure previously confirmed alerts or false positives do not regress after rule edits.
10. **Cross-verify:** re-run SAST and appropriate dynamic tests to confirm behavior.

### Short Analysis Example

**Finding:** source from **request.args.get("name")**, sink is **sql** expression in **cursor.execute(sql)**.

**Checks:** does cursor execute a query string or merely log it? Is sql bound by the driver? Does the source pass through a helper that completely replaces structure? Does any branch prevent reaching the sink?

**Possible conclusions:** if the source is concatenated into actual SQL, confirm the risk and switch to parameter binding. If the source only resides in the bound tuple, check whether the rule selected the wrong sink argument. If wrapper implementation is missing and cannot be verified, keep status as **needs investigation**.

## 11. Combining DAST to Verify SAST Results

**SAST** flags suspicious data flows right at pull requests. **DAST** interacts with the running application and adds evidence: whether the endpoint actually exists, authentication state, request/response behavior, deployment config, and live handling.

For SQL injection alerts, QA/security can prioritize **isolated staging integration tests** with test data and accounts to verify query handling; OWASP ZAP can assist in evaluating HTTP APIs within authorized scope. Never assume a clean ZAP scan proves code has no SQL injection.

In environments with sensitive systems, use well-designed test cases against targeted endpoints and dummy data. **You do not need to run exploit payloads against production** to conclude that string-concatenated SQL construction is unsafe.

| Outcome | Meaning |
|---|---|
| SAST alerts, runtime test reproduces unexpected behavior | Strong evidence to confirm and fix |
| SAST alerts, runtime test does not reproduce | Inspect branches, state, roles, input; not automatically a false positive |
| SAST silent, DAST/test finds flaw | Review sources/sinks/models/coverage; add regression test |
| Neither alerts | No flaw evidence within checked scope; does not prove absolute security |
| Tool error or incomplete scan | INCOMPLETE; resolve before using results as a gate |

DAST does not replace rule analysis: automated scanners can miss authenticated endpoints, multi-step flows, rare conditions, or undiscovered APIs.

## 12. Integrating Rules into CI/CD with Verifiable Quality

An ideal workflow tests the rule itself **before** using it to block pull requests.

~~~mermaid
flowchart TD
    A["Rule + test case changes"] --> B["Validate YAML/syntax"]
    B --> C["Semgrep --test: positive & negative"]
    C --> D{"Rule tests PASS?"}
    D -- "No" --> E["Fix rule or test, explain root cause"]
    E --> A
    D -- "Yes" --> F["Scan PR code: Semgrep/CodeQL"]
    F --> G["Triage alerts and assess impact"]
    G --> H{"Exceeds policy threshold?"}
    H -- "Yes" --> I["Fix code, add regression test"]
    I --> F
    H -- "No" --> J["Deploy isolated staging"]
    J --> K["DAST/ZAP + targeted behavioral tests"]
    K --> L["Record findings, coverage, and evidence"]
    L --> M["Release quality gate"]
~~~

### 12.1. Three Verification Layers in the Pipeline

| Stage | Check | Pass Condition |
|---|---|---|
| **Rule PR** | Validate rule + test fixtures | Valid YAML, positive/negative cases pass, no unexpected regressions |
| **Application PR** | Semgrep/CodeQL on current commit | Scanner completes, findings handled per policy thresholds |
| **Staging/release** | Unit/integration tests, authorized ZAP/DAST | In scope, authenticated session, no critical authz/input tests failing |

Example rule check and report export:

~~~bash
semgrep --validate --config rules/tainted-sql-query.yml
semgrep --test rules/
semgrep scan --config rules/ --json \
  --output semgrep-results.json .
~~~

In CI, **exit codes** and failure conditions must be configured per policy. Export flags only write artifacts; never infer a job passed merely because a JSON file exists. Also record Semgrep version, engine, commit, and files actually analyzed.

With **CodeQL**, verify database extraction/build and query packs succeed; store alerts with source–sink paths for review. Custom queries require matching tests, and QL APIs used must be verified compatible with the language/standard libraries version.

### 12.2. Phased Rule Rollout

1. **Test on a small sample set:** inspect true positives and false positives.
2. **Pilot on a real repository:** observe alert volume and classify representative cases.
3. **Tune patterns/models:** narrow overly broad sources/sinks and add evidenced coverage.
4. **Run in warning mode:** gather developer feedback before blocking all PRs.
5. **Gate on new, high-confidence, high-impact findings:** enforce clear exception rules with owner and expiration.
6. **Measure periodically:** rate of verified findings, false positives, escaped bugs, and triage time.

A rule generating massive unactionable noise can degrade security effectiveness even if it looks like it "catches lots of dangerous code."

## 13. Practice: Designing a New Rule Yourself

### Exercise A — DOM XSS

You are reviewing an SPA containing:

~~~javascript
const query = new URLSearchParams(location.search);
const name = query.get("name");
const cleanName = name ? name.trim() : "";
document.querySelector("#welcome").innerHTML = cleanName;
~~~

Identify:

- **Source:** URL-controlled query parameter.
- **Propagation:** from name through trim to cleanName.
- **Sink:** value assigned to innerHTML.
- **Sanitizer:** no proven HTML-safe handling yet.
- **Fix:** if displaying plain text only, use **textContent** instead of innerHTML.
- **Negative test:** assign a constant literal, or use textContent for URL-derived data.

Do not treat **trim** as a sanitizer just because whitespace was "cleaned."

### Exercise B — Custom SQL Wrapper

A project uses an internal helper:

~~~python
from flask import request

def run_query(cursor, sql, params=None):
    if params is None:
        return cursor.execute(sql)
    return cursor.execute(sql, params)

def list_users(cursor):
    q = request.args.get("name", "")
    statement = "SELECT * FROM users WHERE name = '" + q + "'"
    return run_query(cursor, statement)
~~~

Answer:

1. What are the real source and sink?
2. If a rule only looks for **cursor.execute** within the same function, can it trace from **list_users** through **run_query**?
3. What model/engine/interprocedural tests are needed?
4. If **run_query** is called with a SQL literal and valid params, should the same finding fire?

**Hint:** source is the request query; sink is at **cursor.execute(sql)**; flow passes through the **sql** parameter of the helper. Scanner results depend on interprocedural tracking, driver models, and rule logic. Do not turn the helper into a "sanitizer" just because it has a params-binding branch; the params=None branch still executes raw string statements.

### Exercise C — Collections and Fields

~~~python
def collect_names(req):
    record = {
        "trusted_label": "List",
        "submitted_label": req.args.get("label", "")
    }
    return record

def render(record):
    return "<h2>" + record["submitted_label"] + "</h2>"
~~~

Question: if a model conflates all object fields, where could the rule falsely alert? If it tracks only **trusted_label** and misses **submitted_label**, what could it miss?

**Hint:** **field-sensitive** analysis is needed to know which key is actually read; if render uses submitted_label, untrusted data reaches HTML and needs context-appropriate output encoding.

### Exercise Evaluation Criteria

A strong solution has a **clear threat model**, exact source/sink definitions by expression and API, only evidenced sanitizers, documented paths, positive and negative cases, tool limitation analysis, and authorized runtime testing proposals. Listing dangerous APIs without identifying sources and propagation is not a complete taint rule design.

## 14. Pitfalls to Avoid

| Claim | Accurate Understanding |
|---|---|
| "Any call to execute/eval is definitely a vulnerability." | Must know where data originates and which argument/context receives it. |
| "Taint means input already holds a malicious payload." | Taint indicates data may be untrusted, not proof of an attack. |
| "All user input needs one universal sanitizer." | Protection depends on sink: SQL, HTML, paths, and shells require different controls. |
| "Length check, strip, or Base64 encoding makes data clean." | Those operations rarely eliminate the risk of the target sink. |
| "One Semgrep taint rule scans every function/file." | Depends on engine, edition, language, rule, and propagation models. |
| "A CodeQL path means an exploitable vulnerability." | A path is a model-level flow; conditions and runtime behavior must be verified. |
| "No alerts means secure." | Sources, sinks, scanned files, libraries, or coverage may be missing. |
| "Reduce false positives by adding every helper as a sanitizer." | Overbroad sanitizers can cause severe false negatives. |
| "Testing a single buggy case is enough." | Need negative cases, source/sink variants, and regression tests. |
| "DAST didn't find it, so the SAST rule is wrong." | DAST may not reach the right branch, role, or prerequisite state. |

## 15. Self-Check Questions

**Question 1.** What are the source, propagation, and sink of the chain **request.args.get → strip → SQL string → cursor.execute**?

**Answer:** Source is the request value; propagation includes assignment, strip, and string concatenation; sink is the SQL statement argument passed to execute. **strip does not make SQL safe.**

**Question 2.** Why should a SQL injection taint rule treat only the **$SQL** expression in execute as the sink?

**Answer:** Because the tuple/dictionary used to bind parameters can safely hold user data. Treating every argument as a SQL string causes false alerts.

**Question 3.** Can **escape_html_text** be used as a sanitizer for a SQL rule?

**Answer:** **No.** Escaping HTML text does not ensure safety for SQL. Context-appropriate controls, typically parameter binding, are required.

**Question 4.** An alert only shows the helper containing SQL and does not show which caller passes request input to it. What should you do?

**Answer:** Inspect call sites, parameters, and flow models; if interprocedural tracking is unavailable or library code is missing, mark **needs investigation/coverage gap**, rather than claiming a verified flaw.

**Question 5.** A rule emits false positives on literal queries and bound tuples. What should you inspect first?

**Answer:** Check whether the rule pins the sink to the statement argument and whether taint is leaking onto literals from other arguments. Add negative tests before tuning.

**Question 6.** What conditions must be checked before promoting a new rule into CI/CD as a quality gate?

**Answer:** Validate rule, pass positive and negative tests, confirm scan completion, triage on real data, set thresholds and accountable exceptions, and monitor coverage and false positives.

## References

- [Semgrep — Taint analysis overview](https://docs.semgrep.dev/writing-rules/data-flow/taint-mode/overview) — mode: taint, pattern-sources, pattern-sinks, sanitizers, propagators, and engine limits.
- [Semgrep — Test rules](https://docs.semgrep.dev/writing-rules/testing-rules) — ruleid/ok comments, rule validation, and running semgrep --test.
- [Semgrep — Rule syntax](https://semgrep.dev/docs/writing-rules/rule-syntax) — YAML structure and pattern/metavariables.
- [CodeQL — About data flow analysis](https://codeql.github.com/docs/writing-codeql-queries/about-data-flow-analysis/) — data flow, taint tracking, and flow models.
- [CodeQL — Creating path queries](https://codeql.github.com/docs/writing-codeql-queries/creating-path-queries/) — @kind path-problem, isSource/isSink, and PathGraph/flowPath.
- [CodeQL — Data flow cheat sheet for JavaScript](https://codeql.github.com/docs/codeql-language-guides/data-flow-cheat-sheet-for-javascript/) — TaintTracking::Global and flow query patterns.
- [CodeQL — Using flow state for precise data flow analysis](https://codeql.github.com/docs/codeql-language-guides/using-flow-labels-for-precise-data-flow-analysis/) — modeling data state and barriers.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — verifying risks on web applications.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — DAST and authorized application behavior testing.

**Key takeaway:** A taint rule is valuable when it accurately models **which input is untrusted**, **how its influence propagates**, and **which argument/context becomes dangerous**. Recognize only sanitizers proven appropriate; always maintain positive and negative tests. Combine Semgrep/CodeQL evidence with runtime checks via ZAP or integration tests to triage findings and continuously improve CI/CD quality.
