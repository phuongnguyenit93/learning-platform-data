# Field-Level, Element-Level, and Data Path Errors

## 1. Why Is a Generic "Invalid Data" Message Not Enough?

When a client sends data to a REST API, errors do not always apply only to the request as a whole. A single property may be badly formatted, an item in a list may be missing data, or two individually valid fields may contradict each other. If the server only returns "Validation failed", the client struggles to highlight the exact input field to fix—especially in nested forms, line-item lists, or bulk imports.

Consider an order creation request:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <test-token>
Content-Type: application/json
Accept: application/problem+json

{
  "customer": {
    "email": "not-an-email"
  },
  "items": [
    {"sku": "BOOK-01", "quantity": 0},
    {"sku": "PEN-02", "quantity": 2}
  ],
  "currency": "VND"
}
~~~

There are two specific errors here:

- An invalid email value at path **/customer/email**.
- A quantity of 0 at path **/items/0/quantity**, meaning the first element of the items array.

A useful response must help the client answer **what went wrong, where it went wrong, and which rule needs to be satisfied**, without disclosing sensitive data or internal implementation details.

In the REST API design module, describing errors by field, element, and path ties directly into **HTTP statuses**, **JSON contracts**, **schemas/OpenAPI**, **validation**, **authorization**, and **client–server testing**. A good error format is part of the public contract, not merely log output.

> **Principle:** The HTTP status describes the request-level outcome; structured details pinpoint faulty locations inside the request. The two information layers complement—never replace—each other.

## 2. Distinguishing Three Error Granularities

| Error granularity | Question answered | Example | Illustrative location |
|---|---|---|---|
| **Field-level** | Which property violates a rule? | Invalid email format, quantity below 1 | /customer/email, /items/0/quantity |
| **Element-level** | Which item in an array/list/map has an issue? | Third line item has duplicate SKU, second element is invalid | /items/2, /items/1 |
| **Path-level** | Where in the JSON tree or input source is the location? | Nested objects, multi-level arrays, query params | /addresses/1/postalCode; query.page |

These three granularities are not mutually exclusive. A field-level error can live **inside an array element**, so the path combines both field names and element indices.

Also distinguish the error location from the rule category:

- **Syntactic error:** unparseable JSON, wrong content type, or type mismatch at a location.
- **Constraint violation:** valid JSON violating a field rule, such as quantity must be greater than 0.
- **Cross-field invariant:** two or more fields must be validated together, such as endAt must be after startAt.
- **Cross-element invariant:** two elements in the same list share a duplicate SKU, or allocation percentages exceed 100%.
- **Resource/business conflict:** existing system state conflicts with the request, such as an already-used order key.

**Do not assign every error to an arbitrary field** when the nature of the constraint spans the entire request. Clients need to know whether an error belongs to one input box, one row, or the entire form.

## 3. What Should the Error Contract Contain?

An API can use the **Problem Details for HTTP APIs** format per RFC 9457 with media type **application/problem+json**. The standard defines fields like type, title, status, detail, and instance; extension fields express structured validation details.

**Important:** RFC 9457 **does not standardize** an invalid-params array with a fixed schema. If an API uses invalid-params, it is an **API-defined and documented extension**; clients must not assume every Problem Details API includes this field.

Example response matching the contract chosen for this lesson:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-7c91

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Validation failed",
  "status": 422,
  "detail": "The request has 2 errors that need fixing",
  "instance": "/api/orders",
  "requestId": "req-7c91",
  "invalid-params": [
    {
      "code": "EMAIL_INVALID",
      "message": "Email format is invalid",
      "source": {
        "in": "body",
        "path": "/customer/email"
      }
    },
    {
      "code": "QUANTITY_MIN",
      "message": "Quantity must be at least 1",
      "source": {
        "in": "body",
        "path": "/items/0/quantity"
      },
      "constraint": {
        "min": 1
      }
    }
  ]
}
~~~

The example chooses 422 because the server read the JSON and understood the content type, yet could not process the semantic instructions received. Some APIs use 400 for validation; what matters is **defining a consistent policy**, not assuming 422 is mandatory for every field error.

### 3.1. Problem Details top-level fields

| Field | Semantics | Recommendation |
|---|---|---|
| **type** | URI identifying the problem type | Use a stable URI, optionally linking to docs for that error type |
| **title** | Short title of the problem type | Stable per type, contains no secret data |
| **status** | HTTP status code of the error | Must match the response status line |
| **detail** | Description for the specific processing failure | Helpful, but never make machine contracts depend on prose |
| **instance** | Reference to the problem occurrence | May be a URI; avoid putting sensitive data in path/query |
| **requestId** | Extension for log/trace correlation | ID must not be treated as proof of access permission |
| **invalid-params** | Extension listing detailed errors | Must have a clear schema, locating rules, and size limits |

In real applications, requestId can also appear in headers or correlation contexts. When an ID appears in multiple places, keep the values consistent.

### 3.2. Fields of each detailed error

| Field | Example | Role |
|---|---|---|
| **code** | QUANTITY_MIN | Stable code for clients to handle by rule |
| **message** | Quantity must be at least 1 | Readable message, localizable |
| **source.in** | body, query, path, header | Where the input data came from |
| **source.path** | /items/0/quantity | Location in the body tree per API convention |
| **source.name** | page, X-Correlation-Id | Parameter name when source is not the JSON body |
| **constraint** | {"min":1} | Safe metadata helping clients guide fixes |
| **relatedPaths** | ["/startAt", "/endAt"] | Related fields in cross-field constraint errors |
| **itemId** | item-client-42 | Stable element identifier if supplied by client and safe to return |

Not every field is required on every error. For instance, a syntactically invalid request body cannot identify a valid field; an error tied to a whole-order business rule may **omit source.path**.

**`code` is the machine contract; `message` is human-readable prose.** Clients should prioritize code and source for handling rather than exact-matching message strings that can vary by language.

## 4. Data Paths: JSON Pointer and Path Conventions

One way to describe a location in JSON is **JSON Pointer** per RFC 6901. Its syntax uses segments starting with a forward slash and separated by `/`.

Given JSON:

~~~json
{
  "customer": {
    "email": "bad-email"
  },
  "items": [
    {"sku": "A", "quantity": 1},
    {"sku": "B", "quantity": 0}
  ]
}
~~~

Valid JSON Pointers to existing values:

| Pointer | Location | Value |
|---|---|---|
| /customer | customer object | Object containing email |
| /customer/email | email field | "bad-email" |
| /items | Entire items array | Array |
| /items/0 | First element | SKU A object |
| /items/1/quantity | quantity field of second element | 0 |
| Empty string | Entire JSON document | Root object |

**Array indices are 0-based**: /items/0 is the first element, /items/1 is the second. Never use /items/1 to mean the first row following 1-based UI numbering.

### 4.1. Character escaping rules

Inside a JSON Pointer **reference token (segment name)**:

- Tilde **~** is escaped as **~0**.
- Forward slash **/** is escaped as **~1**.

Example:

~~~json
{
  "tax/rate": 10,
  "display~name": "Notebook",
  "items": [
    {
      "a/b~c": "x"
    }
  ]
}
~~~

| Actual name or location | JSON Pointer |
|---|---|
| Property tax/rate | /tax~1rate |
| Property display~name | /display~0name |
| Property a/b~c in first element | /items/0/a~1b~0c |

When decoding, the right order is **~1 → /** followed by **~0 → ~**, avoiding misinterpreting strings like ~01. When encoding, replace **~ → ~0** first, then **/ → ~1**.

### 4.2. Pointers and other path syntaxes are not the same

| Format | Example | Notes |
|---|---|---|
| JSON Pointer | /items/1/quantity | RFC 6901; uses / and ~0, ~1 escaping |
| Bean Validation / Spring field path | items[1].quantity | Commonly seen in Java binding errors |
| JSONPath | $.items[1].quantity | Different query language; different syntax and expressiveness |
| HTTP parameter path | query.page or header.X-Request-Id | Not a node in a JSON body |

Do not leak framework field paths into a public contract without specifying the syntax. JavaScript, iOS, or partner clients may not understand expressions like items[1].quantity.

### 4.3. Missing fields do not create a JSON Pointer to an existing value

Suppose the body is:

~~~json
{
  "customer": {
    "name": "Lan"
  }
}
~~~

The field customer.email **does not exist**. The string /customer/email looks like a JSON Pointer, yet **does not resolve to an existing value**. This is an important distinction:

- **Pointer to actual data:** /customer/name or /customer.
- **Path of the schema-expected field:** /customer/email, even when absent.

If an API declares source.pointer as a **standard JSON Pointer pointing to a value in the body**, do not emit /customer/email assuming it resolves. A safe way to express it:

~~~json
{
  "code": "REQUIRED",
  "message": "Missing email field",
  "source": {
    "in": "body",
    "pointer": "/customer"
  },
  "missingProperty": "email"
}
~~~

Another design is **defining source.path as the path to the expected location**, allowing paths that do not yet exist, and documenting clearly that this is an **application convention using JSON Pointer syntax**, without guaranteeing a resolvable JSON Pointer. This lesson's examples follow this source.path convention, reserving source.pointer only when guaranteeing the pointer resolves to an existing value.

For an array element missing a field, you can point to the parent /items/1 and set missingProperty = "quantity". This is especially important when integrating with the **JSON:API** specification, where source.pointer is expected to point to an **existing** value in the request.

### 4.4. Missing field vs. field with null

These are two different situations:

~~~json
{"quantity": null}
~~~

~~~json
{}
~~~

With null, /quantity resolves to an existing value of null. With a missing field, /quantity does not resolve to any value. A contract may specify that both violate REQUIRED, yet messages, codes, and locations must be designed explicitly.

### 4.5. Element identity: index or ID?

In an array, index accurately locates elements within the **submitted request**. However, if the client reorders rows before displaying errors, /items/2 will no longer point to the original row.

You can support a client-provided identifier:

~~~json
{
  "items": [
    {"clientLineId": "line-a", "sku": "A", "quantity": 2},
    {"clientLineId": "line-b", "sku": "B", "quantity": 0}
  ]
}
~~~

The error response can add itemId = "line-b" alongside source.path = "/items/1/quantity". Clients should map errors **against the submitted form snapshot**, rather than applying an old index to highlight reordered data incorrectly. Only echo itemId if it came from a trusted request-scoped source or is safe to disclose.

## 5. Choosing the Right HTTP Status for the Error Type

| Scenario | Usually appropriate code | Why |
|---|---|---|
| Malformed JSON, unparseable | **400 Bad Request** | Server cannot read the request structure as required |
| Query param page cannot parse as a number | **400 Bad Request** | Invalid input parameter |
| JSON parsed, but email/quantity fails constraints | **400 or 422 Unprocessable Content** per contract | Both appear in real APIs; keep a consistent policy |
| New order conflicts with existing resource state, such as an already-claimed key | **409 Conflict** if reflecting a state conflict | Error tied to system state, not merely syntax |
| Precondition If-Match fails | **412 Precondition Failed** | Do not replace with a generic field error |
| Missing valid authentication | **401 Unauthorized** | Requires appropriate WWW-Authenticate challenge |
| Authenticated but lacks permission | **403 Forbidden**, or 404 if deliberately hiding | Never reveal sensitive field names or resource state |
| Resource path does not exist | **404 Not Found** | No resource served / permitted to be seen |
| Body exceeds server size limit | **413 Content Too Large** | Do not report as an invalid quantity field |
| Request Content-Type not supported | **415 Unsupported Media Type** | Different from valid JSON with invalid values |
| Rate limit exceeded | **429 Too Many Requests** | May use Retry-After per policy |
| DB timeout or programming bug | **Appropriate 5xx** | Never disguise server failures as client validation errors |

Per RFC 9110, **422 Unprocessable Content** applies when the server understands the content type and request syntax is valid, yet it cannot process the contained instructions. An API can use 422 for semantic validation errors without needing distinct status codes for every rule kind.

**Convention used throughout this lesson's examples:** 400 for syntax/parameter-level invalid input; 422 for constraints on a parsed body; 409 for resource state conflicts. This is an **illustrative convention for one API**, not an HTTP or Spring requirement.

### 5.1. Why not return HTTP 200 with success=false?

Example to avoid:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"message":"Invalid email"}
~~~

Without an extraordinary contract reason, 200 sends the wrong signal to gateways, monitoring, retry policies, SDKs, and clients. For requests rejected due to invalid input, return an **appropriate 4xx** and a standardized error body. The HTTP status must match the Problem Details status.

### 5.2. Do not attach validation details to authentication failures

Never return a list of missing fields for an **unauthorized** request if doing so reveals schemas, identifiers, or data states outside the caller's scope. Depending on design, authentication and authorization should be evaluated before disclosing detailed validation feedback.

Additionally, some errors can be rejected early at the gateway before reaching the application, such as 413 or 415. The error contract should specify expected consistency between gateway and application without promising every 4xx carries the same field-error array.

## 6. Field-Level Errors: Simple Validation with Sufficient Semantics

### 6.1. Required fields, formats, and value ranges

~~~json
{
  "customer": {"email": "bad-email"},
  "items": [{"sku": "A", "quantity": 0}],
  "currency": "VND"
}
~~~

Error kinds:

| Example code | Location | Meaning |
|---|---|---|
| REQUIRED | /customer/email if missing | Mandatory field was not supplied |
| EMAIL_INVALID | /customer/email if present but malformed | Does not follow email format |
| QUANTITY_MIN | /items/0/quantity | Value below lower bound |
| ENUM_UNSUPPORTED | /currency | Currency code unsupported by contract |
| TYPE_MISMATCH | /items/0/quantity | Data type incompatible with schema |
| STRING_LENGTH_MAX | /customer/name | String exceeds maximum length |

**Do not reuse a single code INVALID for every error type** when clients must act differently. Yet avoid inventing hundreds of codes tightly coupled to Bean Validation internals. Every public code must be clear, stable, and documented.

### 6.2. One field can have multiple constraints

For example, a username must be non-empty, meet a minimum length, and exclude forbidden characters. Two valid policies exist:

- Return **all detectable errors** for a field in one validation pass.
- Return **one prioritized error** per field to avoid flooding the UI with messages.

If an API applies priority ordering, publish/test its stability—for example REQUIRED before FORMAT, then RANGE. Do not rely on framework discovery order or set iteration order, which can fluctuate.

### 6.3. Do not arbitrarily return rejectedValue

Rejected values are sometimes tokens, card numbers, passwords, health data, or personal details. Validation responses and logs **should not echo raw values** unless there is a security-reviewed justification. A message like “Value is not accepted” is much safer than “Card number 4111... is invalid”.

## 7. Element-Level Errors in Collections

Element errors occur in primitive arrays, object lists, and bulk imports.

### 7.1. Arrays of simple values

~~~json
{
  "tags": ["java", "", "api"]
}
~~~

If tags cannot be blank, the error location is **/tags/1**. This is an **element-level** error with no child field.

~~~json
{
  "code": "TAG_BLANK",
  "message": "Tag must not be blank",
  "source": {"in": "body", "path": "/tags/1"}
}
~~~

### 7.2. Arrays of nested objects

~~~json
{
  "items": [
    {"sku": "A", "quantity": 2},
    {"sku": "B", "quantity": -1}
  ]
}
~~~

The error path is **/items/1/quantity**. It identifies both the **second element** and the **quantity property**. Returning only a generic error at /items leaves the client unsure which row needs fixing.

### 7.3. Cross-element constraints

~~~json
{
  "items": [
    {"sku": "A", "quantity": 2},
    {"sku": "B", "quantity": 1},
    {"sku": "A", "quantity": 3}
  ]
}
~~~

If the API disallows the same SKU appearing twice, it can return:

~~~json
{
  "code": "SKU_DUPLICATED",
  "message": "SKU duplicates another line item",
  "source": {"in": "body", "path": "/items/2/sku"},
  "relatedPaths": ["/items/0/sku"]
}
~~~

Depending on UX, both rows can be highlighted. However, **relatedPaths must point to genuinely related locations**, never arbitrary error pairs. When uniqueness is checked against database records rather than solely inside the request, reveal only details the caller is permitted to know.

### 7.4. Missing elements and mistyped elements

~~~json
{
  "items": [
    {"sku": "A", "quantity": 2},
    null
  ]
}
~~~

If the second element must be an object, the error points to **/items/1**, because that position actually holds null. Conversely, if an item object has sku but **is missing quantity**, a pointer to /items/1/quantity will not resolve; point to parent /items/1 and add missingProperty = "quantity" as discussed earlier.

### 7.5. Deeply nested lists

~~~json
{
  "shipments": [
    {
      "packages": [
        {"dimensions": {"width": 0, "height": 20}}
      ]
    }
  ]
}
~~~

The width error is at **/shipments/0/packages/0/dimensions/width**. With multi-level structures, a uniform path syntax matters far more than prose like “The width of the first package in the first shipment is invalid”.

## 8. Cross-Field Constraints and Request-Wide Errors

Not every error has a single field as its sole origin.

### 8.1. Comparing start date and end date

~~~json
{
  "startAt": "2026-11-20T10:00:00Z",
  "endAt": "2026-11-19T10:00:00Z"
}
~~~

The constraint **endAt must be after startAt** spans two fields:

~~~json
{
  "code": "DATE_RANGE_INVALID",
  "message": "End time must be after start time",
  "source": {"in": "body", "path": "/endAt"},
  "relatedPaths": ["/startAt"]
}
~~~

Attaching the primary error to /endAt is a **UI convention**; the API can place the error at the root and list both in relatedPaths when no primary field makes sense.

### 8.2. Allocation percentage sum

If allocation percentages must sum to 100%, an error may belong to **the whole list** rather than a specific element:

~~~json
{
  "code": "ALLOCATION_SUM_INVALID",
  "message": "Total allocation must equal 100%",
  "source": {"in": "body", "path": "/allocations"},
  "constraint": {"expectedTotal": 100}
}
~~~

Only attach an error to a single element when there is justification that element is wrong. If every individual value is valid on its own while the sum fails, clients should usually display the message at the collection level.

### 8.3. Request-wide errors without a field path

For example, a request violates the business rule “items in the cart must share one shipping address” that cannot be pinned to one field. Omit source.path:

~~~json
{
  "code": "CART_RULE_VIOLATION",
  "message": "Cart items cannot be placed in a single order",
  "source": {"in": "body"}
}
~~~

Do not use `"/"` to represent the root when using standard JSON Pointer: **the empty string** addresses the whole document, whereas `"/"` addresses a property whose name is an empty string. In APIs using source.path as a custom convention, define clearly how global errors are marked—such as omitting path or setting scope = "request".

## 9. Errors in Path Parameters, Query Parameters, and Headers

Not all REST parameters live in a JSON body. A URI can carry resource identifiers, pagination queries, or conditional headers.

### 9.1. Query parameter errors

Request:

~~~http
GET /api/orders?page=-1&size=5000 HTTP/1.1
Host: api.example.test
~~~

Illustrative response:

~~~json
{
  "type": "https://api.example.test/problems/invalid-parameters",
  "title": "Invalid parameters",
  "status": 400,
  "invalid-params": [
    {
      "code": "PAGE_MIN",
      "message": "page must be 0 or greater",
      "source": {"in": "query", "name": "page"}
    },
    {
      "code": "PAGE_SIZE_MAX",
      "message": "size must not exceed 100",
      "source": {"in": "query", "name": "size"},
      "constraint": {"max": 100}
    }
  ]
}
~~~

Do not force source.path to /page because `"/page"` could be mistaken for a JSON body field. `source.in` tells the client to fix the **query**, not the payload.

### 9.2. Path parameter errors

The URI /api/orders/not-a-uuid may violate the UUID format published by the endpoint. If the route matches and the converter/validator flags the parameter, the API can return **400** with:

~~~json
{
  "code": "ORDER_ID_FORMAT",
  "message": "id must be a valid UUID",
  "source": {"in": "path", "name": "id"}
}
~~~

Note that frameworks may return 404 when a route does not match or 400 when conversion fails; define and test **actual behavior**. Never echo resource identifiers belonging to someone else in detail when unauthorized.

### 9.3. Header errors

If an endpoint requires Idempotency-Key per contract:

~~~json
{
  "code": "IDEMPOTENCY_KEY_REQUIRED",
  "message": "Missing Idempotency-Key",
  "source": {"in": "header", "name": "Idempotency-Key"}
}
~~~

Never echo Authorization header or API key values in error bodies. For HTTP conditional request failures like If-Match, return **412 Precondition Failed** when the precondition fails rather than turning it into a nonsensical field error.

### 9.4. Same field name across multiple sources

The body has a page field and the query also has a page parameter. Returning only name = "page" leaves the client unsure where to fix it. Each error must distinguish **body/query/path/header** sources. For multipart form-data, file uploads, or non-JSON bodies, the contract must specify corresponding locators; JSON Pointer cannot represent every body format.

## 10. Batch Request Errors: Whole Batch Fails or Per-Element Failures?

In REST APIs, an endpoint accepting an array does not automatically share the semantics of multiple single requests. Distinguish **batch-wide validation** from **per-element execution outcomes**.

### 10.1. Atomic batch: all succeed or all rejected

For example, POST /api/orders/batch accepts 50 lines, and the server validates all of them before writing. If three lines violate schema, the contract specifies **creating zero orders** and returning 422 with the paths:

~~~json
{
  "type": "https://api.example.test/problems/batch-validation-failed",
  "title": "Batch validation failed",
  "status": 422,
  "detail": "No elements were saved",
  "invalid-params": [
    {
      "code": "QUANTITY_MIN",
      "message": "Minimum quantity is 1",
      "source": {"in": "body", "path": "/items/3/quantity"}
    },
    {
      "code": "SKU_REQUIRED",
      "message": "SKU is required",
      "source": {"in": "body", "path": "/items/11/sku"}
    },
    {
      "code": "PRICE_INVALID",
      "message": "Price is invalid",
      "source": {"in": "body", "path": "/items/42/price"}
    }
  ]
}
~~~

For atomic batches, the count of failing elements only changes the returned details. **A failed POST must never silently persist the other 47 rows** if the contract promised all-or-nothing. Guard transaction boundaries, non-validation errors, and network timeouts where the client misses the final outcome.

### 10.2. Batch accepting partial success

An import API may permit independent per-element processing. In that case, a single request-level 422 Problem Details can mislead clients into thinking **no element was processed**.

Another contract can return **200** with a batch result document:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "batchId": "batch-42",
  "results": [
    {
      "clientItemId": "line-a",
      "status": 201,
      "resourceId": "order-a"
    },
    {
      "clientItemId": "line-b",
      "status": 422,
      "errors": [
        {
          "code": "QUANTITY_MIN",
          "message": "Minimum quantity is 1",
          "source": {"in": "body", "path": "/items/1/quantity"}
        }
      ]
    }
  ]
}
~~~

In this example, **200 states that the batch request was processed and results are returned**, not that every item succeeded. Status codes inside results belong to the **application contract**. Some APIs use 207 Multi-Status (from WebDAV), though 207 should not be assumed as a universal REST batch standard.

If the batch runs asynchronously, return **202 Accepted** with a status URI; per-element results are fetched once the job completes. Clearly separate *request accepted* from *data successfully written*.

### 10.3. Avoid mixing indices and business identifiers

For batches:

- **source.path** reflects the element's position in the **original request body**.
- **clientItemId** helps clients update a line after the user reorders the list.
- **resourceId** appears only if a resource was created and is permitted to be disclosed.
- When the server sorts data internally for efficiency, **never use the sorted list position** as the path in the original request.

### 10.4. Capping the number of returned errors

For requests with thousands of items, returning every error creates huge responses, degrades latency, and opens abuse vectors from malicious input. APIs should publish:

1. Maximum body size, item count, and JSON nesting depth.
2. Maximum number of invalid-params returned, such as the first 100 errors in a stable order.
3. How truncation is signaled, such as **errorsTruncated: true**.
4. How to continue fixing: the client resubmits the whole batch or retrieves a full report from a valid job if supported.

Counting total errors when scanning massive payloads is expensive is not required. You can publish a cap and fail-fast validation consistently.

## 11. Java/Spring: Validating Nested Data

Modern Spring Boot commonly uses **Jakarta Bean Validation** with Spring MVC and Jackson to read JSON, bind DTOs, and check constraints.

### 11.1. Declaring request DTOs per contract

Example order creation endpoint in Java:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import java.util.List;

public record CreateOrderRequest(
        @NotBlank String currency,
        @NotNull @Valid CustomerInput customer,
        @NotEmpty List<@NotNull @Valid OrderItemInput> items
) {}

public record CustomerInput(
        @NotBlank @Email String email
) {}

public record OrderItemInput(
        @NotBlank String sku,
        @NotNull @Min(1) Integer quantity
) {}
~~~

Illustrative records should live in their proper Java files or inside an enclosing class since Java normally permits one top-level public type per source file. Note:

- **@Valid** on customer enables nested object validation.
- **List<@NotNull @Valid OrderItemInput>** validates each element and rejects null elements when the validator supports Jakarta Validation container element validation.
- **@NotEmpty** verifies the list is non-null and non-empty, but does not replace per-item validation.
- **@NotBlank @Email** blocks blank/malformed emails; **@NotNull @Min(1)** blocks null quantities and values under 1.

In real products, you may also need to verify currency belongs to an allowed catalog, SKU length, maximum item count, and business rules not expressible via simple annotations.

Controller using @Valid:

~~~java
import jakarta.validation.Valid;
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderCommandController {
    private final OrderService service;

    OrderCommandController(OrderService service) {
        this.service = service;
    }

    @PostMapping("/api/orders")
    ResponseEntity<OrderView> create(
            @Valid @RequestBody CreateOrderRequest request) {
        OrderView created = service.create(request);
        return ResponseEntity
                .created(URI.create("/api/orders/" + created.id()))
                .body(created);
    }
}
~~~

OrderService and OrderView are illustrative application types. The controller does not replace authentication, authorization, idempotency, or transactions in the order creation use case.

### 11.2. Converting Spring field paths to public paths

For a quantity error in the second element, Spring BindingResult may yield a field string like:

~~~text
items[1].quantity
~~~

This lesson's REST contract uses **JSON Pointer syntax**:

~~~text
/items/1/quantity
~~~

A simple conversion helper for **common field names and numeric indices**:

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

final class FieldPaths {
    private static final Pattern SEGMENT =
            Pattern.compile("([^.\\[\\]]+)|\\[(\\d+)\\]");

    private FieldPaths() {}

    static String toBodyPath(String springField) {
        Matcher matcher = SEGMENT.matcher(springField);
        StringBuilder path = new StringBuilder();
        while (matcher.find()) {
            String segment = matcher.group(1) != null
                    ? matcher.group(1)
                    : matcher.group(2);
            path.append('/')
                    .append(segment.replace("~", "~0")
                                   .replace("/", "~1"));
        }
        return path.toString();
    }
}
~~~

Examples:

| Input | Result |
|---|---|
| customer.email | /customer/email |
| items[0].quantity | /items/0/quantity |
| shipments[2].packages[1].weight | /shipments/2/packages/1/weight |

**Important limitation of this helper:** it is not a complete parser for all Spring property paths. It does not properly handle map keys containing dots or brackets, fields whose JSON name differs from Java via @JsonProperty, or complex deserialization failures. In production, map using the **Jackson/OpenAPI wire contract** and/or walk structured path metadata rather than applying a simple regex to all inputs.

Moreover, source.path here is an **expected path per API convention**, which may not resolve if a required field is missing; hence do not label it a standard source.pointer guaranteed to point to an existing value.

### 11.3. Building Problem Details from MethodArgumentNotValidException

Spring can throw **MethodArgumentNotValidException** when @Valid @RequestBody detects DTO binding/validation errors. We can translate FieldError instances into the invalid-params extension and return status 422 per API policy.

~~~java
import java.net.URI;
import java.util.Comparator;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.validation.FieldError;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiValidationAdvice {

    public record Source(String in, String path) {}
    public record InvalidParam(
            String code, String message, Source source) {}

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> invalidBody(
            MethodArgumentNotValidException exception) {

        List<InvalidParam> invalidParams =
                exception.getBindingResult()
                        .getFieldErrors()
                        .stream()
                        .map(error -> new InvalidParam(
                                publicCode(error),
                                publicMessage(error),
                                new Source(
                                        "body",
                                        FieldPaths.toBodyPath(
                                                error.getField()))))
                        .sorted(Comparator
                                .comparing((InvalidParam item) ->
                                        item.source().path())
                                .thenComparing(InvalidParam::code))
                        .toList();

        ProblemDetail problem = ProblemDetail.forStatus(
                HttpStatus.UNPROCESSABLE_ENTITY);
        problem.setType(URI.create(
                "https://api.example.test/problems/validation-failed"));
        problem.setTitle("Validation failed");
        problem.setDetail("Request data is invalid");
        problem.setProperty("invalid-params", invalidParams);

        return ResponseEntity
                .status(HttpStatus.UNPROCESSABLE_ENTITY)
                .contentType(MediaType.valueOf(
                        "application/problem+json"))
                .body(problem);
    }

    private String publicCode(FieldError error) {
        String constraint = error.getCode();
        if ("NotBlank".equals(constraint)
                || "NotNull".equals(constraint)
                || "NotEmpty".equals(constraint)) {
            return "REQUIRED";
        }
        if ("Min".equals(constraint)) {
            return "VALUE_TOO_SMALL";
        }
        if ("Email".equals(constraint)) {
            return "EMAIL_INVALID";
        }
        return "INVALID_FIELD";
    }

    private String publicMessage(FieldError error) {
        return switch (publicCode(error)) {
            case "REQUIRED" -> "Field is required";
            case "VALUE_TOO_SMALL" -> "Value is below minimum";
            case "EMAIL_INVALID" -> "Email format is invalid";
            default -> "Invalid value";
        };
    }
}
~~~

Points to understand:

- **422 is not a mandatory default response in Spring.** The handler above deliberately maps validation errors to 422 per application contract.
- **getFieldErrors() covers only field-bound errors.** For global/object-level errors or cross-field constraints, also handle getGlobalErrors() and represent them without a path or using relatedPaths.
- **publicCode()** is an illustrative mapping. In production, build a comprehensive mapping table aligned with business rules rather than exposing Java constraint names like NotBlank/Min.
- **publicMessage()** intentionally does not echo rejectedValue or parser exception messages. It can be localized via a message catalog while keeping codes stable.
- The list is sorted by path and code to reduce nondeterministic output. Add a **cap on error count** before returning to clients for large payloads.
- In many applications, other validation exceptions occur on query/path/header or method-level validation. Those need dedicated handlers to emit accurate source.in values instead of mislabeling them as body.
- The snippet only covers standard @RequestBody DTO paths; check your Spring version, Jackson config, exception mapping, and real tests before adopting.

### 11.4. Malformed JSON and type mismatches do not always produce FieldError

Request:

~~~http
POST /api/orders HTTP/1.1
Content-Type: application/json

{"items":[{"sku":"A","quantity":1}
~~~

The body is missing closing array/object delimiters and **cannot be parsed**. In Spring MVC, this typically raises HttpMessageNotReadableException before Bean Validation runs. Return **400 Bad Request** with a generic message rather than claiming exact FieldErrors exist.

Similarly:

~~~json
{"items":[{"sku":"A","quantity":"abc"}]}
~~~

Jackson may provide a path inside the exception to the mistyped property, yet it must be **filtered, normalized, and security-reviewed** before publication. Never return stack traces, Java class names, or raw JSON fragments from exceptions.

In particular, never depend on framework discovery order across multiple errors to promise a form always receives errors in a desired sequence; define explicit sorting rules and test them.

### 11.5. Query and path validation in Spring

A controller can validate page and size:

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@Validated
@RestController
class OrderSearchController {
    private final OrderSearchService searchService;

    OrderSearchController(OrderSearchService searchService) {
        this.searchService = searchService;
    }

    @GetMapping("/api/orders")
    OrderPage find(
            @RequestParam(defaultValue = "0") @Min(0) int page,
            @RequestParam(defaultValue = "20")
            @Min(1) @Max(100) int size) {
        return searchService.find(page, size);
    }
}
~~~

OrderSearchService and OrderPage are application types. Method validation mechanisms and exceptions can vary by Spring config/version; for example, Spring Framework 6.1 introduces **HandlerMethodValidationException** in several cases, whereas type conversion throws different exceptions. Handlers must map query parameters as query sources instead of turning them into /page in the JSON body.

Alongside status codes, check Spring Security and collection permissions. If the caller is unauthorized to view data, do not expose detailed validation errors that reveal sensitive structure or values.

## 12. Designing OpenAPI Schemas for Detailed Errors

So SDKs and clients do not have to guess field names, error extensions must be defined in **OpenAPI** just like success responses.

Condensed OpenAPI 3.x example:

~~~yaml
paths:
  /api/orders:
    post:
      summary: Create order
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Order created
        '400':
          description: Malformed JSON or invalid request parameter
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '422':
          description: Request validation failed
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
components:
  schemas:
    CreateOrderRequest:
      type: object
      required: [currency, customer, items]
      properties:
        currency:
          type: string
        customer:
          type: object
        items:
          type: array
          minItems: 1
          items:
            type: object
    ApiProblem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        instance:
          type: string
        requestId:
          type: string
        invalid-params:
          type: array
          items:
            $ref: '#/components/schemas/InvalidParam'
    InvalidParam:
      type: object
      required: [code, message]
      properties:
        code:
          type: string
        message:
          type: string
        source:
          $ref: '#/components/schemas/InvalidParamSource'
        relatedPaths:
          type: array
          items:
            type: string
        missingProperty:
          type: string
    InvalidParamSource:
      type: object
      properties:
        in:
          type: string
          enum: [body, query, path, header]
        path:
          type: string
          description: >
            API-specific expected body path using JSON Pointer syntax.
            May refer to a missing member; not guaranteed to resolve.
        pointer:
          type: string
          description: >
            RFC 6901 JSON Pointer to an existing request JSON value.
        name:
          type: string
          description: Query, path or header parameter name.
~~~

This is an **illustrative schema excerpt**, not a substitute for a complete OpenAPI specification. In production, complete CreateOrderRequest, securitySchemes, statuses such as 401/403/409/415, examples, and compatibility rules. Note that **invalid-params** contains a hyphen, so clients in some languages must access it by key lookup rather than dot property notation.

### 12.1. Conventions the contract must document explicitly

A schema alone is not enough. Documentation must clarify:

1. Which HTTP codes cover syntax errors, validation errors, and state conflicts?
2. Which error codes are stable and how are they versioned?
3. What syntax does source.path use? Can it point to **nonexistent** locations?
4. Are array indices 0-based or 1-based? Is clientItemId supported?
5. How does source.in distinguish body/query/path/header?
6. Can multiple errors be returned for the same field? Is ordering stable?
7. Is there a cap on error count? Which field tells the client the list was truncated?
8. How are business errors spanning multiple fields or elements represented?
9. Are messages translated per Accept-Language? Do codes remain unchanged?
10. Which fields are forbidden from output for security and privacy?

### 12.2. Compatibility when evolving the API

Renaming source.path to field or switching 0-based indices to 1-based is a **potentially client-breaking contract change**, even if the HTTP status stays identical. Require versioning or compatible transitions; update OpenAPI, SDKs, UI, and consumer contract tests.

Clients should tolerate new **extension fields** that do not alter old semantics, and must not depend on localizable detail or message prose. For new error codes, the UI needs safe fallback behavior.

## 13. Security, Privacy, and Abuse Prevention

The more detailed validation messages are, the more helpful they are to clients—yet they can also expose internals or help unauthorized callers probe data.

### 13.1. Never expose rejected sensitive data

Avoid:

~~~json
{
  "code": "CARD_NUMBER_INVALID",
  "message": "Card number 4111111111111111 is invalid",
  "rejectedValue": "4111111111111111"
}
~~~

Instead:

~~~json
{
  "code": "PAYMENT_INPUT_INVALID",
  "message": "Payment information is invalid",
  "source": {"in": "body", "path": "/payment"}
}
~~~

If more detail is needed, return only security-reviewed metadata, never logging secrets in URLs, logs, traces, or exception messages. Even a field name can reveal an internal feature the caller is unauthorized to see; authorization policy determines how much detail can be disclosed.

### 13.2. Never let validation errors leak another user's resources

For example, an ordering API for tenant A receives a productId belonging to tenant B. Instead of returning:

~~~text
Product 987 exists but belongs to tenant B.
~~~

use a policy-compliant message:

~~~json
{
  "code": "PRODUCT_NOT_AVAILABLE",
  "message": "Item is unavailable",
  "source": {"in": "body", "path": "/items/0/productId"}
}
~~~

The HTTP code may be 404, 422, or 403 depending on contract/resource model and hiding requirements; never force 422 if business policy requires concealing existence. Enforce authorization checks at the query or domain layer, not merely by editing prose.

### 13.3. Prevent validation from becoming an unbounded resource sink

Risks:

- Huge bodies, arrays with millions of items, or deeply nested JSON.
- Regex validation causing catastrophic backtracking on adversarial strings.
- Returning thousands of detailed errors, consuming CPU/bandwidth.
- Logging entire failing payloads, inflating observability costs.
- High-rate requests probing single values to enumerate resources or security rules.

Mitigate risks with body size limits, collection/depth caps, bounded validation times, max error caps, rate limiting, metrics, and classified logging. On public APIs, guard against enumeration and avoid revealing sensitive constraints prior to authentication.

### 13.4. Request ID aids investigation, not credentials

RequestId/correlationId links responses to internal traces:

~~~http
X-Request-Id: req-7c91
~~~

This value **never replaces authentication or authorization**. Never let users query another user's logs just by presenting a requestId without authorization. In internal logs, you can record field path, code, status, route, and latency; avoid logging raw rejectedValue or sensitive bodies.

## 14. How Do Clients Consume Detailed Errors?

Suppose a form has an email field and an items array; the client receives a 422 response.

Suggested display workflow:

1. Check the **HTTP status**, Content-Type, and Problem Details type.
2. Read the invalid-params extension if present; do not assume every error contains the array.
3. Use **code** and source.in/path to route errors to the form field, line item, or page-level alert.
4. Map paths against the **data snapshot of the submitted request**, never blindly against form state that was just edited or reordered.
5. Localize messages if the client maintains a translation table by code; use the server message as a safe fallback.
6. For errors without a path or with an unrecognized code, show a general notice rather than dropping the error.
7. If the error came from a timeout or 5xx, do not present it as invalid user input; apply retry/backoff per contract.

### 14.1. Pseudocode mapping errors into the UI

~~~text
handleResponse(response, submittedFormSnapshot):
    if response.status == 401:
        requestAuthentication()
        return

    if response.status == 403:
        showPermissionMessage()
        return

    if response.status not in [400, 422] or
       response.contentType != "application/problem+json":
        showGeneralFailure()
        return

    problem = parseProblem(response.body)
    errors = problem["invalid-params"] or []

    for error in errors:
        location = error.source
        if location.in == "body" and
           isRecognizedPath(location.path, submittedFormSnapshot):
            showFieldOrItemError(location.path, error.code, error.message)
        else if location.in in ["query", "path", "header"]:
            showParameterError(location.in, location.name, error)
        else:
            showFormError(error)

    if errors is empty:
        showGeneralFailure(problem.title, problem.detail)
~~~

This is pseudocode, not a runnable library. Clients must never evaluate an untrusted path string as executable code, perform unsafe dynamic prototype property lookups, or inject unescaped server messages into HTML.

### 14.2. Concurrent validation requests

In web apps, a user might submit form version A and then edit it to B before A's response returns. Attaching errors from A directly onto B can highlight the wrong field or show stale text. Tie responses to a **submission ID** or request snapshot, ignoring stale responses or clearly marking them as belonging to the earlier submission.

## 15. Testing Field-Level and Path-Level Errors

### 15.1. Minimum test matrix

| Test | Payload sent | Expected status in examples | What to verify |
|---|---|---|---|
| JSON missing closing brace | Malformed JSON | 400 | No stack trace, no fabricated path |
| Invalid email format | customer.email = invalid | 422 | EMAIL_INVALID and /customer/email |
| quantity = 0 | items[0].quantity = 0 | 422 | VALUE_TOO_SMALL and /items/0/quantity |
| quantity = null | items[0].quantity = null | 422 | REQUIRED; path points accurately |
| quantity omitted | items[0] lacks quantity | 422 | Missing path is not claimed as a resolvable pointer |
| Null item | items[1] = null | 422 | Element error /items/1 |
| Duplicate SKUs | items[2].sku equals items[0].sku | 422 | Valid primary path and relatedPaths |
| endAt before startAt | Two individually valid fields | 422 | Cross-field error |
| Negative page | GET ?page=-1 | 400 | source.in=query, name=page |
| Missing token | No Authorization header | 401 | Leaks no sensitive data or structure |
| Insufficient scope | Valid token but forbidden | 403 or 404 per policy | Never leaks fields/rejectedValue |
| Huge body | Exceeds configured limit | 413 | Batch not processed |
| Atomic batch one item bad | One element invalid | 422 | Zero records persisted |
| Partial batch | One valid item, one invalid item | 200/202 per contract | Per-item results, never claims all succeeded |

### 15.2. MockMvc contract test example

The test fragment below assumes MockMvc, controllers, and validators are initialized; configure valid authentication or a test environment matching the real endpoint.

~~~java
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.content;

import org.junit.jupiter.api.Test;

// Place inside a test class having field mockMvc:
@Test
void invalidNestedFieldsReturnLocations() throws Exception {
    mockMvc.perform(post("/api/orders")
            .contentType("application/json")
            .content("""
                {
                  "currency": "VND",
                  "customer": {"email": "not-an-email"},
                  "items": [
                    {"sku": "A", "quantity": 0}
                  ]
                }
                """))
        .andExpect(status().isUnprocessableEntity())
        .andExpect(content().contentTypeCompatibleWith(
                "application/problem+json"))
        .andExpect(jsonPath("$.status").value(422))
        .andExpect(jsonPath(
                "$['invalid-params'][0].source.path")
                .value("/customer/email"))
        .andExpect(jsonPath(
                "$['invalid-params'][1].source.path")
                .value("/items/0/quantity"));
}
~~~

The order of the two errors in the test relies on the **path-sorting rule** in the illustrative handler. If the API does not guarantee order, tests should match by code/path rather than asserting fixed array indices. Java text blocks require a Java version supporting that syntax; plain Strings work in older projects.

Beyond the response, verify **no side effects occur** when validation fails: no order created, no payment events emitted, and no sensitive data written to logs.

### 15.3. Testing with curl

~~~bash
curl -i \
  -X POST \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/problem+json' \
  -H 'Authorization: Bearer <test-token>' \
  --data '{"currency":"VND","customer":{"email":"bad-email"},"items":[{"sku":"A","quantity":0}]}' \
  https://api.example.test/api/orders
~~~

Use only authorized test environments, tokens, and test data. If enabling verbose flags or capturing responses/logs, protect credentials and sensitive details.

### 15.4. Contract testing and compatibility

Consumer contract tests should verify:

- Correct status and media type.
- Consistent Problem Details type/title/status fields.
- Valid invalid-params schema and source structure.
- Error codes not renamed arbitrarily.
- Accurate JSON Pointer escaping for names with `/` and `~`.
- Array indices reflecting the original request, even if the server re-sorts internally.
- Missing fields represented per convention without claiming invalid resolvable pointers.
- Clients handling global errors, pathless errors, and unknown codes.
- No leakage of rejectedValue, class names, stack traces, or cross-tenant data.
- Bounded responses when a single request contains many errors.

## 16. Practice Exercises

### Exercise 1 — Determining JSON paths

Given payload:

~~~json
{
  "groups": [
    {
      "members": [
        {"email": "ok@example.test"},
        {"email": "bad"}
      ]
    },
    {
      "members": [
        {"email": ""}
      ]
    }
  ]
}
~~~

**Question:** Write the paths for the email of the second element in the first group and the email of the first element in the second group.

**Answer:** /groups/0/members/1/email and /groups/1/members/0/email. Array indices start at 0.

### Exercise 2 — JSON Pointer escaping

Given object:

~~~json
{
  "rate/standard": {
    "label~en": "VAT"
  }
}
~~~

**Question:** What is the pointer to the value VAT? If the client omits the field label~vi, can that path be called a pointer to an existing value?

**Answer:** /rate~1standard/label~0en. Since label~vi does not exist, /rate~1standard/label~0vi is an **expected path**, not resolvable to an existing value; if the contract requires pointers to existing values, point to parent /rate~1standard alongside missingProperty = "label~vi".

### Exercise 3 — Choosing status and locator

Classify these requests:

1. POST body cannot parse due to mismatched JSON braces.
2. POST body parses, but items[2].quantity = -3.
3. GET /api/orders?page=abc.
4. PUT /api/orders/42 with wrong If-Match.
5. POST creating an order with an externalId that already exists while uniqueness invariant disallows overwriting.

**Hints:** (1) 400, does not require a field path; (2) 422 per illustrative contract, /items/2/quantity; (3) 400, source.in=query, name=page; (4) 412; (5) 409 if representing a resource state conflict. Codes must match the real contract.

### Exercise 4 — Field-level vs. request-wide errors

A booking has startAt and endAt that are both valid timestamps, yet endAt is before startAt. An allocations list has three elements 60%, 30%, 30%, totaling 120%.

**Question:** Where should the errors be placed?

**Hints:** Booking can use /endAt with relatedPaths /startAt; allocation sum should belong to /allocations or a request-level error because no single element can be blamed. Never force a global error onto the last element merely for display convenience.

### Exercise 5 — Spot the flaws in the handler

~~~java
problem.setProperty("invalid-params",
    errors.stream().map(e -> Map.of(
        "field", e.getField(),
        "rejectedValue", e.getRejectedValue(),
        "message", e.getDefaultMessage()
    )).toList());
~~~

**Question:** Why is this snippet neither safe nor stable enough for an API contract?

**Hints:** uses internal Spring field paths; risks leaking sensitive rejectedValue; messages depend on framework and language; lacks code, source.in, sorting rules, and error count limits; does not handle global errors. Must map to the defined contract, especially protecting rejectedValue.

### Exercise 6 — Partial success batch

A batch has 100 lines; 95 succeeded and 5 failed. The server returns:

~~~json
{"status":"FAILED","errors":[{"message":"Invalid data"}]}
~~~

**Question:** Does the client know which rows succeeded and should it retry the entire batch?

**Hints:** No. Must declare atomic vs. partial; if partial, return per-item results mapped via clientItemId or index, persisted status, and specific errors. Retrying the entire batch can create duplicates without idempotency. Atomic all-or-nothing batches must guarantee every change actually rolls back.

## 17. Checklist for Designing Field, Element, and Path Errors

- [ ] HTTP status and Problem Details body consistently describe the request outcome?
- [ ] Defined when to use 400, 422, 409, and codes like 401/403/412/413/415?
- [ ] invalid-params extension fully documented without mistaking it for a mandatory RFC 9457 field?
- [ ] Every error has a stable code, safe message, and sufficiently accurate source?
- [ ] Distinguished field, element, cross-field, and request-wide errors?
- [ ] Body/query/path/header use distinct locators; never use body paths for query parameters?
- [ ] JSON paths use 0-based indices and escape `~` and `/` properly?
- [ ] For missing fields, distinguished **expected paths** from **JSON Pointers to existing values**?
- [ ] Handled nested arrays, special map keys, @JsonProperty field mappings, and reordered elements?
- [ ] Can return collection/root errors and relatedPaths when rules do not belong to a single field?
- [ ] Batch contract specifies all-or-nothing, partial success, or asynchronous handling?
- [ ] Enforced limits on payload size, JSON depth, element count, and disclosed error count?
- [ ] Avoided echoing rejectedValue, secrets, stack traces, class names, or cross-tenant data?
- [ ] Error codes remain stable when message languages change, with client fallbacks for unknown codes?
- [ ] Spring validation handlers handle @RequestBody, query/path, and global errors properly per use case?
- [ ] OpenAPI documents 4xx, application/problem+json, invalid-params, and locating conventions?
- [ ] Unit/MockMvc/integration/consumer contract tests cover nested fields, arrays, escaping, missing fields, batches, and security?
- [ ] Clients map errors against the exact request snapshot, avoiding index mix-ups after reordering or late responses?

## 18. Conclusion

**Field-level errors** tell users which property needs fixing; **element-level errors** pinpoint which row or item failed; **data paths** connect both levels inside a JSON tree or an HTTP parameter source. A well-designed API expresses both localized field issues and request-wide invariants without losing semantic clarity.

To build reliable REST error contracts, combine **appropriate HTTP statuses**, **RFC 9457 Problem Details with clearly schema-defined extensions**, **accurate path conventions**, **stable error codes**, **Java/Spring validation**, **OpenAPI**, and **both server and client testing**. In particular, distinguish JSON Pointers to existing values from expected paths for missing fields, guard data disclosure, and specify batch semantics clearly. These choices make APIs easier to integrate, faster to debug, and safer when payloads grow complex or multiple teams share them.
