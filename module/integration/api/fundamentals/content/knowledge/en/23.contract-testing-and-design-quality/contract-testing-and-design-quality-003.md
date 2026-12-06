# Validating Requests and Responses Against Contract Schemas

## 1. An API Can Run Yet Still Violate Its Contract

Suppose an integration team publishes an Orders API. The documentation states that on successful order creation, the server returns HTTP **201 Created**, a JSON body containing **id**, **status**, **currency**, **items**, and a **Location** header:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "externalOrderId": "P-42",
  "currency": "VND",
  "items": [{"sku": "sku_01", "quantity": 2}]
}
~~~

Response promised in the contract:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_42
Content-Type: application/json

{
  "id": "ord_42",
  "externalOrderId": "P-42",
  "status": "CREATED",
  "currency": "VND",
  "items": [{"sku": "sku_01", "quantity": 2}],
  "createdAt": "2026-11-27T10:15:30Z"
}
~~~

Yet the new implementation returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": 42,
  "state": "NEW",
  "items": [{"sku": "sku_01", "quantity": "2"}]
}
~~~

A test checking only “HTTP is not 500” can still pass. In reality, the API has several deviations:

- **200** does not match the **201** status published for resource creation.
- Missing the **Location** header required by the contract.
- **orderId** as a number instead of **id** as a string.
- **state=NEW** instead of the **status** field with published enum values.
- **quantity** serialized as a string instead of an integer.
- Missing required **externalOrderId**, **currency**, and **createdAt** in the response.

If a partner SDK is generated from OpenAPI, deserialization may fail, drop data, or produce unpredictable behavior. **Schema validation** catches structural mismatches; **contract testing** checks the entire HTTP agreement rather than just a single JSON body.

The lesson **“Validating Requests and Responses Against Contract Schemas”** belongs to the chapter **Contract Testing and Design Quality Evaluation** of the **INTEGRATION_API_FUNDAMENTALS** module. The module builds a foundation for designing APIs as communication contracts between systems: from request-response, exchanged data, and HTTP to errors, versioning, compatibility, security, reliability, and performance. This lesson focuses on turning **machine-readable contracts** into reliable checks that protect both providers and integrators.

**After this lesson, learners will be able to:**

1. Distinguish **request schema validation**, **response schema validation**, and **behavioral contract testing**.
2. Read and apply constraints in **OpenAPI 3.1 / JSON Schema 2020-12** for requests and responses.
3. Validate **status, path, query, headers, Content-Type, body, required/optional/nullability, and enums**, not just valid JSON.
4. Create **positive, negative, boundary, and concurrency/failure tests**, mapped back to each operation.
5. Distinguish **400/415/422** errors from permission, conflict, quota, and downstream errors per contract.
6. Safeguard data serialization: **int64, decimal, datetime, Unicode, arrays, unknown fields, oneOf/anyOf, and readOnly/writeOnly**.
7. Set up **provider contract tests**, **consumer verification**, compatibility checks, and CI/release gates.
8. Understand what **schemas cannot prove**: authorization, idempotency, business consistency, latency, and side effects.

> **Principle:** A schema-valid request is not necessarily authorized to be processed; a valid JSON response is not necessarily contract-compliant. You must validate **the right schema at the right method, path, status, media type, and context**.

## 2. Four Verification Layers to Distinguish

Instead of asking only “Does the JSON parse?”, separate into four layers:

| Layer | Core Question | Example |
| --- | --- | --- |
| **Syntax/transport** | Are the HTTP request and representation readable? | Unclosed JSON brace, malformed header, oversized body |
| **Schema/shape** | Does data have the right types, required fields, and constraints? | quantity must be an integer >= 1 |
| **HTTP contract** | Does the operation return the documented status, media type, headers, and body? | Successful POST must return 201 and Location |
| **Semantics/business/security** | Is the caller authorized and does behavior match the domain? | No duplicate order on retry; tenant cannot read another tenant's order |

These layers are not strictly isolated; an application can design a suite covering multiple layers. Still, distinguishing them prevents overclaiming:

- **Schema PASS** does not prove the user has access permission.
- **HTTP 201 PASS** does not prove the body has the right shape or the order committed.
- **JSON Schema-valid body** does not prove payment was not charged twice.
- **Contract tests PASS** do not replace load tests, security tests, or monitoring.

### 2.1. Request and Response Roles Are Symmetric Yet Have Different Responsibilities

**Request:** the provider must validate client-sent data before using it for business decisions. Client SDKs can also validate early to improve UX, but **client-side validation must never be trusted as a security boundary**.

**Response:** the provider must keep output aligned with the published contract; consumers can validate to protect against drift. When a response is wrong, it is usually a **provider bug or contract mismatch**, not an error to blame on the caller.

### 2.2. How Do Contract Tests and Schema Tests Relate?

A **schema test** checks an object/representation against a schema. A **contract test** is broader: selecting an operation, sending a request, verifying status/media type/headers, checking the response schema, and in many cases verifying the interaction's semantics.

For example, if a server returns a valid JSON body with **Content-Type: text/html**, a JSON Schema validator inspecting only the body will PASS, whereas the HTTP contract will FAIL.

## 3. Map of Where Schemas Live in OpenAPI

An OpenAPI document contains distinct component groups:

~~~text
OpenAPI document
  info / servers
  paths
    /v1/orders
      post
        parameters            -> header Idempotency-Key
        requestBody           -> application/json + CreateOrder schema
        responses
          201                 -> Location + application/json + Order schema
          400                 -> Problem schema if published
          401                 -> authentication error
          409                 -> conflict body
          422                 -> validation error
    /v1/orders/{orderId}
      get
        parameters            -> path orderId
        responses
          200                 -> ETag + application/json + Order schema
  components
    schemas
      CreateOrder
      Order
      Problem
    securitySchemes
~~~

### 3.1. Which Schema Applies to Which Request?

Do not take a single **Order** schema and reuse it to validate every request. For example:

- **POST /v1/orders** accepts **CreateOrder** without a server-generated **id**.
- **GET /v1/orders/{id}** returns **Order** with **id** and **status**.
- **PATCH /v1/orders/{id}** may use **MergePatchOrder** with different requiredness than POST.
- **422** may return **Problem Details**, not Order.
- **204 No Content** must not expect an Order body since the response has no representation content.

### 3.2. Select by Both Status Code and Media Type

An operation can return:

~~~text
POST /v1/orders
  -> 201 application/json          Order
  -> 400 application/problem+json  Problem
  -> 409 application/problem+json  Problem
  -> 422 application/problem+json  Problem
~~~

A schema validator must receive **the exact schema for the actual status/Content-Type**. Running the Order schema on a **422** response will report false failures even when the 422 obeys the Problem contract.

### 3.3. OAS 3.1 and JSON Schema 2020-12

OpenAPI 3.1 uses a **JSON Schema dialect compatible with JSON Schema Draft 2020-12** for Schema Objects, along with OpenAPI's additions. Keywords such as **type, properties, required, minLength, maximum, items, oneOf, allOf, additionalProperties** carry their meanings under JSON Schema and the applicable dialect.

**Choose a validator supporting the right dialect.** A tool understanding only OpenAPI 3.0 or older JSON Schema drafts can misbehave on **type: [string, 'null']**, **unevaluatedProperties**, schema compositions, or newer keywords.

### 3.4. Do Not Conflate OpenAPI Document Validators with Payload Validators

- **Document validation:** Does the OpenAPI file follow the specified structure, references, and rules?
- **Instance validation:** Does a JSON request/response match its corresponding Schema Object?
- **HTTP contract validation:** Do headers, method, path, parameter serialization, status, and media type match the operation?

All three tool layers—or a test harness handling all three—are needed.

## 4. OpenAPI 3.1 Example for Request and Response Testing

A condensed specification used throughout this lesson:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Contract Testing API
  version: 1.0.0
servers:
  - url: https://api.example.test
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    OrderItem:
      type: object
      required: [sku, quantity]
      additionalProperties: false
      properties:
        sku:
          type: string
          minLength: 1
          maxLength: 64
        quantity:
          type: integer
          minimum: 1
          maximum: 1000
    CreateOrder:
      type: object
      required: [externalOrderId, currency, items]
      additionalProperties: false
      properties:
        externalOrderId:
          type: string
          minLength: 1
          maxLength: 100
        currency:
          type: string
          enum: [VND, USD]
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            $ref: '#/components/schemas/OrderItem'
        note:
          type: [string, 'null']
          maxLength: 500
    Order:
      type: object
      required: [id, externalOrderId, status, currency, items, createdAt]
      properties:
        id:
          type: string
          minLength: 1
          readOnly: true
        externalOrderId:
          type: string
        status:
          type: string
          enum: [CREATED, CONFIRMED, CANCELLED]
          readOnly: true
        currency:
          type: string
          enum: [VND, USD]
        items:
          type: array
          items:
            $ref: '#/components/schemas/OrderItem'
        note:
          type: [string, 'null']
        createdAt:
          type: string
          format: date-time
          readOnly: true
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
        errors:
          type: array
          items:
            type: object
            required: [path, reason]
            properties:
              path:
                type: string
              reason:
                type: string
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Create an order
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrder'
      responses:
        '201':
          description: Order created
          headers:
            Location:
              required: true
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          description: Malformed syntax request
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '401':
          description: Missing or invalid credentials
        '403':
          description: Insufficient permissions
        '409':
          description: Business conflict
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '415':
          description: Unsupported Content-Type
        '422':
          description: Syntactically valid data failing constraints
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '429':
          description: Rate limit or quota exceeded
        '503':
          description: Service temporarily unavailable
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            minLength: 1
      responses:
        '200':
          description: Readable order
          headers:
            ETag:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '401':
          description: Missing or invalid credentials
        '403':
          description: Insufficient permissions
        '404':
          description: No available resource
~~~

This is an **example contract for learning**, not a mandatory standard for all APIs. A specification can be extended with **examples, scopes, 429/503 bodies, error codes, PATCH, pagination, headers**, and other policies when real requirements call for them.

### 4.1. Reading Key Constraints

- **CreateOrder.required**: request must contain **externalOrderId**, **currency**, **items**.
- **additionalProperties: false**: CreateOrder and OrderItem reject members outside the schema's allowed list.
- **items.minItems: 1**: items array cannot be empty.
- **quantity.type: integer**, **minimum: 1**: quantity=0, -2, "2" are all invalid given the published JSON serialization.
- **note.type: [string, 'null']**: note can be omitted since it is not in required; if present, it can be a string or null.
- **Order.required**: 201/200 responses must include **id**, **status**, **createdAt** alongside the other fields.
- **response headers.Location.required: true**: specifically 201 must include Location per contract.
- **Problem**: errors have a different shape than Order and are selected by status/media type.

### 4.2. Limitations of the Example

- **format: date-time** describes time representation, yet **format in JSON Schema may act only as an annotation**; to assert RFC 3339, configure a validator supporting format assertion or verify separately.
- **readOnly** does not mean any runtime validator will automatically strip that field from requests; understand request/response direction and how tools process annotations.
- **Idempotency-Key** is marked required, yet schema neither stores keys nor prevents double inserts.
- **bearerAuth** requires callers to present credentials, yet does not prove tenant authorization.
- **additionalProperties: false** applies only where declared, not automatically closing all nested response objects.
- OpenAPI **does not decide on its own** whether a request is rate-limited, timed out, or in business conflict.

## 5. Using a Properly Ordered Validation Pipeline

A request passes through multiple processing layers:

~~~mermaid
flowchart TD
    A["HTTP request arrives at gateway/server"] --> B["Size limits, syntax, and media type"]
    B --> C["Authenticate caller"]
    C --> D["Select operation by method/path"]
    D --> E["Parse path/query/header/body per contract"]
    E --> F["Validate schema and constraints"]
    F --> G["Authorize by tenant/resource/field"]
    G --> H["Check domain invariants and concurrency"]
    H --> I["Commit/execute operation"]
    I --> J["Build response with proper status+headers+body"]
    J --> K["Response conformance test / controlled telemetry"]
~~~

This diagram is a **logical model**, not mandating a single order for every framework. Some systems route before authentication; the gateway tier may enforce request size limits before auth; resource authorization may require fetching data; **HTTP preconditions** have standard evaluation ordering; and response validation may run only in CI/staging due to production cost.

### 5.1. Do Not Count Schema Validation as Authorization

Data can be schema-valid while the caller lacks permission:

~~~http
GET /v1/orders/ord_other_tenant HTTP/1.1
Authorization: Bearer <token-tenant-A>
~~~

That **orderId** is a valid string does not make tenant B's order readable. Runtime must still authorize by principal, tenant, and ownership.

### 5.2. Do Not Turn Every Failure into 422

Failures have distinct root causes:

| Situation | Typically Appropriate Status | Error Class |
| --- | --- | --- |
| Malformed JSON body | **400 Bad Request** | Parsing/syntax |
| Unsupported Content-Type | **415 Unsupported Media Type** | Representation/media type |
| Syntactically valid JSON failing semantic schema validation | **422 Unprocessable Content**, or **400** per policy | Schema/validation |
| Missing or invalid token | **401 Unauthorized** | Authentication |
| Valid token, insufficient permissions | **403 Forbidden** or 404 to hide existence | Authorization |
| Resource not found/not exposable | **404 Not Found** | Routing/domain visibility |
| State transition/unique business conflict | **409 Conflict** per contract | Domain |
| Current If-Match does not match | **412 Precondition Failed** | HTTP precondition |
| Missing condition mandated by endpoint | **428 Precondition Required** | HTTP policy |
| Request rate/quota exceeded | **429 Too Many Requests** | Admission control |
| Service temporarily overloaded | **503 Service Unavailable** | Capacity/availability |

There is no HTTP rule requiring every JSON Schema violation to return 422; **choose and publish consistently**, including error bodies and what action the client should take.

## 6. Request Validation Is More Than the JSON Body

An HTTP operation can receive input from:

1. **Path parameters**: orderId.
2. **Query parameters**: pageSize, cursor, filter, sort.
3. **Request headers**: Idempotency-Key, If-Match, Accept, Authorization.
4. **Cookie parameters** if the API uses them.
5. **Request body**: JSON, form, multipart, binary, or other media types.

A tool running JSON Schema only on the body **does not test the full request contract**.

### 6.1. Path Parameters

~~~http
GET /v1/orders/ord_42 HTTP/1.1
~~~

OpenAPI may declare:

~~~yaml
- name: orderId
  in: path
  required: true
  schema:
    type: string
    minLength: 1
~~~

Path parameters are parsed/percent-decoded according to the router/HTTP stack's URI rules before schema validation; do not take raw path strings and run JSON regexes directly against them. Path traversal, encoded separators, ambiguous normalization, and authorization must be handled in application/security layers.

### 6.2. Query Parameters and Serialization

~~~http
GET /v1/orders?pageSize=50&status=CREATED HTTP/1.1
~~~

Example declaration:

~~~yaml
- name: pageSize
  in: query
  required: false
  schema:
    type: integer
    minimum: 1
    maximum: 100
- name: status
  in: query
  required: false
  schema:
    type: string
    enum: [CREATED, CONFIRMED, CANCELLED]
~~~

Wire value **pageSize=50** travels in the query string as text and is **parsed per parameter serialization**, then validated as an integer. Do not apply “JSON string typing” to raw query text and conclude page size 50 is invalid.

Conversely, **pageSize=fifty** or **pageSize=1000** must be rejected per contract when provided.

### 6.3. Repeated and Array Parameters

Cases:

~~~text
?status=CREATED&status=CONFIRMED
?status=CREATED,CONFIRMED
~~~

have different semantics depending on **style/explode** and backend parser. If the API supports multi-status filters, define serialization clearly in OpenAPI; do not let framework A take the first value while framework B takes the last.

### 6.4. Header Parameters

~~~http
Idempotency-Key: order-P-42-intent-1
~~~

Schemas can constrain length/type, yet business rules are still needed: **same key + same intent**, scoped by caller/tenant, key conflict handling, and retention. HTTP header names are **case-insensitive**, so do not fail merely because a client sends **idempotency-key** instead of **Idempotency-Key**.

### 6.5. Authorization and Accept Are Not Two Arbitrary Strings

**Authorization** must not be treated as “header length > 1 is valid”; tokens/credentials and permissions must be verified. **Accept** follows content negotiation rules, which can affect the response media type. If the client accepts no representation the server can provide, the API needs behavior matching HTTP/content negotiation policy, potentially returning **406 Not Acceptable** when appropriate.

### 6.6. Missing vs. Empty in Queries/Headers

Omitting query parameter **pageSize** differs from **pageSize=**. Missing Idempotency-Key differs from a header with an empty value. Requiredness in OpenAPI does not explain every default semantic; test the request parser and input normalization explicitly.

## 7. Content-Type and Parsing: Check Before Schema Instance Validation

### 7.1. Valid JSON with Wrong Media Type

~~~http
POST /v1/orders HTTP/1.1
Content-Type: text/plain

{"externalOrderId":"P-42","currency":"VND","items":[{"sku":"sku_01","quantity":2}]}
~~~

The body looks like JSON, yet **text/plain** mismatches a requestBody publishing only **application/json**. The server may return **415 Unsupported Media Type**, and should not silently parse any text as JSON unless the contract allows it.

### 7.2. application/json with Malformed JSON Syntax

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"externalOrderId":"P-42","items":[}
~~~

This is a **parsing/representation syntax error**, usually returning **400 Bad Request**. The JSON Schema validator does not yet have a valid JSON instance to inspect.

### 7.3. Syntactically Valid JSON Violating the Schema

~~~json
{
  "externalOrderId": "P-42",
  "currency": "VND",
  "items": [
    {"sku": "sku_01", "quantity": "2"}
  ]
}
~~~

**quantity** is a string, whereas the schema requires **integer**. Do not treat this as valid merely because a framework automatically **coerced** the string to a number. If the server intentionally accepts coercion, review the wire/validation contract and document it clearly.

### 7.4. Media Types with Parameters

~~~http
Content-Type: application/json; charset=utf-8
~~~

Use a proper media type parser; do not mechanically compare the whole string against **application/json** and reject parameters valid under policy. For JSON, charset encoding must follow JSON/HTTP standards rather than arbitrary decoding.

### 7.5. Not Every Body Is JSON

OpenAPI can describe **multipart/form-data**, **application/x-www-form-urlencoded**, **application/octet-stream**, or **application/problem+json**. Tooling must pick the matching validator/decoder. Do not run a JSON Schema validator directly on raw PDF/upload bytes without an appropriate representation contract.

### 7.6. Size and Depth Must Have Independent Limits

A JSON body can be schema-valid yet abnormally large or deeply nested so as to exhaust CPU/memory. Enforce max body bytes, parser depth, timeouts, and resource budgets. Constraints like **maxItems** are useful, yet do not replace transport and gateway protections.

## 8. Required, Optional, Null, Empty, and Default

This group causes many bugs between client SDKs and backends.

### 8.1. Required Means the Member Must Be Present

Schema:

~~~json
{
  "type": "object",
  "required": ["externalOrderId"],
  "properties": {
    "externalOrderId": {"type": "string", "minLength": 1}
  }
}
~~~

An instance:

~~~json
{}
~~~

is invalid because **externalOrderId** is absent.

The following instance has the member yet fails the constraint:

~~~json
{"externalOrderId": ""}
~~~

because minLength=1.

### 8.2. Optional Does Not Mean Nullable

Schema:

~~~json
{
  "type": "object",
  "properties": {
    "note": {"type": "string"}
  }
}
~~~

Allows:

~~~json
{}
~~~

and:

~~~json
{"note":"Deliver during business hours"}
~~~

yet **disallows**:

~~~json
{"note": null}
~~~

unless **null** is added to type or a corresponding schema combinator.

### 8.3. Nullable in OAS 3.1

~~~json
{
  "type": "object",
  "properties": {
    "note": {
      "type": ["string", "null"],
      "maxLength": 500
    }
  }
}
~~~

Allows **note absent, null, or a string up to 500 characters**. The **maxLength** keyword applies only when the instance is a string, so null does not fail.

OpenAPI 3.0 uses **nullable: true**; in OAS 3.1, prefer the appropriate JSON Schema dialect syntax. Do not put 3.0-style **nullable: true** into OAS 3.1 and assume Draft 2020-12 validators will understand it.

### 8.4. Empty Array Differs from Absent and Null

~~~json
{"items":[]}
~~~

With **minItems: 1**, this array has the right type yet **violates the constraint**. **items: null** has the wrong type, while absent items violates **required**.

### 8.5. Zero and False Are Valid Values by Type

~~~json
{"quantity":0}
~~~

Fails due to **minimum: 1**, not because 0 is treated as missing. Similarly **false** is a present boolean, and must not be treated as absent by “if (!value)” logic.

### 8.6. default Is Not an Auto-Fill Instruction

A schema:

~~~json
{
  "type": "integer",
  "default": 50,
  "minimum": 1,
  "maximum": 100
}
~~~

The **default** keyword in JSON Schema serves as an annotation; JSON Schema validation **does not require inserting 50** when the field is missing. A framework can be configured to apply defaults, which is **implementation behavior** that must be documented and tested.

### 8.7. readOnly/writeOnly Affect Request/Response Direction

A **readOnly** property can appear in responses and should not be sent by consumers as an authoritative update value; **writeOnly** is for request data that should not be returned. Their meaning and requiredness in OpenAPI are analyzed separately because they are a very common source of discrepancy across generators.

## 9. Integers, Decimals, and Precision

### 9.1. Integer Means a JSON Number with an Integer Mathematical Value

JSON has number, not syntactic int32/int64 types. JSON Schema **type: integer** applies to JSON numbers with integer mathematical values; a validator may accept numeric token **2.0** as an integer since it has no fractional part by value, depending on parser representation handling.

Do not use **regexes on raw JSON text** in place of JSON Schema semantics unless the contract mandates a specific digit syntax.

### 9.2. int64 and JavaScript Safe Integers

Some backends serialize 64-bit identifiers or counters:

~~~json
{"orderSequence": 9007199254740993}
~~~

This value exceeds JavaScript's **Number.MAX_SAFE_INTEGER = 9007199254740991**. Even though the JSON is syntactically valid and schema uses integer, a JS client parsing it as Number may **lose precision**.

If large identifiers must remain exact, consider string wire format:

~~~json
{"orderSequence": "9007199254740993"}
~~~

and publish the corresponding schema/type. Never change an existing number field to string without accounting for old client compatibility.

### 9.3. Decimal Money Should Not Use Uncontrolled Floats

Example:

~~~json
{"amount": "125000.50", "currency": "VND"}
~~~

Using a well-defined decimal string or minor-unit integer per currency can be safer when precision matters. Schemas should specify **type, pattern/range, precision, and unit**. Validation must also check currency/amount business rules, not just pattern matching.

### 9.4. NaN, Infinity, and Negative Zero

**NaN/Infinity** are not valid JSON numbers per RFC 8259. Parsers should reject them or handle them as syntax errors per policy. **-0** can parse as zero; if business rules attach special meaning to negative zero, schema type=number does not capture those semantics.

### 9.5. minimum, maximum, and multipleOf

~~~json
{
  "type": "number",
  "minimum": 0,
  "exclusiveMaximum": 100,
  "multipleOf": 0.01
}
~~~

A proper validator evaluates numbers per JSON Schema semantics rather than naive binary floating-point math that falsely concludes **0.3** is not a multiple of **0.01** due to machine epsilon. For money and precision, test with an appropriate decimal library.

## 10. Strings, Unicode, and Time

### 10.1. minLength/maxLength Do Not Measure UTF-8 Bytes

JSON Schema string length is interpreted in **Unicode code points** per JSON Schema rules, not UTF-8 byte count or language-specific UTF-16 code units. A string with diacritics or emojis can differ significantly between byte length and character/code point length.

Test with accented Vietnamese, emojis, combining marks, and valid Unicode inputs; do not assume a runtime's length function matches the standard if it counts different units.

### 10.2. pattern Is Regex, Yet Flavor Matters

~~~json
{
  "type": "string",
  "pattern": "^[A-Z]{3}-[0-9]{4}$"
}
~~~

This example accepts **ORD-0042** and rejects **ord-0042**. JSON Schema pattern uses an ECMA-262 recommended regex syntax, though validator support varies; stick to a portable subset and test across client languages.

### 10.3. format date-time

~~~json
{
  "type": "string",
  "format": "date-time"
}
~~~

Example value:

~~~json
"2026-11-27T10:15:30Z"
~~~

Distinguish **schema annotation/format assertion** from business checks: a valid RFC 3339 date may still **fall outside an allowed window** or miss a workflow deadline. Never assume date-time format guarantees current time or valid token expiry.

### 10.4. Do Not Arbitrarily Use Local Timezones

Instants exchanged over APIs should have explicit timezone/offset; if the contract uses UTC, values need **Z** or a compatible offset format. **Date-only** values like birth dates or invoice dates carry calendar meaning, distinct from instants in timezones.

### 10.5. Email, URI, and Other Formats

Not all validators assert **format: email/uri/uuid** by default. If format affects server acceptance, specify **format assertion mode**, library dependencies, and negative tests. Valid UUID syntax does not prove a resource exists; valid email syntax does not prove a mailbox actually receives mail.

### 10.6. Unicode Normalization

Two visually identical strings can use different code points. JSON Schema **does not automatically NFC-normalize inputs**. If domain keys/names require normalization or case folding, decide rules prior to validation/dedup and test consistently across every layer.


## 11. Objects, Nested Arrays, and Multi-Level Constraints

A valid request:

~~~json
{
  "externalOrderId": "P-42",
  "currency": "VND",
  "items": [
    {"sku": "sku_01", "quantity": 2},
    {"sku": "sku_02", "quantity": 1}
  ],
  "note": null
}
~~~

Validators must check the root **object**, required members, currency enum, items array **1..100** elements, each item's sku/quantity types and bounds, plus unknown-field rules. Checking only that the root has an **items** property is insufficient.

### 11.1. additionalProperties: false Is a Public Decision

~~~json
{
  "type": "object",
  "required": ["sku", "quantity"],
  "additionalProperties": false,
  "properties": {
    "sku": {"type": "string"},
    "quantity": {"type": "integer"}
  }
}
~~~

Instance:

~~~json
{"sku":"sku_01","quantity":2,"isAdmin":true}
~~~

fails schema due to the unknown property. This rule helps catch typos and overposting. However, **additionalProperties: false** in **response** schemas can also cause strict consumer SDKs/validators to reject new fields in the future. Do not close every response object without evaluating compatibility policy.

### 11.2. Unknown Request Fields: Three Options

- **Reject:** clear error, prevents typos and mass assignment.
- **Ignore:** tolerant, yet can hide client bugs since the field has no effect.
- **Extension fields:** accept a type- and size-bounded namespace/map.

Choose a policy, publish it, and test consistently. If the spec forbids unknown fields while runtime silently ignores them, **contract drift** already exists.

### 11.3. uniqueItems Does Not Mean Unique Business Keys

~~~json
{
  "type": "array",
  "uniqueItems": true,
  "items": {"type": "string"}
}
~~~

**uniqueItems** rejects identical JSON values. Yet two line items with the same sku and different quantities are two distinct JSON objects; JSON Schema cannot conclude **sku must be unique**. That business rule requires custom validation or appropriate model design.

### 11.4. Cross-Field Constraints

A schema can require **pickupLocationId** when **deliveryMethod=PICKUP**:

~~~json
{
  "type": "object",
  "required": ["deliveryMethod"],
  "properties": {
    "deliveryMethod": {"enum": ["PICKUP", "SHIPPING"]},
    "pickupLocationId": {"type": "string"},
    "shippingAddress": {"type": "string"}
  },
  "if": {
    "properties": {"deliveryMethod": {"const": "PICKUP"}},
    "required": ["deliveryMethod"]
  },
  "then": {"required": ["pickupLocationId"]},
  "else": {"required": ["shippingAddress"]}
}
~~~

**if/then/else**, **dependentRequired**, and composition can express many cross-field conditions. Still, this schema does not know whether pickupLocationId exists, belongs to the right tenant, or is open.

### 11.5. Map Fields and Property Names

A labels field might be a map:

~~~json
{"labels":{"department":"support","priority":"normal"}}
~~~

Use **additionalProperties: {type: string}**, **patternProperties**, **propertyNames**, and **maxProperties** to bound types/keys. Max payload bytes and resource budgets are still required to block oversized or deeply nested inputs.

## 12. oneOf, anyOf, allOf, and Discriminator

### 12.1. oneOf Means Exactly One Schema Matches

~~~json
{
  "oneOf": [
    {
      "type": "object",
      "required": ["kind", "orderId"],
      "properties": {
        "kind": {"const": "OrderCreated"},
        "orderId": {"type": "string"}
      }
    },
    {
      "type": "object",
      "required": ["kind", "reason"],
      "properties": {
        "kind": {"const": "OrderRejected"},
        "reason": {"type": "string"}
      }
    }
  ]
}
~~~

An instance must match **exactly one** branch. If branch schemas overlap, an instance matching both **fails** oneOf.

### 12.2. anyOf and allOf

- **anyOf:** at least one subschema validates.
- **allOf:** all subschemas validate.
- **oneOf:** exactly one subschema validates.

Use the right operator for polymorphic payloads. Never use oneOf merely because it “looks like a union” while ignoring overlap.

### 12.3. OpenAPI Discriminator Does Not Replace Validation

**discriminator** assists subtype mapping in OpenAPI tooling, yet does not make a JSON instance valid when subschema constraints fail. Tests must execute real **oneOf/anyOf** validation rather than just inspecting the kind field and skipping remaining constraints.

### 12.4. Composition with additionalProperties

When combining object schemas via **allOf**, a subschema setting **additionalProperties: false** can reject properties defined in sibling subschemas. JSON Schema 2020-12 provides **unevaluatedProperties** to support certain composition patterns, requiring compatible validators and tests.

## 13. readOnly, writeOnly, and Bidirectional Schemas

### 13.1. A Single Order Schema Can Cause Confusion

~~~yaml
Order:
  type: object
  required: [id, status, createdAt]
  properties:
    id:
      type: string
      readOnly: true
    status:
      type: string
      readOnly: true
    createdAt:
      type: string
      format: date-time
      readOnly: true
    customerNote:
      type: string
    internalSecret:
      type: string
      writeOnly: true
~~~

In OpenAPI, **readOnly** marks response-oriented properties, **writeOnly** request-oriented properties. When a readOnly property is in required, requiredness applies to **responses**; for writeOnly in required, it applies to **requests**.

### 13.2. Plain JSON Schema Validators Do Not Know Direction Automatically

readOnly/writeOnly are annotations in JSON Schema. A plain JSON Schema validator does not know whether it is checking a request or response, nor does it necessarily enforce OpenAPI directional requiredness.

Options include:

- **OpenAPI-aware validator** configured with request/response context.
- **Separate schemas** like CreateOrder, UpdateOrderPatch, and OrderResponse.
- **Negative tests** confirming client-sent id/status cannot alter server-managed fields and writeOnly secrets are never echoed.

### 13.3. Never Treat Annotations as Security

If a framework automatically binds request bodies onto database entities, a caller can try:

~~~json
{
  "externalOrderId": "P-42",
  "currency": "VND",
  "items": [{"sku": "sku_01", "quantity": 2}],
  "tenantId": "tenant-other",
  "status": "CONFIRMED"
}
~~~

An API with **additionalProperties: false** must reject unknown fields; additionally, runtime needs **DTO allowlists, resource authorization, and domain rules**, rather than relying on readOnly/description. This is the mass assignment/overposting risk.

### 13.4. Separating Directions Reduces Confusion

~~~text
CreateOrderRequest   -> externalOrderId, currency, items, note
OrderResponse        -> id, externalOrderId, status, createdAt, ...
OrderMergePatch      -> only editable fields
ProblemResponse      -> type, title, status, code, errors
~~~

Reuse shared components for Item, Money, or Address when stable, without forcing every representation to share identical requiredness.

## 14. Response Validation Must Select the Right Status, Headers, and Media Type

A response test must ask:

1. Is **status** declared by the operation?
2. Does **Content-Type** match the body and response content map?
3. Are required **headers** present with valid values?
4. Does **body** match the schema for that exact **status + media type**?
5. Do headers/body follow HTTP semantics, such as Location on 201 or no content on 204?
6. Do error responses follow Problem Details/error contract without leaks?
7. Did the real business behavior commit with proper authorization?

### 14.1. Wrong Status Despite Valid Body

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id":"ord_42",
  "externalOrderId":"P-42",
  "status":"CREATED",
  "currency":"VND",
  "items":[{"sku":"sku_01","quantity":2}],
  "createdAt":"2026-11-27T10:15:30Z"
}
~~~

The body may match the Order schema. Yet if the **POST** contract declares only **201** for creation success and omits 200 for that case, the **status/operation contract mismatch** must still be caught.

### 14.2. Valid 201 Status Yet Missing Location

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "id":"ord_42",
  "externalOrderId":"P-42",
  "status":"CREATED",
  "currency":"VND",
  "items":[],
  "createdAt":"2026-11-27T10:15:30Z"
}
~~~

This response lacks the mandatory **Location** per the OpenAPI example. Also, items=[] may violate business rules. Note that the **Order schema** in the example omitted **minItems** on the response, so a validator checking only that schema would **PASS items=[]**. This shows **schemas only enforce constraints actually declared**.

### 14.3. Headers Have Their Own Syntax

HTTP header names are **case-insensitive**. **Content-Type: application/json; charset=utf-8** is not necessarily a violation if policy allows it. **Location** is a URI reference needing matching semantics; **ETag** uses entity-tag syntax; **Retry-After** uses delta-seconds or HTTP-date.

Do not put JSON Schema **type: string** on a header and conclude every value is semantically valid.

### 14.4. Gateway-Generated Responses Must Also Obey the Contract

A backend 422 might be Problem JSON, yet an API gateway 429 or load balancer 503 might return HTML. If docs promise all error responses use **application/problem+json**, test across all layers; if that cannot be guaranteed, SDKs need fallbacks based on **status/Content-Type**.

## 15. 204, 304, 202, and Responses Without an Order JSON Body

### 15.1. 204 No Content

~~~http
HTTP/1.1 204 No Content
ETag: "order-42-v8"
~~~

**204** has no message content. Never try to parse an Order JSON body or require an id in a 204 body. If a backend actually sends a JSON body on 204, it violates HTTP semantics.

### 15.2. 304 Not Modified

~~~http
HTTP/1.1 304 Not Modified
ETag: "order-42-v8"
Cache-Control: private, no-cache
~~~

**304** carries no representation content. Caches can reuse stored bodies per revalidation rules; never treat an empty 304 body as an empty resource.

### 15.3. 202 Accepted

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/jobs/job_42

{
  "jobId": "job_42",
  "state": "queued",
  "statusUrl": "/v1/jobs/job_42"
}
~~~

**202** can return a **JobAccepted schema**, not Order schema. The API merely accepted the request for processing; the job may fail later. Tests must verify the status endpoint and async workflow.

### 15.4. 201 Under HTTP vs. a Specific 201 Contract

HTTP does not require every 201 response to carry an Order JSON body, yet **this lesson's OpenAPI example requires Location and an Order body**. Distinguish HTTP obligations from provider-published obligations.

### 15.5. HEAD Has No Representation Body

**HEAD** provides metadata corresponding to GET per HTTP semantics when supported, without transmitting a body. Never run GET response-body validation against an empty HEAD response without checking the method.

## 16. Problem Details and Error Schema Testing

### 16.1. Error Responses Are a Mandatory Part of Contract Design

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_422_a1

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Invalid order data",
  "status": 422,
  "detail": "One or more fields failed constraints.",
  "code": "VALIDATION_FAILED",
  "errors": [
    {"path": "/items/0/quantity", "reason": "MUST_BE_POSITIVE_INTEGER"}
  ]
}
~~~

Members **type, title, status, detail** belong to RFC 9457 Problem Details; **code/errors** are extensions per the example contract. Publish any extensions clients depend on, and do not treat them as mandatory properties of every Problem.

### 16.2. Body status and HTTP status Must Agree

An HTTP 422 response with JSON **"status": 500** can still pass a schema requiring only integer, yet **violates the semantic contract**. Add assertions comparing both values and checking code/reason against the error catalog.

### 16.3. Errors by Field Path

~~~json
{
  "errors": [
    {"path": "/items/0/quantity", "reason": "MUST_BE_POSITIVE_INTEGER"}
  ]
}
~~~

If using **JSON Pointer**, define escaping for **~** and **/**, as well as how query/header errors are represented. Do not assume every server error path follows JSON Pointer unless published in the contract.

### 16.4. Do Not Leak Internal Error Details

Schemas may allow extra properties, so a payload leaking an **SQL exception, raw token, password, or tenant data** can still PASS basic schema validation. Security tests and response allowlists/redaction are needed. Never echo sensitive raw requests into public validation errors.

### 16.5. Authentication, Authorization, and Gateway Errors

401/403/404/429/503 also need negative tests. If an error is generated before reaching the application, configure proxies/gateways to match the contract or publish sensible SDK fallbacks. Never assume every error carries a JSON body.

## 17. Server-Side Request Validation and Avoiding Out-of-Contract Coercion

Pseudocode:

~~~text
handleCreateOrder(httpRequest):
    limitIncomingBytesAndDecodeSafely(httpRequest)
    actor = authenticate(httpRequest)
    route = resolveOperation("POST", "/v1/orders")
    assertSupportedMediaType(httpRequest.contentType, route)

    rawPayload = parseJson(httpRequest.body)
    rejectAmbiguousDuplicateKeysAccordingToPolicy(rawPayload)

    request = validateAgainstSchema(
        rawPayload,
        schema = CreateOrder,
        dialect = "OpenAPI 3.1 / JSON Schema 2020-12",
        direction = "request"
    )

    key = parseAndValidateHeader(httpRequest, "Idempotency-Key")
    authorize(actor, "orders:create", request)
    validateDomainRules(request)

    order = commitWithIdempotency(actor, key, request)
    return build201Response(order)
~~~

This is pseudocode, not mandating a single middleware order for every framework. Parsers, authentication, tenant isolation, HTTP preconditions, and rate limiting must coordinate per system.

### 17.1. Validators Need the Right Dialect

A validator supporting only Draft 7 cannot be considered sufficient for OAS 3.1 schemas using **type unions, unevaluatedProperties, if/then**, and 2020-12 keywords. Choose the right version and test tricky keywords.

### 17.2. Do Not Silently Coerce Strings to Numbers in JSON Bodies

If a body sends:

~~~json
{"quantity":"2"}
~~~

a framework with **coerce string to integer** enabled may accept it. Yet if the public JSON contract requires integer, runtime accepts out-of-schema input. Query parameters require deserializing from URI text, whereas JSON bodies already have JSON types; those two cases **must not be conflated**.

### 17.3. Valid Schema Does Not Prove Authorization

After validation, actor permissions, tenant ownership, database constraints, idempotency, transactions, and request cost limits are still needed. Never treat schema validators as the sole security layer.

### 17.4. Validate Before Unwanted Side Effects

A request with quantity=-3 rejected with 422 **must not call the Payment API to authorize funds** before rejecting. When domain workflows have side effects, validation/admission boundaries must ensure rejected requests cause no out-of-contract mutations.


## 18. Pattern for Checking Responses Against Published Contracts

A response harness can validate in this logical order:

~~~text
assertResponseMatchesContract(request, response, openapi):
    operation = resolveOperation(request.method, request.path, openapi)
    responseSpec = matchResponseStatus(operation.responses, response.status)

    assertAllowedStatus(response.status, responseSpec)
    assertRequiredHeaders(response.headers, responseSpec.headers)

    if request.method == "HEAD" or response.status in [204, 304]:
        assertNoRepresentationContent(response)
        return

    contentSpec = matchMediaType(
        response.headers.ContentType,
        responseSpec.content
    )

    instance = decodeBodyByMediaType(response.body, contentSpec)
    validateJsonSchema(
        instance,
        contentSpec.schema,
        direction = "response",
        dialect = "JSON Schema 2020-12"
    )

    assertSemanticInvariants(request, response, instance)
~~~

This is pseudocode and does not cover every HTTP case such as 1xx, CONNECT, response streaming, or multipart. The goal is avoiding bad checks like **every 2xx uses Order schema** or **every error has a JSON body**.

### 18.1. Match the Right Operation When Route Parameters Exist

Actual request:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
~~~

Must map to the spec operation:

~~~text
GET /v1/orders/{orderId}
~~~

rather than looking up raw path **/v1/orders/ord_42** as a literal key. The test harness must also handle ambiguous routes, percent-encoding, and path precedence.

### 18.2. Specific Statuses, Wildcards, and Default

An OpenAPI Response Object can describe specific statuses like **200, 201, 422**, patterns like **2XX**, or a **default** response per spec. Validators must apply proper matching rules rather than arbitrarily picking the 200 schema for all 2xxs.

When a contract uses a default error response, still distinguish **undocumented error bodies** from 4xx/5xx covered by default. Tests should clearly report which schema evaluated the response.

### 18.3. Content-Type and Headers Must Be Checked Independently

If the body is JSON yet the server returns **Content-Type: text/html**, a plain JSON Schema validator misses the HTTP issue. If required Location is missing, a schema-valid body still fails. Check status/headers/media type before instance validation.

### 18.4. Response Validation in Staging vs. Production

**CI/staging:** validate full responses and fail tests immediately on mismatch.

**Production:** validating large bodies or streams can hurt resources; consider sampling, size limits, and logging only **error code + schema path + operation ID**, never raw PII. Yet sampling does not replace CI conformance; production telemetry detects drift outside test environments.

### 18.5. Never Patch Missing Response Fields with Defaults

If the provider forgets **status**, a client SDK silently inserting **status=CREATED** can mask provider bugs and trigger wrong business decisions. Tests must record mismatches instead of quietly fixing responses to pass schemas.

## 19. Provider and Consumer Contract Testing

### 19.1. Provider Verification

The provider runs its real API implementation, sends requests per contract, and checks responses:

~~~text
POST /v1/orders, valid body, valid caller
 -> 201, Location, Order schema

POST /v1/orders, quantity=0
 -> error per policy, Problem schema if published

GET /v1/orders/ord_42, authorized
 -> 200, Order schema

GET /v1/orders/ord_42, caller from different tenant
 -> no data leaked
~~~

Do not validate only the OpenAPI file: **once published, implementation must match**.

### 19.2. Consumer-Driven Contracts

Consumers can record interactions they depend on: request shape, status, key fields, error behavior. The provider verifies against those interactions before release.

**Consumer-driven contract tests** add protection for specific clients, yet do not replace full public OpenAPI coverage, validation of other endpoints, security, or scenarios unrecorded by any consumer.

### 19.3. Multiple Simultaneous Consumers

Client A uses only **id/status**; client B needs **createdAt/items**; SDK C has closed enums. A provider can pass A's tests while breaking B/C.

You need:

- A versioned **public contract**.
- Provider conformance against the shared contract.
- Consumer verification across supported client versions.
- Compatibility rules and deprecation notices.
- Avoiding testing only the latest SDK.

### 19.4. Mocks Do Not Replace Real Servers

A mock generated from a spec can always return a valid Order JSON while the real backend returns 500 or omits Location. Mocks help frontend/partner teams work early, **never proving runtime schema conformance or domain behavior**.

### 19.5. Code-Generated Specs Can Be Wrong Together with Code

If you test a provider against an OpenAPI spec auto-generated from broken code, both can **match each other while breaking the published contract**. Always diff against the **published baseline**, never treating the currently generated spec as the sole truth for compatibility.

## 20. Designing Tests from Schema Constraints

Do not just create one valid JSON and one generic invalid JSON. Every keyword needs positive, negative, and boundary cases.

| Constraint | Valid Request | Request to Reject |
| --- | --- | --- |
| type: string | "P-42" | 42 |
| required | Member present | Member absent |
| minLength: 1 | "x" | "" |
| maxLength: 100 | 100 code points | 101 code points |
| enum: [VND, USD] | "VND" | "EUR" |
| type: integer | 2 | "2" or 2.5 |
| minimum: 1 | 1 | 0 |
| maximum: 1000 | 1000 | 1001 |
| minItems: 1 | One element | [] |
| maxItems: 100 | 100 elements | 101 elements |
| additionalProperties: false | Known fields | Undeclared field |
| type: [string, null] | string, null | true |
| format: date-time | Valid RFC 3339 timestamp | Invalid string if validator asserts format |
| pattern | Matching string | Wrong case/length |
| oneOf | Matches exactly one branch | Matches zero or multiple branches |
| readOnly/writeOnly | Right direction | Sent/echoed against policy |

### 20.1. One Invalid Case per Primary Rule

If a request simultaneously omits externalOrderId, has a negative quantity, and uses an invalid currency, the backend may report only the first error. That **does not prove all three constraints were checked**.

Test each constraint independently, then add multi-error tests for error aggregation if the contract publishes it.

### 20.2. Test Expected Status, Not Just “Rejected”

If quantity=0, tests should assert **HTTP status** per policy (e.g., 422), media type **application/problem+json**, Problem schema, and matching code/path. **500** is also a rejection, yet the wrong contract error type.

### 20.3. Boundary Tests Catch Off-by-One Errors

For minLength 1: test 0 and 1; for maxItems 100: test 100 and 101; for quantity range 1..1000: test 0, 1, 1000, 1001. Never test only 2 and 999 and assume boundaries work.

### 20.4. Test Nested Fields Too

In the items array, an error can occur at **/items/0/quantity**. Test multi-element arrays at first, middle, and last positions; verify error paths do not misreport indices.

## 21. Fuzzing, Property-Based, and Metamorphic Tests

### 21.1. Schema-Driven Fuzzing

A generator can produce many schema-valid and schema-invalid JSON instances. Useful for finding parser crashes, edge cases, and unexpected type coercion. However, fuzzing **does not automatically know** whether payment charged twice or tenant isolation broke.

### 21.2. Property-Based Validation

Example properties:

~~~text
For each valid CreateOrder generated from schema:
    request must not fail solely because of structural mismatch

For each CreateOrder with one mandatory member removed:
    request must fail structural validation

For each number outside declared minimum/maximum:
    request must not pass the corresponding numeric constraint
~~~

These properties must include **preconditions on permissions, business state, and resource limits**; not every schema-valid JSON must succeed in creating an order.

### 21.3. Metamorphic Testing

Transformations preserving JSON meaning:

- Reordering JSON object members while keeping values unchanged.
- Adding valid JSON whitespace.
- Changing HTTP header casing from **Idempotency-Key** to **idempotency-key**.
- Expressing the same datetime instant with another valid offset if the contract accepts it.

These transformations should not make the server misinterpret data under standard semantics. Transformations that can alter business outcomes (such as changing tenant token or currency) must be tested by their own meaning, not treated as equivalents.

### 21.4. Duplicate JSON Keys

A JSON object with duplicate member names can be handled by different parsers as **first-wins, last-wins, or reject**. RFC 8259 states member names should be unique for interoperability; schema validation on an already-parsed object **may not detect raw duplicate keys**.

If safety/consistency demands rejecting duplicate keys, check at the **JSON parsing layer** or use a strict parser; do not expect a post-parse JSON Schema validator to see both keys.

### 21.5. Fuzzing Limits

Run fuzz/load tests only in authorized staging environments; cap request size, nesting depth, RPS, concurrency, timeouts, case counts, and cleanup. Never send gigabyte payloads to “probe limits” on production.

## 22. Measuring Coverage by Contract, Not Just by Code

### 22.1. Coverage by Operation and Status

| Operation | Happy Path | Input Errors | Auth Errors | Domain Conflict | Capacity |
| --- | --- | --- | --- | --- | --- |
| POST /v1/orders | 201 + Order | 400/415/422 | 401/403 | 409 | 429/503 |
| GET /v1/orders/{id} | 200 + Order | Invalid path/query | 401/403/404 | N/A unless documented | 429/503 |
| PATCH /v1/orders/{id} | 200/204 per contract | 400/415/422 | 401/403/404 | 409/412/428 | 429/503 |

This is a guiding matrix; each real operation need only test responses present in its **published contract**. Do not force every status onto every method.

### 22.2. Coverage by Constraint

For every required field, test missing; for optional nullable, test missing/null/value; for enums, test allowed/unknown; for nested arrays, test size bounds and item schemas.

### 22.3. Coverage by Client Version

If older SDK versions remain supported, the provider must run corresponding compatibility/consumer tests. Adding a response status enum can pass the new spec yet break old clients using exhaustive switches.

### 22.4. When Specs Are Incomplete, 100% Coverage Is Still Wrong

An OpenAPI document omitting **/v1/admin/export** can reach 100% coverage of listed routes while the actual endpoint goes ungoverned. Reconcile **route inventory**, gateway configs, and generated metadata against the public spec.

## 23. Compatibility: New Schema Valid Yet Old Consumers Break

### 23.1. Changing Requiredness

Changing a request field from **optional → required** can reject all old clients omitting it. Changing a response field from **required → optional** can leave old SDKs missing data. Spec diffs/reviews and migration policies are needed.

### 23.2. Adding Response Enum Values

If **Order.status** adds **ARCHIVED**, a client using a closed enum may fail deserialization. Adding enum values is not automatically backward compatible for every consumer. Publish **open enums** or unknown fallbacks when business states may expand.

### 23.3. additionalProperties and Extension Policy

Adding an optional response field while the schema uses **additionalProperties: false** and strict consumer validators still use the old schema can break clients. If the API supports extensibility, define formal unknown-response-field contracts and test SDKs.

### 23.4. Changing HTTP Status Despite Same Body

Changing order creation POST from **201 Created** to **202 Accepted** alters the entire workflow: the client no longer gets a created resource immediately and must poll a job. Schema diff shows a response change, yet only **semantic review** gauges the full impact.

### 23.5. Changes Invisible to Schemas

An endpoint can return the same schema while changing sort order, timezone interpretation, quotas, idempotency semantics, or field permissions; tools inspecting only JSON shape will miss these. Behavioral tests and changelogs are required.

### 23.6. Provider-Driven and Consumer-Driven Are Not Mutually Exclusive

Provider tests check the public contract; consumer tests check actual client interactions. Use both to reduce risk during asynchronous releases.

## 24. Contract Drift: When Spec, Code, and Docs Diverge

Drift takes several forms:

~~~text
OpenAPI says required field currency
Server accepts requests without currency silently
    -> request contract drift

OpenAPI says POST returns 201 + Location
Server returns 200 without Location
    -> response contract drift

OpenAPI says 422 application/problem+json
Gateway returns 422 text/html
    -> cross-layer contract drift

OpenAPI schema is generated from new backend
Public clients still use previous contract
    -> published-compatibility drift
~~~

### 24.1. Both Design-First and Code-First Can Drift

Design-first teams can edit specs and forget to implement them; code-first teams can refactor DTOs and regenerate specs without consumer review. Both flows need CI conformance and baseline diffs.

### 24.2. Mocks Cannot Be the Final Verification Source

Mocks generated from draft specs may have the right shape before the backend supports them. Clients passing against mocks do not prove production readiness.

### 24.3. Contract Versions Must Match Deployment Stages

Never publish OpenAPI from the latest main branch as the production contract before production deploys it. Maintain **versioned spec artifacts**, matching SDKs/docs, and clear release compatibility windows.

### 24.4. Telemetry-Reported Drift Needs an Owner

When undocumented statuses, missing response fields, or 422 instead of 409 appear, assign an owner, add a regression test, and decide whether to **fix code or update the contract** after impact assessment. Never “edit the spec to match a bug” while ignoring promises to existing consumers.


## 25. Integrating Schema Validation into CI and Release Gates

A solid workflow does more than lint one YAML file; it protects the **published contract** before consumers receive a new release.

### 25.1. Design-First Pipeline

~~~yaml
# CI pseudocode; action names illustrate responsibilities, not real commands.
pull_request:
  files: [api/openapi.yaml, docs/api]
steps:
  - name: Validate OpenAPI and references
    action: validate_oas_3_1
  - name: Check examples and conventions
    action: schema_example_tests_and_lint
  - name: Compare against published contract
    action: breaking_change_diff
  - name: Verify provider implementation
    action: run_http_conformance_in_staging
  - name: Verify supported consumers
    action: consumer_contract_verification
  - name: Publish matching artifacts
    action: release_server_spec_docs_sdk
~~~

A spec PR may precede backend work, yet before release you still need **provider runtime conformance**, security, and integration tests.

### 25.2. Code-First Pipeline

~~~yaml
# CI pseudocode, not configuration for a specific CI provider.
pull_request:
  files: [src/controllers, src/models, src/validators]
steps:
  - name: Build and unit test
    action: build_server
  - name: Generate OpenAPI deterministically
    action: generate_openapi
  - name: Validate generated specification
    action: validate_refs_schema_examples
  - name: Compare against public baseline
    action: breaking_change_diff
  - name: Verify actual HTTP behavior
    action: provider_conformance_tests
  - name: Verify supported SDK versions
    action: consumer_compatibility_tests
  - name: Release matching artifacts
    action: versioned_publication
~~~

**Generated OpenAPI matching current code does not prove compatibility with the old public contract.** If generator and server change together, comparing only those two misses breaking changes for consumers.

### 25.3. Tiered Gates

| Gate | What It Catches |
| --- | --- |
| OpenAPI validator | Invalid OAS 3.1 file, broken refs |
| Schema example validator | JSON examples failing schema |
| Lint/style rules | Naming, errors, missing security metadata |
| Compatibility diff | Breaking schema/status/parameter changes |
| HTTP provider conformance | Runtime request/response deviating from spec |
| Consumer verification | Legacy client versions broken |
| Security negatives | BOLA, mass assignment, secret leaks |
| Resilience/load tests | Retries, timeouts, capacity, concurrency |
| Runtime telemetry | Rare drift occurring outside CI |

### 25.4. Pin Toolchain and Dialect

Validators and generators differ on **nullable type unions, format assertions, oneOf, Unicode, additionalProperties, and precision**. Pin versions, verify deterministic outputs, and run regression tests when upgrading tooling to separate tool quirks from real contract changes.

### 25.5. Publish to the Right Release Stage

A portal pulling specs automatically from main may advertise endpoints production does not yet serve. Manage **server versions, OpenAPI artifacts, SDKs, docs, release notes, and compatibility** as parts of a single public contract lifecycle.

## 26. Hands-On Practice with curl and a Test Harness

**api.example.test** and token placeholders are for learning only; use authorized staging environments when practicing.

### 26.1. Schema-Valid Request

~~~bash
curl -i -X POST \
  'https://api.example.test/v1/orders' \
  -H 'Authorization: Bearer <access-token>' \
  -H 'Idempotency-Key: test-P-42' \
  -H 'Content-Type: application/json' \
  --data '{"externalOrderId":"P-42","currency":"VND","items":[{"sku":"sku_01","quantity":2}]}'
~~~

Do not stop at 2xx: check status **201**, **Location**, **Content-Type**, Order JSON schema, createdAt, id, and ability to read the resource via Location with proper permissions.

### 26.2. Invalid Nested Type Request

~~~bash
curl -i -X POST \
  'https://api.example.test/v1/orders' \
  -H 'Authorization: Bearer <access-token>' \
  -H 'Idempotency-Key: test-bad-quantity' \
  -H 'Content-Type: application/json' \
  --data '{"externalOrderId":"P-43","currency":"VND","items":[{"sku":"sku_01","quantity":"2"}]}'
~~~

When the schema requires integer and the server has no coercion policy, reject per the validation contract (e.g., 422) rather than accepting string "2".

### 26.3. Wrong Content-Type

~~~bash
curl -i -X POST \
  'https://api.example.test/v1/orders' \
  -H 'Authorization: Bearer <access-token>' \
  -H 'Idempotency-Key: test-wrong-media' \
  -H 'Content-Type: text/plain' \
  --data '{"externalOrderId":"P-44"}'
~~~

If the operation accepts only application/json, expect **415 Unsupported Media Type** per HTTP/contract rather than parsing text/plain as JSON.

### 26.4. A Schema-Aware Test Harness

~~~text
1. Parse OpenAPI 3.1 and resolve refs.
2. Select operation from method + path template.
3. Select request schema from requestBody content media type.
4. Validate input JSON instance using the right JSON Schema dialect.
5. Send request to provider and record HTTP status/headers/body.
6. Select response schema from status + Content-Type.
7. Validate response body, status, and required headers.
8. Check semantic invariants, permissions, and side effects.
~~~

Doing only step 4 is a **schema instance test**, not an HTTP contract test. Doing only step 5 misses response mismatches.

### 26.5. Sample Assertion Set

~~~text
response = sendValidCreateOrderRequest()

assert response.status == 201
assert mediaType(response.ContentType) == "application/json"
assert headerExists(response, "Location")
assert matchesSchema(response.json, OrderResponseSchema)
assert response.json.status == "CREATED" for this scenario
assert noSensitiveInternalProperties(response.json)
assert GET(response.Location, tenantA) can read new order
assert GET(response.Location, tenantB) cannot read new order
~~~

Assertions on **status=CREATED**, Location GET, and tenant isolation are semantic/security checks that JSON Schema alone cannot replace.

### 26.6. Avoid Hard-Coding Entire Dynamic Responses

An error body has a fresh requestId/timestamp each time. Byte-for-byte snapshots produce false failures. Prefer intentional schema + semantic assertions; snapshot only stable published parts.

## 27. Security and Test Data

### 27.1. Schema Pass Is Not Authorization Pass

A caller can send schema-valid JSON referencing **another tenant's orderId**. The server must still check tokens, scopes, tenant/resource ownership, and field permissions.

### 27.2. Mass Assignment

~~~json
{
  "externalOrderId":"P-42",
  "currency":"VND",
  "items":[{"sku":"sku_01","quantity":2}],
  "tenantId":"tenant-other",
  "approved":true
}
~~~

With CreateOrder schema **additionalProperties: false**, tests must verify unknown fields are rejected. Runtime also needs **DTO allowlists and authorization**, preventing callers from modifying server-managed fields even under permissive binding.

### 27.3. Open Response Schemas Can Miss Secret Leaks

~~~json
{
  "id":"ord_42",
  "externalOrderId":"P-42",
  "status":"CREATED",
  "currency":"VND",
  "items":[],
  "createdAt":"2026-11-27T10:15:30Z",
  "internalAccessToken":"<secret>"
}
~~~

If a response schema permits additional properties, this JSON **PASSES the schema** despite leaking unpublished sensitive data. Explicit response serializers/allowlists, security tests, and secret scanning are required. Use placeholders in examples—never put real tokens in fixtures.

### 27.4. Validation Failures Should Not Store Raw PII

When contract tests or runtime validators fail, logs might capture full payloads. Log only **operationId, schema path/keyword, status, requestId** and scrub/redact sensitive data. Use test tenants, synthetic data, and proper access controls.

### 27.5. Never Test Cross-Tenant Against Real Production Accounts

Run security negatives in authorized staging/lab environments with two test principals/tenants. The goal is verifying isolation, not accessing others' real data.

### 27.6. Schema Validation Does Not Replace Query Safety

A pattern-valid field can still be dangerous if concatenated directly into SQL, commands, or URLs. Use parameterized queries, output encoding, URL allowlists, and SSRF protections per threat model. Never treat schemas as the sole security barrier.


## 28. Reliability and Failure Handling Still Need Semantic Tests

### 28.1. Timeouts Do Not Prove a Request Did Not Commit

A POST can pass schema validation, commit successfully, and lose its response. The client sees a timeout yet **cannot conclude no order was created**. Contracts need Idempotency-Key and operation reconciliation.

~~~text
POST /v1/orders + Idempotency-Key=intent-42
  -> server commits ord_42
  -> 201 response lost on network
  -> client retries same key + same payload
  -> provider returns recorded outcome/state for intent
  -> does not create ord_43 merely due to retry
~~~

### 28.2. 429 and 503 Can Come from Different Layers

A gateway returns **429** for rate/quota, while the backend returns **503** for overload. If the contract publishes **Retry-After**, test the header (delta-seconds or HTTP-date) and SDK backoff/retry-budget behavior. A schema-valid error body does not prove safe retries.

### 28.3. Async 202 Requires Tracking Final Outcomes

A 202 response can match the JobAccepted schema while the job ultimately fails. Test GET status, terminal states, cancellation, error contracts, and job idempotency, not just the initial 202 response.

### 28.4. Optimistic Concurrency Cannot Be Ignored

A schema-valid PATCH with a **stale If-Match** must follow HTTP precondition semantics, typically **412 Precondition Failed**. The check must execute atomically at commit; JSON Schema cannot see races.

### 28.5. Verify Side Effects on Negative Requests

If a request with quantity=-3 returns 422 yet already called the Payment API to hold funds, the system violated admission/validation expectations. Tests must check the database, outbox, and downstream events, not just status.

### 28.6. Production Response Validation Needs a Performance Budget

Validating large response bodies or streams can increase p99 latency, memory, and CPU. Run full conformance in CI/staging; in production, use sampling, size limits, and structured telemetry while protecting PII and not relying solely on sampling.

## 29. Matrix of 70 Request/Response Contract Test Scenarios

This table covers **schema constraints, HTTP semantics, security, compatibility, and runtime behavior**. Do not expect a single JSON Schema validator to handle every item; test each item at its appropriate layer.

| # | Scenario | Expectation |
| --- | --- | --- |
| 1 | Syntactically invalid OpenAPI YAML | Parser rejects |
| 2 | YAML parses but violates OAS 3.1 | Specification validator fails |
| 3 | `$ref` points to nonexistent component | Reference resolution fails |
| 4 | Validator lacks 2020-12 union support | Tool/dialect incompatibility detected |
| 5 | Request JSON missing closing brace | 400 per syntax policy |
| 6 | Request JSON duplicate member names | Parser handles per safe/consistent policy |
| 7 | POST Content-Type text/plain | 415 per contract |
| 8 | POST Content-Type application/json; charset=utf-8 | Media type parsed properly |
| 9 | Missing mandatory Idempotency-Key header | Rejected per contract |
| 10 | Empty Idempotency-Key | minLength rejects |
| 11 | Idempotency-Key over 128 characters | maxLength rejects |
| 12 | Lowercase idempotency-key header name | Parsed case-insensitively |
| 13 | GET missing orderId path segment | Routing/validation per contract |
| 14 | Query pageSize=abc | Type conversion rejected |
| 15 | Query pageSize=0 | minimum rejects |
| 16 | Query pageSize=100 with max 100 | Boundary accepted |
| 17 | Query pageSize=101 | maximum rejects |
| 18 | Query list serialization wrong style/explode | Parsed/validated per contract |
| 19 | POST body is array instead of object | Schema rejects |
| 20 | Missing externalOrderId | required rejects |
| 21 | externalOrderId="" | minLength rejects |
| 22 | externalOrderId exceeds 100 code points | maxLength rejects |
| 23 | currency="EUR" | enum rejects |
| 24 | currency=null | type rejects |
| 25 | items absent | required rejects |
| 26 | items=null | type rejects |
| 27 | items=[] | minItems rejects |
| 28 | items has 100 elements | Boundary accepted |
| 29 | items has 101 elements | maxItems rejects |
| 30 | item missing sku | Nested required rejects |
| 31 | sku="" | Nested minLength rejects |
| 32 | quantity="2" | Type rejects, no silent coercion |
| 33 | quantity=2.5 | Integer type rejects |
| 34 | quantity=0 | minimum rejects |
| 35 | quantity=1000 | Boundary accepted |
| 36 | quantity=1001 | maximum rejects |
| 37 | Root has isAdmin=true | additionalProperties rejects |
| 38 | Nested item has extra internal field | Nested additionalProperties rejects |
| 39 | note absent | Optional accepted |
| 40 | note=null | Nullable accepted |
| 41 | note=123 | Type rejects |
| 42 | note longer than 500 code points | maxLength rejects |
| 43 | Vietnamese diacritics/emoji Unicode | Length validated accurately |
| 44 | Valid RFC 3339 date-time | Format passes with appropriate assertions |
| 45 | Nonsensical date-time | Rejected when format assertion enabled |
| 46 | oneOf instance matches zero branches | Rejected |
| 47 | oneOf instance matches two branches | Rejected |
| 48 | Caller sends server-managed id/status | Runtime disallows unauthorized changes |
| 49 | writeOnly secret echoed in response | Security test fails |
| 50 | Schema-valid request, missing token | 401 per contract |
| 51 | Schema-valid request, different tenant caller | 403/404, no data leaked |
| 52 | 201 body matches Order schema | Response schema passes |
| 53 | 201 missing required Location | Header contract fails |
| 54 | 201 has numeric orderId instead of string id | Response schema fails |
| 55 | 201 missing createdAt | Required response fails |
| 56 | 201 has string quantity | Nested response schema fails |
| 57 | 201 status="NEW" outside enum | Response schema fails |
| 58 | Order creation returns 200 instead of expected 201 | HTTP operation contract fails |
| 59 | 422 returns Content-Type text/html against contract | Error media type fails |
| 60 | HTTP 422 yet Problem.status=500 | Semantic consistency fails |
| 61 | Problem errors[0].path violates convention | Error contract fails |
| 62 | 204 carries JSON body | HTTP semantics fail |
| 63 | 304 carries JSON body | HTTP semantics fail |
| 64 | Async 202 response uses Job schema | Right status/schema selected |
| 65 | Gateway 429/503 differs from docs | Cross-layer conformance fails |
| 66 | POST retry after commit, response lost | No duplicate created, reconcilable |
| 67 | PATCH with stale If-Match | 412, no overwrite |
| 68 | Provider adds enum value; old closed-enum SDK | Compatibility test catches |
| 69 | Generated spec changes required request field | Caught by diff against published baseline |
| 70 | Response leaks raw secret in extra property | Security/allowlist test fails |

### 29.1. Grouping Test Ownership

**Schema/unit:** 19–47 and constraints under type/required/array/composition.

**HTTP/provider conformance:** 5–18, 52–65.

**Security/domain:** 48–51, 66–67, 70.

**Compatibility:** 68–69 and other changes in status/nullable/enum/pagination.

Groups overlap; classification organizes ownership and CI, not meaning a check runs only once.

### 29.2. Use a Single-Source Baseline Fixture

Create one valid CreateOrder JSON as baseline; each negative case mutates **one** primary constraint. This avoids requests broken in multiple ways where the server reports only one error, leaving tests inconclusive.

### 29.3. Verify Side Effects

When a request is rejected per contract, also verify **no new order, no payment charge, and no erroneous outbox event**. Asserting 422 alone is insufficient if business mutation occurred prior to validation.


## 30. Case Study: CI Is “Green” Yet Partners Still Cannot Parse Responses

**Context:** Orders API serves multiple partners. CI currently does only two things: verifies OpenAPI parses and calls POST once with valid JSON, asserting a 2xx status. After refactoring, the backend:

- Returns **quantity: "2"** instead of integer.
- Changes creation status from **201** to **200**.
- Drops required field **createdAt**.
- Gateway returns **HTML** on a 422 error instead of application/problem+json.
- Returns **internalRiskScore** and unpublished internal details.
- Partner's legacy SDK fails parsing the new schema, and its error handler crashes on HTML.

### 30.1. Why Did the Old Tests Miss This?

| Symptom | Gap |
| --- | --- |
| quantity as string | Did not validate nested item schema on responses |
| 200 instead of 201 | Checked only “2xx,” not exact operation response |
| Missing createdAt | Did not check required response members |
| 422 returns HTML | Did not check Content-Type and gateway-generated errors |
| internalRiskScore returned | No public serializer allowlist/security test |
| Old SDK fails to parse | Did not run consumer compatibility tests |
| Portal shows new schema while server is old | Spec/server artifacts not version-paired |

### 30.2. Redesigning the Test Suite

1. Establish the authoritative **published OpenAPI baseline**.
2. Test POST 201, **Location**, Content-Type, and Order schema.
3. Validate nested items, status enum, createdAt, and optional/null semantics.
4. Test 400/415/422 and Problem Details through both gateway and backend.
5. Use a response DTO allowlist to avoid exposing internal fields.
6. Test authorization/tenant isolation separately from schema.
7. Run consumer verification against supported SDK versions.
8. Diff spec/code changes against the public baseline before merge.
9. Pair spec/docs/SDK to the exact server version.
10. Emit telemetry for mismatches without logging raw PII.

### 30.3. A Deeper Test Example

~~~text
Given: valid tenant A credential + valid CreateOrder

When: POST /v1/orders

Then:
  HTTP status == 201
  Content-Type == application/json (equivalent media type)
  Location header exists
  JSON body matches OrderResponse schema
  id is a nonempty string
  createdAt format is checked by configured assertion
  status == CREATED for this creation scenario
  internalRiskScore is absent
  GET Location from tenant A can read new resource
  tenant B cannot read it
~~~

Here **status == CREATED**, Location GET, committed resource, and tenant B denial are **semantic/security assertions**, not conclusions from JSON Schema alone.

### 30.4. Discussion Questions

1. Why does successful YAML/OpenAPI parsing not guarantee runtime correctness?
2. Can a schema-valid JSON body excuse a wrong HTTP status?
3. When 201 omits Location while the header is declared required, what must the test conclude?
4. Why can an open response schema miss a data leak?
5. Who governs gateway-generated errors if Problem Details is promised?
6. If a provider auto-generates OpenAPI from broken code, what extra checks prevent breaking consumers?
7. What is the benefit of starting with one valid fixture and mutating one field per test?
8. Why verify business side effects of rejected requests?
9. How do you avoid logging tokens/PII in contract-test failure logs?
10. When do you need separate provider, consumer, integration, and load tests?

**Hints:** (1) It checks only the document. (2) No. (3) Contract fail. (4) Unknown response members are allowed through. (5) API platform/provider teams coordinating ownership. (6) Public baseline diff and consumer verification. (7) Isolates error causes. (8) Mutations might commit before rejection. (9) Scrub/structured logs. (10) Based on each distinct goal; they do not replace each other.

## 31. Checklist Before Declaring an API Contract-Compliant

1. **Operation:** Selected the exact method, path template, and request/response contract?
2. **Document:** Valid OpenAPI 3.1 with clean `$ref` resolution?
3. **Dialect:** JSON Schema validator supports the exact Draft 2020-12/OAS dialect?
4. **Transport:** Checked HTTP syntax, body size, and parser errors?
5. **Media type:** Request Content-Type matches operation requestBody?
6. **Parameters:** Path/query/header/cookie parsed per style/explode?
7. **Missing/null:** Required distinguished from optional, null, empty string, empty array, false, and 0?
8. **Types:** JSON strings not silently coerced into integers outside contract?
9. **Object fields:** Consistent additionalProperties/unknown-field policy?
10. **Nested:** Array items, subobjects, referenced schemas deeply validated?
11. **Boundaries:** minimum/maximum/minLength/maxLength/minItems/maxItems have boundary tests?
12. **Composition:** oneOf/anyOf/allOf/discriminator follow exact semantics?
13. **Format:** RFC 3339, email/uri/uuid validators configured for format assertion and tested?
14. **Precision:** int64/decimal/Unicode/timezones preserve meaning across platforms?
15. **Direction:** readOnly/writeOnly and response requiredness accurate?
16. **Authentication:** Tokens/credentials verified, not merely header presence?
17. **Authorization:** Tenant/resource/field permissions checked independently of schema?
18. **Admission:** Rejected inputs cause no out-of-contract side effects?
19. **HTTP status:** Response schema selected by exact operation status?
20. **Headers:** Location, ETag, Retry-After, and required headers accurate?
21. **Content-Type:** Response body matches declared media type?
22. **Body:** Requests/responses validated against direction-appropriate schemas?
23. **No body:** 204/304/HEAD never treated as empty JSON objects?
24. **Errors:** Stable Problem Details/status/code/path and error recovery?
25. **Gateway:** Proxy/gateway errors obey contract or published fallbacks?
26. **Security:** No secret/PII/stack trace leaks via responses or logs?
27. **Idempotency:** Retries with same intent after timeout create no duplicates?
28. **Concurrency:** If-Match/version conflicts handled atomically?
29. **Async:** 202/job status/error states tested end-to-end?
30. **Compatibility:** Diffed against published baseline, not just current generated spec?
31. **Consumers:** Supported SDK/client versions have verification tests?
32. **Coverage:** Includes positive, negative, boundary, malformed payload, errors, and auth cases?
33. **CI:** Spec lint, examples, conformance, compatibility, and security gates run?
34. **Telemetry:** Mismatches log requestId/schema path without logging raw data?
35. **Release:** Spec/docs/SDK paired to exact serving backend version?

## 32. Key Takeaways and Reference Standards

- **Request schema validation** checks client-sent data after parsing: types, required, enums, constraints, nested values, and media-type/parameter semantics. It **does not replace authentication, authorization, or business invariants**.
- **Response schema validation** must check the body together with **method, path, status, Content-Type, and headers**. A JSON Schema-valid body with the wrong status can still violate the contract.
- **OpenAPI 3.1** and **JSON Schema Draft 2020-12** require dialect-aware tooling; **format** is not asserted by default, and readOnly/writeOnly require request/response context.
- **Missing, null, empty, zero, and false** are distinct. String vs. integer, large int64, decimal money, Unicode, and timezones are common backend-to-SDK mismatch sources.
- **additionalProperties** and schema composition must align with compatibility policy. Open response schemas allow extensibility yet **do not protect against secret leaks**.
- **204/304/HEAD** carry no body content; **202** may use a Job schema; **201** may be contracted to return Location/Order body.
- **RFC 9457 Problem Details** structures error responses, yet extensions like code/errors must be published explicitly; test gateway-generated errors too.
- **Provider conformance**, **consumer verification**, and **breaking-change diffs against the published baseline** protect client promises as specs and code evolve.
- **Schema PASS does not mean business PASS**: tests are still needed for tenant isolation, retry/idempotency, concurrency, side effects, and reliability.
- **Deep contract tests** exercise each keyword, boundary, status, and client version; never equate 100% schema coverage with full behavioral verification.
- **Contract-compliant releases** require versioned specs, docs, SDKs, servers, and CI gates with clear owners.

**Reference Standards:**

- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0)
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12)
- [RFC 8259 — JSON Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396)
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902)

A reliable integration API does more than **accept valid JSON and return valid JSON**. It must **accept or reject the right requests, return the right responses for every HTTP outcome, protect data and business logic**, and keep those promises as the provider upgrades while consumers remain on multiple versions.
