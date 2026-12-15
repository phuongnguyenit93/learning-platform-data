# Sanitization Does Not Replace Parameterization: Keeping Data Separate from Syntax from Input to Output

## 1. Why Does "Cleaned" Not Mean "Immune to Injection"?

An application receives a customer name, strips quotes, semicolons, or suspicious keywords, and then concatenates the resulting string into SQL:

```python
# DO NOT: input is still concatenated into SQL source.
def unsafe_search(conn, raw_name):
    cleaned = raw_name.replace("'", "").replace(";", "")
    sql = (
        "SELECT id FROM customers WHERE display_name = '"
        + cleaned + "'"
    )
    return conn.execute(sql).fetchall()
```

The argument "it was sanitized so it's safe" ignores a critical boundary: **the user-controlled value still resides inside the statement's syntax string**. A character filter does not prove it covers every SQL dialect, syntactic position, encoding, normalization, or future change.

**Parameterization** does something different: the program defines the statement structure, while values are supplied through the driver/database's parameter binding API.

```python
# DO: SQLite example with ? placeholder.
def safe_search(conn, name):
    return conn.execute(
        "SELECT id FROM customers WHERE display_name = ?",
        (name,),
    ).fetchall()
```

Here `?` is a placeholder handled by the driver, **not a spot for the application to concatenate strings manually**. A valid name like `O'Connor` is preserved intact as data and does not turn `'` into a SQL delimiter.

**Core message:** *Sanitization can be useful to normalize or strip disallowed content in a specific domain; it does not replace parameterization in queries/commands that can separate data from syntax.*

This lesson belongs to the **Input and output relationship** chapter in module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module covers injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; along with parameterization, output encoding, testing, and contextual defenses. This lesson connects those topics into **a data-flow model across multiple trust boundaries**.

### Learning Objectives

After this lesson, learners can:

1. Distinguish input validation, canonicalization, sanitization, parameterization, and output encoding.
2. Explain why character or SQL keyword blacklists do not replace prepared statements.
3. Write SQL using driver bind parameters in Python, Node.js, Java, .NET, and Go.
4. Handle dynamic identifiers, sorting, `IN`, and `LIKE` without placing raw input into SQL structure.
5. Keep NoSQL operators/field selectors in code, avoiding turning arbitrary JSON objects into query syntax.
6. Distinguish SQL parameters from OS argv, XPath variables, GraphQL variables, and template data binding.
7. Choose HTML/XML/URL output encoding at **the right sink**, understanding the appropriate place for HTML sanitization.
8. Identify second-order injection, double decoding, and canonicalization mismatches.
9. Combine binding with authorization, least privilege, and resource limits.
10. Design tests proving **statement structure does not change with input**, not merely that "bad characters were filtered."

## 2. Five Operations with Different Goals

| Operation | Answers the question | Example | Does not guarantee |
| --- | --- | --- | --- |
| **Validation** | Does data fit schema/business rules? | UUID, quantity range, status enum | Safe SQL/HTML in every context |
| **Normalization** | Is there a canonical representation per contract? | Unicode NFC, date/time normalization | No injection after another decode pass |
| **Sanitization** | Which parts of content are kept/removed? | HTML rich-text sanitizer via allowlist | SQL is parameterized |
| **Parameterization** | Are values separated from language syntax? | `WHERE id = ?` and bound value | Proper permissions, query is not too expensive |
| **Output encoding** | How is data safely represented at the output context? | DOM `textContent`, XML attribute writer | Data is safe when passed to another parser |

Function names like `clean`, `sanitize`, `escape`, or `safe` do not state the **context** on their own. Reviewers must ask: **"Safe for which parser, in which syntactic position, under which representation and contract?"**

### 2.1. Validation should usually reject rather than silently fix

Codes `"A-B"` and `"AB"` may represent two different resources. Stripping `-` merges them into one code, corrupting identity/authorization. If the contract requires an ASCII ID with specific characters, reject values outside the grammar rather than silently filtering.

### 2.2. Normalization is not a general injection defense

Unicode normalization can help process data in a consistent representation. However, NFC does not turn a concatenated SQL string into a prepared statement. A decode/normalize step **after validation** can change a value's meaning before it reaches a URL/path/query parser.

### 2.3. Sanitization has legitimate purposes

An application allowing **rich HTML** can use an HTML sanitizer with a tags/attributes/protocols allowlist policy. This controls an allowed subset of markup, which is different from turning HTML into a safe SQL literal.

### 2.4. Output encoding happens at the sink

Store logical data in the model/database. When outputting to HTML, XML, URL, or JavaScript, encode/serialize at the **output context**. Do not create an `already_safe` column and trust it across every sink.

## 3. Trust Boundary: Where Does Data Become Syntax?

```mermaid
flowchart TD
    A["HTTP / file / queue / DB: untrusted data"] --> B["Protocol decode + validate"]
    B --> C["Typed domain values"]
    C --> D{"Sink?"}
    D -->|"SQL"| E["Fixed SQL + bind parameters"]
    D -->|"NoSQL"| F["Typed filter; operators from code"]
    D -->|"Process"| G["Trusted executable + argv"]
    D -->|"XPath"| H["Fixed XPath + variables"]
    D -->|"HTML/XML"| I["DOM/writer + output encoding"]
    E --> J["Authorization + least privilege + cost limits"]
    F --> J
    G --> J
    H --> J
    I --> J
    K["Do not concatenate user data into syntax"] --- E
```

At every step, identify:
- **Source:** user, DB, partner, AI output, worker?
- **Representation:** bytes, JSON, Unicode, object, encoded fragment?
- **Parser:** SQL, shell, XPath, template, HTML, URL, XML, AI tool?
- **Who controls the grammar:** developer or client?
- **Binding API:** can values be kept outside query source?
- **Authorization:** does the principal have permission to perform the action on the resource?
- **Availability:** how much CPU/RAM/network can the request consume?

**A value passing validation has still not become a "trusted SQL fragment."**

## 4. Why Is Blacklisting Quotes, Semicolons, or SQL Keywords Insufficient?

A helper:

```python
def weak_sanitize(value):
    return (
        value.replace("'", "")
             .replace('"', "")
             .replace(";", "")
             .replace("--", "")
    )
```

does not establish a solid security foundation:
- SQL has multiple dialects, literal/identifier rules.
- Injection does not necessarily need `;` or stacked statements.
- A variable may appear in a **numeric, LIKE, ORDER BY, identifier, or expression context**.
- Escaping for one parser does not work for another parser.
- The backend may decode/canonicalize again.
- Filtering destroys valid data such as `O'Connor`.
- A new SQL query may use the value in an unanticipated context.
- Blocked keywords may be legitimate content in a search box.

### 4.1. Filtering quotes is meaningless for numeric expressions

```javascript
// DO NOT: raw input becomes SQL expression syntax.
const sql =
  "SELECT id FROM invoices WHERE amount > " + rawAmount;
```

There are no quotes surrounding the input; stripping quotes solves nothing. You must parse `amount` according to domain rules (integer/decimal, range, precision) **and bind it as a value**.

### 4.2. Do not choose keyword blacklists as a primary design

A regex blocking `SELECT`, `UNION`, or `DROP` can miss alternative representations, cause false positives, and does not protect against NoSQL/XPath/command injection. If the API does not need to let users write a query language, **do not let users control query source**.

## 5. What Does Parameterized SQL Actually Guarantee?

Model:

```text
Trusted SQL source:
    SELECT id, email FROM users WHERE email = ?

Untrusted value:
    "person@example.com"

Driver/database:
    evaluate parameter 1 as DATA, not SQL source
```

The driver may perform binding via server-side prepared statements, wire-protocol parameter transfer, or a safe mechanism guaranteed by the API. **Do not manually use `replace("?", value)` or string interpolation and call it a prepared query.**

### 5.1. Binding applies to values, not all SQL syntax

You cannot use a value parameter to replace table/column names, keywords, or arbitrary SQL predicates in most APIs. For example:

```sql
-- Do not treat ? as an arbitrary ORDER BY column name.
SELECT id FROM products ORDER BY ?;
```

For dynamic sorting, use an **allowlist** mapping business options to trusted identifiers and directions, or a typed SQL AST builder. Values in `WHERE` must still be bound.

### 5.2. Prepared does not replace authorization

```sql
SELECT id, secret
FROM api_keys
WHERE owner_id = ?;
```

If the client supplies someone else's ID and the service does not check permissions, the query can be completely parameterized and still be **BOLA/IDOR**. Owner/tenant must come from a trusted principal and resource policy.

### 5.3. Prepared is not a query cost limiter

An overly broad bound `LIKE` pattern or a syntactically valid filter causing a full-table scan can still cause DoS. Statement timeouts, result limits, indexes, pagination, and quotas are required.

## 6. Python SQLite: Comparing Unsafe and Safe Approaches

Illustrative table creation:

```sql
CREATE TABLE customers (
    id INTEGER PRIMARY KEY,
    display_name TEXT NOT NULL,
    tenant_id TEXT NOT NULL
);
```

**Unsafe:**

```python
def search_unsafe(conn, name):
    sql = (
        "SELECT id FROM customers WHERE display_name = '"
        + name + "'"
    )
    return conn.execute(sql).fetchall()
```

**Safer:**

```python
def search(conn, name: str, verified_tenant_id: str):
    if type(name) is not str or len(name) > 120:
        raise ValueError("Invalid display name")

    return conn.execute(
        """
        SELECT id, display_name
        FROM customers
        WHERE display_name = ? AND tenant_id = ?
        """,
        (name, verified_tenant_id),
    ).fetchall()
```

`verified_tenant_id` here must come from an authenticated server context, **not an arbitrary client-supplied option**. A bound query still needs authorization.

### 6.1. Data containing quotes must be preserved

The name `O'Connor` is a normal value. A parameterized query preserves it, whereas blacklisting `'` turns it into `OConnor` and breaks semantics. Treat punctuation in data as **data**, not something to strip just to make a DB query run.

### 6.2. Do not write your own `quoteSql` function

A SQL literal escaping function may be correct in some dialects/contexts, but the more code handles quoting itself, the more it depends on parser details. Bind parameters solve this boundary better. Special cases like trusted migrations/DDL forced to construct SQL text require the driver's identifier/literal quoting APIs and separate review.

## 7. PostgreSQL/psycopg: `%s` Is a Driver Placeholder

```python
from uuid import UUID

def get_document(conn, raw_id, principal):
    document_id = UUID(raw_id)

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, title
            FROM documents
            WHERE id = %s AND tenant_id = %s
            """,
            (document_id, principal.verified_tenant_id),
        )
        return cur.fetchone()
```

In psycopg, `%s` in `cur.execute(sql, params)` is handled by the driver; it **is not Python string interpolation**.

```python
# DO NOT:
sql = "SELECT id FROM documents WHERE id = '%s'" % raw_id

# DO NOT:
sql = f"SELECT id FROM documents WHERE id = '{raw_id}'"

# DO:
cur.execute(
    "SELECT id FROM documents WHERE id = %s",
    (document_id,),
)
```

### 7.1. Dynamic identifiers with `psycopg.sql`

```python
from psycopg import sql

SORT_KEYS = {
    "created": "created_at",
    "title": "title",
}

SORT_DIRECTIONS = {
    "asc": sql.SQL("ASC"),
    "desc": sql.SQL("DESC"),
}

def list_documents(cur, tenant_id, sort_key, direction):
    column = SORT_KEYS.get(sort_key)
    order = SORT_DIRECTIONS.get(direction)

    if column is None or order is None:
        raise ValueError("Unsupported sort option")

    query = sql.SQL("""
        SELECT id, title
        FROM documents
        WHERE tenant_id = %s
        ORDER BY {} {}
    """).format(sql.Identifier(column), order)

    cur.execute(query, (tenant_id,))
    return cur.fetchall()
```

`sql.Identifier` composes an **identifier**, not a bound value. `sql.SQL("ASC")`/`sql.SQL("DESC")` are trusted source literals; do not pass raw user input into `sql.SQL(...)`. The business contract permits only options in the map.

## 8. Node.js/pg: Separating Query Text and Values

```javascript
async function getOrder(pool, principal, rawId) {
  if (typeof rawId !== "string" || rawId.length > 80) {
    throw new TypeError("Invalid order ID");
  }

  const result = await pool.query({
    text: "SELECT id, status FROM orders " +
          "WHERE id = $1 AND tenant_id = $2",
    values: [rawId, principal.verifiedTenantId],
  });

  return result.rows[0] ?? null;
}
```

`$1`/`$2` are PostgreSQL placeholders supported by `pg`. Replacing this with string concatenation as below is an anti-pattern:

```javascript
// DO NOT:
const text =
  "SELECT id FROM orders WHERE id = '" + rawId + "'";
await pool.query(text);
```

**Note:** Plain JavaScript template literals with interpolation do not automatically create SQL parameter bindings. Some tagged-template libraries support safe binding, but you must verify the library's contract and avoid raw/unsafe fragments.

## 9. Java JDBC: `PreparedStatement`

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

public final class CustomerRepository {
    public static void lookup(
        Connection connection,
        String tenantId,
        String email
    ) throws Exception {
        String sql = """
            SELECT id, email
            FROM customers
            WHERE tenant_id = ? AND email = ?
            """;

        try (PreparedStatement ps =
                 connection.prepareStatement(sql)) {
            ps.setString(1, tenantId);
            ps.setString(2, email);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    String id = rs.getString("id");
                    String storedEmail = rs.getString("email");
                    // Build DTO with approved fields.
                }
            }
        }
    }
}
```

Do not replace `?` with `String.replace`, `String.format`, or manual string concatenation.

### 9.1. HQL/JPQL also has syntax injection

```java
// DO NOT: HQL built from a user string.
String hql =
    "from Customer c where c.email = '" + email + "'";
```

Use named parameters:

```java
var query = entityManager.createQuery(
    "select c from Customer c where c.email = :email",
    Customer.class
);
query.setParameter("email", email);
```

ORM/criteria APIs can generate proper bindings, but raw SQL/HQL helpers or dynamic fragments still require review. "Using an ORM" does not replace evidence of value/structure separation.

## 10. C#/.NET: Typed SQL Parameters

```csharp
using System.Data;
using Microsoft.Data.SqlClient;

public static async Task<string?> GetStatus(
    SqlConnection connection,
    string orderId,
    string trustedTenantId)
{
    const string sql = """
        SELECT status
        FROM dbo.Orders
        WHERE id = @orderId AND tenant_id = @tenantId
        """;

    await using var command = new SqlCommand(sql, connection);

    command.Parameters.Add("@orderId", SqlDbType.VarChar, 80)
        .Value = orderId;
    command.Parameters.Add("@tenantId", SqlDbType.VarChar, 80)
        .Value = trustedTenantId;

    object? result = await command.ExecuteScalarAsync();
    return result as string;
}
```

Declaring parameter types/lengths matching the actual schema avoids implicit conversions and poor performance; principal/tenant policies are still required.

## 11. Go `database/sql`: Parameter Values and Cancellation

```go
package orders

import (
    "context"
    "database/sql"
)

type Order struct {
    ID     string
    Status string
}

func GetOrder(
    ctx context.Context,
    db *sql.DB,
    id string,
    tenantID string,
) (*Order, error) {
    const query = `
        SELECT id, status
        FROM orders
        WHERE id = ? AND tenant_id = ?
    `

    var item Order
    err := db.QueryRowContext(
        ctx, query, id, tenantID,
    ).Scan(&item.ID, &item.Status)

    if err != nil {
        return nil, err
    }
    return &item, nil
}
```

`?` fits some SQLite/MySQL drivers; PostgreSQL drivers typically use `$1`/`$2`. Match the placeholder to the driver. `context.Context` supports timeout/cancellation when implemented by the driver, but does not replace DB-side resource limits.

## 12. Dynamic SQL Structure: What to Do When Column Names Cannot Be Bound?

Components typically not bindable as values:
- Table/column/schema names.
- SQL operators and sort directions.
- JOIN structure.
- Projection fields.
- An entire SQL predicate.
- Certain DDL statements.

Do not use an "identifier sanitizer" function to let users pick arbitrary syntactically valid names. Use a **business allowlist**:

```javascript
const SORTS = new Map([
  ["created", "created_at"],
  ["total", "total_amount"],
]);
const DIRECTIONS = new Map([
  ["asc", "ASC"],
  ["desc", "DESC"],
]);

function sortFragment(sort, direction) {
  const col = SORTS.get(sort);
  const dir = DIRECTIONS.get(direction);

  if (!col || !dir) {
    throw new TypeError("Unsupported sort option");
  }

  // Both col and dir are trusted code literals.
  return "ORDER BY " + col + " " + dir;
}
```

Keep `WHERE` values as bound parameters, and use an identifier composer if supported by the library. Maps can reflect business UI choices; they are not raw database object names passed arbitrarily by the client.

### 12.1. Dynamic `IN` lists

A list of three IDs may need three placeholders or **array binding** if supported by the DB. PostgreSQL example:

```python
cur.execute(
    "SELECT id FROM orders WHERE id = ANY(%s)",
    (allowed_ids,),
)
```

`allowed_ids` needs type limits, element count caps, and per-resource permission checks. The string `"1,2,3"` in a single placeholder is **one value**, not automatically a SQL list. Do not use `",".join(ids)` to concatenate IDs into syntax.

## 13. `LIKE`: Difference Between SQL Syntax Injection and Wildcard Semantics

A bound parameter prevents input from becoming SQL grammar:

```sql
SELECT id, name FROM products WHERE name LIKE ?;
```

However, `%` and `_` carry **`LIKE` wildcard** semantics. If the app needs literal substring matching, a user entering `%` can broaden results beyond expectations even though the query is safe from SQL syntax injection.

SQLite example that both escapes the `LIKE` pattern and binds the value:

```python
def escape_like_literal(term: str) -> str:
    return (
        term.replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
    )

def find_literal(conn, term: str):
    if type(term) is not str or len(term) > 100:
        raise ValueError("Invalid search term")

    pattern = "%" + escape_like_literal(term) + "%"

    return conn.execute(
        """
        SELECT id, name
        FROM products
        WHERE name LIKE ? ESCAPE '\\'
        LIMIT 100
        """,
        (pattern,),
    ).fetchall()
```

Two distinct layers here:
1. `?` binds the SQL value.
2. Escaping `%`/`_`/escape char keeps users from controlling **`LIKE` pattern syntax** unintentionally.

`LIKE`/`ESCAPE`/collation semantics depend on the DB; apply them per driver/dialect. If the business genuinely permits wildcard searches, define the grammar and query budget rather than forcing wildcard escaping as literals.

## 14. Stored Procedures: Bound Outer Call Can Still Contain Vulnerable Dynamic SQL

Calling a stored procedure with parameters from the API is insufficient if the procedure internally concatenates user input into SQL source.

```text
Application: CALL search_orders(:term)  [bound]
    -> stored procedure
    -> dynamic SQL concatenation          [unsafe]
    -> database parser
```

When writing procedures:
- Prefer static SQL with bind parameters.
- For dynamic SQL, use the engine's parameterized execution method (e.g., `sp_executesql` or `EXECUTE ... USING` where appropriate).
- Handle dynamic identifiers via allowlist/trusted quoting.
- Function/definer owners should hold only necessary privileges.
- Test actual procedure behavior, not just the outer call.
- Review schema search path/ownership and permissions.

**Every time data is turned back into source text, the injection boundary reappears.**

## 15. NoSQL: A JSON Object Can Be Query Syntax

An application receives a JSON object from a request and passes it straight to the NoSQL driver:

```javascript
// DO NOT: client dictates the entire filter object.
async function search(req, db) {
  return db.collection("orders")
    .find(req.body.filter)
    .toArray();
}
```

Even though JSON parses successfully, keys and object structures can be **query operators**, not ordinary data. A JSON sanitizer stripping a few characters cannot constrain query capabilities.

Right direction: users choose **business values**, while code decides operators/field selectors.

```javascript
async function listOrders(db, principal, request) {
  const allowed = new Set(["NEW", "PAID", "SHIPPED"]);

  if (
    typeof request.status !== "string" ||
    !allowed.has(request.status)
  ) {
    throw new TypeError("Invalid status");
  }

  const filter = {
    tenantId: principal.verifiedTenantId,
    status: { $eq: request.status },
  };

  return db.collection("orders")
    .find(filter, {
      projection: { _id: 0, id: 1, status: 1 },
    })
    .limit(100)
    .toArray();
}
```

`$eq` is a fixed operator written by the server. `request.status` is strictly a string value, never used as a raw field name, operator, or nested filter object.

Requirements:
- Schema-validate JSON types/nesting/keys.
- Never merge request objects into privileged filters.
- Never accept arbitrary operators as an implicit public contract.
- Limit query cost, list sizes, and timeouts.
- Enforce independent authorization/tenant scoping.
- Use typed builders if provided by the framework.

## 16. ORMs and Query Builders: Values Must Stay Bound Down to the Driver Layer

An ORM does not automatically guarantee every query is safe. An ORM typically provides:
- Filters by field/typed values.
- Criteria/AST query builders.
- Named/positional parameters.
- Raw SQL/HQL/JPQL fragments.
- Dynamic identifier helpers.
- Bulk update/insert operations.

APIs in the first group can be safe when used properly. Helpers accepting **raw query source** can still introduce injection if developers insert input.

### 16.1. Review generated SQL and parameter arrays

Pseudocode example:

```text
query structure:
    SELECT id FROM products
    WHERE tenant_id = $1 AND category = $2

parameters:
    [trustedTenantId, clientCategory]
```

A useful regression test checks:
1. SQL structure does not change when input changes.
2. Input appears in **parameters**, not in the SQL source string.
3. Dynamic column/table choices go strictly through an allowlist.
4. Any library call using `unsafe/raw/literal` is reviewed separately.
5. Authorization and tenant restrictions are not bypassed.

### 16.2. Mass assignment is a different bug

Passing raw request JSON into an ORM entity can let clients control `role`, `ownerId`, or `isAdmin`. This is **mass assignment**, not automatically fixed by SQL parameterization. Use dedicated request DTOs, field allowlists, and service authorization.

## 17. OS Commands: Argv Arrays Separate Data from the Shell, Yet Option Injection Remains

An application constructs a shell command:

```python
# DO NOT: filename data is concatenated into shell source.
import os

def unsafe_hash(path):
    os.system("sha256sum " + path)
```

A sanitizer stripping `;` or `&` does not cover shell syntax, whitespace, quoting, command substitutions, or differences across shells.

It is better **not to invoke a shell when unnecessary**:

```python
import subprocess
from pathlib import Path

def hash_file(path: Path) -> str:
    result = subprocess.run(
        ["/usr/bin/sha256sum", "--", str(path)],
        shell=False,
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    return result.stdout
```

Here:
- Executable path is dictated by code.
- `subprocess.run([...], shell=False)` passes an argument vector, without building a command string for a shell to parse.
- `"--"` is supported as an end-of-options marker by **many, though not all** CLIs.
- Filenames still need path-root/ACL checks, not just argv safety.
- The process runs with least privilege and a timeout.
- Clients must not choose arbitrary executables/options.

**This is not SQL parameterization**, yet it follows an analogous principle: choose an API that keeps data at the **argument boundary**, preventing it from becoming a shell command.

### 17.1. Argument injection differs from shell injection

With `shell=False`, input starting with `-` can still be interpreted as an option by **the invoked program itself**. If the tool does not support `--`, use argument/path structures suitable for that tool or avoid that CLI.

Do not replace this with a regex banning `-` in all filenames; a filename starting with `-` can be valid in the domain. Pick a safe API/protocol and explicit policy.

## 18. XPath/XQuery: XML Escaping Does Not Replace Variable Binding

An XPath expression built via raw interpolation:

```python
# DO NOT: user text becomes XPath literal/source.
expression = "//customer[@name='" + name + "']"
rows = root.xpath(expression)
```

Using `xml_escape(name)` here addresses the wrong parser: XPath uses **expression grammar**, not XML attribute value grammar.

With `lxml`:

```python
def find_customers(root, name):
    if type(name) is not str or len(name) > 120:
        raise ValueError("Invalid name")

    return root.xpath(
        ".//customer[@name = $wanted]",
        wanted=name,
    )
```

The XPath expression is fixed by the server, and `wanted` is a variable value bound through the processor's API.

### 18.1. Dynamic XPath selectors

If users can select filter fields, map business keys like `"customerId"`/`"name"` to developer-fixed XPath expressions. Do not allow raw untrusted XPath expressions even if the input contains only "valid" characters under XML grammar.

### 18.2. LDAP and XQuery have their own grammars

LDAP filter strings have escaping rules such as RFC 4515, while distinguished names have different rules. XQuery supports external variables in many processors. Do not use SQL escaping for LDAP or XML escaping for XQuery. Prefer library APIs with binding, or escape according to the exact grammar at the required position when binding is unavailable; restrict filter structure and data permissions separately.

## 19. GraphQL Variables Separate Data from GraphQL Document Source

**Unsafe:**

```javascript
// DO NOT: client term becomes part of GraphQL source.
const query =
  'query { search(term: "' + userTerm + '") { id } }';
```

**Better:**

```javascript
const query = `
  query Search($term: String!) {
    search(term: $term) { id }
  }
`;

const variables = { term: userTerm };
const result = await graphqlClient.request(query, variables);
```

Here `query` is a document controlled by code; `userTerm` is passed as a variable. However, if the resolver takes `term` and concatenates it into SQL, SQL injection still occurs. **GraphQL variables only protect GraphQL syntax**; they do not automatically protect SQL/NoSQL/XPath or authorization.

### 19.1. Custom scalars do not replace parameterization

A `SafeDocumentId` scalar can validate string length/charset/format. That is **validation**. Inside the resolver, you must still use DB parameters, tenant ACLs, and query budgets. If another service uses the ID in a new context, do not treat the "Safe" label as permission to skip sink policies.

## 20. Template Variable Binding Differs from Turning Input into Template Source

A web template has its own syntax:

```python
# Idea: template is developer-owned, data is a variable.
render_template("greeting.html", name=user_name)
```

In contrast:

```python
# DO NOT: user text is added into template SOURCE.
template_source = "Hello " + user_name
render_untrusted_template_source(template_source)
```

If the engine compiles `template_source`, untrusted text may be interpreted as **template syntax**. This is a form of template injection/SSTI.

Defenses:
- Developer-controlled template sources.
- User data passed via template variables.
- Do not expose arbitrary template/function evaluation.
- Template runtime must not receive unnecessary secrets/privileged objects.
- When generating HTML, **context-appropriate HTML autoescaping** is still required.
- If users are allowed to write templates, a different sandbox/capability threat model is required; **binding a few variables does not turn an untrusted template into trusted code**.

### 20.1. Output encoding differs from template parameterization

A template with HTML autoescaping keeps data from becoming HTML markup in supported contexts. However, if content is placed in **JavaScript source, CSS, or URL attributes**, different APIs/context policies may be needed; HTML text autoescaping is not a universal solution for every position.

## 21. HTML Sanitization Has Its Own Place — But Is Not SQL Protection

Suppose the product lets users compose rich text with `<strong>` and `<em>`. An allowlist-based HTML sanitizer may be needed, for instance:
- Retain only published tags.
- Strip event handler attributes.
- Control URL schemes/hosts.
- Remove active/unsafe elements.
- Check nested HTML/SVG/MathML per sanitizer policy.
- Use a tested, up-to-date library.

That is a **business decision about permitted markup content**.

After sanitizing HTML:
- If storing in DB, still use SQL parameters.
- If displaying in HTML, pick the proper sanitized HTML insertion policy.
- If logging, use structured logging and log-injection-safe representation.
- If exporting CSV, apply spreadsheet formula-injection policy.
- If sending to XML, use an XML writer per target format.
- If using as email subject, use mail header APIs.
- If using in URLs, parse/build according to URL grammar.

### 21.1. HTML sanitizers do not replace HTML output encoding for plain text

If the product **does not allow rich markup**, simply treat user input as text and use `textContent` or context-appropriate HTML output encoding. Do not parse it as HTML just to try stripping tags.

### 21.2. "Sanitized" is still not authorization

A note containing only allowed HTML can still carry another tenant's data, or contain a link to an out-of-policy resource. Markup-valid content does not determine whether the recipient is authorized to view it.

## 22. Canonicalization, Decoding, and Encoding in Order

A system may undergo multiple transformations:

```text
URL bytes
  -> percent decode
  -> JSON parse
  -> application normalize
  -> data model
  -> DB bind
  -> HTML/XML output encode
```

If validation runs **before the final decode step produces the representation actually used**, policy may be enforced on a value different from reality.

For instance, `%2F` can be seen as three percent-notation characters at one layer, and then become a slash at another layer when a URL decoder runs.

### 22.1. Maintain one canonical representation per domain

For resource IDs:
1. Define the canonical format.
2. Decode per protocol at the responsible boundary.
3. Validate the representation the service will use.
4. Do not decode repeatedly at will.
5. Do not silently strip/trim/casefold in ways that alter identity.
6. Use bind parameters or sink-safe APIs after validation.

**The goal is not "decode until the string looks clean."** Each decode can alter meaning and reopen the possibility of data becoming syntax.

### 22.2. Double encoding and output contexts

An HTML-escaped string such as `&lt;strong&gt;` is an **HTML source representation** for literal text or markup depending on position. If stored as logical data and HTML-escaped again on output, clients may see `&lt;strong&gt;` instead of `<strong>`.

Likewise, a URL-encoded string is not a generic "safe string" for SQL; XML-escaped text is not a safe XPath literal.

**Store logical values; encode exactly once at each output sink** (not once for the entire data lifecycle).

## 23. Second-Order Injection: Database Sources Can Still Be Untrusted

Injection does not occur only when an API initially receives a request. A flow might look like:

```mermaid
flowchart TD
    A["User submits profile text"] --> B["Validation + parameterized INSERT"]
    B --> C["Database stores data unchanged"]
    C --> D["Nightly reporting worker reads value"]
    D --> E{"How does worker use value?"}
    E -->|"Bind as value"| F["Safe SQL context"]
    E -->|"Concatenate into new query"| G["Second-order injection risk"]
    E -->|"XML/HTML writer"| H["Context-safe output"]
    E -->|"Raw template/source"| I["New injection boundary"]
```

Here, the fact that the **initial INSERT was parameterized** does not prove data stored in the DB has become trusted code. When the worker reads it back and concatenates it into a SQL/XPath/template command, the bug occurs on **the second consumption**.

### 23.1. Defenses when data crosses multiple systems

- DB records, queue messages, and cache entries keep the "untrusted data" label under the threat model.
- Consumers check schema/authorization at the consumption boundary.
- Consumers pick the right sink API rather than relying on the producer's sanitizer.
- Every pipeline has tests using data containing delimiters of the corresponding parser.
- Do not store multiple `raw`/`cleaned`/`safe` fields lacking contract definitions.

## 24. Authorization, Least Privilege, and Data Exfiltration

Parameterized SQL prevents values from altering query grammar, but does not automatically prevent:
- Users reading someone else's ID.
- Users updating resources they do not own.
- An export endpoint returning too many rows.
- Data from a secrets table appearing in a syntactically valid response.
- A service account having broader privileges than the workload needs.

**Must combine:**
1. Authentication of the principal.
2. Authorization by action/resource/tenant.
3. Query parameterization or typed query builder.
4. Least-privilege DB roles, separate read/write pools where appropriate.
5. Result size/quota/rate controls.
6. Structured audit logging.
7. Error responses that do not leak SQL/schema/stack traces.

A prepared query executed from a read-only account can still be a **confidentiality violation** if the role has overly broad `SELECT` privileges.

## 25. WAFs, Sanitizers, and Denylists Are Only Supplemental Layers

A WAF or rule blocking SQL keyword strings can help detect some anomalous requests, yet:
- Does not understand all business schemas.
- Does not see all second-order executions.
- Does not replace driver-level parameter binding.
- Can suffer from false positives/negatives.
- Is affected by differing encoding/normalization/path parsing.
- Does not know whether the caller is authorized to read a specific resource.

**Right order:** fix API call structure and authorization first; WAF/IDS/rate limits are defense in depth, not a reason to retain SQL string concatenation.

## 26. Testing: Proving Data Does Not Alter Query Structure

A test such as "when input contains a quote, the API returns 400" **does not prove parameterization**. It may merely prove a blacklist blocks one case, while simultaneously breaking valid data.

Stronger testing needs:
- Positive tests with text containing syntactically significant characters (e.g., quotes) stored/queried accurately.
- Tests inspecting query text/parameter arrays when the driver or mock supports it.
- Tests for numeric, UUID, Unicode, and max-length inputs.
- Tests verifying SQL query structure contains no raw user strings.
- Tests verifying dynamic field choices are strictly allowlisted.
- Tenant authorization tests.
- Result limit and timeout tests.
- Tests for stored procedures/worker consumers, not just controllers.

### 26.1. Unit tests with in-memory SQLite

```python
import sqlite3

def make_test_db():
    conn = sqlite3.connect(":memory:")
    conn.execute("""
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            display_name TEXT NOT NULL,
            tenant_id TEXT NOT NULL
        )
    """)
    conn.executemany(
        """
        INSERT INTO customers
        (id, display_name, tenant_id)
        VALUES (?, ?, ?)
        """,
        [
            (1, "O'Connor", "tenant-A"),
            (2, "Lan & Co", "tenant-A"),
            (3, "O'Connor", "tenant-B"),
        ],
    )
    return conn

def test_apostrophe_is_data():
    conn = make_test_db()
    try:
        rows = search(conn, "O'Connor", "tenant-A")
        assert rows == [(1, "O'Connor")]
    finally:
        conn.close()

def test_tenant_scope_is_applied():
    conn = make_test_db()
    try:
        rows = search(conn, "O'Connor", "tenant-B")
        assert rows == [(3, "O'Connor")]
    finally:
        conn.close()
```

`search` is the parameterized function from Section 6. This test proves an apostrophe can reside in a logical value and the query remains accurate; it **does not replace tests running the production driver** or code review if the app uses another SQL dialect.

### 26.2. Testing query objects via mock

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("uses PG bound values instead of SQL interpolation", async () => {
  const calls = [];

  const fakePool = {
    async query(command) {
      calls.push(command);
      return { rows: [] };
    },
  };

  const principal = { verifiedTenantId: "tenant-A" };
  const rawId = "O'Connor";

  await getOrder(fakePool, principal, rawId);

  assert.equal(calls.length, 1);
  assert.match(calls[0].text, /WHERE id = \$1/);
  assert.deepEqual(
    calls[0].values,
    ["O'Connor", "tenant-A"]
  );
  assert.equal(calls[0].text.includes(rawId), false);
});
```

`getOrder` is the Node.js `pg` function from Section 8. The test confirms **separation of SQL text and bound values** at the driver invocation layer. Database integration tests are still needed to uncover behavior differences across drivers/ORMs/versions.

### 26.3. Testing properties rather than a single "malicious" string

Instead of writing a list of exploit payloads, generate harmless inputs with:
- Apostrophes and double quotes.
- Spaces, newlines, tabs.
- Ampersands, percents, underscores.
- Unicode and emojis.
- Empty strings, max lengths.
- Text resembling a command that must be treated as **text data**.
- Schema-invalid values.

**Invariant:** for every domain-valid value, **SQL statement structure stays unchanged**, while bound values vary with input. For out-of-domain values, the app rejects **before causing side effects**.

## 27. Testing Authorization and Zero Unauthorized Side Effects

An implementation with proper parameterization but missing permission checks still leaks data.

Example test plan with two tenants:
- Principal A is permitted to read A's order `O-42` → success.
- Principal B uses the same `O-42` → denied or sees no record per policy.
- Principal A cannot set `tenantId = "B"` in the request body to escalate scope.
- Read-only user cannot invoke write mutations.
- Failed operations do not send emails, log sensitive data, or update the DB prior to authorization.
- Cache/DataLoader partitions by tenant/principal when data has distinct permissions.
- API errors do not distinguish resource existence if policy aims to prevent enumeration.

### 27.1. Parameterization does not replace object ownership policies

Using a prepared query with `WHERE id = ?` is syntactically right, yet without `tenant_id`/ACL or service authorization, users can still retrieve other IDs. **BOLA/IDOR is an authorization bug**, not SQL injection.

## 28. Testing Multi-Context Transformations and Nested Consumers

Input can flow to many places:
1. REST API receives JSON.
2. Application binds into database.
3. Queue stores event.
4. Worker generates XML report.
5. UI renders HTML.
6. Cron job searches data via a dynamic query.

Each step needs separate tests per **the parser it invokes**:
- JSON parser accepts only proper data types.
- Database INSERT/SELECT uses bind parameters.
- Queue consumer does not treat raw data as config/code.
- XML writer keeps text inside text nodes.
- UI uses DOM text APIs or HTML escaping.
- SQL is built from allowlists and bound values.
- Authentication/authorization are not lost across services.

### 28.1. Do not use "sanitized upstream" as proof

A worker can be invoked by multiple producers. If only producer A sanitizes while producer B does not, or a migration changes normalization logic, the consumer may mishandle data. Consumers should **protect their own sinks**, without relying on an uncontrolled transformation chain elsewhere.

## 29. Comprehensive Test Matrix

| Scenario | Boundary | Expectation |
| --- | --- | --- |
| Name `O'Connor` | SQL value binding | Matches exact data, strips no characters |
| Username with quote/semicolon | SQL binding | SQL structure unchanged |
| Valid numeric value | SQL expression | Parsed to proper type and bound |
| Out-of-range numeric value | Domain validation | Rejected |
| Unknown sort field | SQL structure | Rejected by allowlist |
| Unknown sort direction | SQL structure | Rejected |
| Overly long `IN` list | Query budget | Rejected before DB |
| `LIKE` literal containing `%` | Pattern semantics | Escapes wildcard per contract |
| Raw NoSQL object with operator-like keys | NoSQL query builder | Does not forward raw object |
| Non-string JSON `status` | NoSQL schema | Rejected |
| ORM raw query helper | ORM boundary | Does not concatenate input into query text |
| Stored procedure dynamic SQL | DB routine | Bound internally |
| Shell filename starting with `-` | Process arguments | Option policy and argv |
| User-supplied shell command string | Shell parser | Not used |
| XPath value with quote | XPath | Variable binding |
| Arbitrary text in LDAP filter | LDAP parser | Escaped/bound per filter grammar |
| GraphQL term with quote | GraphQL source | Passed via variables |
| Template input resembling delimiters | Template engine | Data variable only |
| HTML text with `<`/`&` | DOM/HTML sink | Text encoding/`textContent` |
| Rich HTML with non-allowlisted tag | HTML sanitizer | Rejected/stripped per policy |
| XML text with `<`/`&` | XML sink | XML writer encodes |
| URL query with `&` | URL builder | Proper component encoding |
| Percent-encoded slash | Canonicalization | No extra decode after validation outside contract |
| DB-sourced text entering worker SQL | Second-order | Still binds parameters |
| Tenant A accesses B's ID | Authorization | Rejected/no data |
| Prepared query returns all rows | Availability | Result/timeout limits |
| API uses read-only account | DB least privilege | No writes, yet still restricts SELECT |
| WAF blocks keywords | Perimeter | Does not replace prepared queries |
| Failed query returns raw DB stack | Error handling | Does not leak information |
| Library/DB version upgrade | Regression | Run unit/integration tests |

## 30. Case Study: Multi-Tenant Order Search and Report Export

A product has:
- A REST endpoint searching orders by `status`/`customerName`/`sortBy`.
- A PostgreSQL database containing multiple tenants.
- A background worker exporting data to XML.
- A dashboard displaying customer names in HTML.

### 30.1. Weak design

```text
User input
  -> general sanitizer removes quotes and semicolons
  -> SQL string concatenation
  -> DB result
  -> XML string concatenation
  -> frontend innerHTML
```

Problems:
- Input is altered and can violate business semantics.
- The sanitizer does not know SQL dialect/context.
- SQL source remains influenced by raw input.
- Tenant scoping can be bypassed if users pick arbitrary tenant IDs.
- XML source can be broken by `<`/`&` characters.
- HTML source can be interpreted by the browser as markup.
- WAF/blacklists merely mask the design flaw.
- No query limits or clear database privileges.

### 30.2. Target design

```mermaid
flowchart TD
    A["HTTP JSON body"] --> B["Schema + semantic validation"]
    B --> C["Verified principal/tenant"]
    C --> D["Business sort/filter allowlist"]
    D --> E["Prepared SQL + bounded pagination"]
    E --> F["Tenant-scoped repository"]
    F --> G{"Output?"}
    G -->|"XML export"| H["XML writer; text/attributes"]
    G -->|"Web dashboard"| I["HTML text/DOM APIs"]
    J["Read-only DB account + query timeouts"] --> E
    K["Audit + quotas + data rights"] --> F
```

**Input contract:**

```json
{
  "status": "PAID",
  "customerName": "O'Connor",
  "sortBy": "created",
  "direction": "desc",
  "limit": 50
}
```

**Server behavior:**
1. Parse JSON and reject wrong types/unknown fields.
2. Derive tenant from authenticated principal.
3. Allowlist `status`, `sortBy`, `direction`.
4. Bound `limit` within range.
5. Use query builder with sort SQL fragment from trusted literals.
6. Bind `customerName`, `status`, tenant, and limit/offset via the driver.
7. Read using an account with `SELECT` on only the required views/tables.
8. XML exporter uses a serializer to place names into text nodes.
9. Frontend uses `textContent` for plain text.
10. Verify export/download permissions against tenant and resource.
11. Enforce statement timeouts, result sizes, and audit events.

### 30.3. What parameterization **does not** solve in this case study

- Users lacking export permission, even if the query is syntactically valid.
- An overly large `limit` consuming excessive resources.
- Reports containing unauthorized PII.
- Workers using XML string concatenation.
- Frontends using unsafe `innerHTML`.
- DataLoader/caches returning another tenant's record.
- User-chosen destination URLs for report delivery causing SSRF.
- Logs containing full query params/PII.

**Protect per sink and per permission**, rather than relying on a "sanitized" label.

## 31. Common Anti-Patterns

| Anti-pattern | Why is it wrong? | Replacement |
| --- | --- | --- |
| Strip quotes then concatenate SQL | Data still becomes syntax | Prepared/bind parameters |
| Block words `SELECT`/`DROP` | Diverse dialects/contexts, false positives | Never let users write SQL source |
| Custom SQL escaping via regex | Error-prone across dialects/encodings | Driver parameters |
| `String.format` for HQL/JPQL | HQL data turns into query | Named parameters |
| ORM using `raw/unsafe` with input | Bypasses binding | Typed builder/parameter API |
| Identifier sanitizer only filters characters | Still allows picking unauthorized columns | Business allowlist |
| Bind `ORDER BY ?` expecting column selection | Parameter is a value, not an identifier | Trusted identifier mapping |
| Build SQL `IN` list via join | Values become syntax | Multiple binds/array parameter |
| Bind `LIKE` without pattern policy | Wildcard abuse broadens results | `LIKE` escaping for literal search |
| Pass raw JSON as MongoDB filter | Client controls operators | Typed filters and fixed operators |
| Bind outer stored procedure but concatenate SQL inside | Recreates injection sink | Parameterize inside the routine |
| Shell-escape a few characters | Does not cover shell grammar | Trusted executable + argv |
| `shell=False` but allow arbitrary options | Argument injection | End-of-options/option allowlist |
| XML-escape strings for XPath | Different grammar | XPath variables |
| GraphQL variables then concatenate SQL in resolver | Only protects GraphQL source | SQL binding in resolver |
| HTML-sanitize then concatenate SQL | HTML context differs from SQL | SQL parameters |
| SQL-bind then use `innerHTML` | XSS at output sink | DOM text/HTML encoding |
| Pre-escape then store in DB | Double encoding/identity corruption | Store logical data |
| Decode multiple times after validation | Policy representation mismatch | Canonicalize/validate before use |
| Trust DB values as trusted code | Second-order injection | Bind at the consumer |
| Use WAF instead of fixing code | Does not replace trust boundaries | Fix APIs and defense in depth |
| "Prepared" without authz | BOLA/IDOR still exists | Resource/tenant permissions |
| Valid query without limits | Availability/DoS | Timeouts, quotas, pagination |
| Test only blocking quotes | False confidence | Verify query structure + bound params |

## 32. Code Review Checklist: Sanitization and Parameterization

1. Does input come from HTTP, file, queue, DB, webhook, or AI output?
2. Which parser/decoder processes it before business validation?
3. Does the value have a clear type, range, length, and canonical contract?
4. Is there a generic "sanitize" function without a stated context?
5. Is data stripped/altered in ways that break identity or business semantics?
6. Is there string concatenation/interpolation in SQL/HQL/JPQL?
7. Do all SQL **values** pass through the driver's bind API?
8. Are there raw SQL/ORM/query builder escape hatches using untrusted text?
9. Do dynamic identifiers/sorts/operators use business allowlists?
10. Are `IN` lists bound per value or as an array per dialect?
11. Are `LIKE` wildcards handled according to the search contract?
12. Are stored procedures with dynamic SQL parameterized internally?
13. Do NoSQL filters have fixed operators/field names from code?
14. Are JSON object/array inputs forwarded directly to the database?
15. Do shell invocations avoid raw command source and use argv?
16. Is program option injection prevented per tool semantics?
17. Are paths/filenames confined to proper directories and ACLs?
18. Do XPath/XQuery use variables or structured expressions?
19. Do LDAP filter/DN contexts use dedicated escaping/binding?
20. Are GraphQL documents fixed with input passed via variables?
21. Are template sources developer-controlled?
22. Does plain HTML text use output encoding/DOM text APIs?
23. Does rich HTML have an up-to-date allowlist sanitizer matching policy?
24. Does XML use an XML writer rather than concatenating raw tags?
25. Do URL/HTML attribute/JS/CSS contexts have dedicated encoders/policies?
26. Are there extra decode/normalize steps after validation?
27. Is database/queue content reused as code/query source?
28. Does authorization account for principal/action/resource/tenant?
29. Does the database account follow least privilege?
30. Are query/process/resource limits sufficient?
31. Does error handling hide SQL/schemas/stack traces and secrets?
32. Do tests include positive data containing delimiters?
33. Do tests inspect query source and parameter arrays?
34. Do tests prove another tenant's data is not leaked?
35. Do tests cover workers, stored routines, and output contexts?
36. Do framework, driver, and DB dialect upgrades have regression tests?

**A variable named `sanitizedInput` or a call to `escape()` is not proof of security.** You must trace **which API receives the data and whether that API treats it as a value or syntax**.

## 33. Self-Assessment Questions

1. How do sanitization and parameterization differ in mechanism?
2. Why does blocking single quotes not prevent SQL injection in all contexts?
3. How do prepared statements handle valid data containing quotes?
4. Why can dynamic `ORDER BY` not simply be bound like a string value?
5. How does a business allowlist differ from identifier character validation?
6. When building an `IN` list, why does one placeholder not automatically turn CSV into multiple SQL values?
7. Why does a bound `LIKE` pattern still need domain-specific wildcard handling?
8. Can HQL/JPQL/ORM be vulnerable to injection, and when?
9. Is a stored procedure using outer bindings guaranteed to be safe?
10. Why can a raw JSON filter constitute NoSQL query syntax?
11. How does a typed NoSQL builder help if operators are fixed in code?
12. Which boundary does `subprocess.run([...], shell=False)` protect?
13. Why does an argv array still require option-injection controls?
14. How does XPath variable binding differ from XML escaping?
15. Why do GraphQL variables prevent GraphQL injection without preventing SQL injection in resolvers?
16. Why must an HTML sanitizer not be treated as a SQL sanitizer?
17. Is HTML output encoding still needed when data is read from a prepared `SELECT`?
18. What must be done when users are allowed to enter rich HTML?
19. Why can a URL-decoding pass after validation alter data meaning?
20. What is second-order injection? Is DB content always trustworthy?
21. Why does a prepared query not replace tenant/owner authorization?
22. Does a read-only account prevent all data exposure via `SELECT`?
23. Does parameterization bound query CPU/time?
24. Why are WAF blacklists only defense in depth?
25. Is a test checking only for a 400 response on quotes sufficient to prove prepared SQL?
26. How can you test that the SQL query template stays invariant when input changes?
27. Why should you test personal name data containing apostrophes?
28. In a DB → XML → HTML pipeline, what boundary protection does each step need?
29. If user input is used in SQL and later in a shell, can one sanitizer be reused?
30. What core security goal must be proven at every parser boundary?

## 34. Summary

**Sanitization does not replace parameterization** because they solve **two different problems**. Sanitization/normalization can alter or restrict content according to a data contract; parameterization keeps **values separate from query/command syntax** through the parser/driver's API. Whenever a suitable bind API exists, the primary injection defense is **keeping query structure code-controlled and binding untrusted values**, not filtering characters and hoping concatenated command strings remain safe.

Structural exceptions—column names, sort directions, table selection, query operators—require **business allowlists and trusted identifier/query builders**, not a "generic SQL sanitizer." When handling `LIKE`, distinguish **SQL syntax safety** from **pattern semantics**: wildcard policies may require extra escaping while bound parameters must still be preserved.

The same principle applies across other systems: NoSQL uses typed filters with fixed operators, OS commands use trusted executables and argv arrays, XPath/XQuery uses variable binding, GraphQL uses variables, template engines use data binding, and HTML/XML/URL outputs use **context-appropriate** encoders/writers. Every time data enters a new parser, the boundary must be re-established. Data stored in a DB or queue can still cause **second-order injection** if concatenated into syntax by a later consumer.

Finally, **binding does not replace authorization, least privilege, or resource limits**. A prepared query can still read another tenant's documents, return too many rows, or slow down the system if business permissions and query budgets are wrong. Testing must prove both that **command structure stays invariant across inputs** and that **callers cannot exceed their privileges**.

**Core review question:** "Did we merely *transform the string so it looks cleaner*, or did we use the proper API ensuring data **cannot become syntax for the invoked parser** — and then verify permissions, resource limits, and output context?"
