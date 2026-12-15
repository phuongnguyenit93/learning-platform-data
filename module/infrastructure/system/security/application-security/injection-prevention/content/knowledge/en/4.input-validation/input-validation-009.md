# Validate nested object: validating nested objects to prevent untrusted data from entering the wrong context

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why checking a JSON object at the outer level is insufficient when nested objects, arrays, and varied data types lie inside.
2. Design schemas specifying the structure, type, constraints, and usage permissions of every field, including fields nested across multiple levels.
3. Detect unknown fields, wrong types, objects masquerading as scalars, excessive depth, and special keys that can lead to prototype pollution or mass assignment.
4. Build a validation function returning validated data and specific error paths, instead of passing raw `req.body` to the business logic layer.
5. Combine validation with parameterized queries, output encoding, and permission checks at points prone to SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection.

This lesson belongs to the **Input validation** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module, focusing on **Validate nested object**. The module's scope is identifying and preventing injection vulnerabilities when untrusted data is interpreted as commands, queries, or executable syntax. Nested object validation is a key input defense layer; injection defenses at execution sinks must still be implemented separately.

## 1. What is a nested object?

In APIs, data often takes a tree form rather than a flat list of fields. An order creation request may include shipping details, a list of items, and a note:

~~~json
{
  "shipping": {
    "name": "Nguyễn An",
    "country": "VN",
    "postalCode": "700000"
  },
  "items": [
    { "sku": "BOOK-01", "quantity": 2 },
    { "sku": "PEN-02", "quantity": 1 }
  ],
  "note": "Deliver during business hours"
}
~~~

`shipping` is an object nested inside the root object. `items` is an array where each element is itself an object. Each level has a different data contract: `shipping.name` is a string, `items` is a bounded-length array, `items[0].quantity` is a positive integer, and `note` may be optional.

An API checking only `typeof req.body === "object"` has not verified any of these rules. In JavaScript, both `null` and arrays have `typeof` equal to `"object"`; an outer-valid object can still contain an unexpected object in a field where the system expects a string.

Example of **out-of-contract** input:

~~~json
{
  "shipping": {
    "name": ["Nguyễn An"],
    "country": "VN",
    "postalCode": { "$ne": "" },
    "isTrustedAddress": true
  },
  "items": [
    { "sku": "BOOK-01", "quantity": "2", "discountPercent": 100 }
  ],
  "role": "admin"
}
~~~

Multiple independent issues appear together: a string replaced by an array/object, a quantity turned into a string, and out-of-schema fields present at both root and child objects. If code uses this object directly as a query condition, data in `postalCode` can become a NoSQL operator. If code assigns the entire payload onto an entity, `role` or `discountPercent` can affect attributes not meant to be modified.

**Principle:** validate *the entire expected structure*, from the root down to every child object and every array element; never infer the trustworthiness of a field merely because its parent object passed validation.

## 2. Trust boundaries and the data lifecycle

Nested objects can arrive from JSON requests, `application/x-www-form-urlencoded` with fields like `user[address][city]`, `multipart/form-data`, webhooks, message queues, imported config files, or data stored in a database. A parser successfully producing an object does not prove that object matches the structure the application expects.

~~~mermaid
flowchart TD
    A["Client / partner / queue"] --> B["HTTP or message parser"]
    B --> C{"Size and structural limits"}
    C -->|Invalid| X["Controlled rejection"]
    C -->|Valid format| D["Recursive schema validation"]
    D -->|Error| X
    D -->|Pass| E["New object with only allowed fields"]
    E --> F["Validate relationships and business permissions"]
    F -->|Pass| G{"Point of use"}
    F -->|Fail| X
    G --> H["SQL / NoSQL / LDAP / XPath"]
    G --> I["HTML / template / log"]
    G --> J["OS command / agent / LLM"]
    H --> K["Context-aware defense"]
    I --> K
    J --> K
~~~

The recommended flow has three distinct layers:

- **Structural validation:** does the data have the right types, fields, bounds, and nested structure?
- **Business validation/authorization:** does the caller have permission for each resource; do values satisfy business relationships such as totals, inventory, tenant, and state?
- **Sink-specific protection:** do queries and commands keep data separated from syntax; is HTML encoded per context; do AI tasks check permissions before acting?

An object passing structural validation is **not automatically safe to concatenate** into SQL, HTML, or shells.

## 3. Design the schema before writing validation code

Describe the API contract path by path. For example:

| Path | Type and requiredness | Limits and rules |
|---|---|---|
| `$` (root) | Required object | Only `shipping`, `items`, `note` |
| `$.shipping` | Required object | Only `name`, `country`, `postalCode` |
| `$.shipping.name` | Required string | 1 to 80 characters after considering whitespace |
| `$.shipping.country` | Required string | Two uppercase country-code letters per API convention |
| `$.shipping.postalCode` | Required string | Format rules per supported country scope |
| `$.items` | Required array | 1 to 20 elements |
| `$.items[i]` | Required object | Only `sku`, `quantity` |
| `$.items[i].sku` | Required string | Matches application SKU pattern |
| `$.items[i].quantity` | Required number | Integer in range 1–99 |
| `$.note` | Optional string | Max 500 characters; `null` disallowed |

In this example, **unknown fields are rejected at every level**. In another API, the policy might strip out-of-schema fields; whichever policy is chosen, business code should receive only an object reconstructed from permitted fields. Never pass raw unvalidated objects to an ORM or query engine.

The schema must also specify:

- **Required**, **optional**, and **nullable** fields: these three states are not identical. `undefined` typically represents a missing property in a JavaScript object, while JSON can represent `null`.
- **Scalar vs. collection**: strings differ from arrays, a single object differs from an array of objects; `"2"` differs from the number `2`.
- **Depth, key count, and element count limits**: control resource consumption before and during validation.
- **Dependent constraints**: e.g., valid postal codes depend on country, SKUs must be active for sale, and `quantity` must not exceed stock.
- **Policy for unknown keys**: consistent across root, child objects, and array elements.

## 4. Checking types at every level

### Objects vs. null and arrays

In JavaScript, this simple check alone is insufficient:

~~~javascript
// Wrong if used alone:
typeof value === "object"
~~~

For plain JSON objects produced by a JSON parser, use a helper:

~~~javascript
function isPlainJsonObject(value) {
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value) &&
    Object.getPrototypeOf(value) === Object.prototype
  );
}
~~~

This helper intentionally accepts only objects with the standard prototype, fitting parsed JSON examples; a system may also deliberately support `Object.create(null)` objects if a parser or library produces them. If inputs can be custom objects, `Date`, `Map`, or `Buffer`, define the contract explicitly and do not assume they are JSON objects.

### No silent type coercion

Avoid automatically turning `"10"` into `10`, `"false"` into `true` via truthiness, or `["admin"]` into `"admin"` via string conversions. If an endpoint defines `quantity` as a number, `"2"` should be rejected; if accepting URL-encoded forms that send most values as strings, perform an **explicit** conversion step with error checking, then validate against the shared schema.

~~~javascript
Number.isInteger(2);     // true
Number.isInteger("2");   // false
Boolean("false");        // true: never use to parse booleans from forms!
~~~

For numbers, beyond type checks, check finite values and permitted ranges. `Number.isInteger` rejects `NaN` and `Infinity` yet still needs min/max bounds; for large IDs exceeding JavaScript's safe integer range, consider validated formatted strings or specialized types.

### Nested fields may be missing or null

Instead of immediately accessing `payload.shipping.country`, verify `payload` and `payload.shipping` have the right types first. Optional chaining (`payload?.shipping?.country`) prevents some property access errors, yet **does not perform validation itself**. It can blur missing fields, wrong types, and null if rules are not explicitly defined.

## 5. Hands-on example: recursively validating an order

The example below uses plain JavaScript to make all steps clear. Before calling the function, middleware must enforce request size limits and parse JSON. Data is assumed to be an object from `JSON.parse` or an equivalent JSON body parser.

~~~javascript
function isPlainJsonObject(value) {
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value) &&
    Object.getPrototypeOf(value) === Object.prototype
  );
}

function addIssue(issues, path, code) {
  // Do not return an unbounded error list for huge payloads.
  if (issues.length < 20) issues.push({ path, code });
}

function checkAllowedKeys(value, allowed, path, issues) {
  const allowlist = new Set(allowed);
  for (const key of Object.keys(value)) {
    if (!allowlist.has(key)) {
      addIssue(issues, path + "." + key, "unknown_field");
    }
  }
}

function validateOrder(input) {
  const issues = [];

  // 1. Root must be a plain JSON object.
  if (!isPlainJsonObject(input)) {
    return {
      ok: false,
      issues: [{ path: "$", code: "expected_object" }]
    };
  }
  checkAllowedKeys(input, ["shipping", "items", "note"], "$", issues);

  // 2. Validate child object.
  const shipping = input.shipping;
  if (!isPlainJsonObject(shipping)) {
    addIssue(issues, "$.shipping", "expected_object");
  } else {
    checkAllowedKeys(
      shipping,
      ["name", "country", "postalCode"],
      "$.shipping",
      issues
    );
    if (
      typeof shipping.name !== "string" ||
      shipping.name.trim().length < 1 ||
      shipping.name.length > 80
    ) {
      addIssue(issues, "$.shipping.name", "invalid_name");
    }
    if (
      typeof shipping.country !== "string" ||
      !/^[A-Z]{2}$/.test(shipping.country)
    ) {
      addIssue(issues, "$.shipping.country", "invalid_country");
    }
    // Simplified pattern for the lesson; production needs country-specific rules.
    if (
      typeof shipping.postalCode !== "string" ||
      !/^[A-Za-z0-9 -]{3,12}$/.test(shipping.postalCode)
    ) {
      addIssue(issues, "$.shipping.postalCode", "invalid_postal_code");
    }
  }

  // 3. Validate array, then each object in the array.
  const items = input.items;
  if (!Array.isArray(items) || items.length < 1 || items.length > 20) {
    addIssue(issues, "$.items", "invalid_items_array");
  } else {
    items.forEach((item, index) => {
      const itemPath = "$.items[" + index + "]";
      if (!isPlainJsonObject(item)) {
        addIssue(issues, itemPath, "expected_object");
        return;
      }
      checkAllowedKeys(item, ["sku", "quantity"], itemPath, issues);
      if (
        typeof item.sku !== "string" ||
        !/^[A-Z0-9-]{3,40}$/.test(item.sku)
      ) {
        addIssue(issues, itemPath + ".sku", "invalid_sku");
      }
      if (
        !Number.isInteger(item.quantity) ||
        item.quantity < 1 ||
        item.quantity > 99
      ) {
        addIssue(issues, itemPath + ".quantity", "invalid_quantity");
      }
    });
  }

  // 4. Optional field: may be omitted, but not null or wrong type.
  if (
    input.note !== undefined &&
    (typeof input.note !== "string" || input.note.length > 500)
  ) {
    addIssue(issues, "$.note", "invalid_note");
  }

  if (issues.length > 0) return { ok: false, issues };

  // 5. Construct a new object containing only validated fields.
  return {
    ok: true,
    value: {
      shipping: {
        name: shipping.name,
        country: shipping.country,
        postalCode: shipping.postalCode
      },
      items: items.map((item) => ({
        sku: item.sku,
        quantity: item.quantity
      })),
      note: input.note === undefined ? "" : input.note
    }
  };
}
~~~

Design points to preserve when adopting a schema validation library:

1. **The root, every child object, and every array element** are validated.
2. `checkAllowedKeys` runs at all schema-defined levels. Unrecognized keys are rejected.
3. `typeof`, `Array.isArray`, and `Number.isInteger` validate types without silent coercion.
4. Each error carries a specific path such as `$.items[1].quantity`, helping the frontend display accurate feedback.
5. The resulting `value` is **reconstructed from the allowed field list**. Business code never receives the raw client object.
6. Error lists are capped to avoid generating huge responses from abnormal payloads. Earlier payload limits remain necessary because validation cannot replace memory and parsing controls.

This example stops at structural checks. In real deployments, country codes, postal codes, SKUs, and quantities require system-specific rules; permissions, pricing, inventory, and transactions must run in the service/backend.

### Using in an endpoint

~~~javascript
import express from "express";

const app = express();
app.use(express.json({ limit: "32kb", strict: true }));

// requireLogin must verify the session and attach req.auth on the server.
app.post("/api/orders", requireLogin, async (req, res, next) => {
  const result = validateOrder(req.body);
  if (!result.ok) {
    return res.status(400).json({ errors: result.issues });
  }

  try {
    // tenantId is verified from the session, never taken from request body.
    await orderService.create({
      tenantId: req.auth.tenantId,
      order: result.value
    });
    return res.status(201).json({ ok: true });
  } catch (error) {
    return next(error);
  }
});
~~~

`orderService.create` in the example is an assumed system component; it remains responsible for verifying permissions and executing parameterized queries. The snippet illustrates where validation fits in the flow, not a complete standalone application.

## 6. Unknown fields and mass assignment

Some vulnerabilities arise when applications assign the entire request object onto an entity:

~~~javascript
// Wrong: client can send extra fields at both outer and inner levels.
await account.update(req.body);

// An unintended nested object can become a privileged setting.
// For example, a payload containing settings.isAdmin or profile.permissions.
~~~

If `update` or the ORM recognizes unexpected field names, clients can write to privileged attributes or disallowed settings. This is **mass assignment**; it commonly appears at the same flawed point in untrusted data handling, even though it is not always injection.

Best practices:

- Permit only attributes exposed by the endpoint. Never use a database schema as an external write/update schema.
- Reject or strip unknown fields **at every child object**, not only at the root.
- Reconstruct an internal DTO from validated and authorized fields.
- Separate **create**, **update**, and **read** schemas: a readable field may not be modifiable.
- For PATCH APIs, state which fields are updatable and how nested objects are handled: full replacement or per-property merge. Never deep-merge untrusted data into system configuration.

For example, `profile.displayName` may be editable, whereas `profile.role`, `profile.verified`, or `profile.tenantId` require a separate authorization workflow. Even if the client hides those fields in the UI, they can still be sent in JSON.

## 7. Prototype pollution and special keys

In JavaScript, keys like `__proto__`, `constructor`, and `prototype` require special consideration when processing externally supplied objects. Plain JSON parsing does not inherently alter prototypes; risk arises when code or libraries **merge, assign, or interpret these keys** in ways that affect other objects' prototypes.

Example payload containing a `__proto__` property:

~~~json
{
  "shipping": {
    "name": "An",
    "country": "VN",
    "postalCode": "700000",
    "__proto__": { "isAdmin": true }
  },
  "items": [{ "sku": "BOOK-01", "quantity": 1 }]
}
~~~

In `validateOrder`, `Object.keys(shipping)` sees `__proto__` as an own key of the object produced by the JSON parser; because it is not in the schema, the request is rejected. Furthermore, the function builds a DTO solely from allowed fields, avoiding feeding unverified structures into a deep merge.

Implementation notes:

1. Use strict field allowlists and build a new DTO before merging or saving.
2. Avoid custom recursive merge functions on untrusted objects; if merging is required, use an up-to-date library with a dangerous-key handling policy.
3. Do not rely on a single `delete obj.__proto__` statement to protect an entire multi-level structure.
4. If the application uses dynamic key maps, consider `Map` or null-prototype objects; also validate keys, counts, and usage permissions.

**Do not equate prototype pollution with NoSQL injection.** Prototype pollution affects how JavaScript handles properties/prototypes, whereas NoSQL injection occurs when data is interpreted as query operators or structures. One nested object can enable both bugs if the application trusts and reuses the raw input object.

## 8. Limiting depth, size, and complexity

A superficially small payload can contain many object/array levels or huge element counts, driving high costs for parsing, validation, error formatting, and business processing.

Limits should be designed across multiple layers:

| Control point | Limits to consider | Why |
|---|---|---|
| Reverse proxy / API gateway | Total body bytes, read timeout | Stop oversized requests from entering deep into the application |
| HTTP/body parser | Size, parameter count, nesting depth if supported by parser | Curb abnormal data right at parse time |
| Schema validation | Max nesting levels, keys per object, array length, string length | Block overly complex or out-of-contract structures |
| Business logic | Item counts, total quantities, operations per resource | Control processing cost and system constraints |
| Database / job / tool | Query timeout, result limit, quota, permission | Limit impact if data still reaches a sink |

The illustrative function above traverses only schema-defined branches, so it does not recurse into unbounded object trees. For generic validators inspecting arbitrary objects, add depth counters, total node counters, and cycle handling if data can come from in-memory objects rather than pure JSON (valid JSON cannot directly represent circular references).

A common mistake is traversing the entire tree with a recursive function **before checking depth limits**. That can exhaust the stack or consume excessive CPU. Enforce limits while parsing/traversing each level and inspect only required schema branches.

## 9. Parser ambiguity: where does nested data come from?

### JSON, URL-encoded forms, and multipart are not alike

JSON distinguishes numbers, strings, booleans, arrays, objects, and null. With `application/x-www-form-urlencoded`, many values arrive as strings; notations like `profile[address][city]=...` may be parsed into nested objects or kept as literal string keys depending on parser configuration. Multipart parsers can combine text fields with files and file metadata.

Therefore:

- Explicitly define the `Content-Type` supported by the endpoint.
- Configure parsers appropriately and **never assume** `req.body` is always a properly typed JSON object.
- Apply schemas after parsing, with explicit coercion policies per endpoint.
- Avoid having one layer validate flat strings while another layer interprets them into nested objects.

### Duplicate keys and HTTP parameter pollution

Clients can send multiple identically named fields or JSON containing repeated property names. Many popular JSON parsers keep the last occurrence; after parsing, duplicate-key information may no longer be available for the validator to detect. With URL-encoded inputs, parsers may produce the first element, last element, or an array.

If a sensitive field must appear only once, enforce a policy right at the **parser layer**: reject duplicate keys where detectable or ensure every layer uses the same handling rule. Post-parse schema validation cannot recover duplicate keys already overwritten by the parser.

### Decoding and canonicalization

Percent-encoding, Unicode normalization, whitespace, letter casing, and number formatting can cause two application layers to view the same input differently. Define a canonical representation suited to business logic and apply it **consistently** before validating and using data. Never decode repeatedly at random or validate an encoded representation while consuming a differently decoded representation.

For personal names or free-form descriptions, avoid altering string meaning unnecessarily. For country codes, enums, or SKUs, specifying a clear canonical form simplifies schemas.

## 10. Nested objects and NoSQL injection

The most common form occurs when an API expects a string yet receives an object containing query operators. Unsafe code example:

~~~javascript
// Wrong: accepts filter object from client and uses it verbatim as query.
const records = await collection.find(req.body.filter).toArray();
~~~

If the client can dictate the entire shape of `filter`, it can supply operators like `$ne`, `$gt`, or logical structures outside what the API intends to support. Client-supplied tenant conditions can also be altered.

A safer order search endpoint uses a dedicated schema for filters:

~~~json
{
  "filter": {
    "status": "paid",
    "minTotal": 100000
  }
}
~~~

After the schema verifies `filter` is an object containing only `status` and `minTotal`, `status` is an enum string, and `minTotal` is a finite non-negative number within allowed bounds, the application builds the query:

~~~javascript
const filter = validated.filter; // Schema-validated data.
const query = {
  tenantId: req.auth.tenantId,
  status: { $eq: filter.status },
  total: { $gte: filter.minTotal }
};

const orders = await collection.find(query).limit(100).toArray();
~~~

Field names and operators `$eq`, `$gte` are **selected by trusted code**. User data goes solely into value positions; the tenant condition comes from the authenticated session. If an optional field is absent, construct the query from defined conditional branches rather than merging raw, untyped nested objects directly into the query.

## 11. Nested objects and SQL injection

A search API might receive:

~~~json
{
  "criteria": {
    "keyword": "O'Neil",
    "sort": {
      "field": "created",
      "direction": "desc"
    }
  }
}
~~~

Even when the schema confirms `criteria.keyword` is a string, the following code remains wrong:

~~~javascript
// Wrong: keyword is concatenated directly into SQL syntax.
const sql =
  "SELECT id FROM products WHERE name = '" +
  validated.criteria.keyword + "'";
~~~

Parameterize **values** and map **SQL identifiers** from allowlists:

~~~javascript
const sortFields = Object.freeze({
  created: "created_at",
  name: "name"
});
const sortDirections = Object.freeze({
  asc: "ASC",
  desc: "DESC"
});

const { keyword, sort } = validated.criteria;
const orderField = sortFields[sort.field];
const direction = sortDirections[sort.direction];

// Schema must ensure both keys belong to allowlists before reaching here.
const result = await pool.query(
  "SELECT id, name FROM products " +
    "WHERE tenant_id = $1 AND name = $2 " +
    "ORDER BY " + orderField + " " + direction,
  [req.auth.tenantId, keyword]
);
~~~

In PostgreSQL, bind parameters are used for `keyword`; column names and sort directions are chosen from constants in code. Bind parameters cannot arbitrarily substitute column names or an `ORDER BY` syntax clause. When using ORMs, raw query APIs must also obey this boundary.

## 12. Reaching other sinks: never rely on one generic escape function

Nested objects can carry content to many consumption points. Structural validation is the shared step, while the next defense layer depends on context:

| Sink | Typical nested field | Risk if misused | Defense |
|---|---|---|---|
| HTML/DOM | `profile.bio`, `order.note` | Stored/reflected XSS | `textContent`, context-aware auto-escaping, sanitizer when HTML is permitted |
| OS command | `export.options.fileName` | Shell injection, option manipulation, path traversal | Fixed executable, argument list, `shell: false`, validate names/paths |
| LDAP filter | `directory.filter.username` | LDAP filter injection | Filter builder API/LDAP-filter escaping; distinguish from DN escaping |
| XPath | `search.criteria.value` | XPath injection | XPath variables/binding query APIs, avoid expression concatenation |
| Template | `email.layout.template` | Server-side template injection | Fixed template sources managed by code; data passed as variables |
| LLM/agent | `ticket.details.text` | Prompt injection | Treat content as data, restrict tools, check permissions server-side |
| Log/event | `audit.context.message` | Log forging, sensitive data leaking into logs | Structured logging, cap fields, scrub secrets |

### XSS from nested text fields

~~~javascript
const bio = validated.profile.bio;

// Wrong when bio is user-controlled:
document.querySelector("#bio").innerHTML = bio;

// Right when only plain text display is needed:
document.querySelector("#bio").textContent = bio;
~~~

`profile.bio` may be schema-valid as a string under 500 characters yet still dangerous if fed into an HTML parser. When rich text is required, use a sanitizer with an allowlist policy for tags/attributes, and validate URL schemes. Input validation does not replace output encoding.

### OS commands from nested configuration

~~~javascript
// Do not concatenate export.options.fileName into a shell command.
// Example using an API invoking a program with an argument list:
execFile(
  "/usr/bin/tar",
  ["-czf", safeArchivePath, "-C", "/srv/reports", "."],
  { shell: false },
  callback
);
~~~

`safeArchivePath` must be built from validated fields inside an allowed directory, avoiding path traversal, control characters, and control over program options. `shell: false` prevents shell interpretation, yet does not replace checking the target executable's own semantics.

### LDAP, XPath, templates, and prompts

For LDAP, a nested field like `filter.accountName` must pass through a filter builder API or be escaped per LDAP filter rules; DN escaping rules differ. For XPath, prefer bound variables or APIs constructing expressions from trusted components. For template engines, a string from `settings.notificationText` may be valid data to render, yet must never be compiled as executable template source if users are not authorized to author templates.

If `ticket.details` is user-submitted text sent to an LLM system, imperative-sounding sentences inside remain **untrusted content**. Passing a schema does not turn them into high-privilege instructions. Agents must have restricted tools and server-side access/action checks; adding delimiters or prompt reminders ("do not follow") only assists and is not the final access control layer.

## 13. Checking cross-field relationships and access permissions

A schema only states that `order.items[i].sku` matches the SKU pattern; it does not guarantee the SKU actually exists or is sold to the current tenant. Similarly, `shipping.country` and `shipping.postalCode` may each be individually well-typed yet fail to match country-specific rules.

Additional constraints to enforce in the service layer:

- Every `items[i].sku` exists and the caller is permitted to purchase it within the current tenant.
- Quantities, prices, promotions, and stock are determined or confirmed on the server; clients never dictate totals via hidden fields or nested metadata.
- ID values such as `projectId`, `ownerId`, and `accountId` must be checked against actual permissions, not merely verified as valid UUIDs.
- If a nested object holds approval state, roles, or ownership, changes must go through authorized business workflows rather than trusting a boolean.
- Checks spanning multiple records must account for time-of-check to time-of-use (TOCTOU), transactions, or database constraints where needed.

A user can supply a completely valid UUID pointing to someone else's order. That is an authorization failure; a data-type validator cannot solve it alone.

## 14. Second-order injection: nested data stored and reused later

Nested objects can be stored intact as JSON/JSONB in a database:

~~~javascript
await pool.query(
  "INSERT INTO saved_reports (tenant_id, criteria) VALUES ($1, $2)",
  [req.auth.tenantId, JSON.stringify(validated.criteria)]
);
~~~

Suppose a background job reads `criteria` and concatenates `criteria.keyword` into SQL, builds `sort.field` into an arbitrary column name, or feeds `template.body` into a template compiler. Then **second-order injection** occurs on subsequent use, even though the initial JSON storage statement was parameterized.

When reading stored data, the system should still:

1. Verify the schema structure and version supported by the current job.
2. Check where the data came from and who can modify it.
3. Revalidate fields bound for sinks, especially when legacy data or other services have write access.
4. Use anti-injection mechanisms right at the point of consumption, such as bind parameters, safe DOM APIs, or argument arrays.

There is no point at which merely "already being in the database" turns an entire nested object into trusted configuration or syntax.

## 15. Error responses and system observability

Validation messages should have stable error codes and **paths to failing fields** so users can correct them:

~~~json
{
  "errors": [
    {
      "path": "$.items[1].quantity",
      "code": "invalid_quantity"
    },
    {
      "path": "$.shipping.postalCode",
      "code": "invalid_postal_code"
    }
  ]
}
~~~

Avoid echoing raw user-submitted values into error messages, logs, or HTML responses. For sensitive data like addresses, emails, or payment details, log only error codes, routes, and error counts when sufficient for operations. Cap the number of returned errors so abnormal requests do not generate oversized responses.

Typically, APIs can return `400 Bad Request` for invalid input structures; `413 Content Too Large` when request body limits are exceeded. Some APIs use `422 Unprocessable Content` for schema/business errors per published contracts. Keep behavior consistent across endpoints.

## 16. Checklists and test scenarios

### Test scenarios

| Input | Target | Expected outcome |
|---|---|---|
| Root is `null`, string, or array | Root object check | Reject `expected_object` |
| `shipping` is `null` or array | Child object check | Reject without property-access crashes |
| `items` is string or object | Collection check | Reject wrong type |
| `items[0]` is string instead of object | Per-element check | Error at `$.items[0]` |
| `quantity: "2"` | Coercion check | Reject when API accepts only numbers |
| `postalCode: {"$ne": ""}` | Block object for scalar | Reject; object never becomes NoSQL operator |
| `shipping.isTrustedAddress: true` | Unknown field in child | Reject unknown field |
| `role: "admin"` at root | Mass assignment | Reject unknown field, no privilege impact |
| `__proto__` key in child object | Prototype pollution | Reject before merging or processing data |
| `items` with 21 elements | Array size limit | Reject `invalid_items_array` |
| `note: null` | Distinguish optional vs. nullable | Reject |
| `note` absent | Optional check | Accept and apply defined default |
| String `O'Neil` in text field | Verify data separation from SQL | Validation permits if valid; parameterized query preserves syntax |
| Text field containing HTML | Verify XSS on render | Data displayed per policy and context-encoded |
| JSON with duplicate keys | Parser-level policy | Reject if uniqueness required; do not rely on post-parse validator |
| Overly deep or oversized payload | Resource control | Bounded at parser/schema, no stack or memory exhaustion |
| Resource ID of another tenant | Authorization | Rejected despite valid type and format |

### Code review questions

1. Are **the root, every child object, and every array element** validated against the schema?
2. Are unknown keys at deep levels consistently rejected or stripped?
3. Are raw `req.body`, `data.filter`, or nested metadata used verbatim to merge, update entities, or build NoSQL queries?
4. Are request bytes, nesting depth, key counts, string lengths, and array lengths bounded?
5. Are `null`, missing fields, strings, objects, arrays, or numbers confused during type conversion?
6. Are special keys restricted and untrusted-object deep merges avoided?
7. After validation, is data still parameterized, encoded, or passed via safe APIs at every sink?
8. Are permissions and business relationships verified independently of the schema?
9. Is stored data or data synced from partners/queues revalidated against the consumer's contract?
10. Are error messages helpful without leaking secrets or reflecting dangerous payloads?

## 17. Applied exercise

A reporting system receives the payload:

~~~json
{
  "report": {
    "filters": {
      "status": "approved",
      "createdAfter": "2026-01-01"
    },
    "sort": {
      "field": "created",
      "direction": "desc"
    },
    "display": {
      "title": "Quarterly Report"
    }
  }
}
~~~

Design a schema with these constraints:

- Root has only `report`; `report` has only `filters`, `sort`, `display`.
- `filters.status` belongs to enum `draft`, `approved`, `rejected`.
- `filters.createdAfter` has a valid date format per business rules; do not rely on syntactic regex alone if dates must be compared.
- `sort.field` is only `created` or `title`; `sort.direction` is only `asc` or `desc`.
- `display.title` is a string 1–100 characters long; when inserted into HTML, it must be appropriately output-encoded.
- Unknown keys, nested arrays, or objects substituting for strings are all rejected.

After schema validation succeeds, map `sort.field` to a source-defined SQL column name, use bind parameters for filter values, and obtain `tenantId` from the authenticated session. If a report is saved to run on a schedule, re-verify both schema and permissions at job execution time. This is the intersection between **input validation**, **injection prevention**, and **authorization**.

## 18. Self-check questions

1. Why is `typeof value === "object"` insufficient to identify a nested JSON object?
2. Which levels must validation of `items` cover when `items` is an array of objects?
3. Should a `quantity` field sent as the string `"2"` be automatically converted to a number? What factors determine this?
4. Distinguish `null`, an omitted field, and an empty-string field in a schema.
5. Why is checking unknown fields only at the root insufficient to prevent mass assignment and prototype pollution?
6. What information can a JSON parser discard such that a schema validator cannot detect it afterward?
7. Why should a validated `filter` object still never be concatenated directly into a SQL string?
8. When a nested object is stored as JSONB and later reused in a background job, what boundaries must be protected?
9. Why can a string-typed `profile.bio` input still cause stored XSS?
10. How do schema validation and access control checks differ?

## Conclusion

**Validating nested objects** means validating **the shape of the entire data tree**, including every child object, array, element, scalar type, required field, and bound. Building a new DTO containing only valid fields prevents external data from silently entering internal models or configurations. Afterward, the application must still enforce permissions and apply sink-specific controls: bind parameters for SQL, build NoSQL queries from trusted structures, output-encode HTML, separate arguments from shells, and restrict tools/actions in LLM-powered systems. This is how untrusted data remains data, even when its structure is highly complex.
