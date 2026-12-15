# Dangerous String Concatenation

## Learning Objectives

After this lesson, you will be able to:

- Explain why **string concatenation** to build SQL statements from untrusted data is a common root cause of **SQL injection**.
- Identify where data crosses the boundary from **value** to **SQL syntax** in `SELECT`, `UPDATE`, `DELETE`, filtering, sorting, and search queries.
- Distinguish risky string concatenation from building **fixed syntax from a server-controlled allowlist**.
- Use **parameterized queries / prepared statements**, array parameters, and driver/ORM binding mechanisms to pass values safely.
- Handle SQL positions that cannot be bound—such as table names, column names, and sort directions—by **mapping choices to permitted constants**.
- Design tests that detect SQL structure changes, ensure resource-level authorization, and limit damage when errors occur.

This lesson belongs to the **SQL injection** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. It focuses on situations where untrusted data enters a query as syntax through string concatenation and on appropriate defenses. This is a specific instance of a general application security principle: keep **data** separate from **instructions or execution languages**.

## 1. The Problem Is Not the Plus Sign, but the Data–Syntax Boundary

**String concatenation** is the operation of joining multiple strings into a new string. Joining strings by itself is not a vulnerability. A vulnerability arises when an application concatenates **data controlled by an untrusted source** into a string that the **SQL parser** will interpret as a statement.

Example in JavaScript:

~~~js
// Just normal string manipulation, does not create SQL.
const greeting = "Hello " + userName;

// SQL injection risk: email is concatenated into SQL syntax.
const sql = "SELECT id FROM users WHERE email = '" + email + "'";
~~~

In the second example, the application expects `email` to be a **search value**. However, the SQL parser receives **one complete query string** and does not know which part was originally user-entered data. If the value contains quotes, operators, or comment syntax, the SQL statement structure can be altered.

The **trust boundary** being crossed is:

~~~mermaid
flowchart LR
    A["Untrusted source\nquery, form, header, file, DB"] --> B["Concatenate string into SQL text"]
    B --> C["SQL parser\nreads entire text as syntax"]
    C --> D["Query structure can be altered"]
    A --> E["Bind parameter\npass value separately"]
    E --> F["SQL parser\nfixed query structure"]
    F --> G["Value is used only as data"]
~~~

The safe principle is to use **a query structure decided by the application**, then pass values separately via the parameterization API supported by the driver.

## 2. Illustrating SQL Injection from a Simple Query

Suppose an API looks up accounts by email and returns only active accounts.

### 2.1. Vulnerable Implementation

~~~js
// INTENTIONALLY buggy example for learning; do not use in production.
app.get("/api/accounts", async (req, res) => {
  const email = req.query.email;

  const sql =
    "SELECT id, email FROM users WHERE email = '" +
    email +
    "' AND active = TRUE";

  const result = await db.query(sql);
  return res.json(result.rows);
});
~~~

With normal input `alice@example.test`, the intended query becomes:

~~~sql
SELECT id, email
FROM users
WHERE email = 'alice@example.test' AND active = TRUE;
~~~

However, in an authorized test environment, if the email field receives the illustrative string:

~~~text
' OR 1=1 -- 
~~~

string concatenation can produce:

~~~sql
SELECT id, email
FROM users
WHERE email = '' OR 1=1 -- ' AND active = TRUE
~~~

In SQL systems supporting `--` line comments with matching syntax, the part after the comment marker may be ignored. The `OR 1=1` condition causes the result scope to differ drastically from the intended query. This illustrates **tautology-based SQL injection**: user data is turned into a logical operator and comment syntax.

Exact effects depend on the DBMS, comment syntax, how the application builds queries, and database account privileges. The example is strictly for analyzing the mechanism in a test environment; never use it to test systems without authorization.

### 2.2. Where Did It Go Wrong?

There are three key steps:

1. The application **manually places quotes** around the email value.
2. It **concatenates the raw email string** into the statement and sends the whole text to the SQL parser.
3. The SQL parser interprets every character in the statement according to SQL grammar; the boundary "implicitly expected" by the developer is no longer guaranteed.

The bug does not stem from the email containing "bad" characters. A legitimate person's name can still contain a single quote. A correct system must **store and query that valid value** without altering syntax.

### 2.3. Rewriting with Parameterization

~~~js
// PostgreSQL example with pg: values are separated from the SQL statement.
app.get("/api/accounts", async (req, res) => {
  const email = req.query.email;

  if (typeof email !== "string" ||
      email.length < 1 || email.length > 254) {
    return res.sendStatus(400);
  }

  const result = await db.query(
    "SELECT id, email FROM users WHERE email = $1 AND active = TRUE",
    [email]
  );

  return res.json(result.rows);
});
~~~

`$1` is a placeholder at a **value** position. The driver and database transmit/receive the data via parameter binding; the email string is not concatenated into query syntax. Consequently, a string containing quotes or SQL operators remains simply **an email value** to compare against.

Type and length checks enforce the API contract; the mechanism that **prevents SQL injection at value positions** is parameterization. Both are needed when inputs have business limits and processing cost constraints.

## 3. Sources That Can Introduce Dangerous String Concatenation

Input sources are not limited to `req.query` or `req.body`. All of the following values must be examined along their path to a SQL sink:

| Source | Example | Common Mistake |
| --- | --- | --- |
| Query string / form | Email, keyword, product code | Concatenating directly into a `WHERE` clause |
| Header / cookie | User-Agent, locale, tracking ID | Treating metadata as "technical" and therefore trusted |
| File upload / CSV import | File name, column headers, row values | Building SQL from values read out of a file |
| Webhook / partner API | Reference ID, status, metadata | Believing server-to-server calls are safe |
| Database / cache / queue | Previously stored display name or config | Assuming data read from DB is safe to concatenate into new SQL |
| Admin input | Sort field, report name, filter | Assuming privileged users cannot supply dangerous data |
| AI-generated content | Field names, filters, suggested SQL snippets | Executing model-generated queries verbatim without controls |

Even if data passes through many steps, its origin **does not automatically turn it** into authorized executable code. A value stored safely via parameterization can still cause **second-order SQL injection** if retrieved later and concatenated into another query.

## 4. Easy-to-Miss Concatenation Patterns

### 4.1. Concatenating Numbers Directly into SQL

~~~js
// Dangerous if userId is unvalidated and passed as a string.
const sql = "SELECT id, name FROM users WHERE id = " + req.params.userId;
~~~

Developers sometimes think "ID is a number so injection is impossible." However, URL parameters are typically received as **strings**, and clients can send content other than the expected number.

Safe direction:

~~~js
const userId = Number(req.params.userId);

if (!Number.isSafeInteger(userId) || userId <= 0) {
  return res.sendStatus(400);
}

const result = await db.query(
  "SELECT id, name FROM users WHERE id = $1",
  [userId]
);
~~~

Here we have both **numeric type validation** and **bind parameters**. If IDs need to support integers beyond JavaScript's safe integer limit, use string formatting and the driver's corresponding data type mechanism rather than coercing via `Number`.

### 4.2. Concatenating Column Names and Sort Directions

~~~js
// Risky: orderBy is part of SQL syntax.
const sql =
  "SELECT id, amount, created_at FROM invoices ORDER BY " +
  req.query.orderBy;
~~~

Even if a webpage only shows a valid dropdown, users can craft requests directly. Column names and keywords such as `ASC`/`DESC` are **syntax**, not positions that can be bound like email or ID. Do not try passing the entire `"created_at DESC"` string as a value parameter expecting the database to treat it as valid syntax.

The right approach is mapping the client's selection to **fixed SQL fragments**:

~~~js
const sortFragments = Object.freeze({
  newest: "created_at DESC",
  oldest: "created_at ASC",
  amount_high: "amount DESC"
});

const requested = req.query.sort;

if (typeof requested !== "string" ||
    !Object.hasOwn(sortFragments, requested)) {
  return res.sendStatus(400);
}

const sql =
  "SELECT id, amount, created_at FROM invoices " +
  "WHERE tenant_id = $1 ORDER BY " + sortFragments[requested];

const result = await db.query(sql, [req.auth.tenantId]);
~~~

In this example, string concatenation occurs, but the concatenated part **comes solely from constants in source code**. No arbitrary client-created SQL snippet enters the statement.

### 4.3. Concatenating Multiple Values with `join(",")`

~~~js
// Even though ids is an array, joining elements into SQL remains risky.
const sql =
  "SELECT id FROM orders WHERE id IN (" + ids.join(",") + ")";
~~~

Instead of building SQL strings from individual values, use an array parameter if the driver/database supports it. PostgreSQL example:

~~~js
if (!Array.isArray(ids) ||
    ids.length < 1 || ids.length > 100 ||
    ids.some(id => !Number.isSafeInteger(id) || id <= 0)) {
  return res.sendStatus(400);
}

const result = await db.query(
  "SELECT id FROM orders WHERE tenant_id = $1 AND id = ANY($2::bigint[])",
  [req.auth.tenantId, ids]
);
~~~

With other database engines, you may need to generate the appropriate list of placeholders and **bind each value**, rather than concatenating data directly. Empty arrays require clear semantics: they must not accidentally be interpreted as "no filter" and return every record.

### 4.4. Concatenating Optional Conditions

Some APIs allow multiple filters. Instead of concatenating field names, operators, and values from the client, keep the syntax decided by the server and append only known clauses.

~~~js
const clauses = ["tenant_id = $1"];
const values = [req.auth.tenantId];

if (typeof req.query.status === "string") {
  const allowed = new Set(["pending", "paid", "cancelled"]);

  if (!allowed.has(req.query.status)) {
    return res.sendStatus(400);
  }

  values.push(req.query.status);
  clauses.push("status = $" + values.length);
}

const sql =
  "SELECT id, total FROM invoices WHERE " +
  clauses.join(" AND ");

const result = await db.query(sql, values);
~~~

Because the **condition fragments** are server-selected constants and the `$n` part is generated solely from internal placeholder indices, this query builder still keeps data inside the `values` array. If field names or operators come from the client, they must have their own allowlists.

## 5. String Concatenation in LIKE/ILIKE: Injection and Wildcards Are Two Issues

An API searching product names by keyword might be written incorrectly:

~~~js
// Unsafe: keyword is placed between quotes in SQL text.
const sql =
  "SELECT id, name FROM products WHERE name ILIKE '%" +
  req.query.keyword +
  "%'";
~~~

The correct way is to bind the pattern value:

~~~js
const keyword = req.query.keyword;
if (typeof keyword !== "string" || keyword.length > 100) {
  return res.sendStatus(400);
}

const result = await db.query(
  "SELECT id, name FROM products WHERE name ILIKE $1",
  ["%" + keyword + "%"]
);
~~~

Subtlety: In `LIKE` queries, `%` and `_` carry **wildcard semantics** even inside a **bound value**. This is **not SQL injection**: the SQL structure remains unchanged, yet the search scope may be broader than intended.

If the requirement is "search containing literal string", the application must escape wildcard characters in the **pattern grammar**:

~~~js
function escapeLikePattern(value) {
  return value.replace(/[!%_]/g, ch => "!" + ch);
}

const pattern = "%" + escapeLikePattern(keyword) + "%";

const result = await db.query(
  "SELECT id, name FROM products WHERE name ILIKE $1 ESCAPE '!'",
  [pattern]
);
~~~

The example uses `!` as the escape character according to the PostgreSQL syntax shown. Other DBMSs may have similar but not identical syntax/capabilities. What must be distinguished is that **bind parameters protect SQL syntax**, whereas escaping wildcards protects **literal search semantics**.

## 6. Not Just SELECT: UPDATE, DELETE, and INSERT Are Also at Risk

Injection does not only expose data. When data is concatenated into write-effect SQL statements, risks can affect data integrity.

### 6.1. UPDATE with Concatenated Values

~~~js
// Unsafe: both comment and ID are concatenated into the SQL statement.
const sql =
  "UPDATE tickets SET comment = '" + req.body.comment +
  "' WHERE id = " + req.params.id;

await db.query(sql);
~~~

The safe approach uses binding and resource-level authorization:

~~~js
const id = Number(req.params.id);
if (!Number.isSafeInteger(id) || id <= 0 ||
    typeof req.body.comment !== "string" ||
    req.body.comment.length > 2000) {
  return res.sendStatus(400);
}

// owner_id illustrates one policy; real systems may use a different ACL.
const result = await db.query(
  `UPDATE tickets
   SET comment = $1
   WHERE id = $2 AND owner_id = $3
   RETURNING id`,
  [req.body.comment, id, req.auth.userId]
);

if (result.rowCount === 0) {
  return res.sendStatus(404);
}
return res.sendStatus(204);
~~~

`RETURNING id` indicates which record the operation applied to; in this model, the authorization condition is embedded directly in the update statement. When a system supports shared or group permissions, replace the `owner_id` condition with the appropriate policy.

### 6.2. DELETE Requires Permission Checks and Parameter Binding

~~~js
const result = await db.query(
  "DELETE FROM attachments WHERE id = $1 AND owner_id = $2 RETURNING id",
  [attachmentId, req.auth.userId]
);
~~~

Even if `attachmentId` has been type-checked, it must still be bound. Permission to perform a **delete** action must be checked separately from **read** permission.

### 6.3. INSERT with Text Data

User names, addresses, and note contents often contain quotes or completely valid Unicode characters. Do not concatenate manually to build `INSERT` statements; use parameters to preserve data integrity.

~~~js
await db.query(
  "INSERT INTO notes (owner_id, title, body) VALUES ($1, $2, $3)",
  [req.auth.userId, title, body]
);
~~~

In all three cases, the application's operation should be decided **before** user data is sent to the database: whether the statement is `UPDATE`, `DELETE`, or `INSERT` and which target columns are affected are server decisions, not a "SQL template" supplied by the client.

## 7. Do ORMs and Query Builders Eliminate Dangerous String Concatenation?

ORMs or query builders can reduce manual SQL concatenation, yet do not automatically prevent all SQL injection.

| Usage | Assessment |
| --- | --- |
| Using query methods with **parameter binding** for values | Primary defense approach |
| Using query builder conditions from defined fields/operators | Generally safer than manual concatenation, though API checks are needed |
| Using ORM with `raw`/`literal` expressions containing client data | Injection risk still exists |
| Passing arbitrary column names, table names, or sort directions to ORM | Requires understanding how the ORM escapes/quotes identifiers and restricting choices |
| Building a SQL string from data yourself then passing it to the ORM to execute | The ORM does not automatically make an already-concatenated string safe |

Conceptual example of a raw API:

~~~js
// RISK: raw SQL structure from the client, even when run through an ORM.
const unsafeSql =
  "SELECT id FROM users WHERE email = '" + req.query.email + "'";

await orm.executeRaw(unsafeSql);
~~~

A safer approach is using **raw APIs with binding support** provided by that library when manual SQL is needed, or a query builder that keeps conditions and values separate. API names and placeholder syntax vary across ORMs; always read the contract of the library in use.

In particular, a custom helper named `sanitizeSql` or `safeQuery` does not prove it protects SQL grammar. Look at how it builds queries and binds values, not just the function name.

## 8. Input Validation and Escaping Do Not Replace Parameterization

Three strategies are easily confused:

| Strategy | What Does It Solve? | Limitations |
| --- | --- | --- |
| **Input validation** | Checks data type, format, enum, length, range | Does not by itself separate data from SQL syntax |
| **SQL escaping** via the proper DB API | Escapes a value in a specific context | Depends on dialect, encoding, mode, and position; error-prone if done manually |
| **Parameterized query / prepared statement** | Separates values from SQL text via the driver API | Does not automatically bind table/column names or check permissions/cost |

Prefer **parameterized queries** for values. Some systems or special cases require building dynamic syntax; when doing so, constrain the **syntax itself** using an allowlist or a dedicated SQL identifier API. Do not treat "escape the entire string then concatenate into SQL" as the default pattern for new applications.

### Why Is Character Blacklisting Insufficient?

Suppose input allows quotes in person names. Stripping quotes corrupts legitimate names; trying to ban a list of SQL keywords may accidentally block normal content while missing many interpretation forms. Characters, comment syntax, and quoting rules differ across DBMSs and configuration modes.

Validation should describe **permitted data**, such as ID being a positive integer, status belonging to an enum, or keyword length at most 100 characters. Protecting the SQL parser remains the responsibility of **binding and query structure**.

### Is Every Concatenation in a Query Dangerous?

No. Joining **fixed SQL fragments** defined by the server, or generating placeholders by internal index for binding values, can be a valid way to build queries. The question to ask in review is:

> **Can a value controlled by an untrusted source appear directly inside the SQL text portion that the parser interprets as syntax?**

If yes, it must be revisited. If no, inspect the binding mechanism, authorization, and processing cost next.

## 9. Second-Order SQL Injection: Stored First, Concatenated Later

An easy-to-miss bug occurs when a value is safely stored in the database, but later used to construct another query via string concatenation.

~~~text
Step 1: User submits a report name containing special characters.
Step 2: API saves the report name via a parameterized INSERT.
Step 3: Background job reads the report name from the database.
Step 4: Job concatenates the report name directly into new SQL text.
Step 5: SQL parser interprets the name portion as syntax.
~~~

Step 2 **does not "sanitize" data** for every subsequent use. This is **second-order injection**, because the effect occurs when untrusted data is reused at another sink.

Defenses:

1. Trace data provenance across databases, queues, caches, and internal services.
2. Avoid assuming "data read from a configuration table" is inherently trusted as a SQL source.
3. Use bind parameters in **every query** containing values, including internal jobs.
4. If business logic allows dynamic configuration like column or report names, map them to a controlled identifier set at SQL construction time.
5. Test the full **ingest → store → read back → execute** path.

## 10. SQL Injection vs. Authorization Failure

An API may have **no SQL injection** yet still leak data if it lacks object-level permission checks.

~~~js
// Parameter binding is safe against SQL injection,
// yet lacks an authorization check to read the object.
const result = await db.query(
  "SELECT id, owner_id, amount FROM invoices WHERE id = $1",
  [invoiceId]
);
~~~

If user B can change the ID to view A's invoice, that is an **authorization failure**. Parameterization prevents data from becoming syntax, yet does not decide which user may read which record.

Similarly, an application that has an authorization condition in its query yet concatenates client strings into SQL earlier can allow **the authorization condition structure to be altered** via injection.

A proper design protects both:

~~~js
const result = await db.query(
  `SELECT id, amount
   FROM invoices
   WHERE id = $1 AND owner_id = $2`,
  [invoiceId, req.auth.userId]
);
~~~

Real policies may require checking roles, sharing groups, tenants, or per-action permissions. Do not replace authorization checks with the assumption that only logged-in users know the ID.

## 11. Least Privilege and Layered Defense

Parameterized queries address the root cause at the **data → SQL syntax** boundary. Real systems still require multiple layers of defense to prevent bug escalation and reduce impact.

### 11.1. Database Account Privileges

Application accounts should only be granted operations needed for their function:

- Read-only API accounts do not need schema modification privileges.
- Data-updating jobs should only have permissions on required tables/objects.
- Do not use a database administrator account for all web requests.
- Restrict filesystem read/write features, program execution, or extended DB privileges if business needs do not require them.

Least privilege **does not replace** parameterization, yet can reduce the blast radius when an undiscovered vulnerability exists.

### 11.2. Work Limits

Even properly bound queries can cause overload if users send overly large ID lists or overly broad search conditions. Add:

- Limits on element count, length, and input complexity.
- Pagination and result caps.
- Appropriate query timeouts, quotas, and rate limits.
- Controls on which fields are permitted for searching or sorting.
- Index review and query cost analysis on realistic data.

### 11.3. Error Messages and Logs

Do not return raw SQL error messages, schemas, or stack traces to users. Server-side logs can record **error codes, routes, request IDs, operation types**, and investigation details per policy; avoid logging tokens, passwords, or unnecessary full personal data.

SQL errors in logs are not the sole proof of injection: some injection forms alter results without raising exceptions. Inspect the **query construction path** and database behavior.

## 12. Does Protection Differ Across PostgreSQL, MySQL, SQLite, and Libraries?

The principle of **separating SQL text and values** is the same, though binding APIs differ.

| Illustrative Technology | Common Parameterized API Form | Points to Watch |
| --- | --- | --- |
| PostgreSQL with `pg` (Node.js) | `db.query("... WHERE id = $1", [id])` | Placeholders `$1`, `$2` are API-specific syntax |
| MySQL client with binding support | `execute("... WHERE id = ?", [id])` | Check the driver, especially differences between `query` formatting and prepared execution |
| Python DB-API | `cursor.execute(sql, params)` | Placeholder style varies by driver (`?`, `%s`, named...) |
| JDBC | `PreparedStatement` with `setXxx` methods | Do not concatenate data into query text before preparing |
| ORM/query builder | Field, condition, and value APIs | Avoid escape hatches/raw expressions accepting arbitrary input |

Python example (placeholder style matching a driver using `%s`):

~~~python
# Example illustrating binding mechanism; placeholder syntax depends on driver.
cursor.execute(
    "SELECT id, email FROM users WHERE email = %s",
    (email,)
)
~~~

Java JDBC example:

~~~java
String sql = "SELECT id, email FROM users WHERE email = ?";
try (PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setString(1, email);
    try (ResultSet rows = stmt.executeQuery()) {
        // Process results per business logic.
    }
}
~~~

**Do not copy placeholder syntax from examples of another engine**; use the official parameterization API of the actual driver. If a library performs client-side interpolation, understand its escaping mechanism and follow recommended configuration guidance.

## 13. Testing: Proving Data Does Not Alter SQL Structure

SQL injection testing should combine **code review** and **behavioral testing**. A `200 OK` response, or the application not raising a SQL error, is insufficient to conclude safety.

### 13.1. Test Case Matrix

| Test Group | Input Variant | Expected Result |
| --- | --- | --- |
| Normal values | Valid email, name, keyword | Results match contract |
| Special characters | Quotes, slashes, Unicode characters | Do not alter SQL structure; handled as values |
| Operators and comments | Strings resembling SQL syntax in text inputs | Do not alter query condition; do not expand data |
| Numbers and IDs | Mistyped string, negative number, huge number, array elements | Rejected by schema or handled as appropriate values |
| Dynamic sort | Column name or sort direction outside allowlist | Rejected; no arbitrary syntax passed |
| `IN` array | Empty, max, max+1, duplicate/mistyped elements | Follows contract; values are bound |
| `LIKE` | Wildcard characters `%`, `_` | Does not alter SQL structure; search semantics clearly defined |
| Previously stored data | Special value stored then used in a job | Does not become SQL syntax when read back |
| Access control | User B requests User A's data | Denied according to policy |
| Batch/timeout | Multiple consecutive valid requests | Does not exceed resource limits |

### 13.2. Checking Query Structure and Value Lists

A helpful unit test strategy is separating **query construction** from execution:

~~~js
function buildUserLookup(email) {
  return {
    text: "SELECT id, email FROM users WHERE email = $1",
    values: [email]
  };
}

const input = "' OR 1=1 --";
const statement = buildUserLookup(input);

// SQL syntax stays fixed; payload resides only in values.
if (statement.text.includes(input)) {
  throw new Error("unexpected SQL concatenation");
}
if (statement.values[0] !== input) {
  throw new Error("binding lost input value");
}
~~~

This example illustrates the **property to verify**; it is not a standalone test proving the entire query engine safe. In real systems, test the adapter/driver and call a test database with parameters to verify expected behaviors.

When building dynamic queries, verify that any varying SQL fragments come only from an allowed constant list while client values remain in the `values` section.

### 13.3. Testing Authorization Separately

Keep valid input types and parameterized queries, while varying identity, role, or tenant. Check:

1. An unprivileged user cannot read another user's records.
2. A user with read permission but without edit/delete permission cannot perform side-effect actions.
3. An admin of one tenant cannot access another tenant's data outside policy.
4. If a batch contains an unauthorized ID, the result adheres to the declared all-or-nothing or partial-success policy.

Injection testing and authorization testing need separate cases, as well as combined cases to uncover whether one flaw exacerbates another.

## 14. Applied Scenarios

**Scenario A — Parameter in WHERE.** An API receives `username` and uses `"WHERE username = '" + username + "'"`. The API limits it to 32 characters. Can it be considered safe?

**Analysis:** No. Length limits do not separate data from syntax. `username` must be bound as a value in a fixed query. Validation remains useful for enforcing the username contract.

**Scenario B — Sort key in the UI.** The dropdown only has "Newest" and "Oldest", yet the server takes `req.query.sort` and concatenates it into `ORDER BY`. Where is the bug?

**Analysis:** Client-side constraints can be bypassed; the value becomes SQL syntax. The server should let the client pick a key such as `newest` and map it to a fixed SQL expression.

**Scenario C — Query builder in ORM.** The ORM uses bound values to search emails, yet one `rawWhere` part is concatenated from the client. Is there still injection risk?

**Analysis:** Yes. The safety of the bound portion does not automatically protect raw SQL whose structure is client-controlled. Remove `rawWhere` or build it from an allowed field/operator contract with bound values.

**Scenario D — Job reading config back.** An admin creates a report name; the API saves it using a parameterized `INSERT`. The next day, a job concatenates the report name directly into a `SELECT` SQL query. Since input was handled properly at ingestion, is it safe?

**Analysis:** Not yet. This is a **second-order SQL injection** risk. When the job constructs SQL, the value remains untrusted data for the new sink.

**Scenario E — LIKE with wildcards.** An API uses `ILIKE $1` and binds a pattern from `keyword`. A user enters `%`, making the search scope broad. Is this SQL injection?

**Analysis:** Not SQL injection if query structure does not change. This is pattern **wildcard semantics**. If business requirements demand literal string matching, escape `LIKE` wildcards.

**Scenario F — Reading another tenant's invoice.** An API uses SQL with parameter `$1` for the ID yet omits a tenant condition, allowing users to view out-of-scope data. Can we conclude SQL injection?

**Analysis:** There is no indication input became SQL syntax. This matches an **authorization failure**. Resource/tenant permissions must be enforced independently of binding.

**Scenario G — User ID already parsed as a number.** After `Number(id)` and `Number.isSafeInteger(id)`, a developer concatenates that number into SQL. Should it be accepted?

**Analysis:** With a strictly validated integer, some cases may not directly create SQL injection; however, a consistent policy should still use **bind parameters**. It keeps the data/syntax boundary explicit and reduces risk during refactoring, type changes, or helper reuse with other inputs.

## 15. SQL Query Review Checklist

- [ ] Find every place SQL is built via `+`, template interpolation, `join`, formatting, or helper functions.
- [ ] Identify the **source** of each string fragment: server constant, client value, metadata, file, DB, or another service.
- [ ] Are values in `WHERE`, `SET`, `INSERT VALUES`, `LIMIT`, and condition arrays passed using an appropriate binding API?
- [ ] Are table/column names, sort directions, expression names, or dynamic operators chosen from a server-side allowlist?
- [ ] Do ORM/query builder calls contain `raw` commands or APIs allowing client-supplied syntax?
- [ ] Does input validation check types, schemas, lengths, enums, element counts, and complexity per contract?
- [ ] Is resource/tenant authorization enforced on the server or appropriate data layer?
- [ ] Does the database account follow least privilege and do queries have appropriate resource limits?
- [ ] Do tests cover special data, query structure, dynamic sorting, `LIKE`, and data stored then reused?
- [ ] When errors occur, are logs helpful for investigation while responses avoid leaking schemas, SQL statements, or unnecessary secrets?

## 16. Key Takeaways

- **String concatenation becomes dangerous when untrusted data is joined into SQL text that the parser will interpret as syntax.**
- SQL injection is a bug at the **data → query/instruction** boundary, regardless of whether input arrives from forms, headers, admins, or databases.
- **Parameterized queries / prepared statements** are the primary defense for **values**: keep SQL structure fixed and pass input via binding.
- **Dynamic syntax** components such as column names, table names, and `ORDER BY` directions require allowlists or dedicated identifier APIs, because they are not ordinary SQL values.
- Input validation, least privilege, and resource limits provide layered defense, yet do not replace parameterization.
- Parameterized queries still require **authorization** by user, action, object, and tenant; the two mechanisms solve two different problems.
- Test both directly submitted data and data **stored then read back**, because a dangerous query can be constructed at a different time than ingestion.
