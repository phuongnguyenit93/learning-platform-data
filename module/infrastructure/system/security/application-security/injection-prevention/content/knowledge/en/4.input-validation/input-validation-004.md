# Type validation: checking data types at trust boundaries

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why client-declared data types do not automatically become trusted data types on the backend.
2. Distinguish **type validation** from format checks, value ranges, business rules, authentication, and authorization.
3. Design clear data type contracts for JSON bodies, query parameters, path parameters, headers, forms, and messages received from external systems.
4. Identify implicit type coercion bugs, `null` values, unintended objects/arrays, unsafe numbers, and ways data alters query structures.
5. Apply type checks before data is passed into SQL/NoSQL, commands, LDAP/XPath, templates, HTML, or AI systems.
6. Build test suites proving the server rejects inappropriate data types, even when requests bypass the application UI.

## 1. What is type validation?

**Type validation** is the step of verifying whether received data belongs to the **data type permitted by the input contract**. For example, an order creation endpoint might require:

- `productId`: product identifier string.
- `quantity`: integer within the allowed range.
- `giftWrap`: boolean (`true` or `false`), optional.
- `note`: optional text string with a length limit.

A type-valid request looks like:

```json
{
  "productId": "sku-42",
  "quantity": 2,
  "giftWrap": false,
  "note": "Deliver during business hours"
}
```

The following variants represent **wrong types**, even though some appear "readable" to humans:

```json
{
  "productId": 42,
  "quantity": "2",
  "giftWrap": "false",
  "note": ["Deliver early"]
}
```

A more severe case is when a client sends an **object** where the server expects a string:

```json
{
  "username": { "$ne": null }
}
```

If the backend passes `username` verbatim into a MongoDB query builder, the object can be interpreted as a **query operator**. Thus, a type validation gap can open a path for **NoSQL operator injection**. Checking `typeof username === "string"` at the boundary eliminates this specific attack vector, though query structure and access permissions must still be checked in subsequent steps.

Key point: **data coming from clients, partner APIs, event queues, or imported files is all unverified input**. TypeScript, variable types in mobile apps, numeric-only form inputs, or JSON shown in API documentation do not replace checks where the backend ingests data.

## 2. Type, structure, value, and context are distinct check layers

| Check layer | Question | Example |
| --- | --- | --- |
| **Type validation** | Is this truly the expected type? | `quantity` must be an integer, not a string or object |
| **Shape/schema validation** | Does the object have the right fields, lists, and element types? | `items` must be an array of objects with `productId` and `quantity` |
| **Format validation** | Does the string match the specified representation? | `orderId` in UUID format; `date` per specified ISO 8601 |
| **Range/length validation** | Is the value within limits? | `1 <= quantity <= 100`; `note` at most 500 characters |
| **Semantic/business validation** | Is the value valid in current business logic? | Product is active, in stock, promo code has not expired |
| **Authentication/authorization** | Who is calling and do they have permission? | User may only view their own orders |
| **Sink-specific protection** | Could data be interpreted as syntax/commands when used? | Parameterized queries; output encoding; non-shell process invocation |

A string `"SELECT ..."` is completely **valid as a string type**. It only becomes injection if placed in a context that allows interpretation as SQL syntax. Therefore, type validation is an important defense layer, **not a complete solution against all forms of injection**.

Similarly, an identifier `"123"` may have the right type and format yet still reference another user's data. Type validation does not prove the caller has permission to access that object.

## 3. Start with type contracts at every input

### 3.1. JSON bodies preserve JSON value types

JSON distinguishes `string`, `number`, `boolean`, `null`, `array`, and `object`. When a standard JSON parser produces values in code, the server must verify **each exact type** and its inner structure.

Several subtle details often cause confusion:

- `null` differs from an omitted field: `{"note":null}` and `{}` are not equivalent if the contract disallows `null`.
- `[]` is an array; `{}` is an object. Neither can substitute for a string or boolean.
- A JSON number does not guarantee it is a **safe integer** in the programming language or precise enough to represent monetary amounts.
- An object may contain undeclared fields, deeply nested fields, or special field names like `__proto__`; handling it carelessly can introduce additional risks.
- Different parsers may handle **duplicate JSON keys** differently. If upstream and downstream disagree, reject ambiguous input at parse time or use a consistent parser/policy.

### 3.2. Query, path, and most HTTP header values start as strings

Example:

```http
GET /orders/42?page=2&active=false HTTP/1.1
Host: api.example.com
X-Limit: 20
```

At the HTTP level, `42`, `2`, `false`, and `20` are not automatically integers or booleans. Frameworks can parse queries differently—for example, allowing a key to appear multiple times or creating arrays/objects depending on configuration. The backend must enforce explicit rules for each field:

1. Require exactly **one string value** if the contract specifies a single value.
2. Validate the input representation before converting types, such as decimal digits only if a positive integer is desired.
3. Convert types using an explicit API, then validate bounds and precision.
4. Define behavior when a field is absent, empty, or repeated multiple times.

JavaScript example extracting a page number from a query string by accepting a positive decimal string:

```js
function parsePage(raw) {
  if (typeof raw !== "string" || !/^[1-9][0-9]{0,5}$/.test(raw)) {
    throw new Error("page must be a positive decimal integer");
  }

  const page = Number(raw);
  if (!Number.isSafeInteger(page) || page > 10000) {
    throw new Error("page out of bounds");
  }
  return page;
}
```

Under this contract, `"2"` is allowed at the **query string layer** because a defined parsing step exists; whereas `"2"` in a JSON body requiring a number type must be rejected if the JSON contract is strict. What matters is **defining type conversion rules upfront**, rather than letting the runtime perform implicit coercion in comparisons or conditionals.

### 3.3. Forms, multipart, CSV, XML, protobuf, and message queues

Other formats also need clear contracts. Traditional forms typically represent many fields as strings; multipart can carry files or text fields; CSV stores text data; XML has a parser-read structure; protobuf provides a wire-level schema, yet the application must still validate values and permissions. When receiving events from a message broker or partner API responses, do not assume data is inherently trusted just because the sender is internal.

For files and lists, check **element types, nesting depth, total item count, and size** to avoid parser overload or excessive resource allocation.

## 4. Common type validation pitfalls

### 4.1. Implicit type coercion breaks the contract

```js
// DO NOT use to validate JSON input:
if (req.body.isAdmin) {
  // "false" is a non-empty string, so this expression evaluates to true.
}

const quantity = parseInt(req.body.quantity, 10);
// parseInt("12abc", 10) returns 12; invalid input is still accepted.
```

If a field must be a boolean in JSON, accept only `true` or `false`. If a field must be an integer, check the number type and integer property before processing. Conversions like `Boolean(value)`, `Number(value)`, `parseInt(value)`, or loose equality `==` can change input meaning when not designed as an explicit contract.

```js
function isValidQuantity(value) {
  return Number.isSafeInteger(value) && value >= 1 && value <= 100;
}

function isValidGiftWrap(value) {
  return typeof value === "boolean";
}
```

In JavaScript, `typeof null === "object"` and `typeof [] === "object"`. When requiring a plain JSON object, explicitly exclude `null` and arrays:

```js
function isJsonRecord(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}
```

This helper is suitable for checking objects produced by a typical JSON parser. It is **not** intended to validate arbitrary in-memory JavaScript objects such as `Date`, `Map`, or class instances.

### 4.2. Integers, precision, and monetary amounts

In JavaScript, the `number` type uses IEEE 754 floating-point numbers. Too large an integer can be rounded during parsing. For numeric IDs, offsets, quantities, or monetary amounts:

- Use `Number.isSafeInteger` to verify integers are accurately representable in JS; also check business min/max bounds.
- For very large identifiers, keep them as **format-validated strings** and use `BigInt` or an appropriate integer type at the application/database layer, per system contract.
- For money, typically use the **smallest currency unit** as a bounded integer, or a decimal type with defined precision; do not use floating-point `number` for financial calculations requiring exact results.
- Standard JSON has no `NaN` or `Infinity` tokens, yet those values can still arise during runtime conversions or calculations. Check `Number.isFinite` if accepting floating-point numbers.

For example, `amountCents: 1999` is a number and a safe integer, yet **that is not enough** for the backend to trust that amount: product prices must be fetched or calculated from an authoritative server-side source.

### 4.3. Booleans, enums, and optional data

Representations like `"false"`, `0`, `"0"`, `""`, and `null` must not be automatically treated as boolean `false`. If a query API specifies `active=true|false`, parse those exact two strings. If a JSON field has a boolean type, do not parse strings.

```js
function parseBooleanQuery(value) {
  if (value === "true") return true;
  if (value === "false") return false;
  throw new Error("Value must be true or false");
}
```

For fields like `status`, `direction`, `sortBy`, or `reportType`, `string` is still too broad. Use a server-defined enum/allowlist:

```js
const directions = new Set(["asc", "desc"]);
if (typeof req.query.direction !== "string" ||
    !directions.has(req.query.direction)) {
  return res.status(400).json({ error: "Invalid direction" });
}
```

Optionally **omitting a field** differs from sending `null`. Clearly decide which fields may be absent, which may be `null`, and their default values. This prevents clients from turning `null` into a delete signal or accidentally bypassing checks.

## 5. Complete example: type validation before creating an order

Suppose the `POST /api/orders` endpoint receives a JSON object containing `productId`, `quantity`, `giftWrap`, and `note`. The backend must reject undeclared fields such as `ownerId`, `priceCents`, or `isAdmin`, derive identity from the authenticated session, and retrieve the price from the database.

Express and PostgreSQL example, simplified to focus on validation:

```js
import express from "express";

const app = express();
app.use(express.json({ limit: "32kb" }));

function isJsonRecord(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function validateCreateOrder(body) {
  if (!isJsonRecord(body)) {
    return { ok: false, field: "body" };
  }

  const allowedKeys = new Set(["productId", "quantity", "giftWrap", "note"]);
  if (Object.keys(body).some(key => !allowedKeys.has(key))) {
    return { ok: false, field: "body" };
  }

  if (
    typeof body.productId !== "string" ||
    !/^sku-[A-Za-z0-9]{1,24}$/.test(body.productId)
  ) {
    return { ok: false, field: "productId" };
  }

  if (
    !Number.isSafeInteger(body.quantity) ||
    body.quantity < 1 ||
    body.quantity > 100
  ) {
    return { ok: false, field: "quantity" };
  }

  const hasGiftWrap = Object.prototype.hasOwnProperty.call(body, "giftWrap");
  if (hasGiftWrap && typeof body.giftWrap !== "boolean") {
    return { ok: false, field: "giftWrap" };
  }

  const hasNote = Object.prototype.hasOwnProperty.call(body, "note");
  if (
    hasNote &&
    (typeof body.note !== "string" || [...body.note].length > 500)
  ) {
    return { ok: false, field: "note" };
  }

  return {
    ok: true,
    data: {
      productId: body.productId,
      quantity: body.quantity,
      giftWrap: hasGiftWrap ? body.giftWrap : false,
      note: hasNote ? body.note : ""
    }
  };
}

app.post("/api/orders", requireAuth, async (req, res, next) => {
  const parsed = validateCreateOrder(req.body);
  if (!parsed.ok) {
    return res.status(400).json({
      code: "INVALID_INPUT",
      field: parsed.field
    });
  }

  try {
    const { productId, quantity, giftWrap, note } = parsed.data;

    const found = await db.query(
      "SELECT id, price_cents FROM products " +
        "WHERE sku = $1 AND is_active = TRUE",
      [productId]
    );
    if (found.rowCount === 0) {
      return res.status(404).json({ code: "PRODUCT_NOT_FOUND" });
    }

    // Use req.auth.userId from auth middleware, never userId from body.
    // The business layer further checks stock, computes price, and creates the order
    // inside a proper transaction. Never use client-declared prices.
    const order = await orderService.create({
      userId: req.auth.userId,
      product: found.rows[0],
      quantity,
      giftWrap,
      note
    });
    return res.status(201).json({ id: order.id });
  } catch (error) {
    return next(error);
  }
});
```

`requireAuth`, `db`, and `orderService` are assumed system components, with implementations omitted to highlight the type validation boundary. A real application also needs parser error middleware, supported content-type checks, safe logging, rate limiting, and transaction rules.

The code demonstrates four principles:

1. **Reject wrong types before processing:** `quantity: "2"`, `giftWrap: "false"`, and `note: []` all fail the JSON contract.
2. **Reject out-of-schema fields:** avoids accidentally feeding `isAdmin` or `priceCents` into *mass assignment*.
3. **Switch to verified data:** downstream layers receive `parsed.data` constructed from valid fields; never reuse raw `req.body`.
4. **Sink protection and permission checks:** `productId` is passed via a SQL placeholder; identity comes from the authenticated session. Type checking does not replace parameterization or authorization.

### With TypeScript, are static types enough?

```ts
type CreateOrder = {
  productId: string;
  quantity: number;
  giftWrap?: boolean;
};

// TypeScript types disappear at runtime; requests can contain any JSON values.
const claimed = req.body as CreateOrder;
```

The `as CreateOrder` assertion only instructs the compile-time type checker and **performs no runtime validation**. A practical approach is using an appropriate schema validation library, or a validation function like the example above, to convert data from `unknown` into a proven internal type. When using a library, verify whether it defaults to **strict** mode or coerces numeric/boolean strings, and whether it rejects extra fields and nested objects.

## 6. Direct relationship to injection types

### 6.1. NoSQL operator injection: object type instead of string

```js
// Unsafe if req.body.username has not been type-checked.
const user = await users.findOne({ username: req.body.username });
```

A request like `{"username":{"$ne":null}}` can alter query condition structure in MongoDB if the driver/query builder interprets that object as an operator. Checking `typeof username === "string"`, bounding length, and constructing conditions solely from backend-managed schemas blocks this vector. Never pass `req.body` directly into search or update operations, especially operators such as `$where`, `$set`, or dynamic filters.

```js
const username = req.body?.username;
if (typeof username !== "string" || username.length < 1 || username.length > 64) {
  return res.status(400).json({ code: "INVALID_USERNAME" });
}

const user = await users.findOne({ username });
```

After checking, the backend must still enforce username policies and perform only operations the caller is authorized for.

### 6.2. SQL injection: right type can still contain syntax

```js
// Wrong: search is a properly typed string yet still concatenated into SQL.
const sql = "SELECT id FROM products WHERE name LIKE '%" + search + "%'";
```

A string containing quotes or operators is still a valid string. Safe queries must separate SQL code from data:

```js
if (typeof search !== "string" || search.length > 100) {
  return res.status(400).json({ code: "INVALID_SEARCH" });
}

const result = await db.query(
  "SELECT id FROM products WHERE name ILIKE $1",
  [`%${search}%`]
);
```

In PostgreSQL, the placeholder keeps the search string as a SQL value. If business logic wants to search for **literal characters** when a user enters `%` or `_`, `LIKE` wildcards also need escaping per chosen rules. That is the difference between preventing SQL injection and controlling search semantics.

### 6.3. OS command, LDAP/XPath, and template injection

A `string` type does not guarantee safety when the string enters a shell, LDAP filter, XPath expression, or template engine. Beyond type checking, determine **where the value is used**:

- For OS commands, prefer library APIs; if a process must be spawned, use a fixed executable, an explicit argument list, `shell: false`, and allowlists for options or subcommands. Do not assume passing an argument array suffices if data can be interpreted by the target program as dangerous flags or paths.
- For LDAP/XPath, use filter/expression builder APIs or escape per exact grammar and context; do not concatenate input strings into expressions.
- For templates, map template names to a fixed list; render data as variables with appropriate autoescaping. Never treat client-supplied template strings as executable template code.
- For HTML/JavaScript, context-encode outputs or use DOM APIs like `textContent` to display text. Being a valid string does not prevent XSS.
- For LLMs, valid string text can still contain **prompt injection**. Mark untrusted sources, separate data content from privileged instructions, and restrict AI tool permissions.

Type validation filters out *unexpected data shapes* before they reach these sinks; context-specific measures prevent data from being interpreted as executable syntax.

## 7. Nested data types and avoiding raw objects in business logic

Suppose a search API accepts:

```json
{
  "filters": {
    "category": "books",
    "minPriceCents": 1000
  },
  "sortBy": "price",
  "tags": ["security", "backend"]
}
```

Do not merely check that `filters` is an object and `tags` is an array. Validate **every field and every element**, such as `filters.category` being a string, `filters.minPriceCents` being a non-negative safe integer, and `tags` being an array of at most 10 strings, each at most 32 characters. Decide whether extra fields are accepted and limit JSON nesting depth.

If the server incorporates `sortBy` into SQL, allow only business key names such as `price` or `newest`, then map them to fixed expressions:

```js
const sortSql = Object.freeze({
  price: "price_cents ASC",
  newest: "created_at DESC"
});

if (
  typeof req.body.sortBy !== "string" ||
  !Object.prototype.hasOwnProperty.call(sortSql, req.body.sortBy)
) {
  return res.status(400).json({ code: "INVALID_SORT" });
}

// Concatenate only one of the server-defined constant expressions.
const orderBy = sortSql[req.body.sortBy];
```

This protects cases where **column names or control syntax** cannot use placeholders like values. For dynamic objects, do not spread `req.body` directly into database update objects or config objects. Build a new object containing only validated fields.

## 8. Missing data, null, defaults, and partial updates

A common mistake in PATCH endpoints is conflating three states: **omitting a field**, **sending `null`**, and **sending a concrete value**. For example:

| JSON PATCH | Possible interpretations | Policy to publish |
| --- | --- | --- |
| `{}` | Change no fields | Allow or reject empty patch |
| `{"nickname":null}` | Clear nickname | Allow only if field is nullable and caller has permission |
| `{"nickname":""}` | Set nickname to empty string | Validate whether empty string is allowed |
| `{"newsletter":false}` | Turn off option | Must preserve boolean false, not confuse with "omitted" |
| `{"newsletter":"false"}` | Wrong type in JSON | Reject rather than coercing arbitrarily |

In JavaScript, use `Object.prototype.hasOwnProperty.call(body, "field")` to distinguish whether a field is present. Do not use `if (body.newsletter)` to decide whether to update a boolean, because `false` is a valid value yet that branch would be skipped.

Be especially careful with **mass assignment**: even if `isAdmin` has a valid boolean type, it is not a field regular users are permitted to modify. Schema contracts and field-level authorization must explicitly specify updatable attributes.

## 9. Order of checks in an API

```mermaid
flowchart TD
    A["Request from untrusted source"] --> B["Limit size and choose parser"]
    B --> C["Parse and verify root data type"]
    C --> D["Schema: fields, types, nested arrays/objects"]
    D --> E["Format, bounds, normalization per contract"]
    E --> F["Authentication, authorization, and business constraints"]
    F --> G["Use context-appropriate safe APIs"]
    G --> H["Output encoding, safe response and logging"]
```

This is a conceptual flow. In real systems, authentication often runs early, before or alongside validation, to enforce resource limits and API policies. Components must agree on input types, parsing order, and error reporting. Avoid situations where a proxy, middleware, and service interpret the same field as three different types.

When checks fail:

- Return `400 Bad Request` for malformed structure/types; some APIs use `422 Unprocessable Content` for syntactically valid data that violates constraints. Pick one consistent contract.
- Report field names and validity conditions just sufficiently, avoiding echoing raw payloads or exposing stack traces, SQL, or internal database schemas.
- Enforce body, element count, object depth, string length, and rate limits even before business logic runs.
- Use structured logging, masking sensitive data such as tokens, cookies, and passwords; store only information needed for troubleshooting and security analysis.
- When API schemas evolve, manage versioning and compatibility tests; "lenient" auto-coercion can mask client bugs and widen the attack surface.

## 10. Type validation test suite

Test **directly against the API** using an HTTP client or test runner, because mobile/web UIs may block wrong types before sending. Tests must verify both responses and database side effects.

| Case | Illustrative payload | Expected outcome |
| --- | --- | --- |
| Valid integer | `{"quantity":2}` | Proceeds to business checks |
| String instead of number | `{"quantity":"2"}` | Rejected if JSON schema requires number |
| Float instead of integer | `{"quantity":2.5}` | Rejected |
| String boolean | `{"giftWrap":"false"}` | Rejected; must not be treated as `true` |
| Valid boolean | `{"giftWrap":false}` | Accepts value `false` |
| Null instead of string | `{"productId":null}` | Rejected if field is not nullable |
| Object instead of string | `{"username":{"$ne":null}}` | Rejected before NoSQL query |
| Array instead of object | `[{"productId":"sku-42"}]` | Rejected if root expects object |
| Extra field | `{"isAdmin":true}` | Rejected or stripped under strict schema; does not alter privileges |
| Missing required field | `{"quantity":2}` | Rejected if `productId` is required |
| Oversized number | `{"quantity":999999999999999999999}` | Rejected for exceeding bounds/precision |
| Repeated query param | `?page=2&page=3` | Per contract: rejected if only one value allowed |
| List with invalid element | `{"tags":["safe",12]}` | Rejects the entire list |
| Deeply nested object | Multi-level nested object | Bounded before excessive resource use |
| Valid string containing SQL | `{"search":"a' OR '1'='1"}` | Still passed via parameterization, does not alter SQL syntax |
| Right-typed ID of another owner | `{"orderId":"ord-99"}` | Blocked by authorization if not owned by caller |

Example of two test commands against a hypothetical endpoint:

```bash
# Type-valid JSON request.
curl -i "https://api.example.test/api/orders" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <test-token>" \
  --data '{"productId":"sku-42","quantity":2,"giftWrap":false}'

# Wrong type: quantity is a string. API must reject per contract.
curl -i "https://api.example.test/api/orders" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <test-token>" \
  --data '{"productId":"sku-42","quantity":"2","giftWrap":false}'
```

For deeper testing, use property-based testing or fuzzing to generate variants with `null`, arrays, objects, overly long strings, boundary numbers, duplicate keys, nested values, and varied field orders. The goal is to find **discrepancies between the contract and how the parser/runtime actually behaves**, while confirming invalid input is blocked before reaching sensitive sinks.

## 11. Case study exercise: filtering and exporting invoices

An endpoint receives:

```json
{
  "customerId": 123,
  "period": "2026-11",
  "includeArchived": "false",
  "sortBy": "created_at",
  "limit": "50",
  "filter": {"$ne": null}
}
```

The contract specifies that `customerId` is an identifier string, `period` is a month string in `YYYY-MM` format, `includeArchived` is a boolean, `sortBy` is an enum `newest|oldest`, `limit` is an integer from 1 to 100, and there is **no** `filter` field. Currently, the backend concatenates `sortBy` into `ORDER BY`, passes `filter` into a NoSQL query, and uses `customerId` from the body as the data owner.

Identify at least six issues and propose a remediation sequence.

**Suggested answers:**

1. `customerId: 123` fails the string type, yet even `"123"` cannot grant permission to view invoices. Obtain the authoritative customer from the authenticated session or verify the caller is authorized to view the selected ID.
2. `includeArchived: "false"` fails the boolean type; truthiness coercion could unintentionally enable archived data.
3. `limit: "50"` fails the number type per the JSON contract; valid numbers must be safe integers within bounds.
4. `sortBy: "created_at"` is outside the business enum. Map only `newest`/`oldest` to fixed server-side `ORDER BY` expressions.
5. `filter` is an out-of-schema field containing a structure interpretable as a NoSQL operator; reject it and never pass raw objects to query builders.
6. `period`, though a valid string type, still requires format and calendar validation (months 01–12); if used in SQL, it must still be parameterized.
7. The backend must enforce request size limits, authenticate, authorize per invoice, construct a new data object from schema-valid fields, and use safe mechanisms at every sink.

## Key Takeaways

**Type validation transitions data from "unknown whether types match" to an explicit type contract at trust boundaries.** It reduces the risk of misinterpreted objects/arrays or strings, curbs ambiguous coercion, and blocks certain injection paths such as NoSQL operators masquerading in string fields. However, **having the right type does not mean safe to execute**: data must still be checked for format, range, permissions, and business rules, then pass through parameterization, output encoding, or safe APIs suited to where it is consumed.
