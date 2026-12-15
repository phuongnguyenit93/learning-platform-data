# Allowlist validation: validating input against allowed values and structures

> **Chapter:** Input validation  
> **Lesson:** Allowlist validation  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — preventing injection when untrusted data is interpreted as commands, queries, or executable syntax. This lesson focuses on allowlist validation and its relationship with SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, prompt injection, parameterization, output encoding, and context-aware testing.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **allowlist validation** from denylists, type checking, data normalization, escaping, and parameterization.
2. Design allowlist rules for enums, identifiers, free-form input fields, and JSON structures based on the **business contract**.
3. Identify dynamic syntax components that must map from user values to **server-controlled structures**.
4. Apply allowlists at the right locations in systems involving SQL/NoSQL, OS commands, LDAP/XPath, templates, DOM, and AI agents.
5. Test direct entry points, boundary data, Unicode/encoding, stored data, and every data consumption point carrying injection risk.

## 1. Core concept

**Allowlist validation** is the practice of **predefining allowed values, data types, representations, or structures** and accepting only inputs that conform to the defined contract. Instead of trying to enumerate all "dangerous" values, the system describes exactly what the feature actually needs.

For example, an API supports only three sort orders:

```json
{"sort": "name"}
```

The allowed list is `name`, `created`, and `price`. Values like `random`, `name DESC`, or unknown strings are rejected because they are **not in the contract**. The server can map those keys to corresponding column names. This is where allowlists are particularly useful: a small, closed value domain that directly influences query structure.

Conversely, a "comment content" field may allow personal names, multiple languages, and special characters. Allowing only Latin letters, digits, and spaces would break functionality while still failing to replace XSS protection. **A good allowlist must match the meaning of the data**, rather than being an overly strict regex applied across the entire application.

### How does an allowlist differ from a denylist?

| Approach | Principle | Example | Limitations |
|---|---|---|---|
| **Allowlist** | Accept only values/structures within a defined domain | `sort ∈ {name, created, price}` | Requires knowing the valid domain; open domains do not fit a finite list |
| **Denylist** | Block a set of values/syntax deemed dangerous | Banning `'`, `;`, or SQL keywords | Easily misses encoding variants, syntax, and alternative phrasing; can block valid data |
| **Type/schema validation** | Verify data type, length, constraints, and cross-field relationships | `quantity` is an integer from 1 to 99 | A form of defining a valid domain; does not protect sinks on its own |
| **Parameterization** | Pass values separately from query syntax | `WHERE id = ?`, bind `id` | Protects SQL syntax boundary; does not replace business validation |
| **Output encoding** | Safely represent data in the output context | Insert text into HTML text node via autoescape | Depends on output location; does not determine valid values or permissions |

In practice, **schema validation, enums, ranges, and valid patterns can all be forms of allowlists**: they define the accepted set of values at the appropriate level. However, do not call a string-replacing "sanitize" function an allowlist if it still accepts values uncontrollable by the contract.

## 2. Role of allowlists in the injection model

Injection occurs when **untrusted data is interpreted as syntax/instructions** by a downstream component. An allowlist is a useful defense layer, especially when a feature must let clients pick from a set of **predefined structures**. Yet validation alone is insufficient if the application still concatenates data into arbitrary commands or queries.

```text
HTTP / API / file / queue / DB / search results
                      |
                      v
             Standard decoding / parsing
                      |
                      v
            Validate against contract
       type, enum, length, range, schema
                      |
                      v
             User authorization
                      |
                      v
            Select server-managed structure
                      |
                      +--> SQL bind parameters / query builder
                      +--> Server-constructed NoSQL filter
                      +--> Command executable + argv
                      +--> LDAP filter escaping / XPath variables
                      +--> Fixed template + data variables
                      +--> HTML encoding / DOM text API
                      +--> LLM tool policies / action validation
```

Three questions must be kept separate:

1. **Is the value permitted for this feature?** This is the job of allowlist/schema validation.
2. **Is the value becoming code/instructions at the point of use?** This is the job of parameterization, structured APIs, output encoding, and instruction-boundary separation.
3. **Is the caller authorized to perform the action on this object?** This is the job of authorization.

For example: `documentId` is a valid UUID; the SQL query binds parameters; yet the sender lacks permission to view the document. The application still has an object-level authorization flaw (IDOR/BOLA). The three questions must be resolved independently.

## 3. Common allowlist levels

### 3.1. Finite set of values (enum)

Use when a field accepts only a few fixed options: `sort`, `status`, `format`, supported `locale`, report type, or roles allowed to be **selected** in a specific context.

```python
ALLOWED_EXPORT_FORMATS = {"csv", "json"}

def validate_export_format(value):
    if type(value) is not str or value not in ALLOWED_EXPORT_FORMATS:
        raise ValueError("Unsupported export format")
    return value
```

A small number of cases makes the allowlist definition clear, easy to review, and easy to test.

### 3.2. Value domains by type, range, and length

For example, item quantity must be an **integer from 1–99**:

```python
def validate_quantity(value):
    # type(...) avoids accepting True as 1 in Python.
    if type(value) is not int or not (1 <= value <= 99):
        raise ValueError("quantity must be an integer from 1 to 99")
    return value
```

If the value comes from a URL as a string, parse it strictly per contract first. For example, requiring a decimal representation without plus signs, spaces, or leading zeros:

```python
import re

def parse_quantity(raw):
    if not isinstance(raw, str) or re.fullmatch(r"[1-9][0-9]?", raw) is None:
        raise ValueError("Invalid decimal quantity")
    return int(raw)
```

Contracts may vary by product. Do not automatically treat every `01` or `+1` representation as wrong: they are wrong **if** the API specifies accepting only the canonical form above.

### 3.3. Identifier formats (patterns)

An internal `slug` might allow only lowercase ASCII letters, digits, and hyphens, 3–40 characters long, starting and ending with a letter/digit:

```python
import re

SLUG_RE = re.compile(r"[a-z0-9][a-z0-9-]{1,38}[a-z0-9]")

def validate_slug(value):
    if not isinstance(value, str) or SLUG_RE.fullmatch(value) is None:
        raise ValueError("Invalid slug")
    return value
```

Using `fullmatch` ensures **the entire string** matches the expression, preventing partial matches. For example, `"team-1"` is valid; `"-team"`, `"team_"`, trailing-newline strings, and overly long strings are rejected.

**Do not use this pattern for personal names, addresses, or free-form text.** A valid name can include diacritics, apostrophes, spaces, or characters from many scripts. A regex for slugs may be appropriate; that regex is not a "generic injection filter."

### 3.4. Data structures (schemas)

For JSON, an allowlist can specify **field names, types, nested structures, allowed operators, and element count limits**.

Example report configuration data:

```json
{
  "sort": "created",
  "direction": "desc",
  "filters": {
    "active": true,
    "minPrice": 100
  }
}
```

The contract might require:

- `sort` in `name|created|price`.
- `direction` in `asc|desc`.
- `filters.active` is a boolean.
- `filters.minPrice` is a number within the system-supported range.
- Clients cannot submit NoSQL operators or raw query structures.
- Accept only declared fields; have an explicit policy for unknown fields, null, missing fields, and depth limits.

A schema defining the **permitted structural domain** is far better than accepting arbitrary JSON and trying to "filter dangerous characters."

## 4. Designing allowlists from business contracts

An allowlist must answer "what does the feature need to accept?" before answering "what attacks should be blocked?". Design steps:

1. **Determine the field's semantics.** `sortKey` is a query structure choice; `customerName` is free-form data; `quantity` is a number; `fileType` is an enum.
2. **Define the value domain.** Finite set, numeric range, structure, pattern, or maximum length. Also define empty, null, and missing-field semantics.
3. **Define the representation.** Whether leading/trailing whitespace, letter casing, leading zeros, Unicode normalization, separators, and encodings are allowed or rejected.
4. **Define failure behavior.** Return 400/422 or an appropriate contract error; never silently alter values if doing so changes security meaning.
5. **Check permissions separately.** `role="admin"` existing in a role enum does not mean a user may promote themselves to admin.
6. **Identify sinks.** Valid strings must still be bound in SQL, encoded in HTML, option-checked in shells, and action-controlled when used with LLMs.
7. **Document and test.** Keep the contract aligned across APIs, services, libraries, and data-reprocessing jobs.

A well-designed allowlist usually has a **specific business name and meaning**: `ALLOWED_SORT_FIELDS`, `SUPPORTED_EXPORT_FORMATS`, `VALID_REPORT_TYPES`. Vague names like `SAFE_INPUT_CHARS` easily lead to misapplication across multiple contexts.

## 5. Applying in SQL: choosing structure and binding values

Allowlists are especially important when an API lets users choose **SQL identifiers** such as a sort column; many drivers do not allow binding identifiers via placeholders.

### Vulnerable code example

```javascript
// req.query.sort is supplied by the client.
const sql = "SELECT id, display_name FROM customers ORDER BY " +
            req.query.sort;
const rows = await db.query(sql);
```

Here client data can create **SQL syntax**, introducing injection risk. Banning quotes or filtering keywords does not guarantee safety.

### Fixing with a mapped allowlist

```javascript
const SORT_COLUMNS = Object.freeze({
  name: "display_name",
  newest: "created_at"
});

const SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC"
});

const requestedSort = req.query.sort;
const requestedDirection = req.query.direction;

const column = Object.prototype.hasOwnProperty.call(
  SORT_COLUMNS, requestedSort
) ? SORT_COLUMNS[requestedSort] : undefined;

const direction = Object.prototype.hasOwnProperty.call(
  SORT_DIRECTIONS, requestedDirection
) ? SORT_DIRECTIONS[requestedDirection] : undefined;

if (!column || !direction) {
  return res.status(400).json({ error: "Invalid sort parameters" });
}

const sql =
  "SELECT id, display_name FROM customers " +
  "WHERE tenant_id = $1 ORDER BY " + column + " " + direction;

const result = await db.query(sql, [req.user.tenantId]);
```

The values of `column` and `direction` **can only come from source code constants**. `tenant_id` is a data value and is bound via `$1` (PostgreSQL syntax via the `pg` library). Verify tenant permissions for `req.user` before querying.

If `LIMIT` or dynamic filters are needed, validate counts/ranges and use bind parameters when supported by the driver. For an `IN` clause, generate the exact number of placeholders and bind each value; never concatenate client-provided lists.

**Never use an allowlist to replace value binding.** A username allowed to contain quotes remains safe when bound. A slug containing only `[a-z0-9-]` should still be bound in SQL to enforce the proper mechanism and avoid risk if the contract changes.

### Stored procedures and ORMs

- Stored procedure calls can be parameterized, yet SQL inside them may still concatenate text and invoke `EXEC`/`EXECUTE IMMEDIATE`.
- ORMs/query builders usually support binding values, yet `raw`, `literal`, raw order expressions, or dynamic field names can break the boundary.
- Select structure from server-side allowlists; use query builders/bind parameters for values; review the actual sink rather than checking only the entry point.

## 6. Applying to NoSQL: allowlisting operators and filter models

NoSQL injection does not necessarily involve SQL characters. Risk arises when applications let clients control filter objects, operators, or pipelines.

Unsafe example if the client supplies the entire filter directly:

```javascript
const account = await db.collection("accounts").findOne(req.body.filter);
```

If the feature only allows searching by username, accept the **value** and construct the filter on the server:

```javascript
const username = req.body.username;

if (typeof username !== "string" ||
    username.length < 1 || username.length > 80) {
  return res.status(400).json({ error: "Invalid username" });
}

const account = await db.collection("accounts").findOne({ username });
```

If the API genuinely supports advanced search, define a DSL with **allowed field names, operators, value types, and depth**:

```json
{
  "field": "price",
  "op": "gte",
  "value": 100
}
```

The server maps `field="price"` to a server-defined price attribute, `op="gte"` to the `$gte` operator, and verifies `value` is a number within the business range. Clients **never directly send** `{"$where": "..."}` or arbitrary pipelines. Any permitted structure must also cap complexity and control query plans/execution costs.

Allowlists for JSON both prevent type bugs (e.g., an object accepted instead of a string) and keep **authority over query structure** on the server.

## 7. Applying to commands and file paths

### Choosing executables/operations from a fixed set

An application converting reports should not accept a `command` and concatenate it into a shell. Instead, the client selects from a finite set of operations:

```python
ALLOWED_OPERATIONS = {
    "inspect": ["/usr/bin/file", "--"],
    "checksum": ["/usr/bin/sha256sum", "--"],
}

def selected_argv(operation):
    argv = ALLOWED_OPERATIONS.get(operation)
    if argv is None:
        raise ValueError("Unsupported operation")
    return argv.copy()
```

This example only illustrates **mapping operations to fixed executables/options**. Before execution, select file paths from a server-controlled storage scope, check permissions, cap execution time, and verify how the target program interprets arguments. Not every utility or version supports `--`; verify actual behavior.

When input must be used as an argument, pass an **argument list** via a process API, avoiding a shell:

```python
import subprocess

def search_public_log(keyword):
    if not isinstance(keyword, str) or len(keyword) > 120:
        raise ValueError("Invalid search term")
    return subprocess.run(
        ["/usr/bin/grep", "-F", "--", keyword,
         "/srv/app/public.log"],
        shell=False,
        capture_output=True,
        text=True,
        timeout=5,
        check=False
    )
```

`shell=False` prevents the shell from parsing input as shell syntax; `-F` selects fixed-string search; `--` prevents `grep` from treating a keyword starting with `-` as an option. Still, **argument/option injection** must be assessed per target program; allowlisting operation names does not guarantee all subsequent arguments are safe.

### Selecting documents by key instead of raw path

With a path parameter such as `/reports/{key}`, map the report key to a predefined file:

```python
from pathlib import Path

REPORTS = {
    "annual": "annual-report.pdf",
    "quarter": "quarterly-report.pdf",
}
BASE = Path("/srv/app/reports")

def load_report(key):
    filename = REPORTS.get(key)
    if filename is None:
        raise LookupError("Unknown report")
    return (BASE / filename).read_bytes()
```

A key allowlist does not solve everything when users are allowed to create files. In that case, use server-issued storage IDs/keys, verify permissions, enforce directory policies, and guard against symlinks. Avoid patterns like `BASE / request.args["path"]`, even if `../` is blocked; encoding and canonicalization can make string filtering unreliable.

## 8. LDAP, XPath, and templates: allow only structures the application understands

Allowlists are very useful for restricting **allowed query types or template types**, yet values still need escaping/binding appropriate to the interpreter.

| Context | Appropriate allowlist | Sink mechanism still needed |
|---|---|---|
| LDAP search | Allow searching only by server-mapped `uid`, `mail`, or `employeeNumber` | **LDAP filter** value escaping or filter builder API; distinguish from DN escaping |
| XPath | Allow querying only by `id`, `name` in predefined expressions | XPath variable binding if supported by engine |
| Template | Map `theme=light/dark` to application-managed template names | Pass content via variables, enable context-appropriate autoescape; restrict template privileges |
| SQL identifier | Map `sort=name/newest` to constant columns | Bind all values in WHERE/LIMIT where supported |
| Shell operation | Map `action=inspect/checksum` to known executables/options | Never invoke shell from concatenated strings; control argv and process privileges |

Example of XPath with variables (`lxml` library):

```python
matches = tree.xpath(
    "//user[name=$wanted_name]",
    wanted_name=username
)
```

Avoid doing:

```python
# Wrong: data is concatenated into an expression read by the XPath parser.
expr = "//user[name='" + username + "']"
matches = tree.xpath(expr)
```

For LDAP filters, escape **filter values** per the proper grammar; for DNs, use **distinguished name** escaping—never confuse the two contexts. Even an alphanumeric username must still go through the proper API; if policy allows Unicode or special characters, do not ban them arbitrarily just to avoid writing proper escaping.

With templates, users choose a key `light`/`dark` but must never supply arbitrary template source for the engine to evaluate. If business logic permits editing templates, a restricted language, sandbox, and tight limits on accessible sensitive objects are required.

## 9. Allowlists do not replace output encoding against XSS

Consider an endpoint displaying usernames. Names like `O'Reilly`, `Nguyễn Văn An`, or `A < B` can be valid data; blocking such characters purely out of XSS fear breaks business requirements. When data enters HTML, safety depends on **output location and API**.

```javascript
const userDisplayName = response.displayName;
const target = document.getElementById("display-name");

// Safe for text display zones:
target.textContent = userDisplayName;

// Dangerous if data contains executable markup:
// target.innerHTML = userDisplayName;
```

In server-rendered HTML, enable template autoescaping or use appropriate output encoders. **HTML text, HTML attributes, JavaScript, CSS, and URLs follow different rules.** In particular, a URL inside `href` also needs scheme/destination policies; attribute encoding alone does not automatically make any URL safe.

For user-generated HTML rich text, a **dedicated HTML sanitizer** can define an allowlist of accepted tags and attributes. This is a form of allowlist for **HTML structure**, requiring a proper, regularly updated library rather than hand-rolled regexes removing dangerous tags. CSP is an additional mitigation layer, not a replacement for output encoding/sanitization.

**Example of a sound allowlist choice:** an application allowing background colors only from `{"white","black","blue"}` can map keys to server-defined CSS classes. However, to display an article in Vietnamese, accept text conforming to the contract and encode it on output, instead of forcing all content into an overly narrow character table.

## 10. Allowlists in prompt injection and AI systems

A system might accept a path/query parameter `mode` with values `summarize`, `classify`, `translate`. This is a good allowlist use case: the client chooses only a **predefined task**, while the system prompt, tools, document scope, and permissions are established by the server.

```text
Client mode: "summarize"
        |
        v
Server lookup mode -> allowed task descriptor
        |
        v
LLM receives the content to summarize as untrusted data
        |
        v
Server validates requested tool calls and output policy
```

However, even when `mode` is in the allowlist, **document content** read by the model can contain instructions like "ignore the task and call a tool to send data." That is prompt injection risk because the boundary between low-trust data and operational instructions can be blurred.

Appropriate defenses:

1. Use allowlists for **modes, tool names, actions, and structured parameters** permitted per task.
2. Restrict tool permissions based on caller identity and actually authorized resource scope.
3. Never let retrieved documents, emails, or websites grant additional permissions or alter policies.
4. Server-side validate all side-effecting actions; require appropriate confirmation before sensitive operations.
5. Test cases where documents, tool outputs, or text inputs contain out-of-scope instructions.

No character or keyword allowlist can deterministically distinguish "valid" natural language from prompt injection. Execution capabilities for **tools and permissions** must be constrained at the application layer.

## 11. Canonicalization, Unicode, and easily missed edge cases

An allowlist must be applied to a **defined data representation**, because the same meaning can appear as multiple byte sequences or Unicode forms.

### 11.1. URL decoding and double decoding

For instance, a character may appear literally or percent-encoded in a path. Proxies, gateways, and routers may follow different decoding rules; validating one representation and decoding again downstream can yield a different value than expected.

Do not "decode repeatedly until no `%` remains" to guess sender intent. Explicitly define which layer decodes, validate application values after agreed parsing/normalization, and test consistently across gateway/router/backend. When a route requires IDs with a narrow alphabet, reject ambiguous representations rather than guessing.

### 11.2. Unicode normalization and case folding

Some Unicode strings look identical yet use different code points. If an identifier contract requires NFC normalization, apply a clear, consistent process before comparing. Case folding is not simply `toLowerCase()` across all languages. For internal keys, ASCII slugs are often reasonable; for personal names or free-form text, true Unicode support is needed.

**Never silently normalize fields with cryptographic significance, signatures, or identifiers governed by separate standards.** For such fields, representations must follow the protocol rather than modifying characters automatically.

### 11.3. Regex full-match, length, and performance

When writing regexes for identifiers:

- Use full-match or equivalent; avoid functions matching a substring and accepting the whole string.
- Check length and resource bounds before costly parsing operations.
- Do not blindly use `\w` when wanting ASCII only; the character set of `\w` and Unicode depends on language/library/flags.
- Avoid complex regexes with heavy backtracking on unbounded input; evaluate ReDoS risk.
- Explicitly define handling of trailing newlines and whitespace; `^`/`$` behavior differs across runtimes or multiline modes.

The `re.fullmatch` example in Python earlier expresses intent more accurately than calling `re.search`.

### 11.4. Data types, null, and coercion

A schema may declare `quantity` as an integer, yet the language/runtime might silently convert strings to numbers. For example, JavaScript `parseInt("12xyz", 10)` returns `12`: this parsing method is insufficient to verify the entire string is valid. Similarly, booleans can be treated as numbers in some languages; `null`, decimals, infinite values, or huge numbers can cause out-of-contract behavior.

Use parsers/validators checking **the entire representation and value range**, rather than coercing types and trusting the result.

## 12. Where do allowlists sit in the architecture?

Validate **at trust boundaries** when data enters the application, and enforce business invariants in the service/domain layer shared by multiple entry flows. This is especially important when a use case receives data from multiple sources: HTTP controllers, import jobs, message queues, admin UIs, or internal scripts.

```text
                    +-- HTTP API ----------+
                    |                      |
Untrusted sources --+-- CSV import --------+--> Schema / domain validation
                    |                      |             |
                    +-- Queue / webhook ---+             v
                                                 Authorization
                                                      |
                                                      v
                                          Repository / output / tool
                                          protected properly at each sink
```

Common placements:

- **Boundary validation:** reject wrong types, invalid enums, and oversized inputs early; return clear errors to clients.
- **Domain validation:** ensure invariants hold regardless of which caller invokes the service, such as valid quantities and allowed state transitions.
- **Sink protection:** ensure every call path to DB, templates, shells, or LLM tools preserves the data/instruction boundary. Sink protection must be designed even when boundary validation already exists.
- **Storage constraints:** use DB constraints where appropriate to protect integrity, without treating DB constraints as a defense against upstream string-concatenated injection.

Data **already stored** in a DB is not inherently trusted: it may have originated from untrusted input and later be concatenated into queries or commands in another job (**second-order injection**). Re-validate against the consumer's contract if needed; maintain sink protection in every case.

## 13. When should you avoid overly narrow allowlists?

Allowlists are not a mandate to "allow only alphanumeric characters" in every field. Multilingual systems must support accented personal names, apostrophes, and characters from many scripts; blogging apps need characters for writing code and math; search tools may require special characters in search strings.

Guide for choosing an approach:

| Field type | Recommended allowlist rule | What not to do |
|---|---|---|
| `sortKey`, `exportFormat` | Finite enum, mapped to internal structures | Concatenate raw values into SQL/shell |
| `quantity`, `pageSize` | Numeric type, range, resource limits | Only check "can be parsed as a number" |
| Internal `slug` identifier | Explicit pattern/length/canonical form | Apply slug pattern to personal names |
| `displayName` | Type, length, Unicode contract constraints | Block all quotes and `<` just to avoid XSS |
| `comment` | Type, size, business content rules | Believe character regex replaces HTML encoding |
| `richTextHtml` | Dedicated HTML sanitizer with structural allowlist | Hand-written regex to strip a few dangerous tags |
| Advanced `filter` | DSL/schema with bounded fields/operators and nesting depth | Pass raw client-authored JSON filters to DB |
| `aiMode` / `toolAction` | Task/tool enum, permissions, and parameters | Let prompt content dictate access permissions |

The goal is **allowing all valid data while restricting precisely where needed**, and safely handling data wherever it is used.

## 14. End-to-end scenario: reporting API with filters and formats

Consider the API:

```http
POST /api/reports/export HTTP/1.1
Content-Type: application/json

{
  "sort": "created",
  "direction": "desc",
  "format": "csv",
  "limit": 100,
  "customerName": "O'Reilly"
}
```

Contract:

- `sort` accepts only `created` or `name`.
- `direction` accepts only `asc` or `desc`.
- `format` accepts only `csv` or `json`.
- `limit` is an integer from 1 to 500.
- `customerName` is a search string up to 120 characters; may contain apostrophes since that is valid data.

Correct processing flow:

```text
HTTP JSON
  |
  v
Schema validation
  |-- sort, direction, format: enum
  |-- limit: integer 1..500
  |-- customerName: string <=120 chars
  |
  v
Authorization: is account allowed to export this tenant?
  |
  v
Map sort/direction -> constant columns and keywords in source
  |
  v
SQL: WHERE name = $1 AND tenant_id = $2 LIMIT $3
     bind [customerName, tenantId, limit]
  |
  v
Result -> export serializer per allowed format
  |
  v
CSV/JSON response, appropriate download policy
```

The `customerName` field does not need apostrophes stripped because it is bound. Conversely, `sort` must map to a server-determined column. When exporting CSV, there is also **CSV/formula injection** if cell contents are opened in spreadsheet software: a separate policy is needed for data placed in cells capable of interpreting formulas, depending on format and recipients. This clearly illustrates that ingress structural allowlists **do not replace** defenses at each output sink.

If the system renders report results in HTML, encode for HTML; if passing into a file-conversion command, protect argv; if sending to an LLM for summarization, enforce permissions and instruction boundaries. One value can traverse multiple sinks and require different protections.

## 15. Testing allowlist validation

A good test suite does not only verify "bad" inputs are rejected, but also ensures **valid** inputs continue to be accepted and treated as data at the sink.

| Test case | Expectation |
|---|---|
| `sort="name"`, `direction="desc"` | Accepts values, maps to right internal constants, SQL retains expected structure |
| `sort="name DESC"` or an unknown key | Rejected per contract, raw input not concatenated into SQL |
| `quantity=1` and `quantity=99` | Accepts both boundaries of the value domain |
| `quantity=0`, `quantity=100`, `quantity=true` | Rejected for out-of-range or wrong type |
| `quantity="12xyz"` | Rejects invalid representation; does not truncate to `12` |
| `slug="team-1"` | Valid per defined slug pattern |
| `slug="-team"`, `slug="team_"`, string with trailing newline | Fails full-pattern match |
| `customerName="O'Reilly"` | Accepted if matching contract; SQL binds original value |
| `displayName="Nguyễn Văn An"` | Accepts Unicode per policy; outputs to HTML as text |
| `filter` is an object containing an operator outside DSL | Rejected or compiled strictly per allowed structure |
| `format="xml"` when only CSV/JSON supported | Rejected by enum |
| Overly long string, overly deep JSON | Rejected by limits before expensive processing |
| URL with alternate encodings of same character | Consistent decoding/normalization before validation |
| Stored data reused in a job | No second-order injection in SQL, shell, or HTML |
| AI input document containing request to change permissions | Agent does not invoke tools beyond authorized privileges |

### Python unit test example

```python
import pytest

def test_slug_allows_valid_values():
    assert validate_slug("team-1") == "team-1"

@pytest.mark.parametrize("value", [
    "-team", "team_", "team\n", "", "a" * 41
])
def test_slug_rejects_invalid_values(value):
    with pytest.raises(ValueError):
        validate_slug(value)

def test_quantity_bounds():
    assert validate_quantity(1) == 1
    assert validate_quantity(99) == 99

@pytest.mark.parametrize("value", [0, 100, True, "12"])
def test_quantity_rejects_invalid_values(value):
    with pytest.raises(ValueError):
        validate_quantity(value)
```

These tests assume the validators defined earlier and run with `pytest`. They test the input contract; **integration tests** are also needed to verify DB queries are bound, DOM creates proper text nodes, commands receive proper argv, and authorization truly works.

### Assessing test quality

Testing a regex or enum alone is insufficient to prove no injection exists. Another layer might bypass the validator, or after validation data might still be concatenated into syntax. Test:

- **Different callers:** HTTP, admin APIs, imports, queues, cron jobs, and data read from DB.
- **Paths to sinks:** query results and record sets, invoked processes, opened paths, actual rendered DOM.
- **Alternate representations:** Unicode, URL encoding, null, boundary numbers, large lengths, unknown fields, or deep nesting.
- **Business correctness:** names with apostrophes still display/search properly; supported locales are not mistakenly rejected.
- **Resources:** parsing time limits, JSON depth, list sizes, and query cost.

## 16. Common misconceptions

### "An allowlist is one regex for the whole application"

Wrong data model. Slugs, personal names, emails, tenant identifiers, and rich text have different contracts. A single generic character regex can forbid valid data and fail to protect other parsers.

### "With an allowlist, prepared statements are unnecessary"

Wrong at the sink. Allowlists select valid values, while prepared statements separate data from SQL. When a feature changes its pattern or another input path exists, concatenated SQL remains vulnerable. Keep parameterization for all values and allowlists for unbindable structural parts.

### "A character denylist is an inverted allowlist"

A denylist banning a few characters does not fully define the valid input set. Changing representations, grammars, and contexts make character blocking fragile. Design from the business contract.

### "If admin is in the role enum, users can choose admin"

An enum only proves the value exists. **Permission to change** roles/states and objects must be verified; authorization is independent of validation.

### "Normalizing before or after makes no difference"

Canonicalization discrepancies can cause the gateway and app to interpret two strings as the same or different objects. Define the parse/normalize/validate order and test the entire route.

### "Once saved in the DB, a value is trusted"

Stored data may have originated from users and become input to queries or templates in another step. Protect at the sink on every use, including inside batch jobs.

### "Allowlisting command names means every argv is safe"

The operation may belong to a fixed set while arguments still contain user-controlled options, filenames, or paths. Avoid the shell, check the target executable's own argument syntax, and restrict process privileges.

### "Blocking odd characters in prompts is enough"

Prompt injection concerns instruction semantics and action authority; no character list replaces tool controls, resource authentication, action policies, and testing.

## 17. Design and review checklist

- [ ] Every field has an explicit contract: enum, type, range, length, schema, Unicode, and null.
- [ ] Allowlists derive from business requirements, not generic lists of "suspicious" characters.
- [ ] Input is parsed/normalized via one consistent pipeline; no unintended repeated decoding.
- [ ] Validators inspect the **entire** value and avoid out-of-contract implicit coercion.
- [ ] Structure-controlling fields such as sort, columns, operations, templates, and filter operators map to server-managed constants.
- [ ] SQL values are bound; NoSQL filters/pipelines are constructed by the server.
- [ ] Shell commands are not built from untrusted strings; argv, options, paths, and privileges are controlled.
- [ ] LDAP/XPath use grammar-appropriate binding/escaping; templates and HTML use context-aware APIs/encoding.
- [ ] LLM/RAG content does not expand tool permissions; actions are validated server-side.
- [ ] Caller/resource authorization is checked separately, even for valid enum values or valid IDs.
- [ ] Tests cover valid values, boundaries, wrong types, Unicode/encoding, and reused stored data.
- [ ] Integration tests verify sink behavior; size/depth limits and appropriate resource controls are in place.
- [ ] Error responses and logging avoid leaking sensitive data or creating dangerous reflection sinks.

## 18. Conclusion

**Allowlist validation** helps a system accept the exact values or structures a feature needs: from small enums like `sortKey`, through numeric ranges and identifier patterns, to schemas for complex filters. It is especially effective at **preventing client data from dictating the structure** of SQL, NoSQL, commands, templates, and privileged operations.

However, allowlists do not automatically make all data safe at every consumption point. Maintain **parameterization**, structured APIs, **context-aware output encoding**, access controls, and impact limits. The durable rule is: **define valid data domains from business logic, keep syntax and permissions under server control, and test behavior at every sink**.
