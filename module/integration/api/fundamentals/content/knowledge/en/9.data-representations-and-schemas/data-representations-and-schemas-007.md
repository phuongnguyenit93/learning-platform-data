# Field Naming Conventions and Maintaining Consistency Across the Entire API

## 1. Field Names Are Part of the Contract, Not Just Coding Style

Two systems can agree on the exact same business meaning and still fail to integrate simply because they use different field names. For example, system A sends:

~~~json
{
  "orderId": "ord_42",
  "customerId": "cus_8",
  "createdAt": "2026-11-27T09:00:00Z"
}
~~~

While system B expects:

~~~json
{
  "order_id": "ord_42",
  "customer_id": "cus_8",
  "created_at": "2026-11-27T09:00:00Z"
}
~~~

To a human reader, these two objects are easy to match. Yet to JSON and many deserialization libraries, **orderId** and **order_id** are **two distinct property names**. If side B only expects **order_id**, the value of **orderId** from A will not automatically populate that field.

The risk grows even larger when an API mixes multiple naming styles within the same contract:

~~~json
{
  "OrderID": "ord_42",
  "customer_id": "cus_8",
  "createdAt": "2026-11-27T09:00:00Z",
  "TotalAmount": 125000,
  "currency_code": "VND"
}
~~~

Clients must memorize per-field exceptions. SDKs may generate inconsistent property names; maintainers easily introduce bugs when adding endpoints; partners can send wrong keys without noticing. Worse, **TotalAmount** does not indicate what currency it is, whether it is in major or minor units, or whether it is an integer or decimal.

In the chapter **Data Representations and Schema Contracts** of **INTEGRATION_API_FUNDAMENTALS**, field naming must be treated as a **communication contract design decision between systems**. This decision directly affects request-response models, HTTP, exchanged data, errors, versioning, compatibility, security, and operational performance.

**After this lesson, learners should be able to:**

1. Choose naming conventions for JSON, URIs, query parameters, and HTTP headers without mixing rules across layers.
2. Define names based on **business semantics**, data types, units, relationships, and identifier scopes.
3. Keep the same concept consistent across requests, responses, lists, filters, events, and schema documentation.
4. Use OpenAPI/JSON Schema, serialization tools, and contract tests to detect misnamed fields.
5. Evaluate whether renaming is a compatible change or a **breaking change** and plan controlled migrations.

> **Core principle:** A good field name must be **stable, consistent, unambiguous, and accurately reflect data meaning**. Picking camelCase or snake_case is necessary, but it only solves a small part of the problem.

## 2. What JSON Guarantees and What JSON Leaves Undecided

### 2.1. JSON Property Names Are Case-Sensitive Strings

In a JSON object, member names are strings. The following keys **are not one shared key**:

~~~json
{
  "orderId": "A",
  "OrderId": "B",
  "order_id": "C",
  "orderID": "D"
}
~~~

Even though the example values differ merely for illustration, these names are syntactically independent in JSON. JSON has no built-in rule normalizing **OrderId** to **orderId**. Libraries offering case-insensitive mapping or automatic snake_case conversion are **library/configuration features**, not default JSON semantics.

**JSON does not mandate camelCase, snake_case, or PascalCase.** Therefore, the API team must publish its own convention and adhere to it.

### 2.2. Avoid Duplicate Member Names

A payload like the following should never be considered a valid contract:

~~~text
{
  "orderId": "ord_42",
  "orderId": "ord_43"
}
~~~

In the JSON specification, object member names **SHOULD** be unique; when duplicated, implementations behave differently: taking the last value, taking the first value, raising an error, or retaining multiple pairs. Integration outcomes become unreliable.

**Recommended policy:** Never emit JSON with duplicate keys; if the parser supports duplicate-key detection, consider rejecting ambiguous requests before business processing. This is especially critical for fields like **amount**, **role**, **isAdmin**, **tenantId**, or **id**, where gateways and backends might read different values.

### 2.3. Field Order Does Not Define Business Meaning

The two objects below carry the exact same name–value pairs semantically:

~~~json
{"id":"ord_42","status":"PAID"}
~~~

~~~json
{"status":"PAID","id":"ord_42"}
~~~

Never design clients assuming **id always precedes status**. In the JSON data model, an object is an unordered set of name–value pairs; serialization libraries can reorder keys.

If a message requires ordering, use an **array** or a structure with explicit ordering constraints. Never use property order to identify schemas or versions.

## 3. Pick One Convention Per Contract Surface

A system can use different conventions **across layers** while remaining consistent. What must be avoided is accidentally mixing conventions within **the same layer**.

The table below is **one example set of design conventions**, not a mandatory HTTP/JSON specification rule:

| Surface | Example convention | Recommended pattern | Notes |
| --- | --- | --- | --- |
| **JSON property** | lowerCamelCase | **orderId**, **createdAt**, **totalMinorUnits** | Use one rule across all JSON objects |
| **Query parameter** | lowerCamelCase | **pageSize**, **createdFrom**, **sortBy** | Distinguish query names from paths; publish parsing rules |
| **Resource path** | Nouns, usually plural; kebab-case for multi-word | **/order-items**, **/payment-methods** | URIs are not JSON properties; keep structure and characters fixed |
| **Path parameter** in OpenAPI | lowerCamelCase | **{orderId}**, **{customerId}** | Placeholder names serve docs/tooling; URI position defines routing |
| **HTTP header** | Standard field names or published names | **Content-Type**, **Idempotency-Key**, **traceparent** | HTTP header names are **case-insensitive**; do not force JSON rules onto standard names |
| **String enum value** | Single domain-wide style | **PENDING**, **PAID**, **CANCELLED** | Wire enum values are case-sensitive and affect compatibility |
| **Problem Details extension** | lowerCamelCase | **requestId**, **errors**, **fieldPath** | Standard members keep standard names like **type**, **title** |
| **Database column** | Internal snake_case allowed | **created_at**, **order_id** | DB does not need to match JSON names; explicit mapping is required |

If an organization already uses **snake_case consistently on the wire**, do not switch to camelCase merely because examples in this lesson use camelCase. Choose a convention fitting the existing ecosystem, document it, and enforce it.

### 3.1. Do Not Rename Just to Match a Programming Language

A Java service has property **externalOrderId** and a Python worker has variable **external_order_id**. Both variables can represent the exact same JSON wire field **externalOrderId** when serializers are explicitly configured.

Never let a library's default naming policy dictate the public contract. **Wire name** is the public contract; **code property** and **DB column** are implementation details that can differ.

### 3.2. Acronyms Must Follow Specific Rules

Names prone to inconsistency:

~~~text
userID       vs userId
HTTPStatus   vs httpStatus
APIKey       vs apiKey
URL          vs url
SKU          vs sku
~~~

If choosing lowerCamelCase, one policy could be:

- **userId**, **orderId**, **externalOrderId**.
- **httpStatus**, **apiKey**, **callbackUrl**.
- **sku**, **skuId** if it genuinely identifies something distinct from the SKU code.

These are **project conventions**, not JSON standards. What matters is that names in the data dictionary, code generators, and linters stay aligned. Never create both **userID** and **userId** in the same API for the same concept.

## 4. Start with a Business Glossary, Not Letter Casing

Casing cannot fix names that are **semantically ambiguous**.

For example, an order system uses three names:

~~~text
total
amount
price
~~~

Without explanation, clients cannot tell whether **total** includes tax/discounts, what unit **amount** uses, or whether **price** is unit price or line total.

Before locking schemas, establish a **shared data dictionary**:

| Concept | Wire name | Type/format | Meaning and scope |
| --- | --- | --- | --- |
| Service-internal order ID | **id** inside Order object | string | Opaque identifier issued by Order API |
| Partner's order code | **externalOrderId** | string | Partner-issued; unique per tenant under contract |
| Customer identifier | **customerId** | string | References customer within authorized scope |
| Order status | **status** | enum string | Published status set |
| Total in minor currency units | **totalMinorUnits** | decimal-integer string | Count of smallest currency units per currency, not floating-point |
| Currency | **currency** | string | Currency code per published rule, e.g., **VND** |
| Creation time | **createdAt** | RFC 3339 date-time string | Timestamp when the system created the record |
| Update time | **updatedAt** | RFC 3339 date-time string | Timestamp when the record was updated per policy |
| Line item count | **itemCount** | nonnegative integer | Defined business count of items/lines, not blindly assumed equal to returned page array length |
| Line item list | **items** | array | Order lines included in the order representation |

The dictionary records more than names and types. It must also document **source of truth**, **requiredness**, **null/missing**, **units**, **mutability**, **security**, **limits**, and **version lifecycle** where needed.

### 4.1. Avoid Homonyms Across Services

In the Order API, **status** might be **PAID**. In the Export Job API, **status** or **state** might be **RUNNING**. Having two different domains use **status** is not inherently wrong; the danger is when two places both refer to *order status* while one uses **orderState** and the other uses **status** with mismatched values or meanings.

A useful rule:

> **Same domain + same concept + same representation → same name.** Different domain or different semantics → name clearly enough to prevent wrong assumptions.

## 5. Identifier Names: id, orderId, externalOrderId, and References

### 5.1. When to Use id vs a Contextual Name?

**Inside an Order object**, the field **id** usually has sufficient context:

~~~json
{
  "id": "ord_42",
  "customerId": "cus_8",
  "externalOrderId": "partner-a-2026-001"
}
~~~

Inside an event or an object holding multiple ID kinds, use clear contextual names:

~~~json
{
  "eventId": "evt_900",
  "orderId": "ord_42",
  "customerId": "cus_8"
}
~~~

If an event used **id**, **id2**, and **reference**, the receiver would struggle to tell relationships between entities.

**Not every root object is forced to use `id`.** A system may standardize on **orderId** inside Order itself. What matters is choosing **one rule per resource type** and applying it consistently across GET, POST responses, events, and docs.

### 5.2. IDs Are Opaque Strings When Specified by the Contract

An ID such as:

~~~json
{
  "orderId": "00000012345678901234"
}
~~~

must never be automatically coerced to a number. Coercing to a number can strip leading zeros or lose precision on JavaScript `Number` for very large values.

If the contract publishes **string**, clients must preserve the exact string—including casing, hyphens, and valid leading zeros. Never assume two IDs with the same numeric portion point to the same resource.

### 5.3. Uniqueness Scope Must Be Documented

All of the following can be completely valid with different scopes:

- **id** is unique within the Order API system.
- **externalOrderId** is unique only within **tenantId + partnerId**.
- **sku** is a product code within a catalog/tenant.
- **operationId** identifies a processing intent, not necessarily equal to the created resource's ID.

A field name does not guarantee uniqueness by itself. The contract must state uniqueness scope and conflict handling (**409 Conflict** or idempotent result when replaying the same intent).

### 5.4. Avoid Names with Inconsistent Meanings

~~~text
customer         <-- Object or ID?
customerKey      <-- Which key? Is it a security key?
customerCode     <-- Business code or technical identifier?
customerUuid     <-- Strictly UUID or just an old name?
customerId       <-- Customer identifier reference (clearer in many cases)
~~~

If **customer** holds a nested object, naming it **customer** can fit. If it holds a string ID, **customerId** makes the schema clearer. Do not attach technical suffixes like **Uuid** if the contract does not want to lock itself to UUID format in the future.

## 6. Boolean Names: Expressing Testable True/False Conditions

A boolean flag should answer a specific yes/no question.

| Ambiguous name | Semantically clearer name | Question |
| --- | --- | --- |
| **active** | **isActive** or **active** per a single convention | Is the resource active? |
| **deleted** | **isDeleted** | Has it been marked deleted? |
| **permission** | **canCancel** or an explicit permission model | Does the caller currently have permission to cancel? |
| **items** when holding only boolean | **hasItems** | Are there any items? |
| **default** | **isDefault** | Is this the default method? |

Two styles are both reasonable: **isActive** or **active**. Adding **is** to every boolean is not mandatory. However, if a project adopts **isX/hasX/canX** for boolean predicates, apply it consistently.

### 6.1. Avoid Double Negatives

Names like **isNotDisabled**, **noAccess**, and **disableAutoCancel** make `false` easy to misread.

Example:

~~~json
{
  "isNotDisabled": false
}
~~~

This value forces readers to reason through "not not disabled." Consider **isEnabled** or **isDisabled** with crisp semantics. If states are not pure opposites (for example **PENDING**, **SUSPENDED**, **DELETED**), use a **status** enum instead of contradictory flags.

### 6.2. Booleans Do Not Replace Complex State Models

~~~json
{
  "isPaid": true,
  "isCancelled": true,
  "isRefunded": false
}
~~~

Flags are not inherently wrong, yet "what state is the order in?" becomes hard to answer without business invariants. A **status** enum alongside supporting events/attributes can be clearer. Never collapse independent states into a single enum if business rules allow parallel states.

## 7. Time Names: Distinguishing Instants, Dates, Ranges, and Durations

Names like **date**, **time**, **timestamp**, **created**, and **duration** are insufficient without specifying value semantics.

| Meaning | Suggested name per example convention | Representation |
| --- | --- | --- |
| Creation instant | **createdAt** | RFC 3339 date-time, with offset or UTC |
| Update instant | **updatedAt** | RFC 3339 date-time |
| Payment instant | **paidAt** | RFC 3339 date-time or null/omitted per contract |
| Calendar delivery date | **deliveryDate** | Local calendar date **YYYY-MM-DD** |
| Filter range start | **createdFrom** | RFC 3339 date-time |
| Filter range end | **createdTo** | RFC 3339 date-time |
| Wait timeout in milliseconds | **timeoutMs** | Non-negative integer |
| Job execution duration | **durationMs** | Non-negative integer |
| Operating time zone | **timeZone** | Time zone identifier convention, e.g., **Asia/Ho_Chi_Minh** |

### 7.1. The At Suffix Should Only Be Used for Instants in Time

~~~json
{
  "createdAt": "2026-11-27T09:15:00Z",
  "deliveryDate": "2026-11-30",
  "timeoutMs": 5000
}
~~~

**createdAt** is a specific instant; **deliveryDate** is a calendar date with no time or time zone; **timeoutMs** is a time duration, not an instant.

Never name fields **deliveryDateAt** or **createdDuration** if meaningless. Never use **createdAt** with a numeric Unix epoch without publishing its type and unit, because clients may confuse seconds with milliseconds.

### 7.2. Names Do Not Replace Format and Time Zone Rules

~~~json
{
  "createdAt": "2026-11-27T09:15:00Z"
}
~~~

The name **createdAt** does not automatically enforce time zone understanding across clients. The contract must state:

- Whether timestamps use RFC 3339 strings or another specific form.
- Whether offsets/time zones are required or UTC is standardized.
- Sub-second precision and rounding behavior.
- Ordering and range boundaries, e.g., **createdAt >= from** and **createdAt < to**.

For instance, events may be stored in UTC while delivery dates are displayed in local time. If an API uses **date** for both, off-by-one-day bugs easily happen near midnight or across time zone switches.

### 7.3. From/To or Start/End Pairs?

Pick one clear pair. For instance, an API uses **createdFrom** and **createdTo** with the rule:

~~~text
createdFrom <= createdAt < createdTo
~~~

The words **from** and **to** do not by themselves state whether bounds are inclusive or exclusive. The contract must specify boundaries; if an API uses **startAt/endAt** in bodies yet **fromDate/toDate** in queries, explain their relationship or consider unifying them.

## 8. Money and Quantity Names: Clarifying Units, Types, and Precision

Simply naming fields **amount** or **price** rarely prevents financial bugs.

### 8.1. A Monetary Amount Needs Units and Semantics

Example:

~~~json
{
  "currency": "VND",
  "totalMinorUnits": "125000",
  "taxMinorUnits": "10000",
  "discountMinorUnits": "5000"
}
~~~

The values **totalMinorUnits**, **taxMinorUnits**, and **discountMinorUnits** use **decimal-integer strings** in this example contract to preserve precision across runtimes with JSON integer limits. Publish how minor units map to **currency**, what each total means, whether negative signs are allowed, and which fields already include tax or discounts.

Never slap on **MinorUnits** and assume every currency has the same number of decimal digits. Unit rules depend on the currency and contract; real data must be verified.

### 8.2. When Using Decimals, Name and Schema Must State It Clearly

Another contract might use:

~~~json
{
  "currency": "USD",
  "amountDecimal": "12.50"
}
~~~

**amountDecimal** here is an exact decimal string, not a JSON number. If a system uses JSON numbers, specify value domain, precision/scale, rounding, and behavior across runtimes. Field names give hints; **the schema and specification are what define types**.

### 8.3. Unit Suffix Conventions

| Ambiguous name | Clearer name | What to specify in the schema |
| --- | --- | --- |
| **duration** | **durationMs** | Milliseconds, non-negative integer |
| **size** | **sizeBytes** | Bytes, maximum limit |
| **weight** | **weightGrams** | Grams, measurement precision |
| **distance** | **distanceMeters** | Meters, integer or decimal |
| **discount** | **discountMinorUnits** or **discountPercent** | Fixed monetary amount vs percentage |
| **quantity** | **quantity** with clear unit/sku | Product count; whether fractions are allowed |

Do not tack unit suffixes onto variables whose meaning is already fixed by domain and schema if it just makes names pointlessly verbose; however, for data easily confused like **seconds/milliseconds**, **bytes/KiB**, or **major/minor currency units**, suffixes prevent severe bugs.

## 9. Enum Names, Status Codes, and Extensibility

An enum field typically involves a **property name** and a **value set**:

~~~json
{
  "status": "PAID",
  "paymentMethod": "BANK_TRANSFER",
  "fulfillmentStatus": "PENDING"
}
~~~

This example enum policy uses **UPPER_SNAKE_CASE**. A project choosing **paid** or **bank_transfer** can also be reasonable, provided it is **consistent system-wide**.

### 9.1. Do Not Reuse One Status Name for Different Meanings in the Same Object

~~~json
{
  "status": "PAID",
  "fulfillmentStatus": "PENDING"
}
~~~

**status** may be defined by the contract as overall order status; **fulfillmentStatus** is shipping/fulfillment status. If both fields have distinct value sets and sources of truth, document their distinction and relationship.

An alternative structure can be clearer:

~~~json
{
  "payment": {
    "status": "PAID"
  },
  "fulfillment": {
    "status": "PENDING"
  }
}
~~~

Inside sub-objects, **status** again has clear context. Both patterns have trade-offs; choose based on client needs, JSON nesting depth, and domain model.

### 9.2. Enum Values Are Part of the Contract

These values are distinct:

~~~text
PAID
Paid
paid
payment_completed
~~~

Never change **PAID** to **paid** just to match property casing. Clients may run exact switch/case matching.

When adding a new enum value, older clients may:

- Fail deserialization because the enum rejects the new value.
- Fall into a default branch and display the wrong state.
- Ignore or map to unknown depending on the SDK.

Therefore, **adding an enum value** requires compatibility evaluation; define **UNKNOWN**, **OTHER**, or unknown-value handling strategies from the start if appropriate and published. Never silently add sentinel values without evaluating business impact.

### 9.3. Business Codes Differ from Display Messages

~~~json
{
  "status": "PAYMENT_FAILED",
  "statusMessage": "Thanh toán không thành công."
}
~~~

Clients should branch on stable **status**, not rely on the Vietnamese string in **statusMessage**. Display messages can be localized, whereas codes and semantics must stay stable.

## 10. Nested Object, List, and Relationship Names

A list structure might look like:

~~~json
{
  "id": "ord_42",
  "items": [
    {
      "sku": "SKU-42",
      "quantity": 2,
      "unitPriceMinorUnits": "65000"
    },
    {
      "sku": "SKU-43",
      "quantity": 1,
      "unitPriceMinorUnits": "45000"
    }
  ],
  "shippingAddress": {
    "recipientName": "Nguyen Van A",
    "countryCode": "VN"
  }
}
~~~

### 10.1. Lists Usually Use Plural Nouns

**items**, **addresses**, **attachments**, and **events** are usually clearer than **itemList**, **addressArray**, or **eventRecords** when the value is an array. Still, some nouns have irregular plurals or represent specialized collections; do not apply English pluralization mechanically.

Array data needs a schema covering:

- **minItems/maxItems** if bounded.
- Whether elements are objects, strings, or IDs.
- Whether duplicate elements are permitted.
- Whether element order matters.
- How an absent list differs from an empty list.

### 10.2. Relationships: Object or ID?

Two different models:

~~~json
{
  "customerId": "cus_8"
}
~~~

~~~json
{
  "customer": {
    "id": "cus_8",
    "displayName": "Company A"
  }
}
~~~

If returning a full object, **customer** makes sense; if returning only an ID, **customerId** is clearer. Never make the same **customer** field a string on one endpoint and an object on another without corresponding schema/version definitions: clients end up guessing types and SDK generation breaks.

If supporting **expand/include**, the contract should state which fields are always present, which are expanded, and whether a separate field (**customerDetails**) is used to avoid changing types across requests.

### 10.3. Do Not Mix Counts with Returned Elements

~~~json
{
  "items": [
    {"id": "line_1"}
  ],
  "totalItemCount": 120,
  "pageItemCount": 1
}
~~~

**totalItemCount** may be the total items matching the filter; **pageItemCount** is the number returned on the current page. If you only name it **count**, clients cannot tell which scope the number represents.

If the total count is an **estimate**, say so explicitly (e.g., **estimatedTotalItemCount**) or use metadata indicating the calculation method. Good names provide hints, but never replace documentation on accuracy and query cost.

## 11. Consistency Across Create Requests, Read Responses, and Update Operations

An API may have distinct schemas for **creating**, **reading**, and **updating** a resource. You do not need to force every schema to look identical, but fields sharing the same meaning should keep the same name.

### 11.1. Example of One Data Intent End-to-End

**POST create order:**

~~~json
{
  "externalOrderId": "partner-a-001",
  "customerId": "cus_8",
  "items": [
    {"sku": "SKU-42", "quantity": 2}
  ]
}
~~~

**GET order after creation:**

~~~json
{
  "id": "ord_42",
  "externalOrderId": "partner-a-001",
  "customerId": "cus_8",
  "status": "CREATED",
  "items": [
    {"sku": "SKU-42", "quantity": 2}
  ],
  "currency": "VND",
  "totalMinorUnits": "130000",
  "createdAt": "2026-11-27T09:15:00Z",
  "updatedAt": "2026-11-27T09:15:00Z"
}
~~~

**PATCH order note:**

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-v2"

{"note":"Deliver in the morning"}
~~~

Fields such as **id**, **status**, and **createdAt** can be **read-only and server-managed**. Do not require clients to send them on order creation just to make request and response share an identical field list.

### 11.2. Same Name Does Not Guarantee Same Write Permissions

The contract must specify which fields are:

- **required** in a create request.
- **optional** or present only in responses.
- **readOnly** generated by the server.
- **writeOnly** when sensitive data is accepted on input only.
- Updatable via PATCH/PUT, and in which resource states.

For instance, the server should set **createdAt**; never allow clients to alter system timestamps simply because the field appears in responses.

### 11.3. PATCH and JSON Pointer Depend on Exact Field Names

With **JSON Patch**:

~~~json
[
  {
    "op": "replace",
    "path": "/shippingAddress/recipientName",
    "value": "Nguyen Van B"
  }
]
~~~

**path** is a JSON Pointer and must target the exact wire field name. Changing **shippingAddress** to **shipping_address** breaks old paths. With **JSON Merge Patch**, keys in the patch are also actual member names, so renaming fields alters update semantics.

Specifically, the behavior of **missing fields**, **null**, and **empty strings** in PATCH must be documented per media type; you cannot guess from field names. In JSON Merge Patch, **null** is a member-deletion directive per merge patch rules; APIs must plan how business null values are represented.

## 12. Field Names in Queries, Filters, Sorting, and Pagination

A client might call:

~~~http
GET /v1/orders?customerId=cus_8&createdFrom=2026-11-01T00%3A00%3A00Z&pageSize=50&sort=createdAt:desc HTTP/1.1
Host: api.example.test
Accept: application/json

~~~

A unified policy might specify:

| Role | Name | Meaning |
| --- | --- | --- |
| Filter by customer | **customerId** | Same `customerId` identifier as in JSON |
| Filter start time | **createdFrom** | Lower bound of `createdAt` |
| Filter end time | **createdTo** | Upper bound of `createdAt` |
| Results per page | **pageSize** | Requested element count, bounded |
| Next page token | **pageToken** | Server-issued opaque value |
| Select ordering | **sort** | Per published syntax, e.g., `createdAt:desc` |
| Select response fields | **fields** | List of canonical field names, if supported by API |

Query parameter names **are not automatically transformed by JSON property rules**. If a client sends **customer_id**, the server is not required to treat it as **customerId**. For queries, parameter matching and meaning are governed by the API contract/implementation; do not rely on HTTP header case-insensitivity rules.

### 12.1. Filters Should Use Domain Data Names

If the response property is **createdAt**, filters **createdFrom/createdTo** are clearer than **timeBegin/timeEnd** on one endpoint and **dateMin/dateMax** on another. If an API adopts a filter syntax like:

~~~text
filter[createdAt][gte]=...
filter[createdAt][lt]=...
~~~

then publish its syntax, percent-encoding, and boundary rules. Never simultaneously support three different filter syntaxes merely because different teams preferred different styles.

### 12.2. Case Sensitivity of Paths and Queries

In URIs, scheme and host have case-insensitive rules, whereas **paths and queries must not be arbitrarily re-cased by clients** because interpretation depends on the endpoint/application and URI normalization rules.

Example:

~~~text
/v1/order-items?customerId=cus_8
/v1/Order-Items?CustomerID=cus_8
~~~

You cannot assume the two URLs are equivalent. Copy the exact spelling from the OpenAPI contract and tests. For path parameters, preserve ID values verbatim; never lowercase the entire URI.

### 12.3. Watch Out for Page Tokens and Field Selection

Cursors/page tokens are usually opaque strings. Never name a parameter **offset** if the value is actually a cursor that cannot be interpreted as a skipped row count. When returning:

~~~json
{
  "items": [],
  "nextPageToken": "opaque-token",
  "hasMore": true
}
~~~

the query should use a clearly related name such as **pageToken**, and document how **nextPageToken** is passed into the query.

If an API supports **fields=id,status**, selectable names must be **official wire names**; never accept database column names or runtime-specific aliases without explicit mapping rules.

## 13. HTTP Header Names Differ from JSON Property Names

HTTP header fields occupy a different namespace. Do not turn standard header names into camelCase just to resemble JSON.

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Authorization: Bearer <token>
Idempotency-Key: partner-a-order-001
traceparent: 00-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-bbbbbbbbbbbbbbbb-01

{"externalOrderId":"partner-a-order-001"}
~~~

### 13.1. Header Names Are Case-Insensitive

~~~text
Content-Type
content-type
CONTENT-TYPE
~~~

These are the exact same **HTTP header field name** under HTTP semantics. Conversely, JSON properties **createdAt** and **CreatedAt** are not automatically equivalent.

Avoid writing code that relies on specific header casing, or trying to preserve specific casing across HTTP/2 (where header field names are transmitted lowercase in header blocks).

### 13.2. Standard Headers, Contract Headers, and Business Properties

| Field | Location | Meaning |
| --- | --- | --- |
| **Content-Type** | HTTP header | Media type of request/response content |
| **Authorization** | HTTP header | Authentication credentials |
| **If-Match** | HTTP header | Conditional update against entity tag |
| **Idempotency-Key** | HTTP header per contract | Identifies the same processing intent when supported |
| **traceparent** | HTTP tracing header | Links distributed traces per tracing specification |
| **externalOrderId** | JSON body | Partner-supplied order code |
| **id** | JSON resource | API-issued resource ID |

Do not turn **Idempotency-Key** into **idempotencyKey** inside the JSON body and assume both are equivalent. If an API supports both, document which takes precedence, what happens when values conflict, and how it is tested.

### 13.3. Do Not Invent Custom Headers When Standard Semantics Exist

If HTTP already provides **If-Match** and **ETag** for conditional updates, prefer standard mechanisms over inventing **X-Expected-Version** without good reason. Custom headers have their place, but their names, values, limits, and security rules must be published.

## 14. Error Names, Metadata, and JSON Pointers Must Be Consistent

An API typically needs machine-readable error structures, such as **Problem Details**:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-Id: req-42

{
  "type": "https://api.example.test/problems/validation",
  "title": "Invalid input data",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "requestId": "req-42",
  "errors": [
    {
      "path": "/items/0/quantity",
      "code": "MIN_VALUE",
      "message": "quantity must be greater than or equal to 1."
    }
  ]
}
~~~

**type**, **title**, and **status** belong to the standard Problem Details vocabulary; **code**, **requestId**, and **errors** are extension members in this example contract. Never rename an extension to **error_code** on one endpoint and **errorCode** on another within the same error format.

**errors[].path** must use actual wire JSON names, not Java field names or SQL columns. If the request field is **items**, the error must point to **/items/0/quantity**, never **/order_lines/0/qty** just because the DB uses those names.

### 14.1. Align Error Codes with Field Names

Example codes:

~~~text
MALFORMED_JSON
VALIDATION_FAILED
EXTERNAL_ORDER_ID_ALREADY_EXISTS
QUANTITY_OUT_OF_RANGE
~~~

This is an illustrative code set. Error codes must be **stable**, carry specific meaning, and not depend on localized display messages. Field names inside error codes do not have to be camelCase, yet they must follow the API's enum/error code convention consistently.

### 14.2. Never Use Display Labels as Logic Keys

~~~json
{
  "code": "QUANTITY_OUT_OF_RANGE",
  "message": "Quantity exceeds allowed range."
}
~~~

Clients process **code**, not text matching on `"exceeds allowed range"` inside **message**. Messages can be translated without creating a breaking change to error codes.

## 15. Declaring Conventions with OpenAPI 3.1 and JSON Schema

One way to minimize drift is defining shared concepts under **components.schemas** and referencing them across requests/responses rather than retyping names and types everywhere.

Abbreviated **OpenAPI 3.1** example:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Create an order
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Order created.
          headers:
            Location:
              description: URI of the new order.
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '422':
          description: Invalid input data.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
  /v1/orders/{orderId}:
    get:
      summary: Look up an order
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Order.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '404':
          description: Order not found.
components:
  schemas:
    OrderItem:
      type: object
      additionalProperties: false
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
        quantity:
          type: integer
          minimum: 1
    CreateOrderRequest:
      type: object
      additionalProperties: false
      required: [externalOrderId, customerId, items]
      properties:
        externalOrderId:
          type: string
          minLength: 1
          description: Partner order code, unique per tenant under the contract.
        customerId:
          type: string
          minLength: 1
        items:
          type: array
          minItems: 1
          items:
            $ref: '#/components/schemas/OrderItem'
        note:
          type: [string, 'null']
          description: >
            May be omitted or null; null semantics must be published by business rules.
    Order:
      type: object
      required:
        - id
        - externalOrderId
        - customerId
        - items
        - status
        - currency
        - totalMinorUnits
        - createdAt
        - updatedAt
      properties:
        id:
          type: string
          readOnly: true
        externalOrderId:
          type: string
        customerId:
          type: string
        items:
          type: array
          items:
            $ref: '#/components/schemas/OrderItem'
        note:
          type: [string, 'null']
        status:
          type: string
          enum: [CREATED, PAID, CANCELLED]
          readOnly: true
        currency:
          type: string
          example: VND
        totalMinorUnits:
          type: string
          pattern: '^-?[0-9]+$'
          description: >
            Decimal integer string in minor currency units;
            sign rules and upper bounds are defined in the business contract.
        createdAt:
          type: string
          format: date-time
          readOnly: true
        updatedAt:
          type: string
          format: date-time
          readOnly: true
    ApiProblem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
        code:
          type: string
        requestId:
          type: string
        errors:
          type: array
          items:
            type: object
            properties:
              path:
                type: string
              code:
                type: string
              message:
                type: string
~~~

### 15.1. Naming Decisions Made Explicit

- JSON uses **lowerCamelCase**: **externalOrderId**, **customerId**, **totalMinorUnits**, **createdAt**.
- Path parameter is named **orderId** in both the URI template and parameter declaration.
- Header uses **Idempotency-Key**, not forced into camelCase.
- Reusing **OrderItem** avoids endpoints picking different names like **quantity/qty/count**.
- **CreateOrderRequest** is separated from **Order**: does not force clients to send server-managed **id/status/timestamp**.
- Enum **CREATED/PAID/CANCELLED** has a published value set.
- **note** illustrates optional and nullable in OpenAPI 3.1 JSON Schema; missing/null semantics must be documented.
- **totalMinorUnits** explicitly states its name, string type, numeric pattern, and unit rules rather than relying on the name alone.

### 15.2. What Schemas Do Not Automatically Resolve

OpenAPI/JSON Schema can express names, types, requiredness, bounds, and some structural rules. You still must clarify:

- Who owns **externalOrderId**, uniqueness per tenant, and duplicate handling?
- Which operations change **status**, and which state transitions are invalid?
- Does **totalMinorUnits** include taxes, fees, and discounts?
- Which precision/timezone policy applies to **createdAt**?
- How do absent, `null`, and empty `note` differ across create and update?
- Can the API add fields or enum values while old clients continue working?
- How are sensitive fields, tenant permissions, quotas, and error details governed?

Having a valid schema does not replace **business and operational contracts**.

### 15.3. Use Proper Type/Format Instead of Relying on Name Suffixes

A field named **createdAt** with schema **integer** forces clients to guess Unix timestamp units. A field named **quantity** with an unrestricted **string** schema lacks numeric bounds.

**Name, schema, examples, and actual data must share one meaning.** If they contradict one another, teams will pick different sources and integrations will fail.

## 16. Mapping Between Programming Languages and Wire Names

Consistency on the wire does not mean all internal code must use the same casing.

### 16.1. TypeScript

~~~typescript
interface OrderDto {
  id: string;
  externalOrderId: string;
  customerId: string;
  status: "CREATED" | "PAID" | "CANCELLED";
  currency: string;
  totalMinorUnits: string;
  createdAt: string;
  updatedAt: string;
}

const response = {
  id: "ord_42",
  externalOrderId: "partner-a-001",
  customerId: "cus_8",
  status: "CREATED",
  currency: "VND",
  totalMinorUnits: "130000",
  createdAt: "2026-11-27T09:15:00Z",
  updatedAt: "2026-11-27T09:15:00Z"
};
~~~

**TypeScript interfaces are compile-time checks only**; they do not validate JSON received over the network at runtime. Clients must still handle missing fields/values, wrong types, and unknown enum values per the contract.

### 16.2. Go

Go typically uses PascalCase for exported struct fields while using **JSON struct tags** to preserve wire names:

~~~go
type OrderDTO struct {
    ID              string `json:"id"`
    ExternalOrderID string `json:"externalOrderId"`
    CustomerID      string `json:"customerId"`
    Status          string `json:"status"`
    TotalMinorUnits string `json:"totalMinorUnits"`
    CreatedAt       string `json:"createdAt"`
}
~~~

Here **ExternalOrderID** is the Go identifier, while the emitted JSON field name is **externalOrderId**. Never let Go's export capitalization become the public wire contract just because a tag was omitted.

### 16.3. Java/Jackson

~~~java
public class OrderDto {
    @com.fasterxml.jackson.annotation.JsonProperty("externalOrderId")
    private String externalOrderId;

    @com.fasterxml.jackson.annotation.JsonProperty("totalMinorUnits")
    private String totalMinorUnits;

    // Getters/setters and other fields per implementation.
}
~~~

**@JsonProperty** makes JSON names explicit; if using an automatic naming strategy (such as snake_case), ensure it does not unexpectedly rename fields. Specific annotations and libraries depend on framework/version; this is only a mapping example.

### 16.4. Python

In Python, internal attributes might be **external_order_id**, yet when encoding/decoding public JSON, preserve **externalOrderId**:

~~~python
internal_order = {
    "external_order_id": "partner-a-001",
    "total_minor_units": "130000",
}

wire_order = {
    "externalOrderId": internal_order["external_order_id"],
    "totalMinorUnits": internal_order["total_minor_units"],
}
~~~

Never assume a Python serializer knows this mapping without configuring aliases or transformations. Test both read and write directions.

### 16.5. Be Careful with Automatic snake_case/camelCase Converters

A client might enable automatic key conversion:

~~~text
order_id  -> orderId
created_at -> createdAt
~~~

However, some names do not map one-to-one:

~~~text
URLId   -> urlId? uRLId?
api_key -> apiKey
IPv6Address -> ipv6Address? iPv6Address?
~~~

And there are names with **hyphens, digits, Unicode, and acronyms**. The safe approach is making **OpenAPI/schema the contract source**, using explicit mappings where needed, and testing real JSON across runtimes.

## 17. Boundaries Where Consistency Easily Breaks Down

### 17.1. REST JSON vs Event/Queue Messages

An API might return:

~~~json
{
  "orderId": "ord_42",
  "status": "PAID"
}
~~~

While an event producer emits:

~~~json
{
  "order_id": "ord_42",
  "order_status": "PAID"
}
~~~

If both payloads belong to **two separate contracts**, differing naming policies may be acceptable, provided adapters map accurately without ambiguity. If an organization aims to unify across HTTP and events, share the same domain names for the same meanings along with shared schemas and contract testing.

Events need dedicated fields for **eventId**, **occurredAt**, **eventType**, and **resourceId** or **orderId** per published semantics. Never reuse Order's **createdAt** as the event's **occurredAt**; the two instants can differ.

### 17.2. Database Columns Are Not API Fields

~~~text
DB: order_id, created_at, total_minor_units
API: id, createdAt, totalMinorUnits
~~~

This mapping can make sense when **id in the Order context** already identifies the order and the contract remains stable. Never serialize an ORM entity directly to the API such that renaming a DB column accidentally alters public responses.

### 17.3. Webhooks, CSV, XML, and Forms

A partner importing from CSV might use column **Order ID**, XML might use **OrderID**, while the JSON API uses **orderId**. Different formats have different naming conventions; maintain **mapping documentation** and run round-trip tests to prevent data loss. Do not force formats with different syntax rules to adopt identical syntax if it does not fit.

### 17.4. Mobile Clients and Code Generators

Generated SDKs may rename properties to valid identifiers in the target language, adding escaping or suffixes for reserved keywords. Therefore:

- Choose stable, generator-friendly names and avoid awkward reserved keywords when possible.
- Verify field names **on the wire**, not just property names inside the SDK.
- When renaming, update generated SDKs, examples, and contract tests together.
- Compiling an SDK cleanly is not enough; serialize/deserialize actual payloads.

## 18. Security Aspects of Field Names and Associated Data

Field names are not an authorization mechanism. An API with clear names can still leak or allow writes to sensitive data if unguarded.

### 18.1. Avoid Exposing Internal Fields via Auto-Serialization

Suppose an internal object has:

~~~text
tenantId
isAdmin
internalRiskScore
passwordHash
paymentProviderSecret
~~~

Never return all fields just because an ORM serializer outputs every property. Use public DTOs/schemas, an allowlist of exportable fields, tenant/resource permission checks, and masking rules.

Specifically, if a client sends **isAdmin: true** or **status: "PAID"**, the server must not bind it to the entity merely because the name and type match. That is a **mass assignment / over-posting** vulnerability; separate input fields from server-managed fields.

### 18.2. Use Clear Names to Avoid Confusing IDs Across Tenants

A system may have **userId**, **ownerId**, **createdByUserId**, and **customerId**. Do not use **id** everywhere and skip scope checks. The backend must still verify references belong to the caller's authorized scope even when names and types are valid.

### 18.3. Keep Sensitive Field Names and Values Out of Uncontrolled Logs

Validation errors might mention **/paymentCardNumber** or **/accessToken**. Field paths in error bodies can be helpful, yet never echo **actual values** or full request bodies. Debug field names and metadata must align with security policies and sensitivity levels.

### 18.4. Unicode and Confusable Names

JSON allows Unicode strings as field names, yet for public APIs consider a simple, easy-to-type, unambiguous **character set for field names**. Visually similar Unicode characters (homoglyphs), differing normalization forms, or accented characters in keys complicate debugging.

This **does not mean Vietnamese text cannot be used as data**: values in **displayName**, **note**, and **address** can certainly contain Unicode. Property naming conventions and text-value policies are two separate concerns.

## 19. Renaming a Field Is a Contract Change

Suppose API v1 returns:

~~~json
{
  "customer_id": "cus_8"
}
~~~

The team wants to switch to camelCase:

~~~json
{
  "customerId": "cus_8"
}
~~~

At the JSON level, **customer_id** and **customerId** are two distinct keys. For old clients expecting **customer_id**, a sudden switch causes missing data, deserialization failures, or fallback bugs.

**This is usually a breaking change**, even though the data type and value stay unchanged.

### 19.1. Changes That Can Break Clients

| Change | Risk |
| --- | --- |
| **created_at** → **createdAt** | Old clients cannot find the field |
| **userID** → **userId** | Case-sensitive JSON fails to map |
| **amount** → **amountMinorUnits** | Renames and may change meaning/units |
| **id** → **orderId** | Breaks old SDKs, JSON Patch, and field selectors |
| **status: "paid"** → **status: "PAID"** | Enum value spelling changed |
| **customerId: string** → **customerId: object** | Type change breaks old parsers |
| **createdAt: string** → **createdAt: integer** | Timestamp format changed |
| **note: null** → field omitted | Clients relying on presence fail |
| **itemCount** changed from total results to page element count | Name unchanged, **semantics** changed — still breaking |
| Query **pageSize** → **limit** | Old client requests stop working |
| Error field **errors[].path** → **fieldName** | Clients fail to display validation errors |

**Breaking changes are not limited to type changes.** Changing a field's meaning while keeping its name can be even more dangerous because clients still deserialize successfully and compute wrong numbers.

### 19.2. Controlled Migration Pattern

A common plan:

1. **Lock the new canonical name** and rationale for change.
2. **Inventory clients** using the old name (SDKs, batch jobs, webhooks, mobile apps).
3. **Publish a compatibility window** if feasible: server accepts the old name temporarily or provides a new API version.
4. **If temporarily returning both fields**, guarantee identical values, declare which is canonical, and set a sunset date for the old field.
5. **If a client sends both old and new names**, reject conflicting values or define an explicit precedence policy—never pick arbitrarily.
6. **Update OpenAPI, docs, SDKs, and examples**; mark the old field deprecated where appropriate.
7. **Measure traffic using the old field** if telemetry can be gathered safely and privacy-compliantly.
8. **Run contract tests across old and new clients**, announce end-of-support milestones, and only then remove the old field.

Example response during a transition period:

~~~json
{
  "customer_id": "cus_8",
  "customerId": "cus_8"
}
~~~

This is strictly a **temporary migration technique**, not a long-term standard design. Returning duplicates introduces ambiguity, bloats payloads, and complicates strict schema tooling. It is not mandatory if releasing a new API version is safer.

### 19.3. Requests Containing Both Names Need Conflict Rules

~~~json
{
  "customer_id": "cus_8",
  "customerId": "cus_9"
}
~~~

If the server simply keeps whichever appeared later or relies on parser order, it can corrupt business data and security checks. Migration contracts should **reject conflicting requests** with a clear error or apply a documented deterministic rule while still authorizing the chosen value.

### 19.4. Marking deprecated Is Not Enough Without a Migration Plan

OpenAPI provides **deprecated: true** on properties to warn tooling and readers. That flag does not alter runtime behavior, notify every client automatically, or guarantee an upgrade path. Concrete documentation, communication, testing, and deadlines are required.

## 20. Governing Naming Conventions Across Multiple API Teams

A convention living solely on a wiki page is easily forgotten. To keep consistency long-term, embed naming into **contract design and verification workflows**.

### 20.1. One "Source of Truth" for Names

Combine:

- **API style guide:** casing, acronyms, ID/time/units, enums, URL/query/headers, errors, and versioning.
- **Domain glossary:** definitions of concepts such as customer, buyer, payer, owner, order, payment.
- **OpenAPI/JSON Schema:** exact field names, requiredness, types, formats, constraints, examples.
- **Contract tests:** verify actual payloads match names/types/semantics, not just docs.
- **Governance/review:** owners responsible for approving new concepts, renames, and deprecations.

You do not need one "mega-schema" across all domains. Reuse **shared components** when they genuinely share meaning and lifecycle; avoid reusing a generic **status** type if each domain has distinct states.

### 20.2. What Can Automated Checks Catch?

An OpenAPI linter can be configured to flag:

~~~text
- JSON property not in camelCase.
- Property ending in "ID" instead of "Id" per project policy.
- Discouraged names: data, info, value, flag, contextless amount.
- Missing example/description on money/time/ID fields.
- Response using "created_at" while same resource uses "createdAt".
- Query parameters mixing snake_case and camelCase in one API.
- Enum values not following the chosen style.
- Properties renamed or removed compared to the previous contract version.
~~~

**These are suggested rule types**; not every linter includes them out of the box. Some require custom rules or schema diff checks.

Linters catch syntactic violations, yet cannot decide whether **totalAmount** includes tax or **customerId** matches tenant scope. That requires **business review**.

### 20.3. Review Process for a New Field

Ask:

1. Which concept does the field represent, and why is it not in the glossary yet?
2. Does an equivalent field exist in another endpoint/event? If so, which name should be reused?
3. Does the name sufficiently convey **data type, unit, domain, and ID scope**?
4. Does it show over-reliance on DB column names or internal class names?
5. Are schema, requiredness, nullability, defaults, and enum values clear?
6. Is the field client-supplied or server-managed, and what authorization applies?
7. How does adding/changing the field impact existing clients?
8. Can inputs, outputs, error paths, and query filters all be tested using the same name?

## 21. Field Naming and Compatibility Test Matrix

Suppose a contract chooses **camelCase** for JSON and queries, **UPPER_SNAKE_CASE** for enums, and canonical names **externalOrderId**, **customerId**, **totalMinorUnits**, **createdAt**. Test against **real wire payloads**, not just internal DTOs.

| # | Case | Verification expectation |
| --- | --- | --- |
| 1 | POST with exact **externalOrderId** name | Parsed and validated against schema |
| 2 | POST with **external_order_id** and no externalOrderId | Not silently mapped unless contract permits aliases |
| 3 | POST containing both externalOrderId and external_order_id | Clear unknown/alias policy; no duplicates created |
| 4 | POST containing duplicate JSON key | Parser/server handles safely per policy, avoiding ambiguity |
| 5 | externalOrderId with leading zeros | String preserved verbatim |
| 6 | externalOrderId as number instead of string | Rejected if schema requires string |
| 7 | GET Order response uses **id** | Client reads ID and follows Location |
| 8 | Event contains **orderId** | References published `Order.id` accurately |
| 9 | Field **status** receives PAID | SDK parses enum spelling cleanly |
| 10 | New unknown enum value | Client applies appropriate fallback/versioning behavior |
| 11 | Response createdAt has valid offset/timezone | Client parses instant accurately |
| 12 | createdAt contains invalid format value | Contract validation detects error |
| 13 | totalMinorUnits is a large integer string | No precision loss through JavaScript |
| 14 | totalMinorUnits has signs/leading zeros outside policy | Accepted or rejected per published rules |
| 15 | durationMs = 1000 | Client interprets as 1000 milliseconds, not seconds |
| 16 | **items: []** | Distinguishes empty list from missing field per schema |
| 17 | **note** omitted, null, empty | Clear create/PATCH behavior without conflation |
| 18 | PATCH JSON Pointer targeting **/shippingAddress/recipientName** | Server uses exact wire name/path |
| 19 | GET filter **customerId=...** | Query interpreted accurately within tenant scope |
| 20 | GET filter **CustomerID=...** | Query naming policy enforced, not relying on auto-casing |
| 21 | GET with **pageSize/pageToken** | Never confuses cursor with offset |
| 22 | Unicode/homoglyph JSON property name | Validation blocks ambiguous keys per policy |
| 23 | HTTP header **content-type** in lowercase | Interpreted as `Content-Type` per HTTP |
| 24 | Error **errors[].path** | Points to exact request JSON name, not DB name |
| 25 | Java/Go/Python DTO serializes Order | Emits exact published wire keys |
| 26 | Deserialize response with new optional field | Old clients per policy continue working |
| 27 | Change **created_at** to **createdAt** in new API version | Old clients are not silently broken |
| 28 | Transition period sends both old/new names with differing values | Server enforces deterministic conflict policy, not parser order |
| 29 | Client sends disallowed **isAdmin** field | Not bound to entity; over-posting protection verified |
| 30 | API queries another tenant's operation/customerId | Authorization is still enforced |
| 31 | Field selector uses canonical JSON names | Never accidentally accepts DB column names or secret fields |
| 32 | Webhook/event maps JSON through adapter | Round-trip preserves ID/time/enum/money meaning |

Tests must **verify both values and types**, not only key presence. In particular, **amountDecimal** might be spelled right while rounded incorrectly in an adapter—that is still a contract bug.

### 21.1. Contract Tests from OpenAPI

An automated test suite can:

1. Load the published schema for an endpoint.
2. Invoke the test API with valid requests.
3. Verify response JSON has exact names, types, required fields, and enums.
4. Run negative tests with mis-cased keys or wrong types.
5. Diff schemas against previous releases to catch renames, removed properties, and required/enum changes.
6. Test across relevant client runtimes and verify serialization.

Not every test tool automatically verifies money semantics, timestamps, or per-tenant uniqueness; add business assertions and reconciliation tests.

## 22. Case Study Exercise: Syncing Orders Across Three Systems

**Context:** Platform A exposes orders over a JSON API, ERP system B ingests the data, and shipping app C needs delivery details.

A returns:

~~~json
{
  "id": "ord_42",
  "externalOrderId": "POS-000042",
  "createdAt": "2026-11-27T09:00:00Z",
  "totalMinorUnits": "125000",
  "currency": "VND",
  "shippingAddress": {
    "recipientName": "Nguyen Van A",
    "countryCode": "VN"
  }
}
~~~

B stores fields in columns **order_id**, **created_at**, and **total_minor_units**. C expects **orderId**, **createdAt**, and **recipientName** in a webhook.

### 22.1. Questions to Clarify

1. Can A's Order **id** map to **orderId** in C's event? What relationship must be preserved?
2. If B uses column **created_at**, should A's public JSON be renamed to **created_at**?
3. Can **externalOrderId = POS-000042** be coerced to integer 42 for storage?
4. Does **totalMinorUnits** need to remain a string through JavaScript/ERP? What must be published about currency?
5. **recipientName** sits inside **shippingAddress**. Should the event sent to C use a nested structure or flat field? Which mapping must be confirmed?
6. If A wants to rename **shippingAddress** to **deliveryAddress**, why could this break JSON Patch, webhooks, or SDKs?
7. If the server receives both **recipient_name** and **recipientName**, how should mismatched values be handled?
8. What should be tested to ensure adapters do not skew timestamps, field names, or types?

### 22.2. A Controlled Mapping

| Concept | A — JSON Order | B — Internal DB | C — Webhook |
| --- | --- | --- | --- |
| Order ID | **id** | **order_id** | **orderId** |
| Source order code | **externalOrderId** | **external_order_id** | Send only if C needs it and is authorized |
| Creation time | **createdAt** | **created_at** | **createdAt** |
| Total amount | **totalMinorUnits** | **total_minor_units** | Send only if C needs it and understands units |
| Recipient | **shippingAddress.recipientName** | **recipient_name** | **recipientName** per C's contract |
| Country code | **shippingAddress.countryCode** | **country_code** | **countryCode** |

This table demonstrates that **different naming across systems is not inherently wrong** when backed by explicit adapters and schema mappings. Yet within each contract, **semantics, types, and scope** must remain consistent. Never treat internal DB names as justification for forcing public JSON to use snake_case, and never rename event fields without the receiver's confirmation.

### 22.3. Resolution Approach

- A keeps **Order.id** on A's wire; the adapter publishes the mapping **Order.id → Event.orderId**.
- B maintains its own DB schema without letting column names dictate public JSON.
- IDs are always preserved as strings, including leading zeros.
- Timestamps are preserved as timezone-explicit instants, never shifted to local dates unrequested.
- Monetary amounts preserve units and precision; if C does not need them, **do not overshare unnecessary data**.
- For nested fields, choose flat vs nested mapping per C's contract, document source paths, and test.
- For field renames, prepare versioning/migration instead of silent edits.

## 23. Review Checklist Before Locking an API Schema

Before releasing a schema, verify:

1. **Wire naming convention:** JSON camelCase/snake_case, acronyms, digits, and allowed characters are agreed upon?
2. **Business glossary:** recurring concepts across endpoints share exact meanings and names?
3. **IDs and scope:** `id`, `orderId`, `externalOrderId` have clear issuer, uniqueness, and types?
4. **Objects and relationships:** fields ending in `Id` are genuinely IDs; object fields have consistent names/types?
5. **Booleans:** names express true/false predicates without double negatives?
6. **Enums:** property names, value casing, new states, error codes, and unknown values have conventions?
7. **Time:** dates, datetimes, durations, offsets/time zones, and precision are distinguished?
8. **Units:** money, size, duration, and weight have clear names and types?
9. **Arrays/counts:** plurals, min/max, ordering, and total counts have exact meanings?
10. **Missing/null/empty:** the contract distinguishes field states, especially for PATCH?
11. **Request/response:** fields with identical meaning keep identical names; server-managed fields cannot be over-posted?
12. **Query/filter/sort:** query names clearly relate to JSON fields and use proper percent-encoding?
13. **HTTP headers:** standard header semantics and case-insensitivity are preserved, never confused with JSON?
14. **Error schema:** `code`, `requestId`, and `errors[].path` share one common structure and point to exact wire names?
15. **OpenAPI:** schemas, examples, required, format, enum, and business descriptions align?
16. **Runtime mapping:** Java/Go/Python/TypeScript serialize/deserialize exact names rather than relying on auto-naming luck?
17. **Security:** internal fields are not exposed, client-supplied `tenantId`/`isAdmin` are not trusted, and values do not leak in errors/logs?
18. **Compatibility:** field renames, casing, types, enums, aliases, and migration plans are checked?
19. **Contract tests:** positive/negative/round-trip tests and cross-version schema diffs run?
20. **Governance:** there is a data dictionary owner and review process for new field names?

## 24. Key Takeaways

- **JSON field names are part of the public contract.** **orderId**, **order_id**, and **OrderID** are not automatically equivalent; never let serializers alter naming uncontrollably.
- **Pick one stable convention per surface:** JSON, queries, URI paths, headers, and enums can have separate rules, but never mix them accidentally within the same surface.
- **Semantics matter more than casing:** IDs, money, time, booleans, statuses, lists, and counts must be named with clear scope, units, and meaning.
- **Same domain/concept should keep the same name across request-response-event**, unless an external contract requires explicit mapping.
- **Names, data types, schemas, examples, and implementations must match.** A nicely named property with the wrong type or unit is still a contract bug.
- **Renaming or altering a field's meaning can be a breaking change**, even when values look unchanged. Evaluate SDKs, queries, JSON Patch, webhooks, enums, and error paths.
- **Use OpenAPI, a data dictionary, explicit mappings, linting, and contract tests** to maintain long-term consistency.
- **Do not forget security and reliability:** field names never replace authorization, validation, idempotency, or protection against precision loss across runtimes.

**References:** [RFC 8259 — JSON](https://www.rfc-editor.org/rfc/rfc8259), [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0), [RFC 3339 — Date and Time on the Internet](https://www.rfc-editor.org/rfc/rfc3339), [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457), [RFC 6901 — JSON Pointer](https://www.rfc-editor.org/rfc/rfc6901), [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902), and [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396).

Consistent field naming makes **an API contract predictable, testable, and easy to evolve**. It is a small upfront design investment that significantly lowers integration, debugging, and versioning costs over the long run.
