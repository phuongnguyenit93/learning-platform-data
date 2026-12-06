# Choosing an OpenAPI Version Based on Tooling and JSON Schema Capabilities

> **Module:** INTEGRATION_API_REST — designing REST APIs from resources, URIs, HTTP methods/statuses, and data contracts; practicing with Java/Spring, OpenAPI, authentication, authorization, error handling, and API testing.  
> **Chapter:** OpenAPI Contracts.  
> **Objective:** Know how to choose **OpenAPI 3.0.x, 3.1.x, or 3.2.x** based on **toolchain capabilities and JSON Schema needs**, rather than merely changing the version number at the top of a YAML file.

## 1. Scenario: A Valid Contract That the SDK Misreads

A team provides a REST API for order management:

- A Java/Spring backend generates the API documentation.
- A TypeScript frontend generates a client from OpenAPI.
- QA uses a validator and mock server to verify requests/responses.
- Partners import the documentation into an API gateway, portal, or custom SDK generator.

The team wants to describe a `note` field as either a string or `null`, and constrain that when `paymentType` equals `CARD`, `cardToken` is required. They change:

```yaml
openapi: 3.0.3
```

to:

```yaml
openapi: 3.1.2
```

and use `type: [string, "null"]` along with `if/then`. The document may be valid under OpenAPI 3.1, yet an older generator still reads it with a 3.0 parser, ignoring the condition or generating incorrect data types. Result: **the schema is valid by the standard, but the toolchain does not fully support it**.

Choosing a version is therefore an engineering decision across the **entire integration ecosystem**, not just for the person writing YAML.

**After this lesson, you will be able to:**

1. Distinguish the **OpenAPI specification** version from the **business API** version.
2. Accurately compare OpenAPI 3.0's Schema Object with **JSON Schema Draft 2020-12** in 3.1/3.2.
3. Choose a version from a support matrix covering editors, parsers, generators, validators, UIs, gateways, and Spring.
4. Design an HTTP contract with version-appropriate schemas, responses, security, and errors.
5. Perform migrations, test compatibility, and prevent **contract drift**.

## 2. Three Version Branches and Practical Implications

As of **18/11/2026**, the official specification lists the latest patch releases of the three branches as **3.0.4**, **3.1.2**, and **3.2.1**. Version 3.2.1 was published on 10/09/2026. This refers to the **specification** itself, not a claim that every tool already supports 3.2.1.

| Branch | Schema Object | Strengths | Selection Notes |
|---|---|---|---|
| **OAS 3.0.x** | Restricted variant of JSON Schema, **not** full Draft 2020-12 | Legacy toolchains may support it better | Dedicated `nullable`; limited modern JSON Schema keywords |
| **OAS 3.1.x** | Compatible with **JSON Schema Draft 2020-12**, with an OpenAPI dialect | Multi-valued `type`, `if/then/else`, `const`, `unevaluatedProperties`, `$schema` | Must verify generators/validators actually enforce keywords |
| **OAS 3.2.x** | Continues on Draft 2020-12 and the OAS 3.2 dialect | Adds capabilities such as the `QUERY` method, streaming descriptions via `itemSchema`, enhanced tags, and URI resolution | Tool support may be uneven; only use new features if the entire chain accepts them |

Do not assume "OAS 3.0 is obsolete and forbidden". An enterprise with partner systems dependent on 3.0 generators can deliberately stay on 3.0.x during a transition period. Conversely, when accurate schemas are needed and the toolchain fully supports it, **3.1.x is a strong balance**; choose 3.2.x if there is a concrete benefit and support has been verified.

### 2.1. `openapi` Differs from `info.version` and `/v1` URLs

```yaml
openapi: 3.1.2
info:
  title: Orders API
  version: 2.4.0
servers:
  - url: https://api.example.com/v1
```

Three values with **different purposes**:

- `openapi: 3.1.2`: the **specification language** version so tools understand the syntax.
- `info.version: 2.4.0`: the **API/documentation** version managed by the team, not tied to OAS.
- `/v1`: a **URI versioning** strategy of the running API, not automatically determined by the two values above.

You can upgrade from OAS 3.0 to 3.1 **without changing HTTP endpoints**, provided wire contracts and generated code remain compatible. Conversely, changing a field type from string to integer can be a breaking API change even while `openapi` stays at 3.1.2.

## 3. JSON Schema Is the Biggest Differentiator

### 3.1. OAS 3.0: You Cannot Put Every JSON Schema Keyword into Schema Object

In OAS 3.0, a nullable type is commonly described as:

```yaml
# Valid Schema Object for OpenAPI 3.0
type: string
nullable: true
maxLength: 200
```

`nullable` is an OAS 3.0-specific keyword, and how it interacts with `type` requires care. Do not assume a standard JSON Schema Draft 2020-12 validator will interpret `nullable: true` as a standard constraint; many pure JSON Schema validators treat it as an unknown keyword.

OAS 3.0 also uses boolean `exclusiveMinimum` paired with `minimum`:

```yaml
type: number
minimum: 0
exclusiveMinimum: true
```

If you place this structure in a 3.1 Schema Object, you have mixed two incompatible dialects. Changing only the `openapi` line without updating schemas creates errors or wrong semantics.

### 3.2. OAS 3.1: Aligned with Draft 2020-12

In 3.1, a field that can be a string or null:

```yaml
type:
  - string
  - "null"
maxLength: 200
```

A strict greater-than-0 bound is written directly:

```yaml
type: number
exclusiveMinimum: 0
```

For conditional data shapes:

```yaml
type: object
required: [paymentType]
properties:
  paymentType:
    type: string
    enum: [CARD, BANK_TRANSFER]
  cardToken:
    type: string
    minLength: 1
if:
  properties:
    paymentType:
      const: CARD
  required: [paymentType]
then:
  required: [cardToken]
```

Meaning: when `paymentType = CARD`, `cardToken` is required. Note that `if/then` is a JSON Schema rule and does **not** cause Spring/Jackson/Bean Validation to automatically enforce that constraint; you need a supporting validator, business validation, or dedicated tests.

Other keywords usable under Draft 2020-12 include `const`, `if`/`then`/`else`, `dependentRequired`, `prefixItems`, `contains`, `unevaluatedProperties`, and `$defs`. However, a tool's **syntactic** support does not necessarily mean **proper validation semantics**.

### 3.3. Schema `examples` Differs from Media Type `examples`

In OAS 3.0 Schema Objects, you often see:

```yaml
# OAS 3.0
type: string
example: "Morning delivery"
```

With OAS 3.1/3.2 Schema Objects, use the JSON Schema keyword:

```yaml
# OAS 3.1+
type: string
examples:
  - "Morning delivery"
  - "Leave at front desk"
```

Do not blindly convert **every** `example` into `examples`. `Media Type Object` and `Parameter Object` have their own OpenAPI `example`/`examples` fields. The keyword's location determines the valid syntax.

### 3.4. `required` and `null` Are Independent Concepts

This is a frequent source of bugs when converting from Java records/DTOs to OpenAPI.

```yaml
type: object
required: [orderId]
properties:
  orderId:
    type: string
  note:
    type: [string, "null"]
```

- `orderId` **must be present**, and must be a string.
- `note` may be **absent**; if present, it may be a string or null.
- To require `note` to be present while still allowing null, add `note` to `required`.
- Using `type: [string, "null"]` does not automatically add a field to `required`.

This distinction matters for Java: `@NotNull`, `Optional<T>`, Jackson property inclusion, and nullable database columns do not map 1:1 to each other.

## 4. Dialect, `$schema`, and External References

Starting in OAS 3.1, `Schema Object` uses a **JSON Schema dialect**. The default for 3.1 is `https://spec.openapis.org/oas/3.1/dialect/base`; OAS 3.2 uses a dialect under `/oas/3.2/dialect/...` per its corresponding schema iteration. The top-level `jsonSchemaDialect` field sets the default; `$schema` at a **schema resource root** can specify a distinct dialect.

```yaml
openapi: 3.1.2
jsonSchemaDialect: https://spec.openapis.org/oas/3.1/dialect/base
info:
  title: Orders API
  version: 1.0.0
paths: {}
components:
  schemas:
    Order:
      type: object
      properties:
        id:
          type: string
```

If omitted, OAS-aware tools use the specification branch's default dialect. Do not put a 3.1 URI into 3.2 just from copying an old template, and do not assume every JSON Schema engine understands OpenAPI extension keywords.

For references:

```yaml
customer:
  $ref: "./schemas/customer.yaml"
```

you must verify **base URI**, JSON Pointer, `$id`/`$anchor`, dialect, and bundling behavior. `$ref` inside OAS 3.1+ **Schema Objects** follows JSON Schema rules; `Reference Object` in other OpenAPI locations has its own rules, including sibling fields.

**Security:** resolvers fetching remote `$ref` can trigger SSRF or unintended file reads. Use local refs/allowlists, pin dependency versions, and restrict CI network and filesystem permissions. Do not use `$schema` to pretend an older parser supports new keywords.

## 5. What Does OAS 3.2 Add, and When Is It Worth Using?

The **3.2.x** branch keeps 3.1's JSON Schema Draft 2020-12 foundation while adding new HTTP description capabilities, for example:

- Describing the HTTP **`QUERY`** method on a Path Item.
- `additionalOperations` for HTTP methods that do not have dedicated field names.
- Richer tag modeling such as `summary`, `parent`, and `kind`.
- `itemSchema` to describe **individual items of a sequential data stream** rather than forcing an entire stream into a single JSON document.
- Improved document identification and URI resolution, with the top-level `$self` field.

Example describing an event stream response with `itemSchema` — **only use when tooling supports OAS 3.2**:

```yaml
openapi: 3.2.1
info:
  title: Order Events API
  version: 1.0.0
paths:
  /api/orders/events:
    get:
      responses:
        "200":
          description: Order event stream
          content:
            text/event-stream:
              itemSchema:
                type: object
                required: [orderId, status]
                properties:
                  orderId:
                    type: string
                  status:
                    type: string
```

In a real implementation, you still need to document SSE syntax, event metadata, authentication, reconnects, `Last-Event-ID`, and per-event parsing. This example only illustrates the difference in **stream description capability**.

Caution: OAS 3.2 being able to describe the `QUERY` method **does not mean** all browsers, gateways, load balancers, or SDKs support transporting that method. If the system does not use 3.2 features, upgrading purely because it is newest rarely brings benefits worth the tool compatibility risk.

## 6. Version Selection Matrix by Tooling

Choose based on the **concrete versions** of every component in use, not marketing claims like "supports OpenAPI".

| Component | Decisive Test |
|---|---|
| Editor/parser/bundler | Reads the exact minor version, resolves `$ref`, and does not drop schema constraints |
| JSON Schema validator | Enforces `type: [string, "null"]`, `if/then`, `unevaluatedProperties` |
| Java/TypeScript generator | Emits accurate null/enum/union types; generated code compiles and runs |
| Swagger UI/portal | Displays required fields, auth, examples, and responses accurately |
| Gateway/Spring exporter | Imports/exports without mutating methods/schemas, deploys cleanly |
| Diff tool/partners | Catches breaking changes and consumes published artifacts |

### 6.1. A "Canary Contract" to Detect Fake Support

```yaml
openapi: 3.1.2
info: {title: Schema Canary, version: 1.0.0}
paths: {}
components:
  schemas:
    Canary:
      type: object
      required: [kind]
      properties:
        kind: {type: string, enum: [A, B]}
        note: {type: [string, "null"]}
        code: {type: string}
      if:
        properties:
          kind: {const: A}
        required: [kind]
      then:
        required: [code]
      unevaluatedProperties: false
```

Validator expectations: `{"kind":"B","note":null}` **passes**; `{"kind":"A"}` **fails** (missing `code`); `{"kind":"B","extra":1}` **fails** (extra field); `{"kind":"B","note":1}` **fails** (wrong type). A parser merely opening the YAML **is not enough**. Generate the SDK, compile it, and run it against the test suite.

**Decision rule:** keep 3.0.x when partners only have 3.0 tools; choose 3.1.x when you need JSON Schema 2020-12 and the toolchain passes tests; choose 3.2.x when you need capabilities like streaming/`itemSchema` or `QUERY` **and have verified them end-to-end**. If you must publish compatible artifacts for legacy partners, perform a verified conversion; never silently drop constraints to downgrade versions.

## 7. OpenAPI 3.1 Contract for a REST API

This `POST /api/orders` example describes status, headers, payload, errors, and Bearer security. It is an illustrative contract, not a live response:

```yaml
openapi: 3.1.2
info: {title: Orders API, version: 1.0.0}
servers:
  - url: https://api.example.com
security:
  - bearerAuth: []
paths:
  /api/orders:
    post:
      operationId: createOrder
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: {type: string, minLength: 16}
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateOrder"
      responses:
        "201":
          description: Order created
          headers:
            Location:
              schema: {type: string}
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "400":
          description: Invalid request
          content:
            application/problem+json:
              schema: {$ref: "#/components/schemas/Problem"}
        "401": {description: Unauthenticated}
        "403": {description: Insufficient permissions}
        "409": {description: Business or idempotency conflict}
components:
  securitySchemes:
    bearerAuth: {type: http, scheme: bearer, bearerFormat: JWT}
  schemas:
    CreateOrder:
      type: object
      required: [customerId, quantity]
      properties:
        customerId: {type: string, minLength: 1}
        quantity: {type: integer, minimum: 1}
      additionalProperties: false
    Order:
      type: object
      required: [id, customerId, quantity]
      properties:
        id: {type: string}
        customerId: {type: string}
        quantity: {type: integer}
        note: {type: [string, "null"]}
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
```

Real HTTP must match:

```http
POST /api/orders HTTP/1.1
Authorization: Bearer <token>
Idempotency-Key: 018fd6e7-4cd8-7a10-a2de-912d8221e4ae
Content-Type: application/json

{"customerId":"cus-17","quantity":2}
```

```http
HTTP/1.1 201 Created
Location: /api/orders/ord-901
Content-Type: application/json

{"id":"ord-901","customerId":"cus-17","quantity":2,"note":null}
```

`bearerFormat` is only metadata; Spring Security still has to authenticate and authorize. `Problem` does not create an error handler automatically. `additionalProperties: false` is a contract constraint requiring a corresponding validator/runtime config. `note` allows **omission or null**; `Idempotency-Key` requires the service to store results by scope/TTL, not just accept the header.

## 8. Java/Spring: Is Generating OpenAPI from Code Enough?

Spring Boot can generate OpenAPI from controllers and annotations using the `springdoc-openapi` ecosystem or equivalent tools. **Support for emitting OAS 3.1/3.2 depends on the actual library version**; inspect the artifact produced by the build.

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import java.net.URI;

record CreateOrderRequest(@NotBlank String customerId,
                          @Min(1) int quantity) {}
record OrderResponse(String id, String customerId,
                     int quantity, String note) {}

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) { this.service = service; }

    @PostMapping
    ResponseEntity<OrderResponse> create(
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateOrderRequest request) {
        String tenant = CurrentTenant.required();
        OrderResponse order = service.create(tenant, key, request);
        return ResponseEntity.created(
            URI.create("/api/orders/" + order.id())).body(order);
    }
}
```

`OrderService` and `CurrentTenant` are project-defined. Spring Security configuration, the idempotency store, and exception handlers do **not** appear solely from annotations.

Check that the generated spec includes: `quantity.minimum=1`, `customerId` required, `note` nullable in the right dialect, `Idempotency-Key` required, `201 + Location`, `400/409` errors, and security. In particular, `String note` in Java does not clearly indicate null vs. omitted field; publish and test Jackson/annotation behavior.

**Code-first:** fast, yet easily misses domain constraints and HTTP errors. **Contract-first:** aligned early with consumers, yet runtime can drift. A solid hybrid is establishing **one source of truth**, then diffing generated artifacts, running contract tests, and checking breaking changes in CI.

## 9. A JSON Schema Validator Is Not a Full HTTP Validator

A contract needs at least **three layers of verification**:

1. **OpenAPI structure:** are `openapi`, `paths`, `components`, references, security fields, and response statuses valid per the spec?
2. **Payload schema:** do JSON bodies conform to `type`, `required`, `if/then`, `format`, and supported constraints?
3. **Protocol/business rules:** are HTTP methods/statuses, headers, tenant permissions, idempotency, concurrency, and resource states enforced?

For example, JSON Schema 3.1 can describe:

```yaml
type: object
properties:
  email:
    type: string
    format: email
required: [email]
```

Yet in JSON Schema Draft 2020-12, `format` is often an **annotation** in the default dialect; whether `format` is **asserted** depends on the validator's configuration/capabilities. Therefore, do not see `format: email` and assume every runtime will reject the string `"not-email"`.

Similarly, `readOnly` and `writeOnly` are context-dependent metadata across request/response; a standalone JSON Schema validator may not automatically distinguish those contexts.

### 9.1. One Test Is Worth More Than a "Supports 3.1" Claim

Given the canary in section 6:

| Payload | Expectation |
|---|---|
| `{"kind":"A","code":"x"}` | Pass |
| `{"kind":"A"}` | Fail due to missing `code` |
| `{"kind":"B","note":null}` | Pass |
| `{"kind":"B","note":23}` | Fail due to data type |
| `{"kind":"B","extra":1}` | Fail when `unevaluatedProperties: false` |

If a validator returns Pass for all of them, it may only parse the document without **enforcing validation** for modern keywords. Document the validation scope and never rely on that validator as your sole runtime defense.

## 10. Security When Describing and Using OpenAPI

```yaml
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
security:
  - bearerAuth: []
```

This is an auth **description**. Spring Security must still verify signatures, issuer/audience/expiry, and tenant/resource permissions. `security: [{a: [], b: []}]` expresses **AND**; `security: [{a: []}, {b: []}]` expresses **OR**. Override with `security: []` for public endpoints only after review.

Risks to prevent:

- **Unenforced schemas:** `additionalProperties: false` in the contract while Jackson silently ignores extra fields; verify runtime and test bad payloads.
- **Polymorphic deserialization:** `oneOf`/`discriminator` must not allow clients to pick arbitrary Java class names; use an allowlist mapping.
- **Information disclosure:** never put real tokens, PII, internal servers, admin routes, or secrets in public examples/UIs.
- **"Try it out":** prevent POST/PATCH actions in docs from mutating production unexpectedly.
- **Remote `$ref`:** restrict resolver network/file access to reduce SSRF and supply-chain risk.
- **Public/private docs:** publish by audience, while real endpoints must enforce AuthN/AuthZ even if docs are hidden.

## 11. Testing and CI: Proving the Toolchain Is Truly Compatible

Suggested pipeline:

```mermaid
flowchart LR
    S["OpenAPI source"] --> P["Parse + lint"]
    P --> V["Resolve refs + validate dialect"]
    V --> G["Generate SDK + compile"]
    G --> T["HTTP/Schema contract tests"]
    T --> D["Breaking-change diff"]
    D --> R["Publish versioned artifact"]
```

### 11.1. MockMvc Checks HTTP Beyond YAML Linting

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderContractTest {
    @Autowired MockMvc mvc;

    @Test
    void rejectsQuantityZero() throws Exception {
        mvc.perform(post("/api/orders")
                .header("Idempotency-Key",
                    "018fd6e7-4cd8-7a10-a2de-912d8221e4ae")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"customerId\":\"cus-17\",\"quantity\":0}"))
            .andExpect(status().isBadRequest());
    }

    @Test
    void createsOrderWithLocation() throws Exception {
        mvc.perform(post("/api/orders")
                .header("Idempotency-Key",
                    "2aeae349-6676-4d89-b9df-198d4cfa120c")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"customerId\":\"cus-17\",\"quantity\":2}"))
            .andExpect(status().isCreated())
            .andExpect(header().exists("Location"))
            .andExpect(jsonPath("$.id").isString());
    }
}
```

These tests are samples and **have not been executed**. They require a mock principal/tenant, DB fixtures, service, and error handler. Add contract tests with a **dialect-accurate** validator, not just Bean Validation.

| Test | Evidence |
|---|---|
| OAS-01 | Parser reads the selected OAS branch and resolves `$ref` without dropping constraints |
| OAS-02 | Valid/invalid null, conditional, and extra-field payloads are distinguished |
| OAS-03 | Java + TypeScript SDKs compile; unions/nullables/enums are accurate |
| OAS-04 | Spring returns expected status/body/headers; 201 includes `Location` |
| OAS-05 | Missing auth/wrong tenant rejected; Problem Details conforms |
| OAS-06 | UI/gateway imports and invokes the endpoint successfully |
| OAS-07 | Diff catches added required fields, type changes, and removed endpoints/statuses |
| OAS-08 | If using 3.2, streaming/`QUERY` are verified end-to-end |

**Breaking changes** can include: adding required request fields, changing response types, removing statuses/endpoints, tightening enums/`additionalProperties`, or altering security. Changing descriptions/examples usually does not break the wire contract. Diff tools are only filters; business semantic review is still required.

## 12. Upgrade Path from 3.0 to 3.1, Then Evaluating 3.2

### 12.1. Before Changing the Version Line

1. **Lock down required outputs:** UI/portal, gateway, SDK generators, validators, code exporters, and partners.
2. **Pin versions** of each tool alongside containers/runtimes in CI.
3. Create a canary schema containing the exact keywords you plan to use.
4. Run parsing, generation, compilation, validator negative tests, and contract tests.
5. Choose when to publish the new artifact; keep the old version while partners still depend on it.

### 12.2. Schema Changes to Review When Moving 3.0 → 3.1

| OAS 3.0 | OAS 3.1+ | Why |
|---|---|---|
| `type: string` + `nullable: true` | `type: [string, "null"]` | Uses standard JSON Schema union type |
| `minimum: 0` + `exclusiveMinimum: true` | `exclusiveMinimum: 0` | Keyword takes a numeric value |
| Schema `example: x` | Schema `examples: [x]` | Aligns with JSON Schema without confusing Media Type placement |
| `type: string` + `format: binary` for raw bytes | Describe appropriate binary media type, usually without `format: binary` schema | Separates binary HTTP representation from JSON strings |
| Unsupported non-OAS-3.0 keywords | `if/then/else`, `const`, `unevaluatedProperties` if toolchain supports them | Richer validation expressiveness |
| No `jsonSchemaDialect` | Optionally declare `jsonSchemaDialect`/`$schema` at the appropriate root | Makes dialect explicit |

If a project has `$ref` combined with `nullable` in OAS 3.0, do not perform a blind search-and-replace. Determine the actual constraint and convert to `anyOf` or a semantically accurate union type.

For **binary/multipart**, re-verify examples, `encoding`, media types, SDK generators, and serialization; do not automatically assume `contentEncoding` instructs HTTP how to transmit bytes.

### 12.3. 3.1 → 3.2: Only When There Is a Concrete Requirement

If you do not use 3.2 features, upgrading should wait until the entire toolchain confirms compatibility. For streaming or HTTP `QUERY`, test end-to-end across gateways/proxies, SDKs, and runtime before publishing. Adding `openapi: 3.2.1` does not magically make HTTP `QUERY` pass through every environment.

Maintain a **rollback plan**: keep published artifacts/SDKs so you can revert to a compatible 3.1 description if partners are not ready. Do not let pipelines automatically "downgrade" 3.2 to 3.0 by silently stripping keywords.

## 13. Practice Exercises

### Exercise A — Justified Version Selection

Three projects: **A** has a gateway that only accepts 3.0 and simple schemas; **B** needs `if/then` and all validators/SDKs support 2020-12; **C** needs `itemSchema` for event streams and has tested OAS 3.2 end-to-end. Choose a version, state risks, and list **toolchain evidence** for each project.

### Exercise B — Fixing a Mixed-Dialect Schema

```yaml
openapi: 3.1.2
info: {title: Mixed, version: 1.0.0}
paths: {}
components:
  schemas:
    Price:
      type: number
      minimum: 0
      exclusiveMinimum: true
    Note:
      type: string
      nullable: true
      example: "Deliver tomorrow afternoon"
```

Convert to OAS 3.1 syntax, create pass/fail payloads, and point out the difference between schema `examples` and media type `examples`.

### Exercise C — Testing Spring and Generated SDKs

Design `POST /api/orders` with Bearer auth, `Idempotency-Key`, `201 + Location`, and `400/409` errors. Write at least six tests: no auth, wrong tenant, missing key, quantity 0, valid creation, and retry with the same key. Then test two generators/validators with a canary using `type: [string, "null"]` and `if/then`; record cases where a tool parses without enforcing.

## 14. Pre-Decision Version Checklist

- [ ] Distinguished `openapi`, `info.version`, and the API's URI version.
- [ ] Compiled a list of **actual tool versions**: parser, editor, UI, generator, validator, gateway, Spring exporter.
- [ ] Canary proves required JSON Schema features are enforced, not merely parsed.
- [ ] 3.0.x: not arbitrarily inserting Draft 2020-12/`$schema` keywords as if supported.
- [ ] 3.1+: nullables, exclusive bounds, and schema examples use dialect-appropriate syntax.
- [ ] `jsonSchemaDialect`/`$schema` and external refs are resolved by appropriate tools with SSRF safeguards.
- [ ] `format`, `readOnly`/`writeOnly`, and `if/then` are enforced at runtime or backed by tested validation.
- [ ] HTTP methods/statuses, headers, requests/responses, `Location`, and Problem Details match the contract.
- [ ] Security schemes are descriptive only; backend enforces AuthN/AuthZ/tenant isolation.
- [ ] Generated Java/TypeScript SDKs compile and work against the live API.
- [ ] CI runs linting, positive/negative schema tests, contract tests, and breaking-change diffs.
- [ ] If using 3.2, features such as `itemSchema`/`QUERY` are verified across gateways/SDKs.
- [ ] Migration includes versioned artifacts, a partner transition plan, and rollback.

## 15. Takeaways

**Choose OpenAPI based on toolchain capability and data-modeling needs, not the highest version number.** OAS **3.0.x** remains useful when legacy tool compatibility is required; **3.1.x** unlocks JSON Schema Draft 2020-12; **3.2.x** adds HTTP/streaming descriptions but demands real-world support verification.

Valid YAML **is not yet** a correct deployed contract. To be reliable, test **schema dialect → generator → Spring runtime → HTTP/security → consumers** using concrete valid and invalid payloads. When upgrading versions, preserve API semantics unless making an intentional business change, and never silently drop schema constraints just so old tools can parse the file.

### Official References

- [OpenAPI Specification v3.0.4](https://spec.openapis.org/oas/v3.0.4.html)
- [OpenAPI Specification v3.1.2](https://spec.openapis.org/oas/v3.1.2.html)
- [OpenAPI Specification v3.2.1](https://spec.openapis.org/oas/v3.2.1.html)
- [Guide for Upgrading from OpenAPI 3.0 to 3.1](https://learn.openapis.org/upgrading/v3.0-to-v3.1.html)
- [Guide for Upgrading from OpenAPI 3.1 to 3.2](https://learn.openapis.org/upgrading/v3.1-to-v3.2.html)
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12)
