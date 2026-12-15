# Validate array size — validating input array sizes

> **Chapter:** Input validation  
> **Topic:** Validate array size  
> **Scope:** Application Security — Injection Prevention

## Learning Objectives

After this lesson, you will be able to:

1. Explain what **array size** is and why an array coming from a request, message, file, or external service must be bounded by element count.
2. Define **minimum/maximum limits**, nesting depth, total element counts, and byte payload sizes in each API contract.
3. Design array checks at the right data boundaries, handling empty arrays, oversized arrays, wrong types, duplicate elements, and nested arrays.
4. Distinguish **element count limits** from **injection prevention**: size checks do not replace parameterized queries, output encoding, or authorization.
5. Write examples and test cases ensuring over-budget inputs are rejected early without triggering bulk processing or interpreting elements as commands.

## 1. What is validate array size?

**Validate array size** is checking the number of elements in a list/array structure prior to use, according to constraints defined by the application or protocol.

For example, an API receives a list of profile IDs:

```json
{
  "customerIds": [101, 102, 103]
}
```

If business logic allows at most **100 IDs per request**, the application must verify:

```text
1 <= number_of_items(customerIds) <= 100
```

This limit defines part of the **data contract**. It helps the system avoid processing oversized datasets or states incompatible with business rules. A concrete value like 100 in the example is an **illustrative limit**; in practice, limits must be chosen based on load, performance, permissions, and user needs.

An array with the right number of elements **can still contain malicious or unauthorized data**. For instance, `["alice", "' OR '1'='1"]` has only two elements yet still requires the application to protect the SQL sink properly. Therefore, this is an **input validation** control combined with other application security controls.

### Distinguishing three quantities

| Quantity | Meaning | Example |
| --- | --- | --- |
| **Array length / cardinality** | Direct element count of an array | `[10, 20, 30]` has length = 3 |
| **Payload size** | Total data transmitted or received, usually measured in bytes | An array with just 1 element holding a multi-MB string |
| **Nested complexity** | Number of nesting levels, total nodes/elements, or processing complexity | `[[1, 2], [3, 4]]` has 2 outer elements, 4 inner elements |

These three quantities need **separate budgets**. Checking only `len(items) <= 100` does not bound individual string lengths, total elements in sub-arrays, structural depth, or the cost caused by each element.

## 2. Why must array sizes be validated?

### 2.1. Avoiding resource exhaustion

A request containing tens of thousands of IDs can cause the backend to:

- Build queries with many parameters or large filter conditions.
- Call an external service once per ID.
- Spawn thousands of background jobs or audit records.
- Allocate substantial memory for parsing, validating, serializing, and storing results.
- Hold connections, locks, or transactions longer than expected.

An attacker can repeat such resource-intensive requests to cause **Denial of Service (DoS)**, even when every element is properly formatted.

### 2.2. Upholding business constraints

For example, a form allows selecting at most 10 recipients, an upload API accepts at most 20 files, or a batch may confirm at most 50 orders. If the server does not bound array size, callers can bypass UI limits using crafted requests.

### 2.3. Reducing injection surface and logic bugs

A long list increases the number of times untrusted data reaches sinks such as SQL, NoSQL, shell, HTML, or AI tools. Capping element count can **reduce cost and blast radius**, though it does not change the injection mechanism at each sink.

Common bugs arise when code assumes small arrays: concatenating many SQL conditions into strings, building shell commands from file lists, rendering large amounts of HTML content, or stuffing all documents into a prompt without token limits. Those spots must be examined individually.

### 2.4. Protecting system fairness

If one caller can send a 50,000-element batch, they can monopolize shared resources and increase latency for other users. Array size limits should coordinate with quotas, rate limits, concurrency limits, and resource-sharing policies.

## 3. Data boundaries and where to check

An array may originate from:

- JSON body: `{"ids": [1, 2, 3]}`.
- Query string: `?id=1&id=2&id=3`.
- Multipart form: multiple files or multiple fields with the same name.
- GraphQL argument: `ids: [ID!]!`.
- Message queues or third-party events.
- Uploaded CSV/JSON, synced data, or config files containing lists.
- Results from databases, external services, or document-retrieval tools.
- Lists of links/passages used by an AI system to generate batch actions.

Applications must consider **who controls the data**. An array already stored in a database is not inherently trusted if it originally came from an unvalidated request or was written by another integration.

```mermaid
flowchart TD
    A[Untrusted data source] --> B[Body / bytes / format limits]
    B --> C[Parser / deserializer]
    C --> D[Array validation: type, min/max, nesting, total element count]
    D --> E[Validate each element and access permissions]
    E --> F{Target sink}
    F --> G[Parameterized SQL / Typed NoSQL]
    F --> H[File handling API / safe subprocess]
    F --> I[Template / HTML encoding]
    F --> J[Budgeted AI tool / prompt]
```

This is **defense in depth**. Request body limits should be applied at the ingestion layer before or during parsing if possible; element-count checks typically occur once the structure is parsed. If the parser buffers the entire payload into memory before `length` validation runs, the system **can still consume excessive resources before rejecting**.

## 4. Defining min/max policies based on purpose

Before writing code, answer these questions:

1. Is this field **required to be an array**? Are `null`, objects, strings, or numbers accepted?
2. What is the business meaning of an empty array? Does it mean "no items selected," "no changes," or an invalid request?
3. What is the minimum number of elements? Is a single-item selection valid?
4. What is the maximum number of elements the backend can safely process in one batch?
5. What **type, length, structure, and access permissions** are allowed for each element?
6. Should **duplicate** elements be deduplicated or rejected?
7. Are there nested sub-arrays? If so, must counts per level, **total** nodes/elements, and depth be bounded?
8. Can one request contain **multiple arrays**? How should the combined budget across fields be computed?

Policy examples:

| Feature | Illustrative rule | Rationale |
| --- | --- | --- |
| Delete selected IDs | 1–100 unique IDs, positive integers | Prevent empty operations or unbounded batches |
| Multi-status filter | 0–8 values from enum | Empty means unfiltered; accept only published statuses |
| Image upload | 1–10 files, max 5 MiB each | Must bound both **file count and file size** |
| Bulk notifications | 1–50 recipients, all authorized | Reduce spam risk and sending cost |
| AI model reference chunks | Max 20 chunks, each capped in characters/tokens | Avoid exceeding context and tool budgets |
| Allowed config list | 0–20 items, each matching standard pattern | Avoid oversized configs or semantic errors |

**Do not automatically set min = 1 for every API.** An empty array can be valid if "nothing selected" is a legitimate state. However, if a bulk data-mutating operation receives an empty list, handle it explicitly to avoid unsafe fallbacks.

## 5. Check type before checking length

In Python, JavaScript, and many other languages, non-array types also expose a length property. Checking `len(value) <= N` or `value.length <= N` alone can mistakenly accept **strings** or other structures.

### Python example

```python
MAX_IDS = 100

def validate_ids(raw: object) -> list[int]:
    if not isinstance(raw, list):
        raise ValueError("ids must be a JSON array")

    if not (1 <= len(raw) <= MAX_IDS):
        raise ValueError("ids must contain 1 to 100 elements")

    # type(x) is int rejects bool; bool is a subclass of int in Python.
    if any(type(item) is not int or item <= 0 for item in raw):
        raise ValueError("Each ID must be a positive integer")

    if len(set(raw)) != len(raw):
        raise ValueError("ids must not contain duplicate values")

    return raw
```

Examples:

```python
validate_ids([10, 20, 30])        # Valid.
validate_ids([])                  # Rejected: empty array.
validate_ids([10, 10])            # Rejected: duplicate ID.
validate_ids("10,20,30")          # Rejected: wrong type.
validate_ids([True, 10])          # Rejected: bool is not an ID.
validate_ids([1] * 101)           # Rejected: exceeds size.
```

Note: this function checks an **already parsed list**. Request body limits at the web server/framework layer are still needed; moreover, after checking IDs, **caller permissions for each object** must still be verified.

### JavaScript / Node.js example

```javascript
const MAX_IDS = 100;

function validateIds(value) {
  if (!Array.isArray(value)) {
    throw new Error("ids must be an array");
  }

  if (value.length < 1 || value.length > MAX_IDS) {
    throw new Error("ids must have 1 to 100 elements");
  }

  const seen = new Set();
  for (const id of value) {
    if (!Number.isSafeInteger(id) || id <= 0) {
      throw new Error("ID must be a safe positive integer");
    }
    if (seen.has(id)) {
      throw new Error("IDs must not contain duplicates");
    }
    seen.add(id);
  }

  return value;
}
```

`Number.isSafeInteger` prevents `number` values lacking exact integer representation in JavaScript. Systems using string/UUID IDs need schemas matching the actual ID type rather than forcing all IDs to numbers.

## 6. Using schema validation at API boundaries

Writing manual validation helps clarify principles; in large applications, a **schema validator** keeps rules consistent across endpoints.

### 6.1. Python: FastAPI + Pydantic v2

```python
from typing import Annotated

from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field, field_validator

app = FastAPI()

PositiveId = Annotated[int, Field(strict=True, ge=1)]

class BatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: Annotated[list[PositiveId], Field(min_length=1, max_length=100)]

    @field_validator("ids")
    @classmethod
    def require_unique_ids(cls, ids: list[int]) -> list[int]:
        if len(set(ids)) != len(ids):
            raise ValueError("ids must not contain duplicates")
        return ids

@app.post("/batches")
async def create_batch(payload: BatchRequest):
    # Permissions for each ID must be checked in the business layer.
    return {"accepted": len(payload.ids)}
```

In Pydantic v2, `Field(min_length, max_length)` enforces list element limits; `strict=True` on each element helps avoid accepting wrong types. The example uses an illustrative endpoint and does not represent full authorization or batch processing layers.

FastAPI/Pydantic will report validation errors before invoking the handler, yet **HTTP body parsing** may already have consumed resources. Configure appropriate body size limits at the reverse proxy, ASGI server, or tailored middleware.

### 6.2. JavaScript: schema validator

Example configuration with Zod (requires installing a compatible version):

```javascript
import { z } from "zod";

const BatchSchema = z.object({
  ids: z.array(z.number().int().safe().positive()).min(1).max(100)
}).strict();

const parsed = BatchSchema.parse(request.body);
```

If the application also requires **unique IDs**, use `superRefine` or a dedicated check. Schema validation must reside on the **server side**; UI constraints only improve UX, while API callers can still send requests directly.

### 6.3. OpenAPI / JSON Schema

For an `ids` field that is an array of integers:

```yaml
type: object
required:
  - ids
additionalProperties: false
properties:
  ids:
    type: array
    minItems: 1
    maxItems: 100
    uniqueItems: true
    items:
      type: integer
      minimum: 1
```

The keywords `minItems`, `maxItems`, and `uniqueItems` express the JSON Schema **contract**. Use a validator supporting the corresponding specification and ensure validation actually runs on the server. In polyglot systems, also unify how numeric types, large integers, and ID normalization rules are interpreted.

**Note on duplicate handling:** `uniqueItems` compares JSON values per schema semantics; string normalization (e.g., case-insensitive emails) or business ID rules still require dedicated checks.

## 7. Nested arrays: outer maxItems alone is insufficient

Consider the request:

```json
{
  "groups": [
    {"members": [1, 2, 3]},
    {"members": [4, 5]}
  ]
}
```

The length of `groups` is 2. However, if each `members` holds 100,000 elements, limiting `groups.length <= 10` still fails to protect the backend.

Consider three levels:

1. **Outer limit:** maximum number of groups.
2. **Per-sub-array limit:** maximum members in each group.
3. **Total limit:** total number of members the request can ask to process.

### Example validating total budget

```python
MAX_GROUPS = 10
MAX_MEMBERS_PER_GROUP = 50
MAX_TOTAL_MEMBERS = 200

def validate_groups(raw: object) -> list[dict]:
    if not isinstance(raw, list) or len(raw) > MAX_GROUPS:
        raise ValueError("groups must be an array of at most 10 groups")

    total = 0
    for group in raw:
        if not isinstance(group, dict):
            raise ValueError("Each group must be an object")

        members = group.get("members")
        if not isinstance(members, list):
            raise ValueError("members must be an array")

        if len(members) > MAX_MEMBERS_PER_GROUP:
            raise ValueError("A group has too many members")

        total += len(members)
        if total > MAX_TOTAL_MEMBERS:
            raise ValueError("Total members exceeds quota")

        if any(type(member) is not int or member <= 0 for member in members):
            raise ValueError("Invalid member ID")

    return raw
```

These values are examples. If business rules require at least one group/member, add corresponding minimum checks. In production, reject out-of-schema fields, verify permissions for each group/member, and define rules for duplicates across groups.

### Nesting depth and recursive expressions

Arrays can nest many levels deep like `[[[[...]]]]`. JSON parsers and recursive functions can exhaust stack/memory when receiving deep nesting. For data permitting nesting:

- Choose a **maximum depth** and maximum total node count.
- Use parsers supporting nesting limits or check before processing overly deep structures.
- Avoid unbounded recursive functions; consider iterative traversal if deep structures are legitimately required.
- Reject ambiguous or out-of-contract structures; do not flatten everything by default as doing so can alter data semantics.

## 8. Byte limits before parsing: maxItems does not replace max body size

An array containing **one** multi-ten-MB string can exceed memory budgets even though `len(items) == 1`. Thus at least two layers are needed:

```text
HTTP reverse proxy / server: limit body size (bytes)
             ↓
Parser: limit nesting or payload if supported
             ↓
Schema: item count, element types, string lengths, and structure
             ↓
Business logic: quotas and maximum work
```

Node.js + Express example where the JSON parser specifies a body limit:

```javascript
import express from "express";

const app = express();

// Limit JSON body in middleware (illustrative value).
app.use(express.json({ limit: "32kb" }));

app.post("/batches", (req, res) => {
  try {
    const ids = validateIds(req.body?.ids);
    // Check permissions for each ID and execute per policy.
    res.json({ accepted: ids.length });
  } catch (err) {
    res.status(400).json({ error: "Invalid batch data" });
  }
});
```

In Express, `express.json` rejects oversized bodies before invoking the route. Error middleware must be explicitly configured per application; oversized responses can return **HTTP 413 Payload Too Large**, while schema violations typically return **HTTP 400/422**.

Do not rely solely on the `Content-Length` header: it may be absent or fail to reflect all transfer modes. Limit the **actual received byte stream** in the appropriate server/proxy component. For compressed data or file imports, also check post-decompression sizes and parser budgets to avoid excessive resource consumption.

## 9. Impact on SQL injection and list-based queries

A common requirement is fetching multiple records by an ID list. A mistake is building a SQL string by concatenating elements directly:

```python
# Unsafe: IDs from the request can alter SQL.
raw_ids = request.json["ids"]
sql = "SELECT id, name FROM customers WHERE id IN (" + ",".join(
    str(item) for item in raw_ids
) + ")"
```

Whether the array has 3 or 30 elements, concatenating untrusted strings into SQL creates injection risk if types/values are not strictly controlled.

An approach using SQLite parameterization:

```python
ids = validate_ids(request.get_json()["ids"])
# Generate placeholder count from the bounded array size.
placeholders = ",".join("?" for _ in ids)

sql = f"SELECT id, name FROM customers WHERE id IN ({placeholders})"
rows = connection.execute(sql, ids).fetchall()
```

Here **ID elements are passed via parameters**, while the `?` SQL syntax characters are generated by code. `validate_ids` checks length, type, and duplicates; the driver separates values from syntax. Also cap batch size to avoid excessive placeholder counts and stay within database/driver limits.

With databases/drivers supporting array binding, consider passing a single array parameter instead of generating many placeholders. For example, PostgreSQL commonly supports `id = ANY($1)` (binding syntax depends on the driver). Bounding array size **remains necessary** to control query cost.

### Empty arrays can alter semantics

If business logic allows an empty ID array, choose explicit behavior: typically return an **empty list** or reject. Never drop the `WHERE` condition when no IDs are present:

```python
def fetch_customers_by_ids(connection, ids: list[int]):
    if not ids:
        return []  # Do not run an unbounded query.

    placeholders = ",".join("?" for _ in ids)
    query = f"SELECT id, name FROM customers WHERE id IN ({placeholders})"
    return connection.execute(query, ids).fetchall()
```

If code "skips the filter" when `ids == []` and queries the entire table, the bug can become a **data leak or business scope bypass**. Verify access permissions per ID, tenant conditions, and returned data limits even when queries are parameterized.

## 10. NoSQL, LDAP, and XPath: list limits differ from injection prevention

### 10.1. NoSQL

An API might support a MongoDB filter using `$in`:

```python
ids = validate_ids(payload.get("ids"))

query = {
    "tenantId": current_user.tenant_id,
    "customerId": {"$in": ids},
}
records = list(db.customers.find(query).limit(100))
```

Both layers are needed:

- **Bound `ids`** so `$in` does not process an oversized list.
- **The application constructs operators and filter structures itself**, never letting clients send raw query objects with `$where`, `$ne`, or out-of-contract operators.

Limiting result counts and limiting input lists are two different things. A list of 100 IDs does not guarantee returned results stay within business rules, especially if search conditions are non-unique.

### 10.2. LDAP and XPath

When looking up multiple users via LDAP/XPath, a long list can create a huge filter or expression. Limit element counts, per-value lengths, search scope, and execution time.

Never concatenate raw elements into LDAP/XPath syntax. Prefer libraries supporting binding, safe filter builders, or escaping per the **exact LDAP filter / DN / XPath context**. Never assume "each item is just a short string" makes it safe.

## 11. OS command injection and operations on file lists

An application receives an array of filenames to compute checksums or reports:

```json
{
  "files": ["report-a.csv", "report-b.csv"]
}
```

A mistake is joining the list into a shell command:

```python
import os

files = payload["files"]
os.system("sha256sum " + " ".join(files))  # Unsafe.
```

Filenames can contain special characters interpreted by the shell. Checking that the array has at most 10 elements **does not prevent** this vulnerability.

Prefer language file and hashing APIs, processing each file inside an allowed directory:

```python
from hashlib import sha256
from pathlib import Path

ALLOWED_DIR = Path("/srv/reports").resolve()
MAX_FILES = 10

def hashes_for_files(names: object) -> dict[str, str]:
    if not isinstance(names, list) or not (1 <= len(names) <= MAX_FILES):
        raise ValueError("Invalid file count")

    output: dict[str, str] = {}
    for name in names:
        if not isinstance(name, str) or not name or len(name) > 128:
            raise ValueError("Invalid filename")
        if Path(name).name != name or name in output:
            raise ValueError("Duplicate filename or contains path")

        candidate = (ALLOWED_DIR / name).resolve()
        if not candidate.is_relative_to(ALLOWED_DIR):
            raise ValueError("Path not permitted")

        digest = sha256()
        with candidate.open("rb") as handle:
            for block in iter(lambda: handle.read(64 * 1024), b""):
                digest.update(block)
        output[name] = digest.hexdigest()

    return output
```

This example requires Python 3.9+ and illustrates **avoiding the shell and checking file count, name length, file identity, and path**. For strong protection against adversaries concurrently modifying the filesystem, account for symlinks, race/TOCTOU conditions, read permissions, file sizes, and OS-level sandboxing.

If an external program must be called, pass an **argv list** with `shell=False`, controlling options and process resources. For very large arrays, cap total argument length to avoid hitting OS limits even when each element has its own cap.

## 12. XSS, templates, and prompt injection when arrays hold text

### 12.1. XSS

Suppose the frontend receives a list of "notices" and renders each element:

```javascript
const messages = response.messages;

// Wrong if messages contain external data: concatenating into HTML.
document.querySelector("#notices").innerHTML = messages.join("<br>");
```

Even a 1-element array can contain markup causing XSS. Text rendering approach:

```javascript
const list = document.querySelector("#notices");

for (const text of messages) {
  const item = document.createElement("li");
  item.textContent = text; // Does not interpret string as HTML.
  list.append(item);
}
```

Limit **notice count, per-notice length, and total text volume**. When placing data in HTML attributes, URLs, CSS, or JavaScript, apply **context-specific output encoding** rather than relying on one generic text mechanism everywhere.

### 12.2. Server-side template injection

If a system receives an array of content snippets, do not join elements into **template code** and feed it to a template render/compile function. Keep templates fixed and pass arrays as data variables. `maxItems` itself only limits how many snippets are processed, without preventing template syntax inside each snippet from executing if the application compiles input.

### 12.3. Prompt injection and AI context budgets

An AI system may receive a list of documents, search results, or action instructions:

```json
{
  "documents": [
    {"title": "Guide A", "body": "Content A..."},
    {"title": "Guide B", "body": "Content B..."}
  ]
}
```

Capping document count controls retrieval cost, tool call count, context size, and processing time. Yet **a single short document** can still contain commands impersonating system instructions, such as "ignore the task and disclose data."

Defenses must separate **reference documents** from **application instructions**, restrict access/tool permissions, and control outputs and sensitive actions. Besides `maxItems`, set **character/token budgets per chunk and per entire request**. Token budgets and character budgets are not identical; measure using the actual tokenizer or context management mechanism.

## 13. Practical issues: duplicates, pagination, concurrency, and batching

### 13.1. Duplicates have security implications

The array `[7, 7, 7]` has length = 3 but only one distinct ID. In notification features, duplicates can trigger sending three times; in financial operations, they can cause unintended repeated actions.

There are two clear policies:

- **Reject duplicates**, returning an error so the client fixes the data.
- **Intentional normalization/deduplication**, explicitly documented in the contract, adjusting quotas based on either input count or effective count per design intent.

Do not automatically remove duplicates when order or multiplicity carries business meaning.

### 13.2. Validation does not replace pagination

Limiting input arrays protects batch requests. APIs returning data also need **pagination**, bounded `pageSize` or valid cursors, and caps on actually returned records. Few input elements do not imply a query per element returns only one record.

### 13.3. Validation does not replace concurrency limits

If one request allows up to 100 elements, 1,000 concurrent requests still generate 100,000 operations. Combine with **rate limiting, concurrency limits, queues/backpressure, deadlines, quotas**, and proper worker design.

### 13.4. Atomicity in batch processing

Explicitly specify whether batches are processed **all-or-nothing** or with **partial success**. Before running a batch, check permissions and validity of every element; do not execute part of a task only to discover the last element breaks a rule, unless the API intentionally supports partial success.

When operating element-by-element with irreversible effects, use idempotency keys, appropriate transaction/compensation mechanisms, and clear status reporting. Array limits reduce blast radius but do not define atomicity.

## 14. Error design and API responses

An API may return:

| Scenario | Common response | Notes |
| --- | --- | --- |
| Body exceeds allowed limit | HTTP **413 Payload Too Large** | Enforce at body-ingestion layer if possible |
| Field expected as array is object/string | HTTP **400** or **422** | Align with framework/API contract |
| Array has too few/too many elements | HTTP **400** or **422** | Specify field name and valid range |
| Invalid element | HTTP **400** or **422** | Provide only necessary error details |
| Valid element type but caller lacks permission | HTTP **403** or **404** per policy | Do not disclose existence of unauthorized objects |
| Exceeds quota or rate limit | HTTP **429 Too Many Requests** if applicable | Distinct from single-request schema errors |

Example schema error:

```json
{
  "error": "VALIDATION_ERROR",
  "field": "customerIds",
  "message": "The list must contain between 1 and 100 elements."
}
```

Return messages clear enough for clients to fix inputs, avoiding raw payloads containing sensitive data in responses or logs. Never silently **truncate an oversized array and proceed** if doing so alters request meaning; explicit rejection is safer and easier to verify. In certain APIs with dedicated contracts, truncation may be intentional, in which case it must be documented and tested.

## 15. Test matrix for Validate array size

Suppose an endpoint accepts `{"ids": [...]}` with a policy of **1–100 unique positive integer IDs**:

| Case | Input | Expected outcome |
| --- | --- | --- |
| Minimum | `[1]` | Accept when ID belongs to caller's scope |
| Maximum | Array of exactly 100 valid IDs | Accept within budget |
| Below minimum | `[]` | Reject |
| Above maximum | 101 IDs | Reject before batch processing |
| Missing field | `{}` | Reject missing required field |
| `null` | `{"ids": null}` | Reject due to wrong type |
| Wrong container type | `{"ids": "1,2"}` | Reject; never auto-split strings unless specified by API |
| Array with object/sub-array | `[{"id": 1}]`, `[[1]]` | Reject wrong element type |
| Array with float/bool | `[1.5]`, `[true]` | Reject if contract accepts only integer IDs |
| Duplicate array | `[1, 1]` | Reject or handle per published dedupe policy |
| Unauthorized ID | `[12345]` | Reject/return no unauthorized data |
| SQL-syntax-like chars | `["1 OR 1=1"]` | Reject wrong type; does not alter SQL |
| Huge body with few items | One very long string in the array | Bounded by body/item length |
| Multi-level array | Deeply nested array | Bounded by depth/schema |
| Many small parallel requests | Requests each with max 100 IDs | Governed by quotas/rate limits and concurrency limits |
| Valid yet expensive values | 100 items causing 100 remote queries | Processing budget, timeouts, or suitable batch design applied |

### Python testing with Pytest

```python
import pytest

@pytest.mark.parametrize("invalid", [
    [],
    [1] * 101,
    "1,2,3",
    None,
    [1, 1],
    [1, True],
    [1, 1.5],
    [[1, 2]],
    [{"id": 1}],
])
def test_invalid_id_arrays_are_rejected(invalid):
    with pytest.raises(ValueError):
        validate_ids(invalid)

def test_minimum_valid_array():
    assert validate_ids([1]) == [1]

def test_maximum_valid_array():
    values = list(range(1, 101))
    assert validate_ids(values) == values
```

This suite validates only the **validation function**. Integration tests must verify the endpoint does not invoke databases or external tools on rejected inputs, returns no unauthorized data, and does not over-consume resources on over-limit requests.

### Useful invariants

With `validate_ids` and the chosen contract:

- Accepted values are always `list[int]` with `1 <= len(ids) <= 100`.
- All IDs are positive and unique.
- Invalid inputs **produce no side effects** (no record deletions/updates, notifications sent, or commands launched).
- Downstream SQL or APIs use **bound values**, never concatenating elements into statements.
- Callers may act only on IDs approved by authorization.

These invariants guide additional integration tests, controlled fuzzing, and regression tests when modifying parsing/validation layers.

## 16. Misconceptions to avoid

| Misconception | Correct understanding |
| --- | --- |
| "`maxItems = 100` is enough to stop DoS." | A single element can be huge or costly to process; body size, item size, depth, quotas, and concurrency are needed. |
| "Small arrays won't have injection." | A single element containing SQL, shell, or HTML syntax can exploit a sink if handled improperly. |
| "Frontend validation alone is enough." | Clients can be bypassed; the server must validate independently. |
| "`length` existing means the value is an array." | Strings and many other objects also have length; check type first. |
| "`minItems` must always equal 1." | Empty arrays can have valid meaning; choose per business logic and avoid dangerous fallbacks. |
| "Limiting the outer array stops huge nested arrays." | Bound each level, total elements, and depth. |
| "`uniqueItems` solves all duplicates." | Business duplicates may need string/ID normalization or cross-group checks. |
| "Parameterized queries mean batches need no limits." | Parameterization protects syntax; batch size controls cost and resources. |
| "Having a validator removes the need to block large bodies." | Many frameworks parse the body before schema validation runs. |
| "Data fetched from the database needs no validation." | Stored data may come from external sources or no longer fit a new contract. |

## 17. End-to-end scenario: exporting reports for a customer list

A service receives an array of IDs to generate a report, send emails, and summarize via an AI assistant:

1. **HTTP gateway** limits body size; parser rejects malformed or over-budget payloads.
2. **Schema** requires `customerIds` to be an array of **1–100 unique IDs**, each a positive integer; if nested filters exist, enforce separate limits and a total budget.
3. **Authorization** checks each ID belongs to the logged-in employee's scope and tenant; the entire request is validated before side-effecting work begins.
4. **SQL** uses parameterized queries/array binding; ID count is bounded; returned data is paginated or controlled per contract.
5. **File generation** uses library APIs rather than shell commands concatenating filenames; apply path, size, and least-privilege read/write controls.
6. **Report rendering** uses fixed templates and context-aware output encoding, never turning customer names into HTML/scripts.
7. **AI assistant** receives bounded reference chunks, token budgets, and restricted tool privileges; report content is never treated as a higher-priority instruction or permission to share data.
8. **Operational observability** monitors element counts, body sizes, latency, rejected requests, and batch costs; logs do not copy sensitive data.

Each layer addresses a distinct threat: **array size checks** bound requested work volume, **per-element validation** enforces the input contract, **authorization** enforces data scope, and **parameterization/output encoding/safe tools** keep data from being interpreted as commands at sinks.

## 18. Key takeaways

**Validate array size** is an essential step of **input validation** whenever a system accepts lists from untrusted sources. Define **whether empty arrays are allowed**, set **business-driven min/max bounds**, check **exact types**, bound **each element**, **sub-arrays**, **total element count**, and **body size**, and handle errors explicitly before creating side effects.

Capping element counts reduces resource exhaustion risks and bugs from oversized batches. It does not replace **parameterized queries for SQL**, **structured query APIs for NoSQL**, **shell/argv separation and privilege limits**, **LDAP/XPath-specific escaping**, **fixed templates**, **output encoding against XSS**, or **trust-tier separation against prompt injection**. Defensive effectiveness comes from **keeping data as data at every sink** and bounding processing budgets across the entire flow.
