# What Is SQL Injection?

> **Chapter:** SQL injection  
> **Lesson:** What is SQL injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — exploring injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax. The module covers SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-specific defenses.

## Learning Objectives

After completing this lesson, learners can:

1. Explain **SQL injection (SQLi)** using the concept of the boundary between input data and query syntax.
2. Identify untrusted data sources, paths to SQL statements, and vulnerable *sinks*.
3. Distinguish common forms of SQLi and understand the limitations of each classification.
4. Illustrate the difference between **SQL string concatenation** and **parameterized queries** on a simple scenario.
5. Apply core defenses: bind parameters, allowlists for dynamic structures, least-privilege DB accounts, validation, and regression testing.
6. Distinguish SQLi from validation errors, object authorization errors, NoSQL injection, and other interpretation contexts.

## 1. Definition of SQL Injection

**SQL injection** is a vulnerability that occurs when an application includes untrusted data in a SQL statement in a way that causes the database to **interpret part of the data as query syntax or logic** instead of treating the entire input as a value.

For example, an application wants to find a customer by email:

```sql
SELECT id, email
FROM customers
WHERE email = 'alice@example.test';
```

In this feature, the structure `SELECT ... FROM ... WHERE email = ...` is decided by the application; the email entered by the user should only be the **value to compare against**.

A risky way to construct the SQL statement is to concatenate user text directly into SQL:

```python
sql = "SELECT id, email FROM customers WHERE email = '" + email + "'"
```

If `email` contains a quote or a structure carrying SQL meaning, the concatenated query may carry logic different from the original design. At that point, the application has allowed the **data → query code boundary** to be broken.

Key point: **a string containing special characters is not SQL injection by itself**. SQLi requires a path that carries that data into a place where the SQL parser can understand it as query syntax. Data with the same content, if bound properly as a parameter, remains an ordinary value.

## 2. Visualizing the Boundary Between Data and Syntax

```text
[HTTP / API / form / file / database / message queue]
                      |
                      v
               Untrusted input
                      |
                      v
               Controller / service
                      |
            +---------+----------+
            |                    |
            v                    v
  Concatenate text into SQL  Parameterized query
            |                    |
            v                    v
  SQL parser may interpret   SQL parser receives query
  input as syntax            structure decided by code
            |                    |
            v                    v
  SQL injection risk         Values are bound separately
                                 |
                                 v
                           Intended query execution
```

Related concepts:

- **Source:** where data is controlled by a user or an external system, such as URL parameters, JSON bodies, cookies, headers, CSV imports, file names, third-party responses, or previously stored data.
- **Dataflow:** processing steps, type conversions, normalization, DB storage, queueing, and passing through helpers before the SQL statement is formed.
- **Sink:** the call that constructs/executes SQL, such as `execute(sql)`, `query(sql)`, ORM raw SQL, or dynamic SQL in a stored procedure.
- **Interpreter:** the DBMS SQL parser and execution engine. Queries can differ in syntax and capabilities across PostgreSQL, MySQL, SQL Server, SQLite, Oracle, and others.
- **Trust boundary:** the boundary where a value decided by an untrusted party is granted control semantics it is not permitted to have.

A value that has passed UI validation or has already been stored in the database is **not automatically trusted**. The source can be very far from the sink, especially in multi-layered legacy systems and batch jobs.

## 3. Simple Example: How Does a Query Change Meaning?

Suppose the application has a `customers` table with three rows:

| id | email |
|---|---|
| 1 | `alice@example.test` |
| 2 | `bob@example.test` |
| 3 | `carol@example.test` |

The functional goal is to return the record matching the requested email.

### 3.1. Unsafe Approach: SQL String Concatenation

```python
def find_customer_unsafe(conn, email):
    sql = "SELECT id, email FROM customers WHERE email = '" + email + "'"
    return conn.execute(sql).fetchall()
```

With the input `alice@example.test`, the concatenated query is:

```sql
SELECT id, email
FROM customers
WHERE email = 'alice@example.test';
```

So far, everything appears to work normally. However, in intentionally crafted sample data for illustration, suppose the email value controlled by the sender is:

```text
' OR '1'='1
```

The resulting SQL statement will look like:

```sql
SELECT id, email
FROM customers
WHERE email = '' OR '1'='1';
```

The `'1'='1'` clause is a true condition; therefore, the `WHERE` condition can evaluate to true for every row, causing the query to return more records than intended. This is a **conceptual example in a learning environment** showing that data has become *SQL conditional structure*. Specific exploitability depends on the query, DBMS, execution API, and DB privileges.

Note: the example does not require running a second SQL command or accessing the network. A SQLi vulnerability can simply be **changing the meaning of the currently running query**.

### 3.2. Safe Approach: Bind Parameters

With Python's `sqlite3`:

```python
def find_customer(conn, email):
    return conn.execute(
        "SELECT id, email FROM customers WHERE email = ?",
        (email,),
    ).fetchall()
```

Here `?` is a **placeholder** representing a single value. The driver passes the SQL statement and the parameter set using its binding mechanism. The contents of `email`, including quotes, SQL-like operators, or other special characters, are used as **a single value** to compare against the `email` column.

If the illustrative string above is passed through `email`, the query still only searches for a customer whose email **matches that entire string exactly**. The value cannot create an additional `OR` clause inside the SQL structure.

### 3.3. Illustration by Parse Time

```text
String concatenation (risky)
----------------------------
Query text = fixed SQL part + INPUT + fixed SQL part
                                 |
                                 v
                     DB parses the entire string
                     as a single SQL statement

Bind parameter (defense)
------------------------
Query text = SELECT ... WHERE email = ?
Parameter  = INPUT
              |
              v
         Driver/DB treats INPUT as a value
         at the placeholder position, not
         part of SELECT/WHERE/OR syntax
```

**Takeaway from the example:** the cause of SQLi is not the quote in the email, but **concatenating input into statement text**. The primary remediation is the parameterization API appropriate for the driver/DBMS in use.

## 4. What Consequences Can SQLi Cause?

Consequences depend on the DB account's privileges, query structure, data in the DB, whether the application displays errors/results, and protections at other layers.

| Impact Category | Example Consequence | Influencing Conditions |
|---|---|---|
| **Information disclosure** | Reading records outside the user's allowed scope; extracting sensitive information | The query logic can be altered and the DB account can read the data |
| **Query result distortion** | Bypassing filters, searches returning extra rows, incorrect reports | Data controls conditional clauses or query structure |
| **Login check bypass** | Custom authentication logic returns the wrong record | Application uses unsafe SQL queries and improperly trusts the result |
| **Data modification/deletion** | Unintended updating or deleting of records | Injection point and DB privileges permit write operations |
| **Service disruption** | Overly expensive queries, resource locking, or application errors | DB has to process altered or costly queries |
| **Extended impact** | Using special privileges or DB features beyond application needs | DBMS/configuration has corresponding capabilities and the DB account has high privileges |

Not every SQLi allows reading the entire database, running multiple SQL statements, or executing OS commands. These capabilities vary by DBMS, connector, permissions, and enabled features. When assessing a vulnerability, it is necessary to demonstrate **the data path, the ability to alter the query, and the actual impact level**.

## 5. Common Types of SQL Injection

There are several ways to classify SQLi. A common approach looks at the **result observation channel**:

### 5.1. In-band SQL Injection

The attacker influences the query and receives information through the **same response channel** of the application—for example, a response displaying an abnormal list of records or detailed SQL errors. Commonly mentioned under this category:

- **Error-based:** DB error messages reveal structure or data that aids inference.
- **Union-based:** the query structure allows combining results from another query according to the corresponding SQL rules.

**Not displaying SQL errors** must not be treated as eliminating SQLi. Turning off error details only reduces leaked information; it does not fix the data path to the sink.

### 5.2. Blind SQL Injection

The application does not directly return the results of the altered query, but may still leak differences through **observable behavior**. Two commonly discussed forms are:

- **Boolean-based:** responses differ when a condition evaluates to true versus false.
- **Time-based:** response processing times differ because the query triggers time-consuming behavior.

Classification helps understand detection methods, but the root cause remains data being interpreted as SQL syntax. An endpoint that returns no raw DB data can still suffer from SQLi.

### 5.3. Out-of-band SQL Injection

Certain scenarios and DBMSs have functionality to generate interactions outside the normal HTTP channel. If controlled SQL can trigger such an interaction, information may be observed through **another channel**. This depends on DBMS features, privileges, and network rules; it is not a default characteristic of every SQLi.

### 5.4. First-order and Second-order

This is a **different** classification axis from in-band/blind/out-of-band:

- **First-order:** untrusted input reaches a vulnerable sink within the same processing flow or shortly thereafter.
- **Second-order (stored SQLi):** input is stored safely beforehand, but **when read back**, code unsafely concatenates the stored content into another SQL statement.

Example:

```text
Request → save displayName using a prepared statement
                       |
                       v
                Database record
                       |
             Reporting job the next day
                       |
                       v
           Read displayName and concatenate
           into dynamic SQL (risky)
```

Data already residing in the DB does not automatically become trusted data. Every place it is **used** must protect it appropriately for the sink.

## 6. Untrusted Data Sources Often Overlooked

Applications easily focus on forms and bodies, but SQLi can originate from many places:

| Source | Example | Common Risk |
|---|---|---|
| Path parameter | `/orders/{orderId}` | Concatenating `orderId` into `WHERE` or `ORDER BY` |
| Query parameter | `?sort=created&filter=active` | Putting client-chosen column names/operators directly into SQL |
| Request body | JSON fields `email`, `search` | String concatenation into search or update statements |
| HTTP header/cookie | Host, User-Agent, session value | Logging then feeding back into reporting queries; concatenating into SQL during handling |
| Imported files | CSV, JSON, XLSX | Person/column names from files used directly in bulk queries |
| Stored database data | profiles, notes, report names | Second-order SQLi when a job reads them back and builds dynamic SQL |
| Message queue/webhook | Partner-submitted payloads | Consumers bypass public API validation and concatenate queries |
| LLM/agent-generated content | Suggested column names/queries | Application trusts generated content and executes raw SQL with privileges |

All of these places can contain valid data; the issue is **how data is transferred to SQL**. Inputs arriving from internal services or caches also require examining their origin and actual control boundaries.

## 7. Why Validation Alone Is Not Enough

Suppose a user's name `O'Reilly` is valid data. If the application concatenates it directly into SQL text, the quote can break query structure even though the user has no malicious intent.

Conversely, a string containing characters with SQL meaning remains just a value when bound properly. Therefore:

- **Validation** answers "is this value valid for the business rules?".
- **Parameterization** answers "will the DB always treat this value as data?".
- **Authorization** answers "does the caller have permission for the queried object?".
- **Least privilege** answers "how much impact can the DB account cause if a bug remains?".

Do not merely forbid quotes, semicolons, `SELECT`/`UNION` keywords, or encode input characters with a custom function. That approach struggles to cover SQL grammar and encoding/DBMS variations while breaking legitimate data.

Also do not confuse SQLi with a **validation bug**: accepting quantity `-5` is a business/validation bug if the value is only bound into the DB; it is not sufficient to call it SQLi. Conversely, "well-formatted" input can still cause SQLi when concatenated into syntax.

## 8. Primary Defense: Parameterized Queries

**Prepared statements with bind parameters** are the core defense to protect SQL positions that expect **data values**. The SQL statement contains placeholders; values are supplied via a separate driver API.

### 8.1. Python sqlite3

```python
def get_order(conn, order_id: int):
    return conn.execute(
        "SELECT id, customer_id, total FROM orders WHERE id = ?",
        (order_id,),
    ).fetchone()
```

Do not write:

```python
# Fragile and risky if order_id comes from external data.
sql = "SELECT id FROM orders WHERE id = " + str(order_id)
conn.execute(sql)
```

Even if the controller layer has already checked for an integer, continuing to bind at the sink keeps the security contract explicit and reduces reliance on caller assumptions.

### 8.2. Node.js with PostgreSQL (`pg`)

```javascript
async function getCustomer(db, email) {
  const result = await db.query(
    "SELECT id, email FROM customers WHERE email = $1",
    [email]
  );
  return result.rows;
}
```

The PostgreSQL `pg` driver uses placeholders `$1`, `$2`... for value positions. Other DB libraries have different placeholder syntaxes. Use the **driver/ORM's own mechanism**, not string concatenation simulating a "placeholder".

### 8.3. Java JDBC

```java
String sql = "SELECT id, email FROM customers WHERE email = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, emailFromRequest);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Process data in ResultSet.
        }
    }
}
```

`PreparedStatement` defines a fixed query structure; data is set using typed methods.

### 8.4. Meaning and Limitations of Parameterization

| Position in SQL | Can it be bound as a value? | Approach |
|---|---|---|
| `WHERE email = ?` | Yes | Bind email |
| `WHERE id = ?` | Yes | Bind ID |
| `INSERT ... VALUES (?, ?)` | Yes | Bind each value |
| `UPDATE ... SET name = ?` | Yes | Bind update value |
| Table name or column name | Usually **no** | Select a name defined in a server-side allowlist |
| `ASC` / `DESC` direction | Usually **no** | Map an enum to a constant keyword |
| Arbitrary SQL expression fragment | Do not use placeholders as code | Keep SQL structure decided by code/query builder |

Prepared statements separate syntax from **bound values**. They do not make an arbitrary SQL snippet that the application concatenated before preparing safe. If a SQL statement already contains structure taken from input, parameterizing other value parts does not fix that dynamic structure.

## 9. Dynamic SQL Structure: Use Allowlists and Mapping

An API needs to sort customers by name or creation date:

```http
GET /customers?sort=created&direction=desc HTTP/1.1
Host: example.test
```

Concatenating `sort` directly into `ORDER BY` can turn a client value into part of the SQL statement:

```javascript
// Avoid:
const sql = "SELECT id, display_name FROM customers ORDER BY " +
            req.query.sort;
```

Use a list of valid keys and map them to column names/keywords defined by the application:

```javascript
const SORT_COLUMNS = Object.freeze({
  name: "display_name",
  created: "created_at"
});

const SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC"
});

function sqlOrdering(sortKey, directionKey) {
  const own = Object.prototype.hasOwnProperty;
  const column = own.call(SORT_COLUMNS, sortKey)
    ? SORT_COLUMNS[sortKey]
    : undefined;
  const direction = own.call(SORT_DIRECTIONS, directionKey)
    ? SORT_DIRECTIONS[directionKey]
    : undefined;

  if (!column || !direction) {
    throw new Error("Unsupported sort request");
  }

  return column + " " + direction;
}

const ordering = sqlOrdering(req.query.sort, req.query.direction);
const result = await db.query(
  "SELECT id, display_name FROM customers " +
  "WHERE tenant_id = $1 ORDER BY " + ordering,
  [req.user.tenantId]
);
```

In the example, `ordering` is built solely from **fixed constants**. The `tenant_id` value continues to be bound. These are two distinct measures that must work together.

**Do not use dynamic identifiers unless necessary.** Many designs can replace them with separate SQL statements or predefined query builder clauses. If dynamic table/column names are genuinely required, bind them to business functionality and use a safe driver/DBMS identifier-quoting API where appropriate, alongside a server-controlled allowlist.

## 10. Searching with LIKE: Distinguishing Injection from Wildcards

An API searching names by prefix might use:

```python
rows = conn.execute(
    "SELECT id, display_name FROM customers " +
    "WHERE display_name LIKE ?",
    (prefix + "%",)
).fetchall()
```

This is a parameterized query: input cannot introduce additional SQL keywords. However, in `LIKE` syntax, `%` and `_` have **wildcard** meaning. If `prefix` contains those characters, the search semantics may be broader than "exact string match".

This is a **search pattern semantics issue**, not evidence of SQL injection when the query is properly bound.

If the feature requires literal string matching, wildcards must be handled according to DB rules and a consistent escape character must be declared. For example, with SQLite/PostgreSQL in a case using `!` as the escape character:

```python
def escape_like_literal(value: str) -> str:
    return (value
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_"))

pattern = escape_like_literal(prefix) + "%"
rows = conn.execute(
    "SELECT id, display_name FROM customers " +
    "WHERE display_name LIKE ? ESCAPE '!'",
    (pattern,)
).fetchall()
```

This example requires the DB/driver to support the corresponding `ESCAPE` syntax; test against the actual DBMS used. The key distinction is that **binding values** prevents SQLi, whereas **escaping LIKE wildcards** solves literal matching requirements.

## 11. Other Practical Scenarios

### 11.1. IN Clauses with a Variable Number of Elements

Do not concatenate a client-sent ID list into SQL text:

```python
# Avoid: SQL structure accepts a raw string from the client.
sql = "SELECT id FROM products WHERE id IN (" + ids_from_request + ")"
```

With `sqlite3`, once the server has validated the list of integers, generate placeholders matching the element count and bind each separately:

```python
def find_products_by_ids(conn, ids):
    if not isinstance(ids, list) or not (1 <= len(ids) <= 100):
        raise ValueError("Expected 1..100 product IDs")
    if any(type(x) is not int or x <= 0 for x in ids):
        raise ValueError("Invalid product ID")

    placeholders = ",".join("?" for _ in ids)
    sql = "SELECT id, name FROM products WHERE id IN (" + placeholders + ")"
    return conn.execute(sql, ids).fetchall()
```

Here, the number of `?` markers is server-generated; the **ID values are not placed into SQL syntax**. Also limit the total element count to reduce query cost and comply with driver/DBMS limits.

### 11.2. Reporting or Data Export Queries

`filter`, `groupBy`, `sort`, and `columns` features can let clients control many structural parts. Use a schema and a DSL with **allowed fields/operators/aggregates**, then compile to a query builder. Condition values remain bound; report types, tables, or aggregates are chosen from a server-controlled list.

A JSON object that "parsed successfully" is not inherently safe if passed directly into a raw SQL generator. The risk lies in **translating data into a query language with broader capabilities than the contract**.

### 11.3. Stored Procedures

A stored procedure can be invoked with bind parameters, yet the procedure itself may construct dynamic SQL via string concatenation and execute it. For instance, inside dynamic SQL code, **values** must use the DBMS's binding mechanism rather than being concatenated into the query string. SQL inside procedures must also be reviewed.

### 11.4. ORMs

ORMs generally support safe query builders when using structured APIs. However, an ORM may offer escape hatches such as `raw`, `literal`, or arbitrary SQL fragment concatenation. These spots must be reviewed like ordinary **SQL sinks**.

Do not evaluate security solely by whether a project "uses an ORM". Examine how the final query is constructed, whether input is bound, and who controls the structural parts.

### 11.5. Batch Jobs and Previously Stored Data

A `reportName` field saved safely today may be read back tomorrow by a cron job to build column names, table names, or filter statements. If the cron job concatenates the value into SQL, this is still SQLi even though no HTTP request occurs at execution time.

Fix this at the **batch job's sink**, while also tightening the data contract and cleaning malformed historical records under a controlled migration plan.

## 12. Role of DB Privileges and Defense in Depth

Parameterization protects the data/syntax boundary, yet the system still needs secure privilege design and operations.

### Least-Privilege DB Accounts

An application that only reads reports should not use a DB account with schema modification or administrative privileges. Separate read/write permissions, restrict tables/schemas, and avoid granting application accounts system privileges or features beyond operational needs.

Least DB privilege **does not fix SQLi**; it limits the extent of damage if a bug remains or if another layer is bypassed.

### Resource-Level Authorization Checks

A query can be completely parameterized yet still return data not belonging to the caller:

```python
# Query uses binding, but if the endpoint does not enforce ownership
# a user can view someone else's document by knowing the ID.
row = conn.execute(
    "SELECT id, title FROM documents WHERE id = ?",
    (document_id,)
).fetchone()
```

Defenses must verify identity-based permissions or enforce owner/tenant conditions:

```python
row = conn.execute(
    "SELECT id, title FROM documents " +
    "WHERE id = ? AND owner_id = ?",
    (document_id, current_user_id)
).fetchone()
```

This is an **authorization/IDOR/BOLA** issue, distinct from SQLi. Avoid overlooking authorization flaws simply because the query uses proper binding.

### Error Handling and Observability

SQL errors should be logged sufficiently for operators while public responses do not expose DB details, stack traces, or sensitive data. Logs must enforce length limits, secret scrubbing, and structured formatting; applications rendering logs need output encoding to avoid introducing XSS.

Terse error messages **do not prove** SQLi is fixed; query construction at the sink must be changed.

### Supporting Mechanisms

- Server-side validation: type, length, enum, range, list bounds, and business rules.
- Resource limits: query timeouts, pagination, connection quotas, and returned data limits.
- Security review for changes using raw SQL or dynamic queries.
- SAST/DAST and integration testing for paths reaching sinks.
- WAF/rate limiting can reduce certain anomalous traffic, but cannot replace parameterization.

## 13. How Does SQLi Differ from Other Injection Types?

The injection prevention module covers multiple interpreters. The mental model "data interpreted as syntax" is shared, but **the language and defenses must match the sink**.

| Category | Interpreter/Sink | Primary Defense Mechanism |
|---|---|---|
| **SQL injection** | Relational DB SQL parser | Prepared statements/bind values; allowlist dynamic structures |
| **NoSQL injection** | NoSQL DB filters/operators/pipelines | Server-constructed filters, strict schemas, operator restrictions |
| **OS command injection** | Shell or target program | Avoid shell string concatenation; executable + argv; option controls |
| **LDAP injection** | LDAP filter/DN parser | Filter-building APIs and filter- or DN-specific escaping |
| **XPath injection** | XPath expression parser | Bind XPath variables, application-managed expression structure |
| **Template injection** | Template engine | Trusted template sources; data passed via variables; restricted capabilities |
| **XSS** | Browser HTML/DOM/JavaScript interpreter | Context-aware output encoding, text APIs, sanitizers when allowing HTML |
| **Prompt injection** | LLM/agent that may interpret external content as instructions | Separate data/instruction sources, limit tool permissions, verify actions |

Do not use HTML encoding to fix SQLi, SQL quoting to fix XSS, or keyword-filtering regexes to fix prompt injection. Each sink requires **a safe API matched to its interpretation context**.

## 14. Process for Finding and Verifying SQLi in a Codebase

Investigation should focus on **dataflows and sinks**, rather than judging whether a string "looks suspicious".

1. **Enumerate SQL sinks:** query/execute calls, ORM raw queries, stored procedures, report builders, dynamic SQL, and background job code.
2. **Trace back to sources:** HTTP parameters, file data, queues, DBs, user settings, search results, and LLM/tool-generated values.
3. **Mark where SQL text is constructed:** how strings are concatenated/interpolated; which parts are values to bind, and which parts are identifiers/keywords requiring an allowlist?
4. **Inspect protection paths:** is there an actual prepared statement for values; is validation applied at the right boundary; what privileges does the DB account have?
5. **Assess impact:** can query structure be altered; which tables does the query read/write; what privileges does the user hold and is there a separate authorization layer?
6. **Reproduce in an authorized test environment:** use sample data, compare returned records and observable behavior; avoid destructive testing on real data.
7. **Remediate at the sink and run regression tests:** bind parameters, map dynamic structures, restrict privileges, and verify behavior.

Code patterns to inspect closely:

```python
# Candidate sink: value concatenated into SQL statement.
sql = "SELECT * FROM users WHERE name = '" + name + "'"
rows = conn.execute(sql).fetchall()

# Candidate sink: dynamic column directly accepts client text.
sql = "SELECT * FROM users ORDER BY " + request_sort
```

However, **not every `execute()` call is vulnerable to SQLi**. A constant query with placeholders and proper binding is safe against value injection at those positions. Conversely, a helper named `safeQuery()` can still be dangerous if it concatenates input into SQL internally.

## 15. Meaningful SQL Injection Testing

A good test suite should check **valid data**, **values with special characters**, **dynamic structures**, and **behavior on a real database**.

| Case | Expectation |
|---|---|
| Ordinary email `alice@example.test` | Finds the exact record |
| Email/name containing a quote like `O'Reilly` | Treated as data; no parser error and does not alter WHERE |
| String containing SQL-like characters/sequences | Compared only as a literal string, creates no new condition |
| `sort=name` | Maps to the correct constant column |
| `sort` outside allowlist | Rejected or applies defined default; never concatenates raw input |
| ID list of 1–100 valid elements | Generates exact number of placeholders and binds each value |
| Overly long or mistyped list | Rejected with contract error |
| `LIKE` with `%` and `_` | Matches specification: intentional wildcards or literal search |
| Stored procedure with special input | Dynamic SQL inside still binds/escapes structure appropriately |
| DB data read back by a job | Does not produce second-order SQLi |
| Valid ID but wrong caller permissions | Does not return out-of-scope data |
| DB error occurs | Public response does not leak stack traces/secrets |

### Behavior Test Example Using SQLite

The Python snippet illustrates a small test with sample data. It uses **parameterized queries**; there is no need to build an unsafe query to verify the defense:

```python
import sqlite3

def test_email_is_always_a_value():
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute(
            "CREATE TABLE customers (id INTEGER, email TEXT)"
        )
        conn.executemany(
            "INSERT INTO customers (id, email) VALUES (?, ?)",
            [(1, "alice@example.test"), (2, "bob@example.test")]
        )

        def find_customer(email):
            return conn.execute(
                "SELECT id FROM customers WHERE email = ?",
                (email,)
            ).fetchall()

        assert find_customer("alice@example.test") == [(1,)]
        assert find_customer("O'Reilly") == []
        assert find_customer("' OR '1'='1") == []
    finally:
        conn.close()
```

The test demonstrates the invariant: **input shaped like a SQL condition still cannot change the query structure**. For real projects, test through the same repository/driver and call path used by the production application, rather than testing a standalone helper in isolation.

### Why Regex/Blacklist Testing Alone Is Not Enough

A test confirming that `'` is blocked does not prove the system is safe against other inputs, and it can break legitimate names. Tests should verify **actual query behavior and permissions**: returned record counts, tenant scope, `UPDATE`/`DELETE` statements not being broadened, and information not leaking via responses.

## 16. Common Misconceptions

### "SQL injection only happens in login screens"

False. Any feature building SQL from untrusted sources can be at risk: search, filtering, reporting, export, administration, internal APIs, or background jobs.

### "If input is validated as numeric, SQLi is no longer an issue"

Type checks satisfy the data contract, yet bind parameters remain the safe design at the sink. Moreover, other inputs such as column names, sort directions, or keywords may remain uncontrolled.

### "Just escaping single quotes is enough"

Manual escaping depends on the DBMS, encoding, string/identifier context, and configuration. Prepared statements/bind values are the primary mechanism for values. For unbindable structures, use allowlist mapping.

### "Stored procedures or ORMs block all SQLi by default"

Stored procedures can contain string-concatenated dynamic SQL; ORMs have raw SQL and literal APIs. You must inspect the final SQL statement and how data enters it.

### "Hiding DB errors makes exploitation impossible"

Blind SQLi can be observed through behavioral or timing differences; disabling detailed errors only reduces information leakage. Query construction must be fixed.

### "Data stored in the DB is trusted"

Second-order SQLi emerges when data is written safely but reused unsafely at another sink.

### "A WAF blocking dangerous strings is enough"

A WAF can mitigate some attack patterns, yet it does not understand full application semantics, encoding variants, or internal data sources. Code must bind parameters and control structure.

### "An input causing a SQL error is definitely SQL injection"

A syntax error can signal unsafe query construction, yet you must verify **the data path and the ability to alter SQL meaning**. Do not jump to conclusions from a single error or a quote in logs alone.

## 17. Implementation and Review Checklist

- [ ] Untrusted sources and all SQL sinks are identified, including ORM raw queries, stored procedures, and batch jobs.
- [ ] Every value in `WHERE`, `INSERT`, `UPDATE`, or other conditions is bound via the driver/query builder API.
- [ ] Dynamic identifiers and keywords (column/table names, `ORDER BY`, sort direction) come from server-side constants/allowlists.
- [ ] Keyword blacklists or custom quote escaping are not used instead of prepared statements.
- [ ] Server-side validation enforces type, length, enum, range, element count, and business constraints.
- [ ] Object, owner, and tenant authorization is checked independently of SQLi.
- [ ] DB accounts follow least privilege with appropriate resource limits.
- [ ] Error handling does not expose DB details/secrets; logs are safe and provide sufficient observability.
- [ ] Tests cover valid data with special characters, dynamic structures, `LIKE` wildcards, and out-of-contract inputs.
- [ ] Tests cover second-order injection when data is stored and later reused by another job/consumer.
- [ ] Integration tests verify records and side effects on the actual DBMS/driver.
- [ ] Supporting measures like WAF, rate limits, and SAST do not replace sink-level protection.

## 18. Summary

**SQL injection occurs when an application lets untrusted data participate in defining SQL structure or logic.** A query that works normally with typical inputs can still be vulnerable to injection if constructed by string concatenation and sent to the SQL parser.

The most important defense is **parameterizing queries and binding data via the driver's mechanism**, combined with **allowlists for dynamic SQL structure**, business validation, authorization, and least-privilege DB accounts. Data must be traced across all sources—including previously stored values—and tested for **actual query behavior**. This technique reflects the core principle of the injection prevention module: **data must remain data and must never become executable statements or instructions**.
