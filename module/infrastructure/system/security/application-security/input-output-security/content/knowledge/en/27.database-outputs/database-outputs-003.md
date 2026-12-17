# Encoding Does Not Replace Query Parameterization

Encoding and query parameterization solve two different problems. Encoding represents data for a specific format or context; parameterization keeps input values separate from the structure of an SQL statement. If an application concatenates user strings into SQL, URL-encoding, HTML-encoding, Base64-encoding, or manually escaping quotes does not make that statement safe.

To prevent SQL injection, use prepared statements or query APIs with parameter binding for all data values. For table names, column names, keywords, or sort directions that cannot be bound as values, select from a fixed allowlist controlled by the application. When queried data is rendered to an interface, continue encoding according to the output context, such as HTML text or HTML attributes. Parameterization protects the query; output encoding protects where the data is displayed.

## 1. SQL Injection Is a Code-and-Data Mixing Bug

SQL is a structured language. The parser distinguishes keywords, identifiers, operators, literals, and delimiters. When an application builds SQL via string concatenation, input data can alter the structure intended by the developer.

Unsafe example:

~~~js
const sql = `SELECT id, email FROM users WHERE email = '${email}'`;
const result = await db.query(sql);
~~~

Here `email` is spliced into the SQL source. If the value contains characters significant within an SQL string literal, it can change how the parser reads the rest of the statement. Wrapping a variable in quotes does not create a reliable boundary because the data itself can contain quotes or control syntax.

SQL injection can lead to unauthorized data reads, record modification or deletion, authentication bypass, business data tampering, or privileged operations granted to the database account. Severity depends on the database type, account privileges, driver configuration, and how the application handles results.

## 2. Parameterization Keeps Values Outside SQL Structure

Prepared statements separate the SQL statement from the values to be supplied. The application passes a statement with placeholders alongside a parameter list through the driver API; the driver/database handles parameters as values rather than splicing them into SQL source. Specific transmission mechanics vary by driver, but the bind contract must preserve the boundary between statement structure and data. Values containing quotes, semicolons, or keyword-like strings are still handled as values and do not become new syntax.

Safe example with Node.js and PostgreSQL:

~~~js
const result = await pool.query(
  'SELECT id, email FROM users WHERE email = $1',
  [email]
);
~~~

Placeholder `$1` marks the value position; `email` is passed separately in the parameter array. Placeholder syntax depends on the driver: PostgreSQL commonly uses `$1`, MySQL and SQLite commonly use `?`, and some libraries support named parameters. Follow the exact API of the driver in use.

Python example with SQLite:

~~~python
cursor.execute(
    'SELECT id, email FROM users WHERE email = ?',
    (email,),
)
row = cursor.fetchone()
~~~

Java JDBC example:

~~~java
String sql = "SELECT id, email FROM users WHERE email = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, email);
    try (ResultSet rows = statement.executeQuery()) {
        // Read results according to expected schema.
    }
}
~~~

Parameterization must be used for every value: strings, numbers, dates/times, booleans, IDs, filter values, search terms, and data retrieved from databases or message queues. Do not parameterize only fields considered dangerous.

## 3. Why Cannot Encoding Replace Parameterization?

Each type of encoding has a specific purpose:

| Technique | Purpose | Why it does not prevent SQL injection under string concatenation |
|---|---|---|
| URL percent encoding | Represents data inside URL components | Database SQL parsers do not use URL decoding as a code/data separation rule |
| HTML encoding | Displays data as text inside HTML | SQL parsers do not recognize HTML entities as a protection layer for SQL literals |
| JSON serialization | Produces valid JSON | A JSON string concatenated into SQL can still be misinterpreted by the SQL parser |
| Base64 | Represents bytes as characters | Not a parameter separation mechanism; decoding or misplacement can still produce SQL |
| Manual SQL string escaping | Escapes certain characters per dialect | Depends on dialect, charset, mode, and how literals are formed; easy to miss or misapply |
| Prepared statement/bind parameter | Transmits values separately from SQL syntax | This is the proper mechanism to prevent values from becoming SQL syntax |

For example, URL-encoding a value before concatenating it into SQL only transforms the string representation. If the application decodes before querying, the original data returns; if it does not decode, the query may search for the wrong value. Neither case creates a code/data boundary like bind parameters.

HTML-encoding a value before putting it into SQL is likewise the wrong tool. SQL parsers do not treat `&apos;` or `&#39;` as SQL quotes under any universal rule; data may be stored incorrectly or still enable injection if another decoding step occurs.

Do not write custom functions to replace quotes, strip semicolons, or remove strings like `OR`, `SELECT`, or `--`. Blacklists cannot describe the full SQL grammar and can corrupt valid data. Parameterize instead of trying to guess dangerous characters.

## 4. Parameters Are Only for Values, Not Identifiers

Bind parameters represent data values. They generally cannot replace table names, column names, keywords, operators, or SQL syntax fragments. For instance, `ORDER BY ?` typically sorts by a constant value or is rejected by the driver/database; it does not turn the parameter into a column name.

When a user needs to choose a sort column, table, or `ASC`/`DESC` direction, map the user's choice to a fixed set of fragments defined by the application:

~~~js
const sortColumns = new Map([
  ['created', 'created_at'],
  ['name', 'display_name']
]);

const sortDirections = new Map([
  ['ascending', 'ASC'],
  ['descending', 'DESC']
]);

const column = sortColumns.get(requestedSort);
const direction = sortDirections.get(requestedDirection);

if (!column || !direction) {
  throw new Error('Unsupported sort option');
}

const result = await pool.query(
  `SELECT id, display_name, created_at
   FROM users
   ORDER BY ${column} ${direction}
   LIMIT $1`,
  [pageSize]
);
~~~

In this example, only the fragments `created_at`, `display_name`, `ASC`, and `DESC` defined in source code are placed into the SQL structure. `pageSize` remains a value and is bound. Do not replace an allowlist with a loose regex check such as "letters and underscores only"; a syntactically valid name can still reference an unauthorized identifier.

If the database supports an identifier-quoting API, it can be used as a supporting layer after checking that the identifier belongs to the allowlist. Quoting identifiers does not replace a business allowlist and should not be used to accept arbitrary table names from users.

## 5. Dynamic SQL Cases Often Overlooked

### Optional Filters

With multiple filters, construct fixed predicates according to validated choices and bind each value:

~~~js
const predicates = [];
const values = [];

if (typeof filters.status === 'string') {
  values.push(filters.status);
  predicates.push(`status = $${values.length}`);
}

if (filters.ownerId !== undefined) {
  values.push(filters.ownerId);
  predicates.push(`owner_id = $${values.length}`);
}

const where = predicates.length ? `WHERE ${predicates.join(' AND ')}` : '';
const sql = `SELECT id, status, owner_id FROM tasks ${where}`;
const result = await pool.query(sql, values);
~~~

The SQL fragments assembled here are fixed syntax created by the application; user data passes strictly through `values`. When the number of filters grows large, consider a query builder that supports parameter binding to avoid manual placeholder management.

### IN Clauses and Value Lists

Do not join ID lists into an SQL string such as `IN (${ids.join(',')})`. Generate the exact number of placeholders via a query builder or use the driver/database's array parameter API. Each element must be bound as a value, and the element count must be capped to prevent overly large queries.

### LIKE and Wildcards

Parameterization stops values from becoming SQL syntax, but it does not change the wildcard semantics of `LIKE`. In many dialects, `%` and `_` remain wildcards even when bound. If business logic requires literal string matching, escape wildcards per dialect rules and use an appropriate `ESCAPE` clause; still bind the result as a parameter. This controls search semantics, not a replacement for parameterization.

### Stored Procedures and Dynamic SQL

Stored procedures are not automatically safe. If a procedure concatenates input into a dynamic SQL string and executes it, SQL injection can still occur inside the database. Use a dynamic SQL execution API that accepts separate parameters, pass values in the parameter list, and concatenate only allowlisted/dialect-quoted identifiers.

### ORMs and Raw Queries

ORMs usually provide parameterized query builders, yet raw query APIs can exist in two forms: safe bind parameters and unsafe string interpolation. Read the driver/ORM documentation, distinguish placeholders from template interpolation, and inspect the actual queries executed. Never assume that calling an ORM automatically makes every query safe.

## 6. Second-Order SQL Injection

Second-order SQL injection occurs when data is initially stored as normal data, but another operation reads it back and concatenates it into a dynamic SQL statement. At write time, the application may show no issue; injection appears later in a background job, report, or administrative feature.

Example risk flow:

1. A user creates a report name or filter value stored in the database.
2. A background task reads that value.
3. The task concatenates the value into `WHERE`, `ORDER BY`, or a DDL statement.
4. The database parses the concatenated string as SQL source.

The defense remains parameterizing queries at every point of use. Do not treat data fetched from the database as trusted simply because it was saved via a validated API. If data is used as an identifier, map it through an allowlist when constructing the query.

## 7. Encoding Is Still Needed in Other Output Contexts

After querying safely, database data may be rendered in HTML, JSON, URLs, CSV, or logs. Parameterization does not protect these output sinks. A validly stored field may contain special characters or user-entered markup.

| Output destination | Appropriate control |
|---|---|
| HTML text | `textContent` or template auto-escaping |
| HTML attribute | Attribute encoding and quoted attributes; validate URLs if `href`/`src` |
| JavaScript | Avoid splicing data into source; use JSON endpoints or context-aware serializers |
| URL query/path | URL APIs and per-component encoding |
| JSON response | Standard JSON serializer returning only permitted fields |
| CSV/spreadsheet | CSV export rules and formula-injection handling per purpose |
| Logs | Structured logging, redaction, and control-character handling |

For example, a query using bind parameters may be completely safe against SQL injection, yet the resulting `displayName` must still be rendered with `textContent` or HTML auto-escaping. Do not treat database results as safe HTML simply because the database is an internal source.

## 8. Charsets, Collations, and Manual SQL Escaping

Manually escaping SQL string literals is error-prone because interpretation depends on dialect, connection charset, SQL mode, and execution API. A string can be interpreted differently when connection encoding or quoting mode changes. Transcoding to another charset can also alter the bytes or characters received by the database.

Do not use a hand-rolled escape function or a function from another dialect across all databases. If a legacy system must construct literals, use the official API of the exact driver/database with specialized review; the long-term plan should still be migrating to parameterized queries.

Collations and normalization also affect data comparisons, not injection prevention. Specify the connection charset and column types explicitly, but do not confuse Unicode normalization or encoding conversion with parameterization.

## 9. Database Privileges Are an Additional Defense Layer

Parameterization is the primary control for SQL injection, yet database accounts still require least privilege:

- Read accounts should only have read access to needed schemas/tables.
- Write accounts should only have operations required by the feature; avoid administrative or DDL privileges when unnecessary.
- Separate accounts for migrations, runtime application, reporting, and background jobs where appropriate.
- Never run the application under an owner/superuser account.
- Restrict network access and database secrets; never log credentials.
- Use transactions and result verification to maintain business integrity.

Least privilege limits the impact of remaining flaws, though it does not make string-concatenated queries safe. A low-privilege account can still expose or modify any data it is permitted to access.

## 10. Common Implementation Mistakes

| Incorrect approach | Risk | Proper handling |
|---|---|---|
| URL/HTML/Base64 encode then concatenate into SQL | Encoding does not separate data from SQL grammar | Prepared statements and bind parameters |
| Manually replacing quotes or stripping SQL keywords | Blacklists are incomplete, dialect-dependent, and corrupt data | Parameterize all values |
| Using placeholders for column/table names | Placeholders represent values, not identifiers | Allowlist identifiers and map to fixed fragments |
| Parameterizing only on write APIs | Jobs/reports may concatenate stored data into SQL | Parameterize at every query site, including second-order uses |
| Stored procedures concatenating dynamic SQL | Injection still occurs inside the database | Parameterize inside the procedure |
| Assuming ORMs automatically protect raw queries | String interpolation can produce SQL source | Use the proper bind API and review raw queries |
| Parameterizing `LIKE` while forgetting wildcard semantics | `%` and `_` retain search wildcard meaning | Escape wildcards per dialect if literal match is required |
| Querying safely then inserting results into `innerHTML` | Can introduce XSS | Output encode per HTML/JS/URL context |
| Relying solely on low DB privileges | Injection bugs still affect permitted data | Combine parameterization with least privilege |

## 11. Testing and Query Review

Tests must confirm that values are passed as data and do not alter query structure. Recommended test cases include:

- Values containing single/double quotes, backslashes, semicolons, and SQL-keyword-like strings.
- Unicode, combining marks, null bytes, and maximum-length strings per field limits.
- Empty values, null, negative numbers, very large numbers, and wrong data types.
- Optional query filters, `IN` lists, `LIKE`, sort columns, and sort directions.
- Keys absent from identifier allowlists and unusual sort values.
- Previously stored data read back in jobs, reports, or stored procedures.
- ORM raw queries, dynamic SQL in stored procedures, and query builders.
- Query results rendered in HTML, JSON, CSV, and logs according to each output context.

During code review, look for SQL execution APIs and signs of string assembly: template literals, `+` operator, `format`, `sprintf`, `StringBuilder`, raw queries, and dynamic execution. For each query, identify which parts are fixed SQL syntax, which parts are allowlisted identifiers, and which parts are bound values.

If logging queries, never log parameters containing passwords, tokens, personal information, or sensitive data. Use query fingerprints or redacted logs when investigation is required.

## 12. Implementation Checklist

- [ ] Use prepared statements or bind parameters for all data values in SQL.
- [ ] Do not concatenate input into SQL strings; do not treat URL encoding, HTML encoding, Base64, or manual escaping as SQL injection defenses.
- [ ] Keep table names, column names, keywords, and sort directions fixed or mapped from an allowlist.
- [ ] Cap element counts in `IN` lists, filter counts, and dynamic query sizes.
- [ ] Handle `LIKE` wildcards per business semantics while still binding parameters.
- [ ] Audit stored procedures, ORM raw queries, background jobs, and second-order SQL injection paths.
- [ ] Use supported charset/driver APIs; never write a generic SQL escaper across dialects.
- [ ] Grant minimal database privileges and separate accounts by role where appropriate.
- [ ] After reading data, encode according to HTML, JavaScript, URL, JSON, CSV, or log context.
- [ ] Test special values, Unicode, non-allowlisted identifiers, and background query paths.
- [ ] Review all SQL execution sites and confirm parameters are genuinely bound by the driver.
- [ ] Redact sensitive data in query logs, exceptions, and telemetry.

Parameterization and encoding are not interchangeable alternatives. Bind parameters keep values separate from SQL syntax and are the primary defense against SQL injection. Allowlists control dynamic structural parts such as identifiers that cannot be bound. Once data is read out, output encoding remains essential for the display context. When each technique is applied at its proper boundary, the application protects both database queries and downstream outputs.
