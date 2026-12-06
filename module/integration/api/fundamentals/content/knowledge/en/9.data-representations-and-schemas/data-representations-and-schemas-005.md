# Designing Easy-to-Use Objects, Arrays, and Nested Structures

## 1. From JSON Data to a Contract Between Systems

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is a **communication contract between systems**, not merely a channel for passing JSON. The contract must help both provider and caller understand **data structures, field meanings, constraints, how missing data is interpreted, and how changes can happen safely in the future**.

Suppose an e-commerce platform connects ordering, inventory, payment, and shipping services. The exchanged information might include:

- An **order**, with order ID, customer, creation timestamp, and status.
- Multiple **order lines** within the order, each with product, quantity, and price.
- A **shipping address**, consisting of related attributes.
- **Statuses or events**, which may change over time.
- A **list of orders**, which must be paginated if the dataset is large.

All of this can be represented in JSON, yet the same data can be organized in many ways. A good structure is one that clients find **easy to read, easy to validate, hard to misinterpret, free from guessing which field corresponds to which, and stable across versions**.

This lesson focuses on three structures:

| JSON structure | Used to represent | Example |
| --- | --- | --- |
| **Object** | An entity/group of information with named attributes | `{"id":"ORD-42","status":"confirmed"}` |
| **Array** | An ordered collection of elements; may be empty | `[{"sku":"BK-01"},{"sku":"BK-02"}]` |
| **Nested structure** | Information belonging together, object containing objects/arrays or array containing objects | `{"shippingAddress":{"city":"Hanoi"}}` |

**The goal is not to nest as deeply as possible.** The goal is to model business relationships accurately while keeping the contract easy to use, test, secure, and evolve.

## 2. Object: Representing an Entity or Group of Attributes

In JSON, an **object** is a collection of name–value pairs. Property names are strings, while values can be string, number, boolean, null, object, or array.

Example of an order:

~~~json
{
  "id": "ORD-42",
  "customerId": "CUS-81",
  "status": "confirmed",
  "createdAt": "2026-11-27T08:20:00Z",
  "totalMinor": 425000,
  "currency": "VND"
}
~~~

These fields play different roles:

- `id` and `customerId` are **identifiers**; use strings if they contain letters, hyphens, or might change representation.
- `status` is a **business state**; publish the supported value set and the meaning of each value.
- `createdAt` is a **point in time**; use a consistent format with an explicit time zone/offset.
- `totalMinor` is a monetary amount in the **smallest currency unit** defined by the contract; do not assume all currencies have the same number of decimal digits.
- `currency` helps the client interpret the amount instead of guessing from user locale.

### 2.1. A Good Object Needs Clear Meaning

Use an object when fields **jointly describe one entity** or a cohesive group of information.

Example of a shipping address:

~~~json
{
  "shippingAddress": {
    "recipientName": "Nguyen An",
    "line1": "12 Example Street",
    "city": "Hanoi",
    "countryCode": "VN"
  }
}
~~~

Here, `recipientName`, `line1`, `city`, and `countryCode` all belong to `shippingAddress`. Clients can build one address model instead of hunting for scattered fields like `shipping_city` and `shipping_country` across the response.

However, do not lump **unrelated** data into one big generic object named `data` or `details` without a schema:

~~~json
{
  "data": {
    "customerName": "Nguyen An",
    "warehouseCode": "WH-01",
    "paymentRetries": 3,
    "serverDebugMode": false
  }
}
~~~

The structure above mixes customer, warehouse, payment, and internal configuration data. Naming, authorization, and evolving each data group become harder.

### 2.2. Do Not Rely on Property Order

A JSON object **is not an ordered list for clients to rely upon**. Both objects below convey the exact same property pairs:

~~~json
{"id":"ORD-42","status":"confirmed"}
~~~

~~~json
{"status":"confirmed","id":"ORD-42"}
~~~

Clients must read by **field name**, never writing logic based on "the first field" or "the second field." If order carries business meaning, use an **array with a defined sort rule**.

Property names should be **unique within the same object**. JSON objects can syntactically contain duplicate names, but parser behavior on duplicates varies; APIs should never emit payloads like `{"status":"new","status":"paid"}`.

## 3. Array: Representing a Collection of Multiple Elements

An **array** is an ordered list of values. In APIs, arrays commonly represent order lines, permissions, status history entries, query results, or validation errors.

Example of an order with multiple order lines:

~~~json
{
  "id": "ORD-42",
  "items": [
    {"lineId": "LINE-1", "sku": "BK-01", "quantity": 2},
    {"lineId": "LINE-2", "sku": "PEN-09", "quantity": 3}
  ]
}
~~~

### 3.1. When to Use an Array?

Use an array when:

- An attribute can have **0, 1, or more elements**.
- Every element shares the same role and typically the same schema.
- There is a need to iterate, display, filter, or aggregate the list.
- Element order may or may not matter, though **rules must be published** if clients rely on ordering.

Examples:

| Field | Appropriate type | Reason |
| --- | --- | --- |
| Order `items` | Array of order-line objects | An order has multiple lines, each carrying multiple attributes |
| Product `tags` | Array of strings or tag objects | A set of labels that may be empty |
| `statusHistory` | Array of event objects | Multiple timestamps, possibly requiring chronological order |
| `errors` | Array of error objects | One request may violate multiple rules |
| `shippingAddress` | Object | One current address with fixed fields, not a list |
| `customerId` | String | A single identifier, no array needed |

### 3.2. Prefer Elements of Uniform Shape

An API becomes hard to use if it mixes types arbitrarily:

~~~json
{
  "items": [
    "BK-01",
    {"sku":"PEN-09","quantity":3},
    42
  ]
}
~~~

The client has to guess the type of each element. A more consistent design:

~~~json
{
  "items": [
    {"sku":"BK-01","quantity":2},
    {"sku":"PEN-09","quantity":3}
  ]
}
~~~

If the domain genuinely requires multiple element kinds, define a **discriminator** such as `type` along with a specific schema per variant:

~~~json
{
  "events": [
    {"type":"PAYMENT_CAPTURED","paymentId":"PAY-19","amountMinor":425000},
    {"type":"SHIPMENT_CREATED","shipmentId":"SHP-81","carrier":"example"}
  ]
}
~~~

In that case, clients must be instructed on **how to handle unknown types** and compatibility expectations when new event types are added.

### 3.3. An Empty Array Is Valid Data

Example with no tags yet:

~~~json
{"productId":"P-81","tags":[]}
~~~

`[]` indicates **the list exists and has 0 elements**. Do not automatically convert it to `null` or omit the field if the contract defines `tags` as always an array.

Important distinction:

~~~json
{"tags":[]}
~~~

~~~json
{"tags":null}
~~~

~~~json
{}
~~~

These three values correspond to **an empty collection**, **a null value**, and **an absent property**. Business semantics must be documented; they are not equivalent by default.

## 4. Nested Structures: Placing Data Near Its Usage Context

**Nested objects/arrays** group information naturally. An order response might look like:

~~~json
{
  "id": "ORD-42",
  "status": "confirmed",
  "customer": {
    "id": "CUS-81",
    "displayName": "Nguyen An"
  },
  "shipping": {
    "address": {
      "line1": "12 Example Street",
      "city": "Hanoi",
      "countryCode": "VN"
    },
    "method": "standard"
  },
  "items": [
    {
      "lineId": "LINE-1",
      "sku": "BK-01",
      "quantity": 2,
      "unitPrice": {
        "amountMinor": 125000,
        "currency": "VND"
      }
    }
  ]
}
~~~

Here:

- `customer` is an object representing customer info embedded in the order.
- `shipping` groups delivery information; `address` sits inside because it belongs to the shipping context.
- `items` is an array because there are multiple order lines; each line is an object.
- `unitPrice` is an object keeping amount and currency together.

**Nesting should clarify semantics**, rather than merely mirroring database foreign-key relations or the server's entire internal object graph.

### 4.1. When Should You Nest?

Nest when:

1. Data is **part of** the parent object and is commonly consumed together with it.
2. Element counts are moderate, bounded, or tailored for a specific read use case.
3. The child object does not need an independent URI/lifecycle in the current contract.
4. Structure helps clients recognize field groups and avoid naming collisions.

For example, `shipping.address.city` is clearer than scattered `billingCity` and `shippingCity` fields when an API supports multiple address types.

### 4.2. When Should You Avoid Nesting Everything?

Suppose a customer has tens of thousands of orders, each with hundreds of order lines. The API should not return the entire tree of customer → orders → items → product → warehouses → stock movements → audit events in a single GET:

~~~text
customer
  orders[]
    items[]
      product
        warehouses[]
          stockMovements[]
            auditEvents[]
~~~

Drawbacks:

- Huge payloads, slow responses, higher transmission and parsing costs.
- The server has to call multiple backing sources, easily causing **N+1 queries**.
- Data groups have **different freshness and access permissions**.
- Clients needing only a small slice still have to download everything.
- Changing a deep schema can impact many consumers.
- It is hard to paginate an array buried deep inside a parent resource.

Instead, return **summaries + reference IDs/URIs** and allow separate queries when needed.

## 5. Nest an Object or Return Links to Another Resource?

A helpful criterion is **lifecycle and independence** of the data.

| Child data | Consider | Why |
| --- | --- | --- |
| Shipping address captured at order placement | Nested object in order | Part of the order's state at that moment |
| Order lines of a small order | Nested array in order | Used together with the order and clearly owned by it |
| Full customer profile | Customer ID/URI, optionally with summary | Has an independent lifecycle and access permissions |
| Long payment transaction history | Paginated related endpoint | Many items, sensitive, updated independently |
| Inventory movement history | Dedicated endpoint with filters/cursor | Large dataset with specialized query needs |
| Product details at purchase time | Minimal snapshot on the order line | Price/name at purchase time may differ from current product state |

Example separating customer details:

~~~json
{
  "id": "ORD-42",
  "customer": {
    "id": "CUS-81",
    "displayName": "Nguyen An"
  },
  "links": {
    "customer": "/v1/customers/CUS-81",
    "payments": "/v1/orders/ORD-42/payments"
  }
}
~~~

`links` is an API convention in this example, not a mandatory JSON field. If links are published, the contract must specify relative URIs, authentication, access rules, and versioning behavior.

### 5.1. Snapshots and Live Data Are Not the Same

In an order, `unitPrice` must reflect the **price confirmed when placing the order**, not necessarily the current price in the Product Service. Embedded fields may be a **business snapshot**, whereas `/products/{id}` returns **live state**.

If the difference is undocumented, clients might fetch the new price and miscalculate old order totals. For embedded data, explicitly state whether it is a **snapshot**, **summary**, or **live representation**.

### 5.2. Do Not Abuse Unbounded Expansion Fields

An API might allow `include=customer` or `expand=items.product` to select how much data to receive. However, you must limit:

- Supported expansion paths.
- Maximum depth.
- Response size and nested record counts.
- Authorization on expanded data.
- Impact on caching, latency, and quotas.

Never let clients request arbitrary expansion across the entire database graph.

## 6. Cardinality: One, Zero, or Many Elements

**Cardinality** answers how many values each field/relationship can hold and whether presence is required.

| Scenario | Type/constraint | Example |
| --- | --- | --- |
| Order always has one ID | Required string | `"id":"ORD-42"` |
| Order has at least one item when created | Required array, `minItems: 1` | `"items":[{"sku":"BK-01","quantity":2}]` |
| Product may have no tags yet | Required or optional array per contract; `[]` when untagged | `"tags":[]` |
| Order may not have a shipment yet | Optional object or nullable, per agreed semantics | Absent `shipment` or `"shipment":null` |
| Order has many audit events | Paginated array or separate endpoint | `/orders/ORD-42/events` |

**An object must not suddenly become an array when there are multiple results**, or vice versa:

~~~json
{"orders":{"id":"ORD-42"}}
~~~

~~~json
{"orders":[{"id":"ORD-42"},{"id":"ORD-43"}]}
~~~

If `orders` is a list, the schema should use a **consistent array even when there is exactly one element**:

~~~json
{"orders":[{"id":"ORD-42"}]}
~~~

This prevents clients from branching on data types based on result count.

## 7. Required, Optional, Null, and Absent: Four Concepts That Must Be Clear

JSON and JSON Schema distinguish:

- **Required:** the property name must appear in the object being validated.
- **Optional:** the property name may be omitted.
- **Nullable:** the property's value may be `null` per schema and semantics.
- **Absent:** the property is not present in the object.

**Required does not mean non-null.** In JSON Schema, a property can appear in `required` and still accept `null` if its type/validation allows it.

### Example of Different Meanings

~~~json
{"trackingNumber":"TRK-81"}
~~~

~~~json
{"trackingNumber":null}
~~~

~~~json
{}
~~~

A contract might specify:

| Form | **Suggested** business meaning |
| --- | --- |
| Has string | A tracking number exists |
| Has `null` | Confirmed that no tracking number exists yet |
| Field omitted | Information is not returned in this representation or not yet requested |

That is just one choice. **JSON assigns no business meaning by itself** to `null` vs absent. If there is no reason to distinguish them, reduce the number of states clients have to handle.

### 7.1. Practical Conventions

- For a **fully returned collection**, prefer `[]` for an empty list if the contract expects the field.
- For an object that does not exist yet, choose either **absent** or **null** and apply it consistently.
- Do not use an empty string `""` in place of `null` or missing unless an empty string is a valid value.
- Do not coerce an unknown date to `"1970-01-01"` or an unknown number to `0` if it could be mistaken for real data.
- Clearly document the difference between **no data**, **no permission to view**, and **not applicable**.

### 7.2. Pay Special Attention to PATCH

The meaning of `null` in an **update request** also depends on `Content-Type`:

- With **JSON Merge Patch** (`application/merge-patch+json`, RFC 7396), `null` in a patch object normally means **remove the corresponding member** from the target object, not merely "set to JSON null."
- With **JSON Patch** (`application/json-patch+json`, RFC 6902), operations are specified explicitly via `op`/`path`/`value`; `replace` with `value: null` can mean setting `null`.
- For an API PATCH using another custom schema, consult the **specific contract** rather than inferring from plain JSON.

JSON Merge Patch example:

~~~http
PATCH /v1/customers/CUS-81 HTTP/1.1
Content-Type: application/merge-patch+json

{"nickname":null}
~~~

Under Merge Patch semantics, this requests **removing the `nickname` member** from the target representation. If the business logic needs to distinguish "set `nickname = null`" from "delete `nickname`," choose a representation and patch mechanism that supports that distinction.

## 8. Designing Easy-to-Use Arrays: Identifiers, Ordering, and Pagination

### 8.1. Do Not Use Element Position as a Stable Identifier

Initial example:

~~~json
{
  "items":[
    {"sku":"BK-01","quantity":2},
    {"sku":"PEN-09","quantity":3}
  ]
}
~~~

Clients should not assume index `0` is always `BK-01`. If the user adds another line or the server changes ordering, positions shift. For lines with a lifecycle requiring individual updates or deletions, assign an ID:

~~~json
{
  "items":[
    {"lineId":"LINE-1","sku":"BK-01","quantity":2},
    {"lineId":"LINE-2","sku":"PEN-09","quantity":3}
  ]
}
~~~

**ID is identity**; array position is display order or contract-defined order. Do not mix the two concepts.

### 8.2. Order May or May Not Carry Meaning

- For `statusHistory`, the contract might specify sorting **chronologically ascending** or descending.
- For `order.items`, the order might be the sequence items were added to the cart, though clients should not assume this unless documented.
- For `tags`, order usually does not matter; clients should not use position to infer priority.

If order is meaningful, specify the **sort key**, sort direction, and tie-breaking when two items share the same key value. For continuously changing data, stable ordering usually requires a secondary key such as ID.

### 8.3. Large Lists Must Have Limits

A list response should be designed upfront to avoid unbounded growth:

~~~http
GET /v1/orders?limit=2 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id":"ORD-42","status":"confirmed"},
    {"id":"ORD-43","status":"paid"}
  ],
  "page": {
    "limit": 2,
    "nextCursor": "eyJvcmRlcklkIjoiT1JELTQzIn0",
    "hasMore": true
  }
}
~~~

The client continues with a request like `GET /v1/orders?limit=2&cursor=...` per the contract. The cursor in this example is an **opaque token**: clients must treat it as a server-issued string, never decoding or reconstructing it themselves. If cursors can be tampered with, the server must validate them and bind them to filters/tenant context.

A pagination contract must describe:

- Default and maximum `limit`.
- Stable sort order.
- How `nextCursor` behaves at the end of pages: absent, `null`, or empty string—pick one rule.
- Whether a cursor remains valid if filters or permissions change.
- Whether **skipped or duplicate elements** can occur if the list mutates between calls; if a consistent snapshot is needed, design for it explicitly.

Avoid placing an unbounded nested array inside every parent resource when clients usually only need one small page of that list.

## 9. Avoid "Parallel Arrays" and Uncontrolled Dynamic Keys

### 9.1. Parallel Arrays Easily Drift Out of Sync

An example to avoid:

~~~json
{
  "skus": ["BK-01", "PEN-09"],
  "quantities": [2, 3],
  "unitPricesMinor": [125000, 15000]
}
~~~

Clients must rely on **matching positions across three arrays**. As soon as one list is filtered, appended to, or sorted differently, the data misaligns.

Use an array of objects instead:

~~~json
{
  "items": [
    {"sku":"BK-01","quantity":2,"unitPriceMinor":125000},
    {"sku":"PEN-09","quantity":3,"unitPriceMinor":15000}
  ]
}
~~~

Each element carries all related information, making it easy to add fields and validate schemas.

### 9.2. Dynamic-Key Objects Are Not Always Wrong

Some APIs use maps:

~~~json
{
  "stockBySku": {
    "BK-01": 12,
    "PEN-09": 5
  }
}
~~~

This design can be convenient for **fast key lookup** when all values share a uniform schema. However, consider:

- The `SKU` key is business data, not a fixed field name in the schema.
- It is harder to express ordering, per-line metadata, and per-element errors.
- If keys contain special characters, clients using JSON Pointer/paths must escape them properly.
- Unsuitable when one SKU needs multiple records by warehouse, timestamp, or category.

When each entry has multiple attributes, an array of objects is usually clearer:

~~~json
{
  "stock": [
    {"sku":"BK-01","warehouseId":"WH-01","available":12},
    {"sku":"PEN-09","warehouseId":"WH-01","available":5}
  ]
}
~~~

**Choose an object map when the key is genuinely an access index with a uniform value schema; choose an array when each entry is a record needing metadata, ordering, filtering, or pagination.**

## 10. Consistent Data Types Matter More Than Compactness

An easy-to-use schema must be consistent in **types and units**, not only object/array shape.

| Data | Representation to consider | What to clarify |
| --- | --- | --- |
| Identifiers | String | Case-sensitive? Can they have leading zeros? |
| Quantities | Integer | Are `0` or negative numbers allowed? Maximum limit? |
| Monetary amounts | Integer in smallest unit or decimal string per contract | Currency, precision, rounding rules |
| Timestamps | RFC 3339/ISO 8601 string with offset | Time zone, precision, timestamp semantics |
| Boolean flags | Boolean | How does `false` differ from missing/`null`? |
| Business statuses | Defined string enum | How clients handle new values |
| Collections | Array with item schema | Ordering, limits, emptiness |
| Structured info | Object with named fields | Required/optional, `null`, nested constraints |

### Avoid Changing Types by Situation

Unstable design:

~~~json
{"totalMinor":"425000"}
~~~

on one endpoint, yet:

~~~json
{"totalMinor":425000}
~~~

on another endpoint. Clients are forced to handle two types for the same concept. If large monetary amounts risk exceeding the integer precision limit of JSON-consuming runtimes (such as JavaScript `Number`), consider a **decimal string or a specifically defined money type**. The decision must be consistent and documented in the schema.

For dates and times, do not mix `"2026-11-27"` (a calendar date) with `"2026-11-27T08:20:00Z"` (an instant in time). These two types carry different meanings.

## 11. Defining the Contract with JSON Schema

JSON Schema lets you describe objects, arrays, data types, and constraints so machines can validate them. Below is an example of an **order creation request** using JSON Schema Draft 2020-12.

### 11.1. Valid Request

~~~json
{
  "customerId": "CUS-81",
  "items": [
    {"sku":"BK-01","quantity":2},
    {"sku":"PEN-09","quantity":3}
  ],
  "shippingAddress": {
    "line1": "12 Example Street",
    "city": "Hanoi",
    "countryCode": "VN"
  },
  "note": "Deliver during business hours"
}
~~~

### 11.2. Corresponding Schema

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://api.example.com/schemas/create-order-request.json",
  "type": "object",
  "required": ["customerId", "items", "shippingAddress"],
  "properties": {
    "customerId": {
      "type": "string",
      "minLength": 1
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 100,
      "items": {"$ref": "#/$defs/orderItem"}
    },
    "shippingAddress": {
      "$ref": "#/$defs/address"
    },
    "note": {
      "type": "string",
      "maxLength": 500
    }
  },
  "additionalProperties": false,
  "$defs": {
    "orderItem": {
      "type": "object",
      "required": ["sku", "quantity"],
      "properties": {
        "sku": {"type": "string", "minLength": 1},
        "quantity": {"type": "integer", "minimum": 1}
      },
      "additionalProperties": false
    },
    "address": {
      "type": "object",
      "required": ["line1", "city", "countryCode"],
      "properties": {
        "line1": {"type": "string", "minLength": 1},
        "city": {"type": "string", "minLength": 1},
        "countryCode": {
          "type": "string",
          "pattern": "^[A-Z]{2}$"
        }
      },
      "additionalProperties": false
    }
  }
}
~~~

Explanation:

| Keyword | Meaning in the example |
| --- | --- |
| `type: object` | Root request and related components must be objects |
| `required` | Field names required to be present |
| `properties` | Declares schemas for known fields |
| `type: array` | `items` must be an array |
| `minItems` / `maxItems` | Bounds item line count, preventing empty or oversized requests |
| `items` | Every element must satisfy the `orderItem` schema |
| `minimum: 1` | Quantity must be at least 1 |
| `$defs` and `$ref` | Reuses child schemas, avoiding duplicate definitions |
| `additionalProperties: false` | In this illustrative request schema, rejects fields outside the allowlist |

**The limits in this example are illustrative assumptions** and must be verified against business requirements and system capacity. JSON Schema validation does not automatically check conditions like whether the SKU exists, the customer is authorized to use the address, or stock is sufficient.

### 11.3. Separating Syntax, Schema, and Business Validation

| Level | Example error | API behavior |
| --- | --- | --- |
| **JSON syntax** | Missing brace, trailing comma | Reject unparseable body |
| **Schema** | `items` is a string instead of array; `quantity = 0` | Report invalid field and constraint |
| **Business** | SKU does not exist, order exceeds credit limit, insufficient stock | Return appropriate business error and do not create invalid order |
| **Authorization** | Caller places order for a customer outside their tenant | Enforce authorization on server, never rely only on schema |

JSON Schema validates structure, but **does not replace business and security validation**.

## 12. Request and Response Schemas Do Not Have to Match

A common mistake is reusing **one single schema for create, update, and read**, even though each operation involves different permissions and states.

Example order creation request:

~~~json
{
  "customerId": "CUS-81",
  "items": [
    {"sku":"BK-01","quantity":2}
  ],
  "shippingAddress": {
    "line1":"12 Example Street",
    "city":"Hanoi",
    "countryCode":"VN"
  }
}
~~~

Order read response:

~~~json
{
  "id": "ORD-42",
  "status": "confirmed",
  "customerId": "CUS-81",
  "items": [
    {
      "lineId": "LINE-1",
      "sku": "BK-01",
      "quantity": 2,
      "unitPriceMinor": 125000
    }
  ],
  "shippingAddress": {
    "line1":"12 Example Street",
    "city":"Hanoi",
    "countryCode":"VN"
  },
  "createdAt": "2026-11-27T08:20:00Z",
  "totalMinor": 250000,
  "currency": "VND"
}
~~~

The server generates `id`, `status`, `lineId`, timestamps, and finalized prices. Clients **must not be allowed to supply** these fields simply because they appear in the response.

In the contract:

- `CreateOrderRequest` describes data **the client may send**.
- `OrderResponse` describes data **the server returns**.
- `UpdateOrderRequest` or a patch schema restricts which attributes **may be modified**.

This prevents **mass assignment**: if the server maps every incoming JSON field straight into a database entity, a client could send `status: "paid"` or `isAdmin: true` to overwrite unauthorized values.

### 12.1. Opening/Closing Schemas in the Right Places

`additionalProperties: false` in a **request** catches typos and rejects disallowed fields, though it can prevent newer clients from sending new fields to older servers. Decisions must align with versioning policy.

For **responses**, clients should be built **not to break when the server adds optional fields**, if the contract commits to evolving that way. A client parser configured to reject every unknown field can create its own breaking change even when the server merely adds metadata.

Do not apply the same "tightly close every object" rule to both requests and responses without considering compatibility strategy.

## 13. Putting Schemas into an HTTP/OpenAPI Contract

Object/array shapes must also tie into **methods, content types, status codes, and errors**. Example order creation API:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json

{
  "customerId": "CUS-81",
  "items": [{"sku":"BK-01","quantity":2}],
  "shippingAddress": {
    "line1":"12 Example Street",
    "city":"Hanoi",
    "countryCode":"VN"
  }
}

HTTP/1.1 201 Created
Location: /v1/orders/ORD-42
Content-Type: application/json

{
  "id":"ORD-42",
  "status":"confirmed",
  "items":[
    {"lineId":"LINE-1","sku":"BK-01","quantity":2}
  ]
}
~~~

In OpenAPI documentation, each operation should specify `requestBody.content.application/json.schema` and its corresponding `responses`. Short example:

~~~yaml
paths:
  /v1/orders:
    post:
      summary: Create an order
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Order created
          headers:
            Location:
              description: URI of the created order
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderResponse'
        '422':
          description: Validation failed
~~~

The snippet above only illustrates the operation section; when implementing, define full component schemas and error responses. If the API uses OpenAPI 3.0, certain rules for representing nullable fields and schema dialects differ from OpenAPI 3.1/JSON Schema 2020-12; use **the exact specification version chosen by the project**.

## 14. Structural Errors Should Be Returned in Actionable Form

A client needs to know **which field failed**, **which constraint was violated**, and **how to fix it**, not just a message saying "Invalid payload."

Example request:

~~~json
{
  "customerId": "CUS-81",
  "items": [
    {"sku":"BK-01","quantity":0}
  ],
  "shippingAddress": {
    "line1":"12 Example Street",
    "countryCode":"VN"
  }
}
~~~

The error response can use Problem Details with API-defined extension fields:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/validation-failed",
  "title":"Validation failed",
  "status":422,
  "errors":[
    {
      "path":"/items/0/quantity",
      "code":"MIN_VALUE",
      "message":"Quantity must be at least 1."
    },
    {
      "path":"/shippingAddress/city",
      "code":"REQUIRED",
      "message":"City is required."
    }
  ]
}
~~~

`errors`, `path`, and `code` in this example are **custom extension fields of the API**, not a mandatory part of the Problem Details standard. JSON Pointer paths help clients map errors to data locations, though escaping rules for special keys and protection of sensitive data must be published.

Never return stack traces, SQL statements, or secret values in error bodies. Bound total error counts and message lengths to prevent oversized responses.

## 15. Compatibility When Changing Structures

Once a contract is used by multiple consumers, every object/array change must be evaluated from both **old client with new server** and **new client with old server** perspectives.

| Change | Risk | Mitigation |
| --- | --- | --- |
| Add optional field to response object | Strict schema-checking clients may reject unknown fields | Publish policy allowing clients to ignore unknown response fields |
| Add required field to request | Old clients omitting the field will be rejected | Avoid changing in place or create a new version |
| Change `customerId` string to `customer` object | Old clients fail parsing type | Consider a new field and phased migration |
| Change `items` from array to object keyed by SKU | Breaks all list-iteration code | Keep old schema or release a new version |
| Change `items: []` to `items: null` | Clients may crash or behave differently | Keep cardinality and null semantics stable |
| Change `totalMinor` from integer to string | Breaks type handling | Introduce a new field/version if precision must change |
| Change field meaning while keeping the same name | Causes silent bugs worse than type changes | Manage as a semantic breaking change |
| Add a new `status` value | Clients using switch without default may misbehave | Publish unknown-status handling or version |
| Change array ordering that clients rely on | Clients render or process data wrongly | Define and maintain sorting rules |
| Add huge nested object | Increases bandwidth and parse latency | Consider summary, links, or opt-in expansion |

**Compatibility is not just "JSON still parses."** Two versions can both be syntactically valid while differing in currency meaning, timestamp semantics, visibility permissions, or element order, causing integrating systems to process data incorrectly.

### 15.1. Evolution Strategy

1. Choose stable, specific field names; avoid ambiguous abbreviations.
2. Separate request/response schemas by operation intent.
3. Prefer adding optional fields for new needs, with clear semantics.
4. Never change the type of a published field without a migration plan.
5. Do not repurpose an old field to convey an entirely new meaning.
6. Use versioning when making incompatible shape or semantic changes.
7. Test both old and new consumers, not only the new endpoint.

## 16. Security and Performance of Nested Structures

### 16.1. Do Not Return Entire Internal Objects

A customer object in the database might contain:

~~~text
customer_id
display_name
email
password_hash
internal_risk_score
kyc_documents
created_at
~~~

Do not serialize this entire object into the Order API's `customer` field. The response schema must **explicitly select fields allowed for disclosure**. Especially in deeply nested arrays, enforce authorization **on every child resource**; permission to view an order does not imply permission to view all of the customer's KYC documents or payment data.

### 16.2. Limit Depth, Element Counts, and Body Size

A deeply nested request or one containing arrays with millions of elements can exhaust server CPU, RAM, or stack during parsing/validation.

Enforce limits on:

- **Request body size**.
- **Maximum nesting depth** where supported by the parser/validator.
- **Array element count** via `maxItems`.
- **String length** via `maxLength`.
- Number of objects and dynamic keys if allowed by the schema.
- Number of records returned in lists and expansion depth.

Large responses increase latency, bandwidth cost, parse time, and memory pressure. Pagination, field selection, and dedicated endpoints can make the contract easier to use.

### 16.3. Avoid Untrusted Data in Dynamic Keys

If object keys are generated from user input, guard against keys that cause issues in object/map handling code, especially when clients map JSON to objects with prototypes or evaluate dynamic paths. Use safe parsers and map types; never execute keys as code or use them directly to access unauthorized resources.

## 17. Workflow for Designing Objects/Arrays from a Business Requirement

A practical workflow:

1. **Identify consumer tasks**: which screens, workflows, or services need to read/write what data?
2. **List entities and relationships**: Order, OrderItem, Customer, Address, Shipment.
3. **Choose the root resource**: what does the URI and response represent?
4. **Determine cardinality**: is a field a single string/object or an array collection?
5. **Decide nesting vs referencing**: based on lifecycle, size, permissions, and usage frequency.
6. **Name fields and pick types**: IDs, prices, timestamps, statuses, units.
7. **Finalize required, optional, null, and missing** per operation.
8. **Define schemas and validation**: JSON Schema/OpenAPI, limits, and errors.
9. **Assess security and performance**: field filtering, depth, pagination, quotas.
10. **Check compatibility**: which changes could affect existing clients?

### Example Design Decisions for an Order Response

| Question | Sample decision | Reason |
| --- | --- | --- |
| Multiple order lines? | `items` is an array of objects | Need quantity and SKU per line |
| Does each line have an ID? | Include `lineId` | Easy referencing without relying on position |
| Shipping address? | Nested object `shippingAddress` | Data belongs to the order at placement time |
| Customer? | `customerId` and optional summary/link | Independent resource with separate access control |
| Payments? | Related URI or minimal summary | Sensitive, multiple transactions/statuses |
| Large status history? | Paginated endpoint | Prevents Order response from growing unboundedly |
| No tags? | `tags: []` if schema promises always present | Consistent client handling |
| Client updates order status? | Dedicated operation, no free-form edit | Status depends on business rules and permissions |

## 18. Self-Check Exercises

### Exercise 1 — One Element or an Array?

An endpoint returns `"items":{"sku":"BK-01"}` when an order has one line, and `"items":[...]` when it has two or more lines. What is the problem?

**Hint:** Clients must handle two types; always use a **consistent array**, even with a single element.

### Exercise 2 — Null, Empty, or Missing?

How does `{"tags":[]}` differ from `{"tags":null}` and `{}`? Can they automatically be treated as equivalent?

**Hint:** Do not treat them as equivalent by default. The schema and business rules must describe the difference between an empty list, `null`, and an omitted property.

### Exercise 3 — Over-Nesting

GET on a customer returns every order, every payment, and every audit event in one body. Name three risks and an alternative design.

**Hint:** Large payloads, high latency/CPU, permission leaks, and difficulty paginating; return summaries, link URIs, and paginated endpoints.

### Exercise 4 — Required and Null

A schema declares `required: ["note"]` while `note` has `type: ["string","null"]`. Is `{"note":null}` valid?

**Hint:** Yes, given those constraints; `required` only checks that the field is present, while `type` permits `null`.

### Exercise 5 — Parallel Arrays

An API returns a list of SKUs and quantities in two separate arrays. Why is this design fragile?

**Hint:** The two arrays can drift out of sync through filtering or sorting; use an array of objects where each object contains both SKU and quantity.

### Exercise 6 — Version Compatibility

The server adds a `riskLevel` field to a response, and an old client configured its parser to reject fields outside its schema. Where does the issue lie?

**Hint:** Evolution policy and unknown-field handling must be agreed upon. Adding a field can be safe for tolerant clients, yet break strict clients.

### Exercise 7 — PATCH with Null

A client sends `{"nickname":null}` with `Content-Type: application/merge-patch+json`. Is this assigning a normal nullable value?

**Hint:** Not by default. Under JSON Merge Patch, `null` in a patch object normally means **remove the property**.

### Exercise 8 — Is Schema Enough for Security?

An order creation request passes JSON Schema validation, yet contains a `customerId` belonging to another tenant. Can it be accepted because the schema passed?

**Hint:** No. The server must enforce authorization and business rules independently of JSON shape validation.

## 19. Checklist Before Publishing an API Schema

- [ ] **Objects** represent meaningful entities/attribute groups with clear, unique field names.
- [ ] **Arrays** are used consistently for collections; never turned into objects when containing one item.
- [ ] **Minimum/maximum element counts, ordering, and stable IDs** are defined for referenceable items.
- [ ] No parallel arrays are used when each element has multiple related attributes.
- [ ] Nested structures have reasonable depth and do not mechanically mirror the entire database model.
- [ ] Child resources with separate lifecycles/permissions/queries are considered for **ID/URI referencing**.
- [ ] **Snapshots, summaries, and live data** are clearly distinguished when embedding related resources.
- [ ] Every field has a published type, unit, format, and meaning; avoid changing types when values are empty.
- [ ] **Required, optional, null, missing, and empty object/array** have consistent semantics.
- [ ] Create/update requests and responses have schemas matching write/read permissions to prevent mass assignment.
- [ ] JSON Schema/OpenAPI validates objects, arrays, item schemas, and critical bounds.
- [ ] Schema errors provide field locations and useful error codes without leaking sensitive data.
- [ ] Large lists include **pagination, max limits, and stable sort rules**.
- [ ] Payload size, depth, array size, and expansion limits are tested under realistic load.
- [ ] Structural changes have a **version compatibility** plan and contract tests against old clients.
- [ ] **Object-level authorization**, field filtering, and exclusion of uncontracted internal data are verified.

---

**Takeaway:** **Objects** suit entities and named attribute groups; **arrays** suit collections of consistently structured elements; **nested structures** should be used when data is tightly bound to the parent context and bounded in size. An easy-to-use API contract clarifies **types, cardinality, required/optional/null, ordering, IDs, limits, validation, and compatibility**, allowing clients to integrate safely, handle data simply, and avoid surprises as data or systems evolve.
