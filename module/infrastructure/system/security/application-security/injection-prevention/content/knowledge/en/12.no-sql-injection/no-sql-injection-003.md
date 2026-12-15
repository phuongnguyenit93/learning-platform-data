# JSON Operator Injection: When JSON Data Controls NoSQL Query Structure

## 1. Overview

**JSON operator injection** is a form of **NoSQL injection** that occurs when an application receives JSON data from an untrusted source and places it where the database interprets it as an **operator, expression, or query structure**. In MongoDB-style systems, keys such as `$ne`, `$gt`, `$in`, `$regex`, `$or`, or `$expr` carry special meaning when they appear in specific filter positions. When a client controls those keys rather than merely the **target value**, query semantics can change.

What makes this distinct is that injection **needs no single quotes or SQL strings**. JSON distinguishes strings, numbers, booleans, null, arrays, and objects. A property where the application expects a **string**—but instead receives an **object** with an operator-shaped key—can cross the boundary from data into NoSQL query syntax.

This lesson belongs to the **NoSQL injection** chapter of module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, which studies injection risks where untrusted data is interpreted as commands, queries, or executable syntax, including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection. The focus here is **JSON syntax and NoSQL query operators**, along with parameterization in the sense of building safe query structures, input validation, access control, context-aware defenses, and testing. There is no universal SQL placeholder syntax that applies verbatim to every NoSQL engine.

After this lesson, you will be able to:

- Explain why a **JSON object** differs from a **string containing the `$` character**.
- Identify where JSON from a request can be interpreted by a database as filter, update, or aggregation operators.
- Distinguish **operator injection**, **mass assignment**, **authorization bypass**, and **regex-based resource exhaustion**.
- Use schema validation and **server-controlled query shapes** in Node.js/MongoDB or Python/PyMongo.
- Design bounded dynamic filters, test type-confused inputs, and enforce tenant-level permissions.

## 2. JSON Is Data, Yet Objects Can Carry Query Semantics

A JSON payload contains multiple data types:

~~~json
{
  "email": "member@example.test",
  "active": true,
  "page": 2,
  "tags": ["security", "database"],
  "options": {"theme": "dark"},
  "middleName": null
}
~~~

Per the API contract, `email` might be required to be a string, `active` a boolean, and `page` an integer. Those types form an essential part of the **trust boundary**.

In MongoDB, an application-constructed filter like:

~~~javascript
const filter = {
  email: "member@example.test",
  active: true
};
const user = await db.collection("users").findOne(filter);
~~~

means finding a record whose email equals the literal value and `active` is true. However, MongoDB also uses **query operators** inside objects:

~~~javascript
// Defined by server code: find age greater than 18.
const filter = { age: { $gt: 18 } };
~~~

`$gt` is a valid JSON key name and carries special semantics when MongoDB interprets this object as a **query filter**. An object can be ordinary data in one context yet **query language** in another.

| Representation | JSON Type | When Used as the Email Value in a MongoDB Filter |
| --- | --- | --- |
| `"alice@example.test"` | String | Compares against the literal string. |
| `"$ne"` | String | Compares against a string with content `$ne`; not an operator. |
| `{"$ne": null}` | Object | Can be interpreted as email not equal to null. |
| `{"$in": ["a", "b"]}` | Object | Can be interpreted as set-membership condition. |
| `["alice@example.test"]` | Array | Wrong type if the contract expects only a string. |
| `null` | Null | Distinct from string and carries query semantics requiring explicit handling. |

**Do not defend against NoSQL injection by banning all `$` characters inside string values.** A username or note may legitimately contain that character. Control **type**, **structural position**, and **semantics at the sink**.

## 3. Core Example: An Object Replaces a String

Suppose an account-lookup API accepts the body:

~~~json
{
  "email": "alice@example.test"
}
~~~

An implementation lacking type checking:

~~~javascript
// UNSAFE: email type is not verified.
app.post("/lookup", async (req, res) => {
  const user = await db.collection("users").findOne({
    email: req.body.email
  });
  res.json({ found: Boolean(user) });
});
~~~

If the JSON parser turns `req.body.email` into an object:

~~~json
{
  "email": {
    "$ne": null
  }
}
~~~

then the driver can shift the condition from **comparing email to a string** to **comparing not-equal to null**. If the query or downstream logic lacks proper permission constraints, the result set or selected record may diverge from intent. This is an **illustrative mechanism on MongoDB**, not a claim that every NoSQL driver or ODM behaves identically.

### 3.1. Broken Boundary

~~~mermaid
flowchart TD
    A["HTTP JSON: email expected as string"] --> B["Parser creates JavaScript value"]
    B --> C{"Schema validated?"}
    C -->|"No"| D["Raw object passed into MongoDB filter"]
    D --> E["MongoDB interprets $ne / $in as operators"]
    E --> F["Query has semantics outside contract"]
    C -->|"Yes: email must be string"| G["Reject object or array"]
    G --> H["Server builds fixed filter"]
    H --> I["Email remains solely a data value"]
~~~

The JSON parser is doing its job properly; the bug lies in the **application letting an untrusted source decide the query operator shape**.

### 3.2. Fixing with Type Validation and a Fixed Filter

~~~javascript
app.post("/lookup", async (req, res) => {
  const email = req.body?.email;

  if (typeof email !== "string" ||
      email.length < 1 ||
      email.length > 254) {
    return res.status(400).json({ error: "Invalid email" });
  }

  // $eq operator is decided by the server.
  const user = await db.collection("users").findOne({
    email: { $eq: email }
  });

  return res.json({ found: Boolean(user) });
});
~~~

A string containing `$` or quotes stays in the role of data if allowed by contract. An object with key `$ne` is rejected for type mismatch. Using `{ email: email }` is also appropriate after **verifying `email` is a string**. Wrapping in `$eq` clarifies intent, though it does not replace validation.

## 4. Data Paths: Body, Query String, and Parsers

Operator injection can arrive through JSON bodies, query strings, forms, GraphQL variables, WebSocket messages, events, or imported files.

Query string example:

~~~text
email[$ne]=x
~~~

Depending on the configured **query-string parser**, the input may remain a literal string key `"email[$ne]"` or become a nested object containing the key `$ne`. **Not every framework parses brackets into objects**; verify the exact middleware and version in use.

Therefore, you should:

1. Define the media types and parsers for each endpoint.
2. Define schemas **post-parse**, without relying on the type the UI client intends to send.
3. Reject objects/arrays in fields requiring scalars.
4. Never decode or re-parse repeatedly unless the contract declares nested encoding layers.
5. Control duplicate keys, nesting depth, array length, and undeclared fields.

**Frontend validation is insufficient** because other HTTP clients can send requests without executing client-side JavaScript validation.

## 5. Operators That Can Alter Semantics

Operator impact depends on position: filter, aggregation expression, update document, or pipeline.

| Operator or Structure | Illustrative Meaning | Risk If Controlled by Client Outside Contract |
| --- | --- | --- |
| `$ne` | Not equal to a value | Replaces exact match with inequality condition. |
| `$gt`, `$gte`, `$lt`, `$lte` | Range comparisons | Turns exact match into range comparison. |
| `$in`, `$nin` | Set membership or exclusion | Broadens or changes the matched record set. |
| `$or`, `$and`, `$nor` | Logical combination of conditions | Alters top-level filter logic if raw queries are accepted. |
| `$regex`, `$options` | Regular expression matching | Broadens semantics or causes resource load. |
| `$exists` | Checks whether a field exists | Replaces content check with presence check. |
| `$expr` | Allows aggregation expressions in filters | Creates complex expressions beyond expected feature. |
| `$where` | Server-side JavaScript in supported versions/configs | Never let clients control executed code or expressions. |
| `$set`, `$unset`, `$inc` | Update operators | Modifies fields or update actions outside contract. |

**Operators are not inherently bad.** MongoDB uses them legitimately every day. The bug is **granting clients authority to pick operators or fields the API does not allow**.

For example, when an application offers a minimum-age filter, server code creates `$gte` while the client supplies only a valid age number:

~~~javascript
function buildAgeFilter(minAge) {
  if (!Number.isInteger(minAge) || minAge < 0 || minAge > 120) {
    throw new Error("Invalid minAge");
  }
  return { age: { $gte: minAge } };
}
~~~

## 6. Do Not Pass Raw Filters or Entire Request Bodies to the Database

Anti-pattern:

~~~javascript
// UNSAFE: client controls the entire query filter.
const records = await db.collection("orders")
  .find(req.body.filter)
  .toArray();
~~~

If the API only needs `status` and `createdAfter`, construct the filter from those fields:

~~~javascript
function parseSearchRequest(body) {
  if (body === null ||
      typeof body !== "object" ||
      Array.isArray(body)) {
    throw new Error("Invalid request");
  }

  const { status, createdAfter } = body;
  if (!["NEW", "PAID", "SHIPPED"].includes(status)) {
    throw new Error("Unsupported status");
  }

  let fromDate = null;
  if (createdAfter !== undefined) {
    if (typeof createdAfter !== "string") {
      throw new Error("Invalid createdAfter");
    }
    fromDate = new Date(createdAfter);
    if (!Number.isFinite(fromDate.getTime())) {
      throw new Error("Invalid date");
    }
  }
  return { status, fromDate };
}

const { status, fromDate } = parseSearchRequest(req.body);
const filter = {
  tenantId: authenticatedTenantId,
  status: { $eq: status }
};
if (fromDate !== null) {
  filter.createdAt = { $gte: fromDate };
}
const orders = await db.collection("orders")
  .find(filter, { projection: { _id: 1, status: 1, createdAt: 1 } })
  .limit(100)
  .toArray();
~~~

In production systems, enforce strict validation for **date formats**, extra fields, time ranges, pagination, and read permissions. `Object.assign({}, req.body.filter)` or spread syntax **is not a sanitizer**; it merely copies untrusted structure.

### 6.1. Dynamic Filters Permitted Through a Small DSL

Instead of accepting arbitrary MongoDB syntax, define a filter contract:

~~~json
{
  "field": "price",
  "operator": "gte",
  "value": 100
}
~~~

Map fields and operators from server-defined allowlists:

~~~javascript
const allowedFields = new Set(["price", "quantity"]);
const allowedOperators = new Map([
  ["eq", "$eq"],
  ["gte", "$gte"],
  ["lte", "$lte"]
]);

function buildNumericFilter(input) {
  if (!input || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new Error("Invalid filter");
  }

  const field = input.field;
  const op = allowedOperators.get(input.operator);
  const value = input.value;

  if (!allowedFields.has(field) || op === undefined) {
    throw new Error("Unsupported filter");
  }
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new Error("Invalid numeric value");
  }
  return { [field]: { [op]: value } };
}
~~~

Operators can be restricted **per individual field**. The `price` field may allow range comparisons, whereas `quantity` permits only equality. Ensure nested client filters cannot drop top-level tenant conditions.

## 7. MongoDB Node.js Driver: Filtering and Updating

The driver accepts JavaScript objects as **query structure**; it does not know the business API expects an email string unless code verifies it.

### 7.1. Looking Up an Account by Email

~~~javascript
async function getProfileByEmail(collection, email, tenantId) {
  if (typeof email !== "string" ||
      email.length < 1 ||
      email.length > 254) {
    throw new Error("Invalid email");
  }
  if (typeof tenantId !== "string" || tenantId.length < 1) {
    throw new Error("Invalid tenant context");
  }

  return collection.findOne(
    {
      tenantId: { $eq: tenantId },
      email: { $eq: email }
    },
    {
      projection: {
        _id: 1,
        email: 1,
        displayName: 1
      }
    }
  );
}
~~~

`tenantId` must come from a server-side authenticated context. A narrow projection reduces unnecessary data returned, though it does not replace field-level authorization.

### 7.2. Updating: The Server Owns the Operator

~~~javascript
// UNSAFE: update object comes directly from the client.
await profiles.updateOne(
  { _id: requestedId },
  req.body.update
);
~~~

A better design:

~~~javascript
async function renameProfile(profiles, profileId, tenantId, body) {
  if (!body || typeof body !== "object" ||
      Array.isArray(body)) {
    throw new Error("Invalid body");
  }

  const name = body.displayName;
  if (typeof name !== "string" ||
      name.length < 1 ||
      name.length > 100) {
    throw new Error("Invalid displayName");
  }

  const result = await profiles.updateOne(
    { _id: profileId, tenantId },
    { $set: { displayName: name } }
  );
  return result.matchedCount === 1;
}
~~~

`$set` and the `displayName` field are decided by server code; the client can only choose a valid display name. If an API copies the whole body into `$set`, the client may modify `role`, `ownerId`, or `isAdmin`: that can also constitute **mass assignment** or **broken access control**. Distinguish these bugs rather than lumping every improper update under operator injection.

## 8. Mongoose/ODM: Schemas and `sanitizeFilter` Have Limits

Mongoose provides schemas, casting, validators, and query-filter handling options. Behavior depends on version and configuration; do not assume every version blocks objects containing operators automatically.

~~~javascript
async function findUserByEmail(UserModel, rawEmail, tenantId) {
  if (typeof rawEmail !== "string" ||
      rawEmail.length < 1 ||
      rawEmail.length > 254) {
    throw new Error("Invalid email");
  }

  return UserModel.findOne({
    tenantId,
    email: { $eq: rawEmail }
  }).select("_id email displayName");
}
~~~

Points to keep in mind:

- **Schema casting** can coerce inputs; do not treat casting as proof that a JSON body conforms to contract. Validate scalars, objects, and arrays at the API boundary.
- Mongoose includes **`sanitizeFilter`** in supporting versions to mitigate certain selector injection cases. Consult the documentation for your actual version and configuration; it **does not replace type validation or authorization**.
- **`strictQuery`** governs how fields absent from the schema are handled, **not general operator-injection protection**; its default can vary across versions.
- Aggregation pipelines and updates use distinct APIs/semantics; filter sanitization does not necessarily cover all of them.
- Fields using `Mixed` or free-form objects require their own controlled schema if they will be used in queries.

ODMs help reduce certain bugs, but responsibility for deciding **who controls query structure and who may view/edit data** remains with the application.

## 9. Python/PyMongo: Type-Check Before Building Filter Dicts

When parsing JSON in Python, objects typically become `dict` and arrays become `list`. Anti-pattern:

~~~python
# UNSAFE: client supplies the entire filter.
raw_filter = request.get_json()["filter"]
user = db.users.find_one(raw_filter)
~~~

Simple solution for a string field:

~~~python
def find_user_by_email(users, payload, tenant_id):
    if type(payload) is not dict:
        raise ValueError("Expected JSON object")

    email = payload.get("email")
    if type(email) is not str or not (1 <= len(email) <= 254):
        raise ValueError("Invalid email")

    # tenant_id comes from a server-verified session/token.
    return users.find_one(
        {"tenant_id": tenant_id, "email": {"$eq": email}},
        {"_id": 1, "email": 1, "display_name": 1}
    )
~~~

You do not need to forbid `$` characters inside strings; you must block objects like `{"$ne": None}` in fields expecting only strings. For larger applications, use JSON Schema/Pydantic/Marshmallow or an equivalent validator with explicit configuration for coercion and unknown fields.

### 9.1. For Numbers and Lists, Check Exact Types

~~~python
def parse_page_size(payload):
    value = payload.get("limit", 20)
    # bool is a subclass of int in Python.
    if type(value) is not int or not (1 <= value <= 100):
        raise ValueError("Invalid limit")
    return value
~~~

With `$in`, the server must own the operator; the client provides only a **list of values** bounded by type, length, and element rules. Empty lists need explicit semantics. Never accept raw operator objects in place of ordinary lists.

## 10. `$regex`: Altered Semantics and Resource Exhaustion

A search field may intentionally support regex. Yet you must distinguish:

1. **Operator injection:** the client sends `{"$regex": "..."}` in a field meant to take only an exact-match string.
2. **Regex pattern semantics:** the application accepts a string but treats it as a regex pattern, allowing metacharacters to alter search meaning.
3. **Resource exhaustion:** complex patterns or queries unable to use suitable indexes cause high CPU/IO load.

If an API only requires searching names by literal text, avoid passing that string directly as a regex:

~~~javascript
// RISKY when the contract specifies literal substring search.
const result = await products.find({
  name: { $regex: req.body.keyword }
}).toArray();
~~~

The best solution may be **exact match `$eq`**, full-text search, or an appropriate search engine. If substring search via regex is necessary, escape **regex special characters** and bound length:

~~~javascript
function escapeRegExp(value) {
  const meta = new Set([
    "\\", ".", "*", "+", "?", "^", "$",
    "{", "}", "(", ")", "|", "[", "]"
  ]);
  return [...value].map(ch => meta.has(ch) ? "\\" + ch : ch).join("");
}

function buildLiteralContainsFilter(keyword) {
  if (typeof keyword !== "string" ||
      keyword.length < 1 ||
      keyword.length > 80) {
    throw new Error("Invalid keyword");
  }

  return {
    name: {
      $regex: escapeRegExp(keyword),
      $options: "i"
    }
  };
}
~~~

The escape function above ensures metacharacters are interpreted as literals inside a regex pattern. However, **substring search may not use indexes efficiently**, so cap result counts, enforce timeouts/monitoring, and choose suitable indexes. If business requirements truly allow clients to supply regex expressions, define a different contract with strict syntax and cost bounds.

**Note:** Regex pattern injection differs from JSON operator injection at the object layer: both must be addressed, but their defenses differ.

## 11. `$where`, `$expr`, and Expressive Operators

Some MongoDB setups permit expressions more complex than value comparisons. `$expr` enables aggregation expressions inside query filters; `$where` involves server-side JavaScript in supported versions and configurations. Do not accept such expressions verbatim from clients when an API serves only a bounded business operation.

~~~json
{
  "filter": {
    "$expr": {
      "$gt": ["$total", 100]
    }
  }
}
~~~

This is a valid query shape **if defined by the server**, yet letting clients pick `$expr`, field paths, expressions, and operators freely can exceed granted search capabilities. Never let clients supply JavaScript expressions to `$where` or database-side code-execution APIs.

Better options:

- Use a bounded DSL with a schema mapping fields and operators to permitted structures.
- Enforce field, resource, and tenant permissions.
- Bound depth, condition count, element counts, and query size.
- Avoid or disable server-side JavaScript execution if the system does not need it and the DBMS offers that option.
- Use least-privilege database permissions, time/resource limits, and monitoring for expensive queries.

Do not assume "using `$expr`" is itself a vulnerability: **the flaw depends on who controls the expression structure**.

## 12. Aggregation Pipelines and Dynamic Updates Are Distinct Sinks

NoSQL injection does not appear only in `find`/`findOne`. Many APIs accept an **array of pipeline stages** or an **update document**. Accepting raw client content lets clients define how the database processes data.

### 12.1. Aggregation Pipelines

~~~javascript
// UNSAFE: client defines the aggregation stages.
const result = await collection
  .aggregate(req.body.pipeline)
  .toArray();
~~~

Pipelines can contain `$match`, `$group`, `$project`, `$lookup`, and other stages depending on DBMS and permissions. Do not let clients pick joined collections, output fields, or stages with side effects.

Replace with a fixed pipeline:

~~~javascript
async function countOrdersByStatus(orders, tenantId, status) {
  if (!["NEW", "PAID", "SHIPPED"].includes(status)) {
    throw new Error("Invalid status");
  }

  return orders.aggregate([
    {
      $match: {
        tenantId: { $eq: tenantId },
        status: { $eq: status }
      }
    },
    {
      $group: {
        _id: "$status",
        count: { $sum: 1 }
      }
    }
  ]).toArray();
}
~~~

The server controls stages, operators, and group keys. The client supplies only `status` from a valid enum. Large aggregations should also enforce dedicated authorization, result limits, and resource limits.

### 12.2. Update Operators, Fields, and Update Pipelines

~~~javascript
// UNSAFE when request body can contain arbitrary update operators.
await users.updateOne(
  { _id: requestedId },
  req.body
);

// BETTER: server decides the operator and field to update.
await users.updateOne(
  { _id: requestedId, tenantId: authenticatedTenantId },
  { $set: { displayName: validatedDisplayName } }
);
~~~

Distinguish clearly:

- **Operator injection:** client controls update structure or operations.
- **Mass assignment:** client modifies unauthorized fields such as `isAdmin` or `ownerId`.
- **Broken authorization:** client affects a document outside their permissions.

These issues can occur together yet must be reviewed and fixed individually. Do not assume filter sanitization automatically covers update objects or update pipelines.

## 13. Tenant Protection: Do Not Let Raw Filters Overwrite Permission Predicates

A bug when combining filters:

~~~javascript
const filter = {
  tenantId: authenticatedTenantId,
  ...req.body.filter
};
~~~

If the raw filter has a `tenantId` key, the trailing spread can **overwrite the server-determined tenant value**. Controlling query shape is therefore directly tied to cross-tenant data protection.

A better approach is taking only permitted values and building the filter on the server:

~~~javascript
const status = req.body?.status;

if (!["NEW", "PAID"].includes(status)) {
  throw new Error("Invalid status");
}

const filter = {
  tenantId: { $eq: authenticatedTenantId },
  status: { $eq: status }
};
~~~

For APIs with complex filters, server-built expressions can be combined with `$and` and `$or`, while verifying **every branch** preserves tenant scope. Wrapping a client's raw filter inside `$and` does not make that filter safe: it can still select sensitive fields, make the query expensive, or express out-of-scope conditions.

### 13.1. Operator Injection Is Not Identical to IDOR/BOLA

The following query may have **zero operator injection**, yet still read someone else's data if permission predicates are missing:

~~~javascript
const doc = await documents.findOne({ _id: requestedId });
~~~

This can be **broken object-level authorization**. Conversely, a query with a tenant filter can still suffer operator injection on another field if the client controls an object selector. Both **query-shape control** and **authorization** must coexist.

## 14. Defense in Depth for JSON Operator Injection

| Layer | What Does It Protect Against? | What Can It Not Replace? |
| --- | --- | --- |
| Strict JSON parser | Turns raw bytes into typed values; enforces size/depth limits. | Does not know which operators business logic permits. |
| Schema/type validation | Rejects objects instead of strings; bounds enums/lists and extra fields. | Does not enforce access permissions on its own. |
| Server-controlled query builder | Keeps fields/operators/pipeline stages within allowed set. | A valid query can still target the wrong tenant. |
| ODM/driver configuration | Version-specific sanitization/casting and safe API usage. | Does not guarantee all query paths and permissions are right. |
| Authorization | Verifies actor, tenant, target, field, and action. | Does not make raw client selectors safe. |
| Least privilege | Reduces read/write blast radius on the database account. | Does not prevent leakage within granted privileges. |
| Rate/size/time limits | Mitigates expensive regex/aggregation/payload impact. | Does not fix the root cause of operator injection. |
| Audit/monitoring | Detects anomalous queries/updates and aids investigation. | Does not replace defenses at the sink. |

### 14.1. Schema Validation Beats Generic Blacklists

Some applications walk JSON and delete every key starting with `$`. While this can reduce risk in narrow cases, it is **not a complete solution**: it easily breaks legitimate data objects, can miss alternative processing paths, and does not enforce field-level permissions.

If a feature requires only an email string:

1. Parse JSON per media type with resource limits.
2. Confirm the body is an object and validate its schema.
3. Require `email` to be a string, not an object/array.
4. Handle extra fields according to an explicit policy.
5. Construct a fixed filter instead of copying raw input into a query object.
6. Execute under the authenticated actor/tenant context.

When accepting business objects, define schemas for **each nested field**, instead of globally banning `$` characters across all data.

### 14.2. Canonicalization Does Not Replace Query-Shape Validation

String trimming, Unicode normalization, and URL decoding make sense only when specified by contract. They **do not turn an object containing query operators into a string**. Align proxies, frameworks, and parsers, and validate the **actual parsed value that reaches the sink**.

## 15. JSON Schema and Boundary Validators

A simple schema for an email-lookup API:

~~~json
{
  "type": "object",
  "properties": {
    "email": {
      "type": "string",
      "minLength": 1,
      "maxLength": 254
    }
  },
  "required": ["email"],
  "additionalProperties": false
}
~~~

This schema rejects `{"email":{"$ne":null}}` because `email` is not a string, provided the validator enforces it as configured. It also rejects arrays and undeclared fields. It **does not fully validate email address syntax** and does not decide whether the caller is authorized to look up the user.

Check your validator's options carefully:

- Is automatic **type coercion** enabled?
- Does it **remove unknown fields** instead of rejecting them?
- How are root-level `null` or array values handled?
- Is `additionalProperties: false` actually enforced?
- Are integer types and length limits interpreted identically across layers?

Calling a misconfigured validator is not reliable protection.

### 15.1. Duplicate Keys and Parser Differentials

Clarify these behaviors explicitly:

- If JSON has **duplicate keys**, does the parser take the first, take the last, or throw an error?
- Do proxies, services, and consumers parse consistently?
- What are the limits on nested object depth, array item count, and total request size?
- Is any step re-parsing a string as a JSON object outside the declared contract?
- Are undeclared fields rejected or ignored, and could ignoring them alter authorization decisions?

These controls address **parser mismatches and resource exhaustion**. The root cause of operator injection remains **passing untrusted object structures into a query language**.

## 16. Testing JSON Operator Injection

Test in authorized environments using synthetic data. Evaluate both the **final filter sent to the driver** and the **actual data accessed or modified**.

| Test Case | Input or Scenario | Desired Outcome |
| --- | --- | --- |
| Valid email string | `{"email":"alice@example.test"}` | Matches exact value and preserves permissions. |
| String containing `$ne` | `{"email":"$ne"}` | Treated as a literal string, not an operator. |
| Email as object | `{"email":{"$ne":null}}` | Rejected for invalid type before DB call. |
| Email as array | `{"email":["alice@example.test"]}` | Rejected for type mismatch. |
| Raw filter | `{"filter":{"$or":[]}}` | Rejected when disallowed by contract. |
| Nested query-string | `email[$ne]=x` | Parser/schema handles consistently; never reaches DB as selector. |
| Unknown field or self-declared tenant | Body contains `role`, `tenantId` | Does not override authenticated context. |
| Regex keyword | String with metacharacters | Literal or regex semantics per contract, with resource bounds. |
| Arbitrary sort/projection | Client chooses sensitive field | Only authorized properties permitted. |
| Update object | Body contains `$set`/`$inc` | Server builds update; unauthorized fields stay untouched. |
| Cross-tenant access | User A targets resource B | Cannot read or modify B without authorization. |
| Stored/second-order data | Object/string passes through DB, queue, log | Subsequent sink still validates types and query shape. |
| Duplicate JSON key | Two duplicate email fields | Consistent parser policy; cannot bypass schema. |
| Oversized body | Long array, deep object, heavy regex | Bounded/controlled failure with no side effects. |

### 16.1. Unit Test Observing the Actual Filter

~~~javascript
const calls = [];
const fakeUsers = {
  async findOne(filter) {
    calls.push(filter);
    return null;
  }
};

async function safeFindUser(email, tenantId) {
  if (typeof email !== "string") {
    throw new TypeError("Email must be a string");
  }

  return fakeUsers.findOne({
    tenantId: { $eq: tenantId },
    email: { $eq: email }
  });
}

async function runChecks() {
  await safeFindUser("a@example.test", "tenant-a");

  if (calls.length !== 1 ||
      calls[0].email.$eq !== "a@example.test") {
    throw new Error("Wrong safe query");
  }

  try {
    await safeFindUser({ $ne: null }, "tenant-a");
    throw new Error("Object input must be rejected");
  } catch (err) {
    if (!(err instanceof TypeError)) throw err;
  }

  if (calls.length !== 1) {
    throw new Error("Database called for invalid input");
  }
}
~~~

This is an **illustrative unit test**; in a real suite, invoke `runChecks()` or use an appropriate assertion framework. Mock tests do not replace integration tests against the deployed MongoDB/ODM version.

### 16.2. Integration Tests Measuring Side Effects

~~~text
Arrange:
  - Create tenants A and B, each with separate accounts.
  - Create a valid string value containing "$" and quotes.
Act:
  - Look up using a schema-valid email string.
  - Send an email object with key "$ne" and an email array.
  - Attempt to read/modify tenant B's resource under user A's session.
Assert:
  - Valid string is matched literally.
  - Type-mismatched object/array is rejected before hitting the database.
  - No unauthorized reads or writes occur on tenant B's data.
  - Audit logs and database state reflect only valid operations.
~~~

An HTTP 400/403 does not prove no change occurred if the DB was written before returning the error. Verify **post-request state**, permission scope, and invoked code paths.

## 17. Login and Account Lookup Scenarios

Some legacy systems build login filters directly from JSON bodies. If email/password are expected to be strings yet receive operator objects, query meaning can change. However, **do not claim that a simple object automatically bypasses every login system**: impact also depends on password verification logic, sessions, and the ODM.

Better design:

1. Require email/password to be strings with resource limits.
2. Find the account using a fixed filter with type-checked values.
3. Verify the password server-side using a proper hashing algorithm, never substituting a raw query object for password hashing.
4. Issue a session/token only after all authentication checks succeed.
5. Apply rate limits and auditing without leaking sensitive data in errors.

A `findOne` query with a broadened selector can fetch an unintended document; therefore combine **operator-injection prevention with independent authentication and authorization flows**.

## 18. Code Review, Detection, and Remediation

### 18.1. Signals to Look For

- `find(req.body)` or `findOne(req.body.filter)`.
- `aggregate(req.body.pipeline)`, raw update documents, or client-supplied update pipelines.
- Object spread/`Object.assign` merging raw client fields into a filter that already contains a tenant predicate.
- Fields expected to be scalars without a type check before reaching the driver.
- Using `Mixed` or arbitrary objects/arrays when not required by business logic.
- Choosing fields, dotted paths, operators, sorts, or projections from raw input.
- Passing the entire body into `$set` and accepting sensitive fields.
- `$regex` or `$expr` receiving unbounded user data.
- Parsers/middleware across endpoints with inconsistent nested-object configurations.
- Workers reusing data stored in DB/queues/logs as query objects without validation.

With ODMs, inspect the actual code paths, configuration, and version rather than inferring safety from the name of a sanitization feature.

### 18.2. When a Vulnerability Is Found

1. Identify the endpoint, source, parser, sink, and final query.
2. Assess read/write impact, database account privileges, and affected data scope.
3. Fix the root cause with **typed schemas and server-owned query shapes**, not merely a blacklist of a few operators.
4. Review tenant/field/action authorization, updates, and aggregations.
5. Add regression tests for operator objects, arrays, nested queries, cross-tenant access, and stored data.
6. Check audit trails, altered records, anomalous queries, and reconciliation needs.
7. Ensure errors do not disclose internal database information.

Temporary gateway filtering can help reduce immediate risk, yet **does not replace fixing the query-construction code**.

## 19. Common Misconceptions

**"NoSQL has no SQL, so injection is impossible."** NoSQL still has query languages and interpreters. Injection sits at the data–syntax boundary, regardless of the name SQL.

**"Escaping single quotes is enough."** JSON operator injection typically exploits **object keys and types**, needing no SQL quotes.

**"Blocking all `$` characters makes it safe."** A `$` inside a string is data. Check **types, positions, and operator authorization**.

**"Having a Mongoose schema makes us immune."** Schemas/casting reduce bugs, but you still must verify config, version, query/filter/update/aggregate APIs, and authorization.

**"Using `$eq` means we can trust the whole body."** `$eq` helps only when the value is properly typed and no other path accepts raw objects or pipelines.

**"An object with no keys starting with `$` is always safe."** Fields can still be sensitive, dotted paths and nested structures require policy, and raw objects can still overwrite permission predicates.

**"Because an `options` field is validly an object, any object is fine."** Business objects need dedicated nested schemas. They must not be treated as arbitrary MongoDB query objects.

**"Operator injection encompasses all authorization bugs."** A query can be free of operator injection yet still read documents outside the tenant; independent authorization is required.

**"A regex passed as data cannot cause DoS."** Patterns carry semantics and execution costs, requiring limits and suitable search designs.

**"Data read from the database is a trusted source."** Stored data may still be client-controlled and must be handled safely at each new sink.

## 20. Pre-Merge Checklist

1. **Source:** Is JSON accepted from HTTP, query strings, events, files, queues, or DB?
2. **Parser:** How are nested objects, duplicate keys, size/depth limits, and encodings handled?
3. **Schema:** Are scalars genuinely scalars, rejecting out-of-contract objects/arrays?
4. **Extra fields:** Is there a consistent reject/ignore policy?
5. **Filter:** Does the server construct filters rather than passing raw objects?
6. **Operators:** Are field and operator names chosen from a bounded allowlist?
7. **Complex queries:** Are `$regex`, `$expr`, `$or`, and pipelines checked for permissions and resource limits?
8. **Updates:** Are update operators and fields server-controlled, preventing mass assignment?
9. **Authorization:** Are actor, tenant, target, field, and action verified at a trusted boundary?
10. **Driver/ODM:** Have version-specific settings and raw API paths been audited?
11. **Least privilege:** Does the DB account have only needed rights, separating read/write roles where appropriate?
12. **Second-order:** Can data from DB/queues/logs be interpreted as query objects in workers?
13. **Tests:** Do tests cover operator objects, arrays, nested fields, cross-tenant access, and actual side effects?
14. **Monitoring:** Is auditing/monitoring in place without logging secrets or rendering logs unsafely?

## 21. Review Questions

**Question 1.** Why can `{"email":{"$ne":null}}` be dangerous if the API expects only an email string?

**Answer:** Because `email` becomes an object containing a query operator, which can replace an exact match with a different condition when MongoDB interprets the filter. Reject object types and construct the query shape on the server.

**Question 2.** Does the string `"$ne"` cause operator injection on its own?

**Answer:** No. It is a literal string. Risk appears only when an object structure with key `$ne` enters a slot MongoDB interprets as a query operator.

**Question 3.** Should an API accept raw `{"filter":{"$or":[...]}}` from clients for flexibility?

**Answer:** Not for typical business APIs. Define a small schema/DSL, allowlist fields and operators, map them on the server, and enforce permissions.

**Question 4.** If Mongoose supports `sanitizeFilter`, do we still need to verify `email` is a string and enforce tenant scope?

**Answer:** Yes. Sanitization has version/API limits and does not replace type validation or authorization.

**Question 5.** Why can passing raw `req.body` into `updateOne` cause multiple bug classes?

**Answer:** Clients may control update operators, modified fields, and targeted resources. That can combine operator injection, mass assignment, and broken access control; use DTOs, field allowlists, and server-side authorization.

**Question 6.** The server fixes `$regex`, while the client supplies the pattern. Is there still risk?

**Answer:** Risks around search semantics and resource exhaustion can remain. Explicitly choose literal vs. regex search, escape for the exact context, cap size/cost, and use appropriate search indexes.

## 22. Key Takeaways

**JSON operator injection occurs when objects from untrusted sources are granted the role of constructing NoSQL syntax.** MongoDB uses operators like `$ne`, `$in`, `$or`, `$regex`, or `$expr` in specific contexts; the `$` character inside a string is not injection itself. The root cause is an application **failing to preserve the boundary between data and query structure**.

Primary defenses are **post-parse type/schema validation, server-controlled construction of filters/updates/aggregations, field/operator allowlists, and actor/tenant/target authorization**. Combine resource limits, least privilege, monitoring, and tests for both direct and second-order injection across the entire data lifecycle. The same mindset applies broadly to injection: every interpreter must receive data through a context-appropriate API, never letting low-trust sources dictate execution syntax.
