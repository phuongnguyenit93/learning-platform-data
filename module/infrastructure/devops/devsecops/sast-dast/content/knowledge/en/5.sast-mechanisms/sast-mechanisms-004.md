# Data-Flow Analysis and Untrusted Data Propagation

## 1. The Problem SAST Must Solve: Where Does Data Go?

Consider a user-search endpoint receiving an `email` parameter from an HTTP request. One function reads the parameter, the next trims whitespace, another builds a query string, and finally the query is sent to the database. Each function looked at in isolation may appear simple. The risk only becomes clear when connecting the steps into a **data path**.

In static security analysis **SAST (Static Application Security Testing)**, **data-flow analysis** techniques track how a value is created, assigned, passed through expressions and function calls, and ultimately used. **Taint analysis** is a security-oriented form of data-flow analysis: labeling data from an *untrusted source* and determining whether that data reaches a sensitive location (*sink*) without passing through an appropriate safeguard.

This is core material in the **SAST Mechanisms** chapter of the **DEVSECOPS_SAST_DAST** module. The module helps distinguish SAST from **DAST (Dynamic Application Security Testing)**, choose approaches for finding flaws in source code and running apps, read results, verify false alerts, and integrate **Semgrep, CodeQL, and ZAP** into CI/CD. This lesson dives into SAST internals so learners understand *why a rule generates an alert* and *why some paths are not found by the tool*.

### Learning Objectives

After this lesson, learners can:

1. Explain the concepts **source**, **sink**, **propagator**, **sanitizer**, **validator**, and **taint path**.
2. Track untrusted data through variables, strings, conditional branches, and multiple functions.
3. Distinguish syntactic pattern analysis from data-flow analysis and understand the roles of AST, CFG, and function calls.
4. Determine when data has been handled safely **for a specific context**, rather than treating any function named “sanitize” as sufficient.
5. Read findings containing `source → sink` paths, verify results, and classify false positives/false negatives with evidence.
6. Draft a simple taint rule in Semgrep and understand how to use CodeQL for deeper analysis.

## 2. Two Similar-Looking Examples with Different Risks

Suppose a Python application uses the SQLite driver API. The first snippet is an **unsafe** example, omitting connection setup, error handling, and authentication:

```python
from flask import request

def find_user_unsafe(db):
    email = request.args.get("email", "")
    normalized = email.strip()
    sql = f"SELECT id FROM users WHERE email = '{normalized}'"
    return db.execute(sql).fetchall()
```

`email` comes from the client; `strip()` removes leading/trailing whitespace without making the value a safe SQL component; f-string interpolation `f"...{normalized}..."` places data into **SQL command syntax**. This is a path carrying **SQL injection** risk.

The second snippet keeps input as data, separate from statement syntax:

```python
def find_user_safe(db):
    email = request.args.get("email", "").strip()
    return db.execute(
        "SELECT id FROM users WHERE email = ?",
        (email,),
    ).fetchall()
```

With SQLite, `?` is the placeholder and the second argument holds the bound value. Other drivers may use different placeholders. Note that **parameterizing values** does not automatically handle dynamic table/column names; dynamically selected SQL identifiers require an allowlist and suitable API.

Both examples share the **source** `request.args.get("email")` and the intended search behavior, yet differ in how data enters the **sink** `db.execute(...)`. Tools capable of taint analysis attempt to distinguish **untrusted values assembled into a statement** from **values passed as parameters**.

## 3. Components of a Taint Model

| Concept | Meaning | Example |
|---|---|---|
| **Source** | Origin of data that the security model treats as untrusted. | HTTP parameters, JSON body, cookies, headers, queue messages, uploaded files. |
| **Taint label** | Label indicating data has an origin or property requiring control. | `USER_INPUT`, `SECRET`, `UNTRUSTED_URL` in a rule model. |
| **Propagator** | Operation/call transferring the taint label from input value to output. | Assignment, string concatenation, formatting, return from `normalize()`. |
| **Sink** | Usage point where untrusted data can cause trouble if handled improperly. | Dynamic SQL queries, shell execution, internal URL construction, HTML rendering. |
| **Sanitizer / barrier** | Mechanism the model treats as handling or blocking dangerous data flow for **a specific sink/context**. | Parameterized SQL, context-appropriate HTML output encoding, strict allowlist. |
| **Validator** | Checks whether data meets expected conditions. | Accepting only `asc`/`desc` in a sort option. |
| **Taint path / trace** | Sequence of steps explaining how data moves from source to sink. | `request → variable → helper() → SQL string → execute()`. |

The word **“untrusted”** does not mean the input definitely contains malicious code; it is a label indicating **we cannot rely on this source to assume safety**. A valid email address is still untrusted data when it comes from the client.

Similarly, **“sink”** does not mean an inherently bad API. `db.execute()`, `subprocess.run()`, or template rendering functions are normal tools. Risk depends on **passed data, how the API is invoked, and context**.

### 3.1. Basic Representation

```mermaid
flowchart LR
    S["Source: HTTP email"] --> A["Variable email"]
    A --> B["strip() / normalization"]
    B --> C["Concatenation into SQL string"]
    C --> K["Sink: db.execute(sql)"]
    K --> R["Finding: suspicious taint path"]
```

A static analyzer usually starts from a set of **sources**, propagates labels through known operations, and creates a finding when a label reaches a corresponding **sink** without passing a modeled safety mechanism.

## 4. How Does Syntactic Analysis Differ from Data-Flow Analysis?

### 4.1. Pattern Matching Alone

A simple rule can search for `eval(...)` calls or `subprocess.run(..., shell=True)`. This check is useful because it is fast and can immediately pinpoint dangerous code locations.

However, suppose input is read in function A, passed through B, and finally used in C. A rule only looking for `request.args` near `db.execute` can miss distant paths; conversely, it may false-alert if the query used at the sink is already parameterized.

### 4.2. AST: Understanding Code Structure

An **Abstract Syntax Tree (AST)** describes syntactic structure instead of pure text search. Example:

```python
sql = "SELECT id FROM users WHERE email = '" + email + "'"
```

The AST represents the assignment, string addition, `email` variable, and literals. The analyzer can recognize concatenation even if the developer changes whitespace or line breaks.

AST is an important foundation, yet **cannot by itself resolve** data paths across multiple branches and functions.

### 4.3. CFG: Possible Execution Paths

A **Control Flow Graph (CFG)** represents possible execution order: `if/else` branches, loops, `return`, `throw`, and exception handling. The CFG shows which assignments can occur before a given use.

```python
def search(db, raw, use_unsafe_path):
    if use_unsafe_path:
        query = "SELECT id FROM users WHERE email = '" + raw + "'"
    else:
        query = "SELECT id FROM users WHERE active = 1"
    return db.execute(query).fetchall()
```

One branch builds a SQL query from untrusted data; the other builds a fixed SQL string. If the tool cannot prove the dangerous branch cannot execute, it may treat `query` at the merge point as **potentially tainted**.

### 4.4. Data Flow: Where Values Come From

Data-flow analysis interprets how a variable's value at each location arises from assignments and expressions. When two branches merge, the model must combine information from multiple paths (called **join/merge**).

Minimal description:

```text
IN[n]  = taint info able to reach node n
OUT[n] = transfer(n, IN[n])

IN[n]  = merge OUT[p] of predecessor nodes p
         (per model's join rules)
```

This is a conceptual view, **not the complete algorithm of Semgrep or CodeQL**. Real implementations involve aliasing, objects, exceptions, side effects, context sensitivity, and tool limits.

### 4.5. Call Graph and Multi-Function Analysis

A **call graph** expresses function call relationships so the tool connects data entering parameters, return values, object fields, or subsequent calls. An **interprocedural** analysis can trace from a source in a controller function through helpers to a sink in the data-access layer.

Not every tool, rule, or version supports the same level of analysis **across functions, across files, or across services**. A transmission path over HTTP/message brokers to another program is especially difficult to reconstruct fully by scanning a single repository.

## 5. Untrusted Data Propagation Across Functions

The following example intentionally places source and sink apart:

```python
from flask import request

def read_email():
    return request.args.get("email", "")

def normalize_email(email):
    return email.strip().lower()

def make_sql(email):
    return f"SELECT id FROM users WHERE email = '{email}'"

def find_users(db):
    raw = read_email()
    cleaned = normalize_email(raw)
    statement = make_sql(cleaned)
    return db.execute(statement).fetchall()
```

Even though the variable passed through `normalize_email()`, the untrusted label **must be retained** if the function only runs `strip()` and `lower()`. Trace diagram:

```mermaid
flowchart TD
    A["read_email(): request.args.get"] --> B["raw"]
    B --> C["normalize_email(raw)"]
    C --> D["cleaned: still untrusted"]
    D --> E["make_sql(cleaned)"]
    E --> F["statement: SQL containing input"]
    F --> G["db.execute(statement)"]
```

A reasonable finding helps the developer trace **why `statement` depends on the request**, rather than only pointing to the `execute()` line. Some tools report detailed paths; others only provide source, sink, or approximate steps.

### 5.1. Direct and Indirect Propagation

| Propagation kind | Example | Notes |
|---|---|---|
| Variable assignment | `b = a` | `b` usually inherits taint from `a`. |
| String concatenation | `s = "prefix:" + a` | Resulting string is usually tainted. |
| Formatting | `s = f"hello {a}"` | Value of `a` affects contents of `s`. |
| Function return | `b = normalize(a)` | Requires model or function body to know if it propagates. |
| Containers | `items.append(a)`; `b = items[0]` | Depends on element/alias tracking and collection operations. |
| Object attributes | `obj.email = a`; read `obj.email` | Depends on field and alias analysis. |
| Callbacks/lambdas | Passing input into a callback processed elsewhere | Often harder when calls are dynamic or framework-triggered. |
| Stored and read back | Request → database → worker → sink | This is **stored flow**; often requires multiple models or components. |

When a transformation **does not eliminate the potential danger at the sink**, data should not be treated as safe just because it was “processed”.

### 5.2. Data Flow and Control Flow Are Not Identical

Consider:

```python
if user_input == "admin":
    role = "admin"
else:
    role = "viewer"
```

The `role` variable is not assigned directly from `user_input`, yet branch selection depends on input. This is **indirect information flow via control (implicit/control-flow dependency)**. Many standard taint analyzers focus on *explicit data flow* and may not consider `role` tainted in the same way.

For authorization logic, inspect **decision rules and trusted identity data**, without inferring that zero taint-scan findings means authorization is correct.

## 6. Source: Accurately Identifying Trust Boundaries

A source need not be an HTML form. Untrusted data can enter the application across many boundaries:

| Source category | Examples | Questions to ask |
|---|---|---|
| HTTP | Query parameters, path variables, JSON body, headers, cookies | Can the client modify this value? |
| Uploads/files | Filenames, metadata, JSON/CSV/XML content | Are format, permissions, and size bounded? |
| Queues/events | Events from external systems or other services | Who sends it? Are there auth/signatures and schemas? |
| Database/cache | Content previously written from user or partner sources | Is “stored” data truly trustworthy for the new sink? |
| Environment/config | Environment variables, config files, secret stores | What is the origin and write access? Label might be secret rather than malicious input. |
| Third-party APIs | URLs, webhooks, response data from partners | What is the contract and trust level for data fields? |

Taint is **an analysis policy**. A SQL injection rule may treat `request.args.get(...)` as a source and `cursor.execute(query)` as a sink. A **secret-leak** rule uses secrets/configs as sources and logs/HTTP responses as sinks. No single source–sink list applies identically to every problem.

If a developer defines a wrapper function:

```python
def user_parameter(name):
    return request.args.get(name, "")
```

a rule matching only `request.args.get(...)` may need interprocedural tracking through `user_parameter` or a source model for the wrapper. This is a common cause of **false negatives** when analysis scope is limited.

## 7. Sink: Risk Level Depends on Context

Examples of sink categories:

| Sink | What untrusted data can cause | Typical appropriate safeguard |
|---|---|---|
| Dynamic SQL: `execute(sql)` | SQL injection when input shapes command syntax. | Parameterized queries for values; allowlists for dynamic identifiers. |
| OS commands | Command injection when input becomes part of shell syntax. | Avoid shell when unneeded; pass argument arrays and control executable/args by context. |
| HTML/DOM | XSS when output is interpreted as unintended HTML/JS. | **Context-appropriate** output encoding and safe rendering APIs. |
| Server-side HTTP URLs | SSRF when client dictates network target/host. | Destination allowlists, DNS/redirect controls, network egress policies. |
| File paths | Path traversal or out-of-scope resource access. | Canonicalize, confine to root, check symlinks and file permissions. |
| Logs with client data | Log injection or sensitive data exposure. | Structured logging, redact sensitive data, bound length and format. |
| Responses/logs for secrets | Exposing secrets/API keys or sensitive data. | Data classification and avoiding output outside authorized zones. |

**Do not evaluate sinks by API name alone.** For example, `cursor.execute("SELECT ... WHERE id = ?", (user_id,))` is a parameterized call; `cursor.execute(f"... {user_id} ...")` carries a different risk. A rule flagging every `execute()` as dangerous creates excessive noise.

## 8. Sanitizers, Validators, and the Boundary of “Safe”

### 8.1. A Sanitizer Handles the Exact Context

A sanitizer/barrier in a model can render input harmless **for the evaluated sink**. For instance, bind parameters protect when passing **values** into a SQL query; HTML escaping can be appropriate when placing text into **HTML content**; an enum allowlist can be appropriate for a chosen `ORDER BY` clause.

Conversely, these operations **are not by themselves sufficient** to solve SQL injection:

```python
email = request.args.get("email", "")
email = email.strip().lower()        # Normalization only
email = email.replace("'", "")      # Manual character filtering, does not guarantee SQL safety
sql = f"SELECT id FROM users WHERE email = '{email}'"
```

Filtering a few dangerous characters often misses variants, encodings, or contextual parsing rules. When available, use APIs that **separate command structure from data**.

### 8.2. Validators Do Not Necessarily Remove Taint

Validation can be very useful: bounding length, data type, value domain, or allowlists. However, an analyzer can only treat a validator as a barrier if **the rules and check conditions are strict enough** for the sink.

For instance, dynamic sorting can use an allowlist:

```python
allowed_sort_columns = {
    "created": "created_at",
    "name": "display_name",
}
requested_sort = request.args.get("sort", "created")
sort_column = allowed_sort_columns.get(requested_sort, "created_at")
sql = f"SELECT id, display_name FROM users ORDER BY {sort_column}"
```

`sort_column` only receives one of the **server-owned SQL identifier constants**, so this pattern differs from directly interpolating `requested_sort`. Other filter values in the SQL query must still use bind parameters when needed. Complex validators or custom helpers may not be recognized by the analyzer, leading to false alerts needing review.

### 8.3. Protection for One Sink Does Not Protect All Sinks

Suppose `html.escape(text, quote=True)` is used properly to insert a string into HTML body text. That output **is not automatically safe** when concatenated directly into JavaScript, CSS, URLs, or other contexts. Nor can `html.escape()` replace parameterized SQL.

Similarly, merely checking that input is an HTTPS URL is insufficient to prevent SSRF if the server can reach internal endpoints, follow redirects to forbidden targets, or resolve to internal IPs after DNS resolution.

A good taint model distinguishes source/taint kinds, sink kinds, and **corresponding protections**, rather than having a single “sanitized” label for every context.

## 9. Tracking Taint Across Branches and Stored Data

### 9.1. Safe Branch and Unsafe Branch

```python
def query_user(db, email, use_safe_query):
    if use_safe_query:
        return db.execute(
            "SELECT id FROM users WHERE email = ?",
            (email,),
        ).fetchall()

    sql = f"SELECT id FROM users WHERE email = '{email}'"
    return db.execute(sql).fetchall()
```

If one branch uses a parameterized query while the other builds dynamic SQL, **the whole function is not necessarily safe**. The scanner or reviewer must check whether the second branch is reachable under deployment conditions. Even if `use_safe_query` is always `True` in one specific configuration, the dangerous code still exists in the codebase and needs evaluation.

### 9.2. Stored Data Can Still Be Untrusted

For instance, a user submits a description, the app saves it to the database, and then an admin dashboard reads the description and inserts it directly into `innerHTML` without context-appropriate escaping/sanitization. The vulnerability can be **stored XSS**.

```text
HTTP input -> database (stored text) -> queried on another screen
   -> unguarded HTML/DOM render -> sink
```

In large codebases, static analysis may have to connect multiple files, languages, services, and stored data handling. Some scanners do not model this entire path; having no finding does not prove it is safe.

### 9.3. Aliases and Complex Transformations

```python
payload = {"email": request.args.get("email", "")}
same_reference = payload
value = same_reference["email"]
```

Here `payload` and `same_reference` refer to the same dictionary. The tool needs to understand aliases and element access to trace `request.args` to `value`.

The ability to track aliases, containers, object attributes, encoding/decoding transforms, callbacks, or reflection depends on the engine and rules. Some tools prioritize coverage (accepting more false positives), while others prioritize precision or performance (accepting missed complex paths).

## 10. How Is a Taint Finding Generated?

The processing chain can be pictured as:

```mermaid
flowchart TD
    A["Read source code / build program representation"] --> B["Identify sources per rule/query"]
    B --> C["Propagate labels through expressions and functions"]
    C --> D{"Reaches modeled sink?"}
    D -- "No" --> N["No finding on this path"]
    D -- "Yes" --> E{"Valid barrier per model?"}
    E -- "Yes" --> S["Path considered safe per model"]
    E -- "No or unrecognized" --> F["Create finding + path/evidence"]
    F --> G["Reviewer verifies real context"]
```

Key points:

- Rules **define scope**: source types, sink types, propagators/barriers, languages, and frameworks.
- Tools use static representations to estimate paths; a taint path may be **possible in the model** yet never happen in a specific deployment.
- If sources/sinks or wrappers are unmodeled, the tool may **produce no finding** even when a real bug exists.
- If a sanitizer is written correctly but unrecognized by the rule, the tool may trigger a **false positive**.
- `High` or `Warning` severity assigned by a rule does not by itself prove real-world exploitability.

### 10.1. Reading a Trace Step by Step

When a report displays a path, the reviewer should examine:

1. **What is the actual source?** Can clients/partners influence the input? Are there prior controls?
2. **Which value is propagating?** Raw string, normalized path, URL, or a constant from an allowlist?
3. **Is each propagation step plausible?** Did any step turn the value into a safe constant, bind parameter, or infeasible branch?
4. **How is the sink handling it?** Is the first argument to `execute()` dynamic SQL or fixed SQL? Are other parts tainted?
5. **Is the path reachable at runtime?** Is the endpoint deployed, routed, or gated by permissions or feature flags?
6. **Is there enough evidence to fix?** Can a root-cause fix and suitable regression test be proposed?

## 11. Semgrep Practice: Modeling Sources, Sinks, and Propagation

**Semgrep** is one SAST option for running rules on source code. With `mode: taint`, a rule can describe sources and sinks; the engine tracks supported propagations. Treat the following rule as a **minimal learning example** for Python/Flask, not a complete production ruleset:

```yaml
rules:
  - id: demo.flask-query-to-sql
    languages: [python]
    severity: WARNING
    mode: taint
    message: "Data from HTTP request may enter SQL query string."
    pattern-sources:
      - pattern: request.args.get(...)
      - pattern: request.args[...]
    pattern-sinks:
      - patterns:
          - pattern: $CURSOR.execute($QUERY, ...)
          - focus-metavariable: $QUERY
```

**How to read the rule:**

- The two `pattern-sources` describe ways to obtain query parameters.
- `$CURSOR.execute($QUERY, ...)` matches `execute` calls taking the statement in the first argument.
- `focus-metavariable: $QUERY` makes taint checking focus on the query expression, **avoiding equating bound parameter values in other arguments with dynamic SQL**.
- `severity: WARNING` is the level assigned to this rule, not verified impact severity.

Note: the example only matches API names by pattern. It may miss `request.form`, `request.json`, custom wrappers, other ORM APIs, or drivers with different signatures. It also does not model specific barriers or transforms. Actual precision/coverage depends on Semgrep version and app structure; test with suitable positive/negative cases before using as a CI gate.

If saving the sample rule above as `rules/sql-taint.yml` in a **team-managed** test project, you can run:

```bash
# Illustrative command; requires Semgrep CLI installed and valid YAML rule saved.
semgrep scan --config rules/sql-taint.yml .

# Save machine-readable output for review and artifact archiving.
semgrep scan --config rules/sql-taint.yml \
  --json --output semgrep-results.json .
```

The path `rules/sql-taint.yml` is **hypothetical for the lab environment**. This lesson does not create that file in the repository. Pin tool versions, confirm rules work with your framework, and save results alongside the commit SHA.

### 11.1. Testing Rules with Positive and Negative Cases

A small test suite for a rule should include at least:

| Case | Sample structure | Expectation |
|---|---|---|
| Direct positive | `db.execute(f"...{request.args.get('x')}...")` | Alerts if pattern is recognized by parser/engine. |
| Helper positive | Request → `strip()` → `make_sql()` → `execute()` | Alerts if analysis supports this path. |
| Parameterized SQL negative | `db.execute("... WHERE x = ?", (user_input,))` | Does not alert on fixed SQL portion; verify with actual rule. |
| Allowlist negative | `ORDER BY` from a controlled constant set | Does not alert if model recognizes safety. |
| No-HTTP-source negative | `db.execute("SELECT 1")` | Does not alert under this rule. |

If safe negatives alert, inspect the **trace and sink definition** before adding sanitizers. If positives do not alert, check source/sink matching, interprocedural analysis scope, and actual API types.

### 11.2. Avoiding Broad Alert Suppression

For example, a parameterized query is used yet the tool still alerts because the rule sets the sink to `execute(...)` without distinguishing arguments. The first improvement is to **fix the rule/model** to select the exact query argument, or add a verified model.

Suppress individual cases only with contextual justification, recording owner, reason, and review expiration. Disabling an entire rule for one false positive causes other dangerous paths to be missed.

## 12. CodeQL: Path Analysis and Semantic Queries

**CodeQL** represents code as a queryable database. Security queries use information on program structure, function calls, and data-flow models to identify suspicious paths. For path-supporting queries, results can be represented as **path-problem** in SARIF reports so reviewers can follow steps between source and sink.

Key concepts when using CodeQL:

- **Local data flow:** data flow within a local scope, generally simpler and faster to analyze.
- **Global data flow:** tracks further across function calls or program structures depending on language/model.
- **Taint tracking:** accounts for transformations where the result continues to carry untrusted origin, even when two values are no longer “equal” in content.
- **Additional flow steps / barriers:** supplemental models for frameworks, libraries, internal helpers, and taint-cutting points.

General CLI workflow for a Python project:

```bash
# Create analysis database from Python source in current directory.
codeql database create codeql-db \
  --language=python --source-root=.

# Run built-in query suite and export SARIF results.
codeql database analyze codeql-db codeql/python-queries \
  --format=sarif-latest --output=codeql-results.sarif
```

Query pack/suite names, data models, and extension syntax can vary across CodeQL versions and installations; use packs matching your language, dependencies, and build process. For compiled languages, database creation usually needs to capture the build properly.

**What to inspect in reports:** query ID, issue kind, source/sink locations, path steps (if provided by query), sanitizer status, and code around the sink. A SARIF finding with only a flaw location and no path should not be interpreted as the tool having proven all propagation steps.

### 12.1. When Do You Need Models for Internal Frameworks?

Suppose a project has:

```python
def get_untrusted_query(name):
    return custom_request_context.query(name)
```

If the internal library/framework is not yet recognized by models, the tool may not treat this result as a source. Maintainers can write models/extensions supported by their CodeQL or Semgrep version, add rules/queries for this wrapper, and verify with test examples.

Modeling needs **testing**, because over-broadening a source or sink can spike false alerts, while an overly narrow model can hide real paths.

## 13. Distinguishing True Positive, False Positive, and Insufficient Data

| Situation | Potentially appropriate classification | What to verify |
|---|---|---|
| Rule reports taint entering SQL, yet value is actually used as bind parameter | **False positive** if flaw source is properly protected at sink | Actual signature, argument position, driver, and executed code. |
| Rule reports dynamic SQL from HTTP, endpoint actually calls this path | **Valid finding needing remediation** | Is parameterization, allowlist, or another safe mechanism present? |
| No finding even though input passes through helper to `execute(f"...")` | Possible **false negative** | Whether source wrapper, interprocedural analysis, sink/model match. |
| Code in branch behind feature flag disabled on staging | **Assess reachability**, do not dismiss immediately | Can the flag be enabled in other environments or the future? |
| Scanner failed to analyze a library/source | **Uncovered** | Did tool report extractor errors, parse errors, unsupported language? |
| Input checked with `isalpha()` before entering a sink | **Evaluate in context** | Which dangerous data types does this condition actually block? |

During triage, avoid two shortcuts:

1. **“There is a validate function, so it is safe.”** Inspect what the function checks and what the sink requires.
2. **“Could not reproduce with ZAP, so SAST is wrong.”** DAST might not have reached the endpoint, been blocked by WAF, lacked a login session, or not generated suitable inputs; reconcile exact scope.

### 13.1. Sample Triage Record

A verifiable report should record:

```text
Finding ID: demo.flask-query-to-sql
Commit/build: <commit-hash>
Source: request.args.get("email") in handler
Path: handler -> normalize_email -> make_sql -> db.execute
Sink: SQL query argument in db.execute
Known guardrails: strip/lower only, no parameterization
Runtime reachability: endpoint belongs to route accessible in staging
Remaining scope gaps: access permissions and data impact need verification
Remediation: use parameterized query, add regression test
Post-fix verification: rerun SAST and authorized API test cases
```

An evidence-backed review avoids blindly copying scanner-assigned severity without understanding root causes.

## 14. Combining SAST Data Flow with DAST and CI/CD

Data-flow analysis has high value during **coding and pull request review**: before the app runs, tools can catch dangerous code patterns. DAST tests the deployed application: whether endpoints actually accept input, how responses behave, and how proxy/WAF/gateway layers act.

```mermaid
flowchart LR
    A["Developer / PR"] --> B["Semgrep / CodeQL"]
    B --> C["Review source–sink trace"]
    C --> D["Build and deploy staging"]
    D --> E["ZAP + API security tests"]
    E --> F["Verify and fix code"]
    F --> G["Add regression + update model"]
    G -. "Next PR" .-> A
```

Example:

- Semgrep or CodeQL detects the `email` parameter flowing into a concatenated SQL statement in a service.
- On staging, ZAP probes the endpoint, yet suspicious requests receive `403` from a WAF. This only confirms the WAF blocked **that request**; it does not prove the backend parameterized SQL.
- The developer fixes with bind parameters and adds business-behavior tests. SAST reruns to confirm the dangerous trace disappeared per the rule; DAST verifies the endpoint still works on valid inputs and tests within authorized scope.

### 14.1. Suggested Pipeline Policy

| Stage | Recommended action | What to avoid |
|---|---|---|
| IDE/commit | Run low-noise SAST rules for early feedback. | Treating untriaged findings as guaranteed exploits. |
| Pull request | Run Semgrep/CodeQL, store SARIF/JSON, diff new findings, review traces. | Blocking all PRs on a raw rule untested against the codebase. |
| Build | Confirm database/query packs ran properly without major parse/extractor errors. | Treating scanner failures or missing coverage as “0 issues”. |
| Staging | Deploy app with test data and authorized DAST scope. | Ignoring WAF/auth/routing when interpreting responses. |
| Post-deploy | Controlled DAST and security API tests on critical sinks. | Replacing source data-flow analysis with a single DAST scan. |
| Triage/release | Prioritize verified flaws, fix at root, add regression tests. | Mass-suppressing due to one false alert. |

Store **commit SHA, scanner version, rule/query version, coverage status, and triage decision** with findings. For critical security paths, update rules/models when the team adds new wrappers or frameworks.

## 15. Practice Exercise and Self-Check Questions

### 15.1. Exercise: Identify Source, Propagation, and Sink

Read the code (illustrative only):

```python
from flask import request

def get_name():
    return request.args.get("name", "")

def build_query(name):
    return "SELECT id FROM users WHERE display_name = '" + name + "'"

def lookup(db):
    value = get_name()
    normalized = value.strip()
    query = build_query(normalized)
    return db.execute(query).fetchall()
```

**Requirements:**

1. Mark the source, propagation steps, and sink.
2. Explain why `strip()` is not a sanitizer for SQL injection.
3. Write a fix using `db.execute("SELECT id ... WHERE display_name = ?", (normalized,))` per the SQLite API.
4. Predict what happens if a rule only defines `request.args.get` without tracking return values from `get_name()`.
5. State what extra information DAST can verify once the endpoint is running, and why a single scan with zero alerts cannot assert source code is safe.

**Reference hint:** source is `request.args.get("name")`; `get_name()`, `value`, `strip()`, `normalized`, `build_query()`, and `query` form the propagation path; the sensitive sink is the **dynamic query argument** of `db.execute(query)`. The fix must separate `normalized` from statement structure.

### 15.2. Questions You Should Be Able to Answer

1. How do `data flow` and `taint analysis` differ?
2. Why might a source not be HTTP data?
3. Is a value passed through `lower()`, `trim()`, or `hash()` automatically safe for every sink?
4. Why can a rule setting the sink to all `execute(...)` calls falsely flag parameterized queries?
5. Which parts of the propagation problem do `AST`, `CFG`, and `call graph` support?
6. When no findings appear in code using custom wrappers, which limitations should you check?
7. Why is a WAF returning `403` not justification to dismiss a SAST SQL injection finding?

## 16. Summary

**Data-flow analysis** helps answer where a value comes from and which transformations it undergoes. **Taint analysis** adds security policy: identifying **untrusted sources**, tracking **propagation**, recognizing **sensitive sinks**, and evaluating **barriers/sanitizers** in the right context. A finding with a `source → sink` path is an evidence-backed technical hypothesis that developers must verify; not an automatic proof of exploitability.

Understanding this model helps read Semgrep and CodeQL outputs more accurately, add rules for new wrappers/frameworks, handle false positives properly, and reduce false negatives from missing models. Combined with DAST via ZAP in authorized environments, DevSecOps teams gain runtime behavioral evidence, fix bugs at the source, and embed appropriate regression tests into CI/CD.
