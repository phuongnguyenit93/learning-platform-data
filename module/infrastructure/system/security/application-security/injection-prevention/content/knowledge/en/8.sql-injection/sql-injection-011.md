# SQL Injection via Headers: When HTTP Metadata Becomes SQL Syntax

## 1. Overview and Lesson Objectives

**SQL injection via HTTP headers** occurs when values taken from HTTP request headers are passed by an application, middleware, or downstream job into a SQL statement in a way that lets the database **interpret data as query syntax**. Entry points are not limited to forms, query parameters, or request bodies: browser names, referrer URLs, declared IP addresses, request correlation IDs, or custom headers can all carry untrusted data.

This lesson belongs to the **SQL injection** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module, which explores injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax. The module's shared principles span SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, alongside parameterization, output encoding, and context-specific defenses. This lesson specifically analyzes **HTTP headers as a source for SQL injection**, covering direct risk, risks when data is stored and later reused (*second-order SQL injection*), trust boundary checks, and defenses at SQL sinks.

After studying this lesson, you will be able to:

- Explain why HTTP headers are **not inherently trustworthy** even though browsers, reverse proxies, CDNs, or internal services routinely send them.
- Trace the path **header → framework/proxy → database or log/queue → SQL sink**.
- Distinguish SQL injection via headers from header injection/CRLF and authorization flaws caused by trusting headers mistakenly.
- Convert code that concatenates headers into SQL into **prepared statements** or appropriate binding APIs.
- Design tests verifying that characters in headers are stored/searched as data without altering queries or permission scope.

## 2. Are HTTP Headers Truly Server-Controlled?

An HTTP request can carry headers such as:

~~~http
GET /products HTTP/1.1
Host: shop.example
User-Agent: ExampleClient/1.0
Referer: https://portal.example/catalog
X-Request-ID: trace-123
X-Tenant-ID: tenant-a
~~~

Headers carry metadata for connections, content, and applications. However, **most headers in a request can be customized by the client**, even when ordinary browsers generate them automatically. A script or HTTP client can send values completely unlike a browser. Headers **added or overwritten** by a proxy are trustworthy only under specific network, identity, and configuration conditions; never infer origin merely from a header's name.

Examples:

| Header | Common Usage | Risk When Put Into SQL |
| --- | --- | --- |
| `User-Agent` | Client analytics, diagnostics, bot analysis | Logs and analytics may concatenate values into `INSERT` or dynamic `SELECT`. |
| `Referer` | Traffic source and campaign analytics | Self-declared URL fields may be stored and reused in reports. |
| `X-Forwarded-For` | Proxy IP chain | Client-supplied chains can be spoofed if proxy boundaries are misconfigured. |
| `X-Real-IP` | IP address forwarded by certain proxies | Carries no guarantee if trusted directly from clients. |
| `X-Request-ID` / `X-Correlation-ID` | Correlating logs and events | IDs passed into lookup or join queries. |
| `X-Tenant-ID` / `X-Account-ID` | Tenant hints or context depending on architecture | Can cause both SQL injection and broken access control if self-declared values are trusted. |
| `Authorization` | Request authentication | Tokens must be verified; never concatenate tokens into SQL or raw logs. |
| `Cookie` | Sessions, app preferences | Cookie values remain client-side data, not trusted SQL syntax sources. |

A header can be valid per HTTP syntax yet still contain quotes, percent signs, Unicode, or characters meaningful to another parser. **The HTTP parser only determines header boundaries**; it does not ensure values are safe for SQL.

## 3. Mechanism: Source, Transformation, Sink, and Execution Privileges

SQL injection becomes an issue only when a path exists from **data controlled by an untrusted source** to **a SQL sink that fails to separate data and syntax**.

~~~mermaid
flowchart TD
    C["Client sends HTTP header"] --> P["Proxy / gateway / framework"]
    P --> A{"Application handles header"}
    A -->|"Immediate use"| Q["Concatenate header into SQL string"]
    A -->|"Store / emit event"| L["Log / DB / queue"]
    L --> W["Worker / analytics / audit dashboard"]
    W --> Q
    Q --> DB["SQL parser executes altered syntax"]
    A -->|"Bound value"| S["Prepared statement / parameterized API"]
    W -->|"Bound value"| S
    S --> D["SQL shape controlled by application"]
~~~

To assess real risk, determine:

1. **Source:** which API reads the header? Was it created, modified, or forwarded verbatim by a proxy? Who can send or alter it?
2. **Transformation:** is the value trimmed, decoded, normalized, re-parsed, concatenated, logged, or passed through events?
3. **Sink:** is SQL built via string concatenation, interpolation, raw query APIs, dynamic SQL in stored procedures, or proper binding?
4. **Privileges:** which tables can the database account read or update? Are there tenant partitions or access policies?
5. **Consequences:** how could returned record sets, audit history, transaction states, or user data be altered?

Simply storing a header in a database **is insufficient to conclude SQL injection**. Writing with a prepared statement is safe for that write; a vulnerability may emerge later when a worker reads the value back and concatenates it into another SQL statement.

## 4. Direct SQL Injection via Headers

Suppose a service logs traffic statistics and wants to store the client name in `User-Agent`. Below is an **unsafe** illustrative snippet:

~~~python
from flask import request

user_agent = request.headers.get("User-Agent", "")

# UNSAFE: header resides inside SQL text.
sql = (
    "INSERT INTO request_logs (user_agent) "
    "VALUES ('" + user_agent + "')"
)
db.execute(sql)
~~~

A normal `User-Agent` like `ExampleClient/1.0` produces a statement that looks fine. Yet if the value contains a single quote, SQL can become syntactically invalid; if it contains fragments meaningful to the SQL parser, statement structure can be affected. This does not depend on whether input came from the body or a header: **the flaw is how the application constructs SQL**.

### 4.1. Fixing with Parameter Binding

Example with Python `sqlite3`:

~~~python
from flask import request

user_agent = request.headers.get("User-Agent", "")

if not isinstance(user_agent, str):
    raise ValueError("Invalid User-Agent")
if len(user_agent) > 512:
    raise ValueError("User-Agent too long")

db.execute(
    "INSERT INTO request_logs (user_agent) VALUES (?)",
    (user_agent,),
)
db.commit()
~~~

In this code:

- SQL text **never changes** with header contents.
- `?` is the driver's placeholder; the value passes separately in a tuple.
- Length validation helps cap storage and resources, yet **is not the primary defense against SQL injection**.
- Pair this with request/header size limits at the web server/proxy and avoid logging unnecessary sensitive info.

**Never solve this by stripping all quotes from User-Agent.** Valid values can contain quotes or special characters; if the system needs to retain exact values for analytics, use binding and sensible size policies.

### 4.2. Example in Node.js and PostgreSQL

~~~javascript
const userAgent = req.get("User-Agent") ?? "";

if (typeof userAgent !== "string" || userAgent.length > 512) {
  throw new Error("Invalid User-Agent");
}

await pool.query(
  "INSERT INTO request_logs (user_agent) VALUES ($1)",
  [userAgent],
);
~~~

In the `pg` API, `$1` is the placeholder and the array holds the value. Never use template literals or string `+` to insert `userAgent` directly into SQL text. If using MySQL, JDBC, or an ORM, pick the exact parameterized API supported by that driver.

### 4.3. When Headers Are Used for Searching, Not Only Writing

A dashboard might search requests matching a specific `User-Agent`. That is also a SQL sink:

~~~python
def find_log_entries(db, selected_agent):
    return db.execute(
        """
        SELECT id, created_at, user_agent
          FROM request_logs
         WHERE user_agent = ?
         ORDER BY created_at DESC
         LIMIT 100
        """,
        (selected_agent,),
    ).fetchall()
~~~

`selected_agent` may arrive from an internal UI or be read back from the database. **Internal origin does not remove the need for binding**; a value stored by a safe query can be retrieved and fed into another sink.

## 5. Second-Order SQL Injection via Logs and Analytics

An especially easy-to-miss path is the **log pipeline**:

1. The API receives a client-controlled `User-Agent`, `Referer`, or `X-Request-ID`.
2. The application saves the header to a database or sends it to a queue using a safe API.
3. A worker, reconciliation job, or analytics page reads that value.
4. At that later step, the program concatenates the value into new SQL to filter, aggregate, or join data.
5. The SQL parser processes a statement influenced by the original header content.

~~~python
# Step 1: Safe write.
db.execute(
    "INSERT INTO request_logs (referer) VALUES (?)",
    (request.headers.get("Referer", ""),),
)
db.commit()

# Step 2: A worker reads back stored data.
stored_referer = db.execute(
    "SELECT referer FROM request_logs WHERE id = ?",
    (log_id,),
).fetchone()[0]

# UNSAFE: data from DB is trusted as SQL-safe.
report_sql = (
    "SELECT COUNT(*) FROM request_logs "
    "WHERE referer = '" + stored_referer + "'"
)
count = db.execute(report_sql).fetchone()[0]
~~~

The fix in the worker remains **binding**:

~~~python
count = db.execute(
    "SELECT COUNT(*) FROM request_logs WHERE referer = ?",
    (stored_referer,),
).fetchone()[0]
~~~

Key point: **a safe `INSERT` does not guarantee subsequent `SELECT` queries are safe**. Headers retain untrusted provenance even after passing through databases, queues, caches, or centralized logs.

### Other Delayed Processing Paths

| Path | When Does a New SQL Sink Appear? | Control |
| --- | --- | --- |
| `User-Agent` → stats table → weekly report | Worker filters by client name or browser group. | Bind when querying reports; allowlist group/sort fields. |
| `Referer` → event → data warehouse | ETL generates dynamic SQL or merge statements. | Use structured loading/binding APIs and fixed query templates; validate schema. |
| `X-Request-ID` → audit store → lookup screen | Operator opens a request ID via lookup. | Bind ID; restrict log-viewing permissions. |
| `X-Tenant-ID` → queue → billing processor | Consumer decides which table or tenant to access. | Verify tenant context independently; never concatenate table names from headers. |
| Header → CSV export → batch SQL import | Job turns CSV fields into SQL text. | Use structured bulk import/copy; never build SQL via string concatenation. |

In practice, the same string can also cause **XSS when rendering logs** or **CSV formula injection when exporting spreadsheets**. Those are distinct sinks requiring context-specific output encoding or format defenses; do not conflate them with SQL injection.

## 6. Proxy-Forwarded Headers to Watch Carefully

### 6.1. `X-Forwarded-For` Is Not Proof of Identity

A reverse proxy often appends or adjusts `X-Forwarded-For` to describe the address chain through proxies. Yet this header **may already exist in the request sent by the client**. Reliable client IP extraction must depend on network topology, trusted proxy lists, and chain-parsing policy; you cannot simply take the first element and treat it as truth.

Example wrong on both trust and SQL:

~~~python
# UNSAFE: blindly trusts header as real IP and concatenates into SQL.
claimed_ip = request.headers.get("X-Forwarded-For", "")
sql = "SELECT id FROM blocked_ips WHERE ip = '" + claimed_ip + "'"
rows = db.execute(sql).fetchall()
~~~

Here there are **two independent problems**:

- **SQL injection:** `claimed_ip` affects SQL text; fix with parameter binding.
- **Trust boundary:** `claimed_ip` is not automatically the real IP; obtain the address from a properly configured trusted-proxy mechanism, establish IP policies, and validate type/format.

~~~python
# Example: client_ip supplied by trusted-proxy middleware,
# never read arbitrarily from raw external headers.
client_ip = authenticated_request_context.client_ip

rows = db.execute(
    "SELECT id FROM blocked_ips WHERE ip = ?",
    (client_ip,),
).fetchall()
~~~

`authenticated_request_context` is an illustrative object for an architecture with configured trusted proxies; it is not a standard Flask API. Reliable IP extraction mechanisms depend on the framework and deployment environment.

### 6.2. Do Gateway-Overwritten Headers Become Safe for SQL?

**No.** A gateway may strip client-sent headers and replace them with authenticated values, yet those values still require binding when used as SQL values. Source authentication, permission checks, and syntactic safety are three separate tasks:

| Control | Question Answered |
| --- | --- |
| Proxy/service authentication | Which component supplied this header or metadata? |
| Validation + authorization | Does data match contract and is the principal allowed to perform the task? |
| SQL parameter binding | Does the value remain strictly data when SQL executes? |

For instance, an internal service receiving `X-Tenant-ID` from an authenticated gateway must still verify the tenant belongs to the session/user's scope while binding the tenant ID into SQL.

## 7. HTTP Header Syntax, Normalization, and Parser Differentials

Header **names** are typically compared case-insensitively, yet **values** can undergo different rules across proxies, frameworks, and applications. Common issues:

- Multiple headers with the same name: components may join values, pick the first/last, or reject, depending on header type and protocol standards.
- Header size limits: proxies may block oversized requests before application logic runs.
- Whitespace and control characters: HTTP parsers enforce specific rules, yet that does not make values safe for SQL or log output.
- Header values resembling URLs/JSON: **do not automatically decode or parse further** unless the field's contract requires it.
- Differences between gateway and backend: two tiers may interpret duplicate headers, underscores/dashes, or forwarding metadata differently.

These discrepancies can bypass policies or alter the data source seen by the application. However, **sending malformed headers does not create SQL injection by itself**. SQL injection requires a path from the final value used by the application into an **unsafe SQL sink**.

### 7.1. Distinguishing Three Commonly Confused Flaws

| Issue Name | Broken Boundary | Example |
| --- | --- | --- |
| **SQL injection via headers** | Header value → SQL syntax | `User-Agent` concatenated into an `INSERT` or `SELECT` statement. |
| **HTTP header injection / CRLF** | Data → HTTP response or proxy header syntax | String with control characters altering response header creation if API permits. |
| **Header spoofing / broken trust** | Client-declared value → identity/authority | Application trusts client-sent `X-Tenant-ID` or `X-Forwarded-For`. |

One request can trigger multiple bugs simultaneously, yet each bug demands **its proper remediation**. For example, safe HTTP response header APIs do not replace prepared statements, and prepared statements do not turn `X-Tenant-ID` into authorization proof.

## 8. Dynamic Headers Must Never Be Used as SQL Identifiers

Binding works for **SQL values**; it does not let clients choose table names, column names, or operators. A design flaw can arise from using a custom header to pick report columns:

~~~python
# UNSAFE: user picks column via header.
column = request.headers.get("X-Report-Column", "")
sql = "SELECT " + column + " FROM request_logs"
rows = db.execute(sql).fetchall()
~~~

Map predefined choices to SQL constants:

~~~python
REPORT_COLUMNS = {
    "agent": "user_agent",
    "referer": "referer",
    "time": "created_at",
}

requested = request.headers.get("X-Report-Column", "time")
if requested not in REPORT_COLUMNS:
    raise ValueError("Unsupported report column")

# Only server-defined column names are interpolated.
sql = f"SELECT {REPORT_COLUMNS[requested]} FROM request_logs LIMIT ?"
rows = db.execute(sql, (100,)).fetchall()
~~~

This provides **bounded selection**, not arbitrary permission to read any column. Role/tenant authorization checks and row caps remain mandatory. A column name passing a regex is not necessarily one the caller is authorized to read.

Similarly, if a header specifies sort direction, choose strictly `ASC` or `DESC` from an enum; if a header holds search criteria, bind every value in `WHERE`. Never insert raw headers into arbitrary SQL fragments simply because they "came from internal systems".

## 9. Layered Defensive Controls

| Layer | Specific Measures | Protection Scope |
| --- | --- | --- |
| **API design** | Avoid using headers as command languages or query fragments; define typed fields. | Reduces attack surface. |
| **HTTP ingress** | Cap header sizes, header counts, and use compliant parsers; strip untrusted forwarding metadata. | Reduces anomalous inputs and proxy differentials. |
| **Input validation** | Check types, lengths, IP/ID formats, and enums per intended use. | Enforces data contract, does not replace binding. |
| **SQL sink** | Prepared statements, parameter binding, and safe query builders; allowlist dynamic identifiers. | Stops header data from becoming SQL syntax. |
| **Authorization** | Verify actor, tenant, target, and action on the server. | Prevents unauthorized data access/writes even when queries are bound. |
| **Least privilege** | DB users hold minimal required privileges; restrict high-privilege stored procedures. | Limits blast radius if a bug remains. |
| **Logging/analytics** | Re-bind when data is read in new queries; restrict log access and encode on display. | Prevents second-order injection and downstream sink flaws. |
| **Monitoring/recovery** | Track SQL errors, abnormal result sets, unexpected mutations, audits, and reconciliation. | Enables detection, investigation, and recovery. |

**Do not rely solely on WAFs or blacklists.** Headers can traverse multiple tiers, appear in alternate encodings, or be consumed by internal workers bypassing the WAF. The most direct defense against SQL injection remains separating values from syntax at **every SQL sink**.

### 9.1. Least Privilege and Separation of Duties

If an endpoint only writes logs, the database connection for that task should not hold permissions to modify billing data or account roles. Analytics workers only need `SELECT` on appropriate views/tables; restrict DDL, administrative privileges, and unnecessary system access.

Least privilege **does not eliminate SQL injection by itself**: even a read-only query can return out-of-scope data if manipulated. Combine binding, authorization, and result caps.

### 9.2. Prepared Statements in Stored Procedures and ORMs

- A stored procedure taking parameters is not inherently safe if it concatenates parameters into dynamic SQL internally.
- ORMs typically bind standard queries, yet raw/unsafe SQL APIs or string interpolation can still cause injection.
- A user-supplied SQL fragment does not become safe merely by wrapping it inside another function call.

Code review must examine **the final code assembling SQL**, not just the initial request-receiving API.

## 10. Safe, Evidence-Based Testing of SQL Injection via Headers

Test in authorized environments with test databases and synthetic data. Start with **valid inputs containing special characters** and verify SQL keeps a fixed structure. Destructive queries against real data are unnecessary to prove a flaw exists.

| Test Case | Setup | What to Observe |
| --- | --- | --- |
| User-Agent with apostrophe | Send a client name like `O'ReillyBrowser` | Data is stored intact without causing SQL syntax errors. |
| Referer with special characters | URL containing percent signs/quotes per contract | Analytics query treats it as a value without altering conditions. |
| Missing header | Omit optional header | Code selects valid default without generating uncontrolled dynamic SQL. |
| Oversized header | Value exceeding configured limit | Rejected/capped before consuming excessive resources. |
| Duplicate headers | Send multiple values for one header in test harness | Proxy and app handle consistently per policy; no silent source switching. |
| Untrusted forwarded headers | Client self-declares `X-Forwarded-For` or `X-Tenant-ID` | Does not override auth/trusted-proxy context; SQL stays bound. |
| Second-order SQL injection | Store special-character value, then run reporting worker | Worker uses binding, never builds SQL text from stored content. |
| Dynamic identifier | `X-Report-Column` outside mapping | API rejects; never builds `SELECT` from client-declared name. |
| Cross-tenant | User A sends header hinting Tenant B | Does not read/write B's data if A lacks permission. |
| Rendered logs | Header value containing markup | Log dashboard renders safely as text without XSS. |

### 10.1. Integration Test Example with Synthetic Data

~~~text
Arrange:
  - Create 2 tenants A and B, each with separate request_logs.
  - Choose a valid User-Agent value containing a single quote.
Act:
  - Send Tenant A's request with that User-Agent.
  - Run the worker aggregating User-Agent from request_logs.
  - Attempt to query Tenant B's data using self-declared ID/tenant in headers.
Assert:
  - Header value is stored and retrieved verbatim.
  - SQL structure of INSERT/SELECT/UPDATE does not depend on header values.
  - No SQL syntax errors when handling valid inputs.
  - No unauthorized access or updates to Tenant B's data.
  - Audit logs accurately record actor, timestamp, target, and outcome.
~~~

Where driver instrumentation is available, inspect **statement shape and bound parameters** instead of looking solely at HTTP status codes. Some loggers print formatted SQL for debugging; seeing a value inside a log string **is insufficient** to conclude the driver concatenated strings at execution time.

### 10.2. Writing Useful Regression Tests

Focus on invariants:

1. Every header value reaching a SQL value slot is bound.
2. Table/column names, operators, or sort directions come from server-defined allowlists.
3. Write operations enforce permissions on real records, never trusting self-declared headers.
4. Log/queue data when reused is treated as **untrusted** at new sinks.
5. Rejected requests produce no side effects such as modifying records or emitting write events.

Complement with static analysis finding where `request.headers` or equivalent APIs flow through string concatenation to `execute`, `rawQuery`, or dynamic stored-procedure SQL. DAST/fuzzing can help, yet must be paired with checking code paths and resulting data state.

## 11. Responding When Risks or Incidents Are Discovered

If a header value is found concatenated into SQL:

1. **Identify sinks and privileges:** which queries are affected, what permissions does the DB account hold, and could out-of-scope reads/writes occur?
2. **Isolate sources:** does the value arrive directly from requests or pass through logs, queues, or data warehouses beforehand?
3. **Fix root cause:** replace dynamic SQL strings with binding or structural allowlists; do not merely add regexes/blacklists.
4. **Audit authorization:** were headers hinting tenant/IP/actor used as authority sources?
5. **Assess data scope:** trace modified records, unauthorized reads, or corrupted reports using independent evidence sources.
6. **Preserve evidence and recover:** retain needed audits/logs, restrict privileges, and perform verified recovery reconciliation.
7. **Add regression tests:** covering direct and second-order flows, including workers and internal dashboards.

Never wipe logs or bulk-reset databases before assessing incident scope; doing so destroys evidence and erases legitimate updates.

## 12. Common Misconceptions

**"Headers are browser-generated so they cannot be modified."** Many HTTP clients let callers send arbitrary headers, and headers can never be trusted solely by name.

**"No form inputs means no SQL injection."** Any value passed into SQL improperly—including headers, cookies, logs, and stored data—can be a source.

**"The proxy authenticated it, so we can concatenate the header into SQL."** Header source authentication is completely distinct from separating SQL syntax and data.

**"Just strip single quotes from User-Agent."** Blacklists corrupt valid data and do not replace binding. Use parameterized APIs at SQL sinks.

**"One safe INSERT makes data in logs safe forever."** Workers reading headers back and concatenating them into new SQL can still cause second-order injection.

**"CORS blocks SQL injection via headers."** CORS primarily governs cross-origin browser script requests and response reading; it does not block non-browser HTTP clients and does not replace backend protection.

**"A WAF inspects headers so we don't need to fix the query."** WAFs are a supporting layer; they can miss internal flows or alternate encodings. Queries still need binding.

**"SQL parameterization handles tenant permissions too."** Binding protects syntax; authorization protects objects and actions. Both are required.

## 13. Review Checklist for Endpoints Handling Headers

1. **Header source:** which HTTP request, proxy, middleware, or event supplies the field? Can clients self-declare it?
2. **Trusted proxies:** under which topology are forwarded headers stripped/overwritten/verified?
3. **Parser:** are length limits, duplicate headers, and canonicalization consistent between gateway and app?
4. **SQL values:** are all header values reaching SQL passed through driver binding?
5. **SQL structure:** are raw headers used to pick column/table names, sort directions, or SQL fragments?
6. **Stored procedures/ORMs:** are there dynamic SQL paths inside procedures, query builders, or raw APIs?
7. **Second-order:** are values stored via logs/DB/queues later reused by workers to construct queries?
8. **Authorization:** are IP, tenant, and user identity derived from verified sources rather than self-declared headers?
9. **Least privilege:** do DB accounts serving logs/reports hold restricted permissions?
10. **Output:** do logs and dashboards encode header content properly for context when displayed?
11. **Testing:** have special characters, long headers, duplicates, missing headers, cross-tenant access, and worker flows been tested?
12. **Observability:** are audits, alerts, and reconciliation sufficient to detect and verify impact?

## 14. Self-Check Questions

**Question 1.** Why can `User-Agent` be a SQL injection source even though it does not appear in the query string or body?

**Answer:** Because header values remain client-controllable. If the application turns them into SQL text via string concatenation, the SQL parser can interpret them as query syntax.

**Question 2.** Is using a prepared statement to write `Referer` into a log table enough to keep a downstream reporting job safe?

**Answer:** No. When the job reads the value back and uses it at a new SQL sink, it must continue binding or using safe query APIs. This is second-order SQL injection.

**Question 3.** Why should `X-Forwarded-For` not be trusted as the client's real IP merely because the request passed through a reverse proxy?

**Answer:** Clients can pre-populate this header; trustworthiness depends on trusted proxy configuration and how tiers process the address chain. Even when IP is accurately determined, it still must be bound in SQL queries.

**Question 4.** Can an `X-Report-Column` header be passed into a placeholder to select a column name?

**Answer:** Standard placeholders are for values, not SQL identifiers. Column names must come from an application-defined constant allowlist; verify permission to view that column.

**Question 5.** A request returns HTTP status 500 after sending a header containing a quote. Does this prove SQL injection occurred?

**Answer:** No. Errors can stem from many causes. Inspect code paths, query execution mechanisms, logs, and state in an authorized test environment. Conversely, never assume status 200 or 403 proves zero side effects occurred.

## 15. Key Takeaways

**HTTP headers are a data source, not authority to control SQL.** `User-Agent`, `Referer`, `X-Forwarded-For`, `X-Request-ID`, and custom headers can enter queries directly or via log, queue, and analytics pipelines. Whether sent by clients or forwarded by proxies, **values used in SQL must be kept separate from syntax via parameter binding**.

Effective defense requires pairing this with schema and trust-boundary checks, allowlists for SQL identifiers, actor/tenant/target authorization, least-privilege database roles, re-protecting data when reused at new sinks, and testing both results and state effects. Never confuse SQL injection via headers with HTTP header injection or header spoofing: the flaws can combine, yet **each boundary requires its own protection mechanism**.
