# `allOf`, `oneOf`, `anyOf`, `discriminator`, and Code Generator Limitations

## 1. Problem: One API, Multiple Payload Shapes

Suppose a sales API accepts fulfillment requests in two ways: customer pickup at a store (`PICKUP`) or delivery to an address (`SHIP`). Both serve the same business operation, yet `PICKUP` requires `storeId` while `SHIP` requires `addressId`. If you merely describe a single object with all properties optional, a client could send `{"kind":"SHIP","storeId":"store-7"}` and assume it is valid even though the address is missing.

OpenAPI describes these data shapes using `allOf`, `oneOf`, `anyOf`, and `discriminator`. They have distinct **data validation** semantics. How a generator turns a schema into Java classes, TypeScript unions, or server stubs **does not always preserve** those exact semantics.

This lesson belongs to the **OpenAPI Contracts** chapter in the `INTEGRATION_API_REST` module. Its content connects resource design, URIs, HTTP methods, and status codes with data contracts, Java/Spring, security, testing, and SDK compatibility. The main examples use **OpenAPI 3.0.3**; differences with 3.1 are noted separately.

After this lesson, you will be able to:

1. Distinguish **satisfy all**, **satisfy exactly one**, and **satisfy at least one** schema conditions.
2. Design tagged unions with `kind`, mutually exclusive subtypes, and explicit mappings.
3. Distinguish **schema validation**, **JSON deserialization**, and **business validation**.
4. Spot common code generator bugs with polymorphism, inheritance, null, and unknown properties.
5. Test contracts against real JSON, verify Spring/Jackson, check access permissions, and assess compatibility when adding variants.

## 2. Exact Semantics of the Three Keywords

Treat each schema as the **set of accepted JSON instances**. Combination results are determined by logical conditions, not by programming-language inheritance rules.

| Keyword | Condition | Interpretation | Typical Use Case |
| --- | --- | --- | --- |
| `allOf: [A, B]` | Must be valid against **both A and B** | Intersection of sets | Combining shared and specific constraints |
| `oneOf: [A, B]` | Must be valid against **exactly one** | Strictly one branch | Mutually exclusive variants |
| `anyOf: [A, B]` | Must be valid against **at least one** | One or more branches | Criteria that may appear together |

| Matches A? | Matches B? | `allOf` | `oneOf` | `anyOf` |
| --- | --- | --- | --- | --- |
| No | No | Invalid | Invalid | Invalid |
| Yes | No | Invalid | Valid | Valid |
| No | Yes | Invalid | Valid | Valid |
| Yes | Yes | Valid | **Invalid** | Valid |

A `oneOf` with three branches requires **exactly one of the three**, not "at most one". If two branches match simultaneously, the payload is **invalid** even if both could parse into a Java object. `discriminator` helps select a subtype, yet **cannot fix** loose logical constraints.

## 3. `allOf`: Combining Constraints, Not Automatic `extends`

A shared schema requires `kind`, and `PickupChoice` also needs `storeId`:

```yaml
components:
  schemas:
    FulfillmentBase:
      type: object
      required: [kind]
      properties:
        kind: { type: string }

    PickupChoice:
      allOf:
        - $ref: '#/components/schemas/FulfillmentBase'
        - type: object
          required: [storeId]
          properties:
            kind: { type: string, enum: [PICKUP] }
            storeId: { type: string, minLength: 1 }
```

The instance `{"kind":"PICKUP","storeId":"store-7"}` must satisfy both the base schema and the specific schema. `required` rules in both places **apply together**. `enum: [PICKUP]` is only satisfied when `kind` is literally `PICKUP`.

**`allOf` does not automatically merge JSON** and does not require a generator to emit `class PickupChoice extends FulfillmentBase`. A generator may choose inheritance, interfaces, flattened models, or composition. That is a tool strategy, not OpenAPI semantics. Two constraints can conflict so no instance ever satisfies them—for example, requiring the same field to be both a string and a number.

### The `additionalProperties: false` Trap

If you place `additionalProperties: false` inside `FulfillmentBase` when the base only declares `kind`, `storeId` can be rejected as an unknown property **while evaluating the base schema alone**. That keyword does not look across sibling `allOf` branches to collect fields declared elsewhere.

In OpenAPI 3.0, consider keeping base schemas open, using flat schemas, or enforcing unknown-field checks in a validator that sees the full representation. OpenAPI 3.1/JSON Schema 2020-12 introduces `unevaluatedProperties` to handle certain composition cases, though real tooling support must be verified.

## 4. `oneOf`: One of Several Fulfillment Options

The endpoint `POST /orders/{id}/fulfillment-requests` serves the same resource-level purpose and accepts either shape:

```http
POST /orders/ord-42/fulfillment-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"kind":"PICKUP","storeId":"store-7"}
```

Or:

```json
{"kind":"SHIP","addressId":"addr-81","deliveryNote":"Deliver after 5 PM"}
```

### Complete OpenAPI 3.0.3 for a Union

```yaml
openapi: 3.0.3
info:
  title: Orders API
  version: 1.0.0
paths:
  /orders/{id}/fulfillment-requests:
    post:
      summary: Choose order fulfillment method
      operationId: createFulfillmentRequest
      parameters:
        - name: id
          in: path
          required: true
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/FulfillmentChoice'
      responses:
        '201':
          description: Request resource created
          headers:
            Location:
              schema: { type: string }
        '400': { description: Malformed JSON }
        '401': { description: Unauthenticated }
        '403': { description: Forbidden }
        '409': { description: Order state disallows operation }
        '422': { description: Content fails schema/business rules }
components:
  schemas:
    FulfillmentChoice:
      oneOf:
        - $ref: '#/components/schemas/PickupChoice'
        - $ref: '#/components/schemas/ShipChoice'
      discriminator:
        propertyName: kind
        mapping:
          PICKUP: '#/components/schemas/PickupChoice'
          SHIP: '#/components/schemas/ShipChoice'

    FulfillmentBase:
      type: object
      required: [kind]
      properties:
        kind: { type: string }

    PickupChoice:
      allOf:
        - $ref: '#/components/schemas/FulfillmentBase'
        - type: object
          required: [storeId]
          properties:
            kind: { type: string, enum: [PICKUP] }
            storeId: { type: string, minLength: 1 }

    ShipChoice:
      allOf:
        - $ref: '#/components/schemas/FulfillmentBase'
        - type: object
          required: [addressId]
          properties:
            kind: { type: string, enum: [SHIP] }
            addressId: { type: string, minLength: 1 }
            deliveryNote: { type: string, maxLength: 200 }
```

**Explaining the composition:**

- `FulfillmentChoice.oneOf` requires the request to match exactly one concrete schema.
- `FulfillmentBase` reuses the required `kind` constraint.
- `PickupChoice` and `ShipChoice` constrain the tag with **distinct enums**, so they can never both match even if a payload contains both `storeId` and `addressId`.
- `discriminator.mapping` explicitly links wire values `PICKUP`/`SHIP` to their schemas without depending on generator-chosen class names.

**Important limitation:** neither branch forbids extra properties yet. `{"kind":"PICKUP","storeId":"s1","addressId":"addr-x"}` can still pass the `PICKUP` schema because nothing rejects `addressId`. If the contract must reject unknown fields, add an appropriate policy/schema and test it for real. `oneOf` only controls how many branches match; it **does not automatically perform strict field checking**.

## 5. `anyOf`: When Multiple Criteria May Be True Together

Suppose a customer lookup object can contain an email or a phone number **or both**:

```yaml
CustomerLookup:
  type: object
  properties:
    email: { type: string, format: email }
    phone: { type: string, minLength: 6 }
  anyOf:
    - required: [email]
    - required: [phone]
```

| Instance | Valid `anyOf`? | Reason |
| --- | --- | --- |
| `{"email":"a@example.test"}` | Yes | Satisfies email branch |
| `{"phone":"0900000000"}` | Yes | Satisfies phone branch |
| `{"email":"a@example.test","phone":"0900000000"}` | **Yes** | Satisfies both, still at least one |
| `{}` | No | Satisfies neither branch |

If changed to `oneOf`, a payload containing both email and phone becomes **invalid**. Choose `anyOf` when the business truly allows combinations—never just to "silence validator errors" on a union that actually requires a single branch.

## 6. `discriminator` Is a Type-Dispatch Hint, Not a Replacement Validator

In the example:

```yaml
discriminator:
  propertyName: kind
  mapping:
    PICKUP: '#/components/schemas/PickupChoice'
    SHIP: '#/components/schemas/ShipChoice'
```

`propertyName` identifies the tag field on the wire; `mapping` associates tag values with schemas. Make the tag **required**, and constrain the exact tag value in each branch using `enum` in OAS 3.0 or equivalent.

| Helps With | Does Not Guarantee |
| --- | --- |
| Guides deserializers to pick a subtype | Data actually satisfies the branch schema |
| Helps code generators build factories/interfaces/wrappers | All generators produce identical Java/TypeScript types |
| Stabilizes business tags on the wire | Automatically rejects unknown tags or extra fields |
| Maps tags to concrete schemas | Makes an instance matching two branches valid |

A deserializer might dispatch immediately upon reading `kind`, whereas a standalone schema validator may evaluate **every branch**. Both must agree on JSON test cases. `{"kind":"SHIP","storeId":"s1"}` is invalid even if a library instantiates a `Ship` object.

### Why Use an Explicit `mapping`?

If `mapping` is omitted, some tools infer schema names from tag values. Renaming components, changing casing, or aliasing easily breaks compatibility. Using `$ref` to named components with explicit mappings keeps tooling predictable—though never assume every generator supports it equally.

**`allOf` does not auto-register subtypes.** A base referenced by several child schemas does not tell endpoints about those children. Whenever an operation accepts a union, list its branches explicitly with `oneOf` or `anyOf` in the request/response schema.

## 7. `oneOf` Failing Due to Overlapping Branches

An example that fails its intent:

```yaml
Identifier:
  oneOf:
    - type: object
      required: [email]
      properties:
        email: { type: string }
    - type: object
      required: [phone]
      properties:
        phone: { type: string }
```

The payload `{"email":"a@example.test","phone":"0900000000"}` matches **both** branches because neither forbids the other's field. Since `oneOf` demands exactly one, this is an **invalid payload**. You cannot "fix" it by slapping on a `discriminator` without changing branch constraints.

**How to handle it based on business rules:** if both are allowed, use `anyOf`; if they must be mutually exclusive, introduce a required tag with distinct enums, or design flat schemas whose conditions cannot hold simultaneously. Write tests matching **0, 1, and 2 branches**—those three cases uncover far more bugs than testing only happy paths.

## 8. OpenAPI 3.0 and 3.1 Do Not Use the Same JSON Schema Dialect

OpenAPI 3.0.x's Schema Object supports an OAS-3.0-defined subset of keywords, **not full modern JSON Schema**. OpenAPI 3.1 aligns much closer with JSON Schema 2020-12 and supports additional keywords, though parsers, validators, and generators still vary in compatibility.

| Topic | OpenAPI 3.0.x | OpenAPI 3.1 |
| --- | --- | --- |
| `allOf/oneOf/anyOf` | Yes | Yes |
| `discriminator` | OpenAPI feature | Still OpenAPI semantics, not a JSON Schema keyword |
| Nullability | `nullable: true` combined with appropriate `type` | E.g., `type: [string, 'null']` |
| `const`, `if/then/else`, `unevaluatedProperties` | Not in the standard 3.0 Schema Object keyword set | Available in the corresponding JSON Schema dialect |
| Codegen | Many mature tools | Must verify each specific keyword and tool version |

For instance, 3.0 uses `kind: {type: string, enum: [PICKUP]}`; JSON Schema 2020-12 can use `const: PICKUP`. Never copy `nullable`/`type` between 3.0 and 3.1 without running validators. Null, missing, and optional fields carry different meanings, especially in PATCH and generated DTOs.

**Upgrade rule:** bumping the OpenAPI version does not make generators compatible automatically. Pin and test the parser, generator, Java/Jackson, TypeScript SDK, schema validator, and JSON test cases before releasing.

## 9. HTTP Contract: Valid Schema Does Not Mean Valid Operation

A request can be syntactically valid JSON yet fail schema rules:

```http
POST /orders/ord-42/fulfillment-requests HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: Bearer <access-token>

{"kind":"SHIP","storeId":"store-7"}
```

This payload fails `ShipChoice` due to missing `addressId`, and fails `PickupChoice` because the tag is not `PICKUP`. If the API chooses 422 for validation errors:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-fulfillment-choice",
  "title": "Invalid fulfillment choice",
  "status": 422,
  "code": "fulfillment.invalid_choice",
  "errors": [
    {
      "pointer": "/addressId",
      "code": "required",
      "message": "Delivery address is required when kind is SHIP"
    }
  ]
}
```

`errors` and `code` are custom API extensions under RFC 9457; Problem Details does not dictate one per-field error format. A `oneOf` validator sometimes only reports "did not match exactly one schema"; the API layer should map meaningful errors without leaking internal details.

| Scenario | Typical Status | Distinguishing Point |
| --- | --- | --- |
| Syntactically invalid JSON | `400 Bad Request` | Parser cannot construct JSON |
| Wrong request `Content-Type` | `415 Unsupported Media Type` | Submitted media type is unsupported |
| Parseable JSON violating `oneOf`/validation | `422 Unprocessable Content` if chosen by contract | Fails published shape/semantics |
| Order already shipped, cannot change method | `409 Conflict` | Business state conflict |
| Caller not allowed to act on order/address | `403` or `404` per policy | Authorization differs from schema |
| Caller lacks credentials | `401 Unauthorized` | Authentication is independent of polymorphism |

Every API does not have to use 422 instead of 400 for validation. Standardize error codes, document them, and test them. A `ClassCastException` from a generated model must **never** turn a bad client payload into a 500.

## 10. Java/Spring: Controlled Polymorphic Types

Java lacks direct union types like TypeScript. With Java 17+, a clean way to model two variants is a **sealed interface + records** with Jackson polymorphic deserialization.

```java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = PickupChoice.class, name = "PICKUP"),
    @JsonSubTypes.Type(value = ShipChoice.class, name = "SHIP")
})
sealed interface FulfillmentChoice permits PickupChoice, ShipChoice {}

record PickupChoice(
    @NotBlank String storeId
) implements FulfillmentChoice {}

record ShipChoice(
    @NotBlank String addressId,
    @Size(max = 200) String deliveryNote
) implements FulfillmentChoice {}
```

`@JsonTypeInfo` reads/writes the subtype tag in JSON; `@JsonSubTypes` declares an **allowlist**. Records do not even need to store `kind` as a business field: Jackson can handle type metadata during serialization/deserialization. However, actual behavior depends on `ObjectMapper` settings and library versions—**write round-trip tests** to prove generated JSON keeps the right tag and parses back cleanly.

Spring MVC controller:

```java
@RestController
@RequestMapping("/orders")
class FulfillmentController {
    private final FulfillmentService service;

    FulfillmentController(FulfillmentService service) {
        this.service = service;
    }

    @PostMapping(
        path = "/{id}/fulfillment-requests",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<Void> create(
        @PathVariable String id,
        @Valid @RequestBody FulfillmentChoice choice,
        Authentication caller
    ) {
        URI uri = service.createAuthorized(id, choice, caller);
        return ResponseEntity.created(uri).build();
    }
}
```

The service layer must check the variant, access permissions, and current state before writing:

```java
void validateForOrder(
    Order order, FulfillmentChoice choice, User caller
) {
    requireCanFulfill(order, caller);
    if (choice instanceof PickupChoice p) {
        requireValidStoreForOrder(order, p.storeId());
    } else if (choice instanceof ShipChoice s) {
        requireAddressOwnedBy(caller, s.addressId());
    } else {
        throw new IllegalArgumentException("Unsupported choice");
    }
}
```

`Order`, `User`, services, and helpers are example abstractions, not a standalone runnable app. Production needs transactions, status validation, side-effect protection, and structured error handling. A single `@Valid` on a DTO **does not automatically enforce** every `oneOf`/`anyOf` constraint, especially when JSON has extra fields or conditions Bean Validation cannot express.

### Never Enable Client-Supplied Class-Name Default Typing in Jackson

Never allow payloads to supply arbitrary Java class names for Jackson to instantiate. Accept only allowlisted subtypes via `kind`, and verify permissions for each branch. When adding `LOCKER` to the API, review policy, codegen, serialization, validation, and client compatibility—not just another `@JsonSubTypes.Type`.

## 11. Practical Limitations of Code Generators

Generators such as OpenAPI Generator, TypeScript SDK generators, and Spring server plugins produce different models depending on **version and configuration**. Verify the exact version you run instead of assuming one class layout is universal.

| Schema Feature | Common Failure | Prevention |
| --- | --- | --- |
| `allOf` used to share fields | Generator emits inheritance where the domain only needs composition | Review generated DTOs and serialization |
| `oneOf` with overlapping branches | Generator picks the first subtype while validators reject the payload | Use mutually exclusive enums/tags; test overlap |
| `anyOf` with multiple concurrent branches | SDK generates an awkward wrapper that struggles with combined criteria | Test in practice or simplify the schema |
| `discriminator.mapping` | Wire tag gets replaced by class names | Explicit mapping and stable tag tests |
| Inline schemas inside a union | Unpredictable generated names, broken polymorphism | Use named components via `$ref` |
| `required` across `allOf` | Generated DTO misses annotations or misapplies requiredness | Test omitting each real field |
| Unknown fields | Client/server accepts extra properties or silently drops data | Define strictness and enforce consistently |
| Null, missing, nullable | Optionality in generated Java/TS drifts from wire contract | Test null, absent, and present values |
| OpenAPI 3.1 keywords | Validator understands them, generator ignores `const`/`unevaluatedProperties` | Pin tools/versions; test every used keyword |
| New subtype | Legacy client fails to deserialize unknown enum/union tags | Compatibility tests or API versioning strategy |

**Distinguish three criteria for success:**

1. **Valid OpenAPI document:** paths, refs, schemas, and mappings are syntactically valid.
2. **Valid JSON instance:** HTTP bodies satisfy `allOf`/`oneOf`/`anyOf` under the matching validator.
3. **Working SDK/server:** encoding/decoding, unknown branches, nullability, HTTP errors, and security are compatible.

None of these automatically implies the others. A valid spec does not prove a generator supports everything. Compiling Java code does not prove HTTP JSON satisfies the schema. An HTTP 201 response does not prove the server rejects invalid branch payloads.

### Is Adding a Subtype Backward Compatible?

If an API adds `LOCKER` and returns `{"kind":"LOCKER", ...}`, an older SDK that only knows `PICKUP`/`SHIP` may throw an exception or parse an object missing fields. Thus, adding a new branch to a response union **can be a breaking change** even without changing paths, methods, or statuses. For request unions, old clients will not send the new tag yet, but they must still handle errors/metadata if server contracts change. Survey active clients and follow a version support policy.

## 12. Designing a Contract Verification Pipeline

A minimal CI verification flow:

```mermaid
flowchart TD
    A["Edit openapi.yaml"] --> B["Validate spec, refs, mapping"]
    B --> C["Check breaking changes"]
    C --> D["Generate SDK/server stubs with pinned version"]
    D --> E["Compile + JSON round-trip"]
    E --> F["Validate request/response fixtures against schema"]
    F --> G["Integration + authorization tests against real server"]
    G --> H["Review diff and publish"]
```

Pin versions of generators/templates, OpenAPI dialect, Java/Jackson, validation libraries, and the TypeScript compiler. Never auto-upgrade everything to "latest" and ship just because the build is green. Whenever changing generators, review the **diff of generated models** and wire JSON; property renames or null/default changes can be breaking.

### When Tooling Support Is Incomplete

You do not have to abandon OpenAPI. You can keep the schema as the **contract source**, hand-write adapters/DTOs for tricky unions, and plug a standalone validator into tests or runtime. If a schema grows unusually complex, consider **splitting endpoints** or using a clearly documented flat tagged object. Never pick `anyOf` merely because a generator mishandles `oneOf` if the business still requires exactly one branch.

## 13. Testing on the Wire: Both Valid and Invalid Branches

Test matrix for the fulfillment example:

| Fixture / Scenario | Expected Outcome |
| --- | --- |
| `{"kind":"PICKUP","storeId":"s1"}` | Valid Pickup; creates resource if authorized |
| `{"kind":"SHIP","addressId":"a1"}` | Valid Ship; serialize/deserialize preserves `kind` |
| Missing `kind` | Invalid |
| `kind:"UNKNOWN"` | Never falls back to an arbitrary subtype |
| `SHIP` missing `addressId` | Invalid |
| `PICKUP` with `storeId:""` | Invalid due to `minLength` |
| Extra `addressId` on `PICKUP` | Matches published unknown-field policy |
| `null` instead of `storeId` | Never accepted as a valid string |
| `anyOf` with both email and phone | Valid |
| `oneOf` intentionally matching two branches | **Invalid** |
| Legacy SDK receives a new tag | Intentional fallback or caught as a breaking change |
| Caller does not own `addressId` | Rejected even though schema is valid |

### Illustrative Spring MockMvc

```java
@Test
void pickupIsAccepted() throws Exception {
    mockMvc.perform(post("/orders/ord-42/fulfillment-requests")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"kind":"PICKUP","storeId":"store-7"}
                """)
            .with(user("orderOwner")))
        .andExpect(status().isCreated());
}

@Test
void shipWithoutAddressIsRejected() throws Exception {
    mockMvc.perform(post("/orders/ord-42/fulfillment-requests")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"kind":"SHIP","storeId":"store-7"}
                """)
            .with(user("orderOwner")))
        .andExpect(status().isUnprocessableEntity());
}
```

This example assumes Order/permission fixtures and a `@RestControllerAdvice` mapping Bean Validation errors to 422. If Jackson cannot deserialize a type and Spring returns 400 per policy, tests must distinguish **syntax/deserialization errors** from **parsed payloads that fail validation**. Alongside MockMvc, include a standalone **schema validator test** to catch cases where Java accepts a payload that `oneOf` forbids. For every union, test JSON matching 0, 1, and 2 branches.

## 14. Security of Polymorphic APIs

- **Subtype allowlist:** never let client-provided class names instantiate arbitrary objects; accept only published tags.
- **Mass assignment:** never bind/copy raw JSON wholesale onto entities; only allow fields valid for that subtype and permission level.
- **Object-level authorization:** permissions on Order differ from permissions on `storeId`/`addressId`; verify tenant/owner before creating the request.
- **Domain invariants:** valid JSON can still violate order state, cancellation deadlines, or shipping bounds; check at write time.
- **Resource limits:** block oversized bodies, deeply nested JSON, unions with hundreds of branches, or CPU-heavy validation.
- **Safe errors:** never expose Java class names, stack traces, SQL, or another tenant's data in Problem Details.
- **Intentional versioning:** adding/changing tags alters the payload/response set older clients must handle; treat it as a contract change.

A good validator enforces **shape**; it does not replace authentication, authorization, and transactions.

## 15. Practice Exercise: Three Delivery Methods

Design `POST /orders/{id}/delivery-requests` with three options:

- `PICKUP`: requires `storeId`.
- `SHIP`: requires `addressId`, optional `deliveryNote`.
- `LOCKER`: requires `lockerId`, valid only in supported regions.

**Tasks:**

1. Write a `oneOf` with three `$ref`s, explicit `discriminator.mapping`, required `kind`, and a distinct enum per subtype.
2. Use `allOf` for shared parts if helpful; explain how `additionalProperties: false` on the base can break child schemas.
3. Craft JSON for three valid cases, missing tag, missing required field, unknown tag, and an overlapping case if constraints are insufficient.
4. Contrast with an email/phone filter using `anyOf` when both are supplied.
5. Create Spring/Jackson DTOs, controller, 422/409/403 errors, and JSON round-trip tests; enforce tenant authorization on `lockerId`.
6. Legacy mobile clients only understand `PICKUP`/`SHIP`: analyze risks when the server emits `LOCKER` and propose a rollout/versioning plan.

| Grading Rubric (100 points) | Points |
| --- | ---: |
| Accurate `allOf`/`oneOf`/`anyOf` distinction | 20 |
| Union schema, tags, mapping, and constraints | 25 |
| Overlap, unknown fields, and OAS dialect | 15 |
| Java/Spring, codegen limits, wire tests | 20 |
| Security, versioning, HTTP errors | 15 |
| Resource design trade-offs | 5 |

## 16. Self-Check Questions

1. Why does `allOf` not equal Java `extends`?
2. Is an instance matching two branches valid under `oneOf`? What about `anyOf`?
3. What does `discriminator.mapping` help with, and what does it fail to guarantee?
4. Why should each subtype have a required tag and distinct `enum`/`const`?
5. How can `additionalProperties: false` on an `allOf` base break child schemas?
6. How do OpenAPI 3.0 and 3.1 differ on nullability and JSON Schema keywords?
7. Does a compiling SDK prove all payloads satisfy `oneOf`?
8. If Jackson instantiates `ShipChoice` without `addressId`, what must the server do?
9. Is adding subtype `LOCKER` always compatible with older clients?
10. Why should unions be tested with 0, 1, and 2 matching branches?
11. Does a valid schema prove the caller is authorized to use `addressId`?
12. When should you split endpoints instead of growing a large union?

**Key Takeaways:** `allOf` = **satisfy all**, `oneOf` = **satisfy exactly one**, `anyOf` = **satisfy at least one**. `discriminator` helps identify subtypes on the wire and does not replace schema validation. Good designs feature mutually exclusive branches, explicit mappings, awareness of OAS dialect/codegen limits, real JSON tests, and server-side authorization and business rules.
