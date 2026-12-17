# Modeling Libraries, Wrappers, and Application-Specific APIs

A SAST tool may catch a SQL injection bug when code calls a common database API directly, yet **miss the exact same flaw** if the application places a custom-named wrapper layer in between. Conversely, the tool may emit false alerts if the wrapper actually uses prepared statements that the analyzer does not understand. The difference lies not in whether the code is safe, but in **the library models and data flow models the analyzer uses**.

This lesson belongs to the **SAST Rules** chapter of the **DEVSECOPS_SAST_DAST** module. Its goal is to help you model how data moves through libraries, helpers, internal APIs, and service layers to expand vulnerability detection. Examples use **Semgrep** and explain the corresponding approach in **CodeQL**; results are corroborated with application behavior and DAST testing using tools like **OWASP ZAP** when needed.

**After this lesson, you will be able to:**

- Classify application APIs into untrusted data sources (*source*), dangerous data usage points (*sink*), data transfer steps (*propagator/summary*), or appropriate risk-mitigation steps (*sanitizer*).
- Identify why wrappers around databases, HTTP clients, template renderers, filesystems, or message queues can cause **false negatives** or **false positives**.
- Write a simple Semgrep taint rule for project-specific APIs, then expand scope based on evidence.
- Describe what CodeQL needs in library models, code flow, and data extensions; distinguish runnable models from conceptual descriptions.
- Create positive/negative test cases for rules, analyze results, audit coverage, and deploy rules into CI/CD under control.

> **Scope:** Library modeling helps **SAST understand code better**. It does not replace vulnerability verification, business-level access control checks, or DAST on running applications.

## 1. Why Are Libraries and Wrappers SAST Blind Spots?

Suppose an application contains code using a database library directly:

```python
keyword = request.args.get("q", "")
query = "SELECT * FROM products WHERE name = '" + keyword + "'"
db.execute(query)  # SQL injection risk
```

A SAST rule may know that `request.args.get` receives client-controlled data and `db.execute` executes SQL. However, development teams routinely abstract data access:

```python
keyword = ReportInput.read_keyword(request)
sql = "SELECT * FROM products WHERE name = '" + keyword + "'"
ReportSql.raw_execute(sql)
```

Now, to conclude a dangerous path exists, the tool must know:

- `ReportInput.read_keyword(request)` **returns user-controlled data**, even though its method name does not resemble a standard HTTP API.
- `ReportSql.raw_execute(sql)` **executes the string content as SQL**; this is a sensitive usage point.
- String concatenation and intermediate helpers **do not automatically make data safe**.
- If replaced by `ReportSql.execute_prepared(statement, params)` using proper parameter binding, the risk evaluation of the **data parameters** must differ from dynamically constructed SQL text.

If the analyzer does not model these two custom APIs, the dangerous flow breaks even though the application remains vulnerable. On the other hand, flagging every function named `execute` as a sink causes alerts on unrelated or safely parameterized APIs.

### Viewing as a Data Flow Graph

```mermaid
flowchart LR
    A["HTTP query: ?q=..."] --> B["ReportInput.read_keyword(request)"]
    B -->|source| C["keyword"]
    C --> D["SQL string concatenation"]
    D --> E["ReportSql.raw_execute(sql)"]
    E -->|sink| F["Database"]
    G["Alternative flow: execute_prepared(query, params)"] --> H["Bound parameters"]
```

SAST uses models to connect nodes and flag suspicious flows. Dynamic testing on staging can provide endpoint response evidence, but will not explain all code paths if requests never reach a buggy branch.

## 2. Five Components of a Data Model

### Source: Data Entering from Untrusted Origins

A **source** is where data first becomes controllable by an external actor. It may be a return value, callback parameter, object field, or decoded payload.

Common examples:

| Origin | Direct API | Wrapper or Custom API to Identify |
|---|---|---|
| HTTP query/body/header | Framework request object | `ReportInput.read_keyword`, `ApiContext.field` |
| Queue data | Message payload/consumer | `EventEnvelope.payload`, `TaskInput.read` |
| File upload | Filename, client-sent content | `ImportBundle.filename`, `CsvAdapter.cell` |
| Webhook | Payload from external system | `PartnerWebhook.read_field` |
| Database data | Records holding previously saved user content | `CustomerNotes.load_text` |

**Not all database data or environment variables are inherently dangerous.** Sources must come from the threat model: who can control the value, whether it was validated before storage, and whether it can reach a sensitive sink. A string may be untrusted input for SQL injection while being completely valid when rendered by a context-auto-escaping component.

### Sink: Where Data Is Used Sensitively

A **sink** is where improper input can cause risk. You typically must specify **which parameter** of a function is dangerous rather than flagging the entire method.

| Risk Type | Example Sink | Mistake to Avoid |
|---|---|---|
| SQL injection | Function executing SQL built from string | Misclassifying prepared statement data parameters as SQL code |
| Command injection | Function running shell command from string | Treating every process API call as using a shell identically |
| XSS | Unencoded HTML rendering or `innerHTML` assignment | Equating safe HTML text with raw HTML |
| SSRF | HTTP client receiving input-determined target URL | Checking hostname only on UI, ignoring redirects/DNS and network policy |
| Path traversal | File read/write/delete using client-supplied path | Assuming extension checks suffice to confine directories |
| Data leakage | Logger/analytics/public response receiving secrets | Treating every logged string as a secret |

A sink can be the **actual execution call** or an **internal helper** forwarding data to the underlying library. Choose the modeling point carefully to avoid duplicate alerts and wrong parameter bounds.

### Propagator / Data-Flow Summary: Data Transfer Step

An API can transfer dangerous data from an input parameter to a return value, object field, collection, or callback:

```python
def normalize_keyword(value):
    return value.strip().lower()

keyword = normalize_keyword(ReportInput.read_keyword(request))
ReportSql.raw_execute("SELECT ... '" + keyword + "'")
```

`strip()` and `lower()` only alter formatting; they **do not immunize data against SQL injection**. If the engine cannot trace flow through `normalize_keyword` (especially when the function lives in a library without source), the model must state *argument 0 flows to return value*.

Other summary forms include:

- Return value from an object accessor API: `wrapper.get_value()`.
- Argument stored into a field: `builder.set_filter(raw)` then `builder.build()`.
- Collection-mutating method: `filters.append(raw)`.
- Callbacks/async functions: payload passed from listener to handler.
- Serialize/deserialize code: untrusted data placed into a new object.

For wrappers that return constants or genuinely replace data with trusted values, do not create false propagation paths.

### Sanitizer / Barrier: Risk Mitigation in the Right Context

A **sanitizer** should cut a dangerous flow only when the function has been **verified to provide security guarantees matching the target sink and context**.

| Measure | What It Can Guarantee | What Cannot Be Inferred |
|---|---|---|
| Parameter binding for SQL values | Data values are not parsed as SQL syntax when the driver binds properly | Does not protect SQL concatenated earlier; does not handle table/column identifiers |
| Context-appropriate HTML text escaping | Special characters are represented safely inside HTML text | Does not replace JavaScript, URL, CSS, or HTML attribute encoding |
| URL allowlist and internal network blocking | Can reduce SSRF risk when checks/resolution/redirects and connections apply consistently | A single host check does not guarantee safety across redirects or DNS rebinding |
| Canonicalization + root confinement | Can restrict path traversal in specific file operations when checked post-canonicalization | Replacing `../` or checking extensions alone does not prove path safety |
| Strict allowlist numeric type validation | Narrows input values for a specific numeric parameter slot | Not a universal sanitizer for SQL, shell, HTML, paths, or authorization |

Avoid marking `escape_string`, `sanitize`, or `validate` as sanitizers for **all vulnerabilities** just because the function name sounds safe. An HTML-encoding function is useless if the value later enters `eval` or a shell string.

**Authentication and authorization** are also not automatic data sanitizers. An authenticated user can still inject SQL into a search field; a type-validated URL still needs object-level access control.

### Guard / Predicate and Analysis Barriers

Some safety conditions appear as **branch checks**, not functions returning cleaned values:

```python
if current_user.tenant_id != order.tenant_id:
    raise Forbidden()
return order
```

A standard taint rule likely cannot tell whether this condition enforces access control across all paths. For authorization, you need **control-flow models, branch conditions, application policy models**, or API tests across roles/owners; never enforce logic like "if `authorize` was called, all data is safe."

## 3. Modeling at the Right Location and Granularity

A wrapper often exposes several similarly named methods with different security guarantees:

```python
class ReportSql:
    @staticmethod
    def raw_execute(sql):
        # Executes SQL text; data is not bound as parameters.
        return database.execute(sql)

    @staticmethod
    def execute_prepared(statement, params):
        # Assumes driver supports proper binding.
        return database.execute(statement, params)
```

If a model declares all calls matching `ReportSql.*execute*` as SQL injection sinks, a call like:

```python
ReportSql.execute_prepared(
    "SELECT * FROM products WHERE name = ?",
    [keyword]
)
```

may trigger a false positive. Conversely, marking the entire `ReportSql` class as "protected" causes `raw_execute` calls to be missed.

**Design rule:** model by **package/module, class, method, signature, and parameter position**, with call-mode conditions when needed. Example:

| API | Model Proposal | What Else to Inspect |
|---|---|---|
| `ReportInput.read_keyword(request)` | Source at **return** | Does it vary by route or environment? |
| `ReportSql.raw_execute(sql)` | SQL sink at **parameter `sql`** | Is there any hidden binding mechanism? |
| `ReportSql.execute_prepared(statement, params)` | Distinguish query text from bound values | Can `statement` ever be interpolated from input? |
| `ReportText.normalize(value)` | Taint propagates from argument to return | Is any proven risk elimination or normalization applied? |
| `ReportSqlBuilder.where_raw(fragment)` | SQL fragment retained on builder | How does final build/execute interpret fragments? |
| `ReportSqlBuilder.where_equal(column, value)` | Depends on how builder binds value and handles column | Is `column` restricted to a trusted allowlist? |
| `AuditLog.write(event)` | Potential secret-leak sink under a separate rule | Which fields are logged; is redaction proper? |

Two APIs with identical names and data types do not necessarily share the same security properties. When a model lacks context, document **assumptions** and schedule a library review; never assume "sanitized" from a method name.

## 4. Process for Identifying Custom APIs from Application Code

Before writing rules, identify **the risk flow to find** and list differences from standard libraries:

1. **Choose the vulnerability class**: e.g., SQL injection from HTTP query data concatenated into SQL, or SSRF from webhook URLs reaching an HTTP client.
2. **Identify actual data entry points**: requests, events, modifiable configs, file uploads; note where data first becomes untrusted.
3. **Trace intermediate layers**: controller → service → repository → driver; mark wrappers receiving/returning/storing data and their overloads.
4. **Compare implementation against contract**: does the method execute raw queries, call prepared APIs, normalize/sanitize anything, and which condition governs each branch?
5. **Write a short model specification**: function/class name, source/sink/summary role, argument index/return, threat type, preconditions, evidence, and owner.
6. **Create positive and negative fixtures before running on large repos**: include at least one true bug, one safe call, and one boundary case.
7. **Run scans, inspect code flows, and refine**: update the model with justification; do not merely tweak severity thresholds to tidy reports.

A table can serve as the contract between security engineers and library owners:

| Model Field | Example | Why Record It |
|---|---|---|
| Identifier | `app/report/sql@1` | Track model changes |
| Package / namespace | `acme.reporting.db` | Avoid colliding with identically named APIs |
| API / signature | `ReportSql.raw_execute(sql: str)` | Pinpoint the function with risky semantics |
| Kind | `sink` | Role in analysis |
| Input/output position | `Argument[0]` | Pinpoint parameter by exact index |
| Threat kind | `sql-injection` | Avoid applying XSS sanitizers to SQL |
| Preconditions | Raw SQL executed without binding | Bound model scope |
| Source evidence | Implementation lines or verified contract | Prevent guessing from names |
| Test cases | `MODEL-SQL-01`, `MODEL-SQL-02` | Lock behavior when libraries change |

## 5. Semgrep Practice: Modeling Internal Input-Reading and SQL-Running APIs

The hypothetical Python/Flask example below has two wrappers. This is **illustrative vulnerable code** for learning purposes only:

```python
from flask import Flask, request

app = Flask(__name__)

class ReportInput:
    @staticmethod
    def read_keyword(req):
        # Query string data may be controlled by the API caller.
        return req.args.get("keyword", "")

class ReportSql:
    @staticmethod
    def raw_execute(sql):
        return db.execute(sql)

    @staticmethod
    def execute_prepared(statement, params):
        return db.execute(statement, params)

@app.get("/reports/search")
def search_report():
    keyword = ReportInput.read_keyword(request)
    sql = "SELECT * FROM reports WHERE title = '" + keyword + "'"
    rows = ReportSql.raw_execute(sql)
    return {"rows": rows}
```

If a rule only detects `db.execute` in the same function, it might not trace up to `ReportSql.raw_execute` in the controller, especially when wrapper code resides in another library whose body is unavailable. We model the **verified wrappers** directly at the call site:

```yaml
rules:
  - id: app-report-raw-sql-taint
    languages: [python]
    severity: ERROR
    mode: taint
    message: Data from ReportInput enters raw SQL; use parameter binding.
    metadata:
      category: security
      cwe: "CWE-89"
    pattern-sources:
      - pattern: ReportInput.read_keyword(...)
    pattern-sinks:
      - pattern: ReportSql.raw_execute(...)
```

This is a basic Semgrep taint rule: the **return value** of the source call is tracked through variables and string concatenation to the sink call. Cross-function/cross-file depth, object types, and framework support depend on the version/engine and analysis mode; the example keeps the flow within one handler to illustrate the concept.

Assuming you place the YAML into `rules/app-report-raw-sql.yml` and test code in the application directory, the check command looks like:

```bash
semgrep scan --config rules/app-report-raw-sql.yml .
```

**Expectation:** the rule flags a risk at the `ReportSql.raw_execute(sql)` call inside `search_report`. Verify against actual output; a syntactically valid rule does not guarantee identical results across all Semgrep versions.

### Safe Case to Distinguish

Update the handler so the wrapper API uses real parameter binding:

```python
@app.get("/reports/search-safe")
def search_report_safe():
    keyword = ReportInput.read_keyword(request)
    rows = ReportSql.execute_prepared(
        "SELECT * FROM reports WHERE title = ?",
        [keyword]
    )
    return {"rows": rows}
```

The rule above **does not declare** `execute_prepared` as a raw SQL sink. That is valid **only if** the implementation genuinely passes statement and params to the driver as separate bound data. Placeholder syntax (`?`, `%s`, `$1`, ...) depends on the driver; verify against the specific library.

Notably, `execute_prepared` **does not neutralize risk** if code still concatenates input into the statement:

```python
# Still risky despite "prepared" in the API name.
stmt = "SELECT * FROM " + request.args["table"]
ReportSql.execute_prepared(stmt, [])
```

If callers might build untrusted **SQL query text**, add a separate model for the `statement` parameter of `execute_prepared` or a rule requiring query text to be a literal or chosen from an allowlist. Never "sanitize the entire call" just because a `params` argument exists.

### When to Add Sanitizers or Propagators in Semgrep?

Semgrep taint rules support `pattern-sources`, `pattern-sinks`, `pattern-sanitizers`, and `pattern-propagators`. However, you do not need every field in every rule.

- Use a **sanitizer** when a verified control safely protects **the rule's risk class**. For instance, a function validating digits-only input might apply to a **strictly numeric slot**, not as a universal SQL sanitizer.
- Use a **propagator** when values are copied into objects/collections or mutate an output argument that the engine does not infer automatically. Specify "from" and "to" on the exact API.
- Add **other sinks** when a library exposes multiple raw execution methods such as `where_raw` or `execute_text`, only after verifying equivalent semantics.
- Consider scoping by namespace, type/receiver, or context constraints to avoid matching identically named classes in unrelated libraries.

**Never add a sanitizer for a warning just to make the alert disappear.** Each change requires test cases proving it eliminates a false positive without introducing a new false negative.

## 6. From Individual Wrappers to Full Library Modeling

A large service typically spans multiple layers:

```mermaid
flowchart LR
    A["request/query/event"] --> B["InputAdapter.parse"]
    B --> C["ReportService.search"]
    C --> D["QueryBuilder.where_raw"]
    D --> E["Repository.execute"]
    E --> F["DB driver"]
    B -. "summary: arg → return" .-> C
    D -. "state/field propagation" .-> E
```

Marking only `Repository.execute` as a sink may catch some paths, but if taint drops at `QueryBuilder.where_raw` or `ReportService.search`, intermediate **summaries** are needed. Special cases:

**Builder pattern.** `builder.addCondition(untrusted)` stores data in a field, and `builder.execute()` consumes it later. Models must capture data moving from argument to state/receiver and then to sink. Avoid modeling every `addCondition` as a sink if the builder's final execution API binds safely.

**ORM.** `where("name", value)` may safely bind `value`, whereas `whereRaw(fragment)` may treat the string as SQL syntax. Models must separate structural parameters from data parameters, even when both have type `str`.

**Asynchronous APIs.** Data from callbacks or message queues may execute in another task. Without callback summaries, code flow can terminate at handler registration.

**Serialization.** `json.loads`, `deserialize`, and mappers typically **transform** data rather than mitigating risk. Output can still carry untrusted values.

**APIs returning sensitive data.** For secret-leakage rules, records holding sensitive values from `VaultClient.read_secret` or `CustomerRepository.get_email` act as sensitive-data *sources*, while `Telemetry.send` or public HTTP responses act as *sinks*. This is a **sensitive-data flow model**, distinct from untrusted input in injection rules.

Modeling must align with the **vulnerability class**. One API can be a source for one rule, a sink for another, or merely a propagation step.

## 7. CodeQL: Modeling APIs with Data Flow, Taint Tracking, and Extensions

CodeQL uses a source code database and language-specific analysis libraries. In data flow analysis, query authors define **sources**, **sinks**, and data propagation steps to track. For proprietary or unmodeled third-party libraries, you can extend coverage using supported mechanisms such as **query/library code** or **model/data extensions** (depending on language and CodeQL version).

### Semantic Specification Before Writing CodeQL

The example below is a **conceptual specification**, not directly runnable YAML/QL:

```text
MODEL A:
  namespace: acme.reporting.http
  method: ReportInput.read_keyword(request)
  data role: SOURCE
  output: return value
  threat: untrusted HTTP input

MODEL B:
  namespace: acme.reporting.db
  method: ReportSql.raw_execute(sql)
  data role: SINK
  input: argument 0
  threat: SQL injection

MODEL C:
  namespace: acme.reporting.text
  method: ReportText.normalize(value)
  data role: SUMMARY / TAINT STEP
  flow: argument 0 -> return value

MODEL D:
  namespace: acme.reporting.db
  method: ReportSql.execute_prepared(statement, params)
  data role: conditional
  note: validate SQL-text argument; bound values are not SQL syntax
```

When translating into CodeQL, verify **actual package/type names, methods, receiver types, and argument positions** against the database. QL API structures, model-as-data formats, extensible predicate names, and **threat kinds** vary across languages and versions. Hence the spec above intentionally avoids pretending to be executable CodeQL syntax.

### Choosing an Extension Mechanism

| Approach | Best Fit When | What Must Be Verified |
|---|---|---|
| Language-supported data/model extensions | Declaring library sources/sinks/summaries via supported schema | Exact schema and signatures; extension pack is loaded into analysis |
| Custom QL query | Needing complex conditions, new bug classes, or combining data flow and control flow | Sufficient sources/sinks, matching dataflow library/API version, runs cleanly on database |
| Contributing models for shared libraries | Multiple services share the same SDK/helper | Model owner, regression tests, review, and version update process |
| Supplementary app tests | Risks in authorization or business logic hard to express via pure taint | Role/owner/state test cases, runtime evidence, and data scope |

Operations a query may need to model with library-specific logic:

- **Additional taint step / summary:** data from `arg0` of `InputAdapter.rewrite` flows to return.
- **Source access path:** data enters via `payload.user_input` field rather than the entire object.
- **Sink access path:** only `statement` in `execute_prepared` is checked as SQL text; `params` list holds bound data.
- **Barrier / sanitization:** checking functions genuinely making data safe for the specific sink; prove no bypass branches exist.
- **Framework hooks:** queue/HTTP router callbacks or dependency injection returning context data the query must understand.

**Result caveat:** A code flow in a CodeQL report explains the path from source to sink, but does not prove an exploit will definitely succeed. If a path is missing, check models and database coverage; never assume the application is safe.

### Process for Verifying CodeQL Models

1. Select the right language, build the appropriate database, and record commit/source scope.
2. Verify files containing custom wrappers/APIs are actually included in the database.
3. Add models to the pack/query following the **schema supported by your CodeQL version**.
4. Run queries against fixtures with **dangerous paths** and fixtures with **safe parameter binding**.
5. Inspect whether code flow covers source → wrapper → sink at the right locations and methods.
6. Run regression tests whenever API names/signatures change, library versions bump, or query packs update.

A model silently ignored due to wrong pack placement or schema can make a job "succeed with zero additional findings." Fixture verification catches this mistake.

## 8. Testing Rules with Positive and Negative Cases

**Unit tests for rules/models are an operational engineering requirement** if you want reliable SAST at scale. Running a rule on one repository and counting alerts is insufficient, because you cannot tell whether it misses target flaws or falsely flags safe calls.

Fixture matrix for the `ReportInput` and `ReportSql` example:

| ID | Code / Behavior | Expectation | Goal |
|---|---|---|---|
| `TP-01` | `read_keyword` → SQL concat → `raw_execute` | **Alert** | Baseline path |
| `TP-02` | Input → `normalize_keyword` → SQL concat → `raw_execute` | **Alert** if summary supported | Do not treat normalize as a sanitizer |
| `TP-03` | Webhook data → forwarding wrapper → raw SQL | **Alert** after adding matching source | Cover non-HTTP sources |
| `TP-04` | Data via `where_raw` builder then executed | **Alert** once builder modeled | Propagation through object state |
| `TN-01` | Keyword → prepared query with bound params | **No SQL injection alert for value** | Distinguish raw vs bound queries |
| `TN-02` | SQL text is a trusted literal | **No taint alert** | Do not alert merely for calling sink |
| `TN-03` | Keyword only used in string comparison, never reaches SQL | **No alert** | Avoid false sinks |
| `TN-04` | Same-named function in unrelated module | **No alert** | Namespace scoping |
| `EDGE-01` | Dynamic SQL text passed to API named `execute_prepared` | **Must be checked by another rule or model extension** | Avoid false sense of security |

An early-stage rule might only cover `TP-01`, `TN-01`, and `TN-02`. Cases `TP-03` and `TP-04` are added once corresponding models exist; never mark them "pass" before the flow is actually supported.

### Illustrative Fixture Sample

```python
def tp_01(request):
    value = ReportInput.read_keyword(request)
    sql = "SELECT * FROM reports WHERE title = '" + value + "'"
    return ReportSql.raw_execute(sql)  # ruleid: app-report-raw-sql-taint

def tn_01(request):
    value = ReportInput.read_keyword(request)
    return ReportSql.execute_prepared(
        "SELECT * FROM reports WHERE title = ?",
        [value],
    )  # ok: app-report-raw-sql-taint

def tn_02():
    return ReportSql.raw_execute("SELECT COUNT(*) FROM reports")  # ok: app-report-raw-sql-taint
```

The `ruleid:` and `ok:` comments illustrate Semgrep test-case annotations; follow the format supported by your test runner version. Typically, rule tests can be run with:

```bash
semgrep --test --config rules/app-report-raw-sql.yml tests/rules/
```

Depending on CLI version, confirm rule and fixture layout via `semgrep --help` or `semgrep --test --help`. **Never substitute "scan success" for passing `TP/TN` expectations.**

### Evaluating Discrepancies

**False positive:** The rule considers `ReportSql.raw_execute` dangerous, yet the implementation enforces immutable literal queries, or the wrapper belongs to a colliding namespace that does not execute SQL. Verify implementation, refine patterns/signatures, and add TN fixtures.

**False negative:** Input from `EventInput.read_field` flows through `TextAdapter.copy` to `where_raw`, while the model only knows `ReportInput.read_keyword` and `raw_execute`. Add evidenced source/summary/sink models, add TP fixtures, and re-run.

**Needs verification:** An alert shows a suspicious code flow, yet the query builder or closed-source library behavior is not fully understood. Mark as pending verification, list missing facts, and do not mark false positive prematurely.

**Accepted risk:** If the flaw is real but the organization temporarily accepts it, record evidence, owner, and expiration date. Never write a fake sanitizer just to silence pipeline alerts.

## 9. High-Impact Modeling Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Marking every API named `sanitize` as a sanitizer | Misses flaws due to context mismatch | Review implementation, scope by threat kind, write cross-context tests |
| Modeling an entire wrapper as a sink | Flags safely bound or non-dangerous arguments | Specify exact method, argument position, and overload |
| Modeling only one library version | After SDK upgrade, signature changes break flows | Tie models to versions and run regression tests post-upgrade |
| Failing to model builders/state | Data passing through fields, collections, or chained calls is lost | Add tested summaries/propagators |
| Overbroad source model | Every system value is treated as untrusted | Narrow to attacker-controllable data |
| Overly narrow source model | Misses webhook, queue, or file upload inputs | Inventory entry points per threat model |
| Modeling frameworks directly while ignoring internal wrappers | Old rules miss sources/sinks after refactoring | Update models alongside API changes |
| Judging solely by total finding count | Alert count fluctuates without visibility into coverage | Cross-check TP/TN, analyzed files, and verified findings |
| Treating authorization helpers as universal sanitizers | Misses object-level or state-based access bugs | Test role × owner × tenant × state outside taint rules |
| Failing to verify build/code extraction | Database omits files containing wrappers or real targets | Inspect logs, source scope, and build targets before judging models |

An especially dangerous issue is **overly optimistic modeling**: declaring a function safe based solely on its name or high-level docs. Overly narrow models increase false negatives; overly broad models increase false positives and erode team trust. Both require **implementation evidence and tests**.

## 10. From Custom Rules to the CI/CD Pipeline

### Model Lifecycle Management

Every model should record an owner, version, rationale, supported scope, links to implementations, test fixtures, and change history. When modifying a wrapper:

1. Library owner updates the contract/implementation and notifies the SAST-maintaining team.
2. Update models to reflect the new API, including argument/return positions.
3. Add or update **positive/negative tests** for every security-relevant change.
4. Run rule tests and pilot scans on relevant codebases.
5. Diff results: are new findings real bugs, and are disappeared findings caused by lost coverage?
6. Merge verified rule versions and deploy to CI.

Reference workflow:

```mermaid
flowchart LR
    A["Library / API changes"] --> B["Review contract & taint model"]
    B --> C["Update source / sink / summary"]
    C --> D["TP/TN rule tests"]
    D --> E{"Pass?"}
    E -->|No| C
    E -->|Yes| F["Scan staging/repository"]
    F --> G["Triage + diff coverage"]
    G --> H["Deploy rule to CI/CD"]
    H --> I["Monitor false positives / negatives"]
    I --> B
```

### Integrating Checks into CI

**On pull requests:** run unit tests for modified rules/models, then scan relevant code or the full repository per policy. Enforce handling of **new high-severity findings** after triage and never let config/analyzer errors masquerade as a clean scan.

**Scheduled or pre-release:** run deeper SAST configurations (where supported) on the full codebase, ensuring CodeQL databases include modules using critical wrappers. Store **commit SHA, tool/engine version, rule/query pack, model version, extracted files, and TP/TN results**.

**Post-staging deploy:** run DAST (e.g., ZAP) and functional tests. SAST-discovered paths should help select endpoints to test; DAST results can confirm manifest vulnerabilities, though a clean scan alone does not prove SAST models right or wrong.

**Pipeline security:** tests must use dummy data. Restrict access to reports containing internal code snippets, requests/responses, tokens, and secrets; avoid exposing production credentials in runners executing untrusted pull request code.

### Metrics Worth Tracking

| Metric | Practical Meaning |
|---|---|
| TP/TN pass rate per model version | Does the model still satisfy verified contracts? |
| Number of sensitive wrappers/APIs with models and owners | Internal API coverage against confirmed inventory |
| Rate of verified new findings | Measures alert quality instead of raw count |
| Post-triage false positives | Where to narrow models or update context-specific sanitizers |
| Flaws found via DAST/review missed by SAST | Input for improving models or adding complementary test types |
| Files/modules skipped by analyzer | Prerequisite for assessing coverage |
| Pipeline latency and stability | Guides which rules run on PRs vs deep scheduled runs |

Never target "0 findings" by disabling sources/sinks or adding broad sanitizers. The goal is **accurately detecting risky paths and explaining them with evidence**.

## 11. Practice Exercise: Building a Model for a New Internal API

**Scenario:** A development team replaces direct database library usage with an `AcmeDb` class while adding a report search endpoint. The API has three methods:

```text
InputReader.from_query(request, name) -> str
AcmeDb.run_text(sql: str) -> rows
AcmeDb.run_params(sql: str, values: list) -> rows
```

The team verifies that `run_text` executes raw SQL text directly, while `run_params` uses proper driver parameter binding. A builder `FilterBuilder.add_raw(fragment)` can store a fragment in a field and execute it later during `execute`.

**Requirements:**

1. Write the model contract: `from_query` is a source at return; `run_text` is a sink at arg0; `add_raw` propagates data into the builder; `run_params` is not treated as a raw sink for the values list. Evaluate `run_params` SQL text separately.
2. Create a simple Semgrep taint rule for the `from_query → run_text` path within one handler. Constrain to the appropriate namespace/class.
3. Write at least **two TP cases** (direct input and input via a normalize helper) and **two TN cases** (literal SQL and prepared binding).
4. If the rule misses flow through the builder, document the missing summary/propagator; do not relabel it "safe."
5. Describe how to translate the contract into a CodeQL model/data extension or custom query for your language/version, including package, method, argument positions, and flow summaries.
6. Cross-check against the API running on staging with dummy data; use ZAP to observe requests/responses without running active scans beyond authorized scope.
7. Propose a quality gate: rule/model tests must pass, scans must complete, verified new bugs must be handled, and exceptions must expire.

**Guided solution:** Untrusted taint originates from `InputReader.from_query`, flows through string concatenation, and reaches `AcmeDb.run_text`; that is a SQL injection flow worth inspecting. If code calls `AcmeDb.run_params("SELECT ... WHERE id = ?", [input])` and the driver binds data, do not flag it identically. If `run_params` receives a concatenated SQL string in its first argument, a separate rule is needed to catch that case. `FilterBuilder.add_raw` requires a data-flow summary for builder state if the engine cannot infer it automatically.

### Self-Check Questions

1. **A library has a `clean(value)` function; can it be added to a universal sanitizer list?** No. You must verify how it transforms data and whether it satisfies the requirements of the specific sink, language, and context.
2. **Semgrep reports nothing for a raw query passing through a wrapper. Does that prove the query is safe?** No. Sources/sinks/propagators may be unmodeled, the rule may not cover the file, or the engine may not trace the full flow.
3. **CodeQL shows source → sink through a custom method. Do you still need to inspect the implementation?** Yes. Verify what the wrapper executes, whether binding, guards, or alternate paths alter the risk.
4. **Is an API reading secrets from a vault a SQL injection source or a data leakage source?** Depends on the threat model. It can be a *sensitive data* source for exfiltration rules, not necessarily attacker-controlled input.
5. **After a library upgrade, all alerts from internal APIs disappear. Should this be considered a success?** No. Run TP/TN tests, compare source/extraction coverage, and verify updated signatures.
6. **An authorization-checking helper runs before a SQL sink. Can the injection rule be skipped?** No. Authorization does not prevent data from being interpolated into SQL syntax.

## 12. Checklist Before Releasing a Custom Model

- [ ] Target risk, data-controlling actors, and impact-capable sinks are identified.
- [ ] Model specifies package/module, method, signature, argument/return positions, and implementation evidence.
- [ ] Clearly separates sources, sinks, context-specific sanitizers, propagators/summaries, and branch conditions.
- [ ] Does not mark normalization, context-mismatched escaping, authentication, or authorization helpers as universal sanitizers.
- [ ] Positive and negative test cases exist, including data flowing through wrappers and prepared-statement APIs.
- [ ] Verified that rules/models load, execute on the right language/engine, and retain coverage after upgrades.
- [ ] Alerts are triaged with source-to-sink evidence; false positives, false negatives, and accepted risks are tagged distinctly.
- [ ] CI distinguishes scanner errors from zero findings; reports attach tool version, rule/model version, commit, and source scope.
- [ ] DAST and functional tests are used to verify runtime behavior when SAST lacks context.
- [ ] Maintenance owner and update triggers exist for API, wrapper, or dependency changes.

**Conclusion:** Modeling libraries and custom APIs is how we "teach" SAST to recognize risks in real application architectures. A good model accurately expresses **where data comes from, what it passes through, where it lands, and why a specific operation is safe or dangerous**. With Semgrep, you can start from taint rules for clear wrappers; with CodeQL, data flow models and data extensions enable deeper language-level analysis. Quality is proven through fixtures and triage—not by alert counts rising or falling.
