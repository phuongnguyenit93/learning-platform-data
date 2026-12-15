# Mongo Query Object — When Data Becomes NoSQL Query Structure

> **Chapter:** NoSQL injection  
> **Lesson:** Mongo query object  
> **Scope:** Application Security — Injection Prevention

## Learning Objectives

After this lesson, you will be able to:

1. Understand **MongoDB query objects** (filter documents) and distinguish **data values** from **query operators/structure**.
2. Recognize NoSQL injection vulnerabilities when an object from a request, JSON, query string, or external source is passed directly into `find`, `findOne`, `updateMany`, `deleteMany`, or an aggregation pipeline.
3. Explain the impact of operators such as `$ne`, `$gt`, `$in`, `$regex`, `$or`, and `$expr` when an **application inadvertently hands query-construction control to the client**.
4. Write secure APIs by **validating types and schemas**, building filters server-side, using allowlists for fields/operators/projections/sorts, and preserving authorization predicates.
5. Test query object injection, nested objects, bulk updates, aggregations, stored data, and error leakage channels.
6. Distinguish NoSQL injection prevention from complementary controls: **authorization, resource limits, output encoding, and AI tool safety**.

## 1. What Is a Mongo Query Object?

MongoDB stores **documents** in BSON format. When querying a collection, an application typically provides a **filter document**: an object containing field names, comparison values, and sometimes MongoDB query language operators.

Example document:

```json
{
  "_id": "customer-101",
  "tenantId": "tenant-a",
  "email": "alice@example.test",
  "status": "active",
  "role": "customer"
}
```

A filter searching only by email:

```javascript
const filter = { email: "alice@example.test" };
const customer = await db.collection("customers").findOne(filter);
```

MongoDB also supports **query operators** written as special keys:

```javascript
const filter = {
  status: { $in: ["active", "pending"] },
  age: { $gte: 18 }
};
```

In the second filter, `$in` and `$gte` are not ordinary property names. They carry meaning that **controls how the database matches data**.

Therefore, the same JavaScript/JSON object syntax can represent two distinct roles:

- **Data:** `"alice@example.test"`, `18`, `"active"`.
- **Query structure:** field names, `$in`, `$gte`, `$or`, `$expr`, and how conditions are combined.

**NoSQL injection** occurs when low-trust data is granted authority to decide **query structure or semantics** outside the API contract.

### MongoDB Is Not "SQL with JSON"

MongoDB's filter language does not resemble SQL strings. An API can concatenate zero SQL characters and still have query injection because the client sends an **object containing operators**. Consequently, looking for single quotes, semicolons, or `UNION` keywords is insufficient to protect MongoDB.

**Note on representation:** JSON examples are used to explain structure. In real applications, the MongoDB driver receives specific objects/BSON types; one should not assume every Extended JSON or BSON type shares identical semantics with plain JSON.

## 2. Why Is a Query Object a Trust Boundary?

Suppose an endpoint looks up a customer by email. The business contract permits the caller to send only **an email string**. If the server passes the client's raw value into the filter without type checking, the caller can substitute an object with operators for the string.

```mermaid
flowchart TD
    A[Client JSON / URL params / file / queue] --> B[Server receives object]
    B --> C{Validate schema and own query structure?}
    C -->|No| D[find / update / delete / aggregate receives raw input]
    D --> E[MongoDB interprets operators and conditions]
    E --> F[May broaden results or operation scope]
    C -->|Yes| G[Validate each field's type]
    G --> H[Server builds fixed filter]
    H --> I[Add tenant / owner from principal]
    I --> J[DB queries within permissions and limits]
```

The decisive point **is not whether the object passed through a JSON parser**. A JSON parser merely produces structured data. Risk arises when a **query API** interprets that structure itself as a search program.

### Distinguishing What Must Be Protected

| Component | Example | Who Must Own It? |
| --- | --- | --- |
| Email value | `"alice@example.test"` | Client may supply; server checks type/length |
| Filter field name | `email`, `tenantId` | Server or approved selection set |
| Query operator | `$eq`, `$in`, `$ne` | Server decides per enabled feature |
| Tenant condition | `tenantId = principal.tenantId` | Server derives from trusted authentication info |
| Projection | Permitted return fields | Server per field-level policy |
| Sort | Field and sort direction | Chosen from allowlist |
| Update operator | `$set`, `$inc`, `$unset` | Server controls per business action |
| Aggregation stage | `$match`, `$group`, `$project` | Server or controlled restricted DSL |

## 3. A Mongo Query Object NoSQL Injection Example

### 3.1. Vulnerable API

```javascript
// UNSAFE example: accepts an entire client object as the filter.
app.post("/customers/search-unsafe", async (req, res) => {
  const filter = req.body.filter;
  const customers = await db.collection("customers")
    .find(filter)
    .limit(20)
    .toArray();

  res.json({ customers });
});
```

An expected request might look like:

```json
{
  "filter": {"email": "alice@example.test"}
}
```

However, a client can change the entire filter:

```json
{
  "filter": {
    "email": {"$ne": null}
  }
}
```

To MongoDB, `$ne: null` does not mean "email equals a specific address." It can select documents whose email is not `null`, rather than a single email. The actual result set also depends on the types/fields present in the collection.

If the endpoint lacks tenant binding, lacks projection, and permits arbitrary filters, the impact can be **broadening read scope**. Even though `limit(20)` reduces the number of returned results, it **does not fix the unauthorized control over the query**.

### 3.2. No SQL Quotes Needed

Another object can use logical operators:

```json
{
  "filter": {
    "$or": [
      {"status": "active"},
      {"role": "administrator"}
    ]
  }
}
```

If the application only intended to allow searching by email, this request violates the contract even though the entire JSON payload is valid and contains no SQL syntax. The risk stems from **query-control keys**, not an unescaped character inside a string.

### 3.3. What If a Tenant Condition Is Already Present?

Suppose the server adds a tenant condition but still accepts an arbitrary filter:

```javascript
const filter = {
  tenantId: req.auth.tenantId,
  ...req.body.filter
};
```

This can have **`tenantId` overwritten** if the spread object contains a key with the same name. Reordering the spread avoids that direct overwrite, yet **does not automatically make all fields and operators in the client filter legitimate**.

Even if the server uses `$and` to enforce the tenant condition, an unconstrained filter can still allow querying sensitive fields, expensive operators, or out-of-scope behavior. A safer policy is **not accepting raw filters from clients** when business logic only requires predefined fields.

## 4. Operators to Recognize During Code Review

| Operator / Structure | Legitimate Role When Used Intentionally by Code | Risk If Client Decides Freely |
| --- | --- | --- |
| `$eq` | Equality comparison | Can alter matching behavior if app expects a scalar |
| `$ne` | Inequality comparison | Can broaden condition beyond expected |
| `$gt` / `$gte` / `$lt` / `$lte` | Range comparison | Can exceed exact-match conditions |
| `$in` / `$nin` | Set membership / exclusion | Huge lists, altered filtering scope |
| `$or` / `$and` / `$nor` | Combining conditions | Alters filter logic if owned by client |
| `$regex` / `$options` | Regular expression matching | Heavy query load; alters search semantics |
| `$exists` | Field presence check | Can infer fields/metadata |
| `$elemMatch` | Array element matching | Injects deep condition structure into query |
| `$expr` | Aggregation expression inside filter | Enables computational logic beyond simple APIs |
| `$where` | Server-side JavaScript expression in supported configs | Never use from client data; severe risks depending on version and config |
| `$lookup`, `$group`, `$project` | Aggregation pipeline stages | Can expand data / alter processing if pipeline is controllable |
| `$out` / `$merge` | Aggregation write stages | Data-write impact; never let clients choose |

**None of the operators above are inherently "evil."** They are part of the MongoDB language and very useful when the application defines them intentionally. A vulnerability occurs when an **unauthorized caller** dictates that structure.

Do not rely on a blacklist of keys starting with `$` as a substitute for schema design: nested syntax, field names, future supported operators, and update/aggregation positions can all carry different requirements.

## 5. Data vs. Query Structure: Avoiding the "JSON Is Safe Data" Fallacy

A JSON parser such as `JSON.parse` or JSON body-parser middleware only produces values. For example:

```json
{"email": {"$ne": null}}
```

The JSON parser does not execute a query itself. **Only when the application passes that object into a Mongo filter slot** does the MongoDB driver/engine interpret `$ne` with query semantics.

Consequently:

- `JSON.parse` or `json.loads` handles JSON parsing, **not query-contract validation**.
- JSON Schema or type validators ensure `email` **must be a string**, not an object.
- Query APIs must be invoked with **application-constructed objects**, not raw request objects.
- Authorization must be enforced **independently** of whether the filter is syntactically valid.

Even a string value such as `"$ne"` should not be rejected merely for containing `$` if the business contract allows that string. When passed properly as a **scalar value**, it has no authority to create a new operator.

## 6. Safe Node.js API: Validate Schema, Then Build Filter Server-Side

### 6.1. Request Contract

The API permits only:

- `email` (optional): valid-length string, not an object.
- `status` (optional): one of `active` or `disabled`.
- `limit` (optional): integer from 1 to 100.
- Never accept `tenantId`, `role`, `filter`, or query operators from the client.

Example using Express, the MongoDB Node.js driver, and Zod:

```javascript
import express from "express";
import { z } from "zod";

const app = express();
app.use(express.json({ limit: "32kb" }));

const SearchSchema = z.object({
  email: z.string().email().max(254).optional(),
  status: z.enum(["active", "disabled"]).optional(),
  limit: z.number().int().min(1).max(100).default(20)
}).strict();

app.post("/customers/search", async (req, res, next) => {
  const parsed = SearchSchema.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({
      error: { code: "INVALID_INPUT", message: "Invalid filter." }
    });
  }

  try {
    // req.auth must be populated by authentication middleware.
    const tenantId = req.auth.tenantId;
    const { email, status, limit } = parsed.data;

    const filter = { tenantId };  // Cannot be overwritten by client.
    if (email !== undefined) filter.email = email;
    if (status !== undefined) filter.status = status;

    const customers = await db.collection("customers")
      .find(filter, {
        projection: { _id: 1, email: 1, status: 1 }
      })
      .limit(limit)
      .toArray();

    return res.json({ customers });
  } catch (error) {
    return next(error); // Error middleware must mask internal details.
  }
});
```

This example assumes `db` and `req.auth` middleware are properly configured and that the MongoDB collection and read permissions are designed for the application. Using `safeParse` avoids returning raw internal structural errors to the client. In a real project, verify the account is authorized to search customers and define separate database error/telemetry handling.

**Decisive design point:** the app constructs the filter from keys **hardcoded in server code**. Every value placed into `email` and `status` has been type-checked. The client cannot inject `$or`, `$ne`, or `tenantId` into the query.

### 6.2. Even Simpler When Only Looking Up by Email

```javascript
const email = req.body.email;
if (typeof email !== "string" || email.length === 0 || email.length > 254) {
  return res.status(400).json({ error: "Invalid email" });
}

const customer = await db.collection("customers").findOne(
  { tenantId: req.auth.tenantId, email },
  { projection: { _id: 1, email: 1, status: 1 } }
);
```

`email` is a string and has no opportunity to turn into an operator object. If business rules require email syntax checking, use a reputable validator rather than writing custom general-purpose security regexes.

## 7. Python/PyMongo API: Type Check and Reject Out-of-Schema Keys

### 7.1. Validator and Filter Builder Example

```python
ALLOWED_STATUS = {"active", "disabled"}
ALLOWED_FIELDS = {"email", "status", "limit"}

def build_customer_filter(payload: object, principal):
    if not isinstance(payload, dict):
        raise ValueError("Body must be a JSON object")
    if set(payload) - ALLOWED_FIELDS:
        raise ValueError("Unexpected fields outside contract")

    email = payload.get("email")
    status = payload.get("status")
    limit = payload.get("limit", 20)

    if email is not None and (
        not isinstance(email, str) or not 1 <= len(email) <= 254
    ):
        raise ValueError("email must be a valid string")

    if status is not None and (
        not isinstance(status, str) or status not in ALLOWED_STATUS
    ):
        raise ValueError("Invalid status")

    # type(...) prevents treating True as an int in Python.
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be within 1..100")

    tenant_id = principal.tenant_id
    if not isinstance(tenant_id, str) or not tenant_id:
        raise ValueError("Invalid tenant context")

    query = {"tenantId": tenant_id}
    if email is not None:
        query["email"] = email
    if status is not None:
        query["status"] = status

    return query, limit
```

After validation:

```python
query, limit = build_customer_filter(request_json, principal)

cursor = db.customers.find(
    query,
    projection={"_id": 1, "email": 1, "status": 1},
).limit(limit)

customers = list(cursor)
```

The function accepts only a predictable set of fields and **never places a raw request object into the query**. Values such as `{"$ne": None}` in the email slot are rejected because they are not strings.

### 7.2. Why "Allowing Only Listed Key Names" Is Still Not Enough

If the application permits the `email` key without checking its value type:

```python
# Still dangerous: email is a valid key, but its value can be an operator object.
query = {"email": payload["email"]}
```

A payload with `payload["email"] == {"$ne": None}` turns the filter into an operator structure. Thus you must check **field name, value type, nested structure, and content limits** per contract.

### 7.3. Do Not Regex-Replace Objects into Strings

A "quick fix" like `str(payload["email"])`, `JSON.stringify(value)`, or stripping `$` characters is not schema validation. It can distort request meaning, produce unintended states, and miss other sinks. When the contract requires a string, **reject objects**.

## 8. Query Strings and Parser Types: Do Not Trust URL Representation

An API may also accept filters from a URL:

```text
GET /customers?email=alice%40example.test
```

Some query-string parsers support bracket notation to create nested objects, for example:

```text
?email[$ne]=x
```

**Do not assume every framework parses this form into an object by default.** Behavior depends on the library, version, and query-parser configuration. One stack may return the literal key `email[$ne]`, while another builds a nested object.

The defensive rule stays constant:

1. Determine the query parser's contract and the actual runtime value at the controller.
2. Verify `email` is a string, not an array or object.
3. Prevent duplicate field parameters from creating parser discrepancies between gateways and backends.
4. Never pass `req.query` objects directly into `find`.
5. Test with the **actual framework and query parser deployed**.

A secure API should never rely on a URL parser "accidentally failing to produce an object" as its primary defense. When middleware, routers, or libraries are upgraded, parsed input shapes can change.

## 9. `$in` and Arrays: Enable the Feature Without Granting Operator Control

If business logic needs to look up multiple customer IDs, the server **intentionally** uses `$in` with a validated list.

```python
MAX_IDS = 100

def validate_ids(raw: object) -> list[int]:
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_IDS:
        raise ValueError("ids must be an array of 1..100 elements")
    if any(type(value) is not int or value <= 0 for value in raw):
        raise ValueError("Invalid ID")
    if len(set(raw)) != len(raw):
        raise ValueError("Duplicate IDs in list")
    return raw

ids = validate_ids(payload.get("ids"))
query = {
    "tenantId": principal.tenant_id,
    "customerNumber": {"$in": ids},   # Operator owned by the application.
}
customers = list(db.customers.find(query).limit(100))
```

`$in` is not a vulnerability by itself. It becomes dangerous when clients can control **operators, fields, or unbounded lists**.

**Empty arrays:** explicitly define the contract behavior (return an empty list or reject). Never drop the filter when empty and accidentally query the entire collection.

Also control body size, JSON depth, nested array element counts, total query cost, and rate limiting. Even a bounded batch of items can cause heavy load if each ID triggers expensive work.

## 10. `$regex` and Search: Patterns Are Not Plain String Matches

An application may support "search names containing keyword." If raw `$regex` is passed from the client, the user can dictate pattern, options, and complexity:

```javascript
// Never accept raw pattern and options from client in a plain text-search API.
const filter = {
  displayName: {
    $regex: req.body.pattern,
    $options: req.body.options
  }
};
```

If the business requirement is only **literal substring search**, consider an appropriate search API or escape regex characters using a **library** suited to the exact context, after bounding length.

Python example using `re.escape` when regex is genuinely needed:

```python
import re

keyword = payload.get("keyword")
if not isinstance(keyword, str) or not 1 <= len(keyword) <= 80:
    raise ValueError("Invalid keyword")

literal = re.escape(keyword)
query = {
    "tenantId": principal.tenant_id,
    "displayName": {"$regex": literal, "$options": "i"},
}
```

**Warning:** this illustrates interpreting input as a **literal regex pattern**, not a guarantee that every regex query will perform efficiently. An unanchored "contains" regex may fail to use indexes effectively and consume significant resources on large collections. Evaluate search indexes, result limits, timeouts, and access permissions. Python's `re.escape` syntax may not align identically with every regex feature supported by MongoDB's engine; use only for simple literal targets and test on the actual stack.

When users genuinely need to enter regexes, treat regex as a **sub-language** with its own policy on length, operators, execution time, and permissions—not just an ordinary string field.

## 11. Dynamic Filters: Mapping Input to Fixed Structures

An API needs to filter by status or creation date without accepting raw filter objects.

### Contract

```json
{
  "field": "status",
  "operation": "eq",
  "value": "active"
}
```

Use a server-side constant mapping:

```python
ALLOWED_RULES = {
    ("status", "eq"): ("status", "$eq"),
    ("createdAt", "after"): ("createdAt", "$gte"),
}

def make_rule(payload: dict) -> dict:
    if not isinstance(payload, dict) or set(payload) != {
        "field", "operation", "value"
    }:
        raise ValueError("Rule schema mismatch")

    field = payload["field"]
    operation = payload["operation"]
    if not isinstance(field, str) or not isinstance(operation, str):
        raise ValueError("Field/operation must be strings")

    rule = ALLOWED_RULES.get((field, operation))
    if rule is None:
        raise ValueError("Unsupported rule")

    field_name, operator = rule

    if field_name == "status":
        value = payload["value"]
        if not isinstance(value, str) or value not in {"active", "disabled"}:
            raise ValueError("Invalid status")
    else:
        # Must parse timestamp from JSON contract and convert to datetime type.
        value = parse_validated_timestamp(payload["value"])

    return {field_name: {operator: value}}
```

`parse_validated_timestamp` is an illustrative function that must be implemented according to the real timestamp contract (timezone, range, format). The example focuses on **letting the client choose only from an approved rule set**, never sending `$gte` or arbitrary field names directly.

At the business layer, the generated filter must be combined with `tenantId`/owner from the principal. Avoid letting clients choose fields such as `passwordHash`, `internalFlag`, or out-of-feature operators even if MongoDB supports them.

### Do Not Trust Mapping Configs That Clients Can Modify

If the mapping is supplied by the client or editable by ordinary users, it is **not a trusted allowlist**. Operator and field values must be managed as controlled code/configuration, reviewed and tested before expansion.

## 12. Projection and Sort: Query Structure Beyond `find` Conditions

Risk does not live solely in the filter:

```javascript
// Never let clients directly pick arbitrary fields and expressions.
const cursor = db.collection("customers")
  .find(filter, { projection: req.body.projection })
  .sort(req.body.sort);
```

**Projection** controls which fields are returned; **sort** controls the ordering expression. The existence of a field in the database does not mean the caller is authorized to see or query on it.

How to constrain them:

```javascript
const SORT_FIELDS = {
  name: "displayName",
  created: "createdAt",
};
const SORT_DIRECTIONS = {
  asc: 1,
  desc: -1,
};

const sortField = SORT_FIELDS[req.body.sortField];
const sortDirection = SORT_DIRECTIONS[req.body.direction];
if (!sortField || !sortDirection) {
  throw new Error("Invalid sort");
}

const projection = { _id: 1, email: 1, status: 1 };
const sort = { [sortField]: sortDirection, _id: 1 };

const results = await db.collection("customers")
  .find(filter, { projection })
  .sort(sort)
  .limit(50)
  .toArray();
```

`sortField` and `sortDirection` here are **application constants**. Production code must also validate input types and check access rights on returned data. If multi-field sorting is allowed, cap the number of criteria and deduplicate them.

A MongoDB driver may reject malformed projections, but **parser errors are not an authorization policy**.

## 13. Update/Delete: Query Object Injection Can Modify Many Records

Reading out-of-scope data is already serious; in write commands, an untrusted filter can be even more dangerous.

### Anti-Pattern

```javascript
// Unsafe: both filter and update document are supplied by the client.
await db.collection("customers").updateMany(
  req.body.filter,
  req.body.update
);
```

If an API is meant only to edit the display name of **one** customer, the client must not be able to choose the whole filter or update operators.

### Safer Structural Example

```javascript
const id = req.body.customerId;
const displayName = req.body.displayName;

if (typeof id !== "string" || id.length === 0 || id.length > 64) {
  throw new Error("Invalid customerId");
}
if (typeof displayName !== "string" ||
    displayName.length < 1 || displayName.length > 120) {
  throw new Error("Invalid displayName");
}

const result = await db.collection("customers").updateOne(
  {
    tenantId: req.auth.tenantId,
    customerId: id
  },
  {
    $set: { displayName }
  }
);

if (result.matchedCount !== 1) {
  // Return an error message aligned with anti-enumeration policy.
  throw new Error("Editable customer not found");
}
```

Security properties:

- Uses `updateOne` matching a single-entity contract, never `updateMany` by default.
- Filter includes `tenantId` from a trusted principal and a properly typed `customerId`.
- `$set` and the `displayName` field name are fixed in code.
- `displayName` is a string and cannot become update operators.
- Must still verify **object-level edit permissions**, transactions, and other business rules before completion.

### Do Not Let Users Choose Field Names to Update

A payload such as `{"field": "role", "value": "admin"}` can cause **mass assignment** even without operator injection. Allow only editable fields and **map selection keys** to constant field names. Field names containing dots or `$` also carry special meaning in certain path/update APIs; never let clients construct arbitrary update paths.

## 14. Aggregation Pipelines: A Stage List Is a Query Program

An aggregation pipeline is an **ordered array of stages**, such as `$match`, `$group`, `$project`, and `$sort`. It expresses data transformations, not neutral JSON data.

### Anti-Pattern

```javascript
// Unsafe when clients are not authorized to design pipelines.
const output = await db.collection("orders")
  .aggregate(req.body.pipeline)
  .toArray();
```

Even if each stage is a valid object, a client can request computations and data sources outside the feature. Some stages can make queries expensive, access other collections, or produce **write side effects** depending on database configuration and account privileges.

### Fixed Pipeline with Validated Parameters

```python
status = payload.get("status")
if status not in {"paid", "pending"} or not isinstance(status, str):
    raise ValueError("Invalid status")

pipeline = [
    {
        "$match": {
            "tenantId": principal.tenant_id,
            "status": status,
        }
    },
    {
        "$group": {
            "_id": "$status",
            "orderCount": {"$sum": 1},
        }
    },
]

results = list(db.orders.aggregate(pipeline))
```

Here `$match`, `$group`, `$sum`, and all field names are decided by the server. The client only supplies a `status` value from an enum. Report viewing permissions and query budgets must still be enforced.

### Do Not Merely Prepend a `$match` to an Arbitrary Pipeline

If an application lets a client choose all stages and prepends a tenant condition at the front, it is not safe: subsequent stages can still perform overly expensive computations, alter projections, join data, or invoke out-of-contract capabilities. **Tenant conditions are necessary, not a substitute for pipeline control.**

## 15. Regarding `$where`, Server-Side JavaScript, and Powerful Mechanisms

MongoDB has historically supported—and in some environments still supports—**server-side JavaScript** expressions, for example via `$where` or related features. Behavior and availability depend on version and configuration, so defenses must not assume they are always enabled or always disabled.

Principles:

- Do not allow clients to send raw `$where`, `$function`, code strings, or high-privilege execution stages.
- Do not use these mechanisms simply to express filtering conditions that structured operators can handle.
- Apply least-privilege database accounts; restrict privileges and network egress at the appropriate system layers.
- Test that operators outside the allowlist are **rejected before a query is sent to the database**.

**You do not need to know how to exploit a server-side JavaScript function** to defend a simple endpoint: if the requirement is merely looking up an email, designing the API to accept only an email string while the backend builds the filter is clear and sufficient.

## 16. Type Confusion: Object, Array, Bool, Null, and BSON

A secure API must verify **actual data types**, not merely field presence.

| Received Value | Why It Matters | Policy Example |
| --- | --- | --- |
| String | Can be a valid scalar | Check length/format |
| Object | Can carry query operators | Reject if contract requires string |
| Array | Can mismatch types or yield different semantics | Allow only if schema specifies |
| `null` | Carries distinct query meaning | Distinguish missing field from null |
| Boolean | Some languages treat it as a numeric subtype | Check exact type when expecting integer |
| Number | Differences in precision, huge values, floats | Check bounds and exact type |
| BSON ObjectId | Typed identifier | Parse via driver API, handle errors |
| Date/BSON datetime | Temporal semantics | Parse, check timezone/range |
| Extended JSON | Can represent special BSON types | Never treat as operator allowlist; check types after parse |

### ObjectId Example

```python
from bson import ObjectId
from bson.errors import InvalidId

def parse_object_id(raw: object) -> ObjectId:
    if not isinstance(raw, str):
        raise ValueError("ID must be a string")

    try:
        return ObjectId(raw)
    except (InvalidId, TypeError):
        raise ValueError("Invalid ID") from None
```

Use the driver's constructor rather than writing an implicit regex-based parser. A syntactically valid ID **does not prove the caller is allowed to access the document**; owner/tenant conditions are still required.

**Note:** an object with keys starting with `$` or containing dots can have different meanings depending on MongoDB position, update path, and stored field version. Avoid relying on a single homegrown rule across all contexts; prefer fixed data models and schemas.

## 17. Protect Resources Too: Valid Query Objects Can Still Cause DoS

Not every query abuse is injection. A structurally valid filter can still be excessively expensive if the application allows:

- Huge `$in` arrays.
- Many layers of `$or`/`$and` and deeply nested predicates.
- Complex regexes or full collection scans.
- Multi-stage aggregations, `$lookup` on large collections, or unbounded computations.
- Sorting on unindexed fields across large datasets.
- Overly wide time ranges or excessively high `limit` values.

Defenses include:

1. **Body size limits** and JSON depth/shape limits.
2. **Schema validation** for predicate count, list length, string length, and enum fields.
3. **Result caps** with appropriate `limit` and minimal projection.
4. **Indexes and query plans** aligned with permitted queries; do not let clients author unexpected queries.
5. **Timeouts/`maxTimeMS`** where appropriate, rate limits, concurrency limits, and quotas.
6. **Least-privilege database accounts**, restricted network paths, and explicit action grants.

`maxTimeMS` and `limit` are useful controls, but they do not guarantee every query is cheap or safe. Request limits must be evaluated together with processing costs before results are returned.

## 18. Testing Mongo Query Object Injection

### 18.1. Test Matrix

Suppose an endpoint supports only `email` string, `status` enum, and `limit` 1–100; tenant conditions are owned by the server.

| Input / Scenario | Expected Outcome |
| --- | --- |
| Valid email string | Query matches email within authenticated tenant |
| `email: {"$ne": null}` | Rejected for wrong type; no DB call made |
| `email: {"$regex": ".*"}` | Operator object rejected |
| `email: ["a", "b"]` | Array rejected where string is required |
| `email: null` | Per contract: ignored if optional, or rejected if present field must be string |
| Root contains `$or` | Rejected as out-of-schema field |
| Root contains client `tenantId` | Rejected; principal decides tenant |
| Root contains arbitrary `filter` | Rejected; server builds filter |
| `status: "administrator"` | Rejected outside enum |
| `limit: -1`, `limit: 1000000` | Rejected out of range |
| Empty or overly long `$in` array | Explicit contract, bounded element count |
| Sort field `passwordHash` | Rejected outside allowlist |
| Projection requesting secret field | Unauthorized fields never returned |
| Update object containing `$unset` | Rejected if endpoint only allows editing `displayName` |
| Client-supplied aggregation pipeline | Rejected if API does not expose that feature |
| Client tries to overwrite tenant via JSON object | Final filter retains tenant from principal |
| String value containing `"$ne"` | Remains a string; does not become an operator |
| Record in another tenant with same email | Never appears in results |
| Stored data containing operator object | Never reused directly as a query in workers |
| Database error | Never leaks raw query, schema, or stack trace publicly |

### 18.2. Unit Tests with pytest for the Filter Builder

```python
import pytest

class Principal:
    tenant_id = "tenant-a"

@pytest.mark.parametrize("invalid_email", [
    {"$ne": None},
    {"$regex": ".*"},
    ["alice@example.test"],
    123,
    True,
])
def test_email_must_be_string(invalid_email):
    with pytest.raises(ValueError):
        build_customer_filter(
            {"email": invalid_email},
            Principal(),
        )

@pytest.mark.parametrize("unexpected", [
    {"filter": {"$or": [{"status": "active"}]}},
    {"tenantId": "tenant-b"},
    {"$or": [{"email": "alice@example.test"}]},
])
def test_raw_query_structure_is_rejected(unexpected):
    with pytest.raises(ValueError):
        build_customer_filter(unexpected, Principal())

def test_query_structure_is_owned_by_server():
    query, limit = build_customer_filter(
        {"email": "alice@example.test", "status": "active", "limit": 10},
        Principal(),
    )

    assert query == {
        "tenantId": "tenant-a",
        "email": "alice@example.test",
        "status": "active",
    }
    assert limit == 10

def test_operator_text_as_string_is_not_operator():
    query, _ = build_customer_filter(
        {"email": "$ne"},
        Principal(),
    )
    assert query["email"] == "$ne"
```

These tests verify **the query structure constructed by code**. They do not by themselves prove the behavior of the MongoDB driver, database, authorization, or other endpoints; integration tests must also be added.

### 18.3. Integration Tests with Real MongoDB

In an authorized test environment, create mock data:

```text
tenant-a:
  alice@example.test   active
  bob@example.test     disabled
tenant-b:
  alice@example.test   active
  admin@example.test   active
```

Tests to run:

1. Searching `alice@example.test` under principal `tenant-a` returns only the tenant-a record.
2. Sending `{"email":{"$ne":null}}` is blocked **before reaching the DB**.
3. Testing valid status/filters does not alter tenant scope.
4. Testing projection confirms secret/internal fields are omitted.
5. Testing `updateOne` confirms only the authorized document is modified; test unauthorized user/tenant attempts.
6. Testing `limit`, `sort`, `$in` arrays, and regex within configured bounds.
7. Testing error handlers confirms Mongo query objects, stack traces, and connection strings are not sent to clients.

For behaviors dependent on MongoDB or driver versions, use a **production-compatible database and driver**. An in-memory mock may suffice for a filter builder but **does not fully simulate MongoDB semantics**.

## 19. Second-Order Injection and Objects from Databases/Queues

Some systems store filters or report configurations:

```text
HTTP receives savedFilter
    ↓
Stores JSON in database (may look harmless)
    ↓
Worker reads savedFilter hours later
    ↓
db.collection.find(savedFilter)
    ↓
MongoDB interprets unapproved operators
```

The flaw manifests at **the time the object is used as a query**, not necessarily when it is saved.

Defenses:

- Store a **restricted DSL/contract** (e.g., `field=status, operation=eq, value=active`), not a raw pipeline for reuse.
- When a worker reads it back, **revalidate the schema** because the data might originate from an older app version, a migration, or another source.
- Map choices to constants and build a fresh query; principal/tenant must come from a **trusted job context**, never blindly from the saved object.
- Test the full flow: creating, saving, scheduled execution, exporting results, and error messages.

The same applies to data coming from webhooks, queues, service responses, config files, and AI-generated content. Storage location does not automatically upgrade the trustworthiness of a query object.

## 20. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "MongoDB has no SQL, so it has no injection." | Filter structures, update documents, and aggregation pipelines are control languages that must be protected. |
| "The JSON parser parsed it into an object, so it's safe." | Parsers only build objects; the MongoDB query API interprets operators and structure. |
| "Just block single quotes and semicolons." | Operator injection typically requires no traditional SQL syntax. |
| "Blocking keys starting with `$` is enough." | You must also control schemas, types, fields/paths, updates, aggregations, and permissions. |
| "If the field name is on the allowlist, any value type is fine." | `email` is an allowed key, yet `{"$ne":null}` can change semantics. |
| "Adding tenant via object spread cannot be overwritten." | Merge order can overwrite keys; never merge raw client filters. |
| "Prepending a tenant `$match` to the pipeline is enough." | Later stages can still violate the contract or exhaust resources. |
| "`limit(20)` prevents unauthorized access." | It only caps result count; it does not determine which records are authorized. |
| "Once regex is escaped, the query is guaranteed cheap." | Regex/index costs and request volume must still be controlled. |
| "Validate input only when saving a saved filter." | Data can be reused as a query later; validate at the sink. |
| "Hiding MongoDB errors eliminates injection." | A query can succeed with broadened scope; test results and permissions. |
| "Schema validation replaces authorization." | A validly typed query can still request reading/modifying unauthorized data. |

## 21. Synthesis Scenario: Multi-Tenant Customer Search and Update

A customer management application provides profile search and updates.

**Safe search flow:**

1. HTTP middleware caps body size and establishes the verified principal.
2. Schema accepts only `email` string, `status` enum, `limit`, and valid sort keys.
3. Server creates `{"tenantId": principal.tenantId}` and adds conditions with fixed field names.
4. Operators `$in`/`$gte` are used only where the corresponding feature is authorized.
5. Projection returns only `_id`, `email`, and `status`; record- and field-level permissions still apply.
6. Query uses appropriate limits, indexes, and time/resource bounds.
7. Error responses do not leak raw filters, connection strings, stack traces, or other tenants' data.

**Safe update flow:**

1. Client sends only `customerId` and `displayName`.
2. Server validates types, lengths, and permission to modify the customer.
3. Backend invokes `updateOne` with tenant/owner predicates and a code-built update object `{"$set":{"displayName": value}}`.
4. Check `matchedCount`, business state, and handle concurrency/idempotency as needed.
5. Never accept raw `filter`, raw `update`, or arbitrary field names from the client.

**Testing:** an object `{"email":{"$ne":null}}` must be rejected; a string `"$ne"` must be treated as data; `tenant-b` must not appear in `tenant-a` results; updates affect only the authorized target object.

## 22. Checklist When Reviewing Mongo Query Objects

- [ ] Have the sources of all filter/update/pipeline objects been identified?
- [ ] Do any APIs call `find(req.body)`, `findOne(req.query)`, `aggregate(req.body.pipeline)`, or similar without schema validation?
- [ ] Is every scalar field checked for **data type**, rejecting objects/arrays unless explicitly permitted by contract?
- [ ] Do field names, operators, sorts, projections, and update paths come from server-side **constant allowlists**?
- [ ] Are tenant/owner conditions obtained from a trusted principal and impossible for input to overwrite?
- [ ] Are there limits on `$in` element counts, filter depth, regexes, body size, and query timeouts?
- [ ] Are `updateMany`/`deleteMany` operations genuinely permitted by business logic and verified for impact?
- [ ] Are aggregation stages server-controlled, preventing clients from inserting write stages?
- [ ] Are saved filters, queues, workers, and configs revalidated when used as queries?
- [ ] Do responses, logs, and APM protect query/schema/secret details?
- [ ] Have tests run on the exact database/driver version with multi-tenant datasets?
- [ ] Do results passed into HTML, shells, templates, or AI tools receive context-appropriate defenses?

## 23. Key Takeaways

**A Mongo query object** is a structure that MongoDB **interprets to execute a query**. A JSON object can hold ordinary data, yet it can also contain **operators and conditions** such as `$ne`, `$in`, `$or`, and `$regex`. If an application passes raw objects from untrusted sources into `find`, `update`, `delete`, or `aggregate`, clients can gain authority to alter query logic outside the contract.

The core solution is **never accepting raw Mongo query objects when business logic only needs values**. Enforce **schema/type checks**, use **fixed server-built fields and operators**, restrict **projections/sorts/aggregations**, enforce **tenant authorization**, apply resource budgets, and test actual behavior. Like other forms of injection, the goal is always **keeping untrusted data in the role of data while trusted components control execution syntax**.
