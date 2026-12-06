# Schemas for Objects, Arrays, Enums, Null, and Required Fields

## 1. Objective and Scenario

In the **INTEGRATION_API_REST** module, designing a REST API does not stop at resources, URIs, HTTP methods, and status codes. Clients also need to know **how the body is structured, which fields are required, what value types are allowed, when null may be sent, and whether older versions keep working when the schema changes**. The **OpenAPI Contracts** chapter expresses these details as contracts that can be read, used to generate SDKs, and tested.

This lesson uses **OpenAPI 3.1** (Schema Object based on JSON Schema 2020-12) to design:

- **object:** properties, nested objects, and policies for unexpected fields;
- **array:** item types, element counts, and uniqueness;
- **enum:** accepted value sets and risks of extending enums;
- **null:** a distinct JSON value, different from absence;
- **required:** requiring a field name to be present, **not synonymous** with a non-null value.

Running scenario: endpoint **POST /api/v1/orders** accepts a customer ID, order line items, priority, and a delivery note. The server generates the ID, status, and creation timestamp; clients must not set server-owned fields.

**After this lesson**, you can write complete OpenAPI 3.1 schemas, map them to Java/Spring/Bean Validation DTOs, distinguish nullable/optional/missing, prevent mass assignment, and test contracts for both requests and responses.

## 2. OpenAPI 3.1 Does Not Use `nullable` Like OpenAPI 3.0

OpenAPI describes **paths, operations, security, requestBody, responses**, and data schemas. In **3.1**, the Schema Object is grounded in **JSON Schema Draft 2020-12**.

| Topic | OpenAPI 3.0 | OpenAPI 3.1 |
| --- | --- | --- |
| String allowing null | **type: string** with **nullable: true** | **type: [string, 'null']** |
| JSON Schema | Custom variant/subset | Compatible with JSON Schema 2020-12 plus OAS extensions |
| Type unions | Commonly uses `oneOf`/`anyOf` | Can use **type** as an array |
| Schema references | **$ref** | **$ref**, requires understanding 3.1 sibling rules |
| Tooling | Many legacy tools support it | Must verify generator and validator versions |

3.1 syntax:

~~~yaml
type: [string, 'null']
maxLength: 500
~~~

3.0 syntax:

~~~yaml
type: string
nullable: true
maxLength: 500
~~~

**Do not copy `nullable: true` into a 3.1 document and expect validators to accept null.** Check the OpenAPI version before interpreting keywords.

One more point: **format: uuid**, **format: email**, **format: date-time** document formats, but whether a validator enforces format checks depends on the library/configuration. OpenAPI schemas **do not replace server-side input validation**.

## 3. Object: `properties`, `required`, and `additionalProperties`

JSON object:

~~~json
{
  "customerId": "11111111-1111-4111-8111-111111111111",
  "priority": "NORMAL",
  "deliveryNote": "Evening delivery"
}
~~~

Schema:

~~~yaml
type: object
required: [customerId]
additionalProperties: false
properties:
  customerId:
    type: string
    format: uuid
  priority:
    type: string
    enum: [NORMAL, EXPRESS]
  deliveryNote:
    type: string
    maxLength: 500
~~~

- **type: object** requires the value at this level to be an object.
- **properties** describes recognized fields, but **does not automatically make them required**.
- **required** sits on the **parent object schema**, listing field names that must appear in the object.
- **additionalProperties: false** rejects fields outside the declared list (in this simple schema context); by default JSON Schema does not forbid extra fields unless restricted.
- Omitting **deliveryNote** is valid. However, **deliveryNote: null** is invalid for **type: string**.

### 3.1. Nested Objects

~~~yaml
type: object
required: [recipient]
properties:
  recipient:
    type: object
    required: [name, countryCode]
    properties:
      name:
        type: string
        minLength: 1
      countryCode:
        type: string
        pattern: '^[A-Z]{2}$'
      addressLine2:
        type: string
    additionalProperties: false
~~~

The outer schema requires **recipient**; the **inner** schema requires **name, countryCode**. Do not put `name` into the outer object's `required` list because `required` only applies to direct properties at that level.

### 3.2. Map-Shaped Objects

When clients are allowed to supply arbitrary keys, apply a schema to **additionalProperties**:

~~~yaml
type: object
maxProperties: 10
additionalProperties:
  type: string
  maxLength: 80
~~~

For example, **{"channel":"web","campaign":"spring"}** is valid. However, arbitrary keys can be abused to store sensitive data or create oversized payloads; enforce key/value limits, quotas, and data policies.

If an application needs a **closed request model**, `additionalProperties: false` helps catch misspelled fields. However, turning an API that previously allowed extension fields into a closed schema can be a breaking change.

## 4. `required` Does Not Mean Non-Null; Optional Does Not Mean Nullable

Distinguish these three bodies:

~~~json
{}
~~~

~~~json
{"deliveryNote":null}
~~~

~~~json
{"deliveryNote":""}
~~~

Respectively: **field absent**, field present with **value null**, and field present with **empty string**. These are three states that business logic can interpret differently.

| Field Schema | Key Absent | `null` | Empty String | Valid String |
| --- | --- | --- | --- | --- |
| optional, **type: string** | Yes | No | Yes if no `minLength` | Yes |
| required, **type: string** | No | No | Yes if no `minLength` | Yes |
| optional, **type: [string, 'null']** | Yes | Yes | Yes if no `minLength` | Yes |
| required, **type: [string, 'null']** | No | Yes | Yes if no `minLength` | Yes |

Example of a field **required to be present yet allowed to be null**:

~~~yaml
type: object
required: [approvedAt]
properties:
  approvedAt:
    type: [string, 'null']
    format: date-time
~~~

If `approvedAt` does not exist yet, the client **must still send** **approvedAt: null**. Omitting the key altogether fails the schema.

Conversely, a field **that may be omitted, but when sent cannot be null**:

~~~yaml
type: object
properties:
  nickname:
    type: string
    minLength: 1
~~~

### 4.1. `default` Does Not Automatically Patch JSON Requests

~~~yaml
priority:
  type: string
  enum: [NORMAL, EXPRESS]
  default: NORMAL
~~~

**default** in JSON Schema is informational for tools/readers and **does not force a validator to inject a field** into JSON. If the server actually applies `NORMAL` when `priority` is absent, implement and test that behavior. Never let YAML declare a default while the backend handles null and missing fields inconsistently.

### 4.2. Null Values Must Have Domain Meaning

Null can mean **not yet approved**, **not applicable**, or **explicitly cleared**. When null and missing do not need to be distinguished in responses, pick a consistent serializer rule. In PATCH, distinguish them per **media type** because null can be an explicit mutation instruction.

## 5. Array: `items`, `minItems`/`maxItems`, and Element Constraints

An order has multiple line items:

~~~json
{"items":[{"sku":"SKU-001","quantity":2},{"sku":"SKU-002","quantity":1}]}
~~~

Schema:

~~~yaml
type: object
required: [items]
properties:
  items:
    type: array
    minItems: 1
    maxItems: 100
    items:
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
          maximum: 999
~~~

- **required: [items]** forces the `items` key to be present.
- **type: array** requires the value to be an array, not an object or null.
- **minItems: 1** forbids an empty array; `required` alone still allows **[]**.
- **items** is the schema applied to **each element**.
- **required: [sku, quantity]** applies to **each line-item object**.
- **maxItems: 100** bounds processing cost; request body size and quotas must still be controlled separately.

| Value of `items` | Result |
| --- | --- |
| Absent | Invalid (`required`) |
| `null` | Invalid (not an array) |
| `[]` | Invalid (`minItems`) |
| `[null]` | Invalid (item must be an object) |
| `[{}]` | Invalid (missing `sku` and `quantity`) |
| `[{"sku":"A","quantity":1}]` | Valid |
| 101 elements | Invalid (`maxItems`) |

### 5.1. `uniqueItems` and Its Limits

~~~yaml
type: array
uniqueItems: true
items:
  type: string
~~~

**uniqueItems: true** rejects duplicate JSON elements under JSON Schema equality. For an array of objects, two lines with the same SKU but different quantities are **two distinct objects**; `uniqueItems` does not enforce "SKUs must not repeat". Enforce that rule in the service or choose an appropriate data model.

JSON Schema 2020-12 also offers **prefixItems** for tuples, though homogeneous line-item lists should use **items**. On large arrays, uniqueness checks have a cost; always choose a sensible `maxItems`.

## 6. Enum: Types, Null, and Evolution

~~~yaml
priority:
  type: string
  enum: [NORMAL, EXPRESS]

status:
  type: string
  enum: [DRAFT, CONFIRMED, CANCELLED]
~~~

**Enums are case-sensitive and type-sensitive.** `NORMAL` does not equal `normal`, and integer `1` does not equal string `"1"`.

To allow an enum **to accept null**:

~~~yaml
type: [string, 'null']
enum: [NORMAL, EXPRESS, null]
~~~

Writing **type: [string, 'null']** while keeping **enum: [NORMAL, EXPRESS]** still **rejects null**, because a value must satisfy **both `type` and `enum`**.

Java:

~~~java
public enum Priority {
    NORMAL, EXPRESS
}
~~~

If the server adds **OVERNIGHT** to a response, a Java client generated with a closed enum may **fail deserialization**. Therefore, "adding an enum value" is not automatically compatible with all SDKs. Document extensibility, design an `UNKNOWN` fallback where tooling supports it, or manage via versioning/migration.

## 7. `$ref`, `allOf`, `oneOf`, and `anyOf` for Reuse

To reuse a schema:

~~~yaml
items:
  type: array
  items:
    $ref: '#/components/schemas/OrderLine'
~~~

| Keyword | Condition |
| --- | --- |
| **$ref** | References another schema definition |
| **allOf** | Data satisfies **all** subschemas |
| **anyOf** | Data satisfies **at least one** subschema |
| **oneOf** | Data satisfies **exactly one** subschema |

Example with two delivery methods:

~~~yaml
oneOf:
  - type: object
    required: [method, address]
    properties:
      method:
        const: DELIVERY
      address:
        type: string
        minLength: 1
    additionalProperties: false
  - type: object
    required: [method, storeId]
    properties:
      method:
        const: PICKUP
      storeId:
        type: string
        minLength: 1
    additionalProperties: false
~~~

Here `const` keeps the two branches mutually exclusive. If a value satisfies both branches, **oneOf fails**, whereas **anyOf** only requires at least one branch. Never use `oneOf` as a prettier way to write `anyOf`.

With `allOf` and `additionalProperties: false`, "closing" objects inside each branch can accidentally forbid fields from another branch. JSON Schema 2020-12 provides **unevaluatedProperties**, though tooling support must be checked; for simple DTOs, prefer clear schemas with minimal composition.

## 8. Requests and Responses Need Distinct Field Ownership

A **create request** should not let clients set `id`, `status`, `totalPrice`, or `createdAt` when the server manages those values.

| Field | `CreateOrderRequest` | `OrderResponse` |
| --- | --- | --- |
| `customerId` | Required | Optional, depending on contract |
| `items` | Required, non-empty | Required |
| `priority` | Optional, server default | Required |
| `deliveryNote` | Optional + nullable | Nullable |
| `id` | Disallowed in input | Required |
| `status` | Disallowed in input | Required |
| `createdAt` | Disallowed in input | Required |

Using separate **CreateOrderRequest** and **OrderResponse** schemas is usually clearer and safer. OpenAPI also offers **readOnly** and **writeOnly** to indicate directional semantics across request/response:

~~~yaml
id:
  type: string
  format: uuid
  readOnly: true
secret:
  type: string
  writeOnly: true
~~~

These flags **do not automatically prevent mass assignment** in controllers or stop serializers from logging secrets. Enforce controls with separate DTOs, service authorization, and response mapping.

## 9. Complete OpenAPI 3.1 Example for an Order Creation API

~~~yaml
openapi: 3.1.0
info:
  title: Order API
  version: 1.0.0
paths:
  /api/v1/orders:
    post:
      operationId: createOrder
      summary: Create an order
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
            example:
              customerId: "11111111-1111-4111-8111-111111111111"
              items:
                - sku: SKU-001
                  quantity: 2
              priority: NORMAL
              deliveryNote: null
      responses:
        '201':
          description: Order created
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderResponse'
        '400':
          description: Invalid request
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '401':
          description: Missing or invalid authentication
        '403':
          description: Forbidden
        '409':
          description: Business conflict
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    CreateOrderRequest:
      type: object
      required: [customerId, items]
      additionalProperties: false
      properties:
        customerId:
          type: string
          format: uuid
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            $ref: '#/components/schemas/OrderLine'
        priority:
          $ref: '#/components/schemas/Priority'
        deliveryNote:
          type: [string, 'null']
          maxLength: 500
    OrderLine:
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
          maximum: 999
    Priority:
      type: string
      enum: [NORMAL, EXPRESS]
      default: NORMAL
    OrderResponse:
      type: object
      required: [id, status, items, priority, createdAt]
      properties:
        id:
          type: string
          format: uuid
        status:
          type: string
          enum: [DRAFT, CONFIRMED, CANCELLED]
        items:
          type: array
          items:
            $ref: '#/components/schemas/OrderLine'
        priority:
          $ref: '#/components/schemas/Priority'
        deliveryNote:
          type: [string, 'null']
        createdAt:
          type: string
          format: date-time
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
        detail:
          type: string
        code:
          type: string
        violations:
          type: array
          items:
            type: object
            required: [field, message]
            properties:
              field:
                type: string
              message:
                type: string
~~~

**Reading the contract:** `CreateOrderRequest` requires `customerId` and `items`; `priority` has a documented default; `deliveryNote` may be omitted or sent as null; the response includes server-generated `id`/`status`/`createdAt`. **additionalProperties: false** blocks clients from sending server-managed fields like `id` on create, provided runtime also enforces the policy.

### 9.1. Corresponding HTTP Example

~~~http
POST /api/v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "customerId": "11111111-1111-4111-8111-111111111111",
  "items": [{"sku":"SKU-001","quantity":2}],
  "deliveryNote": null
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /api/v1/orders/22222222-2222-4222-8222-222222222222
Content-Type: application/json

{
  "id": "22222222-2222-4222-8222-222222222222",
  "status": "DRAFT",
  "items": [{"sku":"SKU-001","quantity":2}],
  "priority": "NORMAL",
  "deliveryNote": null,
  "createdAt": "2026-11-18T10:20:00Z"
}
~~~

The server **must apply `NORMAL` in code**; JSON Schema does not fill in the field automatically. The sample response omits `customerId` because `OrderResponse` in the example does not include that field.

## 10. Java/Spring: Validating at Deserialization and Bean Validation Time

Example using Java 17+, Spring Boot 3 / Spring Web, and Jakarta Bean Validation:

~~~java
public enum Priority {
    NORMAL, EXPRESS
}

public record OrderLineRequest(
        @NotBlank @Size(max = 64) String sku,
        @NotNull @Min(1) @Max(999) Integer quantity
) {}

public record CreateOrderRequest(
        @NotNull UUID customerId,
        @NotEmpty @Size(max = 100)
        List<@NotNull @Valid OrderLineRequest> items,
        @JsonSetter(nulls = Nulls.FAIL) Priority priority,
        @Size(max = 500) String deliveryNote
) {}
~~~

- **@NotNull** requires a non-null value after Jackson binding.
- **@NotEmpty** forbids null/empty arrays; corresponds to `required` + `minItems`.
- **@NotNull** on each element forbids **items: [null]**; **@Valid** validates each nested line item's properties.
- Using **Integer** instead of `int` makes missing/null checks explicit; `@Min` forbids 0.
- **@Size** allows null, while checking length when a string is present.
- **@JsonSetter(nulls = Nulls.FAIL)** illustrates instructing Jackson to reject **priority: null** while still allowing the key to be omitted; test this behavior with your actual `ObjectMapper`/library version.
- **A Java `String` being null does not distinguish missing from explicit `null`** after standard binding. For **deliveryNote**, both are allowed; if business logic must distinguish them, use a tri-state representation.
- Invalid enum names typically raise deserialization errors, which should map to an appropriate HTTP 400 response.

Illustrative controller:

~~~java
@RestController
@RequestMapping("/api/v1/orders")
public class OrderController {
    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest body,
            Authentication authentication) {

        Priority priority = body.priority() == null
                ? Priority.NORMAL
                : body.priority();

        OrderResponse created = service.createAuthorized(
                authentication, body, priority);

        return ResponseEntity
                .created(URI.create("/api/v1/orders/" + created.id()))
                .body(created);
    }
}
~~~

**This is pedagogical code**, requiring imports, response DTO, service, security, and exception handlers to run as an application. The service must verify that `customerId` is within the caller's permitted scope, SKUs exist, and prices and inventory are valid. A properly formatted UUID **does not prove** the caller is authorized for that customer.

### 10.1. Contract and Runtime Must Be Cross-Checked

Jackson may ignore unknown fields depending on configuration. If OpenAPI specifies **additionalProperties: false** while `ObjectMapper` ignores unknown properties, the implementation does not enforce the strict contract. Choose appropriate `ObjectMapper`/DTO configuration or run JSON Schema validation before binding when needed.

Code-first tools can generate OpenAPI from DTOs, yet not every annotation produces what you expect: optional/nullable, defaults, unknown fields, and `readOnly` must be verified in the exported spec. **Never treat annotations as proof that runtime and spec match.**

## 11. Missing vs. Null in PUT/PATCH: Bugs That Corrupt Data

**PUT** expresses creating or replacing resource state per contract. If a required field is omitted, the server must treat it as an invalid request rather than silently keeping the old value as in PATCH.

**PATCH** must use a media type that defines its semantics:

- **application/merge-patch+json (RFC 7396):** an **absent** field leaves the target untouched; a field **with `null`** **removes the member** from the target object.
- **application/json-patch+json (RFC 6902):** the request is an array of `add`/`remove`/`replace` operations; `null` can be a `replace` value, while `remove` explicitly deletes.

~~~http
PATCH /api/v1/orders/22222222-2222-4222-8222-222222222222 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-v5"

{"deliveryNote": null}
~~~

With JSON Merge Patch, the request above means **remove the `deliveryNote` property**, not simply assign a Java null string under DTO logic.

If the server needs to distinguish three states (**absent / explicit null / non-null**), use **JsonNode**, a wrapper indicating field presence, or a tri-state solution (such as `JsonNullable` where appropriate). Do not expect a plain nullable Java `String` to retain this distinction. PATCH should include **If-Match** when lost updates must be prevented.

## 12. Security and API Errors: Schemas Do Not Grant Permissions

A request can satisfy the entire JSON Schema and still be rejected by security or business rules.

| Risk | Mitigation |
| --- | --- |
| Mass assignment: sending `id`/`tenantId`/`role`/`totalPrice` | Request DTOs accept only allowed fields; server generates server-managed fields |
| IDOR/BOLA: `customerId` from another tenant | Check permissions and tenant in service/query |
| Private data leaked via returned fields | Response DTOs and field-level authorization |
| Oversized requests or huge arrays | `maxItems`/`maxLength`, max body size, quotas, timeouts |
| Invalid business values | Validation after deserialization plus domain validation |
| Information disclosure via errors | Safe Problem Details; never return SQL/stack traces/rejected secrets |
| Wrong null/unknown field handling | Contract tests with the real `ObjectMapper` configuration |

Example validation error response per **RFC 9457**:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Request validation failed",
  "status": 400,
  "detail": "One or more input fields are invalid.",
  "code": "VALIDATION_FAILED",
  "violations": [
    {"field":"items[0].quantity","message":"Must be between 1 and 999"}
  ]
}
~~~

Some APIs choose **422 Unprocessable Content** for semantic validation; this example uses 400. **Consistency matters** for status, error code, and error structure. Use **401** for invalid/missing authentication, **403/404** for authorization and visibility policy, and **409** for business conflicts; never force every error into 400.

## 13. Schema Evolution and Backward Compatibility

| Change | Risk |
| --- | --- |
| Adding a required request field | Breaking: old clients do not send it |
| Optional → required | Breaking |
| Request nullable → non-null | Old clients sending null may fail |
| Response non-null → nullable | Old clients may encounter unexpected null |
| Adding an enum value in response | Closed-enum SDKs may fail to parse |
| Changing integer to string | Breaking for serializers and validators |
| Adding an optional field to response | Usually safe for lenient clients, uncertain for strict parsers |
| Enabling `additionalProperties: false` after allowing extensions | May reject legacy requests |
| Lowering `maxItems`/`maxLength` | Previously valid requests become errors |

**Request and response directions are asymmetric.** Allowing an additional optional input on the server carries lower risk; returning a new enum value from the server can break generated SDKs.

When making changes, run **OpenAPI diff**, test with actual SDKs, check legacy clients, canary-deploy, and monitor schema-related 400/422 rates. Never release solely because YAML looks compatible.

## 14. Testing: JSON Schema and Java/Spring Runtime

| ID | Request or Scenario | Expectation |
| --- | --- | --- |
| S01 | Valid body, `priority` omitted | 201 and server applies `NORMAL` |
| S02 | Missing `customerId` | 400 |
| S03 | `customerId=null` or invalid UUID | 400 |
| S04 | Missing `items` | 400 |
| S05 | `items=[]` | 400 due to `minItems` |
| S06 | `items=[null]` | 400 due to item type |
| S07 | `quantity=0` or `1000` | 400 |
| S08 | `sku=""` or over 64 chars | 400 |
| S09 | `priority=normal` or `UNKNOWN` | 400 |
| S10 | `deliveryNote` omitted | Valid |
| S11 | `deliveryNote=null` | Valid |
| S12 | `deliveryNote=7` | 400 |
| S13 | Unknown top-level property | 400 under strict contract |
| S14 | 101 items | 400 without excessive processing |
| S15 | `customerId` belongs to another tenant | 403/404, no order created |
| S16 | 201 response | Validate `OrderResponse` and `Location` |
| S17 | JSON Merge Patch null vs. missing | Different semantics |
| S18 | SDK codegen | Enums/nulls/defaults compatible |

**MockMvc** sample:

~~~java
@Test
void rejectEmptyItems() throws Exception {
    mvc.perform(post("/api/v1/orders")
            .header("Authorization", "Bearer " + validTestToken)
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "customerId": "11111111-1111-4111-8111-111111111111",
                  "items": []
                }
                """))
        .andExpect(status().isBadRequest())
        .andExpect(content().contentTypeCompatibleWith(
                MediaType.parseMediaType("application/problem+json")))
        .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"));
}
~~~

This snippet needs fixtures, security, controller advice, and a full test suite. **Mocking a service to return canned errors** does not prove Bean Validation and Jackson actually enforce constraints. Combine:

- **Schema validation:** do JSON requests/responses conform structurally?
- **Integration tests:** do Jackson binding, Bean Validation, defaults, and unknown-field behavior work?
- **Authorization tests:** are schema-valid payloads without permissions rejected?
- **Contract tests:** do legacy SDKs parse live responses? If code-first, diff the exported spec against the baseline.

## 15. Practice Exercise: Course Enrollment API

**Context:** **POST /api/v1/enrollments** accepts **studentId**, an array of **courses**, enum **plan** (`BASIC`/`PRO`), and nullable **referralCode**. The response adds **enrollmentId**, **state** (`PENDING`/`ACTIVE`/`CANCELLED`), and **createdAt**. Up to eight courses per request; each course has `code` and `quantity` from 1 to 3. If `plan` is omitted, the server defaults to `BASIC`.

**Requirements (100 points):**

1. **Schema – 40 points:** write OpenAPI 3.1 object/array/enum/null/required schemas and item limits; separate request and response; prevent clients from sending `enrollmentId`/`state`.
2. **Java/Spring – 25 points:** design DTO records and Bean Validation, POST returning `201/Location`; enforce `BASIC` default; explain null vs. missing.
3. **Security and compatibility – 15 points:** verify `studentId` belongs to the caller's scope; analyze adding `plan=ENTERPRISE` or making `referralCode` required.
4. **Testing – 20 points:** at least eight test cases covering missing `studentId`, empty array, more than eight courses, `quantity=0`, unknown `plan`, null `referralCode`, extra field, cross-tenant access, and 201 response.

**Abbreviated schema solution:**

~~~yaml
EnrollmentRequest:
  type: object
  required: [studentId, courses]
  additionalProperties: false
  properties:
    studentId:
      type: string
      format: uuid
    courses:
      type: array
      minItems: 1
      maxItems: 8
      items:
        type: object
        required: [code, quantity]
        additionalProperties: false
        properties:
          code:
            type: string
            minLength: 1
          quantity:
            type: integer
            minimum: 1
            maximum: 3
    plan:
      type: string
      enum: [BASIC, PRO]
      default: BASIC
    referralCode:
      type: [string, 'null']
~~~

The real server must apply the default, check authorization, and generate `state` and `id` exclusively. A complete answer must explain **why `required` differs from non-null and optional differs from nullable**, rather than just writing syntactically valid YAML.

## 16. Checklist and References

- [ ] I distinguish null syntax between OAS **3.1** and **3.0**.
- [ ] I place **required** on the parent object schema, not inside **properties**.
- [ ] I distinguish missing, null, empty string, and `default`.
- [ ] I use **items**, `minItems`/`maxItems`, and appropriate array bounds.
- [ ] I know `enum` works alongside `type`; null is only valid if `enum` allows it too.
- [ ] I understand `$ref`, `allOf`, `oneOf`, `anyOf`, and schema-composition pitfalls.
- [ ] I prevent clients from writing server-managed fields.
- [ ] Java/Spring/Bean Validation/Jackson are tested against the schema.
- [ ] I know PATCH Merge Patch `null` removes a member.
- [ ] I enforce tenant/authorization checks outside JSON Schema.
- [ ] I have schema diffs, contract tests, SDK tests, and a migration plan.

**Takeaway:** A schema does not merely answer **"what type is this field?"**—it defines **"must the field appear, can it be null, what bounds apply, and what is the client permitted to control?"**. OpenAPI is only trustworthy when implemented and tested consistently across **HTTP, Java/Spring, authorization, and SDKs**.

### Standards & References

- **OpenAPI Specification 3.1:** Schema Object, Request Body, Responses, and Security.
- **JSON Schema Draft 2020-12:** object, array, enum, type, required, and validation.
- **RFC 7396 – JSON Merge Patch:** absent vs. null in PATCH.
- **RFC 6902 – JSON Patch:** add/remove/replace.
- **RFC 9457 – Problem Details for HTTP APIs:** API error payloads.
- **Spring Web, Jackson, Jakarta Bean Validation:** runtime binding and validation.
