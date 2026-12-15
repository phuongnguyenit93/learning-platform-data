# Parameterize Data: Separating Data from Syntax to Prevent Injection

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what **parameterization** is, why it reduces injection risk, and why a string that has passed validation must still be passed as data.
2. Write SQL queries using **prepared statements / bind parameters**; distinguish bindable values from SQL identifiers or query structures that must be chosen by trusted source code.
3. Safely handle searches using `LIKE`, `IN` lists, optional filters, dynamic sorting, and queries reused in background jobs.
4. Apply the same principle of separating data and syntax to NoSQL, OS commands, LDAP, XPath, templates, HTML, and LLM-based systems, while recognizing differences across APIs.
5. Design tests verifying that data does not alter command/query structure, including data containing special characters, data from a database, and data after multiple decoding steps.

This lesson belongs to the **Defense Principles** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module scope covers preventing situations where untrusted data is interpreted as commands, queries, or execution syntax, including SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection. Here, the focus is on the **Parameterize data** principle: trusted components determine the structure, while externally controlled values are passed separately as data.

## 1. What is parameterization?

Suppose an application looks up products by name. The query contains two types of information:

- **Structure:** the `SELECT` statement, the `products` table, the `WHERE` condition, the `name` column, and how conditions are combined.
- **Data:** the product name the user wants to find, such as `O'Neil notebook`.

If the application concatenates the product name directly into the SQL string, the single-quote character may be understood by the SQL parser as the end of the string literal. Input content has been placed into the **same syntactic domain** as the query code.

Parameterization solves this by keeping the query structure defined in code and passing values separately to the interpreter's driver or API. In SQL, this is commonly called a **bind parameter**, **parameterized query**, or **prepared statement** depending on the API and execution mechanism.

~~~text
Query template decided by code:
SELECT id, name FROM products WHERE name = $1

Bound value:
$1 = "O'Neil notebook"

Result:
The SQL parser applies the syntax of the query template;
the bound value is used as data for matching.
~~~

With proper parameterization APIs, characters such as quotes, semicolons, parentheses, or SQL keywords **cannot turn the prepared query structure into different syntax**. They might still be invalid data according to business rules; that is handled by separate validation.

### Three concepts to keep separate

| Mechanism | Question it answers | Example |
|---|---|---|
| **Input validation** | Does the value have the right type, format, length, allowed set, and business rules? | `quantity` is an integer from 1 to 99 |
| **Parameterization** | Can the value be treated by the interpreter as command/query syntax? | `name = $1` with `[name]` |
| **Authorization** | Does the caller have permission to access the resource or perform the operation? | `tenant_id` taken from authenticated session |

A person's name containing an apostrophe can be valid; forbidding apostrophes is not the core solution to SQL injection. Conversely, a properly parameterized SQL query can still return another tenant's data if authorization conditions are missing.

## 2. Trust boundaries: where can data travel from and to?

Form input is not the only untrusted data. A value stored in a database, synced from a partner API, received from a queue, or extracted from a document can still be reused in a new context.

~~~mermaid
flowchart LR
    A["Form / API / CSV / partner"] --> B["Parse and type check"]
    B --> C["Business service"]
    D[("Database / cache / queue")] --> C
    C --> E{"Point of use"}
    E --> F["SQL: bind value"]
    E --> G["NoSQL: query builder"]
    E --> H["OS: executable + arguments"]
    E --> I["HTML/template: encoded data"]
    E --> J["Agent/LLM: permission-scoped data"]
    F --> K["Backend permission check"]
    G --> K
    H --> K
    I --> K
    J --> K
~~~

At each destination, data must be passed through a mechanism matching the grammar and privileges of the consuming component. A parameterized API does not automatically guarantee safety if that parameter represents **source code**, a **column name**, an **expression**, an **executable path**, or a **privileged instruction**.

## 3. SQL injection: string concatenation vs. bind parameters

Consider an API searching for usernames within a tenant. Here is a way that easily introduces injection:

~~~javascript
// WRONG: userName and tenantId are concatenated directly into the SQL string.
const userName = req.body.userName;
const tenantId = req.auth.tenantId;

const sql =
  "SELECT id, user_name FROM users WHERE tenant_id = " +
  tenantId + " AND user_name = '" + userName + "'";

const result = await pool.query(sql);
~~~

Even if `tenantId` is server-generated, concatenating a field into SQL in the same manner makes maintaining query safety fragile. A single value with an apostrophe is enough to break syntax. Never judge safety by whether a list of forbidden characters was checked.

With PostgreSQL and the `pg` library, use a fixed SQL template and an array of values:

~~~javascript
const userName = req.body.userName;
if (typeof userName !== "string" || userName.length > 100) {
  return res.status(400).json({ error: "Invalid userName" });
}

// req.auth is the server-side authentication result, not taken from hidden fields.
const tenantId = req.auth.tenantId;

const result = await pool.query(
  "SELECT id, user_name FROM users " +
    "WHERE tenant_id = $1 AND user_name = $2",
  [tenantId, userName]
);
~~~

In this example:

1. The SQL text contains placeholders `$1` and `$2` at **value** positions.
2. `tenantId` and `userName` reside in a separate array matching the placeholder order.
3. The driver transmits parameters via the database protocol/API; the developer does not manually add quotes.
4. The value `O'Neil` is compared as a literal text string.
5. Tenant scope is constrained by the query condition, though the backend must still verify the caller is authorized for that tenant.

**Technical note:** a parameterized query API may use a server-side prepared statement, driver protocol binding, or an equivalent mechanism implemented by the driver. Do not assume every library keeps a long-lived prepared statement on the server. What matters for injection prevention is that **the API guarantees separation of values from SQL structure**, not whether the function is named `prepare` or `execute`.

### Prepare and execute lifecycle

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Driver as Database driver
    participant DB as SQL engine
    App->>Driver: query(fixed SQL, value list)
    Driver->>DB: Prepare/parse query structure
    DB-->>Driver: Knows parameter positions and types
    Driver->>DB: Bind values and execute
    DB-->>Driver: Result rows
    Driver-->>App: Result rows
~~~

The diagram illustrates the steps **conceptually**; a driver or database engine may combine or implement these steps according to its own protocol. It highlights the critical boundary: values are passed as parameters and are never used by the developer to rebuild SQL code.

## 4. Parameterization does not replace table names, column names, and SQL keywords

A common mistake is trying to bind a column name:

~~~javascript
// SEMANTICALLY WRONG: $1 is a value, not a column name.
await pool.query(
  "SELECT id, name FROM products ORDER BY $1",
  ["created_at"]
);
~~~

In PostgreSQL, `ORDER BY $1` does not turn `$1` into the column identifier `created_at`. It is a value expression, so it does not sort by the column the application intended. Across different SQL dialects, the API may error or behave differently; do not rely on guesswork.

Because identifiers and keywords belong to **syntax**, the application must choose them from a trusted set of constants:

~~~javascript
const SORT_COLUMNS = Object.freeze({
  newest: "created_at",
  name: "name",
  price: "price"
});

const SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC"
});

const { sortBy, direction } = req.body;

if (
  typeof sortBy !== "string" ||
  !Object.prototype.hasOwnProperty.call(SORT_COLUMNS, sortBy) ||
  typeof direction !== "string" ||
  !Object.prototype.hasOwnProperty.call(SORT_DIRECTIONS, direction)
) {
  return res.status(400).json({ error: "Invalid sort options" });
}

const orderColumn = SORT_COLUMNS[sortBy];
const orderDirection = SORT_DIRECTIONS[direction];

const result = await pool.query(
  "SELECT id, name, price FROM products " +
    "WHERE tenant_id = $1 ORDER BY " +
    orderColumn + " " + orderDirection,
  [req.auth.tenantId]
);
~~~

The final string concatenation uses only **constants supplied by source code**; the two choices from the request are never inserted verbatim into SQL. Apply the same principle to partitioned table names, schemas, report columns, or dynamic conditions. Some drivers provide identifier-quoting functions, but quoting does not replace **controlling allowed choices** and checking permissions.

## 5. Data in LIKE: SQL injection vs. wildcards

For substring-matching searches, one might write:

~~~javascript
const keyword = req.body.keyword;
if (typeof keyword !== "string" || keyword.length > 100) {
  return res.status(400).json({ error: "Invalid keyword" });
}

const result = await pool.query(
  "SELECT id, name FROM products " +
    "WHERE tenant_id = $1 AND name ILIKE $2",
  [req.auth.tenantId, "%" + keyword + "%"]
);
~~~

The `keyword` value is separated from SQL syntax, yet `%` and `_` carry *wildcard* meaning inside `LIKE/ILIKE`. If a user enters `%`, the application may return more results than the "literal match" the product intended. This is a **pattern semantics** issue, not evidence that parameterization failed.

When literal substring matching is desired, escape wildcards inside the **pattern value** according to the SQL dialect's rules, while still binding the pattern:

~~~javascript
// PostgreSQL example: use ! as the escape character in the pattern.
function escapeLikeLiteral(value) {
  return value.replace(/[!%_]/g, (char) => "!" + char);
}

const safePattern = "%" + escapeLikeLiteral(keyword) + "%";

const result = await pool.query(
  "SELECT id, name FROM products " +
    "WHERE tenant_id = $1 AND name ILIKE $2 ESCAPE '!'",
  [req.auth.tenantId, safePattern]
);
~~~

Remember to distinguish the two layers: bind parameters prevent altering SQL structure; wildcard escaping controls how the `LIKE` operator interprets **pattern data**.

## 6. IN lists, arrays, and optional filters

An API may allow filtering by multiple SKUs or statuses. When a user sends `ids`, do not join the elements into an `IN (...)` string using `join(",")`.

With PostgreSQL, one option is binding a typed array:

~~~javascript
const ids = req.body.productIds;
if (
  !Array.isArray(ids) ||
  ids.length === 0 ||
  ids.length > 50 ||
  !ids.every((id) => typeof id === "string" && /^[A-Z0-9-]{1,40}$/.test(id))
) {
  return res.status(400).json({ error: "Invalid productIds" });
}

const result = await pool.query(
  "SELECT id, name FROM products " +
    "WHERE tenant_id = $1 AND product_code = ANY($2::text[])",
  [req.auth.tenantId, ids]
);
~~~

If the database or driver does not support binding arrays directly, a query builder can generate **a number of placeholders matching a bounded list** and bind each element individually. The placeholders are syntax generated by the application; the values are still passed separately. Never build a string of manually quoted values.

### Optional filters example

Suppose an API allows optional `status` and `minPrice`. Construct the SQL query from **static syntax fragments**, while pushing values into the bind list:

~~~javascript
function makeProductQuery(tenantId, filters) {
  const where = ["tenant_id = $1"];
  const values = [tenantId];

  if (filters.status !== undefined) {
    if (!["active", "archived"].includes(filters.status)) {
      throw new Error("Invalid status");
    }
    values.push(filters.status);
    where.push("status = $" + values.length);
  }

  if (filters.minPrice !== undefined) {
    if (
      typeof filters.minPrice !== "number" ||
      !Number.isFinite(filters.minPrice) ||
      filters.minPrice < 0 ||
      filters.minPrice > 1000000000
    ) {
      throw new Error("Invalid minPrice");
    }
    values.push(filters.minPrice);
    where.push("price >= $" + values.length);
  }

  return {
    text:
      "SELECT id, name, price FROM products WHERE " +
      where.join(" AND "),
    values
  };
}

const query = makeProductQuery(req.auth.tenantId, req.body);
const result = await pool.query(query);
~~~

In this example, the `"status = $..."` and `"price >= $..."` fragments are decided by code. Placeholder indices come from the count of elements pushed into `values`, never from an arbitrary SQL string taken from the client. For complex nested filters, use a query builder library or explicit schema validation to avoid bugs when assembling conditions manually.

## 7. ORMs and query builders: they support parameterization, yet you must read the API carefully

ORMs often let developers express queries as function calls or objects:

~~~javascript
// Conceptual example of using an ORM/query builder:
const products = await productRepository.find({
  tenantId: req.auth.tenantId,
  status: "active"
});
~~~

However, APIs like `raw`, `executeRaw`, `whereRaw`, `literal`, or manually built query strings can bypass the ORM's binding mechanism. These API names are illustrative only, since exact syntax, safety guarantees, and binding behavior depend on the library and version.

During review, check:

- Does the query use **placeholders and parameters**, or concatenate input directly into SQL?
- Does a library's template/tag bind interpolations as **values**, or is there an API that intentionally inserts an **SQL fragment**?
- Do raw query commands use safe methods and enforce permissions?
- Does any code build `ORDER BY`, table names, `LIMIT`, or conditions from input?
- Is anyone manually calling `quote`, doubling single quotes, or hand-escaping?

A database driver performing controlled escaping inside a parameterization API is an implementation detail of the library; application authors should not reimplement quote/escape logic via string concatenation.

## 8. What parameterization does not solve on its own

Parameterization is a **strong control at the query boundary**, yet independent issues remain:

| Issue | Why bind parameters are not enough | Additional control |
|---|---|---|
| Cross-tenant access | A valid query can still select the wrong scope | Authentication and authorization; server-side tenant filtering |
| Column names / sort order | Identifiers are not bind values | Code-defined syntax allowlist |
| `LIKE` wildcards | `%` and `_` are operators inside the pattern | Escape wildcards when literal matching is needed |
| Oversized data | Bound queries can still consume heavy CPU/I/O | Length limits, result limits, timeouts, pagination |
| Invalid business filters | A syntactically valid value may be disallowed | Schema validation and relational checks |
| Stored XSS | HTML parsers do not use SQL parameters | Output encoding, DOM APIs, appropriate sanitizers |
| OS commands | SQL parameterization does not affect the shell | Argument arrays and shell-free APIs |
| Prompt injection | Text is passed into model context | Privilege separation, tool constraints, server-side action checks |

In particular, if an application **allows users to write arbitrary SQL**, bind parameters for values cannot prevent actions expressed within the user-written SQL itself. That is a feature with a different privilege model: it requires restricting the language subset, accessible tables/columns, DB permissions, quotas, and execution environment.

## 9. NoSQL: build queries yourself from code-selected fields and operators

In NoSQL databases, injection can occur when a user-supplied object or structure is passed directly into the query engine. MongoDB example:

~~~javascript
// WRONG: req.body.filter is used verbatim as a MongoDB query.
const users = await collection.find(req.body.filter).toArray();
~~~

If an API expects to search by `username` but receives an object like `{"$ne": ""}` instead of a string, the query's meaning can change. Some form or JSON parsers produce nested objects differing from the type the frontend expects.

Apply schema validation, then construct the query from **static fields and operators**:

~~~javascript
const username = req.body.username;
if (typeof username !== "string" || username.length > 80) {
  return res.status(400).json({ error: "Invalid username" });
}

const query = {
  tenantId: { $eq: req.auth.tenantId },
  username: { $eq: username }
};

const user = await collection.findOne(query);
~~~

Here `$eq` is syntax created by trusted code; `username` is validated as a string before being placed in the **value** position. Never accept a raw `filter` object or an object with field names starting with `$` from the client unless the feature is explicitly designed for it.

For advanced reporting features, define a constrained DSL—such as `{field: "status", operator: "equals", value: "active"}`. After validation, the server maps `field` and `operator` to an allowed set of syntax. **The DSL and the query engine's structure sit at two different trust levels.**

## 10. OS commands: executable and arguments are separate positions

A shell also has a grammar: whitespace, quotes, control characters, and operators can alter command structure. Similar to SQL, concatenating input into a shell string pushes data into the syntactic domain:

~~~javascript
import { exec, execFile } from "node:child_process";

// WRONG: client-decided archive name sits inside a shell string.
exec("tar -czf /srv/export/" + req.body.name + ".tgz /srv/reports");
~~~

Replace with a fixed executable, an argument list, and a validated filename:

~~~javascript
const name = req.body.name;
if (typeof name !== "string" || !/^[A-Za-z0-9_-]{1,40}$/.test(name)) {
  return res.status(400).json({ error: "Invalid export name" });
}

const archivePath = "/srv/export/" + name + ".tgz";

execFile(
  "/usr/bin/tar",
  ["-czf", archivePath, "-C", "/srv/reports", "."],
  { shell: false },
  (error) => {
    if (error) {
      // Handle errors per operational policy without exposing sensitive paths.
    }
  }
);
~~~

In this context, `execFile` with `shell: false` passes arguments to the process without letting a shell parse them into operators. However, **argument separation does not automatically eliminate all command-level injection**: if a value begins with `-` and the program interprets it as an option, or if the application lets users choose the executable, behavior can still be altered.

Therefore, verify options against the executable's documentation, use the `--` end-of-options marker when the tool supports it, restrict paths, and do not grant higher filesystem privileges than necessary.

## 11. LDAP and XPath: binding depends on the API and grammar

### LDAP filter

Unsafe scenario:

~~~text
filter = "(uid=" + form.username + ")"
~~~

If `form.username` is placed into LDAP filter syntax, characters meaningful in filters can alter the search condition. When the library supports a **builder or parameterized filter**, use that API. If a filter string must be built, escape values per **LDAP search filter** rules in RFC 4515.

Do not confuse escaping for an **LDAP filter** with escaping for an **LDAP distinguished name (DN)** per RFC 4514; they are two different syntactic contexts. Search base, scope, and lookup permissions must also be determined by the server.

### XPath

Similar scenario:

~~~text
xpath = "//user[name='" + form.name + "']"
~~~

With an XPath engine supporting **variable binding**, pass the name as a valued variable instead of assembling it into the expression. If a library does not support variable binding at the needed position, use an API or builder with clear semantics, or construct the expression from controlled, trusted components.

In both cases, **there is no universal placeholder syntax across all LDAP/XPath libraries**. A function named `filter` or `evaluate` does not automatically guarantee that every argument is safely escaped.

## 12. HTML, templates, and XSS: data is passed through rendering contexts

When rendering a string, the principle of keeping data out of syntax remains useful, though the primary mechanism is **contextual output encoding** and safe rendering APIs:

~~~javascript
// description may come from a form, database, or another service.
const description = report.description;

// Suitable for displaying plain text content:
document.querySelector("#description").textContent = description;

// RISK: the value passes through the HTML parser as markup:
document.querySelector("#description").innerHTML = description;
~~~

Template engines typically provide syntax to bind data into variables while auto-escaping in HTML text/attribute contexts. However, **raw/unescaped HTML rendering** features, dynamically compiled template fragments, and HTML string concatenation can still cause XSS or server-side template injection.

Two scenarios must be distinguished:

1. **Passing content as data:** a fixed developer-managed template where the `title` variable is solely a string rendered with appropriate escaping.
2. **Compiling content as template source:** an externally supplied string may contain template engine expressions and get evaluated as executable syntax.

Do not rely on SQL parameterization before saving to solve XSS. Content safely stored in a database can still cause **stored XSS** when an admin page renders it improperly. Nor should you apply HTML escaping once and use that result for SQL, URLs, JavaScript, or CSS; those grammars differ.

## 13. LLMs and prompt injection: data must not be promoted to instructions

In AI systems, users can supply text through forms, tickets, RAG documents, or query results. These strings can carry imperative-looking requests, yet **must not hold authority to alter system roles or tool-calling permissions**.

There is no universal LLM bind parameter equivalent to PostgreSQL's. Applications can help maintain boundaries by:

- Passing context and documents as **data sources** with clear labels and provenance, rather than mixing retrieved content into high-privilege system instructions.
- Defining schemas for **tool arguments**, validating types, ranges, and values before executing the tool.
- Checking that the current user is authorized for every resource retrieved or modified by the agent.
- Building SQL and OS commands using parameterized APIs even when data is model-generated.
- Applying permission limits to tools, data access levels, network access, and sensitive actions.

For example, an agent allowed to look up a report by `reportId`. The model may propose an ID, yet the backend must parse the ID against a schema, check tenant/permissions, and then bind the ID into the query. A retrieved paragraph has no authority to let the agent skip those steps.

Delimiters, role labels, and prompt structure are supporting layers; they do not replace execution-permission boundaries enforced by the backend.

## 14. Second-order injection: parameterize subsequent reads and uses of data

An API might store a user label using a safe query:

~~~javascript
await pool.query(
  "INSERT INTO labels (tenant_id, label) VALUES ($1, $2)",
  [req.auth.tenantId, req.body.label]
);
~~~

The next day, a background job reads `label` from the database and builds another query:

~~~javascript
// WRONG: data retrieved from the database is concatenated into SQL.
const savedLabel = row.label;
const sql = "SELECT id FROM products WHERE label = '" + savedLabel + "'";
await pool.query(sql);
~~~

This is a case of **second-order SQL injection**: the initial write may be completely safe, yet a later use violates the boundary. The fix keeps the job's SQL statement fixed and binds the stored data:

~~~javascript
await pool.query(
  "SELECT id FROM products WHERE tenant_id = $1 AND label = $2",
  [tenantIdFromJobContext, savedLabel]
);
~~~

Data from a database does not automatically become trusted configuration. A value may originate from a user, another service, a migration, a CSV, or a queue, and travel to multiple interpreters. Every point of use must separate structure from values.

## 15. Practices that create a false sense of security

| Practice | Problem | Fix |
|---|---|---|
| Replacing every `'` with `''` then concatenating SQL | Error-prone across encodings, dialects, and contexts; corrupts valid data | Driver bind parameters |
| Using only regex blacklists for `SELECT`, `OR`, `--` | Misses variants and blocks legitimate keywords in content | Schema validation and syntax/value separation |
| HTML-escaping before putting into SQL | HTML and SQL have different grammars | SQL parameterization at query time |
| Binding values for `ORDER BY` identifiers | Placeholders do not represent column names | Map identifiers from an allowlist |
| Passing client JSON objects into NoSQL filters | Objects can contain query operators | Validate schema; build query server-side |
| Using `execFile` while letting clients choose the executable | The executable controls behavior | Fix executable; check arguments/options |
| Assigning `innerHTML` because data was saved via prepared statement | SQL and HTML are different interpreters | Output encoding / DOM APIs at render time |
| Passing arbitrary SQL fragments to ORM `raw` | Can bypass binding mechanisms | Use bound raw APIs and syntax allowlists |
| Treating decoded/normalized strings as "trusted input" | Decoding only changes representation, not authority | Verify source, schema, permissions, and sink |
| Trusting an agent to defend itself against prompt injection | Models may follow untrusted text | Backend enforces tools and authorization |

**Common thread:** parameterization protects a specific boundary; it is not a "data purification" ritual that makes an arbitrary value safe everywhere.

## 16. Designing tests to prove data is genuinely bound

A good test distinguishes **validation**, **business correctness**, and **the ability to alter syntax**.

| Test case | Input/scenario | What to assert |
|---|---|---|
| String with quotes | `O'Neil` | Matches exact value; query text stays fixed |
| String resembling SQL keywords | A title containing `SELECT` or `OR` | Keywords are treated as data, not SQL keywords |
| Wildcard characters | Name containing `%`, `_` | Parameterized query is safe; results follow pattern policy |
| Invalid sort field | `sortBy` outside allowlist | Returns error; no client identifier embedded |
| ID list | Empty array, over-length, wrong type | Enforces limits; binds elements/array per driver |
| Object JSON filter | String field sent as object `{"$ne": ""}` | Rejected by schema; raw object not used as NoSQL query |
| Tenant scope | Resource ID belonging to another tenant | Returns no unauthorized data even though query binds parameters |
| Re-read data | Database label containing special characters | Background job still binds label in the second query |
| Post-decode characters | `O%27Neil` from query | Parser decodes per contract; query binds result |
| OS arguments | Invalid export name | No shell used; cannot control options or paths |
| HTML rendering | Comment containing markup | Rendered as data per policy; no unintended HTML execution |
| AI tools | Model-proposed tool argument | Schema and permissions verified on backend before execution |

### Unit tests verifying the query builder contract

The snippet below uses `node:test` to verify the output of `makeProductQuery` from Section 6. It confirms the query contains placeholders and a separate bind list, while rejecting invalid conditions:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("query keeps values separate from SQL syntax", () => {
  const query = makeProductQuery(42, {
    status: "active",
    minPrice: 0
  });

  assert.equal(
    query.text,
    "SELECT id, name, price FROM products WHERE " +
      "tenant_id = $1 AND status = $2 AND price >= $3"
  );
  assert.deepEqual(query.values, [42, "active", 0]);
});

test("rejects unsupported status", () => {
  assert.throws(() =>
    makeProductQuery(42, { status: "archived' OR x" })
  );
});

test("rejects numeric values outside contract", () => {
  assert.throws(() =>
    makeProductQuery(42, { minPrice: "0" })
  );
});
~~~

These unit tests prove **the query-building function obeys the designed contract**, yet do not prove the driver and DB execute properly. For integration tests, use a test database, seed data containing quotes/wildcards, send requests through the actual parser, and assert both query outcomes and authorization. When using other ORMs or drivers, inspect the exact binding API being called.

### Useful measurements during review

When observing queries in a test environment, log the **statement template** and **parameter count/types** rather than logging all sensitive data. Seeing an input value appear inside a SQL-string debug log does not by itself prove the app concatenated strings, since logging tools sometimes render statements with substituted placeholders solely for diagnostics. Inspect the actual API invoked and test effects in the database.

## 17. Process for applying in a project

1. **Inventory sinks:** SQL/NoSQL, OS commands, HTML, templates, LDAP/XPath, LLM tools—including background jobs and code running after database reads.
2. **Mark externally controlled data:** requests, forms, headers, files, partners, queues, databases, RAG sources.
3. **Define schemas and permissions:** types, lengths, enums, element counts, tenants, owners, and resource relationships.
4. **Separate structure from values:** fixed queries with bind parameters, allowlisted column names, code-built query objects, fixed executables, and argument arrays.
5. **Apply sink-specific defenses:** output encoding for HTML, proper LDAP/XPath escaping/builders, template restrictions, and tool permission checks.
6. **Test end-to-end:** ordinary and special-character data, encoding variants, store-then-reuse paths, permission checks, logs, and resource limits.
7. **Embed rules into code review:** forbid concatenating input into execution strings, audit raw APIs, test dynamic SQL builders, and standardize permitted query libraries.

A helpful habit is asking: **"Which component determines the syntax, and can this value modify that syntax?"** If the answer to the second part is "yes", replace the API or redesign the data handling right at that boundary.

## 18. Case study exercise

A reporting system receives JSON:

~~~json
{
  "keyword": "O'Neil",
  "sort": {
    "field": "newest",
    "direction": "desc"
  },
  "statuses": ["active", "archived"],
  "export": {
    "fileName": "report_nov"
  }
}
~~~

The system needs to use `keyword` to search data, `sort` to order results, `statuses` to filter, and `export.fileName` to generate a file.

Design:

1. A schema validating `keyword` as a length-bounded string, `sort.field` and `sort.direction` as enums, `statuses` as a bounded array of enums, and `fileName` via a filename allowlist.
2. A PostgreSQL query with search values, tenant, and statuses bound; column name and sort direction selected by an allowlist.
3. Literal substring search: decide whether to escape `LIKE` wildcards or accept pattern search.
4. Export via a filesystem API or external program using a server-generated path, without concatenating `fileName` into a shell string.
5. A results page rendering `keyword` as text via an auto-escaping template or DOM text API.
6. A background job reading the saved report configuration: still validate the config version, check permissions, and use parameterized queries on the new execution.

Then test variants: `keyword` with single quotes, `sort.field` not in the enum, `statuses` sent as an object, `fileName` containing directory separators, and an unauthorized tenant. For each case, record the **allowed structure**, **bound values**, **permission checks**, and **final observable outcome**.

## 19. Self-check questions

1. Does a valid name containing an apostrophe need to be rejected to prevent SQL injection? Why or why not?
2. How does a prepared statement differ from a developer replacing single quotes and concatenating values into an SQL string?
3. Why can a value placeholder not replace a column name in `ORDER BY`?
4. How do you support optional search conditions while keeping all values in bind parameters?
5. Do bind parameters stop `%` from acting as a wildcard in `LIKE`?
6. With MongoDB, when can a nested object from a request be interpreted as a query operator?
7. Why does `execFile` with `shell: false` still require validating filenames and options?
8. Why cannot escaping rules for LDAP filters be reused verbatim for LDAP DNs?
9. Does saving data with prepared statements prevent stored XSS when reading it back?
10. An LLM agent proposes a validly formatted `reportId`. Which checks must still run before querying data?
11. When code-reviewing ORM raw SQL, what evidence shows values are genuinely bound?
12. Why must a job reading data from a database still parameterize subsequent queries?

## Conclusion

**Parameterize data** is the principle of keeping **privileged execution structure** under trusted source code while passing **external values** through APIs in the role of data. In SQL, the preferred solution is prepared statements / bind parameters; identifiers require allowlists. In NoSQL, the server decides fields and operators; for OS commands, use fixed executables and separate arguments; for LDAP/XPath, use library bindings/builders; for HTML/templates, use contextual encoding and safe rendering APIs; for LLMs, restrict authority and validate tools on the backend. Validation, authorization, and multi-layered testing complement parameterization so that the same value cannot turn into unauthorized syntax or instructions at any step in the system.
