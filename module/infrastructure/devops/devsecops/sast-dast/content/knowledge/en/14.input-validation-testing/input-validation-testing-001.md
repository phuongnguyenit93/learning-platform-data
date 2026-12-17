# SQL injection and verification conditions in a test environment

A static analyzer (SAST) reports that data from an HTTP parameter is concatenated into an SQL statement. Does that mean the application is definitely vulnerable to SQL injection? Not necessarily: you must determine **whether the input is actually controlled by the caller, whether the SQL statement is executed on that path, whether the driver parameterizes it, and which environment's runtime conditions are being evaluated**. Conversely, a dynamic scan (DAST) with zero alerts does not prove the code is safe if the scanner could not reach the endpoint, lacked authentication, or failed to trigger the right data field.

In the **Input Validation Testing** chapter of the **DEVSECOPS_SAST_DAST** module, this lesson guides you through understanding **SQL injection (SQLi)**, building evidence-based verification with safe boundaries in a test environment, reading **Semgrep/CodeQL** findings, coordinating testing with **OWASP ZAP**, distinguishing false positives, and integrating checks into **CI/CD**.

**After this lesson, you can:**

- Identify the **source → transformation → SQL sink** data path and distinguish SQL data from SQL syntax.
- Explain the conditions that make SQLi possible: untrusted input, dynamically constructed queries, SQL context, and execution in the driver/database.
- Verify safely using synthetic data, read-only queries, an isolated database, and observable **oracles** without impacting production.
- Remediate code with **prepared statements/parameter binding**, identifier allowlists, and separate authorization checks.
- Classify SAST/DAST results as verified, insufficient evidence, false positive, out of scope, or fixed.
- Establish regression tests and appropriate quality gates to prevent the issue from recurring.

> **Scope:** Only perform testing on authorized systems and accounts; prefer an **in-memory** or isolated staging database containing synthetic data. Illustrative examples only verify changes in read query results and **do not** modify/delete data, access other systems, or attempt to extract out-of-scope information.

## 1. At which boundary does SQL injection occur?

**SQL injection** occurs when untrusted data is placed by an application into the **structure of an SQL statement** in a way that causes the database to interpret part of that data as **query syntax or logic**, rather than as a pure data value.

Consider a product search example:

```python
# Intentionally unsafe example.
keyword = request.args.get("q", "")
sql = "SELECT id, title FROM products WHERE title = '" + keyword + "'"
rows = connection.execute(sql).fetchall()
```

If `keyword` contains a single quote, that character can close the literal in the SQL statement being constructed. When input is concatenated into an SQL string, the caller can influence how the SQL is parsed. The defect condition lies in **interpolating input into the SQL statement**, not in whether the app uses HTTP, Python, or SQLite.

A safer form:

```python
keyword = request.args.get("q", "")
rows = connection.execute(
    "SELECT id, title FROM products WHERE title = ?",
    (keyword,),
).fetchall()
```

Here `?` is a **value placeholder** per the SQLite DB-API; the driver receives the SQL statement and the data separately, so a quote inside `keyword` is not used as SQL syntax. Each driver uses different placeholder syntax (`?`, `%s`, `$1`, named parameters, etc.), so you must use the exact API of the specific library.

### Data flow to prove

```mermaid
flowchart LR
    A["HTTP q / file import / message"] --> B["Controller"]
    B --> C["Service / validator"]
    C --> D["Query builder / repository"]
    D --> E{"Input handling"}
    E -->|"Concatenated into SQL text"| F["SQL parser interprets syntax"]
    E -->|"Bound as value"| G["Database processes data separately"]
    F --> H["Can alter query logic"]
    G --> I["Value does not alter SQL syntax"]
```

To verify a finding, you must know:

1. **Source:** who can control the value? HTTP query, body, header, cookie, filename, message queue, previously stored data?
2. **Path:** which controller, helper, builder, ORM, and branches does the input pass through?
3. **Sink:** which API sends SQL to the database? Which argument holds **SQL text** and which holds **bound values**?
4. **Execution conditions:** does the route/feature flag/role/tenant/branch actually reach the sink?
5. **Control mechanism:** are values bound, or are identifiers selected from a trusted allowlist?
6. **Observed behavior:** does changing the input alter SQL logic or expose unexpected data?

**Note:** A SAST pattern only indicates a suspect location; finding `execute(sql)` alone does not prove attacker data reaches it. However, if code concatenates untrusted input into raw SQL, that is a root cause that should be fixed even if a feature flag is currently disabled.

## 2. SQLi contexts that testing must distinguish

Not every character in a request is used in the same position. The prevention mechanism depends on the **context in which the value is used**.

| Context | Dangerous example | Appropriate handling |
|---|---|---|
| Value in `WHERE` | `"... WHERE name = '" + name + "'"` | Bind `name` as a prepared statement parameter |
| Value in `INSERT/UPDATE` | Concatenating input into SQL text | Bind all input data; check modification authorization separately |
| `LIKE` parameter | Concatenating `q` into SQL text | Bind pattern; escape wildcard characters when business logic needs literal matching |
| `IN (...)` list | Directly concatenating an ID string into query | Use per-element placeholders or array/TVP mechanisms supported by the driver |
| `ORDER BY` / column name | `"ORDER BY " + sort` | Map user selection to a trusted **identifier allowlist** |
| Table/schema name | `"FROM " + tableName` | Do not bind identifiers as values; select from a fixed trusted mapping |
| `LIMIT/OFFSET` bounds | Concatenating submitted number without validation | Parse as integer, check bounds, bind if supported by driver |
| Query builder / ORM raw SQL | `whereRaw(fragment)`, `createNativeQuery(sql)` | Avoid raw interpolation; use safe query APIs and bind in the proper positions |
| Stored procedure / dynamic SQL | Procedure concatenates SQL from input | Parameterize inside the procedure; calling a procedure is not automatically safe |
| Data read from database | User-saved data later used to build SQL in a background job | Still treat as untrusted if potentially attacker-controlled (*second-order*) |

### Prepared statements do not solve every case

Prepared statements protect **data positions** that are properly parameterized, not parts of the SQL statement that were dynamically constructed prior to binding. For example:

```python
# UNSAFE: table name is concatenated as syntax.
table = request.args["table"]
sql = "SELECT COUNT(*) FROM " + table
rows = connection.execute(sql).fetchall()
```

The fix is to map an external value to a server-defined table name:

```python
ALLOWED_TABLES = {
    "products": "products",
    "orders": "orders",
}

table_key = request.args.get("table", "")
if table_key not in ALLOWED_TABLES:
    raise ValueError("Unsupported resource")

trusted_table = ALLOWED_TABLES[table_key]
sql = "SELECT COUNT(*) FROM " + trusted_table
rows = connection.execute(sql).fetchall()
```

Here **only a value from a fixed allowlist in code** enters the SQL structure. For production, you must also check **table/resource access permissions** by role and tenant; a table-name allowlist is not authorization.

### Do not rely on ad-hoc escaping

Replacing `'` with `''` or stripping "suspicious" characters should not be the primary defense. Escaping semantics vary by SQL dialect, driver, encoding, and syntactic position. Inputs such as the name `O'Reilly` are completely valid; the system should handle them properly via **binding**, rather than blocking single quotes and breaking functionality.

A validation step is still necessary to enforce **schema, length, data type, value range**, and business rules, but **validation does not replace prepared statements**.

## 3. Minimum conditions for verification in a test environment

Before sending any test input, establish a **testing contract**.

| Component | What must be verified | Why it matters |
|---|---|---|
| Authorization and scope | Approved host, paths, APIs, time window, and test techniques | Avoid accidentally scanning production, partner systems, or write paths |
| Environment | In-memory/staging database, network isolation, synthetic data source | Minimize impact and avoid accessing real data |
| Artifact | Commit SHA, image/build digest, app/database/driver versions | Conclusions apply to the exact code running |
| Input source | Which fields are client-controlled, content type, and parsing steps | Avoid testing the wrong field or hitting default values |
| Execution point | Route, authentication, role, feature flag, business branch | Without route reachability, DAST can produce false negatives |
| DB privileges | Low-privilege DB user, no unnecessary schema/admin rights | Limit blast radius if testing triggers an error |
| Fixtures | Synthetic records with distinguishable values, distinct owners/tenants as needed | Know right/wrong results without relying on sensitive data |
| Oracle | Expected output, status, record count, safe SQL/query plan logs | Distinguish SQLi-induced changes from normal functional behavior |
| Load and limits | Request budget, concurrency, timeout, rollback/reset | Avoid prolonged scanning or causing overload |
| Observability | Redacted logs, trace ID, response metadata | Reproduce findings without leaking secrets |
| Stop conditions | DB errors, 429/503, unintended data changes, out-of-scope behavior | Protect the test system and evidence |

**Important:** SQL injection **cannot** always be verified by sending a few test strings and waiting for an error. An application might turn exceptions into a generic HTTP 500, the database might suppress error messages, a query might only run in a background job, or responses might be cached. You must design controlled tests rather than guessing arbitrarily.

### Environment isolation

The best choice for this lesson is **in-memory SQLite**, with no network, synthetic data, and `SELECT`-only execution. When moving to Spring/JDBC or staging, the same requirements apply: a test database, no PII, least-privilege DB account, read-only endpoints or clear rollback, request caps, and safe logging.

Do not probe systems with real data just to "prove an alert"; you can verify the logic in **unit/integration tests**, then use staging DAST to confirm the HTTP path reaches the same handler.

## 4. Safe experiment: in-memory SQLite

This example creates a synthetic database entirely in RAM, with **no network connections and no modification of external files/databases**. It demonstrates that the same input can alter the logic of a string-concatenated query while leaving a parameter-bound query's logic unchanged.

```python
import sqlite3

def prepare_fixture():
    con = sqlite3.connect(":memory:")
    con.execute("""
        CREATE TABLE reports (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL
        )
    """)
    con.executemany(
        "INSERT INTO reports (id, title) VALUES (?, ?)",
        [
            (1, "Monthly"),
            (2, "Quarterly"),
            (3, "Annual"),
        ],
    )
    return con

def search_unsafe(con, term):
    # Vulnerable path: interpolating data into SQL text.
    sql = "SELECT id, title FROM reports WHERE title = '" + term + "'"
    return con.execute(sql).fetchall()

def search_safe(con, term):
    # Safe path: term is bound data.
    sql = "SELECT id, title FROM reports WHERE title = ?"
    return con.execute(sql, (term,)).fetchall()

def demo():
    con = prepare_fixture()
    try:
        # Control: a valid value for both functions.
        assert search_unsafe(con, "Monthly") == [(1, "Monthly")]
        assert search_safe(con, "Monthly") == [(1, "Monthly")]

        # Input used only against synthetic database, no write/delete.
        probe = "' OR '1'='1"
        vulnerable_rows = search_unsafe(con, probe)
        safe_rows = search_safe(con, probe)

        assert len(vulnerable_rows) == 3
        assert safe_rows == []
        print("unsafe_count=", len(vulnerable_rows))
        print("safe_count=", len(safe_rows))
    finally:
        con.close()

if __name__ == "__main__":
    demo()
```

**Explanation:**

- In `search_unsafe`, string concatenation lets `probe` become part of the **WHERE expression structure**, making the condition true for all three **synthetic** records.
- In `search_safe`, the entire `probe` string is treated purely as **a title value**; because no fixture has that title, the result is empty.
- The difference is demonstrated using **two controlled comparison oracles** over the same data and same intended SQL logic.
- The example uses no multi-statement features, sleep calls, network calls, file access, or data modification. Do not extend this into write/delete payloads or exfiltration on other systems.
- In a real application, queries also require **authorization** by owner/tenant. Prepared statements prevent SQL syntax alteration, but do not replace per-record read permission checks.

### Another test: valid data containing a quote

```python
con = prepare_fixture()
try:
    # With parameter binding, a name containing a quote is still treated
    # as data, not syntax.
    assert search_safe(con, "O'Reilly") == []
finally:
    con.close()
```

The result is empty because no such record exists in the fixture. The goal is to illustrate that **the parser is not broken**; with real data containing the name `O'Reilly`, a bound query finds the right record. Do not use a "forbid quotes" filter as a substitute for binding.

### What if results do not match expectations?

If the results differ:

1. Check that the fixture has the expected three records and the `SELECT` has no extra filters or unexpected triggers.
2. Record the **harmless** test input and the function called; do not draw conclusions while running the wrong code version.
3. Confirm the DB API uses placeholders/parameter binding appropriate for the driver.
4. Check whether normalization, case-folding, collation, or wrappers alter the logic.
5. Distinguish a **test setup bug** from a false positive in the initial finding.

This self-contained example serves to demonstrate the **principle**, not as proof that a production Spring application has the same bug.

## 5. Java/Spring: locating SQL construction and fixing at the sink

In a Spring application, the same class of defect can reside in `JdbcTemplate`, JPA native queries, custom repositories, or library helpers.

### JdbcTemplate calls to review

```java
import org.springframework.jdbc.core.JdbcTemplate;
import java.util.List;
import java.util.Map;

class ReportRepository {
    private final JdbcTemplate jdbc;

    ReportRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    // Unsafe: caller can control part of the SQL text.
    List<Map<String, Object>> findUnsafe(String keyword) {
        String sql =
            "SELECT id, title FROM reports WHERE title = '" + keyword + "'";
        return jdbc.queryForList(sql);
    }

    // Safer: parameter binding for keyword.
    List<Map<String, Object>> findSafe(String keyword) {
        String sql =
            "SELECT id, title FROM reports WHERE title = ?";
        return jdbc.queryForList(sql, keyword);
    }
}
```

**Verify the exact overload**: `queryForList(sql)` takes a pre-built SQL string; `queryForList(sql, keyword)` binds the value according to the contract of `JdbcTemplate` and the driver. If prior code concatenated `keyword` into `sql` and then called a parameterized overload, the **concatenated SQL text** remains dangerous. Saying "a PreparedStatement is used somewhere" is insufficient; you must check **which position the user argument enters**.

### Sorting and dynamic identifiers

```java
import java.util.Map;

class SafeSort {
    private static final Map<String, String> COLUMNS = Map.of(
        "date", "created_at",
        "name", "title"
    );

    static String orderBy(String requested) {
        String column = COLUMNS.get(requested);
        if (column == null) {
            throw new IllegalArgumentException("Unsupported sort field");
        }
        return " ORDER BY " + column;
    }
}
```

Only a string **selected from a fixed mapping** enters the SQL structure. If sort direction is needed, create a separate allowlist for `ASC` or `DESC`; never concatenate `request.getParameter("direction")` directly. With JPA/Hibernate and other ORMs, typed query APIs are only safe when user-controlled raw SQL fragments are not inserted.

### An easily confused distinction: `LIKE` and wildcards

When using `LIKE`, parameter binding prevents SQL syntax alteration, but `%` and `_` inside the value can still act as wildcards per SQL `LIKE` semantics. If business logic requires **literal matching** of those characters, dialect-appropriate wildcard escaping and an `ESCAPE` clause are needed if applicable. This is a **search contract** question, not a reason to skip parameter binding.

### When SQL is built by a stored procedure

Calling a procedure with parameters **does not guarantee the procedure's internals are safe** if the procedure itself concatenates input into dynamic SQL. You must review the server-side SQL code, the database user's execution privileges, and the actual driver API. Likewise, passing input through a serializer, a `sanitize` helper, or base64 encoding does not automatically make data safe for SQL.

## 6. Designing verification oracles instead of watching HTTP errors alone

A **test oracle** is a clear signal sufficient to decide whether observed behavior matches or violates expected security behavior.

| Oracle | Signal | Limitations |
|---|---|---|
| **Functional differential** | Against the same synthetic data, normal input and variant input yield results differing outside contract | Normal caching/sorting/filtering can also cause differences |
| **Data set assertion** | Returns exact fixture IDs/counts, no unauthorized records mixed in | Must verify data, roles, and tenants are properly seeded |
| **SQL structure assertion** | Fixed query text, data bound separately, no input in raw SQL text | SQL logs must be redacted; viewing one log may miss other paths |
| **Exception handling** | Malformed input returns controlled error without leaking DB errors | Absence of errors does not prove immunity to SQLi |
| **Behavioral test** | Endpoint preserves authorization policy and has no side effects | Role tests must be separated from injection tests |
| **Security scan finding** | ZAP or SAST identifies a suspect path | Scanners have false positives and false negatives |
| **Timing** | Response time differs | High network/cache noise; **do not** use delay payloads on shared environments |

Do not use a single HTTP 500 as sole proof: it could stem from app validation, auth, timeout, or connection errors. Do not use HTTP 200 as proof of safety: the response might contain unintended data. You must verify the **cause and scope** of any difference.

### Sample test pair matrix

Suppose a staging report-search endpoint uses a synthetic database:

| ID | Input | Expectation | Evidence |
|---|---|---|---|
| `SQL-CTRL-01` | `Monthly` | Returns only the "Monthly" record | IDs/count, status |
| `SQL-CTRL-02` | `MissingValue` | Returns empty | IDs/count, status |
| `SQL-BOUND-01` | `O'Reilly` | Treated as data, does not alter SQL structure | Status, bound parameters at test level |
| `SQL-BOUND-02` | Read-only probe string from `demo()` | On safe path, logic unchanged and no records returned outside condition | Counts/IDs on synthetic fixture |
| `SQL-LIMIT-01` | Input exceeding contract length limit | Rejected or handled within bounds | Status and resource usage |
| `SQL-AUTH-01` | Buyer A searches within tenant A | No tenant B records | IDs and permissions |
| `SQL-AUTH-02` | Buyer B requests ID belonging to A | DENY per policy | Response/no side effect |

The `SQL-AUTH` cases test **authorization**, which is distinct from SQLi. An app with solid parameter binding can still suffer from BOLA/IDOR; conversely, an SQLi bug can exist on an admin-only route.

### Verifying across HTTP and database layers is non-uniform

In unit tests, you can inspect the repository/DB directly without HTTP. In integration tests, confirm Controller → Service → Repository use the same method and values. In DAST, you must prove the HTTP request actually reaches the code branch in the deployed artifact, that auth/session is valid, and that fixture data matches. Missing any layer reduces confidence in the conclusion.

## 7. Controlled DAST workflow with OWASP ZAP

ZAP is useful for request discovery, observing traffic, and assisting SQLi testing within authorized scope. However, **active scanning can send many requests with impactful payloads**; for this lesson, prioritize isolated staging, low-privilege accounts, synthetic data, and rate limits.

### Step 1 — Verify scope and data

Prepare a dedicated staging or local instance containing only approved host/API origins, separated from production. Ensure the test DB contains only synthetic fixtures and the DB account lacks write/schema privileges if the feature under test is read-only. Set time, request/concurrency, timeout, and stop-condition limits.

### Step 2 — Capture a normal request

Use a browser/proxy or authorized API client to send a valid request to the search endpoint. Verify the request appears in ZAP History/Sites with the expected method, URL, parameters, headers, and response. If ZAP does not see the request due to proxy/TLS/subdomain configuration, you cannot claim the endpoint was scanned.

### Step 3 — Configure authentication and state

An endpoint may require a session cookie, bearer token, CSRF token, or specific business state. Use **staging accounts**, isolate sessions by role, and verify a positive logged-in indicator. If all requests return `401` or a login page, the scanner never reached the code path under test.

### Step 4 — Select inputs to test per contract

Identify fields from the UI/request such as `q`, `sort`, `page`, JSON properties, or form body. List input sources tied to SQL sinks from SAST rather than blindly scanning every parameter in the app. For test strings, prefer **non-destructive differential tests** against the test DB, paired with designed oracles.

### Step 5 — Distinguish passive, manual, and active scans

- **Passive scan** analyzes observed requests/responses; it does not send active payload sequences merely because passive scanning is enabled.
- **Manual verification** sends a few test requests within test scope and compares results against fixtures; do not run data-modifying scenarios.
- **Active scan** can generate new requests to look for SQLi and other flaws. Only enable it if authorized for that exact endpoint/staging environment with limits/monitoring in place; do not assume every add-on/policy is data-safe.

### Step 6 — Collect minimal evidence

Record the rule/alert ID, URL normalized to a **route template**, method, parameter name, response status, type of deviation, and test request ID. If raw requests/responses must be kept, redact cookies, bearer tokens, and PII, and store them only in an access-controlled repository. **Never paste raw table data** or credentials into tickets.

### Step 7 — Reproduce and remediate the finding

Reproduce on the exact artifact/fixture, correlate with the SAST code path, and determine whether SQL text interpolation and an untrusted value source exist. Record triage status based on evidence; after fixing, re-run **unit + integration + DAST**.

**When ZAP reports no alerts:** Do not conclude the app is safe if the scanner only reached the login page, missed the API route, hit a disabled feature flag, the query does not reflect results in HTTP, or the scanner was blocked by rate limiting. Document the corresponding coverage limitations.

## 8. Static analysis with Semgrep: source → SQL sink

For Java/Spring code, the goal is to find request data flowing into the **SQL text** of raw query APIs, without falsely flagging values that are already bound.

Example basic Semgrep taint rule:

```yaml
rules:
  - id: java-http-input-to-raw-jdbc-query
    languages: [java]
    mode: taint
    severity: ERROR
    message: HTTP data may flow into raw SQL text; use parameter binding.
    metadata:
      category: security
      cwe: "CWE-89"
    pattern-sources:
      - pattern: $REQUEST.getParameter(...)
    pattern-sinks:
      - pattern: $JDBC.queryForList($QUERY)
```

This example rule aims to identify the `request.getParameter()` → `JdbcTemplate.queryForList(sql)` **path** when the query is built from input data. It is **not** a complete SQLi detector and must be tested on the exact Semgrep version:

- The sample rule matches one JDBC call form; it does not cover all overloads, `PreparedStatement`, JPA/Hibernate native queries, or stored procedures.
- Do not assume the engine tracks all cross-file, builder, field, callback, or library flows; additional **source/sink/propagator models** may be needed.
- The current sink pattern attempts to match a single-argument call, which is not grounds to claim all varargs calls are safe. You must inspect actual semantics.
- Do not add `pattern-sanitizers` for a helper named `sanitize` unless you have verified it guarantees safety for **SQL text**.
- Proper binding at the end does not neutralize a bug if **untrusted data was concatenated into the SQL text earlier**.

Example fixture file that should be covered:

```java
class Reports {
    private final org.springframework.jdbc.core.JdbcTemplate jdbc;

    Reports(org.springframework.jdbc.core.JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    Object vulnerable(jakarta.servlet.http.HttpServletRequest request) {
        String term = request.getParameter("q");
        String sql = "SELECT id FROM reports WHERE title = '" + term + "'";
        // ruleid: java-http-input-to-raw-jdbc-query
        return jdbc.queryForList(sql);
    }

    Object bound(jakarta.servlet.http.HttpServletRequest request) {
        String term = request.getParameter("q");
        // ok: java-http-input-to-raw-jdbc-query
        return jdbc.queryForList(
            "SELECT id FROM reports WHERE title = ?", term);
    }
}
```

Once the rule and fixture are saved **in an authorized test repository**, run:

```bash
semgrep scan --config rules/sql-injection.yml .
semgrep --test --config rules/sql-injection.yml tests/rules/
```

These commands are illustrative; fixture layout and test flags may vary by CLI version. **Only when real TP/TN tests pass** do you have grounds to say the rule works for the intended code paths. Do not substitute rule quality verification by scanning an entire repo and counting alerts.

### Limitations of pattern matching

`request.getParameter` is not the only source: `@RequestParam`, `@RequestBody`, message payloads, uploaded files, webhooks, and user-stored DB data can also reach sinks. For large repositories, inventory wrappers such as `SqlHelper.rawQuery`, `ReportRepository.runText`, or `QueryBuilder.whereRaw` to expand the model.

An overly broad rule generates many **false positives** where real prepared statements are used. An overly narrow rule creates **false negatives** when dataflow passes through wrappers, calls different APIs, or uses unfamiliar parameter names.

## 9. Reading CodeQL findings and verifying code flow

CodeQL can provide Java/Kotlin dataflow/taint tracking results depending on the query suite and version. Reviewing involves more than looking at the highlighted line:

1. **Source:** does the data path start from untrusted input, or from a trusted constant/enum?
2. **Flow:** is data transformed in a controller, service, converter, or query builder? Is taint lost through an unmodeled library?
3. **Sink:** does the API execute an SQL string or bind parameters? Identify the **argument position** containing SQL text.
4. **Sanitizer/guard:** is there a true allowlist restricting sort/identifier fields? A case-conversion function does not make input safe for SQL.
5. **Reachability:** is the code in the deployed build/module, is the bean/route enabled, and can a role invoke it?
6. **Runtime:** do the driver, SQL dialect, and schema match the finding's assumptions?
7. **Evidence:** is there a unit/integration test reproducing the logic change or proving proper binding?

### Conceptual data model example

```text
SOURCE:
  HTTP request parameter "q"
  JSON field "filter"
  message/file payload from untrusted source

PROPAGATION:
  controller -> service -> query builder -> repository

SINK:
  SQL text argument of raw execute/query method

BARRIER:
  parameter binding in proper data position;
  identifier mapping to a fixed allowlist, when applicable

NOT A BARRIER:
  trim(), lowercase(), base64(), generic string escape,
  authentication or authorization alone
```

This is a **conceptual** specification, not runnable CodeQL QL. Queries and model extensions must match the specific language/version APIs. A code flow is only evidence of a suspect data path, not proof of successful exploitation; and **the absence of a code flow** does not prove lack of risk if database extraction or library models are incomplete.

### When tools disagree

| Observation | Hypotheses to check |
|---|---|
| Semgrep reports, CodeQL is silent | Overly broad heuristic rule, CodeQL model missing source/sink, different build targets |
| CodeQL reports, Semgrep is silent | Flow crosses multiple layers or uses APIs outside Semgrep patterns |
| Both report, DAST has no alert | Endpoint unreachable, wrong auth, no HTTP oracle, disabled feature, insufficient scanner coverage |
| DAST reproduces discrepancy, SAST is silent | SQL generated by ORM/raw dynamic call, stored procedure, external library, unextracted code |
| All three report nothing | Not detected within tested scope; not a certification of system-wide safety |

Do not treat tool consensus as a "vote" to decide true/false. **Code, driver, test data, execution path, and controlled test results** determine the conclusion.

## 10. Distinguishing real findings, false positives, and latent risks

| Classification | Example | Action |
|---|---|---|
| **Confirmed SQLi** | HTTP input alters raw query logic in test database, with source-to-sink evidence | Fix root cause, prioritize by actual impact, add regression test |
| **Potential / Needs verification** | SAST indicates dynamic SQL string but source/route/driver not yet verified | Continue review and controlled testing |
| **False positive** | Rule mistakes a driver-bound value for SQL text | Record implementation/overload evidence, refine rule or add narrow suppression |
| **Conditionally unreachable** | Vulnerable branch only enabled under a feature flag in another artifact | Document environment/version, latent risk, and re-enablement conditions |
| **Mitigated by compensating controls** | Endpoint only on test network or WAF restricts certain inputs | Do not treat as root fix; record residual risk and assign owner |
| **Fixed** | Migrated to binding/allowlist; test failed before fix and passes after fix | Verify new artifact is deployed, close finding per process |
| **Accepted risk** | Real defect accepted for a bounded period per policy | Obtain approval, owner, expiration date, and compensating controls; do not reclassify as false positive |

**Why can an authenticated API still be vulnerable to SQLi?** Normal accounts can still supply arbitrary strings. Authentication restricts who can send requests; it does not stop input data from becoming SQL syntax. Authorization also needs separate testing: a parameterized query does not automatically stop one user from reading another user's records if tenant/owner conditions are omitted.

**Why is a disabled feature flag not enough to close a finding?** Flags can differ between staging/production, roles/tenants, or instances, or be turned back on. The SQL concatenation code still exists; conclusions must tie to a specific **artifact and active configuration**.

## 11. Hard-to-detect SQLi cases

### Input not directly from HTTP

**Second-order SQLi:** a field is received from a client today, stored in the database as text, and then used by a reporting job to concatenate SQL tomorrow. DAST at the ingestion endpoint may not observe the defect immediately, while SAST may lose dataflow across storage. You must test the full end-to-end flow with synthetic data and review how stored data is consumed later.

### ORMs that escape by default but still expose raw SQL

ORMs usually provide safe query APIs, but many libraries expose raw fragments, native queries, literal SQL, or interpolation helpers. Names like `Repository`, `QueryBuilder`, or `Prepared` do not guarantee safety. Locate where SQL text is actually constructed and parameters are bound.

### Differences across SQL dialects

Quote syntax, comments, data types, identifiers, placeholders, and multi-statement support depend on the database/driver. An SQLite example cannot be used to claim PostgreSQL, SQL Server, or MySQL behaves identically. Therefore, **unit demos prove the principle**, while regression tests on the project's real database engine/driver verify the implementation.

### Blind/inference behavior

An application may not return query data directly; responses might only indicate success/failure or indirect signals. Verification is then harder and easily confused with caching, authorization, rate limiting, or network errors. On shared environments, **do not use payloads that cause prolonged delays or heavy load** to probe paths. Prefer code review, controlled query/log assertions, fixtures showing contract differences, and tests on an isolated database.

### Connection strings and SQL privileges

Even before exploitability is known, an overly privileged DB account increases blast radius. Apply **least privilege**: read-only endpoints should use an appropriately scoped read account when architecture allows; migrations/schema/admin operations should use separate identities. Still, reducing privileges does not fix SQL interpolation and does not protect data that the account is permitted to read.

### Do not confuse SQLi with input validation defects

`page=-1`, excessive `limit`, unusual Unicode, or `'` characters can cause contract errors **without** implying SQLi. An application still needs length limits, schema checks, pagination bounds, and DoS protection even when parameterized. Verify **whether the SQL statement changes structure due to input**, not merely whether "unusual input produces a different result."

## 12. Writing regression tests for root causes

Tests are more valuable when tied to **invariants that must hold**:

1. Valid input finds the right data.
2. Input containing quotes is handled as text without breaking the parser.
3. Read-only SQLi test strings do not alter the logic of bound queries.
4. Sort/identifier parameters outside the allowlist are rejected.
5. Any list-reading API filters by owner/tenant per policy.
6. Special raw SQL branches in exports, reports, and batch jobs are also covered.
7. Tests run against the real driver/database engine used by the service, not mocks alone.
8. When SAST rules change, TP/TN cases catch regressions in the rule itself.

### Sample regression test table

| Test | Input | Assertion |
|---|---|---|
| `REPO-01` | `Monthly` | Only the Monthly record is returned |
| `REPO-02` | `O'Reilly` | No syntax error caused by characters in data |
| `REPO-03` | Read-only probe string | SQL structure and logical condition remain unchanged |
| `REPO-04` | `sort=date` | Maps to valid column |
| `REPO-05` | `sort=unknown` | Returns validation error, raw value never enters SQL |
| `API-01` | Buyer A reads report A | Returns A's data |
| `API-02` | Buyer B reads report A | Denied, no data leaked |
| `CI-01` | Semgrep rule on SQLi-vulnerable fixture | Expected finding produced |
| `CI-02` | Semgrep rule on bound query | No finding of the defined type |

Avoid tests that only assert `200`/`500` without checking **data and SQL semantics**. If an app returns HTTP `200` containing an error JSON payload, status assertions alone will misclassify results.

### Criteria to mark a fix complete

- **Code:** input is not interpolated into SQL text, or identifiers are selected from a trusted mapping with permission checks.
- **Tests:** the case that previously reproduced the issue now fails safely; valid functional cases still pass.
- **Database:** binding is verified with the real driver/engine and the query has no excessive privileges.
- **Runtime:** the new artifact from the exact commit is deployed to the target environment.
- **Evidence:** SAST/DAST reports are updated with an owner and documented unverified limitations.

## 13. Integrating SQLi verification into CI/CD

A pipeline can be tiered instead of running heavy active scans on every pull request:

```mermaid
flowchart LR
    A["Pull request"] --> B["Semgrep / CodeQL + rule tests"]
    B --> C["Build + unit/integration DB tests"]
    C --> D["Deploy staging + seed fixtures"]
    D --> E["API journey + ZAP discovery"]
    E --> F["Security tests / authorized active scan"]
    F --> G{"Coverage + finding gate pass?"}
    G -->|No| H["Fix code, config, or tests"]
    H --> B
    G -->|Yes| I["Promote release"]
```

### PR tier: early defect detection

- Run SAST on source, prioritizing taint rules from HTTP/job sources → query execution sinks.
- Test custom Semgrep/CodeQL rules with positive and negative fixtures.
- Unit-test repositories with bound queries and sort/identifier allowlists.
- Monitor additions of raw SQL APIs, query builders, or new DB libraries.

### Integration tier: proving semantics

- Use a test container/in-memory DB with synthetic data and least privilege.
- Verify query results, control paths, and transaction rollback where needed.
- Use the application's real database/driver version for cases needing exact semantics.
- Test authorization separately without relying on a single account.

### Staging tier: verifying real requests

- Deploy the exact artifact and seed fixtures by role and tenant.
- Have ZAP discover endpoints/scope; verify auth health and confirm real test requests reach controllers.
- Run active scans only when approved; enforce rate limits, budget, action exclusions for writes, and stop conditions.
- Reproduce findings with evidence, recording time-bounded exceptions if needed.

### Quality gates are more than "0 alerts"

| Situation | Handling |
|---|---|
| Verified SQLi on reachable endpoint | Block promotion per policy, fix root cause |
| SAST finds raw SQL without reproduction yet | `NEEDS_VERIFICATION`, assign owner and investigation plan |
| SAST false positive with proof of prepared binding | Refine rule or narrow suppression, keep TN fixture |
| ZAP fails to log in, requests only return `401` | `SCAN_INCOMPLETE`; do not treat as a clean scan |
| Scanner error or CodeQL DB missing modules | `SCAN_FAILED`/coverage gap, do not report 0 findings |
| Staging DB has production data or lacks rollback | Stop testing, fix environment before continuing |
| Query fixed, tests pass, artifact deployed | Can mark `FIXED` after readback evidence |

**Securing artifacts:** ZAP request history can contain cookies/tokens; Semgrep/CodeQL reports can contain code snippets and sensitive literals. Restrict access, redact data, avoid storing real payloads/request bodies or database records in tickets, and enforce appropriate retention limits.

## 14. Capstone lab: report search API

**Hypothetical scenario:** A Spring service exposes `GET /api/reports?q=...&sort=...` to buyers and admins. The `reports` table contains data for two tenants in a staging database. SAST detects `ReportRepository.findUnsafe` using string concatenation, while ZAP reports no SQLi alerts. A developer says "we used JdbcTemplate so it's safe."

### Task 1 — Define threat model and scope

Document the sources of `q`/`sort`, repository sink, callable roles, feature flags, artifact, database engine, and DB account. Use only staging fixtures: buyer A, buyer B, tenant A/B, and three synthetic records. State explicit exclusions (production, write operations, partner APIs).

### Task 2 — Inspect code before testing

Verify whether `q` is concatenated into raw SQL or bound, and whether `sort` is chosen from an allowlist or concatenated directly. Inspect the `ReportRepository` wrapper and the `JdbcTemplate` overload being called. If native JPA queries exist, inspect the positions of SQL text and bound parameters.

### Task 3 — Build oracles

Create controls for searching an existing title, a non-existent title, and a title containing a quote. Use the SQLite demo in Section 4 to understand the difference between raw and bound queries. On staging, run only non-destructive owner-approved scenarios and record synthetic fixture IDs/counts.

### Task 4 — Run scoped SAST/DAST

- Run a Semgrep rule finding HTTP input → raw JDBC calls; confirm TP/TN with fixtures.
- Inspect CodeQL code flows if the query suite produces findings; check extracted modules.
- Use ZAP proxy to confirm search requests enter the app after login; if the scan yields no alerts, analyze coverage and endpoint reachability before concluding.
- Do not place real data or passwords in reports; record only route templates, rule IDs, results, and redacted evidence.

### Task 5 — Remediate and regression-test

Parameterize `q`, allowlist `sort`/direction, and ensure tenant filtering is enforced server-side. Run unit/integration tests against the real DB driver, ALLOW/DENY API tests, and re-scan with SAST/DAST under approved conditions. Record before/after results on the same fixtures.

### Task 6 — Complete a verification record

| Field | What to record |
|---|---|
| Finding ID | Rule/query ID, CWE-89, file/line |
| Input source | HTTP `q` or `sort`, role, and content type |
| SQL sink | Method/argument holding SQL text, driver, ORM |
| Artifact | Commit + image/build digest |
| Reachability | Verified route, flag, auth, role/tenant |
| Control | Binding, identifier allowlist, DB least privilege |
| Oracle | Test ID, fixture counts, expected and actual results |
| DAST evidence | Method + route template, status, request correlation ID |
| Conclusion | Confirmed / Needs verification / False positive / Fixed |
| Limitations | Unchecked paths, other environments, other dependencies |
| Owner | Person responsible for fixing and retesting |

### Self-check questions

1. **Is putting input into a `PreparedStatement` automatically safe?** Only for data **bound in the proper positions**; SQL text built beforehand via string concatenation remains dangerous.
2. **Can banning single quotes replace binding?** No. It is error-prone and breaks valid data.
3. **Does SQLi only occur in login forms?** No. Search, sort, export, batch jobs, message handlers, and second-order data can all contain sinks.
4. **If ZAP reports no SQLi, is CodeQL a false positive?** No. You must confirm the scanner reached the right endpoint/auth/branch and used an appropriate oracle.
5. **Does using an ORM make an app immune to SQLi?** No. ORMs can expose raw/native queries and unsafe interpolation.
6. **`sort` is a column name—can it be bound as a value?** Typically no; use an identifier allowlist and trusted mapping.
7. **SQLi is fixed, but buyer B can still read report A. Have all tests passed?** No. That is an independent authorization defect requiring ALLOW/DENY tests and a fix.
8. **Why test against the real database engine?** SQL dialect, driver, placeholders, and parser behavior can differ from the SQLite demo.
9. **Is an HTTP 500 on unusual input proof of SQLi?** No. It could be validation or another exception; you must prove query semantics.
10. **Should you run active scans against production for final proof?** Not by default. Only with separate authorization and impact assessment; this lesson uses isolated environments and non-destructive testing.

## 15. Checklist before closing an SQLi finding

- [ ] Untrusted source, dataflow path, and specific SQL sink identified.
- [ ] Distinguished SQL text from bound values, identifiers, sort/filters, and stored procedures.
- [ ] Tested on a synthetic/in-memory database or isolated staging within approved scope and authorization.
- [ ] Valid control case, empty-result case, and boundary cases included; oracle does not rely solely on HTTP status.
- [ ] No data modification/deletion, intentional query delays, or out-of-scope data collection performed.
- [ ] Role, tenant, feature flag, code artifact, and DB privileges checked to assess reachability/impact.
- [ ] SQL parameter binding actually applied by the driver at data positions.
- [ ] Input-driven identifiers and sort/direction use allowlists; validation is not mistaken for a universal sanitizer.
- [ ] Regression tests exist using the appropriate driver/database, not just the SQLite demo.
- [ ] Semgrep/CodeQL rules/queries have TP/TN fixtures and do not overlook wrappers/raw SQL APIs.
- [ ] ZAP has proof of reaching the endpoint with valid auth; failed scans are recorded separately.
- [ ] Report contains no tokens, cookies, real data, or out-of-scope payloads; stored with proper access/retention.
- [ ] False positive, Needs verification, Conditionally unreachable, Accepted risk, and Fixed are classified by evidence.
- [ ] CI/CD includes quality gates for scanner health, test coverage, verified defects, and time-bounded exceptions.

**Conclusion:** SQL injection is not a problem of "input containing weird characters," but of **data being interpreted as SQL syntax**. SAST via Semgrep/CodeQL helps locate source-to-sink paths and suspect code; DAST via ZAP or API tests helps verify runtime behavior on the running application, provided auth, fixtures, and scanner coverage are properly configured. Reliable verification always combines **an isolated environment, comparative oracles, query/binding evidence, safe boundaries, and regression tests**. By fixing root causes at the sink and integrating tests into CI/CD, teams can reduce both SQLi risk and false alerts without running harmful tests on live systems.
