# Generating Documentation, Mock Servers, and SDKs from One Contract

## 1. Problem: Three Teams Working from Three Different Interpretations

Backend returns **201 Created** with an **orderId** field, docs say **200 OK** with **id**, and the SDK sends **totalAmount** while the server expects **totalMinorUnit**: three teams hold three different contracts, so integration fails.

Solution: use **one version-controlled OpenAPI contract**:

~~~mermaid
flowchart TD
    A["OpenAPI 3.1: source contract"] --> B["Interactive docs"]
    A --> C["Mock server"]
    A --> D["SDK and data types"]
    A --> E["Schema/contract tests"]
    F["Java/Spring backend"] --> E
    E --> G{"Matches contract?"}
    G -->|No| H["Fix code or update contract under control"]
    G -->|Yes| I["Release"]
~~~

**Docs, mocks, and SDKs must be generated from the same contract version.** When the API changes fields or statuses, review, verify, and release them in sync.

This lesson belongs to the **OpenAPI Contracts** chapter in **INTEGRATION_API_REST**, connecting resources/URIs, HTTP methods/statuses, data, pagination, caching, idempotency, security, error handling, and Java/Spring. The focus is the **docs–mock–SDK chain**, rather than repeating all OpenAPI syntax.

After this lesson, learners can:

- Distinguish the **source of truth**, rendered docs, mocks, and generated SDKs.
- Design an OpenAPI 3.1 contract clear enough for all three outputs to share the same semantics.
- Build a reproducible **lint → validate → generate → test → publish** workflow.
- Integrate with Java/Spring without treating annotations or code generators as proof of contract correctness.
- Identify mock limitations, protect sample data/secrets, and test breaking changes.

## 2. What Must the Source Contract Describe?

An OpenAPI document does not merely list paths. To serve as a single source for docs, mocks, and SDKs, it must define:

| Component | Example | Why It Affects All Three Outputs |
| --- | --- | --- |
| **Paths and methods** | `GET /orders/{orderId}`, `POST /orders` | Mock routing; SDK methods; endpoint pages in docs. |
| **operationId** | `getOrder`, `createOrder` | Predictable function names instead of generator guesses. |
| **Parameters** | UUID `orderId`; `limit` 1–100 | Mock checks input; SDK types parameters; readers learn limits. |
| **Request body** | `CreateOrder`, required fields | Generates models and validation; illustrates valid payloads. |
| **Responses** | `200`, `201`, `400`, `401`, `404`, `422` | SDK distinguishes outcomes/errors; mocks serve responses; docs explain them. |
| **Media types** | `application/json`, `application/problem+json` | Determines serialization and error parsing. |
| **Security** | `BearerAuth` | States authentication mechanism; does not implement authorization. |
| **Examples** | `CREATED` order with concrete ID | Easy to read in docs and usable as mock responses. |
| **Schema constraints** | `enum`, `minimum`, nullable | Generated types, contract validation, and mock data generation. |

Distinguish **contract description** from **runtime enforcement**. Listing **401** in OpenAPI does not make an endpoint require login automatically; adding **minimum: 1** does not guarantee the database rejects negative values; declaring **application/problem+json** does not create a proper error handler.

### 2.1. Source of Truth and Derived Artifacts

For example: **`contracts/orders/openapi.yaml`** is the reviewed source; **`dist/openapi.yaml`**, **`dist/docs/`**, and **`generated/clients/`** are outputs built from the exact same commit and toolchain. Never edit generated SDKs manually and forget to update the source contract.

### 2.2. Design-First, Code-First, and Hybrid

- **Design-first:** write OpenAPI, review the contract first, then generate docs/mocks/SDKs and implement the backend. Best when multiple teams consume the API in parallel.
- **Code-first:** use Java/Spring annotations/introspection to emit OpenAPI from controllers/DTOs and derive other outputs. Fast for an existing backend, yet documentation can accidentally leak framework details or omit undocumented errors/permissions.
- **Hybrid:** maintain a reviewed source contract while also generating an observable spec from the app and **diffing/testing** to catch drift. Never mix two sources without a reconciliation step.

Whichever path you choose, **explicitly name which artifact is the published contract**, who may change it, and how CI detects divergence.

## 3. A Shared OpenAPI 3.1 Example

This Orders API example covers **POST create order** and **GET read order**, sufficient to illustrate models, statuses, headers, and errors; UUIDs and data are synthetic.

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
  description: Manage orders for authenticated users.
servers:
  - url: https://api.example.com
tags:
  - name: Orders
security:
  - BearerAuth: []
paths:
  /orders:
    post:
      tags: [Orders]
      operationId: createOrder
      summary: Create an order
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrder'
            example:
              customerId: 22222222-2222-4222-8222-222222222222
              totalMinorUnit: 125000
              note: null
      responses:
        '201':
          description: Order created
          headers:
            Location:
              required: true
              description: URI of the new order.
              schema: {type: string, format: uri-reference}
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
              example:
                id: 11111111-1111-4111-8111-111111111111
                status: CREATED
                totalMinorUnit: 125000
                note: null
        '400':
          $ref: '#/components/responses/BadRequest'
        '401':
          description: Missing or invalid authentication
        '403':
          description: Not permitted to create order
        '422':
          description: Syntactically valid data violating input rules
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
  /orders/{orderId}:
    get:
      tags: [Orders]
      operationId: getOrder
      summary: Read an order
      parameters:
        - in: path
          name: orderId
          required: true
          schema: {type: string, format: uuid}
      responses:
        '200':
          description: Accessible order
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '401':
          description: Missing or invalid authentication
        '403':
          description: Not permitted to read order
        '404':
          description: Not found or hidden by policy
components:
  securitySchemes:
    BearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    CreateOrder:
      type: object
      required: [customerId, totalMinorUnit]
      additionalProperties: false
      properties:
        customerId: {type: string, format: uuid}
        totalMinorUnit: {type: integer, format: int64, minimum: 0}
        note: {type: [string, 'null'], maxLength: 500}
    Order:
      type: object
      required: [id, status, totalMinorUnit, note]
      properties:
        id: {type: string, format: uuid}
        status: {type: string, enum: [CREATED, PAID, CANCELLED]}
        totalMinorUnit: {type: integer, format: int64, minimum: 0}
        note: {type: [string, 'null']}
    Problem:
      type: object
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        code: {type: string}
  responses:
    BadRequest:
      description: Invalid request
      content:
        application/problem+json:
          schema: {$ref: '#/components/schemas/Problem'}
          example:
            type: https://api.example.com/problems/invalid-request
            title: Invalid request
            status: 400
            code: INVALID_REQUEST
~~~

This example includes only a few endpoints; production also needs pagination, filtering/sorting, idempotency where required, rate limits, caching/ETags, and 5xx errors. **BearerAuth** declares the authentication mechanism without enforcing permissions or verifying tokens itself.

### 3.1. Details That Affect Code Generation

- **operationId** must be consistent and unique: **`getOrder`** generates far cleaner method names than guessing from the path.
- **required** means the field **must appear**, whereas **type: [string, 'null']** permits a `null` value. In `Order`, **`note`** must appear and can be null; in `CreateOrder`, **`note`** is optional and can also be null.
- OpenAPI **3.1** uses JSON Schema-compatible syntax, so 3.0-style **`nullable: true`** is unnecessary in this example. Not every generator shares the same 3.1 support level; verify with your pinned toolchain version.
- **format: uuid, int64** helps tools interpret types, though format validation strictness varies. Never treat them as substitutes for runtime validation and bounds checking.
- **additionalProperties: false** on `CreateOrder` is a contract choice: extra client fields are schema-invalid; the backend must enforce this if keeping the promise.
- **201 + Location** expresses resource creation semantics. SDKs should expose both the body and key headers rather than returning only a model that drops `Location`.
- Using **application/problem+json** helps clients distinguish structured errors from an `Order` body; clients must check status/media type instead of assuming every response is an `Order`.

### 3.2. HTTP Transcripts Must Match the Schema

~~~http
POST /orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{"customerId":"22222222-2222-4222-8222-222222222222","totalMinorUnit":125000}

HTTP/1.1 201 Created
Location: /orders/11111111-1111-4111-8111-111111111111
Content-Type: application/json

{
  "id":"11111111-1111-4111-8111-111111111111",
  "status":"CREATED",
  "totalMinorUnit":125000,
  "note":null
}
~~~

These are two consecutive HTTP messages shown together for readability. **Contract tests** must verify the server returns **201**, includes **Location**, and emits a body compatible with `Order`. Inspecting JSON alone is insufficient; HTTP status codes and headers are also part of the contract.

## 4. Generating Documentation from the Same Contract

Swagger UI, Redoc, and OpenAPI viewers can generate reference portals showing:

- Endpoints and methods grouped by **tags**, with descriptions from **summary/description**.
- Parameters, required vs. optional flags, data types, and examples.
- Request/response schemas, statuses, and headers.
- Declared security schemes and interactive request runners in suitable environments.

Workflow: **review → lint/validate → bundle `$ref` → render docs → versioned publish** tied to the matching SDK/backend release.

An **illustrative** command set (install an appropriate toolchain, pin versions, and check CLI docs for your tool):

~~~bash
# Check description rules and structure.
npx @redocly/cli lint openapi.yaml

# Produce a bundled spec when split across multiple $ref files.
npx @redocly/cli bundle openapi.yaml --output dist/openapi.yaml

# Generate static HTML docs from the exact bundled spec.
npx @redocly/cli build-docs dist/openapi.yaml --output dist/docs.html
~~~

**Syntactically valid docs do not prove runtime correctness**: docs might state 201/401 while the server returns 200 or skips authentication. Contract tests are required.

### 4.1. Human Documentation Still Needs Business Decisions

Rules like cursor TTL, state transitions, order visibility, and SDK upgrade policies must be written in descriptions/policies. **Examples must use synthetic data**, never containing JWTs, API keys, or PII.

## 5. Generating Mock Servers: Integrating Before the Backend Is Ready

Mocks return responses based on OpenAPI so frontend/mobile teams can integrate early and test rare error states.

For example, using **Prism** or another OpenAPI-aware mock engine:

~~~bash
# Illustrative; install and pin the tool version in the project.
npx @stoplight/prism-cli mock openapi.yaml
~~~

Clients call **GET /orders/{orderId}** or **POST /orders** against the mock; behavior depends on the engine and response-selection rules.

### 5.1. Two Common Mock Modes

| Mode | Result | When to Use |
| --- | --- | --- |
| **Static/example-based** | Returns declared examples for the selected status/schema. | Demos, UI snapshots, partner agreements, deterministic response tests. |
| **Dynamic/schema-based** | Generates schema-valid data that can vary on each call. | Stress-testing UI rendering across varied values, catching null/enum/length issues. |

A mock can serve the **201 Order** example from POST, yet a stateless mock usually **does not persist the created order for a subsequent GET**. Likewise, adding pagination to a contract does not make example cursors implement real paging.

### 5.2. What Mocks Can and Cannot Prove

**Mocks can** validate routes/schemas and return statuses, examples, and headers. **Stateless mocks cannot prove** tenant authorization, transactions, idempotency, caching, workflows, performance, or real persistence.

For example, the contract specifies **201** on POST, so the mock emits 201 without saving anything. A follow-up GET with the same ID may return unrelated example data. When testing multi-step workflows:

1. Use a **stateful mock** with deterministic state scripts if the engine supports it.
2. Or add **integration tests** against a real backend/DB to prove post-POST behavior.

Mocks must use synthetic fixtures and must never replace a production backend.

### 5.3. Clients Must Test Error Responses

For Orders API, the UI must handle **400 Problem Details**, **401** on missing tokens, **403** when unauthorized, **404** when missing, and **422** on invalid input. You can configure mock engine scenarios or response-selection headers; **do not assume sending an invalid request makes every mock emit the exact expected error code automatically**.

A quick mock test plan:

~~~text
Scenario A: GET order -> 200 Order
Scenario B: POST order -> 201 + Location
Scenario C: POST missing totalMinorUnit -> error per contract policy
Scenario D: GET unauthorized order -> 403 or 404 per policy
~~~

**C/D require explicit mock configuration** if the engine defaults to returning success examples; a working mock does not prove backend validation or security.

## 6. Generating SDKs from the Contract

SDK generators read OpenAPI to produce **request builders, client methods, models, serializers/deserializers, and HTTP handling** suited to each language/library style. OpenAPI Generator is common; ecosystem-specific generators for TypeScript/Java/Kotlin are another option.

Example:

~~~bash
# Pin generator versions in package locks / CI containers.
npx @openapitools/openapi-generator-cli generate \
  -i dist/openapi.yaml \
  -g typescript-fetch \
  -o generated/typescript-client

npx @openapitools/openapi-generator-cli generate \
  -i dist/openapi.yaml \
  -g java \
  -o generated/java-client
~~~

Package names and options vary by generator version. **Never generate an SDK into a hand-written source directory** without an overwrite strategy; isolate generated output and document what consumers may customize.

### 6.1. Expected Outputs

From **operationId: getOrder**, a TypeScript SDK may expose a method like **`getOrder(orderId)`**; from **CreateOrder**, it emits types for `customerId`, `totalMinorUnit`, and `note`. A Java SDK emits models, API classes, and HTTP calls.

This is a **conceptual illustration**, not a guarantee of identical method signatures across generators/templates. Some generators place methods on **`OrdersApi`**, others use optional parameter objects; **nullable/optional** fields and enums also map differently.

**Four areas to verify in generated SDKs:**

1. **Types:** UUIDs, 64-bit integers, enums, nulls, and optionals are handled accurately. In JavaScript, integers above **`Number.MAX_SAFE_INTEGER`** lose precision; define a type/serialization policy if needed.
2. **HTTP:** 201 responses, `Location`, `Authorization` headers, and 400/422 Problem Details are preserved instead of lost or misparsed as `Order`.
3. **Runtime:** base URL config, timeouts, retries, cancellation, TLS, proxies, and supported runtime versions.
4. **Compatibility:** public SDK APIs can change across generator releases **even when OpenAPI has not changed**; test and version SDKs independently.

### 6.2. SDKs Do Not Replace Business Logic

Generators cannot decide:

- Whether a token is still valid or must be refreshed via the app's OIDC/OAuth2 flow.
- Whether retrying **POST /orders** is safe after a network drop following server commit.
- Whether another tenant's order may be displayed.
- How the client should merge list pages when items shift between two page fetches.

Those are **application rules**, never auto-generated from schemas alone.

## 7. Connecting the Contract to a Java/Spring Backend

With Spring Boot, a controller can implement POST and GET per the sample contract:

~~~java
import java.net.URI;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record CreateOrderRequest(UUID customerId, long totalMinorUnit, String note) {}
record OrderDto(UUID id, String status, long totalMinorUnit, String note) {}

interface OrderService {
    OrderDto createForCurrentUser(CreateOrderRequest request);
    OrderDto getAuthorized(UUID id);
}

@RestController
@RequestMapping("/orders")
class OrdersController {
    private final OrderService service;

    OrdersController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<OrderDto> create(@RequestBody CreateOrderRequest request) {
        OrderDto result = service.createForCurrentUser(request);
        URI location = URI.create("/orders/" + result.id());
        return ResponseEntity.created(location).body(result);
    }

    @GetMapping("/{orderId}")
    ResponseEntity<OrderDto> get(@PathVariable UUID orderId) {
        return ResponseEntity.ok(service.getAuthorized(orderId));
    }
}
~~~

This **illustrative sample** omits validation, Problem Details, transactions, and security. The service must verify tenant/permissions, inputs, and state. JSON responses must include **`note: null`** when required by the schema—do not configure serializers to strip it.

### 7.1. Checking Spring Runtime Against the Contract

| Contract States | Backend Must Implement |
| --- | --- |
| `POST /orders` returns **201** | Do not return 200 by default; emit accurate **Location**. |
| **`totalMinorUnit >= 0`**, `customerId` UUID | Validate inputs and map **400/422** per policy. |
| POST requires **BearerAuth** | Security filter authenticates; service authorizes. |
| GET missing ID returns **404** | Never let `NullPointerException` turn into 500. |
| 400 error uses **Problem Details** | Exception handler emits published media type/schema. |
| **`note`** nullable in `Order` | Serialization matches schema even when null. |

You can generate OpenAPI from **`springdoc`/`@Operation`** and diff it against the source contract, yet annotations can omit business errors, permissions, and proxy behavior. **`/v3/api-docs` is not a runtime contract test**.

## 8. CI/CD: One Input, Multiple Outputs, Zero Drift

Deployment pipelines should treat OpenAPI as a **versioned, change-controlled artifact**:

~~~mermaid
flowchart TD
    A["Pull request edits openapi.yaml"] --> B["Parse + lint + validate + bundle"]
    B --> C["Breaking-change check"]
    C --> D["Generate docs and SDKs in pinned toolchain"]
    D --> E["Build/typecheck SDKs"]
    E --> F["Contract + integration tests against backend"]
    F --> G["Publish versioned spec, docs, and SDK"]
~~~

### 8.1. Recommended Check Gates

1. **Syntax/structure:** valid YAML, valid OpenAPI version, all **`$ref`** targets resolve, unique **`operationId`**, path parameters match URIs.
2. **Lint style:** paths, names, tags, statuses, headers, errors, security, and descriptions follow organizational conventions.
3. **Compatibility:** compare the candidate against the currently published version, flag consumer-breaking changes, and require justified review for exceptions.
4. **Generation:** build docs and SDKs from the **exact same bundled spec**; pin toolchains/versions/configs and trace them to commits.
5. **Build/typecheck:** generated SDKs compile, import cleanly, and pass smoke tests on target runtimes.
6. **Runtime contract tests:** the running API returns matching statuses, bodies, `Content-Type`, and headers across both happy paths and errors.
7. **Publish:** tag/version/commit OpenAPI, docs, mock fixtures, and SDKs together; never cross-publish incompatible versions.

Pseudocode pipeline:

~~~yaml
steps:
  - name: Validate contract
    run: |
      npx @redocly/cli lint openapi.yaml
      npx @redocly/cli bundle openapi.yaml --output dist/openapi.yaml
  - name: Check changes
    run: contract-diff --base released --head dist/openapi.yaml
  - name: Generate clients and docs
    run: generate-from-contract dist/openapi.yaml
  - name: Verify generated code
    run: typecheck-and-smoke-test-generated-clients
  - name: Verify Spring behavior
    run: run-authenticated-contract-and-integration-tests
~~~

**`contract-diff`**, **`generate-from-contract`**, and the two test commands are **pseudocode**—replace them with real tools. If generated SDKs are committed, CI should regenerate them and fail on unreviewed diffs.

### 8.2. Reproducibility Beats "Works on My Machine"

Pin generators/templates, Java/Node versions, lint rules, and lockfiles/containers. Record **contract version, generator version, and config**. Upgrading a generator can introduce **breaking SDK changes** even when the HTTP contract stays identical.

## 9. Security When Docs, Mocks, and SDKs Share a Contract

**OpenAPI describes security; it does not enforce permissions.** Three risks:

| Layer | Risk | Mitigation |
| --- | --- | --- |
| **Docs** | Exposing internal endpoints, examples containing PII/JWTs, "Try it out" hitting production accidentally. | Separate public/internal docs; use synthetic data; configure per-environment origins and auth; never embed secrets. |
| **Mock** | Mock serving production data or impersonating backend; simulated auth mistaken for real auth. | Synthetic fixtures, isolated environments, access controls, distinct mock URLs/hostnames from production. |
| **SDK** | Logging tokens, forwarding `Authorization` to untrusted hosts, unsafe POST retries, disabling TLS. | Safe credential providers, base URL allowlists, TLS validation, log redaction, and explicit retry policies. |

Runtime must still validate tokens, scopes, and **object-level authorization**; a mock allowing unauthenticated GETs does not mean the real endpoint allows it.

Separate **mock/staging/production base URLs**, never send production tokens to mocks, and test with synthetic data.

## 10. Contract Testing Across Three Layers

### 10.1. Test Matrix

| ID | Verification | Expectation |
| --- | --- | --- |
| K01 | OpenAPI lint/resolve | No structural errors, broken **`$ref`**, or duplicate `operationId`. |
| K02 | Generate docs/mock/SDK from same revision | Artifacts record identical version/commit. |
| K03 | SDK `getOrder` with valid UUID | Requests exact path and GET method. |
| K04 | `POST createOrder` succeeds | **201**, **Location**, JSON matches `Order`. |
| K05 | POST missing `totalMinorUnit` | Rejected with published 400/422; no order created. |
| K06 | GET nonexistent order | **404** per policy; not parsed as `Order`. |
| K07 | Missing bearer token | **401** and no data; mock never replaces real test. |
| K08 | Read another tenant's order | 403/404 per policy, no data leaked. |
| K09 | Request contains extra field forbidden by `CreateOrder` | Rejected per `additionalProperties` policy. |
| K10 | Null vs. absent `note` field | SDK/parser enforces **`required/nullable`** rules accurately. |
| K11 | Integers near JavaScript safe bounds | SDK does not silently round when domain supports that range. |
| K12 | Spec changes like removing fields/renaming `operationId` | CI detects wire or SDK breaking changes. |

### 10.2. Testing Spring HTTP with MockMvc

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

mockMvc.perform(post("/orders")
        .contentType("application/json")
        .content("""
            {
              "customerId":"22222222-2222-4222-8222-222222222222",
              "totalMinorUnit":125000
            }
            """))
    .andExpect(status().isCreated())
    .andExpect(header().exists("Location"))
    .andExpect(content().contentTypeCompatibleWith("application/json"))
    .andExpect(jsonPath("$.status").value("CREATED"))
    .andExpect(jsonPath("$.totalMinorUnit").value(125000));
~~~

This test assumes the service returns a new order; add Spring Security context, `Location` URI verification, schema checks, errors, and DB assertions. **Mock principals do not prove authorization**.

### 10.3. Schema Conformance Is Not Enough

A **201** response valid under JSON Schema can still be wrong in business logic: creating duplicate orders, miscalculating totals, leaking another tenant's data, or returning a `Location` pointing to a nonexistent resource. Therefore:

- **Contract tests** verify requests/responses match OpenAPI.
- **Integration tests** run the service and DB to verify writes/reads, permissions, transactions, caching, and idempotency.
- **Consumer tests** call a staging backend using the generated SDK, not just the mock.
- **Negative/security tests** send missing tokens, expired tokens, wrong scopes/tenants, and out-of-range values.

Mocks enable parallel work; **the real backend determines** whether the system fulfills both the contract and business rules.

## 11. Change Management and Compatibility

Evaluate breaking changes across HTTP, mocks/docs, and **public SDK APIs**:

| Change | Risk |
| --- | --- |
| Removing/renaming an active endpoint or field | Usually breaks legacy clients. |
| Turning an optional request field into required | Old clients may omit it and get rejected. |
| Changing **201** to **200** or dropping **Location** | Clients depending on status/header break. |
| Changing integer type to string | Parsing/schema and SDK models break. |
| Narrowing enums or tightening auth/scopes | Legacy clients and workflows can fail. |
| Adding an enum value to responses | Clients with exhaustive switches may not handle it. |
| Changing **`operationId`** while keeping HTTP route | Wire API is unchanged, yet **generated SDK method names** break. |
| Adding an optional field to responses | Usually safer, though strict clients may reject unknown fields. |

Safe process: **diff released versions**, classify breaking/non-breaking, announce deprecation/migration when needed, test older generated clients against the new backend, and release matching SDK versions. Never simply increment **`info.version`** and assume every consumer upgraded.

OpenAPI **`info.version`** is the API contract/doc version managed by the API team; it does not necessarily equal URL **`/v2`** or SDK package versions. Publish the relationship between all three rather than assuming they are always identical.

## 12. Practice Exercise: One Source for Three Teams

**Scenario:** the backend team changes **POST /orders** from **`totalAmount`** (major currency units) to **`totalMinorUnit`** (smallest currency units), adds a **422** response, and requires bearer authentication. Web frontend, Java/Kotlin mobile SDKs, and partners need to integrate before the backend finishes.

**Requirements:**

1. Which parts of OpenAPI must be updated so docs, mocks, and SDKs all reflect the change?
2. How should the mock be published so frontend can test both **201** and **422**?
3. What must be verified when generating the new SDKs, especially numeric types and HTTP errors?
4. How do you detect if the server still returns the old field or omits `Location`?
5. If legacy SDK users still send **`totalAmount`**, is this breaking and how should it be handled?
6. How do you ensure mocks never emit production data and SDKs never send bearer tokens to wrong hosts?

**Solution guide:** update **`CreateOrder`/`Order`**, descriptions/units, examples, 201/422 responses, the `Problem` schema, and security schemes in **one contract pull request**. Lint, review compatibility, and regenerate docs/mocks/SDKs from that same version. Configure the mock to return the 201 example and a 422 scenario; never treat mock responses as backend proof. Build/typecheck SDKs, test numeric parsing and Problem Details, and call staging with the generated SDK. Contract/integration tests check **201 + `Location` + exact JSON fields**, input validation, and permissions. Replacing an active request field is a **breaking change**: provide a compatibility path or new version rather than silently deleting the old field. Use synthetic fixtures, isolated mock environments, and safe credential providers.

## 13. Pre-Release Checklist

- [ ] **One reviewed, versioned contract** exists; design-first/code-first/hybrid approach is explicit.
- [ ] OpenAPI accurately declares methods/paths, `operationId`, parameters, schemas, statuses, headers, media types, and security.
- [ ] **`$ref`**, required/nullable, enums, `int64`, and examples are validated with a pinned toolchain.
- [ ] Docs, mocks, and SDKs are generated from the **exact same revision or bundle**.
- [ ] Mocks cover both success and error scenarios; never treated as proof of business logic or auth.
- [ ] SDKs are built, typechecked, and tested against a real backend; null, `int64`, error handling, and `Location` headers verified.
- [ ] Spring backend has tests for statuses, response headers, schemas, authorization, and persistence.
- [ ] CI runs linting, compatibility diffs, generation reproducibility, and contract/integration tests.
- [ ] API/SDK versions, deprecation, and migration plans are published for breaking changes.
- [ ] No JWTs/secrets/PII in specs/examples/mocks; base URLs separated and tokens validated at runtime.

**Conclusion:** Using **one version-controlled OpenAPI contract** to generate documentation, mocks, and SDKs reduces structural drift across teams, enables parallel development, and governs releases. Real value comes from **reviewed contracts, reproducible outputs, and tests against the real backend**. Generators do not replace authorization, business enforcement, or compatibility reviews—they simply ensure every party starts from the same clear commitment.
