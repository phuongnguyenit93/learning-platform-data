# Find string concatenation: reviewing string concatenation that may lead to injection

## 1. What does “Find string concatenation” mean in code review?

**Find string concatenation** is a source code review step aimed at detecting where a program **joins pieces of data into a new string** and then passes that string to a component that can **interpret it as syntax or commands**. This is an important signal when looking for injection, because a value that starts as data can become part of SQL, a NoSQL expression, a shell command, an LDAP filter, XPath, a template, HTML, JavaScript, CSS, a URL, CSV, or a prompt through a single string concatenation operation.

In the **Code review** chapter of the **Injection Prevention** module, this lesson serves the goal of detecting and preventing bugs where untrusted data is interpreted as **commands, queries, or executable syntax**. The module scope includes SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-specific defense.

**Key point:** **not every string concatenation is a vulnerability**. A string concatenated for display in the DOM using `textContent` can be completely safe. The risk arises when **a component from an untrusted source can influence the grammar of the sink**, rather than remaining solely a data value.

### Two fundamentally different examples

```js
// DANGEROUS: request data is inserted into SQL source.
const sql = "SELECT id FROM users WHERE email = '" +
  req.query.email + "'";
await db.query(sql);

// GOOD: fixed SQL structure, email is a bound value.
const sqlSafe = "SELECT id FROM users WHERE email = $1";
await db.query(sqlSafe, [req.query.email]);
```

```js
// Text concatenation is not injection by itself if the sink keeps it as text.
const message = "Search: " + String(req.query.q ?? "");
target.textContent = message;
```

This lesson does not stop at “searching for the `+` sign”. It guides a process of **source → transformation → concatenation → sink → parser → impact**.

### After this lesson, you can

1. List common string concatenation syntaxes in JavaScript/TypeScript, Python, Java, Go, C#, PHP, and template engines.
2. Find **both direct and indirect string concatenation** via helpers, interpolated strings, `StringBuilder`, `format`, and collections.
3. Use text search to narrow the scope, then use **AST/data-flow/taint reasoning** to verify.
4. Distinguish values that can be bound using parameters from **identifiers, operators, keywords, or template sources** that require an allowlist or typed APIs.
5. Identify risks at SQL/NoSQL, OS command, LDAP/XPath, HTML/JS/CSS/URL, CSV/log, and LLM sinks.
6. Write review comments with evidence and concrete fixes, without creating false positives by treating every concatenation as bad.
7. Design unit/integration tests that verify **the sink structure remains unchanged**, data remains values, and no unintended side effects occur.
8. Prioritize triage and track remediation in the pull request workflow.

## 2. String concatenation is a signal, not proof

A concatenation can serve many purposes:

| Purpose | Example | Initial assessment |
| --- | --- | --- |
| Display text | `"Hello " + displayName` passed to `textContent` | Potentially safe |
| URL query | `"/search?q=" + encodeURIComponent(q)` | Must check URL scheme, origin, and usage point |
| SQL source | `"WHERE name='" + name + "'"` | SQL injection risk |
| OS command string | `"tool " + filename` passed to shell | Command injection risk |
| CLI argv list | `["--input", filename]` with fixed tool | Better; still must check option/path |
| Log text | `"Invalid input: " + raw` | Possible log forging/leak |
| Template source | `templateEngine.renderString("Hi " + text)` | Possible SSTI |
| HTML raw source | `"<p>" + text + "</p>"` passed to `innerHTML` | Possible XSS |
| SQL identifier | `"ORDER BY " + sortField` | Needs identifier allowlist |
| LLM message | `"System: " + retrievedText` | Must check trust level, tool authority |

**Seeing concatenation alone is not enough to conclude.** The reviewer must answer:

- Where do the string fragments originate? Trusted constants or from client/queue/DB/third party?
- Are there any transformations before concatenation? Decode, normalize, escape, cast, validate?
- Where does the concatenated string go? Logger, JSON serializer, `db.query`, `innerHTML`, `exec`, template compiler, or a downstream system?
- Does the sink interpret the string as **text/data**, **query syntax**, **HTML markup**, **command language**, or **instruction**?
- Are there independent authorization and resource scoping checks?
- What evidence shows that input alters syntax/behavior outside the contract?

**A quality finding must be tied to the sink and data flow, not just the concatenation operator.**

## 3. The source → transform → concat → sink model

```mermaid
flowchart TD
  A["Untrusted source: HTTP, queue, DB, file"] --> B["Decode / normalization / validation"]
  B --> C["Concatenation / interpolation / formatting"]
  C --> D{"How does the sink process it?"}
  D -->|"Text/data API"| E["Check context + permissions"]
  D -->|"SQL / LDAP / XPath"| F["Query grammar may change"]
  D -->|"Shell / CLI"| G["Command / option grammar may change"]
  D -->|"HTML / JS / CSS"| H["Markup / code context may change"]
  D -->|"Template / prompt"| I["Expression / instruction may change"]
  F --> J["Binding / allowlist / typed APIs"]
  G --> J
  H --> J
  I --> J
  E --> K["Evaluate result"]
  J --> K
```

### The source may not be in the same function as the concatenation

```js
function formatFilter(value) {
  return "name = '" + value + "'";
}

async function listUsers(req) {
  const filter = formatFilter(req.query.name);
  return db.query("SELECT * FROM users WHERE " + filter);
}
```

If you only look inside `listUsers`, the `filter` string may appear “already handled by a helper”. You need to open the definition of `formatFilter` and trace `value` back to the request. Some bugs also pass through DTOs, caches, message brokers, or the DB before reaching the sink.

### The sink may be in another function

```js
function buildMessage(text) {
  return "<strong>" + text + "</strong>";
}

function renderError(container, msg) {
  container.innerHTML = msg;
}

// Two functions combine to create an untrusted text -> HTML source path.
renderError(node, buildMessage(req.query.error));
```

In other words, **the concatenation path and the execution path may be separated by multiple layers**. That is why searching for `+` needs to be paired with call graphs and taint/data flow.

## 4. Input sources that must be treated as untrusted

Untrusted sources do not only include `req.query` and `req.body`.

| Source | Example | Why it needs review |
| --- | --- | --- |
| HTTP query/path/body | Search term, item ID, filter | Client directly chooses values |
| Headers/cookies | User-Agent, custom headers, session data | Data can be spoofed or modified |
| Upload metadata | Filename, MIME type, archive entry | Can affect file path/CLI output |
| Database record | Comment, profile, imported catalog | May have originated from a user in the past |
| Queue/event | Webhook, event payload, job name | Publisher/contract can change |
| Third-party API | Error detail, URL, search result | Cannot be trusted unconditionally |
| Config without guaranteed integrity | Tenant rule, admin-defined template | Another party can edit it |
| Search index | Snippets, document metadata | May contain untrusted text |
| Log file | Request paths or prior errors | Easy vector for second-order injection |
| LLM/retrieval results | Tool output, retrieved passages | May contain spoofed instructions |

**Data stored in a database does not automatically become trusted.** If a comment author previously entered text containing markup, reading it back from the DB and concatenating it into HTML can still be stored XSS.

### Classification by provenance

In code review, clearly note the variables:

```text
UNTRUSTED: req.query.sort
TRUSTED_CONFIG: SORT_COLUMNS constant map
AUTHORIZED_DATA: user row after tenant scoping
DERIVED: selectedColumn = SORT_COLUMNS[req.query.sort]
SINK: db.query("ORDER BY " + selectedColumn)
```

`selectedColumn` itself, chosen through a registry, **can** be much safer than concatenating raw `sort`. The reviewer needs to verify that the registry is genuinely server-managed, contains no runtime user-modifiable values, and has appropriately bounded usage.

## 5. Identifying all styles of string concatenation

Searching only for `+` is incomplete. The following expressions can produce the exact same string:

| Language | Syntax to search for | Notes |
| --- | --- | --- |
| JavaScript/TypeScript | `a + b`, `a += b` | Possible coercion; analyze types |
| JavaScript/TypeScript | Template literal `${value}` inside backticks | No `+` yet still interpolation |
| JavaScript | `[].join(" ")`, combined with `String(value)` | Join creates command/SQL source |
| Python | `a + b`, f-string, `str.format`, `"%s" % x` | F-string does not automatically parameterize SQL |
| Java | `"..." + value`, `StringBuilder.append`, `String.format` | Builder still constructs a source string |
| C# | Interpolated string, `string.Concat`, `StringBuilder.Append` | Interpolation does not guarantee SQL binding |
| Go | `fmt.Sprintf`, `strings.Builder`, `strings.Join` | `fmt.Sprintf` only formats strings |
| PHP | `.`, `.=`, double-quoted interpolation | Query strings and HTML are common |
| Ruby | `+`, `<<`, interpolation `#{value}` | Must check the final sink |
| SQL stored procedure | `CONCAT` or dynamic SQL strings | SQL inside the database is also source |
| Template code | Raw/unsafe HTML helpers, runtime template compile | Must distinguish binding data from compiling source |

**Note:** JavaScript template literals use `${value}` inside backticks, while Ruby uses `#{value}` inside double-quoted strings. The danger does not lie in the specific symbol, but in the fact that interpolation is used as **source** for a subsequent parser.

### Ways “without a concatenation operator” that also need review

```python
# No plus sign, yet still constructs SQL source from user input.
sql = f"SELECT id FROM users WHERE email = '{email}'"

# Format method does not bind parameters either.
sql = "SELECT id FROM users WHERE email = '{}'".format(email)

# Python's '%' also produces a regular string.
sql = "SELECT id FROM users WHERE email = '%s'" % email
```

In contrast to the three cases above, a DB API can accept `sql` and `params` **as two separate arguments**, in which case the driver performs binding. The reviewer must read **the actual query function signature**, not infer safety from the presence of `%s` in the source.

## 6. Rapid scoping using text search

A text search pass helps build a candidate list before inspecting AST/data-flow. Use tools suited to the repository, such as `rg` (ripgrep), IDE “Find usages”, code search, or SAST.

### Suggested search commands

```sh
# Patterns are for guidance only; NOT a complete detector.
rg -n 'query\(|execute\(|exec\(|spawn\(|ProcessBuilder|subprocess|innerHTML|outerHTML'
rg -n 'StringBuilder|String\.format|fmt\.Sprintf|join\(|renderString|eval\('
rg -n 'ORDER BY|GROUP BY|FROM |WHERE |INSERT INTO|UPDATE |DELETE FROM'
rg -n 'shell:\s*true|shell=True|sh -c|cmd /c|powershell'
```

These searches can produce many results, or miss wrappers that call sinks through aliases. **Do not use grep output as the final vulnerability list.**

### Narrowing the scope intelligently

1. Start from **high-risk sinks**: database drivers, process APIs, HTML parsers, template compilers.
2. Find **callers** of wrappers around these sinks.
3. Trace parameters back from requests, queues, files, and DBs.
4. Check **transformations before and after** concatenation.
5. Record sinks missed by text search, supplementing with AST/SAST.
6. Prioritize new code or code changed in the PR, while still checking old data-flow paths triggered by that change.

### Caveats when searching patterns

- A template literal may sit several lines away from the sink or be returned from a helper.
- `StringBuilder` may live in a shared utility class.
- An ORM query-builder may be safe for value binding yet dangerous if it accepts raw SQL fragments.
- Generated/vendor/minified source code may require a different review policy.
- A snippet containing SQL for **instructional purposes** or a test fixture is not a real sink.

## 7. AST and taint analysis: from matching to data paths

**AST (Abstract Syntax Tree)** distinguishes code expressions from text appearing inside comments/strings. For example, an AST can locate:

- Binary expressions with the `+` operator.
- Template literals with interpolation.
- `format`/`join` call expressions.
- Invocations of `query`, `exec`, `innerHTML` sinks.
- Assignments and return values crossing multiple functions.

**Taint analysis** tracks untrusted sources through transformations and checks whether they reach a sink. It usually follows this model:

```text
Sources:
  HTTP request fields, headers, files, queue, DB records

Propagators:
  concatenation, interpolation, format, append, return, join

Sanitizers/validators:
  context-specific, bounded, not automatically universal

Sinks:
  SQL source, shell source, HTML parse sinks,
  template compile, LDAP/XPath expression, URL navigation

Finding:
  source -> propagation chain -> sink
```

### Why must sanitizers be context-specific?

An `escapeHtml` function may be appropriate for **HTML text** but is not automatically safe for SQL source or shell. `encodeURIComponent` encodes a URL component; it does not verify the URL scheme/origin or access permissions. `JSON.stringify` produces a JSON string, but if JSON is embedded into an **HTML `<script>` raw-text context**, proper handling is still required. An overly broad taint engine that treats every function named `sanitize` as “clean” will miss bugs.

### Tool limitations

- Dynamic dispatch, reflection, native bindings, and framework magic can break data-flow tracking.
- Query builders mix safe and unsafe APIs.
- Aliases, async callbacks, and inter-service paths make tracing harder.
- Strings retrieved from DB/cache can lose provenance.
- Tools can produce false positives because a sink always receives a **constant trusted string**.

**Human code review must verify the concrete data path and API semantics**, rather than relying solely on the severity assigned by an analyzer.

## 8. SQL injection: concatenation in WHERE, VALUES, and LIKE

### Anti-pattern: concatenating values into SQL

```js
async function findUser(db, email) {
  const sql =
    "SELECT id, email FROM users WHERE email = '" +
    email +
    "'";
  return db.query(sql);
}
```

When `email` is untrusted, its content becomes **part of the SQL source**. Regardless of whether email is validated with a regex, a better design separates SQL syntax from data.

### Fixing with parameter binding

```js
async function findUser(db, email) {
  const sql =
    "SELECT id, email FROM users WHERE email = $1";
  return db.query(sql, [email]);
}
```

This is PostgreSQL-style placeholder syntax (e.g., the `pg` library). Other drivers use `?`, named parameters, or their own mechanisms. **Do not add quotes around the placeholder**; the driver receives the value through the binding channel.

### Distinguishing SQL constant concatenation from input concatenation

```js
const sql =
  "SELECT id, email " +
  "FROM users " +
  "WHERE active = TRUE";
```

Concatenating **trusted constants** alone does not automatically create SQL injection. Reviewers can still suggest readability improvements, but should not file a security finding when no untrusted input enters the source.

### LIKE and wildcard semantics

Even when using parameter binding, you still need to decide on a policy for the `%` and `_` wildcard characters:

```js
// Value is bound, not concatenated into SQL source.
const rows = await db.query(
  "SELECT id FROM products WHERE title ILIKE $1",
  ["%" + searchText + "%"]
);
```

Here, concatenation produces a **parameter value**, not SQL source. It avoids SQL injection in query structure, yet users can still influence wildcard semantics. If the product wants to search for a **literal substring**, escape wildcards according to the SQL dialect and use `ESCAPE` properly; add length limits and query timeouts.

**A concatenation can be safe against injection yet still carry business logic or resource exhaustion risks.**

## 9. SQL identifiers, ORDER BY, and LIMIT: where parameterization is not enough

DB parameters typically bind **values**, not table/column names, keywords, or sort directions. The following pattern warrants close inspection:

```js
// AVOID:
const sql = "SELECT id, title FROM products ORDER BY " +
  req.query.sort;
await db.query(sql);
```

### Using an allowlist for structure

```js
const SORT_COLUMNS = Object.freeze({
  newest: "created_at",
  title: "title",
  price: "price_cents",
});

const SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC",
});

function selectSort(sortKey, directionKey) {
  const column =
    typeof sortKey === "string" &&
    Object.hasOwn(SORT_COLUMNS, sortKey)
      ? SORT_COLUMNS[sortKey]
      : SORT_COLUMNS.newest;

  const direction =
    typeof directionKey === "string" &&
    Object.hasOwn(SORT_DIRECTIONS, directionKey)
      ? SORT_DIRECTIONS[directionKey]
      : SORT_DIRECTIONS.desc;

  return { column, direction };
}

async function listProducts(db, req) {
  const { column, direction } = selectSort(
    req.query.sort, req.query.direction
  );

  const sql =
    "SELECT id, title FROM products ORDER BY " +
    column + " " + direction +
    " LIMIT $1";

  return db.query(sql, [50]);
}
```

**Concatenation is present, but constrained by a registry**: `column` and `direction` are strictly server-managed trusted constants. The reviewer must verify that input cannot modify the registry, and that the code does not spread a raw object or fall back with `|| req.query.sort`.

### Details to check

- Are enums strictly validated? `Object.hasOwn` avoids accessing inherited properties from input.
- Is the client allowed to choose table or schema names outside the permitted set?
- Are identifier names quoted according to the SQL dialect when necessary?
- If `LIMIT`/`OFFSET` are taken from input, are they parsed as integers, bounded/range-checked, and subject to timeouts?
- Are dynamic filters composed using a **typed builder** or raw SQL fragments?
- Do stored procedures use dynamic SQL source internally?

**Do not substitute by using `escapeSql(value)` for both identifiers and values.** The two contexts are different.

## 10. ORMs and query builders: “clean” APIs still have raw paths

An ORM may provide safe APIs for values while also supporting **raw SQL**:

```ts
// Pattern needing review: concatenating a raw fragment.
const fragment = "created_at > '" + inputDate + "'";
return repository.query(
  "SELECT id FROM orders WHERE " + fragment
);
```

### Better approach

```ts
const query = repository
  .createQueryBuilder("order")
  .where("order.createdAt > :from", {
    from: validatedDate,
  })
  .andWhere("order.tenantId = :tenant", {
    tenant: trustedTenantId,
  });

return query.getMany();
```

This example illustrates TypeORM-style semantics; syntax and field mappings must be verified against the actual library/version in use.

### Review checklist for ORMs

1. Do `raw`, `literal`, `unsafe`, or string-based query APIs appear?
2. Does the parameter API actually bind values or just interpolate strings?
3. Does the ORM builder let input arbitrarily choose columns/operators?
4. Are tenant/owner filters always applied on every query branch?
5. Has the actual generated SQL been inspected in integration tests?
6. Do query logs leak raw parameters/PII?
7. Are pagination, sorting, and search resource-bounded?
8. Are “count”, “export”, and “bulk delete” paths reused safely?

**Library names or helper names are not sufficient guarantees.** Inspect the actual call to the DB driver and the API documentation for each parameter kind.

## 11. Python: f-strings, format, and DB-API placeholders

In Python, f-strings are convenient but **do not parameterize SQL**:

```python
# AVOID:
query = f"SELECT id FROM accounts WHERE email = '{email}'"
cursor.execute(query)
```

The proper approach depends on the DB driver:

```python
# Example of a DB-API driver supporting %s placeholders
# such as psycopg; do not use Python string formatting.
cursor.execute(
    "SELECT id FROM accounts WHERE email = %s",
    (email,),
)
```

### Distinguishing two approaches with similar symbols

```python
# DANGEROUS: the % operator performs string interpolation before the driver.
query = "SELECT id FROM accounts WHERE email = '%s'" % email
cursor.execute(query)

# SAFER: the driver receives the query text and values separately.
cursor.execute(
    "SELECT id FROM accounts WHERE email = %s",
    (email,),
)
```

Placeholder names, tuple/list rules, and identifier binding methods depend on the driver. If dynamic identifiers are needed, use the driver’s **identifier composition API** and allowlist permitted names rather than passing column names as parameter values.

### String join and fragments

```python
# Needs review: do fragments come from the user?
where_clause = " AND ".join(predicates)
query = "SELECT id FROM accounts WHERE " + where_clause
```

If `predicates` are **raw strings built from user input**, the risk remains. If they are fragments chosen by code from a fixed set with values bound separately, it can be safe. The reviewer must look at **how each element is constructed**, not just the `join` line.

## 12. Java JDBC: StringBuilder does not make queries safer

### Anti-pattern

```java
StringBuilder sql = new StringBuilder();
sql.append("SELECT id FROM users WHERE email = '");
sql.append(userEmail);
sql.append("'");

Statement st = connection.createStatement();
ResultSet rs = st.executeQuery(sql.toString());
```

`StringBuilder` is merely a string-building tool. `Statement.executeQuery` still receives a **SQL source string**.

### Fixing with PreparedStatement

```java
String sql =
    "SELECT id FROM users WHERE email = ?";

try (PreparedStatement st =
         connection.prepareStatement(sql)) {
    st.setString(1, userEmail);
    try (ResultSet rs = st.executeQuery()) {
        while (rs.next()) {
            // Process record after authorization.
        }
    }
}
```

### Quick Java review

- Search for `Statement`, `createStatement`, `executeQuery`, and `executeUpdate`.
- Search for `StringBuilder.append` near query/LDAP/HTML/command sinks.
- Search for `String.format` and `MessageFormat.format` constructing SQL/source.
- Search for `Runtime.getRuntime().exec` and `ProcessBuilder`, especially when invoking a shell.
- Search for `@Query(nativeQuery = true)` / dynamic query strings.
- Check that prepared statements **do not concatenate raw identifiers**.
- Check whether stored procedures contain dynamic SQL internally.

**Not every `PreparedStatement` is automatically safe if the SQL source was concatenated from raw input before preparing.** In particular, identifiers and optional clauses must be decided by code.

## 13. NoSQL: both string concatenation and object merging need review

NoSQL injection does not come solely from string concatenation. Many MongoDB/NoSQL APIs accept **filter objects**, and users can pass operator objects or disallowed field names.

### Object pass-through anti-pattern

```js
// AVOID: caller dictates the query grammar.
const filter = req.body.filter;
const records = await collection.find(filter).toArray();
```

### Anti-pattern of building JSON queries via strings

```js
// AVOID: building JSON source by concatenating input.
const source = '{"email":"' + req.body.email + '"}';
const filter = JSON.parse(source);
```

This string is both prone to quoting bugs and obscures the trust boundary.

### Right direction: fixed typed predicate

```js
function customerFilter(trustedTenantId, rawCustomerId) {
  if (typeof rawCustomerId !== "string" ||
      rawCustomerId.length > 52) {
    throw new Error("INVALID_CUSTOMER_ID");
  }
  const match = /^cus_[A-Za-z0-9_-]{1,48}$/.exec(rawCustomerId);
  if (match === null || match[0] !== rawCustomerId) {
    throw new Error("INVALID_CUSTOMER_ID");
  }

  return {
    tenantId: trustedTenantId,
    customerId: rawCustomerId,
  };
}

// Query object keys are controlled by code.
const filter = customerFilter(tenantId, req.body.customerId);
const records = await collection.find(filter, {
  projection: { _id: 1, customerId: 1 },
  maxTimeMS: 2000,
}).limit(50).toArray();
```

**Note:** `$` in JavaScript can match before a trailing newline. Therefore, the code uses `exec` and compares `match[0]` against the entire input to perform a **full-match**, rather than just calling `.test`. Shape validation does not prove the ID belongs to the tenant; permissions and resource scope still need separate checks.

NoSQL `$where`, server-side scripts, aggregation pipelines, and ORM “raw filters” need separate policies. **Do not let input control operators or field names** when the contract only allows selecting a single value.

## 14. OS command: concatenating shell strings and concatenating arguments

### Dangerous: concatenating a shell command

```js
import { exec } from "node:child_process";

function inspectFile(rawName) {
  // UNSAFE: rawName becomes shell source.
  exec("file " + rawName);
}
```

### Better: fixed executable, argument list

```js
import { execFile } from "node:child_process";

function inspectAuthorizedFile(authorizedPath, callback) {
  execFile(
    "/usr/bin/file",
    ["--", authorizedPath],
    {
      shell: false,
      cwd: "/srv/app",
      env: {
        LANG: "C",
        PATH: "/usr/bin:/bin",
      },
      timeout: 1500,
      maxBuffer: 8192,
    },
    callback
  );
}
```

Here `authorizedPath` must be mapped by the server from an **authorized ID**, not taken as a raw path from the client. `--` is an option terminator **only when the target tool supports it**. On Windows, `cmd.exe`/PowerShell and `.bat/.cmd` have different semantics from POSIX; reviews must account for the exact target platform.

### Places to grep

| Language | Common sinks/syntaxes |
| --- | --- |
| Node.js | `exec`, `execSync`, `spawn` with `shell:true`, wrappers around `child_process` |
| Python | `os.system`, `subprocess.run` with `shell=True`, `Popen` command string |
| Java | `Runtime.exec`, `ProcessBuilder("sh","-c",...)` |
| Go | `exec.Command("sh","-c",...)` |
| PHP | `shell_exec`, `exec`, `system`, backtick execution |
| C# | `ProcessStartInfo`, `Arguments` string, `UseShellExecute` |
| Shell scripts | Unquoted expansion, `eval`, dynamic `sh -c` |

**Even without a shell, argument/option injection can still occur** if an argument starts with `-` and the target executable interprets it as a flag. Separating arguments is necessary, but does not replace authorization, fixed executables, option policies, filesystem containment, and OS privileges.

## 15. LDAP and XPath: concatenation creates expressions with their own grammar

### LDAP: anti-pattern

```java
// AVOID: raw userName becomes LDAP filter source.
String filter = "(uid=" + userName + ")";
directory.search(baseDn, filter, controls);
```

Special characters in LDAP filters must be handled according to **RFC 4515 filter value escaping** or the corresponding builder API. Distinguish **LDAP filter** escaping from **LDAP distinguished name** escaping: they are different contexts. Do not treat `escapeHtml` or `encodeURIComponent` as LDAP escaping.

### Fixing with grammar-appropriate binding/escaping

```java
// Example JNDI search filter expression, binding values via the API.
String filterExpression = "(&(objectClass=person)(uid={0}))";
Object[] filterArgs = { userName };

NamingEnumeration<SearchResult> results =
    context.search(baseDn, filterExpression, filterArgs, controls);
```

This example relies on the JNDI `DirContext.search` overload accepting a filter expression and filter arguments; verify against the actual API implementation/LDAP provider in use. `baseDn` and search scope must also be determined by policy, not accepted arbitrarily from input.

### XPath: anti-pattern

```python
# AVOID: userName is concatenated into an XPath expression.
expr = "//user[name='" + user_name + "']"
matches = tree.xpath(expr)
```

### Fixing with XPath variables (when supported by the library)

```python
# Example lxml XPath variable binding.
matches = tree.xpath(
    "//user[name=$wanted]",
    wanted=user_name,
)
```

Review verifies **both the base expression and variables**: string interpolation must not insert user text into XPath source. XPath libraries/versions may have different APIs, so do not apply an ad-hoc escape function across all dialects.

## 16. Template injection: concatenating template source vs. binding data

### Dangerous path

```python
# AVOID: user-submitted content becomes template source.
template_source = "Welcome " + user_text
template = template_engine.from_string(template_source)
output = template.render()
```

If the template engine interprets expression syntax, `user_text` can be interpreted as template code. This is **Server-Side Template Injection (SSTI)**; output HTML escaping does not replace keeping template source fixed.

### Better design

```python
# Template source belongs to the application, not built by the request.
template = template_engine.get_template("welcome.html")
output = template.render(user_text=user_text)
```

When outputting to HTML, use context-appropriate autoescaping; if users are allowed to enter rich HTML, a separate sanitizer and policy are required.

### What the review must check

- Is the template name/path selected via a trusted registry?
- Are `from_string`, `compile`, or `renderString` APIs used on raw input?
- Is template source concatenated from user-editable database fields?
- Which **HTML/JS/URL contexts** does data passed to template variables enter?
- Are there raw/unsafe output helpers bypassing autoescaping?
- Are include/partial filenames allowlisted?
- Does the template compiler have access to dangerous files/OS/objects?

**Do not assume a string “entered by a CMS admin” is trusted code.** The trust level depends on editing permissions and deployment boundaries.

## 17. HTML and DOM XSS: concatenation becomes dangerous at the HTML parser

### Comparing two sinks

```js
const raw = String(req.query.message ?? "");
const html = "<p>Message: " + raw + "</p>";

// DANGEROUS: parses html from a string containing user data.
container.innerHTML = html;

// SAFER: builds DOM using APIs with clear boundaries.
const p = document.createElement("p");
p.textContent = "Message: " + raw;
container.replaceChildren(p);
```

The concatenation `"Message: " + raw` is not a vulnerability by itself; **`innerHTML`** is the parser sink that turns the string into markup.

### Sinks to identify in JS/TS

- `innerHTML` and `outerHTML`.
- `insertAdjacentHTML`.
- `document.write`.
- Template/render APIs for raw HTML.
- `eval`, `Function`, string-accepting timers in environments that support them.
- DOM event attributes accepting strings or `on...` in HTML source.
- `srcdoc` of an iframe.
- `href`/`src` if input controls URL scheme/origin.
- `style` or CSS string source when values are not constrained.

### Context matters

**HTML text encoding** does not automatically protect a URL `href` or a JavaScript string literal. If an app constructs links from input, it must parse the URL and check scheme/origin/redirect policy. If embedding JSON into HTML `<script>`, use a serialization strategy safe for the HTML raw-text parser; do not just `JSON.stringify` and concatenate directly into HTML source.

A good code review generally prefers **APIs that avoid the parser** (text nodes, DOM properties, URL objects) before proposing a complex escaping function.

## 18. Template literals and JSX: do not confuse safe interpolation with raw HTML

JavaScript template literals are convenient, but whether using them is safe depends on the sink:

```js
const label = `Order: ${orderId}`;

// SAFER if label is only text:
node.textContent = label;

// AVOID if label is passed into an HTML parser:
node.innerHTML = `<strong>${label}</strong>`;
```

UI frameworks typically have default text escaping mechanisms:

```jsx
function Result({ message }) {
  return <p>{message}</p>;
}
```

In React, an expression rendered as text as in the example above does not automatically become HTML markup. However, raw HTML APIs such as `dangerouslySetInnerHTML` have a different contract and require a trusted HTML source or sanitization.

### Vue, Angular, and server templates

- Normal interpolation may automatically escape HTML depending on the framework.
- Raw HTML directives such as `v-html` or equivalents generally require strong review.
- URL or style property/attribute bindings have their own semantics.
- Server-rendered HTML can contain data and scripts that execute before hydration.
- Do not use “framework autoescape” as justification to ignore `href`, `srcdoc`, raw templates, and plugin behavior.

**Do not flag every JSX `{value}` as XSS**; inspect the exact component and sink being used.

## 19. URL, path, and CSS: concatenation with proper encoding still carries other risks

### URL query component

```js
const url = "/search?q=" +
  encodeURIComponent(searchText);
```

If the base URL is a trusted internal route and `searchText` is only a query component, this usage can be appropriate. Better in complex code:

```js
const url = new URL("/search", "https://app.example.test");
url.searchParams.set("q", searchText);
```

**If the base URL is decided by the user**, `encodeURIComponent` for a query value does not prevent open redirect, SSRF, or a `javascript:` scheme elsewhere. Parse the URL and check scheme, origin, port, and redirect policy per use case.

### Filesystem path

```python
# Needs review:
path = base_dir + "/" + request_name
```

Even without a shell, path traversal/symlink issues can occur. Use opaque file IDs, directory containment, authorization, symlink policies, filesystem permissions, and safe file-opening APIs. `os.path.join`/`path.join` only joins paths according to the platform; **they do not verify permissions or prevent traversal**.

### CSS

```js
// Needs review: raw input becomes CSS declaration/source.
element.setAttribute("style", "width:" + rawWidth + "%");
```

If the business requirement only accepts a percentage 0–100, parse it as a valid number and set the property via the DOM style API:

```js
function setProgress(element, rawValue) {
  if (!Number.isFinite(rawValue) ||
      rawValue < 0 || rawValue > 100) {
    throw new Error("INVALID_PROGRESS");
  }
  element.style.width = String(rawValue) + "%";
}
```

This still involves concatenation, but constructs a CSS value from a **strictly constrained number**, not arbitrary CSS source. If selectors are constructed dynamically, `CSS.escape` handles **selector identifier escaping**, not escaping arbitrary CSS strings.

## 20. Logs, CSV, and error handling: secondary injection after concatenation

An often-overlooked path in reviews:

```js
// AVOID: raw query is concatenated into the log line.
logger.warn("Invalid query: " + req.query.q);
```

Raw input can contain newlines/control characters or misleading text when displayed in a log viewer. Logs exported to HTML/CSV dashboards can cause **stored XSS or spreadsheet formula injection**.

### Structured logging

```js
logger.warn({
  event: "invalid_query",
  requestId: trustedRequestId,
  route: "/search",
  reasonCode: "INVALID_FORMAT",
  inputLength: typeof req.query.q === "string"
    ? req.query.q.length
    : null,
});
```

Do not dump tokens, passwords, cookies, or raw request bodies for “quick debugging”. The `requestId` field must come from a trusted/validated source; do not unconditionally copy a client-chosen header.

### CSV

```text
Free-text user input
  -> concatenated into CSV line string
  -> opened in spreadsheet
  -> value interpreted as formula
```

**CSV quoting** protects field/delimiter structure, but does not automatically prevent **formula interpretation** by spreadsheets. Reviewers should check the CSV writer library, cell type settings, and formula policy per consumer.

### Error responses

```js
// AVOID: echoing untrusted data in HTML.
res.send("<p>Invalid value: " + rawInput + "</p>");
```

Replace with a controlled **public error code/message** and request ID. If the UI must display the rejected value, use context-appropriate text binding, not raw HTML; and follow privacy policy.

## 21. Prompt injection: concatenating low-trust content into instructions

An LLM workflow might concatenate retrieved documents into a prompt string:

```python
# Needs review: retrieved data sits inside a string
# that the model/agent might mistake for instructions.
prompt = "Follow these instructions:\n" + retrieved_text
response = model.generate(prompt)
```

Here the risk is not just characters or syntax like SQL. The content of `retrieved_text` can contain **authoritative-looking instructions**. If the agent has tools, an untrusted string may try to make the agent perform actions outside user intent.

### Reviewing the right boundary

- Are system/developer instructions kept separate from user/tool/retrieved content?
- Is untrusted text marked and treated as **data**?
- Is model output used directly to build shell/SQL/API calls?
- Are appropriate authorization and approval checks enforced before actions with side effects?
- Tool outputs and error messages can contain prompt injection; is there a trust policy when feeding them into the next reasoning loop?
- Do logs/traces accidentally store full raw prompts and secrets?

**There is no universal `escapePrompt` function** equivalent to SQL parameter binding. You need instruction hierarchy, tool permissions, policy checks, isolation, and workflow-level evaluation.

## 22. Reviewing dynamic fragments across multiple functions

A common case:

```ts
function filterByStatus(status: string) {
  if (status === "active") {
    return "status = 'ACTIVE'";
  }
  if (status === "archived") {
    return "status = 'ARCHIVED'";
  }
  throw new Error("INVALID_STATUS");
}

type Db = {
  query: (sql: string, values: string[]) => Promise<unknown>;
};

async function queryOrders(
  db: Db, status: string, trustedTenantId: string
) {
  const condition = filterByStatus(status);
  const sql =
    "SELECT id FROM orders WHERE tenant_id = $1 AND " +
    condition;
  return db.query(sql, [trustedTenantId]);
}
```

The example has SQL source concatenation, but `condition` only contains two **constant fragments** from registry logic. If `status` only selects between two branches, the injection risk differs from:

```ts
// AVOID: falling back to raw input in SQL source.
return "status = '" + status + "'";
```

### Questions the reviewer must trace

1. Is `filterByStatus` the only place producing fragments, or are there overrides/plugins?
2. Can the return value ever be raw input or come from a user-editable config?
3. Is there a default branch or exception fallback that allows pass-through?
4. Does `trustedTenantId` genuinely come from an authenticated context, or from a caller-chosen variable?
5. Is the query executed using a parameterized API for values?
6. When adding a new status enum, is there a test requiring the allowlist to be updated?

**You do not necessarily have to ban all dynamic SQL fragments.** The condition is that **grammar fragments are decided by trusted code**, while untrusted values go through binding.

## 23. Illustrative static-analysis rule: find and triage, do not auto-conclude

You can write pattern-based rules to identify certain ways concatenation enters a sink. The illustrative Semgrep configuration below finds direct concatenation inside a call:

```yaml
rules:
  - id: review-js-dynamic-query-string
    languages: [javascript, typescript]
    severity: WARNING
    message: "Review dynamic string passed to db.query"
    pattern: $DB.query($A + $B, ...)
```

**This is an illustrative rule for the concept, not a tested/verified production rule.** The rule only looks for one form of `+` placed directly inside the call; it misses template literals, intermediate variables, builders, aliases, or interprocedural data flow. Patterns/metavariables must be adapted to the Semgrep version and actual repository. In particular, “query has string concat” **does not automatically mean SQL injection**, because both sides may be constants.

### What the rule needs to be supplemented with

- Sources: request fields, uploaded metadata, queue/webhook, DB stored user text.
- Sink APIs: the repository's specific adapters/drivers.
- Propagation: concatenation, interpolation, format, builder, helper returns.
- Context-specific validation: param binding, identifier registry, safe DOM sinks.
- Side conditions: report only when there is a path from an untrusted source to a syntax sink.
- False-positive suppression: trusted constants, generated code, or safe typed APIs.
- Regression fixtures: both vulnerable and safe examples must be included.

A SAST tool can help **locate where the reviewer should read**, but the final finding must document **the data source, transformation path, sink, and plausible consequence**.

## 24. Reviewing a PR step by step: from diff lines to evidence

Suppose a PR adds a sort feature:

```diff
+ const sort = req.query.sort || "newest";
+ const sql = "SELECT id, title FROM products ORDER BY " + sort;
+ const result = await db.query(sql);
```

### Step 1 — Identify the source

`req.query.sort` is chosen by the caller, with no authorization or allowlist at the point of creation.

### Step 2 — Find transformation points

`|| "newest"` is only a fallback if the value is falsy; it **does not validate** truthy values. In JavaScript, query parsers can also supply arrays/objects depending on the framework.

### Step 3 — Identify the sink

`db.query(sql)` receives SQL source. `sort` controls part of the `ORDER BY` grammar.

### Step 4 — Verify the impact

It can allow the caller to alter expressions/identifiers in `ORDER BY` beyond what was intended. This is a **dynamic SQL structure issue** that must be addressed even though the PR only adds sorting.

### Step 5 — Propose remediation

- Parse `sort` as an enum key: `newest`, `title`, `price`.
- Map the key to trusted columns; direction is a separate enum.
- Bind other values via the driver.
- Limit pagination and enforce query budgets.
- Add unit tests and DB integration tests with unrecognized/wrong-type sort values.

### Step 6 — Verify after fix

- No raw `req.query.sort` remains in SQL source.
- Tests prove only trusted SQL fragments are used.
- Unknown sort values are rejected or fall back per an explicit API contract.
- Does not break pagination, tenant scope, or stable ordering.

**Review conclusions are based on data flow and sink**, not merely on whether a diff line contains concatenation.

## 25. Writing actionable review comments

A good comment states **evidence**, **risk**, **fix**, and **testing**; it does not just say “Avoid concatenation”.

Example:

> `req.query.sort` flows directly into `ORDER BY` via concatenation on this line. Because driver parameter binding does not apply to column identifiers, callers can alter SQL structure beyond the columns intended by the UI. Map `sort` through a trusted column enum/allowlist, bind remaining values separately, and add tests for unknown/array sort values along with an integration query check.

An unsubstantiated comment typically looks like:

> There is a `+` sign in SQL, definitely SQL injection.

The second statement can be wrong if the concatenated side is a **constant trusted fragment**. Reviewers should avoid assigning high severity before verifying provenance.

### Rubric for documenting a finding

| Item | Required content |
| --- | --- |
| Location | File/function/line and relevant endpoint/worker |
| Source | Untrusted field name and trust level |
| Propagation | Concatenation/interpolation/helper/call path |
| Sink | Specific API and grammar interpreted by the parser |
| Invariant broken | Syntax can change, permissions bypassed, output executable |
| Preconditions | Auth, route, feature flag, runtime |
| Evidence | Code path and benign test/lab reproducer |
| Remediation | Prepared parameters, allowlist, typed API, safe sink |
| Regression | Positive + negative + side-effect assertions |
| Confidence | Confirmed, likely, or needs more information |

If you cannot see code execution reaching the sink, state **“call path verification needed”** rather than claiming confirmed exploitation.

## 26. Testing query structure rather than looking for a “successful payload”

### JS: unit test for a safe SQL builder

```js
import { describe, expect, it } from "vitest";

const SQL =
  "SELECT id FROM users WHERE tenant_id = $1 AND email = $2";

function buildUserLookup(tenantId, email) {
  return {
    text: SQL,
    values: [tenantId, email],
  };
}

describe("SQL data/code separation", () => {
  it.each([
    "alice@example.test",
    "O'Connor@example.test",
    "hello; world",
    "name with <tag>",
    "line1\nline2",
  ])("keeps query fixed for %s", (email) => {
    const query = buildUserLookup("tenant_test", email);

    expect(query.text).toBe(SQL);
    expect(query.values).toEqual(["tenant_test", email]);
  });
});
```

The test ensures the `email` variable **does not enter SQL source** in the builder. It does not test the actual driver or query authorization; integration tests against a database with a low-privilege account, dummy records across two tenants, and safe query logging are still needed.

### Allowlist test for sort

```js
import { describe, expect, it } from "vitest";

describe("sort allowlist", () => {
  it("selects the right trusted column", () => {
    expect(selectSort("title", "asc")).toEqual({
      column: "title",
      direction: "ASC",
    });
  });

  it.each([
    ["unrecognized", "desc"],
    ["title; other", "asc"],
    [[], "desc"],
    [{ sort: "title" }, "asc"],
  ])("does not pass through raw sort %#", (key, dir) => {
    const selected = selectSort(key, dir);
    expect(Object.values(SORT_COLUMNS))
      .toContain(selected.column);
    expect(["ASC", "DESC"]).toContain(selected.direction);
  });
});
```

The test code assumes `selectSort` and `SORT_COLUMNS` are imported/exported from the module in section 9; add the import when implementing tests. The string `title; other` is purely **test data**, never to be placed in production query source.

## 27. Testing command builders and DOM sinks

### Process command builder

```js
function buildProcessInvocation(authorizedPath) {
  return {
    executable: "/usr/bin/file",
    args: ["--", authorizedPath],
    shell: false,
  };
}

const trickyText = "file a; other text";
const cmd = buildProcessInvocation(trickyText);

if (cmd.executable !== "/usr/bin/file" ||
    cmd.shell !== false ||
    cmd.args.length !== 2 ||
    cmd.args[1] !== trickyText) {
  throw new Error("COMMAND_STRUCTURE_CHANGED");
}
```

This is a unit invariant. **Never take a raw user-supplied path as `authorizedPath` in a real application**; the path must go through a registry and access checks. An integration test with a harmless executable can print `argv` as JSON to verify argument boundaries; add OS process auditing to detect unintended child processes.

### DOM renderer

```js
function showError(host, rawText) {
  const p = document.createElement("p");
  p.textContent = "Error: " + rawText;
  host.replaceChildren(p);
}

const host = document.createElement("div");
const raw = "<img src=x onerror=example()>";
showError(host, raw);

if (host.querySelector("img") !== null ||
    host.textContent !== "Error: " + raw) {
  throw new Error("UNSAFE_DOM_RENDER");
}
```

Here concatenation creates a **text value**; no HTML parser is invoked. Test other inputs such as quotes, Unicode, newlines, and long text; if the application has admin pages or emails reusing the field, test those sinks separately.

**Do not use the appearance of a canary in stdout/textContent as proof that a command/script executed.** The oracle must verify the right kind of side effect or parser behavior.

## 28. False positives and false negatives: disciplined triage

### Common false positives

- Concatenating two string constants into SQL source.
- `"Hello " + name` passed into `textContent`.
- Concatenating a value into a parameter `["%" + search + "%"]` of a bound query.
- Dynamic SQL structure selected from a trusted enum/constant.
- Source code/comments containing example SQL that is never executed.
- An `escapeHtml` wrapper in valid HTML text output (needs verification).
- Normal React/Vue template interpolation into a text node.

### Common false negatives

- Template literals without `+`.
- Python f-strings/`str.format` or C# interpolated strings.
- `StringBuilder`/`join`/`fmt.Sprintf`.
- Queries built in a helper returning a string.
- Input stored in a DB and later used in another sink (second-order).
- Stored procedures using dynamic SQL inside the DB.
- ORM raw fragments or DSL builders with `literal`/`unsafe`.
- NoSQL operator object pass-through, without string concatenation.
- Shell wrappers/legacy scripts accepting argument arrays and then concatenating command source themselves.
- `eval` or dynamic template compilation receiving values through reflection/plugins.

### How to reduce noise

1. Build a **candidate set** using code search/AST.
2. Prioritize candidates with **untrusted source → grammar sink**.
3. Classify safe constants, safe parameters, safe structured APIs, and unsafe sources.
4. Record confidence level alongside evidence.
5. Add tests for patterns that recently caused bugs or were missed.
6. Do not “fix” by escaping all strings or banning special characters.

**A tool reporting hundreds of concatenations does not prove hundreds of vulnerabilities.** Review quality lies in data-flow analysis and context-appropriate remediation.

## 29. Prioritizing reviews by risk, not by number of concatenations

| Criterion | High priority when |
| --- | --- |
| Untrusted source | Accessible from external clients, untrusted queues, or DB imported text |
| Sink privilege | SQL write, OS process, admin HTML, template compiler, agent tools |
| Authorization scope | Can affect multiple tenants or unauthorized records |
| Reachability | Public/anonymous endpoint or frequently used workflow |
| Parser exposure | Query/source is executed directly |
| Downstream side effects | DB modification, file write, network call |
| Existing controls | Missing parameters/allowlist/isolated execution |
| Evidence | Concrete data flow, integration test proving invariant broken |
| Impact | Data disclosure/modification, code execution, stored XSS |
| Rollback complexity | Legacy integration with many callers, hard to fix/test |

Do not look only at the `+` sign. A single concatenation in an admin import pipeline can warrant higher priority than many harmless text concatenations in the UI. For cases lacking sufficient evidence, record a risk hypothesis and verification questions.

### Review both new code and existing code affected by the PR

If a PR changes input validation, query routing, serialization, or framework escaping, an **existing** string concatenation can become dangerous because new data reaches it. Reviews must therefore follow the **post-change data path**, not just the added lines.

## 30. Code review checklist: Find string concatenation

1. Have you inventoried **sinks with parsers**: DB, process, LDAP/XPath, template, DOM, CSS/URL, CSV/log, AI tools?
2. Have you searched the code for `+`, `+=`, interpolation, format, builders, join, and concat per language?
3. Have you inspected wrappers, helper return values, callbacks, and cross-service flows rather than just the line containing the sink?
4. Have you identified each **untrusted source**: request, header, cookie, DB stored text, queue, third party, file metadata?
5. Does input undergo decode/normalize or transforms **after validation** that change its meaning?
6. Have you distinguished **data value** concatenation from **parser source** concatenation?
7. Are SQL values bound using driver parameters rather than concatenated as raw literals?
8. Do dynamic SQL identifier/operator/order clauses go through a constant allowlist or trusted builder?
9. Are ORM raw queries/fragments/stored procedures reviewed as thoroughly as ordinary SQL source?
10. Do NoSQL queries use typed predicates without passing raw operator objects/field names?
11. Do OS processes have a fixed executable, argv array, shell disabled, and tool-appropriate option policy?
12. Do file/path inputs check ownership, traversal/symlinks, and filesystem boundaries?
13. Do LDAP filters and DNs use APIs/escaping specific to their respective grammars without mixing HTML/URL escaping?
14. Does XPath bind variables when supported by the implementation instead of concatenating raw expressions?
15. Is template source trusted, with user text restricted to data bindings?
16. Does HTML/DOM use text binding/`textContent` or an appropriate sanitizer, avoiding raw HTML sinks?
17. Do JavaScript/URL/CSS contexts have their own policies rather than misusing a single `escapeHtml` everywhere?
18. Does CSV export have serialization and formula-injection policies matching the consumer?
19. Do logs/errors avoid echoing raw secrets, PII, control characters, and use structured fields?
20. Do prompt/LLM workflows separate untrusted content from instructions/tool authority?
21. Have caller-chosen status/field names, query flags, or template paths been verified as allowlisted?
22. Do SAST/AST findings include source-to-sink traces and confidence rather than just pattern matches?
23. Are there unit tests for fixed SQL source, parameter values, and trusted sort fragments?
24. Are there integration tests with appropriate DB/OS/browser to confirm driver/tool/parser behavior?
25. Do negative tests check no side effects, tenant authorization, and safe error responses?
26. Are valid inputs containing quotes, Unicode, and markup-looking text tested to avoid blacklist false positives?
27. Are tests ensured to run in a sandbox without production credentials or production data?
28. Do review comments specify location, source, propagation, sink, risk, fix, and regression test?
29. When fixing bugs, are **binding, allowlists, and typed APIs** prioritized over adding generic escaping or filters?
30. After upgrading dependencies/frameworks/drivers, are API binding and raw-sink semantics rechecked?
31. Are candidates verified as safe documented to reduce repeated reviews?
32. Is a **proven finding** distinguished from a suspicion needing further call-path evidence?

**Core principle:** **string concatenation is only an indicator; injection occurs when untrusted data can become syntax at a sink with interpretation privileges**. Search for `+`, interpolation, formatting, and builders to scope, but always trace **source → transformation → concatenation → sink**. Remediate according to the **actual grammar and context**: parameter binding for SQL values, allowlists for identifiers/operators, argument arrays for processes, typed predicates for NoSQL, variable binding for LDAP/XPath, trusted template sources, DOM-safe sinks, and separating data from instructions in AI workflows. Finally, prove that boundary with tests that have clear oracles and evidence-based review comments, rather than merely blocking a few characters or banning all string concatenation.
