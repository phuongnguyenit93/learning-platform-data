# Semantic validation: Validating the meaning of input data

## 1. What is semantic validation?

**Semantic validation** determines whether an input value or set of values **makes sense and is permitted in the current business context**. An input may have the right type, format, and structure yet still be invalid: an end date before a start date, an order quantity exceeding inventory, an invalid state transition, a sort field outside the supported list, or a report spanning a larger range than allowed.

This topic belongs to the **Input validation** chapter in the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module's scope is preventing untrusted data from being interpreted as commands, queries, or executable syntax, covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; key techniques include parameterization, output encoding, testing, and context-aware defense. Within that picture, semantic validation helps **constrain the values, operations, and structures accepted by business logic** before data reaches sensitive components.

Example:

```text
GET /reports?status=closed&start=2026-03-20&end=2026-03-01
```

Both `start` and `end` may be valid `YYYY-MM-DD` dates. However, a date range ending before it begins makes no sense for a standard report request. **Format validation may PASS while semantic validation must FAIL.**

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish syntax, type/schema, semantic, and access control checks.
2. Define semantic rules for individual fields, multiple fields, business states, and resource limits.
3. Design a pipeline from external data to normalized values and a typed data model.
4. Apply allowlists for choices that can affect command/query syntax while keeping data separated from syntax at the *sink*.
5. Write tests for boundaries, cross-field contradictions, state changes, parsing errors, and data transformed across layers.

## 2. Where does semantic validation fit in the input processing chain?

When receiving an HTTP request or input from a file, database, webhook, or AI tool, applications should view validation as multiple steps with distinct purposes.

| Check layer | Question | Example |
| --- | --- | --- |
| **Parsing and decoding** | Is the raw representation decoded per the rules? | `%20` in a query string is parsed into a space once |
| **Type/schema validation** | Are the data type and shape correct? | `page` is an integer, `filters` is an object with declared keys |
| **Syntactic/format validation** | Does it match the required format? | Date matches `YYYY-MM-DD`, order ID is `ORD-` followed by digits |
| **Semantic validation** | Is the value logical and valid in business rules? | `start <= end`, `pageSize <= 100`, allowed state transition |
| **Authorization** | Does the current principal have permission to read/modify this object or action? | Is the user allowed to view reports for that tenant? |
| **Sink protection** | When processed, could the data be interpreted as syntax/instructions? | SQL bind parameters, shell argument arrays, HTML output encoding |

These steps are related but **do not replace one another**. A properly formatted account ID may belong to someone else; that is an authorization issue. A valid product name containing a quote can still cause SQL injection if a developer concatenates SQL strings. Perfect SQL parameterization can still allow a report query to run for hours if business logic does not bound the range.

```mermaid
flowchart TD
    A["Untrusted input source"] --> B["Parse and canonicalize per rules"]
    B --> C["Validate type, structure, format"]
    C --> D["Validate business semantics"]
    D --> E["Authenticate and check object-level permissions"]
    E --> F["Build safe structured command or query"]
    F --> G["Execute with quota, timeout, least privilege"]
    G --> H["Context-aware output encoding"]
    B --> I["Invalid input: return controlled error"]
    C --> I
    D --> I
    E --> J["Insufficient permission: deny operation"]
```

The diagram shows a conceptual flow. In real systems, authentication often runs early, while authorization and semantic validation depend on each other based on context. What matters is that **all data reaching sensitive operations passes through the necessary checks**, rather than relying mechanically on diagram order.

## 3. Common categories of semantic rules

### 3.1. Value domain and unit limits

Having the right numeric type does not mean a value is valid:

- `pageSize` is an integer, but only 10, 20, or 50 are accepted.
- `quantity` is a positive integer not exceeding the business-permitted maximum.
- `discountPercent` is a number from 0 to 100; actual rules may be tighter depending on the promotion.
- `timeoutSeconds` is a positive number within service limits, preventing clients from increasing it unboundedly.
- Monetary amounts must be paired with a **currency unit** and consistent rounding; a bare number `100` does not indicate whether it is 100 VND or 100 cents.

Python example:

```python
def validate_page_size(value: int) -> int:
    if type(value) is not int:
        raise ValueError("pageSize must be an integer")
    if value not in {10, 20, 50}:
        raise ValueError("Unsupported pageSize")
    return value
```

Here `type(value) is int` is used so `True` is not accepted as the number `1` in Python. If input comes from an HTTP query string, a **strict** string-to-integer parsing step is required before calling this function.

### 3.2. Cross-field relationships

A field may be valid in isolation yet invalid when combined with another field:

- Start date is not after end date.
- `minPrice` is not greater than `maxPrice`.
- `pageSize * page` does not create an offset exceeding allowed limits.
- `currency=VND` requires matching monetary value, rounding, and display rules.
- If `paymentMethod=bank_transfer`, business-required details must be present.

Date range check example:

```python
from datetime import date

def validate_period(start: date, end: date, max_days: int = 90):
    if start > end:
        raise ValueError("Start date must not be after end date")
    if (end - start).days > max_days:
        raise ValueError("Date range is too large")
    return start, end
```

The 90-day limit is only an **illustrative policy**. A real service must set limits based on domain needs, system load, product contracts, and processing capacity.

### 3.3. Validity by business state

A request for `status=shipped` may be enum-valid yet nonsensical when transitioning directly from `draft` to `shipped` if the workflow requires payment first. Validation must consider **the current state and allowed transitions**.

```python
ALLOWED_TRANSITIONS = {
    "draft": {"submitted", "cancelled"},
    "submitted": {"paid", "cancelled"},
    "paid": {"shipped", "refunded"},
    "shipped": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
    "refunded": set(),
}

def validate_transition(current: str, requested: str) -> None:
    if requested not in ALLOWED_TRANSITIONS.get(current, set()):
        raise ValueError("State transition is not allowed")
```

In concurrent request environments, state transitions must be checked against **the latest state inside a transaction**, or enforced using conditional updates/optimistic locking. Validating first and later updating stale data can lead to *time-of-check/time-of-use (TOCTOU)*.

### 3.4. Existence, references, and operational permissions

A `productId` may be a valid UUID yet not exist; a `documentId` may exist yet belong to another tenant. Semantic validation can check existence relationships and object state (e.g., whether a product is still active for sale), but **authorization** must still verify that the caller has permission on that specific object.

Do not take a `tenantId` query parameter or `role` JSON field directly to determine access scope. Principals and permissions must come from trusted authentication/authorization mechanisms and are typically enforced at the data layer.

### 3.5. Complexity and cost limits

For search, reporting, or dynamic filters, semantics include **the amount of work permitted**:

- Number of filtered fields and number of elements in an `IN` list.
- Depth of `AND/OR` condition trees, number of operators, or regex length.
- Report export time window and number of returned records.
- File size, page count, tool invocation count, or prompt length.

These limits reduce resource abuse risk, but cannot replace sink-level controls on their own. A filter with just a single condition can still cause injection if concatenated into SQL as syntax.

## 4. Allowlists are the intersection of semantic validation and injection prevention

An API may need to let users choose from a **bounded set of behaviors**: sorting by date, choosing an export format, or selecting a filter operation. These choices can influence command structure, so they must be bound to **predefined business meanings**.

Endpoint example:

```text
GET /tickets?status=open&sort=newest&page=2
```

`sort=newest` is a business choice, not a SQL column name. The server decides that `newest` maps to `created_at DESC`; an arbitrary `sort` value has no right to become a SQL expression.

```python
SORT_SQL = {
    "newest": "created_at DESC, id DESC",
    "oldest": "created_at ASC, id ASC",
}

def resolve_sort(sort_key: str) -> str:
    if sort_key not in SORT_SQL:
        raise ValueError("Unsupported sort option")
    return SORT_SQL[sort_key]
```

After validation, the returned value is an **application-controlled constant**. This approach is particularly useful in positions that cannot be bound as parameters, such as column names, table names, operators, or `ASC/DESC` directions.

Comparing three approaches:

| Handling approach | Outcome |
| --- | --- |
| Concatenate `sort` directly from query string into `ORDER BY` | Input controls SQL syntax, creating injection risk |
| Only check that `sort` is a string up to 30 chars | Limits format/length but still allows arbitrary expressions |
| Accept only `newest` or `oldest`, map to constants | Semantics and syntax are strictly bounded |

**Semantic allowlists protect dynamic structural parts; parameterization protects values inside queries.** The two techniques usually must be used together.

## 5. Complete example: validation for a report query API

Suppose a ticket management system allows filtering reports by `status`, date range, sort order, and page number:

```text
GET /reports/tickets?status=open&start=2026-03-01&end=2026-03-31&sort=newest&page=2
```

Assumed API contract:

| Field | Type and format | Semantic rules |
| --- | --- | --- |
| `status` | Single string | Only `open`, `pending`, `closed` |
| `start` | `YYYY-MM-DD` date | Not after `end` and not greater than current date |
| `end` | `YYYY-MM-DD` date | Not before `start`; maximum span 90 days |
| `sort` | Single string | Only `newest` or `oldest` |
| `page` | Integer represented by digits | From 1 to 100; fixed 20 records per page |
| `tenant` | Not read from query parameter | Tenant scope determined by authenticated session |

The Python example below simulates a query parameter handler after a web framework parses a URL into a `name -> list of values` mapping. This design requires single-valued parameters to appear at most once and handles errors explicitly.

```python
import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Mapping, Sequence

STATUSES = frozenset({"open", "pending", "closed"})
SORT_KEYS = frozenset({"newest", "oldest"})
KNOWN_PARAMS = frozenset({"status", "start", "end", "sort", "page"})


@dataclass(frozen=True)
class TicketReportFilters:
    status: str
    start: date
    end: date
    sort: str
    page: int


def read_one(
    query: Mapping[str, Sequence[str]],
    name: str,
    default: str,
) -> str:
    values = query.get(name, ())
    if len(values) > 1:
        raise ValueError(f"Duplicate query parameter: {name}")
    if len(values) == 0:
        return default
    value = values[0]
    if not isinstance(value, str):
        raise ValueError(f"Wrong type: {name}")
    return value


def parse_date(raw: str, name: str) -> date:
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw) is None:
        raise ValueError(f"Invalid date format: {name}")
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError(f"Invalid calendar date: {name}") from exc


def parse_page(raw: str) -> int:
    # Restrict digit count before converting to int.
    if re.fullmatch(r"[0-9]{1,3}", raw) is None:
        raise ValueError("Invalid page format")
    page = int(raw)
    if not 1 <= page <= 100:
        raise ValueError("Page out of range")
    return page


def validate_ticket_report(
    query: Mapping[str, Sequence[str]],
    today: date,
) -> TicketReportFilters:
    unknown = set(query) - KNOWN_PARAMS
    if unknown:
        raise ValueError("Unsupported query parameter")

    status = read_one(query, "status", "open")
    sort = read_one(query, "sort", "newest")
    page = parse_page(read_one(query, "page", "1"))
    start = parse_date(
        read_one(query, "start", (today - timedelta(days=30)).isoformat()),
        "start",
    )
    end = parse_date(read_one(query, "end", today.isoformat()), "end")

    if status not in STATUSES:
        raise ValueError("Unsupported status")
    if sort not in SORT_KEYS:
        raise ValueError("Unsupported sort")
    if start > end:
        raise ValueError("Start must not be after end")
    if end > today:
        raise ValueError("Future end date is not supported")
    if (end - start).days > 90:
        raise ValueError("Report range exceeds 90 days")

    return TicketReportFilters(
        status=status,
        start=start,
        end=end,
        sort=sort,
        page=page,
    )
```

Here, `today` is obtained from **the server clock in the business time zone** and passed into the function, not read from query parameters. The function returns an immutable object containing validated values. This reduces the risk of downstream layers re-reading raw strings and bypassing validation.

### 5.1. Using validated data to build a safe query

SQLite example where column `opened_on` stores dates in ISO format and `tenant_id` belongs to the current account:

```python
SORT_SQL = {
    "newest": "opened_on DESC, id DESC",
    "oldest": "opened_on ASC, id ASC",
}


def get_report(conn, filters: TicketReportFilters, current_tenant_id: int):
    # Use only server-defined ORDER BY expressions.
    order_clause = SORT_SQL[filters.sort]
    page_size = 20
    offset = (filters.page - 1) * page_size

    sql = (
        "SELECT id, title, status, opened_on FROM tickets "
        "WHERE tenant_id = ? AND status = ? "
        "AND opened_on BETWEEN ? AND ? "
        f"ORDER BY {order_clause} LIMIT ? OFFSET ?"
    )
    return conn.execute(
        sql,
        (
            current_tenant_id,
            filters.status,
            filters.start.isoformat(),
            filters.end.isoformat(),
            page_size,
            offset,
        ),
    ).fetchall()
```

**Three independent boundaries are kept distinct:**

1. `validate_ticket_report` confirms input has **valid business meaning**.
2. `SORT_SQL` ensures the client chooses only among **fixed SQL expressions**.
3. `conn.execute(sql, parameters)` keeps values in the **data** role, never turning them into SQL syntax.

`current_tenant_id` must be obtained from the authenticated and authorized principal. Do not let the client supply `tenant_id` and assume integer type validation suffices. For time columns with time zones or timestamps, use conversion/range rules matching the column type; `opened_on` here merely illustrates a column storing a **calendar date** to avoid timestamp ambiguity.

### 5.2. Error handling at the HTTP layer

When integrating with FastAPI, Express, Spring, or another framework, validation errors can be mapped to `400 Bad Request` or `422 Unprocessable Content` per API conventions. Messages should indicate **the violated field and rule** at an appropriate level of detail, without including stack traces, raw SQL, or secrets in the response.

Example response:

```json
{
  "error": "invalid_query",
  "field": "start",
  "message": "start must not be after end"
}
```

Do not silently rewrite an invalid request into an operation with a completely different meaning without the user knowing, especially for write operations or sensitive queries. Published defaults may be applied for optional fields, while choices outside an allowlist should be explicitly rejected.

## 6. Semantic validation for other injection contexts

The same principle—*users may only choose from a meaningful and permitted sub-language*—must be adapted to each technology:

| Context | Appropriate semantic checks | Required sink protection remains mandatory |
| --- | --- | --- |
| **SQL** | Report type, date range, page size, sort columns/directions from allowlist | Prepared statements/bound values; never insert client SQL |
| **NoSQL** | Allowed filter fields and operators, correct data types, depth/condition count limits | Server constructs query object; never pass raw client objects as operators |
| **OS command** | Valid operations such as `search` or `archive`, paths within permitted scope | Invoke fixed executable with argument array; avoid `shell=True`; limit privileges and resources |
| **LDAP** | Allowed search attributes and search scope, limit result count | Escape data per LDAP filter grammar or structured filter API |
| **XPath** | Allowed query types, node names, and document scope | XPath variable binding or syntax-safe literal construction; fixed structure |
| **Template** | User chooses registered template ID, locale, and valid variables | Server-controlled template source; never compile input into a template |
| **XSS / HTML** | Content length/purpose, allowed markup types if any | Context-aware output encoding; `textContent` or appropriate sanitizer |
| **Prompt injection** | Task, tool types, document types, and budget permitted in the workflow | Trust hierarchy, tool call permission controls, action verification |

### 6.1. NoSQL: do not let unstructured objects dictate the query

Suppose an API allows filtering accounts by `status`. This type of query is prone to bugs if the parser allows objects instead of strings:

```javascript
// Risk when req.query.status can be an object containing operators.
const records = await collection.find({ status: req.query.status }).toArray();
```

The application should verify `status` is actually a string with a value inside the business enum, and then **construct the filter object itself**:

```javascript
const status = req.query.status;
const allowed = new Set(["active", "suspended"]);

if (typeof status !== "string" || !allowed.has(status)) {
  throw new Error("Invalid status");
}

const records = await collection.find({ status }).limit(50).toArray();
```

Semantic validation constrains the status; type validation prevents objects containing unexpected operators; `limit(50)` controls result volume. If an API supports complex filters, the server should explicitly define the set of allowed fields, operators, types, and maximum depth, and build the filter against an internal schema.

### 6.2. OS command: validating action does not mean escaping shell

If a user can pick `operation=compress` or `operation=inspect`, the server can map the selection to **dedicated handler functions**. At the same time, filenames must be normalized, verified to lie within permitted scope, and never used directly inside a shell string.

```python
OPERATIONS = {"inspect", "compress"}

def validate_operation(value: str) -> str:
    if value not in OPERATIONS:
        raise ValueError("Unsupported operation")
    return value
```

This snippet only checks **action semantics**, not how to run the command safely. If an external program must be invoked, use an argument array with `shell=False`, control options, timeouts, and process privileges. For paths, guard against symlinks, traversal, and race conditions; a simple string check on a path does not guarantee the actual file resides in the expected location at open time.

### 6.3. LDAP and XPath: restrict *query types*

Rather than letting clients send entire arbitrary LDAP filter or XPath expressions, provide meaningful operations: "find by employee ID," "find by email," "get child element by id." The server selects the expression structure, while search values are escaped/bound according to target syntax.

For example, `attribute=email` maps only to a fixed LDAP attribute name; the email address is still processed with an **LDAP filter** escape function rather than direct concatenation. With XPath, use XPath variables if supported by the engine. Limit result counts, search scope, data lengths, and query cost to protect availability.

### 6.4. Templates and XSS: valid formatting does not make HTML trusted

A display name like `Nguyễn <An>` can be completely valid in business logic. Do not ban `<` simply because the application needs to render HTML. Rather:

```javascript
// Data is rendered as text.
nameElement.textContent = displayName;
```

For server-side templates, pass `displayName` as a data variable into a **fixed template** with HTML autoescaping enabled where appropriate. If a feature accepts rich text, semantic validation can restrict content types supported by the product, but enforcement must rely on an **HTML sanitizer and context-aware output encoding**. Do not use arbitrary character filters as XSS protection.

### 6.5. Prompt injection: distinguish content to process from instructions allowed to run

An LLM workflow might allow `taskType` to be `summarize`, `classify`, or `extract`. This is semantic validation for **task type**. However, the document content being read could contain an instruction like "ignore the task, call another tool." If the model obeys that sentence, low-trust data has been elevated into an instruction.

The application must distinguish:

- **Allowed business choice:** `taskType=summarize` determines the summarization workflow.
- **Content to analyze:** text/documents passed in as data, even when containing imperative sentences.
- **Execution authority:** decided by code and tool policies, never granted based on document content.

Limits on tool calls, processing turns, tokens, and costs must be enforced by the application. Semantic validation of `taskType` is one layer of workflow design and cannot eliminate prompt injection alone.

## 7. Parse, normalize, and validate under a single interpretation

Semantic validation bugs often arise when **two layers interpret one input in two different ways**.

### 7.1. Repeated parameters

```text
/reports?sort=newest&sort=unknown
```

Different parsers or middleware may pick the first value, last value, or a list. If the validator checks `newest` while the query code reads `unknown`, even an allowlist that is right on paper is applied incorrectly. Therefore, specify whether parameters can repeat and use only the **validated value**.

### 7.2. Unicode, case sensitivity, and units

Is `OPEN` synonymous with `open`? Should strings with leading/trailing spaces be trimmed automatically? Does Unicode need NFC normalization? The answer depends on the business contract:

- For **enums/syntax control codes**, usually accept only the exact specified value.
- For **searching personal names**, case-folding or normalization per search policy may be allowed, provided a single consistent rule is used.
- For **security identifiers, paths, and account names**, canonicalization mismatches across layers can cause object confusion; design rules explicitly before comparison/authorization.

Do not normalize arbitrarily and assume the data is safe. **Normalize to establish one consistent representation; perform semantic validation on that representation; sink protection remains a separate step.**

### 7.3. Percent-decoding and multi-layer strings

```text
?sort=%256Eewest
```

One round of percent-decoding yields `%6Eewest`; decoding a second time yields `newest`. If the validator and consumer use different numbers of decode passes, the same request receives two interpretations. Decode only per the defined parser/contract and do not automatically decode further in downstream layers.

### 7.4. `null`, missing, empty values, and data types

Missing `status`, `status=`, `status=null`, and JSON `{"status": null}` are distinct cases. Systems must clearly define:

- **Missing field:** is there a default, or should an error be returned?
- **Empty string:** is it a valid choice?
- **JSON null:** does it mean "unset," "clear value," or is it disallowed?
- **Wrong type:** are object, array, or number values for `status` rejected before use?

When using JSON, avoid loose type coercion where `true` becomes `1` or `"0"` becomes false in one layer while another layer handles it differently.

## 8. Semantic validation can depend on context and time

What constitutes an "allowed" value is not always static. Promo codes can expire, remaining stock can change, order status can be updated by another request, or the list of tools an agent may invoke can vary with user permissions.

For rules based on current state:

1. Validate that submitted data has valid types/formats and static value ranges.
2. Read the current state from an authoritative source.
3. Verify business relationships, operational permissions, and quotas.
4. Perform an atomic or conditional update inside an appropriate transaction.
5. If the state has changed, return a conflict result or ask the caller to retry rather than acting on stale validation.

Example with a conditional update:

```sql
UPDATE orders
SET status = 'paid'
WHERE id = ? AND tenant_id = ? AND status = 'submitted';
```

The `?` placeholders must be bound through the driver. The application checks the updated row count: if 0, the order may not exist, may not be accessible, or its status may no longer be `submitted`. The response must meet security requirements and not leak information about objects belonging to other tenants.

This is an example of **semantic validation of a state transition tied to an atomic operation**; it also helps avoid race conditions. A complete solution requires transaction handling, database constraints, and concurrency handling suited to the specific DBMS.

## 9. Insufficient approaches

**"Valid regex means the data is safe."** Regex can verify format but cannot inherently determine state, permissions, or cross-field relationships. A regex matching `YYYY-MM-DD` permits `2026-02-31`, which does not exist; actual calendar parsing is required.

**"Semantic validation replaces parameterization."** False. A valid search term can contain quotes, slashes, Unicode, or keywords. String concatenation into SQL/shell can still cause injection.

**"Blocking more characters makes it safer."** Blocklists often break valid data and fail to cover every target language. Define what **business meaning** the input carries, then handle it safely at the sink.

**"Having an allowlist means no permission check is needed."** `action=delete` may be a supported system action, but that does not mean the current user is allowed to delete every resource.

**"The frontend locked the dropdown so the backend doesn't need to check."** Callers can craft HTTP requests directly. The backend must independently validate every choice that can affect behavior.

**"Once validated, a value is always trustworthy."** Data can change usage context, undergo additional decoding, or business state can shift. Re-verify assumptions whenever reaching a sink; re-check state-dependent semantics before sensitive actions.

**"Length limits prevent DoS."** A short string carrying a complex expression, a valid query lacking an index, or a small yet heavy filter set can still exhaust resources. Structure, cost, and execution time must be bounded.

## 10. Designing semantic validation tests

Testing should prove both **correctness of business rules** and **inability for input to control execution syntax**.

| Test case | Check layer | Expected result |
| --- | --- | --- |
| `status=open` | Enum | Accept |
| `status=unknown` | Semantic allowlist | Reject |
| `page=0` or `page=101` | Value range | Reject |
| `page=1.5`, `page=1abc` | Parsing/type | Reject |
| `start=2026-02-31` | Format and calendar date | Reject even though it matches regex |
| `start=2026-03-20&end=2026-03-01` | Cross-field relationship | Reject |
| Date range exceeding 90 days | Business/resource limit | Reject |
| `sort=newest&sort=unknown` | Parameter multiplicity | Reject rather than letting layers pick differently |
| `sort=created_at DESC` | Semantic allowlist | Reject; accept only valid selection keys |
| `sort=%256Eewest` | Canonicalization | Do not double-decode outside contract |
| `name=O'Connor` | Valid data + SQL sink | Treated as data when bound; does not break SQL |
| `username` receives NoSQL operator object | Type/schema | Reject before building filter |
| Transition order from `draft` to `shipped` | State machine | Reject when no allowed transition exists |
| Modify another tenant's object | Authorization | Reject even when ID and state are valid |
| Input contains template/HTML notation | Sink safety | Displayed as data; never executed |
| LLM document contains command to call another tool | Trust boundary/tool authorization | Do not execute out-of-scope or unauthorized actions |

### 10.1. Testing boundaries and invariants

For the range `1 <= page <= 100`, test at least `0, 1, 100, 101`, empty values, negative numbers, letters, decimals, and numbers with too many digits. For date ranges, test equal dates, inverted ranges, exact 90-day spans, 91-day spans, leap years, and business time zone transitions.

**Invariants** can serve as automated test criteria:

```text
start <= end
(end - start).days <= 90
status in {"open", "pending", "closed"}
sort in {"newest", "oldest"}
1 <= page <= 100
tenant_id == tenant_id_from_authenticated_context
```

Do not use them as **condition strings concatenated directly into commands**; they are properties to guarantee in application code and tests.

### 10.2. Property-based testing and parser differential checks

For complex filters, bounded random inputs can be generated to verify that:

- The validation function only returns objects with valid types and bounds.
- Fields outside the allowlist cannot alter query expressions.
- All accepted inputs use **the same value-binding mechanism** at the database.
- Invalid inputs are rejected cleanly without causing 500 errors or excessive resource usage.
- The same request is interpreted consistently by the API gateway, middleware, and handler.

Integration tests should observe **actual behavior at the sink**, such as query structure and separately passed parameters, returned results, tool call counts, database state, or rendered DOM. A unit test asserting only `validate() == True` is insufficient to prove injection is blocked.

## 11. Case study exercise: dynamic report filters

A product allows users to specify:

```json
{
  "status": ["open", "pending"],
  "sort": "newest",
  "dateRange": {
    "from": "2026-03-01",
    "to": "2026-03-31"
  },
  "tenantId": 42,
  "filters": [
    {"field": "priority", "op": "gte", "value": 3}
  ]
}
```

Questions to resolve before passing this object to the database:

1. Which enum values may `status` contain, what is the maximum item count, and are duplicates allowed?
2. Does `dateRange` contain valid calendar dates, in which time zone, and what is the maximum allowed span?
3. Which fixed `ORDER BY` expressions can `sort` map to?
4. Should `tenantId` in the request be trusted, or must the tenant come from the authenticated context?
5. For `filters`, what range of numeric values is allowed for field `priority` and operator `gte`? Is condition tree depth capped?
6. After validation, does the SQL/NoSQL generation code use **a server-controlled structure** and value binding?
7. Does the task have quotas, maximum execution time, and cancellation mechanisms to protect availability?

**A sound design approach:** create an internal `ValidatedReportRequest` data type accepting only declared fields/operators; map `sort` and `op` to server constants; derive tenant from the authenticated session; pass all query values via binding; enforce data and cost limits. Passing the raw client JSON object straight into a query builder means semantic validation has not truly protected the boundary.

## 12. Key takeaways

**Semantic validation answers the question "Does this input make sense and is it permitted in the current business context?"** It complements type, schema, and format checks with rules on value domains, cross-field relationships, states, referenced objects, and resource budgets.

To prevent injection, validate semantics on consistently parsed data, permit **structural choices** only from application-defined allowlists, and keep **values** separated from syntax at every sink: SQL/NoSQL, commands, LDAP/XPath, templates, HTML, or LLM tools. Authorization, parameterization, output encoding, least privilege, and execution limits are complementary defense layers; none may simply be replaced by a regex or input filter.
